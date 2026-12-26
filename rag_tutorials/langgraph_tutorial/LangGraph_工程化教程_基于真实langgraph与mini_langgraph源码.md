# 前言

## 为什么是 LangGraph

这本教程面向准备 **Agent 算法工程师**与 **Agent 产品经理**岗位求职的工程师，目标是把 LangGraph 讲到机制级：状态通道如何聚合、超步（superstep）如何调度、检查点（checkpoint）如何落盘与回放、中断（interrupt）如何挂起与恢复、条件边与 `Send` 如何扇出与汇总。它不是一份按方法签名罗列参数的 API 手册——面试中真正拉开差距的问题，从来不是“`add_node` 接收哪些参数”，而是“两个并行节点同时写同一个普通字段会发生什么”“为什么恢复任务必须绑定同一个 `thread_id`”“图编排相比手写管道在检查点、中断恢复、并行归并上多解决了什么”。本书所有结论都落到字段名、默认值、异常类型与失败路径上。

选择 **langgraph 1.3.6** 作为基线，是因为本教程采用“真实源码 + 零依赖教学内核”的双轨对照：一侧是只读安装的真实 `langgraph` 1.3.6 源码，另一侧是工程内 `mini_langgraph` 教学内核（11 个 Python 文件，约 2200 行，不依赖任何第三方库）。读者先在 mini 侧看清最小可运行的引擎骨架，再回到真实源码定位同名对象、同名字段与同构分支；两侧行为一致的部分直接对照快照，已知差异则在正文与附录中明确标注边界，不混用、不脑补。

LangGraph 之所以成为求职与工程落地的高频考点，是因为它把 Agent 编排里最容易失控的三件事——**显式状态、可恢复执行、可控并发**——抽象成了可组合的图原语。本书不追求覆盖 1.3.6 版本的全部边角 API，而是围绕求职最常被追问的主线展开：状态 schema 与 reducer、节点与边、超步 BSP 调度、`Command` 与 `Send`、子图、检查点与时间回溯、人工审批中断、跨线程 Store、流式输出、ReAct 与多智能体拓扑，以及 RAG 场景下的条件路由、检索门控、 grounding 校验与综合案例。

读者前置基础假设：具备 Python 基础语法与类型注解概念，写过函数与字典，了解异步的基本含义即可；不需要预先读过 LangGraph 文档，也不需要有分布式系统背景。书中出现的新概念先在术语卡给出定义，再在源码讲解中落到字段与行为。本书不讲解大模型预训练、提示词工程总论与某个厂商的云服务部署，也不替代 LangChain 生态的完整 API 参考；涉及外部模型与在线服务的部分，均以离线脚本化模型替代，保证教学环境自洽。

## 本书结构

全书由前言、第零篇前置课、六篇共 31 章正文与附录 A–E 组成。

- **第零篇 前置课**（4 节）：仓库地图、Python 类型与 reducer/异步基础、为什么复杂 RAG 必须上图、一张最小 RAG 图的走查。没有这部分铺垫，正文中的类型标注、通道聚合与超步语义会缺乏抓手。
- **六篇 31 章**：第 1–10 章讲运行时内核（状态、节点边、超步、控制流、子图、持久化、回溯、中断、Store、流式）；第 11–16 章讲 RAG 图模式（最小 RAG、条件路由、查询改写、检索门控、grounding、多源路由）；第 17–21 章讲 Agent 拓扑（ReAct、Supervisor、Map-Reduce、反思、Plan-Execute）；第 22–27 章讲工程化（外部节点与重试、配置与递归上限、可观测、评测回归、部署形态、性能成本）；第 28–30 章是综合案例与运行时对照；第 31 章做求职串讲与故障复盘，复用综合案例与故障复盘 demo。
- **附录 A–E**：环境与版本锁定、mini API 速查、demo 与章节对照表、错误异常速查、术语表与延伸阅读。

每一章采用固定的**五段式**：本章目标与前置、术语卡、真实源码逐段讲解、动手验证、自测题与答案。五段各司其职：目标与前置给出本章要回答的问题与需要先具备的概念；术语卡集中定义本章出现的通道、控制流、持久化等词汇；源码逐段讲解对照真实侧与 mini 侧实现，说明关键变量、默认分支、失败路径与设计取舍；动手验证用离线 demo 与确定性快照核对实测行为；自测题以字段名、默认值、异常类型与数字作答。读者可以把每一章当成一次“从问题到失败路径再到修复”的面试复盘。

本书与同系列的 Haystack 教程、LlamaIndex 教程构成并列关系：Haystack 对应固定连线的 DAG 批量流水线，LlamaIndex Workflows 对应事件驱动的 step 队列，LangGraph 则是显式状态 + 图编排。第 30 章的 demo 给出三者与 DeepAgents、Dify 的静态能力矩阵对照（不导入这些库），用于求职时回答“为什么选 LangGraph 而不是别的框架”。

## 双轨读法：真实源码与 mini_langgraph

教程里反复出现“**真实侧**”和“**mini 侧**”两个词，口径如下：

| 侧 | 指代 | 用途 | 边界 |
| --- | --- | --- | --- |
| 真实侧 | 安装在 `.venv` 中的 `langgraph` 1.3.6 及其依赖，只读源码位于 `_refs/langgraph/site_packages/langgraph` | 核对真实 API、字段、异常文案与调度行为 | 离线环境不调用远程模型，不触发 LangSmith 上报 |
| mini 侧 | 工程内 `mini_langgraph` 教学内核，零第三方依赖 | 用最小代码看清引擎骨架、通道聚合、检查点与中断上下文 | 不追求 100% 复刻，已知差异见下表与第 29 章 |
| 降级 | 为离线教学对真实行为做的简化或替代实现 | 例如脚本化模型、BM25-lite 检索、内存 Store | 降级处均在正文与快照中注明，不冒充真实行为 |

mini 与真实的分工原则是：**内核语义对齐、工程厚度裁剪**。通道类型、reducer 折叠、`Command`/`Send` 控制流、检查点读写、中断挂起与恢复、流式模式、工具节点与 ReAct 循环这些主线行为在两侧快照中逐项比对一致；以下差异是已实测并在正文标注的边界，不属于 bug：mini 的 checkpoint/task id 为可读序号（`ckpt-0001`、`task-NNN`），真实侧为 uuid6/uuid；子图不共享父图 checkpointer、不写 namespace；mini 的 Topic 为累积简化版；mini `ainvoke` 用 `asyncio.to_thread` 包裹；mini 不支持 `stream_mode="messages"`；mini 与真实消息类不互通，不能跨侧共用 `add_messages`。详细差异清单以第 29 章故障复盘与附录 D 为准。

建议的双轨读法是“先 mini 后真实”：先在 mini 侧读最小实现，看清一个类有哪些字段、一个分支在什么条件下触发；再回到真实源码定位同名对象，对照工程化处理（容错、序列化、异步、远程执行）补全厚度。两侧行为一致的结论以快照为准，快照里出现的异常都是有意演示的失败路径，不是内核 bug。

## 环境与离线复现

全部案例离线可复现，不依赖任何在线大模型或外部服务。工程根目录下的 `.venv` 是锁定版本的 Python 虚拟环境：批量跑案例用 `demos/run_all.py --check` 与快照比对，单案例用 `--only <stem>`，单元测试用 `python -m unittest discover -s tests -t .`；完整命令清单与参数口径见附录 A。32 份快照全部通过，单元测试 233 条通过、1 条 skip。

运行时强制关闭追踪上报：`LANGCHAIN_TRACING_V2=false`、`LANGSMITH_TRACING=false`、`LANGCHAIN_API_KEY=""`。这样做既是离线复现的需要，也是避免断网时打印 LangSmith Forbidden 噪声；教程不保存任何 trace URL。

快照可复现的另一层保障是输出归一化：uuid、32 位 hex、ISO 时间戳、绝对路径在落盘前分别替换为 `<UUID>`、`<HEX32>`、`<TS>`、`<ROOT>`/`<WORK>` 占位符，因此 32 份快照在任何机器、任何时刻逐字节一致。测试侧 233 条单元测试覆盖通道、消息、控制流、图内核、超步流式、检查点历史、中断重试、Store 运行时与预置组件错误；其中 1 条 skip 为 mini 单节点多 interrupt 的 resume 下标对齐受限（已知限制，详见第 8 章与 `docs/mini_deltas.md`），不影响主线行为判定。

案例语料为**虚构**的成本工程文本 `COST_CORPUS`，共 6 篇，对应 6 个 doc key：`d_harness`（线束）、`d_alum`（材料）、`d_bom`（BOM）、`d_quote`（报价）、`d_pred`（预测）、`d_logi`（物流）。检索采用确定性的 BM25-lite（中文按字符二元组切词）与哈希袋词向量，不接入真实企业数据；所有金额、比例、料号均为教学虚构。这与成本工程场景的保密要求一致：教学工程内不出现真实车型、真实供应商与真实成本数据。

## 版本锁定与术语约定

本教程所有 API 行为以锁定版本为准，不随上游小版本漂移：

| 组件 | 锁定版本 | 说明 |
| --- | --- | --- |
| Python | 3.13.16 | 教学运行解释器 |
| langgraph | 1.3.6 | 真实侧基线 |
| langchain-core | 1.9.6 | 消息协议与 RunnableConfig |
| langgraph-checkpoint | 4.4.2 | 检查点持久化 |
| langgraph-prebuilt | 1.2.0 | ToolNode / create_react_agent |
| langgraph-sdk | 0.4.17 | 远程部署与客户端类型 |
| pydantic | 2.14.4 | 状态 schema 与校验 |
| python-docx | 1.2.0 | 讲义 docx 构建 |

锁定版本的原因有两点：一是源码行号、异常文案与字段名必须与 `_refs` 中的只读源码一一对应，版本漂移会让 include 区间与快照文案失效；二是求职复盘需要稳定的事实基准，避免“某版本如此、另一版本已改”的歧义。升级版本时应先更新 `_refs` 源码、`source_lines.txt` 索引与全部快照，再同步正文。

另需区分复核环境：当前 VM 镜像复核环境安装的是 langgraph 1.2.14（langchain-core 1.6.9、langgraph-checkpoint 4.2.0、langgraph-prebuilt 1.1.0），与锁定的 1.3.6 基线只在真实侧快照上存在版本类差异（版本号打印、store 非 dict 入参、debug 事件类型等，逐条见 `docs/mini_deltas.md`）；mini 侧行为与快照口径不受影响，真实侧源码行号、字段与异常文案一律以 `_refs` 中 1.3.6 只读副本为准，不在 VM 复核环境对失败快照执行 `--update`。

术语约定：**真实侧**指上述锁定版本的真实 `langgraph` 包；**mini 侧**指 `mini_langgraph`；**降级**指离线教学对真实组件的替代实现（脚本化模型、BM25-lite、内存存储等）。正文里的“超步”对应 superstep，“通道”对应 channel，“检查点”对应 checkpoint，“线程”对应 thread（由 `thread_id` 标识的一次会话上下文），完整中英对照见附录 E。

## 学习路径与求职映射

三条路径按可用时间选择，不要求一次读完：

| 路径 | 周期 | 读法 | 目标 |
| --- | --- | --- | --- |
| 7 天速通 | 每天 2–3 章 | 只读第 1–10 章内核主线 + 第 11、17、18 章模式，跑通前置课与对应 demo | 能讲清图引擎骨架与主流 Agent 拓扑，应对一面 |
| 4 周系统 | 每周 7–8 章 | 五段式逐章精读，每章对照源码 include 与快照，完成自测题 | 字段级契约、失败路径与设计取舍都能讲清，应对技术面 |
| 面试前 2 天 | 1 天内核 + 1 天案例 | 第零篇 + 第 3、4、6、7、8 章 + 第 28、29、31 章 | 复盘高频考点与故障案例，查漏补缺 |

章节与面试考察点的对应关系如下表，后续各章会在“本章目标与前置”中再次列出本章专属考点：

| 章节段 | 核心主题 | 典型面试追问 |
| --- | --- | --- |
| 第 1–3 章 | 状态 schema、通道、reducer、超步调度 | 普通字段同超步写两次报什么错？reducer 如何折叠？并行节点何时能读到彼此写入？ |
| 第 4–5 章 | Command、Send、子图 | Send 为什么只能从条件边返回？子图如何复用状态与上下文？ |
| 第 6–8 章 | 检查点、时间回溯、中断恢复 | 为什么 resume 必须挂 checkpointer 且绑定同一 thread_id？如何回到历史检查点重放？ |
| 第 9–10 章 | Store、流式模式 | 跨线程长期记忆存在哪里？各 stream_mode 分别产出什么？ |
| 第 11–16 章 | RAG 图模式 | 检索为空如何兜底？何时需要查询改写？grounding 校验失败如何修订？ |
| 第 17–21 章 | ReAct、多智能体、反思、计划执行 | Supervisor 如何调度下属？Map-Reduce 如何扇出汇总？反思循环何时停止？ |
| 第 22–27 章 | 工程化 | 超时与重试如何配置？评测集如何做回归？并行检索与缓存如何影响成本？ |
| 第 28–31 章 | 综合案例、故障复盘、运行时对照 | 并行写冲突、不收敛循环、检查点膨胀、无 checkpointer 恢复失败分别如何定位与修复？ |

阅读建议：先跑通前置课两个 demo，建立“图 = 状态通道 + 节点函数 + 边 + 调度器”的直觉；再按章节顺序推进，每章先读术语卡建立词汇，再看源码 include，最后对照快照验证输出。源码阅读顺序在第 0.1 节给出，附录 B 提供 mini API 的速查，附录 D 收录常见异常的实测文案与修复方式，便于面试前快速翻阅。

岗位视角上，算法工程师侧重通道聚合、超步并发、检查点恢复与失败路径的字段级契约；Agent 产品经理侧重要理解图原语能支撑哪些编排形态（路由、扇出汇总、审批、多轮记忆）、各模式的适用边界与工程代价，能把业务流程映射成节点与边。两条线在同一套章节里交汇：前者深入源码与异常，后者关注拓扑、状态与可观测性，附录术语表与对照表可按岗位需要取舍阅读。

# 第零篇 前置课

前置课解决三个问题：源码目录怎么读、Python 类型与 reducer/异步基础够不够用、为什么复杂 RAG 必须上图。读完本节应能在真实源码中定位任何一个被引用的类与函数，并能独立跑通 `prelude_01`、`prelude_02` 两个前置 demo。前置课不展开 API 细节，只为正文建立词汇、目录地图与最小可运行直觉；正文中出现的每个对象，都可以在第 0.1 节的对照表中找到真实侧与 mini 侧的位置。

## 0.1 仓库结构与地图

### 真实 1.3.6 包结构地图

真实 `langgraph` 1.3.6 的只读源码位于 `_refs/langgraph/site_packages/langgraph`，按职责可以分成图定义、运行时引擎、通道、持久化、长期记忆、预置组件与类型/配置/异常七组。读源码前先建立全局地图，下表给出每个目录的职责、关键文件与源码规模；规模与类名来自 `_work/source_lines.txt` 的实测行号索引，正文引用类名时可按此回查：

| 目录 / 文件 | 职责 | 关键文件与类 |
| --- | --- | --- |
| `graph/` | 图的声明式定义、schema 校验、节点与边注册、编译 | `state.py`（`StateGraph` L135–1414、`compile` L1181–1414、`CompiledStateGraph` L1417–1746）、`_branch.py`（`BranchSpec` 条件边）、`message.py`（`add_messages` / `MessagesState`） |
| `pregel/` | Pregel 运行时引擎：超步算法、任务派发、事件循环、检查点读写、流式事件 | `main.py`（`Pregel` L476–4337，共 4638 行）、`_algo.py`（BSP 超步算法，1475 行）、`_loop.py`（事件循环，2272 行）、`_executor.py`、`_task_status.py`、`_write.py`、`_read.py` |
| `channels/` | 状态通道与 reducer 聚合 | `base.py`（`BaseChannel`）、`last_value.py`（`LastValue`）、`binop.py`（`BinaryOperatorAggregate`）、`topic.py`（`Topic`）、`any_value.py`、`ephemeral_value.py` |
| `checkpoint/` | 检查点持久化、元数据与序列化 | `base/`（抽象基类与元数据，915 行）、`memory/`（`InMemorySaver`，966 行）、`serde/`（序列化） |
| `store/` | 跨线程长期记忆 | `base/`（1404 行）、`memory/`（`InMemoryStore`，601 行） |
| `prebuilt/` | 预置工具节点与 Agent 图 | `tool_node.py`（`ToolNode`，2102 行）、`chat_agent_executor.py`（`create_react_agent` / `tools_condition`，1016 行） |
| `types.py` | 控制流与快照类型（1171 行） | `Send`、`Command`、`Interrupt`、`interrupt()`、`StateSnapshot`、`PregelTask`、`RetryPolicy` |
| `config.py` | 运行期上下文（175 行） | `get_config`、`get_store`、`get_stream_writer` |
| `errors.py` | 异常族（301 行） | `GraphRecursionError`、`InvalidUpdateError`、`GraphInterrupt`、`EmptyInputError`、`NodeTimeoutError`、`ParentCommand` 等 |

看 `graph/` 时先明白它只负责“画图”：节点、边、条件边、状态 schema 的校验与编译；真正的执行发生在 `pregel/`。看 `pregel/` 时先抓主线：`_algo.py` 决定一个超步里哪些任务就绪、写入如何归并，`_loop.py` 驱动超步之间的循环与挂起恢复，`main.py` 的 `Pregel` 把通道、任务、检查点、流式与子图拼在一起。其余文件按职责分工：`_executor.py` 负责任务的并发执行与结果回收，`_task_status.py` 记录任务的开始、完成、错误与中断状态，`_write.py` 处理通道写入与版本更新，`_read.py` 处理任务对通道的读取视图，`_checkpoint.py`、`_retry.py`、`_runner.py` 分别负责检查点交接、重试策略与任务运行封装。初读不必逐个深入，先沿 `main → _loop → _algo` 主干看清超步如何推进，再按需进入这些辅助文件。

### 其余目录与工程边界

除上表七组外，真实包顶层还有若干按需引用的目录与文件：`managed/` 存放由框架注入的托管值（managed value），`func/` 提供函数式 API 封装，`stream/` 定义流式协议与事件类型，`utils/` 为通用工具，`_internal/` 为内部实现，`callbacks.py`、`runtime.py`、`constants.py`、`typing.py`、`warnings.py` 分别承载回调、运行期信息、常量、类型辅助与弃用告警。前置课只要求认识它们的存在，正文用到时再回到对应文件。

持久化与记忆两组在真实侧都遵循“抽象基类 + 内存实现”的分层：`checkpoint/base/` 定义 `BaseCheckpointSaver` 抽象，约定 `put`、`put_writes`、`get_tuple`、`list` 等方法，`checkpoint/memory/` 是其内存实现，另有 SQLite/Postgres 等后端在独立包中提供；`store/base/` 定义 `BaseStore` 接口，`store/memory/` 是内存实现。`prebuilt/` 目录内除 `tool_node.py` 与 `chat_agent_executor.py` 外，`tool_validator.py`、`_tool_call_stream.py`、`_tool_call_transformer.py` 等为内部辅助文件，负责工具参数校验与工具调用流式转换。

mini 侧各模块的符号规模与真实侧一一对应：`errors.py` 7 个异常类，`types.py` 8 个公开类型，`channels.py` 6 个通道类与 `MISSING` 哨兵，`messages.py` 6 个消息类与合账 reducer，`graph.py` 提供 `StateGraph` 与 `CompiledStateGraph`，`checkpointer.py` 2 个符号，`store.py` 2 个符号，`prebuilt.py` 3 个组件，`tools.py` 4 个工具符号，`config.py` 4 个上下文符号。正文里的源码引用通过 include 指令注入：真实侧路径形如 `site_packages/langgraph/graph/state.py`，mini 侧形如 `mini_langgraph/channels.py`；行号均来自 `source_lines.txt` 实测索引，每个区间不超过 70 行，读源码时先查索引再按区间展开，避免在数千行文件里盲翻。

### mini_langgraph 与真实文件对照表

教学内核 `mini_langgraph` 共 11 个 Python 文件（包入口 `__init__.py` 加 10 个功能模块，合计约 2183 行，零第三方依赖），与真实包的对照关系如下；这条对照贯穿全书，正文出现“真实侧对应”时按此表回查：

| mini 文件 | 真实侧对应 | 职责与关键符号 |
| --- | --- | --- |
| `errors.py` | `langgraph/errors.py` | 同名同族异常，统一可被 `LangGraphError` 捕获 |
| `types.py` | `langgraph/types.py` | `Send` / `Command` / `Interrupt` / `interrupt()` / `StateSnapshot` / `PregelTask` / `RetryPolicy` |
| `channels.py` | `langgraph/channels/*` | `LastValue` / `BinaryOperatorAggregate` / `Topic` / `EphemeralValue` / `AnyValue` |
| `messages.py` | `langchain_core.messages` + `langgraph/graph/message.py` | 消息对象与 `add_messages` 合账 reducer |
| `graph.py` | `langgraph/graph/state.py` + `langgraph/pregel/*` | 图定义、超步调度、检查点、中断、流式 |
| `checkpointer.py` | `langgraph/checkpoint/memory/__init__.py` | `InMemorySaver` / `CheckpointTuple` |
| `store.py` | `langgraph/store/memory/__init__.py` | `InMemoryStore` / `SearchItem` |
| `prebuilt.py` | `langgraph/prebuilt/*` | `ToolNode` / `tools_condition` / `create_react_agent` |
| `tools.py` | `langchain_core.tools` 子集 | `Tool` / `@tool` / OpenAI schema 生成 |
| `config.py` | `langgraph/config.py` | `get_stream_writer` / `get_config` / `get_store` / `Runtime` |
| `__init__.py` | 包入口 | 收拢导出与 `__version__` |

mini 的取舍是“内核语义对齐、工程厚度裁剪”：真实侧成百上千行的容错、序列化、远程执行与异步并发，在 mini 里用最小实现替代；通道聚合、控制流、检查点读写、中断挂起恢复、流式主线行为则与真实逐项对照。mini 内部也分三层：`channels.py`/`messages.py` 管状态聚合，`types.py`/`config.py` 管控制流与上下文，`graph.py` 管超步调度、检查点与流式；`checkpointer.py`、`store.py`、`prebuilt.py`、`tools.py` 是在这套内核上拼出的持久化、记忆与预置组件。读 mini 源码可以先从 `graph.py` 的调度主干入手，再向下看通道与类型。

### 只读参考、行号索引与读源码顺序

`_refs/langgraph/site_packages/langgraph` 是只读参考，不允许在其中修改；需要核对行为时以该目录源码为准。`_work/source_lines.txt` 记录了每个类、函数在 1.3.6 源码中的起止行号，定位时先查索引再 `nl -ba` 读区间，不要在大文件里盲翻。版本信息由 `demos/_support.py` 探测真实侧元数据，`prelude_02` 快照第 1 节打印了锁定版本与模块清单，逐字如下：

```
== 1. 版本与模块地图 ==
- mini_langgraph.__version__: 0.1.0
- mini modules: ['errors', 'types', 'channels', 'messages', 'graph', 'checkpointer', 'store', 'prebuilt', 'tools', 'config']
- real langgraph: 1.3.6
- real langchain-core: 1.9.6
- real modules: ['langgraph.graph', 'langgraph.pregel', 'langgraph.channels', 'langgraph.checkpoint', 'langgraph.store', 'langgraph.prebuilt', 'langgraph.types', 'langgraph.config']
- real checkpoint: 4.4.2
- real prebuilt: 1.2.0
```

`source_lines.txt` 按真实包目录分节，记录每个类与函数的起止行号；正文源码 include 的区间都从该索引取值，后续核对行号是否漂移时也以它为准。建议的源码阅读顺序与直觉一致，每一步带着明确问题进入：

1. `types.py`：控制流与快照对象长什么样，`Command`/`Send`/`Interrupt` 各带哪些字段；
2. `channels/`：普通字段与 reducer 字段分别装配成什么通道，多写入如何聚合；
3. `graph/state.py`：schema 如何被解析成通道表，`StateGraph` 如何注册节点与边，`compile` 做了哪些校验；
4. `pregel/_algo.py`：一个超步内就绪任务如何确定，通道写入如何按序折叠；
5. `pregel/_loop.py`：超步之间如何推进，挂起与恢复在循环里如何交接；
6. `pregel/main.py`：`Pregel` 主体如何把通道、任务、检查点、流式与子图装配起来；
7. `prebuilt/`：预置组件如何在上述原语之上拼出 ToolNode 与 ReAct 循环。

`prelude_02` 快照的四个小节正好对应本节地图：第 1 节打印两侧版本与模块清单，核对地图与实际安装一致；第 2 节演示 `LastValue` 同超步并发写冲突，对应 `channels/last_value.py`；第 3 节演示 `operator.add` 字段并行折叠，对应 `channels/binop.py`；第 4 节演示 `add_messages` 消息合账，对应 `graph/message.py`。读源码时可以按小节反查：先看快照里的现象，再到对照表定位 mini 文件与真实文件，最后沿 0.1 节给出的阅读顺序进入引擎。对应 demo 是 `demos/prelude_02_repo_map_state_reducer.py`，快照 `outputs/expected/prelude_02_repo_map_state_reducer.txt`；运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --only prelude_02
```

## 0.2 Python 类型、Reducer、异步基础

### TypedDict 与 Annotated 声明

LangGraph 的状态 schema 是一个 `TypedDict`。需要先纠正一个常见误解：`TypedDict` 在运行时并不做字段校验，它只是一组类型注解；图引擎读取的是注解本身，而不是运行时的类型检查。普通字段（`x: int`）在编译时映射为 `LastValue` 通道；带 reducer 的字段写成 `Annotated[list, operator.add]`，第二个参数即聚合函数。真实侧在 `graph/state.py` 里通过 `get_type_hints(schema, include_extras=True)` 读取字段注解——`include_extras=True` 是关键：默认的 `get_type_hints` 会剥离 `Annotated` 包装，只有带上这个参数，reducer 才能被读出来并装配成 `BinaryOperatorAggregate` 通道。

**`site_packages/langgraph/graph/state.py · 第 1832–1852 行`（真实源码）**

```python
def _get_channels(
    schema: type[dict],
) -> tuple[dict[str, BaseChannel], dict[str, ManagedValueSpec], dict[str, Any]]:
    if not hasattr(schema, "__annotations__"):
        return (
            {ROOT: _get_channel(ROOT, schema, allow_managed=False)},
            {},
            {},
        )

    type_hints = get_type_hints(schema, include_extras=True)
    all_keys = {
        name: _get_channel(name, typ)
        for name, typ in type_hints.items()
        if name != "__slots__"
    }
    return (
        {k: v for k, v in all_keys.items() if isinstance(v, BaseChannel)},
        {k: v for k, v in all_keys.items() if is_managed_value(v)},
        type_hints,
    )
```

上面这段是真实侧 `_get_channels` 的核心：先判断 schema 是否带 `__annotations__`，再用 `get_type_hints(..., include_extras=True)` 拿到类型与 `Annotated` 元数据，逐个经 `_get_channel` 判定通道类型，最后按是否为 `BaseChannel`、是否为托管值分桶。失败路径上，如果 schema 根本不是 dict-like 类型，只会得到一个根通道；字段注解缺 reducer 时，普通字段就按单写保护的 `LastValue` 处理。理解这段后，再看 mini 侧 `channels_from_schema` 做的是同一件事的简化版：遍历注解，普通字段给 `LastValue`，带 reducer 字段给 `BinaryOperatorAggregate`。字段声明与装配通道的对照关系如下，这张表是第 1 章状态 schema 的基础：

| 字段声明 | 装配通道 | 写入行为 |
| --- | --- | --- |
| `x: int` | `LastValue` | 同一超步只收一个写入，后写覆盖；多写抛 `InvalidUpdateError` |
| `tags: Annotated[list, operator.add]` | `BinaryOperatorAggregate` | 首值直取，后续按 `operator.add` 折叠 |
| `notes: Annotated[list, lambda a, b: a + b]` | `BinaryOperatorAggregate` | 自定义 reducer 折叠，语义同上 |
| `messages: Annotated[list, add_messages]` | `BinaryOperatorAggregate` | 按消息 `id` 合账：替换、删除、追加 |

还要注意：`TypedDict` 字段本身不携带默认值，节点首次运行时读到的字段来自 `invoke`/`stream` 的初始输入；图引擎不替你补全缺失字段，读取未写入且无初始值的通道会触发 `EmptyChannelError`。真实侧 state schema 也可以结合 pydantic 做输入输出校验，但通道聚合的依据始终是 `Annotated` 注解里的 reducer。

### reducer 二元函数、首值语义与可变对象陷阱

reducer 是一个二元函数 `reducer(left, right)`，返回聚合后的值。`BinaryOperatorAggregate` 通道的首值语义要特别注意：**首次写入直接取新值，不对空值调用 reducer**——也就是说 reducer 不会被传 `None` 或空列表。mini 侧实现如下：

**`mini_langgraph/channels.py · 第 62–98 行`（mini 内核）**

```python
class LastValue(BaseChannel):
    """每个超步最多一次写入；同一超步两个节点都写同一 key 会抛 InvalidUpdateError（真实文案一致）。"""

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        if len(values) > 1:
            raise InvalidUpdateError(
                f"At key '{self.key}': Can receive only one value per step. "
                "Use an Annotated key to handle multiple values."
            )
        self.value = values[-1]
        self.version += 1
        return True


class BinaryOperatorAggregate(BaseChannel):
    """带 reducer 的通道：``value = reducer(value, new)``；首次写入直接取新值（不对空值调用 reducer）。"""

    def __init__(self, typ: Any = None, operator: Callable[[Any, Any], Any] | None = None):
        super().__init__(typ)
        self.operator = operator
        if operator is None:
            raise ValueError("BinaryOperatorAggregate requires an operator (reducer).")

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        cur = self.value
        for v in values:
            if cur is MISSING:
                cur = v
            else:
                cur = self.operator(cur, v)
        self.value = cur
        self.version += 1
        return True
```

这段代码同时给出两种通道的对照：`LastValue.update` 在同一超步收到多于一个写入时直接抛 `InvalidUpdateError`；`BinaryOperatorAggregate.update` 遍历本超步所有写入，首值直接落位，后续每个值都走 `operator(cur, new)` 折叠。可变对象是常见陷阱：如果 reducer 内部修改了 `left` 再返回 `left`，而旧状态又被检查点或其他节点持有，就可能出现“一个节点的改动悄悄污染了另一个节点读到的快照”；例如 reducer 写成 `left.append(right); return left`，后续节点读到的列表就带上了前一次未预期的追加。reducer 应当返回新对象，或在文档中明确说明原地修改的边界。选型上，列表累积用 `operator.add`，集合合并用 `operator.or_`，字段级深合并或消息合账需要自定义 reducer；判断 reducer 是否正确，要看它在“首值直取、后续折叠、重复写入”三种情况下产出的结果是否符合预期，而不是只测一次两节点并行的 happy path。

`operator.add` 对列表、字符串做拼接，对数字做加法；`add_messages` 是消息专用 reducer。`add_messages` 有两种用法：直接 `add_messages(left, right)` 合并，或无参调用返回一个 reducer 闭包，供 `Annotated[list, add_messages]` 使用。合账规则与真实一致：按 `id` 合账，同 id 的新消息替换旧消息，`RemoveMessage` 按 id 删除，列表按顺序追加，dict 按 role 转成消息对象。`prelude_02` 快照第 3、4 节给出并行写折叠与消息合账的实测结果，两侧一致：

```
== 3. reducer 字段并行写：operator.add 折叠 ==
- mini: {'ticket_id': 'T-2026-001', 'tags': ['线束', '铜价'], 'notes': ['A: 核价', 'B: 调价条款']}
- real: {'ticket_id': 'T-2026-001', 'tags': ['线束', '铜价'], 'notes': ['A: 核价', 'B: 调价条款']}
- same: True

== 4. add_messages：消息合账 reducer ==
- mini: {'turn1_types': ['human', 'ai'], 'turn2_types': ['human', 'ai', 'human', 'ai'], 'turn2_last': '已收到：铝件呢'}
- real: {'turn1_types': ['human', 'ai'], 'turn2_types': ['human', 'ai', 'human', 'ai'], 'turn2_last': '已收到：铝件呢'}
- same: True
```

注意第 3 节里 `ticket_id` 是普通 `LastValue` 字段，只由节点 A 写入一次，因此不冲突；`tags`、`notes` 是 reducer 字段，两个节点并行写入后按序折叠。同一份快照第 2 节演示反例：普通 `LastValue` 字段在同一超步被两个节点各写一次，两侧抛同一条文案：

```
== 2. 同一超步两个节点写同一 LastValue 字段 → 冲突 ==
- mini: InvalidUpdateError: At key 'x': Can receive only one value per step. Use an Annotated key to handle multiple values.
- real: InvalidUpdateError: At key 'x': Can receive only one value per step. Use an Annotated key to handle multiple values.
```

### ContextVar、线程池与 asyncio 基础

图引擎在任务执行期间需要拿到当前 config、store 与流式 writer。真实侧通过 `RunnableConfig` 与上下文注入；mini 侧用 `contextvars.ContextVar` 在每次任务执行前绑定 writer、config 与 store，节点函数内用 `get_config()`、`get_store()`、`get_stream_writer()` 取回。为什么要用 ContextVar 而不是模块级全局变量：线程池并发下，多个 worker 线程复用不同任务的上下文，全局变量会串扰——A 任务的 config 可能被 B 任务读到。正确做法是在提交任务前 `contextvars.copy_context()`，把当前上下文随任务一起带走，任务结束后再复位令牌，避免上下文泄漏到下一个任务。

异步方面，教程只要求掌握基本形状：`async def` 节点、`await` 等待协程、`asyncio.gather` 并发收集、`astream`/`ainvoke` 异步入口。mini 侧的 `ainvoke` 内部用 `asyncio.to_thread` 把同步节点函数丢到线程池执行，属于降级实现；真实侧引擎自带异步调度与任务并发。读代码时记住一条主线：同步节点在超步内被并发执行，通道写入在超步边界统一聚合，节点在执行中途读不到同超步其他节点尚未落盘的写入；这条“超步内隔离、超步间可见”的语义，是理解后续并行扇出与汇合的基础。

异步基础上需要建立的概念只有三个：协程（`async def` 定义的函数，调用后返回协程对象）、挂起与恢复（`await` 等待一个协程完成，期间事件循环可调度其他任务）、并发收集（`asyncio.gather` 等多协程结果）。真实侧图运行时可以直接调度 `async def` 节点，节点内 `await` 工具调用或检索接口；mini 侧为保持零依赖，`ainvoke`/`astream` 用 `asyncio.to_thread` 把同步节点丢到线程池，对外暴露同样的异步入口。同步节点在线程池中并发时受 GIL 限制，CPU 密集型节点不会真并行，但 IO 等待期间可以让出；异步节点则在单线程事件循环内靠 `await` 切换。面试时被问到“图引擎如何并发执行节点”，要能区分两层：超步内任务之间的并发由调度器派发，节点内部的 IO 并发由节点代码自己用异步或线程池完成；通道可见性则一律以超步边界为准。

## 0.3 为什么 RAG 到一定复杂度必须上图运行时

### 从一条 prompt 链路到状态图：四个信号

最简单的 RAG 是一条函数链：拼 prompt → 调模型 → 返回答案。当链路出现下面四类信号之一时，手写 `if-else` 编排会迅速变难维护。每个信号都可以对照成本工程场景理解：

1. **多分支路由**：问题先判断品类与意图，再决定走向量检索、BM25 关键词、元数据过滤还是直答。例如“线束铜价联动”走线束/材料检索，“BOM 占比”走成本测算口径，分支选择依赖状态里的查询内容。
2. **并行扇出与汇总**：同一查询同时打两路以上检索（如向量语义检索与 BM25 关键词检索并行），结果需要合并、去重、按分数排序后再交给生成；比价场景下多路报价也要先并行收集再汇总。
3. **人工审批与中断恢复**：答案或调价建议在对外发出前需要人审，挂起后要能带着原上下文恢复；审批驳回则回到修订节点重跑，而不是从头再来。
4. **多轮记忆与回放**：跨多轮对话累积历史，需要按 `thread_id` 恢复上下文；调试或复盘时还要能回到某一轮历史检查点重放，看清当时基于什么证据给出了什么结论。

### 手写 if-else 编排的具体痛点

手写管道在这四类场景下的痛点是具体的，状态散落、并发归并、检查点、恢复几件事都要自己造：

- **状态散落**：查询、检索结果、答案、历史日志分散在多个函数的局部变量与返回值里，没有统一的状态仓库，调试时要跨函数追数据流向；
- **并发归并手工化**：多个并行分支写回同一份结果时，字段如何聚合、冲突如何报错，全靠调用方自觉；少做一步去重或覆盖，结果就被最后返回的分支改写；
- **检查点缺失**：没有统一的通道与版本记录，崩溃后无法从上次完成的位置继续，只能整条链路重跑；
- **恢复现场无结构**：挂起现场（待执行任务、待写入字段、中断载荷）没有结构化保存，恢复时拿不到上下文；
- **分支不可见、测试困难**：分支条件散落在函数体内，外界拿不到一张可读的拓扑图；新增一条分支要改多处代码，回归测试也只能端到端跑全链。

图运行时把这些收敛成原语：状态通道负责聚合与版本，超步调度负责并发边界，checkpointer 负责落盘，`interrupt`/`Command` 负责挂起与跳转，流式事件负责观测。手写痛点与图原语的对应关系如下：

| 手写管道痛点 | 图运行时对应原语 |
| --- | --- |
| 状态散落多个局部变量 | 统一状态 schema 与通道，节点只读写状态字段 |
| 并发归并手工化、结果被覆盖 | reducer 通道按序折叠，冲突在超步边界显式报错 |
| 崩溃后只能整条重跑 | checkpointer 按超步落盘，从最近检查点恢复 |
| 恢复现场无结构 | 检查点保存待执行任务、待写入与中断载荷 |
| 分支散落、拓扑不可读 | 边与条件边集中声明，可导出图视图 |
| 端到端回归、难定位 | 逐超步快照与任务级流式事件支撑调试与评测 |

第 30 章的对照 demo 给出了静态能力矩阵：手写管道在检查点、中断恢复、并行扇出、流式四项上均为 `false`，图运行时四项均为 `true`；该结论来自快照实测，不导入其他框架做运行时比较。

### 图的代价与判断边界

上图不是免费的。引入图意味着额外的心智负担：要先设计状态 schema 与 reducer，要理解超步与通道语义，调试时要读图与快照；如果把简单线性流程也强行拆成多个节点，反而会过度设计——节点越多，状态映射与边维护的成本越高，收益却可能只是把一条直线切成了多段。判断边界如下表：

| 信号 | 不该上图（手写管道即可） | 应该上图（图运行时更划算） |
| --- | --- | --- |
| 分支 | 固定顺序、无运行期条件分支 | 分支依赖状态内容，且分支会增减 |
| 并发 | 单路检索、单模型调用 | 多路检索/子任务扇出，需要汇总与去重 |
| 记忆 | 一次性问答，无历史 | 多轮对话、跨线程画像、需要回溯重放 |
| 人工介入 | 全自动出结果 | 需要审批、驳回、修订后再审 |
| 可观测 | 打印日志即可定位 | 需要逐超步快照、任务级流式事件与评测回归 |

一句话判断：**流程还能被一条直线画出来时用管道；一旦出现分叉、汇合、挂起或回放，就把状态交给图运行时。** 实际项目常是混合情况：一条主链路在某个环节需要多路检索或一次审批，这时不必把整条系统都重构成图，可以只把那个环节封装成一张子图，挂进主流程；图的边界按“状态需要独立持久化、拓扑需要独立观测”的粒度切分即可。

过度设计的反例同样要警惕：一个只做“查询 → 单次检索 → 固定模板作答”的成本查询小工具，若硬拆成检索、打分、生成、校验四节点，状态字段在节点间来回搬运，边的数量超过业务分支数量，调试成本反而高于一条直链。判断时先看信号是否真实出现，再看这些信号未来是否还会增加；信号只出现一次且不会扩展，管道加上必要的日志与函数封装就足够。本节只建立判断直觉，各模式的实现分别在第 11–16 章（RAG 图模式）与第 18–21 章（Agent 拓扑）展开；第 30 章再回到这个判断表，对照三种运行时的真实能力边界。

## 0.4 一个 RAG 图的最小走查

### 状态 schema 与两个节点

`demos/prelude_01_first_rag_graph.py` 是一张最小 RAG 图：`retrieve` → `generate`，两侧分别用 mini 与真实 langgraph 编译运行。先按源码顺序看清每个部分。文件开头从 `_support` 导入脚本化模型 `ScriptedModel`、消息字典工具与检索函数；状态 schema 定义如下：

```
class RAGState(TypedDict):
    query: str
    docs: list
    answer: str
    history: Annotated[list, lambda a, b: (a or []) + (b or [])]
```

`retrieve_node` 读 `query`，调用确定性检索 `retrieve(query, k=2)`，回写 `docs` 与一条 `history` 记录；`generate_node` 由闭包 `build_rl_check` 工厂生成，闭包额外携带消息模块以兼容真实/迷你两套消息类。节点读 `docs`，把证据拼成上下文，由 `ScriptedModel` 按脚本返回一条 `AIMessage`，再回写 `answer` 与 `history`。`run_mini` 与 `run_real` 是两份同构的建图代码：分别从 `mini_langgraph` 与 `langgraph.graph` 导入 `StateGraph`/`START`/`END`，注册两个节点，声明 `START -> retrieve`、`retrieve -> generate`、`generate -> END`，最后 `compile().invoke({"query": query})`。`main` 分三段打印：mini 侧结果、真实侧对照、读图轨迹。真实侧是否执行由 `real_available()` 探测：当前解释器能导入 `langgraph` 与检查点内存实现才跑真实段落，否则打印“不可用”，保证案例在只有 mini 内核的环境也能完整运行。

四个状态字段的通道类型分别是：`query`、`docs`、`answer` 为普通 `LastValue` 字段，各自由写入节点落一次；`history` 为带 lambda reducer 的 `BinaryOperatorAggregate`，两个节点依次追加日志。检索函数 `retrieve` 返回的文档 dict 在原始语料字段上附加 `score` 字段；脚本化模型 `ScriptedModel` 按 `replies` 列表依次返回 `AIMessage`，耗尽后重复最后一条，`bind_tools` 直接返回自身，以此兼容真实 `create_react_agent` 的调用约定。

后续多数 demo 通过 `_support.py` 的 `RealNS`/`real_ns()` 把真实 langgraph 分散在 `graph`、`checkpoint.memory`、`prebuilt`、`store.memory`、`types` 等子模块的导出收拢成命名空间对象，让同一段建图代码既可接收 `mini_langgraph`，也可接收 `real_ns()`，节点函数、边声明与状态 schema 完全复用；本前置图 `prelude_01` 的 `run_mini`/`run_real` 则是两份同构的建图代码，未走这一复用路径。两侧唯一的适配点仍是消息模块：`generate_node` 闭包按传入的消息模块构造 `HumanMessage`/`AIMessage`，避免 mini 与真实消息类跨侧混用；这也是附录 B 中“mini 与真实消息类不互通”这条边界的具体体现。

`compile()` 接收 checkpointer、store、中断前后置节点、debug 开关等参数，本前置图都用默认值；`invoke` 返回最终状态 dict，键与 schema 字段一一对应。从代码结构看，`prelude_01` 是教学骨架：节点函数最短化、模型脚本化、检索离线化，目的是把“状态如何被节点读写、边如何决定下一步”讲清楚；`demo_11` 在此基础上补上消息状态、检查点与更完整的 RAG 闭环，二者拓扑思想一致，工程厚度不同。

### 检索分数从哪来

`docs` 里的 `score` 不来自任何在线模型，而来自 `_support.py` 里的确定性 BM25-lite。切词规则是：ASCII 数字字母按单词小写切分，中文按字符二元组（bigram）切分，单字单独成词；打分用标准 BM25 公式，`k1=1.5`、`b=0.75`，idf 为 `log(1 + (n - df + 0.5)/(df + 0.5))`，命中分数四舍五入到 4 位小数。查询“铜价 线束”与 `d_harness`（线束选型：铜价每上涨 10%……）的二元组重叠最多，因此快照里唯一命中项是 `('d_harness', 4.4071)`。这套检索是离线降级实现，只为让案例可复现；真实项目里可替换为向量检索或混合检索，图的拓扑与节点接口不变。以“铜价 线束”为例，两个中文词各被切成二元组 `铜价`、`线束`；`d_harness` 正文同时包含“线束”“铜价”相关片段，二元组重叠数最高，叠加 idf 与词频加权后得到 `4.4071`；其余五篇要么不含线束/铜价片段，要么重叠更少，分数为 0 不进入 top-k。打分过程完全确定性：同一语料、同一查询、同一参数，任何机器跑出的 score 都一致，这也是快照能逐字节比对的前提。

### 一次运行的完整输出解读与差距

快照 `outputs/expected/prelude_01_first_rag_graph.txt` 逐字如下，查询固定为“铜价 线束”：

```
== 1. 最小 RAG 图（mini_langgraph） ==
- graph: START -> retrieve -> generate -> END
- query: 铜价 线束
- docs: [('d_harness', 4.4071)]
- answer: 依据 d_harness：线束选型：铜价每上涨 10%，低压线
- history: ['retrieve:1', 'generate']

== 2. 真实 langgraph 1.3.6 对照 ==
- docs: [('d_harness', 4.4071)]
- answer: 依据 d_harness：线束选型：铜价每上涨 10%，低压线
- history: ['retrieve:1', 'generate']
- same_answer: True
- same_docs: True
- same_state: True

== 3. 读图：这条链路为什么天然是图 ==
- step0: START -> retrieve（读 query，写 docs + history）
- step1: retrieve -> generate（读 docs，写 answer + history）
- step2: generate -> END（没有后续任务，图结束）
- state_keys: ['answer', 'docs', 'history', 'query']
```

逐条解读：`docs` 只命中 `d_harness` 一篇，score 为 `4.4071`；答案文本是证据截断后的前 18 字，上下文拼接时每篇证据只取前 24 字；`history` 按 reducer 顺序记录两个节点的写入，`retrieve:1` 表示检索节点返回了 1 篇文档。`same_answer` 比较答案文本，`same_docs` 比较检索结果的 key 与 score，`same_state` 比较 `query/answer/history` 三个字段；三项均为 `True`，说明同一份 schema、同一组节点函数在两侧跑出一致状态。第三部分把执行轨迹拆成三个超步：超步 0 从 `START` 启动 `retrieve`，读 `query` 写 `docs` 与 `history`；超步 1 启动 `generate`，读 `docs` 写 `answer` 与 `history`；超步 2 没有后续任务，`generate` 抵达 `END`，图结束。`state_keys` 是最终状态全部字段名排序后的结果，四个字段对应前面声明的四个 schema 键。`START` 与 `END` 是虚拟出入口，不对应真实节点；`compile` 阶段会校验所有边与条件边目标都已注册，未注册的目标在编译或运行期按第 2 章、附录 D 的口径报错。

这张前置图只打通了“检索 → 生成”的直线，距离第 11 章的最小 RAG 图还差几块工程化内容，逐项对照如下：

| 前置图现状 | 第 11 章及后续补齐 |
| --- | --- |
| 状态字段为普通 dict 列表 | 引入 `MessagesState` 与 `add_messages` 消息合账 |
| 单次 invoke，无历史 | 挂 checkpointer，按 `thread_id` 恢复多轮上下文 |
| 检索为空直接进生成 | 空结果兜底分支与查询改写 |
| 不校验答案依据 | 检索门控阈值与 grounding 校验、驳回修订 |
| 单路检索 | 多路并行扇出与汇总去重 |
| 一次性打印最终状态 | 流式分片输出与评测回归 |
| 模型脚本化、引用只到 doc key | 工具调用与带引用标注的答案生成 |

节点内模型是脚本化的，证据引用只到 doc key。可以手动改 `query` 观察 `docs` 命中与 `history` 变化：换成材料类查询会命中 `d_alum`，换成 BOM 类查询会命中 `d_bom`；这类本地观察只改输入、不改快照，便于把通道写入与超步轨迹对应起来。观察时重点对照两点：节点读到的状态是否只含上一超步落盘的字段，节点回写的字段是否在下一超步才对后继可见；这两点正是超步隔离语义在最小例子里的直接体现。第 11 章会在此骨架上补齐状态通道的完整用法、消息合账与一轮可复现的 RAG 闭环；前置课的目标只是先看清“状态、节点、边、超步”四件事在最小例子里分别落在哪里。

# 第一篇 运行时内核

LangGraph 表面上是一套“节点 + 边”的图声明 API，真正决定它行为的是底层 Pregel 风格的超步运行时：状态如何落到通道、节点如何被调度、写入如何在超步边界归并、Command 与 Send 如何改写控制流、编译后的子图如何被父图当作普通节点调用。本篇五章沿这条链路逐层下沉，每一章都同时对照教学内核 mini_langgraph 与真实 langgraph 1.3.6 源码，讲清字段级契约、失败路径与设计取舍。

## 第 1 章 State 与 Channel

状态是图运行的唯一数据载体，而通道（Channel）是状态字段在运行时的真实形态。本章从 TypedDict schema 出发，说明 schema 如何被编译成通道表，LastValue 与 BinaryOperatorAggregate 在超步归并时分别执行什么语义，以及未知字段、缺输入字段这些边界条件在引擎里如何被处理。

### 一、本章目标与前置

读完本章应当能够回答下列问题：给定一个 TypedDict，引擎凭什么判断某个字段是 LastValue 还是 reducer 通道；同一超步两个节点写同一个 LastValue 字段时，错误在哪一刻抛出；带 reducer 的字段在折叠时首值是否经过 reducer；`Annotated[list, operator.add]` 与自定义 lambda reducer 在行为上有何差别；节点返回 dict 里出现 schema 中不存在的 key 时会发生什么。

前置知识：Python 类型标注基础，知道 `TypedDict` 表示结构化字典、`Annotated[T, meta]` 可以在类型上附加元信息；理解“超步”是一组并行节点从同一份旧快照出发、结束后统一归并的执行单位（第 3 章展开）。本章不涉及 checkpointer、store、流式模式，这些留给后续章节。

需要先建立一个心智模型：**schema 是声明，通道是运行时对象**。声明期只保存字段名与标注元信息；真正的通道实例在每次运行时由通道工厂新建，节点读到的是通道当前值，写入先被收集成 pending writes，超步结束后才由通道的 `update` 方法统一折叠。mini_langgraph 的对应关系是：`mini_langgraph/channels.py` 对应真实 `langgraph/channels/` 目录，`mini_langgraph/graph.py` 中的 `channels_from_schema` 对应真实 `langgraph/graph/state.py` 中的 `_get_channels` 与 `_get_channel`。

还要先理解通道抽象在引擎里的职责划分：通道既要负责保存当前值（`get`），要负责接收本超步的一批写入并决定如何折叠（`update`），要报告自己是否已有值（`is_available`），还要配合调度框架完成订阅消费（`consume`）与运行结束通知（`finish`）。节点函数本身不直接读写字典字段，它面对的是一份快照；所有落地写入都经过通道，通道的类型因此决定了冲突策略、合并策略和跨超步的可见性。这也是为什么同样一个字段，换一种标注方式，图的并行语义会完全不同。

通道初始状态用一个内部哨兵 `MISSING` 表示“从未写入”，区别于空列表、零值等业务初值：空列表是通道已有值，只是内容为空；MISSING 表示通道还没有可用值。读取 MISSING 通道会抛 `EmptyChannelError`，而不是返回 None。这一区分影响 reducer 的首值语义，也影响节点是否可以在第一个超步读取某个尚未产生的字段。输入 dict 里给的字段会在运行开始时折叠进对应通道，没给的字段保持 MISSING；快照只收集已有值的通道，因此最终输出里看不到从未写入的字段。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| State schema | 用 TypedDict 声明的状态结构，字段名即通道名，标注元信息决定通道类型 | mini `graph.py`；real `graph/state.py` |
| Channel（通道） | 持有某个状态字段当前值、暴露 `get/update/is_available/consume/finish` 的运行时对象 | mini `channels.py`；real `channels/base.py` |
| LastValue | 普通字段对应的通道：每个超步只允许一次写入，多写即抛 `InvalidUpdateError`，后写覆盖 | mini `channels.py: LastValue`；real `channels/last_value.py` |
| BinaryOperatorAggregate | reducer 字段对应的通道：同一超步多次写入按顺序折叠 `reducer(cur, new)`，首值不取 reducer | mini `channels.py: BinaryOperatorAggregate`；real `channels/binop.py` |
| reducer | 标注在 `Annotated[T, reducer]` 第二位的可调用对象，签名 `(cur, new) -> merged`，如 `operator.add` | mini `graph.py: channels_from_schema`；real `graph/state.py: _is_field_binop` |
| Topic | 发布订阅式列表通道；真实侧 `accumulate=False` 时每超步清空，mini 简化为累积语义 | mini `channels.py: Topic`；real `channels/topic.py` |
| EphemeralValue | 只在当前超步可读、超步结束即清空的临时通道，引擎内部用于 START 等临时值 | mini `channels.py: EphemeralValue`；real `channels/ephemeral_value.py` |
| AnyValue | 不做单写保护的最后写入通道，多写直接取最后一个值 | mini `channels.py: AnyValue`；real `channels/any_value.py` |
| 未知 update key | 节点返回 dict 中 schema 未声明的键，归并时被丢弃，不进入状态 | mini `graph.py: _run_task/_execute`；real `pregel/_algo.py: apply_writes` |

### 三、真实源码逐段讲解

真实侧在 `StateGraph.__init__` 中先把节点、边、分支、schema 相关的容器全部初始化，随后调用 `_add_schema` 把状态 schema、输入 schema、输出 schema 依次解析成通道表。`_add_schema` 内部把 `_get_channels` 的返回拆成普通通道与托管值（managed）两组：普通通道并入 `self.channels`，托管值并入 `self.managed`；同一个 key 重复出现时，若类型不一致且不是 LastValue，会直接抛 `ValueError: Channel '...' already exists with a different type`。输入/输出 schema 不允许出现托管值，否则报 `Invalid managed channels detected in ...`。

```
**`site_packages/langgraph/graph/state.py · 第 1832–1852 行`（真实源码）**

```python
def _get_channels(
    schema: type[dict],
) -> tuple[dict[str, BaseChannel], dict[str, ManagedValueSpec], dict[str, Any]]:
    if not hasattr(schema, "__annotations__"):
        return (
            {ROOT: _get_channel(ROOT, schema, allow_managed=False)},
            {},
            {},
        )

    type_hints = get_type_hints(schema, include_extras=True)
    all_keys = {
        name: _get_channel(name, typ)
        for name, typ in type_hints.items()
        if name != "__slots__"
    }
    return (
        {k: v for k, v in all_keys.items() if isinstance(v, BaseChannel)},
        {k: v for k, v in all_keys.items() if is_managed_value(v)},
        type_hints,
    )
```
```

`_get_channels` 先判断 schema 是否带 `__annotations__`：没有注解的 dict 式 schema 会落到 `ROOT` 通道；有注解时用 `get_type_hints(..., include_extras=True)` 取出保留 Annotated 元信息的类型，再逐个交给 `_get_channel`，最后按 `isinstance(v, BaseChannel)` 与 `is_managed_value(v)` 分成两组。注意这里区分了“通道”与“托管值”：托管值不是用户写的字段，而是引擎按规则派生的状态（如消息列表的派生视图），两者在快照与归并时走不同路径。mini 侧没有托管值概念，`channels_from_schema` 只做普通通道与 reducer 通道的二分，这是刻意简化。

`_get_channel` 的判定顺序是：先剥掉 `Required`/`NotRequired` 包装；再看是不是托管值；再看 Annotated 元信息里是否显式带了一个通道实例或通道类（`_is_field_channel`，例如直接标注 `Annotated[list, Topic]`）；再看是否为二元操作通道（`_is_field_binop`）；都不命中时兜底成 `LastValue(annotation)`。判定成功后把通道实例的 `key` 字段写成字段名——后续报错文案里的 `At key 'x'` 就来自这里。这个顺序解释了一个常见误解：**普通字段默认就是 LastValue**，不需要也不能在标注里显式写 LastValue；只有 Annotated 第二位是可调用 reducer 时，才走 BinaryOperatorAggregate。`_is_field_binop` 还会校验 reducer 的签名必须是两个位置参数，不满足时抛 `Invalid reducer signature. Expected (a, b) -> c.`，这一条在真实侧才有，mini 不做签名检查。

```
**`site_packages/langgraph/channels/binop.py · 第 226–249 行`（真实源码）**

```python
    def update(self, values: Sequence[Value]) -> bool:
        if not values:
            return False
        if self._idx is not None:
            return self._update_indexed(values)
        if self.value is MISSING:
            self.value = values[0]
            values = values[1:]
        seen_overwrite: bool = False
        for value in values:
            is_overwrite, overwrite_value = _get_overwrite(value)
            if is_overwrite:
                if seen_overwrite:
                    msg = create_error_message(
                        message="Can receive only one Overwrite value per super-step.",
                        error_code=ErrorCode.INVALID_CONCURRENT_GRAPH_UPDATE,
                    )
                    raise InvalidUpdateError(msg)
                self.value = overwrite_value
                seen_overwrite = True
                continue
            if not seen_overwrite:
                self.value = self.operator(self.value, value)
        return True
```
```

BinaryOperatorAggregate 的 `update` 是 reducer 语义的核心。先处理带索引缓存的消息 reducer（`_update_indexed`，mini 不支持）；主路径上若当前值还是 `MISSING`，直接把首个新值作为初值，跳过 reducer 调用，剩余值再逐个折叠；循环中还兼容 `Overwrite` 包装值：一个超步内只允许一个 Overwrite 值，出现第二个报 `Can receive only one Overwrite value per super-step.`。这里的“首值不取 reducer”是一条必须记住的语义：初始化空列表 `[]` 作为输入时，首轮 `reducer([], new)` 与 `reducer(undefined, new)` 的差别被引擎抹平，用户写 `lambda a, b: a + b` 时不需要处理空值分支。折叠顺序按 pending writes 收集到的任务顺序，真实侧在 `apply_writes` 里先按任务 path 排序以保证确定性。

LastValue 的实现可以对照阅读：`LastValue.update` 收到空序列返回 False，收到多于一个值时构造 `InvalidUpdateError`，文案绑定当前通道 key；单写时把 `values[-1]` 存入 `self.value`。它不做任何合并，因此并行两节点同时写同一个 LastValue 字段在引擎看来就是“一个超步收到两个值”，单写保护在通道层强制，而不是在节点层强制。Topic 则是另一种形态：`accumulate=False` 时每超步先清空本通道再 extend 新写入，适合只在当前超步有意义的事件流；`EphemeralValue` 与 LastValue 同样单写，但超步结束后由清理钩子把值置空；`AnyValue` 完全不做单写保护，多写取最后值。mini 把这五种通道都压缩在 `channels.py` 里，接口名与真实对齐，但去掉了索引缓存、Overwrite、版本号等机制。

```
**`mini_langgraph/channels.py · 第 62–98 行`（mini 内核）**

```python
class LastValue(BaseChannel):
    """每个超步最多一次写入；同一超步两个节点都写同一 key 会抛 InvalidUpdateError（真实文案一致）。"""

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        if len(values) > 1:
            raise InvalidUpdateError(
                f"At key '{self.key}': Can receive only one value per step. "
                "Use an Annotated key to handle multiple values."
            )
        self.value = values[-1]
        self.version += 1
        return True


class BinaryOperatorAggregate(BaseChannel):
    """带 reducer 的通道：``value = reducer(value, new)``；首次写入直接取新值（不对空值调用 reducer）。"""

    def __init__(self, typ: Any = None, operator: Callable[[Any, Any], Any] | None = None):
        super().__init__(typ)
        self.operator = operator
        if operator is None:
            raise ValueError("BinaryOperatorAggregate requires an operator (reducer).")

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        cur = self.value
        for v in values:
            if cur is MISSING:
                cur = v
            else:
                cur = self.operator(cur, v)
        self.value = cur
        self.version += 1
        return True
```
```

mini 的两个通道类是上述语义的极简复刻：`LastValue.update` 在 `len(values) > 1` 时抛出与真实逐字一致的文案 `At key '...': Can receive only one value per step. Use an Annotated key to handle multiple values.`，单写时取 `values[-1]`；`BinaryOperatorAggregate.update` 用 `cur` 保存折叠中间值，`cur is MISSING` 时首值直接入列，否则 `cur = self.operator(cur, v)`。对照真实可以看到，错误文案、首值语义、单写保护三处是两侧刻意对齐的；差异在于 mini 没有 Overwrite、索引缓存、托管值，也没有通道版本号。mini 的 Topic 固定 `accumulate=True`，EphemeralValue 用 `clear_ephemeral` 钩子清空，AnyValue 直接取最后值，行为与真实同名通道一一对应。

```
**`mini_langgraph/graph.py · 第 66–87 行`（mini 内核）**

```python
def channels_from_schema(schema: Any) -> dict[str, Callable[[], BaseChannel]]:
    """TypedDict → {字段名: 通道工厂}；``Annotated[T, reducer]`` 走 BinaryOperatorAggregate。"""
    try:
        hints = get_type_hints(schema, include_extras=True)
    except Exception:
        hints = dict(getattr(schema, "__annotations__", {}))
    if not hints:
        raise ValueError(f"State schema {schema!r} has no annotated fields.")
    specs: dict[str, Callable[[], BaseChannel]] = {}
    for name, hint in hints.items():
        origin = get_origin(hint)
        if origin is typing.Annotated:
            args = get_args(hint)
            base, extras = args[0], list(args[1:])
            reducer = next((e for e in extras if callable(e)), None)
            if reducer is not None:
                specs[name] = (lambda r=reducer, t=base: BinaryOperatorAggregate(t, r))
                continue
            specs[name] = (lambda t=base: LastValue(t))
        else:
            specs[name] = (lambda t=hint: LastValue(t))
    return specs
```
```

mini 的 `channels_from_schema` 用 `get_origin` 判断 Annotated：命中 Annotated 时取 `args[0]` 作为基类型、`args[1:]` 作为元信息，找到第一个可调用对象作为 reducer；有 reducer 就生成 `BinaryOperatorAggregate` 工厂，否则生成 `LastValue` 工厂；非 Annotated 标注一律 LastValue。工厂以闭包形式保存 reducer 与基类型，`StateGraph` 保存工厂而不是实例，这样每次运行都能新建一组干净通道——这与真实侧“schema 共享、通道实例每 run 新建”的设计一致。真实侧多出来的复杂度，主要来自托管值识别、显式通道标注、reducer 签名校验和消息索引缓存；这些在业务图里通常感知不到，但在排查 schema 报错、消息去重类问题时需要回到源码确认。

从工程选型角度看，默认 LastValue 是一种刻意的保守设计：它把“多个节点同时修改同一个字段”的隐患在通道层暴露出来，迫使开发者为需要聚合的字段显式声明 reducer。如果业务语义是追加、合并、去重，就应当选择 reducer 通道；如果确实希望后写覆盖且不允许并行写同一字段，LastValue 最合适。Topic 适合事件型广播值，EphemeralValue 适合引擎内部暂存，AnyValue 适合明确接受乱序覆盖的场景。reducer 本身必须是二元纯函数：折叠顺序在同超步内由任务顺序决定，跨超步由归并结果决定，reducer 不应依赖通道外部状态，否则并行归并的确定性会被破坏。真实侧对 reducer 签名做两参数校验，mini 只取可调用对象，这一口径差异在编写带状态 reducer 时需要留意。

### 四、动手验证

运行命令（在工程根目录）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_01
```

对应 demo 为 `demos/demo_01_state_channels.py`，快照为 `outputs/expected/demo_01_state_channels.txt`。快照实测结果与边界对照如下：

| 用例 | 快照结果（mini 与 real 一致） | 引擎行为 |
| --- | --- | --- |
| schema 识别 | reducer 字段 `['tags', 'notes']`；LastValue 字段 `['ticket']` | Annotated 第二位可调用 → reducer 通道 |
| LastValue 冲突 | `InvalidUpdateError: At key 'x': Can receive only one value per step. Use an Annotated key to handle multiple values.` | 两个并行节点同超步写 `x`，归并时抛错 |
| reducer 并行写 | `{'ticket': 'T-2026-001', 'tags': ['线束', '铜价'], 'notes': ['A: 核价', 'B: 调价条款']}` | `operator.add` 与 lambda 拼接都按任务顺序折叠 |
| 顺序链覆盖 vs 追加 | `{'price': 120, 'history': ['报价 100', '复核 120（上一轮 100）']}` | LastValue 后写覆盖；reducer 持续追加 |
| 未知字段 | `{"x": 7}` | 返回的 `dropped_field` 被丢弃，状态里不出现 |

注意冲突报错的时机：节点函数本身正常返回 `{"x": 1}`、`{"x": 2}`，错误发生在超步结束、通道执行 `update([1, 2])` 的归并阶段，而不是节点执行期间。这也是为什么冲突信息绑定在通道 key 上，而不是绑定在某个节点上。顺序链用例还能读出 LastValue 与 reducer 的对照：`price` 从 100 被覆盖到 120，而 `history` 把两轮文案持续追加；第二个节点读到的 `price` 是第一个节点归并后的值，因此文案里出现“上一轮 100”。

一个不改快照的小实验：把 `CostState` 里的 `notes` 改成 `Annotated[list, operator.add]`，并行两节点各返回一条，观察 `notes` 顺序与 `tags` 是否一致；再把 reducer 换成 `lambda a, b: b`（后写覆盖），对比 LastValue 与“reducer 覆盖”在冲突场景下的差别：后者同超步多写不报错，前者报错。另外可以尝试给 reducer 写三个参数的函数，观察真实侧是否抛签名错误，mini 侧是否放行。

### 五、自测题与答案

1. 一个 TypedDict 字段标注为 `x: int`，引擎会为它创建哪类通道？同超步两个节点都写 `x` 会怎样？
答：创建 LastValue 通道；同超步写入超过一次会在归并阶段抛 `InvalidUpdateError: At key 'x': Can receive only one value per step. Use an Annotated key to handle multiple values.`。

2. `Annotated[list, operator.add]` 在通道折叠时，第一个新值是否经过 reducer？为什么？
答：不经过。当前值为 `MISSING`（空初态）时，首个新值直接作为通道值，剩余值再逐个调用 `operator.add` 折叠；这样用户无需为 reducer 处理空集合分支。

3. 节点返回 `{"x": 7, "dropped_field": "不会进入状态"}`，而 schema 只有 `x`，快照里会出现什么？
答：只出现 `{"x": 7}`；`dropped_field` 属于未知 update key，真实侧 `apply_writes` 记一条 warning 后忽略，mini 侧静默丢弃，不抛错。

4. `Topic` 通道在真实侧 `accumulate=False` 时与 mini 的默认行为有何差别？
答：真实 Topic 默认不跨超步累积，每个超步开始时清空本超步写入；mini 的 Topic 默认 `accumulate=True`，行为是持续追加，属于已记录的 mini 简化口径。

5. 同一个 key 在 state schema 与 input schema 中被解析成不同类型通道，引擎何时报错？
答：在 `StateGraph.__init__` 调用 `_add_schema` 合并通道表时；非 LastValue 的类型冲突抛 `ValueError: Channel '...' already exists with a different type`，输入/输出 schema 中的托管值抛 `Invalid managed channels detected in ...`。

## 第 2 章 节点与边

节点是图里唯一执行用户逻辑的位置，边决定节点之间的触发关系。本章覆盖普通边、汇合边、条件边、序列边、入口与出口声明，以及编译前的图校验；并说明真实侧 `BranchSpec` 如何把 path 函数包装成可执行分支，图视图 `GraphView` 如何产出 ASCII 与 Mermaid 文本。

### 一、本章目标与前置

读完本章应当能够回答下列问题：`add_node` 接收哪几种动作形式；`add_edge(["a", "b"], "c")` 与单起点边在调度语义上的差别；条件边的 path 函数返回节点名与返回 path_map 键名两种写法各走什么路径；`add_sequence` 会不会自动接上 START 入边；未知节点名的校验在编译期还是运行期发生；mini 与真实在校验报错文案上有哪些不同。

前置：第 1 章的通道与 schema 概念；知道 `START` 表示图入口、`END` 表示图出口。本章不展开 Command 跳转（第 4 章）与子图挂载（第 5 章），但会说明 add_node 接受编译后图对象这一接口事实。

设计上，声明期的 StateGraph 只保存节点规格与边、分支的声明；真正的可调用 PregelNode 在 `compile()` 阶段经 `attach_node`、`attach_edge`、`attach_branch` 绑定。因此“加边”“加分支”本质上是在声明表里登记记录，校验主要发生在 `compile()` 调用 `validate()` 时。理解这条分层，才能理解为什么边写错了往往在编译时就报错，而不是跑到某个节点才失败；也才能理解为什么编译完成后再改动 StateGraph 的边，不会影响已经产出的 CompiledStateGraph。

还要区分边的两类存储：普通边是静态确定的触发关系，编译时就能把起点与终点的 PregelNode 连起来；条件边是动态关系，终点要到运行时调用 path 函数、读取当时状态后才确定。汇合边虽然登记在普通边结构里，但它的触发条件是“所有起点都完成”，调度引擎需要维护起点完成集合，这一点在第 3 章的任务准备阶段体现。

还要注意图声明是一个可链式调用的构造器：`add_node`、`add_edge`、`add_conditional_edges` 等方法都返回 `Self`，因此可以把多个声明串在一条调用链上。声明期方法本身不执行任何节点逻辑，也不读取状态；path 函数只是被登记为引用，直到对应节点所在超步结束、引擎求值分支时才被调用。这种“先建图、后执行”的分离，使得编译期可以做静态结构校验，也使得同一套声明可以编译出多个运行实例。mini 与真实在这一构造器形态上一致，差别主要在真实侧把方法参数 coerce 成 Runnable、维护分支名重名与输入 schema 等细节。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Node（节点） | 被命名登记的执行单元，动作可以是普通函数、Runnable 或编译后的图 | mini `graph.py: NodeSpec`；real `graph/state.py: add_node` |
| 普通边 | 单起点到单终点的有向边，起点完成后触发终点 | mini `graph.py: add_edge`；real `graph/state.py: add_edge` |
| 汇合边（join edge） | 起点为列表的边，所有起点都完成后才触发终点 | mini `graph.py: edges`；real `graph/state.py: waiting_edges` |
| 条件边（branch） | 起点上挂一个 path 函数，运行时按返回值选择终点 | mini `graph.py: Branch`；real `graph/_branch.py: BranchSpec` |
| path / path_map | path 函数返回哈希值或其序列；path_map 把返回值映射到真实节点名 | mini `graph.py: add_conditional_edges`；real `graph/state.py: add_conditional_edges` |
| add_sequence | 把一组节点依次登记并两两加普通边，但不添加 START 入边 | mini `graph.py: add_sequence`；real `graph/state.py: add_sequence` |
| set_entry_point / set_finish_point | 等价于 `add_edge(START, key)` / `add_edge(key, END)` 的便捷方法 | mini `graph.py`；real `graph/state.py` |
| GraphView | `get_graph()` 返回的图视图，提供 `draw_ascii` / `draw_mermaid` | mini `graph.py: GraphView`；real `pregel/main.py: Pregel.get_graph` |

### 三、真实源码逐段讲解

```
**`site_packages/langgraph/graph/state.py · 第 932–984 行`（真实源码）**

```python
    def add_edge(self, start_key: str | list[str], end_key: str) -> Self:
        """Add a directed edge from the start node (or list of start nodes) to the end node.

        When a single start node is provided, the graph will wait for that node to complete
        before executing the end node. When multiple start nodes are provided,
        the graph will wait for ALL of the start nodes to complete before executing the end node.

        Args:
            start_key: The key(s) of the start node(s) of the edge.
            end_key: The key of the end node of the edge.

        Raises:
            ValueError: If the start key is `'END'` or if the start key or end key is not present in the graph.

        Returns:
            Self: The instance of the `StateGraph`, allowing for method chaining.
        """
        if self.compiled:
            logger.warning(
                "Adding an edge to a graph that has already been compiled. This will "
                "not be reflected in the compiled graph."
            )

        if isinstance(start_key, str):
            if start_key == END:
                raise ValueError("END cannot be a start node")
            if end_key == START:
                raise ValueError("START cannot be an end node")

            # run this validation only for non-StateGraph graphs
            if not hasattr(self, "channels") and start_key in set(
                start for start, _ in self.edges
            ):
                raise ValueError(
                    f"Already found path for node '{start_key}'.\n"
                    "For multiple edges, use StateGraph with an Annotated state key."
                )

            self.edges.add((start_key, end_key))
            return self

        for start in start_key:
            if start == END:
                raise ValueError("END cannot be a start node")
            if start not in self.nodes:
                raise ValueError(f"Need to add_node `{start}` first")
        if end_key == START:
            raise ValueError("START cannot be an end node")
        if end_key != END and end_key not in self.nodes:
            raise ValueError(f"Need to add_node `{end_key}` first")

        self.waiting_edges.add((tuple(start_key), end_key))
        return self
```
```

`add_edge` 先检查图是否已编译（已编译只告警，改动不反映到编译产物）。单起点分支：禁止 END 作为起点、START 作为终点；StateGraph 场景下还检查重复出边，重复时提示 `Already found path for node '...'`；记录到 `self.edges`。列表起点分支：逐个校验起点必须是已登记节点，终点不能是 START，终点不是 END 时必须已登记；记录到 `self.waiting_edges`，这就是汇合边的存储形态。真实侧汇合边与普通边在声明表中分开保存，编译时再分别 `attach_edge`；mini 则统一用 `edges` 列表保存 `(starts_tuple, end)`，在 `_advance` 里按元组长度区分。校验文案上，真实侧列表起点未登记时报 `Need to add_node `...` first`，终点未登记时同文案；mini 统一报 `Node '...' not found in the graph.`。

`add_conditional_edges` 把 path 先经 `coerce_to_runnable` 包成 Runnable，取名字作为分支名（缺省名 `condition`）；同一节点上分支名重复抛 `Branch with name ... already exists`；然后构造 `BranchSpec.from_path(path, path_map, True)` 存进 `branches[source]`，并在分支带输入 schema 时把 schema 并入通道表。条件边的登记与普通边完全分离：普通边触发固定终点，条件边的终点要到运行时调用 path 后才知道。mini 侧 `Branch` 只保存 source、path、path_map 三字段，path 直接是 callable，没有 Runnable 包装与分支名重名校验。

path 函数的输入通常是当前状态快照，但真实侧允许分支声明自己的输入 schema：attach 分支时只把 schema 内字段喂给 path，避免分支逻辑读到无关字段。coerce_to_runnable 同时支持普通函数、lambda、已有 Runnable，统一成可 invoke 的包装对象；trace=True 表示分支调用会进入追踪链路。path 返回值允许是单个哈希值或其序列，序列意味着一次分支可以同时派发到多个后继，这与 Command.goto 多目标的效果在调度层相近，但触发来源不同：前者来自边求值，后者来自节点返回指令。

```
**`site_packages/langgraph/graph/state.py · 第 1036–1081 行`（真实源码）**

```python
    def add_sequence(
        self,
        nodes: Sequence[
            StateNode[NodeInputT, ContextT]
            | tuple[str, StateNode[NodeInputT, ContextT]]
        ],
    ) -> Self:
        """Add a sequence of nodes that will be executed in the provided order.

        Args:
            nodes: A sequence of `StateNode` (callables that accept a `state` arg) or `(name, StateNode)` tuples.

                If no names are provided, the name will be inferred from the node object (e.g. a `Runnable` or a `Callable` name).

                Each node will be executed in the order provided.

        Raises:
            ValueError: If the sequence is empty.
            ValueError: If the sequence contains duplicate node names.

        Returns:
            Self: The instance of the `StateGraph`, allowing for method chaining.
        """
        if len(nodes) < 1:
            raise ValueError("Sequence requires at least one node.")

        previous_name: str | None = None
        for node in nodes:
            if isinstance(node, tuple) and len(node) == 2:
                name, node = node
            else:
                name = _get_node_name(node)

            if name in self.nodes:
                raise ValueError(
                    f"Node names must be unique: node with the name '{name}' already exists. "
                    "If you need to use two different runnables/callables with the same name (for example, using `lambda`), please provide them as tuples (name, runnable/callable)."
                )

            self.add_node(name, node)
            if previous_name is not None:
                self.add_edge(previous_name, name)

            previous_name = name

        return self
```
```

`add_sequence` 逐个解析节点名（元组取名字，否则从 Runnable/函数名推断），重名时抛 `Node names must be unique: ...`，然后 `add_node` 登记、相邻节点之间 `add_edge` 链接。关键点：**序列内部只加节点之间的边，不添加 START 到首节点的入边**，也不加末节点到 END 的出边；入口与出口仍需调用方显式连接。demo 里 `add_sequence([("check", check), ("quote", quote), ("report", report)])` 之后还单独写了 `add_edge(START, "check")` 与 `add_edge("report", END)`，正是这个原因。`set_entry_point` 与 `set_finish_point` 则是 `add_edge(START, key)`、`add_edge(key, END)` 的直通封装，实现上没有任何额外逻辑，只是语义化命名。

```
**`site_packages/langgraph/graph/_branch.py · 第 89–120 行`（真实源码）**

```python
    def from_path(
        cls,
        path: Runnable[Any, Hashable | list[Hashable]],
        path_map: dict[Hashable, str] | list[str] | None,
        infer_schema: bool = False,
    ) -> BranchSpec:
        # coerce path_map to a dictionary
        path_map_: dict[Hashable, str] | None = None
        try:
            if isinstance(path_map, dict):
                path_map_ = path_map.copy()
            elif isinstance(path_map, list):
                path_map_ = {name: name for name in path_map}
            else:
                # find func
                func: Callable | None = None
                if isinstance(path, (RunnableCallable, RunnableLambda)):
                    func = path.func or path.afunc
                if func is not None:
                    # find callable method
                    if (cal := getattr(path, "__call__", None)) and ismethod(cal):
                        func = cal
                    # get the return type
                    if rtn_type := get_type_hints(func).get("return"):
                        if get_origin(rtn_type) is Literal:
                            path_map_ = {name: name for name in get_args(rtn_type)}
        except Exception:
            pass
        # infer input schema
        input_schema = _get_branch_path_input_schema(path) if infer_schema else None
        # create branch
        return cls(path=path, ends=path_map_, input_schema=input_schema)
```
```

`BranchSpec` 是一个 NamedTuple，字段为 `path`、`ends`（即 path_map）、`input_schema`。`from_path` 先把 path_map 规整成 dict：dict 直接拷贝，list 转成同名映射；没有显式 path_map 时，尝试从 path 函数的 `-> Literal[...]` 返回类型推断映射，推断失败则 `ends=None`，运行时直接把返回值当作节点名。`ends=None` 对图可视化影响很大：渲染器不知道可能去向哪些节点，只能画成动态分支。mini 没有 Literal 推断，path_map 缺省时完全依赖运行时返回字符串。

分支的运行路径在 `BranchSpec._route` 与 `_finish`：`_route` 读取上游状态（dict 状态下还会把节点透传键并入输入），调用 `self.path.invoke(value, config)`；`_finish` 把返回值规整成序列，有 `ends` 时逐项映射到终点，无 `ends` 时直接使用；遇到 None 或 START 抛 `Branch did not return a valid destination`，Send 目标为 END 抛 `Cannot send a packet to the END node`。最终由 writer 把终点投递成下一超步任务。mini 的 `_resolve_branch_output` 承担同样职责：Send 原样保留，字符串查 path_map，END 保留，其余类型抛 `Invalid branch return value`。

编译期校验在真实 `validate()` 中分两步：先收集所有边起点与分支来源，逐个确认已登记（START 除外），并检查图里必须存在入口；再收集所有边终点与分支目标，确认已登记（END 除外），中断节点列表也要存在。校验通过后才把 `compiled` 置位。GraphView 是校验之外的只读视图：`get_graph()` 把 START、用户节点、END 与边整理成节点集合和边集合，`draw_mermaid` 生成 `graph TD` 文本，`draw_ascii` 生成ASCII 框线文本。mini 的 GraphView 同样保存 nodes、edges、branches 三列表，渲染逻辑简化为逐行打印，不做依赖布局。

入口与出口声明在校验里有专门地位：没有任何从 START 出发的边，真实侧直接报缺少入口；节点登记了但没有任何出边，只要它被入口或可达节点引用，图仍能运行到该节点后停止。`set_finish_point` 只是加一条到 END 的边，语义上表示“到达该节点即结束”；如果一个节点既有到 END 的边，又有普通后继，调度时两条路径按边与分支规则同时成立。edgeless 图（节点只靠 Command.goto 跳转）是例外：它不登记静态出边，目标由节点返回指令决定，静态校验只能确认节点存在，无法静态推断全部可达性。

```
**`mini_langgraph/graph.py · 第 212–224 行`（mini 内核）**

```python
    def add_sequence(self, nodes: Sequence[Any]) -> "StateGraph":
        names: list[str] = []
        for item in nodes:
            if isinstance(item, tuple):
                name, fn = item
                self.add_node(name, fn)
            else:
                name = getattr(item, "__name__", None) or f"node_{len(self.nodes)}"
                self.add_node(name, item)
            names.append(name)
        for a, b in zip(names, names[1:]):
            self.add_edge(a, b)
        return self
```
```

mini 的 `add_sequence` 与真实同构：遍历节点列表，元组解包名字，否则从函数 `__name__` 推断，`add_node` 登记后用 `zip(names, names[1:])` 两两连边；同样不接 START 与 END。mini 的 `add_edge` 把列表起点规整成元组，禁止 START 出现在汇合起点中，逐个经 `_check_key` 校验；终点不能是 START，END 不能作为起点。`add_conditional_edges` 校验 source 存在、path 是 callable 或编译图；path_map 为 list 时转成恒等 dict，为 dict 时逐个校验终点存在。对照真实可以看到校验覆盖面的差别：mini 把未知节点校验放在 `_validate_edges`（编译阶段），真实放在 `validate()`；报错文案两侧不同，下一节快照会逐字给出。

### 四、动手验证

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_02
```

对应 demo 为 `demos/demo_02_nodes_edges.py`，快照为 `outputs/expected/demo_02_nodes_edges.txt`。实测结果：

| 用例 | 快照结果（mini 与 real 一致） | 说明 |
| --- | --- | --- |
| 线性边 | `{"x": 2}` | START → a → b → END，b 读到 a 归并后的值 |
| 条件边直接命名 | `{"route": "approve"}` | path 返回节点名，无 path_map |
| 条件边 path_map | `{"route": "hold"}` | path 返回键 `low`，映射到 `hold` |
| add_sequence | `{"steps": ["核料号", "比报价", "出 BOM 成本"]}` | 三节点顺序追加 reducer 字段 |
| 汇合 join | `{"arrived": ["线束", "连接器", "合并 2 路"]}` | a、b 都完成后 c 才读到两路结果 |
| 图视图 | 节点 `["__end__", "__start__", "in", "out"]`；边 `[["__start__", "in"], ["in", "out"], ["out", "__end__"]]` | 两侧节点集合与边集合一致 |

图的文本输出：Mermaid 为 `graph TD;` 加三条 `节点 --> 节点;` 语句；mini 的 ASCII 由 GraphView 逐行打印节点与 `a -> b` 边。真实侧 `draw_ascii` 依赖可选依赖 grandalf，环境未安装时快照文案为 `ImportError: Install grandalf to draw graphs: `pip install grandalf`.`，这是环境依赖缺失，不是图结构错误。

编译期校验的失败路径：把边指向不存在的节点时，mini 报 `ValueError: Node 'missing_node' not found in the graph.`；真实报 `ValueError: Found edge ending at unknown node `missing_node``。两者都是编译阶段抛出，不在节点运行期间。真实 `validate()` 还会校验入口：如果图里没有任何从 START 出发的边，报 `Graph must have an entrypoint: add at least one edge from START to another node`；中断节点列表指向未登记节点也会在校验阶段报错。

不改快照的小实验：给 `build_conditional` 的 path 函数加 `-> Literal["approve", "hold"]` 返回标注、去掉 path_map，观察真实侧 `get_graph()` 的分支目标是否能被静态推断出来；mini 侧不做该推断，视图保持动态。再尝试把 `add_sequence` 末尾节点手动接到 END，与快照里的显式出边写法对照理解。

条件边在快照里表现为最终落到哪个节点：直接命名写法下 path 返回 `"approve"` 或 `"hold"`，节点更新后状态 `route` 变成对应值；path_map 写法下 path 返回的是映射键 `"high"`/`"low"`，由 BranchSpec 再翻译成真实节点名。两种写法最终状态一致，差别只在 path 函数与节点名是否解耦：引入 path_map 后，调整节点名不需要改分支判断逻辑，适合节点命名会随迭代变化的工程场景。

### 五、自测题与答案

1. `add_edge(["a", "b"], "c")` 在调度上与 `add_edge("a", "c")` 有什么差别？
答：列表起点是汇合边，必须等 a、b 两个节点都完成后才触发 c；单起点边在 a 完成后即可触发 c。真实侧汇合边存在 `waiting_edges`，普通边存在 `edges`。

2. `add_sequence` 登记三个节点后，图是否自动有了 START 入边和 END 出边？
答：没有。序列只在相邻节点之间加普通边，START 到首节点、末节点到 END 都需要调用方用 `set_entry_point`/`set_finish_point` 或 `add_edge` 显式声明。

3. 条件边不传 path_map 时，path 函数的返回值代表什么？
答：返回值直接作为目标节点名（或 Send/END）；真实侧还会尝试从函数返回类型 `Literal[...]` 推断映射，推断不到则 `ends=None`，视图按动态分支处理。

4. 边指向未登记的节点，错误在什么时候抛出？报错文案 mini 与 real 是否相同？
答：在 `compile()` 阶段的图校验中抛出。mini 为 `ValueError: Node 'missing_node' not found in the graph.`，real 为 `ValueError: Found edge ending at unknown node `missing_node``，文案不同。

5. `BranchSpec.from_path` 的 `ends` 字段保存的是什么？缺省情况下 `ends` 可能是什么？
答：`ends` 即 path_map，把 path 返回值映射到真实节点名；未传 path_map 且无法从返回类型推断时为 `None`，运行时直接把 path 返回值当作节点名。

## 第 3 章 编译与超步

StateGraph 声明的是“图长什么样”，`compile()` 产出的 CompiledStateGraph 才是“引擎怎么跑”。本章讲清 BSP 超步模型：同一超步内的并行节点读到同一份旧快照，归并之后的新值才对下一超步可见；recursion_limit 计量的是超步；values 流逐超步产出快照；没有 checkpointer 时编译产物可反复 invoke 而不残留内部状态。

### 一、本章目标与前置

读完本章应当能够回答下列问题：为什么同超步两个并行节点都看不到对方刚写入的值；一次 `invoke` 包含几个超步如何从 values 流看出；`recursion_limit` 限制的是节点调用次数还是超步数；同一个编译图对象连续两次 invoke 为什么结果一致；缺输入 key 时引擎是否报错。

前置：第 1 章通道归并语义、第 2 章节点与边声明。本章对照的运行时主体：真实侧 `pregel/_loop.py` 的 PregelLoop 驱动 tick 循环，`pregel/_algo.py` 的 `apply_writes` 负责归并、`prepare_next_tasks` 负责下一超步任务；mini 侧 `_execute` 生成器主循环把这三类职责压在一个函数里。

需要先理解 BSP（Bulk Synchronous Parallel）的两个屏障：**读屏障**——超步开始时快照固定，超步内任务只读这份快照；**写屏障**——超步内所有任务的写入先暂存，超步结束后统一归并进通道，归并完成后才计算下一超步任务。LangGraph 的超步与 Pregel 模型一一对应，并行度由超步内任务数决定，跨超步的顺序由边与归并结果决定。

还要理解编译与运行的分工：`compile()` 把声明转成可调度的节点、边、分支与策略对象，但不创建任何运行时通道；每次 invoke 都由 loop 基于通道表新建通道、新建任务表。checkpointer 是唯一让运行状态跨 invoke 保留的部件，没有它时编译产物是“可重复使用的蓝图”，而不是“带着上次数据的实例”。这一区分直接影响工程实践：把编译图当成全局单例反复调用是安全的，把它当成有状态对象缓存上次结果则是误解。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| CompiledStateGraph | `compile()` 产物，继承 Pregel，承载通道、节点、边、分支与配置 | mini `graph.py: CompiledStateGraph`；real `graph/state.py: CompiledStateGraph` |
| 超步（superstep） | 一组任务从同一旧快照出发、结束后统一归并的执行单位 | mini `graph.py: _execute`；real `pregel/_loop.py: PregelLoop.tick` |
| BSP 读屏障 | 超步内所有任务读到同一份旧快照，互不可见对方本步写入 | mini `graph.py: _run_task(snapshot, ...)`；real `pregel/_algo.py: prepare_single_task` |
| 归并（apply_writes） | 超步结束后按通道收集 pending writes，逐通道调用 `update` 折叠 | mini `graph.py: per_key_writes`；real `pregel/_algo.py: apply_writes` |
| recursion_limit | 超步次数上限，达到后抛 `GraphRecursionError` | mini `graph.py: DEFAULT_RECURSION_LIMIT`；real `pregel/main.py` stop 配置 |
| stream_mode="values" | 每个超步结束后产出一份完整状态快照 | mini `graph.py: stream`；real `pregel/main.py: Pregel.stream` |
| pending writes | 任务返回后尚未归并的键值对，按通道分组保存 | mini `graph.py: pending_results`；real `pregel/_algo.py: pending_writes_by_channel` |
| 编译产物复用 | 无 checkpointer 时，通道实例每 run 新建，重复 invoke 不累积状态 | mini `graph.py: _new_channels`；real `pregel/main.py` 每 loop 新建 channels |

### 三、真实源码逐段讲解

`compile()` 在 apply 节点默认策略（重试、缓存、错误处理器、超时）之后，构造 CompiledStateGraph：通道表包含 schema 通道、托管通道，外加一个 START 位置的 EphemeralValue；输入通道固定为 START。随后 `attach_node(START, None)` 为入口节点挂接只读入口，再逐个 `attach_node` 登记用户节点，`attach_edge` / `attach_branch` 把声明表转成运行时连接。编译产物本身不保存某次运行的中间通道值——通道在每次 loop 开始时由通道表新建。

```
**`site_packages/langgraph/graph/state.py · 第 1359–1388 行`（真实源码）**

```python
        compiled = CompiledStateGraph[StateT, ContextT, InputT, OutputT](
            builder=self,
            schema_to_mapper={},
            context_schema=self.context_schema,
            nodes={},
            channels={
                **self.channels,
                **self.managed,
                START: EphemeralValue(self.input_schema),
            },
            input_channels=START,
            stream_mode="updates",
            output_channels=output_channels,
            stream_channels=stream_channels,
            checkpointer=checkpointer,
            interrupt_before_nodes=interrupt_before,
            interrupt_after_nodes=interrupt_after,
            auto_validate=False,
            debug=debug,
            store=store,
            cache=cache,
            node_error_handler_map=node_error_handler_map,
            name=name or "LangGraph",
            stream_transformers=transformers,
        )
        compiled._serde_allowlist = serde_allowlist

        compiled.attach_node(START, None)
        for key, node in self.nodes.items():
            compiled.attach_node(key, node)
```
```

这段构造中值得注意的是通道集合：`**self.channels, **self.managed, START: EphemeralValue(self.input_schema)`。START 通道是临时通道，只承载本次输入，不进入最终状态快照；managed 通道由引擎派生。`attach_node` 内部为每个节点计算 `output_keys` 集合，节点返回 dict 或 Command 时只保留集合内的键——第 1 章提到的未知字段丢弃，在这一层就被过滤一遍，归并层再兜底一次。attach 阶段还把节点函数包成 PregelNode，绑定它读取哪些通道、写入哪些通道、订阅哪些触发源；这些绑定是静态的，运行时不再反复解析声明表。

```
**`site_packages/langgraph/pregel/_loop.py · 第 679–740 行`（真实源码）**

```python
    def tick(self) -> bool:
        """Execute a single iteration of the Pregel loop.

        Returns:
            True if more iterations are needed.
        """
        if self._put_checkpoint_error is not None:
            raise self._put_checkpoint_error

        # check if iteration limit is reached
        if self.step > self.stop:
            self.status = "out_of_steps"
            # stream the checkpoint the last step saved, as a tick that runs would
            self._prepare_tasks_and_emit_checkpoint()
            return False

        self._prepare_tasks_and_emit_checkpoint()

        # if no more tasks, we're done
        if not self.tasks:
            self.status = "done"
            return False

        # if there are pending writes from a previous loop, apply them
        if self._reapplies_pending_writes and self.checkpoint_pending_writes:
            self._reapply_writes_to_succeeded_nodes(self.tasks)
            self._resume_error_handlers_if_applicable()

        # before execution, check if we should interrupt
        if self.interrupt_before and should_interrupt(
            self.checkpoint, self.interrupt_before, self.tasks.values()
        ):
            self.status = "interrupt_before"
            raise GraphInterrupt()

        # stop before running the next tasks if a drain was requested. after
        # the breakpoint check: a resume passes the next step's breakpoints,
        # so draining in front of one would skip it. a subgraph that doesn't
        # save as it goes (checkpointer=False, or durability="exit") finishes
        # and its parent drains instead: a resume reruns the parent's node,
        # which would repeat that subgraph's steps, and those of any subgraph
        # the node called before it
        if (
            self.control is not None
            and self.control.drain_requested
            and not (
                self.is_nested
                and (self.checkpointer is None or self.durability == "exit")
            )
        ):
            self.status = "draining"
            return False

        # produce debug output
        self._emit("tasks", map_debug_tasks, self.tasks.values())

        # print output for any tasks we applied previous writes to
        for task in self.tasks.values():
            if task.writes:
                self.output_writes(task.id, task.writes, cached=True)

        return True
```
```

PregelLoop 的 `tick` 对应一个超步的驱动：先检查上次落 checkpoint 是否有错误；再判断 `step > stop`，超限置状态 `out_of_steps` 并返回 False；`_prepare_tasks_and_emit_checkpoint` 准备本超步任务并发 checkpoint 事件；任务为空则置 `done`；接着复用上一循环的 pending writes、检查 interrupt_before 静态断点、处理 drain 请求；最后产出 tasks 级 debug 事件并把缓存写入回吐。`tick` 返回 True 表示还需要继续下一超步。mini 的 `_execute` 主循环里对应的是 `while pending_tasks:` 循环体：检查 recursion limit、固定快照、并发执行、归并、计算下一超步任务、`step += 1`。

loop 的初始化阶段由 `_first` 完成：它先清理 DeltaChannel 临时写入与已记录任务 id，再根据 checkpoint 是否已有版本、config 标志、输入是否为 None 或 Command 判断本次是全新运行、中断恢复还是时间旅行；全新运行把输入折叠进通道，恢复场景从检查点还原通道与 pending 任务。这一区分决定了缺输入时走哪条分支，也决定了 resume 值注入到哪些挂起任务。mini 把这部分逻辑压缩在 `_execute` 开头的 input 分支里：Command 输入走 resume，None 输入从检查点恢复，dict 输入先折叠再算初始任务。

```
**`site_packages/langgraph/pregel/_algo.py · 第 293–322 行`（真实源码）**

```python
    # Group writes by channel
    pending_writes_by_channel: dict[str, list[Any]] = defaultdict(list)
    for task in tasks:
        for chan, val in task.writes:
            if chan in (
                NO_WRITES,
                PUSH,
                RESUME,
                INTERRUPT,
                RETURN,
                ERROR,
                ERROR_SOURCE_NODE,
            ):
                pass
            elif chan in channels:
                pending_writes_by_channel[chan].append(val)
            else:
                logger.warning(
                    f"Task {task.name} with path {task.path} wrote to unknown channel {chan}, ignoring it."
                )

    # Apply writes to channels
    updated_channels: set[str] = set()
    for chan, vals in pending_writes_by_channel.items():
        if chan in channels:
            if channels[chan].update(vals) and next_version is not None:
                checkpoint["channel_versions"][chan] = next_version
                # unavailable channels can't trigger tasks, so don't add them
                if channels[chan].is_available():
                    updated_channels.add(chan)
```
```

`apply_writes` 是写屏障的实现。任务先按 path 排序保证确定性，然后把所有任务的 writes 按通道分组：保留通道名属于引擎保留位（NO_WRITES、PUSH、RESUME、INTERRUPT 等）的写动作单独处理；通道存在的进入 `pending_writes_by_channel`；通道不存在的记 warning 并忽略。分组完成后逐通道调用 `update(vals)`，通道更新成功且可用时加入 `updated_channels`。LastValue 的单写保护、reducer 的折叠都发生在这个循环里——这再次印证第 1 章的结论：冲突报错在归并阶段，不在任务执行阶段。未被本步更新的可用通道还会收到一次空序列写入以推进版本号；若本步更新通道与触发关系都不相交，视为最后一个超步，通知各通道 `finish`。

版本号机制与触发判断紧密相关：每个通道记录自己当前值的版本，任务触发时记下读到的版本；归并时通道被写入才产生新版本，下一超步只由版本发生变化的通道反推触发节点。空序列写入用于让未更新通道也推进版本，避免陈旧订阅被反复触发；`finish` 通知则让 Topic 这类发布订阅通道在图结束时释放积压状态。mini 不维护版本号，触发判断简化为“完成任务的边与分支直接触发”，在单进程、单线程归并的条件下语义等价，但不具备真实侧按版本裁剪订阅的优化能力。

下一超步任务由 `prepare_next_tasks` 准备：先从 TASKS 通道取出 PUSH 任务（Send 扇出），再根据 `updated_channels` 与 `trigger_to_nodes` 反推被触发的 PULL 节点；若没有更新通道信息，则退化为遍历全部进程。每个候选经 `prepare_single_task` 包装成可执行任务，任务携带自己的输入、触发器、重试与缓存策略。mini 侧对应 `_advance`：遍历本超步完成任务，普通边与汇合边按完成集合判断触发，条件边实时求值 path，Command.goto 直接派发生成任务。

任务准备阶段的一个关键不变量是：PULL 任务是否触发，只取决于它订阅的通道在本步是否被更新；未被更新的通道不会重复拉起订阅节点。汇合边对应的节点需要等待所有起点任务完成，调度器在完成集合补齐后才派发它。PUSH 任务则不依赖通道订阅，直接由 pending Send 列表生成。这套触发机制保证了超步之间不会出现“幽灵任务”，也解释了 reducer 字段被写入后哪些订阅节点会被唤醒、哪些不会。

```
**`mini_langgraph/graph.py · 第 701–728 行`（mini 内核）**

```python
        while pending_tasks:
            if step >= limit:
                raise GraphRecursionError(
                    f"Recursion limit of {limit} reached without hitting a stop condition. "
                    "You can increase the limit by setting the `recursion_limit` config key."
                )
            snapshot = self._snapshot(channels)

            # interrupt_before：这些任务不执行，直接以 pending 状态停下。
            # 已经在该断点停过一次的任务（static_halted=True）在续跑时要放行，否则永远卡在断点。
            halt = [t for t in pending_tasks if t.name in self.interrupt_before and not t.static_halted]
            if halt:
                for t in pending_tasks:
                    if t.name in self.interrupt_before:
                        t.static_halted = True
                if saver is not None:
                    parent_id = self._save_checkpoint(channels, tid, ns, parent_id, step - 1, "loop", pending_tasks)
                break
            run_tasks = [t for t in pending_tasks if t not in halt]
            for t in run_tasks:
                t.static_halted = False

            # 并发执行本超步任务（结果按任务顺序归并，保证确定性）
            if len(run_tasks) > 1:
                with ThreadPoolExecutor(max_workers=min(len(run_tasks), 8)) as pool:
                    results = list(pool.map(lambda t: self._run_task(t, snapshot, config, context, channels), run_tasks))
            else:
                results = [self._run_task(run_tasks[0], snapshot, config, context, channels)]
```
```

mini 主循环把 BSP 屏障压缩成几行：`step >= limit` 时抛 recursion limit 错误；`snapshot = self._snapshot(channels)` 在并发执行前固定快照；多任务时用 `ThreadPoolExecutor` 的 `map` 并发跑，单任务直接调用；`map` 的结果顺序与任务顺序一致，保证归并确定性。快照只在超步开始取一次，节点函数内读不到其他任务本步的写入，这就是读屏障。真实侧并发由 PregelRunner 调度，快照读取通过 `local_read` 在任务侧完成，屏障语义相同，实现复杂度更高。

归并段在 mini 里把本超步完成任务的更新按 key 收集到 `per_key_writes`：只收集通道表中存在的 key；随后 `channels[k].update(vals)` 逐通道折叠。interrupt 任务不进入 completed，其写入不参与普通归并。归并之后才生成 `snapshot_after`，交给 `_advance` 计算下一超步任务——下一超步看到的是归并后的状态，而不是某个任务的中间结果。

### 四、动手验证

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_03
```

对应 demo 为 `demos/demo_03_compile_superstep.py`，快照为 `outputs/expected/demo_03_compile_superstep.txt`。

| 用例 | 快照结果（mini 与 real 一致） | 说明 |
| --- | --- | --- |
| BSP 快照语义 | `{"seen": ["a 读到 x=0", "b 读到 x=0", "c 读到 x=1"], "x": 1}` | a、b 同超步读旧值 0；汇合节点 c 读归并后值 1 |
| values 快照条数 | 3 条 | 第 0 条为输入态，之后每超步一条 |
| 快照序列 | `[{"seen": [], "x": 0}, {"seen": ["a 读到 x=0", "b 读到 x=0"], "x": 1}, {"seen": ["a 读到 x=0", "b 读到 x=0", "c 读到 x=1"], "x": 1}]` | 逐超步累积，reducer 字段只增不删 |
| 重复 invoke | 两次结果相同，结果 `{"seen": ["a 读到 x=0", "b 读到 x=0", "c 读到 x=1"], "x": 1}` | 无 checkpointer，产物不残留内部状态 |
| 缺输入 key | `{"seen": ["node 不读输入"], "x": 1}` | 缺失字段保持通道初态，不报错 |

recursion_limit 计量口径：mini 与真实都按超步计数，达到上限抛 `GraphRecursionError: Recursion limit of 5 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.`（demo_23 展开）。values 流的第 0 条是输入态快照，不要把它误算成一个超步；demo_03 共两个超步，因此加上输入态共 3 条快照。

缺输入 key 的语义需要单独说明：输入 dict 只把存在于通道表的 key 折叠进去，其余 key 直接忽略；通道表里有而输入没给的字段保持 MISSING 初态，节点若不读它就不会触发 EmptyChannelError。这与“schema 必填校验”是两套机制——LangGraph 运行时不做输入必填检查，类型层面的必填只在 schema 定义与 JSON Schema 生成时体现。

反过来，节点也不应在同一超步读取尚未产生的字段：快照是超步开始时固定的，本超步其他任务刚写入的字段对它不可见；需要读取聚合结果的节点必须排在后续超步，通常通过汇合边等待上游全部完成。判断一个节点应该放在并行分支还是汇合节点，就看它依赖的是输入旧值还是上游归并结果：前者放并行分支，后者放汇合节点。

不改快照的小实验：在 `BspState` 里把 `seen` 改成 LastValue 类型，观察并行两节点同超步写 `seen` 时是否触发第 1 章的冲突错误；再把 `a`、`b` 之间加一条边使其串成两超步，对比 c 读到的值变化。还可以把 `recursion_limit` 调到 1，观察在第二个超步前抛出的 GraphRecursionError。

### 五、自测题与答案

1. 同一超步内并行的两个节点，为什么读不到对方本步刚写入的状态？
答：超步开始时快照固定，所有任务只读这份旧快照；写入先作为 pending writes 暂存，超步结束经 `apply_writes` 归并进通道后，才对下一超步可见。

2. `stream_mode="values"` 的快照条数与超步数是什么关系？
答：values 流在输入态先产出一条快照，之后每完成一个超步产出一条；demo_03 两个超步共 3 条快照，条数等于超步数加一。

3. `recursion_limit` 限制的是节点调用次数还是超步次数？达到上限抛什么异常？
答：限制超步次数；达到上限抛 `GraphRecursionError`，文案提示可通过 config 的 `recursion_limit` 键调高。

4. 没有配置 checkpointer 时，同一个编译图对象连续两次 invoke，内部状态为什么不会累积？
答：通道实例在每次 loop 开始时由通道表新建，编译产物只保存声明与策略，不保存运行中的中间通道值；因此重复 invoke 结果一致。checkpointer 才是跨 invoke 持久化状态的位置。

5. 节点返回 dict 中包含 schema 没有的 key，归并阶段会发生什么？
答：该 key 不进入 `per_key_writes`（mini）或 `pending_writes_by_channel`（real）；真实侧记一条 unknown channel warning，mini 静默忽略，不抛错，也不影响其他字段归并。

## 第 4 章 Command 与 Send

普通边与条件边描述的是静态结构，Command 与 Send 则在运行时改写控制流：Command 让节点在返回值里同时携带状态更新与跳转目标；Send 把自定义负载直接投递到目标节点，是 map-reduce 扇出的基础。本章讲清两者的合法出口、任务形态与失败路径。

### 一、本章目标与前置

读完本章应当能够回答下列问题：`Command(update=..., goto=...)` 如何替代该节点的普通出边；`goto` 接收单目标与多目标的差别；Command 作为图输入（resume）有什么入口约束；Send 为什么只能从条件边 path 返回；节点直接返回 Send 列表会抛什么错误；每个 Send 任务在 updates 流里占几条。

前置：第 2 章条件边与 BranchSpec、第 3 章超步归并与任务调度。Command 的 resume 语义与 interrupt 挂起恢复相关（第 8 章展开），本章只明确“Command 作为输入必须带 resume”这一约束。

接口上要区分两个方向：**作为节点返回值**，Command 携带 update 与 goto，引擎在任务归并时解析；**作为 invoke/stream 的输入**，Command 携带 resume，用于唤醒挂起任务。Send 不是返回值类型，它是条件边 path 的返回元素，一个 Send 生成一个 PUSH 任务。

理解这一章还需要把任务分成两类：PULL 任务由边触发，读取当前状态快照；PUSH 任务由 Send 触发，携带独立输入，目标节点读到的不是父图快照而是 Send 的 arg。两类任务在同一超步内可以并存，但归并都回到父图通道表。Command.goto 派生出的后继既可以是 PULL 目标，也可以是 Send 形式的 PUSH 目标，`_targets_from` 要分别处理这两种形态。

从控制流演进看，普通边解决的是“确定后继”，条件边解决的是“按状态选后继”，Command 解决的是“节点自己决定后继并同时落地更新”，Send 解决的是“把同一份流程复制到多条数据分片上并行”。四者叠加覆盖了图编排中常见的跳转、分叉、扇出与回传场景。学习时要特别留意合法出口：控制指令与普通状态更新的边界由引擎在任务返回值校验处划定，越界使用会在归并或分支解析阶段报错，而不是在节点函数内部直接失败。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Command | 节点返回值中的控制指令：update 状态更新、goto 跳转目标、resume 恢复值、graph 目标图 | mini `types.py: Command`；real `types.py: Command` |
| goto | Command 的跳转目标，可为节点名、Send 或其序列；给出 goto 后普通边与条件边不再求值 | mini `graph.py: _targets_from`；real `pregel/_algo.py` 任务分发 |
| Send | 扇出负载：把 arg 作为自定义输入投递给目标节点，一个 Send 生成一个 PUSH 任务 | mini `types.py: Send`；real `types.py: Send` |
| PUSH / PULL 任务 | PUSH 任务由 Send 投递，携带自定义输入；PULL 任务由边触发，读取当前状态快照 | mini `graph.py: _Task`；real `pregel/_algo.py: prepare_next_tasks` |
| prepare_push_task_send | 按 TASKS 通道里的 Send 逐个构造可执行任务的算法函数 | mini `graph.py: _new_task`；real `pregel/_algo.py: prepare_push_task_send` |
| 任务 id | 任务的唯一标识；mini 为 `task-NNN` / `send-NNN`，真实为派生 uuid/xxhash 串 | mini `graph.py: _new_task`；real `pregel/_algo.py: task_id_func` |
| InvalidUpdateError（返回值） | 节点返回既非 dict 也非 Command 的非法值时抛出，文案 `Expected dict, got ...` | mini `graph.py: _run_task`；real `graph/state.py: attach_node` 输出封装 |

### 三、真实源码逐段讲解

```
**`site_packages/langgraph/types.py · 第 864–899 行`（真实源码）**

```python
    def __init__(
        self,
        /,
        node: str,
        arg: Any,
        *,
        timeout: float | timedelta | TimeoutPolicy | None = None,
    ) -> None:
        """
        Initialize a new instance of the `Send` class.

        Args:
            node: The name of the target node to send the message to.
            arg: The state or message to send to the target node.
            timeout: Optional timeout policy for this specific pushed task. A
                number or `timedelta` is treated as a hard `run_timeout`.
        """
        self.node = node
        self.arg = arg
        self.timeout = TimeoutPolicy.coerce(timeout)

    def __hash__(self) -> int:
        return hash((self.node, self.arg, self.timeout))

    def __repr__(self) -> str:
        if self.timeout is None:
            return f"Send(node={self.node!r}, arg={self.arg!r})"
        return f"Send(node={self.node!r}, arg={self.arg!r}, timeout={self.timeout!r})"

    def __eq__(self, value: object) -> bool:
        return (
            isinstance(value, Send)
            and self.node == value.node
            and self.arg == value.arg
            and self.timeout == value.timeout
        )
```
```

`Send` 只有三个字段：`node`（目标节点名）、`arg`（投递负载）、`timeout`（该 PUSH 任务的可选超时策略，缺省用目标节点策略）。构造时 timeout 经 `TimeoutPolicy.coerce` 规整；`__hash__` 与 `__eq__` 基于 node、arg、timeout 计算，`__repr__` 输出 `Send(node='work', arg={'n': 1})`——快照里看到的 Send 字符串就是这个 repr。Send 的 arg 不经过父图 state schema：目标节点收到的是 arg 本身，这正是扇出时每个任务携带独立分片输入的机制。因为 arg 是任意对象，map-reduce 的分片可以是字典、编号列表项，而不必符合父图状态结构；汇总阶段再由目标节点把各自结果写回 reducer 字段。

```
**`site_packages/langgraph/types.py · 第 906–953 行`（真实源码）**

```python
class Command(Generic[N], ToolOutputMixin):
    """One or more commands to update the graph's state and send messages to nodes.

    Args:
        graph: Graph to send the command to. Supported values are:

            - `None`: the current graph
            - `Command.PARENT`: closest parent graph
        update: Update to apply to the graph's state.
        resume: Value to resume execution with. To be used together with [`interrupt()`][langgraph.types.interrupt].
            Can be one of the following:

            - Mapping of interrupt ids to resume values
            - A single value with which to resume the next interrupt
        goto: Can be one of the following:

            - Name of the node to navigate to next (any node that belongs to the specified `graph`)
            - Sequence of node names to navigate to next
            - `Send` object (to execute a node with the input provided)
            - Sequence of `Send` objects
    """

    graph: str | None = None
    update: Any | None = None
    resume: dict[str, Any] | Any | None = None
    goto: Send | Sequence[Send | N] | N = ()

    def __repr__(self) -> str:
        # get all non-None values
        contents = ", ".join(
            f"{key}={value!r}" for key, value in asdict(self).items() if value
        )
        return f"Command({contents})"

    def _update_as_tuples(self) -> Sequence[tuple[str, Any]]:
        if isinstance(self.update, dict):
            return list(self.update.items())
        elif isinstance(self.update, (list, tuple)) and all(
            isinstance(t, tuple) and len(t) == 2 and isinstance(t[0], str)
            for t in self.update
        ):
            return self.update
        elif keys := get_cached_annotated_keys(type(self.update)):
            return get_update_as_tuples(self.update, keys)
        elif self.update is not None:
            return [(ROOT, self.update)]
        else:
            return []
```
```

`Command` 的字段为 `graph`、`update`、`resume`、`goto`：`graph=None` 表示当前图，`Command.PARENT` 表示最近父图；`update` 接受 dict、二元组序列或可解析的对象；`resume` 仅作为图输入时生效；`goto` 可以是节点名、Send、或它们的序列。`_update_as_tuples` 把 update 统一展开成 `(key, value)` 序列，供 attach_node 的输出键过滤使用。Command 作为节点返回值时，引擎先解析其 update 归并进状态，再按 goto 派发后继；一旦 goto 生效，该节点静态登记的普通边与条件边不再求值。`graph=Command.PARENT` 用于子图把命令上抛给父图，mini 不实现这条跨图通道，只保留字段位置。

Command 的 update 与普通 dict 返回在归并前走同一套输出键过滤，但 Command 还要额外解析 goto 目标：字符串目标必须是已登记节点（END 除外），Send 目标必须给出存在的节点，序列形态会被逐项展开。若 update 不是 dict 也不是可序列化对象，真实侧在展开元组时落到 ROOT 通道或报错；mini 侧要求 `upd` 必须是 Mapping，否则抛 `InvalidUpdateError: Expected dict, got ...`。这意味着节点返回 Command 时，update 字段应优先用 dict，避免把整个数据对象塞进 ROOT 通道。goto 为空序列时等价于只做更新、不跳转，普通边照常求值。

```
**`site_packages/langgraph/pregel/_algo.py · 第 938–1000 行`（真实源码）**

```python
def prepare_push_task_send(
    task_path: tuple[str, tuple],
    # (PUSH, parent task path)
    task_id_checksum: str | None,
    *,
    checkpoint: Checkpoint,
    checkpoint_id_bytes: bytes,
    pending_writes: list[PendingWrite],
    channels: Mapping[str, BaseChannel],
    managed: ManagedValueMapping,
    config: RunnableConfig,
    step: int,
    stop: int,
    for_execution: bool,
    store: BaseStore | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    manager: None | ParentRunManager | AsyncParentRunManager = None,
    cache_policy: CachePolicy | None = None,
    retry_policy: Sequence[RetryPolicy] = (),
    parent_ns: str,
    task_id_func: _TaskIDFn,
    processes: Mapping[str, PregelNode],
) -> PregelTask | PregelExecutableTask | None:
    if len(task_path) == 2:
        # SEND tasks, executed in superstep n+1
        # (PUSH, idx of pending send)
        idx = cast(int, task_path[1])
        if not channels[TASKS].is_available():
            return
        sends: Sequence[Send] = channels[TASKS].get()
        if idx < 0 or idx >= len(sends):
            return
        packet = sends[idx]
        if not isinstance(packet, Send):
            logger.warning(
                f"Ignoring invalid packet type {type(packet)} in pending sends"
            )
            return

        if packet.node not in processes:
            logger.warning(f"Ignoring unknown node name {packet.node} in pending sends")
            return
        # find process
        proc = processes[packet.node]
        proc_node = proc.node
        if proc_node is None:
            return
        # create task id
        triggers = PUSH_TRIGGER
        checkpoint_ns = (
            f"{parent_ns}{NS_SEP}{packet.node}" if parent_ns else packet.node
        )
        task_id = task_id_func(
            checkpoint_id_bytes,
            checkpoint_ns,
            str(step),
            packet.node,
            PUSH,
            str(idx),
        )
    else:
        logger.warning(f"Ignoring invalid PUSH task path {task_path}")
        return
```
```

`prepare_push_task_send` 处理 PUSH 路径的 Send 任务：任务 path 形如 `(PUSH, idx)`，从 TASKS 通道取出第 idx 个 Send；通道不可用、idx 越界、包类型不是 Send、目标节点未登记，都安全跳过并记 warning。随后按目标节点构造 PregelNode 引用，派生 checkpoint 命名空间 `parent_ns/节点名`，再经 `task_id_func` 生成任务 id；metadata 记录 langgraph_step、langgraph_node、langgraph_triggers、langgraph_path、langgraph_checkpoint_ns。每个 Send 独立构造任务、独立输入，这就是 updates 流里一个 Send 一条记录的原因。真实任务 id 由 checkpoint 版本选择 uuid5 或 xxhash 派生，mini 用计数器生成 `send-NNN`，属于已记录的 id 格式差异。

任务分发的入口在 `prepare_single_task`：它按任务 path 第一段判断去向——`PUSH` 且最后一段是 Call 对象走 `prepare_push_task_functional`（函数式推送），普通 `PUSH` 走 `prepare_push_task_send`，其余是 PULL 任务。这一分发保证 Send、函数调用、普通边三类推送在任务准备阶段就被分开，各自构造合适的输入、触发器与 metadata。mini 没有 Call 形态，只区分带 payload 的 PUSH 与不带 payload 的 PULL。

任务 id 与命名空间是排查并发扇出问题的两个关键字段：真实侧 task_id 由 checkpoint 字节、命名空间、步号、节点名、触发类型和序号共同派生，保证同一超步多个 Send 任务 id 互不相同；metadata 里的 langgraph_path 记录任务来源链路，便于在追踪与调试时定位是哪条边、哪次扇出产生了该任务。mini 用全局计数器生成 id，命名空间只记录父层，缺少派生哈希与链路路径字段，但任务在 updates 流中的独立性与真实一致：每个 PUSH 任务单独形成一条更新事件，互不合并。

mini 的 `Send` 是只有 `node`、`arg` 两字段的 dataclass，没有 timeout；`Command` 字段与真实对齐为 graph、update、resume、goto，`resume` 缺省用内部哨兵 `_NO_RESUME` 区分“未传 resume”与“传了 None”。repr 只拼接非默认字段，与真实行为一致。mini 不实现 `Command.PARENT` 跨图跳转，只保留字段位置。

Command 的 resume 语义在类型层与 update/goto 分开：作为图输入时，引擎只读取 resume，update 与 goto 不生效；作为节点返回值时，引擎只读取 update 与 goto，resume 不生效。真实侧 resume 可以是中断 id 到恢复值的映射，也可以是单个恢复值；mini 按单值或 id 字典两种情形注入挂起任务。正因为两个方向复用同一个 Command 类型，接口层用哨兵与分支判断避免把返回值命令误当恢复命令，这也是“Command 作为输入必须带 resume”这一约束的来源。

```
**`mini_langgraph/graph.py · 第 495–515 行`（mini 内核）**

```python
    def _resolve_branch_output(self, key: Any, br: Branch) -> list:
        """把条件边返回值解析成 [str | Send] 列表。"""
        out = key if isinstance(key, (list, tuple)) else [key]
        resolved: list = []
        for item in out:
            if isinstance(item, Send):
                resolved.append(item)
            elif isinstance(item, str):
                if br.path_map is not None:
                    if item not in br.path_map:
                        raise InvalidUpdateError(
                            f"Branch from {br.source!r} returned {item!r}, which is not in path_map {sorted(br.path_map)}."
                        )
                    resolved.append(br.path_map[item])
                else:
                    resolved.append(item)
            elif item == END:
                resolved.append(END)
            else:
                raise InvalidUpdateError(f"Invalid branch return value: {item!r}")
        return resolved
```
```

mini 的 `_resolve_branch_output` 把条件边返回值规整成 `[str | Send]` 列表：Send 原样保留；字符串在有 path_map 时查映射，键不在 map 里抛 `Branch from ... returned ..., which is not in path_map ...`；END 保留；其余类型抛 `Invalid branch return value`。这解释了 Send 的合法出口：**它只能出现在条件边 path 的返回序列里**。节点函数本身的返回值由 `_run_task` 校验：None、Command、dict 为合法，其余抛 `InvalidUpdateError: Expected dict, got ...`；直接返回 Send 列表时，列表既不是 dict 也不是 Command，因此落在这条错误分支。

节点返回值的校验顺序值得对照源码看：先判 None，归为空更新；再判 Command，抽出 update 与 goto；再判 Mapping，转成普通更新字典；都不命中才抛 Expected dict。真实侧的校验位置在任务调用与结果封装阶段，除了 dict/Command，还接受部分可序列化为更新的对象；mini 只认这三种。返回 Command 时，update 若不是 Mapping 也会被当作非法值抛出，文案与普通非法返回一致。理解这个顺序后，排障时看到 `Expected dict, got [Send(...)]`，就知道问题出在节点返回值类型，而不是边或通道配置。

### 四、动手验证

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_04
```

对应 demo 为 `demos/demo_04_command_send.py`，快照为 `outputs/expected/demo_04_command_send.txt`。

| 用例 | 快照结果（mini 与 real 一致） | 说明 |
| --- | --- | --- |
| Command 单目标 | `{"log": ["router", "left"], "route": "x"}` | update 先归并，goto 到 left；right 不执行 |
| Command 多目标 | `{"log": ["p1", "p2"], "route": "x"}` | goto 列表派发两个后继，同超步并行 |
| Send 扇出 invoke | `{"items": ["v1", "v2", "v3"]}` | 三个 work 任务的结果经 reducer 汇总 |
| Send updates 条数 | 3 条：`[{"work": {"items": ["v1"]}}, {"work": {"items": ["v2"]}}, {"work": {"items": ["v3"]}}]` | 每个 Send 任务在 updates 流单独一条 |
| 非法返回值 | `InvalidUpdateError: Expected dict, got [Send(node='work', arg={'n': 1})]` | 节点直接返回 Send 列表被拒 |

Command 作为图输入的入口约束：若输入是 Command 且未设置 resume（mini 哨兵 `_NO_RESUME`），抛 `Command passed as graph input must set resume=<value>; use Command(update=..., goto=...) only as a node return value.`；没有 checkpointer 时也不能用 resume 恢复。这两条与 interrupt 挂起流程配套，本章只需记住：**update/goto 是返回值语义，resume 是输入语义，二者不能混用**。

多目标 goto 与 Send 扇出的差别也要分清：`goto=["p1", "p2"]` 派发的 PULL 任务共享当前状态快照；Send 列表派发的 PUSH 任务各自携带独立 arg。前者是状态分叉并行，后者是数据分片并行；汇总都回到父图 reducer 字段。

失败路径上还有两类容易混淆的情况：一是 path 函数返回了不在 path_map 中的字符串，真实与 mini 都会在分支解析阶段报错，提示返回值不在映射集合内；二是 Send 的目标节点未登记，真实侧在任务准备阶段记 warning 并跳过该 Send，mini 侧在 `_advance` 阶段抛 `InvalidUpdateError: Send target ... not found in graph.`。两类错误都发生在节点之外，排障时应先看更新事件里任务名是否生成，再回到边或 Send 构造处检查。

Send 扇出的输入独立性还体现在状态隔离：每个 work 任务读到的是自己的 `arg`，不会读到其他分片的 `n`；任务之间共享的只有父图 reducer 字段的归并结果。若某个分片任务需要读取父图累积状态，应通过普通状态字段在归并后传递，而不是依赖 Send arg 携带全局快照。Command 与 Send 混用在同一个 goto 序列里也是合法的：序列中字符串生成 PULL 任务，Send 生成 PUSH 任务，两者在同一超步调度，归并到同一通道表。

不改快照的小实验：把 `_build_cmd_multi` 的 goto 改成单个节点名，观察 `log` 里后继条目数；再把条件边 path 返回的 Send 列表改成混合 `[Send("work", {"n": 1}), "work"]`，观察字符串目标与 Send 目标在同一超步的任务形态。

### 五、自测题与答案

1. 节点返回 `Command(update={"log": ["router"]}, goto="left")` 后，该节点登记的普通出边还会求值吗？
答：不会。goto 生效后，引擎按 Command.goto 派发后继，静态登记的普通边与条件边不再求值；update 先作为状态更新归并。

2. `Command(goto=["p1", "p2"])` 会产生几个后继任务？它们在什么粒度上并行？
答：两个后继任务，在同一超步内并行执行，各自读取归并后的状态快照；两者的写入在超步结束统一归并。

3. Send 为什么只能从条件边 path 返回？节点直接返回 Send 列表会怎样？
答：Send 由条件边解析器识别为 PUSH 负载；节点返回值只接受 None、Command、dict。节点直接返回 Send 列表会抛 `InvalidUpdateError: Expected dict, got [Send(...)]`。

4. 条件边扇出三个 Send，`stream_mode="updates"` 会收到几条更新？invoke 的最终状态如何汇总？
答：每个 Send 任务单独一条 updates 记录，共三条；最终状态由各任务返回 dict 经通道 reducer（如 `operator.add`）折叠汇总，结果 `{"items": ["v1", "v2", "v3"]}`。

5. mini 与真实在 Send 任务 id 格式上有什么差异？
答：mini 用计数器生成 `task-NNN` / `send-NNN`；真实由 checkpoint 版本选择 uuid5 或 xxhash 派生任务 id，格式不同，但任务语义、独立输入与独立 updates 记录一致。

## 第 5 章 子图

编译后的图可以作为父图的一个节点被调用，这是 LangGraph 分层编排的基本手段。本章讲清子图挂载方式、父子 schema 的同名 key 透传与过滤、子图内部条件边、命名空间，并对照 mini 与真实在 checkpointer 共享、namespace 写入上的已知差异，最后给出什么时候应当拆子图的工程判断。

### 一、本章目标与前置

读完本章应当能够回答下列问题：把编译后的子图传给父图 `add_node` 走的是什么接口；父图有而子图 schema 没有的字段会不会进入子图；子图内部条件边对父图是否透明；真实侧父子图通过什么对接通道与命名空间；mini 子图在 checkpointer 与 namespace 上的简化是什么。

前置：第 2 章 add_node 的动作形式、第 3 章编译产物复用、第 4 章 Command/Send。子图是理解后续多智能体 supervisor、plan-execute 等编排形态的基础。

工程上要区分两个层面：**挂载层面**，父图把编译图当成一个可调用动作，调用时传入父状态；**运行层面**，真实侧子图有自己的 Pregel 循环、自己的通道视图与 checkpoint 命名空间，父图通过 namespace 找到对应子图；mini 子图直接在父图执行栈内调用 `invoke`，不建独立命名空间。

还要理解 schema 对接的三层过滤：父图状态在传给子图节点前，按子图输入 schema 选字段；子图内部通道只持有子 schema 字段；子图返回的更新再按父图通道表过滤后归并回父状态。同名 key 在三层之间透传，父图私有字段在子图更新里被剔除。这层过滤与 attach_node 的 output_keys 机制同源，区别只是作用在父子两个 schema 之间。

从工程组织看，子图把一段流程的状态模型、节点编排、重试与观测策略封装成自洽单元：父图只面对子图的输入输出契约，不必知道内部用了几个节点、走了哪条分支。这种封装带来复用与演进便利，但也引入一层状态映射成本；当父子 schema 几乎完全一致、流程也只被调用一次时，这层封装的收益有限。本章快照用一个成本评审流程演示：父图负责准备材料，子图内部按档位分流核算或复核，最后把轨迹写回父图 reducer 字段。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 子图（subgraph） | 编译后的 CompiledStateGraph，作为父图 add_node 的动作被调用 | mini `graph.py: _call_node`；real `graph/state.py: add_node` |
| schema 差集 | 父 state 与子 state 字段不一致的部分：同名 key 透传，子图未知 key 不进入子图更新 | mini `graph.py` 节点输入过滤；real `graph/state.py: attach_node` 输出键过滤 |
| 命名空间（namespace） | checkpoint 中子图状态的隔离路径，形如 `父任务/子图节点` 层级 | mini `graph.py: checkpoint_ns`；real `pregel/main.py: _resolve_parent_ns` |
| _subgraph_for_namespace | 真实侧按 checkpoint 命名空间反查对应子图 Pregel 的方法 | mini 无对应；real `pregel/main.py: Pregel._subgraph_for_namespace` |
| PregelTask | 状态快照中描述待执行任务的记录：id、name、path、error、interrupts、state、result | mini `types.py: PregelTask`；real `types.py: PregelTask` |
| StateSnapshot | `get_state()` 返回的快照：values、next、config、metadata、created_at、parent_config、tasks、interrupts | mini `types.py: StateSnapshot`；real `types.py: StateSnapshot` |
| 子图复用边界 | 拆子图的工程理由：团队边界、复用、独立演进、独立测试与独立流式观察 | 工程实践 |

### 三、真实源码逐段讲解

```
**`site_packages/langgraph/graph/state.py · 第 782–790 行`（真实源码）**

```python
        if not isinstance(node, str):
            action = node
            if isinstance(action, Runnable):
                node = action.get_name()
            else:
                node = getattr(action, "__name__", action.__class__.__name__)
            if node is None:
                raise ValueError(
                    "Node name must be provided if action is not a function"
```
```

真实侧 add_node 解析动作形式时，动作若为 Runnable 就取其运行名，否则从函数或类名推断。`CompiledStateGraph` 继承 Pregel，Pregel 实现 Runnable 接口，因此编译后的图天然满足动作类型，可直接 `add_node("sub", sub_compiled_graph)`。mini 侧在 `add_node` 里显式判断 `isinstance(action, CompiledStateGraph)`，在 `_call_node` 中识别到编译图时直接调用其 `invoke(node_input, None, context=context)`，两侧接口效果一致：父图节点函数位置换成编译图，对外仍是“输入 dict、输出 dict”。add_node 同时还接收普通函数、Runnable、带重试与缓存策略的节点规格；编译图作为动作时，父图节点上挂的 metadata、retry_policy 等策略在真实侧会作用于子图调用包装层，mini 不做策略透传。

子图节点在父图编译时被 attach 成一个普通 PregelNode：它的读取来源、写入通道由父子 schema 交集决定，它的出边就是父图声明给该节点的边。父图不会把子图内部的 START、END 暴露成自己的节点；子图内部中断、错误超时等策略作用于子图调用过程。设计父图边时，只需要关心子图节点的入口与出口，不能假设可以直接从父图连到子图内部某个节点，跨图定向只能通过 Command.goto 到 PARENT 或 namespace 状态操作实现。

```
**`site_packages/langgraph/pregel/main.py · 第 915–943 行`（真实源码）**

```python
    def _subgraph_for_namespace(
        self,
        config: RunnableConfig,
        checkpointer: BaseCheckpointSaver,
        *,
        for_update: bool = False,
    ) -> tuple[PregelProtocol, RunnableConfig] | None:
        """The subgraph a state method's namespaced config addresses, and the
        config to call it with, lending it `checkpointer`. `None` when the
        config is for this graph, or names no subgraph this graph declares or
        detects (such as one a tool invokes), so a read uses this graph's
        channels.

        Raises:
            ValueError: If `for_update` and the namespace names no such
                subgraph: this graph's nodes and channels would write the wrong
                state into it.
        """
        checkpoint_ns = config[CONF].get(CONFIG_KEY_CHECKPOINT_NS, "")
        if not checkpoint_ns or CONFIG_KEY_CHECKPOINTER in config[CONF]:
            return None
        recast = recast_checkpoint_ns(checkpoint_ns)
        for _, pregel in self.get_subgraphs(namespace=recast, recurse=True):
            return pregel, patch_configurable(
                config, {CONFIG_KEY_CHECKPOINTER: checkpointer}
            )
        if for_update:
            raise ValueError(f"Subgraph {recast} not found")
        return None
```
```

`_subgraph_for_namespace` 处理状态查询与更新时的子图定位：先读 config 里的 checkpoint_ns，ns 为空或 config 已直接指定 checkpointer 时返回 None；否则按命名空间在 `get_subgraphs(recurse=True)` 中找到对应 Pregel，并把父图 checkpointer 补进子图 config 返回。也就是说，真实父子图对接有两层：通道层面按同名 schema 字段透传，检查点层面靠 namespace 定位子图、共享父图 checkpointer。`_resolve_parent_ns` 则把 config 中的 namespace 串按分隔符拆成元组，根调用为 `()`，节点内发起的调用携带外层任务命名空间。这样状态历史里能按层级回溯到具体子图的某一步，流式事件也能按命名空间归到正确的作用域。

命名空间可以多层嵌套：父图节点挂子图、子图节点再挂子图时，namespace 逐级追加段名，`get_subgraphs(recurse=True)` 沿层级向下展开。子图被父图引用时，自己的输入 schema 决定它从父状态里取哪些字段，自己的输出 schema 决定哪些字段回写父状态；两者之外的字段在子图侧不可见。若子图返回了父图 schema 没有的 key，该 key 与普通未知 update key 一样在归并时丢弃；若父图没给子图某个必填 key，子图内部节点读取该通道时才会触发 EmptyChannelError，而不是在父子交接处报错。

```
**`site_packages/langgraph/types.py · 第 744–808 行`（真实源码）**

```python
class PregelTask(NamedTuple):
    """A Pregel task."""

    id: str
    name: str
    path: tuple[str | int | tuple, ...]
    error: Exception | None = None
    interrupts: tuple[Interrupt, ...] = ()
    state: None | RunnableConfig | StateSnapshot = None
    result: Any | None = None


class CacheKey(NamedTuple):
    """Cache key for a task."""

    ns: tuple[str, ...]
    """Namespace for the cache entry."""
    key: str
    """Key for the cache entry."""
    ttl: int | None
    """Time to live for the cache entry in seconds."""


@dataclass(weakref_slot=True, slots=True, frozen=True)
class PregelExecutableTask:
    name: str
    input: Any
    proc: Runnable
    writes: deque[tuple[str, Any]]
    config: RunnableConfig
    triggers: Sequence[str]
    retry_policy: Sequence[RetryPolicy]
    cache_key: CacheKey | None
    id: str
    path: tuple[str | int | tuple, ...]
    writers: Sequence[Runnable] = ()
    subgraphs: Sequence[PregelProtocol] = ()
    timeout: TimeoutPolicy | None = None


class StateSnapshot(NamedTuple):
    """Snapshot of the state of the graph at the beginning of a step."""

    values: dict[str, Any] | Any
    """Current values of channels."""
    next: tuple[str, ...]
    """The name of the node to execute in each task for this step."""
    config: RunnableConfig
    """Config used to fetch this snapshot."""
    metadata: CheckpointMetadata | None
    """Metadata associated with this snapshot."""
    created_at: str | None
    """Timestamp of snapshot creation."""
    parent_config: RunnableConfig | None
    """Config used to fetch the parent snapshot, if any."""
    tasks: tuple[PregelTask, ...]
    """Tasks to execute in this step. If already attempted, may contain an error."""
    interrupts: tuple[Interrupt, ...]
    """Interrupts that occurred in this step.

    When reading the latest state (`get_state` without a `checkpoint_id`), this
    contains only interrupts still waiting for an answer. When reading a specific
    checkpoint or state history, it contains the most recent interrupt each task
    raised in that step, including ones answered later in the same step.
    """
```
```

`PregelTask` 记录一次待执行任务的标识：id、name、path、error、interrupts、state、result；`StateSnapshot` 是超步开始时的状态快照：values 为当前通道值，next 为各任务要执行的节点名，config 用于取快照，metadata/created_at/parent_config 描述版本与来源，tasks 为该超步任务列表，interrupts 为本步中断。子图运行时，父图快照的 tasks 里挂载子图节点，子图内部任务通过命名空间路径区分；这也是真实侧 `get_state(subgraphs=True)` 能遍历父子两层任务的类型基础。mini 的 PregelTask、StateSnapshot 字段同名同构，只是没有命名空间层级。

```
**`mini_langgraph/graph.py · 第 407–425 行`（mini 内核）**

```python
    def _call_node(self, node: NodeSpec, node_input: Any, config: dict, context: Any, task_id: str) -> Any:
        fn = node.func
        if isinstance(fn, CompiledStateGraph):
            return fn.invoke(node_input, None, context=context)
        runtime = Runtime(context=context, store=self.store, stream_writer=get_stream_writer(),
                          config=config, task_id=task_id)
        try:
            sig = inspect.signature(fn)
        except (TypeError, ValueError):
            sig = None
        if sig is not None:
            params = list(sig.parameters)
            if len(params) >= 2:
                second = params[1]
                if second == "runtime":
                    return fn(node_input, runtime)
                if second == "config":
                    return fn(node_input, config)
        return fn(node_input)
```
```

mini 的 `_call_node` 先判断动作是否为编译图：是则直接 `fn.invoke(node_input, None, context=context)`，不走 Runtime 注入；否则按函数签名第二参数决定注入 runtime、config 还是都不注入。子图在父图执行栈内被调用，不另建 Pregel 循环，也不写独立 namespace；因此 mini 子图不共享父图 checkpointer（demo 提示明确标注），子图内部产生的 checkpoint 路径与父图不形成层级。这是 mini 为压缩内核规模做出的已知简化，真实侧子图有独立 loop、独立通道视图与 namespace 路径。

由此带来的行为差异要在使用时明确：真实侧挂了父图 checkpointer 时，子图内部的中断、恢复与历史回溯会落在同一检查点体系下，按命名空间区分；mini 里子图调用是一次普通 invoke，父图 checkpoint 里不会留下子图内部 pending 任务，跨子图时间旅行也不成立。判断一段流程是否值得拆子图，可以回到三条标准：是否存在独立于父图的字段契约、是否需要被多处复用、是否要求团队或版本上独立演进。三条满足越多，子图边界越清晰；只满足“流程有点长”这一条时，通常用普通节点加注释更合适。

### 四、动手验证

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_05
```

对应 demo 为 `demos/demo_05_subgraph.py`，快照为 `outputs/expected/demo_05_subgraph.txt`。

| 用例 | 快照结果（mini 与 real 一致） | 说明 |
| --- | --- | --- |
| 高档位分支 | `{"department": "成本工程部", "level": "high", "n": 2, "sub_out": ["prepare n=2", "estimate 核算", "final n=2"]}` | 父图 lead 把 n 从 1 改到 2；子图 prepare → estimate → final |
| 低档位分支 | `{"department": "采购", "level": "low", "n": 3, "sub_out": ["prepare n=3", "review 复核", "final n=3"]}` | 子图内部条件边按 level 走 review 路径 |
| 父图私有字段 | `department` 原样保留为 `成本工程部` | 子图 schema 没有 department，该字段不进入子图更新 |
| 子图轨迹 | `sub_out` 为 `["prepare n=2", "estimate 核算", "final n=2"]` | reducer 字段在父子图之间持续追加 |

schema 差异的实际表现：父 `ParentState` 有 `n、level、department、sub_out`，子 `SubState` 只有 `n、level、sub_out`。同名 key 在调用时透传，子图读到的 n、level 是父图归并后的值；子图返回的更新只包含子 schema 内字段，`department` 不被子图触碰，最终快照里保持父图原值。子图内部的条件边（prepare 按 level 分流到 estimate/review）对父图完全透明：父图只看到“sub”这个节点完成，不感知其内部分支。

已知 mini/real 差异（快照第 4 节明确标注）：mini 编译图作为节点调用时不共享父图 checkpointer、不写 namespace；真实侧子图通过共享 channel 与 namespace 与父图对接。涉及 checkpoint 历史回溯、跨子图时间旅行的行为，两侧不能直接类比。

拆子图的工程判断：当一段流程有独立的输入/输出 schema、被多个父流程复用、由不同团队维护、需要独立测试或独立观察流式事件时，拆子图收益明确；若只是两个节点的顺序串联、没有 schema 边界与复用诉求，拆子图只会增加一层调用栈与状态映射复杂度。常见的边界划分方式是按业务能力（核价、复核、出 BOM）或按智能体角色（规划者、执行者、检查者），子图内部的状态细节不必暴露给父图。

不改快照的小实验：在子图 `SubState` 中临时加入 `department: str` 字段，观察父图私有字段是否进入子图输入；再给父图 `sub` 节点后面加一条边到新节点，验证子图内部边不影响父图出边。还可以把同一个编译子图挂到父图两个不同节点名下，观察两次调用是否各自独立累计子图内部状态。

快照里两条分支轨迹对应子图内部同一条条件边：`level=high` 走 estimate，`level=low` 走 review，父图 `n` 由 lead 先加一，子图 prepare 再基于新 n 生成轨迹。`department` 全程不参与子图逻辑，它在父图状态里原样保留，证明父子 schema 的差集字段既不透传进子图、也不会被子图回写覆盖。子图多次挂接在同一父图时，编译产物本身是共享的，每次调用的通道状态由各自运行上下文隔离，这与第 3 章“编译产物可复用”的结论一致。

### 五、自测题与答案

1. 编译后的子图通过什么接口成为父图节点？
答：直接传给父图 `add_node("sub", sub_compiled_graph)`。真实侧 CompiledStateGraph 继承 Pregel 并实现 Runnable；mini 侧 add_node 显式接受 CompiledStateGraph，`_call_node` 中识别后调用其 `invoke`。

2. 父图 schema 有而子图 schema 没有的字段，会进入子图执行吗？
答：不会。子图只按自身 schema 读取同名 key，未知字段不进入子图更新；该字段在父图快照中原样保留，demo 中 `department` 即如此。

3. 子图内部的条件边对父图是否可见？父图如何感知子图结果？
答：不可见。父图只把“sub”视为一个节点，子图内部条件分支、节点序列对父图透明；父图通过子图返回的 schema 内字段（如 `n`、`sub_out`）感知结果。

4. 真实侧父子图在检查点层面靠什么对接？mini 的差异是什么？
答：真实侧靠 checkpoint namespace 定位子图 Pregel，并共享父图 checkpointer，`_subgraph_for_namespace` 按命名空间反查子图；mini 子图在父图执行栈内直接 invoke，不共享 checkpointer、不写独立 namespace。

5. StateSnapshot 中 `next` 与 `tasks` 字段分别描述什么？
答：`next` 是本超步各待执行任务的节点名元组；`tasks` 是对应的 PregelTask 元组，每项含 id、name、path、error、interrupts、state、result，可区分任务来源路径。

# 第二篇 持久化与人机协同

本篇把视角从"一轮图怎么跑完"转向"跑完之后状态存在哪里、怎么被取回、怎么让人介入"。第六到第十章依次讲清 Checkpointer 存储契约、状态历史与回溯、Interrupt 人工挂起、跨线程长期记忆 Store，以及流式事件模式。这五块是对话型 Agent、审批型工作流、长任务调度落地的工程基础，也是面试中区分"会调 API"与"理解执行内核"的高频区间。

## 第 6 章 Checkpointer

### 一、本章目标与前置

本章目标是讲清 Checkpointer 在编译产物中的位置、读写契约和线程定位方式，回答三个工程问题：同一次对话为什么连续 invoke 能累积状态，不同对话为什么互不干扰，没有注入 checkpointer 时状态为什么不落盘。读完后应能逐字段说出一个 checkpoint 字典里每个键的含义，能定位真实侧 `get_tuple / put / put_writes / list / delete_thread` 五个方法各自负责的写入与读取路径，并能对照 mini 内核理解两边在内部数据结构和 checkpoint 字段上的已实测差异。

前置知识是前五章已经建立的模型：StateGraph 把状态字段建模为通道（LastValue、reducer 聚合通道等），一轮 invoke 由若干超步构成，每个超步内并发任务的写入按任务顺序归并到通道。Checkpointer 不改变这些归并规则，只在每个超步结束时把通道的当前快照持久化下来；它解决的是"超步之间、调用之间状态保不保留"的问题。本章不展开 SQLite、Postgres 等后端 saver 的实现细节，只在抽象层和内存实现上把契约讲透。

从执行位置看，checkpointer 是在 compile 阶段绑定到编译产物上的：编译时传入 `checkpointer=InMemorySaver()`，内核在每次准备执行时先按 config 里的线程键取回上一份快照，取回不到就以空检查点起步；checkpointer 一旦缺失，后续涉及历史、中断、回溯的 API 都会退化为报错。还要区分持久化时机：真实侧提供 sync、async、exit 三档 durability，sync 在下一个超步开始前同步落盘，async 在下一步执行时异步写，exit 只在图退出时落盘；mini 内核按简化的逐超步保存处理，不展开 durability 档位。理解这一章时要带着一个工程视角：saver 是可替换的后端抽象，执行内核只依赖 `get_tuple / list / put / put_writes` 这组契约，内存实现只是众多后端之一。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Checkpointer | 检查点持久化器，把每个超步结束后的通道状态写入外部存储，支撑跨调用累积、历史回溯与人机协同 | langgraph/checkpoint/base/__init__.py；mini_langgraph/checkpointer.py |
| Checkpoint | 某一时刻的状态快照字典，含版本号、编号、时间戳、通道值、通道版本与被各节点看到的版本记录 | langgraph/checkpoint/base/__init__.py |
| CheckpointTuple | 读取检查点时返回的五元组：config、checkpoint、metadata、parent_config、pending_writes | langgraph/checkpoint/base/__init__.py |
| thread_id | `config['configurable']` 中的线程主键；同一 thread_id 的多次 invoke 在同一条状态链上累积，不同 thread_id 完全隔离 | langgraph/checkpoint/base/__init__.py；mini_langgraph/checkpointer.py |
| checkpoint_ns | 检查点命名空间，主图与子图之间隔离检查点用的层级键，默认空字符串 | langgraph/checkpoint/memory/__init__.py |
| checkpoint_id | 单个检查点的单调编号；真实侧为 uuid6 风格字符串，mini 侧为 `ckpt-NNNN` 形式 | langgraph/checkpoint/base/__init__.py；mini_langgraph/checkpointer.py |
| InMemorySaver | 内存版检查点实现，仅用于调试与离线教学；生产环境应替换为 Postgres 等持久化 saver | langgraph/checkpoint/memory/__init__.py；mini_langgraph/checkpointer.py |
| put_writes | 把某任务在检查点上产生的中间写入单独落盘，供崩溃后重放未完成任务，避免丢失已执行一半的写入 | langgraph/checkpoint/base/__init__.py |

### 三、真实源码逐段讲解

真实侧的检查点类型定义在抽象层文件里，`Checkpoint` 是一个 TypedDict，字段就是快照本身的全部内容。

**`site_packages/langgraph/checkpoint/base/__init__.py · 第 101–132 行`（真实源码）**

```python
class Checkpoint(TypedDict):
    """State snapshot at a given point in time."""

    v: int
    """The version of the checkpoint format. Currently `1`."""
    id: str
    """The ID of the checkpoint.
    
    This is both unique and monotonically increasing, so can be used for sorting
    checkpoints from first to last."""
    ts: str
    """The timestamp of the checkpoint in ISO 8601 format."""
    channel_values: dict[str, Any]
    """The values of the channels at the time of the checkpoint.
    
    Mapping from channel name to deserialized channel snapshot value.
    """
    channel_versions: ChannelVersions
    """The versions of the channels at the time of the checkpoint.
    
    The keys are channel names and the values are monotonically increasing
    version strings for each channel.
    """
    versions_seen: dict[str, ChannelVersions]
    """Map from node ID to map from channel name to version seen.
    
    This keeps track of the versions of the channels that each node has seen.
    Used to determine which nodes to execute next.
    """
    updated_channels: list[str] | None
    """The channels that were updated in this checkpoint.
    """
```

逐字段看：`v` 是检查点格式版本，当前真实侧为 1 或 2，`empty_checkpoint` 会用常量 `LATEST_VERSION` 填值；`id` 既是全局唯一又单调递增，因此可以直接作为时间排序键，这也是历史回溯能按新旧排列的基础；`ts` 是 ISO 8601 时间戳；`channel_values` 是各通道反序列化后的当前值，也就是读者通过 `state` 看到的那一层；`channel_versions` 记录每个通道当前版本号，用于版本比较判断下一轮哪些节点被触发；`versions_seen` 是"节点 ID 到通道版本"的映射，记录每个节点已经看到过哪些通道版本，是判断下一步执行哪些任务的依据；`updated_channels` 记录本检查点被更新过的通道列表。注意真实 checkpoint 里还有 `versions_seen`、`updated_channels`、`pending_sends` 等字段，mini 快照没有完全复刻，mini 字典里以 `pending_tasks`、`step` 两个自有字段记录待执行任务与步号，字段集合不同属于已实测的设计取舍，而不是 bug。

版本体系是理解通道触发机制的关键：`channel_versions` 记录通道当前版本，`versions_seen` 记录每个节点已经消费到的版本；下一轮调度时，内核比较两者判断哪些通道相对该节点有了新值，从而决定哪些任务被派发。checkpoint 保存的不是节点的中间变量，而是通道归并后的状态快照，因此 reducer 的折叠结果会原样进入 `channel_values`，LastValue 的覆盖结果也只保留最新值。`updated_channels` 记录本快照相对上一份被更新过的通道，用于增量触发优化；`v` 字段保证将来格式不兼容时可以走迁移逻辑，读取旧快照时由迁移逻辑完成版本对齐。

抽象基类 `BaseCheckpointSaver` 把读写契约定义为五个可重写方法，未实现的方法直接抛 `NotImplementedError`。

**`site_packages/langgraph/checkpoint/base/__init__.py · 第 270–330 行`（真实源码）**

```python
    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        """Fetch a checkpoint tuple using the given configuration.

        Args:
            config: Configuration specifying which checkpoint to retrieve.

        Returns:
            The requested checkpoint tuple, or `None` if not found. Its
                `pending_writes` must be in `writes_sort_key` order.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """
        raise NotImplementedError

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        """List checkpoints that match the given criteria.

        Args:
            config: Base configuration for filtering checkpoints.
            filter: Additional filtering criteria.
            before: List checkpoints created before this configuration.
            limit: Maximum number of checkpoints to return.

        Returns:
            Iterator of matching checkpoint tuples.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """
        raise NotImplementedError

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        """Store a checkpoint with its configuration and metadata.

        Args:
            config: Configuration for the checkpoint.
            checkpoint: The checkpoint to store.
            metadata: Additional metadata for the checkpoint.
            new_versions: New channel versions as of this write.

        Returns:
            RunnableConfig: Updated configuration after storing the checkpoint.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """
        raise NotImplementedError
```

这段契约明确了三件事：第一，`get_tuple` 返回的不是裸 checkpoint，而是带 config、metadata、父检查点和待写入的元组，调用方靠 `pending_writes` 恢复上一轮没跑完的任务；第二，`list` 接受 filter、before、limit 三个过滤条件，历史遍历是在 saver 层做范围裁剪，而不是把全部快照读进内存再过滤；第三，`put` 的返回值是一份新的 RunnableConfig，里面带着刚写入的 checkpoint_id，后续调用凭这份 config 才能定位到刚落盘的快照。`put_writes` 紧随其后，签名是 `(config, writes, task_id, task_path="")`，写入的是通道级别的中间值，与整份 checkpoint 分开存储。自定义后端只要实现这组方法，就能接入同一套执行内核。

mini 侧把同一套契约压缩到单个文件，`put` 的实现最能看出快照与 config 的回链关系。

**`mini_langgraph/checkpointer.py · 第 57–72 行`（mini 内核）**

```python
    def put(self, config: dict, checkpoint: dict, metadata: dict, new_versions: dict) -> dict:
        tid, ns = _thread_key(config)
        n = next(self._seq)
        cp = copy.deepcopy(checkpoint)
        cp["id"] = f"ckpt-{n:04d}"
        cp["ts"] = _now_iso()
        cp["channel_versions"] = dict(new_versions)
        bucket = self.storage.setdefault((tid, ns), {})
        parent_id = config.get("configurable", {}).get("checkpoint_id")
        bucket[cp["id"]] = {
            "checkpoint": cp,
            "metadata": copy.deepcopy(metadata or {}),
            "parent": parent_id,
            "seq": n,
        }
        return {"configurable": {"thread_id": tid, "checkpoint_ns": ns, "checkpoint_id": cp["id"]}}
```

mini 的 `put` 先从 config 拆出 `thread_id` 和 `checkpoint_ns`，用全局递增序号生成 `ckpt-0001` 形式的编号；`deepcopy` 通道值避免外部 dict 后续修改污染存储；`channel_versions` 由传入的 new_versions 直接写入；bucket 按 `(tid, ns)` 分组，每条记录保留 checkpoint、metadata 和 parent——parent 来自上一份 config 里的 checkpoint_id，形成双向可追溯的链。返回的 config 同时补齐 thread_id、checkpoint_ns、checkpoint_id 三个键，这正是真实侧 `put` 返回 config 的简化版。失败路径上，mini 在 `_thread_key` 里检查 thread_id，缺失时抛 `ValueError: Checkpointer requires a 'thread_id' in config['configurable'], ...`；真实侧缺失 config 键时的报错文案更完整，会列出允许的 `thread_id`、`checkpoint_ns`、`checkpoint_id` 候选。

在保存频率上，真实侧一轮 invoke 通常落多份检查点：输入检查点（source=input，记录外部输入进入后的状态）、执行过程中的 loop 检查点（每个超步结束各一份）、退出检查点（图正常结束时提交的最终快照）；mini 内核按简化路径每轮 invoke 落两份，因此快照 demo 里三次 invoke mini 合计 6 条、真实合计 9 条。条目数量差只反映保存粒度，不影响终态 values 的判等。抽象基类里还有两个读路径要补全：`list` 的 filter 是元数据等值过滤，before 用一份旧 config 截断其之前的快照，limit 限制返回条数；`delete_thread` 按 thread_id 清空该线程的全部检查点与待写入记录，是清理某段对话历史的入口。`put_writes` 与整份 checkpoint 分离的价值在崩溃恢复场景体现：进程在任务执行到一半时中断，已落盘的通道写入可以从 pending_writes 里重建，重放时只补跑未完成的任务，而不是整图从头开始。

mini 的 `put_writes` 用五元组 `(tid, ns, cid, task_id, i)` 索引每条写入，i 是写入在该任务 writes 列表里的序号；真实侧 writes 外层键是 `(thread_id, checkpoint_ns, checkpoint_id)`，内层键是 `(task_id, write_idx)`，并通过保留通道名到序号的映射跳过特殊通道。两侧都对 value 做 deepcopy，防止调用方后续修改内存对象污染存储。

再看真实 `InMemorySaver` 的内部结构：`storage` 是三级字典 `thread_id → checkpoint_ns → checkpoint_id → (checkpoint blob, metadata blob, parent)`，`writes` 按 `(thread_id, ns, checkpoint_id)` 组织任务写入，`blobs` 按 `(thread_id, ns, channel, version)` 缓存通道序列化值，另外还有 transcripts 与 transcript_entries 两张表承载消息 transcript 的分叉记录。真实 `put` 会先把 `channel_values` 从 checkpoint 里拆出交给 transcripts 与 blobs 处理，checkpoint 本体和 metadata 分别用 `serde.dumps_typed` 序列化，再把三元组存入 `storage[thread_id][checkpoint_ns][checkpoint["id"]]`。序列化层默认是 `JsonPlusSerializer`，支持 datetime、UUID、枚举等 JSON 原生无法表达的类型；自定义后端只要复用同一 serde，存储介质换成数据库字节列即可。mini 不引入序列化，直接存 deepcopy 后的 Python 对象，因此 checkpoint 只能活在当前进程内存里，这是教学实现和生产实现的边界之一。三元组定位上，读者要记住：单独一个 thread_id 只能找到最新检查点，要精确重放历史快照，必须在 config 里带上 checkpoint_id。

### 四、动手验证

对应 demo：`demos/demo_06_checkpointer.py`，快照：`outputs/expected/demo_06_checkpointer.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_06
```

快照实测结果与边界如下表。

| 场景 | mini 实测 | 真实 langgraph 实测 | 说明 |
| --- | --- | --- | --- |
| 同一 thread_id 两次 invoke | `{"log": ["visit ticket=T1", "visit ticket=T1"], "ticket": "T1"}` | 相同，`same: True` | reducer 字段 `log` 用 `operator.add` 折叠，两轮访问被累积；LastValue 字段 `ticket` 被新值覆盖 |
| 不同 thread_id（t2） | `{"log": ["visit ticket=T2"], "ticket": "T2"}` | 相同，`same: True` | 线程隔离，t2 看不到 t1 累积的 log |
| get_state 取值 | values 为两轮累积结果，`next: []`，metadata `{"source": "loop", "step": 0}` | values、next 完全相同，`step: 4` | 终态一致；step 计数口径两侧不同，真实侧超步与输入检查点更多，不参与判等 |
| 存储语义统计 | `{"checkpoints": 6, "threads": 2}` | `{"checkpoints": 9, "threads": 2}` | 三次 invoke：mini 每轮存 2 条，真实每轮存 3 条；线程数两侧都是 2 |
| get_tuple 字段 | `['channel_values', 'channel_versions', 'id', 'pending_tasks', 'step', 'ts']` | `['channel_values', 'channel_versions', 'id', 'ts', 'updated_channels', 'v', 'versions_seen']` | 字段集合差异属已实测取舍，不判等 |
| 不带 checkpointer | `{"log": ["visit ticket=X"], "ticket": "X"}` | 相同，`same: True` | 无 saver 时每次 invoke 都从空通道起步，不累积 |

对照快照里的 step 差异：mini 终态 metadata.step 为 0，真实为 4，这是因为真实侧检查点序列包含 input、loop、exit 多类快照，步号累计口径不同；比较两轮调用是否累积时，只看 values 与 reducer 折叠结果，step 数字不参与判等。LastValue 字段在两轮调用间被新值覆盖，只有 Annotated reducer 字段（如快照中的 `log`）才表现为追加累积；如果把 `ticket` 也改成 reducer 字段，两轮值同样会被折叠。

小实验（不改快照）：把同一图在两个 thread_id 上各 invoke 一次，再把第二个 config 换成第一个 thread_id 观察输出是否回到第一轮状态；再尝试在 config 里只给 `checkpoint_id` 不给 thread_id，观察两侧的报错文案差异。注意实验只在本地内存 saver 上进行，进程退出后所有快照都会消失。

### 五、自测题与答案

1. Checkpointer 与通道 reducer 的分工是什么？Checkpointer 是否改变同一个超步内多个任务写入同一通道时的归并规则？
答：Checkpointer 只在超步结束时持久化通道快照，跨调用保留状态；通道 reducer 负责一个超步内多任务写入的折叠规则。Checkpointer 不改变归并规则，reducer 折叠结果才是被落盘的内容。

2. 定位一份检查点需要哪三个 config 键？只给 thread_id 时 `get_tuple` 返回哪一份？
答：需要 thread_id、checkpoint_ns、checkpoint_id 三元组。只给 thread_id（以及 ns）时返回该线程最新（序号最大）的检查点；要精确重放历史快照必须带 checkpoint_id。

3. `put_writes` 存的是什么内容？它和 `put` 落盘的整份 checkpoint 为什么要分开存？
答：`put_writes` 存某任务在检查点上的通道级中间写入，按 task_id 索引；分开存储是为了崩溃恢复时可以重放未完成任务的已落盘写入，避免丢失执行一半的状态，也避免把半截写入混入正式快照。

4. 快照中 mini 与真实的 checkpoint 字段集合有哪些不同？为什么说这属于已实测差异而非错误？
答：真实含 `v`、`versions_seen`、`updated_channels` 等字段，mini 以 `pending_tasks`、`step` 替代；mini 的 id 为 `ckpt-NNNN`，真实为 uuid6 风格字符串。快照只判语义（values、线程隔离）一致，字段集合差异是 mini 教学内核的有意简化。

5. 没有编译时注入 checkpointer 时，连续两次 invoke 会出现什么现象？原因是什么？
答：两次调用互不累积，第二次输出仍只有本轮写入。原因是没有 saver 把第一轮超步后的通道快照保存下来，第二轮执行时通道从空状态重建，reducer 没有上一轮的值可折叠。

## 第 7 章 状态历史与回溯

### 一、本章目标与前置

本章目标是把第六章的静态存储串成一条可遍历、可跳转、可分叉的历史链：讲清 `get_state` 返回的 `StateSnapshot` 每个字段的含义，`get_state_history` 的排列顺序与父链关系，如何用历史 config 把图重放回某个旧检查点，以及 `update_state` 如何在历史上开出一条新分支。工程上，这一章直接支撑三个功能：对话撤销、审批驳回后从中间步骤重做、调试时定位"状态在哪一步变错"。

前置是第六章的 Checkpointer 读写契约：历史遍历本质上是对 saver `list` 结果逐一做快照还原；不注入 checkpointer 时，`get_state`、`get_state_history`、`update_state` 都会直接报错。本章涉及的状态分叉不改动原始历史快照，新分支会产生自己的新 checkpoint_id，这是理解回溯语义的关键前提。

工程上先建立三个概念区分：一是重放，从某条历史快照继续跑完剩余任务，不改写历史；二是分叉，在某条历史快照上写入一组新值，开出一条新的后续路径，旧路径仍然保留；三是状态快照的不可变性，checkpoint 一旦落盘就不会被后续修改，update_state 产生的是新 checkpoint_id，而不是原地覆盖。面试时容易混淆的点是：回溯不是把时间倒回过去重新执行，而是读取一份旧快照作为新执行的起点。这一章覆盖的 API 全部建立在线程键之上，跨 thread_id 不存在共享历史，这一点与第六章的隔离语义一致。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| StateSnapshot | `get_state` / `get_state_history` 返回的快照对象，封装状态值、下一步任务、config、元数据、父链、任务与中断信息 | langgraph/types.py；mini_langgraph/types.py |
| values | 快照中的通道当前值，即还原到该检查点时图看到的状态 | langgraph/pregel/main.py |
| next | 下一步待执行任务名组成的元组；为空表示当前检查点已是终态 | langgraph/pregel/main.py |
| metadata | 含 `source`（input/loop/fork）、`step` 步号、`parents` 父检查点映射等元信息的字典 | langgraph/checkpoint/base/__init__.py |
| parent_config | 指向前一检查点的 config，构成从终态到初始态的父链 | langgraph/checkpoint/base/__init__.py |
| get_state_history | 按时间倒序遍历某线程全部检查点，逐个还原为 StateSnapshot 的迭代器 | langgraph/pregel/main.py；mini_langgraph/graph.py |
| 历史重放 | 把旧检查点的 config 传给 `invoke(None, old_config)`，图从该快照继续执行跑完剩余部分 | langgraph/pregel/main.py |
| update_state | 把一组值当作来自某节点的更新写入新检查点，并可按该节点出边重算 next，返回带新 checkpoint_id 的 config | langgraph/pregel/main.py；mini_langgraph/graph.py |
| as_node | `update_state` 的归属节点参数；取值决定 next 按谁的出边推导，缺省时由版本记录推断 | langgraph/pregel/main.py |

### 三、真实源码逐段讲解

`get_state` 是读当前快照的入口，先定位 checkpointer 与子图命名空间，再调 `_prepare_state_snapshot` 把元组还原成快照。

**`site_packages/langgraph/pregel/main.py · 第 1508–1531 行`（真实源码）**

```python
    def get_state(
        self, config: RunnableConfig, *, subgraphs: bool = False
    ) -> StateSnapshot:
        """Get the current state of the graph."""
        checkpointer = self._state_checkpointer(config)

        if subgraph := self._subgraph_for_namespace(config, checkpointer):
            pregel, subgraph_config = subgraph
            return pregel.get_state(subgraph_config, subgraphs=subgraphs)

        config = merge_configs(self.config, config) if self.config else config
        config = self._own_checkpoint_config(config)
        thread_id = config[CONF][CONFIG_KEY_THREAD_ID]
        if not isinstance(thread_id, str):
            config[CONF][CONFIG_KEY_THREAD_ID] = str(thread_id)

        saved = checkpointer.get_tuple(config)
        return self._prepare_state_snapshot(
            config,
            saved,
            saver=checkpointer,
            recurse=subgraphs,
            live=CONFIG_KEY_CHECKPOINT_ID not in config[CONF],
        )
```

这段逻辑的关键点：先经 `_state_checkpointer` 拿到本图对应的 saver，`_subgraph_for_namespace` 负责在 config 指向子图命名空间时把请求转交子图；config 合并后由 `_own_checkpoint_config` 补齐线程键；`get_tuple` 取回的 saved 交给 `_prepare_state_snapshot` 还原。注意 `live=True` 的判定：config 里没有显式 checkpoint_id 时，快照反映"当前实时状态"，values 包含已完成任务的输出，next 只列仍需执行的任务，interrupts 只列尚未应答的中断；反之则是该步开始时刻的历史记录。

`get_state_history` 把历史迭代建立在 saver 的 `list` 之上。

**`site_packages/langgraph/pregel/main.py · 第 1558–1596 行`（真实源码）**

```python
    def get_state_history(
        self,
        config: RunnableConfig,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[StateSnapshot]:
        """Get the history of the state of the graph."""
        config = ensure_config(config)
        checkpointer = self._state_checkpointer(config)

        if subgraph := self._subgraph_for_namespace(config, checkpointer):
            pregel, subgraph_config = subgraph
            yield from pregel.get_state_history(
                subgraph_config, filter=filter, before=before, limit=limit
            )
            return

        config = merge_configs(
            self.config,
            config,
            {
                CONF: {
                    CONFIG_KEY_CHECKPOINT_NS: config[CONF].get(
                        CONFIG_KEY_CHECKPOINT_NS, ""
                    ),
                    CONFIG_KEY_THREAD_ID: str(config[CONF][CONFIG_KEY_THREAD_ID]),
                }
            },
        )
        config = self._own_checkpoint_config(config)
        # eagerly consume list() to avoid holding up the db cursor
        for checkpoint_tuple in list(
            checkpointer.list(config, before=before, limit=limit, filter=filter)
        ):
            yield self._prepare_state_snapshot(
                checkpoint_tuple.config, checkpoint_tuple, saver=checkpointer
            )
```

这里先 `ensure_config` 补齐默认值，再处理子图转交；随后把 config 合并上 checkpoint_ns 与 thread_id，调用 saver 的 `list`，并用 `list(...)` 立即消费迭代器以免数据库游标长时间悬挂。每个 CheckpointTuple 同样经 `_prepare_state_snapshot` 还原。排列顺序由 saver 层决定：真实内存实现按 checkpoint_id 倒序，也就是最新快照在前；before 与 limit 在裁剪时生效。快照 demo 中可以看到，历史链最末端是 source 为 input 的初始检查点，其上是逐 loop 步号递增的快照。

`update_state` 在真实侧是薄封装，主体落在 `bulk_update_state`。

**`site_packages/langgraph/pregel/main.py · 第 2673–2684 行`（真实源码）**

```python
    def update_state(
        self,
        config: RunnableConfig,
        values: dict[str, Any] | Any | None,
        as_node: str | None = None,
        task_id: str | None = None,
    ) -> RunnableConfig:
        """Update the state of the graph with the given values, as if they came from
        node `as_node`. If `as_node` is not provided, it will be set to the last node
        that updated the state, if not ambiguous.
        """
        return self.bulk_update_state(config, [[StateUpdate(values, as_node, task_id)]])
```

签名上 `values` 可以是 dict 或裸值，`as_node` 缺省为 None，`task_id` 用于指定归属任务。注释明确：`as_node` 未给出时，会由"最后更新状态的节点"推断；若无法唯一确定则保持原 pending 任务。`bulk_update_state` 内部会把更新写入通道、构造新检查点，并按归属节点的出边重算下一步任务；返回的 config 带新 checkpoint_id，之后 `invoke(None, fork_config)` 就从这条分叉续跑。

mini 侧的历史遍历与真实一一对应。

**`mini_langgraph/graph.py · 第 918–932 行`（mini 内核）**

```python
    def get_state_history(self, config: dict, *, filter: Any = None, before: dict | None = None,
                          limit: int | None = None) -> Iterator[StateSnapshot]:
        if self.checkpointer is None:
            raise ValueError("This graph has no checkpointer; pass checkpointer=InMemorySaver() at compile().")
        cfg = _normalize_config(config)
        for tup in self.checkpointer.list(cfg, before=before, limit=limit):
            snap = self._snapshot_from_tuple(tup, cfg)
            if filter is not None:
                if callable(filter):
                    if not filter(snap):
                        continue
                elif isinstance(filter, dict):
                    if not all((snap.metadata or {}).get(k) == v for k, v in filter.items()):
                        continue
            yield snap
```

mini 先检查 checkpointer 是否存在，缺失则抛 `ValueError: This graph has no checkpointer; pass checkpointer=InMemorySaver() at compile().`；随后遍历 saver `list`，逐条用 `_snapshot_from_tuple` 还原，filter 既支持可调用对象也支持元数据字典。与真实的口径差异在快照里看得很清楚：三步图 a→b→c 跑完，mini 历史条数为 4，真实为 5——真实比 mini 多一条 step 为 0、source 为 loop、values 为初始值的快照；真实输入检查点的 next 是 `__start__`，mini 输入快照的 next 直接是首节点 `a`。loop 链上的 values 与 next 两侧对齐，这是判等的部分。

mini 的 `_snapshot_from_tuple` 把 checkpoint 里的 pending_tasks 还原成 PregelTask 列表：每个待执行任务转一条 tasks 记录，任务携带的 interrupts 汇总到快照 interrupts；values 直接 deepcopy channel_values，created_at 取 ts。真实侧 tasks 与 interrupts 由 prepare_next_tasks 和 pending_writes 组装，字段更丰富，还包含 error、state、result 等运行信息。历史条数差异的来源是：真实在输入进入后多落一条 step 0 的 loop 快照，mini 直接从 input 快照跳到首个 loop 步；输入快照的 next 两侧也不同，真实指向保留的 `__start__` 启动任务，mini 直接指向首节点名。

`_prepare_state_snapshot` 的职责值得再拆一层：saved 为 None 时直接返回 values 为空、next 为空的空快照；先做 `_migrate_checkpoint` 兼容旧格式检查点；由 `channels_from_checkpoint` 重建通道；再调 `prepare_next_tasks` 依据 versions_seen 和 pending_writes 算出下一步任务；最后填充 tasks、interrupts、created_at 等字段。`_infer_as_node` 的推断规则是：单节点图直接返回该节点；若各节点 versions_seen 全空，回退到输入通道对应节点；否则取版本号最高的节点，若两个节点并列最高版本则判为歧义返回 None。这些规则解释了"为什么缺省 as_node 有时能自动续跑、有时保留原任务"。

StateSnapshot 各字段与 CheckpointTuple 的对应关系要记牢：values 来自 channel_values 还原后的通道值；next 由 prepare_next_tasks 依据 versions_seen 与 pending_writes 算出；config 携带定位该快照的三元组；metadata 来自 saver 存储的元数据；created_at 对应 checkpoint 的 ts；parent_config 回链上一份快照；tasks 是下一步任务的结构化描述，含 id、name、path、error、interrupts、state、result；interrupts 是待应答中断的扁平列表。get_state 在 saved 为 None 时返回全空快照而不是抛错，这与全新线程首次执行的体验一致。历史遍历上，真实 `list` 按 checkpoint_id 倒序排列，before 截断逻辑是跳过序号不小于 before_id 的快照；filter 匹配 metadata 字典里的等值键。mini 的 list 用全局 seq 序号排序，before 按列表下标定位，limit 达到后立即停止。父链 parent_config 从最新快照一路指回 input 快照，时间旅行时既可以用快照自带的 config 直接续跑，也可以沿 parent_config 逐级向前追溯。

`_prepare_state_snapshot` 的 live 参数决定快照口径：live 为 True 时是实时状态，values 包含已完成任务的输出，next 只列仍需执行的任务，interrupts 只列未应答项；live 为 False 时是某一步开始时刻的记录，包含该步全部任务与它们抛出的中断。get_state 在没有指定 checkpoint_id 时取 live=True，历史遍历里的快照全部是非 live 的历史记录。bulk_update_state 的执行流程是：先从现有快照重建通道，把 values 经 reducer 写入对应通道，更新 versions_seen 记录，再按归属节点（或推断出的节点）的出边重新准备下一步任务，最后落一份新检查点并返回带新 checkpoint_id 的 config。写入过程中 reducer 折叠规则与普通节点返回完全一致，因此 update_state 的值同样会经过 LastValue 覆盖或 list 追加。

metadata 的 source 取值区分快照来源：input 是外部输入进入产生的初始快照，loop 是执行过程中超步落盘的快照，fork 是 update_state 分叉产生的快照；step 是该快照对应的超步号，parents 记录父检查点映射。历史快照重放时，若快照所属线程还没有任何输入，传入 None 会被判为 EmptyInputError；已有快照的线程则靠快照状态续跑。fork 出来的新快照在 history 里同样可被遍历，它的 parent_config 指向分叉前那份快照，沿父链可以看出哪条路径是原始执行、哪条是人工分叉。

回溯 API 在工程上还有两个常见误用要避免：一是把旧快照 config 当成普通输入反复 invoke，结果每次都从该快照续跑同一后缀，产生多条分叉快照；二是 update_state 时给了不存在的节点名，真实与 mini 都会在归属校验阶段报错。get_state 返回的快照是只读视图，直接修改返回的 values 字典不会写回 checkpointer，要改状态必须走 update_state。历史遍历的 filter 只能匹配 metadata 等值字段，不能直接按 values 内容过滤；需要按内容找历史时，只能在遍历结果上自行筛选。

### 四、动手验证

对应 demo：`demos/demo_07_time_travel.py`，快照：`outputs/expected/demo_07_time_travel.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_07
```

快照实测结果如下表。

| 场景 | mini 实测 | 真实 langgraph 实测 | 一致性 |
| --- | --- | --- | --- |
| 历史遍历条数 | 4 条，倒序：step 2 x=111/next []，step 1 x=11/next [c]，step 0 x=1/next [b]，input step -1 x=0/next [a] | 5 条：step 3 x=111/next []，step 2 x=11/next [c]，step 1 x=1/next [b]，step 0 x=0/next [b]，input step -1 {}/next [__start__] | 终态相同 True；loop 链 values 对齐 True；loop 链 next 对齐 True |
| 历史检查点重放 | 取倒数第二条快照，`invoke(None, old.config)` 结果 `{"x": 111}` | `{"x": 111}` | `same: True` |
| update_state 分叉 | `x` 改为 5，`as_node="a"`：分叉后 values `{"x": 5}`，next `["b"]`，续跑 `{"x": 115}` | 分叉后 values、next、续跑结果相同 | `same: True` |

分叉语义上，demo 中 `as_node="a"` 让内核把这次更新视为节点 a 的输出，因此 next 按 a 的出边指向 b；续跑时 b 读到被改成 5 的 x，再加 10 得到 15，c 再加 100 得到 115。如果 update_state 时不给 as_node，mini 保留原 pending 任务，真实侧先尝试版本推断，推断不出歧义时同样保留原任务。重放旧快照时输入传 None，是因为通道状态已由快照提供，外部不需要再补输入；若旧快照对应线程还携带未应答中断，重放时仍会停在中断处。

重放旧快照得到的终态与原始执行相同，是因为快照后的通道值加上后续节点的确定性计算构成同一结果；若图中含有随机取值或外部副作用，重放会重新执行这些副作用，工程上需要把外部副作用设计成可重复或可回滚。

小实验（不改快照）：把分叉时的 `as_node` 改为 None，观察 next 是保留原 pending 任务还是按推断重算；再遍历历史时把 config 里的 checkpoint_id 指向某条中间快照，用 `get_state` 读出该快照的 values 与 next，核对与历史列表里对应条目是否一致。注意 update_state 开出的新分支不会覆盖旧历史，旧检查点仍可被重放。

### 五、自测题与答案

1. StateSnapshot 的 `values`、`next`、`metadata`、`interrupts` 分别表示什么？
答：`values` 是该检查点还原后的通道当前值；`next` 是下一步待执行任务名元组，为空即终态；`metadata` 记录 source、step、parents 等元信息；`interrupts` 是仍在等待应答的中断对象列表。

2. `get_state_history` 返回的快照按什么顺序排列？初始检查点的 metadata.source 是什么？
答：按时间倒序，最新快照在前。初始检查点 source 为 input，step 为 -1；其上是 source 为 loop 的各步快照，步号递增。

3. 从历史快照续跑要调用什么形式？为什么输入传 None？
答：调用 `invoke(None, old_config)`，old_config 来自历史快照的 config。输入传 None 表示不再提供新的通道输入，图从该快照已有的状态继续执行剩余任务。

4. `update_state(cfg, values, as_node="a")` 之后，next 是如何确定的？返回的 config 有什么作用？
答：next 按归属节点 a 的出边重新推导；返回的 config 带新 checkpoint_id，凭它可 `get_state` 查看分叉状态，也可 `invoke(None, fork_cfg)` 从分叉后续跑。

5. 真实比 mini 在历史里多一条什么样的快照？输入检查点的 next 两侧有何不同？
答：真实多一条 step 为 0、source 为 loop、values 为初始值的快照；真实输入检查点 next 为 `__start__`，mini 输入快照 next 直接是首节点名。

## 第 8 章 Interrupt

### 一、本章目标与前置

本章目标是讲清人机协同的核心原语：节点内部如何主动挂起图、把什么信息交给外部、外部用什么输入把图唤醒、挂起期间重复调用会发生什么，以及静态断点与动态 interrupt 的区别。落地场景包括人工审批、人工确认检索结果、需要人工补全字段的长流程。读完应能正确写出首跑挂起、`Command(resume=...)` 恢复、拒绝分支重跑的完整链路，并识别缺 config、新线程无输入等失败路径。

前置是第六章的 Checkpointer：interrupt 依赖把挂起时刻的状态持久化下来，没有 saver 时中断无法被恢复；也依赖第七章的 StateSnapshot，挂起后 `get_state` 的 next 与 interrupts 要能反映仍在等待的任务。本章区分两类断点：在节点代码里主动调用的动态 `interrupt()`，以及编译时声明的静态 `interrupt_before` / `interrupt_after`。

人机协同流程的典型形态是：节点执行到需要人工判断的位置，把上下文（金额、待确认文档、检索结果）作为 interrupt value 抛给外部；外部把渲染结果交给操作者，操作者给出批准、拒绝或补充信息；下一次 invoke 携带 Command(resume=...) 回到挂起点。这里要提前理解一个反直觉点：恢复时节点从起点重新执行，而不是从上一条语句继续，因此 interrupt 之前的逻辑必须保持幂等，interrupt 之后的逻辑才依赖应答值。mini 与真实在这条链路的语义一致，差异主要在多中断应答匹配与报错文案上。本章涉及的失败路径都来自快照实测：缺线程键、新线程无输入、多中断歧义等，读者应能在报错发生时定位是配置缺失还是输入缺失。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| interrupt() | 节点内部调用的挂起函数，首次执行抛出 GraphInterrupt，恢复后把 resume 值作为返回值返回 | langgraph/types.py；mini_langgraph/types.py |
| Interrupt | 中断载荷对象，字段为 value（交给外部的信息）、id（中断编号，可用于按 id 应答）、response_schema（应答值的类型约束） | langgraph/types.py；mini_langgraph/types.py |
| GraphInterrupt | 携带中断元组的内部控制流异常，由执行内核捕获，不应当被用户节点代码捕获 | langgraph/errors.py；mini_langgraph/errors.py |
| GraphBubbleUp | 内核内部控制流异常的根类型，GraphInterrupt 等继承自它，用于把异常沿任务链向上冒泡 | langgraph/errors.py |
| Command(resume) | 作为 invoke/stream 输入的恢复指令，携带应答值；可以是按中断 id 映射的 dict，也可以是单个广播值 | langgraph/types.py；mini_langgraph/types.py |
| __interrupt__ | 挂起时输出结果里的保留键，值是 Interrupt 对象列表，供外部读取待应答的中断 | langgraph/types.py；mini_langgraph/types.py |
| UnknownInterruptError | 严格模式下 resume 与待应答中断不匹配时抛出，reason 区分 not_pending / empty_map / ambiguous | langgraph/errors.py |
| interrupt_before / interrupt_after | 编译时声明的静态断点，在指定节点执行前或执行后挂起，不依赖节点内代码 | langgraph/graph/state.py；mini_langgraph/graph.py |

### 三、真实源码逐段讲解

Interrupt 对象是中断信息对外暴露的载体，真实侧用泛型参数记录应答类型。

**`site_packages/langgraph/types.py · 第 663–711 行`（真实源码）**

```python
class Interrupt(Generic[ResponseT]):
    """Information about an interrupt that occurred in a node.

    !!! version-added "Added in version 0.2.24"

    !!! version-changed "Changed in version v0.4.0"
        * `interrupt_id` was introduced as a property

    !!! version-changed "Changed in version v0.6.0"

        The following attributes have been removed:

        * `ns`
        * `when`
        * `resumable`
        * `interrupt_id`, deprecated in favor of `id`
    """

    value: Any
    """The value associated with the interrupt."""

    id: str
    """The ID of the interrupt. Can be used to resume the interrupt directly."""

    response_schema: type[ResponseT] | dict[str, Any] | None = None
    """Schema for the value expected when resuming this interrupt, if the graph provided one.

    A surfaced interrupt carries JSON Schema (a `dict`); `type[ResponseT]` records the
    Python type at construction so `Interrupt[Decision]` is meaningful to type checkers."""

    def __init__(
        self,
        value: Any,
        id: str = _DEFAULT_INTERRUPT_ID,
        *,
        response_schema: type[ResponseT] | dict[str, Any] | None = None,
        **deprecated_kwargs: Unpack[DeprecatedKwargs],
    ) -> None:
        self.value = value
        self.response_schema = response_schema

        if (
            (ns := deprecated_kwargs.get("ns", MISSING)) is not MISSING
            and (id == _DEFAULT_INTERRUPT_ID)
            and (isinstance(ns, Sequence))
        ):
            self.id = xxh3_128_hexdigest("|".join(ns).encode())
        else:
            self.id = id
```

字段上，`value` 是交给调用方的任意信息，通常是审批单据、待确认的检索结果；`id` 是中断编号，用于恢复时精确应答某个中断；`response_schema` 可以是 JSON Schema dict 或 Pydantic 模型、TypedDict、dataclass，前者直接透传给客户端渲染表单，后者还会在恢复时校验应答值。构造时若只给了 ns 序列而 id 保持默认，会用哈希摘要生成 id；版本演进里旧的 `ns`、`when`、`resumable`、`interrupt_id` 等属性已被移除或废弃，教学时以当前 `id` 为准。

`interrupt()` 的核心逻辑在 scratchpad（任务侧记录区）里判断应答值是否已到达。

**`site_packages/langgraph/types.py · 第 1086–1121 行`（真实源码）**

```python
    conf = get_config()["configurable"]
    adapter = (
        None
        if response_schema is None or isinstance(response_schema, dict)
        else TypeAdapter(response_schema)
    )
    # track interrupt index
    scratchpad = conf[CONFIG_KEY_SCRATCHPAD]
    idx = scratchpad.interrupt_counter()
    # find previous resume values
    if scratchpad.resume:
        if idx < len(scratchpad.resume):
            v = scratchpad.resume[idx]
            validated = _validate_resume(adapter, v) if adapter else v
            conf[CONFIG_KEY_SEND]([(RESUME, scratchpad.resume[: idx + 1])])
            return validated
    # find current resume value
    v = scratchpad.get_null_resume(True)
    if v is not None:
        assert len(scratchpad.resume) == idx, (scratchpad.resume, idx)
        validated = _validate_resume(adapter, v) if adapter else v
        scratchpad.resume.append(v)
        conf[CONFIG_KEY_SEND]([(RESUME, scratchpad.resume)])
        return validated
    # no resume value found
    raise GraphInterrupt(
        (
            Interrupt(
                value=value,
                id=_interrupt_id(
                    conf[CONFIG_KEY_CHECKPOINT_NS], len(scratchpad.resume)
                ),
                response_schema=adapter.json_schema() if adapter else response_schema,
            ),
        )
    )
```

流程分三层：先用 scratchpad 的中断计数器取当前节点内第几个 interrupt；若 scratchpad 已带 resume 列表，且当前序号已有应答值，就经 `_validate_resume` 按 response_schema 校验后返回；再尝试取空任务（null）级别的广播应答值；两者都没有时，构造 Interrupt 并抛 GraphInterrupt。恢复时节点会从头重跑一遍，前面已经应答过的 interrupt 直接返回对应值，遇到新的 interrupt 才再次挂起——这就是文档强调"图从节点起点重新执行"的原因。`response_schema` 为 dict 时不做校验，为类型时由 TypeAdapter 校验，校验失败抛 pydantic ValidationError，且不会写入任何状态，中断可以再次应答。

异常类型上，GraphInterrupt 继承自 GraphBubbleUp。

**`site_packages/langgraph/errors.py · 第 52–109 行`（真实源码）**

```python
class GraphBubbleUp(Exception):
    pass


class GraphDrained(GraphBubbleUp):
    """Raised when a graph run exits early due to a drain request.

    This indicates the graph stopped cooperatively at a superstep boundary
    because `RunControl.request_drain()` was called (e.g., in response to
    SIGTERM). The checkpoint is saved and the run can be resumed later.
    """

    def __init__(self, reason: str = "shutdown") -> None:
        self.reason = reason
        super().__init__(f"Graph drained: {reason}")


class GraphRecursionError(RecursionError):
    """Raised when the graph has exhausted the maximum number of steps.

    This prevents infinite loops. To increase the maximum number of steps,
    run your graph with a config specifying a higher `recursion_limit`.

    Troubleshooting guides:

    - [`GRAPH_RECURSION_LIMIT`](https://docs.langchain.com/oss/python/langgraph/GRAPH_RECURSION_LIMIT)

    Examples:

        graph = builder.compile()
        graph.invoke(
            {"messages": [("user", "Hello, world!")]},
            # The config is the second positional argument
            {"recursion_limit": 1000},
        )
    """

    pass


class InvalidUpdateError(Exception):
    """Raised when attempting to update a channel with an invalid set of updates.

    Troubleshooting guides:

    - [`INVALID_CONCURRENT_GRAPH_UPDATE`](https://docs.langchain.com/oss/python/langgraph/INVALID_CONCURRENT_GRAPH_UPDATE)
    - [`INVALID_GRAPH_NODE_RETURN_VALUE`](https://docs.langchain.com/oss/python/langgraph/INVALID_GRAPH_NODE_RETURN_VALUE)
    """

    pass


class GraphInterrupt(GraphBubbleUp):
    """Raised when a subgraph is interrupted, suppressed by the root graph.
    Never raised directly, or surfaced to the user."""

    def __init__(self, interrupts: Sequence[Interrupt] = ()) -> None:
        super().__init__(interrupts)
```

GraphBubbleUp 是所有内核内部控制流异常的根，GraphInterrupt 只是其中之一；它的注释说明它是被根图抑制的子图中断，不会直接抛给用户。用户代码里 `except Exception` 不应去捕获它，否则会打断内核的挂起/恢复链路。mini 侧 `GraphInterrupt` 结构更简单，`__init__` 把中断对象挂在 `self.interrupt` 与 `self.interrupts` 上，语义与真实对齐。

mini 的中断上下文由 TaskInterruptContext 管理，对照看更容易理解 scratchpad 的角色。

**`mini_langgraph/types.py · 第 111–133 行`（mini 内核）**

```python
class TaskInterruptContext:
    """一次节点执行内的中断上下文。

    - 首次执行（resume_values 为空）：第 i 次 interrupt() 直接抛 GraphInterrupt；
    - 恢复执行（resume_values 非空）：第 i 次 interrupt() 依次返回 resume_values[i]，
      超过已有 resume 数量的 interrupt() 重新抛 GraphInterrupt（节点里有多个中断点时会再次挂起）。
    """

    def __init__(self, resume_values: Sequence[Any] = (), interrupt_ids: Sequence[str] = ()):
        self.resume_values = list(resume_values)
        self.index = 0
        self.interrupt_ids = list(interrupt_ids)
        self.pending: list[Interrupt] = []

    def interrupt(self, value: Any) -> Any:
        i = self.index
        self.index += 1
        if i < len(self.resume_values):
            return self.resume_values[i]
        iid = self.interrupt_ids[i] if i < len(self.interrupt_ids) else uuid.uuid4().hex
        it = Interrupt(value=value, id=iid)
        self.pending.append(it)
        raise GraphInterrupt(it)
```

mini 用 ContextVar 传递当前任务的 resume 值列表与中断 id 列表：`interrupt()` 按序号取应答值，取得到就返回，取不到就生成 Interrupt、加入 pending 列表并抛 GraphInterrupt。已实测的已知限制是：mini 的 resume 按列表下标对齐，一个节点内有多个 interrupt 时需要多次 resume；真实侧支持按 interrupt id 的 dict 映射与广播。快照中演示的都是单中断场景，单节点多中断的用例在测试里有一条 skip。

恢复值的匹配规则需要讲清：当 resume 是 dict 且其键恰好是全部待应答中断的 id 时，按 id 一一映射；否则作为单值广播给下一个待应答中断。严格模式匹配不上时抛 `UnknownInterruptError`，reason 为 `not_pending`（应答了不存在的中断）、`empty_map`（空映射）、`ambiguous`（多个中断待应答却给了单值）；报错发生在任何写入之前，中断仍可再次应答。静态断点由 `should_interrupt` 这类判断决定：在 `interrupt_before` 列出的节点派发任务前挂起，在 `interrupt_after` 列出的节点任务完成后挂起，判断依据是通道版本自上次中断以来是否有更新。checkpointer 是整个机制的前提：没有持久化，挂起时刻的通道值和 pending 任务都无法在下次调用时重建。

中断 id 的生成规则上，真实侧 id 由 checkpoint_ns 与中断序号经哈希得到，同一节点内第 i 个 interrupt 的 id 独立编号；恢复时 resume_map 以 id 为键查找。scratchpad 里的 resume 列表是任务级别的，不同任务的中断应答互不共享；null 级别（广播）应答则可以被所有任务消费。`_pending_interrupts` 从 checkpoint 的 pending_writes 里读出仍在等待应答的中断 id 集合，get_state 的 interrupts 即来自这里。子图场景下，GraphInterrupt 由根图统一抑制：子图挂起时中断向上冒泡，由外层图的快照记录，避免子图快照直接把中断暴露给调用方。

UnknownInterruptError 的三种 reason 对应不同的外部误用：not_pending 是 resume 里点名了当前并不存在的中断；empty_map 是传入了空 dict；ambiguous 是多个中断同时待应答，外部却给了单个广播值。静态断点不构造 Interrupt value，挂起后 get_state 的 next 指向被截断的节点，应答值只用于解除断点，不进入节点返回值。mini 的已知限制是 resume 按下标对齐：单节点内出现多个 interrupt 时，需要按顺序多次 resume；真实侧支持按 interrupt id 的 dict 映射，多中断场景的语义更完整，这一点在相关测试里有一条 skip 用例记录。

Command 的 resume 字段在类型上是 `dict[str, Any] | Any | None`：dict 形式按中断 id 应答，裸值形式广播；Command 作为图的输入时才消费 resume 字段，作为节点返回值时 resume 不生效，节点返回值走 update 与 goto 语义。interrupt 内部用 scratchpad 的中断计数器维护序号，resume 列表按序号存取：已有应答值就校验后返回，null 级别应答是兜底通道，两者都没有才抛 GraphInterrupt。response_schema 为 dict 时只作为 JSON Schema 透传给前端，不做校验；为类型对象时 TypeAdapter 在恢复路径上校验，校验失败标记为 invalid resume，不落任何状态，中断仍可应答。

中断场景里还需要注意：interrupt 只能在运行中的图节点内调用，节点外直接调用会抛 RuntimeError；mini 与真实都用上下文对象判断当前是否在任务内。静态断点与动态中断可以混用：图在某节点前静态挂起，节点内部又有动态 interrupt，恢复时先解除静态断点进入节点，再按动态中断的应答情况决定是否再次挂起。

### 四、动手验证

对应 demo：`demos/demo_08_interrupt_resume.py`，快照：`outputs/expected/demo_08_interrupt_resume.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_08
```

快照实测结果如下表。

| 场景 | mini 实测 | 真实 langgraph 实测 | 说明 |
| --- | --- | --- | --- |
| 首跑挂起 | Interrupt value `{"action": "approve", "amount": 12000.0}`，id 为 32 位 hex；get_state `next: ["review"]`，interrupts 数 1 | value 相同，next、interrupts 数相同，`value same: True` | 挂起结果含 `__interrupt__` 键 |
| resume 批准 | `Command(resume={"approved": True})` 后输出 `{"amount": 12000.0, "decision": "approved-done"}` | 相同，`same: True` | 节点重跑，interrupt 返回 True，走到 done |
| resume 拒绝 | amount 300.0，`approved=False`：`{"amount": 300.0, "decision": "rejected-done"}` | 相同，`same: True` | 拒绝分支同样跑完 done |
| 挂起重跑 | 挂起后 `invoke(None, cfg)` 仍挂起：`__interrupt__` in 结果为 True | True | 不带 resume 不会自动续跑 |
| 缺 thread_id | `ValueError: Checkpointer requires a 'thread_id' in config['configurable'], e.g. ...` | `ValueError: Checkpointer requires one or more of the following 'configurable' keys: thread_id, checkpoint_ns, ch...` | 文案不同，均为 ValueError 族 |
| 新线程无输入 | `EmptyInputError: Received no input for ['amount', 'decision']` | `EmptyInputError: Received no input for __start__` | mini 列状态通道名，真实列 `__start__` |
| 静态断点 | `compile(interrupt_before=["b"])`：首跑后 next `["b"]`，`invoke(None, cfg)` 续跑 `{"x": 11}` | next、续跑相同，`next same: True` | mini 已修复静态断点续跑；快照备注其早期版本续跑会再次挂起 |

快照里 id_is_hex32 为 True，说明两侧中断 id 都是 32 位十六进制摘要；demo 用正则匹配格式，不比较具体哈希值。批准与拒绝两条分支走同一节点，区别只在 resume 的 approved 布尔值：节点内 `interrupt()` 返回该布尔值后，三元表达式把 decision 置为 approved 或 rejected，再由 done 节点拼接后缀。挂起重跑场景里，不带 resume 的 None 输入只会重建快照并再次命中中断，输出仍含 `__interrupt__`。

两类异常族的层级要分清：GraphBubbleUp 是内核内部控制流异常的根，GraphInterrupt、GraphDrained、ParentCommand 等都继承自它，用于把内部控制流沿任务链向上传递；用户业务异常走 NodeError、NodeInterrupt 等另外的族。mini 侧 LangGraphError 是根，GraphInterrupt 挂在其上，捕获时不要用宽 except 把 GraphInterrupt 一并吞掉，否则内核无法完成挂起。get_state 的 next 与 interrupts 在挂起态是一致的：next 指向尚未跑完的任务，interrupts 列出该任务携带的待应答中断；恢复后这些字段随续跑更新，任务完成后 next 推进到后续节点。

小实验（不改快照）：把 resume 值改成 dict 形式并带上中断 id，观察按 id 映射是否生效；再在一个节点里放置两个 interrupt，对照真实与 mini 在多中断应答上的行为差异。注意静态断点续跑同样需要 config 里的 thread_id，全新线程直接 `invoke(None)` 会抛 EmptyInputError。

### 五、自测题与答案

1. `interrupt()` 首次被调用时发生什么？恢复执行时它的返回值来自哪里？
答：首次调用构造 Interrupt 并抛 GraphInterrupt 挂起图，value 随 `__interrupt__` 交给外部；恢复时节点从头重跑，`interrupt()` 返回 Command(resume) 携带的应答值，有 response_schema 时先经校验。

2. Interrupt 的三个字段分别起什么作用？
答：`value` 是交给外部的信息；`id` 是中断编号，恢复时可按 id 精确应答；`response_schema` 描述应答值的类型约束，JSON Schema 直接透传，类型对象用于校验应答值。

3. resume 为 dict 与 resume 为单值时，匹配规则有何不同？
答：dict 的键恰为全部待应答中断 id 时按 id 映射；否则作为单值广播给下一个待应答中断。严格模式匹配不上抛 UnknownInterruptError，reason 分 not_pending、empty_map、ambiguous。

4. 挂起状态下再调用 `invoke(None, cfg)` 为什么仍然挂起？
答：None 不是 resume 指令，scratchpad 仍无新的应答值，内核重建 pending 任务后再次命中未应答中断，所以输出仍含 `__interrupt__`；必须传入 Command(resume=...) 才会续跑。

5. 静态断点 `interrupt_before` 与节点内动态 interrupt 的区别是什么？
答：静态断点在编译时声明，按节点名在任务派发前（或完成后）由内核判断挂起；动态 interrupt 在节点代码内主动调用，挂起时机由业务逻辑决定，载荷也由节点构造。两者都以 checkpointer 为前提。

## 第 9 章 Store

### 一、本章目标与前置

本章目标是讲清 LangGraph 的跨线程长期记忆层 Store：它与 Checkpointer 的分工边界、命名空间与 key 的组织方式、get/search/put/delete/list_namespaces 五个基础操作，filter 比较算子的语义，以及节点运行时如何拿到 store 实例。工程上，Checkpointer 管"这一轮对话的状态"，Store 管"跨对话、跨线程都要保留的画像、偏好、长期事实"；对话型 Agent 把用户偏好、历史摘要写入 Store，新线程 invoke 时先读 Store 回填，就是最典型的落地模式。

前置是第六章的状态通道与 checkpointer：Store 不参与通道归并，也不负责中断恢复；它只是一个可被注入图的外部记忆组件。本章以内存实现 InMemoryStore 为对照基准，向量索引、TTL、持久化后端只做概念级说明，不展开实现。

从认知分层看，Agent 的记忆通常分三层：工作记忆是当前这一轮 invoke 内通道里的状态，由内核直接维护；情节记忆是历史交互的有序序列，由 checkpointer 的历史快照承载；语义记忆是跨对话保留下来的画像、偏好、长期事实，正是 Store 的职责范围。对话型 Agent 的典型链路是：新线程 invoke 时先在 load 节点按 user id 从 Store 读画像回填状态，执行结束后再把新的偏好或摘要写回 Store；不同 thread_id 的调用共享同一份 Store，画像因此不随对话结束而消失。理解这个分层后，就不会把本应写入 Store 的长期事实塞进 reducer 通道，也不会把线程内的临时状态误存到 Store。本章所有 API 都以 namespace tuple 为组织单位，命名空间设计直接决定后续检索是按用户、按文档还是按场景隔离。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| BaseStore | Store 抽象基类，定义 get/search/put/delete/list_namespaces 及批量 batch 接口 | langgraph/store/base/__init__.py |
| Item | 一条已存储记录，含 value、key、namespace、created_at、updated_at | langgraph/store/base/__init__.py；mini_langgraph/store.py |
| SearchItem | search 返回项，继承 Item 并追加 score 相关度分 | langgraph/store/base/__init__.py；mini_langgraph/store.py |
| namespace | 层级化命名空间，tuple 形式，如 `("users", "u1")`，用于把记录归入不同集合 | langgraph/store/base/__init__.py |
| query | 自然语言/关键词检索串，命中后按相关度排序；内存实现只做简单词匹配 | langgraph/store/base/__init__.py |
| filter | 结构化过滤条件，键为字段路径，值可为裸值或比较算子 dict | langgraph/store/memory/__init__.py；mini_langgraph/store.py |
| 比较算子 | `$eq` `$ne` `$gt` `$gte` `$lt` `$lte` 六种，作用于 value 字段 | langgraph/store/memory/__init__.py；mini_langgraph/store.py |
| limit | search 返回条数上限，默认 10 | langgraph/store/base/__init__.py |
| TTL / IndexConfig | 记录过期时间配置与向量索引配置（embed 函数、字段、维度），真实侧概念，mini 忽略 | langgraph/store/base/__init__.py |
| get_store() | 节点内调用，从运行时上下文取回 compile 时注入的 store 实例 | langgraph/config.py；mini_langgraph/config.py |

### 三、真实源码逐段讲解

Item 是 Store 记录的标准结构，字段即记忆条目的元数据。

**`site_packages/langgraph/store/base/__init__.py · 第 51–115 行`（真实源码）**

```python
class Item:
    """Represents a stored item with metadata.

    Args:
        value: The stored data as a dictionary. Keys are filterable.
        key: Unique identifier within the namespace.
        namespace: Hierarchical path defining the collection in which this document resides.
            Represented as a tuple of strings, allowing for nested categorization.
            For example: `("documents", 'user123')`
        created_at: Timestamp of item creation.
        updated_at: Timestamp of last update.
    """

    __slots__ = ("value", "key", "namespace", "created_at", "updated_at")

    def __init__(
        self,
        *,
        value: dict[str, Any],
        key: str,
        namespace: tuple[str, ...],
        created_at: datetime,
        updated_at: datetime,
    ):
        self.value = value
        self.key = key
        # The casting from json-like types is for if this object is
        # deserialized.
        self.namespace = tuple(namespace)
        self.created_at = (
            datetime.fromisoformat(cast(str, created_at))
            if isinstance(created_at, str)
            else created_at
        )
        self.updated_at = (
            datetime.fromisoformat(cast(str, updated_at))
            if isinstance(updated_at, str)
            else updated_at
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Item):
            return False
        return (
            self.value == other.value
            and self.key == other.key
            and self.namespace == other.namespace
            and self.created_at == other.created_at
            and self.updated_at == other.updated_at
        )

    def __hash__(self) -> int:
        return hash((self.namespace, self.key))

    def dict(self) -> dict:
        return {
            "namespace": list(self.namespace),
            "key": self.key,
            "value": self.value,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    def __repr__(self) -> str:
        return f"Item({', '.join(f'{k}={v!r}' for k, v in self.dict().items())})"
```

`value` 是可过滤的字典内容，key 在同一 namespace 内唯一，namespace 是 tuple 路径；`created_at` 与 `updated_at` 分别记录首次创建与最近更新，反序列化时支持把 ISO 字符串转回 datetime。`__hash__` 只取 namespace 与 key，因此 Item 可作为集合或字典的键；`dict()` 方法把时间戳转回 ISO 字符串便于序列化输出。

SearchItem 在 Item 之上追加 `score`，表示检索相关度，无打分场景（如纯 filter 查询）时 score 为 None。

**`site_packages/langgraph/store/base/__init__.py · 第 118–135 行`（真实源码）**

```python
class SearchItem(Item):
    """Represents an item returned from a search operation with additional metadata."""

    __slots__ = ("score",)

    def __init__(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, Any],
        created_at: datetime,
        updated_at: datetime,
        score: float | None = None,
    ) -> None:
        """Initialize a result item.

        Args:
            namespace: Hierarchical path to the item.
```

mini 的 SearchItem 用 dataclass 复刻同样五个字段加 score，`__getitem__` 支持按名取值，便于教学代码用 `item["value"]` 访问。

filter 的比较逻辑在内存后端里实现，先递归比对字典结构，再落到算子。

**`site_packages/langgraph/store/memory/__init__.py · 第 560–601 行`（真实源码）**

```python
def _compare_values(item_value: Any, filter_value: Any) -> bool:
    """Compare values in a JSONB-like way, handling nested objects."""
    if isinstance(filter_value, dict):
        if any(k.startswith("$") for k in filter_value):
            return all(
                _apply_operator(item_value, op_key, op_value)
                for op_key, op_value in filter_value.items()
            )
        if not isinstance(item_value, dict):
            return False
        return all(
            _compare_values(item_value.get(k), v) for k, v in filter_value.items()
        )
    elif isinstance(filter_value, (list, tuple)):
        return (
            isinstance(item_value, (list, tuple))
            and len(item_value) == len(filter_value)
            and all(
                _compare_values(iv, fv)
                for iv, fv in zip(item_value, filter_value, strict=False)
            )
        )
    else:
        return item_value == filter_value


def _apply_operator(value: Any, operator: str, op_value: Any) -> bool:
    """Apply a comparison operator, matching PostgreSQL's JSONB behavior."""
    if operator == "$eq":
        return value == op_value
    elif operator == "$gt":
        return float(value) > float(op_value)
    elif operator == "$gte":
        return float(value) >= float(op_value)
    elif operator == "$lt":
        return float(value) < float(op_value)
    elif operator == "$lte":
        return float(value) <= float(op_value)
    elif operator == "$ne":
        return value != op_value
    else:
        raise ValueError(f"Unsupported operator: {operator}")
```

`_compare_values` 先判断 filter 值：若它是 dict 且键以 `$` 开头，就走算子分支，要求所有算子同时成立；若不是算子 dict，则按嵌套字典逐键递归比较；list/tuple 要求两侧长度逐项相等；裸值走相等比较。`_apply_operator` 实现六个算子：`$eq` 相等、`$ne` 不等、`$gt`/`$gte`/`$lt`/`$lte` 把两侧转成 float 比较大小；遇到未支持的算子抛 `ValueError: Unsupported operator: ...`。这与 PostgreSQL JSONB 的比较行为对齐，真实后端可以直接把 filter 下推到数据库查询。

mini 的 put 在入口做类型校验，是两边最直接的行为差异。

**`mini_langgraph/store.py · 第 50–59 行`（mini 内核）**

```python
    def put(self, namespace: Sequence[str] | str, key: str, value: dict) -> None:
        ns = _normalize_ns(namespace)
        if not ns:
            raise ValueError("Namespace cannot be empty.")
        if not isinstance(value, dict):
            raise TypeError("Store value must be a dict.")
        now = _now_iso()
        bucket = self._data.setdefault(ns, {})
        created = bucket[key]["created_at"] if key in bucket else now
        bucket[key] = {"value": copy.deepcopy(value), "created_at": created, "updated_at": now}
```

mini 先把 namespace 归一化为 tuple，空命名空间抛 `ValueError: Namespace cannot be empty.`；随后检查 value 是否为 dict，不是则抛 `TypeError: Store value must be a dict.`；已存在的 key 保留原 created_at，只更新 updated_at。真实 InMemoryStore 不做这一层前置 dict 类型断言，value 按字典语义参与后续批量操作；但快照实测中，向真实内存 store 直接 put 字符串会在内部序列化/字典展开路径抛 `ValueError: dictionary update sequence element #0 has length 1; 2 is required`，并非"任意类型都能存"。

Store 的基础操作契约上，`get(namespace, key)` 取不到返回 None；`search(namespace_prefix, query=None, filter=None, limit=10, offset=0)` 在前缀匹配的命名空间内过滤，query 负责相关度排序；`put(namespace, key, value)` 更新或创建；`delete(namespace, key)` 删除；`list_namespaces(prefix=None, suffix=None, max_depth=None, limit=100, offset=0)` 列出命名空间。命名空间前缀匹配是 tuple 层级比较：`("users",)` 前缀可以命中 `("users", "u1")`。检索语义上，mini 做子串严格匹配加词重叠打分，真实侧内存实现同样是词重叠，配置了 IndexConfig 和 embed 函数后可走向量相似度检索；快照中 query 命中的 key 集合两侧可能不同，因此 demo 只分别打印不判等。节点拿到 store 有两条途径：compile 时传入 `store=store`，节点函数的第二形参 `runtime.store` 可取；或在节点内调用 `get_store()`，真实侧实现是从 runtime 上下文取 `runtime.store`，mini 经 ContextVar 提供同样入口。

search 的处理流水线在真实后端上是分阶段的：先按 namespace_prefix 做命名空间前缀匹配，再应用 filter 结构化条件，然后按 query 做相关度打分排序，最后按 offset 跳过、limit 截断。内存实现没有持久化数据库，过滤与排序都在内存集合上完成；接入 Postgres 等后端时，namespace 前缀、filter 算子可以下推到查询层，query 走向量相似度检索。namespace 标签在真实侧有校验：标签不能为空字符串、不能是非字符串、不能包含点号，不合法时抛 InvalidNamespaceError；mini 的归一化只处理字符串切分与空元组，校验更宽松。

Item 与 SearchItem 的字段差异要注意：get 直接返回 Item，search 返回 SearchItem，多出来的 score 在无打分场景为 None；created_at 在记录已存在时保持原值，put 更新只刷新 updated_at，这与保留首次创建时间的行为一致。批量接口 `batch` 把多个 GetOp、SearchOp、PutOp、DeleteOp、ListNamespacesOp 合并执行，单个 API 是批量操作的语法包装；生产后端靠批量操作减少往返次数。

TTL 与 IndexConfig 在真实侧是概念级配置：TTLConfig 描述记录的过期时间与刷新策略，search 时 refresh_ttl 参数决定是否顺带刷新命中记录的过期时间；IndexConfig 描述向量索引，含 embed 嵌入函数、被嵌入字段 fields、嵌入维度 dims，配置了 embed 函数后 query 才走向量相似度，否则退化为关键词匹配。mini 的 InMemoryStore 接受 index 参数但直接忽略，只用词重叠打分，不实现 TTL 与向量索引。mini 的 search 流程为：先把 prefix 归一化，遍历排序后的命名空间做前缀比较，再对每条记录跑 filter 匹配，有 query 时计算子串命中与词命中分数，分数为 0 的记录剔除，最后按分数降序、命名空间、key 排序后截断 limit。filter 的嵌套字段用点号路径逐层下钻，算子 dict 要求恰好一个比较键；裸值走相等比较。

list_namespaces 按 prefix/suffix 做命名空间层级匹配，支持 max_depth 限制返回深度、offset 与 limit 分页；真实侧后缀匹配可以带 `*` 通配符，由 MatchCondition 记录 match_type 与 path，`_does_match` 对 prefix 和 suffix 分别正序、逆序逐元素比较，通配符元素直接跳过。delete 只移除指定 namespace 下的指定 key，不清理整棵命名空间树。Item 的相等性比较覆盖 value、key、namespace、created_at、updated_at，哈希只取 namespace 与 key，因此同一命名空间同一 key 的记录在集合语义上被视为同一对象。SearchItem 的 score 在关键词匹配场景为词命中分数，在向量检索场景为相似度分；排序时分数高的在前，分数相同再按命名空间与 key 稳定排序。

真实侧 `get_store()` 从 config 取 runtime，再返回 runtime.store；runtime 在任务准备阶段由内核注入，store 字段来自 compile 参数。mini 的 ContextVar 在任务执行前绑定 store，执行后 reset，避免并发任务之间串值。节点函数如果声明第二形参 runtime，可以直接访问 runtime.store，不必再调 get_store；两种入口拿到的是同一个 store 实例。

存储抽象的设计取舍上，把 Store 与 Checkpointer 解耦，是因为两者更新频率与生命周期不同：checkpointer 每个超步都可能写，生命周期绑定线程；Store 只在节点主动读写时访问，生命周期跨线程长期存在。检索与写入分离为 get/search/put/delete/list_namespaces，是为了让后端可以分别优化：get 是点查，走 key 定位；search 是前缀加过滤加打分，走索引；batch 批量接口减少往返。demo 中的 load 节点是典型的回填模式：先按 namespace 与 key 点查，取不到时给默认值而不是抛错，避免新用户首次进入时 Store 缺记录导致流程中断。value 的可过滤字段来自 value dict 本身，filter 只能命中已存入的键，未存入的偏好无法参与查询。

命名空间设计建议按稳定层级划分，例如按场景、用户、文档分层，避免把所有记录塞进同一个 namespace；key 用业务内稳定标识，不要用易变的会话序号。跨线程读取画像时，namespace 里带上用户标识，search 前缀只圈到场景层，再由 filter 或 query 缩小范围，这样新用户进入时缺记录不会影响其他用户的检索。

### 四、动手验证

对应 demo：`demos/demo_09_store_memory.py`，快照：`outputs/expected/demo_09_store_memory.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_09
```

快照实测结果如下表。

| 场景 | mini 实测 | 真实 langgraph 实测 | 一致性 |
| --- | --- | --- | --- |
| 命名空间读取 | by_ns `[[["users", "u1"], "profile"], [["users", "u2"], "profile"]]`；by_filter `["profile"]`；by_query `["profile"]`；miss `null`；missing_ns `[]` | by_ns、by_filter 相同；by_query `["profile", "profile"]`；miss、missing_ns 相同 | `same by_ns: True`，`same by_filter: True`；query 命中集合可能不同，仅分别打印 |
| 跨线程复用 | 同一 store 注入图，t1、t2 都读 u1 画像，preference 均为"成本类，关注线束/BOM"，跨线程一致 True | t2 preference 相同，`same preference: True` | 画像不随 thread_id 消失 |
| 非 dict 值 | `TypeError: Store value must be a dict.` | `ValueError: dictionary update sequence element #0 has length 1; 2 is required` | 两侧都不接受裸字符串，但报错类型与文案不同 |

快照里 by_ns 是嵌套列表，namespace 被序列化成 list 后与 key 成对出现；miss 为 null 表示 get 取不到记录，missing_ns 为空列表表示不存在的命名空间 search 返回空。跨线程一致 True 说明画像来自 Store 实例而非线程快照：两个 thread_id 的 checkpointer 历史互相独立，共享的只是注入的同一个 store 对象。query 命中集合两侧不同，是因为 mini 做严格子串加词重叠，真实内存实现的词重叠打分口径略有差异，demo 只分别打印 by_query 不做判等；接入向量索引后，命中集合还会随嵌入模型变化。

小实验（不改快照）：在 filter 里换用 `$ne`、`$gte`、`$lt` 等算子，核对 level 字段的命中条目；再新增一条记录到 `("users", "u3")` 命名空间，观察 search 前缀 `("users",)` 与 `("users", "u1")` 的命中差异。Store 数据随 InMemoryStore 实例存活，线程结束、进程退出后不复存在。

### 五、自测题与答案

1. Store 与 Checkpointer 的分工是什么？
答：Checkpointer 保存线程内状态快照，支撑跨 invoke 累积、中断恢复与历史回溯；Store 保存跨线程长期记忆（画像、偏好、长期事实），不参与通道归并和中断恢复。

2. namespace 与 key 的组织方式是什么？`search(("users",), ...)` 能命中哪些命名空间？
答：namespace 是 tuple 层级路径，key 是命名空间内唯一字符串。前缀匹配 tuple 长度，`("users",)` 可命中 `("users", "u1")`、`("users", "u2")` 这类更深层级的记录。

3. filter 支持哪六个比较算子？`$gt` 两侧值如何比较？
答：`$eq` `$ne` `$gt` `$gte` `$lt` `$lte`；大小比较时两侧被转成 float 再比较，未支持的算子抛 ValueError。

4. 节点运行时通过哪两种方式拿到 store？
答：一是 compile 时传入 `store=store`，从节点函数第二形参 `runtime.store` 读取；二是节点内调用 `get_store()`，由运行时 ContextVar 取回注入的 store 实例。

5. 向 mini Store put 非 dict value 会发生什么？真实侧是否同样前置校验？
答：mini 抛 `TypeError: Store value must be a dict.`；真实 InMemoryStore 不做前置 dict 类型断言，但裸字符串在内部字典展开路径仍会抛 ValueError，并非任意类型可直接存储。

## 第 10 章 流式模式

### 一、本章目标与前置

本章目标是把执行内核产出的事件拆开看：讲清 `stream_mode` 家族里每个模式的事件形状、产生时机和典型用途，节点内如何写自定义进度事件，debug 模式的开启前提，多模式组合时的返回形态，以及流式与 invoke 的关系。工程上，流式事件是前端进度条、增量渲染、工具调用过程展示、调试观测的数据源；invoke 本质上是把同一条执行流只取最终结果。

前置是第三到第五章的超步模型与任务调度：事件产生在任务派发、任务完成、超步结束等不同时机；也依赖第六章 checkpointer 的概念，checkpoints 模式的事件形状与 `get_state()` 快照同源。mini 内核不支持 messages 模式，这一差异在失败路径一节明确说明。

流式与非流式的关系是理解本章的总纲：invoke 内部走同一条执行流，只是在每个事件点只收集最终通道结果，丢弃过程事件；stream 在同一调度过程中把事件按所选模式递交给调用方，不改变超步划分、并发顺序与 reducer 归并。工程上，前端进度条消费 tasks/custom 事件，对话界面增量渲染 messages/values，观测面板消费 debug/tasks/checkpoints，选型时先确定下游需要什么粒度，再决定开哪些模式。多模式组合不会让图跑多遍，所有事件来自同一次执行；异步入口 astream 与流式的模式语义一致，只是事件迭代为异步生成器。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| stream_mode | 流式输出模式选择器，单模式传字符串，多模式传字符串列表 | langgraph/pregel/main.py；mini_langgraph/graph.py |
| values | 每步结束后输出完整状态快照，含 interrupts | langgraph/types.py；mini_langgraph/graph.py |
| updates | 按任务输出节点名到其写入字段的映射；同一超步多个任务分别成条 | langgraph/types.py；mini_langgraph/graph.py |
| custom | 节点内通过 StreamWriter 主动写出的任意自定义事件 | langgraph/types.py；mini_langgraph/config.py |
| debug | 逐任务的调试事件，含 step、timestamp、type、payload；仅在 compile(debug=True) 时真正产出 | langgraph/types.py；mini_langgraph/graph.py |
| tasks | 任务派发与完成两类事件，start 事件带 triggers，result 事件带 result/error/interrupts | langgraph/types.py；mini_langgraph/graph.py |
| checkpoints | 检查点创建事件，形状与 get_state() 返回的快照同源 | langgraph/types.py |
| messages | LLM 消息 token 级流式事件，data 为 (message, metadata) 二元组；mini 不支持 | langgraph/types.py；mini_langgraph/graph.py |
| get_stream_writer() | 节点内取得 StreamWriter 函数，调用即写一条 custom 事件 | langgraph/config.py；mini_langgraph/config.py |

### 三、真实源码逐段讲解

各模式的事件结构在 types.py 里定义为 TypedDict，data 字段承载该模式的载荷。

**`site_packages/langgraph/types.py · 第 329–397 行`（真实源码）**

```python
class ValuesStreamPart(TypedDict, Generic[OutputT]):
    """Stream part emitted for `stream_mode="values"`.

    `data` contains the full state after each step, as returned by `read_channels()`.
    """

    type: Literal["values"]
    ns: tuple[str, ...]
    data: OutputT
    interrupts: tuple[Interrupt, ...]


class UpdatesStreamPart(TypedDict):
    """Stream part emitted for `stream_mode="updates"`.

    `data` maps node names to their outputs. May also contain
    `__interrupt__` (tuple of `Interrupt` dicts) and `__metadata__` keys.
    """

    type: Literal["updates"]
    ns: tuple[str, ...]
    data: dict[str, Any]


class MessagesStreamPart(TypedDict):
    """Stream part emitted for `stream_mode="messages"`.

    `data` is a 2-tuple of `(message, metadata)` where `message` is a
    `BaseMessage` (e.g. `AIMessageChunk`) and `metadata` is a dict containing
    keys like `langgraph_step`, `langgraph_node`, `langgraph_triggers`, etc.
    """

    type: Literal["messages"]
    ns: tuple[str, ...]
    data: tuple[AnyMessage, dict[str, Any]]


class CustomStreamPart(TypedDict):
    """Stream part emitted for `stream_mode="custom"`.

    `data` is whatever value was passed to `StreamWriter` inside a node.
    """

    type: Literal["custom"]
    ns: tuple[str, ...]
    data: Any


class CheckpointStreamPart(TypedDict, Generic[StateT]):
    """Stream part emitted for `stream_mode="checkpoints"`."""

    type: Literal["checkpoints"]
    ns: tuple[str, ...]
    data: CheckpointPayload[StateT]


class TasksStreamPart(TypedDict):
    """Stream part emitted for `stream_mode="tasks"`.

    For task start events, `data` is a `TaskPayload` with `id`, `name`,
    `input`, and `triggers` keys.

    For task result events, `data` is a `TaskResultPayload` with `id`,
    `name`, `error`, `interrupts`, and `result` keys.
    """

    type: Literal["tasks"]
    ns: tuple[str, ...]
    data: TaskPayload | TaskResultPayload
```

`ValuesStreamPart.data` 是 `read_channels()` 读到的完整状态；`UpdatesStreamPart.data` 是节点名到输出的映射，也可能出现 `__interrupt__`、`__metadata__` 保留键；`MessagesStreamPart.data` 是消息与 metadata 的二元组；`CustomStreamPart.data` 就是 writer 传入的任意值；`CheckpointStreamPart.data` 是检查点载荷；`TasksStreamPart.data` 区分 start 的 TaskPayload（id、name、input、triggers）与 result 的 TaskResultPayload（id、name、error、interrupts、result）；`DebugStreamPart.data` 是调试载荷。所有 part 都带 `type` 与 `ns` 字段，ns 是事件所属的命名空间。

事件由循环内核的 `_emit` 统一发出，模式未被请求时直接丢弃。

**`site_packages/langgraph/pregel/_loop.py · 第 1651–1685 行`（真实源码）**

```python
    def _emit(
        self,
        mode: StreamMode,
        values: Callable[P, Iterator[Any]],
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> None:
        if self.stream is None:
            return
        debug_remap = mode in ("checkpoints", "tasks") and "debug" in self.stream.modes
        if mode not in self.stream.modes and not debug_remap:
            return
        for v in values(*args, **kwargs):
            if mode in self.stream.modes:
                self.stream((self.checkpoint_ns, mode, v))
            # "debug" mode is "checkpoints" or "tasks" with a wrapper dict
            if debug_remap:
                self.stream(
                    (
                        self.checkpoint_ns,
                        "debug",
                        {
                            "step": self.step - 1
                            if mode == "checkpoints"
                            else self.step,
                            "timestamp": datetime.now(UTC).isoformat(),
                            "type": "checkpoint"
                            if mode == "checkpoints"
                            else "task_result"
                            if "result" in v
                            else "task",
                            "payload": v,
                        },
                    )
                )
```

`_emit` 先判断 stream 是否存在，再判断请求模式是否在 `self.stream.modes` 里；未命中则直接 return。一个值得注意的设计是 debug 重映射：当请求了 debug 模式时，checkpoints 与 tasks 的底层事件会被包上一层 `{"step": ..., "timestamp": ..., "type": "task"|"task_result"|"checkpoint", "payload": v}` 再以 debug 类型发出。step 的口径在这里也能看到：checkpoints 事件用 `self.step - 1`，tasks 事件用 `self.step`。事件发出后，`output_writes` 按 writes 首通道分支处理：INTERRUPT 写入走 updates/values 携带中断，ERROR 写入不外发 updates，普通写入走 updates，非缓存完成的任务再补 tasks result 事件。

mini 的模式合法性校验集中在 `_modes`。

**`mini_langgraph/graph.py · 第 833–848 行`（mini 内核）**

```python
    def _modes(self, stream_mode: Any) -> tuple[list[str], bool]:
        if isinstance(stream_mode, str):
            modes = [stream_mode]
            single = True
        else:
            modes = list(stream_mode)
            single = False
        allowed = {"values", "updates", "custom", "debug", "tasks", "checkpoints"}
        for m in modes:
            if m == "messages":
                raise ValueError(
                    "stream_mode='messages' is not supported by mini_langgraph (needs a streaming chat model); "
                    "use stream_mode='custom' with get_stream_writer() instead."
                )
            if m not in allowed:
                raise ValueError(f"Unsupported stream_mode {m!r}; supported: {sorted(allowed | {'messages (real only)'})}")
```

单模式传字符串时 `single=True`，yield 裸 chunk；列表模式时 `single=False`，yield `(mode, chunk)` 元组。允许集合为 values、updates、custom、debug、tasks、checkpoints；遇到 messages 抛 `ValueError: stream_mode='messages' is not supported by mini_langgraph (needs a streaming chat model); use stream_mode='custom' with get_stream_writer() instead.`；其他未知名抛 ValueError 并列出支持集合。

七种模式的产生时机对照如下：values 在每个超步结束后发完整状态；updates 在任务完成后按任务发写入映射，并行分支各自一条；custom 由节点内 `get_stream_writer()` 取得 writer，`writer(任意值)` 即时发出，不经过状态通道；debug 只在 compile(debug=True) 时产出任务级细节，真实侧 debug 还会附带 checkpoint 类型事件，mini 只有 task 与 task_result；tasks 分派发（start）与完成（result）两条，start 带 triggers，result 带结果或错误；checkpoints 在检查点落盘时发快照；messages 需要流式聊天模型，按 token 增量产出。多模式组合时，`stream` 返回的是 `(mode, chunk)` 二元组流，demo 中 `["updates", "values"]` 共 8 条，values 与 updates 交错出现。invoke 与 stream 的关系是：invoke 内部跑同一条执行流，只收集最终结果而丢弃各模式事件；stream 不改变图的调度与归并，只是在执行过程中把事件递交给调用方。

各模式的事件时机可以对照执行循环：任务派发时产生 tasks 的 start 事件，payload 里有 id、name、input、triggers；任务完成时产生 tasks 的 result 事件，payload 里有 result、error、interrupts；超步结束、通道归并后产生 values 事件；任务的写入映射整理后产生 updates 事件；检查点落盘时产生 checkpoints 事件；节点内调用 writer 即时产生 custom 事件。messages 事件依附在聊天模型的流式调用上，模型每吐出一段 token 就推一条，其他模式不依赖模型流式能力。

tasks 事件的字段契约：start 的 TaskPayload 含 id、name、input、triggers，triggers 是触发该任务的通道名元组；result 的 TaskResultPayload 含 id、name、error、interrupts、result，任务正常完成时 error 为 None，中断时 interrupts 携带中断对象。checkpoints 事件的 data 与 get_state() 返回的快照同源，包含 values、next、metadata、tasks 等字段。updates 事件的 data 除节点写入映射外，还可能出现 `__interrupt__`、`__metadata__` 保留键，解析时要先排除保留键再取业务字段。output_writes 按写入首通道分流：首通道为 INTERRUPT 时，构造中断载荷走 updates 与 values 输出；首通道为 ERROR 时不外发 updates，错误随 tasks result 事件携带；普通写入先发 updates，非缓存的任务再补 tasks result。隐藏标签的任务直接跳过事件外发，子图内部任务在 subgraphs 未开启时同样不上抛。

事件模式的集合在真实侧由 `_collect_stream_modes` 汇总：各注册事件转换器声明自己 required 的模式，v3 事件流取这些模式的并集，转换器没有声明的模式内核不产生事件。`_emit` 是所有事件的统一出口：先校验当前 stream 是否存在、请求模式是否在 modes 集合里，未命中直接丢弃；命中后把 `(checkpoint_ns, mode, value)` 交给流消费者。debug 重映射复用同一出口，避免为调试模式另写一套事件分发。

writer 在非流式上下文返回 no-op 函数：即使节点内调用了 `get_stream_writer()`，只要当前没有请求 custom 模式，写入会被丢弃而不是报错，这保证节点代码可以同时跑在 invoke 和 stream 两种入口下。debug 事件是对底层 tasks 与 checkpoints 事件的包装：type 区分 task、task_result、checkpoint，payload 是原始事件载荷，step 与 timestamp 由循环内核统一填入。真实侧 debug 流还会把 updates/values 额外打印到控制台作为调试噪声，demo 在真实对照时临时屏蔽了 stdout，快照只保留 debug 事件类型序列。mini 的 debug 事件只覆盖 task 与 task_result，step 从 0 起；真实 step 从 1 起且包含 checkpoint 类型事件，这是两侧已实测的口径差异。messages 事件的 metadata 字典包含 langgraph_step、langgraph_node、langgraph_triggers、langgraph_path 等溯源信息，消费方可以据此把模型 token 归到具体节点；data 二元组的第一项是 BaseMessage 或其分片，第二项是 metadata。checkpoints 事件的 data 是 CheckpointPayload，与 get_state() 快照共享 values、next、metadata 等结构，适合用来在界面上回放状态轨迹。真实 stream 还提供 print_mode：它接受与 stream_mode 相同的模式集合，但只把事件打印到控制台做调试，不影响输出流与图的结果；output_keys 可以限制只流式输出指定通道，默认全部非上下文通道。

组合模式的去重与顺序上，mux 收集请求的全部模式，事件产生时按当时的模式集合分发；迭代器顺序与事件在执行流中出现的顺序一致，消费者不应假设模式按固定字母序排列。tasks 事件与 debug 事件有对应关系：debug 的 task 事件包装 tasks start，task_result 事件包装 tasks result，checkpoint 事件包装 checkpoints 事件，只是外层补了 step、timestamp 与 type 字段。values 事件在超步结束后生成，包含当时全部通道值；updates 事件只反映任务本次写入的字段，不包含未变化的字段，因此不能用 updates 重建完整状态，需要完整状态时必须消费 values 或 checkpoints。

### 四、动手验证

对应 demo：`demos/demo_10_stream_modes.py`，快照：`outputs/expected/demo_10_stream_modes.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_10
```

快照实测结果如下表。

| 模式 | mini 实测 | 真实 langgraph 实测 | 一致性 |
| --- | --- | --- | --- |
| updates | 4 条：`{"a": ["log"]}`、`{"b": ["log"]}`、`{"c": ["log"]}`、`{"d": ["log"]}` | 条数 4 | `same updates 条数: True` |
| values | 4 条，每条状态键 `["log"]` | 条数 4 | `same values 条数: True` |
| custom | 1 条：`{"node": "b", "note": "并行分支 b 写自定义进度事件"}` | — | 由节点内 writer 写出 |
| tasks | 8 条：a(task/result)、b(task)、c(task)、b(result)、c(result)、d(task/result) | 名称序列完全相同 | `same tasks 名称序列: True` |
| debug | 8 条：task/task_result 交替，step mini 从 0 起（0、0、1、1、1、1、2、2） | 类型序列 `task, task_result, task, task, task_result, task_result, task, task_result` | `same debug 类型序列: True`；真实另有 checkpoint 类型事件 |
| 组合模式 | `["updates", "values"]` 共 8 条，(mode, chunk) 交错 | 条数 8 | `same list 条数: True` |
| messages | `ValueError: stream_mode='messages' is not supported by mini_langgraph ...` | 真实可用 | 仅 mini 抛错 |

组合模式下 chunk 形态由 single 标志决定：单模式时迭代器直接产出 chunk，多模式时产出 `(mode, chunk)` 二元组，消费方先用第一个元素判断模式，再解析第二个元素。快照中 values 与 updates 交错出现，顺序由超步内任务完成和通道归并的时机决定，而不是固定先输出全部 updates 再输出 values。updates 条数与任务数对应：demo 四个节点各一条；values 条数与超步数对应，并行分支在同一超步内归并，因此 values 不会按任务翻倍。custom 事件条数等于节点内 writer 的调用次数，它不经过状态通道，因此不会反映在 values 快照里。

条数对照上，updates 与任务一一对应，并行任务各成一条；values 与超步一一对应，同一超步内的并行分支归并为一条快照；tasks 事件数等于任务数的两倍（start 加 result）；custom 条数等于 writer 调用次数。debug 条数在 mini 与 tasks 事件数相同，真实侧因 checkpoint 事件更多。invoke 虽然默认以 values 模式取最终结果，但也可以在 invoke 参数上指定 stream_mode 控制最终返回值的形态；stream 本身不提供结果聚合，消费方需要自行把事件归并成最终状态。节点内 writer 写出的 custom 事件不进入状态通道，因此后续节点读不到它，需要持久化的信息必须在节点返回值里写入通道，或主动 put 到 Store。

小实验（不改快照）：把 stream_mode 换成 `["tasks", "custom", "checkpoints"]`，观察三类事件在输出流中的先后次序；再对比 compile 时不传 debug 与传 `debug=True` 时 debug 事件条数差异。注意 tasks 的 start/result 配对在并行超步内可能交错，不能假设同一任务的两条事件一定相邻。

把流式事件接到前端时，通常给每个事件补上节点名与超步号再推给客户端，界面即可按超步重建执行过程；若只消费 values 模式，前端看到的是每一步的完整状态，事件体积随状态膨胀，需要配合第 27 章的预算与裁剪策略，避免把全部历史一起推给浏览器。

### 五、自测题与答案

1. values 与 updates 两种模式的事件形状和产生时机有何不同？
答：values 在每个超步结束后发完整状态快照；updates 在任务完成后按任务发"节点名到写入字段"的映射，同一超步多个并行任务分别成条。

2. custom 事件由谁产生？节点内如何取得 writer？
答：custom 事件由节点内主动写出，调用 `get_stream_writer()` 取得 writer，`writer(任意值)` 即时发出一条 custom chunk；事件不经过状态通道，内容不受 reducer 约束。

3. debug 模式在什么前提下才产出事件？真实与 mini 的 debug 事件有何差异？
答：debug 事件需要 compile(debug=True)；真实侧除 task、task_result 外还有 checkpoint 类型事件，step 口径从 1 起，mini 只有 task/task_result 且 step 从 0 起。

4. 多模式组合时返回值的形状是什么？
答：stream_mode 传列表时返回 `(mode, chunk)` 二元组流，模式名标识该 chunk 属于哪个模式；单模式传字符串时直接 yield chunk。

5. 为什么 mini 调用 messages 模式会抛 ValueError？真实侧 messages 的 data 是什么？
答：messages 依赖流式聊天模型按 token 增量产出，mini 内核不接入聊天模型，故抛 ValueError；真实侧 data 为 `(message, metadata)` 二元组，metadata 含 step、node、triggers 等信息。

# 第三篇 RAG 图模式

本篇把前两篇建立的状态、通道、条件边、检查点等机制落到一类最常见的工程形态上：检索增强生成（RAG）。我们不追求花哨的编排，而是按工程闭环逐层推进：先跑通“检索→生成”的最小图，再依次加入条件路由、查询改写与多轮累积、检索质量门控、生成后依据校验、多源检索分发。每一章都给出可离线运行的 mini 内核实现、真实 langgraph 1.3.6 的对照结果，以及字段级契约、失败路径与设计取舍。

## 第 11 章 最小 RAG 图

本章从一张只有两个节点的 RAG 图讲起：`retrieve` 节点读问题、取回证据，`generate` 节点依据证据生成回答。目标是把状态字段设计、通道类型选择、脚本化模型接入、检查点多轮累积和 invoke 返回值形状一次性对齐，先跑通最小闭环，再在后续章节叠加条件、改写与门控。

### 一、本章目标与前置

读完本章你应当能够：独立定义一张 RAG 状态 schema，区分哪些字段用 `LastValue` 覆盖、哪些字段用 reducer 累积；用脚本化模型替代真实大模型完成离线闭环；解释同一 `thread_id` 下两次 `invoke` 之间状态如何沿检查点累积；说出 `invoke` 返回字典里各字段的来源与覆盖语义。

前置知识：第一篇已经讲清 TypedDict 状态 schema、`Annotated[T, reducer]` 注解如何折叠为 reducer 通道、普通字段如何落到 `LastValue` 通道；第二篇讲过 checkpointer 的存取契约与 `config={"configurable": {"thread_id": ...}}` 的绑定方式。本章不再重复这些机制的调度细节，只把它们套到 RAG 场景上。

本章对应的教学内核是 `mini_langgraph` 的 `graph.py`、`channels.py`，真实侧对应 `langgraph/graph/state.py`、`langgraph/pregel/main.py` 与 `langgraph/channels/last_value.py`。演示代码为 `demos/demo_11_minimal_rag_graph.py`，前置课 `demos/prelude_01_first_rag_graph.py` 是同一张图的单轮对照版本，本章的多轮版本在它基础上接入了检查点。

最小 RAG 图刻意不做三件事：不做寒暄与事实问题的路由，不做查询改写，不做检索分数门控。这三件事分别是第 12、13、14 章的主题。本章先把“证据进得来、答案出得去、历史留得住”这条主链路夯实。

放到成本工程场景里看，RAG 闭环解决的是“答复必须挂在现有成本材料上”的问题：线束选型依据、BOM 占比、供应商报价差异、成本预测输入，都来自知识库文档而不是模型记忆。一张最小 RAG 图的状态设计围绕三条数据流展开：问题从输入进入状态，检索结果 `docs` 进入状态供生成节点读取，最终答复 `answer` 从状态输出；`history` 则记录跨轮过程，便于回放与对照。字段设计的第一原则是先判断生命周期：只在本轮使用、被新值整体替换的字段走 `LastValue`；需要跨轮追加、合并的字段走 reducer 通道。这条原则在后续章节的门控、多源路由里同样适用。

本章的离线闭环刻意不接真实大模型。`ScriptedModel` 按脚本顺序返回固定答复，使每次运行的输出可复现、可与快照逐字比对；图结构、状态折叠、检查点累积这些引擎行为不依赖模型质量，先用脚本模型跑通，后续章节再把模型调用替换回去。读者在自己的工程里替换模型时，节点签名与状态契约不需要改动，这也是图编排相对直接写调用链的好处之一。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| RAGState | 描述检索增强问答状态的 TypedDict，本章含 `question`、`docs`、`answer`、`history` 四个字段 | `mini_langgraph/graph.py` ↔ `langgraph/graph/state.py` |
| LastValue 通道 | 普通字段默认通道，每个超步只允许写一次，新值覆盖旧值；`docs` 字段不挂 reducer 时即此语义 | `mini_langgraph/channels.py` ↔ `langgraph/channels/last_value.py` |
| reducer 累积通道 | `Annotated[list, reducer]` 注解对应的二元聚合通道，新值按 `reducer(旧值, 新值)` 折叠，`history` 字段用它跨轮累积 | `mini_langgraph/channels.py` ↔ `langgraph/channels/binop.py` |
| ScriptedModel | 脚本化对话模型，按 replies 顺序依次返回 `AIMessage`，耗尽后重复最后一条，用于离线闭环与确定性快照 | `demos/_support.py` ↔ 真实 langchain-core 消息对象 |
| 检查点多轮累积 | 同一 `thread_id` 再次 `invoke` 时，运行时先恢复上一检查点，再把本轮输入折叠进通道，未传字段保留快照值 | `mini_langgraph/graph.py` ↔ `langgraph/pregel/main.py` |
| invoke 返回值 | `stream_mode="values"` 下 `invoke` 返回最新一份已置位通道组成的字典；有中断时额外合并 `__interrupt__` 键 | `mini_langgraph/graph.py` ↔ `langgraph/pregel/main.py` |
| 消息角色序列 | 历史消息逐条提取 `role`（user/assistant/tool）形成的序列，用于 mini 与真实两侧对照多轮历史是否对齐 | `mini_langgraph/messages.py` ↔ `langchain_core/messages` |
| 超步 BSP 调度 | 同一超步内节点读同一份状态快照，超步结束后统一归并写入再计算下一超步，节点返回 dict 即状态更新 | `mini_langgraph/graph.py` ↔ `langgraph/pregel/_algo.py` |

### 三、真实源码逐段讲解

先看状态 schema 在真实侧是如何被翻译成通道的。真实 `StateGraph` 在构造时读取类型注解：带 `Annotated` 且第二个参数是可调用对象的字段，走 reducer 通道；其余字段走 `LastValue`。mini 内核的 `channels_from_schema` 做的是同一件事，下面这段是 mini 侧的完整实现。

**`mini_langgraph/graph.py · 第 66–87 行`（mini 内核）**

```python
def channels_from_schema(schema: Any) -> dict[str, Callable[[], BaseChannel]]:
    """TypedDict → {字段名: 通道工厂}；``Annotated[T, reducer]`` 走 BinaryOperatorAggregate。"""
    try:
        hints = get_type_hints(schema, include_extras=True)
    except Exception:
        hints = dict(getattr(schema, "__annotations__", {}))
    if not hints:
        raise ValueError(f"State schema {schema!r} has no annotated fields.")
    specs: dict[str, Callable[[], BaseChannel]] = {}
    for name, hint in hints.items():
        origin = get_origin(hint)
        if origin is typing.Annotated:
            args = get_args(hint)
            base, extras = args[0], list(args[1:])
            reducer = next((e for e in extras if callable(e)), None)
            if reducer is not None:
                specs[name] = (lambda r=reducer, t=base: BinaryOperatorAggregate(t, r))
                continue
            specs[name] = (lambda t=base: LastValue(t))
        else:
            specs[name] = (lambda t=hint: LastValue(t))
    return specs
```

这段代码遍历 schema 的类型提示，先用 `get_origin` 判断是否为 `typing.Annotated`。是 `Annotated` 时，从参数里取第一个可调用对象作为 reducer：找到就生成 `BinaryOperatorAggregate` 工厂，找不到就退回 `LastValue`；不是 `Annotated` 的普通字段直接落 `LastValue`。这里有两个容易踩的坑：其一，reducer 必须是可调用对象，写成普通类型注解不会被识别为通道折叠；其二，`LastValue` 字段在同一超步被两个节点同时写，会触发单写保护异常，两侧文案一致：`At key 'x': Can receive only one value per step. Use an Annotated key to handle multiple values.`

通道工厂在图编译时为每个字段生成一个通道实例，通道内部用 `MISSING` 表示从未写入，与“写入空列表”区分开：从未写入的字段在快照里不出现，写入空列表则是一个已置位的空值。`get_type_hints` 解析失败时退回读取 `__annotations__`；schema 完全没有字段时 mini 侧抛 `ValueError: State schema ... has no annotated fields.`。真实侧对空 schema 的校验同样在构造期完成，而不是等到首次调度。理解“未写入”与“写入空值”的区别，是排查多轮状态缺失问题的基础：快照里缺字段通常是通道未置位，而不是 reducer 丢了值。

对照真实侧的节点注册入口。真实 `add_node` 把传入的函数或可运行对象登记到节点表，节点名默认取函数 `__name__`，也允许显式传入字符串名；本章 demo 用的就是显式字符串名 `add_node("retrieve", retrieve_node)`。

**`site_packages/langgraph/graph/state.py · 第 380–395 行`（真实源码）**

```python
    def add_node(
        self,
        node: StateNode[NodeInputT, ContextT],
        *,
        defer: bool = False,
        metadata: dict[str, Any] | None = None,
        input_schema: None = None,
        retry_policy: RetryPolicy | Sequence[RetryPolicy] | None = None,
        cache_policy: CachePolicy | None = None,
        error_handler: StateNode[Any, ContextT] | None = None,
        destinations: dict[str, str] | tuple[str, ...] | None = None,
        timeout: float | timedelta | TimeoutPolicy | None = None,
        trace_policy: TracePolicy | None = None,
        **kwargs: Unpack[DeprecatedKwargs],
    ) -> Self:
        """Add a new node to the `StateGraph`, input schema is inferred as the state schema.
```

真实侧 `add_node` 还支持 `retry_policy`、`cache_policy`、`error_handler`、`timeout`、`destinations` 等较宽的签名，这些是生产编排的扩展位；mini 内核只保留了节点名、函数体、重试策略与元数据这几个最小字段。失败路径上：节点名与 `START`、`END` 重名、节点名含冒号、重复登记、动作既不可调用也不是子图，都会在注册期或编译期抛 `ValueError`，而不是等到运行时才暴露。

节点函数的返回契约在两侧是一致的：返回普通字典就是状态更新，键必须是 schema 中已有的通道；返回 `None` 表示本节点不写状态；返回 `Command` 时同时携带更新与跳转指令。节点入参默认读完整状态快照，也可声明 `input_schema` 只取字段子集；需要配置对象时第二参数签名识别为 `config`，需要运行时上下文时识别为 `runtime`。本章两个节点都返回字典，`retrieve_node` 写 `docs` 与 `history`，`generate_node` 写 `answer` 与 `history`，没有越出 schema 的键。

再看 `LastValue` 通道的写入语义。真实 `channels/last_value.py` 的 `update` 接收本超步对该字段的若干次写入，空列表直接返回未变化；写入次数不等于 1 就抛 `InvalidUpdateError`，通过后取最后一个值覆盖。

**`site_packages/langgraph/channels/last_value.py · 第 54–70 行`（真实源码）**

```python
    def update(self, values: Sequence[Value]) -> bool:
        if len(values) == 0:
            return False
        if len(values) != 1:
            msg = create_error_message(
                message=f"At key '{self.key}': Can receive only one value per step. Use an Annotated key to handle multiple values.",
                error_code=ErrorCode.INVALID_CONCURRENT_GRAPH_UPDATE,
            )
            raise InvalidUpdateError(msg)

        self.value = values[-1]
        return True

    def get(self) -> Value:
        if self.value is MISSING:
            raise EmptyChannelError()
        return self.value
```

这正是本章 `docs` 字段的语义：它是普通 `list` 字段，没有挂 reducer，所以每次 `retrieve` 节点返回的新证据列表整体覆盖上一轮的证据，而不是把两轮文档拼在一起。快照里第二轮 `docs` 变成 `["d_bom", "d_pred"]`，就是覆盖语义的直接结果。与之相对，`history` 挂了列表拼接 reducer，两轮消息逐轮追加，不会被覆盖。

`docs` 选择覆盖还是累积是一个显式设计取舍，不是默认值问题。覆盖语义下，每轮答复只基于本轮检索证据，避免旧证据污染新问题；如果业务需要跨轮保留候选材料，有两条做法：一是把 `docs` 改为 reducer 字段并在节点内按 key 去重，第 13 章的改写节点正是这么做；二是另开一个 `evidence` 累积字段，与本轮 `docs` 区分。本章选覆盖，是因为最小闭环里每轮问题独立，历史证据由 `history` 字段承担，不需要跨轮保留材料。

mini 侧的 `LastValue` 实现与真实侧逐行对应：`values` 为空返回 `False`，长度大于 1 抛同样文案的异常，否则 `self.value = values[-1]` 并自增版本号。

**`mini_langgraph/channels.py · 第 62–75 行`（mini 内核）**

```python
class LastValue(BaseChannel):
    """每个超步最多一次写入；同一超步两个节点都写同一 key 会抛 InvalidUpdateError（真实文案一致）。"""

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        if len(values) > 1:
            raise InvalidUpdateError(
                f"At key '{self.key}': Can receive only one value per step. "
                "Use an Annotated key to handle multiple values."
            )
        self.value = values[-1]
        self.version += 1
        return True
```

最后看对外调用入口。真实 `Pregel.invoke` 在 `stream_mode="values"` 下驱动一次流式循环，收集 `values` 流的最新快照作为返回值；若流里出现中断记录，再把中断合并进返回字典。

**`site_packages/langgraph/pregel/main.py · 第 4001–4020 行`（真实源码）**

```python
    def invoke(
        self,
        input: InputT | Command | None,
        config: RunnableConfig | None = None,
        *,
        context: ContextT | None = None,
        stream_mode: StreamMode = "values",
        print_mode: StreamMode | Sequence[StreamMode] = (),
        output_keys: str | Sequence[str] | None = None,
        interrupt_before: All | Sequence[str] | None = None,
        interrupt_after: All | Sequence[str] | None = None,
        durability: Durability | None = None,
        control: RunControl | None = None,
        version: Literal["v1", "v2"] = "v1",
        **kwargs: Any,
    ) -> dict[str, Any] | Any:
        """Run the graph with a single input and config.

        Args:
            input: The input data for the graph. It can be a dictionary or any other type.
```

签名上 `input` 可以是字典、`Command` 或 `None`：字典是普通状态输入，`Command` 用于恢复挂起任务，`None` 表示沿检查点继续。`config` 携带 `thread_id`，`stream_mode` 默认 `"values"`，返回值在 values 模式下就是最新状态字典。需要注意：返回字典只包含已经置位的通道，从未写入的字段不会出现；`history` 这类 reducer 通道在检查点恢复后会沿历史折叠出完整列表。

`ScriptedModel` 的接入方式值得单独说清。`generate_node` 闭包携带消息模块引用，构造 `HumanMessage` 与 `AIMessage` 时分别用 mini 消息类或 langchain-core 消息类，模型实例按脚本答复列表依次返回，调用次数超出列表长度后重复最后一条。这样同一份图代码在两侧各跑一遍，快照对照时只比较证据键、答复文本、历史条数与角色序列，不比较消息对象类型。`invoke` 返回值形状上，values 模式返回最新快照字典；若循环中产生中断，返回字典会把中断记录合并到 `__interrupt__` 键；非 values 模式返回分块列表，本章不使用。

设计取舍上，最小闭环把模型调用收口在 `generate` 节点内部：闭包携带消息模块引用，`ScriptedModel` 按脚本顺序返回固定答复，同一份图代码在 mini 与真实两侧各跑一遍，对照字段是否对齐，而不必依赖网络与真实大模型。

### 四、动手验证

运行命令（在 `langgraph_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_11
```

对应快照 `outputs/expected/demo_11_minimal_rag_graph.txt`。第一轮 mini 运行结果如下：问题为“铜价上涨对低压线束单价有什么影响”，`docs` 命中 `["d_harness", "d_alum"]`，`answer` 为“依据 d_harness：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%”，`history` 含两条 assistant 消息：`retrieve:2` 与生成答复。

| 轮次 | 字段 | mini 实测值 | 语义说明 |
| --- | --- | --- | --- |
| 第一轮 | `docs` | `["d_harness", "d_alum"]` | LastValue 覆盖，本轮检索结果整体写入 |
| 第一轮 | `history` | 2 条 assistant 消息 | reducer 累积，retrieve 与 generate 各追加一条 |
| 第二轮 | `docs` | `["d_bom", "d_pred"]` | LastValue 覆盖，旧证据被本轮结果替换 |
| 第二轮 | `history` | 4 条 assistant 消息 | 检查点恢复后沿 reducer 逐轮折叠 |
| 第二轮 | 输入 | 仅新问题，未传 `docs`/`answer` | 未传字段保留快照值，不被空值覆盖 |

真实 langgraph 对照段逐项判等：`same turn1 docs`、`same turn1 answer`、`same history 条数`、`same history 角色序列` 均为 `True`。两侧证据键、答复文本、历史条数与角色序列完全对齐。

对照时需要注意两侧已知差异：mini 检查点 id 形如 `ckpt-0001`、真实侧为 uuid6（快照归一化为 `<UUID>`），任务 id 格式也不同；这些标识差异不影响字段语义，快照分别打印、不判等。历史条数与角色序列判等的原因是 reducer 折叠行为两侧一致，消息对象类型不同，所以只比较 `role` 与 `content`。第二轮历史共 4 条，是两轮 retrieve 与两轮 generate 各追加一条；两条均为 assistant 角色，与脚本模型只返回 `AIMessage` 的口径一致。

可做一个不改快照的小实验：把 `history` 字段的 reducer 换成普通 `list`（去掉 `Annotated` 与拼接函数），重跑第二轮，观察 `history` 是否只剩本轮一条消息——这能直接验证累积语义来自 reducer 通道，而不是来自检查点本身。再把 `docs` 改成 reducer 字段，观察第二轮证据是否在旧列表上追加；对照节点内是否需要按 key 去重，可以引出第 13 章的处理方式。

### 五、自测题与答案

1. 本章 `RagState` 中 `docs` 与 `history` 分别落到什么通道？依据是什么？
答：`docs` 是普通 `list` 字段，落到 `LastValue` 通道，新证据整体覆盖旧证据；`history` 标注为 `Annotated[list, lambda a, b: (a or []) + (b or [])]`，落到 `BinaryOperatorAggregate` 累积通道，按拼接 reducer 跨轮折叠。

2. 同一 `thread_id` 第二次 `invoke` 时，输入字典里没有传 `docs`，为什么快照里 `docs` 仍是上一轮检索结果而不是空列表？
答：运行时先从检查点恢复上一通道值，再把本轮输入折叠进通道；未出现在输入里的字段不触发写入，`LastValue` 通道保留快照值，不会被空列表覆盖。

3. `ScriptedModel` 在图中扮演什么角色？耗尽脚本答复后行为如何？
答：它替代真实大模型完成离线确定性闭环，按 replies 顺序依次返回 `AIMessage`；调用次数超过列表长度后取最后一条重复返回，节点内通过闭包携带消息模块以兼容 mini 与真实消息类。

4. `invoke` 在 `stream_mode="values"` 下返回什么？返回字典是否包含从未写入的通道？
答：返回最新一份已置位通道组成的字典；从未写入的通道不会出现。若循环中产生中断，返回字典会额外合并 `__interrupt__` 键。

5. 同一超步两个节点同时写同一个 `LastValue` 字段会发生什么？异常文案是什么？
答：抛 `InvalidUpdateError`，文案为 `At key 'x': Can receive only one value per step. Use an Annotated key to handle multiple values.`；需要把该字段改为 reducer 注解才能接受多写入折叠。

## 第 12 章 条件检索

本章给最小 RAG 图加第一条分支边：寒暄类问题直接由节点答复，事实类问题先走检索再生成；检索返回空结果时，生成节点走兜底分支而不是硬编答案。重点是条件边的 path 函数与 path_map 映射、纯路由函数的可测性，以及条件边在真实侧同样只是一条被求值的普通边。

### 一、本章目标与前置

读完本章你应当能够：用 `add_conditional_edges` 声明一条条件路由；写一个只依赖状态输入、可单独单元测试的路由函数；解释 `path_map` 的两种写法与返回值未命中映射时的失败路径；说清条件边从注册到求值的完整链路。

前置知识：第 11 章已建立最小 RAG 图与通道语义；本章新增的核心概念是 `StateGraph` 上的条件边，它在源节点完成后被求值，由 path 函数返回下游节点名，再经 `path_map` 映射到实际节点。真实侧对应 `langgraph/graph/_branch.py` 的 `BranchSpec` 与 `langgraph/graph/state.py` 的 `add_conditional_edges`，mini 侧对应 `graph.py` 的 `add_conditional_edges` 与分支输出解析。

演示代码为 `demos/demo_12_conditional_rag.py`，快照 `outputs/expected/demo_12_conditional_rag.txt`。本章不接入检查点，路由在单次 `invoke` 内完成，状态字段为 `question`、`docs`、`answer`、`retrieved`、`log`，其中 `log` 用 `operator.add` 累积记录走过的节点路径。

本章刻意把路由规则做成关键词匹配，而不是调模型判断意图。工程上意图分类可以换成模型或向量检索，但路由函数的契约不变：输入状态、输出来源标签、纯函数可测。

为什么 RAG 图需要分流而不是所有问题都走检索？寒暄、致谢、道别这类问题与知识库材料无关，强行检索会引入噪声证据，生成节点再绕回礼貌答复；直接由节点答复更短、更稳。成本工程问答里还存在另一类分流：明确的材料、报价问题走检索，开放的流程咨询走直答或转人工。本章用词表区分寒暄与事实，是最小可演示版本；`retrieved` 字段记录实际检索次数，`log` 字段用 `operator.add` 累积路径标签，两者都用于观测这次提问到底走了哪条边。

状态字段上，`question`、`docs`、`answer` 是 `LastValue` 覆盖语义，`retrieved` 由唯一检索节点写入，`log` 是 reducer 累积通道。条件边本身不写状态，它只决定下一超步执行哪些节点；路由标签落在哪里，由业务字段（本章是 `log`）自行记录，这也是图编排把“决策”与“状态更新”分开的体现。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 条件边 | 从源节点出发的动态边，源节点完成后由 path 函数求值，返回下游节点名或节点名列表 | `mini_langgraph/graph.py` ↔ `langgraph/graph/state.py` |
| path 函数 | 路由可调用对象，接收状态（可选 config），返回映射键或目标节点名；本章要求为纯函数 | `mini_langgraph/graph.py` ↔ `langgraph/graph/_branch.py` |
| path_map | 路由返回值到节点名的映射字典；也可传列表，列表项同时作为键和值；缺失时返回值直接当作节点名 | `mini_langgraph/graph.py` ↔ `langgraph/graph/state.py` |
| BranchSpec | 真实侧条件边规格，封装 path 可运行对象、ends 映射与输入 schema；`run` 产出写入器，`_route` 求值，`_finish` 解析目标 | `mini_langgraph/graph.py` ↔ `langgraph/graph/_branch.py` |
| 路由日志 `log` | `Annotated[list, operator.add]` 字段，节点返回 `[节点名]` 追加到路径序列，用于观测与快照对照 | `mini_langgraph/channels.py` ↔ `langgraph/channels/binop.py` |
| 空检索兜底 | 检索返回空列表时生成节点输出“未检索到可靠依据，建议人工确认”，而不是基于空证据生成答案 | `demos/demo_12_conditional_rag.py` |
| 纯函数可测 | 路由函数不读写外部状态、不产生副作用，相同输入必返回相同输出，可脱离图引擎做单元测试 | `mini_langgraph/graph.py` ↔ `langgraph/graph/_branch.py` |
| 单写保护 | `LastValue` 通道同一超步仅允许一次写入；`retrieved` 这类计数字段由唯一节点写入，不触发冲突 | `mini_langgraph/channels.py` ↔ `langgraph/channels/last_value.py` |

### 三、真实源码逐段讲解

先看真实侧条件边的注册入口。`add_conditional_edges` 把传入的 path 强制包装成可运行对象，取函数名作为条件名，再构造 `BranchSpec` 登记到源节点的分支表。

**`site_packages/langgraph/graph/state.py · 第 986–1034 行`（真实源码）**

```python
    def add_conditional_edges(
        self,
        source: str,
        path: Callable[..., Hashable | Sequence[Hashable]]
        | Callable[..., Awaitable[Hashable | Sequence[Hashable]]]
        | Runnable[Any, Hashable | Sequence[Hashable]],
        path_map: dict[Hashable, str] | list[str] | None = None,
    ) -> Self:
        """Add a conditional edge from the starting node to any number of destination nodes.

        Args:
            source: The starting node. This conditional edge will run when
                exiting this node.
            path: The callable that determines the next node or nodes.

                If not specifying `path_map` it should return one or more nodes.

                If it returns `'END'`, the graph will stop execution.
            path_map: Optional mapping of paths to node names.

                If omitted the paths returned by `path` should be node names.

        Returns:
            Self: The instance of the graph, allowing for method chaining.

        !!! warning
            Without type hints on the `path` function's return value (e.g., `-> Literal["foo", "__end__"]:`)
            or a path_map, the graph visualization assumes the edge could transition to any node in the graph.

        """
        if self.compiled:
            logger.warning(
                "Adding an edge to a graph that has already been compiled. This will "
                "not be reflected in the compiled graph."
            )

        # find a name for the condition
        path = coerce_to_runnable(path, name=None, trace=True)
        name = path.name or "condition"
        # validate the condition
        if name in self.branches[source]:
            raise ValueError(
                f"Branch with name `{path.name}` already exists for node `{source}`"
            )
        # save it
        self.branches[source][name] = BranchSpec.from_path(path, path_map, True)
        if schema := self.branches[source][name].input_schema:
            self._add_schema(schema)
        return self
```

这段代码有三个要点：第一，`path` 会被 `coerce_to_runnable` 包装，普通函数与 Runnable 都能登记；第二，`path_map` 可以是字典或列表，列表形式等价于 `{name: name}`；第三，同一源节点下重复登记同名条件会抛 `ValueError`。若 path 函数带 `Literal` 返回类型注解，`BranchSpec.from_path` 还能从类型注解推断映射，省去手写 `path_map`。

注册期的校验集中在三处：path 必须可包装为可运行对象；条件名在源节点分支表内不能重复；`path_map` 的每个目标必须是已登记节点或 `END`。编译期还会复查普通边与条件边目标是否存在，未登记节点在 `_validate_edges` 阶段抛 `ValueError`。输入 schema 推断来自 path 函数的类型提示，推断出的 schema 会并入图状态 schema，供下游节点读取；本章路由函数只读 `question`，不引入额外字段。

`BranchSpec` 内部由三段构成：`from_path` 整理映射，`run` 注册写入器，`_route` 调用 path 函数，`_finish` 把返回值解析成目标节点。下面是 `from_path` 与 `run`、`_route` 的真实源码。

**`site_packages/langgraph/graph/_branch.py · 第 83–120 行`（真实源码）**

```python
class BranchSpec(NamedTuple):
    path: Runnable[Any, Hashable | list[Hashable]]
    ends: dict[Hashable, str] | None
    input_schema: type[Any] | None = None

    @classmethod
    def from_path(
        cls,
        path: Runnable[Any, Hashable | list[Hashable]],
        path_map: dict[Hashable, str] | list[str] | None,
        infer_schema: bool = False,
    ) -> BranchSpec:
        # coerce path_map to a dictionary
        path_map_: dict[Hashable, str] | None = None
        try:
            if isinstance(path_map, dict):
                path_map_ = path_map.copy()
            elif isinstance(path_map, list):
                path_map_ = {name: name for name in path_map}
            else:
                # find func
                func: Callable | None = None
                if isinstance(path, (RunnableCallable, RunnableLambda)):
                    func = path.func or path.afunc
                if func is not None:
                    # find callable method
                    if (cal := getattr(path, "__call__", None)) and ismethod(cal):
                        func = cal
                    # get the return type
                    if rtn_type := get_type_hints(func).get("return"):
                        if get_origin(rtn_type) is Literal:
                            path_map_ = {name: name for name in get_args(rtn_type)}
        except Exception:
            pass
        # infer input schema
        input_schema = _get_branch_path_input_schema(path) if infer_schema else None
        # create branch
        return cls(path=path, ends=path_map_, input_schema=input_schema)
```

**`site_packages/langgraph/graph/_branch.py · 第 122–167 行`（真实源码）**

```python
    def run(
        self,
        writer: _Writer,
        reader: Callable[[RunnableConfig], Any] | None = None,
    ) -> RunnableCallable:
        return ChannelWrite.register_writer(
            RunnableCallable(
                func=self._route,
                afunc=self._aroute,
                writer=writer,
                reader=reader,
                name=None,
                trace=False,
            ),
            list(
                zip_longest(
                    writer([e for e in self.ends.values()], True),
                    [str(la) for la, e in self.ends.items()],
                )
            )
            if self.ends
            else None,
        )

    def _route(
        self,
        input: Any,
        config: RunnableConfig,
        *,
        reader: Callable[[RunnableConfig], Any] | None,
        writer: _Writer,
    ) -> Runnable:
        if reader:
            value = reader(config)
            # passthrough additional keys from node to branch
            # only doable when using dict states
            if (
                isinstance(value, dict)
                and isinstance(input, dict)
                and self.input_schema is None
            ):
                value = {**input, **value}
        else:
            value = input
        result = self.path.invoke(value, config)
        return self._finish(writer, input, result, config)
```

`from_path` 先把 `path_map` 归一化成字典：字典直接拷贝，列表逐项同名映射；都没有时尝试从 path 函数的 `Literal` 返回类型提取候选键。`run` 把 `_route` 包成 `RunnableCallable` 并交给 `ChannelWrite` 注册。`_route` 先读取当前状态，必要时把输入键合并进状态，再调用 `self.path.invoke(value, config)`，把结果交给 `_finish`。

`_finish` 负责把路由结果解析成目的地列表：返回值不是列表就包成单元素列表；有 `ends` 映射时按映射翻译，没有映射则原样使用；目标为 `None` 或 `START` 抛 `ValueError`；`Send` 投递到 `END` 抛 `InvalidUpdateError`。这一段就是“条件边也是普通边”的落点：它没有独立调度器，只是在超步归并后由分支规格求值，产出下一超步任务。

分支求值的时机需要强调：条件边不是在图编译时静态确定路径，而是在源节点所在超步完成、状态归并之后，用最新快照调用 path 函数。这意味着路由决策能看到本超步节点写入的状态；同一源节点可以挂多条条件边，按登记顺序求值。求值产出的目标与普通边目标一起进入下一超步任务列表，汇合边等待多个前驱都完成才触发后继。本章 `START` 上挂条件边，首轮任务直接由路由结果决定。

**`site_packages/langgraph/graph/_branch.py · 第 192–225 行`（真实源码）**

```python
    def _finish(
        self,
        writer: _Writer,
        input: Any,
        result: Any,
        config: RunnableConfig,
    ) -> Runnable | Any:
        if not isinstance(result, (list, tuple)):
            result = [result]
        if self.ends:
            destinations: Sequence[Send | str] = [
                r if isinstance(r, Send) else self.ends[r] for r in result
            ]
        else:
            destinations = cast(Sequence[Send | str], result)
        if any(dest is None or dest == START for dest in destinations):
            raise ValueError("Branch did not return a valid destination")
        if any(p.node == END for p in destinations if isinstance(p, Send)):
            raise InvalidUpdateError("Cannot send a packet to the END node")
        entries = writer(destinations, False)
        if not entries:
            return input
        else:
            need_passthrough = False
            for e in entries:
                if isinstance(e, ChannelWriteEntry):
                    if e.value is PASSTHROUGH:
                        need_passthrough = True
                        break
            if need_passthrough:
                return ChannelWrite(entries)
            else:
                ChannelWrite.do_write(config, entries)
                return input
```

mini 侧对应的注册与解析逻辑更直接。`add_conditional_edges` 校验源节点存在、path 可调用，把 `path_map` 归一化为字典后存入分支表；`_resolve_branch_output` 把路由返回值展开成目标列表，字符串命中 `path_map` 就翻译，未命中抛 `InvalidUpdateError`，`Send` 原样保留。

**`mini_langgraph/graph.py · 第 253–265 行`（mini 内核）**

```python
    def add_conditional_edges(self, source: str, path: Any, path_map: Any = None) -> "StateGraph":
        self._check_key(source)
        if not callable(path) and not isinstance(path, CompiledStateGraph):
            raise ValueError("path must be a callable or a compiled graph.")
        if path_map is not None:
            if isinstance(path_map, (list, tuple)):
                path_map = {k: k for k in path_map}
            if not isinstance(path_map, dict):
                raise ValueError("path_map must be a dict or a list.")
            for v in path_map.values():
                self._check_key(v, allow_start=False)
        self.branches.setdefault(source, []).append(Branch(source=source, path=path, path_map=path_map))
        return self
```

再看 mini 侧的分支输出解析。这段代码处理三种合法返回：`Send` 动态派发、字符串目标、`END`；其余类型抛异常。`path_map` 校验在这里完成，返回值不在映射字典里会报错并列出可用映射键。

**`mini_langgraph/graph.py · 第 495–515 行`（mini 内核）**

```python
    def _resolve_branch_output(self, key: Any, br: Branch) -> list:
        """把条件边返回值解析成 [str | Send] 列表。"""
        out = key if isinstance(key, (list, tuple)) else [key]
        resolved: list = []
        for item in out:
            if isinstance(item, Send):
                resolved.append(item)
            elif isinstance(item, str):
                if br.path_map is not None:
                    if item not in br.path_map:
                        raise InvalidUpdateError(
                            f"Branch from {br.source!r} returned {item!r}, which is not in path_map {sorted(br.path_map)}."
                        )
                    resolved.append(br.path_map[item])
                else:
                    resolved.append(item)
            elif item == END:
                resolved.append(END)
            else:
                raise InvalidUpdateError(f"Invalid branch return value: {item!r}")
        return resolved
```

为什么路由函数要写成纯函数？demo 里 `_route` 只读 `state["question"]`，命中寒暄词表返回 `"direct"`，否则返回 `"retrieve"`。它不写文件、不调外部接口、不依赖全局计数器，所以可以在不编译图的情况下直接 `_route({"question": "你好"})` 断言返回 `"direct"`。真实工程里路由函数常被模型调用或带打分，但契约不变：输入状态、输出标签、无副作用，便于回放与回归测试。

失败路径需要明确：若 path 返回了 `path_map` 里不存在的键，mini 抛 `InvalidUpdateError: Branch from ... returned ..., which is not in path_map ...`；真实侧在 `_finish` 阶段按映射查找，缺失目标同样拒绝调度。另一条边界是检索返回空：本章 generate 节点先检查 `state.get("docs")`，为空就输出兜底文案，避免对空证据集生成看似有据的回答。

纯函数可测的工程价值体现在回归与回放两个方向。回归测试可以直接对路由函数喂问题文本，断言标签是否命中词表，不必启动图引擎、不必准备检查点；线上回放时，同一问题历史快照可重新喂给路由函数，验证规则变更是否改变分流结果。把模型调用放进路由函数时，应把模型结果归一化为有限标签集合，避免自由文本直接进入 `path_map`；若路由依赖改写或打分，更适合用第 16 章的 router 节点写法，先更新状态再跳转。

### 四、动手验证

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_12
```

快照 `outputs/expected/demo_12_conditional_rag.txt` 覆盖三条路径。寒暄问题“你好，谢谢”走 `direct` 节点，`path` 为 `["direct"]`，`retrieved` 为 0，`docs` 为空；事实问题“铜价对线束单价有什么影响”走 `retrieve → generate`，`path` 为 `["retrieve", "generate"]`，`retrieved` 为 2，`docs` 为 `["d_harness", "d_alum"]`；空检索问题“量子引力和弦理论”同样走 `retrieve → generate`，`retrieved` 为 0，`docs` 为空，答复为兜底文案“未检索到可靠依据，建议人工确认”。

| 输入类别 | 路由标签 | 路径序列 | 检索次数 | docs 键 | 答复 |
| --- | --- | --- | --- | --- | --- |
| 寒暄 | `direct` | `["direct"]` | 0 | `[]` | 你好，这里是成本工程问答助手，请问有什么具体成本问题？ |
| 事实问题 | `retrieve` | `["retrieve", "generate"]` | 2 | `["d_harness", "d_alum"]` | 依据 d_harness：线束选型：铜价每上涨 10%，低压线束单价大约上 |
| 空检索 | `retrieve` | `["retrieve", "generate"]` | 0 | `[]` | 未检索到可靠依据，建议人工确认 |

真实 langgraph 对照段对每条问题分别判等 `path` 与 `docs`：寒暄、事实问题、空检索三组 `same path` 与 `same docs` 全部为 `True`。注意空检索路径与事实问题路径在结构上相同，区别只在检索结果为空时生成节点的兜底分支；路由本身没有为“查不到”单独开边。

三条路径的字段形态可以对照理解：寒暄路径只写 `answer` 与 `log`，`retrieved` 保持初始 0，`docs` 保持空列表；事实路径写 `docs`、`retrieved`、`answer`、`log`；空检索路径同样经过检索节点，但 `retrieved` 为 0、`docs` 为空，`answer` 走兜底分支。`log` 序列就是路径本身，寒暄为 `["direct"]`，另两条为 `["retrieve", "generate"]`，这也是快照用 `log` 作为 `path` 字段输出的原因。

可做一个小实验：在词表中加入“报价”，把“铜价对线束单价有什么影响”改写成含该词的寒暄式提问，观察 `path` 是否切到 `direct`；再把 `path_map` 去掉，让路由函数直接返回节点名，确认两种写法在 mini 与真实两侧行为一致。

### 五、自测题与答案

1. `add_conditional_edges` 的三个参数分别是什么？`path_map` 传列表时如何解释？
答：参数为 `source` 源节点、`path` 路由可调用对象、`path_map` 可选映射；传列表时逐项等价于 `{name: name}`，返回值既是键也是目标节点名。

2. 本章路由函数 `_route` 为什么可以脱离图引擎做单元测试？
答：它是纯函数，只读状态中的问题字段、按词表返回标签，不读写外部状态、不产生副作用，相同输入必返回相同输出，可直接断言返回值。

3. path 函数返回了 `path_map` 中不存在的键，mini 侧抛什么异常？
答：抛 `InvalidUpdateError`，文案提示返回值不在 `path_map` 映射中，并列出可用映射键；真实侧在 `_finish` 解析阶段同样拒绝缺失目标。

4. 空检索问题在本章图里走了哪条边？兜底逻辑写在哪个节点？
答：仍走 `retrieve → generate` 普通边；兜底写在 `generate` 节点，先检查 `docs` 是否为空，为空输出“未检索到可靠依据，建议人工确认”。

5. 真实侧 `BranchSpec` 的 `run`、`_route`、`_finish` 各负责什么？
答：`run` 把 `_route` 包成可运行写入器并注册；`_route` 读取状态并调用 path 函数得到路由结果；`_finish` 把结果解析成目的地列表，做映射翻译与合法性校验后产出下一超步任务。

## 第 13 章 查询改写与多轮

多轮追问天然带信息省略：上一轮问“铜价对线束单价的影响”，下一轮问“那铝件呢？”，检索器只看到“铝件”两个字，召回不到完整证据。本章在图里加一个 `rewrite` 节点，结合历史把省略问句补全为完整查询再检索；同时讲清同线程两次 `invoke` 的状态累积、docs 按 key 去重，以及为什么消息字段用普通列表拼接 reducer 而不是 `add_messages`。

### 一、本章目标与前置

读完本章你应当能够：解释省略问句必须改写的原因；在图中实现“改写→检索”链路；区分 reducer 字段与 `LastValue` 字段在多轮输入下的保留语义；说明 mini 与真实消息类不互通时，教学内核如何用列表拼接 reducer 规避跨侧共用 `add_messages`；对照 `Command` 类型契约理解节点返回指令与普通状态更新的边界。

前置知识：第 11 章的检查点多轮累积、第 12 章的条件边注册链路。本章状态 schema 为 `QState`：`messages`、`rewritten_query`、`docs`、`log`，其中 `messages` 与 `log` 是累积通道，`rewritten_query` 与 `docs` 是 `LastValue` 字段。演示代码 `demos/demo_13_query_rewrite.py`，快照 `outputs/expected/demo_13_query_rewrite.txt`。

本章接入 `InMemorySaver` 检查点，两次 `invoke` 共用 `thread_id="t-rewrite"`。改写节点用 `ScriptedModel` 脚本化输出补全后的查询，真实工程里这一步才是调大模型结合历史生成改写查询。

多轮省略在成本问答里非常典型：先问线束成本受铜价影响，再追问“那铝件呢”，承接的是“冲压件材料成本”这一上文；先问 BOM 占比，再问“域控制器呢”，承接的是“电子电器占比”。检索器通常按当前查询文本做分词或向量匹配，看不到对话历史，孤立代词或省略词召回不到目标材料。改写节点把历史与当前问题交给模型，输出一个可独立检索的完整查询，检索节点再按改写后的查询召回。

状态分工上，`messages` 保存完整对话历史供改写读取，`rewritten_query` 保存本轮补全查询，`docs` 保存本轮候选证据，`log` 记录节点路径。`messages` 与 `log` 是 reducer 累积通道，跨轮追加；`rewritten_query` 与 `docs` 是 `LastValue` 字段，每轮被新值覆盖。检查点负责把上一轮通道值持久化，本轮输入只折叠变化的字段，未传字段沿快照保留。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 查询改写 | 结合对话历史把省略、指代问句补全为可独立检索的完整查询，解决检索器看不到历史的问题 | `demos/demo_13_query_rewrite.py` |
| 消息拼接 reducer | 本章用 `lambda a, b: (a or []) + (b or [])` 折叠消息列表，规避 mini 与真实消息类不互通 | `mini_langgraph/channels.py` ↔ `langgraph/channels/binop.py` |
| 检查点恢复 | 同线程再次 `invoke` 时先恢复上一检查点通道值，再折叠本轮输入，未传字段保留快照值 | `mini_langgraph/graph.py` ↔ `langgraph/pregel/main.py` |
| docs 按 key 去重 | 检索节点读入旧 docs，按文档 `key` 集合去重后追加新证据，跨轮不重复收录同一份文档 | `demos/demo_13_query_rewrite.py` |
| Command 类型 | 节点可返回的控制指令，含 `update` 状态更新、`goto` 跳转目标、`resume` 恢复值；本图未使用，仅作契约对照 | `mini_langgraph/types.py` ↔ `langgraph/types.py` |
| BinaryOperatorAggregate | 真实侧 reducer 通道实现，首次写入取首值，后续按 `operator(旧值, 新值)` 折叠 | `mini_langgraph/channels.py` ↔ `langgraph/channels/binop.py` |
| LastValue 保留语义 | 第二轮输入未传 `rewritten_query`、`docs` 时，通道沿检查点保留快照值，不以空列表覆盖 | `mini_langgraph/channels.py` ↔ `langgraph/channels/last_value.py` |
| 上下文省略 | 追问中省略主语、用代词承接上文的现象，脱离历史后单独检索召回质量显著下降 | `demos/demo_13_query_rewrite.py` |

### 三、真实源码逐段讲解

先看 reducer 通道在真实侧的折叠实现。`BinaryOperatorAggregate.update` 先处理索引化 reducer（消息去重专用），非索引路径下通道值为 `MISSING` 时直接取首值，后续逐个调用 `operator(旧值, 新值)`；`Overwrite` 特殊形式在一个超步内只允许出现一次。

**`site_packages/langgraph/channels/binop.py · 第 226–249 行`（真实源码）**

```python
    def update(self, values: Sequence[Value]) -> bool:
        if not values:
            return False
        if self._idx is not None:
            return self._update_indexed(values)
        if self.value is MISSING:
            self.value = values[0]
            values = values[1:]
        seen_overwrite: bool = False
        for value in values:
            is_overwrite, overwrite_value = _get_overwrite(value)
            if is_overwrite:
                if seen_overwrite:
                    msg = create_error_message(
                        message="Can receive only one Overwrite value per super-step.",
                        error_code=ErrorCode.INVALID_CONCURRENT_GRAPH_UPDATE,
                    )
                    raise InvalidUpdateError(msg)
                self.value = overwrite_value
                seen_overwrite = True
                continue
            if not seen_overwrite:
                self.value = self.operator(self.value, value)
        return True
```

对照本章 demo 的消息 reducer：`lambda a, b: (a or []) + (b or [])`。它接收旧列表与新列表，空值兜底后拼接。为什么不用真实常用的 `add_messages`？因为 mini 内核的消息对象与 langchain-core 的消息对象是两套类，`add_messages` 依赖消息类型、id 与工具调用字段做合并，跨侧共用会触发类型不兼容。教学内核在两侧各自运行时，用最朴素的列表拼接既能保留累积语义，又避开消息类互通问题；这是已实测的规避口径，不是功能缺失。

`BinaryOperatorAggregate` 的折叠顺序与空值处理值得对照。通道值为 `MISSING`（从未写入）时取首条写入作为初值，不调 reducer；之后每条新值调用 `operator(旧值, 新值)` 顺序折叠。`Overwrite` 是真实侧的特殊写入形式，一个超步内只允许出现一次，出现后其余折叠被跳过。索引化 reducer 走 `_update_indexed` 分支，按消息 id 去重合并，本章未启用。mini 侧没有 `Overwrite` 与索引化分支，只保留普通二元折叠，这是内核与真实侧的已知简化。

mini 侧的 reducer 通道实现与真实侧同构：`cur` 为 `MISSING` 时取新值，否则 `cur = self.operator(cur, v)`，遍历完写入通道并自增版本号。

**`mini_langgraph/channels.py · 第 78–98 行`（mini 内核）**

```python
class BinaryOperatorAggregate(BaseChannel):
    """带 reducer 的通道：``value = reducer(value, new)``；首次写入直接取新值（不对空值调用 reducer）。"""

    def __init__(self, typ: Any = None, operator: Callable[[Any, Any], Any] | None = None):
        super().__init__(typ)
        self.operator = operator
        if operator is None:
            raise ValueError("BinaryOperatorAggregate requires an operator (reducer).")

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        cur = self.value
        for v in values:
            if cur is MISSING:
                cur = v
            else:
                cur = self.operator(cur, v)
        self.value = cur
        self.version += 1
        return True
```

再看多轮输入在真实执行器里的落点。`Pregel` 收到字典输入时，已有线程先从检查点恢复通道值，再把输入字典逐项折叠进通道；`Command` 输入走恢复分支，`None` 输入沿检查点继续。mini 侧对应 `_execute` 里的同一段逻辑。

**`mini_langgraph/graph.py · 第 679–693 行`（mini 内核）**

```python
        else:
            if not isinstance(input, Mapping):
                raise InvalidUpdateError(f"Expected dict, got {input!r}")
            # 已有线程：先恢复上一检查点，再把本次 input 折叠进去（多轮对话依赖此语义）
            existing = saver.get_tuple(config) if saver is not None else None
            if existing is not None:
                self._restore(channels, existing.checkpoint)
                parent_id = existing.checkpoint["id"]
            for k, v in input.items():
                if k in channels:
                    channels[k].update([v])
            snapshot = self._snapshot(channels)
            pending_tasks = self._initial_tasks(snapshot, config)
            if saver is not None:
                parent_id = self._save_checkpoint(channels, tid, ns, parent_id, -1, "input", pending_tasks)
```

这段代码解释了本章快照的两个关键现象：其一，第二轮 `invoke` 只传 `messages`，`rewritten_query` 与 `docs` 不出现在输入里，通道恢复快照值后不触发写入，因此保留上一轮结果；其二，`messages` 是 reducer 通道，本轮新消息拼接到历史列表尾部，两轮 user 消息都保留在快照里。如果把 `docs` 也改成 reducer 而不在节点内手动去重，跨轮文档会持续堆叠，所以本章在检索节点内做 key 集合去重：先读旧 docs 构建 `seen` 集合，新文档键不在集合中才追加。

这里要区分“未传字段”与“传空值覆盖”。多轮输入只把本轮新消息放进 `messages`，其余字段留空由快照保留；如果业务想清空上一轮候选材料，必须在输入里显式传空列表，由 `LastValue` 通道写入空值。快照规避点正是：第二轮调用不传 `docs`、`rewritten_query` 空列表，避免把检查点里的上一轮值覆盖掉。检索节点读旧 docs 时用 `state.get("docs", [])` 兜底，也是为了应对首轮快照里 docs 尚未置位的情况。

`Command` 类型契约在真实侧定义于 `types.py`。本章图没有用 `Command` 做跳转，但它是理解后续多节点编排的对照基准：节点返回普通 dict 只更新状态，返回 `Command` 时可同时携带 `update` 与 `goto`，`goto` 给出后该节点的普通边与条件边不再求值。

**`site_packages/langgraph/types.py · 第 906–955 行`（真实源码）**

```python
class Command(Generic[N], ToolOutputMixin):
    """One or more commands to update the graph's state and send messages to nodes.

    Args:
        graph: Graph to send the command to. Supported values are:

            - `None`: the current graph
            - `Command.PARENT`: closest parent graph
        update: Update to apply to the graph's state.
        resume: Value to resume execution with. To be used together with [`interrupt()`][langgraph.types.interrupt].
            Can be one of the following:

            - Mapping of interrupt ids to resume values
            - A single value with which to resume the next interrupt
        goto: Can be one of the following:

            - Name of the node to navigate to next (any node that belongs to the specified `graph`)
            - Sequence of node names to navigate to next
            - `Send` object (to execute a node with the input provided)
            - Sequence of `Send` objects
    """

    graph: str | None = None
    update: Any | None = None
    resume: dict[str, Any] | Any | None = None
    goto: Send | Sequence[Send | N] | N = ()

    def __repr__(self) -> str:
        # get all non-None values
        contents = ", ".join(
            f"{key}={value!r}" for key, value in asdict(self).items() if value
        )
        return f"Command({contents})"

    def _update_as_tuples(self) -> Sequence[tuple[str, Any]]:
        if isinstance(self.update, dict):
            return list(self.update.items())
        elif isinstance(self.update, (list, tuple)) and all(
            isinstance(t, tuple) and len(t) == 2 and isinstance(t[0], str)
            for t in self.update
        ):
            return self.update
        elif keys := get_cached_annotated_keys(type(self.update)):
            return get_update_as_tuples(self.update, keys)
        elif self.update is not None:
            return [(ROOT, self.update)]
        else:
            return []

    PARENT: ClassVar[Literal["__parent__"]] = "__parent__"
```

字段上 `Command` 含 `graph`（目标图，`PARENT` 指向最近父图）、`update` 状态更新、`resume` 恢复值、`goto` 跳转目标。`goto` 可以是节点名字符串、`Send` 或其序列；`resume` 只作为图输入时生效，配合 `interrupt()` 唤醒挂起任务。`_update_as_tuples` 把 `update` 归一化成键值对序列，供通道写入消费。

本章图没有返回 `Command`，两个节点都返回普通字典：`rewrite` 写 `rewritten_query` 与 `log`，`retrieve` 写 `docs` 与 `log`。对照 `Command` 契约的意义在于划清边界：普通字典返回只更新状态，图按已登记的普通边与条件边流转；`Command(update=..., goto=...)` 则在更新状态的同时指定下一目标，且 `goto` 给出后该节点的普通边与条件边不再求值。后续章节的 router 节点写法、子图跳转与中断恢复，都以这套字段契约为基准。

设计取舍上，改写节点独立成节点而不是塞进检索节点：独立节点便于单独观测改写质量、回放改写输入输出，也方便后续把改写换成模型调用或检索重排。代价是多一个超步与一次状态写入，成本工程场景下这个代价可接受，因为多轮问答的召回质量直接决定报价测算依据是否可靠。

多轮改写还有两条工程边界需要留意。其一，改写输入应带上最近若干轮历史，而不是全部历史：窗口过长会让模型注意力分散，窗口过短又承接不住指代；demo 脚本模型固定返回补全查询，真实工程里窗口策略要按问答长度调。其二，改写后的查询应保留原问题的限定词，比如年份、材料类别、成本科目，否则召回会被放宽到无关材料。`rewritten_query` 字段每轮覆盖，便于在快照里对照原始问题与补全查询是否一致。

### 四、动手验证

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_13
```

快照 `outputs/expected/demo_13_query_rewrite.txt`。第一轮问题“铜价上涨对低压线束单价有什么影响”，改写后查询为“铜价上涨对低压线束单价有什么影响”，docs 为 `["d_harness", "d_alum"]`；第二轮追问“那铝件呢？”，改写后查询为“铝合金冲压件比钢板件成本如何”，去重后 docs 为 `["d_harness", "d_alum", "d_pred"]`，`messages` 含两条 user 消息。

| 轮次 | 改写后查询 | docs 键（去重后） | messages |
| --- | --- | --- | --- |
| 第一轮 | 铜价上涨对低压线束单价有什么影响 | `["d_harness", "d_alum"]` | 1 条 user |
| 第二轮 | 铝合金冲压件比钢板件成本如何 | `["d_harness", "d_alum", "d_pred"]` | 2 条 user |

真实 langgraph 对照段判等 `same turn2 rewritten` 与 `same turn2 docs`，均为 `True`。第二轮新证据 `d_pred` 追加到旧 docs 之后，`d_harness`、`d_alum` 未重复收录；`messages` 两条 user 消息角色序列与文本两侧一致。

快照里 `messages` 只记录 user 消息，是因为改写节点与检索节点都没有往 `messages` 追加 assistant 答复；`rewritten_query` 第二轮保留快照值，直到改写节点本轮重新写入。`docs` 去重顺序为先旧后新：旧列表键集合先入 `seen`，新证据逐条判断，`d_pred` 不在集合中才追加，因此第二轮键序列为 `["d_harness", "d_alum", "d_pred"]`。两侧对照只判等改写文本与 docs 键序列，不比较消息对象类型，与第 11 章的口径一致。

可做一个小实验：第二轮输入时显式传入 `"docs": []`，观察 `LastValue` 字段是否被空列表覆盖、下一轮检索合并时旧证据是否消失；再把节点内的 key 去重注释掉，观察重复文档是否进入 docs 列表。

### 五、自测题与答案

1. 为什么“那铝件呢？”这类追问不能直接拿去检索？
答：追问省略主语、依赖上文承接，检索器只看到孤立词，召回不到与铝合金冲压件成本相关的完整证据；必须结合历史改写成完整查询再检索。

2. 本章消息字段为什么用普通列表拼接 reducer，而不是 `add_messages`？
答：mini 消息对象与 langchain-core 消息类是两套类，`add_messages` 依赖消息类型与 id 做合并，跨侧共用类型不兼容；用 `lambda a, b: (a or []) + (b or [])` 拼接列表可保留累积语义并规避互通问题。

3. 第二轮 `invoke` 未传 `docs`，快照里 `docs` 为什么仍保留上一轮值？
答：执行器先从检查点恢复通道值，再折叠本轮输入；`docs` 是 `LastValue` 字段，未出现在输入中就不触发写入，快照值保留，不以空列表覆盖。

4. `docs` 跨轮去重在哪个节点做？依据什么字段？
答：在 `retrieve` 节点内做：先读旧 docs 构建文档 `key` 集合，新文档键不在集合中才追加，保证跨轮不重复收录同一份文档。

5. `Command` 的 `update`、`goto`、`resume` 各是什么用途？
答：`update` 是携带的状态更新字典；`goto` 是跳转目标（节点名、`Send` 或其序列），给出后该节点普通边与条件边不再求值；`resume` 是仅作为图输入时生效的恢复值，配合 `interrupt()` 唤醒挂起任务。

## 第 14 章 检索质量门控

检索不是取到文档就算成功：分数过低的证据可能把答案带偏。本章在检索节点后加一道分数门控：达标直接进入答复，不足则重检一次，仍不足走兜底并标注需人工确认。状态机由 `attempts`、`gate`、`best_score` 三个字段驱动，重点讲清门控为什么放在图里而不是 prompt 里，以及重试上限与递归上限的配合。

### 一、本章目标与前置

读完本章你应当能够：用阈值门控把检索结果分成 pass、retry、abort 三路；设计计数与最佳分数字段支撑状态机；解释门控放在图节点内相对于 prompt 约束的工程优势；说出重试上限的必要性与 `recursion_limit` 的兜底关系。

前置知识：第 12 章条件边的 path 求值链路，第 13 章 reducer 与 `LastValue` 通道语义。本章状态 `GateState` 含 `question`、`docs`、`answer`、`attempts`、`gate`、`best_score`、`log`，其中 `log` 用 `operator.add` 累积。演示代码 `demos/demo_14_retrieval_gate.py`，快照 `outputs/expected/demo_14_retrieval_gate.txt`。

门控阈值 `GATE_THRESHOLD = 3.0` 是离线演示口径：demo 用 BM25-lite 打分，达标样本最高分 4.4071，未达标样本最高分 1.5094，阈值 3.0 落在两者之间。真实工程里阈值应按召回质量评测集标定，不能凭感觉设定。

成本场景对低质证据的容忍度很低：一份与问题弱相关的材料被写进报价测算，可能导致线束单价、材料成本或 BOM 占比判断偏差。检索系统返回 top-k 文档不等于这些文档都相关，分数分布随词表长度与查询歧义波动，因此需要在检索之后、生成之前加一道可判断的门控。门控状态机需要三个支撑字段：`attempts` 记录已检索次数，`best_score` 记录本轮最高分，`gate` 记录最终标签；`docs`、`answer`、`question` 沿用覆盖语义，`log` 用 reducer 累积路径。

门控路径有三条：分数达标直接答复；低于阈值且重试未超限，回到 search 扩大取回数量再检；重试后仍不达标，走兜底节点输出人工确认文案。条件边把三条路径映射到三个节点，`retry` 指回 search 自身形成循环，循环边界由计数字段控制，而不是靠模型自行决定是否再检。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 质量门控 | 检索后按分数阈值判断证据是否可用，达标放行、不足重检、仍不足终止兜底的状态机 | `demos/demo_14_retrieval_gate.py` |
| `attempts` | 已检索次数计数字段，每次 search 自增，用于限制重试轮数；`LastValue` 覆盖语义 | `mini_langgraph/channels.py` ↔ `langgraph/channels/last_value.py` |
| `best_score` | 本轮检索首条文档分数，无文档记 0.0，作为门控判断的确定性信号 | `demos/demo_14_retrieval_gate.py` |
| `gate` | 门控结果标签，`pass` / `retry` / `abort`，由条件边路由到答复节点或兜底节点 | `mini_langgraph/graph.py` ↔ `langgraph/graph/_branch.py` |
| 阈值重试 | 分数低于阈值且未达重试上限时回到 search 节点，扩大取回数量再检一次 | `demos/demo_14_retrieval_gate.py` |
| 兜底 abort | 重检后仍不达标，输出“无法从成本知识库找到可靠依据，需人工确认”并终止 | `demos/demo_14_retrieval_gate.py` |
| BinaryOperatorAggregate | reducer 通道，`log` 字段按 `operator.add` 追加节点路径，可观测可回放 | `mini_langgraph/channels.py` ↔ `langgraph/channels/binop.py` |
| 递归上限 | 图循环超步次数硬上限，`GraphRecursionError` 文案两侧一致；重试上限是业务层第一道闸，递归上限是引擎层兜底 | `mini_langgraph/graph.py` ↔ `langgraph/errors.py` |

### 三、真实源码逐段讲解

先看真实侧 reducer 通道的初始化与折叠。`BinaryOperatorAggregate` 保存类型与算子，索引化 reducer 为空时用普通二元算子；`update` 在值缺失时取首值，之后逐个折叠。

**`site_packages/langgraph/channels/binop.py · 第 159–190 行`（真实源码）**

````python
class BinaryOperatorAggregate(Generic[Value], BaseChannel[Value, Value, Value]):
    """Stores the result of applying a binary operator to the current value and each new value.

    ```python
    import operator

    total = Channels.BinaryOperatorAggregate(int, operator.add)
    ```
    """

    __slots__ = ("value", "operator", "_indexed_reducer", "_idx")

    def __init__(self, typ: type[Value], operator: Callable[[Value, Value], Value]):
        super().__init__(typ)
        self.operator = operator
        self._indexed_reducer: Any = _get_indexed_reducer(operator)
        self._idx: _IndexedMessageCache | None = (
            _IndexedMessageCache() if self._indexed_reducer is not None else None
        )
        # special forms from typing or collections.abc are not instantiable
        # so we need to replace them with their concrete counterparts
        typ = _strip_extras(typ)
        if typ in (collections.abc.Sequence, collections.abc.MutableSequence):
            typ = list
        if typ in (collections.abc.Set, collections.abc.MutableSet):
            typ = set
        if typ in (collections.abc.Mapping, collections.abc.MutableMapping):
            typ = dict
        try:
            self.value = typ()
        except Exception:
            self.value = MISSING
````

构造函数里把 `Sequence`、`Set`、`Mapping` 等泛型占位替换成具体可实例化类型，初始化失败则置 `MISSING`。本章 `log` 字段挂的就是这个通道：每个节点返回 `[标签]`，折叠后形成完整路径序列。门控判断本身不写日志节点，路由标签由 `gate` 字段与 `log` 共同记录。

`BinaryOperatorAggregate` 初始化时记录类型与算子，并尝试推断索引化 reducer：若算子是 `add_messages` 这类带 id 合并语义的函数，挂上 `_IndexedMessageCache` 走消息去重分支；普通算子留空索引缓存。本章 `log` 用 `operator.add`，属于普通二元折叠，同一超步多个节点写入按顺序累加。类型占位替换是为了避免 `Sequence` 等不可实例化泛型直接初始化空值，初始化异常时退回 `MISSING`，等待首条写入。

门控路由在真实侧仍由 `BranchSpec._finish` 解析。条件边返回 `pass`、`retry`、`abort` 三个键，`ends` 映射到 `answer_pass`、`search`、`fallback` 三个目标。

**`site_packages/langgraph/graph/_branch.py · 第 192–225 行`（真实源码）**

```python
    def _finish(
        self,
        writer: _Writer,
        input: Any,
        result: Any,
        config: RunnableConfig,
    ) -> Runnable | Any:
        if not isinstance(result, (list, tuple)):
            result = [result]
        if self.ends:
            destinations: Sequence[Send | str] = [
                r if isinstance(r, Send) else self.ends[r] for r in result
            ]
        else:
            destinations = cast(Sequence[Send | str], result)
        if any(dest is None or dest == START for dest in destinations):
            raise ValueError("Branch did not return a valid destination")
        if any(p.node == END for p in destinations if isinstance(p, Send)):
            raise InvalidUpdateError("Cannot send a packet to the END node")
        entries = writer(destinations, False)
        if not entries:
            return input
        else:
            need_passthrough = False
            for e in entries:
                if isinstance(e, ChannelWriteEntry):
                    if e.value is PASSTHROUGH:
                        need_passthrough = True
                        break
            if need_passthrough:
                return ChannelWrite(entries)
            else:
                ChannelWrite.do_write(config, entries)
                return input
```

`_finish` 把非列表结果包成单元素列表，按 `ends` 翻译目标；`Send` 允许作为目的地，投递到 `END` 抛 `InvalidUpdateError`，目标为 `None` 或 `START` 抛 `ValueError`。注意 `retry` 映射回 `search` 自身：条件边可以指回源节点，形成“检索→判断→重检”的循环，循环边界由 `attempts` 计数与递归上限共同约束。

循环边的求值时机与普通条件边相同：search 节点所在超步完成、状态归并后，`_decide` 读取最新 `best_score` 与 `attempts` 返回标签。映射回自身时，下一超步重新执行 search，`attempts` 在此节点内自增。门控函数不直接调度节点，只返回标签；目标节点由 `path_map` 固定，这样路由规则与状态更新解耦，计数与分数都可在快照里复查。

mini 侧的条件边循环落在 `_advance`：源节点完成后遍历该节点的分支，求值 path，解析目标后追加为下一超步任务；映射回自身时，下一超步重新执行 search。

**`mini_langgraph/graph.py · 第 567–577 行`（mini 内核）**

```python
            # 条件边
            for br in self.branches.get(node, []):
                raw = self._eval_path(br.path, snapshot_after, config)
                for tgt in self._resolve_branch_output(raw, br):
                    if isinstance(tgt, Send):
                        if tgt.node not in self.nodes:
                            raise InvalidUpdateError(f"Send target {tgt.node!r} not found in graph.")
                        next_tasks.append(self._new_task(tgt.node, tgt.arg, label="pregel_push"))
                    elif tgt != END:
                        add_normal(tgt)
        return next_tasks
```

mini 侧 reducer 通道折叠逻辑与真实侧对应：空写入返回未变化，`cur` 缺失取首值，否则 `operator(cur, v)` 折叠，遍历完成写入并自增版本号。

**`mini_langgraph/channels.py · 第 87–98 行`（mini 内核）**

```python
    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        cur = self.value
        for v in values:
            if cur is MISSING:
                cur = v
            else:
                cur = self.operator(cur, v)
        self.value = cur
        self.version += 1
        return True
```

为什么门控要放在图里而不是 prompt 里？prompt 里写“尽量依据检索到的材料回答”只是软约束：模型看不到分数，也无法拒绝低质量证据，更不会在证据不足时主动终止。图节点内的门控是确定性代码：分数可读、阈值可配、判断可单测、路径可回放，失败时能显式走到兜底分支。成本工程场景下，依据不可靠的报价测算比直接回答“不知道”风险更大，因此门控必须是可观测、可截断的硬流程，而不是交给模型自觉。

可观测性上，图内门控留下三层可复查记录：`docs` 是本轮取回的证据，`best_score` 是最高分，`gate` 是最终标签。线上回放时可以用同一问题重跑门控函数，核对阈值调整前后分流是否变化；prompt 约束则无法留下结构化决策记录。门控节点还可以接入评测集离线回归：固定一批标注为相关、不相关的问题，统计 pass 样本的证据相关性与 abort 样本的兜底覆盖率，阈值据此标定，而不是凭主观感受。

重试上限为什么设为两轮：`_decide` 先判 `best_score >= 3.0` 放行，否则 `attempts < 2` 允许重检，超过两次走 abort。重试一次通常足以扩大取回数量、换分词或换索引；无限重试会拖垮延迟并可能触发递归上限。引擎层兜底是 `recursion_limit`，超限时抛 `GraphRecursionError: Recursion limit of 5 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.`，业务层计数先于引擎层触发。

两层上限分工明确：`attempts` 是业务层闸口，按检索策略成本决定重试次数，超限进入 abort 兜底；`recursion_limit` 是引擎层兜底，防止状态机异常、循环边漏配导致任务无限执行。两者触发条件不同：业务闸口产出明确的兜底答复，递归超限抛异常并提示提高 config 中的 `recursion_limit`。demo 里 search 节点在 `attempts == 0` 时取 `k=3`，之后取 `k=4`，重检策略通过取回数量体现；无文档时 `best_score` 记 0.0，直接按未达标处理。

### 四、动手验证

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_14
```

快照 `outputs/expected/demo_14_retrieval_gate.txt`。达标样本“铜价对线束的影响”：`attempts` 为 1，`best_score` 为 4.4071，`gate` 为 `pass`，docs 为 `["d_harness"]`，答复为“依据 d_harness：线束选型：铜价每上涨 10%，低压线束单价大约上”。未达标样本“食堂菜单价格”：`attempts` 为 2，`best_score` 为 1.5094，`gate` 为 `abort`，docs 为 `["d_pred", "d_alum", "d_harness", "d_quote"]`，答复为“无法从成本知识库找到可靠依据，需人工确认”。

| 样本 | attempts | best_score | gate | docs 键 | 答复走向 |
| --- | --- | --- | --- | --- | --- |
| 铜价对线束的影响 | 1 | 4.4071 | `pass` | `["d_harness"]` | 直接答复 |
| 食堂菜单价格 | 2 | 1.5094 | `abort` | `["d_pred", "d_alum", "d_harness", "d_quote"]` | 兜底人工确认 |

真实 langgraph 对照段两条样本分别判等 `gate`、`attempts`、`best_score`，六组结果全部为 `True`。未达标样本第二轮取回数量从 3 扩大到 4，分数仍低于阈值，说明扩大召回不能替代证据相关性判断。

两条样本的状态机轨迹可以对照看：达标样本首轮 search 后 `attempts` 为 1，`best_score` 4.4071 越过 3.0，`_decide` 返回 `pass`，直接进答复节点，不再回 search；未达标样本首轮分数 1.5094 低于阈值，`attempts` 为 1 且小于 2，返回 `retry` 回 search，第二轮取回 4 篇文档，最高分仍为 1.5094，`attempts` 自增到 2，不再满足重试条件，返回 `abort`。`docs` 在 abort 路径保留第二轮取回的四篇，答复节点由 `fallback` 输出固定兜底文案，不引用这些材料。

可做一个小实验：把阈值改为 1.0，观察未达标样本是否转为 pass；再把 `attempts < 2` 改为 `< 3`，确认重检轮数随之变化，直到触及递归上限报错。

阈值标定本身也属于门控设计的一部分。BM25 分数与向量余弦口径不同，阈值不能跨检索方法照搬；demo 的 3.0 只是把两组演示样本分开的演示值。工程上应先固定一批标注问题与相关材料，分别统计相关样本与不相关样本的分数分布，取错杀与漏放折中的位置作为阈值，再用离线回归集验证。门控字段保留 `best_score` 而不是只保留 pass/abort 标签，正是为了在事后回放时复核分数与阈值的距离。

门控在 RAG 闭环中的位置介于检索与生成之间：检索节点负责取回候选，门控判断候选是否达到可用标准，生成节点只在证据达标后拿到材料。若门控 abort，答复节点不引用本轮 docs，直接输出人工确认文案，避免低质材料进入报价测算。`log` 通道记录走过的节点序列，`gate` 标签记录最终决策，两者配合可以在事后复盘每一次提问是被放行、重检还是兜底，这是把路由与状态更新分离后才能留下的结构化记录。

需要提醒的是，阈值与重试上限是两类不同的旋钮：阈值决定单次检索是否够用，重试上限决定愿意多花几轮检索；调阈值改变的是质量与召回，调上限改变的是延迟与成本，二者不要混在一起调。

### 五、自测题与答案

1. 本章门控的三个输出标签是什么？分别映射到哪些节点？
答：`pass` 映射到 `answer_pass` 答复节点，`retry` 映射回 `search` 重检节点，`abort` 映射到 `fallback` 兜底节点。

2. 为什么门控判断要放在图节点里，而不是写进 prompt？
答：prompt 约束是软约束，模型看不到分数、无法拒绝低质证据；图内门控是确定性代码，分数可读、阈值可配、判断可单测、路径可回放，证据不足时能显式截断到兜底分支。

3. 未达标样本“食堂菜单价格”的 `attempts`、`best_score`、`gate` 各是多少？
答：`attempts` 为 2，`best_score` 为 1.5094，`gate` 为 `abort`，docs 为 `["d_pred", "d_alum", "d_harness", "d_quote"]`，答复为人工确认兜底文案。

4. 重试上限由哪个字段控制？它与递归上限是什么关系？
答：由 `attempts` 计数控制，`attempts < 2` 才允许重检，是业务层第一道闸；`recursion_limit` 是引擎层兜底，超过后抛 `GraphRecursionError`，提示可通过 config 的 `recursion_limit` 键提高。

5. `best_score` 无文档时记什么值？门控函数的判断顺序是什么？
答：无文档记 0.0；`_decide` 先判 `best_score >= 3.0` 返回 `pass`，否则 `attempts < 2` 返回 `retry`，都不满足返回 `abort`。

## 第 15 章 生成后检查

检索前门控管证据质量，生成后检查管答案是否真的落到证据上。本章在 `generate` 之后加 `check` 节点：校验答复里是否出现文档键或证据数字，通过则结束，不通过修订一次，再检查仍不通过则终止并标注未校验。状态字段为 `grounded`、`retry_count`、`final_answer`，重点讲清修订上限、条件边循环与递归上限的配合，以及 fail-open 与 fail-closed 的取舍。

### 一、本章目标与前置

读完本章你应当能够：实现一个依据校验节点，判断答复是否引用了证据中的键或数字；用条件边构造“生成→检查→修订→再检查”的循环；解释修订次数上限的理由；区分 fail-open 与 fail-closed 两种兜底策略；对照真实侧 `should_interrupt`、`tick` 与 `apply_writes` 理解循环超步的调度落点。

前置知识：第 12 章条件边、第 14 章门控循环与计数字段。演示代码 `demos/demo_15_grounding_check.py`，快照 `outputs/expected/demo_15_grounding_check.txt`。本章不接入检查点，单轮内完成循环；检索在 `_run` 内预先取回 docs 传入图，聚焦生成后校验链路。

校验规则在 demo 中是确定性字符串匹配：答复含任一文档 `key`、含 `10%`/`4%`/`6%` 任一数字，或含“依据”字样，即判 grounded。真实工程可换成引用链接核验、数字一致性比对或模型评审，但状态机结构不变。

检索前门控与生成后检查分工不同：前门控看取回的证据是否相关，分数低就不生成；后检查看产出的答案是否真的挂在证据上，防止模型用相关材料编出没有依据的结论。成本场景里两类风险都要防：证据弱相关可能被带偏，证据相关但答复脱离证据会形成无依据报价。本章把检查放在 `generate` 之后，用独立 `check` 节点做规则校验，通过才结束，不通过修订一轮，再失败终止并标注。

状态字段上，`grounded` 记录校验布尔结果，`retry_count` 记录已修订次数，`final_answer` 记录最终对外答复；`answer` 保存当前轮答复，`docs` 为预先取回的证据。`generate` 把 `retry_count` 置 0，`revise` 置 1，`check` 写 `grounded` 与 `final_answer`，`terminate` 写兜底标注。本章不接入检查点，循环在单次 `invoke` 内完成，检索在 `_run` 内预先取回传入，避免混入多轮累积语义干扰校验链路观察。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 生成后检查 | 答案产出后校验其是否引用证据键或证据数字，未通过则修订，两次失败终止 | `demos/demo_15_grounding_check.py` |
| `grounded` | 校验结果布尔字段，`True` 表示答复落到证据上，`False` 表示未通过依据校验 | `mini_langgraph/channels.py` ↔ `langgraph/channels/last_value.py` |
| `retry_count` | 已修订次数，`generate` 置 0、`revise` 置 1，用于限制修订轮数 | `demos/demo_15_grounding_check.py` |
| `final_answer` | 最终对外答复；通过时取当前答复，终止时拼接“未通过依据校验：”前缀 | `demos/demo_15_grounding_check.py` |
| 修订循环 | `check` 条件边返回 `revise` 指回 `revise` 节点，修订后再入 `check`，形成循环 | `mini_langgraph/graph.py` ↔ `langgraph/graph/_branch.py` |
| fail-closed | 校验不通过即终止并显式标注未校验，不输出未经核验的答案；本章采用此策略 | `demos/demo_15_grounding_check.py` |
| fail-open | 校验不通过仍直接输出首答，优先流畅度、牺牲依据可靠性 | `demos/demo_15_grounding_check.py` |
| should_interrupt | 真实侧判断静态断点是否命中任务的函数，依据通道版本与中断节点列表筛选 | `mini_langgraph/graph.py` ↔ `langgraph/pregel/_algo.py` |

### 三、真实源码逐段讲解

先看真实侧条件边注册。本章 `check` 节点的条件边返回 `pass`、`revise`、`terminate` 三个键，`pass` 映射到 `END`，`revise` 映射到 `revise`，`terminate` 映射到 `terminate`。

**`site_packages/langgraph/graph/state.py · 第 986–1034 行`（真实源码）**

```python
    def add_conditional_edges(
        self,
        source: str,
        path: Callable[..., Hashable | Sequence[Hashable]]
        | Callable[..., Awaitable[Hashable | Sequence[Hashable]]]
        | Runnable[Any, Hashable | Sequence[Hashable]],
        path_map: dict[Hashable, str] | list[str] | None = None,
    ) -> Self:
        """Add a conditional edge from the starting node to any number of destination nodes.

        Args:
            source: The starting node. This conditional edge will run when
                exiting this node.
            path: The callable that determines the next node or nodes.

                If not specifying `path_map` it should return one or more nodes.

                If it returns `'END'`, the graph will stop execution.
            path_map: Optional mapping of paths to node names.

                If omitted the paths returned by `path` should be node names.

        Returns:
            Self: The instance of the graph, allowing for method chaining.

        !!! warning
            Without type hints on the `path` function's return value (e.g., `-> Literal["foo", "__end__"]:`)
            or a path_map, the graph visualization assumes the edge could transition to any node in the graph.

        """
        if self.compiled:
            logger.warning(
                "Adding an edge to a graph that has already been compiled. This will "
                "not be reflected in the compiled graph."
            )

        # find a name for the condition
        path = coerce_to_runnable(path, name=None, trace=True)
        name = path.name or "condition"
        # validate the condition
        if name in self.branches[source]:
            raise ValueError(
                f"Branch with name `{path.name}` already exists for node `{source}`"
            )
        # save it
        self.branches[source][name] = BranchSpec.from_path(path, path_map, True)
        if schema := self.branches[source][name].input_schema:
            self._add_schema(schema)
        return self
```

注册流程与第 12、14 章一致：path 包装为可运行对象，`path_map` 归一化后构造 `BranchSpec`。`END` 作为合法终点出现在映射中；若条件边直接返回 `END`，运行时同样终止图执行。`revise` 回指自身链路上的节点，循环边界由 `retry_count` 与递归上限约束。

三个分支的语义与门控章的三路不同：`pass` 是校验通过，直接映射到 `END` 结束；`revise` 是未通过且仍有修订额度，指回 `revise` 节点重写答复，再入 `check`；`terminate` 是未通过且额度用尽，进入终止节点写兜底标注。`pass` 分支直接到 `END` 而不经过额外答复节点，是因为通过时 `final_answer` 已在 `check` 节点写入当前答复。条件名冲突、映射目标未登记等校验在注册期与编译期完成，不在循环中暴露。

循环超步在真实侧由 Pregel 循环驱动。`tick` 每轮先准备任务并发检查断点，再执行任务；`should_interrupt` 依据通道版本是否自上次中断以来有更新、以及任务名是否在中断列表中筛选需要挂起的任务。

**`site_packages/langgraph/pregel/_algo.py · 第 156–186 行`（真实源码）**

```python
def should_interrupt(
    checkpoint: Checkpoint,
    interrupt_nodes: All | Sequence[str],
    tasks: Iterable[PregelExecutableTask],
) -> list[PregelExecutableTask]:
    """Check if the graph should be interrupted based on current state."""
    version_type = type(next(iter(checkpoint["channel_versions"].values()), None))
    null_version = version_type()  # type: ignore[misc]
    seen = checkpoint["versions_seen"].get(INTERRUPT, {})
    # interrupt if any channel has been updated since last interrupt
    any_updates_since_prev_interrupt = any(
        version > seen.get(chan, null_version)  # type: ignore[operator]
        for chan, version in checkpoint["channel_versions"].items()
    )
    # and any triggered node is in interrupt_nodes list
    return (
        [
            task
            for task in tasks
            if (
                (
                    not task.config
                    or TAG_HIDDEN not in task.config.get("tags", EMPTY_SEQ)
                )
                if interrupt_nodes == "*"
                else task.name in interrupt_nodes
            )
        ]
        if any_updates_since_prev_interrupt
        else []
    )
```

`should_interrupt` 先取通道版本类型构造空版本号，读取 `versions_seen` 中上次中断记录；任一通道版本超过记录值才认为有新更新，再按任务名筛选中断节点。`interrupt_nodes == "*"` 时只排除带隐藏标签的任务。这段逻辑说明：静态断点只在状态真正变化后命中，避免续跑时重复挂起。

本章循环本身不依赖中断机制，但理解 `should_interrupt` 有助于看清超步边界：每次任务执行前，循环先准备下一超步任务并检查断点，只有状态相对上次中断有更新、且任务名命中中断列表时才挂起；续跑时已通过的断点不再重复拦截。`retry_count` 这类计数通道在每次 `revise` 写入后版本自增，校验节点读到的都是当前最新值。

`tick` 方法是循环的单步落点：先检查是否已超步数上限，准备任务并发出检查点事件；无任务则结束；有先前挂起写入则先重放；再执行 `should_interrupt` 检查 `interrupt_before`；通过后发出 tasks 事件并返回是否继续。

**`site_packages/langgraph/pregel/_loop.py · 第 679–710 行`（真实源码）**

```python
    def tick(self) -> bool:
        """Execute a single iteration of the Pregel loop.

        Returns:
            True if more iterations are needed.
        """
        if self._put_checkpoint_error is not None:
            raise self._put_checkpoint_error

        # check if iteration limit is reached
        if self.step > self.stop:
            self.status = "out_of_steps"
            # stream the checkpoint the last step saved, as a tick that runs would
            self._prepare_tasks_and_emit_checkpoint()
            return False

        self._prepare_tasks_and_emit_checkpoint()

        # if no more tasks, we're done
        if not self.tasks:
            self.status = "done"
            return False

        # if there are pending writes from a previous loop, apply them
        if self._reapplies_pending_writes and self.checkpoint_pending_writes:
            self._reapply_writes_to_succeeded_nodes(self.tasks)
            self._resume_error_handlers_if_applicable()

        # before execution, check if we should interrupt
        if self.interrupt_before and should_interrupt(
            self.checkpoint, self.interrupt_before, self.tasks.values()
        ):
```

任务写入归并由 `apply_writes` 完成：按路径排序任务保证确定性，更新版本记录，按通道分组写入，`LastValue` 单写保护与 reducer 折叠都在这一步生效。mini 侧对应 `_advance` 与通道归并：完成节点后求值普通边与条件边，产出下一超步任务，本超步写入按通道折叠。

`apply_writes` 先按任务路径排序，使同一超步多个任务的写入顺序确定，避免并发归并结果漂移；然后更新 `versions_seen`，按通道把待写值分组，交通道 `update` 折叠。`LastValue` 通道在同超步收到多写时抛单写保护异常，reducer 通道按算子顺序合并。本章循环每超步只有一个任务，归并路径简单，但校验节点读到的 `answer`、`docs` 都来自本超步归并后的快照，而不是任务中间态。

**`mini_langgraph/graph.py · 第 535–558 行`（mini 内核）**

```python
    def _advance(self, completed: list[_Task], snapshot_after: dict, config: dict) -> list[_Task]:
        """根据本超步完成的节点，计算下一超步任务（普通边、汇合边、条件边、Command.goto）。"""
        completed_names = {t.name for t in completed}
        next_tasks: list[_Task] = []
        emitted_normal: set[str] = set()

        def add_normal(name: str) -> None:
            if name == END or name in emitted_normal:
                return
            emitted_normal.add(name)
            next_tasks.append(self._new_task(name))

        for task in completed:
            node = task.name
            if task in getattr(self, "_goto_tasks", []):
                pass
            if getattr(task, "_has_goto", False):
                for nt in self._targets_from(task._goto):
                    if nt.input is None:
                        if nt.name in emitted_normal:
                            continue
                        emitted_normal.add(nt.name)
                    next_tasks.append(nt)
                continue
```

为什么要有修订上限？成本场景的答案不能无限打磨：每轮修订都消耗模型调用与延迟，且反复修订可能让答复偏离原始问题。`retry_count < 1` 只允许修订一次：首答不通过，修订一轮；修订后仍不通过，`terminate` 节点把 `final_answer` 写成“未通过依据校验：……”并终止。`terminate` 节点同时把 `grounded` 置 `False`，下游可据此识别未经核验的答复。

fail-open 与 fail-closed 的取舍是本章的设计重点。fail-open 校验不通过仍输出首答，体验流畅但依据不可靠；fail-closed 不通过就终止并标注，牺牲一点流畅度换取可追溯。成本报价测算属于高风险场景，本章选 fail-closed：宁可提示人工确认，也不让无证据结论进入 BOM 成本测算。若用于内部知识问答等低风险场景，可放宽为 fail-open，但需要在产品层明确标注答案未经核验。

### 四、动手验证

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_15
```

快照 `outputs/expected/demo_15_grounding_check.txt` 覆盖三条路径。路径 A 一次通过：答复“依据 d_harness：铜价上涨 10%，低压线束单价上涨 4% 到 6%”，`grounded` 为 `true`，`retry_count` 为 0。路径 B 首答不通过→修订通过：首答“线束成本受铜价波动影响，需要结合报价综合判断”，修订后给出 grounded 答复，`grounded` 为 `true`，`retry_count` 为 1。路径 C 两次都不通过→终止：修订答复“材料成本需结合供应商报价综合判断”仍未通过，`grounded` 为 `false`，`retry_count` 为 1，`final_answer` 为“未通过依据校验：材料成本需结合供应商报价综合判断”。

| 路径 | 首答 | 修订后 | grounded | retry_count | final_answer |
| --- | --- | --- | --- | --- | --- |
| A 一次通过 | grounded 答复 | 无需修订 | `true` | 0 | 首答文本 |
| B 首答不通过→修订通过 | 无依据答复 | grounded 答复 | `true` | 1 | 修订后答复 |
| C 两次都不通过→终止 | 无依据答复 | 仍无依据答复 | `false` | 1 | 未通过依据校验：材料成本需结合供应商报价综合判断 |

真实 langgraph 对照段三条路径分别判等 `grounded` 与 `retry_count`，六组结果全部为 `True`。注意路径 C 的 `retry_count` 停在 1：修订只执行一次，第二次检查不通过直接终止，不再回指 `revise`。

三条路径的计数轨迹对应状态机：A 路径 `generate` 置 0，`check` 通过，`retry_count` 保持 0；B 路径首答不通过，`revise` 置 1，修订后 `check` 通过，`retry_count` 为 1；C 路径 `revise` 置 1，第二次 `check` 仍不通过，`retry_count < 1` 不再成立，返回 `terminate`。`final_answer` 在通过时取当前答复，终止时由 `terminate` 节点拼接前缀，`grounded` 在终止路径置 `False`，下游据此识别未核验答复。校验规则只做字符串匹配，demo 中数字 `10%`、`4%`、`6%` 与文档键 `d_harness`、“依据”字样任一命中即通过。

生成后检查与检索前门控的衔接关系也值得对照：前门控不达标时根本不生成，后检查在生成之后拦截脱离证据的答复。两者都属于 fail-closed 取向，只是拦截位置不同；校验规则可以从字符串匹配升级为引用链接核验、数字一致性比对或模型评审，但状态机结构不变：通过结束、不通过修订、再失败终止并标注。`retry_count` 上限防止修订循环无限拉长，递归上限作为引擎层兜底，两道闸口分别在业务与引擎层生效。

可做一个小实验：把 `retry_count < 1` 改为 `< 2`，观察路径 C 是否多修订一轮；再把校验规则中的“依据”字样判定去掉，确认含“依据”但不含键与数字的答复被判不通过。

另外，`grounded` 与 `final_answer` 应成对读取：只看 `grounded` 为 False 就当作失败，会漏掉终止路径已经给出带前缀提示的兜底答复；只看 `final_answer` 又会把兜底文案误当成通过校验的答案。

### 五、自测题与答案

1. 本章状态 `CheckState` 中 `grounded`、`retry_count`、`final_answer` 各承担什么职责？
答：`grounded` 记录校验布尔结果；`retry_count` 记录已修订次数，`generate` 置 0、`revise` 置 1；`final_answer` 是最终对外答复，通过时取当前答复，终止时拼接“未通过依据校验：”前缀。

2. `check` 节点条件边的三个分支分别指向哪里？
答：`pass` 指向 `END` 结束，`revise` 指回 `revise` 节点修订后再检查，`terminate` 指向 `terminate` 节点写兜底标注并终止。

3. 为什么修订次数只允许一次？超过上限后走哪条分支？
答：成本场景答案不能无限打磨，每轮修订都消耗调用与延迟，反复修订还可能偏离问题；超过一次后 `_gate` 返回 `terminate`，由终止节点标注未校验并结束。

4. fail-open 与 fail-closed 各是什么策略？本章为什么选 fail-closed？
答：fail-open 校验不通过仍输出首答，优先流畅度；fail-closed 不通过即终止并显式标注未校验。成本报价测算属高风险场景，宁可提示人工确认，也不让无证据结论进入 BOM 测算。

5. 真实侧 `should_interrupt` 依据什么判断任务是否需要挂起？
答：先看任一通道版本是否自上次中断以来有更新，再按任务名是否在中断节点列表中筛选；`"*"` 表示全部节点，仅排除带隐藏标签的任务。

## 第 16 章 路由与多源

真实知识库往往不止一种检索手段：语义向量召回、关键词 BM25、元数据过滤各有适用问题。本章按意图把问题路由到 vector、bm25、metadata 三个检索节点，未知意图默认走 bm25；证据合并按 key 去重后进入答复。重点对比“纯函数 router 挂条件边”与“router 节点返回 Command(goto=...)”两种写法，以及多源分数量纲不可比的工程约束。

### 一、本章目标与前置

读完本章你应当能够：按意图声明多分支条件边；为不同检索源实现独立节点；解释 router 函数与 router 节点两种写法的取舍；说出 `Send` 动态派发的契约与使用边界；理解跨源分数不能直接排序的原因，以及合并去重时应标注来源。

前置知识：第 12 章条件边注册与 `BranchSpec` 求值，第 13 章 reducer 累积与 docs 去重，第 15 章循环边的边界约束。演示代码 `demos/demo_16_multisource_routing.py`，快照 `outputs/expected/demo_16_multisource_routing.txt`。状态 `RouteState` 含 `question`、`source`、`docs`、`answer`、`log`，`log` 用 `operator.add` 累积。

三个检索源的定位：vector 节点用哈希嵌入向量做余弦相似度；bm25 节点用 BM25-lite 关键词打分；metadata 节点按 `year == 2026` 且 `dept == "采购"` 过滤元数据，不产生分数。意图分类在 demo 里是关键词规则，可替换为模型分类或向量分类。

成本知识库的检索需求天然分几类：概念相近的问题靠语义向量召回，精确料号、报价术语靠关键词匹配，带年份、部门、科目等限定的问题靠元数据过滤。单一检索方法覆盖不全，图编排的做法是把每种检索做成独立节点，再由路由按意图分发，检索完成后汇合到统一答复节点。状态字段上，`question` 是输入问题，`source` 记录本轮到哪个源命中，`docs` 是本轮证据，`answer` 拼接来源与命中键，`log` 用 reducer 累积路径标签；`source` 与 `docs`、`answer` 由检索与答复节点写入，`LastValue` 覆盖语义。

本章路由规则用关键词分类演示，真实工程可换成模型意图分类或向量最近邻；无论分类器怎么换，路由函数的契约不变：输入状态、输出有限标签、可单独测试。三个检索节点并列挂在条件边之后，汇合边等待任一分支完成即进入 `answer`，本章不做跨源并行检索，每条问题只走一个源。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 意图路由 | 按问题语义分发到不同检索节点：vector 语义召回、bm25 关键词召回、metadata 元数据过滤 | `demos/demo_16_multisource_routing.py` |
| router 函数 | 挂在条件边上的纯函数，读状态返回路由标签，经 `path_map` 映射到目标节点 | `mini_langgraph/graph.py` ↔ `langgraph/graph/state.py` |
| router 节点 + Command | 节点先更新状态再返回 `Command(goto=...)` 跳转，适合路由前需要改写、打分等前置动作 | `mini_langgraph/types.py` ↔ `langgraph/types.py` |
| Send 动态派发 | 把独立于主状态的 `arg` 投递给目标节点，一个 Send 生成一个任务，是并行 map-reduce 基础 | `mini_langgraph/types.py` ↔ `langgraph/types.py` |
| 多源合并去重 | 不同来源命中的文档按 `key` 去重后进入答复，重复文档只保留一条 | `demos/demo_16_multisource_routing.py` |
| 分数量纲 | 向量余弦、BM25 分数、元数据过滤三种口径不可互相换算，跨源不能按分数直接排序 | `demos/demo_16_multisource_routing.py` |
| 默认兜底源 | 意图无法识别时默认路由到 bm25，避免未知标签落空到无节点可执行 | `demos/demo_16_multisource_routing.py` |
| BranchSpec._route | 真实侧读取状态、调用 path 函数、把结果交 `_finish` 解析为目标的分支规格方法 | `mini_langgraph/graph.py` ↔ `langgraph/graph/_branch.py` |

### 三、真实源码逐段讲解

先看 `Send` 的类型契约。`Send` 字段为 `node` 目标节点名、`arg` 投递负载、`timeout` 可选超时策略；负载可以与主图状态不同，这正是 map-reduce 中同一节点被多次并行调用、各自带不同输入的基础。

**`site_packages/langgraph/types.py · 第 811–863 行`（真实源码）**

````python
class Send:
    """A message or packet to send to a specific node in the graph.

    The `Send` class is used within a `StateGraph`'s conditional edges to
    dynamically invoke a node with a custom state at the next step.

    Importantly, the sent state can differ from the core graph's state,
    allowing for flexible and dynamic workflow management.

    One such example is a "map-reduce" workflow where your graph invokes
    the same node multiple times in parallel with different states,
    before aggregating the results back into the main graph's state.

    Attributes:
        node (str): The name of the target node to send the message to.
        arg (Any): The state or message to send to the target node.
        timeout (TimeoutPolicy | None): Optional timeout policy for this specific
            pushed task. If omitted, the target node's timeout policy is used.

    !!! example

        ```python
        from typing import Annotated
        from langgraph.types import Send
        from langgraph.graph import END, START
        from langgraph.graph import StateGraph
        import operator

        class OverallState(TypedDict):
            subjects: list[str]
            jokes: Annotated[list[str], operator.add]

        def continue_to_jokes(state: OverallState):
            return [Send("generate_joke", {"subject": s}) for s in state["subjects"]]

        builder = StateGraph(OverallState)
        builder.add_node("generate_joke", lambda state: {"jokes": [f"Joke about {state['subject']}"]})
        builder.add_conditional_edges(START, continue_to_jokes)
        builder.add_edge("generate_joke", END)
        graph = builder.compile()

        # Invoking with two subjects results in a generated joke for each
        graph.invoke({"subjects": ["cats", "dogs"]})
        # {'subjects': ['cats', 'dogs'], 'jokes': ['Joke about cats', 'Joke about dogs']}
        ```
    """

    __slots__ = ("node", "arg", "timeout")

    node: str
    arg: Any
    timeout: TimeoutPolicy | None

````

**`site_packages/langgraph/types.py · 第 864–883 行`（真实源码）**

```python
    def __init__(
        self,
        /,
        node: str,
        arg: Any,
        *,
        timeout: float | timedelta | TimeoutPolicy | None = None,
    ) -> None:
        """
        Initialize a new instance of the `Send` class.

        Args:
            node: The name of the target node to send the message to.
            arg: The state or message to send to the target node.
            timeout: Optional timeout policy for this specific pushed task. A
                number or `timedelta` is treated as a hard `run_timeout`.
        """
        self.node = node
        self.arg = arg
        self.timeout = TimeoutPolicy.coerce(timeout)
```

`Send` 的使用边界需要记牢：它只能从条件边 path 的返回值中出现；节点直接返回 Send 列表，mini 侧抛 `InvalidUpdateError: Expected dict, got [...]`，真实侧同样不接受节点直接返回 Send 序列。`Send` 投递到 `END` 会被 `_finish` 拒绝。本章多源分发走的是条件边字符串目标，没有用 Send；Send 留给后续 map-reduce 章节。

`Send` 的负载 `arg` 独立于主图状态：派发时不经过状态 schema，目标节点直接读到这份负载，因此同一节点可以被多个 Send 并行调用，各自携带不同输入，这是 map-reduce 并行分段的基础。`timeout` 字段可为单个推送任务指定超时策略，缺省沿用目标节点策略。本章按意图单选一个检索源，不需要把同一问题复制成多份并行任务；若后续要并行跑三个源再合并，Send 就是条件边返回的派发对象。

mini 侧 `Send` 只保留 `node`、`arg` 两个字段，`Command` 保留 `graph`、`update`、`resume`、`goto`，与真实字段一一对应。

**`mini_langgraph/types.py · 第 28–37 行`（mini 内核）**

```python
class Send:
    """动态派发：把 ``arg`` 作为输入直接投递给名为 ``node`` 的节点。

    真实侧 ``langgraph/types.py: class Send`` 字段为 node、arg；一个 Send 生成一个
    PregelTask，同一节点可被派发多次（并行 map-reduce 的基础）。
    """

    node: str
    arg: Any

```

router 函数与 router 节点两种写法的取舍，对应真实侧 `_route` 与 `Command.goto` 两条链路。先看条件边求值：`_route` 读取状态，调用 `self.path.invoke(value, config)`，结果交 `_finish` 解析。

**`site_packages/langgraph/graph/_branch.py · 第 146–167 行`（真实源码）**

```python
    def _route(
        self,
        input: Any,
        config: RunnableConfig,
        *,
        reader: Callable[[RunnableConfig], Any] | None,
        writer: _Writer,
    ) -> Runnable:
        if reader:
            value = reader(config)
            # passthrough additional keys from node to branch
            # only doable when using dict states
            if (
                isinstance(value, dict)
                and isinstance(input, dict)
                and self.input_schema is None
            ):
                value = {**input, **value}
        else:
            value = input
        result = self.path.invoke(value, config)
        return self._finish(writer, input, result, config)
```

纯函数 router 挂条件边：函数只做分类，返回标签映射到节点，结构简单、可单测、便于回放。demo 的 `_classify` 就是这种写法：含“向量/语义”走 vector，含“关键词/精确”走 bm25，含“2026/采购/材料”走 metadata，其余默认 bm25。router 节点写法则是节点内部先做改写、打分等前置动作，再返回 `Command(update=..., goto=...)`；`goto` 给出后该节点的普通边与条件边不再求值，适合路由决策依赖状态更新或外部调用的场景。

两种写法的取舍可以从决策前置条件划分。纯函数 router 不需要在跳转前改状态，分类输入就是当前问题，挂在条件边上最直接；router 节点适用于路由前必须先改写问题、调用分类模型、把分类结果写入状态等动作，这些动作本身要写状态或产生副作用，放在节点内更自然。`Command.goto` 给出后，该节点登记的普通边与条件边都不再求值，跳转目标以 `goto` 为准；本章三个分支是固定标签到节点的映射，用纯函数写法足够。

条件边注册在真实侧仍是 `add_conditional_edges`，三个键映射到三个检索节点，检索完成后三条边汇合到 `answer` 节点。

**`site_packages/langgraph/graph/state.py · 第 986–1034 行`（真实源码）**

```python
    def add_conditional_edges(
        self,
        source: str,
        path: Callable[..., Hashable | Sequence[Hashable]]
        | Callable[..., Awaitable[Hashable | Sequence[Hashable]]]
        | Runnable[Any, Hashable | Sequence[Hashable]],
        path_map: dict[Hashable, str] | list[str] | None = None,
    ) -> Self:
        """Add a conditional edge from the starting node to any number of destination nodes.

        Args:
            source: The starting node. This conditional edge will run when
                exiting this node.
            path: The callable that determines the next node or nodes.

                If not specifying `path_map` it should return one or more nodes.

                If it returns `'END'`, the graph will stop execution.
            path_map: Optional mapping of paths to node names.

                If omitted the paths returned by `path` should be node names.

        Returns:
            Self: The instance of the graph, allowing for method chaining.

        !!! warning
            Without type hints on the `path` function's return value (e.g., `-> Literal["foo", "__end__"]:`)
            or a path_map, the graph visualization assumes the edge could transition to any node in the graph.

        """
        if self.compiled:
            logger.warning(
                "Adding an edge to a graph that has already been compiled. This will "
                "not be reflected in the compiled graph."
            )

        # find a name for the condition
        path = coerce_to_runnable(path, name=None, trace=True)
        name = path.name or "condition"
        # validate the condition
        if name in self.branches[source]:
            raise ValueError(
                f"Branch with name `{path.name}` already exists for node `{source}`"
            )
        # save it
        self.branches[source][name] = BranchSpec.from_path(path, path_map, True)
        if schema := self.branches[source][name].input_schema:
            self._add_schema(schema)
        return self
```

mini 侧分支输出解析把字符串目标翻译为下一超步任务，`Send` 原样保留，`END` 直接结束；未命中 `path_map` 抛 `InvalidUpdateError`。

**`mini_langgraph/graph.py · 第 495–515 行`（mini 内核）**

```python
    def _resolve_branch_output(self, key: Any, br: Branch) -> list:
        """把条件边返回值解析成 [str | Send] 列表。"""
        out = key if isinstance(key, (list, tuple)) else [key]
        resolved: list = []
        for item in out:
            if isinstance(item, Send):
                resolved.append(item)
            elif isinstance(item, str):
                if br.path_map is not None:
                    if item not in br.path_map:
                        raise InvalidUpdateError(
                            f"Branch from {br.source!r} returned {item!r}, which is not in path_map {sorted(br.path_map)}."
                        )
                    resolved.append(br.path_map[item])
                else:
                    resolved.append(item)
            elif item == END:
                resolved.append(END)
            else:
                raise InvalidUpdateError(f"Invalid branch return value: {item!r}")
        return resolved
```

多源分数量纲不可比是本章必须讲清的工程约束：vector 是余弦相似度，取值区间与语义距离相关；bm25 是词频逆文档频率加权和，分数随词表长度波动；metadata 过滤根本不产生分数。把三类分数放在一起排序没有意义，合并阶段只能按 key 去重，展示时标注来源；若要跨源融合，需要各自归一化或引入重排模型，而不是直接比原始分。demo 的 `answer` 节点把来源名与命中键拼接输出，正是为了在答复里保留证据出处。

合并去重的规则也要按源类型分开。同源多轮命中按 key 去重，避免同一份材料重复进入答复；跨源命中同一份材料时，保留先出现来源的分数或统一标注多源命中，不做分数高低比较。metadata 节点没有分数，其结果不能参与向量或关键词排序；如果业务需要跨源排序，正确做法是先在各源内归一化分数，或由独立重排模型对候选统一打分，原始分只用于本源内截断。`source` 字段记录本轮命中来源，使答复可追溯到具体检索方法。

默认兜底源的设计同样是失败路径：意图规则未覆盖时返回 `bm25`，而不是返回空标签导致无节点可执行。未知意图走关键词检索召回质量一般，但至少不会落空；生产环境可在兜底源之外记录未命中意图，供后续补充分类规则。

整条多源链路在图上的结构是：`START` 上挂条件边，按 `_classify` 结果分发到 vector、bm25、metadata 任一节点，三条边汇合到 `answer` 后到 `END`。每个检索节点只写本源的 `docs` 与 `source`，答复节点统一拼装，避免各源各自生成答复造成口径不一。后续若要并行三源召回再融合，可把条件边返回改为多个 `Send`，每个 Send 携带一个源的查询，结果汇合后统一去重重排。

### 四、动手验证

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_16
```

快照 `outputs/expected/demo_16_multisource_routing.txt` 覆盖四条意图。vector 语义问题“用语义向量检索铜价线束成本依据”命中 `["d_harness", "d_pred"]`；bm25 关键词问题“用关键词精确找供应商报价差异”命中 `["d_quote", "d_harness"]`；metadata 问题“找 2026 年采购类成本资料”命中 `["d_harness", "d_quote"]`；未知意图“食堂菜单价格”默认 bm25，命中 `["d_pred", "d_alum"]`。

| 意图 | 路由来源 | docs 键 | 答复文本 |
| --- | --- | --- | --- |
| vector 语义 | `vector` | `["d_harness", "d_pred"]` | 依据 vector 源命中：d_harness, d_pred |
| bm25 关键词 | `bm25` | `["d_quote", "d_harness"]` | 依据 bm25 源命中：d_quote, d_harness |
| metadata 元数据 | `metadata` | `["d_harness", "d_quote"]` | 依据 metadata 源命中：d_harness, d_quote |
| 未知默认 | `bm25` | `["d_pred", "d_alum"]` | 依据 bm25 源命中：d_pred, d_alum |

真实 langgraph 对照段四条分别判等 `source` 与 `docs`，八组结果全部为 `True`。metadata 节点只保留 `year == 2026` 且 `dept == "采购"` 的文档，`d_harness` 与 `d_quote` 符合条件；`d_alum`（部门材料、年份 2025）、`d_bom`（部门成本）、`d_pred`（部门成本）、`d_logi`（年份 2025）因年份或部门不符被过滤。

四条路径的分流结果对应 `_classify` 规则：含“向量/语义”进 vector，含“关键词/精确”进 bm25，含“2026/采购/材料”进 metadata，其余落默认 bm25。`source` 字段记录本轮来源，`docs` 是该源命中的键集合，`answer` 由 `answer` 节点拼接“依据 X 源命中：键列表”。metadata 节点不产生分数，只做元数据过滤，因此其结果不参与另外两源的排序；未知意图“食堂菜单价格”不含任一规则词，落到默认 bm25，命中 `d_pred`、`d_alum`，与快照一致。

可做一个小实验：把 `_classify` 中 metadata 分支的“材料”关键词去掉，观察含“材料”的问题是否改走默认 bm25；再把未知意图默认值改成 `vector`，确认兜底源切换后命中集合随之变化。

### 五、自测题与答案

1. 本章三个检索节点分别对应什么召回方式？metadata 节点的过滤条件是什么？
答：vector 节点用哈希嵌入向量余弦相似度，bm25 节点用 BM25-lite 关键词打分，metadata 节点按 `year == 2026` 且 `dept == "采购"` 过滤元数据，不产生分数。

2. router 函数与 router 节点返回 `Command(goto=...)` 两种写法各适用什么场景？
答：router 函数是挂在条件边上的纯分类函数，结构简单可单测，适合决策不依赖额外状态更新的场景；router 节点先做改写、打分等前置动作再返回 `Command(goto=...)`，`goto` 给出后普通边与条件边不再求值，适合路由前需要状态更新或外部调用的场景。

3. `Send` 的两个核心字段是什么？使用边界是什么？
答：`node` 目标节点名与 `arg` 投递负载；Send 只能从条件边 path 返回，节点直接返回 Send 列表会抛 `InvalidUpdateError`，投递到 `END` 也被拒绝。

4. 为什么 vector、bm25、metadata 三类分数不能直接跨源排序？
答：三者量纲不同：向量余弦与语义距离相关，bm25 是词频逆文档频率加权和，metadata 过滤不产生分数；原始分不可互相换算，合并只能按 key 去重并标注来源，跨源融合需各自归一化或引入重排模型。

5. 未知意图在本章路由到哪个节点？为什么这样设计？
答：默认路由到 bm25 节点；意图规则未覆盖时返回空标签会导致无节点可执行，走关键词检索召回质量一般但不会落空，同时可记录未命中意图供后续补充分类规则。

# 第四篇 Agent 与多代理编排

前三篇把图引擎、状态通道、检查点、流式与存储讲清楚了，本篇进入工程化 Agent 形态：从单代理的 ReAct 工具循环出发，逐步扩展到 Supervisor 多代理调度、并行 map-reduce、反思自我修正与规划-执行。五种形态本质上仍是同一套超步引擎与条件边，区别只在于节点划分、状态字段和收口条件；本篇每章都对照 mini_langgraph 与真实 langgraph 1.3.6 的实现，并把失败路径、并发归并、上限保护与成本取舍讲透。

## 第 17 章 ReAct 与 ToolNode

ReAct 是「先想一步、再调工具、把工具结果回灌后再想」的最基础 Agent 形态，LangGraph 用一条 `agent → tools_condition → tools → agent` 的条件边循环把它落地。本章拆解工具定义如何从函数签名与 docstring 生成 schema，ToolNode 如何解析最后一条 AIMessage 的 tool_calls、按 name 分发、处理未知工具与工具异常，以及预置的 `create_react_agent` 编译出的图结构与消息序列。

### 一、本章目标与前置

读完本章应当能够：说清 `@tool` 装饰器如何从 docstring 首行提取 description、从类型注解提取 JSON schema；指出 ToolNode 输入的合法条件、多个 tool_calls 的执行顺序与结果对齐方式；区分「错误回灌为 ToolMessage（status="error"）」与「直接抛异常」两种错误处理策略的触发条件；画出 `create_react_agent` 生成的图结构并写出 human / ai / tool / ai 的消息序列。

前置知识：第二篇的条件边与状态通道、第三篇的 MessagesState 与 `add_messages` reducer。本章假定读者已经知道 AIMessage 携带 `tool_calls` 列表、每个 tool_call 含 `name`、`args`、`id` 三个字段，ToolMessage 用 `tool_call_id` 与之对齐。真实侧消息类来自 `langchain_core.messages`，mini 侧对应 `mini_langgraph.messages`，两侧消息对象不互通，不能在同一张图里混用。

ReAct 之所以是 Agent 的入门形态，是因为它把「模型决策」和「工具执行」分成两个边界清晰的节点：模型节点只负责产出 AIMessage，工具节点只负责把 tool_calls 变成 ToolMessage，两者通过 messages 通道解耦。这种拆分让工具执行失败不会直接冲垮模型推理循环，也让工具调用可以被单独观察、测试和替换。本章 demo 覆盖的路径包括：正常一轮工具调用、工具表中找不到目标工具、工具函数自身抛异常、关闭错误回灌后的严格模式、以及 ToolNode 脱离图上下文单独调用的配置缺失路径，这些都是真实项目里排查工具类 Agent 问题时最先遇到的场景。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Tool / BaseTool | 可被 ToolNode 调用的工具对象，携带 name、description、parameters schema 与可调用函数体 | mini `mini_langgraph.tools.Tool`；真实 `langchain_core.tools.BaseTool` |
| `@tool` 装饰器 | 把普通 Python 函数包装成 Tool；名字取函数名，描述取 docstring 首行，schema 取签名注解 | mini `mini_langgraph.tools.tool`；真实 `langchain_core.tools.tool` |
| OpenAI function schema | 形如 `{"type":"function","function":{"name":...,"description":...,"parameters":...}}` 的结构化工具描述，喂给模型决定 tool_calls | mini `mini_langgraph.tools.tool_to_openai_schema`；真实 langchain-core schema 生成路径 |
| ToolNode | 工具执行节点：读最后一条 AIMessage 的 tool_calls，逐个执行工具，返回 ToolMessage 列表 | mini `mini_langgraph.prebuilt.ToolNode`；真实 `langgraph.prebuilt.ToolNode` |
| tools_condition | 条件边函数：最后一条消息带 tool_calls 则路由到 `"tools"`，否则路由到 END | mini `mini_langgraph.prebuilt.tools_condition`；真实 `langgraph.prebuilt.tools_condition` |
| handle_tool_errors | 工具异常策略开关：True 时把异常写成 error ToolMessage 回灌模型，False 时直接向上抛出 | mini `ToolNode.__init__` 布尔参数；真实 `langgraph.prebuilt.ToolNode`，默认 `_default_handle_tool_errors` |
| ReActAgent | `create_react_agent` 编译产物：agent 节点与 tools 节点构成的调用循环 | mini `mini_langgraph.prebuilt.create_react_agent`；真实 `langgraph.prebuilt.create_react_agent` |
| scripted model | 脚本化模型：按预设 replies 顺序返回 AIMessage，用于离线复现模型的工具调用决策 | demo `demos/_support.py:ScriptedModel` |

### 三、真实源码逐段讲解

先看 mini 侧工具定义。`@tool` 装饰器用 `inspect.signature` 遍历参数，把 Python 类型映射成 JSON 类型，无默认值的参数进入 `required` 列表；描述只取 docstring 第一行，其余 docstring 不进入 schema。

**`mini_langgraph/tools.py · 第 35–48 行`（mini 内核）**

```python
def tool(func: Callable) -> Tool:
    """装饰器：``@tool`` 把函数变成 ``Tool``；名字取函数名，描述取 docstring 首行。"""
    sig = inspect.signature(func)
    props: dict[str, dict] = {}
    required: list[str] = []
    for pname, p in sig.parameters.items():
        props[pname] = {"type": _json_type(p.annotation)}
        if p.default is inspect._empty:
            required.append(pname)
        else:
            props[pname]["default"] = p.default
    desc = (inspect.getdoc(func) or "").splitlines()[0] if inspect.getdoc(func) else ""
    return Tool(name=func.__name__, description=desc, func=func,
                parameters={"type": "object", "properties": props, "required": required})
```

这段实现的关键约定：`_PY_TO_JSON` 把 `str/int/float/bool/list/dict` 映射为 `string/integer/number/boolean/array/object`，注解无法识别时兜底为 `string`；`p.default is inspect._empty` 用来区分必填与可选。真实侧由 langchain-core 的 `create_schema_from_function` 完成同样的映射，额外支持嵌套模型、枚举、`Optional` 与默认值显式写入 schema；mini 为保持零依赖只覆盖标量类型。读者写工具时要注意：description 就是模型看到的工具说明，第一行务必写清工具用途与输入含义，docstring 其余部分不会被模型直接看到。

schema 与模型之间的关系需要明确：模型并不直接读 Python 函数源码，它消费的是 function schema 里的 name、description、parameters 三块。description 缺失或含糊时，模型可能在多个相近工具之间选错；参数类型标注错误时，模型会给出类型不匹配的 args，工具侧只能靠校验或异常兜底。生产侧还应为参数写清取值范围、单位和枚举含义，这些信息写在 docstring 首行和 description 字段里，而不是散落在函数体注释中。真实侧的 Tool 对象还会保留 return_schema、注解描述等元数据，供结构化输出校验使用；mini 不做这层保留，离线演示足以观察调用流程。

再看真实侧 ToolNode 的初始化。`ToolNode.__init__` 把传入的普通 callable 统一转成 BaseTool，登记到 `_tools_by_name` 字典，并在初始化阶段一次性解析每个工具的注入参数（如 InjectedState、InjectedStore）。

**`site_packages/langgraph/prebuilt/tool_node.py · 第 785–828 行`（真实源码）**

```python
    def __init__(
        self,
        tools: Sequence[BaseTool | Callable],
        *,
        name: str = "tools",
        tags: list[str] | None = None,
        handle_tool_errors: bool
        | str
        | Callable[..., str]
        | type[Exception]
        | tuple[type[Exception], ...] = _default_handle_tool_errors,
        messages_key: str = "messages",
        wrap_tool_call: ToolCallWrapper | None = None,
        awrap_tool_call: AsyncToolCallWrapper | None = None,
    ) -> None:
        """Initialize `ToolNode` with tools and configuration.

        Args:
            tools: Sequence of tools to make available for execution.
            name: Node name for graph identification.
            tags: Optional metadata tags.
            handle_tool_errors: Error handling configuration.
            messages_key: State key containing messages.
            wrap_tool_call: Sync wrapper function to intercept tool execution. Receives
                ToolCallRequest and execute callable, returns ToolMessage or Command.
                Enables retries, caching, request modification, and control flow.
            awrap_tool_call: Async wrapper function to intercept tool execution.
                If not provided, falls back to wrap_tool_call for async execution.
        """
        super().__init__(self._func, self._afunc, name=name, tags=tags, trace=False)
        self._tools_by_name: dict[str, BaseTool] = {}
        self._injected_args: dict[str, _InjectedArgs] = {}
        self._handle_tool_errors = handle_tool_errors
        self._messages_key = messages_key
        self._wrap_tool_call = wrap_tool_call
        self._awrap_tool_call = awrap_tool_call
        for tool in tools:
            if not isinstance(tool, BaseTool):
                tool_ = create_tool(cast("type[BaseTool]", tool))
            else:
                tool_ = tool
            self._tools_by_name[tool_.name] = tool_
            # Build injected args mapping once during initialization in a single pass
            self._injected_args[tool_.name] = _get_all_injected_args(tool_)
```

`handle_tool_errors` 在真实侧是一个联合类型：布尔、字符串模板、可调用异常处理器、异常类型或类型元组；默认值是 `_default_handle_tool_errors`——只有 `ToolInvocationError` 被转成消息，其它异常继续抛出。mini 把这一策略简化为布尔开关：True 回灌、False 抛错。`messages_key` 允许状态里消息字段不叫 `messages`，这是为多消息历史的图结构留的扩展点。初始化阶段完成工具归一化，而不是每次执行时再判断类型，属于典型的「编译期一次性成本」取舍。

注入参数是真实侧特有的能力：工具函数可以声明 InjectedState、InjectedStore、ToolRuntime 等特殊参数，ToolNode 在调用时把当前状态、存储或运行期上下文填进去，而不需要模型在 args 里重复传。初始化阶段一次性解析这些注入参数并登记到 `_injected_args`，执行阶段只做取值注入。mini 不支持注入参数，工具函数只依赖 args dict；移植到真实侧时，需要把 mini 版本里从状态读取的字段改写成注入参数或显式传入。

工具执行的单条路径在 `_run_one`。它先按 `call["name"]` 从工具表取工具，包装成 ToolCallRequest；没有配置拦截器时直接走 `_execute_tool_sync`，配置了 `wrap_tool_call` 时由拦截器决定是否执行、是否改写请求。

**`site_packages/langgraph/prebuilt/tool_node.py · 第 1065–1122 行`（真实源码）**

```python
    def _run_one(
        self,
        call: ToolCall,
        input_type: Literal["list", "dict", "tool_calls"],
        tool_runtime: ToolRuntime,
    ) -> ToolMessage | Command | list[Command | ToolMessage]:
        """Execute single tool call with wrap_tool_call wrapper if configured.

        Args:
            call: Tool call dict.
            input_type: Input format.
            tool_runtime: Tool runtime.

        Returns:
            ToolMessage or Command.
        """
        # Validation is deferred to _execute_tool_sync to allow interceptors
        # to short-circuit requests for unregistered tools
        tool = self.tools_by_name.get(call["name"])

        # Create the tool request with state and runtime
        tool_request = ToolCallRequest(
            tool_call=call,
            tool=tool,
            state=tool_runtime.state,
            runtime=tool_runtime,
        )

        config = tool_runtime.config

        if self._wrap_tool_call is None:
            # No wrapper - execute directly
            return self._execute_tool_sync(tool_request, input_type, config)

        # Define execute callable that can be called multiple times
        def execute(req: ToolCallRequest) -> ToolMessage | Command:
            """Execute tool with given request. Can be called multiple times."""
            return self._execute_tool_sync(req, input_type, config)

        # Call wrapper with request and execute callable
        try:
            return self._wrap_tool_call(tool_request, execute)
        except GraphBubbleUp:
            # Interrupts always propagate, as they do without a wrapper.
            raise
        except Exception as e:
            # Wrapper threw an exception. The model can't fix a resume value that
            # doesn't match an interrupt's `response_schema`, so it's never handled.
            if not self._handle_tool_errors or is_invalid_resume(e):
                raise
            # Convert to error message
            content = _handle_tool_error(e, flag=self._handle_tool_errors)
            return ToolMessage(
                content=content,
                name=tool_request.tool_call["name"],
                tool_call_id=tool_request.tool_call["id"],
                status="error",
            )
```

这里的失败路径有三层：第一层，工具名不存在时，`tool` 为 None，校验延迟到 `_execute_tool_sync` 内部完成，目的是让拦截器仍能先看到未注册工具的请求；第二层，拦截器自身抛异常，`GraphBubbleUp`（interrupt 类控制流）原样向上传播，其余异常在 `handle_tool_errors` 允许时转成 error ToolMessage；第三层，`is_invalid_resume(e)` 判定为 resume 值与 interrupt schema 不匹配时不做错误回灌，直接抛出，因为模型无法靠重试修复这类问题。对比 mini 侧的 ToolNode.invoke：它同样遍历 tool_calls，但不做拦截器与注入参数，未知工具与函数异常都在同一段 try/except 内处理。

**`mini_langgraph/prebuilt.py · 第 31–64 行`（mini 内核）**

```python
    def invoke(self, state: dict) -> dict:
        messages = state.get(self.messages_key, [])
        if not messages:
            raise ValueError("ToolNode requires at least one message in state['messages'].")
        last = messages[-1]
        tool_calls = getattr(last, "tool_calls", None)
        if not tool_calls:
            raise ValueError(
                "ToolNode only accepts a message with tool_calls as the last message; got "
                f"{type(last).__name__} without tool_calls."
            )
        out: list[ToolMessage] = []
        for call in tool_calls:
            name = call.get("name")
            args = call.get("args") or {}
            call_id = call.get("id") or ""
            t = self.tools.get(name)
            if t is None:
                msg = f"Error: Tool '{name}' not found. Available tools: {sorted(self.tools)}"
                if not self.handle_tool_errors:
                    raise KeyError(msg)
                out.append(ToolMessage(content=msg, tool_call_id=call_id, name=str(name), status="error"))
                continue
            try:
                result = t.invoke(args)
                if inspect.isawaitable(result):  # pragma: no cover - 离线同步场景
                    raise TypeError("mini ToolNode does not support async tools.")
                out.append(ToolMessage(content=str(result), tool_call_id=call_id, name=name, status="success"))
            except Exception as exc:  # noqa: BLE001
                if not self.handle_tool_errors:
                    raise
                out.append(ToolMessage(content=f"Error: {type(exc).__name__}: {exc}", tool_call_id=call_id,
                                       name=str(name), status="error"))
        return {self.messages_key: out}
```

mini 的循环顺序是：取出最后一条消息 → 读 `tool_calls` → 逐个调用；未知工具拼装 `Error: Tool '{name}' not found. Available tools: [...]` 文案，`handle_tool_errors=False` 时抛 KeyError，否则追加 `status="error"` 的 ToolMessage；工具函数抛异常时文案为 `Error: {type(exc).__name__}: {exc}`，成功则 `status="success"`。真实侧未知工具文案不同：`Error: {requested_tool} is not a valid tool, try one of [{available_tools}].`（`INVALID_TOOL_NAME_ERROR_TEMPLATE`，tool_node.py#L122-L124；available_tools 用 `, ` 拼接、不加引号，校验在 `_validate_tool_call`，tool_node.py#L1336-L1347），不含 mini 那样的 `Available tools:` 字段名后缀。多个 tool_calls 的结果按调用列表顺序产出，每条 ToolMessage 用 `tool_call_id` 与原始调用对齐——这是上游模型按 id 回填工具结果的契约，id 不匹配会导致后续消息无法对齐。

多个 tool_calls 在同一轮 AIMessage 里出现时，ToolNode 按列表顺序逐个执行，而不是按完成先后回灌；真实侧在并发执行工具时仍会把 ToolMessage 排列回原始调用顺序。这样模型看到的工具结果与自己发出的调用一一对应，不会出现结果乱序。工程上要警惕：工具函数必须是幂等或可重试的，因为错误回灌后模型可能对同一目标工具再次发起调用；副作用型工具（写库、发消息）在重试场景下需要自己处理去重。另外，ToolNode 返回的 messages 只包含本轮新产生的 ToolMessage，历史消息由 messages 通道的 reducer 累积，不在节点返回值里重复携带。

最后看工具返回值到 ToolMessage content 的归一化。`msg_content_output` 接受字符串、内容块列表，其它对象先尝试 JSON 序列化，失败再退化为 `str()`。

**`site_packages/langgraph/prebuilt/tool_node.py · 第 331–358 行`（真实源码）**

```python
def msg_content_output(output: Any) -> str | list[dict]:
    """Convert tool output to `ToolMessage` content format.

    Handles `str`, `list[dict]` (content blocks), and arbitrary objects by attempting
    JSON serialization with fallback to str().

    Args:
        output: Tool execution output of any type.

    Returns:
        String or list of content blocks suitable for `ToolMessage.content`.
    """
    if isinstance(output, str) or (
        isinstance(output, list)
        and all(
            isinstance(x, dict) and x.get("type") in TOOL_MESSAGE_BLOCK_TYPES
            for x in output
        )
    ):
        return output
    # Technically a list of strings is also valid message content, but it's
    # not currently well tested that all chat models support this.
    # And for backwards compatibility we want to make sure we don't break
    # any existing ToolNode usage.
    try:
        return json.dumps(output, ensure_ascii=False)
    except Exception:
        return str(output)
```

这一层的设计取舍是：工具返回类型不做强约束，保持与不同模型供应商消息格式的兼容性；JSON 失败时退化到字符串，避免工具结果成为阻塞 Agent 的异常点。mini 侧直接 `str(result)`，省略 JSON 序列化尝试，离线演示足够，真实生产环境中复杂结构工具建议显式返回字符串或 dict。

`create_react_agent` 把上述组件组装成图。真实侧在函数体内建 StateGraph，挂 `agent` 与 `tools` 两个节点，入口指向 agent，agent 的出边走 `should_continue`（与 tools_condition 同族：有 tool_calls 继续调工具，否则结束），tools 的出边回到入口节点。

**`site_packages/langgraph/prebuilt/chat_agent_executor.py · 第 863–902 行`（真实源码）**

```python
    workflow = StateGraph(
        state_schema=state_schema or AgentState, context_schema=context_schema
    )

    # Define the two nodes we will cycle between
    workflow.add_node(
        "agent",
        RunnableCallable(call_model, acall_model),
        input_schema=input_schema,
    )
    workflow.add_node("tools", tool_node)

    # Optionally add a pre-model hook node that will be called
    # every time before the "agent" (LLM-calling node)
    if pre_model_hook is not None:
        workflow.add_node("pre_model_hook", pre_model_hook)  # type: ignore[arg-type]
        workflow.add_edge("pre_model_hook", "agent")
        entrypoint = "pre_model_hook"
    else:
        entrypoint = "agent"

    # Set the entrypoint as `agent`
    # This means that this node is the first one called
    workflow.set_entry_point(entrypoint)

    agent_paths = []
    post_model_hook_paths = [entrypoint, "tools"]

    # Add a post model hook node if post_model_hook is provided
    if post_model_hook is not None:
        workflow.add_node("post_model_hook", post_model_hook)  # type: ignore[arg-type]
        agent_paths.append("post_model_hook")
        workflow.add_edge("agent", "post_model_hook")
    else:
        agent_paths.append("tools")

    # Add a structured output node if response_format is provided
    if response_format is not None:
        workflow.add_node(
            "generate_structured_response",
```

这段片段里还能看到 pre_model_hook、post_model_hook、结构化输出节点都是可选挂载：hook 节点存在时先经过 hook 再到 agent，结构化输出节点存在时在结束前生成结构化响应。mini 版本去掉了这些扩展点，只保留 agent、tools 两节点与一条条件边，结构为 `START → agent →(tools_condition)→ tools → agent … → END`。需要提醒：真实侧 `create_react_agent` 在 1.x 已标记弃用，新项目推荐 langchain 包的 `create_agent`，但本教程用预置函数是为了讲清「图加条件边」的本质，机制不变。

create_react_agent 的输入输出都是 MessagesState 形状：输入 dict 至少含 messages 列表，返回 dict 的 messages 字段包含累积后的完整消息历史。`prompt` 参数可以是静态 system 字符串，也可以是接收状态、返回提示词文本的函数，挂载后作为 SystemMessage 排在历史消息之前。`checkpointer` 允许跨 invoke 保留会话记忆，`store` 提供长期外部记忆；这两个部件与第三篇讲的检查点、存储一一对应。脚本化模型在这一层必须满足两个约束：`bind_tools(tools)` 要么返回可 invoke 的模型，要么返回自身；`invoke(messages)` 返回的必须是 AIMessage，否则 call_model 节点会抛类型错误。

### 四、动手验证

对应 demo 为 `demos/demo_17_react_toolnode.py`，快照为 `outputs/expected/demo_17_react_toolnode.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_17
```

快照实测要点：工具 schema 中 `cu_pct` 为 number、`category` 与 `price` 为 string，三个参数均在 required 列表；create_react_agent 跑一轮后消息角色序列在 mini 与真实两侧完全一致（same: True）。

| 场景 | 实测结果（mini / real 对照） | 边界与说明 |
| --- | --- | --- |
| 一轮工具调用 | roles 为 user → assistant（空 content）→ tool → assistant（结论）；两侧相同 | AIMessage 的 content 为空字符串，工具结果在 ToolMessage 中 |
| 正常工具调用 | 回灌 BOM 语料条目：线束选型，铜价每上涨 10% 低压线束单价大约上涨 4% 到 6% | 结果按 tool_call_id 对齐 |
| 未知工具 | mini 回灌 `Error: Tool 'missing_tool' not found. Available tools: ['broken_quote', 'calc_harness_delta', 'lookup_bom']` | 工具表名排序后列出 |
| 工具抛异常 | 回灌 `Error: RuntimeError: 外部报价接口超时（模拟）` | 异常类型与消息都写入 ToolMessage |
| 条件分支 | 带 tool_calls 返回 `tools`；纯文本 AIMessage 返回 `__end__` | 无消息时 tools_condition 在真实侧抛 ValueError |
| 严格模式 | `handle_tool_errors=False` 时未知工具抛 KeyError，文案同错误消息 | 异常不回灌模型 |
| 真实 ToolNode 单独 invoke | `ValueError: Missing required config key 'N/A' for 'tools'.` | ToolNode 是 RunnableCallable，脱离图上下文缺少运行期 config |

小实验（不改快照）：把 `broken_quote` 的异常改为返回一个 dict 而不是 raise，观察 ToolMessage.content 是 JSON 字符串还是 `str()` 退化结果；再把 `handle_tool_errors=False` 应用到正常工具上，确认工具本身不抛错时该开关不影响成功路径。ScriptedModel 的约束：`bind_tools` 返回自身、`invoke` 按 replies 顺序取值，耗尽后重复最后一条；真实侧用 RunnableLambda 包装脚本化模型，并手工把 `bind_tools` 替换为恒等 lambda，以兼容 create_react_agent 的静态模型路径。

### 五、自测题与答案

1. `@tool` 装饰器从函数的哪里取工具描述、从哪里取参数 schema？
答：描述取 docstring 第一行（其余 docstring 不进 schema）；参数 schema 取自 `inspect.signature`，类型注解映射为 JSON 类型，无默认值的参数进入 required 列表。

2. ToolNode 从状态里取哪条消息作为工具调用来源？最后一条消息没有 tool_calls 时会怎样？
答：取 messages 最后一条 AIMessage 的 tool_calls；mini 侧抛 ValueError 提示只接受带 tool_calls 的消息作为最后一条，真实侧由校验路径处理。

3. 多个 tool_calls 同时出现时，结果如何与原始调用对齐？
答：按 tool_calls 列表顺序逐个执行，每条 ToolMessage 用 `tool_call_id` 与原始 call 的 id 对齐，`name` 字段回写工具名；顺序固定，结果不按完成先后排序。

4. `handle_tool_errors=True` 与 `False` 在未知工具、工具抛异常时的行为差异是什么？
答：True 时异常或未知工具写成 `status="error"` 的 ToolMessage 回灌模型，图继续跑；False 时异常直接向上抛出（mini 未知工具抛 KeyError），图中断。

5. `create_react_agent` 编译出的图主循环由哪两个节点和哪条条件边构成？消息序列长什么样？
答：节点为 `agent`（模型调用）与 `tools`（ToolNode），条件边为 tools_condition/should_continue：agent 出边在有 tool_calls 时去 tools，否则 END；tools 出边回到 agent。消息序列为 human → ai(tool_calls) → tool → ai(结论)。

## 第 18 章 多代理

单代理把所有推理与工具调用挤在一条循环里，多代理则把职责拆给多个 worker：由一个 Supervisor 节点负责调度，worker 完成自己的子任务后回到 Supervisor，再决定派给下一个 worker 还是收口。本章讲 Supervisor 模式的两种调度方式（Command.goto 与条件边路径）、messages 通道如何记录交接轨迹、两轮调度的收口过程，以及 goto 指向不存在节点时 mini 与真实侧的行为差异和防护手段。

### 一、本章目标与前置

读完本章应当能够：用 `Command(goto=..., update=...)` 在节点返回值里同时完成状态更新与跳转；区分 Command.goto 调度与条件边返回节点名两种方式的使用场景；在 messages reducer 上累积 worker 交接记录；说明 Supervisor 无任务可派时如何收口到 END；识别 goto 目标未注册的失败路径，并在代码侧加白名单校验。

前置知识：第二篇的条件边、汇合边与 reducer 通道；上一章 ToolNode 与消息序列。本章 demo 里 Supervisor 是一个普通函数节点，worker_a / worker_b 各自读 query、写 log 与 messages；图中 worker_a、worker_b 的普通边都指回 supervisor，形成「主管派单 → 工人干活 → 主管再派」的星型结构。

多代理拆分的工程动机是职责边界：检索 worker 只对接语料与检索逻辑，核算 worker 只处理单价与良率假设，主管只看整体进度决定下一站。相比把所有工具调用堆在一个 agent 节点里，拆分后每个 worker 的提示词、工具集和失败路径都可以单独维护与测试。星型结构是最常见的多代理拓扑：worker 之间不直接通信，全部经过 Supervisor 中转，避免网状调用带来的循环依赖和状态分叉。本章 demo 的 Supervisor 用轮次计数决定派单，真实系统里这个决策可以来自模型节点：主管读取 messages 历史后判断还差哪类工作，再选择对应 worker。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Supervisor | 调度节点：根据当前状态决定下一个执行的 worker 或收口，不亲自执行业务子任务 | demo 节点 `supervisor`；真实工程中为独立图或节点 |
| Command | 节点返回值形态：`update` 写状态、`goto` 指定下一节点，二者同时生效并替代普通边 | mini `mini_langgraph.types.Command`；真实 `langgraph.types.Command` |
| goto | Command 的跳转字段，取值可为节点名、Send 或二者序列；给出后源节点普通边与条件边不再求值 | mini `Command.goto`；真实 `Command.goto` |
| 条件边调度 | 在 path 函数里返回节点名或路径列表，由图引擎计算下一任务；与 Command.goto 互补 | mini `mini_langgraph.graph.StateGraph.add_conditional_edges`；真实 `langgraph.graph.state.StateGraph.add_conditional_edges` |
| add_messages reducer | messages 通道的合并函数，按消息 id 合账、列表追加，worker 每次产出的 AIMessage 都累积进来 | mini `mini_langgraph.messages.add_messages`；真实 `langgraph.graph.message.add_messages` |
| pending write | 节点产生、尚未应用到通道的写入；Command 的 update 与 goto 先落成 pending writes，再由引擎在超步边界应用 | mini `_TaskResult`；真实 `langgraph.pregel._io.map_command` |
| task path | 任务在图中的路径标识，区分 PULL（普通拉取）与 PUSH（Send/Command 推送）任务 | mini `_Task`；真实 `langgraph.pregel._algo.PregelExecutableTask` |
| 白名单校验 | 在派单前检查目标 worker 是否注册在节点表内，避免 goto 到拼写错误或已删除的节点 | 工程防护，两侧 mini/真实都需自行实现 |

### 三、真实源码逐段讲解

先看真实 Command 的字段定义。Command 携带 `graph`、`update`、`resume`、`goto` 四个字段：`graph` 指定目标图（`PARENT` 指向父图），`update` 是状态更新 dict，`resume` 配合 interrupt 恢复，`goto` 是下一节点、Send 或序列。

**`site_packages/langgraph/types.py · 第 906–955 行`（真实源码）**

```python
class Command(Generic[N], ToolOutputMixin):
    """One or more commands to update the graph's state and send messages to nodes.

    Args:
        graph: Graph to send the command to. Supported values are:

            - `None`: the current graph
            - `Command.PARENT`: closest parent graph
        update: Update to apply to the graph's state.
        resume: Value to resume execution with. To be used together with [`interrupt()`][langgraph.types.interrupt].
            Can be one of the following:

            - Mapping of interrupt ids to resume values
            - A single value with which to resume the next interrupt
        goto: Can be one of the following:

            - Name of the node to navigate to next (any node that belongs to the specified `graph`)
            - Sequence of node names to navigate to next
            - `Send` object (to execute a node with the input provided)
            - Sequence of `Send` objects
    """

    graph: str | None = None
    update: Any | None = None
    resume: dict[str, Any] | Any | None = None
    goto: Send | Sequence[Send | N] | N = ()

    def __repr__(self) -> str:
        # get all non-None values
        contents = ", ".join(
            f"{key}={value!r}" for key, value in asdict(self).items() if value
        )
        return f"Command({contents})"

    def _update_as_tuples(self) -> Sequence[tuple[str, Any]]:
        if isinstance(self.update, dict):
            return list(self.update.items())
        elif isinstance(self.update, (list, tuple)) and all(
            isinstance(t, tuple) and len(t) == 2 and isinstance(t[0], str)
            for t in self.update
        ):
            return self.update
        elif keys := get_cached_annotated_keys(type(self.update)):
            return get_update_as_tuples(self.update, keys)
        elif self.update is not None:
            return [(ROOT, self.update)]
        else:
            return []

    PARENT: ClassVar[Literal["__parent__"]] = "__parent__"
```

`_update_as_tuples` 把 update 规整成「通道名、值」的元组序列：dict 直接展开成 items，二元组列表原样保留，其它可注解类型按注解键展开，None 时产出空序列。这个规整步骤保证引擎侧可以用统一方式消费更新，而不必关心 Command 用了哪种 update 写法。mini 的 Command 是 dataclass 复刻，字段名一致，但 `graph` 只记录字段、不实现跨图跳转。

四个字段的使用边界要分清：`update` 与普通 dict 返回值等价，都是向通道写入；`goto` 是在节点返回的同时直接指定后继，不再经过源节点上挂的边；`resume` 只在 invoke/stream 输入场景生效，用来唤醒被 interrupt 挂起的任务，不能作为节点结果里的跳转；`graph=Command.PARENT` 用于跨子图回父图。混用 update 与 goto 时要注意：写入在超步边界应用，跳转立即生效到下一任务，两者互不阻塞。Command 也支持 Sequence 形式的 goto，可以同时派发多个目标，这一点与 Send 列表扇出衔接。

**`mini_langgraph/types.py · 第 39–64 行`（mini 内核）**

```python
@dataclass(repr=False)
class Command:
    """节点返回值里的控制指令（真实侧 ``langgraph.types.Command``）。

    - ``update``: 状态更新 dict（等价于普通返回 dict），None 表示无更新；
    - ``goto``: 跳转目标，str / Send / Sequence[str | Send]，给出 goto 后该节点的普通边与条件边不再求值；
    - ``resume``: 仅作为 **invoke/stream 的输入** 时生效，用于唤醒 interrupt 挂起的任务；
    - ``graph``: 子图跳转（mini 只记录字段，不实现跨图跳转）。
    """

    graph: str | None = None
    update: Any = None
    resume: Any = field(default=_NO_RESUME)
    goto: Any = ()

    def __repr__(self) -> str:
        parts = []
        if self.graph is not None:
            parts.append(f"graph={self.graph!r}")
        if self.update is not None:
            parts.append(f"update={self.update!r}")
        if self.resume is not _NO_RESUME:
            parts.append(f"resume={self.resume!r}")
        if self.goto:
            parts.append(f"goto={self.goto!r}")
        return f"Command({', '.join(parts)})"
```

mini 的 `resume` 默认值用一个哨兵对象 `_NO_RESUME` 区分「未提供 resume」与「resume=None」；`goto` 默认空元组。`__repr__` 只输出非空字段，方便调试时看清一次 Command 究竟改了什么、跳到哪里。工程上读 Command 时要注意：goto 一旦给出，源节点上挂的普通边和条件边都不再求值，这是 Command 调度与条件边调度最本质的区别——调度决策被节点自己拿走了。

再看图层如何登记条件边。真实 `add_conditional_edges` 把 path callable 包成 runnable，生成条件名，校验同名条件不重复，最后存成 BranchSpec；path_map 把路径名映射到真实节点名，路径可以是 END。

**`site_packages/langgraph/graph/state.py · 第 986–1034 行`（真实源码）**

```python
    def add_conditional_edges(
        self,
        source: str,
        path: Callable[..., Hashable | Sequence[Hashable]]
        | Callable[..., Awaitable[Hashable | Sequence[Hashable]]]
        | Runnable[Any, Hashable | Sequence[Hashable]],
        path_map: dict[Hashable, str] | list[str] | None = None,
    ) -> Self:
        """Add a conditional edge from the starting node to any number of destination nodes.

        Args:
            source: The starting node. This conditional edge will run when
                exiting this node.
            path: The callable that determines the next node or nodes.

                If not specifying `path_map` it should return one or more nodes.

                If it returns `'END'`, the graph will stop execution.
            path_map: Optional mapping of paths to node names.

                If omitted the paths returned by `path` should be node names.

        Returns:
            Self: The instance of the graph, allowing for method chaining.

        !!! warning
            Without type hints on the `path` function's return value (e.g., `-> Literal["foo", "__end__"]:`)
            or a path_map, the graph visualization assumes the edge could transition to any node in the graph.

        """
        if self.compiled:
            logger.warning(
                "Adding an edge to a graph that has already been compiled. This will "
                "not be reflected in the compiled graph."
            )

        # find a name for the condition
        path = coerce_to_runnable(path, name=None, trace=True)
        name = path.name or "condition"
        # validate the condition
        if name in self.branches[source]:
            raise ValueError(
                f"Branch with name `{path.name}` already exists for node `{source}`"
            )
        # save it
        self.branches[source][name] = BranchSpec.from_path(path, path_map, True)
        if schema := self.branches[source][name].input_schema:
            self._add_schema(schema)
        return self
```
 这段实现里有个告警：path 函数没有返回类型注解（如 `-> Literal["foo", "__end__"]`）也没有 path_map 时，图可视化会假定它可能跳到图里任意节点，影响导航与调试视图。`self.compiled` 为 True 后再加边只记 warning 不生效，提醒不要在编译后改图。mini 的对应实现更直接：path_map 为列表时规整成恒等 dict，每个目标经过 `_check_key` 校验存在性，然后挂到 branches 字典。

BranchSpec 在真实侧还携带输入 schema 信息：path 函数如果声明了类型注解，引擎会据此推导状态输入字段，编译阶段并入图 schema。path_map 解决的是「路径别名」问题：模型或 path 函数返回一个短名，图里实际节点名可能不同，映射表负责对齐。同一个源节点可以挂多个条件边，引擎按注册顺序求值；demo 里 Supervisor 的后继由 Command.goto 直接给出，图上不再挂条件边，worker 的后继则是固定普通边指回主管。

调度意图最终要变成下一超步的任务。真实 `prepare_single_task` 按 task_path 判断任务类型：PUSH 且携带 Call 对象走 functional 调用路径，PUSH 走 Send 路径，其余作为普通 PULL 任务准备。

**`site_packages/langgraph/pregel/_algo.py · 第 523–580 行`（真实源码）**

```python
def prepare_single_task(
    task_path: tuple[Any, ...],
    task_id_checksum: str | None,
    *,
    checkpoint: Checkpoint,
    checkpoint_id_bytes: bytes,
    checkpoint_null_version: V | None,
    pending_writes: list[PendingWrite],
    processes: Mapping[str, PregelNode],
    channels: Mapping[str, BaseChannel],
    managed: ManagedValueMapping,
    config: RunnableConfig,
    step: int,
    stop: int,
    for_execution: bool,
    store: BaseStore | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    manager: None | ParentRunManager | AsyncParentRunManager = None,
    input_cache: dict[INPUT_CACHE_KEY_TYPE, Any] | None = None,
    cache_policy: CachePolicy | None = None,
    retry_policy: Sequence[RetryPolicy] = (),
) -> None | PregelTask | PregelExecutableTask:
    """Prepares a single task for the next Pregel step, given a task path, which
    uniquely identifies a PUSH or PULL task within the graph."""
    configurable = config.get(CONF, {})
    parent_ns = configurable.get(CONFIG_KEY_CHECKPOINT_NS, "")
    task_id_func = _xxhash_str if checkpoint["v"] > 1 else _uuid5_str

    if task_path[0] == PUSH and isinstance(task_path[-1], Call):
        return prepare_push_task_functional(
            cast(tuple[str, tuple, int, str, Call], task_path),
            task_id_checksum,
            checkpoint=checkpoint,
            checkpoint_id_bytes=checkpoint_id_bytes,
            pending_writes=pending_writes,
            channels=channels,
            managed=managed,
            config=config,
            step=step,
            stop=stop,
            for_execution=for_execution,
            store=store,
            checkpointer=checkpointer,
            manager=manager,
            cache_policy=cache_policy,
            retry_policy=retry_policy,
            parent_ns=parent_ns,
            task_id_func=task_id_func,
        )

    elif task_path[0] == PUSH:
        return prepare_push_task_send(
            cast(tuple[str, tuple], task_path),
            task_id_checksum,
            checkpoint=checkpoint,
            checkpoint_id_bytes=checkpoint_id_bytes,
            pending_writes=pending_writes,
            channels=channels,
```

task_id 生成函数按 checkpoint 版本二选一：新版本用 xxhash，旧版本用 uuid5；任务标识要稳定可复现，checkpointer 与缓存依赖它。task_path 同时决定任务从哪个通道取输入、触发哪些通道。mini 侧的任务准备没有这套版本分流，任务名直接取节点名，task id 形如 `task-NNN` / `send-NNN`，真实侧为 uuid；快照已对 id 做 normalize，不判等。

任务准备阶段还要解析触发器集合：一个任务读取了哪些通道，这些通道被写入后才会再次唤醒它。PULL 任务由图边或条件边触发，读取的是快照通道；PUSH 任务由 Send 或 Command 触发，携带独立负载。Supervisor 派发的 worker 属于 PULL 还是 PUSH，取决于 goto 的写法：字符串节点名走普通边调度，Send 负载走 PUSH 调度。理解这一区分有助于解释为什么某些 worker 在 messages 更新后被唤醒、另一些只在主管明确派单时才启动。

关键的差异在 goto 目标校验。mini 在把 Command.goto 转成任务列表时，逐个检查目标是否在节点表内，未注册且不是 START 时直接抛 InvalidUpdateError。

**`mini_langgraph/graph.py · 第 517–533 行`（mini 内核）**

```python
    def _targets_from(self, target: Any, task_label: str = "pregel_pull") -> list[_Task]:
        """把 Command.goto 的取值转成任务列表。"""
        items = _goto_items(target)
        tasks: list[_Task] = []
        for item in items:
            if isinstance(item, Send):
                tasks.append(self._new_task(item.node, item.arg, label="pregel_push"))
            elif isinstance(item, str):
                if item == END:
                    continue
                if item not in self.nodes and item != START:
                    raise InvalidUpdateError(f"Command.goto target {item!r} not found in graph.")
                if item != START:
                    tasks.append(self._new_task(item, None, label=task_label))
            else:
                raise InvalidUpdateError(f"Invalid goto target: {item!r}")
        return tasks
```

文案为 `Command.goto target {item!r} not found in graph.`；注意 mini 在 `_targets_from` 里只对字符串 goto 目标做节点表校验，Command.goto 携带的 Send 不在此路径校验（Send 的节点名校验只在条件边路径 `_advance` 中覆盖，见 graph.py#L571-L573）。真实侧把 Command 的 goto 落成一条伪边通道写入（`branch:to:<节点名>`），任务准备阶段找不到对应 process 时只记日志、忽略该任务，不抛异常。这正是快照里「mini: InvalidUpdateError …，real: 未报错」的来源。两者的工程含义不同：mini 是 fail-fast，拼写错误在跑图早期暴露；真实是宽松忽略，调度错误可能表现为「任务凭空消失、图提前收口」，排查成本更高。防护做法是在 Supervisor 节点里先维护合法 worker 集合，goto 前做白名单校验，非法目标按未知任务处理而不是直接拼 goto 字符串。

除了 goto 目标未注册，多代理场景还有两类常见失败：一是 worker 把结果写进了主管读不到的通道名，二是 messages reducer 缺失导致历史交接被覆盖。前者表现为主管永远读到空状态，后者表现为上一轮 worker 的消息在新一轮丢失。排查时先看 get_state 里的通道内容，再核对节点返回的 dict 键名与 state schema 是否一致。多代理之间传递的结构化字段尽量收敛到固定 TypedDict，避免主管和 worker 各自用不同 key 表达同一信息。

### 四、动手验证

对应 demo 为 `demos/demo_18_supervisor_multiagent.py`，快照为 `outputs/expected/demo_18_supervisor_multiagent.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_18
```

快照实测：mini 与真实两侧 log 完全一致（same: True），messages 序列均为两个 `ai` 类型；Supervisor 按 round 计数：0 派 worker_a，1 派 worker_b，达到 2 轮收口。

| 步骤 | log 轨迹（mini / real 一致） | 状态字段 |
| --- | --- | --- |
| 第 1 轮派单 | `supervisor: 第 1 轮派给 worker_a` | round=1，next_worker=worker_a |
| worker_a 交接 | `worker_a: 检索到 d_harness：线束选型：铜价每上涨 10%，低压线` | messages 追加 AIMessage |
| 第 2 轮派单 | `supervisor: 第 2 轮派给 worker_b` | round=2 |
| worker_b 交接 | `worker_b: 核算线束单价区间，复核报价良率假设与年降条款` | messages 再追加 AIMessage |
| 收口 | `supervisor: 已完成 2 轮调度，收口` | goto=END |
| 失败路径 | mini 抛 `InvalidUpdateError: Command.goto target 'ghost_worker' not found in graph.`；real 未报错 | 真实侧仅日志忽略 |

两种调度方式的取舍：Command.goto 把决策权留在节点内，适合主管需要根据 update 结果动态选人的场景；条件边返回节点名把决策放在图层，便于把路由规则集中管理、可视化。「每个 agent 各自一张图」的方案隔离性更强、子图可独立复用，但跨图通信要走 Command(graph=PARENT) 或返回值传递，状态合并与可观测性更复杂；星型 Supervisor 共享一张状态图，交接轨迹天然落在同一个 messages 通道，调试成本低。小实验（不改快照）：把 Supervisor 的轮次上限改成 3，在 worker_b 之后再加一个 worker_c，观察 log 顺序与 messages 数量；再把 goto 目标改成拼写错误的节点名，分别在 mini 与真实侧看行为差异。

快照里 messages 只记录了两个 `ai` 类型，是因为 demo 的两个 worker 各产出一条 AIMessage；主管本身只写 log，不产生消息。这说明 messages 通道不是强制每个节点都写，哪些节点发言由业务决定。log 通道用 `operator.add` 累加，每条交接记录都进入历史；如果后续要做交接回放或主管审计，直接读 log 通道即可，不需要重新解析消息文本。多代理图在真实项目里通常还会接 checkpointer：每完成一轮调度保存一个检查点，主管宕机后可以从最近状态继续派单，而不是从头跑一遍检索。

### 五、自测题与答案

1. `Command(update=..., goto=...)` 里 update 与 goto 的生效时机是什么？给出 goto 后源节点的普通边还会求值吗？
答：update 落成 pending writes 在超步边界应用到通道；goto 直接指定下一任务。给出 goto 后，源节点上挂的普通边与条件边都不再求值。

2. Supervisor 星型结构里 worker 完成后回到哪里？图上是怎么连接的？
答：worker_a、worker_b 的普通边都指回 supervisor，由 Supervisor 再决定下一个 worker 或收口；worker 之间不直连。

3. 为什么 messages 通道必须用 `add_messages` reducer？用普通 list 字段会发生什么？
答：reducer 负责把各节点追加的消息按 id 合账、列表累积；普通 list（LastValue）在同一超步多写会触发 InvalidUpdateError，跨轮次也无法保留历史交接。

4. goto 指向不存在节点时，mini 与真实侧分别是什么行为？风险是什么？
答：mini fail-fast 抛 InvalidUpdateError，文案含目标名；真实侧找不到对应 process，记日志后忽略任务。风险：真实侧任务凭空消失，图可能提前收口，错误表现隐蔽。

5. 有哪些防护手段避免 goto 到未注册节点？
答：在 Supervisor 内维护合法 worker 白名单集合，派单前校验目标名；条件边场景把目标列入 path_map；派单失败时按未知任务显式记录日志，而不是返回非法节点名。

## 第 19 章 并行 map-reduce

map-reduce 把一个列表拆成多个相互独立的并行子任务，逐个 map 后再汇合归并。LangGraph 里扇出由条件边返回一组 `Send` 完成：每个 Send 携带自己的负载，独立成为一个 PUSH 任务；map 结果用 `operator.add` reducer 折叠进同一个通道；reduce 节点拿到汇总后去重排序。本章讲 Send 的语义、任务 id 与输入隔离、updates 流里 Send 与任务的对应关系、并发执行与顺序归并的确定性，以及空列表与递归上限的边界。

### 一、本章目标与前置

读完本章应当能够：写出条件边返回 `[Send("map_one", {"item": item}) for item in items]` 的扇出函数；说明每个 Send 任务为何是独立输入、不经状态 schema；解释 `operator.add` 通道如何把多个 map 结果累积到 mapped；判断 reduce 在并发完成后才启动；指出空 items 直接路由到 reduce 的边界；理解扇出任务数与 recursion_limit 的关系。

前置知识：第二篇 reducer 通道（`Annotated[list, operator.add]`）、条件边与超步 BSP 模型；上一章 Command 与任务路径。注意：mini 里 Send 只能从条件边 path 返回，节点直接返回 Send 列表会被判定为非法更新——这是引擎层的位置约束，不是写法偏好。

map-reduce 的典型输入是一批彼此独立的子问题：多条成本问题各自检索、多个供应商报价各自比对、多个部件成本各自核算。子任务之间没有读写依赖，适合放进同一个超步并发执行；汇总阶段再读取全部结果做去重、排序、聚合或投票。LangGraph 不提供单独的「并行节点」概念，并发能力完全由 Send 扇出和超步引擎给出：条件边返回几个 Send，引擎就为同一目标节点派发几个任务，它们在同一超步内被调度。BSP 模型保证了语义清晰：本超步的所有 map 任务看不到彼此的中间写入，只能读到超步开始时的快照，结果在下一超步统一汇合。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Send | 动态派发对象：把 arg 作为独立输入直接投递给 node，一个 Send 生成一个 PUSH 任务 | mini `mini_langgraph.types.Send`；真实 `langgraph.types.Send` |
| 扇出（fan-out） | 条件边返回多个 Send，把列表项拆成并行任务的过程 | mini `graph.py._resolve_branch_output`；真实 `pregel/_algo.prepare_push_task_send` |
| map 任务 | 消费单个 Send 负载、产出一条 mapped 结果的节点 | demo 节点 `map_one` |
| reduce 节点 | 等待所有 map 任务汇合后，对 mapped 通道做去重、排序或聚合的节点 | demo 节点 `reduce_node` |
| operator.add reducer | 列表通道的累加 reducer：新值与旧列表拼接，多任务同超步写入自动折叠 | mini `mini_langgraph.channels`；真实 `langgraph.channels.binop.BinaryOperatorAggregate` |
| PUSH 任务 | 由 Send/Command 推送产生的任务，区别于图边触发的 PULL 任务；任务路径以 PUSH 标识 | mini `_Task(label="pregel_push")`；真实 `pregel._algo.Call`/Send 路径 |
| send-NNN / 哈希任务 id | 每个 Send 任务的唯一标识；mini 为 `send-NNN`，真实为 xxhash/uuid5（按 checkpoint 版本由 task_id_func 生成），快照 normalize | mini `graph.py._new_task`；真实 `pregel._algo.task_id_func` |
| recursion_limit | 递归上限配置，超出仍未收口抛 GraphRecursionError；扇出与循环轮次都消耗步数预算 | mini config `recursion_limit`；真实 `langgraph.config` |

### 三、真实源码逐段讲解

Send 是一个轻量数据载体：`node` 是目标节点名，`arg` 是发给该节点的独立负载，`timeout` 是该推送任务的可选超时策略。docstring 明确了典型用法：map-reduce 里同一节点被并行调用多次，各自带不同状态，结果再聚合回主图状态。

**`site_packages/langgraph/types.py · 第 811–864 行`（真实源码）**

````python
class Send:
    """A message or packet to send to a specific node in the graph.

    The `Send` class is used within a `StateGraph`'s conditional edges to
    dynamically invoke a node with a custom state at the next step.

    Importantly, the sent state can differ from the core graph's state,
    allowing for flexible and dynamic workflow management.

    One such example is a "map-reduce" workflow where your graph invokes
    the same node multiple times in parallel with different states,
    before aggregating the results back into the main graph's state.

    Attributes:
        node (str): The name of the target node to send the message to.
        arg (Any): The state or message to send to the target node.
        timeout (TimeoutPolicy | None): Optional timeout policy for this specific
            pushed task. If omitted, the target node's timeout policy is used.

    !!! example

        ```python
        from typing import Annotated
        from langgraph.types import Send
        from langgraph.graph import END, START
        from langgraph.graph import StateGraph
        import operator

        class OverallState(TypedDict):
            subjects: list[str]
            jokes: Annotated[list[str], operator.add]

        def continue_to_jokes(state: OverallState):
            return [Send("generate_joke", {"subject": s}) for s in state["subjects"]]

        builder = StateGraph(OverallState)
        builder.add_node("generate_joke", lambda state: {"jokes": [f"Joke about {state['subject']}"]})
        builder.add_conditional_edges(START, continue_to_jokes)
        builder.add_edge("generate_joke", END)
        graph = builder.compile()

        # Invoking with two subjects results in a generated joke for each
        graph.invoke({"subjects": ["cats", "dogs"]})
        # {'subjects': ['cats', 'dogs'], 'jokes': ['Joke about cats', 'Joke about dogs']}
        ```
    """

    __slots__ = ("node", "arg", "timeout")

    node: str
    arg: Any
    timeout: TimeoutPolicy | None

    def __init__(
````

`__init__` 把数字或 timedelta 形式的 timeout 规整为 TimeoutPolicy；`__hash__` 由 node、arg、timeout 共同决定，使 Send 可以参与集合去重与缓存键计算。真实 Send 比 mini 多 timeout 字段，其余字段名一致。mini 的 Send 是 dataclass，只有 node、arg 两个字段，没有超时策略。

timeout 字段的作用是为单个推送任务设置独立的执行时限，避免某个慢任务拖住整个扇出批次；未配置时沿用目标节点的超时策略。`__eq__` 与 `__hash__` 基于 node、arg、timeout 三元组，意味着同样负载的两个 Send 在去重和缓存判定上视为相同，这对重试与缓存复用是必要的。构造 Send 时 arg 尽量放可序列化的普通 dict 和标量，避免把不可序列化的句柄、连接对象塞进负载，否则检查点保存与任务恢复都会失败。Send 本身不含状态更新，它只表达「把这个负载投递给这个节点」，状态写入由 map 节点执行后返回。

**`mini_langgraph/types.py · 第 27–37 行`（mini 内核）**

```python
@dataclass
class Send:
    """动态派发：把 ``arg`` 作为输入直接投递给名为 ``node`` 的节点。

    真实侧 ``langgraph/types.py: class Send`` 字段为 node、arg；一个 Send 生成一个
    PregelTask，同一节点可被派发多次（并行 map-reduce 的基础）。
    """

    node: str
    arg: Any

```

输入隔离是 Send 最容易被忽略的契约：arg 不经过主图状态 schema 校验，节点收到的就是这个 dict；对比普通 PULL 任务，节点输入来自快照通道。这意味着 map 节点可以只声明自己需要的负载字段，不必把整个主图状态类型摊开。代价是负载内容绕过了 schema 检查，构造 Send 时要自行保证字段完整。

条件边的返回值要先被解析成「节点名或 Send」列表。mini 的 `_resolve_branch_output` 把单个返回值包成列表，逐项识别：Send 原样保留，节点名经过 path_map 映射或直接使用，END 单独处理，其余类型抛 InvalidUpdateError。

**`mini_langgraph/graph.py · 第 495–515 行`（mini 内核）**

```python
    def _resolve_branch_output(self, key: Any, br: Branch) -> list:
        """把条件边返回值解析成 [str | Send] 列表。"""
        out = key if isinstance(key, (list, tuple)) else [key]
        resolved: list = []
        for item in out:
            if isinstance(item, Send):
                resolved.append(item)
            elif isinstance(item, str):
                if br.path_map is not None:
                    if item not in br.path_map:
                        raise InvalidUpdateError(
                            f"Branch from {br.source!r} returned {item!r}, which is not in path_map {sorted(br.path_map)}."
                        )
                    resolved.append(br.path_map[item])
                else:
                    resolved.append(item)
            elif item == END:
                resolved.append(END)
            else:
                raise InvalidUpdateError(f"Invalid branch return value: {item!r}")
        return resolved
```

path_map 校验在这里生效：路径名不在 path_map 内时抛 InvalidUpdateError，提示来自哪个分支、哪些路径合法。真实侧 BranchSpec 在同样位置完成路径解析，支持 Send 与节点名混合返回；path_map 缺失时返回值必须是已注册节点名。

条件边返回值的合法集合只有三类：Send 对象、已注册节点名（含 END）、以及二者组成的序列。返回 dict、整数、未注册字符串都属于非法更新，引擎在解析阶段拒绝而不是等到任务执行时才暴露。把 Send 写在节点返回值里之所以被禁止，是因为节点结果要先落成状态更新，而扇出决策属于边求值阶段；位置约束保证引擎可以在准备下一超步任务时统一收集所有 Send，而不是在任务执行过程中动态追加派发。mini 与真实在这一约束上口径一致。

真实侧 Send 任务的准备在 `prepare_push_task_send`。它从 pending sends 通道取出对应索引的 Send 包：先校验包类型是 Send，再检查目标节点是否注册在 processes 里，未注册则记 warning 并忽略；随后生成 task_id、构造 checkpoint 命名空间。

**`site_packages/langgraph/pregel/_algo.py · 第 938–1005 行`（真实源码）**

```python
def prepare_push_task_send(
    task_path: tuple[str, tuple],
    # (PUSH, parent task path)
    task_id_checksum: str | None,
    *,
    checkpoint: Checkpoint,
    checkpoint_id_bytes: bytes,
    pending_writes: list[PendingWrite],
    channels: Mapping[str, BaseChannel],
    managed: ManagedValueMapping,
    config: RunnableConfig,
    step: int,
    stop: int,
    for_execution: bool,
    store: BaseStore | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    manager: None | ParentRunManager | AsyncParentRunManager = None,
    cache_policy: CachePolicy | None = None,
    retry_policy: Sequence[RetryPolicy] = (),
    parent_ns: str,
    task_id_func: _TaskIDFn,
    processes: Mapping[str, PregelNode],
) -> PregelTask | PregelExecutableTask | None:
    if len(task_path) == 2:
        # SEND tasks, executed in superstep n+1
        # (PUSH, idx of pending send)
        idx = cast(int, task_path[1])
        if not channels[TASKS].is_available():
            return
        sends: Sequence[Send] = channels[TASKS].get()
        if idx < 0 or idx >= len(sends):
            return
        packet = sends[idx]
        if not isinstance(packet, Send):
            logger.warning(
                f"Ignoring invalid packet type {type(packet)} in pending sends"
            )
            return

        if packet.node not in processes:
            logger.warning(f"Ignoring unknown node name {packet.node} in pending sends")
            return
        # find process
        proc = processes[packet.node]
        proc_node = proc.node
        if proc_node is None:
            return
        # create task id
        triggers = PUSH_TRIGGER
        checkpoint_ns = (
            f"{parent_ns}{NS_SEP}{packet.node}" if parent_ns else packet.node
        )
        task_id = task_id_func(
            checkpoint_id_bytes,
            checkpoint_ns,
            str(step),
            packet.node,
            PUSH,
            str(idx),
        )
    else:
        logger.warning(f"Ignoring invalid PUSH task path {task_path}")
        return
    configurable = config.get(CONF, {})
    task_checkpoint_ns = f"{checkpoint_ns}:{task_id}"
    # we append False to the task path to indicate that a call is not being made
    # so we should return interrupts from this task
    translated_task_path = (*task_path[:3], False)
```

注意几个细节：sends 来自 `channels[TASKS]`，索引越界直接返回；`packet.node not in processes` 时只记 warning，与上一章 Command.goto 宽松忽略的口径一致；checkpoint 命名空间为 `parent_ns:node`，任务 id 纳入 checkpoint、节点、步数、索引等分量，保证重放可复现。任务被注册到对应 process 后，才进入本超步的执行集合。

pending sends 通道里保存的是上一轮求值产生的 Send 列表，索引用于在任务路径上区分各个推送任务；任务 id 与索引绑定，保证同一份 Send 列表在重放时生成相同的任务标识。命名空间按父图命名空间加目标节点拼接，子图任务之间不会串名。校验未注册节点时只记 warning，意味着真实侧对扇出目标同样是宽松策略：工程上仍应在构造 Send 前确认目标节点存在，避免 map 批次静默少跑任务。process 为 None 的任务直接返回，说明该节点在图中没有可执行实体，常见于节点只注册了边而没挂动作。

并发与归并的确定性来自引擎约定：同一超步内多个任务可以并发执行，但结果按任务路径排序后应用到通道；`operator.add` 折叠时追加顺序与归并顺序一致，因此 reduce 拿到的 mapped 列表顺序确定，不依赖任务实际完成的先后。快照里 mapped 是四条原始映射，reduced 是去重排序后的结果——reduce 节点自己负责顺序化，引擎只保证累加不丢、不乱序归并。

确定性的另一面是失败传播：单个 map 任务抛异常时，按错误处理策略决定是回灌错误结果还是中断批次。map 节点内部应尽量把自身失败转成带标记的结果条目，而不是让异常打断整批扇出；需要严格失败的场景再把异常向上抛。updates 流里每个 Send 任务单独产出一条事件，监控时可以按事件里的任务名和负载观察每个子问题的进度；reduce 节点的事件只出现一次，对应汇合后的整体状态。扇出批次越大，越要关注 map 任务的资源占用，同一超步并发越多，内存与下游调用压力越高，必要时需要分批扇出而不是一次铺开。

### 四、动手验证

对应 demo 为 `demos/demo_19_map_reduce.py`，快照为 `outputs/expected/demo_19_map_reduce.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_19
```

快照实测：四路扇出 send_count=4，mini 与真实 mapped、reduced 完全一致（same: True）；空列表边界两侧结果相同。

| 场景 | 实测结果 | 说明 |
| --- | --- | --- |
| 四路扇出 | mapped 为 `线束 铜价->d_harness`、`BOM 电子电器->d_bom`、`供应商报价 良率->d_quote`、`成本预测 锂价->d_pred` | 每个 Send 一条 updates 事件 |
| 汇合归并 | reduced 为字母排序后的四条：`BOM 电子电器->d_bom`、`供应商报价 良率->d_quote`、`成本预测 锂价->d_pred`、`线束 铜价->d_harness` | reduce 内 `sorted(set(...))` 去重排序 |
| 空列表 | send_count=0，mapped=[]，reduced=[] | route 直接返回 `"reduce"`，不产生 map 任务 |
| updates 流 | `map_one` 出现的 chunk 数等于 Send 数（4） | 一个 Send 对应一条 updates |

扇出数量与递归上限：每个超步消耗一步预算，map 任务与 reduce 任务分别在不同超步完成；列表项很多时步数并不随项数线性增长（同一超步并发），但如果图里还叠了反思循环或多轮规划，预算要按「扇出超步 + 汇合超步 + 循环轮次」估算。小实验（不改快照）：把 questions 加到 8 项，观察 send_count 与 mapped 条数；再把 reducer 改成 LastValue 语义，观察同超步多写触发的 InvalidUpdateError；空列表分支可以先注释掉，确认 reduce 拿到空 mapped 时 sorted(set([])) 的结果。

对照表背后还有两条可复用经验：一是 mapped 的原始顺序反映 Send 列表顺序，而 reduced 的顺序由 reduce 节点的排序规则决定，两者不要混为一谈；二是空 items 边界必须在条件边里显式处理，否则 reduce 节点会收到空 mapped 而扇出为空批次，图可能因为没有后继任务而提前结束。真实项目里 map 负载通常是从状态字段派生的列表，派生结果可能为空、可能含重复项，条件边要对空值提前路由，重复项留给 reducer 或 reduce 节点去重。

### 五、自测题与答案

1. 条件边扇出时，Send 的负载如何成为 map 节点的输入？是否经过主图状态 schema 校验？
答：arg 作为该 PUSH 任务的独立输入直接投递，不经过主图状态 schema；map 节点按负载 dict 取字段，字段完整性由构造 Send 的一侧保证。

2. 每个 Send 任务的 id 在 mini 与真实侧分别是什么形式？
答：mini 为 `send-NNN` 形式的序号；真实为 xxhash/uuid5（checkpoint v>1 用 xxhash，否则用 uuid5，由版本对应的 task_id_func 生成）；快照对 id 做 normalize，不判等。

3. mapped 通道为什么必须用 `operator.add` reducer？用 LastValue 会怎样？
答：多个 map 任务同超步写入 mapped，需要累加折叠；LastValue 只允许同超步一次写入，多写会抛 InvalidUpdateError。

4. reduce 节点何时启动？map 任务实际完成先后会不会影响最终结果？
答：reduce 等待本超步所有 map 任务汇合后在下一超步启动；并发完成先后不影响结果，引擎按任务路径排序归并，结果确定性来自归并顺序与 reducer 约定。

5. items 为空时图怎么走？扇出任务数受什么上限约束？
答：route 判定空列表直接返回 `"reduce"`，不产生 Send；任务预算受 recursion_limit 约束，扇出与汇合、循环轮次都消耗步数，超预算抛 GraphRecursionError。

## 第 20 章 反思与自我修正

反思循环让 Agent 对自己刚产出的内容做一轮评审：不通过就回到生成节点重新作答，通过或达到修订上限才收口。LangGraph 里这是「generate → critique → 条件边回 generate」的回边结构，收口条件由状态里的 `passed` 字段和 `max_revisions` 上限共同决定。本章讲两条典型路径（第二轮通过、始终不合格到上限停止）、为什么必须有上限、fail-open 与 fail-closed 的取舍，以及每轮反思带来的模型调用成本。

### 一、本章目标与前置

读完本章应当能够：搭出生成-评审-回炉的条件边回边结构；在状态里维护 `answer`、`passed`、`revisions`、`max_revisions` 四个字段；写出收口条件 `passed or revisions >= max_revisions`；区分「返回最好一版继续交付」与「严格失败拒收」两种出口策略；估算反思轮次对应的模型调用次数。

前置知识：第二篇条件边与超步循环、递归上限 GraphRecursionError；第 17 章 ReAct 消息序列。本章 demo 的评审规则是规则化判定（回答中是否含数字），真实场景替换为一个评审模型节点；结构与收口逻辑完全一致。

反思循环的价值在于让输出经过自检闭环：直接交付的生成结果可能缺数据、缺依据或跑题，评审节点用明确标准检查后再决定是否回炉。评审可以是规则函数（字数、关键词、数字、字段完整度），也可以是另一个模型节点，甚至可以是多维度评审（事实一致性、可执行性、表述清晰度）。工程上要把评审标准固化成状态字段里的结构化结论，而不是只看评审消息的文本，这样条件边可以依据 passed、revisions 这类布尔和计数字段做确定性路由。回边结构是 LangGraph 最典型的循环形态之一，理解它的收口条件与上限保护，其它 Agent 循环基本是同一套机制换标签。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 反思循环 | 生成节点产出草稿，评审节点给结论，不合格回炉重新生成的回边结构 | demo `generator`/`critique`/`after_critique` |
| generate 节点 | 产出当前版本答案，写入 answer 并把 revisions 加一 | demo 节点 `generator` |
| critique 节点 | 评审上一版答案，写 passed 与评审 notes；可以是规则或模型 | demo 节点 `critique` |
| max_revisions | 修订上限：最多回到生成节点的次数；达到后无论是否通过都收口 | 状态字段 `max_revisions` |
| BranchSpec | 条件边的运行期描述：路径函数、目标映射、输入 schema | mini `mini_langgraph.graph.Branch`；真实 `langgraph.graph._branch.BranchSpec` |
| PregelLoop tick | 引擎一次迭代：准备任务、检查步数上限、应用 pending writes、返回是否还有下一轮 | mini `CompiledStateGraph._execute`；真实 `langgraph.pregel._loop.PregelLoop.tick` |
| apply_writes | 把本超步各任务的写入按任务顺序应用到通道，返回被更新的通道集合 | mini 通道 update；真实 `langgraph.pregel._algo.apply_writes` |
| fail-open / fail-closed | 上限到达后交付当前最好版本（open）还是直接报错拒收（closed） | 工程出口策略，两侧均需自行实现 |

### 三、真实源码逐段讲解

条件边在真实侧是一个 BranchSpec。`BranchSpec.run` 把路径函数包装成 RunnableCallable，注册 writer，并把 ends（目标映射）与 writer 产出的通道配对，作为节点退出时求值的路由对象。

**`site_packages/langgraph/graph/_branch.py · 第 122–144 行`（真实源码）**

```python
    def run(
        self,
        writer: _Writer,
        reader: Callable[[RunnableConfig], Any] | None = None,
    ) -> RunnableCallable:
        return ChannelWrite.register_writer(
            RunnableCallable(
                func=self._route,
                afunc=self._aroute,
                writer=writer,
                reader=reader,
                name=None,
                trace=False,
            ),
            list(
                zip_longest(
                    writer([e for e in self.ends.values()], True),
                    [str(la) for la, e in self.ends.items()],
                )
            )
            if self.ends
            else None,
        )
```

也就是说，条件边不是一张静态边表，而是一个可运行的路由单元：图引擎在源节点完成后调用它，拿到目标名序列，再把目标解析成下一任务。mini 的 Branch 只保存 source、path、path_map 三个字段，路由求值在 `_eval_path` 与 `_resolve_branch_output` 内完成；语义一致，实现简化。

路由单元携带 writer 注册信息，意味着边求值过程中产生的写入也能进入统一的通道写入流程；ends 映射把目标别名与实际节点名配对。反思循环里 after_critique 就是这样一个路由单元：它读取 state 里的 passed 与 revisions，返回 `"generator"` 或 END。条件边函数的入参可以是 state，也可以在声明两个参数时额外收到 config，用于读取线程配置；mini 的 `_eval_path` 通过检查签名参数个数决定传 state 还是 state 加 config。把评审结论写进状态而不是让边函数直接调模型，是为了让路由保持可观测：get_state 里能看到每版的评审记录。

引擎主循环的每一步由 `PregelLoop.tick` 驱动。tick 先检查 put_checkpoint 错误，再判断步数是否超过 stop：超限则把状态置为 out_of_steps、补一次 checkpoint 事件并返回 False；之后准备任务、处理上一轮 pending writes、检查 interrupt_before，最后在有任务时返回 True 继续下一轮。

**`site_packages/langgraph/pregel/_loop.py · 第 679–740 行`（真实源码）**

```python
    def tick(self) -> bool:
        """Execute a single iteration of the Pregel loop.

        Returns:
            True if more iterations are needed.
        """
        if self._put_checkpoint_error is not None:
            raise self._put_checkpoint_error

        # check if iteration limit is reached
        if self.step > self.stop:
            self.status = "out_of_steps"
            # stream the checkpoint the last step saved, as a tick that runs would
            self._prepare_tasks_and_emit_checkpoint()
            return False

        self._prepare_tasks_and_emit_checkpoint()

        # if no more tasks, we're done
        if not self.tasks:
            self.status = "done"
            return False

        # if there are pending writes from a previous loop, apply them
        if self._reapplies_pending_writes and self.checkpoint_pending_writes:
            self._reapply_writes_to_succeeded_nodes(self.tasks)
            self._resume_error_handlers_if_applicable()

        # before execution, check if we should interrupt
        if self.interrupt_before and should_interrupt(
            self.checkpoint, self.interrupt_before, self.tasks.values()
        ):
            self.status = "interrupt_before"
            raise GraphInterrupt()

        # stop before running the next tasks if a drain was requested. after
        # the breakpoint check: a resume passes the next step's breakpoints,
        # so draining in front of one would skip it. a subgraph that doesn't
        # save as it goes (checkpointer=False, or durability="exit") finishes
        # and its parent drains instead: a resume reruns the parent's node,
        # which would repeat that subgraph's steps, and those of any subgraph
        # the node called before it
        if (
            self.control is not None
            and self.control.drain_requested
            and not (
                self.is_nested
                and (self.checkpointer is None or self.durability == "exit")
            )
        ):
            self.status = "draining"
            return False

        # produce debug output
        self._emit("tasks", map_debug_tasks, self.tasks.values())

        # print output for any tasks we applied previous writes to
        for task in self.tasks.values():
            if task.writes:
                self.output_writes(task.id, task.writes, cached=True)

        return True
```

这一段就是「循环不收敛」的兜底位置：步数预算由 config 的 recursion_limit 换算成 stop，tick 每轮自增 step；反思循环如果收口条件永远不成立，最终在这里触达上限，状态置为 out_of_steps 而不是无限转下去。mini 的 `_execute` 循环同样在每轮比较步数与 recursion_limit，超限抛 GraphRecursionError，文案与真实一致。

tick 的返回值语义决定主循环是否继续：True 表示本超步有任务可执行，False 表示没有后继任务或已经触达停止状态。状态机里还包含 interrupt_before 检查、drain 排空、pending writes 重放等分支：interrupt_before 命中时抛 GraphInterrupt 挂起；drain 请求时不再启动新任务，等待既有任务结束；上一轮遗留的 pending writes 在本轮重放到已成功的节点。反思循环正常收口时走的是「任务为空返回 False」分支，超限收口走的是「step > stop」分支，两者在 get_state 的 next 与 status 上可以区分。recursion_limit 的默认值有限，构造复杂 Agent 图时应根据循环深度显式配置，而不是依赖默认值兜底。

任务写入应用到通道在 `apply_writes`。它先按任务路径排序，保证写入顺序确定；然后更新 versions_seen、计算下一版本号、消费被读取的通道，再把各任务写入落盘。

**`site_packages/langgraph/pregel/_algo.py · 第 233–290 行`（真实源码）**

```python
def apply_writes(
    checkpoint: Checkpoint,
    channels: Mapping[str, BaseChannel],
    tasks: Iterable[WritesProtocol],
    get_next_version: GetNextVersion | None,
    trigger_to_nodes: Mapping[str, Sequence[str]],
) -> set[str]:
    """Apply writes from a set of tasks (usually the tasks from a Pregel step)
    to the checkpoint and channels, and return managed values writes to be applied
    externally.

    Args:
        checkpoint: The checkpoint to update.
        channels: The channels to update.
        tasks: The tasks to apply writes from.
        get_next_version: Optional function to determine the next version of a channel.
        trigger_to_nodes: Mapping of channel names to the set of nodes that can be triggered by updates to that channel.

    Returns:
        Set of channels that were updated in this step.
    """
    # sort tasks on path, to ensure deterministic order for update application
    tasks = sorted(tasks, key=lambda t: writes_sort_key(task_path_str(t.path)))
    # if no task has triggers this is applying writes from the null task only
    # so we don't do anything other than update the channels written to
    bump_step = any(t.triggers for t in tasks)

    # update seen versions
    for task in tasks:
        checkpoint["versions_seen"].setdefault(task.name, {}).update(
            {
                chan: checkpoint["channel_versions"][chan]
                for chan in task.triggers
                if chan in checkpoint["channel_versions"]
            }
        )

    # Find the highest version of all channels
    if get_next_version is None:
        next_version = None
    else:
        next_version = get_next_version(
            (
                max(checkpoint["channel_versions"].values())
                if checkpoint["channel_versions"]
                else None
            ),
            None,
        )

    # Consume all channels that were read
    for chan in {
        chan
        for task in tasks
        for chan in task.triggers
        if chan not in RESERVED and chan in channels
    }:
        if channels[chan].consume() and next_version is not None:
```

排序是确定性的关键：并发任务的写入若按完成先后应用，结果会随调度抖动；按 path 排序后，同一输入总是得到同一通道状态。`bump_step` 判断本批任务是否带触发器，决定步数是否推进；notes 这类累加字段由 reducer 折叠，passed、revisions 这类标量字段由 LastValue 覆盖更新。mini 侧在 `_advance` 之后把任务结果写入通道，顺序同样按 completed 列表顺序。

通道写入的类型区别直接影响反思状态：`answer`、`passed`、`revisions` 每版都被新值覆盖，用 LastValue 语义即可；`notes` 需要保留每一版评审记录，必须用 `operator.add` 或 add_messages 类 reducer。apply_writes 还会更新 versions_seen，记录各通道被哪些任务读过，配合触发器集合决定下一轮唤醒哪些节点。如果生成节点和评审节点在同一超步并发（本 demo 不是），它们看不到彼此本轮写入；回边结构把两者放在不同超步，评审读到的永远是上一版 answer。版本号机制保证检查点可以判断哪些通道在本步发生了变化，支撑时间旅行与流式 diff。

**`mini_langgraph/graph.py · 第 535–577 行`（mini 内核）**

```python
    def _advance(self, completed: list[_Task], snapshot_after: dict, config: dict) -> list[_Task]:
        """根据本超步完成的节点，计算下一超步任务（普通边、汇合边、条件边、Command.goto）。"""
        completed_names = {t.name for t in completed}
        next_tasks: list[_Task] = []
        emitted_normal: set[str] = set()

        def add_normal(name: str) -> None:
            if name == END or name in emitted_normal:
                return
            emitted_normal.add(name)
            next_tasks.append(self._new_task(name))

        for task in completed:
            node = task.name
            if task in getattr(self, "_goto_tasks", []):
                pass
            if getattr(task, "_has_goto", False):
                for nt in self._targets_from(task._goto):
                    if nt.input is None:
                        if nt.name in emitted_normal:
                            continue
                        emitted_normal.add(nt.name)
                    next_tasks.append(nt)
                continue
            # 普通边 + 汇合边
            for starts, end in self.edges:
                if len(starts) == 1 and starts[0] == node:
                    if end != END:
                        add_normal(end)
                elif len(starts) > 1 and node in starts and all(s in completed_names for s in starts):
                    if end != END:
                        add_normal(end)
            # 条件边
            for br in self.branches.get(node, []):
                raw = self._eval_path(br.path, snapshot_after, config)
                for tgt in self._resolve_branch_output(raw, br):
                    if isinstance(tgt, Send):
                        if tgt.node not in self.nodes:
                            raise InvalidUpdateError(f"Send target {tgt.node!r} not found in graph.")
                        next_tasks.append(self._new_task(tgt.node, tgt.arg, label="pregel_push"))
                    elif tgt != END:
                        add_normal(tgt)
        return next_tasks
```

mini 的 `_advance` 集中处理四种后继：Command.goto、普通单边、汇合多边（所有前驱都完成才触发）、条件边回边。反思循环的回边就落在最后一类：critique 节点完成后求值 after_critique，目标为 generator 或 END。汇合边语义在这里值得注意：如果 reducer 通道由多个前驱写入，任务要等所有前驱完成，避免半个批次的状态被读到。

四类后继在 mini 里的判定顺序值得对照：先看任务是否携带 goto，goto 优先走 `_targets_from`；否则按普通单边和汇合多边匹配静态边；最后遍历该节点挂的条件边求值。同一张图里混用 goto 与条件边时，goto 胜出，静态边被跳过——这一规则在第 18 章多代理里已经出现，反思循环的回边走条件边路径，与它不冲突。`emitted_normal` 集合防止同一节点在一轮 advance 里被重复挂为任务，多条边指向同一后继时只触发一次。理解这个后继解析顺序，有助于排查「图没有按预期回到 generator」的问题：先看 critique 是否返回了正确目标，再看是否有 goto 抢先覆盖了条件边。

### 四、动手验证

对应 demo 为 `demos/demo_20_reflection_loop.py`，快照为 `outputs/expected/demo_20_reflection_loop.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_20
```

快照实测：两条路径在 mini 与真实两侧完全一致（same A、same B 均为 True）。

| 路径 | answer | passed | revisions | notes |
| --- | --- | --- | --- | --- |
| 第 1 版不合格，第 2 版通过 | 铜价涨 10% 时线束涨 4%–6% | True | 2 | 第 1 版含数字=False；第 2 版含数字=True |
| 始终不合格，上限停止 | 报价需要复核 | False | 2 | 第 1 版含数字=False；第 2 版含数字=False |

第二条路径有两个细节：一是答案停在第 2 版而不是脚本 replies 里的第 3 条「结论待补充」——revisions 达到 max_revisions=2 后不再回炉，第三个模型回复根本不会被调用；二是收口时 passed=False，图是正常结束而不是抛错。成本侧：每一轮包含一次生成节点执行和一次评审节点执行；本 demo 的评审是规则函数、不调用模型，两轮实际仅 2 次模型调用，节点执行共 4 次；若评审替换为 LLM 节点，每轮就是 2 次模型调用，两轮共 4 次模型交互。轮次越多，延迟与 token 成本按轮次线性增长，因此 max_revisions 不能只图保险而设得过大。

两条路径的对照还能看出状态字段的语义：revisions 是已经完成的版本计数，生成节点每跑一轮加一；passed 是当前版本的评审结论，只在 critique 节点被写入。第一轮评审失败时，answer 仍是第一版草稿，直到第二轮生成成功覆盖它。评审 notes 按版本顺序累积，可以直接用于复盘是哪一版开始通过、卡在哪类问题。若真实系统需要保留「最好一版」作为 fail-open 出口，应在生成节点里记录当前最优版本与质量分，而不是只覆盖 answer；上限到达时 synthesize 或下游节点读取这个最优字段。

fail-open 与 fail-closed 的取舍：fail-open 在上限到达后交付当前最好一版（可以记录 notes 里质量最高的草稿），适合客服、初稿等容忍瑕疵的场景；fail-closed 在上限到达或评审全拒时抛错、拒收结果，适合成本测算、合规结论等不能拿未达标内容交付的场景。demo 采用的是 fail-open 的变体：正常收口但保留 passed=False 标志，由下游决定是否采纳。小实验（不改快照）：把 max_revisions 改成 3，观察第二条路径是否调用第三条 replies；再把收口条件改成只看 passed，去掉上限，观察步数耗尽后的 GraphRecursionError 表现。

### 五、自测题与答案

1. 反思循环的收口条件是什么？在哪个节点判定？
答：条件为 `passed or revisions >= max_revisions`，在 critique 之后的 after_critique 条件边判定：成立则去 END，否则回到 generator。

2. 为什么反思循环必须设置 max_revisions 上限？没有上限会发生什么？
答：评审结论可能永远不收敛，回边会无限循环；引擎在 recursion_limit 处兜底，抛 GraphRecursionError，说明步数耗尽仍未触达停止条件。

3. 第二条路径收口时 answer 为什么停在第 2 版，而不是脚本里的第 3 条回复？
答：revisions 达到 max_revisions=2 后不再回炉，第三个模型回复不会被调用；状态保留最近一版 answer 与 passed=False。

4. fail-open 与 fail-closed 在上限到达后的出口有何不同？分别适合什么场景？
答：fail-open 交付当前最好一版并标记质量，适合容忍瑕疵的初稿场景；fail-closed 直接抛错拒收，适合成本测算、合规结论等不能交付未达标内容的场景。

5. 一轮反思的模型调用成本由哪几部分组成？轮次如何影响成本？
答：每轮一次生成节点加一次评审节点；评审为规则函数时只消耗生成节点的模型调用，评审为 LLM 时每轮两次模型调用；延迟与 token 成本随轮次线性增长，max_revisions 需要在质量与成本之间权衡。

## 第 21 章 规划与执行

规划-执行（Plan-and-Execute）把「想清楚」和「做出来」分开：planner 先产出一份步骤计划，executor 按游标逐条执行并把结果累加，全部走完后由 synthesize 汇总。它与 ReAct 的区别在于：ReAct 边想边做、每一步都重新推理；Plan-Execute 先有整体计划再分步落实。本章讲计划列表与游标状态、executor→executor 的自循环条件边、空计划与单步完成的边界、计划可观测性，以及与 ReAct 的结构对比。

### 一、本章目标与前置

读完本章应当能够：在状态里维护 `plan`、`cursor`、`results`、`note` 字段；写出 planner 产计划、executor 按游标取步骤并推进游标、after_executor 判定继续执行或汇总的结构；处理计划为空直接汇总的边界；说明计划留在 state 里带来的可观测性收益；对比 Plan-Execute 与 ReAct 的决策时机差异。

前置知识：第二篇状态与条件边、第 19 章 reducer 累加、第 20 章回边循环。注意 mini 的 Send 只能从条件边返回，本章 executor 不使用 Send，游标推进完全靠 Command 语义之外的普通 dict 返回与条件边；计划项是串行执行，不是并行扇出。

Plan-Execute 适合任务可以事前拆解、步骤之间存在先后依赖的场景：先检索资料，再做影响测算，最后汇总成结论。planner 阶段一次性看清整体目标，executor 阶段按清单逐项落实，synthesize 阶段做整体汇总。它与反思循环可以组合：executor 执行某一步前可以插入评审，不合格再回炉，但这一层结构在本章 demo 中不展开。游标 cursor 是串行执行的核心状态：它替代了「把整个计划反复扫一遍」的写法，使每一步只处理当前项，results 累加通道保存已经完成的步骤产出。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| planner | 规划节点：产出 plan 列表并把 cursor 归零，是图的入口节点 | demo 节点 `planner` |
| executor | 执行节点：按 cursor 取当前计划项执行，results 累加，cursor 加一 | demo 节点 `executor` |
| synthesize | 汇总节点：汇总 results 或处理空计划，产出最终 note | demo 节点 `synthesize` |
| cursor | 执行游标：指向当前要做的计划项下标；executor 每步推进 | 状态字段 `cursor` |
| results 累加通道 | 用 `operator.add` 折叠的列表通道，累积各步骤执行结果 | demo 状态字段 `results` |
| 自循环条件边 | executor 出边回到自身：未走完继续 executor，走完去 synthesize | mini `add_conditional_edges`；真实 `BranchSpec` |
| compile | 把 StateGraph 定义编译成可 invoke 的 CompiledStateGraph/Pregel，登记通道、节点、默认策略 | mini `mini_langgraph.graph.StateGraph.compile`；真实 `langgraph.graph.state.StateGraph.compile` |
| 可观测性 | 计划、游标、中间结果都落在状态通道，可通过 get_state / 流式输出观察 | mini `get_state`；真实 `langgraph.pregel.main.Pregel.get_state` |

### 三、真实源码逐段讲解

图的编译把节点、边、通道、默认策略固化下来。真实 `compile` 在构造前先 `validate`，准备输出通道与流式通道，应用节点默认策略（错误处理器、重试、缓存），再构造 Pregel 引擎并返回 CompiledStateGraph。

**`site_packages/langgraph/graph/state.py · 第 1274–1330 行`（真实源码）**

```python
        self.validate(
            interrupt=(
                (interrupt_before if interrupt_before != "*" else []) + interrupt_after
                if interrupt_after != "*"
                else []
            )
        )

        # prepare output channels
        output_channels = (
            ROOT
            if len(self.schemas[self.output_schema]) == 1
            and ROOT in self.schemas[self.output_schema]
            else [
                key
                for key, val in self.schemas[self.output_schema].items()
                if not is_managed_value(val)
            ]
        )
        stream_channels = (
            ROOT
            if len(self.channels) == 1 and ROOT in self.channels
            else [
                key for key, val in self.channels.items() if not is_managed_value(val)
            ]
        )
        # Apply builder defaults to node specs. Per-node values always win.
        # Error-handler routing and cache_policy are only assigned to regular
        # nodes. Retry and timeout defaults also apply to error-handler nodes.
        defaults = self._node_defaults
        default_handler_name: str | None = None
        if defaults.error_handler is not None:
            if _DEFAULT_ERROR_HANDLER_NODE in self.nodes:
                raise ValueError(
                    f"Auto-generated default error handler node "
                    f"`{_DEFAULT_ERROR_HANDLER_NODE}` already exists."
                )
            default_handler_name = _DEFAULT_ERROR_HANDLER_NODE
            self.nodes[default_handler_name] = StateNodeSpec[Any, ContextT](
                coerce_to_runnable(
                    defaults.error_handler,  # type: ignore[arg-type]
                    name=default_handler_name,
                    trace=False,
                ),
                metadata=None,
                input_schema=self.state_schema,
                retry_policy=None,
                cache_policy=None,
                is_error_handler=True,
            )

        # Apply builder defaults to node specs. Per-node values always win.
        for spec in self.nodes.values():
            # error_handler: regular nodes only — handlers must never
            # catch themselves or other handlers.
            if (
                not spec.is_error_handler
```

输出通道选择遵循一个简单规则：输出 schema 只有一个根字段就取 ROOT，否则列出非托管值字段；流式通道同理。默认策略里错误处理器节点会被自动挂载，普通节点在自身未指定 handler 时指向它；重试策略对所有节点生效，缓存策略只作用于普通节点。mini 的 compile 更薄：只校验至少一个节点、普通边目标存在，然后把通道规格、节点、边、branches 打包成 CompiledStateGraph，不提供错误处理器与缓存默认策略。

validate 在真实 compile 之前执行，检查孤立节点、悬空边、不可达的条件目标等图结构问题；编译阶段发现的问题在 invoke 之前暴露，而不是跑到运行期才报错。输出通道决定 invoke 返回 dict 里包含哪些字段，流式通道决定 values/updates 模式默认携带哪些状态；两者都可以从 state schema 推导。Plan-Execute 图在编译后就是一个标准 Runnable，可以 invoke、stream、ainvoke，也可以挂 checkpointer 保存计划执行到一半的状态，后续从 cursor 位置继续。

**`mini_langgraph/graph.py · 第 277–311 行`（mini 内核）**

```python
    def compile(
        self,
        checkpointer: Any = None,
        *,
        store: Any = None,
        interrupt_before: Any = None,
        interrupt_after: Any = None,
        debug: bool = False,
        name: str | None = None,
        cache: Any = None,
        transformers: Any = None,
    ) -> "CompiledStateGraph":
        if not self.nodes:
            raise ValueError("Graph must have at least one node before compile().")
        for starts, end in self.edges:
            for s in starts:
                self._check_key(s)
            self._check_key(end, allow_start=False)
        # 校验：普通边 + 条件边的目标必须存在
        return CompiledStateGraph(
            state_schema=self.state_schema,
            context_schema=self.context_schema,
            input_schema=self.input_schema,
            output_schema=self.output_schema,
            channel_specs=dict(self.channel_specs),
            nodes=dict(self.nodes),
            edges=list(self.edges),
            branches={k: list(v) for k, v in self.branches.items()},
            checkpointer=checkpointer,
            store=store,
            interrupt_before=set(_as_name_set(interrupt_before)),
            interrupt_after=set(_as_name_set(interrupt_after)),
            debug=debug,
            name=name or "LangGraph",
        )
```

mini compile 签名包含 checkpointer、store、interrupt_before/after、debug、name、cache、transformers 等参数位，但实现里只真正消费 checkpointer、store、interrupt、debug、name；其余参数位是为了与真实调用形态对齐。这种「参数位对齐、实现精简」的写法让 demo 代码可以原样移植到真实侧，不会出现真实侧支持的关键字在 mini 侧直接 TypeError。

编译产物在 mini 侧保存节点字典、边列表、条件边字典和通道规格；invoke 时按这些定义驱动超步循环。真实 compile 还会把节点 spec 的默认策略、错误处理器、缓存键等一并固化到 Pregel 构造参数里，编译期完成的信息越多，运行期每步要做的判断越少。读者在两套实现之间对照时，重点看图定义（节点、边、条件边、schema）是否一致，参数位差异不影响图的行为语义。

执行过程中需要跨节点传递状态时，Command 是最明确的载体。真实 Command 的 update 与 goto 同时生效：update 规整成通道写入，goto 落成下一任务；本章 executor 没有用 goto，而是靠普通 dict 返回更新游标、由条件边决定去向。

**`site_packages/langgraph/types.py · 第 906–955 行`（真实源码）**

```python
class Command(Generic[N], ToolOutputMixin):
    """One or more commands to update the graph's state and send messages to nodes.

    Args:
        graph: Graph to send the command to. Supported values are:

            - `None`: the current graph
            - `Command.PARENT`: closest parent graph
        update: Update to apply to the graph's state.
        resume: Value to resume execution with. To be used together with [`interrupt()`][langgraph.types.interrupt].
            Can be one of the following:

            - Mapping of interrupt ids to resume values
            - A single value with which to resume the next interrupt
        goto: Can be one of the following:

            - Name of the node to navigate to next (any node that belongs to the specified `graph`)
            - Sequence of node names to navigate to next
            - `Send` object (to execute a node with the input provided)
            - Sequence of `Send` objects
    """

    graph: str | None = None
    update: Any | None = None
    resume: dict[str, Any] | Any | None = None
    goto: Send | Sequence[Send | N] | N = ()

    def __repr__(self) -> str:
        # get all non-None values
        contents = ", ".join(
            f"{key}={value!r}" for key, value in asdict(self).items() if value
        )
        return f"Command({contents})"

    def _update_as_tuples(self) -> Sequence[tuple[str, Any]]:
        if isinstance(self.update, dict):
            return list(self.update.items())
        elif isinstance(self.update, (list, tuple)) and all(
            isinstance(t, tuple) and len(t) == 2 and isinstance(t[0], str)
            for t in self.update
        ):
            return self.update
        elif keys := get_cached_annotated_keys(type(self.update)):
            return get_update_as_tuples(self.update, keys)
        elif self.update is not None:
            return [(ROOT, self.update)]
        else:
            return []

    PARENT: ClassVar[Literal["__parent__"]] = "__parent__"
```

对比上一章多代理：Supervisor 需要主动指定下一个 worker，用 Command.goto 最直接；Plan-Execute 的 executor 目标是确定的——要么继续自己，要么去 synthesize，用条件边返回节点名即可。两种调度方式的选择标准始终是：下一目标是否依赖节点内的动态判断、是否需要绕过图上的静态边。

Command 在本章场景也可以使用：executor 完成一步后返回 `Command(goto="executor", update={...})` 也能实现自循环，与条件边写法等价。选择条件边的好处是路由规则集中在图定义上，get_graph 可视化里能看到 executor 的两条出边；选择 Command 的好处是节点自包含，不需要在图层再挂一条条件边。两种写法在引擎层都会被规整成同一组后继任务，差异主要在可读性与可观测性。replanning 场景下，executor 可以用 Command(goto="planner") 把控制权交回规划节点，更新 plan 后重新对齐 cursor。

引擎循环在真实侧由 PregelLoop.tick 推进：每轮准备任务、检查步数上限、应用 pending writes，有任务则返回 True 继续。Plan-Execute 的 executor 自循环每走一步消耗一个超步，游标到达计划长度即收口，不需要把循环轮次写死在边里。

**`site_packages/langgraph/pregel/_loop.py · 第 679–740 行`（真实源码）**

```python
    def tick(self) -> bool:
        """Execute a single iteration of the Pregel loop.

        Returns:
            True if more iterations are needed.
        """
        if self._put_checkpoint_error is not None:
            raise self._put_checkpoint_error

        # check if iteration limit is reached
        if self.step > self.stop:
            self.status = "out_of_steps"
            # stream the checkpoint the last step saved, as a tick that runs would
            self._prepare_tasks_and_emit_checkpoint()
            return False

        self._prepare_tasks_and_emit_checkpoint()

        # if no more tasks, we're done
        if not self.tasks:
            self.status = "done"
            return False

        # if there are pending writes from a previous loop, apply them
        if self._reapplies_pending_writes and self.checkpoint_pending_writes:
            self._reapply_writes_to_succeeded_nodes(self.tasks)
            self._resume_error_handlers_if_applicable()

        # before execution, check if we should interrupt
        if self.interrupt_before and should_interrupt(
            self.checkpoint, self.interrupt_before, self.tasks.values()
        ):
            self.status = "interrupt_before"
            raise GraphInterrupt()

        # stop before running the next tasks if a drain was requested. after
        # the breakpoint check: a resume passes the next step's breakpoints,
        # so draining in front of one would skip it. a subgraph that doesn't
        # save as it goes (checkpointer=False, or durability="exit") finishes
        # and its parent drains instead: a resume reruns the parent's node,
        # which would repeat that subgraph's steps, and those of any subgraph
        # the node called before it
        if (
            self.control is not None
            and self.control.drain_requested
            and not (
                self.is_nested
                and (self.checkpointer is None or self.durability == "exit")
            )
        ):
            self.status = "draining"
            return False

        # produce debug output
        self._emit("tasks", map_debug_tasks, self.tasks.values())

        # print output for any tasks we applied previous writes to
        for task in self.tasks.values():
            if task.writes:
                self.output_writes(task.id, task.writes, cached=True)

        return True
```

这里的步数预算与反思循环同构：计划很长时，步数至少为「规划一步 + 执行 N 步 + 汇总一步」；如果执行过程中还叠了反思或子任务，预算要按嵌套深度叠加。tick 里 `self.step > self.stop` 的判定是兜底，正常收口由 after_executor 条件边在 cursor 达到 len(plan) 时触发。

executor 自循环每跑一步是一个独立超步：执行节点读取当前 plan[cursor]，写入一条 result 并把 cursor 加一，条件边再决定后继。与单步内 while 循环相比，这种结构把每一步都暴露成可观察、可中断、可检查点的边界；计划执行到一半挂起后恢复，从 cursor 继续而不是从头重跑。步数预算要覆盖最长的计划长度，规划阶段本身也消耗一步；计划被 replanning 更新加长时，新长度也要在预算之内，否则在执行后期触发 GraphRecursionError。

Plan-Execute 与 ReAct 的结构对比：ReAct 的 agent 节点每次都带着完整历史重新推理，工具调用由模型当场决定，计划隐式藏在消息序列里；Plan-Execute 的计划是显式状态字段，执行阶段不重新规划（除非另加 replanning 回边），步骤与结果都可枚举。代价是 planner 一旦误判，后续步骤会沿错误计划执行，需要在执行中插入校验节点或允许 executor 回到 planner 重规划。

两者的适用边界可以按目标可预测性判断：任务路径稳定、步骤可枚举，Plan-Execute 更容易做评测和成本预估；目标开放、工具调用需要临场判断，ReAct 的边想边做更贴合。实际系统常取折中：planner 出粗计划，执行中允许局部调整，关键节点插入评审，收口由 synthesize 汇总。Plan-Execute 的显式计划也便于给用户展示「接下来要做什么」，而 ReAct 的消息历史需要解析才能还原决策过程。选择架构时不要把 Plan-Execute 当成 ReAct 的替代品，而是按任务的拆解程度和可观测性要求选择。

### 四、动手验证

对应 demo 为 `demos/demo_21_plan_execute.py`，快照为 `outputs/expected/demo_21_plan_execute.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_21
```

快照实测：正常路径与空计划边界在 mini 与真实两侧完全一致（same normal、same empty 均为 True）。

| 场景 | plan | cursor | results | note |
| --- | --- | --- | --- | --- |
| 三步计划正常执行 | 检索线束铜价条款 / 计算 10% 涨价的影响 / 汇总结论 | 3 | step 1、step 2、step 3 三条结果 | 三条结果以「；」连接 |
| 计划为空 | [] | 0 | [] | 计划为空，无需执行 |

边界路径：after_planner 判定 plan 为空时直接路由到 synthesize，executor 一次都不执行；after_executor 在 `cursor < len(plan)` 为真时回 executor，否则去 synthesize。可观测性方面，plan、cursor、results 全部在状态通道里，中途用 get_state 可以看到当前计划是什么、执行到第几步、已累积哪些结果；流式 updates 事件里也能逐步看到 results 增长。这比把推理过程只留在模型消息里更容易做评测与回放。

三条结果以「；」连接是 synthesize 节点的拼装规则，results 通道本身保持逐条累加；空计划分支不写 results，note 走固定文案。正常路径下 cursor 最终等于 plan 长度，results 条数同样等于计划长度，可以作为一致性断言：游标和结果数不匹配说明某一步漏写了 result。若计划包含并行子任务，再在 executor 内部接第 19 章的 Send 扇出；本章串行游标模型不负责并发。

小实验（不改快照）：在 executor 之后加一个回到 planner 的 replanning 边，观察计划被中途更新时游标如何对齐；把计划改成 5 步，确认 cursor 与 results 条数一致；空计划路径下给 synthesize 补一条 results 非空的断言，验证空分支没有误写。

工程上还要注意计划与状态的对应：plan 是 planner 一次性写入的列表，executor 只读不改；如果某一步执行失败，需要重试或换路径，应通过结果条目和评审状态体现，而不是在 executor 里直接删改 plan。results 累加通道保证历史步骤产出不丢失，synthesize 汇总时可以选择拼接全部结果，也可以按步骤类型筛选；汇总方式属于终端节点的职责，不影响执行循环本身。

### 五、自测题与答案

1. Plan-Execute 状态里 plan、cursor、results 各自承担什么职责？
答：plan 是 planner 产出的步骤列表；cursor 是当前执行下标，executor 每步加一；results 是累加通道，保存各步骤执行结果。

2. executor 的自循环条件边如何判定继续还是汇总？
答：after_executor 在 `cursor < len(plan)` 为真时返回 executor 继续自循环，否则返回 synthesize；游标到达计划长度即收口。

3. 计划为空时图怎么走？
答：after_planner 判定 plan 为空直接路由到 synthesize，executor 不执行，synthesize 产出「计划为空，无需执行」的 note，cursor 与 results 保持空。

4. Plan-Execute 与 ReAct 在决策时机上的核心区别是什么？
答：ReAct 边想边做，每步带着历史重新推理，计划隐式藏在消息里；Plan-Execute 先由 planner 产出显式计划，执行阶段按游标分步落实，计划与中间结果都在状态中可枚举。

5. 计划留在状态通道带来什么可观测性收益？有什么风险？
答：中途可通过 get_state 或流式事件看到计划、游标、已累积结果，便于评测、回放与排障；风险是 planner 误判会沿错误计划执行，需要校验节点或 replanning 回边兜底。

# 第五篇 工程化

前四篇解决了“图怎么跑起来”：状态通道、边与条件、Command/Send、中断恢复、记忆与流式。本篇把视角从单图执行抬到工程交付层面：外部组件怎么接、配置与递归上限怎么控、可观测信号怎么取、评测与回归怎么落地、对外有哪几种接口形态、性能与成本怎么算账。六章全部沿用离线可跑的 mini 内核与真实 langgraph 1.3.6 双轨对照，所有数字与异常文案以工程内快照为准。

## 第 22 章 外部组件接入

Agent 图里的节点很少只做纯内存计算，多数要回连报价接口、数据库、检索服务或内部工具。工程化的第一步不是“把外部调用塞进节点函数”，而是划清边界：外部函数以什么形状被包装、异常怎么回灌成可观测的消息、瞬时失败要不要重试、跨线程数据走哪条通道，以及节点返回值违反契约时引擎报什么错。本章围绕离线模拟的成本工程场景，把这些边界逐一落到字段级契约上。

### 一、本章目标与前置

本章目标有四点：第一，理解 `ToolNode` 如何把普通外部函数包装成图节点，节点从最后一条 `AIMessage` 的 `tool_calls` 取出调用名与参数，执行后把结果写回 `ToolMessage`；第二，掌握 `RetryPolicy` 的字段语义，尤其是 `max_attempts` 是否含首次调用、`retry_on` 按异常类型或判定函数匹配、超过上限后抛出原始异常、不匹配 `retry_on` 的异常不进入重试；第三，学会通过节点第二形参 `runtime` 上的 `store`（或 `get_store()`）读写长期记忆，理解命名空间与键的层级；第四，识别节点返回非法类型时引擎抛出的 `InvalidUpdateError` 文案与触发条件。

前置知识：已完成第二篇的节点、边、状态通道与 reducer 学习，已在第 17 章看过 `ToolNode` 的基本调用，已在第 9 章用过 `InMemoryStore`。本章的外部系统全部离线模拟，不发起真实 HTTP 或数据库连接；重试、超时、幂等这类工程约束在源码片段与自测题中对照讲解。需要特别记住：节点函数是图执行的最小边界，外部调用的副作用、超时、重试放大都收敛在这个边界内处理，不要把异常吞成空字典。

工程上有三条边界原则需要先立住：第一，节点内不吞异常，外部依赖失败要么进入重试策略按策略重跑，要么回灌成错误消息交模型下一轮决策，不能静默返回空字典；第二，跨轮次、跨线程的长期数据走 `store`，节点之间当轮临时传递的数据走状态通道，两条通道不要混用；第三，对外部写操作的调用必须先确认幂等性，否则重试会把副作用放大成重复下单、重复写库。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 外部系统调用 | 节点函数内部对工具函数、HTTP 接口、数据库或检索服务的离线调用，副作用与失败路径都在节点边界内收敛 | mini_langgraph/prebuilt.py ↔ langgraph/prebuilt/tool_node.py |
| ToolNode | 预置工具执行节点：读最后一条 `AIMessage` 的 `tool_calls`，逐个执行工具，把成功结果或错误回写为 `ToolMessage` | mini_langgraph/prebuilt.py ↔ langgraph/prebuilt/tool_node.py |
| RetryPolicy | 节点重试策略：限定最大尝试次数、可重试异常集合、退避间隔与抖动；瞬时失败按策略重跑，超上限抛原异常 | mini_langgraph/types.py ↔ langgraph/types.py |
| Runtime.store | 节点第二形参 `runtime` 上挂载的长期存储句柄；节点内不经状态通道即可读写跨线程记忆 | mini_langgraph/config.py（Runtime） ↔ langgraph/runtime.py、langgraph/store/base/__init__.py |
| BaseStore.get | 按层级命名空间加键读取一条记忆；命中返回 `Item`，未命中返回 `None`，并校验命名空间标签合法 | mini_langgraph/store.py ↔ langgraph/store/base/__init__.py |
| InvalidUpdateError | 节点返回值不是字典、或并发写同一个单写通道时抛出的非法更新异常，两侧文案一致 | mini_langgraph/errors.py ↔ langgraph/errors.py |
| 幂等 | 同一外部操作重复调用不产生重复副作用；重试与并发场景下外部接口必须先确认幂等性，否则重试会放大副作用 | 工程概念，无对应模块 |

### 三、真实源码逐段讲解

先看真实侧重试策略的数据契约。`RetryPolicy` 是一个 `NamedTuple`，六个字段全部带默认值，节点不配置策略时用默认行为。

**`site_packages/langgraph/types.py · 第 497–516 行`（真实源码）**

```python
class RetryPolicy(NamedTuple):
    """Configuration for retrying nodes.

    !!! version-added "Added in version 0.2.24"
    """

    initial_interval: float = 0.5
    """Amount of time that must elapse before the first retry occurs. In seconds."""
    backoff_factor: float = 2.0
    """Multiplier by which the interval increases after each retry."""
    max_interval: float = 128.0
    """Maximum amount of time that may elapse between retries. In seconds."""
    max_attempts: int = 3
    """Maximum number of attempts to make before giving up, including the first."""
    jitter: bool = True
    """Whether to add random jitter to the interval between retries."""
    retry_on: (
        type[Exception] | Sequence[type[Exception]] | Callable[[Exception], bool]
    ) = default_retry_on
    """List of exception classes that should trigger a retry, or a callable that returns `True` for exceptions that should trigger a retry."""
```

这段定义里，`initial_interval` 是首次重试前的等待秒数，默认 0.5；`backoff_factor` 是每次重试间隔的倍增系数，默认 2.0；`max_interval` 是间隔上限，默认 128.0 秒；`max_attempts` 是**含首次在内**的最大尝试次数，默认 3；`jitter` 表示是否给间隔加随机抖动，默认 `True`；`retry_on` 既可以是异常类或异常类序列，也可以是一个接收异常返回布尔值的判定函数，默认值 `default_retry_on` 覆盖一组可重试的运行时异常。失败路径有两条：一是尝试次数达到 `max_attempts` 仍未成功，引擎把最后一次原始异常向上抛，不会包装成新异常；二是抛出的异常类型不在 `retry_on` 集合内、判定函数返回 `False`，则该异常不进入重试循环，直接向上抛出。demo 里用 `max_attempts=3, retry_on=RuntimeError` 配置，首次 `RuntimeError` 被重试，第二次成功，因此实际只跑了 2 次而不是 3 次。

退避间隔的算法是：第 n 次重试前等待 `initial_interval × backoff_factor^(n-1)`，再被 `max_interval` 截断；`jitter=True` 时在计算出的间隔内加随机抖动，避免多个任务同时重试形成雪崩。`retry_on` 传判定函数时，函数拿到异常实例自行判断是否可重试，可用来区分“瞬时超时可重试”与“参数错误不可重试”。工程上必须警惕重试放大：对非幂等的写接口，重试会重复产生副作用，工具层应先用业务键去重，或只对读操作开启自动重试；`GraphInterrupt`、`KeyboardInterrupt` 这类控制流异常不参与重试。

再看工具执行节点的单调用路径。真实侧 `ToolNode` 把每次工具调用包装成 `ToolCallRequest`，再由 `_run_one` 决定直接执行还是走拦截器包装。

**`site_packages/langgraph/prebuilt/tool_node.py · 第 1065–1122 行`（真实源码）**

```python
    def _run_one(
        self,
        call: ToolCall,
        input_type: Literal["list", "dict", "tool_calls"],
        tool_runtime: ToolRuntime,
    ) -> ToolMessage | Command | list[Command | ToolMessage]:
        """Execute single tool call with wrap_tool_call wrapper if configured.

        Args:
            call: Tool call dict.
            input_type: Input format.
            tool_runtime: Tool runtime.

        Returns:
            ToolMessage or Command.
        """
        # Validation is deferred to _execute_tool_sync to allow interceptors
        # to short-circuit requests for unregistered tools
        tool = self.tools_by_name.get(call["name"])

        # Create the tool request with state and runtime
        tool_request = ToolCallRequest(
            tool_call=call,
            tool=tool,
            state=tool_runtime.state,
            runtime=tool_runtime,
        )

        config = tool_runtime.config

        if self._wrap_tool_call is None:
            # No wrapper - execute directly
            return self._execute_tool_sync(tool_request, input_type, config)

        # Define execute callable that can be called multiple times
        def execute(req: ToolCallRequest) -> ToolMessage | Command:
            """Execute tool with given request. Can be called multiple times."""
            return self._execute_tool_sync(req, input_type, config)

        # Call wrapper with request and execute callable
        try:
            return self._wrap_tool_call(tool_request, execute)
        except GraphBubbleUp:
            # Interrupts always propagate, as they do without a wrapper.
            raise
        except Exception as e:
            # Wrapper threw an exception. The model can't fix a resume value that
            # doesn't match an interrupt's `response_schema`, so it's never handled.
            if not self._handle_tool_errors or is_invalid_resume(e):
                raise
            # Convert to error message
            content = _handle_tool_error(e, flag=self._handle_tool_errors)
            return ToolMessage(
                content=content,
                name=tool_request.tool_call["name"],
                tool_call_id=tool_request.tool_call["id"],
                status="error",
            )
```

这段先从 `tools_by_name` 按调用名取工具对象；取不到工具时不在此处分发错误，而是推迟到 `_execute_tool_sync` 里做校验，这样拦截器有机会短路未注册工具的请求。拿到工具后构造携带 `state` 与 `runtime` 的 `ToolCallRequest`；若没有配置 `_wrap_tool_call`，直接调用 `_execute_tool_sync`；否则把执行封装成可重复调用的 `execute` 闭包交给包装器。异常分支要注意：`GraphBubbleUp`（中断类）始终向上透传，不走错误回灌；其余异常在 `_handle_tool_errors` 关闭或属于无效恢复值时原样抛出，否则转成一条 `status="error"` 的 `ToolMessage`，内容由 `_handle_tool_error` 生成。这就是“外部异常回灌为错误消息”的落点：模型下一轮能看到这条错误消息并决定重试或换工具，而不是整图崩溃。

参数注入发生在执行前：`_inject_tool_args` 把状态、store、runtime 按工具签名里的 `InjectedState`、`InjectedStore` 等标记注入，工具函数无需从状态字典自行取参。未注册工具的错误消息由 `_validate_tool_call` 生成，文案里带可用工具清单，便于模型纠错。`handle_tool_errors` 既可传布尔也可传处理函数；回灌的错误消息 `status` 字段固定为 `error`，与成功消息的 `success` 区分，条件边与下游节点可按状态字段分流。

第三个片段是长期存储的读取入口。

**`site_packages/langgraph/store/base/__init__.py · 第 756–782 行`（真实源码）**

```python
    def get(
        self,
        namespace: tuple[str, ...],
        key: str,
        *,
        refresh_ttl: bool | None = None,
    ) -> Item | None:
        """Retrieve a single item.

        Args:
            namespace: Hierarchical path for the item.
            key: Unique identifier within the namespace.
            refresh_ttl: Whether to refresh TTLs for the returned item.
                If `None`, uses the store's default `refresh_ttl` setting.
                If no TTL is specified, this argument is ignored.

        Returns:
            The retrieved item or `None` if not found.

        Raises:
            InvalidNamespaceError: If a namespace label is empty, is not a string,
                or contains a period (`.`).
        """
        _validate_namespace_labels(namespace)
        return self.batch(
            [GetOp(namespace, str(key), _ensure_refresh(self.ttl_config, refresh_ttl))]
        )[0]
```

`BaseStore.get` 先校验命名空间标签：标签为空、不是字符串或含点号都会抛 `InvalidNamespaceError`；校验通过后构造 `GetOp` 交给 `batch` 批量执行，返回结果列表的第一项。未命中时返回 `None`，节点代码必须显式判断空值，不能直接对返回结果取字段。`refresh_ttl` 参数控制是否刷新条目 TTL，传 `None` 时用存储默认配置；没有配置 TTL 时该参数被忽略。

命名空间是层级元组，例如 `("cost", "bu")`，key 是命名空间内的字符串；返回的 `Item` 携带 `value`、`key`、`namespace`、`created_at`、`updated_at`，带索引时还有 `score`。`put` 写入时深拷贝 value，避免节点后续修改外部引用污染已存记忆。跨线程记忆不走状态通道：多轮对话若把记忆塞进业务 state，会随检查点一起序列化并暴露给下游节点；store 按命名空间隔离，更适合放长期偏好、历史结论这类数据。mini 侧拒绝非 dict value（抛 `TypeError: Store value must be a dict.`），真实侧接受任意可序列化值。

mini 内核把这套契约压缩成两个文件对照。先看 `ToolNode.invoke` 的执行与错误回灌路径。

**`mini_langgraph/prebuilt.py · 第 31–64 行`（mini 内核）**

```python
    def invoke(self, state: dict) -> dict:
        messages = state.get(self.messages_key, [])
        if not messages:
            raise ValueError("ToolNode requires at least one message in state['messages'].")
        last = messages[-1]
        tool_calls = getattr(last, "tool_calls", None)
        if not tool_calls:
            raise ValueError(
                "ToolNode only accepts a message with tool_calls as the last message; got "
                f"{type(last).__name__} without tool_calls."
            )
        out: list[ToolMessage] = []
        for call in tool_calls:
            name = call.get("name")
            args = call.get("args") or {}
            call_id = call.get("id") or ""
            t = self.tools.get(name)
            if t is None:
                msg = f"Error: Tool '{name}' not found. Available tools: {sorted(self.tools)}"
                if not self.handle_tool_errors:
                    raise KeyError(msg)
                out.append(ToolMessage(content=msg, tool_call_id=call_id, name=str(name), status="error"))
                continue
            try:
                result = t.invoke(args)
                if inspect.isawaitable(result):  # pragma: no cover - 离线同步场景
                    raise TypeError("mini ToolNode does not support async tools.")
                out.append(ToolMessage(content=str(result), tool_call_id=call_id, name=name, status="success"))
            except Exception as exc:  # noqa: BLE001
                if not self.handle_tool_errors:
                    raise
                out.append(ToolMessage(content=f"Error: {type(exc).__name__}: {exc}", tool_call_id=call_id,
                                       name=str(name), status="error"))
        return {self.messages_key: out}
```

mini 版从状态的 `messages` 键取最后一条消息，没有 `tool_calls` 直接抛 `ValueError`；逐个调用时先按名查工具，查不到就生成 `Error: Tool 'x' not found. Available tools: [...]` 文案，`handle_tool_errors=False` 时抛 `KeyError`，否则追加一条 `status="error"` 的 `ToolMessage`；工具本体抛异常时同理，关闭错误处理才原样重抛。与真实侧的差异是：mini 不支持异步工具、不做注入参数拦截、不区分 `GraphBubbleUp` 透传，但“错误回灌成 ToolMessage”的主干路径一致。

mini 的重试策略只保留两个核心字段，退避与抖动在引擎层未实现。

**`mini_langgraph/types.py · 第 76–81 行`（mini 内核）**

```python
@dataclass
class RetryPolicy:
    """最小重试策略（真实侧字段更多：retry_on、max_attempts、initial_interval、backoff_factor…）。"""

    max_attempts: int = 3
    retry_on: Any = Exception
```

`max_attempts` 默认 3，`retry_on` 默认 `Exception`。引擎在 `_run_task` 里按 `attempt` 循环：异常属于 `retry_on` 且还没到上限就 `continue` 进入下一次尝试，否则 `raise` 原异常；`GraphInterrupt` 单独捕获，不参与重试。这与真实侧“超上限抛原异常、不匹配不重试”的语义一致，只是少了退避间隔字段。

### 四、动手验证

对应 demo 为 `demos/demo_22_external_nodes.py`，快照为 `outputs/expected/demo_22_external_nodes.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_22
```

快照实测结果如下，数字与文案逐字取自快照：

| 场景 | mini 实测 | 真实 1.3.6 实测 | 对照 |
| --- | --- | --- | --- |
| ToolNode 包装外部报价函数 | `['供应商 A 厂 报价 12.50 元/米（离线模拟）']` | 同左 | 工具名与参数回写一致 |
| 重试策略：首次 `RuntimeError`，第二次成功 | `{'attempts': 2, 'out': '外部报价已获取', 'calls': 2}` | 同左 | `same retry: True` |
| `runtime.store` 读写记忆 | `{'scope': '线束'}` | 同左 | `same store: True` |
| 节点返回 list 而非 dict | `InvalidUpdateError: Expected dict, got ['not', 'a', 'dict']` | 同左 | 两侧文案一致 |

Store 路径上，节点签名是 `def write_node(state: dict, runtime) -> dict`，通过 `runtime.store.put(("cost", "bu"), "last", {...})` 写入，读取节点用 `runtime.store.get(("cost", "bu"), "last")`，未命中时返回 `None`，节点内用 `item.value["scope"] if item else "空"` 兜底。编译时必须传入 `store=store`，否则 `runtime.store` 为空。

失败路径补充：外部函数本身不抛错但返回类型错误时，引擎在归并阶段抛 `InvalidUpdateError: Expected dict, got [...]`；图上不存在的工具名由 ToolNode 回灌错误消息而不是崩图；重试只对 `retry_on` 命中的异常生效，`KeyboardInterrupt`、`GraphInterrupt` 这类控制流异常不参与重试。

超时与重试的边界：`TimeoutPolicy` 提供 `run_timeout` 硬墙上限与 `idle_timeout` 空闲上限，配合 `RetryPolicy` 区分“慢但活着”与“彻底卡死”；同步 CPU 密集任务阻塞 GIL 时，协作式取消要等事件循环释放后才能触发。外部 HTTP、DB 调用应在节点内自带超时与熔断，不要让节点无限挂起把整图拖到递归上限；写操作重试前先查是否已生效，用业务键做幂等去重，重试只重放可安全重复的读路径。

可做的小实验（不改快照）：把策略改成 `max_attempts=2, retry_on=ValueError`，让被调函数第一次抛 `ValueError`、第二次成功，观察 `calls` 是否为 2；再改成第一次抛 `TypeError`，观察是否第一次就把原异常抛出、`calls` 停在 1。

### 五、自测题与答案

1. `RetryPolicy` 的 `max_attempts` 是否包含首次调用？demo 中首次失败、第二次成功时，节点实际被执行了几次？
答：包含首次调用。demo 配置 `max_attempts=3`，首次 `RuntimeError` 后第二次成功，实际执行 2 次，快照 `calls: 2`、`attempts: 2`。

2. `retry_on` 可以接受哪几种取值？抛出不匹配 `retry_on` 的异常时引擎如何处理？
答：可接受异常类、异常类序列，或一个接收异常返回布尔值的判定函数。不匹配的异常不进入重试，直接把原始异常向上抛出；达到 `max_attempts` 上限时同样抛最后一次原始异常，不做包装。

3. `ToolNode` 在工具抛异常时默认如何处理？关闭 `handle_tool_errors` 后行为有何变化？
答：默认 `handle_tool_errors=True`，异常被转成一条 `status="error"` 的 `ToolMessage` 回写到状态消息流，模型下一轮可见；关闭后异常原样向上抛出，整图失败。

4. 节点内通过哪条路径读写长期记忆？编译图时缺什么会导致该句柄为空？
答：节点第二形参 `runtime` 上的 `store`（或 `get_store()`），用 `put(namespace, key, value)` 写、`get(namespace, key)` 读。编译时必须传 `store=store`，否则 `runtime.store` 为空。

5. 节点返回 `["not", "a", "dict"]` 时引擎抛什么异常？文案是什么？
答：抛 `InvalidUpdateError: Expected dict, got ['not', 'a', 'dict']`，mini 与真实 1.3.6 文案一致；节点返回值必须是字典（或 `Command`），列表、裸字符串都会触发该错误。

## 第 23 章 配置与递归控制

图跑起来之后，工程上最常调的两个旋钮是“配置”和“递归上限”：业务租户、环境标识这类参数走 `configurable`，引擎行为类参数（如 `recursion_limit`）走顶层 config；而循环图若没有条件收口，超步耗尽就会被引擎强制打断。本章讲清 config 的两层结构、`recursion_limit` 计数的是超步而非节点调用、条件边如何用计数器收口，以及 `context` 与 `config` 的分工。

### 一、本章目标与前置

本章目标：第一，说清 `RunnableConfig` 的结构——`configurable` 子字典放业务键（如 `tenant`），顶层放 `recursion_limit` 这类引擎参数；第二，理解 `recursion_limit` 按超步计数，达到上限即抛 `GraphRecursionError`，文案与提升方式固定；第三，掌握用计数器加条件边在第 3 步走 `END` 的收口方式，以及它与 `limit=10` 的关系；第四，区分 `context_schema` 声明的静态 `context` 与 `configurable` 注入的运行参数，知道节点内分别怎么读。

前置：已学条件边与循环图（第 2、20 章）、检查点与 `thread_id`（第 6 章）。本章的图都是两节点往返结构：`START → node_a →(条件边)→ node_b → node_a`。注意 `recursion_limit` 是最后一道防线，不是业务控制流；能靠条件边收口的循环不要依赖把上限调大。

配置在工程上分为两层，混用是常见错误：`configurable` 放每次请求都可能变的业务键（租户、用户、会话标识、渠道），随 invoke 传入；顶层 config 放引擎行为参数（`recursion_limit`、流式模式、标签）。`context` 则是编译期就确定的静态上下文，整次运行不变，适合放环境标识、模型版本这类运行期不应被请求覆盖的值。节点读配置要做缺省兜底，取不到业务键时用默认值而不是抛空键异常。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| RunnableConfig | 运行配置字典：`configurable` 子字典放业务键，顶层放 `recursion_limit` 等引擎参数；节点内通过 `get_config()` 读取 | mini_langgraph/config.py ↔ langgraph/config.py |
| thread_id | `configurable` 内的会话主键，绑定该线程的检查点；同一 `thread_id` 的多轮 invoke 共享状态 | mini_langgraph/graph.py ↔ langgraph/pregel/main.py |
| recursion_limit | 超步上限，默认 25；达到上限仍未碰到停止条件则抛 `GraphRecursionError`，可在 config 顶层调高 | mini_langgraph/graph.py ↔ langgraph/pregel/_loop.py |
| GraphRecursionError | 超步耗尽仍无停止条件时抛出的递归超限异常，文案提示用 `recursion_limit` 配置键放宽 | mini_langgraph/errors.py ↔ langgraph/errors.py |
| context_schema / context | 编译时声明的静态运行上下文，整次运行不变；与随请求传入的 `configurable` 参数分工 | mini_langgraph/graph.py ↔ langgraph/pregel/main.py |
| get_config | 节点内从运行期上下文取当前 config；在可运行上下文之外调用会抛 `RuntimeError` | mini_langgraph/config.py ↔ langgraph/config.py |
| 条件边收口 | 节点内计数器达到阈值后条件边返回 `END`，让循环正常退出；是业务层控制流，递归上限只是兜底 | mini_langgraph/graph.py ↔ langgraph/graph/state.py |

### 三、真实源码逐段讲解

先看真实侧图编译入口如何接住配置相关的构造参数。`Pregel.__init__` 接收 `checkpointer`、`store`、`retry_policy`、`context_schema`、`config` 等一整组参数，配置与上下文在这一层被固化进编译产物。

**`site_packages/langgraph/pregel/main.py · 第 793–862 行`（真实源码）**

```python
    def __init__(
        self,
        *,
        nodes: dict[str, PregelNode | NodeBuilder],
        channels: dict[str, BaseChannel | ManagedValueSpec] | None,
        auto_validate: bool = True,
        stream_mode: StreamMode = "values",
        stream_eager: bool = False,
        output_channels: str | Sequence[str],
        stream_channels: str | Sequence[str] | None = None,
        interrupt_after_nodes: All | Sequence[str] = (),
        interrupt_before_nodes: All | Sequence[str] = (),
        input_channels: str | Sequence[str],
        step_timeout: float | None = None,
        debug: bool | None = None,
        checkpointer: Checkpointer = None,
        store: BaseStore | None = None,
        cache: BaseCache | None = None,
        retry_policy: RetryPolicy | Sequence[RetryPolicy] = (),
        cache_policy: CachePolicy | None = None,
        context_schema: type[ContextT] | None = None,
        config: RunnableConfig | None = None,
        trigger_to_nodes: Mapping[str, Sequence[str]] | None = None,
        node_error_handler_map: Mapping[str, str] | None = None,
        name: str = "LangGraph",
        stream_transformers: Sequence[Callable[[tuple[str, ...]], Any]] | None = None,
        **deprecated_kwargs: Unpack[DeprecatedKwargs],
    ) -> None:
        if (
            config_type := deprecated_kwargs.get("config_type", MISSING)
        ) is not MISSING:
            warnings.warn(
                "`config_type` is deprecated and will be removed. Please use `context_schema` instead.",
                category=LangGraphDeprecatedSinceV10,
                stacklevel=2,
            )

            if context_schema is None:
                context_schema = cast(type[ContextT], config_type)

        checkpointer = ensure_valid_checkpointer(checkpointer)

        self.nodes = {
            k: v.build() if isinstance(v, NodeBuilder) else v for k, v in nodes.items()
        }
        self.channels = channels or {}
        if TASKS in self.channels and not isinstance(self.channels[TASKS], Topic):
            raise ValueError(
                f"Channel '{TASKS}' is reserved and cannot be used in the graph."
            )
        else:
            self.channels[TASKS] = Topic(Send, accumulate=False)
        self.stream_mode = stream_mode
        self.stream_eager = stream_eager
        self.output_channels = output_channels
        self.stream_channels = stream_channels
        self.interrupt_after_nodes = interrupt_after_nodes
        self.interrupt_before_nodes = interrupt_before_nodes
        self.input_channels = input_channels
        self.step_timeout = step_timeout
        self.debug = debug if debug is not None else get_debug()
        self.checkpointer = checkpointer
        self.store = store
        self.cache = cache
        self.retry_policy = (
            (retry_policy,) if isinstance(retry_policy, RetryPolicy) else retry_policy
        )
        self.cache_policy = cache_policy
        self.context_schema = context_schema
        self.config = config
```

这段签名里，`stream_mode` 决定默认流式模式，`debug` 控制是否产出调试事件，`checkpointer` 接检查点存储，`store` 接长期记忆，`retry_policy` 是节点级重试策略，`context_schema` 声明静态上下文类型，`config` 是可被后续请求覆盖的默认配置。已弃用的 `config_type` 参数会发出弃用告警并回填到 `context_schema`。构造时先 `ensure_valid_checkpointer` 校验检查点，再把 `NodeBuilder` 构建成 `PregelNode`；保留通道名 `TASKS` 不允许用户占用。需要理解的分工：`config` 里的业务键（租户、环境）随每次请求传入，`context_schema` 描述的是整次运行的静态上下文结构，两者都不进状态通道。

参数落地的顺序是：编译产物持有一份默认 `config`，每次 invoke 传入的 config 与之合并；`context_schema` 只约束 `context` 的类型结构，不接收业务键。`ensure_valid_checkpointer` 会把未配置的检查点规整为无存储实现，避免空指针；`NodeBuilder.build()` 把声明式节点定义固化成可执行节点。`TASKS` 是引擎内部预留的发布订阅通道，用户 schema 里复用同名会被拒绝。配置类参数不应在节点函数内修改，节点读到的是本次运行的快照视图。

再看递归超限异常的定义。

**`site_packages/langgraph/errors.py · 第 69–89 行`（真实源码）**

```python
class GraphRecursionError(RecursionError):
    """Raised when the graph has exhausted the maximum number of steps.

    This prevents infinite loops. To increase the maximum number of steps,
    run your graph with a config specifying a higher `recursion_limit`.

    Troubleshooting guides:

    - [`GRAPH_RECURSION_LIMIT`](https://docs.langchain.com/oss/python/langgraph/GRAPH_RECURSION_LIMIT)

    Examples:

        graph = builder.compile()
        graph.invoke(
            {"messages": [("user", "Hello, world!")]},
            # The config is the second positional argument
            {"recursion_limit": 1000},
        )
    """

    pass
```

`GraphRecursionError` 继承 `RecursionError`，类文档说明它在图耗尽最大步数时抛出，防止无限循环；要提高上限需在 invoke 的 config 里传 `{"recursion_limit": 1000}`。异常文案由引擎在超步计数达到上限时生成，两侧快照一致：`Recursion limit of 5 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.`。注意这是兜底异常，正常业务循环不应跑到这一步。

超步计数口径要记清：一个超步内同层多个节点并发执行只算一步，节点被 Send 扇出成多个任务也只在所属超步内计数；`step` 从 0 开始，每完成一个超步自增。默认上限在引擎层给定，递归上限判断发生在进入下一轮循环之前。抛出该异常时图的中间状态已落检查点，可凭 thread_id 回放定位是哪一个条件边没有收口；调高上限只是缓解，根因通常是条件边漏了退出分支或计数器没有正确累加。

节点内读取 config 的入口是上下文变量。

**`site_packages/langgraph/config.py · 第 15–19 行`（真实源码）**

```python
def get_config() -> RunnableConfig:
    if var_config := var_child_runnable_config.get():
        return var_config
    else:
        raise RuntimeError("Called get_config outside of a runnable context")
```

`get_config()` 从子 Runnable 的上下文变量取当前 `RunnableConfig`；上下文变量为空（不在图节点执行期间）时抛 `RuntimeError: Called get_config outside of a runnable context`。业务键从 `cfg["configurable"]["tenant"]` 这类路径取，取不到用默认值兜底。

上下文变量在任务执行前绑定、执行后复位，因此节点内嵌套调用的子节点、工具函数都能读到同一份 config；节点不要缓存 `get_config()` 的结果跨任务复用。`RunnableConfig` 除 `configurable` 外还可带 `tags`、`metadata`、`callbacks` 等字段，业务键一律放在 `configurable` 子字典内，避免与引擎保留字段冲突。读不到键时返回默认值，不要对 `None` 取子键。

mini 侧的递归判断在主循环里。

**`mini_langgraph/graph.py · 第 701–706 行`（mini 内核）**

```python
        while pending_tasks:
            if step >= limit:
                raise GraphRecursionError(
                    f"Recursion limit of {limit} reached without hitting a stop condition. "
                    "You can increase the limit by setting the `recursion_limit` config key."
                )
```

`step` 从 0 开始计数，每跑完一个超步自增；进入下一轮循环前先判断 `step >= limit`，命中即抛 `GraphRecursionError`。`limit` 来自调用参数、config 顶层 `recursion_limit`，最后回落到 `DEFAULT_RECURSION_LIMIT`。计数器收口的图在 `step` 达到 3 时条件边返回 `END`，根本不会撞到这个判断。

上限解析顺序为：方法显式传入的 `recursion_limit` 优先，其次是 config 顶层配置，最后才是编译期默认值。多轮 invoke 恢复时，`step` 从检查点记录的步号续接，不会从零重新计数；这也是长对话不会因多轮累积而轻易撞到上限的原因。条件边收口依赖状态里的计数器正确累加，计数器字段必须走 reducer 或单写通道，避免并发覆盖导致退出分支永远不触发。

mini 侧读取 config 的入口同样是上下文变量。

**`mini_langgraph/config.py · 第 32–34 行`（mini 内核）**

```python
def get_config() -> dict:
    """节点内调用：拿到当前 task 的 config（含 configurable / recursion_limit）。"""
    return _config_ctx.get() or {}
```

`get_config()` 返回当前绑定的 config 字典，未绑定时返回空字典；节点第二形参 `runtime` 上也挂了同一份 `config`。demo 里节点先用 `get_config()` 取 config，再从 `configurable` 取 `tenant`；`context` 则从 `runtime.context` 读取，二者来源不同。

mini 的 `Runtime` 字段含 `context`、`store`、`stream_writer`、`config`、`task_id`；`runtime.config` 与 `get_config()` 指向同一份字典。`context` 在编译时由 `context_schema` 声明结构，invoke 时作为独立参数传入，不经过 `configurable`；节点签名第二形参必须命名为 `runtime`，引擎按形参名识别注入。两套读取路径不可互换：用 `runtime.context` 读业务键会取不到，用 `get_config()` 读静态上下文也会落空。

config 在进入主循环前先经 `_normalize_config` 归一化：缺省补 `configurable` 字典，`thread_id` 等键在这一层就位；`context_schema` 只做结构声明，不参与配置合并。demo 里 `StateGraph(CfgState, context_schema=CtxSchema)` 声明 `env` 字段，invoke 时 `context={"env": "离线环境"}` 与之对应；若传入的 context 字段与 schema 不符，真实侧在类型校验阶段报错，mini 仅做透传。业务需要随请求变化的标识一律走 `configurable`，静态环境信息走 `context`，这套分工在多节点、子图嵌套时同样成立。

配置读取的常见坑：一是把业务键写进顶层 config 而不是 `configurable`，节点按约定路径取不到；二是在节点内缓存 config 跨任务复用，上下文复位后读到空值；三是把需要跨轮保留的状态塞进 config，下一轮 invoke 不会自动带回。排障时先打印本次运行的归一化 config 与 context，确认键名、层级与缺省值，再查节点读取路径；带检查点的图缺少 thread_id 会在主循环入口直接报错，而不是等到状态查询才暴露。

### 四、动手验证

对应 demo 为 `demos/demo_23_config_recursion.py`，快照为 `outputs/expected/demo_23_config_recursion.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_23
```

快照实测结果：

| 场景 | mini 实测 | 真实 1.3.6 实测 | 对照 |
| --- | --- | --- | --- |
| `thread_id` 绑定检查点，计数器到第 3 步收口 | `{'step': 3, 'next': []}` | 同左 | 收口位置一致 |
| 无限循环，`recursion_limit=5` | `GraphRecursionError: Recursion limit of 5 reached without hitting a stop condition. You can increase the limit by setting the `recu...` | 同左 | 异常类型与文案一致 |
| 计数器收口，`limit=10` | `{'step': 3}` | 同左 | `same counted: True` |
| `configurable.tenant` 与 `context.env` 读取 | `{'tenant': 'byd', 'ctx': '离线环境'}` | 同左 | `same cfg: True` |

结构要点：config 写成 `{"configurable": {"thread_id": "demo23-t1", "tenant": "byd"}}`，`thread_id` 与业务键都在 `configurable` 内；`recursion_limit` 放在顶层，写成 `{"recursion_limit": 5}`。`context` 由 invoke 第三类参数传入：`invoke(payload, config=..., context={"env": "离线环境"})`，图编译时用 `StateGraph(CfgState, context_schema=CtxSchema)` 声明结构。

写死上限与动态上限的取舍：写死 `recursion_limit` 适合防止失控循环，代价是长链路任务可能被误杀；动态上限按图规模或任务类型传入，灵活但要在网关层兜底。工程上建议默认用默认上限，只对已知长循环的任务调高，并保留条件边收口作为主路径。

配置覆盖优先级与线程隔离：invoke 传入的 config 与编译期默认 config 合并，请求级配置覆盖默认值；`thread_id` 缺省时带检查点的图会直接报错，要求显式传入。`context` 整次运行不可变，节点内修改 `runtime.context` 不会回流到下一轮；业务参数若需要跨轮保留，应写入状态通道或 store，而不是指望 config 留存。排障时先确认条件边退出分支是否可达、计数器是否被正确累加，再考虑放宽递归上限。

实测对照：带检查点的收口图首跑即落输入检查点，计数器累加至 3 后条件边走 `END`，快照 `next` 为空；无限循环图在 `recursion_limit=5` 时于第 5 超步抛 `GraphRecursionError`，异常文案中的上限数字随配置变化。`configurable.tenant` 从业务键路径读取，`context.env` 从静态上下文读取，两侧快照取值一致；新增业务键时先确认放在 `configurable` 还是 `context`，再选对应的节点读取路径。

小实验（不改快照）：把无限循环图的 `recursion_limit` 改成 3，观察异常文案里的数字是否随之变成 3；再把收口条件改成 `step >= 5`，`limit=10` 下观察最终 `step` 是多少。

还要注意，递归上限是引擎层的硬闸，计数器收口是业务层的软闸：两者同时存在时，正常路径永远先碰到业务软闸，硬闸只在条件写错或外部输入异常时兜底报警；日志里一旦出现递归异常，就说明是图结构或收口条件出了问题，而不是把上限调大就能了事。

### 五、自测题与答案

1. `configurable` 与顶层 `recursion_limit` 分别放什么？写出对应传入位置。
答：`configurable` 子字典放业务键（如 `tenant`、`thread_id`）；`recursion_limit` 是引擎参数，放在 config 顶层。形如 `{"configurable": {"thread_id": "t1", "tenant": "byd"}, "recursion_limit": 10}`。

2. `recursion_limit` 计数的是节点调用次数还是超步？达到上限后抛什么异常？
答：计数超步（superstep），一个超步内同层多个节点并发执行只算一步。达到上限仍未碰到停止条件抛 `GraphRecursionError`，文案提示用 `recursion_limit` 配置键放宽。

3. 条件边收口的图在 `step` 达到多少时退出？它与 `limit=10` 是什么关系？
答：demo 中计数器到 `step >= 3` 时条件边返回 `END`，最终 `step=3`。`limit=10` 只是兜底防线，业务循环在第 3 步正常收口，根本不会撞到递归上限判断。

4. `context` 与 `configurable` 的分工是什么？节点内分别怎么读？
答：`context` 是编译时 `context_schema` 声明的静态上下文，整次运行不变，从 `runtime.context` 读；`configurable` 是随请求注入的业务参数，用 `get_config()` 取 `cfg["configurable"][...]`。

5. 在图节点函数之外调用 `get_config()` 会发生什么？
答：上下文变量未绑定，真实侧抛 `RuntimeError: Called get_config outside of a runnable context`；mini 侧返回空字典，节点代码应对缺省值做兜底判断。

## 第 24 章 可观测

Agent 图上线后，排障首先回答三个问题：跑到了哪一步、每个节点输入输出是什么、模型被调用了几次。LangGraph 把可观测信号分成三层：`debug` 事件流记录节点任务的起止，`tasks` 事件流给出任务级 start/end 事件，检查点历史则是一份可回放的运行轨迹账本。本章用离线脚本化模型记录调用消息数与字符数，把三类信号与节点元数据、模型账本串成一份可落地的 trace 摘要。

### 一、本章目标与前置

本章目标：第一，区分 `debug` 与 `tasks` 两类流式事件的字段形状——`debug` 事件带 `step`、`type`、`payload`，`tasks` 事件按 start/end 两阶段携带任务名与结果；第二，掌握 `get_state_history` 作为轨迹账本的读法，从快照元数据里取 `step`、`source`、`next`；第三，理解节点 `metadata` 的挂载方式与用途；第四，学会用脚本化模型记录每次调用的消息条数与字符数，汇总成节点数、事件数、模型调用次数的 trace 摘要。

前置：已学流式模式（第 10 章）、检查点与状态快照（第 6、7 章）。本章图为 `review → check` 两节点直线结构，编译时带 `InMemorySaver()` 与 `debug=True`。注意可观测数据的工程约束：线上 trace 必须脱敏（报价、客户信息不进日志）、按采样控制成本、并把每条 trace 与 `thread_id` 绑定，否则事后无法把一次失败会话关联回状态快照。

三类信号的分工要先分清：`debug` 面向开发者排障，粒度细到任务起止与检查点落盘，事件量最大，只在调试或采样时开启；`tasks` 面向运行监控，按任务给 start/end 事件，适合做任务耗时与成功率统计；检查点历史是落库后的账本，不随流式连接实时产出，用于事后回放与审计。模型调用账本单独记录，不混在节点事件里，便于按模型、按轮次汇总 token 与调用次数。

观测落地的最小集合：节点元数据标注归属，tasks 事件接入监控统计成功率，检查点历史留存审计，模型账本汇总成本。debug 事件量最大，线上按采样开启；事件与账本都按 thread_id 关联，失败会话可完整回放。本章快照里的节点名序列、任务 start/end 配对、快照 step/source/next 字段，即为这套最小集合的离线样例。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| debug 事件流 | `compile(debug=True)` 后产出的任务事件，含 `step`、`type`（task/task_result/checkpoint）、`payload`；mini 步号从 0 起，真实从 1 起并额外含 checkpoint 事件 | mini_langgraph/graph.py ↔ langgraph/pregel/_loop.py |
| tasks 事件流 | 每个任务两类事件：start 带 `id/name/input/triggers`，end 带 `id/name/error/result/interrupts` | mini_langgraph/graph.py ↔ langgraph/types.py（TasksStreamPart） |
| StateSnapshot | `get_state`/`get_state_history` 返回的快照对象，字段含 `values`、`next`、`config`、`metadata`、`tasks`、`interrupts` | mini_langgraph/types.py ↔ langgraph/types.py |
| get_state_history | 按倒序回放历史检查点账本，每个快照可读出 `step`、`source`、`next`，用于复盘轨迹 | mini_langgraph/graph.py ↔ langgraph/pregel/main.py |
| 节点 metadata | `add_node` 时携带的标注字典（如 `owner`），随节点定义固化，可在观测面板按归属筛选 | mini_langgraph/graph.py ↔ langgraph/graph/state.py |
| _DebugTaskPayload | debug 事件载荷结构：`step` 步号、`timestamp` 时间戳、`type` 判别符、`payload` 任务载荷 | mini_langgraph/graph.py ↔ langgraph/types.py |
| 模型调用账本 | 脚本化模型记录每次调用的输入消息条数与字符数，汇总调用次数；离线替代真实 token 计量 | demos/_support.py（ScriptedModel） |

### 三、真实源码逐段讲解

先看事件是怎么从循环层发出的。`PregelLoop._emit` 是所有流式事件的统一出口，按流模式判断是否产出，并把 tasks/checkpoints 事件重映射成 debug 包装。

**`site_packages/langgraph/pregel/_loop.py · 第 1651–1685 行`（真实源码）**

```python
    def _emit(
        self,
        mode: StreamMode,
        values: Callable[P, Iterator[Any]],
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> None:
        if self.stream is None:
            return
        debug_remap = mode in ("checkpoints", "tasks") and "debug" in self.stream.modes
        if mode not in self.stream.modes and not debug_remap:
            return
        for v in values(*args, **kwargs):
            if mode in self.stream.modes:
                self.stream((self.checkpoint_ns, mode, v))
            # "debug" mode is "checkpoints" or "tasks" with a wrapper dict
            if debug_remap:
                self.stream(
                    (
                        self.checkpoint_ns,
                        "debug",
                        {
                            "step": self.step - 1
                            if mode == "checkpoints"
                            else self.step,
                            "timestamp": datetime.now(UTC).isoformat(),
                            "type": "checkpoint"
                            if mode == "checkpoints"
                            else "task_result"
                            if "result" in v
                            else "task",
                            "payload": v,
                        },
                    )
                )
```

这段先判断 `self.stream` 是否存在，没有流出口直接返回；`debug_remap` 表示当前请求的是 checkpoints 或 tasks 模式、同时又订阅了 debug 模式。若目标模式不在订阅集合内且不能重映射，直接返回。遍历产出值时：模式被订阅就原样 `self.stream((ns, mode, v))`；需要重映射时，再包一层 debug 字典——`step` 在 checkpoint 模式取 `self.step - 1`，任务模式取 `self.step`，`timestamp` 为 UTC ISO 时间串，`type` 按 `v` 里是否含 result 判别为 checkpoint、task_result 或 task，`payload` 放原始任务载荷。这解释了快照里真实侧为什么多出 checkpoint 类型事件，以及 debug 事件步号为什么从 1 起。

事件顺序与超步一致：任务开始事件先于结果事件，检查点事件在超步落盘时发出；`ns` 命名空间元组用于区分子图来源。`timestamp` 取 UTC 时间，跨时区排障时不要按本地时区换算。debug 事件只在 `debug=True` 时产出，关闭后 `_emit` 对 debug 模式直接短路；同一任务的 start 与 end 事件通过 `id` 关联，监控面板按 id 配对计算单次任务耗时。

事件结构在类型层有固定契约。

**`site_packages/langgraph/types.py · 第 385–405 行`（真实源码）**

```python
class TasksStreamPart(TypedDict):
    """Stream part emitted for `stream_mode="tasks"`.

    For task start events, `data` is a `TaskPayload` with `id`, `name`,
    `input`, and `triggers` keys.

    For task result events, `data` is a `TaskResultPayload` with `id`,
    `name`, `error`, `interrupts`, and `result` keys.
    """

    type: Literal["tasks"]
    ns: tuple[str, ...]
    data: TaskPayload | TaskResultPayload


class DebugStreamPart(TypedDict, Generic[StateT]):
    """Stream part emitted for `stream_mode="debug"`."""

    type: Literal["debug"]
    ns: tuple[str, ...]
    data: DebugPayload[StateT]
```

`TasksStreamPart` 的 `type` 固定为 `"tasks"`，`ns` 是命名空间元组，`data` 按阶段取 `TaskPayload`（start：`id/name/input/triggers`）或 `TaskResultPayload`（end：`id/name/error/interrupts/result`）。`DebugStreamPart` 是泛型结构，`type` 固定 `"debug"`，`data` 为 `DebugPayload`。读事件时先按 `type` 分流，再按 `data` 内字段取任务名与结果；不要假设事件一定带 result，start 阶段没有结果字段。

start 事件的 `triggers` 记录任务由哪些通道更新或哪条边触发，可用于还原路由路径；end 事件的 `error` 为异常对象或 `None`，`interrupts` 列出该任务挂起的中断，`result` 是写回状态的更新字典。任务 `id` 在 start/end 之间稳定，配对时以 id 为准而不是事件下标。debug 载荷 `_DebugTaskPayload` 的 `type` 判别符固定为 `"task"`，与结果载荷区分；时间戳字段在排障时用于对齐外部日志。

快照构造入口把检查点与待写任务拼成可读状态。

**`site_packages/langgraph/pregel/main.py · 第 1257–1326 行`（真实源码）**

```python
    def _prepare_state_snapshot(
        self,
        config: RunnableConfig,
        saved: CheckpointTuple | None,
        *,
        saver: BaseCheckpointSaver,
        recurse: bool = False,
        live: bool = False,
    ) -> StateSnapshot:
        """Build a `StateSnapshot` from a saved checkpoint and its pending writes.

        With `live=True` the snapshot shows current status: values include the
        output of tasks that already finished, `next` lists only tasks that still
        need to run, and `interrupts` lists only questions still waiting for an
        answer. Otherwise the snapshot is a record of the step: values as of the
        start of the step, every task in the step, and the interrupts they raised.
        """
        if not saved:
            return StateSnapshot(
                values={},
                next=(),
                config=config,
                metadata=None,
                created_at=None,
                parent_config=None,
                tasks=(),
                interrupts=(),
            )

        # migrate checkpoint if needed
        self._migrate_checkpoint(saved.checkpoint)

        step = saved.metadata.get("step", -1) + 1
        stop = step + 2
        channels, managed = channels_from_checkpoint(
            self.channels,
            saved.checkpoint,
            saver=saver,
            config=saved.config,
        )
        # tasks for this checkpoint
        next_tasks = prepare_next_tasks(
            saved.checkpoint,
            saved.pending_writes or [],
            self.nodes,
            channels,
            managed,
            saved.config,
            step,
            stop,
            for_execution=True,
            store=self.store,
            checkpointer=saver,
            manager=None,
        )
        # get the subgraphs
        subgraphs = dict(self.get_subgraphs())
        parent_ns = saved.config[CONF].get(CONFIG_KEY_CHECKPOINT_NS, "")
        task_states: dict[str, RunnableConfig | StateSnapshot] = {}
        for task in next_tasks.values():
            if task.name not in subgraphs:
                continue
            # assemble checkpoint_ns for this task
            task_ns = f"{task.name}{NS_END}{task.id}"
            if parent_ns:
                task_ns = f"{parent_ns}{NS_SEP}{task_ns}"
            if not recurse:
                # set config as signal that subgraph checkpoints exist
                config = {
                    CONF: {
```

`_prepare_state_snapshot` 接收 config、检查点元组与 saver；`saved` 为空（线程不存在）时直接返回空快照：`values={}`、`next=()`、`metadata=None`。非空时先迁移检查点格式，从元数据取 `step` 并推 `stop = step + 2`，再从检查点恢复通道与 managed 值，最后调 `prepare_next_tasks` 算出 `next` 任务列表。`live=True` 时快照反映当前进行态：已完成任务的输出进 `values`，`next` 只列尚未执行的任务，`interrupts` 只列待回答的中断；`live=False` 时是该步起始态的记录。`get_state_history` 遍历历史检查点逐个走这条路径，因此账本里每个快照的 `next` 都是当时待执行的任务。

快照的 `parent_config` 指向上一检查点，沿它可回溯整条链路；`metadata` 带 `step`、`source`、写入记录等元信息。空快照只在线程无历史检查点时出现，区别于“有历史但任务已跑完”——后者 `values` 有值、`next` 为空。子图快照通过命名空间递归构造，`subgraphs` 参数控制是否展开；复盘跨子图链路时要按命名空间区分各层任务。

mini 侧事件在主循环里直接产出。

**`mini_langgraph/graph.py · 第 731–773 行`（mini 内核）**

```python
            for task, res in zip(run_tasks, results):
                yield ("tasks", {"id": task.id, "name": task.name, "input": task.input, "triggers": (f"branch:to:{task.name}",)})
                if self.debug:
                    yield ("debug", {"step": step, "type": "task", "step_id": step,
                                     "payload": {"id": task.id, "name": task.name, "input": task.input}})
                for c in res.custom:
                    yield ("custom", c)

            # 归并写入
            completed: list[_Task] = []
            interrupted: list[_Task] = []
            new_interrupts: list[Interrupt] = []
            per_key_writes: dict[str, list] = {}
            pending_results: list[tuple[_Task, _TaskResult]] = []
            for task, res in zip(run_tasks, results):
                if res.kind == "interrupt":
                    nt = _Task(id=task.id, name=task.name, input=task.input, path=task.path,
                               interrupts=res.interrupts)
                    interrupted.append(nt)
                    for it in res.interrupts:
                        new_interrupts.append(Interrupt(value=it["value"], id=it["id"]))
                else:
                    task._has_goto = res.has_goto
                    task._goto = res.goto
                    completed.append(task)
                    for k, v in res.update.items():
                        if k in channels:
                            per_key_writes.setdefault(k, []).append(v)
                    pending_results.append((task, res))

            for k, vals in per_key_writes.items():
                channels[k].update(vals)

            snapshot_after = self._snapshot(channels)

            # updates 事件（按任务顺序逐个发，Send 的每个 task 单独一条，与真实 updates 流一致）
            for task, res in pending_results:
                upd = {k: v for k, v in res.update.items() if k in channels}
                yield ("updates", {task.name: upd})
                if self.debug:
                    yield ("debug", {"step": step, "type": "task_result", "step_id": step,
                                     "payload": {"id": task.id, "name": task.name, "result": upd}})
                yield ("tasks", {"id": task.id, "name": task.name, "error": None, "result": upd, "interrupts": []})
```

任务开始先产一条 tasks 事件，`debug` 开启时再产 `type="task"` 的 debug 事件；任务归并写入后，逐条产 updates 事件，再产 `type="task_result"` 的 debug 事件和带 `result` 的 tasks 结束事件。mini 的 `step` 从 0 起，没有 checkpoint 类型事件；事件字段名与真实侧对齐，差异仅在步号起点与事件种类。

事件产出顺序固定为：任务 start → 节点执行 → 写入归并 → updates 事件 → 任务 end；同一超步多个任务按任务顺序逐条产出，结果归并顺序确定。updates 事件以节点名为键，值为该节点写回的更新字典；tasks 结束事件额外携带 `error` 与 `interrupts`。mini 不产 checkpoint 事件，因此 debug 事件数等于任务数的两倍；真实侧每个超步额外落一条 checkpoint 事件，事件总量更多。

mini 的快照对象字段与真实侧一一对应。

**`mini_langgraph/types.py · 第 97–108 行`（mini 内核）**

```python
@dataclass
class StateSnapshot:
    """get_state() / get_state_history() 的返回对象。"""

    values: Any
    next: tuple = ()
    config: dict = field(default_factory=dict)
    metadata: dict | None = None
    created_at: str | None = None
    parent_config: dict | None = None
    tasks: tuple = ()
    interrupts: tuple = ()
```

`StateSnapshot` 含 `values`、`next`、`config`、`metadata`、`created_at`、`parent_config`、`tasks`、`interrupts`。`get_state_history` 遍历检查点时，`metadata` 里带 `step` 与 `source`（`input`/`loop`/`update`），`next` 是待执行任务名元组；真实侧输入快照的 `next` 是 `('__start__',)`，mini 是首任务名，这是两侧已知差异。

`tasks` 字段列出快照时刻待执行的任务对象，含 `id`、`name`、`path`、`interrupts`；`interrupts` 与 `tasks` 内任务中断对应，挂起线程的快照可据此判断停在哪一步。`created_at` 为检查点时间戳，`parent_config` 指向上一快照；历史倒序返回，最新快照在前。观测面板按 `source` 区分输入态、循环态与手动更新态，按 `step` 对齐各步写入。

### 四、动手验证

对应 demo 为 `demos/demo_24_observability_trace.py`，快照为 `outputs/expected/demo_24_observability_trace.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_24
```

快照实测结果：

| 信号 | mini 实测 | 真实 1.3.6 实测 | 对照 |
| --- | --- | --- | --- |
| debug 事件序列 | `task 0 review → task_result 0 review → task 1 check → task_result 1 check` | `checkpoint -1 → checkpoint 0 → task 1 review → task_result 1 review → checkpoint 1 → task 2 check → task_result 2 check → checkpoint 2` | 任务名序列一致（`same debug names: True`） |
| tasks 事件序列 | `start review → end review → start check → end check` | 同左 | `same task names: True` |
| 节点元数据 | `review`、`check` 均为 `{'owner': '成本工程部'}` | 同左 | 挂载方式一致 |
| 检查点账本 | `step 1 loop []`、`step 0 loop [check]`、`step -1 input [review]` | `step 2 loop []`、`step 1 loop [check]`、`step 0 loop [review]`、`step -1 input [__start__]` | 真实多一条 step 0 的 loop 快照 |
| 模型调用账本 | `calls: 2`，每轮 `messages: 1, chars: 8` | 同左 | 消息数与字符数一致 |
| trace 摘要 | `nodes: 2, debug_events: 4, model_calls: 2` | 事件数随 checkpoint 事件增多 | 节点数与模型调用一致 |

账本读法：`get_state_history(cfg)` 倒序返回快照，取 `snap.metadata["step"]`、`snap.metadata["source"]`、`list(snap.next)`。模型账本由 `ScriptedModel.seen` 记录每轮输入消息列表，`calls` 计调用次数，`per_call` 统计每条消息的消息数与字符数；demo 里两张图各调一次模型，因此 `calls=2`。

落地建议：trace 与 `thread_id` 绑定存储，失败会话可凭 thread_id 回放完整账本；节点元数据按归属打标，便于按科室或负责人筛面板；生产环境对消息体采样与脱敏，避免报价、客户信息进入观测日志；模型调用账本应在网关层汇总真实 token 数，离线脚本只验证计数口径。

模型账本的口径要与线上计量对齐：`seen` 记录每轮输入消息列表，`calls` 计调用次数，`per_call` 统计每条消息的消息数与字符数；demo 两张图各调一次模型，因此 `calls=2`，每轮一条消息、8 字符。节点元数据不参与状态归并，只随节点定义固化，观测时从图的节点映射读取。排障时先看 tasks 事件配对定位失败任务，再用 `get_state_history` 回放该线程各步 `values` 与 `next`，最后核对模型账本确认是否存在异常多轮调用。

三类信号的选用：调试期开 `debug` 看任务起止与检查点落盘，监控期订阅 `tasks` 统计任务成功率与等待，审计期查检查点历史回放链路。事件量随任务数增长，线上只对采样线程开 debug；节点元数据用于按归属聚合，不进状态通道。模型调用账本独立于节点事件，便于按模型、轮次汇总成本；离线脚本验证的是计数口径，真实 token 与延迟在网关层采集。

快照字段对照：debug 事件的 `payload.name` 给出任务名，tasks 事件的 `name` 同名配对；历史快照按 `step` 倒序，`source` 区分输入态与循环态，`next` 列待执行节点。模型账本每轮记录消息数与字符数，汇总调用次数；两节点直线图 debug 事件为任务起止成对出现，真实侧额外的 checkpoint 事件在每个超步落盘时发出。

小实验（不改快照）：给 `check` 节点也接一次脚本化模型，观察 `model_calls` 是否变为 3、`per_call` 是否多出一条记录；再把 `debug=True` 关掉，确认 debug 事件流为空而 tasks 流仍在。

### 五、自测题与答案

1. `debug` 事件与 `tasks` 事件在字段形状上有何区别？
答：`debug` 事件带 `step`、`type`（task/task_result/checkpoint）、`payload`；`tasks` 事件分 start/end 两阶段，start 带 `id/name/input/triggers`，end 带 `id/name/error/result/interrupts`。

2. mini 与真实侧的 debug 事件在步号起点和事件种类上有何差异？
答：mini 步号从 0 起，只产 task/task_result 两类事件；真实步号从 1 起，额外产 checkpoint 类型事件。两侧任务名序列一致，快照已分别打印未判等。

3. `get_state_history` 返回的快照能读出哪三个关键轨迹字段？
答：`metadata["step"]` 步号、`metadata["source"]` 来源（input/loop/update）、`next` 当时待执行的任务名列表；配合 `values` 可回放每一步的状态。

4. 节点 metadata 在哪里挂载？快照里能取到什么值？
答：`add_node("review", review, metadata={"owner": "成本工程部"})` 时挂载；观测时从图的节点定义读出，demo 中 `review`、`check` 两个节点的 `owner` 都是“成本工程部”。

5. 生产环境落 trace 有哪三条工程约束？
答：脱敏（报价、客户信息不进日志）、采样控制成本、每条 trace 与 `thread_id` 绑定以便凭会话回放；模型 token 计量在网关层汇总，离线脚本只验证计数口径。

## 第 25 章 评测与回归

图能跑通不等于交付合格：检索改一版、prompt 调一次、reducer 换一种，都可能让答案质量悄悄下滑。工程化需要一份可重复执行的离线评测集，用固定指标量化基线与每次改动的差值，并把指标下降作为合并门禁。本章用 7 条虚构成本工程样本，在整张图上跑 hit@k、关键词包含、grounded 三项指标，再用两个退化场景演示回归判定。

### 一、本章目标与前置

本章目标：第一，掌握三项离线指标的计算口径——`hit` 期望文档是否进入检索集、`contain` 答案是否必含关键词、`grounded` 答案是否带依据引用；第二，理解指标汇总方式（命中数/样本数）与基线到回归版本的差值算法；第三，掌握 `regression: True` 的判定规则：任一指标相对基线下降即判回归；第四，理解评测为什么必须跑在整张图上而非单节点，以及 LLM-as-judge 的偏差与离线脚本化评测的价值。

前置：已学直线 RAG 图（第 11、12 章）、状态 reducer（第 1 章）、检查点历史（第 6 章）。评测集与语料全部离线虚构：`COST_CORPUS` 6 篇文档，7 条样本各带问题、期望文档键、关键词。注意评测样本要进版本库随代码一起管理，指标阈值在 CI 里做门禁，避免“改完凭感觉上线”。

评测工程的基本闭环是：固定评测集 → 跑整张图 → 按口径算指标 → 与基线汇总比较 → 差值超阈值则阻断合并。样本要有覆盖度：覆盖不同检索意图、不同文档来源、含边界与易错样本；指标分确定性脚本指标与主观评分两类，前者进门禁，后者辅助观察。评测脚本要保持离线可重复，不依赖在线模型的随机输出，脚本化模型或固定回放用于对齐口径。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 评测集 | 离线样本列表，每条含问题、期望文档键、必含关键词；随代码进版本库管理 | demos/demo_25_eval_regression.py |
| hit@k | 检索指标：期望文档键是否进入 top-k 检索集；命中记 True，否则 False | 评测指标，demo 内计算 |
| answer_contains | 答案指标：答案文本是否包含样本指定关键词；用于兜底答案切题性 | 评测指标，demo 内计算 |
| grounded | 答案指标：答案是否挂了依据引用（demo 以答案含 `依据 d_` 前缀判定）；衡量生成端是否脱离检索材料 | 评测指标，demo 内计算 |
| 回归判定 | 基线指标逐项与新版本比较，任一指标下降即记 `regression: True`；下降指标列出供定位 | demos/demo_25_eval_regression.py |
| BinaryOperatorAggregate | 带 reducer 的折叠通道：同超步多次写入按 `reducer(cur, new)` 累加；评测状态用它追加文档列表 | mini_langgraph/channels.py ↔ langgraph/channels/binop.py |
| invoke | 单输入单结果跑完整张图；评测样本逐条走完整检索—生成链路，而非只调单节点 | mini_langgraph/graph.py ↔ langgraph/pregel/main.py |
| InMemorySaver.list | 按倒序列出某线程历史检查点；评测可借助状态快照核对每轮写入 | mini_langgraph/checkpointer.py ↔ langgraph/checkpoint/memory/__init__.py |

### 三、真实源码逐段讲解

评测最常用的入口是 `invoke`：单输入跑完整图，返回最终状态字典。真实侧 `invoke` 把输入、config、context、流式模式等参数收拢后，内部转 `stream` 收集结果。

**`site_packages/langgraph/pregel/main.py · 第 4001–4070 行`（真实源码）**

```python
    def invoke(
        self,
        input: InputT | Command | None,
        config: RunnableConfig | None = None,
        *,
        context: ContextT | None = None,
        stream_mode: StreamMode = "values",
        print_mode: StreamMode | Sequence[StreamMode] = (),
        output_keys: str | Sequence[str] | None = None,
        interrupt_before: All | Sequence[str] | None = None,
        interrupt_after: All | Sequence[str] | None = None,
        durability: Durability | None = None,
        control: RunControl | None = None,
        version: Literal["v1", "v2"] = "v1",
        **kwargs: Any,
    ) -> dict[str, Any] | Any:
        """Run the graph with a single input and config.

        Args:
            input: The input data for the graph. It can be a dictionary or any other type.
            config: The configuration for the graph run.
            context: The static context to use for the run.
                !!! version-added "Added in version 0.6.0"
            stream_mode: The stream mode for the graph run.
            print_mode: Accepts the same values as `stream_mode`, but only prints the output to the console, for debugging purposes.

                Does not affect the output of the graph in any way.
            output_keys: The output keys to retrieve from the graph run.
            interrupt_before: The nodes to interrupt the graph run before.
            interrupt_after: The nodes to interrupt the graph run after.
            durability: The durability mode for the graph execution, defaults to `"async"`.

                Options are:

                - `"sync"`: Changes are persisted synchronously before the next step starts.
                - `"async"`: Changes are persisted asynchronously while the next step executes.
                - `"exit"`: Changes are persisted only when the graph exits.
            control: Optional run control used to request cooperative drain.
            version: The streaming format version. `"v1"` (default) returns the
                traditional format, `"v2"` returns `StreamPart` typed dicts when
                `stream_mode` is not `"values"`.
            **kwargs: Additional keyword arguments to pass to the graph run.

        Returns:
            The output of the graph run. If `stream_mode` is `"values"`, it returns the latest output.
            If `stream_mode` is not `"values"`, it returns a list of output chunks.
        """
        output_keys = output_keys if output_keys is not None else self.output_channels

        latest: dict[str, Any] | Any = None
        chunks: list[dict[str, Any] | Any] = []
        interrupts: list[Interrupt] = []

        if version == "v2":
            # v2: values stream parts carry interrupts directly
            for chunk in self.stream(
                input,
                config,
                context=context,
                stream_mode="values" if stream_mode == "values" else stream_mode,
                print_mode=print_mode,
                output_keys=output_keys,
                interrupt_before=interrupt_before,
                interrupt_after=interrupt_after,
                durability=durability,
                control=control,
                version=version,
                **kwargs,
            ):
                if stream_mode == "values":
```

这段签名里，`input` 可以是字典、`Command` 或 `None`；`config` 带 `thread_id` 等配置；`context` 是静态上下文；`stream_mode` 默认 `values`；`print_mode` 只打印不回流；`interrupt_before/after` 可临时挂起节点；`durability` 控制持久化粒度；`version` 选 v1/v2 流协议。实现上把参数透传给内部 `stream`，`values` 模式下只保留最后一块状态，其余模式把 chunk 收进列表。评测脚本逐条 `invoke` 样本，正是依赖这个“单输入进、最终状态出”的契约：节点内部怎么检索、怎么生成，对评测入口是黑盒。

输入为 `None` 时从检查点恢复线程续跑，评测离线场景一般传字典输入；`Command` 输入只用于恢复挂起任务。返回值默认是最终状态字典，按 output schema 过滤后给出；中断信息在流收集阶段单独汇总。评测不关心中间 chunk，因此用 `invoke` 最省事；若要观察每步写入，可改用 `stream` 取 updates 事件核对链路。同一评测集重复跑应得到相同指标，前提是检索与模型输出确定，脚本化模型与离线 BM25 检索保证了这一点。

检查点历史的读取入口在内存 saver 的 `list` 方法。

**`site_packages/langgraph/checkpoint/memory/__init__.py · 第 573–642 行`（真实源码）**

```python
    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        """List checkpoints from the in-memory storage.

        This method retrieves a list of checkpoint tuples from the in-memory storage based
        on the provided criteria.

        Args:
            config: Base configuration for filtering checkpoints.
            filter: Additional filtering criteria for metadata.
            before: List checkpoints created before this configuration.
            limit: Maximum number of checkpoints to return.

        Yields:
            An iterator of matching checkpoint tuples.
        """
        thread_ids = (config["configurable"]["thread_id"],) if config else self.storage
        config_checkpoint_ns = (
            config["configurable"].get("checkpoint_ns") if config else None
        )
        config_checkpoint_id = get_checkpoint_id(config) if config else None
        for thread_id in thread_ids:
            for checkpoint_ns in self.storage[thread_id].keys():
                if (
                    config_checkpoint_ns is not None
                    and checkpoint_ns != config_checkpoint_ns
                ):
                    continue

                for checkpoint_id, (
                    checkpoint,
                    metadata_b,
                    parent_checkpoint_id,
                ) in sorted(
                    self.storage[thread_id][checkpoint_ns].items(),
                    key=lambda x: x[0],
                    reverse=True,
                ):
                    # filter by checkpoint ID from config
                    if config_checkpoint_id and checkpoint_id != config_checkpoint_id:
                        continue

                    # filter by checkpoint ID from `before` config
                    if (
                        before
                        and (before_checkpoint_id := get_checkpoint_id(before))
                        and checkpoint_id >= before_checkpoint_id
                    ):
                        continue

                    # filter by metadata
                    metadata = self.serde.loads_typed(metadata_b)
                    if filter and not all(
                        query_value == metadata.get(query_key)
                        for query_key, query_value in filter.items()
                    ):
                        continue

                    # limit search results
                    if limit is not None and limit <= 0:
                        break
                    elif limit is not None:
                        limit -= 1

```

`list` 接收 config、`filter`、`before`、`limit`：config 给出线程（或为 `None` 时取全部线程），`filter` 按元数据字典过滤，`before` 取该配置之前的检查点，`limit` 限制返回条数；返回值是 `CheckpointTuple` 迭代器。评测复盘时可以用它核对某条样本走过哪些超步、每步写入了什么通道。内存实现只作离线演示，生产换 SQLite/Postgres 实现时接口形状不变。

`CheckpointTuple` 含 config、checkpoint、metadata、parent_config、pending_writes；`pending_writes` 是尚未提交的任务写入，崩溃恢复时重放。`filter` 按 metadata 键值匹配，可按 `source` 或标签筛样本链路；`before` 配合历史快照做分页回溯，`limit` 控制单次返回量。评测集每条样本用独立 thread_id 隔离，复盘时按线程取历史，避免不同样本的检查点互相混杂。

带 reducer 的通道在评测图里承担文档累加。

**`site_packages/langgraph/channels/binop.py · 第 159–228 行`（真实源码）**

````python
class BinaryOperatorAggregate(Generic[Value], BaseChannel[Value, Value, Value]):
    """Stores the result of applying a binary operator to the current value and each new value.

    ```python
    import operator

    total = Channels.BinaryOperatorAggregate(int, operator.add)
    ```
    """

    __slots__ = ("value", "operator", "_indexed_reducer", "_idx")

    def __init__(self, typ: type[Value], operator: Callable[[Value, Value], Value]):
        super().__init__(typ)
        self.operator = operator
        self._indexed_reducer: Any = _get_indexed_reducer(operator)
        self._idx: _IndexedMessageCache | None = (
            _IndexedMessageCache() if self._indexed_reducer is not None else None
        )
        # special forms from typing or collections.abc are not instantiable
        # so we need to replace them with their concrete counterparts
        typ = _strip_extras(typ)
        if typ in (collections.abc.Sequence, collections.abc.MutableSequence):
            typ = list
        if typ in (collections.abc.Set, collections.abc.MutableSet):
            typ = set
        if typ in (collections.abc.Mapping, collections.abc.MutableMapping):
            typ = dict
        try:
            self.value = typ()
        except Exception:
            self.value = MISSING

    def __eq__(self, value: object) -> bool:
        return isinstance(value, BinaryOperatorAggregate) and _operators_equal(
            self.operator, value.operator
        )

    @property
    def ValueType(self) -> type[Value]:
        """The type of the value stored in the channel."""
        return self.typ

    @property
    def UpdateType(self) -> type[Value]:
        """The type of the update received by the channel."""
        return self.typ

    def copy(self) -> Self:
        """Return a copy of the channel."""
        empty = self.__class__(self.typ, self.operator)
        empty.key = self.key
        empty.value = self.value
        if self._idx is not None and self.value is self._idx.tracked_list:
            empty._idx = self._idx.fork(empty.value)
        return empty

    def from_checkpoint(self, checkpoint: Value) -> Self:
        empty = self.__class__(self.typ, self.operator)
        empty.key = self.key
        # A thread written while this field was a DeltaChannel stores snapshots.
        if isinstance(checkpoint, _DeltaSnapshot):
            checkpoint = checkpoint.value
        if checkpoint is not MISSING:
            empty.value = checkpoint
        return empty

    def update(self, values: Sequence[Value]) -> bool:
        if not values:
            return False
````

`BinaryOperatorAggregate` 泛型持有当前值与一个二元算子；`__init__` 先存算子并取索引化 reducer（`add_messages` 这类带去重需求的算子用 `_IndexedMessageCache`），再把 typing 里的泛型容器（Sequence/Set/Mapping）替换成具体 list/set/dict，最后初始化空值。空值情况下首次写入直接取新值，后续写入才折叠算子。评测状态里 `docs: Annotated[list, operator.add]` 就落这个通道：多个检索任务并行写同一文档列表时，按任务顺序追加而不是互相覆盖。

索引化 reducer 会按消息标识去重与排序，普通 `operator.add` 列表追加不带去重；通道版本号每次写入自增，检查点据此判断通道是否变化。并行扇出多个检索任务时，写同一列表通道不会触发单写冲突，因为 reducer 通道允许多写；换成普通 LastValue 字段，同超步多写会抛 `InvalidUpdateError`。评测状态累加文档正是利用这一特性，把多路检索结果合并到同一字段。

mini 侧 `list` 的实现按线程倒序产出。

**`mini_langgraph/checkpointer.py · 第 113–153 行`（mini 内核）**

```python
    def list(
        self,
        config: dict | None,
        *,
        filter: dict | None = None,
        before: dict | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        conf = (config or {}).get("configurable", {})
        tid = conf.get("thread_id")
        if tid is None:
            return
        ns = str(conf.get("checkpoint_ns", ""))
        bucket = self.storage.get((str(tid), ns), {})
        recs = sorted(bucket.items(), key=lambda kv: -kv[1]["seq"])
        if before and before.get("configurable", {}).get("checkpoint_id"):
            before_id = before["configurable"]["checkpoint_id"]
            ids = [cid for cid, _ in recs]
            if before_id in ids:
                recs = recs[ids.index(before_id) + 1:]
            else:
                recs = []
        out: list[CheckpointTuple] = []
        for cid, rec in recs:
            md = rec["metadata"] or {}
            if filter:
                if not all(md.get(k) == v for k, v in filter.items()):
                    continue
            parent = rec["parent"]
            out.append(CheckpointTuple(
                config={"configurable": {"thread_id": str(tid), "checkpoint_ns": ns, "checkpoint_id": cid}},
                checkpoint=copy.deepcopy(rec["checkpoint"]),
                metadata=copy.deepcopy(md),
                parent_config=(
                    {"configurable": {"thread_id": str(tid), "checkpoint_ns": ns, "checkpoint_id": parent}}
                    if parent else None
                ),
            ))
            if limit is not None and len(out) >= limit:
                break
        yield from out
```

mini 先从 config 取 `thread_id`，缺省直接返回；按 `seq` 倒序排序，支持 `before` 定位到指定 checkpoint 之后、`filter` 按元数据过滤、`limit` 截断；逐条构造 `CheckpointTuple` 产出。与真实侧的差异是 id 格式（`ckpt-0001` vs uuid6），迭代顺序与字段含义一致。

`seq` 是内存内自增序号，倒序即按落盘时间从新到旧；`before` 定位到某 checkpoint_id 之后的记录，`filter` 匹配 metadata 键值。评测复盘用独立线程跑样本，历史列表只含该样本链路；换持久化实现时，`list` 的过滤参数与返回迭代器形状保持不变，脚本无需改动。

mini 的 reducer 通道折叠逻辑更直白。

**`mini_langgraph/channels.py · 第 78–98 行`（mini 内核）**

```python
class BinaryOperatorAggregate(BaseChannel):
    """带 reducer 的通道：``value = reducer(value, new)``；首次写入直接取新值（不对空值调用 reducer）。"""

    def __init__(self, typ: Any = None, operator: Callable[[Any, Any], Any] | None = None):
        super().__init__(typ)
        self.operator = operator
        if operator is None:
            raise ValueError("BinaryOperatorAggregate requires an operator (reducer).")

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        cur = self.value
        for v in values:
            if cur is MISSING:
                cur = v
            else:
                cur = self.operator(cur, v)
        self.value = cur
        self.version += 1
        return True
```

`update` 拿到同超步的写入列表：当前值为空时首次直接取新值，否则逐条 `operator(cur, new)` 折叠；版本号自增并返回是否变化。`operator.add` 作用于列表即追加，正好对应评测图把多节点检索结果汇总到 `docs` 字段。

### 四、动手验证

对应 demo 为 `demos/demo_25_eval_regression.py`，快照为 `outputs/expected/demo_25_eval_regression.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_25
```

评测集概览：`cases: 7`，`corpus_docs: 6`；三项指标为 hit@k（期望文档是否进检索集）、contain（答案必含关键词）、grounded（答案是否带依据引用）。样本期望文档键依次为 `d_harness、d_alum、d_bom、d_quote、d_pred、d_logi、d_alum`。

| 版本 | hit | contain | grounded | 相对基线差值（hit/contain/grounded） |
| --- | --- | --- | --- | --- |
| 基线（k=2，带引用生成） | 7/7 | 6/7 | 7/7 | — |
| 回归 A（检索收窄 k=1） | 5/7 | 4/7 | 7/7 | 2 / 2 / 0 |
| 回归 B（生成端退化，丢引用） | 7/7 | 6/7 | 0/7 | 0 / 0 / 7 |

两侧对齐：真实 1.3.6 跑同一份评测集，三版汇总与差值完全一致（`same 基线/回归A/回归B: True`）。回归 B 下降指标为 `['grounded']`，`regression: True`。

口径细节：`hit` 比较期望键与检索键列表；`contain` 判断关键词是否出现在答案文本；`grounded` 判断答案是否以 `依据 d_` 开头挂引用。差值算法为基线命中数减去新版本命中数，三项独立计算；任一差值为正即判回归。回归 A 只动检索宽度，因此 hit 与 contain 下降、grounded 不变；回归 B 只动生成端，因此 grounded 归零、hit 不变，两类退化被指标分开定位。

为什么评测要跑整张图：单节点评测只能验证检索或生成局部，无法捕捉节点间衔接问题——例如检索返回的文档键没被生成端消费、reducer 覆盖了并行结果、条件边把请求路由错分支。整张图 `invoke` 样本才能暴露链路级回归。LLM-as-judge 适合主观流畅度类评分，但存在位置偏差、长度偏差与自偏好，阈值不稳定；离线脚本化指标（命中、包含、引用）口径确定、可重复、进 CI 门禁，主观评分应作为补充而非唯一门禁。

门禁与样本维护：指标阈值按基线留合理余量，单次改动只允许在阈值内波动；回归 A 与回归 B 这类退化场景应作为固定用例纳入评测集，防止修复后又回退。样本更新要随代码评审，新增易错样本补充覆盖盲区；指标下降先定位是检索段还是生成段——hit 下降指向检索宽度或语料，grounded 下降指向生成端丢引用，contain 下降可能是切题性或关键词覆盖问题。评测集与脚本进版本库，确保任何人在离线环境都能复跑同一组数字。

指标汇总口径固定为命中数除以样本数，三项独立计算，不做加权混合；回归判定逐项比较基线与新版本，任一指标下降即记回归，下降指标列表供定位。样本集保持小规模但覆盖典型意图，新增样本先确认期望文档键与关键词标注正确，避免标注误差污染指标。离线检索与脚本化模型保证重复跑结果一致，评测可纳入每次提交自动执行。

小实验（不改快照）：把基线 k 改成 3，观察 hit 是否仍为 7/7；再让生成端对其中一条样本丢引用，确认 grounded 差值只落在该指标上。

最后记住一点：指标数字必须由脚本从图的实际输出算出，不能手抄；样本、脚本与基线结果三者进同一个版本库，回归对比才有意义。

### 五、自测题与答案

1. 三项指标各自的判定口径是什么？
答：`hit` 期望文档键是否进入 top-k 检索集；`contain` 答案是否包含样本关键词；`grounded` 答案是否挂依据引用（demo 以含 `依据 d_` 前缀判定）。

2. 基线与回归 A、回归 B 的汇总数字分别是多少？
答：基线 hit 7/7、contain 6/7、grounded 7/7；回归 A（k=1）hit 5/7、contain 4/7、grounded 7/7；回归 B（丢引用）hit 7/7、contain 6/7、grounded 0/7。

3. `regression: True` 的判定规则是什么？回归 B 下降了哪些指标？
答：基线指标逐项比较，任一指标命中数下降即判回归。回归 B 只有 grounded 从 7/7 降到 0/7，下降指标列表为 `['grounded']`，`regression: True`。

4. 为什么评测必须跑在整张图上，而不是只调单节点？
答：单节点评测覆盖不到节点间衔接：文档键是否被生成端消费、并行结果是否被 reducer 正确汇总、条件边是否路由错分支。整张图 invoke 样本才能暴露链路级回归。

5. LLM-as-judge 有哪些已知偏差？离线脚本化评测的价值是什么？
答：LLM-as-judge 存在位置偏差、长度偏差与自偏好，阈值不稳定；脚本化指标口径确定、可重复、可进 CI 门禁，适合做合并门槛，主观评分作为补充。

## 第 26 章 部署形态

同一张图对外可以暴露成几种接口形态：一次性同步调用、两段式 start/resume、流式事件推送、状态查询。部署选型不是另写一套业务逻辑，而是在同一编译产物上选择不同的调用入口；会话状态全部按 `thread_id` 隔离。本章用一条审批流图，把四种形态的返回形状、键集合、挂起与恢复语义逐一对照到源码与快照。

### 一、本章目标与前置

本章目标：第一，掌握同步 `invoke` 的返回形状与状态键集合；第二，理解两段式 API：首跑在 `interrupt` 处挂起并返回中断值，`Command(resume=...)` 带同一 `thread_id` 唤醒续跑；第三，读懂 `stream(..., stream_mode="updates")` 逐节点产出的事件序列，以及事件到 SSE 行的封装方式；第四，掌握 `get_state` 状态查询语义，包括不存在线程返回空快照，以及两段式 API 的幂等与并发注意点。

前置：已学中断恢复（第 8 章）、流式模式（第 10 章）、检查点（第 6 章）。本章图为 `intake → review → finalize` 三节点直线，编译时带 `InMemorySaver()`。概念上需知道：LangGraph Platform / Server 在这套 API 之上提供托管调度、持久化与 HTTP 网关；本章只讲图内核的接口形状，不展开未核实的平台侧 API。

四种形态对应不同下游场景：同步 invoke 适合一次性请求-响应，接口最简单；两段式适合需要人工审批或外部确认的长流程，挂起后释放调用方，恢复时凭会话续跑；流式适合前端逐节点展示进度，事件转 SSE 推送；状态查询供前端轮询或后台审计读取当前进度。同一编译产物支撑四种形态，业务逻辑只写一遍，接口层只选择调用入口与结果封装方式。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| invoke | 同步一次跑完的接口形态：单输入进、最终状态字典出；无中断时直接返回结果 | mini_langgraph/graph.py ↔ langgraph/pregel/main.py |
| interrupt / Command(resume=) | 两段式核心：节点内 `interrupt(v)` 挂起并把 `v` 交给调用方；恢复时 `Command(resume=值)` 回传，节点从断点继续 | mini_langgraph/types.py ↔ langgraph/types.py |
| stream(updates) | 逐任务产出更新事件：每块 `{节点名: 更新键值}`，可封装成 SSE 行推给前端 | mini_langgraph/graph.py ↔ langgraph/pregel/main.py |
| get_state | 读取某线程当前快照；线程不存在时返回空 `values` 与空 `next`，不抛错 | mini_langgraph/graph.py ↔ langgraph/pregel/main.py |
| CheckpointTuple | `get_tuple` 返回的检查点元组：config、checkpoint、metadata、parent_config、pending_writes | mini_langgraph/checkpointer.py ↔ langgraph/checkpoint/base/__init__.py |
| prepare_next_tasks | 由本步更新的通道派生下一超步任务；状态查询的 `next` 列表由此算出 | mini_langgraph/graph.py ↔ langgraph/pregel/_algo.py |
| 会话主键 | `thread_id` 隔离线程状态：挂起、恢复、历史回放都必须带同一 `thread_id` | mini_langgraph/graph.py ↔ langgraph/checkpoint/base/__init__.py |

### 三、真实源码逐段讲解

流式入口 `stream` 与 `invoke` 共享同一套执行内核，区别只在结果回流方式。

**`site_packages/langgraph/pregel/main.py · 第 2804–2873 行`（真实源码）**

```python
    def stream(
        self,
        input: InputT | Command | None,
        config: RunnableConfig | None = None,
        *,
        context: ContextT | None = None,
        stream_mode: StreamMode | Sequence[StreamMode] | None = None,
        print_mode: StreamMode | Sequence[StreamMode] = (),
        output_keys: str | Sequence[str] | None = None,
        interrupt_before: All | Sequence[str] | None = None,
        interrupt_after: All | Sequence[str] | None = None,
        durability: Durability | None = None,
        control: RunControl | None = None,
        subgraphs: bool = False,
        debug: bool | None = None,
        version: Literal["v1", "v2"] = "v1",
        **kwargs: Unpack[DeprecatedKwargs],
    ) -> Iterator[dict[str, Any] | Any]:
        """Stream graph steps for a single input.

        Args:
            input: The input to the graph.
            config: The configuration to use for the run.
            context: The static context to use for the run.
                !!! version-added "Added in version 0.6.0"
            stream_mode: The mode to stream output, defaults to `self.stream_mode`.

                Options are:

                - `"values"`: Emit all values in the state after each step, including interrupts.
                    When used with functional API, values are emitted once at the end of the workflow.
                - `"updates"`: Emit only the node or task names and updates returned by the nodes or tasks after each step.
                    If multiple updates are made in the same step (e.g. multiple nodes are run) then those updates are emitted separately.
                - `"custom"`: Emit custom data from inside nodes or tasks using `StreamWriter`.
                - `"messages"`: Emit LLM messages token-by-token together with metadata for any LLM invocations inside nodes or tasks.
                    - Will be emitted as 2-tuples `(LLM token, metadata)`.
                - `"checkpoints"`: Emit an event when a checkpoint is created, in the same format as returned by `get_state()`.
                - `"tasks"`: Emit events when tasks start and finish, including their results and errors.
                - `"debug"`: Emit debug events with as much information as possible for each step.
                - `"tools"`: Emit events when tool calls start, stream partial output, finish, and fail.

                You can pass a list as the `stream_mode` parameter to stream multiple modes at once.
                The streamed outputs will be tuples of `(mode, data)`.

                See [LangGraph streaming guide](https://docs.langchain.com/oss/python/langgraph/streaming) for more details.
            print_mode: Accepts the same values as `stream_mode`, but only prints the output to the console, for debugging purposes.

                Does not affect the output of the graph in any way.
            output_keys: The keys to stream, defaults to all non-context channels.
            interrupt_before: Nodes to interrupt before, defaults to all nodes in the graph.
            interrupt_after: Nodes to interrupt after, defaults to all nodes in the graph.
            durability: The durability mode for the graph execution, defaults to `"async"`.

                Options are:

                - `"sync"`: Changes are persisted synchronously before the next step starts.
                - `"async"`: Changes are persisted asynchronously while the next step executes.
                - `"exit"`: Changes are persisted only when the graph exits.
            control: Optional run control used to request cooperative drain.
            subgraphs: Whether to stream events from inside subgraphs, defaults to `False`.

                If `True`, the events will be emitted as tuples `(namespace, data)`,
                or `(namespace, mode, data)` if `stream_mode` is a list,
                where `namespace` is a tuple with the path to the node where a subgraph is invoked,
                e.g. `("parent_node:<task_id>", "child_node:<task_id>")`.

                See [LangGraph streaming guide](https://docs.langchain.com/oss/python/langgraph/streaming) for more details.

        Yields:
            The output of each step in the graph. The output shape depends on the `stream_mode`.
```

签名里 `input` 可带字典、`Command` 或 `None`；`config` 绑会话；`context` 为静态上下文；`stream_mode` 可传单模式或模式序列；`output_keys` 限定输出通道；`interrupt_before/after` 临时挂起；`subgraphs` 控制是否递归子图；`debug` 覆盖编译期调试开关。文档列出各模式语义：`values` 每步发全量状态，`updates` 只发节点名与更新。部署封装时，同步接口在内部 `stream` 收集最后一块状态，流式接口则把 chunk 逐条转成下游事件；同一图两种形态共用这份签名。

中断在流中的表现：挂起节点所在超步的状态照常产出，最终结果附带 `__interrupt__` 中断列表；同步收集时这些中断被汇总进返回值，流式模式下对应 chunk 可读出待回答问题。`output_keys` 可裁剪下游不需要的通道字段，减少事件体积；多模式订阅时 chunk 带模式标识，封装层按模式分发。两段式流程的首跑与恢复都走同一 `stream` 内核，区别只在输入是字典还是 `Command(resume=...)`。

状态查询入口把检查点元组拼成快照。

**`site_packages/langgraph/pregel/main.py · 第 1508–1531 行`（真实源码）**

```python
    def get_state(
        self, config: RunnableConfig, *, subgraphs: bool = False
    ) -> StateSnapshot:
        """Get the current state of the graph."""
        checkpointer = self._state_checkpointer(config)

        if subgraph := self._subgraph_for_namespace(config, checkpointer):
            pregel, subgraph_config = subgraph
            return pregel.get_state(subgraph_config, subgraphs=subgraphs)

        config = merge_configs(self.config, config) if self.config else config
        config = self._own_checkpoint_config(config)
        thread_id = config[CONF][CONFIG_KEY_THREAD_ID]
        if not isinstance(thread_id, str):
            config[CONF][CONFIG_KEY_THREAD_ID] = str(thread_id)

        saved = checkpointer.get_tuple(config)
        return self._prepare_state_snapshot(
            config,
            saved,
            saver=checkpointer,
            recurse=subgraphs,
            live=CONFIG_KEY_CHECKPOINT_ID not in config[CONF],
        )
```

`get_state` 先取该配置对应的检查点 saver；若有子图命名空间则递归到子图取快照；合并默认 config 后解析出 `thread_id`（非字符串转字符串）；再调 `checkpointer.get_tuple(config)` 取元组，交给 `_prepare_state_snapshot` 构造快照。`live` 标志由 config 里是否指定 checkpoint_id 决定：指定历史快照则回放当时状态，不指定则反映当前进行态。线程不存在时 `get_tuple` 返回 `None`，快照退化为空。

快照返回的 `next` 是待执行任务名列表，挂起线程指向被中断节点，已完成线程为空；`interrupts` 列出待回答中断，`values` 为当前状态键值。查询历史版本可在 config 里带 checkpoint_id，`live` 随之关闭；状态查询接口不触发节点执行，只读检查点。多子图场景按命名空间递归取各层快照，`subgraphs` 控制是否展开嵌套任务。

检查点元组的抽象基类只定义接口。

**`site_packages/langgraph/checkpoint/base/__init__.py · 第 270–283 行`（真实源码）**

```python
    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        """Fetch a checkpoint tuple using the given configuration.

        Args:
            config: Configuration specifying which checkpoint to retrieve.

        Returns:
            The requested checkpoint tuple, or `None` if not found. Its
                `pending_writes` must be in `writes_sort_key` order.

        Raises:
            NotImplementedError: Implement this method in your custom checkpoint saver.
        """
        raise NotImplementedError
```

`BaseCheckpointSaver.get_tuple` 返回 `CheckpointTuple | None`：按配置取检查点，找不到返回 `None`；`pending_writes` 必须按写入排序键排序。基类方法抛 `NotImplementedError`，内存、SQLite、Postgres 实现各自覆盖。部署换持久化实现时，`get_state` 读到的快照形状不变。

元组里的 `config` 含 thread_id 与 checkpoint_id，`parent_config` 指向上一检查点；`pending_writes` 是崩溃恢复待重放的任务写入。`get_tuple` 按 thread_id 定位线程，指定 checkpoint_id 时取历史版本；找不到线程返回 `None` 而不是抛错，这是状态查询对不存在线程返回空快照的直接原因。

下一超步任务由通道更新派生。

**`site_packages/langgraph/pregel/_algo.py · 第 391–460 行`（真实源码）**

```python
def prepare_next_tasks(
    checkpoint: Checkpoint,
    pending_writes: list[PendingWrite],
    processes: Mapping[str, PregelNode],
    channels: Mapping[str, BaseChannel],
    managed: ManagedValueMapping,
    config: RunnableConfig,
    step: int,
    stop: int,
    *,
    for_execution: bool,
    store: BaseStore | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    manager: None | ParentRunManager | AsyncParentRunManager = None,
    trigger_to_nodes: Mapping[str, Sequence[str]] | None = None,
    updated_channels: set[str] | None = None,
    retry_policy: Sequence[RetryPolicy] = (),
    cache_policy: CachePolicy | None = None,
) -> dict[str, PregelTask] | dict[str, PregelExecutableTask]:
    """Prepare the set of tasks that will make up the next Pregel step.

    Args:
        checkpoint: The current checkpoint.
        pending_writes: The list of pending writes.
        processes: The mapping of process names to PregelNode instances.
        channels: The mapping of channel names to BaseChannel instances.
        managed: The mapping of managed value names to functions.
        config: The `Runnable` configuration.
        step: The current step.
        for_execution: Whether the tasks are being prepared for execution.
        store: An instance of BaseStore to make it available for usage within tasks.
        checkpointer: `Checkpointer` instance used for saving checkpoints.
        manager: The parent run manager to use for the tasks.
        trigger_to_nodes: Optional: Mapping of channel names to the set of nodes
            that are can be triggered by that channel.
        updated_channels: Optional. Set of channel names that have been updated during
            the previous step. Using in conjunction with trigger_to_nodes to speed
            up the process of determining which nodes should be triggered in the next
            step.

    Returns:
        A dictionary of tasks to be executed. The keys are the task ids and the values
        are the tasks themselves. This is the union of all PUSH tasks (Sends)
        and PULL tasks (nodes triggered by edges).
    """
    input_cache: dict[INPUT_CACHE_KEY_TYPE, Any] = {}
    checkpoint_id_bytes = binascii.unhexlify(checkpoint["id"].replace("-", ""))
    null_version = checkpoint_null_version(checkpoint)
    tasks: list[PregelTask | PregelExecutableTask] = []
    # Consume pending tasks
    tasks_channel = cast(Topic[Send] | None, channels.get(TASKS))
    if tasks_channel and tasks_channel.is_available():
        for idx, _ in enumerate(tasks_channel.get()):
            if task := prepare_single_task(
                (PUSH, idx),
                None,
                checkpoint=checkpoint,
                checkpoint_id_bytes=checkpoint_id_bytes,
                checkpoint_null_version=null_version,
                pending_writes=pending_writes,
                processes=processes,
                channels=channels,
                managed=managed,
                config=config,
                step=step,
                stop=stop,
                for_execution=for_execution,
                store=store,
                checkpointer=checkpointer,
                manager=manager,
```

`prepare_next_tasks` 接收检查点、待写列表、节点映射、通道、managed 值、config、步号与停止步号；`for_execution` 区分是准备执行还是只算任务计划；`store`、`checkpointer`、`manager` 为任务执行准备依赖；`updated_channels` 记录本步被写过的通道，`retry_policy`、`cache_policy` 随任务携带。`get_state` 快照里的 `next` 就是这条路径算出的待执行任务；挂起线程的 `next` 指向被中断的节点，恢复后续跑。

任务派生由通道更新触发：节点写入某通道后，订阅该通道的节点进入下一超步；条件边返回的 Send 单独派 push 任务。`for_execution=False` 时只计算计划不落执行，状态查询走这条分支，因此读快照不会产生副作用。停止步号 `stop` 由当前步号推得，用于截断派生链；任务依赖（store、检查点）在准备阶段注入，执行时节点直接取用。

mini 侧流式与同步入口在同一类上。

**`mini_langgraph/graph.py · 第 851–871 行`（mini 内核）**

```python
    def stream(self, input: Any, config: dict | None = None, *, context: Any = None,
               stream_mode: Any = "updates", recursion_limit: int | None = None, **kwargs):
        modes, single = self._modes(stream_mode)
        for ev in self._execute(input, config or {}, context, recursion_limit):
            if ev[0] == "__result__":
                continue
            mode, chunk = ev
            if mode not in modes:
                continue
            if single:
                yield chunk
            else:
                yield (mode, chunk)

    def invoke(self, input: Any, config: dict | None = None, *, context: Any = None,
               stream_mode: str = "values", recursion_limit: int | None = None, **kwargs) -> dict:
        result = None
        for ev in self._execute(input, config or {}, context, recursion_limit):
            if ev[0] == "__result__":
                result = ev[1]
        return result if result is not None else {}
```

`stream` 先归一化模式（`messages` 模式 mini 不支持，抛 `ValueError`），再遍历 `_execute` 产出的事件，按订阅模式过滤后逐条 yield；`invoke` 遍历同一执行流，只保留 `__result__` 最终结果返回。两种形态共用主循环，差异仅是收集策略。

模式归一化阶段校验订阅集合：mini 支持 values、updates、custom、debug、tasks、checkpoints，`messages` 模式直接抛错；多模式订阅时 chunk 带模式标识。`invoke` 不暴露中间 chunk，中断信息汇总进最终返回值；两段式首跑返回含 `__interrupt__`，resume 输入 `Command(resume=...)` 后从检查点续跑。同步接口封装在 `stream` 之上，状态查询则走检查点读取，不经过执行流。

mini 的状态查询对不存在线程返回空快照。

**`mini_langgraph/graph.py · 第 910–916 行`（mini 内核）**

```python
    def get_state(self, config: dict, *, subgraphs: bool = False) -> StateSnapshot:
        tup = self._tuple_or_raise(config)
        if tup is None:
            cfg = _normalize_config(config)
            return StateSnapshot(values={}, next=(), config=cfg, metadata=None, created_at=None,
                                 parent_config=None, tasks=(), interrupts=())
        return self._snapshot_from_tuple(tup, config)
```

`get_state` 先经 `_tuple_or_raise` 取元组；`None` 时构造空 `StateSnapshot`：`values={}`、`next=()`、`config` 归一化、`metadata=None`，不抛错；存在元组则走 `_snapshot_from_tuple` 还原待执行任务与中断。这正是快照里“不存在线程 `values_keys: []`、`next: []`”的来源。

待执行任务从检查点的 `pending_tasks` 还原成 `PregelTask`，中断列表挂在任务上；`values` 深拷贝检查点通道值，避免外部修改污染账本。带检查点的图未传 thread_id 时，`_tuple_or_raise` 阶段直接报错；无检查点的图调用状态查询同样抛错，要求编译时接入 saver。空快照与已完成快照的区别在 `values` 是否为空、`next` 是否为空列表。

### 四、动手验证

对应 demo 为 `demos/demo_26_deploy_shapes.py`，快照为 `outputs/expected/demo_26_deploy_shapes.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_26
```

四种形态实测结果：

| 形态 | 返回形状（mini 与真实一致） |
| --- | --- |
| 同步 invoke（无中断） | 返回键 `['amount', 'decision', 'draft']`；`decision: auto-approved`；`draft: 条款复核预算 12000 元` |
| 两段式 start | `{"interrupt": {"action": "approve", "amount": 12000.0}, "status": "interrupted", "thread_id": "flow-1"}` |
| 两段式 resume | `{"decision": "review:approve", "result_keys": ["amount", "decision", "draft"], "status": "done"}` |
| updates 流式 | 3 条事件：`intake` 写 `[draft]`、`review` 写 `[decision]`、`finalize` 写 `[draft]` |
| 状态查询·挂起线程 | `interrupts: 1`、`next: ['review']`、`values_keys` 三键 |
| 状态查询·已完成线程 | `interrupts: 0`、`next: []`、`values_keys` 三键 |
| 状态查询·不存在线程 | `interrupts: 0`、`next: []`、`values_keys: []` |

真实侧对照：同步键、start 状态、resume 状态、事件条数、挂起 `next` 全部对齐（`same 同步键/start 状态/resume 状态/事件条数/挂起 next: True`）。

接口封装要点：`start` 首跑 invoke，返回里含 `__interrupt__` 即判 interrupted，取出中断值与 thread_id；`resume` 带同一 thread_id 调 `invoke(Command(resume=decision), cfg)`。两段式的幂等与并发：同一 thread_id 重复 resume 应识别为已完成或重复提交，外部审批动作要先确认幂等；并发请求同一挂起线程时，检查点串行化写入，避免两个 resume 交错把状态写乱。`thread_id` 是会话主键，换 id 等于新线程，挂起状态不可续跑。

与托管平台的关系：以上是图内核的函数级接口；LangGraph Platform/Server 在此之上提供 HTTP 端点、任务调度、持久化与鉴权，部署形态映射到 HTTP 路由与 SSE 推送。平台侧具体 API 以官方文档为准，本章不展开未核实接口。

接口封装要点补充：状态查询接口对挂起、完成、不存在三类线程分别返回可区分的快照，前端据此渲染审批状态；同一 thread_id 的两次并发 resume 由检查点串行化写入，封装层应识别重复提交并返回当前状态，而不是再次触发外部审批动作。会话主键不可变：换 id 即新线程，挂起状态不可迁移；跨设备恢复同一流程必须沿用原 thread_id。流式 SSE 行只保留节点名与更新键，大段状态值不下推前端，需要细节再走状态查询接口补取。

四种形态的接口契约对齐：同步与两段式最终都返回状态字典，键集合一致；流式事件按节点逐条产出，事件数等于执行节点数；状态查询只读不触发执行。两段式首跑返回中断值与 thread_id，恢复输入 `Command(resume=...)`，挂起线程的 `next` 指向被中断节点；不存在线程返回空快照，不抛错。封装层按下游场景选入口，业务图只编译一次，不在接口层复制节点逻辑。

快照实测对照：同步返回三键，`decision` 为自动审批结论；start 返回 interrupted 与中断载荷，resume 返回 done 与最终三键；updates 流三行分别对应三个节点；挂起线程 `interrupts=1`、`next=[review]`，已完成线程 `interrupts=0`、`next=[]`，不存在线程 `values_keys=[]`。真实 1.3.6 各形态状态、事件条数与 next 列表与 mini 对齐。

小实验（不改快照）：对已完成的 `flow-1` 再次 resume，观察返回状态是否仍为 done；再用一个新 thread_id 查状态，确认 `values_keys` 为空。

包装成对外接口时，建议把 thread_id 的生成与校验放在接口层：同一会话的多次请求共用同一个 thread_id，跨用户不得复用，否则会把别人的挂起状态当成自己的上下文恢复出来。

### 五、自测题与答案

1. 同步 `invoke` 返回的状态键集合是什么？审批流图里 `decision` 与 `draft` 取什么值？
答：返回键 `['amount', 'decision', 'draft']`；无中断时 `decision: auto-approved`，`draft: 条款复核预算 12000 元`。

2. 两段式 API 的 start 与 resume 各做什么？resume 传入什么？
答：start 首跑执行到 `interrupt` 挂起，返回中断值、状态 interrupted 与 thread_id；resume 带同一 thread_id 调 `invoke(Command(resume=决策值), cfg)`，从断点续跑，返回 status done 与最终状态键。

3. updates 流式模式下每条事件的形状是什么？demo 共几条、分别来自哪些节点？
答：每块 `{节点名: 更新键值}`；共 3 条：`intake` 写 `[draft]`、`review` 写 `[decision]`、`finalize` 写 `[draft]`，可逐条封装成 SSE 行。

4. 查询一个不存在的线程时 `get_state` 返回什么？会抛错吗？
答：不抛错。返回空快照：`values={}`、`next=()`、`metadata=None`；快照表现为 `values_keys: []`、`next: []`、`interrupts: 0`。

5. 两段式接口在并发与幂等上要注意什么？
答：同一 thread_id 重复 resume 要识别为已完成或重复提交，外部动作先确认幂等；并发请求同一挂起线程时依赖检查点串行写入，避免两个 resume 交错写乱状态；换 thread_id 等于新线程，挂起状态不可续跑。

## 第 27 章 性能与成本

Agent 图的成本不在“跑一次多快”，而在确定可算的账本：调了几次检索、扇出了几个节点、上下文塞了多少字、存了多少检查点、模型被调用几轮。本章只用确定计数，不打印真实耗时：对比串行、Send 并行、缓存去重三种检索实现的调用账本，估算文本预算与 token 口径，盘点检查点存储，并给出成本公式与降本顺序。

### 一、本章目标与前置

本章目标：第一，用确定计数对比三种实现——串行单节点内循环检索、Send 扇出并行节点、缓存命中去重——在节点执行次数、检索调用次数、去重文档数上的差异；第二，理解文本预算口径：截断字数与两种 token 估算方式（字符口径、折半口径）；第三，盘点检查点账本：多次 invoke 后检查点条数、状态键数与状态大小，判断何时该裁剪；第四，掌握成本公式与降本优先级：少调用优先于短上下文，短上下文优先于少扇出。

前置：已学 Send 并行派发（第 4、19 章）、通道 reducer（第 1 章）、检查点（第 6 章）。本章不测量墙钟耗时——离线环境无独显、并发收益不可比；所有结论来自计数账本。注意扇出不是免费午餐：并行节点数放大的同时，检索调用、上下文拼装与检查点写入都随之放大，必须用账本而非直觉判断收益。

成本账本的三类计数要分清：调用次数（检索、模型、外部工具）是直接成本主项；节点执行次数决定编排与归并开销；上下文与检查点体积决定每步序列化与存储成本。离线演示不计时耗，是因为线程调度与 GIL 会让单次耗时不稳定；确定计数在任何环境都可复现，适合做版本间对比。降本判断先看调用次数是否可压，再看上下文能否裁短，最后才考虑并行宽度调整。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 调用账本 | 对检索次数、节点执行次数、去重文档数、模型调用次数做确定计数；离线替代耗时压测 | demos/demo_27_perf_cost.py |
| Send 扇出 | 条件边返回 `Send` 列表，把同一节点派发给多个任务并行执行；节点数随查询数放大 | mini_langgraph/graph.py ↔ langgraph/pregel/_algo.py |
| 缓存去重 | 同一查询重复发起时命中缓存，不再回落检索；用空间换检索调用次数 | 节点内逻辑，demo 闭包实现 |
| 文本预算 | 送入模型前的字数上限；截断后按字符口径与折半口径两种方式估算 token | demos/demo_27_perf_cost.py |
| 检查点账本 | N 次 invoke 后统计检查点条数、状态键数与序列化大小；判断是否需要裁剪历史 | mini_langgraph/checkpointer.py ↔ langgraph/checkpoint/memory/__init__.py |
| apply_writes | 把同一超步各任务的写入按排序键归并到通道，返回本步被更新的通道集合 | mini_langgraph/graph.py ↔ langgraph/pregel/_algo.py |
| Topic 通道 | 发布订阅式通道：可累积或每超步清空；任务间消息分发用它，避免写进单写业务字段 | mini_langgraph/channels.py ↔ langgraph/channels/topic.py |
| 成本公式 | 成本 ≈ 输入输出 token × 对应单价 + 调用次数相关成本；降本顺序为少调用、短上下文、少扇出 | 工程概念，无对应模块 |

### 三、真实源码逐段讲解

本步写入归并是扇出与 reducer 的交汇点。`apply_writes` 把同超步任务的写入折叠进通道。

**`site_packages/langgraph/pregel/_algo.py · 第 233–302 行`（真实源码）**

```python
def apply_writes(
    checkpoint: Checkpoint,
    channels: Mapping[str, BaseChannel],
    tasks: Iterable[WritesProtocol],
    get_next_version: GetNextVersion | None,
    trigger_to_nodes: Mapping[str, Sequence[str]],
) -> set[str]:
    """Apply writes from a set of tasks (usually the tasks from a Pregel step)
    to the checkpoint and channels, and return managed values writes to be applied
    externally.

    Args:
        checkpoint: The checkpoint to update.
        channels: The channels to update.
        tasks: The tasks to apply writes from.
        get_next_version: Optional function to determine the next version of a channel.
        trigger_to_nodes: Mapping of channel names to the set of nodes that can be triggered by updates to that channel.

    Returns:
        Set of channels that were updated in this step.
    """
    # sort tasks on path, to ensure deterministic order for update application
    tasks = sorted(tasks, key=lambda t: writes_sort_key(task_path_str(t.path)))
    # if no task has triggers this is applying writes from the null task only
    # so we don't do anything other than update the channels written to
    bump_step = any(t.triggers for t in tasks)

    # update seen versions
    for task in tasks:
        checkpoint["versions_seen"].setdefault(task.name, {}).update(
            {
                chan: checkpoint["channel_versions"][chan]
                for chan in task.triggers
                if chan in checkpoint["channel_versions"]
            }
        )

    # Find the highest version of all channels
    if get_next_version is None:
        next_version = None
    else:
        next_version = get_next_version(
            (
                max(checkpoint["channel_versions"].values())
                if checkpoint["channel_versions"]
                else None
            ),
            None,
        )

    # Consume all channels that were read
    for chan in {
        chan
        for task in tasks
        for chan in task.triggers
        if chan not in RESERVED and chan in channels
    }:
        if channels[chan].consume() and next_version is not None:
            checkpoint["channel_versions"][chan] = next_version

    # Group writes by channel
    pending_writes_by_channel: dict[str, list[Any]] = defaultdict(list)
    for task in tasks:
        for chan, val in task.writes:
            if chan in (
                NO_WRITES,
                PUSH,
                RESUME,
                INTERRUPT,
                RETURN,
```

函数先按任务路径排序键排序，保证归并顺序确定；`bump_step` 判断是否有任务带触发器（纯输入任务不算）。随后遍历任务更新 `versions_seen`，再把每条写入分发到对应通道；被写过的通道集合作为返回值，供下一步派生任务。并行扇出时多个任务写同一 reducer 列表通道，归并顺序由这个排序保证，结果可重复。成本视角：每个任务的写入都要落通道并参与检查点序列化，扇出越大，这一步的归并与存储开销越高。

版本号记录每个通道被写过的任务版本，检查点据此做增量与冲突判断；写入分发到通道后，通道 reducer 折叠新值。单写通道同超步多写会触发冲突错误，reducer 通道按顺序折叠。成本上，归并本身是纯内存操作，真正开销在后续的检查点序列化与上下文拼装；扇出宽度增加时，这两项随任务数线性增长，需要在账本里一并计入。

Send 派发的任务在准备阶段单独构造。

**`site_packages/langgraph/pregel/_algo.py · 第 938–1007 行`（真实源码）**

```python
def prepare_push_task_send(
    task_path: tuple[str, tuple],
    # (PUSH, parent task path)
    task_id_checksum: str | None,
    *,
    checkpoint: Checkpoint,
    checkpoint_id_bytes: bytes,
    pending_writes: list[PendingWrite],
    channels: Mapping[str, BaseChannel],
    managed: ManagedValueMapping,
    config: RunnableConfig,
    step: int,
    stop: int,
    for_execution: bool,
    store: BaseStore | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    manager: None | ParentRunManager | AsyncParentRunManager = None,
    cache_policy: CachePolicy | None = None,
    retry_policy: Sequence[RetryPolicy] = (),
    parent_ns: str,
    task_id_func: _TaskIDFn,
    processes: Mapping[str, PregelNode],
) -> PregelTask | PregelExecutableTask | None:
    if len(task_path) == 2:
        # SEND tasks, executed in superstep n+1
        # (PUSH, idx of pending send)
        idx = cast(int, task_path[1])
        if not channels[TASKS].is_available():
            return
        sends: Sequence[Send] = channels[TASKS].get()
        if idx < 0 or idx >= len(sends):
            return
        packet = sends[idx]
        if not isinstance(packet, Send):
            logger.warning(
                f"Ignoring invalid packet type {type(packet)} in pending sends"
            )
            return

        if packet.node not in processes:
            logger.warning(f"Ignoring unknown node name {packet.node} in pending sends")
            return
        # find process
        proc = processes[packet.node]
        proc_node = proc.node
        if proc_node is None:
            return
        # create task id
        triggers = PUSH_TRIGGER
        checkpoint_ns = (
            f"{parent_ns}{NS_SEP}{packet.node}" if parent_ns else packet.node
        )
        task_id = task_id_func(
            checkpoint_id_bytes,
            checkpoint_ns,
            str(step),
            packet.node,
            PUSH,
            str(idx),
        )
    else:
        logger.warning(f"Ignoring invalid PUSH task path {task_path}")
        return
    configurable = config.get(CONF, {})
    task_checkpoint_ns = f"{checkpoint_ns}:{task_id}"
    # we append False to the task path to indicate that a call is not being made
    # so we should return interrupts from this task
    translated_task_path = (*task_path[:3], False)
    metadata = {
        "langgraph_step": step,
```

`prepare_push_task_send` 处理 `(PUSH, pending_send 下标)` 路径：先判断路径长度为 2，从 `TASKS` 通道取 Send 列表，下标越界或通道不可用则返回；取出对应 `packet`，再按任务依赖准备执行环境。每个 Send 生成一个独立可执行任务，节点执行次数随 Send 数量线性放大——这就是并行账本里节点数从 1 变 4 的源码落点。任务间输入由 Send 负载直接给出，不经过状态 schema 折叠。

Send 负载是该任务的私有输入，不写入共享状态通道；任务结果再经 reducer 汇总。同一节点被多个 Send 派发时，每个任务持有独立负载，并行执行互不覆盖。成本上，任务数等于 Send 数，检索与模型调用按任务放大；若多个 Send 查同一查询，应在进入扇出前合并查询或加缓存，避免重复调用。TASKS 通道只承载派发指令，不存业务数据。

任务并发调度在 runner 的 `tick` 里。

**`site_packages/langgraph/pregel/_runner.py · 第 184–253 行`（真实源码）**

```python
    def tick(
        self,
        tasks: Iterable[PregelExecutableTask],
        *,
        reraise: bool = True,
        timeout: float | None = None,
        retry_policy: Sequence[RetryPolicy] | None = None,
        get_waiter: Callable[[], concurrent.futures.Future[None]] | None = None,
        schedule_task: Callable[
            [PregelExecutableTask, int, Call | None],
            PregelExecutableTask | None,
        ],
    ) -> Iterator[None]:
        tasks = tuple(tasks)
        futures = FuturesDict(
            callback=weakref.WeakMethod(self.commit),
            event=threading.Event(),
            should_stop=partial(
                _should_stop_others, handled_exception_ids=self._handled_exception_ids
            ),
            future_type=concurrent.futures.Future,
        )
        # give control back to the caller
        yield
        # fast path if single task with no timeout and no waiter
        if len(tasks) == 0:
            return
        elif len(tasks) == 1 and timeout is None and get_waiter is None:
            t = tasks[0]
            scheduled_error_handler = False
            try:
                run_with_retry(
                    t,
                    retry_policy,
                    configurable={
                        CONFIG_KEY_CALL: partial(
                            _call,
                            weakref.ref(t),
                            retry_policy=retry_policy,
                            futures=weakref.ref(futures),
                            schedule_task=schedule_task,
                            submit=self.submit,
                        ),
                    },
                )
                self.commit(t, None)
            except Exception as exc:
                self.commit(t, exc)
                if (
                    not isinstance(exc, GraphBubbleUp)
                    and self._should_route_to_error_handler(t)
                    and self.schedule_error_handler is not None
                ):
                    self._handled_exception_ids.add(id(exc))
                    if handler_task := self.schedule_error_handler(t, exc):
                        tasks = (handler_task,)
                        scheduled_error_handler = True
                        # Continue to the regular scheduling path for handler execution.
                if reraise and futures:
                    if id(exc) not in self._handled_exception_ids:
                        # will be re-raised after futures are done
                        fut: concurrent.futures.Future = concurrent.futures.Future()
                        fut.set_exception(exc)
                        futures.done.add(fut)
                        futures.failed.add(fut)
                elif reraise and id(exc) not in self._handled_exception_ids:
                    # let the caller stream this task's result before it raises
                    yield
                    if tb := exc.__traceback__:
                        while tb.tb_next is not None and any(
```

`tick` 先把任务元组化，构造 `FuturesDict`（带提交回调与停止事件），先让出一次控制权；零任务直接返回；单任务且无超时无等待者走快速路径同步执行，多任务则并发调度并挂起等待完成。重试策略随任务携带，失败由错误处理路由。成本视角：并发只改变执行时序，不减少检索调用与模型调用；扇出收益来自等待重叠，不来自调用次数减少。

`FuturesDict` 按任务 id 管理 future，提交回调在任务完成时触发，停止事件在出现已处理异常时终止其余任务；快速路径避免单任务进入线程池的开销。并发调度不合并外部调用，每个任务仍独立发起检索与模型请求。判断并行是否划算，要看等待重叠能否抵消额外的编排、序列化与上下文拼装成本；离线账本只计数，墙钟收益需在目标环境实测。

发布订阅通道的累积语义在 Topic 上。

**`site_packages/langgraph/channels/topic.py · 第 21–90 行`（真实源码）**

```python
class Topic(
    Generic[Value],
    BaseChannel[Sequence[Value], Value | list[Value], list[Value]],
):
    """A configurable PubSub Topic.

    Args:
        typ: The type of the value stored in the channel.
        accumulate: Whether to accumulate values across steps. If `False`, the channel will be emptied after each step.
    """

    __slots__ = ("values", "accumulate")

    def __init__(self, typ: type[Value], accumulate: bool = False) -> None:
        super().__init__(typ)
        # attrs
        self.accumulate = accumulate
        # state
        self.values = list[Value]()

    def __eq__(self, value: object) -> bool:
        return isinstance(value, Topic) and value.accumulate == self.accumulate

    @property
    def ValueType(self) -> Any:
        """The type of the value stored in the channel."""
        return Sequence[self.typ]  # type: ignore[name-defined]

    @property
    def UpdateType(self) -> Any:
        """The type of the update received by the channel."""
        return self.typ | list[self.typ]  # type: ignore[name-defined]

    def copy(self) -> Self:
        """Return a copy of the channel."""
        empty = self.__class__(self.typ, self.accumulate)
        empty.key = self.key
        empty.values = self.values.copy()
        return empty

    def checkpoint(self) -> list[Value]:
        return self.values

    def from_checkpoint(self, checkpoint: list[Value]) -> Self:
        empty = self.__class__(self.typ, self.accumulate)
        empty.key = self.key
        if checkpoint is not MISSING:
            if isinstance(checkpoint, tuple):
                # backwards compatibility
                empty.values = checkpoint[1]
            else:
                empty.values = checkpoint
        return empty

    def update(self, values: Sequence[Value | list[Value]]) -> bool:
        updated = False
        if not self.accumulate:
            updated = bool(self.values)
            self.values = list[Value]()
        if flat_values := tuple(_flatten(values)):
            updated = True
            self.values.extend(flat_values)
        return updated

    def get(self) -> Sequence[Value]:
        if self.values:
            return list(self.values)
        else:
            raise EmptyChannelError

```

`Topic` 泛型持有类型与 `accumulate` 标志：`accumulate=False` 时每超步清空，只保留本步写入；`True` 时跨超步累积。`ValueType` 是序列，`UpdateType` 为单值或列表。任务间分发的消息走 Topic，而不是写进业务单写字段，避免并行写冲突。成本上，Topic 不清空会持续占内存，长链路任务要按步清理。

通道默认值与累积策略影响状态体积：每步清空的 Topic 只占一个超步的内存，累积型则随链路变长；检查点会序列化通道当前值，Topic 残留消息会直接放大每步落盘体积。任务间临时消息用完即清，长期数据进 store；评测与扇出场景下，多路结果汇总到 reducer 列表通道，Topic 仅承担临时分发。

mini 侧 reducer 与 Topic 通道对照。

**`mini_langgraph/channels.py · 第 78–115 行`（mini 内核）**

```python
class BinaryOperatorAggregate(BaseChannel):
    """带 reducer 的通道：``value = reducer(value, new)``；首次写入直接取新值（不对空值调用 reducer）。"""

    def __init__(self, typ: Any = None, operator: Callable[[Any, Any], Any] | None = None):
        super().__init__(typ)
        self.operator = operator
        if operator is None:
            raise ValueError("BinaryOperatorAggregate requires an operator (reducer).")

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        cur = self.value
        for v in values:
            if cur is MISSING:
                cur = v
            else:
                cur = self.operator(cur, v)
        self.value = cur
        self.version += 1
        return True


class Topic(BaseChannel):
    """列表追加通道（真实侧 Topic 默认 accumulate=False：只保留一个超步内的写入；mini 简化为累积，见 mini_deltas）。"""

    def __init__(self, typ: Any = None, accumulate: bool = True):
        super().__init__(typ)
        self.accumulate = accumulate

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        base = list(self.value) if (self.value is not MISSING and self.accumulate) else []
        base.extend(values)
        self.value = base
        self.version += 1
        return True
```

`BinaryOperatorAggregate.update` 空值首写直取新值，否则逐条算子折叠；`Topic.update` 在 `accumulate=True` 时把新值 extend 进基础列表，否则每步重置为新值。mini Topic 默认为累积简化版，与真实侧默认 `accumulate=False` 有差异，属已知口径。

mini 侧 Send 任务的派发落点。

**`mini_langgraph/graph.py · 第 517–533 行`（mini 内核）**

```python
    def _targets_from(self, target: Any, task_label: str = "pregel_pull") -> list[_Task]:
        """把 Command.goto 的取值转成任务列表。"""
        items = _goto_items(target)
        tasks: list[_Task] = []
        for item in items:
            if isinstance(item, Send):
                tasks.append(self._new_task(item.node, item.arg, label="pregel_push"))
            elif isinstance(item, str):
                if item == END:
                    continue
                if item not in self.nodes and item != START:
                    raise InvalidUpdateError(f"Command.goto target {item!r} not found in graph.")
                if item != START:
                    tasks.append(self._new_task(item, None, label=task_label))
            else:
                raise InvalidUpdateError(f"Invalid goto target: {item!r}")
        return tasks
```

`_targets_from` 遍历 `goto` 取值：遇到 `Send` 就用其负载构造 `pregel_push` 任务，遇到普通节点名构造 pull 任务；每个 Send 独立成任务。并行账本里 3 条查询对应 3 个 `pwork` 任务，加上 `fan` 节点共 4 次节点执行，与快照一致。

### 四、动手验证

对应 demo 为 `demos/demo_27_perf_cost.py`，快照为 `outputs/expected/demo_27_perf_cost.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_27
```

三种检索实现的调用账本（mini 与真实 1.3.6 对齐）：

| 实现 | 节点执行次数 | 检索调用次数 | 去重文档数 | 文档键集合 |
| --- | --- | --- | --- | --- |
| 串行（单节点内循环 3 查询） | 1 | 3 | 4 | d_alum、d_bom、d_harness、d_pred |
| Send 并行（fan 扇出 3 个 pwork） | 4 | 3 | 4 | d_alum、d_bom、d_harness、d_pred |
| 缓存去重（同一查询重复 3 次） | 1 | 1 | 1 | d_harness |

账本解读：并行没有减少检索调用（仍是 3 次），只把节点执行次数从 1 放大到 4；缓存把重复查询的检索调用压到 1 次、去重文档压到 1 篇。文档集合相同说明并行归并结果确定，没有丢文档或重复累加。

文本预算：串行图拼装的全文截断前 227 字，截断到 120 字后为 120 字；token 估算字符口径为 120，折半口径（中文近似 2 字 1 token）为 60。两种口径只是估算，真实 token 数以模型分词器为准。

检查点账本：3 次 invoke 后，mini 存 6 条检查点、真实存 9 条（差异 3，两侧已知口径：mini 每轮 2 条、真实每轮 3 条）；状态键数 2、序列化大小 29 字符，两侧一致。长链路或多轮对话累积后，检查点条数与状态大小持续增长，需要按线程裁剪历史或换带 TTL 的持久化实现；状态里塞大段检索文本会直接放大每步序列化体积。

模型账本：脚本化模型 3 轮调用，`model_calls: 3`、`seen_turns: 3`、`input_messages: 3`，每轮一条输入消息。

成本公式与降本顺序：单次成本 ≈ 输入 token × 输入单价 + 输出 token × 输出单价，另加调用次数相关的固定开销；降本优先级依次为——少调用（缓存、去重、减少无效轮次）> 短上下文（截断、压缩检索片段、剔除历史冗余）> 少扇出（合并查询、控制并行宽度）。原因是调用次数与输入 token 是成本主项，扇出只改善等待不减少调用。

检查点裁剪：长对话或多轮任务累积后，检查点条数与状态体积持续增长，应按线程保留最近 N 步或按 TTL 清理历史；状态里塞大段检索文本会放大每步序列化体积，临时片段用完即从状态移除。token 估算只是预算口径，真实消耗以模型分词器为准；缓存命中不仅省检索调用，也避免重复拼装相同上下文。降本先压调用次数：缓存与去重命中率、无效轮次是最直接的观测指标，其次才是上下文长度与并行宽度。

小实验（不改快照）：把并行查询数从 3 加到 4，观察节点执行次数是否变为 5、检索调用是否仍为查询数；再把缓存开关关掉，确认缓存版检索调用回到 3 次。

### 五、自测题与答案

1. 串行、Send 并行、缓存去重三种实现的节点执行次数、检索调用次数、去重文档数各是多少？
答：串行 1 节点 / 3 检索 / 4 文档；并行 4 节点 / 3 检索 / 4 文档；缓存 1 节点 / 1 检索 / 1 文档（d_harness）。

2. Send 并行有没有减少检索调用？节点数为什么放大？
答：没有，检索调用仍是 3 次。每个 Send 独立构造一个可执行任务，3 条查询派生 3 个 `pwork` 任务，加 `fan` 节点共 4 次节点执行；并行只重叠等待，不减少调用。

3. 文本预算的两种 token 估算口径是什么？120 字截断后各是多少？
答：字符口径按字数计，折半口径按中文近似 2 字 1 token 折半。截断后 120 字：字符口径 120，折半口径 60；真实 token 以模型分词器为准。

4. 3 次 invoke 后检查点账本是多少？mini 与真实条数为何不同？
答：mini 6 条、真实 9 条，差异 3；状态键数 2、序列化 29 字符两侧一致。差异来自每轮落盘条数口径：mini 每轮 2 条、真实每轮 3 条，属已知实测差异。

5. 成本公式与降本优先级是什么？
答：成本 ≈ 输入 token × 输入单价 + 输出 token × 输出单价 + 调用次数相关开销。降本顺序：少调用（缓存去重、减少轮次）> 短上下文（截断、压缩片段）> 少扇出（合并查询、控制并行宽度）。

# 第六篇 综合与求职

前五篇把 LangGraph 的状态通道、边与条件路由、checkpointer、interrupt、store、流式与工具节点逐一拆开讲完。本篇把这些能力收拢到一张真实业务图里：先复盘一个合同/成本条款问答闭环，再归纳四类典型故障的现象、根因、修复与预防，随后与手写管道及其它编排框架做横向对比，最后沉淀为面试可直接复述的表达与手写题。读者应在本篇结束时，既能独立画完整张图，也能在被追问“为什么上图、什么时候不上图、出错怎么查”时给出有源码依据的回答。

## 第 28 章 综合案例

本章用一张合同/成本条款问答图把前面所有核心机制串成闭环：含糊问题先 interrupt 澄清，改写后由条件边 Send 扇出两路并行检索，打分不够先宽口径补查一次，仍不足走兜底答案，成稿后再 interrupt 人工审批，批准收口、驳回则修订后再审。同一个图、同一个 `InMemorySaver` 上跑三条线程，分别演示批准、驳回修订、低分兜底三种结局。

### 一、本章目标与前置

本章目标有三：第一，把澄清、改写、并行检索、打分补查、引用生成、人工审批、驳回修订这七个阶段在一张 `StateGraph` 上打通，看清每一段状态如何流入下一段；第二，验证 reducer 去重、条件边收口、interrupt 两段式恢复在真实闭环里的配合方式；第三，对照 mini 与真实 langgraph，确认同一套图结构在两侧的最终答案、`approved` 字段、`docs` 列表与 `insufficient` 标志逐字对齐。

前置知识包括：`StateGraph` 的状态定义与 `Annotated[list, reducer]` 通道；条件边与 `Send` 的扇出规则；`interrupt()` 抛 `GraphInterrupt` 后用 `Command(resume=...)` 恢复；checkpointer 必须配合 `thread_id` 才能保留挂起上下文；`Command(update=..., goto=...)` 可以同时写状态并跳转。读者可先回看第 4、6、8 章对应机制，再进入本章。

案例场景取自成本工程部日常：用户问“这个件涨价多少”，问题缺少料号或品类，图先要求补充；拿到品类后补全查询，分别走 BM25 关键词检索与向量检索两路；打分低于阈值先宽口径补查一次；证据仍不足时生成兜底话术；成稿交人工审批，通过则结束，驳回则带修订标记回炉再审。快照中三条线程的输出、分数、文档键名与审批结论均为离线实测结果，可直接对照。

状态契约上，`ContractState` 共十二个字段：`query` 原始问题、`category` 澄清品类、`rewritten` 改写查询、`q` 扇出载荷、`docs` 去重文档列表、`scores` 文档分数、`answer` 成稿、`approved` 审批结论、`insufficient` 证据不足标志、`revision` 修订次数、`rounds` 补查轮次、`logs` 阶段日志。其中 `docs` 挂 `merge_docs` 去重 reducer，`logs` 挂 `operator.add` 累加 reducer；其余字段为单值通道，同一步只允许一次写入。图里有两处 interrupt：`clarify` 等待品类补充，`approval` 等待批准或驳回；两处都依赖同一套 checkpointer 把挂起状态落盘。理解这条字段清单，是看懂后面节点返回值与快照日志的前提。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| clarify 澄清中断 | 节点发现问题缺少品类时调用 `interrupt()` 挂起，把待补充信息以载荷形式回给调用方，恢复后拿到用户补充的品类写入状态 | mini `types.py` / 真实 `langgraph/types.py` |
| Command | 节点返回值里的控制指令，`update` 写状态、`goto` 跳转目标；`resume` 仅作为 invoke/stream 输入用于唤醒挂起任务 | mini `types.py` / 真实 `langgraph/types.py` |
| Send | 条件边路径返回的动态派发对象，每个 Send 生成一个独立任务，携带自己的载荷，是并行 map-reduce 的基础 | mini `types.py` / 真实 `langgraph/types.py` |
| 去重 reducer | `merge_docs(a, b)` 按文档 key 合并两路检索结果，同键以后写覆盖，避免并行检索把同一篇文档写两次 | mini `graph.py` 通道层 / 真实 `langgraph/channels/binop.py` |
| 条件边路由 | `grade_router` 根据 `insufficient` 与补查次数决定去 `supplement` 补查还是去 `cite` 成稿 | mini `graph.py` / 真实 `langgraph/graph/state.py` |
| checkpointer 线程 | 挂起与恢复的上下文按 `thread_id` 隔离，三条线程各存各的 checkpoint，互不串状态 | mini `checkpointer.py` / 真实 `langgraph/checkpoint/memory/__init__.py` |
| 补查收口 | 低分先宽口径检索一次，`rounds` 计数；超过一次仍不足则不再补查，直接走兜底，避免检索节点无限循环 | 本案例图逻辑 / 真实 `langgraph/pregel/_loop.py` 超步机制 |
| 审批闭环 | `approval` 节点 interrupt 等待批准/驳回；驳回返回 `Command(update={"approved": False}, goto="revise")`，修订后回到 `cite` 重新成稿 | 本案例图逻辑 / 真实 `langgraph/types.py` |

### 三、真实源码逐段讲解

先看真实侧 interrupt 载荷的类型定义。`Interrupt` 是挂起时回传调用方、也是恢复时定位断点的对象，核心字段是 `value` 与 `id`：`value` 装业务载荷（待澄清问题、待审批草稿），`id` 是断点标识，恢复时可按 id 定向唤醒；`response_schema` 用于约束恢复值的类型或 JSON Schema。

**`site_packages/langgraph/types.py · 第 663–711 行`（真实源码）**

```python
class Interrupt(Generic[ResponseT]):
    """Information about an interrupt that occurred in a node.

    !!! version-added "Added in version 0.2.24"

    !!! version-changed "Changed in version v0.4.0"
        * `interrupt_id` was introduced as a property

    !!! version-changed "Changed in version v0.6.0"

        The following attributes have been removed:

        * `ns`
        * `when`
        * `resumable`
        * `interrupt_id`, deprecated in favor of `id`
    """

    value: Any
    """The value associated with the interrupt."""

    id: str
    """The ID of the interrupt. Can be used to resume the interrupt directly."""

    response_schema: type[ResponseT] | dict[str, Any] | None = None
    """Schema for the value expected when resuming this interrupt, if the graph provided one.

    A surfaced interrupt carries JSON Schema (a `dict`); `type[ResponseT]` records the
    Python type at construction so `Interrupt[Decision]` is meaningful to type checkers."""

    def __init__(
        self,
        value: Any,
        id: str = _DEFAULT_INTERRUPT_ID,
        *,
        response_schema: type[ResponseT] | dict[str, Any] | None = None,
        **deprecated_kwargs: Unpack[DeprecatedKwargs],
    ) -> None:
        self.value = value
        self.response_schema = response_schema

        if (
            (ns := deprecated_kwargs.get("ns", MISSING)) is not MISSING
            and (id == _DEFAULT_INTERRUPT_ID)
            and (isinstance(ns, Sequence))
        ):
            self.id = xxh3_128_hexdigest("|".join(ns).encode())
        else:
            self.id = id
```

这段代码里，`value` 与 `id` 是必填字段，`response_schema` 默认 `None`。构造时 `id` 默认取内部常量，只有从已废弃的 `ns` 入参构造时才用 `xxh3_128_hexdigest` 按命名空间算出一个稳定 id；这是历史兼容路径，新代码直接传 `id` 即可。失败路径上，若同一个超步里有多个 interrupt，恢复值需要按 id 对应；若 resume 时找不到对应断点，真实侧会抛 `UnknownInterruptError`。与 mini 的差异是：mini 的 `Interrupt` 只有 `value`、`id`、`response_schema` 三个字段，id 用 `uuid.uuid4().hex`，不保留 `ns` 兼容分支。设计取舍上，把断点标识与业务载荷拆成字段而不是塞在一个 dict 里，是为了让恢复协议可类型检查、可按 id 路由，而不是靠位置猜。

落到本案例：`clarify` 节点把 `{"question": "请补充料号或品类", "query": state["query"]}` 放进 `value`，`approval` 节点把 `{"action": "approve", "draft": state["answer"]}` 放进 `value`；两个断点各自生成唯一 `id`，快照里 `__interrupt__` 数组携带这些对象。恢复时调用方不传 id，引擎按“下一个待回答断点”匹配；若同一超步存在多个挂起点，按 id 显式映射可以避免恢复值发错断点。这个细节在面试追问“多个 interrupt 怎么区分”时可以直接引用。

再看引擎主循环的一个超步如何判定“是否还有任务、是否该中断”。`tick()` 是 Pregel 循环的单次迭代入口，返回布尔值表示是否还需要继续迭代。

**`site_packages/langgraph/pregel/_loop.py · 第 679–740 行`（真实源码）**

```python
    def tick(self) -> bool:
        """Execute a single iteration of the Pregel loop.

        Returns:
            True if more iterations are needed.
        """
        if self._put_checkpoint_error is not None:
            raise self._put_checkpoint_error

        # check if iteration limit is reached
        if self.step > self.stop:
            self.status = "out_of_steps"
            # stream the checkpoint the last step saved, as a tick that runs would
            self._prepare_tasks_and_emit_checkpoint()
            return False

        self._prepare_tasks_and_emit_checkpoint()

        # if no more tasks, we're done
        if not self.tasks:
            self.status = "done"
            return False

        # if there are pending writes from a previous loop, apply them
        if self._reapplies_pending_writes and self.checkpoint_pending_writes:
            self._reapply_writes_to_succeeded_nodes(self.tasks)
            self._resume_error_handlers_if_applicable()

        # before execution, check if we should interrupt
        if self.interrupt_before and should_interrupt(
            self.checkpoint, self.interrupt_before, self.tasks.values()
        ):
            self.status = "interrupt_before"
            raise GraphInterrupt()

        # stop before running the next tasks if a drain was requested. after
        # the breakpoint check: a resume passes the next step's breakpoints,
        # so draining in front of one would skip it. a subgraph that doesn't
        # save as it goes (checkpointer=False, or durability="exit") finishes
        # and its parent drains instead: a resume reruns the parent's node,
        # which would repeat that subgraph's steps, and those of any subgraph
        # the node called before it
        if (
            self.control is not None
            and self.control.drain_requested
            and not (
                self.is_nested
                and (self.checkpointer is None or self.durability == "exit")
            )
        ):
            self.status = "draining"
            return False

        # produce debug output
        self._emit("tasks", map_debug_tasks, self.tasks.values())

        # print output for any tasks we applied previous writes to
        for task in self.tasks.values():
            if task.writes:
                self.output_writes(task.id, task.writes, cached=True)

        return True
```

这段 `tick` 先检查上一轮 checkpoint 写入错误，有则直接抛出；随后比较 `step` 与 `stop`（递归上限换算出的停止步号），超限就置 `out_of_steps` 状态并收尾；接着准备本轮任务并发 checkpoint；任务为空则置 `done` 结束。之后是中断相关分支：`interrupt_before` 静态断点命中则抛 `GraphInterrupt`；`control.drain_requested` 时按是否嵌套、是否挂 checkpointer 决定排空还是继续；最后才输出 tasks 的 debug 事件与上一轮缓存写入。失败路径上，`step > stop` 对应外面看到的 `GraphRecursionError`，任务准备阶段的通道冲突对应 `InvalidUpdateError`。mini 侧对应的是 `graph.py` 中压缩后的超步循环，同样按“准备任务—执行—提交写入—判断是否继续”推进，但没有 drain、缓存重放这些生产分支。设计取舍上，真实引擎把状态机细分到 `done`、`out_of_steps`、`interrupt_before`、`draining` 等状态，是为了流式输出、断点恢复与错误处理都能精确知道图停在哪一步；mini 只保留主路径，便于读懂机制。

最后看 checkpoint 落盘：`InMemorySaver.put` 把一个超步结束后的通道快照、元数据与新版本写入内存存储，并返回带 `checkpoint_id` 的配置。

**`site_packages/langgraph/checkpoint/memory/__init__.py · 第 682–730 行`（真实源码）**

```python
    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        """Save a checkpoint to the in-memory storage.

        This method saves a checkpoint to the in-memory storage. The checkpoint is associated
        with the provided config.

        Args:
            config: The config to associate with the checkpoint.
            checkpoint: The checkpoint to save.
            metadata: Additional metadata to save with the checkpoint.
            new_versions: New versions as of this write

        Returns:
            RunnableConfig: The updated config containing the saved checkpoint's timestamp.
        """
        c = checkpoint.copy()
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"]["checkpoint_ns"]
        values: dict[str, Any] = c.pop("channel_values")  # type: ignore[misc]
        values, commit_transcripts = self._put_transcripts(
            config, checkpoint["id"], values, new_versions
        )
        blobs = {
            (thread_id, checkpoint_ns, k, v): (
                self.serde.dumps_typed(values[k]) if k in values else ("empty", b"")
            )
            for k, v in new_versions.items()
        }
        saved = (
            self.serde.dumps_typed(c),
            self.serde.dumps_typed(get_checkpoint_metadata(config, metadata)),
            config["configurable"].get("checkpoint_id"),  # parent
        )
        commit_transcripts()
        self.blobs.update(blobs)
        self.storage[thread_id][checkpoint_ns][checkpoint["id"]] = saved
        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint["id"],
            }
        }
```

方法入参是 `config`、`checkpoint`、`metadata`、`new_versions`；实现里先拷贝 checkpoint，从 `channel_values` 拆出待持久化的值，经 `_put_transcripts` 提交转录，把新版本对应的 blob 序列化后存入 `blobs`，最终按 `(thread_id, checkpoint_ns, checkpoint_id)` 挂到 `storage` 上，返回值里回填 `checkpoint_id`。失败路径上，序列化失败会抛序列化异常；`config` 缺少 `thread_id` 会在取键时暴露 KeyError。mini 侧的 `put` 结构完全对应，但 id 形如 `ckpt-0001`，不做 blob 转录拆分，直接把 checkpoint dict 整体深拷贝入库。

**`mini_langgraph/checkpointer.py · 第 57–72 行`（mini 内核）**

```python
    def put(self, config: dict, checkpoint: dict, metadata: dict, new_versions: dict) -> dict:
        tid, ns = _thread_key(config)
        n = next(self._seq)
        cp = copy.deepcopy(checkpoint)
        cp["id"] = f"ckpt-{n:04d}"
        cp["ts"] = _now_iso()
        cp["channel_versions"] = dict(new_versions)
        bucket = self.storage.setdefault((tid, ns), {})
        parent_id = config.get("configurable", {}).get("checkpoint_id")
        bucket[cp["id"]] = {
            "checkpoint": cp,
            "metadata": copy.deepcopy(metadata or {}),
            "parent": parent_id,
            "seq": n,
        }
        return {"configurable": {"thread_id": tid, "checkpoint_ns": ns, "checkpoint_id": cp["id"]}}
```

mini 这段里 `_seq` 是自增计数器，`cp["id"]` 与 `cp["ts"]` 在写入时生成，`parent` 记录父 checkpoint id 以支持时间旅行。两侧的共同设计取舍是：checkpoint 按线程隔离、带父链、提交后不可变；差异只在持久化介质与 id 格式，这也是第 29 章“checkpoint 膨胀”统计条数时 mini 每轮存 2 条、真实每轮存 3 条的来源。

回到闭环图本身，三条线程复用同一个编译产物的意义在于：图定义、节点函数与通道 reducer 只装配一次，线程差异全部由配置里的 `thread_id` 与初始输入承载。这与生产形态一致——服务启动时编译一次图，每个会话/请求分配线程标识，checkpointer 按线程累积快照；`revision`、`rounds` 这类计数器只存在于对应线程的状态里，不会跨会话串值。理解“编译一次、按线程运行”这条边界，有助于把案例代码映射到真实部署形态。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_28`。图结构快照给出的节点为 `clarify`、`rewrite`、`fan`、`bm25`、`vector`、`grade`、`supplement`、`cite`、`approval`、`revise` 共 10 个，边序为 `clarify→rewrite→fan→(bm25,vector)→grade→supplement?→cite→approval→END/revise→cite`。

三条线程的实测结果如下（摘自快照 `outputs/expected/demo_28_capstone_contract_qa.txt`）：

| 线程 | 阶段 | docs keys | scores | answer | approved | 备注 |
| --- | --- | --- | --- | --- | --- | --- |
| A | 澄清→检索→批准 | `d_harness`、`d_bom` | `[0.2872, 0.4578]` | 依据 d_harness、d_bom：线束选型：铜价每上涨 10%，低压线 | True | 首跑 step1 未批准，审批恢复后 step2 批准 |
| B | 驳回→修订→再审 | `d_harness`、`d_bom` | `[0.2872, 0.4578]` | 修订版：依据 d_harness、d_bom：线束选型：铜价每上涨 10%，低压线 | True | `revision=1`，logs 多一条 `revise:按驳回意见修订后重新生成` |
| C | 离题→补查→兜底 | `d_alum`、`d_logi`、`d_harness` | `[2.74, 0.2797, 3.2351]` | 依据不足：现有材料无法支撑该结论，建议补充料号后再核价。 | False→True | `insufficient=True`；首轮 max=0.4045，补查后 max=3.2351 仍未解除不足标志 |

线程 C 有一个容易误读的点：补查后分数已经很高，但兜底答案仍出现。原因是 `grade` 里 `insufficient = bool(state.get("insufficient")) or max_score < LOW_SCORE`，一旦置真不会被后续高分自动翻回；这是本案例的业务取舍——首轮检索未命中即标记“证据链存疑”，补查只扩充材料，不改变存疑结论。真实侧对照结果：`same answer`、`same approved`、`same docs`、`same insufficient` 均为 `True`。

三条线程的 step0 快照都是空状态：`answer`、`docs`、`scores`、`logs` 均为空，这是首跑 interrupt 之前通道尚未写入的表现。线程 A 在第一次恢复后进入检索与成稿，第二次恢复才写 `approved=True`；线程 B 经历三次恢复——先补品类、再收到 `reject`、最后收到 `approve`，`revision` 在驳回修订时自增为 1，日志里可以看到第二次 `cite:生成带引用答案` 紧跟在 `revise` 日志之后。线程 C 虽然审批环节仍被恢复为 `approve`，但 `insufficient` 保持 True，最终答案仍是兜底话术，说明审批结论与证据充分性是两个独立字段，审批通过不代表证据链成立。

可自行观察的小实验（不改快照）：把 `LOW_SCORE` 从 `0.45` 调高到 `0.6`，重跑线程 A，观察首轮是否会进入 `supplement`；再把 `grade_router` 里 `rounds < 2` 改为 `< 1`，观察补查是否被取消。改动只在本地实验环境进行，快照文件保持原样。

### 五、自测题与答案

自测题围绕闭环图的状态契约、扇出 reducer、兜底标志、驳回跳转与线程隔离展开，答案均对应快照中的字段与取值。

1. 问：澄清阶段的 `interrupt` 与审批阶段的 `interrupt` 在恢复协议上有什么共同点？
答：两者首跑都抛 `GraphInterrupt` 并把载荷放进 `__interrupt__`，恢复时都用 `Command(resume=...)` 携带用户输入；恢复值写回状态后从断点所在任务继续执行，而不是从头重跑整张图。

2. 问：`bm25` 与 `vector` 两个并行节点同时写 `docs` 字段，为什么不会触发 `InvalidUpdateError`？
答：`docs` 声明为 `Annotated[list, merge_docs]`，属于带 reducer 的二进制聚合通道，同一步多个写入按 reducer 折叠；只有 `LastValue` 通道同一步收两个值才报 `Can receive only one value per step`。

3. 问：线程 C 补查后最高分为 3.2351，为什么 `insufficient` 仍是 True？
答：`insufficient` 一旦置真，`grade` 的计算式是“原标志 或 分数低于阈值”，不会被后续高分自动翻回；补查只扩充文档列表，不解除存疑标记。

4. 问：驳回分支为什么用 `Command(update={"approved": False}, goto="revise")` 而不是普通返回 dict？
答：普通返回 dict 只写状态，跳转仍按节点出边求值；这里需要写状态的同时直接指定跳到 `revise`，由 `Command.goto` 覆盖默认边，修订后再经 `revise→cite` 重新成稿。

5. 问：三条线程共用同一个编译后的图与同一个 `InMemorySaver`，状态为什么不会串？
答：挂起与恢复上下文按 `thread_id` 隔离，checkpoint 存储以 `(thread_id, checkpoint_ns, checkpoint_id)` 为键；`thread-a`、`thread-b`、`thread-c` 各成一个存储桶，恢复时按配置里的 `thread_id` 取对应快照。

## 第 29 章 失败复盘

本章把 LangGraph 工程化中最常见的四类故障逐一复现：reducer 冲突、自循环超递归、checkpoint 膨胀、interrupt 丢状态。每一类都给出“现象 / 根因 / 修复 / 预防”四段式结论，并在真实侧对照异常类型与修复结果；最后沉淀一张面试可背的故障速查表。

### 一、本章目标与前置

本章目标：第一，看到 `InvalidUpdateError`、`GraphRecursionError`、`EmptyInputError`、无 checkpointer 恢复报错时，能立刻定位到对应的通道、循环或持久化缺陷；第二，掌握每类故障的最小修复手段——加 reducer、加计数条件边收口、换线程或裁剪旧 checkpoint、挂 checkpointer 并保持同一 `thread_id`；第三，能区分 mini 与真实侧在异常文案、checkpoint 条数上的已实测差异，不在面试里把两侧口径说混。

前置知识：通道类型（`LastValue` 与二进制聚合通道）的写入语义；递归上限 `recursion_limit` 的配置位置；checkpoint 按线程累积的存储结构；interrupt 两段式恢复对 checkpointer 的依赖。本章四个故障都在 `demos/demo_29_failure_review.py` 中有意触发，快照里的异常不是引擎 bug，而是设计内的失败路径演示。

四类故障正好覆盖图运行时的三个层面：通道层（并发写冲突）、调度层（循环不收敛）、持久化层（快照膨胀与挂起上下文丢失）。前两类在首跑时立即报错，堆栈位置集中在通道提交写入或超步循环；后两类不一定抛异常，表现为存储持续增长、恢复时找不到上下文，需要主动用 `list` 接口排查。读本章时建议对照快照现象先猜根因，再看修复代码，最后回到源码定位异常类与触发分支，形成“现象—根因—修复—预防”的固定排查路径。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| InvalidUpdateError | 通道收到非法更新：并发写同一个 `LastValue` 字段，或节点返回非 dict / 非法 Command 结构 | mini `errors.py` / 真实 `langgraph/errors.py` |
| GraphRecursionError | 超过 `recursion_limit` 仍未命中停止条件，引擎按超步上限强制终止 | mini `errors.py` / 真实 `langgraph/errors.py` |
| EmptyInputError | 全新线程收到 `None` 输入，且没有上一快照可供恢复 | mini `errors.py` / 真实 `langgraph/errors.py` |
| checkpoint 膨胀 | 同一 `thread_id` 连续 invoke 不断累积 checkpoint，存储与时间旅行成本随轮次线性增长 | mini `checkpointer.py` / 真实 `langgraph/checkpoint/memory/__init__.py` |
| checkpointer 前提 | interrupt 挂起的状态必须落盘，无 checkpointer 时 `Command(resume=...)` 找不到上下文，恢复直接报错 | mini `checkpointer.py` / 真实 `langgraph/checkpoint/base/__init__.py` |
| 收口计数器 | 节点内维护步数/轮次计数，条件边据此判断继续循环还是走向 `END`，避免自循环永不收敛 | 本案例图逻辑 / 真实 `langgraph/graph/state.py` |
| reducer 通道 | 字段带 `Annotated[list, operator.add]` 等 reducer，并行写入折叠为累加结果，替代单值通道 | mini `channels.py` / 真实 `langgraph/channels/binop.py` |

### 三、真实源码逐段讲解

先看真实侧两类最核心异常的定义位置。`GraphRecursionError` 继承 `RecursionError`，`InvalidUpdateError` 继承 `Exception`，二者都是图运行期抛出的业务异常，可被 `except LangGraphError` 体系统一捕获。

**`site_packages/langgraph/errors.py · 第 69–101 行`（真实源码）**

```python
class GraphRecursionError(RecursionError):
    """Raised when the graph has exhausted the maximum number of steps.

    This prevents infinite loops. To increase the maximum number of steps,
    run your graph with a config specifying a higher `recursion_limit`.

    Troubleshooting guides:

    - [`GRAPH_RECURSION_LIMIT`](https://docs.langchain.com/oss/python/langgraph/GRAPH_RECURSION_LIMIT)

    Examples:

        graph = builder.compile()
        graph.invoke(
            {"messages": [("user", "Hello, world!")]},
            # The config is the second positional argument
            {"recursion_limit": 1000},
        )
    """

    pass


class InvalidUpdateError(Exception):
    """Raised when attempting to update a channel with an invalid set of updates.

    Troubleshooting guides:

    - [`INVALID_CONCURRENT_GRAPH_UPDATE`](https://docs.langchain.com/oss/python/langgraph/INVALID_CONCURRENT_GRAPH_UPDATE)
    - [`INVALID_GRAPH_NODE_RETURN_VALUE`](https://docs.langchain.com/oss/python/langgraph/INVALID_GRAPH_NODE_RETURN_VALUE)
    """

    pass
```

`GraphRecursionError` 的文档说明指明：达到最大步数仍未停止，是为防止无限循环；提高上限需在 config 里设置 `recursion_limit`。`InvalidUpdateError` 对应两类官方排查路径：非法并发图更新、非法节点返回值。失败路径上，前者的触发点在通道提交写入阶段，后者在节点返回值校验阶段。mini 侧 `errors.py` 保留同名同族异常，文案与真实对齐，但异常基类只简化为 `LangGraphError` 加必要的混入继承。

把异常类与快照现象对应起来：`GraphRecursionError` 是调度层异常，节点函数本身可能没有错，问题出在边的收口条件缺失；`InvalidUpdateError` 是通道层异常，错在状态契约——并行写入没有 reducer 兜底。排查时先看异常类型定位层面，再回到图定义检查字段标注与边条件，比直接怀疑节点业务代码效率更高。生产环境还应把这类图异常与业务异常分开捕获：图运行时异常向上冒泡，不应被节点内 `try/except` 吞掉，否则调度器无法正确收口。

**`mini_langgraph/errors.py · 第 11–35 行`（mini 内核）**

```python
class LangGraphError(Exception):
    """所有 langgraph 异常的根（真实侧对应 LangGraphError）。"""


class GraphRecursionError(LangGraphError, RecursionError):
    """超过 recursion_limit 仍没有停止条件。文本与真实一致：

    ``Recursion limit of {n} reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.``
    """


class InvalidUpdateError(LangGraphError):
    """节点返回了非法更新（非 dict / 并发写同一个 LastValue 通道）。"""


class EmptyChannelError(LangGraphError):
    """读取尚未写入、也没有默认值的通道。"""


class EmptyInputError(LangGraphError):
    """全新的线程收到 None 输入。"""


class GraphValueError(LangGraphError, ValueError):
    """配置或输入取值为空/非法（真实侧 GraphValueError 继承 ValueError）。"""
```

mini 这段把 `GraphRecursionError` 同时混入 `RecursionError`，`GraphValueError` 混入 `ValueError`，与真实继承关系保持一致；`EmptyInputError` 在这里单独定义，对应全新线程空输入场景。设计取舍上，异常名与文案跨两侧一致，是为了同一套教学代码既能跑 mini 也能跑真实，错误排查经验可以直接迁移。

结合快照看，故障①的 `InvalidUpdateError` 文案在两侧完全一致：`At key 'x': Can receive only one value per step. Use an Annotated key to handle multiple values.` 报错点出现在通道提交写入阶段，引擎已经知道两个任务都写了 `x`，但 `x` 是单值通道无法折叠。修复后字段 `tags` 挂 `operator.add`，两个节点返回 `["线束"]` 与 `["铜价"]`，折叠结果 `["线束", "铜价"]`，任务顺序决定列表顺序，这也是 map-reduce 归并的基础语义。

再看空输入异常的定义。`EmptyInputError` 在真实侧是一个薄异常类，类体只放文档字符串。

**`site_packages/langgraph/errors.py · 第 138–141 行`（真实源码）**

```python
class EmptyInputError(Exception):
    """Raised when graph receives an empty input."""

    pass
```

它的触发条件是：图进入新线程、输入为 `None`，而该线程没有任何已有 checkpoint 可以恢复；真实侧文案列通道名为 `__start__`，mini 侧文案列状态字段名（如 `['amount', 'decision']`），两侧文案口径不同但语义一致。面试描述时要注意：`invoke(None, cfg)` 在已有挂起快照的线程上是合法的续跑操作，只有全新线程才抛这个异常。

这一异常常与“无 checkpointer 恢复报错”混在一起，区分要点是看调用上下文：前者是输入为空、线程无快照，后者是有挂起任务但状态未落盘。快照故障④同时演示了两种：`first_interrupt=True` 说明首跑确实挂起，`resume_without_saver` 说明无 checkpointer 无法恢复，`invoke_none_fresh` 说明新线程空输入无快照可续。生产代码里应在入口校验线程标识与初始输入，避免把续跑请求误发到全新线程。

最后看真实侧 checkpoint 列表方法，这是膨胀排查时最先调用的入口。`list` 按 `thread_id`、`checkpoint_ns` 过滤，按 checkpoint id 倒序返回 `CheckpointTuple` 迭代器，支持 `before` 与 `limit`。

**`site_packages/langgraph/checkpoint/memory/__init__.py · 第 573–620 行`（真实源码）**

```python
    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        """List checkpoints from the in-memory storage.

        This method retrieves a list of checkpoint tuples from the in-memory storage based
        on the provided criteria.

        Args:
            config: Base configuration for filtering checkpoints.
            filter: Additional filtering criteria for metadata.
            before: List checkpoints created before this configuration.
            limit: Maximum number of checkpoints to return.

        Yields:
            An iterator of matching checkpoint tuples.
        """
        thread_ids = (config["configurable"]["thread_id"],) if config else self.storage
        config_checkpoint_ns = (
            config["configurable"].get("checkpoint_ns") if config else None
        )
        config_checkpoint_id = get_checkpoint_id(config) if config else None
        for thread_id in thread_ids:
            for checkpoint_ns in self.storage[thread_id].keys():
                if (
                    config_checkpoint_ns is not None
                    and checkpoint_ns != config_checkpoint_ns
                ):
                    continue

                for checkpoint_id, (
                    checkpoint,
                    metadata_b,
                    parent_checkpoint_id,
                ) in sorted(
                    self.storage[thread_id][checkpoint_ns].items(),
                    key=lambda x: x[0],
                    reverse=True,
                ):
                    # filter by checkpoint ID from config
                    if config_checkpoint_id and checkpoint_id != config_checkpoint_id:
                        continue

```

实现里先取线程集合：传了 config 就只列该线程，不传则列全部线程；再按命名空间过滤；随后在存储桶里按 id 倒序排序，逐条组装 tuple。失败路径上，`config` 缺少 `configurable` 键会在取 `thread_id` 时暴露 KeyError；`filter` 不匹配的元组被跳过。mini 侧 `list` 同样按 `seq` 倒序、支持 `before` 与 `limit`，但不支持命名空间多桶遍历的完整分支。设计取舍上，倒序列表加 `before` 游标，是为时间旅行与裁剪旧 checkpoint 提供高效入口；膨胀治理正是基于这个能力定期 `prune` 旧快照。

膨胀故障在快照里以数字对比呈现：同一图连续 6 次 invoke，mini 膨胀线程 12 条 checkpoint、真实 18 条；只跑 1 次的新线程分别为 2 条与 3 条。当前 state 只有 `step`、`note` 两个键，序列化字符数两侧均为 29，说明增长的只是快照层数而非状态体积。预防建议对应快照结论：长会话更换 `thread_id` 开启新线程；定期调用 `prune` 清理旧 checkpoint；只保留最近 N 个快照；大对象（长文档、向量、音频等）不要放进 state，改为存外部存储、state 里只留引用标识。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_29`。四类故障的实测现象与修复结果如下（摘自快照 `outputs/expected/demo_29_failure_review.txt`）。读这张表时注意两列口径：异常文案在 reducer 冲突与递归超支两侧一致，而无 checkpointer 恢复、空输入两类报错在 mini 与真实侧异常类型名不同，需要分别记忆；修复后结果字段在两侧对齐，`same` 校验全部为 `True`。

| 故障 | 现象（mini / 真实异常文案） | 根因 | 修复后结果 |
| --- | --- | --- | --- |
| ① reducer 冲突 | `InvalidUpdateError: At key 'x': Can receive only one value per step. Use an Annotated key to handle multiple values.`（两侧同文案） | 两个并行节点写同一个 `LastValue` 字段 `x`，同一步只收一个值 | 改 `tags: Annotated[list, operator.add]`，结果 `{"tags": ["线束", "铜价"]}` |
| ② 自循环超递归 | `GraphRecursionError: Recursion limit of 5 reached without hitting a stop condition. You can increase the limit by setting the recursion_limit config key.` | `a→a` 自循环缺少终止条件，`recursion_limit=5` 耗尽 | 加 `steps` 计数 + 条件边，`len(steps) < 2` 回 `a` 否则 `END`，结果 `{"steps": ["s0", "s1"], "x": 2}` |
| ③ checkpoint 膨胀 | mini 膨胀线程 `checkpoints=12, state_keys=2, state_size_chars=29`；新线程对照 `checkpoints=2`；真实膨胀线程 `checkpoints=18`，新线程 `3` | 同一线程连续 6 次 invoke，每次超步结束都追加 checkpoint | 长会话换 `thread_id`；定期 `prune` 旧 checkpoint；只保留最近 N 个；大对象不进 state |
| ④ interrupt 丢状态 | mini 恢复报 `GraphValueError: Cannot resume with Command(resume=...) without a checkpointer.`；真实报 `RuntimeError: Cannot use Command(resume=...) without checkpointer`；全新线程 `invoke(None)`：mini `EmptyInputError: Received no input for ['amount', 'decision']`，真实 `EmptyInputError: Received no input for __start__` | 未挂 checkpointer，挂起状态未落盘；新线程也无快照可恢复 | 挂 `InMemorySaver()` 并保持同一 `thread_id`，恢复后 `{"decision": "review:yes", "status": "done"}` |

真实侧对齐校验：`same 冲突修复`、`same 循环修复`、`same 膨胀 state 大小`、`same 修复后决策` 均为 `True`。注意两侧 checkpoint 条数不同（mini 每轮 2 条、真实每轮 3 条），但当前 state 的序列化字符数一致，说明差异只在快照元数据层，不在业务状态层。

故障②的修复代码值得细看：状态新增 `steps` 累加通道，节点 `a` 每轮把当前步数写进 `steps`，条件边 `router` 判断 `len(steps) < 2` 时回 `a`，否则走 `END`；快照结果 `{"steps": ["s0", "s1"], "x": 2}` 表示循环两次后收口。这里的预防要点是：任何自循环或回退边，必须在状态里携带可观测的终止依据，不能依赖外部变量或节点副作用；`recursion_limit` 只是兜底保险，不是业务逻辑的一部分。

故障④的两个报错要分开记：`resume_without_saver` 是挂起后恢复时报错，根因是挂起上下文未落盘；`invoke_none_fresh` 是全新线程收到 `None` 输入，没有已有快照可恢复。修复方式是编译时挂 `InMemorySaver()`，两次 invoke 共用同一 `thread_id`；快照修复结果 `{"decision": "review:yes", "status": "done"}` 表明恢复后节点正常执行，`decision` 写入恢复值 `yes`。

面试速查表把“看到什么报错”映射到“查哪一层”：通道冲突查字段标注与 reducer，递归超支查边的收口条件，存储增长查线程复用与裁剪策略，恢复报错查 checkpointer 是否挂载、线程标识是否一致。表中每一行的修复手段都对应快照里已跑通的代码，不是通用建议。

| 看到的报错 / 现象 | 第一反应 | 处置 |
| --- | --- | --- |
| `Can receive only one value per step` | 并行写了单值通道 | 字段改 `Annotated[list, reducer]`，或拆成两个字段 |
| `Recursion limit of N reached` | 循环没有收口条件 | 加计数/状态标志，条件边判 `END`；必要时上调 `recursion_limit` |
| 线程越跑越慢、存储持续增长 | checkpoint 累积 | 换线程、`prune` 旧快照、state 里不放大对象 |
| resume 报无 checkpointer / 空输入 | 挂起上下文没落盘 | 编译时挂 checkpointer；恢复沿用同一 `thread_id`；新线程必须带初始输入 |

### 五、自测题与答案

自测题覆盖四类故障的异常类型、修复手段、膨胀数字与 checkpointer 前提，答案引用快照中的真实文案与计数。

1. 问：两个并行节点同时返回 `{"x": 1}` 与 `{"x": 2}`，报什么异常？根因是什么？
答：`InvalidUpdateError: At key 'x': Can receive only one value per step...`；`x` 是 `LastValue` 通道，同一步只允许一个写入，第二个值被拒绝。

2. 问：修复 reducer 冲突有哪两种合法思路？
答：一是把字段改成 `Annotated[list, operator.add]` 等带 reducer 的聚合通道，并行值折叠累加；二是业务上拆成两个语义不同的字段，各自独立写入，避免同一键竞争。

3. 问：`a→a` 自循环报 `GraphRecursionError`，为什么单纯调大 `recursion_limit` 不是根治？
答：调大上限只推迟爆炸，循环仍无终止条件；根治必须在状态里维护计数或完成标志，条件边据此判断继续循环还是走向 `END`，快照修复结果 `{"steps": ["s0", "s1"], "x": 2}` 即计数收口。

4. 问：同一线程 6 次 invoke 后，mini 与真实 checkpoint 条数各是多少？为什么不同？
答：mini 12 条、真实 18 条；对照新线程分别为 2 条与 3 条。两侧每轮 invoke 写入的快照层数不同（真实额外保存 step 0 的 loop 快照等元数据），但业务状态序列化字符数一致。

5. 问：无 checkpointer 时 interrupt 后恢复，mini 与真实分别报什么异常？
答：mini 报 `GraphValueError: Cannot resume with Command(resume=...) without a checkpointer.`；真实报 `RuntimeError: Cannot use Command(resume=...) without checkpointer`；根因都是挂起状态未落盘，恢复找不到上下文。

## 第 30 章 横向对比

本章把同一个 RAG 任务分别用手写顺序管道、mini 图、真实 langgraph 图三种方式实现，对比节点边结构、能力矩阵与答案一致性；再把 LangGraph 与 LlamaIndex Workflows、Haystack Pipeline、DeepAgents、Dify 放在编排模型、状态管理、持久化与适用场景四个维度对照，最后给出“什么时候不该上图”的清单与选型表达框架。

### 一、本章目标与前置

本章目标：第一，能用事实说明图运行时相对手写管道多提供了什么——检查点、中断恢复、流式、并行扇出；第二，理解不同编排框架的定位差异，面试时不把图编排、流水线、多智能体层级、低代码画布混为一谈；第三，形成可复述的选型判断：什么任务值得上图，什么任务手写函数更快，什么场景应选上层封装或低代码平台。

前置知识：`StateGraph` 的编译产物、通道与 reducer 的基本语义、Pregel 超步模型、checkpointer 与 interrupt 的配合。本章不导入 LlamaIndex、Haystack、Dify 等外部库，框架对照表为静态定位数据，只做机制层面的横向比较，不涉及各框架版本号与 API 细节。

对比时先固定任务变量：查询同为“线束 铜价”，检索与成稿逻辑两侧一致，只改变编排外壳。这样三种实现最终答案逐字相同（快照 `same A/B`、`same B/C`、`same A/C` 均为 `True`），差异只体现在结构事实与能力矩阵上。读本章的重点不是背诵框架排名，而是建立一条选型线索：先看任务是否需要共享状态、分支与并行、挂起等待、流式观测，再决定外壳落在手写脚本、代码图、上层 Agent 框架还是低代码平台。

快照里两节点图的边数为 3，是因为图视图把 `__start__→retrieve`、`retrieve→generate`、`generate→__end__` 三条边都计入，用户节点只有 2 个；手写管道没有图视图，节点数与边数都记为 0。这个统计口径说明：对比图结构时要区分用户节点与内置起止节点，边数包含起止连线，不能拿图视图的边数直接和代码行数比较。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Pregel 运行时 | LangGraph 的执行内核，按超步（BSP）把应用组织为 Plan—Execute—Update 三阶段循环，actor 读通道、写通道 | mini `graph.py` / 真实 `langgraph/pregel/main.py` |
| StateGraph | 以共享状态为中心的图定义，节点签名为 `State -> Partial<State>`，状态键可挂 reducer | mini `graph.py` / 真实 `langgraph/graph/state.py` |
| BinaryOperatorAggregate | 二进制聚合通道，新值按 `reducer(旧值, 新值)` 折叠，是 reducer 字段的底层通道实现 | mini `channels.py` / 真实 `langgraph/channels/binop.py` |
| 通道（Channel） | 节点间传递数据的抽象单元，有值类型、更新类型与更新函数；节点不直接互写，都读写通道 | mini `channels.py` / 真实 `langgraph/channels/base.py` |
| 手写管道 | 若干函数顺序调用组成的脚本式实现，无显式状态仓库、无运行时调度 | 本案例对比基线 |
| 编排框架 | 提供节点/步骤组织、路由与执行调度的库或平台，差异在状态模型、持久化与人审能力 | 本案例横向对照 |
| 并行扇出 | 条件边返回多个 `Send`，同一节点或多节点在同一超步并行派发，汇总后进入下游 | mini `types.py` / 真实 `langgraph/types.py` |

### 三、真实源码逐段讲解

先看真实运行时的类声明。`Pregel` 实现了 `PregelProtocol`，用泛型绑定状态、上下文、输入与输出类型；它把 actor 与通道合并到一个应用里，按 Pregel 算法 / BSP 模型分多个 step 组织执行。

**`site_packages/langgraph/pregel/main.py · 第 476–483 行`（真实源码）**

```python
class Pregel(
    PregelProtocol[StateT, ContextT, InputT, OutputT],
    Generic[StateT, ContextT, InputT, OutputT],
):
    """Pregel manages the runtime behavior for LangGraph applications.

    ## Overview

```

类文档明确：每个 step 分 Plan（确定本轮执行哪些 actor）、Execution（并行执行所选 actor，写入在下一 step 才可见）、Update（用本轮 actor 的写入更新通道）三阶段；重复直到没有 actor 被选中或达到最大步数。失败路径上，Plan 阶段选不出任务即结束，Execution 阶段任一 actor 失败会终止本轮并向上抛错，Update 阶段通道冲突触发 `InvalidUpdateError`。mini 侧没有独立的 `Pregel` 类，超步循环压缩在 `CompiledStateGraph` 的 invoke 流程里，三阶段语义保留，生产分支省略。设计取舍上，真实引擎把 actor（`PregelNode`）与通道分离成两层抽象，换来并行调度、缓存与重试策略的独立扩展空间。

对照快照里的最小两节点图：`retrieve` 与 `generate` 各订阅上游变化，首轮 Plan 选入 `retrieve`，执行后 Update 写入 `docs`；下一超步 Plan 根据 `docs` 变化选入 `generate`，执行后写入 `answer`；再下一超步无任务，状态机置 `done`。手写管道把这三阶段压缩成两次函数调用，没有任务调度与通道可见性约束，所以既不需要 checkpointer，也无法在节点之间插入动态分支。

再看 `StateGraph` 的定位说明：节点通过读写共享状态通信，每个节点签名是 `State -> Partial<State>`；每个状态键可选用 reducer 聚合多节点写入。

**`site_packages/langgraph/graph/state.py · 第 135–141 行`（真实源码）**

```python
class StateGraph(Generic[StateT, ContextT, InputT, OutputT]):
    """A graph whose nodes communicate by reading and writing to a shared state.

    The signature of each node is `State -> Partial<State>`.

    Each state key can optionally be annotated with a reducer function that
    will be used to aggregate the values of that key received from multiple nodes.
```

这里的关键约定是：节点返回值永远是状态的部分更新，不是整份状态；多节点写同一键时由 reducer 决定折叠方式。失败路径上，节点返回非 dict 会被校验拒绝； reducer 缺省的单值键并发写入报通道冲突。mini 侧 `StateGraph` 提供相同的 `add_node`、`add_edge`、`add_conditional_edges`、`compile` 接口，状态 schema 同样按 TypedDict 解析。

这个“部分更新”约定解释了手写管道与图的一个实质差别：手写函数显式把返回值拼成结果 dict，函数之间靠参数传值；图节点只返回自己写入的键，其余键由通道保留。新增一个节点写新字段时，不需要改动已有节点的入参出参，这是状态图在流程演进时的可维护性来源；代价是状态契约需要在类型定义里集中声明，字段语义要让所有节点共识。

再看聚合通道的初始化与折叠逻辑。`BinaryOperatorAggregate` 保存当前值与操作符，`__init__` 要求必须传入 reducer；`update` 遍历新值序列，首值直接取新值，其后逐个调用操作符折叠。

**`site_packages/langgraph/channels/binop.py · 第 159–190 行`（真实源码）**

````python
class BinaryOperatorAggregate(Generic[Value], BaseChannel[Value, Value, Value]):
    """Stores the result of applying a binary operator to the current value and each new value.

    ```python
    import operator

    total = Channels.BinaryOperatorAggregate(int, operator.add)
    ```
    """

    __slots__ = ("value", "operator", "_indexed_reducer", "_idx")

    def __init__(self, typ: type[Value], operator: Callable[[Value, Value], Value]):
        super().__init__(typ)
        self.operator = operator
        self._indexed_reducer: Any = _get_indexed_reducer(operator)
        self._idx: _IndexedMessageCache | None = (
            _IndexedMessageCache() if self._indexed_reducer is not None else None
        )
        # special forms from typing or collections.abc are not instantiable
        # so we need to replace them with their concrete counterparts
        typ = _strip_extras(typ)
        if typ in (collections.abc.Sequence, collections.abc.MutableSequence):
            typ = list
        if typ in (collections.abc.Set, collections.abc.MutableSet):
            typ = set
        if typ in (collections.abc.Mapping, collections.abc.MutableMapping):
            typ = dict
        try:
            self.value = typ()
        except Exception:
            self.value = MISSING
````

实现里还对泛型做了归一化：`Sequence`、`Set`、`Mapping` 等特殊形式映射到 `list`、`set`、`dict`；类型实例化失败时初始值置为 `MISSING`。失败路径上，`operator` 为 `None` 无法构造；通道空状态被读取时抛 `EmptyChannelError`。mini 侧对应实现更薄：

**`mini_langgraph/channels.py · 第 78–98 行`（mini 内核）**

```python
class BinaryOperatorAggregate(BaseChannel):
    """带 reducer 的通道：``value = reducer(value, new)``；首次写入直接取新值（不对空值调用 reducer）。"""

    def __init__(self, typ: Any = None, operator: Callable[[Any, Any], Any] | None = None):
        super().__init__(typ)
        self.operator = operator
        if operator is None:
            raise ValueError("BinaryOperatorAggregate requires an operator (reducer).")

    def update(self, values: list[Any]) -> bool:
        if not values:
            return False
        cur = self.value
        for v in values:
            if cur is MISSING:
                cur = v
            else:
                cur = self.operator(cur, v)
        self.value = cur
        self.version += 1
        return True
```

mini `update` 的折叠规则一致：`MISSING` 时直接取首值，否则 `cur = self.operator(cur, v)`，版本号自增。两侧差异在 indexed reducer 缓存（消息类按 id 去重）等高级能力；基础 `operator.add` 列表累加行为完全对齐。设计取舍上，把 reducer 下沉到通道层，让图定义只需声明字段标注，调度器无需关心折叠细节。

对照框架表看，Reducer 是区分编排模型的关键分水岭：Haystack、LlamaIndex Workflows 的步骤间传事件或数据对象，没有全局状态仓库与 reducer 概念；LangGraph 把多节点写入先收进通道再折叠，DeepAgents 作为上层封装沿用这套通道模型；Dify 把状态托管在平台侧，使用者看不到 reducer 契约。面试比较框架时，“有没有显式状态与 reducer”比“节点叫 step 还是 node”更能说明运行时差异。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_30`。三种实现对同一查询“线束 铜价”的实测结构与结果如下（摘自快照 `outputs/expected/demo_30_compare_runtimes.txt`）：

| 实现 | 节点数 | 边数 | 最终结果 |
| --- | --- | --- | --- |
| A 手写管道 | 0 | 0（`code_lines=15`） | `{"query": "线束 铜价", "docs": ["d_harness"], "answer": "依据 d_harness：线束选型：铜价每上涨 10%，低"}` |
| B mini 图 | 2 | 3 | 同 A，`same A/B: True` |
| C 真实图 | 2 | 3 | 同 A，`same B/C: True`、`same A/C: True` |

能力矩阵（快照实测口径）：

| 实现 | checkpoint | interrupt_resume | streaming | parallel_fanout |
| --- | --- | --- | --- | --- |
| 手写管道 | False | False | False | False |
| mini 图 | True | True | True | True |
| 真实图 | True | True | True | True |

与其它编排框架的定位对照（静态数据，不导入这些库）：

| 框架 | 编排模型 | 状态与 reducer | 持久化与人审 | 适用场景 |
| --- | --- | --- | --- | --- |
| LlamaIndex Workflows | 事件驱动 step 队列，event→step 路由 | 显式事件对象在 step 间传递，无内置 reducer | 内置队列与上下文，人工介入靠中断事件 | RAG、索引、检索增强的多步流水线 |
| Haystack Pipeline | DAG 固定连线，按拓扑静态执行 | 节点间传数据对象，无全局显式状态仓库 | 无内建会话持久化与人审卡点 | 批量检索、问答、文档处理流水线 |
| DeepAgents | 多智能体层级编排（主管-子代理），底层基于 LangGraph | 复用 LangGraph 状态通道与 reducer | 继承 LangGraph 检查点与 interrupt 人审 | 复杂任务分解、子代理协作、长程 Agent |
| Dify | 可视化画布节点流，业务方可拖拽配置 | 平台托管变量与会话记忆，黑盒 | 平台提供会话留存、审批节点与人工回调 | 业务原型、客服/知识库应用快速落地 |

不该上图的四条清单：单步线性变换，几个函数顺序调用即可，上图只增加心智负担；无状态、无需中断恢复/流式/并行扇出，也没有跨节点共享状态；流程频繁临时改路径、参与者少，手写函数比声明式图迭代更快；业务本质是单次检索加模板填充，引入检查点/人审属于过度设计。该上图的信号则相反：需要跨节点共享并逐步累积状态、有条件分支或并行扇出、需要挂起等待人工或外部反馈、需要流式观测与断点恢复。

向面试官表达选型取舍时，可以按三层递进：第一层说任务形状——线性还是分支、串行还是并行、有无状态累积；第二层说运行时诉求——是否需要持久化、人审卡点、流式事件与断点恢复；第三层说团队与交付形态——代码可控性优先选 LangGraph 图，子代理层级协作选 DeepAgents 这类上层封装，业务方自助配置选 Dify 类低代码平台，固定批量流水线选 Haystack 类静态 DAG。这样回答既承认图运行时的成本，也说清它解决的具体问题，而不是笼统说“图更高级”。

反过来，如果面试官追问“为什么不用某某框架”，不要贬低别的工具，而是把落点放回任务形状与团队交付形态：同一份状态、同一组条件边，换框架只是换语法，真正的差异在运行时是否提供检查点、人工中断与流式事件。把这一点讲透，比罗列功能清单更有说服力。

### 五、自测题与答案

自测题围绕能力矩阵、超步语义、聚合通道、上层封装定位与静态 DAG 适用边界展开，答案与快照结果一致。

1. 问：手写管道相对图运行时，快照中明确缺失的四项能力是什么？
答：checkpoint、interrupt_resume、streaming、parallel_fanout 均为 False；手写实现既不落快照，也不能挂起恢复、流式输出或并行扇出。

2. 问：Pregel 超步的三阶段是什么？为什么通道写入要到下一超步才对其它 actor 可见？
答：Plan—Execute—Update；同一超步内并行执行的 actor 读到的是本轮开始前的通道快照，写入在 Update 阶段统一提交，避免并行读写竞争，保证 BSP 语义下结果可复现。

3. 问：`BinaryOperatorAggregate` 首值写入与后续写入在折叠规则上有何不同？
答：首值直接取新值，不对空值调用 reducer；后续每个新值按 `reducer(当前值, 新值)` 折叠，版本号随更新自增。

4. 问：DeepAgents 与 LangGraph 是什么关系？选型时怎么表述？
答：DeepAgents 是多智能体层级编排的上层封装，运行时仍是 LangGraph，复用其状态通道、reducer、检查点与 interrupt 人审；选型时可说“复杂任务分解用 DeepAgents 封装，需要细粒度调度与定制时落到 LangGraph 图”。

5. 问：什么场景应优先考虑 Haystack 这类静态 DAG 而非 LangGraph？
答：批量检索、问答、文档处理等拓扑固定、无动态分支、无会话持久化与人审卡点的流水线；静态 DAG 易测试、部署简单，动态分支和挂起等待能力弱，不适合长程 Agent。

## 第 31 章 求职面试表达

本章不再引入新 demo，前面三章的综合案例、故障复盘与横向对比就是面试素材。本章按五段式组织成面向面试的表达：先对齐面试场景与前置口径，再梳理高频追问术语，用两处真实源码片段演示“读过源码”的回答方式，给出白板演示脚本与现场手写题，最后是 8 道高频面试题与参考答案。

### 一、本章目标与前置

本章目标：第一，面对“你用过 LangGraph 吗、为什么用、什么时候不该用”这类开场问题，能按“场景—机制—取舍”三段式作答，而不是背概念；第二，被追问状态、通道、reducer、superstep、checkpointer、thread_id、interrupt、Command、Send、store、recursion_limit、tool node 等术语时，能给出字段级定义与失败路径；第三，能在白板上现场写出条件边加 reducer、interrupt 两段式两段代码，并讲清 mini 与真实实现的差异边界。

前置：读者应已完成第 28–30 章的案例与故障复盘，理解图闭环、四类故障和框架对照。本章所有结论均来自前述 demo 快照与真实源码；面试表达时应把“我在教学工程里验证过”与“生产环境经验”分开陈述，不把 mini 教学内核的行为当成真实 langgraph 的生产能力。

面试回答的基本姿态是先给结论再补机制：被问“为什么用 LangGraph”，先答“任务有分支、并行与人审卡点，需要显式状态和断点恢复”，再补 Pregel 超步、通道 reducer、checkpointer 这些支撑机制；被问“什么时候不该用”，先给清单信号，再解释图运行时带来的心智与持久化成本。源码细节只在被追问时展开，避免一上来堆砌术语。本章自测题覆盖默认值、失败路径、设计取舍、不上图信号、mini 与真实差异、checkpoint 与 store 分工、Send 与普通边、interrupt 前提八个高频方向。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| State / Channel / Reducer | State 是节点间共享的状态字典；Channel 是通道单元，承载值类型与更新函数；Reducer 是多节点写同一键时的折叠函数，挂在 `Annotated` 标注上 | mini `channels.py` / 真实 `langgraph/channels/base.py`、`binop.py` |
| superstep | Pregel 超步：Plan 选任务、Execute 并行执行、Update 提交写入，一轮超步结束后通道才对下一轮可见 | mini `graph.py` / 真实 `langgraph/pregel/_loop.py` |
| checkpointer | 持久化每超步快照的组件，支持恢复、时间旅行与中断续跑；内存实现 `InMemorySaver` | mini `checkpointer.py` / 真实 `langgraph/checkpoint/memory/__init__.py` |
| thread_id | 配置里的线程标识，checkpoint 按线程隔离；挂起恢复必须沿用同一 thread_id | mini `config.py` / 真实 `langgraph/config.py` |
| interrupt | 节点内挂起当前任务、回传业务载荷的机制；首跑抛 `GraphInterrupt`，恢复用 `Command(resume=...)` | mini `types.py` / 真实 `langgraph/types.py` |
| Command | 节点返回的控制指令：`update` 写状态、`goto` 跳转、`resume` 仅作输入唤醒、`graph` 指定目标图 | mini `types.py` / 真实 `langgraph/types.py` |
| Send | 条件边返回的动态派发，每个 Send 一个独立任务并携带载荷；不能由节点直接返回 Send 列表 | mini `types.py` / 真实 `langgraph/types.py` |
| store | 跨线程长期记忆存储，按 namespace 组织，`put/get/search/list_namespaces`；与 checkpoint 的线程内快照分工不同 | mini `store.py` / 真实 `langgraph/store/memory/__init__.py` |
| recursion_limit | 超步上限配置，耗尽后抛 `GraphRecursionError`；用于兜底防止无限循环 | mini `graph.py` / 真实 `langgraph/pregel/_loop.py` |
| tool node | 封装工具调用的预建节点，把消息里的 tool call 分发给对应工具，回填 ToolMessage；未知工具返回错误消息 | mini `prebuilt.py` / 真实 `langgraph/prebuilt/tool_node.py` |

术语记忆建议按“状态—调度—持久化—工具”四组归类：状态组是 State、Channel、Reducer；调度组是 superstep、条件边、Send、Command、recursion_limit；持久化组是 checkpointer、thread_id、store；工具组是 tool node。被追问时先归组再给定义，能避免把 checkpoint 与 store、Send 与普通边这类相邻概念答混。术语表里的模块路径同时列出 mini 教学内核与真实 langgraph 位置，便于回溯对应源码片段。

### 三、真实源码逐段讲解

面试中最能体现“读过源码”的回答方式，是先讲类型契约，再讲字段语义与合法取值，最后补失败路径。先看真实 `Command` 的定义：它同时承担状态更新、跳转、恢复值与目标图四个职责，字段名与 mini 完全一致。

**`site_packages/langgraph/types.py · 第 906–955 行`（真实源码）**

```python
class Command(Generic[N], ToolOutputMixin):
    """One or more commands to update the graph's state and send messages to nodes.

    Args:
        graph: Graph to send the command to. Supported values are:

            - `None`: the current graph
            - `Command.PARENT`: closest parent graph
        update: Update to apply to the graph's state.
        resume: Value to resume execution with. To be used together with [`interrupt()`][langgraph.types.interrupt].
            Can be one of the following:

            - Mapping of interrupt ids to resume values
            - A single value with which to resume the next interrupt
        goto: Can be one of the following:

            - Name of the node to navigate to next (any node that belongs to the specified `graph`)
            - Sequence of node names to navigate to next
            - `Send` object (to execute a node with the input provided)
            - Sequence of `Send` objects
    """

    graph: str | None = None
    update: Any | None = None
    resume: dict[str, Any] | Any | None = None
    goto: Send | Sequence[Send | N] | N = ()

    def __repr__(self) -> str:
        # get all non-None values
        contents = ", ".join(
            f"{key}={value!r}" for key, value in asdict(self).items() if value
        )
        return f"Command({contents})"

    def _update_as_tuples(self) -> Sequence[tuple[str, Any]]:
        if isinstance(self.update, dict):
            return list(self.update.items())
        elif isinstance(self.update, (list, tuple)) and all(
            isinstance(t, tuple) and len(t) == 2 and isinstance(t[0], str)
            for t in self.update
        ):
            return self.update
        elif keys := get_cached_annotated_keys(type(self.update)):
            return get_update_as_tuples(self.update, keys)
        elif self.update is not None:
            return [(ROOT, self.update)]
        else:
            return []

    PARENT: ClassVar[Literal["__parent__"]] = "__parent__"
```

这段里 `graph` 默认为 `None` 表示当前图，`Command.PARENT` 表示最近父图；`update` 接受 dict 或元组序列；`resume` 可以是按 interrupt id 映射的字典，也可以是单个恢复值；`goto` 可以是节点名、节点名序列、`Send` 或 `Send` 序列。`_update_as_tuples` 把 `update` 归一化成 `(键, 值)` 元组序列：dict 直接展开，二元元组列表原样保留，支持缓存标注键的类型走标注键，否则整包挂到 `ROOT`。失败路径上，节点直接返回 `Send` 列表而不是从条件边路径返回，会被校验拒绝；`update` 为非法结构时抛 `InvalidUpdateError`。mini 侧对应定义保持同名字段：

**`mini_langgraph/types.py · 第 40–64 行`（mini 内核）**

```python
class Command:
    """节点返回值里的控制指令（真实侧 ``langgraph.types.Command``）。

    - ``update``: 状态更新 dict（等价于普通返回 dict），None 表示无更新；
    - ``goto``: 跳转目标，str / Send / Sequence[str | Send]，给出 goto 后该节点的普通边与条件边不再求值；
    - ``resume``: 仅作为 **invoke/stream 的输入** 时生效，用于唤醒 interrupt 挂起的任务；
    - ``graph``: 子图跳转（mini 只记录字段，不实现跨图跳转）。
    """

    graph: str | None = None
    update: Any = None
    resume: Any = field(default=_NO_RESUME)
    goto: Any = ()

    def __repr__(self) -> str:
        parts = []
        if self.graph is not None:
            parts.append(f"graph={self.graph!r}")
        if self.update is not None:
            parts.append(f"update={self.update!r}")
        if self.resume is not _NO_RESUME:
            parts.append(f"resume={self.resume!r}")
        if self.goto:
            parts.append(f"goto={self.goto!r}")
        return f"Command({', '.join(parts)})"
```

mini `Command` 的 `resume` 默认取 `_NO_RESUME` 哨兵，`goto` 默认空元组；`__repr__` 只拼非空字段。两侧差异：mini 不实现 `graph` 跨图跳转，也不处理 `update` 的标注键归一化。面试表达时可以说：Command 的设计取舍是把“写状态”和“控流”合并到一个返回对象，避免节点既要返回 dict 又要旁路传路由；代价是字段语义需要严格区分 `resume` 只能作输入。

容易被追问的边界是：`Command` 既能作为节点返回值，也能作为 invoke/stream 的输入；作为返回值时 `goto` 生效，作为输入时 `resume` 生效。混淆两类用法会出现“节点返回了 resume 字段”这类错误，恢复时引擎不会把它当作断点应答。白板写审批闭环时，驳回分支用 `Command(update=..., goto="revise")`，恢复调用用 `Command(resume=rv)`，两个方向不要写反。

再看引擎循环在超步开始处的中断与步数判定，这是回答“图怎么知道自己该停”的源码依据。

**`site_packages/langgraph/pregel/_loop.py · 第 679–700 行`（真实源码）**

```python
    def tick(self) -> bool:
        """Execute a single iteration of the Pregel loop.

        Returns:
            True if more iterations are needed.
        """
        if self._put_checkpoint_error is not None:
            raise self._put_checkpoint_error

        # check if iteration limit is reached
        if self.step > self.stop:
            self.status = "out_of_steps"
            # stream the checkpoint the last step saved, as a tick that runs would
            self._prepare_tasks_and_emit_checkpoint()
            return False

        self._prepare_tasks_and_emit_checkpoint()

        # if no more tasks, we're done
        if not self.tasks:
            self.status = "done"
            return False
```

`tick` 先检查 checkpoint 写入错误，再比较 `step` 与 `stop`：超限置 `out_of_steps` 并收尾，对应对外的 `GraphRecursionError`；随后准备任务并发 checkpoint；任务为空则置 `done`。这段回答“递归上限怎么生效”“为什么循环不收敛会在固定步数爆炸”时，比只说“有个上限”更有说服力。讲法上先指状态机分支（`done`、`out_of_steps`、`interrupt_before`），再讲失败路径，最后补一句 mini 把这套状态机压缩成主循环、生产分支省略。

两处片段配合起来可以覆盖源码追问的两类常见角度：类型层看 `Command` 的字段契约与归一化，运行时层看 `tick` 的状态判定。面试中如果被要求“指出一个你读过的源码文件”，可以回答 `types.py` 或 `pregel/_loop.py`，先说类职责，再说字段/分支，最后讲失败路径与 mini 差异；不要只复述文件行数或函数名。

回答“读过源码到什么程度”时，可信的表述是：能沿节点返回值走到通道更新与超步提交，能说清 checkpoint 写入与恢复的入口，能指出异常类对应的触发层面；而不是声称熟悉全部内部实现。结合本教程的 mini 内核阅读，还可以补充：教学内核把超步循环压成主路径，真实引擎额外保留 drain、缓存重放、错误处理器调度等生产分支，这种对照本身就是理解源码取舍的入口。

### 四、动手验证

白板演示脚本（3 分钟，对照 demo_28 快照讲完整闭环）：第一步画出 10 个节点与边序 `clarify→rewrite→fan→(bm25,vector)→grade→supplement?→cite→approval→END/revise→cite`；第二步讲三条线程结局：线程 A 澄清“线束”后检索 `d_harness`、`d_bom`，分数 `[0.2872, 0.4578]`，答案“依据 d_harness、d_bom：线束选型：铜价每上涨 10%，低压线”，批准收口；线程 B 驳回后修订，`revision=1`，答案带“修订版：”前缀，再审通过；线程 C 离题问题“今天天气怎么样”，首轮 max=0.4045，补查后 max=3.2351 仍 `insufficient=True`，兜底答案“依据不足：现有材料无法支撑该结论，建议补充料号后再核价。”；第三步指出每个机制落在哪：Send 扇出、`merge_docs` 去重 reducer、条件边补查收口、两处 interrupt、Command 驳回跳转、checkpointer 按 thread_id 隔离。

现场手写题一：条件边 + reducer。要求定义状态 `{"items": Annotated[list, operator.add], "steps": int}`，写两个并行节点各追加一条记录，再写一个条件边按 `steps` 奇偶决定去向；要点是并行写列表必须走 reducer，否则单值通道并发写报 `InvalidUpdateError`。

现场手写题二：interrupt 两段式。要求写一个审批节点：首跑 `interrupt({"action": "approve", "draft": ...})` 挂起，恢复时根据返回值写 `approved`；要点是编译时挂 checkpointer，两次 invoke 共用同一 `thread_id`，恢复输入用 `Command(resume=...)`；无 checkpointer 时 resume 报无 checkpointer 错误，全新线程传 `None` 报 `EmptyInputError`。

白板演示的时间分配建议：一分钟画图与边序，两分钟讲三条线程结局与对应机制，留一分钟讲故障预防与选型边界。讲案例时主动引用快照里的真实键名与分数，例如 `docs=['d_harness','d_bom']`、`scores=[0.2872, 0.4578]`、`revision=1`、`insufficient=True`，比笼统描述“检索通过、审批通过”更有说服力；手写题写完后要主动说明边界条件：并行写必须 reducer、循环必须收口、interrupt 必须有 checkpointer 与固定线程。

### 五、自测题与答案

以下八道题覆盖默认值、失败路径、设计取舍、不上图信号、mini 与真实差异、checkpoint 与 store 分工、Send 与普通边、interrupt 前提，参考答案均可回溯到前述快照与源码片段。

1. 问：状态字段的默认值在哪里体现？节点返回 dict 是整份状态还是部分更新？
答：默认值在状态定义/初始输入里给出，节点返回的是 `Partial<State>` 部分更新，只写自己负责的键；未写的键保留通道当前值，不被清空。

2. 问：LangGraph 最常见的失败路径有哪几类？各对应什么异常？
答：通道冲突（`InvalidUpdateError`）、循环不收敛（`GraphRecursionError`）、空输入（`EmptyInputError`）、无 checkpointer 恢复（真实 `RuntimeError`、mini `GraphValueError`）；另有节点返回非法结构、读取空通道（`EmptyChannelError`）等。

3. 问：设计取舍上，为什么 reducer 要下沉到通道层而不是由节点自己合并？
答：通道层统一折叠并行写入，节点只负责产出本节点的值；调度器无需关心合并细节，多节点写同一键的语义由通道保证，时间旅行与 checkpoint 也能按通道版本一致地持久化。

4. 问：什么任务不该上图？请给三条以上判断信号。
答：单步线性变换、函数顺序调用即可；无状态、无需中断恢复/流式/并行扇出、无跨节点共享；流程频繁临时改路径、参与者少，手写迭代更快；单次检索加模板填充，引入检查点和人审属过度设计。

5. 问：mini 教学内核与真实 langgraph 有哪些已实测差异？
答：task/checkpoint id 格式不同（mini `ckpt-0001`/`task-NNN`，真实 uuid/uuid6）；mini 每轮存 2 条 checkpoint、真实 3 条；mini 不支持 `stream_mode="messages"`；消息类两侧不互通；子图不共享父图 checkpointer、不写 namespace；mini 不实现跨图 Command 跳转与 indexed reducer 缓存。

6. 问：checkpoint 与 store 的分工是什么？
答：checkpoint 是线程内快照，按 `thread_id` 保存超步状态，用于恢复、续跑与时间旅行；store 是跨线程长期记忆，按 namespace 存取字典数据，供不同会话检索复用。前者随对话走，后者沉淀全局知识。

7. 问：`Send` 与普通条件边/普通边有什么区别？
答：普通边/条件边返回目标节点名，派发到下游；`Send` 是条件边路径返回的动态派发对象，每个 Send 携带自己的载荷、生成独立任务，是并行 map-reduce 的基础；Send 只能从条件边 path 返回，节点直接返回 Send 列表会报非法更新。

8. 问：interrupt 挂起恢复为什么必须挂 checkpointer？恢复时对 thread_id 有什么要求？
答：挂起时的通道状态与断点上下文必须落盘，无 checkpointer 时 resume 找不到上下文，真实报 `RuntimeError: Cannot use Command(resume=...) without checkpointer`，mini 报 `GraphValueError`；恢复必须沿用同一 `thread_id`，全新线程没有快照，传 `None` 会抛 `EmptyInputError`。

# 附录

## 附录 A 环境与版本锁定

本教程在离线 `.venv` 内复现，所有 API 行为以锁定版本为准，不随上游小版本漂移。版本表如下：

| 组件 | 锁定版本 | 用途 |
| --- | --- | --- |
| Python | 3.13.16 | 教学运行解释器 |
| langgraph | 1.3.6 | 真实侧图运行时基线 |
| langchain-core | 1.9.6 | 消息协议与 RunnableConfig |
| langgraph-checkpoint | 4.4.2 | 检查点持久化 |
| langgraph-prebuilt | 1.2.0 | ToolNode / create_react_agent |
| langgraph-sdk | 0.4.17 | 远程部署与客户端类型 |
| pydantic | 2.14.4 | 状态 schema 与校验 |
| python-docx | 1.2.0 | 讲义 docx 构建 |

真实源码获取方式：离线环境无法直接 clone GitHub 仓库，改用 pip 镜像下载对应 wheel，解压后取 `site-packages/langgraph` 作为只读参考放在 `_refs/langgraph/site_packages/langgraph`，行号索引见 `_work/source_lines.txt`。

### 版本对应与升级口径

版本锁定不是随意取小版本：`langgraph`、`langchain-core`、`langgraph-checkpoint`、`langgraph-prebuilt` 四者必须按兼容矩阵配套安装，`langgraph-sdk` 对应远程部署与客户端类型，`pydantic` 支撑状态 schema 校验，`python-docx` 只参与讲义构建、不进入运行时。mini 侧 `__version__` 为 `0.1.0`，它不跟随真实侧版本号迭代，只保证教学内核与 1.3.6 主线行为对齐。

升级口径：若更换真实侧版本，应先替换 `_refs` 源码并重生成 `_work/source_lines.txt` 行号索引，再跑 `run_all.py --check` 与单元测试，确认快照文案、字段名与异常类型未变；任何行号漂移都会使正文 include 区间失效，必须同步修订正文。教程结论以本机锁定版本为准，不引用未核实的新版行为。

### 依赖与运行时边界

真实侧案例只使用本地内存实现（`InMemorySaver`、`InMemoryStore`），不接 SQLite/Postgres 后端，不调用远程模型与远程图运行时；脚本化模型 `ScriptedModel` 按脚本返回消息，替代真实大模型。`langgraph-sdk` 虽在依赖表中锁定，但正文教学不展开远程部署调用，相关类型仅在第 26 章部署形态中做概念对照。运行机器无独立 GPU，CPU 即可跑通全部案例；并发与异步行为以教程口径为准，不做性能基准承诺。

### 脱敏与环境变量

运行时强制关闭追踪上报，避免触发 LangSmith 远程调用与断网噪声：

| 环境变量 | 取值 | 原因 |
| --- | --- | --- |
| `LANGCHAIN_TRACING_V2` | `false` | 关闭 LangChain 追踪上报 |
| `LANGSMITH_TRACING` | `false` | 关闭 LangSmith 追踪 |
| `LANGCHAIN_API_KEY` | `""` | 不携带任何 API Key |

### 常用命令清单

| 命令 | 作用 |
| --- | --- |
| `.\.venv\Scripts\python.exe demos\run_all.py --check` | 逐个运行 32 个案例并与快照比对（默认即 `--check`） |
| `.\.venv\Scripts\python.exe demos\run_all.py --update` | 运行后刷新 `outputs/expected/` 快照 |
| `.\.venv\Scripts\python.exe demos\run_all.py --only demo_07` | 只跑名字包含指定 stem 的案例 |
| `python -m unittest discover -s tests -t .` | 运行单元测试，233 条通过、1 条 skip |
| `python word/check_includes.py` | 校验正文 include 行号存在且区间合法 |
| `python scripts/verify_manuscript.py` | 核验讲义篇/章/节结构、五段式与字数 |
| `python word/build_word.py` | 由 Markdown 正文构建 docx 讲义 |
| `python scripts/make_zip.py` | 打包源码与讲义交付物 |

### 工程目录树

```
langgraph_tutorial/
├── demos/                # 32 个离线案例（prelude_01/02 + demo_01..30）
│   ├── run_all.py        # 批量运行 / 比对 / 刷新快照
│   └── _support.py       # 语料、BM25-lite、ScriptedModel、归一化
├── outputs/expected/      # 32 份确定性快照（.txt）
├── mini_langgraph/       # 教学内核（11 个 Python 文件，零第三方依赖）
├── tests/                # 233 条单元测试（test_00..test_10）
├── word/
│   ├── content/          # Markdown 讲义正文
│   ├── build_word.py     # docx 构建
│   └── check_includes.py # include 行号校验
├── scripts/              # verify_manuscript.py、make_zip.py
└── _work/                # CHAPTER_SPEC.md、source_lines.txt
```

真实 1.3.6 只读源码位于工程外的 `../_refs/langgraph/site_packages/langgraph`，不参与打包交付。

### 环境搭建口径

教学环境在离线 Windows 机器上搭建：先创建 Python 3.13.16 虚拟环境，再通过 pip 镜像按锁定版本安装 `langgraph`、`langchain-core`、`langgraph-checkpoint`、`langgraph-prebuilt`、`langgraph-sdk`、`pydantic` 与 `python-docx`。真实源码原本计划从 GitHub clone 取得，但离线环境无法访问仓库，因此改用 pip 镜像下载对应版本 wheel，解压后取 `site_packages/langgraph` 作为只读参考；`_refs` 目录不随教程打包，交付物中的源码以 `mini_langgraph` 为准。

目录树逐项说明：`demos/` 存放 32 个离线案例，`_support.py` 提供固定语料、确定性检索、脚本化模型与快照归一化，`run_all.py` 负责批量运行、比对与刷新快照；`outputs/expected/` 存放 32 份确定性快照，是 `--check` 比对的基准；`mini_langgraph/` 为零依赖教学内核；`tests/` 按模块分为 `test_00` 到 `test_10` 共 11 个文件；`word/content/` 为本 Markdown 讲义正文；`scripts/` 与 `word/` 下的脚本分别负责结构核验、include 校验、docx 构建与源码打包。

测试文件与内核模块对应：`test_00` 校验包导出，`test_01` 覆盖通道，`test_02` 覆盖消息与 `add_messages`，`test_03` 覆盖类型与控制流，`test_04` 覆盖图内核，`test_05` 覆盖超步与流式，`test_06` 覆盖 Command 与 Send，`test_07` 覆盖检查点历史，`test_08` 覆盖中断与重试，`test_09` 覆盖 Store 与运行时上下文，`test_10` 覆盖预置组件与工具错误。案例与快照一一对应：每个 `demos/*.py` 在 `outputs/expected/` 下有同名 `.txt`，`--only` 后接文件名 stem 即可单跑对照。

### 复现常见问题

- `real_available()` 返回 `False`：当前解释器未导入真实 `langgraph`，案例只跑 mini 侧段落；在 `.venv` 解释器下运行即可执行真实侧对照。
- 快照比对失败：先确认是否改过 demo 或语料；只观察行为时用 `--only` 单跑，不要随手 `--update` 覆盖基准快照。
- 断网噪声：运行前环境变量已在 `_support.py` 中强制关闭追踪；如仍出现上报请求，确认 `LANGCHAIN_TRACING_V2`、`LANGSMITH_TRACING` 未被外部配置覆盖。
- 单元测试 1 条 skip：环境相关占位用例，跳过不代表主线行为缺失；其余 233 条通过覆盖通道、消息、控制流、图内核、流式、检查点、中断重试、Store 与预置组件错误。
- 真实侧段落不执行：除 `real_available()` 探测外，确认 `.venv` 中 `langgraph-checkpoint` 内存后端可导入；缺依赖时案例降级为仅 mini 对照，不影响教学主线。
- 讲义构建：`build_word.py` 读取 `word/content/` 下 Markdown 生成 docx；改动正文后先跑 `check_includes.py` 与 `verify_manuscript.py`，再构建文档，避免行号漂移或五段式缺项进入交付稿。

## 附录 B mini_langgraph API 速查

本附录按模块列出教学内核的公开符号、签名与一句话语义；真实侧同名对象的位置见第 0.1 节对照表。签名以 `mini_langgraph` 0.1.0 源码为准。模块之间的依赖方向为：`types.py`、`errors.py` 被其余模块依赖，`channels.py`、`messages.py` 提供状态聚合，`config.py` 提供运行期上下文，`graph.py` 装配调度主干，`checkpointer.py`、`store.py`、`tools.py`、`prebuilt.py` 在内核之上提供持久化、记忆、工具与预置组件。`__init__.py` 仅做收拢导出，不承载逻辑；调用方一律从 `mini_langgraph` 顶层导入符号，不跨模块取内部私有对象。

### `graph.py`（图定义与编译运行时）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `StateGraph` | `(state_schema, context_schema=None, *, input_schema=None, output_schema=None)` | 声明式图定义，`compile()` 得到可运行的编译图 |
| `StateGraph.add_node` | `(node, action=None, *, retry_policy=None, metadata=None, input_schema=None)` | 注册节点；`action` 为 callable 或编译后的子图 |
| `StateGraph.add_sequence` | `(nodes)` | 依次注册节点并连成线性边 |
| `StateGraph.add_edge` | `(start_key, end_key)` | 加普通边；`start_key` 可为单个节点或节点元组 |
| `StateGraph.add_conditional_edges` | `(source, path, path_map=None)` | 加条件边；`path` 为返回目标名或 `Send` 的 callable |
| `StateGraph.set_entry_point` / `set_finish_point` | `(key)` | 等价于 `START -> key` / `key -> END` |
| `StateGraph.set_conditional_entry_point` | `(path, path_map=None)` | 从 `START` 出发的条件入口 |
| `StateGraph.compile` | `(checkpointer=None, *, store=None, interrupt_before=None, interrupt_after=None, debug=False, name=None, cache=None, transformers=None)` | 校验并编译为 `CompiledStateGraph` |
| `CompiledStateGraph.invoke` | `(input, config=None, *, context=None)` | 同步跑完整张图，返回最终状态 |
| `CompiledStateGraph.stream` | `(input, config=None, *, context=None, ...)` | 按 `stream_mode` 产出流式分片 |
| `CompiledStateGraph.ainvoke` / `astream` | 同上，`async def` | 异步入口；mini 内部用 `to_thread` 包裹同步节点 |
| `CompiledStateGraph.get_state` | `(config, *, subgraphs=False)` | 取当前线程的 `StateSnapshot` |
| `CompiledStateGraph.get_state_history` | `(config, *, filter=None, before=None, ...)` | 按时间倒序返回历史快照 |
| `CompiledStateGraph.update_state` | `(config, values, as_node=None, task_id=None)` | 手动回写状态，返回含新 checkpoint_id 的 config |
| `CompiledStateGraph.get_graph` | `()` | 取 `GraphView`（可画 ASCII / Mermaid） |
| `channels_from_schema` | `(schema)` | 从 TypedDict 推导通道规格表 |
| `START` / `END` | 常量 `__start__` / `__end__` | 图入口与出口 |
| `DEFAULT_RECURSION_LIMIT` | 整数 | 默认递归上限 |

### `channels.py`（状态通道与 reducer）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `BaseChannel` | `(typ=None)` | 通道基类：`value`/`version`/`get`/`update`/`checkpoint` |
| `LastValue` | `(typ=None)` | 单值通道；同超步多写抛 `InvalidUpdateError` |
| `BinaryOperatorAggregate` | `(typ=None, operator=None)` | reducer 通道；首值直取，后续 `operator(cur, new)` 折叠 |
| `Topic` | `(typ=None, accumulate=True)` | 列表追加通道；mini 简化为累积版 |
| `EphemeralValue` | `(typ=None)` | 仅当前超步可读，超步结束清空 |
| `AnyValue` | `(typ=None)` | 不做单写保护的最后写入通道 |
| `MISSING` | 哨兵对象 | 表示通道从未写入 |

### `types.py`（控制流与快照类型）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `Send` | `(node, arg)` | 动态派发：把 `arg` 直接投递给 `node`，一个 Send 生成一个任务 |
| `Command` | `(graph=None, update=None, resume=_NO_RESUME, goto=())` | 节点返回的控制指令：状态更新、跳转、恢复或子图跳转 |
| `Interrupt` | `(value, id=<hex32>, response_schema=None)` | `interrupt()` 抛出的中断载荷 |
| `interrupt` | `(value) -> Any` | 节点内调用：挂起图，恢复后返回 resume 值 |
| `RetryPolicy` | `(max_attempts=3, retry_on=Exception)` | 最小重试策略（真实侧字段更多） |
| `PregelTask` | `(id, name, path=(), error=None, interrupts=(), state=None, result=None)` | 描述“下一步跑什么 / 为什么停住” |
| `StateSnapshot` | `(values, next=(), config={}, metadata=None, created_at=None, parent_config=None, tasks=(), interrupts=())` | `get_state` / `get_state_history` 返回对象 |
| `TaskInterruptContext` | `(resume_values=(), interrupt_ids=())` | 一次节点执行内的中断上下文（首跑抛异常，恢复按序返回） |

### `messages.py`（消息协议与合账 reducer）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `HumanMessage` / `SystemMessage` / `AIMessage` / `ToolMessage` / `RemoveMessage` | `(content, *, id=None, name=None, ...)` | 消息 dataclass；AIMessage 带 `tool_calls`，ToolMessage 带 `tool_call_id/status` |
| `BaseMessage` | `(content, id, name)` | 消息基类 |
| `add_messages` | `(left=None, right=None)` | 消息合账 reducer：按 id 替换、`RemoveMessage` 删除、列表追加；无参返回闭包 |
| `convert_to_message` / `convert_to_messages` | `(m)` / `(items)` | dict / 元组归一化为消息对象 |
| `message_to_dict` / `messages_to_dicts` | `(m)` / `(messages)` | 消息转快照友好 dict |
| `MessagesState` | TypedDict | 内置 `messages: Annotated[list, add_messages]` |

### `checkpointer.py`（检查点持久化）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `InMemorySaver` | `(*, serde=None, factory=None)` | 内存检查点保存器，按 `(thread_id, checkpoint_ns)` 分桶 |
| `put` | `(config, checkpoint, metadata, new_versions)` | 存一个检查点，返回带 checkpoint_id 的 config |
| `put_writes` | `(config, writes, task_id, task_path="")` | 存该检查点下某任务的写入（崩溃恢复用） |
| `get_tuple` | `(config) -> CheckpointTuple | None` | 取最新或指定 checkpoint_id 的元组 |
| `list` | `(config, *, filter=None, before=None, limit=None)` | 按时间倒序产出历史元组 |
| `delete_thread` | `(thread_id)` | 删除指定线程的全部检查点与写入 |
| `CheckpointTuple` | `(config, checkpoint, metadata={}, parent_config=None, pending_writes=[])` | 检查点元组（含父链与待写入） |

### `store.py`（跨线程长期记忆）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `InMemoryStore` | `(*, index=None)` | 内存键值记忆库；`index` 参数接受但忽略，只用词重叠打分 |
| `put` | `(namespace, key, value)` | 写入；`namespace` 为层级元组，`value` 必须是 dict |
| `get` | `(namespace, key) -> SearchItem | None` | 按键读取 |
| `delete` | `(namespace, key)` | 删除一条记忆 |
| `search` | `(namespace_prefix, *, query=None, filter=None, limit=10, refresh_ttl=None)` | 按命名空间前缀检索，支持关键词打分与数值 filter |
| `list_namespaces` | `(prefix=None, *, suffix=None, max_depth=None, limit=100, offset=0)` | 列出命名空间 |
| `SearchItem` | `(value, key, namespace, created_at=None, updated_at=None, score=None)` | 检索返回项 |

### `tools.py`（工具定义子集）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `Tool` | `(name, description="", func=None, parameters={})` | 工具 dataclass；`invoke(args)` 调 `func(**args)` |
| `tool` | `(func) -> Tool` | 装饰器：从函数签名与 docstring 生成 Tool 与 parameters |
| `tool_to_openai_schema` | `(tool | callable) -> dict` | 转 OpenAI function-calling schema |
| `normalize_tools` | `(tools) -> dict[str, Tool]` | 归一化工具列表为按名索引的字典 |

### `prebuilt.py`（预置组件）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `ToolNode` | `(tools, *, handle_tool_errors=True, name="tools", messages_key="messages")` | 读最后一条 AIMessage 的 `tool_calls`，逐个执行并回灌 `ToolMessage` |
| `tools_condition` | `(state, messages_key="messages") -> str` | 最后一条带 tool_calls 返回 `"tools"`，否则 `END` |
| `create_react_agent` | `(model, tools, *, prompt=None, name=None, checkpointer=None, store=None, handle_tool_errors=True, version="v2", state_schema=None, **kwargs)` | 拼装 `agent ↔ tools` ReAct 循环图并编译 |

### `config.py`（运行期上下文）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `get_stream_writer` | `() -> Callable[[Any], None]` | 节点内取流式 writer；非流式上下文返回 no-op |
| `get_config` | `() -> dict` | 节点内取当前任务 config（含 configurable / recursion_limit） |
| `get_store` | `() -> Any` | 节点内取注入的 Store |
| `Runtime` | `(context=None, store=None, stream_writer=..., config={}, task_id="")` | 节点函数可选第二参数，携带上下文、store、writer 与任务信息 |

### `__init__.py`（包入口）

| 公开符号 | 签名 | 一句话语义 |
| --- | --- | --- |
| `__version__` | 常量 `"0.1.0"` | 教学内核版本号，不跟随真实侧版本 |
| 收拢导出 | 见 `__all__` | 把上述 10 个模块的公开符号汇聚到 `mini_langgraph` 顶层，调用方统一从顶层导入 |

### `errors.py`（异常族）

| 公开符号 | 继承 | 一句话语义 |
| --- | --- | --- |
| `LangGraphError` | `Exception` | 所有 mini 异常的根 |
| `GraphRecursionError` | `LangGraphError, RecursionError` | 超过递归上限仍未命中停止条件 |
| `InvalidUpdateError` | `LangGraphError` | 非法更新：非 dict 返回、并发写同一 LastValue 等 |
| `EmptyChannelError` | `LangGraphError` | 读取尚未写入且无默认值的通道 |
| `EmptyInputError` | `LangGraphError` | 全新线程收到 `None` 输入 |
| `GraphValueError` | `LangGraphError, ValueError` | 配置或输入取值为空 / 非法 |
| `GraphInterrupt` | `LangGraphError` | `interrupt()` 抛出的内部控制流异常 |

调用约束速记：节点函数接收状态 dict，返回 dict 或 `Command`；节点内取配置、store 与流式 writer 必须经 `config.py` 的上下文函数，不能用全局变量；`Send` 只能由条件边 path 返回，不能作为节点直接返回值；带 checkpointer 的图每次调用都要在 config 中绑定同一 `thread_id`；`ToolNode` 与 `create_react_agent` 接收工具列表，工具可以是 `Tool` 对象或普通 callable。这些约束的失败路径与实测文案见附录 D。

模块规模一览（mini 0.1.0，约 2183 行）：`graph.py` 最大，承载图定义、超步调度、检查点、中断与流式；`channels.py`、`messages.py`、`types.py`、`checkpointer.py`、`store.py` 为中等规模；`tools.py`、`config.py`、`errors.py` 为最小辅助模块。公开符号以各模块 `__all__` 为准，未列入的下划线名称为内部实现，正文与 demo 均不从外部直接引用。跨模块调用只走顶层导出，不依赖内部函数名；签名中出现的 `Any` 表示 mini 侧未做强类型约束，真实侧对应类型以 `langchain-core` 与 langgraph 注解为准。

## 附录 C 32 个 demo 与 31 章对照表

下表以 `demos/` 实际文件名为准；`demo_NN` 与第 N 章一一对应，运行命令中 stem 与文件名去掉 `.py` 一致。快照已做归一化处理（uuid、hex、时间戳、路径替换为占位符），比对结果与机器无关。第 31 章无独立 demo，复用 `demo_28`、`demo_29`、`demo_30`。

按章节段分组，便于按求职方向定位：第 1–10 章（`demo_01`–`demo_10`）为运行时内核，覆盖状态通道、节点边、超步、控制流、子图、检查点、回溯、中断、Store 与流式；第 11–16 章（`demo_11`–`demo_16`）为 RAG 图模式，覆盖最小闭环、条件路由、改写、门控、grounding 与多源路由；第 17–21 章（`demo_17`–`demo_21`）为 Agent 拓扑，覆盖 ReAct、Supervisor、Map-Reduce、反思与 Plan-Execute；第 22–27 章（`demo_22`–`demo_27`）为工程化，覆盖外部节点与重试、配置递归、可观测、评测回归、部署形态与性能成本；第 28–30 章（`demo_28`–`demo_30`）为综合案例、故障复盘与运行时对照。两个 `prelude` 案例服务前置课，不编号进正文章节。

每一行的读法：先看“主题与考点”明确该案例验证的机制，再按“运行命令”用 `--only` 单跑，把控制台输出与“快照文件”逐项对照；快照中的异常、字段名、分数与布尔值都是断言点。`--only` 按文件名子串匹配，输入 `demo_07` 只会命中 `demo_07_time_travel.py`；批量回归用不带 `--only` 的 `--check`。快照归一化后，任务 id、检查点 id、时间戳与绝对路径不再出现在比对结果中，两侧结构一致即可判定通过。

求职复习时可按岗位挑行：算法岗重点跑第 1–10 章内核行与第 17、19、20 章拓扑行，准备通道聚合、并发冲突、检查点恢复与扇出汇总的字段级追问；产品岗重点看第 11–16 章 RAG 行与第 26、28 章部署/案例行，准备把业务流程映射成节点、边与状态字段。第 29 章故障复盘行汇总了四类典型失败路径，第 30 章运行时对照行用于回答框架选型问题；第 31 章不另设案例，直接回看这三行的快照与修复前后结果。

快照文件与 demo 同名，均为 UTF-8 文本；`prelude_01`、`prelude_02` 两份快照对应前置课，分别验证最小 RAG 图轨迹与仓库地图/reducer 直觉。新增案例时按同一命名约定补 `demos/*.py` 与 `outputs/expected/*.txt`，并在本表登记一行；`run_all.py` 自动发现 `demos/` 下非下划线开头的案例文件，无需手工注册清单。快照中的布尔值、分数与异常文案都是回归断言，改动语料或检索参数后必须重新核对，不能直接刷新覆盖。

| demo 文件 | 对应章 | 主题与考点 | 快照文件 | 运行命令 |
| --- | --- | --- | --- | --- |
| `prelude_01_first_rag_graph.py` | 前置课 0.4 | 最小 RAG 图走查：retrieve→generate 两节点，状态字段与超步轨迹 | `prelude_01_first_rag_graph.txt` | `--only prelude_01` |
| `prelude_02_repo_map_state_reducer.py` | 前置课 0.1 / 0.2 | 仓库地图与 reducer 直觉：版本清单、LastValue 冲突、operator.add 折叠、add_messages 合账 | `prelude_02_repo_map_state_reducer.txt` | `--only prelude_02` |
| `demo_01_state_channels.py` | 第 1 章 | 状态 schema 与通道识别：普通字段 LastValue、reducer 字段聚合、并发写冲突 | `demo_01_state_channels.txt` | `--only demo_01` |
| `demo_02_nodes_edges.py` | 第 2 章 | 节点与边：线性边、条件边、未知节点报错 | `demo_02_nodes_edges.txt` | `--only demo_02` |
| `demo_03_compile_superstep.py` | 第 3 章 | 编译与超步 BSP：并行节点读旧快照、汇合节点读合并状态 | `demo_03_compile_superstep.txt` | `--only demo_03` |
| `demo_04_command_send.py` | 第 4 章 | Command 与 Send：goto 跳转、并行派发、Send 只能来自条件边 | `demo_04_command_send.txt` | `--only demo_04` |
| `demo_05_subgraph.py` | 第 5 章 | 子图编排：父图挂载子图，子图内部条件分支 | `demo_05_subgraph.txt` | `--only demo_05` |
| `demo_06_checkpointer.py` | 第 6 章 | 检查点与线程：同 thread_id 累积、不同线程互不干扰 | `demo_06_checkpointer.txt` | `--only demo_06` |
| `demo_07_time_travel.py` | 第 7 章 | 时间回溯：遍历历史快照、取历史检查点重放 | `demo_07_time_travel.txt` | `--only demo_07` |
| `demo_08_interrupt_resume.py` | 第 8 章 | 中断恢复：审批挂起、Command(resume) 恢复、静态断点 | `demo_08_interrupt_resume.txt` | `--only demo_08` |
| `demo_09_store_memory.py` | 第 9 章 | Store 长期记忆：命名空间检索、filter、跨线程复用画像 | `demo_09_store_memory.txt` | `--only demo_09` |
| `demo_10_stream_modes.py` | 第 10 章 | 流式模式：updates/values/custom/debug/tasks，messages 模式边界 | `demo_10_stream_modes.txt` | `--only demo_10` |
| `demo_11_minimal_rag_graph.py` | 第 11 章 | 最小 RAG 图：检索增强回答一轮闭环 | `demo_11_minimal_rag_graph.txt` | `--only demo_11` |
| `demo_12_conditional_rag.py` | 第 12 章 | 条件路由 RAG：直答 / 检索 / 空结果兜底三路径 | `demo_12_conditional_rag.txt` | `--only demo_12` |
| `demo_13_query_rewrite.py` | 第 13 章 | 查询改写：多轮省略问句补全为完整查询 | `demo_13_query_rewrite.txt` | `--only demo_13` |
| `demo_14_retrieval_gate.py` | 第 14 章 | 检索门控：score 阈值通过 / 中止两条路径 | `demo_14_retrieval_gate.txt` | `--only demo_14` |
| `demo_15_grounding_check.py` | 第 15 章 | grounding 校验：通过 / 修订后通过 / 终止三路径 | `demo_15_grounding_check.txt` | `--only demo_15` |
| `demo_16_multisource_routing.py` | 第 16 章 | 多源路由：vector / bm25 / metadata / 默认路径按意图分发 | `demo_16_multisource_routing.txt` | `--only demo_16` |
| `demo_17_react_toolnode.py` | 第 17 章 | ReAct 与 ToolNode：工具调用→回灌→结论，未知工具与异常处理 | `demo_17_react_toolnode.txt` | `--only demo_17` |
| `demo_18_supervisor_multiagent.py` | 第 18 章 | Supervisor 多智能体：主管两轮调度下属代理 | `demo_18_supervisor_multiagent.txt` | `--only demo_18` |
| `demo_19_map_reduce.py` | 第 19 章 | Map-Reduce：四路扇出并行，reduce 汇总 | `demo_19_map_reduce.txt` | `--only demo_19` |
| `demo_20_reflection_loop.py` | 第 20 章 | 反思循环：初稿不合格返修，达上限停止 | `demo_20_reflection_loop.txt` | `--only demo_20` |
| `demo_21_plan_execute.py` | 第 21 章 | Plan-Execute：三步计划逐步执行，空计划边界 | `demo_21_plan_execute.txt` | `--only demo_21` |
| `demo_22_external_nodes.py` | 第 22 章 | 外部节点与重试：包装外部报价函数，RetryPolicy 首次失败二次成功 | `demo_22_external_nodes.txt` | `--only demo_22` |
| `demo_23_config_recursion.py` | 第 23 章 | 配置与递归：configurable / context 读取，recursion_limit 不收敛 | `demo_23_config_recursion.txt` | `--only demo_23` |
| `demo_24_observability_trace.py` | 第 24 章 | 可观测：debug 事件与 tasks start / end 序列 | `demo_24_observability_trace.txt` | `--only demo_24` |
| `demo_25_eval_regression.py` | 第 25 章 | 评测回归：评测集概览与基线打分 | `demo_25_eval_regression.txt` | `--only demo_25` |
| `demo_26_deploy_shapes.py` | 第 26 章 | 部署形态：同步 invoke 与 start→interrupt→resume 两段式 | `demo_26_deploy_shapes.txt` | `--only demo_26` |
| `demo_27_perf_cost.py` | 第 27 章 | 性能成本：串行 / 并行 / 缓存调用账本，文本预算与 token 估算 | `demo_27_perf_cost.txt` | `--only demo_27` |
| `demo_28_capstone_contract_qa.py` | 第 28 章 | 综合案例：澄清→改写→双路检索→打分→补充→引用→审批→修订 | `demo_28_capstone_contract_qa.txt` | `--only demo_28` |
| `demo_29_failure_review.py` | 第 29 章 | 故障复盘：并发写冲突、不收敛循环、检查点膨胀、无检查点恢复失败 | `demo_29_failure_review.txt` | `--only demo_29` |
| `demo_30_compare_runtimes.py` | 第 30 章 | 运行时对照：手写管道 / 图能力矩阵，与 Haystack / LlamaIndex / DeepAgents / Dify 静态对照 | `demo_30_compare_runtimes.txt` | `--only demo_30` |
| （无独立 demo） | 第 31 章 | 求职串讲与综合复盘，复用 `demo_28` / `demo_29` / `demo_30` | 对应三份快照 | 分别 `--only demo_28/29/30` |

## 附录 D 错误与异常速查表

下表异常类型与文案取自 1.3.6 真实源码与快照实测；“mini”列与“real”列分别为两侧实测文案，截断处以快照为准。两侧类型同族、文案不一致时在备注中说明差异。

异常分层上，真实侧 `GraphBubbleUp` 是控制流气泡的基类，`GraphInterrupt`、`ParentCommand` 由其派生，用于在子图与根图之间传递控制指令；`LangGraphError`（mini 侧根）对应真实侧各具体异常，业务代码不应捕获 `GraphInterrupt` 这类内部控制流异常。定位失败路径按顺序判断：先看异常类型确定是状态更新非法、递归超限、通道为空、输入缺失还是配置非法；再看文案中的字段名或节点名定位到具体通道/节点；最后对照“修复方式”改 schema、边、检查点配置或节点返回值。

捕获原则上，业务错误（工具异常、检索为空、模型返回非法）应优先在节点内转为状态字段或 ToolMessage，由条件边决定后继；只有框架级问题才让异常冒泡到图运行时。typed 异常的价值在于把“配置缺失”“并发冲突”“超限未收敛”“通道为空”区分开，便于在错误处理函数里按类型选择重试、降级或终止。mini 侧异常类数量少于真实侧，未列出的真实侧异常在正文对应章节首次出现时补充；遇到未覆盖的异常，先按异常类型与文案关键词回到 `langgraph/errors.py` 核对族属。下表文案均为快照实测，快照中出现的异常是有意演示的失败路径，不是内核 bug。

| 错误类型 | 典型触发 | 实测文案（mini / real） | 修复方式 |
| --- | --- | --- | --- |
| `InvalidUpdateError` | 两个并行节点在同一超步写同一个 `LastValue` 字段 | 两侧同：`At key 'x': Can receive only one value per step. Use an Annotated key to handle multiple values.` | 字段改为 `Annotated[list, operator.add]` 等 reducer 通道，或拆分写入节点 |
| `InvalidUpdateError` | 节点直接返回 `Send` 列表（Send 只能来自条件边 path） | 两侧同：`Expected dict, got [Send(node='work', arg={'n': 1})]` | 节点返回普通 dict 或 `Command`；`Send` 放到条件边 path 函数里返回 |
| `InvalidUpdateError` | `Command.goto` 指向未注册的节点 | mini：`Command.goto target 'ghost_worker' not found in graph.`；real 实测未报错 | 核对 `goto` 目标节点名已通过 `add_node` 注册 |
| `GraphRecursionError` | 自循环或缺少终止条件，达到 `recursion_limit` 仍未命中 END | 两侧同：`Recursion limit of 5 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.` | 补条件边终止；确有必要时在 config 调大 `recursion_limit` |
| `GraphInterrupt` | 节点内调用 `interrupt(value)` 首次执行 | 首跑抛出；invoke 返回 `{"__interrupt__": [Interrupt(value, id=<32 hex>)]}` | 挂起后用 `Command(resume=...)` 在同一 `thread_id` 下恢复 |
| `EmptyInputError` | 全新线程调用 `invoke(None)`，无快照可恢复 | mini：`Received no input for ['amount', 'decision']`（列出通道名）；real：`Received no input for __start__` | 新线程必须带初始输入；恢复请使用挂起线程的 config |
| `EmptyChannelError` | 读取尚未写入、也没有默认值的通道 | mini：`Channel '<key>' is empty.`；real：裸抛 `EmptyChannelError`，不带通道名文案 | 保证先写后读；或在初始状态给出字段默认值 |
| `GraphValueError` | 未挂 checkpointer 却用 `Command(resume=...)` 恢复 | mini：`Cannot resume with Command(resume=...) without a checkpointer.`；real：`RuntimeError: Cannot use Command(resume=...) without checkpointer` | `compile(checkpointer=...)` 挂检查点，并绑定同一 `thread_id` |
| `ValueError`（缺 thread_id） | 挂了 checkpointer 但 config 缺 `thread_id` | mini：`Checkpointer requires a 'thread_id' in config['configurable'], e.g. {'configurable': {'thread_id': 't1'}}.`；real：`Checkpointer requires one or more of the following 'configurable' keys: thread_id, checkpoint_ns, ch...` | config 传入 `{"configurable": {"thread_id": "..."}}` |
| `ValueError`（未知节点） | 边指向不存在的节点 | mini：`Node 'missing_node' not found in the graph.`；real：`Found edge ending at unknown node `missing_node`` | 注册目标节点，或修正边 / 条件边目标名 |
| 未知工具（ToolNode） | AIMessage 的 tool_call 指向未注册工具 | mini：`Error: Tool 'missing_tool' not found. Available tools: ['broken_quote', 'calc_harness_delta', 'lookup_bom']`；`handle_tool_errors=False` 时 mini 抛 `KeyError` | 注册同名工具；或保持错误兜底把错误写进 ToolMessage |
| `ValueError`（ToolNode 缺 config，真实侧） | 真实侧单独 `.invoke(state)` 调用 ToolNode | real：`Missing required config key 'N/A' for 'tools'.` | 在编译图内经节点调用；单独调用需补齐 config |
| `TypeError` / `ValueError`（Store 取值非法） | `store.put` 写入非 dict 值 | mini：`Store value must be a dict.`；real：`ValueError: dictionary update sequence element #0 has length 1; 2 is required` | `value` 传 dict |
| `ValueError`（mini 不支持 messages 流） | mini 侧请求 `stream_mode="messages"` | mini：`stream_mode='messages' is not supported by mini_langgraph (needs a streaming chat model);` | mini 改用 updates/values/custom/debug/tasks/checkpoints；messages 模式仅真实侧可用 |
| `NodeTimeoutError`（真实侧） | 节点超过 `idle_timeout` / `run_timeout` | real：`Node '<node>' exceeded its idle/run timeout of <s> (elapsed: <s>).`；mini 未实现超时类型 | 配置超时与 `RetryPolicy`；区分 idle 卡住与 run 超时 |
| `ParentCommand`（真实侧） | 子图需要把 `Command` 气泡回父图 | 控制流异常，由根图捕获处理，不直接暴露给用户 | 子图返回 `Command`，由父图调度跳转与更新 |
| `NodeInterrupt`（已弃用，真实侧） | 节点用旧方式抛出中断 | 构造时触发弃用告警；行为由 `Interrupt` 载荷承载 | 改用 `interrupt()` 调用，不再直接使用 `NodeInterrupt` |
| `GraphDrained`（真实侧） | 收到 drain 请求，在超步边界提前退出 | `Graph drained: <reason>`；检查点已保存 | 响应关闭信号；从最近检查点续跑，不丢已完成步骤 |
| `UnknownInterruptError`（真实侧） | resume 载荷与挂起中断不匹配 | reason 为 `not_pending` / `empty_map` / `ambiguous`，附 `interrupt_ids` 与 `pending_ids` | 核对待响应中断与 resume 载荷，按 id 逐一回答 |
| `TaskNotFound`（真实侧） | 分布式模式下找不到指定任务 | 任务路径或运行实例不匹配 | 核对任务名、路径与所属运行实例 |
| `NodeCancelledError`（真实侧） | 节点体主动抛 `asyncio.CancelledError` | 框架把用户主动取消转为节点失败上报 | 区分框架发起的取消与节点自身取消，不在节点内吞掉取消异常 |
| `NodeError`（真实侧） | 节点失败进入错误处理函数 | 携带 `node` 与 `error` 字段的失败上下文 | 在 `error_handler` 中读取 `NodeError` 决定重试或恢复 |

两侧文案需要特别记住的差异：`EmptyInputError` 在 mini 侧列出缺失通道名，真实侧报 `__start__`；无 checkpointer 恢复时 mini 抛 `GraphValueError`，真实侧抛 `RuntimeError`；未知工具在 mini 侧写成 `Error: Tool 'x' not found. Available tools: [...]` 的 ToolMessage，关闭错误兜底时抛 `KeyError`；mini 不支持 `stream_mode="messages"`，请求时抛 `ValueError`。快照中出现的异常均为有意演示的失败路径，不是内核 bug。更多故障根因、现象与修复前后对照见第 29 章。

## 附录 E 术语中英对照与延伸阅读

### 术语表

术语表按“运行时内核 → 持久化 → 编排模式 → 工程化”的顺序排列，正文出现这些词汇时可回本表查英文标识符与一句话释义；同一概念在 mini 侧与真实侧名称一致，差异只在实现厚度。

| 中文 | 英文 / 代码标识符 | 释义 |
| --- | --- | --- |
| 超步 | superstep | Pregel BSP 调度的一轮：并发执行就绪任务，超步边界统一聚合写入 |
| 通道 | channel | 状态字段的运行时容器，负责取值、聚合与版本记录 |
| 归约器 | reducer | 二元聚合函数 `reducer(left, right)`，定义多写入如何折叠 |
| 检查点保存器 | checkpointer | 持久化检查点、待写入与元数据的组件（如 `InMemorySaver`） |
| 线程 | thread | 由 `thread_id` 标识的一次会话上下文，检查点按线程隔离 |
| 检查点 | checkpoint | 某一超步后的通道值、版本与待执行任务快照 |
| 中断 | interrupt | 节点内挂起图并把载荷交给调用方，等待恢复 |
| 控制指令 | `Command` | 节点返回的控制流对象：`update` / `goto` / `resume` / `graph` |
| 动态派发 | `Send` | 把指定参数投递给某节点的任务派发单位，支持并行 map |
| 子图 | subgraph | 作为另一图节点挂载的编译图，有独立状态与内部拓扑 |
| 长期记忆库 | store | 跨线程共享的长期记忆，按层级命名空间存取 |
| 命名空间 | namespace | Store 中的层级路径（元组），用于分组隔离记忆 |
| 工具调用 | tool call | AIMessage 中携带的 `{name, args, id}`，交由 ToolNode 执行 |
| 工具节点 | `ToolNode` | 预置节点：执行 tool_calls 并把结果回灌为 ToolMessage |
| 状态快照 | state snapshot | `get_state` 返回的 `StateSnapshot`：values/next/tasks/interrupts |
| 时间回溯 | time travel | 遍历历史检查点，从某一历史状态继续执行 |
| 状态回写 | `update_state` | 手动把值写回指定检查点，可指定 `as_node` |
| 递归上限 | recursion limit | 防止无限循环的超步总数上限，超限抛 `GraphRecursionError` |
| 整体同步并行 | BSP | Bulk Synchronous Parallel：超步内并发、步间屏障聚合 |
| 扇出 / 扇入 | fan-out / fan-in | 一对多派发并行任务；多路结果汇总归并 |
| 推理-行动 | ReAct | 模型推理后决定工具调用，循环直至给出最终答案 |
| 主管调度 | supervisor | 多智能体拓扑：主管节点选择下属代理并回收结果 |
| 映射-归并 | map-reduce | 扇出多路并行处理，再由 reduce 节点汇总结果 |
| 反思 | reflection | 对初稿打分，不合格则修订后重检的循环 |
| 规划-执行 | plan-execute | 先生成计划，再逐步执行并可修订计划的模式 |
| 依据校验 | grounding | 校验答案是否由检索证据支撑，防止脱离上下文生成 |
| 引用标注 | citation | 答案中标注来源文档 key / 片段的机制 |
| 追踪 | trace | 对一次图运行的事件、步骤与输入输出的记录 |
| 确定性快照 | deterministic snapshot | 归一化后任何机器、时刻字节一致的离线输出 |
| 入口 / 出口 | `START` / `END` | 图的虚拟起点 `__start__` 与终点 `__end__` |
| 单值通道 | `LastValue` | 每超步只允许一次写入的通道，后写覆盖 |
| 二元聚合通道 | `BinaryOperatorAggregate` | 带 reducer 的通道，按序折叠多写入 |
| 主题通道 | `Topic` | 追加型列表通道，可配置是否跨超步累积 |
| 托管值 | managed value | 由框架注入、不由用户状态直接写入的字段 |
| 待写入 | pending writes | 检查点下某任务尚未落盘的通道写入，用于崩溃恢复 |
| 流式模式 | stream mode | `updates/values/custom/debug/tasks/checkpoints/messages` 等分片口径 |
| 人在回路 | human-in-the-loop | 流程中插入人工审批 / 确认节点，支持中断与恢复 |
| 持久执行 | durable execution | 状态与现场落盘，崩溃或重启后可从检查点继续 |
| 条件边 | conditional edge | 由 path 函数在运行期返回后继目标的边 |
| 状态 schema | state schema | 定义状态字段、类型与 reducer 的 TypedDict |
| 消息合账 | `add_messages` | 按 id 替换 / 删除 / 追加的消息专用 reducer |
| 消息状态 | `MessagesState` | 内置 messages 字段与合账 reducer 的状态模板 |
| 检查点命名空间 | `checkpoint_ns` | 同一线程下隔离子图 / 分片检查点的命名空间 |
| 中断载荷 | `Interrupt` | 携带 `value`、`id`、`response_schema` 的中断记录 |
| 任务描述 | `PregelTask` | 快照中描述下一步任务及其错误 / 中断状态的对象 |
| 重试策略 | `RetryPolicy` | 失败重试次数、触发异常类型与退避配置 |
| 内存检查点 | `InMemorySaver` | 内存实现的 checkpointer，教学与测试默认使用 |
| 内存记忆库 | `InMemoryStore` | 内存实现的 Store，支持前缀检索与 filter |
| 临时值通道 | `EphemeralValue` | 仅当前超步可读、超步结束清空的通道 |
| 任意值通道 | `AnyValue` | 不做单写保护的最后写入通道 |
| 运行期配置 | RunnableConfig | 携带 configurable、recursion_limit 等项的运行配置 |
| 运行时上下文 | `Runtime` | 节点第二参数，携带 context、store、writer、config、task_id |
| 自定义流式写入器 | custom stream writer | 节点内经 `get_stream_writer()` 发出的 custom 分片 |

### 延伸阅读

以下为 LangGraph 官方文档的概念名称（按主题归类），用于扩展阅读；本教程所有结论以锁定的 1.3.6 源码为准，不引用未核实的 URL，读者请在官方文档站点按概念名检索对应版本。

- **持久化与会话**：Persistence（检查点与线程）、Store（跨线程长期记忆）、Time travel（历史回溯与重放）、Durable execution（持久执行与崩溃恢复）。
- **人在回路**：Human-in-the-loop（中断与审批）、Interrupt（中断载荷与恢复）、Human-in-the-loop with `Command(resume=...)`。
- **图与编排**：Low-level API（状态图原语）、Subgraphs（子图）、Streaming（流式模式）、Multi-agent systems（多智能体拓扑）、Map-reduce（扇出汇总）。
- **工具与模型**：Tool calling（工具调用与 ToolNode）、ReAct agent（预置 Agent 循环）、Message passing（消息与 `add_messages`）。
- **工程化**：Configuration（configurable 与 context）、Retries（重试策略）、Deployment（部署形态）、Observability（调试事件与追踪）。
