import { createMiniDsh } from '../mini_dsh/runtime.ts';
import { VirtualShellProvider } from '../mini_dsh/shell.ts';

export const name = '13_FS_Shell_PTY';

export async function run() {
  const ctx = await createMiniDsh();
  ctx.fs.write('/workspace/notes.txt', 'hello files');
  const removeShell = ctx.shell.setProvider(new VirtualShellProvider(ctx.fs));
  ctx.terminals.open('pty-1');
  ctx.terminals.write('pty-1', 'ls');
  const cat = await ctx.shell.execute('cat /workspace/notes.txt');
  const ls = await ctx.shell.execute('ls /workspace');
  removeShell();
  return {
    file: ctx.fs.read('/workspace/notes.txt'),
    cat,
    ls,
    pty: ctx.terminals.read('pty-1'),
  };
}
