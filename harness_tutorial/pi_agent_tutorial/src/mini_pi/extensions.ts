/**
 * 扩展系统（对照 pi-coding-agent 的 core/extensions）。
 *
 * 扩展是一个导出 `default function (pi: ExtensionAPI)` 的模块，可以获得四种能力：
 *   1. on(event, handler)      订阅生命周期事件（可拦截、可修改）；
 *   2. registerTool(tool)      注册模型可调用的新工具；
 *   3. registerCommand(name)   注册斜杠命令（/name args）；
 *   4. appendEntry(type, data) 持久化自定义状态。
 *
 * 本文件只实现“机制骨架”，事件名与官方保持一致的最常用子集。
 */

import * as path from 'node:path';
import { pathToFileURL } from 'node:url';
import type { TextContent, ToolCallContent } from './messages.ts';
import type { AgentTool, AgentToolResult } from './tools.ts';

export interface ExtensionContext {
  cwd: string;
  /** 宿主 UI 通道：TUI 里画对话框，RPC 里变成 extension_ui_request 事件，这里只做通知记录。 */
  ui: { notify(message: string, kind?: 'info' | 'warning' | 'error'): void };
}

export type ExtensionHandler = (event: any, ctx: ExtensionContext) => unknown;

export interface RegisteredCommand {
  name: string;
  description: string;
  handler: (args: string, ctx: ExtensionContext) => string | void | Promise<string | void>;
}

export interface ExtensionAPI {
  on(event: string, handler: ExtensionHandler): () => void;
  registerTool(tool: AgentTool): void;
  registerCommand(name: string, options: Omit<RegisteredCommand, 'name'>): void;
  appendEntry(customType: string, data?: unknown): void;
}

/** tool_call 事件的返回值：block 为 true 时，这次调用不会执行。 */
export interface ToolCallEventResult {
  block?: boolean;
  reason?: string;
}

/** tool_result 事件的返回值：改写最终的工具结果。 */
export interface ToolResultEventResult {
  content?: TextContent[];
  isError?: boolean;
}

export interface ExtensionEntry {
  customType: string;
  data?: unknown;
  at: number;
}

/** 管理所有已加载扩展的处理器、工具、命令与自定义条目。 */
export class ExtensionRunner {
  readonly handlers = new Map<string, ExtensionHandler[]>();
  readonly tools: AgentTool[] = [];
  readonly commands = new Map<string, RegisteredCommand>();
  readonly entries: ExtensionEntry[] = [];
  readonly notices: Array<{ message: string; kind: string }> = [];
  readonly context: ExtensionContext;
  /** 扩展加载过程中的错误（不抛给主流程）。 */
  readonly diagnostics: Array<{ path: string; error: string }> = [];

  constructor(options?: { cwd?: string }) {
    const cwd = options?.cwd ?? process.cwd();
    this.context = {
      cwd,
      ui: {
        notify: (message, kind = 'info') => {
          this.notices.push({ message, kind });
        },
      },
    };
  }

  /** 为单个扩展创建一个 API 句柄；事件处理器上会记录扩展名，便于诊断。 */
  createApi(extensionName = 'anonymous'): ExtensionAPI {
    return {
      on: (event, handler) => this.on(event, handler, extensionName),
      registerTool: (tool) => {
        if (this.tools.some((t) => t.name === tool.name)) {
          throw new Error(`扩展 ${extensionName} 注册了重名工具：${tool.name}`);
        }
        this.tools.push(tool);
      },
      registerCommand: (name, options) => {
        this.commands.set(name, { name, description: options.description, handler: options.handler });
      },
      appendEntry: (customType, data) => {
        this.entries.push({ customType, data, at: Date.now() });
      },
    };
  }

  on(event: string, handler: ExtensionHandler, extensionName = 'anonymous'): () => void {
    const wrapped: ExtensionHandler = async (payload, ctx) => {
      try {
        return await handler(payload, ctx);
      } catch (error) {
        this.diagnostics.push({ path: extensionName, error: `事件 ${event} 处理器抛错：${String(error)}` });
        return undefined;
      }
    };
    const list = this.handlers.get(event) ?? [];
    list.push(wrapped);
    this.handlers.set(event, list);
    return () => {
      const current = this.handlers.get(event);
      if (!current) return;
      const index = current.indexOf(wrapped);
      if (index >= 0) current.splice(index, 1);
    };
  }

  /** 依次调用某事件的所有处理器，返回最后一个非 undefined 的结果（用于拦截/改写语义）。 */
  async emit<T = unknown>(event: string, payload?: unknown): Promise<T | undefined> {
    const list = [...(this.handlers.get(event) ?? [])];
    let last: T | undefined;
    for (const handler of list) {
      const result = (await handler(payload, this.context)) as T | undefined;
      if (result !== undefined) last = result;
    }
    return last;
  }

  /** 解析“/命令 参数”形式的输入；不是已注册命令时返回 undefined。 */
  async runCommand(input: string): Promise<string | undefined> {
    if (!input.startsWith('/')) return undefined;
    const [head, ...rest] = input.slice(1).trim().split(/\s+/);
    const command = this.commands.get(head ?? '');
    if (!command) return undefined;
    const output = await command.handler(rest.join(' '), this.context);
    return output ?? '';
  }

  listCommands(): Array<{ name: string; description: string }> {
    return [...this.commands.values()].map((c) => ({ name: c.name, description: c.description }));
  }
}

/**
 * 加载一个扩展模块：动态 import，取 default 导出并调用。
 * 用文件 mtime 作为查询参数绕过 ESM 模块缓存，实现“改完扩展再 reload”。
 */
export async function loadExtensionFromFile(
  filePath: string,
  runner: ExtensionRunner,
): Promise<{ ok: boolean; error?: string }> {
  const name = path.basename(filePath);
  try {
    const mod = (await import(`${pathToFileURL(filePath).href}?t=${Date.now()}`)) as { default?: unknown };
    const factory = mod.default;
    if (typeof factory !== 'function') {
      throw new Error('扩展模块必须默认导出一个函数：(pi: ExtensionAPI) => void | Promise<void>');
    }
    await (factory as (api: ExtensionAPI) => unknown)(runner.createApi(name));
    return { ok: true };
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    runner.diagnostics.push({ path: filePath, error: message });
    return { ok: false, error: message };
  }
}