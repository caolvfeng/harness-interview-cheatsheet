let counter = 0;

/** 生成稳定的教学用 ID，避免 demo 快照中出现随机 UUID。 */
export function createId(prefix = 'id'): string {
  counter += 1;
  return `${prefix}_${counter.toString(16).padStart(4, '0')}`;
}

export function resetIdCounter(): void {
  counter = 0;
}

export function now(): string {
  return '2026-12-23T00:00:00.000Z';
}

export function pretty(value: unknown): string {
  return JSON.stringify(value, null, 2);
}
