// 模型层：models.dev 元数据外部化 + 两套 wire 编码 + 脚本化 Provider。
// 对应真实仓库 core/src/models-dev.ts、packages/llm/src/、plugin/provider/claude-agent/。
import { clone, estimateTokens, truncate } from './util.ts';

// 内嵌快照：断网时模型目录仍然可用（真实仓库同样内嵌 snapshot 作为回退）。
export const MODELS_SNAPSHOT: any = {
  updatedAt: '2026-12-23',
  providers: {
    openai: {
      id: 'openai',
      npm: '@ai-sdk/openai',
      api: 'https://api.openai.com/v1',
      models: {
        'gpt-5-codex': { id: 'gpt-5-codex', name: 'GPT-5 Codex', contextWindow: 400000, toolCall: true, protocol: 'openai-responses' },
        'gpt-4.1': { id: 'gpt-4.1', name: 'GPT-4.1', contextWindow: 128000, toolCall: true, protocol: 'openai-chat' },
      },
    },
    anthropic: {
      id: 'anthropic',
      npm: '@ai-sdk/anthropic',
      api: 'https://api.anthropic.com',
      models: {
        'claude-sonnet-5-5': { id: 'claude-sonnet-5-5', name: 'Claude Sonnet 5.5', contextWindow: 200000, toolCall: true, protocol: 'anthropic-messages' },
      },
    },
    deepseek: {
      id: 'deepseek',
      npm: '@ai-sdk/openai-compatible',
      api: 'https://api.deepseek.com',
      models: {
        'deepseek-v4': { id: 'deepseek-v4', name: 'DeepSeek V4', contextWindow: 128000, toolCall: true, protocol: 'openai-chat' },
      },
    },
  },
};

export interface LoadedModels {
  source: 'cache' | 'snapshot' | 'network';
  attempts: string[];
  data: any;
}

// 回退链：磁盘缓存 → 内嵌快照 → 网络。真实实现还会后台定时刷新。
export async function loadModelsDev(options: { cache?: any; network?: () => Promise<any> } = {}): Promise<LoadedModels> {
  const attempts: string[] = [];
  if (options.cache) {
    attempts.push('cache:hit');
    return { source: 'cache', attempts, data: options.cache };
  }
  attempts.push('cache:miss');
  attempts.push('snapshot:hit');
  if (options.network) {
    try {
      await options.network();
      attempts.push('network:ok');
    } catch (error: any) {
      attempts.push(`network:failed(${String(error?.message ?? 'offline')})`);
    }
  } else {
    attempts.push('network:skipped');
  }
  return { source: 'snapshot', attempts, data: MODELS_SNAPSHOT };
}

export function resolveModel(data: any, modelID: string): { provider: any; model: any; protocol: string } {
  const [providerID, ...rest] = modelID.split('/');
  const modelKey = rest.join('/');
  const provider = data.providers?.[providerID];
  const model = provider?.models?.[modelKey];
  if (!provider || !model) throw new Error(`模型不在目录中：${modelID}`);
  return { provider, model, protocol: model.protocol ?? 'openai-chat' };
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'tool' | 'system';
  text?: string;
  toolCalls?: { callID: string; name: string; input: any }[];
  toolResults?: { callID: string; name: string; output: string; isError?: boolean }[];
}

// 同一个请求，两种线上格式：system 放哪、工具 schema 叫什么、消息怎么嵌套，全都不一样。
export function encodeChatRequest(input: {
  protocol: 'openai-chat' | 'anthropic-messages' | 'openai-responses';
  model: string;
  system: string;
  messages: ChatMessage[];
  tools: { name: string; description: string; input: any }[];
}): any {
  if (input.protocol === 'anthropic-messages') {
    return {
      model: input.model,
      max_tokens: 4096,
      system: input.system,
      tools: input.tools.map((tool) => ({ name: tool.name, description: tool.description, input_schema: tool.input })),
      messages: input.messages.map((message) => {
        if (message.role === 'system') return { role: 'user', content: [{ type: 'text', text: `[system] ${message.text ?? ''}` }] };
        if (message.role === 'tool') {
          return {
            role: 'user',
            content: (message.toolResults ?? []).map((result) => ({ type: 'tool_result', tool_use_id: result.callID, content: result.output })),
          };
        }
        const content: any[] = [];
        if (message.text) content.push({ type: 'text', text: message.text });
        for (const call of message.toolCalls ?? []) content.push({ type: 'tool_use', id: call.callID, name: call.name, input: call.input });
        return { role: message.role, content };
      }),
    };
  }
  if (input.protocol === 'openai-responses') {
    return {
      model: input.model,
      instructions: input.system,
      input: input.messages.map((message) => ({ role: message.role === 'tool' ? 'tool' : message.role, content: message.text ?? message.toolResults ?? message.toolCalls })),
      tools: input.tools.map((tool) => ({ type: 'function', name: tool.name, description: tool.description, parameters: tool.input })),
    };
  }
  return {
    model: input.model,
    messages: [
      { role: 'system', content: input.system },
      ...input.messages.map((message) => {
        if (message.role === 'system') return { role: 'system', content: message.text ?? '' };
        if (message.role === 'tool') {
          return { role: 'tool', tool_call_id: message.toolResults?.[0]?.callID, content: message.toolResults?.[0]?.output };
        }
        const out: any = { role: message.role, content: message.text ?? '' };
        if (message.toolCalls?.length) {
          out.tool_calls = message.toolCalls.map((call) => ({
            id: call.callID,
            type: 'function',
            function: { name: call.name, arguments: JSON.stringify(call.input) },
          }));
        }
        return out;
      }),
    ],
    tools: input.tools.map((tool) => ({ type: 'function', function: { name: tool.name, description: tool.description, parameters: tool.input } })),
  };
}

export interface ProviderResponse {
  text?: string;
  toolCalls?: { name: string; input: any }[];
  finishReason?: 'stop' | 'tool-calls' | 'length';
}

// 脚本化模型：离线、确定性，能让案例覆盖“工具调用 → 再请求 → 最终回答”的完整链路。
export class ScriptedProvider {
  id: string;
  models: string[];
  script: ProviderResponse[];
  cursor = 0;
  delayMs: number;
  requests: any[] = [];
  crashAt: number[] = [];
  tokensUsed = 0;

  constructor(options: { id?: string; models?: string[]; script: ProviderResponse[]; delayMs?: number }) {
    this.id = options.id ?? 'scripted';
    this.models = options.models ?? ['scripted/scripted-1'];
    this.script = options.script;
    this.delayMs = options.delayMs ?? 0;
  }

  async complete(request: any): Promise<ProviderResponse & { usage: { input: number; output: number } }> {
    this.requests.push(clone({
      model: request.model,
      system: request.system,
      tools: (request.tools ?? []).map((tool: any) => tool.name),
      messages: (request.messages ?? []).map((message: any) => ({
        role: message.role,
        text: truncate(message.text ?? JSON.stringify(message.toolResults ?? message.toolCalls ?? ''), 160),
      })),
    }));
    if (this.delayMs) await new Promise((resolve) => setTimeout(resolve, this.delayMs));
    if (this.crashAt.includes(this.cursor)) throw new Error('simulated process crash');
    const turn = this.script[this.cursor] ?? { text: '(script exhausted)' };
    this.cursor += 1;
    const input = estimateTokens(JSON.stringify(request.messages ?? []));
    const output = estimateTokens(JSON.stringify(turn));
    this.tokensUsed += input + output;
    return {
      text: turn.text,
      toolCalls: turn.toolCalls ?? [],
      finishReason: turn.toolCalls?.length ? 'tool-calls' : 'stop',
      usage: { input, output },
    };
  }
}

// 真实 OpenCode 有一个 claude-agent provider：把自己的工具通过进程内 MCP server 暴露给 Claude Code。
export function buildClaudeAgentEnvelope(input: {
  agentPrompt: string;
  instructions: string;
  openCodeTools: { name: string; description: string }[];
  model: string;
}) {
  return {
    model: input.model,
    system: [
      'You are running inside OpenCode (the host process owns permissions and context).',
      `Agent role: ${input.agentPrompt}`,
      input.instructions,
    ].join('\n'),
    // Claude Code 自带的部分全部关闭，只允许 mcp__opencode__* 工具
    claudeCodeBuiltins: [],
    skills: [],
    hooks: 'disabled',
    permissionMode: 'dontAsk',
    allowedTools: input.openCodeTools.map((tool) => `mcp__opencode__${tool.name}`),
    inProcessMcpServer: 'opencode',
    totals: { tools: input.openCodeTools.length },
  };
}

// 进程内的“外来 agent”：按脚本先调一个 OpenCode 工具再回答，用来验证桥接面。
export async function runClaudeAgentBridge(input: {
  envelope: ReturnType<typeof buildClaudeAgentEnvelope>;
  callTool: (name: string, args: any) => Promise<string>;
}) {
  const firstAllowed = input.envelope.allowedTools[0] ?? 'mcp__opencode__read';
  const toolName = firstAllowed.replace('mcp__opencode__', '');
  const output = await input.callTool(toolName, { path: 'README.md' });
  return { toolCalled: firstAllowed, output, text: `Claude Agent finished after reading via ${firstAllowed}` };
}