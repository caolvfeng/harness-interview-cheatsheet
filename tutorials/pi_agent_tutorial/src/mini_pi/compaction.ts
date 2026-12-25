/**
 * 上下文压缩（对照 pi coding-agent 的 core/compaction/compaction.ts 与 session 中的压缩条目）。
 *
 * 真实 PI 在宿主层判断上下文是否超过“窗口 - 预留”，超过时调用模型把较早消息总结成
 * 结构化检查点，再把摘要与最近消息一起作为后续请求的上下文。本文件保留同样的语义：
 *   1. estimateContextTokens：粗略估算消息 token；
 *   2. shouldCompact：contextTokens > contextWindow - reserveTokens 时触发；
 *   3. compactMessages：调用传入的 streamFn 生成摘要，返回替换后的消息列表。
 * 与真实 PI 的差异：摘要以一条 user 消息保存在消息列表中，教学工程暂不写入会话文件。
 */

import {
  createUserMessage,
  getMessageText,
  type AgentMessage,
  type Message,
} from './messages.ts';
import type { Model, StreamFn } from './llm.ts';

export interface CompactionSettings {
  /** 给模型输出保留的 token 空间，默认 16384，与真实 PI 一致。 */
  reserveTokens: number;
  /** 压缩后至少保留的最近消息条数（按轮边界对齐）。 */
  keepRecentMessages: number;
}

export const DEFAULT_COMPACTION_SETTINGS: CompactionSettings = {
  reserveTokens: 16384,
  keepRecentMessages: 4,
};

export const SUMMARIZATION_PROMPT = `你正在为一段长对话生成上下文检查点摘要，供另一个模型继续完成任务。请按以下小节输出，保持简洁，保留精确的文件路径、函数名与报错信息：
## 目标
## 已完成
## 关键决定
## 待办与下一步`;

/** 粗略 token 估算：CJK 字符按 1 token，ASCII 按 4 字符 1 token。真实 PI 优先用模型返回的 Usage。 */
export function estimateTokens(text: string): number {
  let total = 0;
  for (const ch of text) {
    total += ch.charCodeAt(0) > 255 ? 1 : 0.25;
  }
  return Math.ceil(total);
}

export function estimateMessageTokens(message: AgentMessage): number {
  if (message.role === 'user' || message.role === 'system') {
    return estimateTokens(message.content) + 4;
  }
  if (message.role === 'assistant') {
    let total = 4;
    for (const block of message.content) {
      if (block.type === 'text') total += estimateTokens(block.text);
      else if (block.type === 'thinking') total += estimateTokens(block.thinking);
      else total += estimateTokens(JSON.stringify(block.arguments)) + estimateTokens(block.name);
    }
    return total;
  }
  return estimateTokens(message.content.map((c) => c.text).join('\n')) + 4;
}

export function estimateContextTokens(messages: readonly AgentMessage[]): number {
  let total = 0;
  for (const message of messages) total += estimateMessageTokens(message);
  return total;
}

export function shouldCompact(
  contextTokens: number,
  contextWindow: number,
  settings: CompactionSettings = DEFAULT_COMPACTION_SETTINGS,
): boolean {
  return contextTokens > contextWindow - settings.reserveTokens;
}

/** 找到保留区起始下标：从末尾往前留 keepRecentMessages 条，并对齐到 user 消息边界。 */
export function findCutPoint(messages: readonly AgentMessage[], keepRecentMessages: number): number {
  let remaining = keepRecentMessages;
  let cut = messages.length;
  for (let i = messages.length - 1; i >= 0 && remaining > 0; i--) {
    if (messages[i].role !== 'system') {
      remaining--;
      cut = i;
    }
  }
  while (cut < messages.length && messages[cut].role !== 'user') cut++;
  return cut;
}

export function formatTranscript(messages: readonly AgentMessage[]): string {
  return messages
    .filter((m) => m.role !== 'system')
    .map((m) => `[${m.role}] ${getMessageText(m)}`)
    .join('\n');
}

export interface CompactionResult {
  compacted: boolean;
  reason: 'compacted' | 'below_threshold' | 'summary_failed';
  tokensBefore: number;
  tokensAfter: number;
  summary?: string;
  messages: AgentMessage[];
}

export interface CompactOptions {
  messages: readonly AgentMessage[];
  model: Model;
  streamFn: StreamFn;
  settings?: Partial<CompactionSettings>;
  signal?: AbortSignal;
}

/**
 * 压缩消息列表。低于阈值时原样返回；摘要失败时也原样返回（不丢历史），由调用方决定重试或报错。
 */
export async function compactMessages(options: CompactOptions): Promise<CompactionResult> {
  const settings: CompactionSettings = { ...DEFAULT_COMPACTION_SETTINGS, ...(options.settings ?? {}) };
  const { messages, model, streamFn, signal } = options;
  const tokensBefore = estimateContextTokens(messages);
  if (!shouldCompact(tokensBefore, model.contextWindow, settings)) {
    return { compacted: false, reason: 'below_threshold', tokensBefore, tokensAfter: tokensBefore, messages: [...messages] };
  }

  const cut = findCutPoint(messages, settings.keepRecentMessages);
  const systemMessages = messages.filter((m) => m.role === 'system');
  const older = messages.slice(0, cut).filter((m) => m.role !== 'system');
  const kept = messages.slice(cut);
  if (older.length === 0) {
    return { compacted: false, reason: 'below_threshold', tokensBefore, tokensAfter: tokensBefore, messages: [...messages] };
  }

  const transcript = formatTranscript(older);
  const request: { messages: Message[] } = {
    messages: [createUserMessage(`${SUMMARIZATION_PROMPT}\n\n<conversation>\n${transcript}\n</conversation>`)],
  };
  let summary = '';
  let failed = false;
  for await (const event of streamFn(model, { messages: request.messages, tools: [] }, { signal })) {
    if (event.type === 'text_delta') summary += event.delta;
    else if (event.type === 'error') failed = true;
    else if (event.type === 'done') {
      const text = event.message.content
        .filter((b) => b.type === 'text')
        .map((b) => (b.type === 'text' ? b.text : ''))
        .join('');
      if (text.trim()) summary = text;
    }
  }
  if (failed || summary.trim().length === 0) {
    return { compacted: false, reason: 'summary_failed', tokensBefore, tokensAfter: tokensBefore, messages: [...messages] };
  }

  const summaryMessage = createUserMessage(`[上下文压缩摘要]\n${summary.trim()}`);
  const next: AgentMessage[] = [...systemMessages, summaryMessage, ...kept];
  const tokensAfter = estimateContextTokens(next);
  return { compacted: true, reason: 'compacted', tokensBefore, tokensAfter, summary: summary.trim(), messages: next };
}