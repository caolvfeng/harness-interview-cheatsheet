// 第 21 章：Agent 即数据——内置 7 个 agent、.opencode/agents/*.md 自定义、权限合并。
import { createMiniOpenCode, DEFAULT_RULES, agentRules, evaluate, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '21_agent_md';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/.opencode/agents/reviewer.md': [
        '---',
        'description: Read-only code reviewer subagent',
        'mode: subagent',
        'model: scripted/reviewer',
        'permissions: [{"action":"edit","resource":"*","effect":"deny"},{"action":"write","resource":"*","effect":"deny"},{"action":"shell","resource":"*","effect":"deny"}]',
        '---',
        'You are a careful code reviewer. Read the diff and report issues by severity.',
      ].join('\n'),
    },
  });

  const list = (await rt.router.call('agent.list', {})).result;
  const reviewer = rt.agents.get('reviewer');
  const rules = agentRules(reviewer, DEFAULT_RULES);
  const merged = rt.runner.effectiveRules(rt.store.create({ agent: 'reviewer', model: 'scripted/reviewer' }));

  return {
    builtinAndCustom: list.map((agent) => `${agent.id}:${agent.mode}${agent.hidden ? ':hidden' : ''}`),
    reviewer: { mode: reviewer.mode, model: reviewer.model, systemFirstLine: reviewer.system?.split('\n')[0] },
    reviewerRules: {
      editFile: evaluate(rules, 'edit', '/project/a.txt'),
      writeFile: evaluate(rules, 'write', '/project/a.txt'),
      shellCommand: evaluate(rules, 'shell', 'ls'),
      readFile: evaluate(rules, 'read', '/project/a.txt'),
    },
    sessionEffective: {
      edit: evaluate(merged, 'edit', '/project/a.txt'),
      shell: evaluate(merged, 'shell', 'ls'),
    },
    lesson: 'agent = prompt + model + mode + permissions；隐藏的 compaction/title/summary 三个系统 agent 干摘要类杂活；自定义 agent 放 .opencode/agents/*.md',
  };
}