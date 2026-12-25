/**
 * RPC 协议类型（对照 pi-coding-agent/src/modes/rpc/rpc-types.ts 的最小子集）。
 *
 * 三类消息共用一条管道：
 *   命令（客户端 → 服务端）：{ id?, type: 'prompt' | 'steer' | ..., ...payload }
 *   响应（服务端 → 客户端）：{ id?, type: 'response', command, success, data? / error? }
 *   事件（服务端 → 客户端）：AgentEvent，无 id，按发生顺序流式推送
 */

import type { AgentEvent } from '../mini_pi/events.ts';
import type { AgentMessage } from '../mini_pi/messages.ts';

export type RpcCommand =
  | { id?: string; type: 'prompt'; message: string }
  | { id?: string; type: 'steer'; message: string }
  | { id?: string; type: 'follow_up'; message: string }
  | { id?: string; type: 'abort' }
  | { id?: string; type: 'clear_queue' }
  | { id?: string; type: 'get_state' }
  | { id?: string; type: 'get_messages' }
  | { id?: string; type: 'get_commands' }
  | { id?: string; type: 'get_last_assistant_text' }
  | { id?: string; type: 'set_session_name'; name: string }
  | { id?: string; type: 'shutdown' };

export type RpcCommandType = RpcCommand['type'];

export interface RpcSessionState {
  model: { id: string; provider: string };
  isStreaming: boolean;
  sessionName?: string;
  messageCount: number;
  pendingMessageCount: number;
}

export type RpcResponse =
  | { id?: string; type: 'response'; command: string; success: true; data?: unknown }
  | { id?: string; type: 'response'; command: string; success: false; error: string };

/** 服务端推给客户端的事件 = Agent 内核事件 + 两类 RPC 层事件。 */
export type RpcServerEvent =
  | AgentEvent
  /** 一次运行彻底结束（内核事件，RPC 客户端以它判断空闲）。 */
  | { type: 'agent_settled' }
  /** 斜杠命令的输出。 */
  | { type: 'command_output'; output: string }
  /** RPC 层错误（命令行无法解析、命令执行抛错等），不是模型错误。 */
  | { type: 'rpc_error'; command?: string; message: string };

export interface RpcCommandInfo {
  name: string;
  description: string;
}

export interface RpcTranscript {
  messages: AgentMessage[];
}