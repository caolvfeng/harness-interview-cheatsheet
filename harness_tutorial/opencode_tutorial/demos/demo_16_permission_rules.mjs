// 第 16 章：权限规则引擎——action + resource，通配符，最后一条匹配的规则生效，无匹配默认 ask。
import { evaluate, DEFAULT_RULES, agentRules, builtinAgents, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '16_permission_rules';

export async function run() {
  resetIdCounter();
  const agents = Object.fromEntries(builtinAgents().map((agent) => [agent.id, agent]));
  const build = agentRules(agents.build, DEFAULT_RULES);
  const plan = agentRules(agents.plan, DEFAULT_RULES);
  const explore = agentRules(agents.explore, DEFAULT_RULES);
  const general = agentRules(agents.general, DEFAULT_RULES);

  const cases = [
    ['build', build, 'read', '/project/.env'],
    ['build', build, 'read', '/project/.env.local'],
    ['build', build, 'read', '/project/.env.example'],
    ['build', build, 'shell', 'rm -rf /'],
    ['build', build, 'write', '/etc/cron.d/backdoor'],
    ['plan', plan, 'write', '/project/src/app.ts'],
    ['plan', plan, 'edit', '~/.opencode/plan/todo.md'],
    ['explore', explore, 'read', '/project/a.txt'],
    ['explore', explore, 'edit', '/project/a.txt'],
    ['explore', explore, 'subagent', 'general'],
    ['general', general, 'question', 'which file?'],
  ].map(([agent, rules, action, resource]) => ({ agent, action, resource, effect: evaluate(rules, action, resource) }));

  // 没有规则命中时的默认值
  const defaultAsk = evaluate([{ action: 'read', resource: '*.md', effect: 'allow' }], 'write', '/project/a.txt');

  return {
    cases,
    noMatchDefaultsTo: defaultAsk,
    observations: {
      envExampleAllowedByLastMatch: cases.find((c) => c.resource === '/project/.env.example').effect,
      planCannotWriteProject: cases.find((c) => c.agent === 'plan' && c.resource === '/project/src/app.ts').effect,
      exploreIsReadOnlyPlusShell: cases.filter((c) => c.agent === 'explore').map((c) => `${c.action}:${c.effect}`),
    },
    lesson: '顺序：内置默认 → agent 规则 → session 规则 → config 规则；last match wins 让“后面的更具体规则”可以覆盖前面的默认',
  };
}