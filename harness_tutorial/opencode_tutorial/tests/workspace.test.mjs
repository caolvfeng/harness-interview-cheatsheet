import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { mkdtempSync, existsSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  VirtualFS, applyEdit, parsePatch, applyPatch, FakeLsp, ShellService, createVirtualExecutor,
  PtySession, WorktreeService,
} from '../mini_opencode/index.ts';

describe('VirtualFS 与 edit / patch', () => {
  it('resolve 以 /project 为 cwd，规范 ../ 与绝对路径；write/read/list/exists 一致', () => {
    const fs = new VirtualFS({ '/project/src/a.ts': 'x' });
    assert.equal(fs.cwd, '/project');
    assert.equal(fs.resolve('src/a.ts'), '/project/src/a.ts');
    assert.equal(fs.resolve('../../etc/passwd'), '/etc/passwd');
    fs.write('../../tmp/evil.txt', 'pwn');
    assert.equal(fs.exists('/tmp/evil.txt'), true);
    assert.ok(fs.list('/project/src').includes('/project/src/a.ts'));
    assert.throws(() => fs.read('missing.txt'));
  });

  it('applyEdit：唯一匹配替换成功；0 处或多处未声明 replaceAll 都报错且不写入', () => {
    const fs = new VirtualFS({ '/project/a.ts': 'const a = 1;\nconst b = 1;\n' });
    const ambiguous = applyEdit(fs, 'a.ts', '= 1;', '= 2;');
    assert.equal(ambiguous.ok, false);
    assert.ok(ambiguous.error.includes('2 处'));
    assert.equal(fs.read('/project/a.ts').includes('= 2;'), false);

    const missing = applyEdit(fs, 'a.ts', 'nope', 'x');
    assert.equal(missing.ok, false);

    const all = applyEdit(fs, 'a.ts', '= 1;', '= 2;', true);
    assert.equal(all.ok, true);
    assert.equal(all.replacements, 2);
    assert.equal(fs.read('/project/a.ts'), 'const a = 2;\nconst b = 2;\n');
  });

  it('patch 语法：Add / Update / Delete 三个指令都能生效', () => {
    const fs = new VirtualFS({ '/project/a.ts': 'one\ntwo\n', '/project/old.txt': 'bye' });
    assert.equal(parsePatch('garbage').length, 0);
    assert.equal(parsePatch('*** Add File: x\n+a\n*** End Patch').length, 1);
    assert.equal(applyPatch(fs, 'garbage').ok, false);
    const result = applyPatch(fs, [
      '*** Begin Patch',
      '*** Add File: b.ts',
      '+hello',
      '*** Update File: a.ts',
      '-two',
      '+TWO',
      '*** Delete File: old.txt',
      '*** End Patch',
    ].join('\n'));
    assert.equal(result.ok, true);
    assert.equal(fs.read('/project/b.ts').includes('hello'), true);
    assert.equal(fs.read('/project/a.ts').includes('TWO'), true);
    assert.equal(fs.exists('/project/old.txt'), false);
  });
});

describe('LSP、Shell、PTY、Worktree', () => {
  it('FakeLsp 按规则产出诊断，修复内容后诊断消失', () => {
    const fs = new VirtualFS({ '/project/app.ts': 'return a - b;' });
    const lsp = new FakeLsp([{ test: (path, content) => path.endsWith('ts') && content.includes('a - b'), message: '应该用加法', severity: 'error' }]);
    assert.deepEqual(lsp.diagnose(fs).map((d) => `${d.severity}:${d.message}`), ['error:应该用加法']);
    fs.write('/project/app.ts', 'return a + b;');
    assert.deepEqual(lsp.diagnose(fs), []);
  });

  it('ShellService：虚拟执行器支持 pwd/echo/ls/cat，超时返回 124 + timedOut', async () => {
    const fs = new VirtualFS({ '/project/a.txt': 'alpha' });
    const shell = new ShellService(createVirtualExecutor(fs, { 'npm test': () => ({ stdout: 'PASS', stderr: '', exitCode: 0 }) }));
    assert.equal((await shell.run({ command: 'pwd', cwd: '/project' })).stdout.trim(), '/project');
    assert.equal((await shell.run({ command: 'cat a.txt', cwd: '/project' })).stdout, 'alpha');
    assert.equal((await shell.run({ command: 'npm test', cwd: '/project' })).stdout, 'PASS');
    assert.equal((await shell.run({ command: 'definitely-not-a-cmd', cwd: '/project' })).exitCode, 127);
    const timed = await shell.run({ command: 'sleep 500', cwd: '/project', timeoutMs: 20 });
    assert.equal(timed.timedOut, true);
    assert.equal(timed.exitCode, 124);
    assert.equal(timed.stderr, 'timeout after 20ms\n');
  });

  it('PtySession 逐行执行并保留 transcript', async () => {
    const fs = new VirtualFS({ '/project/a.txt': 'alpha' });
    const pty = new PtySession(fs);
    await pty.write('pwd');
    await pty.write('echo hi');
    await pty.write('unknowncmd');
    const lines = pty.transcript().split('\n');
    assert.equal(lines[0], '$ pwd');
    assert.equal(lines[1], '/project');
    assert.ok(lines.includes('hi'));
    assert.ok(pty.transcript().includes('not found'));
  });

  it('WorktreeService 创建的是隔离副本：改 worktree 不影响主工作区', () => {
    const fs = new VirtualFS({ '/project/src/a.ts': 'main' });
    const worktree = new WorktreeService(fs);
    const created = worktree.create('fix-1');
    assert.equal(created.path, '/worktrees/fix-1');
    fs.write('/worktrees/fix-1/src/a.ts', 'worktree-edit');
    assert.equal(fs.read('/project/src/a.ts'), 'main');
    assert.equal(worktree.list().length, 1);
    assert.equal(worktree.remove('fix-1'), true);
    assert.equal(worktree.list().length, 0);
  });
});

describe('ToolOutputStore 落盘目录的生命周期（保留 7 天语义的教学占位）', () => {
  it('spilled 文件真实写到磁盘', async () => {
    const { ToolOutputStore } = await import('../mini_opencode/index.ts');
    const dir = mkdtempSync(join(tmpdir(), 'mini-oc-spill-'));
    try {
      const store = new ToolOutputStore({ dir, displayPrefix: 'out' });
      const text = Array.from({ length: 2100 }, (_, i) => `l${i}`).join('\n');
      const result = store.process(text);
      assert.equal(result.truncated, true);
      assert.ok(existsSync(join(dir, result.spilledPath.split('/').pop())));
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
});