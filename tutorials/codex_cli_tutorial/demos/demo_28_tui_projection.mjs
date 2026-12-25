// 第 28 章：TUI 与多前端 —— 同一线程的事件投影与断线重连
// 一个线程跑两轮（含工具调用、审批请求、token 记账）：前端 A 实时 sync() 累积条目；
// 前端 B 在中点 seq 处断线重连，syncFrom 补拉增量并与 A 比对一致性。
import {
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  toolOk,
  resetIdCounter,
} from '../mini_codex/index.ts';
import { TranscriptProjection, renderStatic, createProjectionPair } from '../mini_codex/tui_projection.ts';

export const name = '28_tui_projection';

export async function run() {
  resetIdCounter();

  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();

  tools.register(
    { name: 'shell', description: 'run a shell command', kind: 'shell', inputSchema: { type: 'object', properties: { command: { type: 'string' } } } },
    async (args) =>
      toolOk(String(args.command ?? ''), {
        itemType: 'command_execution',
        item: { command: String(args.command ?? ''), exitCode: 0, success: true },
      }),
  );

  // 三轮采样：turn 1 工具调用 + 回复；turn 2 直接回复。
  const model = new ScriptedModel({
    id: 'scripted',
    models: ['codex-mini'],
    script: [
      { toolCalls: [{ name: 'shell', arguments: { command: 'ls -la' } }] },
      { text: '工作区包含 a.txt 与 b.txt。' },
      { text: '第二轮补充：依赖目录已就位。' },
    ],
  });
  models.register(model);

  const manager = new ThreadManager({ store, events, models, tools });
  const thread = manager.startThread({ cwd: '/workspace', model: 'codex-mini' });

  // 一对投影：TUI 视图与回放侧各持一份游标。
  const pair = createProjectionPair(events, thread.id);
  const viewA = pair.tui;

  // 第一轮：提交后实时 sync()，拿到本轮条目。
  await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: '看看工作区' }] });
  const afterTurnOne = viewA.sync();

  // 中点 seq：模拟断线时刻；之后再补一条审批请求事件与第二轮。
  const midpointSeq = events.lastSeq();
  const latestTurn = store.get(thread.id).turns.at(-1);
  events.emit(thread.id, 'approval_requested', { requestId: 'apr_001', kind: 'command', summary: '允许执行 npm test' }, latestTurn?.id);

  await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: '再确认依赖' }] });
  viewA.sync();

  // 前端 B：从 midpointSeq 断线重连，重放之后的事件。
  const viewB = new TranscriptProjection(events, { threadId: thread.id });
  const replayed = viewB.syncFrom(midpointSeq);

  // 一致性比对：A 在中点之后的条目，应与 B 重放得到的条目完全一致。
  const afterMidpoint = viewA.entries.filter((entry) => entry.seq > midpointSeq);
  const consistent = JSON.stringify(afterMidpoint) === JSON.stringify(viewB.entries);

  return {
    lesson: 'TUI 只消费事件日志做状态投影：delta 累积成进行中的助手条目，item 落地收尾；多前端各持游标，断线后从某个 seq 重放即可恢复一致视图。',
    statusLine: viewA.statusLine(),
    tokenUsage: viewA.tokenUsage,
    pendingSummary: viewA.pendingSummary(),
    transcript: renderStatic(viewA.entries),
    turnOneEntries: afterTurnOne.map((entry) => ({ kind: entry.kind, text: entry.text })),
    reconnect: {
      midpointSeq,
      aEntriesAfterMidpoint: afterMidpoint.length,
      bEntries: viewB.entries.map((entry) => ({ kind: entry.kind, text: entry.text, seq: entry.seq })),
      replayedCount: replayed.length,
      consistent,
    },
    entries: viewA.entries,
  };
}
