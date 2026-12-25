// Compaction：把过长的历史折叠成一条 context_compaction 摘要 item，保留尾部近期消息。
// 对应真实 codex：
//   - codex-rs/core/src/compact.rs:267（run_compact_task_inner：采样 → 摘要 → 替换历史）
//   - codex-rs/core/src/compact.rs:787（保留近期用户消息，摘要作为最后一条 ContextualUserFragment 追加）
//   - codex-rs/core/src/session/async_compaction.rs:61（maybe_start：阈值触发后台压缩）
//   - codex-rs/core/src/session/compaction_replacement.rs:75（suffix 保留、prefix 重建后替换历史）
// 教学版摘要**确定性抽取**，不调用模型；真实实现由一次专门的摘要采样生成。

import { nextId, now, truncateLine } from './util.ts';
import type { EventLog } from './protocol.ts';
import type { Item, Thread, Turn } from './thread.ts';
import { autoCompactWindow, historyTokens, shouldAutoCompact } from './tokens.ts';
import type { CompactWindow } from './tokens.ts';

// 交接摘要的六个字段：真实摘要提示词要求「进度/决策/约束/下一步/关键数据」
// （prompts/templates/compact/prompt.md），教学版拆成可断言的结构化字段。
export interface CompactionSummary {
  objective: string;
  progress: string;
  decisions: string;
  nextSteps: string;
  files: string;
  constraints: string;
}

const FIELD_LIMIT = 200;

// 从历史 item 确定性抽取摘要；不调模型，字段为空时给空串。
export function summarizeHistory(items: Item[]): CompactionSummary {
  const userMessages = items.filter((item) => item.type === 'user_message').map((item) => item.text ?? '');
  const agentMessages = items.filter((item) => item.type === 'agent_message').map((item) => item.text ?? '');
  const toolCalls = items.filter((item) => item.type === 'tool_call');
  const errors = items.filter((item) => item.type === 'error' || item.success === false);
  const fileChanges = items.flatMap((item) => item.changes ?? []);

  const objective = truncateLine(userMessages[0] ?? '', FIELD_LIMIT);
  const progress = truncateLine(
    [...agentMessages.map((text) => `assistant: ${text}`), ...toolCalls.map((call) => `tool: ${call.toolName ?? ''}`)].join('\n'),
    FIELD_LIMIT,
  );
  const decisions = truncateLine(errors.map((error) => error.text ?? error.output ?? '').join('\n'), FIELD_LIMIT);
  const nextSteps = truncateLine(agentMessages[agentMessages.length - 1] ?? '', FIELD_LIMIT);
  const files = [...new Set(fileChanges.map((change) => `${change.kind} ${change.path}`))].join(', ');
  const constraints = truncateLine(userMessages.slice(1).join('\n'), FIELD_LIMIT);

  return { objective, progress, decisions, nextSteps, files, constraints };
}

// 把结构化摘要渲染成模型可读的交接文本，作为 developer 消息注入。
export function formatCompactionSummary(summary: CompactionSummary): string {
  return [
    '<handoff_summary>',
    `Objective: ${summary.objective}`,
    `Progress: ${summary.progress}`,
    `Decisions: ${summary.decisions}`,
    `Next steps: ${summary.nextSteps}`,
    `Files: ${summary.files}`,
    `Constraints: ${summary.constraints}`,
    '</handoff_summary>',
  ].join('\n');
}

function mergeSummaries(old: CompactionSummary, next: CompactionSummary): CompactionSummary {
  // 二次压缩：旧摘要保留下来的目标/文件/约束不丢，进度与决策合并，下一步取最新。
  const union = (a: string, b: string) => {
    const pieces = (text: string) =>
      text
        .split(/[\n,]+/)
        .map((entry) => entry.trim())
        .filter(Boolean);
    return [...new Set([...pieces(a), ...pieces(b)])].join(', ');
  };
  const mergeLines = (a: string, b: string) => {
    const lines = (text: string) =>
      text
        .split('\n')
        .map((entry) => entry.trim())
        .filter(Boolean);
    return [...new Set([...lines(a), ...lines(b)])].join('\n');
  };
  return {
    objective: old.objective || next.objective,
    progress: mergeLines(old.progress, next.progress),
    decisions: union(old.decisions, next.decisions),
    nextSteps: next.nextSteps || old.nextSteps,
    files: union(old.files, next.files),
    constraints: union(old.constraints, next.constraints),
  };
}

export interface CompactionRecord {
  turnId: string;
  source: 'auto' | 'manual';
  replacedCount: number;
  summaryChars: number;
}

export interface CompactorOptions {
  contextWindow?: number;
  keepRecentItems?: number;
  reservePercent?: number;
  events?: EventLog;
}

// 压缩器：实现 loop.ts 的 CompactorLike 接口。maybeCompact 在每轮模型请求前检查阈值；
// compactNow 手动强制压缩，折叠除最近 keepRecentItems 条外的历史。
export class Compactor {
  readonly window: CompactWindow;
  private readonly keepRecentItems: number;
  private readonly events?: EventLog;
  compactions: CompactionRecord[] = [];

  constructor(options?: CompactorOptions) {
    this.window = autoCompactWindow(options?.contextWindow, { reservePercent: options?.reservePercent });
    this.keepRecentItems = options?.keepRecentItems ?? 4;
    this.events = options?.events;
  }

  // 自动压缩：历史 token 达到 autoCompactAt 才压；返回是否发生了压缩。
  async maybeCompact(thread: Thread, turn: Turn): Promise<boolean> {
    const items = thread.turns.flatMap((entry) => entry.items);
    if (shouldAutoCompact(historyTokens(items), this.window)) {
      await this.compactNow(thread, turn, 'auto');
      return true;
    }
    return false;
  }

  // 手动压缩：把除最近 keepRecentItems 条外的 item 折叠成一条 context_compaction。
  // 已有旧摘要时把旧字段带入新摘要（二次压缩/合并）。
  async compactNow(thread: Thread, turn: Turn, source: 'auto' | 'manual' = 'manual'): Promise<boolean> {
    const items = thread.turns.flatMap((entry) => entry.items);
    const nonCompaction = items.filter((item) => item.type !== 'context_compaction');
    const keep = Math.min(this.keepRecentItems, nonCompaction.length);
    const candidates = nonCompaction.slice(0, Math.max(0, nonCompaction.length - keep));
    if (candidates.length === 0) return false;

    const previous = items.findLast((item) => item.type === 'context_compaction');
    const oldSummary: CompactionSummary | undefined = previous ? parseStoredSummary(previous.summary ?? '') : undefined;
    const nextSummary = summarizeHistory(candidates);
    const merged = oldSummary ? mergeSummaries(oldSummary, nextSummary) : nextSummary;
    const summaryText = formatCompactionSummary(merged);

    const compactionItem: Item = {
      id: nextId('item'),
      type: 'context_compaction',
      turnId: turn.id,
      createdAt: now(),
      summary: summaryText,
      replacedItemIds: candidates.map((item) => item.id),
    };
    turn.items.push(compactionItem);

    const replacedCount = candidates.length;
    const summaryChars = summaryText.length;
    this.compactions.push({ turnId: turn.id, source, replacedCount, summaryChars });
    this.events?.emit(
      thread.id,
      'context_compacted',
      { source, replacedCount, summaryChars, replacedItemIds: compactionItem.replacedItemIds },
      turn.id,
    );
    return true;
  }
}

// 把 formatCompactionSummary 产出的文本反解回结构化字段，供二次压缩合并使用。
function parseStoredSummary(text: string): CompactionSummary {
  const lines = text.split('\n');
  const pick = (label: string) => {
    const line = lines.find((entry) => entry.startsWith(`${label}: `));
    return line ? line.slice(label.length + 2) : '';
  };
  return {
    objective: pick('Objective'),
    progress: pick('Progress'),
    decisions: pick('Decisions'),
    nextSteps: pick('Next steps'),
    files: pick('Files'),
    constraints: pick('Constraints'),
  };
}

// 给 ThreadManager.compactRunner 用：Op::compact 到达时调用的执行器。
export function createCompactRunner(compactor: Compactor): (thread: Thread, turn: Turn) => Promise<boolean> {
  return (thread: Thread, turn: Turn) => compactor.compactNow(thread, turn, 'manual');
}
