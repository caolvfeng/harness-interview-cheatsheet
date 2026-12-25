import type { Context } from './context.ts';
import type { Plugin, Profile } from './types.ts';

/**
 * 教学版 Profile 组装器。
 * 真实 DSH 从 package.json、bundle 和 cordis.yml 加载；这里用 JSON + 工厂表模拟。
 */
export class ProfileLoader {
  private factories = new Map<string, Plugin>();

  register(name: string, plugin: Plugin): () => void {
    this.factories.set(name, plugin);
    return () => this.factories.delete(name);
  }

  async mount(ctx: Context, profile: Profile): Promise<Array<() => void | Promise<void>>> {
    const disposers: Array<() => void | Promise<void>> = [];
    for (const entry of profile.entries) {
      const plugin = this.factories.get(entry.plugin);
      if (!plugin) throw new Error(`Profile 引用了未注册插件：${entry.plugin}`);
      const definition = typeof plugin === 'function' ? { name: entry.plugin, apply: plugin } : plugin;
      const withId = { ...definition, id: entry.id, disabled: entry.disabled ?? definition.disabled };
      const disposer = await ctx.plugin(withId, entry.config);
      disposers.push(disposer);
    }
    return disposers;
  }
}
