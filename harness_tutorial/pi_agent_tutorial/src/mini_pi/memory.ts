/**
 * 项目记忆加载（对照 pi coding-agent 的 core/resource-loader.ts 中 loadContextFileFromDir）。
 *
 * 真实 PI 会从当前工作目录一路向父目录扫描，每个目录按顺序寻找
 * AGENTS.override.md、AGENTS.md、CLAUDE.md 等文件，取第一个命中的作为项目约定注入系统提示。
 * 本文件实现同样的规则，并额外做两件事：按真实路径去重（同一文件被多个逻辑路径看到只算一次）、
 * 以“根目录在前、当前目录在后”的顺序拼装，越靠近工作目录的约定越靠后、权重越高。
 */

import * as fs from 'node:fs/promises';
import * as path from 'node:path';

export const CONTEXT_FILE_CANDIDATES = [
  'AGENTS.override.md',
  'AGENTS.md',
  'AGENTS.MD',
  'CLAUDE.md',
  'CLAUDE.MD',
] as const;

export interface ContextFile {
  path: string;
  /** 相对加载起点 cwd 的展示路径（用于日志与去重）。 */
  displayPath: string;
  content: string;
}

export interface LoadMemoryOptions {
  /** 最多向上扫描多少层目录，默认 32，避免异常路径下无限循环。 */
  maxDepth?: number;
}

async function findContextFileInDir(dir: string): Promise<string | null> {
  for (const candidate of CONTEXT_FILE_CANDIDATES) {
    const filePath = path.join(dir, candidate);
    try {
      const stat = await fs.stat(filePath);
      if (stat.isFile()) return filePath;
    } catch {
      // 文件不存在或不可访问：继续尝试下一个候选
    }
  }
  return null;
}

/** 从 cwd 向上扫描，返回根目录在前、cwd 在后的项目约定文件列表。 */
export async function loadProjectMemory(cwd: string, options: LoadMemoryOptions = {}): Promise<ContextFile[]> {
  const start = path.resolve(cwd);
  const maxDepth = options.maxDepth ?? 32;
  const seen = new Set<string>();
  const found: ContextFile[] = [];

  let dir = start;
  for (let depth = 0; depth < maxDepth; depth++) {
    const filePath = await findContextFileInDir(dir);
    if (filePath) {
      let real = filePath;
      try {
        real = await fs.realpath(filePath);
      } catch {
        // 保留原始路径
      }
      if (!seen.has(real)) {
        seen.add(real);
        const content = (await fs.readFile(filePath, 'utf8')).replace(/^\uFEFF/, '');
        found.push({ path: filePath, displayPath: path.relative(start, filePath).split(path.sep).join('/') || path.basename(filePath), content });
      }
    }
    const parent = path.dirname(dir);
    if (parent === dir) break;
    dir = parent;
  }
  return found.reverse();
}

export const MEMORY_SECTION_HEADER = '## 项目约定（从 AGENTS.md 等文件自动加载）';

export function renderProjectMemory(files: readonly ContextFile[]): string {
  if (files.length === 0) return '';
  const parts = files.map((file) => `### ${file.displayPath}\n${file.content.trim()}`);
  return `${MEMORY_SECTION_HEADER}\n\n${parts.join('\n\n')}`;
}

/** 把项目约定追加到基础系统提示后面；没有约定文件时原样返回。 */
export function buildSystemPromptWithMemory(basePrompt: string, files: readonly ContextFile[]): string {
  const section = renderProjectMemory(files);
  return section ? `${basePrompt.trim()}\n\n${section}` : basePrompt;
}