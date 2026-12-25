// 执行环境：虚拟文件系统、编辑/补丁、假 LSP、Shell、PTY、worktree。
// 全部在内存里完成，保证教学案例离线、可重复、不碰真实磁盘。
import { normalizePath } from './util.ts';

export class VirtualFS {
  files = new Map<string, string>();
  cwd = '/project';

  constructor(initial: Record<string, string> = {}) {
    for (const [path, content] of Object.entries(initial)) this.files.set(normalizePath(path), content);
  }

  resolve(path: string, cwd = this.cwd): string {
    if (path.startsWith('/')) return normalizePath(path);
    return normalizePath(`${cwd}/${path}`);
  }

  read(path: string, cwd = this.cwd): string {
    const resolved = this.resolve(path, cwd);
    const content = this.files.get(resolved);
    if (content === undefined) throw Object.assign(new Error(`文件不存在：${resolved}`), { code: 'enoent' });
    return content;
  }

  write(path: string, content: string, cwd = this.cwd): string {
    const resolved = this.resolve(path, cwd);
    this.files.set(resolved, content);
    return resolved;
  }

  exists(path: string, cwd = this.cwd): boolean {
    return this.files.has(this.resolve(path, cwd));
  }

  remove(path: string, cwd = this.cwd): void {
    this.files.delete(this.resolve(path, cwd));
  }

  list(dir = this.cwd): string[] {
    const prefix = normalizePath(dir).replace(/\/$/, '') + '/';
    return [...this.files.keys()].filter((path) => path.startsWith(prefix)).sort();
  }

  snapshot(): Record<string, string> {
    return Object.fromEntries(this.files);
  }
}

export interface EditResult {
  ok: boolean;
  path?: string;
  replacements?: number;
  error?: string;
}

// edit：精确文本替换。多处匹配且未声明 replaceAll 时拒绝写入（真实 opencode 行为）。
export function applyEdit(fs: VirtualFS, path: string, oldString: string, newString: string, replaceAll = false): EditResult {
  const resolved = fs.resolve(path);
  let content: string;
  try {
    content = fs.read(resolved);
  } catch (error: any) {
    return { ok: false, error: error.message };
  }
  const occurrences = content.split(oldString).length - 1;
  if (occurrences === 0) return { ok: false, error: 'oldString 未在文件中出现' };
  if (occurrences > 1 && !replaceAll) return { ok: false, error: `oldString 匹配到 ${occurrences} 处，需要更多上下文或 replaceAll` };
  const updated = replaceAll ? content.split(oldString).join(newString) : content.replace(oldString, newString);
  fs.write(resolved, updated);
  return { ok: true, path: resolved, replacements: replaceAll ? occurrences : 1 };
}

export interface PatchHunk {
  file: string;
  op: 'add' | 'update' | 'delete';
  lines: string[];
}

// 简化的补丁语法：*** Add File / *** Update File / *** Delete File / *** End Patch
export function parsePatch(patch: string): PatchHunk[] {
  const hunks: PatchHunk[] = [];
  let current: PatchHunk | undefined;
  for (const line of patch.split('\n')) {
    if (line.startsWith('*** Add File: ')) {
      current = { file: line.slice('*** Add File: '.length).trim(), op: 'add', lines: [] };
      hunks.push(current);
    } else if (line.startsWith('*** Update File: ')) {
      current = { file: line.slice('*** Update File: '.length).trim(), op: 'update', lines: [] };
      hunks.push(current);
    } else if (line.startsWith('*** Delete File: ')) {
      current = { file: line.slice('*** Delete File: '.length).trim(), op: 'delete', lines: [] };
      hunks.push(current);
    } else if (line.startsWith('*** End Patch')) {
      current = undefined;
    } else if (current) {
      current.lines.push(line);
    }
  }
  return hunks;
}

export function applyPatch(fs: VirtualFS, patch: string): { ok: boolean; changed: string[]; error?: string } {
  const hunks = parsePatch(patch);
  if (!hunks.length) return { ok: false, changed: [], error: '补丁为空' };
  const changed: string[] = [];
  for (const hunk of hunks) {
    const resolved = fs.resolve(hunk.file);
    if (hunk.op === 'add') {
      const content = hunk.lines.filter((line) => line.startsWith('+')).map((line) => line.slice(1)).join('\n');
      fs.write(resolved, content);
    } else if (hunk.op === 'delete') {
      if (!fs.exists(resolved)) return { ok: false, changed, error: `文件不存在：${resolved}` };
      fs.remove(resolved);
    } else {
      let content = fs.read(resolved);
      const minus = hunk.lines.filter((line) => line.startsWith('-')).map((line) => line.slice(1));
      const plus = hunk.lines.filter((line) => line.startsWith('+')).map((line) => line.slice(1));
      for (let i = 0; i < Math.max(minus.length, plus.length); i += 1) {
        const from = minus[i] ?? '';
        const to = plus[i] ?? '';
        if (from && !content.includes(from)) return { ok: false, changed, error: `补丁上下文未找到：${from}` };
        if (from) content = content.replace(from, to);
        else content += `\n${to}`;
      }
      fs.write(resolved, content);
    }
    changed.push(resolved);
  }
  return { ok: true, changed };
}

export interface LspRule {
  test: (path: string, content: string) => boolean;
  message: string;
  severity: 'error' | 'warning';
}

export interface Diagnostic {
  path: string;
  severity: 'error' | 'warning';
  message: string;
}

// 假 LSP：真实实现把语言服务器诊断回灌给模型，这里用规则表模拟同一位置。
export class FakeLsp {
  rules: LspRule[];
  constructor(rules: LspRule[] = []) {
    this.rules = rules;
  }
  diagnose(fs: VirtualFS, path?: string): Diagnostic[] {
    const out: Diagnostic[] = [];
    for (const [file, content] of fs.files) {
      if (path && fs.resolve(path) !== file) continue;
      for (const rule of this.rules) {
        if (rule.test(file, content)) out.push({ path: file, severity: rule.severity, message: rule.message });
      }
    }
    return out;
  }
}

export interface ShellRequest {
  command: string;
  cwd: string;
  timeoutMs?: number;
  shell?: string;
  env?: Record<string, string>;
}

export interface ShellResult {
  stdout: string;
  stderr: string;
  exitCode: number;
  timedOut?: boolean;
}

export type ShellExecutor = (request: ShellRequest) => ShellResult | Promise<ShellResult>;

// 虚拟 Shell：只理解几条安全命令，完全运行在内存里。
export function createVirtualExecutor(fs: VirtualFS, extra: Record<string, (request: ShellRequest) => ShellResult | Promise<ShellResult>> = {}): ShellExecutor {
  return async (request: ShellRequest): Promise<ShellResult> => {
    const [command, ...args] = request.command.trim().split(/\s+/);
    if (extra[request.command]) return extra[request.command](request);
    if (command === 'pwd') return { stdout: `${request.cwd}\n`, stderr: '', exitCode: 0 };
    if (command === 'echo') return { stdout: `${args.join(' ')}\n`, stderr: '', exitCode: 0 };
    if (command === 'ls') {
      const dir = args[0] ? fs.resolve(args[0], request.cwd) : request.cwd;
      return { stdout: `${fs.list(dir).map((path) => path.split('/').pop()).join('\n')}\n`, stderr: '', exitCode: 0 };
    }
    if (command === 'cat') {
      try {
        return { stdout: fs.read(args[0], request.cwd), stderr: '', exitCode: 0 };
      } catch (error: any) {
        return { stdout: '', stderr: `${error.message}\n`, exitCode: 1 };
      }
    }
    if (command === 'sleep') {
      const ms = Number(args[0] ?? 0);
      await new Promise((resolve) => setTimeout(resolve, ms));
      return { stdout: '', stderr: '', exitCode: 0 };
    }
    return { stdout: '', stderr: `command not found: ${command}\n`, exitCode: 127 };
  };
}

export class ShellService {
  executor: ShellExecutor;
  constructor(executor: ShellExecutor) {
    this.executor = executor;
  }
  setExecutor(executor: ShellExecutor): void {
    this.executor = executor;
  }
  async run(request: ShellRequest): Promise<ShellResult> {
    const timeoutMs = request.timeoutMs ?? 10000;
    let timer: any;
    const timeout = new Promise<ShellResult>((resolve) => {
      timer = setTimeout(() => resolve({ stdout: '', stderr: `timeout after ${timeoutMs}ms\n`, exitCode: 124, timedOut: true }), timeoutMs);
    });
    try {
      return await Promise.race([Promise.resolve(this.executor(request)), timeout]);
    } finally {
      clearTimeout(timer);
    }
  }
}

// 模拟 PTY：逐行输入、保留历史，供教学观察“终端会话”和一次性命令的区别。
export class PtySession {
  fs: VirtualFS;
  cwd: string;
  buffer: string[] = [];
  constructor(fs: VirtualFS, cwd = fs.cwd) {
    this.fs = fs;
    this.cwd = cwd;
  }
  async write(line: string): Promise<string> {
    this.buffer.push(`$ ${line}`);
    const trimmed = line.trim();
    if (trimmed === 'pwd') this.buffer.push(this.cwd);
    else if (trimmed.startsWith('echo ')) this.buffer.push(trimmed.slice(5));
    else if (trimmed === 'ls') this.buffer.push(this.fs.list(this.cwd).map((path) => path.split('/').pop()).join('\n'));
    else if (trimmed.startsWith('cat ')) {
      try {
        this.buffer.push(this.fs.read(trimmed.slice(4), this.cwd));
      } catch (error: any) {
        this.buffer.push(error.message);
      }
    } else this.buffer.push(`sh: ${trimmed}: not found`);
    return this.buffer.slice(-2).join('\n');
  }
  transcript(): string {
    return this.buffer.join('\n');
  }
}

export class WorktreeService {
  fs: VirtualFS;
  worktrees = new Map<string, string>();
  constructor(fs: VirtualFS) {
    this.fs = fs;
  }
  create(name: string, from = '/project'): { name: string; path: string; files: number } {
    const target = `/worktrees/${name}`;
    let files = 0;
    for (const [path, content] of [...this.fs.files]) {
      if (path.startsWith(`${from}/`)) {
        this.fs.files.set(`${target}/${path.slice(from.length + 1)}`, content);
        files += 1;
      }
    }
    this.worktrees.set(name, target);
    return { name, path: target, files };
  }
  list(): { name: string; path: string }[] {
    return [...this.worktrees].map(([name, path]) => ({ name, path }));
  }
  remove(name: string): boolean {
    const target = this.worktrees.get(name);
    if (!target) return false;
    for (const path of [...this.fs.files.keys()]) {
      if (path.startsWith(`${target}/`)) this.fs.files.delete(path);
    }
    this.worktrees.delete(name);
    return true;
  }
}