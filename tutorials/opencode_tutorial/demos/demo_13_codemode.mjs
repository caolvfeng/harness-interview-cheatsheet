// 第 13 章：Code Mode——2000 token 的工具目录预算、search()、execute 里写 JS。
import { createMiniOpenCode, ScriptedProvider, Tool, buildCatalog, runCodeMode, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '13_codemode';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();

  // 往注册表塞 60 个插件工具：插件工具默认 codemode=true，不进原生工具列表，只进目录
  for (let i = 1; i <= 60; i += 1) {
    const id = String(i).padStart(2, '0');
    rt.registry.register(Tool.make({
      name: `docs_search_${id}`,
      namespace: 'docs',
      codemode: true,
      description: `Search internal docs shard ${id} and return up to five matching passages with citations, titles, section anchors and last-updated timestamps for ranking`,
      input: { type: 'object', properties: { q: { type: 'string' } } },
      execute: (input) => `shard ${id} results for "${input.q}": doc-${id}.md`,
    }));
  }

  const session = rt.store.create({ title: 'codemode', model: 'scripted/x' });
  const rules = rt.runner.effectiveRules(session);
  const snapshot = rt.registry.snapshot({ rules, model: session.model });
  const codeTools = snapshot.filter((tool) => tool.codemode);
  const catalog = buildCatalog(codeTools, 2000);

  // 1) 通过 execute 工具跑一段模型写的 JS
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'execute', input: { code: 'const out = await tools.docs.search_07({ q: "hooks" });\nreturn out;' } }] },
      { toolCalls: [{ name: 'execute', input: { code: 'return search("shard 42").slice(0, 2);' } }] },
      { toolCalls: [{ name: 'execute', input: { code: 'return "x".repeat(5000);' } }] },
      { toolCalls: [{ name: 'execute', input: { code: 'throw new Error("boom inside codemode");' } }] },
      { text: 'codemode finished' },
    ],
  }));
  await rt.runner.send(session.id, 'run code mode demos');

  const native = rt.registry.snapshot({ rules, model: session.model }).filter((tool) => !tool.codemode).map((tool) => tool.name);
  const executeResults = rt.store.get(session.id).messages
    .flatMap((message) => message.parts)
    .filter((part) => part.type === 'tool_result')
    .map((part) => ({ isError: Boolean(part.isError), output: part.output.length > 90 ? `${part.output.slice(0, 24)}…[truncated display]…${part.output.slice(-24)}` : part.output, outputLength: part.output.length }));

  const direct = await runCodeMode('return tools.docs.search_07({ q: "x" });', { tools: codeTools, call: async (name, input) => `called ${name} ${JSON.stringify(input)}` });

  return {
    catalog: { truncated: catalog.truncated, listed: catalog.listed, omitted: catalog.omitted, hasSearchHint: catalog.text.includes('search('), firstLines: catalog.text.split('\n').slice(0, 3) },
    nativeToolList: native, // 60 个 docs 工具不在里面；execute 在
    executeResults,
    directCall: direct,
    lesson: 'Code Mode 把“N 个工具定义”换成“一段说明 + 一个 execute 工具”；目录放不下就靠 search()，结果字符串统一截断',
  };
}