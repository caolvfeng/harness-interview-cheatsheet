import { createMiniDsh } from '../mini_dsh/runtime.ts';
import { ScriptedLLMProvider, createToolCall } from '../mini_dsh/llm.ts';
import { InProcessSubagentProvider } from '../mini_dsh/subagents.ts';

export const name = 'capstone_插件化长任务';

export async function run() {
  const ctx = await createMiniDsh();
  ctx.planning.setGoal('离线生成一份可验收交付说明');
  ctx.planning.addPlan('plan-1', '# 交付计划\n1. 写文件\n2. 校验\n3. 汇报');
  ctx.planning.approvePlan('plan-1');
  ctx.planning.addTodo('todo-1', '写入交付说明');
  ctx.planning.addTodo('todo-2', '执行校验并汇报');

  const runner = async (task, provider) => {
    const childSession = ctx.sessions.create();
    return {
      provider,
      sessionId: childSession.id,
      output: `子代理已处理：${task}`,
    };
  };
  const removeSpawn = ctx.subagents.register(new InProcessSubagentProvider('spawn', runner));
  const removeFork = ctx.subagents.register(new InProcessSubagentProvider('fork', runner));
  const subagent = await ctx.subagents.run('spawn', '检查插件树');

  ctx.llm.register(new ScriptedLLMProvider('capstone-model', ['long-task-model'], [
    { toolCalls: createToolCall('write_file', { path: '/workspace/DELIVERY.md', content: '# Delivery\nall checks passed' }) },
    { toolCalls: createToolCall('echo', { text: 'verify' }) },
    { content: '长任务完成，交付文件已生成，子代理检查通过。' },
  ]));

  const session = ctx.sessions.create();
  const result = await ctx.agentLoop.run(session, '执行插件化长任务');
  ctx.planning.updateTodo('todo-1', 'completed');
  ctx.planning.updateTodo('todo-2', 'completed');

  const summary = {
    goal: ctx.planning.goal,
    plan: ctx.planning.listPlans(),
    todos: ctx.planning.listTodos(),
    subagent,
    result,
    delivery: ctx.fs.read('/workspace/DELIVERY.md'),
    eventCount: session.events.length,
  };
  removeSpawn();
  removeFork();
  return summary;
}
