// 执行环境组测试：patch / execpolicy / sandbox / network / shell / tool_router。
// 运行：node --test tests/exec-sandbox.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { resetIdCounter, VirtualFS, ToolRegistry } from '../mini_codex/index.ts';
import { parsePatch, applyPatch } from '../mini_codex/patch.ts';
import { parsePolicy, decideCommand, DEFAULT_POLICY_TEXT } from '../mini_codex/execpolicy.ts';
import { sandboxPolicyFor, checkWrite, renderPlatformProfile } from '../mini_codex/sandbox.ts';
import { NetworkProxy, domainMatches } from '../mini_codex/network.ts';
import { VirtualShell } from '../mini_codex/shell.ts';
import { ToolRouter, registerBuiltinTools } from '../mini_codex/tool_router.ts';

function makeCtx(call, fs, cwd = '/workspace') {
  return {
    threadId: 'thr_test',
    turnId: 'turn_test',
    callId: call.callId,
    cwd,
    fs,
    sandbox: 'workspace-write',
    approvalPolicy: 'on-request',
    emit() {},
    async requestApproval() {
      return 'approved';
    },
    services: {},
  };
}

test('parsePatch：合法补丁解析为 Add/Update/Delete，非法补丁返回可读错误', () => {
  resetIdCounter();
  const good = parsePatch(`*** Begin Patch
*** Add File: a.txt
+hello
*** Update File: b.txt
 ctx
-old
+new
*** Delete File: c.txt
*** End Patch`);
  assert.equal(good.ok, true);
  assert.equal(good.ops.length, 3);
  assert.equal(good.ops[0].kind, 'add');
  assert.equal(good.ops[1].kind, 'update');
  assert.equal(good.ops[2].kind, 'delete');

  const bad = parsePatch('*** Begin Patch\n*** Add File: x\nnot a plus line\n*** End Patch');
  assert.equal(bad.ok, false);
  assert.ok(bad.error.includes('line'));
});

test('applyPatch：check 拒绝写入时整体失败且原子回滚，前序 op 不落盘', () => {
  resetIdCounter();
  const fs = new VirtualFS({ '/workspace/a.txt': 'old' });
  const check = (absPath) =>
    absPath.startsWith('/etc') ? { allowed: false, reason: 'denied' } : { allowed: true };
  const result = applyPatch(
    fs,
    `*** Begin Patch
*** Add File: /workspace/new.txt
+should not persist
*** Update File: /etc/evil.txt
+escape
*** End Patch`,
    '/workspace',
    check,
  );
  assert.equal(result.ok, false);
  assert.equal(fs.exists('/workspace/new.txt'), false);
  assert.equal(fs.read('/workspace/a.txt'), 'old');

  const ok = applyPatch(fs, '*** Begin Patch\n*** Add File: /workspace/new.txt\n+persisted\n*** End Patch', '/workspace', check);
  assert.equal(ok.ok, true);
  assert.equal(fs.read('/workspace/new.txt'), 'persisted');
});

test('execpolicy：最长前缀命中、复合命令取最严、未命中默认 prompt', () => {
  resetIdCounter();
  const rules = parsePolicy(DEFAULT_POLICY_TEXT);
  assert.equal(decideCommand(rules, 'ls -la').decision, 'allow');
  assert.equal(decideCommand(rules, 'npm test').decision, 'allow');
  assert.equal(decideCommand(rules, 'npm publish').decision, 'prompt');
  assert.equal(decideCommand(rules, 'rm -rf build').decision, 'forbidden');
  const compound = decideCommand(rules, 'npm test && rm -rf /');
  assert.equal(compound.decision, 'forbidden');
  assert.equal(decideCommand(rules, 'kubectl apply -f x.yaml').decision, 'prompt');
});

test('sandbox：三档策略与 checkWrite（只读拒绝、越界拒绝、.. 逃逸折叠）', () => {
  resetIdCounter();
  const ro = sandboxPolicyFor('read-only', '/workspace');
  const ww = sandboxPolicyFor('workspace-write', '/workspace');
  const full = sandboxPolicyFor('danger-full-access', '/workspace');
  assert.equal(checkWrite(ro, '/workspace/a.txt').allowed, false);
  assert.equal(checkWrite(ww, '/workspace/a.txt').allowed, true);
  assert.equal(checkWrite(ww, '/etc/evil').allowed, false);
  assert.equal(checkWrite(ww, '/workspace/../etc/evil').allowed, false);
  assert.equal(checkWrite(ww, '/tmp/x').allowed, true);
  assert.equal(checkWrite(full, '/etc/evil').allowed, true);
});

test('renderPlatformProfile：macos/linux/windows 三平台机制与规则差异', () => {
  resetIdCounter();
  const policy = sandboxPolicyFor('workspace-write', '/workspace');
  const macos = renderPlatformProfile(policy, '/workspace', 'macos');
  const linux = renderPlatformProfile(policy, '/workspace', 'linux');
  const windows = renderPlatformProfile(policy, '/workspace', 'windows');
  assert.ok(macos.mechanism.includes('seatbelt'));
  assert.ok(linux.mechanism.includes('bubblewrap'));
  assert.ok(windows.mechanism.includes('AppContainer'));
  assert.ok(macos.rules.some((rule) => rule.includes('file-write')));
  assert.ok(linux.rules.some((rule) => rule.includes('bwrap')));
  assert.ok(windows.rules.some((rule) => rule.includes('ACL')));
});

test('network：域名匹配、拒绝优先与 requests 留痕', () => {
  resetIdCounter();
  assert.equal(domainMatches('*.openai.com', 'api.openai.com'), true);
  assert.equal(domainMatches('*.openai.com', 'openai.com'), false);
  assert.equal(domainMatches('api.openai.com', 'api.openai.com'), true);

  const proxy = new NetworkProxy({
    mode: 'restricted',
    allowedDomains: ['api.openai.com'],
    deniedDomains: ['api.openai.com', 'evil.example'],
  });
  const denied = proxy.request('api.openai.com');
  assert.equal(denied.allowed, false);
  const evil = proxy.request('evil.example');
  assert.equal(evil.allowed, false);
  const unknown = proxy.request('other.example');
  assert.equal(unknown.allowed, false);
  assert.equal(proxy.requests.length, 3);
  assert.equal(proxy.requests[0].seq, 1);
});

test('VirtualShell：超时退出码 124、输出截断、重定向准入、会话 cwd 共享', async () => {
  resetIdCounter();
  const fs = new VirtualFS({ '/workspace/a.txt': 'alpha\nbeta' });
  const shell = new VirtualShell({
    fs,
    cwd: '/workspace',
    timeoutMs: 1000,
    maxOutputChars: 40,
    checkWrite: (p) => (p.startsWith('/workspace') ? { allowed: true } : { allowed: false, reason: 'outside' }),
  });

  const timed = await shell.run('sleep 5000');
  assert.equal(timed.exitCode, 124);
  assert.equal(timed.timedOut, true);
  assert.equal(timed.output, '');

  const long = await shell.run(`echo '${'x'.repeat(120)}'`);
  assert.equal(long.truncated, true);
  assert.equal(long.output.length <= 40, true);

  const written = await shell.run('echo hi > out.txt');
  assert.equal(written.exitCode, 0);
  assert.equal(fs.read('/workspace/out.txt'), 'hi');
  const denied = await shell.run('echo x > /etc/x.txt');
  assert.equal(denied.exitCode, 1);
  assert.equal(fs.exists('/etc/x.txt'), false);

  await shell.run('cd .', { sessionId: 's1' });
  const pwd = await shell.run('pwd', { sessionId: 's1' });
  assert.equal(pwd.output, '/workspace');
});

test('ToolRouter：未知工具与非法参数收敛为 toolError', async () => {
  resetIdCounter();
  const registry = new ToolRegistry();
  registry.register(
    { name: 'echo', description: 'e', kind: 'function', inputSchema: { type: 'object' } },
    async (args) => ({ success: true, output: `echo:${args.text}` }),
  );
  const router = new ToolRouter({ registry });
  const fs = new VirtualFS();
  const unknown = await router.execute({ callId: 'c1', name: 'nope', arguments: '{}' }, makeCtx({ callId: 'c1' }, fs));
  assert.equal(unknown.success, false);
  assert.ok(unknown.output.includes('unknown tool'));
  const broken = await router.execute({ callId: 'c2', name: 'echo', arguments: '{bad' }, makeCtx({ callId: 'c2' }, fs));
  assert.equal(broken.success, false);
  assert.ok(broken.output.includes('invalid arguments'));
});

test('executeBatch：结果顺序与调用一一对应，轨迹记录批次序号', async () => {
  resetIdCounter();
  const registry = new ToolRegistry();
  registry.register(
    { name: 'echo', description: 'e', kind: 'function', inputSchema: { type: 'object' } },
    async (args) => ({ success: true, output: `echo:${args.text}` }),
  );
  const router = new ToolRouter({ registry });
  const fs = new VirtualFS();
  const calls = [
    { callId: 'b1', name: 'echo', arguments: JSON.stringify({ text: 'one' }) },
    { callId: 'b2', name: 'ghost', arguments: '{}' },
    { callId: 'b3', name: 'echo', arguments: JSON.stringify({ text: 'three' }) },
  ];
  const results = await router.executeBatch(calls, (call) => makeCtx(call, fs));
  assert.equal(results.length, 3);
  assert.equal(results[0].output, 'echo:one');
  assert.equal(results[1].success, false);
  assert.equal(results[2].output, 'echo:three');
  assert.equal(router.trace.filter((entry) => entry.order !== undefined).length, 3);
});

test('registerBuiltinTools：注册四个内置工具，快照包含 shell 与 apply_patch', () => {
  resetIdCounter();
  const registry = new ToolRegistry();
  const shell = new VirtualShell({ fs: new VirtualFS(), cwd: '/workspace' });
  const specs = registerBuiltinTools(registry, {
    shell,
    checkWriteFor: () => () => ({ allowed: true }),
  });
  assert.equal(specs.length, 4);
  assert.deepEqual(registry.names(), ['shell', 'apply_patch', 'update_plan', 'view_image']);
  const snapshot = registry.snapshot().map((spec) => spec.name);
  assert.ok(snapshot.includes('shell'));
  assert.ok(snapshot.includes('apply_patch'));
});
