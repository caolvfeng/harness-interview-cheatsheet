// 第 27 章：exec 无头模式 —— JSONL 事件流与人类可读摘要
// 同一个 runExec 跑两轮：成功轮退出码 0，模型报错轮退出码 1；对照两种出口的渲染结果。
import {
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  toolOk,
  toolError,
  resetIdCounter,
} from '../mini_codex/index.ts';
import { runExec } from '../mini_codex/exec_headless.ts';

export const name = '27_exec_headless';

function buildManager(script) {
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();
  tools.register(
    { name: 'echo', description: 'echo text', kind: 'function', inputSchema: { type: 'object', properties: { text: { type: 'string' } } } },
    async (args) => (typeof args.text === 'string' ? toolOk(String(args.text)) : toolError('text is required')),
  );
  models.register(new ScriptedModel({ id: 'scripted', models: ['codex-mini'], script }));
  return new ThreadManager({ store, events, models, tools });
}

function truncate(text, maxChars) {
  return text.length <= maxChars ? text : text.slice(0, maxChars);
}

export async function run() {
  resetIdCounter();

  // 成功轮：一次工具调用 + 最终文本。
  const successManager = buildManager([
    { toolCalls: [{ name: 'echo', arguments: { text: 'files: a.txt, b.txt' } }] },
    { text: '已核对两份清单，工作区文件齐全。' },
  ]);
  const success = await runExec({ manager: successManager, events: successManager.events, prompt: '列出工作区文件', json: true });

  // 失败轮：模型直接返回错误，无终态文本。
  resetIdCounter();
  const failureManager = buildManager([{ error: 'upstream provider unreachable', text: '' }]);
  const failure = await runExec({ manager: failureManager, events: failureManager.events, prompt: '重试一次汇总', json: true });

  return {
    lesson: '无头模式不挂 TUI：事件流被翻译成 JSONL 行供上游程序消费，同时产出简洁人类摘要；退出码随终态走——completed 且有终态文本为 0，failed/aborted/空文本为 1。',
    success: {
      threadId: success.threadId,
      exitCode: success.exitCode,
      lineTypes: success.lines.map((line) => line.type),
      firstItems: success.lines.filter((line) => line.type === 'item.completed').slice(0, 3).map((line) => line.item),
      human: truncate(success.human, 400),
    },
    failure: {
      threadId: failure.threadId,
      exitCode: failure.exitCode,
      lineTypes: failure.lines.map((line) => line.type),
      errorLine: failure.lines.find((line) => line.type === 'error'),
      human: truncate(failure.human, 400),
    },
  };
}
