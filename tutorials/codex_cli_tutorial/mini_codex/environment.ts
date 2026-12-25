// 环境上下文：把「当前线程跑在哪个目录、用什么 shell、审批策略、沙箱与网络权限」
// 打包成一段模型可读的指令片段。
// 对应真实 codex：
//   - codex-rs/core/src/context/environment_context.rs:185（<filesystem> 块）、:472（<network> 块）
//   - codex-rs/core/src/environment_selection.rs（TurnEnvironmentSelection：cwd / sandbox / approvalPolicy）

import type { Thread } from './thread.ts';

// 教学版环境字段集合；真实实现还包含权限档案、文件系统条目、域名白名单等，
// 这里只保留 Harness 面试时最常被问到的六个字段。
export interface EnvironmentContext {
  cwd: string;
  shell: string;
  approvalPolicy: string;
  sandbox: string;
  networkAccess: 'none' | 'restricted' | 'full';
  writableRoots: string[];
}

// 由线程状态推导环境上下文；extras 允许调用方覆盖任意字段（测试与演示用）。
export function buildEnvironmentContext(thread: Thread, extras?: Partial<EnvironmentContext>): EnvironmentContext {
  const sandbox = extras?.sandbox ?? thread.sandbox;
  const env: EnvironmentContext = {
    cwd: thread.cwd,
    shell: extras?.shell ?? 'bash',
    approvalPolicy: thread.approvalPolicy,
    sandbox,
    // 网络访问与沙箱档位联动：只读 → 无网络；工作区可写 → 受限网络；全开 → 全网络。
    networkAccess: sandbox === 'read-only' ? 'none' : sandbox === 'danger-full-access' ? 'full' : 'restricted',
    writableRoots: extras?.writableRoots ?? [thread.cwd],
  };
  return { ...env, ...(extras ?? {}) };
}

// 把环境上下文渲染成 XML 风格的块，模型在系统指令里读到的就是这种结构化文本。
// 对应 environment_context.rs 里 render() 组装 <filesystem>/<network> 的思路。
export function formatEnvironmentContext(env: EnvironmentContext): string {
  const roots = env.writableRoots.map((root) => `  <root>${root}</root>`).join('\n');
  return [
    '<environment_context>',
    `  <cwd>${env.cwd}</cwd>`,
    `  <shell>${env.shell}</shell>`,
    `  <approval_policy>${env.approvalPolicy}</approval_policy>`,
    `  <sandbox>${env.sandbox}</sandbox>`,
    `  <network_access>${env.networkAccess}</network_access>`,
    '  <writable_roots>',
    roots,
    '  </writable_roots>',
    '</environment_context>',
  ].join('\n');
}

// 对比前后两份环境上下文，逐字段列出差异。
// 输出形如 "sandbox: workspace-write -> read-only"，供指令增量检测与事件审计使用。
export function compareEnvironment(prev: EnvironmentContext, next: EnvironmentContext): { changed: boolean; changes: string[] } {
  const changes: string[] = [];
  const scalarFields: Array<keyof Omit<EnvironmentContext, 'writableRoots'>> = [
    'cwd',
    'shell',
    'approvalPolicy',
    'sandbox',
    'networkAccess',
  ];
  for (const field of scalarFields) {
    if (prev[field] !== next[field]) {
      changes.push(`${field}: ${prev[field]} -> ${next[field]}`);
    }
  }
  const prevRoots = [...prev.writableRoots].sort().join(',');
  const nextRoots = [...next.writableRoots].sort().join(',');
  if (prevRoots !== nextRoots) {
    changes.push(`writableRoots: [${prevRoots}] -> [${nextRoots}]`);
  }
  return { changed: changes.length > 0, changes };
}
