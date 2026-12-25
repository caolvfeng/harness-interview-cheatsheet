import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  createAssistantMessage,
  createSystemMessage,
  createToolResultMessage,
  createUserMessage,
  getAssistantText,
  getMessageText,
  getToolCalls,
  EMPTY_USAGE,
} from '../src/mini_pi/messages.ts';

test('消息构造函数：字段与默认值', () => {
  const sys = createSystemMessage('你是助手', { tools: ['read', 'bash'] });
  assert.equal(sys.role, 'system');
  assert.equal(sys.content, '你是助手');
  assert.deepEqual(sys.tools, ['read', 'bash']);
  assert.equal(typeof sys.timestamp, 'number');

  const user = createUserMessage('你好');
  assert.equal(user.role, 'user');
  assert.equal(user.content, '你好');

  const assistant = createAssistantMessage([{ type: 'text', text: '好的' }]);
  assert.equal(assistant.role, 'assistant');
  assert.equal(assistant.stopReason, 'stop');
  assert.deepEqual(assistant.usage, EMPTY_USAGE);

  const result = createToolResultMessage('call_1', 'read', [{ type: 'text', text: '文件内容' }], {
    isError: false,
    durationMs: 12,
  });
  assert.equal(result.role, 'toolResult');
  assert.equal(result.toolCallId, 'call_1');
  assert.equal(result.toolName, 'read');
  assert.equal(result.isError, false);
  assert.equal(result.durationMs, 12);
});

test('usage：totalTokens 缺省时由各项相加', () => {
  const msg = createAssistantMessage([{ type: 'text', text: 'x' }], { usage: { input: 10, output: 5, cacheRead: 2 } });
  assert.equal(msg.usage.totalTokens, 17);
  const explicit = createAssistantMessage([], { usage: { input: 10, output: 5, totalTokens: 99 } });
  assert.equal(explicit.usage.totalTokens, 99);
});

test('getAssistantText 只拼接 text 块，忽略 thinking 与 toolCall', () => {
  const msg = createAssistantMessage([
    { type: 'thinking', thinking: '内部推理' },
    { type: 'text', text: '先读' },
    { type: 'text', text: '文件' },
    { type: 'toolCall', id: 'c1', name: 'read', arguments: { path: 'a.txt' } },
  ]);
  assert.equal(getAssistantText(msg), '先读文件');
});

test('getToolCalls 只取出 toolCall 块', () => {
  const msg = createAssistantMessage([
    { type: 'text', text: '调用两个工具' },
    { type: 'toolCall', id: 'c1', name: 'read', arguments: { path: 'a' } },
    { type: 'toolCall', id: 'c2', name: 'bash', arguments: { command: 'echo hi' } },
  ]);
  const calls = getToolCalls(msg);
  assert.deepEqual(
    calls.map((c) => [c.id, c.name]),
    [
      ['c1', 'read'],
      ['c2', 'bash'],
    ],
  );
});

test('getMessageText 覆盖四种角色', () => {
  assert.equal(getMessageText(createSystemMessage('系统')), '系统');
  assert.equal(getMessageText(createUserMessage('用户')), '用户');
  assert.equal(getMessageText(createAssistantMessage([{ type: 'text', text: '助手' }])), '助手');
  assert.equal(
    getMessageText(createToolResultMessage('c1', 'bash', [{ type: 'text', text: 'a' }, { type: 'text', text: 'b' }])),
    'a\nb',
  );
});