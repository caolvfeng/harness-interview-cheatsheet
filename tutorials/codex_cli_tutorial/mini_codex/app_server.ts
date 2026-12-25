// app-server：JSON-RPC 双向协议的「服务端」一侧。
// 对应真实 codex：
//   - codex-rs/app-server/src/lib.rs（AppServer 运行时、事件订阅与连接会话）
//   - codex-rs/app-server/src/message_processor.rs（请求分派、参数校验、处理器委托）
//   - codex-rs/app-server/src/outgoing_message.rs（出站请求/通知的封装与序列化）
//   - codex-rs/app-server-protocol/src/protocol/v2/{thread,turn,item}.rs（请求参数与通知载荷）
//
// 设计要点：外部前端（TUI / 编辑器插件 / SDK）不直接触碰 ThreadManager，而是用
// JSON-RPC 请求（有 id、有 result/error）驱动内核；内核产生的 EventMsg 则被映射成
// 无 id 的通知（notification）反向推回前端。教学版用内存数组代替真实的 stdio/HTTP 传输。

import { EventLog } from './protocol.ts';
import type { EventMsg, UserInput } from './protocol.ts';
import type { ThreadManager } from './thread_manager.ts';

// ---- JSON-RPC 2.0 类型（与 protocol/v2 传输层一致）----

export type JsonRpcId = number | string;

export interface JsonRpcRequest {
  jsonrpc: '2.0';
  id: JsonRpcId;
  method: string;
  params?: Record<string, unknown>;
}

export interface JsonRpcResponse {
  jsonrpc: '2.0';
  id: JsonRpcId;
  result?: unknown;
  error?: { code: number; message: string };
}

export interface JsonRpcNotification {
  jsonrpc: '2.0';
  method: string;
  params?: Record<string, unknown>;
}

// JSON-RPC 2.0 规定的标准错误码；教学版只用到后两个，parse error 保留给传输层反序列化失败。
export const JSONRPC_METHOD_NOT_FOUND = -32601;
export const JSONRPC_INVALID_PARAMS = -32602;
export const JSONRPC_PARSE_ERROR = -32700;

// ---- 事件 → 通知的映射 ----
// 命名沿用 app-server-protocol v2 的斜杠风格：thread/started、turn/started、
// item/completed、turn/completed、thread/idle、approval/requested。
// 说明：agent_message_delta 在真实协议里是独立的 'item/agentMessage/delta' 通知；
// 教学版默认把它也转成通知（便于 TUI 投影演示流式累积），若调用方只关心终态条目，
// 可在订阅侧按 method 过滤。
export function mapEventToNotification(event: EventMsg): JsonRpcNotification | undefined {
  const base: Record<string, unknown> = { threadId: event.threadId };
  if (event.turnId) base.turnId = event.turnId;

  switch (event.type) {
    case 'thread_started':
      return {
        jsonrpc: '2.0',
        method: 'thread/started',
        params: { ...base, ...event.data },
      };
    case 'turn_started':
      return { jsonrpc: '2.0', method: 'turn/started', params: base };
    case 'item_started':
      return { jsonrpc: '2.0', method: 'item/started', params: { ...base, ...event.data } };
    case 'item_completed':
      return { jsonrpc: '2.0', method: 'item/completed', params: { ...base, ...event.data } };
    case 'turn_completed':
      return { jsonrpc: '2.0', method: 'turn/completed', params: { ...base, ...event.data } };
    case 'turn_aborted':
      return { jsonrpc: '2.0', method: 'turn/aborted', params: { ...base, ...event.data } };
    case 'thread_idle':
      return { jsonrpc: '2.0', method: 'thread/idle', params: { threadId: event.threadId } };
    case 'approval_requested':
      return {
        jsonrpc: '2.0',
        method: 'approval/requested',
        params: {
          requestId: String(event.data.requestId ?? ''),
          kind: String(event.data.kind ?? 'tool'),
          summary: String(event.data.summary ?? ''),
        },
      };
    case 'agent_message_delta':
      // 可选的流式增量通知；见上方说明。
      return {
        jsonrpc: '2.0',
        method: 'item/agentMessage/delta',
        params: { ...base, delta: String(event.data.delta ?? '') },
      };
    case 'token_count':
      return { jsonrpc: '2.0', method: 'token/count', params: { ...base, ...event.data } };
    case 'error':
      return { jsonrpc: '2.0', method: 'error', params: { ...base, message: String(event.data.message ?? '') } };
    default:
      // 其余事件（reasoning_delta、命令 begin/end 等）对前端无展示价值，不发通知。
      return undefined;
  }
}

// 构造一个错误响应；不抛异常，错误按 JSON-RPC 响应体原样返回给调用方。
function errorResponse(id: JsonRpcId, code: number, message: string): JsonRpcResponse {
  return { jsonrpc: '2.0', id, error: { code, message } };
}

// 校验必填参数；缺失即返回 -32602。params 为 undefined 时整体视为缺参。
function requireParams(
  params: Record<string, unknown> | undefined,
  keys: string[],
): { ok: true; params: Record<string, unknown> } | { ok: false; error: JsonRpcResponse } {
  const id: JsonRpcId = '<validate>';
  if (!params) {
    // 全部参数可选的方法（如 thread/start）允许不带 params。
    if (keys.length === 0) return { ok: true, params: {} };
    return { ok: false, error: errorResponse(id, JSONRPC_INVALID_PARAMS, 'params is required') };
  }
  for (const key of keys) {
    if (params[key] === undefined) {
      return { ok: false, error: errorResponse(id, JSONRPC_INVALID_PARAMS, `missing required parameter: ${key}`) };
    }
  }
  return { ok: true, params };
}

// 把 turn/start 的 input（字符串或 content 数组）归一化成 UserInput[]。
function normalizeInput(input: unknown): UserInput[] | undefined {
  if (typeof input === 'string') {
    return input.trim() === '' ? undefined : [{ type: 'text', text: input }];
  }
  if (Array.isArray(input)) {
    const items = input
      .filter((entry): entry is { type: 'text'; text: string } => {
        const candidate = entry as { type?: unknown; text?: unknown };
        return candidate.type === 'text' && typeof candidate.text === 'string';
      })
      .map((entry) => ({ type: 'text' as const, text: entry.text }));
    return items.length > 0 ? items : undefined;
  }
  return undefined;
}

export class AppServer {
  readonly manager: ThreadManager;
  readonly events: EventLog;
  // 出站通知缓冲区：真实实现由 OutgoingMessageSender 按连接投递，教学版先落数组。
  readonly notifications: JsonRpcNotification[] = [];
  readonly threadIds: string[] = [];
  // 已受理但尚未结束的 turn Promise：settle() 等它们全部结束，供 demo/测试观察终态。
  private pendingTurns: Array<Promise<unknown>> = [];
  private unsubscribe: (() => void) | undefined;

  constructor(options: { manager: ThreadManager; events: EventLog }) {
    this.manager = options.manager;
    this.events = options.events;
  }

  // 挂事件总线：先回放 since 游标之后的历史事件，再订阅后续新事件。
  // 返回取消函数，断开订阅后通知缓冲区不再增长（对应真实连接关闭时的 detach）。
  startEventBridge(): () => void {
    const cursor = this.events.lastSeq();
    for (const event of this.events.since(cursor)) {
      const notification = mapEventToNotification(event);
      if (notification) this.notifications.push(notification);
    }
    this.unsubscribe = this.events.subscribe((event) => {
      const notification = mapEventToNotification(event);
      if (notification) this.notifications.push(notification);
    });
    return () => {
      this.unsubscribe?.();
      this.unsubscribe = undefined;
    };
  }

  // JSON-RPC 请求入口：方法分派 + 参数校验。真实实现在 message_processor.rs 中按
  // ClientRequest 枚举委托给各 RequestProcessor；教学版用一张方法表等价完成。
  async handle(request: JsonRpcRequest): Promise<JsonRpcResponse> {
    const { method, params } = request;

    switch (method) {
      case 'initialize':
        return {
          jsonrpc: '2.0',
          id: request.id,
          result: {
            serverInfo: { name: 'mini-codex-app-server', version: '0.1.0' },
            capabilities: { threads: true, turns: true, approvals: true },
          },
        };

      case 'thread/start': {
        const validated = requireParams(params, []);
        if (!validated.ok) return this.attachId(validated.error, request.id);
        const thread = this.manager.startThread({
          cwd: validated.params.cwd as string | undefined,
          model: validated.params.model as string | undefined,
          approvalPolicy: validated.params.approvalPolicy as string | undefined,
          sandbox: validated.params.sandbox as string | undefined,
          label: validated.params.label as string | undefined,
        });
        if (!this.threadIds.includes(thread.id)) this.threadIds.push(thread.id);
        return {
          jsonrpc: '2.0',
          id: request.id,
          result: {
            threadId: thread.id,
            thread: { id: thread.id, cwd: thread.cwd, model: thread.model, approvalPolicy: thread.approvalPolicy, sandbox: thread.sandbox },
          },
        };
      }

      case 'thread/list': {
        const threads = this.manager.store.threads.values().map((thread) => ({
          id: thread.id,
          cwd: thread.cwd,
          model: thread.model,
          status: thread.status,
          turns: thread.turns.length,
        }));
        return { jsonrpc: '2.0', id: request.id, result: { threads: [...threads] } };
      }

      case 'thread/resume': {
        const validated = requireParams(params, ['threadId']);
        if (!validated.ok) return this.attachId(validated.error, request.id);
        const threadId = String(validated.params.threadId);
        let thread;
        try {
          thread = this.manager.get(threadId);
        } catch {
          return errorResponse(request.id, JSONRPC_INVALID_PARAMS, `unknown thread: ${threadId}`);
        }
        return {
          jsonrpc: '2.0',
          id: request.id,
          result: { threadId: thread.id, items: thread.turns.flatMap((turn) => turn.items).length, turns: thread.turns.length },
        };
      }

      case 'thread/fork': {
        const validated = requireParams(params, ['threadId']);
        if (!validated.ok) return this.attachId(validated.error, request.id);
        const threadId = String(validated.params.threadId);
        let source;
        try {
          source = this.manager.get(threadId);
        } catch {
          return errorResponse(request.id, JSONRPC_INVALID_PARAMS, `unknown thread: ${threadId}`);
        }
        const copy = this.manager.forkThread(source.id, { label: validated.params.label as string | undefined });
        if (!this.threadIds.includes(copy.id)) this.threadIds.push(copy.id);
        return {
          jsonrpc: '2.0',
          id: request.id,
          result: { threadId: copy.id, parentThreadId: source.id },
        };
      }

      case 'turn/start': {
        const validated = requireParams(params, ['threadId', 'input']);
        if (!validated.ok) return this.attachId(validated.error, request.id);
        const threadId = String(validated.params.threadId);
        let thread;
        try {
          thread = this.manager.get(threadId);
        } catch {
          return errorResponse(request.id, JSONRPC_INVALID_PARAMS, `unknown thread: ${threadId}`);
        }
        const items = normalizeInput(validated.params.input);
        if (!items) {
          return errorResponse(request.id, JSONRPC_INVALID_PARAMS, 'turn/start input must be a non-empty text or content array');
        }
        // 不阻塞：先拿到 submit 返回的 Promise 挂起，响应立即 accepted。
        // 真实实现里 TurnAdmission 也是先受理、再由后台 turn 任务推进。
        const promise = this.manager.submit(thread.id, { type: 'user_input', items });
        this.pendingTurns.push(promise);
        return { jsonrpc: '2.0', id: request.id, result: { threadId: thread.id, accepted: true } };
      }

      case 'turn/interrupt': {
        const validated = requireParams(params, ['threadId']);
        if (!validated.ok) return this.attachId(validated.error, request.id);
        const threadId = String(validated.params.threadId);
        let thread;
        try {
          thread = this.manager.get(threadId);
        } catch {
          return errorResponse(request.id, JSONRPC_INVALID_PARAMS, `unknown thread: ${threadId}`);
        }
        const promise = this.manager.submit(thread.id, { type: 'interrupt' });
        this.pendingTurns.push(promise);
        return { jsonrpc: '2.0', id: request.id, result: { threadId: thread.id, accepted: true } };
      }

      case 'thread/compact': {
        const validated = requireParams(params, ['threadId']);
        if (!validated.ok) return this.attachId(validated.error, request.id);
        const threadId = String(validated.params.threadId);
        let thread;
        try {
          thread = this.manager.get(threadId);
        } catch {
          return errorResponse(request.id, JSONRPC_INVALID_PARAMS, `unknown thread: ${threadId}`);
        }
        const promise = this.manager.submit(thread.id, { type: 'compact' });
        this.pendingTurns.push(promise);
        return { jsonrpc: '2.0', id: request.id, result: { threadId: thread.id, accepted: true } };
      }

      default:
        return errorResponse(request.id, JSONRPC_METHOD_NOT_FOUND, `method not found: ${method}`);
    }
  }

  // 把校验期生成的临时错误响应贴回真实请求 id（validate 阶段还看不到请求 id）。
  private attachId(error: JsonRpcResponse, id: JsonRpcId): JsonRpcResponse {
    return { ...error, id };
  }

  // 等待所有已受理 turn 结束；demo 与测试在 settle 后再断言终态事件与条目。
  async settle(): Promise<void> {
    const pending = this.pendingTurns;
    this.pendingTurns = [];
    await Promise.allSettled(pending);
  }
}

// ---- 前端一侧的极简客户端 ----
// 真实客户端走 stdio/HTTP 长连接收发 JSON-RPC 报文；教学版直接调用 server.handle，
// 自己维护递增 id 与通知游标，行为等价于一个内联 transport。
export class AppServerClient {
  readonly server: AppServer;
  private nextId = 1;
  private notificationCursor = 0;

  constructor(server: AppServer) {
    this.server = server;
  }

  // 服务端通知的只读镜像；未读部分用 inbox() 取走。
  get notifications(): JsonRpcNotification[] {
    return this.server.notifications;
  }

  // 未读通知：返回并清空自上次 inbox() 以来的新通知。
  inbox(): JsonRpcNotification[] {
    const all = this.server.notifications;
    const fresh = all.slice(this.notificationCursor);
    this.notificationCursor = all.length;
    return fresh;
  }

  // 发请求：自动编号，构造合法 JSON-RPC 报文；result/error 原样返回，不抛异常。
  async request(method: string, params?: Record<string, unknown>): Promise<JsonRpcResponse> {
    const id: JsonRpcId = this.nextId++;
    const request: JsonRpcRequest = { jsonrpc: '2.0', id, method };
    if (params !== undefined) request.params = params;
    return this.server.handle(request);
  }
}
