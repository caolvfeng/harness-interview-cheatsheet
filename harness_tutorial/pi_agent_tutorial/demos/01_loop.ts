/**
 * demo 01：最小 Agent Loop —— 模型 → 工具调用 → 工具结果回灌 → 最终回答。
 *
 * 运行：npm run demo:01
 * 观察点：
 *   1. 事件流的固定顺序：agent_start → turn_start → message_* → tool_execution_* → turn_end → agent_end → agent_settled
 *   2. 第二次请求里，模型能同时看到 assistant(toolCall) 与 toolResult
 */

import { pathToFileURL } from 'node:url';
import {
  Agent,
  MockLLM,
  createTextResult,
  getAssistantText,
  getMessageText,
  getToolCalls,
  type AgentEvent,
  type AgentMessage,
  type AgentTool,
} from '../src/mini_pi/index.ts';

function describeMessage(message: AgentMessage): string {
  switch (message.role) {
    case 'system':
      return 'system';
    case 'user':
      return `user "${message.content}"`;
    case 'assistant': {
      const tools = getToolCalls(message).map((c) => `${c.name}(${JSON.stringify(c.arguments)})`);
      const text = getAssistantText(message);
      return `assistant[${message.stopReason}]${text ? ` text="${text}"` : ''}${tools.length ? ` toolCalls=[${tools.join(', ')}]` : ''}`;
    }
    case 'toolResult':
      return `toolResult(${message.toolName}, isError=${message.isError}) "${getMessageText(message)}"`;
  }
}

function describeEvent(event: AgentEvent): string {
  switch (event.type) {
    case 'message_start':
    case 'message_end':
      return `[event] ${event.type.padEnd(14)} ${describeMessage(event.message)}`;
    case 'message_update':
      return `[event] message_update ${event.kind.padEnd(8)} "${event.text}"`;
    case 'tool_execution_start':
      return `[event] tool_execution_start ${event.toolName} ${JSON.stringify(event.args)}`;
    case 'tool_execution_end':
      return `[event] tool_execution_end   ${event.toolName} isError=${event.isError} result="${getMessageText({ role: 'toolResult', toolCallId: '', toolName: event.toolName, content: event.result.content, isError: event.isError, timestamp: 0 })}"`;
    case 'turn_end':
      return `[event] turn_end        stopReason=${event.message.stopReason} toolResults=${event.toolResults.length}`;
    default:
      return `[event] ${event.type}`;
  }
}

export async function run(log: (line: string) => void): Promise<void> {
  const llm = new MockLLM([
    {
      thought: '先算 2+3',
      text: '我先调用工具计算。',
      toolCalls: [{ name: 'add', arguments: { a: 2, b: 3 } }],
    },
    { text: '计算结果是 5。' },
  ]);

  const addTool: AgentTool<{ a: number; b: number }> = {
    name: 'add',
    description: '两数相加',
    parameters: {
      type: 'object',
      properties: { a: { type: 'number' }, b: { type: 'number' } },
      required: ['a', 'b'],
    },
    async execute(_toolCallId, args) {
      return createTextResult(String(args.a + args.b), { sum: args.a + args.b });
    },
  };

  const agent = new Agent({
    streamFn: llm.streamFn,
    systemPrompt: '你是一个数学助手。',
    tools: [addTool],
  });
  agent.subscribe((event) => log(describeEvent(event)));

  log('== prompt("2+3 等于几？") ==');
  const result = await agent.prompt('2+3 等于几？');

  log('');
  log(`prompt 结果: status=${result.status}`);
  log(`模型调用次数: ${llm.callCount}`);
  log(`消息流(${agent.getMessages().length} 条):`);
  agent.getMessages().forEach((message, index) => log(`  ${index + 1}. ${describeMessage(message)}`));
  log(`最终回答: ${agent.getLastAssistantText()}`);
  log('');
  log('每次模型请求看到的角色序列:');
  llm.requests.forEach((request, index) => {
    log(`  第 ${index + 1} 次请求: ${request.messages.map((m) => m.role).join(' → ')}；声明工具=[${request.tools.map((t) => t.name).join(', ')}]`);
  });
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}