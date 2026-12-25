/**
 * 资源加载器（对照 pi-coding-agent 的 core/resource-loader.ts）。
 *
 * 自动发现两个位置的资源：
 *   全局：~/.pi/agent/{extensions,skills,prompts} 以及 SYSTEM.md / APPEND_SYSTEM.md
 *   项目：<cwd>/.pi/{extensions,skills,prompts} 以及 SYSTEM.md / APPEND_SYSTEM.md
 * 项目级覆盖全局级（同名时项目优先）。加载失败不抛错，收集到 diagnostics。
 */

import * as fs from 'node:fs/promises';
import * as path from 'node:path';

export interface Skill {
  name: string;
  description: string;
  path: string;
  content: string;
}

export interface PromptTemplate {
  name: string;
  description: string;
  path: string;
  content: string;
}

export interface ResourceBundle {
  /** 自动发现的扩展模块绝对路径（按名称排序，保证加载顺序确定）。 */
  extensions: string[];
  skills: Skill[];
  prompts: PromptTemplate[];
  diagnostics: Array<{ path: string; error: string }>;
  /** 合并后的系统提示（项目 SYSTEM.md 覆盖全局；APPEND_SYSTEM.md 追加）。 */
  systemPrompt: string;
  appendSystemPrompt: string;
}

async function readOptional(filePath: string): Promise<string | undefined> {
  try {
    return await fs.readFile(filePath, 'utf8');
  } catch {
    return undefined;
  }
}

async function safeReaddir(dir: string): Promise<import('node:fs').Dirent[]> {
  try {
    return await fs.readdir(dir, { withFileTypes: true });
  } catch {
    return [];
  }
}

/** 解析 SKILL.md：支持简单 front matter（name/description），否则取一级标题与首段。 */
export function parseSkillMarkdown(dirName: string, content: string): { name: string; description: string } {
  const frontMatter = /^---\r?\n([\s\S]*?)\r?\n---/.exec(content);
  if (frontMatter) {
    const meta: Record<string, string> = {};
    for (const line of frontMatter[1].split(/\r?\n/)) {
      const idx = line.indexOf(':');
      if (idx > 0) meta[line.slice(0, idx).trim()] = line.slice(idx + 1).trim();
    }
    return {
      name: meta.name || dirName,
      description: meta.description || '',
    };
  }
  const body = content.replace(/^#\s+.*\r?\n/, '').trim();
  const firstParagraph = body.split(/\r?\n\r?\n/)[0]?.trim() ?? '';
  return { name: dirName, description: firstParagraph.slice(0, 120) };
}

/** 渲染提示词模板：{{args}} 或 {{$ARGUMENTS}} 替换为调用参数，其余 {{key}} 用 vars 填充。 */
export function renderPromptTemplate(template: string, args = '', vars: Record<string, string> = {}): string {
  return template.replace(/\{\{(\$?[A-Za-z_][\w$]*)\}\}/g, (_m, rawKey: string) => {
    const key = rawKey.toUpperCase() === '$ARGUMENTS' ? 'args' : rawKey;
    if (key === 'args') return args;
    return vars[key] ?? `{{${rawKey}}}`;
  });
}

export class ResourceLoader {
  readonly cwd: string;
  readonly agentDir: string;

  constructor(options: { cwd: string; agentDir: string }) {
    this.cwd = path.resolve(options.cwd);
    this.agentDir = path.resolve(options.agentDir);
  }

  private get roots(): string[] {
    // 全局在前、项目在后；后面同名的会覆盖前面
    return [this.agentDir, path.join(this.cwd, '.pi')];
  }

  async reload(): Promise<ResourceBundle> {
    const diagnostics: Array<{ path: string; error: string }> = [];
    const extensionSet = new Set<string>();
    const skillMap = new Map<string, Skill>();
    const promptMap = new Map<string, PromptTemplate>();

    for (const root of this.roots) {
      // 1) 扩展：extensions/*.ts | *.mjs | *.js
      const extDir = path.join(root, 'extensions');
      for (const entry of await safeReaddir(extDir)) {
        if (!entry.isFile()) continue;
        if (!/\.(ts|mjs|js)$/.test(entry.name)) continue;
        extensionSet.add(path.join(extDir, entry.name));
      }
      // 2) 技能：skills/<name>/SKILL.md
      const skillsDir = path.join(root, 'skills');
      for (const entry of await safeReaddir(skillsDir)) {
        if (!entry.isDirectory()) continue;
        const skillFile = path.join(skillsDir, entry.name, 'SKILL.md');
        const content = await readOptional(skillFile);
        if (content === undefined) {
          diagnostics.push({ path: skillFile, error: '技能目录缺少 SKILL.md' });
          continue;
        }
        const meta = parseSkillMarkdown(entry.name, content);
        skillMap.set(meta.name, { name: meta.name, description: meta.description, path: skillFile, content });
      }
      // 3) 提示词模板：prompts/*.md
      const promptsDir = path.join(root, 'prompts');
      for (const entry of await safeReaddir(promptsDir)) {
        if (!entry.isFile() || !entry.name.endsWith('.md')) continue;
        const content = await readOptional(path.join(promptsDir, entry.name));
        if (content === undefined) continue;
        const name = entry.name.replace(/\.md$/, '');
        const firstLine = content.split(/\r?\n/).find((l) => l.trim().length > 0) ?? '';
        promptMap.set(name, {
          name,
          description: firstLine.replace(/^#\s*/, '').slice(0, 100),
          path: path.join(promptsDir, entry.name),
          content: content.replace(/^#\s+.*\r?\n/, '').trim(),
        });
      }
    }

    // 4) 系统提示：项目覆盖全局
    let systemPrompt = '';
    for (const root of this.roots) {
      const content = await readOptional(path.join(root, 'SYSTEM.md'));
      if (content !== undefined) systemPrompt = content.trim();
    }
    let appendSystemPrompt = '';
    for (const root of this.roots) {
      const content = await readOptional(path.join(root, 'APPEND_SYSTEM.md'));
      if (content !== undefined) appendSystemPrompt = content.trim();
    }

    return {
      extensions: [...extensionSet].sort(),
      skills: [...skillMap.values()].sort((a, b) => a.name.localeCompare(b.name)),
      prompts: [...promptMap.values()].sort((a, b) => a.name.localeCompare(b.name)),
      diagnostics,
      systemPrompt,
      appendSystemPrompt,
    };
  }
}