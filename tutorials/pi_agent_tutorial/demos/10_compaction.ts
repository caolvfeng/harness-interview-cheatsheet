/**
 * demo 10：上下文压缩 —— token 估算、阈值判断、结构化摘要替换旧消息。
 * 运行：npm run demo:10
 */

import {
  MockLLM,
  compactMessages,
  createModel,
  createSystemMessage,
  createUserMessage,
  createAssistantMessage,
  estimateContextTokens,
  shouldCompact,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const model = createModel({ id: 'compact-demo', contextWindow: 160, maxTokens: 64 });
  const messages = [
    createSystemMessage('你是工程助手。'),
    createUserMessage('第一轮：把统计脚本改成支持空数组。'.repeat(3)),
    createAssistantMessage([{ type: 'text', text: '已分析 stats.ts，average 与 max 在空数组时会返回 NaN。' }]),
    createUserMessage('第二轮：补充测试并说明改动。'.repeat(3)),
    createAssistantMessage([{ type: 'text', text: '已补 3 个测试，并记录输入边界。' }]),
    createUserMessage('第三轮：最后跑一遍检查。'),
    createAssistantMessage([{ type: 'text', text: '检查已通过。' }]),
  ];
  const before = estimateContextTokens(messages);
  log(`压缩前估算 token: ${before}`);
  log(`shouldCompact(window=160, reserve=20): ${shouldCompact(before, model.contextWindow, { reserveTokens: 20, keepRecentMessages: 2 })}`);

  const llm = new MockLLM([
    { text: '## 目标\n改造 stats.ts 空数组行为\n## 已完成\n分析、补测试、说明改动\n## 待办与下一步\n跑检查并汇总' },
  ]);
  const result = await compactMessages({
    messages,
    model,
    streamFn: llm.streamFn,
    settings: { reserveTokens: 20, keepRecentMessages: 2 },
  });
  log(`compacted=${result.compacted} reason=${result.reason}`);
  log(`压缩前 ${result.tokensBefore} → 压缩后 ${result.tokensAfter}`);
  log(`摘要首行: ${result.summary?.split('\n')[0]}`);
  log(`压缩后消息角色: ${result.messages.map((m) => m.role).join(' → ')}`);
  log(`摘要请求携带旧消息条数（含提示词 1 条）: ${llm.requests[0].messages.length}`);
  log(`保留最近消息内容含"第三轮": ${result.messages.some((m) => m.role === 'user' && m.content.includes('第三轮'))}`);
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}