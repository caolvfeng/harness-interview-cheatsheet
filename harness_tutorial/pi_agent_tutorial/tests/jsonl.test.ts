import assert from 'node:assert/strict';
import { PassThrough } from 'node:stream';
import { test } from 'node:test';
import { attachJsonlLineReader, serializeJsonLine } from '../src/rpc/jsonl.ts';

const tick = () => new Promise<void>((resolve) => setImmediate(resolve));

test('serializeJsonLine：JSON + LF，U+2028/U+2029 留在字符串内部不产生额外换行', () => {
  const line = serializeJsonLine({ text: 'a\u2028b\u2029c' });
  assert.equal(line.endsWith('\n'), true);
  assert.equal(line.split('\n').length, 2, '整条记录只应有一个换行（行尾）');
  assert.deepEqual(JSON.parse(line), { text: 'a\u2028b\u2029c' });
});

test('分帧只认 LF：U+2028 / U+2029 不会被当成换行（readline 会切错）', async () => {
  const stream = new PassThrough();
  const lines: string[] = [];
  attachJsonlLineReader(stream, (line) => lines.push(line));

  stream.write(serializeJsonLine({ text: '第一行\u2028里还有\u2029特殊分隔符' }));
  stream.write(serializeJsonLine({ text: '第二条' }));
  await tick();

  assert.equal(lines.length, 2);
  assert.deepEqual(JSON.parse(lines[0]), { text: '第一行\u2028里还有\u2029特殊分隔符' });
  assert.deepEqual(JSON.parse(lines[1]), { text: '第二条' });
});

test('多字节 UTF-8 字符被拆在两个 chunk 之间也能正确拼回', async () => {
  const stream = new PassThrough();
  const lines: string[] = [];
  attachJsonlLineReader(stream, (line) => lines.push(line));

  const raw = Buffer.from(serializeJsonLine({ text: '中文😀ÿ' }), 'utf8');
  // 逐字节写入：每个 3/4 字节的汉字或 emoji 都会被拆散
  for (let i = 0; i < raw.length; i++) {
    stream.write(raw.subarray(i, i + 1));
  }
  await tick();

  assert.equal(lines.length, 1);
  assert.deepEqual(JSON.parse(lines[0]), { text: '中文😀ÿ' });
});

test('一个 chunk 里有多行、跨 chunk 的半行、CRLF 行尾、末尾无换行', async () => {
  const stream = new PassThrough();
  const lines: string[] = [];
  attachJsonlLineReader(stream, (line) => lines.push(line));

  stream.write('{"n":1}\n{"n":2}\r\n{"n":');
  await tick();
  assert.deepEqual(lines, ['{"n":1}', '{"n":2}']);

  stream.write('3}\n{"n":4}'); // 最后一行没有换行符
  await tick();
  assert.deepEqual(lines, ['{"n":1}', '{"n":2}', '{"n":3}']);

  stream.end(); // 流结束时把残留缓冲冲刷成最后一行
  await new Promise<void>((resolve) => stream.on('end', () => resolve()));
  await tick();
  assert.deepEqual(lines, ['{"n":1}', '{"n":2}', '{"n":3}', '{"n":4}']);
});

test('解绑函数：之后到达的数据不再回调', async () => {
  const stream = new PassThrough();
  const lines: string[] = [];
  const detach = attachJsonlLineReader(stream, (line) => lines.push(line));

  stream.write('{"a":1}\n');
  await tick();
  detach();
  stream.write('{"a":2}\n');
  stream.end();
  await tick();

  assert.deepEqual(lines, ['{"a":1}']);
});