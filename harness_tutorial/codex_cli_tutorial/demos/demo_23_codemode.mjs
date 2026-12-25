// 第 23 章：Code Mode——工具即代码：沙箱目录预算、tools 代理编排、search 发现、结果截断与异常兜底。
import { resetIdCounter, ToolRegistry, VirtualFS, toolOk } from '../mini_codex/index.ts';
import { CodeModeHost } from '../mini_codex/codemode.ts';

export const name = '23_codemode';

// 构造一个最小工具上下文：真实运行时由 runtime 注入带沙箱/审批的版本。
function makeCtx(callId) {
  return {
    threadId: 'thr_codemode',
    turnId: 'turn_codemode',
    callId,
    cwd: '/workspace',
    fs: new VirtualFS(),
    sandbox: 'workspace-write',
    approvalPolicy: 'on-request',
    emit() {},
    async requestApproval() {
      return 'approved';
    },
    services: {},
  };
}

export async function run() {
  resetIdCounter();
  const registry = new ToolRegistry();

  // 确定性生成 45 个 code_mode 工具：docs_001..docs_045，描述长度一致以便观察目录预算。
  const TOTAL = 45;
  for (let index = 1; index <= TOTAL; index += 1) {
    const name = `docs_${String(index).padStart(3, '0')}`;
    const description = `Documentation entry number ${index}: covers topic ${index} with usage examples, notes and cross references to related sections`;
    registry.register(
      { name, description, kind: 'code_mode', inputSchema: { type: 'object', properties: { q: { type: 'string' } } } },
      async (args) => toolOk(`${name}: answer for "${args.q ?? ''}"`),
    );
  }

  const host = new CodeModeHost({ registry, budgetTokens: 1000, maxResultChars: 500, timeoutMs: 1000 });

  // 1) 目录：预算内能放下的 listed，其余 hidden，truncated 标记是否有遗漏
  const catalog = host.catalog();

  // 2) 四段沙箱代码：正常调用工具 / search 发现 / 超长返回截断 / 抛异常
  const normal = await host.execute(`const r = await tools.docs_001({ q: 'x' }); return r;`, makeCtx('call_n1'));
  const searched = await host.execute(`return search("docs_04");`, makeCtx('call_n2'));
  const long = await host.execute(`return 'x'.repeat(5000);`, makeCtx('call_n3'));
  const broken = await host.execute(`throw new Error('boom');`, makeCtx('call_n4'));

  // 3) install 幂等：重复注册不会出现第二个 execute
  const specFirst = host.install();
  const specSecond = host.install();
  const executeRegistered = registry.has('execute');
  const installIdempotent = specFirst.name === specSecond.name;

  return {
    catalog: {
      totalTools: TOTAL,
      listedCount: catalog.listed.length,
      hiddenCount: catalog.hidden.length,
      truncated: catalog.truncated,
      listedFirstThree: catalog.listed.slice(0, 3),
      hiddenFirstThree: catalog.hidden.slice(0, 3),
      catalogHead: catalog.text.slice(0, 300),
    },
    executions: {
      normal: { ok: normal.ok, result: normal.result, calls: normal.calls, error: normal.error },
      search: { ok: searched.ok, result: searched.result, calls: searched.calls },
      longResult: { ok: long.ok, resultLength: long.result.length, truncated: long.result.length < 5000, head: long.result.slice(0, 20) },
      broken: { ok: broken.ok, result: broken.result, calls: broken.calls, error: broken.error },
    },
    install: { executeRegistered, installIdempotent, toolNames: registry.names().slice(-1) },
    lesson: 'Code Mode 把一批工具打包成一个 execute 沙箱：目录按 token 预算取舍，模型用 tools.<name>(args) 编排、用 search 发现遗漏工具；结果截断与异常都回传成可理解的文本，而不是崩掉整个 turn',
  };
}
