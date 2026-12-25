// 工具系统：定义、注册表、每步快照、per-model 过滤、执行管线。
// 对应真实仓库 tool/tool.ts、tool/registry.ts、core/src/tool/tool.ts。
import type { HookBus } from './plugin.ts';
import { evaluate, mergeRules } from './permission.ts';
import type { ApprovalService, PermissionRule, PolicyService } from './permission.ts';

export interface ToolContext {
  sessionID: string;
  callID: string;
  agent: string;
  model: string;
  ask: (action: string, resource: string, detail?: any) => Promise<{ allowed: boolean; reason?: string }>;
  extra?: Record<string, any>;
}

export interface ToolDef {
  name: string;
  description: string;
  input: any;
  namespace?: string;
  codemode?: boolean;
  execute: (input: any, ctx: ToolContext) => any | Promise<any>;
}

export const Tool = {
  make(def: ToolDef): ToolDef {
    return def;
  },
};

// V2 的工具自注册：register 即“挂进 Tools.Service”。同名后注册者胜出，因此插件可以替换内置工具。
export class ToolRegistry {
  tools = new Map<string, ToolDef>();

  register(tool: ToolDef): void {
    this.tools.set(tool.name, tool);
  }

  unregister(name: string): void {
    this.tools.delete(name);
  }

  all(): ToolDef[] {
    return [...this.tools.values()];
  }

  // 工具快照：被权限规则以资源 '*' 明确 deny 的工具、被 managed policy 禁用的工具都不进快照。
  snapshot(input: { rules: PermissionRule[]; model: string; policy?: PolicyService; websearch?: boolean }): ToolDef[] {
    const visible = this.all().filter((tool) => {
      if (evaluate(input.rules, tool.name, '*') === 'deny') return false;
      if (input.policy && !input.policy.toolAllowed(tool.name)) return false;
      if (tool.name === 'websearch' && input.websearch === false) return false;
      return true;
    });
    return perModelFilter(visible, input.model);
  }
}

// GPT 系列用 patch 替代 edit/write；websearch 由“是否配置了搜索 provider”决定，这里用独立开关表达。
export function perModelFilter(tools: ToolDef[], modelID: string): ToolDef[] {
  const model = modelID.toLowerCase();
  const isGptPatchModel = model.includes('gpt') && !model.includes('oss') && !model.includes('gpt-4');
  return tools.filter((tool) => {
    if (isGptPatchModel) return tool.name !== 'edit' && tool.name !== 'write';
    return tool.name !== 'patch';
  });
}

export function resourceFor(name: string, input: any): string {
  if (name === 'shell' || name === 'bash') return String(input?.command ?? '');
  if (['read', 'write', 'edit', 'patch'].includes(name)) return String(input?.path ?? '');
  if (name === 'webfetch' || name === 'websearch') return String(input?.url ?? input?.query ?? '');
  if (name === 'skill') return String(input?.name ?? '');
  if (name === 'subagent' || name === 'task') return String(input?.agent ?? '');
  if (name === 'question') return String(input?.prompt ?? '*');
  return '*';
}

export interface ToolExecutionResult {
  ok: boolean;
  output: string;
  isError: boolean;
  stage: 'ok' | 'snapshot' | 'permission' | 'before_hook' | 'execute' | 'after_hook';
  metadata?: Record<string, any>;
}

export async function executeTool(options: {
  registry: ToolRegistry;
  name: string;
  input: any;
  ctx: ToolContext;
  rules: PermissionRule[];
  hooks: HookBus;
  approval: ApprovalService;
  policy?: PolicyService;
  websearch?: boolean;
  model?: string;
  snapshot?: ToolDef[];
}): Promise<ToolExecutionResult> {
  const { registry, name, hooks, approval, ctx } = options;
  const snapshot = options.snapshot ?? registry.snapshot({ rules: options.rules, model: options.model ?? ctx.model, policy: options.policy, websearch: options.websearch });
  const tool = snapshot.find((item) => item.name === name);
  if (!tool) {
    return { ok: false, output: `工具不在本次快照中：${name}`, isError: true, stage: 'snapshot' };
  }

  // 权限：agent 规则 + session 规则 + 之前 always 保存下来的规则，最后一条匹配生效。
  const rules = mergeRules(options.rules, approval.savedRules());
  const resource = resourceFor(name, options.input);
  const effect = evaluate(rules, name, resource);
  if (effect === 'deny') {
    return { ok: false, output: `权限拒绝：${name} ${resource}`, isError: true, stage: 'permission' };
  }
  if (effect === 'ask') {
    const decision = await ctx.ask(name, resource, options.input);
    if (!decision.allowed) {
      return { ok: false, output: decision.reason ?? '用户拒绝', isError: true, stage: 'permission' };
    }
  }

  // before hook：可以改输入，也可以直接拒绝（payload.reject）。
  const permissionInputBeforeHook = JSON.stringify(options.input);
  const beforePayload: any = { name, input: options.input, sessionID: ctx.sessionID, reject: null };
  await hooks.run('tool', 'execute.before', beforePayload);
  if (beforePayload.reject) {
    return { ok: false, output: String(beforePayload.reject), isError: true, stage: 'before_hook' };
  }

  // before hook 改了 input（含原地改字段）时必须按新资源复评权限，避免“先以安全路径过审、再改参执行”的 TOCTOU。
  if (JSON.stringify(beforePayload.input) !== permissionInputBeforeHook) {
    const nextResource = resourceFor(name, beforePayload.input);
    const nextEffect = evaluate(rules, name, nextResource);
    if (nextEffect === 'deny') {
      return { ok: false, output: `权限拒绝：${name} ${nextResource}`, isError: true, stage: 'permission' };
    }
    if (nextEffect === 'ask') {
      const decision = await ctx.ask(name, nextResource, beforePayload.input);
      if (!decision.allowed) {
        return { ok: false, output: decision.reason ?? '用户拒绝', isError: true, stage: 'permission' };
      }
    }
  }

  let output: any;
  let isError = false;
  try {
    output = await tool.execute(beforePayload.input, ctx);
    if (output && typeof output === 'object' && output.__error) {
      isError = true;
      output = output.__error;
    }
  } catch (error: any) {
    isError = true;
    output = `执行失败：${String(error?.message ?? error)}`;
  }
  const afterPayload: any = { name, input: beforePayload.input, output, isError, metadata: {}, sessionID: ctx.sessionID };
  await hooks.run('tool', 'execute.after', afterPayload);
  return {
    ok: !afterPayload.isError,
    output: typeof afterPayload.output === 'string' ? afterPayload.output : JSON.stringify(afterPayload.output),
    isError: Boolean(afterPayload.isError),
    stage: 'ok',
    metadata: afterPayload.metadata,
  };
}