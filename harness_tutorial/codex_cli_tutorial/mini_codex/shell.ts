// Unified Exec：教学版虚拟 shell。内置一批确定性命令，不启动真实进程、不读真实时钟/网络。
// 对应真实 codex：
//   - codex-rs/core/src/unified_exec/process_manager.rs（一次性/持久会话与进程管理）
//   - codex-rs/core/src/unified_exec/process.rs（进程状态、输出缓冲、取消）
//   - codex-rs/core/src/unified_exec/output.rs（头尾保留的输出截断）
//   - codex-rs/core/src/exec.rs（超时退出码 124、输出上限、会话隔离）
//   - codex-rs/core/src/tools/handlers/unified_exec.rs（工具层 exec_command 处理器）

import type { VirtualFS } from './workspace.ts';
import type { NetworkProxy } from './network.ts';
import type { ToolHandler } from './tools.ts';
import { truncateMiddle } from './util.ts';

export interface ShellResult {
  command: string;
  cwd: string;
  output: string;
  exitCode: number;
  durationMs: number;
  timedOut: boolean;
  truncated: boolean;
  sessionId?: string;
}

export interface ShellOptions {
  fs: VirtualFS;
  cwd?: string;
  timeoutMs?: number;
  maxOutputChars?: number;
  checkWrite?: (absPath: string) => { allowed: boolean; reason?: string };
  network?: NetworkProxy;
  handlers?: Record<string, (args: string[], state: { fs: VirtualFS; cwd: string }) => { output: string; exitCode?: number }>;
}

interface SessionState {
  id: string;
  cwd: string;
  commands: string[];
}

interface BuiltinState {
  fs: VirtualFS;
  cwd: string;
  checkWrite?: ShellOptions['checkWrite'];
  network?: NetworkProxy;
  handlers?: ShellOptions['handlers'];
}

// 按 ; && || 拆复合命令；教学版不区分 || 的短路语义，统一按顺序执行、&& 遇失败即停。
function splitCompound(line: string): string[] {
  return line.split(/\s*(?:&&|\|\||;)\s*/).map((part) => part.trim()).filter(Boolean);
}

// 简单词法：单/双引号内允许空格。
function tokenize(segment: string): string[] {
  const tokens: string[] = [];
  let current = '';
  let quote: string | undefined;
  for (let index = 0; index < segment.length; index += 1) {
    const char = segment[index];
    if (quote) {
      if (char === quote) quote = undefined;
      else current += char;
      continue;
    }
    if (char === '"' || char === "'") {
      quote = char;
      continue;
    }
    if (/\s/.test(char)) {
      if (current) {
        tokens.push(current);
        current = '';
      }
      continue;
    }
    current += char;
  }
  if (current) tokens.push(current);
  return tokens;
}

export class VirtualShell {
  readonly sessions: Map<string, { id: string; cwd: string; commands: string[] }> = new Map();
  private readonly options: ShellOptions;
  private readonly defaultCwd: string;

  constructor(options: ShellOptions) {
    this.options = options;
    this.defaultCwd = options.cwd ?? '/workspace';
  }

  private sessionFor(sessionId?: string, cwd?: string): SessionState {
    if (!sessionId) {
      return { id: '', cwd: cwd ?? this.defaultCwd, commands: [] };
    }
    let session = this.sessions.get(sessionId);
    if (!session) {
      session = { id: sessionId, cwd: cwd ?? this.defaultCwd, commands: [] };
      this.sessions.set(sessionId, session);
    } else if (cwd) {
      session.cwd = cwd;
    }
    return session;
  }

  async run(command: string, opts?: { cwd?: string; timeoutMs?: number; sessionId?: string }): Promise<ShellResult> {
    const session = this.sessionFor(opts?.sessionId, opts?.cwd);
    const timeoutMs = opts?.timeoutMs ?? this.options.timeoutMs ?? 1000;
    const maxOutputChars = this.options.maxOutputChars ?? 4000;
    const state: BuiltinState = {
      fs: this.options.fs,
      cwd: session.cwd,
      checkWrite: this.options.checkWrite,
      network: this.options.network,
      handlers: this.options.handlers,
    };

    const segments = splitCompound(command);
    let output = '';
    let exitCode = 0;
    let durationMs = 0;
    let timedOut = false;
    let truncated = false;

    for (const segment of segments) {
      const tokens = tokenize(segment);
      if (tokens.length === 0) continue;
      durationMs += 10; // 确定性阶梯耗时：不用真实计时，快照才稳定。
      const step = this.execSegment(tokens, state, timeoutMs);
      output += (output ? '\n' : '') + step.output;
      exitCode = step.exitCode;
      timedOut = step.timedOut;
      if (step.timedOut) durationMs = timeoutMs;
      if (step.exitCode !== 0 && segments.length > 1) break; // && 短路：后续段不再执行
    }

    session.commands.push(command);
    session.cwd = state.cwd;

    if (output.length > maxOutputChars) {
      output = truncateMiddle(output, maxOutputChars);
      truncated = true;
    }

    const result: ShellResult = {
      command,
      cwd: state.cwd,
      output,
      exitCode,
      durationMs,
      timedOut,
      truncated,
    };
    if (session.id) result.sessionId = session.id;
    return result;
  }

  close(sessionId: string): void {
    this.sessions.delete(sessionId);
  }

  // 单段命令执行，返回输出与退出码。
  private execSegment(
    tokens: string[],
    state: BuiltinState,
    timeoutMs: number,
  ): { output: string; exitCode: number; timedOut: boolean } {
    const [cmd, ...rest] = tokens;

    // 自定义处理器优先：注册表注入的命令可以覆盖内置命令。
    const custom = state.handlers?.[cmd];
    if (custom) {
      const result = custom(rest, state);
      return { output: result.output, exitCode: result.exitCode ?? 0, timedOut: false };
    }

    switch (cmd) {
      case 'pwd':
        return { output: state.cwd, exitCode: 0, timedOut: false };

      case 'cd': {
        const target = state.fs.resolve(rest[0] ?? '', state.cwd);
        state.cwd = target;
        return { output: '', exitCode: 0, timedOut: false };
      }

      case 'ls': {
        const dir = rest[0] ?? '.';
        const files = state.fs.list(dir, state.cwd);
        return { output: files.map((file) => file.replace(/^\//, '')).join('\n'), exitCode: 0, timedOut: false };
      }

      case 'cat': {
        const target = state.fs.resolve(rest[0] ?? '', state.cwd);
        if (!state.fs.exists(target)) return { output: `cat: ${rest[0]}: No such file or directory`, exitCode: 1, timedOut: false };
        return { output: state.fs.read(target), exitCode: 0, timedOut: false };
      }

      case 'echo':
        return this.execEcho(rest, state);

      case 'mkdir': {
        const target = state.fs.resolve(rest.find((entry) => !entry.startsWith('-')) ?? '', state.cwd);
        const gate = state.checkWrite?.(target);
        if (gate && !gate.allowed) return { output: `sandbox denied write: ${gate.reason ?? target}`, exitCode: 1, timedOut: false };
        return { output: '', exitCode: 0, timedOut: false };
      }

      case 'touch': {
        const target = state.fs.resolve(rest[0] ?? '', state.cwd);
        const gate = state.checkWrite?.(target);
        if (gate && !gate.allowed) return { output: `sandbox denied write: ${gate.reason ?? target}`, exitCode: 1, timedOut: false };
        if (!state.fs.exists(target)) state.fs.write(target, '');
        return { output: '', exitCode: 0, timedOut: false };
      }

      case 'rm': {
        const args = rest.filter((entry) => !entry.startsWith('-'));
        const target = state.fs.resolve(args[0] ?? '', state.cwd);
        const gate = state.checkWrite?.(target);
        if (gate && !gate.allowed) return { output: `sandbox denied write: ${gate.reason ?? target}`, exitCode: 1, timedOut: false };
        state.fs.remove(target);
        return { output: '', exitCode: 0, timedOut: false };
      }

      case 'grep': {
        const pattern = new RegExp(rest[0] ?? '');
        const target = state.fs.resolve(rest[1] ?? '', state.cwd);
        if (!state.fs.exists(target)) return { output: `grep: ${rest[1]}: No such file`, exitCode: 1, timedOut: false };
        const matched = state.fs.read(target).split('\n').filter((line) => pattern.test(line));
        return { output: matched.join('\n'), exitCode: matched.length === 0 ? 1 : 0, timedOut: false };
      }

      case 'wc': {
        const target = state.fs.resolve(rest[0] ?? '', state.cwd);
        if (!state.fs.exists(target)) return { output: `wc: ${rest[0]}: No such file`, exitCode: 1, timedOut: false };
        const text = state.fs.read(target);
        const lines = text.split('\n').filter((line) => line !== '').length;
        const words = text.split(/\s+/).filter(Boolean).length;
        return { output: `${lines} ${words} ${rest[0]}`, exitCode: 0, timedOut: false };
      }

      case 'sleep': {
        const seconds = Number(rest[0] ?? '0');
        if (Number.isFinite(seconds) && seconds * 1000 > timeoutMs) {
          // 真实实现在这里等待子进程退出；教学版直接按超时返回，退出码沿用 Unix timeout 惯例 124。
          return { output: '', exitCode: 124, timedOut: true };
        }
        return { output: '', exitCode: 0, timedOut: false };
      }

      case 'curl': {
        const url = rest[0] ?? '';
        const host = url.replace(/^[a-zA-Z]+:\/\//, '').split('/')[0];
        const decision = state.network?.request(host);
        if (decision && !decision.allowed) {
          return { output: `network blocked: ${host}`, exitCode: 7, timedOut: false };
        }
        return { output: `fetched ${host} (200)`, exitCode: 0, timedOut: false };
      }

      default:
        return { output: `command not found: ${cmd}`, exitCode: 1, timedOut: false };
    }
  }

  // echo：支持 > 与 >> 重定向；写文件必须过 checkWrite，被拒则退出码 1。
  private execEcho(rest: string[], state: BuiltinState): { output: string; exitCode: number; timedOut: boolean } {
    let redirect: '>' | '>>' | undefined;
    let target: string | undefined;
    const plain: string[] = [];
    for (let index = 0; index < rest.length; index += 1) {
      if (rest[index] === '>' || rest[index] === '>>') {
        redirect = rest[index] as '>' | '>>';
        target = rest[index + 1];
        break;
      }
      plain.push(rest[index]);
    }
    const text = plain.join(' ');
    if (!redirect || !target) return { output: text, exitCode: 0, timedOut: false };

    const absPath = state.fs.resolve(target, state.cwd);
    const gate = state.checkWrite?.(absPath);
    if (gate && !gate.allowed) {
      return { output: `sandbox denied write: ${gate.reason ?? absPath}`, exitCode: 1, timedOut: false };
    }
    const existing = redirect === '>>' && state.fs.exists(absPath) ? state.fs.read(absPath) : '';
    state.fs.write(absPath, existing + (existing ? '\n' : '') + text);
    return { output: '', exitCode: 0, timedOut: false };
  }
}

// 把 VirtualShell 包成内核工具处理器：发射 begin/end 事件，回传 command_execution item。
export function createShellHandler(shell: VirtualShell): ToolHandler {
  return async (args, ctx) => {
    const command = typeof args.command === 'string' ? args.command : '';
    const workdir = typeof args.workdir === 'string' ? args.workdir : undefined;
    const timeoutMs = typeof args.timeout_ms === 'number' ? args.timeout_ms : undefined;
    const sessionId = typeof args.session_id === 'string' ? args.session_id : undefined;

    ctx.emit('exec_command_begin', { callId: ctx.callId, command, cwd: workdir ?? ctx.cwd });
    const result = await shell.run(command, { cwd: workdir, timeoutMs, sessionId });
    ctx.emit('exec_command_end', {
      callId: ctx.callId,
      command,
      exitCode: result.exitCode,
      timedOut: result.timedOut,
      durationMs: result.durationMs,
    });

    return {
      success: result.exitCode === 0,
      output: result.output,
      itemType: 'command_execution',
      item: {
        command: result.command,
        cwd: result.cwd,
        exitCode: result.exitCode,
        durationMs: result.durationMs,
        timedOut: result.timedOut,
      },
    };
  };
}
