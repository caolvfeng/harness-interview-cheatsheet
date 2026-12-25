// 第 17 章：审批流——permission.asked 事件、once/always/reject、always 保存模式、reject 连带挂起请求。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '17_ask_flow';

async function waitFor(check, timeoutMs = 2000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (check()) return true;
    await new Promise((resolve) => setTimeout(resolve, 1));
  }
  throw new Error('waitFor timeout');
}

export async function run() {
  resetIdCounter();

  // ---- 场景 A：第一次 ask 回 always，后续同前缀命令被 saved rule 直接放行 ----
  const rt = await createMiniOpenCode({
    shellHandlers: {
      'npm test': () => ({ stdout: 'ok 12 tests', stderr: '', exitCode: 0 }),
      'npm run build': () => ({ stdout: 'built', stderr: '', exitCode: 0 }),
    },
  });
  const rt2 = rt; // 保持引用清晰
  const session = rt2.store.create({ title: 'always', model: 'scripted/x', permissionRules: [{ action: 'shell', resource: '*', effect: 'ask' }] });
  rt2.approval.responder = async (request) => {
    if (request.action === 'shell' && request.resource.startsWith('npm ')) return 'always';
    return 'once';
  };
  rt2.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'shell', input: { command: 'npm test' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'npm run build' } }] },
      { text: 'both commands ran' },
    ],
  }));
  await rt2.runner.send(session.id, 'run tests and build');

  const alwaysResults = rt2.store.get(session.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => ({ name: p.name, isError: Boolean(p.isError), output: p.output }));

  // ---- 场景 B：reject 会取消该会话所有挂起请求，并把用户消息作为反馈 ----
  const rtB = await createMiniOpenCode();
  rtB.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'shell', input: { command: 'rm -rf build' } }] },
      { text: 'stopped after rejection' },
    ],
  }));
  const sessionB = rtB.store.create({ title: 'reject', model: 'scripted/x', permissionRules: [{ action: 'shell', resource: '*', effect: 'ask' }] });
  const running = rtB.runner.send(sessionB.id, 'clean build dir');
  await waitFor(() => rtB.approval.requests.some((item) => item.status === 'pending'));
  const pendingID = rtB.approval.requests.find((item) => item.status === 'pending').id;
  rtB.approval.reply(pendingID, 'reject', '不要删除 build 目录');
  await running;
  const rejectResult = rtB.store.get(sessionB.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => ({ isError: Boolean(p.isError), output: p.output }))[0];
  const rejectEvent = rtB.hub.log.find((event) => event.type === 'permission.rejected');

  return {
    always: {
      requested: rt.approval.requests.map((request) => ({ action: request.action, resource: request.resource, status: request.status })),
      savedPatterns: rt.approval.saved,
      toolResults: alwaysResults,
      secondCallAutoAllowed: alwaysResults.every((result) => result.isError === false) && rt.approval.requests.length === 1,
    },
    reject: {
      result: rejectResult,
      event: rejectEvent ? { type: rejectEvent.type, message: rejectEvent.data.message } : null,
      requestStatus: rtB.approval.requests[0].status,
    },
    lesson: 'ask 会发 permission.asked 给客户端；always 存成规则（shell 存命令前缀 + *）；reject 让该会话挂起请求一起失败并回传用户反馈',
  };
}