/**
 * demo 13：任务规划扩展 —— write_todos 工具 + tool_call 计划闸门。
 * 运行：npm run demo:13
 */

import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import {
  Agent,
  ExtensionRunner,
  MockLLM,
  createDefaultTools,
  getMessageText,
  loadExtensionFromFile,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const extensionFile = path.resolve(import.meta.dirname, '..', 'examples', 'planning', 'planning.ts');
  const workspace = await fs.mkdtemp(path.join(os.tmpdir(), 'pi-plan-'));
  try {
    const runner = new ExtensionRunner({ cwd: workspace });
    const loaded = await loadExtensionFromFile(extensionFile, runner);
    log(`加载规划扩展: ${loaded.ok ? '成功' : `失败（${loaded.error}）`}`);
    log(`扩展注册的工具: ${runner.tools.map((t) => t.name).join(', ')}`);
    log(`扩展注册的命令: ${runner.listCommands().map((c) => `/${c.name}`).join(', ')}`);

    const llm = new MockLLM([
      { toolCalls: [{ name: 'write', arguments: { path: 'notes.txt', content: 'hello' } }] },
      { toolCalls: [{ name: 'write_todos', arguments: { todos: [{ content: '写入 notes.txt', status: 'in_progress' }] } }] },
      { toolCalls: [{ name: 'write', arguments: { path: 'notes.txt', content: 'hello' } }] },
      { text: '已按计划写入 notes.txt。' },
    ]);
    const agent = new Agent({
      streamFn: llm.streamFn,
      tools: createDefaultTools(workspace),
      extensions: runner,
    });
    const result = await agent.prompt('把 hello 写到 notes.txt');
    log('');
    log(`prompt 状态=${result.status}；模型调用次数=${llm.callCount}`);
    for (const message of agent.getMessages()) {
      if (message.role !== 'toolResult') continue;
      log(`  - ${message.toolName}: isError=${message.isError} "${getMessageText(message).split('\n')[0]}"`);
    }
    log(`最终回答: ${agent.getLastAssistantText()}`);
    const todos = await agent.prompt('/todos');
    log(`/todos → ${todos.commandOutput}`);
    log(`文件已写入: ${(await fs.readFile(path.join(workspace, 'notes.txt'), 'utf8')) === 'hello'}`);
    log(`appendEntry 记录条数: ${runner.entries.length}`);
  } finally {
    await fs.rm(workspace, { recursive: true, force: true });
  }
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}