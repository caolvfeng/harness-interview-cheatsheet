// TUI 投影：把事件日志「投影」成聊天视图的条目列表。
// 对应真实 codex：
//   - codex-rs/tui/src/app_server_session.rs（会话层：连接 app-server、分发通知）
//   - codex-rs/tui/src/chatwidget/protocol.rs（通知分派：TurnStarted / TurnCompleted /
//     ItemStarted / ItemCompleted / AgentMessageDelta 各自落到聊天状态）
//   - codex-rs/tui/src/chatwidget/transcript.rs（会话与活动单元格记账：流式助手消息的
//     active_streamed_agent_message 在 delta 累积、item 落地后收尾）
//   - codex-rs/tui/src/chatwidget/status_state.rs（Working / 空闲等紧凑运行状态）
//
// 教学版把「事件流 → 视图状态」的投影收敛成一个纯函数式类：cursor 是事件日志的消费
// 游标，entries 是当前视图；多前端各自持有自己的投影，互不干扰，重连时用 syncFrom
// 从某个 seq 之后重放即可。

import { EventLog } from './protocol.ts';
import type { EventMsg } from './protocol.ts';

export type EntryKind = 'user' | 'assistant' | 'tool' | 'reasoning' | 'system' | 'error';

export interface TranscriptEntry {
  seq: number;
  kind: EntryKind;
  text: string;
  meta?: Record<string, unknown>;
}

// 工具条目摘要：命令执行 → `$ cmd → exit N`；补丁 → `patched N files: ...`；MCP → `mcp <tool> ok`。
function toolLine(item: Record<string, unknown> | undefined): string | undefined {
  if (!item) return undefined;
  const kind = String(item.type ?? '');
  if (kind === 'command_execution') {
    const command = String(item.command ?? '');
    const exitCode = typeof item.exitCode === 'number' ? item.exitCode : 1;
    return `$ ${command} → exit ${exitCode}`;
  }
  if (kind === 'file_change') {
    const changes = Array.isArray(item.changes) ? item.changes : [];
    const paths = changes.map((change) => String((change as { path?: string }).path ?? '')).filter(Boolean).join(', ');
    return `patched ${changes.length} files: ${paths}`;
  }
  if (kind === 'mcp_tool_call') {
    return `mcp ${String(item.toolName ?? 'tool')} ok`;
  }
  return undefined;
}

export class TranscriptProjection {
  readonly events: EventLog;
  readonly threadId?: string;
  cursor: number;
  entries: TranscriptEntry[] = [];
  pendingApproval?: { requestId: string; kind: string; summary: string };
  tokenUsage: { inputTokens: number; outputTokens: number; totalTokens: number } = {
    inputTokens: 0,
    outputTokens: 0,
    totalTokens: 0,
  };

  // 投影内部状态：进行中的流式缓冲、当前 turn 与工具计数。
  private assistantBuffer = '';
  private reasoningBuffer = '';
  private provisionalAssistantSeq?: number;
  private provisionalReasoningSeq?: number;
  private workingTurnId?: string;
  private toolCount = 0;
  private working = false;

  constructor(events: EventLog, options?: { threadId?: string }) {
    this.events = events;
    this.threadId = options?.threadId;
    this.cursor = 0;
  }

  // 消费 seq > cursor 的增量事件，投影成条目并推进游标；返回本次新增的条目。
  sync(): TranscriptEntry[] {
    const before = this.entries.length;
    const fresh = this.events.since(this.cursor, this.threadId);
    for (const event of fresh) {
      this.cursor = event.seq;
      const entry = this.project(event);
      if (entry) this.entries.push(entry);
    }
    return this.entries.slice(before);
  }

  // 断线重连：把游标回拨到 afterSeq，清空视图后重新消费之后的事件。
  // 真实 TUI 在重连后先拉线程快照、再补收增量通知；这里等价于「从指定 seq 重放投影」。
  syncFrom(afterSeq: number): TranscriptEntry[] {
    this.cursor = afterSeq;
    this.entries = [];
    this.pendingApproval = undefined;
    this.tokenUsage = { inputTokens: 0, outputTokens: 0, totalTokens: 0 };
    this.assistantBuffer = '';
    this.reasoningBuffer = '';
    this.provisionalAssistantSeq = undefined;
    this.provisionalReasoningSeq = undefined;
    this.workingTurnId = undefined;
    this.toolCount = 0;
    this.working = false;
    return this.sync();
  }

  // 状态行：空闲 `idle`；运行中 `working: turn <id>, N tools, T tokens`。
  statusLine(): string {
    if (!this.working) return 'idle';
    return `working: turn ${this.workingTurnId ?? '?'}, ${this.toolCount} tools, ${this.tokenUsage.totalTokens} tokens`;
  }

  pendingSummary(): string | undefined {
    return this.pendingApproval?.summary;
  }

  // 单个事件的投影规则；返回 undefined 表示不产生新条目（如纯记账事件）。
  private project(event: EventMsg): TranscriptEntry | undefined {
    const data = event.data;

    switch (event.type) {
      case 'turn_started':
        this.working = true;
        this.workingTurnId = event.turnId;
        return { seq: event.seq, kind: 'system', text: '● turn started', meta: { turnId: event.turnId } };

      case 'item_completed': {
        const item = data.item as Record<string, unknown> | undefined;
        const kind = String(item?.type ?? '');

        if (kind === 'user_message') {
          return { seq: event.seq, kind: 'user', text: String(item?.text ?? '') };
        }
        if (kind === 'agent_message') {
          // 落地收尾：流式缓冲优先，缺省用 item 自带文本；随后清掉临时缓冲。
          // 若已有流式临时条目，就地把它标记为 settled，不再新增第二条。
          const text = this.assistantBuffer || String(item?.text ?? '');
          this.assistantBuffer = '';
          if (this.finalizeProvisional('assistant', event.seq, text)) return undefined;
          return { seq: event.seq, kind: 'assistant', text, meta: { settled: true } };
        }
        if (kind === 'reasoning') {
          const text = this.reasoningBuffer || String(item?.text ?? '');
          this.reasoningBuffer = '';
          if (this.finalizeProvisional('reasoning', event.seq, text)) return undefined;
          return { seq: event.seq, kind: 'reasoning', text, meta: { settled: true } };
        }
        const line = toolLine(item);
        if (line) {
          this.toolCount += 1;
          return { seq: event.seq, kind: 'tool', text: line, meta: { tool: kind } };
        }
        return undefined;
      }

      case 'agent_message_delta': {
        this.assistantBuffer += String(data.delta ?? '');
        this.upsertProvisional('assistant', event.seq, this.assistantBuffer);
        return undefined;
      }

      case 'agent_reasoning_delta': {
        this.reasoningBuffer += String(data.delta ?? '');
        this.upsertProvisional('reasoning', event.seq, this.reasoningBuffer);
        return undefined;
      }

      case 'turn_completed':
        this.working = false;
        return { seq: event.seq, kind: 'system', text: String(data.status ?? 'completed') === 'completed' ? '✔ turn completed' : `✘ ${String(data.error ?? 'turn failed')}` };

      case 'turn_aborted':
        this.working = false;
        return { seq: event.seq, kind: 'system', text: `✘ turn aborted: ${String(data.reason ?? 'interrupted')}` };

      case 'approval_requested':
        this.pendingApproval = {
          requestId: String(data.requestId ?? ''),
          kind: String(data.kind ?? 'tool'),
          summary: String(data.summary ?? ''),
        };
        return { seq: event.seq, kind: 'system', text: `approval requested: ${this.pendingApproval.summary}`, meta: { requestId: this.pendingApproval.requestId } };

      case 'token_count': {
        const inputTokens = Number(data.inputTokens ?? 0);
        const outputTokens = Number(data.outputTokens ?? 0);
        this.tokenUsage.inputTokens += inputTokens;
        this.tokenUsage.outputTokens += outputTokens;
        this.tokenUsage.totalTokens = this.tokenUsage.inputTokens + this.tokenUsage.outputTokens;
        return undefined;
      }

      case 'error':
        return { seq: event.seq, kind: 'error', text: String(data.message ?? 'unknown error') };

      default:
        return undefined;
    }
  }

  // 流式第一条增量：先插一条临时条目，后续增量就地更新同一条，避免视图里出现两条。
  private upsertProvisional(kind: EntryKind, seq: number, text: string): void {
    const existing = this.entries.find((entry) => entry.kind === kind && entry.meta?.provisional === true);
    if (existing) {
      existing.text = text;
      return;
    }
    this.entries.push({ seq, kind, text, meta: { provisional: true } });
    if (kind === 'assistant') this.provisionalAssistantSeq = seq;
    else this.provisionalReasoningSeq = seq;
  }

  // item 落地时把临时条目标记为 settled；返回 true 表示就地收尾成功（调用方不再新增条目），
  // false 表示没有临时条目（调用方需要新建落地条目）。
  private finalizeProvisional(kind: EntryKind, seq: number, text: string): boolean {
    const existing = this.entries.find((entry) => entry.kind === kind && entry.meta?.provisional === true);
    if (existing) {
      existing.meta = { provisional: false, settled: true };
      existing.text = text;
      return true;
    }
    if (kind === 'assistant') this.provisionalAssistantSeq = seq;
    else this.provisionalReasoningSeq = seq;
    return false;
  }
}

// 纯文本静态渲染：每行 `<kind>: <text>`，供快照与离线比对。
export function renderStatic(entries: TranscriptEntry[]): string {
  return entries.map((entry) => `${entry.kind}: ${entry.text}`).join('\n');
}

// 同一线程的一对投影：一个给 TUI 实时视图，一个给 exec/回放侧，各自独立游标。
export function createProjectionPair(events: EventLog, threadId: string): { tui: TranscriptProjection; exec: TranscriptProjection } {
  return {
    tui: new TranscriptProjection(events, { threadId }),
    exec: new TranscriptProjection(events, { threadId }),
  };
}
