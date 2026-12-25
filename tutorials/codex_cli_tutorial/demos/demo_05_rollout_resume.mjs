// 第 5 章：Rollout——JSONL 会话记录、恢复（replay）、容错读取与分叉（fork）。
// 两轮对话（其中一轮带工具调用）逐条落盘；再从 JSONL 重建 Thread、回放事件、分叉新线程，
// 最后手写一行坏 JSON 演示坏行容错：跳过计数而不是整份失败。
import { appendFileSync, mkdirSync, readFileSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  toolOk,
  nextId,
} from '../mini_codex/index.ts';
import {
  RolloutRecorder,
  createRolloutCallbacks,
  threadFromRollout,
  replayRollout,
  forkFromRollout,
} from '../mini_codex/rollout.ts';

export const name = '05_rollout_resume';

const here = dirname(fileURLToPath(import.meta.url));
const tempDir = join(here, '..', 'outputs', 'rollout_demo05');

export async function run() {
  resetIdCounter();
  rmSync(tempDir, { recursive: true, force: true });
  mkdirSync(tempDir, { recursive: true });

  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();
  tools.register(
    { name: 'lookup', description: '在代码库里查一个关键词', kind: 'function', inputSchema: { type: 'object', properties: { q: { type: 'string' } } } },
    async (args) => toolOk(`lookup(${args.q ?? ''}) -> 2 matches`),
  );

  // 事件也逐条交给记录器：回放时能还原完整事件流（不只是 item 历史）。
  const hooks = createRolloutCallbacks(tempDir);
  events.subscribe((event) => hooks.recorderFor(event.threadId)?.recordEvent(event));

  const manager = new ThreadManager({
    store,
    events,
    models,
    tools,
    onThreadStart: hooks.onThreadStart,
    onTurnFinish: hooks.onTurnFinish,
    maxIterations: 6,
  });

  // 模型脚本：第一轮先发一个工具调用再作答；第二轮直接作答。
  const model = new ScriptedModel({
    id: 'provider-demo05',
    models: ['codex-demo05'],
    script: [
      { toolCalls: [{ name: 'lookup', arguments: { q: 'rollout' } }] },
      { text: 'first-answer' },
      { text: 'second-answer' },
    ],
  });
  models.register(model);

  const thread = manager.startThread({ cwd: '/workspace', model: 'codex-demo05', label: 'demo05' });
  const outcome1 = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'first task' }] });
  const outcome2 = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'second task' }] });
  await manager.waitForIdle(thread.id);

  const recorder = hooks.recorderFor(thread.id);
  if (!recorder) throw new Error('recorder missing for thread');

  // 1) 正常读取：行数与各 type 计数、坏行数应为 0
  const readGood = RolloutRecorder.read(recorder.path);
  const typeCounts = {};
  for (const line of readGood.lines) typeCounts[line.type] = (typeCounts[line.type] ?? 0) + 1;

  // 2) threadFromRollout：重建 turn 数 / item 数 / 最后一条助手文本
  const rebuilt = threadFromRollout(readGood.lines);
  const rebuiltItems = rebuilt.turns.flatMap((turn) => turn.items);
  const lastAssistant = [...rebuiltItems].reverse().find((item) => item.type === 'agent_message')?.text;

  // 3) replayRollout：事件数组还原
  const replayed = replayRollout(readGood.lines);

  // 4) forkFromRollout：历史复制、新线程 id、parentThreadId 指回原线程、label 保留
  const forked = forkFromRollout(readGood.lines, { newThreadId: nextId('thr'), label: 'branch-05' });

  // 5) 容错：手写一行坏 JSON 追加进文件，再读一次，badLines=1 且好行仍可解析
  appendFileSync(recorder.path, '{this is not valid json\n', 'utf8');
  const readBroken = RolloutRecorder.read(recorder.path);

  const result = {
    file: {
      path: recorder.path.replace(/\\/g, '/').split('outputs/')[1],
      totalLines: readGood.lines.length,
      typeCounts,
      badLinesGood: readGood.badLines,
    },
    resumed: {
      turnCount: rebuilt.turns.length,
      itemCount: rebuiltItems.length,
      lastAssistantText: lastAssistant,
      turnStatuses: rebuilt.turns.map((turn) => turn.status),
    },
    replay: {
      eventCount: replayed.events.length,
      eventTypes: [...new Set(replayed.events.map((event) => event.type))],
      badLines: replayed.badLines,
    },
    fork: {
      newThreadId: forked.id,
      parentThreadId: forked.parentThreadId,
      label: forked.label,
      copiedTurns: forked.turns.length,
      copiedItems: forked.turns.flatMap((turn) => turn.items).length,
    },
    brokenFile: {
      badLinesAfterAppend: readBroken.badLines,
      stillParsedLines: readBroken.lines.length,
    },
    outcomes: {
      turn1: { status: outcome1.status, text: outcome1.finalText, toolCalls: outcome1.toolCalls },
      turn2: { status: outcome2.status, text: outcome2.finalText },
    },
    lesson: 'Rollout 把会话轨迹写成只追加的 JSONL：session_meta 复原身份，turn/item 复原历史，event 复原事件流；读取容错跳过坏行，fork 复制历史但线程身份独立、parentThreadId 指回父线程',
  };

  rmSync(tempDir, { recursive: true, force: true });
  return result;
}
