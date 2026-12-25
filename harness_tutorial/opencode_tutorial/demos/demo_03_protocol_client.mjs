// 第 3 章：协议即契约——路由表是唯一事实来源，客户端只是它的投影。
import { createMiniOpenCode, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '03_protocol_client';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();

  // 由路由表“生成”一个类型化客户端：真实仓库的 packages/client 也是 bun run generate 产出的。
  const methods = rt.router.methods().sort();
  const sdk = Object.fromEntries(methods.map((method) => [method.replaceAll('.', '_'), (params) => rt.router.call(method, params)]));

  const created = await sdk.session_create({ title: 'contract', model: 'scripted/x' });
  const fetched = await sdk.session_get({ id: created.result.id });
  const notFound = await rt.router.call('session.doesNotExist', {});

  return {
    endpointGroups: [...new Set(methods.map((m) => m.split('.')[0]))],
    methodCount: methods.length,
    generatedClientKeys: Object.keys(sdk).length,
    created,
    fetched,
    notFound,
    lesson: 'HTTP 契约（18 组 endpoint）是唯一事实来源；客户端、SDK、嵌入式模式都由它派生',
  };
}