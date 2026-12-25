import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { createMiniDsh } from '../mini_dsh/runtime.ts';
import { InProcessSubagentProvider } from '../mini_dsh/subagents.ts';
import { ProfileLoader } from '../mini_dsh/profile.ts';

describe('规划、记忆、生态与 Profile', () => {
  it('PlanningService 管理 Goal、Plan 和 Todo', async () => {
    const ctx = await createMiniDsh();
    ctx.planning.setGoal('goal');
    ctx.planning.addPlan('p1', 'plan');
    ctx.planning.approvePlan('p1');
    ctx.planning.addTodo('t1', 'todo');
    ctx.planning.updateTodo('t1', 'completed');
    assert.equal(ctx.planning.goal, 'goal');
    assert.equal(ctx.planning.listPlans()[0].approved, true);
    assert.equal(ctx.planning.listTodos()[0].status, 'completed');
  });

  it('MemoryService 支持 KV 记忆和压缩判断', async () => {
    const ctx = await createMiniDsh();
    ctx.memory.remember('k', 'v');
    assert.equal(ctx.memory.recall('k'), 'v');
    assert.equal(ctx.memory.shouldCompact([{ content: 'x'.repeat(600) }]), true);
    const compacted = ctx.memory.compact([{ role: 'user', content: 'topic' }]);
    assert.match(compacted.summary, /topic/);
    const second = ctx.memory.compact([
      { role: 'system', content: `历史摘要：${compacted.summary}` },
      { role: 'user', content: 'follow-up' },
    ]);
    assert.match(second.summary, /topic/);
    assert.match(second.summary, /follow-up/);
  });

  it('SkillService 注册和读取技能', async () => {
    const ctx = await createMiniDsh();
    ctx.skills.register({ name: 's', description: 'd', instructions: 'i' });
    assert.equal(ctx.skills.get('s').instructions, 'i');
    assert.equal(ctx.skills.list().length, 1);
  });

  it('MCPClientService 连接服务器、工具和资源', async () => {
    const ctx = await createMiniDsh();
    ctx.mcp.connect({
      name: 'server',
      tools: [{ name: 't', description: '', inputSchema: {}, execute: async () => ({ content: 'ok' }) }],
      resources: [{ uri: 'r://1', content: 'resource' }],
    });
    assert.deepEqual(ctx.mcp.listServers(), ['server']);
    assert.equal(ctx.mcp.listTools()[0].name, 't');
    assert.equal(ctx.mcp.readResource('r://1'), 'resource');
  });

  it('SubagentRegistry 支持进程内 Provider', async () => {
    const ctx = await createMiniDsh();
    ctx.subagents.register(new InProcessSubagentProvider('spawn', async (task, provider) => ({
      provider,
      sessionId: 'child',
      output: task,
    })));
    const result = await ctx.subagents.run('spawn', 'task');
    assert.equal(result.output, 'task');
  });

  it('ProfileLoader 根据插件名挂载插件树', async () => {
    const ctx = await createMiniDsh();
    const loader = new ProfileLoader();
    loader.register('extra', {
      name: 'extra',
      apply(pluginCtx) {
        pluginCtx.provide('extra', { ready: true });
      },
    });
    const disposers = await loader.mount(ctx, {
      id: 'profile',
      entries: [{ id: 'extra-row', plugin: 'extra' }],
    });
    assert.equal(ctx.extra.ready, true);
    for (const dispose of disposers) await dispose();
    assert.equal(ctx.has('extra'), false);
  });

  it('ProfileLoader 引用缺失插件时抛出错误', async () => {
    const ctx = await createMiniDsh();
    const loader = new ProfileLoader();
    await assert.rejects(loader.mount(ctx, {
      id: 'bad',
      entries: [{ id: 'row', plugin: 'missing' }],
    }), /未注册插件/);
  });
});
