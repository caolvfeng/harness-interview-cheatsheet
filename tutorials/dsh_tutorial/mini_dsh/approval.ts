import type { ToolDefinition } from './types.ts';

export type ApprovalPolicy = 'always-allow' | 'ask' | 'always-deny';

/**
 * 审批服务。
 * 真实 DSH 可把审批请求发送到 Web、桌面或外部系统；教学版支持自动应答和人工注入答案。
 */
export class ApprovalService {
  policy: ApprovalPolicy;
  private answers: boolean[] = [];
  readonly requests: Array<{ tool: string; arguments: Record<string, unknown> }> = [];

  constructor(policy: ApprovalPolicy = 'ask') {
    this.policy = policy;
  }

  enqueueAnswer(answer: boolean): void {
    this.answers.push(answer);
  }

  async request(tool: ToolDefinition, args: Record<string, unknown>): Promise<boolean> {
    this.requests.push({ tool: tool.name, arguments: args });
    if (this.policy === 'always-allow') return true;
    if (this.policy === 'always-deny') return false;
    return this.answers.shift() ?? false;
  }
}
