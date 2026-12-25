// 第 3 章：Agent Loop——一轮 turn 从用户输入到模型停下的完整生命周期。
// 用最小学会：一次采样 → 工具调用回填 → 第二次采样 → 自然结束；以及迭代上限、模型异常两条失败路径。
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  toolOk,
  toolError,
} from '../mini_codex/index.ts';

function buildRuntime(script, options = {}) {
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();

  // 一个最小工具：echo，把参数原样回显
  tools.register(
    { name: 'echo', description: 'echo back the text', kind: 'function', inputSchema: { type: 'object', properties: { text: { type: 'string' } }, required: ['text'] } },
    async (args) => (typeof args.text === 'string' ? toolOk(`echo:${args.text}`) : toolError('text is required')),
  );

  const model = new ScriptedModel({ id: 'scripted', models: ['codex-mini'], script });
  models.register(model);
  const manager = new ThreadManager({ store, events, models, tools, maxIterations: options.maxIterations ?? 12 });
  return { events, store, models, tools, model, manager };
}

export const name = '03_agent_loop';

export async function run() {
  resetIdCounter();

  // (a) 正常路径：第 1 次采样发起工具调用 → 回填结果 → 第 2 次采样给出最终回答
  const normal = buildRuntime([{ reasoning: 'need echo', toolCalls: [{ name: 'echo', arguments: { text: 'hello' } }] }, { text: 'all done' }]);
  const thread = normal.manager.startThread({ cwd: '/workspace' });
  const normalOutcome = await normal.manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'echo hello' }] });

  const normalEvents = normal.events.log.map((event) => event.type);
  const firstRequest = normal.model.requests[0];

  // (b) 迭代上限：模型每一步都调工具，maxIterations=3 后强制失败
  const looping = buildRuntime(
    [
      { toolCalls: [{ name: 'echo', arguments: { text: '1' } }] },
      { toolCalls: [{ name: 'echo', arguments: { text: '2' } }] },
      { toolCalls: [{ name: 'echo', arguments: { text: '3' } }] },
      { toolCalls: [{ name: 'echo', arguments: { text: '4' } }] },
    ],
    { maxIterations: 3 },
  );
  const loopThread = looping.manager.startThread({ cwd: '/workspace' });
  const loopOutcome = await looping.manager.submit(loopThread.id, { type: 'user_input', items: [{ type: 'text', text: 'loop forever' }] });

  // (c) 模型抛错：ScriptedModel.crashAt 模拟网络/服务崩溃，turn 记为 failed 而不是让进程崩
  const crashing = buildRuntime([{ text: 'never reached' }]);
  crashing.model.crashAt = [0];
  const crashThread = crashing.manager.startThread({ cwd: '/workspace' });
  const crashOutcome = await crashing.manager.submit(crashThread.id, { type: 'user_input', items: [{ type: 'text', text: 'boom' }] });

  return {
    normal: {
      status: normalOutcome.status,
      iterations: normalOutcome.iterations,
      toolCalls: normalOutcome.toolCalls,
      finalText: normalOutcome.finalText,
      itemTypes: normal.store.items(thread.id).map((item) => item.type),
      eventTypes: normalEvents.filter((type, index) => index < 14 || type === 'turn_completed'),
      modelRequests: normal.model.requests.length,
      firstRequest: {
        instructionsLength: firstRequest.instructions.length,
        inputTypes: firstRequest.input.map((entry) => entry.type),
        toolNames: firstRequest.tools.map((tool) => tool.name),
      },
      secondRequestInputTypes: normal.model.requests[1].input.map((entry) => entry.type),
      usage: normal.store.turn(thread.id, normalOutcome.turnId).tokenUsage,
    },
    maxIterations: {
      status: loopOutcome.status,
      note: loopOutcome.note,
      iterations: loopOutcome.iterations,
      toolCalls: loopOutcome.toolCalls,
      errorItems: looping.store.items(loopThread.id).filter((item) => item.type === 'error').map((item) => item.text),
    },
    crash: {
      status: crashOutcome.status,
      note: crashOutcome.note,
      turnStatus: crashing.store.turn(crashThread.id, crashOutcome.turnId).status,
      errorEventCount: crashing.events.byType('error').length,
    },
    lesson: '一轮 turn = 记录输入 → 循环(采样 → 记录产出 → 执行工具回填) → 收尾发事件；模型异常与迭代上限都必须变成可观测的终态，而不是让循环挂死或抛出进程',
  };
}