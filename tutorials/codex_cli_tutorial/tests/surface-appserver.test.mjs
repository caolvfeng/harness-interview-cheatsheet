// 界面组（app-server / exec-headless / tui-projection）表面契约测试。
// 覆盖：JSON-RPC 方法分派与错误码、事件桥通知、exec JSONL/人类输出、TUI 投影与断线重连。
import { test } from 'node:test';
import assert from 'node:assert/strict';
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
import {
  AppServer,
  AppServerClient,
  JSONRPC_METHOD_NOT_FOUND,
  JSONRPC_INVALID_PARAMS,
  mapEventToNotification,
} from '../mini_codex/app_server.ts';
import { runExec, toJsonlEvents, formatHuman } from '../mini_codex/exec_headless.ts';
import { TranscriptProjection, renderStatic } from '../mini_codex/tui_projection.ts';

// 构造一个内置 echo/shell 工具、脚本化模型的 manager；script 决定模型每轮返回什么。
function makeManager(script, tools = []) {
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const registry = new ToolRegistry();
  for (const spec of tools) registry.register(spec.spec, spec.handler);
  models.register(new ScriptedModel({ id: 'scripted', models: ['codex-mini'], script }));
  return new ThreadManager({ store, events, models, tools: registry });
}

const SHELL_TOOL = {
  spec: { name: 'shell', description: 'run a shell command', kind: 'shell', inputSchema: { type: 'object', properties: { command: { type: 'string' } } } },
  handler: async (args) =>
    toolOk(String(args.command ?? ''), {
      itemType: 'command_execution',
      item: { command: String(args.command ?? ''), exitCode: 0, success: true },
    }),
};

test('initialize 握手返回服务端信息与能力声明', async () => {
  resetIdCounter();
  const manager = makeManager([{ text: 'ok' }]);
  const server = new AppServer({ manager, events: manager.events });
  const client = new AppServerClient(server);

  const res = await client.request('initialize');
  assert.equal(res.error, undefined);
  assert.equal(res.result.serverInfo.name, 'mini-codex-app-server');
  assert.equal(res.result.serverInfo.version, '0.1.0');
  assert.deepEqual(res.result.capabilities, { threads: true, turns: true, approvals: true });
});

test('thread/start 受理线程；turn/start 缺参与未知线程返回 -32602', async () => {
  resetIdCounter();
  const manager = makeManager([{ text: 'ok' }]);
  const server = new AppServer({ manager, events: manager.events });
  const client = new AppServerClient(server);

  const started = await client.request('thread/start', { cwd: '/workspace' });
  assert.equal(typeof started.result.threadId, 'string');
  assert.equal(started.result.thread.cwd, '/workspace');

  const missingInput = await client.request('turn/start', { threadId: started.result.threadId });
  assert.equal(missingInput.error.code, JSONRPC_INVALID_PARAMS);

  const unknownThread = await client.request('thread/resume', { threadId: 'thr_nope' });
  assert.equal(unknownThread.error.code, JSONRPC_INVALID_PARAMS);
});

const ECHO_TOOL = {
  spec: { name: 'echo', description: 'echo', kind: 'function', inputSchema: { type: 'object', properties: { text: { type: 'string' } } } },
  handler: async (args) => (typeof args.text === 'string' ? toolOk(String(args.text)) : toolError('text is required')),
};

test('thread/list、thread/fork、thread/resume 结构与计数正确', async () => {
  resetIdCounter();
  const manager = makeManager([{ toolCalls: [{ name: 'echo', arguments: { text: 'hi' } }] }, { text: 'done' }], [ECHO_TOOL]);
  const server = new AppServer({ manager, events: manager.events });
  const client = new AppServerClient(server);

  const started = await client.request('thread/start');
  await client.request('turn/start', { threadId: started.result.threadId, input: 'hello' });
  await server.settle();

  const listed = await client.request('thread/list');
  assert.equal(listed.result.threads.length, 1);
  assert.equal(listed.result.threads[0].turns, 1);

  const fork = await client.request('thread/fork', { threadId: started.result.threadId });
  assert.equal(fork.result.parentThreadId, started.result.threadId);
  assert.notEqual(fork.result.threadId, started.result.threadId);

  const resume = await client.request('thread/resume', { threadId: started.result.threadId });
  assert.equal(resume.result.threadId, started.result.threadId);
  assert.equal(resume.result.turns, 1);
  assert.ok(resume.result.items >= 2);
});

test('未知方法返回 -32601，消息带方法名', async () => {
  resetIdCounter();
  const manager = makeManager([{ text: 'ok' }]);
  const server = new AppServer({ manager, events: manager.events });
  const client = new AppServerClient(server);

  const res = await client.request('thread/predict');
  assert.equal(res.error.code, JSONRPC_METHOD_NOT_FOUND);
  assert.match(res.error.message, /method not found: thread\/predict/);
});

test('事件桥把内核事件映射成通知：含 item/completed 与 turn/completed', async () => {
  resetIdCounter();
  const manager = makeManager([{ text: 'hi' }]);
  const server = new AppServer({ manager, events: manager.events });
  server.startEventBridge();
  const client = new AppServerClient(server);

  const started = await client.request('thread/start');
  await client.request('turn/start', { threadId: started.result.threadId, input: 'hi' });
  await server.settle();

  const methods = server.notifications.map((entry) => entry.method);
  assert.ok(methods.includes('item/completed'));
  assert.ok(methods.includes('turn/completed'));
  assert.ok(methods.includes('thread/idle'));

  // 映射函数直查：thread_started → thread/started 通知。
  const event = manager.events.log.find((entry) => entry.type === 'thread_started');
  const notification = mapEventToNotification(event);
  assert.equal(notification.method, 'thread/started');
  assert.equal(notification.params.threadId, event.threadId);
});

test('exec JSONL：成功轮退出码 0，失败轮退出码 1 且带 error 行', async () => {
  resetIdCounter();
  const successManager = makeManager(
    [
      { toolCalls: [{ name: 'echo', arguments: { text: 'a.txt' } }] },
      { text: '文件齐全。' },
    ],
    [ECHO_TOOL],
  );
  const success = await runExec({ manager: successManager, events: successManager.events, prompt: '列出文件' });
  assert.equal(success.exitCode, 0);
  assert.ok(success.lines.some((line) => line.type === 'item.completed'));
  assert.ok(success.lines.some((line) => line.type === 'turn.completed'));

  resetIdCounter();
  const failureManager = makeManager([{ error: 'provider down', text: '' }]);
  const failure = await runExec({ manager: failureManager, events: failureManager.events, prompt: '重试' });
  assert.equal(failure.exitCode, 1);
  assert.ok(failure.lines.some((line) => line.type === 'error'));
});

test('formatHuman 非空且确定性可复现', async () => {
  resetIdCounter();
  const manager = makeManager([{ text: '工作区正常。' }]);
  const events = manager.events;
  const thread = manager.startThread({ cwd: '/workspace' });
  const seq = events.lastSeq();
  await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: '看看' }] });
  const fresh = events.since(seq, thread.id);

  const human = formatHuman(fresh);
  assert.ok(human.length > 0);
  assert.equal(formatHuman(fresh), human);
  // JSONL 映射只含终态事件，delta 不进无头出口。
  const lines = toJsonlEvents(fresh);
  assert.ok(!lines.some((line) => line.type === 'agent_message_delta'));
});

test('投影：delta 累积后 item 落地不重复，tool 条目/审批/token 记账正确', async () => {
  resetIdCounter();
  const manager = makeManager([{ toolCalls: [{ name: 'shell', arguments: { command: 'ls -la' } }] }, { text: '工作区包含 a.txt。' }], [SHELL_TOOL]);
  const thread = manager.startThread({ cwd: '/workspace' });
  const projection = new TranscriptProjection(manager.events, { threadId: thread.id });

  await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: '看看' }] });
  projection.sync();

  const assistantEntries = projection.entries.filter((entry) => entry.kind === 'assistant');
  assert.equal(assistantEntries.length, 1);
  assert.equal(assistantEntries[0].text, '工作区包含 a.txt。');

  const toolEntries = projection.entries.filter((entry) => entry.kind === 'tool');
  assert.equal(toolEntries.length, 1);
  assert.match(toolEntries[0].text, /^\$ ls -la → exit 0$/);

  manager.events.emit(thread.id, 'approval_requested', { requestId: 'apr_001', kind: 'command', summary: '允许执行 npm test' }, thread.turns.at(-1)?.id);
  projection.sync();
  assert.equal(projection.pendingSummary(), '允许执行 npm test');
  assert.ok(projection.tokenUsage.totalTokens > 0);
});

test('断线重连 syncFrom 恢复一致视图，statusLine 与 renderStatic 稳定', async () => {
  resetIdCounter();
  const manager = makeManager([{ text: '第一轮答复。' }, { text: '第二轮答复。' }]);
  const thread = manager.startThread({ cwd: '/workspace' });

  const viewA = new TranscriptProjection(manager.events, { threadId: thread.id });
  await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: '一' }] });
  viewA.sync();
  const midpointSeq = manager.events.lastSeq();
  await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: '二' }] });
  viewA.sync();

  const viewB = new TranscriptProjection(manager.events, { threadId: thread.id });
  const replayed = viewB.syncFrom(midpointSeq);
  const afterMidpoint = viewA.entries.filter((entry) => entry.seq > midpointSeq);
  assert.equal(JSON.stringify(viewB.entries), JSON.stringify(afterMidpoint));
  assert.equal(replayed.length, afterMidpoint.length);

  assert.equal(viewA.statusLine(), 'idle');
  const staticOnce = renderStatic(viewA.entries);
  assert.equal(renderStatic(viewA.entries), staticOnce);

  // 进行中的 turn：状态行带 working 前缀。
  const live = new TranscriptProjection(manager.events, { threadId: thread.id });
  manager.events.emit(thread.id, 'turn_started', { turnIndex: 2 }, 'turn_live');
  live.sync();
  assert.match(live.statusLine(), /^working: turn turn_live, 0 tools, \d+ tokens$/);
});
