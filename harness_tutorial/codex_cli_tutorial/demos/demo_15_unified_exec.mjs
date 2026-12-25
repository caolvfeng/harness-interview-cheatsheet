// 第 15 章：Shell 与 Unified Exec——一次性/持久会话、超时、输出截断与写准入。
// 用最小学会：内置命令确定性执行、重定向过沙箱准入、超时退出码 124、头尾截断，以及会话内 cwd 共享。
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  VirtualFS,
} from '../mini_codex/index.ts';
import { VirtualShell, createShellHandler } from '../mini_codex/shell.ts';
import { ToolRouter } from '../mini_codex/tool_router.ts';

const WORKDIR = '/workspace';

function workspaceCheck(absPath) {
  return absPath.startsWith(WORKDIR) ? { allowed: true } : { allowed: false, reason: 'outside workspace' };
}

export const name = '15_unified_exec';

export async function run() {
  resetIdCounter();

  const fs = new VirtualFS({
    '/workspace/a.txt': 'alpha\nbeta',
    '/workspace/sub/deep.txt': 'deep',
  });
  const shell = new VirtualShell({
    fs,
    cwd: WORKDIR,
    timeoutMs: 1000,
    maxOutputChars: 80,
    checkWrite: workspaceCheck,
  });

  const ls = await shell.run('ls');
  const cat = await shell.run('cat a.txt');
  const writeOk = await shell.run('echo hi > out.txt');
  const writeDenied = await shell.run('echo leak > /etc/leak.txt');
  const timeout = await shell.run('sleep 5000');
  const longOutput = await shell.run(`echo '${'x'.repeat(160)}'`);

  // 持久会话：cd 在会话内生效，后续 pwd 共享同一 cwd；命令历史保留在会话状态里。
  const sessionA = await shell.run('cd sub', { sessionId: 's1' });
  const sessionPwd = await shell.run('pwd', { sessionId: 's1' });
  const sessionCat = await shell.run('cat deep.txt', { sessionId: 's1' });
  const sessionState = shell.sessions.get('s1');

  // 端到端：经 loop 调用 shell 工具，回传 command_execution item。
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const registry = new ToolRegistry();
  registry.register({ name: 'shell', description: 'run shell', kind: 'shell', inputSchema: { type: 'object', properties: { command: { type: 'string' } } } }, createShellHandler(shell));
  const router = new ToolRouter({ registry });
  const model = new ScriptedModel({
    id: 'scripted',
    models: ['codex-mini'],
    script: [
      { toolCalls: [{ name: 'shell', arguments: { command: 'cat a.txt' } }] },
      { text: 'shell done' },
    ],
  });
  models.register(model);
  const manager = new ThreadManager({ store, events, models, tools: registry, router });
  const thread = manager.startThread({ cwd: WORKDIR });
  const outcome = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'read a.txt via shell' }] });
  const execItems = store.items(thread.id).filter((item) => item.type === 'command_execution');

  return {
    shell: {
      ls: { output: ls.output, exitCode: ls.exitCode },
      cat: { output: cat.output, exitCode: cat.exitCode },
      writeOk: { exitCode: writeOk.exitCode, persisted: fs.exists('/workspace/out.txt'), out: fs.read('/workspace/out.txt') },
      writeDenied: { exitCode: writeDenied.exitCode, output: writeDenied.output, persisted: fs.exists('/etc/leak.txt') },
      timeout: { exitCode: timeout.exitCode, timedOut: timeout.timedOut, durationMs: timeout.durationMs, output: timeout.output },
      longOutput: { truncated: longOutput.truncated, length: longOutput.output.length, tail: longOutput.output.slice(-12) },
      session: {
        cdExit: sessionA.exitCode,
        pwd: sessionPwd.output,
        cat: sessionCat.output,
        history: sessionState?.commands,
        cwd: sessionState?.cwd,
      },
    },
    loop: {
      status: outcome.status,
      toolCalls: outcome.toolCalls,
      execItems: execItems.map((item) => ({ command: item.command, cwd: item.cwd, exitCode: item.exitCode, timedOut: item.timedOut, output: item.output })),
      execEvents: events.byType('exec_command_begin').length + events.byType('exec_command_end').length,
    },
    lesson: 'Unified Exec 把一次性命令和持久会话统一到同一套执行路径：超时按 Unix 惯例返回 124 并标记 timedOut，输出超长只保留头尾，重定向/删除等写操作一律先过沙箱准入，会话内 cwd 与历史在 sessionId 下共享',
  };
}
