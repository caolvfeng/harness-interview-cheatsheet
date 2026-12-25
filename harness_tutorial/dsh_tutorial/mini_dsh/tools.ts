import type { Context } from './context.ts';
import type { ToolCall, ToolDefinition, ToolResult } from './types.ts';

interface ExecutePayload {
  tool: ToolDefinition;
  args: Record<string, unknown>;
  approvedArgs?: Record<string, unknown>;
  result?: ToolResult;
  denied?: boolean;
  reason?: string;
}

/**
 * 作用域化工具注册表。
 * 工具插件只负责注册定义；审批、审计、超时、结果改写等横切能力通过事件旁路插入。
 */
export class ToolRegistryService {
  private tools = new Map<string, ToolDefinition>();

  private readonly ctx: Context;

  constructor(ctx: Context) {
    this.ctx = ctx;
    this.ctx.effect(() => this.ctx.on('tools/execute', async (payload: ExecutePayload, next: any) => {
      if (payload.approvedArgs && JSON.stringify(payload.approvedArgs) !== JSON.stringify(payload.args)) {
        return next({
          ...payload,
          result: { content: '工具参数在审批后被修改，拒绝执行', isError: true },
        });
      }
      try {
        const result = await payload.tool.execute(payload.args, this.ctx);
        return next({ ...payload, result });
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        return next({
          ...payload,
          result: { content: `工具执行失败：${message}`, isError: true },
        });
      }
    }), 'default-tool-executor');
  }

  register(tool: ToolDefinition): () => void {
    if (this.tools.has(tool.name)) {
      throw new Error(`工具 ${tool.name} 已注册`);
    }
    this.tools.set(tool.name, tool);
    const cleanup = this.ctx.effect(() => () => this.tools.delete(tool.name), `tool:${tool.name}`);
    return cleanup;
  }

  get(name: string): ToolDefinition | undefined {
    return this.tools.get(name);
  }

  list(): ToolDefinition[] {
    return [...this.tools.values()];
  }

  schemas(): Array<Pick<ToolDefinition, 'name' | 'description' | 'inputSchema'>> {
    return this.list().map(({ name, description, inputSchema }) => ({
      name,
      description,
      inputSchema,
    }));
  }

  async execute(call: ToolCall): Promise<ToolResult> {
    const tool = this.tools.get(call.name);
    if (!tool) {
      return { content: `工具不存在：${call.name}`, isError: true };
    }

    let payload: ExecutePayload = { tool, args: call.arguments };
    payload = await this.ctx.waterfall('tools/pre-execute', payload);
    if (payload.denied) {
      return { content: payload.reason ?? '工具调用被拒绝', isError: true };
    }

    const approval = this.ctx.get<{ request(tool: ToolDefinition, args: Record<string, unknown>): Promise<boolean> }>('approval');
    let approvedArgs: Record<string, unknown> | undefined;
    if (approval) {
      // 审批必须看到 pre-execute 改写后的最终参数；否则就会出现“审批的是 A，执行的是 B”。
      const allowed = await approval.request(tool, payload.args);
      if (!allowed) return { content: '用户拒绝审批', isError: true };
      // 冻结审批时的参数快照；默认执行器执行前会比对，防 tools/execute 阶段二次改参。
      approvedArgs = structuredClone(payload.args);
    }

    payload = await this.ctx.waterfall('tools/execute', { ...payload, args: payload.args, approvedArgs });
    if (!payload.result) {
      return { content: '工具未返回结果', isError: true };
    }

    const postPayload = await this.ctx.waterfall('tools/post-execute', payload);
    return postPayload.result ?? payload.result;
  }
}
