// 虚拟工作区：所有工具（shell、apply_patch、read）都只操作这份内存文件系统，
// 因此案例完全离线、可重放、可断言「写到了哪里」。对应真实 codex 里的真实磁盘 +
// codex-rs/sandboxing 对写入路径的约束（教学版把约束做成路径前缀检查）。

export class VirtualFS {
  files: Record<string, string> = {};

  constructor(initial: Record<string, string> = {}) {
    for (const [path, content] of Object.entries(initial)) {
      this.files[VirtualFS.normalize(path, '/')] = content;
    }
  }

  // 把相对路径按 cwd 解析，并折叠 . / .. 与重复斜杠：'/workspace/./a/../b.txt' → '/workspace/b.txt'。
  static normalize(path: string, cwd = '/'): string {
    const raw = path.startsWith('/') ? path : `${cwd.replace(/\/$/, '')}/${path}`;
    const parts: string[] = [];
    for (const piece of raw.split('/')) {
      if (!piece || piece === '.') continue;
      if (piece === '..') parts.pop();
      else parts.push(piece);
    }
    return '/' + parts.join('/');
  }

  resolve(path: string, cwd = '/'): string {
    return VirtualFS.normalize(path, cwd);
  }

  exists(path: string, cwd = '/'): boolean {
    return Object.prototype.hasOwnProperty.call(this.files, VirtualFS.normalize(path, cwd));
  }

  read(path: string, cwd = '/'): string {
    const full = VirtualFS.normalize(path, cwd);
    if (!this.exists(full)) throw new Error(`file not found: ${full}`);
    return this.files[full];
  }

  write(path: string, content: string, cwd = '/'): string {
    const full = VirtualFS.normalize(path, cwd);
    this.files[full] = content;
    return full;
  }

  remove(path: string, cwd = '/'): string {
    const full = VirtualFS.normalize(path, cwd);
    delete this.files[full];
    return full;
  }

  // 列出某个目录下（递归）的文件，按字典序返回，方便写快照。
  list(dir = '/', cwd = '/'): string[] {
    const base = VirtualFS.normalize(dir, cwd).replace(/\/$/, '');
    return Object.keys(this.files)
      .filter((path) => base === '/' || path === base || path.startsWith(base + '/'))
      .sort();
  }

  snapshot(): Record<string, string> {
    const sorted: Record<string, string> = {};
    for (const path of Object.keys(this.files).sort()) sorted[path] = this.files[path];
    return sorted;
  }
}

// 判断 target 是否落在哪条根路径之内（沙箱的「可写根」判断就靠它）。
export function isWithin(target: string, root: string): boolean {
  const normalizedRoot = root.replace(/\/$/, '');
  return target === normalizedRoot || target.startsWith(normalizedRoot + '/');
}