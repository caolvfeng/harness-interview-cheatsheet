// AGENTS.md 发现与合并：从用户主目录（~/.codex/AGENTS.md）→ 仓库根目录 →
// 当前工作目录经过的子目录，逐层收集项目指令，按由外到内排序后合并。
// 对应真实 codex：
//   - codex-rs/core/src/agents_md.rs:218（agents_md_paths：沿 cwd 向上找项目根，再向下收集）
//   - codex-rs/core/src/agents_md.rs:184（单文件超出预算时截断并告警）
//   - codex-rs/core/src/agents_md.rs:55（AGENTS_MD_SEPARATOR：主目录/项目指令之间的分隔标记）

// 单条 AGENTS.md 的发现结果。bytes 教学版按字符长度统计（真实实现按 UTF-8 字节）。
export interface AgentsMdFile {
  path: string;
  scope: 'home' | 'repo-root' | 'subdir';
  content: string;
  bytes: number;
  truncated: boolean;
}

const DEFAULT_MAX_BYTES = 8192;
const AGENTS_MD_NAME = 'AGENTS.md';

function splitDirParts(dir: string): string[] {
  return dir.split('/').filter((part) => part.length > 0);
}

// 收集 cwd 向上直到文件系统根的所有祖先目录（含 cwd 自身），最近的排在前面。
function ancestorDirs(cwd: string): string[] {
  const parts = splitDirParts(cwd);
  const dirs: string[] = [];
  for (let count = parts.length; count >= 0; count -= 1) {
    dirs.push('/' + parts.slice(0, count).join('/'));
  }
  return dirs;
}

// 在虚拟文件映射里查找 AGENTS.md；超出 maxBytes 的内容截断并打标。
function readFile(path: string, content: string, maxBytes: number, scope: AgentsMdFile['scope']): AgentsMdFile {
  const truncated = content.length > maxBytes;
  return {
    path,
    scope,
    content: truncated ? content.slice(0, maxBytes) : content,
    bytes: content.length,
    truncated,
  };
}

// files: 虚拟路径 → 文件内容；cwd: 当前工作目录；home: 用户主目录（教学默认 /home/user）。
// 返回顺序：home 文件 → repo-root → 沿途 subdir（由外到内）。
export function discoverAgentsMd(
  files: Record<string, string>,
  cwd: string,
  opts?: { home?: string; maxBytes?: number },
): AgentsMdFile[] {
  const maxBytes = opts?.maxBytes ?? DEFAULT_MAX_BYTES;
  const discovered: AgentsMdFile[] = [];

  // 1. 用户主目录级指令：~/.codex/AGENTS.md。
  const home = opts?.home ?? '/home/user';
  const homePath = `${home}/.codex/${AGENTS_MD_NAME}`;
  if (Object.prototype.hasOwnProperty.call(files, homePath)) {
    discovered.push(readFile(homePath, files[homePath], maxBytes, 'home'));
  }

  // 2. 仓库根到 cwd 的层级指令。真实 codex 用 .git 等 marker 判定项目根；
  //    教学版把「最靠外、存在 AGENTS.md 的祖先目录」视为仓库根。
  const ancestors = ancestorDirs(cwd).filter((dir) => dir !== '/' && Object.prototype.hasOwnProperty.call(files, `${dir}/${AGENTS_MD_NAME}`));
  // ancestors 是最近 → 最外，这里反转为由外到内。
  const layered = ancestors.reverse();
  layered.forEach((dir, index) => {
    const path = `${dir}/${AGENTS_MD_NAME}`;
    const scope: AgentsMdFile['scope'] = index === 0 ? 'repo-root' : 'subdir';
    discovered.push(readFile(path, files[path], maxBytes, scope));
  });

  return discovered;
}

// 把多条 AGENTS.md 合并成模型可见的文本，每条带来源标题，便于模型区分
// 「这是用户全局规则」还是「这是某个子包的规则」。
export function mergeAgentsMd(files: AgentsMdFile[]): string {
  return files
    .map((file) => `## Source: ${file.path} (${file.scope})\n\n${file.content}`)
    .join('\n\n--- project-doc ---\n\n');
}
