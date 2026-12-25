// 第 2 / 3 / 4 / 6 / 12 章相关：Thread 模型、模型客户端、工具注册表、Agent Loop 与 ThreadManager。
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  resetIdCounter,
  ThreadStore,
  EventLog,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  VirtualFS,
  userMessageItem,
  agentMessageItem,
  toolCallItem,
  modelInputFromItems,
  countItems,
  toolOk,
  toolError,
  parseArguments,
  toResponsesRequest,
  estimateRequestTokens,
  SHELL_SPEC,
  builtinSpecs,
} from '../mini_codex/index.ts';

function makeManager(options = {}) {
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();
  tools.register(
    { name: 'echo', description: 'echo', kind: 'function', inputSchema: { type: 'object', properties: { text: { type: 'string' } } } },
    async (args) => (typeof args.text === 'string' ? toolOk(`echo:${args.text}`) : toolError('text is required')),
  );
  const model = options.model ?? new ScriptedModel({
    id: 'scripted',
    models: ['codex-mini'],
    script: [
      { reasoning: 'step-1', toolCalls: [{ name: 'echo', arguments: { text: 'hi' } }] },
      { text: 'finished' },
    ],
  });
  models.register(model);
  const manager = new ThreadManager({ store, events, models, tools, maxIterations: options.maxIterations ?? 8 });
  return { events, store, models, tools, model, manager };
}

test('ThreadStore：turn 状态流转、token 记账与快照深拷贝', () => {
  resetIdCounter();
  const store = new ThreadStore();
  const thread = store.create({ cwd: '/workspace' });
  assert.equal(thread.status, 'idle');
  const turn = store.addTurn(thread.id);
  assert.equal(thread.status, 'active');
  assert.equal(store.currentTurn(thread.id).id, turn.id);
  store.addItem(thread.id, turn.id, userMessageItem(turn.id, [{ type: 'text', text: 'hi' }]));
  store.addUsage(thread.id, turn.id, 10, 5);
  assert.deepEqual(store.turn(thread.id, turn.id).tokenUsage, { inputTokens: 10, outputTokens: 5, totalTokens: 15 });
  store.finishTurn(thread.id, turn.id, 'completed');
  assert.equal(thread.status, 'idle');
  assert.equal(store.currentTurn(thread.id), undefined);
  const snap = store.snapshot(thread.id);
  snap.turns[0].items.push({ id: 'x', type: 'error', turnId: turn.id, createdAt: turn.startedAt });
  assert.equal(store.items(thread.id).length, 1);
});

test('modelInputFromItems：消息/调用/结果入投影，plan/error/无 callId 的执行结果跳过', () => {
  resetIdCounter();
  const store = new ThreadStore();
  const thread = store.create();
  const turn = store.addTurn(thread.id);
  store.addItem(thread.id, turn.id, userMessageItem(turn.id, [{ type: 'text', text: 'q' }]));
  store.addItem(thread.id, turn.id, toolCallItem(turn.id, 'call_1', 'echo', '{}'));
  store.addItem(thread.id, turn.id, { id: 'i1', type: 'tool_result', turnId: turn.id, createdAt: turn.startedAt, callId: 'call_1', output: 'ok' });
  store.addItem(thread.id, turn.id, { id: 'i2', type: 'plan', turnId: turn.id, createdAt: turn.startedAt, text: 'plan' });
  store.addItem(thread.id, turn.id, { id: 'i3', type: 'error', turnId: turn.id, createdAt: turn.startedAt, text: 'err' });
  store.addItem(thread.id, turn.id, { id: 'i4', type: 'tool_result', turnId: turn.id, createdAt: turn.startedAt, output: 'orphan' });
  store.addItem(thread.id, turn.id, agentMessageItem(turn.id, 'a'));

  const projected = modelInputFromItems(store.items(thread.id));
  assert.deepEqual(projected.map((entry) => entry.type), ['message', 'function_call', 'function_call_output', 'message']);
  assert.equal(projected[0].role, 'user');
  assert.equal(projected[3].role, 'assistant');
  assert.equal(countItems(store.get(thread.id)).plan, 1);
});

test('ScriptedModel：事件流可拼回文本，usage 确定，wire 编码形状正确', async () => {
  resetIdCounter();
  const model = new ScriptedModel({
    id: 'm',
    models: ['codex-mini'],
    script: [{ text: 'hello world, this is a long sentence for chunking', toolCalls: [{ name: 'shell', arguments: { command: 'ls' } }] }],
  });
  const request = {
    model: 'codex-mini',
    instructions: 'sys',
    input: [{ type: 'message', role: 'user', text: 'hi' }],
    tools: [SHELL_SPEC],
  };
  const response = await model.complete(request);
  const text = response.events.filter((event) => event.type === 'output_text_delta').map((event) => event.delta).join('');
  assert.equal(text, response.text);
  assert.equal(response.toolCalls.length, 1);
  assert.equal(response.toolCalls[0].name, 'shell');
  assert.equal(response.finishReason, 'tool_calls');
  assert.ok(response.usage.inputTokens > 0);
  assert.equal(estimateRequestTokens(request), (await model.complete(request)).events.find((event) => event.type === 'completed').usage.inputTokens);

  const wire = toResponsesRequest(request);
  assert.deepEqual(wire.tools[0].type, 'function');
  assert.equal(wire.input[0].content[0].type, 'input_text');
  assert.equal(wire.stream, true);
});

test('ProviderRegistry：按模型字符串路由，未知模型抛错', () => {
  const registry = new ProviderRegistry();
  registry.register(new ScriptedModel({ id: 'a', models: ['a-1', 'a-2'], script: [{ text: '' }] }));
  registry.register(new ScriptedModel({ id: 'b', models: ['b-1'], script: [{ text: '' }] }));
  assert.equal(registry.forModel('a-2').id, 'a');
  assert.equal(registry.forModel('b-1').id, 'b');
  assert.throws(() => registry.forModel('nope'), /no provider registered/);
  assert.equal(registry.list().length, 2);
});

test('ToolRegistry：快照过滤、同名覆盖、注销与参数解析', async () => {
  const registry = new ToolRegistry();
  for (const spec of builtinSpecs()) registry.register(spec, async () => toolOk('x'));
  registry.register({ name: 'mcp__a__b', description: 'mcp tool', kind: 'mcp', inputSchema: { type: 'object', properties: {} } }, async () => toolOk('m'));
  assert.equal(registry.names().length, 5);
  assert.equal(registry.snapshot((spec) => spec.kind !== 'mcp').some((spec) => spec.name === 'mcp__a__b'), false);
  registry.register({ ...SHELL_SPEC, description: 'override' }, async () => toolOk('overridden'));
  assert.equal(registry.names().length, 5);
  assert.equal(registry.spec('shell').description, 'override');
  assert.equal(registry.unregister('view_image'), true);
  assert.equal(registry.unregister('view_image'), false);
  assert.equal(registry.handler('nope'), undefined);
  assert.deepEqual(parseArguments('{"a":1}'), { a: 1 });
  assert.equal(parseArguments('{bad'), undefined);
  assert.equal(parseArguments('[1]'), undefined);
  assert.deepEqual(parseArguments(''), {});
});

test('Agent Loop：工具调用回填后二次采样，事件序列完整', async () => {
  resetIdCounter();
  const { manager, events, store, model } = makeManager();
  const thread = manager.startThread();
  const outcome = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'echo hi' }] });
  assert.equal(outcome.status, 'completed');
  assert.equal(outcome.iterations, 2);
  assert.equal(outcome.toolCalls, 1);
  assert.equal(outcome.finalText, 'finished');
  assert.deepEqual(store.items(thread.id).map((item) => item.type), ['user_message', 'reasoning', 'tool_call', 'tool_result', 'agent_message']);
  assert.equal(model.requests.length, 2);
  assert.deepEqual(model.requests[1].input.map((entry) => entry.type), ['message', 'reasoning', 'function_call', 'function_call_output']);
  const types = events.log.map((event) => event.type);
  assert.equal(types[0], 'thread_started');
  assert.ok(types.includes('agent_message_delta'));
  assert.ok(types.includes('token_count'));
  assert.equal(types[types.length - 1], 'thread_idle');
});

test('Agent Loop：未知工具与非法参数变成失败的工具结果，循环继续到模型收尾', async () => {
  resetIdCounter();
  const model = new ScriptedModel({
    id: 'scripted',
    models: ['codex-mini'],
    script: [{ toolCalls: [{ name: 'no_such', arguments: {} }, { name: 'echo', arguments: '{bad json' }] }, { text: 'recovered' }],
  });
  const { manager, store } = makeManager({ model });
  const thread = manager.startThread();
  const outcome = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'x' }] });
  assert.equal(outcome.status, 'completed');
  assert.equal(outcome.finalText, 'recovered');
  const results = store.items(thread.id).filter((item) => item.type === 'tool_result');
  assert.equal(results.length, 2);
  assert.ok(results.every((item) => item.success === false));
  assert.match(results[0].output, /unknown tool/);
  assert.match(results[1].output, /invalid arguments/);
});

test('Agent Loop：maxIterations 与模型异常都变成 failed 终态', async () => {
  resetIdCounter();
  const looping = new ScriptedModel({
    id: 'loop',
    models: ['codex-mini'],
    script: Array.from({ length: 6 }, (_, index) => ({ toolCalls: [{ name: 'echo', arguments: { text: String(index) } }] })),
  });
  const first = makeManager({ model: looping, maxIterations: 2 });
  const t1 = first.manager.startThread();
  const out1 = await first.manager.submit(t1.id, { type: 'user_input', items: [{ type: 'text', text: 'go' }] });
  assert.equal(out1.status, 'failed');
  assert.match(out1.note, /max_iterations_exceeded: 2/);
  assert.equal(out1.toolCalls, 2);

  const crashing = new ScriptedModel({ id: 'crash', models: ['codex-mini'], script: [{ text: 'never' }] });
  crashing.crashAt = [0];
  const second = makeManager({ model: crashing });
  const t2 = second.manager.startThread();
  const out2 = await second.manager.submit(t2.id, { type: 'user_input', items: [{ type: 'text', text: 'go' }] });
  assert.equal(out2.status, 'failed');
  assert.match(out2.note, /crashed at call 0/);
  assert.equal(second.events.byType('error').length, 1);
});

test('ThreadManager：运行中提交入队，按提交顺序自动开下一轮', async () => {
  resetIdCounter();
  const model = new ScriptedModel({ id: 'scripted', models: ['codex-mini'], script: [{ text: 't1' }, { text: 't2' }, { text: 't3' }] });
  const { manager, store } = makeManager({ model });
  const thread = manager.startThread();
  const p1 = manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'one' }] });
  const p2 = manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'two' }] });
  const p3 = manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'three' }] });
  assert.equal(manager.pendingInputs(thread.id), 2);
  const [r1, r2, r3] = await Promise.all([p1, p2, p3]);
  assert.deepEqual([r1.finalText, r2.finalText, r3.finalText], ['t1', 't2', 't3']);
  await manager.waitForIdle(thread.id);
  assert.equal(manager.isRunning(thread.id), false);
  const prompts = store.get(thread.id).turns.map((turn) => turn.items[0].text);
  assert.deepEqual(prompts, ['one', 'two', 'three']);
});

test('ThreadManager：interrupt 在请求 await 点后生效，turn 记为 aborted', async () => {
  resetIdCounter();
  const model = new ScriptedModel({ id: 'scripted', models: ['codex-mini'], script: [{ text: 'slow' }] });
  const { manager, store } = makeManager({ model });
  const thread = manager.startThread();
  const pending = manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'stop me' }] });
  const ack = await manager.submit(thread.id, { type: 'interrupt' });
  const outcome = await pending;
  assert.equal(ack.note, 'interrupt requested');
  assert.equal(outcome.status, 'aborted');
  assert.equal(store.get(thread.id).turns[0].status, 'aborted');
});

test('ThreadManager：fork 复制历史、线程身份独立，源线程不受影响', async () => {
  resetIdCounter();
  const model = new ScriptedModel({ id: 'scripted', models: ['codex-mini'], script: [{ text: 'a' }, { text: 'b' }] });
  const { manager, store } = makeManager({ model });
  const thread = manager.startThread({ label: 'main' });
  await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'q1' }] });
  const forked = manager.forkThread(thread.id, { label: 'branch' });
  assert.notEqual(forked.id, thread.id);
  assert.equal(forked.parentThreadId, thread.id);
  assert.equal(forked.label, 'branch');
  assert.equal(forked.turns.length, 1);
  await manager.submit(forked.id, { type: 'user_input', items: [{ type: 'text', text: 'q2' }] });
  assert.equal(store.get(forked.id).turns.length, 2);
  assert.equal(store.get(thread.id).turns.length, 1);
});

test('VirtualFS：normalize 折叠 . 与 ..，读写删与 list 一致', () => {
  const fs = new VirtualFS({ '/workspace/a.txt': 'a', '/workspace/sub/b.txt': 'b' });
  fs.write('c.txt', 'c', '/workspace/sub');
  assert.equal(fs.read('/workspace/sub/c.txt'), 'c');
  assert.equal(fs.read('/workspace/sub/../a.txt'), 'a');
  assert.equal(VirtualFS.normalize('/workspace/./x/../y.txt'), '/workspace/y.txt');
  assert.deepEqual(fs.list('/workspace').sort(), ['/workspace/a.txt', '/workspace/sub/b.txt', '/workspace/sub/c.txt']);
  fs.remove('/workspace/a.txt');
  assert.equal(fs.exists('a.txt', '/workspace'), false);
  assert.throws(() => fs.read('/missing'), /file not found/);
});