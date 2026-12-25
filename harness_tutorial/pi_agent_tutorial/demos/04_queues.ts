/**
 * demo 04：消息队列 —— steering（运行中插话）与 follow-up（本轮结束后追问）。
 *
 * 运行：npm run demo:04
 * 观察点：
 *   1. steering 在“当前这一轮结束后、下一轮开始前”被拉取并追加到消息流；
 *   2. follow-up 只在“本来要结束整个任务”时才拉起新一轮；
 *   3. clearQueue 可以把两个队列一次性取走并清空（RPC 的 clear_queue 命令即基于它）。
 */

import { pathToFileURL } from 'node:url';
import { Agent, MockLLM, type AgentMessage } from '../src/mini_pi/index.ts';

function userTexts(messages: AgentMessage[]): string[] {
  return messages.filter((m) => m.role === 'user').map((m) => m.content);
}

export async function run(log: (line: string) => void): Promise<void> {
  const llm = new MockLLM([
    { text: '闭包是函数和它词法环境的组合。' },
    { text: '| 概念 | 说明 |\n| 闭包 | 函数 + 词法环境 |' },
    { text: '再给一个例子：计数器函数每次调用都会保留自己的 count。' },
  ]);

  const agent = new Agent({ streamFn: llm.streamFn });
  let steered = false;
  let followed = false;
  agent.subscribe((event) => {
    if (event.type !== 'turn_end') return;
    if (!steered) {
      steered = true;
      // 第一轮回答完：用户觉得不够直观，插话要求换格式
      agent.steer('插话：请用表格回答');
      log('[turn_end] 用户插话（steer）：请用表格回答');
    } else if (!followed) {
      followed = true;
      // 第二轮回答完：用户追加一个后续问题
      agent.followUp('追问：再给一个例子');
      log('[turn_end] 用户追问（followUp）：再给一个例子');
    }
  });

  const result = await agent.prompt('帮我解释闭包');

  log('');
  log(`prompt 结果: status=${result.status}；模型调用次数: ${llm.callCount}`);
  llm.requests.forEach((request, index) => {
    log(`第 ${index + 1} 次请求角色序列: ${request.messages.map((m) => m.role).join(' → ')}`);
  });
  log(`消息流里的用户消息顺序: ${userTexts(agent.getMessages()).map((t) => `"${t}"`).join(' → ')}`);
  log(`最终回答: ${agent.getLastAssistantText()}`);

  // clearQueue：把排队但还没被消费的消息一次性取走
  log('');
  log('== clearQueue 示例 ==');
  agent.steer('还没发出去的插话');
  agent.followUp('还没发出去的追问');
  log(`clearQueue 返回: ${JSON.stringify(agent.clearQueue())}`);
  log(`清空后再取: ${JSON.stringify(agent.clearQueue())}`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}