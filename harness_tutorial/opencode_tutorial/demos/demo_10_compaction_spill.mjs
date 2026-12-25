// 第 10 章：结构化压缩（保留尾部 keep tokens + 摘要七字段 + 二次合并）与工具输出截断落盘。
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMiniOpenCode, compactSession, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '10_compaction_spill';

export async function run() {
  resetIdCounter();
  const here = dirname(fileURLToPath(import.meta.url));
  const rt = await createMiniOpenCode({
    compaction: { window: 300, settings: { auto: true, buffer: 120, keepTokens: 80 } },
  });
  const settings = rt.runner.deps.compaction.settings;

  // 手工构造会话消息：每 4 个字符约等于 1 token
  const session = rt.store.create({ title: 'compaction', model: 'scripted/x' });
  rt.store.addMessage(session.id, 'user', [{ type: 'text', text: 'Build a CLI that greets the user. ' + 'x'.repeat(360) }]);
  rt.store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'Plan: create cli.js and test it. ' + 'y'.repeat(360) }]);
  rt.store.addMessage(session.id, 'user', [{ type: 'text', text: 'Add a --loud flag. ' + 'z'.repeat(180) }]);
  rt.store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'Added --loud in cli.js. ' + 'w'.repeat(180) }]);

  const first = compactSession(session, { window: 300, settings });
  const projectedAfterFirst = rt.store.project(session.id).map((message) => message.role);

  // 继续对话，触发第二次压缩：旧摘要被合并成一份新 checkpoint
  rt.store.addMessage(session.id, 'user', [{ type: 'text', text: 'Now add tests. ' + 'a'.repeat(380) }]);
  rt.store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'Tests added. ' + 'b'.repeat(380) }]);
  const second = compactSession(session, { window: 300, settings });
  const projectedAfterSecond = rt.store.project(session.id).map((message) => message.role);

  // 工具输出：2500 行 / 超 50KB → 头尾各留 1000 行，其余落盘，只把路径给模型
  const spillDir = join(here, '..', 'outputs', 'spill');
  rt.outputStore.dir = spillDir;
  rt.outputStore.displayPrefix = 'outputs/spill';
  const big = Array.from({ length: 2500 }, (_, i) => `line ${String(i + 1).padStart(4, '0')}: ${'payload '.repeat(6)}`).join('\n');
  const spilled = rt.outputStore.process(big);
  const small = rt.outputStore.process('two lines\nonly');

  return {
    ceiling: { window: 300, buffer: 120, effectiveCeiling: 180 },
    firstCompaction: { compacted: first.compacted, rounds: first.rounds, droppedMessages: first.droppedMessages, keptMessages: first.keptMessages },
    summaryFields: first.summary.split('\n').filter((line) => /^(Objective|Requirements|Decisions|Work State|Next Move|Relevant Files|Important Context):/.test(line.trim())).map((line) => line.split(':')[0].trim()),
    projectedAfterFirst,
    secondCompaction: { rounds: second.rounds, runsInOneCall: second.compacted, mergedHeader: second.summary.split('\n')[0] },
    projectedAfterSecond,
    spill: {
      truncated: spilled.truncated,
      originalLines: spilled.originalLines,
      spilledPath: spilled.spilledPath,
      contentHasHead: spilled.content.startsWith('line 0001'),
      contentHasTail: spilled.content.includes('line 2500'),
      omittedMarker: spilled.content.split('\n').find((line) => line.includes('lines omitted')),
      smallUntouched: small.truncated === false && small.content === 'two lines\nonly',
    },
    lesson: '压缩不删历史事件：原始消息仍在 session 里，只是投影时换成“一条摘要 + 尾部 exchange”；工具输出超限则头尾截断并落盘',
  };
}