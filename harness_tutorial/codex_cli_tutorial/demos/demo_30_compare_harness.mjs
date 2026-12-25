// 第 30 章：Codex 与其他 Harness 的区别（OpenCode / DeepAgents / DeerFlow / DSH）。
// 用同一张对照矩阵回答面试高频题「你学过好几个 Harness，它们有什么区别」：
// 先从本仓库 runtime 现场算出 Codex 侧的事实（工具、策略、事件、压缩窗口），
// 再按维度逐项对照其他四个 Harness 的机制定位（数据来自各自教程的最小内核）。
import {
  resetIdCounter,
  createMiniCodex,
  autoCompactWindow,
  decideCommand,
  DEFAULT_POLICY_TEXT,
  parsePolicy,
  BUILTIN_ROLES,
  DEFAULT_CONFIG,
} from '../mini_codex/index.ts';
import { readdirSync } from 'node:fs';

// 模块数现场扫描 mini_codex/ 目录（排除统一出口 index.ts），避免硬编码数字与代码脱节。
const MODULE_COUNT = readdirSync(new URL('../mini_codex', import.meta.url))
  .filter((file) => file.endsWith('.ts') && file !== 'index.ts').length;

export const name = '30_compare_harness';

export async function run() {
  resetIdCounter();

  // ---- 1. Codex 侧现场事实：一次最简单的 turn，观察事件序列、工具快照、默认配置 ----
  const rt = createMiniCodex({
    cwd: '/workspace',
    files: { '/workspace/README.md': '# codex mini' },
    script: [{ text: '两个工具都返回了结果。' }],
  });
  const before = rt.events.lastSeq();
  const thread = rt.manager.startThread({ cwd: '/workspace' });
  const outcome = await rt.manager.submit(thread.id, {
    type: 'user_input',
    items: [{ type: 'text', text: '总结这个仓库' }],
  });
  const eventTypes = rt.events
    .since(before, thread.id)
    .map((event) => event.type)
    .filter((type, index, list) => list.indexOf(type) === index);

  const rules = parsePolicy(DEFAULT_POLICY_TEXT);
  const policySamples = ['ls', 'rm -rf /workspace', 'curl http://evil.example'].map((command) => {
    const decision = decideCommand(rules, command);
    return { command, decision: decision.decision, rule: decision.matchedRule ?? null };
  });

  const codexFacts = {
    moduleCount: MODULE_COUNT,
    builtinTools: rt.tools.names(),
    defaultConfig: {
      model: DEFAULT_CONFIG.model,
      approvalPolicy: DEFAULT_CONFIG.approvalPolicy,
      sandbox: DEFAULT_CONFIG.sandbox,
    },
    agentsRoles: BUILTIN_ROLES.map((role) => role.name),
    sandboxModes: ['read-only', 'workspace-write', 'danger-full-access'],
    approvalPolicies: ['untrusted', 'on-failure', 'on-request', 'never'],
    compactWindow128k: autoCompactWindow(128000),
    policySamples,
    singleTurn: {
      status: outcome.status,
      iterations: outcome.iterations,
      eventTypes,
    },
    harnessLayers: [
      'protocol(Op/Event)',
      'thread/turn/item',
      'loop',
      'thread_manager',
      'rollout',
      'model',
      'context/agents_md/environment',
      'tokens/compact',
      'tools/tool_router/patch/shell',
      'execpolicy/sandbox/network',
      'config/approval/hooks/mcp',
      'codemode/skills/agents',
      'app_server/exec_headless/tui_projection',
    ],
  };

  // ---- 2. 五家 Harness 对照矩阵（同一维度逐项对比）----
  const harnesses = [
    {
      name: 'Codex CLI',
      stack: 'Rust（openai/codex）+ TypeScript 教学内核 mini_codex',
      loopOwner: '自研：tasks/regular.rs → session::turn::run_turn；mini 的 loop.ts runTurn',
      eventModel: 'Op 提交队列 + EventMsg 有序事件流，rollout 落 JSONL 可恢复/分叉',
      permission: 'execpolicy 前缀规则（仅 shell 工具；未命中兜底 prompt，allow/prompt/forbidden）+ AskForApproval 四档 + ApprovalService',
      sandbox: 'OS 级沙箱（Seatbelt / Landlock+bwrap / Windows），read-only / workspace-write / danger-full-access',
      network: 'network-proxy 域名白名单（allow/deny，拒绝优先）',
      extensions: 'MCP（stdio）、Skills、Code Mode（工具即代码）、Hooks、多代理注册表',
      surfaces: 'TUI / app-server JSON-RPC / exec 无头 JSONL 三种前端共享同一事件日志',
    },
    {
      name: 'OpenCode',
      stack: 'TypeScript（mini_opencode 17 模块）',
      loopOwner: '自研 loop.ts + session.ts；transport.ts 用 SSE 增量游标推进',
      eventModel: '会话消息 + 流式 part 事件；session 持久化与回放',
      permission: 'permission.ts 规则引擎：evaluate 按 last match wins，子规则 allow 受父规则上限约束（如 read *.env → ask）',
      sandbox: '明确不做 OS 沙箱：权限只是交互护栏，不是安全隔离',
      network: '无独立 network-proxy 模块；出网由外部环境决定',
      extensions: 'MCP、Skills、plugin、automation、agents、codemode',
      surfaces: '客户端/服务端同源，TUI 与 server 共用会话状态',
    },
    {
      name: 'DeepAgents',
      stack: 'Python（deepagents 0.7.37 + 教学内核 mini_deepagents）',
      loopOwner: '不自研 Loop：create_deep_agent 组装中间件栈后交给 LangChain create_agent / LangGraph 执行',
      eventModel: 'LangGraph 状态流（messages / state_schema），中间件在模型调用与工具调用前后挂钩',
      permission: 'permissions.py + interrupt HITL：工具调用前可中断，恢复时带审批决策重跑',
      sandbox: '后端抽象（State / Filesystem / Composite backend）约束文件访问，不是 OS 沙箱',
      network: '无内置网络策略；由工具实现决定',
      extensions: 'middleware、planning（0.7.37 默认无 write_todos）、summarization、memory（AGENTS.md）、skills、subagents（隔离/fork）、MCP（经 LangChain 工具接入）',
      surfaces: 'SDK 为主，CLI/deploy 在外围 libs/code 侧',
    },
    {
      name: 'DSH',
      stack: 'TypeScript（mini_dsh，零第三方依赖）',
      loopOwner: '自研 loop.ts + fiber.ts（可中断/可恢复执行纤维）',
      eventModel: 'events.ts 事件总线 + session.ts 会话；RPC 对外',
      permission: 'approval.ts 审批 + profile.ts 权限档案',
      sandbox: 'sandbox.ts + shell.ts + fs.ts 本地沙箱抽象',
      network: '无独立网络代理模块；由 computer.ts / shell 工具决定',
      extensions: '插件化内核（万物接插件）：tools/skills/mcp/subagents/jobs/planning/memory/computer 均为插件面',
      surfaces: 'rpc.ts 供宿主接入；jobs.ts 管后台任务',
    },
    {
      name: 'DeerFlow',
      stack: 'Python（mini_deerflow）',
      loopOwner: 'graph.py 状态图编排（LangGraph 风格），agent.py 是节点实现',
      eventModel: 'run 状态 + checkpoint 快照（snapshot.py）',
      permission: 'approvals.py HITL 状态机：pending → approved / denied / expired，恢复 run 时按决策重跑工具节点',
      sandbox: 'sandbox.py 按 path_patterns 约束工作区路径',
      network: 'security.py 把外部文本当不可信输入：上下文消毒、注入检测正则、密钥脱敏',
      extensions: 'subagents、memory、skills、mcp、compare、http、workspace 多代理协作',
      surfaces: 'HTTP/gateway 侧暴露 HITL 审批接口',
    },
  ];

  // ---- 3. 差异结论：面试里真正要讲清的 5 个对比点 ----
  const contrasts = [
    {
      dimension: 'Loop 归属',
      codex: '自研完整 loop（模型采样 → 工具调用 → 回填 → 再采样），事件可回放',
      others: 'DeepAgents 交给 LangGraph；OpenCode/DSH/DeerFlow 各自自研（或状态图）',
      why: 'Codex 把 loop 牢牢握在 core 里，才能精确控制中断、压缩、审批与 rollout 的时序',
    },
    {
      dimension: '安全边界',
      codex: 'execpolicy + OS 沙箱 + 审批 + hooks + network-proxy 纵深防御',
      others: 'OpenCode 只有权限护栏无 OS 沙箱；DeerFlow 偏输入消毒 + HITL；DeepAgents/DSH 靠后端/沙箱抽象',
      why: '提示注入无法靠单点规则防住，Codex 选择「执行前策略 + 内核隔离」的组合',
    },
    {
      dimension: '扩展方式',
      codex: '固定内置工具 + MCP / Skills / Hooks / 多代理注册表 / Code Mode',
      others: 'DSH 走「万物接插件」；DeepAgents 走中间件栈；OpenCode 走 plugin + automation',
      why: 'Codex 保守：核心安全面内置，扩展经声明式配置文件（config.toml / requirements.toml）约束',
    },
    {
      dimension: '会话与恢复',
      codex: 'Rollout JSONL 逐条落盘，可按 thread 恢复、fork、回放',
      others: 'OpenCode session 持久化；DeepAgents 检查点由 LangGraph 管；DeerFlow snapshot.py',
      why: 'JSONL 追加写让「崩溃后恢复」「分叉实验」成本最低，也天然可做评测数据集',
    },
    {
      dimension: '多前端',
      codex: 'app-server JSON-RPC 是唯一后端，TUI / exec 无头 / SDK 都是它的客户端或事件投影',
      others: 'OpenCode 前后端同源；DeepAgents 以 SDK 为主；DSH 通过 rpc.ts',
      why: '把「界面」从「内核」里剥出去，事件日志成为唯一契约，新前端只需实现投影',
    },
  ];

  return {
    lesson:
      '五个 Harness 不是「谁强谁弱」，而是把复杂度放在了不同位置：Codex 放在安全与协议（execpolicy/沙箱/审批/事件流/JSONL rollout），OpenCode 放在权限规则与会话，DeepAgents 放在中间件栈并复用 LangGraph，DSH 放在插件化内核，DeerFlow 放在上下文信任边界与 HITL 审批。面试时先说「把复杂度放哪」，再给机制与代价。',
    codexFacts,
    harnesses,
    contrasts,
    modelCounts: { harnesses: harnesses.length, contrasts: contrasts.length, layers: codexFacts.harnessLayers.length },
  };
}