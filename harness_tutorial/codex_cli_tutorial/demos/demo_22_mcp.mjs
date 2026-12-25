// 第 22 章：MCP——stdio JSON-RPC 握手、工具发现与注册、经 Loop 调用 MCP 工具、读取资源
import { fileURLToPath } from 'node:url';
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ThreadManager,
  ScriptedModel,
} from '../mini_codex/index.ts';
import { McpClient, registerMcpTools, mcpToolName } from '../mini_codex/mcp.ts';

const serverPath = fileURLToPath(new URL('../scripts/fake_mcp_server.mjs', import.meta.url));

export const name = '22_mcp';

export async function run() {
  resetIdCounter();

  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();

  const client = new McpClient({ serverName: 'docs', args: [serverPath], timeoutMs: 3000 });
  let runSummary = null;

  try {
    await client.connect();
    const resources = await client.listResources();
    const specs = registerMcpTools(tools, client);

    const model = new ScriptedModel({
      id: 'mcp-script',
      models: ['codex-mini'],
      script: [
        { toolCalls: [{ name: mcpToolName('docs', 'docs_search'), arguments: { query: 'codex config layers' } }] },
        { text: 'done' },
      ],
    });
    models.register(model);

    const manager = new ThreadManager({ store, events, models, tools });
    const thread = manager.startThread();
    await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: '查一下配置分层文档' }] });

    const resource = await client.readResource('notes://guide');
    const guideText = resource.contents.map((item) => item.text).join('\n');

    const mcpItems = store.items(thread.id).filter((item) => item.type === 'mcp_tool_call');
    runSummary = {
      toolNames: specs.map((spec) => spec.name),
      mcpEvents: events.byType('mcp_tool_call_begin').map((event) => event.data),
      endEvents: events.byType('mcp_tool_call_end').map((event) => event.data),
      mcpItems: mcpItems.map((item) => ({ toolName: item.toolName, output: item.output, success: item.success })),
    };

    return {
      lesson: 'MCP 客户端经 stdio 完成 initialize 握手后发现工具并注册进内核工具表；Loop 调用时广播 begin/end 事件，结果回填成 mcp_tool_call item；资源经 resources/read 读取，结束后 close 释放子进程。',
      serverInfo: client.serverInfo,
      instructions: client.instructions,
      tools: client.tools.map((tool) => ({ name: tool.name, description: tool.description })),
      resources,
      run: runSummary,
      guidePreview: guideText.slice(0, 60),
      requests: client.requests,
    };
  } finally {
    await client.close();
  }
}
