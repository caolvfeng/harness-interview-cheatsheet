// Skills：SKILL.md 发现、只暴露名称与描述的 <available_skills>、按需读取正文。
// 对应真实仓库 skill/ 与 tool/skill.ts。
import type { PolicyService } from './permission.ts';
import type { VirtualFS } from './workspace.ts';

export interface Skill {
  name: string;
  description: string;
  body: string;
  path: string;
}

export function parseSkillMd(text: string, path: string): Skill {
  const match = text.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
  const front = match ? match[1] : '';
  const body = (match ? match[2] : text).trim();
  const fields: Record<string, string> = {};
  for (const line of front.split('\n')) {
    const index = line.indexOf(':');
    if (index > 0) fields[line.slice(0, index).trim()] = line.slice(index + 1).trim();
  }
  return {
    name: fields.name ?? path.split('/').slice(-2)[0],
    description: fields.description ?? '',
    body,
    path,
  };
}

export class SkillService {
  skills = new Map<string, Skill>();

  // 扫描 {skill,skills}/**/SKILL.md 以及 .claude / .agents 目录（与真实发现规则一致）。
  scan(fs: VirtualFS): Skill[] {
    const found: Skill[] = [];
    for (const [path, content] of fs.files) {
      if (!path.endsWith('/SKILL.md')) continue;
      if (!/(\/skills?\/|\/\.claude\/|\/\.agents\/)/.test(path)) continue;
      const skill = parseSkillMd(content, path);
      this.skills.set(skill.name, skill);
      found.push(skill);
    }
    return found.sort((a, b) => a.name.localeCompare(b.name));
  }

  register(skill: Skill): void {
    this.skills.set(skill.name, skill);
  }

  available(policy?: PolicyService): Skill[] {
    return [...this.skills.values()].filter((skill) => !policy?.denied.skills.has(skill.name));
  }

  // 模型在系统上下文里只看到名字和描述，正文要靠 skill 工具去读。
  availableBlock(policy?: PolicyService): string {
    const lines = ['<available_skills>'];
    for (const skill of this.available(policy)) lines.push(`- ${skill.name}: ${skill.description}`);
    lines.push('</available_skills>');
    return lines.join('\n');
  }

  load(name: string): { ok: boolean; body?: string; error?: string } {
    const skill = this.skills.get(name);
    if (!skill) return { ok: false, error: `技能不存在：${name}` };
    return { ok: true, body: skill.body };
  }
}