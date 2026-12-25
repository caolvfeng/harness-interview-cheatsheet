import { createMiniDsh } from '../mini_dsh/runtime.ts';

export const name = '04_Shell三包替换';

export async function run() {
  const ctx = await createMiniDsh({ withBuiltins: false });
  const providerA = {
    name: 'shell-a',
    execute(command) {
      return { stdout: `A:${command}`, stderr: '', exitCode: 0 };
    },
  };
  const providerB = {
    name: 'shell-b',
    execute(command) {
      return { stdout: `B:${command}`, stderr: '', exitCode: 0 };
    },
  };

  const removeA = ctx.shell.setProvider(providerA);
  const first = await ctx.shell.execute('echo hi');
  removeA();
  const removeB = ctx.shell.setProvider(providerB);
  const second = await ctx.shell.execute('echo hi');
  removeB();
  return {
    definition: 'ShellExecutor { execute(command) }',
    first,
    second,
    activeProvider: ctx.shell.getProviderName(),
  };
}
