// 第 9 章：指令源按哈希增量更新；per-model 提示词由 session.context hook 替换/追加。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '09_instruction_sources';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/AGENTS.md': 'Global rule: be careful with user data.',
      '/project/AGENTS.md': 'Project rule: run tests after every edit.',
      '/project/skills/release/SKILL.md': '---\nname: release\ndescription: Cut a release safely\n---\nStep 1: run tests.\nStep 2: bump version.',
    },
  });

  const provider = new ScriptedProvider({
    id: 'main',
    models: ['openai/gpt-5-codex', 'anthropic/claude-sonnet-5-5', 'scripted/x'],
    script: [
      { text: 'first turn' },
      { text: 'second turn after AGENTS.md changed' },
      { text: 'gpt answer' },
      { text: 'claude answer' },
    ],
  });
  rt.registerProvider(provider);

  const session = rt.store.create({ title: 'ctx', model: 'scripted/x' });
  await rt.runner.send(session.id, 'start');
  const firstRequest = provider.requests[0];

  // 只改项目级 AGENTS.md：哈希变化，下一次请求应出现且只出现一条 context update 系统消息
  rt.context.set('AGENTS.md:/project/AGENTS.md', 'Project rule: run tests AND lint after every edit.');
  await rt.runner.send(session.id, 'continue');
  const secondRequest = provider.requests[1];

  // per-model 提示词：换成 GPT / Claude，看 system 的差异
  const gpt = rt.store.create({ title: 'gpt', model: 'openai/gpt-5-codex' });
  await rt.runner.send(gpt.id, 'hi');
  const gptRequest = provider.requests[2];
  const claude = rt.store.create({ title: 'claude', model: 'anthropic/claude-sonnet-5-5' });
  await rt.runner.send(claude.id, 'hi');
  const claudeRequest = provider.requests[3];

  return {
    firstRequestHasBothAgents: firstRequest.system.includes('Global rule') && firstRequest.system.includes('Project rule'),
    firstRequestHasSkillsBlock: firstRequest.system.includes('<available_skills>') && firstRequest.system.includes('- release: Cut a release safely'),
    firstRequestBodyNotLoaded: !firstRequest.system.includes('Step 1: run tests'),
    secondRequestSystemUpdates: secondRequest.messages.filter((message) => message.role === 'system').map((message) => message.text.split('\n')[0]),
    gptBasePrompt: gptRequest.system.split('\n')[0],
    claudeHasAnthropicExtra: claudeRequest.system.includes('explain the intent before the tool call'),
    claudeBasePromptUnchanged: claudeRequest.system.startsWith('You are OpenCode, a coding agent running in a terminal'),
    lesson: '指令源按哈希存储，变了才补一条会话中期系统消息；per-model 提示词是 hook，不是 if/else',
  };
}