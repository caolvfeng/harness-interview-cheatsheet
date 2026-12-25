// 第 11 章：工具注册表、每步快照、per-model 过滤（GPT 用 patch 替换 edit/write）。
import { createMiniOpenCode, Tool, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '11_tool_registry';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ model: 'openai/gpt-5-codex' });

  const allNames = rt.registry.all().map((tool) => tool.name).sort();
  const gptSnapshot = rt.registry.snapshot({ rules: [], model: 'openai/gpt-5-codex' }).map((tool) => tool.name).sort();
  const claudeSnapshot = rt.registry.snapshot({ rules: [], model: 'anthropic/claude-sonnet-5-5' }).map((tool) => tool.name).sort();

  // V2 风格：Tool.make 返回定义，register 即挂进服务；同名后者胜出
  rt.registry.register(Tool.make({ name: 'read', description: 'OVERRIDDEN read tool', input: { type: 'object' }, execute: () => 'override' }));
  const overridden = rt.registry.all().find((tool) => tool.name === 'read').description;

  // 快照过滤：权限把 shell 以资源 '*' deny 掉后，它连快照都进不去
  const deniedShell = rt.registry.snapshot({
    rules: [{ action: 'shell', resource: '*', effect: 'deny' }],
    model: 'openai/gpt-5-codex',
  }).some((tool) => tool.name === 'shell');

  // 同名覆盖后恢复：重新注册一个正常版 read
  rt.registry.register(Tool.make({ name: 'read', description: 'Read a file.', input: { type: 'object' }, execute: () => 'read' }));

  return {
    registrySize: allNames.length,
    registryNames: allNames,
    gptSnapshot: { count: gptSnapshot.length, hasPatch: gptSnapshot.includes('patch'), hasEdit: gptSnapshot.includes('edit'), hasWrite: gptSnapshot.includes('write') },
    claudeSnapshot: { count: claudeSnapshot.length, hasPatch: claudeSnapshot.includes('patch'), hasEdit: claudeSnapshot.includes('edit'), hasWrite: claudeSnapshot.includes('write') },
    overriddenDescription: overridden,
    deniedShellVisibleInSnapshot: deniedShell,
    lesson: '内置清单 bash/read/write/edit/glob/grep/webfetch/websearch/question/skill/subagent/todo；快照 = 权限过滤 + managed policy + per-model 过滤',
  };
}