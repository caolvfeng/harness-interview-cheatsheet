import { mkdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { resetIdCounter } from '../mini_dsh/utils.ts';

import * as demo01 from './demo_01_lifecycle.mjs';
import * as demo02 from './demo_02_profile.mjs';
import * as demo03 from './demo_03_inject_provide.mjs';
import * as demo04 from './demo_04_shell_replace.mjs';
import * as demo05 from './demo_05_registry.mjs';
import * as demo06 from './demo_06_events_hooks.mjs';
import * as demo07 from './demo_07_effect_cleanup.mjs';
import * as demo08 from './demo_08_session_events.mjs';
import * as demo09 from './demo_09_prompt.mjs';
import * as demo10 from './demo_10_tool_registry.mjs';
import * as demo11 from './demo_11_loop.mjs';
import * as demo12 from './demo_12_llm_providers.mjs';
import * as demo13 from './demo_13_fs_shell_pty.mjs';
import * as demo14 from './demo_14_sandbox.mjs';
import * as demo15 from './demo_15_compact_approval.mjs';
import * as demo16 from './demo_16_skill_mcp_sdk.mjs';
import * as capstone from './capstone_long_task.mjs';

const demos = [
  demo01, demo02, demo03, demo04, demo05, demo06, demo07, demo08,
  demo09, demo10, demo11, demo12, demo13, demo14, demo15, demo16,
  capstone,
];

const currentDir = dirname(fileURLToPath(import.meta.url));
const outputDir = join(currentDir, '..', 'outputs', 'expected');
const checkMode = process.argv.includes('--check');

mkdirSync(outputDir, { recursive: true });
let failures = 0;

for (const demo of demos) {
  resetIdCounter();
  const output = await demo.run();
  const text = `${JSON.stringify(output, null, 2)}\n`;
  const file = join(outputDir, `${demo.name}.json`);
  if (checkMode) {
    if (!existsSync(file) || readFileSync(file, 'utf8') !== text) {
      failures += 1;
      console.error(`快照不一致：${demo.name}`);
    } else {
      console.log(`通过：${demo.name}`);
    }
  } else {
    writeFileSync(file, text, 'utf8');
    console.log(`写入：${file}`);
  }
}

if (checkMode && failures > 0) {
  process.exitCode = 1;
}
