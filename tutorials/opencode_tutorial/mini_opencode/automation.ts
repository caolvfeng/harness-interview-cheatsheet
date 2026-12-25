// Goals 与 Schedules：目标评审循环（idle hook）与定时触发（带 lease 互斥）。
// 对应真实仓库 plugin/goal.ts、tool/plugin/schedule.ts、schedule.ts。
import type { InboxService } from './session.ts';

export type GoalVerdict = 'done' | 'continue' | 'blocked' | 'paused' | 'wait';

export interface Goal {
  sessionID: string;
  objective: string;
  status: 'active' | 'done' | 'paused' | 'blocked';
  rounds: number;
  noProgress: number;
  history: GoalVerdict[];
}

export class GoalService {
  goals = new Map<string, Goal>();
  maxRounds = 50;
  maxNoProgress = 3;

  set(sessionID: string, objective: string): Goal {
    const goal: Goal = { sessionID, objective, status: 'active', rounds: 0, noProgress: 0, history: [] };
    this.goals.set(sessionID, goal);
    return goal;
  }

  pause(sessionID: string): void {
    const goal = this.goals.get(sessionID);
    if (goal) goal.status = 'paused';
  }

  // 会话将 idle 时执行：真实实现跑一个隐藏 reviewer（judge.txt）给出五种判决之一。
  onIdle(sessionID: string, reviewer: (goal: Goal) => GoalVerdict): GoalVerdict {
    const goal = this.goals.get(sessionID);
    if (!goal || goal.status !== 'active') return 'wait';
    goal.rounds += 1;
    const verdict = reviewer(goal);
    goal.history.push(verdict);
    if (verdict === 'continue') {
      goal.noProgress += 1;
      if (goal.rounds >= this.maxRounds) {
        goal.status = 'paused';
        return 'paused';
      }
      if (goal.noProgress >= this.maxNoProgress) {
        goal.status = 'paused';
        return 'paused';
      }
      return 'continue';
    }
    if (verdict === 'done') goal.status = 'done';
    else if (verdict === 'paused') goal.status = 'paused';
    else if (verdict === 'blocked') goal.status = 'blocked';
    return verdict;
  }

  noteProgress(sessionID: string): void {
    const goal = this.goals.get(sessionID);
    if (goal) goal.noProgress = 0;
  }
}

export class SharedKv {
  map = new Map<string, { value: any; expiresAt: number }>();
  get(key: string, nowMs: number): any {
    const entry = this.map.get(key);
    if (!entry || entry.expiresAt <= nowMs) return undefined;
    return entry.value;
  }
  set(key: string, value: any, expiresAt: number): void {
    this.map.set(key, { value, expiresAt });
  }
}

export interface ScheduleRecord {
  id: string;
  sessionID: string;
  prompt: string;
  everyMs: number;
  nextAt: number;
  lastFiredAt?: number;
  fired: number;
}

// 调度循环在服务进程里跑；KV 里的 lease 保证只有一个进程真正触发。
export class ScheduleService {
  owner: string;
  kv: SharedKv;
  inbox: InboxService;
  schedules: ScheduleRecord[] = [];
  counter = 0;

  constructor(options: { owner: string; kv: SharedKv; inbox: InboxService }) {
    this.owner = options.owner;
    this.kv = options.kv;
    this.inbox = options.inbox;
  }

  create(input: { sessionID: string; everyMs: number; prompt: string; startAt?: number }): ScheduleRecord {
    this.counter += 1;
    const record: ScheduleRecord = {
      id: `sch_${String(this.counter).padStart(3, '0')}`,
      sessionID: input.sessionID,
      prompt: input.prompt,
      everyMs: input.everyMs,
      nextAt: input.startAt ?? 0,
      fired: 0,
    };
    this.schedules.push(record);
    return record;
  }

  tick(nowMs: number): { fired: string[]; skipped: string[] } {
    const fired: string[] = [];
    const skipped: string[] = [];
    for (const schedule of this.schedules) {
      if (nowMs < schedule.nextAt) continue;
      const leaseKey = `schedule:${schedule.id}:lease`;
      const holder = this.kv.get(leaseKey, nowMs);
      if (holder !== undefined) {
        skipped.push(`${schedule.id}:${holder}`);
        continue;
      }
      // 拿到 lease：只有当前 owner 能触发；lease 时长取间隔的 80%。
      this.kv.set(leaseKey, this.owner, nowMs + Math.max(1, Math.floor(schedule.everyMs * 0.8)));
      this.inbox.add({ sessionID: schedule.sessionID, text: schedule.prompt, delivery: 'queue', source: `schedule:${schedule.id}` });
      schedule.lastFiredAt = nowMs;
      schedule.nextAt = nowMs + schedule.everyMs;
      schedule.fired += 1;
      fired.push(schedule.id);
    }
    return { fired, skipped };
  }
}