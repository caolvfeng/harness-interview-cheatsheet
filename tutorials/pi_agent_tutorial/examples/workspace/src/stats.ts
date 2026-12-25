/**
 * 示例待审查代码：故意留下几处典型问题，配合 .pi/skills/code-review 技能练习。
 * 运行：node --experimental-strip-types examples/workspace/src/stats.ts
 */

/** 求平均值：空数组会返回 NaN，而不是显式报错或返回 0。 */
export function average(numbers: number[]): number {
  let sum = 0;
  for (const n of numbers) sum += n;
  return sum / numbers.length;
}

/** 求最大值：输入为空时返回 -Infinity，调用方很难察觉。 */
export function max(numbers: number[]): number {
  let best = -Infinity;
  for (const n of numbers) {
    if (n > best) best = n;
  }
  return best;
}

if (process.argv[1] && process.argv[1].endsWith('stats.ts')) {
  console.log('average([1,2,3]) =', average([1, 2, 3]));
  console.log('average([]) =', average([]));
  console.log('max([]) =', max([]));
}