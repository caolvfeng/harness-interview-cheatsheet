// 第 24 章：Goal 评审循环（continue/done/paused 与无进展熔断）和 Schedule 定时触发的 lease 互斥。
import { createMiniOpenCode, SharedKv, ScheduleService, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '24_goal_schedule';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();

  // ---- 场景 A：continue → continue → done ----
  const sessionA = rt.store.create({ model: 'scripted/x' });
  rt.goals.set(sessionA.id, 'finish the release checklist');
  const verdicts = ['continue', 'continue', 'done'];
  const traceA = [];
  let tailA;
  for (let i = 0; i < 3; i += 1) {
    const verdict = rt.goals.onIdle(sessionA.id, () => verdicts[i]);
    traceA.push(verdict);
  }
  tailA = rt.goals.goals.get(sessionA.id);
  const roundsA = tailA.rounds;

  // ---- 场景 B：连续 continue 触发无进展熔断（3 轮）----
  const sessionB = rt.store.create({ model: 'scripted/x' });
  rt.goals.set(sessionB.id, 'make build green');
  const traceB = [];
  for (let i = 0; i < 3; i += 1) traceB.push(rt.goals.onIdle(sessionB.id, () => 'continue'));
  const goalB = rt.goals.goals.get(sessionB.id);

  // ---- 场景 C：noteProgress 重置无进展计数 ----
  const sessionC = rt.store.create({ model: 'scripted/x' });
  rt.goals.set(sessionC.id, 'refactor module');
  const traceC = [];
  traceC.push(rt.goals.onIdle(sessionC.id, () => 'continue')); // noProgress 1
  traceC.push(rt.goals.onIdle(sessionC.id, () => 'continue')); // noProgress 2
  rt.goals.noteProgress(sessionC.id); // 模型真的提交了进展
  traceC.push(rt.goals.onIdle(sessionC.id, () => 'continue')); // 重新计 1，不熔断
  traceC.push(rt.goals.onIdle(sessionC.id, () => 'done'));
  const goalC = rt.goals.goals.get(sessionC.id);

  // ---- 场景 D：两个进程共享 KV，同一时刻只有一个能触发同一条 schedule ----
  const kv = new SharedKv();
  const svcA = new ScheduleService({ owner: 'proc-A', kv, inbox: rt.inbox });
  const svcB = new ScheduleService({ owner: 'proc-B', kv, inbox: rt.inbox });
  const sessionD = rt.store.create({ model: 'scripted/x' });
  const recA = svcA.create({ sessionID: sessionD.id, everyMs: 60000, prompt: 'check deployment health', startAt: 1000 });
  const recB = svcB.create({ sessionID: sessionD.id, everyMs: 60000, prompt: 'check deployment health', startAt: 1000 });

  const tick1A = svcA.tick(1000);
  const tick1B = svcB.tick(1000); // lease 被 proc-A 持有（到 49000）
  const tick2B = svcB.tick(50000); // 60000 内 lease 已过期，round 2 还没到 A 的 nextAt（61000）
  const tick2A = svcA.tick(50000);
  const tick3A = svcA.tick(62000); // 新周期
  const queue = rt.inbox.pending(sessionD.id, 'all').map((item) => ({ text: item.text, delivery: item.delivery, source: item.source }));

  return {
    goalDone: { trace: traceA, rounds: roundsA, status: tailA.status, noProgress: tailA.noProgress },
    goalPausedNoProgress: { trace: traceB, rounds: goalB.rounds, status: goalB.status, noProgress: goalB.noProgress, sentinel: 'maxNoProgress=3 / maxRounds=50' },
    goalNoteProgress: { trace: traceC, status: goalC.status, noProgress: goalC.noProgress, rounds: goalC.rounds },
    scheduleLease: {
      scheduleIDs: [recA.id, recB.id],
      tick1A, tick1B, tick2B, tick2A, tick3A,
      deliveredToInbox: queue,
      leaseMap: { 'schedule:sch_001:lease': kv.get('schedule:sch_001:lease', 50000) },
      note: '真实实现里 lease 在 jobs/runs KV 上，owner=进程实例；tick 间隔 20s，lease=80% everyMs',
    },
    lesson: 'goal 在会话将 idle 时让隐藏 reviewer 判五选一；schedule 用 KV lease 防止多进程重复触发，触发结果以 queue 方式进 inbox 等空闲再投',
  };
}