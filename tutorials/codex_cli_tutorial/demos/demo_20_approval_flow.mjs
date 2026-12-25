// 第 20 章：审批流——策略判定、responder 即时结算、会话内复用（saved）与无 responder 异步拒绝
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ThreadManager,
  VirtualFS,
  ScriptedModel,
  toolOk,
  toolError,
} from '../mini_codex/index.ts';
import { ApprovalService, approvalModeFor } from '../mini_codex/approval.ts';

function makeHarness({ policy, sandbox, responder }) {
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();
  const svc = new ApprovalService({ events, policy, sandbox, responder });

  const manager = new ThreadManager({
    store,
    events,
    models,
    tools,
    approvals: { resolve: (requestId, decision) => svc.resolve(requestId, decision) },
    toolContext: (thread, turn, call) => ({
      threadId: thread.id,
      turnId: turn.id,
      callId: call.callId,
      cwd: thread.cwd,
      fs: new VirtualFS(),
      sandbox: thread.sandbox,
      approvalPolicy: thread.approvalPolicy,
      emit: (type, data) => events.emit(thread.id, type, data, turn.id),
      requestApproval: (prompt) => svc.ask(thread.id, turn.id, prompt),
      services: {},
    }),
  });

  // 自定义需要审批的工具：先走审批，被拒就回工具错误。
  tools.register(
    {
      name: 'risky_shell',
      description: '一条需要审批的命令（教学替身）。',
      kind: 'shell',
      inputSchema: {
        type: 'object',
        properties: {
          command: { type: 'string' },
          reason: { type: 'string' },
          source: { type: 'string' },
        },
        required: ['command'],
      },
    },
    async (args, ctx) => {
      const decision = await ctx.requestApproval({
        kind: 'command',
        command: String(args.command ?? ''),
        reason: String(args.reason ?? 'needs approval'),
        source: args.source === undefined ? undefined : String(args.source),
      });
      if (decision === 'denied' || decision === 'abort') return toolError(`approval ${decision}`);
      return toolOk(`executed: ${args.command}`);
    },
  );

  return { events, store, models, tools, svc, manager };
}

function waitTick() {
  return new Promise((resolve) => setImmediate(resolve));
}

function summarizeRequests(svc) {
  return svc.requests.map((req) => ({
    requestId: req.requestId,
    kind: req.kind,
    subject: req.subject,
    decision: req.decision,
    decidedBy: req.decidedBy,
    source: req.source,
  }));
}

export const name = '20_approval_flow';

export async function run() {
  resetIdCounter();

  // ---- 策略 × 场景 → 模式表 ----
  const scenarios = [
    { label: '普通命令', prompt: { kind: 'command', command: 'npm test', reason: 'run tests' } },
    { label: '只读工具', prompt: { kind: 'tool', source: 'read-only', reason: 'read file' } },
    { label: '突破沙箱写工作区外', prompt: { kind: 'command', command: 'cp a.txt /etc/', reason: 'bypass sandbox', source: 'sandbox-bypass' } },
  ];
  const policies = ['untrusted', 'on-failure', 'on-request', 'never'];
  const modeTable = [];
  for (const policy of policies) {
    for (const scenario of scenarios) {
      modeTable.push({
        policy,
        scenario: scenario.label,
        mode: approvalModeFor(policy, scenario.prompt, 'workspace-write'),
      });
    }
  }

  // ---- 场景 A：on-request + responder 自动批准；第二次同前缀命中 saved ----
  const A = makeHarness({
    policy: 'on-request',
    sandbox: 'workspace-write',
    responder: () => 'approved_for_session',
  });
  const scriptA = new ScriptedModel({
    id: 'script-a',
    models: ['codex-mini'],
    script: [
      { toolCalls: [{ name: 'risky_shell', arguments: { command: 'npm test', reason: 'run unit tests' } }] },
      { toolCalls: [{ name: 'risky_shell', arguments: { command: 'npm test -- --watch', reason: 're-run' } }] },
      { text: 'done' },
    ],
  });
  A.models.register(scriptA);
  const threadA = A.manager.startThread({ approvalPolicy: 'on-request' });
  await A.manager.submit(threadA.id, { type: 'user_input', items: [{ type: 'text', text: '跑测试' }] });
  await A.manager.submit(threadA.id, { type: 'user_input', items: [{ type: 'text', text: '再跑一次' }] });

  // ---- 场景 B：无 responder，挂起后用 approval_decision 结算为 denied ----
  const B = makeHarness({ policy: 'on-request', sandbox: 'workspace-write' });
  const scriptB = new ScriptedModel({
    id: 'script-b',
    models: ['codex-mini'],
    script: [
      { toolCalls: [{ name: 'risky_shell', arguments: { command: 'rm -rf /tmp/x', reason: 'cleanup' } }] },
      { text: 'aborted' },
    ],
  });
  B.models.register(scriptB);
  const threadB = B.manager.startThread({ approvalPolicy: 'on-request' });
  const chainB = B.manager.submit(threadB.id, { type: 'user_input', items: [{ type: 'text', text: '清理临时目录' }] });
  await waitTick();
  await waitTick();
  const pendingReq = B.events.byType('approval_requested').at(-1);
  await B.manager.submit(threadB.id, { type: 'approval_decision', requestId: pendingReq.data.requestId, decision: 'denied' });
  await chainB;

  // ---- 场景 C：never 策略——需要问时直接 denied，decidedBy='policy' ----
  const C = makeHarness({ policy: 'never', sandbox: 'workspace-write' });
  const scriptC = new ScriptedModel({
    id: 'script-c',
    models: ['codex-mini'],
    script: [
      { toolCalls: [{ name: 'risky_shell', arguments: { command: 'npm test', reason: 'run tests' } }] },
      { text: 'done' },
    ],
  });
  C.models.register(scriptC);
  const threadC = C.manager.startThread({ approvalPolicy: 'never' });
  await C.manager.submit(threadC.id, { type: 'user_input', items: [{ type: 'text', text: '跑测试' }] });

  const toolOutputs = (store) => store.items(threadC.id).filter((item) => item.type === 'tool_result').map((item) => item.output);

  return {
    lesson: '审批先由策略判 auto/ask/deny；ask 场景有 responder 即时结算，approved_for_session 记入 saved 供同前缀复用；无 responder 时挂起等待 approval_decision；never 策略需要询问时直接拒绝。',
    modeTable,
    scenarioA: {
      requests: summarizeRequests(A.svc),
      saved: A.svc.saved,
      pending: A.svc.pendingCount(),
    },
    scenarioB: {
      requests: summarizeRequests(B.svc),
      saved: B.svc.saved,
      pending: B.svc.pendingCount(),
      toolOutputs: B.store.items(threadB.id).filter((item) => item.type === 'tool_result').map((item) => item.output),
    },
    scenarioC: {
      requests: summarizeRequests(C.svc),
      pending: C.svc.pendingCount(),
      toolOutputs: toolOutputs(C.store),
    },
  };
}
