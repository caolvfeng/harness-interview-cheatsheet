**PI Agent 工程化教程**

Harness 组成版：按 16 个组成讲解 + 源码逐段精读 + 五段式讲义

基于真实 pi-mono（earendil-works/pi）源码的机制剖析与可运行实现

面向 Agent 算法工程师 / Agent 产品经理求职与个人能力成长

配套源码：pi_agent_tutorial/（TypeScript · Node 22 · 运行时零第三方依赖）

2026 年 12 月

# 前言

本讲义是《PI Agent 工程化教程》的 **Harness 组成版（第二版）**。与第一版按 `src/mini_pi/*.ts` 模块名分章不同，本版按 Harness 的 16 个通用组成组织章节：Loop、上下文、任务规划、子智能体、记忆、工具管理与加载、Skill 与资源、MCP、扩展、安全、审批、模型接入、配置、认证、可观测与评测、会话与协议。

每一章采用统一的五段式：本章目标与前置、术语卡、真实 PI 与教学工程源码逐段讲解、动手验证、自测题与答案。教学工程 `pi_agent_tutorial` 在原有 18 个文件 2897 行基础上新增了上下文压缩、项目记忆、工具可见性筛选、MCP 桥接四个模块，并新增规划扩展示例，源码总量 3136 行（22 个文件）；测试由 75 项增加到 101 项，demo 由 9 个增加到 14 个。

阅读建议：零基础读者从第零篇开始；有基础的读者可直接按九个组成跳读。所有源码均通过构建脚本从工程真实文件读取，保证讲义与可运行代码逐字一致。运行环境为 Node.js 22 及以上，无需 API Key。

配套命令：`npm install`；`npm run check`（类型检查加 101 项测试）；`npm run run:all`（运行 14 个 demo 并刷新快照）；`npm run demo:01` 至 `npm run demo:14`；`npm run cli -- chat`。

# 第零篇　前置课

## 前置课一　环境与工程跑通

**目标**：把工程跑起来，知道每个顶层目录的作用。

工程位于 `D:\日常办公\harness-tutorial\pi_agent_tutorial`。需要 Node.js 22 及以上与 npm。第一次执行 `npm install` 只安装 TypeScript 与 `@types/node` 两个开发依赖；运行时代码不依赖任何第三方库。随后依次执行 `npm run check`（类型检查加 101 项测试）、`npm run run:all`（运行 14 个 demo 并写出 `outputs/expected` 下的快照）、`npm run demo:01`（单独运行一个 demo）。

| 目录 | 作用 |
|---|---|
| src/mini_pi | 教学内核：消息、模型适配、工具、循环、Agent 门面、扩展、资源、压缩、记忆、筛选、MCP |
| src/rpc | 协议层：JSONL 分帧、协议类型、传输抽象、服务端、客户端、多会话网关 |
| src/cli | 命令行入口：rpc、rpc-socket、chat 三种模式 |
| tests | 15 个 node:test 测试文件，共 101 项用例 |
| demos | 14 个可运行演示与 run_all 快照框架 |
| examples | 技能、提示词、扩展、记忆工作区、mock MCP 服务等示例资源 |
| outputs/expected | 14 个 demo 的预期输出快照 |
| word | 本讲义的内容源与 python-docx 构建脚本 |

## 前置课二　给 Python 读者的 TypeScript 最小语法

**目标**：能读懂本工程里的类型标注、接口、联合类型与异步函数。

本工程刻意使用 Node 的 `--experimental-strip-types` 直接运行 `.ts` 文件，因此只使用“可擦除类型语法”：`interface`、`type`、泛型、`as` 断言都可以，但 `enum`、`namespace` 与构造参数属性不能用。导入本地文件时必须写 `.ts` 后缀，因为 Node 的 ESM 解析不会自动补后缀。`import type` 只引入类型，运行时会被擦除。

下面是一个与本工程风格一致的小例子，示范接口、联合类型、可选字段与异步函数。

```
// ── examples/workspace/src/stats.ts（全文 26 行）
/**
 * 示例待审查代码：故意留下几处典型问题，配合 .pi/skills/code-review 技能练习。
 * 运行：node --experimental-strip-types examples/workspace/src/stats.ts
 */

/** 求平均值：空数组会返回 NaN，而不是显式报错或返回 0。 */
export function average(numbers: number[]): number {
  let sum = 0;
  for (const n of numbers) sum += n;
  return sum / numbers.length;
}

/** 求最大值：输入为空时返回 -Infinity，调用方很难察觉。 */
export function max(numbers: number[]): number {
  let best = -Infinity;
  for (const n of numbers) {
    if (n > best) best = n;
  }
  return best;
}

if (process.argv[1] && process.argv[1].endsWith('stats.ts')) {
  console.log('average([1,2,3]) =', average([1, 2, 3]));
  console.log('average([]) =', average([]));
  console.log('max([]) =', max([]));
}
```

读法要点：`export interface` 定义对象形状；`type` 用 `|` 组合联合类型；函数参数后面的 `: number` 是返回类型；`as const` 保留字面量类型；`Promise<number>` 表示异步返回值。Python 的 `async def` 对应 `async function`，`await` 的语义相同。

## 前置课三　LLM 调用与工具调用直觉

**目标**：建立“模型只生成、Harness 负责执行”的基本直觉。

模型 `Model` 本质是一个函数：输入系统提示、历史消息与工具声明，输出一条 assistant 消息。assistant 消息可以包含思考块、文本块或工具调用块；模型自己不执行工具。Harness 的 Loop 收到工具调用后负责校验参数、执行工具、把结果作为 `toolResult` 消息回灌，再请求模型继续，直到模型给出不带工具调用的最终回答。

四个必须记住的概念：第一，模型无状态，每次请求都要带上完整历史与工具声明；第二，工具调用通过 `id` 与工具结果配对；第三，模型可能输出错误参数或调用不存在的工具，Harness 要转成错误结果而不是崩溃；第四，上下文窗口有限，长任务必须做压缩或截断。后续所有章节都在解决这四件事衍生的工程问题。

## 前置课四　Harness 的 16 个组成与源码地图

**目标**：记住 Harness 的组成清单，知道每个组成对应真实 PI 与教学工程的哪些文件。

| 组成 | 要解决的问题 | 真实 PI 位置 | 教学工程位置 |
|---|---|---|---|
| Loop 主循环 | 调模型、执行工具、回灌、中断与插话 | packages/agent/agent-loop.ts、agent.ts | src/mini_pi/agent_loop.ts、agent.ts |
| 上下文工程 | token 统计、压缩、工具输出截断 | core/compaction/*、tools/truncate.ts | compaction.ts、default_tools.ts |
| 任务规划 | 拆解待办、执行前校验计划 | 无内置，靠提示与扩展 | examples/planning/planning.ts |
| 子智能体委派 | 隔离上下文、分派子任务 | 无内置，靠扩展或包 | 第11章扩展方案 |
| 记忆管理 | 项目约定、会话记忆、长期记忆 | resource-loader.ts、session-manager.ts | memory.ts、第13章 |
| 工具管理与加载 | 工具注册、筛选、参数校验 | core/tools/*、mcp-servers.ts | tools.ts、tool_filter.ts、default_tools.ts |
| MCP | 连接外部工具服务并按需暴露 | packages/mcp、extensions/mcp/* | mcp.ts、examples/mcp/* |
| Skill 与资源 | 按需加载方法、模板、系统提示 | core/skills.ts、resource-loader.ts | resources.ts、examples/.pi/* |
| 扩展机制 | 拦截、注册工具与命令、热加载 | core/extensions/* | extensions.ts |
| 安全与信任 | 工作区边界、审批、沙箱 | trust-manager.ts、bash-executor.ts | default_tools.ts、permission-gate.ts |
| 人机审批 | 工具执行前等待人工确认 | 扩展拦截加交互确认 | 第26章方案 |
| 模型与供应商 | 统一不同模型接口 | packages/ai、model-runtime.ts | llm.ts |
| 配置与设置 | 全局与项目设置合并 | settings-manager.ts、config.ts | package.json、options |
| 认证与凭据 | API Key、OAuth 管理 | auth-storage.ts | 不涉及（离线 Mock） |
| 可观测与评测 | 事件、诊断、测试、回放 | telemetry、diagnostics、evals | 事件流、diagnostics、tests |
| 会话与协议 | 持久化、恢复、headless 驱动 | session-manager.ts、rpc-entry.ts | src/rpc/*、cli/main.ts |

阅读路线：先读第一篇建立全局，再读第二、五、六篇理解上下文与工具，然后读第三、四篇理解规划与记忆，最后读第七、八篇与复刻章节。每章末尾的自测题答案在章末列出，建议先合上讲义作答。

# 第一篇　总装与 Loop

## 第1章　Harness 的 16 个组成与边界

### 本章目标与前置

本章目标：建立 Harness 的整体模型，明确模型与 Harness 的职责边界，并记住 16 个组成。前置：前置课三、四。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| Harness | 模型之外的运行时系统，负责循环、工具、上下文、记忆、协议与安全 |
| 模型（Model） | 输入消息与工具声明、输出 assistant 消息的函数，不执行任何工具 |
| 边界 | 明确由谁负责的接口，例如参数校验属于 Harness，不信任模型输出 |

### 1.1 为什么按组成而不是按文件学

框架源码常按语言习惯拆文件，例如消息放一个文件、工具放一个文件。但换一个框架，文件名全变，组成不变：任何能长期运行的 Agent 都需要循环、上下文控制、工具管理、记忆、扩展与协议。按组成学习，知识可以迁移到 Deep Agents、LangGraph 或其他框架；按文件名学习，只记住了一个项目的目录结构。

PI 的架构是“三层包加宿主”：`packages/ai` 负责供应商适配，`packages/agent` 负责循环，`packages/coding-agent` 是宿主，负责会话、资源、扩展、压缩与协议。教学工程 `mini_pi` 用一个包复刻三层的核心语义，RPC 单独放在 `src/rpc`。

### 1.2 模型与 Harness 的分工

模型只做两件事：理解当前消息并生成文本或工具调用。所有确定性工作都由 Harness 承担：哪些工具对模型可见、参数是否符合 schema、路径是否越界、上下文是否超限、工具结果是否截断、失败后是否重试、是否需要人工审批。一个常见误区是把安全规则写进系统提示就认为安全了，实际上系统提示只是建议，真正的约束必须在 Harness 代码里执行。

### 动手验证

对照前置课四的表格，在工程里找到每个组成对应的至少一个文件，并运行 `npm run check` 确认 101 项测试全部通过。

### 自测题

1. 模型与 Harness 的职责边界是什么？

2. 为什么按组成学习比按文件学习更容易迁移？

3. PI 的三层包分别负责什么？

### 自测题答案

1. 模型负责理解与生成，Harness 负责工具执行、状态、上下文、安全与协议等确定性工作。

2. 文件组织因项目而异，但 Loop、上下文、工具、记忆、扩展、协议这些组成是任何 Agent 系统都具备的。

3. pi-ai 负责模型供应商适配，pi-agent 负责 Agent 循环，coding-agent 是宿主，负责会话、资源、扩展与协议。

## 第2章　模型接入、认证与配置总装

### 本章目标与前置

本章目标：理解统一模型接口 `StreamFn`，看懂 `llm.ts` 的模型描述与流式事件，并了解真实 PI 在启动时如何解析模型、认证与设置。前置：前置课三。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 模型描述（Model） | 模型 id、供应商、上下文窗口、最大输出与单价等元数据 |
| StreamFn | 所有模型适配器统一实现的函数类型，返回异步流式事件 |
| 流式事件 | start、text_delta、thinking_delta、toolcall_end、done、error |
| MockLLM | 按剧本确定性产出流式事件的假模型，用于离线测试 |

### 2.1 真实 PI 的模型接入与启动装配

真实 PI 启动时先读取 `core/settings-manager.ts` 合并全局与项目设置，再由 `core/model-registry.ts` 与 `core/model-resolver.ts` 解析用户选择的模型或默认模型；凭据由 `core/auth-storage.ts` 与 `core/runtime-credentials.ts` 管理，支持 API Key 与 OAuth；真正调用由 `packages/ai` 内的供应商实现完成。教学工程不复刻这些外围模块，而是保留最关键的抽象：只要替换 `StreamFn`，内核一行不改就能从 MockLLM 切到真实模型。

### 2.2 模型适配层源码讲解

```
// ── src/mini_pi/llm.ts（全文 222 行）
/**
 * 供应商层（对照 packages/ai）：模型描述、流式事件与可插拔的 StreamFn。
 *
 * 真实 pi-ai 把 40 多家供应商的差异藏在一个统一的流式接口后面，使用方只依赖
 * StreamFn 这一个函数类型。本文件保留同样的抽象：只要换掉 streamFn，
 * 就能把 MockLLM 换成真实模型，而 Agent Loop 一行不改。
 */

import {
  createAssistantMessage,
  type AssistantMessage,
  type AssistantContent,
  type Message,
  type StopReason,
  type TextContent,
  type ToolCallContent,
  type Usage,
} from './messages.ts';
import type { ToolDefinition } from './tools.ts';

/** 模型描述（对照 pi-ai 的 Model 类型，这里只保留教学必需字段）。 */
export interface Model {
  id: string;
  name: string;
  provider: string;
  api: string;
  contextWindow: number;
  maxTokens: number;
  reasoning: boolean;
  cost: { input: number; output: number };
}

export function createModel(overrides: Partial<Model> = {}): Model {
  return {
    id: 'mock-model',
    name: 'Mock Model',
    provider: 'mock',
    api: 'mock',
    contextWindow: 128000,
    maxTokens: 4096,
    reasoning: false,
    cost: { input: 0, output: 0 },
    ...overrides,
  };
}

/** 一次 LLM 调用的输入：消息列表 + 当前对模型可见的工具声明。 */
export interface LLMRequest {
  messages: Message[];
  tools: ToolDefinition[];
}

export interface StreamOptions {
  signal?: AbortSignal;
  apiKey?: string;
}

/** 流式事件（真实 pi-ai 事件更细，这里合并为 5 类，语义对齐）。 */
export type ProviderEvent =
  | { type: 'start'; partial: AssistantMessage }
  | { type: 'text_delta'; delta: string; partial: AssistantMessage }
  | { type: 'thinking_delta'; delta: string; partial: AssistantMessage }
  | { type: 'toolcall_end'; toolCall: ToolCallContent; partial: AssistantMessage }
  | { type: 'done'; message: AssistantMessage }
  | { type: 'error'; message: AssistantMessage };

/** 所有模型适配器都要实现的唯一函数类型。 */
export type StreamFn = (
  model: Model,
  request: LLMRequest,
  options?: StreamOptions,
) => AsyncIterable<ProviderEvent>;

/** MockLLM 的一“幕”剧本：一次模型调用返回什么，完全由剧本决定。 */
export interface MockTurn {
  thought?: string;
  text?: string;
  toolCalls?: Array<{ name: string; arguments?: Record<string, unknown>; id?: string }>;
  stopReason?: StopReason;
  usage?: Partial<Usage>;
  errorMessage?: string;
  /** 流式输出前的延迟（毫秒），用于演示中断（abort）。 */
  delayMs?: number;
}

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (ms <= 0) return resolve();
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener(
      'abort',
      () => {
        clearTimeout(timer);
        resolve();
      },
      { once: true },
    );
  });
}

/**
 * 确定性 MockLLM：按调用次序从剧本取一幕，逐块产出流式事件。
 * 无网络、无密钥、无随机数，测试与 demo 的输出因此可以逐字断言。
 */
export class MockLLM {
  readonly script: MockTurn[];
  callCount = 0;
  /** 每次调用收到的请求快照，供测试断言“模型到底看到了什么”。 */
  readonly requests: LLMRequest[] = [];
  readonly streamFn: StreamFn;

  constructor(script: MockTurn[] = []) {
    this.script = script;
    this.streamFn = (model, request, options) => this.#stream(model, request, options);
  }

  async *#stream(model: Model, request: LLMRequest, options?: StreamOptions): AsyncIterable<ProviderEvent> {
    const index = this.callCount++;
    this.requests.push(request);
    const turn: MockTurn = this.script[index] ?? { text: '（剧本已执行完毕，任务结束）' };

    // 触发 start：此时 partial 只有空的 content 数组
    let partial = createAssistantMessage([], { stopReason: 'stop' });
    yield { type: 'start', partial };

    if (turn.delayMs) await sleep(turn.delayMs, options?.signal);

    if (options?.signal?.aborted) {
      const aborted = createAssistantMessage([], { stopReason: 'aborted', errorMessage: '请求已被中断' });
      yield { type: 'error', message: aborted };
      return;
    }

    // 思考块（模拟 reasoning 模型）
    if (turn.thought) {
      const thinking = { type: 'thinking' as const, thinking: '' };
      partial = createAssistantMessage([thinking], { stopReason: 'stop' });
      for (const piece of chunk(turn.thought)) {
        thinking.thinking += piece;
        partial = createAssistantMessage([{ ...thinking }], { stopReason: 'stop' });
        yield { type: 'thinking_delta', delta: piece, partial };
      }
    }

    // 文本块
    let textBlock: TextContent | null = null;
    if (turn.text) {
      textBlock = { type: 'text', text: '' };
      const blocks: AssistantContent[] = [...partial.content, textBlock];
      partial = createAssistantMessage(blocks, { stopReason: 'stop' });
      for (const piece of chunk(turn.text)) {
        textBlock.text += piece;
        partial = createAssistantMessage([...partial.content], { stopReason: 'stop' });
        yield { type: 'text_delta', delta: piece, partial };
      }
    }

    // 工具调用块（每个调用一次性完成，id 缺省时由调用序号生成）
    for (let i = 0; i < (turn.toolCalls?.length ?? 0); i++) {
      const spec = turn.toolCalls![i];
      const toolCall: ToolCallContent = {
        type: 'toolCall',
        id: spec.id ?? `call_${index}_${i}`,
        name: spec.name,
        arguments: spec.arguments ?? {},
      };
      partial = createAssistantMessage([...partial.content, toolCall], { stopReason: 'stop' });
      yield { type: 'toolcall_end', toolCall, partial };
    }

    // 最终消息：带 stopReason 与用量；error 类型产出 error 事件
    const final = createAssistantMessage(partial.content, {
      stopReason: turn.stopReason ?? 'stop',
      usage: turn.usage,
      errorMessage: turn.errorMessage,
    });
    if (final.stopReason === 'error') {
      yield { type: 'error', message: final };
    } else {
      yield { type: 'done', message: final };
    }
    void model;
  }
}

/** 把文本切成小块，模拟模型逐 token 流式输出。 */
export function chunk(text: string, size = 4): string[] {
  const pieces: string[] = [];
  for (let i = 0; i < text.length; i += size) pieces.push(text.slice(i, i + size));
  return pieces;
}

/**
 * EchoLLM：把最后一条用户消息原样回显，用于 RPC 演示与 CLI 联调。
 * 同样实现 StreamFn，可随时替换 MockLLM。
 */
export class EchoLLM {
  callCount = 0;
  readonly streamFn: StreamFn;

  constructor(prefix = '收到') {
    this.streamFn = (_model, request) => this.#stream(prefix, request);
  }

  async *#stream(prefix: string, request: LLMRequest): AsyncIterable<ProviderEvent> {
    this.callCount++;
    const lastUser = [...request.messages].reverse().find((m) => m.role === 'user');
    const text = `${prefix}: ${lastUser && lastUser.role === 'user' ? lastUser.content : ''}`;
    let partial: AssistantMessage = createAssistantMessage([], { stopReason: 'stop' });
    yield { type: 'start', partial };
    for (const piece of chunk(text, 8)) {
      const block: TextContent = { type: 'text', text: piece };
      partial = createAssistantMessage([...partial.content, block], { stopReason: 'stop' });
      yield { type: 'text_delta', delta: piece, partial };
    }
    const final = createAssistantMessage([{ type: 'text', text }], {
      stopReason: 'stop',
      usage: { input: 10, output: 10 },
    });
    yield { type: 'done', message: final };
  }
}
```

`Model` 这里只保留教学必需字段：`id`、`name`、`provider`、`api`、`contextWindow`、`maxTokens`、`reasoning` 与 `cost`。`createModel` 给出默认值，测试里用 `createModel({ contextWindow: 160 })` 覆盖上下文窗口来触发压缩。`LLMRequest` 只有消息与工具声明两项，这正是模型每轮能看到的全部输入。

`StreamFn` 的签名是 `(model, request, options) => AsyncIterable<ProviderEvent>`。六种事件中，`toolcall_end` 表示一个完整工具调用已生成，`done` 携带最终消息与用量，`error` 表示模型调用失败。MockLLM 按剧本顺序消费，`requests` 数组保存每次请求的快照，测试据此断言“模型到底看到了什么”，例如工具结果是否回灌、系统提示是否注入了记忆。

### 动手验证

运行 `npm run demo:01`，观察输出第一段的事件序列；再打开 `tests/loop.test.ts` 中“一次纯文本对话”的用例，对比测试断言的请求消息角色。

### 自测题

1. `StreamFn` 的作用是什么？

2. 为什么 MockLLM 要记录每次请求？

3. 真实 PI 启动时模型与认证分别由哪些模块处理？

### 自测题答案

1. 把所有模型供应商的差异统一成一个函数签名，内核只依赖它。

2. 用来断言模型实际收到的系统提示、消息历史与工具声明是否符合预期。

3. 模型由 model-registry、model-resolver、model-runtime 处理，认证由 auth-storage 与 runtime-credentials 处理。

## 第3章　Loop 内核

### 本章目标与前置

本章目标：逐段理解 `agent_loop.ts` 的双层循环、消息队列、工具执行管线与全部边界条件。前置：第2章、前置课三。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 双层循环 | 内层处理工具调用与 steering，外层处理 follow-up 与结束条件 |
| steering | 运行中插话，在下一轮模型请求前并入消息流 |
| follow-up | 本轮本应结束时追加的后续消息，有则再开一轮 |
| 截断保护 | stopReason 为 length 时拒绝执行整批工具调用 |
| terminate | 工具结果的终止标记，整批为真时不再请求模型 |

### 3.1 循环骨架

```
// ── src/mini_pi/agent_loop.ts（全文 648 行）
/**
 * Agent Loop（对照 packages/agent/src/agent-loop.ts）。
 *
 * 与“调一次模型、exec 一个工具”的朴素写法相比，循环要负责：
 * 1. 双层循环：inner 处理工具调用与 steering；outer 在准备结束时吸收 follow-up；
 * 2. turn 级扩展点：prepareNextTurn（压缩等长操作）/ finishTurn（决定结束或继续）；
 * 3. 工具全生命周期：prepare（校验 + beforeToolCall 可阻断）→ execute → finalize（afterToolCall 可改写）；
 * 4. 并行 / 顺序执行、terminate 终止批次；
 * 5. 截断保护：stopReason === 'length' 时，整批工具调用一律判失败，绝不执行半截参数；
 * 6. 工具集变化声明：上下文里工具增删时，向消息流追加一条带 toolsAdded/toolsRemoved 的 system 消息。
 */

import {
  EMPTY_USAGE,
  createSystemMessage,
  createToolResultMessage,
  getToolCalls,
  type AgentMessage,
  type AssistantMessage,
  type AssistantContent,
  type Message,
  type StopReason,
  type TextContent,
  type ToolCallContent,
  type ToolResultMessage,
} from './messages.ts';
import type { Model, StreamFn } from './llm.ts';
import {
  createErrorToolResult,
  toToolDefinition,
  validateToolArguments,
  type AgentTool,
  type AgentToolResult,
  type JsonSchemaObject,
  type ToolUpdateCallback,
} from './tools.ts';
import type { AgentEvent, AgentEventSink } from './events.ts';

// ─────────────────────────────── 配置类型 ───────────────────────────────

export interface AgentContext {
  systemPrompt: string;
  messages: AgentMessage[];
  tools: AgentTool[];
}

export interface BeforeToolCallContext {
  toolCall: ToolCallContent;
  args: Record<string, unknown>;
  tool: AgentTool;
}

export interface BeforeToolCallResult {
  block?: boolean;
  reason?: string;
  terminate?: boolean;
}

export interface AfterToolCallContext {
  toolCall: ToolCallContent;
  args: Record<string, unknown>;
  result: AgentToolResult;
  isError: boolean;
}

export interface AfterToolCallResult {
  content?: TextContent[];
  details?: unknown;
  isError?: boolean;
  terminate?: boolean;
}

export interface TurnContext {
  message: AssistantMessage;
  toolResults: ToolResultMessage[];
  /** 本轮结束时的完整消息快照（含本轮新增）。 */
  messages: AgentMessage[];
}

export interface TurnDecision {
  action: 'end' | 'continue';
}

/** prepareNextTurn 的返回值：可在下一轮开始前换模型、改工具集、追加消息（例如压缩摘要）。 */
export interface NextTurnUpdate {
  model?: Model;
  tools?: AgentTool[];
  messages?: AgentMessage[];
}

export interface AgentLoopConfig {
  model: Model;
  streamFn: StreamFn;
  /** 把内核消息转成 LLM 可消费的消息；默认原样返回。 */
  convertToLlm?: (messages: AgentMessage[]) => Message[] | Promise<Message[]>;
  /** 调用模型前对消息做整体变换（例如裁剪旧消息）。 */
  transformContext?: (messages: AgentMessage[], signal?: AbortSignal) => AgentMessage[] | Promise<AgentMessage[]>;
  beforeToolCall?: (
    ctx: BeforeToolCallContext,
    signal?: AbortSignal,
  ) => BeforeToolCallResult | void | Promise<BeforeToolCallResult | void>;
  afterToolCall?: (
    ctx: AfterToolCallContext,
    signal?: AbortSignal,
  ) => AfterToolCallResult | void | Promise<AfterToolCallResult | void>;
  finishTurn?: (turn: TurnContext, signal?: AbortSignal) => TurnDecision | void | Promise<TurnDecision | void>;
  prepareNextTurn?: (turn: TurnContext, signal?: AbortSignal) => NextTurnUpdate | void | Promise<NextTurnUpdate | void>;
  /** 拉取运行中插话（steering）：在下一轮开始前生效。 */
  getSteeringMessages?: () => AgentMessage[] | Promise<AgentMessage[]>;
  /** 拉取后续消息（follow-up）：在本轮本应结束时继续一轮。 */
  getFollowUpMessages?: () => AgentMessage[] | Promise<AgentMessage[]>;
  /** 最大轮数护栏，防止模型陷入“调工具 → 再调工具”的死循环。 */
  maxTurns?: number;
  toolExecution?: 'parallel' | 'sequential';
  missingToolError?: (toolCall: ToolCallContent) => string | undefined;
  apiKey?: string;
}

export type LoopEndReason = 'completed' | 'error' | 'aborted' | 'max_turns';

export interface LoopResult {
  newMessages: AgentMessage[];
  reason: LoopEndReason;
}

// ─────────────────────────────── 入口函数 ───────────────────────────────

/** 默认的消息转换：过滤出 LLM 认识的四类角色（扩展自定义条目会被丢弃）。 */
export function defaultConvertToLlm(messages: AgentMessage[]): Message[] {
  return messages.filter(
    (m) => m.role === 'system' || m.role === 'user' || m.role === 'assistant' || m.role === 'toolResult',
  );
}

/** 启动一个新任务的循环：先把 prompts 并入上下文并广播，再进入主循环。 */
export async function runAgentLoop(
  prompts: AgentMessage[],
  context: AgentContext,
  config: AgentLoopConfig,
  emit: AgentEventSink,
  signal?: AbortSignal,
): Promise<LoopResult> {
  const newMessages: AgentMessage[] = [...prompts];
  for (const message of prompts) {
    context.messages.push(message);
  }
  await emit({ type: 'agent_start' });
  await emit({ type: 'turn_start' });
  for (const message of prompts) {
    await emit({ type: 'message_start', message });
    await emit({ type: 'message_end', message });
  }
  return await runLoop(context, newMessages, config, emit, signal);
}

/** 不追加新消息，直接基于当前上下文续跑（重试等场景）；最后一条消息不能是 assistant。 */
export async function runAgentLoopContinue(
  context: AgentContext,
  config: AgentLoopConfig,
  emit: AgentEventSink,
  signal?: AbortSignal,
): Promise<LoopResult> {
  const last = context.messages[context.messages.length - 1];
  if (!last) throw new Error('无法续跑：上下文为空');
  if (last.role === 'assistant') throw new Error('无法续跑：最后一条消息不能是 assistant');
  await emit({ type: 'agent_start' });
  await emit({ type: 'turn_start' });
  return await runLoop(context, [], config, emit, signal);
}

// ─────────────────────────────── 主循环 ───────────────────────────────

async function runLoop(
  context: AgentContext,
  newMessages: AgentMessage[],
  initialConfig: AgentLoopConfig,
  emit: AgentEventSink,
  signal?: AbortSignal,
): Promise<LoopResult> {
  let config = initialConfig;
  const maxTurns = config.maxTurns ?? 20;
  let turns = 0;
  let lastTurn: TurnContext | undefined;
  const declaredTools = new Set<string>(getDeclaredToolNames(context.messages) ?? context.tools.map((t) => t.name));
  let pendingMessages = await pull(config.getSteeringMessages);

  // outer：本轮本应结束时，若有 follow-up 或显式继续，则再进入一轮
  while (true) {
    let hasMoreToolCalls = true;

    // inner：处理工具调用与 steering
    while (hasMoreToolCalls || pendingMessages.length > 0) {
      if (++turns > maxTurns) {
        await emit({ type: 'agent_end', messages: newMessages });
        return { newMessages, reason: 'max_turns' };
      }

      if (lastTurn) {
        // 上一轮结束后的准备（真实 pi 里压缩、摘要就在这个钩子里完成）
        const update = await config.prepareNextTurn?.(lastTurn, signal);
        if (update) {
          if (update.model) config = { ...config, model: update.model };
          if (update.tools) context.tools = update.tools;
          for (const message of update.messages ?? []) {
            context.messages.push(message);
            newMessages.push(message);
            await emitMessage(emit, message, false);
          }
        }
        // prepareNextTurn 可能耗时，期间可能又来了 steering，因此再拉一次
        if (pendingMessages.length === 0) pendingMessages = await pull(config.getSteeringMessages);
        await emit({ type: 'turn_start' });
      }

      // 工具集变化：写一条 system 消息声明增量，让“可执行工具”与“模型被告知的工具”始终一致
      await declareToolChanges(context, declaredTools, emit, newMessages);

      // 把 steering / 准备阶段追加的消息正式并入消息流
      for (const message of pendingMessages) {
        context.messages.push(message);
        newMessages.push(message);
        await emitMessage(emit, message, false);
      }
      pendingMessages = [];

      // Reason：调用模型（内部完成 transformContext → convertToLlm → 流式事件 → 落成最终消息）
      const message = await streamAssistantResponse(context, config, signal, emit);
      newMessages.push(message);

      // 模型报错或被中断：结束本轮与整个任务
      if (message.stopReason === 'error' || message.stopReason === 'aborted') {
        lastTurn = { message, toolResults: [], messages: context.messages };
        await config.finishTurn?.(lastTurn, signal);
        await emit({ type: 'turn_end', message, toolResults: [] });
        await emit({ type: 'agent_end', messages: newMessages });
        return { newMessages, reason: message.stopReason === 'aborted' ? 'aborted' : 'error' };
      }

      // Act：处理工具调用
      const toolCalls = getToolCalls(message);
      let toolResults: ToolResultMessage[] = [];
      hasMoreToolCalls = false;
      if (toolCalls.length > 0) {
        const batch =
          message.stopReason === 'length'
            ? await failToolCallsFromTruncatedMessage(toolCalls, emit)
            : await executeToolCalls(context, message, toolCalls, config, signal, emit);
        toolResults = batch.messages;
        hasMoreToolCalls = !batch.terminate;
        for (const result of toolResults) {
          context.messages.push(result);
          newMessages.push(result);
        }
      }

      // Observe + Verify：把本轮结果交给宿主的 finishTurn，可要求直接结束
      lastTurn = { message, toolResults, messages: context.messages };
      const decision = await config.finishTurn?.(lastTurn, signal);
      await emit({ type: 'turn_end', message, toolResults });

      if (decision?.action === 'end') {
        await emit({ type: 'agent_end', messages: newMessages });
        return { newMessages, reason: 'completed' };
      }

      pendingMessages = await pull(config.getSteeringMessages);
    }

    // inner 结束：检查 follow-up，有则再进入一轮
    const followUps = await pull(config.getFollowUpMessages);
    if (followUps.length > 0) {
      pendingMessages = followUps;
      continue;
    }
    break;
  }

  await emit({ type: 'agent_end', messages: newMessages });
  return { newMessages, reason: 'completed' };
}

async function pull(provider?: () => AgentMessage[] | Promise<AgentMessage[]>): Promise<AgentMessage[]> {
  if (!provider) return [];
  const messages = await provider();
  return messages ?? [];
}

async function emitMessage(emit: AgentEventSink, message: AgentMessage, isNew: boolean): Promise<void> {
  await emit({ type: 'message_start', message });
  await emit({ type: 'message_end', message });
  void isNew;
}

// ─────────────────────────────── 工具集变化声明 ───────────────────────────────

/** 从最近一条带 tools 字段的 system 消息里取“已声明工具集”。 */
export function getDeclaredToolNames(messages: AgentMessage[]): string[] | undefined {
  for (let i = messages.length - 1; i >= 0; i--) {
    const m = messages[i];
    if (m.role === 'system' && m.tools) return m.tools;
  }
  return undefined;
}

async function declareToolChanges(
  context: AgentContext,
  declared: Set<string>,
  emit: AgentEventSink,
  newMessages: AgentMessage[],
): Promise<void> {
  const current = context.tools.map((t) => t.name);
  const added = current.filter((name) => !declared.has(name));
  const removed = [...declared].filter((name) => !current.includes(name));
  if (added.length === 0 && removed.length === 0) return;
  const message = createSystemMessage('', { tools: current, ...(added.length ? { toolsAdded: added } : {}), ...(removed.length ? { toolsRemoved: removed } : {}) });
  declared.clear();
  for (const name of current) declared.add(name);
  context.messages.push(message);
  newMessages.push(message);
  await emitMessage(emit, message, false);
}

// ─────────────────────────────── 调用模型 ───────────────────────────────

/** 把上下文转成 LLM 消息并消费流式事件，最终把一条完整的 AssistantMessage 写入消息流。 */
async function streamAssistantResponse(
  context: AgentContext,
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
  emit: AgentEventSink,
): Promise<AssistantMessage> {
  let messages: AgentMessage[] = context.messages;
  if (config.transformContext) messages = await config.transformContext(messages, signal);
  const convert = config.convertToLlm ?? defaultConvertToLlm;
  const llmMessages = await convert(messages);
  const tools = (context.tools ?? []).map(toToolDefinition);

  const response = config.streamFn(
    config.model,
    { messages: llmMessages, tools },
    { signal, apiKey: config.apiKey },
  );

  let partial: AssistantMessage | null = null;
  let addedPartial = false;

  for await (const event of response) {
    switch (event.type) {
      case 'start': {
        partial = event.partial;
        context.messages.push(partial);
        addedPartial = true;
        await emit({ type: 'message_start', message: partial });
        break;
      }
      case 'text_delta':
      case 'thinking_delta': {
        if (partial) {
          partial = event.partial;
          context.messages[context.messages.length - 1] = partial;
          await emit({
            type: 'message_update',
            kind: event.type === 'text_delta' ? 'text' : 'thinking',
            text: event.delta,
          });
        }
        break;
      }
      case 'toolcall_end': {
        if (partial) {
          partial = event.partial;
          context.messages[context.messages.length - 1] = partial;
        }
        break;
      }
      case 'done':
      case 'error': {
        const final = event.message;
        if (addedPartial) {
          context.messages[context.messages.length - 1] = final;
        } else {
          context.messages.push(final);
          await emit({ type: 'message_start', message: final });
        }
        await emit({ type: 'message_end', message: final });
        return final;
      }
    }
  }

  // 防御：流既没有 done 也没有 error 就结束，按错误处理，避免循环空转
  const final: AssistantMessage = {
    role: 'assistant',
    content: [],
    stopReason: 'error',
    usage: EMPTY_USAGE,
    timestamp: Date.now(),
    errorMessage: '模型流意外结束（没有 done/error 事件）',
  };
  context.messages.push(final);
  await emit({ type: 'message_start', message: final });
  await emit({ type: 'message_end', message: final });
  return final;
}

// ─────────────────────────────── 工具执行 ───────────────────────────────

interface ExecutedToolCallBatch {
  messages: ToolResultMessage[];
  terminate: boolean;
}

interface FinalizedToolCallOutcome {
  toolCall: ToolCallContent;
  result: AgentToolResult;
  isError: boolean;
  durationMs?: number;
}

type PreparedToolCall = { kind: 'prepared'; toolCall: ToolCallContent; tool: AgentTool; args: Record<string, unknown> };
type ImmediateOutcome = { kind: 'immediate'; result: AgentToolResult; isError: boolean; terminate?: boolean };

async function executeToolCalls(
  context: AgentContext,
  assistantMessage: AssistantMessage,
  toolCalls: ToolCallContent[],
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
  emit: AgentEventSink,
): Promise<ExecutedToolCallBatch> {
  void assistantMessage;
  // 只要批里有任一工具声明为 sequential，整批改为串行（有副作用的工具不能并发）
  const hasSequential = toolCalls.some(
    (tc) => context.tools.find((t) => t.name === tc.name)?.executionMode === 'sequential',
  );
  if (config.toolExecution === 'sequential' || hasSequential) {
    return executeSequential(context, toolCalls, config, signal, emit);
  }
  return executeParallel(context, toolCalls, config, signal, emit);
}

async function executeSequential(
  context: AgentContext,
  toolCalls: ToolCallContent[],
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
  emit: AgentEventSink,
): Promise<ExecutedToolCallBatch> {
  const finalized: FinalizedToolCallOutcome[] = [];
  const messages: ToolResultMessage[] = [];
  for (const toolCall of toolCalls) {
    await emit({ type: 'tool_execution_start', toolCallId: toolCall.id, toolName: toolCall.name, args: toolCall.arguments });
    const preparation = await prepareToolCall(context, toolCall, config, signal);
    let outcome: FinalizedToolCallOutcome;
    if (preparation.kind === 'immediate') {
      outcome = { toolCall, result: preparation.result, isError: preparation.isError };
    } else {
      const executed = await executePreparedToolCall(preparation, signal, emitToolUpdate(toolCall, emit));
      outcome = await finalizeExecutedToolCall(preparation, executed, config, signal);
    }
    await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: outcome.isError, ...(outcome.durationMs !== undefined ? { durationMs: outcome.durationMs } : {}) });
    const msg = toToolResultMessage(outcome);
    await emitMessage(emit, msg, true);
    finalized.push(outcome);
    messages.push(msg);
  }
  return { messages, terminate: shouldTerminateToolBatch(finalized) };
}

async function executeParallel(
  context: AgentContext,
  toolCalls: ToolCallContent[],
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
  emit: AgentEventSink,
): Promise<ExecutedToolCallBatch> {
  type Entry = FinalizedToolCallOutcome | (() => Promise<FinalizedToolCallOutcome>);
  const entries: Entry[] = [];

  for (const toolCall of toolCalls) {
    await emit({ type: 'tool_execution_start', toolCallId: toolCall.id, toolName: toolCall.name, args: toolCall.arguments });
    const preparation = await prepareToolCall(context, toolCall, config, signal);
    if (preparation.kind === 'immediate') {
      const outcome: FinalizedToolCallOutcome = { toolCall, result: preparation.result, isError: preparation.isError };
      await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: outcome.isError });
      entries.push(outcome);
      continue;
    }
    entries.push(async () => {
      if (signal?.aborted) {
        const outcome: FinalizedToolCallOutcome = { toolCall, result: createErrorToolResult('Operation aborted'), isError: true };
        await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: true });
        return outcome;
      }
      const executed = await executePreparedToolCall(preparation, signal, emitToolUpdate(toolCall, emit));
      const outcome = await finalizeExecutedToolCall(preparation, executed, config, signal);
      await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: outcome.isError, ...(outcome.durationMs !== undefined ? { durationMs: outcome.durationMs } : {}) });
      return outcome;
    });
  }

  // 并发执行但结果保持原顺序（Promise.all 按输入顺序返回）
  const ordered = await Promise.all(entries.map((e) => (typeof e === 'function' ? e() : Promise.resolve(e))));
  const messages: ToolResultMessage[] = [];
  for (const outcome of ordered) {
    const msg = toToolResultMessage(outcome);
    await emitMessage(emit, msg, true);
    messages.push(msg);
  }
  return { messages, terminate: shouldTerminateToolBatch(ordered) };
}

/** prepare：中断检查 → 找工具 → 参数校验 → beforeToolCall（可阻断）。任何一步失败都转为 isError 结果。 */
async function prepareToolCall(
  context: AgentContext,
  toolCall: ToolCallContent,
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
): Promise<PreparedToolCall | ImmediateOutcome> {
  if (signal?.aborted) {
    return { kind: 'immediate', result: createErrorToolResult('Operation aborted'), isError: true };
  }
  const tool = context.tools.find((t) => t.name === toolCall.name);
  if (!tool) {
    return {
      kind: 'immediate',
      result: createErrorToolResult(config.missingToolError?.(toolCall) ?? `Tool ${toolCall.name} not found`),
      isError: true,
    };
  }
  try {
    const args = validateToolArguments(tool, toolCall.arguments);
    if (config.beforeToolCall) {
      const before = await config.beforeToolCall({ toolCall, args, tool }, signal);
      if (before?.block) {
        const result = createErrorToolResult(before.reason || 'Tool execution was blocked');
        if (before.terminate === true) result.terminate = true;
        return { kind: 'immediate', result, isError: true, terminate: before.terminate };
      }
    }
    return { kind: 'prepared', toolCall, tool, args };
  } catch (error) {
    return { kind: 'immediate', result: createErrorToolResult(error instanceof Error ? error.message : String(error)), isError: true };
  }
}

interface ExecutedToolCallOutcome {
  result: AgentToolResult;
  isError: boolean;
  durationMs: number;
}

/** execute：计时、捕获异常（工具抛错不外泄为循环崩溃）、把 partial update 转成事件。 */
async function executePreparedToolCall(
  prepared: PreparedToolCall,
  signal: AbortSignal | undefined,
  onUpdate: ToolUpdateCallback,
): Promise<ExecutedToolCallOutcome> {
  const startedAt = performance.now();
  const elapsed = () => Math.round(performance.now() - startedAt);
  try {
    const result = await prepared.tool.execute(prepared.toolCall.id, prepared.args, signal, onUpdate);
    return { result, isError: result.isError === true, durationMs: elapsed() };
  } catch (error) {
    const durationMs = elapsed();
    return { result: createErrorToolResult(error instanceof Error ? error.message : String(error)), isError: true, durationMs };
  }
}

/** finalize：afterToolCall 可改写 content / details / isError / terminate；钩子自身抛错则整体判失败。 */
async function finalizeExecutedToolCall(
  prepared: PreparedToolCall,
  executed: ExecutedToolCallOutcome,
  config: AgentLoopConfig,
  signal: AbortSignal | undefined,
): Promise<FinalizedToolCallOutcome> {
  let result = executed.result;
  let isError = executed.isError;
  if (config.afterToolCall) {
    try {
      const after = await config.afterToolCall(
        { toolCall: prepared.toolCall, args: prepared.args, result, isError },
        signal,
      );
      if (after) {
        result = {
          ...result,
          content: after.content ?? result.content,
          details: after.details ?? result.details,
          terminate: after.terminate ?? result.terminate,
        };
        isError = after.isError ?? isError;
      }
    } catch (error) {
      result = createErrorToolResult(error instanceof Error ? error.message : String(error));
      isError = true;
    }
  }
  return { toolCall: prepared.toolCall, result, isError, durationMs: executed.durationMs };
}

function emitToolUpdate(toolCall: ToolCallContent, emit: AgentEventSink): ToolUpdateCallback {
  return (partialResult) => {
    void emit({ type: 'tool_execution_update', toolCallId: toolCall.id, partialResult });
  };
}

function toToolResultMessage(outcome: FinalizedToolCallOutcome): ToolResultMessage {
  return createToolResultMessage(outcome.toolCall.id, outcome.toolCall.name, outcome.result.content ?? [], {
    isError: outcome.isError,
    terminate: outcome.result.terminate,
    durationMs: outcome.durationMs,
  });
}

function shouldTerminateToolBatch(outcomes: FinalizedToolCallOutcome[]): boolean {
  return outcomes.length > 0 && outcomes.every((o) => o.result.terminate === true);
}

/**
 * 截断保护（对照 failToolCallsFromTruncatedMessage）：
 * stopReason === 'length' 说明输出触达 token 上限，工具调用参数可能被截断。
 * 流式输出会把半截 JSON “救”成能解析的对象，所以绝不能执行——全部判失败，让模型重发。
 */
async function failToolCallsFromTruncatedMessage(
  toolCalls: ToolCallContent[],
  emit: AgentEventSink,
): Promise<ExecutedToolCallBatch> {
  const messages: ToolResultMessage[] = [];
  for (const toolCall of toolCalls) {
    await emit({ type: 'tool_execution_start', toolCallId: toolCall.id, toolName: toolCall.name, args: toolCall.arguments });
    const outcome: FinalizedToolCallOutcome = {
      toolCall,
      result: createErrorToolResult(
        `Tool call "${toolCall.name}" was not executed: the response hit the output token limit, so its arguments may be truncated. Re-issue the tool call with complete arguments.`,
      ),
      isError: true,
    };
    await emit({ type: 'tool_execution_end', toolCallId: toolCall.id, toolName: toolCall.name, result: outcome.result, isError: true });
    const msg = toToolResultMessage(outcome);
    await emitMessage(emit, msg, true);
    messages.push(msg);
  }
  return { messages, terminate: false };
}

/** 供类型导出：工具参数 schema 在扩展里也会用到。 */
export type { JsonSchemaObject, ToolUpdateCallback, StopReason, AssistantContent };
```

循环入口是 `runAgentLoop` 与 `runAgentLoopContinue`。每一轮先做上下文准备：可选地调用 `transformContext` 裁剪消息，再调用 `convertToLlm` 过滤成模型可消费的消息；然后调用 `streamFn` 消费流式事件，把 `text_delta`、`thinking_delta`、`toolcall_end` 同步到 partial 消息并广播给订阅者，最后得到一条完整的 assistant 消息与 stopReason。

若 stopReason 为 `error` 或 `aborted`，本轮结束并返回对应原因；若为 `stop` 且没有工具调用，则检查 steering 与 follow-up 队列，有消息则继续下一轮，否则结束。若存在工具调用，则进入工具执行管线。

### 3.2 工具执行管线与边界

工具管线分三段：prepare 阶段先检查信号是否中断，查找工具、校验参数，调用 `beforeToolCall` 钩子，被拦截或校验失败都转成 isError 结果而不执行；execute 阶段计时并捕获异常，把任何抛错收口成 isError 结果，同时支持 `onUpdate` 进度；finalize 阶段调用 `afterToolCall` 允许改写 content、isError 与 terminate。并行执行时用 `Promise.all` 保持结果顺序与调用顺序一致；只要批内任一工具声明 sequential，整批串行。

四道安全边界必须记住：`stopReason === 'length'` 时整批工具不执行并返回错误要求模型重发；`maxTurns` 防止工具死循环；运行中再次调用 prompt 抛并发错误；abort 后返回 aborted 并广播完整收尾事件。工具抛异常不会让循环崩溃，而是变成模型可见的错误结果。

### 动手验证

运行 `npm run demo:03` 与 `npm run demo:04`，分别观察截断保护、轮数上限、中断事件序列，以及 steering 与 follow-up 在下一轮请求中的位置。

### 自测题

1. 双层循环分别处理什么？

2. 为什么工具异常要转成 isError 结果而不是抛出？

3. 截断保护为什么整批拒绝而不是只拒绝不完整的那个调用？

4. 并行执行为什么必须保留结果顺序？

### 自测题答案

1. 内层处理模型调用、工具执行与 steering；外层处理 follow-up 与结束条件。

2. 让模型看到失败原因并自我修正，同时避免整个任务失败。

3. 输出被截断说明整条 assistant 消息不完整，无法保证任何一个工具参数是完整可信的。

4. 工具结果消息要与 assistant 中的工具调用顺序对应，否则配对和后续回放会错位。

## 第4章　宿主编排与错误恢复

### 本章目标与前置

本章目标：理解 `Agent` 门面如何把状态、队列、扩展与事件装配起来，并了解真实 PI 的宿主层如何处理重试、溢出恢复与超时。前置：第3章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| Agent 门面 | 对宿主暴露 prompt、steer、followUp、abort、subscribe 的类 |
| agent_settled | 一次 prompt 彻底结束的信号，RPC 客户端据此判断空闲 |
| 并发保护 | 运行中再次 prompt 直接抛错的机制 |
| 错误恢复 | 模型报错后的重试、限流退避、上下文溢出后的压缩恢复 |

### 4.1 事件流与 Agent 门面

```
// ── src/mini_pi/events.ts（全文 36 行）
/**
 * Agent 事件流（对照 packages/agent 的 AgentEvent）。
 *
 * 内核只通过事件对外汇报进展：UI、RPC、日志、测试都订阅同一组事件，
 * 不需要侵入循环内部。真实 pi 用 EventStream 包装（以 agent_end 作为结束谓词），
 * 本教学工程用等价的回调 sink，语义一致。
 */

import type { AgentMessage, AssistantMessage, ToolResultMessage } from './messages.ts';
import type { AgentToolResult } from './tools.ts';

export type AgentEvent =
  | { type: 'agent_start' }
  | { type: 'turn_start' }
  | { type: 'message_start'; message: AgentMessage }
  | { type: 'message_update'; kind: 'text' | 'thinking'; text: string }
  | { type: 'message_end'; message: AgentMessage }
  | { type: 'tool_execution_start'; toolCallId: string; toolName: string; args: Record<string, unknown> }
  | { type: 'tool_execution_update'; toolCallId: string; partialResult: AgentToolResult }
  | {
      type: 'tool_execution_end';
      toolCallId: string;
      toolName: string;
      result: AgentToolResult;
      isError: boolean;
      durationMs?: number;
    }
  | { type: 'turn_end'; message: AssistantMessage; toolResults: ToolResultMessage[] }
  | { type: 'agent_end'; messages: AgentMessage[] }
  /** 一次 prompt 完全结束（无论成功、失败或中断），RPC 客户端以它作为“空闲”信号。 */
  | { type: 'agent_settled' };

export type AgentEventSink = (event: AgentEvent) => void | Promise<void>;

/** 事件类型名集合，方便扩展系统做类型提示。 */
export type AgentEventType = AgentEvent['type'];
// ── src/mini_pi/agent.ts（全文 232 行）
/**
 * Agent 门面（对照 packages/agent/src/agent.ts 的 Agent 类）。
 *
 * 把“状态 + 队列 + 中断 + 扩展”装配成一个可复用的对象，对宿主只暴露：
 *   prompt() / steer() / followUp() / abort() / subscribe() / getMessages()
 * 真实 pi 的 Agent 还负责初始 system 消息生成、pendingToolCalls 跟踪等，本项目取等价的最小集。
 */

import {
  createSystemMessage,
  createUserMessage,
  getAssistantText,
  getMessageText,
  type AssistantMessage,
  type AgentMessage,
} from './messages.ts';
import { createModel, type Model, type StreamFn } from './llm.ts';
import type { AgentTool } from './tools.ts';
import {
  runAgentLoop,
  type AfterToolCallResult,
  type AgentContext,
  type AgentLoopConfig,
  type LoopEndReason,
} from './agent_loop.ts';
import type { AgentEvent, AgentEventSink } from './events.ts';
import { ExtensionRunner, type ToolCallEventResult, type ToolResultEventResult } from './extensions.ts';

export const DEFAULT_SYSTEM_PROMPT =
  '你是一个严谨的工程助手。先理解目标，再决定是否调用工具；只根据工具返回的事实作答，不确定就明确说明。';

export interface AgentOptions {
  /** 模型适配器：MockLLM / EchoLLM / 真实模型，都是同一个 StreamFn 类型。 */
  streamFn: StreamFn;
  model?: Model;
  systemPrompt?: string;
  tools?: AgentTool[];
  extensions?: ExtensionRunner;
  convertToLlm?: AgentLoopConfig['convertToLlm'];
  transformContext?: AgentLoopConfig['transformContext'];
  beforeToolCall?: AgentLoopConfig['beforeToolCall'];
  afterToolCall?: AgentLoopConfig['afterToolCall'];
  finishTurn?: AgentLoopConfig['finishTurn'];
  prepareNextTurn?: AgentLoopConfig['prepareNextTurn'];
  toolExecution?: AgentLoopConfig['toolExecution'];
  maxTurns?: number;
}

export interface AgentState {
  systemPrompt: string;
  model: Model;
  tools: AgentTool[];
  messages: AgentMessage[];
  isStreaming: boolean;
}

export interface PromptResult {
  status: 'completed' | 'error' | 'aborted' | 'max_turns' | 'command';
  /** 本次 prompt 产生的新消息（不含历史）。 */
  newMessages: AgentMessage[];
  commandOutput?: string;
}

function mapReason(reason: LoopEndReason): PromptResult['status'] {
  if (reason === 'error') return 'error';
  if (reason === 'aborted') return 'aborted';
  if (reason === 'max_turns') return 'max_turns';
  return 'completed';
}

export class Agent {
  readonly state: AgentState;
  readonly options: AgentOptions;
  readonly extensions?: ExtensionRunner;
  readonly listeners = new Set<(event: AgentEvent) => void>();
  readonly steeringQueue: AgentMessage[] = [];
  readonly followUpQueue: AgentMessage[] = [];
  #abortController: AbortController | null = null;

  constructor(options: AgentOptions) {
    this.options = options;
    this.extensions = options.extensions;
    const tools = [...(options.tools ?? []), ...(options.extensions?.tools ?? [])];
    const systemPrompt = options.systemPrompt ?? DEFAULT_SYSTEM_PROMPT;
    this.state = {
      systemPrompt,
      model: options.model ?? createModel(),
      tools,
      // 初始 system 消息同时声明“当前可见工具集”，之后工具增删会追加带 toolsAdded/toolsRemoved 的增量消息
      messages: [createSystemMessage(systemPrompt, { tools: tools.map((t) => t.name) })],
      isStreaming: false,
    };
  }

  subscribe(listener: (event: AgentEvent) => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  /** 运行中动态增加工具：下一轮循环会自动向消息流写入工具变更声明。 */
  addTool(tool: AgentTool): void {
    this.state.tools.push(tool);
  }

  /** 运行中插话：在下一轮开始前生效（steering）。 */
  steer(text: string): void {
    this.steeringQueue.push(createUserMessage(text));
  }

  /** 追加后续消息：本轮本应结束时再进入一轮（follow-up）。 */
  followUp(text: string): void {
    this.followUpQueue.push(createUserMessage(text));
  }

  clearQueue(): { steering: string[]; followUp: string[] } {
    const steering = this.steeringQueue.map(getMessageText);
    const followUp = this.followUpQueue.map(getMessageText);
    this.steeringQueue.length = 0;
    this.followUpQueue.length = 0;
    return { steering, followUp };
  }

  abort(): void {
    this.#abortController?.abort();
  }

  get isStreaming(): boolean {
    return this.state.isStreaming;
  }

  getMessages(): AgentMessage[] {
    return this.state.messages;
  }

  getLastAssistantText(): string | null {
    for (let i = this.state.messages.length - 1; i >= 0; i--) {
      const message = this.state.messages[i];
      if (message.role === 'assistant') return getAssistantText(message);
    }
    return null;
  }

  /** 执行一个用户输入：可能是斜杠命令，也可能是一次完整的 Agent Loop。 */
  async prompt(text: string): Promise<PromptResult> {
    // 斜杠命令：交给扩展系统处理，不进入模型循环
    if (text.startsWith('/') && this.extensions) {
      const output = await this.extensions.runCommand(text);
      if (output !== undefined) {
        // 命令也算一次“运行结束”，同样要广播 agent_settled，订阅方（RPC/UI）才不会一直等
        await this.#emit({ type: 'agent_settled' });
        return { status: 'command', newMessages: [], commandOutput: output };
      }
    }
    if (this.state.isStreaming) {
      throw new Error('上一个任务仍在执行：请等待完成、调用 abort()，或改用 steer()/followUp() 排队');
    }

    const controller = new AbortController();
    this.#abortController = controller;
    this.state.isStreaming = true;

    const context: AgentContext = {
      systemPrompt: this.state.systemPrompt,
      messages: this.state.messages,
      tools: this.state.tools,
    };
    const emit: AgentEventSink = (event) => this.#emit(event);

    try {
      const result = await runAgentLoop([createUserMessage(text)], context, this.#buildConfig(), emit, controller.signal);
      return { status: mapReason(result.reason), newMessages: result.newMessages };
    } finally {
      this.#abortController = null;
      this.state.isStreaming = false;
      // 无论成功、失败还是中断，最后都广播 agent_settled，RPC 客户端以此判断“已空闲”
      await this.#emit({ type: 'agent_settled' });
    }
  }

  async #emit(event: AgentEvent): Promise<void> {
    for (const listener of [...this.listeners]) {
      await listener(event);
    }
    // 事件同时作为扩展的事件总线：扩展用 on(event) 订阅到的就是这里转发的
    if (this.extensions) await this.extensions.emit(event.type, event);
  }

  #buildConfig(): AgentLoopConfig {
    const options = this.options;
    const extensions = this.extensions;
    return {
      model: this.state.model,
      streamFn: options.streamFn,
      convertToLlm: options.convertToLlm,
      transformContext: options.transformContext,
      finishTurn: options.finishTurn,
      prepareNextTurn: options.prepareNextTurn,
      toolExecution: options.toolExecution,
      maxTurns: options.maxTurns,
      getSteeringMessages: () => this.steeringQueue.splice(0),
      getFollowUpMessages: () => this.followUpQueue.splice(0),
      // 工具调用前：先让扩展拦截（tool_call 事件），再走宿主自己的 beforeToolCall
      beforeToolCall: async (ctx, signal) => {
        if (extensions) {
          const r = await extensions.emit<ToolCallEventResult>('tool_call', { toolCall: ctx.toolCall, args: ctx.args });
          if (r?.block) return { block: true, reason: r.reason };
        }
        return options.beforeToolCall ? await options.beforeToolCall(ctx, signal) : undefined;
      },
      // 工具调用后：扩展的 tool_result 可改写结果，宿主钩子再叠加
      afterToolCall: async (ctx, signal) => {
        let merged: AfterToolCallResult | undefined;
        if (extensions) {
          const r = await extensions.emit<ToolResultEventResult>('tool_result', {
            toolCall: ctx.toolCall,
            args: ctx.args,
            result: ctx.result,
            isError: ctx.isError,
          });
          if (r) merged = { content: r.content, isError: r.isError };
        }
        const userAfter = options.afterToolCall ? await options.afterToolCall(ctx, signal) : undefined;
        if (userAfter) merged = { ...(merged ?? {}), ...userAfter };
        return merged;
      },
    };
  }
}

export type { AssistantMessage };
```

`Agent` 构造时合并调用方工具与扩展注册的工具，生成初始 system 消息并声明可见工具名。`prompt` 先判断斜杠命令：如果命中已注册命令，直接执行并广播 `agent_settled`，不进入模型循环；否则检查并发状态，创建 AbortController，把 `runAgentLoop` 跑完，并在 finally 中清除运行状态、广播 `agent_settled`。这样无论成功、报错、中断还是命令，宿主都能收到统一的结束信号。

`steer`、`followUp` 与 `clearQueue` 操作两个队列；`addTool` 在运行中追加工具，循环检测到工具集变化后会往消息流写入工具变更声明。扩展的 `tool_call` 与 `tool_result` 拦截被放在 `beforeToolCall` 与 `afterToolCall` 里，形成“扩展拦截优先、宿主钩子叠加”的顺序。

### 4.2 真实 PI 的宿主编排与错误恢复

真实 PI 的 `core/agent-session.ts` 有 4673 行，负责创建 Agent、管理会话文件、处理扩展事件、触发压缩、处理自动重试与上下文溢出恢复。教学工程把重试与恢复留作扩展点：调用方可以在 `prompt` 外层捕获 `status === 'error'` 后用退避重试；在 `prepareNextTurn` 或轮间调用 `compactMessages` 做压缩；用 `abort` 配合 AbortSignal 处理超时。需要强调的是，错误结果要分类：模型报错可重试，工具失败交给模型自愈，取消不应重试。

### 动手验证

运行 `npm run demo:01` 与 `npm run demo:04`，观察 `agent_settled` 出现时机；在 `tests/loop.test.ts` 中查找“模型返回 error”“abort”和“并发保护”三个用例并阅读断言。

### 自测题

1. `agent_settled` 与 `agent_end` 有什么区别？

2. 斜杠命令为什么也要广播 `agent_settled`？

3. 三类错误分别应该怎么处理？

### 自测题答案

1. `agent_end` 是内核循环结束事件；`agent_settled` 是宿主层信号，覆盖命令、成功、失败、中断等所有情况。

2. 因为宿主与 RPC 客户端以 `agent_settled` 判断空闲，不广播会一直等待。

3. 模型错误可退避重试；工具失败转成错误结果让模型修正；主动取消或超时不应重试。

# 第二篇　上下文工程

## 第5章　消息、流式与 token 计数

### 本章目标与前置

本章目标：掌握消息模型、内容块、用量统计与流式事件，知道它们如何共同决定上下文大小。前置：第2、3章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 角色（role） | system、user、assistant、toolResult 四种消息来源 |
| 内容块 | assistant 消息里的 text、thinking、toolCall 三种块 |
| StopReason | assistant 消息结束原因：stop、length、error、aborted |
| Usage | 一次调用的输入、输出、缓存读写、总 token 与成本 |

### 5.1 消息模型源码讲解

```
// ── src/mini_pi/messages.ts（全文 161 行）
/**
 * 消息模型（对照 packages/ai 的 Message 体系）。
 *
 * 设计要点：
 * 1. 四种角色：system / user / assistant / toolResult，与主流厂商消息一一对应；
 * 2. assistant 的 content 是“内容块数组”，工具调用是其中一种块（toolCall），
 *    因此一条 assistant 消息可以同时包含思考、文本和多个工具调用；
 * 3. 工具结果用独立的 toolResult 消息承载，通过 toolCallId 与调用配对；
 * 4. system 消息上可选携带 toolsAdded / toolsRemoved，用来向模型声明“本轮可见工具集的变化”。
 */

/** 助手消息的结束原因，决定 Agent Loop 的下一步动作。 */
export type StopReason = 'stop' | 'length' | 'error' | 'aborted';

export interface Usage {
  input: number;
  output: number;
  cacheRead: number;
  cacheWrite: number;
  totalTokens: number;
  /** 预估成本（美元），教学里只做输入/输出两项的线性计算。 */
  cost: number;
}

export const EMPTY_USAGE: Usage = {
  input: 0,
  output: 0,
  cacheRead: 0,
  cacheWrite: 0,
  totalTokens: 0,
  cost: 0,
};

export interface TextContent {
  type: 'text';
  text: string;
}

export interface ThinkingContent {
  type: 'thinking';
  thinking: string;
}

export interface ToolCallContent {
  type: 'toolCall';
  id: string;
  name: string;
  arguments: Record<string, unknown>;
}

export type AssistantContent = TextContent | ThinkingContent | ToolCallContent;

export interface SystemMessage {
  role: 'system';
  content: string;
  timestamp: number;
  /** 当前会话里模型可见的工具名清单（首次系统消息与工具变更消息都会携带）。 */
  tools?: string[];
  /** 相对上一条声明新增的工具名。 */
  toolsAdded?: string[];
  /** 相对上一条声明移除的工具名。 */
  toolsRemoved?: string[];
}

export interface UserMessage {
  role: 'user';
  content: string;
  timestamp: number;
}

export interface AssistantMessage {
  role: 'assistant';
  content: AssistantContent[];
  stopReason: StopReason;
  usage: Usage;
  timestamp: number;
  errorMessage?: string;
}

export interface ToolResultMessage {
  role: 'toolResult';
  toolCallId: string;
  toolName: string;
  content: TextContent[];
  isError: boolean;
  /** 为 true 时，若一批工具结果全部 terminate，则 Agent Loop 不再继续调用模型。 */
  terminate?: boolean;
  durationMs?: number;
  timestamp: number;
}

/** LLM 能直接消费的消息（本教学工程里 AgentMessage 与 Message 同构）。 */
export type Message = SystemMessage | UserMessage | AssistantMessage | ToolResultMessage;
/** 内核消息类型；真实 pi 里 AgentMessage 还可以包含扩展自定义条目，在调用 LLM 前用 convertToLlm 过滤。 */
export type AgentMessage = Message;

export function createSystemMessage(
  content: string,
  extra?: { tools?: string[]; toolsAdded?: string[]; toolsRemoved?: string[] },
): SystemMessage {
  return { role: 'system', content, timestamp: Date.now(), ...(extra ?? {}) };
}

export function createUserMessage(text: string): UserMessage {
  return { role: 'user', content: text, timestamp: Date.now() };
}

export function createAssistantMessage(
  content: AssistantContent[],
  options?: { stopReason?: StopReason; usage?: Partial<Usage>; errorMessage?: string },
): AssistantMessage {
  const usage: Usage = { ...EMPTY_USAGE, ...(options?.usage ?? {}) };
  usage.totalTokens = usage.totalTokens || usage.input + usage.output + usage.cacheRead + usage.cacheWrite;
  return {
    role: 'assistant',
    content,
    stopReason: options?.stopReason ?? 'stop',
    usage,
    timestamp: Date.now(),
    ...(options?.errorMessage ? { errorMessage: options.errorMessage } : {}),
  };
}

export function createToolResultMessage(
  toolCallId: string,
  toolName: string,
  content: TextContent[],
  options?: { isError?: boolean; terminate?: boolean; durationMs?: number },
): ToolResultMessage {
  return {
    role: 'toolResult',
    toolCallId,
    toolName,
    content,
    isError: options?.isError ?? false,
    ...(options?.terminate !== undefined ? { terminate: options.terminate } : {}),
    ...(options?.durationMs !== undefined ? { durationMs: options.durationMs } : {}),
    timestamp: Date.now(),
  };
}

/** 取出 assistant 消息里的纯文本部分（不含工具调用与思考）。 */
export function getAssistantText(message: AssistantMessage): string {
  return message.content
    .filter((c): c is TextContent => c.type === 'text')
    .map((c) => c.text)
    .join('');
}

/** 取出 assistant 消息里的全部工具调用块。 */
export function getToolCalls(message: AssistantMessage): ToolCallContent[] {
  return message.content.filter((c): c is ToolCallContent => c.type === 'toolCall');
}

/** 取出消息的文本内容（user 为字符串，其他角色拼接 text 块）。 */
export function getMessageText(message: AgentMessage): string {
  if (message.role === 'user') return message.content;
  if (message.role === 'system') return message.content;
  if (message.role === 'assistant') return getAssistantText(message);
  return message.content.map((c) => c.text).join('\n');
}
```

四类消息的职责不同：`SystemMessage` 放身份、规则与当前可见工具声明；`UserMessage` 放用户输入与压缩摘要；`AssistantMessage` 的 `content` 是数组，所以一条消息可以同时包含思考、文本与多个工具调用；`ToolResultMessage` 用 `toolCallId` 与对应调用配对，并带 `isError` 与 `terminate`。

`createAssistantMessage` 里的一个细节值得注意：`usage.totalTokens` 缺省时由输入、输出、缓存读写相加得到。真实 PI 更信任供应商返回的 Usage，而教学工程还会在压缩模块里估算尚未返回 Usage 的上下文大小。`getAssistantText` 只拼接 text 块，忽略 thinking 与 toolCall；`getToolCalls` 只取 toolCall 块；`getMessageText` 统一提取四种角色的可读文本，日志、测试与压缩模块都依赖它。

### 5.2 流式事件如何变成完整消息

`llm.ts` 中每种事件都带 `partial`（当前快照）与增量。循环每收到一次 `text_delta` 就更新 partial 并广播 `message_update` 事件给订阅者；收到 `toolcall_end` 时把一个完整工具调用块追加进 content。最终 `done` 事件给出带 stopReason 与 usage 的最终消息。订阅者看到的文本是增量的，消息数组里的 assistant 消息才是权威版本。

### 动手验证

运行 `npm run demo:01`，数一数事件流里 `message_start`、`message_update`、`message_end` 各出现几次，并与最终消息角色序列对照。

### 自测题

1. 为什么 assistant 的 content 要设计成数组？

2. 工具结果如何与工具调用配对？

3. `getAssistantText` 与 `getMessageText` 有什么区别？

### 自测题答案

1. 一条 assistant 消息可能同时包含思考、文本与多个工具调用，用 type 字段区分。

2. 通过 toolCallId：assistant 的 toolCall 块带 id，toolResult 消息带同一个 toolCallId。

3. getAssistantText 只取 assistant 的 text 块；getMessageText 支持 system、user、assistant、toolResult 四种角色。

## 第6章　压缩（Compaction）

### 本章目标与前置

本章目标：理解何时触发压缩、如何选择保留区、如何生成并保存摘要，以及真实 PI 的压缩条目与分支摘要。前置：第5章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 压缩预留（reserveTokens） | 给模型输出保留的 token 空间，默认 16384 |
| 触发条件 | 上下文 token 严格大于 contextWindow 减 reserveTokens |
| 检查点摘要 | 用结构化小节保存目标、已完成、决定与下一步的摘要 |
| 保留区 | 压缩后最近若干轮消息，对齐到 user 边界 |

### 6.1 压缩模块源码讲解

```
// ── src/mini_pi/compaction.ts（全文 159 行）
/**
 * 上下文压缩（对照 pi coding-agent 的 core/compaction/compaction.ts 与 session 中的压缩条目）。
 *
 * 真实 PI 在宿主层判断上下文是否超过“窗口 - 预留”，超过时调用模型把较早消息总结成
 * 结构化检查点，再把摘要与最近消息一起作为后续请求的上下文。本文件保留同样的语义：
 *   1. estimateContextTokens：粗略估算消息 token；
 *   2. shouldCompact：contextTokens > contextWindow - reserveTokens 时触发；
 *   3. compactMessages：调用传入的 streamFn 生成摘要，返回替换后的消息列表。
 * 与真实 PI 的差异：摘要以一条 user 消息保存在消息列表中，教学工程暂不写入会话文件。
 */

import {
  createUserMessage,
  getMessageText,
  type AgentMessage,
  type Message,
} from './messages.ts';
import type { Model, StreamFn } from './llm.ts';

export interface CompactionSettings {
  /** 给模型输出保留的 token 空间，默认 16384，与真实 PI 一致。 */
  reserveTokens: number;
  /** 压缩后至少保留的最近消息条数（按轮边界对齐）。 */
  keepRecentMessages: number;
}

export const DEFAULT_COMPACTION_SETTINGS: CompactionSettings = {
  reserveTokens: 16384,
  keepRecentMessages: 4,
};

export const SUMMARIZATION_PROMPT = `你正在为一段长对话生成上下文检查点摘要，供另一个模型继续完成任务。请按以下小节输出，保持简洁，保留精确的文件路径、函数名与报错信息：
## 目标
## 已完成
## 关键决定
## 待办与下一步`;

/** 粗略 token 估算：CJK 字符按 1 token，ASCII 按 4 字符 1 token。真实 PI 优先用模型返回的 Usage。 */
export function estimateTokens(text: string): number {
  let total = 0;
  for (const ch of text) {
    total += ch.charCodeAt(0) > 255 ? 1 : 0.25;
  }
  return Math.ceil(total);
}

export function estimateMessageTokens(message: AgentMessage): number {
  if (message.role === 'user' || message.role === 'system') {
    return estimateTokens(message.content) + 4;
  }
  if (message.role === 'assistant') {
    let total = 4;
    for (const block of message.content) {
      if (block.type === 'text') total += estimateTokens(block.text);
      else if (block.type === 'thinking') total += estimateTokens(block.thinking);
      else total += estimateTokens(JSON.stringify(block.arguments)) + estimateTokens(block.name);
    }
    return total;
  }
  return estimateTokens(message.content.map((c) => c.text).join('\n')) + 4;
}

export function estimateContextTokens(messages: readonly AgentMessage[]): number {
  let total = 0;
  for (const message of messages) total += estimateMessageTokens(message);
  return total;
}

export function shouldCompact(
  contextTokens: number,
  contextWindow: number,
  settings: CompactionSettings = DEFAULT_COMPACTION_SETTINGS,
): boolean {
  return contextTokens > contextWindow - settings.reserveTokens;
}

/** 找到保留区起始下标：从末尾往前留 keepRecentMessages 条，并对齐到 user 消息边界。 */
export function findCutPoint(messages: readonly AgentMessage[], keepRecentMessages: number): number {
  let remaining = keepRecentMessages;
  let cut = messages.length;
  for (let i = messages.length - 1; i >= 0 && remaining > 0; i--) {
    if (messages[i].role !== 'system') {
      remaining--;
      cut = i;
    }
  }
  while (cut < messages.length && messages[cut].role !== 'user') cut++;
  return cut;
}

export function formatTranscript(messages: readonly AgentMessage[]): string {
  return messages
    .filter((m) => m.role !== 'system')
    .map((m) => `[${m.role}] ${getMessageText(m)}`)
    .join('\n');
}

export interface CompactionResult {
  compacted: boolean;
  reason: 'compacted' | 'below_threshold' | 'summary_failed';
  tokensBefore: number;
  tokensAfter: number;
  summary?: string;
  messages: AgentMessage[];
}

export interface CompactOptions {
  messages: readonly AgentMessage[];
  model: Model;
  streamFn: StreamFn;
  settings?: Partial<CompactionSettings>;
  signal?: AbortSignal;
}

/**
 * 压缩消息列表。低于阈值时原样返回；摘要失败时也原样返回（不丢历史），由调用方决定重试或报错。
 */
export async function compactMessages(options: CompactOptions): Promise<CompactionResult> {
  const settings: CompactionSettings = { ...DEFAULT_COMPACTION_SETTINGS, ...(options.settings ?? {}) };
  const { messages, model, streamFn, signal } = options;
  const tokensBefore = estimateContextTokens(messages);
  if (!shouldCompact(tokensBefore, model.contextWindow, settings)) {
    return { compacted: false, reason: 'below_threshold', tokensBefore, tokensAfter: tokensBefore, messages: [...messages] };
  }

  const cut = findCutPoint(messages, settings.keepRecentMessages);
  const systemMessages = messages.filter((m) => m.role === 'system');
  const older = messages.slice(0, cut).filter((m) => m.role !== 'system');
  const kept = messages.slice(cut);
  if (older.length === 0) {
    return { compacted: false, reason: 'below_threshold', tokensBefore, tokensAfter: tokensBefore, messages: [...messages] };
  }

  const transcript = formatTranscript(older);
  const request: { messages: Message[] } = {
    messages: [createUserMessage(`${SUMMARIZATION_PROMPT}\n\n<conversation>\n${transcript}\n</conversation>`)],
  };
  let summary = '';
  let failed = false;
  for await (const event of streamFn(model, { messages: request.messages, tools: [] }, { signal })) {
    if (event.type === 'text_delta') summary += event.delta;
    else if (event.type === 'error') failed = true;
    else if (event.type === 'done') {
      const text = event.message.content
        .filter((b) => b.type === 'text')
        .map((b) => (b.type === 'text' ? b.text : ''))
        .join('');
      if (text.trim()) summary = text;
    }
  }
  if (failed || summary.trim().length === 0) {
    return { compacted: false, reason: 'summary_failed', tokensBefore, tokensAfter: tokensBefore, messages: [...messages] };
  }

  const summaryMessage = createUserMessage(`[上下文压缩摘要]\n${summary.trim()}`);
  const next: AgentMessage[] = [...systemMessages, summaryMessage, ...kept];
  const tokensAfter = estimateContextTokens(next);
  return { compacted: true, reason: 'compacted', tokensBefore, tokensAfter, summary: summary.trim(), messages: next };
}
```

`estimateTokens` 用粗略规则估算：CJK 字符按 1 token，ASCII 按 4 字符 1 token。真实 PI 优先使用模型返回的 Usage 与 `calculateContextTokens`，估算只在缺少 Usage 时使用。`shouldCompact(contextTokens, contextWindow, settings)` 的语义与真实 PI 一致：`contextTokens > contextWindow - reserveTokens`，默认预留 16384。

`findCutPoint` 从末尾保留 `keepRecentMessages` 条非系统消息，然后把切点向后移动到 user 消息边界，避免把一轮对话从中间切开。`compactMessages` 先判断阈值，低于阈值原样返回；达到阈值时把旧消息格式化成对话记录，连同 `SUMMARIZATION_PROMPT` 一起发给模型，收集摘要文本。摘要失败（error 事件或摘要为空）时不丢历史，返回 `summary_failed`。成功时新消息列表为“系统消息 + 一条带 `[上下文压缩摘要]` 前缀的 user 消息 + 保留的最近消息”，并返回压缩前后的 token 估算。

### 6.2 真实 PI 的压缩实现

真实 PI 的压缩位于 `core/compaction/compaction.ts` 与 `branch-summarization.ts`：压缩结果作为 `CompactionEntry` 写入会话 JSONL，而不是直接改写历史；摘要提示词要求保留精确的文件路径、函数名与报错信息，并支持基于上一版摘要的增量更新；分支摘要用于会话树分叉时的上下文继承。教学工程将其简化为消息列表替换，核心语义不变。

### 动手验证

运行 `npm run demo:10`，观察压缩前后 token 从 182 降到 90，以及摘要请求只携带一条包含旧对话的 user 消息。思考：如果把 `keepRecentMessages` 改成 0 会发生什么？

### 自测题

1. 压缩的触发条件是什么？

2. 摘要失败时为什么不能丢弃历史？

3. 切点为什么要对齐到 user 边界？

### 自测题答案

1. 上下文估算 token 严格大于 contextWindow 减去 reserveTokens。

2. 丢弃历史会让任务上下文永久丢失；失败时保留原消息，由调用方重试或报错。

3. 避免把一轮内的 assistant 工具调用与对应工具结果拆开，保证保留区是完整对话单元。

## 第7章　工具输出与上下文保护

### 本章目标与前置

本章目标：理解工具输出为什么需要截断、截断的两种方向以及如何在工具层保护上下文。前置：第3、5章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 截断头（truncateHead） | 保留输出开头、截掉尾部，适合列表与日志 |
| 截断尾（truncateTail） | 保留输出末尾、截掉开头，适合错误栈与最终结果 |
| 单行截断 | 单行超过阈值的字符被截掉并标注，防止一行占满窗口 |
| 输出累加器 | 把流式输出累积起来，超过字节上限时保留策略指定的一端 |

### 7.1 工具层的截断设计

`default_tools.ts` 的 read 工具限制单行 2000 字符，并支持 offset 与 limit 分页，超过默认 2000 行时返回 `truncated: true` 的分页提示。下面看读取工具的核心片段。

```
// ── src/mini_pi/default_tools.ts（第 26–64 行，文件共 150 行）
const MAX_LINE_CHARS = 2000;
const DEFAULT_READ_LINES = 2000;

export function createDefaultTools(workspace: string): AgentTool[] {
  const readTool: AgentTool<{ path: string; offset?: number; limit?: number }> = {
    name: 'read',
    label: '读取文件',
    description:
      '读取文件内容。文本按行返回，单行超过 2000 字符会被截断；可用 offset（起始行，从 0 开始）与 limit（最多行数，默认 2000）分页读取大文件。图片以附件形式返回。',
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '相对工作区的文件路径' },
        offset: { type: 'integer', description: '起始行号（0 开始）' },
        limit: { type: 'integer', description: '最多读取行数，默认 2000' },
      },
      required: ['path'],
    },
    executionMode: 'parallel',
    async execute(_toolCallId, args, signal) {
      void signal;
      const abs = resolveInWorkspace(workspace, args.path);
      const stat = await fs.stat(abs);
      if (!stat.isFile()) throw new Error(`不是文件：${args.path}`);
      const raw = await fs.readFile(abs, 'utf8');
      const lines = raw.split(/\r?\n/);
      const offset = args.offset ?? 0;
      const limit = args.limit ?? DEFAULT_READ_LINES;
      const slice = lines
        .slice(offset, offset + limit)
        .map((line) => (line.length > MAX_LINE_CHARS ? `${line.slice(0, MAX_LINE_CHARS)}…[单行超长已截断]` : line));
      return createTextResult(slice.join('\n'), {
        path: args.path,
        totalLines: lines.length,
        returnedLines: slice.length,
        truncated: offset + limit < lines.length,
      }) as AgentToolResult;
    },
  };
```

这段代码做了三件事：第一，调用 `resolveInWorkspace` 拒绝越界路径；第二，按行切片并限制返回行数；第三，对超长单行截断并附加说明。这样一次读取最多占用可控的上下文，模型需要更多内容时再显式分页读取。

### 7.2 真实 PI 的截断实现

真实 PI 在 `core/tools/truncate.ts` 提供 `truncateHead`、`truncateTail` 与 `truncateLine`，并在 bash 工具中使用 `output-accumulator.ts`：命令输出超过上限时，按策略只保留头部或尾部，并在结果里写明原始大小与截断说明。原则是：截断必须让模型知道“内容被截断了、怎么拿剩余部分”，而不是悄悄丢数据。

### 动手验证

运行 `npm run demo:01` 或 `npm run demo:02` 观察长输出工具结果；在 `tests/tools.test.ts` 中查看参数校验与工作区越界的测试，思考如何补一个超长输出测试。

### 自测题

1. 什么时候应该保留尾部而不是头部？

2. 为什么截断后要明确告诉模型被截断了？

3. read 工具如何读取超大文件的后续内容？

### 自测题答案

1. 当关键信息在末尾时，例如报错栈、最终计算结果。

2. 否则模型会把残缺内容当成完整事实，做出错误判断。

3. 通过 offset 与 limit 分页再次调用 read。

## 第8章　成本、限额与提示缓存

### 本章目标与前置

本章目标：理解 token 用量、模型单价、上下文窗口与输出上限如何共同约束 Agent 行为，并了解真实 PI 的成本统计与提示缓存。前置：第2、5、6章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 上下文窗口 | 单次请求允许的最大输入加输出 token 数 |
| 输出上限（maxTokens） | 模型单次回答最多生成的 token 数，触顶时 stopReason 为 length |
| 阶梯成本 | 输入、输出、缓存读写分别计价的费用统计 |
| 提示缓存 | 供应商缓存重复的前缀提示，命中后降低延迟与费用 |

### 8.1 限额如何影响循环

三个限额参数直接决定循环行为：`Model.contextWindow` 用于压缩判断；`Model.maxTokens` 触顶时返回 `stopReason: length`，触发截断保护；`maxTurns` 限制最大轮数。`Usage` 字段包含 input、output、cacheRead、cacheWrite、totalTokens 与 cost，教学工程按输入输出线性计算成本，真实 PI 在 `core/usage-totals.ts` 中按会话汇总，在 `cache-stats.ts` 中统计缓存命中。

### 8.2 提示缓存与稳定前缀

提示缓存要求请求前缀稳定：系统提示、工具声明在会话中尽量不要变动。这就是为什么动态加工具时要走 `declareToolChanges` 追加变更声明，而不是悄悄重排系统提示；也是为什么压缩摘要应追加在历史前部、保留区保持稳定。教学工程没有实现缓存计费，但通过 `Usage.cacheRead` 与 `cacheWrite` 字段预留了统计口径；生产实现应在每次 `done` 事件后累加 usage，并按模型单价计算费用。

### 8.3 成本控制策略

四个可落地手段：默认工具集尽量小以减少工具声明 token；工具输出分级截断；上下文达到阈值即压缩，并合理设置 `reserveTokens`；为任务设置 `maxTurns` 与超时。真实 PI 还通过提示缓存与摘要增量更新减少重复输入。

### 动手验证

运行 `npm run demo:03` 观察 `maxTurns` 与截断保护如何提前结束任务；在 `demos/01_loop.ts` 的剧本里为某次调用加上 `usage`，观察最终消息中的 token 与 cost 字段。

### 自测题

1. 触发截断保护对应哪个 stopReason？

2. 为什么系统提示与工具声明要保持稳定？

3. 列出三种降低上下文成本的手段。

### 自测题答案

1. length。

2. 为了让供应商的提示缓存命中稳定的前缀，同时避免模型对工具集产生困惑。

3. 精简默认工具、截断工具输出、及时压缩历史（以及设置轮数与超时）。

# 第三篇　任务规划与子智能体

## 第9章　PI 的规划取舍

### 本章目标与前置

本章目标：理解 PI 为什么不内置 plan mode、todo 工具与子智能体，以及规划在 Harness 中应该由谁负责。前置：第3、4章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 规划（Planning） | 把目标拆成步骤并在执行过程中维护进度 |
| plan mode | 先只读探索、产出计划、确认后再执行的模式 |
| 内置 vs 扩展 | 写进内核默认能力，还是作为可插拔模块按需加载 |
| 提示驱动 | 通过系统提示要求模型先分析、再执行、再验证 |

### 9.1 PI 的设计选择

真实 PI 的 README 明确写着它跳过 plan mode 与 sub-agents，理由是让内核保持精简，把定制权交给扩展与打包分发的插件。PI 的默认规划能力来自系统提示与工具设计：系统提示要求先理解目标、先读相关文件再修改、完成后做验证；工具集只有 read、write、edit、bash 等基础能力，模型可以自己拆解步骤并通过多次工具调用推进任务。

这种选择的优点是没有额外的状态需要同步：待办清单如果由内核维护，就必须处理压缩时是否保留、子智能体是否继承、会话恢复时如何重建等问题。缺点是长任务的可控性依赖模型本身，复杂项目容易跑偏。因此我们建议：需要强规划约束时，用扩展显式实现，而不是改系统提示碰运气。

### 9.2 规划该管什么

一个完整的任务规划组成至少有三件事：第一，显式的待办状态（任务内容与状态）；第二，执行前的计划闸门（没有计划或当前没有进行中的任务时，拒绝有副作用的工具）；第三，可观测与持久化（待办变更有记录，可查询）。下一章用一个约 90 行的扩展实现这三件事。

### 动手验证

在真实 PI 的 `packages/coding-agent/README.md` 中搜索 plan mode，确认它属于明确不内置的能力；在 `src/mini_pi/` 中搜索 write_todos，确认内核也没有该工具。

### 自测题

1. PI 不内置计划器的两个理由是什么？

2. 规划状态如果放进内核会带来哪些额外复杂度？

3. 规划组成的三项基本职责是什么？

### 自测题答案

1. 保持内核精简、把定制交给扩展与插件生态。

2. 压缩、子智能体继承、会话恢复都需要同步处理待办状态。

3. 待办状态、执行前计划闸门、可观测与持久化。

## 第10章　用扩展实现任务规划

### 本章目标与前置

本章目标：读懂规划扩展 `planning.ts`，掌握注册工具、注册命令、tool_call 拦截与 appendEntry 记录四项扩展能力。前置：第9章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 待办项（TodoItem） | 包含 id、content、status 的规划单元 |
| 计划闸门 | 在 tool_call 事件中拦截 write、edit、bash 的规则 |
| in_progress | 当前正在执行的任务状态，同一时间只允许一项 |
| appendEntry | 扩展把自定义数据写入宿主记录的接口 |

### 10.1 规划扩展源码讲解

```
// ── examples/planning/planning.ts（全文 85 行）
/**
 * 任务规划扩展（教学示例）：把“待办清单）做成可调用工具，并用 tool_call 拦截做计划闸门。
 *
 * 对应 Harness 的任务规划组成。PI 内核本身不内置 plan mode 或 todo 工具，
 * 这里演示一个插件如何补上：模型必须先调用 write_todos 登记待办并把当前项标为 in_progress，
 * 否则 write / edit / bash 这些有副作用的工具会被拦截。
 */

import type { ExtensionAPI } from '../../src/mini_pi/extensions.ts';

type TodoStatus = 'pending' | 'in_progress' | 'completed';

interface TodoItem {
  id: number;
  content: string;
  status: TodoStatus;
}

const SIDE_EFFECT_TOOLS = new Set(['write', 'edit', 'bash']);
const STATUSES: readonly TodoStatus[] = ['pending', 'in_progress', 'completed'];

function formatTodos(todos: readonly TodoItem[]): string {
  if (todos.length === 0) return '(暂无待办)';
  return todos.map((t) => `[${t.status === 'completed' ? 'x' : t.status === 'in_progress' ? '>' : ' '}] #${t.id} ${t.content}`).join('\n');
}

export default function planningExtension(pi: ExtensionAPI): void {
  const todos: TodoItem[] = [];

  pi.registerTool({
    name: 'write_todos',
    label: '更新待办清单',
    description:
      '写入或更新任务待办清单。每次传入完整列表，每项包含 content 与 status（pending、in_progress、completed）；同一时间最多一项处于 in_progress。执行写文件或命令前必须先在待办中有一项 in_progress。',
    parameters: {
      type: 'object',
      properties: {
        todos: {
          type: 'array',
          description: '完整待办列表',
          items: {
            type: 'object',
            properties: {
              content: { type: 'string' },
              status: { type: 'string', enum: [...STATUSES] },
            },
            required: ['content', 'status'],
          },
        },
      },
      required: ['todos'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args: { todos: Array<{ content: string; status: TodoStatus }> }) {
      const list = Array.isArray(args.todos) ? args.todos : [];
      const inProgress = list.filter((t) => t.status === 'in_progress').length;
      if (inProgress > 1) {
        return { content: [{ type: 'text', text: '待办清单不合法：同一时间只允许一项 in_progress' }], isError: true };
      }
      todos.length = 0;
      let id = 1;
      for (const item of list) {
        if (!item || typeof item.content !== 'string' || !STATUSES.includes(item.status)) continue;
        todos.push({ id: id++, content: item.content, status: item.status });
      }
      pi.appendEntry('todos', todos.map((t) => ({ ...t })));
      return { content: [{ type: 'text', text: `已更新待办清单（${todos.length} 项）：\n${formatTodos(todos)}` }] };
    },
  });

  pi.registerCommand('todos', {
    description: '查看当前待办清单',
    handler: () => formatTodos(todos),
  });

  pi.on('tool_call', (event: { toolCall: { name: string } }) => {
    if (!SIDE_EFFECT_TOOLS.has(event.toolCall.name)) return undefined;
    const current = todos.find((t) => t.status === 'in_progress');
    if (current) return undefined;
    return {
      block: true,
      reason: '计划闸门：执行写文件或命令前，请先调用 write_todos 登记待办并把当前项标记为 in_progress',
    };
  });
}
```

扩展主体维护一个内存数组 `todos`。`registerTool` 注册了 `write_todos` 工具：模型每次传入完整待办列表，扩展校验同一时间最多一项 `in_progress`，更新数组并用 `appendEntry('todos', ...)` 留下记录。参数 schema 中 `status` 用 enum 限定三个取值，Agent Loop 的参数校验会自动拒绝非法值。

`registerCommand('todos', ...)` 注册斜杠命令，用户输入 `/todos` 时不经过模型直接返回格式化清单。`on('tool_call', handler)` 是核心：当模型准备调用 `write`、`edit` 或 `bash` 时，扩展检查是否存在 `in_progress` 的待办；没有就返回 `{ block: true, reason }`，Agent 会跳过工具执行并生成 isError 结果回灌给模型，模型看到原因后通常会先调用 `write_todos`。

### 10.2 运行流程拆解

demo 13 的剧本是四步：先调用 `write` 被闸门拦截；再调用 `write_todos` 登记“写入 notes.txt”并标为进行中；第三次调用 `write` 放行并真正写入文件；最后输出完成说明。整个过程模型被调用了 4 次，工具结果 3 条，`/todos` 输出 `[>] #1 写入 notes.txt`，`appendEntry` 记录 1 条。这证明了扩展不需要修改内核任何代码，就能把规划约束加进循环。

### 动手验证

运行 `npm run demo:13`；再修改剧本，让模型跳过 `write_todos` 直接调用 `edit`，确认同样被拦截。思考如何在任务完成后自动把待办标记为 completed。

### 自测题

1. 计划闸门是通过哪个事件实现的？

2. 被拦截的工具调用会以什么形式回到模型？

3. `appendEntry` 在规划中起什么作用？

### 自测题答案

1. tool_call 事件，返回 block 与 reason。

2. 作为 isError 为 true 的 toolResult 消息回灌给模型，原因写在内容里。

3. 记录每次待办更新，供审计、回放或会话恢复使用。

## 第11章　子智能体与任务委派

### 本章目标与前置

本章目标：理解子智能体要解决的问题、委派协议的要素，以及如何在 PI 与教学工程中用扩展实现最小 task 工具，并与 Deep Agents 的子智能体中间件对照。前置：第3、10章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 子智能体（Subagent） | 拥有独立上下文与工具集、被主 Agent 调用并返回结果的下级 Agent |
| 上下文隔离 | 子 Agent 只看到任务描述，不继承主会话全部历史 |
| task 工具 | 主模型用来发起委派的工具，输入是子任务描述 |
| fork 上下文 | 把父会话消息复制给子 Agent，适合需要完整背景的任务 |

### 11.1 为什么需要委派

主 Agent 的上下文是有限资源。把“调研某个模块”或“独立审查一段代码”交给子 Agent，可以做到三件事：第一，子任务过程中的大量检索和工具输出留在子 Agent 上下文里，只把结论返回主 Agent；第二，子任务可以用更专门的系统提示与工具集；第三，多个互不依赖的子任务可以并行执行。代价是增加协调成本与追踪难度。

PI 内核不内置子智能体，但用扩展很容易实现最小版本。思路是注册一个名为 `task` 的工具，工具参数包含 `description` 与可选 `agent` 类型；工具执行时创建一个新的 `Agent` 实例，使用与主 Agent 相同的 `streamFn`（真实场景可换成更便宜的模型），系统提示换成子任务专用提示，不传主会话消息，然后 `await subAgent.prompt(description)`，最后把 `getLastAssistantText()` 作为工具结果返回。子 Agent 的工具调用与事件不广播给主会话订阅者，只把最终文本交回，这就是上下文隔离。

```
// 最小 task 工具示意：在扩展中注册
pi.registerTool({
  name: 'task',
  description: '把独立子任务委派给子智能体，返回其最终结论',
  parameters: { type: 'object', properties: { description: { type: 'string' }, agent: { type: 'string' } }, required: ['description'] },
  async execute(_id, args) {
    const child = new Agent({ streamFn, systemPrompt: '你是专项子智能体，只做被分派的任务并给出结论。', tools: readOnlyTools });
    const result = await child.prompt(args.description);
    return { content: [{ type: 'text', text: child.getLastAssistantText() ?? result.status }] };
  },
});
```

真实工程还需要考虑：深度限制（防止子 Agent 再无限委派）、超时与中断传播、并行上限、父级追踪标识、结果大小截断、以及子 Agent 是否能写文件。Deep Agents 把这些做成了 `SubAgentMiddleware`：声明式 `SubAgent` 或编译好的 `CompiledSubAgent`，通过 `task` 工具调用，支持 fork 上下文、独立中间件栈与结构化输出。PI 路线则是显式暴露在扩展里，由实现者决定边界。

### 动手验证

按上面的示意在 `examples/planning/` 新增一个扩展并加载，用 MockLLM 剧本让主 Agent 调用 `task`，观察子 Agent 的模型调用是否出现在同一个 MockLLM 调用计数中，并确认主会话消息只增加一条 toolResult。

### 自测题

1. 子智能体能带来哪三个好处？

2. 上下文隔离在最小实现里如何体现？

3. 生产实现需要考虑哪三个额外问题？

### 自测题答案

1. 隔离上下文、专用提示与工具、并行分派。

2. 子 Agent 使用新的消息列表，只接收任务描述，工具结果只把最终文本返回主 Agent。

3. 委派深度限制、超时与中断传播、并行上限与结果截断（或追踪标识）。

# 第四篇　记忆管理

## 第12章　项目记忆

### 本章目标与前置

本章目标：理解 PI 如何从工作目录向上加载 `AGENTS.md` 等项目约定，掌握候选顺序、覆盖规则、去重与注入系统提示的方式。前置：第4章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 项目记忆 | 放在文件里的项目约定，例如编码规范、目录说明、输出格式 |
| 祖先目录扫描 | 从当前目录一路向上到根目录逐层寻找约定文件 |
| 覆盖优先 | 同一目录存在 override 文件时忽略普通文件 |
| worktree 去重 | 同一个真实文件通过不同路径被看到时只加载一次 |

### 12.1 真实 PI 的项目记忆

真实 PI 的 `core/resource-loader.ts` 中 `loadContextFileFromDir` 按固定候选顺序检查：`AGENTS.override.md`、`AGENTS.md`、`AGENTS.MD`、`CLAUDE.md`、`CLAUDE.MD`，每个目录取第一个命中的文件；随后沿父目录向上收集并渲染进系统提示。源码还专门处理了 git worktree：同一逻辑仓库的嵌套 worktree 会看到两份相同的 AGENTS.md，加载时用真实路径比较去重，避免重复注入。

### 12.2 教学工程的项目记忆源码

```
// ── src/mini_pi/memory.ts（全文 88 行）
/**
 * 项目记忆加载（对照 pi coding-agent 的 core/resource-loader.ts 中 loadContextFileFromDir）。
 *
 * 真实 PI 会从当前工作目录一路向父目录扫描，每个目录按顺序寻找
 * AGENTS.override.md、AGENTS.md、CLAUDE.md 等文件，取第一个命中的作为项目约定注入系统提示。
 * 本文件实现同样的规则，并额外做两件事：按真实路径去重（同一文件被多个逻辑路径看到只算一次）、
 * 以“根目录在前、当前目录在后”的顺序拼装，越靠近工作目录的约定越靠后、权重越高。
 */

import * as fs from 'node:fs/promises';
import * as path from 'node:path';

export const CONTEXT_FILE_CANDIDATES = [
  'AGENTS.override.md',
  'AGENTS.md',
  'AGENTS.MD',
  'CLAUDE.md',
  'CLAUDE.MD',
] as const;

export interface ContextFile {
  path: string;
  /** 相对加载起点 cwd 的展示路径（用于日志与去重）。 */
  displayPath: string;
  content: string;
}

export interface LoadMemoryOptions {
  /** 最多向上扫描多少层目录，默认 32，避免异常路径下无限循环。 */
  maxDepth?: number;
}

async function findContextFileInDir(dir: string): Promise<string | null> {
  for (const candidate of CONTEXT_FILE_CANDIDATES) {
    const filePath = path.join(dir, candidate);
    try {
      const stat = await fs.stat(filePath);
      if (stat.isFile()) return filePath;
    } catch {
      // 文件不存在或不可访问：继续尝试下一个候选
    }
  }
  return null;
}

/** 从 cwd 向上扫描，返回根目录在前、cwd 在后的项目约定文件列表。 */
export async function loadProjectMemory(cwd: string, options: LoadMemoryOptions = {}): Promise<ContextFile[]> {
  const start = path.resolve(cwd);
  const maxDepth = options.maxDepth ?? 32;
  const seen = new Set<string>();
  const found: ContextFile[] = [];

  let dir = start;
  for (let depth = 0; depth < maxDepth; depth++) {
    const filePath = await findContextFileInDir(dir);
    if (filePath) {
      let real = filePath;
      try {
        real = await fs.realpath(filePath);
      } catch {
        // 保留原始路径
      }
      if (!seen.has(real)) {
        seen.add(real);
        const content = (await fs.readFile(filePath, 'utf8')).replace(/^\uFEFF/, '');
        found.push({ path: filePath, displayPath: path.relative(start, filePath).split(path.sep).join('/') || path.basename(filePath), content });
      }
    }
    const parent = path.dirname(dir);
    if (parent === dir) break;
    dir = parent;
  }
  return found.reverse();
}

export const MEMORY_SECTION_HEADER = '## 项目约定（从 AGENTS.md 等文件自动加载）';

export function renderProjectMemory(files: readonly ContextFile[]): string {
  if (files.length === 0) return '';
  const parts = files.map((file) => `### ${file.displayPath}\n${file.content.trim()}`);
  return `${MEMORY_SECTION_HEADER}\n\n${parts.join('\n\n')}`;
}

/** 把项目约定追加到基础系统提示后面；没有约定文件时原样返回。 */
export function buildSystemPromptWithMemory(basePrompt: string, files: readonly ContextFile[]): string {
  const section = renderProjectMemory(files);
  return section ? `${basePrompt.trim()}\n\n${section}` : basePrompt;
}
```

`loadProjectMemory` 从 `path.resolve(cwd)` 开始向上扫描，最多 32 层。每个目录调用 `findContextFileInDir` 按候选顺序找第一个普通文件；找到后用 `realpath` 去重并读取内容，去掉 BOM，记录 `displayPath`（相对起始 cwd 的路径，用于日志展示）。循环结束后 `found.reverse()`，得到“根目录在前、当前目录在后”的顺序，越靠近工作目录的约定越靠后、权重越高。

`renderProjectMemory` 在没有文件时返回空字符串；有文件时输出总标题与每个文件的 `### 路径` 小节。`buildSystemPromptWithMemory` 把这段内容追加到基础系统提示末尾，没有约定时原样返回。这样实现的优点是模型每次请求都能看到稳定前缀，有利于提示缓存。

### 12.3 示例工作区

```
# ── examples/memory-workspace/AGENTS.md（全文 4 行）
# 记忆工作区约定

- 所有金额统一以人民币元为单位，保留两位小数。
- 回答涉及文件路径时使用相对工作区的路径。
# ── examples/memory-workspace/apps/service/AGENTS.override.md（全文 4 行）
# service 子项目覆盖约定

- 本目录的输出报告一律使用 Markdown 表格。
- 覆盖根目录约定：日志中不要输出完整客户名称，只保留脱敏编号。
```

`examples/memory-workspace` 的目录结构用于验证规则：根目录有 `AGENTS.md`，`apps/service` 同时有 `AGENTS.override.md` 与被忽略的 `AGENTS.md`。从 `apps/service` 加载时，结果只包含 `../../AGENTS.md` 与 `AGENTS.override.md` 两个文件，第三个文件不会出现。

### 动手验证

运行 `npm run demo:11`，确认发现 2 个约定文件、系统提示包含 Markdown 表格约定、未加载被覆盖的 AGENTS.md，并且模型请求的 system 消息包含“人民币元”。

### 自测题

1. 同一目录同时存在 AGENTS.md 与 AGENTS.override.md 时加载哪个？

2. 为什么要按真实路径去重？

3. 加载结果为什么按根目录在前排序？

### 自测题答案

1. 加载 AGENTS.override.md。

2. 避免嵌套 worktree 或符号链接导致同一个文件被重复注入。

3. 让更靠近工作目录的约定排在后面，表达“基础约定在前、局部补充在后”的层次。

## 第13章　会话记忆

### 本章目标与前置

本章目标：理解真实 PI 的会话记忆数据结构与恢复语义，明确教学工程的边界。前置：第5、12章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 会话 JSONL | 每行一条 JSON 的会话文件，记录消息与状态变更 |
| 会话树 | 通过 parentId 关联的条目结构，支持分叉与切换分支 |
| CompactionEntry | 记录一次压缩摘要的条目，使历史可回放 |
| 分支摘要 | 会话从某一节点分叉时，为新分支生成继承上下文的摘要 |

### 13.1 真实 PI 的 SessionManager

真实 PI 的 `core/session-manager.ts` 有 2066 行，当前会话格式版本为 3。文件由头部与若干条目组成，条目类型包括：消息条目、思考级别变更、模型变更、用量、压缩、分支摘要、自定义条目、标签、会话信息、自定义消息、上下文编辑等。每个条目带 id 与 parentId，因此会话不是简单列表而是一棵树：用户可以回到早期节点分叉、切换分支、导出子集。打开会话时按树结构投影出当前分支的消息列表，压缩条目告诉加载器“此前历史已经总结为这段摘要”，从而恢复出等价上下文。

这种设计把“消息历史”和“状态变更”统一成可回放的事件日志：模型切换、压缩、标签都是日志里的事件，而不是藏在内存里的可变字段。断线恢复、会话分享与导出都依赖这份日志。

### 13.2 教学工程的会话记忆

教学工程把会话保存在 `Agent.state.messages` 内存数组中，不写磁盘；RPC 层的 `get_state` 返回消息数量与摘要信息。这样做的原因是把重点放在 Loop 与协议上，避免文件格式干扰主线。需要持久化时，最小做法是每条新消息追加写入一个 JSONL 文件，恢复时逐行读取并过滤出 system、user、assistant、toolResult；压缩时把摘要作为一条 user 消息写入，并记录一个压缩标记，加载时按顺序回放即可得到等价上下文。

### 动手验证

运行 `npm run demo:07`，观察 `get_state` 返回的 messageCount 从 1 增加到 3；思考如果要支持恢复，需要把哪些字段序列化到磁盘（提示：消息内容、时间戳、工具结果与摘要）。

### 自测题

1. 会话树与普通消息数组相比多解决了什么问题？

2. 压缩条目在恢复会话时起什么作用？

3. 教学工程为什么暂不做磁盘持久化？

### 自测题答案

1. 支持从任意节点分叉、切换分支与导出子集。

2. 告诉加载器旧历史已被摘要替代，恢复时把摘要消息放回上下文而不是重新加载全部旧消息。

3. 聚焦 Loop 与协议主线，避免会话文件格式干扰；持久化作为扩展练习。

## 第14章　记忆边界与长期记忆扩展

### 本章目标与前置

本章目标：分清 Memory、Skill、Session 三者的分工，并掌握用扩展实现最小长期记忆的方法。前置：第10、12、13章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 项目记忆 | 对当前项目长期有效的约定与事实，放 AGENTS.md |
| 技能（Skill） | 可复用的方法与步骤，放 SKILL.md，按需读取 |
| 会话记忆 | 当前任务上下文，放消息列表或会话文件 |
| 长期记忆 | 跨会话保留的用户偏好或历史事实，需要额外存储 |

### 14.1 三者边界

判断一条信息该放哪里，问三个问题：它是一次性的任务上下文吗？是的话留在会话消息里；它是可复用的做事方法或检查清单吗？是的话写成 Skill；它是对这个项目或用户长期成立的事实与偏好（例如目录约定、输出格式、禁改文件）吗？是的话写进项目记忆或长期记忆。常见错误是把“审查代码的步骤”写进 AGENTS.md，导致每次请求都注入大量步骤文本；正确做法是 Skill 只在需要时加载全文。

### 14.2 用扩展实现最小长期记忆

PI 没有内置向量记忆，但扩展可以用文件或宿主存储实现最小长期记忆。下面示意思路：在扩展加载时读取用户主目录下的 `memory.json`，把其中的偏好条目注入系统提示；注册 `remember` 工具让模型显式写入新事实，并通过 `appendEntry` 记录变更。

```
// 长期记忆扩展示意
const storePath = path.join(ctx.cwd, '.pi-memory.json');
pi.registerTool({
  name: 'remember',
  description: '记录一条跨会话有效的长期事实',
  parameters: { type: 'object', properties: { fact: { type: 'string' } }, required: ['fact'] },
  async execute(_id, args) {
    const facts: string[] = await loadFacts(storePath);
    facts.push(args.fact);
    await saveFacts(storePath, facts);
    pi.appendEntry('memory_update', { fact: args.fact });
    return { content: [{ type: 'text', text: `已记住：${args.fact}` }] };
  },
});
```

生产环境还要考虑：写入需不需要人工确认、事实冲突如何更新而不是无限追加、敏感信息如何过滤、记忆检索是全文匹配还是向量检索。原则是先有清晰的结构化字段（事实、来源、时间、作用域），再考虑检索技术。

### 动手验证

在临时目录实现上面的最小扩展，用 MockLLM 剧本调用 `remember`，确认 `.pi-memory.json` 写入成功、`appendEntry` 记录存在；再思考如何把加载到的事实放到系统提示而不是工具里。

### 自测题

1. 审查代码的步骤应该放 AGENTS.md 还是 Skill？

2. 长期记忆写入为什么需要结构化字段？

3. 说出长期记忆的三个生产注意事项。

### 自测题答案

1. 放 Skill，按需加载，避免每次请求都注入步骤全文。

2. 为了支持冲突更新、来源追踪、时间排序与按作用域检索。

3. 写入确认、冲突更新与去重、敏感信息过滤（以及检索策略）。

# 第五篇　Tool 管理与加载、MCP

## 第15章　内置工具与加载

### 本章目标与前置

本章目标：掌握工具的声明结构与默认四个工具的源码实现，理解工作区边界、串行执行与截断策略。前置：第3、7章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 工具声明 | 给模型看的 name、description 与 parameters 三要素 |
| 工作区（workspace） | 文件类工具允许访问的根目录 |
| 文件变更队列 | 同一文件的并发修改串行化，避免互相覆盖 |
| 工具工厂 | createXxxTool 返回工具对象的函数，便于注入不同环境 |

### 15.1 默认工具源码讲解

```
// ── src/mini_pi/default_tools.ts（全文 150 行）
/**
 * PI 的四个默认工具：read / write / edit / bash（对照 pi-coding-agent 的默认工具集）。
 *
 * 真实 PI 默认只带四个工具，其余（grep/find/ls 等）按需启用。工具越少，
 * 系统提示与工具声明的 token 开销越小，模型选择也越稳定。
 *
 * 安全边界：所有文件类工具都被限制在 workspace 目录内，越界路径直接拒绝。
 */

import { exec } from 'node:child_process';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { createErrorToolResult, createTextResult, type AgentTool, type AgentToolResult } from './tools.ts';

/** 把相对路径解析到 workspace 内，并拒绝任何越界（.. 或绝对路径跳出）。 */
export function resolveInWorkspace(workspace: string, inputPath: string): string {
  const root = path.resolve(workspace);
  const abs = path.resolve(root, inputPath);
  const rel = path.relative(root, abs);
  if (rel.startsWith('..') || path.isAbsolute(rel)) {
    throw new Error(`路径越界：${inputPath} 不在工作区 ${root} 内`);
  }
  return abs;
}

const MAX_LINE_CHARS = 2000;
const DEFAULT_READ_LINES = 2000;

export function createDefaultTools(workspace: string): AgentTool[] {
  const readTool: AgentTool<{ path: string; offset?: number; limit?: number }> = {
    name: 'read',
    label: '读取文件',
    description:
      '读取文件内容。文本按行返回，单行超过 2000 字符会被截断；可用 offset（起始行，从 0 开始）与 limit（最多行数，默认 2000）分页读取大文件。图片以附件形式返回。',
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '相对工作区的文件路径' },
        offset: { type: 'integer', description: '起始行号（0 开始）' },
        limit: { type: 'integer', description: '最多读取行数，默认 2000' },
      },
      required: ['path'],
    },
    executionMode: 'parallel',
    async execute(_toolCallId, args, signal) {
      void signal;
      const abs = resolveInWorkspace(workspace, args.path);
      const stat = await fs.stat(abs);
      if (!stat.isFile()) throw new Error(`不是文件：${args.path}`);
      const raw = await fs.readFile(abs, 'utf8');
      const lines = raw.split(/\r?\n/);
      const offset = args.offset ?? 0;
      const limit = args.limit ?? DEFAULT_READ_LINES;
      const slice = lines
        .slice(offset, offset + limit)
        .map((line) => (line.length > MAX_LINE_CHARS ? `${line.slice(0, MAX_LINE_CHARS)}…[单行超长已截断]` : line));
      return createTextResult(slice.join('\n'), {
        path: args.path,
        totalLines: lines.length,
        returnedLines: slice.length,
        truncated: offset + limit < lines.length,
      }) as AgentToolResult;
    },
  };

  const writeTool: AgentTool<{ path: string; content: string }> = {
    name: 'write',
    label: '写入文件',
    description: '写入或覆盖文件。父目录不存在时会自动创建。',
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '相对工作区的文件路径' },
        content: { type: 'string', description: '要写入的完整内容' },
      },
      required: ['path', 'content'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args) {
      const abs = resolveInWorkspace(workspace, args.path);
      await fs.mkdir(path.dirname(abs), { recursive: true });
      await fs.writeFile(abs, args.content, 'utf8');
      return createTextResult(`已写入 ${args.path}（${Buffer.byteLength(args.content, 'utf8')} 字节）`, {
        path: args.path,
        bytes: Buffer.byteLength(args.content, 'utf8'),
      }) as AgentToolResult;
    },
  };

  const editTool: AgentTool<{ path: string; oldText: string; newText: string }> = {
    name: 'edit',
    label: '精确替换',
    description:
      '在文件中精确替换一段文本。oldText 必须与文件内容逐字符匹配（含空白），且只能出现一次：找不到或出现多次都会失败。',
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '相对工作区的文件路径' },
        oldText: { type: 'string', description: '要被替换的原文，必须唯一匹配' },
        newText: { type: 'string', description: '替换后的新文本' },
      },
      required: ['path', 'oldText', 'newText'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args) {
      const abs = resolveInWorkspace(workspace, args.path);
      const raw = await fs.readFile(abs, 'utf8');
      const count = raw.split(args.oldText).length - 1;
      if (count === 0) throw new Error('未找到要替换的文本（oldText 必须逐字符匹配，包括空白）');
      if (count > 1) throw new Error(`要替换的文本出现了 ${count} 次，edit 要求唯一匹配，请提供更长的上下文`);
      await fs.writeFile(abs, raw.replace(args.oldText, args.newText), 'utf8');
      return createTextResult(`已在 ${args.path} 中替换 1 处`, { path: args.path, replaced: 1 }) as AgentToolResult;
    },
  };

  const bashTool: AgentTool<{ command: string; timeout?: number }> = {
    name: 'bash',
    label: '执行命令',
    description: '执行一条 shell 命令并返回 stdout / stderr。可用 timeout（毫秒，默认 30000）限制最长执行时间。',
    parameters: {
      type: 'object',
      properties: {
        command: { type: 'string', description: '要执行的命令' },
        timeout: { type: 'integer', description: '超时毫秒数，默认 30000' },
      },
      required: ['command'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args) {
      const timeout = args.timeout ?? 30000;
      return await new Promise<AgentToolResult>((resolve) => {
        exec(
          args.command,
          { cwd: workspace, timeout, maxBuffer: 1024 * 1024, windowsHide: true },
          (err, stdout, stderr) => {
            if (err) {
              const detail = `${stderr || err.message}`.trim();
              resolve(createErrorToolResult(`命令执行失败：${detail}`));
              return;
            }
            const text = [stdout.trim(), stderr.trim() ? `[stderr]\n${stderr.trim()}` : ''].filter(Boolean).join('\n');
            resolve(createTextResult(text || '(无输出)', { timeout }));
          },
        );
      });
    },
  };

  return [readTool, writeTool, editTool, bashTool];
}
```

默认只提供四个工具：read、write、edit、bash。真实 PI 还提供 grep、find、ls 等工具，但默认工具集刻意保持精简，减少工具声明 token 与选择难度。四个工具都有 `parameters` 的 JSON Schema 声明，`execute` 的签名统一为 `(toolCallId, args, signal, onUpdate)`。read、write、edit 是 parallel 模式，bash 是 sequential，因为命令执行可能有副作用。

安全边界集中在 `resolveInWorkspace`：把相对路径解析到工作区根目录后计算相对路径，如果以 `..` 开头或是绝对路径就抛错。read 限制单行 2000 字符、默认 2000 行并返回分页信息；edit 要求 oldText 唯一匹配，找不到或出现多次都失败；bash 用 `exec` 带超时与 1MB 输出上限，失败时返回错误结果文本。真实 PI 的 `file-mutation-queue.ts` 用于把同一文件的并发写串行化，教学工程里 write 与 edit 都是 sequential，因此天然串行。

### 动手验证

运行 `npm run demo:02`，观察 beforeToolCall 阻断与 afterToolCall 改写；打开 `tests/tools.test.ts` 看 write、read、edit 闭环与越界拒绝的断言。

### 自测题

1. 工具声明的三要素是什么？

2. 为什么 write、edit 声明为 sequential？

3. edit 为什么要求唯一匹配？

### 自测题答案

1. name、description、parameters。

2. 它们会修改文件，具有副作用，串行可避免并发覆盖。

3. 防止模型想改一处却误改多处；找不到或多处匹配都报错更安全。

## 第16章　工具暴露、筛选与参数校验

### 本章目标与前置

本章目标：掌握统一的参数校验规则与工具可见性筛选，理解真实 PI 的 `--tools`、`--exclude-tools` 与 MCP 工具命名规则。前置：第15章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 参数校验 | 按 JSON Schema 检查必填、类型、枚举与数组元素 |
| 工具筛选 | 用 include 与 exclude 通配模式决定哪些工具对模型可见 |
| 命名空间 | 用前缀区分来源，例如 MCP 工具以 mcp__ 开头 |
| 暴露（exposure） | 工具是否声明给模型、延迟加载还是隐藏 |

### 16.1 参数校验源码讲解

```
// ── src/mini_pi/tools.ts（全文 114 行）
/**
 * 工具层（对照 packages/agent 的 AgentTool 与 pi-ai 的 validateToolArguments）。
 *
 * 一个工具 = 给模型看的声明（name / description / parameters）+ 给运行时执行的函数。
 * 参数校验、错误结果构造都在这里统一收口，Agent Loop 不信任模型传来的任何参数。
 */

import type { TextContent } from './messages.ts';

/** 教学用的极简 JSON Schema 子集。 */
export interface JsonSchema {
  type?: 'object' | 'string' | 'number' | 'integer' | 'boolean' | 'array';
  description?: string;
  properties?: Record<string, JsonSchema>;
  required?: string[];
  items?: JsonSchema;
  enum?: unknown[];
  additionalProperties?: boolean;
}

export interface JsonSchemaObject extends JsonSchema {
  type: 'object';
  properties?: Record<string, JsonSchema>;
}

/** 工具执行结果：content 是给模型看的文本块，details 给宿主/日志用。 */
export interface AgentToolResult<TDetails = unknown> {
  content: TextContent[];
  details?: TDetails;
  terminate?: boolean;
  isError?: boolean;
}

export type ToolUpdateCallback = (partial: AgentToolResult) => void;

export interface AgentTool<TArgs = any> {
  name: string;
  /** 人类可读标签，用于日志。 */
  label?: string;
  description: string;
  parameters: JsonSchemaObject;
  /** sequential：与其他工具调用串行执行（有副作用、不能并发的工具）。 */
  executionMode?: 'parallel' | 'sequential';
  execute: (
    toolCallId: string,
    args: TArgs,
    signal?: AbortSignal,
    onUpdate?: ToolUpdateCallback,
  ) => Promise<AgentToolResult>;
}

/** 发给模型的最小工具声明（真实 pi 里由 toToolDeclaration 生成）。 */
export interface ToolDefinition {
  name: string;
  description: string;
  parameters: JsonSchemaObject;
}

export function toToolDefinition(tool: AgentTool): ToolDefinition {
  return { name: tool.name, description: tool.description, parameters: tool.parameters };
}

export function createTextResult(text: string, details?: unknown): AgentToolResult {
  return { content: [{ type: 'text', text }], details };
}

export function createErrorToolResult(message: string): AgentToolResult {
  return { content: [{ type: 'text', text: message }], details: {}, isError: true };
}

function typeOf(value: unknown): string {
  if (value === null) return 'null';
  if (Array.isArray(value)) return 'array';
  if (typeof value === 'number') return Number.isInteger(value) ? 'integer' : 'number';
  return typeof value;
}

/**
 * 按工具声明的 JSON Schema 校验参数。校验失败直接抛错，由调用方转成 isError 工具结果，
 * 让模型看到“哪里错了、应该怎么改”，而不是让错误参数进入执行函数。
 */
export function validateToolArguments(tool: AgentTool, args: unknown): Record<string, unknown> {
  if (typeOf(args) !== 'object') {
    throw new Error(`工具 ${tool.name} 参数校验失败：需要 object，收到 ${typeOf(args)}`);
  }
  const input = args as Record<string, unknown>;
  const schema = tool.parameters;
  for (const key of schema.required ?? []) {
    if (input[key] === undefined) {
      throw new Error(`工具 ${tool.name} 参数校验失败：缺少必填字段 "${key}"`);
    }
  }
  for (const [key, propSchema] of Object.entries(schema.properties ?? {})) {
    const value = input[key];
    if (value === undefined) continue;
    const actual = typeOf(value);
    const expected = propSchema.type;
    if (expected === 'number' ? actual !== 'number' && actual !== 'integer' : expected !== undefined && actual !== expected) {
      throw new Error(`工具 ${tool.name} 参数校验失败：字段 "${key}" 需要 ${expected}，收到 ${actual}`);
    }
    if (propSchema.enum && !propSchema.enum.includes(value)) {
      throw new Error(`工具 ${tool.name} 参数校验失败：字段 "${key}" 必须是 ${propSchema.enum.join(' | ')} 之一`);
    }
    if (expected === 'array' && propSchema.items?.type && Array.isArray(value)) {
      for (const [i, item] of value.entries()) {
        const itemType = typeOf(item);
        if (propSchema.items.type === 'number' ? itemType !== 'number' && itemType !== 'integer' : itemType !== propSchema.items.type) {
          throw new Error(`工具 ${tool.name} 参数校验失败：字段 "${key}[${i}]" 需要 ${propSchema.items.type}，收到 ${itemType}`);
        }
      }
    }
  }
  return input;
}
```

`validateToolArguments` 只实现 JSON Schema 的一个子集：参数必须是 object；required 字段缺失报错；每个属性的 type 不匹配报错（number 同时接受 integer）；enum 不在允许列表报错；数组的 items 类型逐个检查。校验失败直接抛错，Agent Loop 的 prepare 阶段会捕获并转成 isError 工具结果回灌给模型。这样模型能看到“缺少哪个字段、需要什么类型”，从而自我修正。

### 16.2 工具可见性筛选

```
// ── src/mini_pi/tool_filter.ts（全文 47 行）
/**
 * 工具可见性筛选（对照 pi coding-agent 的 --tools / --exclude-tools 与 mcp-servers.ts 的通配匹配）。
 *
 * 工具声明会占用每次请求的 token，也影响模型的选择稳定性，因此 PI 支持在加载阶段按名字筛选：
 *   include：只保留匹配的工具；为空或缺省表示全部候选；
 *   exclude：从结果中移除匹配的工具，优先级高于 include。
 * 模式中的 * 匹配任意字符，其他字符按字面匹配。
 */

import type { AgentTool } from './tools.ts';

export interface ToolFilter {
  include?: readonly string[];
  exclude?: readonly string[];
}

function patternToRegExp(pattern: string): RegExp {
  const source = pattern
    .split('*')
    .map((part) => part.replace(/[.+?^${}()|[\]\\]/g, '\\$&'))
    .join('.*');
  return new RegExp(`^${source}$`);
}

export function matchesToolPattern(pattern: string, name: string): boolean {
  return patternToRegExp(pattern).test(name);
}

export function matchesAnyPattern(patterns: readonly string[] | undefined, name: string): boolean {
  return (patterns ?? []).some((pattern) => matchesToolPattern(pattern, name));
}

/** 按 include/exclude 规则筛选工具，保持原顺序。 */
export function selectTools<T extends Pick<AgentTool, 'name'>>(tools: readonly T[], filter: ToolFilter = {}): T[] {
  const include = filter.include;
  return tools.filter((tool) => {
    const included = !include || include.length === 0 || matchesAnyPattern(include, tool.name);
    if (!included) return false;
    return !matchesAnyPattern(filter.exclude, tool.name);
  });
}

/** 返回被筛掉的名字，便于日志说明“哪些工具对模型不可见”。 */
export function hiddenToolNames<T extends Pick<AgentTool, 'name'>>(tools: readonly T[], filter: ToolFilter = {}): string[] {
  const visible = new Set(selectTools(tools, filter).map((t) => t.name));
  return tools.filter((t) => !visible.has(t.name)).map((t) => t.name);
}
```

`matchesToolPattern` 把 `*` 转成 `.*`、其余字符转义后做整串匹配。`selectTools` 先按 include 过滤（include 为空或缺省表示不限制），再按 exclude 移除，exclude 优先级更高；`hiddenToolNames` 返回被筛掉的名字，便于日志说明。真实 PI 的 `--tools` 与 `--exclude-tools` 使用同样的通配语义，MCP 模块还约定工具名统一为 `mcp__<server>__<tool>`，方便用 `mcp__*` 过滤某一类工具。

### 动手验证

运行 `npm run demo:12`，确认 `include=[read, write, edit]` 加 `exclude=[edit]` 的结果是 read 与 write，模型请求里的工具声明也只有这两个。

### 自测题

1. 参数校验失败后发生了什么？

2. include 为空数组表示什么？

3. 如何一次性隐藏所有 MCP 工具？

### 自测题答案

1. 抛错被 prepare 阶段捕获，转成 isError 工具结果返回给模型。

2. 不限制候选，等同未提供 include。

3. 在 exclude 中加入 `mcp__*`。

## 第17章　MCP 架构与配置

### 本章目标与前置

本章目标：了解 MCP 的职责、真实 PI 的 MCP 配置与暴露方式，以及教学工程桥接层的整体设计。前置：第16章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| MCP | Model Context Protocol，用统一协议把外部工具与资源暴露给模型 |
| JSON-RPC | 基于请求、响应、通知的远程调用格式，MCP 的底层编码 |
| stdio 传输 | 通过子进程的标准输入输出交换 JSON-RPC 消息 |
| tool_search | deferred 模式下按关键词加载工具的元工具 |

### 17.1 真实 PI 的 MCP 实现

真实 PI 把 MCP 放在独立包 `packages/mcp`，由内置 MCP 扩展读取 `mcp.json` 配置并管理连接，支持 stdio 与 HTTP 两种服务、OAuth 授权与日志。工具名统一为 `mcp__<server>__<tool>`，资源相关工具包括 `list_mcp_resources`、`list_mcp_resource_templates`、`read_mcp_resource`。配置支持四种暴露方式：`direct` 直接声明给模型；`deferred` 不声明，等模型调用 `tool_search` 加载后再调用；`codemode` 只允许脚本调用不声明给模型；`hidden` 已连接但不可达。核心的 `core/mcp-servers.ts` 只负责校验与保存配置，连接由 MCP 扩展完成，扩展还可以通过 `registerMcpServer` 动态注册服务。

### 17.2 为什么需要按需暴露

一个 MCP 服务可能提供几十个工具，多个服务合起来上百个。如果全部 direct 声明，每次请求的工具声明会占掉大量 token，模型选择也会变差。deferred 模式让系统提示只列服务名或关键词，模型需要时先调用 `tool_search`，匹配的工具被加入下一轮请求；`tool_search` 的实现通常是在会话里激活工具并在下一轮重新声明工具集。教学工程的 `Agent.addTool` 正好支持这一点：运行中追加工具，循环会发现工具集变化并写入工具变更声明。

### 17.3 教学工程的桥接边界

`mcp.ts` 实现最小 stdio 客户端与工具转换，不支持 HTTP、OAuth 与资源工具。学习重点是协议握手、名称映射、错误收口与 deferred 加载流程；这些机制与真实实现同构，换成真实 MCP 服务只需替换传输层。

### 动手验证

运行 `npm run demo:14` 前先阅读 `examples/mcp/mock_mcp_server.mjs`，观察初始工具列表只有 `tool_search`，搜索 weather 后模型可见工具增加 `mcp__mock__weather_lookup`。

### 自测题

1. 四种暴露方式分别是什么？

2. 为什么 MCP 工具要统一命名？

3. deferred 模式下工具的加载时机？

### 自测题答案

1. direct、deferred、codemode、hidden。

2. 便于按来源过滤、避免不同服务工具重名、日志与审计能识别来源。

3. 模型调用 tool_search 命中后，工具被激活并在下一轮请求中声明。

## 第18章　MCP 按需暴露与资源

### 本章目标与前置

本章目标：理解 deferred 加载与 tool_search 的配合，读懂 mock MCP 服务的协议处理，了解 MCP 资源工具。前置：第17章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 按需加载 | 工具先不声明，命中搜索后才加入模型工具表 |
| initialize | MCP 握手请求，交换协议版本与能力 |
| notifications/initialized | 客户端通知服务端握手完成的单向消息 |
| resources | MCP 提供的可读资源，例如文件、文档、数据表 |

### 18.1 Mock MCP 服务源码

```
// ── examples/mcp/mock_mcp_server.mjs（全文 96 行）
/**
 * 最小 mock MCP 服务（JSON-RPC over stdio，每行一条消息）。
 * 仅用于 mini_pi 的 MCP 桥接演示与测试，不依赖任何第三方包。
 *
 * 支持：initialize、notifications/initialized、tools/list、tools/call（weather_lookup、reverse_text）。
 */

import { StringDecoder } from 'node:string_decoder';

const decoder = new StringDecoder('utf8');
let buffer = '';

const TOOLS = [
  {
    name: 'weather_lookup',
    description: '查询指定城市的模拟天气（离线 mock 数据）',
    inputSchema: {
      type: 'object',
      properties: { city: { type: 'string', description: '城市名' } },
      required: ['city'],
    },
  },
  {
    name: 'reverse_text',
    description: '把输入文本按字符反转',
    inputSchema: {
      type: 'object',
      properties: { text: { type: 'string', description: '要反转的文本' } },
      required: ['text'],
    },
  },
];

function send(payload) {
  process.stdout.write(`${JSON.stringify(payload)}\n`);
}

function handle(message) {
  if (message.id === undefined) return; // 通知不需要响应
  const { id, method, params } = message;
  if (method === 'initialize') {
    send({
      jsonrpc: '2.0',
      id,
      result: {
        protocolVersion: '2024-11-05',
        capabilities: { tools: {} },
        serverInfo: { name: 'mock-mcp', version: '0.1.0' },
      },
    });
    return;
  }
  if (method === 'tools/list') {
    send({ jsonrpc: '2.0', id, result: { tools: TOOLS } });
    return;
  }
  if (method === 'tools/call') {
    const name = params?.name;
    const args = params?.arguments ?? {};
    if (name === 'weather_lookup') {
      const city = String(args.city ?? '未知城市');
      const text = `${city}：晴，26°C（mock 数据）`;
      send({ jsonrpc: '2.0', id, result: { content: [{ type: 'text', text }] } });
      return;
    }
    if (name === 'reverse_text') {
      const text = [...String(args.text ?? '')].reverse().join('');
      send({ jsonrpc: '2.0', id, result: { content: [{ type: 'text', text }] } });
      return;
    }
    send({ jsonrpc: '2.0', id, result: { content: [{ type: 'text', text: `未知工具：${name}` }], isError: true } });
    return;
  }
  send({ jsonrpc: '2.0', id, error: { code: -32601, message: `Method not found: ${method}` } });
}

function consume(chunk) {
  buffer += decoder.write(chunk);
  let index = buffer.indexOf('\n');
  while (index >= 0) {
    const line = buffer.slice(0, index).replace(/\r$/, '');
    buffer = buffer.slice(index + 1);
    if (line.trim()) {
      try {
        handle(JSON.parse(line));
      } catch {
        // 忽略无法解析的行
      }
    }
    index = buffer.indexOf('\n');
  }
}

process.stdin.on('data', consume);
process.stdin.on('end', () => process.exit(0));
process.stdin.resume();
```

服务用 `StringDecoder` 按行缓冲标准输入，逐行解析 JSON-RPC。收到 `initialize` 返回协议版本、工具能力与服务信息；通知类消息没有 id，直接忽略；`tools/list` 返回天气查询与文本反转两个工具及其 JSON Schema；`tools/call` 根据工具名分派，返回 `content` 数组，未知工具返回带 `isError: true` 的结果。它刻意保持行分隔 JSON，与真实 MCP stdio 传输一致。

### 18.2 tool_search 与工具激活

`createToolSearchTool(catalog, activate)` 返回一个名为 `tool_search` 的工具，参数是 `query`。执行时在目录中按名称与描述做不区分大小写的子串匹配，对每个命中的工具调用 `activate(match.tool)`；demo 中 activate 的实现是 `(tool) => agent?.addTool(tool)`。`Agent.addTool` 把工具追加到 `state.tools`，循环在下一次请求前比较工具声明，发现新增工具就写入一条带 `toolsAdded` 的 system 消息，让模型知道新工具可用。没有匹配时返回可用工具清单，方便模型换关键词重试。

### 18.3 MCP 资源

真实 PI 还注册三个资源工具：列出所有资源、列出资源模板、读取某个资源 URI。教学工程省略这部分，但接口位置相同：把资源读取也包装成 AgentTool，在工具结果里返回文本或附件即可。资源与工具的区别是资源是只读数据，工具是可执行动作。

### 动手验证

运行 `npm run demo:14`，确认工具结果依次是 `已加载工具：mcp__mock__weather_lookup` 与 `深圳：晴，26°C（mock 数据）`；修改 mock 服务新增一个工具，确认 tool_search 能搜索到它。

### 自测题

1. `tools/list` 与 `tools/call` 的区别？

2. tool_search 命中后为什么要调用 addTool？

3. 为什么通知消息不需要响应？

### 自测题答案

1. tools/list 发现工具清单与 schema，tools/call 执行具体工具并返回内容。

2. 只有加入 Agent 的工具列表，模型下一轮请求才会看到并调用它。

3. JSON-RPC 通知没有 id，发送方不期待响应，服务端处理即可。

## 第19章　在 mini_pi 中实现 MCP 桥接

### 本章目标与前置

本章目标：逐段读懂 `mcp.ts`，掌握 stdio JSON-RPC 客户端、超时与关闭处理、工具包装与暴露模式组装。前置：第17、18章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 半包与粘包 | 一次数据块可能包含半行或多行，需要缓冲并按分隔符切分 |
| StringDecoder | Node 解码器，能正确处理被 chunk 拆开的多字节字符 |
| pending 请求表 | 按请求 id 保存尚未得到响应的 Promise 与定时器 |
| failPending | 连接关闭或进程退出时拒绝所有挂起请求，避免永久等待 |

### 19.1 桥接模块源码讲解

```
// ── src/mini_pi/mcp.ts（全文 296 行）
/**
 * MCP 桥接（对照 pi 的 packages/mcp 与 coding-agent/src/extensions/mcp/*）。
 *
 * 真实 PI 把 MCP 做成扩展：读取 mcp.json 里的 stdio / HTTP 服务，连接后把远程工具
 * 转成模型可调用的本地工具，统一命名为 mcp__<server>__<tool>，并支持四种暴露方式：
 *   direct   直接声明给模型；
 *   deferred 先不声明，由 tool_search 按需加载后再调用；
 *   hidden   已连接但不对模型暴露；
 *   codemode 只给脚本调用（本教学工程不实现代码模式执行器）。
 * 本文件实现最小可用的 stdio JSON-RPC 客户端、工具转换与 deferred 搜索工具。
 */

import { spawn, type ChildProcessWithoutNullStreams } from 'node:child_process';
import { StringDecoder } from 'node:string_decoder';
import {
  createErrorToolResult,
  createTextResult,
  type AgentTool,
  type AgentToolResult,
  type JsonSchemaObject,
} from './tools.ts';

export const MCP_PROTOCOL_VERSION = '2024-11-05';

export type McpExposure = 'direct' | 'deferred' | 'hidden';

export interface McpServerConfig {
  command: string;
  args?: string[];
  env?: Record<string, string>;
  cwd?: string;
  /** 单次请求超时毫秒数，默认 15000。 */
  requestTimeoutMs?: number;
}

export interface McpToolInfo {
  name: string;
  description?: string;
  inputSchema?: JsonSchemaObject;
}

export interface McpToolResult {
  content?: Array<{ type: string; text?: string }>;
  isError?: boolean;
}

interface PendingRequest {
  resolve: (value: unknown) => void;
  reject: (error: Error) => void;
  timer: NodeJS.Timeout;
}

/** 最小 MCP 客户端：按行分隔 JSON-RPC，覆盖 initialize、tools/list、tools/call。 */
export class McpStdioClient {
  readonly config: McpServerConfig;
  readonly serverName: string;
  #child: ChildProcessWithoutNullStreams | null = null;
  #decoder = new StringDecoder('utf8');
  #buffer = '';
  #nextId = 1;
  #pending = new Map<number, PendingRequest>();
  #closed = false;
  stderr = '';

  constructor(serverName: string, config: McpServerConfig) {
    this.serverName = serverName;
    this.config = config;
  }

  start(): void {
    if (this.#child) return;
    const child = spawn(this.config.command, this.config.args ?? [], {
      cwd: this.config.cwd,
      env: { ...process.env, ...(this.config.env ?? {}) },
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    });
    this.#child = child;
    child.stdout.on('data', (chunk: Buffer) => this.#onData(chunk));
    child.stderr.on('data', (chunk: Buffer) => {
      this.stderr += chunk.toString('utf8');
    });
    child.on('error', (error) => this.#failAll(new Error(`MCP 进程启动失败：${error.message}`)));
    child.on('exit', (code, signal) => {
      this.#closed = true;
      this.#failAll(new Error(`MCP 进程已退出：code=${code ?? 'null'} signal=${signal ?? 'null'}`));
    });
  }

  #onData(chunk: Buffer): void {
    this.#buffer += this.#decoder.write(chunk);
    let newline = this.#buffer.indexOf('\n');
    while (newline >= 0) {
      const line = this.#buffer.slice(0, newline).replace(/\r$/, '');
      this.#buffer = this.#buffer.slice(newline + 1);
      if (line.trim()) this.#onLine(line);
      newline = this.#buffer.indexOf('\n');
    }
  }

  #onLine(line: string): void {
    let message: { id?: number; result?: unknown; error?: { code?: number; message?: string } };
    try {
      message = JSON.parse(line);
    } catch {
      return;
    }
    if (typeof message.id !== 'number') return;
    const pending = this.#pending.get(message.id);
    if (!pending) return;
    this.#pending.delete(message.id);
    clearTimeout(pending.timer);
    if (message.error) pending.reject(new Error(`MCP 错误（${message.error.code ?? 'unknown'}）：${message.error.message ?? '未知错误'}`));
    else pending.resolve(message.result);
  }

  #failAll(error: Error): void {
    for (const [, pending] of this.#pending) {
      clearTimeout(pending.timer);
      pending.reject(error);
    }
    this.#pending.clear();
  }

  #send(payload: Record<string, unknown>): void {
    if (!this.#child || this.#closed) throw new Error(`MCP 服务 ${this.serverName} 未连接或已关闭`);
    this.#child.stdin.write(`${JSON.stringify(payload)}\n`);
  }

  request<T = unknown>(method: string, params: Record<string, unknown> = {}): Promise<T> {
    const id = this.#nextId++;
    return new Promise<T>((resolve, reject) => {
      const timeoutMs = this.config.requestTimeoutMs ?? 15000;
      const timer = setTimeout(() => {
        this.#pending.delete(id);
        reject(new Error(`MCP 请求超时：${method}（${timeoutMs}ms）`));
      }, timeoutMs);
      this.#pending.set(id, { resolve: resolve as (value: unknown) => void, reject, timer });
      try {
        this.#send({ jsonrpc: '2.0', id, method, params });
      } catch (error) {
        this.#pending.delete(id);
        clearTimeout(timer);
        reject(error instanceof Error ? error : new Error(String(error)));
      }
    });
  }

  notify(method: string, params: Record<string, unknown> = {}): void {
    this.#send({ jsonrpc: '2.0', method, params });
  }

  async initialize(): Promise<unknown> {
    const result = await this.request('initialize', {
      protocolVersion: MCP_PROTOCOL_VERSION,
      capabilities: {},
      clientInfo: { name: 'mini_pi', version: '1.0.0' },
    });
    this.notify('notifications/initialized', {});
    return result;
  }

  async listTools(): Promise<McpToolInfo[]> {
    const result = await this.request<{ tools?: McpToolInfo[] }>('tools/list', {});
    return result.tools ?? [];
  }

  async callTool(name: string, args: Record<string, unknown> = {}): Promise<McpToolResult> {
    return await this.request<McpToolResult>('tools/call', { name, arguments: args });
  }

  close(): void {
    if (this.#closed) return;
    this.#closed = true;
    this.#failAll(new Error(`MCP 服务 ${this.serverName} 已关闭`));
    try {
      this.#child?.stdin.end();
      this.#child?.kill();
    } catch {
      // 进程可能已经退出
    }
    this.#child = null;
  }
}

export function mcpToolName(serverName: string, toolName: string): string {
  return `mcp__${serverName}__${toolName}`;
}

export function isMcpToolName(name: string): boolean {
  return name.startsWith('mcp__');
}

export function mcpResultToText(result: McpToolResult): string {
  const blocks = result.content ?? [];
  const text = blocks
    .filter((b) => b.type === 'text' && typeof b.text === 'string')
    .map((b) => b.text as string)
    .join('\n');
  return text || JSON.stringify(result);
}

/** 把一个 MCP 工具包装成 AgentTool；名字统一为 mcp__<server>__<tool>。 */
export function wrapMcpTool(client: McpStdioClient, serverName: string, info: McpToolInfo): AgentTool {
  return {
    name: mcpToolName(serverName, info.name),
    label: `MCP ${serverName}/${info.name}`,
    description: info.description ?? `MCP 服务 ${serverName} 提供的工具 ${info.name}`,
    parameters: info.inputSchema ?? { type: 'object', properties: {} },
    executionMode: 'sequential',
    async execute(_toolCallId, args): Promise<AgentToolResult> {
      try {
        const result = await client.callTool(info.name, args ?? {});
        const text = mcpResultToText(result);
        return result.isError ? createErrorToolResult(text) : createTextResult(text, { server: serverName, tool: info.name });
      } catch (error) {
        return createErrorToolResult(`MCP 工具调用失败：${error instanceof Error ? error.message : String(error)}`);
      }
    },
  };
}

export interface McpCatalogEntry {
  name: string;
  description: string;
  tool: AgentTool;
}

/**
 * tool_search：deferred 模式下模型先调用它按关键词加载工具；activate 由宿主提供
 * （通常是 agent.addTool），激活后的工具在下一轮请求中可见。
 */
export function createToolSearchTool(
  catalog: readonly McpCatalogEntry[],
  activate: (tool: AgentTool) => void,
): AgentTool<{ query: string }> {
  return {
    name: 'tool_search',
    label: '搜索并加载工具',
    description: '按关键词搜索尚未加载的外部工具（MCP）。匹配的工具会被加载到你的工具列表中，下一轮即可调用。',
    parameters: {
      type: 'object',
      properties: { query: { type: 'string', description: '工具名或描述中的关键词' } },
      required: ['query'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args) {
      const query = (args.query ?? '').trim().toLowerCase();
      const matches = catalog.filter(
        (entry) => query.length > 0 && (entry.name.toLowerCase().includes(query) || entry.description.toLowerCase().includes(query)),
      );
      for (const match of matches) activate(match.tool);
      if (matches.length === 0) {
        return createTextResult(`没有匹配 "${args.query}" 的工具；可用工具：${catalog.map((c) => c.name).join(', ')}`);
      }
      return createTextResult(`已加载工具：${matches.map((m) => m.name).join(', ')}`);
    },
  };
}

export interface McpBridgeOptions {
  serverName: string;
  client: McpStdioClient;
  exposure?: McpExposure;
  /** deferred 模式下由 tool_search 激活工具时调用。 */
  activate?: (tool: AgentTool) => void;
}

export interface McpBridgeResult {
  serverName: string;
  exposure: McpExposure;
  allToolNames: string[];
  /** 可直接放入 Agent 工具列表的工具（direct 工具，或 deferred 模式下的 tool_search）。 */
  tools: AgentTool[];
  /** 全部已发现的 MCP 工具（含 deferred，供宿主管理）。 */
  catalog: McpCatalogEntry[];
}

/** 连接并发现工具后按暴露模式组装出可交给 Agent 的工具列表。 */
export async function createMcpBridge(options: McpBridgeOptions): Promise<McpBridgeResult> {
  const exposure = options.exposure ?? 'direct';
  const { client, serverName } = options;
  await client.initialize();
  const infos = await client.listTools();
  const catalog: McpCatalogEntry[] = infos.map((info) => {
    const tool = wrapMcpTool(client, serverName, info);
    return { name: tool.name, description: tool.description, tool };
  });
  const allToolNames = catalog.map((c) => c.name);
  if (exposure === 'hidden') return { serverName, exposure, allToolNames, tools: [], catalog };
  if (exposure === 'deferred') {
    const activate = options.activate ?? (() => undefined);
    return { serverName, exposure, allToolNames, tools: [createToolSearchTool(catalog, activate)], catalog };
  }
  return { serverName, exposure, allToolNames, tools: catalog.map((c) => c.tool), catalog };
}
```

`McpStdioClient.start` 用 `spawn` 启动子进程，监听 stdout、stderr、error 与 exit。stdout 数据先交给 `StringDecoder`，再追加到 `#buffer`，循环查找换行符切出完整行；每行解析 JSON，带数字 id 的响应用来从 `#pending` 取出对应请求并 resolve 或 reject。`request` 生成递增 id、设置超时定时器，写入一行 JSON；超时或进程退出都会清空定时器并拒绝请求。`notify` 发送不带 id 的消息。`initialize` 发送协议版本与客户端信息，再发送 `notifications/initialized` 通知；`listTools` 与 `callTool` 分别调用 `tools/list` 与 `tools/call`。`close` 一次性拒绝挂起请求并结束子进程。

`wrapMcpTool` 把远程工具信息转换成 AgentTool：名字为 `mcp__<server>__<tool>`，参数直接使用远程 `inputSchema`，执行时调用 `client.callTool`，把 content 中的文本块拼接返回，远程 isError 转成错误结果，异常也被捕获成错误结果而不是让循环崩溃。`createToolSearchTool` 与 `createMcpBridge` 完成暴露模式组装：direct 返回全部工具；deferred 返回 `tool_search` 一个工具和目录；hidden 返回空列表但仍保留已发现的工具名。

### 动手验证

运行 `npm run demo:14` 与 `npm test -- tests/mcp.test.ts`；再故意把 mock 服务里的 `tools/list` 响应删掉，观察请求超时后 `wrapMcpTool` 或 `createMcpBridge` 如何报错。

### 自测题

1. 为什么不能用字符串直接拼接后按换行暴力切分收到的数据？

2. 连接关闭时如果不拒绝挂起请求会怎样？

3. 远程工具返回 isError 时包装层怎么处理？

### 自测题答案

1. 一个 chunk 可能包含半行或多行，UTF-8 多字节字符也可能被拆开，必须用缓冲与 StringDecoder 处理。

2. 调用方会永久等待，任务挂死。

3. 转成本地 isError 工具结果返回给模型，不抛异常。

# 第六篇　Skill、提示词与资源分发

## 第20章　Skill 机制

### 本章目标与前置

本章目标：理解 Skill 的目录结构、front matter 校验、技能索引注入与渐进披露，并明白 Skill 与记忆的区别。前置：第12、14章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 技能（Skill） | 放在 skills/<name>/SKILL.md 中的方法与步骤说明 |
| front matter | Markdown 开头由两行三个减号包起来的元数据段 |
| 渐进披露 | 系统提示只放技能名称与描述，需要时再读取全文 |
| disable-model-invocation | 技能元数据开关，禁止模型主动调用该技能 |

### 20.1 技能文件示例

```
# ── examples/.pi/skills/code-review/SKILL.md（全文 30 行）
---
name: code-review
description: 按检查清单审查 TypeScript 改动，输出按严重级别排序的问题列表
---

# Code Review

## 适用时机

用户要求审查一段代码、一个文件或一次改动时使用。只读不改：不直接提交修复，只给问题与建议。

## 审查步骤

1. 通读目标代码或 diff，先用一句话说明改动的意图与影响范围。
2. 按固定顺序检查，不要跳步：
   - 正确性：边界输入（空数组、零、超长字符串）、条件分支是否写反、返回值是否缺失；
   - 错误处理：异常是否被吞掉、错误信息是否可定位、失败路径是否有副作用残留；
   - 可维护性：命名是否表达意图、函数是否只做一件事、魔法数字是否提取为常量；
   - 测试：是否存在可复现问题的用例，测试是否断言了行为而不是实现。
3. 每个问题都给出四要素：位置（文件:行）、现象、为什么是问题、建议改法。

## 输出格式

- [阻断] 会导致错误结果、数据损坏或安全问题，必须修复。
- [建议] 影响可读性或可维护性，建议修复但不阻塞合并。
- [疑问] 信息不足，需要作者确认的地方。

## 反例

不要输出“代码整体写得不错，但可以优化一下”这类无信息量的评价；每条意见都必须能指向具体一行代码。
```

技能文件由 front matter 与正文组成。front matter 声明 `name` 与 `description`，描述写得越清楚，模型越容易判断什么时候该用这个技能。正文是真正的方法：步骤、检查清单与输出格式。真实 PI 的 `core/skills.ts` 会校验名称长度、描述长度、名称与目录名是否一致，处理 `.gitignore`、`.ignore`、`.fdignore` 忽略规则，并支持 `disable-model-invocation` 等字段。

### 20.2 技能如何进入模型上下文

系统提示里只注入技能索引，例如“可用技能：code-review，描述……”。模型看到任务与索引后，如果判断需要该技能，再通过读取 SKILL.md 全文或斜杠命令 `/skill:code-review` 加载正文。这种渐进披露避免把所有技能全文都塞进每次请求：技能越多，收益越大。教学工程在 demo 06 中演示了把技能索引拼接进系统提示交给 Agent。

### 动手验证

运行 `npm run demo:06`，观察技能清单中的 code-review 与注入后的系统提示；在 `tests/resources.test.ts` 中查看 parseSkillMarkdown 的两种解析路径。

### 自测题

1. 技能文件必须放在什么路径？

2. 为什么只把技能索引放进系统提示？

3. Skill 与 AGENTS.md 的区别是什么？

### 自测题答案

1. `skills/<技能名>/SKILL.md`。

2. 节省上下文 token，让模型按需读取完整方法。

3. 技能是可复用方法，按需加载；AGENTS.md 是项目长期约定，每次请求都注入。

## 第21章　Prompt Template 与系统提示装配

### 本章目标与前置

本章目标：掌握提示词模板的占位符渲染，理解系统提示如何由基础提示、追加规则、项目上下文与技能索引装配。前置：第12、20章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 提示词模板 | 带 {{args}}、{{$ARGUMENTS}} 或 {{key}} 占位符的 Markdown 文件 |
| 命名变量 | 由调用方传入的键值对，用于填充模板中的占位符 |
| 追加系统提示 | APPEND_SYSTEM.md 中的规则，拼到基础系统提示之后 |
| 提示装配 | 把来源不同的提示片段按固定顺序组合成最终系统提示 |

### 21.1 模板与系统提示文件

```
# ── examples/.pi/SYSTEM.md（全文 5 行）
你是一个严谨的代码工程助手，工作目录为当前项目。

- 涉及文件修改时，必须先读取再写入，不要凭空猜测文件内容。
- 需要执行命令时，优先使用只读或可回滚的命令；破坏性命令应先说明后果。
- 不确定的事实要明确说“不确定”，不要编造文件名、接口或测试结果。
# ── examples/.pi/APPEND_SYSTEM.md（全文 1 行）
输出结论时优先给出可验证的证据：文件路径、命令输出或测试结果。
# ── examples/.pi/prompts/release-note.md（全文 5 行）
# 发布说明

请根据以下提交记录整理发布说明，面向{{audience}}，使用{{style}}风格：

{{$ARGUMENTS}}
# ── examples/.pi/prompts/summarize.md（全文 5 行）
# 总结变更

请用不超过 5 条要点总结下面的改动，突出行为变化与风险：

{{args}}
```

`renderPromptTemplate` 用一个正则匹配双花括号占位符：`{{args}}` 与 `{{$ARGUMENTS}}` 都替换成调用参数，其他 `{{key}}` 用 vars 中对应键的值填充，未知变量原样保留，便于发现拼写错误。手工模板适合一次性的参数化请求，例如根据提交列表生成发布说明。

### 21.2 系统提示的装配顺序

真实 PI 的 `core/system-prompt.ts` 把系统提示拆成多个 section：基础规则、工具说明、项目上下文、技能索引、追加规则等，并按稳定顺序拼装；稳定顺序有利于提示缓存命中。教学工程中，`ResourceLoader` 给出 `systemPrompt`（SYSTEM.md，项目覆盖全局）与 `appendSystemPrompt`（APPEND_SYSTEM.md），调用方再按“基础提示 + 追加规则 + 项目约定 + 技能索引”的顺序拼成最终字符串。装配时要避免每次请求变化的内容（例如时间戳）出现在前缀，否则缓存无法命中。

### 动手验证

运行 `npm run demo:06`，观察 release-note 模板同时替换命名变量与 `{{$ARGUMENTS}}` 的结果；修改 summarize.md 增加一个变量并重新渲染。

### 自测题

1. `{{args}}` 与 `{{$ARGUMENTS}}` 是否等价？

2. 未知变量为什么原样保留？

3. 系统提示中哪类内容应尽量靠后或剔除？

### 自测题答案

1. 等价，都会被替换为调用参数。

2. 方便调用方发现模板拼写错误，而不是静默变成空字符串。

3. 每次请求都会变化的内容，例如时间戳、随机数。

## 第22章　ResourceLoader 资源加载管线

### 本章目标与前置

本章目标：逐段读懂 `resources.ts`，理解全局与项目两层发现、覆盖规则、诊断收集与重载。前置：第20、21章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 资源根目录 | 全局 agentDir 与项目 .pi 两个资源位置 |
| 覆盖规则 | 后扫描的项目级资源替换先扫描的全局同名资源 |
| 诊断（diagnostics） | 加载失败信息，不抛异常，供宿主展示 |
| 重载（reload） | 重新扫描资源目录生成新的资源清单 |

### 22.1 资源加载器源码讲解

```
// ── src/mini_pi/resources.ts（全文 161 行）
/**
 * 资源加载器（对照 pi-coding-agent 的 core/resource-loader.ts）。
 *
 * 自动发现两个位置的资源：
 *   全局：~/.pi/agent/{extensions,skills,prompts} 以及 SYSTEM.md / APPEND_SYSTEM.md
 *   项目：<cwd>/.pi/{extensions,skills,prompts} 以及 SYSTEM.md / APPEND_SYSTEM.md
 * 项目级覆盖全局级（同名时项目优先）。加载失败不抛错，收集到 diagnostics。
 */

import * as fs from 'node:fs/promises';
import * as path from 'node:path';

export interface Skill {
  name: string;
  description: string;
  path: string;
  content: string;
}

export interface PromptTemplate {
  name: string;
  description: string;
  path: string;
  content: string;
}

export interface ResourceBundle {
  /** 自动发现的扩展模块绝对路径（按名称排序，保证加载顺序确定）。 */
  extensions: string[];
  skills: Skill[];
  prompts: PromptTemplate[];
  diagnostics: Array<{ path: string; error: string }>;
  /** 合并后的系统提示（项目 SYSTEM.md 覆盖全局；APPEND_SYSTEM.md 追加）。 */
  systemPrompt: string;
  appendSystemPrompt: string;
}

async function readOptional(filePath: string): Promise<string | undefined> {
  try {
    return await fs.readFile(filePath, 'utf8');
  } catch {
    return undefined;
  }
}

async function safeReaddir(dir: string): Promise<import('node:fs').Dirent[]> {
  try {
    return await fs.readdir(dir, { withFileTypes: true });
  } catch {
    return [];
  }
}

/** 解析 SKILL.md：支持简单 front matter（name/description），否则取一级标题与首段。 */
export function parseSkillMarkdown(dirName: string, content: string): { name: string; description: string } {
  const frontMatter = /^---\r?\n([\s\S]*?)\r?\n---/.exec(content);
  if (frontMatter) {
    const meta: Record<string, string> = {};
    for (const line of frontMatter[1].split(/\r?\n/)) {
      const idx = line.indexOf(':');
      if (idx > 0) meta[line.slice(0, idx).trim()] = line.slice(idx + 1).trim();
    }
    return {
      name: meta.name || dirName,
      description: meta.description || '',
    };
  }
  const body = content.replace(/^#\s+.*\r?\n/, '').trim();
  const firstParagraph = body.split(/\r?\n\r?\n/)[0]?.trim() ?? '';
  return { name: dirName, description: firstParagraph.slice(0, 120) };
}

/** 渲染提示词模板：{{args}} 或 {{$ARGUMENTS}} 替换为调用参数，其余 {{key}} 用 vars 填充。 */
export function renderPromptTemplate(template: string, args = '', vars: Record<string, string> = {}): string {
  return template.replace(/\{\{(\$?[A-Za-z_][\w$]*)\}\}/g, (_m, rawKey: string) => {
    const key = rawKey.toUpperCase() === '$ARGUMENTS' ? 'args' : rawKey;
    if (key === 'args') return args;
    return vars[key] ?? `{{${rawKey}}}`;
  });
}

export class ResourceLoader {
  readonly cwd: string;
  readonly agentDir: string;

  constructor(options: { cwd: string; agentDir: string }) {
    this.cwd = path.resolve(options.cwd);
    this.agentDir = path.resolve(options.agentDir);
  }

  private get roots(): string[] {
    // 全局在前、项目在后；后面同名的会覆盖前面
    return [this.agentDir, path.join(this.cwd, '.pi')];
  }

  async reload(): Promise<ResourceBundle> {
    const diagnostics: Array<{ path: string; error: string }> = [];
    const extensionSet = new Set<string>();
    const skillMap = new Map<string, Skill>();
    const promptMap = new Map<string, PromptTemplate>();

    for (const root of this.roots) {
      // 1) 扩展：extensions/*.ts | *.mjs | *.js
      const extDir = path.join(root, 'extensions');
      for (const entry of await safeReaddir(extDir)) {
        if (!entry.isFile()) continue;
        if (!/\.(ts|mjs|js)$/.test(entry.name)) continue;
        extensionSet.add(path.join(extDir, entry.name));
      }
      // 2) 技能：skills/<name>/SKILL.md
      const skillsDir = path.join(root, 'skills');
      for (const entry of await safeReaddir(skillsDir)) {
        if (!entry.isDirectory()) continue;
        const skillFile = path.join(skillsDir, entry.name, 'SKILL.md');
        const content = await readOptional(skillFile);
        if (content === undefined) {
          diagnostics.push({ path: skillFile, error: '技能目录缺少 SKILL.md' });
          continue;
        }
        const meta = parseSkillMarkdown(entry.name, content);
        skillMap.set(meta.name, { name: meta.name, description: meta.description, path: skillFile, content });
      }
      // 3) 提示词模板：prompts/*.md
      const promptsDir = path.join(root, 'prompts');
      for (const entry of await safeReaddir(promptsDir)) {
        if (!entry.isFile() || !entry.name.endsWith('.md')) continue;
        const content = await readOptional(path.join(promptsDir, entry.name));
        if (content === undefined) continue;
        const name = entry.name.replace(/\.md$/, '');
        const firstLine = content.split(/\r?\n/).find((l) => l.trim().length > 0) ?? '';
        promptMap.set(name, {
          name,
          description: firstLine.replace(/^#\s*/, '').slice(0, 100),
          path: path.join(promptsDir, entry.name),
          content: content.replace(/^#\s+.*\r?\n/, '').trim(),
        });
      }
    }

    // 4) 系统提示：项目覆盖全局
    let systemPrompt = '';
    for (const root of this.roots) {
      const content = await readOptional(path.join(root, 'SYSTEM.md'));
      if (content !== undefined) systemPrompt = content.trim();
    }
    let appendSystemPrompt = '';
    for (const root of this.roots) {
      const content = await readOptional(path.join(root, 'APPEND_SYSTEM.md'));
      if (content !== undefined) appendSystemPrompt = content.trim();
    }

    return {
      extensions: [...extensionSet].sort(),
      skills: [...skillMap.values()].sort((a, b) => a.name.localeCompare(b.name)),
      prompts: [...promptMap.values()].sort((a, b) => a.name.localeCompare(b.name)),
      diagnostics,
      systemPrompt,
      appendSystemPrompt,
    };
  }
}
```

`ResourceLoader` 的 `roots` 顺序是全局 `agentDir` 在前、项目 `<cwd>/.pi` 在后。`reload` 依次扫描每个根目录：`extensions` 下 `.ts`、`.mjs`、`.js` 文件加入集合；`skills/<name>/SKILL.md` 解析元数据后按技能名放入 Map，同名后者覆盖前者，缺少 SKILL.md 的目录记入 diagnostics；`prompts/*.md` 取首个非空行作为描述放入 Map。系统提示 `SYSTEM.md` 与 `APPEND_SYSTEM.md` 都采用“后存在者覆盖”的规则。

`parseSkillMarkdown` 优先解析 front matter 的 name 与 description，没有 front matter 时取第一个一级标题后的首段作为描述。`renderPromptTemplate` 负责模板变量渲染。加载器不缓存结果，每次 `reload` 重新读磁盘，宿主可在文件变化时调用它实现热重载。诊断收集而非抛错是插件系统的通用原则：一个坏技能不应导致整个 Agent 无法启动。

### 动手验证

运行 `npm run demo:06`，确认扩展、技能、模板各自来源路径与覆盖结果；在 `examples/.pi/skills` 下新建一个缺少 SKILL.md 的目录，再次加载确认 diagnostics 增加一条。

### 自测题

1. 全局与项目存在同名技能时用哪个？

2. 技能目录缺少 SKILL.md 时会发生什么？

3. 为什么加载失败要用 diagnostics 而不是抛异常？

### 自测题答案

1. 项目级技能。

2. 记入 diagnostics，其他资源继续加载。

3. 单个资源损坏不应阻断整个系统启动，宿主可以展示诊断并继续运行。

## 第23章　包管理、资源分发与多模态输入

### 本章目标与前置

本章目标：了解真实 PI 的包管理与多模态输入处理，明确教学工程的边界。前置：第20–22章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| Pi package | 把扩展、技能、提示词、主题打包成可分享的 npm 或 git 资源 |
| 包管理器 | 负责安装、更新、解析依赖与登记资源路径的组件 |
| 多模态输入 | 图片、PDF 等非文本输入，需要转换为模型可消费的块 |
| 工具结果图片 | 工具返回的图片附件，需要在消息流中正确放置 |

### 23.1 真实 PI 的包与多模态

真实 PI 的 `core/package-manager.ts` 支持把扩展、技能、提示词模板与主题作为包通过 npm 或 git 安装，并登记到资源加载路径；这解决了“每个人本地放文件”无法团队共享的问题。多模态方面，`cli/file-processor.ts` 处理用户附加的文件，`utils/image-*` 负责图片缩放与格式转换，`utils/tool-result-images.ts` 把工具结果里的图片提取为附件块，`core/tools/read.ts` 读取图片文件时也会返回附件。核心原则是：文本与二进制分开处理，二进制转成模型支持的内容块，并在消息流中保持与工具结果的对应关系。

### 23.2 教学工程的边界与扩展方向

教学工程没有实现包管理器与图片处理，资源只从两个本地目录加载，工具结果只有文本块。补齐方向清晰：第一，在 `ResourceLoader` 的 roots 中加入已安装包提供的资源目录；第二，为 `TextContent` 增加图片块类型并在消息序列化时区分；第三，在 read 工具中按扩展名判断是否返回附件。这些都发生在资源层与工具层，不需要改 Loop。

### 动手验证

在 `examples/.pi` 下新增一个提示词模板并用 demo 06 的加载器确认它出现在清单中；阅读 `src/mini_pi/messages.ts` 的 content 类型定义，思考增加图片块需要改哪些地方。

### 自测题

1. Pi package 能打包哪些资源？

2. 为什么多模态内容要用内容块而不是字符串？

3. 增加图片块需要改 Loop 吗？

### 自测题答案

1. 扩展、技能、提示词模板与主题。

2. 二进制与文本结构不同，内容块能携带类型与元数据，便于模型适配与工具结果配对。

3. 不需要改循环逻辑，主要改消息类型、工具返回与模型适配层。

# 第七篇　扩展、安全与审批

## 第24章　扩展机制

### 本章目标与前置

本章目标：逐段理解 `extensions.ts` 的事件总线、工具与命令注册、故障隔离与热加载。前置：第10章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| ExtensionAPI | 扩展拿到的四类能力：on、registerTool、registerCommand、appendEntry |
| 事件拦截 | tool_call 返回 block 阻断执行，tool_result 返回新内容改写结果 |
| 故障隔离 | 扩展处理器抛错被捕获并记入 diagnostics，不影响主流程 |
| 热加载 | 用带时间戳的查询参数动态 import，绕过 ESM 模块缓存 |

### 24.1 扩展系统源码讲解

```
// ── src/mini_pi/extensions.ts（全文 167 行）
/**
 * 扩展系统（对照 pi-coding-agent 的 core/extensions）。
 *
 * 扩展是一个导出 `default function (pi: ExtensionAPI)` 的模块，可以获得四种能力：
 *   1. on(event, handler)      订阅生命周期事件（可拦截、可修改）；
 *   2. registerTool(tool)      注册模型可调用的新工具；
 *   3. registerCommand(name)   注册斜杠命令（/name args）；
 *   4. appendEntry(type, data) 持久化自定义状态。
 *
 * 本文件只实现“机制骨架”，事件名与官方保持一致的最常用子集。
 */

import * as path from 'node:path';
import { pathToFileURL } from 'node:url';
import type { TextContent, ToolCallContent } from './messages.ts';
import type { AgentTool, AgentToolResult } from './tools.ts';

export interface ExtensionContext {
  cwd: string;
  /** 宿主 UI 通道：TUI 里画对话框，RPC 里变成 extension_ui_request 事件，这里只做通知记录。 */
  ui: { notify(message: string, kind?: 'info' | 'warning' | 'error'): void };
}

export type ExtensionHandler = (event: any, ctx: ExtensionContext) => unknown;

export interface RegisteredCommand {
  name: string;
  description: string;
  handler: (args: string, ctx: ExtensionContext) => string | void | Promise<string | void>;
}

export interface ExtensionAPI {
  on(event: string, handler: ExtensionHandler): () => void;
  registerTool(tool: AgentTool): void;
  registerCommand(name: string, options: Omit<RegisteredCommand, 'name'>): void;
  appendEntry(customType: string, data?: unknown): void;
}

/** tool_call 事件的返回值：block 为 true 时，这次调用不会执行。 */
export interface ToolCallEventResult {
  block?: boolean;
  reason?: string;
}

/** tool_result 事件的返回值：改写最终的工具结果。 */
export interface ToolResultEventResult {
  content?: TextContent[];
  isError?: boolean;
}

export interface ExtensionEntry {
  customType: string;
  data?: unknown;
  at: number;
}

/** 管理所有已加载扩展的处理器、工具、命令与自定义条目。 */
export class ExtensionRunner {
  readonly handlers = new Map<string, ExtensionHandler[]>();
  readonly tools: AgentTool[] = [];
  readonly commands = new Map<string, RegisteredCommand>();
  readonly entries: ExtensionEntry[] = [];
  readonly notices: Array<{ message: string; kind: string }> = [];
  readonly context: ExtensionContext;
  /** 扩展加载过程中的错误（不抛给主流程）。 */
  readonly diagnostics: Array<{ path: string; error: string }> = [];

  constructor(options?: { cwd?: string }) {
    const cwd = options?.cwd ?? process.cwd();
    this.context = {
      cwd,
      ui: {
        notify: (message, kind = 'info') => {
          this.notices.push({ message, kind });
        },
      },
    };
  }

  /** 为单个扩展创建一个 API 句柄；事件处理器上会记录扩展名，便于诊断。 */
  createApi(extensionName = 'anonymous'): ExtensionAPI {
    return {
      on: (event, handler) => this.on(event, handler, extensionName),
      registerTool: (tool) => {
        if (this.tools.some((t) => t.name === tool.name)) {
          throw new Error(`扩展 ${extensionName} 注册了重名工具：${tool.name}`);
        }
        this.tools.push(tool);
      },
      registerCommand: (name, options) => {
        this.commands.set(name, { name, description: options.description, handler: options.handler });
      },
      appendEntry: (customType, data) => {
        this.entries.push({ customType, data, at: Date.now() });
      },
    };
  }

  on(event: string, handler: ExtensionHandler, extensionName = 'anonymous'): () => void {
    const wrapped: ExtensionHandler = async (payload, ctx) => {
      try {
        return await handler(payload, ctx);
      } catch (error) {
        this.diagnostics.push({ path: extensionName, error: `事件 ${event} 处理器抛错：${String(error)}` });
        return undefined;
      }
    };
    const list = this.handlers.get(event) ?? [];
    list.push(wrapped);
    this.handlers.set(event, list);
    return () => {
      const current = this.handlers.get(event);
      if (!current) return;
      const index = current.indexOf(wrapped);
      if (index >= 0) current.splice(index, 1);
    };
  }

  /** 依次调用某事件的所有处理器，返回最后一个非 undefined 的结果（用于拦截/改写语义）。 */
  async emit<T = unknown>(event: string, payload?: unknown): Promise<T | undefined> {
    const list = [...(this.handlers.get(event) ?? [])];
    let last: T | undefined;
    for (const handler of list) {
      const result = (await handler(payload, this.context)) as T | undefined;
      if (result !== undefined) last = result;
    }
    return last;
  }

  /** 解析“/命令 参数”形式的输入；不是已注册命令时返回 undefined。 */
  async runCommand(input: string): Promise<string | undefined> {
    if (!input.startsWith('/')) return undefined;
    const [head, ...rest] = input.slice(1).trim().split(/\s+/);
    const command = this.commands.get(head ?? '');
    if (!command) return undefined;
    const output = await command.handler(rest.join(' '), this.context);
    return output ?? '';
  }

  listCommands(): Array<{ name: string; description: string }> {
    return [...this.commands.values()].map((c) => ({ name: c.name, description: c.description }));
  }
}

/**
 * 加载一个扩展模块：动态 import，取 default 导出并调用。
 * 用文件 mtime 作为查询参数绕过 ESM 模块缓存，实现“改完扩展再 reload”。
 */
export async function loadExtensionFromFile(
  filePath: string,
  runner: ExtensionRunner,
): Promise<{ ok: boolean; error?: string }> {
  const name = path.basename(filePath);
  try {
    const mod = (await import(`${pathToFileURL(filePath).href}?t=${Date.now()}`)) as { default?: unknown };
    const factory = mod.default;
    if (typeof factory !== 'function') {
      throw new Error('扩展模块必须默认导出一个函数：(pi: ExtensionAPI) => void | Promise<void>');
    }
    await (factory as (api: ExtensionAPI) => unknown)(runner.createApi(name));
    return { ok: true };
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    runner.diagnostics.push({ path: filePath, error: message });
    return { ok: false, error: message };
  }
}
```

`ExtensionRunner` 维护四类注册表：handlers 按事件名保存处理器列表，tools 保存工具，commands 保存斜杠命令，entries 保存自定义条目，另有 notices 与 diagnostics。`createApi` 为单个扩展生成 API 句柄：注册工具时检查重名并抛错；注册命令存入 Map；`appendEntry` 记录时间戳；`on` 把处理器包装一层 try/catch，捕获异常后写入 diagnostics 并返回 undefined。

`emit` 按注册顺序依次调用处理器，返回最后一个非 undefined 的结果，这支持多个扩展叠加拦截：后注册且明确返回 block 的扩展生效。`runCommand` 解析 `/name args` 并调用命令处理器。`loadExtensionFromFile` 用 `pathToFileURL` 加时间戳查询参数动态导入，要求默认导出函数，加载失败不抛错，返回 ok 为 false 并写入 diagnostics。真实 PI 的扩展还支持 UI 交互、模型提供商注册、MCP 服务注册与更细粒度事件，教学工程保留最核心的拦截、注册、命令与记录四件事。

### 动手验证

运行 `npm run demo:05`，确认加载 permission-gate 扩展后工具从 4 个变为 5 个，`rm -rf build` 被拦截，`/gate` 与 `/audit` 不经过模型；在 `tests/extensions.test.ts` 中查看处理器抛错进入 diagnostics 的断言。

### 自测题

1. 扩展的四个能力入口是什么？

2. 为什么 `emit` 返回最后一个非 undefined 结果？

3. 热加载如何绕过 ESM 缓存？

### 自测题答案

1. on、registerTool、registerCommand、appendEntry。

2. 允许后注册的扩展覆盖先前扩展的拦截或改写决定。

3. 动态 import 时在 URL 后追加时间戳查询参数，使模块 URL 不同。

## 第25章　安全、信任与沙箱

### 本章目标与前置

本章目标：掌握工具层的路径边界与 tool_call 拦截写法，了解真实 PI 的信任与沙箱机制，并与 Deep Agents 的权限模型对照。前置：第15、24章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 项目信任 | 首次在某个目录运行时询问用户是否信任该项目及其配置 |
| 沙箱环境 | 用受限环境执行命令，限制文件与网络访问 |
| 输出守卫 | 检查或截断工具输出，防止异常内容进入上下文 |
| 权限规则 | 按路径与操作类型允许、拒绝或要求审批的规则 |

### 25.1 权限拦截扩展源码

```
// ── examples/.pi/extensions/permission-gate.ts（全文 66 行）
/**
 * 示例扩展：权限闸门（permission gate）。
 *
 * 这是一个真实的扩展模块，会被 `loadExtensionFromFile()` 动态 import：
 *   - 通过 `pi.on('tool_call')` 在工具执行前拦截危险的 bash 命令；
 *   - 通过 `pi.on('tool_execution_end')` 记录每次工具执行的结果，并 appendEntry 写入自定义条目；
 *   - 通过 `pi.registerTool()` 注册一个模型可调用的工具；
 *   - 通过 `pi.registerCommand()` 注册 `/gate`、`/audit` 两个斜杠命令。
 *
 * 注意：扩展模块只依赖 `ExtensionAPI` 类型，不 import 任何运行时实现，
 * 因此既可以加载到 mini_pi，也可以按同样的接口契约移植到真实 pi。
 */

import type { ExtensionAPI } from '../../../src/mini_pi/extensions.ts';

interface GateRule {
  pattern: RegExp;
  reason: string;
}

const GATE_RULES: GateRule[] = [
  { pattern: /\brm\s+-[a-z]*r[a-z]*f?\b/i, reason: '禁止递归删除（rm -r / rm -rf）' },
  { pattern: /\bmkfs(\.\w+)?\b/i, reason: '禁止格式化文件系统（mkfs）' },
  { pattern: /\b(shutdown|reboot|poweroff)\b/i, reason: '禁止关机 / 重启命令' },
  { pattern: /\bformat\s+[a-z]:/i, reason: '禁止格式化磁盘（format X:）' },
];

export default function permissionGate(pi: ExtensionAPI): void {
  // 扩展内部状态：同样注册进 runner 的命令共享这片闭包
  const auditLog: string[] = [];

  pi.on('tool_call', (event) => {
    if (event.toolCall.name !== 'bash') return undefined;
    const command = String(event.args.command ?? '');
    const hit = GATE_RULES.find((rule) => rule.pattern.test(command));
    if (hit) {
      return { block: true, reason: `权限闸门拦截：${hit.reason}` };
    }
    return undefined;
  });

  pi.on('tool_execution_end', (event) => {
    const verdict = event.isError ? '失败或被拦截' : '成功';
    auditLog.push(`${event.toolName} → ${verdict}`);
    pi.appendEntry('tool_audit', { toolName: event.toolName, isError: event.isError });
  });

  pi.registerTool({
    name: 'gate_rules',
    description: '列出权限闸门当前生效的拦截规则',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return { content: [{ type: 'text', text: GATE_RULES.map((rule) => rule.reason).join('；') }] };
    },
  });

  pi.registerCommand('gate', {
    description: '查看权限闸门状态',
    handler: () => `权限闸门：已启用；生效规则 ${GATE_RULES.length} 条：${GATE_RULES.map((r) => r.reason).join('；')}`,
  });

  pi.registerCommand('audit', {
    description: '查看本次会话的工具调用审计记录',
    handler: () => (auditLog.length === 0 ? '暂无工具调用记录' : `工具调用记录：\n${auditLog.join('\n')}`),
  });
}
```

该扩展在 `tool_call` 事件里检查工具名与命令内容，发现危险命令模式时返回 block 与原因。它演示了三个原则：第一，拦截发生在执行前，工具完全不会运行；第二，原因要具体，让模型知道如何改写；第三，所有被拦截与放行的调用都可以追加审计记录，便于追溯。扩展还注册了 `gate_rules` 工具让模型查询规则，以及 `/gate`、`/audit` 两个命令。

### 25.2 多层安全边界

完整的 Harness 安全至少四层。第一层是工作区路径限制，例如 `resolveInWorkspace` 拒绝越界路径；第二层是工具调用拦截，例如权限扩展阻断危险命令；第三层是执行环境隔离，真实 PI 支持项目信任与沙箱环境变量，在受限环境中运行 bash；第四层是输出检查，避免敏感信息或异常内容直接进入上下文。Deep Agents 把这套能力做成 `FilesystemPermission`：按 read 与 write 操作、路径通配规则声明 allow、deny、interrupt 三种模式，interrupt 会映射到 `HumanInTheLoopMiddleware` 的 `interrupt_on`。PI 没有固定权限中间件，用扩展与执行环境实现等价目标，灵活但需要自己保证覆盖完整。

### 动手验证

运行 `npm run demo:05`；修改 permission-gate 增加一条拦截规则（例如拦截 `curl`），重新加载扩展并观察 diagnostics 与拦截结果。

### 自测题

1. 安全边界为什么不能只写在系统提示里？

2. 说出 PI 安全边界的四层。

3. Deep Agents 的三种权限模式是什么？

### 自测题答案

1. 系统提示只是给模型的建议，模型可能忽略，约束必须在代码中强制执行。

2. 工作区路径限制、工具调用拦截、执行环境隔离、输出检查。

3. allow、deny、interrupt。

## 第26章　人机审批与交互

### 本章目标与前置

本章目标：理解工具执行前人工审批的流程，掌握用扩展实现审批请求与放行的方式，并与 Deep Agents 的 interrupt 机制对照。前置：第24、25章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 人机审批（HITL） | 高风险工具执行前暂停，等待人类批准或拒绝 |
| 审批单 | 包含工具名、参数、风险说明与请求编号的记录 |
| 放行令牌 | 审批通过后允许本次调用继续执行的凭据 |
| interrupt | 运行时暂停并保存状态，等待外部输入后恢复 |

### 26.1 审批流程

真实 PI 通过扩展拦截加交互界面确认实现审批：在 `tool_call` 事件中判断工具是否属于高风险类别（例如写文件、执行命令），需要审批时通过扩展 UI 向用户展示工具名与参数，等待用户选择允许或拒绝；同时把审批结果写入审计记录。教学工程中 `ExtensionContext.ui.notify` 只做通知记录，没有阻塞式交互，因此实现审批需要在扩展里增加一个“待审批表”：tool_call 遇到高风险调用时先登记待审批项并返回 block（原因写明等待审批）；用户通过斜杠命令 `/approve <编号>` 放行后，模型重新发起同一调用，扩展查到放行记录则放行并删除记录。

```
// 审批扩展示意
const approved = new Map<string, boolean>();
pi.on('tool_call', (event) => {
  if (!HIGH_RISK.has(event.toolCall.name)) return undefined;
  const key = `${event.toolCall.name}:${JSON.stringify(event.toolCall.arguments)}`;
  if (approved.get(key)) { approved.delete(key); return undefined; }
  pending.push(key);
  ctx.ui.notify(`待审批：${key}`, 'warning');
  return { block: true, reason: `等待人工审批，请运行 /approve ${pending.length} 后重试` };
});
pi.registerCommand('approve', { description: '批准一个待审批调用', handler: (args) => { ... } });
```

真实生产实现要更严格：审批单要有编号与过期时间，参数要做摘要防止被偷换，放行只能使用一次，审批记录要持久化。Deep Agents 的 `HumanInTheLoopMiddleware` 与 `interrupt_on` 把审批做成运行时中断：工具调用暂停，图状态保存，外部确认后恢复执行，不需要模型重新发起调用。两种方式都能达到目的，PI 路线依赖模型重试，Deep Agents 路线依赖运行时恢复。

### 动手验证

在 `examples/planning/` 旁新增审批扩展原型，注册 `/approve` 命令并拦截 `write`；用 MockLLM 剧本走一遍“调用被拦 → 命令放行 → 重新调用成功”。

### 自测题

1. PI 式审批与 interrupt 式审批最大的区别是什么？

2. 审批放行为什么只能使用一次？

3. 审批单至少要记录哪些信息？

### 自测题答案

1. PI 式审批拦截后由模型重新发起调用，interrupt 式审批暂停运行时状态并在确认后恢复执行。

2. 防止一次批准被重复用于多次危险调用。

3. 工具名、参数摘要、请求编号、时间与审批状态（以及审批人）。

# 第八篇　会话协议、可观测性与求职

## 第27章　会话操作与 headless 协议

### 本章目标与前置

本章目标：理解如何用 stdio、Socket 与多会话网关在外部驱动 PI，逐段了解 JSONL 分帧、协议类型、服务端、客户端、传输抽象与 CLI 入口。前置：第4、24章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| JSONL | 每行一条 JSON 的文本协议，以 LF 分帧 |
| Transport | 抽象传输接口：send、onLine、onClose、close |
| prompt 回执 | 长任务先返回 disposition 为 started 的响应，再用事件推送进度 |
| 网关 | 把多个客户端路由到多个会话 Agent 的本地 Socket 服务 |

### 27.1 JSONL 分帧与协议

```
// ── src/rpc/jsonl.ts（全文 54 行）
/**
 * JSONL 分帧（对照 pi-coding-agent/src/modes/rpc/jsonl.ts）。
 *
 * 关键点：分帧只认 LF（\n）。Node 的 readline 会把 U+2028 / U+2029 也当换行，
 * 而这两个字符在 JSON 字符串里是合法的，会被错误切行——所以官方刻意手写分帧。
 */

import { StringDecoder } from 'node:string_decoder';
import type { Readable } from 'node:stream';

/** 序列化一条严格 JSONL 记录：JSON + LF。 */
export function serializeJsonLine(value: unknown): string {
  return `${JSON.stringify(value)}\n`;
}

/**
 * 给一个可读流挂上逐行读取器。返回一个解绑函数。
 * 用 StringDecoder 处理“多字节 UTF-8 字符被拆在两个 chunk 之间”的情况。
 */
export function attachJsonlLineReader(stream: Readable, onLine: (line: string) => void): () => void {
  const decoder = new StringDecoder('utf8');
  let buffer = '';

  const emitLine = (line: string) => {
    onLine(line.endsWith('\r') ? line.slice(0, -1) : line);
  };

  const onData = (chunk: string | Buffer) => {
    const text = typeof chunk === 'string' ? chunk : decoder.write(chunk);
    // 只扫描新到达的文本，超长行分多个 chunk 到达时不会被反复重扫
    let start = 0;
    for (let newlineIndex = text.indexOf('\n'); newlineIndex !== -1; newlineIndex = text.indexOf('\n', start)) {
      const line = buffer + text.slice(start, newlineIndex);
      buffer = '';
      start = newlineIndex + 1;
      emitLine(line);
    }
    buffer += text.slice(start);
  };

  const onEnd = () => {
    const line = buffer + decoder.end();
    buffer = '';
    if (line.length > 0) emitLine(line);
  };

  stream.on('data', onData);
  stream.on('end', onEnd);

  return () => {
    stream.off('data', onData);
    stream.off('end', onEnd);
  };
}
// ── src/rpc/protocol.ts（全文 57 行）
/**
 * RPC 协议类型（对照 pi-coding-agent/src/modes/rpc/rpc-types.ts 的最小子集）。
 *
 * 三类消息共用一条管道：
 *   命令（客户端 → 服务端）：{ id?, type: 'prompt' | 'steer' | ..., ...payload }
 *   响应（服务端 → 客户端）：{ id?, type: 'response', command, success, data? / error? }
 *   事件（服务端 → 客户端）：AgentEvent，无 id，按发生顺序流式推送
 */

import type { AgentEvent } from '../mini_pi/events.ts';
import type { AgentMessage } from '../mini_pi/messages.ts';

export type RpcCommand =
  | { id?: string; type: 'prompt'; message: string }
  | { id?: string; type: 'steer'; message: string }
  | { id?: string; type: 'follow_up'; message: string }
  | { id?: string; type: 'abort' }
  | { id?: string; type: 'clear_queue' }
  | { id?: string; type: 'get_state' }
  | { id?: string; type: 'get_messages' }
  | { id?: string; type: 'get_commands' }
  | { id?: string; type: 'get_last_assistant_text' }
  | { id?: string; type: 'set_session_name'; name: string }
  | { id?: string; type: 'shutdown' };

export type RpcCommandType = RpcCommand['type'];

export interface RpcSessionState {
  model: { id: string; provider: string };
  isStreaming: boolean;
  sessionName?: string;
  messageCount: number;
  pendingMessageCount: number;
}

export type RpcResponse =
  | { id?: string; type: 'response'; command: string; success: true; data?: unknown }
  | { id?: string; type: 'response'; command: string; success: false; error: string };

/** 服务端推给客户端的事件 = Agent 内核事件 + 两类 RPC 层事件。 */
export type RpcServerEvent =
  | AgentEvent
  /** 一次运行彻底结束（内核事件，RPC 客户端以它判断空闲）。 */
  | { type: 'agent_settled' }
  /** 斜杠命令的输出。 */
  | { type: 'command_output'; output: string }
  /** RPC 层错误（命令行无法解析、命令执行抛错等），不是模型错误。 */
  | { type: 'rpc_error'; command?: string; message: string };

export interface RpcCommandInfo {
  name: string;
  description: string;
}

export interface RpcTranscript {
  messages: AgentMessage[];
}
```

JSONL 分帧不能使用 readline，因为 readline 会把 U+2028 与 U+2029 当换行，而这两个字符在 JSON 字符串中合法。`serializeJsonLine` 只追加 LF；分帧器只认 LF，并使用 `StringDecoder` 处理多字节 UTF-8 被 chunk 拆分的情况。协议三类消息：客户端命令带 `type` 与请求 id；服务端响应 `type: 'response'` 并带 `command`、`success` 与 `id`；服务端事件没有 id，由客户端按类型分派。

### 27.2 服务端与客户端

```
// ── src/rpc/rpc_server.ts（全文 180 行）
/**
 * RPC 服务端（对照 pi-coding-agent/src/modes/rpc/rpc-mode.ts）。
 *
 * 协议：一行一条 JSON。命令从客户端来，响应与事件往客户端去。
 * 关键语义：
 *   1. prompt 是异步的：先回执 { disposition: 'started' }，事件随后流式推送；
 *   2. 所有 Agent 事件原样转发（agent_start / message_* / tool_execution_* / agent_end / agent_settled）；
 *   3. 单条命令出错只回 error 响应，不切断连接；
 *   4. 命令分发逻辑（handleAgentCommand）与传输方式解耦，Gateway 也复用它。
 */

import type { Agent } from '../mini_pi/agent.ts';
import type { AgentEvent } from '../mini_pi/events.ts';
import { serializeJsonLine } from './jsonl.ts';
import type { RpcCommand, RpcResponse, RpcSessionState } from './protocol.ts';
import type { Transport } from './transport.ts';

export interface RpcServerOptions {
  sessionName?: string;
}

export interface RpcServerHandle {
  close(): void;
}

/** 命令执行环境：把“对一个 Agent 执行命令并把结果写回”所需的东西收拢在一起。 */
export interface CommandEnv {
  agent: Agent;
  /** 写出一条响应或事件（stdin/stdout 服务端写回同一传输；网关写到发起方连接）。 */
  output: (obj: unknown) => void;
  getSessionName: () => string | undefined;
  setSessionName: (name: string) => void;
  /** 收到 shutdown 命令时的回调。 */
  onShutdown?: () => void;
}

export function buildSessionState(agent: Agent, sessionName: string | undefined): RpcSessionState {
  return {
    model: { id: agent.state.model.id, provider: agent.state.model.provider },
    isStreaming: agent.isStreaming,
    ...(sessionName !== undefined ? { sessionName } : {}),
    messageCount: agent.getMessages().length,
    pendingMessageCount: agent.steeringQueue.length + agent.followUpQueue.length,
  };
}

const ok = (id: string | undefined, command: string, data?: unknown): RpcResponse =>
  data === undefined
    ? { id, type: 'response', command, success: true }
    : { id, type: 'response', command, success: true, data };
const fail = (id: string | undefined, command: string, message: string): RpcResponse => ({
  id,
  type: 'response',
  command,
  success: false,
  error: message,
});

/** 分发一条命令；返回 undefined 表示“响应已由异步路径（prompt 回执）发出”。 */
export async function handleAgentCommand(command: RpcCommand, env: CommandEnv): Promise<RpcResponse | undefined> {
  const { agent, output } = env;
  const id = command.id;
  switch (command.type) {
    case 'prompt': {
      if (agent.isStreaming) return fail(id, 'prompt', '当前有任务正在执行，请先 abort 或改用 steer/follow_up');
      // 先回执，再真正启动：保证客户端在事件洪流之前先拿到响应
      output(ok(id, 'prompt', { disposition: 'started' }));
      queueMicrotask(() => {
        agent
          .prompt(command.message)
          .then((result) => {
            if (result.commandOutput !== undefined) output({ type: 'command_output', output: result.commandOutput });
          })
          .catch((error: unknown) => {
            output({ type: 'rpc_error', command: 'prompt', message: error instanceof Error ? error.message : String(error) });
          });
      });
      return undefined;
    }
    case 'steer': {
      agent.steer(command.message);
      return ok(id, 'steer', { disposition: 'queued' });
    }
    case 'follow_up': {
      agent.followUp(command.message);
      return ok(id, 'follow_up', { disposition: 'queued' });
    }
    case 'abort': {
      agent.abort();
      return ok(id, 'abort');
    }
    case 'clear_queue': {
      return ok(id, 'clear_queue', agent.clearQueue());
    }
    case 'get_state': {
      return ok(id, 'get_state', buildSessionState(agent, env.getSessionName()));
    }
    case 'get_messages': {
      return ok(id, 'get_messages', { messages: agent.getMessages() });
    }
    case 'get_commands': {
      return ok(id, 'get_commands', { commands: agent.extensions?.listCommands() ?? [] });
    }
    case 'get_last_assistant_text': {
      return ok(id, 'get_last_assistant_text', { text: agent.getLastAssistantText() });
    }
    case 'set_session_name': {
      env.setSessionName(command.name);
      return ok(id, 'set_session_name');
    }
    case 'shutdown': {
      // 先回执，再由调用方决定何时关闭（延迟到响应写出之后）
      if (env.onShutdown) setTimeout(env.onShutdown, 0);
      return ok(id, 'shutdown');
    }
    default: {
      const unknownType = (command as { type?: string }).type;
      return fail(id, String(unknownType), `未知命令: ${String(unknownType)}`);
    }
  }
}

/** 把一个 Agent 接到任意 Transport 上，得到一个完整的 RPC 服务端。 */
export function createRpcServer(agent: Agent, transport: Transport, options: RpcServerOptions = {}): RpcServerHandle {
  let sessionName = options.sessionName;
  const output = (obj: unknown): void => transport.send(serializeJsonLine(obj));
  let closed = false;

  // ① 先订阅：Agent 的每个内核事件都变成一行 JSON 事件
  const unsubscribe = agent.subscribe((event: AgentEvent) => {
    output(event);
  });

  const env: CommandEnv = {
    agent,
    output,
    getSessionName: () => sessionName,
    setSessionName: (name) => {
      sessionName = name;
    },
    onShutdown: () => close(),
  };

  transport.onLine((line) => {
    let parsed: unknown;
    try {
      parsed = JSON.parse(line);
    } catch {
      output({ type: 'rpc_error', message: `无法解析 JSON 行: ${line.slice(0, 80)}` });
      return;
    }
    if (typeof parsed !== 'object' || parsed === null || !('type' in parsed)) {
      output({ type: 'rpc_error', message: '命令必须是带 type 字段的 JSON 对象' });
      return;
    }
    const command = parsed as RpcCommand;
    void (async () => {
      try {
        const response = await handleAgentCommand(command, env);
        if (response) output(response);
      } catch (error) {
        output({
          type: 'rpc_error',
          command: command.type,
          message: error instanceof Error ? error.message : String(error),
        });
      }
    })();
  });

  function close(): void {
    if (closed) return;
    closed = true;
    unsubscribe();
    transport.close();
  }
  transport.onClose(close);

  return { close };
}
// ── src/rpc/client.ts（全文 273 行）
/**
 * RPC 客户端（对照 pi-coding-agent/src/modes/rpc/rpc-client.ts）。
 *
 * 同一根管道上混跑三类消息，客户端靠两个字段区分：
 *   - 有 id 且 type === 'response'：是对某个请求的响应，按 id 找回 Promise；
 *   - 其余：是服务端事件，按顺序分发给订阅者。
 * 请求超时、连接关闭、子进程退出都会 reject 所有挂起请求，不会让调用方永远挂着。
 */

import { spawn, type ChildProcess } from 'node:child_process';
import { serializeJsonLine } from './jsonl.ts';
import type { RpcCommand, RpcCommandInfo, RpcResponse, RpcServerEvent, RpcSessionState } from './protocol.ts';
import { connectSocket, streamTransport, type SocketAddress, type Transport } from './transport.ts';

export type RpcEventListener = (event: RpcServerEvent) => void;

type CommandBody = RpcCommand extends infer T ? (T extends RpcCommand ? Omit<T, 'id'> : never) : never;

export class ProtocolClient {
  protected readonly transport: Transport;
  readonly #pending = new Map<string, { resolve: (r: RpcResponse) => void; reject: (e: Error) => void; timer: NodeJS.Timeout }>();
  readonly #listeners: RpcEventListener[] = [];
  #requestId = 0;
  #closedError: Error | null = null;

  constructor(transport: Transport) {
    this.transport = transport;
    transport.onLine((line) => this.#handleLine(line));
    transport.onClose(() => this.#failPending(new Error('RPC 连接已关闭')));
  }

  /** 订阅服务端事件；返回取消订阅函数。 */
  onEvent(listener: RpcEventListener): () => void {
    this.#listeners.push(listener);
    return () => {
      const index = this.#listeners.indexOf(listener);
      if (index >= 0) this.#listeners.splice(index, 1);
    };
  }

  protected send(command: CommandBody, timeoutMs = 10000): Promise<RpcResponse> {
    if (this.#closedError) return Promise.reject(this.#closedError);
    const id = `req_${++this.#requestId}`;
    const full = { ...command, id } as RpcCommand;
    return new Promise<RpcResponse>((resolve, reject) => {
      const timer = setTimeout(() => {
        this.#pending.delete(id);
        reject(new Error(`等待 ${command.type} 响应超时（${timeoutMs}ms）`));
      }, timeoutMs);
      this.#pending.set(id, { resolve, reject, timer });
      try {
        this.transport.send(serializeJsonLine(full));
      } catch (error) {
        clearTimeout(timer);
        this.#pending.delete(id);
        reject(error instanceof Error ? error : new Error(String(error)));
      }
    });
  }

  #handleLine(line: string): void {
    let data: unknown;
    try {
      data = JSON.parse(line);
    } catch {
      return; // 非 JSON 行直接忽略
    }
    if (typeof data !== 'object' || data === null) return;
    const message = data as { type?: string; id?: string };
    if (message.type === 'response' && message.id && this.#pending.has(message.id)) {
      const pending = this.#pending.get(message.id)!;
      this.#pending.delete(message.id);
      clearTimeout(pending.timer);
      pending.resolve(data as RpcResponse);
      return;
    }
    // 事件：遍历快照，避免回调里取消订阅影响后续派发
    for (const listener of [...this.#listeners]) listener(data as RpcServerEvent);
  }

  #failPending(error: Error): void {
    this.#closedError = error;
    for (const pending of this.#pending.values()) {
      clearTimeout(pending.timer);
      pending.reject(error);
    }
    this.#pending.clear();
  }

  protected static unwrap<T>(response: RpcResponse): T {
    if (!response.success) throw new Error(response.error);
    return response.data as T;
  }

  // ───────────── 命令封装 ─────────────

  /** 发送任意命令（含网关层的 attach / list_sessions 等扩展命令）并解包 data。 */
  async request<T = unknown>(command: { type: string } & Record<string, unknown>, timeoutMs = 10000): Promise<T> {
    const response = await this.send(command as unknown as CommandBody, timeoutMs);
    return ProtocolClient.unwrap<T>(response);
  }

  async prompt(message: string): Promise<void> {
    await this.send({ type: 'prompt', message });
  }

  async steer(message: string): Promise<void> {
    await this.send({ type: 'steer', message });
  }

  async followUp(message: string): Promise<void> {
    await this.send({ type: 'follow_up', message });
  }

  async abort(): Promise<void> {
    await this.send({ type: 'abort' });
  }

  async clearQueue(): Promise<{ steering: string[]; followUp: string[] }> {
    return ProtocolClient.unwrap(await this.send({ type: 'clear_queue' }));
  }

  async getState(): Promise<RpcSessionState> {
    return ProtocolClient.unwrap(await this.send({ type: 'get_state' }));
  }

  async getMessages(): Promise<unknown[]> {
    return ProtocolClient.unwrap<{ messages: unknown[] }>(await this.send({ type: 'get_messages' })).messages;
  }

  async getCommands(): Promise<RpcCommandInfo[]> {
    return ProtocolClient.unwrap<{ commands: RpcCommandInfo[] }>(await this.send({ type: 'get_commands' })).commands;
  }

  async getLastAssistantText(): Promise<string | null> {
    return ProtocolClient.unwrap<{ text: string | null }>(await this.send({ type: 'get_last_assistant_text' })).text;
  }

  async setSessionName(name: string): Promise<void> {
    await this.send({ type: 'set_session_name', name });
  }

  async shutdown(): Promise<void> {
    try {
      await this.send({ type: 'shutdown' });
    } catch {
      // 对端可能已先断开，忽略
    }
  }

  // ───────────── 等待辅助 ─────────────

  /** 等待服务端进入空闲：收到 agent_settled 即返回。 */
  waitForIdle(timeoutMs = 15000): Promise<void> {
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        unsubscribe();
        reject(new Error(`等待空闲超时（${timeoutMs}ms）`));
      }, timeoutMs);
      const unsubscribe = this.onEvent((event) => {
        if (event.type === 'agent_settled') {
          clearTimeout(timer);
          unsubscribe();
          resolve();
        }
      });
    });
  }

  /** 收集事件直到 agent_settled。 */
  collectEvents(timeoutMs = 15000): Promise<RpcServerEvent[]> {
    return new Promise((resolve, reject) => {
      const events: RpcServerEvent[] = [];
      const timer = setTimeout(() => {
        unsubscribe();
        reject(new Error(`收集事件超时（${timeoutMs}ms）`));
      }, timeoutMs);
      const unsubscribe = this.onEvent((event) => {
        events.push(event);
        if (event.type === 'agent_settled') {
          clearTimeout(timer);
          unsubscribe();
          resolve(events);
        }
      });
    });
  }

  /** 发一条 prompt 并等到运行结束，返回期间的全部事件。 */
  async promptAndWait(message: string, timeoutMs = 15000): Promise<RpcServerEvent[]> {
    const eventsPromise = this.collectEvents(timeoutMs);
    await this.prompt(message);
    return eventsPromise;
  }

  close(): void {
    this.transport.close();
  }
}

// ─────────────────────────────── stdio 子进程客户端 ───────────────────────────────

export interface StdioRpcClientOptions {
  /** 要运行的 CLI 入口（src/cli/main.ts）。 */
  cliPath: string;
  /** 入口参数，默认 ['rpc']。 */
  args?: string[];
  cwd?: string;
  env?: Record<string, string>;
  /** 额外传给 node 的参数，例如 TypeScript 教学工程的 --experimental-strip-types。 */
  nodeArgs?: string[];
}

export class StdioRpcClient extends ProtocolClient {
  readonly child: ChildProcess;
  #stderr = '';

  /** 对应官方 RpcClient.start()：spawn 子进程，并把它的 stdout/stdin 当成传输层。 */
  static start(options: StdioRpcClientOptions): StdioRpcClient {
    const nodeArgs = options.nodeArgs ?? [];
    const child = spawn(process.execPath, [...nodeArgs, options.cliPath, ...(options.args ?? ['rpc'])], {
      cwd: options.cwd,
      env: { ...process.env, ...(options.env ?? {}) },
      stdio: ['pipe', 'pipe', 'pipe'],
      windowsHide: true,
    });
    const client = new StdioRpcClient(child, streamTransport(child.stdout!, child.stdin!));
    child.stderr?.on('data', (chunk: Buffer) => {
      client.#stderr += chunk.toString();
    });
    child.on('error', (error) => {
      client.#failWith(new Error(`RPC 子进程启动失败: ${error.message}. stderr: ${client.#stderr}`));
    });
    child.on('exit', (code, signal) => {
      client.#failWith(new Error(`RPC 子进程退出 (code=${code}, signal=${signal}). stderr: ${client.#stderr}`));
    });
    return client;
  }

  private constructor(child: ChildProcess, transport: Transport) {
    super(transport);
    this.child = child;
  }

  #failWith(error: Error): void {
    // 通过关闭传输层触发基类的失败路径（会 reject 全部挂起请求）
    (this.transport as unknown as { close: () => void }).close();
    if (this.child.exitCode === null && !this.child.killed) this.child.kill();
    void error;
  }

  getStderr(): string {
    return this.#stderr;
  }

  override close(): void {
    if (this.child.exitCode === null) this.child.kill();
    super.close();
  }
}

// ─────────────────────────────── Socket 客户端 ───────────────────────────────

export class SocketRpcClient extends ProtocolClient {
  static async connect(address: SocketAddress): Promise<SocketRpcClient> {
    const transport = await connectSocket(address);
    return new SocketRpcClient(transport);
  }

  constructor(transport: Transport) {
    super(transport);
  }
}
```

RpcServer 把 Agent 的事件转发成协议事件。`prompt` 命令先返回 started 回执，再用 `queueMicrotask` 启动 `agent.prompt`，避免长任务阻塞响应；事件以 `agent_settled` 作为结束信号。`shutdown` 先回执再关闭传输。ProtocolClient 维护 pending 请求表与超时定时器，连接关闭时拒绝全部挂起请求；`promptAndWait` 先注册事件收集器再发命令，避免快速模型在订阅前就推完事件。

### 27.3 传输抽象、网关与 CLI

```
// ── src/rpc/transport.ts（全文 180 行）
/**
 * Transport 抽象（教学增强）：官方 PI 的 RPC 把读写绑死在 stdin/stdout 上，
 * 这里把“一行进、一行出”抽成接口，让同一套协议跑在三种传输上：
 *   - stdio：本机子进程管道（忠实复刻官方形态）
 *   - unix / pipe：POSIX domain socket、Windows 命名管道（\\.\pipe\...）
 *   - tcp：127.0.0.1 回环端口（兜底，任何平台可用）
 */

import * as fs from 'node:fs/promises';
import net from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { Readable, Writable } from 'node:stream';
import { attachJsonlLineReader } from './jsonl.ts';

export interface Transport {
  /** 发送一整行（必须已带换行符）。 */
  send(line: string): void;
  /** 注册“收到一行”的回调（可能多次调用，都生效）。 */
  onLine(handler: (line: string) => void): void;
  /** 注册“连接关闭”的回调。 */
  onClose(handler: () => void): void;
  close(): void;
}

export type SocketAddress =
  | { kind: 'pipe'; name: string }
  | { kind: 'unix'; path: string }
  | { kind: 'tcp'; host: string; port: number };

let counter = 0;

/** 生成一个本机可用的默认地址：Windows 用命名管道，其余平台用 Unix domain socket。 */
export function defaultAddress(prefix = 'pi-rpc'): SocketAddress {
  const id = `${prefix}-${process.pid}-${(counter++).toString(36)}`;
  if (process.platform === 'win32') {
    return { kind: 'pipe', name: `\\\\.\\pipe\\${id}` };
  }
  return { kind: 'unix', path: join(tmpdir(), `${id}.sock`) };
}

export function addressToString(address: SocketAddress): string {
  if (address.kind === 'tcp') return `tcp://${address.host}:${address.port}`;
  return address.kind === 'pipe' ? address.name : address.path;
}

function listenArgs(address: SocketAddress): [string | number, string | number | undefined] {
  if (address.kind === 'tcp') return [address.port, address.host];
  return [address.kind === 'pipe' ? address.name : address.path, undefined];
}

function connectArgs(address: SocketAddress): [number, string] | [string] {
  if (address.kind === 'tcp') return [address.port, address.host];
  return [address.kind === 'pipe' ? address.name : address.path];
}

/** 把“可读流 + 可写流”包装成 Transport（stdio 或任意管道）。 */
export function streamTransport(readable: Readable, writable: Writable): Transport {
  const lineHandlers: Array<(line: string) => void> = [];
  const closeHandlers: Array<() => void> = [];
  const detach = attachJsonlLineReader(readable, (line) => {
    for (const handler of [...lineHandlers]) handler(line);
  });
  // 关闭通知只触发一次：无论是对端关闭（end）还是本端主动 close()
  let closed = false;
  const notifyClose = () => {
    if (closed) return;
    closed = true;
    for (const handler of [...closeHandlers]) handler();
  };
  readable.once('end', notifyClose);

  return {
    send: (line) => {
      writable.write(line);
    },
    onLine: (handler) => {
      lineHandlers.push(handler);
    },
    onClose: (handler) => {
      closeHandlers.push(handler);
    },
    close: () => {
      detach();
      readable.off('end', notifyClose);
      writable.end();
      notifyClose();
    },
  };
}

/** 把一个 TCP 连接（或命名管道连接）包装成 Transport。 */
export function socketTransport(socket: net.Socket): Transport {
  const lineHandlers: Array<(line: string) => void> = [];
  const closeHandlers: Array<() => void> = [];
  const detach = attachJsonlLineReader(socket, (line) => {
    for (const handler of [...lineHandlers]) handler(line);
  });
  socket.on('close', () => {
    detach();
    for (const handler of [...closeHandlers]) handler();
  });
  // 必须挂 error 监听，否则对端异常断开会导致本进程未捕获异常
  socket.on('error', () => {});

  return {
    send: (line) => {
      if (!socket.destroyed) socket.write(line);
    },
    onLine: (handler) => {
      lineHandlers.push(handler);
    },
    onClose: (handler) => {
      closeHandlers.push(handler);
    },
    close: () => {
      detach();
      socket.destroy();
    },
  };
}

export interface SocketServerHandle {
  address: SocketAddress;
  close(): Promise<void>;
}

/** 监听一个本机 Socket 地址，每来一个连接就产出一个 Transport。 */
export async function listenSocket(
  address: SocketAddress,
  onConnection: (transport: Transport) => void,
): Promise<SocketServerHandle> {
  const server = net.createServer((socket) => {
    onConnection(socketTransport(socket));
  });
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    const [portOrPath, host] = listenArgs(address);
    if (typeof portOrPath === 'string') {
      server.listen(portOrPath, () => resolve());
    } else {
      server.listen(portOrPath, host as string, () => resolve());
    }
  });

  let actual = address;
  if (address.kind === 'tcp') {
    const info = server.address();
    if (info && typeof info === 'object') actual = { kind: 'tcp', host: address.host, port: info.port };
  }

  return {
    address: actual,
    close: async () => {
      await new Promise<void>((resolve) => server.close(() => resolve()));
      if (actual.kind === 'unix') {
        await fs.unlink(actual.path).catch(() => {});
      }
    },
  };
}

/** 连接到 Socket 服务端，得到 Transport。 */
export async function connectSocket(address: SocketAddress): Promise<Transport> {
  const socket = await new Promise<net.Socket>((resolve, reject) => {
    const args = connectArgs(address);
    const s = args.length === 2 ? net.connect(args[0], args[1]) : net.connect(args[0]);
    const onError = (error: Error) => {
      s.off('connect', onConnect);
      reject(error);
    };
    const onConnect = () => {
      s.off('error', onError);
      resolve(s);
    };
    s.once('error', onError);
    s.once('connect', onConnect);
  });
  return socketTransport(socket);
}
// ── src/rpc/gateway.ts（全文 162 行）
/**
 * 网关模式（教学增强）：把“单会话 RPC 子进程”升级成“多会话、多客户端共享的服务”。
 *
 * 路由规则：
 *   - 每个客户端连接先挂到 defaultSessionId（或上次 attach 的会话）；
 *   - attach 命令可切换到任意 sessionId，会话不存在时用 createAgent 创建；
 *   - 命令的响应只回给发起方；Agent 事件则广播给该会话的全部订阅者；
 *   - 不同会话之间完全隔离（各自的 messages / isStreaming / 队列）。
 */

import type { Agent } from '../mini_pi/agent.ts';
import { serializeJsonLine } from './jsonl.ts';
import type { RpcCommand } from './protocol.ts';
import { handleAgentCommand, type CommandEnv } from './rpc_server.ts';
import { listenSocket, type SocketAddress, type SocketServerHandle, type Transport } from './transport.ts';

export interface GatewayOptions {
  /** 按会话 id 创建 Agent；同一 id 只会调用一次。 */
  createAgent: (sessionId: string) => Agent;
  defaultSessionId?: string;
}

export type GatewayCommand = RpcCommand | { id?: string; type: 'attach'; sessionId: string } | { id?: string; type: 'list_sessions' };

interface ClientConn {
  id: number;
  transport: Transport;
  sessionId: string;
}

interface GatewaySession {
  id: string;
  agent: Agent;
  subscribers: Set<ClientConn>;
  unsubscribe: () => void;
}

export class Gateway {
  readonly sessions = new Map<string, GatewaySession>();
  readonly #clients = new Map<number, ClientConn>();
  readonly #options: GatewayOptions;
  #nextClientId = 1;
  #server: SocketServerHandle | null = null;
  #closed = false;

  constructor(options: GatewayOptions) {
    this.#options = options;
  }

  get address(): SocketAddress | null {
    return this.#server?.address ?? null;
  }

  async listen(address: SocketAddress): Promise<SocketServerHandle> {
    this.#server = await listenSocket(address, (transport) => this.#onConnection(transport));
    return this.#server;
  }

  #onConnection(transport: Transport): void {
    const conn: ClientConn = {
      id: this.#nextClientId++,
      transport,
      sessionId: this.#options.defaultSessionId ?? 'default',
    };
    this.#clients.set(conn.id, conn);
    this.#join(conn);
    transport.onLine((line) => {
      void this.#handleLine(conn, line);
    });
    transport.onClose(() => this.#leave(conn));
  }

  #ensureSession(id: string): GatewaySession {
    const existing = this.sessions.get(id);
    if (existing) return existing;
    const agent = this.#options.createAgent(id);
    const session: GatewaySession = { id, agent, subscribers: new Set(), unsubscribe: () => {} };
    // 广播：这个会话产生的所有事件推给挂在该会话上的每一个客户端
    session.unsubscribe = agent.subscribe((event) => {
      const line = serializeJsonLine(event);
      for (const client of [...session.subscribers]) client.transport.send(line);
    });
    this.sessions.set(id, session);
    return session;
  }

  #join(conn: ClientConn): void {
    this.#ensureSession(conn.sessionId).subscribers.add(conn);
  }

  #leave(conn: ClientConn): void {
    this.sessions.get(conn.sessionId)?.subscribers.delete(conn);
    this.#clients.delete(conn.id);
  }

  async #handleLine(conn: ClientConn, line: string): Promise<void> {
    const reply = (obj: unknown): void => conn.transport.send(serializeJsonLine(obj));
    let parsed: unknown;
    try {
      parsed = JSON.parse(line);
    } catch {
      reply({ type: 'rpc_error', message: `无法解析 JSON 行: ${line.slice(0, 80)}` });
      return;
    }
    if (typeof parsed !== 'object' || parsed === null || !('type' in parsed)) {
      reply({ type: 'rpc_error', message: '命令必须是带 type 字段的 JSON 对象' });
      return;
    }
    const command = parsed as GatewayCommand;

    // 网关层命令：切会话
    if (command.type === 'attach') {
      const old = this.sessions.get(conn.sessionId);
      old?.subscribers.delete(conn);
      conn.sessionId = command.sessionId;
      this.#join(conn);
      const session = this.#ensureSession(command.sessionId);
      reply({
        id: command.id,
        type: 'response',
        command: 'attach',
        success: true,
        data: { sessionId: command.sessionId, messageCount: session.agent.getMessages().length },
      });
      return;
    }
    if (command.type === 'list_sessions') {
      reply({
        id: command.id,
        type: 'response',
        command: 'list_sessions',
        success: true,
        data: { sessions: [...this.sessions.keys()], clients: this.#clients.size },
      });
      return;
    }

    // 其余命令路由到当前会话的 Agent；响应回发起方，事件由订阅广播
    const session = this.#ensureSession(conn.sessionId);
    const env: CommandEnv = {
      agent: session.agent,
      output: reply,
      getSessionName: () => session.id,
      setSessionName: () => {},
    };
    try {
      const response = await handleAgentCommand(command, env);
      if (response) reply(response);
    } catch (error) {
      reply({ type: 'rpc_error', command: command.type, message: error instanceof Error ? error.message : String(error) });
    }
  }

  async close(): Promise<void> {
    if (this.#closed) return;
    this.#closed = true;
    for (const session of this.sessions.values()) session.unsubscribe();
    for (const client of [...this.#clients.values()]) client.transport.close();
    this.#clients.clear();
    if (this.#server) await this.#server.close();
  }
}
// ── src/cli/main.ts（全文 81 行）
/**
 * 命令行入口（代替官方 pi-tui 的 TUI，聚焦 runtime 与 RPC 机制）。
 *
 * 用法：
 *   node --experimental-strip-types src/cli/main.ts rpc            # stdio JSONL RPC 服务端（官方形态）
 *   node --experimental-strip-types src/cli/main.ts rpc-socket     # 命名管道 / Unix socket / TCP 服务端
 *   node --experimental-strip-types src/cli/main.ts chat           # 极简交互式对话
 */

import * as readline from 'node:readline';
import { Agent, EchoLLM, createDefaultTools, createModel } from '../mini_pi/index.ts';
import { createRpcServer } from '../rpc/rpc_server.ts';
import { addressToString, defaultAddress, listenSocket, streamTransport } from '../rpc/transport.ts';

function buildAgent(): Agent {
  const llm = new EchoLLM();
  return new Agent({
    streamFn: llm.streamFn,
    model: createModel({ id: 'echo-1', name: 'Echo Model' }),
    tools: createDefaultTools(process.cwd()),
  });
}

async function runStdioRpc(): Promise<void> {
  const agent = buildAgent();
  const transport = streamTransport(process.stdin, process.stdout);
  createRpcServer(agent, transport, { sessionName: 'stdio' });
  // 服务端常驻：收到 shutdown 或 stdin 关闭（父进程退出）时 transport 触发 close
  await new Promise<void>((resolve) => {
    transport.onClose(() => resolve());
  });
  // 暂停 stdin，释放最后一个可能阻止进程退出的句柄
  process.stdin.pause();
}

async function runSocketRpc(): Promise<void> {
  const agent = buildAgent();
  const server = await listenSocket(defaultAddress('pi-cli'), (transport) => {
    createRpcServer(agent, transport, { sessionName: 'socket' });
  });
  // 第一行是机器可读的监听地址，其余日志不要写 stdout
  process.stdout.write(`LISTEN ${addressToString(server.address)}\n`);
  await new Promise<void>(() => {});
}

async function runChat(): Promise<void> {
  const llm = new EchoLLM('mini_pi');
  const agent = new Agent({ streamFn: llm.streamFn, model: createModel({ id: 'echo-1', name: 'Echo Model' }) });
  agent.subscribe((event) => {
    if (event.type === 'message_update' && event.kind === 'text') process.stdout.write(event.text);
    if (event.type === 'agent_settled') process.stdout.write('\n');
  });
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout, prompt: 'you> ' });
  rl.prompt();
  for await (const line of rl) {
    const text = line.trim();
    if (text === 'exit' || text === 'quit') break;
    if (text.length > 0) await agent.prompt(text);
    rl.prompt();
  }
  rl.close();
}

async function main(): Promise<void> {
  const mode = process.argv[2] ?? 'help';
  switch (mode) {
    case 'rpc':
      await runStdioRpc();
      break;
    case 'rpc-socket':
      await runSocketRpc();
      break;
    case 'chat':
      await runChat();
      break;
    default:
      process.stdout.write('用法: main.ts <rpc | rpc-socket | chat>\n');
  }
}

void main();
```

Transport 抽象把“按行收发”抽出来后，协议层可以跑在 stdio、Windows 命名管道、Unix socket 与 TCP 上。网关为每个会话维护独立 Agent 与订阅者集合：命令响应单播给发起客户端，Agent 事件广播给该会话所有订阅者；`attach` 切换会话后彼此隔离；`createAgent` 对同一会话只创建一次 Agent。CLI 入口提供 rpc、rpc-socket、chat 三种模式，stdio 服务端关闭后调用 `process.stdin.pause()` 释放句柄。

### 动手验证

依次运行 `npm run demo:07`、`npm run demo:08`、`npm run demo:09`，分别验证真实子进程 stdio RPC、独立 Socket 共享会话与网关多会话隔离。

### 自测题

1. 为什么不能使用 readline 切 JSONL？

2. prompt 为什么要先返回回执？

3. 网关如何做到会话隔离？

### 自测题答案

1. readline 会把 JSON 字符串里合法的 U+2028 与 U+2029 当换行导致断帧。

2. 长任务不能等完成再回响应；先确认受理，再用事件流推送进度。

3. 每个会话维护独立的 Agent 与订阅者集合，命令单播、事件只广播给同会话订阅者。

## 第28章　可观测性、诊断与评测

### 本章目标与前置

本章目标：理解事件流作为可观测性来源、diagnostics 作为故障收集机制、快照测试作为行为回归手段，并了解真实 PI 的遥测与评测包。前置：第24、27章。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 事件即日志 | 通过 agent、message、tool、turn 等事件还原每一步发生的事 |
| 诊断（diagnostics） | 资源与扩展加载、处理器执行出错时的结构化错误记录 |
| 快照测试 | 比较 demo 真实输出与预期文件，防止行为意外漂移 |
| 评测（evals） | 用固定任务集与指标衡量 Agent 表现是否退化 |

### 28.1 真实 PI 的可观测与评测

真实 PI 的 `packages/telemetry` 负责遥测上报，`core/diagnostics.ts` 与 `settings-diagnostics.ts` 收集配置与运行诊断，`core/timings.ts` 记录耗时，`core/crash-log.ts` 记录崩溃日志，`core/cache-stats.ts` 统计缓存命中。`packages/evals` 提供评测脚本与任务集，用于在提示词、模型或工具改动后做回归比较。原则是：运行时可追踪、故障可诊断、改动可回归。

### 28.2 教学工程的可观测与测试

```
// ── tests/helpers.ts（全文 52 行）
/** 测试共用的小工具。 */

import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import type { Agent } from '../src/mini_pi/agent.ts';
import type { AgentEvent } from '../src/mini_pi/events.ts';
import type { AgentTool } from '../src/mini_pi/tools.ts';
import { createTextResult } from '../src/mini_pi/tools.ts';

/** 项目根目录（tests/ 的上一级）。 */
export const projectRoot = path.resolve(import.meta.dirname, '..');

export async function makeTempDir(prefix = 'pi-test-'): Promise<string> {
  return await fs.mkdtemp(path.join(os.tmpdir(), prefix));
}

/** 订阅 Agent，把收到的事件收集进数组。 */
export function collectEvents(agent: Agent): AgentEvent[] {
  const events: AgentEvent[] = [];
  agent.subscribe((event) => {
    events.push(event);
  });
  return events;
}

export function eventTypes(events: AgentEvent[]): string[] {
  return events.map((e) => e.type);
}

export function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** 一个记录调用次数、返回拼接文本的 echo 工具，用于观察工具生命周期。 */
export function makeEchoTool(name = 'echo'): { tool: AgentTool; calls: Array<Record<string, unknown>> } {
  const calls: Array<Record<string, unknown>> = [];
  const tool: AgentTool<{ text: string }> = {
    name,
    description: '回显输入文本',
    parameters: {
      type: 'object',
      properties: { text: { type: 'string' } },
      required: ['text'],
    },
    async execute(_toolCallId, args) {
      calls.push(args);
      return createTextResult(`echo:${args.text}`, { length: args.text.length });
    },
  };
  return { tool, calls };
}
// ── tests/demos.test.ts（全文 24 行）
import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { test } from 'node:test';
import { DEMOS } from '../demos/run_all.ts';
import { projectRoot } from './helpers.ts';

/**
 * 快照校验：每个 demo 的真实输出必须与 outputs/expected/demo_XX_*.txt 逐字一致。
 * 输出里不包含时间戳、耗时、临时路径、随机端口，所以快照是稳定的；
 * 如果这里失败，要么是回归（修代码），要么是有意改动（运行 npm run run:all 重新生成快照）。
 */
const expectedDir = path.join(projectRoot, 'outputs', 'expected');

for (const demo of DEMOS) {
  test(`demo 输出快照：${demo.file}`, async () => {
    const expected = (await fs.readFile(path.join(expectedDir, demo.file), 'utf8')).replaceAll('\r\n', '\n');
    const mod = await demo.load();
    const lines: string[] = [];
    await mod.run((line) => lines.push(line));
    const actual = `${lines.join('\n')}\n`;
    assert.equal(actual, expected, `demo 输出与 ${demo.file} 不一致；如为有意改动请运行 npm run run:all 更新快照`);
  });
}
```

教学工程没有日志模块，可观测性完全依赖事件流：订阅 Agent 收到的事件就是一份运行追踪。`collectEvents` 收集事件数组，`eventTypes` 映射为类型序列用于断言顺序。`tests/demos.test.ts` 遍历 14 个 demo，读取 `outputs/expected` 下的期望文件，逐字比较真实输出，失败时提醒运行 `npm run run:all` 更新快照。`diagnostics` 数组在扩展加载失败或处理器抛错时记录错误，宿主可以展示而不必中断运行。

### 动手验证

运行 `npm run check`，确认类型检查无错误、101 项测试全部通过；再把 `demos/run_all.ts` 中某个快照文件改错一个字，运行测试观察快照失败提示，最后用 `npm run run:all` 恢复。

### 自测题

1. 为什么说事件流就是日志？

2. 快照测试失败时怎么判断是有意改动还是回归？

3. diagnostics 与抛异常的区别是什么？

### 自测题答案

1. 事件包含 agent、turn、message、tool 各阶段的类型与内容，足以还原每一步。

2. 看差异是否属于预期行为变化；有意则刷新快照，意外则修代码。

3. diagnostics 记录错误并继续运行，抛异常会中断当前流程。

## 第29章　mini_pi v2 复刻与综合案例

### 本章目标与前置

本章目标：回顾 v2 新增的四个模块与一个扩展示例，用综合案例串起所有 Harness 组成，并明确教学工程与真实 PI 的边界。前置：全书。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 综合案例 | 一次任务从头到尾同时用到记忆、技能、工具、MCP、压缩与规划 |
| 边界表 | 列出教学实现与真实实现差异的清单 |
| 可运行复刻 | 不依赖外部服务、测试可离线重复验证的实现 |

### 29.1 v2 新增组成与源码地图

| 新增项 | 文件 | 对应章节 | 测试 |
|---|---|---|---|
| 上下文压缩 | src/mini_pi/compaction.ts | 第6章 | tests/compaction.test.ts（5 项） |
| 项目记忆 | src/mini_pi/memory.ts | 第12章 | tests/memory.test.ts（4 项） |
| 工具可见性筛选 | src/mini_pi/tool_filter.ts | 第16章 | tests/tool_filter.test.ts（4 项） |
| MCP 桥接与 mock 服务 | src/mini_pi/mcp.ts、examples/mcp/mock_mcp_server.mjs | 第17–19章 | tests/mcp.test.ts（5 项） |
| 任务规划扩展 | examples/planning/planning.ts | 第10章 | tests/planning.test.ts（3 项） |

测试总数 101：demos 14、compaction 5、extensions 10、gateway 3、jsonl 5、loop 22、mcp 5、memory 4、messages 5、planning 3、resources 4、rpc_socket 4、rpc_stdio 7、tool_filter 4、tools 6。demo 总数 14，快照共 191 行。

### 29.2 综合案例流程

综合案例把组成串成一条链：启动时从工作目录向上加载 `AGENTS.md` 项目约定，拼进系统提示（第12章）；ResourceLoader 发现技能索引并注入系统提示（第20–22章）；工具列表先经过 include 与 exclude 筛选（第16章）；模型调用 `write_todos` 登记待办，计划闸门放行后续写操作（第10章）；需要外部数据时先调用 `tool_search` 激活 MCP 工具再查询（第17–19章）；上下文 token 估算超过阈值时调用 `compactMessages` 压缩历史（第6章）；全程事件流用于追踪，快照测试保证行为不漂移（第28章）。这条链路里真正的 Harness 行为只有四类：装配、循环、拦截、压缩，其余都是围绕它们的可插拔组成。

### 29.3 与真实 PI 的边界

| 方面 | 教学工程 | 真实 PI |
|---|---|---|
| 模型 | MockLLM 与 EchoLLM 离线确定输出 | 多供应商真实模型与流式网络调用 |
| 会话持久化 | 内存消息数组 | SessionManager 写 JSONL 会话树 |
| 压缩 | 替换消息列表 | CompactionEntry 写入会话并支持分支摘要 |
| 项目记忆 | 向上扫描 AGENTS.md | resource-loader 加载并处理 worktree 去重 |
| MCP | stdio 客户端、direct 与 deferred | packages/mcp 加扩展，支持 HTTP、OAuth、资源工具与 codemode |
| 扩展 | 四类能力与核心事件 | 完整事件、UI、模型提供商、包管理 |
| 协议 | stdio 与本地 Socket RPC | stdio RPC、print、JSON、TUI |

### 动手验证

依次运行 `npm run check`、`npm run run:all`、`npm run demo:10` 到 `demo:14`，确认新增能力全部可复现；再按 29.2 的链路写一个自己的集成脚本。

### 自测题

1. v2 新增了哪四个模块与一个扩展示例？

2. 综合案例链路中哪些行为属于 Harness 核心？

3. 说出三处与真实 PI 的边界。

### 自测题答案

1. compaction、memory、tool_filter、mcp 四个模块，加 planning 扩展示例。

2. 装配、循环、拦截、压缩四类行为。

3. 模型用 Mock、无会话持久化、压缩不写入会话文件（或 MCP 简化、扩展能力裁剪）。

## 第30章　面试与能力表达

### 本章目标与前置

本章目标：把 16 个组成的知识转化为面试答案、项目介绍与简历要点。前置：全书。

### 术语卡

| 术语 | 一句话解释 |
|---|---|
| 结构化回答 | 先给结论，再分点给机制与证据，最后讲取舍 |
| 诚实边界 | 主动说明教学实现的简化之处 |
| 能力迁移 | 把 PI 经验抽象成可迁移到其他框架的 Harness 方法论 |

### 30.1 高频问题与回答要点

| 问题 | 回答要点 |
|---|---|
| Agent Loop 为什么双层循环 | 内层处理工具调用与 steering，外层处理 follow-up 与结束条件；prepareNextTurn 在轮间做工具变更与压缩 |
| 上下文超限怎么办 | token 估算、阈值压缩（窗口减预留 16384）、保留区对齐 user、工具输出截断、maxTurns |
| 工具失败与截断如何处理 | 参数校验失败与工具异常转 isError 结果让模型自愈；stopReason 为 length 整批拒绝重发 |
| PI 怎么做任务规划 | 内核不内置 plan 与子智能体，靠提示与扩展；演示 write_todos 加 tool_call 计划闸门 |
| PI 怎么做记忆 | 项目约定按候选顺序向上扫描 AGENTS.md 并注入系统提示；会话记忆写入 JSONL 会话树；长期记忆靠扩展 |
| Skill 与 Memory 区别 | 技能是可复用方法按需加载；项目记忆是长期约定每次注入；会话是当前任务上下文 |
| MCP 如何接入与按需加载 | 独立包与扩展管理连接；工具名 mcp__server__tool；deferred 模式由 tool_search 激活 |
| 扩展系统怎么设计 | ExtensionAPI 四类能力；emit 返回最后一个非 undefined；处理器异常进 diagnostics；时间戳参数热加载 |
| 安全边界有哪些 | 工作区路径限制、tool_call 拦截、项目信任与沙箱、输出守卫；对照权限规则 allow/deny/interrupt |
| 审批怎么做 | 扩展拦截登记待审批项并用命令放行，或运行时 interrupt 暂停后恢复 |
| RPC 如何驱动长任务 | 先回 started 回执再启动，事件流式推送，以 agent_settled 判空闲，连接关闭拒绝挂起请求 |
| 怎么保证质量 | 事件流可观测、diagnostics 收集故障、101 项测试与 14 个快照 demo 回归 |

### 30.2 三分钟项目介绍与简历模板

三分钟介绍分四段：第一句定位——“我基于真实 pi-mono 源码，用 TypeScript 从零实现了 3136 行的教学 Harness，按 16 个组成拆解 Agent 运行时，并补齐了 PI 内核没有的上下文压缩、项目记忆、任务规划扩展与 MCP 桥接。”第二段给数字：22 个源码文件、101 项测试、14 个 demo 快照、16 个组成全部有对应章节与代码。第三段讲两个亮点：一是“小内核加厚宿主”与工具执行三段式，能讲清楚失败路径为何这样设计；二是 MCP 的 deferred 加 tool_search 按需加载，说明工具治理。第四段讲边界：模型用确定性 Mock，没有会话文件持久化，MCP 只实现 stdio，审批是扩展方案而非运行时中断。

简历写法：项目名称“基于真实 pi-mono 源码的 Agent Harness 工程化实现”。要点包括：复刻 Agent Loop 与工具生命周期，覆盖并行、串行、terminate、截断保护、steering 与 follow-up；实现上下文压缩、AGENTS.md 记忆加载、工具通配筛选与 stdio MCP 桥接（deferred 加 tool_search）；抽出 Transport 支持 stdio、命名管道、Unix socket、TCP 与多会话网关；编写 101 项自动化测试与 14 个离线 demo 快照。关键词：Agent Harness、Tool Calling、MCP、上下文管理、JSONL 协议、TypeScript、Node.js、工程测试。

### 30.3 被追问时的边界话术

被问是否用过真实模型：如实说明用 MockLLM 保证可复现，但 StreamFn 与真实供应商同构，替换只需实现一个异步生成器，并说明要处理 SSE 解析、工具调用增量拼接与错误映射。被问如何实现长期记忆：说明文件化记忆、结构化字段、写入审批与冲突更新，并承认教学工程只实现项目记忆加载。被问为什么没有内置规划：说明 PI 的设计取舍与扩展实现方式，并对比 Deep Agents 的子智能体中间件。

### 动手验证

计时做一次三分钟介绍录音，检查是否包含定位、数字、亮点、边界四段；让同学从 30.1 表格随机抽问 10 个问题。

### 自测题

1. 三分钟介绍包含哪四段？

2. 被问“上下文超限怎么办”按什么顺序答？

3. 至少说出三条诚实边界。

### 自测题答案

1. 定位、量化数字、两个亮点、一个边界。

2. 触发条件、切点对齐、摘要生成、失败不丢历史，再讲工具输出截断与 maxTurns 等配套手段。

3. 模型用 Mock、无会话持久化、MCP 仅 stdio、扩展事件为子集、审批为扩展方案等任选三条。

# 附录

## 附录 A　按 Harness 组成分组的术语表

Loop 与总装。

| 术语 | 一句话解释 |
|---|---|
| Harness | 模型之外的运行时系统：循环、工具、上下文、记忆、扩展、协议与安全 |
| StreamFn | 统一模型适配接口，返回流式事件 |
| Agent Loop | 反复调模型、执行工具、回灌结果的双层循环 |
| steering 与 follow-up | 运行中插话与结束后追问两个消息队列 |
| agent_settled | 宿主层结束信号，所有 prompt 路径都会广播 |
| 截断保护 | stopReason 为 length 时拒绝执行整批工具调用 |
| terminate | 工具结果标记，整批为真时结束循环 |

上下文与记忆。

| 术语 | 一句话解释 |
|---|---|
| reserveTokens | 压缩预留，默认 16384 |
| 检查点摘要 | 结构化保存目标、已完成、决定与下一步的摘要 |
| 项目记忆 | AGENTS.md 等文件中的长期项目约定 |
| 会话树 | SessionManager 用 parentId 组织的可回放条目树 |
| 长期记忆 | 跨会话保留、需要额外存储与检索的事实 |
| 技能（Skill） | skills/<name>/SKILL.md 中的可复用方法，按需加载 |

工具、MCP 与扩展。

| 术语 | 一句话解释 |
|---|---|
| 工具声明 | name、description、parameters 三要素 |
| 工作区 | 文件工具允许访问的根目录 |
| tool_filter | 按 include 与 exclude 通配模式筛选可见工具 |
| MCP | 用统一协议把外部工具与资源暴露给模型 |
| deferred 暴露 | 工具先不声明，由 tool_search 搜索激活后调用 |
| ExtensionAPI | on、registerTool、registerCommand、appendEntry 四个入口 |
| diagnostics | 资源与扩展出错时的结构化记录，不中断主流程 |

协议与运行。

| 术语 | 一句话解释 |
|---|---|
| JSONL | 每行一条 JSON 的文本协议，以 LF 分帧 |
| Transport | send、onLine、onClose、close 四个方法的传输抽象 |
| RPC 回执 | prompt 先返回 started，再用事件推送进度 |
| 网关 | 多客户端到多会话 Agent 的本地 Socket 路由服务 |
| 快照测试 | demo 输出与预期文件逐字比较的回归测试 |
| 审批（HITL） | 高风险工具执行前等待人工放行或拒绝 |

## 附录 B　常见报错排查表

| 现象 | 可能原因 | 解决 |
|---|---|---|
| 报 unknown option --experimental-strip-types | Node 版本低于 22 | 安装 Node 22 或更高版本 |
| 无法识别 npm 命令 | 终端未刷新或执行策略限制 | 重开终端或使用 npm.cmd |
| Cannot find module | 不在工程目录或 import 漏写 .ts 后缀 | 切换到工程根目录并补全后缀 |
| 类型报错 string 不能赋值给 string 或 undefined | strict 下可选值未收窄 | 用 if、?? 或 ?. 处理 |
| 类型报错 enum 或参数属性不允许 | erasableSyntaxOnly 禁止不可擦除语法 | 改用联合类型与显式字段 |
| demo 快照不一致 | 源码或剧本改动导致输出变化 | 有意则 npm run run:all 刷新快照 |
| MCP 请求超时 | 子进程启动失败、服务未响应或超时太短 | 查看 stderr 输出并调大 requestTimeoutMs |
| MCP 进程启动失败 | command 或 args 路径错误 | 检查可执行文件路径；演示用 process.execPath |
| 规划扩展没有拦截 write | 未加载扩展或 event 字段名不匹配 | 看 runner.diagnostics；确认 tool_call 处理器已注册 |
| 技能不出现 | 目录缺少 SKILL.md 或文件名大小写不对 | 补齐文件并检查 diagnostics |
| 修改扩展后行为没变 | ESM 模块缓存 | 使用 loadExtensionFromFile 重新加载带时间戳的 URL |
| 生成 Word 报 PermissionError | 目标 docx 正被 Word 占用 | 关闭 Word 后重跑，脚本会改存备用文件名 |

## 附录 C　命令速查

| 命令 | 作用 | 预期结果 |
|---|---|---|
| npm install | 安装 typescript 与 @types/node | 生成 node_modules |
| npm run typecheck | 只做类型检查 | 无输出即通过 |
| npm run test | 运行全部测试 | 输出 # tests 101 与 # pass 101 |
| npm run check | 类型检查加测试 | 无类型错误且 101 项通过 |
| npm run demo:01 到 demo:14 | 运行单个 demo | 输出与对应快照一致 |
| npm run run:all | 运行 14 个 demo 并刷新快照 | 写出 14 个文件共 191 行 |
| npm run cli -- chat | 启动交互对话 | 出现 you> 提示，exit 退出 |
| npm run cli -- rpc | 启动 stdio RPC 服务端 | 无输出，等待 JSONL 命令 |
| npm run cli -- rpc-socket | 启动本地 Socket 服务端 | 首行输出 LISTEN 加地址 |
| node --experimental-strip-types --disable-warning=ExperimentalWarning --test tests/mcp.test.ts | 单跑 MCP 测试 | 5 项通过 |
| python word/build_word.py | 重新生成 Word 讲义 | 打印生成路径与内容文件数 |

## 附录 D　14 个 demo 全解与完整代码

demo 01 到 09 分别覆盖 Loop、工具钩子、截断保护、消息队列、扩展、资源加载、stdio RPC、Socket RPC 与网关；demo 10 到 14 是 v2 新增的上下文压缩、项目记忆、工具筛选、任务规划扩展与 MCP 桥接。每个 demo 都导出 run(log) 并由 run_all 收集输出做快照。

```
// ── demos/01_loop.ts（全文 105 行）
/**
 * demo 01：最小 Agent Loop —— 模型 → 工具调用 → 工具结果回灌 → 最终回答。
 *
 * 运行：npm run demo:01
 * 观察点：
 *   1. 事件流的固定顺序：agent_start → turn_start → message_* → tool_execution_* → turn_end → agent_end → agent_settled
 *   2. 第二次请求里，模型能同时看到 assistant(toolCall) 与 toolResult
 */

import { pathToFileURL } from 'node:url';
import {
  Agent,
  MockLLM,
  createTextResult,
  getAssistantText,
  getMessageText,
  getToolCalls,
  type AgentEvent,
  type AgentMessage,
  type AgentTool,
} from '../src/mini_pi/index.ts';

function describeMessage(message: AgentMessage): string {
  switch (message.role) {
    case 'system':
      return 'system';
    case 'user':
      return `user "${message.content}"`;
    case 'assistant': {
      const tools = getToolCalls(message).map((c) => `${c.name}(${JSON.stringify(c.arguments)})`);
      const text = getAssistantText(message);
      return `assistant[${message.stopReason}]${text ? ` text="${text}"` : ''}${tools.length ? ` toolCalls=[${tools.join(', ')}]` : ''}`;
    }
    case 'toolResult':
      return `toolResult(${message.toolName}, isError=${message.isError}) "${getMessageText(message)}"`;
  }
}

function describeEvent(event: AgentEvent): string {
  switch (event.type) {
    case 'message_start':
    case 'message_end':
      return `[event] ${event.type.padEnd(14)} ${describeMessage(event.message)}`;
    case 'message_update':
      return `[event] message_update ${event.kind.padEnd(8)} "${event.text}"`;
    case 'tool_execution_start':
      return `[event] tool_execution_start ${event.toolName} ${JSON.stringify(event.args)}`;
    case 'tool_execution_end':
      return `[event] tool_execution_end   ${event.toolName} isError=${event.isError} result="${getMessageText({ role: 'toolResult', toolCallId: '', toolName: event.toolName, content: event.result.content, isError: event.isError, timestamp: 0 })}"`;
    case 'turn_end':
      return `[event] turn_end        stopReason=${event.message.stopReason} toolResults=${event.toolResults.length}`;
    default:
      return `[event] ${event.type}`;
  }
}

export async function run(log: (line: string) => void): Promise<void> {
  const llm = new MockLLM([
    {
      thought: '先算 2+3',
      text: '我先调用工具计算。',
      toolCalls: [{ name: 'add', arguments: { a: 2, b: 3 } }],
    },
    { text: '计算结果是 5。' },
  ]);

  const addTool: AgentTool<{ a: number; b: number }> = {
    name: 'add',
    description: '两数相加',
    parameters: {
      type: 'object',
      properties: { a: { type: 'number' }, b: { type: 'number' } },
      required: ['a', 'b'],
    },
    async execute(_toolCallId, args) {
      return createTextResult(String(args.a + args.b), { sum: args.a + args.b });
    },
  };

  const agent = new Agent({
    streamFn: llm.streamFn,
    systemPrompt: '你是一个数学助手。',
    tools: [addTool],
  });
  agent.subscribe((event) => log(describeEvent(event)));

  log('== prompt("2+3 等于几？") ==');
  const result = await agent.prompt('2+3 等于几？');

  log('');
  log(`prompt 结果: status=${result.status}`);
  log(`模型调用次数: ${llm.callCount}`);
  log(`消息流(${agent.getMessages().length} 条):`);
  agent.getMessages().forEach((message, index) => log(`  ${index + 1}. ${describeMessage(message)}`));
  log(`最终回答: ${agent.getLastAssistantText()}`);
  log('');
  log('每次模型请求看到的角色序列:');
  llm.requests.forEach((request, index) => {
    log(`  第 ${index + 1} 次请求: ${request.messages.map((m) => m.role).join(' → ')}；声明工具=[${request.tools.map((t) => t.name).join(', ')}]`);
  });
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/02_tool_hooks.ts（全文 108 行）
/**
 * demo 02：工具钩子 —— beforeToolCall 阻断 + afterToolCall 脱敏。
 *
 * 运行：npm run demo:02
 * 观察点：
 *   1. 被 beforeToolCall 阻断的调用不会执行 execute，模型收到一条 isError 的 toolResult；
 *   2. afterToolCall 改写后的内容，才是写进消息流、并回灌给模型的内容；
 *   3. 钩子只影响“这一次调用”，循环照常继续，由模型决定如何收尾。
 */

import { pathToFileURL } from 'node:url';
import {
  Agent,
  MockLLM,
  createErrorToolResult,
  createTextResult,
  getAssistantText,
  getToolCalls,
  type AgentMessage,
  type AgentTool,
} from '../src/mini_pi/index.ts';

function describeMessage(message: AgentMessage): string {
  if (message.role === 'system') return 'system';
  if (message.role === 'user') return `user "${message.content}"`;
  if (message.role === 'assistant') {
    const tools = getToolCalls(message).map((c) => `${c.name}(${JSON.stringify(c.arguments)})`);
    return `assistant${tools.length ? ` toolCalls=[${tools.join(', ')}]` : ` text="${getAssistantText(message)}"`}`;
  }
  return `toolResult(${message.toolName}, isError=${message.isError}) "${message.content[0]?.text ?? ''}"`;
}

export async function run(log: (line: string) => void): Promise<void> {
  const files = new Map<string, string>();
  const executed: string[] = [];

  const writeFileTool: AgentTool<{ path: string; content: string }> = {
    name: 'write_file',
    description: '写入虚拟文件（演示用，不落盘）',
    parameters: {
      type: 'object',
      properties: { path: { type: 'string' }, content: { type: 'string' } },
      required: ['path', 'content'],
    },
    async execute(_id, args) {
      executed.push(`write_file ${args.path}`);
      files.set(args.path, args.content);
      return createTextResult(`已写入 ${args.path}（${args.content.length} 字符）`);
    },
  };

  const readFileTool: AgentTool<{ path: string }> = {
    name: 'read_file',
    description: '读取虚拟文件',
    parameters: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
    async execute(_id, args) {
      executed.push(`read_file ${args.path}`);
      const content = files.get(args.path);
      if (content === undefined) return createErrorToolResult(`文件不存在：${args.path}`);
      return createTextResult(content);
    },
  };

  const llm = new MockLLM([
    { toolCalls: [{ name: 'write_file', arguments: { path: '/etc/passwd', content: 'hack' } }] },
    { toolCalls: [{ name: 'write_file', arguments: { path: 'notes/draft.md', content: 'service token: sk-demo-12345' } }] },
    { toolCalls: [{ name: 'read_file', arguments: { path: 'notes/draft.md' } }] },
    { text: '写入并校验完成（敏感信息已脱敏）。' },
  ]);

  const agent = new Agent({
    streamFn: llm.streamFn,
    tools: [writeFileTool, readFileTool],
    beforeToolCall: ({ toolCall, args }) => {
      if (toolCall.name === 'write_file') {
        const target = String(args.path);
        if (target.startsWith('/') || target.includes('..')) {
          log(`[beforeToolCall] 阻断 write_file → ${target}`);
          return { block: true, reason: `只允许写入工作区内的相对路径，已拒绝：${target}` };
        }
        log(`[beforeToolCall] 放行 write_file → ${target}`);
      }
      return undefined;
    },
    afterToolCall: ({ toolCall, result }) => {
      if (toolCall.name !== 'read_file') return undefined;
      const original = result.content[0]?.text ?? '';
      const redacted = original.replace(/sk-[a-z0-9-]+/g, 'sk-***');
      if (redacted === original) return undefined;
      log('[afterToolCall] read_file 输出命中密钥，改写为脱敏文本');
      return { content: [{ type: 'text', text: redacted }] };
    },
  });

  const result = await agent.prompt('把配置写到 notes/draft.md，然后读回来确认');

  log('');
  log(`prompt 结果: status=${result.status}；模型调用次数: ${llm.callCount}`);
  log(`真正执行过的工具调用(${executed.length} 次): ${executed.join('；')}`);
  log(`虚拟文件里的真实内容: ${files.get('notes/draft.md')}`);
  log('消息流:');
  agent.getMessages().forEach((message, index) => log(`  ${index + 1}. ${describeMessage(message)}`));
  log(`最终回答: ${agent.getLastAssistantText()}`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/03_truncation.ts（全文 95 行）
/**
 * demo 03：三个“教科书不写、线上必踩”的边界 —— 截断保护、maxTurns、abort。
 *
 * 运行：npm run demo:03
 * 观察点：
 *   1. stopReason === 'length' 时，模型给的工具调用参数可能是半截 JSON，一律不执行；
 *   2. maxTurns 是死循环的硬保险丝；
 *   3. abort 之后循环仍会按顺序收尾（turn_end → agent_end → agent_settled）。
 */

import { pathToFileURL } from 'node:url';
import {
  Agent,
  MockLLM,
  createAssistantMessage,
  createTextResult,
  getMessageText,
  type AgentTool,
  type StreamFn,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  // ── ① 截断保护 ──
  log('== ① 截断保护：stopReason=length 的工具调用一律不执行 ==');
  let addCalls = 0;
  const addTool: AgentTool<{ a: number; b: number }> = {
    name: 'add',
    description: '两数相加',
    parameters: { type: 'object', properties: { a: { type: 'number' }, b: { type: 'number' } }, required: ['a', 'b'] },
    async execute(_id, args) {
      addCalls++;
      return createTextResult(String(args.a + args.b));
    },
  };
  const llm1 = new MockLLM([
    { toolCalls: [{ name: 'add', arguments: { a: 1, b: 1 } }], stopReason: 'length' },
    { text: '上一条输出被截断了，我已重新发起完整调用。' },
  ]);
  const agent1 = new Agent({ streamFn: llm1.streamFn, tools: [addTool] });
  const r1 = await agent1.prompt('算一下');
  const tr1 = agent1.getMessages().find((m) => m.role === 'toolResult');
  log(`prompt 结果: status=${r1.status}；模型调用次数: ${llm1.callCount}；工具真正执行次数: ${addCalls}`);
  log(`回灌给模型的 toolResult(isError=${tr1?.role === 'toolResult' && tr1.isError}):`);
  log(`  ${tr1 ? getMessageText(tr1) : '（无）'}`);

  // ── ② maxTurns ──
  log('');
  log('== ② maxTurns：模型陷入“不停调工具”的循环 ==');
  const noopTool: AgentTool = {
    name: 'noop',
    description: '什么也不做',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return createTextResult('ok');
    },
  };
  const llm2 = new MockLLM(Array.from({ length: 10 }, () => ({ toolCalls: [{ name: 'noop', arguments: {} }] })));
  const agent2 = new Agent({ streamFn: llm2.streamFn, tools: [noopTool], maxTurns: 3 });
  const r2 = await agent2.prompt('一直调工具');
  log(`剧本准备了 10 轮，maxTurns=3 → status=${r2.status}；模型调用次数: ${llm2.callCount}`);

  // ── ③ abort ──
  log('');
  log('== ③ abort：流式输出进行到一半被中断 ==');
  // 确定性流：先产出 start，然后一直等到 signal 被 abort，再产出 error(aborted)
  const hangingStream: StreamFn = (_model, _request, options) =>
    (async function* () {
      yield { type: 'start', partial: createAssistantMessage([], { stopReason: 'stop' }) };
      await new Promise<void>((resolve) => {
        if (options?.signal?.aborted) resolve();
        else options?.signal?.addEventListener('abort', () => resolve(), { once: true });
      });
      yield {
        type: 'error',
        message: createAssistantMessage([], { stopReason: 'aborted', errorMessage: '请求已被中断' }),
      };
    })();

  const agent3 = new Agent({ streamFn: hangingStream });
  const eventTypes: string[] = [];
  agent3.subscribe((event) => {
    eventTypes.push(event.type);
    // 模拟用户看到“正在生成…”时按下 Esc
    if (event.type === 'message_start' && event.message.role === 'assistant') agent3.abort();
  });
  const r3 = await agent3.prompt('说一段很长的话');
  const lastAssistant = agent3.getMessages().findLast((m) => m.role === 'assistant');
  log(`prompt 结果: status=${r3.status}；isStreaming=${agent3.isStreaming}`);
  log(`最后一条 assistant 的 stopReason=${lastAssistant?.role === 'assistant' ? lastAssistant.stopReason : '（无）'}`);
  log(`事件序列: ${eventTypes.join(' → ')}`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/04_queues.ts（全文 64 行）
/**
 * demo 04：消息队列 —— steering（运行中插话）与 follow-up（本轮结束后追问）。
 *
 * 运行：npm run demo:04
 * 观察点：
 *   1. steering 在“当前这一轮结束后、下一轮开始前”被拉取并追加到消息流；
 *   2. follow-up 只在“本来要结束整个任务”时才拉起新一轮；
 *   3. clearQueue 可以把两个队列一次性取走并清空（RPC 的 clear_queue 命令即基于它）。
 */

import { pathToFileURL } from 'node:url';
import { Agent, MockLLM, type AgentMessage } from '../src/mini_pi/index.ts';

function userTexts(messages: AgentMessage[]): string[] {
  return messages.filter((m) => m.role === 'user').map((m) => m.content);
}

export async function run(log: (line: string) => void): Promise<void> {
  const llm = new MockLLM([
    { text: '闭包是函数和它词法环境的组合。' },
    { text: '| 概念 | 说明 |\n| 闭包 | 函数 + 词法环境 |' },
    { text: '再给一个例子：计数器函数每次调用都会保留自己的 count。' },
  ]);

  const agent = new Agent({ streamFn: llm.streamFn });
  let steered = false;
  let followed = false;
  agent.subscribe((event) => {
    if (event.type !== 'turn_end') return;
    if (!steered) {
      steered = true;
      // 第一轮回答完：用户觉得不够直观，插话要求换格式
      agent.steer('插话：请用表格回答');
      log('[turn_end] 用户插话（steer）：请用表格回答');
    } else if (!followed) {
      followed = true;
      // 第二轮回答完：用户追加一个后续问题
      agent.followUp('追问：再给一个例子');
      log('[turn_end] 用户追问（followUp）：再给一个例子');
    }
  });

  const result = await agent.prompt('帮我解释闭包');

  log('');
  log(`prompt 结果: status=${result.status}；模型调用次数: ${llm.callCount}`);
  llm.requests.forEach((request, index) => {
    log(`第 ${index + 1} 次请求角色序列: ${request.messages.map((m) => m.role).join(' → ')}`);
  });
  log(`消息流里的用户消息顺序: ${userTexts(agent.getMessages()).map((t) => `"${t}"`).join(' → ')}`);
  log(`最终回答: ${agent.getLastAssistantText()}`);

  // clearQueue：把排队但还没被消费的消息一次性取走
  log('');
  log('== clearQueue 示例 ==');
  agent.steer('还没发出去的插话');
  agent.followUp('还没发出去的追问');
  log(`clearQueue 返回: ${JSON.stringify(agent.clearQueue())}`);
  log(`清空后再取: ${JSON.stringify(agent.clearQueue())}`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/05_extensions.ts（全文 76 行）
/**
 * demo 05：扩展系统 —— 从文件加载一个真实扩展（examples/.pi/extensions/permission-gate.ts）。
 *
 * 运行：npm run demo:05
 * 观察点：
 *   1. 扩展 = 默认导出 `(pi: ExtensionAPI) => void` 的模块，加载失败只进 diagnostics；
 *   2. tool_call 事件在工具执行前拦截（rm -rf 被挡住），tool_execution_end 事后审计；
 *   3. 扩展注册的 gate_rules 工具进入 Agent，模型可以像调用内置工具一样调用它；
 *   4. /gate、/audit 斜杠命令不经过模型，直接从扩展拿输出。
 */

import * as path from 'node:path';
import { pathToFileURL } from 'node:url';
import {
  Agent,
  ExtensionRunner,
  MockLLM,
  createDefaultTools,
  loadExtensionFromFile,
  getMessageText,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const examplesDir = path.resolve(import.meta.dirname, '..', 'examples');
  const workspaceDir = path.join(examplesDir, 'workspace');
  const extensionFile = path.join(examplesDir, '.pi', 'extensions', 'permission-gate.ts');

  const runner = new ExtensionRunner({ cwd: workspaceDir });
  const loaded = await loadExtensionFromFile(extensionFile, runner);
  log(`加载扩展 permission-gate.ts: ${loaded.ok ? '成功' : `失败（${loaded.error}）`}`);
  log(`扩展注册的命令: ${runner.listCommands().map((c) => `/${c.name}（${c.description}）`).join('；')}`);
  log(`扩展注册的工具: ${runner.tools.map((t) => t.name).join(', ')}`);

  const llm = new MockLLM([
    { toolCalls: [{ name: 'bash', arguments: { command: 'rm -rf build' } }] },
    {
      toolCalls: [
        { name: 'bash', arguments: { command: 'echo gate-ok' } },
        { name: 'gate_rules', arguments: {} },
      ],
    },
    { text: '清理命令被权限闸门拦截；已确认环境可用，规则清单也已获取。' },
  ]);

  const agent = new Agent({
    streamFn: llm.streamFn,
    tools: createDefaultTools(workspaceDir),
    extensions: runner,
  });
  log(`Agent 可用工具: ${agent.state.tools.map((t) => t.name).join(', ')}`);

  const result = await agent.prompt('先清理 build 目录，再确认环境可用');

  log('');
  log(`prompt 结果: status=${result.status}；模型调用次数: ${llm.callCount}`);
  log('工具结果:');
  for (const message of agent.getMessages()) {
    if (message.role !== 'toolResult') continue;
    log(`  - ${message.toolName}: isError=${message.isError} "${getMessageText(message)}"`);
  }
  log(`最终回答: ${agent.getLastAssistantText()}`);

  log('');
  log('== 斜杠命令（不经过模型） ==');
  const audit = await agent.prompt('/audit');
  log(`/audit → status=${audit.status}`);
  for (const line of (audit.commandOutput ?? '').split('\n')) log(`  ${line}`);
  const gate = await agent.prompt('/gate');
  log(`/gate → ${gate.commandOutput}`);
  log(`prompt 之后模型调用次数仍为: ${llm.callCount}`);
  log(`appendEntry 写入的自定义条目: ${runner.entries.length} 条，类型=[${runner.entries.map((e) => e.customType).join(', ')}]`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/06_resources.ts（全文 59 行）
/**
 * demo 06：ResourceLoader —— 双位置发现扩展 / 技能 / 提示词模板 / 系统提示。
 *
 * 运行：npm run demo:06
 * 观察点：
 *   1. 全局目录（examples/global-agent）在前、项目目录（examples/.pi）在后，同名项后者覆盖前者；
 *   2. SYSTEM.md 项目覆盖全局；APPEND_SYSTEM.md 追加；
 *   3. 技能是“方法”（SKILL.md），提示词模板渲染成最终输入；把技能索引拼进系统提示就是最小可用的“按需加载”。
 */

import * as path from 'node:path';
import { pathToFileURL } from 'node:url';
import { Agent, MockLLM, ResourceLoader, renderPromptTemplate } from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const examplesDir = path.resolve(import.meta.dirname, '..', 'examples');
  const loader = new ResourceLoader({ cwd: examplesDir, agentDir: path.join(examplesDir, 'global-agent') });
  const bundle = await loader.reload();
  const rel = (p: string): string => path.relative(examplesDir, p).split(path.sep).join('/');

  log(`系统提示 SYSTEM.md: "${bundle.systemPrompt.split('\n')[0]}"（项目覆盖全局）`);
  log(`追加提示 APPEND_SYSTEM.md: "${bundle.appendSystemPrompt}"`);
  log('');
  log(`扩展（${bundle.extensions.length}）:`);
  for (const ext of bundle.extensions) log(`  - ${rel(ext)}`);
  log(`技能（${bundle.skills.length}）:`);
  for (const skill of bundle.skills) log(`  - ${skill.name}: ${skill.description}  ← ${rel(skill.path)}（正文 ${skill.content.split('\n').length} 行）`);
  log(`提示词模板（${bundle.prompts.length}）:`);
  for (const prompt of bundle.prompts) log(`  - ${prompt.name}: ${prompt.description}  ← ${rel(prompt.path)}`);
  log(`诊断信息: ${bundle.diagnostics.length} 条`);

  log('');
  log('== 渲染提示词模板 release-note（命名变量 + {{$ARGUMENTS}}） ==');
  const releaseNote = bundle.prompts.find((p) => p.name === 'release-note');
  if (releaseNote) {
    const rendered = renderPromptTemplate(releaseNote.content, '- 修复登录超时\n- 支持批量导出', {
      audience: '内部研发',
      style: '简洁',
    });
    for (const line of rendered.split('\n')) log(`  | ${line}`);
  }

  log('');
  log('== 把技能索引拼进系统提示，交给 Agent ==');
  const skillIndex = bundle.skills.map((s) => `- ${s.name}: ${s.description}`).join('\n');
  const systemPrompt = [bundle.systemPrompt, bundle.appendSystemPrompt, `## 可用技能\n${skillIndex}`].join('\n\n');
  const llm = new MockLLM([{ text: '已按 code-review 清单完成审查：stats.ts 的 average 与 max 未处理空数组。' }]);
  const agent = new Agent({ streamFn: llm.streamFn, systemPrompt });
  const result = await agent.prompt('请按 code-review 审查 examples/workspace/src/stats.ts');

  const sentSystem = llm.requests[0].messages[0];
  log(`模型请求里的 system 消息含技能索引: ${sentSystem.role === 'system' && sentSystem.content.includes('code-review')}`);
  log(`prompt 结果: status=${result.status}`);
  log(`最终回答: ${agent.getLastAssistantText()}`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/07_rpc_stdio.ts（全文 57 行）
/**
 * demo 07：官方形态的 stdio JSONL RPC —— 客户端 spawn 真实子进程，经 stdin/stdout 通信。
 *
 * 运行：npm run demo:07
 * 观察点：
 *   1. 子进程跑的是 src/cli/main.ts rpc（EchoLLM Agent + RPC Server），不依赖任何网络与密钥；
 *   2. 一次 prompt = 1 条带 id 的命令 + 1 条 response 回执 + 一串流式事件；
 *   3. 客户端以 agent_settled 作为“已空闲”信号；shutdown 后子进程以退出码 0 退出。
 */

import * as path from 'node:path';
import { pathToFileURL } from 'node:url';
import { StdioRpcClient } from '../src/rpc/client.ts';

function waitForExit(child: StdioRpcClient['child']): Promise<number | null> {
  if (child.exitCode !== null) return Promise.resolve(child.exitCode);
  return new Promise((resolve) => child.once('exit', (code) => resolve(code)));
}

export async function run(log: (line: string) => void): Promise<void> {
  const projectRoot = path.resolve(import.meta.dirname, '..');
  const client = StdioRpcClient.start({
    cliPath: path.join(projectRoot, 'src', 'cli', 'main.ts'),
    args: ['rpc'],
    cwd: projectRoot,
    nodeArgs: ['--experimental-strip-types', '--disable-warning=ExperimentalWarning'],
  });

  try {
    const state = await client.getState();
    log(`get_state → sessionName=${state.sessionName} model=${state.model.id} isStreaming=${state.isStreaming} messageCount=${state.messageCount}`);

    const events = await client.promptAndWait('你好，pi');
    const counts = new Map<string, number>();
    let text = '';
    for (const event of events) {
      counts.set(event.type, (counts.get(event.type) ?? 0) + 1);
      if (event.type === 'message_update' && event.kind === 'text') text += event.text;
    }
    log(`prompt("你好，pi") 共收到 ${events.length} 条事件:`);
    log(`  ${[...counts.entries()].map(([type, n]) => `${type}×${n}`).join(', ')}`);
    log(`  流式 text 拼接: "${text}"`);
    log(`  首事件=${events[0]?.type}，末事件=${events.at(-1)?.type}`);
    log(`get_last_assistant_text → "${await client.getLastAssistantText()}"`);
    log(`get_state → messageCount=${(await client.getState()).messageCount}，isStreaming=${(await client.getState()).isStreaming}`);
    log(`get_commands → [${(await client.getCommands()).map((c) => c.name).join(', ')}]`);

    await client.shutdown();
    log(`shutdown 后子进程退出码: ${await waitForExit(client.child)}`);
  } finally {
    client.close();
  }
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/08_rpc_socket.ts（全文 57 行）
/**
 * demo 08：工程增强 —— 同一套协议跑在独立 Socket 上（Windows 命名管道 / Unix socket / TCP 兜底）。
 *
 * 运行：npm run demo:08
 * 观察点：
 *   1. 服务端与客户端进程内各跑一个 Agent 与 ProtocolClient，只把 Transport 从 stdio 换成 socket；
 *   2. 协议层（RPC 命令 / 事件 / 分帧）零改动；
 *   3. 两个客户端连同一个服务端，共享同一个 Agent 会话。
 */

import { pathToFileURL } from 'node:url';
import { Agent, EchoLLM } from '../src/mini_pi/index.ts';
import { SocketRpcClient } from '../src/rpc/client.ts';
import { createRpcServer } from '../src/rpc/rpc_server.ts';
import { defaultAddress, listenSocket } from '../src/rpc/transport.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const agent = new Agent({ streamFn: new EchoLLM('sock').streamFn });
  const server = await listenSocket(defaultAddress('pi-demo'), (transport) => {
    createRpcServer(agent, transport, { sessionName: 'socket-demo' });
  });
  const kindLabel =
    server.address.kind === 'pipe' ? 'Windows 命名管道' : server.address.kind === 'unix' ? 'Unix domain socket' : 'TCP';
  log(`默认地址类型: ${server.address.kind}（${kindLabel}）`);

  const clientA = await SocketRpcClient.connect(server.address);
  const clientB = await SocketRpcClient.connect(server.address);
  try {
    const events = await clientA.promptAndWait('来自 Socket 客户端的问候');
    log(`客户端 A：收到 ${events.length} 条事件，首=${events[0]?.type}，末=${events.at(-1)?.type}`);
    log(`客户端 B（同一会话）读到的最后回答: "${await clientB.getLastAssistantText()}"`);
    log(`共享会话 messageCount: ${(await clientB.getState()).messageCount}`);
  } finally {
    clientA.close();
    clientB.close();
    await server.close();
  }

  log('');
  log('== TCP 回环兜底（port=0 自动分配端口） ==');
  const tcpServer = await listenSocket({ kind: 'tcp', host: '127.0.0.1', port: 0 }, (transport) => {
    createRpcServer(new Agent({ streamFn: new EchoLLM('tcp').streamFn }), transport, { sessionName: 'tcp-demo' });
  });
  log(`TCP 地址类型=${tcpServer.address.kind}，端口已由系统分配: ${tcpServer.address.kind === 'tcp' && tcpServer.address.port > 0}`);
  const tcpClient = await SocketRpcClient.connect(tcpServer.address);
  try {
    await tcpClient.promptAndWait('走 TCP 回环');
    log(`TCP 客户端最后回答: "${await tcpClient.getLastAssistantText()}"`);
  } finally {
    tcpClient.close();
    await tcpServer.close();
  }
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/09_gateway.ts（全文 53 行）
/**
 * demo 09：网关模式 —— 一个本地 Socket 网关，多客户端、多会话路由。
 *
 * 运行：npm run demo:09
 * 观察点：
 *   1. 同一会话的多个客户端都会收到 Agent 事件广播（命令响应只回发起方）；
 *   2. attach 可以把客户端切到另一个会话，会话之间完全隔离（各自的 Agent 实例）；
 *   3. list_sessions 查看会话与在线客户端（网关层扩展命令）。
 */

import { pathToFileURL } from 'node:url';
import { Agent, EchoLLM } from '../src/mini_pi/index.ts';
import { SocketRpcClient } from '../src/rpc/client.ts';
import { Gateway } from '../src/rpc/gateway.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const gateway = new Gateway({
    createAgent: (sessionId) => new Agent({ streamFn: new EchoLLM(`[${sessionId}]`).streamFn }),
  });
  await gateway.listen({ kind: 'tcp', host: '127.0.0.1', port: 0 });

  const clientA = await SocketRpcClient.connect(gateway.address!);
  const clientB = await SocketRpcClient.connect(gateway.address!);
  try {
    // ── 共享会话：两个客户端都在 default ──
    const eventsA = clientA.collectEvents();
    const eventsB = clientB.collectEvents();
    await clientA.prompt('共享会话消息');
    const [fromA, fromB] = await Promise.all([eventsA, eventsB]);
    log(`共享会话：A 收到 ${fromA.length} 条事件；B（非发起方）收到 ${fromB.length} 条事件`);
    log(`B 收到的事件含 agent_end=${fromB.some((e) => e.type === 'agent_end')}，含 agent_settled=${fromB.some((e) => e.type === 'agent_settled')}`);
    log(`B 读到的回答: "${await clientB.getLastAssistantText()}"`);

    // ── 会话隔离：B 切到新会话 other ──
    log('');
    const attached = await clientB.request<{ sessionId: string; messageCount: number }>({ type: 'attach', sessionId: 'other' });
    log(`B attach 到新会话: sessionId=${attached.sessionId}，初始 messageCount=${attached.messageCount}`);
    await clientB.promptAndWait('隔离会话消息');
    log(`B 在新会话的回答: "${await clientB.getLastAssistantText()}"，该会话 messageCount=${(await clientB.getState()).messageCount}`);
    log(`A 仍在 default 会话: 回答="${await clientA.getLastAssistantText()}"，messageCount=${(await clientA.getState()).messageCount}`);

    const listed = await clientA.request<{ sessions: string[]; clients: number }>({ type: 'list_sessions' });
    log(`list_sessions → 会话列表=[${listed.sessions.join(', ')}]，在线客户端=${listed.clients}`);
  } finally {
    clientA.close();
    clientB.close();
    await gateway.close();
  }
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/10_compaction.ts（全文 52 行）
/**
 * demo 10：上下文压缩 —— token 估算、阈值判断、结构化摘要替换旧消息。
 * 运行：npm run demo:10
 */

import {
  MockLLM,
  compactMessages,
  createModel,
  createSystemMessage,
  createUserMessage,
  createAssistantMessage,
  estimateContextTokens,
  shouldCompact,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const model = createModel({ id: 'compact-demo', contextWindow: 160, maxTokens: 64 });
  const messages = [
    createSystemMessage('你是工程助手。'),
    createUserMessage('第一轮：把统计脚本改成支持空数组。'.repeat(3)),
    createAssistantMessage([{ type: 'text', text: '已分析 stats.ts，average 与 max 在空数组时会返回 NaN。' }]),
    createUserMessage('第二轮：补充测试并说明改动。'.repeat(3)),
    createAssistantMessage([{ type: 'text', text: '已补 3 个测试，并记录输入边界。' }]),
    createUserMessage('第三轮：最后跑一遍检查。'),
    createAssistantMessage([{ type: 'text', text: '检查已通过。' }]),
  ];
  const before = estimateContextTokens(messages);
  log(`压缩前估算 token: ${before}`);
  log(`shouldCompact(window=160, reserve=20): ${shouldCompact(before, model.contextWindow, { reserveTokens: 20, keepRecentMessages: 2 })}`);

  const llm = new MockLLM([
    { text: '## 目标\n改造 stats.ts 空数组行为\n## 已完成\n分析、补测试、说明改动\n## 待办与下一步\n跑检查并汇总' },
  ]);
  const result = await compactMessages({
    messages,
    model,
    streamFn: llm.streamFn,
    settings: { reserveTokens: 20, keepRecentMessages: 2 },
  });
  log(`compacted=${result.compacted} reason=${result.reason}`);
  log(`压缩前 ${result.tokensBefore} → 压缩后 ${result.tokensAfter}`);
  log(`摘要首行: ${result.summary?.split('\n')[0]}`);
  log(`压缩后消息角色: ${result.messages.map((m) => m.role).join(' → ')}`);
  log(`摘要请求携带旧消息条数（含提示词 1 条）: ${llm.requests[0].messages.length}`);
  log(`保留最近消息内容含"第三轮": ${result.messages.some((m) => m.role === 'user' && m.content.includes('第三轮'))}`);
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/11_memory.ts（全文 30 行）
/**
 * demo 11：项目记忆 —— 从工作目录向上扫描 AGENTS.md，同目录 override 优先，拼进系统提示。
 * 运行：npm run demo:11
 */

import * as path from 'node:path';
import { Agent, MockLLM, buildSystemPromptWithMemory, loadProjectMemory } from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const cwd = path.resolve(import.meta.dirname, '..', 'examples', 'memory-workspace', 'apps', 'service');
  const files = await loadProjectMemory(cwd);
  log(`从 ${path.relative(path.resolve(import.meta.dirname, '..'), cwd).split(path.sep).join('/')} 向上发现 ${files.length} 个约定文件（根目录在前）:`);
  for (const file of files) log(`  - ${file.displayPath}: ${file.content.split('\n')[0]}`);

  const systemPrompt = buildSystemPromptWithMemory('你是一个严谨的工程助手。', files);
  log('系统提示包含 service 覆盖约定: ' + systemPrompt.includes('Markdown 表格'));
  log('系统提示未加载被覆盖的 AGENTS.md: ' + !systemPrompt.includes('被忽略的同目录文件'));

  const llm = new MockLLM([{ text: '已按项目约定输出 Markdown 表格。' }]);
  const agent = new Agent({ streamFn: llm.streamFn, systemPrompt });
  await agent.prompt('整理 service 的输出');
  const sent = llm.requests[0].messages[0];
  log(`模型请求的 system 消息包含根目录约定（人民币元）: ${sent.role === 'system' && sent.content.includes('人民币元')}`);
  log(`最终回答: ${agent.getLastAssistantText()}`);
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/12_tool_filter.ts（全文 38 行）
/**
 * demo 12：工具可见性筛选 —— include / exclude 通配规则，只把需要的工具交给模型。
 * 运行：npm run demo:12
 */

import * as path from 'node:path';
import {
  Agent,
  MockLLM,
  createDefaultTools,
  hiddenToolNames,
  selectTools,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const workspace = path.resolve(import.meta.dirname, '..', 'examples', 'workspace');
  const all = createDefaultTools(workspace);
  log(`全部工具: ${all.map((t) => t.name).join(', ')}`);

  const readOnly = selectTools(all, { include: ['read', 'write', 'edit'], exclude: ['edit'] });
  log(`include=[read, write, edit] exclude=[edit] → ${readOnly.map((t) => t.name).join(', ')}`);
  log(`被隐藏: ${hiddenToolNames(all, { include: ['read', 'write', 'edit'], exclude: ['edit'] }).join(', ')}`);

  const noBash = selectTools(all, { exclude: ['bash'] });
  log(`exclude=[bash] → ${noBash.map((t) => t.name).join(', ')}`);

  const llm = new MockLLM([{ text: '只使用只读与写入能力。' }]);
  const agent = new Agent({ streamFn: llm.streamFn, tools: readOnly });
  await agent.prompt('看看当前文件');
  const declared = llm.requests[0].tools.map((t) => t.name);
  log(`模型请求里的工具声明: ${declared.join(', ')}`);
  log(`最终回答: ${agent.getLastAssistantText()}`);
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/13_planning.ts（全文 59 行）
/**
 * demo 13：任务规划扩展 —— write_todos 工具 + tool_call 计划闸门。
 * 运行：npm run demo:13
 */

import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import {
  Agent,
  ExtensionRunner,
  MockLLM,
  createDefaultTools,
  getMessageText,
  loadExtensionFromFile,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const extensionFile = path.resolve(import.meta.dirname, '..', 'examples', 'planning', 'planning.ts');
  const workspace = await fs.mkdtemp(path.join(os.tmpdir(), 'pi-plan-'));
  try {
    const runner = new ExtensionRunner({ cwd: workspace });
    const loaded = await loadExtensionFromFile(extensionFile, runner);
    log(`加载规划扩展: ${loaded.ok ? '成功' : `失败（${loaded.error}）`}`);
    log(`扩展注册的工具: ${runner.tools.map((t) => t.name).join(', ')}`);
    log(`扩展注册的命令: ${runner.listCommands().map((c) => `/${c.name}`).join(', ')}`);

    const llm = new MockLLM([
      { toolCalls: [{ name: 'write', arguments: { path: 'notes.txt', content: 'hello' } }] },
      { toolCalls: [{ name: 'write_todos', arguments: { todos: [{ content: '写入 notes.txt', status: 'in_progress' }] } }] },
      { toolCalls: [{ name: 'write', arguments: { path: 'notes.txt', content: 'hello' } }] },
      { text: '已按计划写入 notes.txt。' },
    ]);
    const agent = new Agent({
      streamFn: llm.streamFn,
      tools: createDefaultTools(workspace),
      extensions: runner,
    });
    const result = await agent.prompt('把 hello 写到 notes.txt');
    log('');
    log(`prompt 状态=${result.status}；模型调用次数=${llm.callCount}`);
    for (const message of agent.getMessages()) {
      if (message.role !== 'toolResult') continue;
      log(`  - ${message.toolName}: isError=${message.isError} "${getMessageText(message).split('\n')[0]}"`);
    }
    log(`最终回答: ${agent.getLastAssistantText()}`);
    const todos = await agent.prompt('/todos');
    log(`/todos → ${todos.commandOutput}`);
    log(`文件已写入: ${(await fs.readFile(path.join(workspace, 'notes.txt'), 'utf8')) === 'hello'}`);
    log(`appendEntry 记录条数: ${runner.entries.length}`);
  } finally {
    await fs.rm(workspace, { recursive: true, force: true });
  }
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/14_mcp.ts（全文 56 行）
/**
 * demo 14：MCP 桥接 —— 连接本地 mock MCP 服务，deferred 暴露 + tool_search 按需加载。
 * 运行：npm run demo:14
 */

import * as path from 'node:path';
import {
  Agent,
  McpStdioClient,
  MockLLM,
  createMcpBridge,
  getMessageText,
} from '../src/mini_pi/index.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const serverPath = path.resolve(import.meta.dirname, '..', 'examples', 'mcp', 'mock_mcp_server.mjs');
  const client = new McpStdioClient('mock', {
    command: process.execPath,
    args: [serverPath],
    requestTimeoutMs: 5000,
  });
  client.start();
  try {
    let agent: Agent | undefined;
    const bridge = await createMcpBridge({
      serverName: 'mock',
      client,
      exposure: 'deferred',
      activate: (tool) => agent?.addTool(tool),
    });
    log(`MCP 服务发现工具(${bridge.allToolNames.length}): ${bridge.allToolNames.join(', ')}`);
    log(`deferred 模式初始交给模型的工具: ${bridge.tools.map((t) => t.name).join(', ')}`);

    const llm = new MockLLM([
      { toolCalls: [{ name: 'tool_search', arguments: { query: 'weather' } }] },
      { toolCalls: [{ name: 'mcp__mock__weather_lookup', arguments: { city: '深圳' } }] },
      { text: '查询完成：深圳晴，26°C（mock 数据）。' },
    ]);
    agent = new Agent({ streamFn: llm.streamFn, tools: bridge.tools });
    const result = await agent.prompt('查一下深圳天气');
    log(`prompt 状态=${result.status}；模型调用次数=${llm.callCount}`);
    log(`加载后模型可见工具: ${agent.state.tools.map((t) => t.name).join(', ')}`);
    for (const message of agent.getMessages()) {
      if (message.role !== 'toolResult') continue;
      log(`  - ${message.toolName}: isError=${message.isError} "${getMessageText(message)}"`);
    }
    log(`最终回答: ${agent.getLastAssistantText()}`);
  } finally {
    client.close();
  }
}

const { pathToFileURL } = await import('node:url');
if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}
// ── demos/run_all.ts（全文 50 行）
/**
 * 依次运行全部 demo，把每个 demo 的输出写入 outputs/expected/demo_XX_*.txt。
 *
 * 运行：npm run run:all
 * 这些快照文件同时被 tests/demos.test.ts 用来校验“demo 仍按预期运行、输出保持确定性”：
 * 如果改了源码导致输出变化，要么是有意改进（重新生成快照并提交），要么是回归（修代码）。
 */

import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { pathToFileURL } from 'node:url';

type DemoModule = { run: (log: (line: string) => void) => Promise<void> };
type DemoEntry = { file: string; load: () => Promise<DemoModule> };

export const DEMOS: DemoEntry[] = [
  { file: 'demo_01_loop.txt', load: () => import('./01_loop.ts') },
  { file: 'demo_02_tool_hooks.txt', load: () => import('./02_tool_hooks.ts') },
  { file: 'demo_03_truncation.txt', load: () => import('./03_truncation.ts') },
  { file: 'demo_04_queues.txt', load: () => import('./04_queues.ts') },
  { file: 'demo_05_extensions.txt', load: () => import('./05_extensions.ts') },
  { file: 'demo_06_resources.txt', load: () => import('./06_resources.ts') },
  { file: 'demo_07_rpc_stdio.txt', load: () => import('./07_rpc_stdio.ts') },
  { file: 'demo_08_rpc_socket.txt', load: () => import('./08_rpc_socket.ts') },
  { file: 'demo_09_gateway.txt', load: () => import('./09_gateway.ts') },
  { file: 'demo_10_compaction.txt', load: () => import('./10_compaction.ts') },
  { file: 'demo_11_memory.txt', load: () => import('./11_memory.ts') },
  { file: 'demo_12_tool_filter.txt', load: () => import('./12_tool_filter.ts') },
  { file: 'demo_13_planning.txt', load: () => import('./13_planning.ts') },
  { file: 'demo_14_mcp.txt', load: () => import('./14_mcp.ts') },
];

export async function runAll(quiet = false): Promise<void> {
  const outputDir = path.resolve(import.meta.dirname, '..', 'outputs', 'expected');
  await fs.mkdir(outputDir, { recursive: true });
  let totalLines = 0;
  for (const demo of DEMOS) {
    const mod = await demo.load();
    const lines: string[] = [];
    await mod.run((line) => lines.push(line));
    await fs.writeFile(path.join(outputDir, demo.file), `${lines.join('\n')}\n`, 'utf8');
    if (!quiet) console.log(`${demo.file} ← ${lines.length} 行`);
    totalLines += lines.length;
  }
  if (!quiet) console.log(`已写入 ${DEMOS.length} 个预期输出文件到 outputs/expected（共 ${totalLines} 行）`);
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await runAll();
}
```

## 附录 E　面试 50 题

| 编号 | 问题 | 答题要点 |
|---|---|---|
| 1 | 什么是 Harness | 模型之外的运行时：循环、工具、上下文、记忆、扩展、协议与安全 |
| 2 | 模型与 Harness 如何分工 | 模型理解与生成，Harness 执行、状态、安全与协议 |
| 3 | PI 三层包是什么 | pi-ai 模型适配、pi-agent 循环、coding-agent 宿主 |
| 4 | Loop 为什么双层 | 内层工具与 steering，外层 follow-up 与结束条件 |
| 5 | steering 与 follow-up 区别 | steering 下一轮前插入，follow-up 本轮结束时再开一轮 |
| 6 | abort 后发生什么 | 当前输出中断，返回 aborted 并广播收尾事件 |
| 7 | 参数校验失败如何处理 | 转 isError 工具结果回灌给模型自愈 |
| 8 | 工具抛异常怎么办 | 捕获为 isError 结果，循环不崩溃 |
| 9 | 并行执行如何保序 | Promise.all 按调用顺序返回结果再转消息 |
| 10 | 何时整批串行 | 批内任一工具声明 sequential |
| 11 | terminate 语义 | 整批结果全为真时不再请求模型 |
| 12 | 截断保护 | stopReason 为 length 时整批拒绝并提示重发 |
| 13 | maxTurns 作用 | 防止工具调用死循环与费用失控 |
| 14 | 运行中再 prompt 会怎样 | 并发保护直接抛错，改用 steer、followUp 或 abort |
| 15 | agent_settled 作用 | 所有 prompt 路径结束后广播，供 RPC 判空闲 |
| 16 | 消息有哪四种角色 | system、user、assistant、toolResult |
| 17 | assistant content 为什么是数组 | 可同时包含思考、文本与多个工具调用 |
| 18 | 工具结果如何配对 | 通过 toolCallId |
| 19 | StopReason 四种值 | stop、length、error、aborted |
| 20 | Usage 包含什么 | 输入、输出、缓存读写、总 token 与成本 |
| 21 | 压缩触发条件 | 上下文 token 大于 contextWindow 减 reserveTokens |
| 22 | 为什么保留 16384 | 给模型输出留空间，避免没有输出额度 |
| 23 | 切点为什么对齐 user | 避免拆开一轮工具调用与结果 |
| 24 | 摘要失败怎么办 | 返回 summary_failed 并保留原历史 |
| 25 | 工具输出如何保护上下文 | 单行截断、分页读取、头部或尾部截断并说明 |
| 26 | 为什么系统提示保持稳定 | 提示缓存命中，避免模型困惑 |
| 27 | PI 有内置规划器吗 | 没有 plan mode 与子智能体，靠提示与扩展 |
| 28 | 规划扩展如何实现 | write_todos 工具加 tool_call 计划闸门加 appendEntry |
| 29 | 委派如何隔离上下文 | 子 Agent 独立消息列表，只返回最终文本 |
| 30 | 项目记忆加载顺序 | 从 cwd 向上扫描，每个目录按候选顺序取第一个 |
| 31 | AGENTS.override 优先级 | 同目录存在 override 时忽略普通文件 |
| 32 | 记忆为何按真实路径去重 | 避免 worktree 或符号链接重复注入 |
| 33 | SessionManager 解决什么 | 会话持久化、树形分叉、压缩条目与恢复 |
| 34 | Skill 与 Memory 区别 | 技能是可复用方法按需加载，记忆是长期约定每次注入 |
| 35 | 默认工具有哪些 | read、write、edit、bash |
| 36 | read 如何防大文件 | 单行截断加 offset 与 limit 分页 |
| 37 | edit 为什么要求唯一匹配 | 防止误改多处，找不到或多处都报错 |
| 38 | 工作区越界如何拒绝 | resolveInWorkspace 比较相对路径 |
| 39 | 工具筛选优先级 | exclude 高于 include |
| 40 | MCP 四种暴露方式 | direct、deferred、codemode、hidden |
| 41 | MCP 工具如何命名 | mcp__server__tool |
| 42 | deferred 如何生效 | tool_search 匹配后 activate，下一轮声明工具 |
| 43 | stdio MCP 如何处理半包 | StringDecoder 加按行缓冲 |
| 44 | 请求超时与关闭怎么处理 | 定时器拒绝并从 pending 删除，关闭时拒绝全部挂起请求 |
| 45 | 扩展四个入口 | on、registerTool、registerCommand、appendEntry |
| 46 | 扩展抛错怎么隔离 | 包装捕获写 diagnostics 并返回 undefined |
| 47 | 热加载如何绕过缓存 | 动态 import URL 追加时间戳查询参数 |
| 48 | RPC 长任务如何回执 | 先回 started，再用事件流推送，以 agent_settled 结束 |
| 49 | JSONL 为什么不用 readline | U+2028 与 U+2029 会被误当换行 |
| 50 | 网关如何隔离会话 | 每会话独立 Agent 与订阅者集合，命令单播事件广播 |
