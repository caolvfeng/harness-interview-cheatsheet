/** 测试共用的小工具。 */

import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import type { Agent } from '../src/mini_pi/agent.ts';
import type { AgentEvent } from '../src/mini_pi/events.ts';
import type { AgentTool } from '../src/mini_pi/tools.ts';
import { createTextResult } from '../src/mini_pi/tools.ts';

/** 项目根目录（tests/ 的上一级）。 */
export const projectRoot = path.resolve(import.meta.dirname, '..');

export async function makeTempDir(prefix = 'pi-test-'): Promise<string> {
  return await fs.mkdtemp(path.join(os.tmpdir(), prefix));
}

/** 订阅 Agent，把收到的事件收集进数组。 */
export function collectEvents(agent: Agent): AgentEvent[] {
  const events: AgentEvent[] = [];
  agent.subscribe((event) => {
    events.push(event);
  });
  return events;
}

export function eventTypes(events: AgentEvent[]): string[] {
  return events.map((e) => e.type);
}

export function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** 一个记录调用次数、返回拼接文本的 echo 工具，用于观察工具生命周期。 */
export function makeEchoTool(name = 'echo'): { tool: AgentTool; calls: Array<Record<string, unknown>> } {
  const calls: Array<Record<string, unknown>> = [];
  const tool: AgentTool<{ text: string }> = {
    name,
    description: '回显输入文本',
    parameters: {
      type: 'object',
      properties: { text: { type: 'string' } },
      required: ['text'],
    },
    async execute(_toolCallId, args) {
      calls.push(args);
      return createTextResult(`echo:${args.text}`, { length: args.text.length });
    },
  };
  return { tool, calls };
}