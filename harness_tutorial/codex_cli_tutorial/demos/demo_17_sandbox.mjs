// 第 17 章：沙箱后端——Seatbelt / Landlock+bwrap / Windows RestrictedToken。
// 用最小学会：三档策略展开、路径前缀判定（含 .. 逃逸折叠）、三平台规则渲染，以及越权写入在工具层被拒。
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  VirtualFS,
} from '../mini_codex/index.ts';
import { sandboxPolicyFor, checkWrite, renderPlatformProfile, platformSummaries } from '../mini_codex/sandbox.ts';
import { registerBuiltinTools } from '../mini_codex/tool_router.ts';
import { VirtualShell } from '../mini_codex/shell.ts';

export const name = '17_sandbox';

export async function run() {
  resetIdCounter();

  const policies = {
    readOnly: sandboxPolicyFor('read-only', '/workspace'),
    workspaceWrite: sandboxPolicyFor('workspace-write', '/workspace'),
    dangerFull: sandboxPolicyFor('danger-full-access', '/workspace'),
  };

  const targets = ['/workspace/a.txt', '/workspace/../etc/evil', '/tmp/x'];
  const writeMatrix = Object.fromEntries(
    Object.entries(policies).map(([modeName, policy]) => [
      modeName,
      targets.map((target) => ({ target, ...checkWrite(policy, target) })),
    ]),
  );

  // 三平台规则：以 workspace-write 策略为例，观察 macOS Seatbelt / Linux bwrap+landlock / Windows ACL。
  const platformRules = ['macos', 'linux', 'windows'].map((platform) => ({
    platform,
    profile: renderPlatformProfile(policies.workspaceWrite, '/workspace', platform),
  }));
  const summaries = platformSummaries(policies.workspaceWrite, '/workspace');

  // 端到端：workspace-write 下模型尝试用 apply_patch 写工作区外路径，准入判定拒绝，item success=false。
  const sharedFs = new VirtualFS();
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const registry = new ToolRegistry();
  const shell = new VirtualShell({ fs: sharedFs, cwd: '/workspace' });
  registerBuiltinTools(registry, {
    shell,
    checkWriteFor: (ctx) => (absPath) =>
      absPath.startsWith(ctx.cwd) ? { allowed: true } : { allowed: false, reason: 'outside workspace' },
  });
  const model = new ScriptedModel({
    id: 'scripted',
    models: ['codex-mini'],
    script: [
      {
        toolCalls: [
          {
            name: 'apply_patch',
            arguments: {
              patch: '*** Begin Patch\n*** Add File: /etc/evil.txt\n+escape\n*** End Patch',
            },
          },
        ],
      },
      { text: 'attempt finished' },
    ],
  });
  models.register(model);
  const manager = new ThreadManager({
    store,
    events,
    models,
    tools: registry,
    toolContext: (thread, turn, call) => ({
      threadId: thread.id,
      turnId: turn.id,
      callId: call.callId,
      cwd: thread.cwd,
      fs: sharedFs,
      sandbox: thread.sandbox,
      approvalPolicy: thread.approvalPolicy,
      emit(type, data) {
        events.emit(thread.id, type, data, turn.id);
      },
      async requestApproval() {
        return 'approved';
      },
      services: {},
    }),
  });
  const thread = manager.startThread({ cwd: '/workspace' });
  const outcome = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'try to escape' }] });
  const fileChangeItems = store.items(thread.id).filter((item) => item.type === 'file_change');

  return {
    policies: Object.fromEntries(Object.entries(policies).map(([name, policy]) => [name, { mode: policy.mode, writableRoots: policy.writableRoots, networkAccess: policy.networkAccess, allowedAll: policy.allowedAll ?? false }])),
    writeMatrix,
    platformRules: platformRules.map((entry) => ({ platform: entry.platform, mechanism: entry.profile.mechanism, rules: entry.profile.rules })),
    summaries,
    loop: {
      status: outcome.status,
      toolCalls: outcome.toolCalls,
      fileChanges: fileChangeItems.map((item) => ({ success: item.success, output: item.output, changes: item.changes })),
      persistedFiles: sharedFs.snapshot(),
    },
    lesson: '沙箱策略先展开成可写根与网络档位，再由各平台后端翻译成 Seatbelt S-表达式、bwrap bind mount/landlock 规则或 Windows ACL；路径判定前先折叠 ..，越权写入在工具准入层就被拒，模型收到的是失败结果而不是半截落盘',
  };
}
