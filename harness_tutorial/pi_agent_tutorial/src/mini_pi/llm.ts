/**
 * 供应商层（对照 packages/ai）：模型描述、流式事件与可插拔的 StreamFn。
 *
 * 真实 pi-ai 把 40 多家供应商的差异藏在一个统一的流式接口后面，使用方只依赖
 * StreamFn 这一个函数类型。本文件保留同样的抽象：只要换掉 streamFn，
 * 就能把 MockLLM 换成真实模型，而 Agent Loop 一行不改。
 */

import {
  createAssistantMessage,
  type AssistantMessage,
  type AssistantContent,
  type Message,
  type StopReason,
  type TextContent,
  type ToolCallContent,
  type Usage,
} from './messages.ts';
import type { ToolDefinition } from './tools.ts';

/** 模型描述（对照 pi-ai 的 Model 类型，这里只保留教学必需字段）。 */
export interface Model {
  id: string;
  name: string;
  provider: string;
  api: string;
  contextWindow: number;
  maxTokens: number;
  reasoning: boolean;
  cost: { input: number; output: number };
}

export function createModel(overrides: Partial<Model> = {}): Model {
  return {
    id: 'mock-model',
    name: 'Mock Model',
    provider: 'mock',
    api: 'mock',
    contextWindow: 128000,
    maxTokens: 4096,
    reasoning: false,
    cost: { input: 0, output: 0 },
    ...overrides,
  };
}

/** 一次 LLM 调用的输入：消息列表 + 当前对模型可见的工具声明。 */
export interface LLMRequest {
  messages: Message[];
  tools: ToolDefinition[];
}

export interface StreamOptions {
  signal?: AbortSignal;
  apiKey?: string;
}

/** 流式事件（真实 pi-ai 事件更细，这里合并为 5 类，语义对齐）。 */
export type ProviderEvent =
  | { type: 'start'; partial: AssistantMessage }
  | { type: 'text_delta'; delta: string; partial: AssistantMessage }
  | { type: 'thinking_delta'; delta: string; partial: AssistantMessage }
  | { type: 'toolcall_end'; toolCall: ToolCallContent; partial: AssistantMessage }
  | { type: 'done'; message: AssistantMessage }
  | { type: 'error'; message: AssistantMessage };

/** 所有模型适配器都要实现的唯一函数类型。 */
export type StreamFn = (
  model: Model,
  request: LLMRequest,
  options?: StreamOptions,
) => AsyncIterable<ProviderEvent>;

/** MockLLM 的一“幕”剧本：一次模型调用返回什么，完全由剧本决定。 */
export interface MockTurn {
  thought?: string;
  text?: string;
  toolCalls?: Array<{ name: string; arguments?: Record<string, unknown>; id?: string }>;
  stopReason?: StopReason;
  usage?: Partial<Usage>;
  errorMessage?: string;
  /** 流式输出前的延迟（毫秒），用于演示中断（abort）。 */
  delayMs?: number;
}

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (ms <= 0) return resolve();
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener(
      'abort',
      () => {
        clearTimeout(timer);
        resolve();
      },
      { once: true },
    );
  });
}

/**
 * 确定性 MockLLM：按调用次序从剧本取一幕，逐块产出流式事件。
 * 无网络、无密钥、无随机数，测试与 demo 的输出因此可以逐字断言。
 */
export class MockLLM {
  readonly script: MockTurn[];
  callCount = 0;
  /** 每次调用收到的请求快照，供测试断言“模型到底看到了什么”。 */
  readonly requests: LLMRequest[] = [];
  readonly streamFn: StreamFn;

  constructor(script: MockTurn[] = []) {
    this.script = script;
    this.streamFn = (model, request, options) => this.#stream(model, request, options);
  }

  async *#stream(model: Model, request: LLMRequest, options?: StreamOptions): AsyncIterable<ProviderEvent> {
    const index = this.callCount++;
    this.requests.push(request);
    const turn: MockTurn = this.script[index] ?? { text: '（剧本已执行完毕，任务结束）' };

    // 触发 start：此时 partial 只有空的 content 数组
    let partial = createAssistantMessage([], { stopReason: 'stop' });
    yield { type: 'start', partial };

    if (turn.delayMs) await sleep(turn.delayMs, options?.signal);

    if (options?.signal?.aborted) {
      const aborted = createAssistantMessage([], { stopReason: 'aborted', errorMessage: '请求已被中断' });
      yield { type: 'error', message: aborted };
      return;
    }

    // 思考块（模拟 reasoning 模型）
    if (turn.thought) {
      const thinking = { type: 'thinking' as const, thinking: '' };
      partial = createAssistantMessage([thinking], { stopReason: 'stop' });
      for (const piece of chunk(turn.thought)) {
        thinking.thinking += piece;
        partial = createAssistantMessage([{ ...thinking }], { stopReason: 'stop' });
        yield { type: 'thinking_delta', delta: piece, partial };
      }
    }

    // 文本块
    let textBlock: TextContent | null = null;
    if (turn.text) {
      textBlock = { type: 'text', text: '' };
      const blocks: AssistantContent[] = [...partial.content, textBlock];
      partial = createAssistantMessage(blocks, { stopReason: 'stop' });
      for (const piece of chunk(turn.text)) {
        textBlock.text += piece;
        partial = createAssistantMessage([...partial.content], { stopReason: 'stop' });
        yield { type: 'text_delta', delta: piece, partial };
      }
    }

    // 工具调用块（每个调用一次性完成，id 缺省时由调用序号生成）
    for (let i = 0; i < (turn.toolCalls?.length ?? 0); i++) {
      const spec = turn.toolCalls![i];
      const toolCall: ToolCallContent = {
        type: 'toolCall',
        id: spec.id ?? `call_${index}_${i}`,
        name: spec.name,
        arguments: spec.arguments ?? {},
      };
      partial = createAssistantMessage([...partial.content, toolCall], { stopReason: 'stop' });
      yield { type: 'toolcall_end', toolCall, partial };
    }

    // 最终消息：带 stopReason 与用量；error 类型产出 error 事件
    const final = createAssistantMessage(partial.content, {
      stopReason: turn.stopReason ?? 'stop',
      usage: turn.usage,
      errorMessage: turn.errorMessage,
    });
    if (final.stopReason === 'error') {
      yield { type: 'error', message: final };
    } else {
      yield { type: 'done', message: final };
    }
    void model;
  }
}

/** 把文本切成小块，模拟模型逐 token 流式输出。 */
export function chunk(text: string, size = 4): string[] {
  const pieces: string[] = [];
  for (let i = 0; i < text.length; i += size) pieces.push(text.slice(i, i + size));
  return pieces;
}

/**
 * EchoLLM：把最后一条用户消息原样回显，用于 RPC 演示与 CLI 联调。
 * 同样实现 StreamFn，可随时替换 MockLLM。
 */
export class EchoLLM {
  callCount = 0;
  readonly streamFn: StreamFn;

  constructor(prefix = '收到') {
    this.streamFn = (_model, request) => this.#stream(prefix, request);
  }

  async *#stream(prefix: string, request: LLMRequest): AsyncIterable<ProviderEvent> {
    this.callCount++;
    const lastUser = [...request.messages].reverse().find((m) => m.role === 'user');
    const text = `${prefix}: ${lastUser && lastUser.role === 'user' ? lastUser.content : ''}`;
    let partial: AssistantMessage = createAssistantMessage([], { stopReason: 'stop' });
    yield { type: 'start', partial };
    for (const piece of chunk(text, 8)) {
      const block: TextContent = { type: 'text', text: piece };
      partial = createAssistantMessage([...partial.content, block], { stopReason: 'stop' });
      yield { type: 'text_delta', delta: piece, partial };
    }
    const final = createAssistantMessage([{ type: 'text', text }], {
      stopReason: 'stop',
      usage: { input: 10, output: 10 },
    });
    yield { type: 'done', message: final };
  }
}