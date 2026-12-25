import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { Session, SessionRegistry } from '../mini_dsh/session.ts';

describe('Session 事件日志', () => {
  it('append 保存不可变事实事件', () => {
    const session = new Session('s1');
    const event = session.append('user/message', { content: 'hi' });
    assert.equal(event.type, 'user/message');
    assert.equal(session.events.length, 1);
    assert.equal(session.events[0], event);
  });

  it('deriveMessages 投影系统、用户、助手和工具消息', () => {
    const session = new Session('s2');
    session.append('system/message', { content: 'sys' });
    session.append('user/message', { content: 'user' });
    session.append('assistant/message', { content: 'assistant', toolCalls: [] });
    session.append('tool/result', { toolCallId: 'c1', toolName: 'echo', content: 'tool' });
    assert.deepEqual(session.deriveMessages().map((m) => m.role), ['system', 'user', 'assistant', 'tool']);
  });

  it('compaction/summary 之后的事件重新投影', () => {
    const session = new Session('s3');
    session.append('user/message', { content: 'old' });
    session.append('compaction/summary', { summary: 'old summary' });
    session.append('user/message', { content: 'new' });
    const messages = session.deriveMessages();
    assert.equal(messages.length, 2);
    assert.equal(messages[0].content, '历史摘要：old summary');
    assert.equal(messages[1].content, 'new');
  });

  it('fork 复制指定数量的事件且不共享 payload', () => {
    const session = new Session('s4');
    session.append('user/message', { content: 'a' });
    session.append('user/message', { content: 'b' });
    const fork = session.fork('s5', 1);
    assert.equal(fork.events.length, 1);
    fork.events[0].payload.content = 'changed';
    assert.equal(session.events[0].payload.content, 'a');
  });

  it('turn 事件不直接进入模型消息数组', () => {
    const session = new Session('s6');
    session.append('turn/start', {});
    session.append('turn/end', {});
    assert.equal(session.deriveMessages().length, 0);
  });

  it('SessionRegistry 可创建、读取和列出会话', () => {
    const registry = new SessionRegistry();
    const session = registry.create('s7');
    assert.equal(registry.get('s7'), session);
    assert.deepEqual(registry.list(), [session]);
  });
});
