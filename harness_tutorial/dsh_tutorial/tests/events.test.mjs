import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { EventBus } from '../mini_dsh/events.ts';

describe('EventBus 事件机制', () => {
  it('emit 按注册顺序观察事件', async () => {
    const bus = new EventBus();
    const seen = [];
    bus.on('demo', (payload) => seen.push(`a:${payload}`));
    bus.on('demo', (payload) => seen.push(`b:${payload}`));
    await bus.emit('demo', 1);
    assert.deepEqual(seen, ['a:1', 'b:1']);
  });

  it('waterfall 支持逐层包装和 next 传递', async () => {
    const bus = new EventBus();
    bus.on('wrap', async (payload, next) => next(`${payload}>a`));
    bus.on('wrap', async (payload, next) => next(`${payload}>b`));
    const result = await bus.waterfall('wrap', 'start');
    assert.equal(result, 'start>a>b');
  });

  it('waterfall 监听器不调用 next 时短路', async () => {
    const bus = new EventBus();
    let downstreamCalled = false;
    bus.on('short', async () => 'blocked');
    bus.on('short', async () => {
      downstreamCalled = true;
      return 'downstream';
    });
    const result = await bus.waterfall('short', 'x');
    assert.equal(result, 'blocked');
    assert.equal(downstreamCalled, false);
  });

  it('parallel 并行执行并返回全部结果', async () => {
    const bus = new EventBus();
    bus.on('p', async () => 1);
    bus.on('p', async () => 2);
    const result = await bus.parallel('p');
    assert.deepEqual(result.sort(), [1, 2]);
  });

  it('serial 按顺序传递状态', async () => {
    const bus = new EventBus();
    bus.on('s', (value) => value + 1);
    bus.on('s', (value) => value * 10);
    const result = await bus.serial('s', 1);
    assert.equal(result, 20);
  });

  it('bail 在第一个非空结果处停止', async () => {
    const bus = new EventBus();
    let secondCalled = false;
    bus.on('b', () => undefined);
    bus.on('b', () => {
      secondCalled = true;
      return 'hit';
    });
    bus.on('b', () => 'later');
    const result = await bus.bail('b');
    assert.equal(result, 'hit');
    assert.equal(secondCalled, true);
  });

  it('removeOwner 清理指定 Fiber 的监听器', async () => {
    const bus = new EventBus();
    bus.on('x', () => undefined, 7);
    bus.on('x', () => undefined, 8);
    bus.removeOwner(7);
    assert.equal(bus.listenerCount('x'), 1);
  });

  it('snapshot 输出各事件监听器数量', () => {
    const bus = new EventBus();
    bus.on('a', () => undefined);
    bus.on('b', () => undefined);
    bus.on('b', () => undefined);
    assert.deepEqual(bus.snapshot(), { a: 1, b: 2 });
  });
});
