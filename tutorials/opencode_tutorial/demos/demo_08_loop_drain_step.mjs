// 第 8 章：drain / step 循环、step limit，以及 admitted ≠ completed 的崩溃恢复。
import { rmSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '08_loop_drain_step';

export async function run() {
  resetIdCounter();
  const here = dirname(fileURLToPath(import.meta.url));

  // (a) 正常两个 step：工具调用 → 工具结果 → 最终回答
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] },
      { text: 'normal finish' },
    ],
  }));
  const normal = rt.store.create({ model: 'scripted/x' });
  const normalResult = await rt.runner.send(normal.id, 'read a.txt');

  // (b) step limit：模型每轮都调工具，最多 2 个 step 后强制停止
  const rt2 = await createMiniOpenCode({ maxSteps: 2 });
  rt2.registerProvider(new ScriptedProvider({
    id: 'loop',
    models: ['scripted/loop'],
    script: [
      { toolCalls: [{ name: 'shell', input: { command: 'echo 1' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'echo 2' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'echo 3' } }] },
    ],
  }));
  const looping = rt2.store.create({ model: 'scripted/loop' });
  const limitResult = await rt2.runner.send(looping.id, 'loop forever');
  const stepLimitEvents = rt2.hub.log.filter((event) => event.type === 'session.step_limit').length;

  // (c) 崩溃恢复：第一次进程在 provider 处抛错，admitted 输入停在 delivered；新进程从日志续跑
  const journalFile = join(here, '..', 'outputs', 'journal_demo08.json');
  if (existsSync(journalFile)) rmSync(journalFile);

  const rt3 = await createMiniOpenCode({ journalFile, model: 'scripted/x' });
  const crashing = new ScriptedProvider({ id: 'crash', models: ['scripted/x'], script: [{ text: 'never' }] });
  crashing.crashAt = [0];
  rt3.registerProvider(crashing);
  const crashSession = rt3.store.create({ model: 'scripted/x' });
  let crashError = '';
  try {
    await rt3.runner.send(crashSession.id, 'finish this after restart');
  } catch (error) {
    crashError = error.message;
  }
  const journalAfterCrash = rt3.journal.pending().map((item) => ({ state: item.state, text: item.text }));

  const rt4 = await createMiniOpenCode({ journalFile, model: 'scripted/x' });
  rt4.registerProvider(new ScriptedProvider({ id: 'recovered', models: ['scripted/x'], script: [{ text: 'recovered and finished' }] }));
  const recovered = await rt4.runner.recover();
  const recoveredSession = [...rt4.store.sessions.values()].find((session) => session.parentID === undefined);
  const recoveredRoles = recoveredSession.messages.map((message) => message.role);
  const recoveredText = recoveredSession.messages.filter((message) => message.role === 'assistant').flatMap((message) => message.parts).filter((part) => part.type === 'text').map((part) => part.text).join('');
  const journalAfterRecover = rt4.journal.pending();
  if (existsSync(journalFile)) rmSync(journalFile);

  return {
    normal: { finish: normalResult.finish, steps: normalResult.steps, toolCalls: normalResult.toolCalls },
    stepLimit: {
      finish: limitResult.finish,
      steps: limitResult.steps,
      stepLimitEvents,
    },
    crash: {
      error: crashError,
      journalAfterCrash,
      recoveredSessions: recovered.resumed,
      recoveredRoles,
      recoveredText,
      pendingAfterRecover: journalAfterRecover.length,
    },
    lesson: 'admission 先把输入落盘并唤醒执行；进程挂了，新进程能从 journal 里的 delivered/admitted 记录继续，而不是从头再来',
  };
}