import { posix } from 'node:path';
import type { SandboxMode } from './types.ts';

/**
 * 简化沙箱策略。
 * 真实 DSH 会对接 bwrap、Landlock、Seatbelt、Windows ACL 等机制；
 * 教学版用路径和权限模式表达同一套边界：先规范化路径，再用相对路径判断
 * 是否仍在 workspaceRoot 内，避免 `/workspace-other/` 前缀相似和 `..` 穿越。
 * 注意：符号链接解析（realpath）与进程级隔离不在本教学版覆盖范围内。
 */
export class SandboxService {
  mode: SandboxMode;
  workspaceRoot: string;

  constructor(mode: SandboxMode = 'workspace-write', workspaceRoot = '/workspace') {
    this.mode = mode;
    this.workspaceRoot = posix.resolve(workspaceRoot);
  }

  private normalize(path: string): string {
    if (!path.startsWith('/')) {
      throw new Error(`非法路径：${path}`);
    }
    return posix.resolve(path);
  }

  private isInsideWorkspace(normalized: string): boolean {
    const relative = posix.relative(this.workspaceRoot, normalized);
    return relative === '' || (!relative.startsWith('..') && !posix.isAbsolute(relative));
  }

  assertRead(path: string): void {
    this.normalize(path);
  }

  assertWrite(path: string): void {
    const normalized = this.normalize(path);
    if (this.mode === 'read-only') {
      throw new Error(`read-only 模式禁止写入：${path}`);
    }
    if (this.mode === 'workspace-write' && !this.isInsideWorkspace(normalized)) {
      throw new Error(`workspace-write 模式只能写入 ${this.workspaceRoot}：${path}`);
    }
  }

  describe(): { mode: SandboxMode; workspaceRoot: string } {
    return { mode: this.mode, workspaceRoot: this.workspaceRoot };
  }
}
