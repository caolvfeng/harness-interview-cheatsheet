import { createMiniDsh } from '../mini_dsh/runtime.ts';

export const name = '16_Skill_MCP_ACP_SDK';

export async function run() {
  const ctx = await createMiniDsh();
  const removeSkill = ctx.skills.register({
    name: 'release-check',
    description: '发布前检查',
    instructions: '检查测试、快照、变更说明和回滚方案。',
  });
  const mcpTool = {
    name: 'mcp_echo',
    description: 'MCP 示例工具',
    inputSchema: { type: 'object' },
    async execute() {
      return { content: 'mcp ok' };
    },
  };
  const removeMcp = ctx.mcp.connect({
    name: 'demo-mcp',
    tools: [mcpTool],
    resources: [{ uri: 'memo://release', content: 'release notes' }],
  });
  const result = {
    skills: ctx.skills.list(),
    mcpServers: ctx.mcp.listServers(),
    mcpTools: ctx.mcp.listTools(),
    resource: ctx.mcp.readResource('memo://release'),
    acpDescriptor: { protocol: 'acp', transport: 'stdio', capabilities: ['agent'] },
    sdkDescriptor: { protocol: 'json-rpc', transport: 'local', capabilities: ['sessions', 'tools'] },
  };
  removeSkill();
  removeMcp();
  return result;
}
