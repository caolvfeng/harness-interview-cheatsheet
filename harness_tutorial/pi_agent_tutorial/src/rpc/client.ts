/**
 * RPC 客户端（对照 pi-coding-agent/src/modes/rpc/rpc-client.ts）。
 *
 * 同一根管道上混跑三类消息，客户端靠两个字段区分：
 *   - 有 id 且 type === 'response'：是对某个请求的响应，按 id 找回 Promise；
 *   - 其余：是服务端事件，按顺序分发给订阅者。
 * 请求超时、连接关闭、子进程退出都会 reject 所有挂起请求，不会让调用方永远挂着。
 */

import { spawn, type ChildProcess } from 'node:child_process';
import { serializeJsonLine } from './jsonl.ts';
import type { RpcCommand, RpcCommandInfo, RpcResponse, RpcServerEvent, RpcSessionState } from './protocol.ts';
import { connectSocket, streamTransport, type SocketAddress, type Transport } from './transport.ts';

export type RpcEventListener = (event: RpcServerEvent) => void;

type CommandBody = RpcCommand extends infer T ? (T extends RpcCommand ? Omit<T, 'id'> : never) : never;

export class ProtocolClient {
  protected readonly transport: Transport;
  readonly #pending = new Map<string, { resolve: (r: RpcResponse) => void; reject: (e: Error) => void; timer: NodeJS.Timeout }>();
  readonly #listeners: RpcEventListener[] = [];
  #requestId = 0;
  #closedError: Error | null = null;

  constructor(transport: Transport) {
    this.transport = transport;
    transport.onLine((line) => this.#handleLine(line));
    transport.onClose(() => this.#failPending(new Error('RPC 连接已关闭')));
  }

  /** 订阅服务端事件；返回取消订阅函数。 */
  onEvent(listener: RpcEventListener): () => void {
    this.#listeners.push(listener);
    return () => {
      const index = this.#listeners.indexOf(listener);
      if (index >= 0) this.#listeners.splice(index, 1);
    };
  }

  protected send(command: CommandBody, timeoutMs = 10000): Promise<RpcResponse> {
    if (this.#closedError) return Promise.reject(this.#closedError);
    const id = `req_${++this.#requestId}`;
    const full = { ...command, id } as RpcCommand;
    return new Promise<RpcResponse>((resolve, reject) => {
      const timer = setTimeout(() => {
        this.#pending.delete(id);
        reject(new Error(`等待 ${command.type} 响应超时（${timeoutMs}ms）`));
      }, timeoutMs);
      this.#pending.set(id, { resolve, reject, timer });
      try {
        this.transport.send(serializeJsonLine(full));
      } catch (error) {
        clearTimeout(timer);
        this.#pending.delete(id);
        reject(error instanceof Error ? error : new Error(String(error)));
      }
    });
  }

  #handleLine(line: string): void {
    let data: unknown;
    try {
      data = JSON.parse(line);
    } catch {
      return; // 非 JSON 行直接忽略
    }
    if (typeof data !== 'object' || data === null) return;
    const message = data as { type?: string; id?: string };
    if (message.type === 'response' && message.id && this.#pending.has(message.id)) {
      const pending = this.#pending.get(message.id)!;
      this.#pending.delete(message.id);
      clearTimeout(pending.timer);
      pending.resolve(data as RpcResponse);
      return;
    }
    // 事件：遍历快照，避免回调里取消订阅影响后续派发
    for (const listener of [...this.#listeners]) listener(data as RpcServerEvent);
  }

  #failPending(error: Error): void {
    this.#closedError = error;
    for (const pending of this.#pending.values()) {
      clearTimeout(pending.timer);
      pending.reject(error);
    }
    this.#pending.clear();
  }

  protected static unwrap<T>(response: RpcResponse): T {
    if (!response.success) throw new Error(response.error);
    return response.data as T;
  }

  // ───────────── 命令封装 ─────────────

  /** 发送任意命令（含网关层的 attach / list_sessions 等扩展命令）并解包 data。 */
  async request<T = unknown>(command: { type: string } & Record<string, unknown>, timeoutMs = 10000): Promise<T> {
    const response = await this.send(command as unknown as CommandBody, timeoutMs);
    return ProtocolClient.unwrap<T>(response);
  }

  async prompt(message: string): Promise<void> {
    await this.send({ type: 'prompt', message });
  }

  async steer(message: string): Promise<void> {
    await this.send({ type: 'steer', message });
  }

  async followUp(message: string): Promise<void> {
    await this.send({ type: 'follow_up', message });
  }

  async abort(): Promise<void> {
    await this.send({ type: 'abort' });
  }

  async clearQueue(): Promise<{ steering: string[]; followUp: string[] }> {
    return ProtocolClient.unwrap(await this.send({ type: 'clear_queue' }));
  }

  async getState(): Promise<RpcSessionState> {
    return ProtocolClient.unwrap(await this.send({ type: 'get_state' }));
  }

  async getMessages(): Promise<unknown[]> {
    return ProtocolClient.unwrap<{ messages: unknown[] }>(await this.send({ type: 'get_messages' })).messages;
  }

  async getCommands(): Promise<RpcCommandInfo[]> {
    return ProtocolClient.unwrap<{ commands: RpcCommandInfo[] }>(await this.send({ type: 'get_commands' })).commands;
  }

  async getLastAssistantText(): Promise<string | null> {
    return ProtocolClient.unwrap<{ text: string | null }>(await this.send({ type: 'get_last_assistant_text' })).text;
  }

  async setSessionName(name: string): Promise<void> {
    await this.send({ type: 'set_session_name', name });
  }

  async shutdown(): Promise<void> {
    try {
      await this.send({ type: 'shutdown' });
    } catch {
      // 对端可能已先断开，忽略
    }
  }

  // ───────────── 等待辅助 ─────────────

  /** 等待服务端进入空闲：收到 agent_settled 即返回。 */
  waitForIdle(timeoutMs = 15000): Promise<void> {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        unsubscribe();
        reject(new Error(`等待空闲超时（${timeoutMs}ms）`));
      }, timeoutMs);
      const unsubscribe = this.onEvent((event) => {
        if (event.type === 'agent_settled') {
          clearTimeout(timer);
          unsubscribe();
          resolve();
        }
      });
    });
  }

  /** 收集事件直到 agent_settled。 */
  collectEvents(timeoutMs = 15000): Promise<RpcServerEvent[]> {
    return new Promise((resolve, reject) => {
      const events: RpcServerEvent[] = [];
      const timer = setTimeout(() => {
        unsubscribe();
        reject(new Error(`收集事件超时（${timeoutMs}ms）`));
      }, timeoutMs);
      const unsubscribe = this.onEvent((event) => {
        events.push(event);
        if (event.type === 'agent_settled') {
          clearTimeout(timer);
          unsubscribe();
          resolve(events);
        }
      });
    });
  }

  /** 发一条 prompt 并等到运行结束，返回期间的全部事件。 */
  async promptAndWait(message: string, timeoutMs = 15000): Promise<RpcServerEvent[]> {
    const eventsPromise = this.collectEvents(timeoutMs);
    await this.prompt(message);
    return eventsPromise;
  }

  close(): void {
    this.transport.close();
  }
}

// ─────────────────────────────── stdio 子进程客户端 ───────────────────────────────

export interface StdioRpcClientOptions {
  /** 要运行的 CLI 入口（src/cli/main.ts）。 */
  cliPath: string;
  /** 入口参数，默认 ['rpc']。 */
  args?: string[];
  cwd?: string;
  env?: Record<string, string>;
  /** 额外传给 node 的参数，例如 TypeScript 教学工程的 --experimental-strip-types。 */
  nodeArgs?: string[];
}

export class StdioRpcClient extends ProtocolClient {
  readonly child: ChildProcess;
  #stderr = '';

  /** 对应官方 RpcClient.start()：spawn 子进程，并把它的 stdout/stdin 当成传输层。 */
  static start(options: StdioRpcClientOptions): StdioRpcClient {
    const nodeArgs = options.nodeArgs ?? [];
    const child = spawn(process.execPath, [...nodeArgs, options.cliPath, ...(options.args ?? ['rpc'])], {
      cwd: options.cwd,
      env: { ...process.env, ...(options.env ?? {}) },
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    });
    const client = new StdioRpcClient(child, streamTransport(child.stdout!, child.stdin!));
    child.stderr?.on('data', (chunk: Buffer) => {
      client.#stderr += chunk.toString();
    });
    child.on('error', (error) => {
      client.#failWith(new Error(`RPC 子进程启动失败: ${error.message}. stderr: ${client.#stderr}`));
    });
    child.on('exit', (code, signal) => {
      client.#failWith(new Error(`RPC 子进程退出 (code=${code}, signal=${signal}). stderr: ${client.#stderr}`));
    });
    return client;
  }

  private constructor(child: ChildProcess, transport: Transport) {
    super(transport);
    this.child = child;
  }

  #failWith(error: Error): void {
    // 通过关闭传输层触发基类的失败路径（会 reject 全部挂起请求）
    (this.transport as unknown as { close: () => void }).close();
    if (this.child.exitCode === null && !this.child.killed) this.child.kill();
    void error;
  }

  getStderr(): string {
    return this.#stderr;
  }

  override close(): void {
    if (this.child.exitCode === null) this.child.kill();
    super.close();
  }
}

// ─────────────────────────────── Socket 客户端 ───────────────────────────────

export class SocketRpcClient extends ProtocolClient {
  static async connect(address: SocketAddress): Promise<SocketRpcClient> {
    const transport = await connectSocket(address);
    return new SocketRpcClient(transport);
  }

  constructor(transport: Transport) {
    super(transport);
  }
}