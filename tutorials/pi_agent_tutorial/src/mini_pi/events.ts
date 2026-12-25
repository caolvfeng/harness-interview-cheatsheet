/**
 * Agent 事件流（对照 packages/agent 的 AgentEvent）。
 *
 * 内核只通过事件对外汇报进展：UI、RPC、日志、测试都订阅同一组事件，
 * 不需要侵入循环内部。真实 pi 用 EventStream 包装（以 agent_end 作为结束谓词），
 * 本教学工程用等价的回调 sink，语义一致。
 */

import type { AgentMessage, AssistantMessage, ToolResultMessage } from './messages.ts';
import type { AgentToolResult } from './tools.ts';

export type AgentEvent =
  | { type: 'agent_start' }
  | { type: 'turn_start' }
  | { type: 'message_start'; message: AgentMessage }
  | { type: 'message_update'; kind: 'text' | 'thinking'; text: string }
  | { type: 'message_end'; message: AgentMessage }
  | { type: 'tool_execution_start'; toolCallId: string; toolName: string; args: Record<string, unknown> }
  | { type: 'tool_execution_update'; toolCallId: string; partialResult: AgentToolResult }
  | {
      type: 'tool_execution_end';
      toolCallId: string;
      toolName: string;
      result: AgentToolResult;
      isError: boolean;
      durationMs?: number;
    }
  | { type: 'turn_end'; message: AssistantMessage; toolResults: ToolResultMessage[] }
  | { type: 'agent_end'; messages: AgentMessage[] }
  /** 一次 prompt 完全结束（无论成功、失败或中断），RPC 客户端以它作为“空闲”信号。 */
  | { type: 'agent_settled' };

export type AgentEventSink = (event: AgentEvent) => void | Promise<void>;

/** 事件类型名集合，方便扩展系统做类型提示。 */
export type AgentEventType = AgentEvent['type'];