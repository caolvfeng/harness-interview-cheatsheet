// 工具层：ToolSpec（给模型看的声明）与 ToolRegistry（给内核用的处理器表）。
// 对应真实 codex：
//   - codex-rs/tools/src/tool_spec.rs（ToolSpec 与 ResponsesApiTool）
//   - codex-rs/core/src/tools/spec_plan.rs（按模型/配置决定暴露哪些工具）
//   - codex-rs/core/src/tools/registry.rs（ToolRegistry / 工具查找与快照）

import type { Item, ItemType } from './thread.ts';
import type { EventType } from './protocol.ts';
import type { VirtualFS } from './workspace.ts';
import type { ApprovalAnswer, ApprovalPrompt } from './approval_types.ts';

export type JsonSchema = Record<string, unknown>;

export type ToolKind = 'function' | 'shell' | 'patch' | 'plan' | 'mcp' | 'multi_agent' | 'code_mode';

export interface ToolSpec {
  name: string;
  description: string;
  inputSchema: JsonSchema;
  kind: ToolKind;
}

// 工具执行时的上下文：所有副作用（文件、事件、审批、沙箱、服务）都从这里拿，
// 工具实现本身不 import 全局单例，才能被单元测试直接驱动。
export interface ToolContext {
  threadId: string;
  turnId: string;
  callId: string;
  cwd: string;
  fs: VirtualFS;
  sandbox: string;
  approvalPolicy: string;
  emit(type: EventType, data: Record<string, unknown>): void;
  requestApproval(prompt: ApprovalPrompt): Promise<ApprovalAnswer>;
  services: Record<string, unknown>;
}

// 工具返回：output 是回传给模型的 function_call_output 正文；
// item 决定在线程里记成哪种 Item（command_execution / file_change / mcp_tool_call ...）。
export interface ToolOutcome {
  success: boolean;
  output: string;
  itemType?: ItemType;
  item?: Partial<Item>;
  data?: Record<string, unknown>;
}

export type ToolHandler = (args: Record<string, unknown>, ctx: ToolContext) => Promise<ToolOutcome>;

// 工具失败时的统一返回：不抛异常，让模型看到可理解的错误并换一种做法。
export function toolError(message: string, extra: Partial<ToolOutcome> = {}): ToolOutcome {
  return { success: false, output: message, ...extra };
}

export function toolOk(output: string, extra: Partial<ToolOutcome> = {}): ToolOutcome {
  return { success: true, output, ...extra };
}

// ---- 内置工具声明 ----
// 真实 codex 的内置工具是 shell（unified_exec）、apply_patch、update_plan、view_image、
// 多代理工具（spawn/send/wait/close）等；读文件不用专用 read 工具，而是走 shell（cat/sed）。

export const SHELL_SPEC: ToolSpec = {
  name: 'shell',
  description: '在沙箱约束下执行一条 shell 命令。支持一次性命令与带 session_id 的持久会话；输出过长时保留头尾。',
  kind: 'shell',
  inputSchema: {
    type: 'object',
    properties: {
      command: { type: 'string', description: '要执行的命令，例如 ls、cat a.txt、npm test' },
      workdir: { type: 'string', description: '工作目录，默认线程 cwd' },
      timeout_ms: { type: 'number', description: '超时毫秒数，默认 1000' },
      session_id: { type: 'string', description: '加入或创建持久会话（unified exec）' },
    },
    required: ['command'],
    additionalProperties: false,
  },
};

export const APPLY_PATCH_SPEC: ToolSpec = {
  name: 'apply_patch',
  description: '用补丁语法一次新增/修改/删除多个文件。格式：*** Begin Patch / *** Add File / *** Update File / *** Delete File / *** End Patch。',
  kind: 'patch',
  inputSchema: {
    type: 'object',
    properties: {
      patch: { type: 'string', description: '完整的补丁文本' },
    },
    required: ['patch'],
    additionalProperties: false,
  },
};

export const UPDATE_PLAN_SPEC: ToolSpec = {
  name: 'update_plan',
  description: '更新当前任务的计划步骤与状态（pending / in_progress / completed），用于长任务自我跟踪。',
  kind: 'plan',
  inputSchema: {
    type: 'object',
    properties: {
      explanation: { type: 'string' },
      plan: {
        type: 'array',
        items: {
          type: 'object',
          properties: { step: { type: 'string' }, status: { type: 'string', enum: ['pending', 'in_progress', 'completed'] } },
          required: ['step', 'status'],
        },
      },
    },
    required: ['plan'],
    additionalProperties: false,
  },
};

export const VIEW_IMAGE_SPEC: ToolSpec = {
  name: 'view_image',
  description: '查看一张本地或远程图片（多模态场景）。教学环境只返回图片元信息。',
  kind: 'function',
  inputSchema: {
    type: 'object',
    properties: { path: { type: 'string' } },
    required: ['path'],
    additionalProperties: false,
  },
};

export function builtinSpecs(): ToolSpec[] {
  return [SHELL_SPEC, APPLY_PATCH_SPEC, UPDATE_PLAN_SPEC, VIEW_IMAGE_SPEC];
}

// 工具注册表：name → (spec, handler)。同名后注册者覆盖先注册者——MCP 工具、动态工具、
// 插件工具都走同一个入口，这就是「新增工具只是注册一个处理器」的原因。
export class ToolRegistry {
  private specs: Map<string, ToolSpec> = new Map();
  private handlers: Map<string, ToolHandler> = new Map();
  // 注册顺序也要可复现（快照里按注册顺序输出），所以额外保留一个数组。
  private order: string[] = [];

  register(spec: ToolSpec, handler: ToolHandler): void {
    if (!this.specs.has(spec.name)) this.order.push(spec.name);
    this.specs.set(spec.name, spec);
    this.handlers.set(spec.name, handler);
  }

  unregister(name: string): boolean {
    if (!this.specs.has(name)) return false;
    this.specs.delete(name);
    this.handlers.delete(name);
    this.order = this.order.filter((item) => item !== name);
    return true;
  }

  has(name: string): boolean {
    return this.specs.has(name);
  }

  names(): string[] {
    return [...this.order];
  }

  handler(name: string): ToolHandler | undefined {
    return this.handlers.get(name);
  }

  spec(name: string): ToolSpec | undefined {
    return this.specs.get(name);
  }

  // 每步请求前生成工具快照：真实 codex 在这里还会按模型（responses vs 其他）、
  // 权限档案、托管策略、是否 code mode 过滤；教学版把过滤函数作为参数传入。
  snapshot(filter?: (spec: ToolSpec) => boolean): ToolSpec[] {
    const result: ToolSpec[] = [];
    for (const name of this.order) {
      const spec = this.specs.get(name)!;
      if (!filter || filter(spec)) result.push(spec);
    }
    return result;
  }
}

// 把模型给的 JSON 参数解析成对象；解析失败返回 undefined，由路由层转成工具错误。
export function parseArguments(raw: string): Record<string, unknown> | undefined {
  if (!raw) return {};
  try {
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) return parsed as Record<string, unknown>;
    return undefined;
  } catch {
    return undefined;
  }
}