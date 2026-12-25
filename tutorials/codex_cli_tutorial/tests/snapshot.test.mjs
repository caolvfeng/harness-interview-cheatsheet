// 快照与案例清单的守卫：32 个案例全部可发现、可运行、快照存在且逐字节一致。
// 这里直接驱动 demos/run_all.mjs，避免在测试里重复实现驱动逻辑。
import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');

function runAll(args) {
  return execFileSync(process.execPath, [join(root, 'demos', 'run_all.mjs'), ...args], {
    cwd: root,
    encoding: 'utf8',
  });
}

test('run_all --list 列出 32 个案例，且顺序为前置课在前、demo 升序', () => {
  const output = runAll(['--list']);
  const lines = output.trim().split('\n');
  assert.equal(lines.at(-1), '共 32 个案例');
  const files = lines.slice(0, -1).map((line) => line.split('\t')[1]);
  assert.equal(files.length, 32);
  assert.deepEqual(files.slice(0, 2).sort(), ['prelude_jsonl_events.mjs', 'prelude_ts_types.mjs']);
  assert.equal(files[2], 'demo_01_protocol_queue.mjs');
  assert.equal(files.at(-1), 'demo_30_compare_harness.mjs');
});

test('每个案例都有导出 name 与 run()，且名字不与快照文件冲突', () => {
  const output = runAll(['--list']);
  const rows = output.trim().split('\n').slice(0, -1).map((line) => line.split('\t'));
  const names = rows.map(([name]) => name);
  assert.equal(new Set(names).size, names.length);
  for (const [name, file] of rows) {
    const text = readFileSync(join(root, 'demos', file), 'utf8');
    assert.match(text, /export\s+(const|let)\s+name\s*=/, `${file} 缺少 export const name`);
    assert.match(text, /export\s+async\s+function\s+run\s*\(/, `${file} 缺少 export async function run`);
    if (file.startsWith('demo_')) {
      assert.equal(name, file.slice(5, -4), `${file} 的 name 应等于去前缀的编号名`);
    }
  }
});

test('32 份快照文件都存在、可解析为 JSON、以换行结尾且顶层为对象', () => {
  const output = runAll(['--list']);
  const rows = output.trim().split('\n').slice(0, -1).map((line) => line.split('\t'));
  const missing = [];
  for (const [name] of rows) {
    const path = join(root, 'outputs', 'expected', name + '.json');
    if (!existsSync(path)) {
      missing.push(name);
      continue;
    }
    const text = readFileSync(path, 'utf8');
    assert.ok(text.endsWith('\n'), `${name}.json 应以换行结尾`);
    const parsed = JSON.parse(text);
    assert.equal(typeof parsed, 'object');
    assert.notEqual(parsed, null);
  }
  assert.deepEqual(missing, []);
});

test('run_all --check 全量运行：32/32 快照逐字节一致', () => {
  const output = runAll(['--check']);
  assert.match(output, /快照一致：32\/32/);
});