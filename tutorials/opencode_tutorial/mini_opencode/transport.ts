// 传输层：OpenCode 的“一台服务器、多种客户端”在这里被压缩成 200 行。
// 同一份 Web 风格 handler 既能被 http.createServer 挂载（真实网络），
// 也能被嵌入式模式直接当 fetch 调用（零网络）。这就是 packages/sdk-next 的思路。
import http from 'node:http';

export interface HubEvent {
  seq: number;
  type: string;
  sessionID?: string;
  data: any;
}

export class EventHub {
  seq = 0;
  log: HubEvent[] = [];
  private subs = new Set<(event: HubEvent) => void>();

  publish(type: string, data: any = {}, sessionID?: string): HubEvent {
    this.seq += 1;
    const event: HubEvent = { seq: this.seq, type, data, sessionID };
    this.log.push(event);
    for (const sub of [...this.subs]) sub(event);
    return event;
  }

  subscribe(fn: (event: HubEvent) => void): () => void {
    this.subs.add(fn);
    return () => this.subs.delete(fn);
  }

  since(after: number, sessionID?: string): HubEvent[] {
    return this.log.filter(
      (event) => event.seq > after && (!sessionID || event.sessionID === undefined || event.sessionID === sessionID),
    );
  }
}

export type RpcResult =
  | { ok: true; result: any }
  | { ok: false; error: { code: string; message: string } };

export class Router {
  private handlers = new Map<string, (params: any) => any | Promise<any>>();

  register(method: string, handler: (params: any) => any | Promise<any>): void {
    if (this.handlers.has(method)) throw new Error(`重复注册 RPC 方法：${method}`);
    this.handlers.set(method, handler);
  }

  methods(): string[] {
    return [...this.handlers.keys()];
  }

  async call(method: string, params: any = {}): Promise<RpcResult> {
    const handler = this.handlers.get(method);
    if (!handler) {
      return { ok: false, error: { code: 'method_not_found', message: `未知方法：${method}` } };
    }
    try {
      return { ok: true, result: await handler(params) };
    } catch (error: any) {
      const code = error?.code ? String(error.code) : 'internal_error';
      return { ok: false, error: { code, message: String(error?.message ?? error) } };
    }
  }
}

function jsonResponse(body: any, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8' },
  });
}

function formatSse(event: HubEvent): string {
  return `id: ${event.seq}\nevent: ${event.type}\ndata: ${JSON.stringify(event)}\n\n`;
}

function sseResponse(hub: EventHub, after: number, sessionID?: string): Response {
  const encoder = new TextEncoder();
  let unsubscribe: (() => void) | undefined;
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      const send = (event: HubEvent) => {
        try {
          controller.enqueue(encoder.encode(formatSse(event)));
        } catch {
          if (unsubscribe) unsubscribe();
        }
      };
      for (const event of hub.since(after, sessionID)) send(event);
      unsubscribe = hub.subscribe((event) => {
        if (!sessionID || event.sessionID === undefined || event.sessionID === sessionID) send(event);
      });
    },
    cancel() {
      if (unsubscribe) unsubscribe();
    },
  });
  return new Response(stream, {
    status: 200,
    headers: { 'content-type': 'text/event-stream', 'cache-control': 'no-cache' },
  });
}

// 把 (router, hub) 变成标准 fetch handler：这就是“协议层”最薄的形态。
export function createHandler(router: Router, hub: EventHub): (request: Request) => Promise<Response> {
  return async (request: Request): Promise<Response> => {
    const url = new URL(request.url);
    if (request.method === 'POST' && url.pathname.startsWith('/api/rpc/')) {
      const method = decodeURIComponent(url.pathname.slice('/api/rpc/'.length));
      let params: any = {};
      try {
        const text = await request.text();
        params = text ? JSON.parse(text) : {};
      } catch {
        return jsonResponse({ ok: false, error: { code: 'bad_request', message: '请求体不是合法 JSON' } }, 400);
      }
      const result = await router.call(method, params);
      return jsonResponse(result, result.ok ? 200 : 400);
    }
    if (request.method === 'GET' && (url.pathname === '/api/event' || /^\/api\/session\/[^/]+\/event$/.test(url.pathname))) {
      const after = Number(url.searchParams.get('after') ?? '0');
      const matched = url.pathname.match(/^\/api\/session\/([^/]+)\/event$/);
      const sessionID = matched ? decodeURIComponent(matched[1]) : undefined;
      return sseResponse(hub, after, sessionID);
    }
    return jsonResponse({ ok: false, error: { code: 'not_found', message: `没有路由：${request.method} ${url.pathname}` } }, 404);
  };
}

export interface RunningServer {
  port: number;
  baseUrl: string;
  close: () => Promise<void>;
}

export async function startHttpServer(options: { router: Router; hub: EventHub; port?: number }): Promise<RunningServer> {
  const handler = createHandler(options.router, options.hub);
  const server = http.createServer(async (req, res) => {
    const chunks: Buffer[] = [];
    for await (const chunk of req) chunks.push(chunk as Buffer);
    const body = chunks.length ? Buffer.concat(chunks) : undefined;
    const address = server.address() as any;
    const url = `http://127.0.0.1:${address.port}${req.url}`;
    const request = new Request(url, {
      method: req.method,
      headers: req.headers as any,
      body: req.method === 'GET' || req.method === 'HEAD' ? undefined : body,
    });
    let response: Response;
    try {
      response = await handler(request);
    } catch (error: any) {
      res.writeHead(500, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ ok: false, error: { code: 'transport_error', message: String(error?.message ?? error) } }));
      return;
    }
    res.writeHead(response.status, Object.fromEntries(response.headers.entries()));
    // SSE 必须先 flush 响应头，客户端 fetch 才会 resolve 出可读流；否则双方会互相等待。
    res.flushHeaders?.();
    if (!response.body) {
      res.end();
      return;
    }
    const reader = response.body.getReader();
    const pump = async () => {
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          res.write(Buffer.from(value));
        }
      } catch {
        // 客户端断开时忽略
      } finally {
        res.end();
      }
    };
    req.on('close', () => {
      reader.cancel().catch(() => {});
    });
    await pump();
  });
  await new Promise<void>((resolve) => server.listen(options.port ?? 0, '127.0.0.1', () => resolve()));
  const address = server.address() as any;
  return {
    port: address.port,
    baseUrl: `http://127.0.0.1:${address.port}`,
    close: async () => {
      (server as any).closeAllConnections?.();
      await new Promise<void>((resolve) => server.close(() => resolve()));
    },
  };
}

function parseSse(raw: string): HubEvent | undefined {
  let data = '';
  for (const line of raw.split('\n')) {
    if (line.startsWith('data:')) data += line.slice(5).trim();
  }
  if (!data) return undefined;
  try {
    return JSON.parse(data) as HubEvent;
  } catch {
    return undefined;
  }
}

export interface EventStream {
  events: HubEvent[];
  waitFor: (predicate: (event: HubEvent) => boolean, timeoutMs?: number) => Promise<HubEvent>;
  close: () => Promise<void>;
}

export interface ClientOptions {
  baseUrl: string;
  fetch?: typeof fetch;
}

export function createClient(options: ClientOptions) {
  const base = options.baseUrl.replace(/\/$/, '');
  const doFetch = options.fetch ?? fetch;

  async function call(method: string, params: any = {}): Promise<RpcResult> {
    const response = await doFetch(`${base}/api/rpc/${encodeURIComponent(method)}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(params),
    });
    return (await response.json()) as RpcResult;
  }

  async function openStream(streamOptions: { sessionID?: string; after?: number } = {}): Promise<EventStream> {
    const path = streamOptions.sessionID
      ? `/api/session/${encodeURIComponent(streamOptions.sessionID)}/event`
      : '/api/event';
    const url = `${base}${path}?after=${streamOptions.after ?? 0}`;
    const controller = new AbortController();
    const response = await doFetch(url, { signal: controller.signal, headers: { accept: 'text/event-stream' } });
    const events: HubEvent[] = [];
    const waiters: { predicate: (event: HubEvent) => boolean; resolve: (event: HubEvent) => void }[] = [];

    const pump = (async () => {
      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          let index = buffer.indexOf('\n\n');
          while (index >= 0) {
            const raw = buffer.slice(0, index);
            buffer = buffer.slice(index + 2);
            const event = parseSse(raw);
            if (event) {
              events.push(event);
              for (const waiter of [...waiters]) {
                if (waiter.predicate(event)) {
                  waiters.splice(waiters.indexOf(waiter), 1);
                  waiter.resolve(event);
                }
              }
            }
            index = buffer.indexOf('\n\n');
          }
        }
      } catch {
        // abort 或连接关闭
      }
    })();

    return {
      events,
      waitFor(predicate, timeoutMs = 3000) {
        const found = events.find(predicate);
        if (found) return Promise.resolve(found);
        return new Promise<HubEvent>((resolve, reject) => {
          const waiter = { predicate, resolve };
          waiters.push(waiter);
          setTimeout(() => {
            const index = waiters.indexOf(waiter);
            if (index >= 0) {
              waiters.splice(index, 1);
              reject(new Error('等待事件超时'));
            }
          }, timeoutMs);
        });
      },
      async close() {
        controller.abort();
        try {
          await pump;
        } catch {
          // ignore
        }
      },
    };
  }

  return { baseUrl: base, call, openStream };
}

// 嵌入式：同一套 handler 直接当 fetch 用，接口与远程客户端完全一致。
export function createEmbeddedClient(router: Router, hub: EventHub) {
  const handler = createHandler(router, hub);
  const embeddedFetch = (async (input: any, init?: any) => {
    const request = input instanceof Request ? input : new Request(String(input), init);
    return handler(request);
  }) as typeof fetch;
  const client = createClient({ baseUrl: 'http://embedded.local', fetch: embeddedFetch });
  return { ...client, networkRequests: 0 };
}