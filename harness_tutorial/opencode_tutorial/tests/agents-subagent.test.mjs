import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import {
  builtinAgents, parseAgentMarkdown, agentRules, resolveAgent, sessionDepth, deriveChildRules,
  DEFAULT_RULES, evaluate, createMiniOpenCode, ScriptedProvider, resetIdCounter,
} from '../mini_opencode/index.ts';

describe('Agent 即数据', () => {
  it('内置 7 个 agent：build/plan/general/explore + 3 个隐藏的摘要类', () => {
    const agents = builtinAgents();
    assert.equal(agents.length, 7);
    assert.deepEqual(agents.filter((agent) => agent.hidden).map((agent) => agent.id), ['compaction', 'title', 'summary']);
    assert.equal(agents.find((agent) => agent.id === 'build').mode, 'primary');
    assert.equal(agents.find((agent) => agent.id === 'explore').mode, 'subagent');
  });

  it('parseAgentMarkdown 解析 frontmatter 的 description/mode/model/permissions，正文变成 system', () => {
    const text = [
      '---',
      'description: reviewer',
      'mode: subagent',
      'model: scripted/reviewer',
      'permissions: [{"action":"edit","resource":"*","effect":"deny"}]',
      '---',
      'You are a careful reviewer.',
    ].join('\n');
    const agent = parseAgentMarkdown(text, 'reviewer');
    assert.equal(agent.description, 'reviewer');
    assert.equal(agent.mode, 'subagent');
    assert.equal(agent.model, 'scripted/reviewer');
    assert.equal(agent.system, 'You are a careful reviewer.');
    assert.equal(evaluate(agentRules(agent, DEFAULT_RULES), 'edit', '/a'), 'deny');
  });

  it('resolveAgent 未知 ID 抛 agent_not_found；sessionDepth 沿 parentID 计数', () => {
    const map = new Map([['a', { id: 'a' }]]);
    assert.equal(resolveAgent(map, 'a').id, 'a');
    assert.throws(() => resolveAgent(map, 'zzz'), (error) => error.code === 'agent_not_found');
    const parents = { c: 'b', b: 'a' };
    assert.equal(sessionDepth((id) => parents[id], 'a'), 0);
    assert.equal(sessionDepth((id) => parents[id], 'b'), 1);
    assert.equal(sessionDepth((id) => parents[id], 'c'), 2);
  });

  it('deriveChildRules：子代理在父规则基础上再被 agent 规则收窄', () => {
    const child = deriveChildRules(DEFAULT_RULES, [{ action: 'shell', resource: '*', effect: 'deny' }]);
    assert.equal(evaluate(child, 'shell', 'echo hi'), 'deny');
    assert.equal(evaluate(child, 'edit', '/project/a'), 'allow');
  });
});

describe('subagent：后台 job、子会话收窄、深度与角色守卫、结果回灌', () => {
  it('父会话发起 reviewer 子代理，子跑完后 <subagent> 消息回到父会话并完成第二轮回答', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode({
      initialFiles: {
        '/project/README.md': '# demo',
        '/project/.opencode/agents/reviewer.md': [
          '---',
          'description: Read-only code reviewer subagent',
          'mode: subagent',
          'model: scripted/reviewer',
          'permissions: [{"action":"edit","resource":"*","effect":"deny"},{"action":"write","resource":"*","effect":"deny"},{"action":"shell","resource":"*","effect":"deny"}]',
          '---',
          'You are a careful code reviewer.',
        ].join('\n'),
      },
    });
    const main = new ScriptedProvider({
      id: 'main-provider', models: ['scripted/main'], delayMs: 25,
      script: [
        { toolCalls: [{ name: 'subagent', input: { agent: 'reviewer', prompt: 'review README.md' } }] },
        { text: 'waiting' },
        { text: 'got subagent result' },
      ],
    });
    const reviewer = new ScriptedProvider({
      id: 'reviewer-provider', models: ['scripted/reviewer'],
      script: [{ toolCalls: [{ name: 'read', input: { path: 'README.md' } }] }, { text: 'review OK: no issues' }],
    });
    rt.registerProvider(main);
    rt.registerProvider(reviewer);
    rt.subagentProviderID = 'reviewer-provider';

    const parent = rt.store.create({ model: 'scripted/main' });
    const result = await rt.runner.send(parent.id, 'please review README');
    assert.equal(result.assistantText, 'got subagent result');

    const child = [...rt.store.sessions.values()].find((session) => session.parentID === parent.id);
    assert.equal(child.agent, 'reviewer');
    assert.equal(child.model, 'scripted/reviewer');
    assert.equal(evaluate(child.permissionRules, 'shell', 'rm -rf /'), 'deny');
    assert.ok(reviewer.requests[0].messages[0].text.startsWith('You are a subagent spawned by another session.'));
    const injected = rt.store.get(parent.id).messages.find((message) => message.role === 'user' && String(message.parts[0].text).startsWith('<subagent'));
    assert.ok(injected.parts[0].text.includes('review OK: no issues'));
    const events = rt.hub.log.map((event) => event.type);
    assert.ok(events.includes('session.subagent.started') && events.includes('session.subagent.result'));
  });

  it('子代理不能再开子代理（深度默认 1），primary agent 不能当子代理', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode();
    const parent = rt.store.create({ model: 'scripted/x' });
    const child = rt.store.create({ model: 'scripted/x', parentID: parent.id });
    await assert.rejects(() => rt.startSubagent({ parentSessionID: child.id, agent: 'general', prompt: 'nested' }), (error) => error.code === 'subagent_depth');
    await assert.rejects(() => rt.startSubagent({ parentSessionID: parent.id, agent: 'build', prompt: 'x' }), (error) => error.code === 'agent_not_subagent');
  });

  it('父规则 deny subagent 时，子代理启动被权限拒绝', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode();
    const parent = rt.store.create({ model: 'scripted/x', permissionRules: [{ action: 'subagent', resource: '*', effect: 'deny' }] });
    await assert.rejects(() => rt.startSubagent({ parentSessionID: parent.id, agent: 'general', prompt: 'x' }), (error) => error.code === 'permission_denied');
  });
});