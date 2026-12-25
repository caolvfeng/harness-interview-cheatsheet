// Hooks 生命周期总线：按事件注册处理器，串行执行，支持拦截(blocked)、改写输入/参数/输出、追加上下文。
// 对应真实 codex：
//   - codex-rs/hooks/src/engine/dispatcher.rs（按事件分发、顺序执行、失败策略）
//   - codex-rs/hooks/src/engine/command_runner.rs（spawn 外部命令 + 超时 + 解析输出）
//   - codex-rs/hooks/src/events/pre_tool_use.rs、post_tool_use.rs、user_prompt_submit.rs、stop.rs
//   - codex-rs/core/src/hook_runtime.rs:1（hook 运行时接入 Session/Turn）
//
// 教学取舍：真实 hook 是外部命令/子进程，stdin 传 JSON、stdout 回传结构化结果；这里用确定性
// 内置规则代替进程调用，便于离线快照。命令名 → 规则的映射见 createHookHandler。

import type { HookName, HookPayload, HookResult } from './hook_types.ts';

export interface HookDefinition {
  id: string;
  event: HookName;
  command: string;
  managed?: boolean;
  handler: (payload: HookPayload) => HookResult | Promise<HookResult>;
}

export interface HookCallRecord {
  hookId: string;
  event: HookName;
  blocked: boolean;
  reason?: string;
}

// 密钥形态：sk- 后接一段非空白字符；命中即打码。
const SECRET_PATTERN = /sk-[A-Za-z0-9_\-]+/g;

/**
 * 命令名 → 内置处理器。教学子集：
 *  - 'block-rm'：pre_tool_use 时参数里含 "rm -rf" 则拦截；
 *  - 'audit'：任何事件只记录、放行；
 *  - 'redact-secrets'：post_tool_use 时把 output 里的密钥打码并回写 modifiedOutput；
 *  - 其他命令名：通用放行（真实 codex 会 spawn 外部命令并按超时解析，这里用恒等规则代替）。
 */
export function createHookHandler(command: string): (payload: HookPayload) => HookResult | Promise<HookResult> {
  if (command === 'block-rm') {
    return (payload) => {
      const args = typeof payload.args === 'string' ? payload.args : '';
      if (payload.toolName === 'shell' && args.includes('rm -rf')) {
        return { blocked: true, reason: 'rm -rf is blocked by hook' };
      }
      return {};
    };
  }

  if (command === 'audit') {
    return () => ({});
  }

  if (command === 'redact-secrets') {
    return (payload) => {
      const output = typeof payload.output === 'string' ? payload.output : '';
      if (!SECRET_PATTERN.test(output)) return {};
      return { modifiedOutput: output.replace(SECRET_PATTERN, '[REDACTED]') };
    };
  }

  // 通用放行：外部命令缺失/未知命令时不阻塞流程。
  return () => ({});
}

/** HookBus：注册与执行 hook；onlyManaged 模式下忽略非托管 hook。 */
export class HookBus {
  hooks: HookDefinition[] = [];
  calls: HookCallRecord[] = [];
  skipped: Array<{ id: string; event: HookName; reason: string }> = [];
  private readonly onlyManaged: boolean;

  constructor(options?: { onlyManaged?: boolean }) {
    this.onlyManaged = options?.onlyManaged ?? false;
  }

  /** 注册一条 hook；onlyManaged 为 true 时非托管 hook 进 skipped，不参与执行。 */
  register(def: HookDefinition): void {
    if (this.onlyManaged && !def.managed) {
      this.skipped.push({ id: def.id, event: def.event, reason: 'managed-hooks-only: non-managed hook skipped' });
      return;
    }
    this.hooks.push(def);
  }

  /** 执行某事件下按注册顺序的全部 hook；任一 blocked 即短路。 */
  async run(name: HookName, payload: HookPayload): Promise<HookResult> {
    const result: HookResult = {};
    const matched = this.hooks.filter((hook) => hook.event === name);

    for (const hook of matched) {
      let outcome: HookResult = {};
      try {
        outcome = await hook.handler(payload);
      } catch (thrown) {
        outcome = { blocked: true, reason: thrown instanceof Error ? thrown.message : String(thrown) };
      }

      const blocked = outcome.blocked === true;
      this.calls.push({ hookId: hook.id, event: name, blocked, reason: outcome.reason });

      if (blocked) {
        result.blocked = true;
        result.reason = outcome.reason;
        return result; // 短路：后续同事件 hook 不再执行
      }

      // 改写类结果叠加到汇总结果：modified* 后值覆盖先值，additionalContext 逐段拼接。
      if (outcome.modifiedInput !== undefined) result.modifiedInput = outcome.modifiedInput;
      if (outcome.modifiedArgs !== undefined) result.modifiedArgs = outcome.modifiedArgs;
      if (outcome.modifiedOutput !== undefined) result.modifiedOutput = outcome.modifiedOutput;
      if (outcome.additionalContext !== undefined) {
        result.additionalContext = result.additionalContext
          ? `${result.additionalContext}\n${outcome.additionalContext}`
          : outcome.additionalContext;
      }
    }

    return result;
  }
}

export interface BuildHookBusResult {
  bus: HookBus;
  registered: number;
  skipped: number;
}

/** 从解析后的 hook 配置构造总线：command 映射到内置处理器，保留来源与托管标记。 */
export function buildHookBus(
  configs: Array<{ event: HookName; command: string; origin: string; managed: boolean }>,
  options?: { onlyManaged?: boolean },
): BuildHookBusResult {
  const bus = new HookBus(options);

  for (let index = 0; index < configs.length; index += 1) {
    const config = configs[index];
    bus.register({
      id: `hook_${index + 1}_${config.origin}`,
      event: config.event,
      command: config.command,
      managed: config.managed,
      handler: createHookHandler(config.command),
    });
  }

  return { bus, registered: bus.hooks.length, skipped: bus.skipped.length };
}
