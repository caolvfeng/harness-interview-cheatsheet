// 第 26 章：app-server —— JSON-RPC 双向协议与 thread/turn 方法
// 用 AppServer + AppServerClient 走一遍 initialize → thread/start → turn/start → 通知回放，
// 再演示 thread/list、thread/fork、thread/resume、未知方法与缺参错误，以及 turn/interrupt。
import {
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  toolOk,
  toolError,
  resetIdCounter,
} from '../mini_codex/index.ts';
import { AppServer, AppServerClient } from '../mini_codex/app_server.ts';

export const name = '26_app_server';

export async function run() {
  resetIdCounter();

  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();

  tools.register(
    { name: 'echo', description: 'echo text', kind: 'function', inputSchema: { type: 'object', properties: { text: { type: 'string' } } } },
    async (args) => (typeof args.text === 'string' ? toolOk(String(args.text)) : toolError('text is required')),
  );

  // 两轮：第一轮发起一次 echo 工具调用，第二轮给出最终文本。
  const model = new ScriptedModel({
    id: 'scripted',
    models: ['codex-mini'],
    script: [{ toolCalls: [{ name: 'echo', arguments: { text: 'hello from tool' } }] }, { text: '已完成工作区检查，未发现异常。' }],
  });
  models.register(model);

  const manager = new ThreadManager({ store, events, models, tools });

  const server = new AppServer({ manager, events });
  server.startEventBridge();
  const client = new AppServerClient(server);

  // 1. initialize：握手，拿到服务端信息与能力声明。
  const initialize = await client.request('initialize');

  // 2. thread/start：新开一条线程。
  const started = await client.request('thread/start', { cwd: '/workspace', model: 'codex-mini', label: 'demo-26' });
  const threadId = started.result.threadId;

  // 3. turn/start：受理一轮，不阻塞；settle 等后台 turn 结束后再看通知终态。
  const turnStart = await client.request('turn/start', { threadId, input: '检查一下工作区' });
  await server.settle();

  // 4. 通知回放：method 计数 + 前 12 条 method 列表。
  const notifications = server.notifications;
  const methods = notifications.map((entry) => entry.method);
  const counts = {};
  for (const method of methods) counts[method] = (counts[method] ?? 0) + 1;

  // 5. thread/list：列出全部线程与轮次计数。
  const listed = await client.request('thread/list');

  // 6. thread/fork：从当前线程切一条新线程。
  const fork = await client.request('thread/fork', { threadId, label: 'fork-of-demo-26' });

  // 7. thread/resume：回到已有线程。
  const resume = await client.request('thread/resume', { threadId });

  // 8. 未知方法 → -32601。
  const unknown = await client.request('thread/predict');

  // 9. 缺参数（turn/start 缺 threadId/input）→ -32602。
  const missingParams = await client.request('turn/start', { threadId });

  // 10. turn/interrupt：空闲线程上受理中断，返回 accepted=true。
  const interrupt = await client.request('turn/interrupt', { threadId });
  await server.settle();

  return {
    lesson: 'app-server 把内核能力暴露成 JSON-RPC：请求有 id 与 result/error，内核事件经事件总线映射成无 id 通知；turn/start 只受理不阻塞，终态由调用方在 settle 后从通知流读取。',
    initialize: initialize.result,
    threadStart: started.result,
    turnStart: turnStart.result,
    notifications: {
      total: notifications.length,
      methods: methods.slice(0, 12),
      counts,
    },
    threadList: listed.result,
    fork: fork.result,
    resume: resume.result,
    unknownMethod: { method: 'thread/predict', code: unknown.error?.code, message: unknown.error?.message },
    missingParams: { code: missingParams.error?.code, message: missingParams.error?.message },
    interrupt: interrupt.result,
  };
}
