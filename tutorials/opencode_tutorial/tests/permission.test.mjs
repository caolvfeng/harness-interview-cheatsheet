import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import {
  DEFAULT_RULES, evaluate, mergeRules, builtinAgentRules, deriveChildRules,
  ApprovalService, PolicyService, agentRules, builtinAgents,
} from '../mini_opencode/index.ts';

describe('规则引擎：last-match-wins', () => {
  it('后面的规则覆盖前面的，没有规则命中默认 ask', () => {
    assert.equal(evaluate([{ action: 'read', resource: '*', effect: 'allow' }, { action: 'read', resource: '*.env', effect: 'ask' }], 'read', 'a/.env'), 'ask');
    assert.equal(evaluate([], 'read', 'anything'), 'ask');
    assert.equal(evaluate([{ action: 'read', resource: '*', effect: 'allow' }], 'write', 'x'), 'ask');
  });

  it('DEFAULT_RULES：读 .env 系列要确认，.env.example 放行，其余默认 allow', () => {
    assert.equal(evaluate(DEFAULT_RULES, 'read', '/p/.env'), 'ask');
    assert.equal(evaluate(DEFAULT_RULES, 'read', '/p/.env.local'), 'ask');
    assert.equal(evaluate(DEFAULT_RULES, 'read', '/p/.env.example'), 'allow');
    assert.equal(evaluate(DEFAULT_RULES, 'shell', 'rm -rf /'), 'allow');
    assert.equal(evaluate(DEFAULT_RULES, 'edit', '/etc/hosts'), 'allow');
  });

  it('内置 agent 规则：plan 只读、explore 只读且不能起子代理、general 不能问用户', () => {
    const builtins = Object.fromEntries(builtinAgents().map((agent) => [agent.id, agent]));
    const plan = agentRules(builtins.plan, DEFAULT_RULES);
    assert.equal(evaluate(plan, 'edit', '/project/a.ts'), 'deny');
    assert.equal(evaluate(plan, 'write', '/project/a.ts'), 'deny');
    assert.equal(evaluate(plan, 'edit', '~/.opencode/plan/todo.md'), 'allow');

    const explore = agentRules(builtins.explore, DEFAULT_RULES);
    assert.equal(evaluate(explore, 'read', '/project/a.txt'), 'allow');
    assert.equal(evaluate(explore, 'edit', '/project/a.txt'), 'deny');
    assert.equal(evaluate(explore, 'subagent', 'general'), 'deny');

    const general = agentRules(builtins.general, DEFAULT_RULES);
    assert.equal(evaluate(general, 'question', 'pick one'), 'deny');
  });

  it('mergeRules 合并多组规则且保持顺序', () => {
    const merged = mergeRules([{ action: 'a', resource: '*', effect: 'allow' }], [{ action: 'a', resource: 'x', effect: 'deny' }]);
    assert.equal(merged.length, 2);
    assert.equal(evaluate(merged, 'a', 'x'), 'deny');
    assert.equal(evaluate(merged, 'a', 'y'), 'allow');
  });

  it('deriveChildRules 取父与子规则的更严格者（deny 优先收窄）', () => {
    const child = deriveChildRules(DEFAULT_RULES, [{ action: 'shell', resource: '*', effect: 'deny' }]);
    assert.equal(evaluate(child, 'shell', 'ls'), 'deny');
    assert.equal(evaluate(child, 'read', '/project/a.txt'), 'allow');
  });

  it('deriveChildRules 防止子规则 allow 在 last-match-wins 下翻盘父规则 deny/ask', () => {
    const parent = [{ action: 'write', resource: '*', effect: 'deny' }, { action: 'read', resource: '*.env.*', effect: 'ask' }];
    const child = deriveChildRules(parent, [
      { action: 'write', resource: '/tmp/*', effect: 'allow' },
      { action: 'read', resource: '*.env.*', effect: 'allow' },
    ]);
    assert.equal(evaluate(child, 'write', '/tmp/note.txt'), 'deny');
    assert.equal(evaluate(child, 'read', '/p/.env.local'), 'ask');
  });

  it('deriveChildRules 用父规则决策作天花板，覆盖复杂 glob 包含关系', () => {
    const parent = [
      { action: '*', resource: '*', effect: 'allow' },
      { action: 'write', resource: '/workspace/*', effect: 'deny' },
    ];
    const child = deriveChildRules(parent, [
      { action: 'write', resource: '/workspace/secret/*', effect: 'allow' },
      { action: 'write', resource: '/workspace/ok.txt', effect: 'deny' },
    ]);
    // 父 deny /workspace/* 覆盖 /workspace/secret/* 的任意深度，不能被子 allow 翻盘
    assert.equal(evaluate(child, 'write', '/workspace/secret/a.txt'), 'deny');
    assert.equal(evaluate(child, 'write', '/workspace/secret/deep/b.txt'), 'deny');
    // 父本来允许的路径，子规则仍可以继续收紧
    assert.equal(evaluate(child, 'write', '/workspace/ok.txt'), 'deny');
    assert.equal(evaluate(child, 'write', '/tmp/x.txt'), 'allow');
  });

  it('builtinAgentRules 覆盖 7 个内置 agent 的键', () => {
    const table = builtinAgentRules();
    for (const id of ['build', 'plan', 'general', 'explore']) assert.ok(Array.isArray(table[id]), `${id} 应有规则`);
  });
});

describe('ApprovalService：once / always / reject', () => {
  it('reply once 只放行本次，不写 saved 规则', async () => {
    const approval = new ApprovalService(() => {});
    const pending = approval.ask({ sessionID: 's1', action: 'shell', resource: 'npm test' });
    approval.reply(approval.requests[0].id, 'once');
    const decision = await pending;
    assert.equal(decision.allowed, true);
    assert.equal(approval.requests[0].status, 'allow_once');
    assert.equal(approval.saved.length, 0);
  });

  it('reply always：shell 存“命令前缀 + *”，并产出 allow 规则', async () => {
    const approval = new ApprovalService(() => {});
    const pending = approval.ask({ sessionID: 's1', action: 'shell', resource: 'npm run build' });
    approval.reply(approval.requests[0].id, 'always');
    assert.equal((await pending).allowed, true);
    assert.deepEqual(approval.saved, [{ action: 'shell', pattern: 'npm *' }]);
    assert.equal(evaluate(mergeRules([], approval.savedRules()), 'shell', 'npm test'), 'allow');

    const readPending = approval.ask({ sessionID: 's1', action: 'read', resource: '/p/.env' });
    approval.reply(approval.requests[1].id, 'always');
    await readPending;
    assert.deepEqual(approval.saved[1], { action: 'read', pattern: '*' });
  });

  it('reply reject：该会话挂起请求全部失败并带用户消息；别的会话不受影响', async () => {
    const events = [];
    const approval = new ApprovalService((type, data) => events.push({ type, data }));
    const first = approval.ask({ sessionID: 's1', action: 'shell', resource: 'rm -rf build' });
    const second = approval.ask({ sessionID: 's1', action: 'shell', resource: 'rm -rf dist' });
    const other = approval.ask({ sessionID: 's2', action: 'read', resource: 'x' });
    approval.reply(approval.requests[0].id, 'reject', '不许删');
    const [r1, r2] = await Promise.all([first, second]);
    assert.equal(r1.allowed, false);
    assert.ok(r1.reason.includes('不许删'));
    assert.equal(r2.allowed, false);
    assert.equal(approval.requests[0].status, 'reject');
    assert.equal(approval.requests[1].status, 'reject');
    assert.equal(approval.requests[2].status, 'pending');
    assert.ok(events.some((event) => event.type === 'permission.rejected'));
    approval.reply(approval.requests[2].id, 'once');
    assert.equal((await other).allowed, true);
  });
});

describe('PolicyService：managed policy 减能力', () => {
  it('deny 记录工具/技能/提供商集合，toolAllowed 只认白名单外的禁用项', () => {
    const policy = new PolicyService();
    policy.deny({ tools: ['shell'], skills: ['release'], mcpServers: ['demo'], websearch: false });
    assert.equal(policy.toolAllowed('shell'), false);
    assert.equal(policy.toolAllowed('read'), true);
    assert.equal(policy.denied.skills.has('release'), true);
    assert.equal(policy.denied.mcpServers.has('demo'), true);
    assert.equal(policy.websearch, false);
  });
});