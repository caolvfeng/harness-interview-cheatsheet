import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Tool, buildCatalog, runCodeMode, McpClient, createMiniOpenCode, resetIdCounter } from '../mini_opencode/index.ts';

const here = dirname(fileURLToPath(import.meta.url));

describe('Code Mode：目录预算与 vm 执行器', () => {
  const makeTools = (count, description) => Array.from({ length: count }, (_, i) => Tool.make({
    name: `docs_search_${String(i + 1).padStart(2, '0')}`,
    namespace: 'docs',
    codemode: true,
    description,
    input: { type: 'object' },
    execute: () => 'ok',
  }));

  it('buildCatalog：描述会截断到 120 字符，超出 token 预算时标记 truncated 并提示 search()', () => {
    const small = buildCatalog(makeTools(2, 'short'), 2000);
    assert.equal(small.truncated, false);
    assert.equal(small.listed, 2);
    assert.ok(small.text.includes('- docs: search_01, search_02'));

    const long = buildCatalog(makeTools(60, 'Search internal docs and return passages with citations, titles and anchors '.repeat(2)), 2000);
    assert.equal(long.truncated, true);
    assert.ok(long.omitted > 0);
    assert.ok(long.listed + long.omitted === 60);
    assert.ok(long.text.includes('search('));
    assert.ok(long.text.includes('…(+')); // 描述被截到 120 字符，带省略标注
  });

  it('runCodeMode：调用代理、search() 查找、返回值透传', async () => {
    const tools = makeTools(5, 'lookup');
    const calls = [];
    const result = await runCodeMode('const a = await tools.docs.search_03({ q: "x" });\nreturn a + "/" + search("search_05")[0];', {
      tools,
      call: async (name, input) => { calls.push({ name, input }); return 'RESULT'; },
    });
    assert.equal(result.ok, true);
    assert.equal(calls[0].name, 'docs_search_03');
    assert.equal(result.calls.length, 1);
    assert.ok(result.result.startsWith('RESULT/docs.search_05'));
  });

  it('runCodeMode：超长返回值截断到 2000 字符并标注，异常变成 ok=false 的 error', async () => {
    const big = await runCodeMode('return "x".repeat(5000);', { tools: [], call: async () => '' });
    assert.equal(big.ok, true);
    assert.equal(big.result.length > 2000, true);
    assert.ok(big.result.endsWith('(+3000 chars)'));

    const failed = await runCodeMode('throw new Error("boom");', { tools: [], call: async () => '' });
    assert.equal(failed.ok, false);
    assert.ok(failed.error.includes('boom'));
  });

  it('runCodeMode：await 永不 resolve 时由外层超时中止，而不是永久挂起', async () => {
    const result = await runCodeMode('await new Promise(() => {}); return "never";', {
      tools: [],
      call: async () => '',
      limits: { timeoutMs: 30 },
    });
    assert.equal(result.ok, false);
    assert.ok(result.error.includes('超时'));
  });
});

describe('McpClient：真实 stdio JSON-RPC 握手', () => {
  it('connect → 发现 tools/resources/instructions → callTool → readResource → close', async () => {
    const client = await McpClient.connect({ name: 'demo', command: process.execPath, args: [join(here, '..', 'scripts', 'fake_mcp_server.mjs')] });
    assert.equal(client.serverInfo.name, 'demo-mcp');
    assert.ok(client.instructions.includes('MCP server instructions'));
    assert.deepEqual(client.tools.map((tool) => tool.name).sort(), ['docs_search', 'notes_read']);

    const called = await client.callTool('docs_search', { query: 'hooks' });
    assert.ok(called.text.includes('onboarding.md'));
    assert.deepEqual((await client.listResources()).map((resource) => resource.uri).sort(), ['notes://guide', 'notes://release']);
    assert.ok((await client.readResource('notes://guide')).includes('notes://guide'));
    await client.close();
  });

  it('registerMcp：工具以 mcp_<server>_<tool> 注册为 Code Mode，instructions 进上下文', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode();
    const client = await McpClient.connect({ name: 'demo', command: process.execPath, args: [join(here, '..', 'scripts', 'fake_mcp_server.mjs')] });
    const names = rt.registerMcp('demo', client);
    assert.deepEqual(names.sort(), ['mcp_demo_docs_search', 'mcp_demo_notes_read']);
    const snapshot = rt.registry.snapshot({ rules: [], model: 'x' });
    assert.equal(snapshot.find((tool) => tool.name === 'mcp_demo_docs_search').codemode, true);
    assert.ok(rt.context.renderBaseline().includes('MCP server instructions'));
    await client.close();
  });
});