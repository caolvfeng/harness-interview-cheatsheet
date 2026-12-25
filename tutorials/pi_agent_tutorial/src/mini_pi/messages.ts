/**
 * 消息模型（对照 packages/ai 的 Message 体系）。
 *
 * 设计要点：
 * 1. 四种角色：system / user / assistant / toolResult，与主流厂商消息一一对应；
 * 2. assistant 的 content 是“内容块数组”，工具调用是其中一种块（toolCall），
 *    因此一条 assistant 消息可以同时包含思考、文本和多个工具调用；
 * 3. 工具结果用独立的 toolResult 消息承载，通过 toolCallId 与调用配对；
 * 4. system 消息上可选携带 toolsAdded / toolsRemoved，用来向模型声明“本轮可见工具集的变化”。
 */

/** 助手消息的结束原因，决定 Agent Loop 的下一步动作。 */
export type StopReason = 'stop' | 'length' | 'error' | 'aborted';

export interface Usage {
  input: number;
  output: number;
  cacheRead: number;
  cacheWrite: number;
  totalTokens: number;
  /** 预估成本（美元），教学里只做输入/输出两项的线性计算。 */
  cost: number;
}

export const EMPTY_USAGE: Usage = {
  input: 0,
  output: 0,
  cacheRead: 0,
  cacheWrite: 0,
  totalTokens: 0,
  cost: 0,
};

export interface TextContent {
  type: 'text';
  text: string;
}

export interface ThinkingContent {
  type: 'thinking';
  thinking: string;
}

export interface ToolCallContent {
  type: 'toolCall';
  id: string;
  name: string;
  arguments: Record<string, unknown>;
}

export type AssistantContent = TextContent | ThinkingContent | ToolCallContent;

export interface SystemMessage {
  role: 'system';
  content: string;
  timestamp: number;
  /** 当前会话里模型可见的工具名清单（首次系统消息与工具变更消息都会携带）。 */
  tools?: string[];
  /** 相对上一条声明新增的工具名。 */
  toolsAdded?: string[];
  /** 相对上一条声明移除的工具名。 */
  toolsRemoved?: string[];
}

export interface UserMessage {
  role: 'user';
  content: string;
  timestamp: number;
}

export interface AssistantMessage {
  role: 'assistant';
  content: AssistantContent[];
  stopReason: StopReason;
  usage: Usage;
  timestamp: number;
  errorMessage?: string;
}

export interface ToolResultMessage {
  role: 'toolResult';
  toolCallId: string;
  toolName: string;
  content: TextContent[];
  isError: boolean;
  /** 为 true 时，若一批工具结果全部 terminate，则 Agent Loop 不再继续调用模型。 */
  terminate?: boolean;
  durationMs?: number;
  timestamp: number;
}

/** LLM 能直接消费的消息（本教学工程里 AgentMessage 与 Message 同构）。 */
export type Message = SystemMessage | UserMessage | AssistantMessage | ToolResultMessage;
/** 内核消息类型；真实 pi 里 AgentMessage 还可以包含扩展自定义条目，在调用 LLM 前用 convertToLlm 过滤。 */
export type AgentMessage = Message;

export function createSystemMessage(
  content: string,
  extra?: { tools?: string[]; toolsAdded?: string[]; toolsRemoved?: string[] },
): SystemMessage {
  return { role: 'system', content, timestamp: Date.now(), ...(extra ?? {}) };
}

export function createUserMessage(text: string): UserMessage {
  return { role: 'user', content: text, timestamp: Date.now() };
}

export function createAssistantMessage(
  content: AssistantContent[],
  options?: { stopReason?: StopReason; usage?: Partial<Usage>; errorMessage?: string },
): AssistantMessage {
  const usage: Usage = { ...EMPTY_USAGE, ...(options?.usage ?? {}) };
  usage.totalTokens = usage.totalTokens || usage.input + usage.output + usage.cacheRead + usage.cacheWrite;
  return {
    role: 'assistant',
    content,
    stopReason: options?.stopReason ?? 'stop',
    usage,
    timestamp: Date.now(),
    ...(options?.errorMessage ? { errorMessage: options.errorMessage } : {}),
  };
}

export function createToolResultMessage(
  toolCallId: string,
  toolName: string,
  content: TextContent[],
  options?: { isError?: boolean; terminate?: boolean; durationMs?: number },
): ToolResultMessage {
  return {
    role: 'toolResult',
    toolCallId,
    toolName,
    content,
    isError: options?.isError ?? false,
    ...(options?.terminate !== undefined ? { terminate: options.terminate } : {}),
    ...(options?.durationMs !== undefined ? { durationMs: options.durationMs } : {}),
    timestamp: Date.now(),
  };
}

/** 取出 assistant 消息里的纯文本部分（不含工具调用与思考）。 */
export function getAssistantText(message: AssistantMessage): string {
  return message.content
    .filter((c): c is TextContent => c.type === 'text')
    .map((c) => c.text)
    .join('');
}

/** 取出 assistant 消息里的全部工具调用块。 */
export function getToolCalls(message: AssistantMessage): ToolCallContent[] {
  return message.content.filter((c): c is ToolCallContent => c.type === 'toolCall');
}

/** 取出消息的文本内容（user 为字符串，其他角色拼接 text 块）。 */
export function getMessageText(message: AgentMessage): string {
  if (message.role === 'user') return message.content;
  if (message.role === 'system') return message.content;
  if (message.role === 'assistant') return getAssistantText(message);
  return message.content.map((c) => c.text).join('\n');
}