import type { Disposer, FiberState, PluginDefinition } from './types.ts';

export interface EffectRecord {
  label: string;
  disposer: Disposer;
}

function toDisposer(value: unknown): Disposer {
  if (value === undefined || value === null) {
    return () => undefined;
  }
  if (typeof value === 'function') {
    return value as Disposer;
  }
  if (typeof value === 'object') {
    const candidate = value as { dispose?: unknown; disposer?: unknown };
    if (typeof candidate.dispose === 'function') {
      return () => candidate.dispose?.call(value);
    }
    if (typeof candidate.disposer === 'function') {
      return () => (candidate.disposer as () => void).call(value);
    }
  }
  throw new TypeError('effect 必须返回函数、dispose 对象或 disposer 对象');
}

/**
 * Fiber 是一次插件挂载的运行时实例。
 * 它负责保存状态、配置和所有可逆副作用。
 */
export class Fiber {
  readonly uid: number;
  readonly name: string;
  readonly plugin: PluginDefinition;
  state: FiberState = 'PENDING';
  config: Record<string, unknown>;
  error?: Error;
  private effects: EffectRecord[] = [];
  private pluginDisposer?: Disposer;

  constructor(uid: number, plugin: PluginDefinition, config: Record<string, unknown>) {
    this.uid = uid;
    this.plugin = plugin;
    this.config = config;
    this.name = plugin.name ?? plugin.id ?? `plugin-${uid}`;
  }

  assertActive(): void {
    if (this.state === 'DISPOSED' || this.state === 'UNLOADING') {
      throw new Error(`Fiber ${this.name} 已不再活跃`);
    }
  }

  effect(execute: () => unknown, label = 'effect'): Disposer {
    this.assertActive();
    const result = execute();
    const disposer = toDisposer(result);
    const record: EffectRecord = { label, disposer };
    this.effects.push(record);
    return async () => {
      const index = this.effects.indexOf(record);
      if (index < 0) return;
      this.effects.splice(index, 1);
      await disposer();
    };
  }

  setPluginDisposer(value: unknown): void {
    this.pluginDisposer = toDisposer(value);
  }

  setState(state: FiberState, error?: Error): void {
    this.state = state;
    this.error = error;
  }

  get effectCount(): number {
    return this.effects.length;
  }

  listEffects(): Array<{ label: string; state: FiberState }> {
    return this.effects.map((effect) => ({ label: effect.label, state: this.state }));
  }

  async dispose(): Promise<void> {
    if (this.state === 'DISPOSED') return;
    this.state = 'UNLOADING';
    if (this.pluginDisposer) {
      await this.pluginDisposer();
    }
    for (const effect of [...this.effects].reverse()) {
      await effect.disposer();
    }
    this.effects = [];
    this.state = 'DISPOSED';
  }
}
