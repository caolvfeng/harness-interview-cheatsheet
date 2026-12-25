// 扩展组测试：rollout 持久化/恢复/fork、code-mode 目录与沙箱执行、skills 解析/发现/目录/提及、
// 多代理 spawn/深度守卫/消息板/工具注册。node:test + node:assert/strict。
import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, readFileSync, appendFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  nextId,
  VirtualFS,
} from '../mini_codex/index.ts';
import {
 RolloutRecorder,
  threadFromRollout,
  replayRollout,
  forkFromRollout,
  createRolloutCallbacks,
} from '../mini_codex/rollout.ts';
import { CodeModeHost } from '../mini_codex/codemode.ts';
import {
  parseSkillMd,
  discoverSkillsWithReport,
  skillsCatalog,
  mentionedSkills,
} from '../mini_codex/skills.ts';
import { AgentManager, registerMultiAgentTools, BUILTIN_ROLES } from '../mini_codex/agents.ts';

const tempRoot = mkdtempSync(join(tmpdir(), 'mini-codext-'));
after(() => rmSync(tempRoot, { recursive: true, force: true }));

function makeThread(overrides = {}) {
  return {
    id: 'thr_test',
    createdAt: '2026-12-24T00:00:00.000Z',
    cwd: '/workspace',
    model: 'codex-test',
    approvalPolicy: 'on-request',
    sandbox: 'workspace-write',
    status: 'idle',
    turns: [],
    ...overrides,
  };
}

// ---- rollout ----

test('recorder 写读往返：好行全部解析，badLines=0', () => {
  resetIdCounter();
  const path = join(tempRoot, 'roundtrip.jsonl');
  const recorder = new RolloutRecorder({ path, thread: makeThread() });
  recorder.recordSessionMeta();
  recorder.recordTurnStart({ id: 'turn_0001', index: 1, status: 'in_progress', items: [], tokenUsage: { inputTokens: 0, outputTokens: 0, totalTokens: 0 }, startedAt: '2026-12-24T00:00:01.000Z' });
  recorder.recordItem({ id: 'item_0001', type: 'user_message', turnId: 'turn_0001', createdAt: 't', text: 'hello' });
  recorder.recordTurnEnd({ id: 'turn_0001', index: 1, status: 'completed', items: [], tokenUsage: { inputTokens: 5, outputTokens: 3, totalTokens: 8 }, startedAt: 't', completedAt: 't' });
  recorder.close();

  const read = RolloutRecorder.read(path);
  assert.equal(read.badLines, 0);
  assert.equal(read.lines.length, 4);
  assert.equal(read.lines[0].type, 'session_meta');
  assert.equal(read.lines[0].threadId, 'thr_test');
});

test('坏 JSON 行被跳过并计数（容错）', () => {
  resetIdCounter();
  const path = join(tempRoot, 'broken.jsonl');
  appendFileSync(path, '{"type":"session_meta","threadId":"x"}\n{not json\n{"type":"event","event":{"seq":1}}\n', 'utf8');
  const read = RolloutRecorder.read(path);
  assert.equal(read.badLines, 1);
  assert.equal(read.lines.length, 2);
});

test('threadFromRollout 重建 turn 数、item 数与最后助手文本', () => {
  resetIdCounter();
  const path = join(tempRoot, 'resume.jsonl');
  const recorder = new RolloutRecorder({ path, thread: makeThread({ id: 'thr_resume' }) });
  recorder.recordSessionMeta();
  recorder.recordTurnStart({ id: 'turn_0001', index: 1, status: 'in_progress', items: [], tokenUsage: { inputTokens: 0, outputTokens: 0, totalTokens: 0 }, startedAt: 't' });
  recorder.recordItem({ id: 'item_0001', type: 'user_message', turnId: 'turn_0001', createdAt: 't', text: 'first' });
  recorder.recordItem({ id: 'item_0002', type: 'agent_message', turnId: 'turn_0001', createdAt: 't', text: 'answer-1' });
  recorder.recordTurnEnd({ id: 'turn_0001', index: 1, status: 'completed', items: [], tokenUsage: { inputTokens: 5, outputTokens: 3, totalTokens: 8 }, startedAt: 't', completedAt: 't' });
  recorder.recordTurnStart({ id: 'turn_0002', index: 2, status: 'in_progress', items: [], tokenUsage: { inputTokens: 0, outputTokens: 0, totalTokens: 0 }, startedAt: 't' });
  recorder.recordItem({ id: 'item_0003', type: 'agent_message', turnId: 'turn_0002', createdAt: 't', text: 'answer-2' });
  recorder.recordTurnEnd({ id: 'turn_0002', index: 2, status: 'completed', items: [], tokenUsage: { inputTokens: 2, outputTokens: 2, totalTokens: 4 }, startedAt: 't', completedAt: 't' });

  const { lines } = RolloutRecorder.read(path);
  const thread = threadFromRollout(lines);
  assert.equal(thread.turns.length, 2);
  assert.equal(thread.turns.flatMap((turn) => turn.items).length, 3);
  const last = [...thread.turns.flatMap((turn) => turn.items)].reverse().find((item) => item.type === 'agent_message');
  assert.equal(last.text, 'answer-2');
  assert.equal(thread.turns[0].status, 'completed');

  const replayed = replayRollout(lines);
  assert.equal(replayed.badLines, 0);
});

test('forkFromRollout：历史复制、新线程 id、parentThreadId 指回原线程、label 保留', () => {
  resetIdCounter();
  const path = join(tempRoot, 'fork.jsonl');
  const recorder = new RolloutRecorder({ path, thread: makeThread({ id: 'thr_parent' }) });
  recorder.recordSessionMeta();
  recorder.recordTurnStart({ id: 'turn_0001', index: 1, status: 'completed', items: [], tokenUsage: { inputTokens: 0, outputTokens: 0, totalTokens: 0 }, startedAt: 't', completedAt: 't' });
  recorder.recordItem({ id: 'item_0001', type: 'user_message', turnId: 'turn_0001', createdAt: 't', text: 'orig' });
  const { lines } = RolloutRecorder.read(path);

  const forked = forkFromRollout(lines, { newThreadId: nextId('thr'), label: 'branch-x' });
  assert.equal(forked.parentThreadId, 'thr_parent');
  assert.equal(forked.label, 'branch-x');
  assert.equal(forked.turns.length, 1);
  assert.equal(forked.turns[0].items.length, 1);
  assert.notEqual(forked.id, 'thr_parent');
});

test('createRolloutCallbacks：线程启动写 session_meta，可按 threadId 取记录器', () => {
  resetIdCounter();
  const dir = join(tempRoot, 'hooks');
  const hooks = createRolloutCallbacks(dir);
  const thread = makeThread({ id: 'thr_hook' });
  hooks.onThreadStart(thread);
  const recorder = hooks.recorderFor(thread.id);
  assert.ok(recorder);
  assert.equal(hooks.files().length, 1);
  const read = RolloutRecorder.read(recorder.path);
  assert.equal(read.lines[0].type, 'session_meta');
});

// ---- code mode ----

function makeRegistryWithTools(count) {
  const registry = new ToolRegistry();
  for (let index = 1; index <= count; index += 1) {
    const name = `tool_${String(index).padStart(3, '0')}`;
    registry.register(
      { name, description: `Tool entry ${index} with a reasonably long description for catalog budgeting`, kind: 'code_mode', inputSchema: { type: 'object' } },
      async (args) => ({ success: true, output: `${name}:${JSON.stringify(args)}`, itemType: 'tool_result' }),
    );
  }
  return registry;
}

function ctx(callId = 'call_t') {
  return {
    threadId: 'thr_ctx',
    turnId: 'turn_ctx',
    callId,
    cwd: '/workspace',
    fs: new VirtualFS(),
    sandbox: 'workspace-write',
    approvalPolicy: 'on-request',
    emit() {},
    async requestApproval() { return 'approved'; },
    services: {},
  };
}

test('catalog：预算内 listed，超出 hidden 并标记 truncated', () => {
  resetIdCounter();
  const registry = makeRegistryWithTools(20);
  const host = new CodeModeHost({ registry, budgetTokens: 20, maxResultChars: 500, timeoutMs: 1000 });
  const catalog = host.catalog();
  assert.ok(catalog.listed.length > 0);
  assert.ok(catalog.hidden.length > 0);
  assert.equal(catalog.truncated, true);
  assert.ok(catalog.text.includes('search("keyword")'));
});

test('execute：正常调用 tools.<name>(args)，calls 记录轨迹', async () => {
  resetIdCounter();
  const registry = makeRegistryWithTools(3);
  const host = new CodeModeHost({ registry, maxResultChars: 500, timeoutMs: 1000 });
  const out = await host.execute(`const r = await tools.tool_001({ q: 'x' }); return r;`, await ctx());
  assert.equal(out.ok, true);
  assert.deepEqual(out.calls, ['tool_001']);
  assert.ok(out.result.startsWith('tool_001:'));
});

test('execute：search(keyword) 返回匹配工具名数组', async () => {
  resetIdCounter();
  const registry = makeRegistryWithTools(10);
  const host = new CodeModeHost({ registry, timeoutMs: 1000 });
  const out = await host.execute(`return search("tool_");`, await ctx());
  assert.equal(out.ok, true);
  assert.ok(out.result.includes('tool_001'));
  assert.ok(out.result.includes('tool_010'));
});

test('execute：超长返回被截断到 maxResultChars', async () => {
  resetIdCounter();
  const registry = makeRegistryWithTools(1);
  const host = new CodeModeHost({ registry, maxResultChars: 80, timeoutMs: 1000 });
  const out = await host.execute(`return 'y'.repeat(1000);`, await ctx());
  assert.equal(out.ok, true);
  assert.equal(out.result.length, 80);
});

test('execute：沙箱异常转成 ok:false + message', async () => {
  resetIdCounter();
  const registry = makeRegistryWithTools(1);
  const host = new CodeModeHost({ registry, timeoutMs: 1000 });
  const out = await host.execute(`throw new Error('boom');`, await ctx());
  assert.equal(out.ok, false);
  assert.equal(out.error, 'boom');
});

test('execute：await 悬挂超时返回 code mode timeout', async () => {
  resetIdCounter();
  const registry = makeRegistryWithTools(1);
  const host = new CodeModeHost({ registry, timeoutMs: 60 });
  const out = await host.execute(`await new Promise(() => {});`, await ctx());
  assert.equal(out.ok, false);
  assert.equal(out.error, 'code mode timeout');
});

test('install：幂等注册唯一 execute 工具', () => {
  resetIdCounter();
  const registry = makeRegistryWithTools(2);
  const host = new CodeModeHost({ registry, timeoutMs: 1000 });
  const first = host.install();
  const second = host.install();
  assert.equal(registry.names().filter((n) => n === 'execute').length, 1);
  assert.equal(first.name, second.name);
  assert.equal(registry.spec('execute').kind, 'code_mode');
});

// ---- skills ----

const SKILL_FILES = {
  '/root/skills/pdf-tools/SKILL.md': ['---', 'name: "pdf-tools"', 'description: 抽取与合并 PDF', '---', '# PDF', 'body-a'].join('\n'),
  '/root/skills/web/SKILL.md': ['---', 'description: 检索公开网页（无 name，目录名兜底）', '---', '# Web', 'body-b'].join('\n'),
  '/root/skills/broken/SKILL.md': 'no frontmatter here',
};

test('parseSkillMd：引号 name、目录名兜底、坏文件三种情况', () => {
  resetIdCounter();
  const named = parseSkillMd(SKILL_FILES['/root/skills/pdf-tools/SKILL.md'], '/root/skills/pdf-tools/SKILL.md');
  assert.equal(named.ok, true);
  assert.equal(named.skill.name, 'pdf-tools');
  assert.ok(named.skill.body.includes('body-a'));

  const fallback = parseSkillMd(SKILL_FILES['/root/skills/web/SKILL.md'], '/root/skills/web/SKILL.md');
  assert.equal(fallback.ok, true);
  assert.equal(fallback.skill.name, 'web');

  const bad = parseSkillMd(SKILL_FILES['/root/skills/broken/SKILL.md'], '/root/skills/broken/SKILL.md');
  assert.equal(bad.ok, false);
});

test('discoverSkillsWithReport：root 顺序 + 名称字典序，坏文件进 skipped', () => {
  resetIdCounter();
  const { skills, skipped } = discoverSkillsWithReport(SKILL_FILES, ['/root/skills']);
  assert.equal(skills.map((s) => s.name).join(','), 'pdf-tools,web');
  assert.equal(skipped.length, 1);
  assert.equal(skipped[0].path, '/root/skills/broken/SKILL.md');
});

test('skillsCatalog：预算不足时 omitted 并 truncated', () => {
  resetIdCounter();
  const { skills } = discoverSkillsWithReport(SKILL_FILES, ['/root/skills']);
  const tight = skillsCatalog(skills, { budgetChars: 40 });
  assert.equal(tight.truncated, true);
  assert.ok(tight.omitted.length >= 1);
  const full = skillsCatalog(skills);
  assert.equal(full.truncated, false);
});

test('mentionedSkills：$ 提及与显式名称都能命中', () => {
  resetIdCounter();
  const { skills } = discoverSkillsWithReport(SKILL_FILES, ['/root/skills']);
  const mentioned = mentionedSkills('use $pdf-tools now', skills);
  assert.deepEqual(mentioned, ['pdf-tools']);
  const explicit = mentionedSkills('the web skill is fine', skills);
  assert.deepEqual(explicit, ['web']);
});

// ---- agents ----

function setupAgentEnv(maxDepth = 2) {
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();
  const childModel = new ScriptedModel({ id: 'p-child', models: ['codex-child'], script: [{ text: 'child summary' }] });
  models.register(childModel);
  const manager = new ThreadManager({ store, events, models, tools, maxIterations: 4 });
  const agents = new AgentManager({ manager, events, maxDepth });
  return { events, store, models, tools, manager, agents };
}

test('BUILTIN_ROLES 至少含 default / explorer / worker，沙箱受限', () => {
  resetIdCounter();
  const names = BUILTIN_ROLES.map((r) => r.name);
  assert.deepEqual(names, ['default', 'explorer', 'worker']);
  assert.equal(BUILTIN_ROLES.find((r) => r.name === 'explorer').sandbox, 'read-only');
  assert.equal(BUILTIN_ROLES.find((r) => r.name === 'worker').sandbox, 'workspace-write');
});

test('spawn：登记子代理、depth=1、summary 取自最终文本', async () => {
  resetIdCounter();
  const { manager, agents } = setupAgentEnv(2);
  const parent = manager.startThread({ model: 'codex-child' });
  const record = await agents.spawn(parent.id, 'explorer', 'inspect', { model: 'codex-child' });
  assert.equal(record.status, 'done');
  assert.equal(record.depth, 1);
  assert.equal(record.summary, 'child summary');
  assert.equal(agents.depthOf(record.threadId), 1);
  assert.equal(agents.list().length, 1);
});

test('深度守卫：超过 maxDepth 抛 max depth exceeded', async () => {
  resetIdCounter();
  const { manager, agents } = setupAgentEnv(1);
  const parent = manager.startThread({ model: 'codex-child' });
  const child = await agents.spawn(parent.id, 'worker', 'do it', { model: 'codex-child' });
  await assert.rejects(
    () => agents.spawn(child.threadId, 'worker', 'go deeper', { model: 'codex-child' }),
    /max depth exceeded/,
  );
});

test('sendMessage：运行中接受，已 done 拒收返回 false', async () => {
  resetIdCounter();
  const { manager, agents } = setupAgentEnv(2);
  const parent = manager.startThread({ model: 'codex-child' });
  const record = await agents.spawn(parent.id, 'worker', 'do it', { model: 'codex-child' });
  assert.equal(agents.sendMessage(record.agentId, 'parent', 'late'), false);
});

test('registerMultiAgentTools：注册 spawn/send/wait 三个 multi_agent 工具', () => {
  resetIdCounter();
  const { tools, manager, agents } = setupAgentEnv(2);
  const parent = manager.startThread({ model: 'codex-child' });
  const specs = registerMultiAgentTools(tools, agents, { parentThreadId: parent.id });
  assert.equal(specs.length, 3);
  assert.deepEqual(tools.names(), ['spawn_agent', 'send_message', 'wait_agent']);
  assert.ok(specs.every((spec) => spec.kind === 'multi_agent'));
});
