// 第 16 章：execpolicy——Starlark 风格命令规则与放行决策。
// 用最小学会：前缀规则解析、最长前缀匹配、复合命令取最严、未命中默认 prompt，以及坏策略的行号报错。
import { resetIdCounter } from '../mini_codex/index.ts';
import { DEFAULT_POLICY_TEXT, parsePolicy, decideCommand } from '../mini_codex/execpolicy.ts';

export const name = '16_execpolicy';

export async function run() {
  resetIdCounter();

  const rules = parsePolicy(DEFAULT_POLICY_TEXT);

  const samples = ['ls -la', 'npm test', 'npm publish', 'git status', 'rm -rf build', 'curl http://x'];
  const decisions = samples.map((command) => {
    const decision = decideCommand(rules, command);
    return { command, decision: decision.decision, matchedRule: decision.matchedRule };
  });

  // 复合命令：两段分别决策，整体取最严（forbidden > prompt > allow）。
  const compound = decideCommand(rules, 'npm test && rm -rf /');

  // 未命中任何规则：默认 prompt，等待人工/审批层决定。
  const unknown = decideCommand(rules, 'kubectl apply -f deploy.yaml');

  // 坏策略：decision 非法，报错必须带行号。
  let parseError;
  try {
    parsePolicy('# first line\nprefix_rule(pattern=["x"], decision="weird")\n');
  } catch (error) {
    parseError = error instanceof Error ? error.message : String(error);
  }

  return {
    rules: {
      count: rules.length,
      names: rules.map((rule) => rule.name),
    },
    decisions,
    compound: {
      command: 'npm test && rm -rf /',
      decision: compound.decision,
      matchedRule: compound.matchedRule,
      segmentDecisions: compound.segments.map((segment) => ({ tokens: segment.tokens, decision: segment.decision, matchedRule: segment.matchedRule })),
    },
    unknown: { command: 'kubectl apply -f deploy.yaml', decision: unknown.decision },
    parseError,
    lesson: 'execpolicy 按最长前缀匹配规则，单段未命中默认 prompt；复合命令逐段决策后取最严——一段 forbidden 就让整条命令被禁止；策略文件本身的语法错误必须带行号暴露，而不是运行时才崩',
  };
}
