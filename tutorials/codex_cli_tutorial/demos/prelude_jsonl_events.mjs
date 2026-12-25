// 第零篇 0.3：JSONL、事件流与游标重放的直觉。
// rollout 把一条条记录写成 JSONL（每行一个 JSON）；事件总线把一条条 EventMsg 追加进日志。
// 两者共同点：只追加、按行/按 seq 消费、坏行/断线可容错。
import { EventLog, SubmissionQueue, resetIdCounter } from '../mini_codex/index.ts';

export const name = 'prelude_jsonl_events';

// 教学版 JSONL 解析：逐行 parse，坏行计数而不是整体抛错。
function parseJsonl(text) {
  const lines = [];
  let badLines = 0;
  for (const raw of text.split('\n')) {
    if (!raw.trim()) continue;
    try {
      lines.push(JSON.parse(raw));
    } catch {
      badLines += 1;
    }
  }
  return { lines, badLines };
}

export async function run() {
  resetIdCounter();

  // 1) 模拟 rollout 的 JSONL 文件内容：session_meta / item / event 三类记录
  const records = [
    { type: 'session_meta', threadId: 'thr_0001', cwd: '/workspace', model: 'codex-mini' },
    { type: 'item', item: { id: 'item_0001', type: 'user_message', text: 'fix the test' } },
    { type: 'item', item: { id: 'item_0002', type: 'agent_message', text: 'done' } },
    { type: 'event', event: { seq: 1, type: 'turn_completed', data: { status: 'completed' } } },
  ];
  const jsonlText = records.map((record) => JSON.stringify(record)).join('\n') + '\n{broken json\n';
  const parsed = parseJsonl(jsonlText);

  // 2) 事件日志 + 游标：两个消费者从不同 seq 起读，看到的是同一份真相的切片
  const log = new EventLog();
  const queue = new SubmissionQueue('thr_0001');
  queue.submit({ type: 'user_input', items: [{ type: 'text', text: 'hello' }] });
  queue.submit({ type: 'interrupt' });
  const drained = queue.drain();

  log.emit('thr_0001', 'turn_started', { turnIndex: 1 }, 'turn_0001');
  log.emit('thr_0001', 'item_completed', { item: { id: 'item_0001', type: 'user_message' } }, 'turn_0001');
  log.emit('thr_0001', 'agent_message_delta', { delta: 'he' }, 'turn_0001');
  log.emit('thr_0001', 'agent_message_delta', { delta: 'llo' }, 'turn_0001');
  log.emit('thr_0001', 'turn_completed', { status: 'completed' }, 'turn_0001');

  const frontA = log.since(0);
  const frontBAfterReconnect = log.since(3); // 断线重连：带着最后见过的 seq=3 回来补拉
  const deltasJoined = frontA.filter((event) => event.type === 'agent_message_delta').map((event) => event.data.delta).join('');

  return {
    jsonl: {
      totalLines: jsonlText.trim().split('\n').length,
      parsedRecords: parsed.lines.length,
      recordTypes: parsed.lines.map((line) => line.type),
      badLines: parsed.badLines,
    },
    queue: {
      submitted: 2,
      drainedOps: drained.map((op) => op.type),
      remainingAfterDrain: queue.size(),
    },
    events: {
      seqs: log.log.map((event) => event.seq),
      frontASeen: frontA.length,
      replayedAfterSeq3: frontBAfterReconnect.map((event) => `${event.seq}:${event.type}`),
      deltasJoined,
    },
    lesson: 'JSONL 与事件日志都是只追加：按行/按 seq 消费、坏行跳过计数、断线带游标补拉；这就是 rollout 恢复与多前端一致性的共同基础',
  };
}