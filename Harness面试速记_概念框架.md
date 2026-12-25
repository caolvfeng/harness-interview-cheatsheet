# Harness 面试速记：概念与框架（机制级・第 5 版・总分结构）

> 定位：面向面试快速掌握 Agent Harness。不写实现代码，但每个组件都讲到：对象字段、为什么这样设计、不这样会怎样（失败路径）、换成另一种方案行不行、
>
> **实现落点（谁负责 / 哪个字段 / 默认值 / 边界数值 / 冲突时谁优先）**
>
> 、面试追问怎么答。
> 版本演进：v1（初版 19.6KB）→ v2（机制级 50KB）→ v3（补 "实现落点 40 问" 与矛盾对齐 97KB）→ v3 修订（补 Q6/Q10 跨模块接线、边角 9 条 113KB，第 4 轮模拟面试 
>
> **46/50、10/10 题达标，通过**
>
> ）→ 
>
> **v4 终稿**
>
> （补第 4 轮残留 5 处边角：触顶盲区、Skill 续跑去重、缓存命中记账、空 schema 短路、审批无存储）。
>
> **v5 总分结构版**：重写总图为分层架构，补控制流 / 数据流两条主线与组件依赖关系表；10 个组件章统一新增 "本章导览"（问题定位 → 子部件清单 → 关系图 → 对外接口）；记忆与上下文章按 "事实层 → 度量层 → 约束层 → 装配层，压缩 / 检索为派生支路" 的数据流重写。原有字段、实现落点、40 问与追问链全部保留。
> 第 1–4 轮 "面试官 × 候选者" 双智能体评估报告见同目录 
>
> `面试官评估报告.md`
>
>  / 
>
> `_第2轮`
>
>  / 
>
> `_第3轮`
>
>  / 
>
> `_第4轮`
>
> 。
> 口径标记：
>
> **【实现】**
>
>  \= 
>
> `python_tutorial/`
>
>  权威实现的实际行为；
>
> **【生产】**
>
>  \= 教学实现未覆盖、面试可补充的工程答案。答题时先讲实现，再补一句 "生产上我会……"。
> 每节结构固定：定位 → 核心对象与字段 → 为什么这样设计 → 失败路径 → 取舍与替代方案 → 面试追问链 → 面试版回答。



***

## 〇、总图：Harness 到底是什么

**Harness 是大模型之外的运行时。** 模型负责生成文本、提出动作；Harness 负责把文本和动作变成可执行、可审计、可恢复、可治理的运行过程。

### 0.1 一张分层图：各组件站在哪一层

```
┌──────────────────────────────────────────────────────┐
│ 多Agent编排（横向扩展：spawn/fork/TaskBoard）        │
│       Agent Loop（总指挥：驱动闭环、决定停止）         │
├─────────────────────┬────────────────────────────────┤
│ LLMClient           │ Tool / MCP                     │
│ 出站 → 模型          │ 出站 → 外部世界（两个执行边界）  │
├─────────────────────┴────────────────────────────────┤
│    记忆与上下文（状态底座：日志 + 预算 + 窗口）        │
├──────────────────────────────────────────────────────┤
│    协议层（地基：Message / ToolCall 事实语言）        │
└──────────────────────────────────────────────────────┘
  横切：安全（门控拦截）｜可观测（记录留痕）
  插槽：Skill / Hook / Middleware（扩展能力）
```

读图六个要点：

1. **协议层是地基**：所有组件说同一种事实语言（Message / ToolCall），没有它，部件之间无法对接、无法持久化；
2. **记忆与上下文是状态底座**：原始事实只追加，窗口、摘要、检索都是从它派生出来的视图；
3. **两个执行边界**：LLMClient 出站到模型，Tool / MCP 出站到外部世界；外部世界的一切不可信内容，都从这两个口子进入系统；
4. **Agent Loop 是唯一总指挥**：驱动一轮轮干什么、何时停，其他组件都不自己驱动流程；
5. **安全与可观测是横切**：安全在执行链路上做门控拦截，可观测在各部件上做记录留痕，二者都不改变主干结构；
6. **Skill / Hook / Middleware 是插槽**：在预留位置扩展能力而不动主干；多 Agent 编排则是 Loop 的横向扩展。

### 0.2 两条贯穿全书的主线

**控制流（谁驱动谁、谁拦截谁）**：Agent Loop 是唯一驱动者——它调 LLMClient、调 ToolExecutor、回写日志；安全系统不驱动任何东西，只在 Tool 执行链路上做门控，拦截不合法的 ToolCall；扩展层的 Hook 可以在关键点注入内容或一票否决。一句话：**Loop 驱动，安全拦截，Hook 可否决。**

**数据流（事实怎么流动）**：一切事实先变成 Message 写进 append-only 的 SessionLog，之后永不修改；窗口、摘要、检索都是对着日志派生的新对象，同输入同输出，并自带 "我做了什么" 的元数据。一句话：**事实只追加，一切皆可派生。**

### 0.3 组件依赖关系：谁也离不开谁

| 组件 | 依赖谁 | 被谁依赖 / 服务谁 |
| -- | -- | -- |
| 协议层 | 无（地基） | 全部组件 |
| 记忆与上下文 | 协议层（Message） | Loop、压缩、检索 |
| LLMClient | 协议层（Message / LLMResponse） | Loop |
| Tool | 协议层（ToolCall / ToolResult） | Loop、MCP |
| MCP | 协议层、Tool 注册机制 | 扩展 / 启动层 |
| Skill | 协议层、记忆（注入为消息） | Loop、模型 |
| 安全 | 协议层、Tool 的风险声明 | Loop（执行前门控） |
| Agent Loop | 记忆、LLMClient、Tool、安全 | 调用方、多 Agent |
| 多 Agent 编排 | Loop（子单元内部仍是一个 Loop） | 调用方 |
| 扩展 / 启动 / 可观测 | 全部组件 | 全部组件 |

### 0.4 主链路（一次完整运行的事实流）

用户输入 → 生成 **user Message** → 写入只增不减的会话日志 → 按上下文预算组装窗口（system → 可选摘要 → 最近消息）→ 通过 **LLMClient** 调模型 → 得到 **LLMResponse** → 回写 **assistant Message** → 若有 `tool_calls`：逐个过权限门控 → **ToolExecutor** 执行 → 得到 **ToolResult** → 回写 **tool Message** → 回到调模型；若无 `tool_calls` 或触发上限则结束。

### 0.5 七个能力域（D1–D7，与后续章节对应）



| 编号 | 组成         | 一句话职责                      | 核心对象                                             |
| -- | ---------- | -------------------------- | ------------------------------------------------ |
| D1 | Agent Loop | 驱动 "模型 — 工具 — 回写" 闭环并决定何时停 | LoopResult、StepRecord                            |
| D2 | LLM 集成     | 屏蔽供应商，统一请求 / 响应 / 错误       | LLMClient、LLMResponse、LLMError                   |
| D3 | 工具与动作      | 把模型的 ToolCall 变成受控执行       | Tool、ToolResult、ToolExecutor                     |
| D4 | 记忆与上下文     | 保存原始事实、派生可用窗口              | SessionLog、ContextBudget、WindowView              |
| D5 | 安全与权限      | 执行前的硬门控与执行中的防线             | Decision、ApprovalOutcome、SandboxMode             |
| D6 | 编排         | 多执行单元的分工、隔离与依赖             | Lineage、Coordinator、TaskBoard                    |
| D7 | 扩展         | 中间件、Hooks、MCP、Skill、启动装配   | ExtensionManifest、Hook、McpClient、SkillDefinition |
| 横切 | 可观测        | 事件、审计、启动记录                 | LoopEvent、AuditRecord、BootEvent                  |



***

## 一、协议层：统一系统内部的 "事实语言"

### 0. 本章导览

**解决什么问题**：Harness 内部有 Loop、LLMClient、执行器、记忆等多个部件，彼此要不断传递 "发生了什么"。如果各说各话——字典键不统一、动作混在正文里、空值含义不清——部件之间就无法对接，事实也无法持久化、无法跨语言交换。协议层就是全系统统一的 **事实语言**，规定一条事实长什么样、怎么序列化。

**子部件清单**：

| 子部件 | 职责 | 输入 → 输出 |
| -- | -- | -- |
| Message | 一条会话事实（最小单元） | 字段 → 序列化字典 |
| ToolCall | 一次动作声明 | id / name / arguments，随 LLMResponse 产生 |
| LLMResponse | 一次模型调用的归一化结果 | 适配器 → content / tool_calls / stop_reason |
| LoopEvent | 循环对外事件 | event_type / payload / timestamp，供流式与观测 |
| 序列化规则 | 统一跨语言表示 | None 丢弃、空值保留 |

**关系图**：

```
供应商响应
   │ 适配器归一化
   ▼
LLMResponse ──拆出──► ToolCall（运行时类型化边界）
   │
   ▼ 回写
Message（role/content/tool_calls/tool_call_id/name）
   │ append
   ▼
SessionLog（JSON 持久化、跨语言）
   │ 派生
   ▼
WindowView / LoopEvent（对外）
```

**对外接口**：上游是 LLMClient 适配器（产出 LLMResponse / ToolCall）与用户输入；下游是 SessionLog（接收 Message）、WindowView 与可观测（消费 Message / Event）。

### 1. 核心对象与字段

**Message（会话日志的最小事实）**



| 字段             | 必填 / 可选    | 类型   | 含义                                       |
| -------------- | ---------- | ---- | ---------------------------------------- |
| `role`         | 必填         | 字符串  | `system` / `user` / `assistant` / `tool` |
| `content`      | 可选，默认空字符串  | 字符串  | 消息正文                                     |
| `tool_calls`   | 可选，默认 None | 字典列表 | assistant 发起的结构化工具调用                     |
| `tool_call_id` | 可选，默认 None | 字符串  | 工具结果与原调用的关联键                             |
| `name`         | 可选，默认 None | 字符串  | 参与者或工具名，用于展示 / 诊断 / 审计                   |

**ToolCall（一次动作）**：`id`（唯一标识）、`name`（工具逻辑名）、`arguments`（已解析的 JSON 对象，不是字符串）。

**LLMResponse（一次模型调用的归一化结果）**：`content`（文本）、`tool_calls`（ToolCall 列表，默认空列表）、`stop_reason`（默认 `end_turn`）。

**LoopEvent（循环对外事件）**：`event_type`、`payload`（JSON 对象）、`timestamp`。

**序列化后的形状**：`to_dict()` 永远包含 `role` 和 `content`；只有当 `tool_calls`、`tool_call_id`、`name` 不为 None 时才写入。

### 2. 为什么这样设计



* **role 决定语义分支，不只是标签。** 下游据此决定这是用户输入、模型输出还是工具结果；工具消息必须能回链到原调用，系统消息承载规则。

* `content`**&#x20;默认是空字符串而不是 None。** 线协议里 `role` 和 `content` 两个键永远存在：assistant 发起工具调用时通常没有文本，但字段仍需在；默认空串把 "没有文本" 规范成一种表示，不给下游制造 `None` 与 `''` 两种空值。

* `tool_calls`**&#x20;存字典列表而不是&#x20;**`ToolCall`**&#x20;对象。** Message 是持久化 / 线协议对象，必须原生可 JSON 序列化、跨语言一致；`ToolCall` 是运行时的类型化边界对象，只活在 LLMResponse 里。适配器归一化时生成 ToolCall，回写日志时 `call.to_dict()`。代价是读日志时拿到的是字典，少了类型保护；取舍是 "持久化格式稳定优先"。

* **关联必须用&#x20;**`tool_call_id`**，不能用&#x20;**`name`**。** 一次 assistant 回复可以并行带多个调用，执行与返回顺序可能不同，重试还可能产生重复结果；`name` 由模型生成、可能重名或伪造，只能做展示。所以要用发起方生成、结果方原样回填的唯一 id。

* `name`**&#x20;为什么还在。** 用于 UI 折叠、审计可读性、诊断；工具消息带 `name` 显示是哪个工具，但执行关联仍以 `tool_call_id` 为准。

* **Message 没有 timestamp。** 时间放在 LoopEvent、AuditRecord、BootEvent 上，Message 只表达会话事实。生产若补 `id/ts` 等元数据，要确保缓存键排除时间这类非语义字段，否则命中率归零。

### 3. 序列化规则：None 丢弃，空值保留



* 值为 `None` 的字段不出现在字典里：表示 "这个事实不存在"。

* 空字符串 `""`、空列表 `[]` 保留：表示 "字段存在，内容为空"。

* 为什么较真：JSON 里 `null` 与 "键缺失" 在跨语言实现里经常被混为一谈；统一规则才能让序列化、缓存键、回放在不同语言中得到同一结果。

* 落到代码上的判空差别：`if msg.tool_calls:` 对 `None` 和 `[]` 都是假；要区分 "字段没有" 和 "显式空列表" 必须写 `is None`。本实现的 Loop 判定用的是 `not response.tool_calls`，即 "没有动作就结束"，这是刻意的语义：null 与空列表在**执行**上等价，只在**统计 / 审计**上不同。

### 4. 失败路径



| 情况                         | 后果                                            | 本实现如何处理                                                                                                                                                                                                     |
| -------------------------- | --------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 字典消息缺字符串 `role`            | 无法判断角色                                        | `normalize_message` 抛 `ValueError`                                                                                                                                                                          |
| `tool` 消息无 `tool_call_id`  | 结果无法对应任何调用，多调用时错配                             | 约定强制，`append_tool` 要求传                                                                                                                                                                                      |
| `arguments` 不是对象           | 无法校验与执行                                       | `validation_error`，返回给模型修复                                                                                                                                                                                  |
| `tool_calls` 被调用方原地改写      | 日志与缓存被污染                                      | `to_dict` 逐项复制字典                                                                                                                                                                                            |
| 模型把动作混进 `content` 文本       | 退化为自由文本解析                                     | 协议禁止；动作只认 `tool_calls`                                                                                                                                                                                      |
| 同一轮 `tool_calls` 内 `id` 重复 | 两条 tool 结果回填同一 `tool_call_id`，按 id 回链时无法区分归属谁 | **本实现不做唯一性校验**：`Message`/`ToolCall` 只是数据契约，`append_tool` 只查 `tool_call_id` 非空。生产：适配器归一化时与写入日志前校验一轮内 id 唯一，重复即丢弃 / 告警；重放时上报 `duplicate_tool_call_id`                                                         |
| 工具连续失败（同一调用反复重试）           | 烧预算                                           | 本实现 Loop 不内嵌卡住检测；`StuckDetector` 由 `app.Harness.run` 在循环结束后回放 `steps` 统计（`is_stuck` 只是诊断输出，**不会终止循环**）。生产：每步执行前在线 `observe`，`is_stuck()` 为真时终止（新增 `stop_reason='stuck'`）或注入提醒让模型换策略，判定时机是 "该调用签名连续第 3 次出现时" |

### 5. 取舍与替代方案



* **替代 1：把动作塞进&#x20;**`content`**&#x20;让模型输出 JSON 字符串。** 问题：要解析自由文本、解析失败会制造额外重试、权限与参数校验无法直接作用于字段、容易被提示词注入混淆。

* **替代 2：用位置顺序关联工具结果。** 问题：并行调用与乱序返回立刻失效，重试时重复结果无法判断归属。

* **替代 3：Message 用冻结的不可变对象。** 本实现消息对象本身可变，只约定 "按不可变使用"，`messages()` 返回浅拷贝。生产可做 frozen + 拷贝，代价是每次修改都要构造新对象。

### 6. 历史规则：append-only 与派生视图



* **append-only**：会话日志只追加，不修改、不删除旧消息。

* **派生视图**：上下文窗口、摘要压缩、检索结果都是对着日志生成的新对象，不是对日志的改写。

* 为什么：窗口裁剪会丢早期硬约束，但原始日志还在，可以重新派生、回放校验；如果把日志原地删了，事实就永久丢失。

* 派生态的三条不变量：不修改输入列表；结果自带 `dropped_leading`/`truncated`/`summarized_count` 这类 "我做了什么" 的元数据；同输入同输出（确定性）。

* 生产补充：派生视图若要落盘，需存引用关系（哪段摘要对应哪几条原消息）以便回放校验。

### 7. 面试追问链



1. **问：**`None`**&#x20;丢弃和空值保留为什么要区分？** 答：协议要分清 "事实不存在"（字段缺省）与 "事实存在但为空"（空串 / 空列表）。跨语言 JSON 常见把 null 当缺省；统一规则才能保证序列化与缓存一致。执行上二者都表示没有动作，但审计统计要能区分。

2. **问：**`stop_reason`**&#x20;说&#x20;**`tool_calls`**&#x20;但列表为空，信哪个？** 答：本实现 Loop 的结束判据只看 `tool_calls` 是否为空，不看 `stop_reason`—— 动作事实优先，`stop_reason` 只是供应商语义的归一化标签，可能不准。生产在适配器层对不一致做告警并纠正。

3. **问：为什么不用&#x20;**`name`**&#x20;做关联？** 答：名字由模型生成、不唯一、可伪造；唯一 id 由发起方生成、结果方回填，才能抗并行与乱序。

4. **问：为什么把工具调用结构化？** 答：执行前要做参数校验、权限判断、审计，都要求字段确定；自由文本只能再解析一遍，多一层失败。

**面试版回答（30 秒）：**

> Message 是 Harness 的最小事实单元：role 定语义，content 存文本，tool_calls 承载结构化动作，tool_call_id 负责结果回关，name 只做诊断。序列化时 None 省略、空值保留；所有消息进 append-only 日志，窗口和摘要都是派生视图。这样系统可回放、可审计、可治理。



***

## 二、LLMClient：面向接口，而不是面向供应商

### 0. 本章导览

**解决什么问题**：各家模型供应商的报文格式、错误类型、限流语义都不一样。上层 Loop 如果直接对接供应商，每换一家就要改一遍主干，也没法统一做容错。LLMClient 用 **一个接口契约 + 一组装饰器** 把供应商差异全部挡在边界内：Loop 永远只面对同一个 complete()。

**子部件清单**：

| 子部件 | 职责 | 输入 → 输出 |
| -- | -- | -- |
| 契约 complete() | 统一入参与出参 | messages / tools / options → LLMResponse |
| 错误归一化 | 把供应商错误分成七类 | 原始错误 → LLMError（带可重试标记） |
| 重试 | 处理瞬时故障 | 指数退避 + jitter，只重试可重试错误 |
| 缓存 | 省掉重复调用 | 稳定 JSON 键 → 命中深拷贝 / LRU 淘汰 |
| 路由 | 决定这次请求谁处理 | 规则匹配 → RoutingDecision |
| 回退 | 当前客户端失败后谁接手 | 可重试错误 → FallbackHop |

**关系图（装饰器套叠顺序）**：

```
Loop 调用
  ▼
缓存（最外）→ 路由 → 回退 → 重试 → 原始客户端/适配器
                                         │ HTTP / JSON-RPC
                                         ▼
                                      供应商
```

**对外接口**：上游是 Agent Loop（传入 WindowView 与 tools 声明）；下游是供应商 API。关键边界：**重试只作用于这一次模型调用，不会重放已经执行过的工具**。

### 1. 契约

`complete(messages, *, tools=None, model=None, **options) -> LLMResponse`



| 参数 / 返回     | 含义                                             |
| ----------- | ---------------------------------------------- |
| `messages`  | Message 对象或等价字典的序列                             |
| `tools`     | 供应商中立的工具声明（只有 name/description/parameters 三字段） |
| `model`     | 可选模型名；未指定时由实现决定                                |
| `**options` | 扩展参数袋，由具体实现解释（temperature、timeout 等）           |
| 返回          | 归一化 LLMResponse                                |



* `**options` 是开放参数袋：协议不预设每个供应商的参数，适配器自己解释，未识别的可忽略或报错。不同模型参数不一样，所以用扩展袋而不是把 temperature 等写死进协议。

* 适配器内部先做归一化：把 Message 或字典统一成线协议字典，把供应商响应的各种格式转成 content + tool\_calls + stop\_reason。

### 2. 错误归一化



| 错误类   | 语义           | 默认可重试 | 默认状态码 |
| ----- | ------------ | ----- | ----- |
| 超时错误  | 请求超时         | 是     | 408   |
| 限流错误  | 频率 / 配额受限    | 是     | 429   |
| 服务不可用 | 供应商 5xx / 维护 | 是     | 503   |
| 传输错误  | 连接中断、DNS 抖动  | 是     | 无     |
| 客户端错误 | 请求或响应格式错     | 否     | 400   |
| 认证错误  | 凭证 / 权限错误    | 否     | 401   |
| 配置错误  | 本地配置缺失或非法    | 否     | 无     |

**为什么这样分**：前四类是外部瞬时故障，重试有意义；客户端错误是请求本身错，重试只会重复错；认证错误必须立刻暴露给配置或运维；配置错误在构建期就该失败，不能靠重试或回退绕过。

### 3. 重试



* `max_attempts` **包含第一次调用**：值为 3 表示最多试 3 次。

* 延迟按 `base_delay × 2^(attempt-1)` 增长，受 `max_delay` 截断；`jitter` 是相对抖动比例（0–1），让多个客户端错峰重试，避免同时打回去。

* `retry_on` 是二次过滤：先看错误对象自带 `retryable`，再按类型 / 谓词 / 类型列表匹配。

* 只捕获 LLMError；编程错误直接冒出去，不掩盖。

* 每次尝试写 RetryRecord（attempt、delay、error\_type、error\_message、success）；重试预算耗尽时在 error.message 追加累计耗时，便于定位 "等了多久"。

* **副作用联动（关键）**：重试只作用于 "这一次模型调用"，不会重放已经执行的工具。工具执行在 Loop 里、模型返回之后，单独发生。如果生产上想把 "模型 + 工具" 整步重试，必须要求工具幂等或只重试幂等工具；非幂等的写操作超时，既不自动重试，也不能假定失败 —— 结果未知，要查询状态或人工确认。

### 4. 缓存（ResponseCache）



* 缓存键 = 稳定 JSON（模型、归一化 messages、归一化 tools、剔除 None 的 options）。`sort_keys` 让字典键顺序不影响键；**消息列表顺序、tools 顺序仍参与键**。

* 只缓存成功响应；命中返回深拷贝，防止调用方改坏缓存；淘汰策略 LRU：命中移到队尾，超上限淘汰队头最久未用。

* **规范化缺口**：tools 未按名排序，同一组工具换顺序会 miss；options 里放 timeout、request\_id、timestamp 这类动态值会击穿命中率。生产建议：tools 按 name 排序；非语义参数不进键或单独分桶。

* **租户隔离**：键加 tenant/user 前缀，否则不同用户同 prompt 会拿到别人的响应，既是数据泄漏也是权限问题。

* 装饰器顺序（推荐）：**缓存（最外）→ 路由 → 回退 → 重试 → 原始客户端**。理由：缓存先判，命中就省掉后面一切；路由先选定目标，回退与重试只在该目标失败时工作。若写成 retry (cache (client))，重试时每次都重查一遍缓存，多一层开销且缓存里本来就只存成功。

### 5. 路由与回退



* **路由回答 "这次请求该谁处理"**：按规则（按 model 精确 / 前缀、按消息 label/tag、自定义谓词）顺序匹配，首条命中生效，无命中走默认客户端；记录每次 RoutingDecision。规则未命中不是故障。

* **回退回答 "当前客户端失败后谁接手"**：按顺序尝试；默认只对传输、超时、限流、服务不可用四类可回退错误继续；认证错误与 4xx 立刻上抛，避免把错误请求打到另一个供应商放大问题。每次尝试记 FallbackHop；全部失败抛最后一个错误。

* 两者可叠加，但职责不同：先选谁，再容错。

* **路由不校验客户端能力**：`ModelRouter.complete` 只把 `messages/tools/model/options` 原样转发给选中的客户端（`RouteContext` 里虽有归一化后的 tools，但规则由调用方写，框架不比对 "这个客户端支不支持 tools"）。选了不支持 tools 的客户端，请求照发，由供应商标适配器在构造 / 调用时报错（常见是 400 → `LLMClientError` 不重试）。生产：客户端注册时声明 capabilities（tools /parallel\_tool\_calls/vision / 上下文上限），路由前做能力校验，不匹配直接 fail fast 换候选或报配置错，别把请求发出去才发现。

* **限流时 "先试满还是快回退"**：按推荐顺序 `FallbackChain(RetryingLLMClient(client))`，回退包在重试外，一次 429 会先在当前客户端试满 `max_attempts`（默认 3 次，含首次），才切下一家；n 个客户端最坏尝试数是相加（n × max\_attempts），不是相乘（只有 retry 包 fallback 才是相乘）。取舍：**配额型 429（长期耗尽）应立即回退**，同家重试只会把延迟乘 3；**瞬时并发型 429 适合在当前客户端退避重试**（上下文 / 前缀缓存还在，换家要重算）。本实现没有 "按错误细分" 的逻辑，只认 `retryable`。生产：429 优先读 `retry_after`，短等待（< 阈值）重试一次，否则直接回退；给整条链路一个**总预算**（总尝试次数上限、deadline、token / 成本上限）而不是每层各自 max\_attempts，否则重试 × 回退会叠成倍数等待。

### 6. 面试追问链



1. **问：超时重试会不会造成重复 ToolCall？** 答：不会自动；重试只在模型调用内，工具执行由 Loop 另行驱动。若要整步重试，则只对幂等工具重试，非幂等写超时按 "结果未知" 处理。

2. **问：缓存套重试和重试套缓存差别？** 答：前者 miss 后重试、成功才缓存一次；后者每次重试都要再查缓存，且只缓存成功，意义不大。推荐缓存最外。

3. **问：缓存键怎么设计？** 答：包含所有影响输出的语义输入；顺序敏感的列表要排序或明确保留；剔除动态参数；加租户维度。

4. **问：为什么 401 不重试也不回退？** 答：重试不会让错误凭证变对；回退会把带错误凭据的请求发到别家，既浪费又可能掩盖配置问题。

**面试版回答（30 秒）：**

> LLMClient 是模型接入的接口契约：统一消息与工具声明输入，统一 LLMResponse 输出；适配器屏蔽供应商格式并做错误归一化。重试、缓存、路由、回退都是实现同一协议的装饰器，可叠加：缓存最外、路由选目标、回退兜底、重试处理瞬时故障。



***

## 三、Tool：系统真正可执行的能力

### 0. 本章导览

**解决什么问题**：模型输出的 ToolCall 只是 "想做什么" 的文本意图，不能直接执行——工具名可能是编的、参数可能不合法、动作可能越权、执行可能崩溃、输出可能过长。需要一条受控执行链路，把不可信的意图变成可信、可审计的结果，并且任何一步失败都不能击穿整个循环。

**子部件清单**：

| 子部件 | 职责 | 输入 → 输出 |
| -- | -- | -- |
| Tool | 能力声明 | name / description / parameters / risk / idempotent / execute |
| ToolSpec | 导出给模型看的声明 | to_tool_spec() → 只有三字段的深拷贝 |
| ToolResult | 统一结果 | ok / output / data / error_code / … |
| ToolRegistry | 名字到工具的映射 | 逻辑名 → Tool |
| ToolExecutor | 受控执行链路 | ToolCall → 七步 → ToolResult |

**关系图（执行七步）**：

```
ToolCall（模型意图）
  ▼
查找 → 校验 → 权限门控 → 深拷贝执行
  → 归一化 → 输出截断 → 审计
  ▼
ToolResult → tool Message 回写模型
```

**对外接口**：上游是 Loop 传来的 ToolCall；下游是外部系统（执行真正的副作用）、SessionLog（回写 tool 消息）与 AuditRecord（留痕）。

### 1. Tool 的核心结构



| 字段                   | 含义                                 |
| -------------------- | ---------------------------------- |
| `name`               | 注册表中的唯一逻辑名                         |
| `description`        | 给模型阅读的能力说明                         |
| `parameters`         | JSON Schema 形式的参数模式                |
| `risk`               | 静态风险等级：read\_only /write/dangerous |
| `idempotent`         | 相同输入重复执行是否产生同一状态                   |
| `execute(arguments)` | 真正执行，返回 ToolResult                 |



* 风险等级是工具的静态声明，**不能由模型通过参数降低**；idempotent 是工具对外的承诺。

* 派生属性 `side_effect`：`has_side_effect = risk in {write, dangerous}`；`idempotent` 原样带出。只读工具天然无副作用、可视为幂等。

* 导出给模型的是 `to_tool_spec()`：只有 name/description/parameters 三字段的**深拷贝**，**不带 risk、idempotent、执行逻辑和密钥**。为什么：模型不需要也不该知道安全策略。

* **为什么是深拷贝而不是给引用 / 浅拷贝**：返回的字典会被导出给模型、被中间件改写（加说明、截断描述、拼前缀），甚至被缓存层保存。若直接返回引用或只做浅拷贝，外层字典变了没事，但嵌套的 `parameters` 仍是同一个对象 —— 任何调用方改一下 `parameters['properties']`，就同时改了注册表里 "执行器用来校验参数的那份 schema"。结果：暴露给模型的 schema 与执行器校验的 schema 不一致（模型按新字段传参，执行器按旧 schema 拒；或反过来放宽校验），并且是跨请求的隐蔽污染。深拷贝把 "对外的声明" 与 "内部的注册事实" 彻底隔离。

### 2. ToolResult



| 字段              | 含义                |
| --------------- | ----------------- |
| `ok`            | 是否成功              |
| `output`        | 给模型阅读的文本          |
| `data`          | 结构化结果（可选）         |
| `error_code`    | 稳定错误码（失败时）        |
| `error_message` | 可读原因（失败时）         |
| `tool_name`     | 工具名（执行器回填）        |
| `truncated`     | 是否被截断             |
| `metadata`      | 诊断信息（原始长度、阶段、风险等） |

`to_dict()` 丢弃为 None 的可选字段，保留空字符串与空字典。

### 3. 执行链路七步，每一步为什么



| 步骤    | 做什么                                                                                                         | 为什么                                                                                                                                                                                                                                                                                                                                                                                                                    |
| ----- | ----------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 查找  | 按 name 从注册表取工具                                                                                              | 未注册就返回 `tool_not_found` 结果而不是抛异常，让模型看到 "工具名编错了" 并自我纠正                                                                                                                                                                                                                                                                                                                                                                  |
| 2 校验  | 按 parameters 的模式校验 arguments，收集全部错误                                                                         | 一次返回完整修复线索比报第一个错更省轮次；schema 本身非法则 `invalid_schema`。**额外字段放行**：JSON Schema 的 `additionalProperties` 默认是 `true`，本实现只在 schema 显式写 `false`（或子模式）时才报 `additionalProperties` 错，未声明的字段被忽略而不是拒绝；**空 schema 短路**：schema 为 `{}`（无 `properties`）时校验直接通过（等于不验），`additionalProperties` 规则只在 schema 声明了 `properties` 时才有对象字段可比；生产建议对外部工具与写类工具显式写 `additionalProperties: false`，避免模型夹带未校验参数（如多塞一个 `force: true`），并且没 schema 的外部工具不给注册 |
| 3 权限  | **只看两个配置开关**：`allow_write_tools`、`allow_dangerous_tools`（默认全 False），read\_only 恒放行；被拒返回 `permission_denied` | 默认拒绝写与危险工具，误装配不会直接改环境；`permission_denied` 回写模型。**注意口径**：`PermissionPolicy`（规则列表 + allow/ask/deny 三态）是独立的 D5 求值器，教学版 `ToolExecutor` **没有**接它，也没调审批（`ApprovalService` 同样独立）。两套不是 "二选一"，而是 "策略求值" 与 "执行开关" 分层但尚未接线；生产接线顺序：`policy.evaluate → allow/deny 直接执行或拒 / ask 交 ApprovalService → allowed_once 才执行`，执行器只认这条结论                                                                                                      |
| 4 执行  | **深拷贝参数后**调用工具，捕获 `ToolError`/`ToolExecutionError` 与 `Exception`                                            | 复制是隔离：工具可能原地 pop / 补默认值，深拷贝防止污染执行器、审计与 Loop 持有的原始参数；异常归一化为 `execution_error`（可预期的 ToolError 保留原 code），单个工具失败不击穿循环。**捕获边界**：只捕获 `Exception` 子类，**不捕获&#x20;**`BaseException`—— 工具里 `raise SystemExit` / `KeyboardInterrupt` 会直接穿透执行器与 Loop，且因为 `_record_audit` 在调用之后执行，这一条不会留下 AuditRecord。这是刻意的：Ctrl-C 必须能停；生产要求（1）正常取消走取消令牌而不是靠异常穿透，（2）审计放到 `finally` 里保证中断也留痕，（3）穿透时把在途写操作标 "结果未知、不自动重试"                              |
| 5 归一化 | 检查返回值必须是 ToolResult，补 tool\_name                                                                            | 工具契约统一；返回非 ToolResult 视为实现错误，转失败结果                                                                                                                                                                                                                                                                                                                                                                                     |
| 6 截断  | **只截&#x20;**`output`：超 `max_output_chars`（默认 4000）按**字符数**截断，加后缀并置 truncated                                | 全文回写会吃掉上下文预算；后缀 "...\[输出已截断]" 让模型**看得见**信息不全，从而换策略（如分段读）。**落点**：`len()` 是字符数不是字节；`data` 字段**完全不截断、不限长**—— 但它也不进模型上下文，Loop 只把 `result.output` 写进 tool 消息，`data` 留在进程内的 `ToolResult`（并被 `LoopResult.steps[].observations` 整份持有）。所以大 `data` 的风险是内存与落盘膨胀，不是上下文溢出。生产：`data` 设大小上限 / 只放摘要 + 引用（大对象进 blob 存储，回传 id），`metadata` 已有 `original_output_length` 与 `output_limit` 可用于告警                                             |
| 7 审计  | 追加 AuditRecord                                                                                              | 可观测与追责                                                                                                                                                                                                                                                                                                                                                                                                                 |

审计记录字段：tool\_call\_id、tool\_name、ok、duration\_ms、error\_code、truncated、risk、timestamp。**不保存参数内容**—— 参数里可能带密钥。复盘方式：用 tool\_call\_id 关联消息日志里的 assistant.tool\_calls 原参数；生产建议再存参数哈希或脱敏摘要，既能定位又不怕泄漏。

### 4. 失败路径与 "为什么不抛异常"



* 工具层错误分两类：调用方问题（未找到、参数错）和执行问题（内部异常）。前者在执行前明确返回，后者被捕获归一化，两者最终都变成 `ok=False` 的 ToolResult，由 Loop 回写成 tool 消息。

* 为什么必须归一化：Loop 要能继续把结果写回模型，让模型改参数或换方法；抛异常会让一次工具失败终止整场任务。

* 稳定 `error_code` 给程序判断，`error_message` 给人和模型看，`data.errors` 给模型逐字段修复。

### 5. 幂等、审批与重试的联动



* 读工具：可重试，无需审批。

* 写且幂等：审批后可重试。

* 写且非幂等：审批一次只对应一次 ToolCall；超时或网络错误不自动重试，应返回 "结果未知" 并查询 / 补偿。

* 审批不是幂等的替代品：审批回答 "允不允许做"，幂等回答 "重复做安全不安全"。

### 6. 面试追问链



1. **问：为什么第 4 步要复制参数？** 答：工具可能原地改参数，深拷贝把 "模型的原始入参" 与 "工具内部操作" 隔离，保证审计、循环和重试看到的是同一份事实。

2. **问：非幂等 write 超时怎么办？** 答：不自动重试；标记结果未知，走查询状态、人工确认或补偿。

3. **问：truncated 给谁看、阈值谁定？** 答：后缀进 output，模型看得见并能换策略；flag 给上层和审计；阈值由执行器配置，按模型上下文预算给出保守值。

4. **问：审计不存参数怎么复盘？** 答：tool\_call\_id 关联日志原参数；生产加参数哈希 / 脱敏摘要。

5. **问：为什么模型看不到 risk？** 答：安全策略属于系统侧，暴露给模型无益且可能被诱导；模型只看到能力和参数模式。

**面试版回答（30 秒）：**

> Tool 是可执行能力，声明名称、说明、参数模式、风险等级和幂等性。执行器按查找、校验、权限、执行、归一化、截断、审计七步走；所有失败归一化成 ToolResult 回写模型，单个工具崩溃不击穿循环。参数深拷贝做隔离，输出截断要显式告知模型。



***

## 四、MCP：连接外部能力的协议

### 0. 本章导览

**解决什么问题**：大量能力不在本进程内，而在远程服务器上。Harness 需要一套标准协议来完成连接、能力发现、调用与断线处理，而不是为每个服务器写一套定制对接。注意定位：**MCP 是连接与发现协议，不是工具本身**——它接进来的远端能力，最终仍要映射成内部 Tool，照样过执行器的门控。

**子部件清单**：

| 子部件 | 职责 | 输入 → 输出 |
| -- | -- | -- |
| JSON-RPC 报文 | 统一信封 | jsonrpc / id / method / params，result 与 error 二选一 |
| McpClient 生命周期 | 管理一个服务器连接 | initialize → list → call → disconnect |
| 命名空间 | 防工具重名 | 远端工具 → server_name.tool_name |
| 错误映射 | 协议错误归一化 | JSON-RPC code → 内部稳定 error_code |

**关系图**：

```
Harness            McpClient（每服务器一个）          MCP Server
  │ 注册远端能力         │ initialize/list/call           │
  │◄─ 映射成内部 Tool ─►│ ── JSON-RPC 2.0 ────────────►│
```

**对外接口**：上游是扩展 / 启动层（配置服务器清单）；下游是 ToolRegistry（远端能力注册为内部 Tool）。与第三章的关系：外部工具一旦注册，执行路径与本地工具完全相同。

### 1. 是什么

MCP 是外部能力的连接与发现协议。它不是工具本身，而是规定 Harness 如何连接外部服务器、发现能力、调用并接收结果。教学实现用 JSON-RPC 2.0 模拟：



| 字段                 | 含义                                         |
| ------------------ | ------------------------------------------ |
| `jsonrpc`          | 版本，固定 `2.0`                                |
| `id`               | 请求标识（客户端自增）                                |
| `method`           | `initialize` / `tools/list` / `tools/call` |
| `params`           | 请求参数                                       |
| `result` / `error` | 二选一：成功结果或错误对象                              |

### 2. 生命周期（正常路径）



1. `initialize` 协商协议版本（教学返回 `2025-06-18`）与服务器名；

2. `tools/list` 拉取工具摘要；

3. 工具名加服务器命名空间：`server_name.tool_name`；

4. `tools/call` 传 `{name, arguments}`；

5. 收到 result 或 error；

6. `disconnect` 置未连接并清空已发现工具。

约束：每个服务器一个客户端；未连接调用 `McpNotConnected`（fail-closed）；调用名必须带本服务器前缀，否则协议错误；未知方法 / 未知工具返回 JSON-RPC 错误码 -32601。

### 3. 失败路径与错误映射（生产补全）



| 失败                       | 映射为    | 可否重试   | 处理                   |
| ------------------------ | ------ | ------ | -------------------- |
| 未初始化就调用                  | 未连接错误  | 否（先连接） | fail-closed，不静默重连    |
| initialize 版本不兼容         | 协议错误   | 否      | 拒绝连接并上报              |
| tools/list 中途失败          | 协议错误   | 视网络定   | 不置 connected，保留上次快照  |
| tools/call 超时            | 工具超时   | 是      | 按幂等性决定是否重试           |
| tools/call 返回 error      | 工具执行错误 | 一般否    | 转成 ToolResult 失败回写模型 |
| 连接断开                     | 传输错误   | 是      | 重连并重新 tools/list     |
| 工具列表变化（list\_changed 通知） | 无      | —      | 重新拉列表做差异替换，失败保留旧表    |

### 4. 边界问题与落点（重点补全）



* **命名冲突与点号歧义**：本实现加命名空间 `server_name.tool_name`。`McpClient.call_tool` 校验 `startswith(f'{server_name}.')` 后用 `split('.', 1)[1]` 取工具名 ——**server 名若含点号（**`a.b`**）就会切错**：server `a.b` 的工具 `t` 存成 `a.b.t` 会被误认成 server `a` 的工具 `b.t`。实现里没有禁止 server 名带点的规则（`ExtensionManifest.name` 无校验，只有 `ToolRegistry._check_namespace` 检查注册命名空间非空 / 无空白 / 无空段）。生产：server 名限制为 `[a-z0-9_-]+`，连接前校验，非法名直接拒绝；或不用点作分隔符，改成注册表维护 `public_name → (server, tool)` 映射表，不靠字符串切分。

* **参数校验归谁（口径统一）**：MCP 只传 arguments。**教学实现里** `tools/list` 只返回 name/description，没有 parameters，所以外部工具**没法做内部 schema 校验**（执行器第 2 步拿到空 schema 等于不验），只按缺省 `risk=write`/ 开关做权限门控 —— 前面 "仍走内部校验与权限" 是设计意图，不是教学实现的实际行为，以本条为准。**生产**：接入方必须为每个远端工具补 `inputSchema`（tools/list 返回或清单声明）并注册成完整内部 Tool，才谈得上内部校验；拿不到 schema 的工具只允许只读或直接拒绝接入，不能当 "无需校验" 放过。

* `risk`**&#x20;/&#x20;**`idempotent`**&#x20;从哪来（4.4 / 5.1 的答案）**：本实现的 `McpServer.register_tool` 只存 `handler` 与 `description`，`tools/list` 只返回 `name` 和 `description`——**没有 parameters、没有 risk、没有 idempotent**。所以外部工具的 `risk`/`idempotent` 无法从协议里拿，必须由接入方声明。生产缺省值必须是**最保守**：`risk=write`（远端工具可能有副作用，不能当只读放行）、`idempotent=False`（拿不到承诺就当非幂等：超时不重试、审批一次只对一次调用）。接入清单（`ExtensionManifest.tools` 或单独配置）显式声明才能降级为 read\_only /idempotent=true；未声明就按缺省。同理 "tools/call 超时按幂等性决定是否重试" 要先有这个声明，否则默认不重试。

* **JSON-RPC 数字 code → 内部稳定 error\_code（5.2）**：本实现只有 `-32601`（未知方法 / 未知工具），`McpClient._request` 把任何 error 直接转成 `McpProtocolError(response.error['message'])`——**数字 code 被丢弃**，不同服务器都返回 `-32000` 时只能靠文本区分，不可靠。生产映射表：`-32601`→`tool_not_found`（tools/call 时）/`mcp_method_not_found`；`-32602`→`validation_error`；`-32603`→`mcp_internal_error`；`-32000~-32099`（server-defined）→ `mcp_server_error`，并且在 `error_code` 或 `details` 里保留 `(server_name, raw_code, raw_message)`，用 `server_name` 做命名空间消歧；未知 code 归 `mcp_error_unknown` 不猜测语义；错误消息永不参与控制流判断。

* **工具被删瞬间的旧名调用（5.3）**：本实现 `call_tool` 只看前缀就发请求，不查本地快照；服务器已删该工具时返回 `-32601` → `McpProtocolError('未知工具 xxx')`。没有 `list_changed` 通知机制（表里那行是生产补全）。生产：发送前查本地快照，快照里没有 → 本地拒绝返回 `tool_not_found`（不外发、不消耗配额），并触发一次 `tools/list` 刷新；若已发出收到 `-32601` → 同样映射 `tool_not_found` 并刷新快照。

* **重连后 schema 变了（5.4）**：本实现 `disconnect` 只清空 `_tool_summaries`（且里面只有 name/description），没有 schema、没有重连、没有差异比较。生产：`tools/list` 返回完整 `inputSchema`；重连或收到 `list_changed` 后拉新列表做 diff，给工具快照打版本号；下一轮组装上下文用新 schema，进行中的这一轮继续用旧快照（模型按旧 schema 传参时，执行器按新 schema 校验失败 → `validation_error`，把新 schema 放进错误 `data` 让模型下一轮修）；schema 变化要记事件、告警，属于 "行为契约变更" 而不是普通热更新。

* `resources`**&#x20;/&#x20;**`prompts`**&#x20;/&#x20;**`tools`**&#x20;的区别**：tools 是可执行动作；resources 是可读的数据 / 文件（URI 定位），用于注入上下文；prompts 是可复用的提示模板。教学实现只模拟 tools，另两类定位不同、不直接进执行器。

* **list\_changed 的 "失败保留旧表"**：教学实现无此通知；生产规则是刷新成功才原子替换快照，刷新失败沿用旧快照并标 `degraded`，绝不出现空表或半张表。

### 5. 面试追问链



1. **问：MCP 是工具吗？** 答：不是。它是连接与发现协议；工具是能力，MCP 负责把远端能力接进来并映射成内部工具。

2. **问：未连接为什么 fail-closed？** 答：没有连接就无法保证参数模式、权限与结果可信；返回空结果会让模型误以为 "调用成功但没有数据"。

3. **问：工具列表运行中变了？** 答：按通知重新拉取、做差异替换；进行中的调用继续用旧快照。

**面试版回答（30 秒）：**

> MCP 是 Harness 接外部能力的协议，走 initialize、tools/list、tools/call 三步；工具名带服务器命名空间避免冲突。连接状态、协议错误由客户端统一管理并映射成内部错误；外部工具照样过内部校验与权限。



***

## 五、Skill：可复用的任务知识和流程包

### 0. 本章导览

**解决什么问题**：多步任务的流程、经验、提示词需要沉淀下来反复使用；但如果把所有知识全文常驻系统提示，几十个技能就会把上下文预算吃光。Skill 的解法是 **摘要目录常驻、正文按需加载**：模型平时只看到一行行摘要，用到时才把正文取进上下文。

**子部件清单**：

| 子部件 | 职责 | 输入 → 输出 |
| -- | -- | -- |
| SkillDefinition | 一个知识包的字段 | name / description / content / when_to_use / 开关 / 来源 |
| SkillProvider | 目录扫描与解析 | 磁盘 SKILL.md → frontmatter + 正文 |
| SkillRegistry | 摘要目录与按需读取 | list() 给摘要、get(name) 给正文 |
| 两个开关 | 控制触发权 | model_invocable / user_invocable |
| 多提供方合并 | 解决同名冲突 | rank 优先级，低 rank 覆盖 |

**关系图**：

```
摘要目录（常驻系统提示，短）
  │ 模型选择 / 用户点名
  ▼
get(name) 按需读正文（不缓存、即时生效）
  ▼
作为受控消息注入历史 → 按普通消息计入预算
```

**对外接口**：上游是模型或用户的触发动作；下游是 SessionLog（正文作为一条消息进入历史）。与 Tool 的边界：**Skill 不改变环境，只告诉系统 "怎么做"；Tool 才真正执行动作。**

### 1. SkillDefinition 字段



| 字段                | 含义                         |
| ----------------- | -------------------------- |
| `name`            | 技能名，kebab-case（小写字母数字加连字符） |
| `description`     | 摘要，给模型路由用                  |
| `content`         | 正文：流程、规则、提示词               |
| `when_to_use`     | 适用场景                       |
| `source`          | 来源（目录、内置等）                 |
| `model_invocable` | 是否允许模型自动触发                 |
| `user_invocable`  | 是否允许用户显式调用                 |

### 2. 加载机制



* **目录只暴露摘要**（name、description、whenToUse、source、两个开关），不含正文与绝对路径；正文用 `get(name)` 按需读取。为什么：几十个技能若全文常驻会吃掉上下文预算。

* **不缓存正文**：每次重新读盘。为什么：磁盘改动即时生效，代价是重复 IO 与解析。

* **续跑时怎么防同一 Skill 重复注入（第 4 轮补）**：本实现只做读盘，不记 "注入过什么"。生产按**历史里的落点**判重：扫描会话中已存在的 `Message.name='skill:<name>'`（或事件流里的 `skill_loaded` 事件）—— 已有同名且正文哈希未变 → 跳过，不重复注入；正文已变更（文件更新）→ 注入新版并在块里标 `updated` + 记事件；会话被压缩 / 摘要后正文块可能已不在窗口里，以 "原始日志里有过且版本未变" 判重、不要重复塞进上下文。去重键 = `skill_name + content_hash`，不是只看名字。

* 解析：可选 frontmatter（`description`、`when-to-use`、`disable-model-invocation`、`user-invocable`），缺 description 取正文首行前 80 字符；只扫直属目录包（`name/SKILL.md`）和扁平 `name.md`，不递归。

* **谁决定按需加载**：模型根据目录摘要选择（model\_invocable 为真时），或用户显式点名（user\_invocable 为真时）。模型选错时靠描述精准度；两个都匹配时按描述择一或并行加载，生产可加互斥规则。

* **"模型选择" 在协议上的通路（6.1）**：本实现只有注册表 API——`SkillRegistry.list()` 返回摘要数组、`get(name)` 返回 `SkillDefinition`，`get`**&#x20;不是工具，也没有任何代码把摘要写进系统提示**；"模型怎么拿到摘要、怎么调用 get" 在教学实现里是断开的。生产两条可选通路：①（推荐）把摘要目录作为一个 `PromptSection`（常驻系统提示末尾，带预算，如每条 `name: description — whenToUse`）+ 暴露一个只读工具 `skill.get(name)`（或 `use_skill`）给模型，模型主动调；② Harness 前置匹配：用户 `/<skill-name>` 或关键词命中就直接 get 注入，模型不参与选择。两条都要求摘要短、正文才注入。

* **正文以什么身份进上下文、可不可信（6.2）**：本实现不负责注入，`content` 只是解析后的 markdown 字符串，没有 role、没有 taint、没有信任级别。生产约定：注入为**非 system 的受控消息**（`role=user` 的 `[skill:name]` 块，或作为 tool 结果返回），不要拼进 system 核心区，避免 Skill 覆盖系统规则；信任分级由来源决定 —— 内置 / 项目仓库内（`source='project'`、随代码评审入库）视为受信指令；用户目录、下载、外部注册的 `SKILL.md` 视为不可信数据，注入前过 taint 包装（`<untrusted_content>`/nonce），且它只能影响 "怎么做"，不能改变权限结论（权限仍由 policy 决定，Skill 说 "可以删库" 没用）。

* **注入块怎么和真正的用户输入区分（6.2 追问）**：`[skill:name]` 文本前缀只给人看，不能当审计依据（用户也能打出这串字）。回放 / 审计靠**消息字段**：给这条消息的 `name` 写 `skill:<name>`（本实现的 `Message.name` 就是 "参与者 / 来源" 语义，序列化会保留），或生产扩展 `metadata.source='skill'` + `skill_name` + `trusted`；`Message` 自带 `name` 字段、排序 / 缓存键也包含它，所以不依赖正文内容。taint 的 nonce 随该消息的 `metadata` 一并落盘（`metadata.taint_nonce`），重放时按记录里存的 nonce 还原标签，不重新生成，才能对上。检索 / 脱敏 / 预算各环节按 `name`/`metadata` 识别，不解析正文前缀。

* **两个开关是声明式还是硬约束（6.3）**：本实现是**纯声明式**——`parse_skill_markdown` 只把 `disable-model-invocation`/`user-invocable` 解析成布尔并放进摘要，`get()` 不检查任何开关，也没有调用入口做拦截。生产必须在入口做硬拦截：`skill.get` 工具里查 `model_invocable`（false → 返回错误码 `skill_not_model_invocable`）；斜杠命令 / UI 入口查 `user_invocable`（false → `skill_not_user_invocable` 并提示原因）；两个都 false 的直接不注册到目录。被拒的表现是明确错误结果回写，不是静默忽略。开关只约束 "谁能触发"，不约束 "加载后能做什么"（后者归权限策略）。

* **模型只在文本里写 "我要用 xxx 技能" 算不算绕过（6.3 追问）**：不算、也不生效。Skill 正文只有在 `skill.get` 被真正调用（工具调用）或 Harness 前置匹配命中时才会被加载进上下文；模型在 `content` 里写技能名不触发任何加载，模型看不到正文，也就没有 "绕过" 可言 —— 它只能看到摘要里描述的方法，照着自己写。如果走 Harness 关键词前置匹配那条路（不开模型工具），命中后同样必须过 `user_invocable`（用户入口）与来源信任检查、检查 `model_invocable` 是否允许（若视为模型侧触发），并记一条 `skill_loaded` 事件（含 `trigger=keyword|user|model`），否则那条路就成了绕过 `model_invocable=false` 的后门。硬拦截只认显式入口，不靠解析模型文本意图。

### 3. 两个开关的四象限



| model\_invocable | user\_invocable | 场景                         |
| ---------------- | --------------- | -------------------------- |
| 是                | 是               | 通用技能：模型可自动选，用户也可点名         |
| 是                | 否               | 隐性辅助：只许模型在合适时机自动加载，不许用户直接调 |
| 否                | 是               | 受控流程：只能用户显式启动（危险或需授权的步骤）   |
| 否                | 否               | 实际禁用，或只被其他技能内部引用           |

### 4. 合并与预算



* SkillRegistry 按提供方 rank 排序；list 时同名取先出现的低 rank；get 按 rank 顺序返回首个命中的正文。即低 rank 覆盖高 rank（通常项目级覆盖用户级 / 内置级）。

* **rank 相同谁先（6.4）**：`register_provider` 用 `list.sort(key=rank)`，Python 排序稳定 ——rank 相同的提供方**保持注册顺序**，先注册的在前；所以 list 里先注册者胜、get 先命中先注册者。生产若要求确定性，显式加 `(rank, provider_name)` 二级键，别依赖注册顺序。

* **坏文件是否回落（6.4）**：不回落。`FilesystemSkillProvider.list()` 和 `get()` 直接 `read_text` + `parse_skill_markdown`，没有 try/except—— 某个 `SKILL.md` 读盘抛 `OSError`/`UnicodeDecodeError` 会**让整次 list/get 失败**，不会跳到下一个 rank 的同名技能。生产：单个提供方 / 单个文件包 try/except，记 `degraded` 事件并跳过该条；get 时按 rank 继续尝试下一个提供方，只有全部提供方都失败 / 未命中才返回未找到；写坏 frontmatter 的降级为 "摘要取首行" 而不是崩掉整张目录。

* 版本冲突：本实现无版本字段；生产在 frontmatter 加 version，加载时校验或取高版本。

* **正文占不占 ContextBudget**：不常驻；加载进上下文后按一条普通消息计入预算。常驻的只有摘要，所以摘要要短而准。

* **预算归属讲死（6.1）**：如果按通路①把摘要目录做成常驻 `PromptSection`，它属于**系统提示段**，随 system 消息一起计入 `build_window_view` 的**固定成本（system + summary）**，不占 `message_budget`（所以它跟 system 共用 `system_reserved` 的额度，`system_reserved` 要按 "系统提示 + 技能目录摘要" 一起配）。正文 `get` 出来后，作为**一条普通消息追加到历史消息列表末尾**（进入 `messages` 再交给窗口装配，渲染顺序在 system → summary 之后的历史区末尾），按 `count_message` 计入 `message_budget`；因为是按 "从最新往旧" 选，刚注入的正文天然最先被保留。摘要不是 `summary_message`（摘要是历史对话摘要，单一字段），走的是 system 段或额外的常驻 PromptSection。

### 5. Skill vs prompt vs Tool



| 需求             | 选择            |
| -------------- | ------------- |
| 固定不变的全局规则、角色设定 | system prompt |
| 可复用的多步流程、经验、示例 | Skill         |
| 确定性动作、需要权限与审计  | Tool          |

### 6. 面试追问链



1. **问：为什么目录不给正文？** 答：预算；摘要常驻、正文按需，才能挂很多技能。

2. **问：为什么两个调用开关？** 答：控制触发权：有些技能只许模型自动用，有些必须用户显式发起。

3. **问：为什么 Skill 不是 Tool？** 答：Skill 不改变环境，只提供怎么做；Tool 才执行动作，需要校验和权限。

**面试版回答（30 秒）：**

> Skill 是可版本化的任务知识包：目录只放摘要，正文按需加载且不缓存；两个开关决定谁能触发；多提供方按优先级合并。它和 Tool、MCP 的分工是：Tool 管动作，MCP 管连接，Skill 管方法。



***

## 六、记忆与上下文：原始事实和派生视图

### 0. 本章导览：一条数据流串起六个对象

**解决什么问题**：模型每轮只能看到一个有限长度的窗口，但一场任务会产生几十上百条消息，还要引用外部文档。记忆与上下文要同时回答两件事：**事实存到哪、本次给模型看什么。** 这一章的六个对象不是并列的六张表，而是同一条流水线上的不同工位。

**先分清两个词**：

* **记忆（Memory）** = 被存下来的事实本身：SessionLog 里的原始消息，以及外部 Document；
* **上下文（Context）** = 本次调用实际送进模型的那个窗口视图（WindowView）。

记忆远大于上下文；上下文是从记忆里派生、受预算约束的一小部分。

**主线一句话：一份事实 + 一把尺子 + 一个配额，装配出送模主视图；装不下时走两条派生支路，产物全部回灌窗口。**

**四个层次、两条支路**：

| 层 | 对象 | 角色 | 输入 → 输出 |
| -- | -- | -- | -- |
| 事实层 | SessionLog | 唯一真相源，append-only | 追加 Message → 原始消息副本 |
| 度量层 | Tokenizer | 统一的尺子 | 文本 / 消息 → token 数 |
| 约束层 | ContextBudget | 配额与不变量（只算数、不碰消息） | 总预算 / 预留 → 剩余配额 |
| 装配层 | WindowView | 送模主视图 | 事实 + 尺子 + 配额 → 窗口 |
| 派生支路 1 | 压缩（滑窗 / 摘要） | 处理时间轴上装不下的旧事实 | 旧消息 → 摘要，回灌 summary |
| 派生支路 2 | 确定性检索 | 按相关性而非时间取事实 | 查询 → BM25 结果，注入 selected |

**关系图**：

```
事实层  SessionLog（append-only，唯一真相源）
          │ messages()
          ▼
度量层  Tokenizer ──count_message──► 每条消息 token 数
          │                             │
          │                    约束层 ContextBudget
          │                    （总预算/预留/不变量）
          │                             │ 剩余配额
          ▼                             ▼
装配层  build_window_view ───────► WindowView（送模主视图）
          ▲                   system→summary→selected
          │
   ┌──────┴────────┐
   │ 旧事实装不下    │ 需要按相关性取事实
   ▼               ▼
压缩（滑窗/摘要）  确定性检索（BM25）
回灌 summary      注入 selected
└── 派生视图三不变量：不改日志 · 确定性 · 自带元数据
```

**四组必须讲清的关系（面试高频）**：

1. **Tokenizer 是 ContextBudget 和 WindowView 共用的一把尺子**：预算校验（构造期 fail fast）和窗口的贪心装配（每条消息放不放得下）都靠它计数；尺子偏了，配额和窗口一起偏。
2. **约束与执行分离**：ContextBudget 只做算术、从不碰消息列表；真正读消息、决定选哪条的是 build_window_view。一个定规则，一个执行选择。
3. **压缩和检索不是独立系统，产物只有回到 WindowView 才能被模型看见**：摘要落在 summary_message、检索结果注入 selected，它们是窗口的两条输入支路，不是和窗口平级的第三套东西。
4. **所有派生视图共享三条不变量**（与协议层第 6 节呼应）：不修改原始日志、同输入同输出（确定性）、自带 dropped / truncated / summarized_count 等元数据。原始日志不动，任何视图都能丢弃重算。

**对外接口**：上游是协议层（Message 进入 SessionLog）与外部文档；下游是 Agent Loop（取 WindowView 调模型）。Loop 不直接翻 SessionLog，只消费装配好的窗口。

### 1. SessionLog

`session_id` + 按时间排序的 Message 列表；只有 append（及 append\_system/user/assistant/tool 便捷方法），没有修改与删除；`messages()` 返回浅拷贝；可 save/load JSON。读取返回副本是防止调用方拿到内部列表原地改，绕过 append-only 约定。

### 2. Tokenizer 与计数

协议：`count(text)`、`count_message(message)`。离线估算器：CJK 每字 1 token；拉丁词每 4 字符向上取整、至少 1；其他非空白标点 1；空白 0；每条消息加固定结构性开销 4，并累加 role、content、name、tool\_call\_id、tool\_calls 的 JSON 长度。估算与真实 BPE 有偏差，只做保守近似；生产注入供应商分词器。

**口径落点（7.4）**：



* 全程按 **Unicode 字符**，不是字节；`tool_calls` 先 `json.dumps(..., ensure_ascii=False)` 再按上面规则数，所以中文是原字符（每个 1 token，和估算一致）；若字符串里真的是 `\u4e2d` 这种转义文本，`\` 算 1 个标点、`u4e2d` 按拉丁词长度 5 算 2 token，共约 3 token，而真实分词器对转义可能只算 1\~2 个 ——**转义多时偏保守（高估）**。

* **base64 / 长十六进制随机串**：整段是 `[A-Za-z0-9_]+`，按 4 字符 1 token 估算；真实 BPE 对随机 base64 常在 1.5\~2 字符 1 token，所以**偏激进（低估）**—— 会以为还装得下，实际发给供应商就超窗。生产：用供应商 tokenizer 实测，或对 base64 / 高熵串加 2\~3 倍安全系数；`data:` URL、压缩数据先摘要再入上下文。

* `tool_calls` 为空列表 `[]` 或被省略时直接跳过序列化，不进计数。

* `ContextBudget.message_budget` 是属性（`total - system_reserved - tools_reserved`），但 `build_window_view` 实际用的是 `total_tokens - tools_reserved - 固定成本`：**system\_reserved 只在构造期校验、没有被函数扣减**，`system_message` 传了就按实测计入 fixed\_cost，没传就完全不占。生产不要同时依赖 `system_reserved` 和 `system_message` 两套口径。

### 3. ContextBudget 不变量

字段：`total_tokens`、`system_reserved`、`tools_reserved`，派生 `message_budget = total - system_reserved - tools_reserved`。



* 构造时校验：total 必须为正；预留不能为负；两者之和不得超过 total，否则直接 `ValueError`（fail fast）。

* `reserved` 在本实现是**静态预留份额**（配置值），不是实测；生产用分词器实测系统提示与工具声明的真实开销再回填。

* 组装窗口时还会再算一次实际固定成本（system + summary）；若 `total - tools_reserved - 固定成本 < 0`，抛 "系统提示与摘要已超出总预算"。所以 message\_budget 为 0 时不是 "还能塞 0 条"，而是留不出任何历史空间。

* `tools_reserved`**&#x20;配小了在哪层发现（7.3）**：本实现**没有任何一层会发现**。`tools_reserved` 只在 `ContextBudget.__post_init__` 做 "非负、和不超过 total" 的算术校验；`build_window_view` 只做减法，从不读真实 tools 声明；tools 是另外经 `LLMClient.complete(tools=...)` 传给供应商的，窗口装配管不到它。后果：窗口以为有额度、把消息塞满，最后请求总 token 超供应商上限，由供应商返回 400 → `LLMClientError`（不重试），或者被服务端静默截断。生产：装配期用同一 tokenizer 实测 `normalize_tools(tools)` 的 JSON token 数，`actual_tools_tokens > tools_reserved` 时启动期 fail fast（或自动抬高 reserved 并记录）；给单个工具 schema 设上限（如 1500 token）、给工具总数设上限；动态预算 "满了就只暴露核心工具或先裁剪描述"。不要靠静态常数。

### 4. WindowView 与组装

字段：`system_message`、`summary_message`、`selected`、`selected_tokens`、`dropped_leading`、`truncated`。

组装算法：算固定成本 → 剩余配额 → 从**最新往前**单趟扫描消息，放不下的**跳过并继续试更早的短消息** → 结果恢复时间顺序 → 渲染顺序永远是 system → summary → 历史。为什么从近往远：近期上下文与当前任务最相关；被丢的是最前面的旧消息，数量记在 `dropped_leading`，供摘要 / 检索处理。

**"跳选" 会在时间轴留洞（7.1）**：因为遇到放不下的就跳过继续往前找，选中集合完全可能像 `[第 1 条, 第 5 条, 第 30 条]` 这样中间断开（例如第 6 条工具输出特别长）。而且字段名 `dropped_leading` 其实是 `len(messages) - len(selected)`，是**被丢总数**不是 "头部连续区间长度"，名字有误导。风险：① 模型看到 "用户说 A（第 1 条）→ 助手在讨论 C（第 30 条）"，中间因果被抽掉，可能复述错前提；② assistant (tool\_calls) 被选中而其 tool 结果被跳过（或反之），配对悬空，供应商直接报 400 消息序列非法。本实现只讨论了配对悬空，没讨论时间轴因果断裂。替代做法：改为 "遇到第一条放不下就停止（前缀整段截断）"，宁可少装也不留洞；或先把成组单元（见下）收拢，再整组从旧到新丢弃；空出来的额度给摘要。

**关键不变量缺口（生产必补）**：直接按条裁剪可能切断 assistant (tool\_calls) 与它后面的 tool 结果配对，留下悬空引用。做法是把 "一条带 tool\_calls 的 assistant 消息 + 紧跟的全部 tool 结果" 当成原子组，成组保留或成组丢弃；丢弃时可在摘要里留一句占位。

**触顶盲区（3.2，第 4 轮补）**：`max_steps` 耗尽时，最后一轮的工具已执行、tool 消息已回写，但模型**再也没机会看到这批结果**（`final_text` 只是最后一轮 assistant 的文本）。生产两种收口：① 触顶后再跑一次 "不给 tools（或 tools 为空、强制只表达不调用）" 的收口调用，让模型基于已有结果总结；② 不改调用次数 —— 把这批未被模型消费的 ToolResult 写进 `LoopResult.unconsumed_observations`（或 messages 尾标记），返回给调用方并在下一会话首条注入。无论哪种都要在结果里显式标 `stop_reason='max_steps'` 与 "有未消费观察"，不能当 completed 交差；生产返回 "已执行动作清单 + 未完成状态"，补偿靠业务或幂等键。

**原子组整组超预算怎么办（7.2）**：本实现没有原子组逻辑（按条判断）。生产规则写死：以组为单位从最新往旧纳入，组成本 > 剩余配额就**整组丢弃**并继续看更早的组，绝不拆组；如果最新的那个组本身就超过全部可用额度（一组 1 条带 3 个调用的 assistant + 3 条超大 tool 结果），则本轮没有合法窗口 —— 先对该组的 tool 输出做截断 / 摘要压缩后重试纳入，仍放不下就对最近一条 tool 结果降级成 `[结果过大已省略，引用 id=...]` 占位（仍保留 tool 消息本身，**不能删 tool 消息只留 assistant**，否则序列非法）；占位句写在摘要消息或 tool 消息正文里，不能作为独立 role 插入；所有丢弃记 `dropped_groups`/`truncated` 元数据。

### 5. 压缩



| 策略   | 关键字段 / 规则                                                   | 取舍             |
| ---- | ----------------------------------------------------------- | -------------- |
| 滑动窗口 | `keep_recent`，返回 `kept` + `dropped_count`                   | 简单确定，会丢早期事实    |
| 摘要压缩 | `client`、`tokenizer`、`keep_recent`、`model`、`failure_policy` | 保留长期信息，但摘要可能失真 |

摘要压缩流程：消息数 ≤ keep\_recent 则不压；否则旧消息拼成 "role: content" 文本，让模型生成滚动摘要（指令要求保留关键事实、已做决定、未决事项，不编造）；摘要以一个 system 消息 "历史对话摘要：…" 注入，后面接最近消息。

`failure_policy`：`raise` 直接抛；`keep_all` 放弃压缩、保留全部原文（宁可不压，不静默丢历史）。**摘要失败不应阻塞主循环**，生产默认应选降级而非抛错。摘要失真的兜底：原始日志没动，可随时丢掉摘要重算；生产可让摘要引用原消息序号以便回溯。摘要自己也算进预算（fixed\_cost）。

### 6. 确定性检索

`Document(doc_id, text)`、`SearchResult(doc_id, score)`；分词：拉丁词小写、CJK 按单字；子串检索得 1.0；BM25（k1=1.5，b=0.75），同分按 doc\_id 排，0 分不返回，可 top\_k。为什么不用向量：代码符号要精确匹配、可解释、可复现、离线可测、不依赖额外模型调用；代价是同义语义召回弱。低分是否注入由调用方决定，生产设阈值防噪声。

### 7. 面试追问链



1. **问：system+tools 超过总预算会怎样？** 答：ContextBudget 构造期直接报错（预留和超 total）；组装窗口时固定成本再超也报错。这是配置错误，不是运行时降级。

2. **问：裁剪切断 tool\_calls 配对怎么办？** 答：当成原子组成组保留或成组丢。

3. **问：摘要失败怎么办？** 答：failure\_policy 二选一：抛错或用原文（keep\_all）；生产默认降级不阻塞，靠原始日志重算。

**面试版回答（30 秒）：**

> 记忆分两层：SessionLog 是 append-only 的原始事实；窗口、摘要、检索都是派生视图。预算先扣系统与工具声明，再从近往远贪心选消息，并标记丢了什么。裁剪要成组保留 tool 调用与结果，摘要失败要能降级重算。



***

## 七、安全系统：把风险控制从提示词变成硬机制

### 0. 本章导览

**解决什么问题**：提示词里写 "不要执行危险操作" 是可以被注入、诱导、绕过的——把安全寄托在模型听话上，等于没有安全。安全系统用 **不依赖模型判断的硬机制**，在执行前、执行中、执行后分别设防，并且默认值一律是拒绝（fail-closed）。

**子部件清单（先有威胁模型，机制一一对应）**：

| 子部件 | 职责 | 输入 → 输出 |
| -- | -- | -- |
| 威胁模型 | 列出八类威胁 | 威胁 → 对应机制 |
| 权限策略 | 出决策 | ToolCall + 风险 → allow / ask / deny |
| 审批 | 处理 ask | 请求 → allowed_once 等四态（fail-closed） |
| 硬上限 | 成本 / 步数保险丝 | 累计用量 → LimitExceeded |
| 沙箱 | 文件系统边界 | 命令 → ConfinedCommand |
| 脱敏 | 防密钥外泄 | 文本 → 掩码 |
| taint | 不可信内容分隔 | 外部内容 → 标记块 |
| 卡住检测 | 防循环烧预算 | 调用签名 → 重复阈值告警 |
| 命令级授权 | 防命令注入 | argv → allow / ask / deny |

**关系图（门控在执行链路上的位置）**：

```
ToolCall
  ▼
Policy.evaluate ── allow ─────────────► 执行器
                 ─ ask ─► Approval ─► allowed_once 才放行
                 ─ deny ─────────────► 拒绝
执行中：沙箱 · 命令授权 · taint 隔离
全程：硬上限 · 脱敏 · 卡住检测
```

**对外接口**：横切在 Tool 执行链路之上。上游是 ToolCall 与工具的静态风险声明；下游给执行器一个明确结论，执行器不再自己判断安全。

### 1. 威胁模型（先讲威胁，再讲机制）



| 威胁        | 例子                   | 对应机制           |
| --------- | -------------------- | -------------- |
| 提示词注入     | 网页 / 工具输出里写 "忽略以上指令" | 不可信内容标记、权限门控   |
| 越权动作      | 模型调用写文件、危险命令         | 风险分级、审批、默认拒绝   |
| 命令注入 / 绕过 | `cmd && rm -rf /`    | 命令级 argv 授权    |
| 路径穿越      | `../../etc/passwd`   | 沙箱工作区根限制       |
| 数据外泄      | 密钥进入日志或回写模型          | 脱敏             |
| 循环 / 成本失控 | 重复调用同一工具直到烧光预算       | 硬上限、卡住检测       |
| 审批绕过      | 无应答默认放行              | 审批 fail-closed |
| 恶意扩展      | 未信任的 MCP / 扩展被加载     | 信任门控           |

### 2. 权限策略

决策闭合三态：`allow` / `ask` / `deny`。规则是（名称、谓词、决策）。求值：按规则顺序，第一条命中生效；无命中走默认映射：read\_only→allow，write→ask，dangerous→deny。



* 本实现**没有显式的 deny > ask > allow 优先级**，规则顺序即优先级。生产建议把优先级写死（deny 优先，其次 ask，最后 allow），并让 "无命中" 默认 deny—— 安全策略的默认值必须是拒绝。

* **两套默认口径怎么共存 / 运行期选哪套（7.2 / 8.1 追问澄清）**：【实现】的 "无命中走默认映射（read\_only→allow、write→ask、dangerous→deny）" 和【生产】的 "无命中默认 deny" 是**两套不能同时生效的口径**，运行期只能选一套并写清楚：教学默认映射让只读工具开箱即用；生产切到 "默认 deny" 后，**read\_only 也必须由显式规则放行**（如 `PolicyRule(name='allow-readonly', predicate=risk==READ_ONLY, decision=ALLOW)` 排在最前），`read_only→allow` 的默认映射只作为教学口径保留、不再当兜底。换句话说：默认 deny 下 "默认映射" 仍有意义的部分只剩 "给规则写法的缺省参考"，不是运行时行为；否则一条没写规则的只读工具在生产会意外被拒（配置缺失应 fail closed，而不是 fail open）。接线后**所有**工具（含 read\_only）都先过 `policy.evaluate`——read\_only 不是豁免，只是最容易拿到 allow；deny 规则放在规则表前面就能拦任何等级（例如 "禁止某工具名无论风险"）。

* 风险等级由工具静态声明，模型改不了。

* **和第三节执行器开关是什么关系（8.1，必须讲清）**：教学实现里是**两套并存的独立组件，没有接线**。`ToolExecutor` 执行时只读自己的 `allow_write_tools` / `allow_dangerous_tools` 两个布尔（read\_only 恒放行），根本不调用 `PermissionPolicy`；`PermissionPolicy.evaluate` 与 `ApprovalService.request` 都只是独立可测对象，`app.py` 装配里也没接。所以 "规则列表 + 三态" 目前只是策略求值层，"开关" 才是执行层实际生效的那套。生产接法（唯一顺序）：`risk 静态声明 → policy.evaluate(name, risk) → allow 直接交给执行器 / ask 调 ApprovalService.request（只认 allowed_once 放行）/ deny 返回 permission_denied`；执行器不再自己做布尔判断，或者把开关作为 policy 的兜底规则。面试时先说 "实现里执行器只走开关、policy 未接线"，再说 "生产应当由 policy 出决策、审批出结果、执行器只做执行"。

### 3. 审批

结果四态：allowed\_once /rejected/cancelled /unavailable。模式：ask（问应答者）或 never（永不批准，且最先判定，应答者根本没机会被调）。

fail-closed 的具体路径：应答者为空 → unavailable；应答者抛异常 → unavailable；返回 None 或非枚举值 → unavailable；调用方只认 allowed\_once 为放行。这样任何异常都不会变成默认同意。



* **allowed\_once 粒度**：单次 ToolCall。一次 assistant 带 3 个 tool\_calls，应逐个审批；拒绝一个只拒该调用（或按策略整体停），其余不能搭便车。

* **挂起 / 超时**：本实现没有等待与超时。生产：审批带 deadline，超时等价 unavailable → 拒绝；用户主动取消是 cancelled，系统无应答是 unavailable，两者要分开统计。

### 4. 硬上限

`UsageLimit(max_steps, max_cost, steps, cost)`；`record(cost=0.0)` 每次推进 steps+1、cost 累加该次传入值，`steps >= max_steps` 或 `cost >= max_cost` 即抛 LimitExceeded (kind, value, limit)。这是不依赖模型的保险丝：即使模型陷入循环，也会在步数或成本到顶时终止。**口径**：这是 `UsageLimit` 组件自身的语义；【实现】里各 Loop 用的是 `for index in range(max_steps)` 自数步数，**并没有调用&#x20;**`UsageLimit`，`UsageLimit` 是独立可测组件（和 `PermissionPolicy`、`ApprovalService` 一样尚未接线）。接线时只保留一套计数（把 Loop 的 `range` 换成 `limit.record()` 后由 limit 判上限，或 Loop 只把 `limit.record(cost)` 当成本记账、步数仍由 range 管），**不要两边都判**，否则步数上限会被双重计数 / 提前触发。

**成本从哪来、会不会恒为 0（8.4）**：`LLMResponse` 只有 `content / tool_calls / stop_reason`，**没有 usage/token/ 费用字段**；`UsageLimit.record` 的 `cost` 参数默认 0.0，调用方不传就不累加；而且教学版各 Loop（`LinearLoop`、`ReActLoop` 等）根本用的是 `for index in range(max_steps)` 自己数步数，**没有调用&#x20;**`UsageLimit`——`UsageLimit` 与 `ApprovalService`、`PermissionPolicy` 一样是独立组件，`app.py` 也没接。结论：在本实现里 `max_cost` 事实上形同虚设，`cost` 一直是 0，除非调用方自己算好传进去。生产做法：① 在协议层给 `LLMResponse` 加 `usage: {input_tokens, output_tokens, cost?}`，由适配器从供应商响应里回填（OpenAI/Anthropic 都返回 usage）；② 由装饰器或 Loop 在每次模型响应后按定价表折算成本并调 `limit.record(cost)`；③ 拿不到 usage 时用 tokenizer 估算作为下界，并明确标注 "估算"；④ `max_cost` 之外同时设 `max_tokens_total` 与 wall-clock deadline，因为单看钱可能没有定价表、单看步数可能一步就烧掉整窗。

**上限终止时已执行的副作用**：不自动回滚；LoopResult 里已有 messages 与 steps，可审计做了什么。生产返回 "已执行动作清单 + 未完成状态"，补偿由业务或幂等键负责。

### 5. 沙箱

三模式：read-only（拒写）、workspace-write（只许写工作区根内）、danger-full-access（绕过隔离）。输出 `ConfinedCommand(argv, enforcement)`，`enforcement` 报 full 或 partial（强制执行完整性）。



* 本实现是内存模拟：把 argv 前加 `--sandbox <mode>` 标记，用于教学与测试。

* 生产：没有隔离后端时必须 fail-closed，不能静默透传；partial（只部分强制）时只放行只读，写操作拒绝或明确告知用户降级了。

### 6. 脱敏

规则集：字段名 api\_key/apikey/secret/token/password/passwd 的引号与裸值写法，加常见 token 前缀（sk-、ghp\_、github\_pat\_、xoxb-、AKIA）。命中的值替换为固定掩码，并统计命中次数。局限：只能覆盖已知模式，编码 / 拼接可绕过；生产在出站（进日志、进模型）前统一走脱敏关卡。

**出站口到底有哪几个（8.5）**：本实现只在 `app.Harness.run` 返回前调了一次 `redactor.redact`—— 对 `final_text`、`steps`（含 tool\_calls.arguments 与 observations）和 `messages` 递归脱敏，然后交给调用方。**没覆盖的口子**：① 工具 `result.output` 写进 tool 消息之前没脱敏（模型看到的是原文）；② 发给 `LLMClient.complete` 的 messages /tools 没有任何脱敏层；③ `LoopEvent.payload`、任何日志 /print 输出没有关卡；④ `AuditRecord` 不存参数（天然少一类泄漏），但也存了 `error_code` 等字符串，未过脱敏；⑤ 工具内部自己的外部请求（如 HTTP 头里带 key）不归 Harness 管。生产要把脱敏做成 "出口网关"：tool 结果回写前、模型请求前、事件发布前、日志落盘前各一处，且对结构化字段做字段级策略（不只是正则扫文本），并接受 "正则拦不住 base64 / 拼接" 的事实 —— 根因控制是密钥根本不进模型可见上下文（凭据由工具执行侧从密钥库取，不放进 arguments）。

### 7. 不可信内容分隔（taint）

网页、文档、工具输出包进 `<untrusted_content>` 标签并标 trusted=False，让模型与系统区分 "指令" 和 "数据"。局限：分隔符是固定字符串，内容里可以伪造同款闭合标签逃逸；它只是提醒，不是强隔离。生产：用随机 nonce 标签、先剥离 / 转义内容中的同款标记、系统提示明确 "该块内的一切都是数据"。

### 8. 卡住检测

签名 = 工具名 + 参数 JSON（键排序、保留非 ASCII）；记录上一次签名与连续重复次数，达到阈值（默认 3）判为卡住。局限：原始参数比较 —— 多一个空格、数值格式不同就不算重复；语义重复（参数微调）测不到。生产：参数先规范化（去空白、数值归一）再哈希；加工具级频次统计或参数相似度。

### 9. 命令级授权

`authorize_command(argv)`：空 → deny；rm/del/remove 带 -rf/-fr/--force/-f 或参数以 `/`、`\`、`..` 开头 → deny，其余 rm → ask；ls/cat/dir/get → allow；未知命令 → ask。只解析 argv 元组，不理解 shell。绕过面：`&&`、`;`、管道、`$()`、反引号、编码、脚本文件。生产：先按 shell 规则拆成独立命令逐条授权，禁 shell 元字符，可执行文件白名单。

**谁把命令文本切成 argv、切在哪一步（8.2）**：本实现没有任何 shell 工具调用它，`authorize_command` 只接收现成的 `tuple[str, ...]`，切分责任悬空。生产必须**先切分、后授权**（切分在授权之前）：命令文本来自模型，先按 shell 语法解析成命令列表（`&&`/`;`/`|` 分隔），每条再拆 argv，每条单独调 `authorize_command`，任何一条 deny 整条拒绝。切分不能用 `str.split()`：它不剥引号，`rm "-rf"` 会得到 token `'"-rf"'`，不在 `DANGEROUS_FLAGS` 里直接绕过；`shlex.split("rm -rf /")` 能剥引号但对管道 / 替换不做切分，只能用于 "已确认无 shell 元字符" 的简单命令；完整 shell 语法必须用 shell 语法解析器（或干脆不接 shell，用 argv 型工具 API）。连接不是安全：`-Rf` 大小写、`--recursive --force` 长选项、`-r -f` 分写、`r''m` 拼接、`$(echo rm)` 替换、制表符 / 换行分隔，都要在规范化后按同一条规则判。

### 10. 面试追问链



1. **问：规则冲突听谁的？** 答：本实现按顺序首条命中；生产显式 deny > ask > allow，默认 deny。

2. **问：审批一直没人回答呢？** 答：带超时；超时即 unavailable，按 fail-closed 拒绝；用户取消记 cancelled。

3. **问：沙箱 partial 还能跑吗？** 答：只读可以；写拒绝或明确降级告知。

4. **问：分隔符能被内容伪造吗？** 答：能，固定标签可伪造；生产用随机 nonce 并剥离同款标记，且把它当提醒不是强隔离。

5. **问：怎么防命令绕过？** 答：解析 argv、拆子命令、禁元字符、白名单。

**面试版回答（30 秒）：**

> 安全靠硬门控而不是提示词：权限按风险给 allow/ask/deny，默认最小权限；审批 fail-closed，超时即拒绝，一次批准只对应一次调用；沙箱限文件边界，无后端不放行；再加步数 / 成本硬上限、脱敏、不可信标记、卡住检测和命令级授权。每一条都有绕过面，所以要按威胁模型讲。



***

## 八、Agent Loop：把模型、工具、上下文组织成闭环

### 0. 本章导览

**解决什么问题**：模型本身不会主动一轮轮工作，也不会自己判断何时停。需要一个骨架把 "调模型 → 回写 → 执行工具 → 再调模型" 组织成闭环，统一处理终止条件、步数上限，以及不同策略（规划、反思、验证、搜索）之间的差异。

**子部件清单**：

| 子部件 | 职责 | 输入 → 输出 |
| -- | -- | -- |
| StepRecord | 一步的记录 | thought / tool_calls / observations |
| LoopResult | 整场运行的结果 | messages / steps / final_text / stop_reason |
| 公共骨架 | 闭环驱动 | 注入 client + executor → 逐轮运行 |
| 七种策略 | 改变规划 / 反思 / 验证 / 搜索方式 | 同一骨架的不同变体 |
| Event Sourced | 事件追加与状态重建 | Event → fold / replay / fork |

**关系图**：

```
WindowView → LLMClient → LLMResponse
               ▲             │ 回写 assistant
               │             ▼
               │        有 tool_calls？
               │         │是           │否
               │     ToolExecutor   结束 completed
               │         │
               └─ tool 结果回写
保险丝：max_steps / UsageLimit
```

**对外接口**：上游是用户输入、记忆窗口，以及构造期注入的 LLMClient 与 ToolExecutor；下游产出 LoopResult 交给调用方与可观测。终止判据只看 tool_calls 是否为空，不看 stop_reason。

### 1. StepRecord 与 LoopResult



* StepRecord：`index`、`thought`（模型文本）、`tool_calls`（本步动作）、`observations`（对应的 ToolResult 列表，同序）。

* LoopResult：`messages`（完整会话）、`steps`、`final_text`、`stop_reason`、`reasoning_trace`。

### 2. 公共骨架

构造函数注入 LLMClient 与 ToolExecutor，`max_steps` 默认 8（必须正整数）。每轮：调模型 → 追加 assistant 消息（content + tool\_calls 字典）→ 若没有工具调用则结束（completed）→ 否则逐个执行工具，每个结果追加一条 tool 消息（content=result.output，tool\_call\_id=call.id，name=call.name）→ 下一轮。达到上限结束（max\_steps）。

**边界落点（3.1 / 3.2 / 3.3）**：



* `max_steps`**&#x20;限的是模型调用轮次，不是工具执行次数**：实现是 `for index in range(self.max_steps)`，每轮一次 `_call_llm`；一轮返回 3 个 `tool_calls` 只算 1 步（`StepRecord.index` 按轮次编号，`observations` 同序放 3 条）。工具执行次数不另计 —— 生产若担心 "一轮 100 个工具调用"，要另设单轮工具数上限。

* **上限检查在模型响应之后**：没有 "调模型前先检查步数" 的独立代码，`range` 耗尽即退出并返回 `max_steps`。因此**同轮撞车时 completed 优先**：最后一轮（`index == max_steps-1`）模型返回无工具调用，代码在循环体内立刻 `return completed`，走不到循环结束的 `max_steps`；只有每一轮都带工具调用、循环自然耗尽才返回 `max_steps`。

* **Reflexion 无 observation 算成功**：`ReflexionLoop.run` 先判 `if not response.tool_calls:` → 直接 `return 'completed'`（记一条空 observation 的 StepRecord）；只有有工具调用时才走 `all(obs.ok)` 判定。所以 "模型直接给出最终文本、一条 observation 都没有" 是**成功**，判定点在 assistant 回写之后、工具执行之前。`all([])` 为真但这行永远走不到，不要被 Python 语义骗了。

* **Reflexion 的其他口径**：每次 attempt 是 1 轮模型调用（不是多轮 ReAct 内循环）；观察失败后调模型写反思，下一 attempt 把全部反思以 `role=user`、`"上一轮反思，请据此改进：..."` 追加到基础消息之后；`max_attempts` 耗尽返回 `max_attempts`；失败的工具结果不会被当作异常抛。

### 3. 七种策略与选型



| 策略               | 机制                                        | 适合               | 代价              |
| ---------------- | ----------------------------------------- | ---------------- | --------------- |
| Linear           | 最小 while：模型 — 工具 — 回写                     | 链路简单的任务          | 无显式推理轨迹         |
| ReAct            | Linear + 显式 Thought/Action/Observation 轨迹 | 通用基线、要审计         | 轨迹变长            |
| Plan-and-Execute | 先一次规划，解析成步骤，再逐步执行                         | 多步且可先评审          | 计划可能过期；上下文随步骤增长 |
| Reflexion        | 失败后调模型写反思，下一轮把反思注入重试                      | 可自我改进、有失败信号      | 多轮调用，成本高        |
| Tree of Thoughts | 一次生成多候选，评分剪枝取最优再作答                        | 需要多路径探索的问题       | 生成与评估开销         |
| Outer Verify     | 生成后交外部验证器，不过则回填反馈修复                       | 有测试 / 规则 / 独立评审器 | 依赖验证器质量         |
| Event Sourced    | 事件只追加，状态由 fold 得出，可 replay/fork           | 强审计、可回放          | 事件日志增长，副作用重放风险  |



* Linear + 重试与 Reflexion 的本质差别：重试只是原样再调一次，没有任何新信息；Reflexion 把失败反思作为上下文注入下一轮，是 "带反馈的再尝试"。

* 终止条件：Linear/ReAct/Plan/ToT/OuterVerify 以 "无工具调用" 为正常结束；Reflexion 另以 "全部 observation 成功" 为成功；各自有 max\_steps /max\_attempts 上限，OuterVerify 还有 verification\_failed。

* `stop_reason` 取值：completed、max\_steps、max\_attempts、verification\_failed（LLMResponse 侧默认 end\_turn）。**Loop 的终止判据是 tool\_calls 是否为空，不是 stop\_reason**。

### 4. Event Sourced 的重放与幂等

Event (sequence, event\_type, payload)；EventStore 追加自动编号，支持 fold（由事件算状态）、replay（重建）、fork（复制到某个序号的子集，用于分支）。



* 崩溃恢复：从事件日志重建状态。

* 重放时不会再执行副作用：重放只读日志；但如果在恢复后重新驱动 Loop，已发生的工具调用必须靠幂等键去重，否则会再做一次。

* at-least-once 与 exactly-once：日志记录本身是 "至少一次" 语义（可能重放）；exactly-once 的外部效果要靠幂等键 + 去重表实现，不能靠日志本身保证。

* **幂等键由什么组成、fork 分支怎么隔离（3.4）**：本实现的 `EventStore` 只追加 `model_response(index, content)` 和 `tool_result(ok, output)` 两类事件，**payload 里没有 tool\_call\_id、没有幂等键、没有去重表**，`replay()` 只是复制事件、`fork(at_sequence)` 只是截取序号 ≤ n 的事件到新 store—— 所以实现层面 "靠幂等键去重" 是空白，纯设计原则。生产建议：幂等键 = `run_id + branch_id + tool_call_id`（可再加 `tool_name` 与参数哈希防同 id 复用）；`fork` 出来的分支必须分配新 `branch_id`（或 fork\_point 序号进键），去重表以 `(branch_id, tool_call_id)` 为主键、或以表分片隔离 —— 因为分支的语义就是 "同一个 tool\_call\_id 在两边是两次有意的独立执行"，只按 tool\_call\_id 去重会把新分支误判成重复而跳过；反过来同一个 branch 内重放才该命中旧记录。业务幂等键（如订单号）要传给工具体自己用，不替代调用级 key。

### 5. 面试追问链



1. **问：上限到了，已经执行的副作用怎么办？** 答：不回滚；结果里保留全部步骤可审计；生产返回已执行清单与未完成状态，靠补偿或幂等键。

2. **问：Reflexion 和重试差在哪？** 答：重试不带新信息；Reflexion 把反思写进上下文再试。

3. **问：事件重放会重复执行工具吗？** 答：重放只读不执行；恢复后重新驱动要有幂等键去重。

**面试版回答（30 秒）：**

> Loop 是执行骨架：调模型、回写 assistant、有工具就执行并回写 tool、再调模型，直到没有工具调用或触顶。不同策略只改变规划、反思、验证与搜索方式；终止以工具调用是否为空为准，上限是独立保险丝。



***

## 九、多 Agent 编排：管理多个执行单元

### 0. 本章导览

**解决什么问题**：单个执行单元上下文有限，而复杂任务需要并行处理、专业分工或隔离失败。多 Agent 编排管理多个执行单元的 **隔离、谱系、通信与依赖**，保证子单元之间不会互相污染、依赖关系不成环。

**子部件清单**：

| 子部件 | 职责 | 输入 → 输出 |
| -- | -- | -- |
| Lineage | 谱系与深度 | name / parent / depth / path |
| Coordinator | 分发、深度限制、回收 | 子任务 → 线程池并发 → 结果 |
| spawn / fork | 两种上下文继承方式 | 干净上下文 / 继承父前缀（深拷贝隔离） |
| SubAgentResult | 子单元结果 | output / stop_reason / path |
| TaskBoard | DAG 依赖管理 | AgentNode / blocked_by → Kahn 拓扑序 |
| MetaHarness | 后端工厂统一入口 | provider + prompt → start |

**关系图**：

```
父 Coordinator
 ├─ spawn（干净上下文）─► SubAgent ─► SubAgentResult
 ├─ fork（继承父前缀，深拷贝隔离写入）
 └─ parallel（线程池，按提交顺序回收）
TaskBoard：AgentNode + blocked_by → 拓扑序，有环即拒
```

**对外接口**：上游是父任务与编排配置；下游把 SubAgentResult 交回父单元，TaskBoard 负责跨单元依赖。每个子单元内部仍是一个完整 Agent Loop。

### 1. 对象与字段



* Lineage：`name`、`parent_name`、`depth`、`path`（用 `/` 拼的完整谱系）。

* SubAgentResult：`name`、`path`、`depth`、`output`、`stop_reason`。

* Coordinator：持有 llm、executor、name、lineage、max\_depth（默认 4）、context（父上下文前缀）、children、catalog。

### 2. spawn 与 fork



* spawn：全新上下文（只给 prompt），适合独立子任务。

* fork：深拷贝父上下文前缀 + 追加新 prompt，子方写入不影响父方；适合需要共享已完成事实的子任务。

* **深拷贝代价**：O (上下文大小) 的时间与内存，上下文越长越贵；fork 的判据是 "子任务必须知道父方已确认的事实"，否则用 spawn 传摘要更省。**教学版继承的是 Coordinator 构造时给定的&#x20;**`context`**&#x20;列表，不是父循环的全部消息**—— 所以父循环跑了 5 步、产生 20 条消息，fork 出来的子代理**看不到**，只能看到构造 Coordinator 时传入的那份 context（通常为空）。这不是矛盾，是教学简化：设计意图是 "fork 继承父前缀"，实现只做到 "继承构造时给的静态前缀"。生产：把当前 Loop 的 `messages` 在 fork 时刻快照传进 Coordinator / SubAgent，或把 Coordinator 挂到 Loop 上通过回调取当前消息；同时在 `SubAgentResult` 或谱系里标 `inherit_source` 便于排查。

* `dispatch_parallel`：线程池并发，结果按提交顺序返回；默认最多 4 个 worker。并发写 children/catalog 是列表追加，依赖 GIL；生产需要锁。

* **换多进程 / 无 GIL 怎么办（9.2）**：`dispatch_parallel` 里 `pool.submit(self.spawn, ...)`，而 `spawn` 会 `self._children.append(child)`、`self.catalog.append(lineage)`—— 在 CPython GIL 下 `list.append` 原子，凑合能用；free-threaded Python 或多进程（每个进程独立内存，回传的是副本）就不成立。生产：线程模型用 `threading.Lock` 保护名册与 catalog（或改用队列 /actor 单写者）；多进程模型不要共享 Coordinator，改为任务队列 + 结果汇总，谱系由父进程在派发时先登记（预分配 lineage 再下发），回收逐个确认。还有一点：`spawn` 里 `child.run()` 是阻塞的，线程池只是让多个子代理并行跑，共享的 `executor`/`llm` 也必须线程安全（审计列表追加、连接池）。

* **提交序 ≠ 完成序（9.2）**：`[future.result() for future in futures]` 按 futures 列表顺序取结果，也就是**结果数组第 i 位对应 tasks 第 i 个**，谁先跑完不影响位置。父代理 / 调用方必须按 `name` 或下标取，不能把 `results[0]` 当成 "最先完成的那个"；需要按完成顺序处理时用 `as_completed` 或让子代理回调。

### 3. 失败与变更



* 子代理失败：SubAgentResult 没有 ok 字段，靠 stop\_reason 判断；生产应加 status/error，DAG 节点标失败并重试，依赖它的节点保持阻塞。

* 运行中新增依赖：TaskBoard 重新做拓扑校验，出现环或未知依赖就拒绝。

* 回收：`dispose` 逆序（先子后父）标记 disposed；生产还要释放连接、取消在途请求、清上下文。

* 深度限制：创建子级 lineage 时 depth 超过 max\_depth 抛 DepthLimitExceeded，防止递归失控。

### 4. TaskBoard 与 MetaHarness



* AgentNode：`name`、`prompt`、`blocked_by`、`children`。

* TaskBoard：允许前向引用；`ready_order()` 用 Kahn 拓扑排序，未知依赖报错，有环抛 CyclicDependency。

* **TaskBoard 的三个细节（9.4）**：① 节点存在 `dict[name → AgentNode]`，`add` 直接赋值 ——**重名不报错，后加的静默覆盖前者**（生产：add 时检测重名并抛 `DuplicateNode`）；② `ready_order()` 返回的是**全部节点的合法执行顺序**（拓扑序），不是 "当前可执行的那一批"—— 入度为 0 的节点都进队，队列先进先出，同级按登记顺序；要 "当前可执行集" 得自己按 blocked\_by 是否都已完成来筛；③ 未知依赖报错信息是 `节点 {name} 依赖未知任务 {dependency}`，**能定位到谁依赖了谁**；但环报错只给 `任务依赖存在环，无法确定执行顺序`，不指环上节点 —— 生产把剩下 indegree>0 的节点列表带出来，或用 DFS 找回边定位环路。

* MetaHarness：按名字注册后端工厂，统一 `start(provider, prompt, **kwargs)`；屏蔽不同后端与供应商。

### 5. 面试追问链



1. **问：什么时候 spawn，什么时候 fork？** 答：需要共享父方事实用 fork（代价是深拷贝）；独立子任务用 spawn。

2. **问：子代理失败怎么办？** 答：结果里带 stop\_reason；生产标 DAG 节点失败、重试、阻断下游。

3. **问：为什么限制深度？** 答：防递归失控与上下文爆炸。

**面试版回答（30 秒）：**

> 多 Agent 编排管的是隔离、谱系和依赖：spawn 给干净上下文，fork 继承父前缀但深拷贝隔离写入；Coordinator 负责深度限制、分发与先子后父回收；TaskBoard 用拓扑排序保证 DAG 无环。



***

## 十、扩展、启动与可观测性

### 0. 本章导览

**解决什么问题（三个问题，一章回答）**：

1. 能力如何安全地 **插拔**——MCP、Skill、中间件不能想装就装；
2. 几十个部件按什么顺序 **启动**，才不会出现依赖悬空；
3. 运行过程如何 **留痕**，让事后能还原、能审计。

**子部件清单**：

| 子部件 | 职责 | 输入 → 输出 |
| -- | -- | -- |
| ExtensionManifest + TrustGate | 扩展准入 | 清单 → 信任校验，不通过即拒 |
| Middleware | 洋葱模型包裹请求 | 层层 next()，可改上下文 / 返回值 |
| HookPoint | 关键点注入与否决 | 回调 → 注入或 HookVeto |
| Bootstrapper | 启动七阶段 | 配置 → 按依赖顺序装配 |
| PromptSection | 系统提示词组装 | 排序 / 插值 / complete 规则 |
| 三类可观测记录 | 运行留痕 | LoopEvent / AuditRecord / BootEvent → join |

**关系图**：

```
config → trust_gate → discover → connect
       → register → expose → assemble_prompt（七阶段，顺序由依赖决定）
运行期：Middleware 洋葱 + HookPoint 注入 / veto
留痕：三类记录 ── run_id + 单调序号 + tool_call_id ── join
```

**对外接口**：启动期横接所有部件，是唯一的装配入口；可观测记录被所有部件写入，再靠 run_id 串成一条完整 trace。

### 1. 扩展清单与信任门控

ExtensionManifest：`name`、`version`、`kind`（mcp/skill/middleware）、`trusted`、`tools`、`endpoint`。TrustGate 放行 "清单自称可信" 或 "名字在信任集合" 的扩展，否则抛错。信任门控必须在发现与连接之前：不信任的扩展连元数据都不读、不建立连接，避免加载即执行副作用。



* **"清单自称可信" 是设计缺陷（10.1 追问）**：`TrustGate.check` 的条件是 `manifest.trusted or manifest.name in set`—— 清单是扩展自己带的，任何扩展把 `trusted=True` 写进去就过门控，门控形同虚设。教程此前只写了放行条件、没有评述这个风险，必须自己点破。两条放行里只有 "name 在信任集合（框架侧配置）" 是真凭据，`manifest.trusted` 只能当 "作者期望" 的线索。生产：信任不能由被检查方自报 —— 以**签名**（发布者密钥签清单 body）或**受信名单 name + sha256 哈希钉定**为准；自报 `trusted=true` 一律不信甚至直接拒绝；信任集合只来自部署配置，不读清单字段；清单变化（哈希不符）即失效重审。

### 2. 中间件与 Hooks



* Middleware 是洋葱模型：外层先进入、后返回；可以改上下文、改返回值。

* HookPoint 按 `(order, name)` 排序触发；回调返回 None 忽略；返回含 `veto` 的字典则抛出 HookVeto 权威拒绝；其他返回值作为注入收集。

* **冲突谁说了算**：HookVeto 是权威拒绝，中间件不得捕获后继续执行；生产要保证 veto 立即短路。Hook 注入来自进程内受信扩展，但内容可能夹带外部数据，应带来源标签；不可信内容仍需 taint 包装。

* **HookVeto 靠约定还是机制（10.2）**：本实现是**纯约定**。`HookPoint.emit` 调回调，遇到 `{'veto': True}` 就 `raise HookVeto`；`MiddlewarePipeline.run` 只是把 `next(context)` 层层包起来，没有拦截异常，也没有 "已否决" 状态位 —— 任何中间件写 `try: next(ctx) except HookVeto: return ok` 技术上都拦得住，框架无从知道。而且 `emit` 里是 "逐个回调、先收集注入、最后返回列表"，前一个 hook 返回注入、后一个 hook 才 veto，前面收集的注入作废。生产把 veto 做成**机制**而非异常：① `emit` 返回显式结果对象 `{allowed: false, reason}` 而不是抛异常，调用方必须检查 `allowed` 才能继续；② 否决后在 context 上置 `aborted=True`（不可被下游清除），后续每个 middleware/handler 入口检查该位；③ 中间件注册走审批 / 内置白名单，不允许业务代码自写 try/except；④ 或将 veto 作为返回值一路冒泡，不经过中间件。**注入合并顺序**：本实现没有合并规则，`emit` 只按 `(order, name)` 顺序返回 list，怎么合由消费方定；生产应定义语义 —— 文本类按 order 追加、键值类冲突时后写覆盖或直接报冲突（安全相关字段如权限、白名单禁止被注入合并）。

* **前一个 hook 已改了 context，后一个才 veto，改动作不算数吗（10.2 追问）**：**不回滚**。`emit` 把同一个 `context` dict 传给每个回调，前一个 hook 原地 `context['x']=...` 已经生效，后一个 veto 只抛异常 / 丢返回值，已写入的修改留在对象里；"前面注入作废" 作废的只是 `emit` 收集的返回值列表，不是已发生的原地修改。生产约定（按优先级）：① hook 禁止原地修改，返回新 context / 补丁（框架在全部 hook 通过后再一次性合并提交）；② 必须改的放在 "提交点之后" 执行（veto 判定完才落状态）；③ `aborted` 位置于 context 本身且每个入口先查，发现 aborted 就不再用 context 里任何被改过的字段；④ 事务化：veto 时丢弃这次 emit 的提交视图，而不是回滚已写字段。这跟数据库 "写前先校验、通过后提交" 是同一个思路。

### 3. 启动七阶段及每阶段为什么在这里



| 阶段                 | 做什么                           | 为什么在这个位置                      |
| ------------------ | ----------------------------- | ----------------------------- |
| 1 config\_merge    | 分层配置深度合并，后者覆盖前者               | 后面所有阶段都依赖合并后的配置               |
| 2 trust\_gate      | 逐个校验扩展信任                      | 先筛掉不可信扩展，后续不碰它们               |
| 3 discover         | 记录发现到的扩展                      | 先知道有什么，才谈连接                   |
| 4 connect          | 建立 MCP 等连接                    | 连接需要已通过信任门控的清单                |
| 5 register         | 注册工具（校验名称唯一 + 模式合法；**不校验风险**） | 连接后拿到能力，先进注册表做合法性校验           |
| 6 expose           | 导出工具声明给模型                     | 只有注册成功的工具才能暴露                 |
| 7 assemble\_prompt | 组装系统提示词                       | 提示词里引用的工具 / 技能清单依赖前面注册结果，所以最后 |

每阶段追加 BootEvent (sequence, phase, detail)；BootReport 含 events、registered\_tools、system\_prompt。

### 4. 系统提示词组装

PromptSection：`name`、`order`、`text`、`interpolate`、`complete`。按 (order, name) 排序后用 `\n\n` 拼接；`{{var}}` 插值，缺变量报错；重名报错；`complete=True` 的段落若存在则只使用它（整段替换），多个 complete 报错。



* **排序与冲突细节（10.4）**：排序键是 `(order, name)` 元组，order 相同按 name 字典序；`complete=True` 是 "整段替换其他所有 section"（连插值也只插它自己）；多个 complete 报错是**保护**不是缺陷 —— 它防止两套完整提示词互相覆盖、谁在后谁生效的隐式行为，要求装配方只能有一个权威全局提示词；缺 `{{var}}` 直接抛 `PromptAssemblyError`（同样 fail fast，不静默留空）。

* `{{var}}`**&#x20;插值会不会被外部文本利用（10.4 追问，模板注入）**：变量表**不是全局魔法**，是 `assemble(variables: dict[str, str])` 的调用方（Bootstrapper 的调用者 / 装配方）显式传进来的，缺键就报错；所以 "能插什么值" 取决于装配方传了什么。但 `PromptSection.interpolate` 默认是 `True`，**任何进入 section 的文本都会被当模板扫一遍**：如果 Skill description、工具描述、用户输入这类外部 / 不可信文本被直接塞进一个 `interpolate=True` 的 section，恰好含 `{{api_key}}` 就会读出变量表里的值（把秘密打进系统提示），或者因缺变量让整个启动失败（DoS）。本实现没有任何转义 / 隔离逻辑。生产：① 模板 section 与数据 section 分离，外部文本一律用 `interpolate=False` 注册（本实现已有该字段），或拼进去前把 `{`、`}` 转义；② 变量表只放受信值（如版本号、路径），密钥类变量根本不进模板变量表；③ 先插值、后拼外部文本，绝不先拼再插值；④ 对最终渲染做敏感模式告警。

### 5. 三类可观测记录怎么串起来



| 记录          | 字段                                                                             | 用途       |
| ----------- | ------------------------------------------------------------------------------ | -------- |
| LoopEvent   | event\_type、payload、timestamp                                                  | 循环过程流式输出 |
| AuditRecord | tool\_call\_id、tool\_name、ok、duration\_ms、error\_code、truncated、risk、timestamp | 工具执行审计   |
| BootEvent   | sequence、phase、detail                                                          | 启动阶段回放   |

join 方式：同一次运行带 `run_id`，各记录带单调递增序号与 `tool_call_id`；用 tool\_call\_id 把 AuditRecord 与消息日志里的 assistant.tool\_calls 对上，用 run\_id 把 loop 事件与启动记录归到同一次运行。教学版暂未统一 run\_id，生产应补。

**没有 run\_id 时怎么归属、能不能反推（10.5）**：本实现三类记录都没有 run\_id——`LoopEvent` 只有 `event_type/payload/timestamp`（且 Loop 目前只定义未实际发射），`AuditRecord` 只有 `tool_call_id/tool_name/.../timestamp`，`BootEvent` 只有 `sequence/phase/detail`；`SubAgentResult` 有 `path`，但记录里不带 path。所以多 Agent 并发时，`AuditRecord` 只能靠 `tool_call_id` 去消息日志里找归属，`BootEvent` 只属于启动期本身，`LoopEvent` 无上下文 ——**无法可靠反推属于哪个子代理**（时间戳在并发下重叠，单会话假设不成立）。生产：用 contextvar / 显式参数把 `run_id`、`parent_run_id`、`agent_path` 透传到 LLM 装饰器、Loop、ToolExecutor、事件发布器，每条记录都带；`AuditRecord` 加 `run_id` 与 `agent_path`；子代理的 run\_id 由父分配且父记录 `spawn` 事件，审计才能 join 成树。反推只作为日志缺失时的兜底：单线程顺序执行且每步时间不重叠时可近似按时间窗归属，并发下必须放弃。



* **contextvar 跨线程的坑（10.3 追问）**：`dispatch_parallel` 是 `ThreadPoolExecutor` 开 worker 线程；Python 的 `contextvars.ContextVar` **不自动跨线程传播**—— 父线程 `set()` 的值，worker 里读到的是默认值 / 空。正确做法二选一：① 在派发前 `ctx = contextvars.copy_context()`，每个任务 `pool.submit(ctx.run, self.spawn, name, prompt, llm=task_llm)`（注意 `copy_context()` 要每个任务单独 `copy()`，否则多线程共用同一 Context 会抛 "Context 已进入"）；② 不用 contextvar，把 `run_id/parent_run_id/agent_path` 作为显式参数一层层传（`spawn` 签名里加，构造 Loop/Executor/ 记录器时注入），线程模型下最稳。`run_id` 的赋值时点：**在&#x20;**`spawn`**&#x20;里由父线程分配并 set（父给子编号）**，子代理的日志 / 审计在子线程内读；worker 入口再 set 就晚了 ——`spawn` 开头的 lineage/run\_id 计算和 `self._children.append` 都还在父线程，最好在任务函数第一行（进入子线程后）立即 set 自己的 run\_id、退出前 `reset`（`try/finally`），并在此之前父已记下 `spawn(run_id, parent_run_id, path)` 事件，保证父子都在日志里。

**Hook 注入的来源标签与 taint 归谁（10.3）**：本实现 `HookPoint.emit` 只返回回调给的 dict 列表，**没有标签字段、没有注入角色、没有 taint 包装**，"应带来源标签" 只是文字建议。生产：由**框架**而不是 Hook 作者统一包装 —— 每个 hook 注册时带 `name`/`trusted`，`emit` 收集的每条注入自动补 `source=hook.name`、`trusted=hook.trusted`；消费方把注入转成消息时，受信 hook 的文本进 `role=system` 的附加段或 `role=user` 块，夹带外部数据的强制过 taint 并套 nonce 标签；hook 回调只返回纯内容，不能自报 "我已可信"（标签由框架写，不读回调里的 source 字段，防伪造）。

### 6. 面试追问链



1. **问：trust\_gate 为什么在 discover 前？** 答：不信任的扩展连发现和连接都不该做，避免只有读取元数据也会触发加载的做法。

2. **问：assemble\_prompt 为什么最后？** 答：提示词要列出已注册的工具和技能，必须等注册与暴露完成。

3. **问：Middleware 和 Hook Veto 冲突听谁的？** 答：veto 是权威拒绝，必须短路，中间件不能吞。

4. **问：三类记录怎么 join？** 答：run\_id + 单调序号 + tool\_call\_id。

**面试版回答（30 秒）：**

> 扩展靠清单与信任门控进入系统，启动按合并配置、信任、发现、连接、注册、暴露、组装提示词七阶段走，顺序由依赖决定。中间件包裹请求，Hooks 可在关键点注入或一票否决；循环事件、工具审计、启动记录靠 run_id 与序号串成一条 trace。



***

## 十一、最终 60 秒面试回答

> Harness 是模型之外的运行时。模型只生成文本和结构化工具请求；Harness 用统一协议对象（Message、ToolCall、LLMResponse）把它们变成可执行、可审计、可恢复的过程。LLMClient 屏蔽供应商并做错误归一化，重试、缓存、路由、回退以装饰器叠加；ToolExecutor 按查找、校验、权限、执行、归一化、截断、审计七步受控执行；SessionLog 以 append-only 保存原始事实，窗口与摘要是派生视图；安全用权限、审批、沙箱、硬上限、脱敏和卡住检测做硬门控；Agent Loop 驱动模型 — 工具 — 回写闭环，多 Agent 用 Coordinator、谱系和 DAG 管隔离与依赖；启动按信任门控与七阶段装配，事件与审计串成可观测 trace。



***

## 附：高频追问速查表



| 追问                            | 一句话答案                           |
| ----------------------------- | ------------------------------- |
| 为什么工具调用要结构化                   | 校验、权限、审计都要字段确定；自由文本要二次解析        |
| 为什么用 tool\_call\_id 不用 name   | 并行与乱序下唯一 id 才可靠，name 可重名        |
| None 与 \[] 的区别                | 不存在 vs 存在为空；执行等价、审计不同           |
| stop\_reason 与 tool\_calls 冲突 | 以 tool\_calls 是否为空为准            |
| 为什么缓存只做精确匹配                   | 语义近似可能返回错误答案；精确键可解释、可失效         |
| 为什么 401 不重试                   | 重试不会让凭证变对；回退会掩盖配置错误             |
| 为什么工具异常不抛出                    | 归一化成结果回写，让模型改方法；单点失败不击穿循环       |
| 为什么参数要深拷贝                     | 隔离工具对入参的原地修改                    |
| 非幂等写超时怎么办                     | 不自动重试，结果未知，查询 / 补偿              |
| 为什么审批 fail-closed             | 无应答、异常、非法结果都不能变成默认同意            |
| 沙箱 partial 怎么办                | 只读放行，写拒绝或显式降级告知                 |
| 分隔符能防注入吗                      | 不能，只是提醒；生产用 nonce 并剥离伪造标记       |
| 裁剪会切断 tool 配对吗                | 会；按成组原子裁剪                       |
| 摘要失败怎么办                       | failure\_policy：抛错或保留原文；生产降级不阻塞 |
| fork 代价                       | 深拷贝整个上下文前缀；独立任务用 spawn          |
| 为什么 trust\_gate 最先            | 不可信扩展不读不连                       |
| 事件重放会重复执行吗                    | 重放只读；再次驱动靠幂等键去重                 |



***

## 十二、实现落点与边界 40 问（v3 新增・终稿保留・直答速查）

> 用法：面试官第三层追问多为 "谁负责 / 哪个字段 / 冲突谁优先 / 默认值 / 边界数值"。下表每题一句结论 + 一句落点；需要展开时回看对应章节。

### Q1 协议层



1. **三个 ToolResult 全&#x20;**`ok=False`**&#x20;之后怎么走？谁判卡住？** 不终止，失败以 `ok=False` 回写 tool 消息，模型改参数继续；兜底是 `max_steps` 与（生产的）卡住检测。教学版 Loop 不内嵌卡住检测 ——`StuckDetector` 由 `app.Harness.run` 在循环结束后回放 steps 统计，`is_stuck` 只做诊断不终止；生产在每步执行后在线 `observe`，签名连续第 3 次出现判定卡住，终止时用新增 `stop_reason='stuck'` 或注入提醒。

2. **同一轮&#x20;**`tool_calls`**&#x20;里 id 重复会怎样？协议层校验唯一吗？** 不校验。`Message`/`ToolCall` 只是数据契约，`append_tool` 只要求 `tool_call_id` 非空；重复 id 会导致两条 tool 结果回填同一 id，回链无法区分归属（两条都 "对得上"）。生产在适配器归一化和写日志前校验一轮内 id 唯一，重复告警 / 丢弃，重放报 `duplicate_tool_call_id`。

3. `tool_calls=[]`**&#x20;与字段缺失在什么场景必须区分？** 执行等价（`if msg.tool_calls:` 对两者都假）；序列化与审计必须区分（`is None` 判字段缺失，`[]` 判显式空）。可量化指标：一次运行里 "显式空列表的 assistant 消息条数" 与 "字段缺失的 assistant 消息条数"（重放比对、审计统计、跨语言兼容测试都用它）；阈值按业务定，教程不给具体数字。

### Q2 LLMClient



1. **429 该先重试满还是快回退？** 推荐顺序 `回退(重试(原始))`：先在当前客户端试满 `max_attempts`（默认 3，含首次）再切下一家；n 家最坏尝试数相加不是相乘。取舍：配额型 429 直接回退，瞬时并发型可短退避重试；本实现无按错误细分，只认 `retryable`。生产：读 `retry_after`、给全链路统一总预算（总次数 /deadline/ 成本），别让每层各自 max\_attempts 叠成倍数。

2. **缓存键里带每轮新生成的 tool\_call\_id，多轮会话还能命中吗？** 不能（或极低）。缓存键含完整归一化 messages，`sort_keys` 只管字典键序，消息列表顺序与字段值都参与；每轮新 id 让键变化。精确缓存只对 "逐字节相同的请求" 有意义：固定提示的评测 / 回归、重放、人工重发同一请求；对连续 Agent 循环意义有限（历史每轮都变）。生产若要做命中：排除 id / 时间戳等非语义字段，或改按 "语义前缀 / 消息摘要" 分桶并接受风险。

3. **路由选中的客户端不支持 tools，Router 会先校验能力吗？** 不会。`ModelRouter` 只把 messages/tools/model/options 原样转发（RouteContext 里 tools 只归一化，不比对客户端能力），规则由调用方自写；不支持时由供应商标适配器报错（多为 400 `LLMClientError`，不重试）。生产：客户端注册时声明 capabilities，路由前校验，不匹配 fail fast 换候选或报配置错。

### Q3 Agent Loop



1. `max_steps`**&#x20;限模型轮次还是工具执行次数？** 模型调用轮次。实现 `for index in range(max_steps)`，每轮一次 `_call_llm`；一轮 3 个 tool\_calls 只加 1。工具次数不另计，生产要另设单轮工具数上限。

2. **Reflexion 无 observation 算成功还是失败？判定在哪？** 成功。先判 `if not response.tool_calls: return 'completed'`，这条在 `all(obs.ok)` 之前，所以 "直接给最终文本" 按 completed 返回；判定点在 assistant 回写后、工具执行前。

3. `max_steps`**&#x20;触顶与本轮无工具调用同轮发生，返回谁？上限检查在哪？** 返回 `completed`。检查在模型响应之后：循环体内发现无 tool\_calls 立刻 return completed，走不到循环结束的 max\_steps；只有每轮都带工具调用、`range` 耗尽才是 `max_steps`。

4. **Event Sourced 幂等键由哪几段组成？fork 后两个分支同&#x20;**`tool_call_id`**&#x20;怎么隔离？** 本实现没有幂等键、没有去重表（payload 只有 index/content 或 ok/output）。生产：key=`run_id + branch_id + tool_call_id`（可加参数哈希）；fork 必须分配新 branch\_id，去重表主键含 branch\_id（或按分支分表），否则新分支的合法独立执行会被误判成重复。

### Q4 Tool



1. **output 超限截断，**`data`**&#x20;截不截？data 很大会怎样？** 不截、不限长。只截 `output`（按字符数，默认 4000），`data` 留在进程内 ToolResult（被 `LoopResult.steps[].observations` 整份持有），不进模型上下文（Loop 只写 `result.output`）；风险是内存与落盘膨胀。生产给 `data` 设上限 / 只放摘要 + 引用（大对象进 blob，回传 id）。

2. `to_tool_spec`**&#x20;为什么深拷贝？浅拷贝出什么事故？schema 未声明的额外字段忽略还是报错？** 深拷贝隔离 "对外声明" 与 "注册事实"：浅拷贝下嵌套 `parameters` 仍共享，调用方 / 中间件改一下就会改掉执行器用来校验的 schema，导致暴露与校验不一致并跨请求污染。额外字段**默认放行**（JSON Schema `additionalProperties` 默认 `true`）；只有 schema 显式 `false` 才报错。生产对写类 / 外部工具显式写 `false`。

3. **工具&#x20;**`raise SystemExit/KeyboardInterrupt`**，第 4 步捕得住吗？** 捕不住。只 `except Exception`，`BaseException` 直接穿透执行器与 Loop；且 `_record_audit` 在调用之后执行，这一条不会留 AuditRecord。这是刻意让 Ctrl-C 能停；生产：审计放 `finally`，穿透时把在途写标 "结果未知、不重试"，正常取消用取消令牌。

4. **MCP 外部工具映射成内部 Tool 时&#x20;**`risk`**/**`idempotent`**&#x20;从哪来？**`tools/list`**&#x20;有吗？register 校验什么？** `tools/list` 只有 name/description，没有 parameters/risk/idempotent；`register` 只校验 name 唯一与 schema 合法性，不做风险校验（本实现）。生产：接入方显式声明，缺省最保守 `risk=write`、`idempotent=False`；声明了才降级；未声明按缺省走策略。

### Q5 MCP



1. **超时 "按幂等性决定是否重试"，外部工具的&#x20;**`idempotent`**&#x20;谁声明？默认当幂等吗？** 协议不提供，接入方声明；默认当**非幂等**（不重试、审批一次只对一次调用）。

2. **tools/call 返回 JSON-RPC error，数字 code 怎么变内部稳定错误码？同码不同义怎么区分？** 本实现把 error 直接转 `McpProtocolError(message)`，数字 code 丢弃，只有 `-32601`。生产映射：`-32601`→`tool_not_found`/`mcp_method_not_found`；`-32602`→`validation_error`；`-32603`→`mcp_internal_error`；`-32000~-32099`→`mcp_server_error` 并保留 `(server_name, raw_code)`，用 server\_name 消歧；未知归 `mcp_error_unknown`，不靠 message 文本做控制流。

3. **工具被删瞬间，模型拿旧名发 tools/call：照发还是本地拒？返什么码？** 本实现只看前缀就照发，服务器回 `-32601` → `McpProtocolError`。生产：发前查本地快照，没有就本地拒 `tool_not_found` 并触发刷新；已发出遇 `-32601` 同样映射 `tool_not_found` 并刷新。

4. **断连重连后 schema 变了，上下文里是旧 schema，怎么处理？** 本实现没有 schema、没有重连逻辑（`disconnect` 清空只有 name/description 的快照）。生产：`tools/list` 返回完整 `inputSchema`，重连 /list\_changed 后 diff + 打版本号；下一轮用新 schema，本轮用旧快照；旧参数按新 schema 校验失败 → `validation_error` 且把新 schema 放 `data` 让模型修；变更记事件告警。

### Q6 Skill



1. **"模型根据目录摘要选择" 在协议上怎么发生？**`get`**&#x20;是工具吗？摘要常驻吗？预算算哪块？** 教学实现是断开的：`list()` 返回摘要、`get()` 是注册表方法，不是工具，也没有代码把摘要写进系统提示。生产两条通路：① 摘要作为 `PromptSection` 常驻（带预算）+ 暴露只读工具 `skill.get/use_skill` 给模型；② Harness 前置匹配（`/name` 或关键词）直接 get 注入。**预算归属**：常驻摘要随 system 提示计入窗口**固定成本**（占 `system_reserved`），不占 `message_budget`；`get` 出来的正文作为普通消息追加在**历史区末尾**，计入 `message_budget`、最先被窗口保留。

2. **Skill 正文以什么 role 注入？可信吗？过 taint 吗？怎么和真用户输入区分？** 实现不注入、无 role/taint/ 信任级。生产：作为非 system 消息注入（`role=user` 的 `[skill:name]` 块或 tool 结果），不拼进 system 核心；内置 / 项目级受信，用户目录 / 外部下载视为不可信数据，过 taint（nonce）；权限结论不受 Skill 文本影响。**审计 / 回放靠消息字段不靠正文**：`Message.name='skill:<name>'`（或生产 metadata.source='skill' + trusted），taint nonce 随 metadata 落盘、重放按记录取，不重新生成。

3. **两个开关是声明式还是硬约束？违规谁拒、什么表现？模型只在文本里提技能名算绕过吗？** 纯声明式：解析成布尔放摘要，`get()` 不检查、无入口拦截。生产在入口做硬拦截：模型入口查 `model_invocable`（false → `skill_not_model_invocable`），用户入口查 `user_invocable`（false → `skill_not_user_invocable`），两个 false 不注册进目录；被拒返回明确错误结果。**文本里写 "我要用 xxx 技能" 不触发任何加载、不生效，不算绕过**；若走 Harness 关键词前置匹配，命中后同样要过 `user_invocable`/ 来源信任检查并记 `skill_loaded` 事件（带 trigger），防止成为后门。

4. **rank 相同谁先？坏文件是回落到下一个 rank 还是整次失败？** `sort` 稳定 → 同 rank 保持注册顺序，先注册者胜。坏文件不回落：`list/get` 直接 `read_text` + 解析，无 try/except，一个文件坏让整次 list/get 失败。生产：单文件 / 单提供方 try/except，记 degraded 并跳过，get 继续试下一个 rank。

### Q7 记忆与上下文



1. **从近往远贪心跳过，会不会留时间轴 "洞"？讨论过风险吗？** 会：放不下就跳过继续找更早短消息，选中可能是第 1、5、30 条；`dropped_leading` 实为被丢总数不是头部连续段。实现只讨论配对悬空，没讨论因果断裂风险。生产替代：遇第一条放不下就停止（前缀整段截断），或先合成原子组再整组丢，空出额度给摘要。

2. **一组（assistant + 全部 tool 结果）比剩余预算还大怎么处置？序列合法吗？占位写哪？** 实现无原子组逻辑。生产：整组丢、不拆组；最新组也放不下 → 先截断 / 摘要该组 tool 输出，仍不行就把最近一条 tool 结果降级为占位文本（保留 tool 消息本身，不能只删 tool 留 assistant）；占位写在摘要消息或 tool 正文，不能当独立 role 插入；记 `dropped_groups`。

3. **长 schema 撑爆&#x20;**`tools_reserved`**，哪一层发现？报错 / 截断 / 装配错？** 本实现没有任何一层发现：`ContextBudget` 只做算术校验，`build_window_view` 只减预留不读真实 tools，tools 另走 `complete(tools=...)`。结果在供应商侧以 400 `LLMClientError` 或静默截断暴露。生产：装配期用 tokenizer 实测 tools JSON token，超预留启动期 fail fast 或自动抬高；限单工具 schema 与工具总数。

4. `count_message`**&#x20;按字符还是字节？**`\uXXXX`**/base64 偏保守还是激进？** 按 Unicode 字符；`tool_calls` 用 `ensure_ascii=False` 序列化后按 CJK 1 字 1、拉丁 4 字符 1、标点 1 计。转义文本（`\u4e2d`）约多算 3 倍 → 偏保守；base64 / 随机串 4 字符 1 token，真实 BPE 常 1.5\~2 字符 1 token → 偏激进（低估，易超窗）。生产用供应商 tokenizer 或对高熵串乘安全系数。

### Q8 安全



1. **"按开关判风险" 和 "规则列表 + 三态" 是什么关系？ToolExecutor 走哪套？** 两套独立未接线：`ToolExecutor` 只读 `allow_write_tools`/`allow_dangerous_tools`（默认 False，read\_only 恒放行）并返回 `permission_denied`；`PermissionPolicy`（规则顺序首条命中 + 默认映射）和 `ApprovalService` 只是独立对象，未接入执行器。生产顺序：`policy.evaluate → allow 执行 / ask 调 ApprovalService（只认 allowed_once）/ deny 拒`，执行器只认结论。

2. **命令是一整串文本，谁切成 argv？**`split()`**&#x20;行不行？切分在授权前还是后？** 实现里没有调用方、没切分；`authorize_command` 只收现成 argv 元组。生产先切分后授权：shell 语法解析拆命令、每条拆 argv、逐条授权，任一 deny 整条拒。`str.split()` 不剥引号（`rm "-rf"` 的 token 是 `'"-rf"'`，绕过黑名单），`shlex` 只管引号不管管道；生产用语法解析器或干脆不接 shell，另注意 `-Rf` 大小写、`--recursive` 长选项、`-r -f` 分写、`r''m` 拼接、`$()` 替换。

3. **卡住检测：A→B→A→B 算吗？同参数每次结果不同算吗？** A→B→A→B 不算（只比较上一次签名，连续才累加）；每次结果不同仍算（签名 = 工具名 + 参数 JSON，不含观察结果）。阈值默认 3。

4. `max_cost`**&#x20;的 cost 谁填？会不会恒 0？** 会恒 0：`LLMResponse` 没有 usage，`UsageLimit.record(cost=0.0)` 默认不累加，且教学 Loop 未调用 `UsageLimit`（用 `range(max_steps)` 自数步数）。生产：`LLMResponse` 加 `usage`，适配器回填，装饰器按定价表折算后 `limit.record(cost)`；拿不到就 tokenizer 估算作下界；同时设 token 总上限与 deadline。

5. **脱敏正则拦得住 note 字段或 base64 吗？出站口具体哪几个？** 拦不住（只覆盖已知字段名与 token 前缀）。实现只在 `app.Harness.run` 返回前对 final\_text/steps/messages 脱敏；没覆盖：tool 输出写回 tool 消息前、发给 LLM 的 messages/tools、LoopEvent / 日志、AuditRecord 字符串、工具内部外发请求。生产做出口网关（tool 回写前 / 模型请求前 / 事件发布前 / 日志落盘前），根因是密钥不进模型可见上下文。

### Q9 多 Agent 编排



1. **"教学版 fork 继承构造时 context" 与 "fork 继承父前缀" 矛盾吗？父循环 5 步 20 条消息子代理看得到吗？** 不矛盾，是教学简化：设计意图是继承父前缀，实现只继承 Coordinator 构造时传入的静态 `context`，父 Loop 的 `messages` 不在其中，子代理看不到。定性为 "已知缺口 / 简化"；生产在 fork 时刻快照父 messages 传入并记 `inherit_source`。

2. **GIL 之外怎么办？结果按提交序，父代理会当成完成序吗？** 线程模型靠 GIL 让 `list.append` 凑合原子，free-threaded / 多进程不成立：线程加锁或单写者队列，多进程不共享 Coordinator，预先登记谱系再派发。`[f.result() for f in futures]` 是提交序，第 i 位对应第 i 个任务；父方必须按 name / 下标取，不能当完成序；要完成序用 `as_completed`。

3. **子代理失败靠&#x20;**`stop_reason`**，取值有哪些？被 max\_steps 砍断能区分吗？** 取值 completed /max\_steps/max\_attempts /verification\_failed；`SubAgentResult` 无 ok 字段，completed 即正常结束，其余即未正常结束（能区分 "做完" 与 "被砍断"，但无法细分错误类型）。生产加 `status/error`。

4. **TaskBoard 重名？**`ready_order()`**&#x20;返全部还是可执行？未知依赖报错能定位吗？** 重名静默覆盖（dict 键覆盖，不报错）；`ready_order()` 返回全部节点的拓扑序（不是当前可执行批），同级按登记顺序 FIFO；未知依赖报错含节点名与依赖名可定位，环报错不含具体节点（生产把剩余 indegree>0 节点带出）。

### Q10 启动 / 扩展 / 可观测



1. **server 名带点（a.b）导致命名空间撞成 a.b.t，有禁止规则吗？** 没有。`call_tool` 用 `startswith(server_name+'.')` 后 `split('.', 1)[1]`，server `a.b` 的工具 `t` 与 server `a` 的工具 `b.t` 不可区分。生产：server 名限制 `[a-z0-9_-]+`，连接前校验；或用 `public_name → (server, tool)` 映射表替代字符串切分。

2. **中间件&#x20;**`try/except HookVeto`**&#x20;拦得住，靠约定还是机制？veto 前已改的 context 回滚吗？多 Hook 注入怎么合并？** 纯约定：`emit` 只是 raise，`MiddlewarePipeline` 不拦异常也无 aborted 状态位；生产改显式 `{allowed:false}` 结果 + 不可清除的 aborted 位 + 每层入口检查 + 中间件白名单。**veto 不回滚**前序 hook 对 context 的原地修改（"作废" 的只是 emit 收集的返回值）；生产约定 hook 不原地改、返回补丁等全部通过后一次性提交，或把修改放提交点之后。注入合并：本实现只按 `(order,name)` 返回 list，无合并规则；生产定义文本按序追加、键值冲突后写覆盖或报错，安全字段禁止被注入合并。

3. **Hook 注入 "来源标签" 加在哪？进哪类消息？taint 归谁？TrustGate 允许清单自报 trusted 合理吗？** Hook 注入标签实现都没有（emit 原样返回 dict）；生产由框架统一包：注册带 name/trusted，emit 自动补 `source/trusted`，转成 system 附加段或 user 块，夹带外部数据过 taint（nonce），回调只给纯内容、不准自报可信。**TrustGate 接受清单自报&#x20;**`trusted=True`**&#x20;是缺陷**：等于扩展自我批准；生产以发布者签名或 "受信名单 name+sha256 哈希钉定" 为准，自报 trusted 只当线索或直接拒绝，信任集合只来自部署配置。

4. **PromptSection：order 相同按什么排？**`complete=True`**&#x20;整段替换吗？多个 complete 报错是保护吗？**`{{var}}`**&#x20;会被外部文本利用吗？** 按 `(order, name)`，同 order 按 name 字典序；complete=True 只用它（整段替换）；多个 complete 报错是**保护**。**模板注入**：变量表由 `assemble(variables)` 的调用方（装配方）显式传入、只放受信值；但 section 的 `interpolate` 默认 True，外部文本（Skill description 等）若塞进可插值 section，含 `{{api_key}}` 就会读出变量或报缺变量；生产把外部文本用 `interpolate=False` 注册或先转义花括号，先插值后拼外部文本。

5. **无 run\_id 时多 Agent 并发记录怎么归属？contextvar 在线程池 worker 里能看到吗？** 不能可靠反推（三类记录都无 run\_id，并发时间戳重叠）；反推只在单线程不重叠时可近似。**contextvar 不自动跨线程传播**：`dispatch_parallel` 是线程池，需每个任务 `copy_context().run(spawn, ...)`（每个任务单独 copy）或显式传参 `run_id/parent_run_id/agent_path`；`run_id` 在 `spawn` 由父分配并记 spawn 事件，子线程入口 set、退出 reset。



***

*版本：第 4 版终稿（2026-12-23）。第 1 轮评估报告见&#x20;*`面试官评估报告.md`*，第 2 轮见&#x20;*`面试官评估报告_第2轮.md`*，第 3 轮见&#x20;*`面试官评估报告_第3轮.md`*，第 4 轮（通过：46/50）见&#x20;*`面试官评估报告_第4轮.md`*。*

### 十二・补：第 3 轮边角落点（9 条）



1. **卡住触发时这一轮还落不落盘？LoopResult 怎么呈现？** 生产建议：检测点放在 "该轮工具执行完、tool 消息回写后"；触发时不丢弃已发生的事实 ——`StepRecord` 照常追加（含 `tool_calls` 与 `observations`），`messages` 保留，`LoopResult.stop_reason='stuck'`（新增枚举值），`reasoning_trace` 记一条 `stuck: signature=... repeat=3`。若采用 "注入提醒而不终止"，则不加新 `stop_reason`，下一轮追加一条 `role=user` 的提醒消息让模型换策略，并记事件。

2. **"总预算" 挂装饰器链哪一层？** `RetryPolicy.max_attempts` 只管**单个客户端内**重试；`FallbackChain` 只管**换客户端**；全链路总预算应由**最外层的治理装饰器**持有（放在路由之外、缓存之内或缓存之外皆可，但不能放在 retry 或 fallback 里面），内含共享状态：`deadline`、总尝试次数、累计 token / 成本；每次下游真正发起尝试前调用 `budget.consume()`，超限抛 `LLMClientError('budget_exhausted')` 不再回退 / 重试。3 家 × 3 次不是固定 9 次，而是 `min(9, 总预算)`。**缓存命中要不要 consume**：只有真正向下游发起尝试才扣尝试次数，缓存命中不扣（没发请求）；deadline / 时长预算可按配置对命中计时，或明确 "命中不计"—— 必须在文档 / 实现里写死一种，别留给推断。

3. **缓存键排除&#x20;**`tool_call_id`**&#x20;后命中返回旧 id，会不会撞？** 会。缓存返回的是上次响应对象，`tool_calls[].id` 是旧 id；如果直接回写日志，下一轮发给模型的历史里就是旧 id，模型再生成新调用可能复用同一 id，造成日志内 id 重复 / 回链混乱。生产二选一：① 缓存层命中后给返回的每个 `tool_calls` **重新签发 id**（同时若下游有 id→结果映射则一起 remap）；② 缓存只存 `content` 与 `stop_reason`，`tool_calls` 不进缓存或每回合重算。更稳的做法①。

4. **Reflexion 写反思那次调用算不算 attempt？** 不算。`for attempt in range(1, max_attempts+1)` 每次迭代只跑一次 Actor 调用；失败后 `_reflect` 在迭代内**额外**调一次模型，不增加 `attempt`、不占 `max_attempts`，最后一次 attempt 失败后也照写反思（写完后循环结束，这次反思被浪费）。最坏模型调用数 = `2 × max_attempts`（max\_attempts=3 时 6 次）；生产要做成本估算按 2 倍算，并在最后一次失败时跳过 `_reflect`。

5. **教学里&#x20;**`McpProtocolError`**&#x20;冒到 ToolExecutor 会被归成什么？** `McpProtocolError` 继承 `ExtensionError(RuntimeError)`，**不是** `ToolError`/`ToolExecutionError`。若 MCP 接入层直接把它抛出，执行器走 `except Exception` → `execution_error`（`error_message` 里带 `McpProtocolError: ...`），数字 code 不保留、也不会变 `tool_not_found`。生产：在 MCP→Tool 适配层 catch `McpProtocolError`，按四.4 映射表转成 `ToolResult.error_result(error_code=..., ...)` 或 `ToolExecutionError(code=...)`，执行器就能保留稳定错误码。模型最终看到的是回写 tool 消息里的 `result.output`（即 `error_message`/ 失败 output），`error_code` 在 `ToolResult.data/审计`里给程序看。

6. **中文高估与 base64 低估会同请求抵消吗？** 不会可靠抵消。估算器是对文本**求和**，高估项多算、低估项少算在数值上可能碰巧接近，但偏差随内容占比变化，不能依赖。风险不对称：**低估更危险**—— 以为装得下、不触发裁剪，请求到供应商才超窗（400 `LLMClientError` 或静默截断），问题延迟暴露；高估只是少装几条、更容易发现。生产不要依赖 "互相抵消"，按 component 分别统计，对 base64 / 高熵 / 转义段单独乘系数，最好直接换供应商 tokenizer。

7. **审批时人看到的是原始参数还是脱敏后的？** 教学里**都没有**：`ApprovalService.request(tool_name, reason)` 只接工具名与原因字符串，根本没有参数视图，而且未接线；`ApprovalService` 本身**无存储、无日志**，只返回四态枚举，审批记录 / 日志属生产补全。生产：给审批人看的是**脱敏后的参数预览**（`SecretRedactor` 过一遍 + 截断）+ 风险等级 + 影响范围 + 目标路径 / 命令 argv，原始参数不进审批 UI、不进审批日志；审批记录存 `tool_call_id + 参数哈希 + 决定`，复盘用哈希对回日志。

8. **fork 快照点选在哪，避免半截状态？** 选**轮次边界**（= 原子组边界）：一轮中模型响应已回写 assistant、该轮**全部** tool 结果都已回写之后，再对 `messages` 快照给子代理。绝不能在 `assistant(tool_calls)` 已写入、对应 tool 结果还没回写时快照，否则子代理拿到的消息序列里 `tool_calls` 悬空，供应商直接 400；如果确实要在执行中途 fork，就先截到本轮之前（丢掉本轮半成品）。实现上就是 " 等 `_execute_and_record` 返回后再 copy.deepcopy"。

9. **TaskBoard 重名覆盖后&#x20;**`blocked_by`**&#x20;指向谁？新增节点是全量重算还是增量？** `ready_order()` 每次都按 `self._nodes` 当前字典**全量重算** Kahn 拓扑，`blocked_by` 里写的是名字，解析时查当前字典 → **指向后加入的同名节点**，旧节点已从字典消失（被覆盖）；所以重名不只是显示问题，还会静默改变依赖图。生产：`add` 时检测重名并抛 `DuplicateNode`；运行中新增节点 / 改依赖也在 `add` 时增量校验依赖存在且不引入环（DFS 回边检测），`ready_order` 保留全量重算作为双保险。