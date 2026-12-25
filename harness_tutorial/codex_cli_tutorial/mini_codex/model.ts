// 模型客户端层：内核只认识 ModelClient 接口，不关心背后是 OpenAI Responses API、
// 兼容网关还是脚本化假模型。对应真实 codex：
//   - codex-rs/core/src/client.rs（ModelClient / ModelClientSession）
//   - codex-rs/codex-api、model-provider、model-provider-info（供应商与协议）
//   - codex-rs/protocol/src/models.rs（发往模型的 ResponseItem 历史）

import { approxTokens } from './util.ts';
import type { ModelInputItem } from './thread.ts';
import type { ToolSpec } from './tools.ts';

export interface ModelRequest {
  model: string;
  // 系统指令：base instructions + developer instructions（真实 codex 通过 instructions 字段发）
  instructions: string;
  // 到目前为止的对话与工具调用历史（ResponseItem 的简化版）
  input: ModelInputItem[];
  // 本步可用的工具快照
  tools: ToolSpec[];
  maxOutputTokens?: number;
}

export interface ModelToolCall {
  callId: string;
  name: string;
  arguments: string;
}

// 流式事件：一次请求在线上是一串增量事件，教学版把事件收集成数组返回，便于断言与快照。
export type ModelEvent =
  | { type: 'reasoning_delta'; delta: string }
  | { type: 'output_text_delta'; delta: string }
  | { type: 'function_call'; callId: string; name: string; arguments: string }
  | { type: 'completed'; usage: { inputTokens: number; outputTokens: number }; finishReason: string };

export interface ModelResponse {
  events: ModelEvent[];
  text: string;
  reasoning: string;
  toolCalls: ModelToolCall[];
  usage: { inputTokens: number; outputTokens: number };
  finishReason: 'stop' | 'tool_calls' | 'length' | 'error';
  error?: string;
}

export interface ModelClient {
  id: string;
  models: string[];
  complete(request: ModelRequest): Promise<ModelResponse>;
}

export interface ScriptStep {
  text?: string;
  reasoning?: string;
  toolCalls?: Array<{ name: string; arguments?: Record<string, unknown> | string }>;
  finishReason?: 'stop' | 'tool_calls' | 'length';
  error?: string;
}

// 把请求编码成 Responses API 形状的载荷：用来对照「同一份历史在线上长什么样」。
export function toResponsesRequest(request: ModelRequest): Record<string, unknown> {
  const input = request.input.map((item) => {
    if (item.type === 'message') {
      const contentType = item.role === 'assistant' ? 'output_text' : 'input_text';
      return { role: item.role, content: [{ type: contentType, text: item.text }] };
    }
    if (item.type === 'reasoning') {
      return { type: 'reasoning', summary: [{ type: 'summary_text', text: item.text }] };
    }
    if (item.type === 'function_call') {
      return { type: 'function_call', call_id: item.callId, name: item.name, arguments: item.arguments };
    }
    return { type: 'function_call_output', call_id: item.callId, output: item.output };
  });
  return {
    model: request.model,
    instructions: request.instructions,
    input,
    tools: request.tools.map((tool) => ({
      type: 'function',
      name: tool.name,
      description: tool.description,
      parameters: tool.inputSchema,
    })),
    tool_choice: 'auto',
    parallel_tool_calls: true,
    stream: true,
  };
}

// 估算这次请求的输入 token：指令 + 历史 + 工具 schema 全都要发给模型，都要算钱。
export function estimateRequestTokens(request: ModelRequest): number {
  const history = request.input.map((item) => JSON.stringify(item)).join('\n');
  const tools = request.tools.map((tool) => `${tool.name}:${tool.description}:${JSON.stringify(tool.inputSchema)}`).join('\n');
  return approxTokens(request.instructions) + approxTokens(history) + approxTokens(tools) + 16;
}

// 脚本化模型：按预置步骤逐次返回响应，并完整记录每次请求，是后面所有章节的观测探针。
export class ScriptedModel implements ModelClient {
  id: string;
  models: string[];
  requests: ModelRequest[] = [];
  callCount = 0;
  crashAt: number[] = [];
  private script: ScriptStep[];

  constructor(options: { id: string; models: string[]; script: ScriptStep[] }) {
    this.id = options.id;
    this.models = options.models;
    this.script = options.script;
  }

  async complete(request: ModelRequest): Promise<ModelResponse> {
    const callIndex = this.callCount;
    this.callCount += 1;
    this.requests.push(structuredClone(request));

    if (this.crashAt.includes(callIndex)) {
      throw new Error(`scripted model crashed at call ${callIndex}`);
    }

    const step = this.script[Math.min(callIndex, this.script.length - 1)] ?? { text: '' };
    const events: ModelEvent[] = [];
    const text = step.text ?? '';
    const reasoning = step.reasoning ?? '';

    // 把文本切成小片模拟流式增量：真实 SSE 也是按 delta 下发的。
    for (const chunk of chunkText(reasoning)) events.push({ type: 'reasoning_delta', delta: chunk });
    for (const chunk of chunkText(text)) events.push({ type: 'output_text_delta', delta: chunk });

    const toolCalls: ModelToolCall[] = [];
    for (let index = 0; index < (step.toolCalls ?? []).length; index += 1) {
      const call = step.toolCalls![index];
      const callId = `call_${String(callIndex + 1).padStart(3, '0')}_${index + 1}`;
      const args = typeof call.arguments === 'string' ? call.arguments : JSON.stringify(call.arguments ?? {});
      toolCalls.push({ callId, name: call.name, arguments: args });
      events.push({ type: 'function_call', callId, name: call.name, arguments: args });
    }

    const inputTokens = estimateRequestTokens(request);
    const outputTokens = approxTokens(text + reasoning + toolCalls.map((call) => call.arguments).join('') + toolCalls.map((call) => call.name).join(''));
    const finishReason = step.finishReason ?? (toolCalls.length > 0 ? 'tool_calls' : 'stop');
    events.push({ type: 'completed', usage: { inputTokens, outputTokens }, finishReason });

    if (step.error) {
      return { events, text: '', reasoning: '', toolCalls: [], usage: { inputTokens, outputTokens }, finishReason: 'error', error: step.error };
    }
    return { events, text, reasoning, toolCalls, usage: { inputTokens, outputTokens }, finishReason };
  }
}

function chunkText(text: string, size = 24): string[] {
  const chunks: string[] = [];
  for (let index = 0; index < text.length; index += size) chunks.push(text.slice(index, index + size));
  return chunks;
}

// 供应商注册表：按模型字符串路由到 ModelClient。
// 真实 codex 支持 model = "gpt-5-codex" 走内置 provider、也可在 config.toml 里声明自定义 provider。
export class ProviderRegistry {
  private clients: ModelClient[] = [];

  register(client: ModelClient): void {
    this.clients.push(client);
  }

  forModel(model: string): ModelClient {
    const matched = this.clients.find((client) => client.models.includes(model) || client.models.includes('*'));
    if (!matched) throw new Error(`no provider registered for model: ${model}`);
    return matched;
  }

  list(): Array<{ id: string; models: string[] }> {
    return this.clients.map((client) => ({ id: client.id, models: [...client.models] }));
  }
}

export function isErrorResponse(response: ModelResponse): boolean {
  return response.finishReason === 'error' || typeof response.error === 'string';
}