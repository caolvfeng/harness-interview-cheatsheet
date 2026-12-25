/**
 * demo 12：工具可见性筛选 —— include / exclude 通配规则，只把需要的工具交给模型。
 * 运行：npm run demo:12
 */

import * as path from 'node:path';
import {
  Agent,
  MockLLM,
  createDefaultTools,
  hiddenToolNames,
  selectTools,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const workspace = path.resolve(import.meta.dirname, '..', 'examples', 'workspace');
  const all = createDefaultTools(workspace);
  log(`全部工具: ${all.map((t) => t.name).join(', ')}`);

  const readOnly = selectTools(all, { include: ['read', 'write', 'edit'], exclude: ['edit'] });
  log(`include=[read, write, edit] exclude=[edit] → ${readOnly.map((t) => t.name).join(', ')}`);
  log(`被隐藏: ${hiddenToolNames(all, { include: ['read', 'write', 'edit'], exclude: ['edit'] }).join(', ')}`);

  const noBash = selectTools(all, { exclude: ['bash'] });
  log(`exclude=[bash] → ${noBash.map((t) => t.name).join(', ')}`);

  const llm = new MockLLM([{ text: '只使用只读与写入能力。' }]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: readOnly });
  await agent.prompt('看看当前文件');
  const declared = llm.requests[0].tools.map((t) => t.name);
  log(`模型请求里的工具声明: ${declared.join(', ')}`);
  log(`最终回答: ${agent.getLastAssistantText()}`);
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}