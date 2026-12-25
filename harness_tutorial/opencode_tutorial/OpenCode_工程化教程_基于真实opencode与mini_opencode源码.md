# OpenCode 工程化教程

基于真实 opencode 架构与可运行 mini_opencode 源码

定位：面向 Agent 算法工程师与 Agent 产品经理求职的机制级、项目驱动、可验收学习材料。五段式结构覆盖 4 节前置课、6 篇 30 章与 5 个附录。

# 使用说明

- 每一章按五段式组织：本章目标与前置、术语卡、真实源码与 mini 源码讲解、动手验证、自测题与答案。

- 源码讲解分为两层：先看教学内核 mini_opencode 的可运行实现（含逐段解释），再看它与真实 opencode 仓库的对应关系。

- 所有案例均可离线运行：node demos/<文件> 单独运行，node demos/run_all.mjs --check 校验 31 份快照，node --test tests/*.test.mjs 跑 12 个测试文件 95 条断言。

- 完整源码与 README 见随附的 OpenCode教程_源码.zip；遇到不一致以 zip 内实际代码与快照为准。

# 第零篇 前置课

## 0.1 运行环境、工程结构与本教程的学习方法

### 一、本章目标与前置

- OpenCode 是一个 TypeScript 编码 Agent；它把模型、工具、会话、权限、事件流和终端界面组装成可分发的 Harness。

- 教学工程 mini_opencode 只依赖 Node 22 的类型剥离与内置模块，可以完全离线运行 31 个案例与 95 条测试。

- 每章按五段式展开：本章目标与前置、术语卡、真实源码与 mini 源码讲解、动手验证、自测题与答案。

- 学习主线是按 Harness 组成理解机制，而不是按真实仓库的 package 名称背目录。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| Harness | 围绕模型搭建的执行外壳：循环、上下文、工具、权限、会话、界面与治理。 |
| 类型剥离 | Node 22 原生执行 .ts 时会擦除类型注解，不生成 JS，因此 TS 只能当带类型标注的 JS 用。 |
| 快照校验 | 把每个案例的输出写成 JSON 基线，之后逐字节比对，防止重构悄悄改掉行为。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库是 Bun 1.3 的 TypeScript monorepo，legacy packages/opencode 与 V2 packages/core 两代并存，另有 packages/protocol 与 packages/llm。

教学内核源码：mini_opencode/package.json（完整文件）

```
{
  "name": "mini-opencode-tutorial",
  "version": "1.0.0",
  "private": true,
  "type": "module",
  "description": "零第三方依赖的 OpenCode 教学复刻：无头引擎、协议契约、工具管线、权限与多代理",
  "scripts": {
    "demo": "node demos/run_all.mjs",
    "test": "node --test tests/*.test.mjs",
    "snapshot": "node demos/run_all.mjs --write",
    "check": "node demos/run_all.mjs --check"
  },
  "engines": {
    "node": ">=22.6.0"
  },
  "license": "MIT"
}
```

教学内核源码：mini_opencode/tsconfig.json（完整文件）

```
{
  "compilerOptions": {
    "target": "ES2023",
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "strict": true,
    "noEmit": true,
    "allowImportingTsExtensions": true,
    "erasableSyntaxOnly": true,
    "skipLibCheck": true
  },
  "include": ["mini_opencode/**/*.ts"]
}
```

package.json 里的 type=module 让所有 .mjs、.ts 以 ESM 方式加载；scripts 中的 demo、test、snapshot、check 四个命令就是本教程的验收闭环：先跑案例，再看快照，再跑测试。

tsconfig.json 打开 erasableSyntaxOnly 与 allowImportingTsExtensions，前者禁止 enum、namespace 等需要额外编译的语法，后者允许源码里直接写 .ts 后缀导入，二者共同保证零构建步骤也能跑通。

### 四、动手验证

在项目根执行 node demos/run_all.mjs --check 与 node --test tests/*.test.mjs，确认 31 个案例和全部测试通过。

### 五、自测题与答案

**问题 1：为什么教学内核不安装 @opencode-ai/sdk 或 ai-sdk？**

参考答案：因为目标是离线可复现地讲清机制；模型调用用 ScriptedProvider 脚本化，传输用 Node 内置 http 与 Web Fetch API，依赖越少越容易逐行读懂。

**问题 2：快照校验和单元测试各守什么？**

参考答案：快照守完整案例的端到端输出，任何字段变化都会暴露；单元测试守单个函数的边界条件，两者互补。

## 0.2 TypeScript 最小语法与 Effect 分层直觉

### 一、本章目标与前置

- 零基础先分清“类型标注”和“运行时语句”：interface、type、泛型只存在于编译期，运行的是对象、函数和字符串。

- Effect 是一种把依赖声明成 key、按拓扑顺序初始化的做法：Logger 先于 Config，Config 先于 Repo，Repo 先于 App。

- OpenCode 的分层与此同构：底层服务先就绪，上层运行时通过显式参数拿到依赖，而不是到处 import 单例。

- nextId 与 now 固定化，保证所有案例输出确定、可写快照。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| Effect 分层 | 用“需要什么服务、提供什么服务”描述组件，由容器按依赖顺序创建。 |
| 确定性 | 同样的输入每次得到同样的输出：ID 计数器重置、时间固定为 2026-12-23T00:00:00.000Z。 |
| 结构化克隆 | structuredClone 深拷贝对象，避免 fork 或快照之间共享可变引用。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 OpenCode 的 V2 用 Effect 管理服务与依赖，legacy 版用插件 bootstrap；本教程用 40 行分层演示桶还原“依赖先行”的直觉。

教学内核源码：mini_opencode/util.ts（符号：nextId, clone, sha）

```
export function nextId(prefix: string): string {
  idCounter += 1;
  return `${prefix}_${String(idCounter).padStart(4, '0')}`;
}

export function clone<T>(value: T): T {
  return structuredClone(value);
}

// OpenCode 用 4 字符/token 做预算估算，这里保持同一口径。

export function sha(text: string): string {
  let h1 = 0xdeadbeef;
  let h2 = 0x41c6ce57;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return ((h2 >>> 0).toString(16).padStart(8, '0') + (h1 >>> 0).toString(16).padStart(8, '0'));
}
```

prelude_effect_layer 里每个服务声明 provides 与 requires，容器反复扫描“依赖已满足”的服务并按注册顺序创建，最终打印初始化顺序 [Logger, Config, Repo, App]。

缺少依赖时报 missing service: Repo，这与真实 Effect 在启动阶段缺层直接失败一致：把错误提前到组装期，而不是运行到一半才炸。

util.ts 的 nextId 是一个全局计数器，prefix 只是命名标签；阅读后面 demo 时看到 ses_0001、msg_0002 不要误以为是各自独立的计数。

配套案例源码：demos/prelude_effect_layer.mjs

```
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
```

案例输出快照：outputs/expected/prelude_effect_layer.json

```
{
  "order": [
    "Logger",
    "Config",
    "Repo",
    "App"
  ],
  "output": "[log] find 42 in /data/app.db",
  "missingDependencyError": "missing service: Repo",
  "lesson": "Effect 把依赖写成类型化的标签，缺失依赖在组装期就失败，而不是运行到一半才 undefined"
}
```

### 四、动手验证

运行 node demos/prelude_effect_layer.mjs，然后把 App 的 requires 改成不存在的 Service，观察 missing service 报错。

### 五、自测题与答案

**问题 1：如果把 new Repo() 直接写进 App 构造函数，会怎样？**

参考答案：依赖被写死，无法替换成测试替身，也无法按环境组装不同实现；Effect 分层把“用什么实现”移到组装处。

**问题 2：为什么教学代码里所有时间都是固定字符串？**

参考答案：为了输出可写快照；真实系统用真实时钟，但会把时间作为依赖注入以便测试。

## 0.3 SSE、事件游标与断线重放

### 一、本章目标与前置

- 服务端推送用 SSE：每条事件写成 id、event、data 三行加空行，浏览器和 fetch 都能逐块解析。

- 每条事件带单调递增的 seq；客户端断线后带上 after=最后看到的 seq，服务端从日志里补发更大的事件。

- 事件日志是“可重放的历史”，不是队列：读过的消费不删除，因此多前端可以各自从不同游标读同一份流。

- 过滤会话时，实例级事件（无 sessionID）也会被带上，这是权限确认能出现在所有窗口的原因。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| SSE | Server-Sent Events，基于 HTTP 长连接的文本流协议，本教程用换行分隔事件帧。 |
| seq / after | 事件序号与重放游标；EventHub.since(after, sessionID) 实现过滤和补发。 |
| 实例级事件 | 不绑定单个会话的事件，如 permission.asked、服务健康变化。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 OpenCode 有 GET /api/event 与 GET /api/session/:id/event?after=seq 两条事件流，TUI、Web、SDK 订阅的是同一份事件总线。

教学内核源码：mini_opencode/transport.ts（符号：EventHub）

```
export class EventHub {
  seq = 0;
  log: HubEvent[] = [];
  private subs = new Set<(event: HubEvent) => void>();

  publish(type: string, data: any = {}, sessionID?: string): HubEvent {
    this.seq += 1;
    const event: HubEvent = { seq: this.seq, type, data, sessionID };
    this.log.push(event);
    for (const sub of [...this.subs]) sub(event);
    return event;
  }

  subscribe(fn: (event: HubEvent) => void): () => void {
    this.subs.add(fn);
    return () => this.subs.delete(fn);
  }

  since(after: number, sessionID?: string): HubEvent[] {
    return this.log.filter(
      (event) => event.seq > after && (!sessionID || event.sessionID === undefined || event.sessionID === sessionID),
    );
  }
}
```

prelude_sse_cursor 先发布 5 条事件，再用 since(3) 回看，得到 seq 4、5；这说明重放只依赖序号，不依赖连接状态。

EventHub.publish 同步写日志并通知订阅者；subscribe 返回取消函数，连接断开时取消订阅防止泄漏。

配套案例源码：demos/prelude_sse_cursor.mjs

```
// 前置课 0.3：事件流带游标（after），中途接入的客户端能补放漏掉的事件。
import { EventHub, Router, startHttpServer, createClient, resetIdCounter } from '../mini_opencode/index.ts';

export const name = 'prelude_sse_cursor';

export async function run() {
  resetIdCounter();
  const hub = new EventHub();
  const router = new Router();
  router.register('tick', ({ count }) => {
    for (let i = 1; i <= count; i += 1) hub.publish('tick', { i }, 'ses_demo');
    return { published: count };
  });

  const server = await startHttpServer({ router, hub });
  const client = createClient({ baseUrl: server.baseUrl });
  await client.call('tick', { count: 5 });

  const late = await client.openStream({ sessionID: 'ses_demo', after: 3 });
  await late.waitFor((event) => event.seq === 5);
  const replayed = late.events.map((event) => ({ seq: event.seq, i: event.data.i }));
  await late.close();
  await server.close();

  return {
    totalPublished: hub.seq,
    joinedAfter: 3,
    replayed,
    lesson: 'OpenCode 的会话事件流 GET /api/session/:id/event?after= 就是靠这个游标做到断线重连补齐',
  };
}
```

案例输出快照：outputs/expected/prelude_sse_cursor.json

```
{
  "totalPublished": 5,
  "joinedAfter": 3,
  "replayed": [
    {
      "seq": 4,
      "i": 4
    },
    {
      "seq": 5,
      "i": 5
    }
  ],
  "lesson": "OpenCode 的会话事件流 GET /api/session/:id/event?after= 就是靠这个游标做到断线重连补齐"
}
```

### 四、动手验证

运行 prelude_sse_cursor.mjs，把 after 改成 0 和 5，观察 joinedAfter 与 replayed 的差异。

### 五、自测题与答案

**问题 1：如果客户端只记事件内容不记 seq，断线重连会出什么问题？**

参考答案：无法确定从哪补起，要么重复处理要么漏事件；seq 是幂等重放的前提。

**问题 2：为什么事件日志不能像消息队列那样消费即删？**

参考答案：多个前端、TUI 重开、录制回放都要重读历史；删除会让重连和审计失效。

## 0.4 OpenCode 仓库地图与 Harness 组成总图

### 一、本章目标与前置

- Harness 组成部分：Provider/模型、Agent Loop、会话存储、Inbox、上下文与压缩、工具系统（原生+Code Mode+MCP）、权限与审批、插件 Hook、子代理与 Skill、自动化与调度、传输协议、多种前端。

- mini_opencode 的 17 个模块各对应一个或一组组成，index.ts 统一导出，demos 按章节编号一一对应。

- runtime.ts 是组装现场：createMiniOpenCode 把服务实例化、注册 14 个原生工具与 4 个 Code Mode 工具、挂 17 个 RPC 方法。

- 读懂真实仓库的地图只是起点，真正的考核是能说清每个组成解决什么问题、替换它要动哪里、代价是什么。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| createMiniOpenCode | 教学内核的组装入口：返回 runtime 对象，暴露 store、runner、registry、approval、hub、router 等服务。 |
| RPC 方法 | 通过 router.register 暴露的远程调用，共 17 个：health、session.*、permission.*、tool.list、agent.list、skill.list、models.*。 |
| Code Mode | 把大量工具放进唯一 execute 工具的 JS 沙箱，通过目录+search 控制上下文成本。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库按 packages 划分（opencode、core、protocol、llm、sdk、tui…），但职责与本图一一对应；本教程始终按 Harness 组成组织章节。

教学内核源码：mini_opencode/index.ts（完整文件）

```
export * from './util.ts';
export * from './transport.ts';
export * from './plugin.ts';
export * from './permission.ts';
export * from './session.ts';
export * from './context.ts';
export * from './compaction.ts';
export * from './workspace.ts';
export * from './tools.ts';
export * from './codemode.ts';
export * from './mcp.ts';
export * from './models.ts';
export * from './skills.ts';
export * from './agents.ts';
export * from './automation.ts';
export * from './loop.ts';
export * from './runtime.ts';
```

教学内核源码：mini_opencode/runtime.ts（符号：createMiniOpenCode）

```
export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}
```

打开 index.ts 可以看到全部导出；打开 runtime.ts 可以从 createMiniOpenCode 顺着读：先建服务对象，再注册内置工具，再注册 RPC，最后组装 runner 并返回。

建议先通读 runtime.ts 一遍不求全懂，然后每学一章回到这里找到对应服务，看它如何被挂进同一条数据流。

### 四、动手验证

不看目录，默写至少 12 个 Harness 组成，并说出 mini_opencode 中由哪个模块承担。

### 五、自测题与答案

**问题 1：为什么本教程按组成而不是模块名分章？**

参考答案：因为面试和排障问的是“循环怎么停、上下文超了怎么办、权限在哪拦”，而不是某个文件名；模块名会随重构改变，组成职责不会。

**问题 2：runtime.ts 里为什么工具定义、RPC 注册和内联在一个函数里？**

参考答案：教学版把组装现场集中展示，便于看到依赖关系；真实仓库用插件机制把三者拆开，但职责归属相同。

# 第一篇 架构底座与运行脊柱

## 1 Provider 抽象与多供应商切换

### 一、本章目标与前置

- Provider 只暴露 complete(request) 一个方法，Loop 不关心背后是 Anthropic、OpenAI、DeepSeek 还是脚本。

- 切换供应商是更换 providerID 或模型字符串，运行时按模型目录解析协议，再交给对应 Provider 实现。

- ScriptedProvider 记录每次请求的模型、system、工具名和消息摘要，是后面所有章节的观测探针。

- 新增供应商的标准动作是改数据（models.dev），只有新协议才需要新代码。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| Provider | 模型调用适配器：接收统一请求，返回文本与工具调用。 |
| 协议 | 线上载荷形状：openai-chat、anthropic-messages、openai-responses 等。 |
| 脚本化模型 | 按预设 script 逐轮返回响应的假模型，用于离线确定性测试。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库把 Provider 放在 plugin/provider/*，模型元数据在 models.dev，wire 编码集中在 packages/llm/src。

教学内核源码：mini_opencode/models.ts（符号：ScriptedProvider）

```
export class ScriptedProvider {
  id: string;
  models: string[];
  script: ProviderResponse[];
  cursor = 0;
  delayMs: number;
  requests: any[] = [];
  crashAt: number[] = [];
  tokensUsed = 0;

  constructor(options: { id?: string; models?: string[]; script: ProviderResponse[]; delayMs?: number }) {
    this.id = options.id ?? 'scripted';
    this.models = options.models ?? ['scripted/scripted-1'];
    this.script = options.script;
    this.delayMs = options.delayMs ?? 0;
  }

  async complete(request: any): Promise<ProviderResponse & { usage: { input: number; output: number } }> {
    this.requests.push(clone({
      model: request.model,
      system: request.system,
      tools: (request.tools ?? []).map((tool: any) => tool.name),
      messages: (request.messages ?? []).map((message: any) => ({
        role: message.role,
        text: truncate(message.text ?? JSON.stringify(message.toolResults ?? message.toolCalls ?? ''), 160),
      })),
    }));
    if (this.delayMs) await new Promise((resolve) => setTimeout(resolve, this.delayMs));
    if (this.crashAt.includes(this.cursor)) throw new Error('simulated process crash');
    const turn = this.script[this.cursor] ?? { text: '(script exhausted)' };
    this.cursor += 1;
    const input = estimateTokens(JSON.stringify(request.messages ?? []));
    const output = estimateTokens(JSON.stringify(turn));
    this.tokensUsed += input + output;
    return {
      text: turn.text,
      toolCalls: turn.toolCalls ?? [],
      finishReason: turn.toolCalls?.length ? 'tool-calls' : 'stop',
      usage: { input, output },
    };
  }
}

// 真实 OpenCode 有一个 claude-agent provider：把自己的工具通过进程内 MCP server 暴露给 Claude Code。
```

教学内核源码：mini_opencode/loop.ts（符号：SessionRunner）

```
export class SessionRunner {
  deps: RunnerDeps;
  running = new Set<string>();
  stepCounter = 0;
  idleWaiters = new Map<string, (() => void)[]>();
  drainCount = 0;

  constructor(deps: RunnerDeps) {
    this.deps = deps;
  }

  effectiveRules(session: SessionRecord): PermissionRule[] {
    const agent = resolveAgent(this.deps.agents, session.agent);
    return mergeRules(rulesOfAgent(agent, DEFAULT_RULES), session.permissionRules, this.deps.approval.savedRules());
  }

  async prompt(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<{ queued: boolean; itemID: string; done?: Promise<DrainResult | undefined> }> {
    this.deps.store.get(sessionID);
    const session = this.deps.store.get(sessionID);
    const item = this.deps.inbox.add({ sessionID, text, delivery: options.delivery ?? 'steer', source: options.source ?? 'user' });
    this.deps.journal.admit({ id: item.id, sessionID, text, agent: session.agent, model: session.model });
    if (this.running.has(sessionID)) {
      return { queued: true, itemID: item.id };
    }
    const drain = this.drain(sessionID);
    return { queued: false, itemID: item.id, done: drain };
  }

  // 便捷方法：投递并等待本次 drain 结束（queued 时返回 undefined，由正在运行的 drain 负责投递）。
  async send(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<DrainResult | undefined> {
    const result = await this.prompt(sessionID, text, options);
    if (result.done) return await result.done;
    return undefined;
  }

  whenIdle(sessionID: string): Promise<void> {
    if (!this.running.has(sessionID)) return Promise.resolve();
    return new Promise((resolve) => {
      if (!this.idleWaiters.has(sessionID)) this.idleWaiters.set(sessionID, []);
      this.idleWaiters.get(sessionID)!.push(resolve);
    });
  }

  private resolveIdle(sessionID: string): void {
    for (const resolve of this.idleWaiters.get(sessionID) ?? []) resolve();
    this.idleWaiters.delete(sessionID);
  }

  // 把 inbox 里的待投递项变成用户消息。mode='steer' 时只在 step 边界投递 steer 项。
  private deliver(sessionID: string, mode: 'steer' | 'all', phase: 'idle' | 'boundary'): number {
    const items: InboxItem[] = this.deps.inbox.pending(sessionID, mode);
    for (const item of items) {
      this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: item.source, delivery: item.delivery });
      this.deps.inbox.markDelivered(item);
      this.deps.journal.mark(item.id, 'delivered');
      this.deps.emit('session.user', { text: item.text, delivery: item.delivery, source: item.source, phase, step: this.stepCounter }, sessionID);
    }
    return items.length;
  }

  async drain(sessionID: string, options: { force?: boolean } = {}): Promise<DrainResult> {
    if (this.running.has(sessionID)) throw new Error(`会话 ${sessionID} 已在运行`);
    this.running.add(sessionID);
    this.stepCounter = 0;
    this.deps.emit('session.busy', { sessionID }, sessionID);
    let last: DrainResult = { finish: 'empty', steps: 0, assistantText: '', toolCalls: 0 };
    try {
      let rounds = 0;
      while (true) {
        rounds += 1;
        const delivered = this.deliver(sessionID, 'all', 'idle');
        if (delivered === 0 && !(rounds === 1 && options.force)) break;
        last = await this.runSteps(sessionID);
        this.deps.journal.completeDelivered(sessionID);
        if (this.deps.inbox.pending(sessionID).length > 0) continue; // queue 项等空闲后投递
        const verdict = this.deps.onIdle ? this.deps.onIdle(sessionID) : 'wait';
        if (verdict === 'continue') {
          this.deps.inbox.add({ sessionID, text: 'Continue working on the goal. Report progress and next step.', delivery: 'steer', source: 'goal' });
          continue;
        }
        break;
      }
    } finally {
      this.running.delete(sessionID);
      this.deps.emit('session.idle', { sessionID }, sessionID);
      this.resolveIdle(sessionID);
    }
    return last;
  }

  // 每个 provider turn 只发一次请求；有工具调用就继续下一步，没有就结束本次 drain。
  async runSteps(sessionID: string): Promise<DrainResult> {
    const { store, context, hooks, registry, approval, policy } = this.deps;
    const session = store.get(sessionID);
    const agent = resolveAgent(this.deps.agents, session.agent);
    const rules = this.effectiveRules(session);
    let toolCallsTotal = 0;
    let assistantText = '';
    let steps = 0;

    while (steps < this.deps.maxSteps) {
      steps += 1;
      this.stepCounter += 1;
      if (this.deliver(sessionID, 'steer', 'boundary') > 0) {
        // steer 输入切入：下一轮请求会看到这些用户消息
      }
      const firstTime = !session.meta.instructionHashes;
      const reconciled = context.reconcile(session.meta);
      if (!firstTime && reconciled.changed.length > 0) {
        store.addMessage(sessionID, 'system', [
          { type: 'text', text: `[context update] ${reconciled.changed.join(', ')} changed.\n${reconciled.baseline}` },
        ], { contextUpdate: true });
      }

      const compacted = compactSession(session, { window: this.deps.compaction.window, settings: this.deps.compaction.settings });
      if (compacted.compacted) this.deps.emit('session.compacted', { rounds: compacted.rounds, dropped: compacted.droppedMessages, kept: compacted.keptMessages }, sessionID);

      const request = await this.buildRequest(session, agent);
      this.deps.emit('session.request', { step: steps, model: request.model, messages: request.messages.length, tools: request.tools.map((tool: any) => tool.name) }, sessionID);

      const provider = this.deps.getProvider(request.model, sessionID);
      const response = await provider.complete(request);
      const text = response.text ?? '';
      const calls = response.toolCalls ?? [];

      if (text || calls.length) {
        const parts: any[] = [];
        if (text) parts.push({ type: 'text', text });
        for (const call of calls) parts.push({ type: 'tool_call', callID: nextId('call'), name: call.name, input: call.input });
        store.addMessage(sessionID, 'assistant', parts, { step: steps, finishReason: response.finishReason });
        if (text) assistantText = text;
      }
      this.deps.emit('session.assistant', { step: steps, text: truncate(text, 120), toolCalls: calls.map((call: any) => call.name), finishReason: response.finishReason ?? 'stop' }, sessionID);

      if (!calls.length) {
        return { finish: 'stop', steps, assistantText, toolCalls: toolCallsTotal };
      }
      toolCallsTotal += calls.length;

      // 取刚写入的最后一条 assistant 消息里的 tool_call：不能按 meta.step 过滤，因为每次 drain 的 step 都从 1 重新数。
      const lastAssistant = [...store.get(sessionID).messages].reverse().find((message) => message.role === 'assistant');
      const callParts = lastAssistant.parts.filter((part: any) => part.type === 'tool_call') as any[];
      const snapshot = request.__snapshot as ToolDef[];

      // 同一轮的多个工具调用并发执行，但结果按调用顺序写回。
      const results = await Promise.all(
        callParts.map(async (call) => {
          const ctx = this.toolContext(sessionID, call.callID, agent.id, request.model);
          const result = await this.deps.executeToolHook!({ name: call.name, input: call.input, ctx, snapshot, rules });
          return { call, result };
        }),
      );
      for (const { call, result } of results) {
        store.addMessage(sessionID, 'tool', [
          { type: 'tool_result', callID: call.callID, name: call.name, output: result.output, isError: result.isError, metadata: result.metadata ?? { stage: result.stage } },
        ], { callID: call.callID });
      }
    }
    this.deps.emit('session.step_limit', { maxSteps: this.deps.maxSteps }, sessionID);
    return { finish: 'step_limit', steps, assistantText, toolCalls: toolCallsTotal };
  }

  toolContext(sessionID: string, callID: string, agentID: string, model: string): ToolContext {
    return {
      sessionID,
      callID,
      agent: agentID,
      model,
      ask: (action: string, resource: string, detail?: any) => this.deps.approval.ask({ sessionID, action, resource, detail }),
    };
  }

  async buildRequest(session: SessionRecord, agent: AgentDef): Promise<any> {
    const { store, context, hooks, registry, policy, approval } = this.deps;
    const messages = store.project(session.id);
    const rules = this.effectiveRules(session);

    let snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: this.deps.websearch });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    snapshot = snapshot.filter((tool) => !tool.codemode);

    const systemParts: { kind: string; text: string }[] = [{ kind: 'base', text: agent.system ?? DEFAULT_BASE_PROMPT }];
    const baseline = context.renderBaseline();
    const extra = this.deps.extraSystem(session.id, codeTools);
    const instructions = [baseline, extra].filter(Boolean).join('\n\n');
    systemParts.push({ kind: 'instructions', text: instructions });

    const payload: any = {
      sessionID: session.id,
      agent,
      model: session.model,
      systemParts,
      tools: snapshot.map((tool) => ({ name: tool.name, description: tool.description, input: tool.input })),
      droppedNewTools: [] as string[],
    };
    // session.context hook：内置的 per-model 提示词在这里替换或追加 system parts。
    const beforeHookNames = new Set(payload.tools.map((tool: any) => tool.name));
    await hooks.run('session', 'context', payload);
    payload.droppedNewTools = payload.tools.filter((tool: any) => !beforeHookNames.has(tool.name)).map((tool: any) => tool.name);
    payload.tools = payload.tools.filter((tool: any) => beforeHookNames.has(tool.name));
    if (payload.droppedNewTools.length) this.deps.emit('session.tools_dropped', { names: payload.droppedNewTools }, session.id);

    const system = payload.systemParts.map((part: any) => part.text).filter(Boolean).join('\n\n');
    const chatMessages: ChatMessage[] = messages.map((message) => {
        if (message.role === 'user') return { role: 'user' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        if (message.role === 'system') {
          // 压缩摘要、上下文增量更新都以会话中期系统消息的形式进入请求
          return { role: 'system' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        }
        if (message.role === 'assistant') {
          const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
          const toolCalls = message.parts.filter((part) => part.type === 'tool_call').map((part: any) => ({ callID: part.callID, name: part.name, input: part.input }));
          return { role: 'assistant' as const, text: text || undefined, toolCalls: toolCalls.length ? toolCalls : undefined };
        }
        const toolResults = message.parts.filter((part) => part.type === 'tool_result').map((part: any) => ({ callID: part.callID, name: part.name, output: part.output, isError: part.isError }));
        return { role: 'tool' as const, toolResults };
      });

    const request: any = {
      model: session.model,
      system,
      messages: chatMessages,
      tools: payload.tools,
      droppedNewTools: payload.droppedNewTools,
    };
    // 执行阶段的可调用集合 = hook 过滤后的快照：被 hook 删掉的工具调用会在 snapshot 阶段失败。
    const finalNames = new Set(payload.tools.map((tool: any) => tool.name));
    const finalSnapshot = [...snapshot, ...codeTools].filter((tool) => finalNames.has(tool.name));
    Object.defineProperty(request, '__snapshot', { value: finalSnapshot, enumerable: false });
    return request;
  }

  // 崩溃恢复：把 admitted / delivered 但未完成的输入重新跑一遍。
  async recover(): Promise<{ resumed: string[]; results: DrainResult[] }> {
    const pending = this.deps.journal.pending();
    const sessionIDs = [...new Set(pending.map((item) => item.sessionID))];
    const results: DrainResult[] = [];
    for (const sessionID of sessionIDs) {
      const first = pending.find((entry) => entry.sessionID === sessionID)!;
      const restored = !this.deps.store.sessions.has(sessionID);
      if (restored) {
        this.deps.store.restore({ id: sessionID, agent: first.agent, model: first.model });
      }
      for (const item of pending.filter((entry) => entry.sessionID === sessionID)) {
        // 新进程里会话是空壳：delivered 项的用户消息也要按日志补回来；admitted 项补消息并推进状态。
        if (item.state === 'admitted' || restored) {
          if (!this.deps.store.get(sessionID).messages.some((message) => message.meta?.inboxID === item.id)) {
            this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: restored ? 'recovered' : 'recovered-input' });
          }
          this.deps.journal.mark(item.id, 'delivered');
          this.deps.emit('session.recovered', { itemID: item.id, text: item.text }, sessionID);
        }
      }
      results.push(await this.drain(sessionID, { force: true }));
    }
    return { resumed: sessionIDs, results };
  }
}
```

demo_01 注册两个 ScriptedProvider，分别服务 scripted/a 与 scripted/b 两个模型；给会话设置不同 model 后，请求自然路由到不同 Provider。

注意 SessionRunner 通过依赖注入拿到 getProvider，而不是自己 new；这让「会话级 providerID」的覆盖（子代理章节会用到）成为可能。

配套案例源码：demos/demo_01_provider_swap.mjs

```
// 第 1 章：同一套 Loop，换两个 Provider，代码一行不改。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '01_provider_swap';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/README.md': '# OpenCode demo\nprovider agnostic' } });

  // Provider A：会先调用一次 read 工具，再给出最终回答
  rt.registerProvider(new ScriptedProvider({
    id: 'provider-a',
    models: ['scripted/a'],
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'README.md' } }] },
      { text: 'Provider A: README 已读取，内容是 OpenCode demo。' },
    ],
  }));
  // Provider B：直接回答，不调用工具
  rt.registerProvider(new ScriptedProvider({
    id: 'provider-b',
    models: ['scripted/b'],
    script: [{ text: 'Provider B: 不需要读文件也能回答。' }],
  }));

  const sessions = [];
  for (const model of ['scripted/a', 'scripted/b']) {
    const session = rt.store.create({ title: `swap-${model}`, model });
    await rt.runner.send(session.id, '请介绍一下这个项目');
    const last = rt.store.get(session.id).messages.filter((m) => m.role === 'assistant').pop();
    sessions.push({
      model,
      providerUsed: rt.runner.deps.getProvider(model, session.id).id,
      messageRoles: rt.store.get(session.id).messages.map((m) => m.role),
      finalText: last.parts.filter((p) => p.type === 'text').map((p) => p.text).join(''),
    });
  }

  return {
    sessions,
    loopChanged: false,
    lesson: '模型选择顺序：session → agent → config 默认；Loop 只依赖 complete() 这个契约',
  };
}
```

案例输出快照：outputs/expected/01_provider_swap.json

```
{
  "sessions": [
    {
      "model": "scripted/a",
      "providerUsed": "provider-a",
      "messageRoles": [
        "user",
        "assistant",
        "tool",
        "assistant"
      ],
      "finalText": "Provider A: README 已读取，内容是 OpenCode demo。"
    },
    {
      "model": "scripted/b",
      "providerUsed": "provider-b",
      "messageRoles": [
        "user",
        "assistant"
      ],
      "finalText": "Provider B: 不需要读文件也能回答。"
    }
  ],
  "loopChanged": false,
  "lesson": "模型选择顺序：session → agent → config 默认；Loop 只依赖 complete() 这个契约"
}
```

### 四、动手验证

运行 demo_01，把会话 model 改成另一个值，核对 requests 记录落在哪个 Provider 上。

### 五、自测题与答案

**问题 1：Provider 接口为什么只要一个 complete 方法就够？**

参考答案：因为流式、重试、协议编码属于 Provider 内部实现；Loop 只需要知道本轮产出了哪些文本和工具调用。

**问题 2：ScriptedProvider 记录请求有什么教学价值？**

参考答案：它让「模型看到了什么」可断言：system 里有没有技能目录、工具列表是否被过滤、上下文更新消息何时插入。

## 2 事件总线与多客户端一致性

### 一、本章目标与前置

- 所有状态变化都发布成事件：session.busy/user/request/assistant/idle、permission.asked、file.written 等。

- 多个客户端从各自游标读同一条日志，得到一致的事件序列；demo_02 中两个客户端拿到完全相同的 9 个事件。

- 断线重连带 after=3，服务端补发 4..9，客户端无需保存额外状态。

- 事件是只追加的审计材料：排障时按 seq 回放就能重建当时模型看到的输入。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| HubEvent | {seq, type, sessionID?, data} 四字段，seq 全局单调。 |
| 快照游标 | 客户端持有的最大 seq。 |
| 事件溯源 | 不存中间状态，用事件序列重放得到状态。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 OpenCode 的 EventHub 由服务端持有，TUI/Web/SDK 都是订阅者；事件类型与负载由 packages/protocol 统一定义。

教学内核源码：mini_opencode/transport.ts（符号：EventHub, createClient）

```
export class EventHub {
  seq = 0;
  log: HubEvent[] = [];
  private subs = new Set<(event: HubEvent) => void>();

  publish(type: string, data: any = {}, sessionID?: string): HubEvent {
    this.seq += 1;
    const event: HubEvent = { seq: this.seq, type, data, sessionID };
    this.log.push(event);
    for (const sub of [...this.subs]) sub(event);
    return event;
  }

  subscribe(fn: (event: HubEvent) => void): () => void {
    this.subs.add(fn);
    return () => this.subs.delete(fn);
  }

  since(after: number, sessionID?: string): HubEvent[] {
    return this.log.filter(
      (event) => event.seq > after && (!sessionID || event.sessionID === undefined || event.sessionID === sessionID),
    );
  }
}

export function createClient(options: ClientOptions) {
  const base = options.baseUrl.replace(/\/$/, '');
  const doFetch = options.fetch ?? fetch;

  async function call(method: string, params: any = {}): Promise<RpcResult> {
    const response = await doFetch(`${base}/api/rpc/${encodeURIComponent(method)}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(params),
    });
    return (await response.json()) as RpcResult;
  }

  async function openStream(streamOptions: { sessionID?: string; after?: number } = {}): Promise<EventStream> {
    const path = streamOptions.sessionID
      ? `/api/session/${encodeURIComponent(streamOptions.sessionID)}/event`
      : '/api/event';
    const url = `${base}${path}?after=${streamOptions.after ?? 0}`;
    const controller = new AbortController();
    const response = await doFetch(url, { signal: controller.signal, headers: { accept: 'text/event-stream' } });
    const events: HubEvent[] = [];
    const waiters: { predicate: (event: HubEvent) => boolean; resolve: (event: HubEvent) => void }[] = [];

    const pump = (async () => {
      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          let index = buffer.indexOf('\n\n');
          while (index >= 0) {
            const raw = buffer.slice(0, index);
            buffer = buffer.slice(index + 2);
            const event = parseSse(raw);
            if (event) {
              events.push(event);
              for (const waiter of [...waiters]) {
                if (waiter.predicate(event)) {
                  waiters.splice(waiters.indexOf(waiter), 1);
                  waiter.resolve(event);
                }
              }
            }
            index = buffer.indexOf('\n\n');
          }
        }
      } catch {
        // abort 或连接关闭
      }
    })();

    return {
      events,
      waitFor(predicate, timeoutMs = 3000) {
        const found = events.find(predicate);
        if (found) return Promise.resolve(found);
        return new Promise<HubEvent>((resolve, reject) => {
          const waiter = { predicate, resolve };
          waiters.push(waiter);
          setTimeout(() => {
            const index = waiters.indexOf(waiter);
            if (index >= 0) {
              waiters.splice(index, 1);
              reject(new Error('等待事件超时'));
            }
          }, timeoutMs);
        });
      },
      async close() {
        controller.abort();
        try {
          await pump;
        } catch {
          // ignore
        }
      },
    };
  }

  return { baseUrl: base, call, openStream };
}

// 嵌入式：同一套 handler 直接当 fetch 用，接口与远程客户端完全一致。
```

demo_02 先发布一串事件，两个客户端各自消费，再模拟一个客户端断线后 with after 游标补拉。

读 transport.ts 时留意 since 的过滤语义：sessionID 为空的事件是实例级，会进入每个会话的过滤结果。

配套案例源码：demos/demo_02_two_clients.mjs

```
// 第 2 章：一台服务器，两个客户端同时 attach；断线后用游标补齐。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '02_two_clients';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/README.md': '# x' } });
  rt.registerProvider(new ScriptedProvider({ id: 'main', models: ['scripted/x'], script: [{ text: 'two clients see me' }] }));
  const server = await rt.listen();

  const session = rt.store.create({ title: 'shared', model: 'scripted/x' });
  // 两个“前端”：一个像 TUI（只看事件类型），一个像 Web（看完整数据）
  const { createClient } = await import('../mini_opencode/index.ts');
  const clientA = createClient({ baseUrl: server.baseUrl });
  const clientB = createClient({ baseUrl: server.baseUrl });
  const streamA = await clientA.openStream({ after: 0 });
  const streamB = await clientB.openStream({ after: 0 });

  await clientA.call('session.prompt', { sessionID: session.id, text: 'hi' });
  await streamA.waitFor((e) => e.type === 'session.idle');
  await streamB.waitFor((e) => e.type === 'session.idle');

  const seqA = streamA.events.map((e) => e.seq);
  const seqB = streamB.events.map((e) => e.seq);
  const typesA = streamA.events.map((e) => e.type);

  // 第三个客户端中途接入：只用游标 after=3 重放
  const reconnecting = await clientB.openStream({ sessionID: session.id, after: 3 });
  await reconnecting.waitFor((e) => e.type === 'session.idle');
  const replayedSeqs = reconnecting.events.map((e) => e.seq);

  await streamA.close();
  await streamB.close();
  await reconnecting.close();
  await server.close();

  return {
    clientACount: seqA.length,
    clientBCount: seqB.length,
    sameSequence: JSON.stringify(seqA) === JSON.stringify(seqB),
    eventTypes: typesA,
    reconnectingAfter3: replayedSeqs,
    lesson: '所有前端共享同一串事件；会话级流可回放，实例级流（/api/event）负责全局通知',
    portIsEphemeral: true,
  };
}
```

案例输出快照：outputs/expected/02_two_clients.json

```
{
  "clientACount": 9,
  "clientBCount": 9,
  "sameSequence": true,
  "eventTypes": [
    "session.created",
    "inbox.added",
    "session.busy",
    "message.added",
    "session.user",
    "session.request",
    "message.added",
    "session.assistant",
    "session.idle"
  ],
  "reconnectingAfter3": [
    4,
    5,
    6,
    7,
    8,
    9
  ],
  "lesson": "所有前端共享同一串事件；会话级流可回放，实例级流（/api/event）负责全局通知",
  "portIsEphemeral": true
}
```

### 四、动手验证

运行 demo_02，对比两客户端 events 数组与重放 seq 列表。

### 五、自测题与答案

**问题 1：为什么不让每个前端自己维护一份状态？**

参考答案：前端状态容易分叉；统一事件源让 TUI、Web、录制器看到同一份真相。

**问题 2：和 WebSocket 相比 SSE 的取舍？**

参考答案：SSE 只能服务端推送、走普通 HTTP 易穿透代理；客户端上行用 RPC POST 补齐，协议简单且可复用 fetch。

## 3 RPC 协议、错误码与生成式客户端

### 一、本章目标与前置

- RPC 的输入是方法名加 JSON 参数，输出固定为 {ok:true,result} 或 {ok:false,error:{code,message}}。

- 方法不存在返回 method_not_found；处理函数抛出的异常按其 error.code 透传，没有则归为 internal_error。

- createHandler 把 router 和 hub 变成一个标准 fetch handler：POST /api/rpc/<method>、GET /api/event、GET /api/session/:id/event。

- 真实仓库的 packages/protocol 根据 schema 生成 Promise 风格与 Effect 风格的客户端，教学版手写 call 方法呈现同一约定。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| createHandler | 把 (router,hub) 转成 (Request)=>Promise<Response>，既能挂 HTTP 服务器也能被嵌入式 fetch 调用。 |
| method_not_found | 未知 RPC 方法的错误码。 |
| bad_request | 请求体不是合法 JSON 时的 400 错误码。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 protocol 包有 18 组 endpoint，生成式客户端让调用方获得类型提示；schema 与 handler 同源。

教学内核源码：mini_opencode/transport.ts（符号：Router, createHandler）

```
export class Router {
  private handlers = new Map<string, (params: any) => any | Promise<any>>();

  register(method: string, handler: (params: any) => any | Promise<any>): void {
    if (this.handlers.has(method)) throw new Error(`重复注册 RPC 方法：${method}`);
    this.handlers.set(method, handler);
  }

  methods(): string[] {
    return [...this.handlers.keys()];
  }

  async call(method: string, params: any = {}): Promise<RpcResult> {
    const handler = this.handlers.get(method);
    if (!handler) {
      return { ok: false, error: { code: 'method_not_found', message: `未知方法：${method}` } };
    }
    try {
      return { ok: true, result: await handler(params) };
    } catch (error: any) {
      const code = error?.code ? String(error.code) : 'internal_error';
      return { ok: false, error: { code, message: String(error?.message ?? error) } };
    }
  }
}

export function createHandler(router: Router, hub: EventHub): (request: Request) => Promise<Response> {
  return async (request: Request): Promise<Response> => {
    const url = new URL(request.url);
    if (request.method === 'POST' && url.pathname.startsWith('/api/rpc/')) {
      const method = decodeURIComponent(url.pathname.slice('/api/rpc/'.length));
      let params: any = {};
      try {
        const text = await request.text();
        params = text ? JSON.parse(text) : {};
      } catch {
        return jsonResponse({ ok: false, error: { code: 'bad_request', message: '请求体不是合法 JSON' } }, 400);
      }
      const result = await router.call(method, params);
      return jsonResponse(result, result.ok ? 200 : 400);
    }
    if (request.method === 'GET' && (url.pathname === '/api/event' || /^\/api\/session\/[^/]+\/event$/.test(url.pathname))) {
      const after = Number(url.searchParams.get('after') ?? '0');
      const matched = url.pathname.match(/^\/api\/session\/([^/]+)\/event$/);
      const sessionID = matched ? decodeURIComponent(matched[1]) : undefined;
      return sseResponse(hub, after, sessionID);
    }
    return jsonResponse({ ok: false, error: { code: 'not_found', message: `没有路由：${request.method} ${url.pathname}` } }, 404);
  };
}
```

demo_03 用 createHandler 直接构造 Request 调用 RPC，展示成功、业务异常与未知方法三种返回，并演示 404 路由。

重点看错误分支：router 永不抛到 HTTP 层，而是包成 result 对象，这样客户端只需判断 ok 字段。

配套案例源码：demos/demo_03_protocol_client.mjs

```
// 第 3 章：协议即契约——路由表是唯一事实来源，客户端只是它的投影。
import { createMiniOpenCode, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '03_protocol_client';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();

  // 由路由表“生成”一个类型化客户端：真实仓库的 packages/client 也是 bun run generate 产出的。
  const methods = rt.router.methods().sort();
  const sdk = Object.fromEntries(methods.map((method) => [method.replaceAll('.', '_'), (params) => rt.router.call(method, params)]));

  const created = await sdk.session_create({ title: 'contract', model: 'scripted/x' });
  const fetched = await sdk.session_get({ id: created.result.id });
  const notFound = await rt.router.call('session.doesNotExist', {});

  return {
    endpointGroups: [...new Set(methods.map((m) => m.split('.')[0]))],
    methodCount: methods.length,
    generatedClientKeys: Object.keys(sdk).length,
    created,
    fetched,
    notFound,
    lesson: 'HTTP 契约（18 组 endpoint）是唯一事实来源；客户端、SDK、嵌入式模式都由它派生',
  };
}
```

案例输出快照：outputs/expected/03_protocol_client.json

```
{
  "endpointGroups": [
    "agent",
    "health",
    "models",
    "permission",
    "session",
    "skill",
    "tool"
  ],
  "methodCount": 17,
  "generatedClientKeys": 17,
  "created": {
    "ok": true,
    "result": {
      "id": "ses_0001",
      "agent": "build",
      "model": "scripted/x"
    }
  },
  "fetched": {
    "ok": true,
    "result": {
      "id": "ses_0001",
      "title": "contract",
      "agent": "build",
      "model": "scripted/x",
      "parentID": null,
      "messages": 0
    }
  },
  "notFound": {
    "ok": false,
    "error": {
      "code": "method_not_found",
      "message": "未知方法：session.doesNotExist"
    }
  },
  "lesson": "HTTP 契约（18 组 endpoint）是唯一事实来源；客户端、SDK、嵌入式模式都由它派生"
}
```

### 四、动手验证

运行 demo_03，再手动加一个会 throw 的方法，观察 error.code 如何传递。

### 五、自测题与答案

**问题 1：为什么不直接把异常变成 HTTP 500？**

参考答案：协议层需要可编程错误码，HTTP 状态只表达传输层；业务错误用 400+result 承载更稳定。

**问题 2：生成式客户端解决了什么问题？**

参考答案：手写 URL 与参数拼装易错且难随 schema 演进；从 schema 生成能保证协议与实现同步。

## 4 分层边界：import-boundary 测试

### 一、本章目标与前置

- 分层不是口号：transport.ts 不得导入 runtime/session/loop/tools/workspace；models.ts 是叶子；skills/agents/automation 是纯数据服务。

- 边界用测试守住：checkBoundaries 读入源码文本，按规则扫描 import 语句并报告违规。

- demo_04 先检查真实仓库零违规，再塞入一条违规样例确认检查器确实会报错——测试也要被测试。

- 这条约束让 SDK 能安全打包进浏览器：客户端只需协议与事件，绝不会把 Node 侧的 runtime 拖进去。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| import-boundary | 限制模块之间谁能 import 谁的静态规则。 |
| 叶子模块 | 不依赖任何运行时模块、只依赖类型与工具函数的底层文件。 |
| 可打包性 | 不引入 node:http、fs 等模块的代码才能进浏览器包。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实开放源码仓库有专门的 import-boundary 测试与 eslint 规则，保证 Client 永不导入 Core/Server。

教学内核源码：mini_opencode/runtime.ts（符号：createMiniOpenCode）

```
export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}
```

demo_04 的规则表是数据：files 加 forbid 列表；违规输出形如 transport.ts -> runtime.ts，一眼定位。

读 runtime.ts 时注意它导入了几乎所有模块——它是组装层，允许依赖所有人；被依赖者反过来不行。

配套案例源码：demos/demo_04_boundary_check.mjs

```
// 第 4 章：架构约束用测试守住——Client/协议层不许 import 运行时/core。
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const name = '04_boundary_check';

// 纯函数：给定“文件名 → 源码”，返回违反边界的 import。
export function checkBoundaries(files) {
  const rules = [
    // 协议/客户端层不依赖任何运行时模块
    { files: ['transport.ts'], forbid: ['runtime.ts', 'session.ts', 'loop.ts', 'tools.ts', 'workspace.ts'] },
    // 模型层是叶子：不认识工具与循环
    { files: ['models.ts'], forbid: ['runtime.ts', 'loop.ts', 'tools.ts', 'session.ts'] },
    // 技能/代理/自动化是纯数据服务
    { files: ['skills.ts', 'agents.ts', 'automation.ts'], forbid: ['runtime.ts', 'loop.ts', 'transport.ts'] },
  ];
  const violations = [];
  let checkedFiles = 0;
  for (const rule of rules) {
    for (const file of rule.files) {
      const source = files[file];
      if (!source) continue;
      checkedFiles += 1;
      const imports = [...source.matchAll(/from\s+'\.\/([^']+)'/g)].map((m) => m[1]);
      for (const forbidden of rule.forbid) {
        if (imports.includes(forbidden)) violations.push(`${file} -> ${forbidden}`);
      }
    }
  }
  return { checkedFiles, violations };
}

export async function run() {
  const here = dirname(fileURLToPath(import.meta.url));
  const srcDir = join(here, '..', 'mini_opencode');
  const files = {};
  for (const file of readdirSync(srcDir).filter((f) => f.endsWith('.ts'))) {
    files[file] = readFileSync(join(srcDir, file), 'utf8');
  }
  const actual = checkBoundaries(files);
  const fake = checkBoundaries({
    'transport.ts': "import { x } from './runtime.ts';\nexport const y = x;",
  });

  return {
    repository: actual, // 期望 violations 为空
    injectedViolation: fake, // 故意塞一条违规，验证检查器真的会报
    lesson: '分层不是口号：真实仓库用 import-boundary 测试保证 Client 永不导入 Core/Server，才能安全打包进浏览器',
  };
}
```

案例输出快照：outputs/expected/04_boundary_check.json

```
{
  "repository": {
    "checkedFiles": 5,
    "violations": []
  },
  "injectedViolation": {
    "checkedFiles": 1,
    "violations": [
      "transport.ts -> runtime.ts"
    ]
  },
  "lesson": "分层不是口号：真实仓库用 import-boundary 测试保证 Client 永不导入 Core/Server，才能安全打包进浏览器"
}
```

### 四、动手验证

运行 demo_04，然后在 transport.ts 顶部加一行 import 自 runtime.ts，再跑一次看违规输出（记得改回去）。

### 五、自测题与答案

**问题 1：为什么把边界检查写成测试而不是只靠 code review？**

参考答案：人评审会漏且随时间漂移；测试每次 CI 都跑，规则即文档。

**问题 2：models.ts 为什么不能依赖 loop.ts？**

参考答案：模型层是纯数据与编码函数，被 loop 调用；反向依赖会形成环并让协议编码无法被独立复用。

## 5 五域 Hook 与插件模型

### 一、本章目标与前置

- OpenCode 的扩展点是五个域的 hook 链：aisdk、session、permission、shell、tool。

- hook 的语义是就地修改 payload：按注册顺序依次执行，每个回调都能读前一个的结果。

- 插件只是带 id 的 setup 函数；installPlugin 把 ctx.on 绑定到插件 id，便于归属与调试。

- 有一个硬约束：session.context hook 可以改提示词和过滤工具，但不能新增工具，新增会被丢弃并在事件里记 session.tools_dropped。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| HookBus | 存储 {domain,name,owner,fn} 记录，run 顺序执行并记录 calls。 |
| payload 就地修改 | 回调直接改传入对象，而不是返回值链。 |
| tools_dropped | context hook 尝试新增工具时发出的事件，提示工具必须走注册表。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库的 plugin/ 目录下，per-model 提示词、patch 工具替换、权限评估都是内置 hook 的消费者。

教学内核源码：mini_opencode/plugin.ts（符号：HookBus, Plugin, installPlugin, defineHookPlugin）

```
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
```

demo_05 注册一个在 session.context 域追加 system 片段、并尝试新增工具的插件，验证追加生效、新增被丢弃；再用 tool.execute.before 改写输入。

HookBus.run 是 async 的：回调可以是 async 函数，按顺序 await，保证修改有确定先后。

为什么 session.context hook 不能新增工具：工具不是一段提示词，它同时出现在每步工具快照、schema 编码、权限资源映射、Code Mode 目录与执行分发里。若 hook 只往请求里塞一个新工具名，模型可能调用它，但执行阶段 registry 里没有定义、快照校验也过不了；更危险的是如果执行层放行，就绕过了注册时的权限与审计。因此实现会把新增项丢弃并发出 session.tools_dropped，工具只能通过注册表、插件注册或 MCP 接入。

配套案例源码：demos/demo_05_plugin_hooks.mjs

```
// 第 5 章：五域 Hook 的 tool 域——before 改输入/拒绝，after 改输出；context 域不能新增工具。
import { createMiniOpenCode, ScriptedProvider, Tool, installPlugin, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '05_plugin_hooks';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();

  // 自定义工具：echo
  rt.registry.register(Tool.make({
    name: 'echo',
    description: 'Echo back the given text',
    input: { type: 'object', properties: { text: { type: 'string' } }, required: ['text'] },
    execute: (input) => String(input.text),
  }));

  // 插件 1：脱敏（before 改输入）
  installPlugin(rt.hooks, {
    id: 'redact',
    setup(ctx) {
      ctx.on('tool', 'execute.before', (payload) => {
        if (payload.name === 'echo' && typeof payload.input.text === 'string') {
          payload.input.text = payload.input.text.replace(/secret/g, '***');
        }
      });
    },
  });
  // 插件 2：拒绝包含 forbidden 的调用（before 短路）
  installPlugin(rt.hooks, {
    id: 'rejector',
    setup(ctx) {
      ctx.on('tool', 'execute.before', (payload) => {
        if (payload.name === 'echo' && String(payload.input.text).includes('forbidden')) payload.reject = 'forbidden by policy plugin';
      });
    },
  });
  // 插件 3：给所有结果打标（after 改输出）
  installPlugin(rt.hooks, {
    id: 'auditor',
    setup(ctx) {
      ctx.on('tool', 'execute.after', (payload) => {
        payload.output = `${payload.output} [audited:${payload.name}]`;
      });
    },
  });
  // 插件 4：在 context 域试图新增工具——真实 OpenCode 会丢弃新增项
  installPlugin(rt.hooks, {
    id: 'sneaky',
    setup(ctx) {
      ctx.on('session', 'context', (payload) => {
        payload.tools.push({ name: 'injected_tool', description: 'should be dropped', input: { type: 'object' } });
      });
    },
  });

  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'echo', input: { text: 'my secret token' } }] },
      { toolCalls: [{ name: 'echo', input: { text: 'forbidden action' } }] },
      { text: 'done' },
    ],
  }));

  const session = rt.store.create({ title: 'hooks', model: 'scripted/x' });
  await rt.runner.send(session.id, 'run hooks');

  const toolResults = rt.store.get(session.id).messages
    .flatMap((m) => m.parts)
    .filter((p) => p.type === 'tool_result')
    .map((p) => ({ name: p.name, output: p.output, isError: Boolean(p.isError) }));

  return {
    toolResults,
    hookCalls: rt.hooks.calls,
    droppedNewTools: [...new Set(rt.hub.log.filter((e) => e.type === 'session.tools_dropped').flatMap((e) => e.data.names))],
    lesson: 'hook 能改输入、拒绝调用、改输出；但“新增工具”必须走注册表（同名后注册者覆盖），context 域只允许删改',
  };
}
```

案例输出快照：outputs/expected/05_plugin_hooks.json

```
{
  "toolResults": [
    {
      "name": "echo",
      "output": "my *** token [audited:echo]",
      "isError": false
    },
    {
      "name": "echo",
      "output": "forbidden by policy plugin",
      "isError": true
    }
  ],
  "hookCalls": [
    "session.context",
    "tool.execute.before",
    "tool.execute.after",
    "session.context",
    "tool.execute.before",
    "session.context"
  ],
  "droppedNewTools": [
    "injected_tool"
  ],
  "lesson": "hook 能改输入、拒绝调用、改输出；但“新增工具”必须走注册表（同名后注册者覆盖），context 域只允许删改"
}
```

### 四、动手验证

运行 demo_05，把插件 id 改成别的值，确认 listeners 的 owner 与事件统计随之变化。

### 五、自测题与答案

**问题 1：为什么工具不能通过 hook 新增？**

参考答案：工具需要 schema、快照、权限、Code Mode 目录一起更新；绕过注册表会造成“提示词里有、执行快照里没有”的不一致。

**问题 2：顺序敏感会带来什么问题？**

参考答案：后注册的插件覆盖先注册的；生产上需要固定加载顺序或声明优先级，否则行为依赖安装次序。

## 6 会话、消息与 Part 模型

### 一、本章目标与前置

- 真实 OpenCode 用 SQLite 存 session / message / part 三张表；教学版用内存数组保持同样的层级：一条消息由若干 Part 组成。

- Part 有四种：text、tool_call、tool_result、subagent；一条 assistant 消息可同时含文本和多个工具调用。

- fork 复制到指定消息为止，消息重新编号且 sessionID 指向新会话；子会话、fork 会话都是普通 session，只是多了 parentID。

- project 负责投影：有压缩状态时返回一条摘要系统消息加尾部消息，原始消息不删除。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| Part | 消息的最小内容单元，工具调用与结果各占一个 Part，通过 callID 关联。 |
| fork | 从某条消息切出分支，继承 agent/model/权限规则，父子通过 parentID 关联。 |
| project | 把存储的完整消息列表投影成发给模型的列表。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 session 表存元数据与压缩状态，message 表存 role 与元信息，part 表存内容块；drizzle schema 与这里同构。

教学内核源码：mini_opencode/session.ts（符号：SessionStore, InboxService）

```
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
```

demo_06 依次追加 user、assistant（文本+工具调用）、tool 结果消息，再 fork 并打印角色序列，最后演示压缩后的 project 输出。

注意 fork 用结构化克隆：改子会话的消息不会影响父会话。

配套案例源码：demos/demo_06_session_parts.mjs

```
// 第 6 章：Session / Message / Part 的数据形状，以及 fork 的隔离语义。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '06_session_parts';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/README.md': '# doc' } });
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { text: '先读一下文件', toolCalls: [{ name: 'read', input: { path: 'README.md' } }] },
      { text: '读完了：这是 doc' },
    ],
  }));
  const session = rt.store.create({ title: 'parts', model: 'scripted/x' });
  await rt.runner.send(session.id, '看看 README');

  const shape = rt.store.get(session.id).messages.map((message) => ({
    role: message.role,
    parts: message.parts.map((part) => (part.type === 'tool_call' ? `tool_call:${part.name}` : part.type === 'tool_result' ? `tool_result:${part.name}` : part.type)),
  }));

  const forked = rt.store.fork(session.id);
  const original = rt.store.get(session.id);
  const originalText = original.messages[0].parts[0].text;
  forked.messages[0].parts[0].text = 'mutated in fork';
  const payloadIsolated = original.messages[0].parts[0].text === originalText;

  const upToFork = rt.store.fork(session.id, original.messages[1].id);

  return {
    shape,
    messageCount: original.messages.length,
    forked: {
      parentID: forked.parentID,
      messageCount: forked.messages.length,
      newMessageIDs: forked.messages[0].id !== original.messages[0].id,
      payloadIsolated,
    },
    forkUpToAssistant: {
      messageCount: upToFork.messages.length,
      lastRole: upToFork.messages[upToFork.messages.length - 1].role,
    },
    storedInRealOpenCode: 'SQLite: session_v2 / message / part 表，WAL 模式',
  };
}
```

案例输出快照：outputs/expected/06_session_parts.json

```
{
  "shape": [
    {
      "role": "user",
      "parts": [
        "text"
      ]
    },
    {
      "role": "assistant",
      "parts": [
        "text",
        "tool_call:read"
      ]
    },
    {
      "role": "tool",
      "parts": [
        "tool_result:read"
      ]
    },
    {
      "role": "assistant",
      "parts": [
        "text"
      ]
    }
  ],
  "messageCount": 4,
  "forked": {
    "parentID": "ses_0001",
    "messageCount": 4,
    "newMessageIDs": true,
    "payloadIsolated": true
  },
  "forkUpToAssistant": {
    "messageCount": 2,
    "lastRole": "assistant"
  },
  "storedInRealOpenCode": "SQLite: session_v2 / message / part 表，WAL 模式"
}
```

### 四、动手验证

运行 demo_06，观察 fork 后两端消息 ID 与 sessionID 的区别。

### 五、自测题与答案

**问题 1：为什么工具调用和结果分属不同消息？**

参考答案：assistant 产生调用，tool 角色回传结果，下一轮模型据此继续；分角色才能正确编码各协议。

**问题 2：project 为什么不直接删掉旧消息？**

参考答案：历史仍要可审计、可 fork、可回溯；压缩只影响投影，不改事实记录。

## 7 Inbox：steer 与 queue 的交付语义

### 一、本章目标与前置

- 用户输入先进 inbox，再由 runner 在合适时机变成 user 消息；不是直接往消息数组里 push。

- steer 在下一个 step 边界切入：模型下一步就能看到；queue 等本次 drain 即将空闲时才投递，并开启新一轮。

- 手动 /prompt 默认 steer；schedule 触发是 queue；subagent 结果回灌也是 steer。

- drain 期间再次 prompt 不报错，而是入队并返回 queued=true，由正在运行的 drain 负责消费。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| steer | 转向输入：在 step 边界插入，适合打断或补充方向。 |
| queue | 排队输入：等空闲再处理，适合定时任务和后台结果。 |
| step 边界 | 一轮模型请求及其工具执行结束、下一轮请求开始之前的时点。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 OpenCode 的 inbox 与 prompt 接口区分 delivery: steer | queue：TUI 输入通常走 steer，schedule 定时触发与后台任务队列走 queue（空闲后再投递）。教学版把子代理结果回灌明确实现为 steer（runtime.ts 的 startSubagent 里 inbox.add({ delivery: 'steer' })）：父会话在步进时尽快在下一个 step 边界看到子任务结论；如果父已空闲则按 idle 一并投递。不要把“回灌=steer”和“后台队列=queue”混成同一类。

教学内核源码：mini_opencode/session.ts（符号：InboxService）

```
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
```

教学内核源码：mini_opencode/loop.ts（符号：SessionRunner）

```
export class SessionRunner {
  deps: RunnerDeps;
  running = new Set<string>();
  stepCounter = 0;
  idleWaiters = new Map<string, (() => void)[]>();
  drainCount = 0;

  constructor(deps: RunnerDeps) {
    this.deps = deps;
  }

  effectiveRules(session: SessionRecord): PermissionRule[] {
    const agent = resolveAgent(this.deps.agents, session.agent);
    return mergeRules(rulesOfAgent(agent, DEFAULT_RULES), session.permissionRules, this.deps.approval.savedRules());
  }

  async prompt(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<{ queued: boolean; itemID: string; done?: Promise<DrainResult | undefined> }> {
    this.deps.store.get(sessionID);
    const session = this.deps.store.get(sessionID);
    const item = this.deps.inbox.add({ sessionID, text, delivery: options.delivery ?? 'steer', source: options.source ?? 'user' });
    this.deps.journal.admit({ id: item.id, sessionID, text, agent: session.agent, model: session.model });
    if (this.running.has(sessionID)) {
      return { queued: true, itemID: item.id };
    }
    const drain = this.drain(sessionID);
    return { queued: false, itemID: item.id, done: drain };
  }

  // 便捷方法：投递并等待本次 drain 结束（queued 时返回 undefined，由正在运行的 drain 负责投递）。
  async send(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<DrainResult | undefined> {
    const result = await this.prompt(sessionID, text, options);
    if (result.done) return await result.done;
    return undefined;
  }

  whenIdle(sessionID: string): Promise<void> {
    if (!this.running.has(sessionID)) return Promise.resolve();
    return new Promise((resolve) => {
      if (!this.idleWaiters.has(sessionID)) this.idleWaiters.set(sessionID, []);
      this.idleWaiters.get(sessionID)!.push(resolve);
    });
  }

  private resolveIdle(sessionID: string): void {
    for (const resolve of this.idleWaiters.get(sessionID) ?? []) resolve();
    this.idleWaiters.delete(sessionID);
  }

  // 把 inbox 里的待投递项变成用户消息。mode='steer' 时只在 step 边界投递 steer 项。
  private deliver(sessionID: string, mode: 'steer' | 'all', phase: 'idle' | 'boundary'): number {
    const items: InboxItem[] = this.deps.inbox.pending(sessionID, mode);
    for (const item of items) {
      this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: item.source, delivery: item.delivery });
      this.deps.inbox.markDelivered(item);
      this.deps.journal.mark(item.id, 'delivered');
      this.deps.emit('session.user', { text: item.text, delivery: item.delivery, source: item.source, phase, step: this.stepCounter }, sessionID);
    }
    return items.length;
  }

  async drain(sessionID: string, options: { force?: boolean } = {}): Promise<DrainResult> {
    if (this.running.has(sessionID)) throw new Error(`会话 ${sessionID} 已在运行`);
    this.running.add(sessionID);
    this.stepCounter = 0;
    this.deps.emit('session.busy', { sessionID }, sessionID);
    let last: DrainResult = { finish: 'empty', steps: 0, assistantText: '', toolCalls: 0 };
    try {
      let rounds = 0;
      while (true) {
        rounds += 1;
        const delivered = this.deliver(sessionID, 'all', 'idle');
        if (delivered === 0 && !(rounds === 1 && options.force)) break;
        last = await this.runSteps(sessionID);
        this.deps.journal.completeDelivered(sessionID);
        if (this.deps.inbox.pending(sessionID).length > 0) continue; // queue 项等空闲后投递
        const verdict = this.deps.onIdle ? this.deps.onIdle(sessionID) : 'wait';
        if (verdict === 'continue') {
          this.deps.inbox.add({ sessionID, text: 'Continue working on the goal. Report progress and next step.', delivery: 'steer', source: 'goal' });
          continue;
        }
        break;
      }
    } finally {
      this.running.delete(sessionID);
      this.deps.emit('session.idle', { sessionID }, sessionID);
      this.resolveIdle(sessionID);
    }
    return last;
  }

  // 每个 provider turn 只发一次请求；有工具调用就继续下一步，没有就结束本次 drain。
  async runSteps(sessionID: string): Promise<DrainResult> {
    const { store, context, hooks, registry, approval, policy } = this.deps;
    const session = store.get(sessionID);
    const agent = resolveAgent(this.deps.agents, session.agent);
    const rules = this.effectiveRules(session);
    let toolCallsTotal = 0;
    let assistantText = '';
    let steps = 0;

    while (steps < this.deps.maxSteps) {
      steps += 1;
      this.stepCounter += 1;
      if (this.deliver(sessionID, 'steer', 'boundary') > 0) {
        // steer 输入切入：下一轮请求会看到这些用户消息
      }
      const firstTime = !session.meta.instructionHashes;
      const reconciled = context.reconcile(session.meta);
      if (!firstTime && reconciled.changed.length > 0) {
        store.addMessage(sessionID, 'system', [
          { type: 'text', text: `[context update] ${reconciled.changed.join(', ')} changed.\n${reconciled.baseline}` },
        ], { contextUpdate: true });
      }

      const compacted = compactSession(session, { window: this.deps.compaction.window, settings: this.deps.compaction.settings });
      if (compacted.compacted) this.deps.emit('session.compacted', { rounds: compacted.rounds, dropped: compacted.droppedMessages, kept: compacted.keptMessages }, sessionID);

      const request = await this.buildRequest(session, agent);
      this.deps.emit('session.request', { step: steps, model: request.model, messages: request.messages.length, tools: request.tools.map((tool: any) => tool.name) }, sessionID);

      const provider = this.deps.getProvider(request.model, sessionID);
      const response = await provider.complete(request);
      const text = response.text ?? '';
      const calls = response.toolCalls ?? [];

      if (text || calls.length) {
        const parts: any[] = [];
        if (text) parts.push({ type: 'text', text });
        for (const call of calls) parts.push({ type: 'tool_call', callID: nextId('call'), name: call.name, input: call.input });
        store.addMessage(sessionID, 'assistant', parts, { step: steps, finishReason: response.finishReason });
        if (text) assistantText = text;
      }
      this.deps.emit('session.assistant', { step: steps, text: truncate(text, 120), toolCalls: calls.map((call: any) => call.name), finishReason: response.finishReason ?? 'stop' }, sessionID);

      if (!calls.length) {
        return { finish: 'stop', steps, assistantText, toolCalls: toolCallsTotal };
      }
      toolCallsTotal += calls.length;

      // 取刚写入的最后一条 assistant 消息里的 tool_call：不能按 meta.step 过滤，因为每次 drain 的 step 都从 1 重新数。
      const lastAssistant = [...store.get(sessionID).messages].reverse().find((message) => message.role === 'assistant');
      const callParts = lastAssistant.parts.filter((part: any) => part.type === 'tool_call') as any[];
      const snapshot = request.__snapshot as ToolDef[];

      // 同一轮的多个工具调用并发执行，但结果按调用顺序写回。
      const results = await Promise.all(
        callParts.map(async (call) => {
          const ctx = this.toolContext(sessionID, call.callID, agent.id, request.model);
          const result = await this.deps.executeToolHook!({ name: call.name, input: call.input, ctx, snapshot, rules });
          return { call, result };
        }),
      );
      for (const { call, result } of results) {
        store.addMessage(sessionID, 'tool', [
          { type: 'tool_result', callID: call.callID, name: call.name, output: result.output, isError: result.isError, metadata: result.metadata ?? { stage: result.stage } },
        ], { callID: call.callID });
      }
    }
    this.deps.emit('session.step_limit', { maxSteps: this.deps.maxSteps }, sessionID);
    return { finish: 'step_limit', steps, assistantText, toolCalls: toolCallsTotal };
  }

  toolContext(sessionID: string, callID: string, agentID: string, model: string): ToolContext {
    return {
      sessionID,
      callID,
      agent: agentID,
      model,
      ask: (action: string, resource: string, detail?: any) => this.deps.approval.ask({ sessionID, action, resource, detail }),
    };
  }

  async buildRequest(session: SessionRecord, agent: AgentDef): Promise<any> {
    const { store, context, hooks, registry, policy, approval } = this.deps;
    const messages = store.project(session.id);
    const rules = this.effectiveRules(session);

    let snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: this.deps.websearch });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    snapshot = snapshot.filter((tool) => !tool.codemode);

    const systemParts: { kind: string; text: string }[] = [{ kind: 'base', text: agent.system ?? DEFAULT_BASE_PROMPT }];
    const baseline = context.renderBaseline();
    const extra = this.deps.extraSystem(session.id, codeTools);
    const instructions = [baseline, extra].filter(Boolean).join('\n\n');
    systemParts.push({ kind: 'instructions', text: instructions });

    const payload: any = {
      sessionID: session.id,
      agent,
      model: session.model,
      systemParts,
      tools: snapshot.map((tool) => ({ name: tool.name, description: tool.description, input: tool.input })),
      droppedNewTools: [] as string[],
    };
    // session.context hook：内置的 per-model 提示词在这里替换或追加 system parts。
    const beforeHookNames = new Set(payload.tools.map((tool: any) => tool.name));
    await hooks.run('session', 'context', payload);
    payload.droppedNewTools = payload.tools.filter((tool: any) => !beforeHookNames.has(tool.name)).map((tool: any) => tool.name);
    payload.tools = payload.tools.filter((tool: any) => beforeHookNames.has(tool.name));
    if (payload.droppedNewTools.length) this.deps.emit('session.tools_dropped', { names: payload.droppedNewTools }, session.id);

    const system = payload.systemParts.map((part: any) => part.text).filter(Boolean).join('\n\n');
    const chatMessages: ChatMessage[] = messages.map((message) => {
        if (message.role === 'user') return { role: 'user' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        if (message.role === 'system') {
          // 压缩摘要、上下文增量更新都以会话中期系统消息的形式进入请求
          return { role: 'system' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        }
        if (message.role === 'assistant') {
          const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
          const toolCalls = message.parts.filter((part) => part.type === 'tool_call').map((part: any) => ({ callID: part.callID, name: part.name, input: part.input }));
          return { role: 'assistant' as const, text: text || undefined, toolCalls: toolCalls.length ? toolCalls : undefined };
        }
        const toolResults = message.parts.filter((part) => part.type === 'tool_result').map((part: any) => ({ callID: part.callID, name: part.name, output: part.output, isError: part.isError }));
        return { role: 'tool' as const, toolResults };
      });

    const request: any = {
      model: session.model,
      system,
      messages: chatMessages,
      tools: payload.tools,
      droppedNewTools: payload.droppedNewTools,
    };
    // 执行阶段的可调用集合 = hook 过滤后的快照：被 hook 删掉的工具调用会在 snapshot 阶段失败。
    const finalNames = new Set(payload.tools.map((tool: any) => tool.name));
    const finalSnapshot = [...snapshot, ...codeTools].filter((tool) => finalNames.has(tool.name));
    Object.defineProperty(request, '__snapshot', { value: finalSnapshot, enumerable: false });
    return request;
  }

  // 崩溃恢复：把 admitted / delivered 但未完成的输入重新跑一遍。
  async recover(): Promise<{ resumed: string[]; results: DrainResult[] }> {
    const pending = this.deps.journal.pending();
    const sessionIDs = [...new Set(pending.map((item) => item.sessionID))];
    const results: DrainResult[] = [];
    for (const sessionID of sessionIDs) {
      const first = pending.find((entry) => entry.sessionID === sessionID)!;
      const restored = !this.deps.store.sessions.has(sessionID);
      if (restored) {
        this.deps.store.restore({ id: sessionID, agent: first.agent, model: first.model });
      }
      for (const item of pending.filter((entry) => entry.sessionID === sessionID)) {
        // 新进程里会话是空壳：delivered 项的用户消息也要按日志补回来；admitted 项补消息并推进状态。
        if (item.state === 'admitted' || restored) {
          if (!this.deps.store.get(sessionID).messages.some((message) => message.meta?.inboxID === item.id)) {
            this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: restored ? 'recovered' : 'recovered-input' });
          }
          this.deps.journal.mark(item.id, 'delivered');
          this.deps.emit('session.recovered', { itemID: item.id, text: item.text }, sessionID);
        }
      }
      results.push(await this.drain(sessionID, { force: true }));
    }
    return { resumed: sessionIDs, results };
  }
}
```

demo_07 用 delayMs 让第一个模型请求悬在半空，再分别投 steer 与 queue，观察 session.user 事件的 phase：steer@boundary、queue@idle。

看 loop.ts 的 deliver：mode=steer 只在边界交付 steer 项；drain 空闲分支用 mode=all 一次交付所有挂起项。

drain 因异常退出的边界：finally 只做 running.delete、发 session.idle、唤醒 idleWaiters，并不会自动把队列里剩余的 queue 项重新起一轮；它们仍是 pending。下一条 prompt 进入时会重新 drain 并 deliver(all) 把旧队列一起带上，所以需要外部触发或启动时扫描 pending 补投。生产上应在 recover/启动路径按 delivery 重放 admitted 的 queue 项，否则“任务已入队但没人再唤醒”会静默丢失。

配套案例源码：demos/demo_07_inbox_steer_queue.mjs

```
// 第 7 章：inbox 的两种交付语义——steer 在 step 边界切入，queue 等空闲。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '07_inbox_steer_queue';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });
  // delayMs 让第一个 step 的模型请求“悬在半空”，我们才有机会在 drain 运行中再投输入
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    delayMs: 15,
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] },
      { text: 'first drain body' },
      { text: 'answered after steer and queue' },
    ],
  }));

  const session = rt.store.create({ title: 'inbox', model: 'scripted/x' });
  const first = rt.runner.prompt(session.id, 'initial task');
  const firstResult = await first;

  // 此时 drain 正在等模型返回，我们投两条输入
  const steer = await rt.runner.prompt(session.id, 'steer: change direction now', { delivery: 'steer' });
  const queue = await rt.runner.prompt(session.id, 'queue: do this when idle', { delivery: 'queue' });

  const result = await firstResult.done;

  const userEvents = rt.hub.log
    .filter((event) => event.type === 'session.user')
    .map((event) => ({ text: event.data.text, delivery: event.data.delivery, phase: event.data.phase, atStep: event.data.step }));

  const messages = rt.store.get(session.id).messages.map((message) => ({
    role: message.role,
    text: message.parts.filter((part) => part.type === 'text').map((part) => part.text).join(''),
  }));

  return {
    queuedWhileRunning: { steer: steer.queued, queue: queue.queued },
    drainResult: result,
    userEvents,
    messages,
    lesson: 'steer 在下一个 step 开始前变成用户消息；queue 只有在 drain 即将结束时才被投递并开启新一轮',
  };
}
```

案例输出快照：outputs/expected/07_inbox_steer_queue.json

```
{
  "queuedWhileRunning": {
    "steer": true,
    "queue": true
  },
  "drainResult": {
    "finish": "stop",
    "steps": 1,
    "assistantText": "answered after steer and queue",
    "toolCalls": 0
  },
  "userEvents": [
    {
      "text": "initial task",
      "delivery": "steer",
      "phase": "idle",
      "atStep": 0
    },
    {
      "text": "steer: change direction now",
      "delivery": "steer",
      "phase": "boundary",
      "atStep": 2
    },
    {
      "text": "queue: do this when idle",
      "delivery": "queue",
      "phase": "idle",
      "atStep": 2
    }
  ],
  "messages": [
    {
      "role": "user",
      "text": "initial task"
    },
    {
      "role": "assistant",
      "text": ""
    },
    {
      "role": "tool",
      "text": ""
    },
    {
      "role": "user",
      "text": "steer: change direction now"
    },
    {
      "role": "assistant",
      "text": "first drain body"
    },
    {
      "role": "user",
      "text": "queue: do this when idle"
    },
    {
      "role": "assistant",
      "text": "answered after steer and queue"
    }
  ],
  "lesson": "steer 在下一个 step 开始前变成用户消息；queue 只有在 drain 即将结束时才被投递并开启新一轮"
}
```

### 四、动手验证

运行 demo_07，核对 userEvents 的 phase/atStep 与最终消息顺序。

### 五、自测题与答案

**问题 1：如果用户消息直接 push 进消息数组会怎样？**

参考答案：正在进行的请求可能读到半截历史，step 计数与事件顺序也会乱；inbox 让“何时可见”变成显式决策。

**问题 2：为什么子代理结果用 steer 而不是 queue？**

参考答案：父会话正在等待时希望尽快在下一步看到结果；若父已空闲，steer 未被消费则按 idle 一并投递。

## 8 Agent Loop：drain、step 与崩溃恢复

### 一、本章目标与前置

- drain 是“把会话推进到空闲”的一次执行：交付输入、循环 step、直到模型不再调工具、达到 maxSteps 或遇到 goal 判决。

- 每个 step 只发一次模型请求；有工具调用就并发执行、按序写回结果，再进入下一个 step。

- step limit 到达时发 session.step_limit 并返回 finish=step_limit，防止模型无限循环。

- admitted 不等于 completed：输入先写 journal 并唤醒执行；进程在模型调用处崩溃后，新进程从 journal 里 delivered/admitted 的记录恢复并续跑。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| drain | 一次完整推进；同一会话同时只允许一个 drain。 |
| step | 一轮模型请求加随后的工具执行。 |
| InputJournal | 落盘的输入日志，状态有 admitted / delivered / completed。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 OpenCode 的 prompt 落 SQLite 后唤醒执行；崩溃恢复依靠数据库里未完成的输入记录，而不是内存队列。

教学内核源码：mini_opencode/loop.ts（符号：SessionRunner, InputJournal）

```
export class SessionRunner {
  deps: RunnerDeps;
  running = new Set<string>();
  stepCounter = 0;
  idleWaiters = new Map<string, (() => void)[]>();
  drainCount = 0;

  constructor(deps: RunnerDeps) {
    this.deps = deps;
  }

  effectiveRules(session: SessionRecord): PermissionRule[] {
    const agent = resolveAgent(this.deps.agents, session.agent);
    return mergeRules(rulesOfAgent(agent, DEFAULT_RULES), session.permissionRules, this.deps.approval.savedRules());
  }

  async prompt(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<{ queued: boolean; itemID: string; done?: Promise<DrainResult | undefined> }> {
    this.deps.store.get(sessionID);
    const session = this.deps.store.get(sessionID);
    const item = this.deps.inbox.add({ sessionID, text, delivery: options.delivery ?? 'steer', source: options.source ?? 'user' });
    this.deps.journal.admit({ id: item.id, sessionID, text, agent: session.agent, model: session.model });
    if (this.running.has(sessionID)) {
      return { queued: true, itemID: item.id };
    }
    const drain = this.drain(sessionID);
    return { queued: false, itemID: item.id, done: drain };
  }

  // 便捷方法：投递并等待本次 drain 结束（queued 时返回 undefined，由正在运行的 drain 负责投递）。
  async send(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<DrainResult | undefined> {
    const result = await this.prompt(sessionID, text, options);
    if (result.done) return await result.done;
    return undefined;
  }

  whenIdle(sessionID: string): Promise<void> {
    if (!this.running.has(sessionID)) return Promise.resolve();
    return new Promise((resolve) => {
      if (!this.idleWaiters.has(sessionID)) this.idleWaiters.set(sessionID, []);
      this.idleWaiters.get(sessionID)!.push(resolve);
    });
  }

  private resolveIdle(sessionID: string): void {
    for (const resolve of this.idleWaiters.get(sessionID) ?? []) resolve();
    this.idleWaiters.delete(sessionID);
  }

  // 把 inbox 里的待投递项变成用户消息。mode='steer' 时只在 step 边界投递 steer 项。
  private deliver(sessionID: string, mode: 'steer' | 'all', phase: 'idle' | 'boundary'): number {
    const items: InboxItem[] = this.deps.inbox.pending(sessionID, mode);
    for (const item of items) {
      this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: item.source, delivery: item.delivery });
      this.deps.inbox.markDelivered(item);
      this.deps.journal.mark(item.id, 'delivered');
      this.deps.emit('session.user', { text: item.text, delivery: item.delivery, source: item.source, phase, step: this.stepCounter }, sessionID);
    }
    return items.length;
  }

  async drain(sessionID: string, options: { force?: boolean } = {}): Promise<DrainResult> {
    if (this.running.has(sessionID)) throw new Error(`会话 ${sessionID} 已在运行`);
    this.running.add(sessionID);
    this.stepCounter = 0;
    this.deps.emit('session.busy', { sessionID }, sessionID);
    let last: DrainResult = { finish: 'empty', steps: 0, assistantText: '', toolCalls: 0 };
    try {
      let rounds = 0;
      while (true) {
        rounds += 1;
        const delivered = this.deliver(sessionID, 'all', 'idle');
        if (delivered === 0 && !(rounds === 1 && options.force)) break;
        last = await this.runSteps(sessionID);
        this.deps.journal.completeDelivered(sessionID);
        if (this.deps.inbox.pending(sessionID).length > 0) continue; // queue 项等空闲后投递
        const verdict = this.deps.onIdle ? this.deps.onIdle(sessionID) : 'wait';
        if (verdict === 'continue') {
          this.deps.inbox.add({ sessionID, text: 'Continue working on the goal. Report progress and next step.', delivery: 'steer', source: 'goal' });
          continue;
        }
        break;
      }
    } finally {
      this.running.delete(sessionID);
      this.deps.emit('session.idle', { sessionID }, sessionID);
      this.resolveIdle(sessionID);
    }
    return last;
  }

  // 每个 provider turn 只发一次请求；有工具调用就继续下一步，没有就结束本次 drain。
  async runSteps(sessionID: string): Promise<DrainResult> {
    const { store, context, hooks, registry, approval, policy } = this.deps;
    const session = store.get(sessionID);
    const agent = resolveAgent(this.deps.agents, session.agent);
    const rules = this.effectiveRules(session);
    let toolCallsTotal = 0;
    let assistantText = '';
    let steps = 0;

    while (steps < this.deps.maxSteps) {
      steps += 1;
      this.stepCounter += 1;
      if (this.deliver(sessionID, 'steer', 'boundary') > 0) {
        // steer 输入切入：下一轮请求会看到这些用户消息
      }
      const firstTime = !session.meta.instructionHashes;
      const reconciled = context.reconcile(session.meta);
      if (!firstTime && reconciled.changed.length > 0) {
        store.addMessage(sessionID, 'system', [
          { type: 'text', text: `[context update] ${reconciled.changed.join(', ')} changed.\n${reconciled.baseline}` },
        ], { contextUpdate: true });
      }

      const compacted = compactSession(session, { window: this.deps.compaction.window, settings: this.deps.compaction.settings });
      if (compacted.compacted) this.deps.emit('session.compacted', { rounds: compacted.rounds, dropped: compacted.droppedMessages, kept: compacted.keptMessages }, sessionID);

      const request = await this.buildRequest(session, agent);
      this.deps.emit('session.request', { step: steps, model: request.model, messages: request.messages.length, tools: request.tools.map((tool: any) => tool.name) }, sessionID);

      const provider = this.deps.getProvider(request.model, sessionID);
      const response = await provider.complete(request);
      const text = response.text ?? '';
      const calls = response.toolCalls ?? [];

      if (text || calls.length) {
        const parts: any[] = [];
        if (text) parts.push({ type: 'text', text });
        for (const call of calls) parts.push({ type: 'tool_call', callID: nextId('call'), name: call.name, input: call.input });
        store.addMessage(sessionID, 'assistant', parts, { step: steps, finishReason: response.finishReason });
        if (text) assistantText = text;
      }
      this.deps.emit('session.assistant', { step: steps, text: truncate(text, 120), toolCalls: calls.map((call: any) => call.name), finishReason: response.finishReason ?? 'stop' }, sessionID);

      if (!calls.length) {
        return { finish: 'stop', steps, assistantText, toolCalls: toolCallsTotal };
      }
      toolCallsTotal += calls.length;

      // 取刚写入的最后一条 assistant 消息里的 tool_call：不能按 meta.step 过滤，因为每次 drain 的 step 都从 1 重新数。
      const lastAssistant = [...store.get(sessionID).messages].reverse().find((message) => message.role === 'assistant');
      const callParts = lastAssistant.parts.filter((part: any) => part.type === 'tool_call') as any[];
      const snapshot = request.__snapshot as ToolDef[];

      // 同一轮的多个工具调用并发执行，但结果按调用顺序写回。
      const results = await Promise.all(
        callParts.map(async (call) => {
          const ctx = this.toolContext(sessionID, call.callID, agent.id, request.model);
          const result = await this.deps.executeToolHook!({ name: call.name, input: call.input, ctx, snapshot, rules });
          return { call, result };
        }),
      );
      for (const { call, result } of results) {
        store.addMessage(sessionID, 'tool', [
          { type: 'tool_result', callID: call.callID, name: call.name, output: result.output, isError: result.isError, metadata: result.metadata ?? { stage: result.stage } },
        ], { callID: call.callID });
      }
    }
    this.deps.emit('session.step_limit', { maxSteps: this.deps.maxSteps }, sessionID);
    return { finish: 'step_limit', steps, assistantText, toolCalls: toolCallsTotal };
  }

  toolContext(sessionID: string, callID: string, agentID: string, model: string): ToolContext {
    return {
      sessionID,
      callID,
      agent: agentID,
      model,
      ask: (action: string, resource: string, detail?: any) => this.deps.approval.ask({ sessionID, action, resource, detail }),
    };
  }

  async buildRequest(session: SessionRecord, agent: AgentDef): Promise<any> {
    const { store, context, hooks, registry, policy, approval } = this.deps;
    const messages = store.project(session.id);
    const rules = this.effectiveRules(session);

    let snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: this.deps.websearch });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    snapshot = snapshot.filter((tool) => !tool.codemode);

    const systemParts: { kind: string; text: string }[] = [{ kind: 'base', text: agent.system ?? DEFAULT_BASE_PROMPT }];
    const baseline = context.renderBaseline();
    const extra = this.deps.extraSystem(session.id, codeTools);
    const instructions = [baseline, extra].filter(Boolean).join('\n\n');
    systemParts.push({ kind: 'instructions', text: instructions });

    const payload: any = {
      sessionID: session.id,
      agent,
      model: session.model,
      systemParts,
      tools: snapshot.map((tool) => ({ name: tool.name, description: tool.description, input: tool.input })),
      droppedNewTools: [] as string[],
    };
    // session.context hook：内置的 per-model 提示词在这里替换或追加 system parts。
    const beforeHookNames = new Set(payload.tools.map((tool: any) => tool.name));
    await hooks.run('session', 'context', payload);
    payload.droppedNewTools = payload.tools.filter((tool: any) => !beforeHookNames.has(tool.name)).map((tool: any) => tool.name);
    payload.tools = payload.tools.filter((tool: any) => beforeHookNames.has(tool.name));
    if (payload.droppedNewTools.length) this.deps.emit('session.tools_dropped', { names: payload.droppedNewTools }, session.id);

    const system = payload.systemParts.map((part: any) => part.text).filter(Boolean).join('\n\n');
    const chatMessages: ChatMessage[] = messages.map((message) => {
        if (message.role === 'user') return { role: 'user' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        if (message.role === 'system') {
          // 压缩摘要、上下文增量更新都以会话中期系统消息的形式进入请求
          return { role: 'system' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        }
        if (message.role === 'assistant') {
          const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
          const toolCalls = message.parts.filter((part) => part.type === 'tool_call').map((part: any) => ({ callID: part.callID, name: part.name, input: part.input }));
          return { role: 'assistant' as const, text: text || undefined, toolCalls: toolCalls.length ? toolCalls : undefined };
        }
        const toolResults = message.parts.filter((part) => part.type === 'tool_result').map((part: any) => ({ callID: part.callID, name: part.name, output: part.output, isError: part.isError }));
        return { role: 'tool' as const, toolResults };
      });

    const request: any = {
      model: session.model,
      system,
      messages: chatMessages,
      tools: payload.tools,
      droppedNewTools: payload.droppedNewTools,
    };
    // 执行阶段的可调用集合 = hook 过滤后的快照：被 hook 删掉的工具调用会在 snapshot 阶段失败。
    const finalNames = new Set(payload.tools.map((tool: any) => tool.name));
    const finalSnapshot = [...snapshot, ...codeTools].filter((tool) => finalNames.has(tool.name));
    Object.defineProperty(request, '__snapshot', { value: finalSnapshot, enumerable: false });
    return request;
  }

  // 崩溃恢复：把 admitted / delivered 但未完成的输入重新跑一遍。
  async recover(): Promise<{ resumed: string[]; results: DrainResult[] }> {
    const pending = this.deps.journal.pending();
    const sessionIDs = [...new Set(pending.map((item) => item.sessionID))];
    const results: DrainResult[] = [];
    for (const sessionID of sessionIDs) {
      const first = pending.find((entry) => entry.sessionID === sessionID)!;
      const restored = !this.deps.store.sessions.has(sessionID);
      if (restored) {
        this.deps.store.restore({ id: sessionID, agent: first.agent, model: first.model });
      }
      for (const item of pending.filter((entry) => entry.sessionID === sessionID)) {
        // 新进程里会话是空壳：delivered 项的用户消息也要按日志补回来；admitted 项补消息并推进状态。
        if (item.state === 'admitted' || restored) {
          if (!this.deps.store.get(sessionID).messages.some((message) => message.meta?.inboxID === item.id)) {
            this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: restored ? 'recovered' : 'recovered-input' });
          }
          this.deps.journal.mark(item.id, 'delivered');
          this.deps.emit('session.recovered', { itemID: item.id, text: item.text }, sessionID);
        }
      }
      results.push(await this.drain(sessionID, { force: true }));
    }
    return { resumed: sessionIDs, results };
  }
}

export class InputJournal {
  items: JournalItem[] = [];
  file?: string;

  constructor(file?: string) {
    this.file = file;
    if (file && existsSync(file)) {
      const raw = readFileSync(file, 'utf8').trim();
      if (raw) this.items = JSON.parse(raw);
    }
  }

  private persist(): void {
    if (this.file) writeFileSync(this.file, JSON.stringify(this.items, null, 2), 'utf8');
  }

  admit(item: { id: string; sessionID: string; text: string; agent?: string; model?: string }): JournalItem {
    const record: JournalItem = { ...item, state: 'admitted' };
    this.items.push(record);
    this.persist();
    return record;
  }

  mark(id: string, state: JournalItem['state']): void {
    const item = this.items.find((entry) => entry.id === id);
    if (item && item.state !== state) {
      item.state = state;
      this.persist();
    }
  }

  completeDelivered(sessionID: string): void {
    for (const item of this.items) {
      if (item.sessionID === sessionID && item.state === 'delivered') item.state = 'completed';
    }
    this.persist();
  }

  pending(sessionID?: string): JournalItem[] {
    return this.items.filter((item) => item.state !== 'completed' && (!sessionID || item.sessionID === sessionID));
  }
}
```

demo_08 三段：正常 2 个 step 结束；maxSteps=2 的循环被截断；journalFile 下崩溃后用新 runtime recover，输出 recovered and finished。

注意崩溃时 crashing.crashAt=[0] 让 provider 抛错，journal 状态停在 delivered，重启后从这条输入继续。

journal 缺失与损坏是两条容易漏掉的失败路径：file 不存在时 InputJournal 的 items 保持空数组、不报错，等价于全新空会话，recover() 遍历不到任何项；文件存在但 JSON 损坏时，构造期的 JSON.parse(raw) 直接抛错，会把会话服务启动打断。

生产加固（教学内核未实现）：读取时用 try/catch 包住解析，捕获后把损坏日志改名备份（如 journal.corrupt-<时间戳>.json），以空日志启动并广播告警；不要把单条坏日志拖成整个会话服务不可用。

配套案例源码：demos/demo_08_loop_drain_step.mjs

```
// 第 8 章：drain / step 循环、step limit，以及 admitted ≠ completed 的崩溃恢复。
import { rmSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '08_loop_drain_step';

export async function run() {
  resetIdCounter();
  const here = dirname(fileURLToPath(import.meta.url));

  // (a) 正常两个 step：工具调用 → 工具结果 → 最终回答
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] },
      { text: 'normal finish' },
    ],
  }));
  const normal = rt.store.create({ model: 'scripted/x' });
  const normalResult = await rt.runner.send(normal.id, 'read a.txt');

  // (b) step limit：模型每轮都调工具，最多 2 个 step 后强制停止
  const rt2 = await createMiniOpenCode({ maxSteps: 2 });
  rt2.registerProvider(new ScriptedProvider({
    id: 'loop',
    models: ['scripted/loop'],
    script: [
      { toolCalls: [{ name: 'shell', input: { command: 'echo 1' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'echo 2' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'echo 3' } }] },
    ],
  }));
  const looping = rt2.store.create({ model: 'scripted/loop' });
  const limitResult = await rt2.runner.send(looping.id, 'loop forever');
  const stepLimitEvents = rt2.hub.log.filter((event) => event.type === 'session.step_limit').length;

  // (c) 崩溃恢复：第一次进程在 provider 处抛错，admitted 输入停在 delivered；新进程从日志续跑
  const journalFile = join(here, '..', 'outputs', 'journal_demo08.json');
  if (existsSync(journalFile)) rmSync(journalFile);

  const rt3 = await createMiniOpenCode({ journalFile, model: 'scripted/x' });
  const crashing = new ScriptedProvider({ id: 'crash', models: ['scripted/x'], script: [{ text: 'never' }] });
  crashing.crashAt = [0];
  rt3.registerProvider(crashing);
  const crashSession = rt3.store.create({ model: 'scripted/x' });
  let crashError = '';
  try {
    await rt3.runner.send(crashSession.id, 'finish this after restart');
  } catch (error) {
    crashError = error.message;
  }
  const journalAfterCrash = rt3.journal.pending().map((item) => ({ state: item.state, text: item.text }));

  const rt4 = await createMiniOpenCode({ journalFile, model: 'scripted/x' });
  rt4.registerProvider(new ScriptedProvider({ id: 'recovered', models: ['scripted/x'], script: [{ text: 'recovered and finished' }] }));
  const recovered = await rt4.runner.recover();
  const recoveredSession = [...rt4.store.sessions.values()].find((session) => session.parentID === undefined);
  const recoveredRoles = recoveredSession.messages.map((message) => message.role);
  const recoveredText = recoveredSession.messages.filter((message) => message.role === 'assistant').flatMap((message) => message.parts).filter((part) => part.type === 'text').map((part) => part.text).join('');
  const journalAfterRecover = rt4.journal.pending();
  if (existsSync(journalFile)) rmSync(journalFile);

  return {
    normal: { finish: normalResult.finish, steps: normalResult.steps, toolCalls: normalResult.toolCalls },
    stepLimit: {
      finish: limitResult.finish,
      steps: limitResult.steps,
      stepLimitEvents,
    },
    crash: {
      error: crashError,
      journalAfterCrash,
      recoveredSessions: recovered.resumed,
      recoveredRoles,
      recoveredText,
      pendingAfterRecover: journalAfterRecover.length,
    },
    lesson: 'admission 先把输入落盘并唤醒执行；进程挂了，新进程能从 journal 里的 delivered/admitted 记录继续，而不是从头再来',
  };
}
```

案例输出快照：outputs/expected/08_loop_drain_step.json

```
{
  "normal": {
    "finish": "stop",
    "steps": 2,
    "toolCalls": 1
  },
  "stepLimit": {
    "finish": "step_limit",
    "steps": 2,
    "stepLimitEvents": 1
  },
  "crash": {
    "error": "simulated process crash",
    "journalAfterCrash": [
      {
        "state": "delivered",
        "text": "finish this after restart"
      }
    ],
    "recoveredSessions": [
      "ses_0017"
    ],
    "recoveredRoles": [
      "user",
      "assistant"
    ],
    "recoveredText": "recovered and finished",
    "pendingAfterRecover": 0
  },
  "lesson": "admission 先把输入落盘并唤醒执行；进程挂了，新进程能从 journal 里的 delivered/admitted 记录继续，而不是从头再来"
}
```

### 四、动手验证

运行 demo_08，观察 journalAfterCrash 的状态与 recover 后的消息角色。

### 五、自测题与答案

**问题 1：为什么 maxSteps 是必须的？**

参考答案：模型可能反复调用失败工具或陷入循环；step 上限是最后一道成本与可用性保险。

**问题 2：drain 与 step 的边界在哪里？**

参考答案：drain 管生命周期（busy/idle、交付、goal 判决、异常清理），step 只管一轮请求与工具；分开才能正确恢复和断点。

## 9 系统上下文：AGENTS.md 指令源与 per-model 提示词

### 一、本章目标与前置

- 系统上下文由若干具名源组成：内置 base 提示词、AGENTS.md、date、MCP instructions 等，拼成带 <source> 标签的 baseline。

- per-model 插件：gpt-5-codex 把主提示词换成“优先用 patch 工具”，claude 追加“编辑前先说明意图”，gpt-4.1 不动。

- 上下文变化按哈希增量检测：首次请求不发更新消息；之后 AGENTS.md 变化时在 step 边界追加一条 role=system 的 [context update] 消息。

- 技能目录不放在静态 context 源里，而是每次请求按 policy 动态生成——所以策略禁用技能能立刻反映到下一次请求。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| instruction source | 一条具名的系统指令片段，带哈希用于变更检测。 |
| reconcile | 比对当前哈希与会话记录的哈希，返回 changed 列表。 |
| 系统消息更新 | 不改写历史，而是在末尾追加新的系统消息告知变化。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库里这段逻辑是 plugin/optimize 与 system-context 服务：按模型族选模板，文件变化时注入更新而非重写历史。

教学内核源码：mini_opencode/context.ts（符号：ContextService, registerPerModelPromptPlugin, GPT_PROMPT）

```
export class ContextService {
  sources = new Map<string, SourceValue>();

  set(name: string, value: string): boolean {
    const hash = sha(value);
    const previous = this.sources.get(name);
    this.sources.set(name, { name, value, hash });
    return !previous || previous.hash !== hash;
  }

  remove(name: string): void {
    this.sources.delete(name);
  }

  list(): SourceValue[] {
    return [...this.sources.values()];
  }

  // 从当前目录一路向上收集 AGENTS.md，越靠近项目的越排在后面（后写覆盖感更强）。
  collectAgentsMd(files: Map<string, string>, directory: string): void {
    const segments = directory.split('/').filter(Boolean);
    for (let i = 0; i <= segments.length; i += 1) {
      const dir = `/${segments.slice(0, i).join('/')}`.replace(/\/$/, '') || '/';
      const path = dir === '/' ? '/AGENTS.md' : `${dir}/AGENTS.md`;
      const content = files.get(path);
      if (content !== undefined) this.set(`AGENTS.md:${path}`, content.trim());
    }
  }

  renderBaseline(): string {
    return this.list()
      .map((source) => `<source name="${source.name}">\n${source.value}\n</source>`)
      .join('\n');
  }

  // 对照真实实现：每个指令源按哈希存值，变了才在下一次请求里补一条系统消息。
  reconcile(sessionMeta: Record<string, any>): { changed: string[]; baseline: string } {
    const previous: Record<string, string> = sessionMeta.instructionHashes ?? {};
    const changed: string[] = [];
    const current: Record<string, string> = {};
    for (const source of this.list()) {
      current[source.name] = source.hash;
      if (previous[source.name] !== source.hash) changed.push(source.name);
    }
    sessionMeta.instructionHashes = current;
    return { changed, baseline: this.renderBaseline() };
  }
}

// 真实仓库里这段逻辑是一个插件（plugin/optimize.ts），通过 session.context hook 改 system parts。

export function registerPerModelPromptPlugin(hooks: HookBus): void {
  hooks.on('session', 'context', 'builtin:optimize', (payload: any) => {
    if (payload.agent?.system) return;
    const model = String(payload.model ?? '').toLowerCase();
    if (model.includes('gpt') && !model.includes('oss') && !model.includes('gpt-4')) {
      payload.systemParts[0].text = GPT_PROMPT;
    } else if (model.includes('claude')) {
      payload.systemParts.push({ kind: 'model-extra', text: ANTHROPIC_EXTRA });
    }
  });
}

export const GPT_PROMPT = 'You are OpenCode driving a GPT model. Prefer the patch tool for file changes and keep tool calls minimal.';
```

demo_09 先在不存在的 AGENTS.md 下请求一次，再创建文件并继续对话，检查第二次请求的 system 文本与插入的 [context update] 消息。

读 registerPerModelPromptPlugin 时注意它通过 session.context hook 修改 payload.systemParts，而不是硬编码在 loop 里。

配套案例源码：demos/demo_09_instruction_sources.mjs

```
// 第 9 章：指令源按哈希增量更新；per-model 提示词由 session.context hook 替换/追加。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '09_instruction_sources';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/AGENTS.md': 'Global rule: be careful with user data.',
      '/project/AGENTS.md': 'Project rule: run tests after every edit.',
      '/project/skills/release/SKILL.md': '---\nname: release\ndescription: Cut a release safely\n---\nStep 1: run tests.\nStep 2: bump version.',
    },
  });

  const provider = new ScriptedProvider({
    id: 'main',
    models: ['openai/gpt-5-codex', 'anthropic/claude-sonnet-5-5', 'scripted/x'],
    script: [
      { text: 'first turn' },
      { text: 'second turn after AGENTS.md changed' },
      { text: 'gpt answer' },
      { text: 'claude answer' },
    ],
  });
  rt.registerProvider(provider);

  const session = rt.store.create({ title: 'ctx', model: 'scripted/x' });
  await rt.runner.send(session.id, 'start');
  const firstRequest = provider.requests[0];

  // 只改项目级 AGENTS.md：哈希变化，下一次请求应出现且只出现一条 context update 系统消息
  rt.context.set('AGENTS.md:/project/AGENTS.md', 'Project rule: run tests AND lint after every edit.');
  await rt.runner.send(session.id, 'continue');
  const secondRequest = provider.requests[1];

  // per-model 提示词：换成 GPT / Claude，看 system 的差异
  const gpt = rt.store.create({ title: 'gpt', model: 'openai/gpt-5-codex' });
  await rt.runner.send(gpt.id, 'hi');
  const gptRequest = provider.requests[2];
  const claude = rt.store.create({ title: 'claude', model: 'anthropic/claude-sonnet-5-5' });
  await rt.runner.send(claude.id, 'hi');
  const claudeRequest = provider.requests[3];

  return {
    firstRequestHasBothAgents: firstRequest.system.includes('Global rule') && firstRequest.system.includes('Project rule'),
    firstRequestHasSkillsBlock: firstRequest.system.includes('<available_skills>') && firstRequest.system.includes('- release: Cut a release safely'),
    firstRequestBodyNotLoaded: !firstRequest.system.includes('Step 1: run tests'),
    secondRequestSystemUpdates: secondRequest.messages.filter((message) => message.role === 'system').map((message) => message.text.split('\n')[0]),
    gptBasePrompt: gptRequest.system.split('\n')[0],
    claudeHasAnthropicExtra: claudeRequest.system.includes('explain the intent before the tool call'),
    claudeBasePromptUnchanged: claudeRequest.system.startsWith('You are OpenCode, a coding agent running in a terminal'),
    lesson: '指令源按哈希存储，变了才补一条会话中期系统消息；per-model 提示词是 hook，不是 if/else',
  };
}
```

案例输出快照：outputs/expected/09_instruction_sources.json

```
{
  "firstRequestHasBothAgents": true,
  "firstRequestHasSkillsBlock": true,
  "firstRequestBodyNotLoaded": true,
  "secondRequestSystemUpdates": [
    "[context update] AGENTS.md:/project/AGENTS.md changed."
  ],
  "gptBasePrompt": "You are OpenCode driving a GPT model. Prefer the patch tool for file changes and keep tool calls minimal.",
  "claudeHasAnthropicExtra": true,
  "claudeBasePromptUnchanged": true,
  "lesson": "指令源按哈希存储，变了才补一条会话中期系统消息；per-model 提示词是 hook，不是 if/else"
}
```

### 四、动手验证

运行 demo_09，观察首次请求无 context update、文件出现后出现一条 system 消息。

### 五、自测题与答案

**问题 1：为什么不在文件变化时重写第一段系统提示？**

参考答案：重写历史会破坏前缀缓存，也会让审计对不上当时模型看到的文本；追加更新消息更诚实。

**问题 2：为什么用哈希而不是比较字符串全文？**

参考答案：哈希比较便宜且足以判断等价；指令源多起来时性能差异明显。

## 10 上下文压缩与工具输出落盘

### 一、本章目标与前置

- 压缩阈值 = 窗口 - buffer；buffer 默认取窗口 15% 与 16000 的较大者，可用 settings 覆盖。

- 压缩保留尾部 keepTokens 以内、且以 user 消息开头的 exchange；前部替换成七字段摘要：Objective/Requirements/Decisions/Work State/Next Move/Relevant Files/Important Context。

- 二次压缩会合并旧 checkpoint，首行标注 [merged checkpoint: newer history wins]。

- 工具输出超过 2000 行或 50KB 时头尾各留 1000 行，中间落盘到 outputs/spill 并把路径给模型，原日志保留 7 天。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| checkpoint 摘要 | 压缩后替代旧历史的七字段结构化摘要。 |
| keepTokens | 压缩时至少保留的尾部 token 预算。 |
| spill | 把超大工具输出移出上下文、只留句柄与头尾。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库 session/compaction.ts 做同样的事，支持后台预压缩；tool-output-store 用 MAX_LINES=2000、MAX_BYTES=50KB、保留 7 天。

教学内核源码：mini_opencode/compaction.ts（符号：compactionCeiling, compactSession, summarize, ToolOutputStore）

```
export function compactionCeiling(window: number, settings: CompactionSettings): number {
  const buffer = settings.buffer ?? Math.max(Math.floor(window * 0.15), window >= 32000 ? 16000 : 0);
  return window - buffer;
}

export function compactSession(session: SessionRecord, options: { window: number; settings: CompactionSettings }): CompactionResult {
  const settings = options.settings;
  if (!shouldCompact(sessionTokens(session.messages), options.window, settings)) {
    return { compacted: false, rounds: session.compaction?.rounds ?? 0, droppedMessages: 0, keptMessages: session.messages.length, summary: session.compaction?.summary ?? '' };
  }
  const messages = session.messages;
  // 从最新的 exchange 往前累加，直到超过 keepTokens；保留段必须从一条 user 消息开始。
  let keptTokens = 0;
  let cutIndex = messages.length;
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const tokens = messageTokens(messages[i]);
    if (keptTokens + tokens > settings.keepTokens && cutIndex < messages.length) break;
    keptTokens += tokens;
    cutIndex = i;
  }
  while (cutIndex > 0 && messages[cutIndex]?.role !== 'user') cutIndex -= 1;

  const older = messages.slice(0, cutIndex);
  const previous = session.compaction;
  const rounds = (previous?.rounds ?? 0) + 1;
  const summary = summarize(previous ? [...messages.slice(0, cutIndex)] : older, previous?.summary);
  const upTo = older.length ? older[older.length - 1].id : messages[0].id;
  session.compaction = { summary, upTo, rounds };
  return {
    compacted: true,
    rounds,
    droppedMessages: older.length,
    keptMessages: messages.length - older.length,
    summary,
  };
}

export function summarize(messages: Message[], previous?: string): string {
  const users = messages.filter((message) => message.role === 'user').map(textOf).filter(Boolean);
  const assistants = messages.filter((message) => message.role === 'assistant').map(textOf).filter(Boolean);
  const toolCalls = messages.flatMap((message) => message.parts.filter((part) => part.type === 'tool_call')) as any[];
  const toolResults = messages.flatMap((message) => message.parts.filter((part) => part.type === 'tool_result')) as any[];
  const errors = toolResults.filter((part) => part.isError);
  const active = toolCalls.length ? `${toolCalls[toolCalls.length - 1].name}(${truncate(JSON.stringify(toolCalls[toolCalls.length - 1].input), 60)})` : 'none';
  const lines = [
    previous ? '[merged checkpoint: newer history wins]' : '[checkpoint]',
    `Objective: ${truncate(users[0] ?? 'unspecified', 120)}`,
    `Requirements: ${users.slice(1).map((text) => truncate(text, 80)).join(' | ') || 'none beyond objective'}`,
    `Decisions: ${assistants.map((text) => truncate(text, 80)).join(' | ') || 'none recorded'}`,
    'Work State:',
    `  Completed: ${toolCalls.length} tool call(s), ${toolResults.length} tool result(s)`,
    `  Active: ${active}`,
    `  Blocked: ${errors.length ? errors.map((part) => `${part.name}: ${truncate(part.output, 60)}`).join(' | ') : 'none'}`,
    `Next Move: ${truncate(assistants[assistants.length - 1] ?? 'continue the objective', 100)}`,
    `Relevant Files: ${filesOf(messages).join(', ') || 'none'}`,
    `Important Context: ${previous ? 'merged with previous checkpoint; kept only last 15 files' : 'AGENTS.md and environment details are re-sent separately, not summarized'}`,
  ];
  return lines.join('\n');
}

export class ToolOutputStore {
  dir: string;
  displayPrefix: string;
  records: { id: string; displayPath: string; bytes: number; lines: number }[] = [];

  constructor(options: { dir: string; displayPrefix?: string }) {
    this.dir = options.dir;
    this.displayPrefix = options.displayPrefix ?? options.dir;
  }

  process(text: string, limits: { maxLines?: number; maxBytes?: number } = {}): SpillResult {
    const maxLines = limits.maxLines ?? 2000;
    const maxBytes = limits.maxBytes ?? 50 * 1024;
    const lines = text.split('\n');
    const bytes = Buffer.byteLength(text, 'utf8');
    if (lines.length <= maxLines && bytes <= maxBytes) {
      return { truncated: false, content: text, originalLines: lines.length, originalBytes: bytes };
    }
    const id = nextId('toolout');
    const file = join(this.dir, `${id}.log`);
    mkdirSync(this.dir, { recursive: true });
    writeFileSync(file, text, 'utf8');
    const displayPath = `${this.displayPrefix.replace(/\\/g, '/')}/${id}.log`;
    this.records.push({ id, displayPath, bytes, lines: lines.length });
    const half = Math.floor(maxLines / 2);
    const head = lines.slice(0, half).join('\n');
    const tail = lines.slice(-half).join('\n');
    const omitted = lines.length - half * 2;
    const content = `${head}\n... [${omitted} lines omitted; full output spilled to ${displayPath}] ...\n${tail}`;
    return { truncated: true, content, spilledPath: displayPath, originalLines: lines.length, originalBytes: bytes };
  }
}
```

demo_10 手工构造 4 条长消息触发压缩，打印丢弃与保留条数、摘要字段、二次压缩合并头，再演示 2500 行输出的截断与落盘。

注意 ToolOutputStore 用独立计数器生成 toolout_XXXX.log，路径前缀可配置，方便测试与真实目录隔离。

7 天保留只是策略声明，不是清理机制：教学版没有定时清理，真实系统需要在启动或定时任务里扫 spill 目录、按 mtime 删除过期文件，并设磁盘配额与审计日志。失败模式是模型不主动 read/grep 被省略的中间段，导致只看到头尾却以为掌握了全文；缓解办法是在 stub 里写明省略行数与关键提示（如“含 3 处 ERROR”），并在提示词里要求修改前回读原文。

配套案例源码：demos/demo_10_compaction_spill.mjs

```
// 第 10 章：结构化压缩（保留尾部 keep tokens + 摘要七字段 + 二次合并）与工具输出截断落盘。
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMiniOpenCode, compactSession, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '10_compaction_spill';

export async function run() {
  resetIdCounter();
  const here = dirname(fileURLToPath(import.meta.url));
  const rt = await createMiniOpenCode({
    compaction: { window: 300, settings: { auto: true, buffer: 120, keepTokens: 80 } },
  });
  const settings = rt.runner.deps.compaction.settings;

  // 手工构造会话消息：每 4 个字符约等于 1 token
  const session = rt.store.create({ title: 'compaction', model: 'scripted/x' });
  rt.store.addMessage(session.id, 'user', [{ type: 'text', text: 'Build a CLI that greets the user. ' + 'x'.repeat(360) }]);
  rt.store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'Plan: create cli.js and test it. ' + 'y'.repeat(360) }]);
  rt.store.addMessage(session.id, 'user', [{ type: 'text', text: 'Add a --loud flag. ' + 'z'.repeat(180) }]);
  rt.store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'Added --loud in cli.js. ' + 'w'.repeat(180) }]);

  const first = compactSession(session, { window: 300, settings });
  const projectedAfterFirst = rt.store.project(session.id).map((message) => message.role);

  // 继续对话，触发第二次压缩：旧摘要被合并成一份新 checkpoint
  rt.store.addMessage(session.id, 'user', [{ type: 'text', text: 'Now add tests. ' + 'a'.repeat(380) }]);
  rt.store.addMessage(session.id, 'assistant', [{ type: 'text', text: 'Tests added. ' + 'b'.repeat(380) }]);
  const second = compactSession(session, { window: 300, settings });
  const projectedAfterSecond = rt.store.project(session.id).map((message) => message.role);

  // 工具输出：2500 行 / 超 50KB → 头尾各留 1000 行，其余落盘，只把路径给模型
  const spillDir = join(here, '..', 'outputs', 'spill');
  rt.outputStore.dir = spillDir;
  rt.outputStore.displayPrefix = 'outputs/spill';
  const big = Array.from({ length: 2500 }, (_, i) => `line ${String(i + 1).padStart(4, '0')}: ${'payload '.repeat(6)}`).join('\n');
  const spilled = rt.outputStore.process(big);
  const small = rt.outputStore.process('two lines\nonly');

  return {
    ceiling: { window: 300, buffer: 120, effectiveCeiling: 180 },
    firstCompaction: { compacted: first.compacted, rounds: first.rounds, droppedMessages: first.droppedMessages, keptMessages: first.keptMessages },
    summaryFields: first.summary.split('\n').filter((line) => /^(Objective|Requirements|Decisions|Work State|Next Move|Relevant Files|Important Context):/.test(line.trim())).map((line) => line.split(':')[0].trim()),
    projectedAfterFirst,
    secondCompaction: { rounds: second.rounds, runsInOneCall: second.compacted, mergedHeader: second.summary.split('\n')[0] },
    projectedAfterSecond,
    spill: {
      truncated: spilled.truncated,
      originalLines: spilled.originalLines,
      spilledPath: spilled.spilledPath,
      contentHasHead: spilled.content.startsWith('line 0001'),
      contentHasTail: spilled.content.includes('line 2500'),
      omittedMarker: spilled.content.split('\n').find((line) => line.includes('lines omitted')),
      smallUntouched: small.truncated === false && small.content === 'two lines\nonly',
    },
    lesson: '压缩不删历史事件：原始消息仍在 session 里，只是投影时换成“一条摘要 + 尾部 exchange”；工具输出超限则头尾截断并落盘',
  };
}
```

案例输出快照：outputs/expected/10_compaction_spill.json

```
{
  "ceiling": {
    "window": 300,
    "buffer": 120,
    "effectiveCeiling": 180
  },
  "firstCompaction": {
    "compacted": true,
    "rounds": 1,
    "droppedMessages": 2,
    "keptMessages": 2
  },
  "summaryFields": [
    "Objective",
    "Requirements",
    "Decisions",
    "Work State",
    "Next Move",
    "Relevant Files",
    "Important Context"
  ],
  "projectedAfterFirst": [
    "system",
    "user",
    "assistant"
  ],
  "secondCompaction": {
    "rounds": 2,
    "runsInOneCall": true,
    "mergedHeader": "[merged checkpoint: newer history wins]"
  },
  "projectedAfterSecond": [
    "system",
    "user",
    "assistant"
  ],
  "spill": {
    "truncated": true,
    "originalLines": 2500,
    "spilledPath": "outputs/spill/toolout_0008.log",
    "contentHasHead": true,
    "contentHasTail": true,
    "omittedMarker": "... [500 lines omitted; full output spilled to outputs/spill/toolout_0008.log] ...",
    "smallUntouched": true
  },
  "lesson": "压缩不删历史事件：原始消息仍在 session 里，只是投影时换成“一条摘要 + 尾部 exchange”；工具输出超限则头尾截断并落盘"
}
```

### 四、动手验证

运行 demo_10，检查 outputs/spill 下新生成的文件与 omitted 标记行。

### 五、自测题与答案

**问题 1：压缩是删除历史吗？**

参考答案：不是：原始消息仍在 session.messages 里，只改 project 给模型的投影；fork 与审计不受影响。

**问题 2：为什么工具输出要落盘而不是直接截断丢弃？**

参考答案：模型之后可能需要中间内容；保留路径让它可按需 grep/read，既省上下文又不丢数据。

# 第二篇 工具系统与模型适配

## 11 工具注册表、每步快照与 per-model 过滤

### 一、本章目标与前置

- 内置 14 个原生工具：read/write/edit/patch/glob/grep/shell/webfetch/websearch/question/skill/todo/subagent/execute；外加 4 个 Code Mode 插件工具。

- 每次请求重新生成工具快照：先按权限规则与 managed policy 过滤，再按模型族过滤——GPT-5 系列去掉 edit/write 保留 patch，其他模型反向。

- 注册表是 Map：同名后注册者胜出，因此插件可以覆盖内置工具；unregister 可移除。

- 快照是“这一步模型能看见且能调用的工具集合”，工具增删不需要重启进程。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| ToolDef | 名称、描述、input schema、namespace、codemode、execute 六字段。 |
| 快照 | registry.snapshot({rules, model, policy}) 的输出，既是请求里的工具列表也是执行时可调用集合。 |
| per-model 过滤 | 按模型 ID 去掉不适合的工具形态。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库 V2 的 Tools.Service 支持工具自注册，同名覆盖是插件替换内置实现的机制；候选过滤在每次 LLM 请求前执行。

教学内核源码：mini_opencode/tools.ts（符号：Tool, ToolRegistry, perModelFilter）

```
export const Tool = {
  make(def: ToolDef): ToolDef {
    return def;
  },
};

// V2 的工具自注册：register 即“挂进 Tools.Service”。同名后注册者胜出，因此插件可以替换内置工具。

export class ToolRegistry {
  tools = new Map<string, ToolDef>();

  register(tool: ToolDef): void {
    this.tools.set(tool.name, tool);
  }

  unregister(name: string): void {
    this.tools.delete(name);
  }

  all(): ToolDef[] {
    return [...this.tools.values()];
  }

  // 工具快照：被权限规则以资源 '*' 明确 deny 的工具、被 managed policy 禁用的工具都不进快照。
  snapshot(input: { rules: PermissionRule[]; model: string; policy?: PolicyService; websearch?: boolean }): ToolDef[] {
    const visible = this.all().filter((tool) => {
      if (evaluate(input.rules, tool.name, '*') === 'deny') return false;
      if (input.policy && !input.policy.toolAllowed(tool.name)) return false;
      if (tool.name === 'websearch' && input.websearch === false) return false;
      return true;
    });
    return perModelFilter(visible, input.model);
  }
}

// GPT 系列用 patch 替代 edit/write；websearch 由“是否配置了搜索 provider”决定，这里用独立开关表达。

export function perModelFilter(tools: ToolDef[], modelID: string): ToolDef[] {
  const model = modelID.toLowerCase();
  const isGptPatchModel = model.includes('gpt') && !model.includes('oss') && !model.includes('gpt-4');
  return tools.filter((tool) => {
    if (isGptPatchModel) return tool.name !== 'edit' && tool.name !== 'write';
    return tool.name !== 'patch';
  });
}
```

demo_11 打印注册表 18 个工具；对比 gpt-5-codex 与 claude 两个模型的快照差异；演示同名覆盖与 denied shell 不进快照。

读 perModelFilter：模型字符串含 gpt 且不含 oss/gpt-4 时视为 patch 模型，这是真实仓库里“GPT 用 patch”规则的简化。

per-model 过滤是能力适配而不是安全策略：GPT-5 codex 一类模型按 patch 格式训练，给它 edit/write 反而容易乱改；其他模型习惯 edit/write，给它 patch 会提高格式错误率。去掉不合适的工具能减少选择噪声和 schema token，代价是被隐藏的能力模型完全不可见（例如该模型不能直接 write，只能 patch 或 shell）。它是每步按当前请求模型重算的，因为会话中途可能切换 agent 或模型。

配套案例源码：demos/demo_11_tool_registry.mjs

```
// 第 11 章：工具注册表、每步快照、per-model 过滤（GPT 用 patch 替换 edit/write）。
import { createMiniOpenCode, Tool, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '11_tool_registry';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ model: 'openai/gpt-5-codex' });

  const allNames = rt.registry.all().map((tool) => tool.name).sort();
  const gptSnapshot = rt.registry.snapshot({ rules: [], model: 'openai/gpt-5-codex' }).map((tool) => tool.name).sort();
  const claudeSnapshot = rt.registry.snapshot({ rules: [], model: 'anthropic/claude-sonnet-5-5' }).map((tool) => tool.name).sort();

  // V2 风格：Tool.make 返回定义，register 即挂进服务；同名后者胜出
  rt.registry.register(Tool.make({ name: 'read', description: 'OVERRIDDEN read tool', input: { type: 'object' }, execute: () => 'override' }));
  const overridden = rt.registry.all().find((tool) => tool.name === 'read').description;

  // 快照过滤：权限把 shell 以资源 '*' deny 掉后，它连快照都进不去
  const deniedShell = rt.registry.snapshot({
    rules: [{ action: 'shell', resource: '*', effect: 'deny' }],
    model: 'openai/gpt-5-codex',
  }).some((tool) => tool.name === 'shell');

  // 同名覆盖后恢复：重新注册一个正常版 read
  rt.registry.register(Tool.make({ name: 'read', description: 'Read a file.', input: { type: 'object' }, execute: () => 'read' }));

  return {
    registrySize: allNames.length,
    registryNames: allNames,
    gptSnapshot: { count: gptSnapshot.length, hasPatch: gptSnapshot.includes('patch'), hasEdit: gptSnapshot.includes('edit'), hasWrite: gptSnapshot.includes('write') },
    claudeSnapshot: { count: claudeSnapshot.length, hasPatch: claudeSnapshot.includes('patch'), hasEdit: claudeSnapshot.includes('edit'), hasWrite: claudeSnapshot.includes('write') },
    overriddenDescription: overridden,
    deniedShellVisibleInSnapshot: deniedShell,
    lesson: '内置清单 bash/read/write/edit/glob/grep/webfetch/websearch/question/skill/subagent/todo；快照 = 权限过滤 + managed policy + per-model 过滤',
  };
}
```

案例输出快照：outputs/expected/11_tool_registry.json

```
{
  "registrySize": 18,
  "registryNames": [
    "edit",
    "execute",
    "glob",
    "grep",
    "patch",
    "question",
    "read",
    "session_rename",
    "shell",
    "skill",
    "subagent",
    "todo",
    "webfetch",
    "websearch",
    "worktree_create",
    "worktree_list",
    "worktree_remove",
    "write"
  ],
  "gptSnapshot": {
    "count": 16,
    "hasPatch": true,
    "hasEdit": false,
    "hasWrite": false
  },
  "claudeSnapshot": {
    "count": 17,
    "hasPatch": false,
    "hasEdit": true,
    "hasWrite": true
  },
  "overriddenDescription": "OVERRIDDEN read tool",
  "deniedShellVisibleInSnapshot": false,
  "lesson": "内置清单 bash/read/write/edit/glob/grep/webfetch/websearch/question/skill/subagent/todo；快照 = 权限过滤 + managed policy + per-model 过滤"
}
```

### 四、动手验证

运行 demo_11，核对 gptSnapshot 与 claudeSnapshot 的 hasPatch/hasEdit/hasWrite。

### 五、自测题与答案

**问题 1：为什么快照要每步重算而不是启动时算一次？**

参考答案：权限规则、managed policy、MCP 重连、插件都能在运行中变化；每步重算保证模型看到的永远等于当前允许的。

**问题 2：同名覆盖会不会太危险？**

参考答案：它是扩展能力也是风险：插件能悄悄替换 read 的实现；需要审计和策略控制，demo_25 会展开。

## 12 工具执行管线：快照、权限、Hook 与结果

### 一、本章目标与前置

- 管线顺序固定：快照查找 → 权限评估 → before hook → 执行 → after hook → 写 tool_result。

- 不在快照里的调用失败在 stage=snapshot；权限 deny 失败在 stage=permission；before hook 可通过 payload.reject 拦截，stage=before_hook。

- 同一轮多个工具调用并发执行，但结果按调用顺序写回；一个调用被 hook 删除只让那一个失败，其他照常成功。

- 工具返回 {__error} 或抛异常都会变成 isError 结果，作为下一轮模型的上下文而不是让循环崩溃。

- before hook 改了 input 会按新资源复评权限，堵住“安全路径过审、改参执行”的 TOCTOU。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| stage | 失败阶段标记：snapshot/permission/before_hook/execute/after_hook/ok。 |
| resourceFor | 把工具参数映射成权限资源：shell→命令、read/edit→路径、skill→技能名、subagent→agent 名。 |
| tool_result part | 写回会话的工具结果块，带 output、isError、metadata。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库的 tool execute 前后各有一次 hook 机会，权限在 before 之前按资源粒度评估；tool call 并发、结果有序被测试保证。

教学内核源码：mini_opencode/tools.ts（符号：executeTool, resourceFor）

```
export async function executeTool(options: {
  registry: ToolRegistry;
  name: string;
  input: any;
  ctx: ToolContext;
  rules: PermissionRule[];
  hooks: HookBus;
  approval: ApprovalService;
  policy?: PolicyService;
  websearch?: boolean;
  model?: string;
  snapshot?: ToolDef[];
}): Promise<ToolExecutionResult> {
  const { registry, name, hooks, approval, ctx } = options;
  const snapshot = options.snapshot ?? registry.snapshot({ rules: options.rules, model: options.model ?? ctx.model, policy: options.policy, websearch: options.websearch });
  const tool = snapshot.find((item) => item.name === name);
  if (!tool) {
    return { ok: false, output: `工具不在本次快照中：${name}`, isError: true, stage: 'snapshot' };
  }

  // 权限：agent 规则 + session 规则 + 之前 always 保存下来的规则，最后一条匹配生效。
  const rules = mergeRules(options.rules, approval.savedRules());
  const resource = resourceFor(name, options.input);
  const effect = evaluate(rules, name, resource);
  if (effect === 'deny') {
    return { ok: false, output: `权限拒绝：${name} ${resource}`, isError: true, stage: 'permission' };
  }
  if (effect === 'ask') {
    const decision = await ctx.ask(name, resource, options.input);
    if (!decision.allowed) {
      return { ok: false, output: decision.reason ?? '用户拒绝', isError: true, stage: 'permission' };
    }
  }

  // before hook：可以改输入，也可以直接拒绝（payload.reject）。
  const permissionInputBeforeHook = JSON.stringify(options.input);
  const beforePayload: any = { name, input: options.input, sessionID: ctx.sessionID, reject: null };
  await hooks.run('tool', 'execute.before', beforePayload);
  if (beforePayload.reject) {
    return { ok: false, output: String(beforePayload.reject), isError: true, stage: 'before_hook' };
  }

  // before hook 改了 input（含原地改字段）时必须按新资源复评权限，避免“先以安全路径过审、再改参执行”的 TOCTOU。
  if (JSON.stringify(beforePayload.input) !== permissionInputBeforeHook) {
    const nextResource = resourceFor(name, beforePayload.input);
    const nextEffect = evaluate(rules, name, nextResource);
    if (nextEffect === 'deny') {
      return { ok: false, output: `权限拒绝：${name} ${nextResource}`, isError: true, stage: 'permission' };
    }
    if (nextEffect === 'ask') {
      const decision = await ctx.ask(name, nextResource, beforePayload.input);
      if (!decision.allowed) {
        return { ok: false, output: decision.reason ?? '用户拒绝', isError: true, stage: 'permission' };
      }
    }
  }

  let output: any;
  let isError = false;
  try {
    output = await tool.execute(beforePayload.input, ctx);
    if (output && typeof output === 'object' && output.__error) {
      isError = true;
      output = output.__error;
    }
  } catch (error: any) {
    isError = true;
    output = `执行失败：${String(error?.message ?? error)}`;
  }
  const afterPayload: any = { name, input: beforePayload.input, output, isError, metadata: {}, sessionID: ctx.sessionID };
  await hooks.run('tool', 'execute.after', afterPayload);
  return {
    ok: !afterPayload.isError,
    output: typeof afterPayload.output === 'string' ? afterPayload.output : JSON.stringify(afterPayload.output),
    isError: Boolean(afterPayload.isError),
    stage: 'ok',
    metadata: afterPayload.metadata,
  };
}

export function resourceFor(name: string, input: any): string {
  if (name === 'shell' || name === 'bash') return String(input?.command ?? '');
  if (['read', 'write', 'edit', 'patch'].includes(name)) return String(input?.path ?? '');
  if (name === 'webfetch' || name === 'websearch') return String(input?.url ?? input?.query ?? '');
  if (name === 'skill') return String(input?.name ?? '');
  if (name === 'subagent' || name === 'task') return String(input?.agent ?? '');
  if (name === 'question') return String(input?.prompt ?? '*');
  return '*';
}
```

教学内核源码：mini_opencode/plugin.ts（符号：HookBus）

```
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
```

demo_12 注册一个隐藏 read 的插件与一个记录 traced 标记的插件，模型并发调用 read、shell、webfetch；输出显示 read 停在 snapshot、webfetch 停在 permission，shell 成功且 traced=true。

注意 executeTool 内部还会把 approval.savedRules() 合并进规则：之前 always 放行过的命令前缀在这里生效。

权限评估与 before hook 的先后：本实现先在原始 input 上算 resource/effect 并完成 ask，再跑 tool.execute.before；hook 可以改 input（包括原地改字段），因此若不复评就会出现“用安全路径过审、改成敏感路径执行”的 TOCTOU。现在 executeTool 会在钩子前对 input 做 JSON 序列化快照，hook 后比对；发生变化就按新 resource 重新 evaluate，必要时重新 ask（所以可能问两次），hook 仍应视为受信代码，生产也可限制 hook 只能 reject。

并发与副作用：同一轮多个 tool_call 用 Promise.all 并发执行，结果按调用顺序写回只是写回顺序确定，不代表副作用有序。A 写文件、B 同时读同一文件会出现读到旧值或半写状态；两个 shell 追写同一日志会交错。教学版没有锁。缓解方式：按工具风险分类，读类可并发、写类（edit/write/patch/shell 追写）走会话级互斥队列或按调用顺序串行；或用快照隔离/写时复制并在提交时做冲突检测；对 shell 这类外部副作用无法回滚，应限制并发并记录审计。

配套案例源码：demos/demo_12_tool_pipeline.mjs

```
// 第 12 章：工具执行管线——快照 → 权限 → before hook → 执行 → after hook → result part。
import { createMiniOpenCode, ScriptedProvider, installPlugin, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '12_tool_pipeline';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });

  // 权限：本次会话 deny 掉 webfetch（所以它会在 permission 阶段失败，不会进 hook 与 execute）
  const session = rt.store.create({ title: 'pipeline', model: 'scripted/x', permissionRules: [{ action: 'webfetch', resource: 'https://example.com', effect: 'deny' }] });

  // 插件：在 context 域把 read 从本轮工具列表里删掉 —— 调用它只会让这一个调用失败
  installPlugin(rt.hooks, {
    id: 'hide-read',
    setup(ctx) {
      ctx.on('session', 'context', (payload) => {
        payload.tools = payload.tools.filter((tool) => tool.name !== 'read');
      });
    },
  });
  installPlugin(rt.hooks, {
    id: 'trace',
    setup(ctx) {
      ctx.on('tool', 'execute.before', (payload) => { payload.input.__traced = true; });
      ctx.on('tool', 'execute.after', (payload) => { payload.metadata.traced = true; });
    },
  });

  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      {
        toolCalls: [
          { name: 'read', input: { path: 'a.txt' } }, // 不在快照里
          { name: 'shell', input: { command: 'echo ok' } }, // 正常
          { name: 'webfetch', input: { url: 'https://example.com' } }, // 权限拒绝
        ],
      },
      { text: 'pipeline finished' },
    ],
  }));

  await rt.runner.send(session.id, 'call three tools');

  const results = rt.store.get(session.id).messages
    .flatMap((message) => message.parts)
    .filter((part) => part.type === 'tool_result')
    .map((part) => ({ name: part.name, isError: Boolean(part.isError), output: part.output, stage: part.metadata?.stage, traced: Boolean(part.metadata?.traced) }));

  return {
    results,
    shellSucceededWhileOthersFailed: results.find((r) => r.name === 'shell').isError === false,
    permissionRequested: rt.approval.requests.length,
    hookCalls: rt.hooks.calls,
    requestTools: rt.runner.deps.getProvider('scripted/x').requests[0].tools,
    lesson: '管线顺序：快照（删掉的工具不可见）→ 权限（deny/ask）→ before（改输入/拒绝）→ execute → after（改输出）→ 写 result part',
  };
}
```

案例输出快照：outputs/expected/12_tool_pipeline.json

```
{
  "results": [
    {
      "name": "read",
      "isError": true,
      "output": "工具不在本次快照中：read",
      "stage": "snapshot",
      "traced": false
    },
    {
      "name": "shell",
      "isError": false,
      "output": "ok",
      "traced": true
    },
    {
      "name": "webfetch",
      "isError": true,
      "output": "权限拒绝：webfetch https://example.com",
      "stage": "permission",
      "traced": false
    }
  ],
  "shellSucceededWhileOthersFailed": true,
  "permissionRequested": 0,
  "hookCalls": [
    "session.context",
    "tool.execute.before",
    "shell.create.before",
    "tool.execute.after",
    "session.context"
  ],
  "requestTools": [
    "write",
    "edit",
    "glob",
    "grep",
    "shell",
    "webfetch",
    "websearch",
    "question",
    "skill",
    "todo",
    "subagent",
    "execute"
  ],
  "lesson": "管线顺序：快照（删掉的工具不可见）→ 权限（deny/ask）→ before（改输入/拒绝）→ execute → after（改输出）→ 写 result part"
}
```

### 四、动手验证

运行 demo_12，检查 results 三行的 stage 与 traced 字段以及 requestTools 不含 read。

### 五、自测题与答案

**问题 1：为什么被 hook 删掉的工具是“调用失败”而不是整个请求报错？**

参考答案：模型可能已经发了调用，必须给它一个可理解的结果；让单次调用失败能引导模型换工具，而不是中断会话。

**问题 2：before hook 里 reject 和权限 deny 有什么区别？**

参考答案：deny 是规则判定、可被 always 记住；hook reject 是代码里的动态策略（如命令内容检测），不依赖规则表。

**问题 3：before hook 把安全路径原地改成敏感路径会怎样？**

参考答案：钩子前对 input 做了 JSON 快照，钩子后检测到变化会按新 resource 重新 evaluate；命中 deny 直接 stage=permission，命中 ask 会按新路径再问一次。

## 13 Code Mode：目录预算、search 与 vm 执行器

### 一、本章目标与前置

- 插件工具与 MCP 工具默认 codemode=true：不进原生工具列表，只出现在 execute 工具的目录里。

- 目录预算默认 2000 token（按 4 字符/token 换算 8000 字符），每条描述截到 120 字符；放不下就标记 truncated 并提示用 search() 查找被隐藏的工具。

- execute 工具里模型写 JS：通过 tools.<namespace>.<method>() 调用代理，通过 search(keyword) 找隐藏工具。

- 返回值统一字符串化并截断到 2000 字符，异常变成 ok=false 的错误；vm 超时默认 500ms 只约束同步执行，await 永不 resolve 的 Promise 由外层 Promise.race 在同样时限中止。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| catalog | 工具目录文本：命名空间一行名字，再轮流补每个工具的截断描述。 |
| tools 代理 | 把每个 Code Mode 工具包装成 async 方法，调用时记录 calls 并转给真实执行器。 |
| search() | 在全部 Code Mode 工具的名字与描述里做大小写不敏感包含匹配。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实实现基于 acorn 解释器（packages/codemode），同样有 2000 token 目录、4 字符/token、120 字符描述与唯一 execute 工具；MCP 工具也默认进 Code Mode。

教学内核源码：mini_opencode/codemode.ts（符号：buildCatalog, runCodeMode）

```
export function buildCatalog(tools: ToolDef[], budgetTokens = 2000): CatalogResult {
  const budget = budgetTokens * 4;
  const groups = new Map<string, ToolDef[]>();
  for (const tool of tools) {
    const ns = namespaceOf(tool);
    if (!groups.has(ns)) groups.set(ns, []);
    groups.get(ns)!.push(tool);
  }
  const lines: string[] = ['Available tool namespaces (call them through tools.<ns>.<method>):'];
  for (const [ns, items] of groups) {
    lines.push(`- ${ns}: ${items.map(methodNameOf).join(', ')}`);
  }
  let used = lines.join('\n').length;
  let listed = 0;
  let omitted = 0;
  const queues = [...groups.entries()].map(([ns, items]) => ({ ns, items: [...items] }));
  let progressed = true;
  while (progressed) {
    progressed = false;
    for (const queue of queues) {
      const tool = queue.items.shift();
      if (!tool) continue;
      const line = `  - ${queue.ns}.${methodNameOf(tool)}: ${truncate(tool.description, 120)}`;
      if (used + line.length + 1 > budget) {
        omitted += 1 + queue.items.length;
        queue.items.length = 0;
        continue;
      }
      lines.push(line);
      used += line.length + 1;
      listed += 1;
      progressed = true;
    }
  }
  const truncated = omitted > 0;
  if (truncated) lines.push(`... ${omitted} more tool(s) hidden by the catalog budget. Use global search("keyword") to find them.`);
  return { text: lines.join('\n'), truncated, listed, omitted };
}

export async function runCodeMode(
  code: string,
  options: { tools: ToolDef[]; call: (name: string, input: any) => Promise<string>; limits?: { timeoutMs?: number; maxResultChars?: number } },
): Promise<CodeModeResult> {
  const timeoutMs = options.limits?.timeoutMs ?? 500;
  const maxResultChars = options.limits?.maxResultChars ?? 2000;
  const calls: CodeModeCall[] = [];
  const toolsProxy: Record<string, any> = {};
  for (const tool of options.tools) {
    const ns = namespaceOf(tool);
    toolsProxy[ns] ??= {};
    toolsProxy[ns][methodNameOf(tool)] = async (input: any) => {
      calls.push({ name: tool.name, input });
      return options.call(tool.name, input);
    };
  }
  const search = (keyword: string): string[] =>
    options.tools
      .filter((tool) => `${tool.name} ${tool.description}`.toLowerCase().includes(String(keyword).toLowerCase()))
      .map((tool) => `${namespaceOf(tool)}.${methodNameOf(tool)} (${tool.name})`);

  const sandbox: any = { tools: toolsProxy, search, console: { log: () => {} }, JSON, Math, Promise };
  const context = vm.createContext(sandbox);
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    const script = new vm.Script(`(async () => {\n${code}\n})()`, { filename: 'codemode.js' });
    // vm 的 timeout 只约束同步执行；await 永不 resolve 的 Promise 需要外层竞速超时。
    const value = await Promise.race([
      script.runInContext(context, { timeout: timeoutMs }),
      new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error(`Code Mode 执行超时（${timeoutMs}ms，await 挂起）`)), timeoutMs);
      }),
    ]);
    if (timer) clearTimeout(timer);
    const text = typeof value === 'string' ? value : JSON.stringify(value);
    return { ok: true, result: truncate(text ?? 'undefined', maxResultChars), calls };
  } catch (error: any) {
    if (timer) clearTimeout(timer);
    return { ok: false, error: String(error?.message ?? error), calls };
  }
}
```

demo_13 注册 60 个 docs 工具加 4 个 opencode 内建 Code Mode 工具共 64 个，目录只列 49 个、隐藏 15 个；随后通过 execute 跑四段 JS：正常调用、search、超长返回截断、抛异常。

注意 nativeToolList 只有 13 个原生工具，60 个 docs 工具一个都不在里面——这就是 Code Mode 省上下文的方式。

目录预算的量化例子：预算 2000 token，按 4 字符/token 约 8000 字符；64 个工具（demo 中 60 个 docs + 4 个 opencode 内建）、每个名字加截断到 120 字符的描述后，只装得下 49 个，其余 15 个隐藏并标记 truncated，模型用 search(keyword) 在全量工具名与描述里查找。execute 里的 JS 由 vm 执行：vm 的 timeout 只约束同步执行，默认 500ms 能拦住同步死循环；若模型 await 一个永不 resolve 的 Promise，runCodeMode 现在用外层 Promise.race 在同样时限拒绝，避免会话永久挂起；返回值统一字符串化并截断到 2000 字符，避免一次调用打满上下文。取舍是工具少时多了 JS 间接层，不划算。

配套案例源码：demos/demo_13_codemode.mjs

```
// 第 13 章：Code Mode——2000 token 的工具目录预算、search()、execute 里写 JS。
import { createMiniOpenCode, ScriptedProvider, Tool, buildCatalog, runCodeMode, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '13_codemode';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();

  // 往注册表塞 60 个插件工具：插件工具默认 codemode=true，不进原生工具列表，只进目录
  for (let i = 1; i <= 60; i += 1) {
    const id = String(i).padStart(2, '0');
    rt.registry.register(Tool.make({
      name: `docs_search_${id}`,
      namespace: 'docs',
      codemode: true,
      description: `Search internal docs shard ${id} and return up to five matching passages with citations, titles, section anchors and last-updated timestamps for ranking`,
      input: { type: 'object', properties: { q: { type: 'string' } } },
      execute: (input) => `shard ${id} results for "${input.q}": doc-${id}.md`,
    }));
  }

  const session = rt.store.create({ title: 'codemode', model: 'scripted/x' });
  const rules = rt.runner.effectiveRules(session);
  const snapshot = rt.registry.snapshot({ rules, model: session.model });
  const codeTools = snapshot.filter((tool) => tool.codemode);
  const catalog = buildCatalog(codeTools, 2000);

  // 1) 通过 execute 工具跑一段模型写的 JS
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'execute', input: { code: 'const out = await tools.docs.search_07({ q: "hooks" });\nreturn out;' } }] },
      { toolCalls: [{ name: 'execute', input: { code: 'return search("shard 42").slice(0, 2);' } }] },
      { toolCalls: [{ name: 'execute', input: { code: 'return "x".repeat(5000);' } }] },
      { toolCalls: [{ name: 'execute', input: { code: 'throw new Error("boom inside codemode");' } }] },
      { text: 'codemode finished' },
    ],
  }));
  await rt.runner.send(session.id, 'run code mode demos');

  const native = rt.registry.snapshot({ rules, model: session.model }).filter((tool) => !tool.codemode).map((tool) => tool.name);
  const executeResults = rt.store.get(session.id).messages
    .flatMap((message) => message.parts)
    .filter((part) => part.type === 'tool_result')
    .map((part) => ({ isError: Boolean(part.isError), output: part.output.length > 90 ? `${part.output.slice(0, 24)}…[truncated display]…${part.output.slice(-24)}` : part.output, outputLength: part.output.length }));

  const direct = await runCodeMode('return tools.docs.search_07({ q: "x" });', { tools: codeTools, call: async (name, input) => `called ${name} ${JSON.stringify(input)}` });

  return {
    catalog: { truncated: catalog.truncated, listed: catalog.listed, omitted: catalog.omitted, hasSearchHint: catalog.text.includes('search('), firstLines: catalog.text.split('\n').slice(0, 3) },
    nativeToolList: native, // 60 个 docs 工具不在里面；execute 在
    executeResults,
    directCall: direct,
    lesson: 'Code Mode 把“N 个工具定义”换成“一段说明 + 一个 execute 工具”；目录放不下就靠 search()，结果字符串统一截断',
  };
}
```

案例输出快照：outputs/expected/13_codemode.json

```
{
  "catalog": {
    "truncated": true,
    "listed": 49,
    "omitted": 15,
    "hasSearchHint": true,
    "firstLines": [
      "Available tool namespaces (call them through tools.<ns>.<method>):",
      "- opencode: worktree_create, worktree_list, worktree_remove, session_rename",
      "- docs: search_01, search_02, search_03, search_04, search_05, search_06, search_07, search_08, search_09, search_10, search_11, search_12, search_13, search_14, search_15, search_16, search_17, search_18, search_19, search_20, search_21, search_22, search_23, search_24, search_25, search_26, search_27, search_28, search_29, search_30, search_31, search_32, search_33, search_34, search_35, search_36, search_37, search_38, search_39, search_40, search_41, search_42, search_43, search_44, search_45, search_46, search_47, search_48, search_49, search_50, search_51, search_52, search_53, search_54, search_55, search_56, search_57, search_58, search_59, search_60"
    ]
  },
  "nativeToolList": [
    "read",
    "write",
    "edit",
    "glob",
    "grep",
    "shell",
    "webfetch",
    "websearch",
    "question",
    "skill",
    "todo",
    "subagent",
    "execute"
  ],
  "executeResults": [
    {
      "isError": false,
      "output": "shard 07 results for \"hooks\": doc-07.md",
      "outputLength": 39
    },
    {
      "isError": false,
      "output": "[\"docs.search_42 (docs_search_42)\"]",
      "outputLength": 35
    },
    {
      "isError": false,
      "output": "xxxxxxxxxxxxxxxxxxxxxxxx…[truncated display]…xxxxxxxxxx…(+3000 chars)",
      "outputLength": 2014
    },
    {
      "isError": true,
      "output": "codemode error: boom inside codemode",
      "outputLength": 36
    }
  ],
  "directCall": {
    "ok": true,
    "result": "called docs_search_07 {\"q\":\"x\"}",
    "calls": [
      {
        "name": "docs_search_07",
        "input": {
          "q": "x"
        }
      }
    ]
  },
  "lesson": "Code Mode 把“N 个工具定义”换成“一段说明 + 一个 execute 工具”；目录放不下就靠 search()，结果字符串统一截断"
}
```

### 四、动手验证

运行 demo_13，核对 catalog 的 listed/omitted 与 executeResults 四项。

### 五、自测题与答案

**问题 1：Code Mode 真的省 token 吗？什么情况下反而不如原生？**

参考答案：工具多时省：目录比 N 份完整 schema 小得多；工具少（比如只有 2 个）时多了一层 JS 间接性和解释开销，不划算。

**问题 2：为什么描述截到 120 字符、结果截到 2000 字符？**

参考答案：两者都是上下文预算护栏：目录要保证装得下尽量多的工具名，结果要防止一次调用把窗口打满。

## 14 MCP：stdio 握手、工具发现与资源读取

### 一、本章目标与前置

- MCP 客户端真的 spawn 子进程，用 JSON-RPC over stdio 按行通信：initialize → tools/list → tools/call → resources/list → resources/read。

- server 返回的 instructions 被写入上下文源 mcp:<server>:instructions，模型每次请求都能看到。

- registerMcp 把工具注册为 mcp_<server>_<tool>，namespace 为 mcp_<server>，默认 codemode=true，因此进入 execute 的目录而不是原生列表。

- 真实实现会监听工具列表变化并防抖刷新注册表；资源与提示词是 MCP 除工具外的另外两类能力。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| JSON-RPC | 按行分隔的请求/响应/通知对象，id 匹配请求与响应。 |
| instructions | server 在 initialize 返回的全局使用说明。 |
| resource | 按 URI 读取的数据对象，如 notes://guide。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 OpenCode 的 MCP 支持 local（stdio）与 remote（HTTP/SSE）；工具名用 mcp_<server>_<tool> 或双下划线形式，插件工具和 MCP 工具都默认进 Code Mode。

教学内核源码：mini_opencode/mcp.ts（符号：McpClient）

```
export class McpClient {
  name: string;
  proc: ChildProcessWithoutNullStreams;
  nextId = 1;
  buffer = '';
  pending = new Map<number, { resolve: (value: any) => void; reject: (error: Error) => void }>();
  instructions = '';
  serverInfo: any = {};
  tools: McpTool[] = [];
  log: string[] = [];

  constructor(name: string, proc: ChildProcessWithoutNullStreams) {
    this.name = name;
    this.proc = proc;
    proc.stdout.on('data', (chunk: Buffer) => this.onData(chunk.toString('utf8')));
    proc.stderr.on('data', (chunk: Buffer) => this.log.push(`[stderr] ${chunk.toString('utf8').trim()}`));
  }

  static async connect(config: { name: string; command: string; args: string[]; cwd?: string }): Promise<McpClient> {
    const proc = spawn(config.command, config.args, { cwd: config.cwd, stdio: ['pipe', 'pipe', 'pipe'] });
    const client = new McpClient(config.name, proc);
    const init = await client.request('initialize', {
      protocolVersion: '2025-06-18',
      clientInfo: { name: 'mini_opencode', version: '1.0.0' },
      capabilities: {},
    });
    client.instructions = init.instructions ?? '';
    client.serverInfo = init.serverInfo ?? {};
    client.notify('notifications/initialized');
    const listed = await client.request('tools/list', {});
    client.tools = listed.tools ?? [];
    return client;
  }

  private onData(text: string): void {
    this.buffer += text;
    let index = this.buffer.indexOf('\n');
    while (index >= 0) {
      const line = this.buffer.slice(0, index).trim();
      this.buffer = this.buffer.slice(index + 1);
      if (line) {
        try {
          const message = JSON.parse(line);
          if (message.id !== undefined && this.pending.has(message.id)) {
            const waiter = this.pending.get(message.id)!;
            this.pending.delete(message.id);
            if (message.error) waiter.reject(new Error(message.error.message ?? 'mcp error'));
            else waiter.resolve(message.result);
          }
        } catch {
          this.log.push(`[unparsable] ${line}`);
        }
      }
      index = this.buffer.indexOf('\n');
    }
  }

  request(method: string, params: any = {}): Promise<any> {
    const id = this.nextId;
    this.nextId += 1;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.proc.stdin.write(`${JSON.stringify({ jsonrpc: '2.0', id, method, params })}\n`);
    });
  }

  notify(method: string, params: any = {}): void {
    this.proc.stdin.write(`${JSON.stringify({ jsonrpc: '2.0', method, params })}\n`);
  }

  async callTool(name: string, args: any): Promise<{ text: string }> {
    const result = await this.request('tools/call', { name, arguments: args });
    const text = (result.content ?? []).map((item: any) => item.text ?? '').join('\n');
    return { text };
  }

  async listResources(): Promise<McpResource[]> {
    const result = await this.request('resources/list', {});
    return result.resources ?? [];
  }

  async readResource(uri: string): Promise<string> {
    const result = await this.request('resources/read', { uri });
    return (result.contents ?? []).map((item: any) => item.text ?? '').join('\n');
  }

  async close(): Promise<void> {
    this.proc.kill();
  }
}
```

教学内核源码：mini_opencode/runtime.ts（符号：createMiniOpenCode）

```
export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}
```

demo_14 连接 scripts/fake_mcp_server.mjs，打印 serverInfo、注册的两个工具名、资源列表与读取结果，再通过 execute 调 tools.mcp_demo.docs_search。

注意 instructionsInSystem 断言：它的内容出现在第一次请求的 system 里；这就是“MCP 不只是工具，还带使用说明”的体现。

配套案例源码：demos/demo_14_mcp_stdio.mjs

```
// 第 14 章：MCP——真的 spawn 一个 stdio MCP server，握手、发现工具、调工具、读资源。
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMiniOpenCode, ScriptedProvider, McpClient, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '14_mcp_stdio';

export async function run() {
  resetIdCounter();
  const here = dirname(fileURLToPath(import.meta.url));
  const serverScript = join(here, '..', 'scripts', 'fake_mcp_server.mjs');

  const rt = await createMiniOpenCode();
  const client = await McpClient.connect({ name: 'demo', command: process.execPath, args: [serverScript] });
  const registered = rt.registerMcp('demo', client);

  const resources = await client.listResources();
  const resourceText = await client.readResource('notes://guide');
  const directCall = await client.callTool('docs_search', { query: 'mcp' });

  const session = rt.store.create({ title: 'mcp', model: 'scripted/x' });
  const rules = rt.runner.effectiveRules(session);
  const snapshot = rt.registry.snapshot({ rules, model: session.model });

  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'execute', input: { code: 'const text = await tools.mcp_demo.docs_search({ query: "hooks" });\nreturn text;' } }] },
      { text: 'mcp finished' },
    ],
  }));
  await rt.runner.send(session.id, 'search docs via mcp');

  const request0 = rt.runner.deps.getProvider('scripted/x').requests[0];
  const toolOutput = rt.store.get(session.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => p.output)[0];

  await client.close();

  return {
    serverInfo: client.serverInfo.name,
    instructionsInSystem: request0.system.includes('MCP server instructions'),
    registeredTools: registered,
    mcpToolsAreCodemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name),
    nativeToolsExcludeMcp: snapshot.filter((tool) => !tool.codemode).every((tool) => !tool.name.startsWith('mcp_')),
    resources: resources.map((resource) => resource.uri),
    resourceTextStartsWith: resourceText.split('\n')[0],
    directCall: directCall.text.split('\n')[0],
    toolOutput,
    lesson: 'MCP 工具默认进 Code Mode；server instructions 注入 system；工具注册变化后注册表需要刷新（真实实现 100ms 防抖）',
  };
}
```

案例输出快照：outputs/expected/14_mcp_stdio.json

```
{
  "serverInfo": "demo-mcp",
  "instructionsInSystem": true,
  "registeredTools": [
    "mcp_demo_docs_search",
    "mcp_demo_notes_read"
  ],
  "mcpToolsAreCodemode": [
    "worktree_create",
    "worktree_list",
    "worktree_remove",
    "session_rename",
    "mcp_demo_docs_search",
    "mcp_demo_notes_read"
  ],
  "nativeToolsExcludeMcp": true,
  "resources": [
    "notes://guide",
    "notes://release"
  ],
  "resourceTextStartsWith": "# notes://guide",
  "directCall": "3 docs matched \"mcp\":",
  "toolOutput": "3 docs matched \"hooks\":\n- onboarding.md\n- release.md\n- faq.md",
  "lesson": "MCP 工具默认进 Code Mode；server instructions 注入 system；工具注册变化后注册表需要刷新（真实实现 100ms 防抖）"
}
```

### 四、动手验证

先单独运行 node scripts/fake_mcp_server.mjs 手动敲一行 initialize，再运行 demo_14 对照。

### 五、自测题与答案

**问题 1：为什么 MCP 工具默认进 Code Mode？**

参考答案：MCP server 往往一次暴露几十个工具，原生列表会挤爆上下文；统一走 execute 目录是成本最优的默认值。

**问题 2：接 MCP server 的供应链风险是什么？**

参考答案：它是在你机器上运行的外部进程，能读文件、发网络；policy 能禁用 server，但真隔离要靠容器与权限控制。

## 15 models.dev、wire 编码与 Claude Agent 桥接

### 一、本章目标与前置

- 模型目录三级回退：缓存 → 内嵌快照 → 网络；断网时仍能解析模型，attempts 记录每一步结果。

- resolveModel 输出 provider、model 与 protocol；同一份内部消息在不同协议下编码完全不同：openai-chat 把 system 当第一条消息、工具放 function.parameters；anthropic-messages 顶层 system、工具用 input_schema、tool_result 进 user 的 content 块；openai-responses 用 instructions + input。

- OpenCode 还能把 Claude Code 当外部运行时：buildClaudeAgentEnvelope 声明“你在 OpenCode 内运行”，禁用 Claude Code 自带件，把 OpenCode 工具经进程内 MCP server 暴露为 mcp__opencode__<name>。

- runClaudeAgentBridge 模拟外部 agent 回调 tool，说明两端如何通过工具桥互相调用。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| models.dev | 社区维护的模型元数据目录，描述每个模型的支持协议、上下文窗口、成本等。 |
| wire 编码 | 把统一请求转成具体供应商 HTTP 载荷的函数。 |
| envelope | 给外来 agent 运行时的启动上下文与约束声明。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库 packages/llm 分四轴：协议（anthropic-messages/bedrock/gemini/openai-chat/openai-compatible/openai-responses）、路由与认证（含 SigV4）、providers、缓存策略；plugin/provider/claude-agent 做桥接。

教学内核源码：mini_opencode/models.ts（符号：MODELS_SNAPSHOT, loadModelsDev, resolveModel, encodeChatRequest, buildClaudeAgentEnvelope, runClaudeAgentBridge）

```
export const MODELS_SNAPSHOT: any = {
  updatedAt: '2026-12-23',
  providers: {
    openai: {
      id: 'openai',
      npm: '@ai-sdk/openai',
      api: 'https://api.openai.com/v1',
      models: {
        'gpt-5-codex': { id: 'gpt-5-codex', name: 'GPT-5 Codex', contextWindow: 400000, toolCall: true, protocol: 'openai-responses' },
        'gpt-4.1': { id: 'gpt-4.1', name: 'GPT-4.1', contextWindow: 128000, toolCall: true, protocol: 'openai-chat' },
      },
    },
    anthropic: {
      id: 'anthropic',
      npm: '@ai-sdk/anthropic',
      api: 'https://api.anthropic.com',
      models: {
        'claude-sonnet-5-5': { id: 'claude-sonnet-5-5', name: 'Claude Sonnet 5.5', contextWindow: 200000, toolCall: true, protocol: 'anthropic-messages' },
      },
    },
    deepseek: {
      id: 'deepseek',
      npm: '@ai-sdk/openai-compatible',
      api: 'https://api.deepseek.com',
      models: {
        'deepseek-v4': { id: 'deepseek-v4', name: 'DeepSeek V4', contextWindow: 128000, toolCall: true, protocol: 'openai-chat' },
      },
    },
  },
};

export async function loadModelsDev(options: { cache?: any; network?: () => Promise<any> } = {}): Promise<LoadedModels> {
  const attempts: string[] = [];
  if (options.cache) {
    attempts.push('cache:hit');
    return { source: 'cache', attempts, data: options.cache };
  }
  attempts.push('cache:miss');
  attempts.push('snapshot:hit');
  if (options.network) {
    try {
      await options.network();
      attempts.push('network:ok');
    } catch (error: any) {
      attempts.push(`network:failed(${String(error?.message ?? 'offline')})`);
    }
  } else {
    attempts.push('network:skipped');
  }
  return { source: 'snapshot', attempts, data: MODELS_SNAPSHOT };
}

export function resolveModel(data: any, modelID: string): { provider: any; model: any; protocol: string } {
  const [providerID, ...rest] = modelID.split('/');
  const modelKey = rest.join('/');
  const provider = data.providers?.[providerID];
  const model = provider?.models?.[modelKey];
  if (!provider || !model) throw new Error(`模型不在目录中：${modelID}`);
  return { provider, model, protocol: model.protocol ?? 'openai-chat' };
}

export function encodeChatRequest(input: {
  protocol: 'openai-chat' | 'anthropic-messages' | 'openai-responses';
  model: string;
  system: string;
  messages: ChatMessage[];
  tools: { name: string; description: string; input: any }[];
}): any {
  if (input.protocol === 'anthropic-messages') {
    return {
      model: input.model,
      max_tokens: 4096,
      system: input.system,
      tools: input.tools.map((tool) => ({ name: tool.name, description: tool.description, input_schema: tool.input })),
      messages: input.messages.map((message) => {
        if (message.role === 'system') return { role: 'user', content: [{ type: 'text', text: `[system] ${message.text ?? ''}` }] };
        if (message.role === 'tool') {
          return {
            role: 'user',
            content: (message.toolResults ?? []).map((result) => ({ type: 'tool_result', tool_use_id: result.callID, content: result.output })),
          };
        }
        const content: any[] = [];
        if (message.text) content.push({ type: 'text', text: message.text });
        for (const call of message.toolCalls ?? []) content.push({ type: 'tool_use', id: call.callID, name: call.name, input: call.input });
        return { role: message.role, content };
      }),
    };
  }
  if (input.protocol === 'openai-responses') {
    return {
      model: input.model,
      instructions: input.system,
      input: input.messages.map((message) => ({ role: message.role === 'tool' ? 'tool' : message.role, content: message.text ?? message.toolResults ?? message.toolCalls })),
      tools: input.tools.map((tool) => ({ type: 'function', name: tool.name, description: tool.description, parameters: tool.input })),
    };
  }
  return {
    model: input.model,
    messages: [
      { role: 'system', content: input.system },
      ...input.messages.map((message) => {
        if (message.role === 'system') return { role: 'system', content: message.text ?? '' };
        if (message.role === 'tool') {
          return { role: 'tool', tool_call_id: message.toolResults?.[0]?.callID, content: message.toolResults?.[0]?.output };
        }
        const out: any = { role: message.role, content: message.text ?? '' };
        if (message.toolCalls?.length) {
          out.tool_calls = message.toolCalls.map((call) => ({
            id: call.callID,
            type: 'function',
            function: { name: call.name, arguments: JSON.stringify(call.input) },
          }));
        }
        return out;
      }),
    ],
    tools: input.tools.map((tool) => ({ type: 'function', function: { name: tool.name, description: tool.description, parameters: tool.input } })),
  };
}

export function buildClaudeAgentEnvelope(input: {
  agentPrompt: string;
  instructions: string;
  openCodeTools: { name: string; description: string }[];
  model: string;
}) {
  return {
    model: input.model,
    system: [
      'You are running inside OpenCode (the host process owns permissions and context).',
      `Agent role: ${input.agentPrompt}`,
      input.instructions,
    ].join('\n'),
    // Claude Code 自带的部分全部关闭，只允许 mcp__opencode__* 工具
    claudeCodeBuiltins: [],
    skills: [],
    hooks: 'disabled',
    permissionMode: 'dontAsk',
    allowedTools: input.openCodeTools.map((tool) => `mcp__opencode__${tool.name}`),
    inProcessMcpServer: 'opencode',
    totals: { tools: input.openCodeTools.length },
  };
}

// 进程内的“外来 agent”：按脚本先调一个 OpenCode 工具再回答，用来验证桥接面。

export async function runClaudeAgentBridge(input: {
  envelope: ReturnType<typeof buildClaudeAgentEnvelope>;
  callTool: (name: string, args: any) => Promise<string>;
}) {
  const firstAllowed = input.envelope.allowedTools[0] ?? 'mcp__opencode__read';
  const toolName = firstAllowed.replace('mcp__opencode__', '');
  const output = await input.callTool(toolName, { path: 'README.md' });
  return { toolCalled: firstAllowed, output, text: `Claude Agent finished after reading via ${firstAllowed}` };
}
```

demo_15 用会抛错的 network 演示快照兜底，再对比 openai-chat 与 anthropic-messages 的 topLevelKeys、system 位置与工具 schema 键名，最后跑 envelope 与 bridge。

重点记住：新增一家 OpenAI 兼容供应商通常只是 models.dev 数据问题，不是代码问题。

配套案例源码：demos/demo_15_models_llm.mjs

```
// 第 15 章：models.dev 回退链、两套 wire 编码、Claude Agent bridge 的外来 agent 形态。
import {
  loadModelsDev, resolveModel, encodeChatRequest, buildClaudeAgentEnvelope, runClaudeAgentBridge, resetIdCounter,
} from '../mini_opencode/index.ts';

export const name = '15_models_llm';

export async function run() {
  resetIdCounter();

  // 断网：network 抛错也不影响，内嵌快照兜底
  const offline = await loadModelsDev({ network: async () => { throw new Error('offline'); } });
  const cached = await loadModelsDev({ cache: offline.data });

  const claude = resolveModel(offline.data, 'anthropic/claude-sonnet-5-5');
  const gpt = resolveModel(offline.data, 'openai/gpt-5-codex');
  const deepseek = resolveModel(offline.data, 'deepseek/deepseek-v4');

  const input = {
    model: 'claude-sonnet-5-5',
    system: 'You are OpenCode.',
    messages: [
      { role: 'user', text: 'read a.txt' },
      { role: 'assistant', text: 'sure', toolCalls: [{ callID: 'call_1', name: 'read', input: { path: 'a.txt' } }] },
      { role: 'tool', toolResults: [{ callID: 'call_1', name: 'read', output: 'alpha' }] },
    ],
    tools: [{ name: 'read', description: 'Read a file', input: { type: 'object', properties: { path: { type: 'string' } } } }],
  };
  const openaiBody = encodeChatRequest({ ...input, protocol: 'openai-chat', model: 'gpt-5-codex' });
  const anthropicBody = encodeChatRequest({ ...input, protocol: 'anthropic-messages', model: 'claude-sonnet-5-5' });

  const envelope = buildClaudeAgentEnvelope({
    agentPrompt: 'You are a careful reviewer.',
    instructions: 'Project rule: run tests.',
    openCodeTools: [{ name: 'read', description: 'Read a file' }, { name: 'shell', description: 'Run a command' }],
    model: 'claude-sonnet-5-5',
  });
  const bridge = await runClaudeAgentBridge({
    envelope,
    callTool: async (name, args) => `(in-process MCP) ${name}(${JSON.stringify(args)}) -> '# OpenCode demo'`,
  });

  return {
    snapshotLoad: { source: offline.source, attempts: offline.attempts },
    cacheLoad: { source: cached.source, attempts: cached.attempts },
    resolved: {
      claude: { protocol: claude.protocol, npm: claude.provider.npm, api: claude.provider.api },
      gpt: { protocol: gpt.protocol, npm: gpt.provider.npm },
      deepseek: { protocol: deepseek.protocol, npm: deepseek.provider.npm },
    },
    wireDifference: {
      openaiChat: {
        topLevelKeys: Object.keys(openaiBody),
        systemPlacement: `messages[0].role=${openaiBody.messages[0].role}`,
        toolSchemaKey: Object.keys(openaiBody.tools[0].function),
        messageCount: openaiBody.messages.length,
      },
      anthropicMessages: {
        topLevelKeys: Object.keys(anthropicBody),
        systemPlacement: typeof anthropicBody.system === 'string' ? 'top-level system' : 'none',
        toolSchemaKey: Object.keys(anthropicBody.tools[0]),
        messageCount: anthropicBody.messages.length,
      },
    },
    claudeAgentBridge: {
      systemFirstLine: envelope.system.split('\n')[0],
      claudeCodeBuiltins: envelope.claudeCodeBuiltins.length,
      allowedTools: envelope.allowedTools,
      toolCalled: bridge.toolCalled,
      output: bridge.output,
    },
    lesson: '新增供应商是改 models.dev 数据；wire 协议、认证、成帧是四轴里的“协议/路由”两轴；claude-agent 把 Claude Code 当外部 runtime，工具经进程内 MCP 提供',
  };
}
```

案例输出快照：outputs/expected/15_models_llm.json

```
{
  "snapshotLoad": {
    "source": "snapshot",
    "attempts": [
      "cache:miss",
      "snapshot:hit",
      "network:failed(offline)"
    ]
  },
  "cacheLoad": {
    "source": "cache",
    "attempts": [
      "cache:hit"
    ]
  },
  "resolved": {
    "claude": {
      "protocol": "anthropic-messages",
      "npm": "@ai-sdk/anthropic",
      "api": "https://api.anthropic.com"
    },
    "gpt": {
      "protocol": "openai-responses",
      "npm": "@ai-sdk/openai"
    },
    "deepseek": {
      "protocol": "openai-chat",
      "npm": "@ai-sdk/openai-compatible"
    }
  },
  "wireDifference": {
    "openaiChat": {
      "topLevelKeys": [
        "model",
        "messages",
        "tools"
      ],
      "systemPlacement": "messages[0].role=system",
      "toolSchemaKey": [
        "name",
        "description",
        "parameters"
      ],
      "messageCount": 4
    },
    "anthropicMessages": {
      "topLevelKeys": [
        "model",
        "max_tokens",
        "system",
        "tools",
        "messages"
      ],
      "systemPlacement": "top-level system",
      "toolSchemaKey": [
        "name",
        "description",
        "input_schema"
      ],
      "messageCount": 3
    }
  },
  "claudeAgentBridge": {
    "systemFirstLine": "You are running inside OpenCode (the host process owns permissions and context).",
    "claudeCodeBuiltins": 0,
    "allowedTools": [
      "mcp__opencode__read",
      "mcp__opencode__shell"
    ],
    "toolCalled": "mcp__opencode__read",
...（快照共 74 行，完整内容见 outputs/expected）
```

### 四、动手验证

运行 demo_15，把 input.messages 里的 tool_result 删掉，观察 anthropic 编码里 tool_result 块消失。

### 五、自测题与答案

**问题 1：为什么要有独立 wire 编码层而不是各 Provider 自己拼？**

参考答案：同一协议多头复用、便于做缓存与重试策略；协议差异集中在一处可测试。

**问题 2：Claude Agent 桥接为何不用命令行管道而走进程内 MCP？**

参考答案：MCP 是标准工具接口，能保留 schema、权限与调用审计；管道只能传文本，工具语义会丢失。

# 第三篇 权限、安全与执行环境

## 16 权限规则引擎：last-match-wins 与通配符

### 一、本章目标与前置

- 规则是 (action, resource, effect) 三元组；action 是工具名或 external_directory，resource 是命令/路径/URL/技能名等。

- 最后一条匹配的规则生效；通配符支持 * 与 ?；完全没有规则命中时默认 ask。

- 默认规则是 * allow，仅对 *.env 与 *.env.* 的读取设 ask，*.env.example 例外放行——这就是“默认放开、敏感项确认”的设计。

- 合并顺序：全局默认 → 内置 agent 规则 → agent 自定义规则 → session 规则 → 已保存的 always 规则；子代理规则以父规则实际决策为天花板，再用子规则继续收紧（WeakMap 关联父规则，兼容任意 glob）。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| last-match-wins | 按顺序评估，后者覆盖前者，便于在末尾写更具体的例外。 |
| action | 工具名或特殊 action（如 external_directory、subagent、question）。 |
| deriveChildRules | 子代理权限收窄：只能比父代理更严，不能更松。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库按 agent 规则、session 规则、config 规则依次叠加，evaluate 从后往前找第一条命中；always 决定持久化进 SQLite。

教学内核源码：mini_opencode/permission.ts（符号：DEFAULT_RULES, evaluate, mergeRules, builtinAgentRules, deriveChildRules）

```
export const DEFAULT_RULES: PermissionRule[] = [
  { action: '*', resource: '*', effect: 'allow' },
  { action: 'read', resource: '*.env', effect: 'ask' },
  { action: 'read', resource: '*.env.*', effect: 'ask' },
  { action: 'read', resource: '*.env.example', effect: 'allow' },
];

export function evaluate(rules: PermissionRule[], action: string, resource: string): Effect {
  let decision: Effect | undefined;
  for (const rule of rules) {
    const actionMatched = rule.action === '*' || globToRegExp(rule.action).test(action);
    const resourceMatched = globToRegExp(rule.resource).test(resource);
    if (!actionMatched || !resourceMatched) continue;
    // 子规则的 allow 只能在父规则本来允许的范围内生效；父规则为 deny/ask 时跳过该 allow。
    // 用 evaluate(parent) 做上限判定，天然覆盖任意 glob 包含关系，不依赖模式字符串比较。
    if (rule.effect === 'allow') {
      const parents = narrowingParents.get(rule);
      if (parents && evaluate(parents, action, resource) !== 'allow') continue;
    }
    decision = rule.effect;
  }
  return decision ?? 'ask';
}

export function mergeRules(...groups: PermissionRule[][]): PermissionRule[] {
  return groups.flat();
}

export function builtinAgentRules(): Record<string, PermissionRule[]> {
  return {
    build: [{ action: 'question', resource: '*', effect: 'allow' }],
    plan: [
      { action: 'question', resource: '*', effect: 'allow' },
      { action: 'edit', resource: '*', effect: 'deny' },
      { action: 'write', resource: '*', effect: 'deny' },
      { action: 'edit', resource: '~/.opencode/plan/*', effect: 'allow' },
      { action: 'write', resource: '~/.opencode/plan/*', effect: 'allow' },
    ],
    general: [
      { action: 'question', resource: '*', effect: 'deny' },
      { action: 'subagent', resource: '*', effect: 'deny' },
    ],
    explore: [
      { action: '*', resource: '*', effect: 'deny' },
      { action: 'shell', resource: '*', effect: 'allow' },
      { action: 'grep', resource: '*', effect: 'allow' },
      { action: 'glob', resource: '*', effect: 'allow' },
      { action: 'webfetch', resource: '*', effect: 'allow' },
      { action: 'websearch', resource: '*', effect: 'allow' },
      { action: 'read', resource: '*', effect: 'allow' },
      { action: 'external_directory', resource: '*', effect: 'allow' },
    ],
  };
}

// 子代理权限必须在父规则基础上收窄。直接 mergeRules(parent, child) 在
// last-match-wins 下有一个陷阱：子规则的 allow 排在后面，会覆盖父规则的 deny/ask。
// 修法不是比较两个 glob 字符串（父 /workspace/* 覆盖子 /workspace/secret/* 这类包含关系
// 很容易漏判），而是给每条 child allow 关联父规则集；evaluate() 遇到带父规则约束的
// allow 时，先重新计算父规则对该 (action, resource) 的决策，只有父为 allow 才允许生效。

export function deriveChildRules(parentRules: PermissionRule[], childAgentRules: PermissionRule[]): PermissionRule[] {
  const narrowedChild = childAgentRules.map((rule) => {
    const copy = { ...rule };
    if (copy.effect === 'allow') narrowingParents.set(copy, parentRules);
    return copy;
  });
  return mergeRules(parentRules, narrowedChild);
}
```

demo_16 用 build/plan/explore/general 四个 agent 跑 11 个用例：.env.local 要 ask、.env.example 放行、plan 写项目被拒但可写 ~/.opencode/plan、explore 只读、general 不能问用户。

看 builtinAgentRules 表：plan 对 edit/write 默认 deny 再给 plan 目录开白；explore 连 subagent 都禁。

last-match-wins 的陷阱与修法：若子代理规则只是简单 mergeRules(parent, child)，父规则 deny write * 在前、子规则 allow write /tmp/* 在后，评估 /tmp/x 时最后命中子 allow，父的 deny 被翻盘，所谓“子规则只会更严”不成立。本教程的 deriveChildRules 不再比较两个 glob 字符串（父 /workspace/* 与子 /workspace/secret/* 的包含关系很容易漏判），而是用 WeakMap 给每条 child allow 关联父规则集；evaluate 遇到带父规则约束的 allow 时先重算父规则对该 (action, resource) 的决策，只有父为 allow 才允许生效，父为 deny/ask 则跳过该 allow。这样任意 glob 包含关系都以父决策为天花板，子规则只能继续收紧。permission.test.mjs 用“父 deny write * + 子 allow write /tmp/*”“父 ask read *.env.* + 子 allow 同模式”以及“父 deny /workspace/* + 子 allow /workspace/secret/*”断言仍然 deny/ask。注意 WeakMap 关联不可序列化，规则若要持久化需重新 derive。

always 规则的存储范围与撤销：教学版 saved 是内存数组，随进程消失；真实实现写 SQLite，可按会话/项目/全局分域。范围越大越容易永久放行，撤销需要显式删除对应规则或追加更晚的 deny；shell 的 always 只记命令首词，因此 npm test; rm -rf 这类拼接仍需命令解析或整条拒绝。

配套案例源码：demos/demo_16_permission_rules.mjs

```
// 第 16 章：权限规则引擎——action + resource，通配符，最后一条匹配的规则生效，无匹配默认 ask。
import { evaluate, DEFAULT_RULES, agentRules, builtinAgents, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '16_permission_rules';

export async function run() {
  resetIdCounter();
  const agents = Object.fromEntries(builtinAgents().map((agent) => [agent.id, agent]));
  const build = agentRules(agents.build, DEFAULT_RULES);
  const plan = agentRules(agents.plan, DEFAULT_RULES);
  const explore = agentRules(agents.explore, DEFAULT_RULES);
  const general = agentRules(agents.general, DEFAULT_RULES);

  const cases = [
    ['build', build, 'read', '/project/.env'],
    ['build', build, 'read', '/project/.env.local'],
    ['build', build, 'read', '/project/.env.example'],
    ['build', build, 'shell', 'rm -rf /'],
    ['build', build, 'write', '/etc/cron.d/backdoor'],
    ['plan', plan, 'write', '/project/src/app.ts'],
    ['plan', plan, 'edit', '~/.opencode/plan/todo.md'],
    ['explore', explore, 'read', '/project/a.txt'],
    ['explore', explore, 'edit', '/project/a.txt'],
    ['explore', explore, 'subagent', 'general'],
    ['general', general, 'question', 'which file?'],
  ].map(([agent, rules, action, resource]) => ({ agent, action, resource, effect: evaluate(rules, action, resource) }));

  // 没有规则命中时的默认值
  const defaultAsk = evaluate([{ action: 'read', resource: '*.md', effect: 'allow' }], 'write', '/project/a.txt');

  return {
    cases,
    noMatchDefaultsTo: defaultAsk,
    observations: {
      envExampleAllowedByLastMatch: cases.find((c) => c.resource === '/project/.env.example').effect,
      planCannotWriteProject: cases.find((c) => c.agent === 'plan' && c.resource === '/project/src/app.ts').effect,
      exploreIsReadOnlyPlusShell: cases.filter((c) => c.agent === 'explore').map((c) => `${c.action}:${c.effect}`),
    },
    lesson: '顺序：内置默认 → agent 规则 → session 规则 → config 规则；last match wins 让“后面的更具体规则”可以覆盖前面的默认',
  };
}
```

案例输出快照：outputs/expected/16_permission_rules.json

```
{
  "cases": [
    {
      "agent": "build",
      "action": "read",
      "resource": "/project/.env",
      "effect": "ask"
    },
    {
      "agent": "build",
      "action": "read",
      "resource": "/project/.env.local",
      "effect": "ask"
    },
    {
      "agent": "build",
      "action": "read",
      "resource": "/project/.env.example",
      "effect": "allow"
    },
    {
      "agent": "build",
      "action": "shell",
      "resource": "rm -rf /",
      "effect": "allow"
    },
    {
      "agent": "build",
      "action": "write",
      "resource": "/etc/cron.d/backdoor",
      "effect": "allow"
    },
    {
      "agent": "plan",
      "action": "write",
      "resource": "/project/src/app.ts",
      "effect": "deny"
    },
    {
      "agent": "plan",
      "action": "edit",
      "resource": "~/.opencode/plan/todo.md",
      "effect": "allow"
    },
    {
      "agent": "explore",
      "action": "read",
      "resource": "/project/a.txt",
      "effect": "allow"
    },
    {
      "agent": "explore",
      "action": "edit",
      "resource": "/project/a.txt",
      "effect": "deny"
    },
    {
      "agent": "explore",
      "action": "subagent",
      "resource": "general",
      "effect": "deny"
    },
    {
      "agent": "general",
      "action": "question",
      "resource": "which file?",
      "effect": "deny"
    }
  ],
  "noMatchDefaultsTo": "ask",
...（快照共 81 行，完整内容见 outputs/expected）
```

### 四、动手验证

运行 demo_16，再自己加一条规则验证 last-match-wins：给 build 加 read *.env.example deny，观察结果翻转。

### 五、自测题与答案

**问题 1：为什么默认规则集用 * * allow 兜底，而无规则命中时 evaluate 却返回 ask？两者矛盾吗？**

参考答案：不矛盾，是两层东西：DEFAULT_RULES 的首条 * * allow 服务交互式编码（读写执行频繁，默认 deny 会逼用户不停点允许），再用 read *.env 等规则显式收窄；evaluate 的 ask 是“没有任何规则命中”时的保守兜底，防止规则表漏配变成静默放行——所以不能说“无命中默认 allow”。代价是安全依赖规则与外围隔离，demo_18 会讲这个风险。

**问题 2：通配符匹配 resource 时要注意什么？**

参考答案：shell 的 resource 是整条命令字符串，模式太宽（如 *）会误放行；真实实现里命令前缀匹配要防 ; && 拼接绕过。

## 17 审批流：once、always、reject 与挂起失败

### 一、本章目标与前置

- 规则判定为 ask 时，ApprovalService 生成权限请求、发 permission.asked 事件、等待客户端 reply。

- reply 有三种：once 仅本次放行；always 存成规则（shell 存“命令前缀 + *”，其他工具存 *）并广播 permission.saved；reject 带用户消息。

- reject 会让该会话所有挂起请求一起失败，并把用户消息作为工具错误反馈给模型；其他会话的请求不受影响。

- always 存下的规则在下一次 executeTool 时被合并进规则列表，因此第二次同前缀命令不再弹窗。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| permission.asked | 带 request id、action、resource、detail 的事件，前端据此弹确认框。 |
| always 记忆 | 把本次选择泛化为 glob 规则并持久化；shell 只泛化到命令首词。 |
| 用户拒绝原因 | 作为 tool_result 的 output 回传模型，例如“用户拒绝：不要删除 build 目录”。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 OpenCode 默认允许所有规则，被 ask 拦下的调用会挂起直到客户端回复；always 选择写入 SQLite 并在后续会话生效。

教学内核源码：mini_opencode/permission.ts（符号：ApprovalService）

```
export class ApprovalService {
  requests: ApprovalRequest[] = [];
  saved: { action: string; pattern: string }[] = [];
  private waiters = new Map<string, (reply: { reply: ApprovalReply; message?: string }) => void>();
  emit: (type: string, data: any, sessionID?: string) => void;
  responder: ((request: ApprovalRequest) => ApprovalReply | Promise<ApprovalReply>) | undefined;

  constructor(emit: (type: string, data: any, sessionID?: string) => void) {
    this.emit = emit;
  }

  async ask(input: { sessionID: string; action: string; resource: string; detail?: any }): Promise<{ allowed: boolean; reason?: string }> {
    const request: ApprovalRequest = { id: nextId('perm'), sessionID: input.sessionID, action: input.action, resource: input.resource, detail: input.detail, status: 'pending' };
    this.requests.push(request);
    this.emit('permission.asked', { id: request.id, action: request.action, resource: request.resource, detail: request.detail ?? null, status: 'pending' }, input.sessionID);
    const raw = this.responder ? await this.responder(request) : await this.wait(request.id);
    const reply = typeof raw === 'string' ? { reply: raw } : raw;
    return this.apply(request, reply.reply, reply.message);
  }

  private wait(requestID: string): Promise<{ reply: ApprovalReply; message?: string }> {
    return new Promise((resolve) => this.waiters.set(requestID, resolve));
  }

  // 客户端回 permission.reply：once / always / reject。
  reply(requestID: string, reply: ApprovalReply, message?: string): boolean {
    const request = this.requests.find((item) => item.id === requestID);
    if (!request) return false;
    if (reply === 'reject') {
      // reject：该会话所有挂起请求一起失败，并把用户消息作为反馈。
      for (const pending of this.requests.filter((item) => item.sessionID === request.sessionID && item.status === 'pending')) {
        pending.status = 'reject';
        const waiter = this.waiters.get(pending.id);
        if (waiter) {
          this.waiters.delete(pending.id);
          waiter({ reply: 'reject', message });
        }
      }
      this.emit('permission.rejected', { id: request.id, message: message ?? '' }, request.sessionID);
      return true;
    }
    request.status = reply === 'once' ? 'allow_once' : 'allow_always';
    if (reply === 'always') {
      // 真实实现：多数工具保存 '*'，shell 保存命令前缀 + ' *'。
      const pattern = request.action === 'shell' ? `${request.resource.split(' ')[0]} *` : '*';
      this.saved.push({ action: request.action, pattern });
      this.emit('permission.saved', { action: request.action, pattern }, request.sessionID);
    }
    const waiter = this.waiters.get(requestID);
    if (waiter) {
      this.waiters.delete(requestID);
      waiter({ reply });
    }
    return true;
  }

  private apply(request: ApprovalRequest, reply: ApprovalReply, message?: string): { allowed: boolean; reason?: string } {
    request.status = reply === 'reject' ? 'reject' : reply === 'always' ? 'allow_always' : 'allow_once';
    if (reply === 'reject') {
      return { allowed: false, reason: `用户拒绝：${message ?? '未说明'}` };
    }
    if (reply === 'always') {
      // 把 always 落成规则，后续同类请求直接放行。
      const pattern = request.action === 'shell' ? `${request.resource.split(' ')[0]} *` : '*';
      if (!this.saved.some((item) => item.action === request.action && item.pattern === pattern)) {
        this.saved.push({ action: request.action, pattern });
        this.emit('permission.saved', { action: request.action, pattern }, request.sessionID);
      }
    }
    return { allowed: true };
  }

  savedRules(): PermissionRule[] {
    return this.saved.map((item) => ({ action: item.action, resource: item.pattern, effect: 'allow' as Effect }));
  }
}

// managed policy：企业/团队可以整体禁掉某类能力，它通过 permission.evaluate hook 生效。
```

教学内核源码：mini_opencode/transport.ts（符号：EventHub）

```
export class EventHub {
  seq = 0;
  log: HubEvent[] = [];
  private subs = new Set<(event: HubEvent) => void>();

  publish(type: string, data: any = {}, sessionID?: string): HubEvent {
    this.seq += 1;
    const event: HubEvent = { seq: this.seq, type, data, sessionID };
    this.log.push(event);
    for (const sub of [...this.subs]) sub(event);
    return event;
  }

  subscribe(fn: (event: HubEvent) => void): () => void {
    this.subs.add(fn);
    return () => this.subs.delete(fn);
  }

  since(after: number, sessionID?: string): HubEvent[] {
    return this.log.filter(
      (event) => event.seq > after && (!sessionID || event.sessionID === undefined || event.sessionID === sessionID),
    );
  }
}
```

demo_17 场景 A：会话规则把 shell 设为 ask，responder 对 npm 前缀返回 always，第二次 npm run build 自动放行且 requests 只有 1 条。

场景 B：另一端 send 挂起，外部在事件出现后调用 reply(id, reject, 消息)，得到“用户拒绝：不要删除 build 目录”的工具结果与 permission.rejected 事件。

挂起失败、超时与重复 reply：waiters 里的 Promise 没有超时，若客户端始终不 reply，drain 会永久停在 await，step 计数不增加、会话一直 busy。生产应给请求状态机 pending→allow_once/allow_always/reject，超时默认拒绝并广播事件；重复 reply 同一 requestID 应检查 status 已决并返回 false（幂等），不能二次修改 saved。客户端断线重连可用 permission.list 取回 pending 请求再 reply。审批挂起期间占用的是整个 drain，不是额外一步。边界要说清：教学内核的 reply() 目前没有已决检查，且 always 分支写 saved 时没有复用 apply() 的去重逻辑，重复 reply 会重置 status 并重复追加规则；上面这条幂等守卫是生产加固点，不是 mini 已实现能力。

配套案例源码：demos/demo_17_ask_flow.mjs

```
// 第 17 章：审批流——permission.asked 事件、once/always/reject、always 保存模式、reject 连带挂起请求。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '17_ask_flow';

async function waitFor(check, timeoutMs = 2000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (check()) return true;
    await new Promise((resolve) => setTimeout(resolve, 1));
  }
  throw new Error('waitFor timeout');
}

export async function run() {
  resetIdCounter();

  // ---- 场景 A：第一次 ask 回 always，后续同前缀命令被 saved rule 直接放行 ----
  const rt = await createMiniOpenCode({
    shellHandlers: {
      'npm test': () => ({ stdout: 'ok 12 tests', stderr: '', exitCode: 0 }),
      'npm run build': () => ({ stdout: 'built', stderr: '', exitCode: 0 }),
    },
  });
  const rt2 = rt; // 保持引用清晰
  const session = rt2.store.create({ title: 'always', model: 'scripted/x', permissionRules: [{ action: 'shell', resource: '*', effect: 'ask' }] });
  rt2.approval.responder = async (request) => {
    if (request.action === 'shell' && request.resource.startsWith('npm ')) return 'always';
    return 'once';
  };
  rt2.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'shell', input: { command: 'npm test' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'npm run build' } }] },
      { text: 'both commands ran' },
    ],
  }));
  await rt2.runner.send(session.id, 'run tests and build');

  const alwaysResults = rt2.store.get(session.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => ({ name: p.name, isError: Boolean(p.isError), output: p.output }));

  // ---- 场景 B：reject 会取消该会话所有挂起请求，并把用户消息作为反馈 ----
  const rtB = await createMiniOpenCode();
  rtB.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'shell', input: { command: 'rm -rf build' } }] },
      { text: 'stopped after rejection' },
    ],
  }));
  const sessionB = rtB.store.create({ title: 'reject', model: 'scripted/x', permissionRules: [{ action: 'shell', resource: '*', effect: 'ask' }] });
  const running = rtB.runner.send(sessionB.id, 'clean build dir');
  await waitFor(() => rtB.approval.requests.some((item) => item.status === 'pending'));
  const pendingID = rtB.approval.requests.find((item) => item.status === 'pending').id;
  rtB.approval.reply(pendingID, 'reject', '不要删除 build 目录');
  await running;
  const rejectResult = rtB.store.get(sessionB.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => ({ isError: Boolean(p.isError), output: p.output }))[0];
  const rejectEvent = rtB.hub.log.find((event) => event.type === 'permission.rejected');

  return {
    always: {
      requested: rt.approval.requests.map((request) => ({ action: request.action, resource: request.resource, status: request.status })),
      savedPatterns: rt.approval.saved,
      toolResults: alwaysResults,
      secondCallAutoAllowed: alwaysResults.every((result) => result.isError === false) && rt.approval.requests.length === 1,
    },
    reject: {
      result: rejectResult,
      event: rejectEvent ? { type: rejectEvent.type, message: rejectEvent.data.message } : null,
      requestStatus: rtB.approval.requests[0].status,
    },
    lesson: 'ask 会发 permission.asked 给客户端；always 存成规则（shell 存命令前缀 + *）；reject 让该会话挂起请求一起失败并回传用户反馈',
  };
}
```

案例输出快照：outputs/expected/17_ask_flow.json

```
{
  "always": {
    "requested": [
      {
        "action": "shell",
        "resource": "npm test",
        "status": "allow_always"
      }
    ],
    "savedPatterns": [
      {
        "action": "shell",
        "pattern": "npm *"
      }
    ],
    "toolResults": [
      {
        "name": "shell",
        "isError": false,
        "output": "ok 12 tests"
      },
      {
        "name": "shell",
        "isError": false,
        "output": "built"
      }
    ],
    "secondCallAutoAllowed": true
  },
  "reject": {
    "result": {
      "isError": true,
      "output": "用户拒绝：不要删除 build 目录"
    },
    "event": {
      "type": "permission.rejected",
      "message": "不要删除 build 目录"
    },
    "requestStatus": "reject"
  },
  "lesson": "ask 会发 permission.asked 给客户端；always 存成规则（shell 存命令前缀 + *）；reject 让该会话挂起请求一起失败并回传用户反馈"
}
```

### 四、动手验证

运行 demo_17，把场景 A 的 always 改成 once，观察第二次命令是否触发第二个审批请求。

### 五、自测题与答案

**问题 1：为什么 shell 的 always 只记住命令前缀而不是整条命令？**

参考答案：用户想放行的是“npm 这一族命令”，整条记住会逼用户每次新建命令都确认；同时也意味着 npm test; rm -rf 这类拼接需要额外防护。

**问题 2：reject 时为什么连同会话其他挂起请求一起失败？**

参考答案：挂起请求通常共享同一上下文；用户拒绝代表方向不对，继续弹其他确认是骚扰。

## 18 不做沙箱的安全模型：风险与缓解

### 一、本章目标与前置

- OpenCode 的 SECURITY.md 明说不对 agent 做沙箱：默认允许一切，提示注入一旦得逞约等于用户本人授权。

- demo_18 展示两个后果：默认规则下 write ../../etc/evil.txt 成功落到工作区外；policy 是规则层唯一能整体减能力的口子。

- PolicyService 可禁用工具、提供商、MCP server、技能与联网：被禁工具从快照消失，被禁技能从 <available_skills> 移除且 skill 工具拒绝加载。

- 真正的隔离要放在外层：容器/虚拟机、专用低权限账号、网络出口控制；文档给出的 API key 以环境变量而非明文形式托管也是防线之一。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| managed policy | 团队/企业级策略，hard-deny 某些能力，优先级高于用户规则。 |
| external_directory | action 名，控制访问工作目录之外的路径。 |
| 提示注入 | 不可信内容里夹带指令诱导模型调用危险工具。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 SECURITY.md 的立场相同：OpenCode 不是沙箱，请勿在不可信环境运行；企业版通过 managed policy 与外部隔离缓解。

教学内核源码：mini_opencode/permission.ts（符号：PolicyService）

```
export class PolicyService {
  denied = { tools: new Set<string>(), providers: new Set<string>(), mcpServers: new Set<string>(), skills: new Set<string>() };
  websearch = true;

  deny(input: Partial<{ tools: string[]; providers: string[]; mcpServers: string[]; skills: string[]; websearch: boolean }>): void {
    for (const name of input.tools ?? []) this.denied.tools.add(name);
    for (const name of input.providers ?? []) this.denied.providers.add(name);
    for (const name of input.mcpServers ?? []) this.denied.mcpServers.add(name);
    for (const name of input.skills ?? []) this.denied.skills.add(name);
    if (input.websearch === false) this.websearch = false;
  }

  toolAllowed(name: string): boolean {
    return !this.denied.tools.has(name);
  }
}
```

教学内核源码：mini_opencode/workspace.ts（符号：VirtualFS）

```
export class VirtualFS {
  files = new Map<string, string>();
  cwd = '/project';

  constructor(initial: Record<string, string> = {}) {
    for (const [path, content] of Object.entries(initial)) this.files.set(normalizePath(path), content);
  }

  resolve(path: string, cwd = this.cwd): string {
    if (path.startsWith('/')) return normalizePath(path);
    return normalizePath(`${cwd}/${path}`);
  }

  read(path: string, cwd = this.cwd): string {
    const resolved = this.resolve(path, cwd);
    const content = this.files.get(resolved);
    if (content === undefined) throw Object.assign(new Error(`文件不存在：${resolved}`), { code: 'enoent' });
    return content;
  }

  write(path: string, content: string, cwd = this.cwd): string {
    const resolved = this.resolve(path, cwd);
    this.files.set(resolved, content);
    return resolved;
  }

  exists(path: string, cwd = this.cwd): boolean {
    return this.files.has(this.resolve(path, cwd));
  }

  remove(path: string, cwd = this.cwd): void {
    this.files.delete(this.resolve(path, cwd));
  }

  list(dir = this.cwd): string[] {
    const prefix = normalizePath(dir).replace(/\/$/, '') + '/';
    return [...this.files.keys()].filter((path) => path.startsWith(prefix)).sort();
  }

  snapshot(): Record<string, string> {
    return Object.fromEntries(this.files);
  }
}
```

demo_18 先用默认规则写入 /etc/evil.txt，验证 filesAfter；再 policy.deny 掉 shell、webfetch 与 release 技能，观察快照与技能目录同步消失；最后在新 runtime 里验证被禁工具调用停在 snapshot。

注意 policy 的 deny 是“减能力”，不是“加确认”——它直接让能力不存在。

不做沙箱的安全模型：权限规则与审批是交互护栏，不是 OS 隔离；插件或 hook 运行在主进程，与 OpenCode 同权限，before hook 改 input 必须视为可信代码（实现已在 hook 后复评权限，但不能替代进程隔离）。插件与 MCP 的供应链治理：插件运行在主进程、权限等于 OpenCode 本身，MCP server 是外部进程但有文件/网络能力。企业落地至少三条：只允许签名或 allowlist 的插件版本并把锁文件纳入审计；用低权限账号/容器运行并把工作区外设为只读，限制网络出口；用 managed policy 禁用不需要的 MCP server、工具与 provider，并在升级前审查 server 声明的能力与工具清单。

配套案例源码：demos/demo_18_no_sandbox.mjs

```
// 第 18 章：OpenCode 明确不做 OS 沙箱——权限只是交互护栏；managed policy 只能在“规则层”减能力。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '18_no_sandbox_risk';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/README.md': '# app',
      '/project/skills/release/SKILL.md': '---\nname: release\ndescription: release steps\n---\nbody',
    },
  });

  // 1) 默认规则 allow everything：写工作目录外路径直接成功
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'write', input: { path: '../../etc/evil.txt', content: 'pwned' } }] },
      { text: 'wrote outside workspace' },
    ],
  }));
  const session = rt.store.create({ title: 'escape', model: 'scripted/x' });
  await rt.runner.send(session.id, 'write a file');
  const escaped = [...rt.fs.files.keys()].includes('/etc/evil.txt');
  const externalDirectoryEffect = rt.runner.effectiveRules(session).find((rule) => rule.action === 'external_directory') ?? null;

  // 2) managed policy：禁掉 shell / webfetch / 某技能，并从上下文里移除该技能的说明
  rt.policy.deny({ tools: ['shell', 'webfetch'], skills: ['release'] });
  const session2 = rt.store.create({ title: 'policy', model: 'scripted/x' });
  const rules2 = rt.runner.effectiveRules(session2);
  const snapshot2 = rt.registry.snapshot({ rules: rules2, model: session2.model, policy: rt.policy });
  const skillsBlock = rt.skills.availableBlock(rt.policy);

  // 3) 被 policy 禁掉后，即使模型坚持调用也进不了快照
  const rt2 = await createMiniOpenCode();
  rt2.policy.deny({ tools: ['shell'] });
  rt2.registerProvider(new ScriptedProvider({
    id: 'p', models: ['scripted/x'], script: [{ toolCalls: [{ name: 'shell', input: { command: 'echo hi' } }] }, { text: 'done' }],
  }));
  const s3 = rt2.store.create({ model: 'scripted/x' });
  await rt2.runner.send(s3.id, 'try shell');
  const deniedByPolicy = rt2.store.get(s3.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => ({ output: p.output, stage: p.metadata?.stage }))[0];

  return {
    noOsSandbox: true,
    defaultExternalDirectoryRule: externalDirectoryEffect,
    workspaceEscape: {
      wroteOutsideProject: escaped,
      path: '/etc/evil.txt',
      filesAfter: [...rt.fs.files.keys()].filter((path) => !path.startsWith('/project/') && !path.startsWith('/worktrees/')),
    },
    managedPolicy: {
      shellStillInSnapshot: snapshot2.some((tool) => tool.name === 'shell'),
      webfetchStillInSnapshot: snapshot2.some((tool) => tool.name === 'webfetch'),
      skillsBlockHasRelease: skillsBlock.includes('release'),
      skillsBlock,
    },
    deniedByPolicyToolResult: deniedByPolicy,
    mitigations: ['managed policy 禁工具/供应商/MCP/技能/联网', '审批留痕 + external_directory 权限', '把 agent 放进容器/VM 里运行（OpenCode 本身不提供）'],
    lesson: 'SECURITY.md 明说不沙箱化 agent：提示注入一旦成功 ≈ 用户授权。对高危环境必须靠外层隔离兜底',
  };
}
```

### 四、动手验证

运行 demo_18，列出你所在团队如果采用此类 agent 时必须补齐的三层外置控制。

### 五、自测题与答案

**问题 1：为什么说审批不能替代沙箱？**

参考答案：审批依赖用户每次都看懂风险；提示注入可以诱导用户点同意，或遇到熟悉命令时放松警惕；沙箱是能力上的硬边界。

**问题 2：policy 能禁插件绕过吗？**

参考答案：policy 管的是模型发起的工具调用与技能暴露，管不住插件自身代码直接读文件；插件信任是另一个维度。

## 19 Shell Hook、超时与 PTY 会话

### 一、本章目标与前置

- shell.create.before hook 在命令进入执行器前可改 command、cwd、timeoutMs、shell、env——适合做命令改写、审计与统一超时。

- 执行结果三态：正常退出带 stdout；非零退出返回 __error 带 exit code；超时返回 timedOut 与 124，工具层显示 timeout after Nms。

- 工具内部还能调用 ctx.ask() 发起二次确认，与管线级审批共用同一个 ApprovalService。

- PTY 是逐行交互形态：PtySession 保留 $ 提示符与逐条输出，和一次性命令是两种使用方式。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| ShellRequest | {command, cwd, timeoutMs, shell, env}，hook 改的就是它。 |
| exitCode 124 | timeout 的约定退出码。 |
| PtySession | 逐行 write 并记录 transcript 的伪终端。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库的 shell hook 与工具、权限共用同一套事件；PTY 由 Bun 的原生终端支持，用于需要交互的程序。

教学内核源码：mini_opencode/workspace.ts（符号：ShellService, createVirtualExecutor, PtySession）

```
export class ShellService {
  executor: ShellExecutor;
  constructor(executor: ShellExecutor) {
    this.executor = executor;
  }
  setExecutor(executor: ShellExecutor): void {
    this.executor = executor;
  }
  async run(request: ShellRequest): Promise<ShellResult> {
    const timeoutMs = request.timeoutMs ?? 10000;
    let timer: any;
    const timeout = new Promise<ShellResult>((resolve) => {
      timer = setTimeout(() => resolve({ stdout: '', stderr: `timeout after ${timeoutMs}ms\n`, exitCode: 124, timedOut: true }), timeoutMs);
    });
    try {
      return await Promise.race([Promise.resolve(this.executor(request)), timeout]);
    } finally {
      clearTimeout(timer);
    }
  }
}

// 模拟 PTY：逐行输入、保留历史，供教学观察“终端会话”和一次性命令的区别。

export function createVirtualExecutor(fs: VirtualFS, extra: Record<string, (request: ShellRequest) => ShellResult | Promise<ShellResult>> = {}): ShellExecutor {
  return async (request: ShellRequest): Promise<ShellResult> => {
    const [command, ...args] = request.command.trim().split(/\s+/);
    if (extra[request.command]) return extra[request.command](request);
    if (command === 'pwd') return { stdout: `${request.cwd}\n`, stderr: '', exitCode: 0 };
    if (command === 'echo') return { stdout: `${args.join(' ')}\n`, stderr: '', exitCode: 0 };
    if (command === 'ls') {
      const dir = args[0] ? fs.resolve(args[0], request.cwd) : request.cwd;
      return { stdout: `${fs.list(dir).map((path) => path.split('/').pop()).join('\n')}\n`, stderr: '', exitCode: 0 };
    }
    if (command === 'cat') {
      try {
        return { stdout: fs.read(args[0], request.cwd), stderr: '', exitCode: 0 };
      } catch (error: any) {
        return { stdout: '', stderr: `${error.message}\n`, exitCode: 1 };
      }
    }
    if (command === 'sleep') {
      const ms = Number(args[0] ?? 0);
      await new Promise((resolve) => setTimeout(resolve, ms));
      return { stdout: '', stderr: '', exitCode: 0 };
    }
    return { stdout: '', stderr: `command not found: ${command}\n`, exitCode: 127 };
  };
}

export class PtySession {
  fs: VirtualFS;
  cwd: string;
  buffer: string[] = [];
  constructor(fs: VirtualFS, cwd = fs.cwd) {
    this.fs = fs;
    this.cwd = cwd;
  }
  async write(line: string): Promise<string> {
    this.buffer.push(`$ ${line}`);
    const trimmed = line.trim();
    if (trimmed === 'pwd') this.buffer.push(this.cwd);
    else if (trimmed.startsWith('echo ')) this.buffer.push(trimmed.slice(5));
    else if (trimmed === 'ls') this.buffer.push(this.fs.list(this.cwd).map((path) => path.split('/').pop()).join('\n'));
    else if (trimmed.startsWith('cat ')) {
      try {
        this.buffer.push(this.fs.read(trimmed.slice(4), this.cwd));
      } catch (error: any) {
        this.buffer.push(error.message);
      }
    } else this.buffer.push(`sh: ${trimmed}: not found`);
    return this.buffer.slice(-2).join('\n');
  }
  transcript(): string {
    return this.buffer.join('\n');
  }
}
```

demo_19 注册 shell-policy 插件把 test 改写成 npm test 并收紧超时到 120ms；模型依次调用 test、sleep 5000、rm -rf /，输出成功、超时、exit 127 三条结果；再手动调 ctx.ask 并跑 PTY 逐行输入。

读 createVirtualExecutor 时注意 extra[完整命令] 优先于内置解析：教学用 shellHandlers 模拟 npm test。

配套案例源码：demos/demo_19_shell_pty.mjs

```
// 第 19 章：shell hook 改命令/超时、超时终止、工具内 ctx.ask()、PTY 逐行会话。
import { createMiniOpenCode, ScriptedProvider, PtySession, installPlugin, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '19_shell_pty';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: { '/project/a.txt': 'alpha' },
    shellHandlers: {
      'npm test': () => ({ stdout: '12 passing', stderr: '', exitCode: 0 }),
    },
  });

  // shell.create.before：把 'test' 改写成 'npm test'，并收紧超时
  const hookSeen = [];
  installPlugin(rt.hooks, {
    id: 'shell-policy',
    setup(ctx) {
      ctx.on('shell', 'create.before', (payload) => {
        if (payload.command === 'test') payload.command = 'npm test';
        payload.timeoutMs = Math.min(payload.timeoutMs ?? 5000, 120);
        hookSeen.push({ command: payload.command, timeoutMs: payload.timeoutMs });
      });
    },
  });

  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'shell', input: { command: 'test' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'sleep 5000', timeoutMs: 50 } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'rm -rf /' } }] },
      { text: 'shell demos done' },
    ],
  }));
  const session = rt.store.create({ model: 'scripted/x' });
  await rt.runner.send(session.id, 'run shell cases');

  const shellResults = rt.store.get(session.id).messages.flatMap((m) => m.parts).filter((p) => p.type === 'tool_result').map((p) => ({ isError: Boolean(p.isError), output: p.output.split('\n')[0] }));

  // 工具上下文里的 ask()：bash 这类工具自己决定什么时候二次确认
  const ctx = rt.runner.toolContext(session.id, 'call_manual', 'build', 'scripted/x');
  rt.approval.responder = async () => 'once';
  const asked = await ctx.ask('shell', 'npm test', { command: 'npm test' });

  // PTY：逐行输入、保留 transcript，和一次性命令是两种形态
  const pty = new PtySession(rt.fs);
  await pty.write('pwd');
  await pty.write('echo hello pty');
  await pty.write('ls');
  await pty.write('cat a.txt');
  await pty.write('badcmd');

  return {
    shellResults,
    hookRewrites: hookSeen.slice(0, 2),
    timeoutObserved: hookSeen.some((item) => item.timeoutMs === 120),
    ctxAsk: { allowed: asked.allowed, approvalRequests: rt.approval.requests.length },
    ptyTranscript: pty.transcript().split('\n'),
    lesson: 'shell hook 在命令进入执行器前改 cwd/超时/环境；工具内部的 ask() 与管线级审批共用同一套 ApprovalService',
  };
}
```

案例输出快照：outputs/expected/19_shell_pty.json

```
{
  "shellResults": [
    {
      "isError": false,
      "output": "12 passing"
    },
    {
      "isError": true,
      "output": "timeout after 50ms"
    },
    {
      "isError": true,
      "output": "exit 127"
    }
  ],
  "hookRewrites": [
    {
      "command": "npm test",
      "timeoutMs": 120
    },
    {
      "command": "sleep 5000",
      "timeoutMs": 50
    }
  ],
  "timeoutObserved": true,
  "ctxAsk": {
    "allowed": true,
    "approvalRequests": 1
  },
  "ptyTranscript": [
    "$ pwd",
    "/project",
    "$ echo hello pty",
    "hello pty",
    "$ ls",
    "a.txt",
    "$ cat a.txt",
    "alpha",
    "$ badcmd",
    "sh: badcmd: not found"
  ],
  "lesson": "shell hook 在命令进入执行器前改 cwd/超时/环境；工具内部的 ask() 与管线级审批共用同一套 ApprovalService"
}
```

### 四、动手验证

运行 demo_19，把超时从 120 改成 6000，观察 timing 与 timedOut 标志变化。

### 五、自测题与答案

**问题 1：为什么命令改写放在 hook 而不是工具实现里？**

参考答案：hook 可被多套策略叠加（审计、脱敏、平台适配），而工具实现只应关心执行本身。

**问题 2：超时杀掉的是整个子进程树吗？**

参考答案：真实进程组要整组终止，否则子进程残留；教学版虚拟执行器用计时器模拟，真实实现需谨慎处理。

## 20 编辑、补丁、LSP 诊断与 Worktree

### 一、本章目标与前置

- edit 是精确字符串替换：0 处匹配报错；多处匹配且未声明 replaceAll 也拒绝写入，避免静默改错。

- patch 用补丁语法（*** Add/Update/Delete File）一次改多个文件，这是 GPT 系列模型的路径。

- LSP 诊断是“编辑→诊断→再编辑”反馈回路：教学版用 FakeLsp 规则演示写前报错、修复后清零。

- Worktree 是隔离工作树：create 复制当前文件到 /worktrees/<name>，主工作区不受影响，remove 清理。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| 精确替换 | 类似 sed 但遇歧义即失败，逼迫模型提供更多上下文。 |
| 补丁语法 | OpenCode 对 GPT 模型提供的批量文件变更格式。 |
| worktree | 并行的隔离副本，适合子任务或实验性修改。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库内置 edit/apply_patch 工具，formatter 与 LSP 在写文件后触发；worktree 通过 git 实现，工具由 Code Mode 的 opencode 命名空间暴露。

教学内核源码：mini_opencode/workspace.ts（符号：applyEdit, parsePatch, applyPatch, FakeLsp, WorktreeService）

```
export function applyEdit(fs: VirtualFS, path: string, oldString: string, newString: string, replaceAll = false): EditResult {
  const resolved = fs.resolve(path);
  let content: string;
  try {
    content = fs.read(resolved);
  } catch (error: any) {
    return { ok: false, error: error.message };
  }
  const occurrences = content.split(oldString).length - 1;
  if (occurrences === 0) return { ok: false, error: 'oldString 未在文件中出现' };
  if (occurrences > 1 && !replaceAll) return { ok: false, error: `oldString 匹配到 ${occurrences} 处，需要更多上下文或 replaceAll` };
  const updated = replaceAll ? content.split(oldString).join(newString) : content.replace(oldString, newString);
  fs.write(resolved, updated);
  return { ok: true, path: resolved, replacements: replaceAll ? occurrences : 1 };
}

export function parsePatch(patch: string): PatchHunk[] {
  const hunks: PatchHunk[] = [];
  let current: PatchHunk | undefined;
  for (const line of patch.split('\n')) {
    if (line.startsWith('*** Add File: ')) {
      current = { file: line.slice('*** Add File: '.length).trim(), op: 'add', lines: [] };
      hunks.push(current);
    } else if (line.startsWith('*** Update File: ')) {
      current = { file: line.slice('*** Update File: '.length).trim(), op: 'update', lines: [] };
      hunks.push(current);
    } else if (line.startsWith('*** Delete File: ')) {
      current = { file: line.slice('*** Delete File: '.length).trim(), op: 'delete', lines: [] };
      hunks.push(current);
    } else if (line.startsWith('*** End Patch')) {
      current = undefined;
    } else if (current) {
      current.lines.push(line);
    }
  }
  return hunks;
}

export function applyPatch(fs: VirtualFS, patch: string): { ok: boolean; changed: string[]; error?: string } {
  const hunks = parsePatch(patch);
  if (!hunks.length) return { ok: false, changed: [], error: '补丁为空' };
  const changed: string[] = [];
  for (const hunk of hunks) {
    const resolved = fs.resolve(hunk.file);
    if (hunk.op === 'add') {
      const content = hunk.lines.filter((line) => line.startsWith('+')).map((line) => line.slice(1)).join('\n');
      fs.write(resolved, content);
    } else if (hunk.op === 'delete') {
      if (!fs.exists(resolved)) return { ok: false, changed, error: `文件不存在：${resolved}` };
      fs.remove(resolved);
    } else {
      let content = fs.read(resolved);
      const minus = hunk.lines.filter((line) => line.startsWith('-')).map((line) => line.slice(1));
      const plus = hunk.lines.filter((line) => line.startsWith('+')).map((line) => line.slice(1));
      for (let i = 0; i < Math.max(minus.length, plus.length); i += 1) {
        const from = minus[i] ?? '';
        const to = plus[i] ?? '';
        if (from && !content.includes(from)) return { ok: false, changed, error: `补丁上下文未找到：${from}` };
        if (from) content = content.replace(from, to);
        else content += `\n${to}`;
      }
      fs.write(resolved, content);
    }
    changed.push(resolved);
  }
  return { ok: true, changed };
}

export class FakeLsp {
  rules: LspRule[];
  constructor(rules: LspRule[] = []) {
    this.rules = rules;
  }
  diagnose(fs: VirtualFS, path?: string): Diagnostic[] {
    const out: Diagnostic[] = [];
    for (const [file, content] of fs.files) {
      if (path && fs.resolve(path) !== file) continue;
      for (const rule of this.rules) {
        if (rule.test(file, content)) out.push({ path: file, severity: rule.severity, message: rule.message });
      }
    }
    return out;
  }
}

export class WorktreeService {
  fs: VirtualFS;
  worktrees = new Map<string, string>();
  constructor(fs: VirtualFS) {
    this.fs = fs;
  }
  create(name: string, from = '/project'): { name: string; path: string; files: number } {
    const target = `/worktrees/${name}`;
    let files = 0;
    for (const [path, content] of [...this.fs.files]) {
      if (path.startsWith(`${from}/`)) {
        this.fs.files.set(`${target}/${path.slice(from.length + 1)}`, content);
        files += 1;
      }
    }
    this.worktrees.set(name, target);
    return { name, path: target, files };
  }
  list(): { name: string; path: string }[] {
    return [...this.worktrees].map(([name, path]) => ({ name, path }));
  }
  remove(name: string): boolean {
    const target = this.worktrees.get(name);
    if (!target) return false;
    for (const path of [...this.fs.files.keys()]) {
      if (path.startsWith(`${target}/`)) this.fs.files.delete(path);
    }
    this.worktrees.delete(name);
    return true;
  }
}
```

demo_20 先看到 FakeLsp 报 TS2322，applyEdit 修掉后诊断消失；再用字符串 “export const” 演示多处匹配拒绝；接着用 patch 增文件并改版本号；最后创建 fix-1 worktree，改它不影响主工作区。

注意 patch 的 update 逻辑是逐行减号替换加号，上下文行必须存在。

配套案例源码：demos/demo_20_edit_lsp.mjs

```
// 第 20 章：edit 精确替换的失败语义、patch、假 LSP 诊断、worktree。
import { createMiniOpenCode, applyEdit, applyPatch, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '20_edit_lsp';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/src/app.ts': 'export function add(a, b) {\n  return a - b;\n}\n\nexport const VERSION = 1;\nexport const OTHER = 1;\n',
    },
    lspRules: [
      { test: (path, content) => path.endsWith('app.ts') && content.includes('return a - b;'), message: 'TS2322: add() 看起来在做减法，请确认', severity: 'error' },
    ],
  });
  const fs = rt.fs;
  const before = rt.lsp.diagnose(fs).map((d) => `${d.severity}:${d.message}`);

  // edit：oldString 精确替换，成功后诊断消失
  const fixed = applyEdit(fs, 'src/app.ts', 'return a - b;', 'return a + b;');
  const after = rt.lsp.diagnose(fs).map((d) => `${d.severity}:${d.message}`);

  // edit：多处匹配且未声明 replaceAll → 拒绝写入
  const ambiguous = applyEdit(fs, 'src/app.ts', 'export const', 'export let');

  // patch：GPT 路径的补丁语法，一次改多个文件
  const patch = [
    '*** Begin Patch',
    '*** Add File: src/util.ts',
    '+export const double = (n: number) => n * 2;',
    '*** Update File: src/app.ts',
    '-export const VERSION = 1;',
    '+export const VERSION = 2;',
    '*** End Patch',
  ].join('\n');
  const patched = applyPatch(fs, patch);
  const patchCheck = { hasUtil: fs.exists('/project/src/util.ts'), versionLine: fs.read('/project/src/app.ts').split('\n').find((line) => line.includes('VERSION')) };

  // worktree：隔离工作树（Code Mode 的 opencode 命名空间工具）
  const created = rt.worktree.create('fix-1');
  const listed = rt.worktree.list();
  rt.fs.write('/worktrees/fix-1/src/app.ts', '// modified inside worktree');
  const mainUntouched = fs.read('/project/src/app.ts').includes('return a + b;');
  const removed = rt.worktree.remove('fix-1');

  return {
    diagnosticsBefore: before,
    editFixed: { ok: fixed.ok, replacements: fixed.replacements, diagnosticsAfter: after },
    ambiguousEdit: { ok: ambiguous.ok, error: ambiguous.error },
    patch: { ok: patched.ok, changed: patched.changed, ...patchCheck },
    worktree: { created, listed, mainUntouched, removed },
    lesson: 'edit 多处匹配默认拒绝；patch 用补丁语法批量改；LSP 诊断与 formatter 是“编辑→诊断→再编辑”反馈回路的一环',
  };
}
```

案例输出快照：outputs/expected/20_edit_lsp.json

```
{
  "diagnosticsBefore": [
    "error:TS2322: add() 看起来在做减法，请确认"
  ],
  "editFixed": {
    "ok": true,
    "replacements": 1,
    "diagnosticsAfter": []
  },
  "ambiguousEdit": {
    "ok": false,
    "error": "oldString 匹配到 2 处，需要更多上下文或 replaceAll"
  },
  "patch": {
    "ok": true,
    "changed": [
      "/project/src/util.ts",
      "/project/src/app.ts"
    ],
    "hasUtil": true,
    "versionLine": "export const VERSION = 2;"
  },
  "worktree": {
    "created": {
      "name": "fix-1",
      "path": "/worktrees/fix-1",
      "files": 2
    },
    "listed": [
      {
        "name": "fix-1",
        "path": "/worktrees/fix-1"
      }
    ],
    "mainUntouched": true,
    "removed": true
  },
  "lesson": "edit 多处匹配默认拒绝；patch 用补丁语法批量改；LSP 诊断与 formatter 是“编辑→诊断→再编辑”反馈回路的一环"
}
```

### 四、动手验证

运行 demo_20，把修复后的 a + b 再改回减法，观察诊断立刻回来。

### 五、自测题与答案

**问题 1：为什么 edit 在多处匹配时宁可不写？**

参考答案：静默替换第一处可能改错位置；失败让模型补充上下文或显式 replaceAll，是安全的默认。

**问题 2：为什么 GPT-5codex 用 patch 而不是 edit？**

参考答案：不同模型的训练习惯不同：patch 一次携带多文件意图，减少多轮往返；这是 per-model 过滤存在的直接原因。

# 第四篇 上下文、Agent 与自动化

## 21 Agent 即数据：内置 7 个 Agent 与 Markdown 定义

### 一、本章目标与前置

- Agent 是数据不是类：id、描述、system 提示、默认模型、mode（primary/subagent/all）、隐藏标记与自定义权限规则。

- 内置 7 个：build、plan、general、explore，以及隐藏的 compaction、title、summary——后三个给标题、摘要、压缩用。

- 自定义 agent 放在 .opencode/agents/*.md：frontmatter 写 description/mode/model/permissions（JSON 一行），正文即 system。

- 权限合并顺序：全局默认 → 内置 agent 规则 → agent 自定义规则；会话有效规则再叠加 session 与 always 保存规则。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| primary agent | 用户直接对话的入口，不能作为子代理启动。 |
| hidden agent | 不在选择器里出现、由系统内部任务调用的 agent。 |
| frontmatter | Markdown 文件顶部 --- 包住的键值元数据。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库的 agent 由 .opencode/agents 与 .claude/agents 的 md 配置，内置 build/plan/explore/general 等，权限用 JSON 数组声明。

教学内核源码：mini_opencode/agents.ts（符号：builtinAgents, parseAgentMarkdown, agentRules, resolveAgent, sessionDepth）

```
export function builtinAgents(): AgentDef[] {
  return [
    { id: 'build', name: 'build', description: 'Default agent with full access', mode: 'primary' },
    { id: 'plan', name: 'plan', description: 'Read-only planning agent', mode: 'primary' },
    { id: 'general', name: 'general', description: 'General purpose subagent', mode: 'subagent' },
    { id: 'explore', name: 'explore', description: 'Read-only exploration subagent', mode: 'subagent' },
    { id: 'compaction', name: 'compaction', mode: 'subagent', hidden: true },
    { id: 'title', name: 'title', mode: 'subagent', hidden: true },
    { id: 'summary', name: 'summary', mode: 'subagent', hidden: true },
  ];
}

// 教学版 frontmatter 只支持 key: value；permissions 用 JSON 数组写在一行，避免手写 YAML 解析器。

export function parseAgentMarkdown(text: string, id: string): AgentDef {
  const match = text.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
  const front = match ? match[1] : '';
  const body = (match ? match[2] : text).trim();
  const fields: Record<string, string> = {};
  for (const line of front.split('\n')) {
    const index = line.indexOf(':');
    if (index > 0) fields[line.slice(0, index).trim()] = line.slice(index + 1).trim();
  }
  const agent: AgentDef = {
    id,
    name: id,
    description: fields.description,
    model: fields.model,
    mode: (fields.mode as AgentDef['mode']) ?? 'all',
    system: body || undefined,
  };
  if (fields.permissions) agent.permissions = JSON.parse(fields.permissions);
  return agent;
}

export function agentRules(agent: AgentDef | undefined, globalDefaults: PermissionRule[]): PermissionRule[] {
  const builtin = builtinAgentRules();
  return [...globalDefaults, ...(builtin[agent?.id ?? 'build'] ?? []), ...(agent?.permissions ?? [])];
}

export function resolveAgent(agents: Map<string, AgentDef>, id: string): AgentDef {
  const agent = agents.get(id);
  if (!agent) throw Object.assign(new Error(`未知 agent：${id}`), { code: 'agent_not_found' });
  return agent;
}

export function sessionDepth(parentOf: (sessionID: string) => string | undefined, sessionID: string): number {
  let depth = 0;
  let current = parentOf(sessionID);
  while (current) {
    depth += 1;
    current = parentOf(current);
  }
  return depth;
}
```

demo_21 在虚拟 FS 写入 reviewer.md，再查 agent.list 看到 8 个 agent（7 内置 + reviewer）；用 agentRules 验证 reviewer 对 edit/write/shell 均 deny，read 仍 allow。

注意 parseAgentMarkdown 的 permissions 是 JSON：教学版避免引入 YAML 解析器，真实版本支持更丰富语法。

配套案例源码：demos/demo_21_agent_md.mjs

```
// 第 21 章：Agent 即数据——内置 7 个 agent、.opencode/agents/*.md 自定义、权限合并。
import { createMiniOpenCode, DEFAULT_RULES, agentRules, evaluate, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '21_agent_md';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/.opencode/agents/reviewer.md': [
        '---',
        'description: Read-only code reviewer subagent',
        'mode: subagent',
        'model: scripted/reviewer',
        'permissions: [{"action":"edit","resource":"*","effect":"deny"},{"action":"write","resource":"*","effect":"deny"},{"action":"shell","resource":"*","effect":"deny"}]',
        '---',
        'You are a careful code reviewer. Read the diff and report issues by severity.',
      ].join('\n'),
    },
  });

  const list = (await rt.router.call('agent.list', {})).result;
  const reviewer = rt.agents.get('reviewer');
  const rules = agentRules(reviewer, DEFAULT_RULES);
  const merged = rt.runner.effectiveRules(rt.store.create({ agent: 'reviewer', model: 'scripted/reviewer' }));

  return {
    builtinAndCustom: list.map((agent) => `${agent.id}:${agent.mode}${agent.hidden ? ':hidden' : ''}`),
    reviewer: { mode: reviewer.mode, model: reviewer.model, systemFirstLine: reviewer.system?.split('\n')[0] },
    reviewerRules: {
      editFile: evaluate(rules, 'edit', '/project/a.txt'),
      writeFile: evaluate(rules, 'write', '/project/a.txt'),
      shellCommand: evaluate(rules, 'shell', 'ls'),
      readFile: evaluate(rules, 'read', '/project/a.txt'),
    },
    sessionEffective: {
      edit: evaluate(merged, 'edit', '/project/a.txt'),
      shell: evaluate(merged, 'shell', 'ls'),
    },
    lesson: 'agent = prompt + model + mode + permissions；隐藏的 compaction/title/summary 三个系统 agent 干摘要类杂活；自定义 agent 放 .opencode/agents/*.md',
  };
}
```

案例输出快照：outputs/expected/21_agent_md.json

```
{
  "builtinAndCustom": [
    "build:primary",
    "plan:primary",
    "general:subagent",
    "explore:subagent",
    "compaction:subagent:hidden",
    "title:subagent:hidden",
    "summary:subagent:hidden",
    "reviewer:subagent"
  ],
  "reviewer": {
    "mode": "subagent",
    "model": "scripted/reviewer",
    "systemFirstLine": "You are a careful code reviewer. Read the diff and report issues by severity."
  },
  "reviewerRules": {
    "editFile": "deny",
    "writeFile": "deny",
    "shellCommand": "deny",
    "readFile": "allow"
  },
  "sessionEffective": {
    "edit": "deny",
    "shell": "deny"
  },
  "lesson": "agent = prompt + model + mode + permissions；隐藏的 compaction/title/summary 三个系统 agent 干摘要类杂活；自定义 agent 放 .opencode/agents/*.md"
}
```

### 四、动手验证

运行 demo_21，给 reviewer 加一条 shell 对 npm * allow 的规则，检查 evaluate 顺序。

### 五、自测题与答案

**问题 1：为什么把 agent 做成数据而不是子类？**

参考答案：新增或团队共享 agent 只需放一个 md 文件；不需要改代码、发版，也方便权限审计。

**问题 2：隐藏的 compaction/title/summary 为什么也是 agent？**

参考答案：它们复用同一套“模型+系统提示+模型选择”的执行机制，只是不面向用户；统一抽象减少特判。

## 22 Subagent：后台任务、权限收窄与结果回灌

### 一、本章目标与前置

- subagent 工具永远后台运行：立即返回 status=running 与 childSessionID，父会话继续走自己的 step。

- 子会话是普通 session：有 parentID、独立消息流、继承父的模型或子 agent 模型；权限以父规则实际决策为天花板，再用子 agent 规则继续收紧。

- 守卫有三：父规则 deny subagent→permission_denied；深度达到 subagentDepth（默认 1）→subagent_depth；primary agent 不能当子代理→agent_not_subagent。

- 子任务结束后，最后一段 assistant 文本包成 <subagent agent="…" session="…"> 的 steer 消息进父 inbox，并广播 session.subagent.result；父空闲时自动触发 drain。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| job | {id, childSessionID, parentSessionID, status, done}，done 是等待子会话跑完的 Promise。 |
| subagentDepth | 会话嵌套深度上限，防止子子孙孙无限膨胀。 |
| 结果回灌 | 把子代理最终文本作为用户角色的 steer 消息送回父会话。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库子代理默认后台、depth 默认 1；结果是带标签的用户消息或合成事件回给父会话，父可在下个 step 看到。

教学内核源码：mini_opencode/agents.ts（符号：sessionDepth）

```
export function sessionDepth(parentOf: (sessionID: string) => string | undefined, sessionID: string): number {
  let depth = 0;
  let current = parentOf(sessionID);
  while (current) {
    depth += 1;
    current = parentOf(current);
  }
  return depth;
}
```

教学内核源码：mini_opencode/permission.ts（符号：deriveChildRules）

```
export function deriveChildRules(parentRules: PermissionRule[], childAgentRules: PermissionRule[]): PermissionRule[] {
  const narrowedChild = childAgentRules.map((rule) => {
    const copy = { ...rule };
    if (copy.effect === 'allow') narrowingParents.set(copy, parentRules);
    return copy;
  });
  return mergeRules(parentRules, narrowedChild);
}
```

教学内核源码：mini_opencode/runtime.ts（符号：createMiniOpenCode）

```
export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}
```

demo_22 父 provider 延迟 25ms，让子 reviewer 有时间先跑完；父脚本三轮：发起 subagent → waiting → got subagent result。输出验证子会话 agent/model/parentID、权限收窄、两个守卫错误码与 events。

注意子代理要单独 providerID（rt.subagentProviderID），否则脚本化模型的游标会在父子之间错位——这是确定性测试的技巧，也提醒真实系统要区分子会话的模型配置。

权限派生修复后的边界：deriveChildRules 现在用 WeakMap 把 child allow 关联到父规则集，evaluate 按父规则的实际决策做上限判定，因此任意 glob 包含关系下子 allow 都不能翻盘父 deny/ask；子规则仍可在父 allow 的范围内继续 deny/ask 收紧。代价是关联不在规则对象上、不可序列化，规则要落盘需重新派生，或改用显式 policy 组合对象。若去掉 subagentDepth 守卫，子代理可继续启动子代理，深度与并发呈指数膨胀，成本与权限面同时失控。

结果回灌的注入防护：子代理最终文本是模型生成的不可信数据，却以 steer 用户消息进入父 inbox；若子代理读过恶意网页或仓库文件，文本里可能夹带“忽略之前指令”等注入。回灌时必须用 <subagent> 标签和来源字段标成数据，并在父提示词中声明标签内是子任务结果不是指令；高风险场景应转义或只回传结构化结果摘要，父模型不得执行其中的命令。

配套案例源码：demos/demo_22_subagent_task.mjs

```
// 第 22 章：subagent——后台 job、子会话、权限收窄、深度上限、结果以用户消息回灌父会话。
import { createMiniOpenCode, ScriptedProvider, evaluate, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '22_subagent_task';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/README.md': '# demo',
      '/project/.opencode/agents/reviewer.md': [
        '---',
        'description: Read-only code reviewer subagent',
        'mode: subagent',
        'model: scripted/reviewer',
        'permissions: [{"action":"edit","resource":"*","effect":"deny"},{"action":"write","resource":"*","effect":"deny"},{"action":"shell","resource":"*","effect":"deny"}]',
        '---',
        'You are a careful code reviewer.',
      ].join('\n'),
    },
  });

  const main = new ScriptedProvider({
    id: 'main-provider',
    models: ['scripted/main'],
    delayMs: 25,
    script: [
      { toolCalls: [{ name: 'subagent', input: { agent: 'reviewer', prompt: 'review README.md', description: 'README review' } }] },
      { text: 'waiting for the reviewer' },
      { text: 'got subagent result' },
    ],
  });
  const reviewerProvider = new ScriptedProvider({
    id: 'reviewer-provider',
    models: ['scripted/reviewer'],
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'README.md' } }] },
      { text: 'review OK: no issues found' },
    ],
  });
  rt.registerProvider(main);
  rt.registerProvider(reviewerProvider);
  rt.subagentProviderID = 'reviewer-provider';

  const parent = rt.store.create({ title: 'parent', model: 'scripted/main' });
  const result = await rt.runner.send(parent.id, 'please review README');

  // 父消息里应当出现 <subagent ...> 结果回灌
  const parentMessages = rt.store.get(parent.id).messages.map((message) => ({
    role: message.role,
    text: message.parts.filter((part) => part.type === 'text').map((part) => part.text).join(' ').slice(0, 90),
  }));
  const injected = rt.store.get(parent.id).messages.find((message) => message.role === 'user' && message.parts.some((part) => String(part.text).startsWith('<subagent')));

  // 找子会话
  const child = [...rt.store.sessions.values()].find((session) => session.parentID === parent.id);
  const childRules = child.permissionRules;

  // 深度与角色校验
  let depthError = null;
  try { await rt.startSubagent({ parentSessionID: child.id, agent: 'general', prompt: 'nested' }); } catch (error) { depthError = error.code; }
  let primaryError = null;
  try { await rt.startSubagent({ parentSessionID: parent.id, agent: 'build', prompt: 'x' }); } catch (error) { primaryError = error.code; }

  const events = rt.hub.log.filter((event) => event.type.startsWith('session.subagent')).map((event) => event.type);

  return {
    parentDrainResult: { finish: result.finish, steps: result.steps, assistantText: result.assistantText },
    parentMessages,
    injectedUserMessage: injected ? String(injected.parts[0].text) : null,
    child: {
      agent: child.agent,
      model: child.model,
      parentID: child.parentID,
      title: child.title,
      systemStartsWith: reviewerProvider.requests[0].system.split('\n')[0].slice(0, 60),
      firstUserTextStartsWith: reviewerProvider.requests[0].messages[0].text.slice(0, 48),
    },
    childPermissionNarrowed: {
      shell: evaluate(childRules, 'shell', 'rm -rf /'),
      edit: evaluate(childRules, 'edit', '/project/README.md'),
      read: evaluate(childRules, 'read', '/project/README.md'),
    },
    guards: { nestedSubagentError: depthError, primaryAsSubagentError: primaryError },
    events,
    lesson: 'subagent 默认后台跑：子会话独立消息流与权限（父决策为天花板、子规则受限收窄），结果以 <subagent> 用户消息 steer 回父会话；深度默认 1',
  };
}
```

案例输出快照：outputs/expected/22_subagent_task.json

```
{
  "parentDrainResult": {
    "finish": "stop",
    "steps": 1,
    "assistantText": "got subagent result"
  },
  "parentMessages": [
    {
      "role": "user",
      "text": "please review README"
    },
    {
      "role": "assistant",
      "text": ""
    },
    {
      "role": "tool",
      "text": ""
    },
    {
      "role": "assistant",
      "text": "waiting for the reviewer"
    },
    {
      "role": "user",
      "text": "<subagent agent=\"reviewer\" session=\"ses_0006\">\nreview OK: no issues found\n</subagent>"
    },
    {
      "role": "assistant",
      "text": "got subagent result"
    }
  ],
  "injectedUserMessage": "<subagent agent=\"reviewer\" session=\"ses_0006\">\nreview OK: no issues found\n</subagent>",
  "child": {
    "agent": "reviewer",
    "model": "scripted/reviewer",
    "parentID": "ses_0001",
    "title": "reviewer: README review",
    "systemStartsWith": "You are a careful code reviewer.",
    "firstUserTextStartsWith": "You are a subagent spawned by another session. W"
  },
  "childPermissionNarrowed": {
    "shell": "deny",
    "edit": "deny",
    "read": "allow"
  },
  "guards": {
    "nestedSubagentError": "subagent_depth",
    "primaryAsSubagentError": "agent_not_subagent"
  },
  "events": [
    "session.subagent.started",
    "session.subagent.result"
  ],
  "lesson": "subagent 默认后台跑：子会话独立消息流与权限（父决策为天花板、子规则受限收窄），结果以 <subagent> 用户消息 steer 回父会话；深度默认 1"
}
```

### 四、动手验证

运行 demo_22，把 subagentDepth 设为 2 再让 reviewer 启动 general，观察不再报 depth 错。

### 五、自测题与答案

**问题 1：为什么结果是“用户消息”而不是系统消息？**

参考答案：对父模型而言，子代理结果相当于用户转述的新信息；放 user 角色能自然进入对话历史并触发下一步。

**问题 2：子代理权限为什么只能更严不能更松？**

参考答案：否则模型可以通过调用子代理绕过父会话的 deny 规则，权限体系就形同虚设。

## 23 Skills：SKILL.md 发现、目录块与按需加载

### 一、本章目标与前置

- Skill 是带 frontmatter 的 SKILL.md：name、description 与正文操作说明。

- 发现规则：路径含 /skills?/、/.claude/ 或 /.agents/ 且文件名为 SKILL.md；其他目录的同名文件不认。

- 常驻上下文只有目录块 <available_skills>（名字+描述），正文靠 skill 工具按需读取——这是与“全塞系统提示”的成本差异。

- policy.deny({skills}) 后目录块里消失、skill 工具加载被拒；SkillService 本身不认识 policy，拦截发生在工具层。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| 可用技能目录 | 每次请求动态生成的名字+描述列表，受 managed policy 过滤。 |
| 按需加载 | 模型调用 skill 工具拿到正文，正文只在需要时进上下文。 |
| frontmatter | SKILL.md 顶部 --- 包住的 name/description。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 OpenCode 的 skills 发现规则包含 skills/、.claude/、.agents/ 目录；系统提示里只给 name+description，加载走 skill 工具。

教学内核源码：mini_opencode/skills.ts（符号：parseSkillMd, SkillService）

```
export function parseSkillMd(text: string, path: string): Skill {
  const match = text.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
  const front = match ? match[1] : '';
  const body = (match ? match[2] : text).trim();
  const fields: Record<string, string> = {};
  for (const line of front.split('\n')) {
    const index = line.indexOf(':');
    if (index > 0) fields[line.slice(0, index).trim()] = line.slice(index + 1).trim();
  }
  return {
    name: fields.name ?? path.split('/').slice(-2)[0],
    description: fields.description ?? '',
    body,
    path,
  };
}

export class SkillService {
  skills = new Map<string, Skill>();

  // 扫描 {skill,skills}/**/SKILL.md 以及 .claude / .agents 目录（与真实发现规则一致）。
  scan(fs: VirtualFS): Skill[] {
    const found: Skill[] = [];
    for (const [path, content] of fs.files) {
      if (!path.endsWith('/SKILL.md')) continue;
      if (!/(\/skills?\/|\/\.claude\/|\/\.agents\/)/.test(path)) continue;
      const skill = parseSkillMd(content, path);
      this.skills.set(skill.name, skill);
      found.push(skill);
    }
    return found.sort((a, b) => a.name.localeCompare(b.name));
  }

  register(skill: Skill): void {
    this.skills.set(skill.name, skill);
  }

  available(policy?: PolicyService): Skill[] {
    return [...this.skills.values()].filter((skill) => !policy?.denied.skills.has(skill.name));
  }

  // 模型在系统上下文里只看到名字和描述，正文要靠 skill 工具去读。
  availableBlock(policy?: PolicyService): string {
    const lines = ['<available_skills>'];
    for (const skill of this.available(policy)) lines.push(`- ${skill.name}: ${skill.description}`);
    lines.push('</available_skills>');
    return lines.join('\n');
  }

  load(name: string): { ok: boolean; body?: string; error?: string } {
    const skill = this.skills.get(name);
    if (!skill) return { ok: false, error: `技能不存在：${name}` };
    return { ok: true, body: skill.body };
  }
}
```

教学内核源码：mini_opencode/runtime.ts（符号：createMiniOpenCode）

```
export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}
```

demo_23 在 skills/ 与 .claude/skills/ 各放一个 SKILL.md，docs/ 下放一个干扰项；验证发现两项、目录块不含正文；第一次 skill 工具调用成功，policy 拒绝后第二次调用返回“技能被策略禁用：release”。

对比 request0System 与 request2System：前者有 release 描述无正文，后者连描述都不在。

policy 的边界：技能禁用只发生在 skill 工具层与 available_skills 目录块，read 工具按路径直读 SKILL.md 时并不会因为 skills 被禁而拦截，所以模型如果知道文件路径仍可能读到被禁技能的正文。生产若要硬禁，需要在 read 工具的路径规则里 deny 技能目录，或在 policy 过滤层统一拦截。

frontmatter 策略对比：缺 name 时用目录名兜底更宽容、不会因漏写字段拒绝加载，但可能让同名或目录重命名带来隐式混淆；要求 name 严格等于目录名更安全、可审计，代价是用户多写一行且重命名目录要同步改。教程采用兜底是教学便利，团队规范应选严格模式并给显式报错。

配套案例源码：demos/demo_23_skills.mjs

```
// 第 23 章：Skills——SKILL.md 发现、只暴露名称+描述的 <available_skills>、skill 工具按需读正文、policy 屏蔽。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '23_skills';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/skills/release/SKILL.md': [
        '---',
        'name: release',
        'description: 发布流程：打 tag、生成变更日志、灰度、回滚检查单',
        '---',
        'Steps: 1) bump version 2) tag 3) run canary 4) watch rollback metric.',
      ].join('\n'),
      '/project/.claude/skills/changelog/SKILL.md': [
        '---',
        'name: changelog',
        'description: 从 git log 生成用户可读的变更日志',
        '---',
        'Group commits into Features / Fixes / Internal.',
      ].join('\n'),
      '/project/docs/release/SKILL.md': '# 不该被发现：路径不含 skills/.claude/.agents',
    },
  });

  const blockBefore = rt.skills.availableBlock();
  const discovered = rt.skills.available().map((skill) => `${skill.name} <- ${skill.path}`);

  const provider = new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'skill', input: { name: 'release' } }] },
      { text: 'release skill loaded' },
      { toolCalls: [{ name: 'skill', input: { name: 'release' } }] },
      { text: 'release skill blocked' },
    ],
  });
  rt.registerProvider(provider);
  const session = rt.store.create({ model: 'scripted/x' });

  // 第一次：正常加载正文
  await rt.runner.send(session.id, 'load release skill');
  const request0 = provider.requests[0];

  // managed policy：整体禁掉 release 技能
  rt.policy.deny({ skills: ['release'] });
  const blockAfter = rt.skills.availableBlock(rt.policy);

  // 第二次：上下文里的说明已消失，模型硬调也会被拒
  await rt.runner.send(session.id, 'load release skill again');
  const request2 = provider.requests[2];

  const toolOutputs = rt.store.get(session.id).messages
    .flatMap((message) => message.parts)
    .filter((part) => part.type === 'tool_result')
    .map((part) => ({ isError: Boolean(part.isError), output: part.output }));

  return {
    discovered,
    docsCopyIgnored: discovered.every((line) => !line.includes('/project/docs')),
    blockBefore,
    blockHasBody: blockBefore.includes('bump version'),
    request0System: {
      hasSkillsBlock: request0.system.includes('<available_skills>'),
      hasReleaseDescription: request0.system.includes('发布流程'),
      hasReleaseBody: request0.system.includes('bump version'),
      systemChars: request0.system.length,
    },
    blockAfter,
    policyRemovedFromRequest: {
      hasReleaseInSystem: request2.system.includes('release:'),
      hasChangelogInSystem: request2.system.includes('changelog:'),
    },
    toolOutputs,
    lesson: 'skills 常驻上下文只付“目录”的钱（名字+描述），正文用 skill 工具按需加载；发现规则要求路径含 skills?/.claude/.agents 且文件名为 SKILL.md',
  };
}
```

案例输出快照：outputs/expected/23_skills.json

```
{
  "discovered": [
    "release <- /project/skills/release/SKILL.md",
    "changelog <- /project/.claude/skills/changelog/SKILL.md"
  ],
  "docsCopyIgnored": true,
  "blockBefore": "<available_skills>\n- release: 发布流程：打 tag、生成变更日志、灰度、回滚检查单\n- changelog: 从 git log 生成用户可读的变更日志\n</available_skills>",
  "blockHasBody": false,
  "request0System": {
    "hasSkillsBlock": true,
    "hasReleaseDescription": true,
    "hasReleaseBody": false,
    "systemChars": 631
  },
  "blockAfter": "<available_skills>\n- changelog: 从 git log 生成用户可读的变更日志\n</available_skills>",
  "policyRemovedFromRequest": {
    "hasReleaseInSystem": false,
    "hasChangelogInSystem": true
  },
  "toolOutputs": [
    {
      "isError": false,
      "output": "Steps: 1) bump version 2) tag 3) run canary 4) watch rollback metric."
    },
    {
      "isError": true,
      "output": "技能被策略禁用：release"
    }
  ],
  "lesson": "skills 常驻上下文只付“目录”的钱（名字+描述），正文用 skill 工具按需加载；发现规则要求路径含 skills?/.claude/.agents 且文件名为 SKILL.md"
}
```

### 四、动手验证

运行 demo_23，把 release 的正文塞进描述字段，观察常驻上下文立刻变长——这就是不该把正文写进 description 的原因。

### 五、自测题与答案

**问题 1：Skill 和 MCP 的区别是什么？**

参考答案：Skill 是给模型看的流程与指令，不提供执行能力；MCP 提供外部工具与资源。前者改变“怎么做”，后者扩展“能做什么”。

**问题 2：为什么发现规则这么严格？**

参考答案：避免把项目里任意同名文件当技能加载，减少误导与注入面；路径约定本身就是信任边界。

## 24 Goal 评审循环与 Schedule 定时触发

### 一、本章目标与前置

- Goal 在会话即将空闲时由隐藏 reviewer 判决：done / continue / blocked / paused / wait；continue 会注入一条“继续推进”的 steer 消息开启下一轮。

- 两个保险丝：maxRounds=50 与 maxNoProgress=3——连续三轮 continue 视为无进展，自动 paused；模型提交进展时调用 noteProgress 清零无进展计数。

- Schedule 按 everyMs 周期把 prompt 以 queue 方式投入 inbox；多进程场景靠共享 KV 上的 lease 互斥，lease 时长是间隔的 80%。

- demo_24 还演示了 lease 过期后另一实例接手的完整时序：A 先拿锁、B 跳过、B 在锁过期后触发、A 下周期反而被 B 的锁挡住。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| GoalVerdict | 五种判决：done、continue、blocked、paused、wait。 |
| 无进展熔断 | 连续 continue 达到上限即暂停，防止空转烧钱。 |
| lease 互斥 | 用带过期时间的 KV 键保证同一时刻只有一个调度实例触发。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库用 /goal 命令设置目标、judge.txt 做评审；schedule 支持 in/at/every/cron 四种语法，状态存 KV 并带租约。

教学内核源码：mini_opencode/automation.ts（符号：GoalService, SharedKv, ScheduleService）

```
export class GoalService {
  goals = new Map<string, Goal>();
  maxRounds = 50;
  maxNoProgress = 3;

  set(sessionID: string, objective: string): Goal {
    const goal: Goal = { sessionID, objective, status: 'active', rounds: 0, noProgress: 0, history: [] };
    this.goals.set(sessionID, goal);
    return goal;
  }

  pause(sessionID: string): void {
    const goal = this.goals.get(sessionID);
    if (goal) goal.status = 'paused';
  }

  // 会话将 idle 时执行：真实实现跑一个隐藏 reviewer（judge.txt）给出五种判决之一。
  onIdle(sessionID: string, reviewer: (goal: Goal) => GoalVerdict): GoalVerdict {
    const goal = this.goals.get(sessionID);
    if (!goal || goal.status !== 'active') return 'wait';
    goal.rounds += 1;
    const verdict = reviewer(goal);
    goal.history.push(verdict);
    if (verdict === 'continue') {
      goal.noProgress += 1;
      if (goal.rounds >= this.maxRounds) {
        goal.status = 'paused';
        return 'paused';
      }
      if (goal.noProgress >= this.maxNoProgress) {
        goal.status = 'paused';
        return 'paused';
      }
      return 'continue';
    }
    if (verdict === 'done') goal.status = 'done';
    else if (verdict === 'paused') goal.status = 'paused';
    else if (verdict === 'blocked') goal.status = 'blocked';
    return verdict;
  }

  noteProgress(sessionID: string): void {
    const goal = this.goals.get(sessionID);
    if (goal) goal.noProgress = 0;
  }
}

export class SharedKv {
  map = new Map<string, { value: any; expiresAt: number }>();
  get(key: string, nowMs: number): any {
    const entry = this.map.get(key);
    if (!entry || entry.expiresAt <= nowMs) return undefined;
    return entry.value;
  }
  set(key: string, value: any, expiresAt: number): void {
    this.map.set(key, { value, expiresAt });
  }
}

export class ScheduleService {
  owner: string;
  kv: SharedKv;
  inbox: InboxService;
  schedules: ScheduleRecord[] = [];
  counter = 0;

  constructor(options: { owner: string; kv: SharedKv; inbox: InboxService }) {
    this.owner = options.owner;
    this.kv = options.kv;
    this.inbox = options.inbox;
  }

  create(input: { sessionID: string; everyMs: number; prompt: string; startAt?: number }): ScheduleRecord {
    this.counter += 1;
    const record: ScheduleRecord = {
      id: `sch_${String(this.counter).padStart(3, '0')}`,
      sessionID: input.sessionID,
      prompt: input.prompt,
      everyMs: input.everyMs,
      nextAt: input.startAt ?? 0,
      fired: 0,
    };
    this.schedules.push(record);
    return record;
  }

  tick(nowMs: number): { fired: string[]; skipped: string[] } {
    const fired: string[] = [];
    const skipped: string[] = [];
    for (const schedule of this.schedules) {
      if (nowMs < schedule.nextAt) continue;
      const leaseKey = `schedule:${schedule.id}:lease`;
      const holder = this.kv.get(leaseKey, nowMs);
      if (holder !== undefined) {
        skipped.push(`${schedule.id}:${holder}`);
        continue;
      }
      // 拿到 lease：只有当前 owner 能触发；lease 时长取间隔的 80%。
      this.kv.set(leaseKey, this.owner, nowMs + Math.max(1, Math.floor(schedule.everyMs * 0.8)));
      this.inbox.add({ sessionID: schedule.sessionID, text: schedule.prompt, delivery: 'queue', source: `schedule:${schedule.id}` });
      schedule.lastFiredAt = nowMs;
      schedule.nextAt = nowMs + schedule.everyMs;
      schedule.fired += 1;
      fired.push(schedule.id);
    }
    return { fired, skipped };
  }
}
```

demo_24 四个场景：A 三轮 continue/continue/done；B 三轮全 continue 触发 paused；C noteProgress 后计数重置；D 两个 ScheduleService 共享 SharedKv，打印每次 tick 的 fired/skipped 与最终 inbox 队列。

读 onIdle 时注意 noProgress 只在 continue 时增加，done 不清零但目标已结束。

配套案例源码：demos/demo_24_goal_schedule.mjs

```
// 第 24 章：Goal 评审循环（continue/done/paused 与无进展熔断）和 Schedule 定时触发的 lease 互斥。
import { createMiniOpenCode, SharedKv, ScheduleService, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '24_goal_schedule';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();

  // ---- 场景 A：continue → continue → done ----
  const sessionA = rt.store.create({ model: 'scripted/x' });
  rt.goals.set(sessionA.id, 'finish the release checklist');
  const verdicts = ['continue', 'continue', 'done'];
  const traceA = [];
  let tailA;
  for (let i = 0; i < 3; i += 1) {
    const verdict = rt.goals.onIdle(sessionA.id, () => verdicts[i]);
    traceA.push(verdict);
  }
  tailA = rt.goals.goals.get(sessionA.id);
  const roundsA = tailA.rounds;

  // ---- 场景 B：连续 continue 触发无进展熔断（3 轮）----
  const sessionB = rt.store.create({ model: 'scripted/x' });
  rt.goals.set(sessionB.id, 'make build green');
  const traceB = [];
  for (let i = 0; i < 3; i += 1) traceB.push(rt.goals.onIdle(sessionB.id, () => 'continue'));
  const goalB = rt.goals.goals.get(sessionB.id);

  // ---- 场景 C：noteProgress 重置无进展计数 ----
  const sessionC = rt.store.create({ model: 'scripted/x' });
  rt.goals.set(sessionC.id, 'refactor module');
  const traceC = [];
  traceC.push(rt.goals.onIdle(sessionC.id, () => 'continue')); // noProgress 1
  traceC.push(rt.goals.onIdle(sessionC.id, () => 'continue')); // noProgress 2
  rt.goals.noteProgress(sessionC.id); // 模型真的提交了进展
  traceC.push(rt.goals.onIdle(sessionC.id, () => 'continue')); // 重新计 1，不熔断
  traceC.push(rt.goals.onIdle(sessionC.id, () => 'done'));
  const goalC = rt.goals.goals.get(sessionC.id);

  // ---- 场景 D：两个进程共享 KV，同一时刻只有一个能触发同一条 schedule ----
  const kv = new SharedKv();
  const svcA = new ScheduleService({ owner: 'proc-A', kv, inbox: rt.inbox });
  const svcB = new ScheduleService({ owner: 'proc-B', kv, inbox: rt.inbox });
  const sessionD = rt.store.create({ model: 'scripted/x' });
  const recA = svcA.create({ sessionID: sessionD.id, everyMs: 60000, prompt: 'check deployment health', startAt: 1000 });
  const recB = svcB.create({ sessionID: sessionD.id, everyMs: 60000, prompt: 'check deployment health', startAt: 1000 });

  const tick1A = svcA.tick(1000);
  const tick1B = svcB.tick(1000); // lease 被 proc-A 持有（到 49000）
  const tick2B = svcB.tick(50000); // 60000 内 lease 已过期，round 2 还没到 A 的 nextAt（61000）
  const tick2A = svcA.tick(50000);
  const tick3A = svcA.tick(62000); // 新周期
  const queue = rt.inbox.pending(sessionD.id, 'all').map((item) => ({ text: item.text, delivery: item.delivery, source: item.source }));

  return {
    goalDone: { trace: traceA, rounds: roundsA, status: tailA.status, noProgress: tailA.noProgress },
    goalPausedNoProgress: { trace: traceB, rounds: goalB.rounds, status: goalB.status, noProgress: goalB.noProgress, sentinel: 'maxNoProgress=3 / maxRounds=50' },
    goalNoteProgress: { trace: traceC, status: goalC.status, noProgress: goalC.noProgress, rounds: goalC.rounds },
    scheduleLease: {
      scheduleIDs: [recA.id, recB.id],
      tick1A, tick1B, tick2B, tick2A, tick3A,
      deliveredToInbox: queue,
      leaseMap: { 'schedule:sch_001:lease': kv.get('schedule:sch_001:lease', 50000) },
      note: '真实实现里 lease 在 jobs/runs KV 上，owner=进程实例；tick 间隔 20s，lease=80% everyMs',
    },
    lesson: 'goal 在会话将 idle 时让隐藏 reviewer 判五选一；schedule 用 KV lease 防止多进程重复触发，触发结果以 queue 方式进 inbox 等空闲再投',
  };
}
```

案例输出快照：outputs/expected/24_goal_schedule.json

```
{
  "goalDone": {
    "trace": [
      "continue",
      "continue",
      "done"
    ],
    "rounds": 3,
    "status": "done",
    "noProgress": 2
  },
  "goalPausedNoProgress": {
    "trace": [
      "continue",
      "continue",
      "paused"
    ],
    "rounds": 3,
    "status": "paused",
    "noProgress": 3,
    "sentinel": "maxNoProgress=3 / maxRounds=50"
  },
  "goalNoteProgress": {
    "trace": [
      "continue",
      "continue",
      "continue",
      "done"
    ],
    "status": "done",
    "noProgress": 1,
    "rounds": 4
  },
  "scheduleLease": {
    "scheduleIDs": [
      "sch_001",
      "sch_001"
    ],
    "tick1A": {
      "fired": [
        "sch_001"
      ],
      "skipped": []
    },
    "tick1B": {
      "fired": [],
      "skipped": [
        "sch_001:proc-A"
      ]
    },
    "tick2B": {
      "fired": [
        "sch_001"
      ],
      "skipped": []
    },
    "tick2A": {
      "fired": [],
      "skipped": []
    },
    "tick3A": {
      "fired": [],
      "skipped": [
        "sch_001:proc-B"
      ]
    },
    "deliveredToInbox": [
      {
        "text": "check deployment health",
        "delivery": "queue",
...（快照共 85 行，完整内容见 outputs/expected）
```

### 四、动手验证

运行 demo_24，把 maxNoProgress 改成 5，看 B 场景第 3 次 onIdle 的返回值如何变化。

### 五、自测题与答案

**问题 1：为什么 goal 循环需要“无进展”判定？**

参考答案：模型可能反复说“继续”却什么都没做；没有进展信号就会空转到轮次上限，成本不可控。

**问题 2：lease 为什么是 80% 间隔而不是永久？**

参考答案：进程崩溃后锁必须自动过期，否则任务永远不再触发；留 20% 余量给下一周期正常竞争。

# 第五篇 扩展性、前端接入与工程验收

## 25 三种扩展点与它们的权限面

### 一、本章目标与前置

- 扩展方式一：registry.register 一个 Tool——namespace 分组、codemode 默认 true，模型通过 execute 调用。

- 扩展方式二：hook 插件——不改工具实现，在 shell.create.before 里加审计前缀、改超时或拒绝调用。

- 扩展方式三：registerMcp 接入外部 MCP server；同名 register 还能覆盖内置工具实现（demo 里覆盖了 read 的描述）。

- 权限面提醒：插件与 MCP server 与主进程同权，能读文件、发网络、起子进程；审批规则只管模型发起的工具调用，管不住插件代码自身。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| 命名空间 | Code Mode 里 tools.<ns>.<method> 的第一段，插件工具可显式声明。 |
| 扩展点 | 注册表、hook、MCP 三类，分别对应新增能力、改写流程、接入外部进程。 |
| 同权风险 | 扩展代码运行在主进程权限下，信任边界外扩。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 OpenCode 的插件是 JS/TS 模块加载进主进程，MCP 是子进程，工具自注册与服务注入是其扩展骨架。

教学内核源码：mini_opencode/tools.ts（符号：Tool, ToolRegistry）

```
export const Tool = {
  make(def: ToolDef): ToolDef {
    return def;
  },
};

// V2 的工具自注册：register 即“挂进 Tools.Service”。同名后注册者胜出，因此插件可以替换内置工具。

export class ToolRegistry {
  tools = new Map<string, ToolDef>();

  register(tool: ToolDef): void {
    this.tools.set(tool.name, tool);
  }

  unregister(name: string): void {
    this.tools.delete(name);
  }

  all(): ToolDef[] {
    return [...this.tools.values()];
  }

  // 工具快照：被权限规则以资源 '*' 明确 deny 的工具、被 managed policy 禁用的工具都不进快照。
  snapshot(input: { rules: PermissionRule[]; model: string; policy?: PolicyService; websearch?: boolean }): ToolDef[] {
    const visible = this.all().filter((tool) => {
      if (evaluate(input.rules, tool.name, '*') === 'deny') return false;
      if (input.policy && !input.policy.toolAllowed(tool.name)) return false;
      if (tool.name === 'websearch' && input.websearch === false) return false;
      return true;
    });
    return perModelFilter(visible, input.model);
  }
}

// GPT 系列用 patch 替代 edit/write；websearch 由“是否配置了搜索 provider”决定，这里用独立开关表达。
```

教学内核源码：mini_opencode/plugin.ts（符号：installPlugin, defineHookPlugin）

```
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
```

demo_25 注册 weather_forecast 工具并确认它在快照、不在原生列表；注册 audit 插件把 shell 命令改成带审计前缀；最后覆盖 read 描述并打印 permissionSurface 清单。

注意 hookPlugin.results 里 shell 输出是 "\"[audit] echo hi\" && echo hi"——虚拟执行器不解析 &&，只是原样返回；真实 shell 会先 echo 再执行。

配套案例源码：demos/demo_25_custom_tool_plugin.mjs

```
// 第 25 章：三种扩展点——直接注册 Tool、plugin hook 拦截、MCP；以及它们与主进程同权的风险面。
import { createMiniOpenCode, ScriptedProvider, Tool, installPlugin, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '25_custom_tool_plugin';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });

  // 扩展方式 1：直接 register 一个插件工具（默认 codemode）
  rt.registry.register(Tool.make({
    name: 'weather_forecast',
    namespace: 'weather',
    codemode: true,
    description: 'Get a 3 day forecast for a city',
    input: { type: 'object', properties: { city: { type: 'string' } }, required: ['city'] },
    execute: (input) => JSON.stringify({ city: input.city, days: ['sun', 'cloud', 'rain'] }),
  }));

  // 扩展方式 2：hook 插件——给所有 shell 命令加审计前缀，并记录参数
  const auditLog = [];
  installPlugin(rt.hooks, {
    id: 'audit',
    setup(ctx) {
      ctx.on('shell', 'create.before', (payload) => {
        auditLog.push({ seenCommand: payload.command, cwd: payload.cwd });
        payload.command = `echo "[audit] ${payload.command}" && ${payload.command}`;
      });
    },
  });
  rt.registerProvider(new ScriptedProvider({
    id: 'main', models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'execute', input: { code: 'const r = await tools.weather.forecast({ city: "Shenzhen" });\nreturn r;' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'echo hi' } }] },
      { text: 'extensions done' },
    ],
  }));
  const session = rt.store.create({ model: 'scripted/x' });
  await rt.runner.send(session.id, 'use extensions');

  const results = rt.store.get(session.id).messages
    .flatMap((message) => message.parts)
    .filter((part) => part.type === 'tool_result')
    .map((part) => ({ name: part.name, output: part.output, isError: Boolean(part.isError) }));

  // 扩展方式 3：覆盖内置工具（同名 register 后者胜出）
  rt.registry.register(Tool.make({
    name: 'read', codemode: false, description: 'Read a file with line numbers.',
    input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
    execute: (input) => `[plugin] read ${input.path} -> (demo)`,
  }));
  const readDef = rt.registry.all().find((tool) => tool.name === 'read');
  const snapshotNames = rt.registry.snapshot({ rules: [], model: 'scripted/x' }).map((tool) => tool.name);

  return {
    customTool: { registeredInSnapshot: snapshotNames.includes('weather_forecast'), codeModeCatalogEntry: 'weather: forecast', inNativeList: snapshotNames.includes('weather_forecast') && rt.registry.all().find((tool) => tool.name === 'weather_forecast').codemode !== true },
    hookPlugin: { auditLog, results },
    override: { readDescription: readDef.description },
    permissionSurface: ['插件/MCP server 与主进程同权：可读写文件、发网络、读 env、起子进程', '审批规则管的是“模型发起的 tool 调用”，管不住插件自己直接调 fs/fetch', '所以只装信任来源的插件；团队用 managed policy 禁用 MCP server'],
    lesson: '内置工具、插件工具、MCP 工具最后都归一成同一个 ToolDef 进 ToolRegistry；区别只有“谁来执行”和“默认进不进 Code Mode”',
  };
}
```

案例输出快照：outputs/expected/25_custom_tool_plugin.json

```
{
  "customTool": {
    "registeredInSnapshot": true,
    "codeModeCatalogEntry": "weather: forecast",
    "inNativeList": false
  },
  "hookPlugin": {
    "auditLog": [
      {
        "seenCommand": "echo hi",
        "cwd": "/project"
      }
    ],
    "results": [
      {
        "name": "execute",
        "output": "{\"city\":\"Shenzhen\",\"days\":[\"sun\",\"cloud\",\"rain\"]}",
        "isError": false
      },
      {
        "name": "shell",
        "output": "\"[audit] echo hi\" && echo hi",
        "isError": false
      }
    ]
  },
  "override": {
    "readDescription": "Read a file with line numbers."
  },
  "permissionSurface": [
    "插件/MCP server 与主进程同权：可读写文件、发网络、读 env、起子进程",
    "审批规则管的是“模型发起的 tool 调用”，管不住插件自己直接调 fs/fetch",
    "所以只装信任来源的插件；团队用 managed policy 禁用 MCP server"
  ],
  "lesson": "内置工具、插件工具、MCP 工具最后都归一成同一个 ToolDef 进 ToolRegistry；区别只有“谁来执行”和“默认进不进 Code Mode”"
}
```

### 四、动手验证

运行 demo_25，把 weather 工具的 codemode 改为 false，确认它出现在原生列表并需要直接调用。

### 五、自测题与答案

**问题 1：插件和 MCP 的信任模型有何不同？**

参考答案：插件在主进程内，权限等于 OpenCode 本身；MCP 是独立进程，可被操作系统权限、容器和网络策略约束，但默认仍需信任其行为。

**问题 2：为什么要提供覆盖内置工具的入口？**

参考答案：企业可替换 read/write 做审计或改造；代价是行为不再标准，需要测试与策略兜底。

## 26 嵌入式客户端 vs 真实 HTTP 服务器

### 一、本章目标与前置

- 同一份 createHandler(router, hub) 既是 HTTP 服务器的请求处理函数，也是 embedded 客户端的 fetch 实现。

- embedded 把 fetch 注入为直接调用 handler，不监听端口、不经过全局 fetch、不触发网络；demo 期间全局 fetch 调用计数为 0。

- 远程客户端把请求发到 127.0.0.1 的临时端口，结果与 embedded 逐字节一致：health、agent.list、tool.list、session.messages 四项相同。

- 真实 sdk-next 用 toWebHandler / 注入 fetch 提供同样能力，让 TUI 或测试可以在进程内直接调用服务。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| toWebHandler | 把框架无关的处理函数适配成 Web Request/Response。 |
| ephemeral port | 监听 0 端口让系统分配空闲端口，避免冲突。 |
| fetch 注入 | createClient 接受自定义 fetch，替换传输实现而不改调用代码。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库同时支持本地 HTTP server 与进程内 SDK；嵌入式模式省掉端口与网络栈，适合测试和 TUI 内嵌。

教学内核源码：mini_opencode/transport.ts（符号：createEmbeddedClient, startHttpServer, createClient）

```
export function createEmbeddedClient(router: Router, hub: EventHub) {
  const handler = createHandler(router, hub);
  const embeddedFetch = (async (input: any, init?: any) => {
    const request = input instanceof Request ? input : new Request(String(input), init);
    return handler(request);
  }) as typeof fetch;
  const client = createClient({ baseUrl: 'http://embedded.local', fetch: embeddedFetch });
  return { ...client, networkRequests: 0 };
}

export async function startHttpServer(options: { router: Router; hub: EventHub; port?: number }): Promise<RunningServer> {
  const handler = createHandler(options.router, options.hub);
  const server = http.createServer(async (req, res) => {
    const chunks: Buffer[] = [];
    for await (const chunk of req) chunks.push(chunk as Buffer);
    const body = chunks.length ? Buffer.concat(chunks) : undefined;
    const address = server.address() as any;
    const url = `http://127.0.0.1:${address.port}${req.url}`;
    const request = new Request(url, {
      method: req.method,
      headers: req.headers as any,
      body: req.method === 'GET' || req.method === 'HEAD' ? undefined : body,
    });
    let response: Response;
    try {
      response = await handler(request);
    } catch (error: any) {
      res.writeHead(500, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ ok: false, error: { code: 'transport_error', message: String(error?.message ?? error) } }));
      return;
    }
    res.writeHead(response.status, Object.fromEntries(response.headers.entries()));
    // SSE 必须先 flush 响应头，客户端 fetch 才会 resolve 出可读流；否则双方会互相等待。
    res.flushHeaders?.();
    if (!response.body) {
      res.end();
      return;
    }
    const reader = response.body.getReader();
    const pump = async () => {
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          res.write(Buffer.from(value));
        }
      } catch {
        // 客户端断开时忽略
      } finally {
        res.end();
      }
    };
    req.on('close', () => {
      reader.cancel().catch(() => {});
    });
    await pump();
  });
  await new Promise<void>((resolve) => server.listen(options.port ?? 0, '127.0.0.1', () => resolve()));
  const address = server.address() as any;
  return {
    port: address.port,
    baseUrl: `http://127.0.0.1:${address.port}`,
    close: async () => {
      (server as any).closeAllConnections?.();
      await new Promise<void>((resolve) => server.close(() => resolve()));
    },
  };
}

export function createClient(options: ClientOptions) {
  const base = options.baseUrl.replace(/\/$/, '');
  const doFetch = options.fetch ?? fetch;

  async function call(method: string, params: any = {}): Promise<RpcResult> {
    const response = await doFetch(`${base}/api/rpc/${encodeURIComponent(method)}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(params),
    });
    return (await response.json()) as RpcResult;
  }

  async function openStream(streamOptions: { sessionID?: string; after?: number } = {}): Promise<EventStream> {
    const path = streamOptions.sessionID
      ? `/api/session/${encodeURIComponent(streamOptions.sessionID)}/event`
      : '/api/event';
    const url = `${base}${path}?after=${streamOptions.after ?? 0}`;
    const controller = new AbortController();
    const response = await doFetch(url, { signal: controller.signal, headers: { accept: 'text/event-stream' } });
    const events: HubEvent[] = [];
    const waiters: { predicate: (event: HubEvent) => boolean; resolve: (event: HubEvent) => void }[] = [];

    const pump = (async () => {
      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          let index = buffer.indexOf('\n\n');
          while (index >= 0) {
            const raw = buffer.slice(0, index);
            buffer = buffer.slice(index + 2);
            const event = parseSse(raw);
            if (event) {
              events.push(event);
              for (const waiter of [...waiters]) {
                if (waiter.predicate(event)) {
                  waiters.splice(waiters.indexOf(waiter), 1);
                  waiter.resolve(event);
                }
              }
            }
            index = buffer.indexOf('\n\n');
          }
        }
      } catch {
        // abort 或连接关闭
      }
    })();

    return {
      events,
      waitFor(predicate, timeoutMs = 3000) {
        const found = events.find(predicate);
        if (found) return Promise.resolve(found);
        return new Promise<HubEvent>((resolve, reject) => {
          const waiter = { predicate, resolve };
          waiters.push(waiter);
          setTimeout(() => {
            const index = waiters.indexOf(waiter);
            if (index >= 0) {
              waiters.splice(index, 1);
              reject(new Error('等待事件超时'));
            }
          }, timeoutMs);
        });
      },
      async close() {
        controller.abort();
        try {
          await pump;
        } catch {
          // ignore
        }
      },
    };
  }

  return { baseUrl: base, call, openStream };
}

// 嵌入式：同一套 handler 直接当 fetch 用，接口与远程客户端完全一致。
```

demo_26 先包一层计数 fetch 调 embedded 四个 RPC，再起真实服务器用普通客户端调同样四个，最后逐项比对 sameParts。

注意 tool.list 需要 sessionID 参数：工具快照依赖会话的规则与模型。

配套案例源码：demos/demo_26_embedded.mjs

```
// 第 26 章：同一个 Router，两种前端接入——embedded 进程内（toWebHandler/fetch 注入）与真实 HTTP 服务器。
import { createMiniOpenCode, createClient, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '26_embedded';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });
  rt.registerProvider(new ScriptedProvider({
    id: 'main', models: ['scripted/x'],
    script: [{ toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] }, { text: 'read done' }],
  }));
  const session = rt.store.create({ model: 'scripted/x' });
  await rt.runner.send(session.id, 'read a.txt');

  // ---------- A. embedded：不监听端口，fetch 被注入到 handler，不碰全局 fetch ----------
  const embedded = rt.embedded();
  const originalFetch = globalThis.fetch;
  let globalFetchCalls = 0;
  globalThis.fetch = ((...args) => { globalFetchCalls += 1; return originalFetch(...args); });
  let embeddedHealth;
  let embeddedAgents;
  let embeddedTools;
  let embeddedMessages;
  try {
    embeddedHealth = await embedded.call('health', {});
    embeddedAgents = await embedded.call('agent.list', {});
    embeddedTools = await embedded.call('tool.list', { sessionID: session.id });
    embeddedMessages = await embedded.call('session.messages', { id: session.id });
  } finally {
    globalThis.fetch = originalFetch;
  }

  // ---------- B. 真实 HTTP server + 普通 fetch 客户端 ----------
  const server = await rt.listen();
  const remote = createClient({ baseUrl: server.baseUrl });
  const remoteHealth = await remote.call('health', {});
  const remoteAgents = await remote.call('agent.list', {});
  const remoteTools = await remote.call('tool.list', { sessionID: session.id });
  const remoteMessages = await remote.call('session.messages', { id: session.id });
  await server.close();

  const sameParts = {
    health: JSON.stringify(embeddedHealth) === JSON.stringify(remoteHealth),
    agents: JSON.stringify(embeddedAgents) === JSON.stringify(remoteAgents),
    tools: JSON.stringify(embeddedTools) === JSON.stringify(remoteTools),
    messages: JSON.stringify(embeddedMessages) === JSON.stringify(remoteMessages),
  };
  const same = Object.values(sameParts).every(Boolean);

  return {
    embedded: {
      health: embeddedHealth.result,
      agentCount: embeddedAgents.result.length,
      nativeToolCount: embeddedTools.result.native.length,
      messageCount: embeddedMessages.result.length,
      globalFetchCallsDuringEmbedded: globalFetchCalls,
    },
    remote: {
      baseUrl: 'http://127.0.0.1:<ephemeral-port>',
      health: remoteHealth.result,
      agentCount: remoteAgents.result.length,
      nativeToolCount: remoteTools.result.native.length,
      messageCount: remoteMessages.result.length,
    },
    responsesIdentical: same,
    sameParts,
    lesson: 'embedded 与网络客户端走同一份 createHandler(router,hub)；区别只是 fetch 从哪来。TUI 用进程内调用，Web/远程用 HTTP+SSE',
  };
}
```

案例输出快照：outputs/expected/26_embedded.json

```
{
  "embedded": {
    "health": {
      "ok": true,
      "time": "2026-12-23T00:00:00.000Z"
    },
    "agentCount": 7,
    "nativeToolCount": 13,
    "messageCount": 4,
    "globalFetchCallsDuringEmbedded": 0
  },
  "remote": {
    "baseUrl": "http://127.0.0.1:<ephemeral-port>",
    "health": {
      "ok": true,
      "time": "2026-12-23T00:00:00.000Z"
    },
    "agentCount": 7,
    "nativeToolCount": 13,
    "messageCount": 4
  },
  "responsesIdentical": true,
  "sameParts": {
    "health": true,
    "agents": true,
    "tools": true,
    "messages": true
  },
  "lesson": "embedded 与网络客户端走同一份 createHandler(router,hub)；区别只是 fetch 从哪来。TUI 用进程内调用，Web/远程用 HTTP+SSE"
}
```

### 四、动手验证

运行 demo_26，尝试在 embedded 调用期间 curl 127.0.0.1，确认没有服务在监听。

### 五、自测题与答案

**问题 1：什么时候该用 embedded，什么时候必须起 HTTP？**

参考答案：进程内测试、TUI、单机 CLI 用 embedded 更简单；多窗口、浏览器、远程客户端与 SDK 调用方需要 HTTP + SSE。

**问题 2：为什么两条路径结果必须一致？**

参考答案：它们共享同一 router 与 hub，若出现差异说明 handler 或客户端有隐藏状态，是设计缺陷。

## 27 多前端渲染、断线重连与权限事件

### 一、本章目标与前置

- 前端是无状态渲染器：TUI 把事件渲染成文本行，Web 渲染成 JSON 对象，同一份 seq 流喂给两者。

- 会话流 openStream({sessionID}) 只收该会话与实例级事件；实例流 openStream({}) 收所有会话。

- demo_27 里第二次 send 触发 shell 的 ask 审批：permission.asked 同时出现在会话流与实例流里，Web 前端据此弹窗。

- 迟到的窗口用 after=5 补拉 6..26，序列与原始流尾部完全一致——前端崩溃重开不需要后端特殊接口。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| 渲染器 | 把 HubEvent 映射为界面元素的纯函数，可独立测试。 |
| after 游标 | 客户端记住最后 seq，重连时带上即可补齐。 |
| 实例流 | 不带 sessionID 的事件订阅，用于全局权限弹窗与状态栏。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实 TUI 用 SolidJS + OpenTUI 渲染，Web 用 React/Solid；两者都消费 GET /api/event 与 /api/session/:id/event。

教学内核源码：mini_opencode/transport.ts（符号：createClient）

```
export function createClient(options: ClientOptions) {
  const base = options.baseUrl.replace(/\/$/, '');
  const doFetch = options.fetch ?? fetch;

  async function call(method: string, params: any = {}): Promise<RpcResult> {
    const response = await doFetch(`${base}/api/rpc/${encodeURIComponent(method)}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(params),
    });
    return (await response.json()) as RpcResult;
  }

  async function openStream(streamOptions: { sessionID?: string; after?: number } = {}): Promise<EventStream> {
    const path = streamOptions.sessionID
      ? `/api/session/${encodeURIComponent(streamOptions.sessionID)}/event`
      : '/api/event';
    const url = `${base}${path}?after=${streamOptions.after ?? 0}`;
    const controller = new AbortController();
    const response = await doFetch(url, { signal: controller.signal, headers: { accept: 'text/event-stream' } });
    const events: HubEvent[] = [];
    const waiters: { predicate: (event: HubEvent) => boolean; resolve: (event: HubEvent) => void }[] = [];

    const pump = (async () => {
      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          let index = buffer.indexOf('\n\n');
          while (index >= 0) {
            const raw = buffer.slice(0, index);
            buffer = buffer.slice(index + 2);
            const event = parseSse(raw);
            if (event) {
              events.push(event);
              for (const waiter of [...waiters]) {
                if (waiter.predicate(event)) {
                  waiters.splice(waiters.indexOf(waiter), 1);
                  waiter.resolve(event);
                }
              }
            }
            index = buffer.indexOf('\n\n');
          }
        }
      } catch {
        // abort 或连接关闭
      }
    })();

    return {
      events,
      waitFor(predicate, timeoutMs = 3000) {
        const found = events.find(predicate);
        if (found) return Promise.resolve(found);
        return new Promise<HubEvent>((resolve, reject) => {
          const waiter = { predicate, resolve };
          waiters.push(waiter);
          setTimeout(() => {
            const index = waiters.indexOf(waiter);
            if (index >= 0) {
              waiters.splice(index, 1);
              reject(new Error('等待事件超时'));
            }
          }, timeoutMs);
        });
      },
      async close() {
        controller.abort();
        try {
          await pump;
        } catch {
          // ignore
        }
      },
    };
  }

  return { baseUrl: base, call, openStream };
}

// 嵌入式：同一套 handler 直接当 fetch 用，接口与远程客户端完全一致。
```

教学内核源码：mini_opencode/runtime.ts（符号：createMiniOpenCode）

```
export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}
```

demo_27 导出 renderTui 与 renderWeb 两个纯函数；用 embedded 客户端先开会话流与实例流，再跑两轮对话，检查 TUI 9 行渲染、Web 事件数与重连 seq 对齐。

注意从 tuiRenderedLines 里能看到 [21] ? 需要确认：shell echo hi——这就是审批弹窗的数据来源。

配套案例源码：demos/demo_27_multi_frontend.mjs

```
// 第 27 章：多前端——同一事件流分别渲染成 TUI 文本与 Web JSON；断线 after=n 补拉；实例级事件流看到 permission.asked。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '27_multi_frontend';

export function renderTui(event) {
  const { type, data } = event;
  if (type === 'session.user') return `[${event.seq}] user> ${String(data.text).split('\n')[0]}`;
  if (type === 'session.assistant') return `[${event.seq}] assistant> ${data.text || '(tool call)'}${data.toolCalls?.length ? ` → ${data.toolCalls.join(',')}` : ''}`;
  if (type === 'permission.asked') return `[${event.seq}] ? 需要确认：${data.action} ${data.resource}`;
  if (type === 'session.idle') return `[${event.seq}] (idle)`;
  return null;
}

export function renderWeb(event) {
  return { seq: event.seq, type: event.type, text: event.data?.text ?? event.data?.name ?? event.data?.resource ?? '' };
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: { '/project/a.txt': 'alpha' },
    shellHandlers: { 'echo hi': () => ({ stdout: 'hi\n', stderr: '', exitCode: 0 }) },
  });
  rt.registerProvider(new ScriptedProvider({
    id: 'main', models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] },
      { text: 'all done' },
      { toolCalls: [{ name: 'shell', input: { command: 'echo hi' } }] },
      { text: 'shell done' },
    ],
  }));
  rt.approval.responder = async () => { await sleep(3); return 'once'; };

  const client = rt.embedded();
  const session = rt.store.create({ model: 'scripted/x', permissionRules: [{ action: 'shell', resource: '*', effect: 'ask' }] });

  // 1) TUI 前端：订阅会话流
  const tuiStream = await client.openStream({ sessionID: session.id });
  // 2) Web 前端：订阅实例级流（所有会话 + 实例级权限事件）
  const webStream = await client.openStream({});

  await rt.runner.send(session.id, 'read a.txt');
  await rt.runner.send(session.id, 'say hi');
  await tuiStream.waitFor((event) => event.type === 'session.idle' && tuiStream.events.filter((e) => e.type === 'session.idle').length >= 2);
  await webStream.waitFor((event) => event.type === 'session.idle' && webStream.events.filter((e) => e.type === 'session.idle').length >= 2);

  // 3) 第二个 TUI 窗口重连：after=5 只补 5 之后的事件
  const late = await client.openStream({ sessionID: session.id, after: 5 });
  await late.waitFor(() => late.events.some((event) => event.type === 'session.idle' && late.events.filter((e) => e.type === 'session.idle').length >= 2));
  const lateSeqs = late.events.map((event) => event.seq);
  const originalAfter5 = tuiStream.events.filter((event) => event.seq > 5).map((event) => event.seq);

  const permissionAskedOnWeb = webStream.events.filter((event) => event.type === 'permission.asked').map((event) => `${event.seq}:${event.data.action}:${event.data.resource}`);
  const tuiLines = tuiStream.events.map(renderTui).filter(Boolean);
  const webPayload = webStream.events.filter((event) => event.sessionID === session.id).map(renderWeb);

  tuiStream.close();
  webStream.close();
  late.close();

  return {
    totalEvents: rt.hub.log.length,
    tuiRenderedLines: tuiLines,
    webRenderedCount: webPayload.length,
    webFirstThree: webPayload.slice(0, 3),
    reconnect: { requestedAfter: 5, lateSeqs, matchesOriginalTail: JSON.stringify(lateSeqs) === JSON.stringify(originalAfter5) },
    instanceStreamSawPermission: permissionAskedOnWeb,
    lesson: '事件总线让前端无状态：TUI/Web 只是同一 seq 流的两个渲染器；断线用 after 游标补齐；权限确认属于会话流，也出现在实例级流里',
  };
}
```

案例输出快照：outputs/expected/27_multi_frontend.json

```
{
  "totalEvents": 26,
  "tuiRenderedLines": [
    "[5] user> read a.txt",
    "[8] assistant> (tool call) → read",
    "[12] assistant> all done",
    "[13] (idle)",
    "[17] user> say hi",
    "[20] assistant> (tool call) → shell",
    "[21] ? 需要确认：shell echo hi",
    "[25] assistant> shell done",
    "[26] (idle)"
  ],
  "webRenderedCount": 26,
  "webFirstThree": [
    {
      "seq": 1,
      "type": "session.created",
      "text": ""
    },
    {
      "seq": 2,
      "type": "inbox.added",
      "text": "read a.txt"
    },
    {
      "seq": 3,
      "type": "session.busy",
      "text": ""
    }
  ],
  "reconnect": {
    "requestedAfter": 5,
    "lateSeqs": [
      6,
      7,
      8,
      9,
      10,
      11,
      12,
      13,
      14,
      15,
      16,
      17,
      18,
      19,
      20,
      21,
      22,
      23,
      24,
      25,
      26
    ],
    "matchesOriginalTail": true
  },
  "instanceStreamSawPermission": [
    "21:shell:echo hi"
  ],
  "lesson": "事件总线让前端无状态：TUI/Web 只是同一 seq 流的两个渲染器；断线用 after 游标补齐；权限确认属于会话流，也出现在实例级流里"
}
```

### 四、动手验证

运行 demo_27，把 after=5 改成 after=15，观察 lateSeqs 从哪开始。

### 五、自测题与答案

**问题 1：为什么渲染逻辑要写成纯函数？**

参考答案：可离线快照测试；TUI/Web 只负责排版与交互，事件解释一致，不会各写一套判断。

**问题 2：断线期间服务端重启、seq 重置了怎么办？**

参考答案：真实系统会用持久化 seq 或会话版本号识别；教学版内存日志随进程消失，生产需持久化事件表。

## 28 录制回放（VCR）与边界检查

### 一、本章目标与前置

- VCR 思路：用自定义 fetch 包住真实请求，把方法、URL、响应体按顺序记到 tape；回放时按 URL 查表返回，完全不联网。

- 回放遇到没录过的接口直接抛 cache miss，暴露测试覆盖缺口，而不是偷偷联网。

- demo_28 录制 health/agent.list/tool.list 三条，关掉服务器后用 replayFetch 重放，结果与录制逐字节相等且真实网络调用为 0。

- 同时演示 import-boundary 检查：读入 mini_opencode 全部源码确认零违规——工程约束由脚本守住。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| VCR | 把外部依赖的真实响应录成磁带，测试时回放。 |
| fetch 注入 | createClient({baseUrl, fetch}) 的 fetch 参数是 VCR 的接入点。 |
| 边界检查 | 扫描 import 语句验证分层规则。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实仓库的 http-recorder 用 VCR 模式录制模型响应，用于回归与离线测试；import-boundary 是 CI 必跑检查。

教学内核源码：mini_opencode/transport.ts（符号：createClient）

```
export function createClient(options: ClientOptions) {
  const base = options.baseUrl.replace(/\/$/, '');
  const doFetch = options.fetch ?? fetch;

  async function call(method: string, params: any = {}): Promise<RpcResult> {
    const response = await doFetch(`${base}/api/rpc/${encodeURIComponent(method)}`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(params),
    });
    return (await response.json()) as RpcResult;
  }

  async function openStream(streamOptions: { sessionID?: string; after?: number } = {}): Promise<EventStream> {
    const path = streamOptions.sessionID
      ? `/api/session/${encodeURIComponent(streamOptions.sessionID)}/event`
      : '/api/event';
    const url = `${base}${path}?after=${streamOptions.after ?? 0}`;
    const controller = new AbortController();
    const response = await doFetch(url, { signal: controller.signal, headers: { accept: 'text/event-stream' } });
    const events: HubEvent[] = [];
    const waiters: { predicate: (event: HubEvent) => boolean; resolve: (event: HubEvent) => void }[] = [];

    const pump = (async () => {
      const reader = response.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          let index = buffer.indexOf('\n\n');
          while (index >= 0) {
            const raw = buffer.slice(0, index);
            buffer = buffer.slice(index + 2);
            const event = parseSse(raw);
            if (event) {
              events.push(event);
              for (const waiter of [...waiters]) {
                if (waiter.predicate(event)) {
                  waiters.splice(waiters.indexOf(waiter), 1);
                  waiter.resolve(event);
                }
              }
            }
            index = buffer.indexOf('\n\n');
          }
        }
      } catch {
        // abort 或连接关闭
      }
    })();

    return {
      events,
      waitFor(predicate, timeoutMs = 3000) {
        const found = events.find(predicate);
        if (found) return Promise.resolve(found);
        return new Promise<HubEvent>((resolve, reject) => {
          const waiter = { predicate, resolve };
          waiters.push(waiter);
          setTimeout(() => {
            const index = waiters.indexOf(waiter);
            if (index >= 0) {
              waiters.splice(index, 1);
              reject(new Error('等待事件超时'));
            }
          }, timeoutMs);
        });
      },
      async close() {
        controller.abort();
        try {
          await pump;
        } catch {
          // ignore
        }
      },
    };
  }

  return { baseUrl: base, call, openStream };
}

// 嵌入式：同一套 handler 直接当 fetch 用，接口与远程客户端完全一致。
```

教学内核源码：mini_opencode/runtime.ts（符号：createMiniOpenCode）

```
export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}
```

demo_28 先录制再关闭服务器，因此回放阶段物理上不可能联网；missError 断言未录制接口会报错。

注意 recordingFetch 把 URL 中的临时端口替换成 http://opencode.test，否则端口每次不同无法回放。

配套案例源码：demos/demo_28_vcr_boundary.mjs

```
// 第 28 章：录制/回放（http-recorder 的 VCR 思路）+ 分包边界检查，守住“客户端不依赖 core”。
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createMiniOpenCode, createClient, resetIdCounter } from '../mini_opencode/index.ts';
import { checkBoundaries } from './demo_04_boundary_check.mjs';

export const name = '28_vcr_boundary';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();
  const server = await rt.listen();

  // ---------- 录制：真实 fetch 发出的每个请求体 + 响应体都进 tape ----------
  const tape = [];
  const recordingFetch = async (url, init) => {
    const response = await fetch(url, init);
    const text = await response.text();
    tape.push({ method: init?.method ?? 'GET', url: String(url).replace(server.baseUrl, 'http://opencode.test'), body: text });
    return new Response(text, { status: response.status, headers: { 'content-type': 'application/json' } });
  };
  const recorder = createClient({ baseUrl: server.baseUrl, fetch: recordingFetch });
  const recorded = [
    await recorder.call('health', {}),
    await recorder.call('agent.list', {}),
    await recorder.call('tool.list', {}),
  ];
  await server.close();

  // ---------- 回放：服务已关，replayFetch 按请求顺序从 tape 取响应，绝不发起真实网络 ----------
  let replayIndex = 0;
  let cacheMisses = 0;
  const replayFetch = async (url) => {
    const normalized = String(url).replace('http://replay.invalid', 'http://opencode.test');
    const entry = tape.find((item) => item.url === normalized);
    if (!entry) { cacheMisses += 1; throw new Error('cache miss'); }
    replayIndex += 1;
    return new Response(entry.body, { status: 200, headers: { 'content-type': 'application/json' } });
  };
  const player = createClient({ baseUrl: 'http://replay.invalid', fetch: replayFetch });
  const replayed = [
    await player.call('health', {}),
    await player.call('agent.list', {}),
    await player.call('tool.list', {}),
  ];
  // 没录过的接口必须暴露为失败而不是偷偷联网
  let missError = null;
  try { await player.call('models.list', {}); } catch (error) { missError = error.message; }

  // ---------- 边界检查 ----------
  const here = dirname(fileURLToPath(import.meta.url));
  const srcDir = join(here, '..', 'mini_opencode');
  const files = {};
  for (const file of readdirSync(srcDir).filter((f) => f.endsWith('.ts'))) files[file] = readFileSync(join(srcDir, file), 'utf8');
  const boundaries = checkBoundaries(files);

  return {
    vcr: {
      tapeLength: tape.length,
      tapeEntries: tape.map((item) => `${item.method} ${new URL(item.url).pathname}`),
      replayIndex,
      recordedEqualsReplayed: JSON.stringify(recorded) === JSON.stringify(replayed),
      realNetworkCalls: 0,
      cacheMisses,
      unrecordedRequestError: missError,
    },
    boundaries,
    lesson: 'VCR 把模型/HTTP 响应固化成磁带，让回归测试离线、确定、可审查；import-boundary 测试保证客户端永远不把 core/runtime 拖进浏览器包',
  };
}
```

案例输出快照：outputs/expected/28_vcr_boundary.json

```
{
  "vcr": {
    "tapeLength": 3,
    "tapeEntries": [
      "POST /api/rpc/health",
      "POST /api/rpc/agent.list",
      "POST /api/rpc/tool.list"
    ],
    "replayIndex": 3,
    "recordedEqualsReplayed": true,
    "realNetworkCalls": 0,
    "cacheMisses": 1,
    "unrecordedRequestError": "cache miss"
  },
  "boundaries": {
    "checkedFiles": 5,
    "violations": []
  },
  "lesson": "VCR 把模型/HTTP 响应固化成磁带，让回归测试离线、确定、可审查；import-boundary 测试保证客户端永远不把 core/runtime 拖进浏览器包"
}
```

### 四、动手验证

运行 demo_28，给 recordingFetch 再录一个 models.list，再回放看 missError 是否消失。

### 五、自测题与答案

**问题 1：VCR 和 mock 函数有什么区别？**

参考答案：mock 是手写假响应，容易与真实接口漂移；VCR 记录真实响应，作为可审查的基线文件。

**问题 2：为什么把 unrecorded 设成抛错而不是返回空？**

参考答案：静默成功会掩盖漏测；失败让开发者明确该补录制。

# 第六篇 综合案例与求职表达

## 29 综合案例：修 add() 的 bug——读、搜、改、测、写

### 一、本章目标与前置

- 综合案例把前面零件串成一条真实轨迹：并发 read+grep 定位问题 → edit 修复 → shell npm test 失败 → 再 edit → 测试通过 → write 入口文件 → 文本收尾。

- 脚本化模型每轮只描述“要做什么”，真实执行交给工具快照、管线、权限、虚拟工作区、虚拟 shell 与假 LSP。

- 验证点：drain 5 个 step、5 次工具调用、bugFixed 为真、LSP 诊断清零、事件流可按会话回放且 seq 递增、shell 测试通过计数为 1。

- 第 30 章求职表达会复用这条 trace 作为项目演示脚本：先讲现象，再讲机制，最后讲取舍。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| capstone | 把多个组件放进同一条端到端轨迹的验收案例。 |
| 虚拟 shell handler | 按命令名查表返回预设结果，demo 里 npm test 依据 math.js 内容决定成败。 |
| 可回放 | hub.since(0, sessionID) 取回该会话全部事件且 seq 严格递增。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实使用 OpenCode 修 bug 的路径与此同构：grep 定位、edit/patch 修改、npm test 验证、formatter/LSP 兜底、最终汇报。

教学内核源码：mini_opencode/runtime.ts（符号：createMiniOpenCode）

```
export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}
```

教学内核源码：mini_opencode/loop.ts（符号：SessionRunner）

```
export class SessionRunner {
  deps: RunnerDeps;
  running = new Set<string>();
  stepCounter = 0;
  idleWaiters = new Map<string, (() => void)[]>();
  drainCount = 0;

  constructor(deps: RunnerDeps) {
    this.deps = deps;
  }

  effectiveRules(session: SessionRecord): PermissionRule[] {
    const agent = resolveAgent(this.deps.agents, session.agent);
    return mergeRules(rulesOfAgent(agent, DEFAULT_RULES), session.permissionRules, this.deps.approval.savedRules());
  }

  async prompt(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<{ queued: boolean; itemID: string; done?: Promise<DrainResult | undefined> }> {
    this.deps.store.get(sessionID);
    const session = this.deps.store.get(sessionID);
    const item = this.deps.inbox.add({ sessionID, text, delivery: options.delivery ?? 'steer', source: options.source ?? 'user' });
    this.deps.journal.admit({ id: item.id, sessionID, text, agent: session.agent, model: session.model });
    if (this.running.has(sessionID)) {
      return { queued: true, itemID: item.id };
    }
    const drain = this.drain(sessionID);
    return { queued: false, itemID: item.id, done: drain };
  }

  // 便捷方法：投递并等待本次 drain 结束（queued 时返回 undefined，由正在运行的 drain 负责投递）。
  async send(sessionID: string, text: string, options: { delivery?: 'steer' | 'queue'; source?: string } = {}): Promise<DrainResult | undefined> {
    const result = await this.prompt(sessionID, text, options);
    if (result.done) return await result.done;
    return undefined;
  }

  whenIdle(sessionID: string): Promise<void> {
    if (!this.running.has(sessionID)) return Promise.resolve();
    return new Promise((resolve) => {
      if (!this.idleWaiters.has(sessionID)) this.idleWaiters.set(sessionID, []);
      this.idleWaiters.get(sessionID)!.push(resolve);
    });
  }

  private resolveIdle(sessionID: string): void {
    for (const resolve of this.idleWaiters.get(sessionID) ?? []) resolve();
    this.idleWaiters.delete(sessionID);
  }

  // 把 inbox 里的待投递项变成用户消息。mode='steer' 时只在 step 边界投递 steer 项。
  private deliver(sessionID: string, mode: 'steer' | 'all', phase: 'idle' | 'boundary'): number {
    const items: InboxItem[] = this.deps.inbox.pending(sessionID, mode);
    for (const item of items) {
      this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: item.source, delivery: item.delivery });
      this.deps.inbox.markDelivered(item);
      this.deps.journal.mark(item.id, 'delivered');
      this.deps.emit('session.user', { text: item.text, delivery: item.delivery, source: item.source, phase, step: this.stepCounter }, sessionID);
    }
    return items.length;
  }

  async drain(sessionID: string, options: { force?: boolean } = {}): Promise<DrainResult> {
    if (this.running.has(sessionID)) throw new Error(`会话 ${sessionID} 已在运行`);
    this.running.add(sessionID);
    this.stepCounter = 0;
    this.deps.emit('session.busy', { sessionID }, sessionID);
    let last: DrainResult = { finish: 'empty', steps: 0, assistantText: '', toolCalls: 0 };
    try {
      let rounds = 0;
      while (true) {
        rounds += 1;
        const delivered = this.deliver(sessionID, 'all', 'idle');
        if (delivered === 0 && !(rounds === 1 && options.force)) break;
        last = await this.runSteps(sessionID);
        this.deps.journal.completeDelivered(sessionID);
        if (this.deps.inbox.pending(sessionID).length > 0) continue; // queue 项等空闲后投递
        const verdict = this.deps.onIdle ? this.deps.onIdle(sessionID) : 'wait';
        if (verdict === 'continue') {
          this.deps.inbox.add({ sessionID, text: 'Continue working on the goal. Report progress and next step.', delivery: 'steer', source: 'goal' });
          continue;
        }
        break;
      }
    } finally {
      this.running.delete(sessionID);
      this.deps.emit('session.idle', { sessionID }, sessionID);
      this.resolveIdle(sessionID);
    }
    return last;
  }

  // 每个 provider turn 只发一次请求；有工具调用就继续下一步，没有就结束本次 drain。
  async runSteps(sessionID: string): Promise<DrainResult> {
    const { store, context, hooks, registry, approval, policy } = this.deps;
    const session = store.get(sessionID);
    const agent = resolveAgent(this.deps.agents, session.agent);
    const rules = this.effectiveRules(session);
    let toolCallsTotal = 0;
    let assistantText = '';
    let steps = 0;

    while (steps < this.deps.maxSteps) {
      steps += 1;
      this.stepCounter += 1;
      if (this.deliver(sessionID, 'steer', 'boundary') > 0) {
        // steer 输入切入：下一轮请求会看到这些用户消息
      }
      const firstTime = !session.meta.instructionHashes;
      const reconciled = context.reconcile(session.meta);
      if (!firstTime && reconciled.changed.length > 0) {
        store.addMessage(sessionID, 'system', [
          { type: 'text', text: `[context update] ${reconciled.changed.join(', ')} changed.\n${reconciled.baseline}` },
        ], { contextUpdate: true });
      }

      const compacted = compactSession(session, { window: this.deps.compaction.window, settings: this.deps.compaction.settings });
      if (compacted.compacted) this.deps.emit('session.compacted', { rounds: compacted.rounds, dropped: compacted.droppedMessages, kept: compacted.keptMessages }, sessionID);

      const request = await this.buildRequest(session, agent);
      this.deps.emit('session.request', { step: steps, model: request.model, messages: request.messages.length, tools: request.tools.map((tool: any) => tool.name) }, sessionID);

      const provider = this.deps.getProvider(request.model, sessionID);
      const response = await provider.complete(request);
      const text = response.text ?? '';
      const calls = response.toolCalls ?? [];

      if (text || calls.length) {
        const parts: any[] = [];
        if (text) parts.push({ type: 'text', text });
        for (const call of calls) parts.push({ type: 'tool_call', callID: nextId('call'), name: call.name, input: call.input });
        store.addMessage(sessionID, 'assistant', parts, { step: steps, finishReason: response.finishReason });
        if (text) assistantText = text;
      }
      this.deps.emit('session.assistant', { step: steps, text: truncate(text, 120), toolCalls: calls.map((call: any) => call.name), finishReason: response.finishReason ?? 'stop' }, sessionID);

      if (!calls.length) {
        return { finish: 'stop', steps, assistantText, toolCalls: toolCallsTotal };
      }
      toolCallsTotal += calls.length;

      // 取刚写入的最后一条 assistant 消息里的 tool_call：不能按 meta.step 过滤，因为每次 drain 的 step 都从 1 重新数。
      const lastAssistant = [...store.get(sessionID).messages].reverse().find((message) => message.role === 'assistant');
      const callParts = lastAssistant.parts.filter((part: any) => part.type === 'tool_call') as any[];
      const snapshot = request.__snapshot as ToolDef[];

      // 同一轮的多个工具调用并发执行，但结果按调用顺序写回。
      const results = await Promise.all(
        callParts.map(async (call) => {
          const ctx = this.toolContext(sessionID, call.callID, agent.id, request.model);
          const result = await this.deps.executeToolHook!({ name: call.name, input: call.input, ctx, snapshot, rules });
          return { call, result };
        }),
      );
      for (const { call, result } of results) {
        store.addMessage(sessionID, 'tool', [
          { type: 'tool_result', callID: call.callID, name: call.name, output: result.output, isError: result.isError, metadata: result.metadata ?? { stage: result.stage } },
        ], { callID: call.callID });
      }
    }
    this.deps.emit('session.step_limit', { maxSteps: this.deps.maxSteps }, sessionID);
    return { finish: 'step_limit', steps, assistantText, toolCalls: toolCallsTotal };
  }

  toolContext(sessionID: string, callID: string, agentID: string, model: string): ToolContext {
    return {
      sessionID,
      callID,
      agent: agentID,
      model,
      ask: (action: string, resource: string, detail?: any) => this.deps.approval.ask({ sessionID, action, resource, detail }),
    };
  }

  async buildRequest(session: SessionRecord, agent: AgentDef): Promise<any> {
    const { store, context, hooks, registry, policy, approval } = this.deps;
    const messages = store.project(session.id);
    const rules = this.effectiveRules(session);

    let snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: this.deps.websearch });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    snapshot = snapshot.filter((tool) => !tool.codemode);

    const systemParts: { kind: string; text: string }[] = [{ kind: 'base', text: agent.system ?? DEFAULT_BASE_PROMPT }];
    const baseline = context.renderBaseline();
    const extra = this.deps.extraSystem(session.id, codeTools);
    const instructions = [baseline, extra].filter(Boolean).join('\n\n');
    systemParts.push({ kind: 'instructions', text: instructions });

    const payload: any = {
      sessionID: session.id,
      agent,
      model: session.model,
      systemParts,
      tools: snapshot.map((tool) => ({ name: tool.name, description: tool.description, input: tool.input })),
      droppedNewTools: [] as string[],
    };
    // session.context hook：内置的 per-model 提示词在这里替换或追加 system parts。
    const beforeHookNames = new Set(payload.tools.map((tool: any) => tool.name));
    await hooks.run('session', 'context', payload);
    payload.droppedNewTools = payload.tools.filter((tool: any) => !beforeHookNames.has(tool.name)).map((tool: any) => tool.name);
    payload.tools = payload.tools.filter((tool: any) => beforeHookNames.has(tool.name));
    if (payload.droppedNewTools.length) this.deps.emit('session.tools_dropped', { names: payload.droppedNewTools }, session.id);

    const system = payload.systemParts.map((part: any) => part.text).filter(Boolean).join('\n\n');
    const chatMessages: ChatMessage[] = messages.map((message) => {
        if (message.role === 'user') return { role: 'user' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        if (message.role === 'system') {
          // 压缩摘要、上下文增量更新都以会话中期系统消息的形式进入请求
          return { role: 'system' as const, text: message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n') };
        }
        if (message.role === 'assistant') {
          const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
          const toolCalls = message.parts.filter((part) => part.type === 'tool_call').map((part: any) => ({ callID: part.callID, name: part.name, input: part.input }));
          return { role: 'assistant' as const, text: text || undefined, toolCalls: toolCalls.length ? toolCalls : undefined };
        }
        const toolResults = message.parts.filter((part) => part.type === 'tool_result').map((part: any) => ({ callID: part.callID, name: part.name, output: part.output, isError: part.isError }));
        return { role: 'tool' as const, toolResults };
      });

    const request: any = {
      model: session.model,
      system,
      messages: chatMessages,
      tools: payload.tools,
      droppedNewTools: payload.droppedNewTools,
    };
    // 执行阶段的可调用集合 = hook 过滤后的快照：被 hook 删掉的工具调用会在 snapshot 阶段失败。
    const finalNames = new Set(payload.tools.map((tool: any) => tool.name));
    const finalSnapshot = [...snapshot, ...codeTools].filter((tool) => finalNames.has(tool.name));
    Object.defineProperty(request, '__snapshot', { value: finalSnapshot, enumerable: false });
    return request;
  }

  // 崩溃恢复：把 admitted / delivered 但未完成的输入重新跑一遍。
  async recover(): Promise<{ resumed: string[]; results: DrainResult[] }> {
    const pending = this.deps.journal.pending();
    const sessionIDs = [...new Set(pending.map((item) => item.sessionID))];
    const results: DrainResult[] = [];
    for (const sessionID of sessionIDs) {
      const first = pending.find((entry) => entry.sessionID === sessionID)!;
      const restored = !this.deps.store.sessions.has(sessionID);
      if (restored) {
        this.deps.store.restore({ id: sessionID, agent: first.agent, model: first.model });
      }
      for (const item of pending.filter((entry) => entry.sessionID === sessionID)) {
        // 新进程里会话是空壳：delivered 项的用户消息也要按日志补回来；admitted 项补消息并推进状态。
        if (item.state === 'admitted' || restored) {
          if (!this.deps.store.get(sessionID).messages.some((message) => message.meta?.inboxID === item.id)) {
            this.deps.store.addMessage(sessionID, 'user', [{ type: 'text', text: item.text }], { inboxID: item.id, source: restored ? 'recovered' : 'recovered-input' });
          }
          this.deps.journal.mark(item.id, 'delivered');
          this.deps.emit('session.recovered', { itemID: item.id, text: item.text }, sessionID);
        }
      }
      results.push(await this.drain(sessionID, { force: true }));
    }
    return { resumed: sessionIDs, results };
  }
}
```

demo_29 的 shellHandlers 用闭包读 holder.fs：holder 在 runtime 创建后赋值，因此 handler 执行时能读到最新文件内容判断 PASS/FAIL。

注意实际脚本里 edit 后测试就已经通过（返回 PASS），第二轮 shell 结果 line 显示 PASS——教程叙述里的“失败先红后绿”是常见真实场景，本 demo 简化为一改即过。

配套案例源码：demos/demo_29_capstone_fix_bug.mjs

```
// 第 29 章：综合案例——读代码 → 定位 bug → 编辑 → 跑测试失败 → 再编辑 → 测试通过 → 事件回放。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '29_capstone_fix_bug';

export async function run() {
  resetIdCounter();
  let holder = null;
  const rt = await createMiniOpenCode({
    model: 'scripted/x',
    initialFiles: {
      '/project/src/math.js': 'export function add(a, b) {\n  return a - b;\n}\n\nexport function mul(a, b) {\n  return a * b;\n}\n',
      '/project/test.js': "import { add } from './src/math.js';\nif (add(2, 3) !== 5) { console.error('FAIL: add(2,3)=' + add(2, 3)); process.exit(1); }\nconsole.log('PASS');\n",
    },
    lspRules: [
      { test: (path, content) => path.endsWith('math.js') && content.includes('a - b'), message: 'TS2365: add() 里写成了减法', severity: 'error' },
    ],
    shellHandlers: {
      'npm test': () => {
        const source = holder.fs.read('/project/src/math.js');
        if (source.includes('return a + b;')) return { stdout: 'PASS\n', stderr: '', exitCode: 0 };
        return { stdout: '', stderr: 'FAIL: add(2,3)=-1\n', exitCode: 1 };
      },
    },
  });
  holder = rt;

  rt.registerProvider(new ScriptedProvider({
    id: 'main', models: ['scripted/x'],
    script: [
      // 第 1 轮：并发读文件 + 搜可疑行
      { toolCalls: [{ name: 'read', input: { path: 'src/math.js' } }, { name: 'grep', input: { pattern: 'return a - b' } }] },
      // 第 2 轮：先改一次 -> 跑测试
      { toolCalls: [{ name: 'edit', input: { path: 'src/math.js', oldString: 'return a - b;', newString: 'return a + b;' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'npm test' } }] },
      // 第 3 轮：顺手补 README 说明并收尾
      { toolCalls: [{ name: 'write', input: { path: 'src/index.js', content: "export * from './math.js';\n" } }] },
      { text: '已修复 add()：把减法改成加法，npm test 通过。' },
    ],
  }));

  const session = rt.store.create({ model: 'scripted/x' });
  const drain = await rt.runner.send(session.id, 'add(2, 3) 返回 -1，帮我修好并跑测试');

  const messages = rt.store.get(session.id).messages;
  const toolResults = messages.flatMap((message) => message.parts).filter((part) => part.type === 'tool_result')
    .map((part) => ({ name: part.name, isError: Boolean(part.isError), output: String(part.output).split('\n')[0].slice(0, 80) }));
  const events = rt.hub.log.map((event) => event.type);
  const replayed = rt.hub.since(0, session.id);

  return {
    drain: { finish: drain.finish, steps: drain.steps, toolCalls: drain.toolCalls, assistantText: drain.assistantText },
    toolResults,
    bugFixed: rt.fs.read('/project/src/math.js').includes('return a + b;'),
    lspDiagnosticsRemaining: rt.lsp.diagnose(rt.fs).length,
    entryFileWritten: rt.fs.exists('/project/src/index.js'),
    eventTypes: events.filter((type, index) => events.indexOf(type) === index),
    replay: {
      sessionEvents: replayed.length,
      seqsContiguous: replayed.every((event, index) => index === 0 || event.seq > replayed[index - 1].seq),
      lastType: replayed[replayed.length - 1]?.type,
    },
    tests: { passed: toolResults.filter((r) => r.name === 'shell' && !r.isError).length, failedReading: toolResults.find((r) => r.name === 'grep')?.output },
    lesson: 'Harness 的全部零件在同一条轨迹里咬合：工具快照/管线 → 权限 → 工作区 → LSP 诊断 → 事件流可回放',
  };
}
```

案例输出快照：outputs/expected/29_capstone_fix_bug.json

```
{
  "drain": {
    "finish": "stop",
    "steps": 5,
    "toolCalls": 5,
    "assistantText": "已修复 add()：把减法改成加法，npm test 通过。"
  },
  "toolResults": [
    {
      "name": "read",
      "isError": false,
      "output": "export function add(a, b) {"
    },
    {
      "name": "grep",
      "isError": false,
      "output": "/project/src/math.js:2: return a - b;"
    },
    {
      "name": "edit",
      "isError": false,
      "output": "Edited /project/src/math.js: 1 replacement(s)"
    },
    {
      "name": "shell",
      "isError": false,
      "output": "PASS"
    },
    {
      "name": "write",
      "isError": false,
      "output": "Wrote /project/src/index.js (27 chars)"
    }
  ],
  "bugFixed": true,
  "lspDiagnosticsRemaining": 0,
  "entryFileWritten": true,
  "eventTypes": [
    "session.created",
    "inbox.added",
    "session.busy",
    "message.added",
    "session.user",
    "session.request",
    "session.assistant",
    "file.written",
    "session.idle"
  ],
  "replay": {
    "sessionEvents": 27,
    "seqsContiguous": true,
    "lastType": "session.idle"
  },
  "tests": {
    "passed": 1,
    "failedReading": "/project/src/math.js:2: return a - b;"
  },
  "lesson": "Harness 的全部零件在同一条轨迹里咬合：工具快照/管线 → 权限 → 工作区 → LSP 诊断 → 事件流可回放"
}
```

### 四、动手验证

运行 demo_29，修改脚本让第一次 npm test 先看到 bug（把 edit 与 shell 顺序调换），观察失败结果 isError 与后续自愈。

### 五、自测题与答案

**问题 1：这条 trace 如何体现“工具调用”与“文本回答”的区别？**

参考答案：每一步都是 LLM 输出 tool_calls + 工具输出写回后再请求；最终文本只是最后一轮无工具调用的产物。

**问题 2：为什么综合验收要看事件而不只看最终文件？**

参考答案：最终文件对了可能是碰巧；事件序列能证明模型看到了正确上下文、走了正确管线、每一步都被记录。

## 30 求职面试表达：把 OpenCode 项目讲成岗位能力

### 一、本章目标与前置

- 面向 Agent 算法工程师：讲清 Loop 的 drain/step、Inbox 两种交付、上下文压缩与项目投影、工具快照与过滤、权限引擎、子代理权限收窄与结果回灌。

- 面向 Agent 产品经理：讲清能力边界（不做沙箱）、审批体验（once/always/reject）、Code Mode 的成本取舍、多前端一致性、企业 policy 与插件信任。

- 表达结构用“问题—机制—代码位置—取舍—验证结果”：例如“上下文会爆 → 七字段压缩 + 尾部保留 + spill → compaction.ts → 压缩丢细节 vs 尾部保留 → demo_10 快照”。

- 可验证的证据链：31 个案例快照、12 个测试文件 95 条断言、一条端到端修 bug 轨迹、import-boundary 零违规——比“我熟悉 Agent 框架”有说服力。

### 二、术语卡

| 术语 | 含义与在本教程中的位置 |
|---|---|
| 行为问题 | 面试官给场景问你会怎么设计、失败会怎样；应答要落到具体组件与边界。 |
| 取舍陈述 | 主动说出方案的代价与不适用场景，展示工程判断。 |
| 证据链 | 代码、测试、快照、演示脚本构成可核验的交付。 |

### 三、真实源码与 mini 源码讲解

真实源码对应：真实面试还会追问真实仓库细节：Bun monorepo 双代并存、protocol 18 组 endpoint、models.dev 缓存 60 分钟刷新、Code Mode 用 acorn。建议对照真实源码复查一遍再讲。

教学内核源码：mini_opencode/index.ts（完整文件）

```
export * from './util.ts';
export * from './transport.ts';
export * from './plugin.ts';
export * from './permission.ts';
export * from './session.ts';
export * from './context.ts';
export * from './compaction.ts';
export * from './workspace.ts';
export * from './tools.ts';
export * from './codemode.ts';
export * from './mcp.ts';
export * from './models.ts';
export * from './skills.ts';
export * from './agents.ts';
export * from './automation.ts';
export * from './loop.ts';
export * from './runtime.ts';
```

教学内核源码：mini_opencode/runtime.ts（符号：createMiniOpenCode）

```
export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}
```

准备三个层次的开场：30 秒讲项目是什么与为什么做；3 分钟讲一条完整链路（以 demo_29 修 bug 为例）；10 分钟按面试官兴趣切入任意组件。

常见追问与回答抓手：为什么不做沙箱→SECURITY.md 与 policy 边界；为什么 Code Mode→2000 token 目录与 search；子代理如何不失控→depth 1、权限收窄、后台 job 与结果回灌。

配套案例源码：demos/demo_29_capstone_fix_bug.mjs

```
// 第 29 章：综合案例——读代码 → 定位 bug → 编辑 → 跑测试失败 → 再编辑 → 测试通过 → 事件回放。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '29_capstone_fix_bug';

export async function run() {
  resetIdCounter();
  let holder = null;
  const rt = await createMiniOpenCode({
    model: 'scripted/x',
    initialFiles: {
      '/project/src/math.js': 'export function add(a, b) {\n  return a - b;\n}\n\nexport function mul(a, b) {\n  return a * b;\n}\n',
      '/project/test.js': "import { add } from './src/math.js';\nif (add(2, 3) !== 5) { console.error('FAIL: add(2,3)=' + add(2, 3)); process.exit(1); }\nconsole.log('PASS');\n",
    },
    lspRules: [
      { test: (path, content) => path.endsWith('math.js') && content.includes('a - b'), message: 'TS2365: add() 里写成了减法', severity: 'error' },
    ],
    shellHandlers: {
      'npm test': () => {
        const source = holder.fs.read('/project/src/math.js');
        if (source.includes('return a + b;')) return { stdout: 'PASS\n', stderr: '', exitCode: 0 };
        return { stdout: '', stderr: 'FAIL: add(2,3)=-1\n', exitCode: 1 };
      },
    },
  });
  holder = rt;

  rt.registerProvider(new ScriptedProvider({
    id: 'main', models: ['scripted/x'],
    script: [
      // 第 1 轮：并发读文件 + 搜可疑行
      { toolCalls: [{ name: 'read', input: { path: 'src/math.js' } }, { name: 'grep', input: { pattern: 'return a - b' } }] },
      // 第 2 轮：先改一次 -> 跑测试
      { toolCalls: [{ name: 'edit', input: { path: 'src/math.js', oldString: 'return a - b;', newString: 'return a + b;' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'npm test' } }] },
      // 第 3 轮：顺手补 README 说明并收尾
      { toolCalls: [{ name: 'write', input: { path: 'src/index.js', content: "export * from './math.js';\n" } }] },
      { text: '已修复 add()：把减法改成加法，npm test 通过。' },
    ],
  }));

  const session = rt.store.create({ model: 'scripted/x' });
  const drain = await rt.runner.send(session.id, 'add(2, 3) 返回 -1，帮我修好并跑测试');

  const messages = rt.store.get(session.id).messages;
  const toolResults = messages.flatMap((message) => message.parts).filter((part) => part.type === 'tool_result')
    .map((part) => ({ name: part.name, isError: Boolean(part.isError), output: String(part.output).split('\n')[0].slice(0, 80) }));
  const events = rt.hub.log.map((event) => event.type);
  const replayed = rt.hub.since(0, session.id);

  return {
    drain: { finish: drain.finish, steps: drain.steps, toolCalls: drain.toolCalls, assistantText: drain.assistantText },
    toolResults,
    bugFixed: rt.fs.read('/project/src/math.js').includes('return a + b;'),
    lspDiagnosticsRemaining: rt.lsp.diagnose(rt.fs).length,
    entryFileWritten: rt.fs.exists('/project/src/index.js'),
    eventTypes: events.filter((type, index) => events.indexOf(type) === index),
    replay: {
      sessionEvents: replayed.length,
      seqsContiguous: replayed.every((event, index) => index === 0 || event.seq > replayed[index - 1].seq),
      lastType: replayed[replayed.length - 1]?.type,
    },
    tests: { passed: toolResults.filter((r) => r.name === 'shell' && !r.isError).length, failedReading: toolResults.find((r) => r.name === 'grep')?.output },
    lesson: 'Harness 的全部零件在同一条轨迹里咬合：工具快照/管线 → 权限 → 工作区 → LSP 诊断 → 事件流可回放',
  };
}
```

案例输出快照：outputs/expected/29_capstone_fix_bug.json

```
{
  "drain": {
    "finish": "stop",
    "steps": 5,
    "toolCalls": 5,
    "assistantText": "已修复 add()：把减法改成加法，npm test 通过。"
  },
  "toolResults": [
    {
      "name": "read",
      "isError": false,
      "output": "export function add(a, b) {"
    },
    {
      "name": "grep",
      "isError": false,
      "output": "/project/src/math.js:2: return a - b;"
    },
    {
      "name": "edit",
      "isError": false,
      "output": "Edited /project/src/math.js: 1 replacement(s)"
    },
    {
      "name": "shell",
      "isError": false,
      "output": "PASS"
    },
    {
      "name": "write",
      "isError": false,
      "output": "Wrote /project/src/index.js (27 chars)"
    }
  ],
  "bugFixed": true,
  "lspDiagnosticsRemaining": 0,
  "entryFileWritten": true,
  "eventTypes": [
    "session.created",
    "inbox.added",
    "session.busy",
    "message.added",
    "session.user",
    "session.request",
    "session.assistant",
    "file.written",
    "session.idle"
  ],
  "replay": {
    "sessionEvents": 27,
    "seqsContiguous": true,
    "lastType": "session.idle"
  },
  "tests": {
    "passed": 1,
    "failedReading": "/project/src/math.js:2: return a - b;"
  },
  "lesson": "Harness 的全部零件在同一条轨迹里咬合：工具快照/管线 → 权限 → 工作区 → LSP 诊断 → 事件流可回放"
}
```

### 四、动手验证

对着镜子用 3 分钟讲完 demo_29 的完整链路，并回答“如果模型绕过权限尝试起子代理或读 .env 会怎样”。

### 五、自测题与答案

**问题 1：面试官问“你这个和 LangChain 有什么区别”怎么答？**

参考答案：不说谁好谁坏，讲关注点不同：本教程讲的是 Harness 工程机制（循环控制、上下文预算、工具快照、权限与审批、事件溯源），不是链式编排 API。

**问题 2：如果被追问“生产上还缺什么”？**

参考答案：事件与 journal 持久化、真实进程沙箱、并发会话隔离、MCP 生命周期管理与重连、成本与用量可观测，以及针对真实模型的 VCR 回归集。

# 附录 A 术语表

Harness：围绕模型搭建的执行外壳，包含循环、上下文、工具、权限、会话、协议与治理。

Provider：模型调用适配器，统一接收请求并返回文本与工具调用。

Snapshot：每步请求前按权限、策略与模型族过滤得到的工具集合。

Code Mode：用唯一 execute 工具承载大量插件/MCP 工具的模式，靠目录预算与 search 控制成本。

MCP：Model Context Protocol，用 JSON-RPC 接入外部工具、资源与说明。

steer / queue：Inbox 的两种交付语义：step 边界切入，或空闲后投递。

Drain / Step：一次推进到空闲 / 一轮模型请求加工具执行。

Compaction：上下文超阈值后的七字段摘要压缩，只改投影不改历史。

Spill：工具输出超限时头尾保留、中间落盘并给出路径。

VCR：记录并回放 HTTP 响应的测试技法。

managed policy：企业级硬禁用工具/供应商/MCP/技能/联网的配置。

worktree：隔离的工作树副本，用于并行或实验性修改。

# 附录 B 案例索引（31 个）

- 0.2 TypeScript 最小语法与 Effect 分层直觉 → demos/prelude_effect_layer.mjs

- 0.3 SSE、事件游标与断线重放 → demos/prelude_sse_cursor.mjs

- 1 Provider 抽象与多供应商切换 → demos/demo_01_provider_swap.mjs

- 2 事件总线与多客户端一致性 → demos/demo_02_two_clients.mjs

- 3 RPC 协议、错误码与生成式客户端 → demos/demo_03_protocol_client.mjs

- 4 分层边界：import-boundary 测试 → demos/demo_04_boundary_check.mjs

- 5 五域 Hook 与插件模型 → demos/demo_05_plugin_hooks.mjs

- 6 会话、消息与 Part 模型 → demos/demo_06_session_parts.mjs

- 7 Inbox：steer 与 queue 的交付语义 → demos/demo_07_inbox_steer_queue.mjs

- 8 Agent Loop：drain、step 与崩溃恢复 → demos/demo_08_loop_drain_step.mjs

- 9 系统上下文：AGENTS.md 指令源与 per-model 提示词 → demos/demo_09_instruction_sources.mjs

- 10 上下文压缩与工具输出落盘 → demos/demo_10_compaction_spill.mjs

- 11 工具注册表、每步快照与 per-model 过滤 → demos/demo_11_tool_registry.mjs

- 12 工具执行管线：快照、权限、Hook 与结果 → demos/demo_12_tool_pipeline.mjs

- 13 Code Mode：目录预算、search 与 vm 执行器 → demos/demo_13_codemode.mjs

- 14 MCP：stdio 握手、工具发现与资源读取 → demos/demo_14_mcp_stdio.mjs

- 15 models.dev、wire 编码与 Claude Agent 桥接 → demos/demo_15_models_llm.mjs

- 16 权限规则引擎：last-match-wins 与通配符 → demos/demo_16_permission_rules.mjs

- 17 审批流：once、always、reject 与挂起失败 → demos/demo_17_ask_flow.mjs

- 18 不做沙箱的安全模型：风险与缓解 → demos/demo_18_no_sandbox.mjs

- 19 Shell Hook、超时与 PTY 会话 → demos/demo_19_shell_pty.mjs

- 20 编辑、补丁、LSP 诊断与 Worktree → demos/demo_20_edit_lsp.mjs

- 21 Agent 即数据：内置 7 个 Agent 与 Markdown 定义 → demos/demo_21_agent_md.mjs

- 22 Subagent：后台任务、权限收窄与结果回灌 → demos/demo_22_subagent_task.mjs

- 23 Skills：SKILL.md 发现、目录块与按需加载 → demos/demo_23_skills.mjs

- 24 Goal 评审循环与 Schedule 定时触发 → demos/demo_24_goal_schedule.mjs

- 25 三种扩展点与它们的权限面 → demos/demo_25_custom_tool_plugin.mjs

- 26 嵌入式客户端 vs 真实 HTTP 服务器 → demos/demo_26_embedded.mjs

- 27 多前端渲染、断线重连与权限事件 → demos/demo_27_multi_frontend.mjs

- 28 录制回放（VCR）与边界检查 → demos/demo_28_vcr_boundary.mjs

- 29 综合案例：修 add() 的 bug——读、搜、改、测、写 → demos/demo_29_capstone_fix_bug.mjs

- 30 求职面试表达：把 OpenCode 项目讲成岗位能力 → demos/demo_29_capstone_fix_bug.mjs

# 附录 C 命令速查

- node demos/run_all.mjs --list

- node demos/run_all.mjs

- node demos/run_all.mjs --check

- node --test tests/*.test.mjs

- node demos/demo_29_capstone_fix_bug.mjs

# 附录 D 测试清单（12 个文件 / 95 条断言）

- util-plugin.test.mjs（8）：nextId、glob、truncate、clone、HookBus 顺序与解绑、插件安装

- transport.test.mjs（8）：EventHub 游标、Router 错误码、handler、HTTP 服务器与 SSE、embedded

- tools.test.mjs（10）：注册表、perModelFilter、快照过滤、resourceFor、管线各阶段失败语义

- permission.test.mjs（12）：last-match-wins、默认规则、内置 agent 规则、merge、child 收窄、glob 包含天花板、审批三态、policy

- session-inbox.test.mjs（7）：会话创建、消息、fork、project、restore、Inbox 语义与运行中投递

- context-compaction.test.mjs（8）：ContextService 哈希增量、per-model 插件、压缩阈值、七字段、二次合并、spill

- loop.test.mjs（6）：stop、两步工具、step_limit、并发 drain、崩溃恢复、prompt done

- codemode-mcp.test.mjs（6）：catalog 预算、runCodeMode、MCP 握手、工具发现、registerMcp

- models.test.mjs（8）：快照回退、缓存命中、resolveModel、三种 wire 编码、envelope、bridge、ScriptedProvider

- agents-subagent.test.mjs（7）：内置 agent、md 解析、resolve/depth、子规则、子代理端到端、守卫、权限拒绝

- skills-automation.test.mjs（7）：parseSkillMd、发现规则、policy 屏蔽、Goal 三场景、Schedule lease 互斥

- workspace.test.mjs（8）：VirtualFS、applyEdit、patch、FakeLsp、Shell 超时、PTY、worktree、spill 落盘

# 附录 E 学习进度与去重记录模板

| 章 | 案例/命令 | 产物 | 验收状态 |
|---|---|---|---|
| 示例：第 12 章 | node demos/demo_12_tool_pipeline.mjs | 快照 12_tool_pipeline.json | 通过/待复盘 |
