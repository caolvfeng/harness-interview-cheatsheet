// 第 14 章：MCP——真的 spawn 一个 stdio MCP server，握手、发现工具、调工具、读资源。
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMiniOpenCode, ScriptedProvider, McpClient, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '14_mcp_stdio';

export async function run() {
  resetIdCounter();
  const here = dirname(fileURLToPath(import.meta.url));
  const serverScript = join(here, '..', 'scripts', 'fake_mcp_server.mjs');

  const rt = await createMiniOpenCode();
  const client = await McpClient.connect({ name: 'demo', command: process.execPath, args: [serverScript] });
  const registered = rt.registerMcp('demo', client);

  const resources = await client.listResources();
  const resourceText = await client.readResource('notes://guide');
  const directCall = await client.callTool('docs_search', { query: 'mcp' });

  const session = rt.store.create({ title: 'mcp', model: 'scripted/x' });
  const rules = rt.runner.effectiveRules(session);
  const snapshot = rt.registry.snapshot({ rules, model: session.model });

  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'execute', input: { code: 'const text = await tools.mcp_demo.docs_search({ query: "hooks" });\nreturn text;' } }] },
      { text: 'mcp finished' },
    ],
  }));
  await rt.runner.send(session.id, 'search docs via mcp');

  const request0 = rt.runner.deps.getProvider('scripted/x').requests[0];
  const toolOutput = rt.store.get(session.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => p.output)[0];

  await client.close();

  return {
    serverInfo: client.serverInfo.name,
    instructionsInSystem: request0.system.includes('MCP server instructions'),
    registeredTools: registered,
    mcpToolsAreCodemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name),
    nativeToolsExcludeMcp: snapshot.filter((tool) => !tool.codemode).every((tool) => !tool.name.startsWith('mcp_')),
    resources: resources.map((resource) => resource.uri),
    resourceTextStartsWith: resourceText.split('\n')[0],
    directCall: directCall.text.split('\n')[0],
    toolOutput,
    lesson: 'MCP 工具默认进 Code Mode；server instructions 注入 system；工具注册变化后注册表需要刷新（真实实现 100ms 防抖）',
  };
}