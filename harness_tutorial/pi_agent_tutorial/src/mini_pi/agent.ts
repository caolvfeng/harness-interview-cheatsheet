/**
 * Agent 门面（对照 packages/agent/src/agent.ts 的 Agent 类）。
 *
 * 把“状态 + 队列 + 中断 + 扩展”装配成一个可复用的对象，对宿主只暴露：
 *   prompt() / steer() / followUp() / abort() / subscribe() / getMessages()
 * 真实 pi 的 Agent 还负责初始 system 消息生成、pendingToolCalls 跟踪等，本项目取等价的最小集。
 */

import {
  createSystemMessage,
  createUserMessage,
  getAssistantText,
  getMessageText,
  type AssistantMessage,
  type AgentMessage,
} from './messages.ts';
import { createModel, type Model, type StreamFn } from './llm.ts';
import type { AgentTool } from './tools.ts';
import {
  runAgentLoop,
  type AfterToolCallResult,
  type AgentContext,
  type AgentLoopConfig,
  type LoopEndReason,
} from './agent_loop.ts';
import type { AgentEvent, AgentEventSink } from './events.ts';
import { ExtensionRunner, type ToolCallEventResult, type ToolResultEventResult } from './extensions.ts';

export const DEFAULT_SYSTEM_PROMPT =
  '你是一个严谨的工程助手。先理解目标，再决定是否调用工具；只根据工具返回的事实作答，不确定就明确说明。';

export interface AgentOptions {
  /** 模型适配器：MockLLM / EchoLLM / 真实模型，都是同一个 StreamFn 类型。 */
  streamFn: StreamFn;
  model?: Model;
  systemPrompt?: string;
  tools?: AgentTool[];
  extensions?: ExtensionRunner;
  convertToLlm?: AgentLoopConfig['convertToLlm'];
  transformContext?: AgentLoopConfig['transformContext'];
  beforeToolCall?: AgentLoopConfig['beforeToolCall'];
  afterToolCall?: AgentLoopConfig['afterToolCall'];
  finishTurn?: AgentLoopConfig['finishTurn'];
  prepareNextTurn?: AgentLoopConfig['prepareNextTurn'];
  toolExecution?: AgentLoopConfig['toolExecution'];
  maxTurns?: number;
}

export interface AgentState {
  systemPrompt: string;
  model: Model;
  tools: AgentTool[];
  messages: AgentMessage[];
  isStreaming: boolean;
}

export interface PromptResult {
  status: 'completed' | 'error' | 'aborted' | 'max_turns' | 'command';
  /** 本次 prompt 产生的新消息（不含历史）。 */
  newMessages: AgentMessage[];
  commandOutput?: string;
}

function mapReason(reason: LoopEndReason): PromptResult['status'] {
  if (reason === 'error') return 'error';
  if (reason === 'aborted') return 'aborted';
  if (reason === 'max_turns') return 'max_turns';
  return 'completed';
}

export class Agent {
  readonly state: AgentState;
  readonly options: AgentOptions;
  readonly extensions?: ExtensionRunner;
  readonly listeners = new Set<(event: AgentEvent) => void>();
  readonly steeringQueue: AgentMessage[] = [];
  readonly followUpQueue: AgentMessage[] = [];
  #abortController: AbortController | null = null;

  constructor(options: AgentOptions) {
    this.options = options;
    this.extensions = options.extensions;
    const tools = [...(options.tools ?? []), ...(options.extensions?.tools ?? [])];
    const systemPrompt = options.systemPrompt ?? DEFAULT_SYSTEM_PROMPT;
    this.state = {
      systemPrompt,
      model: options.model ?? createModel(),
      tools,
      // 初始 system 消息同时声明“当前可见工具集”，之后工具增删会追加带 toolsAdded/toolsRemoved 的增量消息
      messages: [createSystemMessage(systemPrompt, { tools: tools.map((t) => t.name) })],
      isStreaming: false,
    };
  }

  subscribe(listener: (event: AgentEvent) => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  /** 运行中动态增加工具：下一轮循环会自动向消息流写入工具变更声明。 */
  addTool(tool: AgentTool): void {
    this.state.tools.push(tool);
  }

  /** 运行中插话：在下一轮开始前生效（steering）。 */
  steer(text: string): void {
    this.steeringQueue.push(createUserMessage(text));
  }

  /** 追加后续消息：本轮本应结束时再进入一轮（follow-up）。 */
  followUp(text: string): void {
    this.followUpQueue.push(createUserMessage(text));
  }

  clearQueue(): { steering: string[]; followUp: string[] } {
    const steering = this.steeringQueue.map(getMessageText);
    const followUp = this.followUpQueue.map(getMessageText);
    this.steeringQueue.length = 0;
    this.followUpQueue.length = 0;
    return { steering, followUp };
  }

  abort(): void {
    this.#abortController?.abort();
  }

  get isStreaming(): boolean {
    return this.state.isStreaming;
  }

  getMessages(): AgentMessage[] {
    return this.state.messages;
  }

  getLastAssistantText(): string | null {
    for (let i = this.state.messages.length - 1; i >= 0; i--) {
      const message = this.state.messages[i];
      if (message.role === 'assistant') return getAssistantText(message);
    }
    return null;
  }

  /** 执行一个用户输入：可能是斜杠命令，也可能是一次完整的 Agent Loop。 */
  async prompt(text: string): Promise<PromptResult> {
    // 斜杠命令：交给扩展系统处理，不进入模型循环
    if (text.startsWith('/') && this.extensions) {
      const output = await this.extensions.runCommand(text);
      if (output !== undefined) {
        // 命令也算一次“运行结束”，同样要广播 agent_settled，订阅方（RPC/UI）才不会一直等
        await this.#emit({ type: 'agent_settled' });
        return { status: 'command', newMessages: [], commandOutput: output };
      }
    }
    if (this.state.isStreaming) {
      throw new Error('上一个任务仍在执行：请等待完成、调用 abort()，或改用 steer()/followUp() 排队');
    }

    const controller = new AbortController();
    this.#abortController = controller;
    this.state.isStreaming = true;

    const context: AgentContext = {
      systemPrompt: this.state.systemPrompt,
      messages: this.state.messages,
      tools: this.state.tools,
    };
    const emit: AgentEventSink = (event) => this.#emit(event);

    try {
      const result = await runAgentLoop([createUserMessage(text)], context, this.#buildConfig(), emit, controller.signal);
      return { status: mapReason(result.reason), newMessages: result.newMessages };
    } finally {
      this.#abortController = null;
      this.state.isStreaming = false;
      // 无论成功、失败还是中断，最后都广播 agent_settled，RPC 客户端以此判断“已空闲”
      await this.#emit({ type: 'agent_settled' });
    }
  }

  async #emit(event: AgentEvent): Promise<void> {
    for (const listener of [...this.listeners]) {
      await listener(event);
    }
    // 事件同时作为扩展的事件总线：扩展用 on(event) 订阅到的就是这里转发的
    if (this.extensions) await this.extensions.emit(event.type, event);
  }

  #buildConfig(): AgentLoopConfig {
    const options = this.options;
    const extensions = this.extensions;
    return {
      model: this.state.model,
      streamFn: options.streamFn,
      convertToLlm: options.convertToLlm,
      transformContext: options.transformContext,
      finishTurn: options.finishTurn,
      prepareNextTurn: options.prepareNextTurn,
      toolExecution: options.toolExecution,
      maxTurns: options.maxTurns,
      getSteeringMessages: () => this.steeringQueue.splice(0),
      getFollowUpMessages: () => this.followUpQueue.splice(0),
      // 工具调用前：先让扩展拦截（tool_call 事件），再走宿主自己的 beforeToolCall
      beforeToolCall: async (ctx, signal) => {
        if (extensions) {
          const r = await extensions.emit<ToolCallEventResult>('tool_call', { toolCall: ctx.toolCall, args: ctx.args });
          if (r?.block) return { block: true, reason: r.reason };
        }
        return options.beforeToolCall ? await options.beforeToolCall(ctx, signal) : undefined;
      },
      // 工具调用后：扩展的 tool_result 可改写结果，宿主钩子再叠加
      afterToolCall: async (ctx, signal) => {
        let merged: AfterToolCallResult | undefined;
        if (extensions) {
          const r = await extensions.emit<ToolResultEventResult>('tool_result', {
            toolCall: ctx.toolCall,
            args: ctx.args,
            result: ctx.result,
            isError: ctx.isError,
          });
          if (r) merged = { content: r.content, isError: r.isError };
        }
        const userAfter = options.afterToolCall ? await options.afterToolCall(ctx, signal) : undefined;
        if (userAfter) merged = { ...(merged ?? {}), ...userAfter };
        return merged;
      },
    };
  }
}

export type { AssistantMessage };