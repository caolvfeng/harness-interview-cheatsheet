// 第 7 章：系统指令装配——base/环境/AGENTS.md/用户指令分层组装与增量变更检测
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  textInput,
} from '../mini_codex/index.ts';
import { createContextBuilder } from '../mini_codex/context.ts';

export const name = '07_instructions';

export async function run() {
  resetIdCounter();
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();

  const model = new ScriptedModel({
    id: 'scripted',
    models: ['codex-mini'],
    script: [{ text: '已按要求完成工具模块整理。' }],
  });
  models.register(model);

  const initialAgentsMd = '# Package rules\n- 先跑测试再提交。\n- 改动范围保持在本包内。';
  const context = createContextBuilder({
    environment: {
      cwd: '/workspace',
      shell: 'bash',
      approvalPolicy: 'on-request',
      sandbox: 'workspace-write',
      networkAccess: 'restricted',
      writableRoots: ['/workspace'],
    },
    agentsMd: initialAgentsMd,
    userInstructions: '用中文回复。',
  });

  const manager = new ThreadManager({ store, events, models, tools, context });
  const thread = manager.startThread({ cwd: '/workspace' });
  const firstOutcome = await manager.submit(thread.id, { type: 'user_input', items: textInput('请整理一下工具模块。') });
  await manager.waitForIdle(thread.id);

  const firstRequest = model.requests[0];
  const sourcesBefore = context.sources();
  const reconcileBefore = context.reconcile(thread);

  // 运行中改 AGENTS.md，再跑一轮：reconcile 应检出 agents_md 变化并给出追加提示。
  context.refreshAgentsMd('# Package rules\n- 新增：禁止提交调试日志。');
  const reconcileAfter = context.reconcile(thread);
  const secondOutcome = await manager.submit(thread.id, { type: 'user_input', items: textInput('再检查一下日志残留。') });
  await manager.waitForIdle(thread.id);

  return {
    lesson:
      '系统指令由 base 指令 + 具名指令源（environment/agents_md/user_instructions）分层组装；每个源用内容指纹做增量检测，源文本变了才附更新提示。',
    round1: {
      instructionsLength: firstRequest.instructions.length,
      sources: sourcesBefore,
      instructionSnippet: firstRequest.instructions.slice(0, 180),
      inputCount: firstRequest.input.length,
      inputShapes: firstRequest.input.map((item) => item.type),
      reconcileChanged: reconcileBefore.changed,
    },
    round2: {
      reconcileChanged: reconcileAfter.changed,
      appended: reconcileAfter.appended,
      sources: context.sources(),
      instructionContainsNewRule: model.requests[1].instructions.includes('调试日志'),
    },
    turnOutcomes: [firstOutcome.status, secondOutcome.status],
  };
}
