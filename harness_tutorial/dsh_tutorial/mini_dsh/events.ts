import type { Disposer } from './types.ts';

export type EventListener = (payload: any, next: NextFunction, meta?: EventMeta) => any;
export type NextFunction = (payload: any) => Promise<any>;

export interface EventMeta {
  source?: string;
  [key: string]: unknown;
}

interface ListenerEntry {
  id: number;
  listener: EventListener;
  prepend: boolean;
  ownerId: number | null;
}

/**
 * 最小事件总线。
 * 真实 Cordis 区分 emit、waterfall、parallel、serial、bail；
 * 这里用同一套监听器存储实现五种分发语义。
 */
export class EventBus {
  private listeners = new Map<string, ListenerEntry[]>();
  private nextId = 1;

  on(event: string, listener: EventListener, ownerId: number | null = null, prepend = false): Disposer {
    const entry: ListenerEntry = {
      id: this.nextId++,
      listener,
      ownerId,
      prepend,
    };
    const current = this.listeners.get(event) ?? [];
    const next = prepend ? [entry, ...current] : [...current, entry];
    this.listeners.set(event, next);
    return () => this.off(event, entry.id);
  }

  off(event: string, listenerId: number): void {
    const current = this.listeners.get(event);
    if (!current) return;
    this.listeners.set(
      event,
      current.filter((entry) => entry.id !== listenerId),
    );
  }

  removeOwner(ownerId: number): void {
    for (const [event, entries] of this.listeners.entries()) {
      this.listeners.set(
        event,
        entries.filter((entry) => entry.ownerId !== ownerId),
      );
    }
  }

  listenerCount(event: string): number {
    return this.listeners.get(event)?.length ?? 0;
  }

  async emit(event: string, payload?: any, meta?: EventMeta): Promise<void> {
    const entries = this.listeners.get(event) ?? [];
    for (const entry of entries) {
      await entry.listener(payload, async () => undefined, meta);
    }
  }

  async parallel(event: string, payload?: any, meta?: EventMeta): Promise<any[]> {
    const entries = this.listeners.get(event) ?? [];
    return Promise.all(entries.map((entry) => entry.listener(payload, async () => undefined, meta)));
  }

  async serial(event: string, payload: any, meta?: EventMeta): Promise<any> {
    let current = payload;
    const entries = this.listeners.get(event) ?? [];
    for (const entry of entries) {
      current = await entry.listener(current, async () => undefined, meta);
    }
    return current;
  }

  async bail(event: string, payload?: any, meta?: EventMeta): Promise<any> {
    const entries = this.listeners.get(event) ?? [];
    for (const entry of entries) {
      const result = await entry.listener(payload, async () => undefined, meta);
      if (result !== undefined && result !== null) return result;
    }
    return undefined;
  }

  async waterfall(event: string, initialPayload: any, meta?: EventMeta): Promise<any> {
    const entries = [...(this.listeners.get(event) ?? [])];
    const dispatch = async (index: number, payload: any): Promise<any> => {
      const entry = entries[index];
      if (!entry) return payload;
      const next = async (nextPayload: any) => dispatch(index + 1, nextPayload);
      return entry.listener(payload, next, meta);
    };
    return dispatch(0, initialPayload);
  }

  snapshot(): Record<string, number> {
    const result: Record<string, number> = {};
    for (const [event, entries] of this.listeners.entries()) {
      result[event] = entries.length;
    }
    return result;
  }
}
