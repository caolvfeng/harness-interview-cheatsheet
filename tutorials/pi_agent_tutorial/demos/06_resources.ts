/**
 * demo 06：ResourceLoader —— 双位置发现扩展 / 技能 / 提示词模板 / 系统提示。
 *
 * 运行：npm run demo:06
 * 观察点：
 *   1. 全局目录（examples/global-agent）在前、项目目录（examples/.pi）在后，同名项后者覆盖前者；
 *   2. SYSTEM.md 项目覆盖全局；APPEND_SYSTEM.md 追加；
 *   3. 技能是“方法”（SKILL.md），提示词模板渲染成最终输入；把技能索引拼进系统提示就是最小可用的“按需加载”。
 */

import * as path from 'node:path';
import { pathToFileURL } from 'node:url';
import { Agent, MockLLM, ResourceLoader, renderPromptTemplate } from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const examplesDir = path.resolve(import.meta.dirname, '..', 'examples');
  const loader = new ResourceLoader({ cwd: examplesDir, agentDir: path.join(examplesDir, 'global-agent') });
  const bundle = await loader.reload();
  const rel = (p: string): string => path.relative(examplesDir, p).split(path.sep).join('/');

  log(`系统提示 SYSTEM.md: "${bundle.systemPrompt.split('\n')[0]}"（项目覆盖全局）`);
  log(`追加提示 APPEND_SYSTEM.md: "${bundle.appendSystemPrompt}"`);
  log('');
  log(`扩展（${bundle.extensions.length}）:`);
  for (const ext of bundle.extensions) log(`  - ${rel(ext)}`);
  log(`技能（${bundle.skills.length}）:`);
  for (const skill of bundle.skills) log(`  - ${skill.name}: ${skill.description}  ← ${rel(skill.path)}（正文 ${skill.content.split('\n').length} 行）`);
  log(`提示词模板（${bundle.prompts.length}）:`);
  for (const prompt of bundle.prompts) log(`  - ${prompt.name}: ${prompt.description}  ← ${rel(prompt.path)}`);
  log(`诊断信息: ${bundle.diagnostics.length} 条`);

  log('');
  log('== 渲染提示词模板 release-note（命名变量 + {{$ARGUMENTS}}） ==');
  const releaseNote = bundle.prompts.find((p) => p.name === 'release-note');
  if (releaseNote) {
    const rendered = renderPromptTemplate(releaseNote.content, '- 修复登录超时\n- 支持批量导出', {
      audience: '内部研发',
      style: '简洁',
    });
    for (const line of rendered.split('\n')) log(`  | ${line}`);
  }

  log('');
  log('== 把技能索引拼进系统提示，交给 Agent ==');
  const skillIndex = bundle.skills.map((s) => `- ${s.name}: ${s.description}`).join('\n');
  const systemPrompt = [bundle.systemPrompt, bundle.appendSystemPrompt, `## 可用技能\n${skillIndex}`].join('\n\n');
  const llm = new MockLLM([{ text: '已按 code-review 清单完成审查：stats.ts 的 average 与 max 未处理空数组。' }]);
  const agent = new Agent({ streamFn: llm.streamFn, systemPrompt });
  const result = await agent.prompt('请按 code-review 审查 examples/workspace/src/stats.ts');

  const sentSystem = llm.requests[0].messages[0];
  log(`模型请求里的 system 消息含技能索引: ${sentSystem.role === 'system' && sentSystem.content.includes('code-review')}`);
  log(`prompt 结果: status=${result.status}`);
  log(`最终回答: ${agent.getLastAssistantText()}`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}