// 第零篇 0.2：TypeScript 最小语法与「结构体 / 接口」直觉。
// 用 util.ts 的可运行工具与 thread.ts 的 Item 契约，说明类型只在阅读期存在、运行时就是普通对象。
import { resetIdCounter, nextId, now, sha, approxTokens, truncateMiddle, matchesGlob, stableStringify, FIXED_EPOCH } from '../mini_codex/index.ts';

export const name = 'prelude_ts_types';

export async function run() {
  resetIdCounter();

  // 1) 类型擦除：导入的模块在运行时只有值导出，没有任何 interface / type
  const moduleKeys = Object.keys(await import('../mini_codex/util.ts')).sort();

  // 2) 确定性 ID 与时钟：同一次运行里顺序固定，才能写快照
  const ids = [nextId('thr'), nextId('turn'), nextId('item'), nextId('item')];
  const timestamps = [now(), now()];

  // 3) 契约在运行时就是带 type 字段的普通对象（对应 Rust 的 #[serde(tag = "type")] 枚举）
  const item = { id: ids[2], type: 'command_execution', turnId: ids[1], createdAt: timestamps[0], callId: 'call_001_1', command: 'ls', exitCode: 0 };

  // 4) util 里的确定性工具
  const hashA = sha('base instructions v1');
  const hashB = sha('base instructions v2');
  const tokenSample = approxTokens('let me read the file first');
  const truncated = truncateMiddle('HEAD-' + 'x'.repeat(80) + '-TAIL', 30);
  const globResults = {
    '*.env': matchesGlob('*.env', '.env.local'),
    'src/**/*.ts': matchesGlob('src/**/*.ts', 'src/a/b.ts'),
    '精确': matchesGlob('/workspace/*', '/workspace/a/b.txt'),
  };

  return {
    epoch: FIXED_EPOCH,
    utilRuntimeExports: moduleKeys,
    ids,
    timestamps,
    item,
    itemKeysSorted: Object.keys(item).sort(),
    hashes: { a: hashA, b: hashB, differ: hashA !== hashB },
    tokenSample,
    truncated,
    truncatedLength: truncated.length,
    globResults,
    stableStringifyOrderIndependent: stableStringify({ b: 1, a: 2 }) === stableStringify({ a: 2, b: 1 }),
    lesson: 'interface/type 只在阅读期存在，运行时全是普通对象；mini_codex 用「type 字段 + 联合类型」模拟 Rust 的 tagged enum，用固定时钟与递增 ID 换取可写快照的确定性',
  };
}