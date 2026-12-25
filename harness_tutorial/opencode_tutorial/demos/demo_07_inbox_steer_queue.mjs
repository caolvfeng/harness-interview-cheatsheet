// 第 7 章：inbox 的两种交付语义——steer 在 step 边界切入，queue 等空闲。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '07_inbox_steer_queue';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });
  // delayMs 让第一个 step 的模型请求“悬在半空”，我们才有机会在 drain 运行中再投输入
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    delayMs: 15,
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] },
      { text: 'first drain body' },
      { text: 'answered after steer and queue' },
    ],
  }));

  const session = rt.store.create({ title: 'inbox', model: 'scripted/x' });
  const first = rt.runner.prompt(session.id, 'initial task');
  const firstResult = await first;

  // 此时 drain 正在等模型返回，我们投两条输入
  const steer = await rt.runner.prompt(session.id, 'steer: change direction now', { delivery: 'steer' });
  const queue = await rt.runner.prompt(session.id, 'queue: do this when idle', { delivery: 'queue' });

  const result = await firstResult.done;

  const userEvents = rt.hub.log
    .filter((event) => event.type === 'session.user')
    .map((event) => ({ text: event.data.text, delivery: event.data.delivery, phase: event.data.phase, atStep: event.data.step }));

  const messages = rt.store.get(session.id).messages.map((message) => ({
    role: message.role,
    text: message.parts.filter((part) => part.type === 'text').map((part) => part.text).join(''),
  }));

  return {
    queuedWhileRunning: { steer: steer.queued, queue: queue.queued },
    drainResult: result,
    userEvents,
    messages,
    lesson: 'steer 在下一个 step 开始前变成用户消息；queue 只有在 drain 即将结束时才被投递并开启新一轮',
  };
}