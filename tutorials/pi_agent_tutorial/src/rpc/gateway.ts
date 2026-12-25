/**
 * 网关模式（教学增强）：把“单会话 RPC 子进程”升级成“多会话、多客户端共享的服务”。
 *
 * 路由规则：
 *   - 每个客户端连接先挂到 defaultSessionId（或上次 attach 的会话）；
 *   - attach 命令可切换到任意 sessionId，会话不存在时用 createAgent 创建；
 *   - 命令的响应只回给发起方；Agent 事件则广播给该会话的全部订阅者；
 *   - 不同会话之间完全隔离（各自的 messages / isStreaming / 队列）。
 */

import type { Agent } from '../mini_pi/agent.ts';
import { serializeJsonLine } from './jsonl.ts';
import type { RpcCommand } from './protocol.ts';
import { handleAgentCommand, type CommandEnv } from './rpc_server.ts';
import { listenSocket, type SocketAddress, type SocketServerHandle, type Transport } from './transport.ts';

export interface GatewayOptions {
  /** 按会话 id 创建 Agent；同一 id 只会调用一次。 */
  createAgent: (sessionId: string) => Agent;
  defaultSessionId?: string;
}

export type GatewayCommand = RpcCommand | { id?: string; type: 'attach'; sessionId: string } | { id?: string; type: 'list_sessions' };

interface ClientConn {
  id: number;
  transport: Transport;
  sessionId: string;
}

interface GatewaySession {
  id: string;
  agent: Agent;
  subscribers: Set<ClientConn>;
  unsubscribe: () => void;
}

export class Gateway {
  readonly sessions = new Map<string, GatewaySession>();
  readonly #clients = new Map<number, ClientConn>();
  readonly #options: GatewayOptions;
  #nextClientId = 1;
  #server: SocketServerHandle | null = null;
  #closed = false;

  constructor(options: GatewayOptions) {
    this.#options = options;
  }

  get address(): SocketAddress | null {
    return this.#server?.address ?? null;
  }

  async listen(address: SocketAddress): Promise<SocketServerHandle> {
    this.#server = await listenSocket(address, (transport) => this.#onConnection(transport));
    return this.#server;
  }

  #onConnection(transport: Transport): void {
    const conn: ClientConn = {
      id: this.#nextClientId++,
      transport,
      sessionId: this.#options.defaultSessionId ?? 'default',
    };
    this.#clients.set(conn.id, conn);
    this.#join(conn);
    transport.onLine((line) => {
      void this.#handleLine(conn, line);
    });
    transport.onClose(() => this.#leave(conn));
  }

  #ensureSession(id: string): GatewaySession {
    const existing = this.sessions.get(id);
    if (existing) return existing;
    const agent = this.#options.createAgent(id);
    const session: GatewaySession = { id, agent, subscribers: new Set(), unsubscribe: () => {} };
    // 广播：这个会话产生的所有事件推给挂在该会话上的每一个客户端
    session.unsubscribe = agent.subscribe((event) => {
      const line = serializeJsonLine(event);
      for (const client of [...session.subscribers]) client.transport.send(line);
    });
    this.sessions.set(id, session);
    return session;
  }

  #join(conn: ClientConn): void {
    this.#ensureSession(conn.sessionId).subscribers.add(conn);
  }

  #leave(conn: ClientConn): void {
    this.sessions.get(conn.sessionId)?.subscribers.delete(conn);
    this.#clients.delete(conn.id);
  }

  async #handleLine(conn: ClientConn, line: string): Promise<void> {
    const reply = (obj: unknown): void => conn.transport.send(serializeJsonLine(obj));
    let parsed: unknown;
    try {
      parsed = JSON.parse(line);
    } catch {
      reply({ type: 'rpc_error', message: `无法解析 JSON 行: ${line.slice(0, 80)}` });
      return;
    }
    if (typeof parsed !== 'object' || parsed === null || !('type' in parsed)) {
      reply({ type: 'rpc_error', message: '命令必须是带 type 字段的 JSON 对象' });
      return;
    }
    const command = parsed as GatewayCommand;

    // 网关层命令：切会话
    if (command.type === 'attach') {
      const old = this.sessions.get(conn.sessionId);
      old?.subscribers.delete(conn);
      conn.sessionId = command.sessionId;
      this.#join(conn);
      const session = this.#ensureSession(command.sessionId);
      reply({
        id: command.id,
        type: 'response',
        command: 'attach',
        success: true,
        data: { sessionId: command.sessionId, messageCount: session.agent.getMessages().length },
      });
      return;
    }
    if (command.type === 'list_sessions') {
      reply({
        id: command.id,
        type: 'response',
        command: 'list_sessions',
        success: true,
        data: { sessions: [...this.sessions.keys()], clients: this.#clients.size },
      });
      return;
    }

    // 其余命令路由到当前会话的 Agent；响应回发起方，事件由订阅广播
    const session = this.#ensureSession(conn.sessionId);
    const env: CommandEnv = {
      agent: session.agent,
      output: reply,
      getSessionName: () => session.id,
      setSessionName: () => {},
    };
    try {
      const response = await handleAgentCommand(command, env);
      if (response) reply(response);
    } catch (error) {
      reply({ type: 'rpc_error', command: command.type, message: error instanceof Error ? error.message : String(error) });
    }
  }

  async close(): Promise<void> {
    if (this.#closed) return;
    this.#closed = true;
    for (const session of this.sessions.values()) session.unsubscribe();
    for (const client of [...this.#clients.values()]) client.transport.close();
    this.#clients.clear();
    if (this.#server) await this.#server.close();
  }
}