// 插件与 Hook：OpenCode 的扩展点不是“插件容器”，而是五个域的 hook 链。
// 内置的 per-model 提示词、patch 工具替换、权限评估都由同一套 hook 驱动。
export type HookDomain = 'aisdk' | 'session' | 'permission' | 'shell' | 'tool';

export interface HookRecord {
  domain: HookDomain;
  name: string;
  owner: string;
  fn: (payload: any) => any | Promise<any>;
}

export class HookBus {
  private records: HookRecord[] = [];
  calls: string[] = [];

  on(domain: HookDomain, name: string, owner: string, fn: (payload: any) => any | Promise<any>): () => void {
    const record: HookRecord = { domain, name, owner, fn };
    this.records.push(record);
    return () => {
      const index = this.records.indexOf(record);
      if (index >= 0) this.records.splice(index, 1);
    };
  }

  listeners(domain: HookDomain, name: string): HookRecord[] {
    return this.records.filter((record) => record.domain === domain && record.name === name);
  }

  // 顺序执行，回调直接修改 payload；这就是 OpenCode “change the event in place” 的语义。
  async run(domain: HookDomain, name: string, payload: any): Promise<any> {
    this.calls.push(`${domain}.${name}`);
    for (const record of this.listeners(domain, name)) {
      await record.fn(payload);
    }
    return payload;
  }
}

export interface PluginSpec {
  id: string;
  setup: (ctx: any) => void | Promise<void>;
}

export const Plugin = {
  define(spec: PluginSpec): PluginSpec {
    return spec;
  },
};

export function installPlugin(hooks: HookBus, plugin: PluginSpec, ctx: any = {}): string {
  plugin.setup({ ...ctx, hooks, on: (domain: string, name: string, fn: any) => hooks.on(domain as HookDomain, name, plugin.id, fn) });
  return plugin.id;
}

// 给演示用的小插件：往 hook 链里塞一个可观察的回调。
export function defineHookPlugin(id: string, register: (on: any) => void): PluginSpec {
  return Plugin.define({
    id,
    setup(ctx: any) {
      register(ctx.on);
    },
  });
}