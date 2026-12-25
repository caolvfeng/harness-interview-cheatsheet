// 第 4 章：ThreadManager——多线程、提交排队、中断、等待与 fork。
// 两条不变量：同一线程同时只有一个 turn；运行中提交的新输入入队而不丢，当前轮结束自动开下一轮。
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  toolOk,
} from '../mini_codex/index.ts';

export const name = '04_thread_manager';

export async function run() {
  resetIdCounter();
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();
  tools.register(
    { name: 'echo', description: 'echo', kind: 'function', inputSchema: { type: 'object', properties: { text: { type: 'string' } } } },
    async (args) => toolOk(`echo:${args.text ?? ''}`),
  );

  // 两套模型：a 线程慢一点（第一次调用有工具步骤），b 线程一次回答
  const modelA = new ScriptedModel({
    id: 'provider-a',
    models: ['model-a'],
    script: [{ toolCalls: [{ name: 'echo', arguments: { text: 'a1' } }] }, { text: 'a-final-1' }, { text: 'a-final-2' }],
  });
  const modelB = new ScriptedModel({ id: 'provider-b', models: ['model-b'], script: [{ text: 'b-final' }] });
  models.register(modelA);
  models.register(modelB);

  const manager = new ThreadManager({ store, events, models, tools, maxIterations: 6 });

  // 1) 启动线程 A，提交第一轮但先不 await：此刻线程处于 active
  const threadA = manager.startThread({ cwd: '/workspace', model: 'model-a', label: 'main' });
  const firstPromise = manager.submit(threadA.id, { type: 'user_input', items: [{ type: 'text', text: 'first task' }] });
  const runningDuringFirst = manager.isRunning(threadA.id);

  // 2) 运行中再提交：不报错、不入丢，返回一个入队凭据（Promise），当前轮结束后自动执行
  const secondPromise = manager.submit(threadA.id, { type: 'user_input', items: [{ type: 'text', text: 'second task' }] });
  const pendingWhileBusy = manager.pendingInputs(threadA.id);

  const firstOutcome = await firstPromise;
  const secondOutcome = await secondPromise;
  await manager.waitForIdle(threadA.id);
  const runningAfterIdle = manager.isRunning(threadA.id);

  // 3) 另一个线程并行跑，互不影响
  const threadB = manager.startThread({ cwd: '/workspace', model: 'model-b', label: 'side' });
  const outcomeB = await manager.submit(threadB.id, { type: 'user_input', items: [{ type: 'text', text: 'side task' }] });

  // 4) 中断：提交后立刻 interrupt，loop 在下一轮开始前看到中止标记，turn 记为 aborted
  const interruptThread = manager.startThread({ cwd: '/workspace', model: 'model-b', label: 'interruptible' });
  const interruptPromise = manager.submit(interruptThread.id, { type: 'user_input', items: [{ type: 'text', text: 'long task' }] });
  const interruptRequest = await manager.submit(interruptThread.id, { type: 'interrupt' });
  const interruptOutcome = await interruptPromise;

  // 5) fork：从线程 A 切出新线程，历史复制、线程 id 新、parentThreadId 指向 A；fork 后各自独立推进
  const forked = manager.forkThread(threadA.id, { label: 'branch-1' });
  const turnsAtFork = forked.turns.length;
  const forkOutcome = await manager.submit(forked.id, { type: 'user_input', items: [{ type: 'text', text: 'branch task' }] });

  // 6) 快照隔离：store.snapshot 是深拷贝，改它不影响真实线程
  const snapshot = store.snapshot(threadA.id);
  snapshot.turns[0].items.push({ id: 'fake', type: 'error', turnId: snapshot.turns[0].id, createdAt: snapshot.turns[0].startedAt, text: 'should not leak' });
  const cloneIsolation = !store.items(threadA.id).some((item) => item.id === 'fake');

  return {
    concurrency: {
      runningDuringFirst,
      pendingWhileBusy,
      first: { turnId: firstOutcome.turnId, status: firstOutcome.status, text: firstOutcome.finalText, iterations: firstOutcome.iterations },
      second: { turnId: secondOutcome.turnId, status: secondOutcome.status, text: secondOutcome.finalText },
      runningAfterIdle,
      turnOrderInThreadA: store.get(threadA.id).turns.map((turn) => turn.items.find((item) => item.type === 'user_message')?.text),
    },
    parallelThread: { threadId: threadB.id, status: outcomeB.status, text: outcomeB.finalText, modelBRequests: modelB.requests.length },
    interrupt: { request: interruptRequest.note, status: interruptOutcome.status, note: interruptOutcome.note, turnCount: store.get(interruptThread.id).turns.length },
    fork: {
      newThreadId: forked.id,
      parentThreadId: forked.parentThreadId,
      copiedTurns: turnsAtFork,
      forkTurnCountAfterSubmit: store.get(forked.id).turns.length,
      forkOutcome: { status: forkOutcome.status, text: forkOutcome.finalText },
      sourceTurnCountUnchanged: store.get(threadA.id).turns.length,
    },
    cloneIsolation,
    lesson: 'ThreadManager = 线程注册表 + 每线程单活的 active turn + 输入排队；fork 复制历史但线程身份独立，中断是协作式的（loop 在边界检查标记）',
  };
}
