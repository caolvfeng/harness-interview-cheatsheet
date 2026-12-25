// 第 6 章：模型客户端——Responses 流式事件、wire 编码与 Provider 路由。
// 内核只认识 ModelClient.complete(request)；同一份请求在线上长什么样、事件如何流、响应如何记账，都在这一层。
import {
  resetIdCounter,
  ProviderRegistry,
  ScriptedModel,
  toResponsesRequest,
  estimateRequestTokens,
  SHELL_SPEC,
  APPLY_PATCH_SPEC,
} from '../mini_codex/index.ts';

export const name = '06_model_stream';

export async function run() {
  resetIdCounter();

  // 1) 构造一份典型请求：系统指令 + 用户消息 + 上一次工具调用与结果 + 两个工具 schema
  const request = {
    model: 'gpt-5-codex',
    instructions: 'You are a coding agent operating inside a sandboxed workspace.',
    input: [
      { type: 'message', role: 'user', text: 'read a.txt' },
      { type: 'function_call', callId: 'call_001_1', name: 'shell', arguments: '{"command":"cat a.txt"}' },
      { type: 'function_call_output', callId: 'call_001_1', output: 'hello' },
    ],
    tools: [SHELL_SPEC, APPLY_PATCH_SPEC],
  };

  // 2) wire 编码：统一请求 → Responses API 载荷（字段名与嵌套形状是关键）
  const wire = toResponsesRequest(request);
  const wireSummary = {
    topLevelKeys: Object.keys(wire),
    inputTypes: wire.input.map((item) => item.type ?? `message:${item.role}`),
    firstInputContentKeys: Object.keys(wire.input[0].content[0]).sort(),
    toolShapeKeys: Object.keys(wire.tools[0]).sort(),
    stream: wire.stream,
    parallelToolCalls: wire.parallel_tool_calls,
  };
  const estimatedInputTokens = estimateRequestTokens(request);

  // 3) 一次流式响应：推理增量 → 文本增量 → function_call → completed(usage)
  const model = new ScriptedModel({
    id: 'openai-responses',
    models: ['gpt-5-codex'],
    script: [
      { reasoning: '先看文件内容', text: 'let me read it', toolCalls: [{ name: 'shell', arguments: { command: 'cat a.txt' } }] },
      { text: 'done reading' },
    ],
  });
  const registry = new ProviderRegistry();
  registry.register(model);
  registry.register(new ScriptedModel({ id: 'compat-gateway', models: ['local/llama'], script: [{ text: 'hi' }] }));

  const first = await model.complete(request);
  const eventCounts = {};
  for (const event of first.events) eventCounts[event.type] = (eventCounts[event.type] ?? 0) + 1;
  const replayedText = first.events.filter((event) => event.type === 'output_text_delta').map((event) => event.delta).join('');

  // 4) Provider 路由：模型字符串决定落到哪个客户端；未注册模型直接报错
  const routed = {
    'gpt-5-codex': registry.forModel('gpt-5-codex').id,
    'local/llama': registry.forModel('local/llama').id,
    providers: registry.list(),
  };
  let unknownModelError = '';
  try {
    registry.forModel('missing-model');
  } catch (error) {
    unknownModelError = error.message;
  }

  // 5) 失败路径：第二次调用时模型崩溃 → complete 抛错，由 loop 转成 turn failed
  const crashing = new ScriptedModel({ id: 'flaky', models: ['flaky'], script: [{ text: 'first ok' }, { text: 'never' }] });
  crashing.crashAt = [1];
  await crashing.complete({ ...request, model: 'flaky' });
  let crashError = '';
  try {
    await crashing.complete({ ...request, model: 'flaky' });
  } catch (error) {
    crashError = error.message;
  }

  return {
    wire: wireSummary,
    estimatedInputTokens,
    stream: {
      eventCounts,
      text: first.text,
      reasoning: first.reasoning,
      toolCalls: first.toolCalls,
      finishReason: first.finishReason,
      usage: first.usage,
      deltasReconstructText: replayedText === first.text,
      modelRequestsRecorded: model.requests.length,
    },
    routing: { ...routed, unknownModelError },
    failure: { crashError, recordedCalls: crashing.callCount },
    lesson: 'Provider 层把「内核要什么」翻译成「某家 API 长什么样」：Responses 载荷、delta 流与 usage 都收敛在 ModelClient 后面，换供应商是换客户端而不是改循环',
  };
}