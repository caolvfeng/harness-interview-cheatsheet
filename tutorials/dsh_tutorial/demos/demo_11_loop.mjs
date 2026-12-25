import { createMiniDsh } from '../mini_dsh/runtime.ts';
import { ScriptedLLMProvider, createToolCall } from '../mini_dsh/llm.ts';

export const name = '11_AgentLoop端到端';

export async function run() {
  const ctx = await createMiniDsh();
  ctx.llm.register(new ScriptedLLMProvider('scripted', ['demo-model'], [
    { toolCalls: createToolCall('echo', { text: 'first' }) },
    { content: '任务完成' },
  ]));
  const session = ctx.sessions.create();
  const result = await ctx.agentLoop.run(session, '执行演示');
  return {
    result,
    eventTypes: session.events.map((event) => event.type),
    messages: session.deriveMessages(),
  };
}
