import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { SessionStore, InboxService, createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

describe('SessionStore：会话、消息与 fork', () => {
  it('create 生成 ses_ 前缀 ID 并带默认 agent/model，get 不存在时抛 session_not_found', () => {
    resetIdCounter();
    const store = new SessionStore();
    const session = store.create({ title: 't' });
    assert.equal(session.id, 'ses_0001');
    assert.equal(session.agent, 'build');
    assert.equal(session.model, 'openai/gpt-5-codex');
    assert.throws(() => store.get('ses_9999'), (error) => error.code === 'session_not_found');
  });

  it('addMessage 追加消息并发出 message.added 事件', () => {
    resetIdCounter();
    const events = [];
    const store = new SessionStore((type, data) => events.push({ type, data }));
    const session = store.create();
    const message = store.addMessage(session.id, 'user', [{ type: 'text', text: 'hi' }]);
    assert.match(message.id, /^msg_\d{4}$/);
    assert.notEqual(message.id, session.id);
    assert.equal(session.messages.length, 1);
    assert.equal(events.some((event) => event.type === 'message.added' && event.data.role === 'user'), true);
  });

  it('fork 只复制到 upTo 为止，消息重新编号且 sessionID 指向新会话', () => {
    resetIdCounter();
    const store = new SessionStore();
    const source = store.create({ title: 'src' });
    const m1 = store.addMessage(source.id, 'user', [{ type: 'text', text: '1' }]);
    store.addMessage(source.id, 'assistant', [{ type: 'text', text: '2' }]);
    const forked = store.fork(source.id, m1.id);
    assert.equal(forked.parentID, source.id);
    assert.equal(forked.title, 'src (fork)');
    assert.equal(forked.messages.length, 1);
    assert.equal(forked.messages[0].sessionID, forked.id);
    assert.notEqual(forked.messages[0].id, m1.id);
    assert.equal(forked.meta.forkedFrom, source.id);
  });

  it('project：有 compaction 时投影成“一条摘要系统消息 + upTo 之后的尾部”', () => {
    resetIdCounter();
    const store = new SessionStore();
    const session = store.create();
    const first = store.addMessage(session.id, 'user', [{ type: 'text', text: 'old' }]);
    store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'kept' }]);
    assert.equal(store.project(session.id).length, 2);
    session.compaction = { summary: 'Objective: x', upTo: first.id, rounds: 1 };
    const projected = store.project(session.id);
    assert.equal(projected.length, 2);
    assert.equal(projected[0].role, 'system');
    assert.ok(projected[0].parts[0].text.includes('[compaction summary]'));
    assert.equal(projected[1].parts[0].text, 'kept');
  });

  it('restore 用原 ID 还原会话并发出 session.restored', () => {
    resetIdCounter();
    const events = [];
    const store = new SessionStore((type) => events.push(type));
    const restored = store.restore({ id: 'ses_0007', title: 'x' });
    assert.equal(restored.id, 'ses_0007');
    assert.equal(store.get('ses_0007'), restored);
    assert.ok(events.includes('session.restored'));
  });
});

describe('InboxService 与运行中的投递语义', () => {
  it('add 默认 steer 且 pending；pending(steer) 不含 queue；markDelivered 后消失', () => {
    resetIdCounter();
    const inbox = new InboxService();
    const steer = inbox.add({ sessionID: 's', text: 'now' });
    const queue = inbox.add({ sessionID: 's', text: 'later', delivery: 'queue', source: 'schedule:sch_001' });
    assert.equal(steer.delivery, 'steer');
    assert.equal(steer.source, 'user');
    assert.deepEqual(inbox.pending('s', 'steer').map((item) => item.text), ['now']);
    assert.equal(inbox.pending('s', 'all').length, 2);
    inbox.markDelivered(steer);
    assert.equal(inbox.pending('s', 'all').length, 1);
    assert.equal(queue.status, 'pending');
  });

  it('drain 运行中投递：prompt 返回 queued=true，空闲后并入同一 drain 的下一轮', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });
    rt.registerProvider(new ScriptedProvider({
      id: 'main', models: ['scripted/x'], delayMs: 15,
      script: [{ toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] }, { text: 'first body' }, { text: 'second body' }],
    }));
    const session = rt.store.create({ model: 'scripted/x' });
    const first = await rt.runner.prompt(session.id, 'initial');
    const steer = await rt.runner.prompt(session.id, 'steer input', { delivery: 'steer' });
    const queue = await rt.runner.prompt(session.id, 'queue input', { delivery: 'queue' });
    assert.equal(steer.queued, true);
    assert.equal(queue.queued, true);
    const result = await first.done;
    assert.equal(result.finish, 'stop');
    const users = rt.store.get(session.id).messages.filter((message) => message.role === 'user').map((message) => message.parts[0].text);
    assert.deepEqual(users, ['initial', 'steer input', 'queue input']);
    const phases = rt.hub.log.filter((event) => event.type === 'session.user').map((event) => `${event.data.delivery}@${event.data.phase}`);
    assert.ok(phases.includes('steer@boundary'));
    assert.ok(phases.includes('queue@idle'));
  });
});