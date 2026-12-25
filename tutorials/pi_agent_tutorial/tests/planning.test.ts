import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { test } from 'node:test';
import {
  Agent,
  ExtensionRunner,
  MockLLM,
  createDefaultTools,
  getMessageText,
  loadExtensionFromFile,
} from '../src/mini_pi/index.ts';

const extensionFile = path.resolve(import.meta.dirname, '..', 'examples', 'planning', 'planning.ts');

test('规划扩展：注册 write_todos 工具与 /todos 命令，加载失败进入 diagnostics', async () => {
  const runner = new ExtensionRunner({ cwd: os.tmpdir() });
  const loaded = await loadExtensionFromFile(extensionFile, runner);
  assert.equal(loaded.ok, true);
  assert.deepEqual(runner.tools.map((t) => t.name), ['write_todos']);
  assert.equal(runner.listCommands()[0].name, 'todos');
  const initial = await runner.commands.get('todos')!.handler('', runner.context);
  assert.ok(String(initial).includes('暂无待办'));
});

test('计划闸门：未登记 in_progress 待办时 write 被拦截，登记后放行', async () => {
  const workspace = await fs.mkdtemp(path.join(os.tmpdir(), 'pi-plan-test-'));
  try {
    const runner = new ExtensionRunner({ cwd: workspace });
    assert.equal((await loadExtensionFromFile(extensionFile, runner)).ok, true);
    const llm = new MockLLM([
      { toolCalls: [{ name: 'write', arguments: { path: 'notes.txt', content: 'hello' } }] },
      { toolCalls: [{ name: 'write_todos', arguments: { todos: [{ content: '写 notes.txt', status: 'in_progress' }] } }] },
      { toolCalls: [{ name: 'write', arguments: { path: 'notes.txt', content: 'hello' } }] },
      { text: '完成' },
    ]);
    const agent = new Agent({ streamFn: llm.streamFn, tools: createDefaultTools(workspace), extensions: runner });
    const result = await agent.prompt('写文件');
    assert.equal(result.status, 'completed');
    const results = agent.getMessages().filter((m) => m.role === 'toolResult');
    assert.equal(results.length, 3);
    assert.equal(results[0].role === 'toolResult' && results[0].isError, true);
    assert.ok(results[0].role === 'toolResult' && getMessageText(results[0]).includes('计划闸门'));
    assert.equal(results[1].role === 'toolResult' && results[1].isError, false);
    assert.equal(results[2].role === 'toolResult' && results[2].isError, false);
    assert.equal(await fs.readFile(path.join(workspace, 'notes.txt'), 'utf8'), 'hello');
    assert.equal(runner.entries.length, 1);
    assert.equal(runner.entries[0].customType, 'todos');
  } finally {
    await fs.rm(workspace, { recursive: true, force: true });
  }
});

test('write_todos：同一时间多项 in_progress 被拒绝，待办内容保持不变', async () => {
  const workspace = await fs.mkdtemp(path.join(os.tmpdir(), 'pi-plan-test-'));
  try {
    const runner = new ExtensionRunner({ cwd: workspace });
    await loadExtensionFromFile(extensionFile, runner);
    const tool = runner.tools[0];
    const ok = await tool.execute('t1', { todos: [{ content: 'a', status: 'in_progress' }] });
    assert.equal(ok.isError, undefined);
    const bad = await tool.execute('t2', { todos: [{ content: 'a', status: 'in_progress' }, { content: 'b', status: 'in_progress' }] });
    assert.equal(bad.isError, true);
    const output = await runner.commands.get('todos')!.handler('', runner.context);
    assert.ok(String(output).includes('#1 a'));
  } finally {
    await fs.rm(workspace, { recursive: true, force: true });
  }
});