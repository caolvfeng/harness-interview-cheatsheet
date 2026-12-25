import type { Context } from './context.ts';
import type { LLMResponse, SessionEventType, ToolCall } from './types.ts';
import type { Session } from './session.ts';

export interface AgentRunResult {
  sessionId: string;
  finalText: string;
  response: LLMResponse;
  iterations: number;
  finish: 'stop' | 'max_iterations';
}

/**
 * 默认 Agent Loop。
 * 它不直接实现模型、工具或审批，只负责编排：
 * 投影上下文 -> 调模型 -> 记录工具调用 -> 执行工具 -> 再次请求。
 */
export class AgentLoop {
  private readonly maxIterations = 6;

  private readonly ctx: Context;

  constructor(ctx: Context) {
    this.ctx = ctx;
  }

  async run(session: Session, userText: string): Promise<AgentRunResult> {
    session.append('turn/start', { input: userText });
    session.append('user/message', { content: userText });

    const systemPrompt = this.ctx.get<{ render(vars?: Record<string, string>): string }>('systemPrompt');
    if (systemPrompt) {
      session.append('system/message', {
        content: systemPrompt.render({ cwd: '/workspace', model: this.ctx.get<{ getDefault(): { model: string } | undefined }>('llm')?.getDefault()?.model ?? 'scripted-model' }),
      });
    }

    let response: LLMResponse | undefined;
    let iterations = 0;
    let finish: 'stop' | 'max_iterations' = 'stop';

    while (iterations < this.maxIterations) {
      let messages = session.deriveMessages();
      const memory = this.ctx.get<{
        shouldCompact(messages: typeof messages): boolean;
        compact(messages: typeof messages): { summary: string };
      }>('memory');

      if (memory?.shouldCompact(messages)) {
        const compacted = memory.compact(messages);
        session.append('compaction/summary', { summary: compacted.summary });
        messages = session.deriveMessages();
      }

      const toolService = this.ctx.get<{ list(): Array<{ name: string }> }>('tools');
      const llm = this.ctx.get<{
        complete(messages: typeof messages, tools: unknown[], options?: Record<string, unknown>): Promise<LLMResponse>;
      }>('llm');
      if (!llm) throw new Error('缺少 llm 服务');

      response = await llm.complete(messages, toolService?.list() ?? []);
      iterations += 1;
      session.append('assistant/message', {
        content: response.content,
        toolCalls: response.toolCalls ?? [],
      });

      const toolCalls = response.toolCalls ?? [];
      if (toolCalls.length === 0) break;

      for (const call of toolCalls) {
        session.append('tool/call', {
          toolCallId: call.id,
          name: call.name,
          arguments: call.arguments,
        } as Record<string, unknown>);
        const result = await this.executeTool(call);
        session.append('tool/result', {
          toolCallId: call.id,
          toolName: call.name,
          content: result.content,
          isError: result.isError ?? false,
        });
      }

      // 最后一轮仍然发起了工具调用：循环因 maxIterations 被截断，而不是模型自然收尾。
      if (iterations >= this.maxIterations) finish = 'max_iterations';
    }

    session.append('turn/end', { iterations, finish });
    if (!response) throw new Error('Agent Loop 未获得模型响应');
    return {
      sessionId: session.id,
      finalText: response.content,
      response,
      iterations,
      finish,
    };
  }

  private async executeTool(call: ToolCall) {
    const tools = this.ctx.get<{ execute(call: ToolCall): Promise<{ content: string; isError?: boolean }> }>('tools');
    if (!tools) throw new Error('缺少 tools 服务');
    return tools.execute(call);
  }
}

export type { SessionEventType };
