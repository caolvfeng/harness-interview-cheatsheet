import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import {
  MODELS_SNAPSHOT, loadModelsDev, resolveModel, encodeChatRequest,
  buildClaudeAgentEnvelope, runClaudeAgentBridge, ScriptedProvider, resetIdCounter,
  createMiniOpenCode,
} from '../mini_opencode/index.ts';

describe('models.dev 回退链与解析', () => {
  it('断网时走内嵌快照，并记录每次尝试', async () => {
    const loaded = await loadModelsDev({ network: async () => { throw new Error('offline'); } });
    assert.equal(loaded.source, 'snapshot');
    assert.deepEqual(loaded.attempts, ['cache:miss', 'snapshot:hit', 'network:failed(offline)']);
    assert.ok(loaded.data.providers.openai);
  });

  it('有缓存时直接用缓存，不再碰网络', async () => {
    let networkCalled = false;
    const loaded = await loadModelsDev({ cache: MODELS_SNAPSHOT, network: async () => { networkCalled = true; return MODELS_SNAPSHOT; } });
    assert.equal(loaded.source, 'cache');
    assert.equal(networkCalled, false);
  });

  it('resolveModel 返回 provider/model/protocol，未知模型返回 null 或抛错', () => {
    const claude = resolveModel(MODELS_SNAPSHOT, 'anthropic/claude-sonnet-5-5');
    assert.equal(claude.protocol, 'anthropic-messages');
    assert.equal(claude.model.contextWindow, 200000);
    assert.equal(resolveModel(MODELS_SNAPSHOT, 'openai/gpt-5-codex').protocol, 'openai-responses');
    assert.equal(resolveModel(MODELS_SNAPSHOT, 'deepseek/deepseek-v4').protocol, 'openai-chat');
    let threw = false;
    let missing = null;
    try { missing = resolveModel(MODELS_SNAPSHOT, 'nope/unknown'); } catch { threw = true; }
    assert.ok(threw || missing === null || missing === undefined);
  });
});

describe('wire 编码：同一份输入，三种协议三种形状', () => {
  const input = {
    system: 'You are OpenCode.',
    messages: [
      { role: 'user', text: 'read a.txt' },
      { role: 'assistant', text: 'sure', toolCalls: [{ callID: 'c1', name: 'read', input: { path: 'a.txt' } }] },
      { role: 'tool', toolResults: [{ callID: 'c1', name: 'read', output: 'alpha' }] },
    ],
    tools: [{ name: 'read', description: 'Read a file', input: { type: 'object', properties: { path: { type: 'string' } } } }],
  };

  it('openai-chat：system 作为第一条 message，工具是 tools[].function.parameters', () => {
    const body = encodeChatRequest({ ...input, protocol: 'openai-chat', model: 'gpt-4.1' });
    assert.equal(body.messages[0].role, 'system');
    assert.deepEqual(Object.keys(body.tools[0].function).sort(), ['description', 'name', 'parameters']);
    assert.equal(body.messages.some((message) => message.role === 'tool'), true);
  });

  it('anthropic-messages：system 在顶层，工具用 input_schema，tool_result 进 user 的 content 块', () => {
    const body = encodeChatRequest({ ...input, protocol: 'anthropic-messages', model: 'claude-sonnet-5-5' });
    assert.equal(body.system, 'You are OpenCode.');
    assert.equal(body.messages[0].role, 'user');
    assert.deepEqual(Object.keys(body.tools[0]).sort(), ['description', 'input_schema', 'name']);
    const blocks = body.messages.flatMap((message) => message.content ?? []);
    assert.equal(blocks.some((block) => block.type === 'tool_use'), true);
    assert.equal(blocks.some((block) => block.type === 'tool_result'), true);
  });

  it('openai-responses：instructions 顶层 + input 列表', () => {
    const body = encodeChatRequest({ ...input, protocol: 'openai-responses', model: 'gpt-5-codex' });
    assert.equal(body.instructions, 'You are OpenCode.');
    assert.ok(Array.isArray(body.input));
    assert.equal(typeof body.model, 'string');
  });
});

describe('外来 agent 形态：Claude Agent envelope 与桥接', () => {
  it('envelope 声明在 OpenCode 内运行、禁用 Claude Code 自带件，工具经进程内 MCP 暴露', async () => {
    const envelope = buildClaudeAgentEnvelope({
      agentPrompt: 'You are a reviewer.',
      instructions: 'Project rule: run tests.',
      openCodeTools: [{ name: 'read', description: 'Read' }, { name: 'shell', description: 'Shell' }],
      model: 'claude-sonnet-5-5',
    });
    assert.ok(envelope.system.startsWith('You are running inside OpenCode'));
    assert.deepEqual(envelope.claudeCodeBuiltins, []);
    assert.deepEqual(envelope.allowedTools, ['mcp__opencode__read', 'mcp__opencode__shell']);
    assert.equal(envelope.hooks, 'disabled');
    assert.equal(envelope.permissionMode, 'dontAsk');

    const seen = [];
    const bridge = await runClaudeAgentBridge({ envelope, callTool: async (name, args) => { seen.push(name); return `(mcp) ${name} ${JSON.stringify(args)}`; } });
    assert.equal(bridge.toolCalled, 'mcp__opencode__read');
    assert.equal(seen.length >= 1, true);
    assert.ok(bridge.output.includes('(mcp)'));
  });

  it('ScriptedProvider 记录请求摘要且按游标消费脚本', async () => {
    resetIdCounter();
    const provider = new ScriptedProvider({ id: 'p', models: ['scripted/x'], script: [{ text: 'one' }, { text: 'two' }] });
    const rt = await createMiniOpenCode();
    rt.registerProvider(provider);
    const session = rt.store.create({ model: 'scripted/x' });
    await rt.runner.send(session.id, 'first');
    await rt.runner.send(session.id, 'second');
    assert.equal(provider.requests.length, 2);
    assert.equal(provider.cursor, 2);
    assert.equal(provider.requests[0].model, 'scripted/x');
    assert.ok(provider.requests[1].messages.length > provider.requests[0].messages.length);
  });
});