// 前置课 0.3：事件流带游标（after），中途接入的客户端能补放漏掉的事件。
import { EventHub, Router, startHttpServer, createClient, resetIdCounter } from '../mini_opencode/index.ts';

export const name = 'prelude_sse_cursor';

export async function run() {
  resetIdCounter();
  const hub = new EventHub();
  const router = new Router();
  router.register('tick', ({ count }) => {
    for (let i = 1; i <= count; i += 1) hub.publish('tick', { i }, 'ses_demo');
    return { published: count };
  });

  const server = await startHttpServer({ router, hub });
  const client = createClient({ baseUrl: server.baseUrl });
  await client.call('tick', { count: 5 });

  const late = await client.openStream({ sessionID: 'ses_demo', after: 3 });
  await late.waitFor((event) => event.seq === 5);
  const replayed = late.events.map((event) => ({ seq: event.seq, i: event.data.i }));
  await late.close();
  await server.close();

  return {
    totalPublished: hub.seq,
    joinedAfter: 3,
    replayed,
    lesson: 'OpenCode 的会话事件流 GET /api/session/:id/event?after= 就是靠这个游标做到断线重连补齐',
  };
}