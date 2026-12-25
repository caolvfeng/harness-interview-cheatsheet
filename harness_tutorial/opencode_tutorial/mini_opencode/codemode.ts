// Code Mode：插件与 MCP 工具默认不进原生工具列表，而是被模型写进唯一的 execute 工具里调用。
// 真实实现基于 acorn 的解释器（packages/codemode）；教学版用 node:vm 演示同一套“目录预算 + 搜索 + 限制”。
import vm from 'node:vm';
import type { ToolDef } from './tools.ts';
import { truncate } from './util.ts';

export interface CatalogResult {
  text: string;
  truncated: boolean;
  listed: number;
  omitted: number;
}

function namespaceOf(tool: ToolDef): string {
  if (tool.namespace) return tool.namespace;
  if (tool.name.includes('__')) return tool.name.split('__')[1] ?? 'mcp';
  return 'tools';
}

function methodNameOf(tool: ToolDef): string {
  if (tool.namespace && tool.name.startsWith(`${tool.namespace}_`)) return tool.name.slice(tool.namespace.length + 1);
  if (tool.name.includes('__')) return tool.name.split('__').slice(2).join('_');
  return tool.name;
}

// 目录预算：2000 tokens（4 字符/token），描述截到 120 字符；每个命名空间先列一行名字，再轮流补描述。
export function buildCatalog(tools: ToolDef[], budgetTokens = 2000): CatalogResult {
  const budget = budgetTokens * 4;
  const groups = new Map<string, ToolDef[]>();
  for (const tool of tools) {
    const ns = namespaceOf(tool);
    if (!groups.has(ns)) groups.set(ns, []);
    groups.get(ns)!.push(tool);
  }
  const lines: string[] = ['Available tool namespaces (call them through tools.<ns>.<method>):'];
  for (const [ns, items] of groups) {
    lines.push(`- ${ns}: ${items.map(methodNameOf).join(', ')}`);
  }
  let used = lines.join('\n').length;
  let listed = 0;
  let omitted = 0;
  const queues = [...groups.entries()].map(([ns, items]) => ({ ns, items: [...items] }));
  let progressed = true;
  while (progressed) {
    progressed = false;
    for (const queue of queues) {
      const tool = queue.items.shift();
      if (!tool) continue;
      const line = `  - ${queue.ns}.${methodNameOf(tool)}: ${truncate(tool.description, 120)}`;
      if (used + line.length + 1 > budget) {
        omitted += 1 + queue.items.length;
        queue.items.length = 0;
        continue;
      }
      lines.push(line);
      used += line.length + 1;
      listed += 1;
      progressed = true;
    }
  }
  const truncated = omitted > 0;
  if (truncated) lines.push(`... ${omitted} more tool(s) hidden by the catalog budget. Use global search("keyword") to find them.`);
  return { text: lines.join('\n'), truncated, listed, omitted };
}

export interface CodeModeCall {
  name: string;
  input: any;
}

export interface CodeModeResult {
  ok: boolean;
  result?: string;
  error?: string;
  calls: CodeModeCall[];
}

// 执行模型写的 JS：只暴露 tools 代理与 search，返回值统一字符串化并截断。
export async function runCodeMode(
  code: string,
  options: { tools: ToolDef[]; call: (name: string, input: any) => Promise<string>; limits?: { timeoutMs?: number; maxResultChars?: number } },
): Promise<CodeModeResult> {
  const timeoutMs = options.limits?.timeoutMs ?? 500;
  const maxResultChars = options.limits?.maxResultChars ?? 2000;
  const calls: CodeModeCall[] = [];
  const toolsProxy: Record<string, any> = {};
  for (const tool of options.tools) {
    const ns = namespaceOf(tool);
    toolsProxy[ns] ??= {};
    toolsProxy[ns][methodNameOf(tool)] = async (input: any) => {
      calls.push({ name: tool.name, input });
      return options.call(tool.name, input);
    };
  }
  const search = (keyword: string): string[] =>
    options.tools
      .filter((tool) => `${tool.name} ${tool.description}`.toLowerCase().includes(String(keyword).toLowerCase()))
      .map((tool) => `${namespaceOf(tool)}.${methodNameOf(tool)} (${tool.name})`);

  const sandbox: any = { tools: toolsProxy, search, console: { log: () => {} }, JSON, Math, Promise };
  const context = vm.createContext(sandbox);
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    const script = new vm.Script(`(async () => {\n${code}\n})()`, { filename: 'codemode.js' });
    // vm 的 timeout 只约束同步执行；await 永不 resolve 的 Promise 需要外层竞速超时。
    const value = await Promise.race([
      script.runInContext(context, { timeout: timeoutMs }),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error(`Code Mode 执行超时（${timeoutMs}ms，await 挂起）`)), timeoutMs);
      }),
    ]);
    if (timer) clearTimeout(timer);
    const text = typeof value === 'string' ? value : JSON.stringify(value);
    return { ok: true, result: truncate(text ?? 'undefined', maxResultChars), calls };
  } catch (error: any) {
    if (timer) clearTimeout(timer);
    return { ok: false, error: String(error?.message ?? error), calls };
  }
}