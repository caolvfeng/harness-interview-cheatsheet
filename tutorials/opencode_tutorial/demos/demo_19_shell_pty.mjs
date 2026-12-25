// 第 19 章：shell hook 改命令/超时、超时终止、工具内 ctx.ask()、PTY 逐行会话。
import { createMiniOpenCode, ScriptedProvider, PtySession, installPlugin, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '19_shell_pty';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: { '/project/a.txt': 'alpha' },
    shellHandlers: {
      'npm test': () => ({ stdout: '12 passing', stderr: '', exitCode: 0 }),
    },
  });

  // shell.create.before：把 'test' 改写成 'npm test'，并收紧超时
  const hookSeen = [];
  installPlugin(rt.hooks, {
    id: 'shell-policy',
    setup(ctx) {
      ctx.on('shell', 'create.before', (payload) => {
        if (payload.command === 'test') payload.command = 'npm test';
        payload.timeoutMs = Math.min(payload.timeoutMs ?? 5000, 120);
        hookSeen.push({ command: payload.command, timeoutMs: payload.timeoutMs });
      });
    },
  });

  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'shell', input: { command: 'test' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'sleep 5000', timeoutMs: 50 } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'rm -rf /' } }] },
      { text: 'shell demos done' },
    ],
  }));
  const session = rt.store.create({ model: 'scripted/x' });
  await rt.runner.send(session.id, 'run shell cases');

  const shellResults = rt.store.get(session.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => ({ isError: Boolean(p.isError), output: p.output.split('\n')[0] }));

  // 工具上下文里的 ask()：bash 这类工具自己决定什么时候二次确认
  const ctx = rt.runner.toolContext(session.id, 'call_manual', 'build', 'scripted/x');
  rt.approval.responder = async () => 'once';
  const asked = await ctx.ask('shell', 'npm test', { command: 'npm test' });

  // PTY：逐行输入、保留 transcript，和一次性命令是两种形态
  const pty = new PtySession(rt.fs);
  await pty.write('pwd');
  await pty.write('echo hello pty');
  await pty.write('ls');
  await pty.write('cat a.txt');
  await pty.write('badcmd');

  return {
    shellResults,
    hookRewrites: hookSeen.slice(0, 2),
    timeoutObserved: hookSeen.some((item) => item.timeoutMs === 120),
    ctxAsk: { allowed: asked.allowed, approvalRequests: rt.approval.requests.length },
    ptyTranscript: pty.transcript().split('\n'),
    lesson: 'shell hook 在命令进入执行器前改 cwd/超时/环境；工具内部的 ask() 与管线级审批共用同一套 ApprovalService',
  };
}