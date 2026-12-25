import assert from 'node:assert/strict';
import * as path from 'node:path';
import { test } from 'node:test';
import {
  Agent,
  McpStdioClient,
  MockLLM,
  createMcpBridge,
  createTextResult,
  isMcpToolName,
  mcpToolName,
  wrapMcpTool,
} from '../src/mini_pi/index.ts';

const serverPath = path.resolve(import.meta.dirname, '..', 'examples', 'mcp', 'mock_mcp_server.mjs');

function makeClient(timeoutMs = 5000): McpStdioClient {
  const client = new McpStdioClient('mock', {
    command: process.execPath,
    args: [serverPath],
    requestTimeoutMs: timeoutMs,
  });
  client.start();
  return client;
}

test('mcpToolName 与 isMcpToolName：统一命名 mcp__<server>__<tool>', () => {
  assert.equal(mcpToolName('mock', 'weather_lookup'), 'mcp__mock__weather_lookup');
  assert.equal(isMcpToolName('mcp__mock__weather_lookup'), true);
  assert.equal(isMcpToolName('read'), false);
});

test('McpStdioClient：initialize、listTools 与 callTool 闭环', async () => {
  const client = makeClient();
  try {
    const bridge = await createMcpBridge({ serverName: 'mock', client, exposure: 'direct' });
    assert.deepEqual(bridge.allToolNames, ['mcp__mock__weather_lookup', 'mcp__mock__reverse_text']);
    assert.equal(bridge.tools.length, 2);
    const weather = bridge.tools.find((t) => t.name === 'mcp__mock__weather_lookup');
    assert.ok(weather);
    const result = await weather.execute('c1', { city: '深圳' });
    assert.equal(result.isError, undefined);
    assert.equal(result.content[0].type === 'text' && result.content[0].text, '深圳：晴，26°C（mock 数据）');
  } finally {
    client.close();
  }
});

test('wrapMcpTool：远程工具报错时转成 isError 结果而不是抛异常', async () => {
  const client = makeClient();
  try {
    await client.initialize();
    const tool = wrapMcpTool(client, 'mock', { name: 'reverse_text', description: '反转', inputSchema: { type: 'object', properties: { text: { type: 'string' } } } });
    const ok = await tool.execute('c1', { text: 'abc' });
    assert.equal(ok.content[0].type === 'text' && ok.content[0].text, 'cba');
    const missing = wrapMcpTool(client, 'mock', { name: 'no_such_tool', description: '不存在', inputSchema: { type: 'object', properties: {} } });
    const failed = await missing.execute('c2', {});
    assert.equal(failed.isError, true);
  } finally {
    client.close();
  }
});

test('deferred 暴露：初始只有 tool_search，搜索激活后模型才能调用 MCP 工具', async () => {
  const client = makeClient();
  try {
    let agent: Agent | undefined;
    const bridge = await createMcpBridge({
      serverName: 'mock',
      client,
      exposure: 'deferred',
      activate: (tool) => agent?.addTool(tool),
    });
    assert.deepEqual(bridge.tools.map((t) => t.name), ['tool_search']);
    const llm = new MockLLM([
      { toolCalls: [{ name: 'tool_search', arguments: { query: 'weather' } }] },
      { toolCalls: [{ name: 'mcp__mock__weather_lookup', arguments: { city: 'Guangzhou' } }] },
      { text: '查询完成' },
    ]);
    agent = new Agent({ streamFn: llm.streamFn, tools: bridge.tools });
    const result = await agent.prompt('查天气');
    assert.equal(result.status, 'completed');
    assert.ok(agent.state.tools.some((t) => t.name === 'mcp__mock__weather_lookup'));
    const toolResults = agent.getMessages().filter((m) => m.role === 'toolResult');
    assert.equal(toolResults.length, 2);
    assert.ok(toolResults[0].role === 'toolResult' && toolResults[0].content[0].type === 'text' && toolResults[0].content[0].text.includes('已加载工具：mcp__mock__weather_lookup'));
    assert.ok(toolResults[1].role === 'toolResult' && toolResults[1].content[0].type === 'text' && toolResults[1].content[0].text.includes('Guangzhou'));
  } finally {
    client.close();
  }
});

test('hidden 暴露不产出任何工具，tool_search 无匹配时返回可用清单', async () => {
  const client = makeClient();
  try {
    const hidden = await createMcpBridge({ serverName: 'mock', client, exposure: 'hidden' });
    assert.deepEqual(hidden.tools, []);
    assert.equal(hidden.allToolNames.length, 2);
    const deferred = await createMcpBridge({ serverName: 'mock', client, exposure: 'deferred' });
    const search = deferred.tools[0];
    const result = await search.execute('s1', { query: 'nothing' });
    assert.ok(result.content[0].type === 'text' && result.content[0].text.includes('没有匹配'));
    void createTextResult;
  } finally {
    client.close();
  }
});