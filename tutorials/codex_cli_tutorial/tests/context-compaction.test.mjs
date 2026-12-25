// 上下文与压缩组测试：指令源哈希、AGENTS.md 层级发现、环境上下文、token 预算、
// 摘要抽取、压缩替换、二次压缩合并、自动压缩阈值触发。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  userMessageItem,
  agentMessageItem,
  errorItem,
} from '../mini_codex/index.ts';
import { createContextBuilder } from '../mini_codex/context.ts';
import { discoverAgentsMd, mergeAgentsMd } from '../mini_codex/agents_md.ts';
import { buildEnvironmentContext, formatEnvironmentContext, compareEnvironment } from '../mini_codex/environment.ts';
import { autoCompactWindow, estimateItemTokens, historyTokens, shouldAutoCompact } from '../mini_codex/tokens.ts';
import { summarizeHistory, formatCompactionSummary, Compactor } from '../mini_codex/compact.ts';

function seedThread(store, itemCount) {
  const thread = store.create({ cwd: '/workspace' });
  const turn = store.addTurn(thread.id);
  for (let index = 0; index < itemCount; index += 1) {
    store.addItem(thread.id, turn.id, userMessageItem(turn.id, [{ type: 'text', text: `任务 ${index}：核对报表导出` }]));
    store.addItem(thread.id, turn.id, agentMessageItem(turn.id, `已完成第 ${index} 步。`));
  }
  return { thread, turn };
}

test('context 指令源哈希与 reconcile 增量检测', async () => {
  resetIdCounter();
  const context = createContextBuilder({
    environment: { cwd: '/workspace', shell: 'bash', approvalPolicy: 'on-request', sandbox: 'workspace-write', networkAccess: 'restricted', writableRoots: ['/workspace'] },
    agentsMd: '规则 A：先跑测试。',
  });
  const store = new ThreadStore();
  const { thread, turn } = seedThread(store, 1);
  context.build(thread, turn);

  const sources = context.sources();
  assert.deepEqual(sources.map((source) => source.name), ['base', 'environment', 'agents_md']);
  assert.ok(sources.every((source) => source.hash.length === 8 && source.chars > 0));
  assert.deepEqual(context.reconcile(thread).changed, []);

  context.refreshAgentsMd('规则 B：禁止提交调试日志。');
  const reconcile = context.reconcile(thread);
  assert.deepEqual(reconcile.changed, ['agents_md']);
  assert.ok(reconcile.appended && reconcile.appended.includes('AGENTS.md'));
});

test('AGENTS.md 层级顺序（home → repo-root → subdir）与单文件截断', async () => {
  resetIdCounter();
  const files = {
    '/home/user/.codex/AGENTS.md': '全局规则：提交前先跑 lint。',
    '/workspace/AGENTS.md': '仓库规则：README 随功能更新。',
    '/workspace/pkg/AGENTS.md': '包规则：公开 API 写注释。',
    '/workspace/pkg/sub/AGENTS.md': '子目录规则：只导出稳定接口。',
  };
  const found = discoverAgentsMd(files, '/workspace/pkg/sub', { home: '/home/user' });
  assert.deepEqual(found.map((file) => file.scope), ['home', 'repo-root', 'subdir', 'subdir']);
  assert.ok(mergeAgentsMd(found).includes('Source: /workspace/AGENTS.md'));

  const truncated = discoverAgentsMd({ '/workspace/AGENTS.md': 'z'.repeat(1000) }, '/workspace', { maxBytes: 120 });
  assert.equal(truncated[0].truncated, true);
  assert.equal(truncated[0].bytes, 1000);
  assert.equal(truncated[0].content.length, 120);
});

test('环境上下文构造、渲染与逐字段对比', async () => {
  resetIdCounter();
  const store = new ThreadStore();
  const thread = store.create({ cwd: '/workspace', approvalPolicy: 'on-request', sandbox: 'read-only' });
  const env = buildEnvironmentContext(thread);
  assert.equal(env.networkAccess, 'none');
  assert.deepEqual(env.writableRoots, ['/workspace']);

  const formatted = formatEnvironmentContext(env);
  assert.ok(formatted.includes('<environment_context>') && formatted.includes('<sandbox>read-only</sandbox>'));

  const next = { ...env, sandbox: 'workspace-write', cwd: '/workspace/pkg' };
  const diff = compareEnvironment(env, next);
  assert.equal(diff.changed, true);
  assert.ok(diff.changes.some((change) => change.startsWith('sandbox:')));
  assert.ok(diff.changes.some((change) => change.startsWith('cwd:')));
});

test('autoCompactWindow 阈值算法与 shouldAutoCompact 边界', async () => {
  resetIdCounter();
  const window128 = autoCompactWindow(128_000);
  assert.equal(window128.reserve, 6_400);
  assert.equal(window128.autoCompactAt, 115_200);
  assert.equal(shouldAutoCompact(115_200, window128), true);
  assert.equal(shouldAutoCompact(115_199, window128), false);

  const window272 = autoCompactWindow(272_000);
  assert.equal(window272.reserve, 13_600);
  assert.equal(window272.autoCompactAt, 244_800);
});

test('摘要抽取与格式化：目标/进度/决策/约束分字段落位', async () => {
  resetIdCounter();
  const store = new ThreadStore();
  const turn = store.addTurn(store.create({}).id);
  const items = [
    userMessageItem(turn.id, [{ type: 'text', text: '修一下报表导出口径' }]),
    agentMessageItem(turn.id, '已定位到导出函数。'),
    errorItem(turn.id, '测试失败：断言 12 不等于 10'),
  ];
  const summary = summarizeHistory(items);
  assert.ok(summary.objective.includes('报表导出'));
  assert.ok(summary.progress.includes('导出函数'));
  assert.ok(summary.decisions.includes('断言'));

  const text = formatCompactionSummary(summary);
  assert.ok(text.includes('Objective:') && text.includes('Constraints:'));
  assert.equal(estimateItemTokens(items[1]), historyTokens([items[1]]));
});

test('compactNow 生成 replacedItemIds，压缩后输入首条为 developer 摘要', async () => {
  resetIdCounter();
  const store = new ThreadStore();
  const { thread, turn } = seedThread(store, 3);
  const compactor = new Compactor({ contextWindow: 4000, keepRecentItems: 2 });
  const ok = await compactor.compactNow(thread, turn);
  assert.equal(ok, true);

  const summaryItem = turn.items.find((item) => item.type === 'context_compaction');
  assert.equal(summaryItem.replacedItemIds.length, 4);

  const bundle = createContextBuilder({}).build(thread, turn);
  assert.equal(bundle.input[0].role, 'developer');
  assert.ok(bundle.input[0].text.includes('<compacted_summary>'));
  // 尾部两条消息保留进模型输入。
  const tail = bundle.input.filter((item) => item.type === 'message');
  assert.equal(tail.length, 3); // 摘要 developer + 尾部 user/assistant 各一条
});

test('二次压缩合并旧摘要字段，目标与约束被保留', async () => {
  resetIdCounter();
  const store = new ThreadStore();
  const { thread, turn } = seedThread(store, 3);
  const compactor = new Compactor({ contextWindow: 4000, keepRecentItems: 2 });
  await compactor.compactNow(thread, turn);

  store.addItem(thread.id, turn.id, userMessageItem(turn.id, [{ type: 'text', text: '任务 3：核对导出报表' }]));
  store.addItem(thread.id, turn.id, agentMessageItem(turn.id, '导出格式一致。'));
  await compactor.compactNow(thread, turn);

  const second = turn.items.filter((item) => item.type === 'context_compaction').at(-1);
  assert.equal(second.replacedItemIds.length, 6);
  assert.ok(second.summary.includes('任务 0：核对报表导出'));
  assert.ok(second.summary.includes('Constraints: 任务 1'));
});

test('maybeCompact 阈值到达才触发，事件带 source=auto', async () => {
  resetIdCounter();
  const events = new EventLog();
  const compactor = new Compactor({ contextWindow: 400, keepRecentItems: 2, events });
  const store = new ThreadStore();
  const { thread, turn } = seedThread(store, 1);
  // 短历史：未达阈值，不压缩。
  assert.equal(await compactor.maybeCompact(thread, turn), false);
  assert.equal(events.byType('context_compacted', thread.id).length, 0);

  // 补一条长消息，历史 token 越过 autoCompactAt（400 × 90% = 360）。
  store.addItem(thread.id, turn.id, userMessageItem(turn.id, [{ type: 'text', text: 'x'.repeat(1600) }]));
  assert.equal(historyTokens(store.items(thread.id)) >= 360, true);
  assert.equal(await compactor.maybeCompact(thread, turn), true);
  const compacted = events.byType('context_compacted', thread.id);
  assert.equal(compacted.length, 1);
  assert.equal(compacted[0].data.source, 'auto');
  assert.ok(compacted[0].data.replacedCount > 0);
});

test('压缩后投影只保留摘要之后的尾部 item', async () => {
  resetIdCounter();
  const store = new ThreadStore();
  const { thread, turn } = seedThread(store, 4);
  const compactor = new Compactor({ contextWindow: 4000, keepRecentItems: 2 });
  await compactor.compactNow(thread, turn);

  const summaryItem = turn.items.find((item) => item.type === 'context_compaction');
  const bundle = createContextBuilder({}).build(thread, turn);
  // 被替换的旧消息不再进入投影；尾部两条保留。
  assert.equal(bundle.input.filter((item) => item.type === 'message').length, 3);
  assert.ok(summaryItem.replacedItemIds.length > 0);
});
