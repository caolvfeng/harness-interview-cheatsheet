import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { test } from 'node:test';
import { DEMOS } from '../demos/run_all.ts';
import { projectRoot } from './helpers.ts';

/**
 * 快照校验：每个 demo 的真实输出必须与 outputs/expected/demo_XX_*.txt 逐字一致。
 * 输出里不包含时间戳、耗时、临时路径、随机端口，所以快照是稳定的；
 * 如果这里失败，要么是回归（修代码），要么是有意改动（运行 npm run run:all 重新生成快照）。
 */
const expectedDir = path.join(projectRoot, 'outputs', 'expected');

for (const demo of DEMOS) {
  test(`demo 输出快照：${demo.file}`, async () => {
    const expected = (await fs.readFile(path.join(expectedDir, demo.file), 'utf8')).replaceAll('\r\n', '\n');
    const mod = await demo.load();
    const lines: string[] = [];
    await mod.run((line) => lines.push(line));
    const actual = `${lines.join('\n')}\n`;
    assert.equal(actual, expected, `demo 输出与 ${demo.file} 不一致；如为有意改动请运行 npm run run:all 更新快照`);
  });
}