/**
 * JSONL 分帧（对照 pi-coding-agent/src/modes/rpc/jsonl.ts）。
 *
 * 关键点：分帧只认 LF（\n）。Node 的 readline 会把 U+2028 / U+2029 也当换行，
 * 而这两个字符在 JSON 字符串里是合法的，会被错误切行——所以官方刻意手写分帧。
 */

import { StringDecoder } from 'node:string_decoder';
import type { Readable } from 'node:stream';

/** 序列化一条严格 JSONL 记录：JSON + LF。 */
export function serializeJsonLine(value: unknown): string {
  return `${JSON.stringify(value)}\n`;
}

/**
 * 给一个可读流挂上逐行读取器。返回一个解绑函数。
 * 用 StringDecoder 处理“多字节 UTF-8 字符被拆在两个 chunk 之间”的情况。
 */
export function attachJsonlLineReader(stream: Readable, onLine: (line: string) => void): () => void {
  const decoder = new StringDecoder('utf8');
  let buffer = '';

  const emitLine = (line: string) => {
    onLine(line.endsWith('\r') ? line.slice(0, -1) : line);
  };

  const onData = (chunk: string | Buffer) => {
    const text = typeof chunk === 'string' ? chunk : decoder.write(chunk);
    // 只扫描新到达的文本，超长行分多个 chunk 到达时不会被反复重扫
    let start = 0;
    for (let newlineIndex = text.indexOf('\n'); newlineIndex !== -1; newlineIndex = text.indexOf('\n', start)) {
      const line = buffer + text.slice(start, newlineIndex);
      buffer = '';
      start = newlineIndex + 1;
      emitLine(line);
    }
    buffer += text.slice(start);
  };

  const onEnd = () => {
    const line = buffer + decoder.end();
    buffer = '';
    if (line.length > 0) emitLine(line);
  };

  stream.on('data', onData);
  stream.on('end', onEnd);

  return () => {
    stream.off('data', onData);
    stream.off('end', onEnd);
  };
}