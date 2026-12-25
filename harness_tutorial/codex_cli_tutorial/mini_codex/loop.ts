// Agent Loop：把一次 turn 推进到底。
// 一轮的节奏与真实 codex 一致：
//   1. 记录用户输入（先过 UserPromptSubmit 钩子）
//   2. 循环：构造请求 → 调模型 → 记录助手消息 / 推理 → 若模型发起工具调用则逐个执行并回填结果 → 再请求
//   3. 直到模型不再调用工具、被中断、或达到迭代上限
// 对应真实 codex：
//   - codex-rs/core/src/tasks/regular.rs（run → sample → run_turn）
//   - codex-rs/core/src/session/turn.rs（run_turn：采样循环、工具调用迭代）
//   - codex-rs/core/src/tasks/mod.rs（turn 生命周期事件、try_finish_turn）

import { nextId, now } from './util.ts';
import { EventLog } from './protocol.ts';
import type { UserInput } from './protocol.ts';
import { ThreadStore, userMessageItem, agentMessageItem, reasoningItem, toolCallItem, errorItem, modelInputFromItems } from './thread.ts';
import type { Item, Thread, Turn, ModelInputItem } from './thread.ts';
import { ProviderRegistry } from './model.ts';
import type { ModelRequest, ModelResponse, ModelToolCall } from './model.ts';
import { ToolRegistry, parseArguments, toolError } from './tools.ts';
import type { ToolContext, ToolOutcome } from './tools.ts';
import type { HookName, HookResult, HookPayload } from './hook_types.ts';
import type { ApprovalAnswer, ApprovalPrompt } from './approval_types.ts';
import { VirtualFS } from './workspace.ts';

// 一次请求所需的「系统指令 + 历史投影」。context 模块负责把它装出来。
export interface ContextBundle {
  instructions: string;
  input: ModelInputItem[];
}

export interface ContextBuilder {
  build(thread: Thread, turn: Turn): ContextBundle;
}

export interface ToolRouterLike {
  execute(call: ModelToolCall, ctx: ToolContext): Promise<ToolOutcome>;
}

export interface HookRunnerLike {
  run(name: HookName, payload: HookPayload): Promise<HookResult>;
}

export interface CompactorLike {
  // 每次请求模型前调用；返回 true 表示本次发生了压缩（事件已由压缩器发出）
  maybeCompact(thread: Thread, turn: Turn): Promise<boolean>;
}

export interface TurnDeps {
  store: ThreadStore;
  events: EventLog;
  models: ProviderRegistry;
  tools: ToolRegistry;
  router?: ToolRouterLike;
  context?: ContextBuilder;
  hooks?: HookRunnerLike;
  compactor?: CompactorLike;
  // 为某次工具调用构造 ToolContext（runtime 注入 fs、沙箱、审批服务等）
  toolContext?: (thread: Thread, turn: Turn, call: ModelToolCall) => ToolContext;
  // 每一轮模型请求前生成工具快照的过滤器（权限档案 / 模型族 / 策略）
  toolFilter?: (thread: Thread, turn: Turn) => ((spec: import('./tools.ts').ToolSpec) => boolean) | undefined;
  // 中断标记：由 ThreadManager 维护，loop 在每轮开始前检查
  isAborted?: (turnId: string) => boolean;
  maxIterations?: number;
}

export interface TurnResult {
  threadId: string;
  turnId: string;
  status: 'completed' | 'aborted' | 'failed';
  iterations: number;
  toolCalls: number;
  finalText: string;
  error?: string;
}

export const DEFAULT_MAX_ITERATIONS = 12;

// 默认上下文：没有 context 模块时，把线程历史直接投影给模型（无系统指令）。
export function defaultContext(): ContextBuilder {
  return {
    build(thread, turn) {
      const items = thread.turns.flatMap((entry) => entry.items);
      return { instructions: '', input: modelInputFromItems(items) };
    },
  };
}

// 默认路由：直接按名字查注册表并执行处理器；失败与未知工具都变成工具错误而不是异常。
export function createDirectRouter(tools: ToolRegistry): ToolRouterLike {
  return {
    async execute(call, ctx) {
      const handler = tools.handler(call.name);
      if (!handler) return toolError(`unknown tool: ${call.name}`);
      const args = parseArguments(call.arguments);
      if (args === undefined) return toolError(`invalid arguments for ${call.name}: ${call.arguments}`);
      try {
        return await handler(args, ctx);
      } catch (error) {
        return toolError(`tool ${call.name} threw: ${error instanceof Error ? error.message : String(error)}`);
      }
    },
  };
}

// 默认工具上下文：只够单测与最简单场景使用；真实运行由 runtime 注入带沙箱与审批的版本。
export function defaultToolContext(thread: Thread, turn: Turn, call: ModelToolCall, events: EventLog, fs: VirtualFS): ToolContext {
  return {
    threadId: thread.id,
    turnId: turn.id,
    callId: call.callId,
    cwd: thread.cwd,
    fs,
    sandbox: thread.sandbox,
    approvalPolicy: thread.approvalPolicy,
    emit(type, data) {
      events.emit(thread.id, type, data, turn.id);
    },
    async requestApproval(_prompt: ApprovalPrompt): Promise<ApprovalAnswer> {
      return 'approved';
    },
    services: {},
  };
}

// 事件里的 Item 摘要：完整 Item 留在 store，事件只带展示所需字段，避免事件日志过胖。
export function briefItem(item: Item): Record<string, unknown> {
  const brief: Record<string, unknown> = { id: item.id, type: item.type };
  if (item.text !== undefined) brief.text = item.text;
  if (item.toolName !== undefined) brief.toolName = item.toolName;
  if (item.callId !== undefined) brief.callId = item.callId;
  if (item.command !== undefined) brief.command = item.command;
  if (item.exitCode !== undefined) brief.exitCode = item.exitCode;
  if (item.success !== undefined) brief.success = item.success;
  if (item.changes !== undefined) brief.changes = item.changes;
  if (item.output !== undefined) brief.output = item.output;
  return brief;
}

export async function runTurn(deps: TurnDeps, thread: Thread, turn: Turn, input: UserInput[]): Promise<TurnResult> {
  const { store, events } = deps;
  const maxIterations = deps.maxIterations ?? DEFAULT_MAX_ITERATIONS;
  const router = deps.router ?? createDirectRouter(deps.tools);
  const context = deps.context ?? defaultContext();
  const fs = new VirtualFS();

  events.emit(thread.id, 'turn_started', { turnIndex: turn.index }, turn.id);

  // ---- 1. 用户输入：先过 UserPromptSubmit 钩子，再落成 user_message item ----
  let items = input;
  if (deps.hooks) {
    const promptText = input.map((entry) => (entry.type === 'text' ? entry.text : '')).join('\n');
    const hookResult = await deps.hooks.run('user_prompt_submit', { threadId: thread.id, turnId: turn.id, prompt: promptText });
    if (hookResult.blocked) {
      const message = `blocked by UserPromptSubmit hook: ${hookResult.reason ?? 'no reason'}`;
      const item = errorItem(turn.id, message);
      store.addItem(thread.id, turn.id, item);
      events.emit(thread.id, 'error', { message }, turn.id);
      store.finishTurn(thread.id, turn.id, 'aborted', message);
      events.emit(thread.id, 'turn_aborted', { reason: message }, turn.id);
      events.emit(thread.id, 'thread_idle', { threadId: thread.id }, turn.id);
      return { threadId: thread.id, turnId: turn.id, status: 'aborted', iterations: 0, toolCalls: 0, finalText: '', error: message };
    }
    if (hookResult.modifiedInput !== undefined) items = [{ type: 'text', text: hookResult.modifiedInput }];
  }
  const userItem = userMessageItem(turn.id, items);
  store.addItem(thread.id, turn.id, userItem);
  events.emit(thread.id, 'item_started', { item: { id: userItem.id, type: userItem.type } }, turn.id);
  events.emit(thread.id, 'item_completed', { item: briefItem(userItem) }, turn.id);

  // ---- 2. 采样循环 ----
  let iterations = 0;
  let toolCallCount = 0;
  let finalText = '';
  let status: 'completed' | 'aborted' | 'failed' = 'completed';
  let error: string | undefined;

  while (true) {
    if (deps.isAborted?.(turn.id)) {
      status = 'aborted';
      break;
    }
    iterations += 1;
    if (iterations > maxIterations) {
      status = 'failed';
      error = `max_iterations_exceeded: ${maxIterations}`;
      break;
    }

    // 2.1 压缩检查：上下文超阈值时，压完再构造请求
    if (deps.compactor) await deps.compactor.maybeCompact(thread, turn);

    // 2.2 构造请求：系统指令 + 历史投影 + 当前工具快照
    const contextBundle = context.build(thread, turn);
    const filter = deps.toolFilter?.(thread, turn);
    const request: ModelRequest = {
      model: thread.model,
      instructions: contextBundle.instructions,
      input: contextBundle.input,
      tools: deps.tools.snapshot(filter),
    };

    let response: ModelResponse;
    try {
      const client = deps.models.forModel(thread.model);
      response = await client.complete(request);
    } catch (thrown) {
      status = 'failed';
      error = thrown instanceof Error ? thrown.message : String(thrown);
      break;
    }

    // 2.25 中断检查：模型请求是 await 点，用户可能在这段时间里提交 interrupt；
    // 真实 codex 用 CancellationToken 在外层 select! 里竞速，这里在 await 之后补一次检查。
    if (deps.isAborted?.(turn.id)) {
      status = 'aborted';
      break;
    }

    // 2.3 流式增量转成事件
    for (const event of response.events) {
      if (event.type === 'output_text_delta') events.emit(thread.id, 'agent_message_delta', { delta: event.delta }, turn.id);
      else if (event.type === 'reasoning_delta') events.emit(thread.id, 'agent_reasoning_delta', { delta: event.delta }, turn.id);
    }

    // 2.4 token 记账（真实 codex 在每次采样后更新 token_count 并据此判断是否该压缩）
    const usage = store.addUsage(thread.id, turn.id, response.usage.inputTokens, response.usage.outputTokens);
    events.emit(
      thread.id,
      'token_count',
      { inputTokens: response.usage.inputTokens, outputTokens: response.usage.outputTokens, turnTotalTokens: usage.totalTokens },
      turn.id,
    );

    if (response.finishReason === 'error') {
      status = 'failed';
      error = response.error ?? 'model_error';
      break;
    }

    // 2.5 记录模型产出：推理 → 助手文本 → 工具调用
    if (response.reasoning) {
      const item = reasoningItem(turn.id, response.reasoning);
      store.addItem(thread.id, turn.id, item);
      events.emit(thread.id, 'item_completed', { item: briefItem(item) }, turn.id);
    }
    if (response.text) {
      const item = agentMessageItem(turn.id, response.text);
      store.addItem(thread.id, turn.id, item);
      finalText = response.text;
      events.emit(thread.id, 'item_completed', { item: briefItem(item) }, turn.id);
    }

    // 2.6 没有工具调用：本轮自然结束
    if (response.toolCalls.length === 0) break;

    // 2.7 工具调用：先记 function_call，再逐个执行并回填结果
    for (const call of response.toolCalls) {
      const callItem = toolCallItem(turn.id, call.callId, call.name, call.arguments);
      store.addItem(thread.id, turn.id, callItem);
      events.emit(thread.id, 'item_completed', { item: briefItem(callItem) }, turn.id);
      toolCallCount += 1;

      const outcome = await executeToolCall(deps, thread, turn, call, router, events, fs);
      const resultItem: Item = {
        ...(outcome.item ?? {}),
        id: nextId('item'),
        type: outcome.itemType ?? 'tool_result',
        turnId: turn.id,
        createdAt: now(),
        callId: call.callId,
        toolName: call.name,
        output: outcome.output,
        success: outcome.success,
      };
      store.addItem(thread.id, turn.id, resultItem);
      events.emit(thread.id, 'item_completed', { item: briefItem(resultItem) }, turn.id);
    }
  }

  // ---- 3. 收尾：错误项、Stop 钩子、终态事件 ----
  if (status === 'failed' && error) {
    const item = errorItem(turn.id, error);
    store.addItem(thread.id, turn.id, item);
    events.emit(thread.id, 'error', { message: error }, turn.id);
  }
  if (deps.hooks) {
    const hookResult = await deps.hooks.run('stop', { threadId: thread.id, turnId: turn.id, lastMessage: finalText, status });
    if (hookResult.blocked && status === 'completed') {
      // Stop 钩子拦截表示「这一轮不该算完成」：记下原因，但历史已写入，由调用方决定是否续跑。
      events.emit(thread.id, 'error', { message: `stop hook blocked completion: ${hookResult.reason ?? 'no reason'}` }, turn.id);
    }
  }

  store.finishTurn(thread.id, turn.id, status, error);
  const summary = { turnId: turn.id, status, iterations, toolCalls: toolCallCount, finalText };
  if (status === 'completed') events.emit(thread.id, 'turn_completed', summary, turn.id);
  else if (status === 'aborted') events.emit(thread.id, 'turn_aborted', { reason: error ?? 'interrupted' }, turn.id);
  else events.emit(thread.id, 'turn_completed', { ...summary, error }, turn.id);
  events.emit(thread.id, 'thread_idle', { threadId: thread.id }, turn.id);

  const result: TurnResult = { threadId: thread.id, turnId: turn.id, status, iterations, toolCalls: toolCallCount, finalText };
  if (error) result.error = error;
  return result;
}

// 执行单次工具调用：PreToolUse 钩子 → 路由执行 → PostToolUse 钩子。
async function executeToolCall(
  deps: TurnDeps,
  thread: Thread,
  turn: Turn,
  call: ModelToolCall,
  router: ToolRouterLike,
  events: EventLog,
  fs: VirtualFS,
): Promise<ToolOutcome> {
  let args = call.arguments;
  if (deps.hooks) {
    const pre = await deps.hooks.run('pre_tool_use', { threadId: thread.id, turnId: turn.id, callId: call.callId, toolName: call.name, args });
    if (pre.blocked) {
      return toolError(`blocked by PreToolUse hook: ${pre.reason ?? 'no reason'}`, { itemType: 'tool_result', data: { blockedBy: 'pre_tool_use' } });
    }
    if (pre.modifiedArgs !== undefined) args = pre.modifiedArgs;
  }

  const ctx = deps.toolContext ? deps.toolContext(thread, turn, { ...call, arguments: args }) : defaultToolContext(thread, turn, call, events, fs);
  let outcome: ToolOutcome;
  try {
    outcome = await router.execute({ ...call, arguments: args }, ctx);
  } catch (thrown) {
    outcome = toolError(`tool ${call.name} threw: ${thrown instanceof Error ? thrown.message : String(thrown)}`);
  }

  if (deps.hooks) {
    const post = await deps.hooks.run('post_tool_use', {
      threadId: thread.id,
      turnId: turn.id,
      callId: call.callId,
      toolName: call.name,
      args,
      output: outcome.output,
      success: outcome.success,
    });
    if (post.modifiedOutput !== undefined) outcome = { ...outcome, output: post.modifiedOutput };
  }
  return outcome;
}