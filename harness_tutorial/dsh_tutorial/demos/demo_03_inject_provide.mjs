import { Context } from '../mini_dsh/context.ts';

export const name = '03_inject与provide';

export async function run() {
  const ctx = Context.createRoot();
  const order = [];
  const consumer = {
    name: 'consumer',
    inject: ['feature'],
    apply(pluginCtx) {
      order.push(`consumer:${pluginCtx.feature.name}`);
      pluginCtx.provide('consumerResult', { ok: true });
    },
  };
  const provider = {
    name: 'provider',
    apply(pluginCtx) {
      order.push('provider:pending');
      pluginCtx.provide('feature', { name: 'reusable-feature' });
      order.push('provider:active');
    },
  };

  const consumerPromise = ctx.plugin(consumer);
  const disposeProvider = await ctx.plugin(provider);
  const disposeConsumer = await consumerPromise;
  const result = { order, services: ctx.listServices().map((item) => item.name) };
  await disposeConsumer();
  await disposeProvider();
  return result;
}
