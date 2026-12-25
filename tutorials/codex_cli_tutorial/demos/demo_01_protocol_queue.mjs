// 第 1 章：Op / Event 协议——提交队列与事件流。
// 外部只往线程提交 Op，内核只往外发 EventMsg；两者都带类型标签，像两套窄接口把内核包起来。
import { EventLog, SubmissionQueue, ThreadStore, ProviderRegistry, ToolRegistry, ScriptedModel, ThreadManager, resetIdCounter } from '../mini_codex/index.ts';

export const name = '01_protocol_queue';

export async function run() {
  resetIdCounter();

  // 1) 提交队列：同一线程的 Op 先进先出，drain 一次性取走
  const queue = new SubmissionQueue('thr_0001');
  queue.submit({ type: 'user_input', items: [{ type: 'text', text: 'first' }] });
  queue.submit({ type: 'approval_decision', requestId: 'apr_001', decision: 'approved' });
  queue.submit({ type: 'interrupt' });
  const beforeDrain = queue.size();
  const drained = queue.drain();

  // 2) 事件日志：只追加、seq 单增；subscribe 拿到增量，since 拿到历史
  const events = new EventLog();
  const delivered = [];
  const unsubscribe = events.subscribe((event) => delivered.push(event.seq));
  events.emit('thr_demo', 'thread_started', { cwd: '/workspace' });
  events.emit('thr_demo', 'turn_started', { turnIndex: 1 }, 'turn_0001');
  events.emit('thr_demo', 'agent_message_delta', { delta: 'hi' }, 'turn_0001');
  unsubscribe();
  events.emit('thr_demo', 'turn_completed', { status: 'completed' }, 'turn_0001');

  // 3) Op 分派：同一个 submit 入口处理六种 Op，不支持的上下文给出可读 note 而不是崩溃
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  models.register(new ScriptedModel({ id: 'scripted', models: ['codex-mini'], script: [{ text: 'ok' }] }));
  const manager = new ThreadManager({ store, events, models, tools: new ToolRegistry() });
  const thread = manager.startThread({ cwd: '/workspace' });

  const outcomes = [];
  outcomes.push(await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'hello' }] }));
  outcomes.push(await manager.submit(thread.id, { type: 'interrupt' })); // 空闲线程：no active turn
  outcomes.push(await manager.submit(thread.id, { type: 'compact' })); // 未配压缩器：compaction not configured
  outcomes.push(await manager.submit(thread.id, { type: 'approval_decision', requestId: 'apr_missing', decision: 'denied' }));

  const eventTypes = events.log.map((event) => event.type);
  const typeCounts = {};
  for (const type of eventTypes) typeCounts[type] = (typeCounts[type] ?? 0) + 1;

  return {
    queue: {
      sizeBeforeDrain: beforeDrain,
      drainedOps: drained.map((op) => op.type),
      sizeAfterDrain: queue.size(),
    },
    events: {
      subscriberSawSeqs: delivered,
      totalEvents: events.log.length,
      firstEventShape: Object.keys(events.log[0]).sort(),
      replayAfterSeq2: events.since(2).map((event) => `${event.seq}:${event.type}`),
      typeCounts,
    },
    opDispatch: {
      userInput: { status: outcomes[0].status, iterations: outcomes[0].iterations, finalText: outcomes[0].finalText },
      interruptWhenIdle: outcomes[1].note,
      compactWithoutRunner: outcomes[2].note,
      unknownApproval: outcomes[3].note,
    },
    lesson: 'Op 是请求、EventMsg 是事实：提交队列保证同一线程内顺序，事件日志只追加且可回放；内核不需要知道调用方是 TUI、app-server 还是无头 exec',
  };
}