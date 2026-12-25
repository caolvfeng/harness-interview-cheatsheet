// 第 2 章：Thread / Turn / Item 数据模型——一次会话里到底存了什么。
// Thread 是线程（长期会话），Turn 是一轮（一次用户提交到模型停下），Item 是轮内最小记录单元。
import {
  resetIdCounter,
  ThreadStore,
  userMessageItem,
  agentMessageItem,
  reasoningItem,
  toolCallItem,
  errorItem,
  modelInputFromItems,
  countItems,
  VirtualFS,
} from '../mini_codex/index.ts';

export const name = '02_thread_turn_item';

export async function run() {
  resetIdCounter();
  const store = new ThreadStore();
  const thread = store.create({ cwd: '/workspace', model: 'codex-mini' });

  // 第 1 轮：用户提问 → 推理 → 工具调用 → 命令执行结果 → 助手回答
  const turn1 = store.addTurn(thread.id);
  store.addItem(thread.id, turn1.id, userMessageItem(turn1.id, [{ type: 'text', text: 'list files' }]));
  store.addItem(thread.id, turn1.id, reasoningItem(turn1.id, 'need to see the directory first'));
  const call = toolCallItem(turn1.id, 'call_001_1', 'shell', '{"command":"ls"}');
  store.addItem(thread.id, turn1.id, call);
  store.addItem(thread.id, turn1.id, {
    id: 'item_cmd',
    type: 'command_execution',
    turnId: turn1.id,
    createdAt: turn1.startedAt,
    callId: 'call_001_1',
    toolName: 'shell',
    command: 'ls',
    cwd: '/workspace',
    exitCode: 0,
    durationMs: 10,
    timedOut: false,
    output: 'a.txt\nb.txt',
    success: true,
  });
  store.addItem(thread.id, turn1.id, agentMessageItem(turn1.id, 'there are a.txt and b.txt'));
  store.finishTurn(thread.id, turn1.id, 'completed');

  // 第 2 轮：一个计划 item 与一个错误 item（不进模型输入）
  const turn2 = store.addTurn(thread.id);
  store.addItem(thread.id, turn2.id, userMessageItem(turn2.id, [{ type: 'text', text: 'now patch it' }]));
  store.addItem(thread.id, turn2.id, { id: 'item_plan', type: 'plan', turnId: turn2.id, createdAt: turn2.startedAt, text: '1. read 2. patch 3. verify' });
  store.addItem(thread.id, turn2.id, errorItem(turn2.id, 'permission denied: /etc/shadow'));
  store.finishTurn(thread.id, turn2.id, 'completed');

  // 投影：Thread 里的 Item → 发给模型的输入。只有消息、工具调用与工具结果是「可对话的」
  const allItems = store.items(thread.id);
  const projection = modelInputFromItems(allItems);

  const summary = store.get(thread.id).turns.map((turn) => ({
    id: turn.id,
    index: turn.index,
    status: turn.status,
    itemTypes: turn.items.map((item) => item.type),
  }));

  return {
    thread: { id: thread.id, cwd: thread.cwd, model: thread.model, status: thread.status, turnCount: thread.turns.length },
    turns: summary,
    counts: countItems(store.get(thread.id)),
    projectionTypes: projection.map((entry) => entry.type),
    projectionPreview: projection.map((entry) => (entry.type === 'message' ? `${entry.role}:${entry.text}` : entry.type === 'function_call' ? `call:${entry.name}` : entry.type === 'function_call_output' ? `output:${entry.callId}` : entry.type)),
    skippedByProjection: allItems.filter((item) => !['user_message', 'agent_message', 'reasoning', 'tool_call', 'command_execution', 'file_change', 'mcp_tool_call', 'tool_result'].includes(item.type) || (['command_execution', 'file_change', 'mcp_tool_call', 'tool_result'].includes(item.type) && !item.callId)).map((item) => item.type),
    snapshotIsClone: store.snapshot(thread.id) !== store.get(thread.id),
    vfsSample: new VirtualFS({ 'a.txt': 'x' }).list('/'),
    lesson: 'Thread 装 Turn、Turn 装 Item；Item 是事实记录（含计划/错误/压缩摘要），但发给模型的只是投影：消息 + 工具调用 + 工具结果',
  };
}