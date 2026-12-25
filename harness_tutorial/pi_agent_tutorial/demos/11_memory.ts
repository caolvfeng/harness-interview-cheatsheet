/**
 * demo 11：项目记忆 —— 从工作目录向上扫描 AGENTS.md，同目录 override 优先，拼进系统提示。
 * 运行：npm run demo:11
 */

import * as path from 'node:path';
import { Agent, MockLLM, buildSystemPromptWithMemory, loadProjectMemory } from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const cwd = path.resolve(import.meta.dirname, '..', 'examples', 'memory-workspace', 'apps', 'service');
  const files = await loadProjectMemory(cwd);
  log(`从 ${path.relative(path.resolve(import.meta.dirname, '..'), cwd).split(path.sep).join('/')} 向上发现 ${files.length} 个约定文件（根目录在前）:`);
  for (const file of files) log(`  - ${file.displayPath}: ${file.content.split('\n')[0]}`);

  const systemPrompt = buildSystemPromptWithMemory('你是一个严谨的工程助手。', files);
  log('系统提示包含 service 覆盖约定: ' + systemPrompt.includes('Markdown 表格'));
  log('系统提示未加载被覆盖的 AGENTS.md: ' + !systemPrompt.includes('被忽略的同目录文件'));

  const llm = new MockLLM([{ text: '已按项目约定输出 Markdown 表格。' }]);
  const agent = new Agent({ streamFn: llm.streamFn, systemPrompt });
  await agent.prompt('整理 service 的输出');
  const sent = llm.requests[0].messages[0];
  log(`模型请求的 system 消息包含根目录约定（人民币元）: ${sent.role === 'system' && sent.content.includes('人民币元')}`);
  log(`最终回答: ${agent.getLastAssistantText()}`);
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}