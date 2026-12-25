// 工具路由与并发调度：把模型的工具调用分派到注册表处理器，并记录调用轨迹。
// 对应真实 codex：
//   - codex-rs/core/src/tools/router.rs（ToolRouter：注册目录、调用构建与分发）
//   - codex-rs/core/src/tools/parallel.rs（ToolCallRuntime：tokio 并发派发，并行/互斥工具分锁）
//   - codex-rs/core/src/tools/orchestrator.rs（ToolOrchestrator：审批、沙箱与失败重试协调）
// 教学版并发用 Promise.all 表达；轨迹序号是确定性递增数，不读真实时钟。

import type { ModelToolCall } from './model.ts';
import type {
  ToolContext,
  ToolHandler,
  ToolOutcome,
  ToolRegistry,
  ToolSpec,
} from './tools.ts';
import { parseArguments, toolError, toolOk } from './tools.ts';
import {
  SHELL_SPEC,
  APPLY_PATCH_SPEC,
  UPDATE_PLAN_SPEC,
  VIEW_IMAGE_SPEC,
} from './tools.ts';
import { truncateMiddle } from './util.ts';
import { applyPatch } from './patch.ts';
import { createShellHandler } from './shell.ts';
import type { VirtualShell } from './shell.ts';

export interface RouterTraceEntry {
  callId: string;
  toolName: string;
  ok: boolean;
  ms: number;
  order?: number;
  note?: string;
}

export interface ToolRouterOptions {
  registry: ToolRegistry;
  maxOutputChars?: number;
}

// 教学版路由：单调用 execute 与批量 executeBatch 两条入口，失败统一收敛为 toolError。
export class ToolRouter {
  private readonly registry: ToolRegistry;
  private readonly maxOutputChars: number;
  readonly trace: RouterTraceEntry[] = [];

  constructor(options: ToolRouterOptions) {
    this.registry = options.registry;
    this.maxOutputChars = options.maxOutputChars ?? 4000;
  }

  async execute(call: ModelToolCall, ctx: ToolContext): Promise<ToolOutcome> {
    const handler = this.registry.handler(call.name);
    let outcome: ToolOutcome;
    let note: string | undefined;

    if (!handler) {
      outcome = toolError(`unknown tool: ${call.name}`);
    } else {
      const args = parseArguments(call.arguments);
      if (args === undefined) {
        outcome = toolError(`invalid arguments for ${call.name}: ${call.arguments}`);
      } else {
        try {
          outcome = await handler(args, ctx);
        } catch (thrown) {
          outcome = toolError(`tool ${call.name} threw: ${thrown instanceof Error ? thrown.message : String(thrown)}`);
        }
      }
    }

    // 输出超长：保留头尾截断，并在末尾注明被截断，避免模型只看到半截结论。
    if (outcome.output && outcome.output.length > this.maxOutputChars) {
      outcome = {
        ...outcome,
        output: truncateMiddle(outcome.output, this.maxOutputChars) + '\n[output truncated by router]',
        note: 'output truncated',
      };
      note = 'output truncated';
    }

    this.trace.push({ callId: call.callId, toolName: call.name, ok: outcome.success, ms: 10, note });
    return outcome;
  }

  // 批量并发：Promise.all 同时派发，结果数组与 calls 顺序一一对应；
  // 真实 codex 在 parallel.rs 里按 supports_parallel 取共享读锁/排他写锁，教学版不做互斥。
  async executeBatch(
    calls: ModelToolCall[],
    ctxFactory: (call: ModelToolCall) => ToolContext,
  ): Promise<ToolOutcome[]> {
    const results = await Promise.all(
      calls.map((call, order) => this.execute(call, ctxFactory(call)).then((outcome) => ({ outcome, order }))),
    );
    // 回填批次序号到轨迹（execute 内部先记了无序号条目，这里补上 order）。
    for (const { order } of results) {
      this.trace[this.trace.length - results.length + order].order = order;
    }
    return results.map((entry) => entry.outcome);
  }
}

export interface BuiltinDeps {
  shell: VirtualShell;
  checkWriteFor: (ctx: ToolContext) => (absPath: string) => { allowed: boolean; reason?: string };
}

// apply_patch 工具处理器：解析 + 原子落盘，回传 file_change item。
function createApplyPatchHandler(deps: BuiltinDeps): ToolHandler {
  return async (args, ctx) => {
    const patchText = typeof args.patch === 'string' ? args.patch : '';
    ctx.emit('patch_apply_begin', { callId: ctx.callId });
    const result = applyPatch(ctx.fs, patchText, ctx.cwd, deps.checkWriteFor(ctx));
    ctx.emit('patch_apply_end', { callId: ctx.callId, ok: result.ok, changes: result.changes });

    if (!result.ok) {
      return toolError(result.error ?? 'apply_patch failed', {
        itemType: 'file_change',
        item: { changes: result.changes },
      });
    }
    return toolOk(result.output, {
      itemType: 'file_change',
      item: { changes: result.changes },
    });
  };
}

// update_plan 处理器：把计划步骤摘要成 plan item，供长任务自我跟踪。
export function createUpdatePlanHandler(): ToolHandler {
  return async (args) => {
    const steps = Array.isArray(args.plan) ? (args.plan as Array<{ step: string; status: string }>) : [];
    const summary = steps.map((entry) => `- [${entry.status}] ${entry.step}`).join('\n');
    const text = steps.length === 0 ? 'Plan updated (no steps)' : `Plan updated: ${steps.length} steps\n${summary}`;
    return toolOk(text, { itemType: 'plan', item: { text } });
  };
}

// view_image 处理器：教学环境不做多模态，只返回路径元信息。
function createViewImageHandler(): ToolHandler {
  return async (args) => {
    const path = typeof args.path === 'string' ? args.path : '';
    return toolOk(`image: ${path} (metadata only in teaching environment)`);
  };
}

// 注册四个内置工具并返回被注册的 specs（顺序固定：shell, apply_patch, update_plan, view_image）。
export function registerBuiltinTools(registry: ToolRegistry, deps: BuiltinDeps): ToolSpec[] {
  registry.register(SHELL_SPEC, createShellHandler(deps.shell));
  registry.register(APPLY_PATCH_SPEC, createApplyPatchHandler(deps));
  registry.register(UPDATE_PLAN_SPEC, createUpdatePlanHandler());
  registry.register(VIEW_IMAGE_SPEC, createViewImageHandler());
  return [SHELL_SPEC, APPLY_PATCH_SPEC, UPDATE_PLAN_SPEC, VIEW_IMAGE_SPEC];
}
