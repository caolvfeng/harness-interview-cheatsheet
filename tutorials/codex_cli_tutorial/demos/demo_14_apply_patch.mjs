// 第 14 章：apply_patch——补丁语法、解析与写入。
// 用最小学会：Add/Update/Delete 三类 hunk、原子性落盘、上下文不匹配/删除不存在/越权写入三条失败路径，以及端到端经 loop 调用。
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
import { parsePatch, applyPatch } from '../mini_codex/patch.ts';
import { registerBuiltinTools } from '../mini_codex/tool_router.ts';
import { VirtualShell } from '../mini_codex/shell.ts';

const OK_PATCH = `*** Begin Patch
*** Add File: docs/new.txt
+created by patch
*** Update File: a.txt
 line1
-line2
+line-two
 line3
*** Delete File: keep.txt
*** End Patch`;

const BAD_CONTEXT = `*** Begin Patch
*** Update File: a.txt
 does-not-exist
-old
+new
*** End Patch`;

const BAD_DELETE = `*** Begin Patch
*** Delete File: missing.txt
*** End Patch`;

const DENIED_PATCH = `*** Begin Patch
*** Add File: docs/second.txt
+should not persist
*** Update File: /etc/evil.txt
+escape attempt
*** End Patch`;

export const name = '14_apply_patch';

export async function run() {
  resetIdCounter();

  // (a) 解析：纯语法层，不碰磁盘。
  const parsed = parsePatch(OK_PATCH);

  // (b) 正常落盘：Add + Update + Delete 一次成功。
  const fs = new VirtualFS({
    '/workspace/a.txt': 'line1\nline2\nline3',
    '/workspace/keep.txt': 'keep me',
  });
  const applied = applyPatch(fs, OK_PATCH, '/workspace');

  // (c) 失败路径一：上下文不匹配。
  const failContext = applyPatch(fs, BAD_CONTEXT, '/workspace');

  // (d) 失败路径二：删除不存在文件。
  const failDelete = applyPatch(fs, BAD_DELETE, '/workspace');

  // (e) 失败路径三：check 拒绝写越界路径；原子回滚——前一个 Add 也不能落盘。
  const beforeDenied = Object.keys(fs.files).sort();
  const check = (absPath) =>
    absPath.startsWith('/etc') ? { allowed: false, reason: 'outside workspace' } : { allowed: true };
  const failDenied = applyPatch(fs, DENIED_PATCH, '/workspace', check);
  const afterDenied = Object.keys(fs.files).sort();

  // (f) 端到端：经 loop 让模型发起 apply_patch 工具调用。
  const sharedFs = new VirtualFS();
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const registry = new ToolRegistry();
  const shell = new VirtualShell({ fs: sharedFs, cwd: '/workspace' });
  registerBuiltinTools(registry, {
    shell,
    checkWriteFor: (ctx) => (absPath) =>
      absPath.startsWith(ctx.cwd) ? { allowed: true } : { allowed: false, reason: 'outside thread cwd' },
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
              patch: '*** Begin Patch\n*** Add File: loop.txt\n+hello from loop\n*** End Patch',
            },
          },
        ],
      },
      { text: 'patched via loop' },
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
  const outcome = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'add a file via patch' }] });
  const fileChangeItems = store.items(thread.id).filter((item) => item.type === 'file_change');

  return {
    parse: {
      ok: parsed.ok,
      opKinds: parsed.ops?.map((op) => `${op.kind}:${op.path}`),
    },
    apply: {
      ok: applied.ok,
      changes: applied.changes,
      output: applied.output,
      files: fs.snapshot(),
    },
    failures: {
      badContext: { ok: failContext.ok, error: failContext.error },
      badDelete: { ok: failDelete.ok, error: failDelete.error },
      denied: {
        ok: failDenied.ok,
        error: failDenied.error,
        rolledBack: JSON.stringify(beforeDenied) === JSON.stringify(afterDenied),
        persistedBefore: beforeDenied,
        persistedAfter: afterDenied,
      },
    },
    loop: {
      status: outcome.status,
      toolCalls: outcome.toolCalls,
      fileChanges: fileChangeItems.map((item) => ({ success: item.success, changes: item.changes })),
      persistedFiles: sharedFs.snapshot(),
      patchEvents: events.byType('patch_apply_end').map((event) => event.data),
    },
    lesson: 'apply_patch 先在副本上算完所有 hunk，任一 op 上下文不匹配、目标缺失或被沙箱拒绝，整个补丁都不落盘；成功后才一次性提交 changes 与摘要回传给模型',
  };
}
