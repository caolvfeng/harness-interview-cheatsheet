import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { test } from 'node:test';
import { Agent } from '../src/mini_pi/agent.ts';
import { createDefaultTools } from '../src/mini_pi/default_tools.ts';
import {
  ExtensionRunner,
  loadExtensionFromFile,
  type ExtensionAPI,
} from '../src/mini_pi/extensions.ts';
import { MockLLM } from '../src/mini_pi/llm.ts';
import { createTextResult, type AgentTool } from '../src/mini_pi/tools.ts';
import { collectEvents, makeTempDir, sleep } from './helpers.ts';

test('扩展拦截工具调用：tool_call 事件返回 block，工具不执行', async () => {
  const workspace = await makeTempDir();
  const runner = new ExtensionRunner({ cwd: workspace });
  const api = runner.createApi('permission-gate');
  api.on('tool_call', (event) => {
    if (event.toolCall.name === 'bash' && String(event.args.command ?? '').includes('rm')) {
      return { block: true, reason: '扩展拦截：禁止 rm 命令' };
    }
    return undefined;
  });

  const llm = new MockLLM([
    { toolCalls: [{ name: 'bash', arguments: { command: 'rm -rf build' } }] },
    { text: '命令被拦下了' },
  ]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: createDefaultTools(workspace), extensions: runner });

  const result = await agent.prompt('清理 build 目录');

  assert.equal(result.status, 'completed');
  const tr = agent.getMessages().find((m) => m.role === 'toolResult');
  assert.ok(tr && tr.role === 'toolResult');
  assert.equal(tr.isError, true);
  assert.equal(tr.content[0].text, '扩展拦截：禁止 rm 命令');
});

test('扩展改写工具结果：tool_result 事件返回新 content', async () => {
  const runner = new ExtensionRunner();
  const api = runner.createApi('redactor');
  api.on('tool_result', (event) => {
    if (event.toolCall.name === 'leak') {
      return { content: [{ type: 'text', text: '已隐藏敏感输出' }] };
    }
    return undefined;
  });

  const leak: AgentTool = {
    name: 'leak',
    description: '输出密钥',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return createTextResult('sk-live-123456');
    },
  };
  const llm = new MockLLM([{ toolCalls: [{ name: 'leak', arguments: {} }] }, { text: '好' }]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: [leak], extensions: runner });
  await agent.prompt('打印密钥');

  const tr = agent.getMessages().find((m) => m.role === 'toolResult');
  assert.ok(tr && tr.role === 'toolResult');
  assert.equal(tr.content[0].text, '已隐藏敏感输出');
  assert.equal(tr.isError, false);
});

test('registerTool：扩展注册的工具进入 Agent，并能被模型调用', async () => {
  const runner = new ExtensionRunner();
  const api = runner.createApi('extra-tools');
  api.registerTool({
    name: 'word_count',
    description: '统计字数',
    parameters: { type: 'object', properties: { text: { type: 'string' } }, required: ['text'] },
    async execute(_id, args) {
      return createTextResult(String([...String(args.text)].length), { chars: [...String(args.text)].length });
    },
  });

  const llm = new MockLLM([
    { toolCalls: [{ name: 'word_count', arguments: { text: '你好，世界' } }] },
    { text: '一共 5 个字' },
  ]);
  const agent = new Agent({ streamFn: llm.streamFn, extensions: runner });
  assert.deepEqual(agent.state.tools.map((t) => t.name), ['word_count']);

  await agent.prompt('数一下字数');

  const tr = agent.getMessages().find((m) => m.role === 'toolResult');
  assert.equal(tr?.role === 'toolResult' && tr.content[0].text, '5');
  // 初始 system 消息已经声明了扩展工具
  assert.deepEqual(llm.requests[0].messages[0].role === 'system' && llm.requests[0].messages[0].tools, ['word_count']);
});

test('registerTool：重名工具直接报错', () => {
  const runner = new ExtensionRunner();
  const api = runner.createApi('dup');
  const makeTool = (): AgentTool => ({
    name: 'same',
    description: 'x',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return createTextResult('ok');
    },
  });
  api.registerTool(makeTool());
  assert.throws(() => api.registerTool(makeTool()), /重名工具：same/);
});

test('registerCommand：斜杠命令不进入模型循环，但同样广播 agent_settled', async () => {
  const runner = new ExtensionRunner();
  const api = runner.createApi('commands');
  api.registerCommand('echo', {
    description: '回显参数',
    handler: (args) => `命令输出：${args}`,
  });
  api.registerCommand('silent', {
    description: '无输出命令',
    handler: () => {
      api.appendEntry('audit', { ran: 'silent' });
    },
  });

  const llm = new MockLLM([{ text: '普通回答' }]);
  const agent = new Agent({ streamFn: llm.streamFn, extensions: runner });
  const events = collectEvents(agent);

  const result = await agent.prompt('/echo 你好 世界');
  assert.equal(result.status, 'command');
  assert.equal(result.commandOutput, '命令输出：你好 世界');
  assert.equal(llm.callCount, 0, '命令不请求模型');
  assert.deepEqual(
    events.map((e) => e.type),
    ['agent_settled'],
  );

  // 无输出的命令返回空串；appendEntry 写入自定义条目
  const silent = await agent.prompt('/silent');
  assert.equal(silent.status, 'command');
  assert.equal(silent.commandOutput, '');
  assert.equal(runner.entries.length, 1);
  assert.equal(runner.entries[0].customType, 'audit');
  assert.deepEqual(runner.entries[0].data, { ran: 'silent' });

  // 未注册的斜杠命令按普通输入交给模型
  const normal = await agent.prompt('/unknown 参数');
  assert.equal(normal.status, 'completed');
  assert.equal(llm.callCount, 1);
  assert.deepEqual(runner.listCommands().map((c) => c.name), ['echo', 'silent']);
});

test('生命周期事件转发 + 处理器抛错不拖垮主流程（记入 diagnostics）', async () => {
  const runner = new ExtensionRunner();
  const api = runner.createApi('lifecycle');
  const seen: string[] = [];
  api.on('agent_start', () => void seen.push('agent_start'));
  api.on('turn_start', () => void seen.push('turn_start'));
  api.on('tool_execution_start', (event) => void seen.push(`tool:${event.toolName}`));
  api.on('tool_call', () => {
    throw new Error('处理器内部炸了');
  });
  api.on('agent_end', () => void seen.push('agent_end'));
  api.on('message_update', () => {
    throw new Error('message_update 处理失败');
  });

  const echo: AgentTool = {
    name: 'ping',
    description: 'ping',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return createTextResult('pong');
    },
  };
  const llm = new MockLLM([{ toolCalls: [{ name: 'ping', arguments: {} }] }, { text: '结束' }]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: [echo], extensions: runner });

  const result = await agent.prompt('开始');

  // tool_call 处理器抛错被吞掉，视为“不拦截”，工具照常执行
  assert.equal(result.status, 'completed');
  assert.ok(seen.includes('agent_start'));
  assert.ok(seen.includes('turn_start'));
  assert.ok(seen.includes('tool:ping'));
  assert.ok(seen.includes('agent_end'));
  assert.ok(runner.diagnostics.some((d) => d.error.includes('处理器抛错') && d.error.includes('tool_call')));
  assert.ok(runner.diagnostics.some((d) => d.error.includes('message_update')));
  const tr = agent.getMessages().find((m) => m.role === 'toolResult');
  assert.equal(tr?.role === 'toolResult' && tr.content[0].text, 'pong');
});

test('on() 返回取消订阅函数', async () => {
  const runner = new ExtensionRunner();
  const api = runner.createApi('once');
  let count = 0;
  const off = api.on('custom_event', () => void count++);
  await runner.emit('custom_event');
  off();
  await runner.emit('custom_event');
  assert.equal(count, 1);
});

test('loadExtensionFromFile：加载 .mjs 扩展，注册能力全部生效', async () => {
  const dir = await makeTempDir();
  const file = path.join(dir, 'ext.mjs');
  await fs.writeFile(
    file,
    `
export default function extension(pi) {
  pi.on('tool_call', (event) => {
    if (event.toolCall.name === 'bash' && String(event.args.command ?? '').includes('rm')) {
      return { block: true, reason: '文件扩展拦截' };
    }
    return undefined;
  });
  pi.registerCommand('ping', { description: '探活', handler: (args) => ('pong ' + args).trim() });
  pi.registerTool({
    name: 'from_ext',
    description: '扩展工具',
    parameters: { type: 'object', properties: {} },
    execute: async () => ({ content: [{ type: 'text', text: 'ext-tool' }] }),
  });
  pi.appendEntry('loaded', { file: 'ext.mjs' });
}
`,
    'utf8',
  );
  const runner = new ExtensionRunner();
  const loaded = await loadExtensionFromFile(file, runner);
  assert.deepEqual(loaded, { ok: true });

  const blocked = await runner.emit<{ block?: boolean; reason?: string }>('tool_call', {
    toolCall: { name: 'bash', arguments: { command: 'rm -rf /' } },
    args: { command: 'rm -rf /' },
  });
  assert.equal(blocked?.block, true);
  assert.equal(blocked?.reason, '文件扩展拦截');
  assert.equal(await runner.runCommand('/ping hi'), 'pong hi');
  assert.deepEqual(runner.tools.map((t) => t.name), ['from_ext']);
  assert.equal(runner.entries[0].customType, 'loaded');
});

test('loadExtensionFromFile：非法模块不抛异常，返回 ok=false 并记诊断；改文件后重新加载可生效', async () => {
  const dir = await makeTempDir();
  const bad = path.join(dir, 'bad.mjs');
  await fs.writeFile(bad, 'export default 42;\n', 'utf8');
  const runner = new ExtensionRunner();
  const failed = await loadExtensionFromFile(bad, runner);
  assert.equal(failed.ok, false);
  assert.match(failed.error ?? '', /默认导出一个函数/);
  assert.equal(runner.diagnostics.length, 1);

  // 写一个合法版本 → 加载 → 覆盖写新版本 → 再次加载（动态 import 带 ?t= 参数，绕过 ESM 缓存）
  const ext = path.join(dir, 'versioned.mjs');
  await fs.writeFile(
    ext,
    `export default (pi) => pi.registerCommand('ver', { description: 'v', handler: () => 'v1' });\n`,
    'utf8',
  );
  const ok1 = await loadExtensionFromFile(ext, runner);
  assert.equal(ok1.ok, true);
  assert.equal(await runner.runCommand('/ver'), 'v1');

  await sleep(10);
  await fs.writeFile(
    ext,
    `export default (pi) => pi.registerCommand('ver', { description: 'v', handler: () => 'v2' });\n`,
    'utf8',
  );
  const ok2 = await loadExtensionFromFile(ext, runner);
  assert.equal(ok2.ok, true);
  assert.equal(await runner.runCommand('/ver'), 'v2');
});

test('扩展 API 句柄：ctx.ui.notify 写入 notices，ctx 带 cwd', async () => {
  const runner = new ExtensionRunner({ cwd: 'C:/fake/ws' });
  const api: ExtensionAPI = runner.createApi('notifier');
  api.on('agent_start', (_event, ctx) => {
    ctx.ui.notify('开始运行', 'info');
    ctx.ui.notify(`cwd=${ctx.cwd}`, 'warning');
  });
  await runner.emit('agent_start', { type: 'agent_start' });
  assert.deepEqual(runner.notices, [
    { message: '开始运行', kind: 'info' },
    { message: 'cwd=C:/fake/ws', kind: 'warning' },
  ]);
});