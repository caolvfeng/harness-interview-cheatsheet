/**
 * 工具可见性筛选（对照 pi coding-agent 的 --tools / --exclude-tools 与 mcp-servers.ts 的通配匹配）。
 *
 * 工具声明会占用每次请求的 token，也影响模型的选择稳定性，因此 PI 支持在加载阶段按名字筛选：
 *   include：只保留匹配的工具；为空或缺省表示全部候选；
 *   exclude：从结果中移除匹配的工具，优先级高于 include。
 * 模式中的 * 匹配任意字符，其他字符按字面匹配。
 */

import type { AgentTool } from './tools.ts';

export interface ToolFilter {
  include?: readonly string[];
  exclude?: readonly string[];
}

function patternToRegExp(pattern: string): RegExp {
  const source = pattern
    .split('*')
    .map((part) => part.replace(/[.+?^${}()|[\]\\]/g, '\\$&'))
    .join('.*');
  return new RegExp(`^${source}$`);
}

export function matchesToolPattern(pattern: string, name: string): boolean {
  return patternToRegExp(pattern).test(name);
}

export function matchesAnyPattern(patterns: readonly string[] | undefined, name: string): boolean {
  return (patterns ?? []).some((pattern) => matchesToolPattern(pattern, name));
}

/** 按 include/exclude 规则筛选工具，保持原顺序。 */
export function selectTools<T extends Pick<AgentTool, 'name'>>(tools: readonly T[], filter: ToolFilter = {}): T[] {
  const include = filter.include;
  return tools.filter((tool) => {
    const included = !include || include.length === 0 || matchesAnyPattern(include, tool.name);
    if (!included) return false;
    return !matchesAnyPattern(filter.exclude, tool.name);
  });
}

/** 返回被筛掉的名字，便于日志说明“哪些工具对模型不可见”。 */
export function hiddenToolNames<T extends Pick<AgentTool, 'name'>>(tools: readonly T[], filter: ToolFilter = {}): string[] {
  const visible = new Set(selectTools(tools, filter).map((t) => t.name));
  return tools.filter((t) => !visible.has(t.name)).map((t) => t.name);
}