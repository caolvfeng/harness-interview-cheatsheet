import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  MockLLM,
  compactMessages,
  createAssistantMessage,
  createModel,
  createSystemMessage,
  createUserMessage,
  estimateContextTokens,
  estimateTokens,
  findCutPoint,
  shouldCompact,
} from '../src/mini_pi/index.ts';

function sampleMessages() {
  return [
    createSystemMessage('你是工程助手。'),
    createUserMessage('第一轮任务：修改 stats 脚本并补测试。'.repeat(4)),
    createAssistantMessage([{ type: 'text', text: '已分析 stats.ts 并在空数组时返回 0。'.repeat(3) }]),
    createUserMessage('第二轮任务：说明改动与边界。'.repeat(4)),
    createAssistantMessage([{ type: 'text', text: '已补 3 个测试并记录输入边界。'.repeat(3) }]),
    createUserMessage('第三轮：运行检查。'),
    createAssistantMessage([{ type: 'text', text: '检查已通过。' }]),
  ];
}

test('estimateTokens：CJK 按 1 token、ASCII 按 4 字符 1 token', () => {
  assert.equal(estimateTokens('abcd'), 1);
  assert.equal(estimateTokens('你好'), 2);
  assert.ok(estimateContextTokens(sampleMessages()) > 0);
});

test('shouldCompact：严格大于 contextWindow - reserveTokens 才触发', () => {
  const settings = { reserveTokens: 20, keepRecentMessages: 2 };
  assert.equal(shouldCompact(81, 100, settings), true);
  assert.equal(shouldCompact(80, 100, settings), false);
  assert.equal(shouldCompact(80.0002, 100.0001, { reserveTokens: 20.0001, keepRecentMessages: 2 }), true);
  assert.equal(shouldCompact(80, 100.0001, { reserveTokens: 20.0001, keepRecentMessages: 2 }), false);
  assert.equal(shouldCompact(79, 100, settings), false);
  assert.equal(shouldCompact(10, 30000), false);
});

test('findCutPoint：保留最近若干消息并对齐到 user 边界', () => {
  const messages = sampleMessages();
  const cut = findCutPoint(messages, 2);
  assert.equal(messages[cut].role, 'user');
  assert.equal(messages.slice(cut).length, 2);
});

test('compactMessages：超过阈值时生成摘要并替换旧消息，保留 system 与最近消息', async () => {
  const model = createModel({ contextWindow: 120, maxTokens: 64 });
  const messages = sampleMessages();
  const llm = new MockLLM([{ text: '## 目标\n改造 stats.ts\n## 待办与下一步\n运行检查' }]);
  const result = await compactMessages({
    messages,
    model,
    streamFn: llm.streamFn,
    settings: { reserveTokens: 20, keepRecentMessages: 2 },
  });
  assert.equal(result.compacted, true);
  assert.equal(result.reason, 'compacted');
  assert.ok(result.tokensAfter < result.tokensBefore);
  assert.equal(result.messages[0].role, 'system');
  assert.equal(result.messages[1].role, 'user');
  assert.ok(result.messages[1].role === 'user' && result.messages[1].content.startsWith('[上下文压缩摘要]'));
  assert.ok(result.messages.some((m) => m.role === 'user' && m.content.includes('第三轮')));
  assert.equal(result.messages.filter((m) => m.role === 'system').length, 1);
  assert.equal(llm.callCount, 1);
  assert.ok(llm.requests[0].messages[0].role === 'user' && llm.requests[0].messages[0].content.includes('<conversation>'));
});

test('compactMessages：低于阈值原样返回，摘要失败时不丢历史', async () => {
  const model = createModel({ contextWindow: 100000, maxTokens: 64 });
  const messages = sampleMessages();
  const below = await compactMessages({ messages, model, streamFn: new MockLLM([]).streamFn });
  assert.equal(below.compacted, false);
  assert.equal(below.reason, 'below_threshold');
  assert.equal(below.messages.length, messages.length);

  const tinyModel = createModel({ contextWindow: 80, maxTokens: 32 });
  const failing = new MockLLM([{ stopReason: 'error', errorMessage: '模型不可用' }]);
  const failed = await compactMessages({
    messages,
    model: tinyModel,
    streamFn: failing.streamFn,
    settings: { reserveTokens: 10, keepRecentMessages: 2 },
  });
  assert.equal(failed.compacted, false);
  assert.equal(failed.reason, 'summary_failed');
  assert.equal(failed.messages.length, messages.length);
});