// apply_patch：补丁语法解析 + 原子化写入。对应真实 codex：
//   - codex-rs/apply-patch/src/parser.rs（Begin/Add/Update/Delete/End 标记与 hunk 语法）
//   - codex-rs/apply-patch/src/lib.rs（ApplyPatchFileChange、落盘与错误分类）
//   - codex-rs/apply-patch/src/file_update.rs（上下文定位与新内容推导）
//   - codex-rs/core/src/tools/handlers/apply_patch.rs（工具层：解析 → 校验 → 落盘 → 回传 changes）
// 教学版在 VirtualFS 上操作，先在副本上算完所有改动，任一失败则整体不落盘（原子性）。

import type { VirtualFS } from './workspace.ts';
import type { FileChange } from './thread.ts';

export interface PatchHunk {
  before: string[];
  after: string[];
}

export interface PatchOp {
  kind: 'add' | 'update' | 'delete';
  path: string;
  content?: string;
  hunks?: PatchHunk[];
}

export interface PatchParseResult {
  ok: boolean;
  ops?: PatchOp[];
  error?: string;
}

const BEGIN = '*** Begin Patch';
const END = '*** End Patch';
const ADD = '*** Add File: ';
const UPDATE = '*** Update File: ';
const DELETE = '*** Delete File: ';

function readMarker(line: string): { type: 'begin' | 'end' | 'add' | 'update' | 'delete'; path?: string } | null {
  const trimmed = line.trim();
  if (trimmed === BEGIN) return { type: 'begin' };
  if (trimmed === END) return { type: 'end' };
  if (trimmed.startsWith(ADD)) return { type: 'add', path: trimmed.slice(ADD.length).trim() };
  if (trimmed.startsWith(UPDATE)) return { type: 'update', path: trimmed.slice(UPDATE.length).trim() };
  if (trimmed.startsWith(DELETE)) return { type: 'delete', path: trimmed.slice(DELETE.length).trim() };
  return null;
}

// 严格解析补丁文本。出错时 error 带行号；语法本身合法不代表能落到磁盘（后者由 applyPatch 判定）。
export function parsePatch(text: string): PatchParseResult {
  const lines = text.split(/\r?\n/);
  const ops: PatchOp[] = [];
  let index = 0;

  const first = lines.find((line) => line.trim() !== '');
  if (!first || first.trim() !== BEGIN) {
    return { ok: false, error: 'patch must start with "*** Begin Patch"' };
  }

  while (index < lines.length) {
    const line = lines[index];
    const lineNo = index + 1;
    const trimmed = line.trim();
    if (!trimmed) {
      index += 1;
      continue;
    }
    const marker = readMarker(line);
    if (!marker) {
      return { ok: false, error: `invalid patch line ${lineNo}: "${trimmed.slice(0, 40)}"` };
    }

    if (marker.type === 'begin') {
      index += 1;
      continue;
    }
    if (marker.type === 'end') break;
    if (!marker.path) {
      return { ok: false, error: `missing path at line ${lineNo}` };
    }

    if (marker.type === 'add') {
      const content: string[] = [];
      index += 1;
      while (index < lines.length) {
        const current = lines[index];
        const currentMarker = readMarker(current);
        if (currentMarker && currentMarker.type !== 'add') break;
        if (!current.startsWith('+')) {
          return { ok: false, error: `add-file body expects "+" line at ${index + 1}: "${current.slice(0, 40)}"` };
        }
        content.push(current.slice(1));
        index += 1;
      }
      ops.push({ kind: 'add', path: marker.path, content: content.join('\n') });
      continue;
    }

    if (marker.type === 'delete') {
      ops.push({ kind: 'delete', path: marker.path });
      index += 1;
      continue;
    }

    // update：@@ 为可选定位说明行；' ' 上下文、'-' 删除、'+' 新增。
    const hunks: PatchHunk[] = [];
    let before: string[] = [];
    let after: string[] = [];
    let hasLines = false;
    index += 1;
    while (index < lines.length) {
      const current = lines[index];
      const currentMarker = readMarker(current);
      if (currentMarker && currentMarker.type !== 'update') break;
      if (current.trim().startsWith('@@')) {
        index += 1;
        continue;
      }
      if (current.startsWith(' ')) {
        before.push(current.slice(1));
        after.push(current.slice(1));
        hasLines = true;
      } else if (current.startsWith('-')) {
        before.push(current.slice(1));
        hasLines = true;
      } else if (current.startsWith('+')) {
        after.push(current.slice(1));
        hasLines = true;
      } else {
        return { ok: false, error: `update-file body expects context/"-""/+" line at ${index + 1}: "${current.slice(0, 40)}"` };
      }
      index += 1;
    }
    if (!hasLines) return { ok: false, error: `update-file "${marker.path}" has no hunk lines` };
    hunks.push({ before, after });
    ops.push({ kind: 'update', path: marker.path, hunks });
  }

  if (ops.length === 0) return { ok: false, error: 'patch contains no file operations' };
  return { ok: true, ops };
}

export interface ApplyPatchResult {
  ok: boolean;
  changes: FileChange[];
  error?: string;
  output: string;
}

// 在副本上完成全部校验与计算，成功后才提交到原 fs，保证任一步失败都不留半截改动。
export function applyPatch(
  fs: VirtualFS,
  text: string,
  cwd: string,
  check?: (absPath: string) => { allowed: boolean; reason?: string },
): ApplyPatchResult {
  const parsed = parsePatch(text);
  if (!parsed.ok || !parsed.ops) {
    return { ok: false, changes: [], error: parsed.error, output: '' };
  }

  const copy: Record<string, string> = { ...fs.files };
  const changes: FileChange[] = [];

  for (const op of parsed.ops) {
    const absPath = fs.resolve(op.path, cwd);
    const gate = check ? check(absPath) : { allowed: true };
    if (!gate.allowed) {
      return { ok: false, changes: [], error: `sandbox denied write: ${absPath} (${gate.reason ?? 'not allowed'})`, output: '' };
    }

    if (op.kind === 'add') {
      if (Object.prototype.hasOwnProperty.call(copy, absPath)) {
        return { ok: false, changes: [], error: `add-file: already exists: ${absPath}`, output: '' };
      }
      const added = (op.content ?? '').split('\n').filter((line) => line !== '').length;
      copy[absPath] = op.content ?? '';
      changes.push({ path: absPath, kind: 'add', added, removed: 0 });
      continue;
    }

    if (op.kind === 'delete') {
      if (!Object.prototype.hasOwnProperty.call(copy, absPath)) {
        return { ok: false, changes: [], error: `delete-file: not found: ${absPath}`, output: '' };
      }
      const removed = copy[absPath].split('\n').filter((line) => line !== '').length;
      delete copy[absPath];
      changes.push({ path: absPath, kind: 'delete', added: 0, removed });
      continue;
    }

    // update：逐 hunk 定位上下文并替换；上下文不匹配直接整体失败。
    if (!Object.prototype.hasOwnProperty.call(copy, absPath)) {
      return { ok: false, changes: [], error: `update-file: not found: ${absPath}`, output: '' };
    }
    let currentLines = copy[absPath].split('\n');
    let added = 0;
    let removed = 0;
    for (const hunk of op.hunks ?? []) {
      const at = currentLines.findIndex((_, start) => {
        if (start + hunk.before.length > currentLines.length) return false;
        return hunk.before.every((line, offset) => currentLines[start + offset] === line);
      });
      if (at < 0) {
        return { ok: false, changes: [], error: `update-file: context not found in ${absPath}`, output: '' };
      }
      added += hunk.after.length;
      removed += hunk.before.length;
      currentLines = [...currentLines.slice(0, at), ...hunk.after, ...currentLines.slice(at + hunk.before.length)];
    }
    copy[absPath] = currentLines.join('\n');
    changes.push({ path: absPath, kind: 'update', added, removed });
  }

  // 全部成功：提交副本。
  fs.files = copy;
  const summary = changes
    .map((change) => `${change.kind === 'add' ? 'A' : change.kind === 'delete' ? 'D' : 'M'} ${change.path} (+${change.added}/-${change.removed})`)
    .join('\n');
  return { ok: true, changes, output: summary };
}
