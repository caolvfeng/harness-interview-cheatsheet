/**
 * mini_dsh 公共类型。
 * 真实 DSH/Cordis 的类型更复杂，这里保留教学所需的最小契约。
 */

export type Disposer = () => void | Promise<void>;
export type MaybePromise<T> = T | Promise<T>;

export type FiberState =
  | 'PENDING'
  | 'LOADING'
  | 'ACTIVE'
  | 'FAILED'
  | 'UNLOADING'
  | 'DISPOSED';

export interface ContextLike {
  get<T = unknown>(name: string): T | undefined;
  has(name: string): boolean;
}

export interface PluginConfig {
  id?: string;
  name?: string;
  disabled?: boolean;
  config?: Record<string, unknown>;
}

export interface PluginDefinition<Config = Record<string, unknown>> extends PluginConfig {
  inject?: string[];
  provide?: string[];
  apply(ctx: any, config: Config): MaybePromise<void | Disposer>;
}

export type PluginFunction<Config = Record<string, unknown>> = (
  ctx: any,
  config: Config,
) => MaybePromise<void | Disposer>;

export type Plugin<Config = Record<string, unknown>> =
  | PluginDefinition<Config>
  | PluginFunction<Config>;

export type Role = 'user' | 'assistant' | 'system' | 'tool';

export interface ChatMessage {
  role: Role;
  content: string;
  toolCallId?: string;
  toolName?: string;
  toolCalls?: ToolCall[];
}

export interface ToolCall {
  id: string;
  name: string;
  arguments: Record<string, unknown>;
}

export interface ToolDefinition {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
  execute(args: Record<string, unknown>, ctx?: any): MaybePromise<ToolResult>;
}

export interface ToolResult {
  content: string;
  isError?: boolean;
  metadata?: Record<string, unknown>;
}

export type SessionEventType =
  | 'turn/start'
  | 'turn/end'
  | 'user/message'
  | 'system/message'
  | 'assistant/message'
  | 'tool/call'
  | 'tool/result'
  | 'compaction/summary';

export interface SessionEvent {
  id: string;
  type: SessionEventType;
  timestamp: string;
  payload: Record<string, unknown>;
}

export type SandboxMode = 'read-only' | 'workspace-write' | 'danger-full-access';

export interface LLMResponse {
  content: string;
  toolCalls?: ToolCall[];
  usage?: {
    inputTokens: number;
    outputTokens: number;
  };
  provider: string;
  model: string;
}

export interface LLMProvider {
  name: string;
  models: string[];
  complete(messages: ChatMessage[], tools: ToolDefinition[], options?: Record<string, unknown>): MaybePromise<LLMResponse>;
}

export interface SkillDefinition {
  name: string;
  description: string;
  instructions: string;
  metadata?: Record<string, unknown>;
}

export interface MCPServerDefinition {
  name: string;
  tools: ToolDefinition[];
  resources?: Array<{ uri: string; content: string }>;
}

export interface ProfileEntry {
  id: string;
  plugin: string;
  disabled?: boolean;
  config?: Record<string, unknown>;
}

export interface Profile {
  id: string;
  entries: ProfileEntry[];
}
