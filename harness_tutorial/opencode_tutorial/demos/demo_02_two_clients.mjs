// 第 2 章：一台服务器，两个客户端同时 attach；断线后用游标补齐。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '02_two_clients';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/README.md': '# x' } });
  rt.registerProvider(new ScriptedProvider({ id: 'main', models: ['scripted/x'], script: [{ text: 'two clients see me' }] }));
  const server = await rt.listen();

  const session = rt.store.create({ title: 'shared', model: 'scripted/x' });
  // 两个“前端”：一个像 TUI（只看事件类型），一个像 Web（看完整数据）
  const { createClient } = await import('../mini_opencode/index.ts');
  const clientA = createClient({ baseUrl: server.baseUrl });
  const clientB = createClient({ baseUrl: server.baseUrl });
  const streamA = await clientA.openStream({ after: 0 });
  const streamB = await clientB.openStream({ after: 0 });

  await clientA.call('session.prompt', { sessionID: session.id, text: 'hi' });
  await streamA.waitFor((e) => e.type === 'session.idle');
  await streamB.waitFor((e) => e.type === 'session.idle');

  const seqA = streamA.events.map((e) => e.seq);
  const seqB = streamB.events.map((e) => e.seq);
  const typesA = streamA.events.map((e) => e.type);

  // 第三个客户端中途接入：只用游标 after=3 重放
  const reconnecting = await clientB.openStream({ sessionID: session.id, after: 3 });
  await reconnecting.waitFor((e) => e.type === 'session.idle');
  const replayedSeqs = reconnecting.events.map((e) => e.seq);

  await streamA.close();
  await streamB.close();
  await reconnecting.close();
  await server.close();

  return {
    clientACount: seqA.length,
    clientBCount: seqB.length,
    sameSequence: JSON.stringify(seqA) === JSON.stringify(seqB),
    eventTypes: typesA,
    reconnectingAfter3: replayedSeqs,
    lesson: '所有前端共享同一串事件；会话级流可回放，实例级流（/api/event）负责全局通知',
    portIsEphemeral: true,
  };
}