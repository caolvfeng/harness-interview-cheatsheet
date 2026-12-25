import { createId, now } from './utils.ts';
import type { ChatMessage, SessionEvent, SessionEventType } from './types.ts';

/**
 * Session 使用追加式事件日志。
 * 真实 DSH 中 SessionEvent 是模型可见上下文的事实来源，
 * deriveMessages 负责把事件投影成 LLM 需要的消息数组。
 */
export class Session {
  readonly id: string;
  readonly events: SessionEvent[] = [];

  constructor(id = createId('session')) {
    this.id = id;
  }

  append(type: SessionEventType, payload: Record<string, unknown>): SessionEvent {
    const event: SessionEvent = {
      id: createId('event'),
      type,
      timestamp: now(),
      payload,
    };
    this.events.push(event);
    return event;
  }

  fork(id = createId('session_fork'), inheritedEventCount = this.events.length): Session {
    const copy = new Session(id);
    for (const event of this.events.slice(0, inheritedEventCount)) {
      copy.events.push({ ...event, payload: structuredClone(event.payload) });
    }
    return copy;
  }

  deriveMessages(): ChatMessage[] {
    const compactionIndex = findLastIndex(
      this.events,
      (event) => event.type === 'compaction/summary',
    );

    if (compactionIndex >= 0) {
      const summaryEvent = this.events[compactionIndex];
      const summary: ChatMessage = {
        role: 'system',
        content: `历史摘要：${String(summaryEvent.payload.summary ?? '')}`,
      };
      return [summary, ...this.projectEvents(this.events.slice(compactionIndex + 1))];
    }
    return this.projectEvents(this.events);
  }

  private projectEvents(events: SessionEvent[]): ChatMessage[] {
    const messages: ChatMessage[] = [];
    for (const event of events) {
      switch (event.type) {
        case 'system/message':
          messages.push({ role: 'system', content: String(event.payload.content ?? '') });
          break;
        case 'user/message':
          messages.push({ role: 'user', content: String(event.payload.content ?? '') });
          break;
        case 'assistant/message':
          messages.push({
            role: 'assistant',
            content: String(event.payload.content ?? ''),
            toolCalls: event.payload.toolCalls as ChatMessage['toolCalls'],
          });
          break;
        case 'tool/result':
          messages.push({
            role: 'tool',
            content: String(event.payload.content ?? ''),
            toolCallId: String(event.payload.toolCallId ?? ''),
            toolName: String(event.payload.toolName ?? ''),
          });
          break;
        default:
          break;
      }
    }
    return messages;
  }
}

export class SessionRegistry {
  private sessions = new Map<string, Session>();

  create(id?: string): Session {
    const session = new Session(id);
    this.sessions.set(session.id, session);
    return session;
  }

  get(id: string): Session | undefined {
    return this.sessions.get(id);
  }

  list(): Session[] {
    return [...this.sessions.values()];
  }
}

function findLastIndex<T>(items: T[], predicate: (item: T) => boolean): number {
  for (let index = items.length - 1; index >= 0; index -= 1) {
    if (predicate(items[index])) return index;
  }
  return -1;
}
