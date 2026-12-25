// 第 10 章：Token 预算与 auto-compaction 窗口——阈值算法、历史估算与触发判断
import { resetIdCounter, ThreadStore, userMessageItem, toolCallItem, nextId, now } from '../mini_codex/index.ts';
import { autoCompactWindow, estimateItemTokens, historyTokens, shouldAutoCompact, lastTurnUsedTokens } from '../mini_codex/tokens.ts';

export const name = '10_token_budget';

export async function run() {
  resetIdCounter();

  // 两个常见窗口的预算区间：reserve 为输出/工具开销余量，autoCompactAt 为压缩阈值。
  const window128 = autoCompactWindow(128_000);
  const window272 = autoCompactWindow(272_000);

  const store = new ThreadStore();
  const thread = store.create({ cwd: '/workspace' });
  const turn = store.addTurn(thread.id);

  const items = [
    userMessageItem(turn.id, [{ type: 'text', text: 'x'.repeat(400) }]),
    toolCallItem(turn.id, 'call_1', 'shell', JSON.stringify({ command: 'npm test' })),
    {
      id: nextId('item'),
      type: 'tool_result',
      turnId: turn.id,
      createdAt: now(),
      callId: 'call_1',
      output: 'y'.repeat(800),
    },
  ];
  for (const item of items) store.addItem(thread.id, turn.id, item);
  store.addUsage(thread.id, turn.id, 12345, 678);

  const used = historyTokens(items);

  return {
    lesson:
      '自动压缩阈值默认取模型窗口的 90%（reserve 为预留余量）；历史 token 用「文本+参数+输出」逐项近似求和，达到阈值即触发压缩。',
    windows: {
      '128k': window128,
      '272k': window272,
    },
    itemEstimates: items.map((item) => ({ type: item.type, tokens: estimateItemTokens(item) })),
    historyTokens: used,
    lastTurnInputTokens: lastTurnUsedTokens(thread),
    wouldCompact: shouldAutoCompact(used, window128),
  };
}
