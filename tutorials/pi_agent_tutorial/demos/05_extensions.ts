/**
 * demo 05：扩展系统 —— 从文件加载一个真实扩展（examples/.pi/extensions/permission-gate.ts）。
 *
 * 运行：npm run demo:05
 * 观察点：
 *   1. 扩展 = 默认导出 `(pi: ExtensionAPI) => void` 的模块，加载失败只进 diagnostics；
 *   2. tool_call 事件在工具执行前拦截（rm -rf 被挡住），tool_execution_end 事后审计；
 *   3. 扩展注册的 gate_rules 工具进入 Agent，模型可以像调用内置工具一样调用它；
 *   4. /gate、/audit 斜杠命令不经过模型，直接从扩展拿输出。
 */

import * as path from 'node:path';
import { pathToFileURL } from 'node:url';
import {
  Agent,
  ExtensionRunner,
  MockLLM,
  createDefaultTools,
  loadExtensionFromFile,
  getMessageText,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const examplesDir = path.resolve(import.meta.dirname, '..', 'examples');
  const workspaceDir = path.join(examplesDir, 'workspace');
  const extensionFile = path.join(examplesDir, '.pi', 'extensions', 'permission-gate.ts');

  const runner = new ExtensionRunner({ cwd: workspaceDir });
  const loaded = await loadExtensionFromFile(extensionFile, runner);
  log(`加载扩展 permission-gate.ts: ${loaded.ok ? '成功' : `失败（${loaded.error}）`}`);
  log(`扩展注册的命令: ${runner.listCommands().map((c) => `/${c.name}（${c.description}）`).join('；')}`);
  log(`扩展注册的工具: ${runner.tools.map((t) => t.name).join(', ')}`);

  const llm = new MockLLM([
    { toolCalls: [{ name: 'bash', arguments: { command: 'rm -rf build' } }] },
    {
      toolCalls: [
        { name: 'bash', arguments: { command: 'echo gate-ok' } },
        { name: 'gate_rules', arguments: {} },
      ],
    },
    { text: '清理命令被权限闸门拦截；已确认环境可用，规则清单也已获取。' },
  ]);

  const agent = new Agent({
    streamFn: llm.streamFn,
    tools: createDefaultTools(workspaceDir),
    extensions: runner,
  });
  log(`Agent 可用工具: ${agent.state.tools.map((t) => t.name).join(', ')}`);

  const result = await agent.prompt('先清理 build 目录，再确认环境可用');

  log('');
  log(`prompt 结果: status=${result.status}；模型调用次数: ${llm.callCount}`);
  log('工具结果:');
  for (const message of agent.getMessages()) {
    if (message.role !== 'toolResult') continue;
    log(`  - ${message.toolName}: isError=${message.isError} "${getMessageText(message)}"`);
  }
  log(`最终回答: ${agent.getLastAssistantText()}`);

  log('');
  log('== 斜杠命令（不经过模型） ==');
  const audit = await agent.prompt('/audit');
  log(`/audit → status=${audit.status}`);
  for (const line of (audit.commandOutput ?? '').split('\n')) log(`  ${line}`);
  const gate = await agent.prompt('/gate');
  log(`/gate → ${gate.commandOutput}`);
  log(`prompt 之后模型调用次数仍为: ${llm.callCount}`);
  log(`appendEntry 写入的自定义条目: ${runner.entries.length} 条，类型=[${runner.entries.map((e) => e.customType).join(', ')}]`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}