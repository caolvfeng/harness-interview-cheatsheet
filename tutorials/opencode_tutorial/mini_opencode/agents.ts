// Agent 即数据：内置 agent、Markdown 定义、权限合并与子代理收窄。
// 对应真实仓库 packages/schema/src/agent.ts、plugin/agent.ts、plugin/plan.ts、tool/plugin/subagent.ts。
import { builtinAgentRules, deriveChildRules } from './permission.ts';
import type { PermissionRule } from './permission.ts';

export interface AgentDef {
  id: string;
  name: string;
  description?: string;
  system?: string;
  model?: string;
  mode: 'primary' | 'subagent' | 'all';
  hidden?: boolean;
  steps?: number;
  permissions?: PermissionRule[];
}

export function builtinAgents(): AgentDef[] {
  return [
    { id: 'build', name: 'build', description: 'Default agent with full access', mode: 'primary' },
    { id: 'plan', name: 'plan', description: 'Read-only planning agent', mode: 'primary' },
    { id: 'general', name: 'general', description: 'General purpose subagent', mode: 'subagent' },
    { id: 'explore', name: 'explore', description: 'Read-only exploration subagent', mode: 'subagent' },
    { id: 'compaction', name: 'compaction', mode: 'subagent', hidden: true },
    { id: 'title', name: 'title', mode: 'subagent', hidden: true },
    { id: 'summary', name: 'summary', mode: 'subagent', hidden: true },
  ];
}

// 教学版 frontmatter 只支持 key: value；permissions 用 JSON 数组写在一行，避免手写 YAML 解析器。
export function parseAgentMarkdown(text: string, id: string): AgentDef {
  const match = text.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
  const front = match ? match[1] : '';
  const body = (match ? match[2] : text).trim();
  const fields: Record<string, string> = {};
  for (const line of front.split('\n')) {
    const index = line.indexOf(':');
    if (index > 0) fields[line.slice(0, index).trim()] = line.slice(index + 1).trim();
  }
  const agent: AgentDef = {
    id,
    name: id,
    description: fields.description,
    model: fields.model,
    mode: (fields.mode as AgentDef['mode']) ?? 'all',
    system: body || undefined,
  };
  if (fields.permissions) agent.permissions = JSON.parse(fields.permissions);
  return agent;
}

export function agentRules(agent: AgentDef | undefined, globalDefaults: PermissionRule[]): PermissionRule[] {
  const builtin = builtinAgentRules();
  return [...globalDefaults, ...(builtin[agent?.id ?? 'build'] ?? []), ...(agent?.permissions ?? [])];
}

export function isSubagentAllowed(rules: PermissionRule[], action: string): boolean {
  // 简化：由调用方传有效规则，再用 evaluate 判定；这里只保留导出，方便阅读入口。
  return rules.some((rule) => rule.action === action);
}

export function resolveAgent(agents: Map<string, AgentDef>, id: string): AgentDef {
  const agent = agents.get(id);
  if (!agent) throw Object.assign(new Error(`未知 agent：${id}`), { code: 'agent_not_found' });
  return agent;
}

export { deriveChildRules };

// 深度：数一个会话的祖先数量。默认上限 1，意味着子代理不能再开子代理。
export function sessionDepth(parentOf: (sessionID: string) => string | undefined, sessionID: string): number {
  let depth = 0;
  let current = parentOf(sessionID);
  while (current) {
    depth += 1;
    current = parentOf(current);
  }
  return depth;
}