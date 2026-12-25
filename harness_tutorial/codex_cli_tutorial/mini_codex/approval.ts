// 审批流：策略判定（auto/ask/deny）、请求登记、会话内复用（saved）与异步结算。
// 对应真实 codex：
//   - codex-rs/protocol/src/protocol.rs:1167（AskForApproval：untrusted/on-request/granular/never）
//   - codex-rs/protocol/src/protocol.rs:4743（ReviewDecision：Approved/ApprovedForSession/Denied/Abort）
//   - codex-rs/core/src/tools/approvals.rs:549（check_approval_requirement）、:573（request_approval）
//   - codex-rs/core/src/session/command_approval.rs（命令审批与会话内记忆）
//   - codex-rs/protocol/src/environment.rs:179（full-access 环境免审批）

import { nextId } from './util.ts';
import type { EventLog } from './protocol.ts';
import type {
  ApprovalAnswer,
  ApprovalPrompt,
  AskForApproval,
  SandboxMode,
  SavedApproval,
} from './approval_types.ts';

export type ApprovalMode = 'auto' | 'ask' | 'deny';

export interface ApprovalRequestRecord {
  requestId: string;
  threadId: string;
  turnId?: string;
  kind: 'command' | 'patch' | 'tool';
  subject: string;
  reason: string;
  source?: string;
  command?: string;
  path?: string;
  decision: ApprovalAnswer | 'pending';
  decidedBy: 'policy' | 'saved' | 'user' | 'responder';
}

/**
 * 策略 × 场景 → 本次审批模式。
 *  - untrusted：除只读工具（kind==='tool' 且 source==='read-only'）外都 ask；
 *  - on-failure：auto（先执行，失败再问，重试升级由调用方处理）；
 *  - on-request：ask；
 *  - never：需要询问的场景直接 deny（注意 never 不是自动批准，而是拒绝升级）。
 * 额外规则：需要突破沙箱写工作区外（source==='sandbox-bypass'）且沙箱不是 danger-full-access 时，
 * 即使 on-request 也要 ask；danger-full-access 下命令类自动放行。
 */
export function approvalModeFor(
  policy: AskForApproval,
  prompt: ApprovalPrompt,
  sandbox: SandboxMode,
): ApprovalMode {
  if (sandbox === 'danger-full-access' && prompt.kind === 'command') return 'auto';
  // never 策略：任何需要询问的场景都直接拒绝，不做升级询问。
  if (policy === 'never') return 'deny';
  // 需要突破沙箱写工作区外：untrusted/on-request 下也要 ask（on-failure 仍为先执行后问）。
  if (prompt.source === 'sandbox-bypass' && sandbox !== 'danger-full-access') return 'ask';

  switch (policy) {
    case 'untrusted':
      if (prompt.kind === 'tool' && prompt.source === 'read-only') return 'auto';
      return 'ask';
    case 'on-failure':
      return 'auto';
    case 'on-request':
      return 'ask';
    default:
      return 'deny';
  }
}

// 命令前缀：前两个词（不足取首词），作为会话内复用的匹配键。
function commandPrefix(command: string | undefined): string {
  const words = (command ?? '').trim().split(/\s+/).filter(Boolean);
  return words.slice(0, 2).join(' ');
}

// saved 命中判断：命令按前缀，补丁/工具按路径或命令名。
function matchesSaved(saved: SavedApproval, prompt: ApprovalPrompt): boolean {
  if (saved.kind !== prompt.kind) return false;
  if (prompt.kind === 'command') return (prompt.command ?? '').startsWith(saved.pattern);
  return (prompt.path ?? prompt.command ?? '') === saved.pattern;
}

function savedPattern(prompt: ApprovalPrompt): string {
  if (prompt.kind === 'command') return commandPrefix(prompt.command);
  return prompt.path ?? prompt.command ?? '';
}

interface PendingApproval {
  record: ApprovalRequestRecord;
  settle: (decision: ApprovalAnswer) => void;
}

export interface ApprovalServiceOptions {
  events: EventLog;
  policy?: AskForApproval;
  sandbox?: SandboxMode;
  responder?: (
    req: { requestId: string; threadId: string; turnId?: string } & ApprovalPrompt,
  ) => ApprovalAnswer | Promise<ApprovalAnswer>;
}

/** 审批服务：登记请求、按策略/记忆出决定、挂起等待异步结算。 */
export class ApprovalService {
  readonly events: EventLog;
  readonly requests: ApprovalRequestRecord[] = [];
  readonly saved: SavedApproval[] = [];
  private readonly policy: AskForApproval;
  private readonly sandbox: SandboxMode;
  private readonly responder?: ApprovalServiceOptions['responder'];
  private readonly pending: Map<string, PendingApproval> = new Map();

  constructor(options: ApprovalServiceOptions) {
    this.events = options.events;
    this.policy = options.policy ?? 'on-request';
    this.sandbox = options.sandbox ?? 'workspace-write';
    this.responder = options.responder;
  }

  /** 当前挂起（尚未决定）的审批数。 */
  pendingCount(): number {
    return this.pending.size;
  }

  /** 发起一次审批；返回最终决定。auto/deny/saved 立即结算，否则挂起等待 resolve()。 */
  async ask(threadId: string, turnId: string | undefined, prompt: ApprovalPrompt): Promise<ApprovalAnswer> {
    const subject = prompt.command ?? prompt.path ?? prompt.reason;
    const record: ApprovalRequestRecord = {
      requestId: nextId('apr', 3),
      threadId,
      kind: prompt.kind,
      subject,
      reason: prompt.reason,
      decision: 'pending',
      decidedBy: 'user',
    };
    if (prompt.source !== undefined) record.source = prompt.source;
    if (prompt.command !== undefined) record.command = prompt.command;
    if (prompt.path !== undefined) record.path = prompt.path;
    if (turnId !== undefined) record.turnId = turnId;

    const mode = approvalModeFor(this.policy, prompt, this.sandbox);

    // 策略直接放行
    if (mode === 'auto') {
      record.decision = 'approved';
      record.decidedBy = 'policy';
      this.requests.push(record);
      return 'approved';
    }

    // 策略直接拒绝（never：需要问时直接 deny，不是自动批准）
    if (mode === 'deny') {
      record.decision = 'denied';
      record.decidedBy = 'policy';
      this.requests.push(record);
      return 'denied';
    }

    // 会话内已记住的同类审批
    const hit = this.saved.find((entry) => matchesSaved(entry, prompt));
    if (hit) {
      record.decision = 'approved';
      record.decidedBy = 'saved';
      this.requests.push(record);
      return 'approved';
    }

    // 需要询问：先落一条 pending 记录并广播 approval_requested，再由 responder 或 resolve() 结算。
    this.requests.push(record);
    this.events.emit(
      threadId,
      'approval_requested',
      {
        requestId: record.requestId,
        kind: prompt.kind,
        command: prompt.command,
        path: prompt.path,
        reason: prompt.reason,
        source: prompt.source,
      },
      turnId,
    );

    if (this.responder) {
      const decision = await this.responder({ requestId: record.requestId, threadId, turnId, ...prompt });
      this.settle(record, decision, 'responder');
      return decision;
    }

    return new Promise<ApprovalAnswer>((resolve) => {
      this.pending.set(record.requestId, { record, settle: resolve });
    });
  }

  /**
   * 结算一条挂起请求。返回 true 表示找到并结算；请求不存在或已决定返回 false（幂等）。
   * approved_for_session 会把命令前缀/路径压入 saved，后续同类请求不再询问。
   */
  resolve(requestId: string, decision: ApprovalAnswer): boolean {
    const pending = this.pending.get(requestId);
    if (!pending) return false;
    this.pending.delete(requestId);
    this.settle(pending.record, decision, 'user', pending);
    return true;
  }

  private settle(
    record: ApprovalRequestRecord,
    decision: ApprovalAnswer,
    decidedBy: ApprovalRequestRecord['decidedBy'],
    pending?: PendingApproval,
  ): void {
    if (record.decision !== 'pending') return; // 幂等：已结算的请求不再重复处理
    record.decision = decision;
    record.decidedBy = decidedBy;

    let saved = false;
    if (decision === 'approved_for_session') {
      this.saved.push({ kind: record.kind, pattern: savedPattern(record as ApprovalRequestRecord & ApprovalPrompt) });
      saved = true;
    }
    this.events.emit(record.threadId, 'approval_resolved', {
      requestId: record.requestId,
      decision,
      saved,
    }, record.turnId);

    pending?.settle(decision);
  }
}
