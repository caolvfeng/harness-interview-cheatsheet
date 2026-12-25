import { Context } from '../mini_dsh/context.ts';

export const name = '07_卸载自动清理';

export async function run() {
  const ctx = Context.createRoot();
  const disposable = { removed: false };
  const plugin = {
    name: 'cleanup-demo',
    apply(pluginCtx) {
      pluginCtx.effect(() => () => {
        disposable.removed = true;
      }, 'external-resource');
      pluginCtx.on('demo/event', () => undefined);
      pluginCtx.provide('demoService', { ok: true });
    },
  };

  const before = {
    listenerCount: ctx.bus.listenerCount('demo/event'),
    hasService: ctx.has('demoService'),
    effectCount: plugin ? undefined : undefined,
  };
  const dispose = await ctx.plugin(plugin);
  const mounted = {
    listenerCount: ctx.bus.listenerCount('demo/event'),
    hasService: ctx.has('demoService'),
  };
  await dispose();
  return {
    before,
    mounted,
    unmounted: {
      listenerCount: ctx.bus.listenerCount('demo/event'),
      hasService: ctx.has('demoService'),
      resourceRemoved: disposable.removed,
    },
  };
}
