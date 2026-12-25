// 分层边界：用测试守住「谁能 import 谁」与「谁能碰宿主能力」。
// 规则是数据，扫描源码文本里的 import/export-from 语句；违规逐条给出 文件 -> 目标。
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const srcDir = join(here, '..', 'mini_codex');
const files = readdirSync(srcDir).filter((name) => name.endsWith('.ts') && name !== 'index.ts');

function importsOf(fileName) {
  const text = readFileSync(join(srcDir, fileName), 'utf8');
  const targets = [];
  for (const match of text.matchAll(/^import\s+(?:type\s+)?(?:[^'"]*?)\s*from\s*['"]([^'"]+)['"]/gm)) {
    targets.push(match[1]);
  }
  return { text, targets };
}

// 规则表：文件名 → 禁止导入的模块名或宿主模块
const RULES = {
  'util.ts': { forbid: ['./', 'node:'] }, // 叶子：不依赖任何项目模块与宿主 API
  'workspace.ts': { forbid: ['./', 'node:'] },
  'approval_types.ts': { forbid: ['./', 'node:'] },
  'hook_types.ts': { forbid: ['./', 'node:'] },
  'protocol.ts': { forbid: ['./thread', './tools', './model', './loop', './thread_manager', 'node:'] },
  'thread.ts': { forbid: ['./tools', './model', './loop', './thread_manager', 'node:'] },
  'model.ts': { forbid: ['./loop', './thread_manager', 'node:'] },
  'tools.ts': { forbid: ['./loop', './thread_manager', 'node:'] },
  'loop.ts': { forbid: ['./thread_manager', 'node:'] },
  'thread_manager.ts': { forbid: ['runtime.ts', 'node:'] },
};

test('边界规则：底层模块不反向依赖上层模块', () => {
  const violations = [];
  for (const [fileName, rule] of Object.entries(RULES)) {
    if (!files.includes(fileName)) continue;
    const { targets } = importsOf(fileName);
    for (const target of targets) {
      for (const banned of rule.forbid) {
        if (target.startsWith(banned)) violations.push(`${fileName} -> ${target}`);
      }
    }
  }
  assert.deepEqual(violations, []);
});

test('宿主能力收敛：只有白名单模块能 import node: 内置模块', () => {
  const allowed = {
    'rollout.ts': ['node:fs', 'node:path'],
    'mcp.ts': ['node:child_process'],
    'codemode.ts': ['node:vm'],
    'skills.ts': ['node:path'],
  };
  const violations = [];
  for (const fileName of files) {
    const { targets } = importsOf(fileName);
    for (const target of targets) {
      if (!target.startsWith('node:')) continue;
      const ok = (allowed[fileName] ?? []).some((prefix) => target === prefix || target.startsWith(prefix + '/'));
      if (!ok) violations.push(`${fileName} -> ${target}`);
    }
  }
  assert.deepEqual(violations, []);
});

test('每个模块都带中文头注释，且不出现需要编译的 TS 语法', () => {
  const offenders = [];
  for (const fileName of files) {
    const { text } = importsOf(fileName);
    const head = text.split('\n').slice(0, 6).join('\n');
    if (!/[\u4e00-\u9fa5]/.test(head)) offenders.push(`${fileName}: missing chinese header`);
    // 可擦除语法约束：enum / namespace / 参数属性 / abstract class 都不允许
    if (/^\s*(export\s+)?enum\s+/m.test(text)) offenders.push(`${fileName}: enum`);
    if (/^\s*(export\s+)?namespace\s+/m.test(text)) offenders.push(`${fileName}: namespace`);
    if (/^\s*(export\s+)?abstract\s+class\s+/m.test(text)) offenders.push(`${fileName}: abstract class`);
    if (/constructor\s*\([^)]*\b(private|public|protected|readonly)\s+\w+/m.test(text)) offenders.push(`${fileName}: parameter property`);
  }
  assert.deepEqual(offenders, []);
});

test('相对导入都带扩展名 .ts，且指向真实存在的文件', () => {
  const violations = [];
  for (const fileName of files) {
    const { targets } = importsOf(fileName);
    for (const target of targets) {
      if (!target.startsWith('.')) continue;
      if (!target.endsWith('.ts')) violations.push(`${fileName} -> ${target} (missing .ts)`);
      const resolved = target.replace('./', '');
      if (!files.includes(resolved) && resolved !== 'index.ts') violations.push(`${fileName} -> ${target} (missing file)`);
    }
  }
  assert.deepEqual(violations, []);
});