// 32 个案例的统一驱动器：发现 → 导入 → 运行 → 与 outputs/expected/<name>.json 逐字节比对。
// 用法：
//   node demos/run_all.mjs --list     列出全部案例（name 与文件名）
//   node demos/run_all.mjs            全部运行，只报运行是否通过
//   node demos/run_all.mjs --check    全部运行并与快照做逐字节比对（验收用，期望 32/32）
//   node demos/run_all.mjs --update   全部运行并重写快照
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..');
const expectedDir = join(root, 'outputs', 'expected');
const args = process.argv.slice(2);
const hasFlag = (flag) => args.includes(flag);

// 排序：前置课在前，demo 按两位编号升序
const files = readdirSync(here)
  .filter((file) => file.endsWith('.mjs') && file !== 'run_all.mjs')
  .sort((a, b) => {
    const rank = (file) => (file.startsWith('prelude_') ? '0_' + file : '1_' + file);
    return rank(a).localeCompare(rank(b));
  });

function snapshotPath(name) {
  return join(expectedDir, name + '.json');
}

function serialize(result) {
  return JSON.stringify(result, null, 2) + '\n';
}

async function loadCase(file) {
  const module = await import(pathToFileURL(join(here, file)).href);
  const name = module.name ?? file.slice(0, -4);
  if (typeof module.run !== 'function') {
    throw new Error(`${file} 必须 export async function run()`);
  }
  return { file, name, run: module.run };
}

async function main() {
  const loaded = [];
  for (const file of files) {
    try {
      loaded.push(await loadCase(file));
    } catch (error) {
      console.error(`[load-failed] ${file}: ${error.stack || error.message}`);
      process.exit(1);
    }
  }

  if (hasFlag('--list')) {
    for (const item of loaded) console.log(`${item.name}\t${item.file}`);
    console.log(`共 ${loaded.length} 个案例`);
    return;
  }

  const update = hasFlag('--update');
  const check = hasFlag('--check');
  if (!existsSync(expectedDir)) mkdirSync(expectedDir, { recursive: true });

  let matched = 0;
  const failures = [];

  for (const item of loaded) {
    const started = process.hrtime.bigint();
    let result;
    try {
      result = await item.run();
    } catch (error) {
      failures.push(`${item.file}: run() 抛出异常: ${error.stack || error.message}`);
      console.error(`[error] ${item.name}: ${error.message}`);
      continue;
    }
    const text = serialize(result);
    const target = snapshotPath(item.name);
    const ms = Number(process.hrtime.bigint() - started) / 1e6;

    if (update) {
      writeFileSync(target, text, 'utf8');
      console.log(`[write] ${item.name} -> outputs/expected/${item.name}.json (${ms.toFixed(0)}ms)`);
      continue;
    }

    if (check) {
      if (!existsSync(target)) {
        failures.push(`${item.name}: 缺少快照 outputs/expected/${item.name}.json`);
        console.error(`[missing] ${item.name}`);
        continue;
      }
      const expected = readFileSync(target, 'utf8');
      if (expected === text) {
        matched += 1;
        console.log(`[match] ${item.name} (${ms.toFixed(0)}ms)`);
      } else {
        const actualLines = text.split('\n');
        const expectedLines = expected.split('\n');
        let diffLine = 0;
        while (diffLine < Math.max(actualLines.length, expectedLines.length)) {
          if (actualLines[diffLine] !== expectedLines[diffLine]) break;
          diffLine += 1;
        }
        failures.push(`${item.name}: 快照不一致（第 ${diffLine + 1} 行起）`);
        console.error(`[diff] ${item.name} 第 ${diffLine + 1} 行`);
      }
    } else {
      console.log(`[ok] ${item.name} (${ms.toFixed(0)}ms)`);
    }
  }

  if (check) {
    console.log(`快照一致：${matched}/${loaded.length}`);
    if (failures.length > 0) {
      for (const failure of failures) console.error(' - ' + failure);
      process.exit(1);
    }
    if (matched !== loaded.length) process.exit(1);
  } else if (failures.length > 0) {
    for (const failure of failures) console.error(' - ' + failure);
    process.exit(1);
  } else if (!update) {
    console.log(`全部案例运行通过：${loaded.length}/${loaded.length}`);
  }
}

await main();