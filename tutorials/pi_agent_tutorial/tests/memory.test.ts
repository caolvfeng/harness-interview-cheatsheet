import assert from 'node:assert/strict';
import * as path from 'node:path';
import { test } from 'node:test';
import {
  MEMORY_SECTION_HEADER,
  buildSystemPromptWithMemory,
  loadProjectMemory,
  renderProjectMemory,
} from '../src/mini_pi/memory.ts';

const examplesDir = path.resolve(import.meta.dirname, '..', 'examples');

test('loadProjectMemory：从 cwd 向上扫描，根目录在前，同目录 override 优先', async () => {
  const cwd = path.join(examplesDir, 'memory-workspace', 'apps', 'service');
  const files = await loadProjectMemory(cwd);
  assert.deepEqual(
    files.map((f) => f.displayPath),
    ['../../AGENTS.md', 'AGENTS.override.md'],
  );
  assert.ok(files[0].content.includes('人民币元'));
  assert.ok(files[1].content.includes('Markdown 表格'));
  assert.ok(!files.some((f) => f.content.includes('被忽略的同目录文件')));
});

test('renderProjectMemory：空列表返回空字符串，有内容时带总标题与来源路径', async () => {
  assert.equal(renderProjectMemory([]), '');
  const files = await loadProjectMemory(path.join(examplesDir, 'memory-workspace', 'apps', 'service'));
  const rendered = renderProjectMemory(files);
  assert.ok(rendered.startsWith(MEMORY_SECTION_HEADER));
  assert.ok(rendered.includes('### ../../AGENTS.md'));
  assert.ok(rendered.includes('### AGENTS.override.md'));
});

test('buildSystemPromptWithMemory：无约定时原样返回，有约定时追加到末尾', async () => {
  const base = '基础提示';
  assert.equal(buildSystemPromptWithMemory(base, []), base);
  const files = await loadProjectMemory(path.join(examplesDir, 'memory-workspace', 'apps', 'service'));
  const composed = buildSystemPromptWithMemory(base, files);
  assert.ok(composed.startsWith('基础提示'));
  assert.ok(composed.includes('人民币元'));
  assert.ok(composed.includes('Markdown 表格'));
});

test('loadProjectMemory：不存在的目录不抛错，仅返回祖先中存在的约定', async () => {
  const files = await loadProjectMemory(path.join(examplesDir, 'memory-workspace', 'no-such-dir', 'deep'));
  assert.deepEqual(files.map((f) => f.displayPath), ['../../AGENTS.md']);
});