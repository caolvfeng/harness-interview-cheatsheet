// Rollout：会话轨迹的 JSONL 持久化、恢复（replay）与分叉（fork）。
// 对应真实 codex：
//   - codex-rs/rollout/src/recorder.rs（RolloutRecorder：逐条追加 .jsonl）
//   - codex-rs/rollout/src/lib.rs（parse_rollout_line / decode_rollout_line：坏行容错解码）
//   - codex-rs/core/src/rollout/*（从 rollout 重建会话历史）
// 教学版把真实实现里的后台 writer task、压缩、图片信封、state_db 全部省略，
// 只保留「一条记录一行 JSON、追加写、可重放、可容错」这条主线。

import { appendFileSync, existsSync, mkdirSync, readFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { clone, nextId, now } from './util.ts';
import type { EventMsg } from './protocol.ts';
import type { Item, Thread, Turn } from './thread.ts';

// 一条 rollout 记录：type 决定其余字段的语义。宽松索引签名与真实 serde tagged enum 对应。
export interface RolloutLine {
  type: 'session_meta' | 'turn' | 'item' | 'event' | 'compaction';
  ts: string;
  [key: string]: unknown;
}

// 记录器：每个活跃线程一个实例，把轨迹同步追加到真实 JSONL 文件。
// 真实 codex 由后台 task 批量落盘并带 writer lock；教学版直接 appendFileSync，
// 便于 demo 在临时目录里跑完即删、也便于测试逐行断言。
export class RolloutRecorder {
  readonly lines: RolloutLine[] = [];
  readonly path: string;
  private thread: Thread;

  constructor(options: { path: string; thread: Thread }) {
    this.path = options.path;
    this.thread = options.thread;
    // 确保父目录存在：demo 传 outputs/ 下的临时路径，避免 ENOENT。
    mkdirSync(dirname(this.path), { recursive: true });
  }

  // 第 1 行：会话元数据。恢复线程时这些字段用来重建 Thread 的身份与环境配置。
  recordSessionMeta(): void {
    const meta: Record<string, unknown> = {
      threadId: this.thread.id,
      cwd: this.thread.cwd,
      model: this.thread.model,
      approvalPolicy: this.thread.approvalPolicy,
      sandbox: this.thread.sandbox,
    };
    if (this.thread.parentThreadId) meta.parentThreadId = this.thread.parentThreadId;
    if (this.thread.label) meta.label = this.thread.label;
    this.write({ type: 'session_meta', ...meta });
  }

  recordTurnStart(turn: Turn): void {
    this.write({
      type: 'turn',
      phase: 'start',
      turnId: turn.id,
      index: turn.index,
      status: turn.status,
    });
  }

  recordTurnEnd(turn: Turn): void {
    this.write({
      type: 'turn',
      phase: 'end',
      turnId: turn.id,
      index: turn.index,
      status: turn.status,
      completedAt: turn.completedAt,
      error: turn.error,
      tokenUsage: turn.tokenUsage,
    });
  }

  recordItem(item: Item): void {
    this.write({ type: 'item', turnId: item.turnId, item: clone(item) });
  }

  recordEvent(event: EventMsg): void {
    this.write({ type: 'event', turnId: event.turnId, event: clone(event) });
  }

  recordCompaction(info: { replacedCount: number; summaryChars: number }): void {
    this.write({ type: 'compaction', replacedCount: info.replacedCount, summaryChars: info.summaryChars });
  }

  // 真实实现里 close 会 flush 后台 writer 并释放锁；教学版没有缓冲，close 仅保留接口。
  close(): void {}

  private write(line: RolloutLine): void {
    const entry: RolloutLine = { ts: now(), ...line };
    this.lines.push(entry);
    appendFileSync(this.path, JSON.stringify(entry) + '\n', 'utf8');
  }

  // 逐行读取 JSONL：坏行（截断、手写坏 JSON）跳过并计数，而不是整份文件失败。
  // 这是真实 codex reverse_jsonl_scanner / decode 容错思路的教学版：轨迹文件可能被人工改过。
  static read(path: string): { lines: RolloutLine[]; badLines: number } {
    const lines: RolloutLine[] = [];
    let badLines = 0;
    if (!existsSync(path)) return { lines, badLines };
    const raw = readFileSync(path, 'utf8');
    for (const text of raw.split('\n')) {
      if (text.trim() === '') continue;
      try {
        lines.push(JSON.parse(text) as RolloutLine);
      } catch {
        badLines += 1;
      }
    }
    return { lines, badLines };
  }

  static replayFile(path: string): { thread: Thread; events: EventMsg[]; badLines: number } {
    const { lines, badLines } = RolloutRecorder.read(path);
    return replayRollout(lines, badLines);
  }
}

// 由 session_meta + turn/item 记录重建 Thread：turn 的 status、items、tokenUsage 全部恢复。
export function threadFromRollout(lines: RolloutLine[]): Thread {
  const meta = lines.find((line) => line.type === 'session_meta');
  if (!meta) throw new Error('rollout has no session_meta line');

  const thread: Thread = {
    id: String(meta.threadId),
    createdAt: String(meta.ts),
    cwd: String(meta.cwd ?? '/workspace'),
    model: String(meta.model ?? 'codex-mini'),
    approvalPolicy: String(meta.approvalPolicy ?? 'on-request'),
    sandbox: String(meta.sandbox ?? 'workspace-write'),
    status: 'idle',
    turns: [],
  };
  if (meta.parentThreadId) thread.parentThreadId = String(meta.parentThreadId);
  if (meta.label) thread.label = String(meta.label);

  const turnById = new Map<string, Turn>();
  for (const line of lines) {
    if (line.type === 'turn') {
      if (line.phase === 'start') {
        const turn: Turn = {
          id: String(line.turnId),
          index: Number(line.index ?? thread.turns.length + 1),
          status: 'in_progress',
          items: [],
          tokenUsage: { inputTokens: 0, outputTokens: 0, totalTokens: 0 },
          startedAt: String(line.ts),
        };
        thread.turns.push(turn);
        turnById.set(turn.id, turn);
      } else {
        const turn = turnById.get(String(line.turnId));
        if (turn) {
          turn.status = (line.status as Turn['status']) ?? turn.status;
          if (line.completedAt) turn.completedAt = String(line.completedAt);
          if (line.error) turn.error = String(line.error);
          if (line.tokenUsage) turn.tokenUsage = clone(line.tokenUsage) as Turn['tokenUsage'];
        }
      }
    } else if (line.type === 'item') {
      const item = clone(line.item) as Item;
      const turn = turnById.get(item.turnId) ?? thread.turns[thread.turns.length - 1];
      if (turn) turn.items.push(item);
    }
  }
  return thread;
}

// 从 JSONL 记录重建 Thread，并把 event 记录还原成事件数组（供 UI / 回放对照）。
export function replayRollout(
  lines: RolloutLine[],
  badLines = 0,
): { thread: Thread; events: EventMsg[]; badLines: number } {
  const thread = threadFromRollout(lines);
  const events: EventMsg[] = [];
  for (const line of lines) {
    if (line.type === 'event') events.push(clone(line.event) as EventMsg);
  }
  return { thread, events, badLines };
}

// 分叉：历史原样复制到新线程，新线程 id，parentThreadId 指向原线程，turn id 重新生成；
// item 内容保持不变，只把 turnId 指到新 turn。真实 codex 的 fork 还会在 rollout 写分叉记录。
export function forkFromRollout(
  lines: RolloutLine[],
  options: { newThreadId: string; label?: string },
): Thread {
  const source = threadFromRollout(lines);
  const copy = clone(source);
  copy.id = options.newThreadId;
  copy.createdAt = now();
  copy.parentThreadId = source.id;
  copy.status = 'idle';
  if (options.label) copy.label = options.label;
  for (const turn of copy.turns) {
    const newTurnId = nextId('turn');
    for (const item of turn.items) item.turnId = newTurnId;
    turn.id = newTurnId;
  }
  return copy;
}

export interface RolloutCallbacks {
  onThreadStart: (thread: Thread) => void;
  onTurnFinish: (thread: Thread, turn: Turn, result: { finalText: string }) => void;
  recorderFor: (threadId: string) => RolloutRecorder | undefined;
  files: () => string[];
}

// 给 ThreadManager 准备生命周期回调：每个线程一个 <threadId>.jsonl。
// 注意：ThreadManager 构造后不能再替换 options 回调，所以调用方必须在
// `new ThreadManager({ ...options, onThreadStart: hooks.onThreadStart, onTurnFinish: hooks.onTurnFinish })`
// 时传入这里返回的 hooks，再用 hooks.recorderFor(threadId) 拿记录器。
export function createRolloutCallbacks(dir: string): RolloutCallbacks {
  const recorders = new Map<string, RolloutRecorder>();
  const recordedItems = new Map<string, Set<string>>();

  function onThreadStart(thread: Thread): void {
    const recorder = new RolloutRecorder({ path: `${dir}/${thread.id}.jsonl`, thread });
    recorder.recordSessionMeta();
    recorders.set(thread.id, recorder);
    recordedItems.set(thread.id, new Set());
  }

  function onTurnFinish(thread: Thread, turn: Turn): void {
    const recorder = recorders.get(thread.id);
    if (!recorder) return;
    recorder.recordTurnStart(turn);
    const seen = recordedItems.get(thread.id);
    for (const item of turn.items) {
      if (seen && !seen.has(item.id)) {
        recorder.recordItem(item);
        seen.add(item.id);
      }
    }
    recorder.recordTurnEnd(turn);
  }

  return {
    onThreadStart,
    onTurnFinish,
    recorderFor: (threadId) => recorders.get(threadId),
    files: () => [...recorders.keys()].sort().map((id) => `${dir}/${id}.jsonl`),
  };
}

// 保留 attachRollout 名称的包装：内部就是 createRolloutCallbacks，返回 hooks 与检索入口。
export function attachRollout(
  _manager: unknown,
  dir: string,
): { hooks: RolloutCallbacks; recorderFor: RolloutCallbacks['recorderFor']; files: RolloutCallbacks['files'] } {
  const hooks = createRolloutCallbacks(dir);
  return { hooks, recorderFor: hooks.recorderFor, files: hooks.files };
}
