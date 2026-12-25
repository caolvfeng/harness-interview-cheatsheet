// 文档一致性：35 节章节 JSON ↔ OUTLINE 映射 ↔ 案例/快照 ↔ README ↔ Word 构建脚本。
// 这是「讲义写了但代码没有 / 代码改了但讲义没同步」的闸门。
import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');
const chaptersDir = join(root, 'word', 'chapters');

const PRELUDE = ['prelude_01.json', 'prelude_02.json', 'prelude_03.json', 'prelude_04.json'];
const MAIN = Array.from({ length: 31 }, (_, index) => `ch${String(index + 1).padStart(2, '0')}.json`);
const ALL = [...PRELUDE, ...MAIN];

function load(fileName) {
  return JSON.parse(readFileSync(join(chaptersDir, fileName), 'utf8'));
}

test('章节文件齐全：4 节前置课 + 31 章，共 35 个 JSON', () => {
  const files = readdirSync(chaptersDir).filter((name) => name.endsWith('.json')).sort();
  assert.deepEqual(files, [...ALL].sort());
  assert.equal(ALL.length, 35);
});

test('每章 title 的编号与文件名一致，且篇名在七篇之内', () => {
  const parts = [
    '第零篇 前置课',
    '第一篇 架构底座与运行脊柱',
    '第二篇 上下文、知识与压缩',
    '第三篇 工具系统与执行环境',
    '第四篇 治理、扩展与多代理',
    '第五篇 协议、前端与交付形态',
    '第六篇 综合复盘与求职',
  ];
  const seenParts = new Set();
  for (const fileName of ALL) {
    const chapter = load(fileName);
    assert.ok(parts.includes(chapter.part), `${fileName} part 非法: ${chapter.part}`);
    seenParts.add(chapter.part);
    if (fileName.startsWith('prelude_')) {
      const index = Number(fileName.match(/prelude_0(\d)/)[1]);
      assert.match(chapter.title, new RegExp(`^0\\.${index} `), `${fileName} title 编号不符`);
    } else {
      const index = Number(fileName.match(/ch(\d+)/)[1]);
      assert.match(chapter.title, new RegExp(`^${index} `), `${fileName} title 编号不符`);
    }
  }
  assert.deepEqual([...seenParts].sort(), [...parts].sort());
});

test('篇章归属与 OUTLINE 一致：本篇章节不跨篇', () => {
  const expectedPart = (index) => {
    if (index <= 6) return '第一篇 架构底座与运行脊柱';
    if (index <= 11) return '第二篇 上下文、知识与压缩';
    if (index <= 18) return '第三篇 工具系统与执行环境';
    if (index <= 25) return '第四篇 治理、扩展与多代理';
    if (index <= 28) return '第五篇 协议、前端与交付形态';
    return '第六篇 综合复盘与求职';
  };
  for (let index = 0; index < 4; index += 1) {
    assert.equal(load(PRELUDE[index]).part, '第零篇 前置课', PRELUDE[index]);
  }
  for (let index = 1; index <= 31; index += 1) {
    const fileName = `ch${String(index).padStart(2, '0')}.json`;
    assert.equal(load(fileName).part, expectedPart(index), fileName);
  }
});

test('案例映射与 OUTLINE 表一致：第 N 章的 demo 以 demo_NN_ 开头，第 0.2/0.3 节是 prelude 案例', () => {
  assert.equal(load('prelude_01.json').demo, null);
  assert.equal(load('prelude_02.json').demo, 'prelude_ts_types.mjs');
  assert.equal(load('prelude_03.json').demo, 'prelude_jsonl_events.mjs');
  assert.equal(load('prelude_04.json').demo, null);
  for (let index = 1; index <= 30; index += 1) {
    const fileName = `ch${String(index).padStart(2, '0')}.json`;
    const demo = load(fileName).demo;
    const prefix = `demo_${String(index).padStart(2, '0')}_`;
    assert.ok(demo && demo.startsWith(prefix), `${fileName} 的 demo 应以 ${prefix} 开头，实际 ${demo}`);
    assert.ok(existsSync(join(root, 'demos', demo)), `${fileName} 的 demo 文件不存在: ${demo}`);
  }
  assert.equal(load('ch31.json').demo, null);
  const mappedDemos = ALL.map((name) => load(name).demo).filter(Boolean);
  assert.equal(new Set(mappedDemos).size, 32); // 30 个正文案例 + 2 个前置案例，无重复、无遗漏
});

test('scripts/check_chapters.mjs 全量校验通过（字段、篇幅、refs 符号、realRefs 行号、快照）', () => {
  const output = execFileSync(process.execPath, [join(root, 'scripts', 'check_chapters.mjs')], {
    cwd: root,
    encoding: 'utf8',
  });
  assert.match(output, /全部通过：35\/35/);
  const total = output.split('\n').filter((line) => line.startsWith('[ok]')).length;
  assert.equal(total, 35);
});

test('README 与 OUTLINE 存在，且 README 写出的基线 commit、命令、数量与仓库实际一致', () => {
  const readme = readFileSync(join(root, 'README.md'), 'utf8');
  const outline = readFileSync(join(root, 'OUTLINE.md'), 'utf8');
  const baseline = '6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2';
  assert.ok(readme.includes(baseline));
  assert.ok(outline.includes(baseline));
  for (const command of ['node demos/run_all.mjs --check', 'node --test tests/*.test.mjs', 'python word/build_word.py', 'node scripts/check_chapters.mjs']) {
    assert.ok(readme.includes(command), `README 缺少命令: ${command}`);
  }
  const demoFiles = readdirSync(join(root, 'demos')).filter((name) => name.endsWith('.mjs') && name !== 'run_all.mjs');
  assert.equal(demoFiles.length, 32);
  assert.match(readme, /32 个案例/);
  const testFiles = readdirSync(join(root, 'tests')).filter((name) => name.endsWith('.test.mjs'));
  assert.equal(testFiles.length, 12);
  for (const fileName of testFiles) assert.ok(readme.includes(fileName), `README 测试表缺少 ${fileName}`);
  const snapshotFiles = readdirSync(join(root, 'outputs', 'expected')).filter((name) => name.endsWith('.json'));
  assert.equal(snapshotFiles.length, 32);
});

test('Word 构建脚本存在，声明 python-docx 依赖，按「chapters 目录 → 渲染 35 节」的方式工作', () => {
  const script = readFileSync(join(root, 'word', 'build_word.py'), 'utf8');
  assert.match(script, /from docx import Document/);
  assert.match(script, /chapters/);
  assert.match(script, /len\(chapters\) != 35/);
  assert.match(script, /Codex_CLI_工程化教程_基于真实codex与mini_codex源码\.docx/);
  assert.match(readFileSync(join(root, 'requirements_docx.txt'), 'utf8'), /python-docx/);
  assert.ok(readFileSync(join(root, 'word', 'build_word.py'), 'utf8').includes('附录 A'));
});

test('mini_codex 模块计数在磁盘、快照 30、README、33 节讲义之间一致（均为 33 个非 index 模块）', () => {
  const modules = readdirSync(join(root, 'mini_codex')).filter((name) => name.endsWith('.ts') && name !== 'index.ts');
  assert.equal(modules.length, 33);
  const compare = JSON.parse(readFileSync(join(root, 'outputs', 'expected', '30_compare_harness.json'), 'utf8'));
  assert.equal(compare.codexFacts.moduleCount, modules.length);
  const readme = readFileSync(join(root, 'README.md'), 'utf8');
  assert.ok(readme.includes('33 个 TypeScript 模块'));
  for (const fileName of ALL) {
    const raw = readFileSync(join(chaptersDir, fileName), 'utf8');
    assert.ok(!/27\s*个\s*(?:mini\s*)?(?:TypeScript\s*)?模块|moduleCount\s*=\s*27|共\s*27\s*个(?:文件|模块)/.test(raw), `${fileName} 仍残留 27 个模块的旧计数`);
  }
});

test('源码包 Codex_CLI教程_源码.zip 存在、可解压且包含内核/案例/测试/讲义数据（用 node:zlib 不支持 zip，改为调用 python 校验或读取中央目录）', () => {
  const zipPath = join(root, 'Codex_CLI教程_源码.zip');
  assert.ok(existsSync(zipPath), '缺少源码包：先运行 python scripts/pack_zip.py');
  const buffer = readFileSync(zipPath);
  const text = buffer.toString('latin1');
  for (const entry of [
    'codex_cli_tutorial/mini_codex/index.ts',
    'codex_cli_tutorial/mini_codex/loop.ts',
    'codex_cli_tutorial/demos/run_all.mjs',
    'codex_cli_tutorial/demos/demo_30_compare_harness.mjs',
    'codex_cli_tutorial/tests/doc-consistency.test.mjs',
    'codex_cli_tutorial/scripts/check_chapters.mjs',
    'codex_cli_tutorial/word/build_word.py',
    'codex_cli_tutorial/word/chapters/ch31.json',
    'codex_cli_tutorial/outputs/expected/30_compare_harness.json',
    'codex_cli_tutorial/README.md',
  ]) {
    assert.ok(text.includes(entry), `zip 缺少条目: ${entry}`);
  }
  assert.ok(!text.includes('codex_cli_tutorial/_refs/'), 'zip 不应包含真实源码基线 _refs/');
  assert.ok(!text.includes('codex_cli_tutorial/scripts/_diag'), 'zip 不应包含诊断脚本');
  // 用 python 的 zipfile 做一次 CRC 全量校验（Windows 与 CI 均可用；缺失 python 时跳过）
  let verify = null;
  try {
    verify = execFileSync('python', ['-c', 'import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); bad=z.testzip(); print("OK" if bad is None else bad); print(len(z.namelist()))', zipPath], { encoding: 'utf8' });
  } catch {
    verify = null;
  }
  if (verify !== null) {
    assert.match(verify, /^OK/m);
    const count = Number(verify.trim().split('\n').at(-1));
    assert.ok(count > 100, `zip 条目数过少: ${count}`);
  }
});

test('每节 explain 与 quiz 答案非空，且至少引用了一次本仓库的产物（demo 快照名或模块文件名）', () => {
  for (const fileName of ALL) {
    const chapter = load(fileName);
    const text = [...chapter.explain, ...chapter.quiz.map((pair) => pair[1]), chapter.verify].join('\n');
    const mentionsDemo = /demo_|prelude_|outputs\/expected|mini_codex|out\.ts|run_all|snapshot|scripts\//.test(text);
    assert.ok(mentionsDemo, `${fileName} 的正文没有引用任何本仓库产物或命令`);
  }
});