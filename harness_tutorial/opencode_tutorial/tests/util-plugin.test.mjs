import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import {
  resetIdCounter, nextId, globToRegExp, estimateTokens, truncate, clone,
  HookBus, Plugin, installPlugin, defineHookPlugin,
} from '../mini_opencode/index.ts';

describe('util：确定性 ID、分词估算与通配符', () => {
  it('resetIdCounter 后 nextId 全局递增，前缀只是标签', () => {
    resetIdCounter();
    assert.equal(nextId('ses'), 'ses_0001');
    assert.equal(nextId('msg'), 'msg_0002');
    assert.equal(nextId('ses'), 'ses_0003');
  });

  it('globToRegExp 支持 * 与 ?，并做整串匹配', () => {
    assert.equal(globToRegExp('*.env').test('.env'), true);
    assert.equal(globToRegExp('*.env.*').test('.env.local'), true);
    assert.equal(globToRegExp('npm *').test('npm run build'), true);
    assert.equal(globToRegExp('npm ?').test('npm ab'), false);
    assert.equal(globToRegExp('*.env').test('a.env.bak'), false);
  });

  it('estimateTokens 按 4 字符/token 估算，truncate 保留前缀并标注省略量', () => {
    assert.equal(estimateTokens('x'.repeat(400)), 100);
    assert.equal(estimateTokens('abc'), 1); // Math.ceil
    const cut = truncate('abcdefghij', 4);
    assert.ok(cut.startsWith('abcd'));
    assert.ok(cut.includes('+6 chars'));
  });

  it('clone 得到深拷贝，改副本不影响原对象', () => {
    const source = { a: { b: [1, 2] } };
    const copy = clone(source);
    copy.a.b.push(3);
    assert.deepEqual(source.a.b, [1, 2]);
  });
});

describe('HookBus 与插件', () => {
  it('同一 hook 按注册顺序执行，后者能看到前者的修改', async () => {
    const hooks = new HookBus();
    hooks.on('tool', 'execute.before', 'p1', (payload) => { payload.order.push('p1'); payload.flag = true; });
    hooks.on('tool', 'execute.before', 'p2', (payload) => { payload.order.push(payload.flag ? 'p2-after-p1' : 'p2-first'); });
    const payload = await hooks.run('tool', 'execute.before', { order: [] });
    assert.deepEqual(payload.order, ['p1', 'p2-after-p1']);
    assert.deepEqual(hooks.calls, ['tool.execute.before']);
  });

  it('解绑钩子后不再被调用', async () => {
    const hooks = new HookBus();
    const off = hooks.on('shell', 'create.before', 'p1', (payload) => { payload.touched = 'p1'; });
    hooks.on('shell', 'create.before', 'p2', (payload) => { payload.touched = payload.touched ?? 'p2'; });
    off();
    const payload = await hooks.run('shell', 'create.before', {});
    assert.equal(payload.touched, 'p2');
    assert.equal(hooks.listeners('shell', 'create.before').length, 1);
  });

  it('Plugin.define + installPlugin 把 ctx.on 绑定到插件 id', () => {
    const hooks = new HookBus();
    const plugin = Plugin.define({ id: 'demo-plugin', setup(ctx) { ctx.on('session', 'context', () => {}); } });
    installPlugin(hooks, plugin);
    const records = hooks.listeners('session', 'context');
    assert.equal(records.length, 1);
    assert.equal(records[0].owner, 'demo-plugin');
  });

  it('defineHookPlugin 是工厂式注册的最短写法', async () => {
    const hooks = new HookBus();
    installPlugin(hooks, defineHookPlugin('counter', (on) => on('tool', 'execute.after', (payload) => { payload.metadata.count = (payload.metadata.count ?? 0) + 1; })));
    const payload = await hooks.run('tool', 'execute.after', { metadata: {} });
    assert.equal(payload.metadata.count, 1);
  });
});