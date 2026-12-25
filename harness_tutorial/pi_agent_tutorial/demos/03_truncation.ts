/**
 * demo 03：三个“教科书不写、线上必踩”的边界 —— 截断保护、maxTurns、abort。
 *
 * 运行：npm run demo:03
 * 观察点：
 *   1. stopReason === 'length' 时，模型给的工具调用参数可能是半截 JSON，一律不执行；
 *   2. maxTurns 是死循环的硬保险丝；
 *   3. abort 之后循环仍会按顺序收尾（turn_end → agent_end → agent_settled）。
 */

import { pathToFileURL } from 'node:url';
import {
  Agent,
  MockLLM,
  createAssistantMessage,
  createTextResult,
  getMessageText,
  type AgentTool,
  type StreamFn,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  // ── ① 截断保护 ──
  log('== ① 截断保护：stopReason=length 的工具调用一律不执行 ==');
  let addCalls = 0;
  const addTool: AgentTool<{ a: number; b: number }> = {
    name: 'add',
    description: '两数相加',
    parameters: { type: 'object', properties: { a: { type: 'number' }, b: { type: 'number' } }, required: ['a', 'b'] },
    async execute(_id, args) {
      addCalls++;
      return createTextResult(String(args.a + args.b));
    },
  };
  const llm1 = new MockLLM([
    { toolCalls: [{ name: 'add', arguments: { a: 1, b: 1 } }], stopReason: 'length' },
    { text: '上一条输出被截断了，我已重新发起完整调用。' },
  ]);
  const agent1 = new Agent({ streamFn: llm1.streamFn, tools: [addTool] });
  const r1 = await agent1.prompt('算一下');
  const tr1 = agent1.getMessages().find((m) => m.role === 'toolResult');
  log(`prompt 结果: status=${r1.status}；模型调用次数: ${llm1.callCount}；工具真正执行次数: ${addCalls}`);
  log(`回灌给模型的 toolResult(isError=${tr1?.role === 'toolResult' && tr1.isError}):`);
  log(`  ${tr1 ? getMessageText(tr1) : '（无）'}`);

  // ── ② maxTurns ──
  log('');
  log('== ② maxTurns：模型陷入“不停调工具”的循环 ==');
  const noopTool: AgentTool = {
    name: 'noop',
    description: '什么也不做',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return createTextResult('ok');
    },
  };
  const llm2 = new MockLLM(Array.from({ length: 10 }, () => ({ toolCalls: [{ name: 'noop', arguments: {} }] })));
  const agent2 = new Agent({ streamFn: llm2.streamFn, tools: [noopTool], maxTurns: 3 });
  const r2 = await agent2.prompt('一直调工具');
  log(`剧本准备了 10 轮，maxTurns=3 → status=${r2.status}；模型调用次数: ${llm2.callCount}`);

  // ── ③ abort ──
  log('');
  log('== ③ abort：流式输出进行到一半被中断 ==');
  // 确定性流：先产出 start，然后一直等到 signal 被 abort，再产出 error(aborted)
  const hangingStream: StreamFn = (_model, _request, options) =>
    (async function* () {
      yield { type: 'start', partial: createAssistantMessage([], { stopReason: 'stop' }) };
      await new Promise<void>((resolve) => {
        if (options?.signal?.aborted) resolve();
        else options?.signal?.addEventListener('abort', () => resolve(), { once: true });
      });
      yield {
        type: 'error',
        message: createAssistantMessage([], { stopReason: 'aborted', errorMessage: '请求已被中断' }),
      };
    })();

  const agent3 = new Agent({ streamFn: hangingStream });
  const eventTypes: string[] = [];
  agent3.subscribe((event) => {
    eventTypes.push(event.type);
    // 模拟用户看到“正在生成…”时按下 Esc
    if (event.type === 'message_start' && event.message.role === 'assistant') agent3.abort();
  });
  const r3 = await agent3.prompt('说一段很长的话');
  const lastAssistant = agent3.getMessages().findLast((m) => m.role === 'assistant');
  log(`prompt 结果: status=${r3.status}；isStreaming=${agent3.isStreaming}`);
  log(`最后一条 assistant 的 stopReason=${lastAssistant?.role === 'assistant' ? lastAssistant.stopReason : '（无）'}`);
  log(`事件序列: ${eventTypes.join(' → ')}`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}