import { Context } from '../mini_dsh/context.ts';
import { ProfileLoader } from '../mini_dsh/profile.ts';

export const name = '02_Profile插件树';

export async function run() {
  const ctx = Context.createRoot();
  const loader = new ProfileLoader();
  loader.register('alpha', {
    name: 'alpha',
    apply(pluginCtx) {
      pluginCtx.provide('alpha', { value: 'A' });
    },
  });
  loader.register('beta', {
    name: 'beta',
    inject: ['alpha'],
    apply(pluginCtx) {
      pluginCtx.provide('beta', { inherited: pluginCtx.alpha.value });
    },
  });

  const profile = {
    id: 'demo-profile',
    entries: [
      { id: 'row-alpha', plugin: 'alpha' },
      { id: 'row-beta', plugin: 'beta' },
      { id: 'row-disabled', plugin: 'alpha', disabled: true },
    ],
  };

  const disposers = await loader.mount(ctx, profile);
  const mounted = {
    alpha: ctx.alpha,
    beta: ctx.beta,
    serviceCount: ctx.listServices().length,
  };
  for (const dispose of disposers) await dispose();
  return { profile, mounted, afterUnmount: ctx.listServices() };
}
