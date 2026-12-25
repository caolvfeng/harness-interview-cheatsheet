// 权限规则引擎 + 审批流。对应真实仓库 permission.ts:94-104（last match wins）与 permission.ts:229-366（ask 流）。
// 注意：OpenCode 明确声明不做 OS 沙箱，权限只是交互护栏，不是安全隔离。
import { globToRegExp, nextId } from './util.ts';

export type Effect = 'allow' | 'ask' | 'deny';

export interface PermissionRule {
  action: string;
  resource: string;
  effect: Effect;
}

export const DEFAULT_RULES: PermissionRule[] = [
  { action: '*', resource: '*', effect: 'allow' },
  { action: 'read', resource: '*.env', effect: 'ask' },
  { action: 'read', resource: '*.env.*', effect: 'ask' },
  { action: 'read', resource: '*.env.example', effect: 'allow' },
];

const narrowingParents = new WeakMap<PermissionRule, PermissionRule[]>();

export function evaluate(rules: PermissionRule[], action: string, resource: string): Effect {
  let decision: Effect | undefined;
  for (const rule of rules) {
    const actionMatched = rule.action === '*' || globToRegExp(rule.action).test(action);
    const resourceMatched = globToRegExp(rule.resource).test(resource);
    if (!actionMatched || !resourceMatched) continue;
    // 子规则的 allow 只能在父规则本来允许的范围内生效；父规则为 deny/ask 时跳过该 allow。
    // 用 evaluate(parent) 做上限判定，天然覆盖任意 glob 包含关系，不依赖模式字符串比较。
    if (rule.effect === 'allow') {
      const parents = narrowingParents.get(rule);
      if (parents && evaluate(parents, action, resource) !== 'allow') continue;
    }
    decision = rule.effect;
  }
  return decision ?? 'ask';
}

export function mergeRules(...groups: PermissionRule[][]): PermissionRule[] {
  return groups.flat();
}

export interface AgentPermissionSet {
  id: string;
  rules: PermissionRule[];
}

// 内置 agent 的规则集，取自真实仓库 plugin/agent.ts、plugin/plan.ts。
export function builtinAgentRules(): Record<string, PermissionRule[]> {
  return {
    build: [{ action: 'question', resource: '*', effect: 'allow' }],
    plan: [
      { action: 'question', resource: '*', effect: 'allow' },
      { action: 'edit', resource: '*', effect: 'deny' },
      { action: 'write', resource: '*', effect: 'deny' },
      { action: 'edit', resource: '~/.opencode/plan/*', effect: 'allow' },
      { action: 'write', resource: '~/.opencode/plan/*', effect: 'allow' },
    ],
    general: [
      { action: 'question', resource: '*', effect: 'deny' },
      { action: 'subagent', resource: '*', effect: 'deny' },
    ],
    explore: [
      { action: '*', resource: '*', effect: 'deny' },
      { action: 'shell', resource: '*', effect: 'allow' },
      { action: 'grep', resource: '*', effect: 'allow' },
      { action: 'glob', resource: '*', effect: 'allow' },
      { action: 'webfetch', resource: '*', effect: 'allow' },
      { action: 'websearch', resource: '*', effect: 'allow' },
      { action: 'read', resource: '*', effect: 'allow' },
      { action: 'external_directory', resource: '*', effect: 'allow' },
    ],
  };
}

// 子代理权限必须在父规则基础上收窄。直接 mergeRules(parent, child) 在
// last-match-wins 下有一个陷阱：子规则的 allow 排在后面，会覆盖父规则的 deny/ask。
// 修法不是比较两个 glob 字符串（父 /workspace/* 覆盖子 /workspace/secret/* 这类包含关系
// 很容易漏判），而是给每条 child allow 关联父规则集；evaluate() 遇到带父规则约束的
// allow 时，先重新计算父规则对该 (action, resource) 的决策，只有父为 allow 才允许生效。
export function deriveChildRules(parentRules: PermissionRule[], childAgentRules: PermissionRule[]): PermissionRule[] {
  const narrowedChild = childAgentRules.map((rule) => {
    const copy = { ...rule };
    if (copy.effect === 'allow') narrowingParents.set(copy, parentRules);
    return copy;
  });
  return mergeRules(parentRules, narrowedChild);
}

export interface ApprovalRequest {
  id: string;
  sessionID: string;
  action: string;
  resource: string;
  detail?: any;
  status: 'pending' | 'allow_once' | 'allow_always' | 'reject';
}

export type ApprovalReply = 'once' | 'always' | 'reject';

export class ApprovalService {
  requests: ApprovalRequest[] = [];
  saved: { action: string; pattern: string }[] = [];
  private waiters = new Map<string, (reply: { reply: ApprovalReply; message?: string }) => void>();
  emit: (type: string, data: any, sessionID?: string) => void;
  responder: ((request: ApprovalRequest) => ApprovalReply | Promise<ApprovalReply>) | undefined;

  constructor(emit: (type: string, data: any, sessionID?: string) => void) {
    this.emit = emit;
  }

  async ask(input: { sessionID: string; action: string; resource: string; detail?: any }): Promise<{ allowed: boolean; reason?: string }> {
    const request: ApprovalRequest = { id: nextId('perm'), sessionID: input.sessionID, action: input.action, resource: input.resource, detail: input.detail, status: 'pending' };
    this.requests.push(request);
    this.emit('permission.asked', { id: request.id, action: request.action, resource: request.resource, detail: request.detail ?? null, status: 'pending' }, input.sessionID);
    const raw = this.responder ? await this.responder(request) : await this.wait(request.id);
    const reply = typeof raw === 'string' ? { reply: raw } : raw;
    return this.apply(request, reply.reply, reply.message);
  }

  private wait(requestID: string): Promise<{ reply: ApprovalReply; message?: string }> {
    return new Promise((resolve) => this.waiters.set(requestID, resolve));
  }

  // 客户端回 permission.reply：once / always / reject。
  reply(requestID: string, reply: ApprovalReply, message?: string): boolean {
    const request = this.requests.find((item) => item.id === requestID);
    if (!request) return false;
    if (reply === 'reject') {
      // reject：该会话所有挂起请求一起失败，并把用户消息作为反馈。
      for (const pending of this.requests.filter((item) => item.sessionID === request.sessionID && item.status === 'pending')) {
        pending.status = 'reject';
        const waiter = this.waiters.get(pending.id);
        if (waiter) {
          this.waiters.delete(pending.id);
          waiter({ reply: 'reject', message });
        }
      }
      this.emit('permission.rejected', { id: request.id, message: message ?? '' }, request.sessionID);
      return true;
    }
    request.status = reply === 'once' ? 'allow_once' : 'allow_always';
    if (reply === 'always') {
      // 真实实现：多数工具保存 '*'，shell 保存命令前缀 + ' *'。
      const pattern = request.action === 'shell' ? `${request.resource.split(' ')[0]} *` : '*';
      this.saved.push({ action: request.action, pattern });
      this.emit('permission.saved', { action: request.action, pattern }, request.sessionID);
    }
    const waiter = this.waiters.get(requestID);
    if (waiter) {
      this.waiters.delete(requestID);
      waiter({ reply });
    }
    return true;
  }

  private apply(request: ApprovalRequest, reply: ApprovalReply, message?: string): { allowed: boolean; reason?: string } {
    request.status = reply === 'reject' ? 'reject' : reply === 'always' ? 'allow_always' : 'allow_once';
    if (reply === 'reject') {
      return { allowed: false, reason: `用户拒绝：${message ?? '未说明'}` };
    }
    if (reply === 'always') {
      // 把 always 落成规则，后续同类请求直接放行。
      const pattern = request.action === 'shell' ? `${request.resource.split(' ')[0]} *` : '*';
      if (!this.saved.some((item) => item.action === request.action && item.pattern === pattern)) {
        this.saved.push({ action: request.action, pattern });
        this.emit('permission.saved', { action: request.action, pattern }, request.sessionID);
      }
    }
    return { allowed: true };
  }

  savedRules(): PermissionRule[] {
    return this.saved.map((item) => ({ action: item.action, resource: item.pattern, effect: 'allow' as Effect }));
  }
}

// managed policy：企业/团队可以整体禁掉某类能力，它通过 permission.evaluate hook 生效。
export class PolicyService {
  denied = { tools: new Set<string>(), providers: new Set<string>(), mcpServers: new Set<string>(), skills: new Set<string>() };
  websearch = true;

  deny(input: Partial<{ tools: string[]; providers: string[]; mcpServers: string[]; skills: string[]; websearch: boolean }>): void {
    for (const name of input.tools ?? []) this.denied.tools.add(name);
    for (const name of input.providers ?? []) this.denied.providers.add(name);
    for (const name of input.mcpServers ?? []) this.denied.mcpServers.add(name);
    for (const name of input.skills ?? []) this.denied.skills.add(name);
    if (input.websearch === false) this.websearch = false;
  }

  toolAllowed(name: string): boolean {
    return !this.denied.tools.has(name);
  }
}