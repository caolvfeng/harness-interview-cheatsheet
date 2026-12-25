// 第 23 章：Skills——SKILL.md 发现、只暴露名称+描述的 <available_skills>、skill 工具按需读正文、policy 屏蔽。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '23_skills';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/skills/release/SKILL.md': [
        '---',
        'name: release',
        'description: 发布流程：打 tag、生成变更日志、灰度、回滚检查单',
        '---',
        'Steps: 1) bump version 2) tag 3) run canary 4) watch rollback metric.',
      ].join('\n'),
      '/project/.claude/skills/changelog/SKILL.md': [
        '---',
        'name: changelog',
        'description: 从 git log 生成用户可读的变更日志',
        '---',
        'Group commits into Features / Fixes / Internal.',
      ].join('\n'),
      '/project/docs/release/SKILL.md': '# 不该被发现：路径不含 skills/.claude/.agents',
    },
  });

  const blockBefore = rt.skills.availableBlock();
  const discovered = rt.skills.available().map((skill) => `${skill.name} <- ${skill.path}`);

  const provider = new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'skill', input: { name: 'release' } }] },
      { text: 'release skill loaded' },
      { toolCalls: [{ name: 'skill', input: { name: 'release' } }] },
      { text: 'release skill blocked' },
    ],
  });
  rt.registerProvider(provider);
  const session = rt.store.create({ model: 'scripted/x' });

  // 第一次：正常加载正文
  await rt.runner.send(session.id, 'load release skill');
  const request0 = provider.requests[0];

  // managed policy：整体禁掉 release 技能
  rt.policy.deny({ skills: ['release'] });
  const blockAfter = rt.skills.availableBlock(rt.policy);

  // 第二次：上下文里的说明已消失，模型硬调也会被拒
  await rt.runner.send(session.id, 'load release skill again');
  const request2 = provider.requests[2];

  const toolOutputs = rt.store.get(session.id).messages
    .flatMap((message) => message.parts)
    .filter((part) => part.type === 'tool_result')
    .map((part) => ({ isError: Boolean(part.isError), output: part.output }));

  return {
    discovered,
    docsCopyIgnored: discovered.every((line) => !line.includes('/project/docs')),
    blockBefore,
    blockHasBody: blockBefore.includes('bump version'),
    request0System: {
      hasSkillsBlock: request0.system.includes('<available_skills>'),
      hasReleaseDescription: request0.system.includes('发布流程'),
      hasReleaseBody: request0.system.includes('bump version'),
      systemChars: request0.system.length,
    },
    blockAfter,
    policyRemovedFromRequest: {
      hasReleaseInSystem: request2.system.includes('release:'),
      hasChangelogInSystem: request2.system.includes('changelog:'),
    },
    toolOutputs,
    lesson: 'skills 常驻上下文只付“目录”的钱（名字+描述），正文用 skill 工具按需加载；发现规则要求路径含 skills?/.claude/.agents 且文件名为 SKILL.md',
  };
}