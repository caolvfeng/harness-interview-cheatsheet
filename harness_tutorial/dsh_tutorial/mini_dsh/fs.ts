import type { SandboxService } from './sandbox.ts';

export interface FileRecord {
  path: string;
  content: string;
  modifiedAt: string;
}

/**
 * 虚拟文件系统。
 * 所有写入先经过 SandboxService，因此替换沙箱策略即可改变 FS、Shell、编辑器的边界。
 */
export class VirtualFS {
  private files = new Map<string, FileRecord>();
  private readonly sandbox: SandboxService;

  constructor(
    sandbox: SandboxService,
    initial: Record<string, string> = {},
  ) {
    this.sandbox = sandbox;
    for (const [path, content] of Object.entries(initial)) {
      this.files.set(path, {
        path,
        content,
        modifiedAt: '2026-12-23T00:00:00.000Z',
      });
    }
  }

  read(path: string): string {
    this.sandbox.assertRead(path);
    const file = this.files.get(path);
    if (!file) throw new Error(`文件不存在：${path}`);
    return file.content;
  }

  write(path: string, content: string): FileRecord {
    this.sandbox.assertWrite(path);
    const record: FileRecord = {
      path,
      content,
      modifiedAt: '2026-12-23T00:00:00.000Z',
    };
    this.files.set(path, record);
    return record;
  }

  delete(path: string): void {
    this.sandbox.assertWrite(path);
    this.files.delete(path);
  }

  exists(path: string): boolean {
    return this.files.has(path);
  }

  list(prefix = '/'): FileRecord[] {
    return [...this.files.values()].filter((file) => file.path.startsWith(prefix));
  }
}
