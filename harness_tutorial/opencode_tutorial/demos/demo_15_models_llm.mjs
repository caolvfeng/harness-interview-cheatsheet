// 第 15 章：models.dev 回退链、两套 wire 编码、Claude Agent bridge 的外来 agent 形态。
import {
  loadModelsDev, resolveModel, encodeChatRequest, buildClaudeAgentEnvelope, runClaudeAgentBridge, resetIdCounter,
} from '../mini_opencode/index.ts';

export const name = '15_models_llm';

export async function run() {
  resetIdCounter();

  // 断网：network 抛错也不影响，内嵌快照兜底
  const offline = await loadModelsDev({ network: async () => { throw new Error('offline'); } });
  const cached = await loadModelsDev({ cache: offline.data });

  const claude = resolveModel(offline.data, 'anthropic/claude-sonnet-5-5');
  const gpt = resolveModel(offline.data, 'openai/gpt-5-codex');
  const deepseek = resolveModel(offline.data, 'deepseek/deepseek-v4');

  const input = {
    model: 'claude-sonnet-5-5',
    system: 'You are OpenCode.',
    messages: [
      { role: 'user', text: 'read a.txt' },
      { role: 'assistant', text: 'sure', toolCalls: [{ callID: 'call_1', name: 'read', input: { path: 'a.txt' } }] },
      { role: 'tool', toolResults: [{ callID: 'call_1', name: 'read', output: 'alpha' }] },
    ],
    tools: [{ name: 'read', description: 'Read a file', input: { type: 'object', properties: { path: { type: 'string' } } } }],
  };
  const openaiBody = encodeChatRequest({ ...input, protocol: 'openai-chat', model: 'gpt-5-codex' });
  const anthropicBody = encodeChatRequest({ ...input, protocol: 'anthropic-messages', model: 'claude-sonnet-5-5' });

  const envelope = buildClaudeAgentEnvelope({
    agentPrompt: 'You are a careful reviewer.',
    instructions: 'Project rule: run tests.',
    openCodeTools: [{ name: 'read', description: 'Read a file' }, { name: 'shell', description: 'Run a command' }],
    model: 'claude-sonnet-5-5',
  });
  const bridge = await runClaudeAgentBridge({
    envelope,
    callTool: async (name, args) => `(in-process MCP) ${name}(${JSON.stringify(args)}) -> '# OpenCode demo'`,
  });

  return {
    snapshotLoad: { source: offline.source, attempts: offline.attempts },
    cacheLoad: { source: cached.source, attempts: cached.attempts },
    resolved: {
      claude: { protocol: claude.protocol, npm: claude.provider.npm, api: claude.provider.api },
      gpt: { protocol: gpt.protocol, npm: gpt.provider.npm },
      deepseek: { protocol: deepseek.protocol, npm: deepseek.provider.npm },
    },
    wireDifference: {
      openaiChat: {
        topLevelKeys: Object.keys(openaiBody),
        systemPlacement: `messages[0].role=${openaiBody.messages[0].role}`,
        toolSchemaKey: Object.keys(openaiBody.tools[0].function),
        messageCount: openaiBody.messages.length,
      },
      anthropicMessages: {
        topLevelKeys: Object.keys(anthropicBody),
        systemPlacement: typeof anthropicBody.system === 'string' ? 'top-level system' : 'none',
        toolSchemaKey: Object.keys(anthropicBody.tools[0]),
        messageCount: anthropicBody.messages.length,
      },
    },
    claudeAgentBridge: {
      systemFirstLine: envelope.system.split('\n')[0],
      claudeCodeBuiltins: envelope.claudeCodeBuiltins.length,
      allowedTools: envelope.allowedTools,
      toolCalled: bridge.toolCalled,
      output: bridge.output,
    },
    lesson: '新增供应商是改 models.dev 数据；wire 协议、认证、成帧是四轴里的“协议/路由”两轴；claude-agent 把 Claude Code 当外部 runtime，工具经进程内 MCP 提供',
  };
}