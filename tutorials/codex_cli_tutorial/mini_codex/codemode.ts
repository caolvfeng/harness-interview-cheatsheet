// Code Mode：把「工具调用」换成「在沙箱里写一小段代码」，模型直接编排多个工具。
// 对应真实 codex：
//   - codex-rs/code-mode/src/tool_catalog.rs（按会话协商的工具目录快照）
//   - codex-rs/tools/src/code_mode.rs（把工具声明增强成 code-mode 定义）
//   - codex-rs/core/src/tools/code_mode/*（code-mode 执行宿主与目录注入）
// 真实 codex 的 code-mode 在独立的 gRPC 沙箱进程里跑 JS；教学版用 node:vm 同进程隔离，
// 只暴露 tools 代理、search 与 no-op console，超时与异常都转成可回传模型的结果。

import { Script, createContext } from 'node:vm';
import { approxTokens, truncateLine } from './util.ts';
import type { ToolRegistry, ToolSpec, ToolHandler, ToolContext, ToolOutcome } from './tools.ts';
import { toolError, toolOk } from './tools.ts';

// 给 code-mode 目录看的工具定义：名字、描述、参数 schema（与真实 ToolDefinition 对应）。
export interface CodeModeToolDef {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
}

const DEFAULT_BUDGET_TOKENS = 2000;
const CHARS_PER_TOKEN = 4;
const DESC_LIMIT_CHARS = 120;
const DEFAULT_MAX_RESULT_CHARS = 2000;
const DEFAULT_TIMEOUT_MS = 1000;

export class CodeModeHost {
  private registry: ToolRegistry;
  private budgetTokens: number;
  private maxResultChars: number;
  private timeoutMs: number;

  constructor(options: {
    registry: ToolRegistry;
    budgetTokens?: number;
    maxResultChars?: number;
    timeoutMs?: number;
  }) {
    this.registry = options.registry;
    this.budgetTokens = options.budgetTokens ?? DEFAULT_BUDGET_TOKENS;
    this.maxResultChars = options.maxResultChars ?? DEFAULT_MAX_RESULT_CHARS;
    this.timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  }

  // 纳入 Code Mode 的工具判定（教学版）：真实 codex 里 MCP 工具默认进入 code mode；
  // 这里把 kind 为 'mcp' 或 'code_mode' 的工具都视为 code-mode 可用工具。
  private eligible(): ToolSpec[] {
    return this.registry.snapshot((spec) => spec.kind === 'mcp' || spec.kind === 'code_mode');
  }

  codeModeTools(): CodeModeToolDef[] {
    return this.eligible().map((spec) => ({
      name: spec.name,
      description: spec.description,
      inputSchema: spec.inputSchema,
    }));
  }

  // 工具目录：按注册顺序能放进 token 预算的列出来，放不下的标记 hidden 并提示用 search。
  catalog(): { text: string; listed: string[]; hidden: string[]; truncated: boolean } {
    const budgetChars = this.budgetTokens * CHARS_PER_TOKEN;
    const listed: string[] = [];
    const hidden: string[] = [];
    const lines: string[] = ['<code_mode_tools>'];
    let used = 0;

    for (const spec of this.eligible()) {
      const line = `- ${spec.name}: ${truncateLine(spec.description, DESC_LIMIT_CHARS)}`;
      const lineChars = approxTokens(line) * CHARS_PER_TOKEN;
      if (listed.length === 0 || used + lineChars <= budgetChars) {
        listed.push(spec.name);
        lines.push(line);
        used += lineChars;
      } else {
        hidden.push(spec.name);
      }
    }

    const truncated = hidden.length > 0;
    if (truncated) {
      lines.push(`... ${hidden.length} more tools hidden; use search("keyword") to discover them.`);
    }
    lines.push('</code_mode_tools>');
    return { text: lines.join('\n'), listed, hidden, truncated };
  }

  // 执行一小段 code-mode 代码。注入：tools.<name>(args) 代理、search(keyword)、no-op console。
  async execute(code: string, ctx: ToolContext): Promise<{ ok: boolean; result: string; calls: string[]; error?: string }> {
    const calls: string[] = [];
    const registry = this.registry;
    const names = this.codeModeTools().map((def) => def.name);

    // tools 代理：按名查注册表处理器，调用后只把 outcome.output 还给沙箱代码；
    // 调用轨迹记进 calls，供外层观察「模型到底编排了哪些工具」。
    const toolsProxy = new Proxy(
      {},
      {
        get(_target, prop) {
          const toolName = String(prop);
          if (!names.includes(toolName)) {
            return async () => {
              throw new Error(`unknown code-mode tool: ${toolName}`);
            };
          }
          return async (argsObj: Record<string, unknown>) => {
            const handler = registry.handler(toolName);
            if (!handler) throw new Error(`no handler for tool: ${toolName}`);
            const outcome: ToolOutcome = await handler(argsObj ?? {}, { ...ctx, callId: ctx.callId });
            calls.push(toolName);
            return outcome.output;
          };
        },
      },
    );

    const search = (keyword: string): string[] => {
      const needle = String(keyword ?? '').toLowerCase();
      return names.filter((name) => name.toLowerCase().includes(needle));
    };

    // console 禁用：沙箱代码不应往主进程 stdout 乱写，教学版给 no-op 实现。
    const sandboxConsole = { log() {}, error() {}, warn() {}, info() {}, debug() {} };

    const context = createContext({ tools: toolsProxy, search, console: sandboxConsole });
    let script: Script;
    try {
      script = new Script(`(async () => {\n${code}\n})()`, { filename: 'code-mode.js' });
    } catch (thrown) {
      return { ok: false, result: '', calls, error: thrown instanceof Error ? thrown.message : String(thrown) };
    }

    // vm.Script 的 timeout 只保护同步执行；await 悬挂要靠外层 Promise.race 兜底。
    let timer: ReturnType<typeof setTimeout> | undefined;
    const timeoutPromise = new Promise<never>((_resolve, reject) => {
      timer = setTimeout(() => reject(new Error('code mode timeout')), this.timeoutMs);
    });

    try {
      const raw = script.runInContext(context, { timeout: this.timeoutMs });
      const evaluated = await Promise.race([Promise.resolve(raw), timeoutPromise]);
      const result = evaluated === undefined ? '' : String(evaluated);
      return { ok: true, result: truncateLine(result, this.maxResultChars), calls };
    } catch (thrown) {
      const message = thrown && typeof thrown.message === 'string' ? thrown.message : String(thrown);
      const isTimeout = message === 'code mode timeout';
      return { ok: false, result: '', calls, error: isTimeout ? 'code mode timeout' : message };
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  // 把 code-mode 执行器注册成唯一名为 'execute' 的 code_mode 工具；重复调用幂等。
  install(): ToolSpec {
    const existing = this.registry.spec('execute');
    if (existing) return existing;
    const spec = buildCodeModeSpec(this);
    const handler: ToolHandler = async (args, ctx) => {
      const code = String(args.code ?? '');
      const ran = await this.execute(code, ctx);
      return ran.ok
        ? toolOk(ran.result, { itemType: 'tool_result' })
        : toolError(`code mode error: ${ran.error}`, { itemType: 'tool_result' });
    };
    this.registry.register(spec, handler);
    return spec;
  }
}

// code-mode 工具声明：description 里写明沙箱语法（await tools.<name>({...}) 与 search("keyword")）。
export function buildCodeModeSpec(host: CodeModeHost): ToolSpec {
  return {
    name: 'execute',
    kind: 'code_mode',
    description:
      '在隔离的 code-mode 沙箱里执行一小段 JavaScript 来编排工具。' +
      '可用语法：await tools.<tool_name>({ ...args }) 调用目录中的工具并取回其文本输出；' +
      'search("keyword") 返回名字匹配的工具名数组；可以用 return 返回最终文本。' +
      '目录与可用工具由 host.catalog() 协商，超时报 code mode timeout。',
    inputSchema: {
      type: 'object',
      properties: {
        code: { type: 'string', description: '要在沙箱中执行的 JavaScript 代码（可 await、可 return）' },
      },
      required: ['code'],
      additionalProperties: false,
    },
  };
}
