// 第 28 章：录制/回放（http-recorder 的 VCR 思路）+ 分包边界检查，守住“客户端不依赖 core”。
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMiniOpenCode, createClient, resetIdCounter } from '../mini_opencode/index.ts';
import { checkBoundaries } from './demo_04_boundary_check.mjs';

export const name = '28_vcr_boundary';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();
  const server = await rt.listen();

  // ---------- 录制：真实 fetch 发出的每个请求体 + 响应体都进 tape ----------
  const tape = [];
  const recordingFetch = async (url, init) => {
    const response = await fetch(url, init);
    const text = await response.text();
    tape.push({ method: init?.method ?? 'GET', url: String(url).replace(server.baseUrl, 'http://opencode.test'), body: text });
    return new Response(text, { status: response.status, headers: { 'content-type': 'application/json' } });
  };
  const recorder = createClient({ baseUrl: server.baseUrl, fetch: recordingFetch });
  const recorded = [
    await recorder.call('health', {}),
    await recorder.call('agent.list', {}),
    await recorder.call('tool.list', {}),
  ];
  await server.close();

  // ---------- 回放：服务已关，replayFetch 按请求顺序从 tape 取响应，绝不发起真实网络 ----------
  let replayIndex = 0;
  let cacheMisses = 0;
  const replayFetch = async (url) => {
    const normalized = String(url).replace('http://replay.invalid', 'http://opencode.test');
    const entry = tape.find((item) => item.url === normalized);
    if (!entry) { cacheMisses += 1; throw new Error('cache miss'); }
    replayIndex += 1;
    return new Response(entry.body, { status: 200, headers: { 'content-type': 'application/json' } });
  };
  const player = createClient({ baseUrl: 'http://replay.invalid', fetch: replayFetch });
  const replayed = [
    await player.call('health', {}),
    await player.call('agent.list', {}),
    await player.call('tool.list', {}),
  ];
  // 没录过的接口必须暴露为失败而不是偷偷联网
  let missError = null;
  try { await player.call('models.list', {}); } catch (error) { missError = error.message; }

  // ---------- 边界检查 ----------
  const here = dirname(fileURLToPath(import.meta.url));
  const srcDir = join(here, '..', 'mini_opencode');
  const files = {};
  for (const file of readdirSync(srcDir).filter((f) => f.endsWith('.ts'))) files[file] = readFileSync(join(srcDir, file), 'utf8');
  const boundaries = checkBoundaries(files);

  return {
    vcr: {
      tapeLength: tape.length,
      tapeEntries: tape.map((item) => `${item.method} ${new URL(item.url).pathname}`),
      replayIndex,
      recordedEqualsReplayed: JSON.stringify(recorded) === JSON.stringify(replayed),
      realNetworkCalls: 0,
      cacheMisses,
      unrecordedRequestError: missError,
    },
    boundaries,
    lesson: 'VCR 把模型/HTTP 响应固化成磁带，让回归测试离线、确定、可审查；import-boundary 测试保证客户端永远不把 core/runtime 拖进浏览器包',
  };
}