// Skills：SKILL.md 的发现、解析、目录预算与按需注入。
// 对应真实 codex：
//   - codex-rs/skills/src/parser.rs（frontmatter 解析与 name/description 校验）
//   - codex-rs/skills/src/loading.rs（多 root 加载、错误收集、先发现者优先）
//   - codex-rs/skills/src/selection.rs（按预算选择注入哪些 skill）
//   - codex-rs/skills/src/mentions.rs（$skill-name 提及抽取）
// 教学版用内存 files 映射代替真实磁盘，frontmatter 只做行级 `key: value` 解析。

import { truncateLine } from './util.ts';

export interface SkillMeta {
  name: string;
  description: string;
  path: string;
  body: string;
}

export type ParseSkillResult = { ok: true; skill: SkillMeta } | { ok: false; error: string };

// 解析单份 SKILL.md。frontmatter 在顶部 --- 与 --- 之间；正文为关闭线之后的部分。
// 真实实现用 serde_yaml 并带标量修复；教学版只认 `key: value`（支持引号与冒号后空格）。
export function parseSkillMd(text: string, path = ''): ParseSkillResult {
  const lines = text.split(/\r?\n/);
  if (lines[0]?.trim() !== '---') {
    return { ok: false, error: 'missing YAML frontmatter delimited by ---' };
  }

  let closeIndex = -1;
  for (let index = 1; index < lines.length; index += 1) {
    if (lines[index].trim() === '---') {
      closeIndex = index;
      break;
    }
  }
  if (closeIndex === -1) return { ok: false, error: 'frontmatter closing --- not found' };

  const fields: Record<string, string> = {};
  for (let index = 1; index < closeIndex; index += 1) {
    const raw = lines[index];
    const colon = raw.indexOf(':');
    if (colon <= 0) continue;
    const key = raw.slice(0, colon).trim();
    let value = raw.slice(colon + 1).trim();
    // 剥掉成对引号：`name: "pdf-tools"` 或 `description: '...'`
    if ((value.startsWith('"') && value.endsWith('"')) || (value.startsWith("'") && value.endsWith("'"))) {
      value = value.slice(1, -1);
    }
    fields[key] = value;
  }

  // name 缺省时用路径目录名兜底（与真实 parser 的 default_name 回调对应）。
  const fallbackName = path.split(/[\\/]/).filter(Boolean).slice(-2, -1)[0] ?? 'unnamed-skill';
  const name = fields.name?.trim() || fallbackName;
  const description = fields.description?.trim() ?? '';
  if (!description) return { ok: false, error: 'missing field `description`' };

  const body = lines.slice(closeIndex + 1).join('\n').trim();
  return { ok: true, skill: { name, description, path, body } };
}

export interface SkippedSkill {
  path: string;
  error: string;
}

// 在 roots 下找 <root>/<name>/SKILL.md；按 root 顺序 + 名称字典序返回，同名先发现者胜出。
export function discoverSkillsWithReport(
  files: Record<string, string>,
  roots: string[],
): { skills: SkillMeta[]; skipped: SkippedSkill[] } {
  const skills: SkillMeta[] = [];
  const skipped: SkippedSkill[] = [];
  const seen = new Set<string>();

  for (const root of roots) {
    const prefix = root.replace(/\/$/, '') + '/';
    const underRoot = Object.keys(files)
      .filter((filePath) => filePath.startsWith(prefix) && /\/SKILL\.md$/.test(filePath))
      .sort();
    for (const filePath of underRoot) {
      const rest = filePath.slice(prefix.length);
      const skillName = rest.split('/')[0];
      const parsed = parseSkillMd(files[filePath], filePath);
      if (!parsed.ok) {
        skipped.push({ path: filePath, error: parsed.error });
        continue;
      }
      if (seen.has(parsed.skill.name)) continue;
      seen.add(parsed.skill.name);
      skills.push(parsed.skill);
    }
    // 同一 root 内按名称字典序稳定输出。
    skills.sort((a, b) => a.name.localeCompare(b.name));
  }
  return { skills, skipped };
}

export function discoverSkills(files: Record<string, string>, roots: string[]): SkillMeta[] {
  return discoverSkillsWithReport(files, roots).skills;
}

export interface CatalogResult {
  text: string;
  listed: string[];
  omitted: string[];
  truncated: boolean;
}

// 目录块：name + 一句 description，按字符预算取舍；放不下的 omitted 并写提示。
export function skillsCatalog(skills: SkillMeta[], options: { budgetChars?: number } = {}): CatalogResult {
  const budgetChars = options.budgetChars ?? 1200;
  const listed: string[] = [];
  const omitted: string[] = [];
  const lines: string[] = ['<available_skills>'];
  let used = 0;

  for (const skill of skills) {
    const line = `- ${skill.name}: ${skill.description}`;
    if (listed.length === 0 || used + line.length <= budgetChars) {
      listed.push(skill.name);
      lines.push(line);
      used += line.length;
    } else {
      omitted.push(skill.name);
    }
  }

  const truncated = omitted.length > 0;
  if (truncated) lines.push(`... ${omitted.length} more skills omitted; mention them explicitly by name.`);
  lines.push('</available_skills>');
  return { text: lines.join('\n'), listed, omitted, truncated };
}

export function loadSkill(skills: SkillMeta[], name: string): SkillMeta | undefined {
  return skills.find((skill) => skill.name === name);
}

// 抽取 $skill-name 提及，或正文里直接出现的显式 skill 名；返回已知 skill 名（保持目录顺序）。
export function mentionedSkills(prompt: string, skills: SkillMeta[]): string[] {
  const mentioned = new Set<string>();
  const sigil = /\$([a-zA-Z0-9_-]+)/g;
  let match: RegExpExecArray | null;
  while ((match = sigil.exec(prompt)) !== null) mentioned.add(match[1]);
  for (const skill of skills) {
    if (prompt.includes(skill.name)) mentioned.add(skill.name);
  }
  return skills.filter((skill) => mentioned.has(skill.name)).map((skill) => skill.name);
}

// 把 SKILL.md 正文包成 <skill> 片段，便于按需注入到模型指令里。
export function projectSkillForPrompt(skill: SkillMeta): string {
  return `<skill name="${skill.name}">\n${truncateLine(skill.body, 4000)}\n</skill>`;
}
