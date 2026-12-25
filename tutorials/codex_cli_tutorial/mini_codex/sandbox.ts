// 沙箱策略：把「能读哪里、能写哪里、能不能联网」抽象成一份策略，再按平台渲染出
// 对应的后端规则描述。对应真实 codex：
//   - codex-rs/sandboxing/src/manager.rs（SandboxManager / SandboxExecRequest / 平台后端选择）
//   - codex-rs/sandboxing/src/seatbelt.rs（macOS Seatbelt S-表达式策略）
//   - codex-rs/sandboxing/src/bwrap.rs（Linux bubblewrap bind mount argv）
//   - codex-rs/sandboxing/src/linux.rs（Legacy Landlock 兼容模式）
//   - codex-rs/sandboxing/src/windows.rs（Windows Restricted Token / AppContainer）
// 教学版不启动真实进程，只做「路径前缀判定 + 规则文本渲染」，行为可离线、可快照。

import type { SandboxMode } from './approval_types.ts';
import { isWithin } from './workspace.ts';

export type NetworkAccess = 'none' | 'restricted' | 'full';

export interface SandboxPolicy {
  mode: SandboxMode;
  // 允许写入的根路径（绝对路径，已折叠 .. 与重复斜杠）。
  writableRoots: string[];
  networkAccess: NetworkAccess;
  // danger-full-access 下写不受限：用允许全部标志表达，同时 writableRoots 置 ['/'] 留作双保险。
  allowedAll?: boolean;
}

// 归一化绝对路径：与 VirtualFS.normalize 同一套折叠规则，保证前缀判定前路径形态一致。
function normalizeAbs(path: string): string {
  const parts: string[] = [];
  for (const piece of path.replace(/\\/g, '/').split('/')) {
    if (!piece || piece === '.') continue;
    if (piece === '..') parts.pop();
    else parts.push(piece);
  }
  return '/' + parts.join('/');
}

// 把三档沙箱模式展开成策略：
//   read-only          只读：无可写根，断网
//   workspace-write    只能写工作区和临时目录，网络受限（走代理白名单）
//   danger-full-access 不设沙箱：全盘可写，网络全通
export function sandboxPolicyFor(mode: SandboxMode, cwd: string, writableRoots?: string[]): SandboxPolicy {
  if (mode === 'read-only') {
    return { mode, writableRoots: [], networkAccess: 'none' };
  }
  if (mode === 'danger-full-access') {
    // 教学表达：allowedAll=true 表示写判定直接放行；writableRoots=['/'] 是等价的路径形态。
    return { mode, writableRoots: ['/'], networkAccess: 'full', allowedAll: true };
  }
  const roots = writableRoots ?? [normalizeAbs(cwd), '/tmp'];
  return { mode, writableRoots: roots.map(normalizeAbs), networkAccess: 'restricted' };
}

function matchesAnyRoot(path: string, roots: string[]): boolean {
  return roots.some((root) => isWithin(path, root));
}

// 写入判定：只读模式拒绝一切写；其余模式按可写根前缀匹配，路径中的 .. 已在归一化阶段折叠。
export function checkWrite(policy: SandboxPolicy, absPath: string): { allowed: boolean; reason?: string } {
  const target = normalizeAbs(absPath);
  if (policy.allowedAll) return { allowed: true };
  if (policy.mode === 'read-only') {
    return { allowed: false, reason: `read-only sandbox denies writes: ${target}` };
  }
  if (matchesAnyRoot(target, policy.writableRoots)) return { allowed: true };
  return { allowed: false, reason: `path outside writable roots: ${target}` };
}

// 读取判定：沙箱内默认允许读取系统目录与可写根内文件；全盘放开模式不做限制。
export function checkRead(policy: SandboxPolicy, absPath: string): { allowed: boolean; reason?: string } {
  const target = normalizeAbs(absPath);
  if (policy.allowedAll) return { allowed: true };
  const systemRoots = ['/etc', '/usr', '/bin', '/lib', '/tmp', '/proc'];
  if (matchesAnyRoot(target, policy.writableRoots) || matchesAnyRoot(target, systemRoots)) return { allowed: true };
  return { allowed: false, reason: `path outside readable roots: ${target}` };
}

export interface PlatformProfile {
  platform: string;
  mechanism: string;
  rules: string[];
}

// 按平台渲染后端规则描述。真实后端这里产出的是可执行的策略文件或 argv；
// 教学版保留等价的规则文本，便于观察「同一策略在三平台上差异在哪」。
export function renderPlatformProfile(
  policy: SandboxPolicy,
  cwd: string,
  platform: 'macos' | 'linux' | 'windows',
): PlatformProfile {
  if (platform === 'macos') return renderMacos(policy, cwd);
  if (platform === 'linux') return renderLinux(policy, cwd);
  return renderWindows(policy, cwd);
}

function renderMacos(policy: SandboxPolicy, cwd: string): PlatformProfile {
  const rules: string[] = ['(deny default)'];
  // 只读权限：所有后端都先放开读取，写权限按可写根逐条生成。
  rules.push('(allow file-read*)');
  if (policy.allowedAll) {
    rules.push('(allow file-write*)');
    rules.push('(allow network-outbound)');
  } else if (policy.writableRoots.length > 0) {
    for (const root of policy.writableRoots) {
      rules.push(`(allow file-write* (subpath "${root}"))`);
    }
    if (policy.networkAccess === 'none') rules.push('(deny network-outbound)');
  } else {
    // read-only：显式不生成 file-write 允许项，并拒绝出站网络。
    rules.push('(deny file-write*)');
    rules.push('(deny network-outbound)');
  }
  rules.push(`; cwd = ${normalizeAbs(cwd)}`);
  return { platform: 'macos', mechanism: 'seatbelt (SBPL)', rules };
}

function renderLinux(policy: SandboxPolicy, cwd: string): PlatformProfile {
  const cwdNorm = normalizeAbs(cwd);
  const argv: string[] = ['bwrap', '--ro-bind', '/', '/', '--dev', '/dev'];
  if (policy.allowedAll) {
    argv.push('--die-with-parent');
  } else if (policy.writableRoots.length > 0) {
    // 工作区与临时目录以可写 bind mount 挂入；其余目录保持只读 bind。
    for (const root of policy.writableRoots) {
      argv.push('--bind', root, root);
    }
  } else {
    argv.push('--unsetenv', 'http_proxy', '--unsetenv', 'https_proxy');
  }
  const rules = [
    `argv: ${argv.join(' ')}`,
    `cwd: ${cwdNorm}`,
    policy.allowedAll ? 'landlock: no write restriction' : 'landlock: deny write outside writable roots',
    policy.networkAccess === 'none' ? 'network: namespace isolated, no outbound' : 'network: routed through managed proxy',
  ];
  return { platform: 'linux', mechanism: 'bubblewrap + landlock', rules };
}

function renderWindows(policy: SandboxPolicy, _cwd: string): PlatformProfile {
  const rules: string[] = [];
  if (policy.allowedAll) {
    rules.push('restricted token: none; process runs as normal user');
    rules.push('AppContainer: disabled; ACLs grant full access');
  } else {
    rules.push('restricted token: drop privileges, remove unnecessary groups and privileges');
    rules.push('AppContainer: enable low-integrity sandbox container');
    rules.push(`ACL: deny write on paths outside writable roots: ${policy.writableRoots.join(', ')}`);
  }
  rules.push(policy.networkAccess === 'none' ? 'network: block outbound TCP/UDP' : 'network: allow managed proxy endpoints only');
  return { platform: 'windows', mechanism: 'restricted token + AppContainer', rules };
}

// 三平台摘要：上层环境上下文只展示「用了哪种机制」，规则明细按需渲染。
export function platformSummaries(policy: SandboxPolicy, cwd: string): Array<{ platform: string; mechanism: string }> {
  return (['macos', 'linux', 'windows'] as const).map((platform) => {
    const profile = renderPlatformProfile(policy, cwd, platform);
    return { platform: profile.platform, mechanism: profile.mechanism };
  });
}
