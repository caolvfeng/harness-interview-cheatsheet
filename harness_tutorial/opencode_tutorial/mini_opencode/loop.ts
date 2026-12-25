// Agent Loop：drain（一次忙碌期）与 step（一次模型请求 + 它触发的工具）。
// 教学版同时演示三件事：steer/queue 交付语义、step 级工具循环、admitted ≠ completed 的崩溃恢复。
import { writeFileSync, existsSync, readFileSync } from 'node:fs';
import { DEFAULT_RULES, evaluate, mergeRules } from './permission.ts';
import type { ApprovalService, PermissionRule, PolicyService } from './permission.ts';
import type { HookBus } from './plugin.ts';
import type { ContextService } from './context.ts';
import type { CompactionSettings } from './compaction.ts';
import { compactSession } from './compaction.ts';
import type { Message, SessionRecord, SessionStore, InboxService, InboxItem } from './session.ts';
import type { ToolDef, ToolRegistry, ToolContext } from './tools.ts';
import { executeTool } from './tools.ts';
import { agentRules as rulesOfAgent, resolveAgent } from './agents.ts';
import type { AgentDef } from './agents.ts';
import { clone, nextId, now, truncate } from './util.ts';
import { DEFAULT_BASE_PROMPT } from './context.ts';
import type { ChatMessage } from './models.ts';

export interface JournalItem {
  id: string;
  sessionID: string;
  text: string;
  state: 'admitted' | 'delivered' | 'completed';
  agent?: string;
  model?: string;
}

// 输入日志：prompt 先落一条 admitted 记录再执行，完成后标记 completed。
export class InputJournal {
  items: JournalItem[] = [];
  file?: string;

  constructor(file?: string) {
    this.file = file;
    if (file && existsSync(file)) {
      const raw = readFileSync(file, 'utf8').trim();
      if (raw) this.items = JSON.parse(raw);
    }
  }

  private persist(): void {
    if (this.file) writeFileSync(this.file, JSON.stringify(this.items, null, 2), 'utf8');
  }

  admit(item: { id: string; sessionID: string; text: string; agent?: string; model?: string }): JournalItem {
    const record: JournalItem = { ...item, state: 'admitted' };
    this.items.push(record);
    this.persist();
    return record;
  }

  mark(id: string, state: JournalItem['state']): void {
    const item = this.items.find((entry) => entry.id === id);
    if (item && item.state !== state) {
      item.state = state;
      this.persist();
    }
  }

  completeDelivered(sessionID: string): void {
    for (const item of this.items) {
      if (item.sessionID === sessionID && item.state === 'delivered') item.state = 'completed';
    }
    this.persist();
  }

  pending(sessionID?: string): JournalItem[] {
    return this.items.filter((item) => item.state !== 'completed' && (!sessionID || item.sessionID === sessionID));
  }
}

export interface RunnerDeps {
  store: SessionStore;
  inbox: InboxService;
  emit: (type: string, data: any, sessionID?: string) => void;
  context: ContextService;
  hooks: HookBus;
  registry: ToolRegistry;
  approval: ApprovalService;
  policy: PolicyService;
  journal: InputJournal;
  getProvider: (modelID: string, sessionID?: string) => { complete: (request: any) => Promise<any> };
  compaction: { settings: CompactionSettings; window: number };
  maxSteps: number;
  websearch: boolean;
  agents: Map<string, AgentDef>;
  extraSystem: (sessionID: string, snapshot: ToolDef[]) => string;
  onIdle?: (sessionID: string) => 'continue' | 'done' | 'paused' | 'blocked' | 'wait';
  executeToolHook?: (input: { name: string; input: any; ctx: ToolContext; snapshot: ToolDef[]; rules: PermissionRule[] }) => Promise<any>;
}

export interface DrainResult {
  finish: 'stop' | 'step_limit' | 'empty';
  steps: number;
  assistantText: string;
  toolCalls: number;
}

export class SessionRunner {
  deps: RunnerDeps;
  running = new Set<string>();
  stepCounter = 0;
  idleWaiters = new Map<string, (() => void)[]>();
  drainCount = 0;

  constructor(deps: RunnerDeps) {
    this.deps = deps;
  }

  effectiveRules(session: SessionRecord): PermissionRule[] {
    const agent = resolveAgent(this.deps.agents, session.agent);
    return mergeRules(rulesOfAgent(agent, DEFAULT_RULES), session.permissionRules, this.deps.approval.savedRules());
  }

  async prompt(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<{ queued: boolean; itemID: string; done?: Promise<DrainResult | undefined> }> {
    this.deps.store.get(sessionID);
    const session = this.deps.store.get(sessionID);
    const item = this.deps.inbox.add({ sessionID, text, delivery: options.delivery ?? 'steer', source: options.source ?? 'user' });
    this.deps.journal.admit({ id: item.id, sessionID, text, agent: session.agent, model: session.model });
    if (this.running.has(sessionID)) {
      return { queued: true, itemID: item.id };
    }
    const drain = this.drain(sessionID);
    return { queued: false, itemID: item.id, done: drain };
  }

  // 便捷方法：投递并等待本次 drain 结束（queued 时返回 undefined，由正在运行的 drain 负责投递）。
  async send(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<DrainResult | undefined> {
    const result = await this.prompt(sessionID, text, options);
    if (result.done) return await result.done;
    return undefined;
  }

  whenIdle(sessionID: string): Promise<void> {
    if (!this.running.has(sessionID)) return Promise.resolve();
    return new Promise((resolve) => {
      if (!this.idleWaiters.has(sessionID)) this.idleWaiters.set(sessionID, []);
      this.idleWaiters.get(sessionID)!.push(resolve);
    });
  }

  private resolveIdle(sessionID: string): void {
    for (const resolve of this.idleWaiters.get(sessionID) ?? []) resolve();
    this.idleWaiters.delete(sessionID);
  }

  // 把 inbox 里的待投递项变成用户消息。mode='steer' 时只在 step 边界投递 steer 项。
  private deliver(sessionID: string, mode: 'steer' | 'all', phase: 'idle' | 'boundary'): number {
    const items: InboxItem[] = this.deps.inbox.pending(sessionID, mode);
    for (const item of items) {
      this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: item.source, delivery: item.delivery });
      this.deps.inbox.markDelivered(item);
      this.deps.journal.mark(item.id, 'delivered');
      this.deps.emit('session.user', { text: item.text, delivery: item.delivery, source: item.source, phase, step: this.stepCounter }, sessionID);
    }
    return items.length;
  }

  async drain(sessionID: string, options: { force?: boolean } = {}): Promise<DrainResult> {
    if (this.running.has(sessionID)) throw new Error(`会话 ${sessionID} 已在运行`);
    this.running.add(sessionID);
    this.stepCounter = 0;
    this.deps.emit('session.busy', { sessionID }, sessionID);
    let last: DrainResult = { finish: 'empty', steps: 0, assistantText: '', toolCalls: 0 };
    try {
      let rounds = 0;
      while (true) {
        rounds += 1;
        const delivered = this.deliver(sessionID, 'all', 'idle');
        if (delivered === 0 && !(rounds === 1 && options.force)) break;
        last = await this.runSteps(sessionID);
        this.deps.journal.completeDelivered(sessionID);
        if (this.deps.inbox.pending(sessionID).length > 0) continue; // queue 项等空闲后投递
        const verdict = this.deps.onIdle ? this.deps.onIdle(sessionID) : 'wait';
        if (verdict === 'continue') {
          this.deps.inbox.add({ sessionID, text: 'Continue working on the goal. Report progress and next step.', delivery: 'steer', source: 'goal' });
          continue;
        }
        break;
      }
    } finally {
      this.running.delete(sessionID);
      this.deps.emit('session.idle', { sessionID }, sessionID);
      this.resolveIdle(sessionID);
    }
    return last;
  }

  // 每个 provider turn 只发一次请求；有工具调用就继续下一步，没有就结束本次 drain。
  async runSteps(sessionID: string): Promise<DrainResult> {
    const { store, context, hooks, registry, approval, policy } = this.deps;
    const session = store.get(sessionID);
    const agent = resolveAgent(this.deps.agents, session.agent);
    const rules = this.effectiveRules(session);
    let toolCallsTotal = 0;
    let assistantText = '';
    let steps = 0;

    while (steps < this.deps.maxSteps) {
      steps += 1;
      this.stepCounter += 1;
      if (this.deliver(sessionID, 'steer', 'boundary') > 0) {
        // steer 输入切入：下一轮请求会看到这些用户消息
      }
      const firstTime = !session.meta.instructionHashes;
      const reconciled = context.reconcile(session.meta);
      if (!firstTime && reconciled.changed.length > 0) {
        store.addMessage(sessionID, 'system', [
          { type: 'text', text: `[context update] ${reconciled.changed.join(', ')} changed.\n${reconciled.baseline}` },
        ], { contextUpdate: true });
      }

      const compacted = compactSession(session, { window: this.deps.compaction.window, settings: this.deps.compaction.settings });
      if (compacted.compacted) this.deps.emit('session.compacted', { rounds: compacted.rounds, dropped: compacted.droppedMessages, kept: compacted.keptMessages }, sessionID);

      const request = await this.buildRequest(session, agent);
      this.deps.emit('session.request', { step: steps, model: request.model, messages: request.messages.length, tools: request.tools.map((tool: any) => tool.name) }, sessionID);

      const provider = this.deps.getProvider(request.model, sessionID);
      const response = await provider.complete(request);
      const text = response.text ?? '';
      const calls = response.toolCalls ?? [];

      if (text || calls.length) {
        const parts: any[] = [];
        if (text) parts.push({ type: 'text', text });
        for (const call of calls) parts.push({ type: 'tool_call', callID: nextId('call'), name: call.name, input: call.input });
        store.addMessage(sessionID, 'assistant', parts, { step: steps, finishReason: response.finishReason });
        if (text) assistantText = text;
      }
      this.deps.emit('session.assistant', { step: steps, text: truncate(text, 120), toolCalls: calls.map((call: any) => call.name), finishReason: response.finishReason ?? 'stop' }, sessionID);

      if (!calls.length) {
        return { finish: 'stop', steps, assistantText, toolCalls: toolCallsTotal };
      }
      toolCallsTotal += calls.length;

      // 取刚写入的最后一条 assistant 消息里的 tool_call：不能按 meta.step 过滤，因为每次 drain 的 step 都从 1 重新数。
      const lastAssistant = [...store.get(sessionID).messages].reverse().find((message) => message.role === 'assistant');
      const callParts = lastAssistant.parts.filter((part: any) => part.type === 'tool_call') as any[];
      const snapshot = request.__snapshot as ToolDef[];

      // 同一轮的多个工具调用并发执行，但结果按调用顺序写回。
      const results = await Promise.all(
        callParts.map(async (call) => {
          const ctx = this.toolContext(sessionID, call.callID, agent.id, request.model);
          const result = await this.deps.executeToolHook!({ name: call.name, input: call.input, ctx, snapshot, rules });
          return { call, result };
        }),
      );
      for (const { call, result } of results) {
        store.addMessage(sessionID, 'tool', [
          { type: 'tool_result', callID: call.callID, name: call.name, output: result.output, isError: result.isError, metadata: result.metadata ?? { stage: result.stage } },
        ], { callID: call.callID });
      }
    }
    this.deps.emit('session.step_limit', { maxSteps: this.deps.maxSteps }, sessionID);
    return { finish: 'step_limit', steps, assistantText, toolCalls: toolCallsTotal };
  }

  toolContext(sessionID: string, callID: string, agentID: string, model: string): ToolContext {
    return {
      sessionID,
      callID,
      agent: agentID,
      model,
      ask: (action: string, resource: string, detail?: any) => this.deps.approval.ask({ sessionID, action, resource, detail }),
    };
  }

  async buildRequest(session: SessionRecord, agent: AgentDef): Promise<any> {
    const { store, context, hooks, registry, policy, approval } = this.deps;
    const messages = store.project(session.id);
    const rules = this.effectiveRules(session);

    let snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: this.deps.websearch });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    snapshot = snapshot.filter((tool) => !tool.codemode);

    const systemParts: { kind: string; text: string }[] = [{ kind: 'base', text: agent.system ?? DEFAULT_BASE_PROMPT }];
    const baseline = context.renderBaseline();
    const extra = this.deps.extraSystem(session.id, codeTools);
    const instructions = [baseline, extra].filter(Boolean).join('\n\n');
    systemParts.push({ kind: 'instructions', text: instructions });

    const payload: any = {
      sessionID: session.id,
      agent,
      model: session.model,
      systemParts,
      tools: snapshot.map((tool) => ({ name: tool.name, description: tool.description, input: tool.input })),
      droppedNewTools: [] as string[],
    };
    // session.context hook：内置的 per-model 提示词在这里替换或追加 system parts。
    const beforeHookNames = new Set(payload.tools.map((tool: any) => tool.name));
    await hooks.run('session', 'context', payload);
    payload.droppedNewTools = payload.tools.filter((tool: any) => !beforeHookNames.has(tool.name)).map((tool: any) => tool.name);
    payload.tools = payload.tools.filter((tool: any) => beforeHookNames.has(tool.name));
    if (payload.droppedNewTools.length) this.deps.emit('session.tools_dropped', { names: payload.droppedNewTools }, session.id);

    const system = payload.systemParts.map((part: any) => part.text).filter(Boolean).join('\n\n');
    const chatMessages: ChatMessage[] = messages.map((message) => {
        if (message.role === 'user') return { role: 'user' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        if (message.role === 'system') {
          // 压缩摘要、上下文增量更新都以会话中期系统消息的形式进入请求
          return { role: 'system' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        }
        if (message.role === 'assistant') {
          const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
          const toolCalls = message.parts.filter((part) => part.type === 'tool_call').map((part: any) => ({ callID: part.callID, name: part.name, input: part.input }));
          return { role: 'assistant' as const, text: text || undefined, toolCalls: toolCalls.length ? toolCalls : undefined };
        }
        const toolResults = message.parts.filter((part) => part.type === 'tool_result').map((part: any) => ({ callID: part.callID, name: part.name, output: part.output, isError: part.isError }));
        return { role: 'tool' as const, toolResults };
      });

    const request: any = {
      model: session.model,
      system,
      messages: chatMessages,
      tools: payload.tools,
      droppedNewTools: payload.droppedNewTools,
    };
    // 执行阶段的可调用集合 = hook 过滤后的快照：被 hook 删掉的工具调用会在 snapshot 阶段失败。
    const finalNames = new Set(payload.tools.map((tool: any) => tool.name));
    const finalSnapshot = [...snapshot, ...codeTools].filter((tool) => finalNames.has(tool.name));
    Object.defineProperty(request, '__snapshot', { value: finalSnapshot, enumerable: false });
    return request;
  }

  // 崩溃恢复：把 admitted / delivered 但未完成的输入重新跑一遍。
  async recover(): Promise<{ resumed: string[]; results: DrainResult[] }> {
    const pending = this.deps.journal.pending();
    const sessionIDs = [...new Set(pending.map((item) => item.sessionID))];
    const results: DrainResult[] = [];
    for (const sessionID of sessionIDs) {
      const first = pending.find((entry) => entry.sessionID === sessionID)!;
      const restored = !this.deps.store.sessions.has(sessionID);
      if (restored) {
        this.deps.store.restore({ id: sessionID, agent: first.agent, model: first.model });
      }
      for (const item of pending.filter((entry) => entry.sessionID === sessionID)) {
        // 新进程里会话是空壳：delivered 项的用户消息也要按日志补回来；admitted 项补消息并推进状态。
        if (item.state === 'admitted' || restored) {
          if (!this.deps.store.get(sessionID).messages.some((message) => message.meta?.inboxID === item.id)) {
            this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: restored ? 'recovered' : 'recovered-input' });
          }
          this.deps.journal.mark(item.id, 'delivered');
          this.deps.emit('session.recovered', { itemID: item.id, text: item.text }, sessionID);
        }
      }
      results.push(await this.drain(sessionID, { force: true }));
    }
    return { resumed: sessionIDs, results };
  }
}

export { evaluate, now, clone };