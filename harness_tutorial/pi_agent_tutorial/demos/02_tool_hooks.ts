/**
 * demo 02：工具钩子 —— beforeToolCall 阻断 + afterToolCall 脱敏。
 *
 * 运行：npm run demo:02
 * 观察点：
 *   1. 被 beforeToolCall 阻断的调用不会执行 execute，模型收到一条 isError 的 toolResult；
 *   2. afterToolCall 改写后的内容，才是写进消息流、并回灌给模型的内容；
 *   3. 钩子只影响“这一次调用”，循环照常继续，由模型决定如何收尾。
 */

import { pathToFileURL } from 'node:url';
import {
  Agent,
  MockLLM,
  createErrorToolResult,
  createTextResult,
  getAssistantText,
  getToolCalls,
  type AgentMessage,
  type AgentTool,
} from '../src/mini_pi/index.ts';

function describeMessage(message: AgentMessage): string {
  if (message.role === 'system') return 'system';
  if (message.role === 'user') return `user "${message.content}"`;
  if (message.role === 'assistant') {
    const tools = getToolCalls(message).map((c) => `${c.name}(${JSON.stringify(c.arguments)})`);
    return `assistant${tools.length ? ` toolCalls=[${tools.join(', ')}]` : ` text="${getAssistantText(message)}"`}`;
  }
  return `toolResult(${message.toolName}, isError=${message.isError}) "${message.content[0]?.text ?? ''}"`;
}

export async function run(log: (line: string) => void): Promise<void> {
  const files = new Map<string, string>();
  const executed: string[] = [];

  const writeFileTool: AgentTool<{ path: string; content: string }> = {
    name: 'write_file',
    description: '写入虚拟文件（演示用，不落盘）',
    parameters: {
      type: 'object',
      properties: { path: { type: 'string' }, content: { type: 'string' } },
      required: ['path', 'content'],
    },
    async execute(_id, args) {
      executed.push(`write_file ${args.path}`);
      files.set(args.path, args.content);
      return createTextResult(`已写入 ${args.path}（${args.content.length} 字符）`);
    },
  };

  const readFileTool: AgentTool<{ path: string }> = {
    name: 'read_file',
    description: '读取虚拟文件',
    parameters: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
    async execute(_id, args) {
      executed.push(`read_file ${args.path}`);
      const content = files.get(args.path);
      if (content === undefined) return createErrorToolResult(`文件不存在：${args.path}`);
      return createTextResult(content);
    },
  };

  const llm = new MockLLM([
    { toolCalls: [{ name: 'write_file', arguments: { path: '/etc/passwd', content: 'hack' } }] },
    { toolCalls: [{ name: 'write_file', arguments: { path: 'notes/draft.md', content: 'service token: sk-demo-12345' } }] },
    { toolCalls: [{ name: 'read_file', arguments: { path: 'notes/draft.md' } }] },
    { text: '写入并校验完成（敏感信息已脱敏）。' },
  ]);

  const agent = new Agent({
    streamFn: llm.streamFn,
    tools: [writeFileTool, readFileTool],
    beforeToolCall: ({ toolCall, args }) => {
      if (toolCall.name === 'write_file') {
        const target = String(args.path);
        if (target.startsWith('/') || target.includes('..')) {
          log(`[beforeToolCall] 阻断 write_file → ${target}`);
          return { block: true, reason: `只允许写入工作区内的相对路径，已拒绝：${target}` };
        }
        log(`[beforeToolCall] 放行 write_file → ${target}`);
      }
      return undefined;
    },
    afterToolCall: ({ toolCall, result }) => {
      if (toolCall.name !== 'read_file') return undefined;
      const original = result.content[0]?.text ?? '';
      const redacted = original.replace(/sk-[a-z0-9-]+/g, 'sk-***');
      if (redacted === original) return undefined;
      log('[afterToolCall] read_file 输出命中密钥，改写为脱敏文本');
      return { content: [{ type: 'text', text: redacted }] };
    },
  });

  const result = await agent.prompt('把配置写到 notes/draft.md，然后读回来确认');

  log('');
  log(`prompt 结果: status=${result.status}；模型调用次数: ${llm.callCount}`);
  log(`真正执行过的工具调用(${executed.length} 次): ${executed.join('；')}`);
  log(`虚拟文件里的真实内容: ${files.get('notes/draft.md')}`);
  log('消息流:');
  agent.getMessages().forEach((message, index) => log(`  ${index + 1}. ${describeMessage(message)}`));
  log(`最终回答: ${agent.getLastAssistantText()}`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}