// execpolicy：命令级放行策略。教学子集复刻真实 codex 的 Starlark 风格规则调用，
// 但去掉了 Starlark 解释器依赖，用一个轻量解析器读取同一类声明。
// 对应真实 codex：
//   - codex-rs/execpolicy/src/parser.rs（PolicyParser，在 Starlark 模块里调用 builtin 规则）
//   - codex-rs/execpolicy-rules/src/decision.rs（Allow / Prompt / PromptUser / Forbidden）
//   - codex-rs/execpolicy-rules/src/rule.rs（PrefixPattern 前缀匹配）
//   - codex-rs/core/src/exec_policy.rs（把策略接入命令执行与审批流程）

export type ExecDecision = 'allow' | 'prompt' | 'forbidden';

export interface ExecPolicyRule {
  name: string;
  pattern: string[];
  decision: ExecDecision;
  justification?: string;
}

// 决策严重程度排序：forbidden 最严，prompt 次之，allow 最宽。
const DECISION_RANK: Record<ExecDecision, number> = { forbidden: 2, prompt: 1, allow: 0 };

function mostStrict(a: ExecDecision, b: ExecDecision): ExecDecision {
  return DECISION_RANK[a] >= DECISION_RANK[b] ? a : b;
}

// 从一段括号内容里提取字符串 kwarg：name="..."、decision="..."、justification="..."。
function extractString(body: string, key: string): string | undefined {
  const match = body.match(new RegExp(`${key}\\s*=\\s*"((?:[^"\\\\]|\\\\.)*)"`));
  return match ? match[1] : undefined;
}

// 提取 pattern=["a","b"] 数组项。
function extractPattern(body: string): string[] {
  const arrayMatch = body.match(/pattern\s*=\s*\[([^\]]*)\]/);
  if (!arrayMatch) return [];
  return [...arrayMatch[1].matchAll(/"((?:[^"\\\\]|\\\\.)*)"/g)].map((entry) => entry[1]);
}

// 解析教学子集策略文本。支持：
//   - `#` 行注释；
//   - 多行调用（括号未闭合时继续读下一行）；
//   - 字符串数组与字符串 kwarg。
// 解析失败抛带行号的 Error，供上层 catch 后展示。
export function parsePolicy(text: string): ExecPolicyRule[] {
  const lines = text.split(/\r?\n/);
  const rules: ExecPolicyRule[] = [];
  let pending = '';
  let pendingStart = 0;

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const lineNo = index + 1;
    const noComment = line.replace(/#.*$/, '').trim();
    if (!noComment) continue;

    if (pending) {
      pending += `\n${noComment}`;
    } else {
      pending = noComment;
      pendingStart = lineNo;
    }

    // 顶层括号未闭合：继续累积。
    const openCount = (pending.match(/\(/g) ?? []).length;
    const closeCount = (pending.match(/\)/g) ?? []).length;
    if (openCount !== closeCount) continue;

    const callMatch = pending.match(/^([A-Za-z_]\w*)\s*\(([\s\S]*)\)$/);
    if (!callMatch) {
      throw new Error(`execpolicy: parse error at line ${pendingStart}: expected rule call, got "${pending.slice(0, 40)}"`);
    }
    const [, fnName, body] = callMatch;
    if (fnName !== 'prefix_rule') {
      throw new Error(`execpolicy: unsupported rule function "${fnName}" at line ${pendingStart}`);
    }
    const pattern = extractPattern(body);
    const decisionRaw = extractString(body, 'decision');
    if (!decisionRaw || !['allow', 'prompt', 'forbidden'].includes(decisionRaw)) {
      throw new Error(`execpolicy: invalid decision at line ${pendingStart}`);
    }
    if (pattern.length === 0) {
      throw new Error(`execpolicy: empty pattern at line ${pendingStart}`);
    }
    const name = extractString(body, 'name') ?? `rule_${rules.length + 1}`;
    const justification = extractString(body, 'justification');
    const rule: ExecPolicyRule = { name, pattern, decision: decisionRaw as ExecDecision };
    if (justification !== undefined) rule.justification = justification;
    rules.push(rule);
    pending = '';
  }

  if (pending) {
    throw new Error(`execpolicy: unclosed rule call starting at line ${pendingStart}`);
  }
  return rules;
}

// 词法切分：保留单/双引号内的空格，剥离重定向符号（> >> < 与 here-doc 教学忽略）。
function tokenize(segment: string): string[] {
  const tokens: string[] = [];
  let current = '';
  let quote: string | undefined;
  for (let index = 0; index < segment.length; index += 1) {
    const char = segment[index];
    if (quote) {
      if (char === quote) quote = undefined;
      else current += char;
      continue;
    }
    if (char === '"' || char === "'") {
      quote = char;
      continue;
    }
    if (char === '>' || char === '<') {
      // 把相邻的第二个 >（>>）一并跳过；重定向目标由 decideCommand 忽略。
      if (segment[index + 1] === '>') index += 1;
      if (current) {
        tokens.push(current);
        current = '';
      }
      continue;
    }
    if (/\s/.test(char)) {
      if (current) {
        tokens.push(current);
        current = '';
      }
      continue;
    }
    current += char;
  }
  if (current) tokens.push(current);
  return tokens;
}

// 按 ; && || | 拆成若干子命令，每段做简单词法。
export function splitCommand(line: string): string[][] {
  const parts = line.split(/\s*(?:&&|\|\||;|\|)\s*/);
  return parts.map((part) => tokenize(part.trim())).filter((tokens) => tokens.length > 0);
}

export interface SegmentDecision {
  tokens: string[];
  decision: ExecDecision;
  matchedRule?: string;
  justification?: string;
}

export interface CommandDecision {
  decision: ExecDecision;
  matchedRule?: string;
  justification?: string;
  segments: SegmentDecision[];
}

// 单段命令的最长前缀匹配：命中多条时取前缀最长的规则（更具体的优先）。
function matchSegment(rules: ExecPolicyRule[], tokens: string[]): SegmentDecision {
  let best: { rule: ExecPolicyRule; length: number } | undefined;
  for (const rule of rules) {
    if (rule.pattern.length > tokens.length) continue;
    const prefixMatches = rule.pattern.every((entry, index) => entry === tokens[index]);
    if (prefixMatches && (!best || rule.pattern.length > best.length)) {
      best = { rule, length: rule.pattern.length };
    }
  }
  if (!best) return { tokens, decision: 'prompt' };
  const segment: SegmentDecision = { tokens, decision: best.rule.decision, matchedRule: best.rule.name };
  if (best.rule.justification !== undefined) segment.justification = best.rule.justification;
  return segment;
}

// 复合命令逐段决策，整体取最严：forbidden > prompt > allow。
export function decideCommand(rules: ExecPolicyRule[], commandLine: string): CommandDecision {
  const segments = splitCommand(commandLine).map((tokens) => matchSegment(rules, tokens));
  let overall: ExecDecision = 'allow';
  let matchedRule: string | undefined;
  let justification: string | undefined;
  for (const segment of segments) {
    if (DECISION_RANK[segment.decision] > DECISION_RANK[overall]) {
      overall = segment.decision;
      matchedRule = segment.matchedRule;
      justification = segment.justification;
    }
  }
  const result: CommandDecision = { decision: overall, segments };
  if (matchedRule !== undefined) result.matchedRule = matchedRule;
  if (justification !== undefined) result.justification = justification;
  return result;
}

// 教学默认策略（对照真实 codex 默认放行的只读/构建命令做了简化改写；
// 真实默认策略还包含大量解释器、包管理器前缀与危险命令启发式规则）。
export const DEFAULT_POLICY_TEXT = `# 教学改写：execpolicy 默认规则示例
# 只读与本地构建类命令自动放行
prefix_rule(name="allow_ls", pattern=["ls"], decision="allow", justification="目录列举不改动文件")
prefix_rule(name="allow_cat", pattern=["cat"], decision="allow", justification="读取文件不改动文件")
prefix_rule(name="allow_npm_test", pattern=["npm", "test"], decision="allow", justification="本地测试不改写源码")
prefix_rule(name="allow_git_status", pattern=["git", "status"], decision="allow", justification="只读 git 命令")
prefix_rule(name="allow_git_diff", pattern=["git", "diff"], decision="allow", justification="只读 git 命令")
prefix_rule(name="allow_git_log", pattern=["git", "log"], decision="allow", justification="只读 git 命令")
# 递归删除家目录/系统目录类命令直接禁止
prefix_rule(name="forbid_rm_rf", pattern=["rm", "-rf"], decision="forbidden", justification="递归删除属高危操作")
`;
