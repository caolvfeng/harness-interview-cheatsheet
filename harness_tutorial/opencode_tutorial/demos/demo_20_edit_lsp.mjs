// 第 20 章：edit 精确替换的失败语义、patch、假 LSP 诊断、worktree。
import { createMiniOpenCode, applyEdit, applyPatch, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '20_edit_lsp';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/src/app.ts': 'export function add(a, b) {\n  return a - b;\n}\n\nexport const VERSION = 1;\nexport const OTHER = 1;\n',
    },
    lspRules: [
      { test: (path, content) => path.endsWith('app.ts') && content.includes('return a - b;'), message: 'TS2322: add() 看起来在做减法，请确认', severity: 'error' },
    ],
  });
  const fs = rt.fs;
  const before = rt.lsp.diagnose(fs).map((d) => `${d.severity}:${d.message}`);

  // edit：oldString 精确替换，成功后诊断消失
  const fixed = applyEdit(fs, 'src/app.ts', 'return a - b;', 'return a + b;');
  const after = rt.lsp.diagnose(fs).map((d) => `${d.severity}:${d.message}`);

  // edit：多处匹配且未声明 replaceAll → 拒绝写入
  const ambiguous = applyEdit(fs, 'src/app.ts', 'export const', 'export let');

  // patch：GPT 路径的补丁语法，一次改多个文件
  const patch = [
    '*** Begin Patch',
    '*** Add File: src/util.ts',
    '+export const double = (n: number) => n * 2;',
    '*** Update File: src/app.ts',
    '-export const VERSION = 1;',
    '+export const VERSION = 2;',
    '*** End Patch',
  ].join('\n');
  const patched = applyPatch(fs, patch);
  const patchCheck = { hasUtil: fs.exists('/project/src/util.ts'), versionLine: fs.read('/project/src/app.ts').split('\n').find((line) => line.includes('VERSION')) };

  // worktree：隔离工作树（Code Mode 的 opencode 命名空间工具）
  const created = rt.worktree.create('fix-1');
  const listed = rt.worktree.list();
  rt.fs.write('/worktrees/fix-1/src/app.ts', '// modified inside worktree');
  const mainUntouched = fs.read('/project/src/app.ts').includes('return a + b;');
  const removed = rt.worktree.remove('fix-1');

  return {
    diagnosticsBefore: before,
    editFixed: { ok: fixed.ok, replacements: fixed.replacements, diagnosticsAfter: after },
    ambiguousEdit: { ok: ambiguous.ok, error: ambiguous.error },
    patch: { ok: patched.ok, changed: patched.changed, ...patchCheck },
    worktree: { created, listed, mainUntouched, removed },
    lesson: 'edit 多处匹配默认拒绝；patch 用补丁语法批量改；LSP 诊断与 formatter 是“编辑→诊断→再编辑”反馈回路的一环',
  };
}