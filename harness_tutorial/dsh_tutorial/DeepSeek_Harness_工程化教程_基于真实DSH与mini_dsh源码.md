# DeepSeek Harness 工程化教程

基于真实 DSH 架构与可运行 mini_dsh 源码

定位：面向 Agent 算法工程师与 Agent 产品经理的机制级、项目驱动、可验收学习材料。

# 教程使用说明

- 每个章节按照学习目标、机制解释、源码讲解、动手验证和自测问题组织。

- 所有核心 demo 均可离线运行，不需要 API Key，也不会修改真实系统文件。

- 学习重点不是记住 DSH 的包名，而是理解 Harness 各组件如何协作、如何替换以及替换的代价。

# 第零篇 前置课

## 0.1 运行环境：Node、pnpm 与真实 DSH 的版本边界

### 学习目标与核心问题

- 真实 DSH 是 TypeScript Agent Harness，不是模型权重；它负责把模型、工具、会话、沙箱和界面组装成可运行 Agent。

- 官方 npm 包声明了更高的 Node 版本要求，因此本机 Node 22 不直接运行真实 DSH，但可以运行零依赖教学内核。

- mini_dsh 使用 Node 内置 TypeScript 类型剥离和 node:test，避免安装框架、模型 SDK 或第三方测试库。

- 学习时先把真实 DSH 的工程边界看清楚，再用可运行的最小实现解释机制，避免把命令行操作误当成架构原理。

### 术语卡

**类型剥离：**Node 22 直接运行 .ts 时擦除类型注解，不生成 JS，因此只能用可擦除语法。

**版本边界：**真实 DSH 的 npm 包要求更高 Node 版本；教学版零依赖内核可在当前 Node 上离线运行。

### 源码讲解与机制分析

源码文件：package.json，完整代码

```
{
  "name": "mini-dsh-tutorial",
  "version": "1.0.0",
  "private": true,
  "type": "module",
  "description": "零第三方依赖的 DeepSeek Harness 教学复刻",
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

package.json 声明 type=module、engines 与 test/check 脚本；tsconfig.json 用 erasableSyntaxOnly 禁止 enum、namespace 等需要额外编译的语法，allowImportingTsExtensions 允许源码直接写 .ts 后缀导入。

这说明“真实仓库跑不起来”与“机制学不会”是两件事：本教程用真实 DSH 的参考包与文档对齐职责，用零依赖 mini_dsh 复刻可在本机验证的行为；遇到版本差异时以 reference_packages 与 package.json 的声明为准，而不是靠记忆。

### 动手验证

执行 node --test tests/*.test.mjs，确认零依赖内核在当前 Node 环境中可运行。

### 自测题与答案

**题 1：为什么教学版不需要 pnpm install 就能跑？**

**参考答案：**内核只用 Node 内置模块与原生类型剥离，测试用 node:test；真实 DSH 的依赖与构建链不在教学运行时路径上。

**题 2：erasableSyntaxOnly 限制了哪类写法？**

**参考答案：**enum、namespace、参数属性等需要编译产物的 TS 语法；这保证源码可以被 Node 直接执行。

## 0.2 TypeScript 与 Cordis 最小语法

### 学习目标与核心问题

- TypeScript 接口只在编译或类型检查阶段存在，运行时真正保留下来的是对象、函数和字符串形式的服务名。

- Plugin、ToolDefinition、SessionEvent、LLMResponse 等类型定义了组件之间的契约，降低了插件之间的隐式耦合。

- 工具函数 createId 让教学输出可重复，避免随机 UUID 导致快照每次都变化。

- 零基础阅读源码时先区分类型注解和运行时语句，再追踪对象如何被创建、传递和释放。

### 术语卡

**interface / type：**只在类型检查阶段存在，运行时被擦除；真正传递的是对象、函数和字符串服务名。

**服务契约：**以名称和接口形状约定的可替换能力，例如 ToolDefinition、LLMProvider、ShellExecutor。

### 源码讲解与机制分析

源码文件：types.ts，完整代码

```
/**
 * mini_dsh 公共类型。
 * 真实 DSH/Cordis 的类型更复杂，这里保留教学所需的最小契约。
 */

export type Disposer = () => void | Promise<void>;
export type MaybePromise<T> = T | Promise<T>;

export type FiberState =
  | 'PENDING'
  | 'LOADING'
  | 'ACTIVE'
  | 'FAILED'
  | 'UNLOADING'
  | 'DISPOSED';

export interface ContextLike {
  get<T = unknown>(name: string): T | undefined;
  has(name: string): boolean;
}

export interface PluginConfig {
  id?: string;
  name?: string;
  disabled?: boolean;
  config?: Record<string, unknown>;
}

export interface PluginDefinition<Config = Record<string, unknown>> extends PluginConfig {
  inject?: string[];
  provide?: string[];
  apply(ctx: any, config: Config): MaybePromise<void | Disposer>;
}

export type PluginFunction<Config = Record<string, unknown>> = (
  ctx: any,
  config: Config,
) => MaybePromise<void | Disposer>;

export type Plugin<Config = Record<string, unknown>> =
  | PluginDefinition<Config>
  | PluginFunction<Config>;

export type Role = 'user' | 'assistant' | 'system' | 'tool';

export interface ChatMessage {
  role: Role;
  content: string;
  toolCallId?: string;
  toolName?: string;
  toolCalls?: ToolCall[];
}

export interface ToolCall {
  id: string;
  name: string;
  arguments: Record<string, unknown>;
}

export interface ToolDefinition {
  name: string;
  description: string;
  inputSchema: Record<string, unknown>;
  execute(args: Record<string, unknown>, ctx?: any): MaybePromise<ToolResult>;
}

export interface ToolResult {
  content: string;
  isError?: boolean;
  metadata?: Record<string, unknown>;
}

export type SessionEventType =
  | 'turn/start'
  | 'turn/end'
  | 'user/message'
  | 'system/message'
  | 'assistant/message'
  | 'tool/call'
  | 'tool/result'
  | 'compaction/summary';

export interface SessionEvent {
  id: string;
  type: SessionEventType;
  timestamp: string;
  payload: Record<string, unknown>;
}

export type SandboxMode = 'read-only' | 'workspace-write' | 'danger-full-access';

export interface LLMResponse {
  content: string;
  toolCalls?: ToolCall[];
  usage?: {
    inputTokens: number;
    outputTokens: number;
  };
  provider: string;
  model: string;
}

export interface LLMProvider {
  name: string;
  models: string[];
  complete(messages: ChatMessage[], tools: ToolDefinition[], options?: Record<string, unknown>): MaybePromise<LLMResponse>;
}

export interface SkillDefinition {
  name: string;
  description: string;
  instructions: string;
  metadata?: Record<string, unknown>;
}

export interface MCPServerDefinition {
  name: string;
  tools: ToolDefinition[];
  resources?: Array<{ uri: string; content: string }>;
}

export interface ProfileEntry {
  id: string;
  plugin: string;
  disabled?: boolean;
  config?: Record<string, unknown>;
}

export interface Profile {
  id: string;
  entries: ProfileEntry[];
}
```

源码文件：utils.ts，完整代码

```
let counter = 0;

/** 生成稳定的教学用 ID，避免 demo 快照中出现随机 UUID。 */
export function createId(prefix = 'id'): string {
  counter += 1;
  return `${prefix}_${counter.toString(16).padStart(4, '0')}`;
}

export function resetIdCounter(): void {
  counter = 0;
}

export function now(): string {
  return '2026-12-23T00:00:00.000Z';
}

export function pretty(value: unknown): string {
  return JSON.stringify(value, null, 2);
}
```

types.ts 定义 Plugin、FiberState、ToolDefinition、SessionEvent、LLMResponse 等契约；utils.ts 的 createId 与 now 让输出确定，保证快照可复现。

阅读 Cordis 风格代码时先区分两件事：运行时真正存在的是 Context、Fiber、EventBus 对象与字符串 key；类型只是告诉编辑器和读者“这个 key 取出来长什么样”。因此替换实现不需要继承同一个类，只要 provide 的名称与形状对上。

### 动手验证

打开 types.ts，逐一指出 ToolCall、ToolDefinition、SessionEvent 分别在哪个运行时环节被使用。

### 自测题与答案

**题 1：为什么插件之间用字符串服务名而不是相互 import 类？**

**参考答案：**服务名让 Consumer 只依赖契约，Provider 可在运行时替换；import 具体类会把编译期依赖写死，也容易形成环。

**题 2：createId 固定计数器破坏了什么、换来了什么？**

**参考答案：**破坏真实唯一性（只在单进程确定序列内有意义），换来快照可重复、测试可断言。

## 0.3 Agent Loop 与事件直觉

### 学习目标与核心问题

- Agent 的核心不是一次模型调用，而是“模型响应、工具执行、再次请求”的持续循环。

- 事件让插件可以在不修改主流程的情况下观察、包装、短路或并行处理某个环节。

- waterfall 的 next 函数表达责任传递：策略插件可以修改输入后继续，也可以不调用 next 直接拦截。

- emit、parallel、serial、bail 的差异决定了调用方是否等待、是否有返回值以及何时停止。

### 术语卡

**emit / parallel / serial / bail：**四种事件分发：顺序观察、并行收集、串行传递、遇到首个非空即短路。

**waterfall：**洋葱式包装：每个监听器拿到 payload 与 next，可改写后继续、也可不调 next 直接短路。

### 源码讲解与机制分析

源码文件：events.ts，完整代码

```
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
```

events.ts 里 emit 顺序 await 每个监听器但忽略返回值；parallel 用 Promise.all 收集；serial 把上一个返回值作为下一个 payload；bail 遇到非 undefined/null 立刻返回；waterfall 用递归 dispatch 把 next 传给当前监听器，最后一个监听器之后返回 payload 本身。

选择语义要看消费者需要什么：审计要“都能看到且不改变结果”用 emit；工具执行管线要“每一层都能改参数/拦截”用 waterfall；插件探测“谁能处理这个请求”用 bail；聚合多个独立检查结果用 parallel。

### 动手验证

自己写出一个 pre-execute 监听器，分别实现放行、改写参数和拒绝调用三种行为。

### 自测题与答案

**题 1：waterfall 中某个监听器不调用 next 直接返回，会发生什么？**

**参考答案：**后续监听器不再执行，dispatch 返回该监听器的返回值；这就是短路拦截，也意味着其后的审计/清理逻辑会被跳过。

**题 2：为什么审计日志不能放在 bail 链里靠后？**

**参考答案：**bail 在第一个非空结果处停止，后面的监听器不会运行；审计必须用 emit 或放在 waterfall 中最外层包裹。

## 0.4 DSH 仓库地图与 Harness 组成总图

### 学习目标与核心问题

- Harness 组成包括 Loop、上下文、工具、MCP、Skill、记忆、任务规划、沙箱、审批、子代理、协议和可观测。

- runtime.ts 把这些服务放入同一套插件运行时，index.ts 统一导出，便于外部按需导入。

- 真实 DSH 的 package 名称只是代码组织方式；学习主线必须回到组件职责和数据流。

- 后续章节按 Harness 组件展开，而不是按目录名机械介绍。

### 术语卡

**Harness 组成：**Loop、上下文、工具、MCP、Skill、记忆、规划、沙箱、审批、子代理、协议、可观测与自修改。

**组装入口：**createMiniDsh 先挂 corePlugin 提供核心服务，再挂 builtinToolsPlugin 注册模型可见工具。

### 源码讲解与机制分析

源码文件：runtime.ts，完整代码

```
import { Context } from './context.ts';
import { AgentLoop } from './loop.ts';
import { LLMService } from './llm.ts';
import { MCPClientService } from './mcp.ts';
import { MemoryService } from './memory.ts';
import { PlanningService } from './planning.ts';
import { ProfileLoader } from './profile.ts';
import { SystemPromptService } from './prompt.ts';
import { SandboxService } from './sandbox.ts';
import { SessionRegistry } from './session.ts';
import { ShellService, TerminalService } from './shell.ts';
import { SkillService } from './skills.ts';
import { SubagentRegistry } from './subagents.ts';
import { ToolRegistryService } from './tools.ts';
import { VirtualFS } from './fs.ts';
import { JobService } from './jobs.ts';
import { RPCGateway } from './rpc.ts';
import { ComputerUseService } from './computer.ts';
import { builtinToolsPlugin } from './builtins.ts';

const corePlugin = {
  name: 'mini-dsh-core',
  apply(ctx: Context) {
    ctx.provide('systemPrompt', new SystemPromptService());
    ctx.provide('llm', new LLMService());
    ctx.provide('sessions', new SessionRegistry());
    ctx.provide('tools', new ToolRegistryService(ctx));
    ctx.provide('sandbox', new SandboxService());
    ctx.provide('fs', new VirtualFS(ctx.get('sandbox') as SandboxService, {
      '/workspace/README.md': '# mini_dsh workspace',
    }));
    ctx.provide('shell', new ShellService());
    ctx.provide('terminals', new TerminalService());
    ctx.provide('memory', new MemoryService());
    ctx.provide('planning', new PlanningService());
    ctx.provide('subagents', new SubagentRegistry());
    ctx.provide('skills', new SkillService());
    ctx.provide('mcp', new MCPClientService());
    ctx.provide('profiles', new ProfileLoader());
    ctx.provide('jobs', new JobService());
    ctx.provide('rpc', new RPCGateway());
    ctx.provide('computer', new ComputerUseService());
    ctx.provide('agentLoop', new AgentLoop(ctx));
  },
};

/** 创建一个零依赖、可离线运行的 mini_dsh 运行时。 */
export async function createMiniDsh(options: { withBuiltins?: boolean } = {}): Promise<Context> {
  const ctx = Context.createRoot();
  await ctx.plugin(corePlugin);
  if (options.withBuiltins !== false) {
    await ctx.plugin(builtinToolsPlugin);
  }
  return ctx;
}

export { corePlugin };
```

源码文件：index.ts，完整代码

```
export * from './types.ts';
export * from './utils.ts';
export * from './events.ts';
export * from './fiber.ts';
export * from './context.ts';
export * from './session.ts';
export * from './prompt.ts';
export * from './tools.ts';
export * from './llm.ts';
export * from './sandbox.ts';
export * from './fs.ts';
export * from './shell.ts';
export * from './approval.ts';
export * from './memory.ts';
export * from './planning.ts';
export * from './subagents.ts';
export * from './skills.ts';
export * from './mcp.ts';
export * from './profile.ts';
export * from './jobs.ts';
export * from './rpc.ts';
export * from './computer.ts';
export * from './loop.ts';
export * from './builtins.ts';
export * from './runtime.ts';
```

runtime.ts 的 corePlugin 依次 provide systemPrompt、llm、sessions、tools、sandbox、fs、shell、terminals、memory、planning、subagents、skills、mcp、profiles、jobs、rpc、computer 与 agentLoop；builtinToolsPlugin 再把这些服务包装成 echo、read_file、write_file、list_files、load_skill 等工具。

读代码时建议从 createMiniDsh 出发画两条线：一条是“服务谁提供、谁消费”，另一条是“事件谁发布、谁监听”。后面每章都是在这张图上放大一个节点；如果某个机制说不清它改的是服务、事件还是工具定义，说明还没读到位。

### 动手验证

不看目录，默写出至少十个 Harness 组件，并说明它们服务的运行时问题。

### 自测题与答案

**题 1：createMiniDsh({withBuiltins:false}) 会缺什么？**

**参考答案：**缺 builtinToolsPlugin 注册的模型可见工具，但核心服务仍在；适合测试只关心 Loop/服务而不需要真实工具的路径。

**题 2：为什么 AgentLoop 不直接 new 模型和工具？**

**参考答案：**它只从 Context 取 llm 与 tools 服务；替换 Provider 时 Loop 不改，也方便在测试里注入脚本模型。

# 第一篇 插件化机制与代价

## 1 DSH 定位：为什么一切皆插件

### 学习目标与核心问题

- 插件化不是把文件放进 plugins 目录，而是运行时通过 Context 暴露服务、通过事件扩展流程、通过 Fiber 回收资源。

- 模型、工具、会话、沙箱、Shell、子代理和 UI 都依赖稳定服务契约，因此替换实现时不需要改 Agent Loop。

- DSH 的能力来自服务注册、依赖解析、事件分发和生命周期管理的组合，而不是某个特殊关键字。

- 插件化把编译期写死的调用关系换成运行时组装，因此同时带来灵活性和复杂度。

### 术语卡

**插件：**通过 Context 声明依赖、provide 服务、注册事件/工具/清理函数的可挂载单元。

**万物皆插件：**模型、工具、会话、沙箱、Shell、子代理、UI 都通过稳定服务契约接入，而不是写死在主循环里。

### 源码讲解与机制分析

源码文件：runtime.ts，符号：createMiniDsh

```
export async function createMiniDsh(options: { withBuiltins?: boolean } = {}): Promise<Context> {
  const ctx = Context.createRoot();
  await ctx.plugin(corePlugin);
  if (options.withBuiltins !== false) {
    await ctx.plugin(builtinToolsPlugin);
  }
  return ctx;
}
```

源码文件：events.ts，符号：EventBus

```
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
```

createMiniDsh 只做两件事：创建根 Context、依次 plugin(corePlugin) 与 plugin(builtinToolsPlugin)。核心能力不是 new 出来塞进全局，而是通过 provide 写入根服务表，并用 effect 绑定生命周期。

它成立的前提是契约稳定：Loop 只知道 ctx.get("llm").complete 与 ctx.get("tools").execute；Shell Consumer 只知道 ShellExecutor.execute。替换实现时改的是 provide 的值，不是调用方。代价是链路从静态调用变成运行时查找，排障必须看服务表与事件顺序。

### 动手验证

用一句话解释“为什么替换 Shell Provider 后，主循环和工具消费者可以不改”。

### 自测题与答案

**题 1：为什么说 DSH 的插件化不是“把文件放进 plugins 目录”？**

**参考答案：**目录只是分发方式；真正机制是 Context 服务注册、inject 依赖解析、事件分发与 Fiber 清理，四者缺一不可。

**题 2：替换 Shell Provider 后哪些代码不用改，哪些必须改？**

**参考答案：**AgentLoop 与调用 shell.execute 的 Consumer 不用改；新的 Provider 必须实现 ShellExecutor 接口并处理卸载后 provider 被清空的情况。

# 第一篇 插件化机制

## 2 Context、Service 与 Fiber

### 学习目标与核心问题

- Context 是插件访问能力的入口，提供 get、provide、effect、plugin 和事件分发方法。

- Service 通过稳定名称暴露能力，消费者只依赖名称和接口，不导入具体 Provider 类。

- Fiber 记录一次插件挂载的状态、配置、副作用和清理函数，是插件实例的运行时载体。

- 子 Context 保留作用域，同时通过根服务注册表支持同级插件之间的能力发现。

### 术语卡

**Context：**带作用域的服务查找与事件入口；子 Context 通过 parent 链查服务，provide 写到根服务表。

**Fiber：**一次插件挂载的运行时实例：state、config、effects 列表与 pluginDisposer。

### 源码讲解与机制分析

源码文件：context.ts，符号：Context

```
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
```

源码文件：fiber.ts，符号：Fiber

```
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
```

Context.createRoot 创建 EventBus 与 root Fiber（uid=0, ACTIVE）。plugin() 新建 Fiber，状态从 PENDING → LOADING → ACTIVE；apply 抛错则进入 FAILED 并 dispose 已注册的 effects，再抛出错误。

provide 把服务写进 root.services 并挂到 root 属性上，同时发 service:provided 事件；重复 provide 同名服务直接抛错。Fiber.dispose 先调用 pluginDisposer，再按 effects 的逆序逐个 await disposer，最后置 DISPOSED。逆序的原因与依赖栈一致：后建立的监听器/派生资源通常依赖先建立的服务，先撤销后来的才不会出现“服务已删但监听器还在用”的悬挂引用。

### 动手验证

在调试器或日志中追踪一次 plugin 调用，指出 Fiber 状态如何从 PENDING 进入 ACTIVE。

### 自测题与答案

**题 1：为什么 provide 要检查重复并抛错？**

**参考答案：**同名服务有两个 Provider 时，Consumer 取到哪个取决于注册顺序，行为不可预测；直接抛错把冲突暴露在启动期，而不是运行到一半才诡异。

**题 2：Fiber.dispose 为什么按 effects 逆序执行？**

**参考答案：**后注册的 effect 往往依赖先注册的服务或资源；逆序先拆依赖再拆被依赖，避免清理期间访问已失效对象。

**题 3：插件 apply 抛错后，它已经注册的 effect 会残留吗？**

**参考答案：**不会；catch 分支调用 fiber.dispose 逆序清理已登记 effect，然后才把错误抛出。

## 3 inject、provide 与 effect

### 学习目标与核心问题

- inject 声明依赖后，插件在依赖未就绪时保持等待，启动顺序由依赖图决定，而不是手工排序。

- provide 将服务放入根注册表并发布 service:provided 事件，等待中的插件因此可以继续执行。

- effect 统一管理监听器、定时器、服务注册和外部资源，返回的 disposer 支持精确卸载。

- Fiber 卸载时按相反顺序执行清理函数，避免资源残留和旧监听器继续响应事件。

### 术语卡

**inject：**插件声明自己依赖哪些服务名；未就绪时 plugin() 等待 service:provided，默认 5 秒超时。

**effect：**把监听器、定时器、服务注册等副作用登记到 Fiber，卸载时自动回收。

### 源码讲解与机制分析

源码文件：context.ts，符号：provide, plugin

```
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
```

源码文件：fiber.ts，符号：effect, dispose

```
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
```

plugin() 在 PENDING 状态对 definition.inject 逐个 await waitForService；waitForService 若尚未 provide 就监听 service:provided 并设 5 秒定时器，超时 reject。依赖就绪后进入 LOADING 执行 apply，返回的 disposer 存为 pluginDisposer。

没有 effect 时会出现的三类真实泄漏：一是监听器不回 off，插件卸载后旧回调仍响应事件并访问已销毁状态；二是定时器/句柄不清理，进程不退出或周期任务继续打日志；三是服务注册不删除，后来者 provide 同名服务被“已存在”挡住。effect 统一登记并由 Fiber 逆序回收，把“记得清理”变成结构性保证。provide 同名抛错则避免两个 Provider 静默覆盖导致依赖方拿到不确定实现。

### 动手验证

故意先挂载消费者再挂载提供者，观察依赖等待和服务就绪后的激活过程。

### 自测题与答案

**题 1：inject 的等待顺序由什么决定？如果 A 依赖 B、B 依赖 C，手动挂载顺序反了会怎样？**

**参考答案：**由依赖图与 service:provided 事件决定；先挂 A 时 A 停在 PENDING 等 B，直到 C、B 依次就绪后才激活，不依赖手工排序。

**题 2：waitForService 超时后会发生什么？**

**参考答案：**dispose 掉临时监听并 reject“等待服务超时”；plugin 进入 FAILED 并清理已做副作用。

**题 3：不经过 ctx.effect 直接 bus.on 会有什么问题？**

**参考答案：**Fiber 不知道这个监听器，卸载时不会 removeOwner 或调用其 disposer，旧回调继续运行并可能访问失效状态。

## 4 Definition、Provider、Consumer：能力接缝

### 学习目标与核心问题

- Definition 定义稳定接口，Provider 提供具体实现，Consumer 只通过接口使用能力。

- ShellService 是独占型服务，同一时刻只允许一个 Shell Executor 活跃。

- VirtualShellProvider 基于虚拟 FS 执行命令，避免教学案例启动真实进程。

- 工具插件是 Consumer：它把底层服务包装成模型可见的工具，但不关心命令最终在哪里执行。

### 术语卡

**Definition：**稳定接口契约，例如 ShellExecutor。

**独占型 vs 注册表型：**Shell 只允许一个活跃 Provider；Tool/Subagent/Skill 用 Map 注册多个条目。

### 源码讲解与机制分析

源码文件：shell.ts，符号：ShellService, VirtualShellProvider

```
export class ShellService {
  private provider?: ShellExecutor;

  setProvider(provider: ShellExecutor): () => void {
    if (this.provider) throw new Error('Shell Provider 已存在，请先卸载旧 Provider');
    this.provider = provider;
    return () => {
      if (this.provider?.name === provider.name) this.provider = undefined;
    };
  }

  getProviderName(): string | undefined {
    return this.provider?.name;
  }

  async execute(command: string): Promise<ShellResult> {
    if (!this.provider) throw new Error('尚未注册 Shell Provider');
    return this.provider.execute(command);
  }
}

/** 基于虚拟 FS 的安全 Shell，不启动真实进程。 */

export class VirtualShellProvider implements ShellExecutor {
  name = 'virtual-shell';

  private readonly fs: VirtualFS;

  constructor(fs: VirtualFS) {
    this.fs = fs;
  }

  async execute(command: string): Promise<ShellResult> {
    const [binary, ...args] = command.split(' ');
    switch (binary) {
      case 'pwd':
        return { stdout: '/workspace', stderr: '', exitCode: 0 };
      case 'echo':
        return { stdout: args.join(' '), stderr: '', exitCode: 0 };
      case 'ls':
        return {
          stdout: this.fs.list(args[0] ?? '/workspace').map((file) => file.path).join('\n'),
          stderr: '',
          exitCode: 0,
        };
      case 'cat':
        try {
          return { stdout: this.fs.read(args[0]), stderr: '', exitCode: 0 };
        } catch (error) {
          return { stdout: '', stderr: (error as Error).message, exitCode: 1 };
        }
      default:
        return { stdout: '', stderr: `命令不存在：${binary}`, exitCode: 127 };
    }
  }
}
```

源码文件：builtins.ts，符号：builtinToolsPlugin

```
export const builtinToolsPlugin = {
  name: 'mini-dsh-builtin-tools',
  inject: ['tools', 'fs', 'skills'],
  apply(ctx: any) {
    const echoTool: ToolDefinition = {
      name: 'echo',
      description: '原样返回输入文本',
      inputSchema: {
        type: 'object',
        properties: { text: { type: 'string' } },
        required: ['text'],
      },
      async execute(args): Promise<ToolResult> {
        return { content: String(args.text ?? ''), metadata: { tool: 'echo' } };
      },
    };

    const readFileTool: ToolDefinition = {
      name: 'read_file',
      description: '读取虚拟文件系统中的文件',
      inputSchema: {
        type: 'object',
        properties: { path: { type: 'string' } },
        required: ['path'],
      },
      async execute(args): Promise<ToolResult> {
        try {
          return { content: ctx.fs.read(String(args.path)) };
        } catch (error) {
          return { content: (error as Error).message, isError: true };
        }
      },
    };

    const writeFileTool: ToolDefinition = {
      name: 'write_file',
      description: '向虚拟文件系统写入文件',
      inputSchema: {
        type: 'object',
        properties: {
          path: { type: 'string' },
          content: { type: 'string' },
        },
        required: ['path', 'content'],
      },
      async execute(args): Promise<ToolResult> {
        try {
          ctx.fs.write(String(args.path), String(args.content));
          return { content: `已写入 ${String(args.path)}` };
        } catch (error) {
          return { content: (error as Error).message, isError: true };
        }
      },
    };

    const listFilesTool: ToolDefinition = {
      name: 'list_files',
      description: '列出虚拟文件',
      inputSchema: {
        type: 'object',
        properties: { prefix: { type: 'string' } },
      },
      async execute(args): Promise<ToolResult> {
        const files = ctx.fs.list(String(args.prefix ?? '/workspace'));
        return { content: files.map((file: any) => file.path).join('\n') || '空' };
      },
    };

    const loadSkillTool: ToolDefinition = {
      name: 'load_skill',
      description: '加载技能说明',
      inputSchema: {
        type: 'object',
        properties: { name: { type: 'string' } },
        required: ['name'],
      },
      async execute(args): Promise<ToolResult> {
        const skill = ctx.skills.get(String(args.name));
        if (!skill) return { content: `技能不存在：${String(args.name)}`, isError: true };
        return { content: skill.instructions, metadata: { skill: skill.name } };
      },
    };

    for (const tool of [echoTool, readFileTool, writeFileTool, listFilesTool, loadSkillTool]) {
      ctx.tools.register(tool);
    }
  },
};
```

ShellService.setProvider 在已有 provider 时抛错，返回的 disposer 会清空 provider；VirtualShellProvider 只实现 pwd/echo/ls/cat，不启动真实进程。builtinToolsPlugin 是 Consumer：把 fs、shell、skills 包装成工具，不关心底层是虚拟还是真实实现。

独占型适合“整个会话只能有一个执行环境”的资源（Shell、终端），切换要先卸载旧 Provider；注册表型适合可枚举多项（工具、子代理、技能、MCP server），按名字查找、可动态增删。

### 动手验证

替换两个 Shell Provider，验证同一套 execute 接口可以返回不同结果。

### 自测题与答案

**题 1：为什么 Shell 设计成独占型而不是列表？**

**参考答案：**命令在哪个环境执行必须唯一确定；多个 Shell 并存会让同一命令落到不同环境，路径与权限边界无法解释。

**题 2：builtinToolsPlugin 如何做到不依赖具体 Shell 实现？**

**参考答案：**工具通过 ctx.shell.execute 走 ShellExecutor 契约，替换 provider 后工具代码不变。

## 5 事件、Hook、Profile 与 Bundle 的组装代价

### 学习目标与核心问题

- Profile 用数据化条目描述插件树，Bundle 把配置和可执行代码一起分发。

- 配置层可以启用、禁用或替换插件，但覆盖顺序和整行替换规则会增加排查难度。

- Hook 适合审计、审批、治理和第三方兼容，不适合承载所有业务逻辑。

- 插件化的代价包括调用链变长、生命周期竞态、版本契约、测试组合和供应链风险。

### 术语卡

**Profile：**数据化的插件树条目列表：plugin 名、id、config、disabled；由 ProfileLoader 按序挂载。

**插件化代价：**调用链变长、生命周期竞态、版本契约、组合测试、供应链与排障成本。

### 源码讲解与机制分析

源码文件：profile.ts，符号：ProfileLoader

```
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
```

源码文件：events.ts，符号：EventBus

```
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
```

ProfileLoader.mount 按 entries 顺序查找已注册 factory；缺失即抛错；每条 entry 生成带 id/disabled 的定义并 await ctx.plugin。它只负责挂载，卸载由调用方保存返回的 disposers 逐个执行。

Hook 适合审计、审批、治理和兼容适配，不适合承载核心业务逻辑：监听器多了以后一个事件可能被多层包装，参数被前一层改掉，排障要还原整条链。Profile 的覆盖/禁用同样如此：配置层能替换插件，但最终生效的是哪一份实现、哪条顺序，必须靠启动日志与事件 trace 确认。

### 动手验证

列出插件化在运行时、认知、工程、运维、安全和组织协作上的七类成本。

### 自测题与答案

**题 1：ProfileLoader 挂载到一半某条 entry 失败，前面已挂的插件会怎样？**

**参考答案：**当前实现没有事务回滚：已 push 进局部 disposers 的插件仍处于激活状态，调用方拿不到返回数组就无法统一卸载。生产应 try/catch 逆序 dispose 已挂项后再抛错。

**题 2：Hook 不适合承载所有业务逻辑的原因？**

**参考答案：**多层包装使调用链难追踪、顺序敏感且容易短路；核心业务应显式写在服务里，Hook 只做横切治理。

# 第二篇 核心运行脊柱

## 6 Session 事件溯源

### 学习目标与核心问题

- SessionEvent 只追加、不覆盖，因此可以完整重建模型曾看到的上下文。

- deriveMessages 把事件投影成消息数组，隔离了存储格式和模型接口。

- fork 复制指定数量的事件，并通过结构化克隆避免父子会话共享可变对象。

- 压缩事件之后，投影结果以历史摘要加后续事件的方式重新生成。

### 术语卡

**追加式事件日志：**只 append 不修改的 SessionEvent 列表，是模型可见上下文的唯一事实源。

**事件投影：**deriveMessages 把事件流转换成 ChatMessage 数组，隔离存储格式与模型协议。

### 源码讲解与机制分析

源码文件：session.ts，符号：Session, SessionRegistry

```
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
```

Session.append 生成带 id/type/timestamp/payload 的事件并 push；fork 复制前 N 条事件并对 payload 做 structuredClone，避免父子共享可变对象。deriveMessages 找到最后一条 compaction/summary，有则返回“系统摘要消息 + 之后事件投影”，没有则投影全部。

投影只处理 system/message、user/message、assistant/message、tool/result 四类事件，turn/start、tool/call、compaction/summary 等走 default 丢弃。删除历史事件的代价是双重的：删 user/assistant 会丢失模型当时依据；删 tool/result 会让 assistant 的 toolCalls 悬空，下一轮模型 API 因缺少对应 tool 消息直接报错。因此历史只增不删，压缩用追加 summary 事件而不是改写旧事件。tool/call 不进投影不影响配对：assistant/message 的 payload.toolCalls 已经携带调用 id 与名字，tool/result 带 toolCallId，两者在投影后仍能一一对应。

### 动手验证

构造包含工具调用和压缩事件的会话，检查 deriveMessages 的角色顺序。

### 自测题与答案

**题 1：为什么压缩后不是删除旧消息，而是追加 compaction/summary？**

**参考答案：**历史要可审计、可回溯、可 fork；追加摘要只改变投影，不破坏事实源，也便于比较压缩前后。

**题 2：如果投影结果里出现 assistant.toolCalls 但缺少对应 tool 消息，会发生什么？**

**参考答案：**严格的消息协议会拒绝请求；因此压缩点必须落在完整 exchange 边界，不能把 assistant(toolCalls) 留在摘要后却丢掉其 tool_result。

**题 3：tool/call 事件不参与投影，模型怎么知道调用过什么？**

**参考答案：**assistant/message 的 payload.toolCalls 会投影成 assistant 消息的 toolCalls，tool/result 的 toolCallId 与之配对。

## 7 System Prompt 与工具 Schema

### 学习目标与核心问题

- 系统提示词由多个片段组成，优先级决定渲染顺序，变量插值让工作目录和模型信息可动态注入。

- 工具 Schema 描述名称、说明和参数结构，模型据此选择工具并生成参数。

- 提示词片段和工具注册都应是可逆副作用，插件卸载后自动消失。

- 把所有说明长期塞进上下文会浪费 token，Skill 与提示词片段需要按预算区分。

### 术语卡

**SystemPromptService：**按 id 注册提示词片段，priority 升序渲染，并用 {{var}} 插值变量。

**工具 Schema：**ToolRegistryService.schemas 只导出 name/description/inputSchema，避免把 execute 实现泄露给模型。

### 源码讲解与机制分析

源码文件：prompt.ts，符号：SystemPromptService

```
export class SystemPromptService {
  private sections = new Map<string, { content: string; priority: number }>();

  register(id: string, content: string, priority = 100): () => void {
    if (this.sections.has(id)) throw new Error(`系统提示词片段 ${id} 已存在`);
    this.sections.set(id, { content, priority });
    return () => this.sections.delete(id);
  }

  render(variables: Record<string, string> = {}): string {
    return [...this.sections.values()]
      .sort((a, b) => a.priority - b.priority)
      .map((section) => interpolate(section.content, variables))
      .join('\n\n');
  }

  list(): Array<{ id: string; priority: number }> {
    return [...this.sections.entries()].map(([id, value]) => ({ id, priority: value.priority }));
  }
}
```

register 对同名 id 抛错，render 按 priority 排序后把每个片段做 interpolate（未提供的变量保持原样 {{key}}），用空行连接。AgentLoop 在每轮开始时把 systemPrompt.render({cwd, model}) 作为 system/message 追加进会话。

把提示词拆成片段的好处是插件可分别贡献 persona、工作目录、Plan Mode、技能说明，并按优先级组合；代价是片段冲突时没有结构化合并，只是字符串拼接，优先级相同的注册顺序取决于 Map 插入顺序。

### 动手验证

注册两个提示词片段，改变优先级和变量，检查渲染结果。

### 自测题与答案

**题 1：为什么 system prompt 每轮都 append 新事件而不是覆盖第一条？**

**参考答案：**会话日志只追加，模型每轮看到的 system 是什么必须可审计；覆盖会丢失历史版本。

**题 2：变量未提供时 interpolate 怎么做？**

**参考答案：**保留原 {{key}} 占位符，不抛错；这让缺失变量在输出中可见，但也可能把占位符发给模型。

## 8 Tool Registry 与执行管线

### 学习目标与核心问题

- 工具注册表维护名称和工具定义，重复注册同名工具会快速失败。

- pre-execute 处理权限、审计和参数改写；execute 负责调用工具；post-execute 可改写结果。

- 审批服务在工具执行前请求确认，拒绝时工具主体不会运行。

- 错误结果被标准化为 isError，保证 Loop 能把失败作为下一轮模型上下文。

### 术语卡

**tools/pre-execute：**waterfall 预处理：可改写参数、设 denied/reason 拒绝。

**tools/post-execute：**执行后的 waterfall：可改写结果；生产必须保留原始结果审计基线。

**approvedArgs：**审批通过时对 payload.args 做的 structuredClone 快照；默认执行器执行前比对，不一致即拒绝。

**默认执行器兜底：**默认 tools/execute 执行器捕获工具异常并转成 isError；替换执行器后需自行捕获。

### 源码讲解与机制分析

源码文件：tools.ts，符号：ToolRegistryService

```
export class ToolRegistryService {
  private tools = new Map<string, ToolDefinition>();

  private readonly ctx: Context;

  constructor(ctx: Context) {
    this.ctx = ctx;
    this.ctx.effect(() => this.ctx.on('tools/execute', async (payload: ExecutePayload, next: any) => {
      if (payload.approvedArgs && JSON.stringify(payload.approvedArgs) !== JSON.stringify(payload.args)) {
        return next({
          ...payload,
          result: { content: '工具参数在审批后被修改，拒绝执行', isError: true },
        });
      }
      try {
        const result = await payload.tool.execute(payload.args, this.ctx);
        return next({ ...payload, result });
      } catch (error) {
        const message = error instanceof Error ? error.message : String(error);
        return next({
          ...payload,
          result: { content: `工具执行失败：${message}`, isError: true },
        });
      }
    }), 'default-tool-executor');
  }

  register(tool: ToolDefinition): () => void {
    if (this.tools.has(tool.name)) {
      throw new Error(`工具 ${tool.name} 已注册`);
    }
    this.tools.set(tool.name, tool);
    const cleanup = this.ctx.effect(() => () => this.tools.delete(tool.name), `tool:${tool.name}`);
    return cleanup;
  }

  get(name: string): ToolDefinition | undefined {
    return this.tools.get(name);
  }

  list(): ToolDefinition[] {
    return [...this.tools.values()];
  }

  schemas(): Array<Pick<ToolDefinition, 'name' | 'description' | 'inputSchema'>> {
    return this.list().map(({ name, description, inputSchema }) => ({
      name,
      description,
      inputSchema,
    }));
  }

  async execute(call: ToolCall): Promise<ToolResult> {
    const tool = this.tools.get(call.name);
    if (!tool) {
      return { content: `工具不存在：${call.name}`, isError: true };
    }

    let payload: ExecutePayload = { tool, args: call.arguments };
    payload = await this.ctx.waterfall('tools/pre-execute', payload);
    if (payload.denied) {
      return { content: payload.reason ?? '工具调用被拒绝', isError: true };
    }

    const approval = this.ctx.get<{ request(tool: ToolDefinition, args: Record<string, unknown>): Promise<boolean> }>('approval');
    let approvedArgs: Record<string, unknown> | undefined;
    if (approval) {
      // 审批必须看到 pre-execute 改写后的最终参数；否则就会出现“审批的是 A，执行的是 B”。
      const allowed = await approval.request(tool, payload.args);
      if (!allowed) return { content: '用户拒绝审批', isError: true };
      // 冻结审批时的参数快照；默认执行器执行前会比对，防 tools/execute 阶段二次改参。
      approvedArgs = structuredClone(payload.args);
    }

    payload = await this.ctx.waterfall('tools/execute', { ...payload, args: payload.args, approvedArgs });
    if (!payload.result) {
      return { content: '工具未返回结果', isError: true };
    }

    const postPayload = await this.ctx.waterfall('tools/post-execute', payload);
    return postPayload.result ?? payload.result;
  }
}
```

ToolRegistryService 注册时同名抛错，并用 ctx.effect 登记“删除 Map 项”的清理；构造函数里 effect 注册默认执行器，监听 tools/execute 调 tool.execute。execute(call) 的顺序是：查表 → pre-execute → 看 denied → 审批 → tools/execute waterfall → post-execute。

审批必须放在 pre-execute 之后、execute 之前：pre 可能把危险命令改写成安全命令，也可能把参数补全；审批要看到最终要执行的 payload.args。本版 execute 已改为把 payload.args 传给 approval 与 tools/execute（此前误传原始 call.arguments，会出现“审批的是 A、执行的是 B”）。顺序放反的后果是审批时看到旧参数，审批后参数又被改，用户授权的内容与实际执行不一致。默认执行器已加 try/catch：工具抛错转成 {content:"工具执行失败：…", isError:true}，Loop 可把它写进下一轮上下文；否则异常会冒泡到 AgentLoop.run，跳过 turn/end 与会话收尾。为堵住 tools/execute 瀑布在审批后二次改参，execute() 在审批通过时用 structuredClone 冻结 approvedArgs，默认执行器执行前比对当前 payload.args，不一致直接返回“工具参数在审批后被修改，拒绝执行”；这样即使有 prepend 的 execute 监听器经 next 链改参也执行不到工具。边界也要说清：该比对只在默认执行器内生效，且以存在 approval 服务为前提——没有 approval 时 approvedArgs 为 undefined，比对会整体短路；插件若在监听器里绕过 next 链自行调用 payload.tool.execute()，属于受信代码的链外执行，不在防护范围。post-execute 能改写结果，因此审计基线必须记录原始 result（本教学版未单独存 originalResult，生产应加），并限制可改写结果的插件范围。

### 动手验证

分别测试正常工具、缺失工具、审批拒绝和 Hook 改写结果。

### 自测题与答案

**题 1：为什么 approval 不能放在 pre-execute 之前？**

**参考答案：**pre 可能改写参数；先审批会让用户授权旧参数，执行新参数，形成审批绕过。

**题 2：工具抛异常时若没有 try/catch 会发生什么？**

**参考答案：**异常沿 executeTool 冒泡到 AgentLoop.run，turn/end 不写、会话停在中间态；有了 try/catch 才变成 isError 结果进入下一轮。

**题 3：post-execute 改写结果带来什么审计风险？**

**参考答案：**模型看到的可能不是工具真实输出；必须保留原始结果并记录改写者，否则无法追溯“模型为何这么判断”。

## 9 Agent Loop：运行脊柱

### 学习目标与核心问题

- Loop 先记录用户输入和系统上下文，再进入模型请求与工具执行循环。

- 每次助手响应都追加事件；存在工具调用时逐个记录 call 和 result，然后再次请求模型。

- 没有工具调用时轮次结束，达到最大迭代次数时强制停止，避免无限循环。

- Loop 不直接实现模型或工具，只负责编排，因此组件可以独立替换。

### 术语卡

**AgentRunResult：**sessionId、finalText、response、iterations、finish。

**finish：**stop 表示模型自然收尾；max_iterations 表示最后一轮仍发起工具调用、被迭代上限截断。

### 源码讲解与机制分析

源码文件：loop.ts，符号：AgentLoop

```
export class AgentLoop {
  private readonly maxIterations = 6;

  private readonly ctx: Context;

  constructor(ctx: Context) {
    this.ctx = ctx;
  }

  async run(session: Session, userText: string): Promise<AgentRunResult> {
    session.append('turn/start', { input: userText });
    session.append('user/message', { content: userText });

    const systemPrompt = this.ctx.get<{ render(vars?: Record<string, string>): string }>('systemPrompt');
    if (systemPrompt) {
      session.append('system/message', {
        content: systemPrompt.render({ cwd: '/workspace', model: this.ctx.get<{ getDefault(): { model: string } | undefined }>('llm')?.getDefault()?.model ?? 'scripted-model' }),
      });
    }

    let response: LLMResponse | undefined;
    let iterations = 0;
    let finish: 'stop' | 'max_iterations' = 'stop';

    while (iterations < this.maxIterations) {
      let messages = session.deriveMessages();
      const memory = this.ctx.get<{
        shouldCompact(messages: typeof messages): boolean;
        compact(messages: typeof messages): { summary: string };
      }>('memory');

      if (memory?.shouldCompact(messages)) {
        const compacted = memory.compact(messages);
        session.append('compaction/summary', { summary: compacted.summary });
        messages = session.deriveMessages();
      }

      const toolService = this.ctx.get<{ list(): Array<{ name: string }> }>('tools');
      const llm = this.ctx.get<{
        complete(messages: typeof messages, tools: unknown[], options?: Record<string, unknown>): Promise<LLMResponse>;
      }>('llm');
      if (!llm) throw new Error('缺少 llm 服务');

      response = await llm.complete(messages, toolService?.list() ?? []);
      iterations += 1;
      session.append('assistant/message', {
        content: response.content,
        toolCalls: response.toolCalls ?? [],
      });

      const toolCalls = response.toolCalls ?? [];
      if (toolCalls.length === 0) break;

      for (const call of toolCalls) {
        session.append('tool/call', {
          toolCallId: call.id,
          name: call.name,
          arguments: call.arguments,
        } as Record<string, unknown>);
        const result = await this.executeTool(call);
        session.append('tool/result', {
          toolCallId: call.id,
          toolName: call.name,
          content: result.content,
          isError: result.isError ?? false,
        });
      }

      // 最后一轮仍然发起了工具调用：循环因 maxIterations 被截断，而不是模型自然收尾。
      if (iterations >= this.maxIterations) finish = 'max_iterations';
    }

    session.append('turn/end', { iterations, finish });
    if (!response) throw new Error('Agent Loop 未获得模型响应');
    return {
      sessionId: session.id,
      finalText: response.content,
      response,
      iterations,
      finish,
    };
  }

  private async executeTool(call: ToolCall) {
    const tools = this.ctx.get<{ execute(call: ToolCall): Promise<{ content: string; isError?: boolean }> }>('tools');
    if (!tools) throw new Error('缺少 tools 服务');
    return tools.execute(call);
  }
}
```

run() 顺序是 turn/start、user/message、可选 system/message；每轮 deriveMessages → 可选压缩 → 取 tools/llm → complete → append assistant/message（含 toolCalls）→ 无调用则 break，否则逐条 append tool/call、executeTool、append tool/result。最后 append turn/end({iterations, finish}) 并返回结果。

maxIterations=6 是硬上限，但“到上限”与“正常结束”必须有显式 finish 标志，否则调用方只能猜 iterations==6 是不是异常。本版已在 AgentRunResult 与 turn/end 上增加 finish；若为 max_iterations，调用方应把已有检查点/消息交给上层决定继续还是中止。另一个协议边界：压缩后 deriveMessages 以 system 摘要开头，若摘要后第一条是 tool/result 而没有对应 assistant.toolCalls，严格 API 会拒绝；因此 compact 必须保留完整 exchange，或在投影时丢弃孤立 tool 消息。

### 动手验证

运行 demo_11，核对事件顺序和最终响应。

### 自测题与答案

**题 1：如何区分模型正常结束与达到 maxIterations 被截断？**

**参考答案：**看 result.finish 或 turn/end.payload.finish：stop 是模型无工具调用自然结束，max_iterations 是最后一轮仍有工具调用。

**题 2：压缩后为什么可能出现非法消息序列？**

**参考答案：**压缩可能把 assistant(toolCalls) 截掉却留下 tool/result；投影前必须保证 tool 消息有前置配对，或按 exchange 边界保留。

**题 3：为什么 AgentLoop 不在 executeTool 外面再 catch 一次？**

**参考答案：**工具异常已在默认执行器里标准化为 isError；如果自定义执行器替换了默认执行器又抛错，Loop 仍应兜底，这是生产加固点。

## 10 LLM 多供应商适配

### 学习目标与核心问题

- LLMService 管理 Provider 和默认模型选择，Loop 只调用 complete 接口。

- ScriptedLLMProvider 用确定性脚本模拟模型响应，离线即可覆盖工具调用和最终回答。

- 新增供应商时只需注册符合接口的 Provider，不需要修改 Agent Loop。

- 模型治理还包括超时、重试、用量统计、凭据解析和请求目的声明。

### 术语卡

**LLMService：**按 provider 名注册模型提供者，保存默认 provider/model，complete 时路由。

**ScriptedLLMProvider：**按脚本游标逐次返回固定响应，离线、确定、可快照。

### 源码讲解与机制分析

源码文件：llm.ts，符号：LLMService, ScriptedLLMProvider

```
export class LLMService {
  private providers = new Map<string, LLMProvider>();
  private defaultSelection?: { provider: string; model: string };

  register(provider: LLMProvider): () => void {
    if (this.providers.has(provider.name)) {
      throw new Error(`LLM Provider ${provider.name} 已存在`);
    }
    this.providers.set(provider.name, provider);
    if (!this.defaultSelection) {
      this.defaultSelection = { provider: provider.name, model: provider.models[0] };
    }
    return () => {
      this.providers.delete(provider.name);
      if (this.defaultSelection?.provider === provider.name) {
        const first = this.providers.values().next().value as LLMProvider | undefined;
        this.defaultSelection = first ? { provider: first.name, model: first.models[0] } : undefined;
      }
    };
  }

  setDefault(provider: string, model: string): void {
    const candidate = this.providers.get(provider);
    if (!candidate) throw new Error(`Provider 不存在：${provider}`);
    if (!candidate.models.includes(model)) throw new Error(`模型不存在：${model}`);
    this.defaultSelection = { provider, model };
  }

  getDefault(): { provider: string; model: string } | undefined {
    return this.defaultSelection;
  }

  listProviders(): Array<{ provider: string; models: string[] }> {
    return [...this.providers.values()].map((provider) => ({
      provider: provider.name,
      models: provider.models,
    }));
  }

  async complete(
    messages: ChatMessage[],
    tools: ToolDefinition[],
    options: { provider?: string; model?: string } = {},
  ): Promise<LLMResponse> {
    const selection = options.provider
      ? { provider: options.provider, model: options.model ?? this.defaultSelection?.model }
      : this.defaultSelection;
    if (!selection?.provider) throw new Error('尚未注册 LLM Provider');
    const provider = this.providers.get(selection.provider);
    if (!provider) throw new Error(`Provider 不存在：${selection.provider}`);
    return provider.complete(messages, tools, { model: selection.model });
  }
}

/**
 * 确定性假模型：离线、无 API Key、可重复。
 * 通过脚本逐次返回响应，适合测试和教学快照。
 */

export class ScriptedLLMProvider implements LLMProvider {
  private cursor = 0;
  readonly name: string;
  readonly models: string[];
  private readonly responses: Array<Partial<LLMResponse>>;

  constructor(
    name: string,
    models: string[],
    responses: Array<Partial<LLMResponse>>,
  ) {
    this.name = name;
    this.models = models;
    this.responses = responses;
  }

  async complete(): Promise<LLMResponse> {
    const response = this.responses[Math.min(this.cursor, this.responses.length - 1)];
    this.cursor += 1;
    return {
      content: response.content ?? '',
      toolCalls: response.toolCalls ?? [],
      usage: response.usage ?? { inputTokens: 0, outputTokens: 0 },
      provider: this.name,
      model: this.models[0],
    };
  }
}
```

register 对同名 provider 抛错，首个注册者成为默认；dispose 时若删的是默认 provider，会切到剩余列表的第一个或清空。setDefault 校验 provider 与 model 存在；complete 在 options 指定 provider 时用指定值，否则用默认。

ScriptedLLMProvider 的 cursor 只增不减，超出脚本长度后重复最后一条响应；这解释了为什么循环用例能一直返回工具调用直到 maxIterations。换真实模型时只需实现 LLMProvider.complete，把消息与工具 schema 编码成厂商协议，Loop 不需要改。

### 动手验证

注册两个 Provider，分别指定模型完成调用，再切换默认 Provider。

### 自测题与答案

**题 1：调用 complete 时传了不存在的 provider 会怎样？**

**参考答案：**抛“Provider 不存在”；默认 provider 未注册时抛“尚未注册 LLM Provider”。

**题 2：为什么脚本模型超出响应列表后重复最后一条？**

**参考答案：**为了让“无限工具循环”测试不需要写 6 条相同响应，同时保证确定性。

# 第三篇 执行环境与安全

## 11 文件系统插件

### 学习目标与核心问题

- VirtualFS 不直接信任写入请求，所有读写先经过 SandboxService。

- 文件记录包含路径、内容和修改时间，列表通过前缀过滤实现。

- 替换沙箱策略即可改变文件系统、Shell 和编辑器的写入边界。

- 教学版使用内存文件系统，避免示例误改用户真实文件。

### 术语卡

**VirtualFS：**内存文件表，读写删除前都调用 SandboxService 的 assertRead/assertWrite。

**FS 与 Shell 的关系：**VirtualShellProvider 的 cat/ls 复用 VirtualFS，所以沙箱边界同时约束文件工具与虚拟 Shell。

### 源码讲解与机制分析

源码文件：fs.ts，符号：VirtualFS

```
export class VirtualFS {
  private files = new Map<string, FileRecord>();
  private readonly sandbox: SandboxService;

  constructor(
    sandbox: SandboxService,
    initial: Record<string, string> = {},
  ) {
    this.sandbox = sandbox;
    for (const [path, content] of Object.entries(initial)) {
      this.files.set(path, {
        path,
        content,
        modifiedAt: '2026-12-23T00:00:00.000Z',
      });
    }
  }

  read(path: string): string {
    this.sandbox.assertRead(path);
    const file = this.files.get(path);
    if (!file) throw new Error(`文件不存在：${path}`);
    return file.content;
  }

  write(path: string, content: string): FileRecord {
    this.sandbox.assertWrite(path);
    const record: FileRecord = {
      path,
      content,
      modifiedAt: '2026-12-23T00:00:00.000Z',
    };
    this.files.set(path, record);
    return record;
  }

  delete(path: string): void {
    this.sandbox.assertWrite(path);
    this.files.delete(path);
  }

  exists(path: string): boolean {
    return this.files.has(path);
  }

  list(prefix = '/'): FileRecord[] {
    return [...this.files.values()].filter((file) => file.path.startsWith(prefix));
  }
}
```

read 先 assertRead 再查 Map，不存在抛“文件不存在”；write 先 assertWrite 再写记录并固定 modifiedAt；delete 也要 assertWrite；list(prefix) 只做 path.startsWith 过滤，没有再做沙箱读检查。

这意味着 list 在 read-only 模式仍可枚举，且若前缀传 "/" 会列出所有已写入条目；真实系统应在 list/glob 层同样套用可读范围过滤，避免通过目录枚举侧信道看到工作区外文件。

### 动手验证

在 workspace 内写入文件，再尝试写入工作区外路径，检查错误差异。

### 自测题与答案

**题 1：write 到 /etc/passwd 会被哪一层拦下？**

**参考答案：**VirtualFS.write 调用 sandbox.assertWrite，workspace-write 模式发现规范化后不在 workspaceRoot 内，抛错。

**题 2：list(prefix) 当前有没有沙箱校验？**

**参考答案：**没有；它只按字符串前缀过滤。这是教学简化，生产需在枚举接口复用读权限检查。

## 12 Shell、Subprocess 与 PTY

### 学习目标与核心问题

- ShellService 把命令字符串交给统一 Executor，返回标准输出、错误输出和退出码。

- VirtualShellProvider 支持 pwd、echo、ls、cat 等安全命令，未知命令返回 127。

- TerminalService 模拟 PTY 会话，保留逐行输入。

- 真实 DSH 可把同一接口接到本地进程、沙箱或远程执行环境。

### 术语卡

**ShellExecutor：**name + execute(command) 的契约；ShellService 只允许一个活跃 Provider。

**TerminalService：**按 id 维护命令行的最小 PTY 模拟，open/write/read 记录逐行输入。

### 源码讲解与机制分析

源码文件：shell.ts，符号：ShellService, TerminalService, VirtualShellProvider

```
export class ShellService {
  private provider?: ShellExecutor;

  setProvider(provider: ShellExecutor): () => void {
    if (this.provider) throw new Error('Shell Provider 已存在，请先卸载旧 Provider');
    this.provider = provider;
    return () => {
      if (this.provider?.name === provider.name) this.provider = undefined;
    };
  }

  getProviderName(): string | undefined {
    return this.provider?.name;
  }

  async execute(command: string): Promise<ShellResult> {
    if (!this.provider) throw new Error('尚未注册 Shell Provider');
    return this.provider.execute(command);
  }
}

/** 基于虚拟 FS 的安全 Shell，不启动真实进程。 */

export class TerminalService {
  private sessions = new Map<string, string[]>();

  open(id: string): void {
    this.sessions.set(id, []);
  }

  write(id: string, line: string): void {
    const session = this.sessions.get(id);
    if (!session) throw new Error(`终端不存在：${id}`);
    session.push(line);
  }

  read(id: string): string[] {
    return this.sessions.get(id) ?? [];
  }
}

export class VirtualShellProvider implements ShellExecutor {
  name = 'virtual-shell';

  private readonly fs: VirtualFS;

  constructor(fs: VirtualFS) {
    this.fs = fs;
  }

  async execute(command: string): Promise<ShellResult> {
    const [binary, ...args] = command.split(' ');
    switch (binary) {
      case 'pwd':
        return { stdout: '/workspace', stderr: '', exitCode: 0 };
      case 'echo':
        return { stdout: args.join(' '), stderr: '', exitCode: 0 };
      case 'ls':
        return {
          stdout: this.fs.list(args[0] ?? '/workspace').map((file) => file.path).join('\n'),
          stderr: '',
          exitCode: 0,
        };
      case 'cat':
        try {
          return { stdout: this.fs.read(args[0]), stderr: '', exitCode: 0 };
        } catch (error) {
          return { stdout: '', stderr: (error as Error).message, exitCode: 1 };
        }
      default:
        return { stdout: '', stderr: `命令不存在：${binary}`, exitCode: 127 };
    }
  }
}
```

VirtualShellProvider 按空格切命令，只支持 pwd/echo/ls/cat，未知命令返回 exitCode 127 与 stderr；不解析引号、管道与重定向。TerminalService 只把 write 的行 push 到数组，不代表真实伪终端。

真实 Shell 插件要处理子进程组、超时 kill、stdout/stderr 并发读取、退出码与信号、PTY 的窗口尺寸与 Ctrl-C；这些都不在教学内容里。理解接口边界即可：Consumer 只依赖 ShellExecutor，换成真实执行器不需要改工具层。

### 动手验证

运行 demo_13，确认文件、Shell 和终端输出一致。

### 自测题与答案

**题 1：为什么 ShellService 已有 Provider 时 setProvider 抛错？**

**参考答案：**Shell 是独占资源，多个 Provider 并存会让命令执行环境不确定；必须先卸载旧 Provider。

**题 2：TerminalService 与真实 PTY 的差距？**

**参考答案：**真实 PTY 有伪终端设备、交互式输入输出、信号与流式读；教学版只保存字符串行，用于说明会话概念。

## 13 Sandbox 三档权限

### 学习目标与核心问题

- read-only 禁止写入，workspace-write 只允许写入工作区，danger-full-access 放开路径限制。

- 沙箱不是单独服务于 Shell 的功能，文件、终端、代码运行和编辑工具都共享同一边界。

- 路径合法性检查可以防止相对路径或非法路径绕过规则。

- 真实系统还需要操作系统级隔离，教学版只表达策略层机制。

### 术语卡

**SandboxMode：**read-only、workspace-write、danger-full-access 三档。

**路径规范化：**posix.resolve 折叠 .. 与重复斜杠后再判断相对路径，避免前缀相似与目录穿越。

### 源码讲解与机制分析

源码文件：sandbox.ts，符号：SandboxService

```
export class SandboxService {
  mode: SandboxMode;
  workspaceRoot: string;

  constructor(mode: SandboxMode = 'workspace-write', workspaceRoot = '/workspace') {
    this.mode = mode;
    this.workspaceRoot = posix.resolve(workspaceRoot);
  }

  private normalize(path: string): string {
    if (!path.startsWith('/')) {
      throw new Error(`非法路径：${path}`);
    }
    return posix.resolve(path);
  }

  private isInsideWorkspace(normalized: string): boolean {
    const relative = posix.relative(this.workspaceRoot, normalized);
    return relative === '' || (!relative.startsWith('..') && !posix.isAbsolute(relative));
  }

  assertRead(path: string): void {
    this.normalize(path);
  }

  assertWrite(path: string): void {
    const normalized = this.normalize(path);
    if (this.mode === 'read-only') {
      throw new Error(`read-only 模式禁止写入：${path}`);
    }
    if (this.mode === 'workspace-write' && !this.isInsideWorkspace(normalized)) {
      throw new Error(`workspace-write 模式只能写入 ${this.workspaceRoot}：${path}`);
    }
  }

  describe(): { mode: SandboxMode; workspaceRoot: string } {
    return { mode: this.mode, workspaceRoot: this.workspaceRoot };
  }
}
```

SandboxService 构造时把 workspaceRoot 规范化；assertRead 只要求绝对路径并规范化；assertWrite 先规范化，再按模式判断：read-only 一律拒写，workspace-write 用 posix.relative(root, target) 判断相对路径是否以 .. 开头或为绝对路径。

本版已修复早期只做 path.startsWith(root) 的绕过：/workspace-other/a 与 /workspace/../etc/passwd 现在都会被拒，/workspace/sub/../a 规范化为 /workspace/a 后放行。仍未覆盖的是符号链接解析（realpath）与大小写不敏感文件系统；生产应在规范化后再对父目录 realpath 并确认仍在根内。还要注意沙箱只在策略层约束经过它的组件：子进程自己写文件、Shell 里执行 rm，必须靠 OS 级隔离（bwrap/Landlock/容器）才能拦住，不能只靠 assertWrite。

### 动手验证

遍历三种模式，分别记录工作区内和工作区外写入的结果。

### 自测题与答案

**题 1：为什么 startsWith 校验不够？举两个绕过。**

**参考答案：**/workspace-other/a 共享前缀但不是子目录；/workspace/../etc/passwd 以 /workspace 开头但规范化后是 /etc/passwd。

**题 2：SandboxService 能拦住子进程写文件吗？**

**参考答案：**不能；它只约束调用 assertWrite 的 FS 工具，真实子进程需要 OS 级沙箱与文件系统权限。

**题 3：如何补符号链接绕过？**

**参考答案：**对规范化路径的父目录做 realpath，再相对 workspaceRoot 检查不含 ..，并在打开文件时使用 no-follow 或打开后校验 inode。

## 14 Compaction、Spill 与上下文卸载

### 学习目标与核心问题

- 记忆服务用字符预算模拟 token 预算，超过阈值时触发压缩。

- 压缩保留用户主题和关键事实，旧细节通过摘要形式进入后续上下文。

- Spill 的思想是把大块内容移出模型上下文，在需要时再读取。

- 压缩不是删除历史事件；原始事件仍保留，投影结果发生变化。

### 术语卡

**compaction：**按字符预算判断超限，生成摘要事件并让投影只保留摘要加尾部消息。

**spill：**把超大工具输出移出上下文、落盘保存，模型按路径回读；本教学内核未实现，只讲机制。

### 源码讲解与机制分析

源码文件：memory.ts，符号：MemoryService

```
export class MemoryService {
  private kv = new Map<string, string>();
  compactionThreshold = 500;

  remember(key: string, value: string): void {
    this.kv.set(key, value);
  }

  recall(key: string): string | undefined {
    return this.kv.get(key);
  }

  entries(): Array<{ key: string; value: string }> {
    return [...this.kv.entries()].map(([key, value]) => ({ key, value }));
  }

  shouldCompact(messages: ChatMessage[]): boolean {
    return messages.reduce((sum, message) => sum + message.content.length, 0) > this.compactionThreshold;
  }

  compact(messages: ChatMessage[]): { summary: string; retained: ChatMessage[] } {
    // 连续压缩时，上一轮生成的“历史摘要”已经变成 messages 里的 system 消息。
    // 如果这里只拼 user 消息，旧摘要会被丢掉，信息随压缩次数逐轮衰减；
    // 因此把已有的“历史摘要：”消息一起作为输入，生成合并后的新摘要。
    const previousSummaries = messages
      .filter((message) => message.role === 'system' && message.content.startsWith('历史摘要：'))
      .map((message) => message.content.replace(/^历史摘要：/, ''));
    const userTopics = messages
      .filter((message) => message.role === 'user')
      .map((message) => message.content)
      .join('；');
    const combined = [...previousSummaries, userTopics ? `用户此前讨论过：${userTopics}` : '']
      .filter(Boolean)
      .join('；');
    const retained = messages.slice(-2);
    return {
      summary: `${combined || '无明确主题'}。旧细节已压缩。`,
      retained,
    };
  }
}
```

MemoryService 用 500 字符阈值判断 shouldCompact；compact 现在会同时读取既有“历史摘要：”system 消息与所有 user 消息，合并成新摘要，避免连续压缩把上一轮摘要丢掉；retained 取最后两条消息但 AgentLoop 目前只消费 summary。

连续压缩的信息衰减：如果 compact 只 filter user，第一轮摘要“用户此前讨论过 A”在第二轮被丢掉，只剩 B，模型会忘记 A；本版已把旧摘要作为输入合并。Spill 的分工是“单次工具输出过大”而非“历史太长”：真实实现把全文写到会话目录/临时文件，stub 保留头尾、行数与路径，模型用 read_file/grep 回读；压缩则处理累计历史。两者应在工具返回时先 spill，再在下一轮请求前 compact。

### 动手验证

构造长消息触发 shouldCompact，再检查 compaction/summary 后的投影。

### 自测题与答案

**题 1：连续两次 compact 旧摘要会怎样？修法是什么？**

**参考答案：**旧实现只筛 user 消息，旧摘要（system）被丢弃；修法是把已有“历史摘要：”消息一起并入新摘要，本版已实现并有测试。

**题 2：Spill 与 Compaction 的分工？**

**参考答案：**Spill 针对单个大工具输出外置原文；Compaction 针对整段历史超预算生成摘要。前者保留可回读原文，后者是有损压缩。

**题 3：retained 字段为什么当前没被 Loop 使用？**

**参考答案：**AgentLoop 只 append summary 事件，之后 deriveMessages 用摘要+尾部事件重建；retained 是教学演示字段，生产应明确由谁消费。

## 15 Approval 与安全护栏

### 学习目标与核心问题

- 审批策略包括 always-allow、ask 和 always-deny，ask 模式使用队列模拟用户选择。

- 每次审批请求都记录工具名和参数，便于回放和审计。

- 审批是人机协同边界，不应被模型答案或普通对话绕过。

- 工具执行管线将审批放在主体运行前，拒绝时不会产生副作用。

### 术语卡

**ApprovalPolicy：**always-allow / ask / always-deny 三种策略；ask 从 FIFO answers 队列取答案，默认没有答案时拒绝。

**审批审计：**至少记录 sessionID、时间、工具、参数、决策、原因与审批人；教学版只存 tool+arguments。

**审批后参数冻结：**审批通过时对 payload.args 做 structuredClone；默认执行器执行前比对，防止 tools/execute 瀑布二次改参。

### 源码讲解与机制分析

源码文件：approval.ts，符号：ApprovalService

```
export class ApprovalService {
  policy: ApprovalPolicy;
  private answers: boolean[] = [];
  readonly requests: Array<{ tool: string; arguments: Record<string, unknown> }> = [];

  constructor(policy: ApprovalPolicy = 'ask') {
    this.policy = policy;
  }

  enqueueAnswer(answer: boolean): void {
    this.answers.push(answer);
  }

  async request(tool: ToolDefinition, args: Record<string, unknown>): Promise<boolean> {
    this.requests.push({ tool: tool.name, arguments: args });
    if (this.policy === 'always-allow') return true;
    if (this.policy === 'always-deny') return false;
    return this.answers.shift() ?? false;
  }
}
```

ApprovalService.request 先把 {tool, arguments} 记入 requests，再按策略返回：always-allow 直接 true，always-deny 直接 false，ask 用 answers.shift() ?? false。它位于 pre-execute 之后、tools/execute 之前，所以记录的是最终参数。

防绕过不能只靠一次拒绝：模型可能把 `rm -rf build` 改成 `rm -fr build`、换 shell 工具或拆成多条命令；规则应对命令做解析/前缀白名单，并在拒绝后把原因作为工具错误回传，让模型知道哪条规则被触发。审计最小字段至少要有 sessionID、request id、时间、工具名、完整参数、决策、拒绝原因、审批来源；并发 ask 时 FIFO 答案会错配到别的请求，生产必须按 request id 关联 responder。若把 `?? false` 误写成 `?? true`，无人应答就会放行，风险高；本版保持默认拒绝（`?? false`）。

### 动手验证

连续注入允许和拒绝答案，检查工具执行结果和审批记录。

### 自测题与答案

**题 1：为什么拒绝后模型可能换一种写法继续尝试？如何防？**

**参考答案：**模型把拒绝当工具错误并寻找替代路径；需要对命令做语义解析/前缀白名单、对同类工具统一策略，并限制可用工具集合，而不是只匹配原字符串。

**题 2：当前 requests 缺哪些审计字段？**

**参考答案：**sessionID、request id、时间戳、决策结果、拒绝原因、审批人/来源；教学版只记了 tool 与 arguments。

**题 3：并发两个 ask 只有一个 answer 时会怎样？**

**参考答案：**FIFO 队列把答案给先入队的请求，另一个默认 false；若两个请求并发且客户端应答顺序不同，答案会错配，需按 request id 关联。

# 第四篇 任务规划与子智能体

## 16 Goal、Plan 与 Todo

### 学习目标与核心问题

- Goal 描述长期方向，Plan 保存可审批方案，Todo 跟踪具体执行项。

- 计划批准和待办状态分离，避免模型把“正在规划”误认为“已经执行”。

- Plan Mode 下应优先读取和分析，不执行写入、提交或代码生成。

- Todo 的价值在于状态可见，而不是生成更多任务文本。

### 术语卡

**Goal：**一句话方向；Plan 是待批准的方案；Todo 是可更新状态的执行项。

**计划闸门：**关键写操作前检查是否存在已批准 Plan，避免模型未经确认擅自改方案。

### 源码讲解与机制分析

源码文件：planning.ts，符号：PlanningService

```
export class PlanningService {
  goal?: string;
  private plans: Plan[] = [];
  private todos: TodoItem[] = [];

  setGoal(goal: string): void {
    this.goal = goal;
  }

  addPlan(id: string, markdown: string): Plan {
    const plan: Plan = { id, markdown, approved: false };
    this.plans.push(plan);
    return plan;
  }

  approvePlan(id: string): void {
    const plan = this.plans.find((item) => item.id === id);
    if (!plan) throw new Error(`计划不存在：${id}`);
    plan.approved = true;
  }

  listPlans(): Plan[] {
    return this.plans;
  }

  addTodo(id: string, title: string): TodoItem {
    const item: TodoItem = { id, title, status: 'pending' };
    this.todos.push(item);
    return item;
  }

  updateTodo(id: string, status: TodoItem['status']): void {
    const item = this.todos.find((todo) => todo.id === id);
    if (!item) throw new Error(`待办不存在：${id}`);
    item.status = status;
  }

  listTodos(): TodoItem[] {
    return this.todos;
  }
}
```

PlanningService 用三个内存结构：goal 字符串、plans 数组（id/markdown/approved）、todos 数组（id/title/status）。addPlan 初始 approved=false，approvePlan 才置 true；updateTodo 接受任意状态字符串（TS 类型约束，运行时未校验）。

教学版没有把 Plan 闸门接到工具执行管线：即使 plan 未批准，工具也不会自动被拦；真实 DSH 的计划闸门会在 pre-execute 检查当前是否有已批准计划。Todo 也没有每轮重写/无进展检测，模型可长期占位 in_progress。生产要把 approved 状态作为工具执行前置条件，并对 todo 变化做无进展计数。

### 动手验证

创建目标、计划和待办，完成审批和状态流转。

### 自测题与答案

**题 1：approvePlan 之前 addTodo 会被阻止吗？**

**参考答案：**不会；教学版 PlanningService 与 ToolRegistry 未接线，闸门是概念上的，需要插件在 pre-execute 里强制检查。

**题 2：为什么 Todo 需要无进展检测？**

**参考答案：**模型可能每轮重复提交同一清单或永远只标一项 in_progress，消耗轮次不推进；需要统计状态变化并对无变化轮次熔断。

## 17 Jobs 与 Schedule

### 学习目标与核心问题

- JobService 用内存对象表达 queued、running、done、cancelled 生命周期。

- 定时任务的关键是可持久化、可触发、可取消和可观测，教学版先实现最小状态机。

- 后台任务可以在不阻塞当前会话的情况下执行，并把结果写回任务记录。

- 真实 DSH 还需要处理崩溃恢复、重复触发和并发执行策略。

### 术语卡

**Job 生命周期：**queued → running → done / cancelled；教学版 run 同步完成并写 result。

**调度边界：**真实调度的取消竞态、并发重入、失败重试与持久化租约；教学版均未实现。

### 源码讲解与机制分析

源码文件：jobs.ts，符号：JobService

```
export class JobService {
  private jobs = new Map<string, Job>();

  create(id: string, task: string, schedule = 'manual'): Job {
    const job: Job = { id, task, schedule, status: 'queued' };
    this.jobs.set(id, job);
    return job;
  }

  async run(id: string): Promise<Job> {
    const job = this.jobs.get(id);
    if (!job) throw new Error(`任务不存在：${id}`);
    job.status = 'running';
    job.result = `已执行：${job.task}`;
    job.status = 'done';
    return job;
  }

  cancel(id: string): Job {
    const job = this.jobs.get(id);
    if (!job) throw new Error(`任务不存在：${id}`);
    job.status = 'cancelled';
    return job;
  }

  list(): Job[] {
    return [...this.jobs.values()];
  }
}
```

JobService 用 Map 存 Job；create 初始 queued，run 设 running、写“已执行：task”、直接变 done，没有 await 真实工作；cancel 任何状态都直接改 cancelled，包括已经 done 的任务。

生产调度要补三条边界：取消要能中断正在运行的执行（AbortSignal/进程组 kill），已终态任务不允许再取消或改状态；同一 job 并发触发要用锁/租约防重入，周期任务要定义 overlap 策略（跳过或排队）；失败要区分可重试错误与永久错误，带退避重试与最大次数，并把状态持久化以便进程重启恢复。

### 动手验证

创建任务、运行任务、取消任务，检查状态和结果。

### 自测题与答案

**题 1：当前 cancel 一个 done 的 job 会怎样？**

**参考答案：**状态会被直接改成 cancelled，历史被改写；生产应拒绝取消终态任务或只记录取消请求。

**题 2：定时任务并发触发怎么防重入？**

**参考答案：**用共享存储的租约/锁按 job id 互斥，并定义周期重叠策略；教学版内存 Map 没有并发保护。

## 18 Subagent Provider 注册表

### 学习目标与核心问题

- 子代理注册表用统一接口屏蔽不同运行时的启动和通信差异。

- 真实 DSH 的六类 Provider 包括进程内 spawn、fork、dsh SDK、ACP、Codex 和 Claude Code。

- Provider 注册后，调用方只需要名称、任务和选项，不需要理解底层协议。

- 注册表型服务允许多个 Provider 共存，与独占型 Shell 服务形成对比。

### 术语卡

**SubagentProvider：**name + run(task, options) 契约；SubagentRegistry 按名字注册与分发。

**六类 Provider：**spawn、fork、dsh SDK、ACP、Codex、Claude Code；教学版只实现进程内 spawn/fork 的抽象。

### 源码讲解与机制分析

源码文件：subagents.ts，符号：SubagentRegistry, InProcessSubagentProvider

```
export class SubagentRegistry {
  private providers = new Map<string, SubagentProvider>();

  register(provider: SubagentProvider): () => void {
    if (this.providers.has(provider.name)) throw new Error(`子代理 Provider 已存在：${provider.name}`);
    this.providers.set(provider.name, provider);
    return () => this.providers.delete(provider.name);
  }

  list(): string[] {
    return [...this.providers.keys()];
  }

  async run(providerName: string, task: string, options: SubagentRunOptions = {}): Promise<SubagentResult> {
    const provider = this.providers.get(providerName);
    if (!provider) throw new Error(`子代理 Provider 不存在：${providerName}`);
    return provider.run(task, options);
  }
}


export class InProcessSubagentProvider implements SubagentProvider {
  readonly name: string;
  private readonly runner: SubagentRunner;

  constructor(
    name: string,
    runner: SubagentRunner,
  ) {
    this.name = name;
    this.runner = runner;
  }

  run(task: string, options: SubagentRunOptions): Promise<SubagentResult> {
    return this.runner(task, this.name, options);
  }
}
```

SubagentRegistry.register 同名抛错并返回移除函数；run 查不到 provider 抛“子代理 Provider 不存在”，否则调用 provider.run。InProcessSubagentProvider 只是把 runner 函数包成 Provider。

跨进程 Provider 的契约不止 run(task)：调用方还要决定传什么上下文（隔离还是 fork 最近 N 条事件）、工作目录与沙箱模式、权限规则是否继承、审批由父进程还是子运行时裁决、超时与取消如何传播、结果如何格式化回父会话。教学版把这些留给 runner 闭包，真实接入必须逐项定义，否则会出现子进程权限比父更宽或审批无人应答的漏洞。教学版不规定跨进程审批的默认归属；生产建议由父进程代答（保留统一审批 UI 与审计）或子运行时自带策略，并且无人应答一律拒绝，不能默认放行。

### 动手验证

注册两个进程内 Provider，分别运行任务并比较返回结构。

### 自测题与答案

**题 1：注册表型 Subagent 与独占型 Shell 的区别？**

**参考答案：**Subagent 可注册多个 Provider 按名选择；Shell 同一时刻只允许一个活跃执行环境。

**题 2：接一个跨进程子代理前必须对齐哪些契约？**

**参考答案：**上下文继承范围、cwd/沙箱、权限与审批归属、超时取消、结果格式与错误映射、生命周期清理。

## 19 进程内 spawn 与 fork

### 学习目标与核心问题

- spawn 强调新建隔离执行单元，fork 强调继承父会话的一部分上下文。

- fork 通过 inheritedEventCount 控制继承边界，避免完整复制不必要的历史。

- 隔离可以降低子任务对主上下文的污染，继承可以减少重复信息加载。

- 选择 spawn 还是 fork 取决于状态共享、上下文成本和故障隔离要求。

### 术语卡

**spawn：**隔离子代理：不继承父事件，只带任务描述，上下文干净。

**fork：**继承父会话前 inheritEvents 条事件（structuredClone），共享上下文但可能有副作用耦合。

### 源码讲解与机制分析

源码文件：subagents.ts，符号：InProcessSubagentProvider

```
export class InProcessSubagentProvider implements SubagentProvider {
  readonly name: string;
  private readonly runner: SubagentRunner;

  constructor(
    name: string,
    runner: SubagentRunner,
  ) {
    this.name = name;
    this.runner = runner;
  }

  run(task: string, options: SubagentRunOptions): Promise<SubagentResult> {
    return this.runner(task, this.name, options);
  }
}
```

源码文件：session.ts，符号：fork

```
  fork(id = createId('session_fork'), inheritedEventCount = this.events.length): Session {
    const copy = new Session(id);
    for (const event of this.events.slice(0, inheritedEventCount)) {
      copy.events.push({ ...event, payload: structuredClone(event.payload) });
    }
    return copy;
```

session.fork(id, inheritedEventCount) 复制前 N 条事件并深拷贝 payload；子代理若 fork 大量事件，父的中间工具输出也会进入子上下文，既占预算又可能泄露敏感信息。spawn 只传任务文本，边界清晰但需要把必要背景写进任务。

选择表：需要独立探索、上下文污染风险高、任务可自包含时选 spawn；需要延续父对话细节且能接受上下文增长与共享副作用时选 fork，并限制继承条数/只继承摘要。跨进程 Provider 若使用 fork，必须把选定事件投影成消息再序列化，不能把内部事件对象直接丢给外部。

### 动手验证

用同一任务分别模拟 spawn 和 fork，说明会话事件和返回通道差异。

### 自测题与答案

**题 1：fork 默认全量复制有什么风险？**

**参考答案：**子上下文包含父的全部工具输出与历史，token 成本高，且敏感数据进入子代理/外部进程。

**题 2：什么时候应该选 spawn 而不是 fork？**

**参考答案：**任务自包含、需要隔离探索或外部 Provider 不可信时；spawn 上下文干净，代价是要显式提供背景。

## 20 ACP、Codex、Claude Code 与 dsh SDK

### 学习目标与核心问题

- 外部运行时委派本质上是协议适配：统一内部接口，转换为 stdio、JSON-RPC 或 SDK 调用。

- ACP 关注 Agent 通信协议，Codex 和 Claude Code Provider 对接具体产品运行时。

- dsh SDK 可以在独立 runtime 中启动同一套 Harness 能力。

- 外部 Provider 增加了版本兼容、进程管理、超时和凭据治理成本。

### 术语卡

**外部运行时：**ACP、Codex、Claude Code、dsh SDK 等由其他进程/产品执行任务的子代理或模型后端。

**桥接责任：**教学版只有 RPCGateway 与 MCPClientService 占位，没有真正的外部运行时适配器。

### 源码讲解与机制分析

源码文件：rpc.ts，符号：RPCGateway

```
export class RPCGateway {
  private methods = new Map<string, (params: any) => unknown>();

  register(name: string, method: (params: any) => unknown): () => void {
    this.methods.set(name, method);
    return () => this.methods.delete(name);
  }

  async call(request: { method: string; params?: any }): Promise<{ ok: true; result: unknown } | { ok: false; error: string }> {
    const method = this.methods.get(request.method);
    if (!method) return { ok: false, error: `方法不存在：${request.method}` };
    try {
      return { ok: true, result: await method(request.params ?? {}) };
    } catch (error) {
      return { ok: false, error: (error as Error).message };
    }
  }
}
```

源码文件：mcp.ts，符号：MCPClientService

```
export class MCPClientService {
  private servers = new Map<string, MCPServerDefinition>();

  connect(server: MCPServerDefinition): () => void {
    if (this.servers.has(server.name)) throw new Error(`MCP Server 已连接：${server.name}`);
    this.servers.set(server.name, server);
    return () => this.servers.delete(server.name);
  }

  listTools(): Array<{ server: string; name: string }> {
    const result: Array<{ server: string; name: string }> = [];
    for (const [server, definition] of this.servers) {
      for (const tool of definition.tools) result.push({ server, name: tool.name });
    }
    return result;
  }

  readResource(uri: string): string {
    for (const definition of this.servers.values()) {
      const resource = definition.resources?.find((item) => item.uri === uri);
      if (resource) return resource.content;
    }
    throw new Error(`MCP 资源不存在：${uri}`);
  }

  listServers(): string[] {
    return [...this.servers.keys()];
  }
}
```

本章的 mini 代码只展示 RPCGateway.call 的方法路由与错误包装，以及 MCPClientService 的进程内 connect/listTools/readResource；它们不是 ACP/Codex/Claude Code 的真实实现。阅读时应把它们当作“接缝形状”：请求有 method/params，响应有 ok/result 或 ok/error。

真实接入外部运行时的难点在契约：上下文格式转换（消息/工具 schema 与对方协议互转）、权限与审批归属（外部进程是否复用父的沙箱与审批）、流式事件回传（增量文本、工具调用、思考）、取消与超时、进程退出清理、错误码映射。这些是面试追问的重点，也是教程明确声明的边界，不应把占位实现误当成完整桥接。

### 动手验证

列出外部 Provider 相比进程内 Provider 额外需要处理的四个问题。

### 自测题与答案

**题 1：RPCGateway 的 call 返回形状是什么？**

**参考答案：**{ok:true,result} 或 {ok:false,error}；方法不存在与处理函数抛错都走 ok:false。

**题 2：把 Claude Code 当子代理接入，权限由谁裁决？**

**参考答案：**必须在接入契约里显式定义：通常父运行时保留审批权，通过受控工具/权限协议把需要确认的动作回传父进程；不能默认外部进程继承全部权限。

## 21 Workflow 与 Agent Teams

### 学习目标与核心问题

- Workflow 把多步骤流程显式建模，减少完全依赖模型临时选择带来的不确定性。

- Agent Teams 通过共享任务板和角色分工处理复杂目标。

- 多代理协作需要身份、通信、发现、中断和收件箱等待等基础能力。

- 团队模式不是越多 Agent 越好，额外代理会增加协调成本和不一致风险。

### 术语卡

**Workflow：**把多个子任务按依赖/阶段编排的执行图。

**Agent Teams：**多个角色代理协作；教学版仅用 JobService + SubagentRegistry 表达任务与执行者分离。

### 源码讲解与机制分析

源码文件：jobs.ts，符号：JobService

```
export class JobService {
  private jobs = new Map<string, Job>();

  create(id: string, task: string, schedule = 'manual'): Job {
    const job: Job = { id, task, schedule, status: 'queued' };
    this.jobs.set(id, job);
    return job;
  }

  async run(id: string): Promise<Job> {
    const job = this.jobs.get(id);
    if (!job) throw new Error(`任务不存在：${id}`);
    job.status = 'running';
    job.result = `已执行：${job.task}`;
    job.status = 'done';
    return job;
  }

  cancel(id: string): Job {
    const job = this.jobs.get(id);
    if (!job) throw new Error(`任务不存在：${id}`);
    job.status = 'cancelled';
    return job;
  }

  list(): Job[] {
    return [...this.jobs.values()];
  }
}
```

源码文件：subagents.ts，符号：SubagentRegistry

```
export class SubagentRegistry {
  private providers = new Map<string, SubagentProvider>();

  register(provider: SubagentProvider): () => void {
    if (this.providers.has(provider.name)) throw new Error(`子代理 Provider 已存在：${provider.name}`);
    this.providers.set(provider.name, provider);
    return () => this.providers.delete(provider.name);
  }

  list(): string[] {
    return [...this.providers.keys()];
  }

  async run(providerName: string, task: string, options: SubagentRunOptions = {}): Promise<SubagentResult> {
    const provider = this.providers.get(providerName);
    if (!provider) throw new Error(`子代理 Provider 不存在：${providerName}`);
    return provider.run(task, options);
  }
}
```

mini_dsh 没有真正的 Workflow 调度器：JobService 只管单任务状态，SubagentRegistry 只管按名找执行者。本章要理解的是职责拆分——编排层决定“谁在什么依赖下做什么”，执行层由 Provider 负责。

多代理协作的常见坑：任务边界不清导致重复劳动；子代理共享文件互相覆盖；一个子任务失败没有取消其下游；结果汇总时丢失来源。真实实现需要任务图、依赖状态、取消传播与结果汇总格式，不能只靠模型自由对话。

### 动手验证

设计一个三角色协作任务，指出每个角色的输入、输出和通信点。

### 自测题与答案

**题 1：JobService 与 SubagentRegistry 在 Agent Teams 里各管什么？**

**参考答案：**Job 管任务生命周期与状态，Registry 管用哪个 Provider 执行；两者当前没有自动编排依赖。

**题 2：子任务失败时下游任务应怎样处理？**

**参考答案：**编排层应把下游标记为 blocked/cancelled 并传播取消，而不是继续执行或静默跳过。

# 第五篇 技能、协议与生态

## 22 Skills：技能发现与加载

### 学习目标与核心问题

- Skill 是按需加载的操作说明书，包含名称、描述、指令和元数据。

- 技能不默认占用全部上下文，模型通过工具在需要时读取。

- Skill 与 MCP 的侧重点不同：前者偏指令和流程，后者偏外部工具和资源。

- 技能注册同样需要重复名称检查和卸载能力。

### 术语卡

**Skill：**可加载的操作说明书：name + description + instructions。

**渐进披露：**常驻只有目录（名字+描述），正文在模型调用 load_skill 时按需加载；教学版只实现 Map 注册与加载。

### 源码讲解与机制分析

源码文件：skills.ts，符号：SkillService

```
export class SkillService {
  private skills = new Map<string, SkillDefinition>();

  register(skill: SkillDefinition): () => void {
    if (this.skills.has(skill.name)) throw new Error(`Skill 已存在：${skill.name}`);
    this.skills.set(skill.name, skill);
    return () => this.skills.delete(skill.name);
  }

  get(name: string): SkillDefinition | undefined {
    return this.skills.get(name);
  }

  list(): SkillDefinition[] {
    return [...this.skills.values()];
  }
}
```

SkillService 只有 register/get/list 三个方法，register 对同名抛错；skills.ts 本身不生成系统提示目录，也不校验 frontmatter。builtins 里的 load_skill 工具按 name 取 instructions，取不到返回错误。

与真实渐进披露的差距：缺目录块注入（只暴露 name+description）、缺技能发现路径与来源优先级、缺 frontmatter 校验与 name 唯一性治理、缺加载后的会话内去重与 pinned 机制、缺按 policy 屏蔽。生产应把“目录常驻、正文按需、已加载去重、禁用不可见”四件事做全，否则要么挤爆上下文，要么模型根本不知道有技能可用。

### 动手验证

注册一个技能并通过 load_skill 工具读取指令。

### 自测题与答案

**题 1：教学版 Skill 没有目录块会怎样？**

**参考答案：**模型看不到技能列表，只能靠提示词或猜名字调用 load_skill，发现能力弱；渐进披露的关键正是常驻轻量目录。

**题 2：load_skill 取不到技能时返回什么？**

**参考答案：**返回 isError 的工具结果（错误信息），Loop 将其作为工具消息进入下一轮。

## 23 MCP Client 与 Resources

### 学习目标与核心问题

- MCP 把外部工具和资源接入统一连接对象，mini_dsh 用进程内对象模拟真实传输。

- 连接后可以发现工具，也可以按 URI 读取资源。

- 真实 MCP 可以通过 stdio、HTTP 或 SSE 传输，协议层需要处理连接生命周期。

- MCP 扩大生态能力，也带来供应链审查和资源访问控制问题。

### 术语卡

**MCP：**用 JSON-RPC 连接外部工具与资源的协议；真实传输有 stdio、HTTP/SSE。

**教学占位：**MCPClientService 只在进程内 Map 存 server 定义，没有握手、超时、断线重连与清单刷新。

### 源码讲解与机制分析

源码文件：mcp.ts，符号：MCPClientService

```
export class MCPClientService {
  private servers = new Map<string, MCPServerDefinition>();

  connect(server: MCPServerDefinition): () => void {
    if (this.servers.has(server.name)) throw new Error(`MCP Server 已连接：${server.name}`);
    this.servers.set(server.name, server);
    return () => this.servers.delete(server.name);
  }

  listTools(): Array<{ server: string; name: string }> {
    const result: Array<{ server: string; name: string }> = [];
    for (const [server, definition] of this.servers) {
      for (const tool of definition.tools) result.push({ server, name: tool.name });
    }
    return result;
  }

  readResource(uri: string): string {
    for (const definition of this.servers.values()) {
      const resource = definition.resources?.find((item) => item.uri === uri);
      if (resource) return resource.content;
    }
    throw new Error(`MCP 资源不存在：${uri}`);
  }

  listServers(): string[] {
    return [...this.servers.keys()];
  }
}
```

connect 把 server 定义放进 Map（同名抛错），返回移除函数；listTools 遍历所有 server 的 tools，readResource 按 uri 查找 content，找不到抛错。没有 initialize 握手，也没有生命周期。

真实 MCP 客户端至少要实现：initialize → initialized 通知 → tools/list / resources/list，带协议版本协商与超时；server 发出 tools/listChanged 后防抖刷新注册表；stdio 子进程退出时清理其工具并标记错误；HTTP/SSE 断线重连与请求 id 匹配；资源访问按 uri 做权限控制，server 能力声明要做供应链审查。

### 动手验证

连接一个 MCP Server，列出工具并读取指定资源。

### 自测题与答案

**题 1：教学版 MCP 缺哪些协议阶段？**

**参考答案：**initialize/initialized 握手、协议版本协商、tools/list 与变化通知、resources/list、超时取消、断线重连与进程退出清理。

**题 2：MCP server 暴露 tools 后怎么进入模型工具列表？**

**参考答案：**需由上层把它适配成 ToolDefinition 并注册，且做权限过滤；教学版只列在 MCPClientService 里，没有自动注册。

## 24 ACP、headless、JSON-RPC 与 Python SDK

### 学习目标与核心问题

- 同一套插件可以组装为 Web、headless、JSON-RPC SDK、Python SDK 等不同形态。

- RPCGateway 根据方法名路由请求，并把成功或失败结果标准化。

- Profile 决定不同形态挂载哪些插件，协议层只负责调用和传输。

- 多前端复用同一内核可以降低业务逻辑重复，但要求接口契约稳定。

### 术语卡

**RPCGateway：**方法名到处理函数的 Map，call 包成 ok/result 或 ok/error。

**headless / SDK：**无界面运行与跨语言调用的入口；教学版用 RPCGateway 和 ProfileLoader 表达方法路由与组装。

### 源码讲解与机制分析

源码文件：rpc.ts，符号：RPCGateway

```
export class RPCGateway {
  private methods = new Map<string, (params: any) => unknown>();

  register(name: string, method: (params: any) => unknown): () => void {
    this.methods.set(name, method);
    return () => this.methods.delete(name);
  }

  async call(request: { method: string; params?: any }): Promise<{ ok: true; result: unknown } | { ok: false; error: string }> {
    const method = this.methods.get(request.method);
    if (!method) return { ok: false, error: `方法不存在：${request.method}` };
    try {
      return { ok: true, result: await method(request.params ?? {}) };
    } catch (error) {
      return { ok: false, error: (error as Error).message };
    }
  }
}
```

源码文件：profile.ts，符号：ProfileLoader

```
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
```

RPCGateway.register 覆盖同名方法不报错（直接 set），返回删除函数；call 捕获同步/异步处理函数异常并转成 {ok:false,error}。ProfileLoader 负责按条目挂载插件。

把 RPC 作为边界的好处是前端、SDK、headless 共用同一方法表；风险是方法名与参数没有 schema 校验，错误只有字符串没有错误码，也没有鉴权/租户隔离。真实协议层需要 schema 校验、错误码分层、流式事件订阅与认证。

### 动手验证

注册一个 RPC 方法，分别调用存在和不存在的方法。

### 自测题与答案

**题 1：RPCGateway 对同名方法重复注册怎么处理？**

**参考答案：**直接覆盖，不报错；这会让后注册者静默替换先注册者，生产应禁止或显式版本化。

**题 2：为什么 RPC 错误只有字符串不够？**

**参考答案：**客户端无法按错误类型重试/提示；需要稳定错误码、可重试标志与结构化 details。

## 25 Computer Use、Browser Use 与 LSP

### 学习目标与核心问题

- Computer Use 把点击、输入、截图和滚动等动作显式建模，并要求审批和审计。

- Browser Use 关注页面导航、元素定位和表单操作，需要处理页面状态变化。

- LSP 把代码导航、诊断和语义分析接入 Agent，适合编码场景。

- 环境操作能力风险高于普通文本生成，必须保留人工确认和故障边界。

### 术语卡

**ComputerUseService：**只记录已审批的 click/type/screenshot/scroll 动作，不操控真实桌面。

**高风险动作：**click 可能提交/授权，type 可能输入敏感信息，screenshot 可能捕获隐私。

### 源码讲解与机制分析

源码文件：computer.ts，符号：ComputerUseService

```
export class ComputerUseService {
  readonly actions: ComputerAction[] = [];

  submit(action: ComputerAction, approved: boolean): ComputerAction[] {
    if (!approved) throw new Error('Computer Use 动作未获审批');
    this.actions.push(action);
    return this.actions;
  }

  describe(): Array<{ action: string; risk: string }> {
    return [
      { action: 'click', risk: '可能触发提交或授权' },
      { action: 'type', risk: '可能输入敏感信息' },
      { action: 'screenshot', risk: '可能捕获隐私内容' },
    ];
  }
}
```

submit 在 approved=false 时抛错，approved=true 时把 action push 进 actions 并返回全部记录；describe 列出三类动作的风险说明。

真实 Computer Use 的核心不是“能点鼠标”，而是审批与隔离：每一步是否要确认、截图是否脱敏、输入是否包含密钥、动作是否可回放审计、失败如何中止。Browser Use 还涉及域名白名单、下载隔离与会话凭据；LSP 则是编辑后的诊断反馈。教学版只表达风险边界。

### 动手验证

提交一个已批准和一个未批准的 Computer Use 动作，比较结果。

### 自测题与答案

**题 1：未审批的 Computer Use 动作会怎样？**

**参考答案：**submit 抛“Computer Use 动作未获审批”，不会记入 actions。

**题 2：为什么 screenshot 也是高风险动作？**

**参考答案：**屏幕可能包含密钥、聊天记录、客户数据；需要脱敏、权限与审计，不能默认全屏采集。

## 26 cordis_* 与 Creator Mode：自修改边界

### 学习目标与核心问题

- Agent 自修改可以新增插件、调整配置或扩展工具，但本质上是高风险写操作。

- 可逆副作用和 Profile 组装让自修改具备可安装、可卸载的基础。

- 自修改必须区分用户可写目录、系统目录和第三方插件来源。

- 没有审批、签名、版本锁定和回滚方案时，不应开放无约束自修改。

### 术语卡

**Creator Mode：**让 Agent 修改/生成插件与配置来扩展自身能力。

**可逆性：**自修改必须挂到 Fiber/effect 上，卸载时能回收旧监听器、服务与定时器；教学版用 ProfileLoader + createMiniDsh 示意。

### 源码讲解与机制分析

源码文件：profile.ts，符号：ProfileLoader

```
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
```

源码文件：runtime.ts，符号：createMiniDsh

```
export async function createMiniDsh(options: { withBuiltins?: boolean } = {}): Promise<Context> {
  const ctx = Context.createRoot();
  await ctx.plugin(corePlugin);
  if (options.withBuiltins !== false) {
    await ctx.plugin(builtinToolsPlugin);
  }
  return ctx;
}
```

教学版没有真正的 cordis_* 工具或沙箱编译；它用 ProfileLoader 挂载插件、createMiniDsh 组装运行时来示意“配置驱动能力”。

自修改的风险边界：Agent 写的插件运行在主进程同权限下，能读文件/发网络；必须限制可写目录、代码审查、进程隔离、回滚与签名。所谓“可逆”依赖 effect：新插件注册的监听器/服务/定时器都要登记，卸载时 Fiber 逆序回收；如果插件绕过 ctx.effect 自己 setInterval 或 bus.on，卸载后仍会运行，自修改就不可逆。因此 Creator Mode 的前提是强制 API 面与审计。

### 动手验证

列出允许 Agent 自修改前必须具备的五项控制措施。

### 自测题与答案

**题 1：为什么自修改插件的“可逆”依赖 effect？**

**参考答案：**只有登记在 Fiber 的 effect 才会在卸载时逆序执行；绕过 effect 的定时器/监听器会残留，旧逻辑继续运行。

**题 2：Creator Mode 至少需要哪些隔离？**

**参考答案：**代码审查/签名、低权限或容器运行、可写路径限制、网络出口控制、回滚与审计。

# 第六篇 综合验收与求职表达

## 27 Web UI、Host、Client 与 Typert RPC

### 学习目标与核心问题

- Host 持有核心服务和插件树，Client 通过 RPC 与 Host 通信并渲染界面。

- UI 插件可以独立扩展，前提是后端服务契约保持稳定。

- Typert 的核心价值是类型安全的远程调用和接口生成，减少手写协议映射错误。

- 前后端分离会引入网络错误、序列化、版本兼容和信任边界。

### 术语卡

**Host / Client 分层：**Host 持有运行时与服务，Client 通过 RPC/事件订阅展示与操作。

**Typert RPC：**真实 DSH 的类型安全远程调用层；教学版用 RPCGateway 方法表近似。

### 源码讲解与机制分析

源码文件：rpc.ts，符号：RPCGateway

```
export class RPCGateway {
  private methods = new Map<string, (params: any) => unknown>();

  register(name: string, method: (params: any) => unknown): () => void {
    this.methods.set(name, method);
    return () => this.methods.delete(name);
  }

  async call(request: { method: string; params?: any }): Promise<{ ok: true; result: unknown } | { ok: false; error: string }> {
    const method = this.methods.get(request.method);
    if (!method) return { ok: false, error: `方法不存在：${request.method}` };
    try {
      return { ok: true, result: await method(request.params ?? {}) };
    } catch (error) {
      return { ok: false, error: (error as Error).message };
    }
  }
}
```

RPCGateway 提供 register/call，没有订阅/推送通道；Web UI 需要的事件流、断线重连、会话隔离都未实现。

多前端一致性依赖两件事：所有状态变化发事件并带单调序号，客户端带上次序号重连补拉；写操作走同一 RPC 入口并做权限校验，不能信任前端。教学版只演示方法路由，真实 Host 还要鉴权、并发控制与事件持久化。

### 动手验证

画出 Client、Host、服务注册表和插件之间的调用关系。

### 自测题与答案

**题 1：为什么 Web UI 不能直接读 Host 的内存对象？**

**参考答案：**跨进程/跨语言边界与权限隔离；必须通过 RPC 与事件流，且服务端做校验。

**题 2：RPCGateway 缺哪些多前端能力？**

**参考答案：**事件订阅与推送、游标重放、鉴权、会话隔离、并发请求取消。

## 28 可观测、回放、检索与诊断

### 学习目标与核心问题

- 追加事件让会话可以回放，事件监听器让审计和指标可以旁路接入。

- 诊断时应沿调用链查看服务注册、事件分发、工具结果和 Loop 迭代。

- 全文检索可以帮助定位历史事件，但检索结果仍需回到原始事件核实。

- 可观测不是简单打印日志，关键是保留可关联、可复现、可解释的运行证据。

### 术语卡

**事件溯源回放：**按 Session.events 顺序重放 append 的事件，重建消息与工具调用。

**可观测三件套：**事件日志、指标（token/时延/失败）、诊断检索；教学版只有 Session 与 EventBus。

### 源码讲解与机制分析

源码文件：session.ts，符号：Session

```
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
```

源码文件：events.ts，符号：EventBus

```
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
```

Session.events 保存完整事件序列；EventBus.snapshot 返回各事件监听器数量，可用于检查泄漏；没有持久化存储、指标聚合与全文检索。

排障时应先按 session 回放事件，定位模型当时看到了哪些消息、哪个工具返回错误、哪条 Hook 改写了结果；再对照 EventBus 监听器数量与 Fiber effects 检查是否泄漏。生产需要把事件落到可查询存储（带 session/时间/类型索引），并对敏感字段脱敏。

### 动手验证

根据一次失败工具调用，复盘从 pre-execute 到 tool/result 的完整路径。

### 自测题与答案

**题 1：为什么回放事件比打印最终消息更有价值？**

**参考答案：**最终消息丢了中间工具调用、错误与 Hook 改写过程；事件序列能还原当时上下文与决策路径。

**题 2：EventBus.snapshot 能发现什么故障？**

**参考答案：**某事件监听器数量随多次挂载/卸载持续增长，说明有插件未清理 effect，发生泄漏。

## 29 mini_dsh 综合复刻与 16 个 demo 验收

### 学习目标与核心问题

- 16 个 demo 覆盖生命周期、Profile、依赖、事件、会话、工具、Loop、模型、沙箱、审批和生态协议。

- Capstone 把 Goal、Plan、Todo、子代理、文件写入和最终汇报串成完整长任务。

- 快照校验保证输出可重复，测试保证核心机制在修改后不被破坏。

- 验收时不仅要看代码能跑，还要能解释每个组件为什么这样设计、替代方案代价是什么。

### 术语卡

**demo 闭环：**run_all 依次执行 16 个 demo 与 capstone，输出归一化快照并用 --check 比对。

**验收命令：**npm test、node demos/run_all.mjs --check。

### 源码讲解与机制分析

源码文件：runtime.ts，符号：createMiniDsh

```
export async function createMiniDsh(options: { withBuiltins?: boolean } = {}): Promise<Context> {
  const ctx = Context.createRoot();
  await ctx.plugin(corePlugin);
  if (options.withBuiltins !== false) {
    await ctx.plugin(builtinToolsPlugin);
  }
  return ctx;
}
```

本版验收：49 项测试全部通过（新增沙箱绕过、工具异常、参数改写、审批后 tools/execute 改参拒绝、finish 标志、连续压缩 6 项），17 份快照重新生成后 --check 全过。demo 覆盖从生命周期、注入依赖、Shell 替换、事件 Hook 到沙箱、压缩审批、技能/MCP 与综合长任务。

读 demo 的方法：先看它注册了哪些插件/Provider，再看断言了哪些事件与状态，最后回到对应 mini 源码确认机制；快照是回归基线，不是理解替代品。

### 动手验证

执行 npm run check 和 npm test，确认快照与测试全部通过。

### 自测题与答案

**题 1：如何确认改动没有破坏已有行为？**

**参考答案：**跑 npm test 与 node demos/run_all.mjs --check，测试守单元语义，快照守端到端输出。

**题 2：为什么修改源码后要重新生成快照？**

**参考答案：**快照是行为基线；有意改变输出（如新增 finish 字段）时必须显式更新并审查差异，不能让它静默失配。

## 30 求职面试表达：把项目转成岗位能力

### 学习目标与核心问题

- 面向 Agent 算法工程师，应讲清 Loop、上下文、工具调用、状态管理、评估和模型治理的实现机制。

- 面向 Agent 产品经理，应讲清能力边界、用户审批、多形态组装、生态接入和风险控制。

- 面试表达应采用“问题、机制、代码、取舍、结果”的结构，而不是背诵框架名词。

- 项目中的可运行测试、快照和综合案例可以作为工程落地能力的证据。

### 术语卡

**问题—机制—代码位置—取舍—验证：**面试回答的五段结构。

**证据链：**测试、快照、demo 输出与可复现命令构成的交付证明。

### 源码讲解与机制分析

源码文件：index.ts，完整代码

```
export * from './types.ts';
export * from './utils.ts';
export * from './events.ts';
export * from './fiber.ts';
export * from './context.ts';
export * from './session.ts';
export * from './prompt.ts';
export * from './tools.ts';
export * from './llm.ts';
export * from './sandbox.ts';
export * from './fs.ts';
export * from './shell.ts';
export * from './approval.ts';
export * from './memory.ts';
export * from './planning.ts';
export * from './subagents.ts';
export * from './skills.ts';
export * from './mcp.ts';
export * from './profile.ts';
export * from './jobs.ts';
export * from './rpc.ts';
export * from './computer.ts';
export * from './loop.ts';
export * from './builtins.ts';
export * from './runtime.ts';
```

讲 DSH 时不要从“有哪些包”开始，而从一个问题开始：为什么 Loop 不直接 new 工具？由此引出 Context 服务表、inject 等待、Fiber 清理，再落到 context.ts/fiber.ts 的具体方法，最后说代价（运行时查找、生命周期竞态、排障成本）与验证（49 测试、17 快照）。

常见追问：插件化到底解决了什么？答：把编译期依赖换成运行时组装，能替换 Shell/模型/工具而不改 Loop；代价是调用链与生命周期复杂度。再说清“自修改为什么危险”：插件同权限，只有走 effect 才能卸载回收，否则残留。

### 动手验证

用三分钟介绍项目，并能回答插件化收益、弊端和代价三个连续追问。

### 自测题与答案

**题 1：用 30 秒介绍 mini_dsh，你会怎么组织结构？**

**参考答案：**先定位（Harness 机制教学内核），再列 4 个最关键组成（Context/Fiber 插件、事件总线、AgentLoop、工具/权限/沙箱），最后给验证数字与一个取舍。

**题 2：面试官问“你的实现和真实 DSH 差距在哪”，怎么答不扣分？**

**参考答案：**主动列差距：真实沙箱用 OS 隔离、MCP 有完整握手、Skills 有渐进披露、调度有租约；教学版用可运行简化验证机制，并说明生产如何补。

# 附录 A 术语表

Harness：组装模型、工具、上下文、执行环境和治理能力的运行时框架。

Context：插件访问服务和事件的作用域入口。

Fiber：一次插件挂载的运行时实例，负责状态和副作用。

Session：追加式事件日志及其会话状态。

MCP：连接外部工具和资源的协议。

Sandbox：限制执行环境和写入边界的安全机制。

# 附录 B 命令速查

- npm test

- npm run check

- node demos/run_all.mjs

- node demos/run_all.mjs --check

# 附录 C 面试 50 题索引

1. 插件化机制: 每类准备 7 个追问，覆盖机制、代码、取舍、故障和落地场景。

2. 上下文与记忆: 每类准备 7 个追问，覆盖机制、代码、取舍、故障和落地场景。

3. 工具与 MCP: 每类准备 7 个追问，覆盖机制、代码、取舍、故障和落地场景。

4. Loop 与任务规划: 每类准备 7 个追问，覆盖机制、代码、取舍、故障和落地场景。

5. 安全与沙箱: 每类准备 7 个追问，覆盖机制、代码、取舍、故障和落地场景。

6. 多代理与协议: 每类准备 7 个追问，覆盖机制、代码、取舍、故障和落地场景。

7. 工程验收与产品表达: 每类准备 7 个追问，覆盖机制、代码、取舍、故障和落地场景。
