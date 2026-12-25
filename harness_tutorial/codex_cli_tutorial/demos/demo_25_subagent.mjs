// 第 25 章：多代理——角色注册表、子代理线程、深度守卫与消息板。
// (a) 直接 spawn 一个 explorer 子代理；(b) 端到端：父模型发 spawn_agent 工具调用派生 worker；
// (c) 深度守卫：子代理再想派生被拒，留下失败 tool_result；(d) 给已结束的代理发消息被拒收。
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
} from '../mini_codex/index.ts';
import { AgentManager, registerMultiAgentTools } from '../mini_codex/agents.ts';

export const name = '25_subagent';

export async function run() {
  resetIdCounter();

  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();

  // 父模型：第一步调 spawn_agent 派生 worker，第二步给最终答复
  const parentModel = new ScriptedModel({
    id: 'provider-parent',
    models: ['codex-parent'],
    script: [
      { toolCalls: [{ name: 'spawn_agent', arguments: { role: 'worker', prompt: 'fix the typo in README', model: 'codex-explorer' } }] },
      { text: 'parent final: delegated and summarized' },
    ],
  });
  // 子代理模型：按调用顺序服务 (a) explorer、(b) worker、(c) 试图再派生的 explorer
  const childModel = new ScriptedModel({
    id: 'provider-child',
    models: ['codex-explorer'],
    script: [
      { text: 'explored: 3 files listed, no changes made' },
      { text: 'worker: applied one patch to README' },
      { toolCalls: [{ name: 'spawn_agent', arguments: { role: 'explorer', prompt: 'go deeper', model: 'codex-explorer' } }] },
      { text: 'gave up after depth guard rejected the nested spawn' },
    ],
  });
  models.register(parentModel);
  models.register(childModel);

  const manager = new ThreadManager({ store, events, models, tools, maxIterations: 6 });
  const agents = new AgentManager({ manager, events, maxDepth: 1 });

  const parent = manager.startThread({ model: 'codex-parent', label: 'demo25-parent' });
  registerMultiAgentTools(tools, agents, { parentThreadId: parent.id });

  // (a) 直接派生 explorer 子代理
  const recordA = await agents.spawn(parent.id, 'explorer', 'inspect repo', { model: 'codex-explorer' });
  const threadA = store.get(recordA.threadId);
  const itemTypesA = threadA.turns.flatMap((turn) => turn.items.map((item) => item.type));

  // (b) 端到端：父模型通过 spawn_agent 工具调用派生 worker
  const parentOutcome = await manager.submit(parent.id, { type: 'user_input', items: [{ type: 'text', text: 'handle the repo' }] });
  const parentThread = store.get(parent.id);
  const parentItemTypes = parentThread.turns.flatMap((turn) => turn.items.map((item) => item.type));

  // (c) 深度守卫：再派生一个 explorer，它的模型想继续 spawn_agent，被 maxDepth=1 拒绝
  const recordC = await agents.spawn(parent.id, 'explorer', 'go deeper', { model: 'codex-explorer' });
  const threadC = store.get(recordC.threadId);
  const failedResult = threadC.turns
    .flatMap((turn) => turn.items)
    .find((item) => item.type === 'tool_result' && item.success === false);

  // (d) 消息板：给已 done 的代理发消息返回 false
  const acceptedByDone = agents.sendMessage(recordA.agentId, 'parent', 'follow up later');

  return {
    directSpawn: {
      agentId: recordA.agentId,
      threadId: recordA.threadId,
      role: recordA.role,
      depth: recordA.depth,
      status: recordA.status,
      summary: recordA.summary,
      itemTypes: itemTypesA,
    },
    endToEnd: {
      parentStatus: parentOutcome.status,
      parentFinalText: parentOutcome.finalText,
      parentItemTypes,
      agentsList: agents.list(),
    },
    depthGuard: {
      childThreadId: recordC.threadId,
      depth: recordC.depth,
      childSummary: recordC.summary,
      failedToolResult: failedResult
        ? { toolName: failedResult.toolName, success: failedResult.success, output: failedResult.output }
        : null,
    },
    messageBoard: { acceptedByDone },
    lesson: '多代理 = 角色（受限覆盖沙箱/审批）+ 独立子线程 + 深度守卫 + 消息板；父线程通过 spawn/send/wait 工具面委派，超限派生在工具层就被拒成失败结果，已结束的代理拒收后续消息',
  };
}
