# 第零篇 前置课：从 LangGraph 到 DeerFlow 的最小内核

## 0.1 DeerFlow 是什么：从 Deep Research 到 Super-Agent Harness

### 一、本章目标与前置

本节先固定版本基线与工程定位，后续所有章节引用的路径、字段名、事件名都以该基线为准。目标如下：

1. 说清 DeerFlow 在工程上的层次：它不是一个单点提示词工程，而是一套 LangGraph 之上的 Super-Agent Harness，附带可部署的 Gateway、沙箱、技能、MCP、子代理与审批运行面。
2. 区分「Harness 包」与「App 包」的单向边界：harness 提供可复用的图、状态、中间件与运行时原语，app 层负责 HTTP 网关、鉴权与业务装配。
3. 建立本教程的双轨读法：真实源码（harness/app 路径 + 行号）对照纯 Python 的 `mini_deerflow` 离线复刻，再用可运行 demo 与确定性快照验证。

前置概念：你应当已经知道 LLM Agent 的基本循环（模型决策 → 工具调用 → 观察结果 → 继续决策），以及 StateGraph、checkpointer、消息列表这些 LangGraph 基础术语；这些术语在 0.2、0.3 节会逐一落到代码契约上。读完本节，你应当能回答：DeerFlow 与「一个写在 prompt 里的研究脚本」在工程边界上差在哪几层，为什么源码要拆成 harness 与 app 两个包。

### 二、术语卡

| 术语 | 定义 | 源码/代码位置 |
|---|---|---|
| Harness | 可复用的 Agent 装配与运行时骨架：图、状态 schema、中间件、工具、沙箱抽象、运行事件与检查点，不绑定具体 HTTP 框架 | `backend/packages/harness/deerflow/` |
| App | 面向部署的应用层：FastAPI 网关、路由、鉴权、配置装配与渠道接入，依赖 harness 而不被 harness 反向依赖 | `backend/app/` |
| Lead Agent | 面向用户会话的主编排图，持有模型、工具、中间件链与线程状态，子代理由它通过委派工具派生 | `agents/lead_agent/agent.py` |
| Assembly | 装配动作：把模型、工具、中间件、技能、策略绑定成一个可复用的 Agent 定义，运行时再按会话创建独立上下文 | `agents/__init__.py` 中 `make_lead_agent` |
| Snapshot | demo 运行产出的确定性 JSON 记录，用于离线校验字段、事件名与计数是否与基线一致 | `mini_deerflow/snapshot.py` |

**包契约说明**：真实仓库的版本基线为 `bytedance/deer-flow` commit `8466bb9ec06b518a254625ec0c9268ad8aea7ceb`，后端清单版本 `2.3.0-dev`，要求 Python `>=3.12`。harness 包名为 `deerflow-harness`，应用包名 `deer-flow`；两者共享同一版本号，但依赖方向是 app → harness。`agents/__init__.py` 的 `__all__` 只对外暴露最小公共面：图工厂、状态类型与运行时特性标记，内部实现全部走懒加载 `__getattr__`，避免包根导入把整条模型/工具链拉进来。

### 三、真实源码与 mini 实现逐段讲解

先看 harness 包清单的头部，它定义了包身份、版本与 Python 基线：

{{include:real:../pyproject.toml#L1-L5}}

这一段只有四条事实：包名 `deerflow-harness`、版本 `2.3.0-dev`、定位是「DeerFlow agent harness framework」、要求 Python `>=3.12`。工程取舍在于：harness 包把自己定位成框架而不是应用，因此版本号独立于具体部署形态，Python 下限锁定到 3.12 是因为运行时用到了 `from __future__ import annotations` 之外的 3.12 类型与异步语义。失败路径：如果运行环境 Python 版本低于下限，包应在安装期或启动期显式失败，而不是在某个类型注解解析时抛出晦涩的 `TypeError`。

再看 harness 的公共出口 `agents/__init__.py`：

{{include:real:agents/__init__.py#L1-L39}}

前半部分是 `__all__` 公共契约：`create_deerflow_agent`、`RuntimeFeatures`、`Next`、`Prev`、`make_lead_agent`、`SandboxState`、`DeltaThreadState`、`ThreadState`。注意 `make_lead_agent` 被刻意写成模块级具体函数，而不是只挂在 `__getattr__` 上——注释明确说明：LangGraph Server 直接从模块的 `__dict__` 解析已配置的图工厂，入口点必须是可被静态解析的函数对象；这是一个被框架约束反向决定的设计。`make_lead_agent` 内部先 `prime_enabled_skills_cache()` 预热技能缓存，再委托给 `lead_agent` 子模块的工厂。后半部分的懒加载 `__getattr__` 是第二道边界：状态类型 `ThreadState` 等只有在真正被引用时才从 `thread_state` 导入，包根 `import` 的成本被压到最低。

mini 侧的包出口对应一个扁平的命名空间，把真实 harness 的模块内聚压缩成一组平铺导出：

{{include:mini_deerflow/__init__.py#L1-L50}}

`mini_deerflow/__init__.py` 第 1–4 行的 docstring 先声明离线约束：不依赖 LangGraph / LangChain / 第三方库（文档构建用的 python-docx 除外）。第 7 行起把装配、审批、配置、图、HTTP、MCP、消息、模型、运行时、沙箱、安全、技能、快照、子代理、工具、工作区等子系统的符号集中导出。与真实源码的差异是结构性的：真实 harness 按职责拆成十几个包内目录，mini 把每个子系统收敛成单文件，导出清单仍是同一套概念命名，便于逐章对照「真实模块群 ↔ mini 单文件」。

| 维度 | 真实 DeerFlow | mini_deerflow | 差异 |
|---|---|---|---|
| 包结构 | `packages/harness/deerflow/` 多目录多模块，app 层在 `backend/app/` | 单包 `mini_deerflow/`，每子系统一个 `.py` | mini 合并了模块划分，保留概念与命名 |
| 公共出口 | `__all__` + 懒加载 `__getattr__`，图工厂必须是模块级函数 | 包根直接 `from .x import ...` 平铺导出 | mini 不模拟 LangGraph Server 的工厂解析约束 |
| 版本基线 | harness `2.3.0-dev`，Python `>=3.12` | 离线教学包，不声明运行版本 | 版本/依赖事实以真实清单为准 |
| 依赖方向 | app → harness，harness 不反向 import app | `http.py` 调 `agent.py`，无独立 app 包 | 单向边界在 demo_01 用依赖边列表显式断言 |

### 四、动手验证

本节无 demo，先用一张文本拓扑图建立整体心智模型。图中实线为运行时调用方向，虚线为装配期依赖方向：

```text
                         浏览器 / IM 渠道
                                │ HTTP / SSE
                ┌───────────────▼───────────────┐
  app 层        │  FastAPI Gateway (app/)       │  路由 · 鉴权 · 渠道 · 配置
                └───────────────┬───────────────┘
                                │ 依赖（单向）
                ┌───────────────▼───────────────┐
  harness 层    │  Lead Agent 图 (agents/)      │
                │  ├─ Middlewares (中间件链)     │
                │  ├─ Tools · Skills · MCP       │
                │  ├─ Subagents · Approvals      │
                │  ├─ Runtime: RunManager /      │
                │  EventStore / StreamBridge     │
                │  └─ Checkpointer (状态持久化)   │
                └───────────────┬───────────────┘
                                │ 抽象接口
                ┌───────────────▼───────────────┐
  外部资源      │  Model Provider · Sandbox · DB │
                └───────────────────────────────┘
```

对照真实源码的落点：app 层入口在 `backend/app/gateway/app.py`，harness 层主编排图在 `agents/lead_agent/agent.py`，运行时原语在 `runtime/`，状态定义在 `agents/thread_state.py`。你可以在本机参考克隆目录 `D:\日常办公\harness-tutorial\_refs\deer-flow\backend` 下按这张图定位每个文件。

**改造练习**：打开 `mini_deerflow/__init__.py`，找到 `compare_harnesses` 的导出位置（对应 `mini_deerflow/compare.py`），不改动任何实现，只对照真实源码表 `docs/real_source_map.md`，列出 harness 包内目录里「在 mini 中有对应文件」与「mini 暂未复刻」的各 3 项。

### 五、自测题与答案

**1. 为什么 `make_lead_agent` 必须是模块级具体函数，而不能只通过 `__getattr__` 懒加载？**

答案：LangGraph Server 从模块的 `__dict__` 直接解析已配置的图工厂，要求入口点是可静态拿到的函数对象；只挂在 `__getattr__` 上的名字在模块字典里不可见，工厂解析会失败。这是框架运行约束反向决定的设计，不是代码风格选择。

**2. harness 包与 app 包的依赖方向是什么？为什么不能反向依赖？**

答案：方向是 app → harness。harness 提供可复用的图、状态、中间件与运行时原语，app 提供网关、鉴权与装配；若 harness 反向 import app，框架就被绑定到某一套 HTTP 部署形态，无法作为独立骨架被其他宿主复用。单向边界保证 harness 可以脱离网关单独测试与迁移。

**3. `agents/__init__.py` 为什么用懒加载 `__getattr__` 导出状态类型？**

答案：压低包根导入成本。`ThreadState` 等类型导入会连带消息、归约器、Pydantic 模型等依赖链；`__all__` 只声明契约，真正引用时才触发 `thread_state` 模块加载，避免 `import deerflow.agents` 就拖入整条依赖链。

**4. 判断：mini_deerflow 复刻了真实 harness 的模块目录划分。**

答案：错误。mini 把每个子系统收敛成单文件，合并了模块划分；它复刻的是概念命名、状态字段与行为契约，而不是目录结构。对照时应以「真实模块群 ↔ mini 单文件」为单位，不能按文件一一对应。

## 0.2 Harness 最小内核：StateGraph、状态归约、线程与检查点

### 一、本章目标与前置

DeerFlow 的执行底座是 LangGraph StateGraph，本节把最小内核拆成三件事：状态 schema 与归约器（reducer）、线程（thread）与检查点（checkpoint）、从检查点恢复的语义。目标如下：

1. 读懂真实 `ThreadState` 的字段契约，理解哪些字段是覆盖语义、哪些是合并/追加语义。
2. 理解 checkpointer 的双模式（full / delta）与进程级冻结、失败即关闭（fail-closed）的安全语义。
3. 在 mini 侧用零依赖的 `StateGraph` 复刻条件边、循环、归约器与检查点历史，并用 `prelude_01` demo 验证。

前置：0.1 节的包边界；本节之前你不需要看过完整 LangGraph 文档，0.3 节再补消息与流式事件协议。读完本节，你应当能回答：一次 Agent 循环的每一步结束后状态如何落盘，线程身份由什么字段标识，恢复时为什么不能静默地把部分状态当成空状态。

### 二、术语卡

| 术语 | 定义 | 源码/代码位置 |
|---|---|---|
| StateGraph | 以状态 schema 为中心的图：节点读状态、返回状态补丁，归约器把补丁合并回状态 | `mini_deerflow/graph.py` `StateGraph` |
| Reducer | 状态字段的合并函数：决定新旧值是覆盖、追加还是按键合并；未声明归约器的字段默认覆盖 | `mini_deerflow/messages.py` `add_messages` |
| Thread | 一次用户会话的身份单元，由 `thread_id` 标识；同一线程的多个 run 共享同一状态历史 | `runtime/checkpointer` 配置 |
| Checkpoint | 某一 super-step 结束后的状态快照，携带 `checkpoint_id`、`step`、`next` 与父检查点指针 | `mini_deerflow/graph.py` `Checkpoint` |
| Checkpoint 模式 | 全量快照（full）或增量通道（delta，sentinel blob + 逐步写入）；模式在构建时冻结，跨模式读取失败即关闭 | `runtime/checkpoint_mode.py` |

**状态契约说明**：真实 `ThreadState` 继承 LangGraph 的 `AgentState`，消息通道由框架提供，其余字段各自带归约器。归约器的关键责任是幂等合并：同一 super-step 的重复写入、从 delta 快照重放时的追加顺序，都必须由归约器保证结果稳定。检查点模式不是可热切换的运行参数：进程启动后模式即冻结，写入元数据标记，读取前先做兼容性校验。

### 三、真实源码与 mini 实现逐段讲解

先看真实 `ThreadState` 的字段声明：

{{include:real:agents/thread_state.py#L486-L512}}

`ThreadState` 从第 486 行开始：`sandbox`、`thread_data` 是线程工作区与沙箱状态；`title`、`summary_text` 是派生展示字段；`artifacts`、`todos`、`goal`、`goal_outcome`、`delegations`、`skill_context`、`tool_artifacts`、`task_notes`、`viewed_images` 等都绑定了专属归约器（如 `merge_artifacts`、`merge_todos`、`merge_goal`、`merge_viewed_images`），含义是「按标识合并、按策略裁剪」而不是整体覆盖；`durable_context_snapshot` 是冻结的持久上下文视图，重放时套用当前 PII 策略；`background_tasks`、`imported_history` 等由服务端持有。设计取舍：展示类字段（标题、摘要）走覆盖，累积类字段（产物、待办、委派、技能上下文）走合并，否则一次工具回执就会把历史产物清空。失败路径：归约器必须跳过非法条目而不是让一个坏写入口阻塞后续所有产物捕获，线程状态不能被单条脏数据拖垮。

再看检查点模式的冻结与门控：

{{include:real:runtime/checkpoint_mode.py#L22-L69}}

`CheckpointModeMismatchError` 与 `CheckpointModeReconfigurationError` 是两类失败：前者是跨模式读取，后者是运行进程内试图热切换模式。第 30–31 行的两个模块级变量是进程冻结状态；`freeze_checkpoint_channel_mode` 第一次调用时记录模式，之后再遇到不同模式直接抛 `CheckpointModeReconfigurationError`。`freeze_checkpoint_snapshot_frequency` 同样冻结快照节奏——它被编译进图的通道表，和模式一样必须在所有共享同一检查点库的进程间保持一致。安全语义是 fail-closed：full 模式进程读到 delta 检查点时直接抛错，而不是把空/部分状态当作合法状态返回；只有 full → delta 是被支持的迁移方向。

mini 侧先复刻状态归约器与检查点数据结构：

{{include:mini_deerflow/graph.py#L1-L70}}

`graph.py` 第 24–35 行给出三个基础归约器：`append_list` 追加列表、`merge_dict` 按键合并字典、`replace` 直接覆盖。`to_jsonable`/`from_jsonable` 把消息对象序列化进检查点，反序列化时用 `__message__` 标记还原类型。第 61–70 行的 `Checkpoint` 数据类携带线程身份、单调 `checkpoint_id`、`step`、`next`、状态副本、父指针、状态标记与元数据。与真实源码的差异：mini 不区分 full/delta 两种存储形态，检查点就是整份状态副本；模式冻结与跨模式门控在本章只做概念映射，对应实现见真实 `checkpoint_mode.py`。

mini 的图运行时把归约器挂到状态 schema 上：

{{include:mini_deerflow/graph.py#L231-L296}}

`_merge`（第 231–242 行）是状态合并的核心：先深拷贝当前状态，遍历补丁里的每个键；schema 里登记了归约器就调用归约器合并，否则直接深拷贝覆盖。`get_state` 按 `configurable.thread_id` 与可选 `checkpoint_id` 取检查点；`update_state` 以某个基础检查点为底合并补丁，写入一条 `step + 1`、`parent_id` 指回基础检查点的新检查点。这里对应真实 LangGraph 的 `update_state(..., as_node=...)` 语义：状态补丁必须落到一个已注册节点名下，避免出现无主写入。

| 维度 | 真实 DeerFlow | mini_deerflow | 差异 |
|---|---|---|---|
| 状态字段 | `ThreadState` 二十余个字段，累积类字段带专属归约器 | schema 为 dict，归约器按键登记 | mini 字段少，归约器类型覆盖追加/合并/覆盖三种 |
| 检查点模式 | full/delta 双模式，进程冻结，元数据标记，fail-closed | 单一内存副本检查点 | mini 不模拟增量通道与跨模式门控 |
| 状态合并 | 归约器跳过非法条目，坏写入口不阻塞后续捕获 | `_merge` 深拷贝后按键归约 | mini 不实现条目级容错裁剪 |
| 恢复身份 | `thread_id` + `checkpoint_id` 定位历史 | `configurable.thread_id` + `checkpoint_id` | 身份契约一致 |

### 四、动手验证

{{include:demos/prelude_01_state_graph.py}}

PowerShell 运行命令（在 `deerflow_tutorial` 目录下；Windows PowerShell 用 `;` 分隔命令，不要用 `&&`）：

```powershell
python demos/prelude_01_state_graph.py
```

快照关键片段：

{{include:snapshots/prelude_01_state_graph.json#L1-L25}}

观察点：

1. `node_sequence` 为 `["planner", "worker", "planner", "worker"]`，条件边在 `round < 2` 时回到 planner，两轮后结束——图按 super-step 推进，每步落一条检查点。
2. `final_counter` 为 `2`，`checkpoint_count` 为 `5`：入口快照 + 两轮循环各两步，最后一条检查点 `last_checkpoint_next` 为 `null`，表示图已到终点。
3. 消息归约器结果：`message_ids` 为 `["m1", "m2", "m3"]`，`message_contents` 为 `["覆盖后的第一条", "原始第二条", "追加的第三条"]`——同 id 的 `m1` 被覆盖，`m2` 保留，新 id `m3` 追加。
4. 归约器保持稳定顺序：覆盖发生在原位置，追加排在末尾，不会把新消息插到历史中间。

**改造练习**：把 `route_after_worker` 的阈值从 `2` 改为 `3`，先手工预测节点序列长度与检查点条数，再运行 demo 并用 `DEERFLOW_UPDATE_SNAPSHOTS` 环境变量刷新快照，核对预测是否一致；改完后把阈值改回 `2`。

### 五、自测题与答案

**1. 为什么累积类字段（artifacts、todos、delegations）必须绑定专属归约器，而不是默认覆盖？**

答案：默认覆盖会让后一次节点返回的空列表清空历史产物。累积类字段需要「按标识去重合并、按策略裁剪」，例如 `merge_artifacts` 按 `handle` 合并并截断到上限；归约器保证重复写入与重放追加都得到稳定结果。

**2. full 模式进程读到 delta 检查点时，为什么必须 fail-closed 而不是先把空状态返回给调用方？**

答案：delta 检查点是增量哨兵加逐步写入，full 模式把它物化会得到空或部分状态。若静默使用这份残缺状态，后续状态写入会基于错误上下文，且故障被藏在下游；fail-closed 在读取前用元数据标记直接抛 `CheckpointModeMismatchError`，让问题在边界暴露。

**3. 检查点模式与快照节奏为什么是重启必需（restart-required）而不能运行时热切换？**

答案：模式决定通道表如何存储与读取，快照节奏被编译进每个图的通道表；运行中切换会导致新旧检查点读写语义不一致。冻结后任何不匹配都在 `freeze_checkpoint_channel_mode` 处显式报错，配置变更必须重启进程生效。

**4. `update_state` 为什么要求补丁落在一个已注册节点名下？**

答案：无主状态补丁无法在图恢复时判断下一步走向，也无法在历史里定位写入来源。真实实现用单节点状态变更图把归约器写入落成一条无待办节点的检查点；mini 的 `update_state` 用 `as_node` 决定恢复后的 `next`，契约一致。

## 0.3 消息、工具调用与流式事件协议

### 一、本章目标与前置

0.2 节解决了状态与检查点，本节解决运行时可见的两条协议：消息形态（Human/AI/ToolMessage 与工具调用）和事件流（事件信封、SSE 帧、断线续传）。目标如下：

1. 读懂消息模型的角色字段、工具调用结构与消息归约器的同 id 覆盖语义。
2. 理解真实 `RunEventStore` 的事件信封契约与 `StreamBridge` 的生产者/消费者解耦模型。
3. 在 mini 侧复刻事件状态机、单调序号与 SSE 帧序列化，用 `prelude_02` demo 验证断点续传。

前置：0.2 节的线程与检查点；你需要知道 Agent 循环里「模型返回工具调用 → 工具返回 ToolMessage → 模型继续」这条链路。读完本节，你应当能回答：一条事件从工具执行到前端断线重连之间经过哪些信封层，`Last-Event-ID` 为什么能定位到具体事件。

### 二、术语卡

| 术语 | 定义 | 源码/代码位置 |
|---|---|---|
| AIMessage | 模型回合产出的消息，携带 `tool_calls`、`usage` 与 `finish_reason` | `mini_deerflow/messages.py` |
| ToolMessage | 工具执行回执，携带 `tool_call_id` 关联到发起调用的 AIMessage，`is_error` 标记失败 | `mini_deerflow/messages.py` |
| ToolCall | 一次待执行工具调用：`id`、工具名 `name`、参数 `args` | `mini_deerflow/messages.py` |
| RunEvent | 运行事件信封：单调 `seq`、`run_id`、`thread_id`、类型、载荷、命名空间 | `mini_deerflow/runtime.py` |
| StreamBridge | 生产者（worker）与消费者（SSE 端点）之间的解耦桥接，发布事件、订阅帧、心跳与结束哨兵 | `runtime/stream_bridge/base.py` |
| SSE 帧 | `id:` / `event:` / `data:` 三行组成的服务器推送事件，`id` 对应 `Last-Event-ID` 续传游标 | `mini_deerflow/runtime.py` `StreamBridge.frame` |

**事件契约说明**：真实事件存储要求：写入的事件后续可查询；同一线程内 `seq` 严格递增；`list_messages` 只返回 `category="message"` 的事件；`list_events` 返回指定 run 的全部事件；返回记录必须是与存储状态隔离的副本，修改回执或返回值不能反向污染已存记录。桥接层在事件之上再加一层 SSE 协议：`StreamEvent` 的 `id` 是单调事件号，`event` 是 SSE 事件名（如 `metadata`、`updates`、`events`、`error`、`end`），`data` 是可 JSON 序列化载荷；订阅者落后到缓冲外时返回 `StreamGap` 而不是伪造完整重放。

### 三、真实源码与 mini 实现逐段讲解

先看真实事件存储的抽象契约：

{{include:real:runtime/events/store/base.py#L83-L130}}

`RunEventStore` 抽象类第 83 行起先用 docstring 列了七条保证：事件可检索、线程内 seq 严格递增、消息事件与普通事件分离、按 run 取全量、信封字段齐全、空输入不做存储操作、可变输入与返回记录与存储状态隔离。`put` 是单条写入并返回脱离存储的快照；`put_batch` 批量写入；`put_if_absent` 是幂等写入原语——同一 run 同一事件类型只写一次，返回 `(record, created)`，供崩溃恢复后可安全重试的终态回执使用。工程取舍：把「隔离副本」写进接口契约而不是靠调用方自觉，是因为事件要同时服务运行流、历史重放与审计查询，任何一处别名引用都会污染其余链路。

再看流桥接抽象：

{{include:real:runtime/stream_bridge/base.py#L21-L124}}

第 20–35 行的 `StreamEvent` 是单帧信封：`id` 单调递增并作为 SSE `id:` 字段支持 `Last-Event-ID` 重连，`event` 是事件名，`data` 是载荷。`StreamGap`（第 37–50 行）描述订阅游标已无法完整重放：保留最早/最新可用事件号，让调用方重载持久状态后从当前尾部继续，而不是把残缺重放当成完整回放。第 53–54 行是两个哨兵：`__heartbeat__` 心跳与 `__end__` 结束。`StreamBridge` 抽象定义 `publish`（生产者入队）、`publish_end`（结束信号）、`subscribe`（消费者异步迭代器）、`cleanup`（释放资源）；心跳间隔必须为有限正数且不超过上限，`_validate_heartbeat_interval` 第 86–89 行把非法值（布尔、非数值、非有限、非正、超上限）全部拦下。

mini 消息模型对应同构字段契约：

{{include:mini_deerflow/messages.py#L38-L144}}

`BaseMessage` 携带 `content`、`name`、`id`、`metadata`；`AIMessage` 额外有 `tool_calls`、`usage`、`finish_reason`；`ToolMessage` 额外有 `tool_call_id` 与 `is_error`。`add_messages`（第 133–144 行）是 LangGraph 风格归约器：同一 id 覆盖原位，否则追加并登记新 id，保持稳定顺序。`to_dict`/`from_dict` 用角色名分派具体类型，反序列化时还原工具调用与回执关联。与真实源码的差异：mini 的 token 估算用确定性启发式（中文按字符、英文按 4 字符），真实计数依赖具体模型 tokenizer；字段契约与归约语义一致。

mini 运行时事件与桥接：

{{include:mini_deerflow/runtime.py#L18-L105}}

`RunStatus` 定义 `queued`、`running`、`completed`、`failed`、`cancelled`、`interrupted` 六种状态，`TERMINAL` 集合收敛终态。`RunEvent` 信封含 `seq`、`run_id`、`thread_id`、`type`、`data`、`namespace`；子代理事件带独立命名空间，不伪装成根事件。`InMemoryRunEventStore.append`（第 96–102 行）强制 seq 连续：期望序号与实际不符直接抛 `ValueError`，对应真实存储「线程内 seq 严格递增」的保证。

{{include:mini_deerflow/runtime.py#L250-L301}}

`StreamBridge` 第 268–278 行的 `frame` 把事件序列化成标准 SSE 帧：`id: <seq>`、`event: <type>`、`data: <JSON>`。`parse_last_event_id` 把请求头字符串解析成游标，非法值回落为 0；`stream` 同时支持 `after_seq` 与 `last_event_id` 两种续传入口，取两者较大值作为起点。与真实源码的差异：mini 桥接是进程内内存缓冲，不支持跨进程订阅、生产者租约与心跳推送；`StreamGap` 语义用截断到 `max_values_snapshots` 的值快照近似，完整实现见真实 `stream_bridge/base.py`；真实桥接只认 `Last-Event-ID`，`after_seq` 属存储层分页，不在桥接层与 `last_event_id` 取大值合并，mini 的合并入口是教学简化。

| 维度 | 真实 DeerFlow | mini_deerflow | 差异 |
|---|---|---|---|
| 消息类型 | langchain_core 消息，工具调用与回执带 id 关联 | dataclass 同构字段，角色名分派 | mini 无 LangChain 依赖，token 计数为启发式 |
| 事件信封 | seq/run_id/thread_id/type/载荷/元数据，记录隔离副本 | seq/run_id/thread_id/type/data/namespace | mini 不模拟元数据扩展字段与副本隔离 |
| 流桥 | 跨进程可插拔，支持心跳、结束哨兵、Gap、生产者租约 | 内存缓冲，SSE 帧序列化与游标续传 | mini 去掉跨进程、租约与心跳 |
| 续传 | 桥接只认 `Last-Event-ID`；`after_seq` 属存储层 REST 分页 | `after_seq` / `last_event_id` 同时给出时取大值 | mini 把两层合并在桥接入口，属教学简化 |

### 四、动手验证

{{include:demos/prelude_02_stream_protocol.py}}

PowerShell 运行命令：

```powershell
python demos/prelude_02_stream_protocol.py
```

快照关键片段：

{{include:snapshots/prelude_02_stream_protocol.json#L1-L35}}

观察点：

1. `run_id` 为 `run-0001`，`status` 为 `completed`；`event_types` 共 7 条，顺序为 `run.created`、`run.started`、两条 `message.delta`、`tool.started`、`tool.finished`、`run.finished`——终态事件由 manager 在执行结束时补发。
2. `frame_count` 为 `7`，`parsed_seqs` 为 `[1,2,3,4,5,6,7]`：每条事件序号严格连续，SSE 帧解析后 id 与序号一一对应。
3. `resumed_frame_count` 为 `5`：`after_seq=2` 从第 3 条起重放，`resumed_types` 为两条 `message.delta`、`tool.started`、`tool.finished`、`run.finished`，前两条创建/启动事件不重复下发。
4. 两种续传入口（`after_seq` 与 `Last-Event-ID=2`）得到相同结果，游标取较大值的语义生效。

**改造练习**：在 runner 里再下发一条 `tool.finished` 事件，先预测 `frame_count`、`parsed_seqs` 末位与 `resumed_frame_count`（游标仍取 2），运行后核对；注意事件类型重复时序号依然连续，不会因同类型而跳号。

### 五、自测题与答案

**1. `ToolMessage` 为什么必须携带 `tool_call_id`？**

答案：模型一个回合可能发起多个并行工具调用，回执需要按 `tool_call_id` 关联回对应的 `ToolCall`；没有这个关联，模型无法把观察结果对回发起的调用，失败回执也无法定位来源。`is_error` 则标记该回执是正常结果还是异常包装。

**2. 事件存储接口为什么要求返回记录是与存储状态隔离的副本？**

答案：事件要同时服务运行流、历史重放与审计；若返回值与存储行共享嵌套对象，调用方修改回执或历史记录就会反向污染已存数据，且故障难以定位。隔离副本把「存储不可变」变成接口层强制保证。

**3. `StreamGap` 与「返回部分历史帧」的区别是什么？**

答案：部分历史帧让订阅者误以为拿到了完整重放；`StreamGap` 显式报告游标已失效，并给出保留区间的最早/最新事件号，调用方据此重载持久状态、从当前尾部继续。桥接层不伪造完整性，是断线恢复场景下的安全边界。

**4. 心跳间隔为什么要在 `StreamBridge` 构造时校验为有限正数？**

答案：心跳是空闲保活机制，间隔为零、负数、布尔或非数值都会让保活循环行为未定义；超过上限的间隔又失去保活意义。构造期拦截非法值，避免运行到订阅循环时才暴露配置错误。

## 0.4 离线复现方法：mini_deerflow 的边界、命令与快照约定

### 一、本章目标与前置

本节固定本教程的离线复现约定：哪些东西被 mini 复刻、哪些被刻意简化，用什么命令运行 demo、刷新与校验快照，以及源码事实如何与快照对齐。目标如下：

1. 划清 `mini_deerflow` 与真实 DeerFlow 的能力边界：mini 是机制级教学复刻，不是可部署产品。
2. 掌握 demo 运行、快照刷新、快照校验与单元测试的完整命令链。
3. 理解快照 schema、确定性原则与 `SnapshotMismatch` 的判读方式。

前置：0.1–0.3 节的内核概念；你需要能在 `deerflow_tutorial` 目录下用 Python 解释器运行脚本。读完本节，你应当能回答：为什么离线 demo 不需要 API Key，改动哪些实现后必须刷新快照，快照不一致时如何定位是代码行为变了还是快照过期。

### 二、术语卡

| 术语 | 定义 | 源码/代码位置 |
|---|---|---|
| 快照（Snapshot） | demo 产出的确定性 JSON 记录，schema 为 `deerflow-snapshot/v1`，含 demo 名与归一化后的载荷 | `mini_deerflow/snapshot.py` |
| 快照刷新 | 用当前运行结果覆盖基线快照；由 `DEERFLOW_UPDATE_SNAPSHOTS=1` 或 `--update` 触发 | `scripts/update_snapshots.py` |
| 快照校验 | 运行结果与基线 JSON 逐字节比对，不一致抛 `SnapshotMismatch` 并打印差异片段 | `mini_deerflow/snapshot.py` |
| 确定性 | demo 输出不依赖时钟、随机数、网络或模型非确定性；同一输入两次运行快照一致 | `demos/_common.py` `finish` |
| 离线边界 | mini 不接真实模型供应商、数据库、容器沙箱与跨进程桥接，相关依赖以脚本化实现替代 | 本教程约定 |

**快照契约说明**：快照文档顶层含 `schema`、`demo`、`payload` 三个字段；载荷先经 `to_jsonable` 归一化（消息对象带 `__message__` 标记），再 `sort_keys` 排序后写盘。比对时先解析两侧 JSON，对载荷文本做行级 diff，差异截断到 1200 字符以内。快照不是测试断言的替代品：demo 内部仍做结构与契约断言，快照只固化字段、计数与事件序列，保证跨章节回归可被发现。

### 三、真实源码与 mini 实现逐段讲解

真实 worker 的入口签名界定了一次后台运行的装配边界，对照看 mini 保留了哪些运行时契约：

{{include:real:runtime/runs/worker.py#L1154-L1200}}

`run_agent`（第 1154 行）是后台执行 agent 的入口：参数包含桥接 `bridge`、运行管理器 `run_manager`、运行记录 `record`、运行上下文 `ctx`、图工厂 `agent_factory`、图输入、配置与中断节点等。第 1173–1180 行从 `RunContext` 解包 checkpointer、store、event_store、thread_store 等基础设施依赖，并依据是否有事件存储或心跳决定终态提交方式。第 1186–1189 行在心跳开启时用 `RunOwnedSaver` 包裹 checkpointer，使检查点写入归属到具体 run。这段代码体现的真实工程约束：运行上下文集中注入、检查点归属可追溯、终态落盘策略可切换。mini 侧的 `RunManager.execute` 保留了状态机与事件补发契约，但不模拟 RunOwnedSaver、心跳任务与孤儿恢复。

mini 快照实现全文：

{{include:mini_deerflow/snapshot.py#L1-L66}}

第 11–12 行定位工程根与快照目录；第 15–16 行 `SnapshotMismatch` 是断言错误子类。`snapshot`（第 23–56 行）先构造文档并 `sort_keys` 渲染；`update` 缺省读环境变量 `DEERFLOW_UPDATE_SNAPSHOTS`：显式 `True`、快照缺失或环境变量为 `1` 时写盘，否则读基线比对。比对失败时解析两侧 JSON，分别对载荷排序后做行级 diff，拼出 `-`/`+` 片段并抛错。`load_snapshot` 读回基线，`list_snapshots` 列清单。与真实系统的差异：真实事件持久化走数据库与 journal，mini 的快照只是离线校验文件，不承担运行时恢复职责。

**mini 刻意简化的部分（与真实 DeerFlow 的对照）**：

| 能力面 | 真实 DeerFlow | mini_deerflow 替代 |
|---|---|---|
| 模型供应 | 多供应商工厂、fallback、参数解析 | `ScriptedChatModel` 脚本化回合，无网络调用 |
| 并发与异步 | asyncio 任务、后台子代理、心跳与孤儿恢复 | 同步直调，状态机内联执行 |
| 持久化 | DB checkpointer、事件存储、journal、审计 | 内存字典 + JSON 快照文件 |
| 沙箱 | Provider 抽象、租约、本地/Docker/AIO 隔离、虚拟路径 | `LocalVirtualSandboxProvider` 内存虚拟文件系统 |
| 跨进程桥接 | Redis 等共享后端 StreamBridge、生产者租约 | 进程内 `StreamBridge` 内存缓冲 |
| 认证授权 | OAuth、授权提供方、技能/工具权限裁决 | 内存审批策略，HTTP 层简单请求头鉴权 |
| 长任务/调度 | Scheduler、cron、子代理预算与验收 | 子代理预算与契约校验，无调度器 |

### 四、动手验证

本节无 demo，命令清单如下（均在 `deerflow_tutorial` 目录下，PowerShell 环境）：

```powershell
# 运行单个 demo（以 prelude_01 为例）
python demos/prelude_01_state_graph.py

# 全量校验所有 demo 的快照（默认模式，不写盘）
python demos/run_all.py

# 刷新全部快照并生成 snapshots/INDEX.json
python scripts/update_snapshots.py

# 运行单元测试（unittest，零外部依赖）
python -m unittest discover -s tests -p "test_*.py"

# 仅在需要时刷新单个 demo 快照：先设环境变量再跑该 demo
$env:DEERFLOW_UPDATE_SNAPSHOTS="1"; python demos/prelude_01_state_graph.py; Remove-Item Env:DEERFLOW_UPDATE_SNAPSHOTS
```

命令约定与约束：

1. **无 API Key、无第三方运行依赖**：demo 不访问外网，模型回合由脚本化模型给出；唯一需要的第三方包是文档构建用的 `python-docx`，与 demo 运行无关。
2. **PowerShell 语法**：多命令用 `;` 分隔，不要用 `&&`；路径含中文时用引号包裹。
3. **快照刷新边界**：只有当行为变更被确认是预期内的，才刷新快照；`run_all.py` 默认 `--check` 模式，不会覆盖基线。
4. **快照目录**：`snapshots/<demo 名>.json`，文件名与 demo 脚本同名；新增 demo 需配套生成同名快照。

**改造练习**：运行 `python -m unittest discover -s tests -p "test_*.py"`，记录通过的测试文件数；再故意把 `mini_deerflow/messages.py` 里 `add_messages` 的覆盖逻辑改成「同 id 追加」，运行 `demos/prelude_01_state_graph.py` 观察 `SnapshotMismatch` 的 diff 片段，确认差异能定位到被改动的归约语义，然后还原代码。

### 五、自测题与答案

**1. 为什么离线 demo 不需要配置模型 API Key？**

答案：mini 的模型由 `ScriptedChatModel` 按脚本回合产出，不调用任何外部供应商；工具、沙箱、记忆也都是内存或虚拟文件实现。API Key、OAuth、数据库连接等真实部署依赖在本教程中全部由脚本化对象替代。

**2. 什么情况下应当刷新快照，什么情况下应当修代码而不是刷新快照？**

答案：行为变更是预期内的（章节调整了字段、计数或事件序列）时刷新快照；快照不一致是 bug 导致的（归约错误、状态污染、序号跳号）时，应修代码让行为回到契约，而不是用刷新覆盖掩盖回归。快照校验的价值就在于固化基线，允许刷新等于放弃回归保护。

**3. 快照文档里为什么要 `sort_keys` 后再写盘与比对？**

答案：字典构造顺序在不同实现或版本间可能不稳定，排序后写盘让同一语义的两次运行得到逐字节相同的文本；比对也基于排序后的载荷文本，避免键顺序差异制造伪 diff。

**4. mini 为什么用内存字典和 JSON 文件替代真实的 DB checkpointer 与事件存储？**

答案：教学目标是讲清状态归约、事件信封与检查点恢复的机制契约，而不是复刻数据库持久化、事务与 journal 回放。内存实现把机制暴露在最小代码量下，同时保留线程身份、单调序号、恢复与续传等接口语义；生产形态的持久化方案在真实源码 `runtime/` 对应章节阅读。
