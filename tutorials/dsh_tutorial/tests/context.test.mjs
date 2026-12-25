import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { Context } from '../mini_dsh/context.ts';

describe('Context 服务容器', () => {
  it('创建根上下文并初始化为 root fiber', () => {
    const ctx = Context.createRoot();
    assert.equal(ctx.fiber.name, 'root');
    assert.equal(ctx.fiber.state, 'ACTIVE');
  });

  it('provide 后可通过 get 和属性访问', () => {
    const ctx = Context.createRoot();
    const value = { ok: true };
    ctx.provide('feature', value);
    assert.equal(ctx.get('feature'), value);
    assert.equal(ctx.feature, value);
  });

  it('重复 provide 同名服务会报错', () => {
    const ctx = Context.createRoot();
    ctx.provide('feature', {});
    assert.throws(() => ctx.provide('feature', {}), /已存在/);
  });

  it('卸载 disposer 后服务自动消失', () => {
    const ctx = Context.createRoot();
    const dispose = ctx.provide('feature', { ok: true });
    dispose();
    assert.equal(ctx.has('feature'), false);
    assert.equal(ctx.get('feature'), undefined);
  });

  it('插件获得独立 Fiber 和子 Context', async () => {
    const ctx = Context.createRoot();
    let child;
    const dispose = await ctx.plugin({
      name: 'child',
      apply(pluginCtx) {
        child = pluginCtx;
      },
    });
    assert.notEqual(child, ctx);
    assert.equal(child.fiber.name, 'child');
    assert.equal(child.fiber.state, 'ACTIVE');
    await dispose();
    assert.equal(child.fiber.state, 'DISPOSED');
  });

  it('effect 在插件卸载时按注册信息回收', async () => {
    const ctx = Context.createRoot();
    let alive = false;
    const dispose = await ctx.plugin({
      name: 'effect-plugin',
      apply(pluginCtx) {
        pluginCtx.effect(() => {
          alive = true;
          return () => {
            alive = false;
          };
        });
      },
    });
    assert.equal(alive, true);
    await dispose();
    assert.equal(alive, false);
  });

  it('inject 会等待依赖服务就绪', async () => {
    const ctx = Context.createRoot();
    const order = [];
    const consumerPromise = ctx.plugin({
      name: 'consumer',
      inject: ['feature'],
      apply(pluginCtx) {
        order.push(pluginCtx.feature.value);
      },
    });
    const disposeProvider = await ctx.plugin({
      name: 'provider',
      apply(pluginCtx) {
        pluginCtx.provide('feature', { value: 'ready' });
      },
    });
    const disposeConsumer = await consumerPromise;
    assert.deepEqual(order, ['ready']);
    await disposeConsumer();
    await disposeProvider();
  });

  it('插件 apply 抛错时进入 FAILED 并清理已注册作用', async () => {
    const ctx = Context.createRoot();
    let cleaned = false;
    await assert.rejects(ctx.plugin({
      name: 'failed',
      apply(pluginCtx) {
        pluginCtx.effect(() => () => {
          cleaned = true;
        });
        throw new Error('boom');
      },
    }), /boom/);
    assert.equal(cleaned, true);
  });

  it('disabled 插件不会执行 apply', async () => {
    const ctx = Context.createRoot();
    let called = false;
    const dispose = await ctx.plugin({
      name: 'disabled-plugin',
      disabled: true,
      apply() {
        called = true;
      },
    });
    assert.equal(called, false);
    await dispose();
  });

  it('listServices 列出服务名和所属 Fiber', async () => {
    const ctx = Context.createRoot();
    const dispose = await ctx.plugin({
      name: 'owner',
      apply(pluginCtx) {
        pluginCtx.provide('one', 1);
      },
    });
    assert.deepEqual(ctx.listServices(), [{ name: 'one', ownerId: 1 }]);
    await dispose();
    assert.deepEqual(ctx.listServices(), []);
  });
});
