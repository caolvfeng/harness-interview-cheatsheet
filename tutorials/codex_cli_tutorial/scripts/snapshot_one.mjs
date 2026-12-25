// 为单个案例生成/刷新快照：node scripts/snapshot_one.mjs demos/demo_07_instructions.mjs
// 输出写到 outputs/expected/<demo.name>.json，格式与 run_all.mjs 完全一致（2 空格缩进 + 末尾换行）。
import { mkdirSync, writeFileSync, readFileSync, existsSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');
const target = process.argv[2];
if (!target) {
  console.error('用法：node scripts/snapshot_one.mjs demos/demo_XX.mjs');
  process.exit(1);
}

const modulePath = resolve(process.cwd(), target);
const demo = await import(pathToFileURL(modulePath).href);
if (typeof demo.run !== 'function' || typeof demo.name !== 'string') {
  console.error(`案例 ${target} 必须导出 name 字符串与 async run() 函数`);
  process.exit(1);
}

const output = await demo.run();
const text = `${JSON.stringify(output, null, 2)}\n`;
const outDir = join(root, 'outputs', 'expected');
mkdirSync(outDir, { recursive: true });
const outFile = join(outDir, `${demo.name}.json`);
const changed = !existsSync(outFile) || readFileSync(outFile, 'utf8') !== text;
writeFileSync(outFile, text, 'utf8');
console.log(`${changed ? '写入' : '未变化'}：${outFile.replace(root + '\\', '').replace(root + '/', '')}`);
console.log('---- 快照内容 ----');
console.log(text);