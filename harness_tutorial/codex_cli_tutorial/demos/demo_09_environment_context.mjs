// 第 9 章：环境上下文——cwd/shell/审批策略/沙箱/网络权限的模型可读摘要与差异对比
import { resetIdCounter, ThreadStore } from '../mini_codex/index.ts';
import { buildEnvironmentContext, formatEnvironmentContext, compareEnvironment } from '../mini_codex/environment.ts';

export const name = '09_environment_context';

export async function run() {
  resetIdCounter();
  const store = new ThreadStore();
  const thread = store.create({ cwd: '/workspace', approvalPolicy: 'on-request', sandbox: 'workspace-write' });

  const env = buildEnvironmentContext(thread);
  const formatted = formatEnvironmentContext(env);

  // 环境切换：cwd 进入子目录、沙箱收紧为只读，对比前后差异。
  const next = { ...env, sandbox: 'read-only', cwd: '/workspace/pkg' };
  const comparison = compareEnvironment(env, next);

  return {
    lesson:
      '环境上下文是模型理解「我被允许在什么边界内操作」的入口：cwd/沙箱/审批策略/网络权限打包成一段结构化指令；环境漂移时逐字段 diff 便于审计与提示注入。',
    environment: env,
    formattedBlock: formatted,
    comparison,
  };
}
