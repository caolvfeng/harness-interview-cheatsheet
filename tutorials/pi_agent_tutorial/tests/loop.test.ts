import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Agent } from '../src/mini_pi/agent.ts';
import { runAgentLoopContinue, type AgentContext } from '../src/mini_pi/agent_loop.ts';
import { EchoLLM, MockLLM, createModel } from '../src/mini_pi/llm.ts';
import {
  createAssistantMessage,
  createSystemMessage,
  createUserMessage,
  getAssistantText,
  getToolCalls,
} from '../src/mini_pi/messages.ts';
import { createTextResult, type AgentTool } from '../src/mini_pi/tools.ts';
import { collectEvents, eventTypes, makeEchoTool, sleep } from './helpers.ts';

function makeAddTool(): { tool: AgentTool; calls: unknown[] } {
  const calls: unknown[] = [];
  const tool: AgentTool<{ a: number; b: number }> = {
    name: 'add',
    description: '两数相加',
    parameters: {
      type: 'object',
      properties: { a: { type: 'number' }, b: { type: 'number' } },
      required: ['a', 'b'],
    },
    async execute(_id, args) {
      calls.push(args);
      return createTextResult(String(args.a + args.b), { sum: args.a + args.b });
    },
  };
  return { tool, calls };
}

test('一次纯文本对话：事件序列固定，模型看到了初始 system 消息', async () => {
  const llm = new MockLLM([{ text: '你好，世界' }]);
  const agent = new Agent({ streamFn: llm.streamFn, systemPrompt: '你是测试助手' });
  const events = collectEvents(agent);

  const result = await agent.prompt('打个招呼');

  assert.equal(result.status, 'completed');
  assert.equal(agent.getLastAssistantText(), '你好，世界');
  assert.equal(llm.callCount, 1);

  const types = eventTypes(events);
  assert.equal(types[0], 'agent_start');
  assert.equal(types[1], 'turn_start');
  assert.equal(types.at(-3), 'turn_end');
  assert.equal(types.at(-2), 'agent_end');
  assert.equal(types.at(-1), 'agent_settled');

  // 流式文本被切成 4 字一块：'你好，世界' → ['你好，世', '界']
  const updates = events.filter((e) => e.type === 'message_update');
  assert.equal(updates.length, 2);
  assert.equal(updates.map((e) => (e.type === 'message_update' ? e.text : '')).join(''), '你好，世界');

  // 第一次请求：system 在前、user 在后；system 消息记录了初始工具集（空）
  const req = llm.requests[0];
  assert.deepEqual(req.messages.map((m) => m.role), ['system', 'user']);
  assert.equal(req.messages[0].role === 'system' && req.messages[0].content, '你是测试助手');
  assert.deepEqual(req.messages[0].role === 'system' && req.messages[0].tools, []);
  assert.equal(req.tools.length, 0);
});

test('工具调用闭环：模型 → 工具 → 工具结果回灌 → 最终回答', async () => {
  const llm = new MockLLM([
    { text: '我先算一下', toolCalls: [{ name: 'add', arguments: { a: 2, b: 3 } }] },
    { text: '结果是 5' },
  ]);
  const { tool, calls } = makeAddTool();
  const agent = new Agent({ streamFn: llm.streamFn, tools: [tool] });
  const events = collectEvents(agent);

  const result = await agent.prompt('2+3 等于几');

  assert.equal(result.status, 'completed');
  assert.equal(llm.callCount, 2);
  assert.equal(calls.length, 1);

  // 第二次请求里能同时看到 assistant(toolCall) 与 toolResult
  const second = llm.requests[1];
  assert.deepEqual(second.messages.map((m) => m.role), ['system', 'user', 'assistant', 'toolResult']);
  const toolResultMsg = second.messages[3];
  assert.equal(toolResultMsg.role === 'toolResult' && toolResultMsg.toolName, 'add');
  assert.equal(toolResultMsg.role === 'toolResult' && toolResultMsg.content[0].text, '5');
  assert.equal(toolResultMsg.role === 'toolResult' && toolResultMsg.isError, false);
  // 模型请求里工具定义被转换成 ToolDefinition
  assert.deepEqual(second.tools.map((t) => t.name), ['add']);

  // 事件里有完整的工具生命周期
  assert.ok(events.some((e) => e.type === 'tool_execution_start' && e.toolName === 'add'));
  assert.ok(events.some((e) => e.type === 'tool_execution_end' && e.toolName === 'add' && e.isError === false));
  assert.equal(agent.getLastAssistantText(), '结果是 5');
  assert.equal(agent.getMessages().filter((m) => m.role === 'toolResult').length, 1);
});

test('beforeToolCall 阻断：工具不执行，返回错误结果，循环继续让模型收尾', async () => {
  let sideEffect = false;
  const danger: AgentTool = {
    name: 'danger',
    description: '危险操作',
    parameters: { type: 'object', properties: { target: { type: 'string' } }, required: ['target'] },
    async execute() {
      sideEffect = true;
      return createTextResult('done');
    },
  };
  const llm = new MockLLM([
    { toolCalls: [{ name: 'danger', arguments: { target: 'prod' } }] },
    { text: '操作已被拦截，我将停止。' },
  ]);
  const agent = new Agent({
    streamFn: llm.streamFn,
    tools: [danger],
    beforeToolCall: ({ toolCall }) =>
      toolCall.name === 'danger' ? { block: true, reason: '危险操作已拦截' } : undefined,
  });

  const result = await agent.prompt('删掉生产数据');

  assert.equal(sideEffect, false, '被阻断的工具绝不能执行');
  assert.equal(result.status, 'completed');
  assert.equal(llm.callCount, 2);
  const tr = agent.getMessages().find((m) => m.role === 'toolResult');
  assert.ok(tr && tr.role === 'toolResult');
  assert.equal(tr.isError, true);
  assert.equal(tr.content[0].text, '危险操作已拦截');
});

test('afterToolCall 改写结果：模型看到的是脱敏后的内容', async () => {
  const { tool } = makeEchoTool('echo');
  const llm = new MockLLM([{ toolCalls: [{ name: 'echo', arguments: { text: 'secret-token' } }] }, { text: '收到' }]);
  const agent = new Agent({
    streamFn: llm.streamFn,
    tools: [tool],
    afterToolCall: ({ result }) => ({
      content: [{ type: 'text', text: `[已脱敏] ${result.content[0].text.length} 字符` }],
    }),
  });

  await agent.prompt('回显 token');

  const tr = agent.getMessages().find((m) => m.role === 'toolResult');
  assert.ok(tr && tr.role === 'toolResult');
  assert.match(tr.content[0].text, /^\[已脱敏\]/);
  assert.equal(tr.content[0].text.includes('secret-token'), false);
  // 模型在第二轮看到的也是脱敏内容
  const seen = llm.requests[1].messages.find((m) => m.role === 'toolResult');
  assert.ok(seen && seen.role === 'toolResult' && seen.content[0].text.startsWith('[已脱敏]'));
});

test('参数校验失败与未知工具：都变成 isError 结果，不抛异常', async () => {
  const { tool, calls } = makeAddTool();
  const llm = new MockLLM([
    {
      toolCalls: [
        { name: 'add', arguments: { a: '不是数字' } },
        { name: 'not_exist', arguments: {} },
      ],
    },
    { text: '参数有问题，已修正思路' },
  ]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: [tool] });

  const result = await agent.prompt('试试错误调用');

  assert.equal(result.status, 'completed');
  assert.equal(calls.length, 0);
  const trs = agent.getMessages().filter((m) => m.role === 'toolResult');
  assert.equal(trs.length, 2);
  assert.match(trs[0].content[0].text, /参数校验失败/);
  assert.match(trs[1].content[0].text, /not found/);
  assert.ok(trs.every((m) => m.isError === true));
});

test('工具抛异常：被收口为 isError 结果，循环不崩溃', async () => {
  const boom: AgentTool = {
    name: 'boom',
    description: '总是抛错',
    parameters: { type: 'object', properties: {} },
    async execute() {
      throw new Error('磁盘满了');
    },
  };
  const llm = new MockLLM([{ toolCalls: [{ name: 'boom', arguments: {} }] }, { text: '工具报错了，我换个办法' }]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: [boom] });
  const result = await agent.prompt('执行');
  assert.equal(result.status, 'completed');
  const tr = agent.getMessages().find((m) => m.role === 'toolResult');
  assert.ok(tr && tr.role === 'toolResult');
  assert.equal(tr.isError, true);
  assert.equal(tr.content[0].text, '磁盘满了');
});

test('并行执行：同批工具真正并发，结果顺序与调用顺序一致', async () => {
  const makeSlow = (state: { active: number; maxActive: number }): AgentTool => ({
    name: 'slow',
    description: '慢工具',
    parameters: { type: 'object', properties: { tag: { type: 'string' } }, required: ['tag'] },
    async execute(_id, args) {
      state.active++;
      state.maxActive = Math.max(state.maxActive, state.active);
      await sleep(25);
      state.active--;
      return createTextResult(String(args.tag));
    },
  });
  const state = { active: 0, maxActive: 0 };
  const llm = new MockLLM([
    { toolCalls: [{ name: 'slow', arguments: { tag: 'first' } }, { name: 'slow', arguments: { tag: 'second' } }] },
    { text: '都完成了' },
  ]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: [makeSlow(state)] });

  await agent.prompt('并行跑两个');

  assert.equal(state.maxActive, 2, '两个工具调用应同时在执行');
  const trs = agent.getMessages().filter((m) => m.role === 'toolResult');
  assert.deepEqual(
    trs.map((m) => m.content[0].text),
    ['first', 'second'],
  );
});

test('串行执行：任一工具声明 sequential 时整批串行', async () => {
  const state = { active: 0, maxActive: 0 };
  const slow: AgentTool = {
    name: 'slow',
    description: '慢工具',
    parameters: { type: 'object', properties: { tag: { type: 'string' } }, required: ['tag'] },
    executionMode: 'sequential',
    async execute(_id, args) {
      state.active++;
      state.maxActive = Math.max(state.maxActive, state.active);
      await sleep(15);
      state.active--;
      return createTextResult(String(args.tag));
    },
  };
  const llm = new MockLLM([
    { toolCalls: [{ name: 'slow', arguments: { tag: 'a' } }, { name: 'slow', arguments: { tag: 'b' } }] },
    { text: '好' },
  ]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: [slow] });
  await agent.prompt('顺序跑');

  assert.equal(state.maxActive, 1);
  const trs = agent.getMessages().filter((m) => m.role === 'toolResult');
  assert.deepEqual(
    trs.map((m) => m.content[0].text),
    ['a', 'b'],
  );
});

test('terminate 工具：执行完立即结束循环，不再请求模型', async () => {
  const finish: AgentTool = {
    name: 'finish',
    description: '提交最终答案并结束',
    parameters: { type: 'object', properties: { answer: { type: 'string' } }, required: ['answer'] },
    async execute(_id, args) {
      return { content: [{ type: 'text', text: `最终答案：${args.answer}` }], terminate: true };
    },
  };
  const llm = new MockLLM([{ toolCalls: [{ name: 'finish', arguments: { answer: '42' } }] }, { text: '这一轮不应被请求' }]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: [finish] });

  const result = await agent.prompt('直接给答案');

  assert.equal(result.status, 'completed');
  assert.equal(llm.callCount, 1);
  const tr = agent.getMessages().find((m) => m.role === 'toolResult');
  assert.equal(tr?.role === 'toolResult' && tr.terminate, true);
});

test('截断保护：stopReason=length 时工具不执行，全部返回 isError 让模型重发', async () => {
  const { tool, calls } = makeAddTool();
  const llm = new MockLLM([
    { toolCalls: [{ name: 'add', arguments: { a: 1, b: 1 } }], stopReason: 'length' },
    { text: '重新发起了完整的调用' },
  ]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: [tool] });

  const result = await agent.prompt('算一下');

  assert.equal(result.status, 'completed');
  assert.equal(calls.length, 0, '被截断的工具调用绝不能执行');
  assert.equal(llm.callCount, 2);
  const tr = agent.getMessages().find((m) => m.role === 'toolResult');
  assert.ok(tr && tr.role === 'toolResult');
  assert.equal(tr.isError, true);
  assert.match(tr.content[0].text, /not executed/);
  assert.match(tr.content[0].text, /token limit/);
});

test('maxTurns 上限：防止工具调用死循环', async () => {
  const again: AgentTool = {
    name: 'again',
    description: '永远成功',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return createTextResult('ok');
    },
  };
  const script = Array.from({ length: 5 }, () => ({ toolCalls: [{ name: 'again', arguments: {} }] }));
  const llm = new MockLLM(script);
  const agent = new Agent({ streamFn: llm.streamFn, tools: [again], maxTurns: 2 });
  const events = collectEvents(agent);

  const result = await agent.prompt('一直调工具');

  assert.equal(result.status, 'max_turns');
  assert.equal(llm.callCount, 2);
  assert.ok(events.some((e) => e.type === 'agent_end'));
  assert.equal(events.at(-1)?.type, 'agent_settled');
});

test('abort：中断后返回 aborted，广播完整收尾事件', async () => {
  const llm = new MockLLM([{ text: '这是一段很慢的回答', delayMs: 300 }]);
  const agent = new Agent({ streamFn: llm.streamFn });
  const events = collectEvents(agent);

  const pending = agent.prompt('慢慢想');
  await sleep(30);
  assert.equal(agent.isStreaming, true);
  agent.abort();
  const result = await pending;

  assert.equal(result.status, 'aborted');
  assert.equal(agent.isStreaming, false);
  const types = eventTypes(events);
  assert.equal(types.at(-2), 'agent_end');
  assert.equal(types.at(-1), 'agent_settled');
  const lastAssistant = agent.getMessages().findLast((m) => m.role === 'assistant');
  assert.equal(lastAssistant?.role === 'assistant' && lastAssistant.stopReason, 'aborted');
});

test('并发保护：运行中再次调用 prompt 直接抛错', async () => {
  const llm = new MockLLM([{ text: '第一轮', delayMs: 60 }]);
  const agent = new Agent({ streamFn: llm.streamFn });
  const first = agent.prompt('第一条');
  await assert.rejects(() => agent.prompt('第二条'), /上一个任务仍在执行/);
  const result = await first;
  assert.equal(result.status, 'completed');
});

test('模型返回 error：循环以 error 结束', async () => {
  const llm = new MockLLM([{ stopReason: 'error', errorMessage: '上游 500' }]);
  const agent = new Agent({ streamFn: llm.streamFn });
  const result = await agent.prompt('你好');
  assert.equal(result.status, 'error');
  const last = agent.getMessages().findLast((m) => m.role === 'assistant');
  assert.equal(last?.role === 'assistant' && last.errorMessage, '上游 500');
});

test('steering：在 turn_end 时插话，下一轮模型请求能看到它', async () => {
  const llm = new MockLLM([{ text: '第一次回答' }, { text: '第二次回答（已采纳插话）' }]);
  const agent = new Agent({ streamFn: llm.streamFn });
  let steered = false;
  agent.subscribe((event) => {
    if (event.type === 'turn_end' && !steered) {
      steered = true;
      agent.steer('补充：换个角度');
    }
  });

  const result = await agent.prompt('帮我分析问题');

  assert.equal(result.status, 'completed');
  assert.equal(llm.callCount, 2);
  const secondReq = llm.requests[1].messages;
  assert.deepEqual(secondReq.map((m) => m.role), ['system', 'user', 'assistant', 'user']);
  assert.equal(secondReq[3].role === 'user' && secondReq[3].content, '补充：换个角度');
  assert.equal(result.newMessages.some((m) => m.role === 'user' && m.content === '补充：换个角度'), true);
});

test('follow-up：本轮结束后按排队消息再开一轮', async () => {
  const llm = new MockLLM([{ text: '第一个问题的答案' }, { text: '第二个问题的答案' }]);
  const agent = new Agent({ streamFn: llm.streamFn });
  let followed = false;
  agent.subscribe((event) => {
    if (event.type === 'turn_end' && !followed) {
      followed = true;
      agent.followUp('还有第二个问题');
    }
  });

  const result = await agent.prompt('第一个问题');

  assert.equal(result.status, 'completed');
  assert.equal(llm.callCount, 2);
  const roles = llm.requests[1].messages.map((m) => m.role);
  assert.deepEqual(roles, ['system', 'user', 'assistant', 'user']);
  assert.equal(agent.getMessages().findLast((m) => m.role === 'assistant')?.role === 'assistant' && agent.getLastAssistantText(), '第二个问题的答案');
});

test('clearQueue：清空尚未消费的 steering 与 follow-up', async () => {
  const llm = new MockLLM([{ text: 'ok' }]);
  const agent = new Agent({ streamFn: llm.streamFn });
  agent.steer('插话一');
  agent.followUp('追问一');
  const cleared = agent.clearQueue();
  assert.deepEqual(cleared, { steering: ['插话一'], followUp: ['追问一'] });
  await agent.prompt('正式问题');
  assert.equal(llm.callCount, 1);
  assert.deepEqual(llm.requests[0].messages.map((m) => m.role), ['system', 'user']);
});

test('finishTurn 返回 end：立即结束，不再进入下一轮', async () => {
  const llm = new MockLLM([{ text: '完成' }, { text: '不应被请求' }]);
  const agent = new Agent({
    streamFn: llm.streamFn,
    finishTurn: (turn) => (getAssistantText(turn.message).includes('完成') ? { action: 'end' } : undefined),
  });
  const result = await agent.prompt('干活');
  assert.equal(result.status, 'completed');
  assert.equal(llm.callCount, 1);
});

test('动态工具：prepareNextTurn 扩充工具集后，消息流追加工具变更声明', async () => {
  const prime: AgentTool = {
    name: 'prime',
    description: '占位工具',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return createTextResult('primed');
    },
  };
  const late: AgentTool = {
    name: 'late',
    description: '后加的工具',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return createTextResult('late-ok');
    },
  };
  const llm = new MockLLM([
    { toolCalls: [{ name: 'prime', arguments: {} }] },
    { toolCalls: [{ name: 'late', arguments: {} }] },
    { text: '完成' },
  ]);
  let patched = false;
  const agent = new Agent({
    streamFn: llm.streamFn,
    tools: [prime],
    prepareNextTurn: () => {
      if (patched) return undefined;
      patched = true;
      return { tools: [prime, late] };
    },
  });

  const result = await agent.prompt('先 prime 再 late');

  assert.equal(result.status, 'completed');
  assert.equal(llm.callCount, 3);
  const declared = agent.getMessages().find((m) => m.role === 'system' && m.toolsAdded !== undefined);
  assert.ok(declared && declared.role === 'system');
  assert.deepEqual(declared.toolsAdded, ['late']);
  assert.deepEqual(declared.tools, ['prime', 'late']);
  // 第二个请求起，模型就能看到 late 工具的声明与新增的工具定义
  assert.deepEqual(llm.requests[1].tools.map((t) => t.name), ['prime', 'late']);
  const trs = agent.getMessages().filter((m) => m.role === 'toolResult');
  assert.deepEqual(
    trs.map((m) => m.content[0].text),
    ['primed', 'late-ok'],
  );
});

test('transformContext + convertToLlm：模型只看到宿主裁剪后的上下文', async () => {
  // 模拟上下文卫生：发给模型前丢掉历史里的 toolResult 消息（保留结构完整的其余部分）
  const { tool } = makeEchoTool('echo');
  const llm = new MockLLM([
    { toolCalls: [{ name: 'echo', arguments: { text: 'a' } }] },
    { text: '第一轮结束' },
    { text: '第二轮结束' },
  ]);
  const agent = new Agent({
    streamFn: llm.streamFn,
    tools: [tool],
    transformContext: (messages) => messages.filter((m) => m.role !== 'toolResult'),
  });
  await agent.prompt('第一轮');
  await agent.prompt('第二轮');

  // 第二轮请求的上下文里已看不到上一轮的工具结果，但 assistant 消息仍在（证明裁剪只影响请求视图）
  const thirdReq = llm.requests[2].messages;
  assert.equal(thirdReq.some((m) => m.role === 'toolResult'), false);
  assert.ok(thirdReq.some((m) => m.role === 'assistant'));
  // 而 Agent 自己的消息流里 toolResult 仍然保留
  assert.ok(agent.getMessages().some((m) => m.role === 'toolResult'));
});

test('runAgentLoopContinue：不追加新消息，基于当前上下文续跑；末条为 assistant 时拒绝', async () => {
  const llm = new MockLLM([{ text: '续跑回答' }]);
  const context: AgentContext = {
    systemPrompt: 'sys',
    messages: [createSystemMessage('sys', { tools: [] }), createUserMessage('已经有一条用户消息')],
    tools: [],
  };
  const config = { model: createModel(), streamFn: llm.streamFn };
  const emitted: string[] = [];
  const result = await runAgentLoopContinue(context, config, (e) => {
    emitted.push(e.type);
  });
  assert.equal(result.reason, 'completed');
  assert.equal(context.messages.length, 3);
  const last = context.messages[2];
  assert.equal(last.role === 'assistant' && getAssistantText(last), '续跑回答');
  assert.equal(emitted[0], 'agent_start');

  // 末条是 assistant 时拒绝续跑
  await assert.rejects(
    () => runAgentLoopContinue(context, { model: createModel(), streamFn: new EchoLLM().streamFn }, () => {}),
    /最后一条消息不能是 assistant/,
  );
});

test('EchoLLM：回显最后一条用户消息，可用于 RPC 联调', async () => {
  const echo = new EchoLLM('收到');
  const llm = new MockLLM([]);
  void llm;
  const agent = new Agent({ streamFn: echo.streamFn });
  const result = await agent.prompt('你好');
  assert.equal(result.status, 'completed');
  assert.equal(agent.getLastAssistantText(), '收到: 你好');
  assert.equal(getToolCalls(createAssistantMessage([])).length, 0);
});