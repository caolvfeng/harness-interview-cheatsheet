// 协议层：所有外部调用者（TUI、app-server、exec 无头、SDK）与内核之间只通过两类消息对话——
// 提交给线程的 Op（操作），和线程向外广播的 EventMsg（事件）。
// 对应真实 codex：codex-rs/protocol/src/protocol.rs（Op / EventMsg）。

import { nextId, now } from './util.ts';

export type UserInput =
  | { type: 'text'; text: string }
  | { type: 'image'; url: string };

// Op = 外部世界「请求内核做什么」。真实 codex 的 Op 有几十个变体；
// 教学版只保留主线六个，其余（realtime、动态工具替换等）只做口头介绍。
export type Op =
  | { type: 'user_input'; items: UserInput[] }
  | { type: 'interrupt' }
  | { type: 'compact' }
  | { type: 'approval_decision'; requestId: string; decision: ApprovalDecision }
  | { type: 'steer'; items: UserInput[] }
  | { type: 'shutdown' };

export type ApprovalDecision = 'approved' | 'approved_for_session' | 'denied' | 'abort';

// EventMsg 的类型集合。真实 codex 用 Rust enum + serde tag，教学版用字符串字面量联合。
export type EventType =
  | 'thread_started'
  | 'turn_started'
  | 'turn_completed'
  | 'turn_aborted'
  | 'item_started'
  | 'item_completed'
  | 'agent_message_delta'
  | 'agent_reasoning_delta'
  | 'exec_command_begin'
  | 'exec_command_end'
  | 'patch_apply_begin'
  | 'patch_apply_end'
  | 'mcp_tool_call_begin'
  | 'mcp_tool_call_end'
  | 'token_count'
  | 'context_compacted'
  | 'approval_requested'
  | 'error'
  | 'thread_idle';

export interface EventMsg {
  seq: number;
  threadId: string;
  turnId?: string;
  type: EventType;
  data: Record<string, unknown>;
  ts: string;
}

// 每个线程一条 FIFO 提交队列：同一线程的 Op 严格按提交顺序处理，
// 这是「同一线程同一时刻只有一个 turn 在跑」的协议级保证。
export class SubmissionQueue {
  readonly threadId: string;
  private items: Op[] = [];

  constructor(threadId: string) {
    this.threadId = threadId;
  }

  submit(op: Op): number {
    this.items.push(op);
    return this.items.length;
  }

  // 取出并清空当前所有挂起项（真实实现用 mpsc channel，这里用数组模拟）。
  drain(): Op[] {
    const taken = this.items;
    this.items = [];
    return taken;
  }

  peek(): Op | undefined {
    return this.items[0];
  }

  size(): number {
    return this.items.length;
  }
}

// 事件日志：只追加、全局单增 seq。多前端从各自游标读取，就能看到同一份真相。
export class EventLog {
  log: EventMsg[] = [];
  private listeners: Array<(event: EventMsg) => void> = [];
  private seq = 0;

  emit(threadId: string, type: EventType, data: Record<string, unknown> = {}, turnId?: string): EventMsg {
    this.seq += 1;
    const event: EventMsg = { seq: this.seq, threadId, type, data, ts: now() };
    if (turnId) event.turnId = turnId;
    this.log.push(event);
    for (const listener of this.listeners) listener(event);
    return event;
  }

  // 游标回放：返回 seq 大于 afterSeq 的事件；可选按 threadId 过滤。
  since(afterSeq: number, threadId?: string): EventMsg[] {
    return this.log.filter((event) => event.seq > afterSeq && (threadId === undefined || event.threadId === threadId));
  }

  subscribe(listener: (event: EventMsg) => void): () => void {
    this.listeners.push(listener);
    return () => {
      this.listeners = this.listeners.filter((item) => item !== listener);
    };
  }

  byType(type: EventType, threadId?: string): EventMsg[] {
    return this.log.filter((event) => event.type === type && (threadId === undefined || event.threadId === threadId));
  }

  lastSeq(): number {
    return this.seq;
  }
}

// 用户输入的小工具：把纯文本包装成 UserInput 数组。
export function textInput(text: string): UserInput[] {
  return [{ type: 'text', text }];
}

// 生成一次审批请求的 id（与 ApprovalService 配合使用）。
export function nextApprovalId(): string {
  return nextId('apr', 3);
}