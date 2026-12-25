// 审批与权限的小类型集合：单独成文件是为了让 tools.ts（ToolContext）与 approval.ts 都能引用，
// 又不产生循环依赖。真实 codex 对应 codex-rs/protocol/src/approvals.rs 与 permissions.rs。

export type ApprovalAnswer = 'approved' | 'approved_for_session' | 'denied' | 'abort';

// AskForApproval：什么时候需要问用户。
//   untrusted  —— 只自动放行「可信」操作，其余都问
//   on-failure —— 先跑，失败/越权再问
//   on-request —— 模型或策略认为需要时才问（默认）
//   never      —— 从不询问；需要问的场景直接拒绝
export type AskForApproval = 'untrusted' | 'on-failure' | 'on-request' | 'never';

// 沙箱模式：能写哪里。
//   read-only          只读
//   workspace-write    只能写工作区（和临时目录）
//   danger-full-access 不设沙箱
export type SandboxMode = 'read-only' | 'workspace-write' | 'danger-full-access';

export interface ApprovalPrompt {
  kind: 'command' | 'patch' | 'tool';
  command?: string;
  path?: string;
  reason: string;
  // 触发本次询问的规则标识，例如 execpolicy 规则名或 "sandbox:workspace-write"
  source?: string;
}

export interface SavedApproval {
  kind: 'command' | 'patch' | 'tool';
  // 命令前缀（如 "npm test"）或工具名；会话内再次命中直接放行
  pattern: string;
}