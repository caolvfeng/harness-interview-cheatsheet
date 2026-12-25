// 第 27 章：多前端——同一事件流分别渲染成 TUI 文本与 Web JSON；断线 after=n 补拉；实例级事件流看到 permission.asked。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '27_multi_frontend';

export function renderTui(event) {
  const { type, data } = event;
  if (type === 'session.user') return `[${event.seq}] user> ${String(data.text).split('\n')[0]}`;
  if (type === 'session.assistant') return `[${event.seq}] assistant> ${data.text || '(tool call)'}${data.toolCalls?.length ? ` → ${data.toolCalls.join(',')}` : ''}`;
  if (type === 'permission.asked') return `[${event.seq}] ? 需要确认：${data.action} ${data.resource}`;
  if (type === 'session.idle') return `[${event.seq}] (idle)`;
  return null;
}

export function renderWeb(event) {
  return { seq: event.seq, type: event.type, text: event.data?.text ?? event.data?.name ?? event.data?.resource ?? '' };
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: { '/project/a.txt': 'alpha' },
    shellHandlers: { 'echo hi': () => ({ stdout: 'hi\n', stderr: '', exitCode: 0 }) },
  });
  rt.registerProvider(new ScriptedProvider({
    id: 'main', models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] },
      { text: 'all done' },
      { toolCalls: [{ name: 'shell', input: { command: 'echo hi' } }] },
      { text: 'shell done' },
    ],
  }));
  rt.approval.responder = async () => { await sleep(3); return 'once'; };

  const client = rt.embedded();
  const session = rt.store.create({ model: 'scripted/x', permissionRules: [{ action: 'shell', resource: '*', effect: 'ask' }] });

  // 1) TUI 前端：订阅会话流
  const tuiStream = await client.openStream({ sessionID: session.id });
  // 2) Web 前端：订阅实例级流（所有会话 + 实例级权限事件）
  const webStream = await client.openStream({});

  await rt.runner.send(session.id, 'read a.txt');
  await rt.runner.send(session.id, 'say hi');
  await tuiStream.waitFor((event) => event.type === 'session.idle' && tuiStream.events.filter((e) => e.type === 'session.idle').length >= 2);
  await webStream.waitFor((event) => event.type === 'session.idle' && webStream.events.filter((e) => e.type === 'session.idle').length >= 2);

  // 3) 第二个 TUI 窗口重连：after=5 只补 5 之后的事件
  const late = await client.openStream({ sessionID: session.id, after: 5 });
  await late.waitFor(() => late.events.some((event) => event.type === 'session.idle' && late.events.filter((e) => e.type === 'session.idle').length >= 2));
  const lateSeqs = late.events.map((event) => event.seq);
  const originalAfter5 = tuiStream.events.filter((event) => event.seq > 5).map((event) => event.seq);

  const permissionAskedOnWeb = webStream.events.filter((event) => event.type === 'permission.asked').map((event) => `${event.seq}:${event.data.action}:${event.data.resource}`);
  const tuiLines = tuiStream.events.map(renderTui).filter(Boolean);
  const webPayload = webStream.events.filter((event) => event.sessionID === session.id).map(renderWeb);

  tuiStream.close();
  webStream.close();
  late.close();

  return {
    totalEvents: rt.hub.log.length,
    tuiRenderedLines: tuiLines,
    webRenderedCount: webPayload.length,
    webFirstThree: webPayload.slice(0, 3),
    reconnect: { requestedAfter: 5, lateSeqs, matchesOriginalTail: JSON.stringify(lateSeqs) === JSON.stringify(originalAfter5) },
    instanceStreamSawPermission: permissionAskedOnWeb,
    lesson: '事件总线让前端无状态：TUI/Web 只是同一 seq 流的两个渲染器；断线用 after 游标补齐；权限确认属于会话流，也出现在实例级流里',
  };
}