// MCP（Model Context Protocol）客户端：stdio JSON-RPC 握手、工具发现、工具调用与资源读取。
// 对应真实 codex：
//   - codex-rs/rmcp-client/src/rmcp_client.rs:967（tools/list）、:1100（resources/list）、:1193（resources/read）、:1382（tools/call）
//   - codex-rs/core/src/mcp.rs（MCP 服务器生命周期与注册表）
//   - codex-rs/core/src/mcp_tool_call.rs:174（handle_mcp_tool_call）、:301（开始事件）、:871（结束事件）
//   - codex-rs/core/src/tools/handlers/mcp.rs:57（LEGACY_MCP_TOOL_NAME_PREFIX = "mcp__"）
//
// 教学取舍：真实客户端基于 rmcp crate + stdio/HTTP/子进程多传输；这里只实现 stdio 一行一帧的
// JSON-RPC 2.0，协议方法与事件名与真实对齐，超时用 timeoutMs 控制。

import { spawn } from 'node:child_process';
import type { ChildProcess } from 'node:child_process';
import type { ToolRegistry, ToolSpec, ToolContext } from './tools.ts';

export interface McpToolDef {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
  server: string;
}

export interface McpCallResult {
  content: Array<{ type: string; text?: string }>;
  isError: boolean;
}

interface PendingRequest {
  resolve: (result: unknown) => void;
  reject: (error: Error) => void;
  timer: NodeJS.Timeout;
}

export interface McpClientOptions {
  serverName: string;
  command?: string;
  args?: string[];
  timeoutMs?: number;
}

/** MCP 客户端：管理一个 stdio 子进程的 JSON-RPC 会话。 */
export class McpClient {
  readonly serverName: string;
  readonly requests: Array<{ method: string; id?: number }> = [];
  serverInfo?: { name: string; version: string };
  instructions?: string;
  tools: McpToolDef[] = [];

  private readonly command: string;
  private readonly args: string[];
  private readonly timeoutMs: number;
  private child: ChildProcess | null = null;
  private readonly pending: Map<number, PendingRequest> = new Map();
  private nextRequestId = 0;
  private buffer = '';
  private readonly resources: Array<{ uri: string; name: string }> = [];
  private closed = false;

  constructor(options: McpClientOptions) {
    this.serverName = options.serverName;
    this.command = options.command ?? process.execPath;
    this.args = options.args ?? [];
    this.timeoutMs = options.timeoutMs ?? 3000;
  }

  /** 握手：initialize → notifications/initialized → tools/list。 */
  async connect(): Promise<void> {
    this.child = spawn(this.command, this.args, { stdio: ['pipe', 'pipe', 'pipe'], shell: false });
    this.child.stdout!.setEncoding('utf8');
    this.child.stdout!.on('data', (chunk: string) => this.onStdout(chunk));
    this.child.on('close', () => this.onChildClosed());
    this.child.on('error', (error) => this.onChildClosed(error));

    const initResult = (await this.request('initialize', {
      protocolVersion: '2024-11-05',
      clientInfo: { name: 'mini-codex', version: '0.1.0' },
      capabilities: {},
    })) as { serverInfo?: { name: string; version: string }; instructions?: string };

    this.serverInfo = initResult.serverInfo;
    this.instructions = initResult.instructions;

    // 通知不需要响应；按协议在 initialize 成功后发送。
    this.notify('notifications/initialized', {});

    const listResult = (await this.request('tools/list', {})) as { tools?: Array<Record<string, unknown>> };
    this.tools = (listResult.tools ?? []).map((tool) => ({
      name: String(tool.name),
      description: String(tool.description ?? ''),
      inputSchema: (tool.inputSchema ?? {}) as Record<string, unknown>,
      server: this.serverName,
    }));
  }

  /** 调用一个 MCP 工具；返回 content 数组与 isError。 */
  async callTool(name: string, args: Record<string, unknown>): Promise<McpCallResult> {
    const result = (await this.request('tools/call', { name, arguments: args })) as {
      content?: Array<{ type: string; text?: string }>;
      isError?: boolean;
    };
    return { content: result.content ?? [], isError: result.isError === true };
  }

  /** 列出服务器暴露的资源。 */
  async listResources(): Promise<Array<{ uri: string; name: string }>> {
    const result = (await this.request('resources/list', {})) as {
      resources?: Array<{ uri: string; name: string }>;
    };
    this.resources.splice(0, this.resources.length, ...(result.resources ?? []));
    return [...this.resources];
  }

  /** 读取一个资源 URI。 */
  async readResource(uri: string): Promise<{ contents: Array<{ uri: string; text: string }> }> {
    const result = (await this.request('resources/read', { uri })) as {
      contents?: Array<{ uri: string; text: string }>;
    };
    return { contents: result.contents ?? [] };
  }

  /** 结束子进程并清理监听器与挂起请求；重复调用安全。 */
  async close(): Promise<void> {
    if (this.closed) return;
    this.closed = true;
    for (const pending of this.pending.values()) {
      clearTimeout(pending.timer);
      pending.reject(new Error('MCP client closed before request settled'));
    }
    this.pending.clear();
    if (this.child) {
      this.child.stdout?.removeAllListeners();
      this.child.stderr?.removeAllListeners();
      this.child.removeAllListeners();
      this.child.kill();
      this.child = null;
    }
  }

  // ---- JSON-RPC 帧处理 ----

  private onStdout(chunk: string): void {
    this.buffer += chunk;
    const frames = this.buffer.split('\n');
    this.buffer = frames.pop() ?? '';
    for (const frame of frames) {
      const trimmed = frame.trim();
      if (!trimmed) continue;
      let message: Record<string, unknown>;
      try {
        message = JSON.parse(trimmed);
      } catch {
        continue; // 非协议行（如子进程调试输出）忽略
      }
      if (message.id !== undefined) this.settle(message);
    }
  }

  private settle(message: Record<string, unknown>): void {
    const id = Number(message.id);
    const pending = this.pending.get(id);
    if (!pending) return;
    this.pending.delete(id);
    clearTimeout(pending.timer);
    if (message.error) {
      const error = message.error as { code?: number; message?: string };
      pending.reject(new Error(`MCP error ${error.code ?? -1}: ${error.message ?? 'unknown'}`));
    } else {
      pending.resolve(message.result);
    }
  }

  private onChildClosed(error?: Error): void {
    for (const pending of this.pending.values()) {
      clearTimeout(pending.timer);
      pending.reject(error ?? new Error('MCP server process closed unexpectedly'));
    }
    this.pending.clear();
  }

  private send(method: string, params: unknown, id?: number): void {
    if (!this.child?.stdin?.writable) throw new Error('MCP client not connected');
    const message = id === undefined ? { jsonrpc: '2.0', method, params } : { jsonrpc: '2.0', id, method, params };
    this.child.stdin.write(`${JSON.stringify(message)}\n`);
  }

  private notify(method: string, params: unknown): void {
    this.requests.push({ method });
    this.send(method, params);
  }

  private request(method: string, params: unknown): Promise<unknown> {
    const id = this.nextRequestId += 1;
    this.requests.push({ method, id });
    return new Promise<unknown>((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(`MCP request "${method}" timed out after ${this.timeoutMs}ms`));
      }, this.timeoutMs);
      this.pending.set(id, { resolve, reject, timer });
      this.send(method, params, id);
    });
  }
}

// 教学版工具名统一为 mcp__<server>__<tool>；真实 codex 的命名前缀见 handlers/mcp.rs:57。
export function mcpToolName(server: string, tool: string): string {
  return `mcp__${server}__${tool}`;
}

/**
 * 把 client 已发现的工具注册进 ToolRegistry；kind='mcp'。
 * handler 内广播 begin/end 事件，结果回填成 mcp_tool_call item。
 */
export function registerMcpTools(registry: ToolRegistry, client: McpClient): ToolSpec[] {
  const specs: ToolSpec[] = [];

  for (const tool of client.tools) {
    const name = mcpToolName(client.serverName, tool.name);
    const spec: ToolSpec = {
      name,
      description: tool.description,
      inputSchema: tool.inputSchema,
      kind: 'mcp',
    };
    registry.register(spec, async (args: Record<string, unknown>, ctx: ToolContext) => {
      const callId = ctx.callId;
      ctx.emit('mcp_tool_call_begin', { callId, server: client.serverName, tool: tool.name, arguments: args });
      const result = await client.callTool(tool.name, args);
      const ok = !result.isError;
      ctx.emit('mcp_tool_call_end', { callId, ok });
      const output = result.content.map((item) => item.text ?? '').join('\n');
      return {
        success: ok,
        output,
        itemType: 'mcp_tool_call',
        item: { arguments: JSON.stringify(args), output },
      };
    });
    specs.push(spec);
  }

  return specs;
}
