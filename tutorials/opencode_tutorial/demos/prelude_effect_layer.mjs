// 前置课 0.2：Effect 的最小直觉——Service 是标签，Layer 是“带依赖的构造配方”，provide 按依赖拓扑解析。
export const name = 'prelude_effect_layer';

export async function run() {
  const Logger = 'Logger';
  const Config = 'Config';
  const Repo = 'Repo';
  const App = 'App';

  const layers = {
    [Logger]: { deps: [], make: () => ({ log: (msg) => `[log] ${msg}` }) },
    [Config]: { deps: [], make: () => ({ dbPath: '/data/app.db' }) },
    [Repo]: { deps: [Logger, Config], make: ({ Logger: logger, Config: config }) => ({ find: (id) => `${logger.log(`find ${id}`)} in ${config.dbPath}` }) },
    [App]: { deps: [Repo], make: ({ Repo: repo }) => ({ run: (id) => repo.find(id) }) },
  };

  // 这就是 Layer.build / Effect.provide 在概念上做的事：先满足依赖，再构造自身。
  async function provide(defs) {
    const built = new Map();
    const order = [];
    async function get(tag) {
      if (built.has(tag)) return built.get(tag);
      const def = defs[tag];
      if (!def) throw new Error(`missing service: ${tag}`);
      const deps = {};
      for (const dep of def.deps) deps[dep] = await get(dep);
      const service = await def.make(deps);
      built.set(tag, service);
      order.push(tag);
      return service;
    }
    for (const tag of Object.keys(defs)) await get(tag);
    return { built, order };
  }

  const ok = await provide(layers);
  const app = ok.built.get(App);

  let missing = '';
  try {
    await provide({ [App]: { deps: [Repo], make: ({ Repo: repo }) => repo } });
  } catch (error) {
    missing = error.message;
  }

  return {
    order: ok.order, // Config/Logger 谁先被遍历到取决于定义顺序，但 Repo 一定在两者之后
    output: app.run(42),
    missingDependencyError: missing,
    lesson: 'Effect 把依赖写成类型化的标签，缺失依赖在组装期就失败，而不是运行到一半才 undefined',
  };
}