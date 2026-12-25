/**
 * Agent Loop（对照 packages/agent/src/agent-loop.ts）。
 *
 * 与“调一次模型、exec 一个工具”的朴素写法相比，循环要负责：
 * 1. 双层循环：inner 处理工具调用与 steering；outer 在准备结束时吸收 follow-up；
 * 2. turn 级扩展点：prepareNextTurn（压缩等长操作）/ finishTurn（决定结束或继续）；
 * 3. 工具全生命周期：prepare（校验 + beforeToolCall 可阻断）→ execute → finalize（afterToolCall 可改写）；
 * 4. 并行 / 顺序执行、terminate 终止批次；
 * 5. 截断保护：stopReason === 'length' 时，整批工具调用一律判失败，绝不执行半截参数；
 * 6. 工具集变化声明：上下文里工具增删时，向消息流追加一条带 toolsAdded/toolsRemoved 的 system 消息。
 */

import {
  EMPTY_USAGE,
  createSystemMessage,
  createToolResultMessage,
  getToolCalls,
  type AgentMessage,
  type AssistantMessage,
  type AssistantContent,
  type Message,
  type StopReason,
  type TextContent,
  type ToolCallContent,
  type ToolResultMessage,
} from './messages.ts';
import type { Model, StreamFn } from './llm.ts';
import {
  createErrorToolResult,
  toToolDefinition,
  validateToolArguments,
  type AgentTool,
  type AgentToolResult,
  type JsonSchemaObject,
  type ToolUpdateCallback,
} from './tools.ts';
import type { AgentEvent, AgentEventSink } from './events.ts';

// ─────────────────────────────── 配置类型 ───────────────────────────────

export interface AgentContext {
  systemPrompt: string;
  messages: AgentMessage[];
  tools: AgentTool[];
}

export interface BeforeToolCallContext {
  toolCall: ToolCallContent;
  args: Record<string, unknown>;
  tool: AgentTool;
}

export interface BeforeToolCallResult {
  block?: boolean;
  reason?: string;
  terminate?: boolean;
}

export interface AfterToolCallContext {
  toolCall: ToolCallContent;
  args: Record<string, unknown>;
  result: AgentToolResult;
  isError: boolean;
}

export interface AfterToolCallResult {
  content?: TextContent[];
  details?: unknown;
  isError?: boolean;
  terminate?: boolean;
}

export interface TurnContext {
  message: AssistantMessage;
  toolResults: ToolResultMessage[];
  /** 本轮结束时的完整消息快照（含本轮新增）。 */
  messages: AgentMessage[];
}

export interface TurnDecision {
  action: 'end' | 'continue';
}

/** prepareNextTurn 的返回值：可在下一轮开始前换模型、改工具集、追加消息（例如压缩摘要）。 */
export interface NextTurnUpdate {
  model?: Model;
  tools?: AgentTool[];
  messages?: AgentMessage[];
}

export interface AgentLoopConfig {
  model: Model;
  streamFn: StreamFn;
  /** 把内核消息转成 LLM 可消费的消息；默认原样返回。 */
  convertToLlm?: (messages: AgentMessage[]) => Message[] | Promise<Message[]>;
  /** 调用模型前对消息做整体变换（例如裁剪旧消息）。 */
  transformContext?: (messages: AgentMessage[], signal?: AbortSignal) => AgentMessage[] | Promise<AgentMessage[]>;
  beforeToolCall?: (
    ctx: BeforeToolCallContext,
    signal?: AbortSignal,
  ) => BeforeToolCallResult | void | Promise<BeforeToolCallResult | void>;
  afterToolCall?: (
    ctx: AfterToolCallContext,
    signal?: AbortSignal,
  ) => AfterToolCallResult | void | Promise<AfterToolCallResult | void>;
  finishTurn?: (turn: TurnContext, signal?: AbortSignal) => TurnDecision | void | Promise<TurnDecision | void>;
  prepareNextTurn?: (turn: TurnContext, signal?: AbortSignal) => NextTurnUpdate | void | Promise<NextTurnUpdate | void>;
  /** 拉取运行中插话（steering）：在下一轮开始前生效。 */
  getSteeringMessages?: () => AgentMessage[] | Promise<AgentMessage[]>;
  /** 拉取后续消息（follow-up）：在本轮本应结束时继续一轮。 */
  getFollowUpMessages?: () => AgentMessage[] | Promise<AgentMessage[]>;
  /** 最大轮数护栏，防止模型陷入“调工具 → 再调工具”的死循环。 */
  maxTurns?: number;
  toolExecution?: 'parallel' | 'sequential';
  missingToolError?: (toolCall: ToolCallContent) => string | undefined;
  apiKey?: string;
}

export type LoopEndReason = 'completed' | 'error' | 'aborted' | 'max_turns';

export interface LoopResult {
  newMessages: AgentMessage[];
  reason: LoopEndReason;
}

// ─────────────────────────────── 入口函数 ───────────────────────────────

/** 默认的消息转换：过滤出 LLM 认识的四类角色（扩展自定义条目会被丢弃）。 */
export function defaultConvertToLlm(messages: AgentMessage[]): Message[] {
  return messages.filter(
    (m) => m.role === 'system' || m.role === 'user' || m.role === 'assistant' || m.role === 'toolResult',
  );
}

/** 启动一个新任务的循环：先把 prompts 并入上下文并广播，再进入主循环。 */
export async function runAgentLoop(
  prompts: AgentMessage[],
  context: AgentContext,
  config: AgentLoopConfig,
  emit: AgentEventSink,
  signal?: AbortSignal,
): Promise<LoopResult> {
  const newMessages: AgentMessage[] = [...prompts];
  for (const message of prompts) {
    context.messages.push(message);
  }
  await emit({ type: 'agent_start' });
  await emit({ type: 'turn_start' });
  for (const message of prompts) {
    await emit({ type: 'message_start', message });
    await emit({ type: 'message_end', message });
  }
  return await runLoop(context, newMessages, config, emit, signal);
}

/** 不追加新消息，直接基于当前上下文续跑（重试等场景）；最后一条消息不能是 assistant。 */
export async function runAgentLoopContinue(
  context: AgentContext,
  config: AgentLoopConfig,
  emit: AgentEventSink,
  signal?: AbortSignal,
): Promise<LoopResult> {
  const last = context.messages[context.messages.length - 1];
  if (!last) throw new Error('无法续跑：上下文为空');
  if (last.role === 'assistant') throw new Error('无法续跑：最后一条消息不能是 assistant');
  await emit({ type: 'agent_start' });
  await emit({ type: 'turn_start' });
  return await runLoop(context, [], config, emit, signal);
}

// ─────────────────────────────── 主循环 ───────────────────────────────

async function runLoop(
  context: AgentContext,
  newMessages: AgentMessage[],
  initialConfig: AgentLoopConfig,
  emit: AgentEventSink,
  signal?: AbortSignal,
): Promise<LoopResult> {
  let config = initialConfig;
  const maxTurns = config.maxTurns ?? 20;
  let turns = 0;
  let lastTurn: TurnContext | undefined;
  const declaredTools = new Set<string>(getDeclaredToolNames(context.messages) ?? context.tools.map((t) => t.name));
  let pendingMessages = await pull(config.getSteeringMessages);

  // outer：本轮本应结束时，若有 follow-up 或显式继续，则再进入一轮
  while (true) {
    let hasMoreToolCalls = true;

    // inner：处理工具调用与 steering
    while (hasMoreToolCalls || pendingMessages.length > 0) {
      if (++turns > maxTurns) {
        await emit({ type: 'agent_end', messages: newMessages });
        return { newMessages, reason: 'max_turns' };
      }

      if (lastTurn) {
        // 上一轮结束后的准备（真实 pi 里压缩、摘要就在这个钩子里完成）
        const update = await config.prepareNextTurn?.(lastTurn, signal);
        if (update) {
          if (update.model) config = { ...config, model: update.model };
          if (update.tools) context.tools = update.tools;
          for (const message of update.messages ?? []) {
            context.messages.push(message);
            newMessages.push(message);
            await emitMessage(emit, message, false);
          }
        }
        // prepareNextTurn 可能耗时，期间可能又来了 steering，因此再拉一次
        if (pendingMessages.length === 0) pendingMessages = await pull(config.getSteeringMessages);
        await emit({ type: 'turn_start' });
      }

      // 工具集变化：写一条 system 消息声明增量，让“可执行工具”与“模型被告知的工具”始终一致
      await declareToolChanges(context, declaredTools, emit, newMessages);

      // 把 steering / 准备阶段追加的消息正式并入消息流
      for (const message of pendingMessages) {
        context.messages.push(message);
        newMessages.push(message);
        await emitMessage(emit, message, false);
      }
      pendingMessages = [];

      // Reason：调用模型（内部完成 transformContext → convertToLlm → 流式事件 → 落成最终消息）
      const message = await streamAssistantResponse(context, config, signal, emit);
      newMessages.push(message);

      // 模型报错或被中断：结束本轮与整个任务
      if (message.stopReason === 'error' || message.stopReason === 'aborted') {
        lastTurn = { message, toolResults: [], messages: context.messages };
        await config.finishTurn?.(lastTurn, signal);
        await emit({ type: 'turn_end', message, toolResults: [] });
        await emit({ type: 'agent_end', messages: newMessages });
        return { newMessages, reason: message.stopReason === 'aborted' ? 'aborted' : 'error' };
      }

      // Act：处理工具调用
      const toolCalls = getToolCalls(message);
      let toolResults: ToolResultMessage[] = [];
      hasMoreToolCalls = false;
      if (toolCalls.length > 0) {
        const batch =
          message.stopReason === 'length'
            ? await failToolCallsFromTruncatedMessage(toolCalls, emit)
            : await executeToolCalls(context, message, toolCalls, config, signal, emit);
        toolResults = batch.messages;
        hasMoreToolCalls = !batch.terminate;
        for (const result of toolResults) {
          context.messages.push(result);
          newMessages.push(result);
        }
      }

      // Observe + Verify：把本轮结果交给宿主的 finishTurn，可要求直接结束
      lastTurn = { message, toolResults, messages: context.messages };
      const decision = await config.finishTurn?.(lastTurn, signal);
      await emit({ type: 'turn_end', message, toolResults });

      if (decision?.action === 'end') {
        await emit({ type: 'agent_end', messages: newMessages });
        return { newMessages, reason: 'completed' };
      }

      pendingMessages = await pull(config.getSteeringMessages);
    }

    // inner 结束：检查 follow-up，有则再进入一轮
    const followUps = await pull(config.getFollowUpMessages);
    if (followUps.length > 0) {
      pendingMessages = followUps;
      continue;
    }
    break;
  }

  await emit({ type: 'agent_end', messages: newMessages });
  return { newMessages, reason: 'completed' };
}

async function pull(provider?: () => AgentMessage[] | Promise<AgentMessage[]>): Promise<AgentMessage[]> {
  if (!provider) return [];
  const messages = await provider();
  return messages ?? [];
}

async function emitMessage(emit: AgentEventSink, message: AgentMessage, isNew: boolean): Promise<void> {
  await emit({ type: 'message_start', message });
  await emit({ type: 'message_end', message });
  void isNew;
}

// ─────────────────────────────── 工具集变化声明 ───────────────────────────────

/** 从最近一条带 tools 字段的 system 消息里取“已声明工具集”。 */
export function getDeclaredToolNames(messages: AgentMessage[]): string[] | undefined {
  for (let i = messages.length - 1; i >= 0; i--) {
    const m = messages[i];
    if (m.role === 'system' && m.tools) return m.tools;
  }
  return undefined;
}

async function declareToolChanges(
  context: AgentContext,
  declared: Set<string>,
  emit: AgentEventSink,
  newMessages: AgentMessage[],
): Promise<void> {
  const current = context.tools.map((t) => t.name);
  const added = current.filter((name) => !declared.has(name));
  const removed = [...declared].filter((name) => !current.includes(name));
  if (added.length === 0 && removed.length === 0) return;
  const message = createSystemMessage('', { tools: current, ...(added.length ? { toolsAdded: added } : {}), ...(removed.length ? { toolsRemoved: removed } : {}) });
  declared.clear();
  for (const name of current) declared.add(name);
  context.messages.push(message);
  newMessages.push(message);
  await emitMessage(emit, message, false);
}

// ─────────────────────────────── 调用模型 ───────────────────────────────

/** 把上下文转成 LLM 消息并消费流式事件，最终把一条完整的 AssistantMessage 写入消息流。 */
async function streamAssistantResponse(
  context: AgentContext,
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
  emit: AgentEventSink,
): Promise<AssistantMessage> {
  let messages: AgentMessage[] = context.messages;
  if (config.transformContext) messages = await config.transformContext(messages, signal);
  const convert = config.convertToLlm ?? defaultConvertToLlm;
  const llmMessages = await convert(messages);
  const tools = (context.tools ?? []).map(toToolDefinition);

  const response = config.streamFn(
    config.model,
    { messages: llmMessages, tools },
    { signal, apiKey: config.apiKey },
  );

  let partial: AssistantMessage | null = null;
  let addedPartial = false;

  for await (const event of response) {
    switch (event.type) {
      case 'start': {
        partial = event.partial;
        context.messages.push(partial);
        addedPartial = true;
        await emit({ type: 'message_start', message: partial });
        break;
      }
      case 'text_delta':
      case 'thinking_delta': {
        if (partial) {
          partial = event.partial;
          context.messages[context.messages.length - 1] = partial;
          await emit({
            type: 'message_update',
            kind: event.type === 'text_delta' ? 'text' : 'thinking',
            text: event.delta,
          });
        }
        break;
      }
      case 'toolcall_end': {
        if (partial) {
          partial = event.partial;
          context.messages[context.messages.length - 1] = partial;
        }
        break;
      }
      case 'done':
      case 'error': {
        const final = event.message;
        if (addedPartial) {
          context.messages[context.messages.length - 1] = final;
        } else {
          context.messages.push(final);
          await emit({ type: 'message_start', message: final });
        }
        await emit({ type: 'message_end', message: final });
        return final;
      }
    }
  }

  // 防御：流既没有 done 也没有 error 就结束，按错误处理，避免循环空转
  const final: AssistantMessage = {
    role: 'assistant',
    content: [],
    stopReason: 'error',
    usage: EMPTY_USAGE,
    timestamp: Date.now(),
    errorMessage: '模型流意外结束（没有 done/error 事件）',
  };
  context.messages.push(final);
  await emit({ type: 'message_start', message: final });
  await emit({ type: 'message_end', message: final });
  return final;
}

// ─────────────────────────────── 工具执行 ───────────────────────────────

interface ExecutedToolCallBatch {
  messages: ToolResultMessage[];
  terminate: boolean;
}

interface FinalizedToolCallOutcome {
  toolCall: ToolCallContent;
  result: AgentToolResult;
  isError: boolean;
  durationMs?: number;
}

type PreparedToolCall = { kind: 'prepared'; toolCall: ToolCallContent; tool: AgentTool; args: Record<string, unknown> };
type ImmediateOutcome = { kind: 'immediate'; result: AgentToolResult; isError: boolean; terminate?: boolean };

async function executeToolCalls(
  context: AgentContext,
  assistantMessage: AssistantMessage,
  toolCalls: ToolCallContent[],
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
  emit: AgentEventSink,
): Promise<ExecutedToolCallBatch> {
  void assistantMessage;
  // 只要批里有任一工具声明为 sequential，整批改为串行（有副作用的工具不能并发）
  const hasSequential = toolCalls.some(
    (tc) => context.tools.find((t) => t.name === tc.name)?.executionMode === 'sequential',
  );
  if (config.toolExecution === 'sequential' || hasSequential) {
    return executeSequential(context, toolCalls, config, signal, emit);
  }
  return executeParallel(context, toolCalls, config, signal, emit);
}

async function executeSequential(
  context: AgentContext,
  toolCalls: ToolCallContent[],
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
  emit: AgentEventSink,
): Promise<ExecutedToolCallBatch> {
  const finalized: FinalizedToolCallOutcome[] = [];
  const messages: ToolResultMessage[] = [];
  for (const toolCall of toolCalls) {
    await emit({ type: 'tool_execution_start', toolCallId: toolCall.id, toolName: toolCall.name, args: toolCall.arguments });
    const preparation = await prepareToolCall(context, toolCall, config, signal);
    let outcome: FinalizedToolCallOutcome;
    if (preparation.kind === 'immediate') {
      outcome = { toolCall, result: preparation.result, isError: preparation.isError };
    } else {
      const executed = await executePreparedToolCall(preparation, signal, emitToolUpdate(toolCall, emit));
      outcome = await finalizeExecutedToolCall(preparation, executed, config, signal);
    }
    await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: outcome.isError, ...(outcome.durationMs !== undefined ? { durationMs: outcome.durationMs } : {}) });
    const msg = toToolResultMessage(outcome);
    await emitMessage(emit, msg, true);
    finalized.push(outcome);
    messages.push(msg);
  }
  return { messages, terminate: shouldTerminateToolBatch(finalized) };
}

async function executeParallel(
  context: AgentContext,
  toolCalls: ToolCallContent[],
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
  emit: AgentEventSink,
): Promise<ExecutedToolCallBatch> {
  type Entry = FinalizedToolCallOutcome | (() => Promise<FinalizedToolCallOutcome>);
  const entries: Entry[] = [];

  for (const toolCall of toolCalls) {
    await emit({ type: 'tool_execution_start', toolCallId: toolCall.id, toolName: toolCall.name, args: toolCall.arguments });
    const preparation = await prepareToolCall(context, toolCall, config, signal);
    if (preparation.kind === 'immediate') {
      const outcome: FinalizedToolCallOutcome = { toolCall, result: preparation.result, isError: preparation.isError };
      await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: outcome.isError });
      entries.push(outcome);
      continue;
    }
    entries.push(async () => {
      if (signal?.aborted) {
        const outcome: FinalizedToolCallOutcome = { toolCall, result: createErrorToolResult('Operation aborted'), isError: true };
        await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: true });
        return outcome;
      }
      const executed = await executePreparedToolCall(preparation, signal, emitToolUpdate(toolCall, emit));
      const outcome = await finalizeExecutedToolCall(preparation, executed, config, signal);
      await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: outcome.isError, ...(outcome.durationMs !== undefined ? { durationMs: outcome.durationMs } : {}) });
      return outcome;
    });
  }

  // 并发执行但结果保持原顺序（Promise.all 按输入顺序返回）
  const ordered = await Promise.all(entries.map((e) => (typeof e === 'function' ? e() : Promise.resolve(e))));
  const messages: ToolResultMessage[] = [];
  for (const outcome of ordered) {
    const msg = toToolResultMessage(outcome);
    await emitMessage(emit, msg, true);
    messages.push(msg);
  }
  return { messages, terminate: shouldTerminateToolBatch(ordered) };
}

/** prepare：中断检查 → 找工具 → 参数校验 → beforeToolCall（可阻断）。任何一步失败都转为 isError 结果。 */
async function prepareToolCall(
  context: AgentContext,
  toolCall: ToolCallContent,
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
): Promise<PreparedToolCall | ImmediateOutcome> {
  if (signal?.aborted) {
    return { kind: 'immediate', result: createErrorToolResult('Operation aborted'), isError: true };
  }
  const tool = context.tools.find((t) => t.name === toolCall.name);
  if (!tool) {
    return {
      kind: 'immediate',
      result: createErrorToolResult(config.missingToolError?.(toolCall) ?? `Tool ${toolCall.name} not found`),
      isError: true,
    };
  }
  try {
    const args = validateToolArguments(tool, toolCall.arguments);
    if (config.beforeToolCall) {
      const before = await config.beforeToolCall({ toolCall, args, tool }, signal);
      if (before?.block) {
        const result = createErrorToolResult(before.reason || 'Tool execution was blocked');
        if (before.terminate === true) result.terminate = true;
        return { kind: 'immediate', result, isError: true, terminate: before.terminate };
      }
    }
    return { kind: 'prepared', toolCall, tool, args };
  } catch (error) {
    return { kind: 'immediate', result: createErrorToolResult(error instanceof Error ? error.message : String(error)), isError: true };
  }
}

interface ExecutedToolCallOutcome {
  result: AgentToolResult;
  isError: boolean;
  durationMs: number;
}

/** execute：计时、捕获异常（工具抛错不外泄为循环崩溃）、把 partial update 转成事件。 */
async function executePreparedToolCall(
  prepared: PreparedToolCall,
  signal: AbortSignal | undefined,
  onUpdate: ToolUpdateCallback,
): Promise<ExecutedToolCallOutcome> {
  const startedAt = performance.now();
  const elapsed = () => Math.round(performance.now() - startedAt);
  try {
    const result = await prepared.tool.execute(prepared.toolCall.id, prepared.args, signal, onUpdate);
    return { result, isError: result.isError === true, durationMs: elapsed() };
  } catch (error) {
    const durationMs = elapsed();
    return { result: createErrorToolResult(error instanceof Error ? error.message : String(error)), isError: true, durationMs };
  }
}

/** finalize：afterToolCall 可改写 content / details / isError / terminate；钩子自身抛错则整体判失败。 */
async function finalizeExecutedToolCall(
  prepared: PreparedToolCall,
  executed: ExecutedToolCallOutcome,
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
): Promise<FinalizedToolCallOutcome> {
  let result = executed.result;
  let isError = executed.isError;
  if (config.afterToolCall) {
    try {
      const after = await config.afterToolCall(
        { toolCall: prepared.toolCall, args: prepared.args, result, isError },
        signal,
      );
      if (after) {
        result = {
          ...result,
          content: after.content ?? result.content,
          details: after.details ?? result.details,
          terminate: after.terminate ?? result.terminate,
        };
        isError = after.isError ?? isError;
      }
    } catch (error) {
      result = createErrorToolResult(error instanceof Error ? error.message : String(error));
      isError = true;
    }
  }
  return { toolCall: prepared.toolCall, result, isError, durationMs: executed.durationMs };
}

function emitToolUpdate(toolCall: ToolCallContent, emit: AgentEventSink): ToolUpdateCallback {
  return (partialResult) => {
    void emit({ type: 'tool_execution_update', toolCallId: toolCall.id, partialResult });
  };
}

function toToolResultMessage(outcome: FinalizedToolCallOutcome): ToolResultMessage {
  return createToolResultMessage(outcome.toolCall.id, outcome.toolCall.name, outcome.result.content ?? [], {
    isError: outcome.isError,
    terminate: outcome.result.terminate,
    durationMs: outcome.durationMs,
  });
}

function shouldTerminateToolBatch(outcomes: FinalizedToolCallOutcome[]): boolean {
  return outcomes.length > 0 && outcomes.every((o) => o.result.terminate === true);
}

/**
 * 截断保护（对照 failToolCallsFromTruncatedMessage）：
 * stopReason === 'length' 说明输出触达 token 上限，工具调用参数可能被截断。
 * 流式输出会把半截 JSON “救”成能解析的对象，所以绝不能执行——全部判失败，让模型重发。
 */
async function failToolCallsFromTruncatedMessage(
  toolCalls: ToolCallContent[],
  emit: AgentEventSink,
): Promise<ExecutedToolCallBatch> {
  const messages: ToolResultMessage[] = [];
  for (const toolCall of toolCalls) {
    await emit({ type: 'tool_execution_start', toolCallId: toolCall.id, toolName: toolCall.name, args: toolCall.arguments });
    const outcome: FinalizedToolCallOutcome = {
      toolCall,
      result: createErrorToolResult(
        `Tool call "${toolCall.name}" was not executed: the response hit the output token limit, so its arguments may be truncated. Re-issue the tool call with complete arguments.`,
      ),
      isError: true,
    };
    await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: true });
    const msg = toToolResultMessage(outcome);
    await emitMessage(emit, msg, true);
    messages.push(msg);
  }
  return { messages, terminate: false };
}

/** 供类型导出：工具参数 schema 在扩展里也会用到。 */
export type { JsonSchemaObject, ToolUpdateCallback, StopReason, AssistantContent };