// 线程状态模型：Thread 包含若干 Turn，每个 Turn 包含若干 Item。
// 对应真实 codex：
//   - codex-rs/protocol/src/items.rs 的 TurnItem（带 #[serde(tag = "type")] 的联合体）
//   - codex-rs/core/src/state/session.rs、turn.rs、active_turn.rs（会话/轮次状态）
// 教学版把状态结构做成可 JSON 序列化的普通对象，并只在一处修改：ThreadStore。

import { clone, nextId, now } from './util.ts';
import type { UserInput } from './protocol.ts';

export type ItemType =
  | 'user_message'
  | 'agent_message'
  | 'reasoning'
  | 'tool_call'
  | 'command_execution'
  | 'file_change'
  | 'mcp_tool_call'
  | 'plan'
  | 'tool_result'
  | 'context_compaction'
  | 'error';

export interface FileChange {
  path: string;
  kind: 'add' | 'update' | 'delete';
  added: number;
  removed: number;
}

// Item 用一个宽松结构承载所有变体：type 字段决定哪些字段有意义。
// 真实 codex 每个变体是独立 struct，靠 serde tag 区分；教学版扁平化是为了让快照更好读。
export interface Item {
  id: string;
  type: ItemType;
  turnId: string;
  createdAt: string;
  text?: string;
  // 工具调用 / 结果
  callId?: string;
  toolName?: string;
  arguments?: string;
  output?: string;
  success?: boolean;
  // command_execution
  command?: string;
  cwd?: string;
  exitCode?: number;
  durationMs?: number;
  timedOut?: boolean;
  // file_change
  changes?: FileChange[];
  // context_compaction
  summary?: string;
  replacedItemIds?: string[];
}

export interface TokenUsage {
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
}

export interface Turn {
  id: string;
  index: number;
  status: 'in_progress' | 'completed' | 'aborted' | 'failed';
  items: Item[];
  tokenUsage: TokenUsage;
  startedAt: string;
  completedAt?: string;
  error?: string;
}

export interface Thread {
  id: string;
  createdAt: string;
  cwd: string;
  model: string;
  approvalPolicy: string;
  sandbox: string;
  status: 'idle' | 'active';
  turns: Turn[];
  parentThreadId?: string;
  rolloutPath?: string;
  label?: string;
}

export interface CreateThreadOptions {
  cwd?: string;
  model?: string;
  approvalPolicy?: string;
  sandbox?: string;
  parentThreadId?: string;
  rolloutPath?: string;
  label?: string;
}

// 会话存储：唯一允许改 Thread/Turn/Item 的地方（真实 codex 里是 Session + SessionState）。
export class ThreadStore {
  threads: Map<string, Thread> = new Map();

  create(options: CreateThreadOptions = {}): Thread {
    const id = nextId('thr');
    const thread: Thread = {
      id,
      createdAt: now(),
      cwd: options.cwd ?? '/workspace',
      model: options.model ?? 'codex-mini',
      approvalPolicy: options.approvalPolicy ?? 'on-request',
      sandbox: options.sandbox ?? 'workspace-write',
      status: 'idle',
      turns: [],
    };
    if (options.parentThreadId) thread.parentThreadId = options.parentThreadId;
    if (options.rolloutPath) thread.rolloutPath = options.rolloutPath;
    if (options.label) thread.label = options.label;
    this.threads.set(id, thread);
    return thread;
  }

  // 用已有对象直接登记（rollout 恢复 / fork 时使用，不生成新 id）。
  insert(thread: Thread): Thread {
    this.threads.set(thread.id, thread);
    return thread;
  }

  get(threadId: string): Thread {
    const thread = this.threads.get(threadId);
    if (!thread) throw new Error(`unknown thread: ${threadId}`);
    return thread;
  }

  addTurn(threadId: string, turnId?: string): Turn {
    const thread = this.get(threadId);
    const id = turnId ?? nextId('turn');
    const turn: Turn = {
      id,
      index: thread.turns.length + 1,
      status: 'in_progress',
      items: [],
      tokenUsage: { inputTokens: 0, outputTokens: 0, totalTokens: 0 },
      startedAt: now(),
    };
    thread.turns.push(turn);
    thread.status = 'active';
    return turn;
  }

  currentTurn(threadId: string): Turn | undefined {
    const thread = this.get(threadId);
    for (let index = thread.turns.length - 1; index >= 0; index -= 1) {
      if (thread.turns[index].status === 'in_progress') return thread.turns[index];
    }
    return undefined;
  }

  addItem(threadId: string, turnId: string, item: Item): Item {
    const turn = this.turn(threadId, turnId);
    turn.items.push(item);
    return item;
  }

  turn(threadId: string, turnId: string): Turn {
    const found = this.get(threadId).turns.find((turn) => turn.id === turnId);
    if (!found) throw new Error(`unknown turn: ${turnId}`);
    return found;
  }

  items(threadId: string): Item[] {
    return this.get(threadId).turns.flatMap((turn) => turn.items);
  }

  finishTurn(threadId: string, turnId: string, status: 'completed' | 'aborted' | 'failed', error?: string): Turn {
    const thread = this.get(threadId);
    const found = this.turn(threadId, turnId);
    found.status = status;
    found.completedAt = now();
    if (error) found.error = error;
    if (!thread.turns.some((turn) => turn.status === 'in_progress')) thread.status = 'idle';
    return found;
  }

  addUsage(threadId: string, turnId: string, inputTokens: number, outputTokens: number): TokenUsage {
    const turn = this.turn(threadId, turnId);
    turn.tokenUsage.inputTokens += inputTokens;
    turn.tokenUsage.outputTokens += outputTokens;
    turn.tokenUsage.totalTokens = turn.tokenUsage.inputTokens + turn.tokenUsage.outputTokens;
    return turn.tokenUsage;
  }

  // 深拷贝一份导出（fork 与快照用），避免调用方改到内部状态。
  snapshot(threadId: string): Thread {
    return clone(this.get(threadId));
  }
}

// ---- Item 构造器：统一入口，保证 id 与时间一致 ----

export function userMessageItem(turnId: string, items: UserInput[]): Item {
  const text = items.map((entry) => (entry.type === 'text' ? entry.text : `[image](${entry.url})`)).join('\n');
  return { id: nextId('item'), type: 'user_message', turnId, createdAt: now(), text };
}

export function agentMessageItem(turnId: string, text: string): Item {
  return { id: nextId('item'), type: 'agent_message', turnId, createdAt: now(), text };
}

export function reasoningItem(turnId: string, text: string): Item {
  return { id: nextId('item'), type: 'reasoning', turnId, createdAt: now(), text };
}

export function toolCallItem(turnId: string, callId: string, toolName: string, args: string): Item {
  return { id: nextId('item'), type: 'tool_call', turnId, createdAt: now(), callId, toolName, arguments: args };
}

export function errorItem(turnId: string, message: string): Item {
  return { id: nextId('item'), type: 'error', turnId, createdAt: now(), text: message };
}

// ---- 把历史 Item 投影成模型输入 ----
// 真实 codex 维护一份 ResponseItem 历史（models.rs），并在每次采样请求时整体发给模型；
// 教学版直接用 Thread 里的 Item 现算投影，规则与真实一致：用户/助手消息原样带，
// 工具调用是 function_call，工具执行结果是 function_call_output。

export type ModelInputItem =
  | { type: 'message'; role: 'user' | 'developer' | 'assistant'; text: string }
  | { type: 'function_call'; callId: string; name: string; arguments: string }
  | { type: 'function_call_output'; callId: string; output: string }
  | { type: 'reasoning'; text: string };

export interface ProjectionOptions {
  // 压缩时：只保留指定 id 之后的 item（context_compaction 的 replacedItemIds 之前全部折叠）。
  afterItemId?: string;
}

export function modelInputFromItems(items: Item[], options: ProjectionOptions = {}): ModelInputItem[] {
  let start = 0;
  if (options.afterItemId) {
    const index = items.findIndex((item) => item.id === options.afterItemId);
    if (index >= 0) start = index + 1;
  }
  const projected: ModelInputItem[] = [];
  for (const item of items.slice(start)) {
    if (item.type === 'user_message') {
      projected.push({ type: 'message', role: 'user', text: item.text ?? '' });
    } else if (item.type === 'agent_message') {
      projected.push({ type: 'message', role: 'assistant', text: item.text ?? '' });
    } else if (item.type === 'reasoning') {
      projected.push({ type: 'reasoning', text: item.text ?? '' });
    } else if (item.type === 'tool_call') {
      projected.push({ type: 'function_call', callId: item.callId ?? '', name: item.toolName ?? '', arguments: item.arguments ?? '{}' });
    } else if (item.type === 'command_execution' || item.type === 'file_change' || item.type === 'mcp_tool_call' || item.type === 'tool_result') {
      // 只有带 callId 的执行结果才是对某次 function_call 的回答；压缩摘要等没有 callId 的跳过。
      if (item.callId) {
        projected.push({ type: 'function_call_output', callId: item.callId, output: item.output ?? '' });
      }
    }
    // plan / context_compaction / error 不进模型输入（压缩摘要以 developer 消息形式单独注入）
  }
  return projected;
}

// 统计线程里各类 item 的数量，demo 与测试常用。
export function countItems(thread: Thread): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const turn of thread.turns) {
    for (const item of turn.items) counts[item.type] = (counts[item.type] ?? 0) + 1;
  }
  return counts;
}