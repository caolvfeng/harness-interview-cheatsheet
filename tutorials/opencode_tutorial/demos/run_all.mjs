// 顺序运行全部 31 个案例（前置课 2 + demo_01..29），生成或校验 outputs/expected/*.json 快照。
// 用法：node demos/run_all.mjs            → 写入快照
//       node demos/run_all.mjs --check    → 逐字节比对快照
//       node demos/run_all.mjs --list     → 仅列出
import { mkdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { resetIdCounter } from '../mini_opencode/index.ts';

import * as preludeEffect from './prelude_effect_layer.mjs';
import * as preludeSse from './prelude_sse_cursor.mjs';
import * as d01 from './demo_01_provider_swap.mjs';
import * as d02 from './demo_02_two_clients.mjs';
import * as d03 from './demo_03_protocol_client.mjs';
import * as d04 from './demo_04_boundary_check.mjs';
import * as d05 from './demo_05_plugin_hooks.mjs';
import * as d06 from './demo_06_session_parts.mjs';
import * as d07 from './demo_07_inbox_steer_queue.mjs';
import * as d08 from './demo_08_loop_drain_step.mjs';
import * as d09 from './demo_09_instruction_sources.mjs';
import * as d10 from './demo_10_compaction_spill.mjs';
import * as d11 from './demo_11_tool_registry.mjs';
import * as d12 from './demo_12_tool_pipeline.mjs';
import * as d13 from './demo_13_codemode.mjs';
import * as d14 from './demo_14_mcp_stdio.mjs';
import * as d15 from './demo_15_models_llm.mjs';
import * as d16 from './demo_16_permission_rules.mjs';
import * as d17 from './demo_17_ask_flow.mjs';
import * as d18 from './demo_18_no_sandbox.mjs';
import * as d19 from './demo_19_shell_pty.mjs';
import * as d20 from './demo_20_edit_lsp.mjs';
import * as d21 from './demo_21_agent_md.mjs';
import * as d22 from './demo_22_subagent_task.mjs';
import * as d23 from './demo_23_skills.mjs';
import * as d24 from './demo_24_goal_schedule.mjs';
import * as d25 from './demo_25_custom_tool_plugin.mjs';
import * as d26 from './demo_26_embedded.mjs';
import * as d27 from './demo_27_multi_frontend.mjs';
import * as d28 from './demo_28_vcr_boundary.mjs';
import * as d29 from './demo_29_capstone_fix_bug.mjs';

export const demos = [
  preludeEffect, preludeSse,
  d01, d02, d03, d04, d05, d06, d07, d08, d09, d10,
  d11, d12, d13, d14, d15, d16, d17, d18, d19, d20,
  d21, d22, d23, d24, d25, d26, d27, d28, d29,
];

const currentDir = dirname(fileURLToPath(import.meta.url));
const outputDir = join(currentDir, '..', 'outputs', 'expected');
const checkMode = process.argv.includes('--check');
const listMode = process.argv.includes('--list');

if (listMode) {
  for (const demo of demos) console.log(`${demo.name}\t${demo.file ?? ''}`);
  process.exit(0);
}

mkdirSync(outputDir, { recursive: true });
const runAll = process.argv.includes('--all');
let failures = 0;
let ran = 0;

for (const target of runAll || checkMode ? demos : demos) {
  resetIdCounter();
  const output = await target.run();
  const text = `${JSON.stringify(output, null, 2)}\n`;
  const file = join(outputDir, `${target.name}.json`);
  ran += 1;
  if (checkMode) {
    if (!existsSync(file) || readFileSync(file, 'utf8') !== text) {
      failures += 1;
      console.error(`快照不一致：${target.name}`);
    } else {
      console.log(`通过：${target.name}`);
    }
  } else {
    writeFileSync(file, text, 'utf8');
    console.log(`写入：${target.name}.json`);
  }
}

console.log(`\n共 ${ran} 个案例${checkMode ? `，失败 ${failures}` : '，快照已写入 outputs/expected'}`);
if (checkMode && failures > 0) process.exitCode = 1;