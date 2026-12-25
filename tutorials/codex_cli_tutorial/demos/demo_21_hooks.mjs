// 第 21 章：Hooks 生命周期——PreToolUse 拦截、PostToolUse 打码、UserPromptSubmit 拦截与 onlyManaged 跳过
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ThreadManager,
  ScriptedModel,
  toolOk,
} from '../mini_codex/index.ts';
import { HookBus, buildHookBus, createHookHandler } from '../mini_codex/hooks.ts';

function makeHarness(bus, script) {
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();
  models.register(script);

  const manager = new ThreadManager({ store, events, models, tools, hooks: bus });

  const echoSchema = {
    type: 'object',
    properties: { text: { type: 'string' }, command: { type: 'string' } },
  };
  tools.register(
    { name: 'echo', description: '回显文本（教学替身）。', kind: 'function', inputSchema: echoSchema },
    async (args) => toolOk(String(args.text ?? args.command ?? '')),
  );

  return { events, store, models, tools, manager };
}

function lastToolOutput(store, threadId) {
  return store.items(threadId).filter((item) => item.type === 'tool_result').map((item) => item.output);
}

export const name = '21_hooks';

export async function run() {
  resetIdCounter();

  // ---- 场景 1：PostToolUse 审计 + 密钥打码 ----
  const bus1 = new HookBus();
  bus1.register({ id: 'h1', event: 'post_tool_use', command: 'audit', handler: createHookHandler('audit') });
  bus1.register({ id: 'h2', event: 'post_tool_use', command: 'redact-secrets', handler: createHookHandler('redact-secrets') });
  const h1 = makeHarness(
    bus1,
    new ScriptedModel({
      id: 's1',
      models: ['codex-mini'],
      script: [{ toolCalls: [{ name: 'echo', arguments: { text: 'token=sk-abc123XYZ and plain' } }] }, { text: 'done' }],
    }),
  );
  const t1 = h1.manager.startThread();
  await h1.manager.submit(t1.id, { type: 'user_input', items: [{ type: 'text', text: '回显一条带密钥的文本' }] });

  // ---- 场景 2：PreToolUse 拦截 rm -rf ----
  const bus2 = new HookBus();
  bus2.register({ id: 'h3', event: 'pre_tool_use', command: 'block-rm', handler: createHookHandler('block-rm') });
  const h2 = makeHarness(
    bus2,
    new ScriptedModel({
      id: 's2',
      models: ['codex-mini'],
      script: [{ toolCalls: [{ name: 'shell', arguments: { command: 'rm -rf /tmp/x' } }] }, { text: 'done' }],
    }),
  );
  // block-rm 规则按 toolName='shell' 判断，补一个同名工具。
  h2.tools.register(
    { name: 'shell', description: 'shell 替身。', kind: 'shell', inputSchema: { type: 'object', properties: { command: { type: 'string' } }, required: ['command'] } },
    async (args) => toolOk(String(args.command ?? '')),
  );
  const t2 = h2.manager.startThread();
  await h2.manager.submit(t2.id, { type: 'user_input', items: [{ type: 'text', text: '删除临时目录' }] });

  // ---- 场景 3：UserPromptSubmit 拦截含违禁词的提示 ----
  const bus3 = new HookBus();
  bus3.register({
    id: 'h4',
    event: 'user_prompt_submit',
    command: 'block-prompt',
    handler: (payload) => (payload.prompt?.includes('forbidden') ? { blocked: true, reason: 'prompt contains forbidden keyword' } : {}),
  });
  const h3 = makeHarness(
    bus3,
    new ScriptedModel({ id: 's3', models: ['codex-mini'], script: [{ text: 'ignored' }] }),
  );
  const t3 = h3.manager.startThread();
  const outcome3 = await h3.manager.submit(t3.id, { type: 'user_input', items: [{ type: 'text', text: 'this request is forbidden' }] });

  // ---- 场景 4：onlyManaged 模式跳过非托管 hook ----
  const built = buildHookBus(
    [
      { event: 'pre_tool_use', command: 'block-rm', origin: 'managed', managed: true },
      { event: 'user_prompt_submit', command: 'audit', origin: 'project', managed: false },
    ],
    { onlyManaged: true },
  );

  return {
    lesson: 'Hook 按事件顺序执行：PreToolUse 可拦截危险命令，PostToolUse 可改写输出（如打码密钥），UserPromptSubmit 可拦截输入；托管约束下非托管 hook 在注册阶段即被跳过。',
    scenario1: { calls: bus1.calls, toolOutputs: lastToolOutput(h1.store, t1.id) },
    scenario2: { calls: bus2.calls, toolOutputs: lastToolOutput(h2.store, t2.id) },
    scenario3: { status: outcome3.status, error: outcome3.note, calls: bus3.calls },
    scenario4: { registered: built.registered, skipped: built.skipped, skippedDetail: built.bus.skipped, hookEvents: built.bus.hooks.map((hook) => ({ id: hook.id, event: hook.event, managed: hook.managed })) },
  };
}
