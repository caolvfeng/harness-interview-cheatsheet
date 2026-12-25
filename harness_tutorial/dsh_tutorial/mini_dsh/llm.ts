import { createId } from './utils.ts';
import type { ChatMessage, LLMProvider, LLMResponse, ToolDefinition } from './types.ts';

/**
 * LLM 服务是模型适配器接缝。
 * Agent Loop 只依赖 ctx.llm.complete，不关心具体厂商和协议。
 */
export class LLMService {
  private providers = new Map<string, LLMProvider>();
  private defaultSelection?: { provider: string; model: string };

  register(provider: LLMProvider): () => void {
    if (this.providers.has(provider.name)) {
      throw new Error(`LLM Provider ${provider.name} 已存在`);
    }
    this.providers.set(provider.name, provider);
    if (!this.defaultSelection) {
      this.defaultSelection = { provider: provider.name, model: provider.models[0] };
    }
    return () => {
      this.providers.delete(provider.name);
      if (this.defaultSelection?.provider === provider.name) {
        const first = this.providers.values().next().value as LLMProvider | undefined;
        this.defaultSelection = first ? { provider: first.name, model: first.models[0] } : undefined;
      }
    };
  }

  setDefault(provider: string, model: string): void {
    const candidate = this.providers.get(provider);
    if (!candidate) throw new Error(`Provider 不存在：${provider}`);
    if (!candidate.models.includes(model)) throw new Error(`模型不存在：${model}`);
    this.defaultSelection = { provider, model };
  }

  getDefault(): { provider: string; model: string } | undefined {
    return this.defaultSelection;
  }

  listProviders(): Array<{ provider: string; models: string[] }> {
    return [...this.providers.values()].map((provider) => ({
      provider: provider.name,
      models: provider.models,
    }));
  }

  async complete(
    messages: ChatMessage[],
    tools: ToolDefinition[],
    options: { provider?: string; model?: string } = {},
  ): Promise<LLMResponse> {
    const selection = options.provider
      ? { provider: options.provider, model: options.model ?? this.defaultSelection?.model }
      : this.defaultSelection;
    if (!selection?.provider) throw new Error('尚未注册 LLM Provider');
    const provider = this.providers.get(selection.provider);
    if (!provider) throw new Error(`Provider 不存在：${selection.provider}`);
    return provider.complete(messages, tools, { model: selection.model });
  }
}

/**
 * 确定性假模型：离线、无 API Key、可重复。
 * 通过脚本逐次返回响应，适合测试和教学快照。
 */
export class ScriptedLLMProvider implements LLMProvider {
  private cursor = 0;
  readonly name: string;
  readonly models: string[];
  private readonly responses: Array<Partial<LLMResponse>>;

  constructor(
    name: string,
    models: string[],
    responses: Array<Partial<LLMResponse>>,
  ) {
    this.name = name;
    this.models = models;
    this.responses = responses;
  }

  async complete(): Promise<LLMResponse> {
    const response = this.responses[Math.min(this.cursor, this.responses.length - 1)];
    this.cursor += 1;
    return {
      content: response.content ?? '',
      toolCalls: response.toolCalls ?? [],
      usage: response.usage ?? { inputTokens: 0, outputTokens: 0 },
      provider: this.name,
      model: this.models[0],
    };
  }
}

export function createToolCall(name: string, args: Record<string, unknown>): NonNullable<LLMResponse['toolCalls']> {
  return [{ id: createId('tool_call'), name, arguments: args }];
}
