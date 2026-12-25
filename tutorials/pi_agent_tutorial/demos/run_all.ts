/**
 * 依次运行全部 demo，把每个 demo 的输出写入 outputs/expected/demo_XX_*.txt。
 *
 * 运行：npm run run:all
 * 这些快照文件同时被 tests/demos.test.ts 用来校验“demo 仍按预期运行、输出保持确定性”：
 * 如果改了源码导致输出变化，要么是有意改进（重新生成快照并提交），要么是回归（修代码）。
 */

import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { pathToFileURL } from 'node:url';

type DemoModule = { run: (log: (line: string) => void) => Promise<void> };
type DemoEntry = { file: string; load: () => Promise<DemoModule> };

export const DEMOS: DemoEntry[] = [
  { file: 'demo_01_loop.txt', load: () => import('./01_loop.ts') },
  { file: 'demo_02_tool_hooks.txt', load: () => import('./02_tool_hooks.ts') },
  { file: 'demo_03_truncation.txt', load: () => import('./03_truncation.ts') },
  { file: 'demo_04_queues.txt', load: () => import('./04_queues.ts') },
  { file: 'demo_05_extensions.txt', load: () => import('./05_extensions.ts') },
  { file: 'demo_06_resources.txt', load: () => import('./06_resources.ts') },
  { file: 'demo_07_rpc_stdio.txt', load: () => import('./07_rpc_stdio.ts') },
  { file: 'demo_08_rpc_socket.txt', load: () => import('./08_rpc_socket.ts') },
  { file: 'demo_09_gateway.txt', load: () => import('./09_gateway.ts') },
  { file: 'demo_10_compaction.txt', load: () => import('./10_compaction.ts') },
  { file: 'demo_11_memory.txt', load: () => import('./11_memory.ts') },
  { file: 'demo_12_tool_filter.txt', load: () => import('./12_tool_filter.ts') },
  { file: 'demo_13_planning.txt', load: () => import('./13_planning.ts') },
  { file: 'demo_14_mcp.txt', load: () => import('./14_mcp.ts') },
];

export async function runAll(quiet = false): Promise<void> {
  const outputDir = path.resolve(import.meta.dirname, '..', 'outputs', 'expected');
  await fs.mkdir(outputDir, { recursive: true });
  let totalLines = 0;
  for (const demo of DEMOS) {
    const mod = await demo.load();
    const lines: string[] = [];
    await mod.run((line) => lines.push(line));
    await fs.writeFile(path.join(outputDir, demo.file), `${lines.join('\n')}\n`, 'utf8');
    if (!quiet) console.log(`${demo.file} ← ${lines.length} 行`);
    totalLines += lines.length;
  }
  if (!quiet) console.log(`已写入 ${DEMOS.length} 个预期输出文件到 outputs/expected（共 ${totalLines} 行）`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await runAll();
}