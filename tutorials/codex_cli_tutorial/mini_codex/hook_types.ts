// Hook 的小类型集合：独立成文件避免 loop.ts 与 hooks.ts 互相 import。
// 对应真实 codex：codex-rs/hooks/ 与 core/src/hook_runtime.rs 的生命周期钩子事件。

export type HookName = 'session_start' | 'user_prompt_submit' | 'pre_tool_use' | 'post_tool_use' | 'stop';

// 钩子返回值：blocked 拦截；modified* 改写；additionalContext 追加提示词片段。
export interface HookResult {
  blocked?: boolean;
  reason?: string;
  modifiedInput?: string;
  modifiedArgs?: string;
  modifiedOutput?: string;
  additionalContext?: string;
}

export interface HookPayload {
  threadId: string;
  turnId?: string;
  prompt?: string;
  toolName?: string;
  callId?: string;
  args?: string;
  output?: string;
  success?: boolean;
  [key: string]: unknown;
}