// 会话与收件箱：真实 OpenCode 把会话存进 SQLite（session / message / part 三张表），
// 教学版用内存数组实现同一组操作，并保留“新建、fork、子会话都是 session”的语义。
import type { PermissionRule } from './permission.ts';
import { clone, nextId, now } from './util.ts';

export type Part =
  | { type: 'text'; text: string }
  | { type: 'tool_call'; callID: string; name: string; input: any }
  | { type: 'tool_result'; callID: string; name: string; output: string; isError?: boolean; metadata?: any }
  | { type: 'subagent'; agent: string; text: string };

export type Role = 'user' | 'assistant' | 'system' | 'tool';

export interface Message {
  id: string;
  sessionID: string;
  role: Role;
  parts: Part[];
  createdAt: string;
  meta?: Record<string, any>;
}

export interface CompactionState {
  summary: string;
  upTo: string;
  rounds: number;
}

export interface SessionRecord {
  id: string;
  parentID?: string;
  title: string;
  agent: string;
  model: string;
  messages: Message[];
  permissionRules: PermissionRule[];
  createdAt: string;
  compaction?: CompactionState;
  meta: Record<string, any>;
}

export class SessionStore {
  sessions = new Map<string, SessionRecord>();
  emit: (type: string, data: any, sessionID?: string) => void;

  constructor(emit: (type: string, data: any, sessionID?: string) => void = () => {}) {
    this.emit = emit;
  }

  create(input: { title?: string; agent?: string; model?: string; parentID?: string; permissionRules?: PermissionRule[] } = {}): SessionRecord {
    const session: SessionRecord = {
      id: nextId('ses'),
      parentID: input.parentID,
      title: input.title ?? 'untitled',
      agent: input.agent ?? 'build',
      model: input.model ?? 'openai/gpt-5-codex',
      messages: [],
      permissionRules: input.permissionRules ?? [],
      createdAt: now(),
      meta: {},
    };
    this.sessions.set(session.id, session);
    this.emit('session.created', { id: session.id, parentID: session.parentID ?? null, agent: session.agent, model: session.model }, session.id);
    return session;
  }

  // 崩溃恢复用：按原 ID 还原一个会话记录（真实实现里会话本来就持久化在 SQLite）。
  restore(input: { id: string; title?: string; agent?: string; model?: string }): SessionRecord {
    const session: SessionRecord = {
      id: input.id,
      title: input.title ?? 'recovered',
      agent: input.agent ?? 'build',
      model: input.model ?? 'openai/gpt-5-codex',
      messages: [],
      permissionRules: [],
      createdAt: now(),
      meta: {},
    };
    this.sessions.set(session.id, session);
    this.emit('session.restored', { id: session.id }, session.id);
    return session;
  }

  get(sessionID: string): SessionRecord {
    const session = this.sessions.get(sessionID);
    if (!session) throw Object.assign(new Error(`会话不存在：${sessionID}`), { code: 'session_not_found' });
    return session;
  }

  addMessage(sessionID: string, role: Role, parts: Part[], meta?: Record<string, any>): Message {
    const session = this.get(sessionID);
    const message: Message = { id: nextId('msg'), sessionID, role, parts, createdAt: now(), meta };
    session.messages.push(message);
    this.emit('message.added', { messageID: message.id, role, parts: clone(parts) }, sessionID);
    return message;
  }

  fork(sessionID: string, upTo?: string): SessionRecord {
    const source = this.get(sessionID);
    const index = upTo ? source.messages.findIndex((message) => message.id === upTo) : source.messages.length - 1;
    const slice = source.messages.slice(0, index + 1);
    const forked = this.create({ title: `${source.title} (fork)`, agent: source.agent, model: source.model, parentID: source.id });
    forked.meta.forkedFrom = source.id;
    forked.messages = clone(slice).map((message) => ({ ...message, id: nextId('msg'), sessionID: forked.id }));
    this.emit('session.forked', { from: source.id, to: forked.id, messages: forked.messages.length }, forked.id);
    return forked;
  }

  // 压缩之后投影给模型的消息：一条摘要系统消息 + 被保留下来的尾部消息。
  project(sessionID: string): Message[] {
    const session = this.get(sessionID);
    if (!session.compaction) return session.messages;
    const index = session.messages.findIndex((message) => message.id === session.compaction!.upTo);
    const tail = index >= 0 ? session.messages.slice(index + 1) : [];
    const summaryMessage: Message = {
      id: 'msg_compaction',
      sessionID,
      role: 'system',
      parts: [{ type: 'text', text: `[compaction summary]\n${session.compaction.summary}` }],
      createdAt: now(),
      meta: { compaction: true },
    };
    return [summaryMessage, ...tail];
  }
}

export interface InboxItem {
  id: string;
  sessionID: string;
  text: string;
  delivery: 'steer' | 'queue';
  source: string;
  status: 'pending' | 'delivered';
  createdAt: string;
}

// Inbox：steer 在下一个 step 边界切入；queue 等会话空闲才投递。
export class InboxService {
  items: InboxItem[] = [];
  emit: (type: string, data: any, sessionID?: string) => void;

  constructor(emit: (type: string, data: any, sessionID?: string) => void = () => {}) {
    this.emit = emit;
  }

  add(input: { sessionID: string; text: string; delivery?: 'steer' | 'queue'; source?: string }): InboxItem {
    const item: InboxItem = {
      id: nextId('inbox'),
      sessionID: input.sessionID,
      text: input.text,
      delivery: input.delivery ?? 'steer',
      source: input.source ?? 'user',
      status: 'pending',
      createdAt: now(),
    };
    this.items.push(item);
    this.emit('inbox.added', { id: item.id, delivery: item.delivery, text: item.text, source: item.source }, input.sessionID);
    return item;
  }

  pending(sessionID: string, mode: 'steer' | 'all' = 'all'): InboxItem[] {
    return this.items.filter(
      (item) => item.sessionID === sessionID && item.status === 'pending' && (mode === 'all' || item.delivery === 'steer'),
    );
  }

  markDelivered(item: InboxItem): void {
    item.status = 'delivered';
  }
}