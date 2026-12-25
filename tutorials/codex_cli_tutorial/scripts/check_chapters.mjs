// 讲义章节自检脚本：node scripts/check_chapters.mjs [word/chapters/*.json ...]
// 不传参数时检查全部 35 节。校验字段齐全、篇幅达标、refs 符号存在、realRefs 可定位、demo 与快照存在。
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');
const chaptersDir = join(root, 'word', 'chapters');
const refRoot = join(root, '..', '_refs', 'codex');

const PART_ORDER = [
  '第零篇 前置课',
  '第一篇 架构底座与运行脊柱',
  '第二篇 上下文、知识与压缩',
  '第三篇 工具系统与执行环境',
  '第四篇 治理、扩展与多代理',
  '第五篇 协议、前端与交付形态',
  '第六篇 综合复盘与求职',
];
const EXPECTED_FILES = [
  'prelude_01.json', 'prelude_02.json', 'prelude_03.json', 'prelude_04.json',
  ...Array.from({ length: 31 }, (_, index) => `ch${String(index + 1).padStart(2, '0')}.json`),
];
const HEAVY_CHAPTERS = new Set(['ch29.json', 'ch30.json', 'ch31.json']);

function hanCount(text) {
  return (String(text).match(/[\u4e00-\u9fa5]/g) ?? []).length;
}

function symbolsIn(fileName) {
  const text = readFileSync(join(root, 'mini_codex', fileName), 'utf8');
  const names = new Set();
  for (const match of text.matchAll(/^export\s+(?:async\s+)?(?:class|function|const|interface|type)\s+([A-Za-z0-9_]+)/gm)) {
    names.add(match[1]);
  }
  for (const match of text.matchAll(/^(?:class|function|const|interface|type)\s+([A-Za-z0-9_]+)/gm)) {
    names.add(match[1]);
  }
  return names;
}

function checkOne(fileName) {
  const errors = [];
  const path = join(chaptersDir, fileName);
  if (!existsSync(path)) return [`缺少文件 ${fileName}`];
  let data;
  try {
    data = JSON.parse(readFileSync(path, 'utf8'));
  } catch (error) {
    return [`JSON 解析失败: ${error.message}`];
  }

  for (const key of ['part', 'title', 'demo', 'refs', 'points', 'terms', 'real', 'realRefs', 'explain', 'verify', 'quiz']) {
    if (!(key in data)) errors.push(`缺少字段 ${key}`);
  }
  if (!PART_ORDER.includes(data.part)) errors.push(`part 不在预设篇名中: ${data.part}`);
  if (!/^\d+(\.\d+)?\s/.test(data.title)) errors.push(`title 应以章节编号开头: ${data.title}`);
  if (!Array.isArray(data.points) || data.points.length < 4 || data.points.length > 5) errors.push(`points 应为 4-5 条，实际 ${data.points?.length}`);
  if (!Array.isArray(data.terms) || data.terms.length < 3 || data.terms.length > 4) errors.push(`terms 应为 3-4 条，实际 ${data.terms?.length}`);
  for (const [index, term] of (data.terms ?? []).entries()) {
    if (!Array.isArray(term) || term.length !== 2 || !term[0] || !term[1]) errors.push(`terms[${index}] 应为 [术语, 含义]`);
  }
  if (!Array.isArray(data.explain) || data.explain.length < 2 || data.explain.length > 4) errors.push(`explain 应为 2-4 段，实际 ${data.explain?.length}`);
  for (const [index, paragraph] of (data.explain ?? []).entries()) {
    const count = hanCount(paragraph);
    if (count < 110) errors.push(`explain[${index}] 仅 ${count} 汉字（应 ≥150 左右）`);
  }
  if (!Array.isArray(data.quiz) || data.quiz.length < 2 || data.quiz.length > 3) errors.push(`quiz 应为 2-3 题，实际 ${data.quiz?.length}`);
  for (const [index, pair] of (data.quiz ?? []).entries()) {
    if (!Array.isArray(pair) || pair.length !== 2 || !pair[0] || !pair[1]) errors.push(`quiz[${index}] 应为 [问题, 答案]`);
  }

  // refs：mini_codex 文件与导出符号必须真实存在
  if (!Array.isArray(data.refs) || data.refs.length < 1) errors.push('refs 至少 1 条');
  for (const [index, entry] of (data.refs ?? []).entries()) {
    if (!Array.isArray(entry) || entry.length !== 2) {
      errors.push(`refs[${index}] 应为 [文件名, [符号...]]`);
      continue;
    }
    const [fileName, symbols] = entry;
    const full = join(root, 'mini_codex', fileName);
    if (!existsSync(full)) {
      if (!['package.json', 'tsconfig.json'].includes(fileName)) errors.push(`refs[${index}] 文件不存在: mini_codex/${fileName}`);
      continue;
    }
    if (!Array.isArray(symbols)) {
      errors.push(`refs[${index}] 符号列表必须是数组`);
      continue;
    }
    if (symbols.length > 0) {
      const available = symbolsIn(fileName);
      for (const symbol of symbols) {
        if (!available.has(symbol)) errors.push(`refs[${index}] 符号不存在: ${fileName} -> ${symbol}`);
      }
    }
  }

  // realRefs：文件与行号范围必须真实可定位，单段 ≤ 45 行；
  // 且片段不能只落在 import/属性行（这类行号通常错位到了文件头，而非定义处）。
  const isImportLine = (line) => /^\s*(?:pub\s+use\s|use\s|mod\s+\w+\s*;|extern\s+crate\s)/.test(line);
  const isNoiseLine = (line) => !line.trim() || isImportLine(line) || /^\s*(#!\[|#\[|\{|\}|\)|\(|;)\s*$/.test(line) || /^\s*\/\//.test(line);
  if (!Array.isArray(data.realRefs) || data.realRefs.length < 1 || data.realRefs.length > 3) {
    errors.push(`realRefs 应为 1-3 条，实际 ${data.realRefs?.length}`);
  }
  for (const [index, entry] of (data.realRefs ?? []).entries()) {
    if (!Array.isArray(entry) || entry.length < 3) {
      errors.push(`realRefs[${index}] 应为 [路径, 起始行, 结束行, 说明]`);
      continue;
    }
    const [pathText, start, end] = entry;
    const full = join(refRoot, pathText);
    if (!existsSync(full)) {
      errors.push(`realRefs[${index}] 真实源码不存在: ${pathText}`);
      continue;
    }
    const allLines = readFileSync(full, 'utf8').split('\n');
    const total = allLines.length;
    if (!Number.isInteger(start) || !Number.isInteger(end) || start < 1 || end < start || end > total) {
      errors.push(`realRefs[${index}] 行号越界: ${pathText}:${start}-${end}（文件共 ${total} 行）`);
    } else if (end - start + 1 > 45) {
      errors.push(`realRefs[${index}] 片段 ${end - start + 1} 行，超过 45 行上限`);
    } else {
      const excerpt = allLines.slice(start - 1, end);
      const codeLines = excerpt.filter((line) => !isNoiseLine(line));
      // Rust 模块/条目文档注释（//! 或 ///）本身可作为精读片段；纯 import 片段则视为行号错位。
      const isRustDoc = excerpt.some((line) => /^\s*(\/\/!|\/\/\/)/.test(line));
      const isImportOnly = excerpt.some((line) => isImportLine(line)) && codeLines.length === 0 && !isRustDoc;
      if (isImportOnly) {
        errors.push(`realRefs[${index}] 片段只含 import/属性行，疑似错位到文件头: ${pathText}:${start}-${end}`);
      } else if (codeLines.length === 0 && !isRustDoc) {
        errors.push(`realRefs[${index}] 片段没有可核对的定义/代码行: ${pathText}:${start}-${end}`);
      }
    }
  }

  // real 文本里的 codex-rs/...:行号 锚点必须都可定位
  const anchors = [...String(data.real ?? '').matchAll(/(codex-rs\/[A-Za-z0-9_./-]+):(\d+)/g)];
  if (anchors.length === 0) errors.push('real 字段缺少 codex-rs/...:行号 锚点');
  for (const [, pathText, lineText] of anchors) {
    const full = join(refRoot, pathText);
    if (!existsSync(full)) {
      errors.push(`real 锚点文件不存在: ${pathText}`);
      continue;
    }
    const lines = readFileSync(full, 'utf8').split('\n');
    const total = lines.length;
    const lineNumber = Number(lineText);
    if (lineNumber < 1 || lineNumber > total) {
      errors.push(`real 锚点行号越界: ${pathText}:${lineText}（共 ${total} 行）`);
    } else if (isImportLine(lines[lineNumber - 1] ?? '')) {
      errors.push(`real 锚点落在 import 行，疑似错位: ${pathText}:${lineText} -> ${(lines[lineNumber - 1] ?? '').trim().slice(0, 50)}`);
    }
  }

  // demo 与快照
  if (data.demo !== null) {
    const demoPath = join(root, 'demos', data.demo);
    if (!existsSync(demoPath)) errors.push(`demo 不存在: demos/${data.demo}`);
    else {
      const source = readFileSync(demoPath, 'utf8');
      const nameMatch = source.match(/export\s+const\s+name\s*=\s*'([^']+)'/);
      if (!nameMatch) errors.push(`demo 缺少 export const name: ${data.demo}`);
      else if (!existsSync(join(root, 'outputs', 'expected', `${nameMatch[1]}.json`))) errors.push(`快照不存在: outputs/expected/${nameMatch[1]}.json`);
    }
  }

  // 篇幅：points + real + explain + verify + quiz 答案的汉字数
  const body = [
    ...(data.points ?? []),
    data.real ?? '',
    ...(data.explain ?? []),
    data.verify ?? '',
    ...(data.quiz ?? []).map((pair) => pair[1] ?? ''),
  ].join('');
  const bodyHan = hanCount(body);
  const required = HEAVY_CHAPTERS.has(fileName) ? 2200 : 1800;
  if (bodyHan < required) errors.push(`正文汉字 ${bodyHan} < ${required}`);

  return errors;
}

const args = process.argv.slice(2);
const targets = args.length > 0 ? args.map((arg) => arg.replace(/\\/g, '/').split('/').at(-1)) : EXPECTED_FILES;
const existing = readdirSync(chaptersDir).filter((name) => name.endsWith('.json'));
let failed = 0;

if (args.length === 0) {
  for (const name of existing) {
    if (!EXPECTED_FILES.includes(name)) {
      console.log(`[error] ${name}: 不在预期文件清单内`);
      failed += 1;
    }
  }
}

for (const fileName of targets) {
  const errors = checkOne(fileName);
  if (errors.length === 0) {
    console.log(`[ok] ${fileName}`);
  } else {
    failed += 1;
    console.log(`[fail] ${fileName}`);
    for (const error of errors) console.log(`   - ${error}`);
  }
}

if (failed > 0) {
  console.log(`\n未通过：${failed}/${targets.length}`);
  process.exit(1);
}
if (args.length === 0) {
  const stat = statSync(chaptersDir);
  console.log(`\n全部通过：${targets.length}/${targets.length}（目录 ${stat.size}）`);
} else {
  console.log(`\n通过：${targets.length}/${targets.length}`);
}