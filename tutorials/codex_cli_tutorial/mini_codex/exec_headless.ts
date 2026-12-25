// exec 无头模式：没有交互式 TUI，一次性跑完一轮，把事件流翻译成两种出口——
//   - JSONL（`codex exec --json`）：每行一个结构化对象，供 SDK / CI / 上游程序消费；
//   - 人类可读文本：简洁的终端摘要，不追求可解析性。
// 对应真实 codex：
//   - codex-rs/exec/src/lib.rs（run 流程、结束码选择、stdout/stderr 分流）
//   - codex-rs/exec/src/exec_events.rs（ThreadEvent 枚举：thread.started / turn.started /
//     turn.completed / turn.failed / item.completed / error）
//   - codex-rs/exec/src/event_processor_with_jsonl_output.rs（事件 → JSONL 行的映射）
//   - codex-rs/exec/src/event_processor_with_human_output.rs（事件 → 人类可读渲染）

import { EventLog } from './protocol.ts';
import type { EventMsg } from './protocol.ts';
import type { ThreadManager } from './thread_manager.ts';

// 无头运行的最终结果：退出码 + 两种出口的渲染结果。
export interface ExecRunResult {
  threadId: string;
  exitCode: number;
  finalText: string;
  lines: Array<Record<string, unknown>>;
  human: string;
}

// 把事件里的 item 摘要抽成 headless 协议需要的扁平字段；缺省字段不出现，保持 JSONL 紧凑。
function briefLineItem(item: Record<string, unknown> | undefined): Record<string, unknown> {
  if (!item) return {};
  const brief: Record<string, unknown> = { id: String(item.id ?? ''), type: String(item.type ?? '') };
  if (typeof item.text === 'string') brief.text = item.text;
  if (typeof item.toolName === 'string') brief.tool = item.toolName;
  if (typeof item.command === 'string') brief.command = item.command;
  if (typeof item.exitCode === 'number') brief.exit_code = item.exitCode;
  if (typeof item.success === 'boolean') brief.status = item.success ? 'completed' : 'failed';
  if (Array.isArray(item.changes)) brief.changes = item.changes;
  return brief;
}

// 事件 → JSONL 行。只输出有展示价值的终态/阶段事件；流式 delta 不进无头 JSONL
// （真实协议里 agent_message_delta 可选地出现在 item 级进度通知中，教学版不实现）。
export function toJsonlEvents(events: EventMsg[]): Array<Record<string, unknown>> {
  const lines: Array<Record<string, unknown>> = [];
  for (const event of events) {
    switch (event.type) {
      case 'thread_started':
        lines.push({ type: 'thread.started', thread_id: event.threadId });
        break;
      case 'turn_started':
        lines.push({ type: 'turn.started', turn_id: event.turnId ?? '' });
        break;
      case 'item_completed':
        lines.push({ type: 'item.completed', item: briefLineItem(event.data.item as Record<string, unknown> | undefined) });
        break;
      case 'turn_completed': {
        const status = String(event.data.status ?? 'completed');
        const line: Record<string, unknown> = { type: 'turn.completed', status };
        if (event.data.turnTotalTokens !== undefined || event.data.outputTokens !== undefined) {
          line.usage = {
            inputTokens: Number(event.data.inputTokens ?? 0),
            outputTokens: Number(event.data.outputTokens ?? 0),
          };
        }
        lines.push(line);
        break;
      }
      case 'turn_aborted':
        lines.push({ type: 'turn.failed', status: 'aborted', reason: String(event.data.reason ?? 'interrupted') });
        break;
      case 'error':
        lines.push({ type: 'error', message: String(event.data.message ?? 'unknown error') });
        break;
      default:
        // delta / begin / end / token_count 等中间事件不进 JSONL 出口。
        break;
    }
  }
  return lines;
}

// 事件 → 人类可读摘要。风格对齐真实 human 输出：agent 回复前缀 `codex>`，
// 命令条目用 `• Ran <cmd> (exit N)`，完成打 ✔，错误打 ✘。输出顺序跟随事件 seq，确定可复现。
export function formatHuman(events: EventMsg[]): string {
  const lines: string[] = [];
  for (const event of events) {
    switch (event.type) {
      case 'item_completed': {
        const item = event.data.item as Record<string, unknown> | undefined;
        const kind = String(item?.type ?? '');
        if (kind === 'agent_message' && typeof item?.text === 'string' && item.text.trim()) {
          lines.push(`codex> ${item.text}`);
        } else if (kind === 'command_execution') {
          const command = String(item?.command ?? '');
          const exitCode = typeof item?.exitCode === 'number' ? item.exitCode : 1;
          lines.push(`• Ran ${command} (exit ${exitCode})`);
        } else if (kind === 'file_change') {
          const changes = Array.isArray(item?.changes) ? item.changes : [];
          const paths = changes.map((change) => String((change as { path?: string }).path ?? '')).filter(Boolean).join(', ');
          lines.push(`• patched ${changes.length} files: ${paths}`);
        } else if (kind === 'mcp_tool_call') {
          lines.push(`• mcp ${String(item?.toolName ?? 'tool')} ok`);
        }
        break;
      }
      case 'turn_completed':
        if (String(event.data.status ?? 'completed') === 'completed') lines.push('✔ done');
        else lines.push(`✘ ${String(event.data.error ?? 'turn failed')}`);
        break;
      case 'turn_aborted':
        lines.push(`✘ aborted: ${String(event.data.reason ?? 'interrupted')}`);
        break;
      case 'error':
        lines.push(`✘ ${String(event.data.message ?? 'unknown error')}`);
        break;
      default:
        break;
    }
  }
  return lines.join('\n');
}

export interface ExecRunOptions {
  manager: ThreadManager;
  events: EventLog;
  prompt: string;
  // 给定则复用已有线程；否则按 cwd/model 新建。
  threadId?: string;
  cwd?: string;
  model?: string;
  // 保留给真实 CLI 的 `--json` 开关；教学版两种出口都渲染，调用方按需取用。
  json?: boolean;
}

// 一次性跑完一轮：记录起始 seq → submit 到线程 → 取新事件 → 渲染两种出口并定退出码。
// 退出码口径（对齐真实 exec）：completed 且有终态文本 → 0；failed / aborted / 空文本 → 1。
export async function runExec(options: ExecRunOptions): Promise<ExecRunResult> {
  const { manager, events, prompt, threadId, cwd, model } = options;

  const thread = threadId ? manager.get(threadId) : manager.startThread({ cwd, model });

  const seq = events.lastSeq();
  const outcome = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: prompt }] });

  const fresh = events.since(seq, thread.id);
  const lines = toJsonlEvents(fresh);
  const human = formatHuman(fresh);

  const finalText = outcome.finalText ?? '';
  const failed = outcome.status !== 'completed' || finalText.trim() === '';
  const exitCode = failed ? 1 : 0;

  return { threadId: thread.id, exitCode, finalText, lines, human };
}
