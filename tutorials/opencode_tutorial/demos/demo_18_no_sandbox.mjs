// 第 18 章：OpenCode 明确不做 OS 沙箱——权限只是交互护栏；managed policy 只能在“规则层”减能力。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '18_no_sandbox_risk';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/README.md': '# app',
      '/project/skills/release/SKILL.md': '---\nname: release\ndescription: release steps\n---\nbody',
    },
  });

  // 1) 默认规则 allow everything：写工作目录外路径直接成功
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'write', input: { path: '../../etc/evil.txt', content: 'pwned' } }] },
      { text: 'wrote outside workspace' },
    ],
  }));
  const session = rt.store.create({ title: 'escape', model: 'scripted/x' });
  await rt.runner.send(session.id, 'write a file');
  const escaped = [...rt.fs.files.keys()].includes('/etc/evil.txt');
  const externalDirectoryEffect = rt.runner.effectiveRules(session).find((rule) => rule.action === 'external_directory') ?? null;

  // 2) managed policy：禁掉 shell / webfetch / 某技能，并从上下文里移除该技能的说明
  rt.policy.deny({ tools: ['shell', 'webfetch'], skills: ['release'] });
  const session2 = rt.store.create({ title: 'policy', model: 'scripted/x' });
  const rules2 = rt.runner.effectiveRules(session2);
  const snapshot2 = rt.registry.snapshot({ rules: rules2, model: session2.model, policy: rt.policy });
  const skillsBlock = rt.skills.availableBlock(rt.policy);

  // 3) 被 policy 禁掉后，即使模型坚持调用也进不了快照
  const rt2 = await createMiniOpenCode();
  rt2.policy.deny({ tools: ['shell'] });
  rt2.registerProvider(new ScriptedProvider({
    id: 'p', models: ['scripted/x'], script: [{ toolCalls: [{ name: 'shell', input: { command: 'echo hi' } }] }, { text: 'done' }],
  }));
  const s3 = rt2.store.create({ model: 'scripted/x' });
  await rt2.runner.send(s3.id, 'try shell');
  const deniedByPolicy = rt2.store.get(s3.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => ({ output: p.output, stage: p.metadata?.stage }))[0];

  return {
    noOsSandbox: true,
    defaultExternalDirectoryRule: externalDirectoryEffect,
    workspaceEscape: {
      wroteOutsideProject: escaped,
      path: '/etc/evil.txt',
      filesAfter: [...rt.fs.files.keys()].filter((path) => !path.startsWith('/project/') && !path.startsWith('/worktrees/')),
    },
    managedPolicy: {
      shellStillInSnapshot: snapshot2.some((tool) => tool.name === 'shell'),
      webfetchStillInSnapshot: snapshot2.some((tool) => tool.name === 'webfetch'),
      skillsBlockHasRelease: skillsBlock.includes('release'),
      skillsBlock,
    },
    deniedByPolicyToolResult: deniedByPolicy,
    mitigations: ['managed policy 禁工具/供应商/MCP/技能/联网', '审批留痕 + external_directory 权限', '把 agent 放进容器/VM 里运行（OpenCode 本身不提供）'],
    lesson: 'SECURITY.md 明说不沙箱化 agent：提示注入一旦成功 ≈ 用户授权。对高危环境必须靠外层隔离兜底',
  };
}