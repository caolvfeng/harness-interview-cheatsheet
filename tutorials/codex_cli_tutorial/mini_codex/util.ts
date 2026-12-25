// 通用小工具：固定时钟、确定性 ID、哈希、token 估算、截断与 glob。
// 整个 mini_codex 只依赖这里的时间与 ID，所以每次运行输出完全一致，才能写快照。

export const FIXED_EPOCH = '2026-12-24T00:00:00.000Z';

let idCounter = 0;
let clockTick = 0;

// 所有案例与测试在入口调用它，保证 ID 计数与时钟从零开始。
export function resetIdCounter(): void {
  idCounter = 0;
  clockTick = 0;
}

// 真实 codex 的 id 是 UUID v7（ThreadId / TurnId / CallId 各自 newtype）；
// 教学版用「前缀 + 递增序号」代替，既稳定可读又能写快照。
export function nextId(prefix: string, width = 4): string {
  idCounter += 1;
  return `${prefix}_${String(idCounter).padStart(width, '0')}`;
}

// 固定基准时间 + 每次调用推进 1 秒：同一次运行里调用顺序稳定，时间就稳定。
export function now(): string {
  const base = Date.parse(FIXED_EPOCH);
  const current = base + clockTick * 1000;
  clockTick += 1;
  return new Date(current).toISOString();
}

// FNV-1a 32 位哈希，输出 8 位十六进制。用于指令源的变更检测，等价于真实代码里的内容指纹。
export function sha(text: string): string {
  let hash = 0x811c9dc5;
  for (let index = 0; index < text.length; index += 1) {
    hash ^= text.charCodeAt(index);
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash.toString(16).padStart(8, '0');
}

// 粗略 token 估算：4 字符 ≈ 1 token。真实 codex 用模型 tokenizer（tiktoken 一类）精确计数，
// 教学版只需要一个单调、确定、可解释的近似值。
export function approxTokens(text: string): number {
  if (!text) return 0;
  return Math.ceil(text.length / 4);
}

export function clone<T>(value: T): T {
  return structuredClone(value);
}

// 保留头尾、截掉中间：与真实 codex 的 output-truncation 思路一致（头尾信息最有价值）。
export function truncateMiddle(text: string, maxChars: number, marker = '\n…[truncated]…\n'): string {
  if (text.length <= maxChars) return text;
  const budget = Math.max(0, maxChars - marker.length);
  const head = Math.ceil(budget / 2);
  const tail = budget - head;
  return text.slice(0, head) + marker + (tail > 0 ? text.slice(text.length - tail) : '');
}

export function truncateLine(text: string, maxChars: number): string {
  if (text.length <= maxChars) return text;
  return text.slice(0, Math.max(0, maxChars - 1)) + '…';
}

// 把通配符编译成正则：** 跨目录匹配（.*），单 * 只在本段内匹配（[^/]*），? 匹配一个非斜杠字符；
// 其余字符全部转义，避免把路径里的 . 当任意字符。
export function globToRegExp(pattern: string): RegExp {
  let source = '^';
  for (let index = 0; index < pattern.length; index += 1) {
    const char = pattern[index];
    if (char === '*' && pattern[index + 1] === '*') {
      source += '.*';
      index += 1;
    } else if (char === '*') {
      source += '[^/]*';
    } else if (char === '?') {
      source += '[^/]';
    } else {
      source += char.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }
  }
  source += '$';
  return new RegExp(source);
}

export function matchesGlob(pattern: string, value: string): boolean {
  return globToRegExp(pattern).test(value);
}

// 把对象按 key 排序后再序列化，用于比较两个结构是否等价（不受 key 顺序影响）。
export function stableStringify(value: unknown): string {
  if (value === null || typeof value !== 'object') return JSON.stringify(value);
  if (Array.isArray(value)) return '[' + value.map(stableStringify).join(',') + ']';
  const record = value as Record<string, unknown>;
  const keys = Object.keys(record).sort();
  return '{' + keys.map((key) => JSON.stringify(key) + ':' + stableStringify(record[key])).join(',') + '}';
}