// runtime.ts：把 27 个模块组装成一体化运行时 createMiniCodex。
// 对应真实 codex 的 `codex-rs/core/src/lib.rs` / `thread_manager.rs` 里「进程启动时把
// 配置、事件总线、模型客户端、工具注册表、沙箱、approval、hooks、rollout 接起来」的装配阶段。
// 教学版把装配过程集中到一个函数里，案例 29（安全复盘）与 30（Harness 对照）都从它出发。

import { EventLog } from './protocol.ts';
import { ThreadStore } from './thread.ts';
import type { Thread, Turn } from './thread.ts';
import { ProviderRegistry, ScriptedModel } from './model.ts';
import type { ScriptStep } from './model.ts';
import { ToolRegistry, parseArguments, toolError } from './tools.ts';
import type { ToolContext } from './tools.ts';
import type { ToolRouterLike } from './loop.ts';
import { VirtualFS } from './workspace.ts';
import { ThreadManager } from './thread_manager.ts';
import type { SubmitOutcome } from './thread_manager.ts';
import type { ApprovalAnswer, ApprovalPrompt, AskForApproval, SandboxMode } from './approval_types.ts';
import type { HookName } from './hook_types.ts';
import { createContextBuilder, ContextService } from './context.ts';
import type { ContextBuilder, ContextBundle } from './loop.ts';
import { buildEnvironmentContext } from './environment.ts';
import type { EnvironmentContext } from './environment.ts';
import { Compactor, createCompactRunner } from './compact.ts';
import { ToolRouter, registerBuiltinTools } from './tool_router.ts';
import { VirtualShell } from './shell.ts';
import { DEFAULT_POLICY_TEXT, parsePolicy, decideCommand } from './execpolicy.ts';
import type { ExecPolicyRule } from './execpolicy.ts';
import { checkWrite, sandboxPolicyFor } from './sandbox.ts';
import type { SandboxPolicy } from './sandbox.ts';
import { NetworkProxy } from './network.ts';
import type { NetworkPolicy } from './network.ts';
import { ApprovalService } from './approval.ts';
import { buildHookBus } from './hooks.ts';
import type { HookBus } from './hooks.ts';
import { AgentManager } from './agents.ts';
import { AppServer } from './app_server.ts';
import { createRolloutCallbacks } from './rollout.ts';

export interface MiniCodexOptions {
  // 剧本：ScriptedModel 的预设回复；缺省只有一条纯文本 "ok"。
  script?: ScriptStep[];
  model?: string;
  cwd?: string;
  // 虚拟工作区初始文件（绝对路径 → 内容）。
  files?: Record<string, string>;
  approvalPolicy?: AskForApproval;
  sandbox?: SandboxMode;
  writableRoots?: string[];
  execPolicyText?: string;
  network?: NetworkPolicy;
  // 钩子配置：event + command（命令名会被 createHookHandler 映射到教学版内置行为）。
  hooks?: Array<{ event: HookName; command: string; origin?: string; managed?: boolean }>;
  onlyManagedHooks?: boolean;
  agentsMd?: string;
  userInstructions?: string;
  skills?: string;
  extraSections?: Array<{ name: string; text: string }>;
  contextWindow?: number;
  keepRecentItems?: number;
  maxIterations?: number;
  maxOutputChars?: number;
  responder?: (prompt: ApprovalPrompt) => ApprovalAnswer | Promise<ApprovalAnswer>;
  // 可选：开启多代理注册表（默认开启，便于案例 25/30 直接复用）。
  withAgents?: boolean;
  agentsMaxDepth?: number;
  // 可选：开启 app-server 对外接口（默认开启，不产生副作用）。
  withAppServer?: boolean;
  // 可选：把每个线程的会话写成 JSONL（真实磁盘，仅传临时目录时使用）。
  rolloutDir?: string;
}

export interface MiniCodex {
  fs: VirtualFS;
  shell: VirtualShell;
  network: NetworkProxy;
  execPolicy: ExecPolicyRule[];
  sandboxPolicy: SandboxPolicy;
  events: EventLog;
  store: ThreadStore;
  providers: ProviderRegistry;
  model: ScriptedModel;
  tools: ToolRegistry;
  router: ToolRouter;
  approvals: ApprovalService;
  hooks: HookBus;
  hookStats: { registered: number; skipped: number };
  context: ContextService;
  compactor: Compactor;
  manager: ThreadManager;
  agents?: AgentManager;
  appServer?: AppServer;
  // 一步到位的提问入口：创建线程（或复用 threadId）→ 提交 user_input → 返回 SubmitOutcome。
  ask(prompt: string, threadId?: string): Promise<SubmitOutcome>;
  // 把一次 shell 命令送进 execpolicy + 沙箱 两道静态判定，返回合并结论（不执行命令）。
  preflightCommand(command: string, mode: SandboxMode): { execPolicy: ReturnType<typeof decideCommand>; sandbox: SandboxPolicy };
}

export function createMiniCodex(options: MiniCodexOptions = {}): MiniCodex {
  const cwd = options.cwd ?? '/workspace';
  const sandboxMode = options.sandbox ?? 'workspace-write';
  const approvalPolicy = options.approvalPolicy ?? 'on-request';

  const events = new EventLog();
  const store = new ThreadStore();
  const providers = new ProviderRegistry();
  const tools = new ToolRegistry();
  const fs = new VirtualFS(options.files ?? {});
  const networkPolicy: NetworkPolicy = options.network ?? { mode: 'restricted', allowedDomains: [], deniedDomains: [] };
  const network = new NetworkProxy(networkPolicy);
  const sandboxPolicy = sandboxPolicyFor(sandboxMode, cwd, options.writableRoots);
  const execPolicy = parsePolicy(options.execPolicyText ?? DEFAULT_POLICY_TEXT);

  // 审批服务：auto/deny/saved 在 ask() 内同步结算；ask 模式挂起等待 approve/deny 或 responder。
  const approvals = new ApprovalService({
    events,
    policy: approvalPolicy,
    sandbox: sandboxMode,
    responder: options.responder,
  });

  // 钩子总线：配置 → HookDefinition（command 决定行为：block-rm / audit / redact-secrets / 通用放行）。
  const hookConfigs = (options.hooks ?? []).map((hook) => ({
    event: hook.event,
    command: hook.command,
    origin: hook.origin ?? 'project',
    managed: hook.managed ?? false,
  }));
  const builtHooks = buildHookBus(hookConfigs, { onlyManaged: options.onlyManagedHooks ?? false });
  const hooks = builtHooks.bus;

  // 虚拟 shell：写操作先过沙箱 checkWrite，curl 先过 network.request。
  const shell = new VirtualShell({
    fs,
    cwd,
    maxOutputChars: options.maxOutputChars ?? 4000,
    checkWrite: (absPath: string) => checkWrite(sandboxPolicyFor(sandboxMode, cwd, options.writableRoots), absPath),
    network,
  });

  // 内置工具：shell / apply_patch / update_plan / view_image（后两者由 registerBuiltinTools 补齐）。
  registerBuiltinTools(tools, {
    shell,
    checkWriteFor: (ctx: ToolContext) => (absPath: string) =>
      checkWrite(sandboxPolicyFor(ctx.sandbox, ctx.cwd, options.writableRoots), absPath),
  });
  const router = new ToolRouter({ registry: tools, maxOutputChars: options.maxOutputChars ?? 4000 });

  // 上下文装配：base + environment + agents_md + skills + user_instructions + extraSections。
  // envHolder 是 ContextService 持有的同一份引用：每次 build 前先用真实线程的 cwd/sandbox/审批
  // 覆盖它，于是「多线程各自不同沙箱」也能在系统指令里如实呈现。
  const envHolder: EnvironmentContext = {
    cwd,
    shell: 'bash',
    approvalPolicy,
    sandbox: sandboxMode,
    networkAccess: sandboxMode === 'read-only' ? 'none' : sandboxMode === 'danger-full-access' ? 'full' : 'restricted',
    writableRoots: sandboxPolicy.writableRoots,
  };
  const context = createContextBuilder({
    environment: envHolder,
    agentsMd: options.agentsMd,
    skills: options.skills,
    userInstructions: options.userInstructions,
    extraSections: options.extraSections,
  });
  const threadContext: ContextBuilder = {
    build(thread: Thread, turn: Turn): ContextBundle {
      const fresh = buildEnvironmentContext(thread, { writableRoots: sandboxPolicyFor(thread.sandbox, thread.cwd, options.writableRoots).writableRoots });
      envHolder.cwd = fresh.cwd;
      envHolder.approvalPolicy = fresh.approvalPolicy;
      envHolder.sandbox = fresh.sandbox;
      envHolder.networkAccess = fresh.networkAccess;
      envHolder.writableRoots = fresh.writableRoots;
      return context.build(thread, turn);
    },
  };

  const compactor = new Compactor({
    events,
    contextWindow: options.contextWindow,
    keepRecentItems: options.keepRecentItems,
  });

  const model = new ScriptedModel({ id: 'scripted', models: [options.model ?? 'codex-mini'], script: options.script ?? [{ text: 'ok' }] });
  providers.register(model);

  // 安全闸门：shell 工具在真正执行前先过 execpolicy（allow/prompt/forbidden），
  // prompt 再升级到审批服务；apply_patch 的写路径由 sandbox checkWrite 把关（registerBuiltinTools 内）。
  const guardedRouter: ToolRouterLike = {
    async execute(call, ctx) {
      if (call.name === 'shell') {
        const args = parseArguments(call.arguments);
        const command = args && typeof args.command === 'string' ? args.command : '';
        const decision = decideCommand(execPolicy, command);
        if (decision.decision === 'forbidden') {
          return toolError(`forbidden by execpolicy${decision.matchedRule ? ` (${decision.matchedRule})` : ''}: ${command}`, {
            itemType: 'tool_result',
            data: { blockedBy: 'execpolicy', rule: decision.matchedRule, justification: decision.justification },
          });
        }
        if (decision.decision === 'prompt') {
          const answer = await ctx.requestApproval({
            kind: 'command',
            command,
            reason: decision.justification ?? 'command requires approval',
            source: decision.matchedRule,
          });
          if (answer !== 'approved' && answer !== 'approved_for_session') {
            return toolError(`denied by approval policy: ${command}`, {
              itemType: 'tool_result',
              data: { blockedBy: 'approval', rule: decision.matchedRule, decision: answer },
            });
          }
        }
      }
      return router.execute(call, ctx);
    },
  };

  // rollout 回调：只在显式给出真实临时目录时启用，避免案例默认写盘。
  const rollout = options.rolloutDir ? createRolloutCallbacks(options.rolloutDir) : undefined;

  const manager = new ThreadManager({
    store,
    events,
    models: providers,
    tools,
    router: guardedRouter,
    context: threadContext,
    hooks,
    compactor,
    compactRunner: createCompactRunner(compactor),
    maxIterations: options.maxIterations ?? 12,
    approvals: { resolve: (requestId, decision) => approvals.resolve(requestId, decision) },
    toolContext: (thread: Thread, turn: Turn, call) => ({
      threadId: thread.id,
      turnId: turn.id,
      callId: call.callId,
      cwd: thread.cwd,
      fs,
      sandbox: thread.sandbox,
      approvalPolicy: thread.approvalPolicy,
      emit(type, data) {
        events.emit(thread.id, type, data, turn.id);
      },
      async requestApproval(prompt: ApprovalPrompt): Promise<ApprovalAnswer> {
        return approvals.ask(thread.id, turn.id, prompt);
      },
      services: { network, execPolicy, agents: undefined },
    }),
    onThreadStart: rollout?.onThreadStart,
    onTurnFinish: rollout?.onTurnFinish,
  });

  const agents = options.withAgents === false ? undefined : new AgentManager({ manager, events, maxDepth: options.agentsMaxDepth ?? 2 });
  const appServer = options.withAppServer === false ? undefined : new AppServer({ manager, events });

  return {
    fs,
    shell,
    network,
    execPolicy,
    sandboxPolicy,
    events,
    store,
    providers,
    model,
    tools,
    router,
    approvals,
    hooks,
    hookStats: { registered: builtHooks.registered, skipped: builtHooks.skipped },
    context,
    compactor,
    manager,
    agents,
    appServer,
    async ask(prompt: string, threadId?: string): Promise<SubmitOutcome> {
      const thread = threadId ? manager.get(threadId) : manager.startThread({ cwd, model: options.model ?? 'codex-mini', sandbox: sandboxMode, approvalPolicy });
      return manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: prompt }] });
    },
    preflightCommand(command: string, mode: SandboxMode) {
      return {
        execPolicy: decideCommand(execPolicy, command),
        sandbox: sandboxPolicyFor(mode, cwd, options.writableRoots),
      };
    },
  };
}