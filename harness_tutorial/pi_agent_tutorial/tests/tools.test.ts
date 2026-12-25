import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { test } from 'node:test';
import {
  createDefaultTools,
  resolveInWorkspace,
} from '../src/mini_pi/default_tools.ts';
import {
  createErrorToolResult,
  createTextResult,
  toToolDefinition,
  validateToolArguments,
  type AgentTool,
} from '../src/mini_pi/tools.ts';
import { makeTempDir } from './helpers.ts';

const calcTool: AgentTool = {
  name: 'calc',
  description: '计算',
  parameters: {
    type: 'object',
    properties: {
      a: { type: 'number' },
      mode: { type: 'string', enum: ['add', 'mul'] },
      tags: { type: 'array', items: { type: 'string' } },
    },
    required: ['a'],
  },
  async execute() {
    return createTextResult('ok');
  },
};

test('validateToolArguments：合法参数原样返回', () => {
  const args = validateToolArguments(calcTool, { a: 1, mode: 'add', tags: ['x'] });
  assert.deepEqual(args, { a: 1, mode: 'add', tags: ['x'] });
});

test('validateToolArguments：缺必填字段 / 类型不符 / 枚举不符 / 非对象 都抛错', () => {
  assert.throws(() => validateToolArguments(calcTool, {}), /缺少必填字段 "a"/);
  assert.throws(() => validateToolArguments(calcTool, { a: '1' }), /字段 "a" 需要 number/);
  assert.throws(() => validateToolArguments(calcTool, { a: 1, mode: 'div' }), /必须是 add \| mul 之一/);
  assert.throws(() => validateToolArguments(calcTool, { a: 1, tags: ['x', 2] }), /字段 "tags\[1\]" 需要 string/);
  assert.throws(() => validateToolArguments(calcTool, 'not-an-object'), /需要 object/);
});

test('tool 声明与结果构造的小函数', () => {
  assert.deepEqual(toToolDefinition(calcTool), {
    name: 'calc',
    description: '计算',
    parameters: calcTool.parameters,
  });
  const err = createErrorToolResult('出错了');
  assert.equal(err.isError, true);
  assert.equal(err.content[0].text, '出错了');
  assert.equal(createTextResult('abc').isError, undefined);
});

test('resolveInWorkspace：越界路径被拒绝', () => {
  const root = path.resolve('C:/work/ws');
  assert.equal(resolveInWorkspace(root, 'a/b.txt').startsWith(root), true);
  // 用 path.resolve 构造一个一定越界的输入（Windows/Linux 通用）
  assert.throws(() => resolveInWorkspace(root, path.join('..', 'evil.txt')), /路径越界/);
  assert.throws(() => resolveInWorkspace(root, 'C:/Windows/system.ini'), /路径越界|不能|绝对/);
});

test('默认工具：write → read → edit 闭环', async () => {
  const workspace = await makeTempDir();
  const tools = createDefaultTools(workspace);
  const byName = new Map(tools.map((t) => [t.name, t]));
  assert.deepEqual([...byName.keys()], ['read', 'write', 'edit', 'bash']);

  const write = byName.get('write')!;
  const read = byName.get('read')!;
  const edit = byName.get('edit')!;

  await write.execute('c1', { path: 'notes/a.txt', content: '第一行\n第二行\n第三行\n' });
  const readAll = await read.execute('c2', { path: 'notes/a.txt' });
  const readAllDetails = readAll.details as { totalLines: number; truncated: boolean; returnedLines: number };
  assert.equal(readAll.content[0].text, '第一行\n第二行\n第三行\n'); // 按行拼接，保留末尾空行
  assert.equal(readAllDetails.totalLines, 4); // 末尾换行产生一个空行

  // offset/limit 分页
  const page = await read.execute('c3', { path: 'notes/a.txt', offset: 1, limit: 1 });
  const pageDetails = page.details as { totalLines: number; truncated: boolean; returnedLines: number };
  assert.equal(page.content[0].text, '第二行');
  assert.equal(pageDetails.truncated, true);
  assert.equal(pageDetails.returnedLines, 1);

  // edit 成功
  const edited = await edit.execute('c4', { path: 'notes/a.txt', oldText: '第二行', newText: '第二行（已修改）' });
  assert.match(edited.content[0].text, /替换 1 处/);
  assert.equal((await fs.readFile(path.join(workspace, 'notes/a.txt'), 'utf8')).includes('第二行（已修改）'), true);

  // edit 找不到 / 多处匹配都失败
  await assert.rejects(() => edit.execute('c5', { path: 'notes/a.txt', oldText: '不存在的文本', newText: 'x' }), /未找到/);
  await write.execute('c6', { path: 'dup.txt', content: 'aaa\naaa\n' });
  await assert.rejects(() => edit.execute('c7', { path: 'dup.txt', oldText: 'aaa', newText: 'b' }), /出现了 2 次/);
});

test('默认工具：越界路径读取被拒绝，bash 能执行命令', async () => {
  const workspace = await makeTempDir();
  const tools = createDefaultTools(workspace);
  const read = tools.find((t) => t.name === 'read')!;
  const bash = tools.find((t) => t.name === 'bash')!;

  await assert.rejects(() => read.execute('c1', { path: '../../etc/passwd' }), /路径越界/);

  const result = await bash.execute('c2', { command: 'node -e "console.log(2+3)"' });
  assert.equal(result.isError, undefined);
  assert.equal(result.content[0].text.trim(), '5');

  const failed = await bash.execute('c3', { command: 'node -e "process.exit(3)"' });
  assert.equal(failed.isError, true);
});