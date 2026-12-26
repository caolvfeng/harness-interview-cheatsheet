# 前言：为什么精读 LightRAG

## 教程定位与读者

这本教程讲的是 HKUDS 开源的 LightRAG：一套以知识图谱为索引骨架的图 RAG（Graph-based RAG）系统。它把文档先切成片段，再从片段中抽取实体与关系，归并成一张可遍历的知识图谱，同时保留片段向量索引；查询时按关键词走进图谱，取回实体描述、关系描述与相关片段，组装成上下文后交给模型生成答案。教程覆盖从摄取分块、实体关系抽取、归并建图、画像与存储，到双级关键词、图检索与向量检索、五种查询模式、上下文组装、重排与引用、角色化模型、多模态接入、服务化作业管理、存储后端选型、配置缓存、可观测成本、评测复盘，再到综合案例、失败复盘、横向对比与求职表达的完整链路。

教程面向准备 Agent 算法工程师与 Agent 产品经理岗位求职的工程师，目标是把 LightRAG 讲到机制级深度：一篇文档经队列认领后，经过哪些分块策略、抽取提示词与归并规则，最终以什么形态落到四类存储里；查询时 high-level 与 low-level 两级关键词分别驱动哪条检索路径，local、global、hybrid、naive、mix 五种模式各自取回哪一类证据，上下文预算如何在实体、关系与片段之间裁剪；答案里的来源如何回溯到具体片段；抽取坏 JSON、归并过度、删除残留、token 爆炸这些故障分别沿哪条链路放大、又如何收口。本书所有结论都落到字段名、默认值、枚举取值、异常类型与失败路径上，不写科普式的泛泛描述。

它不是一份按接口签名罗列参数的 API 手册。面试中真正拉开差距的问题，从来不是“某个配置接口接收哪些字段”，而是“图谱抽取与普通向量 RAG 在索引成本上差在哪”“为什么 LightRAG 不像 GraphRAG 那样离线生成社区报告”“本地模式与全局模式分别用哪一级关键词查实体还是查关系”“混合模式与 mix 模式的证据集合差在哪里”“文档删除后跨文档共享实体靠什么判定残留”“换 PostgreSQL、Neo4j、Milvus 这类后端时一致性约束落在哪一层”。这些问题的答案在本教程里都有源码锚点、可运行镜像与快照数值三条证据链支撑。

读者前置基础假设：具备 Python 基础语法与类型注解概念，写过函数、字典与类，了解 RAG 的基本流程（先检索证据再交给模型生成），不需要预先读过 LightRAG 官方文档，也不需要有图数据库运维经验。真实侧源码以 Python 写成，正文引用源码锚点时，读者可以借助目录职责、类名与注释读懂契约；可运行部分全部落在工程内的教学内核，纯 Python 标准库写成，语言层不构成门槛。本书不讲解大模型预训练与提示词工程总论，也不替代官方 HTTP API 参考；涉及外部模型、在线嵌入与重排服务、图数据库与向量库的部分，均以离线脚本化模型与内存实现替代，保证教学环境自洽，不出现真实企业数据、真实车型与真实供应商。

## 基线版本与实测规模

本教程所有真实源码结论锁定在 HKUDS/LightRAG 仓库的只读副本上，commit 为 `df498b73c5f8717f5ec8dcc4adbc1c680a918d17`（2026-12-25 17:16:19 +08:00，merge PR #5482）。包名 `lightrag-hku`，`lightrag/_version.py` 中 `__version__ = "1.5.9"`、`__api_version__ = "0363"`，`pyproject.toml` 标注 `requires-python >=3.11`，许可证为 MIT。源码行号、枚举取值、默认值与错误文案均以该 commit 的只读副本为准，不随上游小版本漂移；后续若升级基线，应先更新只读源码副本、行号索引与全部快照，再同步正文。

真实侧代码规模在只读副本上实测统计，数字均来自文件计数，正文引用时以此为准。`lightrag/` 包共 215 个 `.py` 文件、214,189 行；按子包拆分：顶层主文件 34 个、61,887 行；`api/` 19 个文件、9,723 行（其中 `routers/` 7 个路由模块）；`chunker/` 8 个文件、5,375 行；`evaluation/` 4 个文件、2,600 行；`kg/` 26 个文件、58,345 行；`llm/` 21 个文件、11,080 行；`parser/` 17 个文件、5,040 行；`sidecar/` 5 个文件、1,378 行；`tools/` 22 个文件、17,805 行。附属目录中，`prompts/` 3 个文件，`scripts/` 2 个 `.py`，`examples/` 30 个文件，`tests/` 894 个 `.py`（其中 `test_*.py` 810 个），`docs/` 74 个 Markdown（其中 `design/` 21 个）。顶层主文件包括 `lightrag.py`、`operate.py`、`prompt.py`、`types.py`、`constants.py`、`base.py`、`pipeline.py`、`rerank.py`、`namespace.py`、`llm_roles.py`、`utils.py` 等，是后续章节定位源码的主要入口。

需要先纠正一个常见口径：LightRAG 不是“先建社区再做问答”的 GraphRAG 路线。源码中没有 Leiden 之类的社区聚类，也不生成 GraphRAG 式的社区摘要报告；图谱上的标签就是实体类型或节点名，热门标签按节点度数排序。这一点在第 1 章成本模型与第 4 章归并建图时会反复回到，前置阅读时先建立这个边界，避免把 Microsoft GraphRAG 的结构套到 LightRAG 上。

## 双轨读法：真实源码锚点与 mini_lightrag 镜像

教程里反复出现“真实侧”和“mini 侧”两个词，口径如下。真实侧是只读副本中的 LightRAG 源码、提示词模板、配置样例、脚本与文档，用途是核对真实 API 契约、字段、枚举取值、默认值与工程化处理；它在本教程环境里不可运行，不能被 import，也不产生可复现的运行输出。mini 侧是工程内的 `mini_lightrag` 教学内核，纯 Python 3.12 标准库、零第三方依赖，用途是用最小代码看清分块、抽取、归并、建图、画像、关键词、检索、组装、生成、作业队列与评测各组成的最小骨架。两侧分工原则是内核语义对齐、工程厚度裁剪：分块窗口与重叠、抽取产物解析、名称规范化、四类存储读写、双级关键词、五种模式检索、上下文去重与预算裁剪、证据不足拒答这些主线行为在两侧逐项对照；真实侧成百上千行的容错、序列化、异步并发、远程调用与多后端适配，在 mini 里用最小实现替代。

由此带来一条硬约束：没有可 import 的真实运行侧，快照只记录 mini 的实测输出。正文对比真实侧时，写法是“真实源码中的做法见 `lightrag/...` 锚点”，不编造“真实侧运行结果为某段文案”；快照中出现的异常都是有意演示的失败路径，不是内核缺陷。mini 的已知简化项在对应章节如实写明，不冒充真实产品行为。

| 侧 | 指代 | 用途 | 边界 |
| --- | --- | --- | --- |
| 真实侧 | 只读副本中的 LightRAG 源码、提示词模板、配置与脚本 | 核对真实 API 契约、字段、枚举取值、默认值与工程化处理 | 本教程环境不可运行，不能 import，不产生可复现输出 |
| mini 侧 | 工程内 `mini_lightrag` 教学内核 | 看清分块、抽取、归并、建图、画像、检索、组装、生成与评测的最小骨架 | 单进程内存仓储、内存索引、哈希向量、脚本化模型、全同步单线程 |
| 偏差登记 | `_work/KERNEL_NOTES.md` 与各章口径说明 | 记录有意裁剪的简化项与待核事项 | 正文标注为 mini 简化或 mini 偏差，不冒充产品行为 |

阅读时还要注意两条容易混淆的边界：一是真实侧的 Python 文件与 mini 侧的模块只在职责与契约上对应，类名、字段名、错误文案不必逐字相同；二是 mini 的快照输出不能用来反推真实产品的运行结果，真实侧的行为结论必须能在只读源码里找到锚点支撑。

## mini_lightrag 是什么、不是什么

`mini_lightrag` 是 LightRAG 机制的可运行镜像，不是 LightRAG 的精简版分发。它当前 21 个 Python 文件、合计 3,561 行，`__version__ = "0.1.0"`，`__all__` 公开导出 127 项，覆盖全书 28 章对应的领域类型、异常、嵌入、分块、脚本化模型、提示词、抽取、归并、图存储、KV 存储、向量存储、文档状态、关键词、查询模式、重排、编排引擎、作业队列、可观测、评测与配置模块。它能跑通从文档摄取、分块、抽取、归并、建图、画像到五种模式查询与删除一致性清理的完整闭环，所有时间与 ID 生成都是确定性的：不使用 `random`、`time`、`uuid`，ID 由进程内计数器生成，集合遍历前先排序，保证快照跨机逐字一致。

它不是什么，需要逐条说清。第一，它不是真实服务端：没有 FastAPI 进程、没有数据库表、没有图数据库与向量库，业务实体放在内存字典里，进程结束即丢失。第二，它的向量是词哈希分桶的确定性嵌入，不表达真实语义相似度，检索可跑但结果不可外推到真实嵌入模型。第三，它的模型是按角色分桶、按顺序出队脚本响应的 `ScriptedLLM`，不产生真实 LLM 推理，只记账提示词与响应的估算 token。第四，它全同步单线程，`max_async` 仅作为配置口径记账，不起协程、不做并发节流。第五，它的图存储是节点表加边表两个字典，无图算法、无持久化、无事务；社区标签由名称哈希分桶模拟，不是真实社区划分。第六，它的名称归并只做 NFKC、全角转半角、空白折叠与小写，同名即合并，不做别名表与跨文档实体对齐。第七，它的 token 估算按中文单字、其余四字符近似，不接 tiktoken 精确分词，数值不可与真实 token 数直接比较。第八，它的评测指标是确定性代理口径，不是 RAGAS 打分；多模态链路只保留 VLM 角色路由位与记账能力，不实现文档解析与图片表格抽取。

这些裁剪的完整清单登记在 `_work/KERNEL_NOTES.md`，正文涉及具体机制时会在对应章节标注“mini 简化”。

## 全书结构：五篇 28 章地图

全书由前言、第零篇前置课、五篇共 28 章正文与附录组成。第零篇共 4 节：0.1 仓库与 `lightrag/`、API/WebUI 地图；0.2 图与键值检索基础；0.3 图 RAG 在 RAG 十二个组成中的位置；0.4 一次抽取到一次查询的走查。这一部分先建立目录地图、存储抽象直觉、组成全景与最小闭环，不展开 API 细节。

第一篇 图索引，第 1 到 7 章：定位与成本模型（与 GraphRAG 的 token 与调用差异）；文档分块（Fix/Recursive/Vector/Paragraph 策略与文档状态）；实体关系抽取（JSON 抽取、失败修复、gleaning）；归并与建图（名称规范化、描述合并、度数与社区标签）；LLM Profiling（实体/关系画像与索引键）；四类存储（KV、向量、图、文档状态及默认与生产后端）；增量更新与删除（只抽新增、合并图谱、删除一致性）。这一篇回答“一篇文档进入系统后，经过哪些加工，最终以什么形态落到四类存储里”。

第二篇 检索，第 8 到 13 章：双级关键词抽取（high-level 与 low-level）；图检索路径（关键词到实体到一跳邻居）；向量检索路径（chunk 语义召回）；五种查询模式（naive/local/global/hybrid/mix 的覆盖与成本）；上下文组装（图上下文与向量上下文合并、去重、预算）；重排与引用（来源 chunk/实体/关系与证据不足）。这一篇回答“一个问题如何变成检索请求，证据如何排序交付，答案如何挂回出处”。

第三篇 生成与编排，第 14 到 18 章：生成 prompt（两类上下文组织、流式、拒答）；多轮与改写（历史进入查询与追问）；角色化 LLM（EXTRACT/KEYWORD/QUERY/VLM 分开配置）；多模态（MinerU/Docling 接入图片表格）；API Server 与 WebUI（服务化与作业管理）。这一篇回答“证据取回之后，模型侧如何组织生成，角色与服务化如何拆开”。

第四篇 工程化，第 19 到 24 章：存储后端选型（PostgreSQL、Redis、Mongo、OpenSearch、PGVector、Milvus、Qdrant、Neo4j、Memgraph 的组合与一致性）；配置与缓存（角色配置、workspace、LLM 缓存）；可观测与成本（抽取 token、重试、进度）；图构建评测（抽取准确率、覆盖、重复率）；检索与端到端评测（五种模式对比、faithfulness）；生产化（批量导入、并发、限流、故障恢复、升级）。这一篇回答“产品化之后，后端、配置、观测、评测与稳定性分别靠哪些机制落地”。

第五篇 综合与求职，第 25 到 28 章：综合案例（混合文档建图，同一问题五种模式的答案与成本）；失败复盘（抽取错漏、归并过度、删除残留、token 爆炸）；横向对比（Microsoft GraphRAG、RAGFlow GraphRAG、LlamaIndex PropertyGraph）；求职面试表达（图 RAG 何时值得、怎么量化收益）。这一篇把前四篇机制收拢成可对外讲述的面试材料。

章节之间存在明确的依赖顺序：第一篇讲清文档如何进入索引，后续检索才有对象可查；第二篇讲清证据如何取出，第三篇生成编排才有材料可依据；第四篇工程化把前三篇机制放到后端、配置、观测与评测约束下运行；第五篇用综合案例、失败复盘与横向对比检验前四篇理解。

## 怎么跑：案例、测试与快照

全部案例离线可复现，不依赖任何在线大模型或外部服务。工程根目录下，批量跑案例用 `python3 demos/run_all.py --check`，逐个运行并与 `outputs/expected/` 下的快照比对；单案例用 `--only <stem>`，例如 `python3 demos/run_all.py --check --only prelude_01`；刷新快照用 `--update`。案例共 29 个：两个前置案例 `prelude_01_first_ingest_to_query`、`prelude_02_repo_map`，加上 `demo_01` 到 `demo_27`，与第 1 到 27 章一一对应；第 28 章为纯面试收束章，复用综合案例与对比案例。

单元测试用 `python3 -m unittest discover -s tests -t .` 运行，共 12 个测试文件、300 条测试方法，两次复现均全部通过，结果确定：无随机、无外部网络、无第三方依赖。端到端冒烟脚本用 `python3 -I scratch/smoke_mini.py` 运行，走完分块、抽取、归并、建图、画像、五种查询模式、删除一致性与评测链路，断言通过后打印 `SMOKE OK`。

快照目录 `outputs/expected/` 保存 29 份案例的确定性输出，正文“动手验证”小节逐字引用其中的计数、token 估算与来源标签。快照可复现的保障是输出归一化与确定性：案例不打印当前时间、UUID、内存地址与集合无序迭代；向量用确定性哈希嵌入，模型用脚本化规则模型，不接随机数与联网请求。讲义结构另有两条自检链路：include 校验通过环境变量指向只读源码副本，执行 `python3 word/check_includes.py` 检查 include 指令的文件存在、行号合法与区间长度；结构核验执行 `python3 scripts/verify_manuscript.py`，关注各章五段式小标题、术语卡表格行数、自测题答案条数与汉字统计。

## 口径边界与诚实声明

本教程在数字与事实纪律上有几条明确边界，写作与复习时都应遵守。

第一，真实侧数字必须可追溯。讲义里出现的每个文件数、行数、常量、默认值、阈值、模式枚举与后端清单，都能在源码锚点清单、内核笔记或快照三者之一找到出处；找不到出处的数字不写。快照里的 mini 实测数字与真实源码数字分开陈述，不混在同一句里当成同一来源。

第二，不编造真实侧运行结果。真实服务在本教程环境不可运行，正文只描述源码中的字段、默认分支、枚举与失败路径，不写“真实侧运行输出为某段文案”；本教程不联网、不安装真实 `lightrag` 包、不调用真实模型。

第三，第三方对比如实标注。仓库内没有 RAGFlow GraphRAG、LlamaIndex PropertyGraph、Microsoft GraphRAG 的版本号、参数与 benchmark 数字；第 27 章的横向对比一律标注“本教程未联网核验”，只做定性机制对照，不编造领先百分比或版本名次。

第四，评测口径如实写明。真实侧 `evaluation/` 只有 RAGAS 答案质量（faithfulness、answer_relevance、context_recall、context_precision，由外部 RAGAS 库打分）、离线 oracle 召回与配对 run 对比三类；仓库内没有图构建抽取 precision/recall/重复率指标，也没有五种模式并排跑的评测 harness（评测请求体固定 `mode=mix`）。第 22、23 章的五模式对比与图谱抽取指标按 mini_lightrag 契约讲，不反写为真实侧能力。

第五，mini 简化不冒充产品行为。教学语料为虚构的企业与场景，所有实体名、地名、金额与业务系统名均为教学虚构，不对应真实企业数据；这与成本工程场景的保密要求一致：教学工程内不出现需要内网私有化部署的真实业务数据。

第六，源码引用范围受限。real include 只允许引用 `lightrag/`、`prompts/`、`scripts/`、`docs/`、`tests/`、`examples/` 及根目录配置文件；WebUI 目录不进入 include、不进入源码包、不上传 Windows 只读副本，正文仅做文字提及，不给行号锚点。

## 术语约定

为避免全书口径漂移，先固定一组高频术语的含义。

- **真实侧**：只读副本中的 HKUDS/LightRAG 源码，用于契约核对，不可运行。
- **mini 侧**：工程内 `mini_lightrag` 教学内核，离线可运行，快照数值均来自它。
- **锚点**：源码中可定位到文件与行号区间的代码片段，include 指令按锚点引用。
- **快照**：`outputs/expected/` 下保存的案例确定性输出，正文引用其中数值时逐字照录。
- **存储命名空间（namespace）**：同一套后端下区分不同用途存储的键名前缀，如全文快照、片段快照、LLM 缓存、实体画像、关系画像、片段贡献跟踪等。
- **四类存储**：KV 存储（实体/关系画像与索引键）、向量存储（chunk、实体、关系向量）、图存储（节点与边）、文档状态存储（摄入状态机）。
- **实体与关系**：图谱节点与边；实体名、类型、描述、来源片段构成节点画像，关系端点、描述、关键词、权重构成边画像。
- **双级关键词**：high-level 关键词（全局主题，驱动关系检索）与 low-level 关键词（局部实体，驱动实体检索），由 LLM 抽取，JSON 键带下划线。
- **查询模式**：字面量 `naive`、`local`、`global`、`hybrid`、`mix`、`bypass`；默认 `"mix"`，`bypass` 是不走检索直接调查询角色模型的旁路。
- **gleaning**：抽取阶段的二轮补抽，默认仅追加一轮；取值为 0 关闭，大于 0 也只追加一轮，轮次不等于取值。
- **source_id**：实体或关系所贡献的片段标识，用于归因、引用回溯与删除时的残留判定。
- **画像（profile）**：实体/关系在归并后沉淀的描述、类型、关键词与来源集合，区别于单次抽取的原始记录。

# 第零篇 仓库、基线与一次走查

前置课解决四个问题：这份仓库在目录上怎么分层，`lightrag/` 包内子包与顶层主文件各管什么；图存储与键值存储的抽象契约在真实源码中落在哪一层；图 RAG 与通用 RAG 的十二个组成如何对应，LightRAG 独有哪些机制；一篇文档从抽取到一次查询走完闭环时，索引链与检索链各经过哪些环节。读完本篇应能在真实源码中按目录职责定位任意被引用的子包与主文件，在 mini 侧看清四类存储、查询模式与编排引擎的最小骨架，并独立跑通两个前置案例。前置课不展开 API 细节，只为正文建立目录地图、抽象直觉、组成全景与最小闭环；正文中出现的每个对象，都可以在 0.1 的对照表中找到真实侧与 mini 侧的位置。

## 0.1 仓库与 `lightrag/`、API/WebUI 地图

### 0.1.1 基线版本与仓库总规模

本教程所有真实源码结论锁定在 HKUDS/LightRAG 仓库只读副本上，commit 为 `df498b73c5f8717f5ec8dcc4adbc1c680a918d17`。前置案例 `prelude_02_repo_map` 把基线版本与仓库规模固化为离线常量，快照 `outputs/expected/prelude_02_repo_map.txt` 的 0.1.1 节给出版本口径：`version: {"api_version": "0363", "license": "MIT", "package": "lightrag-hku", "version": "1.5.9"}`；`package_total: {"lines": 214189, "py_files": 215}`。也就是包名 `lightrag-hku`，产品版本 `1.5.9`，API 版本 `0363`，许可证 MIT，`lightrag/` 包共 215 个 `.py` 文件、214,189 行。

版本号在真实源码中的位置是 `lightrag/_version.py`，文件头部同时给出产品版本与 API 版本：

**`lightrag/_version.py · 第 1–4 行`（真实源码）**

```python
"""Lightweight version definitions shared by packaging and runtime code."""

__version__ = "1.5.9"
__api_version__ = "0363"
```

读这段要注意两个口径：一是 `__version__` 与 `__api_version__` 是两个独立字段，前者对应包发布版本，后者对应 API 契约版本，正文引用“版本号”时必须说明是哪一个；二是教程行号锚定在上述 commit，后续若上游升级，应先更新只读副本、行号索引与快照，再同步正文，不能凭小版本号推断行号仍然有效。

### 0.1.2 `lightrag/` 子包与顶层主文件地图

快照 0.1.2 节给出 `lightrag/` 分层规模实测值，正文引用子包厚度时以此为准：顶层主文件 34 个、61,887 行；`api/` 19 个文件、9,723 行（`routers/` 7 个路由模块）；`chunker/` 8 个文件、5,375 行；`evaluation/` 4 个文件、2,600 行；`kg/` 26 个文件、58,345 行；`llm/` 21 个文件、11,080 行；`parser/` 17 个文件、5,040 行；`sidecar/` 5 个文件、1,378 行；`tools/` 22 个文件、17,805 行。附属目录中，`docs/` 74 个 Markdown，`examples/` 30 个文件，`tests/` 894 个 `.py`。

各子包职责可以先记一张地图。`api/` 是 FastAPI 服务层，负责 HTTP 路由、请求模型、作业状态与查询端点；`chunker/` 是分块策略实现，覆盖固定 token、递归字符、语义向量与段落语义四类策略；`evaluation/` 是评测脚本与指标对接；`kg/` 是存储后端注册表与各后端实现，KV、向量、图、文档状态四类存储的实现清单都在这里；`llm/` 是各模型 provider 的适配层；`parser/` 是文档解析器接入；`sidecar/` 是解析副产物（如 `.blocks.jsonl`）的处理；`tools/` 是离线运维工具，含清空工作区、迁移、导出、缓存回收与完整性修复等脚本。

顶层主文件是后续章节定位源码的主要入口：`lightrag.py` 是对外 SDK 类与运行时装配，`operate.py` 是抽取、归并、检索等算子的实现，`prompt.py` 是抽取与生成提示词模板，`types.py` 是领域类型定义，`constants.py` 是默认常量簇，`base.py` 是存储抽象基类，`pipeline.py` 是摄入管线主循环，`rerank.py` 是重排逻辑，`namespace.py` 是存储命名空间常量。快照 0.1.3 节列出的顶层文件还包括 `llm_roles.py`、`utils.py`、`utils_graph.py`、`utils_pipeline.py`、`prompt_multimodal.py`、`multimodal_context.py`、`query_doc_scope.py`、`query_validation.py`、`config_anchor.py`、`config_shards.py`、`config_store.py`、`pipeline_metrics.py`、`tiktoken_cache.py`、`storage_migrations.py` 等。

附属目录的分工也先记一笔：`docs/` 是使用文档与设计说明，`examples/` 是接入示例，`tests/` 是各子包对应的测试集；`prompts/` 存放用户可定制的提示词样本，`scripts/` 是发布与安装辅助脚本。读源码时建议按“算子在 `operate.py`、装配在 `lightrag.py`、契约在 `base.py`、常量在 `constants.py`、命名空间在 `namespace.py`”这条主线定位，不要从第一个文件顺序翻到最后一个；同一机制往往分散在类型定义、存储抽象、算子实现与装配入口四处，需要沿调用链连起来看。

存储后端的实现清单在 `lightrag/kg/__init__.py` 头部集中声明，KV、GRAPH、VECTOR、DOC_STATUS 各类后端名称与必需方法都挂在这张清单上：

**`lightrag/kg/__init__.py · 第 1–35 行`（真实源码）**

```python
STORAGE_IMPLEMENTATIONS = {
    "KV_STORAGE": {
        "implementations": [
            "JsonKVStorage",
            "RedisKVStorage",
            "PGKVStorage",
            "MongoKVStorage",
            "OpenSearchKVStorage",
        ],
        "required_methods": ["get_by_id", "upsert"],
    },
    "GRAPH_STORAGE": {
        "implementations": [
            "NetworkXStorage",
            "Neo4JStorage",
            "PGGraphStorage",
            "PGTableGraphStorage",
            "MongoGraphStorage",
            "MemgraphStorage",
            "OpenSearchGraphStorage",
        ],
        "required_methods": ["upsert_node", "upsert_edge"],
    },
    "VECTOR_STORAGE": {
        "implementations": [
            "NoopVectorDBStorage",
            "NanoVectorDBStorage",
            "MilvusVectorDBStorage",
            "PGVectorStorage",
            "FaissVectorDBStorage",
            "QdrantVectorDBStorage",
            "MongoVectorDBStorage",
            "OpenSearchVectorDBStorage",
            # "ChromaVectorDBStorage",
        ],
```

读这段先建立“注册表与实现文件分离”的直觉：清单里的后端名称不等于全部可直接启动，第 6 章讲四类存储时会逐项核对现役后端、废弃映射与死映射；前置课只需要知道，后端替换是靠这张注册表与工厂装配完成的，而不是在业务算子里硬编码某个数据库驱动。

分块策略的契约同样在子包头部声明。`lightrag/chunker/__init__.py` 同时保留两套契约：旧的六位置参回调契约与新的文件切片契约，策略字母 F/R/V/P 经懒加载导出：

**`lightrag/chunker/__init__.py · 第 1–40 行`（真实源码）**

```python
"""LightRAG chunking strategies.

Two contracts coexist intentionally:

  - **Legacy contract** — :func:`chunking_by_token_size` keeps its
    historical 6-positional-arg signature

        ``(tokenizer, content, split_by_character,
            split_by_character_only, chunk_overlap_token_size,
            chunk_token_size)``

    so externally-supplied :attr:`lightrag.LightRAG.chunking_func`
    implementations continue to work unchanged. The legacy contract is
    invoked when ``process_options`` does NOT specify a chunking selector
    (i.e. ``chunking_explicit`` is False) — typically direct
    :meth:`LightRAG.ainsert` calls with raw text — and when the explicit
    ``"C"`` selector requests the configured custom callback. If ``C`` is
    processed without a custom callback, the dispatcher warns and invokes
    :func:`chunking_by_fixed_token` instead.

  - **File-chunker contract** — for documents whose ``process_options``
    explicitly selects a built-in chunking strategy, the file-based dispatcher in
    ``_PipelineMixin.process_single_document`` reads
    ``doc_process_opts.chunking`` and routes to a chunker following the
    standardized signature

        ``(tokenizer, content, chunk_token_size, *,
            <strategy-specific kwargs>)``

    Currently shipped file chunkers:

      - :func:`chunking_by_fixed_token` — the ``"F"`` strategy. Same
        algorithm as :func:`chunking_by_token_size`, surfaced under the
        new contract.
      - :func:`chunking_by_recursive_character` — the ``"R"`` strategy.
        Wraps LangChain ``RecursiveCharacterTextSplitter``; recursively
        splits on a separator cascade with token-aware sizing.
      - :func:`chunking_by_semantic_vector` — the ``"V"`` strategy.
        LangChain's ``SemanticChunker`` algorithm; sentence-level embedding
        similarity finds breakpoints. Async; needs an
```

### 0.1.3 API routers 工厂与 WebUI 边界

API 层的一个关键工程口径是：路由器不在包级导出单例，而是由工厂函数按应用构造。`lightrag/api/routers/__init__.py` 头部说明，document、query、graph 路由器刻意不在此模块重新导出，它们在各自模块里由 `create_*_routes` 工厂构造；如果包级持有单例，工厂在同一进程内被多次调用（例如跨测试）会重复注册路由，产生重复 Operation ID 警告：

**`lightrag/api/routers/__init__.py · 第 1–15 行`（真实源码）**

```python
"""
This module contains all the routers for the LightRAG API.

The document/query/graph routers are intentionally NOT re-exported here:
they are constructed per-app via the `create_*_routes` factory functions
in their respective modules. A module-level singleton would accumulate
duplicate routes if the factory is invoked more than once in the same
process (e.g. across tests), which produced "Duplicate Operation ID"
warnings before the factories were converted to local routers.
"""

from .ollama_api import OllamaAPI
from .openai_api import OpenAIAPI

__all__ = ["OllamaAPI", "OpenAIAPI"]
```

真实侧现存的工厂包括 `create_document_routes`、`create_query_routes`、`create_graph_routes`、`create_ui_customization_routes`，分别对应文档作业、查询、图谱实体关系与界面定制路由。第 18 章讲 API Server 与作业管理时会回到这套工厂装配；前置课只需记住“路由是按应用工厂构造的，不是模块级全局单例”。

仓库内还有一个 WebUI 目录，属于前端界面工程。按教程口径，该目录不进入 include 锚点、不进入源码包、不上传 Windows 只读副本，正文只做文字提及，不给行号锚点；服务化部分只讲 `api/` 下的 HTTP 端点、作业模型与路由工厂，界面层不在精读范围内。

### 0.1.4 前置 demo：仓库地图快照对照

前置案例 `prelude_02_repo_map` 不探测本机是否检出真实源码，也不读取线上仓库，只把锁定 commit 上的实测常量打印成表格，因此快照跨机一致。快照 0.1.4 节给出 mini 包本地统计：`version: "0.1.0"`，`mini_python_files: 21`，`mini_total_lines: 3561`，`mini_exports: 127`，文件清单覆盖 `api.py`、`chunker.py`、`config.py`、`docstatus.py`、`embedding.py`、`errors.py`、`eval.py`、`extract.py`、`graph.py`、`keywords.py`、`kv.py`、`llm.py`、`merge.py`、`observability.py`、`pipeline.py`、`prompts.py`、`query.py`、`rerank.py`、`types.py`、`vectorstore.py` 与 `__init__.py`。

mini 包的版本与公开导出在 `__init__.py` 头部声明：

**`mini_lightrag/__init__.py · 第 1–12 行`（mini 内核）**

```python
"""mini_lightrag：LightRAG 教学内核（零第三方依赖、确定性、可离线运行）。

本包是 ``HKUDS/LightRAG`` 的教学镜像：真实侧只做源码锚点精读，mini 侧提供
可运行的最小实现，覆盖分块、抽取、归并、建图、画像、双级关键词、五种查询模式、
上下文组装、作业队列、评测与配置。
"""

from __future__ import annotations

__version__ = "0.1.0"

from .api import (
```

对照快照可以先记住三组容易写错的口径：其一，真实侧文件数不等于功能模块数，`kg/` 26 个文件里既有注册表、工厂，也有各后端实现与废弃目录，不能把文件数说成后端家数；其二，真实侧 215 个 `.py` 与 mini 侧 21 个文件是两套统计，前者是源码厚度，后者是教学镜像厚度，不混在同一句里当作同一来源；其三，快照 0.1.5 节标注 `lightrag_webui: "not included"`，WebUI 边界在案例统计中同样被排除。

## 0.2 图与键值检索基础

### 0.2.1 存储抽象层：StorageNameSpace 生命周期

真实侧四类存储共享同一套抽象基类，定义集中在 `lightrag/base.py`。最底层的 `StorageNameSpace` 是所有存储的公共父类，持有 `namespace`、`workspace`、`global_config` 三个字段，并声明初始化、收尾与索引完成回调等生命周期钩子。下面这段是 `StorageNameSpace` 的类体头部与抽象方法声明：

**`lightrag/base.py · 第 242–276 行`（真实源码）**

```python
class StorageNameSpace(ABC):
    namespace: str
    workspace: str
    global_config: dict[str, Any]

    async def initialize(self):
        """Initialize the storage"""
        pass

    async def finalize(self):
        """Finalize the storage"""
        pass

    @abstractmethod
    async def index_done_callback(self) -> None:
        """Commit the storage operations after indexing.

        **On a raise, say whether a durable reference could be gone.** A
        backend able to prove this failure discarded nothing -- every
        buffered operation still buffered, or the commit itself landed and
        only a step after it failed -- raises
        ``lightrag.exceptions.ReferencesIntactFlushError`` (a subclass is
        fine, so a backend may keep its own hierarchy). Any other exception
        tells the caller to assume an operation was dropped and to quarantine
        whatever named it, which is what a backend that implements nothing
        keeps.

        Prove it for the WHOLE flush: one that dropped a permanently-rejected
        operation while retaining a retryable one has lost a reference, and
        the honest answer for that flush is the default.

        Why a caller needs the answer and what it costs when it cannot have
        it: *LLM extraction cache reachability* in
        ``docs/design/PurgeRecoveryContract.md``.
        """
```

读这段要抓住抽象层的职责划分：存储后端无论落在 JSON 文件、NetworkX 内存图，还是 PostgreSQL、Redis、Mongo、Neo4j、Memgraph、Milvus、Qdrant、OpenSearch，对外暴露的生命周期与字段口径先由基类锁定；后端差异只体现在方法实现与必要的环境变量上。生命周期钩子包括 `initialize`、`finalize` 与索引完成回调，另有挂起索引操作丢弃之类的辅助语义，用于故障恢复与重跑场景。第 6 章讲后端选型时会逐一对照这些钩子在各实现中的落地方式。

### 0.2.2 KV、向量、图、文档状态四类抽象契约

`BaseKVStorage` 是画像与索引键的键值抽象。下面这段声明了按 ID 严格读取与宽松读取的抽象方法，以及配套的批量读取、键过滤与写入签名：

**`lightrag/base.py · 第 940–1001 行`（真实源码）**

```python
class BaseKVStorage(StorageNameSpace, ABC):
    embedding_func: EmbeddingFunc

    supports_strict_point_reads: ClassVar[bool] = False
    """Class-level capability flag: the backend implements
    :meth:`get_by_id_strict` with complete-or-raise semantics.

    Unlike the doc_status scheduling API (mandatory ``@abstractmethod`` — see
    :class:`DocStatusStorage`), strict point reads are an OPTIONAL KV
    capability: ``BaseKVStorage`` serves many namespaces (``full_docs``,
    ``text_chunks``, ``llm_response_cache``, ...) and only the ``full_docs``
    stale-stub decision needs it. A backend that does not provide it degrades
    to the conservative path (keep the FAILED stub, never delete on an
    unconfirmed miss). Callers MUST gate on this flag before calling
    :meth:`get_by_id_strict`.
    """

    buffers_writes_per_process: ClassVar[bool] = False
    """Class-level declaration: ``upsert`` stays in a buffer only THIS process
    can read until ``index_done_callback`` flushes it.

    ``LightRAG._admin_write_gate`` keys off this for the chunk-tracking
    namespaces. The document pipeline updates a tracking row under a keyed
    lock but flushes only at the end of the document, so on such a backend an
    admin graph write on another worker would read the row without that
    addition and overwrite it. Where this is ``True`` the admin writers
    therefore take the pipeline ``busy`` reservation, so the two never
    overlap. An immediate-write backend, and one whose buffer every worker
    shares (``JsonKVStorage``), leave it ``False``. See *Admin graph writes*
    in ``docs/design/PipelineConcurrencyContract.md``.
    """

    def discard_buffered_writes(self) -> int:
        """Drop every buffered, uncommitted operation; return how many.

        The synchronous counterpart of ``drop_pending_index_ops``, for
        ``LightRAG._admin_write_gate``: it runs while a cancellation is
        propagating, where an ``await`` could be interrupted by a second one
        and leave the buffer in place. A backend that declares
        ``buffers_writes_per_process`` MUST override it; the default has
        nothing buffered and returns ``0``.
        """
        return 0

    async def has_retained_writes(self) -> bool:
        """Whether a commit returned normally but kept operations it could not write.

        A per-item backend keeps a retryable bulk failure (408/429/5xx) in its
        buffer and returns from ``index_done_callback`` without raising. This
        answers "did the latest commit leave something behind", and must NOT
        count operations buffered after that commit, which no commit has tried
        yet: ``has_pending_index_ops`` does count them, so a caller running
        beside concurrent writers cannot use it for this question.

        A backend that declares ``buffers_writes_per_process`` MUST override
        it; the default has nothing buffered and returns ``False``. See
        ``LightRAG._require_tracking_commit_landed`` for the caller.
        """
        return False

    @abstractmethod
    async def get_by_id(self, id: str) -> dict[str, Any] | None:
```

KV 侧的契约要点是：`get_by_id` 宽松读取，缺失返回空；`get_by_id_strict` 严格读取，缺失按约定报错；`get_by_ids` 批量读取；`filter_keys` 按键条件过滤；`upsert` 批量写入。实体画像、关系画像、片段快照、LLM 响应缓存等都复用这一套键值接口，区别只在命名空间。

向量抽象 `BaseVectorStorage` 在公共父类之上增加嵌入函数校验与待批量嵌入辅助。下面这段是类体头部，说明嵌入函数是否必需、pending 批次如何缓冲：

**`lightrag/base.py · 第 391–414 行`（真实源码）**

```python
class BaseVectorStorage(StorageNameSpace, ABC):
    requires_embedding_func: ClassVar[bool] = True

    embedding_func: EmbeddingFunc | None
    cosine_better_than_threshold: float = field(default=0.2)
    meta_fields: set[str] = field(default_factory=set)

    def _validate_embedding_func(self):
        """Validate the backend's embedding function requirement.

        This method should be called at the beginning of __post_init__
        in all vector storage implementations. Backends that never materialize
        vectors may set ``requires_embedding_func`` to ``False``.

        Raises:
            ValueError: If the backend requires embedding_func and it is None
        """
        if self.requires_embedding_func and self.embedding_func is None:
            raise ValueError(
                "embedding_func is required for vector storage. "
                "Please provide a valid EmbeddingFunc instance."
            )

    async def _embed_pending_batches(
```

向量侧的抽象方法包括 `query` 按相似度召回、`upsert` 写入向量记录，以及实体与关系向量的删除接口 `delete_entity`、`delete_entity_relation`；chunk、实体、关系三类向量在同一套抽象下按命名空间分桶。

图抽象 `BaseGraphStorage` 持有节点与边两套结构，真实侧注释明确“所有与边相关的操作应当按无向处理”。下面这段是类体头部与节点、度数相关的抽象声明：

**`lightrag/base.py · 第 1180–1227 行`（真实源码）**

```python
class BaseGraphStorage(StorageNameSpace, ABC):
    """All operations related to edges in graph should be undirected."""

    embedding_func: EmbeddingFunc

    # Whether this backend can lose an uncommitted in-memory mutation when a
    # peer commit makes it reload. ``True`` means the backend
    # holds the whole graph in process memory, commits it as one unit, and has
    # no pending buffer or redo log to replay over a reloaded snapshot -- so
    # concurrent writers on one workspace must be serialized above it.
    # ``LightRAG._admin_write_gate`` keys off this: where it is ``True`` the
    # admin graph writers take the workspace admin lock and the pipeline
    # ``busy`` reservation; where it is ``False`` (every server-backed store,
    # which has row/transaction-level concurrency of its own) only a rename, a
    # merge or an entity deletion takes the admin lock, unless a chunk-tracking
    # KV storage asks for the whole gate through
    # ``BaseKVStorage.buffers_writes_per_process``.
    #
    # ``ClassVar`` on purpose: the storage bases are dataclasses, so a bare
    # annotated attribute would become an ``__init__`` field and change the
    # constructor signature and field order of every backend.
    requires_single_writer: ClassVar[bool] = False

    def discard_uncommitted_mutations(self, reason: str) -> bool:
        """Give up in-memory graph mutations no commit has published.

        For a backend that buffers the whole graph in process memory
        (``requires_single_writer``), an operation that dies between its
        ``upsert_node`` / ``remove_nodes`` and its commit leaves those
        mutations sitting in that buffer with nothing owing anything about
        them, so the next unrelated commit publishes them -- making an
        operation that was reported as FAILED durable after the fact. Called
        by ``LightRAG._admin_write_gate`` on the one exit where the operation's
        own ``except Exception`` handlers cannot run (a cancellation, including
        the hold ceiling's), while the gate still holds the admin lock and the
        pipeline reservation, so no other writer can be mid-mutation.

        **Synchronous on purpose.** It runs on an already-cancelled task where
        every ``await`` is a place the cleanup can be interrupted a second
        time; a plain attribute write cannot be.

        Returns True when something was actually given up (worth logging),
        False when there was nothing unpublished. The default is False: a
        server-backed store commits per statement and holds no such buffer.
        """
        return False

    @abstractmethod
```

图侧契约包括 `has_node`、`has_edge`、`node_degree` 这类存在性与度数查询，以及 `upsert_edge`、`delete_node`、`remove_nodes`、`remove_edges` 这类突变操作。需要先记住一个口径：本版本源码没有 Leiden 之类的社区聚类，也不生成 GraphRAG 式社区报告；图谱标签就是实体类型或节点名，热门标签按节点度数排序，不要把其它图 RAG 产品的社区层级结构套到 LightRAG 上。

文档状态存储 `DocStatusStorage` 继承 `BaseKVStorage`，把摄入状态机当作一类特殊 KV 来管，调度与严格读 API 全部声明为抽象方法。状态枚举共 8 个成员：pending、parsing、analyzing、processing、preprocessed（已废弃）、processed、failed、deleting，第 2 章讲文档状态时会逐态说明语义。

### 0.2.3 mini 侧对应：内存四类存储骨架

mini 侧把四类存储压缩成进程内实现，对应关系与真实侧抽象一一对照。图存储 `GraphStorage` 用节点表加边表两个字典承载，提供节点与边的合并写入、一跳邻居查询与计数统计：

**`mini_lightrag/graph.py · 第 34–60 行`（mini 内核）**

```python
class GraphStorage:
    """字典实现的有向图：节点表 + 边表。

    机制：``upsert_node`` 合并节点画像；``upsert_edge`` 写入边并同步两端度数；
    ``neighbors`` 返回一跳邻居（按名称排序）；``stats`` 给出节点 / 边计数。
    """

    def __init__(self) -> None:
        self.nodes: Dict[str, EntityNode] = {}
        self.edges: Dict[str, Relation] = {}

    def upsert_node(self, node: EntityNode) -> None:
        """写入或合并节点；同名保留更长描述。"""
        existing = self.nodes.get(node.name)
        if existing is None:
            if not node.community:
                node.community = community_label(node.name)
            self.nodes[node.name] = node
        else:
            existing.description = (
                existing.description
                if len(existing.description) >= len(node.description)
                else node.description
            )
            existing.type = existing.type or node.type
            existing.source_id = existing.source_id or node.source_id

```

KV 存储 `KVStorage` 是通用键值画像实现，实体画像、关系画像与索引键共用同一接口，按类别标签区分快照归属：

**`mini_lightrag/kv.py · 第 29–45 行`（mini 内核）**

```python
class KVStorage:
    """通用键值画像存储（实体画像 / 关系画像 / 索引键共用同一接口）。

    Args:
        kind: 画像类别标签（``entity`` / ``relation`` / ``chunk``），仅用于快照。
    """

    def __init__(self, kind: str = CACHE_KIND_ENTITY) -> None:
        self.kind: str = kind
        self._store: Dict[str, Dict[str, Any]] = {}

    def upsert(self, keys: Sequence[str], values: Sequence[Dict[str, Any]]) -> None:
        """批量写入：``keys`` 与 ``values`` 等长；同键合并字段。"""
        if len(keys) != len(values):
            raise ValueError("keys and values must have equal length")
        for key, value in zip(keys, values):
            existing = self._store.get(key)
```

向量存储 `VectorStorage` 按类别分桶，余弦排序召回；文档状态存储 `DocStatusStorage` 以 doc_id 为键记录状态与错误信息：

**`mini_lightrag/vectorstore.py · 第 33–48 行`（mini 内核）**

```python
class VectorStorage:
    """内存向量存储：按类别分桶，余弦排序召回。

    Args:
        embedding: 确定性嵌入器；缺省构造 ``HashEmbedding()``。
    """

    def __init__(self, embedding: Optional[HashEmbedding] = None) -> None:
        self.embedding = embedding or HashEmbedding()
        self._buckets: Dict[str, Dict[str, Dict[str, Any]]] = {
            kind: {} for kind in VECTOR_KINDS
        }

    def upsert(self, record_id: str, text: str, kind: str, payload: Optional[Dict[str, Any]] = None) -> None:
        """写入一条向量记录；同 id 覆盖。"""
        if kind not in VECTOR_KINDS:
```

**`mini_lightrag/docstatus.py · 第 22–35 行`（mini 内核）**

```python
class DocStatusStorage:
    """文档状态表：doc_id → 状态记录。"""

    def __init__(self) -> None:
        self._records: Dict[str, Dict[str, Any]] = {}

    def set_status(
        self,
        doc_id: str,
        status: DocStatus,
        error: Optional[str] = None,
    ) -> None:
        """写入 / 更新文档状态；``error`` 仅在 failed 时保留。"""
        self._records[doc_id] = {
```

### 0.2.4 抽象与后端分离的工程意义

抽象基类在前、后端实现在后，是这套代码能在本地零依赖跑起来、又能换到生产后端的关键原因。教学阶段用 JSON 与内存实现就能跑通全链路，契约不变；生产阶段把注册表指向 PG、Neo4j、Milvus 等后端，业务算子（抽取、归并、检索）不需要改动调用方式。

对照两侧可以先记一句分工：真实侧的厚度在多后端适配、持久化、并发与故障恢复，mini 侧只保留主线契约。mini 的图存储无图算法、无持久化、无事务；向量是词哈希分桶的确定性向量，不表达真实语义；状态表只在内存记录。这些简化在第 6 章对照真实后端清单时还会回到，前置课先建立“抽象契约稳定、后端可替换”的结构直觉。

抽象层还决定了故障定位的顺序：一个读写异常先判断落在契约的哪一类存储上，再看是抽象方法签名问题还是后端实现问题。例如读不到实体画像，先确认调用走的是 KV 接口还是图接口，再核对对应后端的命名空间与工作区；这样在后端从本地 JSON 换成 PostgreSQL 或 Neo4j 时，业务算子的排查路径保持不变。第 6 章会按 KV、向量、图、文档状态四类逐一列出真实现役后端、废弃映射与所需环境变量，前置课只需记住“四类存储各有一组可替换后端，接口由基类锁定”。

## 0.3 图 RAG 在 RAG 12 组成中的位置

### 0.3.1 RAG 十二个组成与 LightRAG 落点

不按产品界面，而按机制链路，一套 RAG 系统可以拆成十二个组成：加载、切分、嵌入、索引、图抽取、画像、存储、检索、重排、组装、生成、评测。加载负责把文档接进入站队列；切分负责把长文档切成片段；嵌入负责把文本转成向量；索引负责把片段、实体、关系写入对应存储；图抽取负责从片段中识别实体与关系；画像负责沉淀实体/关系的描述、类型与来源集合；存储负责四类后端分工落库；检索负责按问题取回候选证据；重排负责对候选二次打分；组装负责合并去重并按预算裁剪上下文；生成负责把证据拼成提示词并产出答案；评测负责度量抽取、检索与端到端质量。

十二个组成在 LightRAG 中的落点如下表，正文每章会回到这张表：

| 组成 | 真实侧落点 | mini 模块 | 解决的问题 |
| --- | --- | --- | --- |
| 加载 | `lightrag.py` 入站入口与 `pipeline.py` 排队 | `pipeline.py` | 文档接入、去重、状态流转 |
| 切分 | `lightrag/chunker/` F/R/V/P 策略 | `chunker.py` | 长文档切成带定位信息的片段 |
| 嵌入 | `llm/` 嵌入函数与三类向量写入 | `embedding.py` | 文本向量化，提供相似度计算 |
| 索引 | 四类存储写入管线 | `pipeline.py` | 片段、实体、关系落库与跟踪 |
| 图抽取 | `operate.py` 抽取算子，EXTRACT 角色 | `extract.py` | 片段中识别实体与关系 |
| 画像 | `full_entities`/`full_relations` KV 与跟踪行 | `kv.py`、`merge.py` | 描述、类型、关键词与来源沉淀 |
| 存储 | `kg/` 四类后端注册表 | `graph.py`/`kv.py`/`vectorstore.py`/`docstatus.py` | 图、键值、向量、状态分工落库 |
| 检索 | 双级关键词、图遍历与 chunk 向量召回 | `keywords.py`/`query.py` | 按问题取回实体、关系、片段 |
| 重排 | `rerank.py`，可选重排模型 | `rerank.py` | 候选二次打分，未配降级原序 |
| 组装 | 上下文合并、去重与预算裁剪 | `query.py` | 证据合并后按 token 预算取舍 |
| 生成 | QUERY 角色提示词渲染与拒答 | `prompts.py`/`query.py` | 证据组织成答案，证据不足拒答 |
| 评测 | `evaluation/` RAGAS、离线召回与配对对比 | `eval.py` | 抽取、检索与端到端质量度量 |

读这张表时注意：组成按机制划分，不按代码目录一一对应；同一个 `operate.py` 会横跨图抽取、画像归并与检索算子，mini 侧为教学把它们压在少数几个模块里，真实侧按资源与职责拆成更多文件。

把链路拆成十二个组成的意义，是便于定位每个机制的输入与产物：加载的产物是待摄入文档，切分的产物是带定位信息的片段，嵌入的产物是向量，图抽取的产物是实体与关系，画像的产物是归并后的描述与来源集合，存储的产物是可被检索访问的后端记录，检索的产物是候选证据清单，重排的产物是排序后的候选，组装的产物是预算内上下文，生成的产物是带来源口径的答案，评测的产物是各环节质量读数。后续章节按这张表逐章展开，每章开头都会回到本表说明本章对应哪个组成、输入是什么、产物落到哪类存储。

### 0.3.2 LightRAG 独有的机制：图抽取、画像、双级关键词、五模式

通用向量 RAG 的链路通常止于“切分、嵌入、片段召回、组装、生成”，LightRAG 在其上叠加了四类图谱侧机制。第一是图抽取：每篇片段经 EXTRACT 角色模型抽取实体与关系，允许文本模式与 JSON 模式，并在抽取结果不理想时追加一轮 gleaning 补抽；抽取产物经名称规范化与描述合并后入图。第二是画像：实体与关系在归并后沉淀为节点/边属性、`full_entities`/`full_relations` KV 快照，以及实体/关系到片段的贡献跟踪行，三层共同支撑归因、引用回溯与删除判定。第三是双级关键词：查询侧抽出 high-level 与 low-level 两级关键词，high-level 驱动关系主题检索，low-level 驱动实体定位检索，清单为空时跨清单兜底。第四是五种检索模式：naive 只走 chunk 向量；local 用 low-level 查实体再取一跳邻居；global 用 high-level 查关系；hybrid 合并 local 与 global；mix 在 hybrid 之上再拼 naive chunk 召回；另有 `bypass` 旁路不走检索直接调查询角色模型。

查询模式的字面量与默认值在真实侧 `QueryParam.mode` 上声明，下面这段是字段定义头部：

**`lightrag/base.py · 第 96–115 行`（真实源码）**

```python
class QueryParam:
    """Configuration parameters for query execution in LightRAG."""

    mode: Literal["local", "global", "hybrid", "naive", "mix", "bypass"] = "mix"
    """Specifies the retrieval mode:
    - "local": Focuses on context-dependent information.
    - "global": Utilizes global knowledge.
    - "hybrid": Combines local and global retrieval methods.
    - "naive": Performs a basic search without advanced techniques.
    - "mix": Integrates knowledge graph and vector retrieval.
    """

    only_need_context: bool = False
    """If True, only returns the retrieved context without generating a response."""

    only_need_prompt: bool = False
    """If True, only returns the generated prompt without producing a response."""

    response_type: str = "Multiple Paragraphs"
    """Defines the response format. Examples: 'Multiple Paragraphs', 'Single Paragraph', 'Bullet Points'.
```

口径要点：模式字面量为 `local`、`global`、`hybrid`、`naive`、`mix`、`bypass`，默认 `"mix"`，不是 naive；`bypass` 是不走检索的旁路，不能算作第六种检索模式。mini 侧 `QueryMode` 枚举保留 naive、local、global、hybrid、mix 五种，`bypass` 仅在真实侧口径中出现，第 11 章会讲清两侧边界：

**`mini_lightrag/query.py · 第 44–56 行`（mini 内核）**

```python
class QueryMode(str, Enum):
    """查询模式枚举，对应真实侧 ``QueryParam.mode``。"""

    NAIVE = "naive"
    LOCAL = "local"
    GLOBAL = "global"
    HYBRID = "hybrid"
    MIX = "mix"


def _mode_names() -> List[str]:
    return sorted(m.value for m in QueryMode)

```

### 0.3.3 索引链与检索链在命名空间上的衔接

索引链与检索链共用同一批存储命名空间，这是图谱索引能被查询遍历的前提。真实侧 `namespace.py` 集中声明全部 KV、向量、图与文档状态命名空间：

**`lightrag/namespace.py · 第 8–23 行`（真实源码）**

```python
    KV_STORE_FULL_DOCS = "full_docs"
    KV_STORE_TEXT_CHUNKS = "text_chunks"
    KV_STORE_LLM_RESPONSE_CACHE = "llm_response_cache"
    KV_STORE_FULL_ENTITIES = "full_entities"
    KV_STORE_FULL_RELATIONS = "full_relations"
    KV_STORE_ENTITY_CHUNKS = "entity_chunks"
    KV_STORE_RELATION_CHUNKS = "relation_chunks"
    KV_STORE_CHUNK_KG_REFS = "chunk_kg_refs"

    VECTOR_STORE_ENTITIES = "entities"
    VECTOR_STORE_RELATIONSHIPS = "relationships"
    VECTOR_STORE_CHUNKS = "chunks"

    GRAPH_STORE_CHUNK_ENTITY_RELATION = "chunk_entity_relation"

    DOC_STATUS = "doc_status"
```

命名空间口径上，8 个 KV 覆盖全文快照、片段快照、LLM 缓存、实体画像、关系画像与贡献跟踪行；3 个向量桶分别对应实体、关系与 chunk；1 个图存储承载节点与边；1 个文档状态存储管理摄入状态机。写入侧把抽取与归并产物落进这些命名空间，读取侧按同一批名字取回证据，两侧不需要互相知道对方用了哪种后端。

索引阶段主循环在 `pipeline.py` 中，依次完成分块、逐片段抽取、更新图谱与更新文档状态：

**`lightrag/pipeline.py · 第 1730–1745 行`（真实源码）**

```python
    async def apipeline_process_enqueue_documents(
        self, _holding_busy: bool = False, token: str | None = None
    ) -> None:
        """
        Process pending documents by splitting them into chunks, processing
        each chunk for entity and relation extraction, and updating the
        document status.

        1. Get all pending, failed, and abnormally terminated processing documents.
        2. Validate document data consistency and fix any issues
        3. Split document content into chunks
        4. Process each chunk for entity and relation extraction
        5. Update the document status

        ``_holding_busy`` (internal): when True the caller already owns the
        ``busy`` slot and hands it to this run atomically — used by
```

抽取入口算子 `extract_entities` 接收片段字典、全局配置与管线状态，返回节点与边列表：

**`lightrag/operate.py · 第 4725–4735 行`（真实源码）**

```python
async def extract_entities(
    chunks: dict[str, TextChunkSchema],
    global_config: dict[str, str],
    pipeline_status: dict = None,
    pipeline_status_lock=None,
    llm_response_cache: BaseKVStorage | None = None,
    text_chunks_storage: BaseKVStorage | None = None,
    truncation_tally: TokenLimitTruncationTally | None = None,
) -> list:
    """Extract entities and relations from ``chunks``.

```

mini 侧编排引擎 `LightRAGEngine` 把索引链压缩为 `insert` 一次调用，检索链压缩为 `query` 一次调用，引擎工厂与类定义如下：

**`mini_lightrag/pipeline.py · 第 41–60 行`（mini 内核）**

```python
def create_engine(
    config: Optional[Config] = None,
    llm: Optional[RoleLLM] = None,
    embedding: Optional[HashEmbedding] = None,
) -> LightRAGEngine:
    """引擎工厂：按可选配置构造 ``LightRAGEngine``（教学便利函数）。"""
    return LightRAGEngine(config=config, llm=llm, embedding=embedding)


class LightRAGEngine:
    """mini_lightrag 编排引擎。

    口径说明（重复文档）：``insert`` 对已存在的 ``doc_id`` 抛 ``ConflictError``，
    不做静默 upsert；如需重写，先 ``delete_doc`` 再插入。对应真实侧去重 /
    upsert 分支中的“拒绝冲突”口径。
    """

    def __init__(
        self,
        config: Optional[Config] = None,
```

### 0.3.4 评测组成的诚实口径

评测在十二个组成中位于最后一环，但口径需要提前说清。真实侧 `evaluation/` 只有 RAGAS 答案质量对接（faithfulness、answer_relevance、context_recall、context_precision，由外部 RAGAS 库打分）、离线 oracle 召回检查与配对 run 对比三类；仓库内没有图构建抽取 precision/recall/重复率指标，也没有五种模式并排跑的评测 harness，评测请求体固定 `mode=mix`。第 22、23 章的五模式对比与图谱抽取指标按 mini_lightrag 契约讲，属于教学度量，不反写为真实侧已内置的能力。

## 0.4 一次抽取到一次查询的走查

### 0.4.1 摄取：从文档到四类存储

前置案例 `prelude_01_first_ingest_to_query` 用一篇虚构文档走完最小闭环。快照 0.4.1 节记录：文档 `doc_id: "doc-a"`，正文为“星舟物流是一家区域物流企业，总部设在南山。星舟物流在南山区建成智能分拨中心，分拨中心部署了自动分拣线。自动分拣线由星舟科技提供，每天可处理十二万件包裹。”

摄取统计 `ingest_stats: {"chunks": 1, "documents": 1, "entities": 4, "errors": 0, "relations": 3}`，即 1 个片段、1 篇文档、4 个实体、3 条关系、0 个错误。引擎统计 `stats` 为：`chunks: 1`，文档状态 `failed: 0`、`pending: 0`、`processed: 1`、`processing: 0`，`documents: 1`，`entities: 4`，`entity_kv: 4`，图 `described_nodes: 4`、`edges: 3`、`nodes: 4`，LLM 缓存 `hits: 0`、`misses: 0`、`size: 0`，`relation_kv: 3`，`relations: 3`，`vectors: 8`。

这组数字对应四类存储的写入结果：片段 1 条进 chunk KV 与 chunk 向量；4 个实体进图节点、实体画像 KV 与实体向量；3 条关系进图边、关系画像 KV 与关系向量；文档状态置为 processed。向量 8 条即实体 4 加关系 3 加 chunk 1。需要强调，以上数值全部来自 mini 引擎的离线快照，真实侧在本教程环境不可运行，不能据此推断真实侧抽取结果。

真实侧摄取入口 `ainsert` 的文档注释说明其固定走 F 策略分块，API Server 不走这个方法，而走入队加处理的管线：

**`lightrag/lightrag.py · 第 3406–3430 行`（真实源码）**

```python
    async def ainsert(
        self,
        input: str | list[str],
        split_by_character: str | None = None,
        split_by_character_only: bool = False,
        ids: str | list[str] | None = None,
        file_paths: str | list[str] | None = None,
        track_id: str | None = None,
    ) -> str:
        """Async insert documents with checkpoint support (fixed-token chunking only).

        SDK convenience entry point. It **always** chunks with the fixed-token
        (F) strategy: ``process_options`` is intentionally not passed, so the
        document runs the F chunker. ``split_by_character`` /
        ``split_by_character_only`` are F-strategy runtime args; the rest of
        the F config (``chunk_token_size`` / ``chunk_overlap_token_size``,
        seeded from ``CHUNK_F_SIZE`` / ``CHUNK_SIZE`` etc.) comes from
        ``addon_params['chunker']['fixed_token']``. ``ainsert`` cannot select
        the recursive-character (R), semantic-vector (V), or paragraph-semantic
        (P) strategies.

        The LightRAG **server / REST API does not call this method** — it
        ingests via :meth:`apipeline_enqueue_documents` +
        :meth:`apipeline_process_enqueue_documents` with a per-document
        ``process_options`` selector, which is how F/R/V/P/C are chosen there.
```

分块字母到内部策略名的唯一映射在管线中维护：`"F"` 对应 `fixed_token`，`"R"` 对应 `recursive_character`，`"V"` 对应 `semantic_vector`，`"P"` 对应 `paragraph_semantic`：

**`lightrag/pipeline.py · 第 551–554 行`（真实源码）**

```python
    "F": "fixed_token",
    "R": "recursive_character",
    "V": "semantic_vector",
    "P": "paragraph_semantic",
```

抽取产物归并入图的入口是 `merge_nodes_and_edges`，携带实体/关系 KV 与片段贡献跟踪：

**`lightrag/operate.py · 第 4140–4155 行`（真实源码）**

```python
async def merge_nodes_and_edges(
    chunk_results: list,
    knowledge_graph_inst: BaseGraphStorage,
    entity_vdb: BaseVectorStorage,
    relationships_vdb: BaseVectorStorage,
    global_config: dict[str, str],
    full_entities_storage: BaseKVStorage = None,
    full_relations_storage: BaseKVStorage = None,
    doc_id: str = None,
    pipeline_status: dict = None,
    pipeline_status_lock=None,
    llm_response_cache: BaseKVStorage | None = None,
    entity_chunks_storage: BaseKVStorage | None = None,
    relation_chunks_storage: BaseKVStorage | None = None,
    current_file_number: int = 0,
    total_files: int = 0,
```

mini 侧 `insert` 批量导入文档，逐条归一化 doc_id、判重后进入摄取流程：

**`mini_lightrag/pipeline.py · 第 85–97 行`（mini 内核）**

```python
    def insert(self, docs: Sequence[Any]) -> IngestStats:
        """批量导入文档。

        输入每条可为 ``(doc_id, text)`` 元组，或 ``{"doc_id": ..., "text": ...}``
        字典；缺省 doc_id 自动分配 ``doc-N``。重复 doc_id 抛 ``ConflictError``。
        """
        stats = IngestStats()
        for raw in docs:
            doc_id, text = self._normalize_doc(raw)
            self._ensure_not_duplicate(doc_id)
            self._ingest_one(doc_id, text, stats)
        return stats

```

### 0.4.2 naive 查询：纯 chunk 向量召回

快照 0.4.2 节记录 naive 查询。问题为“星舟物流的自动分拣线由谁提供”，`mode: "naive"`；上下文来源标签 `context_kinds: ["chunk"]`，来源清单 `sources: ["chunk:chk-0001"]`，上下文 token 估算 `context_token_estimate: 76`。成本记账为 `chunks_hit: 1`、`entities_hit: 0`、`relations_hit: 0`、`llm_calls: 1`、`prompt_tokens: 123`、`response_tokens: 39`。

naive 路径的口径要点：不抽关键词，图谱数组为空，只把问题向量化后在 chunk 向量桶里召回；因此证据只有 1 条 chunk，实体命中与关系命中均为 0。快照中的答案文本由脚本化模型按证据拼装，只演示上下文组织形态，不代表真实模型生成质量；token 估算为教学口径（中文单字、其余四字符近似），数值不可与真实分词结果直接比较。

### 0.4.3 local 查询：关键词到实体到一跳邻居

快照 0.4.3 节记录同一问题的 local 查询。上下文来源标签为 `context_kinds: ["entity", "relation", "chunk", "entity"]`，来源清单 `sources: ["chunk:chk-0001", "entity:南山分拨中心", "entity:星舟物流", "relation:星舟物流->南山分拨中心"]`，共 4 条证据：2 个实体、1 条关系、1 个 chunk。上下文 token 估算 `context_token_estimate: 155`。成本记账为 `chunks_hit: 1`、`entities_hit: 2`、`relations_hit: 1`、`llm_calls: 1`、`prompt_tokens: 226`、`response_tokens: 39`。

对照 naive 与 local 可以看清图谱检索的增量：naive 只取回 1 条 chunk，76 token；local 在 chunk 之外又取回 2 个实体与 1 条关系，共 4 条证据，155 token。local 路径先用 low-level 关键词定位种子实体，再取一跳邻居与触边关系，最后补相关片段；实体与关系描述进入上下文后，提示词体积随之上升，`prompt_tokens` 从 123 升到 226。这一“图谱证据增加上下文厚度”的权衡，是第 11 章五种模式成本对照的最小直觉样本。

mini 侧 `run_query` 按模式分支：先抽关键词，再走对应检索构建上下文，组装后渲染提示词交给 QUERY 角色脚本模型；证据不足时置 `insufficient` 并返回固定拒答文案：

**`mini_lightrag/query.py · 第 231–250 行`（mini 内核）**

```python
def run_query(engine: Any, query: str, param: Optional[QueryParam] = None) -> QueryResult:
    """按模式检索并生成答案（mini 生成走 QUERY 角色脚本 LLM）。

    对应真实侧 ``aquery`` / ``query`` 主链路：关键词抽取 → 模式检索 → 上下文组装
    → prompt 渲染 → 生成；证据不足时置 ``insufficient`` 并返回拒答文案。
    """
    param = param or QueryParam()
    mode = param.mode.lower()
    if mode not in _mode_names():
        raise QueryError(f"unknown query mode: {mode}")

    keywords = extract_keywords(query, getattr(engine, "llm", None))

    if mode == QueryMode.NAIVE.value:
        # 纯向量路径。
        contexts = build_naive_context(engine, query, param)
    elif mode == QueryMode.LOCAL.value:
        contexts = build_local_context(engine, keywords, param)
    elif mode == QueryMode.GLOBAL.value:
        contexts = build_global_context(engine, keywords, param)
```

### 0.4.4 调用链锚点：真实侧查询入口

真实侧查询对外包装入口是 `aquery`，转发到查询生成链路，保留向后兼容的返回格式；它与索引链通过同一批存储命名空间衔接：

**`lightrag/lightrag.py · 第 6797–6810 行`（真实源码）**

```python
    async def aquery(
        self,
        query: str,
        param: QueryParam = QueryParam(),
        system_prompt: str | None = None,
    ) -> str | AsyncIterator[str]:
        """
        Perform a async query (backward compatibility wrapper).

        This function is now a wrapper around aquery_llm that maintains backward compatibility
        by returning only the LLM response content in the original format.

        Args:
            query (str): The query to be executed.
```

回到 `prelude_01` 快照本身，三节顺序对应一次完整闭环：0.4.1 先看摄取后的片段、实体、关系与四类存储计数，确认文档切成 1 块、抽出 4 实体 3 关系；0.4.2 看 naive 路径只召回 chunk 的证据集合与 token 估算；0.4.3 看 local 路径经实体、关系再到片段的证据集合与成本增量。读快照时按“输入文档—中间产物—输出形态”的顺序核对，不要只看最终答案文本。这个案例与 `demo_01` 成本模型、`demo_11` 五模式对照在后续章节反复出现，前置课先跑通闭环，再在正文中逐层下钻。

两侧调用链的对应关系也先固定下来：真实侧索引链是 `ainsert` 入队、管线分块、`extract_entities` 抽取、`merge_nodes_and_edges` 归并入图，mini 侧压成 `LightRAGEngine.insert` 一次调用；真实侧检索链是 `aquery` 转发到查询算子，关键词抽取、图遍历、向量召回、上下文组装依次进行，mini 侧压成 `run_query` 一次调用。快照里的计数与 token 估算全部来自 mini 引擎的确定性运行，只用于核对链路形态与字段口径，不代表真实模型在真实后端上的抽取质量与成本。

前置课至此建立了三张地图：仓库与子包地图、四类存储抽象地图、RAG 组成与图谱机制地图。进入第一篇之前，建议先跑通两个前置案例，确认快照与本地输出一致；正文中遇到未解释的术语，可回到 0.3 的组成表与附录术语表定位。第一篇从定位与成本模型讲起，先把图 RAG 与普通向量 RAG、与其它 GraphRAG 路线的成本差异讲清，再沿摄取链路逐段展开分块、抽取、归并、画像与存储。

# 第一篇 图索引

本篇沿"文档进入系统后如何被加工成一张可检索的知识图谱"这条索引链路展开。第 1 章先建立 LightRAG 与 GraphRAG 在成本模型上的根本分野，把索引阶段与查询阶段的 LLM 调用、token 记账口径讲清楚；第 2 章到第 7 章依次下钻分块、抽取、归并建图、画像持久化、四类存储与增量删除七个环节。本篇所有真实侧内容只做源码锚点精读，运行结果一律来自 mini_lightrag 离线案例与对应快照，不在讲义中编造任何真实模型实测数字。

## 第 1 章 定位与成本模型：与 GraphRAG 的 token/调用差异

### 一、本章目标与前置

本章要回答一个选型问题：LightRAG 相比 Microsoft GraphRAG 路线，在索引成本与查询成本上分别怎么记账，差异从架构哪一层产生，不同查询频次与语料规模下成本优势如何反转。前置概念是 RAG 的两个阶段：索引阶段把文档切分、抽取实体关系、写入图谱与向量库；查询阶段按关键词或语义召回证据、组装上下文、交由 LLM 生成答案。本章不展开图谱遍历、上下文预算裁剪的内部细节，只把两阶段的调用次数、token 上限与默认预算口径钉住，后续第 2 章到第 7 章沿索引链路逐段展开。

阅读本章先记住一条主线：GraphRAG 路线在索引阶段额外做一层社区聚类并为每个离线社区生成报告，这部分固定成本在查询前一次性支付；LightRAG 不做社区聚类、不生成社区报告，索引阶段只保留实体关系抽取，聚合类问题放到查询阶段按需在图谱与向量库上完成。理解这条分野，才能读懂后续章节里"为什么没有社区编号字段""为什么查询模式里没有按社区取数""为什么标签按度数排序"这类设计选择。成本模型还必须区分调用次数与 token 规模两条线：调用次数取决于 chunk 数、补抽轮次与模式分支，token 规模取决于命中的节点、边与片段数量，两者不能混在一个数字里比较。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 社区报告（community report） | GraphRAG 路线在离线阶段对图做社区聚类后，为每个社区生成的摘要报告；LightRAG 不产出此类产物 | lightrag/prompt.py |
| 按需检索（on-demand retrieval） | 不预先固化聚合结论，查询时按问题在图谱与向量库上实时召回证据的检索方式 | lightrag/operate.py |
| 索引阶段（indexing） | 文档切分、抽取实体关系、归并建图、画像与向量写入的整条写入链路 | lightrag/pipeline.py |
| 查询阶段（querying） | 关键词抽取、图/向量召回、上下文组装与生成答案的整条读取链路 | lightrag/lightrag.py |
| 抽取记录上限 | 单次抽取允许产出的实体与关系总行数上限，默认 100 | lightrag/constants.py |
| 实体数上限 | 单次抽取允许产出的实体行数上限，默认 40 | lightrag/constants.py |
| 抽取输入 token 护栏 | 限制送入抽取 LLM 的上下文规模的阈值，默认 20480；0 表示关闭该护栏 | lightrag/operate.py |
| QueryCost | mini 侧一次查询或抽取的成本记账结构，记录提示词、响应 token 与调用次数 | mini_lightrag/types.py |

### 三、真实源码逐段讲解

真实侧 README 在成本定位上写得很直接：LightRAG 不依赖低效的社区报告与多跳推理来回答复杂问题，从而同时压低索引阶段与查询阶段的 LLM 调用次数。下面这段是该定位的原文锚点：

**`README.md · 第 299–299 行`（真实源码）**

```markdown
- **Extreme Retrieval Efficiency & Low Cost:** LightRAG does not rely on inefficient community reports or multi-hop reasoning for complex queries. This drastically reduces the number of LLM calls required during both the indexing and querying phases, significantly lowering response latency and LLM computational costs.
```

读这段要区分两个阶段的成本来源。索引阶段的固定成本主要是逐 chunk 的抽取 LLM 调用，调用次数随 chunk 数线性增长；GraphRAG 路线在此之上还要叠加社区检测与逐社区报告生成的额外调用，报告生成本身也是 LLM 调用，且社区规模越大、报告越长。查询阶段的变动成本则来自每个问题触发的召回与生成：LightRAG 不预先持有社区报告，聚合类问题的相关实体与关系要在查询时通过关键词与图谱遍历现取，因此单次查询的上下文规模取决于命中的节点与边，而不是预先算好的报告文本。这意味着两条路线的成本曲线形状不同：GraphRAG 是"重索引、轻查询"，LightRAG 是"轻索引、按需查询"，哪条更省取决于查询频次、语料规模与问题类型。

抽取环节的成本上限在常量簇里集中定义，包括记录总行数、实体行数与单次抽取输入 token 上限：

**`lightrag/constants.py · 第 36–48 行`（真实源码）**

```python
DEFAULT_MAX_EXTRACTION_RECORDS = 100
DEFAULT_MAX_EXTRACTION_ENTITIES = 40

# Number of description fragments to trigger LLM summary
DEFAULT_FORCE_LLM_SUMMARY_ON_MERGE = 8
# Max description token size to trigger LLM summary
DEFAULT_SUMMARY_MAX_TOKENS = 1200
# Recommended LLM summary output length in tokens
DEFAULT_SUMMARY_LENGTH_RECOMMENDED = 600
# Maximum token size sent to LLM for summary
DEFAULT_SUMMARY_CONTEXT_SIZE = 12000
# Maximum token size allowed for entity extraction input context
DEFAULT_MAX_EXTRACT_INPUT_TOKENS = 20480
```

这里的口径要逐条记牢：`DEFAULT_MAX_EXTRACTION_RECORDS` 是实体加关系的总行数上限，默认 100；`DEFAULT_MAX_EXTRACTION_ENTITIES` 是实体行数上限，默认 40；`DEFAULT_MAX_EXTRACT_INPUT_TOKENS` 是送入抽取 LLM 的上下文规模护栏，默认 20480。描述合并触发 LLM 摘要的阈值也在同一簇常量里：片段数达到 8 才触发 LLM 摘要，摘要输出上限 1200 token，推荐摘要长度 600 token，摘要上下文规模上限 12000。这些数字是索引阶段成本的天花板，不是默认就会用到的量；只有描述片段累积到阈值，才会为摘要再发一次 LLM 调用。

索引阶段的 LLM 调用可以拆成三条增量来源：第一条是逐 chunk 的主抽取调用，次数随 chunk 数线性增长，是索引成本的主体；第二条是 gleaning 补抽调用，仅当配置大于 0 时为满足条件的 chunk 追加一轮，空补抽不产生产物也不追加有效调用；第三条是描述合并阶段的 LLM 摘要调用，仅当同一实体或关系的描述片段累积到 8 条且 token 未超上下文规模时触发。三条来源各自独立计数，评估索引成本时不能只看 chunk 数，还要把补抽比例与描述合并密度估进去。

调用次数与 token 规模要分开记账。调用次数决定模型网关的计费档位与并发占用，token 规模决定单次请求的上下文成本与时延；抽取阶段的输入 token 来自 chunk 正文与提示词，查询阶段的上下文 token 来自命中的实体、关系与片段。LLM 响应缓存按提示词哈希命中复用，命中时不再发调用，因此重复抽取同一段落会摊薄调用次数，但缓存不带 TTL，存量命中一直保留到显式清理。

查询阶段的上下文预算在另一组常量里：实体/关系召回默认 top_k 40，chunk 召回默认 chunk_top_k 20，实体上下文子预算 6000 token，关系子预算 8000 token，总预算 30000 token，余弦阈值默认 0.2，相关片段数默认 5。这套预算是查询阶段的成本地板，第 12 章会展开总预算如何在系统提示、图谱上下文、chunk 上下文与 200 缓冲之间分配。并发口径上，LLM 异步并发默认 4，插入并行度默认 3，嵌入函数并发默认 8，归并重建阶段的信号量是 LLM 异步并发的两倍；并发只影响吞吐与时延，不改变单次调用的 token 记账。

把两条路线放回同一坐标系：GraphRAG 的离线固定成本里，社区检测本身不调 LLM，但逐社区报告生成是批量 LLM 调用，报告数量与长度随图谱规模增长；LightRAG 跳过这部分，把聚合判断推迟到查询时。代价是查询时要现找相关实体与关系，问题覆盖面越宽、命中节点越多，单次查询上下文越大。选型时可以用抽样问题分别估算离线调用与单次查询上下文，再按预期月查询次数折算总成本，而不是只比较索引一次的快慢。

mini 侧把成本抽象成一个纯记账结构。`QueryCost` 不连接真实模型，只记录提示词 token、响应 token、调用次数与命中的实体/关系/片段数，token 数字按中文单字、其余四字符近似估算，不可与真实分词器结果直接比较：

**`mini_lightrag/types.py · 第 150–167 行`（mini 内核）**

```python
class QueryCost:
    """一次查询 / 抽取的成本记账，对应真实侧 ``pipeline_metrics`` 与 token 统计。

    Attributes:
        prompt_tokens: 估算输入 token。
        response_tokens: 估算输出 token。
        llm_calls: LLM 调用次数。
        entities_hit: 命中实体数。
        relations_hit: 命中关系数。
        chunks_hit: 命中片段数。
    """

    prompt_tokens: int = 0
    response_tokens: int = 0
    llm_calls: int = 0
    entities_hit: int = 0
    relations_hit: int = 0
    chunks_hit: int = 0
```

字段职责上，`prompt_tokens` 与 `response_tokens` 分别累计输入输出估算量，`llm_calls` 记录调用次数，`entities_hit`、`relations_hit`、`chunks_hit` 分别记录三类证据命中数。这套拆分对应真实侧 pipeline_metrics 的抽取 token、重试次数与进度事件：真实侧把索引与查询两条线的计量分开落指标，mini 用一个结构承载，便于快照逐字复现。

mini 的 `ScriptedLLM` 在每次 `complete` 调用时同步记账：把提示词与响应分别估算 token 累加进 `token_usage`，并把调用次数加一。调用队列按角色分桶，脚本耗尽后返回空串而不发起网络请求，因此成本记账是确定性的、可被快照逐字复现的：

**`mini_lightrag/llm.py · 第 68–105 行`（mini 内核）**

```python
class ScriptedLLM:
    """按脚本出队的确定性 LLM。

    机制：构造时传入脚本；``complete`` 按角色取对应队列，弹出第 N 条响应。
    脚本形态：

    - ``Dict[LLMRole, List[str]]``：按角色分桶；
    - ``List[str]``：所有角色共用一条队列；
    - ``str``：单条固定响应（重复使用）。

    Args:
        script: 响应脚本（见上）。
        model_label: 模型标签，记账与展示用。
    """

    def __init__(
        self,
        script: Optional[Union[Dict[str, List[str]], List[str], str]] = None,
        model_label: str = "scripted-model",
    ) -> None:
        self.model_label: str = model_label
        self._buckets: Dict[str, List[str]] = OrderedDict()
        self._single: Optional[str] = None

        if isinstance(script, dict):
            for role, items in script.items():
                key = _normalize_role(role).value
                self._buckets[key] = list(items)
        elif isinstance(script, list):
            self._buckets["*"] = list(script)
        elif isinstance(script, str):
            self._single = script
        self.calls: List[Dict[str, Any]] = []
        self.token_usage: Dict[str, int] = {
            "prompt_tokens": 0,
            "response_tokens": 0,
            "calls": 0,
        }
```

对照真实侧：真实 LLM 客户端按角色走网络调用，token 统计由 pipeline_metrics 与 LLM 响应侧共同汇总，重试与补抽也各自计入调用次数；mini 用脚本队列替代网络模型，用 `QueryCost` 与 `token_usage` 替代真实计量。两者记账字段一一对应，但数值口径不同：mini 的 token 是字符近似，真实侧是 tiktoken 精确分词，跨口径比较只能比结构与趋势，不能比绝对数值。

### 四、动手验证

运行命令：`python demos/run_all.py --only demo_01`。快照 `outputs/expected/demo_01_positioning_cost.txt` 的 1.1 节是 mini 四篇虚构语料的记账基线：`documents: 4`、`chunks: 4`、`entities: 13`、`relations: 11`；`model_note` 明确写着"教学模型，非实测；调用数为公式记账，token 为 mini 估算口径"，这一口径必须原样保留，不能把快照里的数字说成真实模型实测。

1.2 节是 GraphRAG 式离线固定成本（一次性、查询前支付）：`extract_calls` 为 8（每 chunk 2 次、共 4 chunk），`community_report_calls` 为 2（2 个社区），`offline_fixed_calls` 合计 10。1.3 节是 LightRAG 按需路线各模式单次查询的上下文 token：naive `context_tokens: 278`、`entries: 4`、`llm_calls: 1`；local `380`、`10`、`1`；global `222`、`7`、`1`；hybrid `286`、`10`、`1`；mix `286`、`10`、`1`。每个模式的生成调用都是 1 次，差异只在召回上下文的条目数与 token 数；注意这五个模式的 token 是 mini 估算口径，不对应真实分词器结果。

1.3 节五个模式的上下文规模排序也反映召回覆盖：global 只取关系描述，条目最少、token 最低；local 同时取实体与关系；hybrid 合并 local 与 global；mix 再叠加 naive 的 chunk 片段。naive 不抽关键词、图谱数组为空，只靠 chunk 向量召回，因此条目构成与图谱类模式不同。这组数字用于理解模式间成本差，不代表真实模型在同等语料上的实测 token。

1.4 节是累计 LLM 调用数对照（N 次查询、公式记账）：查询 1 次时 GraphRAG 合计 11 次、LightRAG 合计 2 次、节省 9 次；查询 10 次时两侧都是 20 次、节省 0；查询 100 次时 GraphRAG 110 次、LightRAG 200 次、节省为负 90。这条曲线说明成本对比的结论依赖查询次数与语料规模：查询越少、语料越大，离线固定成本越难摊薄，按需检索的边际成本优势越明显；查询频次高到一定程度，按需路线逐次召回的累积调用会反超。1.5 节结论也注明：本案例未联网核验第三方产品 benchmark 数字，跨产品对比一律定性描述。

小实验（不改快照）：在 `mini_lightrag/llm.py` 中查看 `token_usage` 的三个累计字段，再对照快照 1.3 节每个模式的 `llm_calls`，确认调用次数与脚本出队一一对应；在 `mini_lightrag/types.py` 中查看 `QueryCost` 字段，确认实体、关系、片段三类命中计数各自独立。再把 1.4 节三个查询次数点连成曲线，观察节省值从正到零再到负的反转位置，体会固定成本与边际成本的权衡。

### 五、自测题与答案

1. LightRAG 与 GraphRAG 路线在索引阶段最根本的成本差异是什么？
答：GraphRAG 路线在离线索引阶段额外做社区聚类并逐社区生成报告，属于查询前一次性支付的固定成本；LightRAG 不做社区聚类、不生成社区报告，索引阶段只做实体关系抽取，聚合结论在查询阶段按需现取，见 `README.md#L299-L299`。

2. 单次抽取的记录总行数、实体行数默认上限分别是多少？
答：记录总行数上限 `DEFAULT_MAX_EXTRACTION_RECORDS=100`，实体行数上限 `DEFAULT_MAX_EXTRACTION_ENTITIES=40`，见 `lightrag/constants.py#L36-L37`。

3. `DEFAULT_MAX_EXTRACT_INPUT_TOKENS` 默认值是多少？取值为 0 时是什么含义？
答：默认 20480；取值 0 表示关闭 gleaning 大小护栏，gleaning 不做 token 预检、照常运行，并不是禁止抽取，见 `lightrag/operate.py#L4769-L4776`。

4. 查询阶段默认的实体/关系 top_k、chunk top_k 与总 token 预算分别是多少？
答：实体/关系 `DEFAULT_TOP_K=40`，chunk `DEFAULT_CHUNK_TOP_K=20`，总预算 `DEFAULT_MAX_TOTAL_TOKENS=30000`，实体子预算 6000、关系子预算 8000，余弦阈值 0.2，见 `lightrag/constants.py#L67-L74`。

5. 快照 demo_01 中查询 1 次时 GraphRAG 与 LightRAG 的合计调用次数各是多少？
答：GraphRAG 合计 11 次，LightRAG 合计 2 次，节省 9 次，见 `outputs/expected/demo_01_positioning_cost.txt` 1.4 节 `queries=1`。

## 第 2 章 文档分块：Fix/Recursive/Vector/Paragraph 策略与文档状态

### 一、本章目标与前置

本章要回答：一篇原始文档进入系统后，被切成哪几种形态的片段，四种分块策略各自按什么边界切，配置参数的不变量与默认值是什么，以及文档在摄入链路里经历哪些状态。前置概念是 chunk 作为检索单位：抽取、画像、向量写入与引用追溯都以 chunk 为粒度，分块质量直接决定抽取覆盖与召回精度。本章不展开语义向量模型的嵌入细节，也不展开文档解析器（MinerU/Docling）的接入，只把分块策略、参数约束与状态枚举讲清。

阅读本章要区分两类参数：一类是分块窗口大小与重叠量，另一类是策略选择。真实侧策略字母表把 F/R/V/P 映射到四个内部切分器，另有 C 表示自定义回调；mini 侧对应 `fix`、`recursive`、`vector`、`paragraph` 四个策略名。文档状态则是摄入链路的调度依据，增量更新与删除都要先按状态判断文档是否已索引、是否处于终态。还要理解分块与抽取的耦合：窗口太小会切碎上下文、放大抽取调用次数，窗口太大会超出抽取输入护栏，重叠量则在边界连续性与冗余之间权衡。

分块决策本质上是在三个目标之间取舍：尽量让完整事实单元落在同一 chunk 内，避免实体与关系被切断；控制单块规模以匹配抽取输入护栏；用重叠量保留跨块边界的上下文。策略选择直接影响后续抽取覆盖：定长窗口实现简单但可能切断句子，递归打包优先保句子完整，语义向量断点落在语义转折处，段落语义策略保留文档原有结构。

选择策略时还要结合语料形态：正式公文与合同段落边界清晰，paragraph 策略能保留条款结构；口语化转写与混合文本句子零散，recursive 打包比定长更稳；需要语义断点的场景才考虑 vector 策略。策略一旦选定，后续抽取覆盖与检索粒度都受影响，应在小样本上对比首块完整度后再固定。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Fixed token 策略 | 按 token 定长滑窗切分，窗口内按字符边界对齐，对应字母 F | lightrag/chunker/token_size.py |
| Recursive character 策略 | 按段落、句子级联递归打包，超长句退回定长滑窗，对应字母 R | lightrag/chunker/recursive_character.py |
| Semantic vector 策略 | 按嵌入相似度断点划分 chunk，需要嵌入函数，对应字母 V | lightrag/chunker/semantic_vector.py |
| Paragraph semantic 策略 | 消费文档解析产出的段落 sidecar，按段落聚合，对应字母 P | lightrag/chunker/paragraph_semantic.py |
| 分块重叠（overlap） | 相邻两个 chunk 共享的窗口长度，用于避免边界信息丢失 | lightrag/chunker/ |
| 最小 chunk token 下限 | 配置入口拒绝的最小 chunk 规模，默认 64，仅约束配置入口 | lightrag/constants.py |
| DocStatus | 文档处理状态枚举，真实侧 8 个成员，mini 教学镜像 4 个成员 | lightrag/base.py |
| ChunkConfig | mini 侧分块配置，携带 chunk_size 与 chunk_overlap 并做不变量校验 | mini_lightrag/chunker.py |

### 三、真实源码逐段讲解

真实侧策略字母到内部切分器的映射集中在 pipeline 的分块分发处，F 固定 token、R 递归字符、V 语义向量、P 段落语义，C 留给自定义回调：

**`lightrag/pipeline.py · 第 551–554 行`（真实源码）**

```python
    "F": "fixed_token",
    "R": "recursive_character",
    "V": "semantic_vector",
    "P": "paragraph_semantic",
```

四种策略的边界逻辑各不相同。F 策略是 token 定长滑窗，默认窗口 1200 token、重叠 100 token，按字符边界对齐，适合结构均匀的纯文本；R 策略先按段落再按句子级联打包，`separators=None` 时走默认分隔符级联，尽量让完整句子留在同一个 chunk 内；V 策略按嵌入相似度找断点，默认 percentile 阈值、buffer_size 为 1，必须传入嵌入函数，断点落在语义转折处；P 策略消费 `.blocks.jsonl` 之类的解析 sidecar，默认窗口 2000、重叠 100，保留段落原有结构。四种策略产出的 chunk 结构一致，只是边界来源不同。

真实 chunker 存在两套接口契约：legacy 契约以六个位置参回调组织切分器，新契约按文件切片字母表分发到 F/R/V/P/C 五个策略，注册表通过 entry point 允许第三方插件接入。两套契约产出的 chunk 结构一致，差别在边界来源与参数组织方式；mini 只保留新契约对应的四个教学策略，不实现回调注册与 legacy 兼容。

分块配置解析链上，addon_params、构造参数、环境变量依次回落：`CHUNK_SIZE` 默认 1200、`CHUNK_OVERLAP_SIZE` 默认 100（`lightrag/lightrag.py#L1808-L1815`）。P 策略使用独立的 `DEFAULT_CHUNK_P_SIZE=2000`（`lightrag/constants.py#L180-L181`），不回退 `CHUNK_SIZE`。最小 chunk token 下限 `MIN_CHUNK_TOKEN_SIZE=64`（`lightrag/constants.py#L190`）只在配置入口（环境变量、构造参数、addon_params、REST 参数、文件名规则提示）生效，直接调用 chunker 函数本体时只拒绝小于 1 的值，不做 64 这个下限校验：

**`lightrag/constants.py · 第 180–190 行`（真实源码）**

```python
DEFAULT_CHUNK_P_SIZE = 2000

# MIN_CHUNK_TOKEN_SIZE: smallest chunk_token_size any configuration ingress
# accepts, for every strategy (top level and F/R/V/P sub-dicts): env
# (CHUNK_SIZE, CHUNK_{F,R,V,P}_SIZE), the LightRAG constructor,
# addon_params['chunker'], REST chunking params and filename/rule hints.
# A chunk this small carries no retrievable context and multiplies the
# extraction LLM calls, so a smaller value is treated as a misconfiguration
# and rejected rather than run. Chunker functions called directly only
# reject values below 1, so tests and SDK callers can still use tiny sizes.
MIN_CHUNK_TOKEN_SIZE = 64
```

另一组不变量在 chunker 函数本体：`chunk_overlap_token_size >= chunk_token_size` 时直接抛 ValueError，因为步长 `chunk_size - overlap` 会变成非正数。这个校验与 64 下限是两条独立规则，不能混为一谈：64 是配置层对"碎片 chunk 无检索价值"的业务约束，overlap 小于 size 是窗口算法本身的数学不变量。

参数取值还要结合抽取护栏一起看：chunk_size 过大会使单块正文逼近甚至超过抽取输入上限，导致抽取时被截断或触发护栏；chunk_size 过小则块数增多，主抽取调用次数随块数线性放大，且单块缺乏足够上下文支撑实体关系判断。overlap 用于在窗口滑动时保留边界连续，重叠量越大冗余越多，需要在上下文连续性与重复抽取成本之间折中。

chunk_id 是后续全链路的索引键：分块阶段生成的编号进入正文快照、实体关系跟踪行与向量记录，增量判重与删除归因都按它回溯。重跑分块会重新生成编号，因此重建索引时要先清旧 chunk 快照与关联画像，避免新旧编号并存造成引用错乱。

真实侧分块策略还支持自定义回调（C 字母表），第三方实现可通过注册表接入；mini 不保留这条扩展路径，只讲四种内置策略的边界口径。

分块参数变更后应重跑小样本对比：窗口大小决定单块上下文密度，重叠量决定边界冗余，策略决定断点位置；三者共同影响抽取覆盖，不能只调一个参数就下结论。

本章四种策略与真实侧 F/R/V/P 字母表一一对应，mini 策略名用全词拼写；记忆时把字母表、策略名与首块完整度差异放在一起。

文档状态枚举在真实侧共有 8 个成员，覆盖从入队到删除恢复的全流程：pending、parsing、analyzing、processing、preprocessed（已废弃）、processed、failed、deleting。其中 preprocessed 已废弃，由 analyzing 替代；deleting 只用于用户发起的删除恢复流程，永不参与摄入工作。状态推进顺序是 PENDING → PARSING → ANALYZING（可选）→ PROCESSING → PROCESSED 或 FAILED：

**`lightrag/base.py · 第 1857–1870 行`（真实源码）**

```python
class DocStatus(str, Enum):
    """Document processing status.
    Pipeline order: PENDING -> PARSING -> ANALYZING (optional) -> PROCESSING -> PROCESSED | FAILED.
    PREPROCESSED is deprecated, kept for backward compatibility.
    """

    PENDING = "pending"
    PARSING = "parsing"  # Phase 1: content extraction (parse_native/mineru/docling)
    ANALYZING = "analyzing"  # Phase 2: multimodal analysis (VLM)
    PROCESSING = "processing"  # Phase 3: entity/relation extraction
    PREPROCESSED = "preprocessed"  # Deprecated: use ANALYZING in new pipeline
    PROCESSED = "processed"
    FAILED = "failed"
    DELETING = "deleting"  # User-driven deletion recovery; never ingestion work.
```

mini 侧把状态枚举压缩为四个成员：pending、processing、processed、failed，足以支撑教学链路的状态推进与失败重试；完整的 parsing、analyzing、deleting 阶段在真实侧承担多模态解析与删除恢复职责，mini 不实现。状态记录在真实侧由 DocStatusStorage 后端维护，增量判重、失败重试、删除恢复都要先读状态再决定动作。

八个成员各对应流水线一个阶段：parsing 对应原生解析、MinerU、Docling 等文档解析阶段，analyzing 对应多模态 VLM 分析阶段，processing 对应实体关系抽取阶段；preprocessed 是旧管线遗留状态，新管线由 analyzing 替代，仅为向后兼容保留；deleting 只在用户删除文档后的恢复重试中出现，正常摄入流程不会进入该状态。failed 条目保留错误信息，供后续重试定位。

mini 的分块配置与分发对应真实侧策略表。`ChunkConfig` 在 `validate` 里逐条校验：chunk_size 必须为正，overlap 必须小于 chunk_size，overlap 不能为负；违反时抛固定文案的 `ValidationError`：

**`mini_lightrag/chunker.py · 第 41–59 行`（mini 内核）**

```python
class ChunkConfig:
    """分块配置，对应真实侧 chunker 配置项。

    Attributes:
        chunk_size: 单块字符 / 词项上限。
        chunk_overlap: 相邻块重叠量，必须小于 ``chunk_size``。
    """

    chunk_size: int = 1200
    chunk_overlap: int = 100

    def validate(self) -> None:
        """校验配置合法性，失败抛 ``ValidationError``（固定文案）。"""
        if self.chunk_size <= 0:
            raise ValidationError("chunk_size must be positive")
        if self.chunk_overlap >= self.chunk_size:
            raise ValidationError("overlap must be smaller than chunk_size")
        if self.chunk_overlap < 0:
            raise ValidationError("chunk_overlap must be non-negative")
```

`chunk_document` 按策略名分发到四个内部切分函数，未知策略名抛 `ValidationError`；产出的 `Chunk` 记录 id、正文、估算 token、doc_id 与块内顺序，片段编号与 doc_id 留空，由引擎统一回填：

**`mini_lightrag/chunker.py · 第 145–165 行`（mini 内核）**

```python
def chunk_document(
    text: str,
    strategy: str = STRATEGY_FIX,
    config: Optional[ChunkConfig] = None,
) -> List[Chunk]:
    """把一篇文档切为片段列表（片段 id / doc_id 留空，由引擎回填）。

    对应真实侧 ``chunker.registry`` 按策略名分发到具体切分器。

    Args:
        text: 文档正文。
        strategy: ``fix`` / ``recursive`` / ``vector`` / ``paragraph``。
        config: 分块配置；缺省使用默认值。

    Raises:
        ValidationError: 未知策略，或 overlap >= chunk_size（固定文案）。
    """
    cfg = config or ChunkConfig()
    cfg.validate()
    if strategy not in STRATEGIES:
        raise ValidationError(f"unknown chunk strategy: {strategy}")
```

对照真实侧：真实 chunker 以 token 为窗口口径、支持六个位置参回调的 legacy 契约与文件切片新契约两套接口；mini 以字符/词项为窗口口径，vector 策略退化为按词项滑窗，不接嵌入模型，所有策略输出同样的 `Chunk` 结构。mini 的确定性约定要求切分结果只取决于输入文本与配置，不依赖随机数或时钟；内部切分函数分别是 `_fix_windows` 定长滑窗、`_recursive_split` 段落句子打包、`_vector_windows` 词项滑窗、`_paragraph_split` 段落聚合。

mini 四个内部函数的边界口径对应真实策略：`_fix_windows` 按字符定长滑窗，步长为 size 减 overlap；`_recursive_split` 先按空行分段落，段内按句读打包，超长句再退回定长；`_vector_windows` 按正则切出英文词、中文单字与符号后滑窗；`_paragraph_split` 段落原样保留，超长段落再定长拆分。估算 token 按中文单字、其余四字符近似，与真实 tiktoken 口径不同。

### 四、动手验证

运行命令：`python demos/run_all.py --only demo_02`。快照 `outputs/expected/demo_02_chunking_strategies.txt` 的 2.1 节是同一篇文档、`chunk_size=60`、`overlap=10` 下四种策略的对比，文档为 `doc-a`：fix 产出 `chunk_count: 2`、首块 `first_chunk_tokens: 57`；recursive 产出 2 块、首块 48 token；vector 产出 2 块、首块 71 token（词项滑窗把中文逐字拆开，故 token 数偏高）；paragraph 产出 2 块、首块 57 token。首块内容的差异直接反映策略边界：fix 与 paragraph 按字符截断，recursive 保留完整句子，vector 按词项打散。

2.1 节首块 token 数的差异也由策略边界决定：fix 与 paragraph 在 60 字符窗口内截断，recursive 保留完整句子使首块更短，vector 把中文逐字拆成词项后 token 计数偏高。2.3 节的 1200/100/2000/64 四个数字要成对记忆：窗口与重叠量是 F/R/V 口径，P 策略单独用 2000，64 是配置入口下限而非函数不变量。2.4 节 mini 四成员与真实八成员的差额，正是 parsing、analyzing、deleting 三个专用阶段加上废弃的 preprocessed。

2.2 节是配置不变量的固定报错：`error_type: "ValidationError"`，`error_message: "overlap must be smaller than chunk_size"`，对应 `ChunkConfig.validate` 中 overlap 不小于 chunk_size 的分支。2.3 节是真实侧分块默认参数的侦察清单：`chunk_size_default: 1200`、`chunk_overlap_default: 100`、`paragraph_size_default: 2000`、`min_chunk_token_size: 64`；`note` 注明 64 只约束配置入口，chunker 函数本体只做 overlap/size 不变量校验。

2.4 节是文档状态枚举对照：mini 成员为 `["failed", "pending", "processed", "processing"]`，`mini_member_count: 4`；真实侧成员为 `["pending", "parsing", "analyzing", "processing", "preprocessed(deprecated)", "processed", "failed", "deleting"]`，`real_member_count: 8`。`real_note` 注明 preprocessed 已废弃由 analyzing 替代，deleting 只用于删除恢复、不参与摄入。

小实验（不改快照）：在 `mini_lightrag/chunker.py` 中把 `chunk_overlap` 设为与 `chunk_size` 相等，观察 `validate` 抛出的固定文案；再对照快照 2.2 节，确认报错文案逐字一致。查看 `STRATEGIES` 列表，确认四个策略名与真实侧 F/R/V/P 的对应关系；再把 `chunk_size` 调到极小值直接调用 `chunk_document`，体会 64 下限只在配置入口生效、函数本体不拦截的口径。

### 五、自测题与答案

1. 真实侧四个分块策略的字母映射分别是什么？
答：F 固定 token、R 递归字符、V 语义向量、P 段落语义，C 为自定义回调，映射表见 `lightrag/pipeline.py#L551-L554`。

2. 真实侧默认分块窗口与重叠量是多少？P 策略的默认窗口是多少？
答：默认 `CHUNK_SIZE=1200`、`CHUNK_OVERLAP_SIZE=100`（`lightrag/lightrag.py#L1808-L1815`）；P 策略独立使用 `DEFAULT_CHUNK_P_SIZE=2000`，不继承 1200（`lightrag/constants.py#L180-L181`）。

3. `MIN_CHUNK_TOKEN_SIZE=64` 约束的是哪一层？直接调用 chunker 函数本体时该校验是否生效？
答：64 只约束配置入口（环境变量、构造参数、addon_params、REST 参数、文件名规则提示）；chunker 函数本体只拒绝小于 1 的值，不做 64 下限校验，见 `lightrag/constants.py#L183-L190`。

4. overlap 与 chunk_size 满足什么关系时真实侧 chunker 抛 ValueError？
答：当 `chunk_overlap_token_size >= chunk_token_size` 时抛 ValueError，因为步长会变成非正数，见 `lightrag/chunker/token_size.py#L102-L107`。

5. 快照 demo_02 中 mini 与真实侧 DocStatus 各有几个成员？
答：mini 4 个（failed/pending/processed/processing），真实侧 8 个（含 parsing/analyzing/preprocessed/deprecated/deleting），见 `outputs/expected/demo_02_chunking_strategies.txt` 2.4 节。

## 第 3 章 实体关系抽取：JSON 抽取、失败修复、gleaning

### 一、本章目标与前置

本章要回答：chunk 送入 LLM 后，抽取产物以什么结构返回，坏 JSON 在本地如何被修复，修复失败走什么降级路径，以及 gleaning 二轮补抽在什么条件下触发、最多补几轮。前置概念是抽取产物的两类记录：实体节点（名称、类型、描述、来源片段）与关系边（起点、终点、关键词、描述、权重、来源片段）。本章不展开抽取 prompt 的全部占位符，也不展开跨 chunk 的名称归并（归并是第 4 章内容）。

阅读本章要先建立一条容错链条：LLM 输出可能是标准 JSON，也可能带 markdown 围栏、前后缀散文、尾逗号、单引号甚至残缺对象；真实侧在本地做剥围栏、容忍散文、json_repair 修复，不可恢复时返回空 dict 并记 warning，不会为了修 JSON 再二次调用一次 LLM。gleaning 则是另一回事：它是在首轮抽取之后，针对"可能遗漏"再发起一轮补抽，触发判据与输入规模护栏分别独立。还要区分抽取的两种输出形态：JSON 结构化模式与文本元组模式，两者解析与修复路径不同，但产物结构一致。

理解抽取容错还要区分"模型输出形态"与"解析健壮性"两层：形态上模型可能给 JSON 对象，也可能给竖线记录；健壮性上解析器要能吸收围栏、散文、标点瑕疵。真实侧两种形态各有独立修复路径，mini 教学镜像同时保留两种解析入口，便于观察容错分支。

抽取容错的设计目标是不让单条坏响应拖垮整条索引链路：坏记录被降级为空产物并记 warning，后续可由增量补抽或全量重建补救；真正影响链路稳定性的是未捕获异常，而不是模型返回格式瑕疵。理解这一点才能判断哪些问题需要修解析器、哪些只需在重试层处理。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| JSON 抽取模式 | LLM 以结构化 JSON 对象返回实体/关系列表的抽取模式，无分隔符 | lightrag/prompt.py |
| 文本抽取模式 | LLM 以元组分隔符逐条输出记录的抽取模式，分隔符为 `<|#|>` | lightrag/prompt.py |
| tolerant_load_json_dict | 本地 JSON 容错加载器：剥围栏、容忍前后缀散文、json_repair 修残缺对象 | lightrag/operate.py |
| gleaning | 首轮抽取后针对遗漏项的二轮补抽；判据仅为配置大于 0，最多追加一轮 | lightrag/operate.py |
| 抽取记录上限 | 单次抽取实体加关系总行数上限，默认 100 | lightrag/constants.py |
| 实体数上限 | 单次抽取实体行数上限，默认 40 | lightrag/constants.py |
| 抽取输入 token 护栏 | 限制 gleaning 合并输入规模的阈值，默认 20480；0 关闭护栏 | lightrag/operate.py |
| parse_extraction_json | mini 侧抽取产物解析器，容忍围栏、尾逗号、单引号，失败抛 ExtractionError | mini_lightrag/extract.py |

### 三、真实源码逐段讲解

真实侧 JSON 模式的系统提示定义了实体/关系对象的 schema 与数量上限；文本模式另有一套元组分隔符。默认分隔符为 `tuple_delimiter="<|#|>"`、`completion_delimiter="<|COMPLETE|>"`。gleaning 二轮补抽使用独立的 continue 用户提示，要求模型只补遗漏或纠错项，不要重复已经抽对的实体关系：

**`lightrag/prompt.py · 第 145–160 行`（真实源码）**

```python
PROMPTS["entity_continue_extraction_user_prompt"] = """---Task---
Based on the last extraction task, identify and extract any missed or incorrectly formatted entities and relationships from the input text.

---Instructions---
1. **Strict Adherence to System Format:** Strictly adhere to all format requirements for entity and relationship lists, including output order, field delimiters, and proper noun handling, as specified in the system instructions.
2. **Focus on Corrections/Additions:**
  - **Do NOT** re-output entities and relationships that were **correctly and fully** extracted in the last task.
  - If an entity or relationship was **missed** in the last task, extract and output it now according to the system format.
  - If an entity or relationship was **truncated, had missing fields, or was otherwise incorrectly formatted** in the last task, re-output the *corrected and complete* version in the specified format.
  - Any corrected relationship row must be emitted with the literal `relation` prefix, never `entity`.
3. **Quantity Limits:** In this response, output at most {max_total_records} total rows and at most {max_entity_records} entity rows. Output fewer rows if fewer high-value corrections or additions remain. A relationship row may reference entities that were already extracted correctly in the previous response. Do not re-output those entities unless they were missing or need correction.
4. **Output Content Only:** Output *only* the extracted list of entities and relationships. Do not include any introductory or concluding remarks, explanations, or additional text before or after the list.
5. **Completion Signal:** Output `{completion_delimiter}` as the final line after all relevant missing or corrected entities and relationships have been extracted and presented. If the row limit is reached, output `{completion_delimiter}` immediately after the last allowed row.
6. **Output Language:** Ensure the output language is {language}. Proper nouns (e.g., personal names, place names, organization names) must be kept in their original language and not translated.

---Output---
```

这段 continue 提示的几条约束要逐条理解：不要重输出已正确完整抽取的实体关系；遗漏或缺字段的实体关系在本轮补出；被截断、字段错或格式坏的行要输出修正版；数量上限沿用 `max_total_records` 与 `max_entity_records`；只输出抽取列表，不加引言结语；最后输出完成信号；输出语言沿用配置语言，专有名词保留原语言。补抽提示之所以独立成段，是为了让模型聚焦增量项，避免把首轮产物再复述一遍浪费 token。

实体类型与数量上限也在系统提示中约束：候选类型清单由默认 guidance 给出 Person、Creature、Organization、Location 等候选，并明确清单都不适用时归入 `Other`，用户也可经 addon_params 的 entity_types_guidance 覆盖这层引导；max_total_records 与 max_entity_records 限制单次返回行数，超出部分按解析顺序截断。提示词还要求专有名词保留原语言、不翻译，实体与关系的字段顺序固定，便于下游归并按位置取字段。

坏 JSON 的修复发生在 `_process_json_extraction_result`。它先调用 `tolerant_load_json_dict` 剥掉 markdown 围栏、容忍前后缀散文、用 json_repair 修复残缺对象；如果本地修复仍不可恢复，返回空 dict 并记 warning，整条链路不会触发二次模型修复调用。这一口径必须与"让 LLM 重写 JSON"区分开：本地修复是确定性的字符串与解析层处理，模型自检式返工在真实侧不存在。

容错层级要从外到内看：最外层是 markdown 代码围栏与前后缀解释性散文，中间层是尾逗号、单引号等标点瑕疵，最内层是残缺对象字段。json_repair 在最内层做结构修复，补全缺失括号与引号；三层都不可恢复时才返回空 dict。这条降级路径保证抽取坏响应不会让整条索引链路崩溃，但代价是对应 chunk 可能丢失实体关系，后续可由增量补抽或重建补救。

**`lightrag/operate.py · 第 1108–1157 行`（真实源码）**

```python
async def _process_json_extraction_result(
    result: str,
    chunk_key: str,
    timestamp: int,
    file_path: str = "unknown_source",
    parsed: dict[str, Any] | None = None,
) -> tuple[dict, dict]:
    """Process a JSON-formatted extraction result from LLM.

    This function parses the LLM response as JSON and extracts entities and relationships.
    It uses :func:`tolerant_load_json_dict` to recover JSON from fenced,
    prose-wrapped, or slightly malformed responses from weaker models.

    Args:
        result: The JSON extraction result from LLM
        chunk_key: The chunk key for source tracking
        timestamp: The timestamp for the extraction
        file_path: The file path for citation
        parsed: Payload already recovered by :func:`tolerant_load_json_dict`,
            for callers that need the parse outcome themselves rather than
            only the extracted entities -- an empty result does not say
            whether the payload was unrecoverable or merely carried nothing,
            and cache rebuild has to tell those apart. ``None`` means "not
            supplied" and is unambiguous: the helper always returns a dict,
            so an unrecoverable payload still arrives here as ``{}``.

    Returns:
        tuple: (nodes_dict, edges_dict) containing the extracted entities and relationships
    """
    maybe_nodes = defaultdict(list)
    maybe_edges = defaultdict(list)

    # tolerant_load_json_dict strips fences, tolerates leading/trailing prose
    # (including trailing braces), and repairs the malformed-object slips
    # json_repair fixes. It never raises and returns {} for unparseable input or
    # a top-level array (callers require exactly one object). Note: because the
    # helper absorbs the underlying parse exception, only this single "empty or
    # unrecoverable" warning is logged — the low-level decode error is no longer
    # surfaced.
    if parsed is None:
        parsed = tolerant_load_json_dict(result)
    if not parsed:
        logger.warning(
            f"{chunk_key}: JSON extraction result is empty or unrecoverable"
            f"{_truncation_cause_suffix(result)}"
        )
        return dict(maybe_nodes), dict(maybe_edges)

    # Models quoting LaTeX in descriptions routinely under-escape backslashes
    # ("\frac" is valid JSON meaning form feed + "rac"); restore the zero-risk
```

文本模式另有一套修复逻辑：当 LLM 误把 tuple_delimiter 当成记录分隔符、或实体/关系前缀错位时，解析器在本地按行校正坏行，同样不回退模型。记录上限在抽取入口注入 prompt：`max_total_records` 与 `max_entity_records` 来自全局配置，format 进提示词上下文；上限是软约束，模型输出超出部分按解析顺序截断。

记录上限注入发生在抽取入口而不是解析器：配置先进入全局配置，再由提示词上下文带给模型；解析器只负责把返回文本规整成实体/关系列表，不二次判断行数。文本模式与 JSON 模式共用同一套上限口径，分隔符差异只影响记录切分方式，不影响字段规整。

抽取记录进入归并前还要做字段规整：实体名去空白、类型归并、描述补齐缺省字段；关系记录校验起点终点非空，关键词与描述缺省时补空串。规整后的记录才交给第 4 章归并，避免空名称节点或缺字段边进入图谱。

两种输出形态在归一到同一张表后，后续归并与画像写入完全一致，解析形态的差异在归并前被抹平，不影响第 4 章之后的链路。

失败降级路径要与 gleaning 区分：前者是解析坏响应的本地容错，不产生新调用；后者是主动发起的补抽调用，两者都可能在同一索引轮次出现，但触发条件与成本性质不同。

gleaning 的触发判据只有一个：`entity_extract_max_gleaning > 0`。源码注释写明"Process additional gleaning results only 1 time"，也就是说配置大于 0 时也只追加一轮 glean，取值大小不等于补抽轮次；默认 `DEFAULT_MAX_GLEANING=1`。输入规模护栏 `MAX_EXTRACT_INPUT_TOKENS` 默认 20480，合并历史提示与 continue 提示超限时记 warning 并置 `run_gleaning=False`，不抛错；取值 0 表示关闭该护栏，gleaning 照常运行：

**`lightrag/operate.py · 第 4769–4776 行`（真实源码）**

```python
    entity_extract_max_gleaning = global_config["entity_extract_max_gleaning"]
    # Cap on the gleaning LLM call's combined input (system + history user
    # prompt + history assistant response + continue prompt).  Pulled from
    # the same env knob that gates ``analyze_multimodal``'s sidecar trimming
    # so both EXTRACT-role consumers share one source of truth.  ``0``
    # disables the gleaning guard (gleaning always runs regardless of size).
    max_extract_input_tokens = get_env_value(
        "MAX_EXTRACT_INPUT_TOKENS",
```

这里要特别注意护栏的作用对象：它限制的是 gleaning LLM 调用的合并输入规模（系统提示加历史用户提示加历史助手响应加 continue 提示），不是首轮抽取的输入截断；0 关闭的是这道大小预检，不是关闭抽取本身。

护栏与 gleaning 的关系要理清：首轮抽取不受这道 gleaning 护栏限制，护栏只约束补抽调用的合并输入；0 关闭的是补抽前的大小预检，使补抽不再因合并输入超限而被跳过。若后续模型上下文窗口调整，护栏阈值应与首轮抽取输入上限分别评估，避免把两套规模约束混在一个开关上。

mini 侧的解析器同时容忍 JSON 对象与竖线记录两种形态。`parse_extraction_json` 先剥围栏，先走宽松 JSON 加载，失败再兜底竖线记录；JSON 顶层必须是对象，实体与关系字段必须是列表；规范化时补齐缺省字段，实体类型缺省记 UNKNOWN，权重缺省 1.0：

**`mini_lightrag/extract.py · 第 100–150 行`（mini 内核）**

````python
def parse_extraction_json(text: str, source_id: str = "") -> Dict[str, List[Dict[str, Any]]]:
    """解析 LLM 抽取产物，返回 ``{"entities": [...], "relations": [...]}``。

    容忍：```json 围栏、尾逗号、单引号；JSON 对象优先，竖线记录兜底。
    失败抛 ``ExtractionError("invalid extraction json: <reason>")``。
    """
    if not text or not text.strip():
        raise ExtractionError("invalid extraction json: empty response")
    fenced = _strip_fence(text)
    try:
        data = _loads_lenient(fenced)
    except ExtractionError:
        # 竖线记录格式兜底；无任何可识别记录则视为非法抽取产物。
        records = parse_pipe_records(text, source_id)
        if not records["entities"] and not records["relations"]:
            raise ExtractionError("invalid extraction json: unrecognized record format")
        return records
    entities = data.get("entities", data.get("entity", []))
    relations = data.get("relations", data.get("relation", []))
    if not isinstance(entities, list) or not isinstance(relations, list):
        raise ExtractionError("invalid extraction json: entities/relations must be lists")
    normalized_entities: List[Dict[str, Any]] = []
    for ent in entities:
        if not isinstance(ent, dict):
            continue
        normalized_entities.append(
            {
                "name": str(ent.get("name", "")).strip(),
                "type": str(ent.get("type", "UNKNOWN")).strip(),
                "description": str(ent.get("description", "")).strip(),
                "source_id": str(ent.get("source_id", source_id)),
            }
        )
    normalized_relations: List[Dict[str, Any]] = []
    for rel in relations:
        if not isinstance(rel, dict):
            continue
        keywords = rel.get("keywords", [])
        if isinstance(keywords, str):
            keywords = [k.strip() for k in keywords.split(",") if k.strip()]
        normalized_relations.append(
            {
                "src": str(rel.get("src", "")).strip(),
                "tgt": str(rel.get("tgt", "")).strip(),
                "keywords": [str(k) for k in keywords],
                "description": str(rel.get("description", "")).strip(),
                "weight": float(rel.get("weight", 1.0)),
                "source_id": str(rel.get("source_id", source_id)),
            }
        )
    return {"entities": normalized_entities, "relations": normalized_relations}
````

抽取主循环逐 chunk 调用 EXTRACT 角色 LLM；gleaning 按配置再补抽，补抽响应非空才并入产物。需要注意 mini 这里的轮次是 `for _ in range(gleaning)`，与真实侧"大于 0 只追加一轮"的口径略有简化，讲义按真实侧口径讲 gleaning 语义，按 mini 快照讲教学行为：

**`mini_lightrag/extract.py · 第 186–207 行`（mini 内核）**

```python
    for chunk in chunks:
        prompt = render(
            EXTRACTION_PROMPT,
            entity_types=", ".join(ENTITY_TYPES),
            tuple_delimiter=TUPLE_DELIMITER,
            record_delimiter="##",
            input_text=chunk.content,
        )
        response = llm.complete(LLMRole.EXTRACT, prompt)
        parsed = parse_extraction_json(response, source_id=chunk.id)
        entities.extend(parsed["entities"])
        relations.extend(parsed["relations"])

        for _ in range(gleaning):
            glean_prompt = f"以下抽取结果可能遗漏实体与关系，请补充遗漏项。\n文本：{chunk.content}"
            glean_response = llm.complete(LLMRole.EXTRACT, glean_prompt)
            if glean_response.strip():
                gleaned = parse_extraction_json(glean_response, source_id=chunk.id)
                entities.extend(gleaned["entities"])
                relations.extend(gleaned["relations"])

    return entities, relations
```

对照真实侧：真实抽取链路支持文本与 JSON 双模式，坏响应分层修复，gleaning 受输入护栏约束；mini 用脚本 LLM 替代网络模型，解析失败抛固定文案的 `ExtractionError`，不做静默丢弃。`ENTITY_TYPES` 列了 organization、person、location、product、event、concept、technology 七类，对应真实侧实体类型配置；规范化记录补齐缺省字段后才交给归并阶段。

### 四、动手验证

运行命令：`python demos/run_all.py --only demo_03`。快照 `outputs/expected/demo_03_entity_relation_extract.txt` 的 3.1 节是 JSON 容错对照：正常 JSON、围栏 JSON、尾逗号、单引号四种输入都解析出 `entities: ["星舟物流"]`、`relations: 1`；坏文本走失败分支，`error_type: "ExtractionError"`，`error_message: "invalid extraction json: unrecognized record format"`。四种容错输入分别对应解析链路的不同分支：围栏由 `_strip_fence` 剥除，尾逗号由正则去掉，单引号由 `ast.literal_eval` 兜底，既非 JSON 又无可识别记录时才抛错。

3.2 节是 gleaning 对照：`gleaning=0` 时 `entities: 1`、`entity_names: ["星舟物流"]`、`extract_calls: 1`、`relations: 1`；`gleaning=1` 时实体与关系产物不变，`extract_calls: 2`，即多一次补抽调用但空补抽不产生新产物。3.3 节两条口径注明：真实侧 gleaning 仅判大于 0，0 关闭二轮补抽，大于 0 也只追加一轮，空补抽不产生新产物；坏 JSON 本地修复，不可恢复返回空 dict 加 warning，不触发二次模型修复。

3.1 节四种容错输入对应解析链路不同分支：正常 JSON 直接走宽松加载；围栏 JSON 先剥围栏；尾逗号由正则去掉尾逗号再加载；单引号由 ast.literal_eval 兜底。3.2 节 gleaning=1 多一次调用但产物不变，说明补抽响应为空或未新增记录时不覆盖首轮产物，这与真实侧空补抽不产生新产物的口径一致。

小实验（不改快照）：在 `mini_lightrag/extract.py` 中查看 `_loads_lenient` 的两级回退——先 `json.loads`，失败再 `ast.literal_eval` 容忍单引号；再对照快照 3.1 节的四种容错输入，确认围栏、尾逗号、单引号都在这两级处理范围内。查看 `parse_pipe_records`，确认竖线记录格式是 JSON 解析失败后的兜底分支；再把补抽响应改成空串，观察空补抽不并入产物的行为。

### 五、自测题与答案

1. 真实侧坏 JSON 修复在什么层完成？修复失败后是否会再调用一次 LLM 返工？
答：在本地由 `tolerant_load_json_dict` 完成（剥围栏、容忍散文、json_repair 修复）；不可恢复时返回空 dict 加 warning，不触发二次模型修复调用，见 `lightrag/operate.py#L1108-L1157`。

2. gleaning 的触发判据是什么？配置大于 0 时最多追加几轮？
答：判据仅为 `entity_extract_max_gleaning > 0`；大于 0 也只追加一轮 glean，取值大小不等于补抽轮次，默认 `DEFAULT_MAX_GLEANING=1`，见 `lightrag/operate.py#L5035-L5037`。

3. `MAX_EXTRACT_INPUT_TOKENS` 默认值与取值 0 的含义分别是什么？
答：默认 20480；取值 0 关闭 gleaning 大小护栏，gleaning 不做 token 预检、照常运行，不是禁止抽取，见 `lightrag/operate.py#L4769-L4776`。

4. 单次抽取的记录总行数与实体行数默认上限是多少？
答：总行数 `DEFAULT_MAX_EXTRACTION_RECORDS=100`，实体行数 `DEFAULT_MAX_EXTRACTION_ENTITIES=40`，见 `lightrag/constants.py#L36-L37`。

5. 快照 demo_03 中 gleaning=0 与 gleaning=1 的 EXTRACT 调用次数各是多少？
答：gleaning=0 调用 1 次，gleaning=1 调用 2 次，产物实体数均为 1，见 `outputs/expected/demo_03_entity_relation_extract.txt` 3.2 节。

## 第 4 章 归并与建图：名称规范化、描述合并、度数与社区标签

### 一、本章目标与前置

本章要回答：来自不同 chunk 的同名实体、同义关系在归并阶段如何对齐，描述如何拼接去重，度数如何累计，以及图谱上的"标签"字段在真实侧与 mini 侧分别是什么。前置概念是抽取产物的离散性：同一个实体在多个 chunk 被重复抽出，初始产物里是多条记录；归并阶段把它们折叠成图上的一个节点、一条边，再写入图存储。本章不展开 KV 画像持久化（第 5 章）与删除一致性（第 7 章）。

阅读本章要先记住一条关键定位：真实 LightRAG 不做 Leiden 或任何社区聚类，图谱上不存在独立的社区编号层级；所谓标签在真实侧就是实体类型（entity_type）与节点名，popular labels 按节点度数排序。mini 为了演示"同桶分组"现象，用名称哈希派生确定性的 `community_label`，这是教学派生，不是真实社区检测产物。归并阶段还要处理来源片段的累积：一个实体被多少 chunk 提及、每段描述来自哪里，都要在节点属性上留痕，供后续引用追溯与删除归因使用。

归并阶段是把离散抽取产物折叠为图结构的收口步骤，也是后续查询可追溯、可删除的基础：节点类型与来源片段在这一阶段固化，查询时按实体召回、删除时按片段归因都依赖这层记录。理解归并顺序要抓住"先规范化对齐、再描述合并、最后度数与标签落盘"的流水线，任何一步错位都会导致重复节点或来源丢失。

归并产物的稳定性直接决定查询体验：节点合并正确，同一实体的描述才完整；描述去重到位，检索上下文才不重复；来源片段留痕，删除时才能精确归因。归并阶段的多数问题都会在查询时表现为重复实体、描述残缺或引用断裂，回溯时应先查归并环节。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 名称规范化 | 对实体标识做大小写、空白、全角符号、引号等清洗的归并前置步骤 | lightrag/utils.py |
| 描述合并 | 把同一实体/关系的多条描述按句子去重拼接，超长截断或触发 LLM 摘要 | lightrag/operate.py |
| 节点度数 | 与节点直接相连的边数；边度数为两端点度数之和 | lightrag/kg/networkx_impl.py |
| GRAPH_FIELD_SEP | 节点/边的 source_id、file_path、description 列表在存储中的拼接分隔符，值为 `<SEP>` | lightrag/constants.py |
| 来源片段上限 | 单个实体/关系记录的 source_id 条数上限，默认 200，超限默认保旧 KEEP | lightrag/constants.py |
| 描述摘要触发阈值 | 片段数达到该值才触发 LLM 描述摘要，默认 8 | lightrag/constants.py |
| normalize_name | mini 侧名称规范化：NFKC、全角转半角、空白折叠、统一小写 | mini_lightrag/merge.py |
| community_label | mini 侧由名称哈希分桶派生的教学标签 `c-<bucket>`，非真实社区检测 | mini_lightrag/graph.py |

### 三、真实源码逐段讲解

真实侧名称规范化入口是 `normalize_entity_name`，配合 `normalize_extracted_info` 完成标签/换行清理、中文符号转英文、去中文间空格、外层引号配对剥离、纯数字短串过滤。规范化是归并的前置：只有清洗到同一标识的记录才会被折叠成同一个节点：

**`lightrag/utils.py · 第 7152–7169 行`（真实源码）**

```python
def normalize_entity_name(input_text: str, *, final_space_pass: bool = True) -> str:
    """Normalize an entity identifier using the extraction naming contract.

    A caller that caps the identifier's length must pass
    ``final_space_pass=False`` and run :func:`remove_spaces_next_to_chinese`,
    then :func:`replace_araea_with_middle_dot`,
    :func:`remove_quotes_next_to_hangul`,
    :func:`remove_exposed_outer_quotes`, :func:`remove_arabic_tatweel`,
    :func:`compose_unicode` and :func:`remove_invisible_format_characters`,
    on the capped result, as the extraction parsers in ``lightrag.operate``
    do (see
    :func:`normalize_extracted_info`).
    """
    return sanitize_and_normalize_extracted_text(
        input_text, remove_inner_quotes=True, final_space_pass=final_space_pass
    )


```

规范化规则清单要按顺序理解：先做 Unicode 归一化与不可见字符清理，再处理标签与换行，中文标点转英文，去掉中文之间的空格，剥离成对的外层引号，最后过滤纯数字短串。调用方可在截断标识长度时关闭末尾空格通路，先跑长度截断再做空格清理，保证短标识不被规则误删。

规范化与别名消歧要分开：规范化只解决书写形式差异，不解决语义同义；真实侧另有别名映射与实体消歧机制，把指称同一实体的不同名字挂到同一节点。mini 只做规范化对齐，不维护别名表，因此同义词与不同指称在 mini 里会成为不同节点，这是刻意保留的教学简化，不是真实实现。

节点归并在 `_merge_nodes_then_upsert`：先读已存在节点，累积已有实体类型、来源片段、描述、文件路径，再把新 chunk 带来的记录叠加进去后 upsert。来源片段归并时，已存在 source_id 按 `GRAPH_FIELD_SEP="<SEP>"` 切开，新 chunk_ids 叠加；entity_chunks 跟踪行是权威来源，行存在但为空也是权威，不能用图节点 source_id 回填。

来源片段归并要注意两个权威来源：entity_chunks 跟踪行是权威记录，记录实体在哪些 chunk 出现；图节点上的 source_id 字段是展示用拼接串。增量更新与删除归因时以跟踪行为准，图字段只用于回溯展示。若跟踪行存在但为空，也视为权威空状态，不能因为图上有片段就回填跟踪行。

**`lightrag/operate.py · 第 3079–3110 行`（真实源码）**

```python
async def _merge_nodes_then_upsert(
    entity_name: str,
    nodes_data: list[dict],
    knowledge_graph_inst: BaseGraphStorage,
    entity_vdb: BaseVectorStorage | None,
    global_config: dict,
    pipeline_status: dict = None,
    pipeline_status_lock=None,
    llm_response_cache: BaseKVStorage | None = None,
    entity_chunks_storage: BaseKVStorage | None = None,
    status_logger: PipelineStatusLogger | None = None,
    truncation_tally: TokenLimitTruncationTally | None = None,
    truncation_write_ahead: Callable[[TokenLimitTruncationTally], Awaitable[None]]
    | None = None,
):
    """Get existing nodes from knowledge graph use name,if exists, merge data, else create, then upsert."""
    if status_logger is None:
        # Fallback for direct callers that pass pipeline_status only; a
        # throwaway logger reproduces the one-shot helper's behavior.
        status_logger = PipelineStatusLogger(pipeline_status)
    timing_start = time.perf_counter()
    try:
        already_entity_types = []
        already_source_ids = []
        already_description = []
        already_file_paths = []

        # 1. Get existing node data from knowledge graph
        already_node = await knowledge_graph_inst.get_node(entity_name)
        if already_node:
            existing_entity_type = already_node.get("entity_type")
            # Coerce to str before any string operations: non-string values from
```

描述合并有明确触发判据：片段数小于 `force_llm_summary_on_merge`（默认 8）且 token 未超上下文规模时不调 LLM，直接逐轮压缩到满足 token 上限；只有达到阈值才走 `_summarize_descriptions` 调 LLM 合并多条描述。摘要输出上限 1200 token，上下文规模上限 12000。来源片段容量默认 200 条，超限方法默认 KEEP（保旧），另一选项 FIFO；不能默认成先进先出淘汰。

描述合并的句子去重按整句比较，重复描述不重复堆叠；合并后长度仍受摘要上限约束，未达 LLM 阈值时靠逐轮压缩压缩到 token 内。来源片段超限的 KEEP 策略保旧，意味着新片段被丢弃；FIFO 则按最早片段先淘汰。选型时要注意 KEEP 会让早期证据长期占据容量，FIFO 则让节点描述随新文档更新。

度数计算在 NetworkX 后端：节点度数直接取图结构 `graph.degree(node_id)`，边度数为起点端点度加终点端点度，端点缺失记 0：

**`lightrag/kg/networkx_impl.py · 第 799–809 行`（真实源码）**

```python
    async def node_degree(self, node_id: str) -> int:
        graph = await self._get_graph()
        if graph.has_node(node_id):
            return graph.degree(node_id)
        return 0

    async def edge_degree(self, src_id: str, tgt_id: str) -> int:
        graph = await self._get_graph()
        src_degree = graph.degree(src_id) if graph.has_node(src_id) else 0
        tgt_degree = graph.degree(tgt_id) if graph.has_node(tgt_id) else 0
        return src_degree + tgt_degree
```

关系归并在 `_merge_edges_then_upsert`，入口签名携带起点、终点、描述、关键词、权重、来源片段；同键关系合并描述与关键词，权重按策略取最大或累加封顶。真实侧源码中没有 Leiden 社区聚类或社区层级分配逻辑，`label` 就是实体类型与节点名；这一点与 GraphRAG 路线的社区超边模型有本质区别。

关系是有向边：起点到终点的方向进入键，反向书写会产生另一条边。权重策略取最大还是累加封顶，在归并配置中确定；同键关系多次出现时，描述与关键词取并集去重，不重复追加。关系描述同样参与后续片段上限与摘要阈值管理，与实体描述走同一套合并规则。

度数在归并落盘后随边增删动态更新，真实侧由图结构实时计算，mini 由边表累计。标签排序依赖度数：度数越高的实体在 popular labels 中越靠前；这条排序口径在查询召回与标签展示时复用，不归并到固定编号。

本章涉及的 source_id 上限、描述摘要阈值与 KEEP/FIFO 策略都在归并规则中固定，后续章节不再重复；记忆时把规范化、描述合并、度数、标签四条线索与对应常量成对关联。

mini 侧的规范化更轻量：`normalize_name` 做 NFKC 归一化、全角转半角、连续空白压成单空格、统一小写。注意内部空白是折叠为一个空格而不是删除，"星舟  物流"规范化后是"星舟 物流"；mini 不做别名表与同义词聚类，同名即合并：

**`mini_lightrag/merge.py · 第 29–50 行`（mini 内核）**

```python
def normalize_name(name: str) -> str:
    """规范化实体 / 关系名：NFKC、全角转半角、去首尾与冗余空白、统一小写。

    对应真实侧名称归一化；mini 不保留大小写差异，便于确定性哈希与键查找。
    """
    if name is None:
        return ""
    text = unicodedata.normalize("NFKC", str(name))
    text = text.translate(_FULLWIDTH_MAP)
    text = re.sub(r"\s+", " ", text).strip()
    return text.lower()


def _fullwidth_translation() -> Dict[int, str]:
    table: Dict[int, str] = {}
    for code in range(0xFF01, 0xFF5E):
        table[code] = chr(code - 0xFEE0)
    table[0x3000] = " "
    return table


_FULLWIDTH_MAP: Dict[int, str] = _fullwidth_translation()
```

实体归并 `merge_entities` 把记录折叠成 `{规范化名称: EntityNode}`，同名实体合并描述，保留首次出现的类型与片段编号，空名称丢弃；关系归并 `merge_relations` 以规范化端点后的 `src->tgt` 为键，同键合并描述与关键词，权重按 `DUPLICATE_KEEP_MAX` 取最大或累加：

**`mini_lightrag/merge.py · 第 81–106 行`（mini 内核）**

```python
def merge_entities(entities: List[Dict[str, object]]) -> Dict[str, EntityNode]:
    """归并实体列表为 ``{规范化名称: EntityNode}``。

    同名实体合并描述、保留首次出现的类型与片段编号；空名称丢弃。
    """
    merged: Dict[str, EntityNode] = {}
    for record in entities:
        name = normalize_name(str(record.get("name", "")))
        if not name:
            continue
        description = str(record.get("description", ""))
        entity_type = str(record.get("type", "UNKNOWN"))
        source_id = str(record.get("source_id", ""))
        if name in merged:
            node = merged[name]
            node.description = merge_description(node.description, description)
        else:
            merged[name] = EntityNode(
                name=name,
                type=entity_type,
                description=description,
                source_id=source_id,
                degree=0,
                community="",
            )
    return dict(sorted(merged.items()))
```

mini 的 `community_label` 是纯教学派生：对实体名取 SHA-256 摘要，前八位十六进制取模得到桶号，格式 `c-<bucket>`。它只用于观察"同桶实体"现象，确定性可复现，不跑任何图算法，也不代表真实社区归属：

**`mini_lightrag/graph.py · 第 23–31 行`（mini 内核）**

```python
def community_label(name: str, buckets: int = 16) -> str:
    """由实体名哈希派生确定性社区标签 ``c-<bucket>``。

    对应真实侧 KG 节点的社区属性；mini 不做社区检测，只做稳定分桶，
    便于讲义观察“同桶实体”现象。
    """
    digest = hashlib.sha256(name.encode("utf-8")).hexdigest()
    bucket = int(digest[:8], 16) % buckets
    return f"c-{bucket:02d}"
```

对照真实侧：真实归并有别名映射、描述对齐与跨文档实体消歧，来源片段按 200 容量与 KEEP 策略管理；mini 归并只做规范化名对齐，描述按句子去重后截断到 512 字符，不接 LLM 摘要。图度数 mini 由边表逐条累计，节点表与边表都在内存字典中；关系键有向，确定性排序与端点书写顺序无关。

### 四、动手验证

运行命令：`python demos/run_all.py --only demo_04`。快照 `outputs/expected/demo_04_merge_build_graph.txt` 的 4.1 节是名称规范化对照：`'  星舟物流  '` → `"星舟物流"`；`'ＳＴＡＲ 舟物流'` → `"star 舟物流"`；`'Auto  Sorting Line'` → `"auto sorting line"`；`'  自动分拣线\t'` → `"自动分拣线"`。四个用例分别覆盖首尾空白、全角字符、大小写、内部连续空白与制表符。

4.2 节是描述合并：`merged_description` 为"星舟物流运营南山分拨中心。 南山分拨中心部署自动分拣线。"，`merged_length: 28`；超长时截断到 `truncated_length: 120`，尾标 `truncated_tail: "xxxxxxxxxxx…"`。4.3 节是跨文档实体归并：`星舟物流` 描述长度 22、来源 `chk-0001`、类型 `organization`；`自动分拣线` 描述长度 9、类型 `system`。4.4 节是跨文档关系归并，关系键形如 `星舟物流->华南冷链专线`，权重 1.0，关键词去重后排序。

4.5 节是写入 GraphStorage 后的度数与标签：`graph_stats` 为 `described_nodes: 2`、`edges: 2`、`nodes: 3`；度数 `华南冷链专线: 1`、`星舟物流: 2`、`自动分拣线: 1`；社区标签 `c-02`、`c-12`、`c-05`；`determinism` 显示同一实体规范化前后标签都是 `c-12`。度数最高的节点即关联边最多的实体，这也是真实侧 popular labels 按度数排序的口径来源。

4.2 节合并结果的 28 字由两句去重拼接而成，中间以双空格分隔，对应 mini `merge_description` 的句子切分与去重逻辑；截断 120 字是 mini 教学上限，真实侧走 LLM 摘要阈值与 token 上限。4.5 节标签 c-12 的确定性来自名称哈希，同实体反复出现标签不变，跨实体才分桶；度数 2 的星舟物流同时连接专线与分拣线，与图结构一致。

小实验（不改快照）：在 `mini_lightrag/merge.py` 中查看 `normalize_relation_key`，确认关系键是规范化端点后的有向 `src->tgt`；再查看 `merge_description` 的句子切分与截断分支，对照快照 4.2 节的 28 字合并结果。在 `mini_lightrag/graph.py` 中查看 `community_label` 的哈希分桶逻辑，确认标签只依赖名称、不依赖图结构；再换两个同义词看看，体会 mini 不做别名对齐的简化边界。

### 五、自测题与答案

1. 真实侧图谱上的"标签"是否来自社区聚类？真实侧 label 是什么？
答：不是。真实侧无 Leiden 或社区聚类，`label` 就是实体类型（entity_type）与节点名，popular labels 按节点度数排序，见 `lightrag/kg/networkx_impl.py#L1066-L1129` 口径。

2. `GRAPH_FIELD_SEP` 的值是什么？用在哪些字段上？
答：值为 `<SEP>`，用于节点/边的 source_id、file_path、description 列表在存储中的拼接，见 `lightrag/constants.py#L59`。

3. 节点度数与边度数在真实侧 NetworkX 后端如何计算？
答：节点度数取 `graph.degree(node_id)`；边度数为起点端点度加终点端点度，端点缺失记 0，见 `lightrag/kg/networkx_impl.py#L799-L809`。

4. 描述在什么条件下不调 LLM 直接合并？触发 LLM 摘要的片段数阈值默认是多少？
答：片段数小于 `force_llm_summary_on_merge` 且 token 未超上下文规模时不调 LLM；阈值默认 8，摘要输出上限 1200 token，见 `lightrag/constants.py#L39-L42`。

5. 快照 demo_04 中 `星舟物流` 的度数是多少？其教学社区标签是什么？
答：度数为 2，社区标签 `c-12`，见 `outputs/expected/demo_04_merge_build_graph.txt` 4.5 节。

## 第 5 章 LLM Profiling：实体/关系 key-value 画像与索引键

### 一、本章目标与前置

本章要回答：归并后的实体与关系在写入图谱之外，还以什么形态持久化，实体画像、关系画像、chunk 索引三类记录各自用什么键，画像层在整条索引链路里承担什么职责。前置概念是前面章节讲清的 KV 存储与向量存储分工：图存节点边结构，KV 存画像快照与跟踪行，向量库存可语义召回的嵌入记录。本章不展开各存储后端的落盘选型（第 6 章、第 19 章），也不展开检索时如何取画像（第 9 章、第 10 章）。

阅读本章先纠正一个表述：本版本没有独立的"LLM profiling 调用阶段"，不存在一次专门为生成画像而发起的 LLM 调用。实体/关系画像体现在三层：图节点/边属性（description、type、source_id）、`full_entities`/`full_relations` 等 KV 快照、`entity_chunks`/`relation_chunks` 跟踪索引行。画像内容来自抽取与归并产物，不是另起一轮模型推理。还要理解画像与向量的分工：KV 保存结构化字段供精确读取与归因，向量保存嵌入供语义召回，两者通过同一套实体名/关系键关联。

画像层是连接图谱结构与检索召回的中间表：图上只保留节点边与必要属性，快照 KV 供查询时精确读取完整描述，跟踪行供删除归因与增量重建。理解本章要把三类记录的键口径记牢，因为第 6 章讲存储后端、第 7 章讲删除一致性时，都要按这些键去定位残留画像与向量。

画像记录的写入与读取是不对称的：写入在归并阶段批量 upsert，读取则分场景——查询展示轻量信息读图属性，完整描述读 KV，归因读跟踪行。理解这种不对称，才能判断某条画像缺失时应查写入顺序还是查询路径。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| full_entities | 实体画像快照 KV 命名空间，键为规范化实体名 | lightrag/namespace.py |
| full_relations | 关系画像快照 KV 命名空间，键为规范化端点后的关系键 | lightrag/namespace.py |
| text_chunks | chunk 正文快照 KV 命名空间，画像与引用链的底表 | lightrag/namespace.py |
| entity_chunks | 跟踪行 KV：记录实体由哪些 chunk 贡献，是归因权威来源 | lightrag/namespace.py |
| relation_chunks | 跟踪行 KV：记录关系由哪些 chunk 贡献 | lightrag/namespace.py |
| 实体画像键 | KV 键 = 规范化后的实体名 | lightrag/lightrag.py |
| 关系画像键 | KV 键 = `src->tgt`（规范化端点后的有向关系键） | lightrag/lightrag.py |
| chunk 索引键 | chunk 记录的 KV/向量 id，格式 `chk-0001…`，对应真实侧 chunk 记录 id | mini_lightrag/kv.py |

### 三、真实源码逐段讲解

真实侧命名空间常量集中定义了八个 KV 与三个向量桶：`full_docs`、`text_chunks`、`llm_response_cache`、`full_entities`、`full_relations`、`entity_chunks`、`relation_chunks`、`chunk_kg_refs`。这套命名空间界定了各类画像落在哪张存储，检索与删除时按命名空间取数：

**`lightrag/namespace.py · 第 8–15 行`（真实源码）**

```python
    KV_STORE_FULL_DOCS = "full_docs"
    KV_STORE_TEXT_CHUNKS = "text_chunks"
    KV_STORE_LLM_RESPONSE_CACHE = "llm_response_cache"
    KV_STORE_FULL_ENTITIES = "full_entities"
    KV_STORE_FULL_RELATIONS = "full_relations"
    KV_STORE_ENTITY_CHUNKS = "entity_chunks"
    KV_STORE_RELATION_CHUNKS = "relation_chunks"
    KV_STORE_CHUNK_KG_REFS = "chunk_kg_refs"
```

八个 KV 各有职责：`full_docs` 存原始文档快照，`text_chunks` 存 chunk 正文，`llm_response_cache` 存 prompt 哈希到响应的映射，`full_entities`/`full_relations` 存画像快照，`entity_chunks`/`relation_chunks` 存贡献跟踪行，`chunk_kg_refs` 存 chunk 反向引用的图谱元素。三个向量桶分别对应实体、关系、chunk，与 KV 命名空间一一配合。

命名空间与存储后端是两层解耦：命名空间定义逻辑上有哪些画像表，后端定义每张表落到哪种数据库。同一命名空间可换后端而不改键口径；检索时先按命名空间取数，再由后端接口读写。mini 把命名空间压缩为内存字典里的 kind 标注，键口径与真实侧对应，但不实现多后端装配。

三个核心画像 KV 在引擎装配阶段初始化：`full_docs`、`full_entities`、`full_relations` 各自按命名空间与 workspace 构造，嵌入函数沿用引擎统一配置。实体画像键是规范化实体名，关系画像键是规范化端点后的 `src->tgt`：

**`lightrag/lightrag.py · 第 2362–2374 行`（真实源码）**

```python
        self.full_docs: BaseKVStorage = self.key_string_value_json_storage_cls(  # type: ignore
            namespace=NameSpace.KV_STORE_FULL_DOCS,
            workspace=self.workspace,
            embedding_func=self.embedding_func,
        )

        self.full_entities: BaseKVStorage = self.key_string_value_json_storage_cls(  # type: ignore
            namespace=NameSpace.KV_STORE_FULL_ENTITIES,
            workspace=self.workspace,
            embedding_func=self.embedding_func,
        )

        self.full_relations: BaseKVStorage = self.key_string_value_json_storage_cls(  # type: ignore
```

跟踪行 KV 紧随其后装配：`entity_chunks`、`relation_chunks`、`chunk_kg_refs` 记录实体/关系由哪些 chunk 贡献、chunk 反向引用了哪些图谱元素。归并前置持久化有一条顺序约束：图变更之前先把候选全集 upsert 到 `full_entities`/`full_relations`，flush 之后才允许图突变；重建引用归因时，实体/关系先映射到各自 chunk_ids 集合，再汇总出 all_referenced_chunk_ids。

画像快照与图变更的顺序约束保证一致性：先把候选全集 upsert 到 KV 快照，flush 完成后再突变图；这样图上出现的节点边在 KV 里都有快照可回挂。删除归因时，先从实体/关系映射到 chunk_ids 集合，再汇总出被引用的全部 chunk；删除时按这份归因集合判断哪些 chunk 与画像需要回收。

向量库的元字段也在装配阶段定死：实体向量 `meta_fields` 为 `entity_name`、`source_id`、`content`、`file_path`；关系向量 `meta_fields` 为 `src_id`、`tgt_id`、`source_id`、`content`、`file_path`。chunk 向量单独成桶，与实体/关系向量隔离。画像三层不要互相替代：图属性是检索时的轻量摘要，KV 快照是完整字段来源，跟踪行是归因权威；查询展示可能优先读图属性，需要完整描述或删除归因时才回 KV 与跟踪行。三层在归并阶段同步写入，mini 由 `_write_profiles` 一次完成，真实侧按顺序分批 upsert。

快照 KV 的键稳定性直接影响增量与删除：键依赖规范化后的实体名或关系键，名称规范化规则变更会导致旧快照键对不上；重建索引时应连同旧快照一起清理，避免新旧键并存。跟踪行与快照同名空间隔离，互不覆盖。

画像条数在快照、图与向量三处应保持一致：实体画像数等于图节点数等于实体向量数，关系画像数等于图边数等于关系向量数；对账不一致时优先查归并写入顺序与删除残留。

**`lightrag/lightrag.py · 第 2406–2418 行`（真实源码）**

```python
        self.entities_vdb: BaseVectorStorage = self.vector_db_storage_cls(  # type: ignore
            namespace=NameSpace.VECTOR_STORE_ENTITIES,
            workspace=self.workspace,
            embedding_func=self.embedding_func,
            meta_fields={"entity_name", "source_id", "content", "file_path"},
        )
        self.relationships_vdb: BaseVectorStorage = self.vector_db_storage_cls(  # type: ignore
            namespace=NameSpace.VECTOR_STORE_RELATIONSHIPS,
            workspace=self.workspace,
            embedding_func=self.embedding_func,
            meta_fields={"src_id", "tgt_id", "source_id", "content", "file_path"},
        )
        self.chunks_vdb: BaseVectorStorage = self.vector_db_storage_cls(  # type: ignore
```

元字段的作用是召回后回挂结构化信息：实体向量命中后可按 entity_name 回 KV 取画像，关系向量命中后可按 src_id/tgt_id 回挂端点；source_id 与 file_path 支撑引用追溯，删除时按来源片段定位残留。

向量元字段与画像键配合形成两条召回路径：语义路径靠向量相似度命中，再用元字段里的实体名或关系键回挂 KV 画像；精确路径直接按实体名或关系键读 KV。source_id 与 file_path 同时承担引用追溯与删除定位，删除时先按来源片段找出残留节点边，再清对应画像与向量。

mini 侧 `KVStorage` 是通用键值画像存储，实体画像、关系画像、索引键共用同一接口：`upsert` 批量写入且同键合并字段，`get` 按键读取，`all` 返回按键排序的副本，`keys` 返回排序后的键集合，`delete` 删单键。kind 字段只用于快照标注，不参与键逻辑：

**`mini_lightrag/kv.py · 第 29–62 行`（mini 内核）**

```python
class KVStorage:
    """通用键值画像存储（实体画像 / 关系画像 / 索引键共用同一接口）。

    Args:
        kind: 画像类别标签（``entity`` / ``relation`` / ``chunk``），仅用于快照。
    """

    def __init__(self, kind: str = CACHE_KIND_ENTITY) -> None:
        self.kind: str = kind
        self._store: Dict[str, Dict[str, Any]] = {}

    def upsert(self, keys: Sequence[str], values: Sequence[Dict[str, Any]]) -> None:
        """批量写入：``keys`` 与 ``values`` 等长；同键合并字段。"""
        if len(keys) != len(values):
            raise ValueError("keys and values must have equal length")
        for key, value in zip(keys, values):
            existing = self._store.get(key)
            if existing is None:
                self._store[key] = dict(value)
            else:
                existing.update(value)

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        """按键读取；未命中返回 ``None``。"""
        record = self._store.get(key)
        return dict(record) if record is not None else None

    def all(self) -> Dict[str, Dict[str, Any]]:
        """返回全部画像（键排序，副本）。"""
        return {k: dict(v) for k, v in sorted(self._store.items())}

    def keys(self) -> List[str]:
        """返回全部键（排序）。"""
        return sorted(self._store.keys())
```

mini 引擎的 `_write_profiles` 把图节点与边分别写成实体画像 KV、关系画像 KV，并同步写入对应向量桶。实体键用节点名，关系键用关系键；每条画像携带名称/类型/描述/来源片段/度数/社区标签，关系画像携带起点/终点/关键词/描述/权重/来源片段：

**`mini_lightrag/pipeline.py · 第 174–218 行`（mini 内核）**

```python
    def _write_profiles(self, chunks: List[Chunk]) -> None:
        """把实体 / 关系画像写入 KV 与向量库（实体名、关系键作为向量 id）。"""
        entity_keys: List[str] = []
        entity_values: List[Dict[str, Any]] = []
        for name, node in self.graph.nodes.items():
            entity_keys.append(name)
            entity_values.append(
                {
                    "name": name,
                    "type": node.type,
                    "description": node.description,
                    "source_id": node.source_id,
                    "degree": node.degree,
                    "community": node.community,
                }
            )
            self.vector.upsert(
                name,
                f"{node.name} {node.description}",
                "entity",
                payload={"type": node.type, "community": node.community},
            )
        self.entity_kv.upsert(entity_keys, entity_values)

        rel_keys: List[str] = []
        rel_values: List[Dict[str, Any]] = []
        for key, rel in self.graph.edges.items():
            rel_keys.append(key)
            rel_values.append(
                {
                    "src": rel.src,
                    "tgt": rel.tgt,
                    "keywords": rel.keywords,
                    "description": rel.description,
                    "weight": rel.weight,
                    "source_id": rel.source_id,
                }
            )
            self.vector.upsert(
                key,
                f"{rel.src} {rel.tgt} {' '.join(rel.keywords)} {rel.description}",
                "relation",
                payload={"keywords": rel.keywords},
            )
        self.relation_kv.upsert(rel_keys, rel_values)
```

对照真实侧：真实画像 KV 生产后端可为 PostgreSQL、Redis、MongoDB，向量库可为 PGVector、Milvus、Qdrant、OpenSearch 等；mini 全部在内存字典中，进程结束即丢失。真实侧 `entity_chunks` 跟踪行读取时，`stored_chunks.get("chunk_ids", [])` 是权威口径，行存在但为空也不能用图节点 source_id 回填；mini 用 `source_id` 字段承担同样的归因职责。

LLM 响应缓存单独成库，不能与画像 KV 混看：缓存键是 prompt 哈希，值是模型响应，用于重复抽取同一段时复用；画像键是实体名或关系键，值是结构化快照。两者写入时机、失效条件与用途都不同，缓存不带 TTL，画像随图谱更新而 upsert。

实体与关系画像在字段构成上略有差别：实体画像含类型、度数与来源片段，关系画像含起点终点、关键词与权重；两者共用同一 KV 接口与向量桶口径。查询时按画像类型选择回挂字段，不把关系键当实体名读。

chunk 索引键与实体关系键分属不同桶：chunk 向量与正文快照按 chunk_id 索引，实体关系画像按名称/关系键索引；召回时先确定桶类型，再按键回挂，避免跨桶混用键。

画像三层在本章按职责拆开讲解，实际运行时由引擎装配统一调度；面试时先讲清图属性、KV 快照、跟踪行各存什么，再讲键口径与召回路径，层次会更清楚。

画像层不产生独立模型调用，这一口径在第 1 章成本模型中已经说明：画像内容来自抽取与归并产物，不另起一轮推理。

### 四、动手验证

运行命令：`python demos/run_all.py --only demo_05`。快照 `outputs/expected/demo_05_llm_profiling.txt` 的 5.1 节是实体画像 KV：`entity_profile_count: 13`，13 个实体键依次为云岭生鲜、信息部、冷藏车厢、华南冷链专线、南山分拨中心、年度配送合同、星舟物流、星舟科技、智能调度系统、次日达时效、自动分拣线、运营部、陈思远；示例画像 `云岭生鲜` 含 `community: "c-07"`、`degree: 1`、`description: "星舟物流的长期客户"`、`source_id: "chk-0003"`、`type: "organization"`。

5.2 节是关系画像 KV：`relation_profile_count: 11`，关系键形如 `信息部->智能调度系统`、`华南冷链专线->冷藏车厢`；示例画像 `信息部->智能调度系统` 描述"信息部运维智能调度系统"，关键词 `["系统", "运维"]`，来源 `chk-0004`，权重 1.0。5.3 节是向量存储分桶：`vector_stats` 为 `chunk: 4`、`entity: 13`、`relation: 11`，`vector_total: 28`，画像条数与向量条数一一对应。

5.4 节是真实侧画像键形态口径：实体画像 KV 键为规范化实体名；关系画像 KV 键为 `src->tgt` 规范化端点后的有向关系键；chunk 索引键为 `chunk_id`（`chk-0001…`，对应真实侧 chunk 记录 id）；默认后端口径为 KV=JsonKVStorage、向量=NanoVectorDBStorage、图=NetworkXStorage、文档状态=JsonDocStatusStorage。

5.1 节 13 个实体键与图节点一一对应，示例画像里的 community 字段是 mini 教学标签，degree 为边数，source_id 指向首次贡献片段；真实侧画像不含 community 字段。5.3 节向量合计 28 与画像条数对齐，说明每个实体/关系画像都有一条对应向量，chunk 向量独立成桶；召回后按元字段回挂画像，不跨桶混用。

小实验（不改快照）：在 `mini_lightrag/pipeline.py` 中查看 `_write_profiles`，确认实体键来自 `self.graph.nodes` 的名称、关系键来自 `self.graph.edges` 的键；再对照快照 5.1、5.2 节的键列表，确认画像键与图节点/边键一一对应。查看 `kv.py` 的 `LLMCache`，区分画像 KV 与响应缓存：前者存抽取/归并产物，后者存 prompt 哈希到响应的映射，两者键口径与用途都不同。

### 五、自测题与答案

1. 本版本是否存在独立的 LLM profiling 调用阶段？画像内容来自哪里？
答：不存在独立画像调用阶段；画像体现在图节点/边属性、`full_entities`/`full_relations` KV 快照、`entity_chunks`/`relation_chunks` 跟踪行三层，内容来自抽取与归并产物，见 `lightrag/namespace.py#L8-L15`。

2. 实体画像与关系画像的 KV 键分别是什么？
答：实体画像键为规范化后的实体名；关系画像键为规范化端点后的有向 `src->tgt`，见 `lightrag/lightrag.py#L2362-L2374` 与快照 5.4 节。

3. 真实侧实体向量与关系向量的元字段分别包含哪些？
答：实体向量 `entity_name/source_id/content/file_path`；关系向量 `src_id/tgt_id/source_id/content/file_path`，见 `lightrag/lightrag.py#L2406-L2418`。

4. 读取 entity_chunks 跟踪行时，什么情况下不能用图节点 source_id 回填？
答：跟踪行是权威来源，行存在但为空也以其为准，不能用图节点 source_id 回填，见 `lightrag/operate.py#L3155-L3161`。

5. 快照 demo_05 中实体、关系画像条数与向量分桶各是多少？
答：实体画像 13 条、关系画像 11 条；向量 chunk 4、entity 13、relation 11，合计 28，见 `outputs/expected/demo_05_llm_profiling.txt` 5.1、5.3 节。

## 第 6 章 四类存储：KV、向量、图、文档状态及默认/生产后端

### 一、本章目标与前置

本章要回答：LightRAG 的持久化被划分为哪几类存储，每类存储承担什么数据，默认后端是什么，生产环境可选后端有哪些，注册表中哪些名称是现役、哪些是废弃或死映射。前置概念是第 5 章的画像分层：KV 存画像快照与跟踪行，向量库存 chunk/实体/关系嵌入，图存节点边结构，文档状态存摄入调度状态。本章不展开各后端的部署与一致性细节（第 19 章、第 24 章），也不展开缓存层。

阅读本章要区分"默认后端"与"推荐生产后端"：真实侧默认组合全是本地零依赖实现，单机可跑；生产可替换为 PostgreSQL、Redis、MongoDB、Milvus、Qdrant、Neo4j、Memgraph 等组合。注册表名称清单不等于可启动后端，部分名称只存在于映射表、无对应实现文件，另有废弃映射指向新后端。还要理解抽象契约的作用：四类存储各自声明必需方法，工厂按契约校验后端，替换后端时只要满足方法集即可接入，上层编排不感知后端差异。

四类存储对应不同读写模式：KV 是按键点查与批量 upsert，向量是相似度召回，图是邻接遍历与边属性查询，状态表是按状态过滤与去重判定。理解存储分工是为了读懂第 7 章增量与删除：增量只新增缺失的 chunk 与画像，删除则按归因集合反向清理四类存储，任何一类残留都会造成查询脏数据。

后端选型还影响运维边界：外部服务后端要维护连接串、高可用与备份，本地零依赖后端则把全部状态放在文件或内存。教程演示用默认组合，生产部署要先评估数据规模、并发量与持久化要求，再按类别逐步替换后端，而不是一次性换成全套外部数据库。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| KV 存储 | 画像快照、跟踪行、文档正文与响应缓存的键值存储 | lightrag/kg/__init__.py |
| 向量存储 | chunk、实体、关系三类嵌入记录的相似度召回存储 | lightrag/kg/__init__.py |
| 图存储 | 节点、边及其属性的图结构存储 | lightrag/kg/__init__.py |
| 文档状态存储 | 记录每个 doc_id 摄入状态与失败信息的调度存储 | lightrag/kg/__init__.py |
| 配置存储 | 独立第五类存储，保存引擎配置；Redis 被刻意排除 | lightrag/kg/__init__.py |
| STORAGES 注册表 | 后端名称到模块路径的映射，工厂据此动态 import | lightrag/kg/__init__.py |
| DEPRECATED_STORAGES | 废弃后端到替代后端的映射清单 | lightrag/kg/__init__.py |
| DocStatusStorage | mini 侧文档状态表，doc_id 到状态记录的内存字典 | mini_lightrag/docstatus.py |

### 三、真实源码逐段讲解

真实侧引擎字段默认值直接给出四类业务存储的默认后端：KV 为 `JsonKVStorage`，向量为 `NanoVectorDBStorage`，图为 `NetworkXStorage`，文档状态为 `JsonDocStatusStorage`。配置存储默认空串，跟随 kv_storage；当 kv_storage 是 Redis 时退回 Json：

**`lightrag/lightrag.py · 第 890–899 行`（真实源码）**

```python
    kv_storage: str = field(default="JsonKVStorage")
    """Storage backend for key-value data."""

    vector_storage: str = field(default="NanoVectorDBStorage")
    """Storage backend for vector embeddings."""

    graph_storage: str = field(default="NetworkXStorage")
    """Storage backend for knowledge graphs."""

    doc_status_storage: str = field(default="JsonDocStatusStorage")
```

四个默认后端的性质要讲清：JsonKVStorage 是 JSON 文件型 KV，NanoVectorDBStorage 是本地轻量向量库，NetworkXStorage 基于 NetworkX 内存图结构，JsonDocStatusStorage 是 JSON 文件型状态表。它们都不依赖外部服务，适合开箱演示与本地开发；把它们当成生产数据库是常见误读。

默认后端与生产后端的差距要讲清：JSON 文件型存储适合小数据与演示，数据量增大后文件读写与全量加载会成为瓶颈；本地向量库与内存图不支持多进程并发与持久化扩展。生产替换时按类别分别选型，KV 可上 PostgreSQL/Redis/MongoDB，向量可上 Milvus/Qdrant/PGVector/OpenSearch，图可上 Neo4j/Memgraph/PG 图表，状态表随 KV 后端迁移。

注册表按类别列出现役实现与必需方法。KV 5 个、GRAPH 7 个、VECTOR 8 个、DOC_STATUS 5 个、CONFIG 4 个。VECTOR 清单中 Chroma 已被注释掉；NoopVectorDB 是占位实现，NanoVectorDB 是默认本地向量库。每个类别声明 `required_methods`，工厂按方法契约校验后端是否可接入：

**`lightrag/kg/__init__.py · 第 1–35 行`（真实源码）**

```python
STORAGE_IMPLEMENTATIONS = {
    "KV_STORAGE": {
        "implementations": [
            "JsonKVStorage",
            "RedisKVStorage",
            "PGKVStorage",
            "MongoKVStorage",
            "OpenSearchKVStorage",
        ],
        "required_methods": ["get_by_id", "upsert"],
    },
    "GRAPH_STORAGE": {
        "implementations": [
            "NetworkXStorage",
            "Neo4JStorage",
            "PGGraphStorage",
            "PGTableGraphStorage",
            "MongoGraphStorage",
            "MemgraphStorage",
            "OpenSearchGraphStorage",
        ],
        "required_methods": ["upsert_node", "upsert_edge"],
    },
    "VECTOR_STORAGE": {
        "implementations": [
            "NoopVectorDBStorage",
            "NanoVectorDBStorage",
            "MilvusVectorDBStorage",
            "PGVectorStorage",
            "FaissVectorDBStorage",
            "QdrantVectorDBStorage",
            "MongoVectorDBStorage",
            "OpenSearchVectorDBStorage",
            # "ChromaVectorDBStorage",
        ],
```

各类后端的方法契约不同：KV 必需 `get_by_id`、`upsert`；图必需 `upsert_node`、`upsert_edge`；向量必需 `query`、`upsert`；文档状态必需 `get_docs_by_statuses`。配置存储是独立第五类，清单封闭为 4 个，Redis 被刻意排除，也不允许向量后端担任配置存储。

方法契约是工厂接入的硬门槛：后端类必须实现类别声明的全部必需方法，缺方法在初始化校验时被拒；方法签名可由后端自行扩展，但上层只调用契约内方法。这样替换后端不改变编排流程，也便于为新后端写适配器。mini 四类内存结构各自实现对应方法集，是契约的教学版实现。

类别枚举的封闭性影响选型：CONFIG 清单封闭为 4 个且刻意排除 Redis，配置存储不允许复用向量后端；新增类别或后端要同时更新注册表、必需方法清单与环境变量声明。mini 不实现配置存储类别，工程演示配置由引擎参数直接持有。

后端实例化顺序在引擎装配阶段固定：先构造图存储，再向量与 KV 画像，最后状态表；各存储持有独立命名空间与 workspace 路径。新增文档时按这个顺序写入，删除时反向清理；顺序错乱会出现图已写入但画像未落盘的中间态。

状态表后端与 KV 后端可独立选型：状态表只存 doc_id 到状态记录的轻量映射，KV 存完整画像快照；增量判重只读状态表，画像读取走 KV，两者职责不互相替代。

枚举数量是版本现状：KV 5、GRAPH 7、VECTOR 8、DOC_STATUS 5、CONFIG 4；版本升级后枚举可能增减，读讲义时以对应源码注册表为准，不在教材里背死数字。

废弃映射明确了老名称到新后端的替换：RedisKVStorage 指向 PGKVStorage，RedisDocStatusStorage 指向 PGDocStatusStorage，PGGraphStorage 指向 PGTableGraphStorage。需要注意 RedisKV 与 RedisDoc 同时仍出现在现役实现列表里，属于列入废弃但尚未移除，不能说成已完全删除，也不能说成推荐生产后端。

废弃与现役的边界要逐条核对：列入 DEPRECATED 的老名称在配置中仍可解析到替代后端，提示迁移；现役列表里的 RedisKV、RedisDoc 尚未移除，但不应作为新部署首选。判断一个后端是否可生产，要看三点：是否有现役实现文件、是否声明了必需环境变量、是否不在废弃映射指向链上：

**`lightrag/kg/__init__.py · 第 76–80 行`（真实源码）**

```python
    "RedisKVStorage": "PGKVStorage",
    "RedisDocStatusStorage": "PGDocStatusStorage",
    "PGGraphStorage": "PGTableGraphStorage",
}

```

`STORAGES` 名称到模块路径的映射里，`AGEStorage` 与 `ChromaVectorDBStorage` 是死映射：`lightrag/kg/` 下没有对应的 `age_impl.py` 与 `chroma_impl.py`，Chroma 实现落在 deprecated 目录。注册表名称清单不能等同于可启动后端，选后端时要同时核对实现文件与环境变量要求。`STORAGE_ENV_REQUIREMENTS` 逐后端声明必需环境变量，包括 MONGO_URI、REDIS_URI、POSTGRES_*、NEO4J_*、MEMGRAPH_URI、MILVUS_*、QDRANT_URL、OPENSEARCH_HOSTS 等；缺环境变量时后端在初始化阶段就会暴露配置问题。

环境变量与实现文件是两道独立核对：注册表给了名称到模块路径的映射，但部分后端还要外部服务与连接串；缺环境变量时初始化阶段报错，而不是调用时才暴露。选后端时先核对实现文件存在，再核对环境变量清单，最后确认后端版本与依赖兼容。

mini 侧四类存储各对应一个内存结构。`DocStatusStorage` 以 doc_id 为键存状态记录，`set_status` 写入或更新状态，`get_status` 不存在抛 `NotFoundError`，`list_by_status` 按状态返回排序 id，`summary` 给出各状态计数快照，`delete` 删状态记录：

**`mini_lightrag/docstatus.py · 第 22–46 行`（mini 内核）**

```python
class DocStatusStorage:
    """文档状态表：doc_id → 状态记录。"""

    def __init__(self) -> None:
        self._records: Dict[str, Dict[str, Any]] = {}

    def set_status(
        self,
        doc_id: str,
        status: DocStatus,
        error: Optional[str] = None,
    ) -> None:
        """写入 / 更新文档状态；``error`` 仅在 failed 时保留。"""
        self._records[doc_id] = {
            "doc_id": doc_id,
            "status": DocStatus(status).value,
            "error": error,
        }

    def get_status(self, doc_id: str) -> Dict[str, Any]:
        """读取状态；不存在抛 ``NotFoundError("document not found: <doc_id>")``。"""
        record = self._records.get(doc_id)
        if record is None:
            raise NotFoundError(f"document not found: {doc_id}")
        return dict(record)
```

mini 的向量存储按 chunk/entity/relation 三桶分治，`upsert` 写入一条嵌入记录，`query` 按余弦排序召回，`delete` 跨桶删给定 id；阈值默认 0.0，结果按分数降序、同分按 id 升序，保证确定性：

**`mini_lightrag/vectorstore.py · 第 33–54 行`（mini 内核）**

```python
class VectorStorage:
    """内存向量存储：按类别分桶，余弦排序召回。

    Args:
        embedding: 确定性嵌入器；缺省构造 ``HashEmbedding()``。
    """

    def __init__(self, embedding: Optional[HashEmbedding] = None) -> None:
        self.embedding = embedding or HashEmbedding()
        self._buckets: Dict[str, Dict[str, Dict[str, Any]]] = {
            kind: {} for kind in VECTOR_KINDS
        }

    def upsert(self, record_id: str, text: str, kind: str, payload: Optional[Dict[str, Any]] = None) -> None:
        """写入一条向量记录；同 id 覆盖。"""
        if kind not in VECTOR_KINDS:
            raise ValidationError(f"unknown vector kind: {kind}")
        self._buckets[kind][record_id] = {
            "text": text,
            "vector": self.embedding.embed(text),
            "payload": dict(payload or {}),
        }
```

对照真实侧：真实 KV 抽象契约提供 `get_by_id`、`get_by_ids`、`filter_keys`、`upsert`、`delete`、`is_empty`；向量抽象提供嵌入函数校验、pending batch 嵌入与实体/关系删除；图抽象继承命名空间生命周期并支持未提交突变丢弃。mini 用字典与哈希向量简化了这些契约，所有数据在内存，进程结束即丢失；`HashEmbedding` 的词项 n-gram 分桶不表达真实语义，只用于确定性演示召回排序。

四类存储的生命周期由引擎装配统一管理：初始化时按类别构造，shutdown 时各自关闭连接；命名空间隔离使同一后端可承载多张画像表。真实侧后端抽象还支持批量写入与未提交突变丢弃，避免半截写入污染图谱；mini 由内存字典直接保证写入原子性，不实现事务边界。

向量后端的召回语义由嵌入模型与距离度量共同决定：同一后端换嵌入模型后历史向量不兼容，需重建索引；图后端的邻接查询与属性过滤能力也因实现而异。替换后端时除方法契约外，还要核对召回口径与查询能力是否满足检索需求。

后端替换的迁移步骤一般是：先在新后端初始化并跑通小样本写入召回，再把旧数据按命名空间迁移过去，最后切引擎配置；切换期间保留旧后端只读，便于回滚。mini 不涉及迁移，全部内存结构重启即重建。

四类存储的写读删闭环在快照 6.1 到 6.4 各演示一遍：upsert 写入、读回校验、delete 清理；理解这个闭环后，第 7 章按归因集合反向清理就容易对照。

默认后端全部本地零依赖，是演示与开发基线；生产选型按第 6 章枚举与环境变量清单逐项核对，不在讲义中给出具体部署推荐。

### 四、动手验证

运行命令：`python demos/run_all.py --only demo_06`。快照 `outputs/expected/demo_06_four_storages.txt` 的 6.1 节是 KV 画像存储写读删：`after_upsert_count: 1`，`read_back: "演示画像"`，`after_delete_count: 0`。6.2 节是向量存储：`after_upsert_count: 1`，`read_back: ["chk-9999"]`，删后 0。6.3 节是图存储：`after_upsert_stats` 为 `described_nodes: 1`、`edges: 1`、`nodes: 2`，`neighbors: ["另一实体"]`，删后 `described_nodes: 0`、`edges: 0`、`nodes: 0`。6.4 节是文档状态存储：`after_upsert_count: 1`，`read_back: "pending"`，删后 0。四个小节分别演示了四类存储的写、读、删闭环。

6.5 节是引擎基线：插入 4 篇后 `chunks: 4`、`documents: 4`、`entities: 13`、`entity_kv: 13`、`relations: 11`、`relation_kv: 11`、`vectors: 28`，图 `nodes: 13`、`edges: 11`，文档状态 `processed: 4`。删除 doc-b 后，`delete_result` 为 `deleted_chunks: 1`、`deleted_entities: 3`、`deleted_relations: 3`；剩余 `chunks: 3`、`documents: 3`、`entities: 10`、`relations: 8`、`vectors: 21`，图 `nodes: 10`、`edges: 8`。6.6 节给出真实侧默认后端：`kv: JsonKVStorage`、`vector: NanoVectorDBStorage`、`graph: NetworkXStorage`、`doc_status: JsonDocStatusStorage`。

6.1 到 6.4 四小节构成四类存储的最小闭环：每条都演示 upsert、读回、delete 三步，KV 与向量按键删，图删节点边，状态表删 doc_id 记录。6.5 节基线 13 实体、11 关系、28 向量与第 5 章画像条数对齐；删 doc-b 后实体 10、关系 8、向量 21，差额正是被删 chunk 独占的图谱元素，仍被其他文档引用的实体保留。

小实验（不改快照）：在 `mini_lightrag/pipeline.py` 的 `__init__` 中查看四类存储实例化顺序：`GraphStorage`、`VectorStorage`、`KVStorage`（entity）、`KVStorage`（relation）、`KVStorage`（chunk）、`DocStatusStorage`，外加 `LLMCache`；再对照快照 6.5 节基线计数，确认画像 KV 条数与图节点/边数一致。在 `mini_lightrag/vectorstore.py` 中查看三桶注册表，对照真实侧 VECTOR 清单的分类口径。

### 五、自测题与答案

1. 真实侧四类业务存储的默认后端分别是什么？
答：KV=JsonKVStorage、向量=NanoVectorDBStorage、图=NetworkXStorage、文档状态=JsonDocStatusStorage，见 `lightrag/lightrag.py#L890-L899`。

2. 注册表五类后端各有多少个现役实现？
答：KV 5、GRAPH 7、VECTOR 8、DOC_STATUS 5、CONFIG 4；Chroma 在 VECTOR 清单中已被注释，见 `lightrag/kg/__init__.py#L1-L73`。

3. `AGEStorage` 与 `ChromaVectorDBStorage` 在注册表中是什么性质？
答：是死映射：`lightrag/kg/` 下无对应实现文件，Chroma 实现落在 deprecated 目录，不能按现役后端启动，见 `lightrag/kg/__init__.py#L176-L179`。

4. 废弃映射 RedisKVStorage、RedisDocStatusStorage、PGGraphStorage 分别指向什么后端？
答：RedisKVStorage→PGKVStorage、RedisDocStatusStorage→PGDocStatusStorage、PGGraphStorage→PGTableGraphStorage，见 `lightrag/kg/__init__.py#L76-L80`。

5. 快照 demo_06 删除 doc-b 前后，实体、关系、向量计数各是多少？
答：删前实体 13、关系 11、向量 28；删后实体 10、关系 8、向量 21，见 `outputs/expected/demo_06_four_storages.txt` 6.5 节。

## 第 7 章 增量更新与删除：只抽新增、合并图谱、删除一致性

### 一、本章目标与前置

本章要回答：第二批文档进来时，哪些 chunk 需要重新调 LLM 抽取；重复 doc_id 如何判定；删除一篇文档后，图节点、关系边、画像 KV、向量与状态记录如何保持一致，跨文档共享实体在什么条件下保留、什么条件下回收。前置概念是第 2 章的文档状态与第 5 章的画像/跟踪行：增量判重依赖状态表，删除归因依赖来源片段与跟踪行。本章不展开评测口径与故障恢复流程。

阅读本章要先区分增量与删除两条写入反向链路。增量链路是"只对新增 chunk 抽"：已存在或终态文档不重复入队，已有抽取结果优先复用缓存，缺缓存的 chunk 才回 LLM。删除链路是"先删块与跟踪、再清图谱元素、最后清快照"：顺序反了会留下 stranded 的图谱引用；真实侧是多后端一致性操作，mini 按来源片段归属做教学简化。删除一致性的难点不在删主记录，而在处理跨文档共享实体：一篇文档删掉后，仍被其他文档引用的节点必须保留，只有所有引用都消失的孤立节点才回收。

增量与删除看似方向相反，实际共享同一套归因数据：增量判重靠状态表去重，删除归因靠来源片段与跟踪行；画像键、实体/关系键、chunk 索引键在第 5 章已经固定，删除时按这些键反向定位残留。理解本章要把"新增只补缺失、删除只清独占"两条原则贯穿，避免把跨文档共享实体误删。

增量与删除的产物都要回到四类存储对账：增量后 chunk、实体、关系、向量与状态计数应一致增长；删除后残留计数应符合回收规则。对账口径沿用第 5 章画像条数与第 6 章存储分类，先看计数再看具体残留。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 入站判重 | 按 doc_id 过滤已存在/终态文档，避免重复入队与重复抽取 | lightrag/pipeline.py |
| 抽取结果缓存 | 已抽取 chunk 的 LLM 结果按缓存键复用，缺缓存才回模型 | lightrag/operate.py |
| 孤立实体回收 | 失去全部邻居且来源片段已删或不在 chunk KV 的节点，同步清画像与向量 | mini_lightrag/pipeline.py |
| 跨文档共享实体 | 由多篇文档共同引用的实体，最后一处引用消失前不回收 | lightrag/lightrag.py |
| 文档级快照清理 | 所有中间阶段完成后，最后删除 full_entities/full_relations 中该文档快照 | lightrag/lightrag.py |
| rebuild_knowledge_from_chunks | 按剩余 chunk 缓存重建受影响实体/关系的两策略方法 | lightrag/operate.py |
| ConflictError | mini 侧资源冲突异常，重复 doc_id 上传固定文案 | mini_lightrag/errors.py |
| delete_doc | mini 侧删除文档并清理四类存储的引擎方法 | mini_lightrag/pipeline.py |

### 三、真实源码逐段讲解

入站判重发生在 pipeline 入队处：用 `doc_status.filter_keys` 按候选 doc_id 集合过滤出 missing_ids，已存在或终态的文档不重复入队；存储拒绝记录只在本批次内按精确身份 memoize，不授予来源或内容哈希所有权：

**`lightrag/pipeline.py · 第 1325–1335 行`（真实源码）**

```python
            missing_ids = await self.doc_status.filter_keys(
                {doc_id for doc_id, _ in candidates}
            )

            # Memoize storage rejections only for this batch and exact lookup
            # identity. They never grant ownership of a source or content hash.
            stored_rejections: dict[tuple[str, str, str | None], dict[str, Any]] = {}
            for index, (doc_id, content_data) in enumerate(candidates):
                file_path = content_data["file_path"]
                source_key = unicodedata.normalize("NFC", file_path)
                content_hash = content_data.get("content_hash")
```

判重分两类终态：已 ACK 或已清理的文档视为 ALREADY_TERMINAL，排队中或已排队的请求视为 ACCEPTED 幂等接收。状态机把"重复提交"与"真正冲突"分开：排队态重复请求不报错，终态重复请求直接跳过，避免把同一篇文档重复送入抽取链路。

状态机终态划分要与删除链路衔接：DELETING 是删除重试中的中间态，正常摄入不进入；删除失败保留该状态供下次续跑，重试时先读状态再决定动作。重复提交在排队态幂等接收，终态重复请求跳过，这套口径使批量重放同一批文档不会产生重复抽取。

抽取复用侧，`_get_cached_extraction_results` 优先复用 llm_response_cache 中已有抽取行，缺缓存的 chunk 才回 LLM。这就是增量"只抽新增"的落地：第一批文档的 chunk 抽取结果进入缓存，第二批只对新增 chunk 发抽取调用，存量 chunk 不重复计费；缓存键由 mode、cache_type 与 prompt 哈希组成，命中即复用。

缓存复用是增量成本控制的关键：缓存键由抽取模式、缓存类型与提示词哈希组成，同一 chunk 同一提示词命中即复用；提示词或配置变更后缓存失效，需要重新抽取。增量链路不主动清存量缓存，因此新增文档不会触发存量 chunk 重抽；只有缓存未命中才占用模型调用。

删除入口 `adelete_by_doc_id` 的文档注释写明：删除文档及其 chunks、图谱元素；部分受影响实体关系由剩余 chunk 缓存重建；失败时保留 DELETING 状态待重试。重建分 best_effort 与 rollback 两策略：best_effort 缺缓存 chunk 回 LLM 重抽、失败抛错；rollback 不调 LLM、只记报告。

重建两策略的取舍对应不同失败容忍度：best_effort 在缺缓存时回 LLM 重抽，尽量保持图谱完整，但失败抛错；rollback 不调模型、只记报告，适合不希望增量删除额外产生调用的场景。删除受影响实体关系时，先按剩余 chunk 缓存重建，缓存不足才进入策略分支；mini 不实现重算，只按来源片段判定残留。

删除入口的文档注释与状态保留机制对应真实侧重试链路：失败时不把文档标成已删除，而是留在 DELETING，记录失败信息；下次调用删除或重放时先读状态，已完成步骤不重做。mini 用内存状态表模拟这套终态，不做跨后端重试。

增量与删除都以 doc_id 为最小调度单位：状态表记录文档级终态，chunk 与图谱元素级清理按归因集合展开。批量重放文档时，先判文档级状态再决定是否入队，避免重复触发 chunk 级抽取。

增量与删除对账时还要看文档状态计数：新增文档 processed 计数增加，删除文档状态记录移除；状态计数与 chunk、画像计数不符时，先排查状态表残留再查图谱元素。

本章快照数值只反映 mini 教学链路的确定性行为，真实侧多后端一致性与重算策略以源码锚点为准；两者对照时比结构与顺序，不比绝对计数。

**`lightrag/lightrag.py · 第 8948–8955 行`（真实源码）**

```python
    async def adelete_by_doc_id(
        self, doc_id: str, delete_llm_cache: bool = False
    ) -> DeletionResult:
        """Delete a document and all its related data, including chunks, graph elements.

        This method orchestrates a comprehensive deletion process for a given document ID.
        It ensures that not only the document itself but also all its derived and associated
        data across different storage layers are removed or rebuilt. If entities or relationships
```

真实侧删除有严格顺序约束：图/向量/跟踪贡献修复完成并 flush 后，才删 chunks_vdb、text_chunks、chunk_kg_refs；先删 chunk 会 stranded 图谱引用。实体/关系向量与跟踪行按存活对象集合删除；文档级快照 `full_entities.delete([doc_id])`、`full_relations.delete([doc_id])` 置于所有中间阶段之后，保证中途失败可续跑。向量侧删除抽象提供 `delete_entity` 与 `delete_entity_relation`。

删除顺序的每一步都对应一类残留风险：先修图谱与跟踪，保证剩余 chunk 仍能正确引用存活实体；再清 chunk 向量与正文快照；最后清文档级画像快照。中途失败时保留 DELETING 状态，下次从已完成步骤续跑；快照后置使重试可安全重放，不会提前丢失画像。

mini 侧重复 doc_id 在入引擎前判定：`_ensure_not_duplicate` 先 `get_status`，未命中 NotFoundError 视为新文档，已存在则抛 `ConflictError("document already exists: <doc_id>")`，不做静默 upsert；需要重写先删再插：

**`mini_lightrag/pipeline.py · 第 105–110 行`（mini 内核）**

```python
    def _ensure_not_duplicate(self, doc_id: str) -> None:
        try:
            self.docstatus.get_status(doc_id)
        except NotFoundError:
            return
        raise ConflictError(f"document already exists: {doc_id}")
```

mini 的 `delete_doc` 分五步清理：先删属于该文档的 chunk 向量与 chunk KV；再删来源片段属于被删 chunk 的关系边；再遍历全部节点，回收规则为"无邻居 且（source_id 属于被删集合 或 source_id 不在剩余 chunk_kv）"；同步清理对应实体/关系画像 KV 与向量；最后删文档状态记录。被其他文档仍引用的实体/关系保留：

**`mini_lightrag/pipeline.py · 第 224–276 行`（mini 内核）**

```python
    def delete_doc(self, doc_id: str) -> Dict[str, int]:
        """删除文档并清理四类存储：chunk 向量、文档状态、画像 KV、图节点 / 边。

        清理口径：
        1. 删除属于该文档的 chunk 向量与 chunk KV；
        2. 删除来源片段属于被删 chunk 的关系边；
        3. 删除失去全部关联边、且来源片段属于被删 chunk 的实体节点；
        4. 同步清理对应实体 / 关系画像 KV 与向量；
        5. 删除文档状态记录。
        被其他文档仍引用的实体 / 关系保留。
        """
        self.docstatus.get_status(doc_id)  # 不存在抛 NotFoundError

        chunk_records = [
            record
            for record in self.chunk_kv.all().values()
            if record.get("doc_id") == doc_id
        ]
        deleted_chunk_ids = sorted(record["id"] for record in chunk_records)
        deleted_set = set(deleted_chunk_ids)

        # 1) chunk 向量与 KV
        self.vector.delete(deleted_chunk_ids)
        for cid in deleted_chunk_ids:
            self.chunk_kv.delete(cid)

        # 2) 关系边清理
        stale_rel_keys = sorted(
            key
            for key, rel in self.graph.edges.items()
            if rel.source_id in deleted_set
        )
        removed_relations: List[Tuple[str, str, str]] = []
        for key in stale_rel_keys:
            rel = self.graph.edges.pop(key)
            removed_relations.append((rel.src, rel.tgt, key))
            self.relation_kv.delete(key)
            self.vector.delete([key])

        # 3) 实体节点清理：失去全部邻居，且其来源片段已被删除或已不存在于 chunk KV。
        #    规则用「来源片段是否仍存活」而不是「本次是否被删」，保证跨文档共享实体
        #    （首个来源片段先删、后续来源片段后删）在所有引用片段都消失后也能被回收。
        remaining_chunks = set(self.chunk_kv.keys())
        removed_entities: List[str] = []
        for name in sorted(self.graph.nodes):
            node = self.graph.nodes[name]
            if self.graph.neighbors(name, k=1):
                continue
            if node.source_id in deleted_set or node.source_id not in remaining_chunks:
                self.graph.nodes.pop(name, None)
                removed_entities.append(name)
                self.entity_kv.delete(name)
                self.vector.delete([name])
```

对照真实侧：真实删除涉及 KV、向量、图、状态多后端一致性，受影响实体可按剩余 chunk 缓存重建；mini 不做跨后端事务与重算，按来源片段归属判定残留。回收规则用"来源片段是否仍存活"而不是"本次是否被删"，保证跨文档共享实体在首个来源片段先删、后续片段后删的顺序下，最后一处引用消失后也能被回收。

跨文档共享实体的保留判据是"是否仍有存活引用"，而不是"是否出现在被删文档里"：节点只要还连着存活邻居、来源片段仍在剩余 chunk_kv，就保留；只有邻居清空且来源片段归属消失，才连同画像与向量一起回收。这条判据保证多篇文档共同描述的事实不会因其中一篇被删而丢失。

### 四、动手验证

运行命令：`python demos/run_all.py --only demo_07`。快照 `outputs/expected/demo_07_incremental_delete.txt` 的 7.1 节是第一批插入 doc-a/doc-b：`extract_calls_batch1: 2`，`entities: 8`、`relations: 6`、`vectors: 16`，文档状态 `processed: 2`。7.2 节是第二批增量插入 doc-c/doc-d：`extract_calls_batch2: 4`、`extract_calls_increment: 2`，即只对新增 chunk 调 EXTRACT；累计 `entities: 13`、`relations: 11`、`vectors: 28`。两次批次的调用差即增量新增 chunk 的抽取调用，存量 chunk 不重复计费。

7.3 节是重复 doc_id 的固定冲突报错：`error_type: "ConflictError"`，`error_message: "document already exists: doc-a"`。7.4 节是删除 doc-b：`delete_result` 为 `deleted_chunks: 1`、`deleted_entities: 3`、`deleted_relations: 3`；剩余实体 10 个，`华南冷链专线_retained: false`、`冷藏车厢_retained: true`、`运营部_retained: false`、`陈思远_retained: false`——冷藏车厢因 doc-d 仍引用而保留。删后 `chunks: 3`、`entities: 10`、`relations: 8`、`vectors: 21`。

7.5 节是删完全部文档的清理口径：`final_stats` 中 chunks、documents、entities、entity_kv、relation_kv、relations、vectors 全部为 0，`isolated_remaining_entities: []`；`residual_note` 注明 mini 孤立节点判定为失去全部邻居且来源片段已删或不在 chunk KV，同步清理画像 KV 与向量；真实侧按引用计数与多后端一致性处理。`zero_checks` 七项全部 true。

7.2 节增量调用 4 次、其中新增 2 次，对照第一批 2 次，说明第二批只对新 chunk 计费；累计 13 实体、11 关系、28 向量与基线一致。7.4 节冷藏车厢 retained=true 是典型跨文档共享：doc-b 删除不影响 doc-d 的引用；其余三个实体失去全部邻居与存活片段后回收。7.5 节七项 zero_checks 全 true，证明四类存储在全删后无残留画像、向量与状态记录。

小实验（不改快照）：在 `mini_lightrag/pipeline.py` 中查看 `delete_doc` 第三步的实体遍历条件，对照快照 7.4 节"冷藏车厢保留"的结果，确认保留原因是仍有邻居且来源片段存活；再查看 `_ensure_not_duplicate`，确认重复 doc_id 不做静默覆盖。把删除顺序改成先删 chunk 快照，观察残留图谱引用如何产生，体会真实侧"先修图谱后删块"的顺序约束。

### 五、自测题与答案

1. 增量插入时为什么只对新增 chunk 调 LLM？已存在文档如何处理？
答：入站按 doc_id 过滤已存在/终态文档，抽取结果优先复用 llm_response_cache，缺缓存的 chunk 才回 LLM，见 `lightrag/pipeline.py#L1325-L1335` 与 `lightrag/operate.py#L1927-L1940`。

2. mini 侧重复 doc_id 上传时抛什么异常、固定文案是什么？
答：抛 `ConflictError`，文案 `"document already exists: <doc_id>"`，不做静默 upsert，需先删再插，见 `mini_lightrag/pipeline.py#L105-L110`。

3. mini 侧孤立实体回收的完整规则是什么？
答：节点失去全部邻居，且其 `source_id` 属于被删 chunk 集合或已不在剩余 chunk_kv，才回收并同步清理画像 KV 与向量；被其他文档仍引用的实体保留，见 `mini_lightrag/pipeline.py#L266-L276`。

4. 真实侧删除为什么必须先修图谱/跟踪、后删 chunk 快照？
答：先删 chunk 会 stranded 图谱引用；图/向量/跟踪贡献修复 flush 后才删 chunks_vdb、text_chunks、chunk_kg_refs，文档级快照最后清理以保重试可续，见 `lightrag/lightrag.py#L8299-L8311`、`L8345-L8351`。

5. 快照 demo_07 中删除 doc-b 后哪些实体被保留？四篇全删后各计数是否归零？
答：冷藏车厢因 doc-d 仍引用而保留，华南冷链专线、运营部、陈思远被回收；四篇全删后 chunks/documents/entities/entity_kv/relation_kv/relations/vectors 全部为 0，见 `outputs/expected/demo_07_incremental_delete.txt` 7.4、7.5 节。

# 第二篇 检索

第一篇解决的是文档如何分块、抽取、归并并写进图谱与向量库；本篇视角转到用户提问之后：查询文本先被理解为双级关键词，再分别走进图谱检索路径与向量检索路径，随后在五种查询模式之间分派、合并成带 token 预算的上下文，最后经过重排与引用编号交还给生成层。第 8 章先讲查询理解的第一步——high-level 与 low-level 两级关键词从哪里来、怎么解析、空响应如何兜底；第 9、10 章分别展开图谱检索与 chunk 向量召回两条路径；第 11 章把两条路径放进 naive、local、global、hybrid、mix 五种模式里对照覆盖范围与成本；第 12 章讲上下文的合并、去重与预算裁剪；第 13 章收口于重排、来源引用与证据不足拒答。阅读时贯穿一条主线：检索侧的所有差异，最终都归结为“用哪一级关键词、查哪一类存储、保留多少条、留给 chunk 多少 token”。

## 第 8 章 双级关键词抽取：high-level 与 low-level

### 一、本章目标与前置

本章目标是讲清 LightRAG 查询前的双级关键词抽取链路：用户问句如何被拆成 high-level（主题概念级）与 low-level（具体实体/限定词级）两组关键词，两组关键词分别服务哪条检索路径，模型给出坏响应时解析层如何容错，关键词全空时走什么兜底。读完后应能逐字段说出真实侧关键词 prompt 的 JSON 契约、解析函数的分支顺序、缓存键的组成，并能对照 mini 的 `keywords.py` 理解两侧在抽取来源（真实 LLM 调用 vs 脚本响应加规则兜底）上的已实测差异。

前置知识是第一篇建立的索引模型：实体、关系、chunk 已经各自入库，实体库与关系库的向量记录都带可被关键词或查询文本命中的文本字段；第 9 章才展开关键词如何走进图谱检索，本章只负责把查询文本规整成两组清单。需要先建立一个口径：关键词抽取是检索的前置步骤，本身不做向量召回，也不访问图谱；它只产出两组字符串清单与来源标记，供后续路径选用。

从真实侧的执行位置看，关键词抽取入口在 `lightrag/operate.py` 的 `get_keywords_from_query`：调用方显式传入的 `hl_keywords`/`ll_keywords` 非空时逐项 strip 过滤空白后直接复用，跳过 LLM；否则进入 `extract_keywords_only`，先查关键词缓存，再用 KEYWORDS 角色 LLM 调模型，模板注入 query、examples 与 language。解析由 `_parse_keywords_payload` 承担，兼容 None、模型对象、字典、字符串四种输入形态。

从失败路径看，关键词链路有三类保护：一是模型返回被 markdown 围栏、think 标签包裹，或 JSON 残缺，解析层先去标签、剥围栏、`json.loads` 失败再交 `json_repair`；二是一次回复里出现多个 JSON 对象，由 `_select_keywords_object` 取首个含真实关键词的对象；三是两组清单最终全空，短查询（长度小于 50）把原始问句强制塞进 low-level，非 mix 或无 chunk 向量库时直接返回失败响应。工程上评估这一步是否可靠，看的是坏响应能不能被解析、空清单有没有兜底，而不是模型单次抽得准不准。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| high-level 关键词 | 主题、概念、用户意图层面的关键词，供 global 关系检索使用，JSON 键为 `high_level_keywords` | lightrag/prompt.py；lightrag/operate.py |
| low-level 关键词 | 具体实体、专名、术语、限定词层面的关键词，供 local 实体检索使用，JSON 键为 `low_level_keywords` | lightrag/prompt.py；lightrag/operate.py |
| 关键词缓存 | 以 prompt 哈希派生缓存键、cache_type 为 `keywords` 的 LLM 响应缓存，命中则不再调 KEYWORDS 角色模型 | lightrag/operate.py；mini_lightrag/kv.py |
| `_parse_keywords_payload` | 关键词响应解析函数：None/model_dump/dict/str 四分支，字符串先去 think 标签与围栏，失败再 json_repair | lightrag/operate.py |
| `_select_keywords_object` | 多对象回复选择器：从候选字典中取首个含真实关键词的对象，都为空则取第一个 | lightrag/operate.py |
| MAX_KEYWORDS_PER_LIST | API 侧每清单关键词条数上限，实测为 64；prompt 模板本身不规定条数 | lightrag/constants.py；lightrag/api/routers/query_routes.py |
| `fallback_keywords` | mini 规则兜底分词：英文实词按连续字母数字成词，中文按连续字成项，确定性排序后粗分两级 | mini_lightrag/keywords.py |
| KeywordResult | mini 双级关键词结果数据结构，含 `high_level`、`low_level`、`source`（llm 或 fallback）三字段 | mini_lightrag/keywords.py |

### 三、真实源码逐段讲解

真实侧关键词 prompt 模板把输出契约写死在系统提示里：JSON 对象只允许 `high_level_keywords` 与 `low_level_keywords` 两个字符串数组，关键词只能来自用户问句，简单、无意义的查询返回两个空数组；模板示例段中的 `<high_level_keyword>` 一类尖括号占位符明确要求不得被当作关键词抽取。

**`lightrag/prompt.py · 第 484–515 行`（真实源码）**

````python
PROMPTS["keywords_extraction"] = """---Role---
You are an expert keyword extractor, specializing in analyzing user queries for a Retrieval-Augmented Generation (RAG) system. Your purpose is to identify both high-level and low-level keywords in the user's query that will be used for effective document retrieval.

---Goal---
Given a user query, your task is to extract two distinct types of keywords:
1. **high_level_keywords**: for overarching concepts or themes, capturing user's core intent, the subject area, or the type of question being asked.
2. **low_level_keywords**: for specific entities or details, identifying the specific entities, proper nouns, technical jargon, product names, or concrete items.

---Instructions & Constraints---
1. **Output Format**: Your output MUST be a valid JSON object and nothing else. Do not include any explanatory text, markdown code fences (like ```json), comments, or any other text before or after the JSON.
2. **Exact JSON Shape**: The JSON object must contain exactly these two keys:
   - `"high_level_keywords"`: an array of strings
   - `"low_level_keywords"`: an array of strings
3. **JSON Boundary**: The first character of your response must be `{{` and the last character must be `}}`.
4. **Source of Truth**: All keywords must be explicitly derived only from the `User Query` in the `---Real Data---` section. Do not infer unsupported facts. Do not invent entities, products, organizations, dates, or technical terms that are not grounded in the query.
5. **Concise & Meaningful**: Keywords should be concise words or meaningful phrases. Prioritize multi-word phrases when they represent a single concept instead of splitting meaningful phrases into isolated words.
6. **Handle Edge Cases**: For queries that are too simple, vague, or nonsensical (e.g., "hello", "ok", "asdfghjkl"), return:
   `{{"high_level_keywords": [], "low_level_keywords": []}}`
7. **No Duplicates**: Do not repeat the same keyword within a list. Keep the lists short and high-signal.
8. **Language**: All extracted keywords MUST be in {language}. Proper nouns (e.g., personal names, place names, organization names) should be kept in their original language.
9. **Output Format Template Safety**: The `---Output Format Template---` section contains an output JSON template only. It is never source text. Do not extract, infer, or copy keywords from the template. Angle-bracket tokens such as `<high_level_keyword>` are placeholders; replace them only with keywords derived from the current `User Query` and never output the placeholders literally.

---Output Format Template---
The following content is an output JSON format template only. It is not source text and must never be used as keyword extraction content.

{examples}

---Real Data---
User Query: {query}

---Output---
Output:"""
````

逐段看模板约束：第一，输出必须是纯 JSON 对象，不允许围栏、注释或前后缀散文；第二，两个键名固定为下划线形式，不能写成驼峰；第三，关键词必须从 `User Query` 推导，不得发明问句里没有的实体、产品、机构或日期；第四，优先保留表达单一概念的多字词组，不要把有意义的词组拆成孤立单字；第五，查询过于简短、模糊或无意义时返回空数组。语言占位符 `{language}` 与示例占位符 `{examples}` 在调用时由上层注入，专名保留原语言。

解析层的容错顺序是本章最需要记住的机制。`_parse_keywords_payload` 先判 None，直接返回空；对象带 `model_dump` 方法则取字典视图；已是字典则原样使用；字符串形态先剥 think 标签、再剥 markdown 代码围栏，先严格 `json.loads`，抛 `JSONDecodeError` 再交 `json_repair`。

**`lightrag/operate.py · 第 6027–6093 行`（真实源码）**

```python
def _parse_keywords_payload(result: Any) -> tuple[bool, list[str], list[str]]:
    """Parse keyword extraction responses from heterogeneous provider outputs."""

    payload: Any

    if result is None:
        return False, [], []

    if hasattr(result, "model_dump") and callable(result.model_dump):
        payload = result.model_dump()
    elif isinstance(result, dict):
        payload = result
    elif isinstance(result, str):
        cleaned_result = remove_think_tags(result)
        unfenced_result = strip_markdown_code_fence(cleaned_result)
        if unfenced_result is not cleaned_result:
            logger.debug(
                "Stripped markdown code fence from keyword extraction response"
            )
            cleaned_result = unfenced_result
        try:
            payload = json.loads(cleaned_result)
        except json.JSONDecodeError as strict_error:
            try:
                payload = json_repair.loads(cleaned_result)
                logger.warning(
                    "Keyword extraction response required JSON repair: %s; response: %r",
                    strict_error,
                    cleaned_result[:500],
                )
                if isinstance(payload, list):
                    payload = _select_keywords_object(cleaned_result, payload)
                elif not isinstance(payload, dict):
                    # json_repair reads '#' as a comment to the end of the line,
                    # so a "Result #1: {...}" lead-in repairs to ''. Recover the
                    # first object instead; keep the scalar (and so the
                    # rejection below) when there is none.
                    payload = tolerant_load_json_dict(cleaned_result) or payload
            except Exception as repair_error:
                logger.error(
                    "JSON parsing error: %s; repair failed: %s; response: %r",
                    strict_error,
                    repair_error,
                    cleaned_result[:500],
                )
                return False, [], []
    else:
        logger.error(
            "Unsupported keyword extraction response type: %s",
            type(result).__name__,
        )
        return False, [], []

    if not isinstance(payload, dict):
        logger.error(
            "Keyword extraction payload is not a JSON object: %s",
            type(payload).__name__,
        )
        return False, [], []

    hl_keywords = _normalize_keyword_list(
        payload.get("high_level_keywords"), "high_level_keywords"
    )
    ll_keywords = _normalize_keyword_list(
        payload.get("low_level_keywords"), "low_level_keywords"
    )
    return True, hl_keywords, ll_keywords
```

字符串分支之外，`_normalize_keyword_list` 逐项校验类型：必须为字符串，非串报错并丢弃，空列表归一；字段名固定为下划线两个键。当修复结果是多个 JSON 对象时，`_select_keywords_object` 遍历候选字典，挑第一个 high-level 或 low-level 清单非空的对象；如果所有对象都空，退而取第一个对象，保证全空回复仍是合法的“无关键词”答案。顶层数组或根本没有对象时不把数组元素当成整体答案。

抽取入口还有缓存与兜底两条支线。`extract_keywords_only` 先按 mode、文本、language、模型身份算 args_hash 查 `hashing_kv` 关键词缓存；response_type、top_k、chunk_top_k、三个 token 预算、enable_rerank、user_prompt 等检索参数只作为 queryparam 元数据随缓存条目存储，源码注释明确其为 metadata only，不参与关键词缓存键的派生。解析出任一关键词且响应未截断才写缓存。两组清单皆空时，查询长度小于 50 则把原始问句强制写入 low-level；非 mix 模式或没有 chunk 向量库时，直接返回 `fail_response` 终止本轮检索。

入口跳过 LLM 的条件需要单列：调用方在查询请求里显式传入 `hl_keywords`/`ll_keywords` 时，`get_keywords_from_query` 逐项 strip 过滤空白，任一清单非空即直接复用，不再调 KEYWORDS 角色模型；只有两组都为空才进入 `extract_keywords_only`。这一通道让上层（如 API 请求或编排器）可以直接指定检索焦点，也便于在测试里固定关键词复现检索结果。模板示例段由 `keywords_extraction_examples` 提供，占位符正则 `<(?:high|low)_level_keyword(?:_\d+)?>` 按名而不是形状识别尖括号占位符，示例里的 `<high_level_keyword>`、`<low_level_keyword>` 不会被误抽成关键词。

JSON 模式策略上，`auto`/`json_object` 类型先带 `response_format={"type":"json_object"}` 请求结构化输出；provider 拒绝该字段时降级重试一次裸调用，再走解析。这一降级路径对应真实部署里部分模型不支持结构化输出参数的情况：第一次按 JSON 模式请求失败，第二次退回普通文本调用，容错顺序在调用层而不是解析层完成。关键词 LLM 与抽取 LLM、查询 LLM 分属不同角色，关键词调用走 KEYWORDS 角色路由；角色未单独配置时回落基础 LLM 设置，这一回落规则在第 16 章展开。

从缓存设计的角度看，关键词缓存与答案缓存是两条独立缓存线：关键词缓存命中只复用两级清单，答案缓存仍按查询参数与上下文独立判定。缓存写入要求“解析出任一关键词且响应未截断”，半截响应即使能读出几个词也不写缓存，避免把坏结果固化下来。args_hash 纳入模型身份，是为了换模型后旧缓存不被误用；检索参数只进条目元数据而不进关键词缓存键，因为关键词抽取本身不消费 top_k、预算、重排开关这些检索旋钮。把检索参数混入缓存哈希属于答案缓存线的口径（见第 12、15 章），不是关键词缓存。

mini 侧把这条链路压成 `extract_keywords` 一个函数：LLM 为空或脚本响应解析不出任何关键词时，整体退回 `fallback_keywords` 规则分词，`source` 标记为 `fallback`，保证查询链路离线可复现。

**`mini_lightrag/keywords.py · 第 77–103 行`（mini 内核）**

```python
def extract_keywords(query: str, llm: Optional[RoleLLM] = None) -> KeywordResult:
    """抽取双级关键词；LLM 为空 / 响应为空时走规则兜底。

    对应真实侧 ``operate`` 中的关键词抽取步骤：high-level 供 global 检索，
    low-level 供 local 实体检索。
    """
    if not query.strip():
        return KeywordResult(source="fallback")

    parsed: Dict[str, List[str]]
    if llm is None:
        parsed = _parse_lines("")
        source = "fallback"
    else:
        response = llm.complete(LLMRole.KEYWORDS, f"抽取两级关键词：{query}")
        parsed = _parse_lines(response)
        source = "llm" if parsed[HL_KEYWORDS] or parsed[LL_KEYWORDS] else "fallback"

    if source == "fallback":
        fallback = fallback_keywords(query)
        return fallback

    return KeywordResult(
        high_level=parsed[HL_KEYWORDS],
        low_level=parsed[LL_KEYWORDS],
        source=source,
    )
```

`fallback_keywords` 用正则把文本切成英文实词与中文连续字，high 清单取长度达标或中文双字以上的词，low 清单取全部去重词。需要如实标注的教学简化（对应内核记录 N-2）：mini 的中文正则 `[\u4e00-\u9fff]+` 会把连续中文整段切成一个词，代词追问难以子串命中实体名；真实侧关键词由 LLM 抽取，不存在这个规则分词缺陷。mini 也不做关键词缓存、不调 json_repair，解析容错能力只覆盖 `high-level:`/`low-level:` 前缀行的规整拆分。

**`mini_lightrag/keywords.py · 第 46–55 行`（mini 内核）**

```python
def fallback_keywords(query: str) -> KeywordResult:
    """规则兜底分词：英文实词 / 中文单字与词，确定性排序。

    对应真实侧关键词解析失败时的退化路径；mini 不做词性标注，按长度粗分两级。
    """
    words = [w for w in _WORD.findall(query.lower()) if w.strip()]
    high = sorted({w for w in words if len(w) >= 3 or re.match(r"[\u4e00-\u9fff]{2,}", w)})
    low = sorted(set(words))
    return KeywordResult(high_level=high, low_level=low, source="fallback")

```

两侧对照：真实侧关键词来自 KEYWORDS 角色 LLM 的网络调用，坏响应经标签剥离、围栏剥离、json_repair、多对象选择四级容错；mini 关键词来自脚本化 LLM 出队，脚本耗尽即走规则兜底。mini 的两级划分是按词长粗分，真实侧两级划分由模型按“主题概念 vs 具体实体”语义判断，二者语义边界不能等同。

mini 的解析器只识别 `high-level:` 与 `low-level:` 两类行前缀，分隔符兼容逗号与空白，词项用同一正则切成英文实词与中文连续字，结果去重排序；它没有 think 标签剥离、围栏剥离与 json_repair 分支，也不支持多对象选择。这意味着 mini 脚本必须按约定前缀直接给出清单，教学 demo 里的关键词响应都是脚本预置好的确定性文本。KeywordResult 的 `source` 字段是教学断言用的标记：`llm` 表示脚本 LLM 出队解析成功，`fallback` 表示规则兜底，测试与快照据此判断本轮走了哪条降级路径。

从工程取舍看，关键词抽取这一步在真实系统里承担“查询与索引文本对齐”的作用：索引侧实体名、关系关键词是抽取阶段产出的，查询侧关键词如果抽不到对应词，向量相似度再高也未必命中正确种子。两级划分把“领域主题”与“具体实体”分开，正是为了让 local 路径用实体词精确定位节点、global 路径用主题词铺开关系网。弱模型常把两类词混在同一清单里，这也是第 9 章跨清单兜底存在的原因：模型没按规范分级时，检索路径仍能在同一存储上用另一级清单顶替，而不是直接漏召。

### 四、动手验证

对应 demo：`demos/demo_08_dual_level_keywords.py`，快照：`outputs/expected/demo_08_dual_level_keywords.txt`。运行命令：

```
python demos/run_all.py --check --only demo_08_dual_level_keywords
```

快照 8.1 为脚本 LLM 响应解析：查询为“华南冷链专线使用什么车型与温控设备”，`source` 为 `llm`，high-level 为 `["冷链", "分拣线", "调度系统"]`，low-level 为 `["冷藏车厢", "华南冷链专线", "星舟物流"]`——high 清单是领域概念，low 清单是专线、车型与机构名，正好对应两级分工。8.2 为空脚本规则兜底：`source` 为 `fallback`，high-level 与 low-level 都得到整句“华南冷链专线使用什么车型与温控设备”，这正是 N-2 所述中文整段成词的教学简化现象，真实侧不会出现该表现。

8.3 为真实侧协议口径登记：`json_keys` 为 `["high_level_keywords", "low_level_keywords"]`，`per_list_limit` 为 64，容忍口径为“容忍 markdown 围栏 / think 标签 / json_repair 多对象回复，取首个含关键词的对象”。8.4 为检索分工口径：local/hybrid/mix 走 low-level 到种子实体再到一跳邻居与关系，global 走 high-level 到关系主题；清单为空时跨清单兜底，实体查询缺 low 用 high 顶替，关系查询缺 high 用 low 顶替。

可做不改快照的小实验：把脚本 LLM 的关键词响应改成带 ```` ```json ```` 围栏与 think 前缀的文本，观察 mini 前缀解析是否仍能拆出清单；再把响应清空，确认 `source` 落到 `fallback` 且两组清单来自规则分词。快照中的词组与来源标记是 mini 确定性结果，真实侧解析容错以 `lightrag/operate.py#L6027-L6093` 为准。

### 五、自测题与答案

1. 真实侧关键词 JSON 的两个键名是什么形式？API 侧每清单条数上限是多少？
答：键名为 `high_level_keywords` 与 `low_level_keywords`（下划线）；API 侧每清单上限 `MAX_KEYWORDS_PER_LIST = 64`，prompt 模板本身不规定条数；依据 `lightrag/constants.py#L706` 与 `lightrag/api/routers/query_routes.py#L114-L120`。

2. `_parse_keywords_payload` 对字符串响应的容错顺序是什么？
答：先 `remove_think_tags` 去 think 标签，再 `strip_markdown_code_fence` 剥围栏，先严格 `json.loads`，抛 JSONDecodeError 再交 json_repair；None/model_dump/dict/str 四种输入各有分支；依据 `lightrag/operate.py#L6027-L6093`。

3. 一次回复出现多个 JSON 对象时，选择规则是什么？
答：`_select_keywords_object` 遍历候选字典，取首个 high-level 或 low-level 清单非空的对象；都为空则取第一个对象；顶层数组或无对象时不把元素当成整体答案；依据 `lightrag/operate.py#L5999-L6024`。

4. 两组关键词全空时，真实侧的兜底条件与结果是什么？
答：查询长度小于 50 时把原始问句强制写入 low-level；非 mix 模式或无 chunk 向量库时返回 `fail_response` 终止本轮；local/hybrid/mix 缺 low、global 缺 high 分别记 warning；依据 `lightrag/operate.py#L5608-L5628`。

5. mini 的 `fallback_keywords` 在什么条件下启用？N-2 指的是什么简化？
答：LLM 为空或脚本响应解析不出任一关键词时整体退回规则分词，`source` 记为 `fallback`；N-2 指中文正则把连续中文整段切成一个词，代词追问难以子串命中实体名，属教学简化，真实侧由 LLM 抽取；依据 `mini_lightrag/keywords.py#L46-L55` 与 `mini_lightrag/keywords.py#L77-L103`。

## 第 9 章 图检索路径：关键词→实体/关系→图遍历

### 一、本章目标与前置

本章目标是讲清 LightRAG 图谱检索路径的完整走法：两级关键词如何分派到实体库与关系库，实体命中后如何扩展一跳邻居与邻接边，关系命中后如何回收端点实体，以及候选上限、相关 chunk 选取与文档范围过滤各自在哪里生效。读完后应能画出“关键词清单 → 向量候选 → 种子实体/关系 → 图扩展 → 相关 chunk”的链路图，并能对照 mini 的 `build_local_context`、`build_global_context` 理解两侧在遍历方式（真实侧图库后端加向量双路 vs mini 字典加词覆盖）上的已实测差异。

前置知识是第 8 章：查询已经规整为 high-level 与 low-level 两组清单；本章假定实体、关系、chunk 三类向量记录都已入库。需要先纠正一个常见误解：图谱检索不是拿关键词去图库的邻接表里做字符串匹配，而是先用关键词（或查询文本）向量在实体/关系向量库里召回候选，再回到图库做一跳扩展；向量召回负责“种子”，图结构负责“扩展”，两者分工不同。

从真实侧的执行位置看，检索分派在 `_resolve_kg_search_queries`：`entity_query` 只在 local/hybrid/mix 用 low-level 关键词，`relation_query` 只在 global/hybrid/mix 用 high-level 关键词；空串表示跳过该存储。实体路径由 `_get_node_data` 承担，关系路径由 `_get_edge_data` 承担，两条路径与 mix 的 chunk 召回并发起任务，按分支而非完成序合并。

从失败与兜底路径看，图谱检索有四类保护：一是清单为空时跨清单顶替，但模式不跨到自己不拥有的存储；二是关系候选有上限，按 `max(FLOOR, 4 × max_relation_tokens // 16)` 计算；三是关系缺 `weight` 默认记 1.0 并记 warning；四是文档范围过滤（doc_scope）下只保留所选文档提及的边与端点。工程上判断一条图谱检索是否有效，要看种子命中是否落在子图内、一跳扩展是否带回来源边，而不是只看实体召回条数。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 实体向量库 | 存实体名称、类型、描述与索引键的向量记录桶，local 路径的种子来源 | lightrag/kg；lightrag/operate.py |
| 关系向量库 | 存关系端点、关键词、描述与 weight 的向量记录桶，global 路径的种子来源 | lightrag/kg；lightrag/operate.py |
| 一跳邻居 | 种子实体在图库中直接相连的节点，由邻接边集合扩展得到，不做多跳遍历 | lightrag/operate.py；mini_lightrag/graph.py |
| 关系候选上限 | local 检索关系条数上限：`max(2000, 4 × max_relation_tokens // 16)`，可关闭 | lightrag/constants.py；lightrag/operate.py |
| 相关 chunk 选取法 | 实体/关系带回的原文片段选取策略，`VECTOR` 或 `WEIGHT` 二选一，默认 `VECTOR` | lightrag/constants.py；lightrag/operate.py |
| related_chunk_number | 单个实体/关系带回的相关 chunk 数，实测默认 5，配置为 0 表示关闭 | lightrag/constants.py；lightrag/lightrag.py |
| doc_scope 子图过滤 | 限定所选文档 chunk 后，在子图候选上重新打分并只保留子图内边与端点 | lightrag/query_doc_scope.py；lightrag/operate.py |
| build_local_context / build_global_context | mini local/global 上下文构造器：local 走种子实体加一跳邻居加触边关系，global 走高关键词命中的关系 | mini_lightrag/query.py |

### 三、真实源码逐段讲解

图谱检索的分派规则先在 `_resolve_kg_search_queries` 定型。实体查询只属于 local/hybrid/mix 三个模式，关系查询只属于 global/hybrid/mix；当某模式自己的清单为空，另一清单在同一存储上顶替，但模式不会落到自己不拥有的存储——local 没有 low-level 时仍是实体检索，不会变成 global。

**`lightrag/operate.py · 第 6438–6490 行`（真实源码）**

```python
def _kg_keyword_fallback(mode: str, ll_keywords: str, hl_keywords: str) -> str:
    """Name the keyword fallback a KG search applies; "" when it applies none.

    The name is part of the answer-cache key (see ``kg_query``), so renaming a
    value retires the cached answers of every request that took that fallback.
    """
    if not ll_keywords and hl_keywords and mode in ("local", "hybrid", "mix"):
        return "entities_by_high_level_keywords"
    if not hl_keywords and ll_keywords and mode == "global":
        return "relationships_by_low_level_keywords"
    return ""


def _resolve_kg_search_queries(
    mode: str, ll_keywords: str, hl_keywords: str
) -> tuple[str, str]:
    """Return ``(entity_query, relation_query)`` for a KG search; "" skips a store.

    ``local`` owns the entity store, ``global`` the relationship store,
    ``hybrid`` / ``mix`` both. Low-level keywords normally drive the entity
    search and high-level keywords the relationship search.

    When keyword extraction leaves a mode's own list empty, the other list
    stands in for it on the SAME store. Weaker models routinely put the named
    entities under ``high_level_keywords`` and return no low-level ones, which
    would otherwise leave the entity store unqueried. The fallbacks are:

    * low-level empty, ``local`` / ``hybrid`` / ``mix``: high-level keywords
      query the entity store.
    * high-level empty, ``global``: low-level keywords query the relationship
      store.

    A mode never falls through to the store it does not own: ``local`` with no
    low-level keywords stays an entity search, it does not become ``global``.
    """
    entity_query = ll_keywords if mode in ("local", "hybrid", "mix") else ""
    relation_query = hl_keywords if mode in ("global", "hybrid", "mix") else ""

    fallback = _kg_keyword_fallback(mode, ll_keywords, hl_keywords)
    if fallback == "entities_by_high_level_keywords":
        entity_query = hl_keywords
        logger.warning(
            "low_level_keywords is empty: querying entities with "
            "high_level_keywords instead (mode=%s)",
            mode,
        )
    elif fallback == "relationships_by_low_level_keywords":
        relation_query = ll_keywords
        logger.warning(
            "high_level_keywords is empty: querying relationships with "
            "low_level_keywords instead (mode=global)"
        )
    return entity_query, relation_query
```

兜底名 `entities_by_high_level_keywords` 与 `relationships_by_low_level_keywords` 还进入答案缓存键，改名会让所有走过该兜底路径的缓存答案失效。顶替发生时分别记 warning：low-level 空时用 high-level 查实体，high-level 空时用 low-level 查关系。这一设计的动机是弱模型常把实体名放进 high-level 而返回空 low-level，若无顶替，实体库会被整个跳过。

实体路径 `_get_node_data` 先用实体向量库按 `query_param.top_k` 召回种子实体；存在 doc_scope 时走 `rank_sub_graph_entities` 在子图内打分排序。日志打印 top_k 与实体库的余弦阈值。拿到种子实体载荷后，进入 `_find_most_related_edges_from_entities` 收集入边集合，在候选上限内按 `(rank, weight)` 降序取边；缺 `weight` 默认 1.0 并记 warning；doc_scope 下只保留所选文档提及的边。

**`lightrag/operate.py · 第 7749–7817 行`（真实源码）**

```python
async def _get_node_data(
    query: str,
    knowledge_graph_inst: BaseGraphStorage,
    entities_vdb: BaseVectorStorage,
    query_param: QueryParam,
    query_embedding=None,
    doc_scope: query_doc_scope.DocScope | None = None,
    text_chunks_db: BaseKVStorage | None = None,
):
    """Local retrieval. With ``doc_scope`` the entities are ranked among the
    sub-graph's only, and their relations keep only edges a chunk of the
    selected documents names (``text_chunks_db`` is then required)."""
    logger.info(
        f"Query nodes: {query} (top_k:{query_param.top_k}, cosine:{entities_vdb.cosine_better_than_threshold})"
    )

    if doc_scope is None:
        results = await entities_vdb.query(
            query, top_k=query_param.top_k, query_embedding=query_embedding
        )
    else:
        results = await query_doc_scope.rank_sub_graph_entities(
            entities_vdb,
            doc_scope.sub_graph,
            query,
            query_embedding,
            query_param.top_k,
        )

    if not len(results):
        return [], []

    # Extract all entity IDs from your results list
    node_ids = [r["entity_name"] for r in results]

    # Entity order follows vector similarity and neither prompts nor public
    # payloads expose entity degree, so only fetch node payloads here.
    nodes_dict = await knowledge_graph_inst.get_nodes_batch(node_ids)

    node_datas = [nodes_dict.get(nid) for nid in node_ids]

    if not all([n is not None for n in node_datas]):
        logger.warning("Some nodes are missing, maybe the storage is damaged")

    node_datas = [
        {
            **n,
            "entity_name": k["entity_name"],
            "created_at": k.get("created_at"),
        }
        for k, n in zip(results, node_datas)
        if n is not None
    ]

    use_relations = await _find_most_related_edges_from_entities(
        node_datas,
        query_param,
        knowledge_graph_inst,
        doc_scope=doc_scope,
        text_chunks_db=text_chunks_db,
    )

    logger.info(
        f"Local query: {len(node_datas)} entities, {len(use_relations)} relations"
    )

    # Entities are sorted by cosine similarity
    # Relations are sorted by rank + weight
    return node_datas, use_relations
```

关系路径 `_get_edge_data` 用关系向量库按关键词向量召回，保持向量相似度序，不再按 rank/weight 重排；doc_scope 下走 `rank_sub_graph_relations`。随后 `_find_most_related_entities_from_relationships` 只取命中边的两端点实体，doc_scope 下丢弃不在子图内的端点，也不回传节点度数。关系候选上限由 `_relation_candidate_limit` 计算：开启时为 `max(FLOOR=2000, MULTIPLIER=4 × max_relation_tokens // MIN_RECORD_TOKENS=16)`，关闭时返回 None 不限。

三条检索支线在调度层是并发关系：实体、关系、mix 的 chunk 召回分别起 `asyncio.create_task`，由 `wait_tasks_with_drain` 等待并按分支而不是完成序合并。合并顺序固定为实体结果、关系结果、chunk 结果，先返回的任务不会插队到另一支线的位置上，保证下游 round-robin 合并与去重拿到稳定顺序。待嵌入文本（查询原文、low-level 清单、high-level 清单）在召回前单批一次性向量化，避免实体、关系、chunk 三条支线重复算查询向量；`search_vector_chunks` 的判定条件是 `mode == "mix" and bool(chunks_vdb)`，即只有 mix 且 chunk 向量库存在时才挂 chunk 支线。

doc_scope 子图过滤是图谱检索的范围收口：调用方传入所选文档 chunk 后，实体与关系都先限定在这些 chunk 提及的子图内，再由 `rank_sub_graph_entities`、`rank_sub_graph_relations` 打分排序；`rank_scores` 在子图候选上按各自向量库阈值加 top_k 截取，阈值取实体库、关系库实例自己的 `cosine_better_than_threshold`。子图过滤下，关系只保留所选文档 chunk 提到的边，端点只保留子图内存在的节点，避免向量召回带出范围外的实体或关系污染上下文。

实体与关系命中后，各自再带回相关 chunk：实体 `source_id` 按 `GRAPH_FIELD_SEP` 拆 chunk id，同一 chunk 先出现的实体保留、后者去重；`kg_chunk_pick_method` 取 WEIGHT 或 VECTOR，`related_chunk_number` 从全局配置读取。VECTOR 策略配额为 `max(1, int(max_related_chunks × group_count / 2))`，`related_chunk_number=0` 是关闭开关，配额记 0。关系侧相关 chunk 收集结构与实体侧对称。

相关 chunk 的作用是把图谱节点/边还原回原文证据：实体与关系描述是抽取阶段压缩后的短句，生成答案时需要回到原始片段核对细节；WEIGHT 策略按关系权重挑选，VECTOR 策略按向量相似度挑选，两种策略对应“相信图上权重”还是“相信文本相似度”的不同取舍。`related_chunk_number` 控制单个种子最多带回几个片段，避免一个高命中实体把 chunk 预算占满；配额公式里 group_count 是当前组种子数量，组数越多单组分到的片段越少，整体 chunk 预算保持可控。去重键在实体侧按 chunk id，同一 chunk 被多个实体命中时只保留首次归属，避免同一片段在上下文里重复出现。

从工程取舍看，图谱检索与纯向量检索的差别在于“图结构带来的一跳扩展”：向量召回只能给出与查询文本相似的节点，一跳邻居与邻接边则把这个节点所在的局部关系网一并带出来。local 路径回答“这个实体和谁有关、怎么发生的”，global 路径回答“这个主题下有哪些关系主线”，两条路径的互补性正是 hybrid 合并的动机。候选上限、相关 chunk 配额、子图过滤这三组机制，分别控制关系规模、chunk 规模与文档范围，防止图谱遍历在大图上发散。

mini 侧的图遍历是教学镜像：字典图的 `neighbors(k=1)` 直接返回一跳节点，边表按 src/tgt 匹配；没有候选上限、没有 weight/rank 双因子排序，也没有 source_id 拆 chunk 与 WEIGHT/VECTOR 配额。测试里观察到的邻居与关系，都是字典遍历加词覆盖打分的确定性结果，不能据此推断真实图库后端（NetworkX、Neo4j、Memgraph）的遍历复杂度或排序行为。

mini 侧 local 构造器先按 low-level 关键词与实体名的子串覆盖打分，取种子实体，再扩展一跳邻居，再收集种子实体触边的关系，最后用种子实体名拼接 chunk 向量召回。

**`mini_lightrag/query.py · 第 98–143 行`（mini 内核）**

```python
def build_local_context(
    engine: Any, keywords: KeywordResult, param: QueryParam
) -> List[SourceEntry]:
    """local 模式：low-level 关键词 → 种子实体 → 一跳邻居 → 关系描述 + 相关片段。"""
    entries: List[SourceEntry] = []
    seed_entities: List[Any] = []

    for name, node in sorted(engine.graph.nodes.items()):
        score = _overlap(node.name, keywords.low_level)
        if score > 0:
            seed_entities.append((score, node))
    seed_entities.sort(key=lambda item: (-item[0], item[1].name))
    seed_entities = seed_entities[: param.top_k]

    seen_entity: set[str] = set()
    for score, node in seed_entities:
        if node.name not in seen_entity:
            entries.append(_entity_entry(node, score))
            seen_entity.add(node.name)

    neighbor_names: List[str] = []
    for _, node in seed_entities:
        neighbor_names.extend(engine.graph.neighbors(node.name, k=1))
    for neighbor in sorted(set(neighbor_names))[: param.top_k]:
        node = engine.graph.get_node(neighbor)
        if node is not None and neighbor not in seen_entity:
            entries.append(_entity_entry(node, 0.5))
            seen_entity.add(neighbor)

    seen_rel: set[str] = set()
    for _, node in seed_entities:
        for rel in engine.graph.edges.values():
            if rel.src == node.name or rel.tgt == node.name:
                if rel.src not in seen_rel and rel.tgt not in seen_rel:
                    entries.append(_relation_entry(rel, 1.0))
                    seen_rel.add(rel.src)
                    seen_rel.add(rel.tgt)

    chunk_hits = engine.vector.query(
        " ".join(n.name for _, n in seed_entities),
        top_k=param.top_k,
        kind="chunk",
        threshold=param.min_score,
    )
    entries.extend(_chunk_entry(h) for h in chunk_hits)
    return entries
```

mini global 构造器把关系的端点、关键词、描述拼成 haystack，按 high-level 关键词覆盖打分，取 top_k 关系条目。

**`mini_lightrag/query.py · 第 146–160 行`（mini 内核）**

```python
def build_global_context(
    engine: Any, keywords: KeywordResult, param: QueryParam
) -> List[SourceEntry]:
    """global 模式：high-level 关键词 → 关系主题 → 关系描述。"""
    entries: List[SourceEntry] = []
    scored: List[tuple[float, Any]] = []
    for rel in engine.graph.edges.values():
        haystack = " ".join([rel.src, rel.tgt, " ".join(rel.keywords), rel.description])
        score = _overlap(haystack, keywords.high_level)
        if score > 0:
            scored.append((float(score), rel))
    scored.sort(key=lambda item: (-item[0], item[1].src, item[1].tgt))
    for score, rel in scored[: param.top_k]:
        entries.append(_relation_entry(rel, score))
    return entries
```

需要如实标注的简化：mini 种子命中用名称/关键词子串覆盖，不接真实 embedding 模型；一跳邻居来自字典图的 `neighbors(k=1)`，无候选上限、无 weight 排序；相关 chunk 直接走向量库 top_k，不分 WEIGHT/VECTOR 配额策略；doc_scope 子图过滤在 mini 中省略。mini 关系条目按 `(score, src, tgt)` 确定性排序，与真实侧关系保持向量相似度序的口径一致，但分数量纲不可直接比较。

### 四、动手验证

对应 demo：`demos/demo_09_graph_retrieval.py`，快照：`outputs/expected/demo_09_graph_retrieval.txt`。运行命令：

```
python demos/run_all.py --check --only demo_09_graph_retrieval
```

快照 9.1 为检索入口关键词：查询“华南冷链专线用什么车厢与温控设备”，high-level 为 `["冷链", "分拣线", "调度系统"]`，low-level 为 `["冷藏车厢", "华南冷链专线", "星舟物流"]`。9.2 为 local 路径：种子实体 `["冷藏车厢", "华南冷链专线", "星舟物流"]`，一跳邻居 `["云岭生鲜", "南山分拨中心", "智能调度系统"]`，关系 `["华南冷链专线->冷藏车厢", "星舟物流->南山分拨中心"]`，chunk 命中 `chk-0001` 至 `chk-0004`；`context_kinds` 依次为六个 entity、两个 relation、四个 chunk，对应“实体种子 → 邻居实体 → 触边关系 → 相关片段”的扩展顺序。

9.3 为 global 路径：high-level 关键词命中七条关系，依次为信息部->智能调度系统、华南冷链专线->冷藏车厢、南山分拨中心->自动分拣线、星舟物流->华南冷链专线、星舟物流->智能调度系统、星舟科技->自动分拣线、智能调度系统->冷藏车厢，全部为 relation 来源。9.4 登记真实侧口径：实体/关系 `top_k=40`，chunk `top_k=20`，余弦阈值默认 0.2；仅 mix 模式在 hybrid 之上再追加 naive chunk 向量召回，local/global/hybrid 不含 chunk 向量。

对照 9.2 与 9.3 可以看出两条路径的差别：local 的实体清单由 low-level 命中得到，邻居是种子节点直接相连的一跳节点，关系是种子实体触边；global 的关系清单由 high-level 主题词命中，端点是命中边的两端回收实体。同一批关系在两条路径里的进入方式不同，local 从实体向外扩边，global 从边向内收点。快照里 local 带 chunk 而 global 不带 chunk，对应真实侧“相关 chunk 随实体/关系带回”的口径；global 七条关系均为 relation 来源，没有额外片段进入本轮上下文。

可做不改快照的小实验：把 local 种子实体清单人为清空，观察 mini 是否退回空上下文而非跳到关系库；对比 9.2 邻居实体与 9.3 关系端点，体会一跳扩展与端点回收两种图操作的差别。快照中的实体、关系、chunk 编号与种类标签是 mini 确定性结果，真实侧向量召回阈值与候选上限以 `lightrag/operate.py#L7749-L7817`、`lightrag/operate.py#L8111-L8180` 为准。

### 五、自测题与答案

1. `_resolve_kg_search_queries` 中实体查询与关系查询分别归属哪些模式？空串代表什么？
答：实体查询只在 local/hybrid/mix 用 low-level，关系查询只在 global/hybrid/mix 用 high-level；空串表示跳过对应存储；依据 `lightrag/operate.py#L6451-L6490`。

2. 清单为空时的跨清单兜底规则是什么？模式为什么不能跨到不拥有的存储？
答：low-level 空、local/hybrid/mix 用 high-level 查实体；high-level 空、global 用 low-level 查关系；local 缺 low 仍是实体检索，不变成 global，避免检索路径整体错位；依据 `lightrag/operate.py#L6438-L6490`。

3. 实体路径从种子实体到邻接边的排序规则是什么？关系缺 weight 如何处理？
答：入边集合在候选上限内按 `(rank, weight)` 降序；缺 `weight` 默认 1.0 并记 warning；doc_scope 下只保留所选文档提及的边；依据 `lightrag/operate.py#L7820-L7870`。

4. 关系候选上限如何计算？相关 chunk 的两种选取策略分别是什么？
答：上限 `max(FLOOR=2000, MULTIPLIER=4 × max_relation_tokens // MIN_RECORD_TOKENS=16)`，关闭时不限；chunk 选取为 `VECTOR` 或 `WEIGHT`，默认 `VECTOR`，`related_chunk_number` 默认 5、为 0 关闭；依据 `lightrag/constants.py#L73-L81` 与 `lightrag/operate.py#L7890-L7921`。

5. mini 的 `build_local_context` 与 `build_global_context` 各自的命中口径是什么？与真实侧的简化点是什么？
答：local 按 low-level 子串覆盖取种子实体、扩一跳邻居、收集触边关系并召回 chunk；global 把关系端点/关键词/描述拼成 haystack 按 high-level 覆盖打分；mini 用子串覆盖代替向量召回、字典图代替图库后端，无候选上限与 weight 排序；依据 `mini_lightrag/query.py#L98-L160`。

## 第 10 章 向量检索路径：chunk 语义召回

### 一、本章目标与前置

本章目标是讲清 chunk 向量召回路径：查询文本如何向量化、按什么 top_k 与阈值过滤、文档范围如何二次过滤，naive 模式与 KG 模式各自在什么条件下走这条路径，以及真实侧实体/关系/chunk 三类向量桶的阈值与条数旋钮如何分开配置。读完后应能区分“初始召回条数”“重排后保留条数”“chunk 可用 token 额”三个口径，并能对照 mini 的 `VectorStorage`、`HashEmbedding` 理解两侧在嵌入模型（真实 embedding 模型 vs 词哈希确定性向量）上的已实测差异。

前置知识是第 9 章：图谱路径的种子召回同样走向量库，但本章聚焦 chunk 文本片段的语义召回；naive 模式完全依赖这条路径，mix 模式在图谱上下文之外额外叠加这条路径。需要先建立口径：向量召回只负责按相似度排出候选 chunk，重排、去重、token 预算裁剪发生在后续上下文组装阶段，`_get_vector_context` 本身不做重排与截断。

从真实侧的执行位置看，chunk 召回在 `_get_vector_context`：初始条数取 `chunk_top_k`，缺省回落 `top_k`；阈值取 chunks_vdb 实例的 `cosine_better_than_threshold`；存在 doc_ids 时向量查询带文档范围，再由 `rows_in_selection` 二次过滤；零条命中记日志返回空列表。naive 路径在 `naive_query` 中读阈值、规整 doc_ids 后调同一函数，无 chunk 时记 `No relevant document chunks found` 返回 None。

从失败路径看，chunk 召回有三类需要区分的现象：一是相似度低于阈值被滤掉，二是文档范围过滤后候选为空，三是后续 token 预算把 chunk 全部裁掉。三者不是同一层的失败，诊断字段要分开看。工程上评估向量召回质量，先看阈值与 top_k 是否匹配语料规模，再看召回片段与问题的词项重合，不能把哈希向量的余弦分直接当成真实 embedding 相似度。

chunk 向量召回与图谱召回互补：图谱召回靠实体名、关系关键词对齐索引结构，chunk 召回靠文本整体相似度对齐原文措辞。问句里出现索引阶段没有抽出来的实体或口语化表达时，chunk 向量召回往往仍能命中相关片段；反过来，纯向量召回缺少实体之间的关系结构。naive 路径是只保留 chunk 召回的基线，mix 路径把 chunk 召回叠到图谱上下文之上，第 11 章的模式覆盖矩阵正是围绕这两条召回路径的组合展开。本章讲的阈值、条数、范围过滤都是 chunk 桶的口径，实体、关系桶的对应旋钮在第 9 章。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| chunk_top_k | chunk 向量初始召回与重排后保留条数，实测默认 20，缺省回落 top_k | lightrag/constants.py；lightrag/lightrag.py |
| top_k | 实体/关系向量召回条数，实测默认 40；naive 与 chunk 路径缺省时回落使用 | lightrag/constants.py；lightrag/base.py |
| cosine_better_than_threshold | 各向量库实例的余弦相似度阈值，env `COSINE_THRESHOLD`，默认 0.2，可按后端分别覆盖 | lightrag/lightrag.py；lightrag/operate.py |
| related_chunk_number | 单个实体/关系带回的相关 chunk 数，默认 5，见第 9 章 | lightrag/constants.py |
| naive_query | 纯 chunk 向量召回路径，无关键词抽取、图谱数组为空，上下文仅 chunk | lightrag/operate.py；mini_lightrag/query.py |
| `_vector_chunks` | 召回行归一化函数，把不同后端记录统一为 content、created_at、chunk_id/id 等形状 | lightrag/operate.py |
| HashEmbedding | mini 确定性词哈希嵌入器，64 维、L2 归一化，不表达真实语义 | mini_lightrag/embedding.py |
| VectorStorage | mini 内存向量存储：chunk/entity/relation 分桶，余弦降序、同分按 id 升序召回 | mini_lightrag/vectorstore.py |

### 三、真实源码逐段讲解

`_get_vector_context` 的入口签名把查询、chunk 向量库、查询参数、预计算向量与文档范围都作为入参；doc_scope 与预计算向量是为避免重复向量化与子图过滤预留的。函数注释明确：本阶段只做向量搜索，重排与截断留给后续统一处理。

**`lightrag/operate.py · 第 6363–6420 行`（真实源码）**

```python
async def _get_vector_context(
    query: str,
    chunks_vdb: BaseVectorStorage,
    query_param: QueryParam,
    query_embedding: list[float] = None,
    doc_ids: tuple[str, ...] | None = None,
) -> list[dict]:
    """
    Retrieve text chunks from the vector database without reranking or truncation.

    This function performs vector search to find relevant text chunks for a query.
    Reranking and truncation will be handled later in the unified processing.

    Args:
        query: The query string to search for
        chunks_vdb: Vector database containing document chunks
        query_param: Query parameters including chunk_top_k and ids
        query_embedding: Optional pre-computed query embedding to avoid redundant embedding calls
        doc_ids: Search only the chunks of these documents (normalized, see
            ``normalize_query_doc_ids``). Each returned row's ``full_doc_id``
            is checked again, and a row outside them is dropped and logged.

    Returns:
        List of text chunks with metadata
    """
    # No broad try/except here -- mirrors _get_node_data/_get_edge_data, whose
    # entities_vdb/relationships_vdb queries are also left to propagate. A
    # backend query failure is not "zero relevant chunks": swallowing it here
    # let a transient vector-store error surface as a confident "no results"
    # answer instead of a retrieval failure (and, in mix mode, silently
    # dropped the vector-search branch while KG results kept flowing).
    search_top_k = query_param.chunk_top_k or query_param.top_k
    cosine_threshold = chunks_vdb.cosine_better_than_threshold

    if doc_ids is None:
        results = await chunks_vdb.query(
            query, top_k=search_top_k, query_embedding=query_embedding
        )
    else:
        results = await chunks_vdb.query(
            query,
            top_k=search_top_k,
            query_embedding=query_embedding,
            doc_ids=doc_ids,
        )
        results = query_doc_scope.rows_in_selection(chunks_vdb, results, doc_ids)
    if not results:
        logger.info(
            f"Naive query: 0 chunks (chunk_top_k:{search_top_k} cosine:{cosine_threshold})"
        )
        return []

    valid_chunks = _vector_chunks(results)

    logger.info(
        f"Naive query: {len(valid_chunks)} chunks (chunk_top_k:{search_top_k} cosine:{cosine_threshold})"
    )
    return valid_chunks
```

召回条数与阈值口径在函数内定型：`search_top_k = chunk_top_k or top_k`，即 chunk 旋钮未配置时回落到实体/关系共用的 top_k；阈值直接读 chunks_vdb 实例的 `cosine_better_than_threshold`，不是全局硬编码常量。三个向量库（实体、关系、chunk）可以在各自 `vector_db_storage_cls_kwargs` 里分别覆盖阈值，因此同一轮检索里实体、关系、chunk 完全可能用不同阈值。doc_ids 非空时查询带上文档范围，命中行再经 `rows_in_selection` 二次过滤，防止向量库返回范围外记录。

召回行由 `_vector_chunks` 归一为统一形状：content、created_at、chunk_id/id 等字段对齐，方便后续合并去重与引用编号。naive 路径在 `naive_query` 里先读 `cosine_threshold`、规整查询 doc_ids，再调 `_get_vector_context`；没有命中 chunk 时记 `No relevant document chunks found` 返回 None，上层据此进入证据不足分支。

三个向量桶在检索里各司其职：实体桶存实体名称、类型与描述文本，关系桶存端点、关键词与描述文本，chunk 桶存原始片段文本。查询向量化后分别在对应桶里算余弦，种子归属由模式决定（见第 9、11 章）；本章只讲 chunk 桶。chunk 桶的特点是文本最长、词汇最散，因此它的 top_k 与阈值需要与实体、关系桶分开调：实体名短而集中，阈值可以偏高；chunk 文本长，阈值过高容易把表述相近但用词不同的片段滤掉。真实侧三个后端在 `vector_db_storage_cls_kwargs` 里各自带一份配置，部署时可以按桶分别调阈值。

需要区分两个“条数”口径：检索初始条数是向量库返回的候选数，由 chunk_top_k（缺省回落 top_k）控制；重排后保留条数是上下文组装阶段二次裁剪后的数量，由同一 chunk 旋钮与 chunk 可用 token 额共同约束。两层条数不是一回事：候选池大，重排才有挑选空间；最终进 prompt 的 chunk 条数受预算限制。`QueryParam` 注释里 chunk_top_k 同时承担这两个角色，小于 1 直接抛 `QueryTopKError`，不允许零条或负条进入检索。

文档范围过滤分两步：向量查询先带 doc_ids 条件，让后端只在所给文档范围内检索；命中行再经 `rows_in_selection` 二次过滤，兜住后端返回范围外记录的情况。规整 doc_ids 在 naive 路径由 `normalize_query_doc_ids` 完成，非法或越界文档 id 在进入向量库之前清洗掉。这一过滤与第 9 章 doc_scope 子图过滤配套：chunk 范围限定在所选文档，图谱子图再从这些 chunk 反推，两层过滤共同保证证据不越出调用方指定的材料。

默认常量集中在 `constants.py`：`DEFAULT_TOP_K=40`、`DEFAULT_CHUNK_TOP_K=20`、`DEFAULT_COSINE_THRESHOLD=0.2`，env 分别对应 `TOP_K`、`CHUNK_TOP_K`、`COSINE_THRESHOLD`。`base.py` 的 QueryParam 注释说明：top_k 在 local 指实体、在 global 指关系；chunk_top_k 既是检索初始条数也是重排后保留条数；小于 1 抛 `QueryTopKError`。需要强调，真实侧 chunk 有独立于实体/关系的条数预算，这与 mini 单一 top_k 截断不同（对应内核记录 N-1）。

向量后端在真实侧是可替换的存储层：默认单机后端为 NanoVectorDBStorage，生产可换 PGVector、Milvus、Qdrant、OpenSearch、faiss 等实现；无论哪种后端，对外都是同一套 `query` 接口：输入查询向量与 top_k、阈值，返回带分数的记录列表。后端实现负责索引结构与相似度计算，检索编排层只消费排序后的候选。阈值与 top_k 属于查询参数而非后端能力，同一后端在不同请求里可以用不同 top_k。chunk 桶与实体、关系桶在写入时就按类别分桶，召回时不跨桶混排，这也是三类来源计数能在结果元数据里分开统计的前提。

mini 侧向量存储按 chunk/entity/relation 三桶隔离，`query` 收集候选后按分数降序、同分按 id 升序，截到 top_k；阈值默认 0.0，低于该值不召回。

**`mini_lightrag/vectorstore.py · 第 56–86 行`（mini 内核）**

```python
    def query(
        self,
        text: str,
        top_k: int = 5,
        kind: Optional[str] = None,
        threshold: float = DEFAULT_THRESHOLD,
    ) -> List[Dict[str, Any]]:
        """余弦召回；返回 ``{id, text, score, kind, payload}`` 列表（确定性排序）。"""
        if top_k <= 0:
            return []
        query_vec = self.embedding.embed(text)
        buckets = [kind] if kind else VECTOR_KINDS
        # 收集候选并按分数降序、同分按 id 升序排序。
        candidates: List[Dict[str, Any]] = []
        for bucket in buckets:
            if bucket not in self._buckets:
                continue
            for record_id, record in self._buckets[bucket].items():
                score = cosine(query_vec, record["vector"])
                if score >= threshold:
                    candidates.append(
                        {
                            "id": record_id,
                            "text": record["text"],
                            "score": score,
                            "kind": bucket,
                            "payload": record["payload"],
                        }
                    )
        candidates.sort(key=lambda item: (-item["score"], item["id"]))
        return candidates[:top_k]
```

嵌入器 `HashEmbedding` 用词项 n-gram 的 SHA-256 分桶得到 64 维向量并做 L2 归一化，同文本两次嵌入完全一致；`cosine` 四舍五入到六位小数，长度不一致或全零向量返回 0。需要如实标注的简化：mini 向量不表达真实语义，跨文本余弦分数量纲与真实 embedding 不可比较；mini 阈值只有单一 `min_score`，不分实体/关系/chunk 三桶配置；doc_scope 范围过滤与向量库后端分层在 mini 中省略。

mini 的桶隔离与召回顺序对应真实侧的三桶向量存储：`KIND_CHUNK`、`KIND_ENTITY`、`KIND_RELATION` 三个常量分桶，`upsert` 同 id 覆盖，`delete` 跨桶清理，`delete_by_doc` 只清 chunk 桶里属于指定文档的记录。召回时先按指定桶收集候选，余弦低于阈值不入列，再按分数降序、id 升序排好截 top_k；同分按 id 升序是 mini 确定性约定，避免集合迭代顺序影响快照。`count` 与 `stats` 提供各类别计数快照，供 demo 基线统计与测试断言使用。

从工程角度理解 chunk 向量召回的定位：它是 naive 模式的唯一证据来源，也是 mix 模式在图谱证据之外补充原文片段的支线。纯图谱回答的局限是节点/边描述压缩自抽取阶段，缺少原文措辞；纯向量回答的局限是缺少实体之间的关系结构。第 11 章的 mix 模式正是把两者叠在一起，而 chunk 召回在其中承担“把图谱结论落回原文证据”的角色。阈值调优要结合语料：默认 0.2 是通用起点，短文本密集语料可适度抬高，长片段、多同义表达的语料宜调低并依靠后续重排与预算裁剪收口。

快照里的阈值递减现象（0.0 命中 4 条、0.3 命中 3 条、0.5 命中 1 条、0.7 命中 0 条）说明候选分数是依次递减的，阈值每抬一档就滤掉尾部低分片段；这一规律在真实侧同样成立，但分数高低本身不可与 mini 哈希向量的余弦直接对照。真实侧阈值来自各 vdb 实例配置，默认 0.2，且可按后端分别覆盖；mini 默认 0.0，对应“不做相似度过滤，只靠 top_k 截断”的教学口径。

### 四、动手验证

对应 demo：`demos/demo_10_vector_retrieval.py`，快照：`outputs/expected/demo_10_vector_retrieval.txt`。运行命令：

```
python demos/run_all.py --check --only demo_10_vector_retrieval
```

快照 10.1 为 HashEmbedding 确定性与自相似度：维度 64、向量长度 64、同文本可复现 `true`，自相似度 `1.0`，两段不同文本交叉余弦 `0.266667`，空向量余弦 `0.0`。10.2 为 chunk 召回 top3（min_score=0.0）：查询“冷链专线 冷藏车厢 温控范围”，首条 `chk-0002`（doc-b，0.653197），次条 `chk-0004`（doc-d，0.417668），第三条 `chk-0003`（doc-c，0.346175）。

10.3 为阈值调高后的命中数变化（top_k=10）：min_score=0.0 命中 4 条，分数 `[0.653197, 0.417668, 0.346175, 0.267857]`；0.3 命中 3 条；0.5 命中 1 条；0.7 命中 0 条。10.4 为真实侧对照（只读锚点，未运行真实模型）：real_chunk_top_k 20、real_entity_relation_top_k 40、real_cosine_threshold_default 0.2；note 登记 mini 阈值默认 0.0，真实侧阈值由各 vdb 实例 `cosine_better_than_threshold` 读取。

10.2 与 10.3 对照可以看出召回的两个独立旋钮：top_k 限制保留条数上限，min_score 限制入列的最低相似度。分数最高的 `chk-0002` 在任何阈值下都最先保留；尾部 `0.267857` 这条只在低阈值出现。真实侧 chunk 与实体/关系各用各的 top_k 预算（chunk 20、其余 40），mini 当前用单一 top_k 统一截断；这一差异在第 11 章 mix 模式计数里体现为 chunk 命中与图谱命中分别统计。读快照时先看分数排序，再看阈值过滤结果，最后才是截断条数，避免把过滤掉的条目误记成 top_k 截断。

可做不改快照的小实验：把 min_score 从 0.0 逐步抬到 0.5，观察命中条数是否与 10.3 的递减顺序一致；检查同 id 重复写入时向量记录是否被覆盖。快照分数是 mini 哈希向量的确定性结果，真实侧召回条数与阈值以 `lightrag/operate.py#L6363-L6420` 与 `lightrag/constants.py#L67-L71` 为准。

### 五、自测题与答案

1. 真实侧 chunk 初始召回条数取哪个旋钮？缺省时回落到什么？
答：`search_top_k = chunk_top_k or top_k`；chunk_top_k 缺省回落 top_k；实测 `DEFAULT_CHUNK_TOP_K=20`、`DEFAULT_TOP_K=40`；依据 `lightrag/operate.py#L6363-L6420` 与 `lightrag/constants.py#L67-L68`。

2. chunk 召回阈值从哪里读取？三个向量库能否分别配置？
答：阈值取 chunks_vdb 实例的 `cosine_better_than_threshold`，env `COSINE_THRESHOLD` 默认 0.2；实体/关系/chunk 三库可在各自 storage kwargs 中分别覆盖，不是全局单一硬编码；依据 `lightrag/lightrag.py#L1498-L1500` 与 `lightrag/operate.py#L6395`。

3. naive 路径在什么条件下返回 None？诊断文案是什么？
答：规整 doc_ids 后调用 `_get_vector_context` 无 chunk 命中时，记 `No relevant document chunks found` 返回 None；依据 `lightrag/operate.py#L8566-L8583`。

4. QueryParam 注释里 top_k 与 chunk_top_k 各自的口径是什么？小于 1 如何处理？
答：top_k 在 local 指实体、在 global 指关系；chunk_top_k 为检索初始条数与重排后保留条数；小于 1 抛 `QueryTopKError`；依据 `lightrag/base.py#L121-L128`。

5. mini `VectorStorage.query` 的排序与阈值口径是什么？与真实侧的简化点是什么？
答：候选按余弦降序、同分按 id 升序，阈值默认 0.0，分桶隔离 chunk/entity/relation；mini 用哈希向量代替真实 embedding 模型，阈值单一不分三桶，无 doc_scope 二次过滤；依据 `mini_lightrag/vectorstore.py#L56-L86`。

## 第 11 章 五种查询模式：naive/local/global/hybrid/mix 的覆盖与成本

### 一、本章目标与前置

本章目标是把第 9、10 章两条检索路径放进查询模式分派框架里，讲清 naive、local、global、hybrid、mix 五种模式各自覆盖哪些证据来源、成本差别在哪里，以及真实侧第六个字面量 `bypass` 的语义与 mini 的边界。读完后应能按“实体/关系/chunk 三类来源”画出五种模式的覆盖矩阵，说出分派函数把每个模式路由到哪条检索路径，并能对照 mini 的 `QueryMode` 与 `run_query` 理解两侧在模式字面量、chunk 预算上的已实测差异。

前置知识是第 8–10 章：关键词清单、实体/关系/ chunk 向量召回都已讲完；本章不再重复单条召回机制，只回答“哪些模式用哪些召回结果”。需要先建立口径：模式是检索编排层的分派开关，不是独立召回算法；同一套实体库、关系库、chunk 库被不同模式组合取用。

从真实侧的执行位置看，`QueryParam.mode` 字面量为 `local/global/hybrid/naive/mix/bypass`，默认 `mix`；`aquery_data` 与 `aquery` 分派时，local/global/hybrid/mix 走 `kg_query`，naive 走 `naive_query`，bypass 构造空数据结构直接调 query 角色 LLM。检索前先做空查询校验，非 bypass 再做 RAG 最小校验与 top_k 校验。

从成本与覆盖看，五种模式的证据范围逐级扩大：naive 只拿 chunk；local 混合实体、关系、chunk；global 只拿关系；hybrid 合并 local 与 global；mix 在 hybrid 之上再追加 naive chunk 召回。真实侧只有 mix 挂 chunk 向量召回分支，local/global/hybrid 检索结果不含向量 chunk；naive 完全不抽关键词，图谱数组与 metadata 关键词两清单均为空。

理解这一章的主线是：模式差异全部归结为“用哪一级关键词、查哪几个存储、拼不拼 chunk 召回”。naive 是传统向量 RAG 的基线路径，保留它作为对照与兜底；local 与 global 是 LightRAG 图谱检索的两条主路径，分别回答局部实体关系与全局主题关系；hybrid 把两条图谱路径合流，mix 再把原文 chunk 叠到图谱上下文之上。默认值取 mix，意味着开箱即用走的是图谱加向量的最完整路径；在存储规模小、预算紧的场景，可以显式切到 local 或 global 控制上下文长度。

模式选择还影响答案的可解释性：naive 答案回溯到 chunk，local 答案回溯到实体与局部边，global 答案回溯到关系主线；第 12 章的预算裁剪与第 13 章的引用编号都建立在这些来源标签之上。mini 侧五种模式与真实侧一一对应，但省略 bypass；讲 mini 行为时必须标注它是教学镜像，不能把 mini 的覆盖计数当成真实系统在对应语料上的召回表现。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| naive 模式 | 仅 chunk 向量召回，不抽关键词、实体/关系数组为空 | lightrag/operate.py；mini_lightrag/query.py |
| local 模式 | low-level 关键词 → 种子实体 → 一跳邻居 → 实体/关系描述 + 相关 chunk | lightrag/operate.py；mini_lightrag/query.py |
| global 模式 | high-level 关键词 → 关系主题 → 关系描述与端点实体 | lightrag/operate.py；mini_lightrag/query.py |
| hybrid 模式 | local 与 global 两路结果合并的图谱检索模式 | lightrag/operate.py；mini_lightrag/query.py |
| mix 模式 | hybrid 图谱上下文再叠加 naive chunk 向量召回，真实侧默认模式 | lightrag/base.py；mini_lightrag/query.py |
| bypass 旁路 | 不走检索、空数据结构直接调 query 角色 LLM 的第六字面量，mini 未实现 | lightrag/lightrag.py；lightrag/base.py |
| kg_query / naive_query | 真实侧两条检索入口：KG 四模式走前者，naive 走后者 | lightrag/operate.py |
| QueryMode | mini 查询模式枚举，仅 naive/local/global/hybrid/mix 五成员 | mini_lightrag/query.py |

### 三、真实源码逐段讲解

模式字面量与默认值定义在 `QueryParam`：六个字符串取值中，`mix` 是默认模式，docstring 逐模式说明上下文来源；`bypass` 不属于五种检索模式，而是检索旁路。

**`lightrag/base.py · 第 96–106 行`（真实源码）**

```python
class QueryParam:
    """Configuration parameters for query execution in LightRAG."""

    mode: Literal["local", "global", "hybrid", "naive", "mix", "bypass"] = "mix"
    """Specifies the retrieval mode:
    - "local": Focuses on context-dependent information.
    - "global": Utilizes global knowledge.
    - "hybrid": Combines local and global retrieval methods.
    - "naive": Performs a basic search without advanced techniques.
    - "mix": Integrates knowledge graph and vector retrieval.
    """
```

分派函数按模式前缀把请求送进对应检索入口：KG 四模式（local/global/hybrid/mix）统一走 `kg_query`，naive 走 `naive_query`；内部构造 `data_param` 时置 `only_need_context=True`、`stream=False`，先只拿检索上下文，生成阶段再另行走 LLM。

**`lightrag/lightrag.py · 第 7015–7042 行`（真实源码）**

```python
        if data_param.mode in ["local", "global", "hybrid", "mix"]:
            logger.debug(f"[aquery_data] Using kg_query for mode: {data_param.mode}")
            query_result = await kg_query(
                query,
                self.chunk_entity_relation_graph,
                self.entities_vdb,
                self.relationships_vdb,
                self.text_chunks,
                data_param,  # Use data_param with only_need_context=True
                global_config,
                hashing_kv=self.llm_response_cache,
                system_prompt=None,
                diagnostics=diagnostics,
                chunks_vdb=self.chunks_vdb,
                chunk_kg_refs=self.chunk_kg_refs,
            )
        elif data_param.mode == "naive":
            logger.debug(f"[aquery_data] Using naive_query for mode: {data_param.mode}")
            query_result = await naive_query(
                query,
                self.chunks_vdb,
                data_param,  # Use data_param with only_need_context=True
                global_config,
                hashing_kv=self.llm_response_cache,
                system_prompt=None,
                diagnostics=diagnostics,
                text_chunks_db=self.text_chunks,
            )
```

bypass 分支不做 RAG 检索：直接用 query 角色 LLM，带 `history_messages`、`enable_cot=True` 与流开关，无检索数据；同时 `reject_reasoning_only_answer` 拒绝纯推理迹回答。校验顺序上，检索前先 `validate_query_not_empty`，非 bypass 再 `validate_rag_query` 与 `validate_query_top_k`，bypass 跳过 RAG 最小校验。

校验分层对应三种不同的失败类型：空查询是输入非法，任何模式都不能开始；RAG 最小校验检查检索必备条件是否齐备；top_k 校验保证条数参数合法。bypass 作为旁路不需要检索条件，因此只做空查询校验，不做 RAG 校验。API 层 `QueryRequest.mode` 与内部 `QueryParam.mode` 同字面量、默认 `mix`，其余 QueryParam 字段均为 Optional，缺省回落库内默认值；调用方只需要覆盖想调整的旋钮，其余由默认常量兜底。`doc_ids` 在所有检索模式下都支持，bypass 拒绝；naive 用它过滤 chunk 向量库，图谱模式从所选文档 chunk 反推子图，与第 9、10 章的范围过滤一致。

模式与存储的归属必须按第 9 章口径记牢：local 只查实体库，global 只查关系库，hybrid/mix 两库都查；chunk 向量召回分支仅在 `mode == "mix"` 且存在 chunk 向量库时挂载。naive 输出固定无实体、无关系，metadata 中 keywords 两清单为空，与 KG 模式元数据形状区分。这一形状区分是上层判断“本轮有没有用到图谱”的依据：返回结果里实体、关系数组为空且 keywords 为空，即可判定走的是 naive 路径，而不是图谱检索漏召。

模式与存储的归属必须按第 9 章口径记牢：local 只查实体库，global 只查关系库，hybrid/mix 两库都查；chunk 向量召回分支仅在 `mode == "mix"` 且存在 chunk 向量库时挂载。naive 输出固定无实体、无关系，metadata 中 keywords 两清单为空，与 KG 模式元数据形状区分。

真实侧 chunk 有独立的 `chunk_top_k` 预算：图谱上下文与 chunk 上下文在条数与 token 上分别受限，不会让 chunk 召回挤掉实体/关系候选。这一点与 mini 的差别需要特别说明：mini `assemble_context` 去重后按单一 top_k 截断，mix 额外拼接的 naive chunk 条目分数低于实体/关系时会被裁掉，这就是 demo_11 中 mix 出现 `chunks_hit=0` 的直接原因（对应内核记录 N-1）；真实侧 chunk 由独立 `chunk_top_k=20` 预算保护。

从成本与覆盖的取舍看，五种模式的检索代价逐级不同：naive 只做一次 chunk 向量召回，最便宜，但没有图谱结构；global 只召回关系，回答“主题下有哪些关系主线”，实体细节需要靠关系端点；local 召回实体加一跳邻居加关系再加片段，覆盖局部但范围有限；hybrid 合并两条图谱路径，实体与关系都更全；mix 再叠加 chunk 召回，上下文最完整，token 与检索代价也最高。实际选择时，追问具体实体归属用 local，追问主题与流程用 global，需要局部加全局对照用 hybrid，需要图谱加原文双重证据用 mix；naive 适合作为图谱不可用时的兜底路径。

demo_11 的计数正好印证覆盖矩阵：naive 4 条 chunk，local 10 条三类混合，global 7 条纯关系，hybrid 10 条实体加关系，mix 10 条实体加关系。token_estimate 随上下文条目数与文本长度变化：local 380、hybrid 286、mix 286、global 222、naive 278；llm_calls 每模式 1 次，response_tokens 固定 39，说明成本差异主要来自检索与上下文拼装，而不是生成调用次数。这些计数是 mini 脚本语料下的确定性结果，真实系统里 token 成本还受 embedding、重排、上下文长度影响，不能按本快照比例直接外推。

mini 侧模式枚举只有五成员，`run_query` 先校验模式名，未知模式抛 `QueryError`；随后抽关键词，按模式分派到五个构造器，统一交 `assemble_context` 组装，空上下文走拒答分支。mini 不提供 bypass 旁路：没有“跳过检索直接答”的入口，无证据时一律进入证据不足拒答。这一边界在测试上体现为 QueryMode 枚举成员数固定为五，不接受 bypass 字符串；真实侧六字面量的差别属于产品级能力，不是检索算法差异。

两侧对照补充：真实侧 KG 四模式共享 `kg_query` 入口，naive 独立 `naive_query`，bypass 直连 LLM；mini 对应五个构造器加统一组装函数。真实侧分派发生在 `aquery_data` 与 `aquery` 两层：前者只拿检索上下文，后者带生成；mini 的 `run_query` 把检索、组装、生成一次完成。真实侧 `data_param` 内部置 `only_need_context=True`、`stream=False`，是检索与生成分离的工程做法，便于单独调试上下文质量。

mini 侧模式枚举只有五成员，分派在 `run_query` 内按字符串匹配：naive 走 `build_naive_context`，local/global/hybrid/mix 分别走对应构造器，最后统一交 `assemble_context`。

**`mini_lightrag/query.py · 第 44–51 行`（mini 内核）**

```python
class QueryMode(str, Enum):
    """查询模式枚举，对应真实侧 ``QueryParam.mode``。"""

    NAIVE = "naive"
    LOCAL = "local"
    GLOBAL = "global"
    HYBRID = "hybrid"
    MIX = "mix"
```

**`mini_lightrag/query.py · 第 231–256 行`（mini 内核）**

```python
def run_query(engine: Any, query: str, param: Optional[QueryParam] = None) -> QueryResult:
    """按模式检索并生成答案（mini 生成走 QUERY 角色脚本 LLM）。

    对应真实侧 ``aquery`` / ``query`` 主链路：关键词抽取 → 模式检索 → 上下文组装
    → prompt 渲染 → 生成；证据不足时置 ``insufficient`` 并返回拒答文案。
    """
    param = param or QueryParam()
    mode = param.mode.lower()
    if mode not in _mode_names():
        raise QueryError(f"unknown query mode: {mode}")

    keywords = extract_keywords(query, getattr(engine, "llm", None))

    if mode == QueryMode.NAIVE.value:
        # 纯向量路径。
        contexts = build_naive_context(engine, query, param)
    elif mode == QueryMode.LOCAL.value:
        contexts = build_local_context(engine, keywords, param)
    elif mode == QueryMode.GLOBAL.value:
        contexts = build_global_context(engine, keywords, param)
    elif mode == QueryMode.HYBRID.value:
        contexts = build_hybrid_context(engine, keywords, param)
    else:
        contexts = build_mix_context(engine, query, keywords, param)

    context = assemble_context(contexts, param.max_total_tokens, top_k=param.top_k)
```

两侧对照：真实侧六字面量含 bypass，mini 五模式不含 bypass；真实侧 KG 四模式共享 `kg_query` 入口、naive 独立 `naive_query`，mini 对应五个构造器加统一组装；真实侧 chunk 预算独立，mini 单一 top_k 截断。mini 不做检索前校验分层，未知模式抛 `QueryError`；bypass 式“无证据直接作答”在 mini 中由空上下文拒答分支承担，不提供绕过检索的旁路。

模式元数据在结果结构里是判断检索路径的直接依据：真实侧 naive 的 raw_data 由空实体、空关系加 chunk 构造，metadata.keywords 两清单为空；KG 模式的元数据带抽出的 high/low 清单。mini 结果的 kinds 与 sources 前缀承担同样的判断作用。上层做评测或排障时，先看元数据确认本轮走了哪条路径，再看各来源命中数，避免把漏召误判成模式选错。第 23 章的五模式对比评测正是基于这些元数字统计各模式的覆盖与成本。

### 四、动手验证

对应 demo：`demos/demo_11_query_modes.py`，快照：`outputs/expected/demo_11_query_modes.txt`。运行命令：

```
python demos/run_all.py --check --only demo_11_query_modes
```

快照 11.1 为导入基线：`{"chunks": 4, "documents": 4, "entities": 13, "errors": 0, "relations": 11}`。11.2 为五模式对照（top_k=10，max_total_tokens=1200）：naive 命中 4 个 chunk，`kinds` 仅 `chunk`，token_estimate 278；local 命中 5 实体、2 关系、3 chunk，共 10 条，token_estimate 380；global 命中 7 关系，无实体无 chunk，token_estimate 222；hybrid 命中 3 实体、7 关系，chunks_hit 0，token_estimate 286；mix 命中 3 实体、7 关系，`chunks_hit=0`，token_estimate 286。

11.2 各模式的 `sources` 前缀与 kinds 计数一一对应：naive 四个条目全是 `chunk:chk-000x`；local 条目含 `entity:`、`relation:`、`chunk:` 三类前缀；global 条目全是 `relation:`；hybrid 与 mix 是 `entity:` 加 `relation:`。`prompt_tokens` 随上下文长短变化（naive 334、local 463、global 282、hybrid 639、mix 943），`response_tokens` 固定 39、`llm_calls` 固定 1；这说明本轮成本差异来自上下文拼装，生成调用次数在五种模式下相同。读快照时要区分 token_estimate（上下文估算）与 prompt_tokens（进 prompt 的估算），两者口径不同，不能互相替代。

11.3 为覆盖结论：naive 仅 chunk 共 4 条；global 仅 relation 共 7 条；local 混合 entity/relation/chunk 共 10 条；hybrid = local + global；mix = hybrid + naive chunk 召回（受 top_k 与预算裁剪）。mix 的 `chunks_hit=0` 原因是 mini `assemble_context` 按分数降序后单一 top_k 截断，拼接进来的 naive chunk 分数低于实体/关系被裁掉；真实侧 chunk 有独立 `chunk_top_k=20` 预算，不受同一 top_k 挤压。note 同时登记：真实侧 bypass 为不走检索的旁路模式，mini 五种模式不含 bypass。

从成本对照看，五种模式 `llm_calls` 都为 1、`response_tokens` 都为 39，生成侧没有差别，差距全部在上下文拼装：naive 只带原文片段，local 同时带实体、关系与片段，global 只带关系端点描述，hybrid 合并 local 与 global 的图谱证据，mix 在 hybrid 之上再尝试召回 chunk。`token_estimate` 反映上下文条目估算，`prompt_tokens` 反映进入 prompt 的估算，二者口径不同。选型时覆盖范围与上下文成本要一起权衡：需要落地到原文措辞的问题走带 chunk 的 local/mix，只问主题概括的问题用 global 更省，naive 等价于普通向量 RAG，不依赖图谱质量。

可做不改快照的小实验：把 `max_total_tokens` 放大，观察 mix 是否仍因 top_k 截断丢掉 chunk；把模式切到 naive，确认 sources 中只出现 `chunk:` 前缀条目。快照计数与 token 估算为 mini 确定性结果，真实侧模式分派以 `lightrag/lightrag.py#L7015-L7042` 为准。

### 五、自测题与答案

1. 真实侧 `QueryParam.mode` 有哪些字面量？默认值是什么？
答：`local/global/hybrid/naive/mix/bypass`，默认 `"mix"`；bypass 是不走检索的旁路，不是第六种检索模式；依据 `lightrag/base.py#L96-L106`。

2. 分派函数把各模式路由到哪些检索入口？
答：local/global/hybrid/mix 走 `kg_query`，naive 走 `naive_query`，bypass 构造空数据直接调 query 角色 LLM；依据 `lightrag/lightrag.py#L7015-L7042` 与 `lightrag/lightrag.py#L7174-L7190`。

3. 五种模式的证据覆盖分别是什么？哪种模式挂载 chunk 向量召回分支？
答：naive 只 chunk；local 混合 entity/relation/chunk；global 只 relation；hybrid 合并 local 与 global；mix 在 hybrid 之上再追加 naive chunk 召回；仅 mix 挂 chunk 召回分支；依据 `lightrag/operate.py#L6534` 与 `lightrag/operate.py#L6473-L6474`。

4. naive 模式的元数据有什么固定形状？为什么？
答：实体、关系数组为空，metadata.keywords 两清单为空；naive 完全不抽关键词、不走图谱；依据 `lightrag/operate.py#L8688-L8703`。

5. demo_11 中 mix 的 `chunks_hit=0` 是什么原因？真实侧口径有何不同？
答：mini `assemble_context` 去重后按分数降序走单一 top_k 截断，naive chunk 分数低于实体/关系被裁掉；真实侧 chunk 有独立 `chunk_top_k=20` 预算，不与实体/关系共用同一 top_k；依据 `mini_lightrag/query.py#L184-L223` 与内核记录 N-1。

## 第 12 章 上下文组装：图上下文与向量上下文合并、去重、预算

### 一、本章目标与前置

本章目标是讲清检索结果如何进入生成上下文：实体、关系、chunk 三类条目如何合并与去重，token 预算在总额度、实体子预算、关系子预算、chunk 可用额之间如何分配，超预算时按什么顺序裁剪，预算失败如何上报。读完后应能写出 chunk 可用 token 额的公式，说出实体/关系 round-robin 合并与去重键的口径，并能对照 mini 的 `assemble_context` 理解两侧在 token 计数（真实 tiktoken 精确分词 vs mini 字符估算）上的已实测差异。

前置知识是第 11 章：五种模式已经产出实体、关系、chunk 三类候选条目；本章处理这些条目在进入 prompt 之前的最后一道工序。需要先建立口径：上下文组装发生在重排与引用编号之前，预算裁剪以“能塞进生成窗口”为目标，不重新召回证据。

从真实侧的执行位置看，`_build_query_context` 分四阶段：Stage 1 `_perform_kg_search` 完成检索；实体/关系皆空且（非 mix 或无向量 chunk）时记诊断返回 None；Stage 2 `_apply_token_truncation` 按子预算截断；Stage 3 `_merge_all_chunks` 合并 chunk；Stage 4 `_build_context_str` 渲染上下文文本。token memo 按请求共享，返回 QueryContextResult。

从预算路径看，总额度 `max_total_tokens` 三级回落：查询参数 → 全局配置 → 默认 30000；实体子预算 6000、关系子预算 8000。chunk 可用额 = 总额度 − 系统提示 token − 图谱上下文 token − 查询 token − 200 安全 buffer。图谱上下文为空但 chunk 仍超预算时记 warning 并走 budget_failure，raw_data 标 `token_budget_exceeded=True`。

上下文组装是检索与生成之间的收口层：上游检索带回的候选可能远多于生成窗口能容纳的数量，组装层负责去重、排序、分层裁剪并把条目渲染成 prompt 文本。这一层不产生新证据，也不修改检索排序之外的语义；它只决定“哪些候选进上下文、按什么顺序进、占多少额度”。理解本章需要区分三组容易混淆的额度：总额度是整个生成请求的窗口上限，实体/关系子预算是图谱证据的内部限额，chunk 可用额是扣除其他部分后的剩余；三组额度由上到下分配，chunk 是最后拿到额度的一方。

失败表现分两种：一是检索本身空，Stage 1 后直接返回 None，进入证据不足拒答；二是检索有候选但预算装不下，走 budget_failure 显式标记 token 超限。前者是“没有证据”，后者是“证据塞不下”，诊断字段必须分开记录。工程上调大总额度、收紧 top_k、提高相关度阈值，是缓解预算失败的三个方向；直接把 chunk 额度让给图谱或反过来，属于模式与配置取舍，不在组装层自行决定。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| max_total_tokens | 上下文总额度，默认 30000，含系统提示、查询文本、图谱上下文与 200 buffer | lightrag/constants.py；lightrag/operate.py |
| max_entity_tokens / max_relation_tokens | 实体/关系子预算，实测默认 6000 / 8000，先取查询参数再回落全局配置 | lightrag/constants.py；lightrag/operate.py |
| chunk 可用额公式 | `available = max_total_tokens − sys_prompt − kg_context − query − buffer(200)` | lightrag/operate.py |
| round-robin 合并 | local 与 global 实体/关系逐轮交替纳入，先到先得；关系按端点排序元组去重 | lightrag/operate.py |
| atruncate_list_by_token_size | 按 token 子预算截断实体/关系列表，剥离 file_path/created_at 不计入 token | lightrag/operate.py |
| budget_failure | 预算分支：总额度装不下查询上下文，消息为 `max_total_tokens cannot fit the query context.` | lightrag/operate.py |
| assemble_context | mini 上下文组装：同 kind:ref_id 去重，按分数降序，逐条累加估算 token，超预算计入 dropped | mini_lightrag/query.py |
| estimate_tokens | mini token 估算：英文/数字按 4 字符、中文按 1 字近似，向下取整至少 1 | mini_lightrag/types.py |

### 三、真实源码逐段讲解

实体与关系子预算先从查询参数取值，缺省回落全局配置，再回落到常量默认值 6000 与 8000；两个子预算各自独立截断，不互相占用。

**`lightrag/operate.py · 第 6781–6791 行`（真实源码）**

```python
    # Get token limits from query_param with fallbacks
    max_entity_tokens = getattr(
        query_param,
        "max_entity_tokens",
        global_config.get("max_entity_tokens", DEFAULT_MAX_ENTITY_TOKENS),
    )
    max_relation_tokens = getattr(
        query_param,
        "max_relation_tokens",
        global_config.get("max_relation_tokens", DEFAULT_MAX_RELATION_TOKENS),
    )
```

实体 round-robin 合并逐轮先 local 后 global，`seen_entities` 按名去重，先到先得；关系 round-robin 合并的去重键为 `(src, tgt)` 排序元组，兼容 `src_tgt` 与 `src_id,tgt_id` 两种记录形状。截断函数 `atruncate_list_by_token_size` 在计算 token 前剥离 `file_path`、`created_at` 等元数据字段，避免展示字段挤占证据正文；实体、关系分别按各自子预算截断。

chunk 可用额在图谱上下文与系统提示都计入之后才算。查询 token、200 token 安全 buffer 先扣除，剩余才是 chunk 配额；若图谱上下文为空、合并出的 chunk 却把可用额压到零，记 warning 并返回 budget_failure。

**`lightrag/operate.py · 第 7439–7461 行`（真实源码）**

```python
    # Calculate available tokens for text chunks
    query_tokens = await acount_tokens(tokenizer, query)
    buffer_tokens = 200  # reserved for reference list and safety buffer
    available_chunk_tokens = max_total_tokens - (
        sys_prompt_tokens + kg_context_tokens + query_tokens + buffer_tokens
    )
    if (
        not entities_context
        and not relations_context
        and merged_chunks
        and available_chunk_tokens <= 0
    ):
        logger.warning(
            f"Token budget left no room for any of {len(merged_chunks)} retrieved "
            f"chunks (max_total_tokens: {max_total_tokens}, available for chunks: "
            f"{available_chunk_tokens}); the query returns no result. "
            "Raise max_total_tokens."
        )
        return budget_failure()

    logger.debug(
        f"Token allocation - Total: {max_total_tokens}, SysPrompt: {sys_prompt_tokens}, Query: {query_tokens}, KG: {kg_context_tokens}, Buffer: {buffer_tokens}, Available for chunks: {available_chunk_tokens}"
    )
```

budget_failure 分支把 raw_data 状态置为 failure，消息固定为 `max_total_tokens cannot fit the query context.`，并在 metadata 标 `token_budget_exceeded=True`。日志.debug 一行打印总额度、系统提示、查询、图谱上下文、buffer 与 chunk 可用额，便于复盘预算被谁吃掉。chunk 统一处理阶段，`chunk_limit = chunk_top_k or top_k`，先重排再按 `min_rerank_score` 过滤再截 limit；chunk 被预算清空时按 source_type 给不同告警提示。

总额度三级回落路径：`query_param.max_total_tokens` → `global_config` → `DEFAULT_MAX_TOTAL_TOKENS=30000`。需要特别纠正“30000 全部分给 chunk”的说法：总额度必须先覆盖系统提示与查询，图谱上下文再占实体/关系子预算，chunk 只拿剩余；实体 6000、关系 8000 也不是在 30000 之外另算。

上下文组装的整体阶段在 `_build_query_context` 定型：Stage 1 `_perform_kg_search` 完成图谱与向量检索；实体、关系皆空且（非 mix 或无向量 chunk）时，记诊断后返回 None；Stage 2 `_apply_token_truncation` 按实体、关系子预算截断；Stage 3 `_merge_all_chunks` 合并 chunk 候选；Stage 4 `_build_context_str` 渲染上下文文本。token memo 按请求共享，同一轮检索里各阶段复用已计 token，避免重复分词计数；最终返回 QueryContextResult。这四阶段把“检索到什么”和“塞得下多少”分开：检索阶段不考虑预算，组装阶段再做取舍。

chunk 统一处理阶段在 `utils.py`：`chunk_limit = chunk_top_k or top_k`，先重排，再按 `min_rerank_score` 过滤，最后截 chunk_limit；诊断字段记录 `after_rerank_top_n`、`after_rerank`、`after_top_k` 三个节点的条数，便于复盘重排与过滤各裁掉了多少。最终 token 截断由 `_truncate_chunks_for_unified_context` 完成，`chunk_token_limit` 缺省取 `max_total_tokens`；chunk 被预算清空时按 source_type 给出不同告警提示。重排在这一阶段才进入上下文，第 13 章展开；本阶段只需要知道 chunk 候选在进入预算裁剪前还要经过一道重排与阈值过滤。

去重与排序是组装的前置动作：实体按名去重，关系按端点元组去重，chunk 按 id 去重；round-robin 保证 local 与 global 两路条目交替进入，避免某一路全部排在前面。排序稳定后，实体、关系先吃各自子预算，剩余额度才轮到 chunk；如果图谱上下文已经把预算占满，chunk 可用额可能为零甚至为负，此时按 budget_failure 收口而不是硬塞片段。诊断字段把各阶段条数记下来，是第 21 章可观测与成本复盘的输入。

mini 侧 `assemble_context` 完成去重、排序与预算裁剪：去重键为 `kind:ref_id`，同键只留第一条；排序按分数降序、同分按 ref_id 与 kind 确定性排列；可选 top_k 截断后逐条累加 `estimate_tokens`，预算内保留、超预算计入 `dropped`，返回上下文条目、sources、token 估算与 dropped 计数。

**`mini_lightrag/query.py · 第 184–223 行`（mini 内核）**

```python
def assemble_context(
    contexts: List[SourceEntry],
    max_total_tokens: int,
    top_k: Optional[int] = None,
) -> QueryContext:
    """合并去重并按 token 预算裁剪上下文。

    机制：同 ``kind:ref_id`` 只留第一条（高分优先）；按分数降序排列；逐条累加
    估算 token，超出预算的条目计入 ``dropped``。对应真实侧上下文预算裁剪。
    """
    if max_total_tokens <= 0:
        raise ValidationError("max_total_tokens must be positive")

    deduped: Dict[str, SourceEntry] = {}
    for entry in contexts:
        key = f"{entry.kind.value}:{entry.ref_id}"
        if key not in deduped:
            deduped[key] = entry
    ordered = sorted(deduped.values(), key=lambda e: (-e.score, e.ref_id, e.kind.value))
    if top_k is not None:
        ordered = ordered[:top_k]

    selected: List[SourceEntry] = []
    used = 0
    dropped = 0
    for entry in ordered:
        # 预算内保留；超预算计入 dropped。
        cost = estimate_tokens(entry.text)
        if used + cost <= max_total_tokens:
            selected.append(entry)
            used += cost
        else:
            dropped += 1
    sources = sorted(f"{e.kind.value}:{e.ref_id}" for e in selected)
    return QueryContext(
        contexts=selected,
        sources=sources,
        token_estimate=used,
        dropped=dropped,
    )
```

两侧对照：真实侧 token 用 tiktoken 精确分词，实体/关系/chunk 三段预算分层；mini 按中文单字、其余四字符近似估算，只有一个 `max_total_tokens` 总额度与可选 top_k。mini 去重在组装入口一次完成，真实侧实体/关系 round-robin 去重发生在合并阶段；mini 不剥离 file_path/created_at 等元数据字段（条目文本里也不含这类字段）。mini 的 `dropped` 计数对应真实侧被子预算与 chunk 可用额裁掉的条目，但数值不可直接比较。

mini 的 `assemble_context` 把真实侧的 Stage 2、3、4 压缩为一步：先按 `kind:ref_id` 去重，再按分数与 id 排序，可选 top_k 截断，然后逐条累加估算 token。预算内的条目保留，超预算的条目不再向后尝试（列表已按分数排序，尾部条目没有插队机会）；`dropped` 统计被预算裁掉的条数，`token_estimate` 是保留条目的估算总量。QueryContext 里同时保留 sources 列表，便于上层按来源前缀统计 entity/relation/chunk 命中数，demo_11 的 kinds 计数就来自这里。

从工程取舍看，预算裁剪的顺序直接影响答案质量：先去重避免重复条目占用额度，再按分数排序保证留下的是最相关证据，最后按子预算、chunk 可用额依次收口。实体、关系先于 chunk 占用预算，是因为图谱证据是 LightRAG 区别于纯向量 RAG 的核心；chunk 作为补充原文证据拿剩余额度。预算过小的典型表现是高分实体被保留、低相关 chunk 全部被裁，极端情况下 chunk 可用额为零，上下文只剩图谱短句。budget_failure 分支把这种情况显式标记为失败，而不是静默返回空上下文。

快照三档预算展示了同一批 12 条条目在不同额度下的取舍：1200 额度全部保留、481 token、dropped 0；200 额度裁到 6 条、196 token、dropped 6；60 额度只剩 2 条、49 token、dropped 10。dropped 随预算收紧单调递增，保留条目按分数优先。12.3 的去重对照（14 条原始压到 12 条唯一键）说明重复条目在组装前就被折叠，不会进入预算竞争。这些 token 数字是 mini 字符口径，真实侧 tiktoken 分词下的额度占用以 `lightrag/operate.py#L7439-L7461` 的公式为准。

12.4 的三条渲染行展示了组装后进入 prompt 的条目形状：实体行带名称、类型与描述，关系行带端点、关系关键词与描述，前缀标签分别为 `[entity]` 与 `[relation]`。这些文本由 mini `render_context_block` 逐条拼接而成，真实侧 KG 上下文则分实体 JSON 块、关系 JSON 块、chunk 块与引用列表块四段渲染。条目文本在进入 prompt 前已经完成去重与裁剪，渲染阶段只做格式化，不再改变集合。对照快照前三行可以看到，分数最高的实体与关系排在上下文前部，与组装阶段按分数降序的口径一致。

### 四、动手验证

对应 demo：`demos/demo_12_context_assembly.py`，快照：`outputs/expected/demo_12_context_assembly.txt`。运行命令：

```
python demos/run_all.py --check --only demo_12_context_assembly
```

快照 12.1 为组装前原始条目：`raw_entries` 12 条，`raw_kinds` 含 chunk、entity、relation 三类；关键词 high-level `["冷链", "分拣线", "调度系统"]`、low-level `["冷藏车厢", "华南冷链专线", "星舟物流"]`。12.2 为三档 token 预算结果：max_total_tokens=1200 时保留 12 条、token_estimate 481、dropped 0；200 时保留 6 条、token_estimate 196、dropped 6；60 时保留 2 条、token_estimate 49、dropped 10。预算越紧，被裁条目越多，保留条目按分数顺序优先。

12.3 为同 id 重复条目去重：`raw_with_duplicates` 14 条，`deduped_kept` 12 条，`unique_keys` 12，与 12.1 的原始条数对齐。12.4 为 `render_context_block` 前 3 行（预算 1200）：`[entity] 冷藏车厢 (equipment): 温控范围为二到八摄氏度的运输车厢`；`[entity] 华南冷链专线 (route): 连接广州与深圳的冷链运输线路`；`[relation] 华南冷链专线 --使用/温控--> 冷藏车厢: 华南冷链专线使用冷藏车厢`。

12.2 三档预算串起了组装的先后顺序：先合并图谱与 chunk 候选，再按实体名、关系端点去重，随后分数降序，最后才做 token 预算裁剪。12.3 的去重发生在裁剪之前，重复条目不会重复占用预算；12.4 的前两行实体排在关系之前，对应分数优先的排序口径。真实侧预算先分给实体 6000、关系 8000，剩余额度再给 chunk，chunk 可用额等于总额度减去系统提示、查询、图谱上下文与 200 缓冲；mini 当前把这些层级简化为单一 `max_total_tokens` 截断，额度分配差异在后续评测章对照。

可做不改快照的小实验：把重复条目压到同一 `kind:ref_id`，确认第二条被去重；把 `max_total_tokens` 从 1200 逐步降到 60，对照 12.2 的保留条数与 dropped 递增。快照 token 估算为 mini 字符口径，真实侧预算分层与公式以 `lightrag/operate.py#L7439-L7461` 为准。

### 五、自测题与答案

1. 真实侧总额度、实体子预算、关系子预算的默认值分别是多少？总额度包含哪些部分？
答：总额度 30000、实体 6000、关系 8000；总额度含系统提示、查询文本、图谱上下文与 200 安全 buffer；依据 `lightrag/constants.py#L69-L71` 与 `lightrag/operate.py#L6781-L6791`。

2. chunk 可用 token 额的计算公式是什么？
答：`available = max_total_tokens − sys_prompt_tokens − kg_context_tokens − query_tokens − buffer_tokens(200)`；图谱为空但 chunk 超预算时记 warning 并走 budget_failure；依据 `lightrag/operate.py#L7439-L7461`。

3. 实体与关系 round-robin 合并的去重键分别是什么？
答：实体按名称去重，逐轮先 local 后 global、先到先得；关系去重键为 `(src, tgt)` 排序元组，兼容 `src_tgt` 与 `src_id,tgt_id` 两种记录形状；依据 `lightrag/operate.py#L6661-L6715`。

4. `atruncate_list_by_token_size` 截断时哪些字段不计入 token？
答：剥离 `file_path` 与 `created_at` 等元数据字段，实体、关系分别按各自子预算截断；依据 `lightrag/operate.py#L6860-L6893`。

5. mini `assemble_context` 的去重键、排序与 dropped 口径是什么？与真实侧的 token 计数差异是什么？
答：去重键 `kind:ref_id`，同键留第一条；按分数降序、ref_id 与 kind 确定性排序，可选 top_k 截断；超预算条目计入 dropped；mini 按中文单字/四字符近似估算，真实侧用 tiktoken 精确分词；依据 `mini_lightrag/query.py#L184-L223` 与 `mini_lightrag/types.py#L227`。

## 第 13 章 重排与引用：来源 chunk/实体/关系与证据不足

### 一、本章目标与前置

本章目标是讲清检索上下文进入生成前的最后两道工序：重排（可选）与引用编号，以及证据不足时的拒答路径。读完后应能说清重排启用/未配置/失败各走什么分支，`min_rerank_score` 两处口径为何不一致，引用编号只挂在 chunk 上的规则，以及实体、关系为什么不单独进引用表。同时明确 mini 重排是词覆盖度确定性打分、拒答文案为固定中文句子，与真实侧神经重排器和英文 fail_response 的边界。

前置知识是第 12 章：上下文条目已完成合并、去重与预算裁剪；本章处理这些条目的二次排序、来源标注与空证据收口。需要先纠正两个常见误解：一是重排不是必选工序，未配置重排模型时静默保持原序，不报错；二是引用编号不覆盖实体与关系，实体/关系描述只作为图谱证据进入上下文，不生成独立引用条目。

从真实侧的执行位置看，重排入口 `_rerank_documents` 返回 `(文档列表, applied 标志)`：禁用或无候选直接原序；未配置 `rerank_model_func` 记 warning 后原序、`applied=False`；重排器抛错或返回无可用结果同样降级原序。重排后按 `min_rerank_score` 过滤，低于阈值剔除；默认缺分记 1.0，过滤后为空返回空列表。

从引用与拒答路径看，`generate_reference_list_from_chunks` 按 chunk 的 `file_path` 计数，频次降序、首次出现次序排序，reference_id 从 1 起编号并回写每个 chunk；`unknown_source` 不进引用表。生成 prompt 要求末尾 `### References` 小节、最多 5 条引用。图谱上下文为空时记 `No query context could be built` 返回 None；naive 路径同构；mini 空上下文返回固定拒答文案并置 `insufficient=True`。

本章处于检索链路的末端：第 8 章抽出关键词，第 9、10 章召回图谱与 chunk 候选，第 11 章按模式组合，第 12 章合并去重并按预算收口，本章再做二次排序、来源标注与空证据拒答。可信回答的三个要素——贴题（重排）、可回溯（引用）、不硬答（拒答）——正好对应本章三节。工程上评审一轮 RAG 输出，要分别检查重排是否真正生效、引用是否能回到原文、无证据时是否明确收口，而不是只看答案文字是否流畅。

需要强调两侧边界：真实侧重排是可插拔的神经模型，未配置时静默降级；mini 重排是确定性词覆盖规则，任何异常都降级原序。真实侧引用清单来自 chunk 文档归属，mini 只保留 chunk 来源列表与覆盖度代理指标。拒答话术两侧独立：mini 是中文固定拒答句，真实侧是英文 fail_response 并带 `[no-context]` 后缀；讲义中引用快照文案时必须注明出自哪一侧，不能混用。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| `_rerank_documents` | 重排入口：返回文档列表与 applied 标志；禁用、未配置、失败均降级原序 | lightrag/utils.py |
| min_rerank_score | 重排后过滤阈值；配置常量默认 0.0，代码未配置时回落 0.5，两处口径不同 | lightrag/constants.py；lightrag/utils.py |
| applied 标志 | 重排结果是否被采用的布尔标记；所有原序返回路径均为 False | lightrag/utils.py |
| reference_list | 由 chunk file_path 去重生成的引用清单，reference_id 从 1 起，unknown_source 不进表 | lightrag/utils.py；lightrag/operate.py |
| `### References` | 生成 prompt 要求的引用小节标题，最多 5 条引用，引用后不得再输出内容 | lightrag/prompt.py |
| 证据不足拒答 | 空上下文收口：真实侧 `fail_response` 英文固定文案，mini 固定中文拒答句 | lightrag/prompt.py；mini_lightrag/query.py |
| score_overlap | mini 词覆盖度打分：去重查询词项在文本中的命中词项数，中文按单字成项 | mini_lightrag/rerank.py |
| rerank（mini） | mini 确定性重排：按覆盖度降序，同分按 id 升序，异常降级原序 | mini_lightrag/rerank.py |

### 三、真实源码逐段讲解

重排入口先判总开关与候选：`enable_rerank` 关闭或候选为空，直接原序返回；取全局配置中的 `rerank_model_func`，未配置时记 warning，候选保持检索原序、applied 置 False。文档说明里明确：重排器只看 chunk 文本，返回索引结果或 legacy 文档两种形状；同时带 `index` 与 `relevance_score` 的行一律按索引结果读。

**`lightrag/utils.py · 第 8439–8479 行`（真实源码）**

```python
async def _rerank_documents(
    query: str,
    retrieved_docs: list[dict],
    global_config: dict,
    enable_rerank: bool,
    top_n: int | None,
) -> tuple[list[dict], bool]:
    """``apply_rerank_if_enabled`` plus whether the reranker's order was used.

    The flag is False on every path that returns ``retrieved_docs`` unchanged:
    reranking disabled, no reranker configured, or a reranker that raised or
    returned nothing usable. Those paths yield the same chunks as a deployment
    without a reranker, which is what the answer cache keys on.

    A reranker returns either indexed results (``{"index", "relevance_score"}``)
    or legacy documents carrying ``content`` in rank order. A row holding both
    ``index`` and ``relevance_score`` is always read as an indexed result, never
    as a legacy document, wherever it appears: a legacy document whose own
    metadata uses both keys is therefore dropped, and when every row looks like
    that the original order is kept.

    A reranker sees only the chunk texts, so a legacy document whose ``content``
    equals exactly one of them takes that chunk's other fields (``chunk_id``,
    ``file_path``, ...), with the reranker's own fields winning. A text shared
    by several chunks, a rewritten text, or a ``chunk_id`` / ``file_path`` that
    disagrees with the chunk leaves the document as the reranker returned it.
    A legacy ``rerank_score`` is optional because the row order is the ranking:
    a missing or null score means unscored, and the document is kept without one.
    Any other score follows the same finite-number rules as an indexed score.
    Rows with an invalid score are discarded before the format is chosen and
    before ``top_n`` is applied.
    """
    if not enable_rerank or not retrieved_docs:
        return retrieved_docs, False

    rerank_func = global_config.get("rerank_model_func")
    if not rerank_func:
        logger.warning(
            "Rerank is enabled but no rerank model is configured. Please set up a rerank model or set enable_rerank=False in query parameters."
        )
        return retrieved_docs, False
```

重排后过滤阈值有两处口径必须分开写：配置常量 `DEFAULT_MIN_RERANK_SCORE=0.0`（env `MIN_RERANK_SCORE`），而代码读取 `global_config.get("min_rerank_score", 0.5)`，未配置时代码回落值是 0.5。这两个数字不是同一个来源：常量是配置入口默认，0.5 是函数内兜底。低于阈值的条目被剔除；默认缺分记 1.0；无效分数行在格式选择与 top_n 之前丢弃；过滤后为空返回空列表。

引用生成只从 chunk 记录出发：函数遍历 chunk 取 `file_path` 计数，按频次降序、频次相同按首次出现次序排序，reference_id 从 1 起编号并回写 chunk；`unknown_source` 这类占位来源不进引用表。图谱上下文渲染时只输出 `[reference_id] file_path` 列表，实体、关系不单独生成引用条目——答案里能回溯到的来源文档，全部来自 chunk。

**`lightrag/utils.py · 第 9385–9439 行`（真实源码）**

```python
def generate_reference_list_from_chunks(
    chunks: list[dict],
) -> tuple[list[dict], list[dict]]:
    """
    Generate reference list from chunks, prioritizing by occurrence frequency.

    This function extracts file_paths from chunks, counts their occurrences,
    sorts by frequency and first appearance order, creates reference_id mappings,
    and builds a reference_list structure.

    Args:
        chunks: List of chunk dictionaries with file_path information

    Returns:
        tuple: (reference_list, updated_chunks_with_reference_ids)
            - reference_list: List of dicts with reference_id and file_path
            - updated_chunks_with_reference_ids: Original chunks with reference_id field added
    """
    if not chunks:
        return [], []

    # 1. Extract all valid file_paths and count their occurrences
    file_path_counts = {}
    for chunk in chunks:
        file_path = chunk.get("file_path", "")
        if file_path and file_path != "unknown_source":
            file_path_counts[file_path] = file_path_counts.get(file_path, 0) + 1

    # 2. Sort file paths by frequency (descending), then by first appearance order
    # Create a list of (file_path, count, first_index) tuples
    file_path_with_indices = []
    seen_paths = set()
    for i, chunk in enumerate(chunks):
        file_path = chunk.get("file_path", "")
        if file_path and file_path != "unknown_source" and file_path not in seen_paths:
            file_path_with_indices.append((file_path, file_path_counts[file_path], i))
            seen_paths.add(file_path)

    # Sort by count (descending), then by first appearance index (ascending)
    sorted_file_paths = sorted(file_path_with_indices, key=lambda x: (-x[1], x[2]))
    unique_file_paths = [item[0] for item in sorted_file_paths]

    # 3. Create mapping from file_path to reference_id (prioritized by frequency)
    file_path_to_ref_id = {}
    for i, file_path in enumerate(unique_file_paths):
        file_path_to_ref_id[file_path] = str(i + 1)

    # 4. Add reference_id field to each chunk
    updated_chunks = []
    for chunk in chunks:
        chunk_copy = chunk.copy()
        file_path = chunk_copy.get("file_path", "")
        if file_path and file_path != "unknown_source":
            chunk_copy["reference_id"] = file_path_to_ref_id[file_path]
        else:
```

重排侧的工程细节还包括长文本切分与 provider 配置。`rerank.py` 里分块常量规定单篇重排文本上限 `DEFAULT_RERANK_MAX_TOKENS_PER_DOC=4096`、下限 `MIN_PRACTICAL_RERANK_MAX_TOKENS=64`；`chunk_documents_for_rerank` 默认 max_tokens 480、overlap 32，tokenizer 模型为 gpt-4o-mini，max_tokens 小于 1 或 overlap 小于 0 抛 ValueError。provider 入口 `generic_rerank_api` 接收 query、documents、model、base_url、api_key、top_n 等参数，返回 `[{index, relevance_score}]`；cohere、jina、ali 三种内置重排分别读对应 API Key 或回落 `RERANK_BINDING_API_KEY`。重排函数与并发由 `rerank_model_func`、`rerank_model_max_async` 配置，`RERANK_TIMEOUT` 默认 30 秒。

重排与引用的边界要分清：重排决定 chunk 之间的先后顺序，引用决定 chunk 对应哪个文档编号；实体、关系描述不参与重排打分，也不进入引用表。重排是可选工序——`enable_rerank` 关闭或未配置模型时，上下文保持检索原序直接进入预算裁剪。引用编号在 chunk 进入生成 prompt 之后生成，频次优先的排序让出现次数最多的文档拿到较小编号，便于模型在答案里优先标注。

生成 prompt 的引用契约：引用小节标题固定为 `### References`，每条 `- [n] Document Title`，文档标题保留原语言，最多 5 条最相关引用，引用之后不得再输出脚注、总结或解释。KG 路径无上下文时记 `No query context could be built` 返回 None，naive 路径同构；真实侧 fail_response 固定文案为 `Sorry, I'm not able to provide an answer to that question.[no-context]`。

mini 侧重排是确定性词覆盖打分：`score_overlap` 把查询与文本都切成词项，英文连续字母数字成词、中文逐字成项，取交集计数；`rerank` 按覆盖度降序，同分按 id 升序，任意异常降级原序，再按 top_k 截断。

**`mini_lightrag/rerank.py · 第 29–50 行`（mini 内核）**

```python
def rerank(query: str, hits: List[Dict[str, Any]], top_k: Optional[int] = None) -> List[Dict[str, Any]]:
    """对检索结果按词覆盖度重排；同分按 id 升序；失败降级原序。

    Args:
        query: 查询文本。
        hits: ``{id, text, score?}`` 列表。
        top_k: 返回上限；缺省返回全部。
    """
    if not hits:
        return []
    try:
        scored: List[tuple[int, str, Dict[str, Any]]] = []
        for hit in hits:
            overlap = score_overlap(query, str(hit.get("text", "")))
            scored.append((overlap, str(hit.get("id", "")), hit))
        scored.sort(key=lambda item: (-item[0], item[1]))
        result = [hit for _, _, hit in scored]
    except Exception:
        result = list(hits)
    if top_k is not None and top_k >= 0:
        result = result[:top_k]
    return result
```

两侧对照：真实侧可接 cross-encoder/LLM 重排器（cohere、jina、ali 等 provider），分数为相关性分；mini 无神经重排模型，打分是词项交集计数。真实侧引用按文档 file_path 去重编号、最多 5 条；mini 引用层只保留 chunk 来源列表与 `citation_coverage` 口径，不生成文档编号表。拒答文案上，mini 固定为 `证据不足：上下文中没有可依据的材料。` 并置 `insufficient=True`，真实侧为英文 fail_response，二者话术不同，不应互相套用。

从可信回答的工程目标看，重排解决的是“候选很多，哪些最贴题”，引用解决的是“答案主张能回溯到哪份文档”，两者串联在同一批 chunk 上。实体、关系虽然进入上下文辅助生成，但它们是抽取阶段压缩的中间证据，不具备原始文档归属，因此不生成引用条目；模型要标注来源时只能指向 chunk。这一约束保证引用清单与原文片段一一对应，避免把图谱节点当成独立文档引用。证据不足拒答则是最后一道收口：检索与组装都拿不到可用上下文时，系统明确告知无依据材料，而不是让模型基于常识补全。

拒答链路在两侧同构：KG 路径上下文为 None 时记 `No query context could be built` 返回 None，naive 路径无 chunk 时返回 None；上层拿到空上下文后置拒答标记并填固定文案。mini 的 `insufficient=True` 与真实侧 `llm_generated=False`、`[no-context]` 后缀承担同样的语义：本轮答案不是模型基于检索证据生成。`citation_coverage` 在 mini 中是答案引用标识占给定引用集合的比例，本轮没有 chunk 来源时天然为 0；它是字符串口径的代理指标，不是真实 RAGAS 的引用忠实度。

快照 13.2 需要特别读懂：本轮 sources 全是实体与关系条目，`chunks_hit` 为 0，所以 `chunk_sources` 为空、`citation_coverage` 为 0.0；这不代表答案错误，而是说明上下文只有图谱证据、没有可编号的原文文档。13.3 的 global 模式在空上下文下直接走拒答分支，答案固定为中文拒答句、sources 为空，对照真实侧英文 fail_response 可看出两侧话术独立、机制一致。

13.1 的重排结果体现了词覆盖规则：查询词“冷藏”“车厢”“温控”在各 chunk 文本中出现的词项越多，overlap 计数越高；`chk-0002` 命中全部词项居首，`chk-0004` 命中部分词项次之，两条 overlap 为 0 的条目排在最后。`tie_after` 用两条 id 演示同分处理：覆盖度相同时按 id 字典序升序，保证同一批候选两次运行顺序一致。这个确定性是 mini 快照可复现的前提；真实侧神经重排返回的是相关性分，排序依据来自模型判断，不存在词项交集计数。

### 四、动手验证

对应 demo：`demos/demo_13_rerank_citations.py`，快照：`outputs/expected/demo_13_rerank_citations.txt`。运行命令：

```
python demos/run_all.py --check --only demo_13_rerank_citations
```

快照 13.1 为重排与同分排序：查询“冷藏车厢 温控”，重排前顺序 `["chk-0003", "chk-0001", "chk-0002", "chk-0004"]`；重排后 `chk-0002`（overlap 6）、`chk-0004`（overlap 5）居前，`chk-0001`、`chk-0003` overlap 0；`tie_after` 为 `["a-id", "b-id"]`，同分按 id 升序保留。overlap_rule 登记：去重查询词项在文本中的命中词项数，打分为 0 的条目按 id 升序。

13.2 为正常查询的引用覆盖：sources 为实体与关系条目列表，答案为“星舟物流开通华南冷链专线，使用冷藏车厢，并与云岭生鲜签订年度配送合同约定次日达时效。”；`chunks_hit` 0、`citation_coverage` 0.0、`chunk_sources` 为空——本轮上下文没有 chunk 证据，实体/关系不进引用表，故引用覆盖为 0。13.3 为证据不足拒答（global 模式）：`insufficient` 为 true，answer 为 `证据不足：上下文中没有可依据的材料。`，sources 为空；note 登记真实侧引用按 chunk file_path 去重从 1 编号，实体/关系不单独进引用表。

13.2 与 13.3 对照能看清引用层的边界：13.2 有图谱证据、能生成答案，但没有可回溯的原文 chunk，所以引用覆盖为 0；13.3 连图谱证据也为空，直接进入拒答。引用编号只在 chunk 来源存在时才出现，实体/关系描述无论多详细都不生成独立引用条目。读这类结果时，先分清楚本轮是“有证据但无原文片段”还是“完全无证据”，再判断引用覆盖为 0 是否符合预期；不能把覆盖度为 0 一律当成检索失败。真实侧引用表按文档 file_path 聚合、频次降序、首次出现次序排列，最多 5 条，`unknown_source` 不进表。

可做不改快照的小实验：构造两条 overlap 相同的 chunk，观察顺序是否按 id 升序；把上下文清空走拒答分支，确认 `insufficient` 为 true 且 sources 为空。快照重排分数与覆盖度为 mini 确定性口径，真实侧重排阈值与引用规则以 `lightrag/utils.py#L8439-L8479`、`lightrag/utils.py#L9385-L9439` 为准。

### 五、自测题与答案

1. 重排入口在哪些条件下返回原序？applied 标志取值是什么？
答：重排禁用、候选为空、未配置 `rerank_model_func`、重排器抛错或返回无可用结果，均原序返回，applied 置 False；未配置时记 warning 不报错；依据 `lightrag/utils.py#L8439-L8479`。

2. `min_rerank_score` 的两处口径分别是什么？为什么不一致？
答：配置常量 `DEFAULT_MIN_RERANK_SCORE=0.0`（env `MIN_RERANK_SCORE`），代码 `global_config.get("min_rerank_score", 0.5)` 未配置回落 0.5；前者是配置入口默认，后者是函数内兜底；依据 `lightrag/constants.py#L84` 与 `lightrag/utils.py#L8717`。

3. 引用编号只挂在哪类记录上？编号规则与 `unknown_source` 如何处理？
答：只挂 chunk 记录，按 `file_path` 计数、频次降序、首次出现次序排序，reference_id 从 1 起并回写 chunk；`unknown_source` 不进引用表；实体、关系不单独生成引用条目；依据 `lightrag/utils.py#L9385-L9439` 与 `lightrag/operate.py#L7059-L7067`。

4. 生成 prompt 对 References 小节有哪些格式约束？最多几条引用？
答：小节标题 `### References`，每条 `- [n] Document Title`，标题保留原语言，最多 5 条最相关引用，引用后不得输出脚注、总结或解释；依据 `lightrag/prompt.py#L363-L378`。

5. mini 重排的打分与同分规则是什么？空上下文拒答文案与 insufficient 标记是什么？
答：`score_overlap` 取查询词项与文本词项交集计数，中文逐字成项；按覆盖度降序、同分按 id 升序，异常降级原序；空上下文返回 `证据不足：上下文中没有可依据的材料。` 并置 `insufficient=True`；依据 `mini_lightrag/rerank.py#L22-L50` 与 `mini_lightrag/query.py#L258-L266`。

# 第三篇 生成与编排

前两篇把文档摄取、图谱抽取、归并建图、双级关键词与五种模式检索讲完，本篇下沉到检索之后的生成与服务编排：检索回的两类上下文如何组装进生成 prompt，多轮历史以什么身份进入回答，抽取、关键词、查询、视觉四类 LLM 角色如何分开配置，图片表格等多模态条目如何分流，最后整条链路如何被 FastAPI 服务化、以作业队列管理后台任务。本篇继续沿用双轨口径：真实侧为只读源码锚点精读，mini 侧为零第三方依赖、可离线复现的教学镜像，二者的简化点在对应章节如实标注，不把 mini 的行为写成真实实现。

## 第 14 章 生成 prompt：两类上下文的组织、流式、拒答

### 一、本章目标与前置

读完本章你应当能够：说清真实侧生成 prompt 模板按查询模式分成哪几组，图谱上下文与向量片段上下文在模板里分别落在哪个占位符；解释模板对引用编号与 `### References` 小节的硬性约束；描述普通问答与流式问答两条返回路径在响应类型上的分流方式；以及证据不足时的拒答分支在真实侧与 mini 侧分别以什么文案落地。

前置知识：第 11 章讲过 naive/local/global/hybrid/mix 五种模式的检索来源，第 12 章讲过图上下文与向量上下文的合并、去重与 token 预算裁剪，第 13 章讲过引用只挂在 chunk 上。本章承接这些结果：检索与组装完成之后，剩下的工作是把证据写成模型可消费的 prompt，再决定同步返回还是逐 token 流式返回。真实侧模板集中在 `lightrag/prompt.py`，绑定与生成调度在 `lightrag/operate.py`；mini 侧对应 `mini_lightrag/prompts.py` 的模板注册表与 `mini_lightrag/query.py` 的生成分支。

本章刻意不展开各 provider 的消息格式拼装与流式协议帧细节，那些属于 LLM 接入层；本章聚焦生成层的契约：模板按什么模式组织、占位符如何绑定、引用如何约束、无证据时如何收口。需要先建立的认知是：生成 prompt 不是一段固定文本，而是“系统角色说明 + 模式相关上下文块 + 用户问题”的组装结果，上下文块的形状随模式变化，模板也随之切换。

放到成本工程场景里看，生成层决定了回答是否“有据可依”：模板要求模型只能使用上下文内信息、引用必须落到具体文档、证据不足时明确拒答，而不是让模型凭常识补全；这些约束直接影响答案可信度，也是后续引用覆盖度评测的依据。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| rag_response 模板 | 图谱加片段混合路径的生成模板，占位符为 `{context_data}` / `{response_type}` / `{user_prompt}` | `lightrag/prompt.py` |
| naive_rag_response 模板 | 仅含原文片段上下文的生成模板，占位符为 `{content_data}` | `lightrag/prompt.py` |
| kg_query_context 模板 | 图谱上下文渲染模板，分实体 JSON 块、关系 JSON 块、Document Chunks 块与 Reference Document List 块 | `lightrag/prompt.py` |
| naive_query_context 模板 | 仅片段块加引用列表块的上下文模板，chunk 可带 `content_headings` 标题路径字段 | `lightrag/prompt.py` |
| fail_response 文案 | 无上下文拒答的固定模板，真实侧为 `"Sorry, I'm not able to provide an answer to that question.[no-context]"` | `lightrag/prompt.py` |
| 流式响应 | 模型返回 `AsyncIterator` 时逐块回传，结果置 `is_streaming=True`；返回字符串时按非流式直出 | `lightrag/operate.py` |
| only_need_prompt | 只拼接系统提示与用户问题后返回 prompt 文本，不调用 LLM 的调试分支 | `lightrag/operate.py` |
| PROMPT_REGISTRY | mini 侧模板名到模板字符串的注册表，共 7 个模板，其中生成模板按五种模式各一个 | `mini_lightrag/prompts.py` |

### 三、真实源码逐段讲解

真实侧生成模板按路径分成两组。图谱路径（local/global/hybrid/mix）使用 `PROMPTS["rag_response"]`，模板先给定角色：你是只依据所给知识库上下文回答问题的助手，随后规定回答结构、引用格式与证据边界；占位符 `{context_data}` 接收图谱与片段合并后的上下文，`{response_type}` 接收回答体裁（如段落、要点表），`{user_prompt}` 接收用户自定义补充提示。纯向量路径（naive）使用 `PROMPTS["naive_rag_response"]`，只接收片段上下文，占位符为 `{content_data}`，引用格式约束与图谱模板一致。

**`lightrag/prompt.py · 第 334–386 行`（真实源码）**

````python
PROMPTS["rag_response"] = """---Role---

You are an expert AI assistant specializing in synthesizing information from a provided knowledge base. Your primary function is to answer user queries accurately by ONLY using the information within the provided **Context**.

---Goal---

Generate a comprehensive, well-structured answer to the user query.
The answer must integrate relevant facts from the Knowledge Graph and Document Chunks found in the **Context**.
Consider the conversation history if provided to maintain conversational flow and avoid repeating information.

---Instructions---

1. Step-by-Step Instruction:
  - Carefully determine the user's query intent in the context of the conversation history to fully understand the user's information need.
  - Scrutinize both `Knowledge Graph Data` and `Document Chunks` in the **Context**. Identify and extract all pieces of information that are directly relevant to answering the user query.
  - Weave the extracted facts into a coherent and logical response. Your own knowledge must ONLY be used to formulate fluent sentences and connect ideas, NOT to introduce any external information.
  - Track the reference_id of the document chunk which directly support the facts presented in the response. Correlate reference_id with the entries in the `Reference Document List` to generate the appropriate citations.
  - Generate a references section at the end of the response. Each reference document must directly support the facts presented in the response.
  - Do not generate anything after the reference section.

2. Content & Grounding:
  - Strictly adhere to the provided context from the **Context**; DO NOT invent, assume, or infer any information not explicitly stated.
  - If the answer cannot be found in the **Context**, state that you do not have enough information to answer. Do not attempt to guess.

3. Formatting & Language:
  - The response MUST be in the same language as the user query.
  - The response MUST utilize Markdown formatting for enhanced clarity and structure (e.g., headings, bold text, bullet points).
  - The response should be presented in {response_type}.

4. References Section Format:
  - The References section should be under heading: `### References`
  - Reference list entries should adhere to the format: `- [n] Document Title`. Do not include a caret (`^`) after opening square bracket (`[`).
  - The Document Title in the citation must retain its original language.
  - Output each citation on an individual line
  - Provide maximum of 5 most relevant citations.
  - Do not generate footnotes section or any comment, summary, or explanation after the references.

5. Reference Section Example:
```
### References

- [1] Document Title One
- [2] Document Title Two
- [3] Document Title Three
```

6. Additional Instructions: {user_prompt}


---Context---

{context_data}
"""
````

两类上下文的组织方式要结合第 12 章回看：图谱上下文来自命中实体、其一跳邻接关系与相关片段，向量上下文来自问题自身的 chunk 语义召回；组装后进入 `context_data` 的是合并去重后的统一文本块，进入 `content_data` 的是纯片段块。两种模板的角色说明与回答结构要求一致，差别只在证据来源标注方式与片段块的呈现形状。`response_type` 不改变检索路径，只影响模型被要求产出的体裁；`user_prompt` 是调用方在系统模板之外追加的补充指令，缺省时按空槽处理。

模板对引用的约束是生成层最容易被忽略的硬契约。引用小节必须挂在 `### References` 标题下；条目格式为 `- [n] Document Title`，方括号后不允许出现 caret 符号；文档标题保留原语言；每条引用单独成行；最多给出 5 条最相关引用；引用之后不得再生成脚注、评论、总结或解释。这条约束与第 13 章的口径一致：引用只来自 chunk，实体与关系不单独生成引用编号，引用编号从 1 起编，`unknown_source` 不进引用表。

**`lightrag/prompt.py · 第 363–378 行`（真实源码）**

````python
4. References Section Format:
  - The References section should be under heading: `### References`
  - Reference list entries should adhere to the format: `- [n] Document Title`. Do not include a caret (`^`) after opening square bracket (`[`).
  - The Document Title in the citation must retain its original language.
  - Output each citation on an individual line
  - Provide maximum of 5 most relevant citations.
  - Do not generate footnotes section or any comment, summary, or explanation after the references.

5. Reference Section Example:
```
### References

- [1] Document Title One
- [2] Document Title Two
- [3] Document Title Three
```
````

上下文块的渲染另有两套模板。`kg_query_context` 把图谱上下文排成四段：实体 JSON 块、关系 JSON 块、Document Chunks 块、Reference Document List 块；`naive_query_context` 只有片段块与引用列表块，片段记录可带可选的 `content_headings` 字段表示 chunk 所属标题路径。两套模板先把检索结果渲染成纯文本块，再填入上面的 rag_response 或 naive_rag_response 占位符，生成层不直接面向原始检索记录。引用列表块的编号与片段块内的 reference_id 一一对应，模型按编号回指文档，而不是复述 chunk 原文位置。

绑定发生在 KG 查询主链路。`system_prompt` 缺省取 `PROMPTS["rag_response"]`，`format` 同时绑定 `context_data`、`content_data`、`response_type`、`user_prompt` 四个字段；当 `query_param.only_need_prompt` 为真时，只把系统提示与 `---User Query---` 拼接后返回 prompt 文本，不调用 LLM，这是调试“模型最终看到什么”的分支，返回结果标 `llm_generated=False`。`only_need_context` 分支则更早返回上下文本身，不进入 prompt 生成。

**`lightrag/operate.py · 第 5679–5686 行`（真实源码）**

```python
    # Build system prompt
    sys_prompt_temp = system_prompt if system_prompt else PROMPTS["rag_response"]
    sys_prompt = sys_prompt_temp.format(
        response_type=response_type,
        user_prompt=effective_user_prompt.slot,
        context_data=context_result.context,
        content_data=context_result.context,
    )
```

LLM 调用统一走 query 角色函数：入参为用户问题、系统提示、`history_messages`（会话历史）、`enable_cot=True` 与 `stream=query_param.stream`。返回后按类型分流：响应是字符串时作为非流式答案直出；响应是 `AsyncIterator` 时挂到 `response_iterator` 并置 `is_streaming=True`，由上层按块推送。也就是说流式与否不由模板决定，而由模型函数返回的响应类型决定，模板只负责把证据组织进 prompt。API 层对应显式流式端点 `/query/stream`，普通 `/query` 也可按请求的 `stream` 字段返回流式结果，naive 路径的系统提示缺省取 `naive_rag_response`，先用空 `content_data` 做一次 overhead 估算，再按 sys_prompt、query 与 200 token buffer 之外的余量给片段分配预算。

**`lightrag/operate.py · 第 5892–5902 行`（真实源码）**

```python
    # Return unified result based on actual response type
    if isinstance(response, str):
        # Non-streaming response (string)
        return QueryResult(content=response, raw_data=context_result.raw_data)
    else:
        # Streaming response (AsyncIterator)
        return QueryResult(
            response_iterator=response,
            raw_data=context_result.raw_data,
            is_streaming=True,
        )
```

证据不足的收口分两层。真实侧 KG 路径在上下文组装结果为 `None` 时记录 `No query context could be built` 并返回 `None`；naive 路径在无 chunk 时同样返回 `None`，上游再以 `fail_response` 固定文案兜底，文案为 `"Sorry, I'm not able to provide an answer to that question.[no-context]"`。预算失败分支另有 `max_total_tokens cannot fit the query context.` 的标记，`raw_data` 标 `token_budget_exceeded=True`，属于上下文塞不进预算的失败路径，与“无证据”不是同一类错误：前者有候选证据但超预算，后者根本没有可依据的材料。

mini 侧把这套契约压缩为模板注册表与生成分支。`PROMPT_REGISTRY` 共登记 7 个模板：抽取、关键词各一个，naive/local/global/hybrid/mix 五种生成模式各一个；`render` 严格校验占位符，缺变量抛 `ValidationError("missing prompt variable: <name>")`，`required_variables` 返回模板所需占位符名供教学与测试。五种生成模板首行分别对应各自模式的证据边界：local 依据局部图上下文，global 依据全局关系主题，hybrid 综合局部与全局，mix 综合局部图、全局关系与原文片段，naive 仅依据原文片段并要求片段不足时明确说明证据不足。

**`mini_lightrag/prompts.py · 第 50–57 行`（mini 内核）**

```python
NAIVE_GENERATION_PROMPT = """仅依据下面的原文片段回答问题；片段不足时明确说明证据不足。

片段：
{chunk_context}

问题：{query}
"""

```

mini 的生成派发在 `_build_generation_prompt` 内按模式选模板：naive 填 `chunk_context`，local 填 `context_data`，global 填 `relation_context`，hybrid 填 `local_context/global_context`，mix 再补 `chunk_context`，最后统一渲染。`run_query` 完成检索与组装后，把上下文条目拼成正文块，调用 query 角色脚本 LLM。

**`mini_lightrag/query.py · 第 258–272 行`（mini 内核）**

```python
    if not context.contexts:
        return QueryResult(
            answer="证据不足：上下文中没有可依据的材料。",
            mode=mode,
            context=context,
            cost=QueryCost(),
            sources=[],
            insufficient=True,
        )

    block = render_context_block(context.contexts)
    prompt = _build_generation_prompt(mode, block, query)
    answer = engine.llm.complete(LLMRole.QUERY, prompt) if getattr(engine, "llm", None) else ""
    if not answer.strip():
        answer = f"基于 {len(context.contexts)} 条证据回答：{query}"
```

mini 的拒答与兜底在 `run_query` 内闭环。上下文条目为空时，返回固定文案 `证据不足：上下文中没有可依据的材料。` 并置 `insufficient=True`，来源列表为空；当 query 角色脚本返回空串时，不把空文本当作答案，而回退为 `基于 N 条证据回答：<query>`，N 为实际上下文条目数。这是教学镜像里对应真实侧“模型返回空响应降级”的位置，不代表真实侧的真实兜底文案；真实侧无上下文时使用 `fail_response` 英文固定文案，空响应处理由 provider 包装层按重试与降级策略完成。

生成层另有两个调试分支需要区分。`only_need_prompt` 返回拼装好的完整 prompt 文本，供调用方检查模型最终看到的系统提示与问题；`only_need_context` 更早返回检索组装后的上下文本身，不进入模板渲染。两者对应 API 上的同名开关，便于在不消耗生成调用的前提下核对检索与组装结果。`response_type` 只影响体裁要求，不改变证据范围；`user_prompt` 作为调用方补充槽位插入系统提示，与模板内固定角色说明分层组织，避免改写基础模板。

naive 路径的预算估算与图谱路径略有差别：先用空 `content_data` 渲染一次系统提示，仅为计算 overhead，再按系统提示、查询文本与 200 token 安全 buffer 之外的余量给片段分配预算。图谱路径的 chunk 可用额同样要扣除系统提示、图谱上下文、查询文本与 buffer，而不是把总额度全部分给片段；这一口径在第 12 章预算裁剪处已经给出，生成层只负责按最终上下文长度控制 prompt 规模。

拒答分支在两条检索路径上同构。KG 路径上下文组装结果为 `None` 时记录 `No query context could be built` 并返回空结果；naive 路径无 chunk 时同样返回空结果，上游以 `fail_response` 固定文案收口。预算失败与无证据要分开记账：前者候选证据存在但超总额度，`raw_data` 标 `token_budget_exceeded=True`，后者是检索没有命中任何可依据材料。mini 的 `insufficient` 标记对应后者，空脚本兜底回答仍按有证据处理，不置拒答。

### 四、动手验证

运行命令（在 `lightrag_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_14
```

对应快照 `outputs/expected/demo_14_generation_prompt.txt`。14.1 段输出注册表规模 `registry_size: 7`，并列每个模板所需变量：extraction 为 `entity_types/input_text/record_delimiter/tuple_delimiter`；global_generation 为 `query/relation_context`；hybrid_generation 为 `global_context/local_context/query`；keywords 为 `keywords_delimiter/query`；local_generation 为 `context_data/query`；mix_generation 为 `chunk_context/global_context/local_context/query`；naive_generation 为 `chunk_context/query`。

14.2 段演示缺变量校验：渲染 naive 模板漏填 `chunk_context` 时抛 `ValidationError`，文案 `missing prompt variable: chunk_context`，状态码 400。14.3 段给出五模式模板渲染首行对照：global 为“依据下面的全局关系主题回答问题；不要引用未出现的关系。”；hybrid 为“综合局部实体关系与全局关系主题回答问题。”；local 为“依据下面的局部图上下文（实体描述、关系描述与相关片段）回答问题。”；mix 为“综合局部图、全局关系与原文片段回答问题；引用时标注来源。”；naive 为“仅依据下面的原文片段回答问题；片段不足时明确说明证据不足。”

14.4 段演示空脚本兜底：QUERY 角色脚本为空时，`insufficient: false`，答案为 `基于 4 条证据回答：冷链专线的温控范围是多少？`，`evidence_count: 4`。可做一个不改快照的小实验：把上下文清空再跑同一查询，观察 mini 是否切换为拒答文案并置 `insufficient=True`；对照真实侧可知，mini 不实现 `### References` 后校验、不实现真流式回传，这些只存在于真实源码链路。

### 五、自测题与答案

1. 真实侧图谱路径与纯向量路径分别使用哪个生成模板？占位符各是什么？
答：图谱路径用 `PROMPTS["rag_response"]`，占位符 `{context_data}` / `{response_type}` / `{user_prompt}`；纯向量路径用 `PROMPTS["naive_rag_response"]`，占位符 `{content_data}`，见 `lightrag/prompt.py#L334-L386` 与 `lightrag/prompt.py#L388-L440`。

2. 生成模板对引用小节有哪几条硬性约束？最多几条引用？
答：引用小节挂 `### References` 标题下，条目 `- [n] Document Title`，方括号后不带 caret，标题保留原语言，每条单独成行，最多 5 条最相关引用，引用后不得再输出脚注、评论或解释，见 `lightrag/prompt.py#L363-L378`。

3. 真实侧如何区分非流式与流式响应？分别落到结果的哪个字段？
答：模型返回字符串时按非流式 `content` 直出；返回 `AsyncIterator` 时挂 `response_iterator` 并置 `is_streaming=True`，分流依据是响应类型而非模板选择，见 `lightrag/operate.py#L5892-L5902`。

4. mini 侧 `PROMPT_REGISTRY` 共几个模板？五模式生成模板分别叫什么？
答：共 7 个模板（抽取、关键词各一，五种生成模式各一）；生成模板为 `NAIVE/LOCAL/GLOBAL/HYBRID/MIX_GENERATION_PROMPT`，注册表见 `mini_lightrag/prompts.py#L101-L110`，变量清单见快照 `demo_14_generation_prompt.txt` 14.1 段。

5. mini 侧证据不足与空脚本兜底分别是什么表现？
答：上下文为空时返回固定文案 `证据不足：上下文中没有可依据的材料。` 并置 `insufficient=True`；query 脚本返回空串时回退 `基于 N 条证据回答：<query>`，快照 14.4 段为 `基于 4 条证据回答：冷链专线的温控范围是多少？`，见 `mini_lightrag/query.py#L258-L272`。

## 第 15 章 多轮与改写：历史进入查询与追问

### 一、本章目标与前置

读完本章你应当能够：说清真实侧会话历史字段的形状与官方定位；明确历史消息只进入 LLM 上下文、不参与检索这一边界；解释带历史的请求为什么答案缓存完全旁路、且关键词抽取为什么不受影响；描述 API 层对历史条数与角色名的校验口径；并区分真实侧“无独立改写步骤”与 mini 教学演示中“历史拼接影响关键词”的不同性质。

前置知识：第 8 章讲过双级关键词只从查询文本抽取，第 11 章讲过五种模式的检索入口，第 14 章讲过生成 prompt 的组装与 query 角色调用。本章的关键边界是：多轮对话里的“它、这个、该线路”这类代词追问，在真实 LightRAG 里不会被先改写成独立问题再检索；历史消息随 `history_messages` 送到生成模型，供模型在理解答案时参考，但检索仍只基于当前查询文本。真实侧字段定义在 `lightrag/base.py`，缓存旁路在 `lightrag/operate.py`，API 校验在 `lightrag/api/routers/query_routes.py`；mini 侧对应 `mini_lightrag/keywords.py` 的规则兜底与 `mini_lightrag/query.py` 的查询入口。

本章刻意不展开对话摘要、代词消解模型与查询改写（condense/standalone）这类外部方案；需要先讲清的是仓库内既有的事实：LightRAG v1.5.9 源码中不存在 condense、rewrite、standalone 之类的独立问题化步骤，任何“先改写再检索”的说法都超出了本仓库实现。

放到成本工程场景里看，多轮体验常见的坑是：追问“它的成本是多少”时，检索只看到“它的成本是多少”而漏掉上文主体；真实侧的处理是把历史留给生成模型兜底理解，检索侧不做历史融合；工程上若需要代词级检索命中，必须在调用方完成问题化，而不能假设 LightRAG 内部自动改写。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| conversation_history | 查询参数中的历史消息列表，元素为 `{"role": "user/assistant", "content": "message"}` | `lightrag/base.py` |
| history_messages | 调用 query 角色 LLM 时透传的历史字段，只进模型上下文，不喂给检索 | `lightrag/operate.py` |
| 答案缓存旁路 | 带历史的请求答案缓存既不读也不写，键不含历史，历史参与生成的答案不可互换 | `lightrag/operate.py` |
| 历史 sanitize | 历史消息逐条清洗后再下发，防止编码或特殊字符破坏 provider 消息结构 | `lightrag/utils.py` |
| MAX_MESSAGES_PER_REQUEST | 单请求历史条数上限 128，超限抛 ValueError | `lightrag/api/routers/query_routes.py` |
| MAX_ROLE_CHARS | 历史角色名长度上限 64，超长抛 ValueError | `lightrag/api/routers/query_routes.py` |
| fallback_keywords | mini 侧规则兜底分词，英文实词与中文字词确定性排序，不做词性标注 | `mini_lightrag/keywords.py` |
| 查询改写（condense/standalone） | 把代词追问改写成独立问题的独立步骤；真实侧仓库内不存在该环节 | `lightrag/operate.py` |

### 三、真实源码逐段讲解

历史字段在查询参数上显式声明。`conversation_history` 是 `list[dict[str, str]]`，注释明确写明：历史消息只发送给 LLM 作为上下文，不用于检索；格式为 `[{"role": "user/assistant", "content": "message"}]`。这一定位贯穿整条链路：关键词抽取、实体与关系检索、片段向量召回都只读取当前查询文本，历史条目不参与任何召回打分，也不进入关键词缓存键的派生材料。

**`lightrag/base.py · 第 158–162 行`（真实源码）**

```python
    # History messages are only sent to LLM for context, not used for retrieval
    conversation_history: list[dict[str, str]] = field(default_factory=list)
    """Stores past conversation history to maintain context.
    Format: [{"role": "user/assistant", "content": "message"}].
    """
```

缓存旁路是多轮最容易被误判的口径。答案缓存键刻意不含历史：每一轮对话携带的历史不同，若把历史编进缓存键，缓存会退化为按会话隔离；但历史确实被交给了模型，在历史参与下生成的答案与历史盲视键下的答案并不互换。因此携带历史的请求对答案缓存两侧都旁路：不写入，避免调用方提供的历史决定后续他人命中的答案；不读取，避免多轮调用方吃到一条忽略其历史生成的旧答案。旁路判定在缓存获取函数内完成，命中历史即返回空存储，读写两侧同时失效。

**`lightrag/operate.py · 第 5388–5397 行`（真实源码）**

```python
    derives keywords from the query text alone and never receives the history.
    """
    if query_param.conversation_history:
        logger.debug(
            " == LLM cache == Query answer cache bypassed: conversation_history "
            f"is set ({len(query_param.conversation_history)} message(s), "
            f"mode:{query_param.mode})"
        )
        return None
    return hashing_kv
```

需要对照的另一面是关键词抽取不受旁路影响。关键词只从查询文本派生，从不接收历史，所以关键词缓存仍走 `hashing_kv` 直接读写；旁路只作用于查询答案缓存。抽取、关键词、摘要类缓存条目均不接收 `conversation_history`，缓存策略版本号为 `query-answer-cache-v2`。这一分工的理由是：关键词结果只依赖当前问句，跨调用可复用；答案则受历史影响，不能跨调用互换。

历史在进入模型前先做 sanitize：逐条复制消息，`content` 经 `sanitize_text_for_encoding` 清洗后再随 `history_messages` 序列化下发，避免编码异常或特殊字符破坏 provider 的消息结构。KG 路径与 naive 路径都通过同一 `history_messages` 字段透传；bypass 旁路模式同样把历史放入 `history_messages`，只是该路径本身不走检索。API 层另有两道硬校验：历史条数超过 128 抛 ValueError；每条必须有非空字符串 `role`，`role` 长度超过 64 抛 ValueError；`content` 下发前经 sanitize 清洗。

mini 侧不实现真实的多轮上下文融合，也不模拟 LLM 改写。`run_query` 入口只接收当前查询文本，关键词由 `extract_keywords` 解析，LLM 为空时落到 `fallback_keywords` 规则兜底：英文按连续字母数字成词，中文按连续字串成词，高/低层级按长度粗分，结果确定性排序；`KeywordResult.source` 标记为 `fallback`。

**`mini_lightrag/keywords.py · 第 46–56 行`（mini 内核）**

```python
def fallback_keywords(query: str) -> KeywordResult:
    """规则兜底分词：英文实词 / 中文单字与词，确定性排序。

    对应真实侧关键词解析失败时的退化路径；mini 不做词性标注，按长度粗分两级。
    """
    words = [w for w in _WORD.findall(query.lower()) if w.strip()]
    high = sorted({w for w in words if len(w) >= 3 or re.match(r"[\u4e00-\u9fff]{2,}", w)})
    low = sorted(set(words))
    return KeywordResult(high_level=high, low_level=low, source="fallback")


```

教学演示里的“拼接历史”是把历史问句与追问直接拼成一个检索字符串，再观察规则兜底关键词与命中片段的变化。必须明确口径：这只是为了演示“历史文本进入检索字符串会改变关键词与命中”这一机制，不是真实侧的查询改写；真实侧仓库内没有 condense、rewrite、standalone 独立问题化步骤，mini 同样不做代词解析或问题化。`run_query` 本身没有历史入参，历史拼接只发生在 demo 脚本构造查询字符串时。

**`mini_lightrag/query.py · 第 231–240 行`（mini 内核）**

```python
def run_query(engine: Any, query: str, param: Optional[QueryParam] = None) -> QueryResult:
    """按模式检索并生成答案（mini 生成走 QUERY 角色脚本 LLM）。

    对应真实侧 ``aquery`` / ``query`` 主链路：关键词抽取 → 模式检索 → 上下文组装
    → prompt 渲染 → 生成；证据不足时置 ``insufficient`` 并返回拒答文案。
    """
    param = param or QueryParam()
    mode = param.mode.lower()
    if mode not in _mode_names():
        raise QueryError(f"unknown query mode: {mode}")
```

还要说明 mini 规则兜底的已知简化：中文连续字串被正则切成一个整体词，代词追问里的实体名难以作为子串命中；这是教学镜像的口径限制，对应真实侧关键词由 LLM 抽取、容忍围栏与 think 标签的解析链路，不能反推为真实检索行为。真实侧即便 LLM 关键词解析失败，也只在查询文本内部兜底，不会把历史问句并入检索字符串。

缓存口径还可以按条目类型分清。答案缓存策略版本为 `query-answer-cache-v2`；抽取缓存、关键词缓存、摘要缓存条目均不接收 `conversation_history`，它们的结果只依赖当前文本或当前查询。因此多轮场景下需要警惕的误判是：看到某条答案第二次命中缓存，就以为历史被纳入了检索；实际上命中的只能是不带历史的首问答案，带历史的请求在入口就被旁路，不会读到这条记录。

历史透传在三条路径上保持同一字段。KG 查询路径经 `history_messages` 把历史交给 query 角色 LLM；naive 路径使用同一字段透传；bypass 旁路模式同样把历史放入 `history_messages`，只是该路径本身不走检索、直接调 query 角色。下发前的 sanitize 逐条复制消息字典，对 `content` 做编码清洗，再序列化为消息列表，避免特殊字符破坏 provider 消息结构；历史中的角色名与内容长度由 API 层先行校验。

从工程落地角度，这一边界意味着代词消解需要前移到调用方。若业务场景是“先问线路、再问它的温控”，调用方应在进入 LightRAG 之前把追问补全为含实体名的独立问题，再提交查询；检索侧不会替你合并上文，生成侧拿到历史也主要用于答案表述连贯，不能保证证据来自上文主体。把改写假设写进部署方案，会在追问场景出现“答案与问题主体错位”的故障。

mini 规则兜底的词项正则为 `[a-z0-9]+|[\u4e00-\u9fff]+`：英文按连续字母数字成词，中文按连续字串成词；高图层级取长度不少于 3 的英文词或不少于 2 字的中文词，低图层级取全部词项，去重后排序。`extract_keywords` 在 LLM 响应为空时落到该兜底，结果标记 `source: fallback`；`run_query` 入参只有当前查询，demo 中的拼接字符串不经过任何代词解析，仅用于演示文本变化如何影响规则分词与片段命中顺序。

API 校验在进入检索前完成：历史逐条必须含非空字符串 `role`，`role` 超长 64 字符报错，条数超 128 报错；`content` 缺省按空处理，下发前统一 sanitize。校验失败返回请求级错误，不产生检索调用，也不写缓存。历史只在生成阶段可见，意味着模型可以参照上文语气与结论组织答案，但证据召回、关键词清单、图谱子图与片段排序都不随历史改变。

demo 命中顺序的差异要按规则分词理解：拼接后多了“它的温控范围是多少”这一文本项，naive 路径片段排序随之变化，local 路径仍只命中四条 chunk；这是规则兜底下的词面覆盖差异，不是真实侧多轮检索融合的结果。真实侧 LLM 关键词抽取若能从当前问句解析出实体，检索只依据该实体；历史问句不会进入关键词清单，也不会补全代词指向的主体。

### 四、动手验证

运行命令（在 `lightrag_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_15
```

对应快照 `outputs/expected/demo_15_multiturn_rewrite.txt`。15.1 段对比原问题与拼接历史后的问题：原问题为 `星舟物流开通了什么线路？`，拼接后为 `星舟物流开通了什么线路？它的温控范围是多少？`。规则兜底关键词上，原问题 high/low 均为 `星舟物流开通了什么线路`，`source: fallback`；拼接后 high/low 均为 `["它的温控范围是多少", "星舟物流开通了什么线路"]`，`source: fallback`。

15.2 段检索命中差异：naive 路径原问题命中 `chk-0001, chk-0003, chk-0004, chk-0002`，拼接后命中 `chk-0001, chk-0003, chk-0002, chk-0004`；local 路径两侧命中同为 `chk-0001, chk-0002, chk-0003, chk-0004`，`kinds: ["chunk"]`。15.3 段验证 `fallback_keywords` 确定性：同输入两次结果一致，`reproducible: true`。

15.4 段固化真实侧只读锚点口径：`history_in_retrieval: false`，`history_goes_to_llm_context: true`，`answer_cache_bypass_with_history: true`；`rewrite_step` 为“真实侧无 condense / rewrite / standalone 独立改写步骤；mini 同样不做改写”。可做一个不改快照的小实验：把追问单独作为查询传入，观察规则兜底关键词只剩“它的温控范围是多少”，以此对照真实侧检索不融合历史的边界。

### 五、自测题与答案

1. `conversation_history` 的元素形状是什么？注释如何界定它的用途？
答：元素为 `{"role": "user/assistant", "content": "message"}`，注释明确历史只发送给 LLM 作为上下文、不用于检索，见 `lightrag/base.py#L158-L162`。

2. 带历史的请求为什么答案缓存既不读也不写？关键词缓存是否受影响？
答：缓存键不含历史，历史参与生成的答案与历史盲视键下的答案不可互换；不写防止他人命中受历史影响的答案，不读避免多轮调用方吃到旧答案。关键词抽取只从查询文本派生，不受影响，仍直接读写 `hashing_kv`，见 `lightrag/operate.py#L5388-L5397`。

3. API 层对历史消息有哪两道硬校验？上限各是多少？
答：条数超过 `MAX_MESSAGES_PER_REQUEST=128` 抛 ValueError；每条必须有非空字符串 `role`，`role` 长度超过 `MAX_ROLE_CHARS=64` 抛 ValueError；`content` 下发前经 sanitize 清洗，见 `lightrag/api/routers/query_routes.py#L239-L251`。

4. 真实侧是否存在 condense / rewrite / standalone 查询改写步骤？bypass 路径如何处理历史？
答：仓库内不存在独立问题化步骤；bypass 旁路同样把 `conversation_history` 放入 `history_messages` 送模型，见 `lightrag/lightrag.py#L7187` 与快照 `demo_15_multiturn_rewrite.txt` 15.4 段。

5. mini demo 里“历史拼接影响关键词与命中”的性质是什么？为什么不能说成真实改写？
答：拼接只是 demo 脚本把历史问句并入检索字符串，走 `fallback_keywords` 规则兜底；`run_query` 无历史入参，mini 不做代词解析或问题化，真实侧也无 condense/rewrite 环节，见 `mini_lightrag/keywords.py#L46-L56` 与 `mini_lightrag/query.py#L231-L240`。

## 第 16 章 角色化 LLM：EXTRACT/KEYWORD/QUERY/VLM 分开配置

### 一、本章目标与前置

读完本章你应当能够：说清真实侧四个 LLM 角色的注册键、环境变量前缀与配置字段；解释未配置角色如何回落基础 LLM 设置；描述角色配置在并发、超时、缓存种子上的继承口径；对照 mini 侧 `RoleLLM` 的四角色路由计数，讲清教学镜像与真实角色分层配置的对应位置和差异。

前置知识：第 3 章抽取走 extract 角色，第 8 章关键词走 keyword 角色，第 14 章生成走 query 角色，第 17 章图片走 vlm 角色。本章把分散在各链路的调用方收拢到角色层：同一套 LightRAG 实例可以为抽取、关键词、查询、视觉分别绑定不同模型、不同并发与不同超时。真实侧注册表在 `lightrag/llm_roles.py`，配置字段在 `lightrag/lightrag.py`，env 解析在 `lightrag/api/config.py`；mini 侧对应 `mini_lightrag/llm.py` 的 `LLMRole`、`ScriptedLLM` 与 `RoleLLM`。

需要先澄清一处命名口径：本章标题沿用真实侧 env 前缀 `EXTRACT/KEYWORD/QUERY/VLM`，真实侧注册键是小写单数 `keyword`；mini 枚举成员用复数 `KEYWORDS`，这是教学镜像的命名差异，对照时不要把 mini 的枚举值当成真实注册键。

角色分层的工程动机是成本与质量分离：抽取任务量大、结构化要求高，可绑更强或更便宜的模型；查询任务面向用户，可绑对话能力更好的模型；视觉条目只在需要时调用 VLM。若所有角色共用一个基础函数，角色层的价值就退化为单一绑定。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| ROLES 注册表 | 四个角色规格：注册键 `extract/keyword/query/vlm`，env 前缀 `EXTRACT/KEYWORD/QUERY/VLM` | `lightrag/llm_roles.py` |
| RoleSpec | 角色规格三元组：小写注册名、大写 env 前缀、角色说明文本 | `lightrag/llm_roles.py` |
| RoleLLMConfig | 单角色覆盖配置：`func` / `kwargs` / `max_async` / `timeout` / `metadata`，None 字段回落基础设置 | `lightrag/llm_roles.py` |
| 基础回落 | 未在 `role_llm_configs` 配置的角色，由基础 `llm_model_func` 包裹，并读取 `{ROLE}_MAX_ASYNC_LLM` env 默认 | `lightrag/lightrag.py` |
| 角色并发种子 | 显式角色配置优先，其次 `{ROLE}_MAX_ASYNC_LLM` env，都缺再跟基础 `llm_model_max_async` | `lightrag/llm_roles.py` |
| 缓存系统提示种子 | 仅 extract 角色建议开启 `{ROLE}_LLM_CACHE_SYSTEM_PROMPT`；函数不支持该参数时种子不生效 | `lightrag/llm_roles.py` |
| LLMRole | mini 侧角色枚举，值为 `extract/query/keywords/vlm`，与真实注册键存在单复数差异 | `mini_lightrag/llm.py` |
| RoleLLM | mini 侧四角色路由 LLM，每角色一个 ScriptedLLM 后端，记录路由次数与 token 用量 | `mini_lightrag/llm.py` |

### 三、真实源码逐段讲解

角色注册表是四元规格。`ROLES` 依次登记 `extract`（前缀 `EXTRACT`）、`keyword`（前缀 `KEYWORD`）、`query`（前缀 `QUERY`）、`vlm`（前缀 `VLM`）；`ROLE_NAMES` 冻结集合法校验角色名，`_normalize_llm_role` 先转小写再查表，非法角色抛 ValueError。注意第二行注册键是单数 `keyword`，env 前缀是大写 `KEYWORD`；mini 枚举成员 `KEYWORDS` 为复数，属教学镜像命名差异。`ROLES_BY_NAME` 按注册键反查规格，角色名在状态构建阶段未知键直接报错。

**`lightrag/llm_roles.py · 第 63–70 行`（真实源码）**

```python
ROLES: tuple[RoleSpec, ...] = (
    RoleSpec("extract", "EXTRACT", "extract LLM func"),
    RoleSpec("keyword", "KEYWORD", "keyword LLM func"),
    RoleSpec("query", "QUERY", "query LLM func"),
    RoleSpec("vlm", "VLM", "vlm LLM func"),
)
ROLE_NAMES: frozenset[str] = frozenset(spec.name for spec in ROLES)
ROLES_BY_NAME: dict[str, RoleSpec] = {spec.name: spec for spec in ROLES}
```

单角色覆盖配置 `RoleLLMConfig` 含五个字段：`func` 角色模型函数、`kwargs` 覆盖参数、`max_async` 并发、`timeout` 超时、`metadata` 观测与角色构建上下文。任一字段留 None 即回落基础 LLM 设置：函数回落 `llm_model_func`，kwargs 回落 `llm_model_kwargs`，并发回落 `llm_model_max_async`，超时回落 `default_llm_timeout`。角色未出现在 `role_llm_configs` 字典时，整条角色由基础 `llm_model_func` 包裹，并额外读取 `{ROLE_PREFIX}_MAX_ASYNC_LLM` env 默认；不是各自绑定一个默认模型。

**`lightrag/lightrag.py · 第 1209–1218 行`（真实源码）**

```python
    role_llm_configs: dict[str, RoleLLMConfig | dict[str, Any]] | None = field(
        default=None
    )
    """Per-role LLM overrides keyed by role name (see :data:`ROLES`).

    Each entry is a :class:`RoleLLMConfig` (or a plain dict with the same
    keys ``func`` / ``kwargs`` / ``max_async`` / ``timeout``). Any field left
    as ``None`` falls back to the corresponding base LLM setting. Roles not
    present in the dict are wrapped from the base ``llm_model_func`` and
    pick up ``{ROLE_PREFIX}_MAX_ASYNC_LLM`` env defaults."""
```

并发与超时继承有三级顺序。`_role_max_async_seed` 先取显式 `role_llm_configs` 条目，其次 `{ROLE}_MAX_ASYNC_LLM` env，都缺为 None 时再跟基础 `llm_model_max_async`；基础并发 env `MAX_ASYNC_LLM` 再退 `MAX_ASYNC`，默认 4。超时默认 240 秒，env `LLM_TIMEOUT` 可覆盖；角色 `timeout` 经 ContextVar 注入 provider 包装层，不作为参数传给模型函数，写在角色 `kwargs` 或 provider 客户端配置里的超时属于显式覆盖。角色包装函数校验 `max_async < 1` 抛 ValueError，队列名取规格 `queue_name`，并发组名为 `llm:{role_name}`。

缓存种子按角色区分：`{ROLE}_LLM_CACHE_SYSTEM_PROMPT` 仅 extract 角色建议开启；若函数签名未声明 `cache_system_prompt` 参数，种子不生效。每角色 env 解析还包括 `{ROLE}_LLM_BINDING`、`{ROLE}_LLM_MODEL`、`{ROLE}_LLM_BINDING_HOST`、`{ROLE}_LLM_BINDING_API_KEY`、`{ROLE}_MAX_ASYNC_LLM`、`{ROLE}_LLM_TIMEOUT`，以及 Bedrock 区域与凭证字段；Bedrock 角色不接受 api_key。未知角色键在 `_role_llm_states` 构建阶段报错，逐条构造状态后由 `_rebuild_role_llm_funcs` 统一包队列。

mini 侧把角色层镜像为枚举加路由表。`LLMRole` 四个成员值为 `extract`、`query`、`keywords`、`vlm`；`MODEL_ROUTES` 给出角色到默认模型标签的映射，分别为 `scripted-extract-model`、`scripted-query-model`、`scripted-keywords-model`、`scripted-vlm-model`。这里 `keywords` 复数是 mini 教学命名，对照真实注册键 `keyword` 时以真实侧为准。

**`mini_lightrag/llm.py · 第 28–46 行`（mini 内核）**

```python
class LLMRole(str, Enum):
    """LLM 角色枚举，对应真实侧 ``llm_roles`` 的角色分组。"""

    EXTRACT = "extract"
    QUERY = "query"
    KEYWORDS = "keywords"
    VLM = "vlm"


#: 角色名 → 默认模型标签（对应真实侧 ``config.ini`` 中各角色模型配置）。
MODEL_ROUTES: Dict[str, str] = {
    LLMRole.EXTRACT.value: "scripted-extract-model",
    LLMRole.QUERY.value: "scripted-query-model",
    LLMRole.KEYWORDS.value: "scripted-keywords-model",
    LLMRole.VLM.value: "scripted-vlm-model",
}

#: 角色枚举值 → 枚举成员（字符串入参归一化用）。
ROLE_NAMES: Dict[str, LLMRole] = {r.value: r for r in LLMRole}
```

`RoleLLM` 为四个角色各持一个 `ScriptedLLM` 后端，`complete` 先归一化角色、累加路由计数，再分发到对应后端；`backend` 取角色后端实例供测试与快照读账，`token_usage` 汇总四角色 prompt、response 与 calls，`summary` 输出路由次数、模型路由与用量快照。mini 不起协程、不做真实并发，`max_async` 仅作为配置口径记账；脚本耗尽后后端返回空串并记账，不抛错；抽取脚本耗尽时上层插入链路按空响应降级处理。

角色规格在校验阶段闭环。`ROLE_NAMES` 由四个注册键冻结而成，`ROLES_BY_NAME` 按键反查 `RoleSpec`；`_normalize_llm_role` 先把入参转小写再查表，命中失败抛 ValueError。状态构建遍历 `role_llm_configs` 时，遇到未知角色键直接报错，不会静默忽略；逐条构造角色状态后由 `_rebuild_role_llm_funcs` 统一包上调用队列，对外暴露的仍是按角色取函数的注册表。

`RoleLLMConfig` 的回落是逐字段独立进行的：`func` 缺省回落基础 `llm_model_func`，`kwargs` 缺省回落基础 `llm_model_kwargs`，`max_async` 缺省回落基础 `llm_model_max_async`，`timeout` 缺省回落基础 `default_llm_timeout`，`metadata` 仅用于观测与构建上下文。也就是说一个角色可以只覆盖模型函数、其余继续继承基础设置，不需要把整组基础配置复制一遍；角色未出现在字典里时，整条角色都由基础函数包裹，并读取对应前缀的 env 默认。

并发种子按三级回落：显式 `role_llm_configs` 条目最先，其次 `{ROLE}_MAX_ASYNC_LLM` env，都缺为 None 时再跟基础 `llm_model_max_async`；基础并发 env 为 `MAX_ASYNC_LLM`，再退 `MAX_ASYNC`，默认 4。角色超时默认 240 秒，env `LLM_TIMEOUT` 可覆盖；`timeout` 经 ContextVar 注入 provider 包装层，由 `apply_llm_timeout` 作用到客户端请求，不作为参数传给模型函数；写在角色 `kwargs` 或 provider 客户端配置里的超时属于显式覆盖，优先级高于角色级 timeout。

环境变量按角色前缀成组解析：`{ROLE}_LLM_BINDING`、`{ROLE}_LLM_MODEL`、`{ROLE}_LLM_BINDING_HOST`、`{ROLE}_LLM_BINDING_API_KEY`、`{ROLE}_MAX_ASYNC_LLM`、`{ROLE}_LLM_TIMEOUT`，以及 Bedrock 区域与凭证字段；Bedrock 角色不接受 api_key。角色包装函数校验 `max_async < 1` 抛 ValueError，队列名取规格 `queue_name`，并发组名为 `llm:{role_name}`，便于观测各角色并发占用。

缓存系统提示种子只建议 extract 角色开启：`{ROLE}_LLM_CACHE_SYSTEM_PROMPT` 在抽取角色上减少重复系统提示的缓存键派生；函数签名未声明 `cache_system_prompt` 参数时，该种子不生效。关键词、查询、视觉角色不套用这一种子，因为它们的系统提示与上下文随查询变化更大。

mini 侧的路由记账与真实角色层形成对照：`_backends` 字典按角色值各持一个 `ScriptedLLM`，`routes` 字典逐角色累加调用次数；`token_usage` 把四个后端的 prompt_tokens、response_tokens、calls 汇总，`summary` 按键名排序输出快照。`remaining` 是属性，返回各角色剩余脚本条数；脚本耗尽后 `_next_response` 返回空串，调用仍计入 calls 与用量，不抛异常。gleaning 二轮补抽也会消耗 extract 脚本队列，这与真实侧多轮抽取调用同一角色函数的位置对应。

角色分层在成本工程上的典型用法是按任务特征配模型：抽取与关键词调用频次高、输出结构化，可绑吞吐优先的模型；查询面向最终答案，可绑对话能力更强的模型；视觉角色只在多模态条目出现时调用，不必与基础查询共用绑定。角色之间的缓存身份独立，抽取缓存不会与查询缓存混键，切换某一角色模型不影响其他角色的缓存命中。

`metadata` 字段用于观测与角色构建上下文，不参与模型调用；角色级 `kwargs` 会并入 provider 调用参数，覆盖基础 kwargs 中同名字段。基础回落不是“角色各有默认模型”：未配置角色时函数对象就是基础 `llm_model_func`，并发与超时再按三级顺序回落，模型身份随基础设置走。若需要某角色换模型，必须在 `role_llm_configs` 显式给出该角色 `func`，或通过角色 env 绑定对应 provider。

env 解析与初始化顺序一致：服务启动读取 `{ROLE}_LLM_BINDING` 等成组变量，构造角色配置；角色配置缺失字段再回落基础设置。未知角色键在状态构建阶段报错，避免拼写错误的角色名静默落到基础函数。包装层为每个角色建独立队列，并发组名 `llm:{role_name}`，观测指标可按角色拆分调用量、延迟与重试次数。

mini `MODEL_ROUTES` 只是模型标签映射，不连接真实 provider；四角色后端在构造时缺省为空脚本，调用返回空串并记账。demo 16 的路由计数对应一次导入加查询：extract 调用来自片段抽取，keywords 来自关键词抽取，query 来自生成回答，vlm 无条目调用故为 0；汇总 calls 为各角色调用次数之和，prompt 与 response token 按脚本文本估算。

对照真实侧还要注意角色与缓存、重试的联动：抽取角色建议开启系统提示缓存，查询角色上下文随问题变化；角色包装层按角色队列控制并发，超时经 ContextVar 注入 provider，失败重试也在角色函数边界内完成。mini 不实现队列并发、超时注入与重试，计数与 token 估算只用于演示“调用按角色分开记账”这一契约，不能据此推算真实角色的吞吐或延迟表现。

角色配置在初始化时落盘为状态对象：未知键报错，已知角色逐条绑定函数、并发、超时与元数据，最后统一重建角色函数表。调用方在检索与抽取各阶段通过角色名取函数，角色名拼写由归一化层校验；更换角色绑定只需调整 `role_llm_configs` 或对应 env，不需要改动各链路调用点。

**`mini_lightrag/llm.py · 第 174–185 行`（mini 内核）**

```python
    def complete(self, role: Union[LLMRole, str], prompt: str, **kw: Any) -> str:
        """按角色路由到对应后端完成一次调用，并累加路由计数。"""
        r = _normalize_role(role)
        self.routes[r.value] += 1
        backend = self._backends[r.value]
        return backend.complete(r, prompt, **kw)

    def backend(self, role: Union[LLMRole, str]) -> ScriptedLLM:
        """取角色对应的后端实例（测试 / 快照直接读记账用）。"""
        return self._backends[_normalize_role(role).value]

    @property
```

### 四、动手验证

运行命令（在 `lightrag_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_16
```

对应快照 `outputs/expected/demo_16_role_llm.txt`。16.1 段输出角色值 `["extract", "query", "keywords", "vlm"]`，`role_names` 四键同名；`model_routes` 为 `extract: scripted-extract-model`、`keywords: scripted-keywords-model`、`query: scripted-query-model`、`vlm: scripted-vlm-model`。

16.2 段一次导入加查询后的路由计数为 `extract: 4, keywords: 1, query: 1, vlm: 0`；`token_usage` 汇总 `calls: 6`、`prompt_tokens: 1630`、`response_tokens: 966`。16.3 段演示脚本耗尽：第一条响应 `第一条脚本回答`，第二条响应为空串，`remaining: {"query": 0}`，`calls: 2`。

16.4 段固化真实侧只读锚点：`real_role_keys: ["extract", "keyword", "query", "vlm"]`，`real_env_prefixes: ["EXTRACT", "KEYWORD", "QUERY", "VLM"]`；回落口径为“未配置角色回落基础 llm_model_func；mini 未配置角色为空脚本 ScriptedLLM，返回空串并记账”。可做一个不改快照的小实验：为 vlm 角色单独配置脚本后端，观察路由计数是否只累加 vlm，其余角色仍走各自后端；对照真实侧可知，mini 不实现 env 解析、不实现角色超时 ContextVar 注入与并发队列。

### 五、自测题与答案

1. 真实侧四个角色的注册键与 env 前缀分别是什么？注意哪一处单复数？
答：注册键 `extract/keyword/query/vlm`，前缀 `EXTRACT/KEYWORD/QUERY/VLM`；注册键是单数 `keyword`，mini 枚举成员 `KEYWORDS` 为复数，见 `lightrag/llm_roles.py#L63-L70`。

2. `RoleLLMConfig` 有哪几个字段？字段为 None 时如何回落？
答：`func` / `kwargs` / `max_async` / `timeout` / `metadata`；None 字段分别回落基础 `llm_model_func`、`llm_model_kwargs`、`llm_model_max_async`、`default_llm_timeout`，见 `lightrag/llm_roles.py#L114-L137`。

3. 未在 `role_llm_configs` 配置的角色使用什么模型？并发默认从哪里继承？
答：由基础 `llm_model_func` 包裹，并读取 `{ROLE_PREFIX}_MAX_ASYNC_LLM` env 默认；并发种子三级顺序为显式角色配置、角色 env、基础 `llm_model_max_async`，基础默认 4，见 `lightrag/lightrag.py#L1209-L1218`。

4. demo_16 的角色路由计数与总用量是多少？vlm 角色调用几次？
答：`extract: 4, keywords: 1, query: 1, vlm: 0`；汇总 `calls: 6`、`prompt_tokens: 1630`、`response_tokens: 966`，vlm 调用 0 次，见快照 `demo_16_role_llm.txt` 16.2 段与 `mini_lightrag/llm.py#L174-L185`。

5. mini 的角色枚举值与真实注册键有什么命名差异？为什么不能反写成真实配置？
答：mini 枚举值为复数 `keywords`，真实注册键为单数 `keyword`；mini 后端是 ScriptedLLM 脚本队列，不起协程、不读 env、不注入角色超时，仅作路由记账镜像，见 `mini_lightrag/llm.py#L28-L46` 与快照 16.4 段。

## 第 17 章 多模态：MinerU/Docling 接入图片表格

### 一、本章目标与前置

读完本章你应当能够：说清多模态条目的角色分工——图片走 vlm 角色、表格与公式走 extract 角色；解释 `VLM_PROCESS_ENABLE` 默认关闭时的逐条跳过行为；区分文档解析器引擎（MinerU/Docling）与 VLM 的职责边界：解析器产出 sidecar JSON，不等于 VLM 生成图片描述；并对照 mini 侧的教学分流演示，讲清哪些环节在真实侧存在、哪些被省略。

前置知识：第 3 章抽取走 extract 角色，第 16 章讲过角色注册与回落；本章在此之上接入非文本条目。真实侧入口在 `lightrag/pipeline.py`，开关在 `lightrag/lightrag.py`，解析适配器在 `lightrag/parser/external/`，多模态提示在 `lightrag/prompt_multimodal.py`，sidecar 结构在 `lightrag/sidecar/`；mini 侧不实现文档解析与真实图片理解，仅保留 `LLMRole.VLM` 路由位与记账能力，分流演示在 `mini_lightrag/llm.py` 的 `RoleLLM` 上完成。

需要先建立的认知：MinerU 与 Docling 是文档解析器引擎，负责把 PDF、扫描件等拆成文本块、图片条目、表格条目、公式条目并落 sidecar JSON；把图片内容转成实体关系描述的是 VLM 角色，把表格结构转成抽取产物的是 extract 角色。解析器不“看图说话”，VLM 不负责文件解析。

工程上常见误判是给表格识别也强配 VLM，或以为装了 MinerU 就自动获得图片描述；真实侧默认开关关闭，未显式启用 VLM 绑定前，所有多模态条目逐条记 warning 跳过，不产生视觉调用。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 多模态条目类型 | drawing 图片、table 表格、formula 公式、text 正文；前三者进多模态分流，text 不调视觉角色 | `lightrag/pipeline.py` |
| 角色分流 | drawing 走 vlm 角色，table/formula 走 extract 角色；各自独立缓存身份 | `lightrag/pipeline.py` |
| VLM_PROCESS_ENABLE | 多模态分析总开关，env `VLM_PROCESS_ENABLE`，默认 False；关闭时逐条 warning 跳过 | `lightrag/lightrag.py` |
| MinerU 适配器 | 解析引擎 `mineru`，原始产物目录后缀 `.mineru_raw`，强制重解析 env `LIGHTRAG_FORCE_REPARSE_MINERU` | `lightrag/parser/external/mineru/parser.py` |
| Docling 适配器 | 解析引擎 `docling`，原始产物目录后缀 `.docling_raw`，强制重解析 env `LIGHTRAG_FORCE_REPARSE_DOCLING` | `lightrag/parser/external/docling/parser.py` |
| sidecar JSON | 解析器产出的条目描述结构，含类型、文本与位置等上下文；多模态分析在此基础上回填周边上下文 | `lightrag/multimodal_context.py` |
| IMAGE_TYPE_ENUM | 图片类型枚举：Photo/Illustration/Screenshot/Icon/Chart/Table/Infographic/Flowchart 等，越界值折叠到 fallback | `lightrag/prompt_multimodal.py` |
| MM_ANALYSIS_ITEM_CONCURRENCY_FACTOR | 条目并发槽因子，条目信号量 = 角色 max_async × 该因子（默认 2） | `lightrag/constants.py` |

### 三、真实源码逐段讲解

条目分流在多模态分析入口完成。`vlm_process_enable` 读全局配置；`use_vlm_func` 取 `role_llm_funcs["vlm"]`，`use_extract_func` 取 `role_llm_funcs["extract"]`，两者各自独立缓存身份。条目级并发槽按类型选角色：`drawing` 用 vlm 角色，其余 table/formula 用 extract 角色；信号量上限为对应角色 `max_async` 乘以 `MM_ANALYSIS_ITEM_CONCURRENCY_FACTOR`（默认 2），至少为 1。text 条目不进入这两个角色，按普通正文片段参与后续抽取。

**`lightrag/pipeline.py · 第 7933–7941 行`（真实源码）**

```python
                item_slots = asyncio.Semaphore(
                    max(
                        1,
                        self._get_effective_role_llm_max_async(
                            "vlm" if kind == "drawing" else "extract"
                        )
                        * MM_ANALYSIS_ITEM_CONCURRENCY_FACTOR,
                    )
                )
```

开关默认关闭。`vlm_process_enable` 由 env `VLM_PROCESS_ENABLE` 读取，默认 False；关闭时流水线对每条多模态条目发出 warning 并跳过，不调用 VLM；开启后所配置的 VLM 绑定必须支持图片输入。这意味着多模态分析是显式 opt-in：未配置视觉模型时，图片表格条目停留在 sidecar 结构，不进入实体关系抽取；开关状态在入口处读取一次，后续条目按同一判定分流。

**`lightrag/lightrag.py · 第 1317–1325 行`（真实源码）**

```python
    vlm_process_enable: bool = field(
        default_factory=lambda: get_env_value("VLM_PROCESS_ENABLE", False, bool)
    )
    """Master switch for VLM multimodal analysis (i/t/e items).

    When False, the pipeline emits a warning and skips every multimodal item
    without invoking the VLM. When True, the configured VLM binding must
    support image inputs.
    """
```

解析器与 VLM 的职责边界要分清。`PARSER_ENGINE_LEGACY/NATIVE/MINERU/DOCLING` 四个引擎名常量中，MinerU 与 Docling 适配器各自带 `engine_name` 与原始产物目录后缀，解析产物先落 sidecar JSON；强制重解析分别由 `LIGHTRAG_FORCE_REPARSE_MINERU`、`LIGHTRAG_FORCE_REPARSE_DOCLING` env 控制。`enrich_sidecars_with_surrounding` 按启用模态（drawings/tables/equations）回填条目周边上下文，native、MinerU、Docling 产物统一走该入口，过程幂等。图片类型由 `IMAGE_TYPE_ENUM` 约束，越界值折叠到 `IMAGE_TYPE_FALLBACK`。

多模态输入另有 token 预算护栏：env `MAX_EXTRACT_INPUT_TOKENS` 默认 20480，`MM_EXTRACT_CONTENT_MIN_TOKENS` 默认 100，另留 256 安全 buffer；条目内容超预算时按预算裁剪，而不是整段丢弃。表格与公式条目走 extract 角色时复用结构化抽取提示，图片条目走 vlm 角色时使用多模态提示模板，两类产物再并入统一图谱。

mini 侧不实现文档解析、sidecar 回填与真实图片理解，`LLMRole.VLM` 只保留路由位与记账能力。教学 demo 自造五条 sidecar 条目：两条 drawing、一条 table、一条 formula、一条 text；分流规则与真实侧一致——drawing 映射 vlm 角色，table/formula 映射 extract 角色，text 返回 None 不调任何多模态角色。extract 角色脚本返回固定空结构 JSON，vlm 角色脚本返回图描述文本。

**`mini_lightrag/llm.py · 第 150–173 行`（mini 内核）**

```python
class RoleLLM:
    """四角色路由 LLM：EXTRACT / QUERY / KEYWORDS / VLM 各配一个 ``ScriptedLLM``。

    对应真实侧 ``lightrag_roles`` 分层配置：查询链路按调用角色把请求分发到
    对应模型；mini 记录每个角色的路由次数，便于讲义对照“角色分开配置”。
    """

    def __init__(
        self,
        extract: Optional[ScriptedLLM] = None,
        query: Optional[ScriptedLLM] = None,
        keywords: Optional[ScriptedLLM] = None,
        vlm: Optional[ScriptedLLM] = None,
        model_routes: Optional[Dict[str, str]] = None,
    ) -> None:
        self._backends: Dict[str, ScriptedLLM] = {
            LLMRole.EXTRACT.value: extract or ScriptedLLM(),
            LLMRole.QUERY.value: query or ScriptedLLM(),
            LLMRole.KEYWORDS.value: keywords or ScriptedLLM(),
            LLMRole.VLM.value: vlm or ScriptedLLM(),
        }
        self.model_routes: Dict[str, str] = dict(model_routes or MODEL_ROUTES)
        self.routes: Dict[str, int] = {r.value: 0 for r in LLMRole}

```

VLM 关闭对照在 mini 用空脚本加教学 warning 模拟：vlm 后端脚本耗尽后返回空串，对应真实侧开关关闭时逐条跳过、不调 VLM 的分支；mini 不发出真实 provider 调用，也不解析图片二进制，这些简化点对照真实侧适配器与提示模板阅读。demo 里 text 条目直接跳过，不进入角色计数，与真实侧正文片段的处理位置一致。

解析引擎由四个常量标记：`legacy`、`native`、`mineru`、`docling`。MinerU 适配器与 Docling 适配器各自声明 `engine_name` 与原始产物目录后缀 `.mineru_raw`、`.docling_raw`；强制重解析分别由 `LIGHTRAG_FORCE_REPARSE_MINERU`、`LIGHTRAG_FORCE_REPARSE_DOCLING` env 控制，删除清理时按产物后缀遍历回收。解析器产出的是结构化 sidecar 条目，不是模型描述结果；这一步与后续视觉调用前后衔接，不能合并理解为“MinerU 自动识别图片内容”。

多模态分析入口先取两个角色函数：`use_vlm_func` 取 `role_llm_funcs["vlm"]`，`use_extract_func` 取 `role_llm_funcs["extract"]`，两者各自独立缓存身份，互不污染。条目进入分析队列时再按类型选角色：`drawing` 走 vlm，`table` 与 `formula` 走 extract；信号量按所选角色的 `max_async` 乘以并发因子计算，因子默认 2，至少为 1，控制同类条目并发条数。

开关关闭时的行为是逐条跳过而不是整体停摆：`vlm_process_enable` 为 False 时，流水线遍历每条多模态条目，发出 warning 后跳过，不构造视觉请求，也不等待 VLM 响应；普通正文片段与已抽取的图谱不受影响。开启前提是所配 VLM 绑定支持图片输入，否则视觉调用在 provider 层失败；开关状态在入口读取一次，队列内条目按同一判定分流。

sidecar 上下文回填统一走 `enrich_sidecars_with_surrounding`：按启用的模态（drawings、tables、equations）为条目补周边文本上下文，native、MinerU、Docling 三类产物共用这一入口，回填过程幂等，重复处理不叠加上下文。图片类型由 `IMAGE_TYPE_ENUM` 约束，覆盖 Photo、Illustration、Screenshot、Icon、Chart、Table、Infographic、Flowchart 等取值，越界值折叠到 `IMAGE_TYPE_FALLBACK`，不向提示模板抛出未识别类型。

多模态输入预算护栏与抽取链路同源：`MAX_EXTRACT_INPUT_TOKENS` 默认 20480，`MM_EXTRACT_CONTENT_MIN_TOKENS` 默认 100，另留 256 安全 buffer；条目内容超预算时按预算裁剪，保证最小内容量，而不是整段丢弃。表格与公式条目走 extract 角色复用结构化抽取提示，图片条目走 vlm 角色使用多模态提示，两类产物再并入统一图谱存储。

mini 镜像只保留角色路由位：`LLMRole.VLM` 对应后端可挂脚本，分流规则在 demo 脚本内按类型映射；五条 sidecar 条目里两条 drawing 调 vlm，table 与 formula 调 extract，text 直接跳过。extract 脚本返回固定空结构 JSON，vlm 脚本返回图描述文本；关闭对照通过空 vlm 脚本加教学 warning 完成。mini 不实现文档解析、不生成 sidecar JSON、不回填周边上下文、不解析图片二进制，这些环节只在真实适配器与多模态提示模板中存在。

sidecar 条目承载类型、文本与位置信息：图片条目可带图类型标签，表格与公式条目带结构文本；分析入口依据类型选择角色，再把条目内容与周边上下文送入对应提示。周边上下文回填保证图片描述不脱离原文语境，例如拓扑图需要结合相邻文本理解线路关系，表格需要结合表头说明字段含义。回填按启用模态分别处理，未启用的模态不补上下文。

并发控制按角色独立计算：drawing 条目的并发槽取 vlm 角色 `max_async` 乘以因子，table/formula 条目取 extract 角色 `max_async` 乘以因子；两类角色互不占用信号量。因子 `MM_ANALYSIS_ITEM_CONCURRENCY_FACTOR` 默认 2，槽位至少为 1，避免角色并发配置为 0 时出现非法信号量。条目失败按各自角色的错误处理路径记录，不影响同批普通文本片段入库。

类型枚举与降级保证提示模板收到合法图片类型：越界取值折叠到 fallback，不向模型抛出未识别类型；表格与公式虽然可能出现在图片型截图中，角色分工仍按条目类型走 extract，而不是见到图片一律送 VLM。解析引擎可在 legacy、native、mineru、docling 之间切换，产物统一为 sidecar 结构，后续角色分流不随解析引擎改变。

demo 17 的分流明细与这一口径对应：两条 drawing 分别产出图描述，table 与 formula 产出空结构抽取结果，text 条目 `role: null` 不计数；关闭对照中两条 drawing 被跳过，warning 逐条列出条目编号。mini 用空脚本与教学 warning 模拟关闭分支，不发出视觉请求；真实侧关闭时同样逐条 warning 跳过，不等待 VLM 响应。

解析引擎切换不改变角色分流：legacy、native、mineru、docling 产出的 sidecar 条目统一进入分析入口，drawing 仍走 vlm，table/formula 仍走 extract；原始产物按各自后缀目录留存，强制重解析由对应 env 触发。多模态分析失败不回退为普通文本抽取，条目在警告后跳过，避免把无结构视觉内容误并入图谱；已完成的文本片段与图谱节点不受单条多模态条目失败影响。

sidecar 条目与抽取产物的衔接位置在图谱入库之前：视觉描述与结构化抽取结果各自整理为实体关系记录，再经归并与建图并入统一存储；条目类型决定使用哪类提示模板，不决定后续存储 schema。解析器引擎、角色函数与提示模板三层分离，更换其一不影响另外两层的对接位置。

### 四、动手验证

运行命令（在 `lightrag_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_17
```

对应快照 `outputs/expected/demo_17_multimodal.txt`。17.1 段侧栏条目 `sidecar_items: 5`，类型计数 `drawing: 2, formula: 1, table: 1, text: 1`；`drawing_role: vlm`，`structure_role: extract`。路由明细五条：`img-01` 为 drawing/vlm，响应 `图：冷链网络拓扑示意图`；`tbl-01` 为 table/extract，响应 `{"entities": [], "relations": []}`；`formula-01` 为 formula/extract，响应同一空结构；`img-02` 为 drawing/vlm，响应 `图：分拣线布局示意图`；`txt-01` 为 text，`role: null` 跳过。角色计数 `extract: 2, keywords: 0, query: 0, vlm: 2`。

17.2 段 VLM 关闭对照：`skipped_drawings: 2`，`disabled_vlm_calls: 2`，两条 warning 为 `warning: VLM_PROCESS_ENABLE=false, skip img-01` 与 `warning: VLM_PROCESS_ENABLE=false, skip img-02`，`vlm_remaining: {"vlm": 0}`。17.3 段固化真实侧口径：`real_vlm_process_enable_default: false`；分流为“drawing→vlm；table/formula→extract；MinerU/Docling 只产出 sidecar JSON”；解析器定位为“文档解析器引擎，产出 sidecar JSON，不等于 VLM 生成图描述”。

可做一个不改快照的小实验：把一条 table 条目改标为 drawing，观察角色计数是否从 extract 转到 vlm；对照真实侧可知，mini 不实现 MinerU/Docling 解析、不实现 sidecar 周边上下文回填与图片类型枚举折叠。

### 五、自测题与答案

1. 多模态条目按类型如何分配角色？text 条目如何处理？
答：drawing 走 vlm 角色，table/formula 走 extract 角色；text 不进多模态分流、不调视觉角色，两角色各自独立缓存身份，见 `lightrag/pipeline.py#L7933-L7941`。

2. `VLM_PROCESS_ENABLE` 默认值是什么？关闭时每条条目走什么分支？
答：默认 False；关闭时流水线对每条多模态条目记 warning 并跳过，不调用 VLM；开启后 VLM 绑定必须支持图片输入，见 `lightrag/lightrag.py#L1317-L1325`。

3. MinerU/Docling 与 VLM 的职责边界是什么？
答：MinerU/Docling 是文档解析器引擎，把文档拆成文本、图片、表格、公式条目并产出 sidecar JSON；图片内容转实体关系由 VLM 角色完成，表格结构抽取由 extract 角色完成，解析器本身不生成图描述，见 `lightrag/parser/external/mineru/parser.py#L1-L25` 与 `lightrag/parser/external/docling/parser.py#L1-L25`。

4. demo_17 的 sidecar 条目构成与角色计数各是多少？
答：5 条 = 2 drawing、1 table、1 formula、1 text；路由计数 `extract: 2, keywords: 0, query: 0, vlm: 2`；关闭对照跳过 2 条 drawing，见快照 `demo_17_multimodal.txt` 17.1/17.2 段。

5. 条目并发槽如何计算？多模态输入预算护栏有哪些常量？
答：信号量 = 角色 max_async × `MM_ANALYSIS_ITEM_CONCURRENCY_FACTOR`（默认 2），至少 1；输入预算含 `MAX_EXTRACT_INPUT_TOKENS` 默认 20480、`MM_EXTRACT_CONTENT_MIN_TOKENS` 默认 100 与 256 安全 buffer，见 `lightrag/pipeline.py#L7617-L7632` 与 `lightrag/constants.py#L803`。

## 第 18 章 API Server 与 WebUI：服务化与作业管理

### 一、本章目标与前置

读完本章你应当能够：说清真实侧 FastAPI 服务的路由组织方式——文档、查询、图谱 router 由工厂函数构造，OpenAI 兼容与 Ollama 兼容各自挂前缀；列出查询三端点与文档前缀；理解后台作业在入库链路中的状态流转；对照 mini 侧 `handle_request` 的纯函数分发、`JobQueue` 三态与 `Workspace` 隔离，讲清服务化契约的镜像位置与省略边界。

前置知识：第 6 章讲过四类存储与文档状态，第 11 章讲过查询模式入口，第 14 章讲过生成与流式返回，第 16 章讲过角色 LLM。本章把整条链路暴露为 HTTP 服务：请求模型、路由挂载、作业队列与工作区隔离。真实侧服务端在 `lightrag/api/lightrag_server.py`，路由在 `lightrag/api/routers/`；mini 侧对应 `mini_lightrag/api.py` 的 `Job`、`JobQueue`、`Workspace`、`ROUTES` 与 `handle_request`。

需要先说明 WebUI 边界：真实侧 WebUI 是独立前端工程，不进入本教程源码锚点与 include 清单，本章只描述服务端接口契约，不展开前端页面、交互与构建流程。

服务化层的工程价值是把库能力变成可被调用的服务：入库走异步作业队列，查询分普通、流式、仅检索三个端点，兼容 OpenAI 与 Ollama 两类客户端；鉴权、限流、中间件由服务端统一装配，mini 教学镜像只保留路由分发与错误映射骨架。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 路由工厂 | document/query/graph router 分别由 `create_document_routes` / `create_query_routes` / `create_graph_routes` 构造，不在包级导出单例 | `lightrag/api/lightrag_server.py` |
| 文档前缀 | 文档 router 统一前缀 `/documents`，tag 为 documents，过统一 `combined_auth` | `lightrag/api/routers/document_routes.py` |
| 查询三端点 | POST `/query` 普通问答、POST `/query/stream` 流式问答、POST `/query/data` 仅检索上下文 | `lightrag/api/routers/query_routes.py` |
| OpenAI 兼容前缀 | OpenAIAPI 挂载前缀 `/v1`，含 `/v1/models` 与 `/v1/chat/completions` | `lightrag/api/routers/openai_api.py` |
| Ollama 兼容前缀 | OllamaAPI 挂载前缀 `/api`，含 `/version`、`/tags`、`/ps`、`/generate`、`/chat` | `lightrag/api/routers/ollama_api.py` |
| 服务级端点 | `/health` 健康检查、`/metrics` 指标，另有鉴权相关 `/auth/verify`、`/auth-status`、`/login` | `lightrag/api/lightrag_server.py` |
| JobQueue | mini 侧内存 FIFO 作业队列，状态 pending/processing/completed/failed/canceled | `mini_lightrag/api.py` |
| Workspace | mini 侧工作区，隔离一套引擎与作业队列，统计与作业互不影响 | `mini_lightrag/api.py` |

### 三、真实源码逐段讲解

路由在服务端装配时分组挂载。document、query、graph 三个 router 由对应工厂函数构造后直接挂载；OpenAIAPI 实例挂前缀 `/v1`，OllamaAPI 实例挂前缀 `/api`；`create_query_routes(rag, api_key, args.top_k)` 在工厂内注入服务级 top_k。router 不是包级单例，而是随服务实例构造，便于多 workspace 与多鉴权装配；UI 定制路由作为公开只读面无条件注册，未配置定制包时返回 `{"customized": false, ...}`。

**`lightrag/api/lightrag_server.py · 第 2766–2783 行`（真实源码）**

```python
    app.include_router(create_document_routes(rag, doc_manager, api_key))
    app.include_router(create_query_routes(rag, api_key, args.top_k))
    app.include_router(create_graph_routes(rag, api_key))
    # Public read-only customization surface — registered unconditionally:
    # without a bundle it answers 200 {"customized": false, ...}.
    app.include_router(
        create_ui_customization_routes(
            ui_customization_snapshot, webui_title, webui_description
        )
    )

    # Add Ollama API routes
    ollama_api = OllamaAPI(rag, top_k=args.top_k, api_key=api_key)
    app.include_router(ollama_api.router, prefix="/api")

    # Add OpenAI-compatible chat API routes
    openai_api = OpenAIAPI(rag, top_k=args.top_k, api_key=api_key)
    app.include_router(openai_api.router, prefix="/v1")
```

查询请求模型 `QueryRequest` 规定入参契约：`query` 受 `MAX_QUERY_CHARS`（64KB）长度约束；`mode` 字面量同 `local/global/hybrid/naive/mix/bypass`，默认 `mix`；其余字段含 `only_need_context`、`only_need_prompt`、`response_type`、`top_k/chunk_top_k`、三个 token 预算、`hl_keywords/ll_keywords`、`conversation_history`、`user_prompt`、`enable_rerank`、`include_references`（默认 True）、`include_chunk_content`、`include_retrieval_diagnostics`。缺省字段回落库内默认值，请求模型不强行暴露内部检索参数。

**`lightrag/api/routers/query_routes.py · 第 41–54 行`（真实源码）**

```python
class QueryRequest(BaseModel):
    query: str = Field(
        max_length=MAX_QUERY_CHARS,
        description=(
            "The query text. Must not be empty. RAG modes additionally require "
            "an English-equivalent length of at least 3; each Chinese, "
            "Japanese or Korean character counts as 2."
        ),
    )

    mode: Literal["local", "global", "hybrid", "naive", "mix", "bypass"] = Field(
        default="mix",
        description="Query mode",
    )
```

三个查询端点职责不同：`/query` 普通问答，可按 `stream` 字段返回流式；`/query/stream` 流式问答端点；`/query/data` 仅检索上下文（only_need_context），也是唯一返回 `retrieval_diagnostics` 的端点。文档侧前缀 `/documents`，入库组含 `/documents/upload`、`/documents/text`、`/documents/texts`，返回 `InsertResponse`；删除组含清空全部、`/documents/delete_document`（`DeleteDocRequest{doc_ids, delete_file, delete_llm_cache}`，doc_ids 非空去重）与 `/documents/query_cache`（只清答案缓存）；另有分页列表、状态计数、支持文件类型、管线状态、取消管线与 track 状态查询等端点。

图谱 router 无独立前缀，路径自带 `/graph`：读接口含 label list/popular/search、graphs、document、entity/exists，写接口含 entity/relation edit/create、entities/merge、entity/relation delete。服务级端点提供健康检查 `/health` 与指标 `/metrics`；鉴权相关有 `/auth/verify`、`/auth-status`、`/login`。后台作业在入库链路中流转：文档插入进入队列，`PipelineStatusResponse` 携带 busy、job_name、进度、批次与最新消息；取消管线置取消标志，已完成文档保留 processed，processing 标记 failed 并附原因 `User cancelled`，返回 `cancellation_requested` 或 `not_busy`。

mini 侧把服务骨架压成纯函数分发。`JobStatus` 五态 `pending/processing/completed/failed/canceled`；`Job` 记录 id、doc_id、kind、status、created_seq、error，编号 `job-N` 按进程内计数器生成；`JobQueue` 入队、取队首置 processing、complete/fail/cancel 回写终态，可按状态过滤列出；作业不存在时抛 `NotFoundError`。

**`mini_lightrag/api.py · 第 26–55 行`（mini 内核）**

```python
class JobStatus(str, Enum):
    """作业状态枚举。"""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


@dataclass
class Job:
    """后台作业记录。

    Attributes:
        id: 作业编号 ``job-N``。
        doc_id: 关联文档编号。
        kind: 作业类别（``insert`` / ``delete`` / ``query``）。
        status: 当前状态（``JobStatus``）。
        created_seq: 创建序号（与 id 对齐）。
        error: 失败原因。
    """

    id: str
    doc_id: str
    kind: str
    status: JobStatus = JobStatus.PENDING
    created_seq: int = 0
    error: Optional[str] = None

```

`Workspace` 持有一套引擎与一个 `JobQueue`，`stats` 输出工作区名、引擎统计与作业数；`ROUTES` 六条路由为 `GET /health`、`POST /documents`、`GET /documents`、`DELETE /documents/:id`、`POST /query`、`POST /query/stream`。`handle_request` 按方法与路径模式匹配后分发，业务异常由调用方映射为状态码与错误载荷；mini 不监听端口、不处理鉴权、限流与中间件，不实现 `/query/data`、`/v1`、`/api` 与 `/metrics`，这些仅存在于真实 FastAPI 服务。路径匹配支持 `/documents/:id` 占位参数，未命中路由返回 `route not found` 教学错误。

router 工厂构造方式决定了服务可装配性：document、query、graph 三类路由在服务启动时由 `create_document_routes`、`create_query_routes`、`create_graph_routes` 分别构造，工厂接收 rag 实例、api_key 与服务级 top_k 后返回 router，不在包级导出单例。OpenAIAPI 与 OllamaAPI 实例同样在服务端实例化后挂到各自前缀；UI 定制路由作为公开只读面无条件注册，未配置定制包时返回 `{"customized": false, ...}`。

查询请求模型覆盖调用方常用开关：`query` 受 `MAX_QUERY_CHARS`（64KB）长度约束；`mode` 缺省 `mix`；`only_need_context`、`only_need_prompt` 控制是否只返回上下文或 prompt；`response_type` 规定体裁；`top_k`、`chunk_top_k` 与三个 token 预算覆盖检索参数；`hl_keywords`、`ll_keywords` 允许调用方直接提供关键词；`conversation_history` 走第 15 章的上下文旁路口径；`user_prompt` 为补充提示；`enable_rerank`、`include_references`（默认 True）、`include_chunk_content`、`include_retrieval_diagnostics` 控制返回字段。

文档侧前缀统一为 `/documents`，入库组含 `/documents/upload`、`/documents/text`、`/documents/texts`，返回 `InsertResponse`；另有 `/documents/paginated` 分页列表、`/documents/status_counts` 状态计数、`/documents/supported_file_types` 支持类型查询。删除组含清空全部、`/documents/delete_document` 与 `/documents/query_cache`；`DeleteDocRequest` 字段为 `doc_ids`、`delete_file`、`delete_llm_cache`，doc_ids 非空去重；`/documents/query_cache` 只清答案缓存，不删文档与图谱。

后台作业状态由 `PipelineStatusResponse` 承载：busy、job_name、job_start、docs、batchs、cur_batch、latest_message、history_messages、update_status、recovery_required 等字段描述入库进度；`/documents/cancel_pipeline` 置取消标志，已完成文档保留 processed，processing 标记 failed 并附原因 `User cancelled`，返回 `cancellation_requested` 或 `not_busy`。另有 `/documents/track_status/{track_id}` 与 `/documents/scan/status/{track_id}` 查询单条追踪状态。

图谱 router 无独立前缀，路径自带 `/graph`：读接口含 label list/popular/search、graphs、document、entity/exists，写接口含 entity/relation edit/create、entities/merge、entity/relation delete。OpenAI 兼容挂 `/v1`，提供 `/v1/models` 与 `/v1/chat/completions`；Ollama 兼容挂 `/api`，提供 `/version`、`/tags`、`/ps`、`/generate`、`/chat`。服务级端点有 `/health` 健康检查与 `/metrics` 指标，鉴权相关为 `/auth/verify`、`/auth-status`、`/login`。

mini 作业模型与真实侧状态流转对应：`JobStatus` 五态 pending、processing、completed、failed、canceled；`Job` 记录 id、doc_id、kind、status、created_seq、error，编号 `job-N` 按进程内计数器生成；`JobQueue` 入队后按创建序号取队首置 processing，complete/fail/cancel 回写终态，可按状态过滤列出，作业不存在抛 `NotFoundError`。`Workspace` 为每个工作区持有独立引擎与队列，`stats` 分别输出，跨工作区统计与作业互不影响。

错误映射在 mini 调用方完成：`handle_request` 抛出的业务异常按 `code` 与 `status` 转成教学响应；未命中路由为 404 `not_found`，重复 doc_id 为 409 `conflict`，非法模式为 400 `query_error`。mini 不实现 FastAPI 依赖注入、鉴权中间件、限流与 CORS，也不挂载 OpenAI/Ollama 兼容路由；WebUI 作为独立前端工程不进入本教程源码锚点与 include 清单，本章只约束服务端接口契约。

入库与文档管理端点围绕文档状态组织：`/documents/upload` 接收文件，`/documents/text` 与 `/documents/texts` 接收纯文本，三者返回 `InsertResponse`；分页列表按游标返回文档记录，状态计数汇总各 DocStatus 条目数，支持文件类型端点返回可解析扩展名。扫描组提供 `/documents/scan` 与追踪状态查询，冲突列表与修复端点处理重复来源文档；删除组区分清空全部、按 doc_id 删除与只清答案缓存，删除请求可选择是否删源文件与答案缓存。

查询端点与检索开关一一对应：`/query` 按请求模型决定是否流式，`/query/stream` 是显式流式入口，`/query/data` 只返回检索上下文与诊断信息，不生成答案。`include_retrieval_diagnostics` 仅在该端点可用；`include_references` 控制返回是否带引用列表，`include_chunk_content` 控制是否回传片段正文。调用方需要核对检索质量时走 `/query/data`，面向用户交付时走 `/query` 或流式端点。

图谱写接口在 graph router 内统一鉴权：实体与关系的编辑、创建、合并、删除各有对应路径，读接口提供标签列表、热门标签、搜索、图谱概览、文档图谱与实体存在性查询。OpenAI 与 Ollama 兼容层是对查询端点的协议包装，底层仍走同一 rag 实例与角色配置；`/v1/models` 返回可用模型标签，`/api/version` 等端点对齐 Ollama 客户端探测请求。

mini 六条路由覆盖健康检查、文档入库、文档列表、按 id 删除、普通查询与流式查询；作业队列 FIFO 按创建序号调度，状态在 pending、processing、completed、failed、canceled 之间流转。`Workspace` 隔离引擎与队列，两个工作区的文档计数与作业数互不可见；`stats` 输出工作区名、引擎统计与作业数，供教学对照真实侧多 workspace 配置。

demo 18 的请求链路与这些路由对应：健康检查返回工作区名，文档列表回读状态计数，普通查询返回答案、模式、来源数与不足标记，流式端点在 mini 关闭流式时返回 `stream: false` 与片段条数；删除按 doc_id 回读清理统计，入库返回作业编号与导入统计。错误案例覆盖路由不存在、文档不存在、重复文档与非法模式四类，状态码与错误码在 mini 调用方映射表内一一对应。

服务化契约的边界在 mini 与真实侧之间要分清：真实 FastAPI 由工厂函数组装 router，统一鉴权、限流与异常处理，兼容 OpenAI 与 Ollama 客户端；mini `handle_request` 是纯函数分发，按方法与路径模式返回状态码和载荷，不监听端口、不维护连接。作业队列在 mini 为内存 FIFO，进程结束即清空；真实侧入库进度与取消状态由持久化存储与管线状态端点提供，二者只在作业状态机与隔离概念上对应，不共享运行时。

服务级端点面向部署运维：`/health` 供探活判断进程可用性，`/metrics` 暴露指标供监控采集；鉴权端点处理登录与状态校验。文档与查询业务端点之外，这些服务级路由不携带知识库语义，mini 镜像只保留健康检查一条，其余服务级能力按真实侧源码锚点阅读，不要求教学镜像复现。

接口契约对照时以路由方法、路径、请求模型与返回字段为准：真实侧工厂构造的 router 分组挂载，mini 路由表保持方法与路径一一对应；查询端点的三种形态、文档前缀与兼容层前缀在本章各节均按源码锚点给出，后续工程化章节再展开存储后端、配置缓存与并发限流等部署细节。

**`mini_lightrag/api.py · 第 142–165 行`（mini 内核）**

```python
class Workspace:
    """工作区：隔离一套引擎与作业队列（对应真实侧多 workspace 配置）。"""

    def __init__(self, name: str, engine: Optional[LightRAGEngine] = None) -> None:
        self.name: str = name
        self.engine: LightRAGEngine = engine or LightRAGEngine()
        self.queue: JobQueue = JobQueue()

    def stats(self) -> Dict[str, Any]:
        """工作区统计快照。"""
        return {"workspace": self.name, "engine": self.engine.astats(), "jobs": self.queue.count()}


#: 路由表（method, 路径模式），讲义按名对照真实侧 routers。
ROUTES: List[Tuple[str, str]] = [
    ("GET", "/health"),
    ("POST", "/documents"),
    ("GET", "/documents"),
    ("DELETE", "/documents/:id"),
    ("POST", "/query"),
    ("POST", "/query/stream"),
]


```

### 四、动手验证

运行命令（在 `lightrag_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_18
```

对应快照 `outputs/expected/demo_18_api_server.txt`。18.1 段路由表六条：`GET /health`、`POST /documents`、`GET /documents`、`DELETE /documents/:id`、`POST /query`、`POST /query/stream`。

18.2 段正常请求：`GET /health` 返回 200，载荷 `{"status": "ok", "workspace": "main"}`；`GET /documents` 文档状态 `{"failed": 0, "pending": 0, "processed": 4, "processing": 0}`，200；`POST /query` 返回答案 `星舟物流开通华南冷链专线，使用冷藏车厢，并与云岭生鲜签订年度配送合同约定次日达时效。`，`insufficient: false`、`mode: mix`、`sources: 5`，200；`POST /query/stream` 返回 `chunks: 5`、`stream: false`，200；`DELETE /documents/doc-d` 返回删除统计 `deleted_chunks: 1, deleted_entities: 2, deleted_relations: 3`，200；`POST /documents` 新增 `job-1`（doc-e，insert，completed），统计 `chunks: 1, documents: 1, entities: 8, errors: 0, relations: 6`，状态 201。

18.3 段错误映射：`GET /unknown` 404，`not_found`，`route not found: GET /unknown`；删除缺失文档 404，`document not found: doc-zzz`；重复 doc_id 409，`conflict`，`document already exists: doc-a`；非法模式 400，`query_error`，`unknown query mode: bypass`。

18.4 段作业队列全流程：`next_calls: ["job-1", "job-2"]`；`job-1` doc-x insert completed，`job-2` doc-y delete failed，错误 `parse error`，`job-3` doc-z insert canceled；状态计数 `canceled: 1, completed: 1, failed: 1`。18.5 段工作区隔离：`main_docs: 3`、`blank_docs: 0`、`main_jobs: 1`、`blank_jobs: 0`，两个 Workspace 各自持有引擎与队列，统计与作业互不影响。可做一个不改快照的小实验：向 blank 工作区插入一篇文档，观察 main 工作区文档计数是否不变；对照真实侧可知，mini 不实现 FastAPI 路由工厂、鉴权中间件与 `/v1`、`/api` 兼容端点。

### 五、自测题与答案

1. 真实侧三类业务 router 由什么构造？OpenAI 与 Ollama 兼容分别挂什么前缀？
答：document/query/graph router 由 `create_document_routes` / `create_query_routes` / `create_graph_routes` 工厂构造；OpenAIAPI 挂 `/v1`，OllamaAPI 挂 `/api`，见 `lightrag/api/lightrag_server.py#L2766-L2783`。

2. 查询三端点分别是什么职责？哪个端点返回检索诊断？
答：`/query` 普通问答（可流式）、`/query/stream` 流式问答、`/query/data` 仅检索上下文；`/query/data` 是唯一返回 `retrieval_diagnostics` 的端点，见 `lightrag/api/routers/query_routes.py#L1268-L1269`。

3. `QueryRequest.mode` 的字面量与默认值是什么？查询文本长度约束在哪个常量？
答：字面量 `local/global/hybrid/naive/mix/bypass`，默认 `mix`；`query` 受 `MAX_QUERY_CHARS`（64KB）约束，见 `lightrag/api/routers/query_routes.py#L41-L54`。

4. demo_18 的六条 mini 路由与作业状态计数各是什么？
答：路由 `GET /health`、`POST /documents`、`GET /documents`、`DELETE /documents/:id`、`POST /query`、`POST /query/stream`；作业计数 `completed: 1, failed: 1, canceled: 1`，失败作业错误 `parse error`，见快照 `demo_18_api_server.txt` 18.1/18.4 段与 `mini_lightrag/api.py#L26-L55`。

5. mini `Workspace` 如何隔离引擎与作业？`handle_request` 与真实 FastAPI 的边界是什么？
答：每个 Workspace 持有独立引擎与 JobQueue，`stats` 分别统计；`handle_request` 是纯函数路由分发，异常映射为状态码与载荷，不监听端口、不做鉴权限流中间件，不实现 `/query/data`、`/v1`、`/api`、`/metrics`，见 `mini_lightrag/api.py#L142-L165`。

# 第四篇 工程化

前三篇走完了抽取、建图、检索与生成的主链路，本篇把视线从「一次问答」抬到「一套可私有化交付的图 RAG 服务」：五类存储后端如何选型与组合、配置与缓存如何隔离与复用、指标成本与重试进度如何观测、图构建与端到端检索如何评测，以及批量导入、并发限流、故障恢复与版本升级如何落地。真实侧这些能力分散在 `lightrag/kg/`、`lightrag/lightrag.py`、`lightrag/constants.py`、`lightrag/pipeline_metrics.py`、`lightrag/evaluation/`、`lightrag/tools/` 与 `lightrag/storage_migrations.py` 等位置；mini 侧用内存存储、内存队列、规则化指标与教学评测镜像同一套契约语义。六部分按「目标前置—术语卡—真实源码逐段讲解—动手验证—自测题」五段式展开。

## 第 19 章 存储后端选型：PostgreSQL、Redis、Mongo、OpenSearch、PGVector、Milvus、Qdrant、Neo4j、Memgraph 的组合与一致性

### 一、本章目标与前置

读完本章应当能够：背出真实仓库五类后端枚举各自的成员与个数——KV 5 个、GRAPH 7 个、VECTOR 8 个、DOC_STATUS 5 个、CONFIG 4 个；说清四类业务存储与配置存储的默认后端全部是本地零依赖实现，而不是 PostgreSQL 或 Neo4j 这类生产数据库；讲清配置存储是独立第五类，Redis 被刻意排除、任何向量后端都不允许担任；列出三个废弃后端映射与对应的推荐替换，以及 OpenSearch 系列计划在 2.0 移除的口径；说明单机编排与全量编排分别包含几个服务、几个命名卷，以及 full 与 lite 两份镜像的差异是 extras 与原生库而非前端或 API。

前置知识：第 6 章的四类存储职责（实体/关系画像 KV、chunk 与实体向量、图、文档状态），第 7 章增量更新与删除时跨存储的一致性清理。本章假定读者理解键值库、向量库、图数据库与文档状态表在部署形态上的差别，也理解「后端名→模块路径」的注册表懒加载机制。

选型时最容易踩的第一个坑是把默认值当成生产推荐：真实侧默认 KV 是 `JsonKVStorage`、向量是 `NanoVectorDBStorage`、图是 `NetworkXStorage`、文档状态是 `JsonDocStatusStorage`，配置存储默认空串跟随 KV。第二个坑是把配置存储当成 KV 存储的附属：它是独立类别，有自己的允许名单与启动锚点约束。第三个坑是把枚举名单与死映射混在一起：`ChromaVectorDBStorage` 已从向量枚举注释掉，`AGEStorage` 与 `ChromaVectorDBStorage` 只残留在 `STORAGES` 映射里，仓库内没有对应实现文件。

mini 侧不接任何外部存储：图是节点表加边表的字典实现，KV 是内存字典，向量是内存分桶，文档状态是内存状态表。本章讲 mini 时只演示四类存储写入后统计口径一致的最小闭环，不代表真实侧的事务、持久化与跨后端一致性。

选型决策可以按三层推进。第一层是部署规模：单机演示与离线教学用四个本地后端即可，进程结束数据不保留；私有化内网交付时，实体/关系画像 KV、文档状态与配置通常先落到 PostgreSQL，向量按召回规模选 PGVector、Milvus 或 Qdrant，图按查询模式选 Neo4j 或 Memgraph，Mongo 与 OpenSearch 属于可选组合。第二层是一致性约束：四类业务存储各自独立选型，但实体、关系、向量与状态计数必须在写入与删除后对齐，跨后端没有统一事务，一致性由链路顺序与删除补偿保证。第三层是退役路径：选中废弃后端只能作为过渡，规划新部署时直接选替换后的 PG 系或表存储后端，避免在退役后端上继续堆数据。

理解本章还需要区分「实现名单」与「注册表条目」两个层次。枚举名单决定哪些后端名在构造期被接受，`STORAGES` 注册表决定被接受的后端名懒加载到哪个模块；两者不是一一对应，历史遗留的死映射只存在于注册表，不在枚举名单内。后续章节讲到删除一致性、缓存回收与迁移工具时，都会回到本章的后端分类与默认值口径。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| KV 存储 | 实体画像、关系画像、chunk 等键值数据的后端，枚举 5 个实现，要求 `get_by_id`/`upsert` 方法 | 真实 `lightrag/kg/__init__.py` |
| 图存储 | 实体节点与关系边的后端，枚举 7 个实现，要求 `upsert_node`/`upsert_edge` 方法 | 真实 `lightrag/kg/__init__.py` |
| 向量存储 | chunk、实体、关系向量的后端，枚举 8 个实现，要求 `query`/`upsert` 方法 | 真实 `lightrag/kg/__init__.py` |
| 文档状态存储 | 文档处理状态记录的后端，枚举 5 个实现，要求 `get_docs_by_statuses` 方法 | 真实 `lightrag/kg/__init__.py` |
| 配置存储 | 独立于四类业务存储的第五类后端，枚举 4 个实现，Redis 被排除、禁止向量后端担任 | 真实 `lightrag/kg/__init__.py` |
| 废弃后端映射 | 仍被接受但计划移除的后端，启动仅告警；如 `RedisKVStorage→PGKVStorage` | 真实 `lightrag/kg/__init__.py` |
| STORAGES 注册表 | 后端名→模块相对路径的懒加载映射，含已废弃的 Chroma、AGE 死映射条目 | 真实 `lightrag/kg/__init__.py` |
| 一致性规则 | 四类业务存储与配置存储在写入、删除、迁移时必须保持实体/关系/向量/状态计数对齐的约束 | mini `mini_lightrag/graph.py` |

### 三、真实源码逐段讲解

先看五类后端枚举的全貌。`STORAGE_IMPLEMENTATIONS` 字典按类别分组，每个类别携带实现名单与该后端必须具备的方法签名：KV 要求 `get_by_id` 与 `upsert`，图要求 `upsert_node` 与 `upsert_edge`，向量要求 `query` 与 `upsert`，文档状态要求 `get_docs_by_statuses`，配置存储要求 `get_by_id_strict`、`upsert`、`iter_rows`。名单本身就是契约：构造实例时按类别校验后端名，不在名单内的实现会被拒绝并列出兼容项。

**`lightrag/kg/__init__.py · 第 1–52 行`（真实源码）**

```python
STORAGE_IMPLEMENTATIONS = {
    "KV_STORAGE": {
        "implementations": [
            "JsonKVStorage",
            "RedisKVStorage",
            "PGKVStorage",
            "MongoKVStorage",
            "OpenSearchKVStorage",
        ],
        "required_methods": ["get_by_id", "upsert"],
    },
    "GRAPH_STORAGE": {
        "implementations": [
            "NetworkXStorage",
            "Neo4JStorage",
            "PGGraphStorage",
            "PGTableGraphStorage",
            "MongoGraphStorage",
            "MemgraphStorage",
            "OpenSearchGraphStorage",
        ],
        "required_methods": ["upsert_node", "upsert_edge"],
    },
    "VECTOR_STORAGE": {
        "implementations": [
            "NoopVectorDBStorage",
            "NanoVectorDBStorage",
            "MilvusVectorDBStorage",
            "PGVectorStorage",
            "FaissVectorDBStorage",
            "QdrantVectorDBStorage",
            "MongoVectorDBStorage",
            "OpenSearchVectorDBStorage",
            # "ChromaVectorDBStorage",
        ],
        "required_methods": ["query", "upsert"],
    },
    "DOC_STATUS_STORAGE": {
        "implementations": [
            "JsonDocStatusStorage",
            "RedisDocStatusStorage",
            "PGDocStatusStorage",
            "MongoDocStatusStorage",
            "OpenSearchDocStatusStorage",
        ],
        "required_methods": ["get_docs_by_statuses"],
    },
    # The configuration storage is its OWN category, selected independently of
    # the four business ones. Four backends, and the list is closed:
    #
    # * ``RedisKVStorage`` is deliberately absent. Redis is being retired from
    #   business storage, and the configuration path must not be the reason
```

逐类点数：KV 五个为 `JsonKVStorage`、`RedisKVStorage`、`PGKVStorage`、`MongoKVStorage`、`OpenSearchKVStorage`；GRAPH 七个为 `NetworkXStorage`、`Neo4JStorage`、`PGGraphStorage`、`PGTableGraphStorage`、`MongoGraphStorage`、`MemgraphStorage`、`OpenSearchGraphStorage`；VECTOR 八个为 `NoopVectorDBStorage`、`NanoVectorDBStorage`、`MilvusVectorDBStorage`、`PGVectorStorage`、`FaissVectorDBStorage`、`QdrantVectorDBStorage`、`MongoVectorDBStorage`、`OpenSearchVectorDBStorage`，`ChromaVectorDBStorage` 仅以注释保留；DOC_STATUS 五个为 `JsonDocStatusStorage`、`RedisDocStatusStorage`、`PGDocStatusStorage`、`MongoDocStatusStorage`、`OpenSearchDocStatusStorage`；CONFIG 四个为 `JsonKVStorage`、`MongoKVStorage`、`PGKVStorage`、`OpenSearchKVStorage`。

废弃映射是选型时必须知道的兼容口径。`DEPRECATED_STORAGES` 把仍被接受的后端名映射到推荐替换：`RedisKVStorage` 指向 `PGKVStorage`，`RedisDocStatusStorage` 指向 `PGDocStatusStorage`，`PGGraphStorage` 指向 `PGTableGraphStorage`。选中废弃后端时代码行为不变，启动只发告警；`DEPRECATED_STORAGE_MIGRATION_HINTS` 另附免重建索引的迁移命令提示，PGGraphStorage 可经 `migrate_graph_storage --apply` 迁移。OpenSearch 系列在环境变量说明中注明计划 2.0 移除。

**`lightrag/kg/__init__.py · 第 75–81 行`（真实源码）**

```python
DEPRECATED_STORAGES: dict[str, str] = {
    "RedisKVStorage": "PGKVStorage",
    "RedisDocStatusStorage": "PGDocStatusStorage",
    "PGGraphStorage": "PGTableGraphStorage",
}

# How to get to the replacement, where a tool does it without re-indexing.
```

配置存储的独立约束写在枚举注释里：Redis 正在从业务存储退役，配置路径不能成为保留 Redis 的理由；任何向量容器都不得担任配置存储，因为配置必须在向量存储初始化之前可读。未显式设置时配置存储跟随 KV 存储，唯一例外是 KV 选 Redis 时配置退回 JSON。JSON 后端把工作区快照固定在 `WORKING_DIR/<workspace>/kv_workspace_config.json` 路径下，启动锚点会绑定后端类型与 UUID，避免换容器后配置悬空。

注册表层面，`STORAGES` 把后端名映射到模块相对路径，默认四个本地后端直接 import，其余经注册表懒加载。其中 `ChromaVectorDBStorage` 指向 `.kg.chroma_impl`、`AGEStorage` 指向 `.kg.age_impl`，这两条是死映射：仓库内没有对应可入库实现，Chroma 实现留在 `kg/deprecated/` 目录。`verify_storage_implementation` 按类别校验后端名，不兼容时抛 `ValueError` 并列出该类别允许的实现名单。

各类后端必需的环境变量由 `STORAGE_ENV_REQUIREMENTS` 登记：Mongo 依赖 `MONGO_URI` 与 `MONGO_DATABASE`，Redis 依赖 `REDIS_URI`，PG 系依赖一组 `POSTGRES_*` 连接参数，Neo4j 依赖 `NEO4J_*`，Memgraph 依赖 `MEMGRAPH_URI`，Milvus 依赖 `MILVUS_URI` 与 `MILVUS_DB_NAME`，Qdrant 依赖 `QDRANT_URL`，OpenSearch 依赖 `OPENSEARCH_HOSTS`。构造期缺变量或缺依赖会在初始化对应后端时暴露，而不是等到首次读写。

PG 系内部还要分清两条路线：`PGGraphStorage` 基于 PostgreSQL 的 AGE 扩展，属于废弃映射指向的旧图存储；`PGTableGraphStorage` 走 PostgreSQL 14 以上的普通表存图，不需要 AGE 扩展，是推荐替换。向量侧的 `PGVectorStorage` 与图侧的 PG 表存储虽然都落在 PG 实例，但属于不同类别，不能互相替代。`Neo4JStorage` 与 `MemgraphStorage` 是独立图数据库后端，`MongoGraphStorage` 复用 Mongo 实现承载图边，`OpenSearchGraphStorage` 与 OpenSearch 的 KV、向量、状态后端同属一个可选家族。

真实侧默认值由 `lightrag.py` 的 dataclass 字段固定：`kv_storage="JsonKVStorage"`、`vector_storage="NanoVectorDBStorage"`、`graph_storage="NetworkXStorage"`、`doc_status_storage="JsonDocStatusStorage"`；`config_storage` 字段默认空串，空时跟随 KV，Redis 例外退回 JSON。环境变量示例行给出的默认值与字段口径一致：KV、DOC_STATUS、GRAPH、VECTOR 四个示例均为本地后端。

mini 侧把四类存储落成同进程内的字典结构。图存储持有节点表与边表，`upsert_node` 合并同名节点画像，`upsert_edge` 写入边并同步两端度数；文档状态表把 `doc_id` 映射到状态记录，失败时保留错误文案。

**`mini_lightrag/graph.py · 第 34–50 行`（mini 内核）**

```python
class GraphStorage:
    """字典实现的有向图：节点表 + 边表。

    机制：``upsert_node`` 合并节点画像；``upsert_edge`` 写入边并同步两端度数；
    ``neighbors`` 返回一跳邻居（按名称排序）；``stats`` 给出节点 / 边计数。
    """

    def __init__(self) -> None:
        self.nodes: Dict[str, EntityNode] = {}
        self.edges: Dict[str, Relation] = {}

    def upsert_node(self, node: EntityNode) -> None:
        """写入或合并节点；同名保留更长描述。"""
        existing = self.nodes.get(node.name)
        if existing is None:
            if not node.community:
                node.community = community_label(node.name)
```

**`mini_lightrag/docstatus.py · 第 22–37 行`（mini 内核）**

```python
class DocStatusStorage:
    """文档状态表：doc_id → 状态记录。"""

    def __init__(self) -> None:
        self._records: Dict[str, Dict[str, Any]] = {}

    def set_status(
        self,
        doc_id: str,
        status: DocStatus,
        error: Optional[str] = None,
    ) -> None:
        """写入 / 更新文档状态；``error`` 仅在 failed 时保留。"""
        self._records[doc_id] = {
            "doc_id": doc_id,
            "status": DocStatus(status).value,
```

向量存储在 mini 内按 chunk、实体、关系三类分桶，余弦排序召回；KV 存储分别承载实体画像、关系画像与 chunk 画像。四类结构之间的一致性只体现在统计口径上：同一批文档导入后，图节点数与实体画像条数、图边数与关系画像条数、向量条数彼此对齐，删除时按来源片段归属回收。mini 不实现跨存储事务、不做引用计数补偿、不持久化，因此它演示的是「四类存储各管什么、计数如何对齐」的契约轮廓，生产环境的多后端一致性仍需按真实侧链路顺序与删除补偿设计。

部署形态上，`docker-compose.yml` 只起一个 `lightrag` 应用服务；`docker-compose-full.yml` 起八个服务：`lightrag`、`vllm-embed`、`vllm-rerank`、`postgres`、`neo4j`、`milvus`、`milvus-etcd`、`milvus-minio`，另配七个命名卷。两份镜像的差异不在前端或 API：full 镜像 extras 为 api/offline/observability，预装 spaCy 模型 wheels 与 cairosvg/libcairo2 原生库；lite 镜像 extras 为 api/hf-tokenizer/observability，不装 spaCy 模型、不带 cairo，但两者都有前端构建阶段与 API。选型时应先按业务规模决定是否需要外置 PostgreSQL、Neo4j 与 Milvus，再决定 compose 形态；默认本地后端只适用于演示与离线教学。

### 四、动手验证

对应 demo 为 `demos/demo_19_storage_backends.py`，快照为 `outputs/expected/demo_19_storage_backends.txt`。运行命令：

```
python demos/run_all.py --check --only demo_19_storage_backends
```

快照实测要点：五类枚举矩阵的成员与个数逐项打印；九条一致性规则全部通过；单机与全量编排的服务数、卷数与镜像 extras 为静态口径；mini 侧四存储写入后统计对齐。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 枚举计数 | `kv: 5`、`graph: 7`、`vector: 8`、`doc_status: 5`、`config: 4` | 与 `lightrag/kg/__init__.py#L1-L52` 名单一致 |
| 默认后端 | `default_kv_is_json: true`、`default_vector_is_nano: true`、`default_graph_is_networkx: true`、`default_doc_status_is_json: true` | 四个默认均为本地零依赖实现 |
| 配置存储约束 | `config_storage_excludes_redis: true`、`chroma_not_in_vector_enum: true` | Redis 不在 CONFIG 名单；Chroma 已注释 |
| 废弃映射 | `redis_kv_deprecated_mapped: true`、`redis_doc_status_deprecated_mapped: true`、`pg_graph_deprecated_mapped: true` | 三条废弃映射均指向 PG 系新后端 |
| 编排规模 | `compose: 1`、`compose_full: 8`、`named_volumes: 7` | full 服务含 postgres/neo4j/milvus 及 etcd/minio |
| 镜像 extras | full：`api/offline/observability/spacy/cairosvg`；lite：`api/hf-tokenizer/observability` | lite 保留前端构建阶段与 API |
| mini 一致性 | `documents: 4`、`entities: 13`、`relations: 11`、`vectors: 28`；`consistency_passed: 5` | 图与画像 KV、向量计数对齐 |

快照里的九条一致性规则可以分三组读：默认后端四条确认四个本地后端是基线；配置存储两条确认 Redis 被排除、Chroma 不在向量枚举；废弃映射三条确认 Redis KV、Redis 状态与 PGGraph 都已挂到新后端。mini 一致性五项检查对应图与画像 KV、向量计数的对齐，快照中 documents 4、chunks 4、entities 13、relations 11、vectors 28 是固定语料的导入基线，换语料后数值会变，但对齐关系不变。

小实验（不改快照）：对照 `STORAGES` 注册表，数一遍其中标注为死映射的条目；再尝试在配置存储名单中填入 Redis 或某向量后端名，理解为什么真实侧会按名拒绝。另可把 full 与 lite 的 extras 清单逐项对照，确认两者都包含 API 与前端构建阶段，差异集中在离线模型与原生图形库。

### 五、自测题与答案

1. 五类后端枚举各有多少个实现？向量枚举中哪一条被注释掉了？
答：KV 5、GRAPH 7、VECTOR 8、DOC_STATUS 5、CONFIG 4；`ChromaVectorDBStorage` 已从 VECTOR 枚举注释掉，只残留在 `STORAGES` 死映射中。证据：`lightrag/kg/__init__.py#L1-L52`。

2. 真实侧四类业务存储的默认后端分别是什么？配置存储默认值如何跟随？
答：KV 为 `JsonKVStorage`、向量为 `NanoVectorDBStorage`、图为 `NetworkXStorage`、文档状态为 `JsonDocStatusStorage`；`config_storage` 默认空串，空时跟随 KV 存储，唯一例外是 KV 选 Redis 时配置退回 JSON。证据：`lightrag/lightrag.py#L890-L899`、`lightrag/lightrag.py#L1616-L1626`。

3. 配置存储为什么排除 Redis、禁止向量后端担任？
答：Redis 正从业务存储退役，配置路径不能成为保留 Redis 的理由；配置必须在向量存储初始化之前可读，因此任何向量容器都不得担任配置存储，名单固定为 Json/Mongo/PG/OpenSearch 四个 KV 系后端。证据：`lightrag/kg/__init__.py#L38-L52`、`docs/design/ConfigurationStorageContract.md`。

4. 三个废弃后端映射分别指向什么？OpenSearch 系列的移除口径是什么？
答：`RedisKVStorage→PGKVStorage`、`RedisDocStatusStorage→PGDocStatusStorage`、`PGGraphStorage→PGTableGraphStorage`；OpenSearch 系列计划在 2.0 移除，选中废弃后端时代码行为不变、启动仅告警。证据：`lightrag/kg/__init__.py#L75-L81`、`env.example#L1628-L1643`。

5. 单机编排与全量编排各有几个服务、几个卷？full 与 lite 镜像的差异是什么？
答：`docker-compose.yml` 仅 1 个服务；`docker-compose-full.yml` 8 个服务（lightrag/vllm-embed/vllm-rerank/postgres/neo4j/milvus/milvus-etcd/milvus-minio）加 7 个命名卷；差异在 extras 与原生库：full 含 offline/observability、spaCy wheels、cairosvg/libcairo2，lite 用 hf-tokenizer、不装 spaCy 模型与 cairo，两者都有前端构建阶段与 API。证据：`docker-compose-full.yml#L6-L20`、`L259-L266`、`Dockerfile#L50-L73`、`Dockerfile.lite#L50-L71`。

## 第 20 章 配置与缓存：角色配置、workspace、LLM 缓存

### 一、本章目标与前置

读完本章应当能够：说清四个 LLM 角色在配置注册时用小写键 `extract/keyword/query/vlm`，环境变量前缀对应大写 `EXTRACT/KEYWORD/QUERY/VLM`，未配置角色时回落基础模型函数；说明 workspace 字段如何从环境变量读取、空串如何作为默认隔离域；背出 LLM 响应缓存键的扁平格式 `{mode}:{cache_type}:{hash}`，并明确缓存没有 TTL、没有到期淘汰；区分查询缓存与抽取缓存的默认开关，以及环境变量示例行与 dataclass 真实默认值的口径差别；讲清带会话历史时答案缓存为何旁路，以及缓存清理走哪些接口与工具。

前置知识：第 16 章角色化 LLM 的四类角色分工（抽取、关键词、查询、视觉），第 6 章四类存储的命名空间划分。本章假定读者理解「提示词哈希派生缓存键」的基本思路，也理解多工作区在配置与数据上的隔离含义。

配置层面最容易出错的一处是开关默认值：dataclass 中 `enable_llm_cache=True`、`enable_llm_cache_for_entity_extract=True`，而 `env.example` 的查询缓存示例行写成 `ENABLE_LLM_CACHE=false`，那只是示例值，注释才说明默认 true，流式响应永久禁用查询缓存。抽取缓存对应 `ENABLE_LLM_CACHE_FOR_EXTRACT`，注释口径默认 true，覆盖实体抽取、归并摘要与多模态分析。

缓存键由模式、缓存类型与参数哈希三段拼成，冒号切分两段校验；服务端过滤（PG、Mongo 等后端）必须复现同一套解析规则，否则会漏清或误清。另一个容易误解的点是相似度答案缓存：`embedding_cache_config` 是已废弃的 no-op 字段，相似度答案缓存已移除，`enabled=True` 只发 `UserWarning`，LLM 响应缓存归 `enable_llm_cache` 控制。

mini 侧配置不读 ini 与环境变量，`Config` 从字典构造并做未知键与取值校验；LLM 缓存是内存哈希表，进程结束即丢失，不写盘、不分页。本章 demo 只演示配置校验、workspace 隔离与缓存命中计数的最小闭环。

真实侧配置来源分三层：环境变量提供运行时覆盖，`config.ini.example` 标注的 ini 配置属于已标注未来移除的兼容入口，最终字段口径以 `lightrag.py` dataclass 与 `config_anchor`/`config_shards`/`config_store` 链路为准。角色模型映射、工作区名、分块参数、并发口径、缓存开关都在这一链路内落值；读配置时若环境变量示例行与字段注释看起来冲突，以 dataclass 字段默认值为准。workspace 隔离不是独立开关，而是数据与配置共同归属的命名空间：同一进程内不同工作区的文档状态、画像 KV、向量与图互不串扰，后端容器名还可经各后端 `*_WORKSPACE` 环境变量强制覆盖。

缓存与配置的耦合点有两处：一是缓存键的 mode 段随查询模式走，缓存类型段区分抽取、查询、关键词等用途；二是工作区锚点把配置容器与后端类型绑定，换工作区或换后端后旧缓存不会被新配置误读。理解这两处耦合，才能解释为什么缓存清理必须按类型与工作区定位，而不能只按提示词哈希批量删除。

缓存回收的可见边界也要分清：真实侧清理走异步清空接口与查询缓存清理接口，配合工具脚本回收缓存与库存；mini 侧缓存只存在内存字典，随进程退出消失，没有持久化清理接口。配置项在不同角色、不同后端上的落点差异，是排查「缓存没命中」「数据串工作区」一类问题时最先核对的位置。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 角色配置 | 四个角色注册键小写为 extract/keyword/query/vlm，env 前缀大写，未配置回落基础模型 | 真实 `lightrag/llm_roles.py` |
| workspace | 工作区隔离域，字段从 `WORKSPACE` 环境变量读取，缺省空串 | 真实 `lightrag/lightrag.py` |
| LLM 响应缓存 | 按提示词哈希缓存 LLM 响应，避免重复计算；键格式 `{mode}:{cache_type}:{hash}` | 真实 `lightrag/utils.py` |
| 查询缓存开关 | `enable_llm_cache` 控制问答响应缓存，dataclass 默认 True，流式永久禁用 | 真实 `lightrag/lightrag.py` |
| 抽取缓存开关 | `enable_llm_cache_for_entity_extract` 控制抽取/归并/多模态分析缓存，默认 True | 真实 `lightrag/lightrag.py` |
| 缓存键解析 | `parse_cache_key` 按冒号切两段还原三段；不可解析的键永不命中类型过滤 | 真实 `lightrag/utils.py` |
| 历史旁路 | 携带 conversation_history 时答案缓存完全旁路，历史只进上下文不参与检索 | 真实 `lightrag/operate.py` |
| 配置校验 | mini 从字典构造配置，未知键或非法 overlap 抛固定文案 `ValidationError` | mini `mini_lightrag/config.py` |

### 三、真实源码逐段讲解

先看两个缓存开关的真实默认值。`lightrag.py` 的 dataclass 字段直接给出布尔默认：`enable_llm_cache=True`，注释说明缓存 LLM 响应以避免重复计算；`enable_llm_cache_for_entity_extract=True`，开启后实体抽取步骤也可缓存以降低 LLM 成本。环境变量示例行的写法与字段默认值并不在同一行口径上，读配置时必须以 dataclass 字段为准。

**`lightrag/lightrag.py · 第 1311–1314 行`（真实源码）**

```python
    enable_llm_cache: bool = field(default=True)
    """Enables caching for LLM responses to avoid redundant computations."""

    enable_llm_cache_for_entity_extract: bool = field(default=True)
```

角色配置在真实侧由 `llm_roles.py` 的 `ROLES` 元组固定：四个 `RoleSpec` 分别为 `extract/EXTRACT`、`keyword/KEYWORD`、`query/QUERY`、`vlm/VLM`，注册键小写、环境变量前缀大写。某个角色未单独配置模型时，链路回落到基础 `llm_model_func`；不同角色可以绑定不同模型与并发，抽取任务对模型能力的要求高于普通 RAG。

角色拆分的工程价值在于按能力与成本分配模型：抽取与关键词任务结构固定、对输出格式约束强，可以绑定能力适中、调用便宜的模型；查询任务需要组织自然语言答案，绑定更强的模型；视觉角色仅在多模态链路启用。回落顺序是「角色专用函数 → 基础模型函数」，没有配置角色专用函数时不报错，而是共用基础函数；环境变量按大写前缀注入角色专用覆盖，注册时再按小写键检索。配置层另一个可选项是关键词抽取 JSON 模式：`keyword_extraction_json_mode` 默认 `auto`，可显式 `json_object` 或 `none`，provider 拒绝 response_format 字段时，同一 prompt 不带该字段重试一次。

缓存键的生成与解析在 `utils.py`。`generate_cache_key` 接收模式、缓存类型与哈希值，返回扁平字符串 `{mode}:{cache_type}:{hash}`；`parse_cache_key` 按冒号切分两段还原三段，格式非法返回 `None`；`cache_key_has_type` 判断键的类型是否落在给定集合内，规则是不可解析的键永不匹配。

**`lightrag/utils.py · 第 1445–1457 行`（真实源码）**

```python
def generate_cache_key(mode: str, cache_type: str, hash_value: str) -> str:
    """Generate a flattened cache key in the format {mode}:{cache_type}:{hash}

    Args:
        mode: Cache mode (e.g., 'default', 'local', 'global')
        cache_type: Type of cache (e.g., 'extract', 'query', 'keywords')
        hash_value: Hash value from compute_args_hash

    Returns:
        str: Flattened cache key
    """
    return f"{mode}:{cache_type}:{hash_value}"

```

缓存没有 TTL：源码中找不到 expire、淘汰周期或过期时间戳字段，缓存条目持久占用存储。清理只能走两条路径：一是进程内 `aclear_cache` / `aclear_query_cache` 这类清缓存接口，二是 `lightrag/tools/` 下的缓存回收与清理工具（如 `gc_llm_cache.py`、`clean_llm_query_cache.py`、`clear_storage.py`）。查询侧若携带会话历史，答案缓存完全旁路：历史消息只进入 LLM 上下文，不参与检索，也不作为缓存命中依据。

workspace 字段在 `lightrag.py` 中以 `default_factory` 读取 `WORKSPACE` 环境变量，未设置时为空串，空串即默认隔离域。命名空间在 `namespace.py` 固定：KV 侧有 full_docs、text_chunks、llm_response_cache、full_entities、full_relations、entity_chunks、relation_chunks、chunk_kg_refs；向量侧有 entities、relationships、chunks；图侧为 chunk_entity_relation；状态侧为 doc_status；配置侧单独持有服务端与各工作区配置。不同 workspace 的数据按这套命名空间隔离，环境变量中另有各后端 `*_WORKSPACE` 强制容器名覆盖。

配置存储自身另有启动锚点约束：JSON 后端把工作区快照固定在 `WORKING_DIR/<workspace>/kv_workspace_config.json`，启动时读取锚点绑定后端类型与 UUID，已有被接纳的后端保留原配置容器；换后端或换工作区时，旧配置不会被新链路误读。这与第 19 章配置存储独立类别、Redis 排除、禁止向量后端担任的口径一脉相承：配置必须在向量存储初始化之前可读，因此它的容器选择不受向量配置影响。

已废弃的 `embedding_cache_config` 字段需要单独说明：相似度答案缓存已移除，该字段仅为向后兼容保留，`enabled=True` 在构造时发 `UserWarning`，不改变任何行为；不要把它误当成 LLM 响应缓存的开关。关键词抽取的 JSON 模式字段 `keyword_extraction_json_mode` 默认 `auto`，provider 拒绝该字段时同 prompt 不带 response_format 重试一次。

mini 侧 `Config` 把工作区、分块策略、分块大小、重叠、gleaning、并发口径、实体类型与角色模型映射集中在一个数据类；`validate` 检查分块大小为正、重叠小于大小、gleaning 非负、并发为正、工作区非空；`from_dict` 先挑出未知键，有未知键即抛 `unknown config key: <键名>`。

**`mini_lightrag/config.py · 第 40–66 行`（mini 内核）**

```python
class Config:
    """引擎配置。

    Attributes:
        workspace: 工作区名称（多租户 / 多项目隔离用）。
        chunk_strategy: 分块策略（见 ``chunker.STRATEGIES``）。
        chunk_size: 分块大小。
        chunk_overlap: 分块重叠。
        gleaning: 抽取补抽轮次。
        max_async: 并发上限（mini 不实际并发，仅记账口径）。
        entity_types: 候选实体类型。
        role_models: 角色 → 模型标签映射。
    """

    workspace: str = "default"
    chunk_strategy: str = "fix"
    chunk_size: int = 1200
    chunk_overlap: int = 100
    gleaning: int = 1
    max_async: int = MAX_ASYNC
    entity_types: List[str] = field(default_factory=lambda: list(ENTITY_TYPES))
    role_models: Dict[str, str] = field(default_factory=dict)

    def validate(self) -> None:
        """校验取值合法性，失败抛 ``ValidationError``（固定文案口径）。"""
        if self.chunk_size <= 0:
            raise ValidationError("chunk_size must be positive")
```

mini 的 `LLMCache` 用提示词 SHA-256 摘要作键，`get` 命中累加 `hits`、未命中累加 `misses`，`put` 同键覆盖，`size` 返回条目数；快照输出 `hits/misses/size`。它不写盘、不分类型、不带历史旁路逻辑，只演示哈希缓存的命中计数口径。

**`mini_lightrag/kv.py · 第 78–100 行`（mini 内核）**

```python
class LLMCache:
    """Prompt 哈希 → 响应的确定性缓存（对应真实侧 LLM 缓存层）。"""

    def __init__(self) -> None:
        self._store: Dict[str, str] = {}
        self.hits: int = 0
        self.misses: int = 0

    @staticmethod
    def _hash(prompt: str) -> str:
        return hashlib.sha256(prompt.encode("utf-8")).hexdigest()

    def get(self, prompt: str) -> Optional[str]:
        """读缓存；命中累加 ``hits``，未命中累加 ``misses``。"""
        key = self._hash(prompt)
        if key in self._store:
            self.hits += 1
            return self._store[key]
        self.misses += 1
        return None

    def put(self, prompt: str, response: str) -> None:
        """写入缓存（同键覆盖）。"""
```

### 四、动手验证

对应 demo 为 `demos/demo_20_config_cache.py`，快照为 `outputs/expected/demo_20_config_cache.txt`。运行命令：

```
python demos/run_all.py --check --only demo_20_config_cache
```

快照实测要点：默认配置字段一览；未知键与非法 overlap 两条固定错误文案；两个 workspace 各导入一篇文档，状态统计互不影响；同一 prompt 二次访问命中缓存，哈希前缀与命中计数打印。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 默认配置 | `chunk_size: 1200`、`chunk_overlap: 100`、`chunk_strategy: "fix"`、`gleaning: 1`、`max_async: 4`、`workspace: "default"` | 角色模型映射默认为空字典 |
| 未知键拒绝 | `{"code": "validation_error", "message": "unknown config key: nonexistent_key"}` | `from_dict` 先挑未知键再构造 |
| 非法重叠拒绝 | `{"code": "validation_error", "message": "overlap must be smaller than chunk_size"}` | overlap 不小于 chunk_size 即拒绝 |
| 合法配置 | `valid_config_workspace: "ws-x"`；`chunk_size: 800`、`chunk_overlap: 100`、`gleaning: 1` | 显式字段覆盖默认值 |
| 工作区隔离 | `ws_a` processed 1、`ws_b` processed 1；`isolation_ok: true`；`ws_a_ids: ["doc-a"]`、`ws_b_ids: ["doc-b"]` | 两引擎状态互不影响 |
| 缓存命中 | 首次 `{"hit": null}`；第二、三次 `{"hit": "cached-response"}` / `{"hit": "cached-response-2"}`；`hits: 2`、`misses: 2`、`size: 2` | 键取 SHA-256 全量摘要 |
| 缓存口径 | `cache_ttl: 真实侧 LLM 响应缓存无 TTL、无 expire；清理走 gc/clean 工具与清缓存接口` | 示例行 false 不是默认值 |

快照里两条错误文案对应 mini 校验的两道闸门：先挑未知键，再过取值合法性；工作区隔离用两个独立引擎分别导入 `doc-a`、`doc-b`，状态表互不可见，`isolation_ok` 为真。缓存部分要注意计数口径：首次访问未命中记 miss，同一 prompt 二次访问命中记 hit，第三次换了响应内容仍是同键覆盖，因此快照中 hits 2、misses 2、size 2，而不是 size 3。真实侧缓存键还带 mode 与 cache_type 两段，mini 这里只取提示词全量哈希，段区分是简化项。

小实验（不改快照）：把 `Config` 的 `workspace` 置空串，观察校验是否按「工作区非空」拒绝；对照真实侧空串作为默认隔离域的口径，理解 mini 这里收紧了校验。另可连续三次访问同一 prompt，核对 hits/misses 与 size 的累加规则，再尝试在答案中混入历史消息，对照真实侧「历史旁路答案缓存」的口径。

### 五、自测题与答案

1. 四个 LLM 角色的注册键与环境变量前缀分别是什么？未配置某角色时如何回落？
答：注册键小写 `extract/keyword/query/vlm`，env 前缀大写 `EXTRACT/KEYWORD/QUERY/VLM`；某角色未单独配置时回落基础 `llm_model_func`。证据：`lightrag/llm_roles.py#L63-L69`。

2. LLM 响应缓存键的格式是什么？源码中是否存在 TTL 或到期淘汰？
答：扁平格式 `{mode}:{cache_type}:{hash}`，由 `generate_cache_key` 生成、`parse_cache_key` 按冒号切两段还原；源码无 TTL、无 expire、无淘汰周期，清理走清缓存接口与 gc/clean 工具。证据：`lightrag/utils.py#L1445-L1457`。

3. 查询缓存与抽取缓存的真实默认值是什么？为什么 env.example 示例行写成 false 不能当作默认值？
答：dataclass 真实默认 `enable_llm_cache=True`、`enable_llm_cache_for_entity_extract=True`；`env.example` 示例行 `ENABLE_LLM_CACHE=false` 只是示例值，注释说明默认 true、流式永久禁用，抽取缓存示例行注释默认 true。证据：`lightrag/lightrag.py#L1311-L1314`、`env.example#L263-L270`。

4. 携带会话历史时答案缓存为什么旁路？历史消息在检索链路中扮演什么角色？
答：带 conversation_history 时答案缓存完全旁路，历史只进入 LLM 上下文、不参与检索，因此同一问题带不同历史不会命中旧答案。证据：`lightrag/operate.py#L5369-L5397`、`lightrag/base.py` 查询模式定义。

5. mini `Config.from_dict` 对未知键与非法 overlap 分别抛什么文案？mini 缓存在持久化上与真实侧有何差别？
答：未知键抛 `ValidationError: unknown config key: <键名>`，非法 overlap 抛 `ValidationError: overlap must be smaller than chunk_size`；mini `LLMCache` 是内存哈希表，不写盘、不分类型、无历史旁路，真实侧缓存可落 PG/Mongo/Redis 等后端并经工具回收。证据：`mini_lightrag/config.py#L76-L96`、`mini_lightrag/kv.py#L78-L100`。

## 第 21 章 可观测与成本：抽取 token、重试、进度

### 一、本章目标与前置

读完本章应当能够：说清真实侧轻量指标体系的构成——`pipeline_metrics.py` 固定四个计数器与四个时长摘要，指标名未知时丢弃并告警，指标失败不致命；背出三类调用超时默认值：LLM 240 秒、embedding 30 秒、rerank 30 秒；列出调度并发基线：`MAX_ASYNC=4`、`MAX_PARALLEL_INSERT=3`、`EMBEDDING_FUNC_MAX_ASYNC=8`；讲清 transient 状态码与重试预算的判定口径，以及进度事件如何写入状态历史环；说明 mini 的 Metrics 计数器、直方图与五类事件分别对应真实侧哪些观测位置。

前置知识：第 3 章抽取坏 JSON 的本地修复路径，第 18 章 API 服务与作业状态，第 20 章缓存开关对重复调用成本的影响。本章假定读者理解计数器、直方图、事件流三类最基础的指标语义，也理解异步并发下节流与重试的基本概念。

可观测口径上要先划清边界：真实侧不维护一套重指标系统，`pipeline_metrics.py` 只暴露少量固定计数器与时长摘要，`api/metrics.py` 再把文档状态计数与队列统计经 `/metrics` 导出。指标失败被设计为 never fatal：未知指标名丢弃并记 warning，记录过程中抛异常只记 debug，不拖垮主链路。embedding 用量收集只报告不调限额，观测比例不回写切分策略。

重试层面，HTTP 重试只对瞬时状态码 `408/409/429` 与 `5xx` 服务端错误、以及连接失败进入 tenacity 判定；`TRANSIENT_MAX_ATTEMPTS=3`，从响应头解析 `retry_after` 并做退避；预算超限、额度不足类 429 不重试。进度事件经 `PipelineStatusLogger` 写入 `pipeline_status["latest_message"]` 与历史环，锁保护并发写。

可观测体系要回答三类问题：一次抽取与一次查询各花了多少 token 与调用次数，哪一步失败并重试了几次，当前文档处理到哪个阶段、队列积压多少。对应到代码，成本由 LLM 客户端与 embedding 用量收集器上报，重试由客户端退避层计数，进度由状态日志与历史环记录，队列积压由文档状态统计与作业接口汇总。设计上指标通道与业务通道解耦：指标采集本身不允许成为业务故障源，因此未知指标名丢弃、记录异常吞掉降级，是这条原则的直接体现。

embedding 用量对账另有一组常量口径：判定窗口、上下浮动比例、劣化倍数与抽样间隔固定在用量收集器模块内；收集器只把 provider 上报的 prompt tokens 记下来对账，不据此拒绝调用，也不把观测比例回写到切分策略或模型选择上。观测数据用于事后复盘成本与质量，不参与在线决策。

成本在抽取与查询两段分别累积：抽取段按角色（实体关系抽取、关键词、摘要、视觉描述）记录 LLM 调用次数与 prompt/response token；查询段记录一次查询命中的实体、关系、chunk 数量与上下文 token 估算。两类成本对应不同的优化方向：抽取段成本由文档量、切分粒度与 gleaning 轮次决定，查询段成本由模式、召回条目数与上下文长度决定。快照中的 token 估算是 mini 按字符近似的口径，真实 token 数以模型 provider 上报为准。

重试与超时是可观测的另一半：瞬时失败重试次数进入事件记录，永久失败直接上抛到文档状态链路；超时按调用类型分开配置，慢调用不挤占其他角色的并发槽位。进度事件把处理阶段与百分比落到状态历史，重启后可据此判断文档卡在哪一步，不必重跑整条流水线。

mini 侧把指标收进内存字典与事件列表：计数器累加、直方图存样本、事件按序号追加；`max_async` 只是配置口径记账，不起协程、不并发。本章 demo 覆盖导入后计数、一次查询的成本记账、失败到重试成功的事件链三段。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| pipeline_metrics | 真实侧固定计数器与时长摘要模块，未知指标名丢弃告警，失败不致命 | 真实 `lightrag/pipeline_metrics.py` |
| 计数器 | 四个固定项：freeze_rejects/auto_rescan_rearms/manual_reset_docs/manual_reset_pages | 真实 `lightrag/pipeline_metrics.py` |
| 时长摘要 | 四个固定项：调度页、活跃计数、手动排空、手动重置，记 count/total/max/last | 真实 `lightrag/pipeline_metrics.py` |
| 超时默认 | LLM 240s、embedding 30s、rerank 30s，rerank 并发回落基础 MAX_ASYNC | 真实 `lightrag/constants.py` |
| 并发基线 | MAX_ASYNC=4、MAX_PARALLEL_INSERT=3、EMBEDDING_FUNC_MAX_ASYNC=8 | 真实 `lightrag/constants.py` |
| transient 重试 | 408/409/429 与 5xx、连接失败进 tenacity 判定，最大 3 次，按 retry_after 退避 | 真实 `lightrag/llm/_aiohttp_retry.py` |
| 进度事件 | 文档处理阶段与百分比事件，写入状态历史环，锁保护并发写 | 真实 `lightrag/operate.py` |
| mini Metrics | 内存计数器、直方图与事件流，事件类型 extraction/retry/progress/query/delete | mini `mini_lightrag/observability.py` |

### 三、真实源码逐段讲解

先看固定指标清单。`pipeline_metrics.py` 的 `_COUNTERS` 固定四个：`freeze_rejects`（冻结期拒绝数）、`auto_rescan_rearms`（脏标志重新武装次数）、`manual_reset_docs`（手动重置文档数）、`manual_reset_pages`（重置页数）；`_DURATIONS` 固定四个：`scheduling_page_seconds`（一次状态扫描页）、`active_count_seconds`（一次活跃文档计数）、`manual_drain_seconds`（排空到空闲窗口）、`manual_reset_seconds`（排他重置窗口）。

**`lightrag/pipeline_metrics.py · 第 43–80 行`（真实源码）**

```python
# handful during a reset is normal; a steadily climbing number means clients are
# retrying into a freeze that is not ending.
FREEZE_REJECTS = "freeze_rejects"
# Auto-rescan dirty flag re-armed: a processing request that could not name doc
# ids (busy-refused, partial commit, recovery). Each one costs a later strict
# sweep, so a high rate explains sweep load that no upload seems to account for.
AUTO_RESCAN_REARMS = "auto_rescan_rearms"
# Documents moved FAILED→PENDING by an exclusive reset, and the pages it took.
MANUAL_RESET_DOCS = "manual_reset_docs"
MANUAL_RESET_PAGES = "manual_reset_pages"

_COUNTERS: tuple[str, ...] = (
    FREEZE_REJECTS,
    AUTO_RESCAN_REARMS,
    MANUAL_RESET_DOCS,
    MANUAL_RESET_PAGES,
)

# --- duration summaries ---------------------------------------------------
# One keyset page of the doc_status sweep (query + projection).
SCHEDULING_PAGE_SECONDS = "scheduling_page_seconds"
# One strict active-document count, taken per admission decision.
ACTIVE_COUNT_SECONDS = "active_count_seconds"
# DRAIN_TO_IDLE: from freezing ingress to confirmed quiescence. This is the
# window during which uploads are refused, so it is the one an operator feels.
MANUAL_DRAIN_SECONDS = "manual_drain_seconds"
# EXCLUSIVE_RESET: the paged FAILED→PENDING rewrite, with no worker running.
MANUAL_RESET_SECONDS = "manual_reset_seconds"

_DURATIONS: tuple[str, ...] = (
    SCHEDULING_PAGE_SECONDS,
    ACTIVE_COUNT_SECONDS,
    MANUAL_DRAIN_SECONDS,
    MANUAL_RESET_SECONDS,
)

_lock = threading.Lock()
_counters: Dict[str, int] = {name: 0 for name in _COUNTERS}
```

`increment` 与 `observe` 的容错设计一致：指标名不在声明清单内时记 warning 并直接返回；记录过程中抛异常被捕获，只记 debug，指标失败永不致命。时长摘要每项记 count、total、max、last，不计算百分位。`/metrics` 端点抓取时从 `/health` 同源读数，标签有界，单源失败不抹除整次 scrape。

超时与并发默认值集中在 `constants.py`。LLM 超时 240 秒，embedding 超时 30 秒，rerank 超时 30 秒；rerank 并发未配置时回落基础 `DEFAULT_MAX_ASYNC`。调度并发基线为 `DEFAULT_MAX_ASYNC=4`、`DEFAULT_MAX_PARALLEL_INSERT=3`，embedding 函数并发 `EMBEDDING_FUNC_MAX_ASYNC=8`；另有并行分析 5、原生解析 5、MinerU 1、Docling 1 等并行度常量。

**`lightrag/constants.py · 第 841–848 行`（真实源码）**

```python
DEFAULT_LLM_TIMEOUT = 240
DEFAULT_EMBEDDING_TIMEOUT = 30

# Rerank async / timeout defaults
# Concurrency falls back to base MAX_ASYNC_LLM when env unset; timeout has its own
# default since reranker calls are typically much faster than full LLM generation.
DEFAULT_RERANK_MAX_ASYNC = DEFAULT_MAX_ASYNC
DEFAULT_RERANK_TIMEOUT = 30
```

重试判定在 LLM 客户端层。`TRANSIENT_STATUS_CODES` 冻结 `{408, 409, 429}`，谓词在此集合之外另把状态码 ≥500 的 `5xx` 服务端错误纳入瞬时重试；这些状态与连接失败进入 tenacity 重试；`TRANSIENT_MAX_ATTEMPTS=3`，`retry_after_from_headers` 解析响应头退避值，`rate_limit_backoff` 计算等待；预算超限或额度不足类 429 判定为永久限流，不进入重试。embedding 用量由 `UsageCollector` 收集单次调用 provider 上报的 prompt tokens，`EmbeddingFunc` 用法上报经 `usage_monitor.collecting()` 包裹，异常跳过记 debug；收集器只对账报告，不做限额拒绝，观测比例也不回写切分策略。

重试分层要看清两类失败：瞬时网络抖动、并发冲突与可恢复的 429 走退避重试；模型额度耗尽、内容策略拒绝与参数错误属于永久失败，重试只会放大成本。退避节奏由响应头 `retry_after` 与退避函数共同决定，最大尝试次数固定，超过后错误上抛到文档状态链路落 FAILED。并发侧各角色与各阶段有独立并行度：LLM 并发、插入并行、embedding 并发、并行分析与解析并行度分别配置，互不挤占；超时按调用类型分开，LLM 长超时、embedding 与 rerank 短超时，避免慢调用拖垮整条流水线。

进度链路由 `PipelineStatusLogger` 与 `append_pipeline_history` 承担：事件写入 `pipeline_status["latest_message"]` 并追加到历史环，历史环容量固定，超出丢弃最旧行；并发写由锁保护。API 侧 `/metrics` 与 `/health` 同源输出文档状态计数与队列统计，供运维观察积压与失败。

指标端点的抓取口径有两点设计取舍：一是标签有界，计数器与摘要的键固定在声明清单内，不允许调用方自由拼标签，避免高基数标签打爆时序库；二是单源失败不抹除整次 scrape，某个状态计数取不到时只缺该项，其余指标照常输出。`/health` 与 `/metrics` 同源读数，避免健康检查与指标面板看到两套不一致的状态。

mini 侧事件类型常量对应真实侧的观测类别：`EVENT_EXTRACTION`、`EVENT_RETRY`、`EVENT_PROGRESS`、`EVENT_QUERY`、`EVENT_DELETE`。`Metrics` 持有 `counters` 字典、`histogram` 字典与 `events` 列表，事件序号在引擎内递增。

**`mini_lightrag/observability.py · 第 20–24 行`（mini 内核）**

```python
EVENT_EXTRACTION = "extraction"
EVENT_RETRY = "retry"
EVENT_PROGRESS = "progress"
EVENT_QUERY = "query"
EVENT_DELETE = "delete"
```

`incr` 累加计数器，`observe` 追加直方图样本，`record` 记录一条事件并返回带序号的事件对象，`set_progress` 记录进度百分比并裁剪到 0–100；`snapshot` 把计数器与直方图按键排序输出，事件保留记录顺序。

**`mini_lightrag/observability.py · 第 44–72 行`（mini 内核）**

```python
class Metrics:
    """内存指标收集器：计数器、直方图、事件流。"""

    def __init__(self) -> None:
        self.counters: Dict[str, int] = {}
        self.histogram: Dict[str, List[float]] = {}
        self.events: List[ProgressEvent] = []
        self._event_seq: int = 0

    def incr(self, name: str, value: int = 1) -> None:
        """计数器累加。"""
        self.counters[name] = self.counters.get(name, 0) + value

    def observe(self, name: str, value: float) -> None:
        """记录一个直方图样本（token 延迟 / 分数等）。"""
        self.histogram.setdefault(name, []).append(float(value))

    def record(self, event_type: str, doc_id: Optional[str] = None, **payload: Any) -> ProgressEvent:
        """记录一条事件，返回事件对象（含递增序号）。"""
        self._event_seq += 1
        # 事件进入列表后可被快照读取。
        event = ProgressEvent(
            event_type=event_type,
            doc_id=doc_id,
            payload=dict(payload),
            seq=self._event_seq,
        )
        self.events.append(event)
        return event
```

mini 的成本记账由 `ScriptedLLM` 完成：按角色记录 calls 与 prompt/response token 估算，查询侧再累加实体/关系/chunk 命中数与上下文 token 估算。注意 mini 用中文单字、其余四字符的近似估算，不接 tiktoken，数值不可与真实 token 数直接比较；并发字段只参与快照展示，不产生真实协程调度。

mini 事件流对应真实侧进度与重试观测：`extraction` 记抽取尝试，`retry` 记重试动作，`progress` 记阶段百分比，`query` 记一次查询，`delete` 记删除动作；序号在引擎内单调递增，快照保留记录顺序。真实侧进度历史是固定容量环，mini 事件列表只追加不淘汰；真实侧 `/metrics` 导出固定计数器与摘要，mini 快照把计数器、直方图样本与事件列表一并序列化。两套实现的对应关系是观测位置与事件类别，不是数值口径。

### 四、动手验证

对应 demo 为 `demos/demo_21_observability_cost.py`，快照为 `outputs/expected/demo_21_observability_cost.txt`。运行命令：

```
python demos/run_all.py --check --only demo_21_observability_cost
```

快照实测要点：导入后四个待处理与四个已处理计数；抽取角色四次调用的 token 记账；一次 mix 查询的命中与成本；坏 JSON 失败转 FAILED、手工事件记录、删除后重试成功的事件链；超时与并发热门常量为静态口径。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 导入计数 | `documents_pending: 4`、`documents_processed: 4` | 计数器按文档状态推进累加 |
| 抽取记账 | `calls: 4`、`prompt_tokens: 682`、`response_tokens: 896`；`extract` 路由 4 次，keywords/query/vlm 为 0 | 脚本化 LLM 只记账不推理 |
| 查询成本 | `entities_hit: 3`、`relations_hit: 7`、`chunks_hit: 0`、`llm_calls: 1`、`prompt_tokens: 943`、`response_tokens: 39`；上下文估算 `286`、`context_dropped: 0` | mix 模式上下文受 top_k 与预算二次裁剪 |
| 失败记录 | `{"code": "extraction_error", "message": "invalid extraction json: unrecognized record format"}`；状态 `failed`，错误文案保留 | 抽取产物解析失败落 FAILED |
| 重试事件 | 事件 1 `extraction` attempt 1；事件 2 `retry` attempt 1；事件 3 `progress` 100% 阶段 `retry-extract` | 序号递增，事件类型齐全 |
| 恢复结果 | 重试后 `status: processed`、`error: null`；`retry_attempts: 1`；`final_success_count: 1` | 先删失败记录再重插成功 |
| 静态口径 | 超时 `llm 240 / embedding 30 / rerank 30`；并发 `max_async 4 / max_parallel_insert 3 / embedding_func_max_async 8` | 真实侧常量，非 mini 运行结果 |

快照三段记录对应三种观测位置：导入计数是文档状态计数器，抽取记账是角色 LLM 调用与 token 估算，失败重试链是事件流。注意快照中 `documents_pending: 4` 与 `documents_processed: 4` 是先后两批计数，不是同时在队；查询成本里 `chunks_hit: 0` 是 mix 上下文经 top_k 与预算二次裁剪后的结果，不代表 naive chunk 召回为空。事件链三条依次为抽取尝试、重试动作、重试进度 100%，序号与阶段一一对应；静态超时与并发热门常量是真实侧源码口径，不是 mini 运行测出来的数值。

小实验（不改快照）：在 mini 引擎上再触发一次抽取失败，观察事件列表中 `retry` 与 `progress` 的序号衔接；对照真实侧 `TRANSIENT_MAX_ATTEMPTS=3`，理解 mini 当前只演示单轮手工重试，不实现指数退避与永久限流判定。另可核对直方图样本在二次查询后的均值与最大值变化。

### 五、自测题与答案

1. `pipeline_metrics.py` 固定哪四个计数器与四个时长摘要？未知指标名如何处理？
答：计数器为 freeze_rejects/auto_rescan_rearms/manual_reset_docs/manual_reset_pages；时长摘要为 scheduling_page_seconds/active_count_seconds/manual_drain_seconds/manual_reset_seconds；未知指标名记 warning 后丢弃，指标失败不致命。证据：`lightrag/pipeline_metrics.py#L43-L80`。

2. 三类调用的超时默认值与调度并发基线分别是多少？
答：LLM 240s、embedding 30s、rerank 30s；并发基线 MAX_ASYNC=4、MAX_PARALLEL_INSERT=3、EMBEDDING_FUNC_MAX_ASYNC=8。证据：`lightrag/constants.py#L841-L848`、`L113-L114`、`L827`。

3. 哪些 HTTP 状态码进入 transient 重试？预算超限类 429 为什么不重试？
答：408/409/429 与 5xx（状态码 ≥500）服务端错误、以及连接失败进入 tenacity 判定，最大 3 次并按 retry_after 退避；预算超限、额度不足类 429 被识别为永久限流，不再重试。证据：`lightrag/llm/_aiohttp_retry.py#L23-L23`、`lightrag/llm/_aiohttp_retry.py#L47-L47`、`lightrag/llm/_rate_limit_retry.py#L39-L82`。

4. 真实侧进度事件写入哪里？并发写如何保护？
答：事件写入 `pipeline_status["latest_message"]` 与历史环，历史环容量固定、超出丢弃最旧行；并发写由锁保护。证据：`lightrag/operate.py#L1334-L1400`。

5. mini Metrics 有哪五类事件？它与真实侧在成本记账和并发上的边界是什么？
答：事件为 extraction/retry/progress/query/delete；mini 用内存字典与事件列表，token 按中文单字、其余四字符近似估算，`max_async` 仅记账不起协程，不接 tiktoken、不产生真实并发调度。证据：`mini_lightrag/observability.py#L20-L110`。

## 第 22 章 图构建评测：抽取准确率、覆盖、重复率

### 一、本章目标与前置

读完本章应当能够：先把诚实口径讲在前面——真实 LightRAG 仓库内没有图构建抽取 precision/recall/覆盖率/重复率这类指标函数，`evaluation/` 子包只有 RAGAS 答案质量、离线 oracle 召回、配对 run 对比三类脚本；说清真实侧四个 RAGAS 指标名及其由外部库打分的边界；在 mini 教学评测里写出 precision、recall、F1、coverage、duplicate_rate 五个指标的集合口径定义，并能用金标准与预测结果手算本章快照中的数值；区分实体重复与关系重复在重复率统计上的口径差别。

前置知识：第 3 章实体关系抽取产物结构，第 4 章名称规范化与归并去重，第 21 章指标记账思路。本章假定读者理解集合精确率、召回率与 F1 的基本公式，也理解「金标准人工标注 + 预测结果对照」的评测流程。

本章必须反复强调的边界：`eval_rag_quality.py` 的 faithfulness、answer_relevance、context_recall、context_precision 由外部 RAGAS 库打分，仓库内没有自研忠实度判定实现；`offline_retrieval_check.py` 按 IDF 与词覆盖做 oracle 召回审计；`compare_eval_runs.py` 比对两份导出 run 的成功记录与指标值。图构建侧的实体/关系质量评测在本仓库内没有独立指标函数，本章 mini 的 `extraction_report` 是教学自造的确定性集合指标，不得反写为真实仓库能力。

mini 评测以固定语料的金标准为基准：金标准 13 个实体、11 条关系；预测结果构造为删 2 个实体、增 1 个错实体、实体重复 1 次、关系重复 1 条。gold-vs-gold 对照全 1.0 作为基线，预测对照产出实体 P/R/F1、关系 P/R/F1、覆盖与重复率。

图构建评测要回答的问题是：抽取链路从原文里捞出的实体与关系，和人工标注的金标准相比，漏了多少、错了多少、重复了多少。生产环境做这套评测需要外部标注集支撑：先人工标注一批文档的实体与关系，再把模型抽取结果与标注集按名称与端点对齐，最后按集合口径统计。仓库内不自带标注集，也不内置这套指标函数，因此本章把指标定义与手算过程放在 mini 教学实现里演示；真实项目若要评估图谱质量，需要自行准备标注集并在外部评测层计算。

指标选择上要区分两类缺陷：漏抽（金标准有、预测没有）拉低召回，错抽（预测有、金标准没有）拉低精确率；重复条目不增加集合命中，只抬高重复率。F1 把 P 与 R 合并成一个分数，coverage 把实体与关系合并统计整体覆盖，重复率单独衡量归并前去重效果。四类缺陷在图谱上的后果不同：漏抽导致查询缺证据，错抽引入噪声关系，重复条目撑大画像与向量冗余。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 精确率 P | 命中数 / 预测集合大小，预测出的实体关系中有多少正确 | mini `mini_lightrag/eval.py` |
| 召回率 R | 命中数 / 金标准集合大小，金标准中有多少被预测出来 | mini `mini_lightrag/eval.py` |
| F1 | P 与 R 的调和平均，P、R 均为 0 时记 0 | mini `mini_lightrag/eval.py` |
| coverage | 金标准实体与关系被预测命中的比例，按实体加关系总命中除以总数 | mini `mini_lightrag/eval.py` |
| duplicate_rate | 预测实体原始列表相对去重后集合的重复比例，关系重复在集合口径下不计入 | mini `mini_lightrag/eval.py` |
| RAGAS 指标 | faithfulness/answer_relevance/context_recall/context_precision，由外部 RAGAS 库打分 | 真实 `lightrag/evaluation/eval_rag_quality.py` |
| 离线 oracle 召回 | 问题→期望文档名集合，按词覆盖打分审计 recall@k | 真实 `lightrag/evaluation/offline_retrieval_check.py` |
| 配对 run 对比 | 两份导出 run 按成功记录与指标名抽取后逐项比对 | 真实 `lightrag/evaluation/compare_eval_runs.py` |

### 三、真实源码逐段讲解

先确认真实侧评测子包的边界。`evaluation/` 目录共三个评测脚本加一个包初始化文件：`eval_rag_quality.py` 对接 RAGAS 做答案质量打分，`offline_retrieval_check.py` 做离线 oracle 召回审计，`compare_eval_runs.py` 做两次导出 run 的配对对比，`__init__.py` 懒加载导出 `RAGEvaluator`，避免 ragas 未安装时导入报错。测试目录也只有三个对应测试文件覆盖这三脚本，图谱质量评测在仓库内无独立指标函数。

RAGAS 指标名在 `eval_rag_quality.py` 中固定为四个字符串，结果行按这四个键读取分数，缺省记 0；分数来自外部 RAGAS 库，仓库内不实现忠实度判定模型。

**`lightrag/evaluation/eval_rag_quality.py · 第 162–165 行`（真实源码）**

```python
    "faithfulness",
    "answer_relevance",
    "context_recall",
    "context_precision",
```

`offline_retrieval_check.py` 的加载器读取数据集、oracle 与文档目录；审计样本按 IDF 加词覆盖打分排序，oracle 缺条目抛 `ValueError`；CLI 提供 `--dataset/--docs-dir/--oracle/--top-k`（默认 2）、`--strict`、`--diagnostics`，strict 模式要求全 recall@k 否则退出码 1。`compare_eval_runs.py` 先判定成功记录、抽取指标名与指标值，再比对两份导出 run 的差异。这些脚本都不产出实体/关系级别的 P/R/F1。

四个 RAGAS 指标各有定位：faithfulness 衡量答案论断是否被上下文支撑，answer_relevance 衡量答案与问题的相关程度，context_recall 衡量金标准答案所需上下文是否被召回，context_precision 衡量召回上下文中相关条目的占比。样例数据集 `sample_dataset.json` 含 6 条 question、ground_truth 与 project 字段，离线 oracle 文件是问题到期望文档名集合的映射；打分依赖外部 RAGAS 库与可访问的模型接口，仓库内只提供请求组织、结果落盘与对比脚本。

评测分层要和图谱构建阶段对齐：图谱质量发生在抽取与归并阶段，评测对象是实体名、关系端点及其类型；答案质量发生在检索与生成阶段，评测对象是答案、问题、上下文与金标准答案。两者指标不能混用——图谱侧的错实体不会直接拉低答案忠实度，答案侧的上下文无关也不会反映为图谱重复率。生产中两层评测分别准备标注集：图谱侧标注实体与关系，答案侧准备问题、金标准答案与期望文档集合，再由对应脚本或外部库打分。

mini 侧 `precision_recall` 按集合口径实现：预测为空或金标准为空时 P、R 均记 0，否则命中数除以预测大小得 P、除以金标准大小得 R；`f1_score` 在 P、R 均为 0 时记 0，否则按调和平均四舍五入到 6 位。

**`mini_lightrag/eval.py · 第 50–113 行`（mini 内核）**

```python
def precision_recall(gold: Set[Any], pred: Set[Any]) -> Tuple[float, float]:
    """精确率 / 召回率（集合口径，空集合召回记 0）。"""
    if not pred:
        return 0.0, 0.0
    if not gold:
        return 0.0, 0.0
    hit = len(gold & pred)
    return hit / len(pred), hit / len(gold)


def f1_score(precision: float, recall: float) -> float:
    """F1（P、R 均为 0 时记 0）。"""
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 6)


def entity_names(items: Sequence[Any]) -> Set[str]:
    """公开包装：实体名集合（小写、去空）。"""
    return _entity_names(items)


def relation_keys(items: Sequence[Any]) -> Set[Tuple[str, str]]:
    """公开包装：关系端点集合。"""
    return _relation_keys(items)


def extraction_report(gold: Dict[str, Any], pred: Dict[str, Any]) -> Dict[str, float]:
    """抽取质量报告：实体 / 关系的 P、R、F1、覆盖、重复率。

    Args:
        gold: ``{"entities": [...], "relations": [...]}`` 金标准。
        pred: 同结构预测结果。

    Returns:
        含 ``entity_precision/recall/f1``、``relation_precision/recall/f1``、
        ``coverage``（金标准被预测覆盖比例）、``duplicate_rate``（预测重复率）。
    """
    gold_ent = _entity_names(gold.get("entities", []))
    pred_ent = _entity_names(pred.get("entities", []))
    gold_rel = _relation_keys(gold.get("relations", []))
    pred_rel = _relation_keys(pred.get("relations", []))

    ent_p, ent_r = precision_recall(gold_ent, pred_ent)
    rel_p, rel_r = precision_recall(gold_rel, pred_rel)

    total_gold = len(gold_ent) + len(gold_rel)
    total_hit = len(gold_ent & pred_ent) + len(gold_rel & pred_rel)
    coverage = round(total_hit / total_gold, 6) if total_gold else 0.0

    pred_ent_raw = list(_entity_names_raw(pred.get("entities", [])))
    duplicate_rate = (
        round((len(pred_ent_raw) - len(set(pred_ent_raw))) / len(pred_ent_raw), 6)
        if pred_ent_raw
        else 0.0
    )

    return {
        "entity_precision": round(ent_p, 6),
        "entity_recall": round(ent_r, 6),
        "entity_f1": f1_score(ent_p, ent_r),
        "relation_precision": round(rel_p, 6),
        "relation_recall": round(rel_r, 6),
        "relation_f1": f1_score(rel_p, rel_r),
```

`extraction_report` 先把实体名、关系端点规整成集合：实体按小写去空名称，关系按 `(src, tgt)` 有序端点；分别算实体与关系的 P、R、F1；coverage 用实体加关系的总命中除以金标准实体加关系总数；duplicate_rate 用实体原始列表长度减去去重后集合长度，再除以原始列表长度。关系重复在集合口径下不计入重复率——快照备注明确这一点。

规整口径决定了指标对大小写、空白与端点顺序的敏感度：实体名先转小写、去首尾空白，关系端点组成有序二元组，因此同一实体的不同大小写写法在集合内视为同名；端点写反的关系在有序口径下判为未命中。空集合有显式兜底：预测为空或金标准为空时 P、R 记 0，避免除零；F1 在 P、R 均为 0 时记 0，其余按调和平均四舍五入 6 位。这些边界在 mini 内固定，真实侧若做名称规范化与实体对齐，对齐规则会比教学实现复杂。

用本章快照手算一遍：金标准实体 13、关系 11；预测实体原始 13 条，其中 1 条重复，去重后 12 个；漏掉 `信息部`、`陈思远` 两个实体，多了 `虚构零部件` 一个错实体，命中实体为 11。实体 P = 11/12 = 0.916667，实体 R = 11/13 = 0.846154，F1 = 2·P·R/(P+R) = 0.88。关系金标准 11 条，预测去重后 11 条全部命中，关系 P/R/F1 = 1.0。coverage = (11+11)/(13+11) = 22/24 = 0.916667；duplicate_rate = (13−12)/13 = 1/13 = 0.076923。

gold-vs-gold 对照用于校验指标实现：金标准与自身对照时实体、关系 P/R/F1 全 1.0，coverage 1.0，duplicate_rate 0.0。若基线出现非 1.0，说明集合规整或去重口径有偏差。

### 四、动手验证

对应 demo 为 `demos/demo_22_graph_eval.py`，快照为 `outputs/expected/demo_22_graph_eval.txt`。运行命令：

```
python demos/run_all.py --check --only demo_22_graph_eval
```

快照实测要点：先打印诚实口径声明；金标准计数；gold-vs-gold 基线全 1.0；预测对照报告含实体/关系 P/R/F1、coverage 与 duplicate_rate；漏掉与多出的实体逐项列出；真实侧脚本名与 RAGAS 指标名作为对照口径打印。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 诚实声明 | `真实 LightRAG 仓库无图构建抽取 precision/recall/重复率指标；本案例指标来自 mini_lightrag 教学评测` | 指标不得反写为真实仓库能力 |
| 金标准计数 | `entities: 13`、`relations: 11` | 固定语料抽取结果 |
| 基线对照 | `entity_precision/recall/f1: 1.0`、`relation_precision/recall/f1: 1.0`、`coverage: 1.0`、`duplicate_rate: 0.0` | gold-vs-gold 全 1.0 |
| 预测规模 | `entities: 13`、`relations: 12` | 实体重复 1 次、关系重复 1 条 |
| 实体指标 | `P: 0.916667`、`R: 0.846154`、`F1: 0.88` | 命中 11 / 预测 12 / 金标准 13 |
| 关系指标 | `precision: 1.0`、`recall: 1.0`、`f1: 1.0` | 去重后 11 条全命中 |
| 覆盖与重复 | `coverage: 0.916667`、`duplicate_rate: 0.076923` | 重复率按实体原始列表统计 |
| 漏掉/多出 | 漏掉 `信息部`、`陈思远`；多出 `虚构零部件` | 与集合差集一致 |
| 真实侧对照 | 脚本 `eval_rag_quality.py/offline_retrieval_check.py/compare_eval_runs.py`；RAGAS 指标 `faithfulness/answer_relevance/context_recall/context_precision` | 指标由外部 RAGAS 库计算 |

快照读表时先看基线再看预测：基线全 1.0 证明指标实现自身无偏差；预测对照中实体 P 高于 R，说明错抽少于漏抽，多出的 `虚构零部件` 压精确率，漏掉的 `信息部`、`陈思远` 压召回率。关系 P/R/F1 全 1.0 是因为去重后端点集合与金标准完全重合，那 1 条关系重复只影响重复率、不影响集合命中。coverage 0.916667 是实体加关系合并口径，duplicate_rate 0.076923 只按实体原始列表计算；表中漏掉与多出的实体名与集合差集逐项对应。

读表时还要注意口径边界：实体 P 分母是去重后预测实体数，不是原始条数；关系指标分母是去重后端点集合；coverage 的分子是实体命中加关系命中，分母是金标准实体加关系总数；重复率只统计实体原始列表，关系重复在集合口径下被忽略。快照里 `entities: 13`、`relations: 12` 是预测原始规模，与去重后参与 P/R 计算的集合大小不同，对照表必须结合差集列表一起读，不能只看单一分数。

小实验（不改快照）：把预测结果改成只漏实体、不加错实体，核对 P 与 R 如何分别变化；再把一条关系端点写反，观察关系集合口径是否判为未命中。对照真实侧离线 oracle 召回脚本，理解实体级 P/R 在生产中需要外部标注集支撑，仓库本身不提供这套标注与打分。

### 五、自测题与答案

1. 真实 LightRAG 仓库内是否有图构建抽取 precision/recall/重复率指标？`evaluation/` 子包实际包含哪三类脚本？
答：没有；子包仅 `eval_rag_quality.py`（RAGAS 答案质量）、`offline_retrieval_check.py`（离线 oracle 召回）、`compare_eval_runs.py`（配对 run 对比），仓库未实现实体/关系级抽取指标函数。证据：`lightrag/evaluation/` 目录实测。

2. 四个 RAGAS 指标名是什么？faithfulness 由谁计算？
答：`faithfulness`、`answer_relevance`、`context_recall`、`context_precision`；faithfulness 由外部 RAGAS 库打分，仓库内无自研忠实度判定函数。证据：`lightrag/evaluation/eval_rag_quality.py#L162-L165`。

3. 写出 precision、recall、F1、coverage、duplicate_rate 的集合口径定义。
答：P = 命中数/预测集合大小，R = 命中数/金标准集合大小，F1 = 2PR/(P+R)（P、R 均 0 记 0）；coverage =（实体命中+关系命中）/（金标准实体+关系总数）；duplicate_rate =（实体原始列表长度−去重集合长度）/原始列表长度，关系重复在集合口径下不计入。证据：`mini_lightrag/eval.py#L50-L113`。

4. 本章快照中实体 P=0.916667、R=0.846154 是如何手算出来的？
答：金标准实体 13，预测实体去重后 12，命中 11；P = 11/12 = 0.916667，R = 11/13 = 0.846154，F1 = 2·0.916667·0.846154/(0.916667+0.846154) = 0.88。证据：`outputs/expected/demo_22_graph_eval.txt` `pred_report`、`entity_pr_direct`。

5. duplicate_rate 0.076923 对应什么重复？关系重复为什么不在该指标内？
答：预测实体原始 13 条、去重 12 条，重复 1 次，(13−12)/13 = 0.076923；重复率按实体原始列表统计，关系重复在集合口径下不计入 duplicate_rate。证据：`mini_lightrag/eval.py#L95-L101`、快照 `duplicate_note`。

## 第 23 章 检索与端到端评测：五种模式对比、faithfulness

### 一、本章目标与前置

读完本章应当能够：说清真实侧评测脚本固定请求 `mode=mix`，仓库内没有五模式并排对比的 harness，模式对比需要在外部评测层按 mode 重复调用；区分四个 RAGAS 端到端指标与 mini 代理指标的边界——`faithfulness_proxy` 只是答案实词被上下文覆盖的比例，不等于 RAGAS faithfulness，`citation_coverage` 是字符串出现口径；读懂 mini `retrieval_report` 按模式输出 recall/precision 与全模式均值的结构；说出真实侧三个评测脚本名与各自定位。

前置知识：第 11 章五种查询模式（naive/local/global/hybrid/mix）的覆盖与成本，第 13 章重排与引用标注，第 22 章图构建评测的诚实口径。本章假定读者理解召回率、精确率在检索场景下按「命中文档/召回文档」口径计算，也理解端到端答案质量与检索质量是两层不同指标。

真实侧口径必须先划清：`QueryParam.mode` 字面量含 local/global/hybrid/naive/mix/bypass，默认 mix；但 `eval_rag_quality.py` 的评测请求体固定 `"mode": "mix"`，不按五模式分别打分。faithfulness、answer_relevance、context_recall、context_precision 由外部 RAGAS 库计算，仓库内没有忠实度判定实现。离线 oracle 召回脚本只针对问题—期望文档集合审计，配对对比脚本只比对两份导出 run。

mini 侧 `retrieval_report` 接收每条模式的 `retrieved`（召回数）与 `relevant`（相关命中数），按模式排序输出 recall 与 precision，并汇总全模式均值；`faithfulness_proxy` 统计答案词项被上下文拼合文本覆盖的比例，答案无实词记 1.0；`citation_coverage` 按引用标识字符串是否出现在答案文本中计算。这些都是确定性代理，不联网、不调模型。

评测要分两层看：检索质量衡量召回的实体、关系、chunk 是否覆盖问题所需证据，用 recall、precision 这类集合口径；端到端答案质量衡量生成答案是否忠实、相关、有据，由 RAGAS 类指标在答案与上下文之上打分。两层指标不能互相替代：检索命中充分但答案跑题，检索分数高也救不回答案质量；上下文支撑不足时 faithfulness 会下降。五模式对比属于检索层横评，faithfulness 属于端到端层，本章把两层指标在 mini 内分开计算，避免混为一谈。

五模式的检索路径回顾：naive 只走 chunk 向量召回，图谱数组为空；local 用 low-level 关键词找种子实体，取一跳邻居与相关关系、片段；global 用 high-level 关键词找关系主题；hybrid 合并 local 与 global；mix 在 hybrid 之上再拼 naive chunk 召回。模式不同，召回条目构成与上下文预算占用也不同，横评时必须同时看召回构成与成本，不能只看一个总分。

在外部评测层搭五模式横评的标准做法是：固定同一问题集合与金标准，对每个模式分别请求一次，记录召回条目、命中构成、上下文 token 与答案；检索层按模式算 recall/precision，答案层再用 RAGAS 打分。仓库自带脚本只覆盖端到端 mix 一条链路与离线 oracle 审计，模式横评与代理指标都是教学层补充。横评结论要带上语料规模与问题类型，单套语料上的模式优劣不能直接推广到其他领域。代理指标在没有外部模型接口的离线环境里用于快速观察趋势，接入 RAGAS 后应以外部打分为准。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 五模式 | naive/local/global/hybrid/mix 五种检索路径，另有 bypass 旁路不检索；默认 mix | 真实 `lightrag/base.py` |
| 固定 mix 评测 | 真实侧端到端评测请求体固定 mode=mix，不做五模式并排打分 | 真实 `lightrag/evaluation/eval_rag_quality.py` |
| RAGAS 端到端指标 | faithfulness/answer_relevance/context_recall/context_precision，外部库打分 | 真实 `lightrag/evaluation/eval_rag_quality.py` |
| retrieval_report | mini 按模式输出 recall/precision 与全模式均值的检索对比报告 | mini `mini_lightrag/eval.py` |
| faithfulness_proxy | 答案实词被上下文覆盖比例的确定性代理，不等于 RAGAS faithfulness | mini `mini_lightrag/eval.py` |
| citation_coverage | 答案中出现的引用标识占给定引用集合的比例，字符串出现口径 | mini `mini_lightrag/eval.py` |
| oracle 召回审计 | 问题→期望文档集合，按词覆盖打分审计 recall@k | 真实 `lightrag/evaluation/offline_retrieval_check.py` |
| 配对 run 对比 | 两份导出 run 按成功记录与指标值逐项比对 | 真实 `lightrag/evaluation/compare_eval_runs.py` |

### 三、真实源码逐段讲解

先看查询模式的类型定义。`QueryParam.mode` 是字符串字面量联合，允许 `local/global/hybrid/naive/mix/bypass`，默认 `"mix"`；`bypass` 不走检索直接调 QUERY 角色，naive 仅向量召回 chunks、实体与关系数组为空。

**`lightrag/base.py · 第 96–104 行`（真实源码）**

```python
class QueryParam:
    """Configuration parameters for query execution in LightRAG."""

    mode: Literal["local", "global", "hybrid", "naive", "mix", "bypass"] = "mix"
    """Specifies the retrieval mode:
    - "local": Focuses on context-dependent information.
    - "global": Utilizes global knowledge.
    - "hybrid": Combines local and global retrieval methods.
    - "naive": Performs a basic search without advanced techniques.
```

评测脚本的模式口径在请求体里固定。`eval_rag_quality.py` 构造评测请求时 `"mode": "mix"`，端到端打分不按五模式分别跑；CLI 入口 `--dataset/-d` 默认 `sample_dataset.json`，`--ragendpoint/-r` 默认 `http://localhost:9621` 或 `$LIGHTRAG_API_URL`；样例数据集含 6 条 question/ground_truth/project。四个 RAGAS 分数写入结果行并列落盘，faithfulness 与 answer_relevance、context_recall、context_precision 一同保存。

离线召回侧 `offline_retrieval_check.py` 读取 oracle 文件（问题→期望文档名集合），按 IDF 与词覆盖排序审计；配对侧 `compare_eval_runs.py` 抽取两份 run 的成功记录与指标值做差异比对。三个脚本都不输出五模式对照表，也不实现忠实度判定。

检索场景下 P/R 口径与图谱构建不同：召回集合是本次请求返回的实体、关系与 chunk，相关集合是问题对应的金标准证据；recall 衡量金标准证据被捞出多少，precision 衡量捞出条目中有多少相关。条目类型混杂时，快照按整条命中计数，不区分实体、关系与 chunk 各自的命中。模式横评要结合召回构成读：local/global 的偏差来自图谱覆盖与关键词匹配，naive 的偏差来自向量近邻，hybrid/mix 的偏差是两类来源的叠加；均值是五模式算术平均，掩盖模式间差异。

端到端打分链路是：评测脚本把样例问题发给指定端点，拿回答案与上下文，再交给外部 RAGAS 库按四个指标打分，结果按行落盘为 csv 与 json；CLI 通过 `--ragendpoint` 指定服务地址，数据集经 `--dataset` 传入。脚本自身只负责组织请求、读取分数与落盘，不内置评判模型，也不按模式重复调用。要在真实项目里横评五种模式，需要在外部评测层对同一问题集合分别以不同 mode 重复请求，再汇总各模式的检索与答案指标。

mini 侧 `retrieval_report` 遍历模式运行记录，`recall = relevant/retrieved`、`precision = relevant/retrieved`（retrieved 为 0 记 0），按模式名排序落表，最后对 recall 与 precision 分别取全模式均值。

**`mini_lightrag/eval.py · 第 128–173 行`（mini 内核）**

```python
def retrieval_report(mode_runs: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """五种模式检索对比报告。

    Args:
        mode_runs: 每条 ``{"mode": str, "retrieved": int, "relevant": int,
            "hits": int}``；``relevant`` 为该命中间集中命中的相关条目数。

    Returns:
        每模式 recall@k / precision，以及全模式均值；键按模式排序。
    """
    report: Dict[str, Any] = {}
    recalls: List[float] = []
    precisions: List[float] = []
    for run in sorted(mode_runs, key=lambda r: str(r.get("mode", ""))):
        mode = str(run.get("mode", "unknown"))
        retrieved = int(run.get("retrieved", 0))
        relevant = int(run.get("relevant", 0))
        recall = round(relevant / retrieved, 6) if retrieved else 0.0
        precision = round(relevant / retrieved, 6) if retrieved else 0.0
        report[mode] = {"retrieved": retrieved, "relevant": relevant, "recall": recall, "precision": precision}
        recalls.append(recall)
        precisions.append(precision)
    report["mean"] = {
        "recall": round(sum(recalls) / len(recalls), 6) if recalls else 0.0,
        "precision": round(sum(precisions) / len(precisions), 6) if precisions else 0.0,
    }
    return report


def _content_words(text: str) -> Set[str]:
    return set(_WORD.findall(text.lower()))


def faithfulness_proxy(answer: str, contexts: List[str]) -> float:
    """忠实度代理指标：答案实词被上下文覆盖的比例。

    教学说明：本指标只统计答案中的词项是否出现在上下文拼合文本里，
    是 ``token overlap`` 式确定性代理，**不是** ragas faithfulness（后者需要
    LLM 判断答案论断是否被上下文支撑）；mini 不联网，无法计算真实指标。

    Returns:
        覆盖比例 [0,1]，四舍五入 6 位；答案无实词时记 1.0（无法判定）。
    """
    answer_words = _content_words(answer)
    if not answer_words:
        return 1.0
```

`faithfulness_proxy` 把答案与上下文都切成词项集合：答案词项能在上下文拼合文本中找到即计覆盖，覆盖比例四舍五入 6 位；答案无实词记 1.0（无法判定口径）。`citation_coverage` 遍历给定引用标识，字符串在答案文本中出现即命中，按命中数除以引用集合大小计算。两者都是词项/字符串级代理，生产环境的答案论断是否被上下文支撑，需要 RAGAS 这类带 LLM 判定的指标。

真实侧引用绑定到句子级论断：`reference_list` 按 chunk 的 file_path 去重、按频次生成，prompt 要求答案最多带 5 条引用；mini 的 `citation_coverage` 只做字符串出现匹配，不区分论断与片段，也不校验引用是否支撑对应句子。代理指标的用途是在离线教学里观察「答案用词与上下文的重合程度」，不能替代 RAGAS faithfulness 对论断支撑关系的判断。

本章快照的五模式运行来自固定语料：naive 召回 4 条全为 chunk；local 召回 10 条（5 实体 + 2 关系 + 3 chunk）；global 召回 7 条关系；hybrid 召回 10 条（3 实体 + 7 关系）；mix 召回 10 条（3 实体 + 7 关系）。汇总报告中 local 与 naive 的 precision/recall 为 1.0，global 为 0.571429，hybrid 与 mix 为 0.7，全模式均值 recall 与 precision 均为 0.794286，召回总数 41。五模式答案文本相同，但来源构成不同，代理忠实度数值随上下文覆盖度变化。

RAGAS 分数有外部依赖前提：需要可访问的模型接口完成论断拆解与支撑判断，打分结果受评判模型质量影响；脚本落盘的四个指标值不可与 mini 代理数值直接比较。context_recall/context_precision 依赖金标准答案与期望文档集合，faithfulness/answer_relevance 依赖答案与上下文；缺任一输入时对应分数记 0 或跳过。离线 oracle 审计的 recall@k 是文档名集合口径，与图谱实体关系命中不是同一层级。

读检索报告时还要把命中构成与分数对在一起：某模式召回条目多但相关占比低，precision 先降；金标准证据漏捞，recall 先降。快照均值只反映本套固定语料的算术平均，换问题集合后模式排序可能变化；代理忠实度随上下文覆盖浮动，词项重合高不等于论断被支撑，接入真实评判模型前不应把代理分数写成质量结论。

### 四、动手验证

对应 demo 为 `demos/demo_23_retrieval_e2e_eval.py`，快照为 `outputs/expected/demo_23_retrieval_e2e_eval.txt`。运行命令：

```
python demos/run_all.py --check --only demo_23_retrieval_e2e_eval
```

快照实测要点：先打印诚实口径声明；五条模式运行记录含召回数、命中构成、token 估算与代理忠实度；汇总报告逐模式 recall/precision 与均值；答案、来源列表与代理指标边界逐项列出；真实侧脚本名与固定 mode 口径作为对照。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 诚实声明 | `真实仓库无五模式并排评测 harness；评测脚本固定 mode=mix；faithfulness 由外部 RAGAS 计算` | 五模式对比来自 mini 教学运行 |
| naive | `retrieved: 4`、`chunks: 4`、`entities: 0`、`relations: 0`、`token_estimate: 278`、`faithfulness_proxy: 1.0` | 仅 chunk 向量召回 |
| local | `retrieved: 10`、`entities: 5`、`relations: 2`、`chunks: 3`、`token_estimate: 380`、`faithfulness_proxy: 1.0` | 实体一跳邻居加关系加 chunk |
| global | `retrieved: 7`、`relations: 7`、`token_estimate: 222`、`faithfulness_proxy: 0.473684` | 仅关系主题召回 |
| hybrid | `retrieved: 10`、`entities: 3`、`relations: 7`、`token_estimate: 286`、`faithfulness_proxy: 0.5` | local 与 global 合并 |
| mix | `retrieved: 10`、`entities: 3`、`relations: 7`、`token_estimate: 286`、`faithfulness_proxy: 0.5` | hybrid 加 naive chunk 召回 |
| 汇总报告 | local/naive P/R 1.0；global 0.571429；hybrid/mix 0.7；`mean recall: 0.794286`、`mean precision: 0.794286`；`retrieved_total: 41` | 均值为五模式算术平均 |
| 代理边界 | `faithfulness_proxy 为词项覆盖代理，不等于 RAGAS faithfulness；citation_coverage 为字符串出现口径` | 不联网、不调模型 |
| 真实侧对照 | 脚本 `eval_rag_quality.py/offline_retrieval_check.py/compare_eval_runs.py`；`eval_rag_quality.py L452 固定 mode=mix` | 四指标由外部 RAGAS 打分 |

快照五模式记录要连同来源构成一起读：naive 四条全是 chunk，local 十含五实体两关系三片段，global 七关系，hybrid 与 mix 各十含三实体七关系；召回总数 41 是五模式 retrieved 之和。汇总表中 local 与 naive P/R 1.0，是因为命中间集与相关集在本语料上重合；global 0.571429、hybrid 与 mix 0.7 反映关系主题召回里混入了不直接相关的边。均值 0.794286 是五模式算术平均，不代表任一模式的实际质量。代理忠实度随上下文覆盖度变化：global 仅关系文本覆盖偏低，hybrid/mix 合并后略升，这些数值都是词项重合口径，不是 RAGAS 打分。

小实验（不改快照）：把查询换成只涉及 chunk 语义的问题，观察 naive 与 local 的召回构成变化；对照真实侧固定 mix 的评测口径，理解要做五模式对比必须在外部评测层重复调用并自行汇总。另可核对 `citation_coverage` 在答案不含引用标识时的返回值。

### 五、自测题与答案

1. 真实侧端到端评测脚本是否做五模式并排对比？请求体 mode 固定为什么？
答：没有；`eval_rag_quality.py` 评测请求体固定 `"mode": "mix"`，不按 local/global/hybrid/naive/mix 分别打分，模式对比需在外部评测层按 mode 重复调用。证据：`lightrag/evaluation/eval_rag_quality.py#L452`。

2. 四个 RAGAS 端到端指标是什么？由谁计算？
答：`faithfulness`、`answer_relevance`、`context_recall`、`context_precision`，由外部 RAGAS 库打分，仓库内无自研忠实度判定函数。证据：`lightrag/evaluation/eval_rag_quality.py#L162-L165`、`L1170`。

3. mini `retrieval_report` 如何计算单模式 recall/precision 与全模式均值？
答：`recall = relevant/retrieved`、`precision = relevant/retrieved`（retrieved 为 0 记 0），按模式名排序落表，最后对各模式 recall、precision 分别取算术平均。证据：`mini_lightrag/eval.py#L128-L153`。

4. `faithfulness_proxy` 与 `citation_coverage` 各自的口径是什么？为什么不能等同于 RAGAS 指标？
答：`faithfulness_proxy` 统计答案实词被上下文拼合文本覆盖的比例，答案无实词记 1.0；`citation_coverage` 按引用标识字符串是否出现在答案文本中计算；两者都是确定性词项/字符串代理，RAGAS faithfulness 需要 LLM 判断答案论断是否被上下文支撑。证据：`mini_lightrag/eval.py#L156-L191`。

5. 本章快照全模式均值 recall/precision 与召回总数是多少？五个模式各自召回数是多少？
答：均值 recall 与 precision 均为 0.794286，`retrieved_total: 41`；naive 4、local 10、global 7、hybrid 10、mix 10。证据：`outputs/expected/demo_23_retrieval_e2e_eval.txt` `report`、`mean_recall`、`retrieved_total`。

## 第 24 章 生产化：批量导入、并发、限流、故障恢复、升级

### 一、本章目标与前置

读完本章应当能够：讲清批量导入分批进行的口径——demo 中 4 篇文档分 2+2 两批，每批独立统计 chunk 与错误数；说明抽取坏 JSON 落 FAILED 后先删失败记录再重插成功的故障恢复路径；描述作业队列的积压、取消与按状态列出的状态机；背出真实侧并发、超时与容量限额的默认常量；说明 `lightrag/tools/` 下 22 个 `.py` 文件（其中 20 个为可独立运行的 CLI 工具）覆盖迁移、导出、缓存回收、完整性修复与清库存，以及 `storage_migrations.py` 在启动后检查并回填旧布局数据。

前置知识：第 7 章增量更新与删除一致性，第 18 章 API 作业管理，第 21 章并发与超时常量、进度事件，第 20 章缓存回收接口。本章假定读者理解批量任务、限流配额、幂等重试与数据库版本迁移的基本概念。

生产化口径上先划清真实侧与 mini 的边界：真实侧全链路 `async/await`，信号量节流、并发上限、重试与容量限额齐备；mini 全同步单线程，`max_async` 仅作为配置口径记账，不起协程、不并发。快照中的分批计数、作业状态与重试链路是 mini 教学实现，对应真实侧的状态机位置而非运行结果。

容量限额方面，真实侧区分单请求文本数、单文档文本字节、原始请求体字节与入库路由放宽上限；手动重试发布未 ACK 的每工作区上限为 64。故障恢复以文档状态表为锚点：FAILED 记录保留错误文案，删除后可重新导入；启动时迁移助手抽样至多 5 个 PROCESSED 文档判定旧布局是否需要回填。

生产化要同时回答吞吐、过载、恢复与升级四类问题：吞吐由并发基线与分批批量控制；过载由 pending 文档上限、单请求文本数与请求体字节上限挡在入口；恢复靠状态表锚点与删除重插补偿；升级靠启动迁移助手与后端间迁移工具。本章把这四类问题对应到真实侧常量、中间件与 tools 脚本，mini 侧只演示分批计数、队列状态机与失败重插闭环，不实现真实协程节流与跨后端迁移。

批量导入的工程取舍在于批次大小：批太大占用内存与锁时间长，批太小调度开销高；真实侧 `MAX_PARALLEL_INSERT` 控制插入并行度，请求层另有文本数与体字节上限兜底。失败重试必须幂等：同一文档重插不应产生重复实体与关系，这也是第 7 章删除一致性与第 20 章缓存旁路在生产环境的延伸。

生产部署还要把容量与机型对齐：并发基线决定同时在途的 LLM、embedding 与插入请求数，容量限额决定单报文与待处理文档规模，迁移与修复工具决定升级路径。观测上把队列积压、失败文档数与重试次数接入监控，故障时先按状态表定位卡在哪个阶段，再决定重抽、补修复还是人工重置。mini 演示的是这条链路的状态位置与闭环，真实侧的持久化、并发节流与跨后端补偿不在其范围。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 分批导入 | 批量文档按批次切片提交，每批独立统计文档数、chunk 数与错误数 | mini `mini_lightrag/pipeline.py` |
| JobQueue | 内存 FIFO 作业队列，作业状态 pending/processing/completed/failed/canceled | mini `mini_lightrag/api.py` |
| 并发基线 | MAX_ASYNC=4、MAX_PARALLEL_INSERT=3、EMBEDDING_FUNC_MAX_ASYNC=8、MAX_PARALLEL_ANALYZE=5 | 真实 `lightrag/constants.py` |
| 容量限额 | 单请求文本数、单文档文本 5MiB、请求体 1MiB、入库体 50MiB，0 表示关闭 | 真实 `lightrag/constants.py` |
| 故障恢复 | FAILED 记录保留错误文案，删除失败记录后重插成功；状态表为恢复锚点 | mini `mini_lightrag/docstatus.py` |
| 迁移工具 | tools 目录 22 个 `.py` 文件（20 个 CLI 工具）：图谱/KV/缓存/配置迁移、导出导入、缓存回收、完整性修复 | 真实 `lightrag/tools/` |
| 启动迁移 | `check_and_migrate_data` 启动后抽样判定旧布局，回填实体/关系 KV 与 chunk 索引 | 真实 `lightrag/storage_migrations.py` |
| 准入限额 | ASGI 中间件层原始请求体上限，上传路由单独派生，入库路由放宽 | 真实 `lightrag/api/body_limit_middleware.py` |

### 三、真实源码逐段讲解

先看启动迁移助手。`storage_migrations.py` 混入 LightRAG，服务启动在 `initialize_storages` 之后调用 `check_and_migrate_data`，升级两类旧布局：一是 `full_entities/full_relations` 为空时按文档状态历史与 chunk 跟踪回填；二是 `entity_chunks/relation_chunks` 为空时遍历图节点边重建索引。

**`lightrag/storage_migrations.py · 第 1–21 行`（真实源码）**

```python
"""Storage data migration helpers for :class:`LightRAG`.

Mixed into LightRAG. Server startup calls ``check_and_migrate_data`` after
``initialize_storages`` to upgrade legacy data layouts; SDK explicit creation
also checks chunk tracking before writing its first new row:

- Backfill ``full_entities`` / ``full_relations`` from doc_status history and
  each object's chunk tracking (graph ``source_id`` only when tracking is
  absent) when those KV stores are empty (entity-relation migration).
- Rebuild ``entity_chunks`` / ``relation_chunks`` indexes by walking nodes/
  edges in the graph storage when they are empty
  (chunk-tracking migration).
"""

from __future__ import annotations

from lightrag.base import DocStatus
from lightrag.constants import GRAPH_FIELD_SEP
from lightrag.exceptions import StorageCapabilityError
from lightrag.kg.shared_storage import get_data_init_lock
from lightrag.utils import has_chunk_tracking_row, logger, make_relation_chunk_key
```

`check_and_migrate_data` 在 `get_data_init_lock` 内执行：先取图全部实体标签，图为空则跳过；随后检查 chunk 跟踪存储迁移，再取 PROCESSED 文档抽样判定是否需要回填。迁移判定受锁保护，避免并发启动时重复回填。

容量限额常量集中在 `constants.py`。`DEFAULT_MAX_PENDING_DOCUMENTS=0` 与 `DEFAULT_MAX_TEXTS_PER_REQUEST=0` 默认关闭；`DEFAULT_MAX_DOCUMENT_TEXT_BYTES=5MiB` 约束单文档解析前文本；`DEFAULT_MAX_REQUEST_BODY_BYTES=1MiB` 约束任意路由原始请求体；入库路由另有 `DEFAULT_MAX_INGEST_BODY_BYTES=50MiB` 放宽上限。手动重试未 ACK 的每工作区上限 `DEFAULT_MAX_UNACKED_MANUAL_RETRIES=64`。

**`lightrag/constants.py · 第 633–675 行`（真实源码）**

```python
DEFAULT_MAX_PENDING_DOCUMENTS = 0

# Ceiling on how many documents ONE ``/documents/texts`` request may carry
# (LR2 §11). ``0`` disables it. Distinct from ``MAX_PENDING_DOCUMENTS``, which
# bounds the pipeline's total backlog and answers 429 (retry later): this bounds
# the fan-out of a single request, which no amount of waiting fixes, so it
# answers 413. It has to be checked before the endpoint's per-text existence
# reads — those are one storage round-trip each, so an oversized batch would
# otherwise do all of them before being refused.
DEFAULT_MAX_TEXTS_PER_REQUEST = 0

# Ceiling on the text of ONE document, in UTF-8 bytes, checked on the parsed
# body before chunking (``MAX_DOCUMENT_TEXT_BYTES``; ``0`` disables it). A
# document is processed as one unit, so its tokenization, chunks and extracted
# entities and relations are all in memory at once and grow with its text: a
# single 40 MB text drove the chunker past 2 GB. Counted in bytes rather than
# characters because a byte-level BPE token covers at least one byte, so the
# byte count bounds the token count whatever the script; characters do not (a
# CJK character is about two tokens). 5 MB is roughly 1.1M tokens of English
# or 1.7M CJK characters, above any thousand-page document. This bounds TEXT,
# not files: a large PDF of images parses into little text and is unaffected.
DEFAULT_MAX_DOCUMENT_TEXT_BYTES = 5 * 1024 * 1024

# Hard ceiling on the raw request body ANY route may receive, counted as it
# streams through the ASGI ``receive`` channel. ``0`` disables every body limit,
# including the upload one derived below. Distinct from ``MAX_UPLOAD_SIZE``,
# which bounds one uploaded FILE after multipart parsing: this bounds the bytes
# the server agrees to read at all, so a body that lies about (or omits)
# Content-Length is still cut off.
#
# Enabled by default. It used to be ``0`` and to cover three ingestion routes
# only, which meant an operator could set it, watch /documents/text reject an
# oversized body in milliseconds, and still have /api/chat accept the same body
# and stall the process on it (GHSA-r8jh-295g-vv42).
DEFAULT_MAX_REQUEST_BODY_BYTES = 1024 * 1024

# The text-ingestion routes (/documents/text, /documents/texts) get their own,
# far more generous ceiling. 1 MiB is right for a query or a chat turn and wrong
# for pasting a document or batching several of them, and a batch insert has no
# equivalent on the upload route (a batch is not several single-file uploads).
# Not an env knob: an operator who needs a different value sets
# MAX_REQUEST_BODY_BYTES, which then governs every non-upload route.
DEFAULT_MAX_INGEST_BODY_BYTES = 50 * 1024 * 1024
```

API 层限额分两道：`body_limit_middleware.py` 是装在准入中间件外层的全路由原始请求体上限，上传路由由 `MAX_UPLOAD_SIZE` 加余量派生，入库路由单独放宽，其余走默认上限；`admission.py` 维护准入票券三 owner 交接——ASGI 中间件、endpoint adopt、后台任务释放，容量决策在首次 `receive()` 之前完成。

两道限额的分工是入口防过载与排队防压垮：体字节上限在请求进入处理逻辑之前拦截超大报文，避免解析阶段占满内存；票券准入控制并发在途请求数，票券释放与后台任务生命周期绑定。限额默认值多为关闭（0）或保守上限，生产部署按机型内存与后端承载调整；限额拒绝要返回明确错误码，客户端据此退避重试，而不是无限排队。

`lightrag/tools/` 目录共 22 个 `.py` 文件（含包初始化与共享 JSON 输出工具，其中 20 个为可独立运行的 CLI 工具），覆盖生产运维链路：`migrate_graph_storage.py`、`migrate_kv_storage.py`、`migrate_llm_cache.py`、`migrate_config.py` 做后端间迁移；`export_graph.py`、`import_graph.py`、`diff_graph.py` 做图谱导出导入与对比；`gc_llm_cache.py`、`clean_llm_query_cache.py`、`clear_storage.py` 做缓存回收与清库存；`kg_integrity_repair.py`、`chunk_tracking_repair.py` 做完整性修复；另有 `download_cache.py`、`hash_password.py` 等辅助工具。迁移经公共存储 API 读写，失败补偿走删除节点边路径。

后端间迁移的允许配对由工具内部固定：图谱迁移覆盖 AGE 旧图存储到表存储、NetworkX 与 Neo4j 之间等配对；迁移只读公共 API 取节点边、批量写目标后端，失败时按已写节点边做补偿。缓存与配置迁移对应第 20 章的缓存键与工作区锚点，完整性修复针对 chunk 跟踪与图谱引用不一致。生产升级顺序一般是先备份现状、跑迁移工具、验证完整性，再切流量；旧版本数据在启动迁移助手检测到布局差异时自动回填，不必手工重建索引。

mini 侧 `JobQueue` 是内存 FIFO：`enqueue` 分配 `job-N` 编号并入 pending；`next` 按创建序号取队首 pending 置 processing；`complete`、`fail`、`cancel`、`status` 与 `list` 按状态过滤；`cancel` 仅允许 pending/processing 取消。

队列状态机对应生产作业管理：pending 等待认领，processing 在途，completed 正常结束，failed 终态失败，canceled 终态取消。生产侧作业队列通常持久化到外部存储并支持重启恢复，mini 队列只存内存、进程退出即清空；取消只作用于尚未终态的作业，completed/failed/canceled 不可再转。快照里 queue_depth 是当前队列中待处理与在途记录数，状态过滤分别列出各终态，不做跨状态合并。

**`mini_lightrag/api.py · 第 67–115 行`（mini 内核）**

```python
class JobQueue:
    """内存 FIFO 作业队列。"""

    def __init__(self) -> None:
        self._jobs: Dict[str, Job] = {}
        self._seq: int = 0

    def enqueue(self, doc_id: str, kind: str) -> Job:
        """入队一个 pending 作业，分配 ``job-N`` 编号。"""
        self._seq += 1
        job = Job(
            id=f"job-{self._seq}",
            doc_id=doc_id,
            kind=kind,
            status=JobStatus.PENDING,
            created_seq=self._seq,
        )
        self._jobs[job.id] = job
        return job

    def next(self) -> Optional[Job]:
        """取出队首 pending 作业并置 processing；无作业返回 ``None``。"""
        # 按创建序号升序取队首。
        for job_id in sorted(self._jobs, key=lambda j: self._jobs[j].created_seq):
            job = self._jobs[job_id]
            if job.status == JobStatus.PENDING:
                job.status = JobStatus.PROCESSING
                return job
        return None

    def complete(self, job_id: str) -> Job:
        """作业完成；不存在抛 ``NotFoundError``。"""
        job = self._require(job_id)
        job.status = JobStatus.COMPLETED
        job.error = None
        return job

    def fail(self, job_id: str, error: str) -> Job:
        """作业失败并记录原因。"""
        job = self._require(job_id)
        job.status = JobStatus.FAILED
        job.error = error
        return job

    def cancel(self, job_id: str) -> Job:
        """取消作业（仅 pending / processing 可取消）。"""
        job = self._require(job_id)
        if job.status in (JobStatus.PENDING, JobStatus.PROCESSING):
            job.status = JobStatus.CANCELED
```

mini 引擎 `insert` 按输入顺序逐条入库：先规整文档形状、检查重复 doc_id（重复抛 `ConflictError`），再把状态置 PENDING 并累加待处理计数，随后进入分块抽取；抽取失败时状态落 FAILED 并保留错误文案。批量分批由调用方切片完成，每批返回独立的 `IngestStats`。

**`mini_lightrag/pipeline.py · 第 86–105 行`（mini 内核）**

```python
        """批量导入文档。

        输入每条可为 ``(doc_id, text)`` 元组，或 ``{"doc_id": ..., "text": ...}``
        字典；缺省 doc_id 自动分配 ``doc-N``。重复 doc_id 抛 ``ConflictError``。
        """
        stats = IngestStats()
        for raw in docs:
            doc_id, text = self._normalize_doc(raw)
            self._ensure_not_duplicate(doc_id)
            self._ingest_one(doc_id, text, stats)
        return stats

    def _normalize_doc(self, raw: Any) -> Tuple[str, str]:
        if isinstance(raw, dict):
            return str(raw.get("doc_id") or ""), str(raw.get("text", ""))
        if isinstance(raw, (list, tuple)) and len(raw) == 2:
            return str(raw[0]), str(raw[1])
        raise StorageError("storage backend failure: unsupported document shape")

    def _ensure_not_duplicate(self, doc_id: str) -> None:
```

故障恢复在 mini 侧的闭环是：坏 JSON 抽取失败落 FAILED → 读取状态记录确认错误文案 → 删除该文档状态记录 → 重新插入同一文档 → 状态回到 processed、错误置 null。真实侧对应路径以文档状态表与引用计数为锚，幸存 chunk 抽取缓存缺失时重抽，删除失败留 DELETING 待重试；跨后端事务与重算不在 mini 范围内。

真实侧文档状态机比 mini 完整：状态枚举含 pending、parsing、analyzing、processing、preprocessed（已废弃）、processed、failed、deleting；失败文档留在 failed 并带错误文案，删除中留 deleting，重插或补偿后进入 processed。状态表是恢复决策的唯一锚点：服务重启后先扫状态表，处理到一半的文档按状态决定续跑、重抽还是等待人工重置。mini 只保留 pending/processing/processed/failed 四态演示这条闭环，不实现完整状态迁移与后台续跑。

### 四、动手验证

对应 demo 为 `demos/demo_24_production_ops.py`，快照为 `outputs/expected/demo_24_production_ops.txt`。运行命令：

```
python demos/run_all.py --check --only demo_24_production_ops
```

快照实测要点：4 篇文档分两批 2+2 导入，每批 chunk 与错误数；坏 JSON 失败落 FAILED、删除后重试成功；三个作业积压、取消一个并按状态列出；并发、超时与容量限额为真实侧静态口径。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 分批导入 | `batch_1: documents 2 / chunks 2 / errors 0`；`batch_2: documents 2 / chunks 2 / errors 0`；`max_async: 4`；`pending 4 / processed 4` | 分批由调用方切片，mini 不并发 |
| 失败记录 | `{"code": "extraction_error", "message": "invalid extraction json: unrecognized record format"}`；状态 `failed`，错误文案保留 | 抽取产物解析失败落 FAILED |
| 重试恢复 | 重试后 `status: processed`、`error: null`；`retry_attempts: 1`；`final_processed: ["doc-fail"]` | 先删失败记录再重插 |
| 作业积压 | 三个作业：`job-1` processing、`job-2` canceled、`job-3` pending；`queue_depth: 3` | FIFO 按创建序号排序 |
| 状态过滤 | pending 仅 `job-3`；processing 仅 `job-1`；canceled 仅 `job-2` | 取消仅作用于 pending/processing |
| 并发口径 | `max_async 4`、`max_parallel_insert 3`、`embedding_func_max_async 8`、`max_parallel_analyze 5` | 真实侧常量，非 mini 运行结果 |
| 超时口径 | `llm 240 / embedding 30 / rerank 30` | 与第 21 章口径一致 |
| 容量限额 | `max_pending_documents: 0`、`max_texts_per_request: 0`、`max_document_text_bytes: 5MiB`、`max_request_body_bytes: 1MiB` | 0 表示关闭对应限额 |

快照三段对应生产化的三个位置：分批计数是入口吞吐口径，失败重插是故障恢复闭环，队列积压与取消是作业状态机。注意 `max_async: 4` 与并发、超时、容量限额表都是真实侧静态常量，不是 mini 测出来的；mini 单线程顺序入库，计数器只反映已处理文档数。队列三条记录按创建序号排序，`job-2` 取消后不再参与后续认领，pending 与 processing 过滤互不串扰。失败重试成功后 `error: null`、`retry_attempts: 1`，对应先删失败记录再重插的幂等路径。

小实验（不改快照）：向队列再入队两个作业后取消队首，观察 `list` 过滤结果与队列深度；对照真实侧准入票券三 owner 交接，理解 mini 队列没有中间件层与并发节流。另可核对 tools 目录中迁移与修复脚本的分组，区分「后端间迁移」与「缓存/库存回收」两类用途。

### 五、自测题与答案

1. 本章 demo 分批导入如何切分？每批统计哪些字段？
答：4 篇文档分两批 2+2 提交，每批独立统计 documents、chunks 与 errors；快照 `batch_1`、`batch_2` 均为 documents 2、chunks 2、errors 0。证据：`outputs/expected/demo_24_production_ops.txt` `batch_1`、`batch_2`。

2. 抽取失败后 mini 的故障恢复闭环是什么？真实侧以什么为恢复锚点？
答：mini 路径为坏 JSON 落 FAILED 保留错误文案 → 删除失败记录 → 重插同一文档 → 状态回到 processed、error 置 null；真实侧以文档状态表与引用计数为锚，幸存 chunk 缓存缺失时重抽，删除失败留 DELETING 待重试。证据：`mini_lightrag/docstatus.py#L22-L37`、`lightrag/lightrag.py#L8948-L8950`。

3. 真实侧并发与超时默认常量各是多少？
答：并发 MAX_ASYNC=4、MAX_PARALLEL_INSERT=3、EMBEDDING_FUNC_MAX_ASYNC=8、MAX_PARALLEL_ANALYZE=5；超时 LLM 240s、embedding 30s、rerank 30s。证据：`lightrag/constants.py#L113-L114`、`L827`、`L589-L596`、`L841-L848`。

4. 容量限额如何区分单请求文本、单文档文本与请求体字节？手动重试未 ACK 上限是多少？
答：`MAX_TEXTS_PER_REQUEST` 限单请求文本数，`MAX_DOCUMENT_TEXT_BYTES` 限单文档 5MiB，`MAX_REQUEST_BODY_BYTES` 限任意路由 1MiB，入库路由另有 50MiB 放宽；手动重试未 ACK 每工作区上限 64。证据：`lightrag/constants.py#L633-L675`、`L759-L763`。

5. `lightrag/tools/` 22 个 `.py` 文件覆盖哪些运维类别？启动迁移助手做什么？
答：覆盖后端间迁移（图谱/KV/LLM 缓存/配置）、图谱导出导入与对比、缓存回收与清库存、完整性修复与 chunk 跟踪修复；`check_and_migrate_data` 启动后在初始化锁内抽样至多 5 个 PROCESSED 文档，判定旧布局并回填实体/关系 KV 与 chunk 索引。证据：`lightrag/tools/` 目录实测、`lightrag/storage_migrations.py#L1-L21`、`L53-L120`。

# 第五篇 综合与求职

前四篇把图索引、检索、生成与编排、工程化四条线逐一拆开讲完，本篇把视角抬到交付闭环：第 25 章用一个混合文档建图的综合案例，把同一问题在五种模式下的答案、来源与成本并排放出来；第 26 章复盘抽取错漏、归并过度、删除残留、token 爆炸四类典型故障，按现象、根因、修法逐类拆解；第 27 章在静态维度上把 LightRAG 与 Microsoft GraphRAG、RAGFlow GraphRAG、LlamaIndex PropertyGraph 放到同一张对照表上，同时讲清哪些事实在仓库内可核验、哪些第三方信息本教程未联网核验；第 28 章把前四篇的工程知识转成可被面试官追问的求职表达。本篇所有可运行结果来自 mini_lightrag 离线快照，真实侧只给只读源码锚点与机制口径，不虚构真实模型运行结果。

## 第 25 章 综合案例：混合文档建图，同一问题五种模式的答案与成本

### 一、本章目标与前置

本章目标有四点：第一，把前二十四章的分块、抽取、归并、建图、画像、向量、检索、生成串成一条完整链路，在一个混合文档综合案例上看到端到端的对象归属与计数口径；第二，掌握同一问题在 naive、local、global、hybrid、mix 五种模式下的检索路径差异，理解每种模式命中的实体、关系、片段来自哪一类来源；第三，建立成本记账口径：prompt token、response token、LLM 调用数、上下文条目数分别怎么统计，五模式并排对照时看哪些指标；第四，立住两条口径边界：mini 的 token 是字符估算，不可与 tiktoken 精确分词数值直接比较；快照答案来自 QUERY 角色脚本 LLM，只记 mini 离线输出，不编造真实模型结果。

前置知识：已完成第一篇图索引（分块、抽取、归并、画像、四类存储、增量删除）、第二篇检索（双级关键词、图遍历、向量召回、五模式、上下文组装、重排引用）、第三篇生成与编排（prompt 组织、多轮、角色化 LLM）与第四篇工程化（后端选型、配置缓存、可观测成本、评测、生产化）。本章对应 demo 为 `demos/demo_25_capstone_five_modes.py`，快照为 `outputs/expected/demo_25_capstone_five_modes.txt`，运行环境为 mini_lightrag 内存离线镜像，不发起真实网络调用。

综合案例与单章小实验的差别在于：单章实验只验证一个机制是否成立，综合案例要回答"一篇文档进入系统后，Chunk、实体、关系、画像、向量、查询上下文分别挂在哪一级，换一种检索模式后哪些对象进入答案"。工程上这正是上线前要走通的闭环：先核对入库基线计数是否合理，再逐模式看召回覆盖与成本，最后用评测集而不是单条感觉题判断模式取舍。本章语料为四篇虚构物流文档 doc-a、doc-b、doc-c、doc-d，分拨中心、冷链专线、客户配送合同、调度系统四类风格文字混排，便于观察跨文档实体共享与关系串联。

阅读本章时建议沿四条线对照：第一条线是入库对象归属，四篇文档切成四个片段后，实体、关系、画像、向量各自写入哪类存储，计数怎么在基线快照里对上；第二条线是模式覆盖差异，同一问题换模式后，进入上下文的证据为什么从片段变成实体邻居，再变成关系主题；第三条线是成本对照，上下文条目数与 prompt token 之间的对应关系，以及哪些条目在二次裁剪时被丢掉；第四条线是口径边界，哪些数字是 mini 教学镜像的离线结果，哪些机制在真实侧才有完整实现。四条线在第 25 章综合案例上并排放出来，后面两章再分别从故障与横向对照两个角度回扣。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 混合文档建图 | 多份不同风格文档经分块、抽取、归并、建图汇入同一图谱与向量库的端到端流程 | `pipeline.py` |
| 查询模式 | naive、local、global、hybrid、mix 五种检索路径，各自命中不同类别的证据 | `query.py` |
| 上下文条目 | 组装进生成 prompt 的一条实体、关系或片段证据，带来源标签便于追溯 | `types.py` |
| 成本记账 | 对 prompt token、response token、LLM 调用数、上下文条目数的结构化记录 | `types.py` |
| 双级关键词 | high-level 与 low-level 关键词，分别服务 global 关系主题检索与 local 实体检索 | `keywords.py` |
| 角色 LLM | EXTRACT、QUERY、KEYWORDS、VLM 四个角色分别配置模型与路由 | `llm.py` |
| 增量插入 | 只对新增或变更文档走抽取、归并、建图流水线，已有文档不重复抽取 | `lightrag/lightrag.py` |
| 离线快照 | demo 离线运行结果逐字记录，供讲义与回归比对，不代表真实生产指标 | `outputs/expected/` |

### 三、真实源码逐段讲解

先看真实侧的插入主入口。真实 LightRAG 的文档摄入走 `ainsert`，入口签名固定 token 分块，不暴露 recursive、vector、paragraph 等策略选择；调用方传入文本或文本列表，可带 ids、file_paths、track_id 等追踪参数，后台走抽取、归并、建图、画像、向量写入的完整流水线。教学镜像对应的引擎入口是 `insert`：逐条归一化文档，重复 doc_id 拒绝，单条失败计数后上抛，整体不返回失败统计，外部可观测只能读文档状态表。

**`lightrag/lightrag.py · 第 3406–3413 行`（真实源码）**

```python
    async def ainsert(
        self,
        input: str | list[str],
        split_by_character: str | None = None,
        split_by_character_only: bool = False,
        ids: str | list[str] | None = None,
        file_paths: str | list[str] | None = None,
        track_id: str | None = None,
```

这段签名要注意一个取舍：真实侧入口把分块策略收敛在框架内部，调用方不需要为每篇文档挑策略；策略差异由框架按配置默认值与后端实现决定。mini 的 `insert` 同样把分块、抽取、归并、建图封在引擎内部，对外只暴露文档列表与统计快照，目的是让综合案例的对象归属清晰可讲，而不是复刻真实侧的异步并发与持久化。

**`mini_lightrag/pipeline.py · 第 85–94 行`（mini 内核）**

```python
    def insert(self, docs: Sequence[Any]) -> IngestStats:
        """批量导入文档。

        输入每条可为 ``(doc_id, text)`` 元组，或 ``{"doc_id": ..., "text": ...}``
        字典；缺省 doc_id 自动分配 ``doc-N``。重复 doc_id 抛 ``ConflictError``。
        """
        stats = IngestStats()
        for raw in docs:
            doc_id, text = self._normalize_doc(raw)
            self._ensure_not_duplicate(doc_id)
```

再看真实侧的查询主入口。`aquery` 是兼容封装，传入查询文本与 `QueryParam`（含模式、top_k、token 预算等），返回 LLM 响应内容；流式场景返回迭代器。需要完整检索明细（命中关键词、实体、关系、片段、上下文条目）时用 `aquery_data`，它返回结构化字典而不是只回答案文本。面试中讲成本对照时，结构化明细正是按模式统计命中条数与上下文规模的依据。

**`lightrag/lightrag.py · 第 6797–6801 行`（真实源码）**

```python
    async def aquery(
        self,
        query: str,
        param: QueryParam = QueryParam(),
        system_prompt: str | None = None,
```

mini 侧的查询入口把五种模式分支压在 `run_query` 内：先抽双级关键词，再按模式分别构造上下文，统一交给 `assemble_context` 合并去重并按预算裁剪，上下文为空时置不足标记并返回固定拒答文案。真实侧的模式分支在 `operate.py` 的检索路径中：naive 只走 chunk 向量，local 用 low-level 关键词查实体与一跳邻居，global 用 high-level 关键词查关系主题，hybrid 合并 local 与 global，mix 在 hybrid 之上再追加 naive chunk 召回；真实侧字面量另有 bypass 旁路，不走检索直接调查询角色 LLM。

**`mini_lightrag/query.py · 第 231–250 行`（mini 内核）**

```python
def run_query(engine: Any, query: str, param: Optional[QueryParam] = None) -> QueryResult:
    """按模式检索并生成答案（mini 生成走 QUERY 角色脚本 LLM）。

    对应真实侧 ``aquery`` / ``query`` 主链路：关键词抽取 → 模式检索 → 上下文组装
    → prompt 渲染 → 生成；证据不足时置 ``insufficient`` 并返回拒答文案。
    """
    param = param or QueryParam()
    mode = param.mode.lower()
    if mode not in _mode_names():
        raise QueryError(f"unknown query mode: {mode}")

    keywords = extract_keywords(query, getattr(engine, "llm", None))

    if mode == QueryMode.NAIVE.value:
        # 纯向量路径。
        contexts = build_naive_context(engine, query, param)
    elif mode == QueryMode.LOCAL.value:
        contexts = build_local_context(engine, keywords, param)
    elif mode == QueryMode.GLOBAL.value:
        contexts = build_global_context(engine, keywords, param)
```

综合案例要把"同一问题、五种答案、五类来源"对照起来看。真实侧五种模式的覆盖差异是机制性的：local 的证据围绕实体一跳邻居展开，global 的证据围绕关系主题展开，hybrid 把两类合流，mix 再补回片段向量。成本上，证据来源越宽，进入 prompt 的上下文条目越多，prompt token 越高；但答案质量是否更好，必须回到评测集判断，不能只凭上下文条目多就下结论。mini 的脚本 LLM 不产生模型推理，快照里五模式答案文本一致，差异只体现在命中明细与成本计数上，这一点讲义与面试表达都必须如实说明。

对象归属在基线计数里可以逐项对上。四篇文档对应四个 chunk 片段，片段向量写入 chunk 向量桶；抽出的 13 个实体各有一条画像 KV 记录，11 条关系各有一条关系画像记录；实体与关系同时各写一条向量，加上四条片段向量，向量桶合计 13 加 11 加 4 等于 28，与快照 vectors 28 对上。真实侧的命名空间与此对应：KV 侧 full_entities、full_relations、entity_chunks、relation_chunks，向量侧 entities、relationships、chunks，图侧 chunk_entity_relation，文档状态单独成表；mini 用内存字典按类别分桶演示同样的归属划分，不做持久化与多后端一致性。理解这套归属后，检索路径召回哪一类对象、删除时回收哪一类对象，就不再是零散规则，而是沿存储归属反推出来的。

### 四、动手验证

对应 demo 为 `demos/demo_25_capstone_five_modes.py`，快照为 `outputs/expected/demo_25_capstone_five_modes.txt`。在工程根目录运行 `python3 demos/run_all.py --check --only demo_25`，当前运行结果与快照逐行比对。

25.1 混合文档建图基线：快照 stats 为 `chunks: 4, documents: 4, entities: 13, entity_kv: 13, relations: 11, relation_kv: 11, vectors: 28, graph: {described_nodes: 13, edges: 11, nodes: 13}`，docstatus 为 `processed: 4`，llm_cache 的 hits、misses、size 均为 0。语料清单为 `["doc-a", "doc-b", "doc-c", "doc-d"]`，查询问题为"星舟物流的冷链专线与客户配送合同是怎样的？"。基线计数说明四篇文档切成四个片段，抽出 13 个实体、11 条关系，实体与关系画像各 13、11 条，向量桶覆盖实体、关系、片段三类共 28 条。

25.2 五模式答案与命中明细：naive 命中 4 个 chunk、context_items 4、sources 4，prompt_tokens 334、response_tokens 39、llm_calls 1、token_estimate 278；local 命中 3 个 chunk、5 个实体、2 条关系，context_items 10、sources 10，prompt_tokens 463、token_estimate 380；global 命中 7 条关系、context_items 7、sources 7，prompt_tokens 282、token_estimate 222；hybrid 命中 3 个实体、7 条关系，context_items 10、sources 10，prompt_tokens 639、token_estimate 286；mix 命中 3 个实体、7 条关系，context_items 10、sources 10，prompt_tokens 943、token_estimate 286。五模式 response_tokens 均为 39，llm_calls 均为 1，dropped 均为 0。

25.3 总成本表：快照 cost_totals 为 `context_items: 41, llm_calls: 5, prompt_tokens: 2661, response_tokens: 195`。五条成本行的 prompt token 依次为 334、463、282、639、943。25.4 来源清单口径：naive 来源全部为 chunk:chk-0001 至 chk-0004；local 来源含 3 个 chunk、5 个实体与 2 条关系；global 来源全部为关系；hybrid 与 mix 来源为实体加关系；快照 token_note 逐字写明"mini token 为字符估算（中文单字、其余 4 字符），不可与 tiktoken 精确分词数值直接比较"，answer_note 写明"答案来自 QUERY 角色脚本 LLM；快照只记 mini 离线输出，不编造真实模型运行结果"。

需要如实说明三处口径：其一，五模式答案文本相同是脚本 LLM 的确定性结果，不能据此判断真实场景下 mix 与 naive 答案质量一致；其二，global 上下文条目 7 条、prompt token 最低，local 与 hybrid、mix 上下文条目 10 条、prompt token 更高，成本对照只反映本案例语料与脚本口径；其三，mix 在快照中 chunks 命中为 0，是二次裁剪路径下 chunk 条目被预算截断的结果，真实侧 chunk 有独立的 chunk_top_k 预算。可做的小实验（不改快照）：把查询问题换成只涉及单个实体的窄问题，观察 local 与 global 命中条目数的相对变化。

读成本表时建议把条目数与 prompt token 分开看。快照里 global 7 条上下文条目、prompt 282，local 10 条、prompt 463，hybrid 与 mix 同为 10 条，但 hybrid prompt 639、mix prompt 943，差异来自条目描述长度与 prompt 模板组装方式，而不是条目数唯一决定成本。工程上线前的成本基线应当在自己的语料与真实模型上测得：先固定一批问题，逐模式记录上下文条目数、实体关系片段命中数、prompt 与 response token、端到端延迟，再按问题类型分布决定默认模式；本章快照只示范记账口径与对照表结构，不提供可直接引用的生产成本数值。response token 五模式均为 39，说明答案长度由脚本响应固定，真实场景下答案长度差异也会进入成本统计。

### 五、自测题与答案

1. 综合案例入库基线的实体、关系、画像与向量计数分别是多少？
答：entities 13、relations 11、entity_kv 13、relation_kv 11、vectors 28，graph 为 nodes 13、edges 11、described_nodes 13（快照 `outputs/expected/demo_25_capstone_five_modes.txt` 25.1 stats）。

2. 五种模式在快照中各命中哪一类来源？global 模式的上下文条目来自什么？
答：naive 全部为 chunk；local 为 chunk 加实体加关系；global 全部为关系；hybrid 与 mix 为实体加关系。global 的 7 条来源全部是 relation 条目（快照 25.4 sources 清单）。

3. 五模式总成本表的合计计数是多少？prompt token 最高的模式是哪一个？
答：合计 context_items 41、llm_calls 5、prompt_tokens 2661、response_tokens 195；prompt token 最高的是 mix，为 943（快照 25.3 cost_totals 与 cost_row）。

4. 真实侧 `aquery` 与 `aquery_data` 的分工是什么？为什么成本对照需要结构化明细？
答：`aquery` 返回 LLM 响应内容，流式返回迭代器；`aquery_data` 返回含关键词、实体、关系、片段、上下文的结构化字典。按模式统计命中条数与上下文规模需要结构化明细，只看答案文本拿不到成本对照依据（`lightrag/lightrag.py#L6797-L6801`）。

5. 为什么快照中的 token 数值不能与真实生产 token 数直接比较？
答：mini 按中文单字、其余 4 字符做字符估算，真实侧用 tiktoken 精确分词；快照 token_note 逐字写明二者不可直接比较，且答案来自脚本 LLM，不代表真实模型运行结果（快照 25.4 token_note 与 answer_note）。

## 第 26 章 失败复盘：抽取错漏、归并过度、删除残留、token 爆炸

### 一、本章目标与前置

本章目标有四点：第一，掌握图 RAG 上线后四类典型故障的识别口径——抽取错漏、归并过度、删除残留、token 爆炸，每类故障先看现象计数，再定位根因层级，最后给出修法与评测口径；第二，理解抽取召回率在金标准与预测实体集合上的计算方式，precision 与 recall 此消彼长的取舍；第三，搞清名称规范化与实体消歧的边界：规范化只做字符层归一，跨文档消歧需要别名映射与描述对齐；第四，把删除一致性的判定口径讲透：被其他文档引用的实体保留，最后一处引用消失后才回收，孤立判定以来源片段是否存活为准，而不是只看本次被删集合。

前置知识：已完成第 3 章实体关系抽取与失败修复、第 4 章归并与建图、第 7 章增量更新与删除一致性、第 12 章上下文组装与预算裁剪、第 22 章图构建评测。本章对应 demo 为 `demos/demo_26_failure_review.py`，快照为 `outputs/expected/demo_26_failure_review.txt`；四类故障均在 mini_lightrag 内存离线环境复现，不引用真实仓库运行结果。

故障复盘在工程上的价值是把"感觉答案不准"拆成可定位的层级问题。抽取错漏发生在入库阶段：实体没被抽出来，后续 local、global 检索都找不到它；归并过度发生在归并阶段：不同实体被当成同一个节点，关系串错；删除残留发生在生命周期阶段：文档下线后图谱与向量里留下孤儿节点；token 爆炸发生在组装阶段：上下文条目过多，prompt 成本上升、延迟增加。四类故障对应四个不同的修复动作，混在一起会导致调优方向错位。本章按现象、根因、修法三段式逐类拆解。

排查顺序上建议先沿生命周期倒推：先看入库基线计数是否异常，再看检索命中明细，最后看生成上下文。抽取错漏与归并过度都发生在入库侧，症状可能都表现为检索不到目标实体，但前者是节点缺失，后者是节点被错并，二者在图谱上的计数与邻居关系完全不同；删除残留属于生命周期侧，症状是下线文档后仍能搜到旧信息；token 爆炸属于组装侧，症状是 prompt 变长、延迟上升、成本上涨。四类故障在监控上各有可挂的指标：入库侧看抽取召回与重复率，生命周期侧看删除后计数是否归零，组装侧看上下文条目数与裁剪条数。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 抽取召回率 | 金标准实体被预测集合召回的比例；金标准为空时记 0 | `eval.py` |
| 名称规范化 | NFKC、全角转半角、空白折叠、统一小写的字符层归一 | `merge.py` |
| 实体归并 | 同名实体合并为一个节点，描述按句子级去重合并 | `merge.py` |
| 删除一致性 | 文档删除后 chunk 向量、状态、画像 KV、图节点边同步清理 | `pipeline.py` |
| 孤立节点 | 无邻居且来源片段已不在 chunk KV 中的实体，应被回收 | `pipeline.py` |
| token 预算裁剪 | 合并去重后按总额度对子上下文排序，超预算条目计入 dropped | `query.py` |
| gleaning | 二轮补抽；真实侧仅判大于 0，最多追加一轮补抽 | `extract.py` |
| 容错解析 | 坏 JSON 本地修复，不可恢复时回退告警空结果，不二次调模型返工 | `extract.py` |

### 三、真实源码逐段讲解

先看抽取产物的容错路径。真实侧抽取返回的 JSON 经 `tolerant_load_json_dict` 剥围栏、容忍前后缀散文、json_repair 修残缺对象；不可恢复时返回空 dict 并记 warning，不会触发二次模型修复。mini 的 `parse_extraction_json` 容忍围栏、尾逗号、单引号，竖线记录格式兜底；无任何可识别记录时抛 `ExtractionError`，文案固定为 `invalid extraction json: <reason>`。

**`mini_lightrag/extract.py · 第 100–115 行`（mini 内核）**

````python
def parse_extraction_json(text: str, source_id: str = "") -> Dict[str, List[Dict[str, Any]]]:
    """解析 LLM 抽取产物，返回 ``{"entities": [...], "relations": [...]}``。

    容忍：```json 围栏、尾逗号、单引号；JSON 对象优先，竖线记录兜底。
    失败抛 ``ExtractionError("invalid extraction json: <reason>")``。
    """
    if not text or not text.strip():
        raise ExtractionError("invalid extraction json: empty response")
    fenced = _strip_fence(text)
    try:
        data = _loads_lenient(fenced)
    except ExtractionError:
        # 竖线记录格式兜底；无任何可识别记录则视为非法抽取产物。
        records = parse_pipe_records(text, source_id)
        if not records["entities"] and not records["relations"]:
            raise ExtractionError("invalid extraction json: unrecognized record format")
````

抽取错漏的根因往往不是解析失败，而是模型本身漏抽。评测侧按实体名集合统计召回：金标准实体集合与预测实体集合求交集，交集除以金标准大小。漏抽两个实体时召回率下降，precision 仍可能为 1，因为预测出的实体都正确。修法分两层：入库侧补 gleaning 二轮补抽并校验实体类型覆盖；评测侧沉淀金标准集合，按版本回归抽取召回，而不是凭单条样例判断抽取质量。

**`mini_lightrag/eval.py · 第 77–95 行`（mini 内核）**

```python
def extraction_report(gold: Dict[str, Any], pred: Dict[str, Any]) -> Dict[str, float]:
    """抽取质量报告：实体 / 关系的 P、R、F1、覆盖、重复率。

    Args:
        gold: ``{"entities": [...], "relations": [...]}`` 金标准。
        pred: 同结构预测结果。

    Returns:
        含 ``entity_precision/recall/f1``、``relation_precision/recall/f1``、
        ``coverage``（金标准被预测覆盖比例）、``duplicate_rate``（预测重复率）。
    """
    gold_ent = _entity_names(gold.get("entities", []))
    pred_ent = _entity_names(pred.get("entities", []))
    gold_rel = _relation_keys(gold.get("relations", []))
    pred_rel = _relation_keys(pred.get("relations", []))

    ent_p, ent_r = precision_recall(gold_ent, pred_ent)
    rel_p, rel_r = precision_recall(gold_rel, pred_rel)

```

再看删除一致性的真实侧锚点。真实侧 `adelete_by_doc_id` 删除文档及其 chunks、图谱派生数据；幸存 chunk 的抽取缓存缺失时会重抽，失败留下 DELETING 状态待重试。跨后端一致性与引用计数是真实侧的工程复杂度，mini 用来源片段存活判定做教学镜像：被其他存活片段或关系引用的实体保留，最后一处引用消失后一并回收。

**`lightrag/lightrag.py · 第 8948–8950 行`（真实源码）**

```python
    async def adelete_by_doc_id(
        self, doc_id: str, delete_llm_cache: bool = False
    ) -> DeletionResult:
```

mini 的实体清理规则在源码里写得很明确：遍历全部节点，有邻居的跳过；无邻居时，若来源片段属于本次被删集合，或来源片段已不在剩余 chunk KV 中，才回收节点。这一规则修正了早期的错误口径：只按本次被删 chunk 的 source_id 判孤立，会留下后来失去引用的孤儿节点。

**`mini_lightrag/pipeline.py · 第 263–275 行`（mini 内核）**

```python
        # 3) 实体节点清理：失去全部邻居，且其来源片段已被删除或已不存在于 chunk KV。
        #    规则用「来源片段是否仍存活」而不是「本次是否被删」，保证跨文档共享实体
        #    （首个来源片段先删、后续来源片段后删）在所有引用片段都消失后也能被回收。
        remaining_chunks = set(self.chunk_kv.keys())
        removed_entities: List[str] = []
        for name in sorted(self.graph.nodes):
            node = self.graph.nodes[name]
            if self.graph.neighbors(name, k=1):
                continue
            if node.source_id in deleted_set or node.source_id not in remaining_chunks:
                self.graph.nodes.pop(name, None)
                removed_entities.append(name)
                self.entity_kv.delete(name)
```

归并过度的根因在字符层规范化与实体消歧之间的落差。`normalize_name` 做 NFKC、全角转半角、空白折叠、小写，同名即合并；它不做别名表、同义词聚类与描述对齐。真实侧归并阶段有别名映射、描述对齐与跨文档消歧，mini 只做字符层归一，因此教学案例中全角空格、大小写差异的同名记录会被合并为一条。工程上若两个实体业务上不同，仅靠字符规范化无法区分，必须在归并前补充别名映射或在抽取后人工核对。token 爆炸则是组装阶段的预算问题：候选证据过多时，按子预算与总额度排序裁剪，超预算条目计入 dropped；评测侧要同时记录召回条数与裁剪条数，避免裁剪把关键证据丢掉而无人察觉。

四类故障的检测信号要分开记。抽取错漏的信号是金标准实体召回下降、图谱节点数少于预期；归并过度的信号是不同业务实体被并到同一节点，节点邻居关系出现跨业务串联，描述合并后语义混杂；删除残留的信号是文档下线后图谱节点、画像 KV、向量桶计数不归零，旧实体仍出现在检索结果；token 爆炸的信号是上下文条目数持续走高、dropped 条数增大、prompt token 与延迟同步上涨。对应修法也要分层：入库侧靠 gleaning 补抽、实体类型校验与金标准回归，归并侧靠别名映射与描述对齐，生命周期侧靠来源片段存活判定与四类存储同步清理，组装侧靠子预算分配与裁剪记录。真实侧的异常体系把存储失败、抽取失败、查询冲突分别映射到不同 HTTP 状态码，mini 的 errors.py 同样按校验、未找到、存储、抽取、查询、冲突六类固定文案，便于故障定位时按异常类型分层。

### 四、动手验证

对应 demo 为 `demos/demo_26_failure_review.py`，快照为 `outputs/expected/demo_26_failure_review.txt`。在工程根目录运行 `python3 demos/run_all.py --check --only demo_26`，结果与快照逐行比对。

26.1 故障一：抽取错漏。快照 phenomenon 为 `entity_precision: 1.0, entity_recall: 0.846154`；root_cause 写明"抽取脚本 / 模型漏掉 2 个实体，召回缺口直接体现在 entity recall"；fix 为"补 gleaning 二轮补抽 / 校验实体类型覆盖；评测侧按实体名集合统计 recall"。召回率 0.846154 对应漏抽缺口落在实体名集合交集上，precision 为 1 表示已抽出的实体没有错误。

26.2 故障二：归并过度。raw_names 为 `["星舟物流", "星舟物流", "星舟物流　"]`，normalized_sample 三条均为"星舟物流"；phenomenon 为 `merged_entities: 1, raw_records: 3`；root_cause 写明"normalize_name 做 NFKC / 全角转半角 / 空白折叠 / 小写，同名即合并，无别名表"；fix 为"跨文档实体消歧需别名映射与描述对齐；mini 不做同义词聚类，同名即视为同一实体"。

26.3 故障三：删除残留。删 doc-b 后快照计数为 `entities: 10, entity_kv: 10, relation_kv: 8, relations: 8, vectors: 21`；冷藏车厢保留标记 `refrigerator_car_kept: true`，source 为 `chk-0002`，degree 为 1；root_cause 写明"冷藏车厢仍被 doc-d 的调度系统关系引用（degree>0），删除时按邻居存在性保留；其来源片段 chk-0002 已随 doc-b 移除"。四篇全删后 after_delete_all 为 `chunks: 0, documents: 0, entities: 0, entity_kv: 0, relation_kv: 0, relations: 0, vectors: 0`。fix 写明修复口径：孤立判定按来源片段是否存活（无邻居且 source_id 所属 chunk 已不在 chunk_kv），被其他文档引用的实体保留，四篇删完计数回基线零点；old_rule_note 逐字写明"旧口径只按本次被删 chunk 的 source_id 判定孤立，会留下后来失去引用的孤儿节点；该口径已判为错误实现"。

26.4 故障四：token 爆炸。raw_candidates 为 23；budget_200 为 `dropped: 11, kept: 7, token_estimate: 195`；budget_1200 为 `dropped: 0, kept: 18, token_estimate: 672`；budget_100000 为 `dropped: 0, kept: 18, token_estimate: 672`。root_cause 写明"上下文预算有限时超预算证据被裁剪；预算过大则上下文膨胀、prompt token 与成本上升"；fix 为"按 entity/relation/chunk 子预算分配；超预算条目计入 dropped，评测侧同时记录召回与裁剪条数"。

三处口径要守住：其一，0.846154 是 mini 脚本语料上的实体召回，不代表真实模型抽取水平；其二，归并过度的演示只证明字符层规范化的边界，真实跨文档消歧能力不能由 mini 镜像外推；其三，预算 1200 与 100000 下保留条数同为 18，说明候选总量有限时放宽预算不再增加条目，预算过大的成本风险要在更大语料上观察。可做的小实验（不改快照）：把预算从 200 逐步上调，观察 kept 条数与 token_estimate 的递增拐点。

生产环境的故障预防要在上线前就位。入库侧沉淀金标准实体与关系集合，每次分块策略、抽取模型、提示词改动后跑抽取召回回归；归并侧维护别名表与跨文档消歧规则，对高频节点做人工核对；生命周期侧把删除后计数归零作为上线验收项，定时巡检孤儿节点；组装侧按实体、关系、片段分别设子预算，把裁剪条数纳入可观测指标，发现 dropped 异常增大时回查检索召回。本章快照数值只用于演示故障口径与修法路径，真实模型、真实语料上的故障基线必须在自己的评测集上测得，不能用 mini 脚本语料的召回率、合并条数替代。

### 五、自测题与答案

1. 抽取错漏故障的快照 precision 与 recall 各是多少？召回缺口体现在哪一侧？
答：entity_precision 1.0、entity_recall 0.846154；缺口在召回侧，即金标准实体中有未被抽出的条目，precision 为 1 表示已抽出的实体均正确（快照 26.1 phenomenon）。

2. 归并过度实验中原始记录与归一后记录各有几条？根因是什么？
答：raw_records 3 条，merged_entities 1 条；根因是 normalize_name 只做 NFKC、全角转半角、空白折叠、小写，同名即合并，无别名表与同义词聚类（快照 26.2；`merge.py` normalize_name）。

3. 删除一致性实验中删 doc-b 后冷藏车厢为何保留？它的来源片段与度数是什么？
答：冷藏车厢仍被 doc-d 的调度系统关系引用，degree 为 1，按邻居存在性保留；source 为 chk-0002，该片段已随 doc-b 移除（快照 26.3 refrigerator_car_kept、source、degree）。

4. 正确的孤立判定口径与旧错误口径分别是什么？
答：修复口径为无邻居且 source_id 所属 chunk 已不在 chunk_kv（或属于被删集合）才回收；旧口径只按本次被删 chunk 的 source_id 判孤立，会留下后来失去引用的孤儿节点，已判为错误实现（快照 26.3 old_rule_note；`pipeline.py` 实体清理步骤）。

5. token 爆炸实验在三档预算下各保留多少条？预算裁剪条目记在哪？
答：预算 200 保留 7 条、dropped 11；预算 1200 保留 18 条、dropped 0；预算 100000 保留 18 条、dropped 0；超预算条目计入 dropped，评测侧同时记录召回与裁剪条数（快照 26.4）。

## 第 27 章 横向对比：Microsoft GraphRAG、RAGFlow GraphRAG、LlamaIndex PropertyGraph

### 一、本章目标与前置

本章目标有四点：第一，在静态维度上把 LightRAG 与 Microsoft GraphRAG、RAGFlow GraphRAG、LlamaIndex PropertyGraph 放到同一张对照表，按图构建方式、是否社区报告、检索模式、默认后端、评测内置程度五个维度逐项定位；第二，分清仓库内可核验事实与仓库外未核验信息：哪些结论有源码锚点，哪些第三方版本号、参数表、benchmark 数字本教程不写；第三，理解 LightRAG 与传统 GraphRAG 路线的核心取舍：不做社区聚类与社区报告，按需在 local、global 路径上取图证据，以降低索引期与查询期的 LLM 调用；第四，掌握横向对比的写作纪律：第三方侧只列维度名，能力与版本一律标注"本教程未联网核验"，不把仓库外数据写进教程当源码事实。

前置知识：已完成第 1 章定位与成本模型、第 4 章归并与建图、第 11 章五模式、第 19 章后端选型、第 22 与 23 章评测口径。本章对应 demo 为 `demos/demo_27_compare_products.py`，快照为 `outputs/expected/demo_27_compare_products.txt`；对照表中 LightRAG 侧条目带源码锚点，第三方侧全部标注未核验。

横向对比最容易犯的错误是拿宣传口径压源码事实。本章先界定每条结论的证据等级：仓库内 README、源码、evaluation 脚本可核验的，给出文件锚点；仓库内未出现的第三方信息，只列对照维度不填能力结论。工程面试中被问"你了解的几个图 RAG 产品差别"，稳妥的回答方式是先讲自己在教程内核验过的机制维度，再说明第三方版本与评测数据需要联网核对，不在证据不足时下优劣结论。

对照表的维度选择对应一套 RAG 系统的完整链路。图构建方式回答"图谱怎么建"：是 LLM 抽取实体关系后归并，还是先聚类再汇总；是否社区报告回答"证据以什么形态组织"：是离线社区摘要，还是按需取实体邻居与关系主题；检索模式回答"查询怎么走到答案"；默认后端回答"数据落在什么存储上"；评测内置程度回答"框架自带哪些质量度量"。五个维度覆盖入库、检索、存储、评测四段，足以支撑一次机制层面的产品对比；版本号、参数表、benchmark 分数属于另一层证据，需要联网查阅官方文档与复现报告，不在本教程源码核验范围内。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 知识图谱 RAG | 以实体关系图为检索骨架、叠加 chunk 向量的 RAG 路线 | `lightrag/kg` |
| 社区报告 | 图社区聚类后生成的摘要型证据；LightRAG 无此路线 | `README.md` |
| 属性图 | PropertyGraph，实体带类型与属性、边带关系的图结构 | 对照产品（未核验） |
| 后端组合 | KV、向量、图、文档状态四类存储各自可选后端的组合 | `lightrag/kg/__init__.py` |
| 离线召回评测 | 以 oracle 文档集合为真值的检索检查 | `lightrag/evaluation` |
| RAGAS 指标 | faithfulness、answer_relevance 等由外部 RAGAS 库打分的指标 | `lightrag/evaluation` |
| 静态对照 | 不跑运行结果、按机制维度组织的产品对比 | 本章 |
| 未核验口径 | 第三方版本号、参数表与 benchmark 数字不写入教程的纪律 | 本章 |

### 三、真实源码逐段讲解

先看 LightRAG 仓库自述的定位。README 开篇写明 LightRAG 是 lightweight knowledge-graph RAG framework，是 Microsoft GraphRAG 的高效替代（efficient alternative），双层架构同时管理知识图谱与向量嵌入。这句自述是仓库内可核验的定位陈述，但它只描述框架自身目标，不等同于第三方评测结论。

**`README.md · 第 293–293 行`（真实源码）**

```markdown
LightRAG is a lightweight knowledge-graph RAG framework and an efficient alternative to Microsoft GraphRAG. It adopts a dual-layer architecture to manage both knowledge graphs (KGs) and vector embeddings, effectively bridging the gap between traditional vector-based RAG and graph-based RAG approaches. Designed for high scalability, LightRAG addresses key challenges in large-scale graph indexing and retrieval, including heavy computational overhead, slow response times, and the high cost of incremental updates. While supporting large datasets, LightRAG can still deliver exceptionally high RAG quality, even when paired with a 30B open-source large language model (LLM).
```

社区报告路线的取舍在 README 成本定位里有明确表述：LightRAG 不依赖低效的社区报告与多跳推理来回答复杂查询，以此降低索引期与查询期的 LLM 调用。源码层面仓库内无 Leiden 等社区聚类实现，节点 label 就是实体类型或节点名，popular labels 按节点度数排序。这与先离线建社区摘要、查询期再按社区汇总的 GraphRAG 路线形成机制性差异。

两种路线各有适用前提。社区报告路线在文档量大、需要高层主题归纳时，把聚类摘要预先沉淀，查询期按社区汇总取证据，索引期成本较高；按需取图证据路线不做离线摘要，查询期沿实体一跳邻居与关系主题取证据，索引期只做抽取归并，成本前置较少。LightRAG 的取舍是把索引期的社区聚类成本省下来，把证据组织交给查询期的模式检索；代价是跨文档主题归纳的覆盖面依赖关系主题检索的命中质量。这个取舍在对照表"是否社区报告"维度上只陈述 LightRAG 侧事实，第三方路线的社区聚类实现细节不在本教程核验范围内。

评测内置程度上，仓库内 `lightrag/evaluation/` 只有三类脚本：对接 RAGAS 的答案质量打分（faithfulness、answer_relevance、context_recall、context_precision）、离线 oracle 召回检查、配对 run 对比；仓库内没有图构建侧的抽取 precision、recall、覆盖率、重复率指标函数，也没有五模式并排对比的评测 harness，端到端评测脚本固定请求模式为 mix。这一点在第 22、23 章已按 mini 契约讲，本章对比时同样不得反写为真实侧能力。

默认后端维度上，仓库默认组合全是本地零依赖实现：KV 为 JsonKVStorage，向量为 NanoVectorDBStorage，图为 NetworkXStorage，文档状态为 JsonDocStatusStorage；生产可替换为 PostgreSQL、Redis、Mongo、OpenSearch、PGVector、Milvus、Qdrant、Neo4j、Memgraph 等组合，后端枚举分 KV、图、向量、文档状态、配置五类。默认组合是开发基线，不是生产部署形态；对照表里这一维度只描述 LightRAG 侧枚举与默认值，不替第三方产品描述其后端选型。

再看 LlamaIndex 在仓库内的角色。docs/ProgramingWithCore.md 写明 LightRAG 支持与 LlamaIndex 集成，对应 `llm/llama_index_impl.py`；它是把 LlamaIndex 作为 LLM 或 embedding 接入集成，而不是把 LlamaIndex PropertyGraph 作为对照产品。仓库内未出现 RAGFlow GraphRAG、LlamaIndex PropertyGraph 的版本号、参数表或 benchmark 数字。

**`docs/ProgramingWithCore.md · 第 592–594 行`（真实源码）**

```markdown
#### LlamaIndex

LightRAG supports integration with LlamaIndex (`llm/llama_index_impl.py`):
```

mini 侧的五模式枚举把机制差异压成五个字面量：naive、local、global、hybrid、mix；真实侧字面量另有 bypass 旁路。对照表里检索模式维度只描述 LightRAG 侧枚举与默认值，第三方侧不填模式清单。

**`mini_lightrag/query.py · 第 44–52 行`（mini 内核）**

```python
class QueryMode(str, Enum):
    """查询模式枚举，对应真实侧 ``QueryParam.mode``。"""

    NAIVE = "naive"
    LOCAL = "local"
    GLOBAL = "global"
    HYBRID = "hybrid"
    MIX = "mix"

```

仓库内可核验的对比表条目还包括：README 自述评测结论为在农业、计算机科学、法律、混合领域优于 NaiveRAG、RQ-RAG、HyDE、GraphRAG，方法与复现指向 docs/Reproduce.md；README Overall Performance Table 给出 GraphRAG 与 LightRAG 在四领域 Comprehensiveness、Diversity、Empowerment、Overall 的百分比对照，引用时必须带 README 出处。第三方产品的能力、版本、性能数字不在仓库证据范围内，本章对照表一律留未核验标记。

README 那张性能对照表是仓库自述复现结果，数据集来源、查询生成脚本与评测模型口径记录在 docs/Reproduce.md，属于仓库内可追溯的复现链路，但仍不是独立第三方评测。引用这类表格时要带上数据集与复现条件，不能把百分比抽出来写成"某版本领先多少"。对照 RAG 路线的 NaiveRAG、RQ-RAG、HyDE 同属仓库 README 提及的基线方法，仓库内没有这些方法的版本号与参数；跨产品的优劣结论必须在自己的评测集、自己的模型与语料上复测后再下，这也是本章把第三方列留空的根本原因。

### 四、动手验证

对应 demo 为 `demos/demo_27_compare_products.py`，快照为 `outputs/expected/demo_27_compare_products.txt`。在工程根目录运行 `python3 demos/run_all.py --check --only demo_27`，结果与快照逐行比对。

27.1 静态对照表共六个维度。图构建方式维度：LightRAG 侧为"LLM 抽取实体/关系 JSON，跨文档归并建图；无社区聚类，标签为实体类型/节点名"；是否社区报告维度：LightRAG 侧为"无社区报告；不走超边/社区摘要路线（README.md L299）"；检索模式维度：LightRAG 侧为"naive / local / global / hybrid / mix（另有 bypass 旁路），默认 mix"；默认后端维度：LightRAG 侧为"JsonKVStorage + NanoVectorDBStorage + NetworkXStorage + JsonDocStatusStorage（本地零依赖基线）"；评测内置程度维度：LightRAG 侧为"RAGAS 答案质量 + 离线 oracle 召回 + 配对 run 对比；无图构建抽取 precision/recall/重复率指标"；第三方对比标注口径维度：LightRAG 侧为"仓库内无 RAGFlow / LlamaIndex PropertyGraph 版本号或 benchmark；LlamaIndex 仅作 LLM/embedding 集成"。

对照表三列第三方——llamaindex_propertygraph、microsoft_graphrag、ragflow_graphrag——六行均为"本教程未联网核验"。Microsoft GraphRAG 一行在 LightRAG 对比口径列仅注明"仓库自述为高效替代（README.md L293），未引用第三方评测数字"。27.2 对比纪律声明：unverified_products 为 `["Microsoft GraphRAG", "RAGFlow GraphRAG", "LlamaIndex PropertyGraph"]`；no_version_numbers 写明"第三方侧不写版本号、参数表与 benchmark 数字"；no_benchmark 写明"仓库自述评测指向 docs/Reproduce.md；本教程不补仓库外数字"；llamaindex_note 写明"LightRAG 仓库内 LlamaIndex 仅为 LLM/embedding 接入集成，不是 PropertyGraph 对照产品"。

27.3 第 28 章复用指针：demo_25 供求职讲"模式覆盖与成本取舍"，demo_26 供讲"图 RAG 常见失败与排查"，demo_27 供讲"横向维度与未核验口径"。快照 dimension_anchors 把六个维度分别挂到锚点：图构建方式对应 operate.py 抽取与归并阶段；是否社区报告对应 README L299 与无 Leiden 聚类；检索模式对应 base.py L96-104 与 operate.py 五模式路径；默认后端对应 lightrag.py L890-899；评测内置程度对应 evaluation 三脚本；第三方口径对应 README L293 与 docs/ProgramingWithCore.md L592-594。

两处口径要守住：其一，README 表格里的百分比是仓库自述复现结果，引用时必须标注出处，不能当成独立第三方评测；其二，对照表不输出第三方优劣结论，第 28 章只复用模式覆盖、成本取舍与故障排查表达。可做的小实验（不改快照）：任选一个对照维度，在仓库源码中找到对应实现或注释，写出一条可核验锚点。

面试表达上，横向对比题建议按"维度、锚点、边界"三段回答。先讲五个机制维度各自的含义，再给 LightRAG 侧可核验锚点，最后说明第三方产品的版本与评测数据需要联网核对、本教程不做优劣判断。被追问"LightRAG 和某产品谁更好"时，稳妥的回答是：产品选型要看业务问题类型、语料关系密度、可接受的索引成本与已有存储栈，横向静态对比只能提供机制背景，最终结论要回到自己的评测集复测。这样回答既展示了对机制维度的理解，也守住了证据边界。

### 五、自测题与答案

1. LightRAG 仓库内可核验的自我定位是什么？出自哪一锚点？
答：轻量知识图谱 RAG 框架，Microsoft GraphRAG 的高效替代，双层架构同时管理图谱与向量嵌入；出自 README.md L293（快照 27.1 self_positioning）。

2. LightRAG 为什么说自己不依赖社区报告？源码层面有无社区聚类实现？
答：README L299 写明不依赖低效社区报告与多跳推理以降低 LLM 调用；源码内无 Leiden 等社区聚类实现，节点 label 为实体类型或节点名（快照 27.1 是否社区报告行；PITFALLS P1-9）。

3. 仓库内 evaluation 子包内置哪三类评测？明确没有哪类图构建指标？
答：RAGAS 答案质量打分、离线 oracle 召回检查、配对 run 对比；没有图构建抽取 precision、recall、覆盖率、重复率指标函数，也没有五模式并排 harness（快照 27.1 评测内置程度行；PITFALLS P3-5、P3-7）。

4. LlamaIndex 在 LightRAG 仓库内是什么角色？为什么不能把它写成 PropertyGraph 对照产品？
答：仅作为 LLM/embedding 接入集成，对应 llm/llama_index_impl.py；仓库内未出现 LlamaIndex PropertyGraph 的版本号或参数，docs/ProgramingWithCore.md L592-594 只说明集成关系（快照 27.2 llamaindex_note）。

5. 本章对照表第三方列为什么全部标注"本教程未联网核验"？
答：仓库内无 RAGFlow GraphRAG、LlamaIndex PropertyGraph 的版本号、参数或 benchmark 数字；对比纪律要求第三方侧不写版本号、参数表与 benchmark，不补仓库外数字（快照 27.2 no_version_numbers、no_benchmark）。

## 第 28 章 求职面试表达：图 RAG 何时值得、怎么量化收益

### 一、本章目标与前置

本章目标有四点：第一，把前四篇工程知识转成面试可表达的判断框架：图 RAG 什么时候值得上、什么时候纯向量 RAG 就够，选型时按哪些信号决策；第二，掌握收益量化的指标框架：检索召回、答案忠实度、引用覆盖、成本与延迟分别怎么度量，哪些是仓库内可核验的能力，哪些是 mini 教学镜像的代理口径；第三，形成五模式选型与 token 成本的口头表达：不同问题类型对应哪类检索路径，预算参数怎么影响上下文规模；第四，立住面试表达边界：不把 mini 的哈希嵌入、脚本 LLM、内存存储、代理指标说成生产能力，被追问未落地部分时直接说明现状与补齐路径。

前置知识：已完成第 25 章综合案例、第 26 章故障复盘、第 27 章横向对比；本章无独立 demo，动手验证节复用 demo_25、demo_26、demo_27 的快照数字，配合本章真实侧源码锚点组织模拟面试问答。本章不引入新的产品能力，只做归纳与表达组织。

求职表达的核心是结论先行、证据跟随。面试官追问时通常沿三条线展开：项目定位（你做的系统是什么、解决什么问题）、技术链路（对象怎么归属、检索怎么走到答案）、取舍边界（成本怎么控、哪些能力当前没做到）。本章按这三条线把前面章节的锚点与快照数字组织成可复述的口径，每条说法都能回到源码行号或 demo 快照，避免空泛自评。

自评时把"理解的机制"和"动手跑过的链路"分开陈述。教程内可复现的部分包括入库基线计数、五模式命中明细、四类故障复盘、横向对照维度，这些可以讲成自己动手跑通的工程经验；真实侧的异步并发、多后端持久化、RAGAS 打分、多模态解析属于理解机制但未在本机落地的部分。表达尚未落地的能力时给出补齐路径，比如"可以通过接入真实 embedding 模型、替换持久化后端、跑评测集回归来补齐"，比泛泛展示架构图更有说服力。常见陷阱是把框架功能清单当成自己的项目经验，面试中被追问一个字段归属、一条裁剪规则就会露怯，因此每个说法都要能落到具体锚点。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 收益量化 | 检索召回、忠实度、引用覆盖、成本延迟四类指标的度量框架 | `eval.py` |
| 图 RAG 适用边界 | 多跳关联、跨文档关系密集、需要实体级证据的场景 | 本章 |
| 查询模式选型 | 按问题类型与成本约束在五种模式间选择 | `query.py` |
| 预算参数 | top_k、chunk_top_k、实体/关系/总额度等查询预算字段 | `types.py` |
| 角色路由 | extract、keyword、query、vlm 四个角色可绑定不同模型 | `llm.py` |
| 面试表达边界 | 不把 mini 简化实现包装成生产能力的表达纪律 | 本章 |
| 代理指标 | 词项覆盖口径的教学指标，不等于 RAGAS faithfulness | `eval.py` |
| 默认后端基线 | 本地零依赖的四类默认存储组合 | `lightrag/lightrag.py` |

### 三、真实源码逐段讲解

先讲选型判断。图 RAG 值得上的信号是：问题需要跨文档串联实体与关系（如"A 公司的专线服务了哪些客户合同"）、答案证据落在实体或关系主题上、纯向量召回对跨片段关联乏力。如果问题大多是单点事实查询、文档之间关系稀疏，纯向量 RAG 加好的分块与重排通常已经够用，图谱索引的抽取与归并成本未必划算。真实侧 `QueryParam` 支持 local、global、hybrid、naive、mix、bypass 字面量，默认 mix；mini 枚举五种模式。

**`lightrag/base.py · 第 96–104 行`（真实源码）**

```python
class QueryParam:
    """Configuration parameters for query execution in LightRAG."""

    mode: Literal["local", "global", "hybrid", "naive", "mix", "bypass"] = "mix"
    """Specifies the retrieval mode:
    - "local": Focuses on context-dependent information.
    - "global": Utilizes global knowledge.
    - "hybrid": Combines local and global retrieval methods.
    - "naive": Performs a basic search without advanced techniques.
```

收益量化要分检索侧与生成侧。检索侧看召回：金标准实体或文档集合被各模式召回的比例；生成侧看忠实度与引用覆盖。真实侧 RAGAS 指标由外部库打分，mini 的 faithfulness_proxy 只是答案实词被上下文覆盖的比例，属代理口径，面试时不能说自己实现了忠实度评分模型。成本侧看 prompt token、response token、LLM 调用数与上下文条目数，对应 demo_25 快照的成本表。

指标框架要成对讲，避免只看单一分数。检索侧召回高但排序靠后，需要看 MRR 或位置加权指标；生成侧忠实度高但引用覆盖低，说明答案可能脱离证据；成本侧只看单次 prompt token 不够，还要看 LLM 调用次数与端到端延迟。真实侧仓库内置的是 RAGAS 答案质量、离线 oracle 召回与配对 run 对比三类，图构建抽取指标需要自建金标准集合回归；mini 的 eval.py 提供 precision、recall、F1、覆盖、重复率、检索对比与忠实度代理的确定性计算，用于教学演示口径，数值不与真实评测结果并列。

**`lightrag/constants.py · 第 67–74 行`（真实源码）**

```python
DEFAULT_TOP_K = 40
DEFAULT_CHUNK_TOP_K = 20
DEFAULT_MAX_ENTITY_TOKENS = 6000
DEFAULT_MAX_RELATION_TOKENS = 8000
DEFAULT_MAX_TOTAL_TOKENS = 30000
DEFAULT_COSINE_THRESHOLD = 0.2
DEFAULT_RELATED_CHUNK_NUMBER = 5
DEFAULT_KG_CHUNK_PICK_METHOD = "VECTOR"
```

预算基线默认值在源码常量里：实体/关系 top_k 40、chunk top_k 20、实体 token 上限 6000、关系 token 上限 8000、总额度 30000、余弦阈值 0.2、相关片段数 5。这些默认值是理解成本上限的锚点；真实侧 chunk 可用额要从总额度里扣系统提示、图谱上下文、查询文本与 buffer。mini 的 QueryParam 默认 top_k 5、总额度 1200，是教学口径，数值不与真实默认值直接比较。

**`mini_lightrag/eval.py · 第 128–140 行`（mini 内核）**

```python
def retrieval_report(mode_runs: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """五种模式检索对比报告。

    Args:
        mode_runs: 每条 ``{"mode": str, "retrieved": int, "relevant": int,
            "hits": int}``；``relevant`` 为该命中间集中命中的相关条目数。

    Returns:
        每模式 recall@k / precision，以及全模式均值；键按模式排序。
    """
    report: Dict[str, Any] = {}
    recalls: List[float] = []
    precisions: List[float] = []
```

角色路由在真实侧注册键为 extract、keyword、query、vlm，对应 env 前缀 EXTRACT、KEYWORD、QUERY、VLM；未配置的角色回落基础模型。工程表达上可以讲：抽取任务对模型能力要求高于传统 RAG，因此角色化配置允许把强模型给抽取、快模型给查询。mini 的 RoleLLM 只保留四角色路由位与记账能力，不接真实模型。

数据归属与后端基线是链路表达的另一组锚点。真实侧 KV、向量、图、文档状态各有独立命名空间，默认组合全是本地零依赖实现；生产可按后端枚举替换。讲架构时可以按"文档进 KV 与 chunk 向量，实体关系进图谱与画像 KV，查询按模式从图或向量取上下文"的顺序描述，而不是罗列组件名。mini 用内存字典演示同样的归属划分，不做持久化，这一边界在面试中要主动说明，避免把内存镜像说成可上线的存储方案。

面试中还要准备"项目难点"类问题。本教程语境下的难点不是调通某个模型，而是把入库、检索、生成、生命周期几条线的对象归属对齐：Chunk、实体、关系、画像、向量、查询上下文分别挂在哪一级，删除时哪些对象保留、哪些回收，预算裁剪把哪些证据丢掉。回答难点按现象、根因、处理、验证四步说，对应第 26 章四类故障的复盘口径。

### 四、动手验证

本章无独立 demo，复用三份快照：`outputs/expected/demo_25_capstone_five_modes.txt`、`demo_26_failure_review.txt`、`demo_27_compare_products.txt`。可运行 `python3 demos/run_all.py --check --only demo_25,demo_26,demo_27` 复核快照一致性。

模拟面试问答一：图 RAG 什么时候值得用？参考口径：问题需要跨文档串联实体关系、证据落在实体或关系主题上时值得上；单点事实查询、文档关系稀疏时纯向量加好分块与重排通常够用。证据锚点：demo_25 五模式命中明细显示 local 走实体邻居、global 走关系主题、mix 再补片段向量；选型应回到自己业务问题的类型分布，而不是因为图谱概念新颖就上。

模拟面试问答二：怎么量化图 RAG 的收益？参考口径：检索侧按金标准集合统计各模式召回，生成侧看忠实度与引用覆盖，成本侧看 prompt token、LLM 调用数与上下文条目；demo_25 快照五模式合计 prompt_tokens 2661、llm_calls 5、context_items 41，可作为成本对照基线。证据边界：faithfulness 在真实侧由 RAGAS 外部打分，mini 的覆盖比例是代理指标，不能说自己实现了忠实度模型。

模拟面试问答三：五模式怎么选？参考口径：naive 纯片段向量，适合单点事实；local 围绕实体一跳邻居，适合具体实体追问；global 围绕关系主题，适合跨文档主题归纳；hybrid 合并实体与关系；mix 再补片段召回。默认 mix 覆盖最宽但 prompt token 最高，demo_25 快照 mix prompt 943 为五模式最高，选型要在覆盖与成本间权衡。

模拟面试问答四：token 成本怎么算？参考口径：真实侧总额度 30000 含系统提示、查询、图谱上下文与 buffer，实体子预算 6000、关系 8000；mini 快照 token 为字符估算。证据锚点：constants.py L67-74 预算基线；demo_25 各模式 prompt_tokens 从 282 到 943，global 最低、mix 最高。

模拟面试问答五：当前有哪些能力不能吹？参考口径：mini 用哈希嵌入不表达真实语义，ScriptedLLM 不产生模型推理，存储全在内存，评测是代理指标；真实侧的异步并发、多后端持久化、RAGAS 打分、多模态解析属于理解机制但未在本机落地的部分，表达为尚未落地的能力，不用"精通""全面掌握"这类无证据词汇。

三处表达边界要守住：其一，快照数字只用于讲口径，不外推为生产效果；其二，第三方产品对比只讲维度与未核验纪律，不报版本号与优劣；其三，被追问生产部署细节时，按第 19 章后端枚举、第 24 章生产化章节讲机制，不虚构自己的上线经历。可做的练习：任选一个模拟问答，按"结论、锚点、边界"三段写成三分钟口述稿，再请人按选型、成本、故障、评测四条线追问。

一次完整的口述回答可以按固定骨架组织：先给结论，再给链路证据，最后讲边界。以"图 RAG 什么时候值得上"为例：结论是跨文档关系密集、需要实体级证据时值得上；链路证据是 local 走实体一跳邻居、global 走关系主题、mix 再补片段向量，成本随上下文条目上升；边界是纯向量加好分块重排在关系稀疏场景已够用，选型要回到自己的问题类型分布与评测集。被追问成本、故障、评测时，分别回到 demo_25 成本表、demo_26 四类故障、demo_27 未核验口径，每个追问都有对应快照数字与源码锚点可接。

### 五、自测题与答案

1. 判断图 RAG 值得上的两类典型信号是什么？什么情况下纯向量 RAG 更合适？
答：信号是问题需跨文档串联实体关系、证据落在实体或关系主题上；单点事实查询、文档关系稀疏时纯向量加好分块与重排通常够用，图谱抽取归并成本未必划算（本章选型框架；demo_25 五模式命中明细）。

2. 收益量化分哪几侧？真实侧忠实度指标由谁计算？mini 的覆盖比例是什么口径？
答：检索侧召回、生成侧忠实度与引用覆盖、成本侧 prompt token 与调用数；真实侧 faithfulness 等由外部 RAGAS 库打分，mini 的 faithfulness_proxy 是答案实词被上下文覆盖的代理口径，不是 RAGAS 评分（`eval.py` faithfulness_proxy；PITFALLS P3-6）。

3. demo_25 快照五模式成本合计是多少？哪个模式 prompt token 最高？
答：合计 prompt_tokens 2661、response_tokens 195、llm_calls 5、context_items 41；prompt token 最高为 mix，943（快照 25.3 cost_totals 与 cost_row）。

4. 真实侧查询预算基线默认值有哪些？chunk 可用额怎么推导？
答：top_k 40、chunk_top_k 20、实体 6000、关系 8000、总额度 30000、余弦阈值 0.2；chunk 可用额为总额度扣系统提示、KG 上下文、查询文本与 buffer（`lightrag/constants.py#L67-L74`；PITFALLS P2-4）。

5. 面试中哪些 mini 能力不能包装成生产经验？请列出至少四项。
答：哈希嵌入无语义、脚本 LLM 无模型推理、内存存储无持久化、代理指标不等于 RAGAS 评分；异步并发、多后端持久化、RAGAS 打分、多模态解析属理解机制但未落地，应表达为尚未落地的能力（KERNEL_NOTES §3 刻意简化点）。

# 附录

本附录汇总面试题速查、术语中英对照、29 个案例与章节对照、错误与异常速查、真实侧延伸阅读入口，供讲义与自测检索使用。附录表格不套五段式；行号锚点对应真实源码只读快照或 mini_lightrag 离线镜像。附录中凡涉及第三方产品的版本号、参数表与 benchmark 数字，一律标注"本教程未联网核验"，不补仓库外数字。

## 附录 A 面试题速查

下列题目覆盖索引、检索、生成、工程化、取舍与口径陷阱六类，每题附答题要点；答题要点均可回到正文对应章节、源码锚点或 demo 快照。

### 索引与抽取

1. LightRAG 真实侧默认分块尺寸与重叠是多少？P 策略是否继承该尺寸？
答：默认 CHUNK_SIZE=1200、CHUNK_OVERLAP_SIZE=100（`lightrag/lightrag.py#L1808-L1816`）；P（paragraph）策略独立使用 2000 token 尺寸，不继承 1200 上限（`lightrag/constants.py#L180-L190`；PITFALLS P1-4）。

2. 抽取返回的坏 JSON 在框架内怎么处理？抽取失败会不会二次调 LLM 返工？
答：本地容错修复：剥围栏、容忍前后缀散文、json_repair 修残缺对象；不可恢复时返回空 dict 并记 warning，不触发二次模型修复（`lightrag/operate.py#L1108-L1157`；PITFALLS P1-11）。

3. 名称规范化做了哪些字符层处理？规范化与实体消歧的边界在哪里？
答：NFKC、全角转半角、空白折叠、统一小写；规范化不做别名表、同义词聚类与描述对齐，跨文档消歧需要别名映射与描述对齐（`mini_lightrag/merge.py` normalize_name；KERNEL_NOTES §3 第 9 点）。

4. 四类业务存储分别存什么？真实侧默认后端分别是什么？
答：KV 存文档全文与实体/关系画像，向量库存实体、关系、片段向量，图库存实体节点与关系边，文档状态库存处理状态；默认依次为 JsonKVStorage、NanoVectorDBStorage、NetworkXStorage、JsonDocStatusStorage（`lightrag/lightrag.py#L890-L899`）。

5. gleaning 取值为 2 代表再补抽两轮、共三轮吗？
答：不是。`entity_extract_max_gleaning` 仅判大于 0，最多追加一轮 glean；0 关闭二轮补抽，大于 0 也只补一轮（`lightrag/operate.py#L5035-L5037`；PITFALLS P1-1）。

### 检索与组装

6. 五种查询模式各自的检索路径是什么？bypass 属于哪一类？
答：naive 只走 chunk 向量；local 用 low-level 关键词查实体与一跳邻居；global 用 high-level 关键词查关系主题；hybrid 合并 local 与 global；mix 在 hybrid 之上追加 naive chunk 召回。bypass 是不走检索的旁路，直接调查询角色 LLM，不是第六种检索模式（`lightrag/base.py#L96-L104`；PITFALLS P2-2、P2-10）。

7. 双级关键词分别服务哪条检索路径？某一清单为空时怎么兜底？
答：high-level 关键词服务 global 关系主题检索，low-level 关键词服务 local 实体检索；清单为空时跨清单兜底：local/hybrid/mix 实体查询缺 low-level 用 high-level 顶替，global 关系查询缺 high-level 用 low-level 顶替（`lightrag/operate.py#L6438-L6490`；PITFALLS P2-3）。

8. 真实侧 max_total_tokens=30000 这笔额度包含哪些部分？chunk 可用额怎么推导？
答：总额度含系统提示、查询文本、图谱上下文与 200 buffer；子预算实体 6000、关系 8000；chunk 可用额为总额度扣系统提示、KG 上下文、查询文本与 buffer（`lightrag/constants.py#L67-L74`；PITFALLS P2-4）。

9. 引用编号挂在哪类对象上？reference_id 从几开始编号？
答：引用只挂在 chunk 上，按 chunk 的 file_path 去重、按频次生成；reference_id 从 1 起编号，unknown_source 不进引用表（`lightrag/utils.py#L9385-L9439`；PITFALLS P2-9）。

10. 真实侧哪个模式额外做 chunk 向量召回？naive 模式的图谱数组是否为空？
答：只有 mix 额外追加 naive chunk 召回；naive 模式不抽关键词，entities、relations 图谱数组为空（`lightrag/lightrag.py#L7031-L7033`；PITFALLS P2-10）。

### 生成与编排

11. 多轮历史消息是否参与检索？带会话历史的请求答案缓存如何处理？
答：历史消息只进 LLM 上下文，不参与检索；带 conversation_history 的请求答案缓存完全旁路，既不读也不写；仓库没有独立的查询改写或 condense 步骤（`lightrag/operate.py#L5369-L5397`；PITFALLS P2-6）。

12. 四个角色化 LLM 角色分别是什么？未配置角色时回落到哪里？
答：注册键 extract、keyword、query、vlm，env 前缀 EXTRACT、KEYWORD、QUERY、VLM；未配置的角色回落基础 llm_model_func（`lightrag/llm_roles.py#L63-L69`；PITFALLS P2-7）。

13. mini 侧空上下文时的拒答文案是什么？
答：固定文案"证据不足：上下文中没有可依据的材料。"，返回 insufficient 标记（`mini_lightrag/query.py` run_query；TEST_ISSUES §6）。

### 工程化与评测

14. LLM 响应缓存带不带 TTL 或过期淘汰？缓存 key 是什么格式？
答：无 TTL、无 expire 淘汰；缓存 key 为 `{mode}:{cache_type}:{hash}` 扁平格式，冒号切分两段校验；清理走 gc/clean 工具与 aclear_cache/aclear_query_cache（`lightrag/utils.py#L1445-L1457`；PITFALLS P3-3）。

15. 后端枚举分哪几类？配置存储能否用 Redis 或向量后端？
答：KV、GRAPH、VECTOR、DOC_STATUS、CONFIG 五类；配置存储仅 Json/Mongo/PG/OpenSearch，Redis 被刻意排除，禁止向量后端担任；未显式设置时跟随 kv_storage，Redis 例外退回 Json（`lightrag/kg/__init__.py#L38-L52`；PITFALLS P3-10）。

16. 真实侧仓库内置了哪三类评测？图构建抽取 precision/recall/重复率指标仓库内有没有？
答：RAGAS 答案质量打分、离线 oracle 召回检查、配对 run 对比；仓库内没有图构建侧抽取 precision、recall、覆盖率、重复率指标函数，也没有五模式并排评测 harness（PITFALLS P3-5、P3-7）。

17. 真实侧 faithfulness 由谁计算？mini 的覆盖比例是什么口径？
答：faithfulness、answer_relevance、context_recall、context_precision 由外部 RAGAS 库打分，仓库内无自研忠实度判定；mini 的 faithfulness_proxy 是答案实词被上下文覆盖的比例，属代理指标，不等于 RAGAS 评分（`lightrag/evaluation/eval_rag_quality.py#L162-L165`；PITFALLS P3-6）。

### 取舍与口径陷阱

18. 图 RAG 什么时候值得上？什么情况下纯向量 RAG 更合适？
答：问题需要跨文档串联实体与关系、证据落在实体或关系主题上时值得上；单点事实查询、文档关系稀疏时，纯向量加好分块与重排通常够用，图谱抽取归并成本未必划算（第 28 章选型框架；demo_25 五模式命中明细）。

19. LightRAG 为什么不做社区报告？源码层面有无社区聚类实现？
答：README 成本定位写明不依赖低效社区报告与多跳推理以降低 LLM 调用；源码内无 Leiden 等社区聚类实现，节点 label 为实体类型或节点名（`README.md#L299`；PITFALLS P1-9）。

20. 为什么横向对比第三方产品时不写版本号、参数表与 benchmark 数字？
答：仓库内无 RAGFlow GraphRAG、LlamaIndex PropertyGraph 的版本号、参数或 benchmark 数字；对比纪律要求第三方侧只列维度，能力与版本标注未联网核验，不补仓库外数字（快照 demo_27 27.2；PITFALLS P3-11）。

21. demo_26 快照里实体召回 0.846154 能说明真实模型的抽取水平吗？
答：不能。该数值是 mini 脚本语料上的离线召回，仅演示召回口径与计算方式；真实模型抽取水平必须在自己的金标准集合与语料上回归测得（快照 26.1；KERNEL_NOTES §3 第 8 点）。

22. 真实侧默认查询模式是 naive 吗？
答：不是。QueryParam.mode 字面量含 local、global、hybrid、naive、mix、bypass，默认值为 mix（`lightrag/base.py#L96-L104`；PITFALLS P1-2）。

23. 默认存储组合能不能说成生产数据库组合？
答：不能。默认 KV、向量、图、文档状态全是本地零依赖实现；生产可替换 PostgreSQL、Redis、Mongo、OpenSearch、PGVector、Milvus、Qdrant、Neo4j、Memgraph 等组合，默认组合是开发基线（`lightrag/lightrag.py#L890-L899`；PITFALLS P3-2）。

24. 真实侧查询缓存的代码默认值与 env.example 示例行是否一致？
答：dataclass 真实默认 enable_llm_cache=True，env.example 示例行写成 false，注释才说明默认 true；抽取缓存默认 True。以代码 dataclass 默认值为准（`lightrag/lightrag.py#L1311-L1314`；PITFALLS P3-4）。

## 附录 B 术语中英对照

| 中文术语 | 英文 | 一句话说明 |
| --- | --- | --- |
| 知识图谱 RAG | Knowledge Graph RAG | 以实体关系图为检索骨架、叠加 chunk 向量的 RAG 路线 |
| 实体 | Entity | 抽取得到的图节点，带类型、描述与来源片段归属 |
| 关系 | Relation | 两个实体之间的有向边，带描述、关键词与权重 |
| 节点 | Node | 图谱中的实体顶点，度数记录相邻边数量 |
| 边 | Edge | 图谱中连接两个实体的关系连线 |
| 片段 | Chunk | 文档解析后的可检索段落，携带位置与文档归属 |
| 文档状态 | Document Status | 文档处理生命周期状态，真实侧含 pending、parsing、analyzing、processing、processed、failed、deleting 等成员 |
| 嵌入 | Embedding | 文本向量化表示；mini 为词哈希分桶，不表达真实语义 |
| 余弦相似度 | Cosine Similarity | 两向量夹角余弦，用于向量召回排序 |
| 关键词抽取 | Keyword Extraction | 从查询文本抽取 high-level / low-level 两级关键词 |
| 高层级关键词 | High-level Keywords | 服务 global 关系主题检索的主题词 |
| 低层级关键词 | Low-level Keywords | 服务 local 实体检索的具体词 |
| 局部检索 | Local Retrieval | 围绕种子实体一跳邻居取证据的检索路径 |
| 全局检索 | Global Retrieval | 围绕关系主题取证据的检索路径 |
| 混合检索 | Hybrid Retrieval | 合并 local 与 global 两类上下文的检索路径 |
| 朴素检索 | Naive Retrieval | 仅 chunk 向量召回、不走图谱的检索路径 |
| 上下文组装 | Context Assembly | 实体、关系、片段上下文合并去重并按预算裁剪 |
| 重排 | Rerank | 对初筛结果按相关度二次打分排序 |
| 引用 | Citation | 回答中绑定来源 chunk 的编号与出处标注 |
| 忠实度 | Faithfulness | 回答被证据支撑的程度；真实侧由 RAGAS 外部打分 |
| 召回率 | Recall | 金标准条目被预测集合召回的比例 |
| 精确率 | Precision | 预测结果中属于金标准的比例 |
| F1 值 | F1 Score | 精确率与召回率的调和平均 |
| 抽取画像 | Entity/Relation Profiling | 实体、关系在抽取后生成的描述与索引键画像 |
| 键值存储 | Key-Value Storage | 存文档全文、实体/关系画像与索引键的后端 |
| 向量存储 | Vector Storage | 存实体、关系、片段向量并提供近邻召回的后端 |
| 图存储 | Graph Storage | 存实体节点与关系边的后端 |
| 文档状态存储 | Doc Status Storage | 存各文档处理状态的后端 |
| 角色化 LLM | Role-based LLM | extract、keyword、query、vlm 四角色分开配置模型 |
| 二轮补抽 | Gleaning | 抽取后追加一轮补抽；真实侧仅判大于 0，最多一轮 |
| 社区报告 | Community Report | 图社区聚类后生成的摘要型证据；LightRAG 无此路线 |
| 属性图 | Property Graph | 实体带类型与属性、边带关系的图结构 |
| 增量更新 | Incremental Update | 只对新增或变更文档走抽取、归并、建图流水线 |
| 删除一致性 | Deletion Consistency | 文档删除后四类存储同步清理，被引用实体保留 |
| token 预算 | Token Budget | 查询上下文可使用的 token 总额度与子预算 |
| 作业队列 | Job Queue | 文档插入、删除等后台任务的排队与状态管理 |
| 多模态解析 | Multimodal Parsing | MinerU/Docling 等文档解析器产出图片表格 sidecar 结构 |
| 离线评测 | Offline Evaluation | 基于数据集与 oracle 真值的离线召回与质量回归 |
| 配对运行对比 | Paired Run Comparison | 两份导出评测 run 按指标逐条比对的脚本 |

## 附录 C 29 个案例与章节对照

快照文件位于 `outputs/expected/`，stem 与案例文件 stem 一致；prelude 两个示例对应第零篇小节。第 28 章为纯面试收束章，无独立 demo，复用 demo_25、demo_26、demo_27。

| # | 案例文件 | 对应章/节 | 演示要点 |
| --- | --- | --- | --- |
| 1 | `prelude_01_first_ingest_to_query.py` | 0.4 | 最小全链路：分块→抽取→建图→查询 naive/local |
| 2 | `prelude_02_repo_map.py` | 0.1 | 仓库地图与实测规模常量（静态字典加运行时统计 mini 行数） |
| 3 | `demo_01_positioning_cost.py` | 第 1 章 | 成本模型：GraphRAG 全局社区报告 vs LightRAG 按需 local/global 的 LLM 调用与 token 计数对照（纯记账模型，不调真模型） |
| 4 | `demo_02_chunking_strategies.py` | 第 2 章 | Fix/Recursive/Vector/Paragraph 四种分块策略加文档状态枚举 |
| 5 | `demo_03_entity_relation_extract.py` | 第 3 章 | JSON 抽取、坏 JSON 修复、gleaning 二轮补抽 |
| 6 | `demo_04_merge_build_graph.py` | 第 4 章 | 名称规范化、描述合并、度数、社区标签 |
| 7 | `demo_05_llm_profiling.py` | 第 5 章 | 实体/关系 key-value 画像生成与索引键 |
| 8 | `demo_06_four_storages.py` | 第 6 章 | KV、Vector、Graph、DocStatus 四类存储写读一致 |
| 9 | `demo_07_incremental_delete.py` | 第 7 章 | 增量只抽新增、删除文档的图谱一致性清理 |
| 10 | `demo_08_dual_level_keywords.py` | 第 8 章 | high-level / low-level 关键词抽取与解析 |
| 11 | `demo_09_graph_retrieval.py` | 第 9 章 | 关键词→实体→一跳邻居→关系向量召回路径 |
| 12 | `demo_10_vector_retrieval.py` | 第 10 章 | chunk 向量召回与阈值 |
| 13 | `demo_11_query_modes.py` | 第 11 章 | naive/local/global/hybrid/mix 覆盖与成本对照 |
| 14 | `demo_12_context_assembly.py` | 第 12 章 | 图上下文与向量上下文合并、去重、token 预算裁剪 |
| 15 | `demo_13_rerank_citations.py` | 第 13 章 | 重排（可选）、来源标注、证据不足拒答 |
| 16 | `demo_14_generation_prompt.py` | 第 14 章 | prompt 组装、流式输出、无上下文拒答 |
| 17 | `demo_15_multiturn_rewrite.py` | 第 15 章 | 会话历史进入查询、代词追问改写 |
| 18 | `demo_16_role_llm.py` | 第 16 章 | EXTRACT/QUERY/KEYWORDS/VLM 角色分开配置与路由 |
| 19 | `demo_17_multimodal.py` | 第 17 章 | 图片/表格 entity 抽取（MinerU/Docling 产物结构的 mini 镜像） |
| 20 | `demo_18_api_server.py` | 第 18 章 | 作业管理：文档插入队列/取消/状态、查询接口模型 |
| 21 | `demo_19_storage_backends.py` | 第 19 章 | 存储后端组合矩阵与一致性规则（静态表加校验） |
| 22 | `demo_20_config_cache.py` | 第 20 章 | 角色配置、workspace 隔离、LLM 缓存命中 |
| 23 | `demo_21_observability_cost.py` | 第 21 章 | 抽取 token 记账、重试、进度事件 |
| 24 | `demo_22_graph_eval.py` | 第 22 章 | 抽取准确率/召回、覆盖、重复率 |
| 25 | `demo_23_retrieval_e2e_eval.py` | 第 23 章 | 五种模式检索对比加 faithfulness 代理指标 |
| 26 | `demo_24_production_ops.py` | 第 24 章 | 批量导入、并发限流、故障重试、升级迁移 |
| 27 | `demo_25_capstone_five_modes.py` | 第 25 章 | 综合案例：混合文档建图，同一问题五种模式答案与成本 |
| 28 | `demo_26_failure_review.py` | 第 26 章 | 抽取错漏/归并过度/删除残留/token 爆炸四类故障复盘 |
| 29 | `demo_27_compare_products.py` | 第 27 章 | 与 Microsoft GraphRAG / RAGFlow GraphRAG / LlamaIndex PropertyGraph 静态对照 |

## 附录 D 错误与异常速查

mini 异常体系以 `LightRAGError` 为基类，携带固定文案、机器码与 HTTP 风格状态码；下表文案逐字取自 `mini_lightrag/errors.py` 与各模块 raise 语句，占位符用 `<...>` 标注，运行时只在占位符处插值，不改写模板措辞。ValueError 不属于 LightRAGError 体系，单独列出便于定位。

| 异常类 | HTTP 状态码 | 触发条件 | 固定文案模板 | 出处 |
| --- | --- | --- | --- | --- |
| `LightRAGError` | 500 | 所有业务异常基类，内部错误兜底 | 基类，message 由子类传入 | `errors.py#L33` |
| `ValidationError` | 400 | 输入、配置、参数校验失败 | 各模块固定文案（见下） | `errors.py#L69` |
| `NotFoundError` | 404 | 目标资源不存在 | 各模块固定文案（见下） | `errors.py#L80` |
| `StorageError` | 500 | 存储后端读写失败 | `storage backend failure: <reason>` | `errors.py#L91` |
| `ExtractionError` | 422 | 抽取产物解析失败 | `invalid extraction json: <reason>` | `errors.py#L102` |
| `QueryError` | 400 | 查询链路失败 | 各模块固定文案（见下） | `errors.py#L113` |
| `ConflictError` | 409 | 资源冲突（重复插入） | `document already exists: <doc_id>` | `errors.py#L124` |
| `ValidationError` | 400 | chunk_size 配置非正数 | `chunk_size must be positive` | `chunker.py#L55`；`config.py#L66` |
| `ValidationError` | 400 | overlap 不小于 chunk_size | `overlap must be smaller than chunk_size` | `chunker.py#L57`；`config.py#L68` |
| `ValidationError` | 400 | chunk_overlap 为负 | `chunk_overlap must be non-negative` | `chunker.py#L59` |
| `ValidationError` | 400 | 未知分块策略 | `unknown chunk strategy: <strategy>` | `chunker.py#L165` |
| `ValidationError` | 400 | gleaning 为负 | `gleaning must be non-negative` | `config.py#L70` |
| `ValidationError` | 400 | max_async 非正数 | `max_async must be positive` | `config.py#L72` |
| `ValidationError` | 400 | workspace 为空 | `workspace must not be empty` | `config.py#L74` |
| `ValidationError` | 400 | 未知配置键 | `unknown config key: <key>` | `config.py#L81` |
| `NotFoundError` | 404 | 文档状态未命中 | `document not found: <doc_id>` | `docstatus.py#L45` |
| `NotFoundError` | 404 | 后台作业未命中 | `job not found: <job_id>` | `api.py#L134` |
| `ExtractionError` | 422 | 抽取 JSON 解析异常（包装底层异常） | `invalid extraction json: <reason>` | `extract.py#L63` |
| `ExtractionError` | 422 | 顶层非对象 | `invalid extraction json: top level must be an object` | `extract.py#L65` |
| `ExtractionError` | 422 | 空响应 | `invalid extraction json: empty response` | `extract.py#L107` |
| `ExtractionError` | 422 | 不可识别记录格式 | `invalid extraction json: unrecognized record format` | `extract.py#L115` |
| `ExtractionError` | 422 | 实体/关系非列表 | `invalid extraction json: entities/relations must be lists` | `extract.py#L120` |
| `ExtractionError` | 422 | gleaning 为负 | `invalid extraction json: gleaning must be non-negative` | `extract.py#L182` |
| `QueryError` | 400 | 未知 LLM 角色 | `unknown llm role: <role>` | `llm.py#L60` |
| `QueryError` | 400 | 未知查询模式 | `unknown query mode: <mode>` | `query.py#L240` |
| `StorageError` | 500 | 文档形状不支持 | `storage backend failure: unsupported document shape` | `pipeline.py#L103` |
| `ConflictError` | 409 | 重复 doc_id 插入 | `document already exists: <doc_id>` | `pipeline.py#L110` |
| `ValidationError` | 400 | prompt 模板缺变量 | `missing prompt variable: <name>` | `prompts.py#L122` |
| `ValidationError` | 400 | 总 token 预算非正数 | `max_total_tokens must be positive` | `query.py#L195` |
| `ValidationError` | 400 | 未知向量类别 | `unknown vector kind: <kind>` | `vectorstore.py#L49` |
| `ValueError` | — | 嵌入维度非正数 | `embedding dim must be positive` | `embedding.py#L49` |
| `ValueError` | — | KV 键值长度不等 | `keys and values must have equal length` | `kv.py#L43` |

异常基类字段与机器码对照：`LightRAGError.code` 为 `lightrag_error`、status 500；子类机器码依次为 `validation_error`、`not_found`、`storage_error`、`extraction_error`、`query_error`、`conflict`。`ERROR_REGISTRY` 以异常类名为键，供 API 错误响应回放；`error_from_dict` 拿机器码查不到时回落基类，message 保留（TEST_ISSUES §1）。

## 附录 E 延伸阅读

真实侧源码基线为 HKUDS/LightRAG v1.5.9（`__api_version__="0363"`，commit df498b73，包名 lightrag-hku，LICENSE MIT）。下列入口均为仓库内真实存在的路径，阅读顺序建议先读 README 建立全貌，再沿引擎主链路读源码，最后回看评测与设计契约。

### 引擎主链路

- `lightrag/lightrag.py`：SDK 主引擎，文档插入、查询、删除、图谱标签、状态统计等对外入口与四类存储 dataclass 字段。
- `lightrag/operate.py`：抽取、双级关键词解析、五模式检索路径、上下文组装、缓存与删除一致性的核心链路实现。
- `lightrag/prompt.py`：抽取、关键词、local/global/naive 等生成提示词模板。
- `lightrag/types.py`、`lightrag/base.py`：Chunk、Entity、Relation、QueryParam 等数据结构与模式字面量定义。
- `lightrag/constants.py`：分块、抽取、检索、预算、并发、超时等默认常量。
- `lightrag/llm_roles.py`：extract、keyword、query、vlm 四角色注册表与回落规则。

### 存储与分块

- `lightrag/kg/__init__.py`：KV、GRAPH、VECTOR、DOC_STATUS、CONFIG 五类后端枚举、废弃映射与环境变量要求。
- `lightrag/kg/`：json、redis、postgres、mongo、open_search、neo4j、memgraph、pgtable、vector 等后端实现目录；`networkx_impl.py` 为默认图存储实现。
- `lightrag/chunker/`：fix、recursive_character、semantic_vector、paragraph_semantic 等分块策略与注册表。

### 评测与设计契约

- `lightrag/evaluation/`：`eval_rag_quality.py`（RAGAS 答案质量打分）、`offline_retrieval_check.py`（离线 oracle 召回检查）、`compare_eval_runs.py`（配对 run 对比）三个功能模块加 `__init__.py`。
- `docs/`：74 个 Markdown 文档；其中 `docs/design/` 21 个契约与设计文档，涵盖配置存储契约、清理恢复契约、流水线并发契约、NetworkX 单写者契约、向量空间来源契约等。
- `tests/`：894 个 Python 测试文件（其中 test_*.py 810 个），按 api、chunker、kg、llm、parser、pipeline、extraction、tools 等目录分布。

### 仓库附属入口

- `README.md`、`README-zh.md`：产品定位、功能概览、成本定位与自述评测对照表；仓库自述评测复现链路见 `docs/Reproduce.md`。
- `examples/`：30 个 Python 示例文件，含 OpenAI 兼容接入、自定义图谱写入、重排示例、各 provider 与各后端可视化 demo 及社区样例目录。
- `prompts/`：用户自定义提示词样例与 samples 目录。
- `LICENSE`：MIT License，Copyright (c) 2025 LightRAG Team。

阅读真实源码前先确认版本基线与附录 A 的口径纪律：仓库内未出现的第三方产品版本号、参数表与 benchmark 数字，本教程不联网核验、不补仓库外结论；教程侧 `mini_lightrag/` 用于离线复现链路顺序与对象归属，行为细节以正文各章锚点为准。外部资料（其他图 RAG 产品文档、RAGAS 论文与文档）如需引用，应在自行联网核对后再写入正式材料，不在本教程口径范围内。
