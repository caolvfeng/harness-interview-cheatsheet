// MCP 客户端：真实 OpenCode 用 @modelcontextprotocol/sdk 走 stdio / StreamableHTTP。
// 教学版自己写一个最小的 JSON-RPC stdio 客户端，并真的 spawn 一个子进程 MCP server。
import { spawn } from 'node:child_process';
import type { ChildProcessWithoutNullStreams } from 'node:child_process';

export interface McpTool {
  name: string;
  description: string;
  inputSchema: any;
}

export interface McpResource {
  uri: string;
  name: string;
  description?: string;
}

export class McpClient {
  name: string;
  proc: ChildProcessWithoutNullStreams;
  nextId = 1;
  buffer = '';
  pending = new Map<number, { resolve: (value: any) => void; reject: (error: Error) => void }>();
  instructions = '';
  serverInfo: any = {};
  tools: McpTool[] = [];
  log: string[] = [];

  constructor(name: string, proc: ChildProcessWithoutNullStreams) {
    this.name = name;
    this.proc = proc;
    proc.stdout.on('data', (chunk: Buffer) => this.onData(chunk.toString('utf8')));
    proc.stderr.on('data', (chunk: Buffer) => this.log.push(`[stderr] ${chunk.toString('utf8').trim()}`));
  }

  static async connect(config: { name: string; command: string; args: string[]; cwd?: string }): Promise<McpClient> {
    const proc = spawn(config.command, config.args, { cwd: config.cwd, stdio: ['pipe', 'pipe', 'pipe'] });
    const client = new McpClient(config.name, proc);
    const init = await client.request('initialize', {
      protocolVersion: '2025-06-18',
      clientInfo: { name: 'mini_opencode', version: '1.0.0' },
      capabilities: {},
    });
    client.instructions = init.instructions ?? '';
    client.serverInfo = init.serverInfo ?? {};
    client.notify('notifications/initialized');
    const listed = await client.request('tools/list', {});
    client.tools = listed.tools ?? [];
    return client;
  }

  private onData(text: string): void {
    this.buffer += text;
    let index = this.buffer.indexOf('\n');
    while (index >= 0) {
      const line = this.buffer.slice(0, index).trim();
      this.buffer = this.buffer.slice(index + 1);
      if (line) {
        try {
          const message = JSON.parse(line);
          if (message.id !== undefined && this.pending.has(message.id)) {
            const waiter = this.pending.get(message.id)!;
            this.pending.delete(message.id);
            if (message.error) waiter.reject(new Error(message.error.message ?? 'mcp error'));
            else waiter.resolve(message.result);
          }
        } catch {
          this.log.push(`[unparsable] ${line}`);
        }
      }
      index = this.buffer.indexOf('\n');
    }
  }

  request(method: string, params: any = {}): Promise<any> {
    const id = this.nextId;
    this.nextId += 1;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.proc.stdin.write(`${JSON.stringify({ jsonrpc: '2.0', id, method, params })}\n`);
    });
  }

  notify(method: string, params: any = {}): void {
    this.proc.stdin.write(`${JSON.stringify({ jsonrpc: '2.0', method, params })}\n`);
  }

  async callTool(name: string, args: any): Promise<{ text: string }> {
    const result = await this.request('tools/call', { name, arguments: args });
    const text = (result.content ?? []).map((item: any) => item.text ?? '').join('\n');
    return { text };
  }

  async listResources(): Promise<McpResource[]> {
    const result = await this.request('resources/list', {});
    return result.resources ?? [];
  }

  async readResource(uri: string): Promise<string> {
    const result = await this.request('resources/read', { uri });
    return (result.contents ?? []).map((item: any) => item.text ?? '').join('\n');
  }

  async close(): Promise<void> {
    this.proc.kill();
  }
}