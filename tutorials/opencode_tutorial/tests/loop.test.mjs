import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { existsSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

describe('drain / step 循环', () => {
  it('纯文本回答：1 个 step 结束，finish=stop', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode();
    rt.registerProvider(new ScriptedProvider({ id: 'm', models: ['scripted/x'], script: [{ text: 'hello' }] }));
    const session = rt.store.create({ model: 'scripted/x' });
    const result = await rt.runner.send(session.id, 'hi');
    assert.deepEqual({ finish: result.finish, steps: result.steps, assistantText: result.assistantText, toolCalls: result.toolCalls }, { finish: 'stop', steps: 1, assistantText: 'hello', toolCalls: 0 });
    const types = rt.hub.log.map((event) => event.type);
    assert.ok(types.indexOf('session.busy') < types.indexOf('session.idle'));
  });

  it('工具调用让循环多走一步，工具结果写入 tool 消息', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });
    const provider = new ScriptedProvider({ id: 'm', models: ['scripted/x'], script: [{ toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] }, { text: 'done' }] });
    rt.registerProvider(provider);
    const session = rt.store.create({ model: 'scripted/x' });
    const result = await rt.runner.send(session.id, 'read it');
    assert.equal(result.steps, 2);
    assert.equal(result.toolCalls, 1);
    assert.deepEqual(rt.store.get(session.id).messages.map((message) => message.role), ['user', 'assistant', 'tool', 'assistant']);
    assert.equal(provider.requests[1].messages.some((message) => message.role === 'tool'), true);
  });

  it('maxSteps 到顶后返回 finish=step_limit 并发出 session.step_limit', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode({ maxSteps: 2 });
    rt.registerProvider(new ScriptedProvider({
      id: 'm', models: ['scripted/loop'],
      script: [
        { toolCalls: [{ name: 'echo_a', input: {} }] },
        { toolCalls: [{ name: 'echo_b', input: {} }] },
        { text: 'never reached' },
      ],
    }));
    const session = rt.store.create({ model: 'scripted/loop' });
    const result = await rt.runner.send(session.id, 'loop');
    assert.equal(result.finish, 'step_limit');
    assert.equal(result.steps, 2);
    assert.equal(rt.hub.log.filter((event) => event.type === 'session.step_limit').length, 1);
  });

  it('同一会话并发 drain 会抛错，running 集合在结束后清空', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode();
    rt.registerProvider(new ScriptedProvider({ id: 'm', models: ['scripted/x'], delayMs: 10, script: [{ text: 'ok' }] }));
    const session = rt.store.create({ model: 'scripted/x' });
    const running = rt.runner.drain(session.id, { force: true });
    await assert.rejects(() => rt.runner.drain(session.id, { force: true }), /已在运行/);
    await running;
    assert.equal(rt.runner.running.has(session.id), false);
  });

  it('崩溃恢复：provider 抛错后 journal 记录停在 delivered，新进程 recover 继续跑完', async () => {
    resetIdCounter();
    const journalFile = join(tmpdir(), `mini-oc-journal-${Date.now()}.json`);
    if (existsSync(journalFile)) rmSync(journalFile);
    try {
      const rt = await createMiniOpenCode({ journalFile, model: 'scripted/x' });
      const crashing = new ScriptedProvider({ id: 'crash', models: ['scripted/x'], script: [{ text: 'never' }] });
      crashing.crashAt = [0];
      rt.registerProvider(crashing);
      const session = rt.store.create({ model: 'scripted/x' });
      let error = '';
      try { await rt.runner.send(session.id, 'finish after restart'); } catch (caught) { error = caught.message; }
      assert.equal(error, 'simulated process crash');
      assert.deepEqual(rt.journal.pending().map((item) => item.state), ['delivered']);
      assert.equal(rt.runner.running.has(session.id), false);

      const rt2 = await createMiniOpenCode({ journalFile, model: 'scripted/x' });
      rt2.registerProvider(new ScriptedProvider({ id: 'recovered', models: ['scripted/x'], script: [{ text: 'recovered and finished' }] }));
      const recovered = await rt2.runner.recover();
      assert.deepEqual(recovered.resumed, [session.id]);
      const restored = [...rt2.store.sessions.values()][0];
      assert.deepEqual(restored.messages.map((message) => message.role), ['user', 'assistant']);
      assert.equal(restored.messages[1].parts[0].text, 'recovered and finished');
      assert.equal(rt2.journal.pending().length, 0);
    } finally {
      if (existsSync(journalFile)) rmSync(journalFile);
    }
  });

  it('prompt 在会话空闲时同步启动 drain 并返回 done promise', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode();
    rt.registerProvider(new ScriptedProvider({ id: 'm', models: ['scripted/x'], script: [{ text: 'a' }] }));
    const session = rt.store.create({ model: 'scripted/x' });
    const prompt = await rt.runner.prompt(session.id, 'hi');
    assert.equal(prompt.queued, false);
    const result = await prompt.done;
    assert.equal(result.assistantText, 'a');
  });
});