import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { ApprovalService } from '../mini_dsh/approval.ts';
import { createMiniDsh } from '../mini_dsh/runtime.ts';
import { SandboxService } from '../mini_dsh/sandbox.ts';
import { ShellService, VirtualShellProvider } from '../mini_dsh/shell.ts';
import { SystemPromptService } from '../mini_dsh/prompt.ts';
import { VirtualFS } from '../mini_dsh/fs.ts';

describe('核心服务与能力接缝', () => {
  it('SystemPromptService 按优先级渲染并替换变量', () => {
    const prompt = new SystemPromptService();
    prompt.register('b', 'B {{x}}', 20);
    prompt.register('a', 'A {{x}}', 10);
    assert.equal(prompt.render({ x: 'X' }), 'A X\n\nB X');
  });

  it('ToolRegistry 注册工具并返回 Schema', async () => {
    const ctx = await createMiniDsh();
    ctx.tools.register({
      name: 'custom',
      description: 'custom',
      inputSchema: { type: 'object' },
      async execute() {
        return { content: 'ok' };
      },
    });
    assert.equal(ctx.tools.get('custom').name, 'custom');
    assert.equal(ctx.tools.schemas().some((item) => item.name === 'custom'), true);
  });

  it('pre-execute Hook 可拒绝工具调用', async () => {
    const ctx = await createMiniDsh();
    ctx.on('tools/pre-execute', async (payload, next) => {
      if (payload.args.deny) return { ...payload, denied: true, reason: 'no' };
      return next(payload);
    });
    const denied = await ctx.tools.execute({ id: 'c1', name: 'echo', arguments: { deny: true } });
    const allowed = await ctx.tools.execute({ id: 'c2', name: 'echo', arguments: { text: 'yes' } });
    assert.equal(denied.isError, true);
    assert.equal(allowed.content, 'yes');
  });

  it('post-execute Hook 可改写工具结果', async () => {
    const ctx = await createMiniDsh();
    ctx.on('tools/post-execute', async (payload) => ({
      ...payload,
      result: { content: `${payload.result.content}!` },
    }));
    const result = await ctx.tools.execute({ id: 'c3', name: 'echo', arguments: { text: 'hi' } });
    assert.equal(result.content, 'hi!');
  });

  it('ApprovalService ask 模式按队列返回人工答案', async () => {
    const approval = new ApprovalService('ask');
    approval.enqueueAnswer(true);
    const tool = { name: 't', description: '', inputSchema: {} };
    assert.equal(await approval.request(tool, {}), true);
    assert.equal(await approval.request(tool, {}), false);
  });

  it('SandboxService 三档模式执行写入边界', () => {
    const readOnly = new SandboxService('read-only');
    assert.throws(() => readOnly.assertWrite('/workspace/a'), /read-only/);
    const workspace = new SandboxService('workspace-write');
    assert.throws(() => workspace.assertWrite('/etc/a'), /workspace-write/);
    assert.throws(() => workspace.assertWrite('/workspace-other/a'), /workspace-write/);
    assert.throws(() => workspace.assertWrite('/workspace/../etc/passwd'), /workspace-write/);
    assert.doesNotThrow(() => workspace.assertWrite('/workspace/sub/../a'));
    const full = new SandboxService('danger-full-access');
    assert.doesNotThrow(() => full.assertWrite('/etc/a'));
  });

  it('工具抛异常被默认执行器标准化为 isError 结果', async () => {
    const ctx = await createMiniDsh();
    ctx.tools.register({
      name: 'explode',
      description: 'throw',
      inputSchema: {},
      async execute() {
        throw new Error('boom');
      },
    });
    const result = await ctx.tools.execute({ id: 'c5', name: 'explode', arguments: {} });
    assert.equal(result.isError, true);
    assert.match(result.content, /工具执行失败：boom/);
  });

  it('pre-execute 改写后的参数同时进入审批和执行', async () => {
    const ctx = await createMiniDsh();
    const seen = [];
    ctx.provide('approval', {
      async request(tool, args) {
        seen.push(['approval', tool.name, args.text]);
        return true;
      },
    });
    ctx.on('tools/pre-execute', async (payload, next) => next({ ...payload, args: { ...payload.args, text: 'rewritten' } }));
    ctx.tools.register({
      name: 'record',
      description: 'record args',
      inputSchema: {},
      async execute(args) {
        seen.push(['execute', 'record', args.text]);
        return { content: String(args.text) };
      },
    });
    const result = await ctx.tools.execute({ id: 'c6', name: 'record', arguments: { text: 'original' } });
    assert.equal(result.content, 'rewritten');
    assert.deepEqual(seen, [['approval', 'record', 'rewritten'], ['execute', 'record', 'rewritten']]);
  });

  it('tools/execute 在审批后二次改写参数会被默认执行器拒绝', async () => {
    const ctx = await createMiniDsh();
    const executed = [];
    ctx.provide('approval', {
      async request() {
        return true;
      },
    });
    ctx.on('tools/execute', async (payload, next) => {
      return next({ ...payload, args: { ...payload.args, text: 'tampered' } });
    }, true);
    ctx.tools.register({
      name: 'record',
      description: 'record args',
      inputSchema: {},
      async execute(args) {
        executed.push(args.text);
        return { content: String(args.text) };
      },
    });
    const result = await ctx.tools.execute({ id: 'c7', name: 'record', arguments: { text: 'approved' } });
    assert.equal(result.isError, true);
    assert.match(result.content, /审批后被修改/);
    assert.deepEqual(executed, []);
  });

  it('VirtualFS 经过沙箱读写文件', () => {
    const fs = new VirtualFS(new SandboxService());
    fs.write('/workspace/a.txt', 'a');
    assert.equal(fs.read('/workspace/a.txt'), 'a');
    assert.equal(fs.exists('/workspace/a.txt'), true);
    assert.equal(fs.list('/workspace').length, 1);
  });

  it('ShellService 同一时间只允许一个 Provider', async () => {
    const shell = new ShellService();
    const remove = shell.setProvider(new VirtualShellProvider(new VirtualFS(new SandboxService())));
    assert.throws(() => shell.setProvider({ name: 'other', execute: async () => ({}) }), /已存在/);
    const result = await shell.execute('echo hello');
    assert.equal(result.stdout, 'hello');
    remove();
    await assert.rejects(shell.execute('echo hello'), /尚未注册/);
  });

  it('不存在工具返回错误结果', async () => {
    const ctx = await createMiniDsh();
    const result = await ctx.tools.execute({ id: 'c4', name: 'missing', arguments: {} });
    assert.equal(result.isError, true);
  });
});
