// 第 0.2 / 0.3 / 1 章相关：util 的确定性工具与 protocol 的队列/事件日志。
import test from 'node:test';
import assert from 'node:assert/strict';
import {
  resetIdCounter,
  nextId,
  now,
  sha,
  approxTokens,
  truncateMiddle,
  matchesGlob,
  stableStringify,
  FIXED_EPOCH,
  SubmissionQueue,
  EventLog,
} from '../mini_codex/index.ts';

test('nextId 在 resetIdCounter 后从零开始，同序调用得到同样 ID', () => {
  resetIdCounter();
  const first = [nextId('thr'), nextId('turn'), nextId('item')];
  resetIdCounter();
  const second = [nextId('thr'), nextId('turn'), nextId('item')];
  assert.deepEqual(first, ['thr_0001', 'turn_0002', 'item_0003']);
  assert.deepEqual(first, second);
});

test('now 以固定纪元为起点，每次调用推进 1 秒', () => {
  resetIdCounter();
  const a = now();
  const b = now();
  assert.equal(a, FIXED_EPOCH);
  assert.equal(Date.parse(b) - Date.parse(a), 1000);
});

test('sha 对内容敏感且稳定', () => {
  assert.equal(sha('same'), sha('same'));
  assert.notEqual(sha('a'), sha('b'));
  assert.match(sha('x'), /^[0-9a-f]{8}$/);
});

test('approxTokens 按 4 字符 1 token 向上取整，truncateMiddle 保留头尾', () => {
  assert.equal(approxTokens(''), 0);
  assert.equal(approxTokens('abcd'), 1);
  assert.equal(approxTokens('abcde'), 2);
  const text = 'HEAD' + 'x'.repeat(200) + 'TAIL';
  const cut = truncateMiddle(text, 40);
  assert.ok(cut.length <= 40);
  assert.ok(cut.startsWith('HEAD'));
  assert.ok(cut.endsWith('TAIL'));
  assert.ok(cut.includes('[truncated]'));
});

test('matchesGlob 支持 * 与 ?，且把正则元字符当字面量', () => {
  assert.equal(matchesGlob('*.env', 'prod.env'), true);
  assert.equal(matchesGlob('*.env', '.env.local'), false);
  assert.equal(matchesGlob('*.env', 'config.yaml'), false);
  assert.equal(matchesGlob('src/*.ts', 'src/a.ts'), true);
  assert.equal(matchesGlob('src/*.ts', 'src/a/b.ts'), false);
  assert.equal(matchesGlob('a.b', 'axb'), false);
});

test('stableStringify 不受 key 顺序影响', () => {
  assert.equal(stableStringify({ b: 1, a: { d: 2, c: [1, { y: 1, x: 2 }] } }), stableStringify({ a: { c: [1, { x: 2, y: 1 }], d: 2 }, b: 1 }));
});

test('SubmissionQueue 先进先出，drain 一次取空并清空', () => {
  const queue = new SubmissionQueue('thr_0001');
  queue.submit({ type: 'user_input', items: [{ type: 'text', text: '1' }] });
  queue.submit({ type: 'interrupt' });
  assert.equal(queue.size(), 2);
  assert.equal(queue.peek().type, 'user_input');
  const drained = queue.drain();
  assert.deepEqual(drained.map((op) => op.type), ['user_input', 'interrupt']);
  assert.equal(queue.size(), 0);
  assert.deepEqual(queue.drain(), []);
});

test('EventLog：seq 单增、since 按游标与线程过滤、subscribe 可取消', () => {
  resetIdCounter();
  const log = new EventLog();
  const seenSeqs = [];
  const unsubscribe = log.subscribe((event) => seenSeqs.push(event.seq));
  const first = log.emit('thr_0001', 'thread_started', { cwd: '/workspace' });
  log.emit('thr_0001', 'turn_started', { turnIndex: 1 }, 'turn_0002');
  log.emit('thr_0002', 'turn_started', { turnIndex: 1 }, 'turn_0005');
  unsubscribe();
  log.emit('thr_0001', 'turn_completed', { status: 'completed' }, 'turn_0002');

  assert.equal(first.seq, 1);
  assert.deepEqual(seenSeqs, [1, 2, 3]);
  assert.deepEqual(log.since(1).map((event) => event.seq), [2, 3, 4]);
  assert.deepEqual(log.since(1, 'thr_0001').map((event) => event.type), ['turn_started', 'turn_completed']);
  assert.equal(log.byType('turn_started').length, 2);
  assert.equal(log.byType('turn_started', 'thr_0002').length, 1);
  assert.equal(log.lastSeq(), 4);
});