// ThreadManager：线程的创建、提交、排队、中断、等待与 fork。
// 它保证两条不变量（与真实 codex 的 thread_manager.rs 一致）：
//   1. 同一线程同一时刻至多一个 turn 在跑（active turn）；
//   2. 运行中提交的新输入不报错、不丢弃，而是进入队列，当前轮结束后按提交顺序自动开下一轮。
// 对应真实 codex：codex-rs/core/src/thread_manager.rs、thread_manager/registry.rs、tasks/mod.rs（admission）。

import { clone, nextId, now } from './util.ts';
import { EventLog } from './protocol.ts';
import type { Op, UserInput } from './protocol.ts';
import { ThreadStore } from './thread.ts';
import type { Thread, Turn } from './thread.ts';
import type { CreateThreadOptions } from './thread.ts';
import { ProviderRegistry } from './model.ts';
import { ToolRegistry } from './tools.ts';
import { runTurn } from './loop.ts';
import type { TurnDeps, TurnResult, ContextBuilder, ToolRouterLike, HookRunnerLike, CompactorLike } from './loop.ts';
import type { ApprovalDecision } from './protocol.ts';

export interface ThreadManagerOptions {
  store: ThreadStore;
  events: EventLog;
  models: ProviderRegistry;
  tools: ToolRegistry;
  router?: ToolRouterLike;
  context?: ContextBuilder;
  hooks?: HookRunnerLike;
  compactor?: CompactorLike;
  // 手动压缩（Op::compact）的执行器：由 compact 模块注入
  compactRunner?: (thread: Thread, turn: Turn) => Promise<boolean>;
  toolContext?: TurnDeps['toolContext'];
  toolFilter?: TurnDeps['toolFilter'];
  maxIterations?: number;
  // 审批决定回传：由 approval 模块注入
  approvals?: { resolve(requestId: string, decision: ApprovalDecision): boolean };
  // 生命周期回调：rollout 记录器用它们落盘
  onThreadStart?: (thread: Thread) => void;
  onTurnFinish?: (thread: Thread, turn: Turn, result: TurnResult) => void;
}

export interface SubmitOutcome {
  op: string;
  threadId: string;
  turnId?: string;
  status?: 'completed' | 'aborted' | 'failed';
  iterations?: number;
  toolCalls?: number;
  finalText?: string;
  queued?: boolean;
  note?: string;
}

interface QueuedInput {
  items: UserInput[];
  resolve: (outcome: SubmitOutcome) => void;
}

export class ThreadManager {
  readonly store: ThreadStore;
  readonly events: EventLog;
  private options: ThreadManagerOptions;
  private running: Map<string, Promise<SubmitOutcome>> = new Map();
  private queued: Map<string, QueuedInput[]> = new Map();
  private aborted: Set<string> = new Set();
  private shutdownFlag = false;

  constructor(options: ThreadManagerOptions) {
    this.options = options;
    this.store = options.store;
    this.events = options.events;
  }

  startThread(options: CreateThreadOptions = {}): Thread {
    const thread = this.store.create(options);
    this.events.emit(thread.id, 'thread_started', { threadId: thread.id, cwd: thread.cwd, model: thread.model, approvalPolicy: thread.approvalPolicy, sandbox: thread.sandbox });
    this.options.onThreadStart?.(thread);
    return thread;
  }

  // 从已有对象登记线程（rollout 恢复用什么都不发，由调用方决定）。
  adoptThread(thread: Thread): Thread {
    return this.store.insert(thread);
  }

  get(threadId: string): Thread {
    return this.store.get(threadId);
  }

  isRunning(threadId: string): boolean {
    return this.running.has(threadId);
  }

  pendingInputs(threadId: string): number {
    return this.queued.get(threadId)?.length ?? 0;
  }

  // 统一的提交入口：把 Op 分派给对应处理逻辑。
  async submit(threadId: string, op: Op): Promise<SubmitOutcome> {
    const thread = this.store.get(threadId);
    if (this.shutdownFlag) return { op: op.type, threadId, note: 'manager is shut down' };

    if (op.type === 'user_input' || op.type === 'steer') {
      if (this.running.has(threadId)) {
        // 线程忙：入队并立刻返回一个「排队中」的凭据，真正完成时再兑现。
        return new Promise<SubmitOutcome>((resolve) => {
          const list = this.queued.get(threadId) ?? [];
          list.push({ items: op.items, resolve });
          this.queued.set(threadId, list);
          this.events.emit(threadId, 'item_started', { queued: true, queueLength: list.length, text: op.items.map((entry) => (entry.type === 'text' ? entry.text : '[image]')).join(' ') });
        });
      }
      return this.runChain(thread, op.items);
    }

    if (op.type === 'interrupt') {
      const turn = this.store.currentTurn(threadId);
      if (!turn) return { op: 'interrupt', threadId, note: 'no active turn' };
      this.aborted.add(turn.id);
      return { op: 'interrupt', threadId, turnId: turn.id, note: 'interrupt requested' };
    }

    if (op.type === 'compact') {
      if (this.running.has(threadId)) return { op: 'compact', threadId, note: 'thread busy; compact refused' };
      if (!this.options.compactRunner) return { op: 'compact', threadId, note: 'compaction not configured' };
      const turn = this.store.addTurn(threadId);
      this.events.emit(threadId, 'turn_started', { turnIndex: turn.index, manual: true }, turn.id);
      const compacted = await this.options.compactRunner(thread, turn);
      this.store.finishTurn(threadId, turn.id, 'completed');
      this.events.emit(threadId, 'turn_completed', { turnId: turn.id, status: 'completed', manual: true, compacted }, turn.id);
      this.events.emit(threadId, 'thread_idle', { threadId }, turn.id);
      return { op: 'compact', threadId, turnId: turn.id, status: 'completed', note: compacted ? 'compacted' : 'nothing to compact' };
    }

    if (op.type === 'approval_decision') {
      const resolved = this.options.approvals?.resolve(op.requestId, op.decision) ?? false;
      return { op: 'approval_decision', threadId, note: resolved ? `resolved ${op.requestId} as ${op.decision}` : `no pending approval ${op.requestId}` };
    }

    // shutdown
    this.shutdownFlag = true;
    for (const threadIdKey of this.running.keys()) {
      const active = this.store.currentTurn(threadIdKey);
      if (active) this.aborted.add(active.id);
    }
    return { op: 'shutdown', threadId, note: 'shutdown requested' };
  }

  async waitForIdle(threadId: string): Promise<void> {
    const running = this.running.get(threadId);
    if (running) await running.catch(() => undefined);
  }

  // fork：从某个线程切出一条新线程，历史原样继承但线程 id 是新的。
  // 真实 codex 的 fork 还会在 rollout 里写一条分叉记录，教学版把历史深拷贝进新线程。
  forkThread(threadId: string, options: { label?: string } = {}): Thread {
    const source = this.store.get(threadId);
    const copy = clone(source);
    copy.id = nextId('thr');
    copy.createdAt = now();
    copy.parentThreadId = source.id;
    copy.status = 'idle';
    if (options.label) copy.label = options.label;
    for (const turn of copy.turns) {
      turn.id = nextId('turn');
      for (const item of turn.items) item.turnId = turn.id;
    }
    this.store.insert(copy);
    this.events.emit(copy.id, 'thread_started', { threadId: copy.id, parentThreadId: source.id, cwd: copy.cwd, model: copy.model });
    return copy;
  }

  private async runChain(thread: Thread, items: UserInput[]): Promise<SubmitOutcome> {
    const chain = (async () => {
      let outcome = await this.runOne(thread, items);
      while (true) {
        const next = this.queued.get(thread.id)?.shift();
        if (!next) break;
        const nextOutcome = await this.runOne(thread, next.items);
        next.resolve(nextOutcome);
      }
      return outcome;
    })();
    this.running.set(thread.id, chain);
    try {
      return await chain;
    } finally {
      this.running.delete(thread.id);
    }
  }

  private async runOne(thread: Thread, items: UserInput[]): Promise<SubmitOutcome> {
    const turn = this.store.addTurn(thread.id);
    const deps: TurnDeps = {
      store: this.store,
      events: this.events,
      models: this.options.models,
      tools: this.options.tools,
      router: this.options.router,
      context: this.options.context,
      hooks: this.options.hooks,
      compactor: this.options.compactor,
      toolContext: this.options.toolContext,
      toolFilter: this.options.toolFilter,
      maxIterations: this.options.maxIterations,
      isAborted: (turnId) => this.aborted.has(turnId),
    };
    let result: TurnResult;
    try {
      result = await runTurn(deps, thread, turn, items);
    } catch (thrown) {
      const message = thrown instanceof Error ? thrown.message : String(thrown);
      this.store.finishTurn(thread.id, turn.id, 'failed', message);
      result = { threadId: thread.id, turnId: turn.id, status: 'failed', iterations: 0, toolCalls: 0, finalText: '', error: message };
    }
    this.aborted.delete(turn.id);
    this.options.onTurnFinish?.(thread, turn, result);
    const outcome: SubmitOutcome = {
      op: 'user_input',
      threadId: thread.id,
      turnId: result.turnId,
      status: result.status,
      iterations: result.iterations,
      toolCalls: result.toolCalls,
      finalText: result.finalText,
    };
    if (result.error) outcome.note = result.error;
    return outcome;
  }
}