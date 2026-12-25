/**
 * demo 14：MCP 桥接 —— 连接本地 mock MCP 服务，deferred 暴露 + tool_search 按需加载。
 * 运行：npm run demo:14
 */

import * as path from 'node:path';
import {
  Agent,
  McpStdioClient,
  MockLLM,
  createMcpBridge,
  getMessageText,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const serverPath = path.resolve(import.meta.dirname, '..', 'examples', 'mcp', 'mock_mcp_server.mjs');
  const client = new McpStdioClient('mock', {
    command: process.execPath,
    args: [serverPath],
    requestTimeoutMs: 5000,
  });
  client.start();
  try {
    let agent: Agent | undefined;
    const bridge = await createMcpBridge({
      serverName: 'mock',
      client,
      exposure: 'deferred',
      activate: (tool) => agent?.addTool(tool),
    });
    log(`MCP 服务发现工具(${bridge.allToolNames.length}): ${bridge.allToolNames.join(', ')}`);
    log(`deferred 模式初始交给模型的工具: ${bridge.tools.map((t) => t.name).join(', ')}`);

    const llm = new MockLLM([
      { toolCalls: [{ name: 'tool_search', arguments: { query: 'weather' } }] },
      { toolCalls: [{ name: 'mcp__mock__weather_lookup', arguments: { city: '深圳' } }] },
      { text: '查询完成：深圳晴，26°C（mock 数据）。' },
    ]);
    agent = new Agent({ streamFn: llm.streamFn, tools: bridge.tools });
    const result = await agent.prompt('查一下深圳天气');
    log(`prompt 状态=${result.status}；模型调用次数=${llm.callCount}`);
    log(`加载后模型可见工具: ${agent.state.tools.map((t) => t.name).join(', ')}`);
    for (const message of agent.getMessages()) {
      if (message.role !== 'toolResult') continue;
      log(`  - ${message.toolName}: isError=${message.isError} "${getMessageText(message)}"`);
    }
    log(`最终回答: ${agent.getLastAssistantText()}`);
  } finally {
    client.close();
  }
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}