import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { mkdtempSync, existsSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  ContextService, GPT_PROMPT, ANTHROPIC_EXTRA, pickModelPrompt, registerPerModelPromptPlugin, HookBus,
  compactionCeiling, shouldCompact, compactSession, ToolOutputStore, DEFAULT_COMPACTION, SessionStore,
  createMiniOpenCode, ScriptedProvider, resetIdCounter,
} from '../mini_opencode/index.ts';

describe('ContextService：指令源、哈希增量与 per-model 提示词', () => {
  it('set 同值返回 false，变化返回 true；renderBaseline 包成 <source>', () => {
    const context = new ContextService();
    assert.equal(context.set('date', '2026-12-23'), true);
    assert.equal(context.set('date', '2026-12-23'), false);
    assert.equal(context.set('date', '2026-12-24'), true);
    assert.ok(context.renderBaseline().includes('<source name="date">\n2026-12-24\n</source>'));
  });

  it('reconcile 首轮报告全部源，内容不变则 changed 为空，变了只报变化的源', () => {
    const context = new ContextService();
    context.set('AGENTS.md:/project/AGENTS.md', 'rule A');
    context.set('date', '2026-12-23');
    const meta = {};
    assert.deepEqual(context.reconcile(meta).changed.sort(), ['AGENTS.md:/project/AGENTS.md', 'date']);
    assert.deepEqual(context.reconcile(meta).changed, []);
    context.set('AGENTS.md:/project/AGENTS.md', 'rule B');
    assert.deepEqual(context.reconcile(meta).changed, ['AGENTS.md:/project/AGENTS.md']);
  });

  it('collectAgentsMd 由外到内收集多级 AGENTS.md', () => {
    const context = new ContextService();
    const files = new Map([['/AGENTS.md', 'root'], ['/project/AGENTS.md', 'project']]);
    context.collectAgentsMd(files, '/project/src');
    const baseline = context.renderBaseline();
    assert.ok(baseline.indexOf('root') < baseline.indexOf('project'));
  });

  it('registerPerModelPromptPlugin：gpt-5 换主提示词，claude 追加提示，gpt-4 不动', async () => {
    const payloadFor = async (model) => {
      const hooks = new HookBus();
      registerPerModelPromptPlugin(hooks);
      const payload = { model, agent: {}, systemParts: [{ kind: 'base', text: 'base' }] };
      await hooks.run('session', 'context', payload);
      return payload.systemParts;
    };
    assert.equal((await payloadFor('openai/gpt-5-codex'))[0].text, GPT_PROMPT);
    const claude = await payloadFor('anthropic/claude-sonnet-5-5');
    assert.equal(claude[0].text, 'base');
    assert.equal(claude[1].text, ANTHROPIC_EXTRA);
    assert.deepEqual((await payloadFor('openai/gpt-4.1')).map((part) => part.text), ['base']);
    assert.equal(pickModelPrompt('anthropic/claude-sonnet-5-5').template, 'default');
  });

  it('带自定义 system 的 agent 不被 per-model 插件覆盖', async () => {
    const rt = await createMiniOpenCode();
    rt.addAgent({ id: 'custom', name: 'custom', mode: 'all', system: 'CUSTOM PROMPT' });
    rt.registerProvider(new ScriptedProvider({ id: 'p', models: ['openai/gpt-5-codex'], script: [{ text: 'ok' }] }));
    const session = rt.store.create({ agent: 'custom', model: 'openai/gpt-5-codex' });
    await rt.runner.send(session.id, 'hi');
    assert.ok(rt.runner.deps.getProvider('openai/gpt-5-codex').requests[0].system.startsWith('CUSTOM PROMPT'));
  });
});

describe('压缩与工具输出落盘', () => {
  it('compactionCeiling：默认 buffer 取 15% 窗口和 16000 的较大者', () => {
    assert.equal(compactionCeiling(128000, DEFAULT_COMPACTION), 128000 - 19200);
    assert.equal(compactionCeiling(300, { auto: true, buffer: 120, keepTokens: 80 }), 180);
    assert.equal(shouldCompact(179, 300, { auto: true, buffer: 120, keepTokens: 80 }), false);
    assert.equal(shouldCompact(180, 300, { auto: true, buffer: 120, keepTokens: 80 }), true);
    assert.equal(shouldCompact(9999, 300, { auto: false, buffer: 120, keepTokens: 80 }), false);
  });

  it('compactSession：保留尾部、丢弃前部，摘要含七个字段，二次压缩合并旧 checkpoint', () => {
    resetIdCounter();
    const store = new SessionStore();
    const session = store.create({ model: 'x' });
    const settings = { auto: true, buffer: 120, keepTokens: 80 };
    store.addMessage(session.id, 'user', [{ type: 'text', text: 'Build a CLI. ' + 'x'.repeat(360) }]);
    store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'Plan: create cli.js. ' + 'y'.repeat(360) }]);
    store.addMessage(session.id, 'user', [{ type: 'text', text: 'Add --loud. ' + 'z'.repeat(180) }]);
    store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'Added in cli.js. ' + 'w'.repeat(180) }]);
    const first = compactSession(session, { window: 300, settings });
    assert.equal(first.compacted, true);
    assert.equal(first.droppedMessages, 2);
    assert.equal(first.keptMessages, 2);
    for (const field of ['Objective', 'Requirements', 'Decisions', 'Work State', 'Next Move', 'Relevant Files', 'Important Context']) {
      assert.ok(first.summary.includes(`${field}:`), `缺少字段 ${field}`);
    }
    store.addMessage(session.id, 'user', [{ type: 'text', text: 'Add tests. ' + 'a'.repeat(380) }]);
    store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'Tests added. ' + 'b'.repeat(380) }]);
    const second = compactSession(session, { window: 300, settings });
    assert.equal(second.rounds, 2);
    assert.equal(second.summary.split('\n')[0], '[merged checkpoint: newer history wins]');
  });

  it('ToolOutputStore：超 2000 行时头尾各留 1000 行并落盘，未超限原样返回', () => {
    const dir = mkdtempSync(join(tmpdir(), 'mini-oc-'));
    try {
      const store = new ToolOutputStore({ dir, displayPrefix: 'outputs/spill' });
      const big = Array.from({ length: 2500 }, (_, i) => `line ${i + 1}: payload`).join('\n');
      const result = store.process(big);
      assert.equal(result.truncated, true);
      assert.equal(result.originalLines, 2500);
      assert.equal(result.spilledPath.startsWith('outputs/spill/'), true);
      assert.equal(existsSync(join(dir, result.spilledPath.split('/').pop())), true);
      assert.ok(result.content.startsWith('line 1: payload'));
      assert.ok(result.content.includes('line 2500: payload'));
      assert.ok(result.content.includes('500 lines omitted'));
      const small = store.process('a\nb');
      assert.equal(small.truncated, false);
      assert.equal(small.content, 'a\nb');
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});