// 第 13 章：工具路由、并行执行与结果回传。
// 用最小学会：executeBatch 并发派发、结果按调用顺序对齐、轨迹留痕；以及教学版 loop 的顺序执行与并发批次的差异。
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  toolOk,
  VirtualFS,
} from '../mini_codex/index.ts';
import { ToolRouter } from '../mini_codex/tool_router.ts';

function makeCtx(call, fs, events, cwd) {
  return {
    threadId: 'thr_demo',
    turnId: 'turn_demo',
    callId: call.callId,
    cwd,
    fs,
    sandbox: 'workspace-write',
    approvalPolicy: 'on-request',
    emit(type, data) {
      events.emit('thr_demo', type, data);
    },
    async requestApproval() {
      return 'approved';
    },
    services: {},
  };
}

export const name = '13_tool_router_parallel';

export async function run() {
  resetIdCounter();

  const fs = new VirtualFS();
  const events = new EventLog();
  const registry = new ToolRegistry();

  registry.register(
    { name: 'echo', description: 'echo text', kind: 'function', inputSchema: { type: 'object', properties: { text: { type: 'string' } } } },
    async (args) => toolOk(`echo: ${typeof args.text === 'string' ? args.text : ''}`),
  );
  registry.register(
    { name: 'bigtext', description: 'emit a long output', kind: 'function', inputSchema: { type: 'object' } },
    async () => toolOk('x'.repeat(200)),
  );

  // 小输出上限：触发路由层截断。
  const router = new ToolRouter({ registry, maxOutputChars: 60 });
  const cwd = '/workspace';

  // 批量并发：1 正常、1 未知工具、1 参数 JSON 损坏；结果顺序必须与 calls 对齐。
  const calls = [
    { callId: 'call_001', name: 'echo', arguments: JSON.stringify({ text: 'hello router' }) },
    { callId: 'call_002', name: 'does_not_exist', arguments: '{}' },
    { callId: 'call_003', name: 'echo', arguments: '{not valid json' },
  ];
  const batchResults = await router.executeBatch(calls, (call) => makeCtx(call, fs, events, cwd));

  // 超长输出截断：单独走一次 execute，观察 truncateMiddle 与轨迹 note。
  const longResult = await router.execute(
    { callId: 'call_004', name: 'bigtext', arguments: '{}' },
    makeCtx({ callId: 'call_004' }, fs, events, cwd),
  );

  // 教学版 loop：一轮内多个工具调用由 loop.ts 的 for 循环逐个 await（顺序执行），
  // 与 executeBatch 的 Promise.all 并发不同——真实 codex 在 parallel.rs 里按工具是否支持并行分锁。
  const loopEvents = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const loopTools = new ToolRegistry();
  loopTools.register(
    { name: 'note', description: 'record a note', kind: 'function', inputSchema: { type: 'object', properties: { text: { type: 'string' } } } },
    async (args) => toolOk(`noted: ${args.text}`),
  );
  const loopRouter = new ToolRouter({ registry: loopTools });
  const model = new ScriptedModel({
    id: 'scripted',
    models: ['codex-mini'],
    script: [
      {
        toolCalls: [
          { name: 'note', arguments: { text: 'first' } },
          { name: 'note', arguments: { text: 'second' } },
        ],
      },
      { text: 'loop finished' },
    ],
  });
  models.register(model);
  const manager = new ThreadManager({ store, events: loopEvents, models, tools: loopTools, router: loopRouter });
  const thread = manager.startThread({ cwd });
  const outcome = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'run two notes' }] });

  const commandItems = store.items(thread.id).filter((item) => item.type === 'tool_result' || item.type === 'command_execution');

  return {
    batch: {
      ordered: batchResults.map((result, index) => ({
        index,
        success: result.success,
        output: result.output.slice(0, 50),
      })),
      trace: router.trace.map((entry) => ({ callId: entry.callId, toolName: entry.toolName, ok: entry.ok, order: entry.order, note: entry.note })),
    },
    longOutput: {
      success: longResult.success,
      truncated: longResult.output.includes('[output truncated by router]'),
      length: longResult.output.length,
      head: longResult.output.slice(0, 20),
    },
    loop: {
      status: outcome.status,
      toolCalls: outcome.toolCalls,
      itemTypes: store.items(thread.id).map((item) => item.type),
      toolResults: commandItems.map((item) => ({ callId: item.callId, success: item.success, output: item.output })),
      loopTrace: loopRouter.trace.map((entry) => ({ toolName: entry.toolName, ok: entry.ok })),
    },
    lesson: 'executeBatch 用 Promise.all 并发派发并按调用序号对齐结果，轨迹记录起止序号；教学版 loop 在一轮内按 for 循环逐个 await 工具调用（顺序执行），真实 codex 的并行度由工具的 supports_parallel 与读写锁决定',
  };
}
