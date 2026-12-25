import { EventBus } from './events.ts';
import { Fiber } from './fiber.ts';
import type {
  Disposer,
  MaybePromise,
  Plugin,
  PluginDefinition,
} from './types.ts';

interface ServiceRecord {
  name: string;
  value: unknown;
  ownerId: number;
}

const rootPlugin: PluginDefinition = {
  name: 'root',
  apply: () => undefined,
};

function normalizePlugin(plugin: Plugin): PluginDefinition {
  if (typeof plugin === 'function') {
    return {
      name: plugin.name || 'anonymous-plugin',
      apply: plugin,
    };
  }
  return plugin;
}

/**
 * Context 是带作用域的服务容器和事件入口。
 * 插件只通过 Context 获取能力，因此消费者不需要 import 具体 Provider。
 */
export class Context {
  readonly bus: EventBus;
  readonly fiber: Fiber;
  private parent?: Context;
  private services = new Map<string, ServiceRecord>();
  private nextFiberId = 1;

  private constructor(bus: EventBus, fiber: Fiber, parent?: Context) {
    this.bus = bus;
    this.fiber = fiber;
    this.parent = parent;
  }

  static createRoot(): Context {
    const bus = new EventBus();
    const rootFiber = new Fiber(0, rootPlugin, {});
    rootFiber.setState('ACTIVE');
    return new Context(bus, rootFiber);
  }

  private createChild(fiber: Fiber): Context {
    const child = new Context(this.bus, fiber, this);
    Object.setPrototypeOf(child, this);
    return child;
  }

  get root(): Context {
    return this.parent?.root ?? this;
  }

  get<T = unknown>(name: string): T | undefined {
    const local = this.services.get(name);
    if (local) return local.value as T;
    return this.parent?.get<T>(name);
  }

  has(name: string): boolean {
    return this.services.has(name) || (this.parent?.has(name) ?? false);
  }

  provide(name: string, value: unknown): Disposer {
    const root = this.root;
    if (root.services.has(name)) {
      throw new Error(`服务 ${name} 已存在，不能重复 provide`);
    }
    this.fiber.assertActive();
    const record: ServiceRecord = { name, value, ownerId: this.fiber.uid };
    root.services.set(name, record);
    Object.assign(root, { [name]: value });
    this.bus.emit('service:provided', { name, value }).catch(() => undefined);

    return this.fiber.effect(() => () => {
      root.services.delete(name);
      if (root[name] === value) delete root[name];
      this.bus.emit('service:disposed', { name }).catch(() => undefined);
    }, `provide:${name}`);
  }

  effect(execute: () => unknown, label?: string): Disposer {
    return this.fiber.effect(execute, label);
  }

  on(event: string, listener: any, prepend = false): Disposer {
    return this.fiber.effect(
      () => this.bus.on(event, listener, this.fiber.uid, prepend),
      `on:${event}`,
    );
  }

  emit(event: string, payload?: any, meta?: any): Promise<void> {
    return this.bus.emit(event, payload, meta);
  }

  parallel(event: string, payload?: any, meta?: any): Promise<any[]> {
    return this.bus.parallel(event, payload, meta);
  }

  serial(event: string, payload: any, meta?: any): Promise<any> {
    return this.bus.serial(event, payload, meta);
  }

  bail(event: string, payload?: any, meta?: any): Promise<any> {
    return this.bus.bail(event, payload, meta);
  }

  waterfall(event: string, payload: any, meta?: any): Promise<any> {
    return this.bus.waterfall(event, payload, meta);
  }

  private waitForService(name: string, timeoutMs = 5000): Promise<void> {
    if (this.has(name)) return Promise.resolve();
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        dispose();
        reject(new Error(`等待服务 ${name} 超时`));
      }, timeoutMs);
      const dispose = this.bus.on('service:provided', (payload: any) => {
        if (payload?.name === name) {
          clearTimeout(timer);
          dispose();
          resolve();
        }
      }, null);
    });
  }

  async plugin(plugin: Plugin, config?: Record<string, unknown>): Promise<Disposer> {
    const definition = normalizePlugin(plugin);
    if (definition.disabled) {
      return () => undefined;
    }
    const fiber = new Fiber(this.root.nextFiberId++, definition, {
      ...(definition.config ?? {}),
      ...(config ?? {}),
    });
    const childCtx = this.root.createChild(fiber);

    try {
      fiber.setState('PENDING');
      for (const dependency of definition.inject ?? []) {
        await childCtx.waitForService(dependency);
      }
      fiber.setState('LOADING');
      const returned = await definition.apply(childCtx, fiber.config);
      fiber.setPluginDisposer(returned);
      fiber.setState('ACTIVE');
      this.bus.emit('fiber:activated', { uid: fiber.uid, name: fiber.name }).catch(() => undefined);
    } catch (error) {
      fiber.setState('FAILED', error as Error);
      await fiber.dispose();
      throw error;
    }

    return async () => {
      await fiber.dispose();
      this.bus.removeOwner(fiber.uid);
    };
  }

  listServices(): Array<{ name: string; ownerId: number }> {
    const local = [...this.services.values()].map((record) => ({
      name: record.name,
      ownerId: record.ownerId,
    }));
    return this.parent ? [...local, ...this.parent.listServices()] : local;
  }
}
