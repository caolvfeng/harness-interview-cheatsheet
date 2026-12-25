// Token 预算与 auto-compaction 窗口：估算历史占用、计算压缩阈值、判断是否该压缩。
// 对应真实 codex：
//   - codex-rs/core/src/state/auto_compact_window.rs:33-44（AutoCompactWindow：追踪窗口 id 与
//     prefill 基线，本身不做阈值计算；教学版把窗口状态压缩成 CompactWindow 一个结构）
//   - codex-rs/protocol/src/openai_models.rs:621-625（usable_context_window = window*percent/100，默认 95%）
//   - codex-rs/protocol/src/openai_models.rs:627-638（auto_compact_token_limit 默认 = window*9/10，即 90%）
//   - codex-rs/core/src/session/context_window.rs:143-145（full window limit = window*effective_percent/100）
// 教学版用 util.ts 的 approxTokens（4 字符 ≈ 1 token）做单调、确定的近似估算，
// 真实实现走模型 tokenizer 精确计数。

import { approxTokens } from './util.ts';
import type { Item, Thread } from './thread.ts';

// 一个压缩窗口的预算区间：contextWindow 为模型标称窗口；reserve 为留给输出/工具开销的余量；
// autoCompactAt 为触发自动压缩的输入 token 阈值。
export interface CompactWindow {
  contextWindow: number;
  reserve: number;
  autoCompactAt: number;
}

const DEFAULT_CONTEXT_WINDOW = 128_000;
// 与真实默认 effective_context_window_percent=95 对齐：reservePercent = 100 - 95 = 5。
const DEFAULT_RESERVE_PERCENT = 5;
// 真实默认自动压缩阈值 = 窗口的 90%（openai_models.rs:630）。
const AUTO_COMPACT_RATIO_NUM = 9;
const AUTO_COMPACT_RATIO_DEN = 10;

// 计算压缩窗口：reserve = 窗口 × reservePercent / 100（下限 minReserve）；
// autoCompactAt = 窗口 × 9 / 10（向下取整）。
export function autoCompactWindow(
  contextWindow: number = DEFAULT_CONTEXT_WINDOW,
  opts?: { reservePercent?: number; minReserve?: number },
): CompactWindow {
  const reservePercent = opts?.reservePercent ?? DEFAULT_RESERVE_PERCENT;
  const minReserve = opts?.minReserve ?? 0;
  const reserve = Math.max(minReserve, Math.floor((contextWindow * reservePercent) / 100));
  const autoCompactAt = Math.floor((contextWindow * AUTO_COMPACT_RATIO_NUM) / AUTO_COMPACT_RATIO_DEN);
  return { contextWindow, reserve, autoCompactAt };
}

// 单条 item 的 token 估算：文本、工具参数、工具输出、命令、摘要、文件变更路径都计入。
export function estimateItemTokens(item: Item): number {
  let total = 0;
  if (item.text) total += approxTokens(item.text);
  if (item.output) total += approxTokens(item.output);
  if (item.arguments) total += approxTokens(item.arguments);
  if (item.command) total += approxTokens(item.command);
  if (item.summary) total += approxTokens(item.summary);
  if (item.changes) {
    for (const change of item.changes) total += approxTokens(`${change.path} ${change.kind}`);
  }
  return total;
}

// 整段历史的 token 估算（压缩决策就拿这个数和 autoCompactAt 比较）。
export function historyTokens(items: Item[]): number {
  return items.reduce((sum, item) => sum + estimateItemTokens(item), 0);
}

// 占用达到阈值即触发自动压缩；相等也算触发（真实实现为 saturating_add 后比较，无留余量重试）。
export function shouldAutoCompact(usedTokens: number, window: CompactWindow): boolean {
  return usedTokens >= window.autoCompactAt;
}

// 最近一个 turn 的输入 token 用量（真实 codex 记录在 TokenUsage.input_tokens）。
export function lastTurnUsedTokens(thread: Thread): number {
  const last = thread.turns[thread.turns.length - 1];
  return last ? last.tokenUsage.inputTokens : 0;
}
