// 治理组测试：配置分层、审批流、Hooks、MCP 客户端。
// 运行：node --test tests/approval-hooks-mcp.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { resetIdCounter, EventLog } from '../mini_codex/index.ts';
import { parseToml, loadConfig, resolveHooks } from '../mini_codex/config.ts';
import { ApprovalService, approvalModeFor } from '../mini_codex/approval.ts';
import { HookBus, buildHookBus, createHookHandler } from '../mini_codex/hooks.ts';
import { McpClient, mcpToolName } from '../mini_codex/mcp.ts';

const fakeServerPath = fileURLToPath(new URL('../scripts/fake_mcp_server.mjs', import.meta.url));

test('parseToml + loadConfig：逐层合并、provenance 与 camelCase 映射', () => {
  resetIdCounter();
  const { config, provenance } = loadConfig({
    defaults: parseToml('model = "default"\ncwd = "/workspace"'),
    layers: [
      { name: 'user', source: 'user', data: parseToml('model = "user-model"\napproval_policy = "on-request"') },
      { name: 'project', source: 'project', data: parseToml('sandbox = "workspace-write"') },
    ],
  });
  assert.equal(config.model, 'user-model');
  assert.equal(config.approvalPolicy, 'on-request');
  assert.equal(config.sandbox, 'workspace-write');
  assert.equal(provenance.model, 'user');
  assert.equal(provenance.approvalPolicy, 'user');
  assert.equal(provenance.sandbox, 'project');
});

test('loadConfig：未知顶层键进入 warnings', () => {
  resetIdCounter();
  const { warnings } = loadConfig({
    defaults: {},
    layers: [{ name: 'project', source: 'project', data: parseToml('unknown_key = "x"') }],
  });
  assert.equal(warnings.length, 1);
  assert.match(warnings[0], /unknownKey/);
});

test('resolveHooks：allowManagedHooksOnly 时非托管 hook 进 ignored', () => {
  resetIdCounter();
  const { config } = loadConfig({
    defaults: {},
    layers: [{ name: 'managed', source: 'managed', data: { allow_managed_hooks_only: true } }],
  });
  const layers = [
    { name: 'user', source: 'user', data: { hooks: [{ event: 'user_prompt_submit', command: 'audit' }] } },
    { name: 'managed', source: 'managed', data: { hooks: [{ event: 'pre_tool_use', command: 'block-rm' }] } },
  ];
  const resolved = resolveHooks(config, layers);
  assert.equal(resolved.hooks.length, 1);
  assert.equal(resolved.hooks[0].command, 'block-rm');
  assert.equal(resolved.ignored.length, 1);
  assert.match(resolved.ignored[0].reason, /managed-hooks-only/);
});

test('parseToml：不支持的语法抛带行号错误', () => {
  resetIdCounter();
  assert.throws(() => parseToml('model = "ok"\nfeature = { inline = true }'), /line 2/);
});

test('approvalModeFor：策略 × 场景 关键组合', () => {
  resetIdCounter();
  assert.equal(approvalModeFor('untrusted', { kind: 'command', command: 'rm x', reason: 'r' }, 'workspace-write'), 'ask');
  assert.equal(approvalModeFor('untrusted', { kind: 'tool', source: 'read-only', reason: 'r' }, 'workspace-write'), 'auto');
  assert.equal(approvalModeFor('on-failure', { kind: 'command', command: 'npm t', reason: 'r' }, 'workspace-write'), 'auto');
  assert.equal(approvalModeFor('on-request', { kind: 'command', command: 'npm t', reason: 'r' }, 'workspace-write'), 'ask');
  assert.equal(approvalModeFor('never', { kind: 'command', command: 'npm t', reason: 'r' }, 'workspace-write'), 'deny');
  assert.equal(approvalModeFor('on-request', { kind: 'command', command: 'cp a /etc', reason: 'r', source: 'sandbox-bypass' }, 'workspace-write'), 'ask');
  assert.equal(approvalModeFor('on-request', { kind: 'command', command: 'ls', reason: 'r' }, 'danger-full-access'), 'auto');
});

test('ApprovalService：saved 复用与 resolve 幂等', async () => {
  resetIdCounter();
  const events = new EventLog();
  const svc = new ApprovalService({ events, policy: 'on-request', responder: () => 'approved_for_session' });
  const first = await svc.ask('thr_1', 'turn_1', { kind: 'command', command: 'npm test', reason: 'r' });
  assert.equal(first, 'approved_for_session');
  const second = await svc.ask('thr_1', 'turn_1', { kind: 'command', command: 'npm test -- --watch', reason: 'r' });
  assert.equal(second, 'approved');
  assert.equal(svc.requests[1].decidedBy, 'saved');
  assert.equal(svc.saved.length, 1);
  // 不存在的请求与重复结算都返回 false
  assert.equal(svc.resolve('apr_999', 'denied'), false);
  const pending = svc.requests[0].requestId;
  assert.equal(svc.resolve(pending, 'denied'), false);
});

test('ApprovalService：never 策略直接 denied，decidedBy=policy', async () => {
  resetIdCounter();
  const events = new EventLog();
  const svc = new ApprovalService({ events, policy: 'never' });
  const decision = await svc.ask('thr_1', 'turn_1', { kind: 'command', command: 'npm test', reason: 'r' });
  assert.equal(decision, 'denied');
  assert.equal(svc.requests[0].decision, 'denied');
  assert.equal(svc.requests[0].decidedBy, 'policy');
  assert.equal(svc.pendingCount(), 0);
});

test('HookBus：执行顺序、blocked 短路与 modifiedOutput 合并', async () => {
  resetIdCounter();
  const bus = new HookBus();
  let secondRan = false;
  bus.register({
    id: 'h1',
    event: 'post_tool_use',
    command: 'redact-secrets',
    handler: () => ({ modifiedOutput: 'redacted' }),
  });
  bus.register({
    id: 'h2',
    event: 'post_tool_use',
    command: 'audit',
    handler: () => { secondRan = true; return { blocked: true, reason: 'stop' }; },
  });
  const result = await bus.run('post_tool_use', { output: 'x' });
  assert.equal(result.modifiedOutput, 'redacted');
  assert.equal(result.blocked, true);
  assert.equal(result.reason, 'stop');
  assert.equal(secondRan, true);
  assert.equal(bus.calls.length, 2);

  // blocked 短路：第一个拦截后第二个不再执行
  const bus2 = new HookBus();
  let ran = false;
  bus2.register({ id: 'a', event: 'pre_tool_use', command: 'block-rm', handler: () => ({ blocked: true, reason: 'no' }) });
  bus2.register({ id: 'b', event: 'pre_tool_use', command: 'audit', handler: () => { ran = true; return {}; } });
  await bus2.run('pre_tool_use', { toolName: 'shell', args: 'rm -rf /' });
  assert.equal(ran, false);
  assert.equal(bus2.calls[0].blocked, true);
});

test('buildHookBus：onlyManaged 跳过非托管 hook', () => {
  resetIdCounter();
  const built = buildHookBus(
    [
      { event: 'pre_tool_use', command: 'block-rm', origin: 'managed', managed: true },
      { event: 'user_prompt_submit', command: 'audit', origin: 'project', managed: false },
    ],
    { onlyManaged: true },
  );
  assert.equal(built.registered, 1);
  assert.equal(built.skipped, 1);
  assert.equal(built.bus.hooks[0].managed, true);
});

test('createHookHandler：block-rm 拦截与 redact-secrets 打码', () => {
  resetIdCounter();
  const block = createHookHandler('block-rm')({ toolName: 'shell', args: 'rm -rf /tmp/x' });
  assert.equal(block.blocked, true);
  const plain = createHookHandler('block-rm')({ toolName: 'shell', args: 'ls' });
  assert.equal(plain.blocked, undefined);
  const redact = createHookHandler('redact-secrets')({ output: 'key=sk-abc123XYZ done' });
  assert.equal(redact.modifiedOutput, 'key=[REDACTED] done');
});

test('MCP 客户端：握手、tools/list、callTool、readResource，结束后关闭子进程', async () => {
  resetIdCounter();
  const client = new McpClient({ serverName: 'docs', args: [fakeServerPath], timeoutMs: 3000 });
  try {
    await client.connect();
    assert.equal(client.serverInfo?.name, 'fake-docs');
    assert.equal(client.tools.length, 3);
    assert.equal(mcpToolName('docs', 'calc_add'), 'mcp__docs__calc_add');

    const sum = await client.callTool('calc_add', { a: 1, b: 2 });
    assert.equal(sum.isError, false);
    assert.match(sum.content.map((item) => item.text).join(''), /1 \+ 2 = 3/);

    const resources = await client.listResources();
    assert.equal(resources[0].uri, 'notes://guide');
    const guide = await client.readResource('notes://guide');
    assert.match(guide.contents[0].text, /initialize/);

    // 未知工具：服务器回 JSON-RPC error，客户端按异常向上抛出。
    await assert.rejects(() => client.callTool('no_such_tool', {}), /tool not found/);
  } finally {
    await client.close();
  }
});
