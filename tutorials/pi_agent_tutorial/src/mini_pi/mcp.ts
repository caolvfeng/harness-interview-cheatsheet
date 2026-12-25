/**
 * MCP 桥接（对照 pi 的 packages/mcp 与 coding-agent/src/extensions/mcp/*）。
 *
 * 真实 PI 把 MCP 做成扩展：读取 mcp.json 里的 stdio / HTTP 服务，连接后把远程工具
 * 转成模型可调用的本地工具，统一命名为 mcp__<server>__<tool>，并支持四种暴露方式：
 *   direct   直接声明给模型；
 *   deferred 先不声明，由 tool_search 按需加载后再调用；
 *   hidden   已连接但不对模型暴露；
 *   codemode 只给脚本调用（本教学工程不实现代码模式执行器）。
 * 本文件实现最小可用的 stdio JSON-RPC 客户端、工具转换与 deferred 搜索工具。
 */

import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process';
import { StringDecoder } from 'node:string_decoder';
import {
  createErrorToolResult,
  createTextResult,
  type AgentTool,
  type AgentToolResult,
  type JsonSchemaObject,
} from './tools.ts';

export const MCP_PROTOCOL_VERSION = '2024-11-05';

export type McpExposure = 'direct' | 'deferred' | 'hidden';

export interface McpServerConfig {
  command: string;
  args?: string[];
  env?: Record<string, string>;
  cwd?: string;
  /** 单次请求超时毫秒数，默认 15000。 */
  requestTimeoutMs?: number;
}

export interface McpToolInfo {
  name: string;
  description?: string;
  inputSchema?: JsonSchemaObject;
}

export interface McpToolResult {
  content?: Array<{ type: string; text?: string }>;
  isError?: boolean;
}

interface PendingRequest {
  resolve: (value: unknown) => void;
  reject: (error: Error) => void;
  timer: NodeJS.Timeout;
}

/** 最小 MCP 客户端：按行分隔 JSON-RPC，覆盖 initialize、tools/list、tools/call。 */
export class McpStdioClient {
  readonly config: McpServerConfig;
  readonly serverName: string;
  #child: ChildProcessWithoutNullStreams | null = null;
  #decoder = new StringDecoder('utf8');
  #buffer = '';
  #nextId = 1;
  #pending = new Map<number, PendingRequest>();
  #closed = false;
  stderr = '';

  constructor(serverName: string, config: McpServerConfig) {
    this.serverName = serverName;
    this.config = config;
  }

  start(): void {
    if (this.#child) return;
    const child = spawn(this.config.command, this.config.args ?? [], {
      cwd: this.config.cwd,
      env: { ...process.env, ...(this.config.env ?? {}) },
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    });
    this.#child = child;
    child.stdout.on('data', (chunk: Buffer) => this.#onData(chunk));
    child.stderr.on('data', (chunk: Buffer) => {
      this.stderr += chunk.toString('utf8');
    });
    child.on('error', (error) => this.#failAll(new Error(`MCP 进程启动失败：${error.message}`)));
    child.on('exit', (code, signal) => {
      this.#closed = true;
      this.#failAll(new Error(`MCP 进程已退出：code=${code ?? 'null'} signal=${signal ?? 'null'}`));
    });
  }

  #onData(chunk: Buffer): void {
    this.#buffer += this.#decoder.write(chunk);
    let newline = this.#buffer.indexOf('\n');
    while (newline >= 0) {
      const line = this.#buffer.slice(0, newline).replace(/\r$/, '');
      this.#buffer = this.#buffer.slice(newline + 1);
      if (line.trim()) this.#onLine(line);
      newline = this.#buffer.indexOf('\n');
    }
  }

  #onLine(line: string): void {
    let message: { id?: number; result?: unknown; error?: { code?: number; message?: string } };
    try {
      message = JSON.parse(line);
    } catch {
      return;
    }
    if (typeof message.id !== 'number') return;
    const pending = this.#pending.get(message.id);
    if (!pending) return;
    this.#pending.delete(message.id);
    clearTimeout(pending.timer);
    if (message.error) pending.reject(new Error(`MCP 错误（${message.error.code ?? 'unknown'}）：${message.error.message ?? '未知错误'}`));
    else pending.resolve(message.result);
  }

  #failAll(error: Error): void {
    for (const [, pending] of this.#pending) {
      clearTimeout(pending.timer);
      pending.reject(error);
    }
    this.#pending.clear();
  }

  #send(payload: Record<string, unknown>): void {
    if (!this.#child || this.#closed) throw new Error(`MCP 服务 ${this.serverName} 未连接或已关闭`);
    this.#child.stdin.write(`${JSON.stringify(payload)}\n`);
  }

  request<T = unknown>(method: string, params: Record<string, unknown> = {}): Promise<T> {
    const id = this.#nextId++;
    return new Promise<T>((resolve, reject) => {
      const timeoutMs = this.config.requestTimeoutMs ?? 15000;
      const timer = setTimeout(() => {
        this.#pending.delete(id);
        reject(new Error(`MCP 请求超时：${method}（${timeoutMs}ms）`));
      }, timeoutMs);
      this.#pending.set(id, { resolve: resolve as (value: unknown) => void, reject, timer });
      try {
        this.#send({ jsonrpc: '2.0', id, method, params });
      } catch (error) {
        this.#pending.delete(id);
        clearTimeout(timer);
        reject(error instanceof Error ? error : new Error(String(error)));
      }
    });
  }

  notify(method: string, params: Record<string, unknown> = {}): void {
    this.#send({ jsonrpc: '2.0', method, params });
  }

  async initialize(): Promise<unknown> {
    const result = await this.request('initialize', {
      protocolVersion: MCP_PROTOCOL_VERSION,
      capabilities: {},
      clientInfo: { name: 'mini_pi', version: '1.0.0' },
    });
    this.notify('notifications/initialized', {});
    return result;
  }

  async listTools(): Promise<McpToolInfo[]> {
    const result = await this.request<{ tools?: McpToolInfo[] }>('tools/list', {});
    return result.tools ?? [];
  }

  async callTool(name: string, args: Record<string, unknown> = {}): Promise<McpToolResult> {
    return await this.request<McpToolResult>('tools/call', { name, arguments: args });
  }

  close(): void {
    if (this.#closed) return;
    this.#closed = true;
    this.#failAll(new Error(`MCP 服务 ${this.serverName} 已关闭`));
    try {
      this.#child?.stdin.end();
      this.#child?.kill();
    } catch {
      // 进程可能已经退出
    }
    this.#child = null;
  }
}

export function mcpToolName(serverName: string, toolName: string): string {
  return `mcp__${serverName}__${toolName}`;
}

export function isMcpToolName(name: string): boolean {
  return name.startsWith('mcp__');
}

export function mcpResultToText(result: McpToolResult): string {
  const blocks = result.content ?? [];
  const text = blocks
    .filter((b) => b.type === 'text' && typeof b.text === 'string')
    .map((b) => b.text as string)
    .join('\n');
  return text || JSON.stringify(result);
}

/** 把一个 MCP 工具包装成 AgentTool；名字统一为 mcp__<server>__<tool>。 */
export function wrapMcpTool(client: McpStdioClient, serverName: string, info: McpToolInfo): AgentTool {
  return {
    name: mcpToolName(serverName, info.name),
    label: `MCP ${serverName}/${info.name}`,
    description: info.description ?? `MCP 服务 ${serverName} 提供的工具 ${info.name}`,
    parameters: info.inputSchema ?? { type: 'object', properties: {} },
    executionMode: 'sequential',
    async execute(_toolCallId, args): Promise<AgentToolResult> {
      try {
        const result = await client.callTool(info.name, args ?? {});
        const text = mcpResultToText(result);
        return result.isError ? createErrorToolResult(text) : createTextResult(text, { server: serverName, tool: info.name });
      } catch (error) {
        return createErrorToolResult(`MCP 工具调用失败：${error instanceof Error ? error.message : String(error)}`);
      }
    },
  };
}

export interface McpCatalogEntry {
  name: string;
  description: string;
  tool: AgentTool;
}

/**
 * tool_search：deferred 模式下模型先调用它按关键词加载工具；activate 由宿主提供
 * （通常是 agent.addTool），激活后的工具在下一轮请求中可见。
 */
export function createToolSearchTool(
  catalog: readonly McpCatalogEntry[],
  activate: (tool: AgentTool) => void,
): AgentTool<{ query: string }> {
  return {
    name: 'tool_search',
    label: '搜索并加载工具',
    description: '按关键词搜索尚未加载的外部工具（MCP）。匹配的工具会被加载到你的工具列表中，下一轮即可调用。',
    parameters: {
      type: 'object',
      properties: { query: { type: 'string', description: '工具名或描述中的关键词' } },
      required: ['query'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args) {
      const query = (args.query ?? '').trim().toLowerCase();
      const matches = catalog.filter(
        (entry) => query.length > 0 && (entry.name.toLowerCase().includes(query) || entry.description.toLowerCase().includes(query)),
      );
      for (const match of matches) activate(match.tool);
      if (matches.length === 0) {
        return createTextResult(`没有匹配 "${args.query}" 的工具；可用工具：${catalog.map((c) => c.name).join(', ')}`);
      }
      return createTextResult(`已加载工具：${matches.map((m) => m.name).join(', ')}`);
    },
  };
}

export interface McpBridgeOptions {
  serverName: string;
  client: McpStdioClient;
  exposure?: McpExposure;
  /** deferred 模式下由 tool_search 激活工具时调用。 */
  activate?: (tool: AgentTool) => void;
}

export interface McpBridgeResult {
  serverName: string;
  exposure: McpExposure;
  allToolNames: string[];
  /** 可直接放入 Agent 工具列表的工具（direct 工具，或 deferred 模式下的 tool_search）。 */
  tools: AgentTool[];
  /** 全部已发现的 MCP 工具（含 deferred，供宿主管理）。 */
  catalog: McpCatalogEntry[];
}

/** 连接并发现工具后按暴露模式组装出可交给 Agent 的工具列表。 */
export async function createMcpBridge(options: McpBridgeOptions): Promise<McpBridgeResult> {
  const exposure = options.exposure ?? 'direct';
  const { client, serverName } = options;
  await client.initialize();
  const infos = await client.listTools();
  const catalog: McpCatalogEntry[] = infos.map((info) => {
    const tool = wrapMcpTool(client, serverName, info);
    return { name: tool.name, description: tool.description, tool };
  });
  const allToolNames = catalog.map((c) => c.name);
  if (exposure === 'hidden') return { serverName, exposure, allToolNames, tools: [], catalog };
  if (exposure === 'deferred') {
    const activate = options.activate ?? (() => undefined);
    return { serverName, exposure, allToolNames, tools: [createToolSearchTool(catalog, activate)], catalog };
  }
  return { serverName, exposure, allToolNames, tools: catalog.map((c) => c.tool), catalog };
}