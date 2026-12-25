import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { EventHub, Router, createHandler, startHttpServer, createClient, createEmbeddedClient } from '../mini_opencode/transport.ts';

describe('EventHub：单调 seq 与 after 游标', () => {
  it('publish 返回递增 seq，since(after) 只返回更大的事件', () => {
    const hub = new EventHub();
    hub.publish('a', {});
    hub.publish('b', {});
    const third = hub.publish('c', {});
    assert.equal(third.seq, 3);
    assert.deepEqual(hub.since(1).map((event) => event.seq), [2, 3]);
    assert.deepEqual(hub.since(3), []);
  });

  it('按 sessionID 过滤时，实例级事件（无 sessionID）也可见', () => {
    const hub = new EventHub();
    hub.publish('global', {});
    hub.publish('s1', {}, 'ses_1');
    hub.publish('s2', {}, 'ses_2');
    assert.deepEqual(hub.since(0, 'ses_1').map((event) => event.type), ['global', 's1']);
  });

  it('取消订阅后不再收事件', () => {
    const hub = new EventHub();
    const seen = [];
    const off = hub.subscribe((event) => seen.push(event.type));
    hub.publish('x', {});
    off();
    hub.publish('y', {});
    assert.deepEqual(seen, ['x']);
  });
});

describe('Router 与 handler', () => {
  it('未知方法返回 method_not_found，抛错转成 error.code', async () => {
    const router = new Router();
    router.register('boom', () => { throw Object.assign(new Error('坏掉了'), { code: 'bad_thing' }); });
    assert.equal((await router.call('nope')).error.code, 'method_not_found');
    const failed = await router.call('boom');
    assert.equal(failed.ok, false);
    assert.equal(failed.error.code, 'bad_thing');
  });

  it('重复注册同名 RPC 方法直接报错', () => {
    const router = new Router();
    router.register('m', () => 1);
    assert.throws(() => router.register('m', () => 2), /重复注册/);
  });

  it('handler 覆盖 RPC POST、SSE 重放与 404', async () => {
    const router = new Router();
    const hub = new EventHub();
    router.register('ping', (params) => ({ pong: params.x ?? 0 }));
    const handler = createHandler(router, hub);

    const ok = await handler(new Request('http://t/api/rpc/ping', { method: 'POST', body: JSON.stringify({ x: 7 }) }));
    assert.equal((await ok.json()).result.pong, 7);

    hub.publish('e1', {}, 'ses_1');
    hub.publish('e2', {}, 'ses_1');
    const sse = await handler(new Request('http://t/api/session/ses_1/event?after=1'));
    assert.equal(sse.headers.get('content-type'), 'text/event-stream');
    const reader = sse.body.getReader();
    const { value } = await reader.read();
    assert.ok(new TextDecoder().decode(value).includes('e2'));
    await reader.cancel();

    const missing = await handler(new Request('http://t/api/nope'));
    assert.equal(missing.status, 404);
  });
});

describe('HTTP 服务器、客户端与嵌入式客户端', () => {
  it('HTTP 服务器 + createClient 能调用 RPC 并流式收到事件', async () => {
    const router = new Router();
    const hub = new EventHub();
    router.register('echo', (params) => params);
    const server = await startHttpServer({ router, hub });
    const client = createClient({ baseUrl: server.baseUrl });
    const called = await client.call('echo', { hi: 1 });
    assert.deepEqual(called.result, { hi: 1 });

    const stream = await client.openStream({ sessionID: 'ses_9' });
    hub.publish('hello', { n: 1 }, 'ses_9');
    const event = await stream.waitFor((item) => item.type === 'hello');
    assert.equal(event.data.n, 1);
    stream.close();
    await server.close();
  });

  it('createEmbeddedClient 不经过网络，结果与 Router 直调一致', async () => {
    const router = new Router();
    const hub = new EventHub();
    router.register('health', () => ({ ok: true }));
    const embedded = createEmbeddedClient(router, hub);
    const result = await embedded.call('health', {});
    assert.deepEqual(result.result, { ok: true });
    assert.equal(embedded.networkRequests, 0);
  });
});