// 多代理：角色注册表、子代理线程登记、深度守卫与消息板。
// 对应真实 codex：
//   - codex-rs/core/src/agent/role.rs（角色对父会话配置的受限覆盖：沙箱/审批/指令）
//   - codex-rs/core/src/agent/registry.rs（spawn 深度计算与超限守卫）
//   - codex-rs/core/src/agent/control.rs、history.rs（子代理生命周期与历史）
//   - codex-rs/core/src/tools/handlers/multi_agents.rs、multi_agents_spec.rs（spawn/send/wait 工具面）
// 教学版省略 agent 配置文件解析、provider 继承与模型覆盖，保留「角色 → 子线程 → 深度 → 消息板」主线。

import { nextId } from './util.ts';
import type { EventMsg, EventLog } from './protocol.ts';
import type { ThreadManager } from './thread_manager.ts';
import type { ToolRegistry, ToolSpec, ToolHandler, ToolOutcome } from './tools.ts';
import { toolError, toolOk } from './tools.ts';
import type { AskForApproval, SandboxMode } from './approval_types.ts';

export interface AgentRole {
  name: string;
  description: string;
  sandbox?: SandboxMode;
  approvalPolicy?: AskForApproval;
  maxDepth?: number;
  instructions?: string;
}

// 内置角色：default 继承父会话；explorer 只读调研；worker 可写工作区执行修改。
export const BUILTIN_ROLES: AgentRole[] = [
  {
    name: 'default',
    description: '继承父会话的沙箱、审批策略与指令，不做受限覆盖。',
  },
  {
    name: 'explorer',
    description: '只读调研角色：只查看与阅读，不修改文件；适合探索代码库、汇总现状。',
    sandbox: 'read-only',
    approvalPolicy: 'never',
  },
  {
    name: 'worker',
    description: '执行修改角色：可写工作区，按父会话审批策略处理需要审批的操作。',
    sandbox: 'workspace-write',
  },
];

export interface SubagentRecord {
  agentId: string;
  threadId: string;
  role: string;
  parentThreadId: string;
  depth: number;
  status: 'running' | 'done' | 'failed';
  summary?: string;
  messages: Array<{ from: string; text: string }>;
}

const DEFAULT_MAX_DEPTH = 2;

export class AgentManager {
  readonly agents: Map<string, SubagentRecord> = new Map();
  private manager: ThreadManager;
  private events: EventLog;
  private maxDepth: number;

  constructor(options: { manager: ThreadManager; events: EventLog; maxDepth?: number }) {
    this.manager = options.manager;
    this.events = options.events;
    this.maxDepth = options.maxDepth ?? DEFAULT_MAX_DEPTH;
  }

  role(name: string): AgentRole {
    return BUILTIN_ROLES.find((entry) => entry.name === name) ?? BUILTIN_ROLES[0];
  }

  // 子线程在登记表里的深度；不在表里（顶层线程）记为 0。
  depthOf(threadId: string): number {
    for (const record of this.agents.values()) {
      if (record.threadId === threadId) return record.depth;
    }
    return 0;
  }

  async spawn(
    parentThreadId: string,
    roleName: string,
    prompt: string,
    options: { model?: string } = {},
  ): Promise<SubagentRecord> {
    const parent = this.manager.get(parentThreadId);
    const role = this.role(roleName);
    const parentDepth = this.depthOf(parentThreadId);
    const childDepth = parentDepth + 1;

    // 深度守卫：超过上限就拒绝再派生子代理（对应 exceeds_thread_spawn_depth_limit）。
    if (childDepth > this.maxDepth) throw new Error('max depth exceeded');

    const child = this.manager.startThread({
      parentThreadId,
      label: `subagent:${roleName}`,
      sandbox: role.sandbox ?? parent.sandbox,
      approvalPolicy: role.approvalPolicy ?? (parent.approvalPolicy as AskForApproval),
      model: options.model ?? parent.model,
    });

    const record: SubagentRecord = {
      agentId: nextId('agt'),
      threadId: child.id,
      role: roleName,
      parentThreadId,
      depth: childDepth,
      status: 'running',
      messages: [],
    };
    this.agents.set(record.agentId, record);

    const outcome = await this.manager.submit(child.id, {
      type: 'user_input',
      items: [{ type: 'text', text: prompt }],
    });

    record.status = outcome.status === 'failed' ? 'failed' : 'done';
    record.summary = outcome.finalText ?? '';
    return record;
  }

  async wait(agentId: string): Promise<SubagentRecord> {
    const record = this.agents.get(agentId);
    if (!record) throw new Error(`unknown agent: ${agentId}`);
    return record;
  }

  // 消息板：给运行中的子代理追加消息；已结束（done/failed）的代理拒收并返回 false。
  sendMessage(agentId: string, from: string, text: string): boolean {
    const record = this.agents.get(agentId);
    if (!record || record.status !== 'running') return false;
    record.messages.push({ from, text });
    return true;
  }

  list(): Array<{ agentId: string; threadId: string; role: string; depth: number; status: string }> {
    return [...this.agents.values()].map((record) => ({
      agentId: record.agentId,
      threadId: record.threadId,
      role: record.role,
      depth: record.depth,
      status: record.status,
    }));
  }

  // 保留事件句柄：后续可在这里广播子代理生命周期事件（教学版暂不消费）。
  private emit(_type: EventMsg['type'], _data: Record<string, unknown>): void {
    this.events.emit('agents', _type, _data);
  }
}

// 注册多代理工具面：spawn_agent / send_message / wait_agent，kind='multi_agent'。
// 处理器直接闭包引用 AgentManager；options.parentThreadId 是挂这套工具的父线程。
export function registerMultiAgentTools(
  registry: ToolRegistry,
  agents: AgentManager,
  options: { parentThreadId: string; depth?: number },
): ToolSpec[] {
  const specs: ToolSpec[] = [];

  const spawnSpec: ToolSpec = {
    name: 'spawn_agent',
    kind: 'multi_agent',
    description: '派生一个子代理线程执行指定角色的任务，等待其完成并返回摘要。',
    inputSchema: {
      type: 'object',
      properties: {
        role: { type: 'string', description: '角色名：default / explorer / worker' },
        prompt: { type: 'string', description: '交给子代理的任务描述' },
        model: { type: 'string', description: '可选：子代理使用的模型名（缺省继承父线程）' },
      },
      required: ['role', 'prompt'],
      additionalProperties: false,
    },
  };
  const spawnHandler: ToolHandler = async (args, ctx) => {
    try {
      // 以实际发起调用的线程为父线程做深度守卫；挂工具时登记的 parentThreadId 作为兜底。
      const originThreadId = ctx.threadId || options.parentThreadId;
      const record = await agents.spawn(
        originThreadId,
        String(args.role ?? 'default'),
        String(args.prompt ?? ''),
        { model: args.model ? String(args.model) : undefined },
      );
      const output = `agent ${record.agentId} (thread ${record.threadId}) [${record.role}] depth=${record.depth}: ${record.summary ?? ''}`;
      return toolOk(output, { itemType: 'tool_result' });
    } catch (thrown) {
      const message = thrown && typeof thrown.message === 'string' ? thrown.message : String(thrown);
      return toolError(message, { itemType: 'tool_result' });
    }
  };
  registry.register(spawnSpec, spawnHandler);
  specs.push(spawnSpec);

  const sendSpec: ToolSpec = {
    name: 'send_message',
    kind: 'multi_agent',
    description: '向已派生的子代理发送一条消息（消息板）；已结束的代理拒收。',
    inputSchema: {
      type: 'object',
      properties: {
        agent_id: { type: 'string', description: 'spawn_agent 返回的 agent id' },
        message: { type: 'string', description: '要发送的消息' },
      },
      required: ['agent_id', 'message'],
      additionalProperties: false,
    },
  };
  const sendHandler: ToolHandler = async (args) => {
    const accepted = agents.sendMessage(String(args.agent_id ?? ''), 'parent', String(args.message ?? ''));
    return accepted
      ? toolOk(`message accepted by ${String(args.agent_id ?? '')}`, { itemType: 'tool_result' })
      : toolError(`agent ${String(args.agent_id ?? '')} not running; message rejected`, { itemType: 'tool_result' });
  };
  registry.register(sendSpec, sendHandler);
  specs.push(sendSpec);

  const waitSpec: ToolSpec = {
    name: 'wait_agent',
    kind: 'multi_agent',
    description: '等待指定子代理完成并返回其摘要。',
    inputSchema: {
      type: 'object',
      properties: {
        agent_id: { type: 'string', description: 'spawn_agent 返回的 agent id' },
      },
      required: ['agent_id'],
      additionalProperties: false,
    },
  };
  const waitHandler: ToolHandler = async (args) => {
    try {
      const record = await agents.wait(String(args.agent_id ?? ''));
      return toolOk(`${record.agentId} [${record.role}] status=${record.status}: ${record.summary ?? ''}`, {
        itemType: 'tool_result',
      });
    } catch (thrown) {
      const message = thrown instanceof Error ? thrown.message : String(thrown);
      return toolError(message, { itemType: 'tool_result' });
    }
  };
  registry.register(waitSpec, waitHandler);
  specs.push(waitSpec);

  return specs;
}
