// 第 11 章：Compaction——历史折叠、摘要替换、二次压缩合并与 loop 内自动压缩触发
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  textInput,
  userMessageItem,
  agentMessageItem,
} from '../mini_codex/index.ts';
import { Compactor, createCompactRunner } from '../mini_codex/compact.ts';
import { createContextBuilder } from '../mini_codex/context.ts';

export const name = '11_compaction';

function fieldsOf(summaryText) {
  const lines = summaryText.split('\n');
  const pick = (label) => {
    const line = lines.find((entry) => entry.startsWith(`${label}: `));
    return line ? line.slice(label.length + 2).slice(0, 60) : '';
  };
  return {
    objective: pick('Objective'),
    progress: pick('Progress'),
    decisions: pick('Decisions'),
    nextSteps: pick('Next steps'),
    files: pick('Files'),
    constraints: pick('Constraints'),
  };
}

export async function run() {
  resetIdCounter();

  // ---- A. 手动压缩：12 条历史折叠成一条 context_compaction ----
  const store = new ThreadStore();
  const thread = store.create({ cwd: '/workspace' });
  const turn = store.addTurn(thread.id);
  for (let index = 0; index < 6; index += 1) {
    store.addItem(thread.id, turn.id, userMessageItem(turn.id, [{ type: 'text', text: `任务 ${index}：检查报表模块汇总逻辑` }]));
    store.addItem(thread.id, turn.id, agentMessageItem(turn.id, `已完成第 ${index} 步，定位到报表汇总函数。`));
  }

  const eventsA = new EventLog();
  const compactorA = new Compactor({ contextWindow: 4000, keepRecentItems: 4, events: eventsA });
  await compactorA.compactNow(thread, turn);
  const summaryItem = turn.items.find((item) => item.type === 'context_compaction');
  const afterCompactInput = createContextBuilder({}).build(thread, turn);

  // ---- B. 二次压缩：再加 4 条消息后再压，旧摘要目标应被带入新摘要 ----
  for (let index = 6; index < 8; index += 1) {
    store.addItem(thread.id, turn.id, userMessageItem(turn.id, [{ type: 'text', text: `任务 ${index}：核对导出报表` }]));
    store.addItem(thread.id, turn.id, agentMessageItem(turn.id, '导出格式已核对一致。'));
  }
  await compactorA.compactNow(thread, turn);
  const secondSummary = turn.items.filter((item) => item.type === 'context_compaction').at(-1);
  const secondFields = fieldsOf(secondSummary.summary ?? '');

  // ---- C. loop 内自动压缩：阈值到达后 maybeCompact 触发 context_compacted 事件 ----
  const eventsC = new EventLog();
  const storeC = new ThreadStore();
  const modelsC = new ProviderRegistry();
  const toolsC = new ToolRegistry();
  const modelC = new ScriptedModel({ id: 'scripted-c', models: ['codex-mini'], script: [{ text: '完成。' }] });
  modelsC.register(modelC);
  const compactorC = new Compactor({ contextWindow: 500, keepRecentItems: 2, events: eventsC });
  const manager = new ThreadManager({ store: storeC, events: eventsC, models: modelsC, tools: toolsC, compactor: compactorC });
  const threadC = manager.startThread({ cwd: '/workspace' });
  await manager.submit(threadC.id, { type: 'user_input', items: textInput('q'.repeat(1200)) });
  await manager.waitForIdle(threadC.id);
  await manager.submit(threadC.id, { type: 'user_input', items: textInput('q'.repeat(1200)) });
  await manager.waitForIdle(threadC.id);
  const compactedEvents = eventsC.byType('context_compacted', threadC.id).map((event) => event.data);

  return {
    lesson:
      'Compaction 把超阈值历史折叠成一条带 replacedItemIds 的摘要 item，尾部近期消息保留；二次压缩合并旧摘要字段；loop 在每次请求前用 token 预算判断是否触发自动压缩并广播 context_compacted 事件。',
    manual: {
      replacedCount: summaryItem.replacedItemIds.length,
      summaryFields: fieldsOf(summaryItem.summary ?? ''),
      postInputFirstRole: afterCompactInput.input[0]?.role,
      postInputCount: afterCompactInput.input.length,
    },
    secondCompaction: {
      replacedCount: secondSummary.replacedItemIds.length,
      objectiveRetained: secondFields.objective.includes('任务 0'),
      fields: secondFields,
    },
    auto: {
      turns: storeC.get(threadC.id).turns.length,
      compactedEventCount: compactedEvents.length,
      records: compactorC.compactions,
      runner: typeof createCompactRunner(compactorC),
    },
  };
}
