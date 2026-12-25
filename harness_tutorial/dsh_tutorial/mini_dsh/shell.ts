import type { VirtualFS } from './fs.ts';

export interface ShellResult {
  stdout: string;
  stderr: string;
  exitCode: number;
}

export interface ShellExecutor {
  name: string;
  execute(command: string): Promise<ShellResult> | ShellResult;
}

/**
 * Shell 是独占型 seam：同一时间只有一个活跃 Provider。
 * Consumer 只依赖 ShellExecutor 契约，不关心命令在本地、沙箱还是远程执行。
 */
export class ShellService {
  private provider?: ShellExecutor;

  setProvider(provider: ShellExecutor): () => void {
    if (this.provider) throw new Error('Shell Provider 已存在，请先卸载旧 Provider');
    this.provider = provider;
    return () => {
      if (this.provider?.name === provider.name) this.provider = undefined;
    };
  }

  getProviderName(): string | undefined {
    return this.provider?.name;
  }

  async execute(command: string): Promise<ShellResult> {
    if (!this.provider) throw new Error('尚未注册 Shell Provider');
    return this.provider.execute(command);
  }
}

/** 基于虚拟 FS 的安全 Shell，不启动真实进程。 */
export class VirtualShellProvider implements ShellExecutor {
  name = 'virtual-shell';

  private readonly fs: VirtualFS;

  constructor(fs: VirtualFS) {
    this.fs = fs;
  }

  async execute(command: string): Promise<ShellResult> {
    const [binary, ...args] = command.split(' ');
    switch (binary) {
      case 'pwd':
        return { stdout: '/workspace', stderr: '', exitCode: 0 };
      case 'echo':
        return { stdout: args.join(' '), stderr: '', exitCode: 0 };
      case 'ls':
        return {
          stdout: this.fs.list(args[0] ?? '/workspace').map((file) => file.path).join('\n'),
          stderr: '',
          exitCode: 0,
        };
      case 'cat':
        try {
          return { stdout: this.fs.read(args[0]), stderr: '', exitCode: 0 };
        } catch (error) {
          return { stdout: '', stderr: (error as Error).message, exitCode: 1 };
        }
      default:
        return { stdout: '', stderr: `命令不存在：${binary}`, exitCode: 127 };
    }
  }
}

export class TerminalService {
  private sessions = new Map<string, string[]>();

  open(id: string): void {
    this.sessions.set(id, []);
  }

  write(id: string, line: string): void {
    const session = this.sessions.get(id);
    if (!session) throw new Error(`终端不存在：${id}`);
    session.push(line);
  }

  read(id: string): string[] {
    return this.sessions.get(id) ?? [];
  }
}
