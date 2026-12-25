// 上下文预算：结构化压缩 + 工具输出截断落盘。
// 对应真实仓库 session/compaction.ts 与 core/src/tool-output-store.ts。
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Message, SessionRecord } from './session.ts';
import { estimateTokens, nextId, truncate } from './util.ts';

export interface CompactionSettings {
  auto: boolean;
  buffer?: number;
  keepTokens: number;
}

export const DEFAULT_COMPACTION: CompactionSettings = { auto: true, keepTokens: 15000 };

export function compactionCeiling(window: number, settings: CompactionSettings): number {
  const buffer = settings.buffer ?? Math.max(Math.floor(window * 0.15), window >= 32000 ? 16000 : 0);
  return window - buffer;
}

export function messageTokens(message: Message): number {
  let total = 0;
  for (const part of message.parts) {
    if (part.type === 'text') total += estimateTokens(part.text);
    else if (part.type === 'tool_call') total += estimateTokens(JSON.stringify(part.input)) + 8;
    else if (part.type === 'tool_result') total += estimateTokens(part.output) + 8;
    else if (part.type === 'subagent') total += estimateTokens(part.text) + 8;
  }
  return total;
}

export function sessionTokens(messages: Message[]): number {
  return messages.reduce((sum, message) => sum + messageTokens(message), 0);
}

export function shouldCompact(tokens: number, window: number, settings: CompactionSettings): boolean {
  if (!settings.auto || window <= 0) return false;
  return tokens >= compactionCeiling(window, settings);
}

function textOf(message: Message): string {
  return message.parts
    .filter((part) => part.type === 'text')
    .map((part) => (part as any).text as string)
    .join('\n');
}

function filesOf(messages: Message[]): string[] {
  const files: string[] = [];
  for (const message of messages) {
    for (const part of message.parts) {
      if (part.type === 'tool_call') {
        const path = part.input?.path ?? part.input?.filePath;
        if (path && !files.includes(path)) files.push(path);
      }
    }
  }
  return files.slice(0, 15);
}

// 与真实模板同构：Objective / Requirements / Decisions / Work State / Next Move / Relevant Files / Important Context
export function summarize(messages: Message[], previous?: string): string {
  const users = messages.filter((message) => message.role === 'user').map(textOf).filter(Boolean);
  const assistants = messages.filter((message) => message.role === 'assistant').map(textOf).filter(Boolean);
  const toolCalls = messages.flatMap((message) => message.parts.filter((part) => part.type === 'tool_call')) as any[];
  const toolResults = messages.flatMap((message) => message.parts.filter((part) => part.type === 'tool_result')) as any[];
  const errors = toolResults.filter((part) => part.isError);
  const active = toolCalls.length ? `${toolCalls[toolCalls.length - 1].name}(${truncate(JSON.stringify(toolCalls[toolCalls.length - 1].input), 60)})` : 'none';
  const lines = [
    previous ? '[merged checkpoint: newer history wins]' : '[checkpoint]',
    `Objective: ${truncate(users[0] ?? 'unspecified', 120)}`,
    `Requirements: ${users.slice(1).map((text) => truncate(text, 80)).join(' | ') || 'none beyond objective'}`,
    `Decisions: ${assistants.map((text) => truncate(text, 80)).join(' | ') || 'none recorded'}`,
    'Work State:',
    `  Completed: ${toolCalls.length} tool call(s), ${toolResults.length} tool result(s)`,
    `  Active: ${active}`,
    `  Blocked: ${errors.length ? errors.map((part) => `${part.name}: ${truncate(part.output, 60)}`).join(' | ') : 'none'}`,
    `Next Move: ${truncate(assistants[assistants.length - 1] ?? 'continue the objective', 100)}`,
    `Relevant Files: ${filesOf(messages).join(', ') || 'none'}`,
    `Important Context: ${previous ? 'merged with previous checkpoint; kept only last 15 files' : 'AGENTS.md and environment details are re-sent separately, not summarized'}`,
  ];
  return lines.join('\n');
}

export interface CompactionResult {
  compacted: boolean;
  rounds: number;
  droppedMessages: number;
  keptMessages: number;
  summary: string;
}

export function compactSession(session: SessionRecord, options: { window: number; settings: CompactionSettings }): CompactionResult {
  const settings = options.settings;
  if (!shouldCompact(sessionTokens(session.messages), options.window, settings)) {
    return { compacted: false, rounds: session.compaction?.rounds ?? 0, droppedMessages: 0, keptMessages: session.messages.length, summary: session.compaction?.summary ?? '' };
  }
  const messages = session.messages;
  // 从最新的 exchange 往前累加，直到超过 keepTokens；保留段必须从一条 user 消息开始。
  let keptTokens = 0;
  let cutIndex = messages.length;
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const tokens = messageTokens(messages[i]);
    if (keptTokens + tokens > settings.keepTokens && cutIndex < messages.length) break;
    keptTokens += tokens;
    cutIndex = i;
  }
  while (cutIndex > 0 && messages[cutIndex]?.role !== 'user') cutIndex -= 1;

  const older = messages.slice(0, cutIndex);
  const previous = session.compaction;
  const rounds = (previous?.rounds ?? 0) + 1;
  const summary = summarize(previous ? [...messages.slice(0, cutIndex)] : older, previous?.summary);
  const upTo = older.length ? older[older.length - 1].id : messages[0].id;
  session.compaction = { summary, upTo, rounds };
  return {
    compacted: true,
    rounds,
    droppedMessages: older.length,
    keptMessages: messages.length - older.length,
    summary,
  };
}

export interface SpillResult {
  truncated: boolean;
  content: string;
  spilledPath?: string;
  originalLines: number;
  originalBytes: number;
}

// 真实实现：MAX_LINES=2000 / MAX_BYTES=50KB，超限头尾截断，其余落盘 7 天，只给模型路径。
export class ToolOutputStore {
  dir: string;
  displayPrefix: string;
  records: { id: string; displayPath: string; bytes: number; lines: number }[] = [];

  constructor(options: { dir: string; displayPrefix?: string }) {
    this.dir = options.dir;
    this.displayPrefix = options.displayPrefix ?? options.dir;
  }

  process(text: string, limits: { maxLines?: number; maxBytes?: number } = {}): SpillResult {
    const maxLines = limits.maxLines ?? 2000;
    const maxBytes = limits.maxBytes ?? 50 * 1024;
    const lines = text.split('\n');
    const bytes = Buffer.byteLength(text, 'utf8');
    if (lines.length <= maxLines && bytes <= maxBytes) {
      return { truncated: false, content: text, originalLines: lines.length, originalBytes: bytes };
    }
    const id = nextId('toolout');
    const file = join(this.dir, `${id}.log`);
    mkdirSync(this.dir, { recursive: true });
    writeFileSync(file, text, 'utf8');
    const displayPath = `${this.displayPrefix.replace(/\\/g, '/')}/${id}.log`;
    this.records.push({ id, displayPath, bytes, lines: lines.length });
    const half = Math.floor(maxLines / 2);
    const head = lines.slice(0, half).join('\n');
    const tail = lines.slice(-half).join('\n');
    const omitted = lines.length - half * 2;
    const content = `${head}\n... [${omitted} lines omitted; full output spilled to ${displayPath}] ...\n${tail}`;
    return { truncated: true, content, spilledPath: displayPath, originalLines: lines.length, originalBytes: bytes };
  }
}