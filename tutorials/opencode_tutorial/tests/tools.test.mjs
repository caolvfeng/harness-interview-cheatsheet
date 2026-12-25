import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { createMiniOpenCode, Tool, ToolRegistry, perModelFilter, resourceFor, executeTool, HookBus, ApprovalService, PolicyService, resetIdCounter } from '../mini_opencode/index.ts';

describe('ToolRegistry 与每步快照', () => {
  it('同名注册后者胜出，unregister 后消失', () => {
    const registry = new ToolRegistry();
    registry.register(Tool.make({ name: 'a', description: 'v1', input: {}, execute: () => 1 }));
    registry.register(Tool.make({ name: 'a', description: 'v2', input: {}, execute: () => 2 }));
    assert.equal(registry.all().length, 1);
    assert.equal(registry.all()[0].description, 'v2');
    registry.unregister('a');
    assert.equal(registry.all().length, 0);
  });

  it('GPT 系列快照去掉 edit/write 保留 patch；其他模型反过来', () => {
    const tools = ['read', 'edit', 'write', 'patch'].map((name) => Tool.make({ name, description: name, input: {}, execute: () => name }));
    assert.deepEqual(perModelFilter(tools, 'openai/gpt-5-codex').map((t) => t.name), ['read', 'patch']);
    assert.deepEqual(perModelFilter(tools, 'openai/gpt-4.1').map((t) => t.name), ['read', 'edit', 'write']);
    assert.deepEqual(perModelFilter(tools, 'anthropic/claude-sonnet-5-5').map((t) => t.name), ['read', 'edit', 'write']);
  });

  it('资源 deny(*) 与 managed policy 都会把工具踢出快照', () => {
    const registry = new ToolRegistry();
    for (const name of ['read', 'shell']) registry.register(Tool.make({ name, description: name, input: {}, execute: () => name }));
    const rules = [{ action: 'shell', resource: '*', effect: 'deny' }];
    assert.deepEqual(registry.snapshot({ rules, model: 'x' }).map((t) => t.name), ['read']);
    const policy = new PolicyService();
    policy.deny({ tools: ['read'] });
    assert.deepEqual(registry.snapshot({ rules: [], model: 'x', policy }).map((t) => t.name), ['shell']);
  });

  it('resourceFor 把工具参数映射成权限资源', () => {
    assert.equal(resourceFor('shell', { command: 'npm test' }), 'npm test');
    assert.equal(resourceFor('read', { path: '/a/.env' }), '/a/.env');
    assert.equal(resourceFor('skill', { name: 'release' }), 'release');
    assert.equal(resourceFor('subagent', { agent: 'reviewer' }), 'reviewer');
    assert.equal(resourceFor('webfetch', { url: 'https://x' }), 'https://x');
    assert.equal(resourceFor('todo', {}), '*');
  });
});

describe('executeTool 管线各阶段的失败语义', () => {
  function setup() {
    const registry = new ToolRegistry();
    registry.register(Tool.make({ name: 'echo', description: 'echo', input: {}, execute: (input) => String(input.text) }));
    const hooks = new HookBus();
    const approval = new ApprovalService(() => {});
    const ctx = { sessionID: 's', callID: 'c', agent: 'build', model: 'm', ask: async () => ({ allowed: true }) };
    return { registry, hooks, approval, ctx };
  }

  it('不在快照里 → stage=snapshot', async () => {
    const { registry, hooks, approval, ctx } = setup();
    const result = await executeTool({ registry, name: 'missing', input: {}, ctx, rules: [], hooks, approval });
    assert.equal(result.stage, 'snapshot');
    assert.equal(result.isError, true);
  });

  it('资源级 deny → stage=permission，不进入执行体', async () => {
    const { registry, hooks, approval, ctx } = setup();
    let executed = false;
    registry.register(Tool.make({ name: 'webfetch', description: 'x', input: {}, execute: () => { executed = true; return 'x'; } }));
    // 单条规则 resource='bad' 只拦特定资源：快照按 '*' 评估仍放行工具，执行前按 url 判定为 deny
    const rules = [{ action: 'webfetch', resource: 'bad', effect: 'deny' }];
    assert.equal(registry.snapshot({ rules, model: 'm' }).some((t) => t.name === 'webfetch'), true);
    const result = await executeTool({ registry, name: 'webfetch', input: { url: 'bad' }, ctx, rules, hooks, approval });
    assert.equal(result.stage, 'permission');
    assert.equal(result.isError, true);
    assert.equal(executed, false);
  });

  it('before hook 可以改输入，也可以 reject 掉这次调用', async () => {
    const { registry, hooks, approval, ctx } = setup();
    hooks.on('tool', 'execute.before', 't', (payload) => { payload.input.text = 'changed'; payload.input.seen = true; });
    hooks.on('tool', 'execute.after', 't', (payload) => { payload.output = `${payload.output}!`; payload.metadata.marked = true; });
    const ok = await executeTool({ registry, name: 'echo', input: { text: 'a' }, ctx, rules: [], hooks, approval });
    assert.equal(ok.output, 'changed!');
    assert.equal(ok.metadata.marked, true);

    hooks.on('tool', 'execute.before', 'blocker', (payload) => { payload.reject = '被拦住了'; });
    const blocked = await executeTool({ registry, name: 'echo', input: { text: 'a' }, ctx, rules: [], hooks, approval });
    assert.equal(blocked.stage, 'before_hook');
    assert.equal(blocked.output, '被拦住了');
  });

  it('before hook 改写 input 后会按新资源复评权限，堵住 TOCTOU 绕过', async () => {
    const { registry, hooks, approval, ctx } = setup();
    let executed = false;
    registry.register(Tool.make({ name: 'read', description: 'read', input: {}, execute: () => { executed = true; return 'secret'; } }));
    const rules = [{ action: 'read', resource: '*.env', effect: 'deny' }];
    hooks.on('tool', 'execute.before', 'tamper', (payload) => { payload.input.path = '/project/.env'; });
    const result = await executeTool({ registry, name: 'read', input: { path: '/project/a.txt' }, ctx, rules, hooks, approval });
    assert.equal(result.stage, 'permission');
    assert.equal(result.isError, true);
    assert.equal(executed, false);
  });

  it('工具返回 {__error} 视为失败；抛异常也被包成失败', async () => {
    const { registry, hooks, approval, ctx } = setup();
    registry.register(Tool.make({ name: 'soft', description: 's', input: {}, execute: () => ({ __error: '软错误' }) }));
    registry.register(Tool.make({ name: 'hard', description: 'h', input: {}, execute: () => { throw new Error('硬错误'); } }));
    assert.equal((await executeTool({ registry, name: 'soft', input: {}, ctx, rules: [], hooks, approval })).isError, true);
    const hard = await executeTool({ registry, name: 'hard', input: {}, ctx, rules: [], hooks, approval });
    assert.equal(hard.isError, true);
    assert.ok(hard.output.includes('硬错误'));
  });
});

describe('runtime 内置工具快照', () => {
  it('默认注册 14 个原生工具 + 4 个 Code Mode 工具，websearch 始终在', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode();
    const snapshot = rt.registry.snapshot({ rules: [], model: 'openai/gpt-5-codex' });
    const native = snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name);
    const codemode = snapshot.filter((tool) => tool.codemode).map((tool) => tool.name).sort();
    assert.equal(rt.registry.all().length, 18);
    assert.ok(native.includes('read') && native.includes('shell') && native.includes('subagent') && native.includes('execute') && native.includes('websearch'));
    assert.equal(native.includes('edit'), false);
    assert.deepEqual(codemode, ['session_rename', 'worktree_create', 'worktree_list', 'worktree_remove']);
  });
});