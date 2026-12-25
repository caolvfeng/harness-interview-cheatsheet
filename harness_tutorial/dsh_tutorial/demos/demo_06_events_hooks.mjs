import { createMiniDsh } from '../mini_dsh/runtime.ts';

export const name = '06_事件Hook治理';

export async function run() {
  const ctx = await createMiniDsh();
  const audit = [];
  ctx.on('tools/pre-execute', async (payload, next) => {
    audit.push(payload.tool.name);
    if (payload.args.block === true) {
      return { ...payload, denied: true, reason: '治理规则命中' };
    }
    return next(payload);
  });
  const allowed = await ctx.tools.execute({
    id: 'call_1',
    name: 'echo',
    arguments: { text: 'ok' },
  });
  const denied = await ctx.tools.execute({
    id: 'call_2',
    name: 'echo',
    arguments: { text: 'blocked', block: true },
  });
  return { audit, allowed, denied };
}
