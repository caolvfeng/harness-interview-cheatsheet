import { Context } from '../mini_dsh/context.ts';

export const name = '01_插件生命周期';

export async function run() {
  const ctx = Context.createRoot();
  const transitions = [];
  const plugin = {
    name: 'lifecycle-demo',
    apply(pluginCtx) {
      transitions.push(pluginCtx.fiber.state);
      pluginCtx.effect(() => {
        const marker = { alive: true };
        return () => {
          marker.alive = false;
        };
      }, 'marker');
      transitions.push(pluginCtx.fiber.state);
      return () => transitions.push('disposed');
    },
  };

  const dispose = await ctx.plugin(plugin);
  const before = { transitions, state: ctx.fiber.state };
  await dispose();
  return {
    before,
    after: { transitions },
  };
}
