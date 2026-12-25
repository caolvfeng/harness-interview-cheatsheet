import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { createMiniDsh } from '../mini_dsh/runtime.ts';
import { Context } from '../mini_dsh/context.ts';
import { AgentLoop } from '../mini_dsh/loop.ts';
import { Session } from '../mini_dsh/session.ts';
import { ScriptedLLMProvider, createToolCall } from '../mini_dsh/llm.ts';

describe('AgentLoop 编排', () => {
  it('完成模型调用、工具执行和最终回答', async () => {
    const ctx = await createMiniDsh();
    ctx.llm.register(new ScriptedLLMProvider('p', ['m'], [
      { toolCalls: createToolCall('echo', { text: 'hello' }) },
      { content: 'done' },
    ]));
    const session = ctx.sessions.create();
    const result = await ctx.agentLoop.run(session, 'task');
    assert.equal(result.iterations, 2);
    assert.equal(result.finalText, 'done');
    assert.deepEqual(session.events.map((event) => event.type), [
      'turn/start',
      'user/message',
      'system/message',
      'assistant/message',
      'tool/call',
      'tool/result',
      'assistant/message',
      'turn/end',
    ]);
  });

  it('工具结果进入下一轮模型上下文', async () => {
    const ctx = await createMiniDsh();
    ctx.llm.register(new ScriptedLLMProvider('p', ['m'], [
      { toolCalls: createToolCall('echo', { text: 'data' }) },
      { content: 'final' },
    ]));
    const session = ctx.sessions.create();
    await ctx.agentLoop.run(session, 'task');
    const toolMessage = session.deriveMessages().find((message) => message.role === 'tool');
    assert.equal(toolMessage.content, 'data');
  });

  it('工具不存在时记录错误并继续下一轮', async () => {
    const ctx = await createMiniDsh();
    ctx.llm.register(new ScriptedLLMProvider('p', ['m'], [
      { toolCalls: [{ id: 'bad_call', name: 'missing', arguments: {} }] },
      { content: 'recovered' },
    ]));
    const session = ctx.sessions.create();
    const result = await ctx.agentLoop.run(session, 'task');
    assert.equal(result.finalText, 'recovered');
    const toolMessage = session.deriveMessages().find((message) => message.role === 'tool');
    assert.match(toolMessage.content, /工具不存在/);
  });

  it('达到最大迭代次数后停止，避免无限工具循环', async () => {
    const ctx = await createMiniDsh();
    ctx.llm.register(new ScriptedLLMProvider('loop', ['m'], [
      { toolCalls: createToolCall('echo', { text: 'again' }) },
    ]));
    const session = ctx.sessions.create();
    const result = await ctx.agentLoop.run(session, 'task');
    assert.equal(result.iterations, 6);
    assert.equal(result.finish, 'max_iterations');
    assert.equal(session.events.at(-1).type, 'turn/end');
    assert.equal(session.events.at(-1).payload.finish, 'max_iterations');
  });

  it('工具抛异常时仍记录 isError 并进入下一轮模型上下文', async () => {
    const ctx = await createMiniDsh();
    ctx.tools.register({
      name: 'crash',
      description: 'crash',
      inputSchema: {},
      async execute() {
        throw new Error('kaput');
      },
    });
    ctx.llm.register(new ScriptedLLMProvider('p', ['m'], [
      { toolCalls: [{ id: 'crash_call', name: 'crash', arguments: {} }] },
      { content: 'handled' },
    ]));
    const session = ctx.sessions.create();
    const result = await ctx.agentLoop.run(session, 'task');
    assert.equal(result.finalText, 'handled');
    assert.equal(result.finish, 'stop');
    const toolMessage = session.deriveMessages().find((message) => message.role === 'tool');
    assert.match(toolMessage.content, /工具执行失败：kaput/);
  });

  it('缺少 llm 服务时抛出明确错误', async () => {
    const emptyCtx = Context.createRoot();
    const loop = new AgentLoop(emptyCtx);
    const session = new Session();
    await assert.rejects(loop.run(session, 'task'), /缺少 llm/);
  });
});
