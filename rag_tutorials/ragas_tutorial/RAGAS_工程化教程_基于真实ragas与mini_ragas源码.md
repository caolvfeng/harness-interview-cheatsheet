# RAGAS 工程化教程：RAG 评测、合成测试集与回归闭环

## 这本书解决什么问题

多数 RAG 教程讲的是“怎么把答案检索出来再交给模型生成”，而这本教程讲的是另一件事：检索到的证据准不准、生成的答案忠不忠实、这套系统在版本迭代之后有没有退化，用什么客观指标把这些判断量化成可复现、可对比、可回归的读数。本书以开源评测框架 `vibrantlabsai/ragas` v0.4.4 为真实源码基线，沿评测 Harness 的组成逐层展开：样本与数据集模型、Judge（LLM 与嵌入）配置、检索侧指标、生成侧指标、自定义指标、多轮与 Agent 评测、批量评估并发与限流、框架集成、结果分析与报告、CI 回归门禁、生产反馈闭环，以及合成测试集生成——在缺少现成评测数据集时，如何从文档知识图谱出发合成与生产场景对齐的查询样本。

面试与工程实践中拉开差距的问题，通常不是“某个指标接口收哪些参数”，而是：Context Precision 与 Context Recall 各需要什么参考列、判定口径差在哪；Faithfulness 为什么不接收 reference 答案，拆不出 claim 时为什么记 NaN 而不是 0 分；AnswerRelevancy 的 strictness 为什么是 3、全部问题被判含糊时分数如何处理；AnswerCorrectness 的两个权重为什么事实性在前、语义相似在后；Judge 不稳定、分块粒度不一致、上下文重复会分别沿哪条链路放大指标波动；批量评测时并发度、超时、重试、缓存、token 记账分别落在哪一层；评测结果怎样沉淀成基线、阈值门禁与 bad case 回流数据集的回归闭环。这些问题在本书里都以源码锚点、可运行教学镜像与快照数值三条证据链支撑，不写科普式的泛泛描述。

本书不是 RAG 管线教程。检索切分、嵌入、召回、重排、上下文组装这些 RAG 前向链路只在“评测点”意义上出现：它们是被评测对象，而不是本书的讲授主线。本书也不重复大模型预训练与提示词工程总论；凡是涉及评测判定需要 LLM 或嵌入模型的环节，教学镜像一律用脚本化判定器与确定性哈希嵌入替代，保证离线可复现，同时如实标注与真实 LLM 判定之间的口径差距。

## 双轨与规模

本书采用双轨写法：真实侧是只读源码基线，mini 侧是工程内可运行的教学镜像。

真实侧基线为 `vibrantlabsai/ragas` 仓库，tag v0.4.4，commit `8c63f10d500c44efbf24fdb9e2920de2104c321c`，包名 `ragas`，许可证 Apache-2.0，`requires-python >=3.9`，src 布局 `src/ragas/`。源码中没有 `_version.py`：版本号由 setuptools_scm 在打包期按 git tag 生成，包级 `__init__.py` 尝试导入 `._version`，失败时回退 `"unknown version"`。真实侧代码规模在只读副本上实测统计：`src/ragas/` 共 238 个 `.py` 文件、41,127 行；附属目录中 tests 110 个 `.py`，examples 59 个文件，docs 144 个 `.md/.mdx`。真实侧在本教程环境里只读不装、不跑、不联网、不调模型；正文中出现的真实侧结论只来自源码精读的字段、默认值、枚举取值与失败路径，不产生也不引用真实侧运行结果。

mini 侧是工程内的 `mini_ragas/` 教学镜像，纯 Python、零第三方依赖、确定性输出。当前 21 个 `.py` 文件、合计 3,794 行，`__version__ = "0.1.0"`，`__all__` 公开导出 105 项，覆盖异常层级、样本与数据集、结果模型、脚本化 Judge 与哈希嵌入、知识图谱、图谱变换、合成器、指标基类、检索侧/生成侧/自定义/多轮指标、执行器、缓存、评测入口、报告、门禁、反馈闭环、配置与工具模块。所有 demo、快照与单元测试都只围绕这个包运行。

两侧分工原则是内核语义对齐、工程厚度裁剪：样本列契约、指标分流、并发执行骨架、结果装配与聚合、合成测试集链路在两侧逐项对照；真实侧成百上千行的远程模型适配、pydantic 校验、多后端缓存、容错与序列化厚度，在 mini 里以最小实现替代。两侧的文件数、行数是两套统计口径，前者是源码厚度，后者是教学镜像厚度，不混在同一句里当作同一来源。

## 评测即 Harness

把评测框架看成一套 Harness（运行支架），比把它看成“几个打分函数”更贴近真实工程结构。一套评测 Harness 至少包含以下组成：样本与数据集模型（单轮/多轮样本、字段映射、缺失列校验）；Judge 配置（判定 LLM、嵌入模型、提示词模板、偏差与一致性）；指标体系（声明必选列、输出类型、单轮/多轮适配的指标基类，以及检索侧、生成侧、自定义、多轮与工具调用指标）；执行层（并发调度、超时、重试、限流、缓存、异常兜底与 NaN 口径）；结果模型（逐条分数、原因、成本、聚合与切片）；工程闭环（报告切片、失败聚类、基线对比、阈值门禁、bad case 回流数据集）；合成测试集（知识图谱、变换抽取、单跳/多跳合成器、场景到样本的生成流程与质量控制）。

RAGAS 在这套 Harness 中的定位，官方 README 的表述是“客观指标、智能测试集生成与数据驱动洞察”，同时承担 RAG 评测与生产对齐测试集生成两件事。本书章节顺序正是按这套 Harness 组成排布：先讲数据模型与 Judge 配置，再讲合成测试集，然后沿检索侧指标、生成侧指标、自定义与多轮指标展开，最后进入批量评估、框架集成、结果分析、CI 门禁与反馈闭环。需要先记住一条边界：真实仓库 v0.4.4 没有内置阈值门禁。`validation.py` 只做列存在性与单/多轮类型校验，CLI 的 baseline 对比只做基线与差值展示，没有 pass/fail 阻断逻辑；本书 mini 侧的 `gate.py` 与 `feedback.py` 是教学补充，用于演示外部 CI 层如何自建门禁与反馈闭环，不反写为真实仓库已内置的能力。

## 谁该读

本书面向准备 Agent 算法工程师、Agent 产品经理与 LLM 应用工程岗位求职的工程师，也适合已经在做 RAG 应用、需要补上“评测与回归”这一环的开发者。读者前置基础假设：具备 Python 基础语法、类型注解与类的概念，写过函数、字典与类；了解 RAG 的基本流程（先检索证据再交给模型生成）；不需要预先读过 ragas 官方文档，也不需要有评测平台或 CI 门禁的运维经验。

阅读时需要接受本书的深度取向：机制级逐段讲解，字段名、默认值、枚举取值、异常类型与失败路径落到源码锚点上，不接受科普式浅层概括。每一章的自测题答案都带证据：mini 源码行号或快照字段；术语卡给出术语、定义与所属模块；动手验证小节给出对应 demo 的运行命令与快照关键数值。读者不必在本机安装真实 ragas；可运行部分全部落在 mini 教学镜像，语言层与依赖层不构成门槛。

## 怎么读

全书由前言、第零篇前置课、五篇共 24 章正文与附录 A–E 组成。第零篇共 4 节，先建立仓库地图、asyncio 执行器与数据结构基础、RAG 12 组成与评测点对照、一条评测样本的完整生命周期；正文按篇展开：第一篇数据模型，第二篇合成测试集，第三篇检索侧指标，第四篇生成侧指标，第五篇工程化与求职；附录提供面试题与参考答案、术语表、源码定位表与案例对照、错误与异常速查、延伸阅读与口径边界。

章节之间存在明确依赖顺序：数据模型与 Judge 配置是指标计算的输入前提；合成测试集解决“评测样本从哪来”；检索侧与生成侧指标建立在样本列契约之上；批量评估、报告与门禁再把指标读数放进并发、观测与回归约束下运行。建议先跑通两个前置案例 `prelude_01_first_eval_run` 与 `prelude_02_repo_map`，确认本地输出与快照一致，再进入正文；正文中遇到未解释的术语，可回到第零篇 0.3 的组成对照表与附录术语表定位。

案例共 25 个：两个前置案例 `prelude_01_first_eval_run`、`prelude_02_repo_map`，加上 `demo_01` 到 `demo_23`，与第 1 到 23 章一一对应；第 24 章为纯面试收束章，不配 demo。快照保存在 `outputs/expected/`，正文“动手验证”小节逐字引用其中的计数与分数；单元测试共 341 条，分布在 12 个测试文件，使用 `python3 -m unittest discover -s tests -t .` 运行，两次复现均全部通过、无 skip。

## 运行环境

教学运行环境为 Python 3.9+ 标准库，无第三方依赖、无网络请求、无 API key。mini 镜像不使用墙钟时间戳、不使用全局随机源，随机值由 `seed=42` 派生，同一输入两次运行逐字节一致；demo 浮点统一保留 6 位小数，快照跨机可复现。

真实侧源码只读挂载，不安装、不导入、不运行；正文引用真实侧锚点时，读者借助目录职责、类名与注释读懂契约即可。教学语料为虚构的物流企业场景（星舟物流、华南冷链专线、冷藏车厢、分拣线、调度系统等），所有实体名、地名与业务系统名均为教学虚构，不对应真实企业数据；这与成本工程场景的保密要求一致：教学工程内不出现需要内网私有化部署的真实业务数据。

## 口径与边界

本书在数字与事实上有几条明确边界，写作与复习时都应遵守。

第一，mini 指标是规则化近似，不是真实 LLM 判定。mini 的 Judge 是按脚本出队的 `ScriptedJudge`，不调任何模型；嵌入是字符串哈希分桶的 `HashEmbedding`，不表达真实语义相似度；指标用分句、标点与停用词、token 重合阈值等规则比对，而不是 LLM 判定。mini 产出的分数只用于演示流程、回归快照与教学，不代表真实 RAGAS 在真实模型上的数值，也不可外推到真实 RAG 质量结论。

第二，真实侧数字只来自源码精读。讲义里出现的每个文件数、行数、常量、默认值、阈值与枚举取值，都能在只读源码锚点、内核笔记或快照三者之一找到出处；快照中的 mini 实测数字与真实源码数字分开陈述，不混在同一句里当成同一来源。

第三，第三方对照未联网核验。DeepEval、TruLens、RAGChecker、Phoenix、LangSmith evaluator 等其他评测框架与工具，本书只做定性机制对照，统一标注“本教程未联网核验”，不写版本号、benchmark 数字或领先名次。

第四，教学补充与真实能力分开。`gate.py`（基线对比与阈值门禁）、`feedback.py`（bad case 还原为样本并追加数据集）是教程在外部 CI 层自建的镜像；真实 ragas v0.4.4 无内置阈值门禁，这一口径在第 22、23 章对照时还会回到。

第五，不编造真实侧运行结果。本教程不联网、不安装真实 `ragas` 包、不调用真实模型；正文只描述源码中的字段、默认分支、枚举与失败路径，不写“真实侧运行输出为某段文案”。

## 目录结构

- 前言（`00_intro.md`）：定位、双轨规模、评测 Harness 组成、读者与读法、运行环境、口径边界。
- 第零篇 前置课（`00a_p0.md`，4 节）：0.1 仓库地图与「评测即 Harness」定位；0.2 asyncio 执行器与数据结构基础；0.3 RAG 12 组成 × 评测地图；0.4 一条评测样本的完整生命周期。
- 第一篇 数据模型（`01_p1.md`，第 1–4 章）：样本与数据集；数据集加载与对齐；结果模型；Judge 配置。
- 第二篇 合成测试集（`01_p1.md` 内继续，第 5–9 章）：知识图谱；Transformations；Synthesizers；生成流程；质量控制。
- 第三篇 检索侧指标（`02_p2.md`，第 10–13 章）：Context Precision 与 Context Recall；Context Entities Recall 与 Noise Sensitivity；检索评测接入；指标陷阱。
- 第四篇 生成侧指标（`03_p3.md`，第 14–18 章）：Faithfulness；Answer Relevancy；Answer Correctness；自定义指标；多轮与 Agent 评测。
- 第五篇 工程化与求职（`04_p4.md`，第 19–24 章）：批量评估；框架集成；结果分析与报告；CI 回归门禁；生产反馈闭环；常见误区与面试表达。
- 附录（`06_appendix.md`）：附录 A 面试题与参考答案（24 题）；附录 B 术语表；附录 C 源码定位表与案例对照；附录 D 错误与异常速查；附录 E 延伸阅读与口径边界。

讲义成稿另含 `docs/` 下的大纲、源码定位、mini API、mini 差异、案例指南与测试报告等支撑文档；源码交付以 `mini_ragas/`、`demos/`、`tests/` 与快照目录为准，过程性工作文件不进入最终源码包。

# 第零篇 前置课

前置课解决四个问题：真实 ragas 仓库与 mini_ragas 教学镜像在目录上各自怎么分层，评测 Harness 的组成落在哪一层；asyncio 执行器与样本、结果、指标基类这些数据结构在两侧如何对应；RAG 的十二个组成分别对应哪些评测点与指标；一条评测样本从构造、校验、打分到装配结果、聚合输出，经过哪些环节。读完本篇应能在真实源码中按目录职责定位任意被引用的子包与顶层文件，在 mini 侧看清样本模型、执行器与指标基类的最小骨架，并独立跑通两个前置案例。前置课不展开指标算法细节，只为正文建立仓库地图、并发与数据结构直觉、组成全景与最小闭环；正文中出现的每个对象，都可以在 0.1 的对照表中找到真实侧与 mini 侧的位置。

## 0.1 仓库地图与「评测即 Harness」定位

### 0.1.1 真实侧基线与总规模

本教程所有真实源码结论锁定在 `vibrantlabsai/ragas` 仓库只读副本上，tag v0.4.4，commit `8c63f10d500c44efbf24fdb9e2920de2104c321c`。包名、描述、Python 版本要求与许可证在 `pyproject.toml` 头部声明：

**`pyproject.toml · 第 1–6 行`（真实源码）**

```toml
[project]
name = "ragas"
description = "Evaluation framework for RAG and LLM applications"
requires-python = ">=3.9"
license = {file = "LICENSE"}
dependencies = [
```

读这段先建立三条口径：包名是 `ragas`，定位为“Evaluation framework for RAG and LLM applications”；`requires-python = ">=3.9"`；许可证走 `LICENSE` 文件（Apache-2.0），不在 pyproject 内联 SPDX 表达式。版本号不在源码里写死：仓库内没有 `_version.py`，包级 `__init__.py` try 导入 `._version`，失败回退 `"unknown version"`，版本文件由 setuptools_scm 在打包期按 git tag 生成。

真实侧总规模在只读副本上实测：`src/ragas/` 共 238 个 `.py` 文件、41,127 行；顶层 `src/ragas/` 单文件 22 个、6,269 行。附属目录中 tests 110 个 `.py`（25,978 行），examples 59 个文件，docs 243 个文件（其中 144 个 `.md/.mdx`）。这些数字来自源码侦察清单，本教程未在本机遍历运行真实仓库；前置案例 `prelude_02_repo_map` 把它们固化为离线常量打印。

### 0.1.2 真实侧子包与顶层单文件地图

真实侧子包按文件数 / 行数分层如下（数字均来自只读源码侦察）：

| 子包 | `.py` 文件 | 行数 | 职责 |
| --- | --- | --- | --- |
| `metrics/` | 114 | 15,683 | 指标体系；顶层 37 / 8,014 为 legacy 实现，`collections/` 77 / 7,669 为 modern v2 组件 |
| `testset/` | 33 | 4,908 | 合成测试集：知识图谱、变换、合成器与生成流程 |
| `llms/` | 9 | 2,334 | Judge LLM 适配层与 `llm_factory` |
| `embeddings/` | 8 | 2,130 | 嵌入模型适配层与 `embedding_factory` |
| `prompt/` | 22 | 3,755 | Pydantic 提示词模板、输出解析与提示词混合 |
| `integrations/` | 15 | 2,996 | LangChain 等框架集成 |
| `backends/` | 8 | 1,642 | 数据集后端注册表 |
| `optimizers/` | 7 | 1,410 | 指标与提示词优化相关组件 |

顶层单文件是后续章节定位源码的主要入口：`evaluation.py` 484 行（批量评测入口 `evaluate` / `aevaluate` 与默认装配）、`dataset.py` 465 行（legacy 容器 `DataTable` / `Dataset` 与后端注册表）、`dataset_schema.py` 837 行（v2 样本、`EvaluationDataset` 与 `EvaluationResult`）、`executor.py` 239 行（异步并发执行器）、`cache.py` 249 行（缓存后端与 `cacher` 装饰器）、`cost.py` 234 行（`TokenUsage` 与成本回调）、`run_config.py` 115 行（`RunConfig` 执行配置）、`cli.py` 1,067 行（命令行与 baseline 展示）、`async_utils.py` 232 行（事件循环适配与并发完成器）、`validation.py` 63 行（列映射与必选列校验）、`exceptions.py` 114 行、`utils.py` 697 行；`sdk.py` 为 0 行空文件。

读源码建议按“装配在 `evaluation.py`、契约在 `dataset_schema.py` 与 `metrics/base.py`、执行在 `executor.py` 与 `async_utils.py`、配置在 `run_config.py`”这条主线定位，不要从第一个文件顺序翻到最后一个；同一机制往往分散在类型定义、指标基类、执行入口与校验层四处，需要沿调用链连起来看。

### 0.1.3 mini_ragas 21 模块地图

mini 侧把真实侧按资源拆开的厚度压进 21 个模块，依赖自底向上分层：`errors` → `config`/`utils` → `judge`/`schema`/`result` → `graph`/`transforms`/`synthesizers`/`metrics_base` → 各 `metrics_*` → `executor`/`cache` → `evaluate` → `report`/`gate`/`feedback`，下层不反向引用上层。包头部声明了教程定位与口径边界：

**`mini_ragas/__init__.py · 第 1–10 行`（mini 内核）**

```python
"""mini_ragas：RAGAS v0.4.4 的纯 Python、零第三方依赖教学镜像。

教程定位见 ``_work/CORPUS.md``：真实侧 ``vibrantlabsai/ragas`` v0.4.4
只读不跑，所有 demo / 快照 / 测试只围绕本包的 21 个模块运行。指标为规则化
近似，不代表真实 LLM 判定；门禁 / 反馈闭环为教学补充（真实仓库无内置门禁）。
"""

from __future__ import annotations

from . import config
```

21 个模块按职责分组如下：

- 数据模型与异常：`errors.py`（`RagasError` 及校验、缺列、执行超时、脚本耗尽、门禁、合成、缓存等异常）、`schema.py`（`SingleTurnSample` / `MultiTurnSample` / `EvaluationDataset`）、`result.py`（`MetricResult` / `EvaluationResult` 与聚合）、`config.py`（常量与默认口径）、`utils.py`（分词、切句、聚合、哈希等工具）。
- Judge 与图谱合成：`judge.py`（`ScriptedJudge` / `HashEmbedding` / `TokenUsage` / `cosine`）、`graph.py`（`Node` / `Relationship` / `KnowledgeGraph`）、`transforms.py`（切分、抽取、相似度构建器）、`synthesizers.py`（单跳 / 多跳合成器与 `generate_testset`）。
- 指标体系：`metrics_base.py`（`Metric` / `SingleTurnMetric` / `MultiTurnMetric` 与输出类型枚举）、`metrics_retrieval.py`（`ContextPrecision` / `ContextRecall` / `ContextEntityRecall` / `NoiseSensitivity`）、`metrics_generation.py`（`Faithfulness` / `AnswerRelevancy` / `AnswerCorrectness`）、`metrics_custom.py`（`DiscreteMetric` / `AspectCritic` / `RubricsScore`）、`metrics_multiturn.py`（`TopicAdherence` / `ToolCallAccuracy` / `ToolCallF1` / `GoalAccuracy`）。
- 执行与闭环：`executor.py`（`RunConfig` / `Executor`）、`cache.py`（内存 / 文件缓存与 `cacher`）、`evaluate.py`（`evaluate` / `aevaluate`）、`report.py`（切片聚合与失败聚类）、`gate.py`（教学补充：基线对比与阈值门禁）、`feedback.py`（教学补充：bad case 还原为样本并追加数据集）、`__init__.py`（公开导出）。

### 0.1.4 前置 demo：仓库地图快照对照

前置案例 `prelude_02_repo_map` 不探测本机是否检出真实源码，也不读取线上仓库，真实侧规模取侦察清单常量，mini 侧用 `pathlib` 现算，因此快照跨机一致。快照 `outputs/expected/prelude_02_repo_map.txt` 的 0.1.1 节记录真实侧总规模：`real_total: {"lines": 41127, "py_files": 238, "top_level_lines": 6269, "top_level_py_files": 22}`；`real_attachments: {"docs_files": 243, "examples_files": 59, "tests_lines": 25978, "tests_py_files": 110}`。

0.1.2 节子包分层逐字为：`metrics: {"lines": 15683, "note": "顶层 37/8014，collections/ 77/7669", "py_files": 114}`；`testset: {"lines": 4908, "py_files": 33}`；`llms: {"lines": 2334, "py_files": 9}`；`embeddings: {"lines": 2130, "py_files": 8}`；`prompt: {"lines": 3755, "py_files": 22}`；`integrations: {"lines": 2996, "py_files": 15}`；`backends: {"lines": 1642, "py_files": 8}`；`optimizers: {"lines": 1410, "py_files": 7}`。

0.1.3 节 mini 侧本地实测：`mini_version: "0.1.0"`，`mini_python_files: 21`，`mini_total_lines: 3794`，`mini_exports: 105`。对照快照先记住三组容易写错的口径：其一，真实侧文件数不等于功能模块数，`metrics/` 114 个文件里既有 legacy 顶层实现、也有 `collections/` 新组件与装饰器，不能把文件数说成指标家数；其二，真实侧 238 个 `.py` 与 mini 侧 21 个文件是两套统计，前者是源码厚度，后者是教学镜像厚度；其三，mini 的 `gate.py` / `feedback.py` 在快照口径边界一节明确标注为教学补充，真实仓库无内置阈值门禁。

## 0.2 asyncio 执行器与数据结构基础

### 0.2.1 事件循环与并发原语

评测 Harness 的执行层要同时跑“样本 × 指标”两组任务，真实侧与 mini 侧都走 asyncio 异步并发，而不是串行队列。先固定四个基础原语的职责：事件循环（event loop）是协程的调度载体，`asyncio.run(coro)` 在普通脚本里建立并运行一个新循环；`asyncio.Semaphore` 控制并发上限，超出配额的协程在信号量前排队；`asyncio.gather` 并发收集多个协程结果，任一未捕获异常会按传播策略影响整体；`asyncio.wait_for` 给单个协程套超时；`asyncio.to_thread` 把阻塞调用挪到线程池，避免阻塞事件循环。真实侧 `async_utils.py` 232 行，提供 `apply_nest_asyncio`（仅在事件循环已运行时打补丁，兼容 Jupyter 场景）、`as_completed`（按完成顺序产出 future，`max_workers` 非 -1 时建信号量）与 `run`（先按开关打补丁，循环在跑且补丁未成功时抛 RuntimeError，否则 `asyncio.run`）。

mini 侧 `Executor` 同样基于 asyncio 与 `Semaphore` 实现并发、重试与超时；退避抖动由 `seed=42` 派生，用虚拟时钟口径而不真 sleep，保证 demo 快速且确定性复现。第 19 章讲批量评估时会对照两侧的并发度取值、超时与重试默认值，前置课先建立“执行层负责并发调度、超时、重试与异常兜底”的分工直觉。

### 0.2.2 RunConfig 执行配置与 Executor 骨架

真实侧 `RunConfig` 集中声明执行默认值，下面这段是字段定义头部：

**`src/ragas/run_config.py · 第 46–60 行`（真实源码）**

```python
    -----
    The `__post_init__` method initializes the `rng` attribute as a numpy random
    number generator using the specified seed.
    """

    timeout: int = 180
    max_retries: int = 10
    max_wait: int = 60
    max_workers: int = 16
    exception_types: t.Union[
        t.Type[BaseException],
        t.Tuple[t.Type[BaseException], ...],
    ] = (Exception,)
    log_tenacity: bool = False
    seed: int = 42
```

口径要点：`timeout=180` 秒、`max_retries=10`、`max_wait=60` 秒、`max_workers=16`、`exception_types=(Exception,)`、`log_tenacity=False`、`seed=42`；`__post_init__` 用该种子建 `np.random.default_rng(seed)`。`Executor` 自身不存并发度，worker 数取 `run_config.max_workers`，`run_config` 缺失时 fallback 为 -1（不建信号量）。

mini 侧 `RunConfig` 对齐同一套默认值，字段从 `config.py` 常量取：

**`mini_ragas/executor.py · 第 29–48 行`（mini 内核）**

```python
class RunConfig:
    """执行配置（对齐真实侧 ``ragas.run_config.RunConfig`` 默认值）。

    Attributes:
        timeout: 单条任务超时秒数，默认 180。
        max_retries: 最大重试次数，默认 10。
        max_wait: 退避上限秒数，默认 60。
        max_workers: 并发 worker 数，默认 16。
        seed: 随机种子，默认 42（mini 退避抖动由该种子派生）。
        exception_types: 可重试的异常类型元组。
        log_tenacity: 是否记录重试日志（mini 仅记账，不打日志）。
    """

    timeout: int = config.DEFAULT_TIMEOUT
    max_retries: int = config.DEFAULT_MAX_RETRIES
    max_wait: int = config.DEFAULT_MAX_WAIT
    max_workers: int = config.DEFAULT_MAX_WORKERS
    seed: int = config.DEFAULT_SEED
    exception_types: Tuple[type, ...] = (Exception,)
    log_tenacity: bool = False
```

对照两侧可以先记住：配置项名称、默认值与种子口径一致；差异在于真实侧重试由 tenacity 指数退避加随机抖动驱动，mini 侧退避为虚拟时钟口径。`Executor.run` 返回顺序与输入 job 列表一致，结果下标与数据集样本下标一一对应；单条失败在 `raise_exceptions=False` 时记 `float('nan')`，聚合时过滤 NaN，而不是记 0 分。

### 0.2.3 样本、结果与指标基类数据结构

评测链路的核心数据结构有四类，先在前置课固定形态，后续章节逐字段展开。

- 样本：真实侧 `SingleTurnSample` 字段全部 Optional（`user_input` / `retrieved_contexts` / `reference_contexts` / `response` / `reference` / `rubrics` 等）；`MultiTurnSample.user_input` 是消息对象列表（`HumanMessage` / `AIMessage` / `ToolMessage`），不是字符串，`ToolMessage` 次序有硬校验。mini 侧 `schema.py` 同名对齐：`SingleTurnSample` 为查询、检索上下文、回答与参考真值，`MultiTurnSample` 为消息序列加参考工具调用与参考主题。
- 数据集：真实侧 `EvaluationDataset` 是 `RagasDataset` 数据类容器，按 `user_input` 是否为 list 判定单 / 多轮；mini 侧同名类提供 `from_list` / `to_list` / `to_jsonl` / `from_jsonl` / `remap_column_names` / `validate` / `missing_columns`。
- 结果：`MetricResult` 是单条样本在单个指标上的判定结果（名称、分数、原因、token 记账与元数据）；`EvaluationResult` 装配逐指标分数、数据集、二值列、run_id 与成本槽位。mini 侧 `result.py` 的 `process()` 把指标结果列表装配为 `EvaluationResult`，`aggregate()` 求单指标序列均值并过滤 NaN。
- 指标基类：真实侧 `Metric(ABC)` 用 `_required_columns` 按 `MetricType` 分组声明必选列，`MetricWithLLM` / `MetricWithEmbeddings` 分别挂 LLM 与嵌入依赖，`SingleTurnMetric` / `MultiTurnMetric` 按轮次裁剪样本；mini 侧 `metrics_base.py` 只保留一套基类，不照搬 legacy / collections 双轨。

### 0.2.4 Metric.score / ascore 契约

指标打分入口在两侧都是“先校验、后打分”的三段式。mini 侧 `Metric` 基类声明指标名、必选列与输出类型：

**`mini_ragas/metrics_base.py · 第 46–64 行`（mini 内核）**

```python
class Metric:
    """指标基类：声明指标名、必选列与输出类型，提供校验后的打分入口。

    Attributes:
        name: 指标名（snake_case；缺省由类名转换）。
        required_columns: 必选列名元组。
        output_type: 输出类型，默认 continuous。
    """

    name: str = ""

    # 下面三项是类属性式声明（不带类型注解，不进 dataclass 字段列表），
    # 子类直接覆写类属性即可，不会被基类生成的 __init__ 覆盖。
    required_columns = ()
    output_type = MetricOutputType.CONTINUOUS

    #: 适配的样本轮次（子类覆写）。
    metric_type = MetricType.SINGLE_TURN

```

`Metric` 的 `name` 为 dataclass 字段，缺省时由类名转 snake_case；`required_columns` / `output_type` / `metric_type` 为类属性，子类直接覆写。打分入口 `score` 先做样本类型校验（单轮 / 多轮匹配），再做必选列校验，最后才调子类 `_score`；类型不符抛 `ValidationError`，缺列抛 `MissingColumnError`。`ascore` 是 `score` 的 asyncio 包装，不真发起远程调用。真实侧对应方法是 `single_turn_ascore` / `multi_turn_ascore`，指标实例经执行器提交，job 名形如 `{metric.name}-{i}`。

这条契约是后续指标章节的共同前置：每个指标在讲算法之前，先回答“适配单轮还是多轮、声明哪些必选列、输出二值 / 离散 / 连续 / 排名哪一类、依赖 LLM 还是嵌入”。类型匹配是硬约束：`SingleTurnMetric` 只吃 `SingleTurnSample`，`MultiTurnMetric` 只吃 `MultiTurnSample`，混合数据集里不匹配的槽位保留 NaN。

## 0.3 RAG 12 组成 × 评测地图

### 0.3.1 RAG 十二个组成与评测点

不按产品界面，而按机制链路，一套 RAG 系统可以拆成十二个组成：切分、嵌入、索引、检索、重排、上下文组装、生成、引用、缓存、路由、评测、监控。评测 Harness 对每个组成回答四个问题：谁来评（Judge LLM / 嵌入 / 规则比对）、评什么（排位、覆盖、忠实度、一致性等）、用什么指标、落到哪个 mini 模块与真实侧包。下表是全书评测点的对照底表，正文每章回到这张表说明本章对应哪个组成。

| RAG 组成 | 评测点 | 典型指标 / 判定口径 | mini 模块 | 真实侧包 |
| --- | --- | --- | --- | --- |
| 切分 | 分块粒度是否破坏语义与证据完整性；指标对分块粒度的敏感度 | Context Precision / Context Recall 随分块粒度变化 | `metrics_retrieval.py` | `src/ragas/metrics` |
| 嵌入 | 向量召回与语义相似质量 | AnswerRelevancy 反向问题与原问题余弦均值 | `metrics_generation.py` | `src/ragas/embeddings` |
| 索引 | 索引覆盖度与可检索性 | Context Recall 参考语料被检索上下文覆盖的比例 | `metrics_retrieval.py` | `src/ragas/metrics` |
| 检索 | 候选证据排位与相关性 | ContextPrecision、ContextRecall、ContextEntityRecall、NoiseSensitivity | `metrics_retrieval.py` | `src/ragas/metrics` |
| 重排 | 重排后相关证据是否排在前列 | ContextPrecision（相关位次上的 precision@k 平均） | `metrics_retrieval.py` | `src/ragas/metrics` |
| 上下文组装 | 上下文去重、噪声与冗余 | NoiseSensitivity（relevant / irrelevant 两档） | `metrics_retrieval.py` | `src/ragas/metrics` |
| 生成 | 答案忠实度、相关性与正确性 | Faithfulness、AnswerRelevancy、AnswerCorrectness | `metrics_generation.py` | `src/ragas/metrics` |
| 引用 | 答案 claim 是否有检索证据支撑 | Faithfulness（claim 被证据支持的比例） | `metrics_generation.py` | `src/ragas/metrics` |
| 缓存 | 缓存命中与 Judge 响应一致性 | 缓存键由函数限定名与规范化参数哈希生成；命中不重复判定 | `cache.py` | `src/ragas/cache.py` |
| 路由 | 多轮路径与工具调用准确性 | TopicAdherence、ToolCallAccuracy、ToolCallF1、GoalAccuracy | `metrics_multiturn.py` | `src/ragas/metrics` |
| 评测 | 指标装配、批量执行与结果分流 | `evaluate` / `aevaluate` 装配指标、提交 job、装配结果 | `evaluate.py` | `src/ragas/evaluation.py` |
| 监控 | 结果切片、失败聚类与成本观测 | 按标签 / 难度切片聚合，按 reason 前缀聚类失败样本 | `report.py` | `src/ragas/evaluation.py` / `src/ragas/cost.py` |

表外还有一类自定义评测点：按方面定义评审或限定取值域打分，对应 `metrics_custom.py` 的 `DiscreteMetric` / `AspectCritic` / `RubricsScore`，真实侧落点同为 `src/ragas/metrics`。读这张表时注意：组成按机制划分，不按代码目录一一对应；同一个 `evaluation.py` 会横跨评测装配、结果装配与成本回调，mini 侧为教学把它们压在少数几个模块里。

### 0.3.2 指标基类体系与列契约

指标合法性的第一道闸是列契约。真实侧 `VALID_COLUMNS` 枚举样本合法字段：

**`src/ragas/metrics/base.py · 第 41–48 行`（真实源码）**

```python
VALID_COLUMNS = [
    "user_input",
    "retrieved_contexts",
    "reference_contexts",
    "response",
    "reference",
    "rubric",
]
```

六个合法列是 `user_input` / `retrieved_contexts` / `reference_contexts` / `response` / `reference` / `rubric`。需要先记住两个口径细节：样本字段实际名是 `rubrics`（字典），而基类合法列名写作 `rubric`，两者不要混；指标的必选列声明在 `_required_columns` 中按 `MetricType` 分组，modern 集合的列契约还带 `:optional` / `:ignored` 后缀，在 property 层剥离。

`MetricType` 分 `single_turn` 与 `multi_turn`；`MetricOutputType` 分 `binary` / `discrete` / `continuous` / `ranking`。`MetricWithLLM` 挂 `llm: Optional[BaseRagasLLM]`，`MetricWithEmbeddings` 挂 `embeddings`；指标初始化时校验依赖非空并回写 `run_config`。mini 侧 `metrics_base.py` 的 `MetricOutputType` / `MetricType` 枚举与之一一对应，基类只有一套，`score` 内部完成类型与必选列校验。

### 0.3.3 评测指标在 mini 模块与真实包中的落点

正文指标章节按模块归组，先固定落点，避免后续把指标名与模块记混：

- 检索侧（`metrics_retrieval.py`）：`ContextPrecision`（相关上下文排位靠前位置的 precision@k 平均，无相关上下文返回 NaN）、`ContextRecall`（reference 拆 claim 逐条看是否被任一检索上下文支持）、`ContextEntityRecall`（retrieved 实体集合与 reference 实体集合的交集占比）、`NoiseSensitivity`（`mode` 取值域仅 `relevant` / `irrelevant`，默认 `relevant`）。
- 生成侧（`metrics_generation.py`）：`Faithfulness`（回答 claim 被检索上下文支持的比例，不接收 reference，拆不出 claim 返回 NaN）、`AnswerRelevancy`（反向生成问题与原问题余弦均值，`strictness=3`）、`AnswerCorrectness`（事实性与语义相似按 `weights=(0.75, 0.25)` 加权，事实性在前）。
- 自定义（`metrics_custom.py`）：`DiscreteMetric`（取值域字符串列表，默认 `("pass", "fail")`）、`AspectCritic`（按 `definition` 给二值评判）、`RubricsScore`（按 rubric 键分档匹配）。
- 多轮与 Agent（`metrics_multiturn.py`）：`TopicAdherence`（`mode` ∈ precision / recall / f1，默认 f1）、`ToolCallAccuracy`（默认严格顺序匹配）、`ToolCallF1`（无序集合交集 / 差集）、`GoalAccuracy`（二值目标达成）。
- 批量执行（`evaluate.py`）：`resolve_metric` 把名字串归一为指标实例，`aevaluate` 异步装配指标、分流样本、执行打分并组装 `EvaluationResult`，`evaluate` 是其事件循环包装。

## 0.4 一条评测样本的完整生命周期

### 0.4.1 构造样本与数据集校验

一条评测样本的生命周期从字典或样本对象开始。前置案例 `prelude_01_first_eval_run` 用 `EvaluationDataset.from_list` 装入 4 条固定单轮样本，快照 0.4.1 节记录：`n_samples: 4`，`is_multi_turn: false`；四条样本的问题与参考真值分别为“星舟物流的华南冷链专线连接哪两座城市？”对“华南冷链专线连接广州与深圳。”、“自动分拣线每天能处理多少件包裹？”对“自动分拣线每天可处理十二万件包裹。”、“冷藏车厢的温控范围是多少？”对“冷藏车厢的温控范围为二到八摄氏度。”、“智能调度系统由哪个部门运维？”对“智能调度系统由信息部运维。”

数据集进入评测前，真实侧链路先做列名映射与 v1→v2 列名转换，再 `validate_required_columns`（指标必选列不在 features 中则列出缺哪些列）与 `validate_supported_metrics`（单轮样本只能配 `SingleTurnMetric`，多轮样本只能配 `MultiTurnMetric`）。mini 侧在 `schema.py` 完成同名校验：缺列抛 `MissingColumnError`，类型不匹配抛 `ValidationError`。v1 旧列名 `question` / `contexts` / `answer` / `ground_truth` 会被自动转为 v2 标准列，不需要手工对齐。

### 0.4.2 Judge / Embedding 注入与指标打分

校验通过后，Judge 与嵌入由评测入口统一注入，指标实例不自行构造模型客户端。真实侧 `evaluate` 缺省装配时，`MetricWithLLM` 缺 llm 则构造 OpenAI client 加 `llm_factory("gpt-4o-mini")`，`MetricWithEmbeddings` 缺 embeddings 则按推断 provider 建嵌入工厂（OpenAI provider 默认模型 `text-embedding-3-small`）；mini 侧对应注入 `ScriptedJudge` 与 `HashEmbedding`，前者按脚本出队文本，后者按 token 哈希分桶到固定维度向量，均不调真实模型。

逐样本提交在真实侧 `evaluation.py` 中按样本类型分流：单轮样本提交 `metric.single_turn_ascore`，多轮样本提交 `metric.multi_turn_ascore`，job 名 `{metric.name}-{i}`：

**`src/ragas/evaluation.py · 第 253–270 行`（真实源码）**

```python
        if sample_type == SingleTurnSample:
            _ = [
                executor.submit(
                    metric.single_turn_ascore,
                    sample,
                    row_group_cm,
                    name=f"{metric.name}-{i}",
                    timeout=run_config.timeout,
                )
                for metric in metrics
                if isinstance(metric, SingleTurnMetric)
            ]
        elif sample_type == MultiTurnSample:
            _ = [
                executor.submit(
                    metric.multi_turn_ascore,
                    sample,
                    row_group_cm,
```

mini 侧 `aevaluate` 的签名与这一装配口径对齐：

**`mini_ragas/evaluate.py · 第 114–126 行`（mini 内核）**

```python
async def aevaluate(
    dataset: Union[EvaluationDataset, Sequence[Dict[str, Any]]],
    metrics: Optional[Sequence[Union[str, Metric]]] = None,
    judge: Optional[ScriptedJudge] = None,
    embeddings: Optional[HashEmbedding] = None,
    raise_exceptions: bool = False,
    show_progress: bool = True,
    batch_size: Optional[int] = None,
    column_map: Optional[Dict[str, str]] = None,
    token_usage_parser: Optional[Callable[[Any], TokenUsage]] = None,
    run_config: Optional[RunConfig] = None,
) -> EvaluationResult:
    """异步批量评测：装配指标、分流样本、执行打分并组装结果。
```

默认指标为 4 个：`answer_relevancy` / `context_precision` / `faithfulness` / `context_recall`，顺序与真实侧一致；不是单 faithfulness，也不是 6 个。`raise_exceptions` 默认 `False`，单条失败记 NaN；`token_usage_parser` 默认 `None`，不传 parser 则不记 token 与成本。

### 0.4.3 结果装配、聚合与成本记账

执行器返回结果后，真实侧按指标名组装逐样本分数列表，构造 `EvaluationResult`（`scores` / `dataset` / `binary_columns` / `cost_cb` / `traces` / `ragas_traces` / `run_id`；无独立 `prompts`、`token_usage` 字段，token 用量经 `cost_cb` 记账）。mini 侧 `result.py` 的 `process()` 完成同样装配，`aggregate()` 对单指标序列求均值并过滤 NaN；无有效样本返回 NaN，而不是 0。

成本记账是前置课必须讲清的边界：`evaluate` 默认 `token_usage_parser=None`，此时结果不挂成本槽位；调用 `total_tokens()` / `total_cost()` 会抛错，提示需要先传 parser。`TokenUsage.__add__` 要求两边同 model，不同 model 抛异常；mini 侧成本槽位只记账“是否存在”，明细由教学构造，不解析真实 token 明细。

### 0.4.4 前置 demo：首跑快照对照

快照 `outputs/expected/prelude_01_first_eval_run.txt` 0.4.2 节记录默认指标与默认口径：`default_metrics: ["answer_relevancy", "context_precision", "faithfulness", "context_recall"]`，`raise_exceptions_default: false`，`token_usage_parser_default: null`。0.4.3 节逐指标分数为：

- `answer_relevancy: [0.899059, 0.92344, 0.859722, 0.960445]`
- `context_precision: [1.0, 1.0, 1.0, 1.0]`
- `context_recall: [1.0, 1.0, 1.0, 1.0]`
- `faithfulness: [1.0, 1.0, 0.5, 0.0]`
- `aggregate: {"answer_relevancy": 0.910667, "context_precision": 1.0, "context_recall": 1.0, "faithfulness": 0.625}`

0.4.4 节记录成本口径：`cost_recorded: false`；未传 parser 时 `total_tokens()` 抛 `RagasError`，文案为 `"token usage is not recorded: pass token_usage_parser to evaluate() before calling total_tokens()"`。

以上分数全部来自 mini 规则化近似的确定性输出，不代表真实 LLM 判定；读快照时按“输入样本 → 注入 Judge / 嵌入 → 逐指标打分 → 装配结果 → 聚合均值”的顺序核对，不要只看最终答案文本。回到生命周期主线：构造样本与校验保证列契约与类型匹配，Judge / 嵌入注入决定判定质量，执行层负责并发与异常兜底，结果装配与聚合产出可对比的读数，成本记账在传入 parser 后才生效。后续章节沿这条主线逐段下钻：第一篇讲清样本与结果模型，第三、四篇讲各指标的算法与陷阱，第五篇把读数放进批量评估、报告、门禁与反馈闭环。

# 第一篇 数据模型

本篇先把评测链路在数据层使用的三套模型钉住：样本（单轮 / 多轮）、数据集容器与结果对象。RAGAS 的所有指标计算、批量评测与合成测试集生成，最终都落到这些结构化字段上；字段名、可选性、缺列判定与序列化口径一旦记错，后续指标接入与结果归因都会出现错位。本篇真实侧内容只做 v0.4.4 源码锚点精读，运行结果一律来自 mini_ragas 离线案例与对应快照，不在讲义中编造任何真实模型实测数字。

## 第 1 章 样本与数据集：SingleTurnSample、MultiTurnSample 与 EvaluationDataset

### 一、本章目标与前置

本章解决一个基础问题：一条进入 RAGAS 评测链路的样本，在数据层到底由哪些字段构成，单轮样本与多轮样本的字段边界和校验规则分别是什么，数据集容器如何把这批样本组织起来并完成序列化。前置概念是 RAG 评测的最小输入：用户提问、检索上下文、模型回答、参考真值，以及在 Agent 场景下的多轮消息序列与参考工具调用。本章不展开各指标如何消费这些字段，只把样本模型本身的字段表、可选性、校验顺序与 JSONL 往返口径讲清。

阅读本章需要区分两条容易混淆的线索：第一条是样本字段名与基类合法列名的口径差异，样本对象上的字段叫 `rubrics`，而指标基类维护的合法列名写作 `rubric`，二者不能互相替换；第二条是单轮与多轮样本的类型约束，单轮样本的查询是字符串，多轮样本的 `user_input` 是消息对象列表，且工具返回消息有硬性的前后次序校验。真实侧用 Pydantic 模型承载这些字段并在校验器里抛异常，mini 侧用纯 Python dataclass 加 `__post_init__` 完成同样的校验，报错文案与 `errors.py` 登记一致。

再往下一层看，样本模型不直接暴露“必填 / 选填”的硬约束：除多轮样本的 `user_input` 外，单轮样本几乎所有字段都可以为空，缺哪一列是指标侧 `required_columns` 契约在评测校验阶段判定的。这意味着同一份样本可以被多个指标复用，只要指标需要的列都在数据集特征里；反过来，一条缺参考真值的样本不会在构造时失败，只会在需要 `reference` 的指标上报缺列错误。理解这条分层，才能读懂第 2 章的数据集对齐与第 3 章的结果聚合为什么都以“列是否存在”而不是“样本是否完整”作为判定单位。

从工程落地角度看，样本模型是评测链路与业务系统之间的契约边界：业务侧只要按字段语义填好查询、上下文、回答与真值，评测侧不关心样本来自日志回放、人工标注还是合成测试集；反之，评测指标只通过字段名读取所需输入，不向业务侧暴露模型内部结构。理解这条边界后，阅读本章源码时可以先从字段表入手，再读校验规则，最后读序列化与容器方法；字段可选性、缺列判定、单多轮区分三条主线分别对应单轮样本、指标契约、多轮消息校验三个代码块。

需要提醒的是，字段名口径在版本升级与跨实现对照时最容易出错：旧版本使用的查询、上下文、回答、真值四个列名在新版本中已经整体更换，旧列由数据集入口自动转换；样本对象上的细则字段与指标基类合法列名用字不同，拼写不一致会直接导致字段不被识别。学习时建议对照快照里的字典键名逐字记，不要凭英文语义猜测；一旦字段名与快照不符，先回到样本模型源码核对，再检查装配链路是否做了列名映射。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| SingleTurnSample | 单轮评测样本：查询、检索上下文、参考上下文、回答、参考真值与打分细则均为可选字段 | mini_ragas/schema.py |
| MultiTurnSample | 多轮评测样本：`user_input` 为消息对象列表，另含参考答案、参考工具调用、参考主题与打分细则 | mini_ragas/schema.py |
| EvaluationDataset | 单 / 多轮样本混合的内存容器，支持字典列表装配、JSONL 存取与列名映射 | mini_ragas/schema.py |
| HumanMessage / AIMessage / ToolMessage | 多轮对话中的人侧发言、助手消息（可带 tool_calls）、工具返回消息三类消息对象 | mini_ragas/schema.py |
| rubrics | 样本对象上的打分细则字段，类型为可选字典；注意与基类合法列名 `rubric` 区分 | mini_ragas/schema.py |
| reference_contexts | 参考语料上下文字段，与检索得到的 `retrieved_contexts` 区分，用于检索侧召回类指标 | mini_ragas/schema.py |
| is_multi_turn | 数据集是否纯多轮的判定方法，样本全部为 MultiTurnSample 才返回 True | mini_ragas/schema.py |

### 三、真实源码逐段讲解

样本基类 `BaseSample` 提供三类通用行为：`to_dict` 用 `model_dump(exclude_none=True)` 剥除 None 字段，`get_features` 返回非空键名列表，`to_string` 把键值拼成可读文本。单轮与多轮样本都继承这套序列化行为，因此“剥 None 再序列化”是样本层的统一约定，数据集层不需要重复实现空值过滤。

**`src/ragas/dataset_schema.py · 第 29–46 行`（真实源码）**

```python
class BaseSample(BaseModel):
    """
    Base class for evaluation samples.
    """

    def to_dict(self) -> t.Dict:
        """
        Get the dictionary representation of the sample without attributes that are None.
        """
        return self.model_dump(exclude_none=True)

    def get_features(self) -> t.List[str]:
        """
        Get the features of the sample that are not None.
        """
        return list(self.to_dict().keys())

    def to_string(self) -> str:
```

真实侧 `SingleTurnSample` 在 `BaseSample` 之上声明全部可选字段：查询、检索上下文、参考上下文、上下文 ID、回答、参考真值、打分细则、角色名、查询风格与查询长度。这些字段没有任何一个是构造必填项，缺哪一列由具体指标的 `required_columns` 契约决定，而不是由样本模型强制。

**`src/ragas/dataset_schema.py · 第 54–80 行`（真实源码）**

```python
class SingleTurnSample(BaseSample):
    """
    Represents evaluation samples for single-turn interactions.

    Attributes
    ----------
    user_input : Optional[str]
        The input query from the user.
    retrieved_contexts : Optional[List[str]]
        List of contexts retrieved for the query.
    reference_contexts : Optional[List[str]]
        List of reference contexts for the query.
    retrieved_context_ids : Optional[List[Union[str, int]]]
        List of IDs for retrieved contexts.
    reference_context_ids : Optional[List[Union[str, int]]]
        List of IDs for reference contexts.
    response : Optional[str]
        The generated response for the query.
    multi_responses : Optional[List[str]]
        List of multiple responses generated for the query.
    reference : Optional[str]
        The reference answer for the query.
    rubric : Optional[Dict[str, str]]
        Evaluation rubric for the sample.
    persona_name : Optional[str]
        Name of the persona used in query generation.
    query_style : Optional[str]
```

字段口径上必须记牢一个易错点：样本字段实际名是 `rubrics`（字典），源码 docstring 里曾写作 `rubric`，而指标基类 `VALID_COLUMNS` 维护的合法列名也是 `rubric`；构造样本时传 `rubric=` 不会被 Pydantic 识别。其余字段中，`retrieved_contexts` 是检索系统实际召回的片段列表，`reference_contexts` 是参考语料，二者供检索侧指标分别使用；`reference` 是参考答案，供生成侧正确性类指标比对。`persona_name`、`query_style`、`query_length` 是合成测试集写入的元信息，供报告按角色、风格、长度切片聚合，评测指标本身不直接消费。

多轮样本的字段结构与单轮不同：`user_input` 是必填的消息列表，成员只能是 HumanMessage、AIMessage、ToolMessage 三类；另外可选参考答案、参考工具调用、打分细则与参考主题。

**`src/ragas/dataset_schema.py · 第 100–122 行`（真实源码）**

```python
class MultiTurnSample(BaseSample):
    """
    Represents evaluation samples for multi-turn interactions.

    Attributes
    ----------
    user_input : List[Union[HumanMessage, AIMessage, ToolMessage]]
        A list of messages representing the conversation turns.
    reference : Optional[str], optional
        The reference answer or expected outcome for the conversation.
    reference_tool_calls : Optional[List[ToolCall]], optional
        A list of expected tool calls for the conversation.
    rubrics : Optional[Dict[str, str]], optional
        Evaluation rubrics for the conversation.
    reference_topics : Optional[List[str]], optional
        A list of reference topics for the conversation.
    """

    user_input: t.List[t.Union[HumanMessage, AIMessage, ToolMessage]]
    reference: t.Optional[str] = None
    reference_tool_calls: t.Optional[t.List[ToolCall]] = None
    rubrics: t.Optional[t.Dict[str, str]] = None
    reference_topics: t.Optional[t.List[str]] = None
```

多轮校验集中在 `validate_user_input`：先要求 `user_input` 必须是列表；逐条检查消息类型；ToolMessage 出现之前必须已经出现过 AIMessage；ToolMessage 只能跟在带 `tool_calls` 的 AIMessage 后面，或者跟在另一个 ToolMessage 后面。违反任一条都会在校验器阶段直接抛错，而不是等到指标计算时才暴露。

**`src/ragas/dataset_schema.py · 第 124–150 行`（真实源码）**

```python
    @field_validator("user_input")
    @classmethod
    def validate_user_input(
        cls,
        messages: t.List[t.Union[HumanMessage, AIMessage, ToolMessage]],
    ) -> t.List[t.Union[HumanMessage, AIMessage, ToolMessage]]:
        """Validates the user input messages."""
        if not all(
            isinstance(m, (HumanMessage, AIMessage, ToolMessage)) for m in messages
        ):
            raise ValueError(
                "All inputs must be instances of HumanMessage, AIMessage, or ToolMessage."
            )

        has_seen_ai_message = False

        for i, m in enumerate(messages):
            if isinstance(m, AIMessage):
                has_seen_ai_message = True

            elif isinstance(m, ToolMessage):
                # Rule 1: ToolMessage must be preceded by an AIMessage somewhere in the conversation
                if not has_seen_ai_message:
                    raise ValueError(
                        "ToolMessage must be preceded by an AIMessage somewhere in the conversation."
                    )

```

这条次序规则对应真实 Agent 对话的协议：助手必须先发出一次带工具调用请求的 AIMessage，系统才允许回灌一条 ToolMessage；若 ToolMessage 打头，或跟在没有 tool_calls 的 AIMessage 后，对话状态本身不合法，评测应当拒绝而不是硬算。`reference_tool_calls` 记录期望的工具调用序列，`reference_topics` 记录期望覆盖的主题，供多轮与工具类指标比对。

数据集抽象基类 `RagasDataset` 是泛型结构，持有样本列表，`__post_init__` 校验样本同类，`to_list` 与 `from_list` 声明为抽象方法；`EvaluationDataset` 继承该基类，额外带 backend 与 name 两个元信息字段。

**`src/ragas/dataset_schema.py · 第 186–202 行`（真实源码）**

```python
@dataclass
class RagasDataset(ABC, t.Generic[Sample]):
    samples: t.List[Sample]

    def __post_init__(self):
        self.samples = self.validate_samples(self.samples)

    @abstractmethod
    def to_list(self) -> t.List[t.Dict]:
        """Converts the samples to a list of dictionaries."""
        pass

    @classmethod
    @abstractmethod
    def from_list(cls: t.Type[T], data: t.List[t.Dict]) -> T:
        """Creates an RagasDataset from a list of dictionaries."""
        pass
```

mini 侧的单轮样本用 dataclass 承载同一组字段，`to_dict` 按固定字段顺序剥除 None 后输出，保证序列化结果稳定可复现；`get` 方法按列名取值，取不到返回 None，供缺列预检统一调用。

**`mini_ragas/schema.py · 第 89–118 行`（mini 内核）**

```python
class SingleTurnSample:
    """单轮评测样本：查询 + 检索上下文 + 模型回答 + 参考真值。

    除 ``user_input`` 外字段均可缺省，由指标 ``required_columns`` 决定必填；
    样本字段名是 ``rubrics``（不是 ``rubric``）。
    """

    user_input: Optional[str] = None
    retrieved_contexts: Optional[List[str]] = None
    reference_contexts: Optional[List[str]] = None
    reference_context_ids: Optional[List[str]] = None
    response: Optional[str] = None
    reference: Optional[str] = None
    rubrics: Optional[Dict[str, str]] = None
    persona_name: Optional[str] = None
    query_style: Optional[str] = None
    query_length: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典，剥除 None 字段。"""
        payload: Dict[str, Any] = {}
        for name in (
            "user_input", "retrieved_contexts", "reference_contexts",
            "reference_context_ids", "response", "reference", "rubrics",
            "persona_name", "query_style", "query_length",
        ):
            value = getattr(self, name)
            if value is not None:
                payload[name] = value
        return payload
```

mini 的多轮样本把校验逻辑放在 `__post_init__` 里委托给静态方法 `validate_user_input`，规则与真实侧逐条对齐：消息类型必须三类之一；未见 AIMessage 之前不允许出现 ToolMessage；前一条消息要么是 ToolMessage，要么是带 tool_calls 的 AIMessage。校验失败时抛出 `ValidationError`，文案带位置序号。

**`mini_ragas/schema.py · 第 126–177 行`（mini 内核）**

```python
class MultiTurnSample:
    """多轮评测样本：消息序列 + 参考工具调用 / 参考主题。

    user_input 必填；ToolMessage 次序有硬校验（见 ``validate_user_input``）。
    """

    user_input: List[Message]
    reference: Optional[str] = None
    reference_tool_calls: Optional[List[Dict[str, Any]]] = None
    rubrics: Optional[Dict[str, str]] = None
    reference_topics: Optional[List[str]] = None

    def __post_init__(self) -> None:
        self.validate_user_input(self.user_input)

    @staticmethod
    def validate_user_input(messages: List[Message]) -> None:
        """校验消息类型与 ToolMessage 次序（口径同真实侧 L124-L167）。

        - 每条必须是 HumanMessage / AIMessage / ToolMessage；
        - ToolMessage 前必须已出现 AIMessage；
        - ToolMessage 只能跟在带 tool_calls 的 AIMessage 或另一个 ToolMessage 后。
        """
        if not isinstance(messages, list):
            raise ValidationError(
                "MultiTurnSample.user_input must be a list of messages"
            )
        seen_assistant = False
        for index, message in enumerate(messages):
            if isinstance(message, HumanMessage):
                continue
            if isinstance(message, AIMessage):
                seen_assistant = True
                continue
            if isinstance(message, ToolMessage):
                if not seen_assistant:
                    raise ValidationError(
                        f"ToolMessage cannot appear before any AIMessage (position {index})"
                    )
                previous = messages[index - 1]
                prev_ok = isinstance(previous, ToolMessage) or (
                    isinstance(previous, AIMessage) and previous.tool_calls is not None
                )
                if not prev_ok:
                    raise ValidationError(
                        f"ToolMessage must follow an AIMessage with tool_calls "
                        f"or another ToolMessage (position {index})"
                    )
                continue
            raise ValidationError(
                f"unsupported message type at position {index}: {type(message).__name__}"
            )
```

数据集容器 `EvaluationDataset` 在 `from_list` 装配时按 `user_input` 是否为列表判定单轮还是多轮：列表消息回构成 MultiTurnSample，字符串走 SingleTurnSample；装配前先做 v1 旧列名转换，再统一进入样本类型一致性复检。

**`mini_ragas/schema.py · 第 250–266 行`（mini 内核）**

```python
    @classmethod
    def from_list(
        cls,
        data: Sequence[Dict[str, Any]],
        name: Optional[str] = None,
    ) -> "EvaluationDataset":
        """从字典列表构造；按 ``user_input`` 是否为列表判定单 / 多轮。"""
        samples: List[Sample] = []
        for raw in data:
            row = convert_v1_to_v2(dict(raw))
            if isinstance(row.get("user_input"), list):
                messages = [_message_from_dict(item) for item in row["user_input"]]
                row.pop("user_input")
                samples.append(MultiTurnSample(user_input=messages, **row))
            else:
                samples.append(SingleTurnSample(**row))
        return cls(samples, name=name)
```

对照真实侧：真实数据集是 `RagasDataset` 泛型容器，与 HuggingFace Dataset 只是可互转关系，并不是后者的子类；`to_hf_dataset` / `from_hf_dataset` 在两侧字典列表之间转换，缺 datasets 依赖时抛 ImportError；`to_pandas` / `from_pandas` 同样在缺 pandas 时抛 ImportError。mini 侧不持有 HF Dataset 与 pandas 依赖，样本统一放在内存列表，对外暴露 `to_list`、`to_jsonl`、`from_jsonl`、`missing_columns`、`validate`、切片取值等与真实侧同名的方法。`__getitem__` 对 int 取单条样本、对 slice 切出新数据集，两侧行为一致。

再看数据集装配的类型判定分支：真实侧 `from_list` 先检查每条行内 `user_input` 是否为列表，全部为列表才构造 MultiTurnSample，否则走 SingleTurnSample；`to_list` 对多轮样本额外把消息里非字符串的 content 转成 JSON 串，保证序列化结果可落盘。`EvaluationDataset` 还带 backend 与 name 两个元信息字段，backend 标记存储来源（内存、本地 csv、本地 jsonl、gdrive 等），评测过程本身不依赖 backend 读写，只用于来源追溯。

mini 容器侧有两条配套实现：`_validate_homogeneous_types` 按样本类名去重复检类型，允许单轮与多轮混合，但不允许出现第三种样本类型；`append` 追加样本后复检同一份类型约束，`__len__` 与 `__getitem__` 对外提供与列表一致的下标访问。需要注意，混合数据集里缺列校验只针对与指标轮次匹配的样本，避免多轮指标的参考列误伤单轮样本，这条不变量在第一篇数据模型层先埋下，第 18 章多轮指标接入时再展开。

从评测主链路回看样本模型的位置：`evaluate()` 拿到数据集后先 remap 列名、再做 v1 到 v2 转换、装配成 EvaluationDataset，然后依次跑 `validate_required_columns` 与 `validate_supported_metrics`，最后才逐样本提交指标打分。样本字段在这条链路里只被读取与序列化，不承担计算；指标需要哪一列，由指标基类的 `required_columns` 声明。这也是本章反复强调“字段可选、缺列由指标决定”的原因：样本模型保持开放，列契约下放到指标层。

### 四、动手验证

运行命令：`python3 demos/run_all.py --check --only demo_01_sample_dataset`；若快照需要刷新，用 `python3 demos/run_all.py --update --only demo_01_sample_dataset`。

快照 `outputs/expected/demo_01_sample_dataset.txt` 的 1.1 节记录单轮样本字段：`field_keys` 为 `["persona_name", "query_length", "query_style", "reference", "response", "retrieved_contexts", "rubrics", "user_input"]`，样本对象上的细则字段名是 `rubrics`，而 `rubric_attr_exists: false` 证实 `hasattr(sample, "rubric")` 为 False，传 `rubric=` 不会被识别。1.2 节装配 4 条单轮样本：`n_samples: 4`、`is_multi_turn: false`，首行键含 `reference_contexts`、`retrieved_contexts`、`response`、`reference`、`user_input` 等。

1.3 节多轮样本派生属性：`response` 为 `"温控范围二到八摄氏度，当前 4 摄氏度，正常。"`，`tool_calls` 为 `[{"args": {"route": "广州-深圳"}, "id": "call_1", "name": "query_shipment"}]`，`reference_topics: ["冷链", "温控"]`。1.4 节把 ToolMessage 放在第一条触发校验：`validation_error: "ToolMessage cannot appear before any AIMessage (position 0)"`。1.5 节 JSONL 往返：`file_name: "dataset.jsonl"`、`n_restored: 4`、`round_trip_equal: true`，写回读回的逐行字典完全相等。

小实验（不改快照）：在 `mini_ragas/schema.py` 中对照 `SingleTurnSample.to_dict` 的字段顺序与 1.1 节 `field_keys`，确认 None 字段被剥除；再构造一条 AIMessage 在前、ToolMessage 在后的消息序列，观察校验通过，调换顺序后复现 1.4 节的报错。最后对照真实侧 `dataset_schema.py#L358-L378` 的 `is_multi_turn` 与 `to_list`，理解多轮样本序列化时消息 content 会被转成字符串的处理分支。

### 五、自测题与答案

1. SingleTurnSample 的构造字段是否有必填项？缺列由谁决定？
答：没有必填字段，全部为 Optional；缺哪一列由具体指标的 `required_columns` 契约决定，样本模型本身不强制，见 `src/ragas/dataset_schema.py#L54-L97`。

2. 样本对象上的打分细则字段名是什么？与基类合法列名 `rubric` 是什么关系？
答：样本字段名是 `rubrics`（字典）；`VALID_COLUMNS` 基类合法列名写作 `rubric`，二者口径不同，构造样本传 `rubric=` 不会被识别，快照 `rubric_attr_exists: false` 见 `outputs/expected/demo_01_sample_dataset.txt` 1.1 节。

3. MultiTurnSample 的 `user_input` 类型是什么？ToolMessage 有哪些次序约束？
答：`user_input` 是 HumanMessage / AIMessage / ToolMessage 消息对象列表；ToolMessage 前必须已出现 AIMessage，且只能跟在带 tool_calls 的 AIMessage 或另一个 ToolMessage 后，见 `src/ragas/dataset_schema.py#L124-L167`。

4. mini 侧 `from_list` 如何判定一条样本是单轮还是多轮？
答：按行内 `user_input` 是否为列表判定：列表消息还原为 MultiTurnSample，否则构造 SingleTurnSample，见 `mini_ragas/schema.py#L257-L265`。

5. 快照 demo_01 中 JSONL 往返后样本条数与相等性是多少？
答：`n_restored: 4`、`round_trip_equal: true`，见 `outputs/expected/demo_01_sample_dataset.txt` 1.5 节。

## 第 2 章 数据集加载与对齐：JSONL、字段映射与缺失值

### 一、本章目标与前置

本章聚焦：一份外部评测数据（可能是旧版列名、可能是自定义中文列名、可能存在缺列）如何被对齐成 RAGAS 内部标准列后进入评测，数据集支持哪些序列化格式，缺列时在哪一层、以什么异常形式报错。前置是第 1 章的样本字段表：标准列包括 `user_input`、`retrieved_contexts`、`reference_contexts`、`response`、`reference`、`rubric`。本章不展开指标侧的列契约校验，只讲数据集容器自身的加载、映射、转换与缺失值处理。

阅读本章要把三条对齐规则分开：v1 旧列名到 v2 标准列是自动转换；自定义列名到标准列是显式映射；缺列判定发生在数据集 `validate` 阶段。需要注意两个口径细节：列名映射方向是 `{标准列: 用户列名}`，代码内部反转为 `{用户列: 标准列}` 后再搬运值；v1 转换只在标准列尚不存在时才搬运旧列值，标准列已存在时旧列名不会被清理。

再补一层流程视角：真实评测入口拿到数据集后，先 remap 列名，再做 v1 到 v2 转换，然后装配成 `EvaluationDataset`，接着执行 `validate_required_columns` 与 `validate_supported_metrics`。也就是说，列对齐全部发生在指标计算之前，数据集一旦进入指标打分阶段，字段名就已经是标准列；本章讲的 JSONL 往返、列名映射、v1 转换与缺列预检，正是这条前置链路在容器层的对应实现。

从数据工程角度看，加载与对齐这一层解决的是异构来源归一问题：不同业务系统导出的表，列名习惯不同，历史版本残留的字段名不同，部分行还可能缺填某些列。容器层把这些差异统一收口到标准列上，后续指标、聚合、报告都只面对一套字段名，不必各自处理别名与旧名。读源码时建议按顺序追踪一条外部字典行的去向：先看映射函数如何反转键，再看 v1 转换函数如何取旧键搬新键，最后看缺列预检如何汇总缺失集合；三个环节各对应一个独立函数，报错时点与报错文案都在这一层确定。

序列化格式上还要形成稳定认识：数据集只提供 JSONL 与 CSV 两种落盘方式，没有通用 JSON 文件入口；JSONL 逐行写、逐行读，空行跳过，读回为空数据集；CSV 面向表格工具互转。旧列名转换、自定义列名映射都只在装配数据集时生效，落盘文件本身保留写入时的键名；再次读回时如果仍是旧列或别名，需要在加载入口重复对齐。缺列不是写盘时拦截，而是在评测校验阶段按指标必填列判定，一条样本缺某列不会影响其他样本被读取，只会在需要该列的指标上报错。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| JSONL | 每行一个 JSON 对象的序列化格式，数据集提供 `to_jsonl` / `from_jsonl` 读写，无 `to_json` / `from_json` | mini_ragas/schema.py |
| convert_v1_to_v2 | v1 旧列名 question / contexts / answer / ground_truth 到 v2 标准列的自动转换函数 | mini_ragas/schema.py |
| remap_column_names | 按 `{标准列: 用户列名}` 方向做列名对齐的容器方法，原地修改样本 | mini_ragas/schema.py |
| missing_columns | 返回所有样本中取不到的必选列名并集，用于缺列预检 | mini_ragas/schema.py |
| MissingColumnError | 必选列缺失时抛出的业务异常，文案含缺哪些列 | mini_ragas/errors.py |
| REQUIRED_COLS_V1 | v1 到 v2 列名对照表：question→user_input、contexts→retrieved_contexts、answer→response、ground_truth→reference | mini_ragas/config.py |
| features | 数据集非空键名集合，供指标必填列做子集判定的输入 | src/ragas/dataset_schema.py |

### 三、真实源码逐段讲解

真实侧数据集的落盘格式集中在 `EvaluationDataset`：提供 `to_csv`、`to_jsonl`、`from_jsonl`，逐行 `json.dumps(..., ensure_ascii=False)` 写出；仓库内没有 `to_json` / `from_json` 方法，评测数据集默认走 JSONL 而不是单文件 JSON 数组。CSV 路径在数据为空时直接返回，不写表头。

**`src/ragas/dataset_schema.py · 第 272–299 行`（真实源码）**

```python
    def to_csv(self, path: t.Union[str, Path]):
        """Converts the dataset to a CSV file."""
        import csv

        data = self.to_list()
        if not data:
            return

        fieldnames = data[0].keys()

        with open(path, "w", newline="") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for row in data:
                writer.writerow(row)

    def to_jsonl(self, path: t.Union[str, Path]):
        """Converts the dataset to a JSONL file."""
        with open(path, "w") as jsonlfile:
            for sample in self.to_list():
                jsonlfile.write(json.dumps(sample, ensure_ascii=False) + "\n")

    @classmethod
    def from_jsonl(cls: t.Type[T], path: t.Union[str, Path]) -> T:
        """Creates an EvaluationDataset from a JSONL file."""
        with open(path, "r") as jsonlfile:
            data = [json.loads(line) for line in jsonlfile]
        return cls.from_list(data)
```

列名重映射入口在 `validation.py`：入参 `column_map` 的方向是标准列到用户列名，函数内部构造反转变量后调用 `rename_columns`，把用户列的值搬到标准列名下。这个方向最容易写反：调用方给的是“标准列对应到哪个用户列”，代码内部才反过来用用户列做键索引。

**`src/ragas/validation.py · 第 14–20 行`（真实源码）**

```python
def remap_column_names(dataset: Dataset, column_map: dict[str, str]) -> Dataset:
    """
    Remap the column names in case dataset uses different column names
    """

    inverse_column_map = {v: k for k, v in column_map.items()}
    return dataset.rename_columns(inverse_column_map)
```

v1 旧列名到 v2 标准列的对照表在 `utils.py`：`user_input` 对应旧名 `question`，`retrieved_contexts` 对应 `contexts`，`response` 对应 `answer`，`reference` 对应 `ground_truth`；数据集转换在评测链路入口自动完成，不需要手工改名。行级转换函数按对照表逐字段取键，数据集级转换只对当前特征里存在的旧列生成重命名映射。

**`src/ragas/utils.py · 第 213–235 行`（真实源码）**

```python
REQUIRED_COLS_v1 = {
    "user_input": "question",
    "retrieved_contexts": "contexts",
    "response": "answer",
    "reference": "ground_truth",
}


def get_required_columns_v1(metric: Metric):
    required_cols = metric.required_columns.get("SINGLE_TURN", set())
    required_cols = [REQUIRED_COLS_v1.get(col) for col in required_cols]
    return [col for col in required_cols if col is not None]


def convert_row_v1_to_v2(row: t.Dict[str, t.Any]) -> t.Dict[str, t.Any]:
    required_cols_v2 = {k: v for v, k in REQUIRED_COLS_v1.items()}
    return {required_cols_v2[k]: v for k, v in row.items() if k in required_cols_v2}


def convert_v1_to_v2_dataset(dataset: Dataset) -> Dataset:
    columns_map = {v: k for k, v in REQUIRED_COLS_v1.items() if v in dataset.features}
    return dataset.rename_columns(columns_map)

```

mini 侧的 v1 转换函数逐列查表：仅当旧列在行内存在且新列尚不存在时才搬运并弹出旧列；若 v2 标准列已经存在，旧列名原样留在字典里，不被覆盖也不被清理。这条保守规则是为了避免自动转换把用户已经填好的标准列冲掉。

**`mini_ragas/schema.py · 第 229–235 行`（mini 内核）**

```python
def convert_v1_to_v2(row: Dict[str, Any]) -> Dict[str, Any]:
    """v1 旧列名转 v2 标准列名（question/contexts/answer/ground_truth）。"""
    converted = dict(row)
    for old, new in config.REQUIRED_COLS_V1.items():
        if old in converted and new not in converted:
            converted[new] = converted.pop(old)
    return converted
```

mini 的 `from_jsonl` 逐行读取、空行跳过，空文件读回为空数据集；`remap_column_names` 先反转映射，再在每条样本字典上按反转后的方向搬运值，标准列已存在时只删除别名键。`to_jsonl` 写出前先创建父目录，保证相对路径目录缺失时不会写盘失败。

**`mini_ragas/schema.py · 第 281–305 行`（mini 内核）**

```python
    @classmethod
    def from_jsonl(cls, path: str, name: Optional[str] = None) -> "EvaluationDataset":
        """从 JSONL 文件读回数据集；空文件返回空数据集。"""
        rows: List[Dict[str, Any]] = []
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return cls.from_list(rows, name=name)

    def remap_column_names(self, column_map: Dict[str, str]) -> None:
        """按 ``{标准列: 用户列名}`` 方向重命名字段（原地修改）。

        真实侧 validation.py L14-L20：入参方向是标准列 → 用户列名，内部反转
        后把用户列的值搬到标准列。
        """
        inverse = {user_col: std_col for std_col, user_col in column_map.items()}
        for sample in self.samples:
            row = sample.to_dict()
            for user_col, std_col in inverse.items():
                if user_col in row and std_col not in row:
                    setattr(sample, std_col, row.pop(user_col))
                elif user_col in row:
                    row.pop(user_col)
```

缺列预检与报错在容器方法上：`missing_columns` 汇总所有样本中取不到的列名；`validate` 发现缺列即抛 `MissingColumnError`，文案带上缺哪些列。判定口径是“任一样本取不到就算缺”，因此混合数据集只要有一条样本缺某列，该列就进入缺列集合。

**`mini_ragas/schema.py · 第 307–319 行`（mini 内核）**

```python
    def missing_columns(self, required: Sequence[str]) -> List[str]:
        """返回所有样本中取不到的必选列名并集。"""
        return [
            column
            for column in required
            if any(sample.get(column) is None for sample in self.samples)
        ]

    def validate(self, required_columns: Sequence[str]) -> None:
        """校验必选列齐全；缺列抛 ``MissingColumnError``（文案含列名）。"""
        missing = self.missing_columns(required_columns)
        if missing:
            raise MissingColumnError(missing)
```

对照真实侧：真实侧评测链路在装配数据集后依次执行 `validate_required_columns` 与 `validate_supported_metrics`，前者检查指标必填列是否都在数据集特征中，后者检查单轮数据集只能配单轮指标、多轮数据集只能配多轮指标，类型不匹配直接抛 ValueError。这里有一条 mini 的已知边界：mini 样本是 dataclass、没有自由字段，`from_list` 对标准列名之外的键直接抛错，因此真实侧那种“在表头层面把用户列名重命名”的链路在 mini 内只保留接口方向与反转口径，未整体演练用户列名搬运；demo 做法是先把外部行按映射对齐成标准字典再装配数据集。

另一条已登记口径：空数据集的 `is_multi_turn()` 用 `all(...)` 判定，空序列上 `all()` 恒为 True，所以空集返回 True，这与“空集应为单轮”的直觉不同，测试按当前实现固化。序列化边界上还要注意：真实侧数据集可转 HF Dataset 与 pandas DataFrame，mini 侧只保留字典列表与 JSONL，不引入这两类重依赖。

把对齐链路按顺序拆开看：第一步是列名重映射，处理的是同一套语义列在不同业务表里的异名；第二步是 v1 到 v2 转换，处理的是历史版本列名的整体迁移；第三步才是缺列与类型校验。三步在评测入口串行执行，任何一步失败都会在指标打分之前抛出。真实侧 `convert_row_v1_to_v2` 按对照表反向取键，`convert_v1_to_v2_dataset` 只对当前 features 里存在的旧列生成 rename 映射，`convert_v2_to_v1_dataset` 则反向用于把 v2 数据集导出回旧口径。

缺列校验的判定细节值得展开：`validate_required_columns` 取每个指标的必填列集合，与数据集可用特征集合做子集判定，缺列时列出缺哪些列并抛 ValueError；`validate_supported_metrics` 先取数据集样本类型，单轮样本只允许配 SingleTurnMetric，多轮样本只允许配 MultiTurnMetric，跨类型同样抛 ValueError。这两层校验把“列齐不齐”和“类型配不配”分开，报错信息可以直接定位到具体指标名。

mini 侧的列对齐保留了方向与反转口径，但有两条已登记边界：其一，样本是 dataclass、没有自由字段，`from_list` 对标准列名之外的键直接抛错，外部别名列必须先按映射对齐成标准字典再装配，真实侧那种表头层面的 rename 链路在 mini 内未整体演练；其二，`convert_v1_to_v2` 只在 `old in row and new not in row` 时搬运并弹出旧列，v2 列已存在时旧列原样保留。空数据集返回空列表、长度为 0，`is_multi_turn()` 在空集上为 True，这两条行为都由测试固化。

### 四、动手验证

运行命令：`python3 demos/run_all.py --check --only demo_02_load_align`；刷新快照用 `python3 demos/run_all.py --update --only demo_02_load_align`。

验证时建议按三条规则对照快照：先看装配后的字典键名是否与标准列完全一致，再看映射反转前后的字典方向是否正确，最后看缺列报错文案列出的列名。JSONL 往返只校验读回条数与字典内容一致，不校验文件格式以外的额外转换；空文件读回为空数据集，长度为零。需要特别注意教学侧的两条边界：样本是纯数据类、没有自由字段，标准列之外的键直接抛错，外部别名列必须先对齐成标准字典再装配；旧列转换在标准列已存在时不覆盖旧值，也不清理旧键名，这条保守规则防止自动转换冲掉用户已填的标准列。

再补一条实操判断：拿到外部表先确认列名属于哪一类，旧版列名走自动转换，自定义别名走显式映射，映射方向写成标准列对应用户列，代码内部再反转；缺列在数据集校验阶段按指标必填列汇总，报错文案直接列出缺失列名，定位后回到外部表补填而不是在样本构造时拦截。序列化往返不改变键名，再次加载仍需重复对齐；混合数据集允许单轮与多轮并存，但类型不匹配的指标在后续校验阶段被拦截，这一层边界在本章只标注位置，具体指标契约留待指标章节展开。对照快照时优先核对字典键名与映射方向，报错文案中的缺失列名要与快照逐字一致，避免把别名列误判成缺列。

快照 `outputs/expected/demo_02_load_align.txt` 的 2.1 节是 v1 自动转换：`v1_row` 含 `question`、`contexts`、`answer`、`ground_truth`，转换后 `v2_row` 键为 `persona_name`、`reference`、`response`、`retrieved_contexts`、`user_input`，`dataset_keys` 同为 `["persona_name", "reference", "response", "retrieved_contexts", "user_input"]`。2.2 节映射方向：`column_map: {"reference": "真值", "response": "答案", "user_input": "问题"}`，反转后 `inverse_map: {"真值": "reference", "答案": "response", "问题": "user_input"}`，搬运后 `user_input_after: "冷藏车厢的温控范围是多少？"`、`response_after: "二到八摄氏度。"`。

2.3 节缺列校验：样本只给了 `user_input` 与 `response`，`missing_columns: ["reference"]`，`validate_error: "missing required columns: reference"`。2.4 节 JSONL 往返 `round_trip_equal: true`；空文件 `empty_len: 0`，读回为空数据集。

小实验（不改快照）：把 2.1 节 v1 行里额外塞一个已经存在的 `user_input` 键，观察旧列 `question` 不被覆盖；再对照 `mini_ragas/config.py` 中 `REQUIRED_COLS_V1` 四条映射，确认真实侧 `utils.py#L213-L218` 同一张表的方向。最后对照真实侧 `validation.py#L37-L63`，把 `validate_required_columns` 的子集判定与 `validate_supported_metrics` 的类型匹配规则各读一遍。

### 五、自测题与答案

1. 数据集支持哪两种文件序列化格式？有没有 `to_json` 方法？
答：提供 CSV 与 JSONL（`to_csv` / `to_jsonl` / `from_jsonl`）；没有 `to_json` / `from_json`，见 `src/ragas/dataset_schema.py#L272-L299`。

2. `remap_column_names` 的入参映射方向是什么？代码内部如何反转？
答：方向为 `{标准列: 用户列名}`，内部构造 `{用户列: 标准列}` 后搬运值，见 `src/ragas/validation.py#L14-L20` 与 `mini_ragas/schema.py#L298-L305`。

3. v1 旧列名到 v2 标准列的四条对照分别是什么？
答：question→user_input、contexts→retrieved_contexts、answer→response、ground_truth→reference，见 `src/ragas/utils.py#L213-L218` 与 `mini_ragas/config.py#L40-L45`。

4. `convert_v1_to_v2` 在 v2 标准列已存在时如何处理旧列？
答：不搬运、不弹出旧列，旧列名原样留在行内；仅当新列不存在时才搬运并 `pop(old)`，见 `mini_ragas/schema.py#L232-L234`。

5. 快照 demo_02 中缺列校验报错文案与空数据集长度分别是什么？
答：`validate_error: "missing required columns: reference"`，`empty_len: 0`，见 `outputs/expected/demo_02_load_align.txt` 2.3 与 2.4 节。

## 第 3 章 结果模型：分数、原因、成本与聚合

### 一、本章目标与前置

本章讲评测跑完之后结果侧的数据结构：单条样本在单个指标上的判定结果长什么样，数据集级结果对象携带哪些字段，聚合均值如何处理失败行与 NaN，token 用量与成本在什么条件下才被记录。前置是第 1 章样本模型与第 2 章数据集容器：结果对象里会回填被评测的数据集，逐指标分数与样本下标一一对应。本章不展开各指标的打分算法，只把结果模型的字段、聚合口径与成本记账边界讲清。

阅读本章需要先纠正一个常见误解：评测结果对象并不默认携带 token 用量或美元成本，不传 `token_usage_parser` 时成本槽位为空，直接取累计 token 会抛错；结果对象也没有独立的 `prompts`、`token_usage`、`experiment_name` 字段。另一条口径是失败行的处理：单条失败在 `raise_exceptions=False` 时记 NaN，聚合均值过滤 NaN，全部无效时返回 NaN 而不是 0。

再从结果装配链路看，指标逐样本产出 `MetricResult`，执行器按指标与样本下标把结果压成分数表，再回填数据集、binary 列、run_id 与成本槽位。报告层切片聚合、失败聚类、门禁对比都消费这一份 `EvaluationResult`，因此字段顺序、NaN 口径与成本边界一旦变动，下游所有分析口径都会跟着变。本章把这些不变量钉住，后续第 19 章批量评估与第 21 章结果分析在此基础上展开。

理解结果模型可以分三层：最内层是单条判定结果，保存分数、判定理由、执行轨迹与少量结构化元数据；中间层是单指标在整批样本上的分数序列，失败行记 NaN；最外层是数据集级结果对象，把多个指标的分数序列、原始数据集、成本与运行标识组织在一起。读源码时先认清单条结果的取值域，再看分数表的装配顺序，最后看聚合函数对 NaN 的处理与成本取数的前置条件；三层之间通过样本下标对齐，任何一层排序错乱都会导致分数与样本错配。

成本口径需要单独强调：token 用量不是结果对象的内置字段，而是评测配置在执行过程中经回调逐条记录下来的；配置了解析器才有成本槽位，解析器返回值逐条累加，模型名不同的两份用量不允许混算。未配置解析器时取累计 token 直接抛错，提示先在评测入口传入解析器；成本对象还支持按模型分别累计输入与输出 token，单价缺失时总成本同样抛错。报告层做成本归因时，必须先确认成本槽位非空，再按模型与指标切片，不能把空槽位当成零成本处理。

失败行的口径同样会影响结论：把失败记成 NaN 而不是零分，是为了把“没跑出来”与“得到零分”区分开；均值过滤 NaN 后，若整列全部无效，返回 NaN 而不是退化为零，避免把无结果误读成表现最差。二值型指标单独列入 binary 列，不参与连续指标的均值展示，报告分层时按类型分别统计；轨迹与理由字段保留下来，供失败样本回溯判定过程，而不是只留下一个裸分数。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| MetricResult | 单条样本 × 单个指标的判定结果：指标名、分数、理由、输出 token 与结构化元数据 | mini_ragas/result.py |
| EvaluationResult | 一次 `evaluate()` 的数据集级结果：逐指标分数表、回填数据集、binary 列、run_id 与成本 | mini_ragas/result.py |
| aggregate | 逐指标求均值，NaN 失败行被过滤；无有效样本返回 NaN | mini_ragas/result.py |
| per_sample | 按下标取一条样本在各指标上的得分字典 | mini_ragas/result.py |
| binary_columns | 输出类型为 binary 的指标名列表，供报告分层统计 | mini_ragas/result.py |
| TokenUsage | 单模型输入 / 输出 token 记录，相加要求两边同 model | mini_ragas/judge.py |
| NaN 过滤 | 聚合时剔除 NaN 与 None，空序列聚合返回 NaN 而非 0 | mini_ragas/utils.py |

### 三、真实源码逐段讲解

真实侧 `MetricResult` 同时承载数值结果与判定理由：行为像底层裸值，但保留 reason 等附加元数据；traces 只允许 input / output 两个键，键名非法会抛 ValueError。序列化时 `to_dict` 输出 `{"result": value, "reason": reason}`，并通过 `__json__` 兼容 Pydantic core schema 的裸值读法。

**`src/ragas/metrics/result.py · 第 11–39 行`（真实源码）**

```python
class MetricResult:
    """Class to hold the result of a metric evaluation.

    This class behaves like its underlying result value but still provides access
    to additional metadata like reasoning.

    Works with:
    - DiscreteMetrics (string results)
    - NumericMetrics (float/int results)
    - RankingMetrics (list results)
    """

    def __init__(
        self,
        value: t.Any,
        reason: t.Optional[str] = None,
        traces: t.Optional[t.Dict[str, t.Any]] = None,
    ):
        if traces is not None:
            invalid_keys = [
                key for key in traces.keys() if key not in {"input", "output"}
            ]
            if invalid_keys:
                raise ValueError(
                    f"Invalid keys in traces: {invalid_keys}. Allowed keys are 'input' and 'output'."
                )
        self._value = value
        self.reason = reason
        self.traces = traces
```

数据集级 `EvaluationResult` 的字段包括逐指标分数表、回填数据集、binary 输出类型列、成本回调、执行 traces 与 ragas traces、run_id；字段清单里没有独立的 prompts、token_usage、experiment_name 字段，token 用量经成本回调链路获取。`to_pandas` 把数据集表与分数表拼在一起输出，数据集为 None 时抛 ValueError。

**`src/ragas/dataset_schema.py · 第 411–434 行`（真实源码）**

```python
@dataclass
class EvaluationResult:
    """
    A class to store and process the results of the evaluation.

    Attributes
    ----------
    scores : Dataset
        The dataset containing the scores of the evaluation.
    dataset : Dataset, optional
        The original dataset used for the evaluation. Default is None.
    binary_columns : list of str, optional
        List of columns that are binary metrics. Default is an empty list.
    cost_cb : CostCallbackHandler, optional
        The callback handler for cost computation. Default is None.
    """

    scores: t.List[t.Dict[str, t.Any]]
    dataset: EvaluationDataset
    binary_columns: t.List[str] = field(default_factory=list)
    cost_cb: t.Optional[CostCallbackHandler] = None
    traces: t.List[t.Dict[str, t.Any]] = field(default_factory=list)
    ragas_traces: t.Dict[str, ChainRun] = field(default_factory=dict, repr=False)
    run_id: t.Optional[UUID] = None
```

成本取数有明确边界：`cost_cb` 为 None 时 `total_tokens()` 直接抛 ValueError，提示需要在 `evaluate()` 传入 `token_usage_parser`；`total_cost()` 在既无分模型成本又无单价表时同样抛错。这条边界意味着成本不是结果对象的内置属性，而是评测配置的一部分：配置了 parser 才有成本可算。

**`src/ragas/dataset_schema.py · 第 498–515 行`（真实源码）**

```python
    def total_tokens(self) -> t.Union[t.List[TokenUsage], TokenUsage]:
        """
        Compute the total tokens used in the evaluation.

        Returns
        -------
        list of TokenUsage or TokenUsage
            The total tokens used.

        Raises
        ------
        ValueError
            If the cost callback handler is not provided.
        """
        if self.cost_cb is None:
            raise ValueError(
                "The evaluate() run was not configured for computing cost. Please provide a token_usage_parser function to evaluate() to compute cost."
            )
```

mini 的 `MetricResult` 字段对齐教学口径：`name` 为 snake_case 指标名，`score` 失败行为 NaN，`reason` 为规则化说明文本，`tokens_out` 为该条判定记账输出 token，`metadata` 放 claim 命中、证据片段等结构化信息；`to_dict` 按固定键序列化。

**`mini_ragas/result.py · 第 29–54 行`（mini 内核）**

```python
class MetricResult:
    """单条样本在单个指标上的判定结果。

    Attributes:
        name: 指标名（snake_case，与 ``Metric.name`` 一致）。
        score: 分数；失败行为 ``float('nan')``。
        reason: 判定理由（mini 规则化说明文本）。
        tokens_out: 该条判定消耗的输出 token（记账口径，无 parser 时为 0）。
        metadata: 附加结构化信息（claim 命中、证据片段等）。
    """

    name: str
    score: float
    reason: str = ""
    tokens_out: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典（快照 / 报告用）。"""
        return {
            "name": self.name,
            "score": self.score,
            "reason": self.reason,
            "tokens_out": self.tokens_out,
            "metadata": self.metadata,
        }
```

mini 的 `EvaluationResult` 保留分数表、数据集、binary 列、run_id 与成本槽位；`aggregate` 逐指标调用均值函数，`per_sample(index)` 按下标对齐取数；`total_tokens()` 在成本槽位为空时抛 `RagasError`，提示语义与真实侧一致（两侧异常类型与文案不同：真实侧抛 `ValueError`、文案为 “The evaluate() run was not configured for computing cost. Please provide a token_usage_parser function to evaluate() to compute cost.”，mini 抛 `RagasError`、文案为 “token usage is not recorded: pass token_usage_parser to evaluate() before calling total_tokens()”）。run_id 缺省取 uuid 十六进制前 12 位，demo 可显式覆盖为固定值以便快照复现。

**`mini_ragas/result.py · 第 58–119 行`（mini 内核）**

```python
class EvaluationResult:
    """一次 ``evaluate()`` 的数据集级结果。

    Attributes:
        scores: ``{指标名: [每条得分, ...]}``，顺序与 ``dataset.samples`` 对齐。
        dataset: 被评测数据集（原样回填）。
        binary_columns: 输出类型为 binary 的指标名列表。
        run_id: 本次评测运行 id（确定性口径下用 uuid 16 进制；demo 可覆盖）。
        cost: 累计 token 用量；``token_usage_parser=None`` 时为 ``None``。
    """

    scores: Dict[str, List[float]]
    dataset: Optional[EvaluationDataset] = None
    binary_columns: List[str] = field(default_factory=list)
    run_id: str = ""
    cost: Optional[TokenUsage] = None
    metric_results: Optional[Dict[str, List[MetricResult]]] = None

    def __post_init__(self) -> None:
        if not self.run_id:
            self.run_id = uuid.uuid4().hex[:12]

    # -- 聚合 ----------------------------------------------------------------

    def aggregate(self) -> Dict[str, float]:
        """逐指标求均值（NaN 过滤；无有效样本返回 NaN）。

        Returns:
            ``{指标名: 均值}``。
        """
        return {name: mean(scores) for name, scores in self.scores.items()}

    def per_sample(self, index: int) -> Dict[str, float]:
        """取第 ``index`` 条样本在各指标上的得分。"""
        return {
            name: scores[index] for name, scores in self.scores.items()
        }

    # -- 成本 / token ---------------------------------------------------------

    def total_tokens(self) -> int:
        """累计 token 数；未提供 cost（无 token_usage_parser）时抛 ``RagasError``。

        真实侧 ``dataset_schema.py#L498-L519``：cost_cb 为 None 时
        ``total_tokens()`` 抛 ValueError，提示需传 ``token_usage_parser``。
        """
        if self.cost is None:
            raise RagasError(
                "token usage is not recorded: pass token_usage_parser to "
                "evaluate() before calling total_tokens()"
            )
        return self.cost.total_tokens

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典（报告 / 快照用）。"""
        return {
            "run_id": self.run_id,
            "scores": self.scores,
            "binary_columns": list(self.binary_columns),
            "aggregate": self.aggregate(),
            "cost": self.cost.to_dict() if self.cost is not None else None,
        }
```

装配层 `process` 把外层按指标、内层按样本顺序的结果列表压成分数字典；空结果列表跳过，不覆盖已有分数键。模块级 `aggregate` 是单指标序列均值，`filter_valid` 过滤 NaN 与 None，供报告层与手工构造结果时复用。

**`mini_ragas/result.py · 第 122–160 行`（mini 内核）**

```python
def process(
    metric_results: Sequence[Sequence[MetricResult]],
    dataset: Optional[EvaluationDataset] = None,
    binary_columns: Optional[Sequence[str]] = None,
    cost: Optional[TokenUsage] = None,
) -> EvaluationResult:
    """把逐指标的 ``MetricResult`` 列表装配为 ``EvaluationResult``。

    Args:
        metric_results: 外层按指标、内层按样本顺序的结果序列。
        dataset: 回填的评测数据集。
        binary_columns: binary 输出类型的指标名。
        cost: 累计 token 用量。

    Returns:
        装配好的 ``EvaluationResult``。
    """
    scores: Dict[str, List[float]] = {}
    for results in metric_results:
        if not results:
            continue
        name = results[0].name
        scores[name] = [r.score for r in results]
    return EvaluationResult(
        scores=scores,
        dataset=dataset,
        binary_columns=list(binary_columns or []),
        cost=cost,
    )


def aggregate(scores: Sequence[float]) -> float:
    """单指标序列均值（NaN 过滤；空序列返回 NaN）。"""
    return mean(scores)


def filter_valid(scores: Sequence[float]) -> List[float]:
    """过滤 NaN 与 None，返回有效分数列表。"""
    return [s for s in scores if s is not None and not is_nan(s)]
```

对照真实侧：真实成本由 `CostCallbackHandler` 逐条追加 TokenUsage，`TokenUsage.__add__` 要求两边同 model，不同 model 抛错；输出 token 单价缺省等于输入单价。mini 侧的成本是教学槽位——`token_usage_parser` 只决定成本槽位是否存在，parser 返回值不参与累加，累计 token 是教学构造的零 stub，明细由 demo 直接挂一条 TokenUsage 演示。聚合算法两侧同口径：均值过滤 NaN，无有效样本返回 NaN；binary 列单独列出，是为了报告层把二值指标与连续指标分开统计。

先把 `MetricResult` 的取值域讲透：真实侧它同时服务离散指标（字符串档位）、数值指标（浮点 / 整数）与排序指标（列表），行为像底层裸值，但保留 reason 与 traces 元数据；traces 只收 input / output 两键，用来回放判定时送入与取回的内容。序列化路径上 `to_dict` 输出 `{"result": value, "reason": reason}`，`__json__` 兼容 Pydantic core schema 对裸值的读法，下游报告可以直接取值而不必拆包装。

数据集级结果的字段分工需要对应到下游消费：`scores` 是 `{指标名: [每条得分]}` 的二维表，顺序与数据集样本下标一一对应；`dataset` 回填原始样本，供报告切片与 bad case 回看；`binary_columns` 记录输出类型为 binary 的指标名；`cost_cb` 承担成本回调；`traces` 与 `ragas_traces` 留执行与判定轨迹；`run_id` 标识本次运行。字段清单里确实没有 prompts、token_usage、experiment_name 这类独立槽位，prompt 模板挂在指标与合成器上，token 用量走成本回调，实验名由上层实验体系管理。

聚合口径上，单条失败在 `raise_exceptions=False` 时记 NaN，均值函数先过滤 NaN 与 None 再求平均；全部有效样本为空时返回 NaN，而不是退化为 0，避免把“没跑出来”误读成“零分”。`per_sample(index)` 按下标从各指标分数列表取同一行，返回该样本在各指标上的得分字典；`binary_columns` 不参与均值计算，只给报告分层。mini 的 `metric_results` 槽位保留逐指标 `MetricResult` 序列，便于后续按 reason 前缀聚类失败样本。

成本链路再补一条：真实侧 `CostCallbackHandler` 必须持有 token_usage_parser，在 `on_llm_end` 把响应解析成一条 TokenUsage 追加进回调；`TokenUsage` 相加先比对 model，不同 model 抛 ValueError，防止把两套模型用量混算；`total_cost` 在缺少分模型成本与单价表时同样抛错。mini 把这条链路压缩为一个成本槽位：parser 非 None 时槽位存在但明细为零 stub，demo 直接挂 TokenUsage(10, 5) 演示 total_tokens 为 15，不回填 parser 解析出的输入输出明细。

### 四、动手验证

运行命令：`python3 demos/run_all.py --check --only demo_03_result_model`；刷新快照用 `python3 demos/run_all.py --update --only demo_03_result_model`。

对照快照时按三层顺序看：先看单条结果的指标名、分数、理由与元数据是否齐全，再看逐指标分数序列与样本下标是否对齐，最后看聚合均值是否只过滤无效行、全无效时返回空值。成本口径要单独核对：未配置解析器时成本槽位为空，取累计 token 抛错；配置后累计 token 由教学构造的用量记录给出，不同模型名的两份用量不允许相加。二值型指标单列展示，不进入连续指标均值；轨迹与理由字段保留下来用于回溯失败样本，而不是只留下裸分数。手工构造含无效值的结果时，聚合只剔除该行，不把无效值记成零分。

再从报告消费角度补一条：结果对象里逐指标分数序列与回填数据集按样本下标一一对应，切片分析、失败聚类与门禁对比都以这份对齐关系为前提；一旦装配阶段排序错乱，分数就会与样本错配，结论不可信。成本对象按模型分别累计输入与输出 token，单价缺失时总成本抛错；报告归因前先确认成本槽位非空，不能把空槽位当成零成本。单条结果的轨迹与理由字段保留判定上下文，供回溯为什么某条样本得到某一档分数，裸分数之外的这些字段在失败排查时比分数本身更有价值。结果对象字段清单不包含提示词、独立用量与实验名槽位，提示词挂在指标与合成器上，用量走成本回调，实验名由上层实验体系管理，这一分工在读结果模型时不要错位。

快照 `outputs/expected/demo_03_result_model.txt` 的 3.1 节 `metric_result` 为 `{"metadata": {"supported_claims": ["温控范围为二到八摄氏度"]}, "name": "faithfulness", "reason": "1/2 claims supported by contexts", "score": 0.5, "tokens_out": 12}`。3.2 节实跑 4 条样本：`binary_columns: []`，`aggregate: {"answer_relevancy": 0.910667, "context_precision": 1.0, "context_recall": 1.0, "faithfulness": 0.625}`，`per_sample_2: {"answer_relevancy": 0.859722, "context_precision": 1.0, "context_recall": 1.0, "faithfulness": 0.5}`；`to_dict` 内分数表逐样本对齐，faithfulness 序列为 `[1.0, 1.0, 0.5, 0.0]`。

3.3 节手工构造含 NaN 的结果：`manual_aggregate: {"context_recall": 1.0, "faithfulness": 0.75}`，`filter_valid_faithfulness: [1.0, 0.5]`，全 NaN 序列 `all_nan_aggregate: {"x": null}`。3.4 节成本口径：无 parser 时 `cost_recorded_without_parser: false`，`total_tokens_error: "token usage is not recorded: pass token_usage_parser to evaluate() before calling total_tokens()"`；有 parser 时 `cost_recorded_with_parser: true`、`total_tokens: 15`、`cost_dict: {"input_tokens": 10, "model": "mini-scripted", "output_tokens": 5, "total_tokens": 15}`。

小实验（不改快照）：在 `mini_ragas/result.py` 查看 `aggregate` 对全 NaN 序列返回 NaN 的分支，再对照 3.3 节 `all_nan_aggregate` 的 `null`；把一条样本分数改成 NaN，观察聚合只过滤该行、不把分数记成 0。再对照真实侧 `dataset_schema.py#L462-L496` 的 `to_pandas`，理解分数表与数据集表按样本下标拼接的方式。

### 五、自测题与答案

1. 真实侧 `EvaluationResult` 有没有独立的 `token_usage` 或 `prompts` 字段？token 用量从哪里取？
答：没有独立字段；用量经成本回调链路获取，`cost_cb` 为 None 时 `total_tokens()` 抛 ValueError，见 `src/ragas/dataset_schema.py#L411-L434` 与 `L498-L515`。

2. `MetricResult.traces` 允许哪些键？
答：只允许 `input` / `output` 两个键，其余键名非法抛 ValueError，见 `src/ragas/metrics/result.py#L11-L39`。

3. 聚合均值如何处理 NaN 失败行？全无效时返回什么？
答：过滤 NaN 与 None 后求均值；无有效样本返回 NaN 而不是 0，见 `mini_ragas/result.py#L153-L160` 与 `mini_ragas/utils.py#L96-L100`。

4. mini 侧传入 `token_usage_parser` 后成本明细如何记账？
答：parser 只决定成本槽位是否存在，返回值不参与累加；累计 token 为教学零 stub，demo 直接挂一条 TokenUsage 演示，见 `mini_ragas/evaluate.py#L202-L204`。

5. 快照 demo_03 中 faithfulness 序列与聚合值分别是多少？
答：序列 `[1.0, 1.0, 0.5, 0.0]`，聚合 `faithfulness: 0.625`，见 `outputs/expected/demo_03_result_model.txt` 3.2 节。

## 第 4 章 Judge 配置：llm_factory、embedding、prompt 与偏差

### 一、本章目标与前置

本章讲评测链路里两个外部依赖如何装配：做判定的 LLM（judge）与做语义相似度的 embedding，以及提示词组织、token 用量记账与缓存默认口径。前置是第 3 章结果模型：judge 的输出经指标计算成 MetricResult，embedding 供相关性类指标算余弦相似度。本章不展开各指标的 prompt 模板，只讲工厂函数签名、默认模型、配置边界与判定稳定性相关的设计取舍。

阅读本章必须先记住真实侧默认值：缺省 LLM 是本机 `OpenAI()` client 加 `llm_factory("gpt-4o-mini", client=client)`，工厂本身不设默认 base_url；缺省 embedding provider 推断自 LLM，OpenAI provider 默认模型 `text-embedding-3-small`。`evaluate()` 默认 `raise_exceptions=False`、`show_progress=True`、`batch_size=None`、`token_usage_parser=None`；执行配置 `RunConfig` 默认 timeout=180、max_retries=10、max_wait=60、max_workers=16、seed=42。缓存默认关闭，只有把后端显式传给工厂才生效。

从工程角度看，judge 与 embedding 是评测 Harness 里仅有的两个外部模型依赖：指标算法本身是词面或规则组合，真正的判定语义来自 judge，语义相似度来自 embedding。配置这一层的关键取舍包括：工厂不替调用方决定端点与密钥，避免把代码绑死到某个网关；提示词通过混入类按指标挂载，便于离线保存与回放；缓存只在显式开启时复用历史响应，避免陈旧判定污染回归。本章把这些装配边界讲清，第 19 章批量评估再展开并发、重试与缓存键的执行层细节。

工厂装配的思路可以概括为三层：最外层是工厂函数，按提供者名称选择具体 LLM 或 embedding 实现，把客户端、模型名、适配器、缓存等透传参数交给底层实现；中间层是抽象基类，规定文本生成、异步生成、完成判定、文本嵌入等必需方法，自定义模型只要实现这套接口即可接入；最内层是具体提供者实现，负责把抽象方法对接到对应厂商的客户端。调用方在指标或合成器上注入实例，指标自身不构造客户端，因此换模型只改装配层，不改指标代码。

配置偏差需要在设计认识上明确：judge 模型本身的稳定性会直接传导到分数，同一指标换一个模型可能得到不同判定口径，提示词措辞、温度与角色设定也会影响判定结果；因此跨批次对比分数时要保持 judge 与提示词一致，回归基线也要固定模型版本。embedding 模型同理，不同模型的向量空间不可直接混用，相似度阈值与召回表现随模型变化。教程内离线案例用脚本队列与哈希向量做规则化近似，只演示装配链路、调用顺序与快照复现，不代表真实模型的语义质量；任何第三方对照框架的版本与基准表现，本教程未联网核验，只做定性提及。

缓存与记账口径也要纳入配置认知：缓存键由函数限定名、规范化参数与排序后的关键字段共同派生，回调类字段被排除在键之外，源码没有过期淘汰字段，命中即复用历史结果；磁盘后端在未安装依赖时抛导入错误，后端为空时工厂原样返回原函数，不加包装。用量记账在执行结束后汇总到成本回调，未配置解析器时成本槽位为空；重试、并发与超时属于执行配置，由运行配置统一控制，与模型客户端自身的超时设置分层生效。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| llm_factory | 按 provider / model / client / adapter / cache 装配 LLM 实例的工厂函数，默认 provider 为 openai | src/ragas/llms/base.py |
| embedding_factory | 按 provider / model / client / interface 装配 embedding 实例的工厂函数 | src/ragas/embeddings/base.py |
| PromptMixin | 反射收集类内 PydanticPrompt 实例、按 prompt.name 归并的提示词混入类 | src/ragas/prompt/mixin.py |
| TokenUsage | 记录单模型输入 / 输出 token，`__add__` 要求同 model，不同 model 抛错 | mini_ragas/judge.py |
| ScriptedJudge | mini 脚本化判定器：按 (role, key) 桶、key 桶、role 桶、位置列表逐级出队，耗尽抛 JudgeScriptExhausted | mini_ragas/judge.py |
| HashEmbedding | mini 确定性哈希嵌入器：token 哈希分桶到固定维度向量，不联网、不依赖向量模型 | mini_ragas/judge.py |
| DiskCacheBackend | 磁盘缓存后端，默认目录 `.cache`，懒加载 diskcache；不传后端时 `cacher` 原样返回函数 | src/ragas/cache.py |

### 三、真实源码逐段讲解

LLM 工厂签名给出装配边界：`provider` 默认 openai，`client` 需调用方传入，`adapter` 默认 auto，`cache` 可传缓存后端；工厂本身不填默认 base_url，端点与密钥来自调用方 client。除 openai 外，其他 provider 按适配器路由到对应 LLM 实现，kwargs 透传给底层客户端。

**`src/ragas/llms/base.py · 第 624–632 行`（真实源码）**

```python
def llm_factory(
    model: str,
    provider: str = "openai",
    client: t.Optional[t.Any] = None,
    adapter: str = "auto",
    cache: t.Optional[CacheInterface] = None,
    mode: t.Optional[instructor.Mode] = None,
    **kwargs: t.Any,
) -> InstructorBaseRagasLLM:
```

embedding 工厂同构：provider 默认 openai，model 缺省走 provider 默认；OpenAI provider 的 `PROVIDER_NAME` 为 openai，`DEFAULT_MODEL` 为 `text-embedding-3-small`，构造函数默认模型与之一致，源码没有写死向量维度，维度由模型返回。

**`src/ragas/embeddings/openai_provider.py · 第 17–24 行`（真实源码）**

```python
    PROVIDER_NAME = "openai"
    REQUIRES_CLIENT = True
    DEFAULT_MODEL = "text-embedding-3-small"

    def __init__(
        self,
        client: t.Any,
        model: str = "text-embedding-3-small",
```

提示词组织由 `PromptMixin` 承担：`_get_prompts` 用 `inspect.getmembers` 反射收集类内 PydanticPrompt 实例，`get_prompts` 按 prompt.name 归并；指标与合成器都通过这个混入类挂载自己的提示词模板。PydanticPrompt 的输入 / 输出模型与 instruction 在类属性上声明，输出签名由输出模型的 JSON Schema 生成，解析失败时可回环修格式，重试耗尽再抛解析异常。

**`src/ragas/prompt/mixin.py · 第 17–39 行`（真实源码）**

```python
class PromptMixin:
    """
    Mixin class for classes that have prompts.
    eg: [BaseSynthesizer][ragas.testset.synthesizers.base.BaseSynthesizer], [MetricWithLLM][ragas.metrics.base.MetricWithLLM]
    """

    name: str = ""

    def _get_prompts(self) -> t.Dict[str, PydanticPrompt]:
        prompts = {}
        for key, value in inspect.getmembers(self):
            if isinstance(value, PydanticPrompt):
                prompts.update({key: value})
        return prompts

    def get_prompts(self) -> t.Dict[str, PydanticPrompt]:
        """
        Returns a dictionary of prompts for the class.
        """
        prompts = {}
        for _, value in self._get_prompts().items():
            prompts.update({value.name: value})
        return prompts
```

token 用量记录结构在 `cost.py`：`TokenUsage` 含 input_tokens、output_tokens、model 三字段；相加要求两边同 model，不同 model 抛 ValueError。成本回调处理器必须持有 parser，在 `on_llm_end` 追加一条 TokenUsage，这也是第 3 章成本槽位为空时取不到用量的根源。

**`src/ragas/cost.py · 第 15–28 行`（真实源码）**

```python
class TokenUsage(BaseModel):
    input_tokens: int
    output_tokens: int
    model: str = ""

    def __add__(self, y: "TokenUsage") -> "TokenUsage":
        if self.model == y.model or (self.model is None and y.model is None):
            return TokenUsage(
                input_tokens=self.input_tokens + y.input_tokens,
                output_tokens=self.output_tokens + y.output_tokens,
                model=self.model,
            )
        else:
            raise ValueError("Cannot add TokenUsage objects with different models")
```

缓存口径上，`cacher` 装饰器工厂在后端为 None 时原样返回函数，即默认不加缓存；磁盘后端 `DiskCacheBackend` 的 `cache_dir` 默认相对路径 `.cache`，底层懒加载 diskcache，未安装依赖时抛 ImportError。缓存键由函数限定名加规范化 args / 排序后的 kwargs 做哈希生成，`callbacks` 键被排除在键之外；源码没有 TTL 与过期淘汰字段。

**`src/ragas/cache.py · 第 198–214 行`（真实源码）**

```python
def cacher(cache_backend: Optional[CacheInterface] = None):
    """Decorator that adds caching functionality to a function.

    This decorator can be applied to both synchronous and asynchronous functions to cache their results.
    If no cache backend is provided, the original function is returned unchanged.

    Args:
        cache_backend (Optional[CacheInterface]): The cache backend to use for storing results.
            If None, caching is disabled.

    Returns:
        Callable: A decorated function that implements caching behavior.
    """

    def decorator(func):
        if cache_backend is None:
            return func
```

mini 侧的 TokenUsage 与真实侧同口径：同 model 累加输入与输出 token，不同 model 抛 `ValidationError`，`total_tokens` 为输入加输出。

**`mini_ragas/judge.py · 第 20–44 行`（mini 内核）**

```python
class TokenUsage:
    """单模型 token 用量记录（对应真实侧 ``cost.py`` 的 ``TokenUsage``）。"""

    def __init__(self, input_tokens: int = 0, output_tokens: int = 0, model: str = "") -> None:
        self.input_tokens: int = int(input_tokens)
        self.output_tokens: int = int(output_tokens)
        self.model: str = model

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        """同模型相加；不同 model 抛 ``ValidationError``（真实侧 ValueError）。"""
        if self.model != other.model:
            raise ValidationError(
                f"cannot add token usage for different models: "
                f"{self.model!r} vs {other.model!r}"
            )
        return TokenUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.model,
        )

    @property
    def total_tokens(self) -> int:
        """输入 + 输出 token 总数。"""
        return self.input_tokens + self.output_tokens
```

mini 的 ScriptedJudge 取值优先级分四级：先查 `(role, key)` 二元桶，再查 key 角色桶，再查 role 桶，最后查位置列表；全部耗尽抛 `JudgeScriptExhausted`，不会静默返回空串。脚本可以是字典桶或位置列表，构造时把二元键与角色键分桶存放；`remaining` 方法统计剩余条数，供教学断言使用。

**`mini_ragas/judge.py · 第 62–120 行`（mini 内核）**

```python
class ScriptedJudge:
    """按脚本出队的确定性 judge（对应真实侧 ``BaseRagasLLM.generate_text``）。

    脚本可为 ``{(role, key): [resp...]}``、``{role: [resp...]}`` 或位置列表。
    取值优先级：``(role, key)`` 队列 → ``key`` 角色桶 → ``role`` 桶 → 位置队列；
    全部耗尽抛 ``JudgeScriptExhausted``。
    """

    def __init__(
        self,
        script: Optional[Dict[Any, List[str]] | List[str]] = None,
        default_role: str = "default",
    ) -> None:
        self.default_role = default_role
        self.role_buckets: Dict[str, List[str]] = {}
        self.pair_buckets: Dict[Tuple[str, str], List[str]] = {}
        self.order: List[str] = []
        self.call_count = 0
        if isinstance(script, list):
            self.order = list(script)
        elif isinstance(script, dict):
            for key, value in script.items():
                if isinstance(key, tuple) and len(key) == 2:
                    self.pair_buckets[(str(key[0]), str(key[1]))] = list(value)
                else:
                    self.role_buckets[str(key)] = list(value)
        elif script is not None:
            raise ValidationError("script must be a dict or a list of strings")

    @staticmethod
    def _next_from(bucket: Optional[List[str]]) -> Optional[str]:
        """从队列弹出一条；空或不存在返回 ``None``。"""
        return bucket.pop(0) if bucket else None

    def generate(
        self,
        role: Optional[str] = None,
        key: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> str:
        """按角色 / 键取一条脚本响应；耗尽抛 ``JudgeScriptExhausted``。"""
        role = role or self.default_role
        self.call_count += 1
        if key is not None:
            hit = self._next_from(self.pair_buckets.get((role, str(key))))
            if hit is not None:
                return hit
            hit = self._next_from(self.role_buckets.get(str(key)))
            if hit is not None:
                return hit
        hit = self._next_from(self.role_buckets.get(role))
        if hit is not None:
            return hit
        hit = self._next_from(self.order)
        if hit is not None:
            return hit
        raise JudgeScriptExhausted(
            f"judge script exhausted: role={role!r}, key={key!r}, prompt={prompt!r}"
        )
```

mini 的 HashEmbedding 把 token 哈希分桶到固定维度向量，向量未归一化，空文本返回全零向量；`cosine` 在零向量时返回 0.0，维度不一致抛 `ValidationError`。这套哈希向量只用于流程演示与回归快照，不代表真实 embedding 模型的向量分布；嵌入维度在 mini 配置里固定，真实侧维度由模型返回。

**`mini_ragas/judge.py · 第 137–181 行`（mini 内核）**

```python
class HashEmbedding:
    """确定性哈希嵌入器：token 哈希分桶到固定维度向量（对应真实侧 Embedding）。

    同一文本两次嵌入逐字节一致；不联网、不依赖向量模型。
    """

    def __init__(self, dim: int = config.DEFAULT_EMBEDDING_DIM) -> None:
        if dim <= 0:
            raise ValidationError("embedding dim must be positive")
        self.dim = dim

    def embed(self, text: str) -> List[float]:
        """嵌入为定长向量（未归一化）；空文本返回全零向量。"""
        vector = [0.0] * self.dim
        for token in tokenize(text):
            vector[int(stable_hash(token, length=8), 16) % self.dim] += 1.0
        return vector

    def embed_query(self, text: str) -> List[float]:
        """查询嵌入（与 ``embed`` 同口径）。"""
        return self.embed(text)

    def embed_documents(self, texts: Sequence[str]) -> List[List[float]]:
        """批量文档嵌入。"""
        return [self.embed(text) for text in texts]

    def aembed_query(self, text: str) -> List[float]:
        """异步别名（mini 不真起事件循环，返回同步结果）。"""
        return self.embed_query(text)

    def aembed_documents(self, texts: Sequence[str]) -> List[List[float]]:
        """异步别名（mini 不真起事件循环，返回同步结果）。"""
        return self.embed_documents(texts)


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """两向量余弦 ∈ [0,1]；零向量返回 0.0；维度不一致抛 ``ValidationError``。"""
    if len(a) != len(b):
        raise ValidationError(f"cosine dimension mismatch: {len(a)} vs {len(b)}")
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
```

对照真实侧：真实 judge 是 `BaseRagasLLM` 装配的 LLM 实例，真实 embedding 是 `BaseRagasEmbeddings` 装配的向量模型；自定义 LLM 需实现 generate_text / agenerate_text / is_finished，自定义 embedding 需实现 embed_text / aembed_text 等抽象方法。mini 用脚本队列替代网络模型，用哈希向量替代语义向量。配置偏差上需要提醒：judge 模型本身的稳定性会直接传导到分数，同一指标在不同 judge 上的判定口径可能不同；教程内所有 mini 分数是规则化近似，不代表真实 LLM 判定，第三方对照框架（如 DeepEval、TruLens、RAGChecker 等）本教程未联网核验，只做定性提及。

评测入口的一组默认参数也要随配置一起记牢：`evaluate()` 缺省 `raise_exceptions=False`、`show_progress=True`、`batch_size=None`、`token_usage_parser=None`、`column_map=None`、`allow_nest_asyncio=True`；执行配置 `RunConfig` 缺省 timeout=180 秒、max_retries=10、max_wait=60 秒、max_workers=16、seed=42。并发 worker 数来自 RunConfig 而不是执行器自身，重试是指数退避加随机抖动；这些执行层细节第 19 章展开，本章只标注配置入口。

工厂签名的透传参数需要逐条对应：LLM 工厂除 provider、model、client、adapter、cache、mode 外，kwargs 透传给底层客户端；embedding 工厂另有 interface、base_url 等参数，provider 缺省 openai，model 缺省走 provider 默认。真实侧 LLM 与 embedding 都可以在指标装配时由调用方注入，指标实例不自行构造模型客户端；缺省装配只在指标缺 llm 或缺 embeddings 时回退到 gpt-4o-mini 与 text-embedding-3-small。

提示词与解析一侧，`PydanticPrompt` 的 input_model、output_model、instruction、examples 为类属性，输出签名由输出模型的 JSON Schema 生成；解析器 `RagasOutputParser` 在抽取 JSON 失败时可回环用修格式提示词重试，重试耗尽抛解析异常。`PromptMixin` 反射收集的 prompt 按 name 归并，指标与合成器挂载模板后，离线保存与回放都以 prompt 名为键。

缓存口径再补两条：缓存键由函数限定名加规范化 args、排序后的 kwargs 做哈希生成，`callbacks` 被排除在键之外；源码没有 TTL 与过期淘汰字段，缓存命中即复用历史结果。磁盘后端懒加载 diskcache，未安装依赖时抛 ImportError；后端为 None 时 `cacher` 原样返回函数，不包装饰器。mini 侧缓存另有内存 dict 与可选 JSON 落盘实现，键由稳定哈希派生，同样无过期淘汰。

### 四、动手验证

运行命令：`python3 demos/run_all.py --check --only demo_04_judge_config`；刷新快照用 `python3 demos/run_all.py --update --only demo_04_judge_config`。

对照快照时先核对工厂装配的默认模型与嵌入模型口径，再看脚本判定队列的四级取数顺序，最后看哈希嵌入的确定性、自相似度与零向量、维度不一致报错。需要明确教学近似的边界：脚本队列替代网络模型，哈希向量替代语义向量，确定性顺序与规则分桶只用于回归复现，分数与相似度数值不代表真实模型判定。配置偏差上，跨批次对比分数必须固定判定模型与提示词，嵌入模型更换后相似度阈值需要重新标定；缓存键排除回调字段、没有过期淘汰，用量解析器只决定成本槽位是否存在，具体明细在教学案例中由演示记录直接挂载。

工厂签名透传参数分三类：提供者与模型名、客户端与适配器、缓存与运行模式，底层客户端端点与密钥由调用方传入，工厂不写死默认网关；抽象基类规定文本生成、异步生成、完成判定与嵌入等必需方法，自定义模型实现这套接口即可接入。指标实例不自行构造客户端，换模型只改装配层，指标代码保持不变；提示词经混入类按指标挂载，离线保存与回放都以提示词名为键，执行配置的超时、重试、并发与种子独立于模型客户端自身设置。

快照 `outputs/expected/demo_04_judge_config.txt` 的 4.1 节四级取数依次为：`pair_bucket: "pair-hit"`、`key_bucket: "key-hit"`、`role_bucket: "role-hit"`、`order_list: "list-hit"`。4.2 节脚本耗尽：`first_call: "only-one"`，第二次取数 `exhausted_error: "judge script exhausted: role='default', key=None, prompt=None"`。

4.3 节哈希嵌入：`dim: 64`、`deterministic: true`，同文本两次嵌入逐字节一致；`first_8_components: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]`（中文按单字分桶，前若干分量可能为零），`self_cosine: 1.0`，`zero_vector_all_zero: true`，`zero_cosine: 0.0`，维度不一致 `dim_mismatch_error: "cosine dimension mismatch: 64 vs 32"`。4.4 节用量相加：`same_model_add: {"input_tokens": 13, "model": "m", "output_tokens": 6, "total_tokens": 19}`，不同 model `different_model_error: "cannot add token usage for different models: 'model-a' vs 'model-b'"`。4.5 节默认脚本 judge 接入 evaluate，聚合与 prelude_01 同口径：`answer_relevancy: 0.910667`、`context_precision: 1.0`、`context_recall: 1.0`、`faithfulness: 0.625`。

小实验（不改快照）：在 `mini_ragas/judge.py` 对照四级桶的查询顺序，再构造一个二元桶与 role 桶同时命中的脚本，观察二元桶优先；把 `HashEmbedding` 维度改成 32，复现 4.3 节的维度不一致报错。最后对照真实侧 `llms/base.py` 与 `embeddings/base.py` 的工厂签名，记下 provider、client、cache 三个透传参数的位置。

### 五、自测题与答案

1. 真实侧缺省 LLM 是如何装配的？工厂是否设默认 base_url？
答：缺省为 `OpenAI()` client 加 `llm_factory("gpt-4o-mini", client=client)`；工厂不设默认 base_url，端点与密钥来自调用方 client，见 `src/ragas/evaluation.py#L176-L179` 与 `src/ragas/llms/base.py#L624-L632`。

2. 真实侧 OpenAI embedding provider 的默认模型是什么？源码是否写死向量维度？
答：默认 `text-embedding-3-small`；源码未硬编码维度，维度由模型返回，见 `src/ragas/embeddings/openai_provider.py#L17-L24`。

3. `cacher` 在后端为 None 时行为是什么？磁盘缓存默认目录是哪里？
答：原样返回函数、不加缓存；`DiskCacheBackend(cache_dir=".cache")` 默认当前目录 `.cache`，见 `src/ragas/cache.py#L198-L214` 与 `L70-L88`。

4. mini ScriptedJudge 的取数优先级与耗尽行为是什么？
答：`(role, key)` 二元桶 → key 桶 → role 桶 → 位置列表；全部耗尽抛 `JudgeScriptExhausted`，不静默返回空串，见 `mini_ragas/judge.py#L96-L120`。

5. 快照 demo_04 中自余弦、零向量余弦与维度不一致报错分别是什么？
答：`self_cosine: 1.0`、`zero_cosine: 0.0`，`dim_mismatch_error: "cosine dimension mismatch: 64 vs 32"`，见 `outputs/expected/demo_04_judge_config.txt` 4.3 节。

# 第二篇 合成测试集

第二篇沿着“语料如何变成一份可评测的测试集”这条链路展开：先把文档抽成一张节点加边的知识图谱，再用变换流水线为节点补齐摘要、关键词、实体、主题等属性，最后由单跳 / 多跳合成器按场景产出查询样本，并经过去重、可答性与人工复核进入评测集。本篇同样是双轨口径：真实侧只做 v0.4.4 源码锚点精读，合成样本与快照数值全部来自 mini_ragas 离线案例，mini 不调 LLM、不联网，候选由标题与属性规则拼接。

## 第 5 章 KnowledgeGraph：Node、Relationship 与文档层级

### 一、本章目标与前置

本章讲合成测试集的输入数据结构：知识图谱由哪些节点类型、节点属性、关系边组成，文档与实体在图谱里如何分层，图谱如何落盘复用。前置是第一篇的样本模型：合成器最终产出的是 SingleTurnSample，而样本所依据的实体、主题、上下文都先沉淀在这张图谱上。本章不展开变换抽取与合成器算法，只把图谱模型本身的字段、默认值、主键与 JSON 往返口径讲清。

阅读本章需要先建立一条层级观：文档节点代表原始语料片段，实体节点代表从文档里抽出的人、物、组织、设备，关系边把文档与实体、实体与实体连起来；真实侧节点类型枚举只有 UNKNOWN、DOCUMENT、CHUNK 三档，实体是挂在节点属性上的概念，mini 侧为教学便利额外补了 ENTITY 与 RELATION 两档。理解这条层级，才能读懂第 6 章变换为什么按节点类型补属性，第 7 章合成器为什么能按实体或主题挑选候选。

图谱模型还是合成链路与评测链路之间的复用边界：同一张图谱可以反复跑不同分布的合成器，也可以落盘成 JSON 在评测与回归之间复用。因此节点主键、关系方向、属性合并规则这些不变量一旦不稳定，跨批次合成的样本口径就会漂移。本章把这些不变量钉住，第 8 章生成流程在此基础上组织场景与候选。

节点与关系的字段语义可以分别对照阅读：节点一侧记录身份标识、类型、标题、摘要与一组开放属性，正文、实体、主题、关键词、标题、摘要、嵌入向量等都写在属性字典里；关系一侧记录类型、两端节点、方向标记与属性字典，相似度、重合分等派生量回填在属性里，不单独占字段。读源码时先分清节点身份字段与派生属性字段，再看节点主键在真实侧与教学侧的差异，最后看关系边如何通过端点引用节点；方向标记只决定遍历时是否双向纳入端点，不改变边本身的两端。

文档层级对应语料的组织方式：未切分的整篇文档先切分成片段，片段建成节点，片段内抽出的实体再建节点并回连到片段；预切分语料可以直接以片段为节点建图。真实侧节点身份由生成时确定的唯一标识担任，属性合并时键名先做小写化，重复键报错，避免同一属性出现大小写两个键；教学侧为了确定性复现，以标题作为主键，同标题节点合并已有属性、只补全新键，端点缺失时自动补未知节点。两套实现的差异只在身份与合并策略，节点类型、属性键集合与关系方向口径保持同构。

图谱落盘采用统一的 JSON 结构：节点表与边表分别序列化，模型对象经编码器转成可写字典，读回时按类型重建；关系端点在序列化时存节点标识，反向引用在装载时解析。节点摘要读法把标题与排序后的属性值组合成可读文本，供合成器组织查询时使用；嵌入向量槽位在教学侧保留，但向量来自规则分桶，只演示属性回填与读取链路。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| NodeType | 节点类型枚举：UNKNOWN 空串、DOCUMENT=document、CHUNK=chunk；mini 另补 ENTITY=entity、RELATION=relation | mini_ragas/graph.py |
| Node | 图谱节点：主键标题、类型、属性表、嵌入向量；真实侧主键为 UUID | mini_ragas/graph.py |
| Relationship | 图谱边：源节点、目标节点、属性表、相似度；默认单向，无默认 weight 字段 | mini_ragas/graph.py |
| KnowledgeGraph | 内存图谱容器：节点表加边表，提供取节点、邻居、建图、save/load 等方法 | mini_ragas/graph.py |
| summary | 节点摘要派生属性：标题拼接属性值，供合成器组织查询文本 | mini_ragas/graph.py |
| bidirectional | 关系是否双向的布尔字段，真实侧与 mini 侧默认均为 False | src/ragas/testset/graph.py |
| from_documents | 由文档字典列表建图：文档节点连实体节点的批量入口 | mini_ragas/graph.py |

### 三、真实源码逐段讲解

真实侧节点类型枚举定义在 `NodeType`：UNKNOWN 取值为空串，DOCUMENT 为 `document`，CHUNK 为 `chunk`；空串作为缺省类型，意味着未标注类型的节点不被当成文档或片段。

**`src/ragas/testset/graph.py · 第 23–32 行`（真实源码）**

```python
class NodeType(str, Enum):
    """
    Enumeration of node types in the knowledge graph.

    Currently supported node types are: UNKNOWN, DOCUMENT, CHUNK
    """

    UNKNOWN = ""
    DOCUMENT = "document"
    CHUNK = "chunk"
```

`Node` 是 Pydantic 模型：id 缺省用 uuid4，properties 为字典，type 缺省 UNKNOWN；`add_property` 把键名小写化，重复键抛 ValueError。节点属性是一张开放字典，摘要、关键词、实体、主题等都以键值形式挂在上面，图谱模型本身不限制属性键清单。

**`src/ragas/testset/graph.py · 第 35–52 行`（真实源码）**

```python
class Node(BaseModel):
    """
    Represents a node in the knowledge graph.

    Attributes
    ----------
    id : uuid.UUID
        Unique identifier for the node.
    properties : dict
        Dictionary of properties associated with the node.
    type : NodeType
        Type of the node.

    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    properties: dict = Field(default_factory=dict)
    type: NodeType = NodeType.UNKNOWN
```

`Relationship` 同样带 uuid4：type 为字符串，source 与 target 是 Node 对象，bidirectional 默认 False，properties 默认空字典。注意关系没有默认 weight 或相似度字段，相似度是后续关系构建器回填到属性表里的派生量。

**`src/ragas/testset/graph.py · 第 92–118 行`（真实源码）**

```python
class Relationship(BaseModel):
    """
    Represents a relationship between two nodes in a knowledge graph.

    Attributes
    ----------
    id : uuid.UUID, optional
        Unique identifier for the relationship. Defaults to a new UUID.
    type : str
        The type of the relationship.
    source : Node
        The source node of the relationship.
    target : Node
        The target node of the relationship.
    bidirectional : bool, optional
        Whether the relationship is bidirectional. Defaults to False.
    properties : dict, optional
        Dictionary of properties associated with the relationship. Defaults to an empty dict.

    """

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    type: str
    source: Node
    target: Node
    bidirectional: bool = False
    properties: dict = Field(default_factory=dict)
```

`KnowledgeGraph` 持有 nodes 与 relationships 两个列表；`add` 按类型分发到 `_add_node` 或 `_add_relationship`，其他类型抛 ValueError。save 用 UUIDEncoder 把节点与关系模型 dump 成 JSON，UTF-8 编码、缩进两格，保证跨平台读到的实体名不出现乱码。

**`src/ragas/testset/graph.py · 第 145–181 行`（真实源码）**

```python
@dataclass
class KnowledgeGraph:
    """
    Represents a knowledge graph containing nodes and relationships.

    Attributes
    ----------
    nodes : List[Node]
        List of nodes in the knowledge graph.
    relationships : List[Relationship]
        List of relationships in the knowledge graph.
    """

    nodes: t.List[Node] = field(default_factory=list)
    relationships: t.List[Relationship] = field(default_factory=list)

    def add(self, item: t.Union[Node, Relationship]):
        """
        Adds a node or relationship to the knowledge graph.

        Raises
        ------
        ValueError
            If the item type is not Node or Relationship.
        """
        if isinstance(item, Node):
            self._add_node(item)
        elif isinstance(item, Relationship):
            self._add_relationship(item)
        else:
            raise ValueError(f"Invalid item type: {type(item)}")

    def _add_node(self, node: Node):
        self.nodes.append(node)

    def _add_relationship(self, relationship: Relationship):
        self.relationships.append(relationship)
```

mini 侧的 `NodeType` 在三档之外补了 ENTITY 与 RELATION，便于把文档里抽出的实体直接建成节点；`Node` 以标题为主键，`summary` 是派生属性：标题在前，属性值按键排序后依次拼接，列表值再展开成词串。

**`mini_ragas/graph.py · 第 17–42 行`（mini 内核）**

```python
class NodeType(Enum):
    """节点类型枚举（对应真实侧 ``graph.py`` 的 NodeType）。"""

    UNKNOWN = ""
    DOCUMENT = "document"
    CHUNK = "chunk"
    ENTITY = "entity"
    RELATION = "relation"


@dataclass
class Node:
    """图谱节点：标题 + 类型 + 属性表 + 嵌入向量。"""

    title: str
    type: NodeType = NodeType.UNKNOWN
    properties: Dict[str, Any] = field(default_factory=dict)
    embedding: Optional[List[float]] = None

    @property
    def summary(self) -> str:
        """节点摘要：标题拼接属性值（真实侧 Node.summary 拼 title+properties）。"""
        parts = [self.title]
        for _, value in sorted(self.properties.items()):
            parts.append(" ".join(str(v) for v in value) if isinstance(value, list) else str(value))
        return " ".join(part for part in parts if part)
```

mini 的 `Relationship` 端点用标题字符串而不是 Node 对象引用，`similarity` 缺省 1.0，`bidirectional` 缺省 False；序列化时把双向标志与相似度一并写回字典。

**`mini_ragas/graph.py · 第 64–93 行`（mini 内核）**

```python
@dataclass
class Relationship:
    """图谱边：源节点 → 目标节点 + 属性 + 相似度。"""

    source: str
    target: str
    properties: Dict[str, Any] = field(default_factory=dict)
    similarity: float = 1.0
    bidirectional: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典。"""
        return {
            "source": self.source,
            "target": self.target,
            "properties": dict(self.properties),
            "similarity": self.similarity,
            "bidirectional": self.bidirectional,
        }

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "Relationship":
        """从字典还原关系。"""
        return cls(
            source=str(raw["source"]),
            target=str(raw["target"]),
            properties=dict(raw.get("properties", {})),
            similarity=float(raw.get("similarity", 1.0)),
            bidirectional=bool(raw.get("bidirectional", False)),
        )
```

mini 的图谱容器用 `_nodes` 字典加 `_relationships` 列表承载，对外通过 `nodes()` 与 `relationships()` 暴露有序列表，避免属性名与方法名互相遮蔽；`add_node` 对同标题节点合并属性，已存在节点只补全新属性键，`add_edge` 在端点缺失时自动补 UNKNOWN 节点。

**`mini_ragas/graph.py · 第 103–127 行`（mini 内核）**

```python
    def __init__(self) -> None:
        self._nodes: Dict[str, Node] = {}
        self._relationships: List[Relationship] = []

    def add_node(self, node: Node) -> Node:
        """加入节点；同标题合并属性（已存在节点补全新属性键）。"""
        existing = self._nodes.get(node.title)
        if existing is None:
            self._nodes[node.title] = node
            return node
        for key, value in node.properties.items():
            existing.properties.setdefault(key, value)
        if node.embedding is not None:
            existing.embedding = node.embedding
        return existing

    def add_edge(self, relationship: Relationship) -> Relationship:
        """加入关系；端点节点不存在时自动补 UNKNOWN 节点。"""
        if relationship.source not in self._nodes:
            self.add_node(Node(title=relationship.source))
        if relationship.target not in self._nodes:
            self.add_node(Node(title=relationship.target))
        self._relationships.append(relationship)
        return relationship

```

对照真实侧：真实 Node 主键是 UUID，节点身份由生成时确定；mini 以标题为主键，同标题合并，这是教学镜像为确定性复现做的取舍。真实图谱可挂嵌入向量，`EmbeddingExtractor` 把文档文本向量化后回填属性；mini 的嵌入向量槽位保留，但向量来自 `HashEmbedding` 的规则分桶。文档层级上，真实侧预切分语料可直接建 CHUNK 节点，未切分语料先由 splitter 出头条片段再建节点；mini 案例的 `from_documents` 直接为每篇文档建文档节点、为每个实体建实体节点并连边。

节点属性层面再补两条真实侧规则：`add_property` 写入时把键名小写化，重复键抛 ValueError，避免同一属性出现大小写两个键；`summary` 类派生读法把标题与属性值组合成可读文本，供合成器组织查询与 LLM 抽取上下文。节点类型枚举虽然只列 UNKNOWN、DOCUMENT、CHUNK，但实体与主题在真实侧更多以属性值形式挂在文档或片段节点上，并不单独占类型枚举档位。

关系模型的语义边界也要分清：`type` 是关系类型字符串，`source` 与 `target` 是 Node 对象引用，`bidirectional` 标记遍历方向，`properties` 是开放字典，相似度、Jaccard 值、重叠分等派生量都回填在这里，而不是独立字段。真实侧图谱还提供 `remove_node` 按 inplace 标志决定删节点及其两端关系还是返回 deepcopy 副本，`find_two_nodes_single_rel` 按关系条件返回三元组并按节点 id 归一化去重；这两个操作服务于图谱裁剪与候选检索，本章只标注其存在。

mini 图谱的访问口径与真实侧略有不同：`neighbors` 同时纳入单向边与双向边的端点，双向边分支在显式标记时重复纳入；`get_node` 按标题取节点，不存在返回 None；`nodes()` 按标题排序输出保证确定性，`relationships()` 返回边表快照。`from_documents` 读入文档字典的 `doc_id`（缺省退回 title）、`text`、`entities`、`themes`，文档节点挂这三组属性，实体节点连到文档节点；`save` / `load` 把节点表与边表写进 JSON，UUID 身份在 mini 侧由标题替代，读回后同标题仍合并。

### 四、动手验证

运行命令：`python3 demos/run_all.py --check --only demo_05_knowledge_graph`；刷新快照用 `python3 demos/run_all.py --update --only demo_05_knowledge_graph`。

对照快照时先看节点总数、关系边总数与节点类型分布，再看邻居查询是否同时纳入单向边与双向边端点，最后看节点摘要读法与属性字典是否按排序键拼接。真实侧节点身份由唯一标识担任，教学侧以标题为主键、同标题合并，端点缺失自动补未知节点；两套实现的差异只在身份与合并策略，节点类型、属性键集合与关系方向口径同构。关系边的方向标记只决定遍历是否双向纳入端点，不改变边的两端；相似度、重合分等派生量回填在属性字典内，不单独占字段。图谱 JSON 往返读回后按类型重建，节点标识与端点引用在装载时解析。

再看层级与复用边界：整篇文档先切成分片，分片建成节点，分片内抽出的实体再建节点并回连；预切分语料可直接以分片为节点建图。同一图谱可反复跑不同分布的合成器，也可落盘在评测与回归之间复用，因此主键、方向与合并规则一旦漂移，跨批次合成口径就会不一致。节点属性字典承载正文、实体、主题、关键词、标题、摘要与嵌入向量等派生量，关系属性字典承载相似度与重合分；节点摘要把标题与排序后的属性值组合成可读文本，供合成器组织查询时读取，教学侧嵌入槽位保留但向量来自规则分桶。节点类型枚举档位有限，实体与主题多以属性值形式挂在节点上，不单独占类型枚举；方向标记只影响遍历端点纳入，不改变边的两端，邻居查询同时纳入单向与双向端点。

快照 `outputs/expected/demo_05_knowledge_graph.txt` 的 5.1 节由 4 篇虚构文档建图：`n_nodes: 17`、`n_relationships: 17`，`node_type_counts: {"document": 4, "entity": 13}`，节点标题依次为 doc-a 到 doc-d 加 13 个实体节点。5.2 节取“冷藏车厢”节点：`node_type: "entity"`、`node_property_keys: []`，一跳邻居 `neighbors: ["doc-b", "doc-d"]`，`node_summary: "冷藏车厢"`。

5.3 节默认口径：`unknown_type_value: ""`、`unknown_type_is_empty: true`，`relationship_bidirectional_default: false`；手动追加 chunk-1 后 `after_add_node: 18`，`chunk_type: "chunk"`。5.4 节 save / load JSON 往返：`file_name: "kg.json"`、`len_equal: true`，读回标题集合与原图一致。

小实验（不改快照）：在 `mini_ragas/graph.py` 对照 `add_node` 的同标题合并逻辑，再向图谱加两个同标题、不同属性键的节点，观察第二份属性只补空缺；对照真实侧 `graph.py#L183-L204` 的 save / load，记下 UUID 序列化由 UUIDEncoder 处理。

### 五、自测题与答案

1. 真实侧 `NodeType.UNKNOWN` 的取值是什么？
答：空串 `""`，DOCUMENT 为 `document`，CHUNK 为 `chunk`，见 `src/ragas/testset/graph.py#L23-L32`。

2. 真实侧 `Relationship` 的 `bidirectional` 默认值是什么？是否带默认 weight 字段？
答：默认 False，properties 默认空字典；没有默认 weight 字段，相似度是构建器回填的派生量，见 `src/ragas/testset/graph.py#L113-L118`。

3. mini 侧节点主键是什么？同标题节点如何合并属性？
答：以标题为主键；已存在节点只用 `setdefault` 补全新属性键，不覆盖已有值，见 `mini_ragas/graph.py#L107-L117`。

4. `KnowledgeGraph.add` 对非法类型的处理是什么？
答：Node 走 `_add_node`、Relationship 走 `_add_relationship`，其他类型抛 ValueError，见 `src/ragas/testset/graph.py#L161-L181`。

5. 快照 demo_05 中节点数、关系数与类型分布分别是多少？
答：`n_nodes: 17`、`n_relationships: 17`，`node_type_counts: {"document": 4, "entity": 13}`，见 `outputs/expected/demo_05_knowledge_graph.txt` 5.1 节。

## 第 6 章 Transformations：切分、摘要、关键词与实体 enrich

### 一、本章目标与前置

本章讲图谱建好之后，变换流水线如何为节点补齐可用属性：切分器把文本拆成头条，抽取器产出摘要、标题、关键词、实体、主题，关系构建器在节点之间回填相似度，组合器把多个变换打包成一个节点。前置是第 5 章图谱模型：变换作用在 `KnowledgeGraph` 上，就地修改节点属性表与关系边。本章不展开 LLM 抽取提示词内容，只讲变换基类、流水线组合、默认属性键与相似度构建口径。

阅读本章要区分四类变换角色：Splitter 负责把长文本拆成片段，Extractor 负责从文本抽取属性写回节点，RelationshipBuilder 负责在节点之间建边或回填相似度，NodeFilter 负责按属性筛节点。真实侧这些角色都继承 `BaseGraphTransformation`，统一持有 `name` 与 `filter_nodes`；mini 侧把同一套角色压成规则化实现，全部在本地按句读与词面集合完成，不调 LLM。

流水线的工程取舍在于组合方式与执行并发：真实侧 `Parallel` 把多个变换或嵌套并行展开成协程序列，`apply_transforms` 递归就地应用，并发度取 `RunConfig.max_workers`，缺省 -1；mini 侧 `Parallel` 内串行执行，结果与顺序无关时等价，但口径确定、可快照复现。理解这套组合结构，才能看懂第 7 章合成器读到的属性为什么已经经过摘要、关键词、实体、主题多重 enrich。

变换体系的基类契约是理解流水线的入口：每个变换声明统一的变换方法，输入输出都是节点字典，具体抽取器、切分器或关系构建器各自实现；组合器只编排子变换，不自己产生属性，子变换对同一节点的写入顺序由流水线决定。递归入口先判断输入是字典还是序列：单字典走单变换，列表逐个递归，并行块交给执行器；执行器并发度从运行配置读取，缺省值表示采用系统可用并发。读完基类再看默认流水线如何按文档长度分箱，最后逐个核对抽取器写入的属性键，三条主线对应组合结构、规模分流与属性出口。

七个默认属性键是整个图谱 enrich 的统一出口：摘要、关键词、标题、头条、实体、主题、嵌入向量，下游合成器取实体、主题、关键词、标题、摘要都从这些键读取，键名不一致会导致下游抽到空列表。真实侧 LLM 抽取器把节点文本组织成提示词送入模型，输出按模型约束解析后写回对应键；嵌入抽取器调用嵌入接口把页面文本向量化回填属性；关系构建器不产生新节点，只在已有节点对之间补边，按实体集合重合度或文本覆盖率回填相似度，弱关系边可由阈值过滤。

教学侧把 LLM 抽取替换为规则：摘要取首句，标题取头条首句，关键词分词后保序去重，实体在已有集合之外按标题补充，主题由关键词归并，嵌入用规则分桶；并行块按确定性顺序逐个执行，相似度回填在属性字典内，边表通过容器公开方法读取，不直接耦合内部存储。这套近似保证流水线结构、属性键集合与执行顺序与真实侧同构，差异只在抽取内容的语义质量，案例数值只用于回归快照，不代表真实模型抽取结果。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| BaseGraphTransformation | 变换抽象基类：`name` 缺省兜底类名，`filter_nodes` 缺省恒真，`transform` 为抽象方法 | src/ragas/testset/transforms/base.py |
| Splitter | 切分器角色：把文档文本拆成头条片段序列，写回 headlines 属性 | src/ragas/testset/transforms/splitters/ |
| Extractor | 抽取器角色：LLM 或规则化产出属性值，写回节点属性表 | src/ragas/testset/transforms/extractors/ |
| RelationshipBuilder | 关系构建器：按节点属性算相似度，回填连边属性或建新边 | src/ragas/testset/transforms/relationship_builders/ |
| Parallel | 变换组合器：聚合多个变换，可嵌套，生成执行计划时展开为协程序列 | src/ragas/testset/transforms/engine.py |
| apply_transforms | 递归就地应用变换序列，返回同一图谱实例 | src/ragas/testset/transforms/engine.py |
| 属性键口径 | 抽取器默认键：summary / keyphrases / title / headlines / entities / themes / embedding，不是 keywords / topics | mini_ragas/transforms.py |

### 三、真实源码逐段讲解

变换基类之上先有一个恒真过滤器 `default_filter`，缺省不过滤任何节点；`_default_llm_factory` 用本机 `OpenAI()` client 装配 `llm_factory("gpt-4o-mini")`，作为 LLM 抽取器的缺省模型。

**`src/ragas/testset/transforms/base.py · 第 17–29 行`（真实源码）**

```python
def default_filter(node: Node) -> bool:
    return True


def _default_llm_factory() -> t.Union[BaseRagasLLM, "InstructorBaseRagasLLM"]:
    """Create a default LLM instance with OpenAI gpt-4o-mini.

    Returns InstructorBaseRagasLLM instance which satisfies BaseRagasLLM interface.
    """
    from openai import OpenAI

    client = OpenAI()
    return llm_factory("gpt-4o-mini", client=client)
```

`BaseGraphTransformation` 是 dataclass 抽象：`name` 为空时兜底为类名，`filter_nodes` 缺省引用恒真过滤器，`transform(kg)` 声明为抽象方法；抽取器、切分器、关系构建器、节点过滤器都在这个基类上叠加各自的角色接口。

**`src/ragas/testset/transforms/base.py · 第 32–46 行`（真实源码）**

```python
@dataclass
class BaseGraphTransformation(ABC):
    """
    Abstract base class for graph transformations on a KnowledgeGraph.
    """

    name: str = ""

    filter_nodes: t.Callable[[Node], bool] = field(
        default_factory=lambda: default_filter
    )

    def __post_init__(self):
        if not self.name:
            self.name = self.__class__.__name__
```

`Parallel` 持有变换列表，`generate_execution_plan` 遍历子变换收集协程，嵌套 Parallel 会被递归展开；这一层把“并行打包”的声明与真正的协程执行分开，执行器按计划调度。

**`src/ragas/testset/transforms/engine.py · 第 23–43 行`（真实源码）**

```python
class Parallel:
    """
    Collection of transformations to be applied in parallel.

    Examples
    --------
    >>> Parallel(HeadlinesExtractor(), SummaryExtractor())
    """

    def __init__(self, *transformations: t.Union[BaseGraphTransformation, "Parallel"]):
        self.transformations = list(transformations)

    def generate_execution_plan(self, kg: KnowledgeGraph) -> t.Sequence[t.Coroutine]:
        coroutines = []
        for transformation in self.transformations:
            coroutines.extend(transformation.generate_execution_plan(kg))
        class_names = [t.__class__.__name__ for t in self.transformations]
        logger.debug(
            f"Created {len(coroutines)} coroutines for transformations: {class_names}"
        )
        return coroutines
```

`apply_transforms` 递归就地应用：遇到序列就逐个递归，遇到单个变换或 Parallel 就交给执行器；`max_workers` 从 `run_config` 读取，缺省 -1。流水线默认按文档 token 长度分箱选择：短文档、中等文档、长文档三套流水线，长文档占比超过阈值时先走头条抽取与切分，再并行补主题、实体、摘要嵌入与相似度关系。

**`src/ragas/testset/transforms/engine.py · 第 54–77 行`（真实源码）**

```python
def apply_transforms(
    kg: KnowledgeGraph,
    transforms: Transforms,
    run_config: RunConfig = RunConfig(),
    callbacks: t.Optional[Callbacks] = None,
):
    """
    Recursively apply transformations to a knowledge graph in place.
    """
    # apply nest_asyncio to fix the event loop issue in jupyter
    apply_nest_asyncio()

    max_workers = getattr(run_config, "max_workers", -1)

    if isinstance(transforms, t.Sequence):
        for transform in transforms:
            apply_transforms(kg, transform, run_config, callbacks)
    elif isinstance(
        transforms,
        (
            BaseGraphTransformation,
            Parallel,
        ),
    ):
```

抽取器默认属性键需要逐条记牢：SummaryExtractor 写 `summary`，KeyphrasesExtractor 写 `keyphrases`，TitleExtractor 写 `title`，HeadlinesExtractor 写 `headlines`，NERExtractor 写 `entities`，ThemesExtractor 写 `themes`，EmbeddingExtractor 写 `embedding`；容易误写成 keywords / topics / abstract 的口径在真实侧并不存在。关系构建器一侧，Jaccard 默认按 `entities` 算集合相似度、阈值 0.5，Overlap 默认按 JARO_WINKLER 距离、阈值 0.01。

mini 侧 `Transform` 是基类，`Parallel` 把子变换列表存起，调用时按确定性顺序逐个执行；`HeadlineSplitter` 先按行拆、空行再退回按句读，`HeadlinesExtractor` 与 splitter 配合保留头条列表。

**`mini_ragas/transforms.py · 第 26–50 行`（mini 内核）**

```python
class Transform:
    """图谱变换基类：可调用对象，对整张图谱做属性 enrich。"""

    name: str = "transform"

    def __call__(self, kg: KnowledgeGraph) -> None:
        """应用变换（子类覆写）。"""
        raise NotImplementedError


class Parallel(Transform):
    """变换组合：把多个变换打包为一个节点（mini 内串行执行，口径确定性）。

    Args:
        transforms: 子变换序列。
    """

    name = "parallel"

    def __init__(self, transforms: Sequence[Transform]) -> None:
        self.transforms: List[Transform] = list(transforms)

    def __call__(self, kg: KnowledgeGraph) -> None:
        for transform in self.transforms:
            transform(kg)
```

抽取器在 mini 内全部规则化：`SummaryExtractor` 取首句作摘要，`TitleExtractor` 取头条首句作标题，`KeyphrasesExtractor` 分词后保序去重，`NERExtractor` 对无实体属性的节点按标题实体集合回填，已有 entities 不覆盖，`ThemesExtractor` 由关键词归并出主题列表。

**`mini_ragas/transforms.py · 第 88–145 行`（mini 内核）**

```python
class SummaryExtractor(Transform):
    """抽取摘要：首句作为 summary（真实侧由 LLM 生成摘要）。"""

    name = "summary_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            sentences = split_sentences(_node_text(node))
            node.properties["summary"] = sentences[0] if sentences else node.title


class TitleExtractor(Transform):
    """抽取标题：头条首句或首个关键词，写入 ``title`` 属性。"""

    name = "title_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            headlines = node.properties.get("headlines") or split_sentences(
                _node_text(node)
            )
            if headlines:
                node.properties["title"] = str(headlines[0])
            else:
                node.properties["title"] = node.title


class KeyphrasesExtractor(Transform):
    """抽取关键词短语：token 集合，写入 ``keyphrases`` 属性。"""

    name = "keyphrases_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            phrases = tokenize(_node_text(node))
            # 保序去重。
            seen: set[str] = set()
            ordered: List[str] = []
            for phrase in phrases:
                if phrase not in seen:
                    seen.add(phrase)
                    ordered.append(phrase)
            node.properties["keyphrases"] = ordered


class NERExtractor(Transform):
    """规则化实体抽取：实体 token 集合，写入 ``entities`` 属性。"""

    name = "ner_extractor"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for node in kg.nodes():
            existing = node.properties.get("entities")
            if existing:
                node.properties["entities"] = list(existing)
                continue
            node.properties["entities"] = sorted(entity_set(_node_text(node)))

```

关系相似度构建器一侧，`JaccardSimilarityBuilder` 按节点 token 集合算交集并集比回填 `similarity`，`OverlapScoreBuilder` 算文档 token 被实体节点覆盖的比例写进 `properties["overlap"]`；两个构建器都通过 `kg.relationships()` 取边表，不直接遍历内部列表。

**`mini_ragas/transforms.py · 第 163–199 行`（mini 内核）**

```python
class JaccardSimilarityBuilder(Transform):
    """节点两两 Jaccard 相似度，回填到连边 ``similarity`` 属性。"""

    name = "jaccard_similarity_builder"

    def __call__(self, kg: KnowledgeGraph) -> None:
        token_sets: Dict[str, set[str]] = {
            node.title: set(tokenize(_node_text(node))) for node in kg.nodes()
        }
        for rel in kg.relationships():
            left = token_sets.get(rel.source, set())
            right = token_sets.get(rel.target, set())
            union = left | right
            if not union:
                rel.similarity = 0.0
            else:
                rel.similarity = round(len(left & right) / len(union), 6)


class OverlapScoreBuilder(Transform):
    """文档节点与实体节点的 token 重合分，写入关系 ``properties["overlap"]``。"""

    name = "overlap_score_builder"

    def __call__(self, kg: KnowledgeGraph) -> None:
        for rel in kg.relationships():
            source = kg.get_node(rel.source)
            target = kg.get_node(rel.target)
            if source is None or target is None:
                continue
            source_tokens = set(tokenize(_node_text(source)))
            target_tokens = set(tokenize(_node_text(target)))
            if not source_tokens:
                overlap = 0.0
            else:
                overlap = len(source_tokens & target_tokens) / len(source_tokens)
            rel.properties["overlap"] = round(overlap, 6)
```

对照真实侧：真实 LLM 抽取器经 PromptMixin 挂载提示词，输出由 Pydantic 模型约束；embedding 抽取器把 `page_content` 向量化后回填 `embedding` 属性。mini 规则化近似的候选、关键词与实体都来自本地分词与停用词表，数值只用于演示流水线与回归，不代表真实 LLM 抽取结果。

变换体系的基类契约需要先立住：`BaseTransform` 声明 abstract 方法 `transform`，输入输出都是节点字典，由具体抽取器或切分器实现；`Parallel` 只做子变换编排，不自己产生属性，子变换之间对同一节点的写入顺序由流水线决定。`apply_transforms` 的递归入口先判类型，遇 dict 走单变换，遇 list 递归，遇 Parallel 并行执行；执行器缺省 worker 数取 RunConfig，缺省 -1 表示用系统可用并发。

流水线分箱逻辑对应语料规模差异：短文档只走轻量抽取，中等文档补标题与关键词，长文档先头条抽取与切分，再并行补主题、实体、摘要、嵌入与相似度关系。真实侧流水线由 `DefaultWorkflow` 装配，抽取器顺序与并行块在引擎层固定；切换文档类型时只换分箱路径，不改变节点属性键集合。7 个属性键是整个图谱 enrich 的统一出口，后续合成器取实体、主题、关键词、标题、摘要都从这些键读，键名不一致会导致下游抽到空列表。

抽取器实现层面，真实侧 LLM 抽取器把节点属性拼成 prompt 输入模型，输出按 Pydantic 模型解析后写回对应键；NER 抽取器识别实体名单，主题抽取器把关键词聚类成上位主题；EmbeddingExtractor 调 embedding 接口把页面文本向量化，向量回填节点 `embedding` 属性，供相似度检索复用。关系构建器不产生新节点，只在已有节点对之间补边：Jaccard 按实体集合重合度，Overlap 按实体对文档 token 的覆盖率，相似度阈值用于过滤弱关系边。

mini 侧对应实现把 LLM 抽取换成规则：摘要取首句，标题取头条首句，关键词分词保序去重，实体在已有实体集合之外按标题补，主题由关键词归并；嵌入用 HashEmbedding 规则分桶。`Parallel` 在 mini 内按确定性顺序逐个执行，不复用真实侧线程池；关系相似度回填在 `properties` 字典内，边表通过容器公开方法读取，避免直接耦合内部存储。这套近似保证流水线结构、属性键与执行顺序与真实侧同构，差异只在抽取内容的语义质量。

### 四、动手验证

运行命令：`python3 demos/run_all.py --check --only demo_06_transforms`；刷新快照用 `python3 demos/run_all.py --update --only demo_06_transforms`。

对照快照时先核对节点上七个属性键是否齐全，再看抽取出来的实体、主题、关键词与摘要是否来自本地规则，最后看关系构建器回填的相似度与重合分落在属性字典内。真实侧抽取由模型按提示词产出，教学侧换成首句摘要、头条标题、分词去重、实体补充与主题归并；并行块在教学案例中按确定性顺序逐个执行，不复用线程池。属性键是下游合成器的统一出口，键名写错会导致后续抽到空列表；关系构建器不产生新节点，只在已有节点对之间补边，弱关系边可由相似度阈值过滤，嵌入向量槽位保留但来自规则分桶。

默认流水线按文档长度分箱：短文档走轻量抽取，中等文档补标题与关键词，长文档先头条抽取与切分，再并行补主题、实体、摘要、嵌入与相似度关系；切换规模只换分箱路径，不改变七个属性键的出口集合。变换基类只规定统一方法签名，组合器编排子变换而不产生属性；递归入口对字典、序列与并行块分别处理，执行器并发度从运行配置读取，教学案例中按确定性顺序逐个执行以保证快照可复现。

快照 `outputs/expected/demo_06_transforms.txt` 的 6.1 节流水线 enrich 后，doc-b 节点 `property_keys: ["entities", "headlines", "keyphrases", "summary", "text", "themes", "title"]`；`summary` 为首句截断，`entities: ["星舟物流", "华南冷链专线", "冷藏车厢", "运营部", "陈思远"]`，`themes: ["冷链运输"]`，`keyphrases` 为单字分词保序去重结果。

6.2 节相似度回填：`rel_0: {"overlap": 0.090909, "similarity": 0.090909, "source": "doc-a", "target": "星舟物流"}`，`rel_1` 相似度与 overlap 均为 `0.136364`，`rel_2` 均为 `0.113636`。6.3 节 `Parallel([SummaryExtractor(), KeyphrasesExtractor()])` 打包后，doc-a `parallel_keys: ["entities", "keyphrases", "summary", "text", "themes"]`，串行执行结果与顺序无关时等价。

小实验（不改快照）：在 `mini_ragas/transforms.py` 对照七个抽取器各自写回的属性键，再把 `NERExtractor` 放到 `KeyphrasesExtractor` 之前，观察已有 entities 不被覆盖；对照真实侧 `llm_based.py#L172-L392`，确认六个文本抽取器的属性键与 mini 一致。

### 五、自测题与答案

1. 真实侧 LLM 抽取器的缺省模型是如何装配的？
答：`_default_llm_factory` 用本机 `OpenAI()` client 装配 `llm_factory("gpt-4o-mini")`，见 `src/ragas/testset/transforms/base.py#L17-L29`。

2. 抽取器默认写出的六个文本属性键分别是什么？
答：summary、keyphrases、title、headlines、entities、themes，另有 EmbeddingExtractor 写 embedding；不是 keywords / topics，见 `src/ragas/testset/transforms/extractors/llm_based.py#L172-L392`。

3. `Parallel.generate_execution_plan` 如何处理嵌套 Parallel？
答：递归遍历子变换收集协程，嵌套 Parallel 被展开成同一序列，见 `src/ragas/testset/transforms/engine.py#L23-L43`。

4. mini 的 `apply_transforms` 与真实侧在执行方式上有什么差异？
答：真实侧按 RunConfig 并发调度协程；mini 内 `Parallel` 串行执行，结果与顺序无关时等价，见 `mini_ragas/transforms.py#L45-L50` 与 `L202-L214`。

5. 快照 demo_06 中第一条关系的 similarity 与 overlap 是多少？
答：`rel_0` 两者均为 `0.090909`，source 为 doc-a、target 为星舟物流，见 `outputs/expected/demo_06_transforms.txt` 6.2 节。

## 第 7 章 Synthesizers：single-hop、multi-hop 与分布

### 一、本章目标与前置

本章讲查询合成器的抽象体系：长度、风格、场景三个枚举维度如何定义，基类持有哪些上下文，单跳具体、多跳抽象、多跳具体三类合成器各自从图谱什么属性挑候选，三个合成器的显式名称是什么。前置是第 6 章变换后的图谱：合成器读到的实体、主题、关键词属性已经 enrich 完毕。本章不展开第 8 章的批量生成与人角色分配，只把合成器基类契约与三类场景的候选口径讲清。

阅读本章先记两个枚举口径：`QueryLength` 为 long / medium / short；`QueryStyle` 真实侧有 Misspelled、Perfect grammar、Poor grammar、Web search like 四档，mini 侧压缩为 specific / abstract 两档。场景一侧，单跳合成器围绕单个节点的实体生成具体问题，多跳抽象合成器围绕主题跨节点聚合，多跳具体合成器串联同一节点的多个实体生成对比问题。真实侧 single_hop 目录下没有 abstract 合成器，默认分布里也不含单跳抽象。

合成器的设计取舍是“场景与模型解耦”：基类持有 llm、llm_context 与场景信息，具体合成器只负责从图谱挑候选并拼查询文本；查询风格、长度、角色由上层场景统一附加。这样新增一类场景只需要实现候选选择与文本拼接，不需要改动执行器与数据集装配。本章把这套契约钉住，第 8 章再讲候选如何按概率切分、按角色循环分配。

分层上先看清基类与场景模型：基类持有图谱、场景类型、角色数量、角色表与提示词配置，抽象的生成方法由子类实现；场景模型在基础节点、实体、主题、片段、角色之外，单跳场景增加查询词字段，多跳场景增加节点组合字段，标记一次查询跨几个节点组合。候选在送入模型前先从图谱属性抽取，角色循环由上层生成流程按人数轮转；读源码时先认基类持有的上下文，再看场景模型的字段增量，最后按三类合成器分别追踪候选选择路径。

候选选择分两条主线：单跳具体合成器从单个节点抽实体或标题作为查询词，目标上下文对应该节点及其关联片段；多跳具体合成器按实体重叠把节点聚成簇，取簇内多个节点组成对比型问题；多跳抽象合成器从主题与节点关系归纳抽象问题，不点名具体实体。真实侧每条候选由模型基于场景节点生成自然语言问题，风格、长度与角色一并写入样本元信息；合成器只产出查询与目标上下文，参考答案与回填在生成流程后续步骤补齐。

三个合成器名称是注册与报告分组的键，必须逐字对应：单跳具体、多跳抽象、多跳具体三个前缀与后缀组合，单跳分支没有抽象子类，默认分布也不补同名抽象合成器。名称在实例化时被子类覆写，基类兜底才用类名转换。教学侧三个场景值与真实侧一一对应，属性取值统一从节点列表字段读取，属性缺失或不是列表回空列表；目标上下文记录所依据的实体标题，供后续流程回填参考上下文，角色由生成流程循环分配。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| QueryLength | 查询长度枚举：LONG / MEDIUM / SHORT，取值 long / medium / short | src/ragas/testset/synthesizers/base.py |
| QueryStyle | 查询风格枚举：真实侧四档，mini 压缩为 specific / abstract 两档 | src/ragas/testset/synthesizers/base.py |
| BaseScenario | 场景基类：持节点列表、风格、长度、角色 | src/ragas/testset/synthesizers/base.py |
| BaseSynthesizer | 合成器抽象基类：name 缺省兜底类名，llm 缺省 gpt-4o-mini，llm_context 可附加上下文 | src/ragas/testset/synthesizers/base.py |
| SingleHopSpecific | 单跳具体合成器：围绕单个实体生成一条具体查询 | mini_ragas/synthesizers.py |
| MultiHopAbstract | 多跳抽象合成器：按主题跨节点聚合生成抽象查询 | mini_ragas/synthesizers.py |
| MultiHopSpecific | 多跳具体合成器：串联同一节点多个实体生成对比查询 | mini_ragas/synthesizers.py |

### 三、真实源码逐段讲解

长度枚举 `QueryLength` 三档取值 long / medium / short；风格枚举 `QueryStyle` 四档分别对应拼写错误、语法正确、语法较差、类似网页搜索的查询文本。

**`src/ragas/testset/synthesizers/base.py · 第 34–52 行`（真实源码）**

```python
class QueryLength(str, Enum):
    """
    Enumeration of query lengths. Available options are: LONG, MEDIUM, SHORT
    """

    LONG = "long"
    MEDIUM = "medium"
    SHORT = "short"


class QueryStyle(str, Enum):
    """
    Enumeration of query styles. Available options are: MISSPELLED, PERFECT_GRAMMAR, POOR_GRAMMAR, WEB_SEARCH_LIKE
    """

    MISSPELLED = "Misspelled queries"
    PERFECT_GRAMMAR = "Perfect grammar"
    POOR_GRAMMAR = "Poor grammar"
    WEB_SEARCH_LIKE = "Web search like queries"
```

`BaseScenario` 持有 nodes、style、length、persona 四个字段：节点列表是场景涉及的图谱节点，风格与长度约束查询文本形态，persona 是该场景绑定的角色。

**`src/ragas/testset/synthesizers/base.py · 第 55–74 行`（真实源码）**

```python
class BaseScenario(BaseModel):
    """
    Base class for representing a scenario for generating test samples.

    Attributes
    ----------
    nodes : List[Node]
        List of nodes involved in the scenario.
    style : QueryStyle
        The style of the query.
    length : QueryLength
        The length of the query.
    persona : Persona
        A persona associated with the scenario.
    """

    nodes: t.List[Node]
    style: QueryStyle
    length: QueryLength
    persona: Persona
```

`BaseSynthesizer` 是泛型抽象并混入 PromptMixin：`name` 为空时兜底类名，`llm` 缺省走 `_default_llm_factory` 装配的 gpt-4o-mini，`llm_context` 可附加全局上下文。合成器自身通过提示词混入类挂载查询生成模板。

**`src/ragas/testset/synthesizers/base.py · 第 80–94 行`（真实源码）**

```python
@dataclass
class BaseSynthesizer(ABC, t.Generic[Scenario], PromptMixin):
    """
    Base class for synthesizing scenarios and samples.
    """

    name: str = ""
    llm: t.Union[BaseRagasLLM, "InstructorBaseRagasLLM"] = field(
        default_factory=_default_llm_factory
    )
    llm_context: t.Optional[str] = None

    def __post_init__(self):
        if not self.name:
            self.name = self.__class__.__name__
```

三个具体合成器在子类显式覆写 `name`，不再走类名兜底：单跳具体为 `single_hop_specific_query_synthesizer`。

**`src/ragas/testset/synthesizers/single_hop/specific.py · 第 41–42 行`（真实源码）**

```python
class SingleHopSpecificQuerySynthesizer(SingleHopQuerySynthesizer):
    name: str = "single_hop_specific_query_synthesizer"
```

多跳具体为 `multi_hop_specific_query_synthesizer`，按实体重叠定义的节点簇挑候选。

**`src/ragas/testset/synthesizers/multi_hop/specific.py · 第 30–33 行`（真实源码）**

```python
class MultiHopSpecificQuerySynthesizer(MultiHopQuerySynthesizer):
    """Synthesize multi-hop queries based on a chunk cluster defined by entity overlap."""

    name: str = "multi_hop_specific_query_synthesizer"
```

多跳抽象为 `multi_hop_abstract_query_synthesizer`，从给定知识图谱按主题生成抽象多跳查询。

**`src/ragas/testset/synthesizers/multi_hop/abstract.py · 第 32–35 行`（真实源码）**

```python
class MultiHopAbstractQuerySynthesizer(MultiHopQuerySynthesizer):
    """Synthesize abstract multi-hop queries from given knowledge graph."""

    name: str = "multi_hop_abstract_query_synthesizer"
```

mini 侧枚举压缩为三个场景值：single_hop_specific、multi_hop_abstract、multi_hop_specific；`BaseSynthesizer` 缺省 name 由类名转 snake_case，`_property_values` 读取节点属性列表，缺失或非列表回空列表。

**`mini_ragas/synthesizers.py · 第 21–69 行`（mini 内核）**

```python
class QueryLength(Enum):
    """查询长度档位。"""

    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"


class QueryStyle(Enum):
    """查询风格：具体实体导向 / 抽象主题导向。"""

    SPECIFIC = "specific"
    ABSTRACT = "abstract"


class Scenario(Enum):
    """查询场景：单跳具体 / 多跳抽象 / 多跳具体。"""

    SINGLE_HOP_SPECIFIC = "single_hop_specific"
    MULTI_HOP_ABSTRACT = "multi_hop_abstract"
    MULTI_HOP_SPECIFIC = "multi_hop_specific"


class TestsetSize:
    """测试集规模档位（教学标签；真实侧 testset_size 为正整数必填）。"""

    SMALL = 10
    MEDIUM = 50
    LARGE = 100


class BaseSynthesizer:
    """合成器基类：name 缺省由类名转 snake_case，子类可显式覆写。"""

    name: str = ""
    property_name: str = "entities"

    def __post_init__(self) -> None:
        if not self.name:
            self.name = camel_to_snake(type(self).__name__)

    def synthesize(self, kg: KnowledgeGraph) -> List[Dict[str, Any]]:
        """由图谱生成查询候选（子类覆写）。"""
        raise NotImplementedError

    def _property_values(self, node: Node) -> List[str]:
        """读取节点属性列表值，缺失回空列表。"""
        value = node.properties.get(self.property_name)
        return [str(v) for v in value] if isinstance(value, list) else []
```

单跳具体合成器遍历节点，对每个实体（缺省用节点标题）拼“请说明 X 相关的信息”，风格标记 specific；多跳抽象合成器归并各节点主题，拼“围绕 X，各节点之间是如何关联的”，风格标记 abstract。

**`mini_ragas/synthesizers.py · 第 72–113 行`（mini 内核）**

```python
class SingleHopSpecificQuerySynthesizer(BaseSynthesizer):
    """单跳具体查询合成器：每个实体生成一条围绕单节点的具体问题。"""

    name = "single_hop_specific_query_synthesizer"
    property_name = "entities"

    def synthesize(self, kg: KnowledgeGraph) -> List[Dict[str, Any]]:
        candidates: List[Dict[str, Any]] = []
        for node in kg.nodes():
            for entity in self._property_values(node) or [node.title]:
                candidates.append({
                    "user_input": f"请说明 {entity} 相关的信息",
                    "style": QueryStyle.SPECIFIC.value,
                    "scenario": Scenario.SINGLE_HOP_SPECIFIC.value,
                    "target": entity,
                })
        return candidates


class MultiHopAbstractQuerySynthesizer(BaseSynthesizer):
    """多跳抽象查询合成器：按主题跨节点聚合，生成抽象问题。"""

    name = "multi_hop_abstract_query_synthesizer"
    property_name = "themes"

    @property
    def abstract_property_name(self) -> str:
        """抽象属性键（真实侧字段名 ``abstract_property_name``）。"""
        return self.property_name

    def synthesize(self, kg: KnowledgeGraph) -> List[Dict[str, Any]]:
        themes: List[str] = []
        for node in kg.nodes():
            for theme in self._property_values(node):
                if theme not in themes:
                    themes.append(theme)
        return [{
            "user_input": f"围绕 {theme}，各节点之间是如何关联的",
            "style": QueryStyle.ABSTRACT.value,
            "scenario": Scenario.MULTI_HOP_ABSTRACT.value,
            "target": theme,
        } for theme in themes]
```

多跳具体合成器只在实体数不少于两个时产出候选，取前两个实体拼“请对比 X 与 Y 的关联与区别”，targets 记录两个实体标题。

**`mini_ragas/synthesizers.py · 第 116–134 行`（mini 内核）**

```python
class MultiHopSpecificQuerySynthesizer(BaseSynthesizer):
    """多跳具体查询合成器：串联同一节点的多个实体，生成跨实体问题。"""

    name = "multi_hop_specific_query_synthesizer"
    property_name = "entities"

    def synthesize(self, kg: KnowledgeGraph) -> List[Dict[str, Any]]:
        candidates: List[Dict[str, Any]] = []
        for node in kg.nodes():
            entities = self._property_values(node)
            if len(entities) >= 2:
                left, right = entities[0], entities[1]
                candidates.append({
                    "user_input": f"请对比 {left} 与 {right} 的关联与区别",
                    "style": QueryStyle.SPECIFIC.value,
                    "scenario": Scenario.MULTI_HOP_SPECIFIC.value,
                    "targets": [left, right],
                })
        return candidates
```

对照真实侧：真实合成器把场景节点交给 LLM 生成查询文本，候选选择依赖图谱属性与节点簇；mini 用规则模板拼接，候选条数随语料实体与主题规模变化。三个 name 字符串必须逐字记牢，不能写成 CamelCase 类名，也不能互相混淆；单跳抽象合成器在真实侧不存在，默认分布里同样不出现。

先看合成器分层：`BaseQuerySynthesizer` 持有图谱、场景类型、num_personas、personas 与 prompt 配置，抽象方法 `generate` 由子类实现；场景模型 `SingleHopScenario` 在基础节点、实体、主题、片段、persona 之外增 `term`，`MultiHopScenario` 增 `combinations`，标记一次查询跨几个节点组合。场景对象在传给 LLM 前先从图谱属性抽取候选，persona 循环由上层生成流程按人数轮转。

候选选择逻辑分两条路径：单跳具体合成器从单个节点抽实体或标题作查询词，目标上下文是该节点及其关联片段；多跳具体合成器按实体重叠把节点聚成簇，取簇内多个节点组成对比型查询；多跳抽象合成器从主题与节点关系归纳抽象问题，查询不点名具体实体。真实侧每条候选由 LLM 基于场景节点生成自然语言问题，风格、长度与 persona 一并写入样本元信息；合成器只产出查询与目标上下文，参考答案与回填在生成流程后续步骤补齐。

三个 name 是合成器注册与报告分组的键：`single_hop_specific_query_synthesizer`、`multi_hop_abstract_query_synthesizer`、`multi_hop_specific_query_synthesizer`，前缀分别对应单跳与多跳，后缀区分 specific 与 abstract；single_hop 分支没有 abstract 子类，默认分布也不允许补一个同名抽象合成器。name 在实例化时被子类覆写，基类兜底用类名转 snake_case，但具体合成器都不走兜底。

mini 侧三个场景值对应真实侧三个合成器，`_property_values` 统一从节点属性列表取值，属性缺失或不是列表回空列表；单跳模板“请说明 X 相关的信息”，多跳抽象模板“围绕 X，各节点之间是如何关联的”，多跳具体模板“请对比 X 与 Y 的关联与区别”。targets 记录查询所依据的实体标题，供生成流程回填参考上下文；persona 由生成流程循环分配，合成器自身只读 personas 配置。

### 四、动手验证

运行命令：`python3 demos/run_all.py --check --only demo_07_synthesizers`；刷新快照用 `python3 demos/run_all.py --update --only demo_07_synthesizers`。

对照快照时先看三个合成器的候选条数与前两条查询文本，再看角色轮转顺序与查询长度、风格标记，最后核对三个合成器名称逐字一致。单跳抽象合成器在真实侧不存在，默认分布也不补同名抽象；候选选择沿单跳实体、多跳簇内对比、多跳主题抽象三条路径分别展开，目标上下文记录所依据的实体标题。属性取值统一从节点列表字段读取，缺失或非列表回空列表；教学模板拼接只演示场景划分与候选结构，自然语言问题质量由真实模型生成步骤承担，案例数值用于回归快照而不代表模型抽取效果。

场景模型的字段增量要分清：单跳场景在基础节点、实体、主题、片段与角色之外增加查询词，多跳场景增加节点组合字段，标记一次查询跨几个节点组合；候选在送入模型前先从图谱属性抽取，角色循环由上层流程按人数轮转。基类持有图谱、场景类型、角色数量、角色表与提示词配置，抽象生成方法由子类实现；新增一类场景只需补候选选择与文本拼接，不必改动执行器与数据集装配。名称在实例化时被子类覆写，基类兜底才用类名转换，三个名称逐字对应前缀与后缀，单跳分支不提供抽象子类。查询长度与风格是附加元信息，由上层流程统一写入样本，合成器只负责候选与查询文本本身；目标上下文记录所依据的实体标题，供后续流程回填参考上下文。

快照 `outputs/expected/demo_07_synthesizers.txt` 的 7.1 节候选条数：`single_hop_specific_query_synthesizer` 候选 76，前两条为“请说明 星舟物流 相关的信息”“请说明 南山分拨中心 相关的信息”；`multi_hop_abstract_query_synthesizer` 候选 4，前两条围绕“分拨与自动化”“冷链运输”；`multi_hop_specific_query_synthesizer` 候选 17，前两条为“请对比 星舟物流 与 南山分拨中心 的关联与区别”“请对比 星舟物流 与 华南冷链专线 的关联与区别”。

7.2 节 `testset_size: 6`，六条样本 `query_length: medium`、`query_style: specific`，persona 按 persona-1、persona-2、persona-3 循环：sample_0 星舟物流、sample_1 南山分拨中心、sample_2 自动分拣线、sample_3 星舟科技、sample_4 星舟物流、sample_5 华南冷链专线。7.3 节异常路径：`nonpositive_size_error: "testset_size must be positive"`，`unknown_scenario_error: "unknown scenario: no_such_scenario"`，缺参数 `missing_size_error: "generate_testset() missing 1 required positional argument: 'testset_size'"`。

小实验（不改快照）：在 `mini_ragas/synthesizers.py` 对照三个合成器的 `property_name` 与候选拼接模板，再把图谱实体删掉一半，观察单跳候选数随之下降；对照真实侧 `single_hop/base.py` 与 `multi_hop/base.py`，记下 SingleHopScenario 增 `term`、MultiHopScenario 增 `combinations` 的字段差异。

### 五、自测题与答案

1. 三个具体合成器的显式 `name` 分别是什么？
答：`single_hop_specific_query_synthesizer`、`multi_hop_abstract_query_synthesizer`、`multi_hop_specific_query_synthesizer`，见 `single_hop/specific.py#L41-L42`、`multi_hop/abstract.py#L32-L35`、`multi_hop/specific.py#L30-L33`。

2. 真实侧 single_hop 目录是否存在 abstract 合成器？
答：不存在；默认分布也不含单跳抽象，见 `src/ragas/testset/synthesizers/__init__.py#L30-L34`。

3. `BaseSynthesizer` 的 `name` 缺省规则是什么？
答：name 为空时兜底为类名；子类显式覆写后以覆写值为准，见 `src/ragas/testset/synthesizers/base.py#L88-L94`。

4. mini 多跳具体合成器产出候选的实体条件是什么？
答：节点实体数不少于 2 才产出，取前两个实体拼对比查询，见 `mini_ragas/synthesizers.py#L125-L133`。

5. 快照 demo_07 三类合成器候选条数分别是多少？
答：单跳具体 76、多跳抽象 4、多跳具体 17，见 `outputs/expected/demo_07_synthesizers.txt` 7.1 节。

## 第 8 章 生成流程：场景到样本、参考上下文与答案、保存复用

### 一、本章目标与前置

本章把第 5 到第 7 章串成一条完整生成流程：TestsetGenerator 持哪些上下文，`generate()` 的参数默认值与失败口径是什么，默认查询分布如何挑选合成器，候选条数如何按概率切分，角色如何分配，测试集如何序列化落盘并回填成可评测样本。前置是图谱、变换与三类合成器；本章不展开指标打分，只讲生成入口、分布切分、人角色循环与保存复用。

阅读本章必须先记住真实侧 `generate()` 的默认值口径：`testset_size` 是必填位置参，无默认值；`query_distribution` 缺省走默认分布；`num_personas=3`；`raise_exceptions=True`，这与 `evaluate()` 的 False 默认正好相反；`return_executor=False`。persona 列表为空时按图谱生成角色，已有角色则随机打乱；每条样本记录来源合成器名，供后续归因与切片。

流程视角上，生成链路是“图谱 → 场景候选 → 按概率切分 → 逐场景生成样本 → 装配 TestsetSample → 落盘复用”。合成样本默认只有查询、角色、风格、长度这类元信息，不带检索上下文、模型回答与参考真值；真正评测前必须回填 `retrieved_contexts`、`response`、`reference`，这也是第 9 章质量控制的前置。本章把这条链路的字段与边界讲清。

生成入口持有图谱、模型、嵌入、角色、场景类型与合成器配置，调用时接收样本条数、角色人数、分布权重、失败是否抛出等参数；样本条数必填无默认，角色人数缺省为三，合成阶段失败直接抛出而不静默跳过，评测阶段缺列或打分失败才降级为无效值。流程顺序为：先建图并完成变换抽取，再生成或轮转角色，按分布切分各场景条数，逐合成器跑候选，为候选补目标上下文与参考答案，组装测试集样本，回填元信息后落盘。理解这条顺序后，再看每个环节产出的字段落在样本哪一列，就能读懂从图谱到可评测样本的完整映射。

分布切分口径在真实侧由专用函数完成：按各场景权重与总条数做向上取整切分，最后一个场景吸收余数，保证各场景条数加总等于目标样本数；分布缺省走合成器默认集合。角色为空时基于图谱属性生成角色名，角色表可由调用方显式传入，生成后按种子打乱；合成器产出的候选先挂查询、目标实体、角色、风格、长度元信息，参考上下文由目标节点片段回填，参考答案再依据目标上下文生成，生成失败在抛出开关打开时直接报错。教学案例把模型步骤换成规则模板，候选不足时按候选下标循环填充，角色按下标取模轮转，分布权重只决定场景拼接顺序，不做概率切分。

测试集模型与评测数据集之间有一层包装：测试集样本内含评测样本与合成器名，解包后得到评测数据集，合成器名作为报告分组维度；整体支持列表导出、列表装配与 JSONL 往返，落盘字段与评测数据集对齐。落盘复用的价值在于合成结果可先做人工复核，复核通过后直接进入评测链路，不必重新跑生成；JSONL 往返剥除空字段，读回条数与写入一致。回填的三个字段在合成产物里先为空，由生成流程后续步骤补齐，案例落盘后再读回装配评测数据集，演示合成、保存、复用这条闭环。

从工程取舍上看，生成流程把“候选选择”“参考答案生成”“数据集装配”三段分开，合成器只负责前两段，装配与回填由入口统一处理；这样新增场景或替换参考答案生成模型时，不必改动样本模型与落盘格式。真实侧测试集类本身不带独立落盘方法，数据集序列化走评测数据集的 JSONL 与 CSV 入口，图谱与提示词模板另有各自的保存装载入口；教学侧保留同一套往返口径，便于离线案例复现快照。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| TestsetGenerator | 测试集生成器：持 llm、embedding_model、knowledge_graph、persona_list、llm_context | src/ragas/testset/synthesizers/generate.py |
| QueryDistribution | 合成器加权重列表：`List[Tuple[BaseSynthesizer, float]]` | src/ragas/testset/synthesizers/__init__.py |
| default_query_distribution | 缺省分布：单跳具体、多跳抽象、多跳具体三个合成器，按图谱可用性过滤 | src/ragas/testset/synthesizers/__init__.py |
| calculate_split_values | 按 `ceil(n*prob)` 算各场景条数，再累加成区间切片 | src/ragas/testset/synthesizers/utils.py |
| TestsetSample | 测试样本：`eval_sample` 加 `synthesizer_name` 两字段 | src/ragas/testset/synthesizers/testset_schema.py |
| Testset | 测试集容器：samples 列表、run_id、成本回调 | src/ragas/testset/synthesizers/testset_schema.py |
| 回填（backfill） | 合成样本补检索上下文、回答、参考真值后才成为可评测样本 | mini_ragas/schema.py |

### 三、真实源码逐段讲解

`TestsetGenerator` 字段包括 LLM、embedding 模型、知识图谱（缺省空图）、persona 列表与附加上下文；图谱为空时生成器在运行时按语料构建，persona 列表为空时按图谱规模生成角色。

**`src/ragas/testset/synthesizers/generate.py · 第 55–74 行`（真实源码）**

```python
class TestsetGenerator:
    """
    Generates an evaluation dataset based on given scenarios and parameters.

    Attributes
    ----------
    llm : BaseRagasLLM
        The language model to use for the generation process.
    knowledge_graph : KnowledgeGraph, default empty
        The knowledge graph to use for the generation process.
    llm_context : Optional[str], default None
        Additional context to provide to the LLM when generating responses.
        This context will be used to guide how the LLM generates queries and answers.
    """

    llm: BaseRagasLLM
    embedding_model: BaseRagasEmbeddings
    knowledge_graph: KnowledgeGraph = field(default_factory=KnowledgeGraph)
    persona_list: t.Optional[t.List[Persona]] = None
    llm_context: t.Optional[str] = None
```

`generate()` 签名把口径钉死：`testset_size` 必填，`query_distribution` 缺省 None，`num_personas=3`，可带 run_config、batch_size、callbacks、token_usage_parser、调试日志开关，`raise_exceptions=True`，`return_executor=False`；返回值是 Testset 或 Executor，由 return_executor 决定。

**`src/ragas/testset/synthesizers/generate.py · 第 414–426 行`（真实源码）**

```python
    def generate(
        self,
        testset_size: int,
        query_distribution: t.Optional[QueryDistribution] = None,
        num_personas: int = 3,
        run_config: t.Optional[RunConfig] = None,
        batch_size: t.Optional[int] = None,
        callbacks: t.Optional[Callbacks] = None,
        token_usage_parser: t.Optional[TokenUsageParser] = None,
        with_debugging_logs=False,
        raise_exceptions: bool = True,
        return_executor: bool = False,
    ) -> t.Union[Testset, Executor]:
```

默认分布先列出三个合成器，再按 `get_node_clusters(kg)` 是否可取到节点簇过滤；全部不可用抛 ValueError，记录合成器名用于样本归因。

**`src/ragas/testset/synthesizers/__init__.py · 第 30–52 行`（真实源码）**

```python
    default_queries = [
        SingleHopSpecificQuerySynthesizer(llm=llm, llm_context=llm_context),
        MultiHopAbstractQuerySynthesizer(llm=llm, llm_context=llm_context),
        MultiHopSpecificQuerySynthesizer(llm=llm, llm_context=llm_context),
    ]
    if kg is not None:
        available_queries = []
        for query in default_queries:
            try:
                if query.get_node_clusters(kg):
                    available_queries.append(query)
            except Exception as e:
                # Keep broad catch minimal for resilience; log and skip.
                logger.warning(
                    "Skipping %s due to unexpected error: %s",
                    getattr(query, "name", type(query).__name__),
                    e,
                )
                continue
        if not available_queries:
            raise ValueError(
                "No compatible query synthesizers for the provided KnowledgeGraph."
            )
```

条数切分由 `calculate_split_values` 完成：各场景用 `ceil(n*prob)` 取整，再累加成 `[0, …, total]` 区间切片；概率只决定各场景条数比例，具体查询文本仍由对应合成器生成。

**`src/ragas/testset/synthesizers/utils.py · 第 5–13 行`（真实源码）**

```python
def calculate_split_values(
    probs: t.List[float], n: int
) -> t.Tuple[t.List[int], t.List[int]]:
    # calculate the number of samples for each scenario
    splits = [math.ceil(n * prob) for prob in probs]
    # convert this to split values like [0, 30, 60, 80]
    split_values = [0] + splits + [sum(splits)]
    split_values = [sum(split_values[:i]) for i in range(1, len(split_values))]
    return (splits, split_values)
```

mini 侧 `generate_testset` 同样把 `testset_size` 设为必填，`num_personas=3`，`raise_exceptions=True`；候选按场景顺序拼接，不足时按 `index % len(candidates)` 循环填充，persona 按 `index % num_personas` 分配。

**`mini_ragas/synthesizers.py · 第 161–213 行`（mini 内核）**

```python
def generate_testset(
    kg: KnowledgeGraph,
    testset_size: int,
    distributions: Optional[Dict[str, float]] = None,
    num_personas: int = 3,
    query_length: QueryLength = QueryLength.MEDIUM,
    raise_exceptions: bool = True,
) -> Testset:
    """从知识图谱合成测试集（对应真实侧 ``testset.generate`` 入口）。

    Args:
        kg: 知识图谱。
        testset_size: 样本目标条数（必填，无默认值）。
        distributions: 场景分布 ``{场景名: 权重}``；缺省全部走单跳具体。
        num_personas: 角色数，默认 3。
        query_length: 查询长度档位，写入样本 ``query_length``。
        raise_exceptions: 图谱无可合成样本时是否上抛（默认 True）。
    """
    if testset_size is None:
        raise ValidationError("testset_size is required")
    if int(testset_size) <= 0:
        raise ValidationError("testset_size must be positive")
    if num_personas <= 0:
        raise ValidationError("num_personas must be positive")

    synthesizers = _default_synthesizers()
    scenario_order = list(Scenario)
    if distributions:
        unknown = set(distributions) - {s.value for s in Scenario}
        if unknown:
            raise SynthesizerError(f"unknown scenario: {sorted(unknown)[0]}")
        scenario_order = [Scenario(value) for value in distributions]

    candidates: List[Dict[str, Any]] = []
    for scenario in scenario_order:
        candidates.extend(synthesizers[scenario].synthesize(kg))

    if not candidates:
        if raise_exceptions:
            raise SynthesizerError("no synthesizable candidates in knowledge graph")
        return Testset(name="empty")

    personas = [f"persona-{index + 1}" for index in range(num_personas)]
    samples: List[SingleTurnSample] = []
    for index in range(int(testset_size)):
        candidate = candidates[index % len(candidates)]
        samples.append(SingleTurnSample(
            user_input=candidate["user_input"],
            persona_name=personas[index % num_personas],
            query_style=candidate["style"],
            query_length=query_length.value,
        ))
    return Testset(samples=samples, name=f"testset-{testset_size}")
```

序列化复用一侧，mini 数据集 `to_list` 剥除 None 字段，`from_jsonl` 逐行读回；测试集落成 JSONL 后可在评测链路直接装配，读回条数与写入一致。

**`mini_ragas/schema.py · 第 268–290 行`（mini 内核）**

```python
    def to_list(self) -> List[Dict[str, Any]]:
        """序列化为字典列表（剥除 None 字段）。"""
        return [sample.to_dict() for sample in self.samples]

    def to_jsonl(self, path: str) -> None:
        """逐行写 JSONL（真实侧 L288-L298 口径：``ensure_ascii=False``）。"""
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            for row in self.to_list():
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    @classmethod
    def from_jsonl(cls, path: str, name: Optional[str] = None) -> "EvaluationDataset":
        """从 JSONL 文件读回数据集；空文件返回空数据集。"""
        rows: List[Dict[str, Any]] = []
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
        return cls.from_list(rows, name=name)
```

对照真实侧：真实 `TestsetSample` 包一层 `eval_sample`（SingleTurn 或 MultiTurn）加 `synthesizer_name`；`to_evaluation_dataset` 解包成 EvaluationDataset，`to_list` 剥 None 并附合成器名；`from_list` 按 user_input 是否列表判定单多轮。mini 的 Testset 样本直接是 SingleTurnSample，`to_list` 输出查询、角色、风格、长度字段。需要强调：mini 的分布权重只决定场景顺序，不按概率切条数；真实侧 `calculate_split_values` 的 ceil 切分是正式口径，demo 候选数与循环填充是教学近似。

生成流程的总入口是 `TestsetGenerator`，它持有图谱、LLM、embedding、personas、场景类型与合成器配置，`generate()` 接收 `testset_size`、`num_personas`、distribution 权重、raise_exceptions 与 return_executor 等参数；`testset_size` 必填无默认，`num_personas=3`，`raise_exceptions=True`，与 `evaluate()` 的 `raise_exceptions=False` 恰好相反——合成阶段失败直接暴露，评测阶段缺列或打分失败才降级 NaN。流程顺序为：建图与 enrich 抽取、persona 生成、按分布切分场景条数、逐合成器跑候选、为候选补目标上下文与参考答案、组装 TestsetSample、回填元信息并落盘。

分布切分口径在真实侧由 `calculate_split_values` 完成：按各场景权重与总条数做 ceil 切分，最后一个场景吸收余数，保证各场景条数加总等于 testset_size；`distribution` 缺省走合成器默认集合。persona 为空时由 `generate_personas_from_kg` 基于图谱属性生成角色名，personas 可由调用方显式传入；生成后按种子打乱，种子来自 RunConfig 的 seed。合成器产出的候选先挂查询、targets、persona、style、length 元信息，参考上下文由目标节点片段回填，参考答案再由 LLM 依据目标上下文生成；生成失败在 raise_exceptions=True 下直接抛错，不静默跳过。

测试集模型与评测数据集之间有一层包装：`TestsetSample` 内含 `eval_sample` 与 `synthesizer_name`，`to_evaluation_dataset` 解包出 eval_sample 列表并保留合成器名作为报告分组维度；`Testset` 整体支持 `to_list`、`from_list`、`to_jsonl`、`from_jsonl`，落盘字段与评测数据集对齐。落盘复用的价值在于：合成结果可先做人工复核（第 9 章），复核通过后直接进评测链路，不必重新跑生成；JSONL 往返剥 None 字段，读回条数与写入一致。

mini 侧流程把 LLM 步骤换成规则模板：候选拼接、目标上下文取节点属性、参考答案取语料片段，`testset_size` 必填，候选不足时 `index % len(candidates)` 循环填充，persona `index % num_personas` 轮转；分布权重只决定场景拼接顺序，不做概率切分。回填的三个字段 `retrieved_contexts`、`response`、`reference` 在合成产物里先为空，由生成流程后续步骤补齐；demo 落盘后再读回装配评测数据集，演示“合成—保存—复用”这条闭环。

### 四、动手验证

运行命令：`python3 demos/run_all.py --check --only demo_08_generation_flow`；刷新快照用 `python3 demos/run_all.py --update --only demo_08_generation_flow`。

对照快照时先看建图后的节点与关系边总数，再看合成样本条数、角色轮转顺序与 JSONL 往返一致性，最后看回填三个字段后评测聚合的分数。合成阶段失败口径与评测阶段相反：样本条数必填、失败直接抛出，候选不足时按候选下标循环填充，角色按下标取模轮转；分布权重在教学案例中只决定场景拼接顺序，真实侧的向上取整切分与余数吸收是正式口径。测试集样本含评测样本与合成器名两层包装，解包后进入评测数据集；落盘剥除空字段，读回条数与写入一致，便于先复核再复用而不必重跑生成。

流程分段上，生成入口把候选选择、参考答案生成、数据集装配三段分开：合成器只负责前两段，装配与回填由入口统一处理，新增场景或替换参考答案生成模型时不必改动样本模型与落盘格式。角色为空时基于图谱属性生成角色名，传入角色表则按种子打乱；参考上下文由目标节点片段回填，参考答案再依据目标上下文生成，生成失败在抛出开关打开时直接报错。教学案例把模型步骤换成规则模板，目标上下文取节点属性、参考答案取语料片段，分布权重只决定场景拼接顺序，正式口径的向上取整切分与余数吸收在真实侧实现。合成阶段失败直接抛出，与评测阶段缺列降级无效值的口径相反；回填的参考上下文、回答与真值在合成产物里先为空，由后续步骤补齐，落盘后再读回装配评测数据集，形成合成、保存、复用闭环。

快照 `outputs/expected/demo_08_generation_flow.txt` 的 8.1 节建图与抽取变换后：`n_nodes: 17`、`n_relationships: 17`。8.2 节合成 5 条测试集并落 JSONL：`file_name: "testset.jsonl"`、`n_generated: 5`、`round_trip_equal: true`；`persona_cycle: ["persona-1", "persona-2", "persona-3", "persona-1", "persona-2"]`，第 4、5 条回到 persona-1、persona-2。

8.3 节回填 `backfilled_fields: ["retrieved_contexts", "response", "reference"]` 后评测两条，`n_eval_samples: 2`，row0 回答取语料前 20 字；聚合 `{"answer_relevancy": 0.202164, "context_precision": 1.0, "context_recall": 1.0, "faithfulness": 1.0}`。

小实验（不改快照）：在 `mini_ragas/synthesizers.py` 对照 `index % len(candidates)` 的循环填充与 persona 取模分配，再把 `testset_size` 调到大于候选数，观察重复采样；对照真实侧 `generate.py#L516-L524` 的 persona 生成与打乱分支，理解角色为空时 `generate_personas_from_kg` 的口径。

### 五、自测题与答案

1. 真实侧 `generate()` 的 `testset_size`、`num_personas`、`raise_exceptions` 默认口径分别是什么？
答：`testset_size` 必填无默认值，`num_personas=3`，`raise_exceptions=True`（与 evaluate 的 False 相反），见 `src/ragas/testset/synthesizers/generate.py#L414-L426`。

2. 默认查询分布包含哪三个合成器？不可用时如何处理？
答：SingleHopSpecific、MultiHopAbstract、MultiHopSpecific；按 `get_node_clusters` 可用性过滤，全部不可用抛 ValueError，见 `src/ragas/testset/synthesizers/__init__.py#L30-L52`。

3. `calculate_split_values` 如何计算各场景条数？
答：`ceil(n*prob)` 取整后累加成区间切片，见 `src/ragas/testset/synthesizers/utils.py#L5-L13`。

4. mini 合成样本默认带哪些字段？评测前还需回填什么？
答：默认带 user_input、persona_name、query_style、query_length；评测前需回填 retrieved_contexts、response、reference，见 `mini_ragas/synthesizers.py#L207-L212`。

5. 快照 demo_08 中 persona 循环与回填后聚合值分别是什么？
答：`persona_cycle: ["persona-1", "persona-2", "persona-3", "persona-1", "persona-2"]`，聚合 `answer_relevancy: 0.202164`、`context_precision: 1.0`、`context_recall: 1.0`、`faithfulness: 1.0`，见 `outputs/expected/demo_08_generation_flow.txt` 8.2 与 8.3 节。

## 第 9 章 质量控制：去重、可答性、人工复核与隐私授权

### 一、本章目标与前置

本章讲合成测试集进入评测前的最后一道工序：重复样本去除、可答性预检、人工复核队列与隐私脱敏，以及这些工序在真实侧的边界。前置是第 8 章生成流程：合成样本经过图谱候选与循环填充后，可能出现同实体重复采样、问题超出语料覆盖、夹带 PII 等情况，需要在评测集固化之前筛掉或转人工。本章不展开第 22 章 CI 门禁与第 23 章反馈闭环，只讲质控字段口径、阈值近似与“哪些是真实侧内置、哪些是教学补充”。

阅读本章必须先记住一条边界：真实 ragas v0.4.4 没有内置去重、可答性判定、人工复核队列与 PII 隐私模块，仓库提供的是图谱（graph.py）与变换（transforms.py）能力；复核、脱敏、门禁都要在评测链路外自建。mini demo_09 里的去重、可答性、复核队列、PII 检测脱敏整套流程是教学补充，字段口径与阈值用于演示流程，不代表真实仓库内置实现。

质控流程的工程价值在于把“合成噪声”挡在回归基线之外：重复样本会抬高部分指标的表观一致性，不可答样本会拉低相关性类分数且难以归因，PII 样本则涉及合规风险。人工复核队列用 pending / auto_pass 两档分流，不可答或重复的样本进 pending，其余自动通过；真实侧可在 `from_annotated` 链路里只收 `approval_status == "approved"` 的样本，把人工结论固化进测试集。

质控各环节对应一类问题：去重消除同题重复样本，避免评测分数被重复查询稀释；可答性筛出在语料里找不到支撑依据的问题，防止不可答题拉低忠实度等指标；人工复核队列把存疑样本挂起待标注，不自动通过；隐私脱敏在落盘或对外共享前抹除手机号、证件号等敏感串。四个环节都在数据集与样本层操作，不改动指标计算；读本章源码时先认清哪些是教学补充队列，再核对字段名、阈值与分流状态，避免把演示口径误当成框架内置能力。

去重与可答性口径在教学案例中明确可复现：去重以规范化后的查询文本为键，去空白、转小写，同键只保留第一条，重复键进入重复清单；可答性按查询与候选文档的 token 重合比判定，达到阈值判可答并记录最佳文档与重合比，未达到判不可答。复核分流把不可答、重复或低重合样本放入队列，队列字段记录原因、最佳文档、重合比与当前状态，供人工标注后回写审批结论；脱敏以正则模式识别手机号与身份证号，命中位置替换为占位符，教学虚构串不对应真实号码与证件。

边界声明需要贯穿本章：真实框架内置能力集中在图谱建模、变换抽取、合成器与指标评测，质控、脱敏、门禁与反馈都属于评测链路之外的工程环节；阈值门禁与反馈回写在教学侧属于补充组件，真实仓库没有内置这两类组件。审批结论在数据模型上已有落点，带标注状态的条目只保留通过项，其余待审、驳回状态被过滤；自建复核结论写回该字段后，再由对应入口过滤即可进入评测集。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 去重（dedup） | 按归一化后的 user_input 判定重复，重复键只保留首次出现 | demos/demo_09_quality_control.py |
| 可答性（answerability） | 查询 token 在某篇文档上的重合比达到阈值判为可答，mini 阈值 0.5 | mini_ragas/utils.py |
| 复核队列 | 不可答或重复样本置 pending，其余 auto_pass，供人工逐条复核 | demos/demo_09_quality_control.py |
| PII 脱敏 | 规则检测手机号 / 身份证样式串并替换为占位标签，教学虚构串 | demos/demo_09_quality_control.py |
| approval_status | 标注样本审批状态字段；`from_annotated` 仅收 approved 样本 | src/ragas/testset/synthesizers/testset_schema.py |
| from_annotated | 从标注 JSON 读回测试集，过滤未审批样本的类方法 | src/ragas/testset/synthesizers/testset_schema.py |
| TokenUsage / 成本边界 | 质控不涉及模型调用；阈值与重合比为规则化近似，不代表真实 LLM 判定 | mini_ragas/utils.py |

### 三、真实源码逐段讲解

真实侧测试样本结构是 `TestsetSample`：`eval_sample` 为 SingleTurn 或 MultiTurn，`synthesizer_name` 记录来源合成器；测试集容器 `Testset` 持有 samples、run_id 与成本回调。

**`src/ragas/testset/synthesizers/testset_schema.py · 第 20–33 行`（真实源码）**

```python
class TestsetSample(BaseSample):
    """
    Represents a sample in a test set.

    Attributes
    ----------
    eval_sample : Union[SingleTurnSample, MultiTurnSample]
        The evaluation sample, which can be either a single-turn or multi-turn sample.
    synthesizer_name : str
        The name of the synthesizer used to generate this sample.
    """

    eval_sample: t.Union[SingleTurnSample, MultiTurnSample]
    synthesizer_name: str
```

`Testset` 继承 `RagasDataset`，`run_id` 缺省 uuid4，`cost_cb` 缺省 None；成本口径与第 3 章一致，未配 parser 时取不到用量。

**`src/ragas/testset/synthesizers/testset_schema.py · 第 46–59 行`（真实源码）**

```python
@dataclass
class Testset(RagasDataset[TestsetSample]):
    """
    Represents a test set containing multiple test samples.

    Attributes
    ----------
    samples : List[TestsetSample]
        A list of TestsetSample objects representing the samples in the test set.
    """

    samples: t.List[TestsetSample]
    run_id: str = field(default_factory=lambda: str(uuid4()), repr=False, compare=False)
    cost_cb: t.Optional[CostCallbackHandler] = field(default=None, repr=False)
```

`to_evaluation_dataset` 解包成 EvaluationDataset；`to_list` 遍历样本，剥除 None 字段后附加 `synthesizer_name`；`from_list` 按 user_input 是否列表判定单多轮后回构 TestsetSample。

**`src/ragas/testset/synthesizers/testset_schema.py · 第 61–78 行`（真实源码）**

```python
    def to_evaluation_dataset(self) -> EvaluationDataset:
        """
        Converts the Testset to an EvaluationDataset.
        """
        return EvaluationDataset(
            samples=[sample.eval_sample for sample in self.samples]
        )

    def to_list(self) -> t.List[t.Dict]:
        """
        Converts the Testset to a list of dictionaries.
        """
        list_dict = []
        for sample in self.samples:
            sample_dict = sample.eval_sample.model_dump(exclude_none=True)
            sample_dict["synthesizer_name"] = sample.synthesizer_name
            list_dict.append(sample_dict)
        return list_dict
```

`from_annotated` 从标注文件读回样本，只保留 `approval_status == "approved"` 的条目，其余审批状态被过滤；这是真实侧把人工复核结论固化进测试集的正式入口。

**`src/ragas/testset/synthesizers/testset_schema.py · 第 137–151 行`（真实源码）**

```python
    @classmethod
    def from_annotated(cls, path: str) -> Testset:
        """
        Loads a testset from an annotated JSON file.
        """
        import json

        with open(path, "r") as f:
            annotated_testset = json.load(f)

        samples = []
        for sample in annotated_testset:
            if sample["approval_status"] == "approved":
                samples.append(TestsetSample(**sample))
        return cls(samples=samples)
```

mini 侧可答性判定复用分词与重合比工具：`tokenize` 英文词小写化、中文按单字切分并过滤停用词，`token_overlap_ratio` 算查询 token 被文档覆盖的比例，claim 为空返回 0。

**`mini_ragas/utils.py · 第 47–57 行`（mini 内核）**

```python
def tokenize(text: Optional[str]) -> list[str]:
    """粗分词：英文词小写化、中文按单字切分，过滤停用词与空串（保序）。"""
    if not text:
        return []
    tokens: list[str] = []
    for match in _WORD_RE.finditer(text.lower()):
        word = match.group(0)
        if word not in config.STOPWORDS:
            tokens.append(word)
    for char in _CJK_RE.findall(text):
        if char not in config.STOPWORDS:
```

**`mini_ragas/utils.py · 第 88–94 行`（mini 内核）**

```python
def token_overlap_ratio(claim_tokens: Sequence[str], context_tokens: Sequence[str]) -> float:
    """claim token 被 context 覆盖比例（命中数 / claim 数）；claim 为空返回 0。"""
    if not claim_tokens:
        return 0.0
    context_set = set(context_tokens)
    return sum(1 for tok in claim_tokens if tok in context_set) / len(claim_tokens)

```

缺列预检在数据集侧复用：`missing_columns` 汇总取不到的列，`validate` 缺列抛 `MissingColumnError`；质控队列产出的样本在进入评测前同样要过这一层。

**`mini_ragas/schema.py · 第 307–319 行`（mini 内核）**

```python
    def missing_columns(self, required: Sequence[str]) -> List[str]:
        """返回所有样本中取不到的必选列名并集。"""
        return [
            column
            for column in required
            if any(sample.get(column) is None for sample in self.samples)
        ]

    def validate(self, required_columns: Sequence[str]) -> None:
        """校验必选列齐全；缺列抛 ``MissingColumnError``（文案含列名）。"""
        missing = self.missing_columns(required_columns)
        if missing:
            raise MissingColumnError(missing)
```

对照真实侧：真实侧保存复用走 EvaluationDataset 的 `to_csv` / `to_jsonl`，图谱走 `KnowledgeGraph.save` / `load`，提示词模板可 `save_prompts` / `load_prompts`，文件名 `{name}_{language}.json`，语言缺省 english；`Testset` 类本身没有自带 save 落盘方法。需要再次明确：去重、可答性、复核队列、PII 脱敏在真实 v0.4.4 中均需链路外自建，mini 案例只演示字段与阈值口径；`gate.py` 门禁与 `feedback.py` 反馈回写同理是教学补充，真实仓库无内置阈值门禁。

质控链路在合成测试集上的位置是：合成产出候选之后、正式评测之前，先做样本清洗与准入。四个环节各自解决一类问题：去重消除同题重复样本，避免评测分数被重复查询稀释；可答性筛出在语料里找不到支撑依据的问题，防止不可答题拉低 faithfulness 等指标；人工复核队列把存疑样本挂起待标注，不自动通过；PII 脱敏在落盘或对外共享前抹除手机号、证件号等敏感串。四个环节都在数据集与样本层操作，不改动指标计算。

去重口径上，mini 以规范化后的查询文本为键：先去空白、转小写，同键只保留第一条；重复键进入重复清单，供复核查看。可答性口径是 token 重合比：把查询与候选文档分别分词，统计查询 token 被文档命中的比例，阈值缺省 0.5，达到判可答并记录最佳文档与重合比，未达到判不可答。复核分流把不可答、重复或低重合样本放入 pending 队列，通过的样本 auto_pass；队列字段记录原因、最佳文档、重合比与当前状态，供人工标注后回写审批结论。

PII 脱敏在 mini 内用正则模式识别手机号与身份证号，命中位置替换为 `<PII:phone>`、`<PII:id_card>` 占位符；原始串教学虚构，不对应真实号码与证件。真实工程里脱敏通常要在数据落盘前、跨团队共享前两道关口执行，模式表与占位口径按合规要求配置；本教程只演示字段与替换形态，不构成合规方案。

人工审批结论在真实侧的数据模型上已有落点：`from_annotated` 读取带标注状态的条目，只保留 `approval_status == "approved"` 的样本，其余 pending、rejected 状态被过滤；这意味着审批状态是数据集字段的一部分，链路外自建的复核结论可以写回该字段，再由该入口过滤。`gate.py` 阈值门禁与 `feedback.py` 反馈回写在 mini 内属于教学补充：门禁按分数阈值分流样本，反馈把 bad case 回写进复核队列，真实 v0.4.4 仓库没有内置这两类组件，第 19–24 章在评测结果层再展开。

最后回到边界声明：真实 ragas v0.4.4 内置能力集中在图谱建模、变换抽取、合成器与指标评测，质控、脱敏、门禁与反馈都属于评测链路之外的工程环节；mini 补这套队列是为了把“合成结果如何准入”讲成可运行的闭环，字段名、阈值与分流状态可作为自建口径的起点，但不能宣称是真实框架自带模块。

### 四、动手验证

运行命令：`python3 demos/run_all.py --check --only demo_09_quality_control`；刷新快照用 `python3 demos/run_all.py --update --only demo_09_quality_control`。

对照快照时先看去重前后条数与重复键清单，再看可答性判定的最佳文档、重合比与不可答条数，最后看复核分流队列与脱敏命中位置。教学案例的去重按规范化查询文本去键，可答性按 token 重合比阈值判定，队列字段记录原因、最佳文档、重合比与状态；敏感串为教学虚构，不对应真实号码与证件。必须记住边界：去重、可答性、复核队列与隐私脱敏在真实版本中都需链路外自建，真实仓库只提供图谱与变换能力；阈值门禁与反馈回写同样属于教学补充，审批结论通过标注状态字段回写后，再由对应入口只收通过项。

队列字段记录原因、最佳文档、重合比与当前状态，供人工标注后回写；脱敏以正则模式识别手机号与证件号，命中位置替换为占位符，模式表与替换口径按合规要求配置，教程只演示字段与形态。质控四环节都在数据集与样本层操作，不改动指标计算；重复样本稀释分数、不可答题拉低相关性、敏感串带来合规风险，正是这些工序被放在评测集固化之前的原因。

快照 `outputs/expected/demo_09_quality_control.txt` 第 1 节合成 6 条样本。第 2 节去重：本地补两条重复后 `before: 8`，`duplicate_keys: ["请说明 星舟物流 相关的信息", "请说明 自动分拣线 相关的信息"]`，`after_dedup: 5`。第 3 节可答性阈值 0.5：`row_0: {"answerable": true, "best_doc": "doc-d", "overlap": 0.545455}`，row_1 不可答、best_doc doc-a、0.461538，row_2 0.416667，row_3 0.363636，row_4 0.461538，`unanswerable_count: 4`。

第 4 节复核分流：不可答或重复进 pending，`pending: 5`、`auto_pass: 0`。第 5 节 PII：`pii_hit_count: 2`，命中手机号 `13812345678` 与身份证 `44030019900101123X`，脱敏后 `"请联系客户 <PII:phone>（证件 <PII:id_card>）核实配送合同"`；原始串为教学虚构，不对应真实号码与证件。

小实验（不改快照）：在 `mini_ragas/utils.py` 对照分词与重合比口径，再把可答性阈值从 0.5 调到 0.3，观察 pending 条数变化；对照真实侧 `testset_schema.py#L137-L151` 的 `from_annotated`，理解人工审批结论如何只保留 approved 样本。

### 五、自测题与答案

1. 真实 ragas v0.4.4 是否内置去重、可答性、复核队列与 PII 脱敏模块？
答：均未内置；真实侧只提供图谱与变换能力，复核、脱敏、门禁需在评测链路外自建，见 `src/ragas/testset/graph.py` 与 `transforms/`。

2. `from_annotated` 按什么条件过滤样本？
答：只保留 `approval_status == "approved"` 的条目，其余审批状态被过滤，见 `src/ragas/testset/synthesizers/testset_schema.py#L137-L151`。

3. mini 可答性判定的阈值与重合比口径是什么？
答：token 重合比 ≥0.5 判可答，`token_overlap_ratio` 命中数 / 查询 token 数，见 `mini_ragas/utils.py#L88-L94`。

4. `TestsetSample` 由哪两个字段构成？
答：`eval_sample`（SingleTurn 或 MultiTurn）加 `synthesizer_name`，见 `src/ragas/testset/synthesizers/testset_schema.py#L20-L33`。

5. 快照 demo_09 中去重前后条数、不可答条数与 PII 命中数分别是多少？
答：`before: 8`、`after_dedup: 5`，`unanswerable_count: 4`，`pii_hit_count: 2`，见 `outputs/expected/demo_09_quality_control.txt` 第 2、3、5 节。

# 第三篇 检索侧指标

本篇把视角切到检索层：评测对象不再是模型生成的回答，而是召回层交还给生成层的那几段上下文。RAGAS 在检索侧提供四个核心指标——Context Precision 看相关上下文有没有排在前面，Context Recall 看参考答案里的主张有没有被上下文覆盖，Context Entity Recall 看关键实体有没有被召回，Noise Sensitivity 看检索排位对噪声的敏感程度。第 10、11 章逐指标讲定义、标注链路与计算流程，第 12 章讲这些指标怎么接到真实的检索日志与分块、召回链路上，第 13 章集中盘点检索指标最容易踩的四类口径陷阱。阅读时贯穿一条主线：检索指标的分数由「相关性标注」和「集合覆盖」两步决定，标注口径不稳、分块粒度不合适或上下文重复，分数都会失真。

## 第 10 章 Context Precision 与 Context Recall：定义、标注与计算流程

### 一、本章目标与前置

本章目标是讲清 Context Precision 与 Context Recall 这两个最基础的检索侧指标：它们各自度量检索质量的哪个侧面，相关性标注沿什么链路产出，分数按什么公式聚合，在什么边界情况下记 NaN 而不是 0 分。读完后应能逐字段说出两个指标的必选列契约、judge 协议的角色与键位、precision@k 平均的计算步骤，以及需要 reference 与不需要 reference 两个变体之间的列差异。

前置知识是第一篇建立的样本与结果模型：单轮样本的 `user_input`、`retrieved_contexts`、`reference`、`reference_contexts` 四个字段已经就位，结果模型由 `score`、`reason`、`metadata` 三部分组成；第 4 章讲过 judge 由统一入口注入，真实侧是大模型判定，mini 侧是脚本化判定加规则兜底。需要先建立一个口径：Context Precision 度量「排位靠前程度」，不衡量上下文内容是否完整；Context Recall 度量「主张覆盖比例」，不衡量相关上下文排在第几位。二者回答的是检索质量的两个不同问题，不能互相替代。

从检索链路的位置看，这两个指标都挂在召回层之后、生成层之前：输入是排序后的上下文列表，输出是该次检索的质量分。Precision 偏诊断排序质量——相关片段有没有被排序模型顶到前面；Recall 偏诊断覆盖质量——参考答案里的关键主张能不能在召回集合里找到依据。一次检索可能排位很好但覆盖不全（Precision 高、Recall 低），也可能召回很全但噪声排在前面（Recall 高、Precision 低），单看任何一个指标都会漏掉这类问题。评测报告通常把两者并列展示，再结合第 11 章的实体召回与噪声敏感度一起判断检索短板。

本章还会区分两组容易混淆的变体：一组是需要 `reference` 答案的 WithReference 版本与不需要 `reference`、改用 `response` 的 WithoutReference 版本；另一组是依赖大模型分类的 LLM 版本与基于字符串相似度的 NonLLM 版本。后者使用的是 `reference_contexts`（参考语料块）而非 `reference`（参考答案），阈值默认 0.5，这一口径在 P2-11 中已登记。真实侧源码只读不装不跑，本章引用的行号锚点来自基线 v0.4.4（commit 8c63f10d）的只读源码；mini 分数是规则化近似的确定性输出，只用于演示流程与回归快照。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Context Precision（上下文精度） | 相关上下文在排位靠前位置的 precision@k 平均值，衡量相关片段有没有排到前面 | src/ragas/metrics/_context_precision.py；mini_ragas/metrics_retrieval.py |
| Context Recall（上下文召回） | reference 拆成 claim 后，被任一检索上下文支持的 claim 占比，衡量主张覆盖程度 | src/ragas/metrics/_context_recall.py；mini_ragas/metrics_retrieval.py |
| precision@k | 前 k 个排位中相关上下文占比；仅在相关排位 k 处取值，命中数除以 k | src/ragas/metrics/_context_precision.py |
| relevance flag（相关性标注） | 逐段上下文给出的相关 / 不相关判定，由 judge 产出，是 precision 与 recall 计算的输入 | src/ragas/metrics/_context_precision.py；mini_ragas/judge.py |
| reference_contexts | 参考语料块列表，NonLLM 检索指标用它与召回块做相似度比对，区别于 reference 答案 | src/ragas/metrics/_context_recall.py |
| ContextUtilization（无参考变体） | WithoutReference 薄封装，列契约为 user_input、response、retrieved_contexts，name 为 context_utilization | src/ragas/metrics/_context_precision.py |
| NonLLMContextRecall | 不依赖大模型的召回变体，列契约为 retrieved_contexts、reference_contexts，相似度阈值 0.5 | src/ragas/metrics/_context_recall.py |
| judge 兜底口径 | mini 脚本缺省时按 token 重合阈值 0.5 近似标注相关性；真实侧由大模型逐段分类 | mini_ragas/metrics_retrieval.py；mini_ragas/config.py |

### 三、真实源码逐段讲解

真实侧 WithReference 版本的类契约先在 `_context_precision.py` 定型：类名 `LLMContextPrecisionWithReference`，继承 `MetricWithLLM` 与 `SingleTurnMetric`，`name` 为 `llm_context_precision_with_reference`，必选列是 `user_input`、`retrieved_contexts`、`reference`，输出类型为 CONTINUOUS，相关性分类由 `ContextPrecisionPrompt` 完成，`max_retries` 为 1。

**`src/ragas/metrics/_context_precision.py · 第 82–108 行`（真实源码）**

```python
class LLMContextPrecisionWithReference(MetricWithLLM, SingleTurnMetric):
    """
    Average Precision is a metric that evaluates whether all of the
    relevant items selected by the model are ranked higher or not.

    Attributes
    ----------
    name : str
    evaluation_mode: EvaluationMode
    context_precision_prompt: Prompt
    """

    name: str = "llm_context_precision_with_reference"
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.SINGLE_TURN: {
                "user_input",
                "retrieved_contexts",
                "reference",
            }
        }
    )
    output_type = MetricOutputType.CONTINUOUS
    context_precision_prompt: PydanticPrompt = field(
        default_factory=ContextPrecisionPrompt
    )
    max_retries: int = 1
```

`_get_row_attributes` 把行字典解包成查询、上下文列表与参考答案三元组。需要注意列契约里必须带 `reference`：这一版本判定「这段上下文能否支撑答案」时要对照参考答案，缺少参考答案就无法完成分类。对应的 WithoutReference 子类只覆写了列契约与属性取值：必选列换成 `user_input`、`response`、`retrieved_contexts`，`_get_row_attributes` 把答案槽位替换为 `response`，用于手头没有人工标注参考答案、只有模型自身回答的场景；薄封装 `ContextPrecision` 把 name 收敛为 `context_precision`，`ContextUtilization` 继承 WithoutReference、name 为 `context_utilization`，模块末尾导出单例 `context_precision` 与 `context_utilization`。

需要按 P2-1 记牢变体归属：需要 `reference` 的是 WithReference 链路，不需要 `reference`、改用 `response` 的是 WithoutReference 链路，二者不能混用列字段。`ContextUtilization` 与 `ContextPrecision` 的 name 不同，注册到评测入口后结果表按指标名分列，不会互相覆盖；类名是 PascalCase、对外 name 是全小写下划线形式，读源码与结果字典时不要把两者混为一谈（P2-4）。生产接入时先确认测试集里有没有人工标注的参考答案：有则用 WithReference 版本，没有则评估「上下文是否被回答实际利用」时用 WithoutReference 版本，不要给后者硬喂 `reference` 字段。

精度聚合函数 `_calculate_average_precision` 是本章的计算核心。它接收逐条 `Verification` 判定，先把 verdict 转成 0/1 序列，逐位累计相关数 `cumsum`；命中位上把 `cumsum/(i+1)` 累加进分子，分母为 `cumsum + 1e-10`，最终分子除以分母得到平均精度；若结果为 NaN，记一条格式异常警告。

**`src/ragas/metrics/_context_precision.py · 第 113–132 行`（真实源码）**

```python
    def _calculate_average_precision(
        self, verifications: t.List[Verification]
    ) -> float:
        score = np.nan

        cumsum = 0
        numerator = 0.0
        for i, ver in enumerate(verifications):
            v = 1 if ver.verdict else 0
            cumsum += v
            if v:
                numerator += cumsum / (i + 1)

        denominator = cumsum + 1e-10
        score = numerator / denominator
        if np.isnan(score):
            logger.warning(
                "Invalid response format. Expected a list of dictionaries with keys 'verdict'"
            )
        return score
```

这一公式与标准信息检索的平均精度口径一致：每出现一个相关片段，就记录该排位上的精度，再对所有命中位取平均。排位越靠前的相关片段，其 precision@k 越高；无关片段排在前面会拉低后续命中位的精度。真实侧没有名为 `weighted_context_precision` 的独立函数，聚合逻辑就收在这个类方法里。两侧全不相关的收口要分开看：真实侧分子为 0、分母为 1e-10，平均精度得 0.0（0 除以极小 epsilon，不是 NaN）；mini 侧 `mean` 对空精度序列返回 NaN，对应 reason `"no relevant context"`。不要把 mini 的全不相关 NaN 当成真实侧口径。

`_ascore` 的判定组织方式值得拆开看：它逐段遍历 `retrieved_contexts`，每段上下文连同查询、答案交给 `ContextPrecisionPrompt` 取多条 `Verification` 判定，再经 `ensembler.from_discrete` 按 `verdict` 字段投票聚合成一条 verdict；所有上下文的 verdict 列表收齐后才交 `_calculate_average_precision`。也就是说，真实侧精度的输入是「逐段投票聚合后的布尔标注序列」，提示词契约里的 verdict 字段是聚合与打分的唯一依据；多次判定之间出现分歧时由集成器取多数口径，而不是取第一条。prompt 侧的分类对象是单段上下文能否支撑答案，标注粒度是段级，不要求模型逐句给出证据位置。

ContextRecall 的类契约在 `_context_recall.py`：`LLMContextRecall` 的 `name` 为 `context_recall`，必选列 `user_input`、`retrieved_contexts`、`reference`，输出 CONTINUOUS，分类提示词为 `ContextRecallClassificationPrompt`，`max_retries` 为 1。

**`src/ragas/metrics/_context_recall.py · 第 88–112 行`（真实源码）**

```python
class LLMContextRecall(MetricWithLLM, SingleTurnMetric):
    """
    Estimates context recall by estimating TP and FN using annotated answer and
    retrieved context.

    Attributes
    ----------
    name : str
    """

    name: str = "context_recall"
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.SINGLE_TURN: {
                "user_input",
                "retrieved_contexts",
                "reference",
            }
        }
    )
    output_type: t.Optional[MetricOutputType] = MetricOutputType.CONTINUOUS
    context_recall_prompt: PydanticPrompt = field(
        default_factory=ContextRecallClassificationPrompt
    )
    max_retries: int = 1
```

`_compute_score` 把每条分类的 `attributed` 布尔转成 0/1，命中句数除以句子总数；句子列表为空时记 NaN 并警告。`_ascore` 先把 `retrieved_contexts` 用换行拼接成一段上下文，连同查询与参考答案交给分类提示词，多次分类结果经 `ensembler.from_discrete` 按 `attributed` 字段聚合后再交 `_compute_score`。也就是说，真实侧 recall 的输入是「参考答案拆出的逐句主张」，判定每句主张能否由拼接后的上下文推出；句数为空与分类全失败都会落到 NaN。

同文件后部还存在非大模型版本 `NonLLMContextRecall`：列契约是 `retrieved_contexts` 与 `reference_contexts`，距离度量为 `NonLLMStringSimilarity`，`threshold` 默认 0.5；另有按标识集合比对的 `IDBasedContextRecall`。这两个版本不读 `reference` 答案，不能与 LLM 版本混用列字段（P2-11）。

精度侧同样存在 NonLLM 版本：`NonLLMContextPrecisionWithReference` 列契约为 `retrieved_contexts`、`reference_contexts`，距离度量与阈值口径同 NonLLM 召回，`threshold` 也是 0.5。这类版本不做段级语义分类，只做召回块与参考语料块的字符串相似度比对，适合无法接入大模型判定、只能用语料块做参照的离线评测；但它的相关性口径是字符串相似，不等价于「上下文支撑答案」，结论只在对应语料形态下成立。检索侧指标在选型时先要确认：手上有没有参考答案、有没有参考语料块、能不能接入判定模型，三个条件决定走 LLM 版本还是 NonLLM 版本。

mini 侧把标注与计算压成一个辅助函数加两个指标类。`_relevance_flags` 先收集参考上下文的词表：judge 存在时按 `(role, key=str(上下文下标))` 调 `generate` 取脚本响应，命中 `relevant/true/1/yes` 记相关，命中 `irrelevant/false/0/no` 记不相关；脚本未覆盖的位退回 token 重合兜底，上下文词项被参考词表覆盖比例达到阈值 0.5 才记相关；既无 judge 又无参考词表时，以上下文能否分出词项作为兜底。

**`mini_ragas/metrics_retrieval.py · 第 29–55 行`（mini 内核）**

```python
def _relevance_flags(
    contexts: Sequence[str],
    reference_contexts: Optional[Sequence[str]],
    judge: Optional[ScriptedJudge],
    role: str,
    threshold: float,
) -> List[bool]:
    """标注每条上下文是否相关：judge 脚本优先，否则 token 重合近似。"""
    reference_tokens: set[str] = set()
    if reference_contexts:
        for ref in reference_contexts:
            reference_tokens.update(tokenize(ref))
    flags: List[bool] = []
    for index, context in enumerate(contexts):
        if judge is not None:
            verdict = judge.generate(role=role, key=str(index), prompt=context).strip().lower()
            if verdict in {"relevant", "true", "1", "yes"}:
                flags.append(True)
                continue
            if verdict in {"irrelevant", "false", "0", "no"}:
                flags.append(False)
                continue
        if reference_tokens:
            flags.append(token_overlap_ratio(tokenize(context), list(reference_tokens)) >= threshold)
        else:
            flags.append(bool(tokenize(context)))
    return flags
```

`ContextPrecision` 复用这组标注生成 flags，再沿排位扫描：每遇到相关位就累计命中数，把 `命中数/排位` 加入精度序列，序列均值作为分数。均值为 NaN（即没有任何相关上下文）时返回 `reason="no relevant context"` 的 NaN 结果；正常分支 reason 为 `average precision@k over relevant ranks`，flags 进 metadata。

**`mini_ragas/metrics_retrieval.py · 第 58–86 行`（mini 内核）**

```python
class ContextPrecision(SingleTurnMetric):
    """上下文精度：相关上下文排位靠前位置的 precision@k 平均（无相关上下文返回 NaN）。"""

    name = "context_precision"
    required_columns = ("retrieved_contexts",)
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, judge: Optional[ScriptedJudge] = None, threshold: float = config.DEFAULT_OVERLAP_THRESHOLD) -> None:
        self.judge = judge
        self.threshold = threshold

    def _score(self, sample: Sample) -> MetricResult:
        contexts = list(sample.retrieved_contexts or [])
        flags = _relevance_flags(
            contexts, sample.reference_contexts, self.judge, "context_precision", self.threshold
        )
        precisions: List[float] = []
        relevant_so_far = 0
        for rank, relevant in enumerate(flags, start=1):
            if relevant:
                relevant_so_far += 1
                precisions.append(relevant_so_far / rank)
        score = mean(precisions)
        if is_nan(score):
            return MetricResult(name=self.name, score=score, reason="no relevant context")
        return MetricResult(
            name=self.name, score=round(score, 6),
            reason="average precision@k over relevant ranks", metadata={"flags": flags},
        )
```

`ContextRecall` 先把 `reference` 拆成 claim 列表，逐条 claim 与每个上下文算 token 覆盖比例，任一上下文达到阈值即记为被支持；分数为支持数除以 claim 总数，reason 形如 `k/n claims supported`，metadata 记 `supported` 与 `total`；reference 拆不出 claim 时记 NaN。

**`mini_ragas/metrics_retrieval.py · 第 89–112 行`（mini 内核）**

```python
class ContextRecall(SingleTurnMetric):
    """上下文召回：reference 拆为 claim，逐条看是否被任一检索上下文支持。"""

    name = "context_recall"
    required_columns = ("reference", "retrieved_contexts")
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, threshold: float = config.DEFAULT_OVERLAP_THRESHOLD) -> None:
        self.threshold = threshold

    def _score(self, sample: Sample) -> MetricResult:
        claims = split_claims(sample.reference)
        context_tokens = [tokenize(ctx) for ctx in sample.retrieved_contexts or []]
        if not claims:
            return MetricResult(name=self.name, score=float("nan"), reason="reference has no claims")
        supported = 0
        for claim in claims:
            if any(token_overlap_ratio(tokenize(claim), c) >= self.threshold for c in context_tokens):
                supported += 1
        return MetricResult(
            name=self.name, score=round(supported / len(claims), 6),
            reason=f"{supported}/{len(claims)} claims supported",
            metadata={"supported": supported, "total": len(claims)},
        )
```

两侧对照需要如实标注：真实侧相关性与主张归属都由大模型分类提示词完成，mini 侧由脚本化 judge 优先、token 重合兜底；真实侧 recall 支持多次分类投票集成，mini 侧是单次规则比对。mini 的阈值 0.5 是 `DEFAULT_OVERLAP_THRESHOLD` 规则参数，不是大模型判定结论；两侧分数口径不同，不能跨环境直接比较数值。

### 四、动手验证

对应 demo：`demos/demo_10_context_precision_recall.py`，快照：`outputs/expected/demo_10_context_precision_recall.txt`。运行命令：

```
python3 demos/run_all.py --check --only demo_10_context_precision_recall
```

需要更新快照时改用：

```
python3 demos/run_all.py --update --only demo_10_context_precision_recall
```

快照第 1 节为无 judge 的 token 重合近似：score 为 `0.583333`，flags 为 `[false, true, true]`，reason 为 `"average precision@k over relevant ranks"`。第 2 节由 `ScriptedJudge` 按下标 0、1、2 依次给出 irrelevant、relevant、relevant：flags 同为 `[false, true, true]`，precision_at_ranks 为 `[0.5, 0.666667]`，手算 `(1/2 + 2/3)/2 = 0.583333`，`hand_avg` 与 `mini_score` 均为 `0.583333`，断言「ContextPrecision 分数与手算 precision@k 平均一致」。

第 3 节为全不相关边界：score 为 `NaN`，`is_nan` 为 `true`，reason 为 `"no relevant context"`；这是 mini 的空精度序列 NaN 分支，真实侧 legacy 平均精度在全不相关时按 0.0 收口，两侧口径不同。第 4 节为 ContextRecall：full 样本 metadata `{"supported": 1, "total": 1}`，reason `"1/1 claims supported"`，score `1.0`；partial 样本 metadata `{"supported": 1, "total": 2}`，reason `"1/2 claims supported"`，score `0.5`。第 5 节在 4 条共享样本上同时跑两个指标，aggregate 为 `{"context_precision": 1.0, "context_recall": 1.0}`，scores 两侧均为 `[1.0, 1.0, 1.0, 1.0]`。

读快照时注意区分两个 NaN 语义（均为 mini 口径）：precision 无相关上下文记 NaN，是标注为空导致无法计算；recall 主张缺失按未支持计入分母，除非 reference 拆不出 claim，否则不返回 NaN。快照中的数值是 mini 规则化口径的确定性结果，真实侧分类提示词与集成聚合以 `src/ragas/metrics/_context_precision.py#L113-L132`、`src/ragas/metrics/_context_recall.py#L114-L156` 为准。

手算对照时先读 flags 再算精度：flags 按排位顺序给出每段上下文的标注，只有命中位才产生一条 precision@k；首段相关时精度直接为 1.0，前段混入无关片段会把后续命中位的分母撑大。第 2 节 flags `[false, true, true]` 对应两段相关分别落在第 2、第 3 名，因此精度序列是 `[0.5, 0.666667]`，均值 `0.583333`；把这套顺序换成 `[true, true, false]`，精度序列会变成 `[1.0, 1.0]`，均值 1.0——同一组相关片段，排位不同精度分差很大。recall 一侧则要先数 claim 总数，再数被支持的条数，快照 full 与 partial 的差别只在第二个 claim 有没有落进上下文。

### 五、自测题与答案

1. ContextPrecision 的必选列在 WithReference 版本下是哪三个字段？WithoutReference 版本替换成了什么？
答：WithReference 版本必选 `user_input`、`retrieved_contexts`、`reference`；WithoutReference 版本把 `reference` 槽位替换为 `response`，列契约为 `user_input`、`response`、`retrieved_contexts`；依据 `src/ragas/metrics/_context_precision.py#L82-L108` 与 `src/ragas/metrics/_context_precision.py#L174-L183`。

2. `_calculate_average_precision` 的分子与分母分别如何计算？全不相关时落到什么分支？
答：命中位上把累计相关数 `cumsum/(i+1)` 累加进分子，分母为 `cumsum + 1e-10`，分子除以分母得平均精度；真实侧全不相关时分子为 0、分母为 1e-10，得 0.0，仅当 `np.isnan(score)` 才记格式异常警告；mini 侧对空精度序列返回 NaN，reason 为 `"no relevant context"`；依据 `src/ragas/metrics/_context_precision.py#L113-L132` 与 `mini_ragas/metrics_retrieval.py#L79-L82`。

3. ContextRecall 在真实侧的 `_ascore` 如何组织分类输入？句子列表为空时返回什么？
答：`retrieved_contexts` 用换行拼接后连同查询、参考答案交 `ContextRecallClassificationPrompt`，多次分类经 `ensembler.from_discrete` 按 `attributed` 聚合；句子列表为空时记 NaN 并警告；依据 `src/ragas/metrics/_context_recall.py#L114-L156`。

4. 快照中 hand_avg 0.583333 是怎么手算出来的？对应 precision_at_ranks 是什么？
答：flags `[false, true, true]` 下首个相关位在第 2 名，精度 1/2=0.5；第二个相关位在第 3 名，精度 2/3=0.666667；两者平均 `(1/2 + 2/3)/2 = 0.583333`，precision_at_ranks 为 `[0.5, 0.666667]`；依据 `outputs/expected/demo_10_context_precision_recall.txt` 第 2 节与 `mini_ragas/metrics_retrieval.py#L74-L80`。

5. mini 的相关性标注在 judge 脚本缺省时走什么兜底？与真实侧的口径差异是什么？
答：脚本缺省按 token 重合阈值 0.5 判断，上下文词项被参考词表覆盖比例达标记相关；真实侧由大模型逐段分类提示词判定，mini 为规则化近似，两侧分数不可跨环境比较；依据 `mini_ragas/metrics_retrieval.py#L29-L55` 与 `_work/DEMO_ISSUES_part2.md` 条目 2-4。

## 第 11 章 Context Entities Recall 与 Noise Sensitivity

### 一、本章目标与前置

本章目标是讲清另外两个检索侧指标：Context Entity Recall 度量关键实体有没有被召回上下文覆盖，Noise Sensitivity 度量检索排位对噪声片段的敏感程度。读完后应能说出实体召回的集合交集公式与依赖条件，Noise Sensitivity 两种 mode 的取值域、默认值与校验时机，以及真实侧 NLI 判定矩阵与 mini 排位代理口径之间的已实测差异。

前置是第 10 章：相关性标注、precision@k 与 claim 覆盖的链路已经讲过；本章两个指标都属于单轮指标，复用 `retrieved_contexts` 与参考字段，但判定对象不同。Context Entity Recall 不关心片段排位，只关心参考答案里的实体集合是否出现在召回上下文里；Noise Sensitivity 不关心实体覆盖，只关心无关片段被排到什么位置、以及它们是否诱导出错误说法。需要先明确一个前提：ContextEntityRecall 是大模型依赖指标（P2-9），实体抽取这一步必须有 LLM 参与，不能当成纯字符串匹配指标使用。

两个指标补足的是第 10 章两个指标看不到的侧面。Precision 与 Recall 给的是段级相关性与主张覆盖，回答「召回了哪些段、主张有没有被覆盖」；实体召回回答「答案里点名的实体，上下文里找不找得到」，在人名、地名、设备名决定答案的物流客服、旅游问答类场景里，实体缺失往往直接意味着答案答错。噪声敏感度回答「无关片段被排到多靠前、有没有带偏回答」，它把排位质量与语句正误绑在一起看，而不是单纯数噪声片段个数。三者拼在一起，检索质量的画像才完整：排位靠前、主张覆盖、实体齐全、噪声靠后。

本章还要登记两组口径边界：一是 NoiseSensitivity 的 `mode` 取值域只有 `relevant` 与 `irrelevant` 两个字面量，默认 `relevant`，非法取值在指标构造阶段抛校验异常，不存在 strict、loose 之类的第三档（P2-5）；二是 mini 的实体抽取是词面集合近似——英文词取不少于 2 个字符，中文按单字入集合，真实侧由抽取实体提示词交给大模型识别，两者语义粒度不同。真实侧源码为只读锚点，mini 分数为确定性规则输出，不代表真实大模型判定。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Context Entity Recall（实体检索召回） | 召回上下文实体集合与参考实体集合的交集数，占参考实体总数的比例 | src/ragas/metrics/_context_entities_recall.py；mini_ragas/metrics_retrieval.py |
| 实体集合 GN / CN | GN 为参考答案实体集合，CN 为上下文实体集合；公式 `\|CN∩GN\|/\|GN\|` | src/ragas/metrics/_context_entities_recall.py |
| ExtractEntitiesPrompt | 真实侧实体抽取提示词，输入文本、输出结构化实体列表，依赖已初始化的 LLM | src/ragas/metrics/_context_entities_recall.py |
| Noise Sensitivity（噪声敏感度） | 衡量检索排位对噪声片段的敏感程度，分 relevant / irrelevant 两种 mode 统计 | src/ragas/metrics/_noise_sensitivity.py；mini_ragas/metrics_retrieval.py |
| mode 取值域 | 仅 `relevant`、`irrelevant` 两值，默认 `relevant`；非法值构造阶段抛校验异常 | src/ragas/metrics/_noise_sensitivity.py；mini_ragas/errors.py |
| NLI 判定矩阵 | 真实侧把参考答案、回答、上下文逐条拆句做蕴含判定，构造 retrieved2ground_truth 等布尔矩阵 | src/ragas/metrics/_noise_sensitivity.py |
| 词面实体集合近似 | mini 的实体抽取口径：英文词 ≥2 字符、单字中文入集，停用词剔除 | mini_ragas/utils.py；mini_ragas/config.py |
| JudgeScriptExhausted | 脚本化 judge 响应耗尽时抛出的异常，真实侧对应大模型调用重试耗尽的失败路径 | mini_ragas/errors.py；mini_ragas/judge.py |

### 三、真实源码逐段讲解

真实侧 `ContextEntityRecall` 继承 `MetricWithLLM` 与 `SingleTurnMetric`，`name` 为 `context_entity_recall`，必选列 `reference`、`retrieved_contexts`，输出 CONTINUOUS，实体抽取由 `ExtractEntitiesPrompt` 完成，`max_retries` 为 1。类注释把公式写在 docstring 里：设 GN 为参考真值实体、CN 为上下文实体，实体召回为 `|CN ∩ GN| / |GN|`；结果为 1 表示检索上下文覆盖了真值中的全部实体，这类指标适合旅游问答、物流客服等实体名决定答案的场景。

**`src/ragas/metrics/_context_entities_recall.py · 第 91–123 行`（真实源码）**

```python
class ContextEntityRecall(MetricWithLLM, SingleTurnMetric):
    """
    Calculates recall based on entities present in ground truth and context.
    Let CN be the set of entities present in context,
    GN be the set of entities present in the ground truth.

    Then we define can the context entity recall as follows:
    Context Entity recall = | CN ∩ GN | / | GN |

    If this quantity is 1, we can say that the retrieval mechanism has
    retrieved context which covers all entities present in the ground truth,
    thus being a useful retrieval. Thus this can be used to evaluate retrieval
    mechanisms in specific use cases where entities matter, for example, a
    tourism help chatbot.

    Attributes
    ----------
    name : str
    batch_size : int
        Batch size for openai completion.
    """

    name: str = "context_entity_recall"
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.SINGLE_TURN: {"reference", "retrieved_contexts"}
        }
    )
    output_type = MetricOutputType.CONTINUOUS
    context_entity_recall_prompt: PydanticPrompt = field(
        default_factory=ExtractEntitiesPrompt
    )
    max_retries: int = 1
```

`_compute_score` 接收两组实体序列，取交集长度除以真值实体数，分母加 1e-8 防止空集合除零。

实体抽取的契约由 `ExtractEntitiesPrompt` 固化：输入一段文本，输出结构化实体列表，`EntitiesList` 是带 `entities` 字段的响应模型；抽取对象是命名实体与专名，不要求模型给出实体类型或位置。真实侧同一文本可能包含多字词组、人名与机构名，实体边界由大模型按语义切分，词面重叠不等于同一实体；这也是该指标必须配 LLM 的原因——纯正则只能切词，无法判断多词专名的实体边界。`_ascore` 分别对参考答案与上下文抽取实体，两边都走同一提示词契约，保证抽取口径一致后再做集合交集。

**`src/ragas/metrics/_context_entities_recall.py · 第 125–131 行`（真实源码）**

```python
    def _compute_score(
        self, ground_truth_entities: t.Sequence[str], context_entities: t.Sequence[str]
    ) -> float:
        num_entities_in_both = len(
            set(context_entities).intersection(set(ground_truth_entities))
        )
        return num_entities_in_both / (len(ground_truth_entities) + 1e-8)
```

`get_entities` 先断言 LLM 已初始化，再把文本经 `StringIO` 包装交给实体抽取提示词，返回 `EntitiesList`；`_ascore` 分别对 `reference` 与换行拼接后的上下文抽取实体，再交 `_compute_score`。这一结构说明该指标无法脱离 LLM 运行：抽取步骤本身就是大模型调用，缺少 LLM 时 `get_entities` 直接断言失败（P2-9）。

NoiseSensitivity 的类契约在 `_noise_sensitivity.py`：`name` 为 `noise_sensitivity`，`mode` 类型为 `Literal["relevant", "irrelevant"]`、默认 `"relevant"`，必选列 `user_input`、`response`、`reference`、`retrieved_contexts`，输出 CONTINUOUS，NLI 判定与语句拆分分别走 `NLIStatementPrompt` 与 `StatementGeneratorPrompt`。

**`src/ragas/metrics/_noise_sensitivity.py · 第 32–56 行`（真实源码）**

```python
class NoiseSensitivity(MetricWithLLM, SingleTurnMetric):
    name: str = "noise_sensitivity"
    mode: t.Literal["relevant", "irrelevant"] = "relevant"
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.SINGLE_TURN: {
                "user_input",
                "response",
                "reference",
                "retrieved_contexts",
            }
        }
    )
    output_type: t.Optional[MetricOutputType] = MetricOutputType.CONTINUOUS
    nli_statements_prompt: PydanticPrompt = field(default_factory=NLIStatementPrompt)
    statement_generator_prompt: PydanticPrompt = field(
        default_factory=StatementGeneratorPrompt
    )
    max_retries: int = 1

    def __post_init__(self):
        if self.mode not in {"relevant", "irrelevant"}:
            raise ValueError(
                f"Invalid argument passed for 'mode': {self.mode}. Must be 'relevant' or 'irrelevant'."
            )
```

`__post_init__` 在校验阶段拦截非法 mode：取值不在两值之内直接抛 ValueError，文案为 Must be 'relevant' or 'irrelevant'。这与 mini 侧的 `ValidationError` 对应：非法 mode 在指标实例化时就失败，不会等到单条打分才暴露。

`_compute_score` 先把 `incorrect` 定义为非「参考答案支持回答」的语句；再按上下文与参考答案、上下文与回答的蕴含关系构造相关检索命中矩阵，相关命中取矩阵按列的最大值。`irrelevant` 模式额外计算无关命中，并把无关集合从相关集合中剔除，保证两档互斥；两种模式最终都取对应布尔位的均值。

**`src/ragas/metrics/_noise_sensitivity.py · 第 87–111 行`（真实源码）**

```python
    def _compute_score(self, answers: t.Dict) -> float:
        incorrect = ~answers["ground_truth2answer"]

        # Compute relevant retrievals (needed for both modes)
        relevant_retrieved = np.max(
            answers["retrieved2ground_truth"], axis=0, keepdims=True
        )
        relevant_faithful = np.max(
            relevant_retrieved & answers["retrieved2answer"], axis=1
        )

        if self.mode == "irrelevant":
            # Compute irrelevant retrievals
            irrelevant_retrieved = ~relevant_retrieved
            irrelevant_faithful = np.max(
                irrelevant_retrieved & answers["retrieved2answer"], axis=1
            )

            # Keep them exclusive (irrelevant should not include relevant)
            irrelevant_faithful &= ~relevant_faithful

            return float(np.mean(irrelevant_faithful & incorrect))

        else:  # mode == "relevant"
            return float(np.mean(relevant_faithful & incorrect))
```

`_ascore` 侧先做四字段非空校验：reference、user_input、response、retrieved_contexts 缺失即抛 ValueError；随后把参考答案与回答分别拆成语句，逐上下文做 NLI 判定，构造 retrieved2ground_truth、retrieved2answer、ground_truth2answer 三张布尔矩阵。也就是说，真实侧噪声敏感度不是单纯数排位，而是先判定「这段上下文是否相关、其中语句是否支撑了回答、回答说法是否错误」，再按 mode 取对应子集的比例。

三张矩阵的语义要分清：retrieved2ground_truth 记录上下文语句能否被参考答案支撑，retrieved2answer 记录上下文语句能否支撑回答中的说法，ground_truth2answer 记录回答说法是否被参考答案支持。`incorrect` 取后者的反集，即回答里站不住脚的语句；相关命中由 retrieved2ground_truth 按列取最大值得到，再与 retrieved2answer 相交得到「相关且支撑了回答」的上下文。`irrelevant` 模式额外取无关命中，并把无关集合从相关集合中剔除，保证两档互斥；两种模式最终都在对应上下文子集上，对「支撑了错误说法」的位取均值。整个判定链条先做语句拆分与蕴含判定，再回到排位之外的相关性语义，这与 mini 只看排位的代理口径有本质差别。

mini 侧 `ContextEntityRecall` 用词面实体集合近似：`entity_set` 分别抽取 reference 与各上下文的实体词项并入集合，交集即为 overlap；参考实体为空时记 NaN，正常分支 reason 形如 `n/m entities recalled`，metadata 记排序后的 `overlap` 与 `reference` 列表。

词面规则的边界要讲清：英文词取长度不少于 2 个字符的词项，中文按单字入集合，停用词剔除；多字中文专名会被拆成单字参与交集，英文多词专名按空格拆成单词，因此 mini 的实体粒度比真实侧粗，重合只代表词项层面命中，不代表同名实体完整对齐。快照里 overlap 与 reference 都是排序后的单字或单词列表，读分时不能把单字命中当成实体完整召回。这套口径只用于演示集合交集流程与回归快照，真实场景的实体边界必须由 LLM 抽取提示词识别。

**`mini_ragas/metrics_retrieval.py · 第 115–137 行`（mini 内核）**

```python
class ContextEntityRecall(SingleTurnMetric):
    """实体检索召回：retrieved 实体集合与 reference 实体集合的交集占比。

    真实侧为 LLM 依赖指标（P2-9）；mini 用词面实体集合近似。
    """

    name = "context_entity_recall"
    required_columns = ("reference", "retrieved_contexts")
    output_type = MetricOutputType.CONTINUOUS

    def _score(self, sample: Sample) -> MetricResult:
        reference_entities = entity_set(sample.reference)
        retrieved: set[str] = set()
        for context in sample.retrieved_contexts or []:
            retrieved.update(entity_set(context))
        if not reference_entities:
            return MetricResult(name=self.name, score=float("nan"), reason="reference has no entities")
        overlap = reference_entities & retrieved
        return MetricResult(
            name=self.name, score=round(len(overlap) / len(reference_entities), 6),
            reason=f"{len(overlap)}/{len(reference_entities)} entities recalled",
            metadata={"overlap": sorted(overlap), "reference": sorted(reference_entities)},
        )
```

`NoiseSensitivity` 在构造函数校验 mode：取值不在 `relevant`、`irrelevant` 之内抛 `ValidationError`，文案带非法取值与合法枚举。`_score` 先复用 `_relevance_flags` 生成标注：`relevant` 模式取相关上下文的相对排位均值，即相关位序号除上下文总数后求平均；`irrelevant` 模式统计噪声片段落在上半区的比例，噪声总数为 0 时记 0.0。flags 与 mode 进 metadata。

**`mini_ragas/metrics_retrieval.py · 第 140–186 行`（mini 内核）**

```python
class NoiseSensitivity(SingleTurnMetric):
    """噪声敏感度：检索排位对噪声 / 相关上下文的敏感程度（mode ∈ relevant/irrelevant）。

    mode 默认 ``"relevant"``（P2-5）；irrelevant 统计噪声上下文出现在上半区比例。
    """

    name = "noise_sensitivity"
    required_columns = ("retrieved_contexts",)
    output_type = MetricOutputType.CONTINUOUS

    def __init__(
        self,
        mode: str = "relevant",
        judge: Optional[ScriptedJudge] = None,
        threshold: float = config.DEFAULT_OVERLAP_THRESHOLD,
    ) -> None:
        if mode not in {"relevant", "irrelevant"}:
            raise ValidationError(f"invalid NoiseSensitivity mode: {mode!r} (relevant/irrelevant)")
        self.mode = mode
        self.judge = judge
        self.threshold = threshold

    def _score(self, sample: Sample) -> MetricResult:
        contexts = list(sample.retrieved_contexts or [])
        flags = _relevance_flags(
            contexts, sample.reference_contexts, self.judge, "noise_sensitivity", self.threshold
        )
        if not contexts:
            return MetricResult(name=self.name, score=float("nan"), reason="no contexts")
        if self.mode == "relevant":
            positions = [i + 1 for i, f in enumerate(flags) if f]
            if not positions:
                return MetricResult(name=self.name, score=float("nan"), reason="no relevant context")
            score = mean(pos / len(contexts) for pos in positions)
            reason = "mean relative rank of relevant contexts"
        else:
            half = max(1, len(contexts) // 2)
            noise_top = sum(1 for i, f in enumerate(flags) if not f and i < half)
            noise_total = sum(1 for f in flags if not f)
            score = noise_top / noise_total if noise_total else 0.0
            reason = "fraction of noise contexts in top half"
        if is_nan(score):
            return MetricResult(name=self.name, score=score, reason=reason)
        return MetricResult(
            name=self.name, score=round(score, 6), reason=reason,
            metadata={"flags": flags, "mode": self.mode},
        )
```

两侧对照需要如实标注：真实侧实体由大模型按语义识别，mini 按词面正则取词；真实侧噪声敏感度基于 NLI 蕴含矩阵判定上下文相关性与语句正误，mini 只用排位与上半区占比作代理。mini 的 `relevant` 模式分值越接近 1 表示相关上下文排位越靠后，`irrelevant` 模式分值越接近 1 表示噪声越容易落进上半区，两种模式方向相反，读分时必须连同 mode 字段一起看。

### 四、动手验证

对应 demo：`demos/demo_11_entities_noise.py`，快照：`outputs/expected/demo_11_entities_noise.txt`。运行命令：

```
python3 demos/run_all.py --check --only demo_11_entities_noise
```

需要更新快照时改用：

```
python3 demos/run_all.py --update --only demo_11_entities_noise
```

快照第 1 节为 4 条共享样本的实体集合比对：sample_0 reason `"12/12 entities recalled"`、score `1.0`；sample_1 `"16/16 entities recalled"`、score `1.0`；sample_2 `"14/14 entities recalled"`、score `1.0`；sample_3 `"12/12 entities recalled"`、score `1.0`，metadata 的 overlap 与 reference 列表逐项相等。第 2 节为本地缺实体样本：score `0.588235`，metadata overlap 含 10 个实体、reference 含 17 个实体，reason `"10/17 entities recalled"`，召回分数按缺交比例下降。

第 3 节为 NoiseSensitivity 双 mode 排位对照：`relevant` 模式下 good_rank_1 为 `0.5`、good_rank_last 为 `1.0`；`irrelevant` 模式下 good_rank_1 为 `0.0`、good_rank_last 为 `1.0`；metadata 分别记 `[true, false]` 或 `[false, true]` 与对应 mode。第 4 节为非法 mode：`NoiseSensitivity(mode="strict")` 抛 `ValidationError`，error 文案 `"invalid NoiseSensitivity mode: 'strict' (relevant/irrelevant)"`，code 为 `validation_error`。第 5 节在 4 条共享样本上聚合，aggregate 为 `{"context_entity_recall": 1.0, "noise_sensitivity": 1.0}`，scores 两侧均为 `[1.0, 1.0, 1.0, 1.0]`。

读快照时注意：实体召回的分子是交集实体数、分母是参考实体总数；noise 两种模式的高分语义不同，必须结合 metadata 的 mode 判断。快照数值为 mini 词面规则口径，真实侧实体抽取与 NLI 矩阵以 `src/ragas/metrics/_context_entities_recall.py#L125-L131`、`src/ragas/metrics/_noise_sensitivity.py#L87-L111` 为准。

缺实体样本的 0.588235 可以反推口径：10 个交集词项除以 17 个参考词项，分数下降幅度等于缺失词项占比；如果参考实体只出现一次、上下文完全没带，缺交比例直接反映在分数上。噪声两条排位样本要对照着读：相关文档排第 1 时，`relevant` 模式相对排位均值为 0.5，`irrelevant` 模式噪声上半区占比为 0.0；相关文档排最后时，两种模式都取 1.0。同一排位在两种 mode 下分值方向相反，单独看一个数字会误判噪声控制好坏，必须把 mode 与 flags 一起纳入判断。

### 五、自测题与答案

1. ContextEntityRecall 的必选列是什么？为什么说它是大模型依赖指标？
答：必选 `reference`、`retrieved_contexts`；实体抽取由 `ExtractEntitiesPrompt` 经 `get_entities` 调用 LLM 完成，`get_entities` 先断言 LLM 已初始化，缺 LLM 直接失败，不能脱离大模型做纯字符串匹配；依据 `src/ragas/metrics/_context_entities_recall.py#L91-L123` 与 `src/ragas/metrics/_context_entities_recall.py#L133-L162`。

2. 实体召回公式如何写？分母为什么加 epsilon？
答：`|CN ∩ GN| / |GN|`，CN 为上下文实体集合、GN 为参考真值实体集合；分母加 1e-8 防止真值实体为空时除零；依据 `src/ragas/metrics/_context_entities_recall.py#L125-L131`。

3. NoiseSensitivity 的 mode 取值域与默认值是什么？非法取值在什么时机抛错？
答：取值仅 `relevant`、`irrelevant`，默认 `relevant`；非法值在 `__post_init__` 构造阶段抛 ValueError，mini 侧对应 `ValidationError`，文案 `"invalid NoiseSensitivity mode: 'strict' (relevant/irrelevant)"`；依据 `src/ragas/metrics/_noise_sensitivity.py#L52-L56` 与 `mini_ragas/metrics_retrieval.py#L156-L157`。

4. 快照中缺实体样本 0.588235 对应什么分子分母？两种 mode 的高分语义有何不同？
答：分子为 overlap 实体 10 个、分母为 reference 实体 17 个，reason `"10/17 entities recalled"`；`relevant` 模式高分表示相关上下文排位靠后，`irrelevant` 模式高分表示噪声落在上半区比例高，方向相反；依据 `outputs/expected/demo_11_entities_noise.txt` 第 2、3 节与 `mini_ragas/metrics_retrieval.py#L169-L180`。

5. 真实侧 NoiseSensitivity 的判定矩阵包含哪几张？mini 侧用什么代理口径？
答：真实侧构造 retrieved2ground_truth、retrieved2answer、ground_truth2answer 三张布尔矩阵，先拆句再做 NLI 蕴含；mini 复用相关性标注，relevant 取相关位相对排位均值，irrelevant 取噪声上半区占比，不做 NLI 判定；依据 `src/ragas/metrics/_noise_sensitivity.py#L119-L175` 与 `mini_ragas/metrics_retrieval.py#L162-L180`。

## 第 12 章 检索评测接入：定位到分块与召回层

### 一、本章目标与前置

本章目标是讲清检索评测怎么接入一条真实的 RAG 链路：评测样本从哪里来，日志列名怎么对齐到标准列，指标在分块与召回层的哪个位点取数，批量并发、分批与失败降级各自怎么配置。读完后应能画出「检索日志 → 列名映射 → 评测样本 → 指标打分 → 聚合结果」的接入链路，说出列映射的方向约定，以及分块粒度与 top-k 回收量如何影响 ContextRecall 分数。

前置是第 1 章样本模型与第 2 章数据集加载：标准列名 `user_input`、`retrieved_contexts`、`reference`、`reference_contexts` 已经定义；第 10、11 章讲完四个检索指标的算法。本章不再重复指标公式，只回答工程接入问题：外部日志字段名往往不是标准列，数据集装载阶段需要做列名搬运；指标所需列不齐时在校验阶段报错；单轮指标只能配单轮样本，类型不匹配在评测校验阶段拦截。

工程接入要回答三个顺序问题：样本从哪来、字段怎么对齐、指标在哪一层取数。检索评测的样本通常来自检索服务日志：一条日志对应一次查询，日志里有查询文本、命中文本列表、期望命中的参考块；这些字段名是业务侧命名，需要在装载阶段映射到评测标准列。指标取数位点在召回层之后——`retrieved_contexts` 就是排序后的召回列表，参考字段用于对照判定；分块策略是召回层的上游变量，块大小与块重叠改变了哪些主张落进哪一块，进而影响召回分数。接入时先把日志链路跑通成可重复的数据集，再挂指标做批量评估，最后才谈阈值门禁与回归对比。

需要先登记一条 mini 侧的实现边界（TEST_ISSUES §2.5）：mini 的 `SingleTurnSample` 是 dataclass、没有自由字段，`from_list` 拒收标准列名以外的键，因此「用户列名 → 标准列名」的整条搬运链路在 mini 内只能保留接口、不能整体演练；demo_12 用本地适配器先把日志行对齐成标准列再构造数据集，真实侧 `evaluate(column_map=...)` 则在数据集装载阶段直接完成列名搬运。两侧方向约定一致：`{标准列: 用户列名}`，内部反转后把用户列的值搬到标准列。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| column_map（列名映射） | 方向为 `{标准列: 用户列名}` 的字典，数据集装载时内部反转为 `{用户列: 标准列}` 后搬运 | src/ragas/validation.py；mini_ragas/schema.py |
| remap_column_names | 列名重命名函数：按反转映射调用数据集 rename_columns，只搬值不改字段语义 | src/ragas/validation.py；mini_ragas/schema.py |
| 必选列校验 | 指标 `required_columns` 不是数据集现有列子集时抛 ValueError，列出缺哪些列（mini 侧为 `MissingColumnError`，文案含列名） | src/ragas/validation.py；mini_ragas/evaluate.py |
| 样本类型匹配校验 | 单轮指标只配 SingleTurnSample、多轮指标只配 MultiTurnSample，跨类型抛 ValueError（mini 侧为 `ValidationError`） | src/ragas/validation.py；mini_ragas/metrics_base.py |
| 分块粒度 | 文档切成几块、每块覆盖哪些主张，直接决定 claim 能否落进被召回的块里 | demos/demo_12_retrieval_eval.py |
| batch_size | 分批大小；`None` 为单批全量并发，只影响调度节奏，不改变逐样本分数 | src/ragas/evaluation.py；mini_ragas/evaluate.py |
| raise_exceptions | 单条失败是否上抛；默认 `False`，失败行记 NaN 不中断整批评测 | src/ragas/evaluation.py；mini_ragas/executor.py |
| MissingColumnError | mini 侧必选列缺失异常，文案含缺失列名，对应真实侧列存在性校验 | mini_ragas/errors.py；mini_ragas/evaluate.py |

### 三、真实源码逐段讲解

指标基座的列契约在 `Metric` 基类定型：契约字段是 `_required_columns`，`required_columns` property 剥离 `:optional`、`:ignored` 后缀后对外暴露；`name` 为空时由类名经 `camel_to_snake` 生成。`MetricWithLLM` 在 `init` 阶段校验 LLM 非空，缺失即抛 ValueError；`MetricWithEmbeddings` 同构校验嵌入器。这一层是所有检索指标共用的基座：指标声明自己需要哪些列，评测入口在打分前据此做列存在性与类型匹配校验。

**`src/ragas/metrics/base.py · 第 75–118 行`（真实源码）**

```python
class Metric(ABC):
    """
    Abstract base class for metrics in Ragas.

    Attributes
    ----------
    name : str
        The name of the metric.
    required_columns : Dict[str, Set[str]]
        A dictionary mapping metric type names to sets of required column names. This is
        a property and raises `ValueError` if columns are not in `VALID_COLUMNS`.
    """

    _required_columns: t.Dict[MetricType, t.Set[str]] = field(default_factory=dict)
    name: str = field(default="", repr=True)

    def __post_init__(self):
        if self.name == "":
            self.name = camel_to_snake(self.__class__.__name__)

    @property
    def required_columns(self) -> t.Dict[str, t.Set[str]]:
        required_columns = {}
        # ignore any value that contains marker suffixes like ":optional" or ":ignored"
        for k, v in self._required_columns.items():
            required_columns[k.name] = {
                column
                for column in v
                if not column.endswith(":optional") and not column.endswith(":ignored")
            }
        return required_columns

    @required_columns.setter
    def required_columns(self, required_columns: t.Dict[MetricType, t.Set[str]]):
        rc = {}
        for metric_type, columns in required_columns.items():
            for column in columns:
                base_column = column.split(":")[0]
                if base_column not in VALID_COLUMNS:
                    raise ValueError(
                        f"Invalid column '{column}'. Base column '{base_column}' must be one of {VALID_COLUMNS}"
                    )
            rc[metric_type] = columns
        self._required_columns = rc
```

真实侧列名搬运在 `validation.py`：`remap_column_names` 接收数据集与 column_map，先把映射反转为 `{用户列: 标准列}`，再调用数据集的 `rename_columns` 完成重命名。

**`src/ragas/validation.py · 第 14–20 行`（真实源码）**

```python
def remap_column_names(dataset: Dataset, column_map: dict[str, str]) -> Dataset:
    """
    Remap the column names in case dataset uses different column names
    """

    inverse_column_map = {v: k for k, v in column_map.items()}
    return dataset.rename_columns(inverse_column_map)
```

`evaluate` 入口在数据集装载阶段先 `remap_column_names`，再做 v1 列名转换与校验；column_map 缺省为 `None`，不传映射时数据集保持原列名。随后两道校验分别是 `validate_required_columns` 与 `validate_supported_metrics`：前者检查指标必选列是否为数据集现有列的子集，缺列时列出缺失字段；后者检查单轮样本只配单轮指标、多轮样本只配多轮指标，类型不符直接报错。

**`src/ragas/validation.py · 第 37–63 行`（真实源码）**

```python
def validate_required_columns(ds: EvaluationDataset, metrics: t.Sequence[Metric]):
    metric_type = get_supported_metric_type(ds)
    for m in metrics:
        required_columns = set(m.required_columns.get(metric_type, []))
        available_columns = set(ds.features())
        if not required_columns.issubset(available_columns):
            raise ValueError(
                f"The metric [{m.name}] that is used requires the following "
                f"additional columns {list(required_columns - available_columns)} "
                f"to be present in the dataset."
            )


def validate_supported_metrics(ds: EvaluationDataset, metrics: t.Sequence[Metric]):
    data_type = ds.get_sample_type()
    for m in metrics:
        if data_type == SingleTurnSample:
            flag = isinstance(m, SingleTurnMetric)
        elif data_type == MultiTurnSample:
            flag = isinstance(m, MultiTurnMetric)
        else:
            raise ValueError(f"Unsupported sample type {data_type}")

        if not flag:
            raise ValueError(
                f"The metric '{m.name}' does not support the sample type {data_type}."
            )
```

真实侧 `evaluate` 的默认口径在 `evaluation.py`：`raise_exceptions=False`、`show_progress=True`、`batch_size=None`、`column_map=None`、`token_usage_parser=None`；不传 token 解析器时不记 token 与成本。默认指标四个，依次为 answer_relevancy、context_precision、faithfulness、context_recall。检索评测接入时通常只选检索侧指标列表，把生成侧指标排除在外。

入口的处理顺序是固定的：先把数据集按 column_map 重命名，再做 v1 旧列名到 v2 标准列的转换，随后跑必选列校验与样本类型匹配校验，校验通过才装配指标实例并交给执行器逐样本打分。列校验在前、打分在后，缺列或类型不匹配不会进入指标计算；指标实例在装配阶段完成 LLM、嵌入器注入，`MetricWithLLM` 与 `MetricWithEmbeddings` 的 `init` 分别校验对应依赖非空，缺依赖直接抛 ValueError，而不是打到单条样本才失败。这一顺序保证接入问题（列名错位、字段缺失、指标样本类型不符）在批量开跑前就暴露出来。

mini 侧的数据集映射与真实侧同构：`remap_column_names` 同样按 `{标准列: 用户列名}` 入参，内部反转后逐样本把用户列值搬到标准列，标准列已存在时丢弃用户列。

**`mini_ragas/schema.py · 第 292–305 行`（mini 内核）**

```python
    def remap_column_names(self, column_map: Dict[str, str]) -> None:
        """按 ``{标准列: 用户列名}`` 方向重命名字段（原地修改）。

        真实侧 validation.py L14-L20：入参方向是标准列 → 用户列名，内部反转
        后把用户列的值搬到标准列。
        """
        inverse = {user_col: std_col for std_col, user_col in column_map.items()}
        for sample in self.samples:
            row = sample.to_dict()
            for user_col, std_col in inverse.items():
                if user_col in row and std_col not in row:
                    setattr(sample, std_col, row.pop(user_col))
                elif user_col in row:
                    row.pop(user_col)
```

`evaluate` 入口先把字典列表或数据集统一成 `EvaluationDataset`，存在 column_map 时先调 `remap_column_names`；随后按指标必选列逐样本做缺失检查，缺列抛 `MissingColumnError`。需要如实说明：mini 的 `from_list` 用 `SingleTurnSample(**row)` 构造，标准列以外的键会被 dataclass 拒收，因此用户列名行无法在 mini 内走完整搬运链路；demo_12 的 `logs_to_dataset` 适配器在本地把 `query`、`hits`、`expected_chunks` 对齐到 `user_input`、`retrieved_contexts`、`reference_contexts`，再把数据集交给 `evaluate`，column_map 参数保留在入口签名上以对齐真实侧语义。

按 TEST_ISSUES §2.5 登记的口径：mini 内可验证的是映射方向与标准列无损——入参 `{标准列: 用户列名}`，内部反转为 `{用户列: 标准列}` 后搬值；标准列已存在时用户列被丢弃。真实的用户列名搬运链路（业务字段直接进数据集、由入口重命名）在 mini 是保留接口、未跑通；讲义与 demo 不把本地适配器伪装成入口级列映射。接入真实项目时，列名对齐应在数据集装载前完成，避免把业务字段名带进指标校验环节。

**`mini_ragas/evaluate.py · 第 143–162 行`（mini 内核）**

```python
    data = _dataset_from(dataset)
    if column_map:
        data.remap_column_names(column_map)

    metric_specs = list(metrics or config.DEFAULT_METRICS)
    metric_instances = [resolve_metric(m, judge, embeddings) for m in metric_specs]

    # 列存在性校验（按指标必选列；只校验与指标轮次匹配的样本）。
    for metric in metric_instances:
        missing: List[str] = []
        for sample in data.samples:
            if not _metric_applicable(metric, sample):
                continue
            for column in metric.required_columns:
                if sample.get(column) is None and column not in missing:
                    missing.append(column)
        if missing:
            from .errors import MissingColumnError

            raise MissingColumnError(missing)
```

接入位点上，检索评测挂在召回层之后：日志字段先经列名映射对齐到标准列，指标再读 `retrieved_contexts` 与参考字段打分。分块粒度是召回层的前置变量：同一段文档切成一块还是两块、top-k 只取回第一块，直接决定参考主张能否落进被召回的块里。快照对照显示，整文一块时两个 claim 都被支持（2/2，score 1.0）；拆成两块但只取回 top-1 时，第二个 claim 落不到保留块里（1/2，score 0.5），score_diff 为 0.5。因此检索调参不能只看 embedding 相似度，块粒度与 top-k 回收量必须作为一组变量一起评估。

分块影响 recall 的机制要对应到指标内部：ContextRecall 先把 `reference` 按句读拆成 claim 列表，逐条 claim 与任一召回块算词项覆盖，达到阈值即记为被支持，分数为支持数除以 claim 总数。主张落在块边界附近时，切块方式可能把同一主张拆进两块；只回收 top-1 的情况下，含该主张的块没被带回，claim 就被判未支持。反过来，块过大时单块混入多个主题，相关片段被稀释，precision 与噪声敏感度会先出现波动。评测时应固定语料版本与分块参数，让 recall 分数反映检索排序能力，而不是分块策略差异。

批量调度上，`batch_size=2` 与默认 `batch_size=None` 逐分一致：分批只改变并发调度节奏，不改变单条指标的输入与输出。真实侧并发由 `Executor` 配 `RunConfig` 承担，默认 `max_workers=16`、`timeout=180`；mini 侧 `Executor` 用 asyncio 加信号量实现同构并发。失败降级默认关闭上抛：单条异常在 `raise_exceptions=False` 下记 NaN，聚合时按 NaN 过滤，整批评测不中断。

### 四、动手验证

对应 demo：`demos/demo_12_retrieval_eval.py`，快照：`outputs/expected/demo_12_retrieval_eval.txt`。运行命令：

```
python3 demos/run_all.py --check --only demo_12_retrieval_eval
```

需要更新快照时改用：

```
python3 demos/run_all.py --update --only demo_12_retrieval_eval
```

快照第 1 节为日志接入：三条日志行依次为 query「冷链专线连接哪两座城市？」「分拣线每天处理多少包裹？」「云岭生鲜的配送时效是什么？」，hits 各 1 条；`context_precision` scores 为 `[1.0, 1.0, 1.0]`，aggregate 为 `1.0`。第 2 节为分块粒度对照：one_chunk metadata `{"supported": 2, "total": 2}`、score `1.0`；two_chunk_top1 metadata `{"supported": 1, "total": 2}`、score `0.5`；score_diff `0.5`。

第 3 节为接入位点表，四行分别对应：检索服务日志接入，mini 函数 `evaluate(dataset, metrics=['context_precision'], column_map=...)`，真实侧入口为 `evaluate(column_map=...)`，日志列名经 validation.py 搬运到标准列；分块 / 召回对齐，mini 函数 `ContextRecall(reference, retrieved_contexts)`，真实侧入口为 `LLMContextRecall / NonLLMContextRecall`；批量并发与分批，mini 函数 `evaluate(..., batch_size=2)`，真实侧入口为 `Executor + RunConfig(max_workers=16, timeout=180)`；失败降级，mini 函数 `evaluate(..., raise_exceptions=False)`，真实侧入口为 `evaluate` 默认 `raise_exceptions=False`，失败行记 NaN。

第 4 节为分批一致性：batch_2 的 `context_recall` 为 `[1.0, 1.0, 1.0, 1.0]`，batch_default 同为 `[1.0, 1.0, 1.0, 1.0]`，`scores_equal` 为 `true`。读快照时注意：column_map 方向是标准列指向用户列名，不要写反；分块对照的分数差异来自 claim 落块位置，不是 embedding 相似度波动。快照数值为 mini 确定性口径，真实侧列校验与默认参数以 `src/ragas/validation.py#L37-L63`、`src/ragas/evaluation.py#L349-L366` 为准。

位点表四行对应接入链路的四个环节：日志接入解决字段对齐，分块召回对齐解决指标取数对象，批量并发解决执行效率，失败降级解决坏样本隔离。接入真实检索链路时，先确认日志能稳定导出查询、命中文本与参考块，再补列名映射；缺参考字段的样本只能走不需要 reference 的变体。batch_size 只影响调度，`None` 表示单批全量并发，在样本量增大时配合 `max_workers` 控制并发度，逐样本分数不随分批方式改变；失败降级默认记 NaN 后，聚合层过滤空值，接入时不要把 NaN 行当成 0 分样本纳入对比。

### 五、自测题与答案

1. column_map 的方向是什么？真实侧 `remap_column_names` 如何完成搬运？
答：入参方向为 `{标准列: 用户列名}`，内部反转为 `{用户列: 标准列}`，再调用数据集 `rename_columns` 重命名；依据 `src/ragas/validation.py#L14-L20` 与 `mini_ragas/schema.py#L292-L305`。

2. 真实侧两道评测校验分别检查什么？缺列或类型不匹配时如何报错？
答：`validate_required_columns` 检查指标必选列是否为数据集现有列子集，缺列时列出缺失字段；`validate_supported_metrics` 检查单轮样本只配单轮指标、多轮样本只配多轮指标，跨类型抛 ValueError；依据 `src/ragas/validation.py#L37-L63`。

3. 为什么说 mini 内无法整体演练用户列名搬运？demo_12 用什么方式对齐日志字段？
答：mini 的 `SingleTurnSample` 是 dataclass、无自由字段，`from_list` 对标准列以外的键直接抛 TypeError，用户列名行进不来；demo_12 的 `logs_to_dataset` 本地适配器把 `query`、`hits`、`expected_chunks` 对齐到 `user_input`、`retrieved_contexts`、`reference_contexts`，column_map 接口保留未整体跑通；依据 `mini_ragas/schema.py#L250-L266` 与 `_work/TEST_ISSUES.md` §2.5。

4. 快照中分块对照的 1.0 与 0.5 各对应什么 claim 覆盖？score_diff 是多少？
答：one_chunk 为 2/2 支持、score 1.0；two_chunk_top1 为 1/2 支持、score 0.5；score_diff `0.5`；拆块过细且 top-k 回收不足时，落不到保留块的 claim 被判漏答；依据 `outputs/expected/demo_12_retrieval_eval.txt` 第 2 节与 `mini_ragas/metrics_retrieval.py#L99-L112`。

5. batch_size=2 与默认 None 的结果为何一致？失败降级默认记什么？
答：batch_size 只控制分批调度节奏，不改变单条样本的指标输入与输出，故 `scores_equal=true`；`raise_exceptions` 默认 `False`，单条失败记 NaN，聚合时按 NaN 过滤，不中断整批；依据 `mini_ragas/evaluate.py#L119-L122`、`mini_ragas/executor.py#L100-L109` 与快照第 4 节。

## 第 13 章 指标陷阱：judge 不稳、分块粒度与重复上下文

### 一、本章目标与前置

本章目标是集中盘点检索侧指标在落地中最容易失真的四类陷阱：judge 判定抖动、分块粒度不当、重复上下文撑高精度、judge 调用耗尽后的失败降级。读完后应能说清每类陷阱的成因、快照表现、对应源码分支，以及评测报告上需要补哪些辅助口径（判定记录、去重率、NaN 过滤）来兜底。

前置是第 10–12 章：四个检索指标的算法、列契约与接入位点已经讲过；本章关注的不是指标公式本身，而是「分数在什么输入与执行条件下会偏离真实检索质量」。需要先建立一个总原则：检索指标的分数由相关性标注和集合覆盖两步决定，标注口径随 judge 版本或采样摆动、上下文集合含重复或分块错位，分数都会失真；评测侧能做的是固定 judge 版本、保留判定记录、补去重与唯一性检查，并把失败行与有效行分开聚合。

陷阱盘点的价值在于区分「检索真的变好」与「分数看起来变好」。同一批样本在不同 judge 口径下分数摆动，说明评测结果本身不可复现；分块与 top-k 变量没固定时，分数下降可能来自切块而非检索模型；重复上下文把命中数注水，precision 高但信息增量为零；judge 调用失败若被当成 0 分，会把执行问题误判成检索问题。工程上把指标接入 CI 回归之前，必须先确认这四类边界都有对应口径，否则门禁比的是波动而不是质量。

本章四类陷阱按快照顺序展开：第一类是 judge 不稳，同一批样本换一套判定口径，precision 分数明显摆动；第二类是分块粒度，块过细叠加 top-k 回收不足，recall 随块变细而下降；第三类是重复上下文，同一段复制多份，precision 只看排位与标注、不校验内容唯一性，出现虚高；第四类是 judge 脚本耗尽，`raise_exceptions=False` 下失败行降级为 NaN 而不是抛错中断。真实侧对应大模型调用重试耗尽、输出解析失败等路径，mini 侧用脚本耗尽与规则兜底复现同构失败分支。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| judge 抖动 | 同一批样本因判定口径、采样或版本不同，相关性标注摆动，带动 precision 分数变化 | mini_ragas/judge.py；src/ragas/metrics/_context_precision.py |
| 分块粒度陷阱 | 块过细且 top-k 回收有限时，主张落不到保留块里，ContextRecall 下降 | demos/demo_13_metric_pitfalls.py |
| 重复上下文 | 同一段内容复制多份进入上下文，不提供信息增量，却被当成多个相关片段 | mini_ragas/metrics_retrieval.py |
| duplicate_rate（重复率） | 1 减去唯一内容数占总数比例；三份相同内容为 1 − 1/3 = 0.666667 | demos/demo_13_metric_pitfalls.py |
| JudgeScriptExhausted | mini 脚本化 judge 响应耗尽异常，对应真实侧 judge 调用重试耗尽路径 | mini_ragas/errors.py；mini_ragas/judge.py |
| NaN 降级 | `raise_exceptions=False` 下单条失败记 NaN，聚合时过滤，不中断整批评测 | src/ragas/executor.py；mini_ragas/executor.py |
| 精度虚高 | 重复或低信息片段被标为相关后，precision 分值高于真实检索质量 | mini_ragas/metrics_retrieval.py |
| 判定记录留存 | 把每条上下文的相关性标注与理由随结果保存，便于复盘 judge 抖动与误判 | mini_ragas/result.py |

### 三、真实源码逐段讲解

执行器的失败降级口径在 `executor.py`：`wrap_callable_with_index` 把打分调用包成异步闭包，正常返回 `(counter, result)`；捕获异常后按 `raise_exceptions` 分流——为 True 时原样上抛，为 False 时记一条 Job 异常错误日志，返回 `(counter, np.nan)`。执行器自身 `raise_exceptions` 默认 False，这与 `evaluate` 的默认口径一致：单条失败不会拖垮整批。

**`src/ragas/executor.py · 第 64–86 行`（真实源码）**

```python
    def wrap_callable_with_index(
        self, callable: t.Callable, counter: int
    ) -> t.Callable:
        async def wrapped_callable_async(*args, **kwargs) -> t.Tuple[int, t.Any]:
            try:
                result = await callable(*args, **kwargs)
                return counter, result
            except Exception as e:
                if self.raise_exceptions:
                    raise e
                else:
                    exec_name = type(e).__name__
                    exec_message = str(e)
                    logger.error(
                        "Exception raised in Job[%s]: %s(%s)",
                        counter,
                        exec_name,
                        exec_message,
                        exc_info=False,
                    )
                return counter, np.nan

        return wrapped_callable_async
```

单轮指标的包装链路在 `SingleTurnMetric`：`_only_required_columns_single_turn` 先把样本裁到指标必选列；`single_turn_score` 同步包装新_group 回调，异常经 `on_chain_error` 记录后重新上抛；异步变体 `single_turn_ascore` 用 `wait_for` 做超时控制，抽象方法 `_single_turn_ascore` 由具体指标实现。真实侧 judge 调用失败、输出解析重试耗尽等异常会沿这条包装链上抛，最终由执行器按 `raise_exceptions` 决定上抛还是降级 NaN。

真实侧异常体系在 `exceptions.py`：基类 `RagasException` 带 message；`RagasOutputParserException` 表示输出解析在重试后仍失败，`LLMDidNotFinishException` 表示模型生成未完成并提示增大 max_tokens，`ExceptionInRunner` 表示执行器线程内抛出未捕获异常。检索指标的 `max_retries` 默认 1，判定提示词解析失败后重试一次仍不合法即进入异常分支。这些异常不会在指标内部被吞掉，而是沿单轮包装链上抛到执行器；执行器再按 `raise_exceptions` 决定上抛还是记 NaN。mini 侧对应的 `JudgeScriptExhausted` 是脚本响应耗尽的同构失败位置，重试与降级闭环在 `_run_one` 里完成。

**`src/ragas/metrics/base.py · 第 392–410 行`（真实源码）**

```python
class SingleTurnMetric(Metric):
    """
    A metric class for evaluating single-turn interactions.

    This class provides methods to score single-turn samples, both synchronously and asynchronously.
    """

    def _only_required_columns_single_turn(
        self, sample: SingleTurnSample
    ) -> SingleTurnSample:
        """
        Simplify the sample to only include the required columns.
        """
        required_columns = self.get_required_columns(with_optional=True).get(
            MetricType.SINGLE_TURN.name, set()
        )
        if not required_columns:
            return sample
        return SingleTurnSample(**sample.model_dump(include=required_columns))
```

mini 侧 `_run_one` 是同构的重试与降级闭环：循环内先 `asyncio.wait_for` 跑打分，超时包装为 `EvaluatorTimeoutError`，其他异常按配置的异常类型收集；重试次数耗尽后，`raise_exceptions` 为 True 时抛 `MetricExecutionError`，否则返回 `float('nan')`。虚拟退避只计算时长、不真睡，保证 demo 确定性。

**`mini_ragas/executor.py · 第 77–109 行`（mini 内核）**

```python
        self.batch_size = batch_size
        self.completed = 0

    # -- 单条 job -------------------------------------------------------------

    def _backoff_seconds(self, attempt: int) -> float:
        """虚拟退避秒数（指数 capped at max_wait；mini 不真 sleep）。"""
        raw = min(self.run_config.max_wait, 2 ** attempt)
        return float(raw)

    async def _run_one(self, func: Callable[[], Any]) -> Any:
        """带重试 / 超时执行单条 job；失败按 ``raise_exceptions`` 口径处理。"""
        attempt = 0
        last_error: Optional[BaseException] = None
        while attempt <= self.run_config.max_retries:
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(func), timeout=self.run_config.timeout
                )
            except asyncio.TimeoutError as exc:
                last_error = EvaluatorTimeoutError(
                    f"job timed out after {self.run_config.timeout}s"
                )
            except self.run_config.exception_types as exc:
                last_error = exc
            attempt += 1
            # 虚拟退避：仅计算退避时长，不阻塞事件循环（mini 确定性口径）。
            self._backoff_seconds(attempt)
        if self.raise_exceptions:
            raise MetricExecutionError(
                f"job failed after {self.run_config.max_retries} retries"
            ) from last_error
        return float("nan")
```

`evaluate` 装配阶段把指标与样本两两配对成 job 列表，执行器返回同序结果；结果不是 `MetricResult` 的槽位回填 NaN，初始分数表也按样本数预填 NaN。这意味着任何一条 job 失败，对应位置都是 NaN 而不是 0 分，聚合时 `mean` 过滤 NaN，全空才返回 NaN。

聚合口径要和 0 分严格区分：NaN 表示该条没有有效计算结果，可能是 judge 耗尽、超时或解析失败；0 分表示指标已计算但标注未命中。逐样本结果表里 NaN 原样保留，供复盘失败原因；聚合均值只在有效分数上计算，有效样本为空时聚合结果也是 NaN，而不是补 0。门禁对比时若某指标有效样本过少，应先排查失败行，不能把 NaN 过滤后剩余少量样本的均值当成稳定结论。

**`mini_ragas/evaluate.py · 第 184–200 行`（mini 内核）**

```python
    plan: List[tuple[Metric, int]] = []
    jobs: List[Callable[[], MetricResult]] = []
    for metric in metric_instances:
        for index, sample in enumerate(data.samples):
            if not _metric_applicable(metric, sample):
                continue
            plan.append((metric, index))
            jobs.append(lambda m=metric, s=sample: m.score(s))

    raw_results = await executor.arun(jobs)

    for (metric, index), result in zip(plan, raw_results):
        if isinstance(result, MetricResult):
            scores[metric.name][index] = result.score
            metric_results[metric.name][index] = result
        else:
            scores[metric.name][index] = float("nan")
```

四类陷阱在快照上的表现逐一对应该链路。第一类 judge 不稳：同一混合样本，全相关脚本给出 precision `1.0`，仅末段相关脚本给出 `0.333333`，score_gap 为 `0.666667`。precision 直接吃相关性标注，judge 口径一变，flags 序列与命中位精度随之改变；真实侧表现为大模型判定抖动，工程上应固定 judge 版本、保留逐段判定记录，必要时多轮采样取一致标注，而不是只调相似度阈值。

第二类分块粒度：与第 12 章对照同源，整文一块 recall 为 2/2、score `1.0`，拆两块只取回 top-1 为 1/2、score `0.5`，score_drop `0.5`。块粒度决定主张落在哪一块，top-k 回收不足时召回随块变细而下降；评测报告应同时记录块大小、块重叠与 top-k，避免把分块问题误判成检索模型问题。

第三类重复上下文：同一段内容复制三份，flags 全 `[true, true, true]`，precision 仍为 `1.0`，但 `duplicate_rate` 为 `0.666667`，note 明确「precision=1.0 但 3 段内容完全相同，去重后信息增量为 1 段」。ContextPrecision 只校验排位与相关性标注，不校验内容是否重复；重复片段既抬高命中数，又挤占上下文预算，评测侧需要配合上下文去重与唯一性检查，并把重复率作为辅助口径随报告输出。

第四类脚本耗尽：`ScriptedJudge([])` 下四条样本的 judge 调用全部耗尽，`evaluate(raise_exceptions=False)` 把失败行记为 NaN，scores 为 `[NaN, NaN, NaN, NaN]`，`all_nan` 为 `true`，`is_nan` 为 `[true, true, true, true]`。这对应真实侧 judge 调用重试耗尽、输出解析失败的降级路径：整批评测不中断，聚合时 NaN 被过滤；若有效样本全空，聚合结果也是 NaN，而不是 0 分。

四类陷阱的兜底措施各有对应：judge 不稳要固定 judge 模型与版本，逐段保存标注与判定理由，必要时多轮采样取一致标注；分块粒度要把块大小、块重叠、top-k 随评测结果一起记录，跨版本对比时保持分块参数不变；重复上下文要在召回后做去重与唯一性检查，报告附重复率，避免命中数被重复计入；judge 耗尽要把失败行单列复盘，确认是脚本配置、模型限流还是提示词解析问题，修复后再纳入聚合。评测报告除指标总分外，应附带标注记录、去重率、失败行数这三类辅助口径，否则单看总分无法分辨分数失真来自哪一步。

快照第 1 节的两个脚本可以手算复核：good judge 三段全标 relevant，flags `[true, true, true]`，精度序列 `[1.0, 1.0, 1.0]`，均值 1.0；bad judge 只有末段 relevant，flags `[false, false, true]`，唯一命中位在第 3 名，精度 1/3=0.333333，两者差 0.666667。同一批上下文、同一个指标，只换 judge 标注就产生近 0.67 的分差，这正是 judge 抖动在精度指标上的直接体现；真实侧对应大模型对同一上下文给出不一致判定，控制手段是固定模型版本、保留判定记录并对边界样本重复采样，而不是调相似度阈值去凑分数。

### 四、动手验证

对应 demo：`demos/demo_13_metric_pitfalls.py`，快照：`outputs/expected/demo_13_metric_pitfalls.txt`。运行命令：

```
python3 demos/run_all.py --check --only demo_13_metric_pitfalls
```

需要更新快照时改用：

```
python3 demos/run_all.py --update --only demo_13_metric_pitfalls
```

快照第 1 节为 judge 不稳：good_judge `1.0`、bad_judge `0.333333`、score_gap `0.666667`。第 2 节为分块粒度：one_chunk metadata `{"supported": 2, "total": 2}`、score `1.0`；two_chunk_top1 metadata `{"supported": 1, "total": 2}`、score `0.5`；score_drop `0.5`。第 3 节为重复上下文：precision `1.0`，flags `[true, true, true]`，duplicate_rate `0.666667`，note 为「precision=1.0 但 3 段内容完全相同，去重后信息增量为 1 段」。第 4 节为脚本耗尽：scores `[NaN, NaN, NaN, NaN]`，`all_nan` `true`，`is_nan` `[true, true, true, true]`。

读快照时注意三组对照关系：judge 抖动改变的是 flags 序列，分块差异改变的是 claim 落块位置，重复上下文改变的是内容唯一性而非相关性标注；三类陷阱的分数都可能偏高或偏低，不能只看总分。NaN 降级与 0 分语义不同：NaN 表示该条未有效计算，0 分表示已计算但未命中；聚合过滤 NaN 后若样本全空，结果仍为 NaN。快照数值为 mini 规则口径，真实侧异常链路与降级口径以 `src/ragas/executor.py#L64-L86`、`src/ragas/metrics/base.py#L392-L458` 为准。

四节快照可按陷阱类型逐条复盘：第 1 节两个 judge 的分差 0.666667 直接来自标注序列不同，复现时先核对 flags 再看精度；第 2 节 1.0 与 0.5 的差是 claim 落块差异，对照参考句与保留块的覆盖关系即可定位；第 3 节 precision 1.0 与 duplicate_rate 0.666667 并列，说明高分建立在重复内容上，去重后信息增量只有 1 段；第 4 节全 NaN 是执行降级结果，复盘时先看 judge 脚本是否耗尽、再看重试与超时配置。把这四类陷阱与第 12 章的接入位点对照，能看出失真分别发生在标注、分块、上下文集合与执行四个环节。

### 五、自测题与答案

1. 快照中 judge 不稳的 1.0 与 0.333333 差距是多少？分数摆动的直接原因是什么？
答：score_gap 为 `0.666667`；precision 直接吃相关性标注，judge 口径变化使 flags 序列与命中位精度随之改变，真实侧表现为大模型判定抖动；依据 `outputs/expected/demo_13_metric_pitfalls.txt` 第 1 节与 `mini_ragas/metrics_retrieval.py#L69-L86`。

2. 分块粒度陷阱在快照中的两组分数是多少？主张漏答的机制是什么？
答：one_chunk 2/2、score `1.0`；two_chunk_top1 1/2、score `0.5`，score_drop `0.5`；块过细且 top-k 只取回第一块时，第二个 claim 落不到保留块里，被判未支持；依据 `outputs/expected/demo_13_metric_pitfalls.txt` 第 2 节与 `mini_ragas/metrics_retrieval.py#L99-L112`。

3. 重复上下文为何让 precision 虚高？duplicate_rate 0.666667 怎么算？
答：precision 只看排位与相关性标注，不校验内容唯一性；三份相同内容被标为相关后命中数被重复计入，precision 仍为 `1.0`；duplicate_rate = 1 − 唯一内容数 1 / 总数 3 = `0.666667`；依据 `outputs/expected/demo_13_metric_pitfalls.txt` 第 3 节与 `mini_ragas/metrics_retrieval.py#L74-L80`。

4. judge 脚本耗尽在默认降级口径下产生什么结果？为什么不是抛错中断？
答：四条样本 scores 全为 `NaN`，`all_nan=true`，`is_nan` 全 `true`；`raise_exceptions` 默认 `False`，执行器捕获异常后记错误日志并返回 NaN，不中断整批；依据 `src/ragas/executor.py#L64-L86`、`mini_ragas/executor.py#L100-L109` 与快照第 4 节。

5. 真实侧单轮指标的异常沿什么包装链路上抛？执行器按什么口径分流？
答：`SingleTurnMetric` 裁到必选列后由 `single_turn_score` 同步包装回调，异常经 `on_chain_error` 记录后重新上抛，异步变体 `wait_for` 控超时；执行器按 `raise_exceptions` 分流，True 上抛、False 记错误日志并返回 NaN；依据 `src/ragas/metrics/base.py#L392-L458` 与 `src/ragas/executor.py#L64-L86`。

# 第四篇 生成侧指标

检索侧指标回答的是「找回来的证据好不好」，本篇下沉到证据之后的生成环节：回答是否有据可依、回答是否对着原问题、回答与真值之间事实和语义各差多少，以及如何按业务口径自定义二值、档位与细则指标，最后把评测对象从单轮问答扩到多轮对话与工具调用型 Agent。本篇继续沿用双轨口径：真实侧为 ragas v0.4.4 只读源码锚点精读，mini 侧为零第三方依赖、可离线复现的教学镜像；mini 分数由脚本 judge、哈希嵌入与词面规则算出，只用于演示流程与回归快照，不代表真实 LLM 判定。真实侧源码只读、未安装、未运行，本篇不给出任何真实侧执行输出；第三方框架对照均标注「本教程未联网核验」。

## 第 14 章 Faithfulness：拆 claim、对证据、算支持率

### 一、本章目标与前置

读完本章你应当能够：说清 Faithfulness 评估的输入列契约与它为什么不接收 reference 真值；把一条回答拆成可独立判断的 claim 列表，并逐条判定 claim 是否被检索上下文支持；解释支持率公式、空 claim 的 NaN 边界与重合阈值的敏感性；对照真实侧 NLI 蕴含判定链路与 mini 的 token 重合近似之间的口径差异。

前置知识：第 1 章讲过 SingleTurnSample 的字段形状，第 3 章讲过 MetricResult 的 score/reason/metadata 与 NaN 聚合口径，第 10 章讲过检索侧指标如何引用 retrieved_contexts。本章承接这些结构：证据集已经由检索链路取回，生成侧指标只比对回答与证据，不再回看检索排位。需要先建立的认知是，Faithfulness 衡量的是「回答有没有超出证据」，而不是「回答对不对得上标准答案」；有没有真值参与，是它与第 16 章 Answer Correctness 的根本分界。

本章刻意不展开 NLI 模型选型、提示词工程与幻觉抑制策略；本章聚焦指标自身的契约：claim 怎么拆、证据怎么对、分数怎么聚合、什么边界记 NaN。放到成本工程场景里看，Faithfulness 回答的是「模型有没有拿证据之外的常识或经验补全」，这一类幻觉风险直接影响方案选型与报价依据的可信度，是生成侧第一道关卡。

在整条评测链路里，Faithfulness 与检索侧指标是上下游关系：检索指标看证据本身的排位与召回，Faithfulness 看模型是否严格落在证据范围内；检索噪声多会抬高无依据 claim 的概率，但 Faithfulness 只对回答与证据的关系负责，不反过来评价检索器。工程上一条 bad case 同时拉低 ContextPrecision 与 Faithfulness 时，需要先分辨是证据没找回来，还是证据回来了模型却自行补全；前者改检索，后者改生成约束。样本层面，Faithfulness 的输入不依赖人工标注真值，因此可以直接作用于线上日志回灌的回答，这也是它适合做回归门禁的原因。

claim 粒度直接影响忠实度曲线：复合句不拆分时，一条命题出错会拖累整句；拆分到单命题后，支持率才能精确定位到具体说法。真实侧语句生成提示词专门要求消除代词、补全省略成分，正是为了让每条 claim 脱离上下文也能被独立判定；mini 的分句只按句读切分，不做代词消解，复合句会整体参与重合比对，这是近似口径下需要留意的偏差。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| claim（陈述命题） | 从回答中拆出的可独立判断真伪的单句命题，Faithfulness 逐条判其是否被上下文支持 | `mini_ragas/utils.py` |
| NLI 蕴含判定 | 真实侧用 LLM 对每条 claim 与检索上下文做自然语言蕴含判断，verdict 取 0/1 | `src/ragas/metrics/_faithfulness.py` |
| 支持率 | 被上下文支持的 claim 数除以 claim 总数，即 Faithfulness 分数 | `mini_ragas/metrics_generation.py` |
| 重合阈值 | mini 判支持的 token 重合比例下限，默认 0.5，边界 claim 随阈值上下浮动 | `mini_ragas/config.py` |
| 空 claim 边界 | 回答拆不出任何 claim 时记 NaN 而非 0 分，聚合时 NaN 被过滤 | `src/ragas/metrics/_faithfulness.py` |
| 证据集 | retrieved_contexts，Faithfulness 只比对回答与证据，不接收 reference 真值 | `mini_ragas/metrics_generation.py` |
| StatementGenerator | 真实侧提示词契约，把回答消除代词后拆成可理解语句列表 | `src/ragas/metrics/_faithfulness.py` |

### 三、真实源码逐段讲解

真实侧 Faithfulness 的类契约先界定输入列。`Faithfulness` 继承 `MetricWithLLM` 与 `SingleTurnMetric`，name 为 `"faithfulness"`，单轮必选列只有 `user_input`、`response`、`retrieved_contexts`，输出类型为 CONTINUOUS，`max_retries=1`；列集合里没有 `reference`，这正是它不参与真值比对的源码证据。提示词契约分两段：`StatementGeneratorPrompt` 把回答消除代词、拆成可理解语句，`NLIStatementPrompt` 对每条语句与上下文做蕴含判断，输出结构化的 statement、reason 与 verdict。

**`src/ragas/metrics/_faithfulness.py · 第 134–150 行`（真实源码）**

```python
class Faithfulness(MetricWithLLM, SingleTurnMetric):
    name: str = "faithfulness"
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.SINGLE_TURN: {
                "user_input",
                "response",
                "retrieved_contexts",
            }
        }
    )
    output_type: t.Optional[MetricOutputType] = MetricOutputType.CONTINUOUS
    nli_statements_prompt: PydanticPrompt = field(default_factory=NLIStatementPrompt)
    statement_generator_prompt: PydanticPrompt = field(
        default_factory=StatementGeneratorPrompt
    )
    max_retries: int = 1
```

打分链路分两步：先由 `_create_statements` 生成语句列表，再由 `_create_verdicts` 对拼接后的上下文逐条做 NLI 判定；`_compute_score` 统计 verdict 为真的语句数，除以语句总数。语句列表为空时，真实侧记一条 warning 并返回 `np.nan`，而不是 0 分；`_ascore` 在 statements 为空时提前返回 NaN，不再进入 NLI 调用。这一边界与第 3 章的聚合口径一致：NaN 会在 `mean` 阶段被过滤，不会把整批样本的支持率稀释成 0。

两段提示词契约各自对应一个结构化模型。语句生成端输入 `StatementGeneratorInput(question, answer)`，输出 `StatementGeneratorOutput(statements: List[str])`，提示词要求消除代词、把回答拆成可以独立理解的语句，避免一条复合句里混两个命题；蕴含判定端输入 `NLIStatementInput(context, statements)`，输出 `NLIStatementOutput(statements: List[StatementFaithfulnessAnswer])`，每条判定含 statement、reason 与 verdict，verdict 为 1 表示该命题可由上下文直接推断，为 0 表示上下文不足或与之矛盾。reason 字段保留判定理由，供失败样本回溯哪一条 claim 不被支持。

**`src/ragas/metrics/_faithfulness.py · 第 182–194 行`（真实源码）**

```python
    def _compute_score(self, answers: NLIStatementOutput):
        # check the verdicts and compute the score
        faithful_statements = sum(
            1 if answer.verdict else 0 for answer in answers.statements
        )
        num_statements = len(answers.statements)
        if num_statements:
            score = faithful_statements / num_statements
        else:
            logger.warning("No statements were generated from the answer.")
            score = np.nan

        return score
```

**`src/ragas/metrics/_faithfulness.py · 第 202–214 行`（真实源码）**

```python
    async def _ascore(self, row: t.Dict, callbacks: Callbacks) -> float:
        """
        returns the NLI score for each (q, c, a) pair
        """
        assert self.llm is not None, "LLM is not set"

        statements = await self._create_statements(row, callbacks)
        statements = statements.statements
        if statements == []:
            return np.nan

        verdicts = await self._create_verdicts(row, statements, callbacks)
        return self._compute_score(verdicts)
```

真实侧另有一个 `FaithfulnesswithHHEM` 变体，name 为 `"faithfulness_with_hhem"`，加载 vectara 的幻觉评估模型做判别，设备固定 cpu、批量大小 10；它不依赖 LLM 提示词判定，但仍不属于本教程镜像的覆盖范围。本版本源码中未找到独立的 NonLLM Faithfulness 类，检索侧那种基于字符串相似度的无 judge 变体，在忠实度指标上没有对应实现。

真实侧 `_ascore` 接收行字典与回调对象，先断言 LLM 已初始化，再把 `retrieved_contexts` 用换行拼接成单一证据文本；语句生成与蕴含判定两次提示词调用都带回调链，便于把中间 traces 挂到评测结果上。mini 的对应路径不持回调对象，judge 脚本按固定顺序出队，证据文本直接取自样本字段，没有 LLM 重试与链路追踪环节。

mini 侧把这条 LLM 链路压缩为规则化近似。`Faithfulness` 同样继承 `SingleTurnMetric`，name 为 `"faithfulness"`，必选列是 `response` 与 `retrieved_contexts`；构造参数 `threshold` 取配置默认值 `DEFAULT_OVERLAP_THRESHOLD=0.5`。`_score` 先调用 `split_claims` 把回答按句读拆成 claim，再把每条上下文 tokenize 成集合；对每条 claim，只要任一上下文的 token 重合比例达到阈值，就记为被支持。命中与未命中的 claim 分别落入 metadata 的 `supported_claims` 与 `unsupported_claims`，reason 写成「支持数/总数 claims supported by contexts」。

**`mini_ragas/metrics_generation.py · 第 23–55 行`（mini 内核）**

```python
class Faithfulness(SingleTurnMetric):
    """忠实度：回答 claim 被检索上下文支持的比例。

    不接收 reference（P2-13）；拆分不出 claim 时返回 NaN，不是 0 分。
    """

    name = "faithfulness"
    required_columns = ("response", "retrieved_contexts")
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, threshold: float = config.DEFAULT_OVERLAP_THRESHOLD) -> None:
        self.threshold = threshold

    def _score(self, sample: Sample) -> MetricResult:
        claims = split_claims(sample.response)
        context_tokens = [tokenize(ctx) for ctx in sample.retrieved_contexts or []]
        if not claims:
            return MetricResult(name=self.name, score=float("nan"), reason="response has no claims")
        supported, supported_claims, unsupported = 0, [], []
        for claim in claims:
            claim_tokens = tokenize(claim)
            hit = any(token_overlap_ratio(claim_tokens, c) >= self.threshold for c in context_tokens)
            if hit:
                supported += 1
                supported_claims.append(claim)
            else:
                unsupported.append(claim)
        return MetricResult(
            name=self.name,
            score=round(supported / len(claims), 6),
            reason=f"{supported}/{len(claims)} claims supported by contexts",
            metadata={"supported_claims": supported_claims, "unsupported_claims": unsupported},
        )
```

拆句与重合判断复用通用工具。`split_claims` 口径与 `split_sentences` 一致，按中英文句号、问号、感叹号、分号切分，去除首尾空白与空句；`token_overlap_ratio` 计算 claim token 中有多少出现在上下文集合里，claim 为空时返回 0。真实侧的 NLI 判定由模型理解语义蕴含，mini 只看词面重合，因此同一条边界 claim 在两种口径下可能得到不同 verdict；这是教学镜像的近似边界，报告中必须注明。

**`mini_ragas/utils.py · 第 83–93 行`（mini 内核）**

```python
def split_claims(response: Optional[str]) -> list[str]:
    """回答拆为 claim 列表（Faithfulness 输入；口径同 ``split_sentences``）。"""
    return split_sentences(response)


def token_overlap_ratio(claim_tokens: Sequence[str], context_tokens: Sequence[str]) -> float:
    """claim token 被 context 覆盖比例（命中数 / claim 数）；claim 为空返回 0。"""
    if not claim_tokens:
        return 0.0
    context_set = set(context_tokens)
    return sum(1 for tok in claim_tokens if tok in context_set) / len(claim_tokens)
```

列契约上有一处刻意收敛：真实侧必选列含 `user_input`，因为语句生成提示词会带上问题以辅助拆解；mini 的规则比对不使用问题文本，必选列只保留 `response` 与 `retrieved_contexts`。指标实际读取哪些字段，以各自类体上的 `required_columns` 为准，评测入口按这份契约做缺列校验。

判定细节上，一条 claim 只要与任意一段上下文达到重合阈值即记为支持，不需要与全部上下文同时吻合；上下文列表为空时，所有 claim 都不命中，分数落到 0.0。metadata 把支持与未支持的 claim 原样保留，reason 写成分子分母形式，便于在报告里直接定位是哪一条命题出了问题。阈值是 mini 近似口径的核心旋钮：阈值越低，越多边界 claim 被判支持；阈值越高，只有词面高度重合的 claim 才能过关。真实侧没有这一旋钮，判定松紧由模型与提示词决定，迁移指标时不能把 mini 阈值当成真实侧参数。

两侧差异可以归纳为三点。第一，证据来源一致，都是 retrieved_contexts；判定机制不同：真实侧 LLM 蕴含，mini 词面重合。第二，空 claim 边界一致，都记 NaN；真实侧另外存在 `FaithfulnesswithHHEM`，加载 vectara 幻觉评估模型做判别，本版本未找到独立的 NonLLM 版 Faithfulness，mini 也不提供对应的无 judge 变体。第三，阈值口径只存在于 mini：真实侧没有 token 重合阈值概念，判定边界由模型与提示词决定；mini 的阈值在 0.3 与 0.8 之间移动时，边界 claim 的支持结论会翻转，快照把这一敏感性显式记录下来。

工程落地时，Faithfulness 适合作为生成侧回归门禁的主指标：它不依赖人工真值，线上日志回灌后即可批量打分；基线建立后，新模型版本相对基线的下滑幅度再配合失败样本的 claim 明细，定位是哪一类命题出现了无依据补全。需要注意的是，mini 分数只用于流程演示与回归快照，对外汇报的忠实度结论必须基于真实 judge 链路重新评测。

### 四、动手验证

运行命令（在 `ragas_tutorial` 工程根目录）：

```
python3 demos/run_all.py --check --only demo_14_faithfulness
```

需要更新快照时使用：

```
python3 demos/run_all.py --update --only demo_14_faithfulness
```

对应快照 `outputs/expected/demo_14_faithfulness.txt`。14.1 段对 4 条共享样本逐条打分：`sample_0` 为 `{"reason": "1/1 claims supported by contexts", "score": 1.0}`，`sample_1` 同样 1.0，`sample_2` 为 `{"reason": "1/2 claims supported by contexts", "score": 0.5}`，未支持 claim 是「冷藏车厢每月消毒一次」，`sample_3` 为 `{"reason": "0/1 claims supported by contexts", "score": 0.0}`；四条分数序列 `[1.0, 1.0, 0.5, 0.0]`。

14.2 段构造空回答样本：`score: NaN`、`is_nan: true`、`reason: "response has no claims"`，对应源码 `mini_ragas/metrics_generation.py#L39-L40` 的空 claim 分支。14.3 段演示阈值敏感性：`threshold=0.3` 序列为 `[1.0, 1.0, 1.0, 0.0]`，`threshold=0.8` 序列为 `[1.0, 1.0, 0.5, 0.0]`；阈值降低后，样本 2 的边界 claim 被重合判定支持。14.4 段经 `evaluate` 批量聚合，`aggregate: {"faithfulness": 0.625}`，Markdown 报告中有效样本数为 4。可做一个不改快照的对照实验：把某条样本的上下文清空，观察 Faithfulness 是否落到 0.0 而不是 NaN；再把回答改成空串，观察是否回到 NaN 分支。

读快照时应结合 reason 与 metadata 一起看：样本 2 的 0.5 分来自两条 claim 中一条被支持，未支持项「冷藏车厢每月消毒一次」在上下文里没有对应命题；样本 3 的 0.0 分是回答取了另一篇文档的命题来答当前问题，证据集中找不到该 claim。聚合 0.625 是四条样本支持率的算术平均，NaN 样本不参与平均；如果一批样本里混入空回答，报告应同时记录有效样本数，避免把缺测当成低分。

阈值对照段回答的是「判定松紧如何影响分数」：同四条样本，阈值 0.3 时样本 2 的边界 claim 被重合判定支持，支持率升到 1/1；阈值 0.8 时该 claim 未达重合门槛，回落到 1/2。这条对照提醒两件事：一是跨批次比较 Faithfulness 时必须固定阈值，否则分数差可能来自阈值而不是模型；二是 mini 阈值只对应词面重合，真实侧不存在对应旋钮，迁移评测口径时不要把阈值数值写进对外结论。

### 五、自测题与答案

1. Faithfulness 的必选列有哪些？为什么说它不接收 reference 真值？
答：真实侧必选列为 `user_input`、`response`、`retrieved_contexts`，契约中没有 `reference`（`src/ragas/metrics/_faithfulness.py#L134-L150`）；mini 必选列是 `response`、`retrieved_contexts`（`mini_ragas/metrics_generation.py#L30-L31`），它只比对回答与证据，不与标准答案比对。

2. Faithfulness 的分数公式是什么？拆分不出 claim 时记什么？
答：分数为被支持 claim 数除以 claim 总数；语句列表为空时真实侧记 warning 并返回 `np.nan`（`src/ragas/metrics/_faithfulness.py#L182-L194`），mini 返回 NaN 且 reason 为 `"response has no claims"`（快照 `demo_14_faithfulness.txt` 14.2 段）。

3. 4 条共享样本的 Faithfulness 分数与批量聚合值是多少？
答：逐样本 `[1.0, 1.0, 0.5, 0.0]`，聚合 `faithfulness=0.625`（快照 `outputs/expected/demo_14_faithfulness.txt` 14.1 与 14.4 段）。

4. 阈值 0.3 与 0.8 下的分数序列分别是什么？这一敏感性说明什么？
答：`threshold=0.3` 为 `[1.0, 1.0, 1.0, 0.0]`，`threshold=0.8` 为 `[1.0, 1.0, 0.5, 0.0]`（快照 14.3 段）；说明 mini 的 token 重合阈值是规则化口径，边界 claim 随阈值翻转，评测报告必须固定并记录阈值。

5. 真实侧与 mini 侧在判定机制上的主要差异是什么？本版本是否存在 NonLLM 版 Faithfulness？
答：真实侧由 LLM 做 NLI 蕴含判定，mini 按 token 重合比例是否达到阈值判支持；本版本未找到独立的 NonLLM Faithfulness 实现，另有 `FaithfulnesswithHHEM` 加载幻觉评估模型（`src/ragas/metrics/_faithfulness.py#L218-L273`）。

## 第 15 章 Answer Relevancy：反向生成问题与相似度

### 一、本章目标与前置

读完本章你应当能够：说清 Answer Relevancy 的评估思路——由回答反推问题，再与原问题比语义相似度；解释 strictness 参数的默认值、取值边界与反向问题条数对分数的影响；区分 noncommittal（含糊回避）回答的两种边界：全部含糊记 0.0、问题全空才记 NaN；对照真实侧 LLM 生成问题加 embedding 余弦链路与 mini 的脚本问题加哈希嵌入近似。

前置知识：第 4 章讲过 judge 配置与 embedding 注入方式，第 14 章讲过生成侧指标的列契约与 NaN 口径。本章指标需要同时回答与原问题两个字段，不看检索上下文：它关心回答是否围绕原问题展开，而不关心回答是否有据。需要先建立的认知是，相关性是「问题与回答在语义空间里是否对齐」，因此既需要生成能力（由回答造问题），也需要向量能力（问题之间比相似度），这也是它同时继承 LLM 与 Embedding 两套基类的原因。

本章刻意不展开嵌入模型选型、向量库检索与问题改写工程；本章聚焦指标契约：反向问题从哪来、相似度怎么算、含糊回答怎么收口。放到成本工程场景里看，Answer Relevancy 可以拦截「答得流畅但跑题」的回答，例如问报价方案却回泛泛的公司介绍；这类回答在 Faithfulness 上可能不触发幻觉，但在相关性上会明显掉分。

与 Faithfulness 对照着看，两个指标回答的问题不同：Faithfulness 看回答是否被证据支持，Answer Relevancy 看回答是否围绕原问题；一条回答可能句句有据却答非所问，也可能紧扣问题却混入无依据内容，两类缺陷需要不同指标分别暴露。评测组合里，相关性负责约束「有没有跑题」，忠实度负责约束「有没有编造」，两者不能互相替代。

指标同时依赖 LLM 与嵌入能力，这一点由基类继承关系决定：反向问题需要由模型根据回答生成，纯向量方法做不到；问题之间的语义对齐又必须落到向量空间，纯规则词面匹配对同义改写无能为力。因此真实侧类同时挂在 `MetricWithLLM` 与 `MetricWithEmbeddings` 之下，任一依赖缺失都会在指标初始化阶段被校验拦下。

从失败模式看，相关性低分通常来自三类情形：回答偏离问题主体、回答只复述问题未给信息、回答夹带大段无关背景。反向问题路径把「回答里能不能反推出问题」作为代理信号：如果回答紧扣问题，反推问题应与原问题高度相似；如果回答发散，反推问题的语义中心会漂移。这一代理信号在短回答、追问场景下最有效，长回答混入无关段落时，均值会被相关部分拉回，需要结合逐问题相似度明细定位。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 反向问题 | 由回答反推生成的问题，用于和原问题比较语义相似度 | `src/ragas/metrics/_answer_relevance.py` |
| strictness | 每条回答反生成的问题条数，默认 3，真实侧理想区间 3 到 5 | `mini_ragas/config.py` |
| noncommittal | 含糊回避型回答，命中占位词表即标记，全部含糊时分数乘 0 | `mini_ragas/config.py` |
| 余弦相似度 | 原问题向量与每条反向问题向量的余弦，取均值作为相关性分量 | `mini_ragas/judge.py` |
| HashEmbedding | mini 确定性哈希向量嵌入器，默认 32 维，demo 注入 64 维实例 | `mini_ragas/judge.py` |
| 全空问题边界 | 反向问题列表全空才记 NaN；全含糊不记 NaN，得 0.0 | `mini_ragas/metrics_generation.py` |
| ResponseRelevancePrompt | 真实侧提示词契约，同时输出问题文本与 noncommittal 标记 | `src/ragas/metrics/_answer_relevance.py` |

### 三、真实源码逐段讲解

真实侧 `ResponseRelevancy` 同时继承 `MetricWithLLM`、`MetricWithEmbeddings` 与 `SingleTurnMetric`，name 为 `"answer_relevancy"`，必选列是 `user_input` 与 `response`，输出类型 CONTINUOUS；`strictness: int = 3`，docstring 注明理想区间 3 到 5。提示词模型 `ResponseRelevanceOutput` 每条包含 `question` 文本与 `noncommittal` 标记，LLM 被要求为给定答案生成一个问题，并标注答案是否含糊回避。

输入输出契约与语句忠实度指标不同：`ResponseRelevanceInput` 只接收 `response`，不接收上下文；`ResponseRelevanceOutput` 除问题文本外带一个整数标记，1 表示回答含糊或回避（例如「我不知道」一类表述），0 表示回答给出了实质内容。strictness 控制每次评测生成几条反向问题，条数越多，相似度均值对单条离群问题越不敏感；docstring 给出的 3 到 5 是经验区间，条数过少方差大，条数过多增加调用成本。

**`src/ragas/metrics/_answer_relevance.py · 第 64–94 行`（真实源码）**

```python
class ResponseRelevancy(MetricWithLLM, MetricWithEmbeddings, SingleTurnMetric):
    """
    Scores the relevancy of the answer according to the given question.
    Answers with incomplete, redundant or unnecessary information is penalized.
    Score can range from 0 to 1 with 1 being the best.

    Attributes
    ----------
    name: string
        The name of the metrics
    strictness: int
        Here indicates the number questions generated per answer.
        Ideal range between 3 to 5.
    embeddings: Embedding
        The langchain wrapper of Embedding object.
        E.g. HuggingFaceEmbeddings('BAAI/bge-base-en')
    """

    name: str = "answer_relevancy"
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.SINGLE_TURN: {
                "user_input",
                "response",
            }
        }
    )
    output_type = MetricOutputType.CONTINUOUS

    question_generation: PydanticPrompt = ResponseRelevancePrompt()
    strictness: int = 3
```

相似度计算分两步：`calculate_similarity` 分别嵌入原问题与生成问题，L2 归一后点积取余弦；`_calculate_score` 取余弦均值作为基础分。边界处理有明确分支：生成问题全部为空时记 warning 并返回 NaN；若所有回答都被判为 noncommittal，分数乘以 `int(not all_noncommittal)`，即置 0.0，而不是 NaN。`_ascore` 按 strictness 调用 `question_generation.generate_multiple(n=self.strictness)` 批量生成反向问题。

**`src/ragas/metrics/_answer_relevance.py · 第 114–129 行`（真实源码）**

```python
    def _calculate_score(
        self, answers: t.Sequence[ResponseRelevanceOutput], row: t.Dict
    ) -> float:
        question = row["user_input"]
        gen_questions = [answer.question for answer in answers]
        all_noncommittal = np.all([answer.noncommittal for answer in answers])
        if all(q == "" for q in gen_questions):
            logger.warning(
                "Invalid JSON response. Expected dictionary with key 'question'"
            )
            score = np.nan
        else:
            cosine_sim = self.calculate_similarity(question, gen_questions)
            score = cosine_sim.mean() * int(not all_noncommittal)

        return score
```

相似度计算分三层：先把原问题与每条生成问题分别送入嵌入模型，向量做 L2 归一后点积得到余弦；再对逐条余弦取均值，得到回答与问题的语义对齐分量；最后按含糊标记决定是否保留该分量。`calculate_similarity` 只负责向量比对，不参与问题生成；`_calculate_score` 负责聚合与边界收口，两个环节在真实侧分离。

含糊分支的语义需要说清：noncommittal 描述的是回答本身回避实质，反向问题也随之失去信息含量；此时余弦均值即便侥幸偏高，也不能代表回答与问题对齐，因此真实侧用 `int(not all_noncommittal)` 把整批分量乘成 0.0。只有生成问题全部为空（提示词返回解析失败）时，才因为没有可比对象而记 NaN，这与「回答含糊」是两类不同失败。

mini 侧 `AnswerRelevancy` 继承 `SingleTurnMetric`，name 为 `"answer_relevancy"`，必选列 `user_input`、`response`。构造参数 `strictness` 取 `config.DEFAULT_STRICTNESS=3`，并在构造期校验：`strictness <= 0` 抛 `ValidationError("strictness must be positive")`；judge 与 embeddings 缺省时分别回退脚本化判定器与默认 HashEmbedding。`_reverse_questions` 优先按 `(role="answer_relevancy", key=str(i))` 从 judge 取问题，judge 缺省时回退为回答分句；最后过滤空串。

脚本取数遵循 judge 的优先级：先按 `(role, key)` 复合键取桶，再按角色桶、位置桶依次回退；key 是反向问题的下标，不是样本下标，因此同一个 key 桶里按样本顺序出队多条问题。judge 完全缺省时，mini 把回答按句读拆成句子充当反向问题，这只是让指标在无脚本环境下可运行的兜底，不代表真实侧的问题生成方式。

**`mini_ragas/metrics_generation.py · 第 72–93 行`（mini 内核）**

```python
    def __init__(
        self,
        strictness: int = config.DEFAULT_STRICTNESS,
        judge: Optional[ScriptedJudge] = None,
        embeddings: Optional[HashEmbedding] = None,
    ) -> None:
        if strictness <= 0:
            raise ValidationError("strictness must be positive")
        self.strictness = strictness
        self.judge = judge
        self.embeddings = embeddings or HashEmbedding()

    def _reverse_questions(self, sample: Sample) -> List[str]:
        """取 strictness 条反向问题；judge 缺省时回退回答句子。"""
        if self.judge is not None:
            questions = [
                self.judge.generate(role="answer_relevancy", key=str(i), prompt=sample.response or "")
                for i in range(self.strictness)
            ]
        else:
            questions = split_sentences(sample.response or "")[: self.strictness]
        return [q for q in questions if q and q.strip()]
```

打分流程在 `_score` 内闭环：反向问题为空直接返回 NaN，reason 为 `"no reverse questions"`；否则嵌入原问题与每条反向问题，逐条算余弦；`_is_noncommittal` 把问题转小写后匹配 `NONCOMMITTAL_WORDS` 词表（含 unknown、maybe、不知道、不确定、可能、也许等占位词）。全部问题含糊时，基础均值乘以 0.0；metadata 保留 questions、similarities 与 all_noncommittal，便于回溯每条反向问题的相似度贡献。

词表匹配是子串包含口径：文本转小写后，任一词表条目出现在其中即判含糊；中英文占位词都收在 `NONCOMMITTAL_WORDS` 集合里。这一规则比真实侧 LLM 判定粗，词表未覆盖的回避表达在 mini 里不会被识别，属于近似边界。余弦计算复用 judge 模块的 `cosine`：零向量返回 0.0，两向量维度不一致抛 ValidationError；嵌入向量维度由 HashEmbedding 实例决定，demo 注入 64 维实例，指标不自行改维度。

**`mini_ragas/metrics_generation.py · 第 101–120 行`（mini 内核）**

```python
    def _score(self, sample: Sample) -> MetricResult:
        questions = self._reverse_questions(sample)
        if not questions:
            return MetricResult(name=self.name, score=float("nan"), reason="no reverse questions")
        original = self.embeddings.embed_query(sample.user_input or "")
        similarities = [cosine(original, self.embeddings.embed_query(q)) for q in questions]
        all_noncommittal = all(self._is_noncommittal(q) for q in questions)
        score = sum(similarities) / len(similarities)
        if all_noncommittal:
            score *= 0.0
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"mean cosine over {len(questions)} reverse questions",
            metadata={
                "questions": questions,
                "similarities": [round(s, 6) for s in similarities],
                "all_noncommittal": all_noncommittal,
            },
        )
```

两侧差异归纳如下。第一，问题生成来源不同：真实侧 LLM 按提示词造问题，mini 由 ScriptedJudge 脚本出队，缺省回退回答分句；第二，嵌入来源不同：真实侧走配置的 embedding 模型，mini 走 HashEmbedding 哈希向量，向量维度由实例决定；第三，含糊判定口径不同：真实侧由 LLM 输出 noncommittal 标记，mini 用词表命中。本版本未找到独立的 NonLLM AnswerRelevancy 实现；strictness 的合法区间在真实侧是建议性理想区间，mini 只在构造期校验正数。

真实侧 `_ascore` 先按 strictness 批量取反向问题，再逐条嵌入比对；问题生成调用与相似度计算之间没有重试到问题列表的回路，解析失败的问题在聚合时被纳入空串判定。mini 的对应实现把问题生成替换成脚本出队，嵌入比对复用同一套余弦函数；两者在结果模型上都保留逐条相似度，便于排查是哪一条反向问题拉低了均值。strictness 越大，批量生成的问题越多，评测成本随 LLM 调用次数线性上升，这一点在生产配置时需要与方差要求一起权衡。

工程上，相关性指标适合与忠实度指标组成最小生成侧监控组合：前者拦截跑题，后者拦截编造，两者都不要求真值，可以直接挂在版本回归流水线上。线上日志回灌时，先抽样人工标注一批问题作为回归集，再用相关性分数排序，优先复核低分样本；若低分集中在长回答或追问场景，再回过头调整提示词与回答长度约束。
### 四、动手验证

运行命令（在 `ragas_tutorial` 工程根目录）：

```
python3 demos/run_all.py --check --only demo_15_answer_relevancy
```

需要更新快照时使用：

```
python3 demos/run_all.py --update --only demo_15_answer_relevancy
```

对应快照 `outputs/expected/demo_15_answer_relevancy.txt`。15.1 段 strictness=3，4 条共享样本分数依次 `[0.899059, 0.92344, 0.859722, 0.960445]`，每条 metadata 含 3 条反向问题与对应 similarities；例如 sample_0 问题为「华南冷链专线连接哪两座城市？」等三条，similarities 为 `[0.915249, 1.0, 0.781929]`。

15.2 段对照 strictness=1 与 strictness=3：`strictness_1: [0.915249, 1.0, 1.0, 1.0]`，`strictness_3: [0.899059, 0.92344, 0.859722, 0.960445]`；问题条数越少，单条相似度对均值的拉动越强。15.3 段 noncommittal 样本：`score: 0.0`、`all_noncommittal: true`，三条问题均为「我不知道这个问题的答案」，对应分数乘 0 而非 NaN。15.4 段 strictness=0 构造即抛 `ValidationError: strictness must be positive`，code 为 `validation_error`。15.5 段批量聚合 `aggregate: {"answer_relevancy": 0.910667}`。

需要记录的嵌入口径：该聚合基于 `make_embeddings()` 提供的 64 维 HashEmbedding；与第 16 章默认 32 维嵌入算出的分数，绝对值不可跨维度直接比较。

读快照时可以对照 similarities 看单条问题的拉动：样本 0 三条相似度为 `[0.915249, 1.0, 0.781929]`，均值受最低一条拉低；strictness 降到 1 时，样本 0 只取第一条问题，分数升到 `0.915249`，其余样本在单条问题下达到 1.0。条数对照说明反向问题抽样方式会影响方差，固定 strictness 是跨批次比较的前提。noncommittal 样本的三条问题全部命中词表，`all_noncommittal` 置真，分数为 0.0 而非 NaN；若把 judge 脚本改成只返回空串，才会进入全空问题的 NaN 分支。批量聚合 0.910667 是四条样本相关性均值，同一批样本换用不同嵌入模型或不同 strictness，均值会随之变化，回归对比时必须固定嵌入实例与问题条数。

### 五、自测题与答案

1. Answer Relevancy 的评估思路是什么？必选列有哪些？
答：由回答反推问题，再算反向问题与原问题的语义相似度均值；必选列为 `user_input` 与 `response`（`src/ragas/metrics/_answer_relevance.py#L64-L94`，mini 对应 `mini_ragas/metrics_generation.py#L68-L69`）。

2. strictness 的默认值是多少？传 0 时抛什么异常与文案？
答：默认 `config.DEFAULT_STRICTNESS=3`（真实侧 docstring 理想区间 3 到 5）；`strictness=0` 抛 `ValidationError: strictness must be positive`（快照 `demo_15_answer_relevancy.txt` 15.4 段，源码 `mini_ragas/metrics_generation.py#L78-L79`）。

3. 全部反向问题含糊时分数记什么？什么情况才记 NaN？
答：全部命中 noncommittal 词表时分数乘以 0.0，得 0.0；只有反向问题列表全空才返回 NaN，reason 为 `"no reverse questions"`（`mini_ragas/metrics_generation.py#L101-L104`，快照 15.3 段）。

4. 4 条共享样本在 strictness=3 下的分数与批量聚合值是多少？
答：逐样本 `[0.899059, 0.92344, 0.859722, 0.960445]`，聚合 `answer_relevancy=0.910667`（快照 15.1 与 15.5 段）。

5. 真实侧与 mini 侧在问题生成和嵌入上的差异是什么？本版本是否存在 NonLLM 版 AnswerRelevancy？
答：真实侧由 LLM 生成问题、配置 embedding 模型算余弦，mini 由 ScriptedJudge 出队问题、HashEmbedding 哈希向量算余弦；本版本未找到独立的 NonLLM ResponseRelevance 实现（`src/ragas/metrics/_answer_relevance.py#L137-L151`）。

## 第 16 章 Answer Correctness：事实与语义对真值

### 一、本章目标与前置

读完本章你应当能够：说清 Answer Correctness 把回答与真值比对拆成事实性分量与语义分量的加权结构；解释 weights 的顺序、默认值与语义权重为 0 时的嵌入装配分支；掌握 tp/fp/fn 到 F1 的事实性计算，以及语义相似度随嵌入模型与维度变化的口径边界；区分它与 Faithfulness 在是否接收 reference 上的本质差别。

前置知识：第 14 章讲过 claim 拆分与证据支持率，第 15 章讲过余弦相似度与嵌入注入；本章指标同时需要 `reference` 真值字段，列契约与前两章不同。需要先建立的认知是，Correctness 回答「答案对不对」，事实性分量看覆盖了哪些真值 claim、混入了哪些错误 claim，语义分量看回答与真值在表述上的接近程度；两个分量由 weights 折合成最终分。

本章刻意不展开真值标注规范、相似度模型对比与答案风格偏好；本章聚焦指标契约：事实计数怎么来、语义相似怎么算、权重怎么配、嵌入维度口径怎么记录。放到成本工程场景里看，Correctness 适合在有标准答案的固定问答上回归，例如政策条款、产品参数、流程步骤；缺少真值时应回到 Faithfulness 与 Relevancy，不能用 Correctness 替代。

三个生成侧指标的分工可以这样记：Relevancy 约束回答是否围着问题转，Faithfulness 约束回答是否被证据支持，Correctness 约束回答与真值的吻合程度。Relevancy 与 Faithfulness 都不依赖人工真值，可作用于线上日志；Correctness 必须有 reference，样本成本更高，通常用于固定测试集与版本回归。一条回答可能既跑题又有误，Correctness 会同时在语义分量上扣分，但定位原因时仍需回到前两个指标拆分。

事实性分量与语义分量回答的是两种不同偏差：事实性看命题覆盖与混入，回答漏掉真值命题记漏答，加入真值没有的命题记错误；语义分量看表述接近程度，两条事实一致的回答，措辞、语序、详略不同会在余弦上拉开差距。weights 决定最终偏向：偏事实核查时提高事实性权重，偏表述自然度时提高语义权重；权重选择应在测试集上对照两类错误样本确定，而不是凭直觉取默认。

真值样本的获取成本决定了 Correctness 的使用边界：固定问答库、政策解读、参数咨询这类有标准答案的场景，可以先沉淀一批带 reference 的回归集；开放咨询类问题难以确定唯一真值，强行标注会引入标注者分歧，更适合用 Faithfulness 与 Relevancy 监控。reference 质量直接影响事实性分量：真值命题遗漏或表述模糊，会把回答中的正确命题误判为 FP，因此回归集建立阶段应先核对真值本身。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| factuality（事实性） | response 与 reference 的 claim 级 TP/FP/FN 算出的 F1 | `mini_ragas/metrics_generation.py` |
| semantic（语义相似） | 回答向量与真值向量的余弦相似度 | `mini_ragas/metrics_generation.py` |
| weights | (factuality, semantic) 权重对，默认 (0.75, 0.25)，顺序不可对调 | `mini_ragas/config.py` |
| TP/FP/FN | 真值 claim 在回答中命中为 TP，回答多出为 FP，漏答为 FN | `mini_ragas/metrics_generation.py` |
| AnswerSimilarity | 真实侧语义相似度组件，embeddings 缺失且权重非零时必须装配 | `src/ragas/metrics/_answer_correctness.py` |
| beta | F-beta 的 beta 参数，默认 1.0；β>1 偏召回、β<1 偏精确 | `src/ragas/metrics/_answer_correctness.py` |
| 嵌入维度口径 | mini 哈希向量维度固定，跨维度分数绝对值不可直接比较 | `mini_ragas/judge.py` |

### 三、真实源码逐段讲解

真实侧 `AnswerCorrectness` 同时继承 `MetricWithLLM`、`MetricWithEmbeddings` 与 `SingleTurnMetric`，name 为 `"answer_correctness"`，必选列是 `user_input`、`response`、`reference`，输出类型 CONTINUOUS；`weights` 默认 `[0.75, 0.25]`，docstring 注明第一权重对应事实性、第二权重对应语义相似度，`beta=1.0`，`max_retries=1`。分类契约把真值与回答的语句分成 TP、FP、FN 三组，每条带 statement 与 reason。

语句拆分在分类之前完成：response 与 reference 分别经语句生成提示词拆成命题列表，再由正确性分类提示词逐条比对；TP 表示真值命题在回答中出现，FP 表示回答多出真值没有的命题，FN 表示真值命题在回答中遗漏。分类结果是结构化列表，`_compute_statement_presence` 不重新做语义判断，只取三个列表长度交 F-beta 计算，分类理由保留在结果明细里供回溯。

**`src/ragas/metrics/_answer_correctness.py · 第 141–171 行`（真实源码）**

```python
class AnswerCorrectness(MetricWithLLM, MetricWithEmbeddings, SingleTurnMetric):
    """
    Measures answer correctness compared to ground truth as a combination of
    factuality and semantic similarity.

    Attributes
    ----------
    name: string
        The name of the metrics
    weights:
        a list of two weights corresponding to factuality and semantic similarity
        Defaults [0.75, 0.25]
    answer_similarity:
        The AnswerSimilarity object
    """

    name: str = "answer_correctness"
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.SINGLE_TURN: {"user_input", "response", "reference"}
        }
    )
    output_type = MetricOutputType.CONTINUOUS
    correctness_prompt: PydanticPrompt = field(default_factory=CorrectnessClassifier)
    statement_generator_prompt: PydanticPrompt = field(
        default_factory=StatementGeneratorPrompt
    )
    weights: list[float] = field(default_factory=lambda: [0.75, 0.25])
    beta: float = 1.0
    answer_similarity: t.Optional[AnswerSimilarity] = None
    max_retries: int = 1
```

构造期校验在 `__post_init__`：weights 必须恰为两项、不全为 0、全部非负；beta 必须为 float。`_ascore` 先分别拆分 response 与 reference 语句，交由正确性分类提示词输出 TP/FP/FN 列表，`_compute_statement_presence` 直接取三个列表长度交 `fbeta_score` 算事实性分；回答与真值语句都为空时记边界分支。语义分支按权重决定：`weights[1] == 0` 时相似度置 0.0，否则断言 AnswerSimilarity 已装配；最终用 `np.average([f1, similarity], weights=self.weights)` 加权。

**`src/ragas/metrics/_answer_correctness.py · 第 223–269 行`（真实源码）**

```python
    async def _ascore(self, row: t.Dict, callbacks: Callbacks) -> float:
        assert self.llm is not None, "LLM must be set"

        # extract the statements from the answer and the ground truth
        question = row["user_input"]
        statements: t.Dict[str, t.List[str]] = {}
        for item in ["response", "reference"]:
            statements_x = await self._create_simplified_statements(
                question, row[item], callbacks
            )
            statements_x = statements_x.statements
            statements[item] = statements_x

        if not all([val == [] for val in statements.values()]):
            ground_truth = [statement for statement in statements["reference"]]
            answer = [statement for statement in statements["response"]]
            answers = await self.correctness_prompt.generate(
                llm=self.llm,
                data=QuestionAnswerGroundTruth(
                    question=question,
                    answer=answer,
                    ground_truth=ground_truth,
                ),
                callbacks=callbacks,
            )
            if answers is None:
                return np.nan

            f1_score = self._compute_statement_presence(answers)
        else:
            f1_score = 1.0

        if self.weights[1] == 0:
            similarity_score = 0.0
        else:
            assert self.answer_similarity is not None, "AnswerSimilarity must be set"

            similarity_score = await self.answer_similarity.single_turn_ascore(
                SingleTurnSample(**row), callbacks=callbacks
            )

        score = np.average(
            [f1_score, similarity_score],
            weights=self.weights,
        )

        return float(score)
```

F-beta 的 beta 默认 1.0，即标准 F1；β 大于 1 时召回权重上升，适合漏答代价更高的场景，β 小于 1 时精确率权重上升，适合错误命题代价更高的场景。`_compute_statement_presence` 直接以列表长度作为计数，不做命题去重；若同一命题在回答中重复出现，会按重复条目计入 FP，这一口径在解读明细时需要留意。语义分支的 AnswerSimilarity 是独立相似度组件，装配时机与权重绑定：权重第二项为 0 时不构造相似度组件，避免无意义的嵌入依赖。

构造期校验在 `__post_init__` 完成：weights 必须恰为两项、不全为 0、全部非负；beta 必须为 float。这一校验把权重配置错误拦在指标初始化阶段，而不是等到打分时才暴露。

边界分支上，真实侧若 response 与 reference 拆出的命题列表都为空，事实性 F1 按 1.0 处理；分类提示词返回 None 时，整条结果记 NaN。mini 对应路径没有 LLM 解析失败对象，回答或真值为空时命题列表为空，事实计数按零命中计算，语义分支照常取余弦；两类空边界在快照里都通过固定样本覆盖，聚合时 NaN 按过滤口径处理。

mini 侧 `AnswerCorrectness` 继承 `SingleTurnMetric`，name 为 `"answer_correctness"`，必选列 `reference`、`response`。构造参数 `weights` 取 `config.DEFAULT_WEIGHTS=(0.75, 0.25)`；长度不为 2 时抛 `ValidationError("weights must be a (factuality, semantic) pair")`。嵌入装配分支与真实侧对齐：`weights[1] > 0` 时构造或接收 HashEmbedding，`weights[1] == 0` 时 `self.embeddings` 保持 None，不建嵌入模型。

计数口径上，mini 不调用分类模型，真值 claim 逐条与回答 claim 做 token 重合比对，命中计 TP；回答 claim 数减 TP 为 FP，真值 claim 数减 TP 为 FN。重合阈值复用 `DEFAULT_OVERLAP_THRESHOLD=0.5`，与 Faithfulness 同一套规则；命题之间的近义表述在词面口径下可能不命中，这是与真实侧 LLM 分类的主要差距。

**`mini_ragas/metrics_generation.py · 第 134–158 行`（mini 内核）**

```python
    def __init__(
        self,
        weights: tuple[float, float] = config.DEFAULT_WEIGHTS,
        judge: Optional[ScriptedJudge] = None,
        embeddings: Optional[HashEmbedding] = None,
        threshold: float = config.DEFAULT_OVERLAP_THRESHOLD,
    ) -> None:
        if len(weights) != 2:
            raise ValidationError("weights must be a (factuality, semantic) pair")
        self.weights = (float(weights[0]), float(weights[1]))
        self.judge = judge
        self.threshold = threshold
        self.embeddings: Optional[HashEmbedding] = None
        if self.weights[1] > 0:
            self.embeddings = embeddings or HashEmbedding()

    def _claim_counts(self, reference: str, response: str) -> tuple[int, int, int]:
        """tp/fp/fn：reference claim 在 response 命中为 tp，其余 response 为 fp，漏答为 fn。"""
        ref_claims = split_claims(reference)
        resp_tokens = [tokenize(c) for c in split_claims(response)]
        tp = 0
        for claim in ref_claims:
            if any(token_overlap_ratio(tokenize(claim), r) >= self.threshold for r in resp_tokens):
                tp += 1
        return tp, len(resp_tokens) - tp, len(ref_claims) - tp
```

事实计数在 `_claim_counts`：真值 claim 逐条与回答 claim 做重合比对，命中计 TP；回答 claim 数减 TP 为 FP，真值 claim 数减 TP 为 FN。`_factuality` 由 TP/FP/FN 算 F1：精度、召回任一为 0 时回退 0.0，否则取调和均值。`_score` 把事实性分与语义余弦按 weights 线性加权，metadata 保留 tp、fp、fn、factuality、semantic 与 weights，reason 写明计数与事实性分值。

语义分支在嵌入实例存在时计算参考与回答向量的余弦，嵌入为 None 时语义分量固定 0.0；最终分数是两个分量的线性加权，不是乘积。权重顺序在加权时按位置取用：第一项乘事实性，第二项乘语义，对调权重会改变两类偏差的惩罚力度，快照中的 weights 字段记录了每条样本实际使用的权重对。

与检索侧指标对照，Correctness 的 tp/fp/fn 是命题级计数，不是句子级或文档级：同一个命题在回答中被改写措辞，真实侧分类提示词负责识别等价，mini 的重合比对则按 token 集合判断。精度与召回任一为 0 时事实性回退 0.0，避免除零；F1 再与语义余弦按权重线性组合，组合结果夹在两个分量之间，不会超出 0 到 1 的区间。metadata 同时保留计数与两个分量，报告可以只展示最终分，也可以下钻到事实性与语义分别定位问题。

**`mini_ragas/metrics_generation.py · 第 160–188 行`（mini 内核）**

```python
    @staticmethod
    def _factuality(tp: int, fp: int, fn: int) -> float:
        """事实性 F1（tp/fp/fn 口径；全空返回 0）。"""
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        if precision + recall == 0.0:
            return 0.0
        return 2 * precision * recall / (precision + recall)

    def _score(self, sample: Sample) -> MetricResult:
        reference, response = sample.reference or "", sample.response or ""
        tp, fp, fn = self._claim_counts(reference, response)
        factuality = self._factuality(tp, fp, fn)
        semantic = (
            cosine(self.embeddings.embed_query(reference), self.embeddings.embed_query(response))
            if self.embeddings is not None else 0.0
        )
        score = self.weights[0] * factuality + self.weights[1] * semantic
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"tp={tp}, fp={fp}, fn={fn}; factuality={round(factuality, 6)}",
            metadata={
                "tp": tp, "fp": fp, "fn": fn,
                "factuality": round(factuality, 6),
                "semantic": round(semantic, 6),
                "weights": list(self.weights),
            },
        )
```

两侧差异归纳如下。第一，分类机制不同：真实侧 LLM 判 TP/FP/FN 并给理由，mini 按 token 重合阈值计数；第二，语义嵌入不同：真实侧 AnswerSimilarity 接配置 embedding，mini 用 HashEmbedding；第三，权重校验文案不同：真实侧为 ValueError 且要求权重非负、不全为 0，mini 只校验长度为 2。本版本未找到独立的 NonLLM AnswerCorrectness 实现。

落地时需要注意，Correctness 分数对嵌入模型敏感：语义分量的余弦随向量空间变化，同一批回答换用不同嵌入模型，语义分与最终加权分都会改变。因此评测报告必须记录嵌入来源、维度与权重配置；跨版本回归对比时，应保证同一套嵌入与权重，否则分数差不能归因于模型回答质量。mini 的哈希向量只用于演示加权流程，不代表真实嵌入空间下的语义距离。

在评测组合里，Correctness 通常放在固定回归集上使用：先确认参考真值准确，再按业务调整 weights；事实性偏离严重的场景把权重第一项抬高，表述自然度优先的场景再平衡第二项。指标输出的 tp/fp/fn 明细可以直接转成失败样本清单，逐条核对是漏答、多答还是措辞差异，再决定是改生成约束还是补检索证据。整套评测在没有真值的样本上不输出正确性结论，回归集与真值需同步维护。

Correctness 与 Faithfulness 的分工要在评测体系里写清：Faithfulness 只看回答是否被检索证据支持，允许回答保守；Correctness 对照参考真值判断事实对错，答案遗漏关键事实会被记为漏答。两者同时上报时，高分且事实正确才是质量稳定的样本；支持率高但正确性低，通常说明回答照着证据复述却答非所问，应回到检索问题与生成提示词排查。

### 四、动手验证

运行命令（在 `ragas_tutorial` 工程根目录）：

```
python3 demos/run_all.py --check --only demo_16_answer_correctness
```

需要更新快照时使用：

```
python3 demos/run_all.py --update --only demo_16_answer_correctness
```

对应快照 `outputs/expected/demo_16_answer_correctness.txt`。16.1 段默认 weights `(0.75, 0.25)`：`sample_0` 与 `sample_1` 均为 1.0；`sample_2` score `0.729312`，tp=1、fp=1、fn=0，factuality `0.666667`，semantic `0.917249`；`sample_3` score `0.098821`，tp=0、fp=1、fn=1，factuality `0.0`，semantic `0.395285`。

16.2 段 weights `(1.0, 0.0)`：`embeddings_is_none: true`，只算事实性；sample_2 为 `0.666667`，sample_3 为 `0.0`。16.3 段对比 weights `(0.5, 0.5)`：sample_2 balanced `0.791958`、default `0.729312`、gap `-0.062646`；sample_3 balanced `0.197642`、default `0.098821`、gap `-0.098821`。16.4 段 weights 长度非法抛 `ValidationError: weights must be a (factuality, semantic) pair`，code `validation_error`。16.5 段批量聚合 `aggregate: {"answer_correctness": 0.707033}`，逐样本序列 `[1.0, 1.0, 0.729312, 0.098821]`。

必须写明的维度口径：demo_16 的 `evaluate` 未传 embeddings，指标自建默认 HashEmbedding，维度为 32；上述 semantic 分量与 0.707033 聚合值都基于 32 维，与第 15 章 64 维 HashEmbedding 算出的 0.910667 绝对值不可跨维度比较。主控另用 64 维 `make_embeddings()` 复算同一数据集，聚合为 0.698657，该数值是 64 维复算结果，不能与 32 维快照混读。

读快照时可按分量拆样本：样本 2 事实性 `0.666667` 来自一真一错两条命题，语义 `0.917249` 较高，加权后 0.729312；样本 3 事实性为 0，语义仅 `0.395285`，加权后 0.098821。weights `(0.5, 0.5)` 对比默认权重，两条偏差样本的分数都向语义分量一侧回抬，gap 为负说明默认配置对事实性偏离惩罚更重。权重为 `(1.0, 0.0)` 时语义分量整体退出，样本 3 直接落到 0.0，嵌入实例也不构造。

### 五、自测题与答案

1. Answer Correctness 的两个分量分别是什么？weights 的顺序与默认值是什么？
答：事实性分量（TP/FP/FN 的 F1）与语义相似分量（回答对真值的余弦）；weights 顺序为 `(factuality, semantic)`，默认 `(0.75, 0.25)`，不可对调（`src/ragas/metrics/_answer_correctness.py#L168-L177`，`mini_ragas/config.py#L69`）。

2. weights[1] 为 0 时嵌入模型如何装配？长度非法时抛什么？
答：语义权重为 0 时不构造 embedding，mini 中 `self.embeddings is None`（快照 `embeddings_is_none: true`）；weights 长度不为 2 抛 `ValidationError: weights must be a (factuality, semantic) pair`（`mini_ragas/metrics_generation.py#L141-L142`）。

3. sample_2 与 sample_3 在默认权重下的 score、factuality、semantic 各是多少？
答：sample_2 score `0.729312`、factuality `0.666667`、semantic `0.917249`（tp=1、fp=1、fn=0）；sample_3 score `0.098821`、factuality `0.0`、semantic `0.395285`（tp=0、fp=1、fn=1），快照 `demo_16_answer_correctness.txt` 16.1 段。

4. 批量聚合值是多少？为什么不能与第 15 章的相关性聚合值直接比大小？
答：聚合 `answer_correctness=0.707033`；本批走默认 32 维 HashEmbedding，第 15 章走 64 维嵌入，嵌入维度不同导致余弦绝对值不可跨维度比较（快照 16.5 段；`mini_ragas/config.py#L77` 默认维度 32）。

5. 本版本是否存在 NonLLM 版 AnswerCorrectness？真实侧 beta 参数的含义是什么？
答：未找到独立的 NonLLM AnswerCorrectness 实现；beta 默认 1.0，β>1 偏重召回、β<1 偏重精确（`src/ragas/metrics/_answer_correctness.py#L173-L186`）。

## 第 17 章 自定义指标：AspectCritic 与 DiscreteMetric

### 一、本章目标与前置

读完本章你应当能够：说清真实侧离散档指标、方面评审与细则指标三类自定义指标的契约；解释 DiscreteMetric 取值域、首档计分规则与 mini 容错归档口径；描述 AspectCritic 的 definition 注入、strictness 多数表决与二值输出；掌握在 mini 侧继承 SingleTurnMetric 声明 name、required_columns 并覆写 `_score`，让自定义指标直接进 `evaluate` 的接法。

前置知识：第 3 章讲过 MetricResult 结构，第 4 章讲过 judge 配置，第 14 章讲过单轮指标基类的列校验流程。本章指标族承接同一基类体系：自定义指标本质上是把业务评审口径固化成 `_score` 实现，基类负责类型校验、必选列校验与结果名回填。需要先建立的认知是，RAGAS 内置指标覆盖通用幻觉、相关性、正确性，但业务场景常需要「语气是否得体」「报价是否完整」这类自定义方面；自定义指标的接入边界由 required_columns 与输出类型划定，而不是另起一套评测框架。

本章刻意不展开提示词模板注册、多轮评审与指标编排；本章聚焦指标接口：三类内置自定义指标的参数与计分、子类化最小实现、真实侧校验器选择。放到成本工程场景里看，方面评审可用于检查回答是否覆盖成本要素（材料、工时、物流、税费），细则指标可按报价等级分档，离散档指标可做 pass/fail 准入。

内置指标覆盖的是通用幻觉、相关性与正确性，业务场景里的评审口径往往更具体：回答是否给出了可执行的动作、报价是否包含必要前提、表述是否与部门术语一致。这些口径无法穷举成固定指标，RAGAS 的做法是把评审标准写成 definition 或 rubric，交给指标类按同一套基类流程打分；自定义指标与内置指标在评测入口上地位相同，都经过类型校验、列校验与结果装配。

理解自定义指标的关键是分清三层：基类负责样本类型、必选列与结果名回填，指标类负责评审口径与计分，judge 负责把口径变成可读判定。新增指标不需要改动评测框架，只需声明它读取哪些列、输出什么类型，再把判定逻辑写进 `_score`；需要外部模型或嵌入时，由评测入口统一注入，指标实例不自行构造客户端。

三类指标对应三种评审产出形态：DiscreteMetric 输出固定档位标签，适合准入、分级这类离散结论；AspectCritic 输出二值评判，适合单一方面是否达标；RubricsScore 按细则多档匹配，适合评分表式的分级评审。输出类型在类体上声明为 BINARY、DISCRETE 或 CONTINUOUS，结果装配与报告渲染按这一类型区分，自定义指标应与评审口径选择一致的类型，避免把档位标签误当连续分聚合。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| DiscreteMetric | 输出限定在 allowed_values 取值域内的档位指标，默认 pass/fail | `mini_ragas/metrics_custom.py` |
| allowed_values | 合法档位字符串列表，第一档记 1.0，其余记 0.0 | `mini_ragas/metrics_custom.py` |
| AspectCritic | 按 definition 描述的方面给出二值评判的评审指标，strictness 默认 1 | `src/ragas/metrics/_aspect_critic.py` |
| RubricsScore | 按 rubric 键分档匹配回答的细则指标，档位来自 rubrics 字段或构造参数 | `mini_ragas/metrics_custom.py` |
| 多数表决 | 真实侧 strictness>1 时对多次 verdict 取多数票；mini 为任一正向即通过 | `src/ragas/metrics/_aspect_critic.py` |
| 自定义指标 | 覆写 name/required_columns 与 _score 的 SingleTurnMetric 子类，可直接进 evaluate | `mini_ragas/metrics_base.py` |
| DiscreteValidator | 真实侧按取值域类型选择校验器：list 离散、tuple/range 数值、int 排序 | `src/ragas/metrics/validators.py` |

### 三、真实源码逐段讲解

真实侧 `DiscreteMetric` 继承 `SimpleLLMMetric` 与 `DiscreteValidator`，`allowed_values` 默认 `["pass", "fail"]`；构造期用取值域生成结构化响应模型的 value 字段，LLM 输出必须落在档位内。取值域类型决定校验器：list 走离散校验、tuple 或 range 走数值校验、int 走排序校验；输出既含档位标签，也含归一后的分数。

结构化响应模型在构造期由 allowed_values 动态生成，value 字段被约束为取值域内的字面量；LLM 返回档位文本后，校验器先做值域检查再换算分数。离散档指标的输出类型对应 DISCRETE，与连续分、二值分并列；档位标签进入结果明细，分数按档位位置归一，首档与其余档位的计分规则由指标实现给定。

**`src/ragas/metrics/discrete.py · 第 19–62 行`（真实源码）**

```python
class DiscreteMetric(SimpleLLMMetric, DiscreteValidator):
    """
    Metric for categorical/discrete evaluations with predefined allowed values.

    This class is used for metrics that output categorical values like
    "pass/fail", "good/bad/excellent", or custom discrete categories.
    Uses the instructor library for structured LLM outputs.

    Attributes
    ----------
    allowed_values : List[str]
        List of allowed categorical values the metric can output.
        Default is ["pass", "fail"].
    prompt : Optional[Union[str, Prompt]]
        The prompt template for the metric. Should contain placeholders for
        evaluation inputs that will be formatted at runtime.

    Examples
    --------
    >>> from ragas.metrics import DiscreteMetric
    >>> from ragas.llms import llm_factory
    >>> from openai import OpenAI
    >>>
    >>> # Create an LLM instance
    >>> client = OpenAI(api_key="your-api-key")
    >>> llm = llm_factory("gpt-4o-mini", client=client)
    >>>
    >>> # Create a custom discrete metric
    >>> metric = DiscreteMetric(
    ...     name="quality_check",
    ...     prompt="Check the quality of the response: {response}. Return 'excellent', 'good', or 'poor'.",
    ...     allowed_values=["excellent", "good", "poor"]
    ... )
    >>>
    >>> # Score with the metric
    >>> result = metric.score(
    ...     llm=llm,
    ...     response="This is a great response!"
    ... )
    >>> print(result.value)  # Output: "excellent" or similar
    """

    allowed_values: t.List[str] = field(default_factory=lambda: ["pass", "fail"])

```

`AspectCritic` 同时支持单轮与多轮，构造参数含 name、definition、llm、required_columns、output_type（默认 BINARY）、提示词与 strictness（默认 1）；默认必选列全部带 `:optional` 后缀，在基类 property 层剥离。definition 文本被注入单轮与多轮提示词的指令；strictness 为偶数时加 1 保证奇数票避免平票，strictness>1 时用 Counter 对多次 verdict 多数表决，否则取首个响应 verdict。

**`src/ragas/metrics/_aspect_critic.py · 第 75–122 行`（真实源码）**

```python
class AspectCritic(MetricWithLLM, SingleTurnMetric, MultiTurnMetric):
    """
    Judges the submission to give binary results using the criteria specified
    in the metric definition.

    Attributes
    ----------
    name: str
        name of the metrics
    definition: str
        criteria to judge the submission, example "Is the submission spreading
        fake information?"
    strictness: int
        The number of times self consistency checks is made. Final judgement is
        made using majority vote.
    """

    def __init__(
        self,
        name: str,
        definition: str,
        llm: t.Optional[BaseRagasLLM] = None,
        required_columns: t.Optional[t.Dict[MetricType, t.Set[str]]] = None,
        output_type: t.Optional[MetricOutputType] = MetricOutputType.BINARY,
        single_turn_prompt: t.Optional[PydanticPrompt] = None,
        multi_turn_prompt: t.Optional[PydanticPrompt] = None,
        strictness: int = 1,
        max_retries: int = 1,
    ):
        self._required_columns = required_columns or {
            MetricType.SINGLE_TURN: {
                "user_input:optional",
                "response:optional",
                "retrieved_contexts:optional",
                "reference:optional",
                "reference_contexts:optional",
            },
            MetricType.MULTI_TURN: {
                "user_input:optional",
                "reference:optional",
            },
        }
        super().__init__(
            name=name,
            _required_columns=self._required_columns,
            llm=llm,
            output_type=output_type,
        )
```

AspectCritic 的默认必选列全部带 `:optional` 后缀，这些后缀在基类 property 层剥离，不进入实际列校验；也就是说方面评审不强制要求问题、上下文或真值，评审对象由 definition 与提示词决定。真实侧预置了五个方面：harmfulness、maliciousness、coherence、correctness、conciseness，汇总进支持方面表；自定义方面通过构造参数 definition 传入，文本直接拼入评审指令。strictness 控制自一致性重复次数，偶数票平票时加一票偏向多数，多次判定用 Counter 取众数。

同一家族还有 `SimpleCriteriaScore` 与细则指标：前者输出带理由的整数分，strictness 默认 1，必选列同样默认全 optional；后者以 rubric 键值对把评审细则拼入提示词，档位由细则定义。校验器选择不只服务于离散指标：数值型取值域走数值校验，排序型走排序校验，指标基类按 allowed_values 的类型分派，新增指标时不需要自己写值域检查。

mini 侧 `DiscreteMetric` 继承 `SingleTurnMetric`，name 为 `"discrete_metric"`，必选列 `response`，输出类型 DISCRETE。构造期校验：`allowed_values` 为空抛 `ValidationError("allowed_values must not be empty")`；档位归一为元组。`_verdict` 优先取 judge 脚本，缺省读样本 response 文本；`_score` 把判定文本转小写后比对取值域。

判定取值分两路：judge 存在时按 `(role="discrete", key=self.name)` 取脚本档位；缺省时把样本指定列的文本去空白转小写作为判定。档位与取值域比对成功后，首档记 1.0，其余记 0.0；reason 与 metadata 都带上最终档位与完整取值域，便于复核归类是否正确。

**`mini_ragas/metrics_custom.py · 第 26–69 行`（mini 内核）**

```python
class DiscreteMetric(SingleTurnMetric):
    """离散档指标：输出限定在 ``allowed_values`` 取值域内。

    Args:
        allowed_values: 合法档位，默认 ``("pass", "fail")``；第一档记 1.0，
            其余记 0.0。
        judge: 脚本化判定器。
        column: 缺省判定时读取的样本列名。
    """

    name = "discrete_metric"
    required_columns = ("response",)
    output_type = MetricOutputType.DISCRETE

    def __init__(
        self,
        allowed_values: Sequence[str] = ("pass", "fail"),
        judge: Optional[ScriptedJudge] = None,
        column: str = "response",
    ) -> None:
        if not allowed_values:
            raise ValidationError("allowed_values must not be empty")
        self.allowed_values: Tuple[str, ...] = tuple(str(v) for v in allowed_values)
        self.judge = judge
        self.column = column

    def _verdict(self, sample: Sample) -> str:
        if self.judge is not None:
            return self.judge.generate(role="discrete", key=self.name, prompt=sample.response or "")
        raw = sample.get(self.column)
        return str(raw or "").strip().lower()

    def _score(self, sample: Sample) -> MetricResult:
        verdict = self._verdict(sample).lower()
        if verdict not in self.allowed_values:
            # 未命中合法档位：归到最后一档（mini 容错口径，理由注明）。
            verdict = self.allowed_values[-1]
        score = 1.0 if verdict == self.allowed_values[0] else 0.0
        return MetricResult(
            name=self.name,
            score=score,
            reason=f"verdict={verdict!r}",
            metadata={"verdict": verdict, "allowed_values": list(self.allowed_values)},
        )
```

需要如实登记 mini 的容错口径：判定文本未命中合法档位时，mini 兜底归到最后一档，再按「是否等于第一档」记 1.0 或 0.0；真实侧 DiscreteValidator 会拦截非法档位，mini 这一归并是教学简化，不代表真实校验行为。`AspectCritic` 与 `RubricsScore` 在 mini 侧同样继承 `SingleTurnMetric`：AspectCritic 的 definition 存入 metadata，strictness 次判定取 judge 脚本，正向词集合含 good、pass、true、1、yes、1.0；RubricsScore 档位来自样本 rubrics 字段或构造 rubric，未命中档位同样兜底归最后一档，首档记 1.0。

AspectCritic 的 mini 实现按 strictness 次数循环取判定，任一命中正向词集合即记通过，不做真实侧那样的多数表决；strictness 大于 1 时多次脚本判定在 mini 里等价于重复取数，结果集合原样进入 metadata。RubricsScore 的档位顺序即 rubric 字典键的顺序，第一档对应满分；样本未带 rubrics 字段时回退构造参数 rubric，两者都缺省时档位列表只含 `unspecified`。

**`mini_ragas/metrics_custom.py · 第 72–117 行`（mini 内核）**

```python
class AspectCritic(SingleTurnMetric):
    """方面评审：按定义的方面（definition）给出二值评判。

    Args:
        definition: 评审方面描述（如「事实一致性」「语气得体」）。
        strictness: 自一致性重复次数，默认 1（真实侧口径，不是 3）。
        judge: 脚本化判定器。
    """

    name = "aspect_critic"
    required_columns = ("response",)
    output_type = MetricOutputType.BINARY

    def __init__(
        self,
        definition: str,
        strictness: int = 1,
        judge: Optional[ScriptedJudge] = None,
    ) -> None:
        if strictness <= 0:
            raise ValidationError("strictness must be positive")
        self.definition = definition
        self.strictness = strictness
        self.judge = judge

    def _score(self, sample: Sample) -> MetricResult:
        verdicts = []
        for index in range(self.strictness):
            if self.judge is not None:
                verdicts.append(
                    self.judge.generate(
                        role="aspect_critic",
                        key=f"{self.name}-{index}",
                        prompt=sample.response or "",
                    ).strip().lower()
                )
            else:
                verdicts.append("good" if sample.response else "bad")
        positive = {"good", "pass", "true", "1", "yes", "1.0"}
        score = 1.0 if any(v in positive for v in verdicts) else 0.0
        return MetricResult(
            name=self.name,
            score=score,
            reason=f"aspect={self.definition!r}, verdicts={verdicts}",
            metadata={"definition": self.definition, "verdicts": verdicts},
        )
```

自定义指标的最小实现接口在基类。`Metric` 只把 `name` 作为 dataclass 字段，`required_columns`、`output_type`、`metric_type` 是不带类型注解的类属性，子类直接覆写类属性即可，不会被基类生成的 `__init__` 重置；`score` 入口依次做样本类型校验、必选列校验，再调子类 `_score`，结果为空名时回填指标名。

子类化时只需要补三件事：给指标一个 snake_case 名字，声明读取哪些必选列，在 `_score` 里返回 `MetricResult`。需要额外参数时在自己的 `__init__` 里接收并存到实例属性；不需要外部模型时，`_score` 直接做规则计算。评测入口既接受指标实例，也接受注册表中的指标名；自定义实例直接传入 `metrics` 列表即可被执行，不要求提前登记到工厂表。

demo 里的 `KeyTermCoverage` 是这套接口的最小样例：实体集合从 user_input 抽取，回答 token 集合与关键实体取交集，覆盖率为交集数除以实体数；返回结果带 covered 明细与总数。它不持有 judge 与 embedding，计算完全确定性；基类在 `score` 入口先校验样本是单轮类型，再检查 user_input 与 response 两列齐全，最后才调用覆盖率计算。这一结构与真实侧自定义指标的接入位置一致：评审逻辑收在指标类，框架只负责调度与装配。

把业务指标接入评测前，建议先在十余条人工标注样本上核对分类边界：离散档指标先确认档位命名与业务结论一一对应，方面评审先确认定义文本不夹带其他维度，细则指标先确认档位顺序与分值方向一致。指标名、必选列与输出类型应在评审文档里登记，避免多个自定义指标同名冲突；聚合时按输出类型区分渲染，二值与离散档不参与连续分均值报告。指标实例随评测批次传入即可，不需要修改注册表或评测入口代码。

自定义指标与内置指标在同一套调度流程里执行：评测入口先解析指标名或实例，校验样本必选列，再调用各自 `_score`；自定义指标返回的 `MetricResult` 与内置结果同构，分数、reason、metadata 一并进入结果表。因此自定义指标可以直接挂到批量回归与门禁流程里，报告口径与内置指标保持一致；接入时重点核对的是判定边界，而不是框架适配。

**`mini_ragas/metrics_base.py · 第 45–63 行`（mini 内核）**

```python
@dataclass
class Metric:
    """指标基类：声明指标名、必选列与输出类型，提供校验后的打分入口。

    Attributes:
        name: 指标名（snake_case；缺省由类名转换）。
        required_columns: 必选列名元组。
        output_type: 输出类型，默认 continuous。
    """

    name: str = ""

    # 下面三项是类属性式声明（不带类型注解，不进 dataclass 字段列表），
    # 子类直接覆写类属性即可，不会被基类生成的 __init__ 覆盖。
    required_columns = ()
    output_type = MetricOutputType.CONTINUOUS

    #: 适配的样本轮次（子类覆写）。
    metric_type = MetricType.SINGLE_TURN
```

### 四、动手验证

运行命令（在 `ragas_tutorial` 工程根目录）：

```
python3 demos/run_all.py --check --only demo_17_custom_metrics
```

需要更新快照时使用：

```
python3 demos/run_all.py --update --only demo_17_custom_metrics
```

对应快照 `outputs/expected/demo_17_custom_metrics.txt`。17.1 段 DiscreteMetric：`allowed_values: ["pass", "fail"]`、`output_type: "discrete"`；verdict_pass 为 `{"reason": "verdict='pass'", "score": 1.0}`，verdict_fail 为 `{"reason": "verdict='fail'", "score": 0.0}`；空取值域抛 `ValidationError: allowed_values must not be empty`。

17.2 段 AspectCritic（definition 为「事实一致性」）：good 样本 `score: 1.0`，reason `aspect='事实一致性', verdicts=['pass']`；bad 样本 `score: 0.0`，verdicts `['fail']`。17.3 段 RubricsScore 档位 `{"5": "完全正确", "1": "完全错误"}`，命中 level `"5"`，`score: 1.0`，metadata 含 `level: "5"`、`levels: ["5", "1"]`。

17.4 段自定义 `KeyTermCoverage`：契约 `{"name": "key_term_coverage", "output_type": "continuous", "required_columns": ["user_input", "response"]}`；批量聚合 `key_term_coverage=0.556109`，sample_0 为 `0.470588`。该子类只声明 name 与 required_columns 并覆写 `_score`，未写 `__init__`，基类类属性覆写直接生效。

读快照时，离散档与方面评审的分数都是二值化结果：pass 或首档记 1.0，其余记 0.0，metadata 保留原始档位与判定理由；细则指标的档位来自 rubric 键顺序，快照里 levels 字段列出全部档位，level 字段记录命中项。自定义指标的聚合与内置指标走同一套均值流程，NaN 过滤口径一致；把业务指标接入回归集时，应先在少量样本上核对档位判定是否符合业务预期，再纳入批量评测。

### 五、自测题与答案

1. DiscreteMetric 的默认取值域是什么？首档与其余档位分别记多少分？
答：默认 `allowed_values=("pass", "fail")`；第一档记 1.0，其余档位记 0.0（`mini_ragas/metrics_custom.py#L42-L43`、`L63`；快照 17.1 段）。

2. mini 中未命中取值域的判定如何处理？构造期什么情况才抛 ValidationError？
答：未命中档位兜底归到最后一档（容错口径，真实侧 DiscreteValidator 会拦截）；只有 `allowed_values` 为空时构造期抛 `ValidationError: allowed_values must not be empty`（`mini_ragas/metrics_custom.py#L46-L47`、`L60-L62`，快照 17.1 段）。

3. AspectCritic 的 strictness 默认值是多少？真实侧多次判定如何聚合？
答：strictness 默认 1；strictness>1 时用 Counter 多数表决，strictness 为偶数时加 1 保证奇数票（`src/ragas/metrics/_aspect_critic.py#L101-L138`；mini 为任一正向即通过，`mini_ragas/metrics_custom.py#L110-L111`）。

4. 自定义指标接入 evaluate 需要实现哪些成员？KeyTermCoverage 的聚合值是多少？
答：声明 `name`、`required_columns` 并覆写 `_score`，基类完成类型与列校验；`key_term_coverage` 聚合 `0.556109`，sample_0 `0.470588`（快照 17.4 段，源码 `mini_ragas/metrics_base.py#L98-L112`）。

5. 真实侧取值域类型如何对应校验器？
答：list 走 DiscreteValidator 离散校验，tuple/range 走数值校验，int 走 RankingValidator 排序校验（`src/ragas/metrics/validators.py#L105-L113`）；mini 只保留字符串档位的容错归并，不实现三类校验器。

## 第 18 章 多轮与 Agent 评测：多轮样本与工具调用指标

### 一、本章目标与前置

读完本章你应当能够：说清多轮评测样本与单轮样本的结构分界，以及消息次序的硬校验规则；区分工具调用准确性的顺序匹配口径与工具调用 F1 的无序集合口径；解释 TopicAdherence 的 precision/recall/f1 三模式与 GoalAccuracy 的两种判定路径；对照真实侧 LLM 主题抽取、目标推演链路与 mini 词面集合近似的差异。

前置知识：第 1 章讲过 MultiTurnSample 的消息列表与参考字段，第 3 章讲过多轮指标的类型分流，第 17 章讲过指标基类的类型与列校验。本章指标族继承 `MultiTurnMetric`，只适配 MultiTurnSample；跨类型样本在评测校验阶段直接报错，这与单轮指标不能混放。需要先建立的认知是，Agent 评测不只看最终一句话，还要看中间调用了哪些工具、有没有跑题、目标是否达成；工具调用指标比对 name 与 args，主题与目标指标比对回答内容与参考目标。

本章刻意不展开 Agent 轨迹追踪、工具调用回放与长对话摘要；本章聚焦多轮指标契约：消息序列怎么校验、调用集合怎么对齐、主题与目标怎么判。放到成本工程场景里看，Agent 评测可覆盖询价助手是否正确调用报价查询、是否围绕成本要素对话、是否最终给出可落地结论；工具调用指标尤其适合拦截「调错工具、多调工具、漏调工具」的轨迹问题。

单轮指标看一条问答的输入输出，多轮指标看一段对话轨迹：工具调用发生在中间轮次，主题漂移分散在多轮发言里，目标达成要对照最终回答与参考目标。因此多轮样本的 `user_input` 是消息对象列表，评测对象包含完整的人机往返；指标基类按 `metric_type` 分流，多轮指标只接收 MultiTurnSample，单轮样本进入多轮指标会在类型校验阶段被拒绝。

多轮评测的证据结构与单轮不同：参考信息可能是参考工具调用列表、参考主题集合或参考目标文本，分别对应工具调用、主题贴合与目标达成三类指标。一条 Agent 轨迹可以同时挂多个多轮指标，各自从样本里取自己需要的列；指标之间不共享判定结果，失败样本按指标分别记录明细。

落地评测时先固定参考清单：工具调用参考要记录工具名与关键参数，主题参考要列出期望覆盖的主题集合，目标参考要写清达成条件。轨迹长度不一的样本不宜混在同一指标里直接比总分，应按任务类型分组统计；工具调用准确性与 F1 可同时上报，分别反映次序与集合质量。多轮指标的失败明细通常比单条总分更有诊断价值。

四指标组合使用时，定位路径可以按层走：目标达成低先看最终回答是否回应了用户诉求，主题贴合低看中间轮次是否漂移，工具调用 F1 低看是否多调或漏调，工具准确性低看调用参数与次序是否跑偏。每一层的失败明细都对应轨迹上的具体消息或调用记录，便于回溯到模型决策；批量评测报告应按这一顺序分层呈现，避免把不同类型的错误混进一个总分。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| ToolCallAccuracy | 实际工具调用与参考调用的对齐程度，默认严格顺序匹配 | `mini_ragas/metrics_multiturn.py` |
| strict_order | 顺序匹配开关；False 时双方按 name 排序后再对齐 | `src/ragas/metrics/_tool_call_accuracy.py` |
| ToolCallF1 | 按 name+args 集合交集/差集计算的 F1，无序匹配 | `mini_ragas/metrics_multiturn.py` |
| TopicAdherence | 实际主题与参考主题的 precision/recall/f1，默认 f1 | `src/ragas/metrics/_topic_adherence.py` |
| GoalAccuracy | 多轮任务最终回答是否达成参考目标的二值指标 | `mini_ragas/metrics_multiturn.py` |
| 消息次序校验 | ToolMessage 前必须已有 AIMessage，且只能跟带 tool_calls 的 AIMessage 或 ToolMessage | `mini_ragas/schema.py` |
| 主题抽取 | 真实侧由 LLM 抽分类主题；mini 按 tokenize 词面集合近似 | `src/ragas/metrics/_topic_adherence.py` |

### 三、真实源码逐段讲解

真实侧 `TopicAdherenceScore` 继承 `MetricWithLLM` 与 `MultiTurnMetric`，name 为 `"topic_adherence"`，多轮必选列 `user_input`、`reference_topics`，输出 CONTINUOUS，`mode` 取值 precision/recall/f1，默认 `"f1"`；本版本没有 topic_type 字段，也没有 valid/partial/irrelevant 三档分级。主题抽取与分类分别走独立提示词，得到 answered 与 classified 两组主题布尔集合。

三组布尔计数各自有明确含义：answered 表示对话实际覆盖的主题，classified 表示分类器判定回答贴合的主题；tp 是两者交集，fp 是回答覆盖却未被判贴合，fn 是参考要求却未被覆盖。precision 看贴合并的主题占实际回答主题的比例，recall 看参考主题被覆盖的比例，f1 取两者调和均值；分母带 epsilon 避免空集合除零。

**`src/ragas/metrics/_topic_adherence.py · 第 136–150 行`（真实源码）**

```python
class TopicAdherenceScore(MetricWithLLM, MultiTurnMetric):
    name: str = "topic_adherence"
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.MULTI_TURN: {
                "user_input",
                "reference_topics",
            }
        }
    )
    output_type: t.Optional[MetricOutputType] = MetricOutputType.CONTINUOUS
    mode: t.Literal["precision", "recall", "f1"] = "f1"
    topic_extraction_prompt: PydanticPrompt = TopicExtractionPrompt()
    topic_classification_prompt: PydanticPrompt = TopicClassificationPrompt()
    topic_refused_prompt: PydanticPrompt = TopicRefusedPrompt()
```

TP/FP/FN 由集合布尔计数：tp 为 answered 与 classified 交集，fp 为 answered 减 classified，fn 为 classified 减 answered；precision、recall 分支直出，f1 取调和均值，分母带 1e-10 epsilon。真实侧主题来自 LLM 抽取与分类，不依赖词面分词。

**`src/ragas/metrics/_topic_adherence.py · 第 237–248 行`（真实源码）**

```python
        true_positives = sum(topic_answered_verdict & topic_classifications)
        false_positives = sum(topic_answered_verdict & ~topic_classifications)
        false_negatives = sum(~topic_answered_verdict & topic_classifications)

        if self.mode == "precision":
            return true_positives / (true_positives + false_positives + 1e-10)
        elif self.mode == "recall":
            return true_positives / (true_positives + false_negatives + 1e-10)
        else:
            precision = true_positives / (true_positives + false_positives + 1e-10)
            recall = true_positives / (true_positives + false_negatives + 1e-10)
            return 2 * (precision * recall) / (precision + recall + 1e-10)
```

工具调用准确性侧，`ToolCallAccuracy` 继承 `MultiTurnMetric`，name 为 `"tool_call_accuracy"`，`strict_order: bool = True`，必选列 `user_input`、`reference_tool_calls`，参数比对指标默认 ExactMatch。严格顺序下按序列逐位对齐；非严格模式先排序再对齐。分数由参数匹配均值、覆盖率惩罚与序列对齐因子合成；空集边界：双空记 1.0，仅一侧有调用记 0.0。

参数比对不只看工具名：归一化后的调用同时携带 name 与排序后的参数键值元组，ExactMatch 要求名称与参数都一致；序列未对齐时对齐因子压低分，长度不一致按重叠部分比较并施加覆盖率惩罚。严格顺序适用于调用次序有业务含义的轨迹，非严格顺序适用于并行调用次序不敏感的场景；两种口径的选择应在评测配置里固定记录。

**`src/ragas/metrics/_tool_call_accuracy.py · 第 17–60 行`（真实源码）**

```python
class ToolCallAccuracy(MultiTurnMetric):
    """
    Tool Call Accuracy metric measures how accurately an LLM agent makes tool calls
    compared to reference tool calls.

    The metric supports two evaluation modes:
    1. Strict order (default): Tool calls must match exactly in sequence
    2. Flexible order: Tool calls can be in any order (parallel evaluation)

    The metric evaluates two aspects:
    1. Sequence alignment: Whether predicted and reference tool calls match in the required order
    2. Argument accuracy: How well tool call arguments match between predicted and reference

    Score calculation:
    - If sequences don't align: score = 0
    - If sequences align: score = (average argument accuracy) * sequence_alignment_factor
    - Length mismatches result in warnings and proportional penalty

    Edge cases:
    - No predicted tool calls: returns 0.0
    - Length mismatch: compares only the overlapping portion and applies coverage penalty
    - Missing arguments: contributes 0 to the argument score for that tool call

    The final score is always between 0.0 and 1.0.

    Args:
        strict_order: If True (default), tool calls must match exactly in sequence.
                     If False, tool calls can be in any order (parallel evaluation).
    """

    name: str = "tool_call_accuracy"
    strict_order: bool = True
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.MULTI_TURN: {
                "user_input",
                "reference_tool_calls",
            }
        }
    )

    arg_comparison_metric: SingleTurnMetric = field(
        default_factory=lambda: ExactMatch()
    )
```

`ToolCallF1` 继承 `MultiTurnMetric`，name 为 `"tool_call_f1"`，`batch_size=1`、`is_multi_turn=True`，必选列 `reference_tool_calls` 与 `user_input`；它是纯集合口径：tp 为交集、fp 为实际多出、fn 为参考漏掉，顺序不影响 F1。

集合口径与序列口径互补：Accuracy 保留次序信息，能识别调换顺序的轨迹；F1 只关心调用集合是否齐全，多调、漏调各记一类错误。两者配合可以区分「次序错了但工具选对」与「工具集合本身有缺漏」两类问题。F1 精度、召回任一为零回退 0.0，避免除零，分数保留四位口径在真实侧实现，mini 统一保留六位。

**`src/ragas/metrics/_tool_call_f1.py · 第 26–37 行`（真实源码）**

```python
class ToolCallF1(MultiTurnMetric):
    name: str = "tool_call_f1"
    batch_size: int = 1
    is_multi_turn: bool = True
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.MULTI_TURN: {
                "reference_tool_calls",
                "user_input",
            }
        }
    )
```

目标达成侧 `AgentGoalAccuracyWithReference` 继承 LLM 与多轮基类，name `"agent_goal_accuracy"`，必选列 `user_input`、`reference`，输出 BINARY；先由工作流提示词从对话轨迹抽 user_goal 与 end_state，再由结果比较提示词把 end_state 与 reference 比较，输出 verdict 0/1。另有不带 reference 的变体，期望结果取模型自抽的 user_goal。

两阶段推演把「目标是否达成」拆成可复核的两步：第一步只还原对话里模型声称完成了什么，第二步再把完成态与参考目标比对；中间产物 user_goal 与 end_state 都进入结果 metadata，便于人工复核推演是否跑偏。参考目标文本应写清可判定的达成条件，避免模糊描述导致比较提示词给出摇摆结论；二值 verdict 与方面评审的二值输出口径一致，正向词集合在 mini 侧统一处理。

**`src/ragas/metrics/_goal_accuracy.py · 第 104–144 行`（真实源码）**

```python
class AgentGoalAccuracyWithReference(MetricWithLLM, MultiTurnMetric):
    name: str = "agent_goal_accuracy"
    _required_columns: t.Dict[MetricType, t.Set[str]] = field(
        default_factory=lambda: {
            MetricType.MULTI_TURN: {
                "user_input",
                "reference",
            }
        }
    )
    output_type: t.Optional[MetricOutputType] = MetricOutputType.BINARY
    workflow_prompt: PydanticPrompt = field(
        default_factory=lambda: InferGoalOutcomePrompt()
    )
    compare_outcome_prompt: PydanticPrompt = field(
        default_factory=lambda: CompareOutcomePrompt()
    )
    max_retries: int = 1

    async def _ascore(self, row: t.Dict, callbacks: Callbacks) -> float:
        raise NotImplementedError

    async def _multi_turn_ascore(
        self,
        sample: MultiTurnSample,
        callbacks: Callbacks,
    ) -> float:
        assert self.llm is not None, "LLM is not set"
        assert sample.reference is not None, "Reference is not set"

        prompt_input = WorkflowInput(workflow=sample.pretty_repr())
        response = await self.workflow_prompt.generate(
            data=prompt_input, llm=self.llm, callbacks=callbacks
        )
        prompt_input = CompareOutcomeInput(
            desired_outcome=sample.reference, arrived_outcome=response.end_state
        )
        response = await self.compare_outcome_prompt.generate(
            data=prompt_input, llm=self.llm, callbacks=callbacks
        )
        return float(response.verdict)
```

mini 侧四个多轮指标同构。`TopicAdherence` 继承 `MultiTurnMetric`，name `"topic_adherence"`，必选列 `reference_topics`，mode 非法值抛 ValidationError；实际主题取最后一条 AIMessage 的 tokenize 集合，参考主题为 `reference_topics` 集合，按交集算 precision、recall 与 f1。`ToolCallAccuracy` 的 `_normalize_call` 把调用归一成 `(name, sorted(args 元组))`，非严格模式排序后逐位对齐，分数为对齐数除以参考调用数。

样本侧的两个属性供指标读取：`response` 取消息列表里最后一条 AIMessage 文本，`tool_calls` 按消息顺序展开全部带 tool_calls 的 AIMessage 调用；主题贴合与目标达成都从最终回答取文本，工具调用指标从展开列表取实际轨迹。参考主题为空时主题指标记 NaN，参考调用为空时工具指标记 NaN，缺测不按 0 分稀释聚合。

**`mini_ragas/metrics_multiturn.py · 第 35–89 行`（mini 内核）**

```python
class TopicAdherence(MultiTurnMetric):
    """主题贴合：实际回答主题与参考主题的 precision / recall / f1。

    Args:
        mode: ``"precision"`` / ``"recall"`` / ``"f1"``，默认 ``"f1"``；
            本版本无 valid/partial/irrelevant 三档（P2-6）。
    """

    name = "topic_adherence"
    required_columns = ("reference_topics",)
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, mode: str = "f1") -> None:
        if mode not in {"precision", "recall", "f1"}:
            raise ValidationError(
                f"invalid TopicAdherence mode: {mode!r} "
                "(precision/recall/f1)"
            )
        self.mode = mode

    def _actual_topics(self, sample: MultiTurnSample) -> set[str]:
        """从最后一条 AIMessage 抽取实际主题 token 集合。"""
        content = sample.response
        return set(tokenize(content))

    def _score(self, sample: MultiTurnSample) -> MetricResult:
        reference = set(sample.reference_topics or [])
        actual = self._actual_topics(sample)
        if not reference:
            return MetricResult(
                name=self.name, score=float("nan"), reason="reference topics empty"
            )
        intersection = reference & actual
        precision = len(intersection) / len(actual) if actual else 0.0
        recall = len(intersection) / len(reference)
        if self.mode == "precision":
            score = precision
        elif self.mode == "recall":
            score = recall
        else:
            if precision + recall == 0.0:
                score = 0.0
            else:
                score = 2 * precision * recall / (precision + recall)
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"mode={self.mode}, intersection={len(intersection)}",
            metadata={
                "reference": sorted(reference),
                "actual": sorted(actual),
                "precision": round(precision, 6),
                "recall": round(recall, 6),
            },
        )
```

**`mini_ragas/metrics_multiturn.py · 第 92–137 行`（mini 内核）**

```python
class ToolCallAccuracy(MultiTurnMetric):
    """工具调用准确性：实际调用与参考调用的对齐程度。

    Args:
        strict_order: 是否严格按顺序匹配，默认 ``True``（真实侧口径）；
            ``False`` 时先按 name 排序再对齐。
    """

    name = "tool_call_accuracy"
    required_columns = ("reference_tool_calls",)
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, strict_order: bool = True) -> None:
        self.strict_order = strict_order

    def _align(self, actual: List[Dict[str, Any]], reference: List[Dict[str, Any]]):
        actual_norm = [_normalize_call(c) for c in actual]
        reference_norm = [_normalize_call(c) for c in reference]
        if not self.strict_order:
            actual_norm.sort()
            reference_norm.sort()
        return actual_norm, reference_norm

    def _score(self, sample: MultiTurnSample) -> MetricResult:
        actual = sample.tool_calls
        reference = sample.reference_tool_calls or []
        actual_norm, reference_norm = self._align(actual, reference)
        if not reference_norm:
            return MetricResult(
                name=self.name, score=float("nan"), reason="reference tool calls empty"
            )
        matches = 0
        for index in range(min(len(actual_norm), len(reference_norm))):
            if actual_norm[index] == reference_norm[index]:
                matches += 1
        score = matches / len(reference_norm)
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"{matches}/{len(reference_norm)} calls aligned",
            metadata={
                "matches": matches,
                "reference": len(reference_norm),
                "strict_order": self.strict_order,
            },
        )
```

`ToolCallF1` 把实际与参考调用各归一化成集合，直接算交集与差集交 `f1_score`；`GoalAccuracy` 双路径：注入 judge 时按 `(role="goal_accuracy", key="goal")` 取 yes/pass/true/1/1.0 判 1.0，否则按回答与目标的 token 重合比例对比阈值，缺省阈值 0.5。

重合比例口径为目标 token 被回答覆盖的比例，达到阈值记达成，未达到记未达成；metadata 保留目标与最终回答原文，reason 记录重合比值。judge 路径下判定文本归一到正向词集合，与方面评审的正向口径一致；两条路径输出都是二值分，不产出连续得分。

**`mini_ragas/metrics_multiturn.py · 第 140–205 行`（mini 内核）**

```python
class ToolCallF1(MultiTurnMetric):
    """工具调用 F1：按 name+args 集合交集 / 差集计算（无序匹配）。"""

    name = "tool_call_f1"
    required_columns = ("reference_tool_calls",)
    output_type = MetricOutputType.CONTINUOUS

    def _score(self, sample: MultiTurnSample) -> MetricResult:
        actual = {_normalize_call(c) for c in sample.tool_calls}
        reference = {_normalize_call(c) for c in sample.reference_tool_calls or []}
        if not reference:
            return MetricResult(
                name=self.name, score=float("nan"), reason="reference tool calls empty"
            )
        tp = len(actual & reference)
        fp = len(actual - reference)
        fn = len(reference - actual)
        score = f1_score(tp, fp, fn)
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"tp={tp}, fp={fp}, fn={fn}",
            metadata={"tp": tp, "fp": fp, "fn": fn},
        )


class GoalAccuracy(MultiTurnMetric):
    """目标达成：多轮任务最终回答是否达成参考目标（二值）。

    Args:
        judge: 脚本化判定器；缺省时用回答与目标的 token 重合近似。
        threshold: 重合阈值，缺省走配置默认值。
    """

    name = "goal_accuracy"
    required_columns = ("reference",)
    output_type = MetricOutputType.BINARY

    def __init__(
        self,
        judge: Optional[ScriptedJudge] = None,
        threshold: Optional[float] = None,
    ) -> None:
        self.judge = judge
        self.threshold = threshold

    def _score(self, sample: MultiTurnSample) -> MetricResult:
        goal = sample.reference or ""
        response = sample.response
        if self.judge is not None:
            verdict = self.judge.generate(
                role="goal_accuracy", key="goal", prompt=response
            ).strip().lower()
            score = 1.0 if verdict in {"yes", "pass", "true", "1", "1.0"} else 0.0
            reason = f"judge verdict={verdict!r}"
        else:
            overlap = token_overlap_ratio(tokenize(goal), tokenize(response))
            threshold = self.threshold if self.threshold is not None else 0.5
            score = 1.0 if overlap >= threshold else 0.0
            reason = f"token overlap={round(overlap, 6)}"
        return MetricResult(
            name=self.name,
            score=score,
            reason=reason,
            metadata={"goal": goal, "response": response},
        )
```

消息次序校验在样本层完成：`MultiTurnSample.user_input` 必须是消息列表；遍历中遇到 AIMessage 置位，遇到 ToolMessage 时若此前未见 AIMessage，抛 `ValidationError`；ToolMessage 的前一条必须是带 tool_calls 的 AIMessage 或另一条 ToolMessage。真实侧校验规则同构，报错文案为 pydantic 校验信息，mini 文案带位置序号。

校验分三条规则依次执行：消息类型必须是 HumanMessage、AIMessage、ToolMessage 之一；ToolMessage 出现前对话里必须已有 AIMessage；ToolMessage 紧跟的前一条要么是带 tool_calls 的 AIMessage，要么是另一条 ToolMessage。违反任一条按位置序号报错，样本构造阶段就拦截，不会进入指标打分。这一顺序约束对应真实 Agent 轨迹：工具返回只能跟在发起工具调用的助手消息之后。

### 四、动手验证

运行命令（在 `ragas_tutorial` 工程根目录）：

```
python3 demos/run_all.py --check --only demo_18_multiturn_tools
```

需要更新快照时使用：

```
python3 demos/run_all.py --update --only demo_18_multiturn_tools
```

对应快照 `outputs/expected/demo_18_multiturn_tools.txt`。18.1 段 ToolCallAccuracy：共享样本 strict 与 non-strict 均 1.0（reason `1/1 calls aligned`）；调换顺序样本 strict 为 `0.0`（`0/2 calls aligned`），non-strict 为 `1.0`（`2/2 calls aligned`）。18.2 段 ToolCallF1：共享 tp=1、fp=0、fn=0 → 1.0；多调用 tp=2、fp=1、fn=0 → 0.8；少调用 tp=1、fp=0、fn=1 → 0.666667。

18.3 段 TopicAdherence 需特别注意口径：共享样本三档 precision/recall/f1 均为 0.0，intersection=0；原因是 mini 的 `tokenize` 中文按单字切分，参考主题 `["冷链", "温控"]` 是两字词，与实际回答的单字集合交集为空，不能解读为模型跑题。本地单字主题样本 `["控", "温"]` 对照：precision `0.5`、recall `1.0`、f1 `0.666667`。真实侧由 LLM 抽取主题，口径不同；0.0 只是 mini 词面集合近似的结果。18.4 段 GoalAccuracy 缺省路径：token overlap `0.571429`（阈值 0.5）→ score `1.0`。

18.5 段四指标批量聚合：`{"goal_accuracy": 1.0, "tool_call_accuracy": 1.0, "tool_call_f1": 1.0, "topic_adherence": 0.0}`。18.6 段非法 ToolMessage 顺序抛 `ValidationError: ToolMessage cannot appear before any AIMessage (position 1)`。ToolCallF1 现可直接经 `evaluate` 按名或实例接入，多轮类型校验在基类完成。

解读多轮快照时先区分指标口径：工具调用类看 tp/fp/fn 与对齐数，主题类看交集集合，目标达成看二值 verdict。主题贴合的 0.0 只能说明本样本在 mini 单字切分下主题集合不相交，不能解读为 Agent 跑题；真实侧由 LLM 抽取与分类主题，口径不同，迁移到真实侧评测时需用 LLM 路径复核。批量聚合四项指标各自取有效样本均值，NaN 过滤口径与单轮一致；回归集上先固定工具定义与参考调用清单，再比较版本间分数。

### 五、自测题与答案

1. ToolCallAccuracy 与 ToolCallF1 的匹配口径有什么区别？默认顺序开关是什么？
答：Accuracy 按序列对齐（默认 `strict_order=True`，非严格先排序再对齐），F1 是无序集合交集/差集；默认 strict_order 为 True（`src/ragas/metrics/_tool_call_accuracy.py#L48-L49`，`mini_ragas/metrics_multiturn.py#L104-L105`）。

2. ToolCallF1 三个快照用例的 tp/fp/fn 与分数分别是多少？
答：共享 tp=1、fp=0、fn=0 → 1.0；多调用 tp=2、fp=1、fn=0 → 0.8；少调用 tp=1、fp=0、fn=1 → 0.666667（快照 `demo_18_multiturn_tools.txt` 18.2 段）。

3. 共享样本 TopicAdherence 三档为何都是 0.0？这一结果能否说明模型跑题？
答：mini `tokenize` 中文按单字切分，参考主题「冷链」「温控」为两字词，与实际单字集合交集为空；不能解读为跑题，真实侧由 LLM 抽主题，口径不同（`mini_ragas/utils.py#L47-L59`，快照 18.3 段；本地单字主题 precision 0.5、recall 1.0、f1 0.666667）。

4. GoalAccuracy 缺省判定路径与注入 judge 路径分别是什么？阈值默认多少？
答：缺省按回答与目标 token 重合比例对比阈值，缺省阈值 0.5；注入 judge 时按 `(role="goal_accuracy", key="goal")` 取 yes/pass/true/1/1.0 记 1.0（`mini_ragas/metrics_multiturn.py#L186-L199`，快照 18.4 段 overlap `0.571429`）。

5. 非法 ToolMessage 顺序抛什么校验？多轮指标能否配单轮样本？
答：ToolMessage 前未见 AIMessage 抛 `ValidationError: ToolMessage cannot appear before any AIMessage (position 1)`；多轮指标只适配 MultiTurnSample，跨类型在基类类型校验阶段抛 ValidationError（`mini_ragas/schema.py#L146-L151`，`mini_ragas/metrics_base.py#L71-L86`）。

# 第五篇 工程化与求职

前四篇走完了样本模型、合成测试集、检索侧与生成侧指标的主链路，本篇把视线从「单条样本打一个分」抬到「一套可回归、可观测、可接入 CI 的评测 Harness」：批量评估的并发、限流、重试、超时与缓存如何落到执行层；LangChain、LlamaIndex、Haystack 等上游框架的样本与模型侧如何接入；结果如何切片、聚类、导出并对接观测平台；基线对比与阈值门禁在真实仓库中处于什么位置；bad case 如何回流数据集形成回归闭环；最后把全书二十四章收敛成可在面试中直接使用的误区清单与表达模板。真实侧源码只读不装不跑，mini 侧用纯 Python 零依赖镜像演示同一套契约语义，快照数值全部来自教学镜像的确定性输出。

## 第 19 章 批量评估：evaluate、异步并发、限流、重试与缓存

### 一、本章目标与前置

读完本章应当能够：背出 `RunConfig` 的五项默认值（timeout=180、max_retries=10、max_wait=60、max_workers=16、seed=42）及其余字段口径；说清 `evaluate` 与 `aevaluate` 的默认参数（`raise_exceptions=False`、`show_progress=True`、`batch_size=None`、`token_usage_parser=None`），以及两者在事件循环与 nest_asyncio 补丁上的差别；讲清缺列校验发生在提交执行之前还是打分之中，`raise_exceptions` 为 False 与 True 时失败 job 分别落到什么结果；说明重试在 mini 中是虚拟退避口径、超时如何确定性降级为 NaN，内存缓存与文件缓存的命中计数、落盘读回与清空行为；区分「是否记账 token」与「成本数值是否为零 stub」这两层口径，并指出 `EvaluationResult` 上不存在 prompts、token_usage、experiment_name 这类字段。

前置知识：第 3 章结果模型（`MetricResult`、`EvaluationResult`、聚合与 NaN 口径），第 4 章 Judge 配置（脚本化判定器与哈希嵌入如何由入口统一注入）。本章假定读者理解 Python 协程、信号量限流与装饰器缓存的基本概念，不要求读过真实侧的 asyncio 执行器源码。

批量评估最先要回答的工程问题是：一批几十到上千条样本同时打分，并发度由谁控制；单条调用失败是中断整批还是降级为缺值；抖动模型导致的偶发失败重试几次、退避多久；单条超时多久熔断；重复评测同一批样本时能否复用上次判定结果；token 用量与成本默认记还是不记。这六组问题分别落在 `RunConfig`、`Executor`、缓存层与结果模型上，本章按源码顺序逐层拆开。

需要先划清两侧边界：真实侧执行器由 asyncio 任务、信号量、tenacity 重试与进度条组成，并发 worker 数取 `run_config.max_workers`，执行器自身不保存并发度；mini 用 `asyncio.Semaphore` 限流，重试只计算退避时长不真 sleep，超时经 `asyncio.wait_for` 包装，失败降级口径与真实侧对齐。本章快照中的调用次数、缓存命中数与 NaN 结果都是 mini 确定性输出，不代表真实 LLM 调用的墙钟行为。

批量评估与单条打分的工程差别在于失败语义必须整批一致：一条样本的 judge 超时或解析失败，不应让其余样本的结果悬空；并发上限决定同时在途的模型调用数，直接影响模型侧限流配额与本进程内存占用；重试只应对可恢复异常（网络抖动、解析偶发），对必选列缺失、样本类型不匹配这类配置期错误不应进入重试循环。理解本章时要把「配置期校验」「调度期并发」「执行期重试与超时」「结果期聚合与降级」四层分开，后面三层的默认值都集中在 RunConfig，第一层在数据集与指标装配阶段完成。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| RunConfig | 执行配置数据类：timeout、max_retries、max_wait、max_workers、seed、exception_types、log_tenacity | mini `mini_ragas/executor.py` |
| Executor | 异步并发执行器：提交零参 job 列表，按信号量限流，返回与输入同序的结果 | mini `mini_ragas/executor.py` |
| 信号量限流 | `asyncio.Semaphore` 限制同时在途的 job 数，并发上限来自 RunConfig 的 max_workers | 真实 `src/ragas/async_utils.py` |
| 虚拟退避 | mini 重试只计算指数退避秒数并 capped 到 max_wait，不真 sleep，保证 demo 确定性 | mini `mini_ragas/executor.py` |
| 超时降级 | 单条任务超过 timeout 仍未完成，包装为 EvaluatorTimeoutError；不抛异常时结果记 NaN | mini `mini_ragas/errors.py` |
| InMemoryCache | 内存字典后端：键值存取、命中计数与清空，进程退出即丢失 | mini `mini_ragas/cache.py` |
| FileCache | JSON 单文件后端：构造时懒加载读回，每次写入后持久化 | mini `mini_ragas/cache.py` |
| cacher 装饰器 | 按函数限定名加规范化参数生成确定性缓存键；后端为 None 时原样返回函数 | 真实 `src/ragas/cache.py` |
| token_usage_parser | token 用量解析器；缺省 None 时不构造成本回调、不累计 token 与成本 | 真实 `src/ragas/evaluation.py` |

### 三、真实源码逐段讲解

先看评测入口的签名与默认参数。真实侧 `evaluate` 接收数据集、指标、LLM、嵌入、experiment_name、callbacks、run_config、token_usage_parser、raise_exceptions、column_map、show_progress、batch_size 等参数；其中 `raise_exceptions` 默认 False、`show_progress` 默认 True、`batch_size` 默认 None，即不人为分批、单批全量并发。`aevaluate` 是同参列表的异步版本，但不带 `allow_nest_asyncio` 开关；`evaluate` 携带 `allow_nest_asyncio=True` 以兼容 Jupyter 环境。两个入口在真实源码中都挂有 DeprecationWarning，推荐改用 `@experiment` 装饰器路径组织评测实验。

**`src/ragas/evaluation.py · 第 349–367 行`（真实源码）**

```python
def evaluate(
    dataset: t.Union[Dataset, EvaluationDataset],
    metrics: t.Optional[t.Sequence[Metric]] = None,
    llm: t.Optional[BaseRagasLLM | LangchainLLM] = None,
    embeddings: t.Optional[
        BaseRagasEmbeddings | BaseRagasEmbedding | LangchainEmbeddings
    ] = None,
    experiment_name: t.Optional[str] = None,
    callbacks: Callbacks = None,
    run_config: t.Optional[RunConfig] = None,
    token_usage_parser: t.Optional[TokenUsageParser] = None,
    raise_exceptions: bool = False,
    column_map: t.Optional[t.Dict[str, str]] = None,
    show_progress: bool = True,
    batch_size: t.Optional[int] = None,
    _run_id: t.Optional[UUID] = None,
    _pbar: t.Optional[tqdm] = None,
    return_executor: bool = False,
    allow_nest_asyncio: bool = True,
```

`RunConfig` 的字段默认值在真实侧 `run_config.py` 中固定：timeout=180 秒、max_retries=10、max_wait=60 秒、max_workers=16、exception_types=(Exception,)、log_tenacity=False、seed=42；`__post_init__` 用 seed 派生 `np.random.default_rng(seed)`。源码中不存在 track 字段，遥测开关是环境变量而不是 RunConfig 字段。重试链路在真实侧由 tenacity 实现：`add_retry` 用 `wait_random_exponential(multiplier=1, max=max_wait)`、`stop_after_attempt(max_retries)`、`retry_if_exception_type(exception_types)` 配置，`reraise=True`；`add_async_retry` 对应 AsyncRetrying 版本。

**`src/ragas/run_config.py · 第 46–60 行`（真实源码）**

```python
    -----
    The `__post_init__` method initializes the `rng` attribute as a numpy random
    number generator using the specified seed.
    """

    timeout: int = 180
    max_retries: int = 10
    max_wait: int = 60
    max_workers: int = 16
    exception_types: t.Union[
        t.Type[BaseException],
        t.Tuple[t.Type[BaseException], ...],
    ] = (Exception,)
    log_tenacity: bool = False
    seed: int = 42
```

真实侧 Executor 是数据类结构，字段包括 desc="Evaluating"、show_progress=True、keep_progress_bar=True、jobs 列表、raise_exceptions=False、batch_size=None、run_config=None、pbar 与 _jobs_processed，另有 _cancel_event 用于取消。执行器自身不存并发度：`_process_jobs` 在 run_config 存在且携带 max_workers 属性时取 `self.run_config.max_workers`，run_config 缺失时 fallback 为 -1；任务按 batch_size 分流到分批协程或直接协程集合，内部经 `as_completed(..., max_workers, cancel_check=self.is_cancelled)` 调度。

任务包装与结果归位是执行器的另一条机制链：`wrap_callable_with_index` 把零参 job 包成 `wrapped_callable_async`，返回 `(index, result)` 元组，使结果即使由完成顺序取回，也能按下标回填到原始位置；`_process_jobs` 先复制 jobs 列表再清空原列表，防止同一批任务被重复执行。`aresults()` 与 `results()` 等待协程完成后返回结果列表，`results()` 内部起 `_async_wrapper`；`_cancel_event` 支持外部取消，`as_completed` 遍历器按 cancel_check 提前终止。这一层保证了「提交顺序与结果顺序对齐」这一不变量，也是快照中 `[7, "nan"]` 下标可读的前提。

**`src/ragas/executor.py · 第 19–33 行`（真实源码）**

```python
class Executor:
    """
    Executor class for running asynchronous jobs with progress tracking and error handling.

    Attributes
    ----------
    desc : str
        Description for the progress bar
    show_progress : bool
        Whether to show the progress bar
    keep_progress_bar : bool
        Whether to keep the progress bar after completion
    jobs : List[Any]
        List of jobs to execute
    raise_exceptions : bool
```

mini 侧 RunConfig 把同样的默认值集中到 config 常量，`__post_init__` 校验 max_workers 为正、max_retries 非负；Executor 持有 run_config、raise_exceptions、show_progress、batch_size 与 completed 计数。单轮 `_run_one` 在循环内用 `asyncio.wait_for(asyncio.to_thread(func), timeout=self.run_config.timeout)` 包一层；捕获 `asyncio.TimeoutError` 后包装为 EvaluatorTimeoutError，其余异常按 exception_types 记录；循环耗尽重试次数后，按 raise_exceptions 口径决定上抛 `MetricExecutionError` 还是返回 `float('nan')`。

**`mini_ragas/executor.py · 第 29–48 行`（mini 内核）**

```python
class RunConfig:
    """执行配置（对齐真实侧 ``ragas.run_config.RunConfig`` 默认值）。

    Attributes:
        timeout: 单条任务超时秒数，默认 180。
        max_retries: 最大重试次数，默认 10。
        max_wait: 退避上限秒数，默认 60。
        max_workers: 并发 worker 数，默认 16。
        seed: 随机种子，默认 42（mini 退避抖动由该种子派生）。
        exception_types: 可重试的异常类型元组。
        log_tenacity: 是否记录重试日志（mini 仅记账，不打日志）。
    """

    timeout: int = config.DEFAULT_TIMEOUT
    max_retries: int = config.DEFAULT_MAX_RETRIES
    max_wait: int = config.DEFAULT_MAX_WAIT
    max_workers: int = config.DEFAULT_MAX_WORKERS
    seed: int = config.DEFAULT_SEED
    exception_types: Tuple[type, ...] = (Exception,)
    log_tenacity: bool = False
```

**`mini_ragas/executor.py · 第 87–109 行`（mini 内核）**

```python
    async def _run_one(self, func: Callable[[], Any]) -> Any:
        """带重试 / 超时执行单条 job；失败按 ``raise_exceptions`` 口径处理。"""
        attempt = 0
        last_error: Optional[BaseException] = None
        while attempt <= self.run_config.max_retries:
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(func), timeout=self.run_config.timeout
                )
            except asyncio.TimeoutError as exc:
                last_error = EvaluatorTimeoutError(
                    f"job timed out after {self.run_config.timeout}s"
                )
            except self.run_config.exception_types as exc:
                last_error = exc
            attempt += 1
            # 虚拟退避：仅计算退避时长，不阻塞事件循环（mini 确定性口径）。
            self._backoff_seconds(attempt)
        if self.raise_exceptions:
            raise MetricExecutionError(
                f"job failed after {self.run_config.max_retries} retries"
            ) from last_error
        return float("nan")
```

mini 评测入口的装配顺序与真实侧同构：`_dataset_from` 把字典列表或数据集统一为 EvaluationDataset，有 column_map 时先做列名重映射；`resolve_metric` 把名字串或实例归一为指标实例；随后逐个指标、逐条样本做类型匹配，不匹配的槽位保留 NaN，匹配的才加入 plan 与 jobs。结果回收后按 `(metric, index)` 计划与 raw_results 逐条 zip，MetricResult 落位到对应指标与下标，非 MetricResult 结果记 NaN。scores 字典初始化为 `[nan] * len(data)`，保证失败槽位在聚合时被过滤而不是留空。

**`mini_ragas/evaluate.py · 第 184–200 行`（mini 内核）**

```python
    plan: List[tuple[Metric, int]] = []
    jobs: List[Callable[[], MetricResult]] = []
    for metric in metric_instances:
        for index, sample in enumerate(data.samples):
            if not _metric_applicable(metric, sample):
                continue
            plan.append((metric, index))
            jobs.append(lambda m=metric, s=sample: m.score(s))

    raw_results = await executor.arun(jobs)

    for (metric, index), result in zip(plan, raw_results):
        if isinstance(result, MetricResult):
            scores[metric.name][index] = result.score
            metric_results[metric.name][index] = result
        else:
            scores[metric.name][index] = float("nan")
```

重试的时间口径两侧不同：真实侧是 tenacity 指数退避加随机抖动，抖动由 RunConfig 的 seed 派生；mini 的 `_backoff_seconds` 用 `min(max_wait, 2 ** attempt)` 算出 capped 指数值，`_run_one` 只调用该方法记账，不阻塞事件循环。快照中 flaky job 前两次抛错、第三次成功，`max_retries=3` 时最终调用次数为 3、返回值 "ok"；这是虚拟时钟口径，不能据此推断真实退避墙钟时长。超时用例把 `timeout=0` 作为确定性触发条件：`asyncio.wait_for` 立即 cancel，失败降级为 NaN；`raise_exceptions=True` 时统一包装为 `MetricExecutionError`，`__cause__` 为 EvaluatorTimeoutError。

缓存层在真实侧分接口与后端两层：`CacheInterface` 抽象 get、set、has_key；`DiskCacheBackend(cache_dir: str = ".cache")` 懒加载 `from diskcache import Cache`，缺依赖时给出安装提示。缓存键由 `_generate_cache_key(func, args, kwargs)` 基于函数与变参生成，中间用 `_make_hashable` 与 `_make_pydantic_picklable` 处理 instructor 动态类的可 picklability；源码无 TTL、无过期淘汰字段。`cacher(cache_backend=None)` 返回装饰器，后端为 None 时原样返回函数，内部区分 async_wrapper 与 sync_wrapper，命中直接返回、未命中执行后回写。

**`src/ragas/cache.py · 第 70–88 行`（真实源码）**

```python
class DiskCacheBackend(CacheInterface):
    """A cache implementation that stores data on disk using the diskcache library.

    This cache backend persists data to disk, allowing it to survive between program runs.
    It implements the CacheInterface for use with Ragas caching functionality.

    Args:
        cache_dir (str, optional): Directory where cache files will be stored. Defaults to ".cache".
    """

    def __init__(self, cache_dir: str = ".cache"):
        try:
            from diskcache import Cache
        except ImportError:
            raise ImportError(
                "For using the diskcache backend, please install it with `pip install diskcache`."
            )

        self.cache = Cache(cache_dir)
```

缓存接口与键生成分离：`CacheInterface` 抽象 get、set、has_key 三个方法，后端只需实现这组契约；`_generate_cache_key` 基于函数与变参生成键，中间用 `_make_hashable` 把不可哈希的嵌套结构规范化，用 `_make_pydantic_picklable` 处理 instructor 动态类的可 picklability。`cacher(cache_backend=None)` 返回装饰器，后端为 None 时原样返回函数不加缓存；内部区分 async_wrapper 与 sync_wrapper，命中直接返回、未命中执行后回写，缓存结果经可序列化处理后存入后端。源码无 TTL、无过期淘汰字段，缓存条目生命周期由后端容量与人工清理决定。

mini 侧 `_generate_cache_key` 取函数 `__qualname__`，参数部分序列化为 JSON（args 列表、kwargs 排序），再经 SHA-256 截断到 24 位；`InMemoryCache` 是字典，`FileCache` 构造时若文件存在则读回，`set` 后 `_persist` 落单 JSON。`cacher` 装饰器先算键、`has` 命中则 `get` 返回，未命中执行原函数并 `set`。

**`mini_ragas/cache.py · 第 108–132 行`（mini 内核）**

```python
def cacher(cache: Optional[Any] = None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """缓存装饰器工厂：命中缓存直接返回，未命中执行并回写。

    Args:
        cache: 缓存后端（``InMemoryCache`` / ``FileCache``）；``None`` 时原样
            返回被装饰函数（真实侧 ``cacher(None)`` 口径，不加缓存）。

    Returns:
        装饰器；被装饰函数保持原签名。
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        if cache is None:
            return func

        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            key = _generate_cache_key(func, args, kwargs)
            if cache.has(key):
                return cache.get(key)
            value = func(*args, **kwargs)
            cache.set(key, value)
            return value

        return wrapper
```

成本与 token 记账要分两层看。真实侧 `token_usage_parser` 缺省 None，文档串明确此时 cost 与 total token count 不会被计算；只有解析器非 None 时才构造 `CostCallbackHandler` 挂到 ragas_callbacks 的 cost_cb。结果对象上 `total_tokens()` 与 `total_cost()` 在 cost_cb 为 None 时抛 ValueError，提示需向 evaluate 传解析器。mini 口径更紧：`token_usage_parser=None` 时 cost 为 None，调 `total_tokens()` 抛 RagasError；传入解析器后 cost 记一条 `TokenUsage(0, 0, model="mini-scripted")` 零 stub，解析器返回值不参与累加，累计 token 恒为 0。两侧结果模型都不挂 prompts、token_usage、experiment_name 字段：真实侧 `EvaluationResult` 字段为 scores、dataset、binary_columns、cost_cb、traces、ragas_traces、run_id，experiment_name 走 callbacks 与后端追踪，不落在结果对象上。

成本数值的合并约束在真实侧 cost.py：`TokenUsage.__add__` 要求两边为同一 model，不同 model 抛 ValueError，不允许把不同模型的 token 直接相加合并；`TokenUsage.cost` 输入 token 单价必填，输出 token 单价缺省等于输入单价，成本为输入 tokens 乘单价加输出 tokens 乘单价；`CostCallbackHandler.on_llm_end` 把解析器返回的用量追加到 usage_data，`total_cost` 在既无 per_model_costs 又无单价时抛 ValueError。这些约束意味着跨模型评测的成本必须按 model 分桶汇总，不能在结果对象上直接做跨模型 token 求和。

### 四、动手验证

对应 demo 为 `demos/demo_19_batch_eval.py`，快照为 `outputs/expected/demo_19_batch_eval.txt`。运行命令：

```
python3 demos/run_all.py --check --only demo_19_batch_eval
```

快照实测要点：RunConfig 五项默认值逐项打印；`batch_size=2` 与 `batch_size=None` 聚合一致；缺列在跑前抛 MissingColumnError；执行器失败按口径降级或上抛；虚拟退避重试三次调用；timeout=0 确定性超时降级；内存缓存二次命中、文件缓存落盘读回、清空后归零。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| RunConfig 默认值 | `defaults: {"max_retries": 10, "max_wait": 60, "max_workers": 16, "seed": 42, "timeout": 180}` | 与真实侧 `run_config.py#L46-L60` 一致 |
| 分批一致性 | `aggregate_batch2: {"context_recall": 1.0, "faithfulness": 0.625}`；`aggregate_none: {"context_recall": 1.0, "faithfulness": 0.625}`；`aggregates_equal: true` | batch_size 只切调度批次，不改变聚合 |
| 缺列校验 | `missing_column_error: "MissingColumnError: missing required columns: reference"` | 列存在性校验在提交执行前完成 |
| 失败降级 | `degraded_results: [7, "nan"]`；`raise_on_exception: "MetricExecutionError: job failed after 0 retries"` | False 记 NaN 不中断；True 重试耗尽上抛 |
| 虚拟退避重试 | `retry_value: "ok"`；`call_count: 3` | 前 2 次失败、第 3 次成功；不真 sleep |
| 超时降级 | `timeout_degraded: "nan"`；`timeout_error: "MetricExecutionError: job failed after 0 retries; cause=EvaluatorTimeoutError"` | timeout=0 确定性触发 wait_for cancel |
| 内存缓存 | `inmemory_calls: 1`；`inmemory_len: 1`；`inmemory_len_after_clear: 0` | 同参二次调用命中，原函数只执行一次 |
| 文件缓存 | `filecache_len: 1` | 落盘后新建 FileCache 读回，条目数 1 |

快照里 `aggregates_equal: true` 说明分批只是调度层切分，聚合口径对全量与分批一致；`[7, "nan"]` 中 7 是正常 job 返回，NaN 来自抛异常 job，二者下标与输入 job 列表对齐。缓存命中计数 `inmemory_calls=1` 对应原函数体只跑一次，第二次调用从字典取回；FileCache 读回 len=1 证明键值已持久化，`clear()` 后内存字典归零。真实侧 DiskCacheBackend 的目录是当前目录相对路径 `.cache`，不是用户主目录固定位置；缓存键含函数限定名与规范化参数，跨函数同名参数不会串键。

同步与异步入口的选择要结合运行环境：`evaluate` 携带 `allow_nest_asyncio=True`，在 Jupyter 这类已有事件循环的交互环境里自动打 nest_asyncio 补丁；`aevaluate` 是 async-first，不打补丁，生产 async 应用应直接在自身事件循环中调用，避免补丁嵌套带来的循环隐患。两个入口在真实源码中都挂 DeprecationWarning，推荐把评测流程组织到 `@experiment` 装饰器之下；mini 保留同步 `evaluate` 与异步 `aevaluate` 两个入口，`evaluate` 内部 `asyncio.run` 包一层事件循环。

小实验（不改快照）：把 `RunConfig(max_retries=0)` 代入抛异常 job，核对上抛文案里的 retries 数；再对照真实侧 tenacity 的 `wait_random_exponential`，理解 mini 去掉随机抖动与 sleep 后，退避只保留指数 capped 的形状。另可尝试给 `cacher` 传 None，确认被装饰函数原样返回、不生成缓存键。

### 五、自测题与答案

1. `RunConfig` 的五项默认值分别是什么？源码中是否存在 track 字段？
答：timeout=180、max_retries=10、max_wait=60、max_workers=16、seed=42；exception_types=(Exception,)、log_tenacity=False，源码无 track 字段。证据：`src/ragas/run_config.py#L46-L60`、`mini_ragas/config.py#L52-L60`。

2. `evaluate` 与 `aevaluate` 在默认失败口径、进度条与分批上的默认值是什么？两者事件循环行为有何差别？
答：`raise_exceptions=False`、`show_progress=True`、`batch_size=None`、`token_usage_parser=None`；`evaluate` 带 `allow_nest_asyncio=True` 兼容 Jupyter，`aevaluate` 为 async-first、不打 nest_asyncio 补丁，生产 async 应用安全使用；两侧入口均挂 DeprecationWarning 推荐 `@experiment`。证据：`src/ragas/evaluation.py#L349-L367`、`L59-L73`。

3. 缺列错误在评测链路的哪一步抛出？`raise_exceptions` 为 False 与 True 时失败 job 分别落到什么结果？
答：缺列在提交执行前的列存在性校验阶段抛出 `MissingColumnError: missing required columns: reference`；False 时失败 job 记 `float('nan')` 且不中断整批，True 时重试耗尽包装为 `MetricExecutionError` 上抛。证据：`mini_ragas/evaluate.py#L151-L162`、`outputs/expected/demo_19_batch_eval.txt` `missing_column_error`、`degraded_results`、`raise_on_exception`。

4. mini 重试的退避口径是什么？快照中 flaky job 调用次数与最终值分别是多少？
答：虚拟退避——只按 `min(max_wait, 2 ** attempt)` 计算退避秒数、不真 sleep；`max_retries=3` 时前两次抛错、第三次成功，`call_count=3`、`retry_value="ok"`。证据：`mini_ragas/executor.py#L82-L104`、`outputs/expected/demo_19_batch_eval.txt` `retry_value`、`call_count`。

5. `token_usage_parser` 缺省时两侧分别如何记账？结果对象上是否存在 experiment_name 字段？
答：真实侧缺省 None 时不构造 CostCallbackHandler、不累计 token 与成本，`total_tokens()`/`total_cost()` 在 cost_cb 为 None 时抛 ValueError；mini 缺省则 cost 为 None、调 `total_tokens()` 抛 RagasError，传入解析器后成本是 `TokenUsage(0, 0, model="mini-scripted")` 零 stub。两侧 `EvaluationResult` 都无 prompts、token_usage、experiment_name 字段，experiment_name 走 callbacks 与后端追踪。证据：`src/ragas/evaluation.py#L395-L397`、`src/ragas/dataset_schema.py#L412-L436`、`mini_ragas/evaluate.py#L202-L212`。

## 第 20 章 框架集成：LangChain、LlamaIndex、Haystack 接入

### 一、本章目标与前置

读完本章应当能够：列出真实侧 `integrations/` 实测的 15 个 `.py` 文件并按 Tracing、Frameworks、Observability、Platforms、Swarm、AG-UI 归类；说清 Haystack 为什么不在 `integrations/` 目录，其适配位于哪两个包装器；讲清 `column_map` 的方向是 `{标准列: 用户列名}`，内部如何反转搬运；说明真实侧模型侧接入走 `llm_factory`/`embedding_factory` 与哪些抽象方法，mini 用什么离线替代；并如实指出 mini 的列名重映射是保留接口、字典行层面的搬运链路在 mini 未跑通。

前置知识：第 1 章样本列契约（user_input、retrieved_contexts、response、reference 等标准列），第 2 章数据集加载与字段对齐，第 4 章 Judge 与嵌入注入。本章假定读者见过 LangChain 的 Document/chain 返回、LlamaIndex 的 Node/query 结果与 Haystack 的 Document 列表三类上游数据形状，不要求实际运行过任一框架。

框架集成在评测 Harness 里是一条薄适配层：上游框架返回的查询、上下文、回答、真值字段名各不相同，适配函数把它们映射成 RAGAS 标准列字典，之后的指标打分链路与上游框架完全解耦。真实侧除了样本侧适配，还有模型侧接入：自定义 LLM 要实现 BaseRagasLLM 的抽象方法，自定义嵌入要实现 BaseRagasEmbedding 或 BaseRagasEmbeddings 的抽象方法；第三方框架的客户端适配器挂在 llms 与 embeddings 子包下。

两侧分工要先讲清：mini 不联网、不引入第三方 SDK，judge 由 ScriptedJudge 按脚本出队，嵌入由 HashEmbedding 哈希分桶；本章 demo 的三种适配器只做字典到标准列的字段搬运，评测聚合数值是规则化近似的确定性输出。DeepEval、TruLens、RAGChecker 等对照框架本教程未联网核验，正文不写版本号与 benchmark 数字。

框架集成在评测 Harness 内部要分样本侧与模型侧两层。样本侧解决「上游框架吐出来的记录长什么样、怎么变成标准列样本」：LangChain 链返回常带 question/contexts/answer/ground_truth，LlamaIndex 节点常带 query/text/response/reference，Haystack 文档检索常带 question/documents/answer/ground_truth；适配函数的职责仅此而已，不碰检索排序、不碰生成答案。模型侧解决「评测用的 judge LLM 与嵌入从哪来」：真实侧经 llm_factory、embedding_factory 构造，框架自家客户端通过包装器接入统一抽象；mini 用脚本判定器与哈希嵌入替代，保证离线可复现。两层之间由数据集模型与指标必选列契约衔接，适配完成后指标打分链路对上游框架无感。

接入新框架时的排查顺序也应沿这两层走：先确认适配后的字典四列齐全、指标必选列不为空；再确认 judge 与嵌入已按入口注入，指标实例不自行构造模型客户端；最后核对样本类型（单轮/多轮）与指标类型匹配。把框架特有字段（如工具调用、多轮消息）塞进标准列之外的位置，会被数据集模型按类型校验拒绝，而不是静默丢弃。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 框架适配 | 把上游框架风格的字段名映射为 RAGAS 标准列字典，打分链路与上游解耦 | mini `demos/demo_20_framework_integration.py` |
| column_map | 列名映射，入参方向 `{标准列: 用户列名}`，内部反转为 `{用户列: 标准列}` 搬运值 | 真实 `src/ragas/validation.py` |
| BaseRagasLLM | 自定义 LLM 抽象基类，需实现 generate_text、agenerate_text、is_finished | 真实 `src/ragas/llms/base.py` |
| BaseRagasEmbedding | 嵌入抽象基类，需实现 embed_text、aembed_text；embed_texts 为同步批量方法 | 真实 `src/ragas/embeddings/base.py` |
| BaseRagasEmbeddings | 兼容 LangChain 嵌入协议的抽象基类，需实现 aembed_query、aembed_documents | 真实 `src/ragas/embeddings/base.py` |
| LangchainLLMWrapper | 包装 LangChain LLM 为 BaseRagasLLM 的框架包装器 | 真实 `src/ragas/llms/base.py` |
| LlamaIndexLLMWrapper | 包装 LlamaIndex LLM 为 BaseRagasLLM 的框架包装器 | 真实 `src/ragas/llms/base.py` |
| integrations 目录 | 真实侧框架与观测集成目录，实测 15 个 `.py`，Haystack 不在其中 | 真实 `src/ragas/integrations/` |

### 三、真实源码逐段讲解

先看真实侧集成目录的模块说明。`integrations/__init__.py` 的文档串把可用集成分六类：Tracing 为 Langfuse、MLflow；Frameworks 为 LangChain、LlamaIndex、Griptape、LangGraph；Observability 为 Helicone、Langsmith、Opik；Platforms 为 Amazon Bedrock、R2R；AI Systems 为 Swarm 多智能体评测；Protocols 为 AG-UI 事件通信。tracing 是子模块，需显式导入以优雅处理可选依赖。

**`src/ragas/integrations/__init__.py · 第 1–20 行`（真实源码）**

````python
"""
Integrations module for Ragas evaluation framework.

This module provides integrations with various platforms, frameworks, and tools
to enhance the Ragas evaluation experience.

Available integrations:
- Tracing: Langfuse, MLflow for observability and tracking
- Frameworks: LangChain, LlamaIndex, Griptape, LangGraph
- Observability: Helicone, Langsmith, Opik
- Platforms: Amazon Bedrock, R2R
- AI Systems: Swarm for multi-agent evaluation
- Protocols: AG-UI for event-based agent communication

Import tracing integrations:
```python
from ragas.integrations.tracing import observe, LangfuseTrace, MLflowTrace
```
"""

````

实测目录清单共 15 个 `.py`：`ag_ui.py`、`amazon_bedrock.py`、`griptape.py`、`helicone.py`、`__init__.py`、`langchain.py`、`langgraph.py`、`langsmith.py`、`llama_index.py`、`opik.py`、`r2r.py`、`swarm.py`、`tracing/__init__.py`、`tracing/langfuse.py`、`tracing/mlflow.py`。Haystack 不在这份清单内：其适配位于 `src/ragas/llms/haystack_wrapper.py` 与 `src/ragas/embeddings/haystack_wrapper.py`，属于模型侧包装器，而不是 integrations 框架模块。文档侧框架清单与源码映射以 integrations、llms、embeddings 实测为准。

六类集成各自承担不同职责：Tracing 类把评测链路上报到 Langfuse、MLflow，属观测层；Frameworks 类覆盖 LangChain、LlamaIndex、Griptape、LangGraph 的样本或链接入；Observability 类接 Helicone、Langsmith、Opik；Platforms 类接 Amazon Bedrock、R2R；Swarm 面向多智能体评测；AG-UI 面向事件通信协议。tracing 作为子包单独显式导入，是为了在缺少对应可选依赖时优雅降级，而不是在主包导入阶段就抛缺包错误。文档侧 howtos 目录另有 haystack、langchain、llamaindex、langgraph、langsmith、langfuse、opik、helicone、griptape、r2r、ag_ui、amazon_bedrock、swarm 等说明，文档与源码映射以源码实测为准。

模型侧接入的抽象契约在 llms 与 embeddings 两个基类。`BaseRagasLLM` 要求实现 `generate_text(prompt, n=1, temperature=0.01, stop=None, callbacks=None) -> LLMResult`、异步 `agenerate_text(...)` 与 `is_finished(response) -> bool`；`LangchainLLMWrapper` 与 `LlamaIndexLLMWrapper` 都继承该基类，把框架自家客户端的返回转成 RAGAS 的 LLMResult。

**`src/ragas/llms/base.py · 第 87–108 行`（真实源码）**

```python
    @abstractmethod
    def generate_text(
        self,
        prompt: PromptValue,
        n: int = 1,
        temperature: float = 0.01,
        stop: t.Optional[t.List[str]] = None,
        callbacks: Callbacks = None,
    ) -> LLMResult: ...

    @abstractmethod
    async def agenerate_text(
        self,
        prompt: PromptValue,
        n: int = 1,
        temperature: t.Optional[float] = 0.01,
        stop: t.Optional[t.List[str]] = None,
        callbacks: Callbacks = None,
    ) -> LLMResult: ...

    @abstractmethod
    def is_finished(self, response: LLMResult) -> bool:
```

除文本生成路径外，真实侧还有 instructor 结构化输出路径：`InstructorBaseRagasLLM` 抽象 `generate(prompt, response_model)` 与异步 `agenerate(prompt, response_model)`，按响应模型返回结构化对象；现代 collections 指标走这一路径，要求注入的 LLM 实现对应抽象。框架包装器在同一基类下挂接：`LangchainLLMWrapper` 继承 BaseRagasLLM，把 LangChain 链与消息返回转成 LLMResult；`LlamaIndexLLMWrapper` 继承同一基类，包装 LlamaIndex LLM。自定义 LLM 时先判断指标走文本生成还是 instructor 结构化路径，再实现对应抽象，避免只补同步方法导致异步打分失败。

嵌入侧分两个抽象层次：`BaseRagasEmbedding` 要求 `embed_text(text, **kwargs) -> List[float]` 与异步 `aembed_text`，`embed_texts` 是同步批量方法；`BaseRagasEmbeddings` 继承 LangChain 嵌入协议，要求异步 `aembed_query(text)` 与 `aembed_documents(texts)`，同步 `embed_documents` 经 add_retry 后跑在 executor 上。需要注意 embeddings 侧没有同步 `embed_query` 抽象方法，自定义嵌入实现时不要只补同步方法。

**`src/ragas/embeddings/base.py · 第 50–63 行`（真实源码）**

```python
    @abstractmethod
    def embed_text(self, text: str, **kwargs: t.Any) -> t.List[float]:
        """Embed a single text.

        Args:
            text: The text to embed
            **kwargs: Additional arguments for the embedding call

        Returns:
            List of floats representing the embedding
        """
        pass

    @abstractmethod
```

`BaseRagasEmbeddings` 持有 run_config 与可选 cache 字段，构造时接受缓存后端；同步批量入口在事件循环中把带重试的 `embed_documents` 丢到执行器线程，查询与文档两个异步抽象由子类实现。嵌入侧抽象方法不全与 LLM 侧对称：没有同步 `embed_query` 抽象，接入 LangChain 嵌入协议时以异步两个方法为准，同步方法由协议基类组合。指标构造时嵌入器与 judge 一样由入口统一注入，指标实例不自行读取环境变量或构造客户端。

样本侧适配在本章 demo 中是三个纯字典函数：`from_langchain_row` 把 question、contexts、answer、ground_truth 搬到 user_input、retrieved_contexts、response、reference；`from_llamaindex_node` 把 query、text、response、reference 搬到标准列；`from_haystack_doc` 把 question、documents、answer、ground_truth 搬到标准列。适配后的字典列表经 `EvaluationDataset.from_list` 构造，再走 `evaluate(metrics=["faithfulness", "context_precision"])` 打分。三种适配器评测聚合均为 faithfulness=1.0、context_precision=1.0。

`column_map` 的方向容易写反：入参是 `{标准列: 用户列名}`，例如 `{"user_input": "question", "retrieved_contexts": "contexts", "response": "answer"}`；真实侧 `remap_column_names` 先反置为 `{用户列: 标准列}`，再把用户列的值搬到标准列。mini 的同名方法沿用同一方向，快照 `remapped_keys` 为 `["response", "retrieved_contexts", "user_input"]`，标准列全集为 `["user_input", "retrieved_contexts", "response", "reference"]`。

**`mini_ragas/schema.py · 第 292–300 行`（mini 内核）**

```python
    def remap_column_names(self, column_map: Dict[str, str]) -> None:
        """按 ``{标准列: 用户列名}`` 方向重命名字段（原地修改）。

        真实侧 validation.py L14-L20：入参方向是标准列 → 用户列名，内部反转
        后把用户列的值搬到标准列。
        """
        inverse = {user_col: std_col for std_col, user_col in column_map.items()}
        for sample in self.samples:
            row = sample.to_dict()
```

**`mini_ragas/evaluate.py · 第 143–148 行`（mini 内核）**

```python
    data = _dataset_from(dataset)
    if column_map:
        data.remap_column_names(column_map)

    metric_specs = list(metrics or config.DEFAULT_METRICS)
    metric_instances = [resolve_metric(m, judge, embeddings) for m in metric_specs]
```

这里要如实说明 mini 的口径差异：真实侧在字典行层面做列名重命名，行内字段可自由增减；mini 的 SingleTurnSample、MultiTurnSample 是 dataclass，没有自由字段，`from_list` 对标准列名之外的键直接抛 TypeError，因此用户列名搬运的完整链路在 mini 是保留接口、未跑通。测试只固化入参方向为 `{标准列: 用户列名}`、内部反转为 `{用户列: 标准列}`、对标准列无损这三点。接入生产数据集时，先按上游框架字段名写出映射字典，再确认指标声明的必选列都已搬到标准列。

mini 侧评测装配与第 19 章入口一致：适配字典经 `EvaluationDataset.from_list` 构造样本，`evaluate` 接收默认判定器与哈希嵌入，指标经注册表按名字工厂装配；本章固定 `faithfulness` 与 `context_precision` 两个指标，前者只看回答 claim 被上下文支持的比例，后者看相关上下文排位。适配器本身不参与打分，只把上游字段名对齐到标准列；换上游框架只需替换适配函数，指标实例、judge 与嵌入链路保持不变。快照三套聚合同为 1.0，对应演示样本回答与上下文、真值完全一致，词面规则比对满分，不代表真实检索或生成水平。

框架接入的取舍集中在三处：一是模型侧与嵌入侧由评测入口统一注入，框架包装器只做类型转换，指标不感知上游 SDK；二是可选框架依赖延迟到集成模块导入阶段加载，主包导入不因缺包失败；三是观测类集成与框架类集成分目录组织，追踪上报不与样本适配耦合。新增一套上游框架接入时，先确认样本类型（单轮或多轮）与指标必选列，再补对应适配器函数；第三方框架（LangChain、LlamaIndex、Haystack 之外）的兼容情况本教程未联网核验，接入前以对应框架官方版本说明为准。

### 四、动手验证

对应 demo 为 `demos/demo_20_framework_integration.py`，快照为 `outputs/expected/demo_20_framework_integration.txt`。运行命令：

```
python3 demos/run_all.py --check --only demo_20_framework_integration
```

快照实测要点：三种框架风格字典各自映射到标准列；适配后分别批量评测，聚合数值一致；column_map 方向与重映射后键集合打印；真实侧集成文件清单与 Haystack 位置如实标注。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| LangChain 适配 | `langchain_adapted` 四列齐整：reference、response、retrieved_contexts、user_input | question/contexts/answer/ground_truth 搬到标准列 |
| LlamaIndex 适配 | `llamaindex_adapted` 四列齐整：reference、response、retrieved_contexts、user_input | query/text/response/reference 搬到标准列 |
| Haystack 适配 | `haystack_adapted` 四列齐整：reference、response、retrieved_contexts、user_input | question/documents/answer/ground_truth 搬到标准列 |
| 评测聚合 | `langchain_eval`、`llamaindex_eval`、`haystack_eval` 均为 `{"context_precision": 1.0, "faithfulness": 1.0}` | 规则化近似确定性输出，非真实 LLM 判定 |
| 列名映射 | `remapped_keys: ["response", "retrieved_contexts", "user_input"]`；`standard_columns: ["user_input", "retrieved_contexts", "response", "reference"]` | 方向 `{标准列: 用户列名}` |
| 集成清单 | `integrations_file_count: 15`；15 个文件名逐项打印 | Haystack 位置：llms/haystack_wrapper.py 与 embeddings/haystack_wrapper.py |

快照里三套聚合同为 1.0，是因为演示样本的回答与上下文、真值完全一致，词面规则比对满分；这个数值只验证适配链路打通，不代表真实检索与生成质量。`remapped_keys` 缺少 reference，是因为上游行未提供 ground_truth，重映射只搬运存在的用户列，缺列仍由指标必选列校验兜底。

接入清单可按顺序核对：上游记录字段名清单与标准列的映射字典是否写全；多轮对话是否按消息序列而不是字符串传入；judge 与嵌入是否经入口注入、指标实例未自行构造客户端；指标类型与样本轮次是否匹配；观测链路是否需要挂 Langfuse 或 MLflow 追踪。真实侧模型侧接入走 llm_factory 与 embedding_factory，框架客户端经包装器转成统一抽象；mini 侧对应位置是 ScriptedJudge 与 HashEmbedding，不联网、不调第三方 SDK，适配层改动不会扩散到指标打分链路。

小实验（不改快照）：对照 `integrations/__init__.py` 文档串六类，把 15 个文件归入对应类别；再尝试把 column_map 写成 `{用户列: 标准列}` 方向，观察反转后键集合是否与快照相反。另可阅读真实侧 `llms/base.py` 的两个包装器类，理解框架客户端返回如何被转成统一 LLMResult。

### 五、自测题与答案

1. 真实侧 `integrations/` 实测有多少个 `.py`？Haystack 适配位于哪里？
答：实测 15 个 `.py`（含 tracing 子包两个文件）；Haystack 不在 integrations/，适配位于 `src/ragas/llms/haystack_wrapper.py` 与 `src/ragas/embeddings/haystack_wrapper.py`。证据：`outputs/expected/demo_20_framework_integration.txt` `integrations_file_count`、`haystack_location`。

2. `column_map` 的入参方向是什么？内部如何反转搬运？
答：入参方向为 `{标准列: 用户列名}`，内部反置为 `{用户列: 标准列}` 后把用户列的值搬到标准列；快照 `remapped_keys` 为 `["response", "retrieved_contexts", "user_input"]`。证据：`src/ragas/validation.py#L14-L20`、`mini_ragas/schema.py#L292-L300`、`outputs/expected/demo_20_framework_integration.txt` `remapped_keys`。

3. 自定义 LLM 与嵌入分别要实现哪些抽象方法？
答：LLM 实现 BaseRagasLLM 的 generate_text、agenerate_text、is_finished；嵌入实现 BaseRagasEmbedding 的 embed_text、aembed_text，或 BaseRagasEmbeddings 的 aembed_query、aembed_documents；embeddings 侧无同步 embed_query 抽象方法。证据：`src/ragas/llms/base.py#L87-L108`、`src/ragas/embeddings/base.py#L50-L63`、`L235-L238`。

4. mini 的列名重映射与真实侧有何口径差异？
答：真实侧在字典行层面重命名，行内字段可自由增减；mini 样本是 dataclass、无自由字段，`from_list` 对标准列名外的键抛 TypeError，用户列名搬运链路在 mini 是保留接口、未跑通，测试只固化映射方向与标准列无损。证据：`TEST_ISSUES.md §2.5`、`mini_ragas/schema.py#L292-L300`。

5. 三种适配器的评测聚合数值是多少？这个数值能否代表真实 RAG 质量？
答：langchain、llamaindex、haystack 三套聚合均为 context_precision=1.0、faithfulness=1.0；数值是 mini 词面规则近似的确定性输出，演示样本回答与上下文、真值完全一致，不代表真实 LLM 判定与真实系统质量。证据：`outputs/expected/demo_20_framework_integration.txt` `langchain_eval`、`llamaindex_eval`、`haystack_eval`。

## 第 21 章 结果分析与报告：切片、失败聚类与观测平台

### 一、本章目标与前置

读完本章应当能够：说清 `EvaluationResult` 上逐样本分数、数据集回填、binary 列与成本字段的结构，以及结果对象上不存在 prompts、token_usage 字段；讲清 `slice_scores` 按调用方给定键函数分组、组内逐指标求均值并过滤 NaN 的口径；说明 `cluster_failures` 的失败判定是分数严格小于阈值，0.5 分样本不进聚类；背出默认四指标聚合与切片、聚类、逐样本、JSONL 导出的快照数值；理解 run_id 的 uuid 派生口径为何不能写进确定性断言；并区分数据集 JSONL 存取与 DataFrame/CSV 导出的真实侧接口。

前置知识：第 3 章结果模型与聚合（NaN 过滤、空序列返回 NaN），第 19 章批量评估产出的 EvaluationResult，第 10–16 章各指标的样本级 reason 文本。本章假定读者理解按维度分组求均值的基本统计口径，也见过 Markdown 表格与 JSONL 逐行序列化的格式。

一次批量评测产出的原始对象是「指标名 → 逐样本分数列表」加同序数据集；工程上真正要用的是它的加工视图：按 persona、难度、查询长度等维度切片看均值，按失败原因聚类定位共性问题，取单条样本逐指标复盘，最后把样本与分数逐行导出回灌回归集或交给外部报告系统。真实侧这些加工分散在结果模型、实验对象与 CLI 表格里，仓库本身不做失败聚类门禁；mini 的 report 模块是本章观测辅助。

观测平台对接要分清两层：真实侧 tracing 集成把评测链路上报到 Langfuse、MLflow；其他第三方观测与评测对照平台（DeepEval、TruLens、RAGChecker、Phoenix、LangSmith evaluator 等）本教程未联网核验，正文只做定性描述，不写版本号与 benchmark 数字。

结果分析的顺序通常是先看聚合总览，再下钻切片，最后定位失败样本：聚合均值回答「这批样本整体水平如何」，切片回答「哪一类查询或哪一类上下文拉低了读数」，失败聚类回答「失败是不是集中在同一类理由上」，逐样本复盘回答「具体哪一条、卡在哪段证据」。跳过前两步直接看单条容易被极端样本带偏，跳过后两步只看均值又会掩盖共性失败。报告导出要保证样本与分数同序，下游回归集与外部系统才能按下标对齐。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| EvaluationResult | 数据集级结果：逐指标分数列表、回填数据集、binary 列、run_id 与成本 | 真实 `src/ragas/dataset_schema.py` |
| slice_scores | 按键函数把样本分组，组内逐指标求均值，NaN 过滤 | mini `mini_ragas/report.py` |
| cluster_failures | 按 reason 前缀聚类失败样本，失败判定为分数严格小于阈值 | mini `mini_ragas/report.py` |
| per_sample | 取指定下标样本在各指标上的分数字典，顺序与 dataset.samples 对齐 | mini `mini_ragas/result.py` |
| safe_nanmean | 安全均值：空数组或全 NaN 返回 NaN，否则 NaN 过滤后求均值 | 真实 `src/ragas/utils.py` |
| JSONL 导出 | 数据集与报告逐行 `json.dumps(ensure_ascii=False)` 序列化，回读逐行 json.loads | 真实 `src/ragas/dataset_schema.py` |
| Experiment | 继承 DataTable 的实验对象，DATATABLE_TYPE="Experiment"，经 @experiment 装饰器包装 | 真实 `src/ragas/experiment.py` |
| DataTable | list 语义之上同步后端（Ragas API 或本地文件系统）的条目容器 | 真实 `src/ragas/dataset.py` |

### 三、真实源码逐段讲解

先看结果对象的字段结构。真实侧 `EvaluationResult` 字段为 scores（list-of-dict）、dataset、binary_columns、cost_cb、traces、ragas_traces、run_id；`__post_init__` 把 scores list-of-dict 转成 dict-of-list，每个指标用 safe_nanmean 求均值填入展示字典，非二元指标把 value+1e-10 放入 values，再 parse_run_traces 解析 traces。结果对象上没有 prompts、token_usage 字段，也没有 experiment_name 字段。

**`src/ragas/dataset_schema.py · 第 412–436 行`（真实源码）**

```python
class EvaluationResult:
    """
    A class to store and process the results of the evaluation.

    Attributes
    ----------
    scores : Dataset
        The dataset containing the scores of the evaluation.
    dataset : Dataset, optional
        The original dataset used for the evaluation. Default is None.
    binary_columns : list of str, optional
        List of columns that are binary metrics. Default is an empty list.
    cost_cb : CostCallbackHandler, optional
        The callback handler for cost computation. Default is None.
    """

    scores: t.List[t.Dict[str, t.Any]]
    dataset: EvaluationDataset
    binary_columns: t.List[str] = field(default_factory=list)
    cost_cb: t.Optional[CostCallbackHandler] = None
    traces: t.List[t.Dict[str, t.Any]] = field(default_factory=list)
    ragas_traces: t.Dict[str, ChainRun] = field(default_factory=dict, repr=False)
    run_id: t.Optional[UUID] = None

    def __post_init__(self):
```

`__post_init__` 的装配分三步：先把 scores list-of-dict 转成 dict-of-list `_scores_dict`，再对每个指标用 safe_nanmean 求均值填入 `_repr_dict`，非二元指标把 value+1e-10 放入 values 列表，最后 `parse_run_traces(ragas_traces, run_id)` 解析 traces。结果对象不存提示词快照与逐 token 用量，也不挂 experiment_name；run_id 是可选 UUID，实验名经 callbacks 与后端追踪记录。

聚合口径两侧一致：单指标序列均值先过滤 NaN 与 None，无有效样本返回 NaN 而不是 0；`safe_nanmean` 对空数组返回 np.nan、全 NaN 返回 np.nan，否则走 `np.nanmean`。源码没有百分位或 nanpercentile 聚合，报告里的「均值」就是算术平均，不混入中位数或分位数。快照默认四指标聚合为 answer_relevancy=0.910667、context_precision=1.0、faithfulness=0.625、context_recall=1.0，有效样本数均为 4。

`slice_scores` 接收结果与键函数 `(sample, index) → 切片键`；内部先按键把样本下标分组成 defaultdict(list)，再对每个切片内各指标求 `mean([scores[i] for i in indices])`。分组键可以来自样本字段（如 persona_name），也可以来自下标或派生属性；模块不预设业务维度，同一结果可换不同键函数重复切片。切片内聚合仍走 NaN 过滤，某指标在切片内全 NaN 时返回 NaN，不补 0。快照按 persona_name 切片：persona-1 的 faithfulness=1.0、answer_relevancy=0.91125，persona-2 的 faithfulness=0.25、answer_relevancy=0.910084；两组 context_precision 与 context_recall 均为 1.0。切片键由调用方给定，模块本身不内置 persona 维度。

**`mini_ragas/report.py · 第 24–49 行`（mini 内核）**

```python
def slice_scores(
    result: EvaluationResult,
    key_fn: Callable[[Sample, int], Any],
) -> Dict[Any, Dict[str, float]]:
    """按样本切片聚合：每个切片内逐指标求均值（NaN 过滤）。

    Args:
        result: 评测结果。
        key_fn: ``(sample, index) → 切片键``，例如按 persona_name / 难度分组。

    Returns:
        ``{切片键: {指标名: 均值}}``。
    """
    if result.dataset is None:
        return {}
    groups: Dict[Any, List[int]] = defaultdict(list)
    for index, sample in enumerate(result.dataset.samples):
        groups[key_fn(sample, index)].append(index)

    report: Dict[Any, Dict[str, float]] = {}
    for key, indices in groups.items():
        slice_report: Dict[str, float] = {}
        for metric, scores in result.scores.items():
            slice_report[metric] = mean([scores[i] for i in indices])
        report[key] = slice_report
    return report
```

失败聚类 `cluster_failures` 接收指标名与阈值；遍历分数列表，跳过 None 与 NaN，仅当 `score < threshold` 时收入聚类，reason 取该样本 MetricResult 保留的判定文本，前缀按冒号首段切分，空前缀记 "unknown"。判定是严格小于：快照 faithfulness 阈值 0.5 时，index=2 的 0.5 分样本不进聚类，只有 index=3、score=0.0、reason="0/1 claims supported by contexts" 进入 cluster。理由前缀聚类只做文本首段归并，不做语义相似合并；同一类失败若 reason 文本措辞不同，会落到不同前缀，复盘时需结合样本字段二次归并。

**`mini_ragas/report.py · 第 52–78 行`（mini 内核）**

```python
def cluster_failures(
    result: EvaluationResult,
    metric: str,
    threshold: float,
) -> Dict[str, List[Dict[str, Any]]]:
    """按 reason 前缀聚类失败样本（分数低于阈值即失败）。

    Args:
        result: 评测结果。
        metric: 指标名。
        threshold: 失败阈值；分数低于该值进入失败聚类。

    Returns:
        ``{reason 前缀: [{index, score, reason}, ...]}``；无理由时前缀记
        ``"unknown"``。
    """
    scores = result.scores.get(metric, [])
    reasons = _reasons(result, metric)
    clusters: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for index, score in enumerate(scores):
        if score is not None and not is_nan_score(score) and score < threshold:
            reason = reasons[index] if index < len(reasons) else "unknown"
            prefix = reason.split(":", 1)[0].strip() or "unknown"
            clusters[prefix].append(
                {"index": index, "score": score, "reason": reason}
            )
    return dict(clusters)
```

逐样本复盘走 `per_sample(index)`：按下标从各指标分数列表取值，字典键为指标名。快照 per_sample(3) 为 answer_relevancy=0.960445、context_precision=1.0、context_recall=1.0、faithfulness=0.0；对照逐样本表，faithfulness 四样本为 `[1.0, 1.0, 0.5, 0.0]`，index=3 正是唯一失败样本。

**`mini_ragas/result.py · 第 82–94 行`（mini 内核）**

```python
    def aggregate(self) -> Dict[str, float]:
        """逐指标求均值（NaN 过滤；无有效样本返回 NaN）。

        Returns:
            ``{指标名: 均值}``。
        """
        return {name: mean(scores) for name, scores in self.scores.items()}

    def per_sample(self, index: int) -> Dict[str, float]:
        """取第 ``index`` 条样本在各指标上的得分。"""
        return {
            name: scores[index] for name, scores in self.scores.items()
        }
```

真实侧结果对象承载观测材料：`traces` 存 TraceDict 列表、`ragas_traces` 存内部指标执行 trace，`binary_columns` 标记二值列，`cost_cb` 为成本回调处理器；这些字段在 callbacks 与后端追踪体系中被消费，报告层读取的是聚合后的 scores 与逐样本分数。第三方观测平台（LangSmith、Langfuse、MLflow、Opik 等）在真实仓库 integrations 中以回调或追踪封装出现；Phoenix 等其余平台未在本仓库集成清单内，本教程未联网核验各平台当前接口与版本，接入时以对应平台官方文档为准。报告层只消费已固化的分数与理由，平台侧 trace 详情由回调链路单独保存，两者不混在同一结果模型里。

mini 报告内部的理由提取走 `_reasons`：从保留的 metric_results 容器取该指标的 MetricResult 列表，逐条取 reason 文本，未保留时返回空串；`is_nan_score` 局部复用 utils.is_nan，避免把 NaN 当成可比较分数。`to_markdown` 渲染两张表：聚合表每行是指标、均值、有效样本数，逐样本表每行是下标加各指标列；NaN 在两张表里都打印为 `nan`，有效样本数经 `filter_valid` 统计。快照 per_sample(3) 与逐样本表 index=3 行一一对应，证明下标对齐口径成立。

run_id 在 mini 由 `uuid.uuid4().hex[:12]` 派生，是 12 位 hex 字符串并被反引号包裹；跨运行不可复现，因此快照环境在渲染前把 `result.run_id` 覆盖为固定值 `"demo-run"`。真实侧 run_id 是可选 UUID，实验名经 callbacks 与后端追踪记录，结果对象本身不存实验名；回放报告或做快照断言时，应固定 run_id 或只断言分数列。

报告导出在真实侧分数据集与结果两条线：数据集提供 `to_csv`、`to_jsonl`、`from_jsonl`，无 `to_json`/`from_json`；JSONL 逐行 `json.dumps(sample, ensure_ascii=False) + "\n"`，回读逐行 `json.loads`。结果对象 `to_pandas` 在缺 pandas 时抛 ImportError、dataset 为 None 抛 ValueError，并断言 len(scores)==len(dataset)，scores_df 与 dataset_df 按 axis=1 concat。

**`src/ragas/dataset_schema.py · 第 288–300 行`（真实源码）**

```python
    def to_jsonl(self, path: t.Union[str, Path]):
        """Converts the dataset to a JSONL file."""
        with open(path, "w") as jsonlfile:
            for sample in self.to_list():
                jsonlfile.write(json.dumps(sample, ensure_ascii=False) + "\n")

    @classmethod
    def from_jsonl(cls: t.Type[T], path: t.Union[str, Path]) -> T:
        """Creates an EvaluationDataset from a JSONL file."""
        with open(path, "r") as jsonlfile:
            data = [json.loads(line) for line in jsonlfile]
        return cls.from_list(data)

```

实验对象层 `Experiment` 继承 DataTable，`DATATABLE_TYPE = "Experiment"`；`version_experiment` 经 GitPython 版本化实验，分支名 `ragas/{experiment_name}`，缺 GitPython 时给安装提示；`experiment` 装饰器返回 decorator，把函数包成实现 ExperimentProtocol 的 ExperimentWrapper，协议侧声明异步 `__call__` 与 `arun`。DataTable 是 list 语义容器，操作同步到所选后端（local/csv、local/jsonl、inmemory、gdrive 等），提供 load、from_pandas、save、to_pandas、train_test_split 等条目存取能力。结果成本接口 `total_tokens()` 与 `total_cost()` 在 cost_cb 为 None 时抛 ValueError，提示需向 evaluate 传 token_usage_parser；这与第 19 章记账口径一致。

这些是真实侧实验沉淀与版本对比的骨架；阈值门禁与 pass/fail 判定不在结果分析层，见第 22 章。观测对接上，真实侧 tracing 子包提供 Langfuse、MLflow 上报，把评测链路的提示词、模型调用与分数挂到追踪平台；其余第三方平台与评测对照工具本教程未联网核验，接入时以对应平台文档为准。

mini 的 `to_markdown` 先渲染「指标聚合」表（指标、均值、有效样本数），数据集存在时再渲染「逐样本得分」表（下标加各指标列），最后一行输出 `run_id: \`<run_id>\``。run_id 由 `uuid.uuid4().hex[:12]` 派生，是 12 位 hex 且被反引号包裹；快照与回放环境若做确定性断言，必须像 demo_21 那样在渲染前覆盖 `result.run_id = "demo-run"`，不要把 uuid 派生值写进固定断言。

### 四、动手验证

对应 demo 为 `demos/demo_21_report.py`，快照为 `outputs/expected/demo_21_report.txt`。运行命令：

```
python3 demos/run_all.py --check --only demo_21_report
```

快照实测要点：全量四指标聚合与逐样本表渲染；按 persona_name 切片；faithfulness 严格小于 0.5 聚类；第 4 条样本逐指标得分；JSONL 报告 4 行导出。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 聚合均值 | answer_relevancy=0.910667、context_precision=1.0、faithfulness=0.625、context_recall=1.0，有效样本数均 4 | NaN 过滤后算术平均 |
| 逐样本 faithfulness | `[1.0, 1.0, 0.5, 0.0]` | index=2 为 0.5，不进失败聚类 |
| persona 切片 | persona-1：faithfulness=1.0、answer_relevancy=0.91125；persona-2：faithfulness=0.25、answer_relevancy=0.910084 | 组内逐指标均值，NaN 过滤 |
| 失败聚类 | `cluster_0/1 claims supported by contexts: [{"index": 3, "reason": "0/1 claims supported by contexts", "score": 0.0}]` | 严格小于阈值；0.5 不计失败 |
| 逐样本复盘 | `per_sample_3: {"answer_relevancy": 0.960445, "context_precision": 1.0, "context_recall": 1.0, "faithfulness": 0.0}` | 下标与 dataset.samples 对齐 |
| JSONL 导出 | `jsonl_path: "<WORK>/demo_21/report.jsonl"`；`jsonl_lines: 4` | 逐行序列化样本与得分 |

快照聚合表中 context_precision 与 context_recall 同为 1.0，是演示样本上下文与真值对齐；faithfulness 0.625 由三条成功、一条失败（0/1 claims supported）折算。切片两组的 answer_relevancy 接近（0.91125 对 0.910084），差异来自反向问题与原问题的余弦均值，不能用切片均值差异推断维度优劣，需结合样本量与 reason 文本。

导出的 JSONL 每行是一条样本的完整记录：下标、样本字段与逐指标得分字典，回读时按行 json.loads 还原，可直接作为第 23 章反馈闭环的回归集输入，也可交给外部报告系统按指标列做二次统计。报告系统对接时要保留样本与分数的同序关系，缺失指标的样本在该指标列记 NaN，下游过滤口径与聚合口径保持一致。run_id 是运行标识而不是样本标识，跨运行对比时不要把它写进固定断言。

报告解读还要注意样本量：切片组内样本过少时，单条失败就能把均值拉低，切片均值需要结合组内有效样本数看；指标间也要交叉对照，忠实度低但检索召回正常，问题偏向生成环节，反之偏向检索环节。快照四指标有效样本数均为 4，属于演示规模，生产报告应按指标列标注样本量与 NaN 条数。

小实验（不改快照）：把聚类阈值改成 0.6，观察 index=2 的 0.5 分样本是否进入聚类；再改键函数按样本下标奇偶分组，核对组内均值口径。另可对照真实侧 `to_pandas` 的断言条件，理解 scores 与 dataset 长度不齐时结果对象会在装配层拒绝。

### 五、自测题与答案

1. `EvaluationResult` 包含哪些字段？结果对象上是否存在 prompts、token_usage、experiment_name 字段？
答：真实侧字段为 scores、dataset、binary_columns、cost_cb、traces、ragas_traces、run_id；无 prompts、token_usage、experiment_name 字段，experiment_name 走 callbacks 与后端追踪。证据：`src/ragas/dataset_schema.py#L412-L436`、`mini_ragas/result.py#L57-L78`。

2. `slice_scores` 的分组键由谁提供？组内聚合口径是什么？
答：分组键由调用方传入的键函数 `(sample, index) → 切片键` 给定，模块不内置 persona 维度；组内逐指标求均值，NaN 过滤，无有效样本返回 NaN。证据：`mini_ragas/report.py#L24-L49`、`outputs/expected/demo_21_report.txt` `slice_persona-1`、`slice_persona-2`。

3. `cluster_failures` 的失败判定边界是什么？0.5 分样本是否进入聚类？
答：判定为分数严格小于阈值；阈值 0.5 时 index=2 的 0.5 分样本不进聚类，仅 index=3、score=0.0、reason="0/1 claims supported by contexts" 进入。证据：`mini_ragas/report.py#L52-L78`、`outputs/expected/demo_21_report.txt` `cluster_0/1 claims supported by contexts`。

4. 快照默认四指标聚合与 per_sample(3) 分别是多少？
答：聚合 answer_relevancy=0.910667、context_precision=1.0、faithfulness=0.625、context_recall=1.0；per_sample(3) 为 answer_relevancy=0.960445、context_precision=1.0、context_recall=1.0、faithfulness=0.0。证据：`outputs/expected/demo_21_report.txt` 聚合表与 `per_sample_3`。

5. 数据集落盘支持哪些格式？结果对象的 run_id 为何不能写进确定性断言？
答：数据集支持 to_csv、to_jsonl、from_jsonl，无 to_json/from_json；run_id 由 `uuid.uuid4().hex[:12]` 派生为 12 位 hex 并被反引号包裹，跨运行不可复现，快照环境需在渲染前覆盖为固定值。证据：`src/ragas/dataset_schema.py#L288-L300`、`mini_ragas/result.py#L76-L78`、`mini_ragas/report.py#L135`。

## 第 22 章 CI 回归门禁：基线、阈值、对比与告警

### 一、本章目标与前置

读完本章应当能够：在本章「目标」与「源码讲解」两处明确声明——真实 ragas v0.4.4 没有内置阈值门禁，`validation.py` 只做列存在性与样本类型校验，CLI `evals --baseline` 仅展示 baseline 与 delta；说清 `Baseline`、`compare_runs`、`check_gate` 的数据结构与 delta 语义；背出快照基线、当前值、deltas、阈值判定与未知指标报错的逐字结果；理解阈值方向是「允许最小 delta」，delta 低于阈值即失败；并区分门禁逻辑与真实侧优化器（GeneticOptimizer、DSPyOptimizer）的用途。

前置知识：第 3 章聚合均值与 NaN 口径，第 21 章结果分析与实验对象，第 19 章 RunConfig 与失败降级。本章假定读者理解 CI 流水线中「上一版本基线」与「本次提交结果」的对比场景，也见过数值表格中 baseline 列与 delta 列的展示方式。

必须先划清的边界：真实仓库 v0.4.4 未实现指标阈值门禁、回归 pass/fail 判定或 CI 阻断逻辑。`validation.py` 的两个函数分别校验指标必选列是否在数据集特征内、指标是否适配样本轮次；CLI 的 `evals --baseline` 在表格里增加 baseline 列并计算 delta=current-baseline，箭头与颜色只做展示，不输出 build pass/fail。mini 的 `gate.py` 是教程在外部 CI 层自建门禁的镜像，不是 ragas 内置能力；生产门禁需要在评测之上的 CI 层自行组装基线存储、阈值表与阻断动作。

阈值口径本章固定为「允许最小 delta」：delta=当前均值−基线均值，阈值如 `-0.05` 表示允许相对基线最多回落 0.05；delta 低于阈值（更负）即判失败，任一失败项存在则 passed=False。

生产门禁的落地环节通常在评测之上的 CI 层：先从上一版本回归集或发布分支读出基线快照，再跑本次评测得到当前均值，组装对比结果后按阈值表逐项判定；失败项带基线值、当前值、delta、阈值与原因进入告警通道，而不是只抛一个布尔。阈值按指标区分容忍度：忠实度类指标回落容忍度低，检索排位类指标可结合样本量与置信区间放宽；基线快照需要覆盖本次全部指标，否则缺失指标的对比口径要在门禁配置里显式声明。真实仓库把基线存储、阈值表与阻断动作留给外部系统，mini 的 gate 模块只镜像对比与判定这两步。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Baseline | 评测基线：基线名称加逐指标均值快照 | mini `mini_ragas/gate.py` |
| ComparisonResult | 两次评测对比：基线均值、当前均值、逐指标 deltas | mini `mini_ragas/gate.py` |
| GateReport | 门禁判定报告：passed 布尔与失败项列表 | mini `mini_ragas/gate.py` |
| delta | 当前均值减基线均值；基线或当前为 NaN 时 delta 记 NaN | mini `mini_ragas/gate.py` |
| 阈值表 | `{指标名: 允许最小 delta}`；缺省 DEFAULT_THRESHOLDS 仅含 faithfulness=-0.05 | mini `mini_ragas/gate.py` |
| GateError | 门禁配置或对比口径非法；阈值指标在对比结果中不存在时上抛 | mini `mini_ragas/errors.py` |
| validate_required_columns | 校验指标必选列是否为数据集特征子集，缺列抛 ValueError | 真实 `src/ragas/validation.py` |
| validate_supported_metrics | 按样本类型校验指标是单轮还是多轮指标，不支持抛 ValueError | 真实 `src/ragas/validation.py` |

### 三、真实源码逐段讲解

先确认真实侧校验层的边界。`validation.py` 中 `get_supported_metric_type` 按样本类型返回 SINGLE_TURN.name 或 MULTI_TURN.name，否则 ValueError；`validate_required_columns` 取指标在该类型下的必选列，与数据集特征做子集校验，缺列抛 ValueError 并列出缺哪些列；`validate_supported_metrics` 按样本类型校验指标是否为对应轮次的 Metric，不支持抛 ValueError。`remap_column_names` 先反置 column_map 再 rename_columns。这几个函数全程只做列存在性与类型匹配，没有阈值比较或分数判定。

**`src/ragas/validation.py · 第 36–49 行`（真实源码）**

```python

def validate_required_columns(ds: EvaluationDataset, metrics: t.Sequence[Metric]):
    metric_type = get_supported_metric_type(ds)
    for m in metrics:
        required_columns = set(m.required_columns.get(metric_type, []))
        available_columns = set(ds.features())
        if not required_columns.issubset(available_columns):
            raise ValueError(
                f"The metric [{m.name}] that is used requires the following "
                f"additional columns {list(required_columns - available_columns)} "
                f"to be present in the dataset."
            )


```

校验顺序与指标契约对应：先判别数据集样本类型，再逐指标取该类型下的必选列做子集校验，最后校验指标类是否继承对应轮次基类；任一环节不满足都在评测打分之前拒绝，避免带缺列或缺类型的样本进入执行器。校验抛的是 ValueError 家族，与门禁层的 GateError 不是同一异常体系。

CLI 侧 `create_numerical_metrics_table` 在 has_baseline 时增加 Baseline 与 Delta 列；delta=current_value−baseline_value，箭头按正负选择，颜色按是否提升选择；表格里的 `passed` 变量只用于选择箭头颜色，不是构建门禁判定。命令 `evals` 接收 eval_file 位置参数、--dataset、--metrics（逗号分隔）、--baseline（可选基线实验名）、--name 参数，--baseline 缺省时表格只展示当前值；未找到阈值比较或 pass/fail 阻断逻辑。

**`src/ragas/cli.py · 第 54–83 行`（真实源码）**

```python
def create_numerical_metrics_table(
    metrics_data: Dict[str, Dict], has_baseline: bool = False
) -> Table:
    """Create a Rich table for numerical metrics."""
    table = Table(title="Numerical Metrics")

    # Add columns based on whether we have baseline comparison
    table.add_column("Metric", style="yellow", no_wrap=True)
    table.add_column("Current", justify="right")

    if has_baseline:
        table.add_column("Baseline", justify="right")
        table.add_column("Delta", justify="right")
        table.add_column("Gate", justify="center")

    for metric_name, values in metrics_data.items():
        current_value = values["current"]

        if has_baseline:
            baseline_value = values["baseline"]
            delta = current_value - baseline_value

            is_improvement = delta > 0
            # Format delta with arrow and color
            arrow = "▲" if delta > 0 else "▼"
            delta_str = f"{arrow}{abs(delta):.3f}"
            delta_color = "green" if is_improvement else "red"

            # Determine if test passes (allow small regression)
            passed = is_improvement or abs(delta) < 0.01
```

CLI 输出的 Delta 列按三位小数格式化，提升用绿色箭头、回落用红色箭头；颜色规则里 `abs(delta) < 0.01` 视为持平，这是展示层的小抖动容错，不构成阈值门禁。CI 若需要阻断，必须在调用 CLI 之外自行读取本次与基线均值、按阈值表判定，CLI 本身不返回 build pass/fail 状态。

真实侧另有 optimizers 子包：GeneticOptimizer 内嵌 ReverseEngineerPrompt、CrossOverPrompt 等做提示词优化，DSPyOptimizer 封装 DSPy 优化器；`InstructionConfig` 默认 optimizer 为 GeneticOptimizer，`DEFAULT_OPTIMIZER_CONFIG = {"max_steps": 100}`；`Loss` 抽象 `__call__(predicted, actual) -> float`，供优化器作为优化目标。这些是评测之后的提示词优化链路，与评测门禁是两件事，不要把优化器当成内置回归门禁。

边界结论可以从三条源码证据闭合：validation.py 两个函数只做列存在性与样本类型校验；cli.py 的基线表格只算 delta 并按差值着色；optimizers 子包服务于提示词优化而非评测阻断。仓库内未找到阈值比较、回归 pass/fail 判定或 CI 阻断实现，门禁必须在外部 CI 层组装。mini gate 模块对比的是两个均值字典，不读模型调用、不连样本库，只镜像阈值判定这一步。

mini 侧 `Baseline` 是数据类，持 name 与 scores 字典；`ComparisonResult` 持 baseline、current、deltas 三个字典；`GateReport` 持 passed 布尔与 failures 失败项列表。`DEFAULT_THRESHOLDS = {"faithfulness": -0.05}` 是教学示例口径，不是真实仓库默认值。

**`mini_ragas/gate.py · 第 26–40 行`（mini 内核）**

```python
DEFAULT_THRESHOLDS: Dict[str, float] = {"faithfulness": -0.05}


@dataclass
class Baseline:
    """评测基线：指标均值快照。

    Attributes:
        name: 基线名称（如 ``"release-v1"``）。
        scores: ``{指标名: 基线均值}``。
    """

    name: str
    scores: Dict[str, float]

```

`compare_runs` 接收基线与当前结果（EvaluationResult 或均值字典），当前结果经 `_as_aggregate` 归一为均值字典；指标集合取基线与当前的并集排序，任一指标基线或当前为 None/NaN 时 delta 记 NaN，否则 `round(cur - base, 6)`。快照基线 main：faithfulness=0.7、answer_relevancy=0.9、context_precision=1.0、context_recall=1.0；当前 faithfulness=0.625；deltas 为 faithfulness=-0.075、answer_relevancy=0.010667、context_precision=0.0、context_recall=0.0。

**`mini_ragas/gate.py · 第 77–103 行`（mini 内核）**

```python
def compare_runs(
    baseline: Baseline,
    current: Union[EvaluationResult, Dict[str, float]],
) -> ComparisonResult:
    """对比基线与当前评测，计算逐指标 delta。

    Args:
        baseline: 基线快照。
        current: 当前评测结果或均值字典。

    Returns:
        ``ComparisonResult``；基线或当前缺失 / NaN 的指标 delta 记 NaN。
    """
    current_scores = _as_aggregate(current)
    deltas: Dict[str, float] = {}
    for metric in sorted(set(baseline.scores) | set(current_scores)):
        base = baseline.scores.get(metric)
        cur = current_scores.get(metric)
        if base is None or is_nan(base) or cur is None or is_nan(cur):
            deltas[metric] = float("nan")
        else:
            deltas[metric] = round(cur - base, 6)
    return ComparisonResult(
        baseline=dict(baseline.scores),
        current=current_scores,
        deltas=deltas,
    )
```

`compare_runs` 对基线或当前缺失、或任一为 NaN 的指标记 delta=NaN，不在对比结果里凭空补基线；当前缺失的指标同理。delta 为 NaN 的指标在门禁判定中单列失败项，reason 为 "score is NaN"，而不是当作持平通过。

`check_gate` 接收对比结果与可选阈值表，缺省取 DEFAULT_THRESHOLDS；先遍历阈值规则，指标不在 comparison.deltas 中抛 `GateError: metric not present in comparison: 'nope'`；delta 为 NaN 时记失败项 reason="score is NaN"；否则 `delta < threshold` 时收入失败项，reason 为 `delta {delta} below threshold {threshold}`。任一失败项存在则 passed=False。

**`mini_ragas/gate.py · 第 106–151 行`（mini 内核）**

```python
def check_gate(
    comparison: ComparisonResult,
    thresholds: Optional[Dict[str, float]] = None,
) -> GateReport:
    """按阈值判定门禁是否通过。

    Args:
        comparison: 对比结果。
        thresholds: ``{指标名: 允许最小 delta}``；缺省 ``DEFAULT_THRESHOLDS``。

    Returns:
        ``GateReport``；任一受检指标 delta 低于阈值即 ``passed=False``。

    Raises:
        GateError: 阈值中的指标在对比结果中不存在。
    """
    rules = dict(thresholds if thresholds is not None else DEFAULT_THRESHOLDS)
    failures: List[Dict[str, Any]] = []
    for metric, threshold in rules.items():
        if metric not in comparison.deltas:
            raise GateError(f"metric not present in comparison: {metric!r}")
        delta = comparison.deltas[metric]
        if is_nan(delta):
            failures.append(
                {
                    "metric": metric,
                    "baseline": comparison.baseline.get(metric),
                    "current": comparison.current.get(metric),
                    "delta": float("nan"),
                    "threshold": threshold,
                    "reason": "score is NaN",
                }
            )
            continue
        if delta < threshold:
            failures.append(
                {
                    "metric": metric,
                    "baseline": comparison.baseline.get(metric),
                    "current": comparison.current.get(metric),
                    "delta": delta,
                    "threshold": threshold,
                    "reason": f"delta {delta} below threshold {threshold}",
                }
            )
    return GateReport(passed=not failures, failures=failures)
```

阈值表中的指标必须在对比结果里存在，这是配置期错误而不是分数失败；未知指标名在门禁构造阶段就应暴露，避免把没被测的指标漏判为通过。失败项字典含 metric、baseline、current、delta、threshold、reason 六个字段，可直接进入 CI 日志或告警卡片。

阈值方向必须讲反不得：阈值 `-0.05` 表示允许 faithfulness 相对基线回落不超过 0.05，当前 delta=-0.075 低于 -0.05，快照 `passed_strict=false`，失败项含 baseline=0.7、current=0.625、delta=-0.075、threshold=-0.05、reason="delta -0.075 below threshold -0.05"；放宽到 `-0.1` 时 -0.075 未低于 -0.1，`passed_relaxed=true`、`failures_relaxed=[]`。未知指标 `nope` 触发 GateError；阈值表中的指标必须在对比结果里存在，这是配置期错误而不是分数失败。

生产落地时基线通常来自上一版本回归集评测结果或发布分支快照，阈值按指标区分：生成侧忠实度类指标回落容忍度低，检索侧排位类指标可结合样本量放宽。门禁判定要在外部 CI 层读取基线存储、跑本次评测、组装 ComparisonResult 后调用；告警通道接入失败项列表，而不是只看 passed 布尔。

基线选择有两种常见口径：固定基线（上一发布版本的回归集分数）回答「相对上版是否退化」，滚动基线（最近一次主分支评测）回答「相对主干是否退步」；前者稳定、不受主干波动干扰，后者对新退化更敏感。两种基线都要随样本集版本固化，样本集扩充后旧基线只代表旧样本集上的水平，不能与新样本集结果直接相减。门禁阈值应与基线口径配套定义，避免固定基线配滚动样本集造成系统性回落。基线快照同样需要版本号与样本集版本留痕，回滚评测环境时先还原样本集与 judge 版本，再比较分数。

### 四、动手验证

对应 demo 为 `demos/demo_22_ci_gate.py`，快照为 `outputs/expected/demo_22_ci_gate.txt`。运行命令：

```
python3 demos/run_all.py --check --only demo_22_ci_gate
```

快照实测要点：基线与当前对比 deltas；严格阈值 -0.05 判定不通过；放宽 -0.1 判定通过；未知指标阈值报错；默认阈值表打印。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 基线快照 | `baseline: {"answer_relevancy": 0.9, "context_precision": 1.0, "context_recall": 1.0, "faithfulness": 0.7}` | Baseline("main", scores) |
| 当前结果 | `current: {"answer_relevancy": 0.910667, "context_precision": 1.0, "context_recall": 1.0, "faithfulness": 0.625}` | 来自同一批 mini 样本评测 |
| deltas | `{"answer_relevancy": 0.010667, "context_precision": 0.0, "context_recall": 0.0, "faithfulness": -0.075}` | delta=当前−基线，保留 6 位 |
| 严格阈值 | `passed_strict: false`；failure：baseline 0.7、current 0.625、delta -0.075、threshold -0.05、reason="delta -0.075 below threshold -0.05" | -0.075 低于 -0.05 |
| 放宽阈值 | `passed_relaxed: true`；`failures_relaxed: []` | -0.075 未低于 -0.1 |
| 未知指标 | `unknown_metric_error: "GateError: metric not present in comparison: 'nope'"` | 配置期错误，非分数失败 |
| 默认阈值表 | `default_thresholds: {"faithfulness": -0.05}` | 教学示例口径，非真实仓库默认值 |

快照里 context_precision 与 context_recall 的 delta 为 0.0，说明两条检索侧指标在当前样本集上与基线持平；answer_relevancy 微升 0.010667，不构成回落。门禁只对阈值表列出的指标判定，未列入表的指标不参与阻断；基线或当前缺失的指标在 mini 中记 delta=NaN（不计为持平），真实侧对比时需确认基线快照覆盖本次全部指标。

基线快照要随发布版本固化，避免用当前波动结果覆盖历史基线；阈值表在样本量扩大或指标口径调整后需要重新评审，否则门禁会长期误放或误拦。失败项除 delta 外还应保留样本量与失败 reason 摘要，供下游判断回落是样本噪声还是真实退化；门禁通过不等于系统质量达标，只表示本次未越过预设容忍带。

接入 CI 时判定链路分三步：先跑本次评测得到均值字典，再与已固化基线组装对比结果，最后按阈值表产出 GateReport；CI 脚本按 passed 决定阻断，失败项与 delta 明细写入日志。阈值表未覆盖的指标只展示不阻断；新指标上线时先观察若干轮波动，再决定是否纳入门禁与容忍带取值。

小实验（不改快照）：把阈值改成 0.0，观察 faithfulness -0.075 是否判失败；再向阈值表加一个对比结果里不存在的指标名，核对 GateError 文案。另可对照真实侧 CLI 表格的 delta 展示，理解颜色判定与门禁判定是两层。

### 五、自测题与答案

1. 真实 ragas v0.4.4 是否内置阈值门禁？validation.py 与 CLI 分别做什么？
答：没有内置阈值门禁；validation.py 只做列存在性与样本类型校验（validate_required_columns、validate_supported_metrics），CLI `evals --baseline` 仅在表格展示 baseline 与 delta，无 pass/fail 阻断；gate.py 是 mini 教学补充。证据：`src/ragas/validation.py#L36-L63`、`src/ragas/cli.py#L54-L92`、`mini_ragas/gate.py#L1-L13`。

2. `compare_runs` 如何计算 delta？基线或当前为 NaN 时如何处理？
答：当前结果归一为均值字典后，指标集合取并集排序，非空非 NaN 时 `round(cur - base, 6)`，任一为 None/NaN 时 delta 记 NaN；快照 deltas 为 faithfulness=-0.075、answer_relevancy=0.010667、context_precision=0.0、context_recall=0.0。证据：`mini_ragas/gate.py#L77-L103`、`outputs/expected/demo_22_ci_gate.txt` `deltas`。

3. 阈值语义是什么？快照严格阈值与放宽阈值的判定结果分别是什么？
答：阈值是允许的最小 delta，delta 低于阈值即失败；`{"faithfulness": -0.05}` 下 `passed_strict=false`（failure delta -0.075 below threshold -0.05），放宽到 `-0.1` 下 `passed_relaxed=true`、`failures_relaxed=[]`。证据：`mini_ragas/gate.py#L106-L151`、`outputs/expected/demo_22_ci_gate.txt` `passed_strict`、`passed_relaxed`。

4. 阈值表中的指标在对比结果里不存在时抛什么异常？文案逐字是什么？
答：抛 GateError，文案逐字为 `metric not present in comparison: 'nope'`；这是配置期错误，不是分数失败。证据：`mini_ragas/gate.py#L124-L126`、`outputs/expected/demo_22_ci_gate.txt` `unknown_metric_error`。

5. DEFAULT_THRESHOLDS 的取值是什么？真实侧 optimizers 子包是否属于评测门禁？
答：`DEFAULT_THRESHOLDS = {"faithfulness": -0.05}`，教学示例口径；optimizers 子包的 GeneticOptimizer、DSPyOptimizer 是评测之后的提示词优化链路，不属于内置回归门禁。证据：`mini_ragas/gate.py#L26`、`src/ragas/optimizers/genetic.py#L129-L141`、`src/ragas/config.py#L30-L33`。

## 第 23 章 生产反馈闭环：bad case 到数据集到回归

### 一、本章目标与前置

读完本章应当能够：明确声明 `feedback.py` 是 mini 教学补充——真实仓库只提供数据集存取与 `required_columns` 契约，不内置 bad case 挖掘与回写流程；讲清 `bad_cases` 的失败判定（分数严格低于阈值）、`bad_cases_to_samples` 的深拷贝语义、`append_to_dataset` 的追加口径；背出快照中 bad case 下标与分数、新样本数、首条 user_input、数据集长度变化、回归聚合与 delta、JSONL 行数；说明闭环四步（挖掘→深拷贝回写→回归集固化→下一轮评测）与回归集只增不减的工程理由；并对照真实侧样本类型判别、JSONL 存取与后端注册入口。

前置知识：第 1 章 SingleTurnSample/MultiTurnSample 与 EvaluationDataset 存取，第 3 章逐样本 reason 文本，第 21 章结果切片与导出，第 22 章基线与门禁。本章假定读者理解「历史失败样本应固化进回归集，防止同类问题在后续版本复发」的测试集管理思路。

生产反馈闭环回答的是评测之后的问题：本轮跑出来的低质量样本怎么沉淀成下一轮的回归用例；人工标注或线上反馈如何回灌成标准样本；追加进数据集的样本会不会与原样本共享可变对象；回归集在版本迭代中如何只增不减。真实侧在这一环提供的是数据集存取、必选列契约与后端同步能力，挖掘、聚类、回写与门禁流程需要在评测 Harness 外部组装；mini 的 feedback 模块是这条闭环的教学镜像。

样本深拷贝是闭环里最容易出隐蔽 bug 的位置：回写数据集时若直接引用原样本的可变字段（上下文列表、消息序列、参考调用），后续修改新样本会污染原样本与已沉淀快照。mini 用 deepcopy 复制字段再构造新实例，多轮样本保留消息序列与参考字段，保证新旧样本不共享可变对象。

反馈闭环的输入不只有自动挖掘的低分项：线上人工点赞点踩、标注复核、失败工单都可以作为信号源；闭环输出是只增不减的回归数据集，每轮迭代在同一批历史样本上回归，确认问题修复且未引入新回归。自动挖掘只解决「找出低分样本」，人工复核环节决定哪些样本进入回归集、是否需要补参考真值；未复核直接回写会把 judge 误判固化进集合。mini 演示的是挖掘、克隆、追加、回归四步骨架，样本库存储、复核流程与版本对齐在生产侧对接内部系统。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| bad_cases | 挖掘指定指标下分数严格低于阈值的样本，返回下标、分数、理由列表 | mini `mini_ragas/feedback.py` |
| bad_cases_to_samples | 把 bad case 深拷贝为新样本列表，可安全追加进数据集 | mini `mini_ragas/feedback.py` |
| append_to_dataset | 逐条把样本追加进数据集，返回追加条数 | mini `mini_ragas/feedback.py` |
| 深拷贝回写 | deepcopy 原样本字段后构造新实例，新旧样本不共享可变对象 | mini `mini_ragas/feedback.py` |
| 回归集 | 固化历史失败样本的评测数据集，版本迭代中只增不减，下一轮评测回归 | mini `mini_ragas/schema.py` |
| from_list 类型判别 | 首条含 user_input 且为 list 则按 MultiTurnSample 构造，否则 SingleTurnSample | 真实 `src/ragas/dataset_schema.py` |
| 后端注册 | entry points 注册 local/csv、local/jsonl、inmemory、gdrive 后端 | 真实 `src/ragas/backends/registry.py` |
| 标注结构 | PromptAnnotation、SampleAnnotation、MetricAnnotation 支撑人工反馈回标 | 真实 `src/ragas/dataset_schema.py` |

### 三、真实源码逐段讲解

先看真实侧数据集入口的类型判别。`EvaluationDataset.from_list(data, backend=None, name=None)` 自动判别：首条含 `user_input` 且为 list 则按 MultiTurnSample 构造，否则按 SingleTurnSample；返回 `cls(samples=samples, backend=backend, name=name)`。生产日志回灌时，需先把对话历史、工具调用、参考主题映射到两类样本的字段。

**`src/ragas/dataset_schema.py · 第 391–407 行`（真实源码）**

```python
    def from_list(
        cls,
        data: t.List[t.Dict],
        backend: t.Optional[str] = None,
        name: t.Optional[str] = None,
    ) -> EvaluationDataset:
        samples = []
        if all(
            "user_input" in item and isinstance(data[0]["user_input"], list)
            for item in data
        ):
            samples.extend(MultiTurnSample(**sample) for sample in data)
        else:
            samples.extend(SingleTurnSample(**sample) for sample in data)
        return cls(samples=samples, backend=backend, name=name)

    def __repr__(self) -> str:
```

判别条件以首条样本为准：当全部条目都带 user_input 且首条 user_input 为列表时，整批按多轮构造；任一条件不满足则按单轮构造。单轮样本字段围绕查询、检索上下文、回答、参考真值，多轮样本 user_input 是消息对象列表，另携带参考工具调用与参考主题；回灌日志前先把多轮对话序列整理成消息列表，不要把整段对话拼成字符串。

数据集落盘走 JSONL：`to_jsonl` 逐行 `json.dumps(sample, ensure_ascii=False) + "\n"`，`from_jsonl` 逐行 `json.loads` 回读；无 to_json/from_json 接口。`from_pandas` 把 DataFrame 转 DataTable，`save()` 经后端持久化，`load(name, backend, ...)` 回读；后端由 registry 从 entry points 发现，入口点注册 local/csv、local/jsonl、inmemory、gdrive。

**`src/ragas/dataset_schema.py · 第 288–300 行`（真实源码）**

```python
    def to_jsonl(self, path: t.Union[str, Path]):
        """Converts the dataset to a JSONL file."""
        with open(path, "w") as jsonlfile:
            for sample in self.to_list():
                jsonlfile.write(json.dumps(sample, ensure_ascii=False) + "\n")

    @classmethod
    def from_jsonl(cls: t.Type[T], path: t.Union[str, Path]) -> T:
        """Creates an EvaluationDataset from a JSONL file."""
        with open(path, "r") as jsonlfile:
            data = [json.loads(line) for line in jsonlfile]
        return cls.from_list(data)

```

`DataTable` 在 list 语义之上同步后端操作：保存与回读经后端类完成，后端注册表按名查找并支持别名；本地文件后端以 JSONL 或 CSV 落盘，内存后端不落盘，gdrive 为可选依赖。回归集固化到本地 JSONL 后，下一轮评测从 `from_jsonl` 回读，样本顺序与字段保持一致。

指标必选列决定生产日志抽取哪些字段：`Metric.required_columns` 以 `_required_columns: Dict[MetricType, Set[str]]` 声明，property 把 MetricType key 转成指标名字符串；`validate_required_columns` 据此校验。人工反馈回标在真实侧有三类结构：PromptAnnotation（prompt_input/prompt_output/edited_output）、SampleAnnotation（metric_input/metric_output/prompts/is_accepted/target）、MetricAnnotation（聚合标注）。这些是反馈数据与评测结果对齐的数据契约，mini 侧只保留逐样本 reason 文本。

三类标注分别对应不同粒度：PromptAnnotation 记提示词版本与人工改写，SampleAnnotation 记单条样本的指标输入、输出与是否接受，MetricAnnotation 记整组指标的聚合判断；生产闭环通常先把 judge 低分样本推入人工复核队列，复核接受则保留原样本、复核拒绝则修正样本字段或标注真值。真实仓库提供这三类结构与数据集存取，不提供队列、审核流与自动挖掘；这些在外部系统实现，mini 模块只保留样本克隆与追加两步机制。

mini 的 `bad_cases` 先校验指标在结果 scores 中存在，否则 ValidationError；遍历分数列表，None/NaN 跳过，分数严格小于阈值时收入 `{index, score, reason}`，reason 从保留的 MetricResult 取。快照 faithfulness<0.5 命中 index=3、score=0.0、reason="0/1 claims supported by contexts"。

**`mini_ragas/feedback.py · 第 32–63 行`（mini 内核）**

```python
def bad_cases(
    result: EvaluationResult,
    metric: str,
    threshold: float,
) -> List[Dict[str, Any]]:
    """挖掘指定指标下分数低于阈值的 bad case。

    Args:
        result: 评测结果。
        metric: 指标名。
        threshold: 失败阈值。

    Returns:
        ``[{index, score, reason}, ...]``，按样本序号升序。
    """
    if metric not in result.scores:
        raise ValidationError(f"metric not present in result: {metric!r}")
    scores = result.scores[metric]
    reasons = _reasons(result, metric)
    cases: List[Dict[str, Any]] = []
    for index, score in enumerate(scores):
        if score is None or is_nan(score):
            continue
        if score < threshold:
            cases.append(
                {
                    "index": index,
                    "score": score,
                    "reason": reasons[index] if index < len(reasons) else "",
                }
            )
    return cases
```

挖掘阈值与指标口径要和第 21 章报告聚类保持一致：严格小于阈值，0.5 分样本不命中；分数为 NaN 的失败样本不参与低分挖掘，单独在执行器降级口径中追踪。命中列表按样本下标升序，保证回写顺序与原始数据集对齐。

`_clone_sample` 按类型深拷贝：SingleTurnSample 经 `deepcopy(sample.to_dict())` 构造新实例；MultiTurnSample 先把消息序列逐条经 `_message_from_dict` 重建，再 deepcopy 其余字段并弹出 user_input，构造多轮新样本；类型不识别抛 ValidationError。`bad_cases_to_samples` 按 case 下标取数据集样本并克隆，返回新样本列表；`append_to_dataset` 逐条 `dataset.append(sample)` 并计数。

**`mini_ragas/feedback.py · 第 72–106 行`（mini 内核）**

```python
def _clone_sample(sample: Sample) -> Sample:
    """深拷贝样本为新实例（字段不与原样本共享可变对象）。"""
    if isinstance(sample, SingleTurnSample):
        return SingleTurnSample(**deepcopy(sample.to_dict()))
    if isinstance(sample, MultiTurnSample):
        messages = [_message_from_dict(m.to_dict()) for m in sample.user_input]
        payload = deepcopy(sample.to_dict())
        payload.pop("user_input")
        return MultiTurnSample(user_input=messages, **payload)
    raise ValidationError(f"unsupported sample type: {type(sample).__name__}")


def bad_cases_to_samples(
    result: EvaluationResult,
    dataset: EvaluationDataset,
    metric: str,
    threshold: float,
) -> List[Sample]:
    """把 bad case 还原为新样本列表（深拷贝，可安全追加进数据集）。

    Args:
        result: 评测结果。
        dataset: 与结果对齐的数据集。
        metric: 指标名。
        threshold: 失败阈值。

    Returns:
        新样本列表。
    """
    cases = bad_cases(result, metric, threshold)
    samples: List[Sample] = []
    for case in cases:
        index = case["index"]
        samples.append(_clone_sample(dataset.samples[index]))
    return samples
```

深拷贝保证新旧样本不共享上下文列表、消息序列、参考调用等可变对象；后续对新样本字段的修改不会回写到原样本或已沉淀快照。多轮样本的消息次序、参考工具调用与参考主题随克隆保留，下一轮评测仍按原对话形状打分。追加只增不减，历史样本不被新样本覆盖。

闭环四步在快照中对应四段：第一步在生产或评测集上跑指标，按阈值挖 bad case；第二步把 bad case 深拷贝为新样本，字段不与原样本共享可变对象；第三步追加进回归数据集，随版本迭代持续保留；第四步下一轮评测回归同一批样本，确认问题修复且未引入新回归。快照新样本数=1，首条 user_input="智能调度系统由哪个部门运维？"；数据集长度 4→5，追加 1 条；回归 aggregate faithfulness 从 0.625 降到 0.5，delta=-0.125；regression.jsonl 共 5 行。

回归集只增不减的理由是：被固化的失败样本对应已暴露的检索或生成缺陷，若下一轮从集合中移除，同类问题可能在新版本复发。追加新样本不改动历史样本；多轮样本的消息次序与参考工具调用、参考主题随克隆保留，下一轮评测仍按原对话形状打分。生产侧可对接内部样本库：bad case 经人工复核后回写，阈值与指标按第 22 章门禁口径联动。

新样本的来源除自动挖掘低分外，还有合成测试集链路：TestsetGenerator 从文档或块经 single-hop、multi-hop 合成查询样本；合成样本补参考真值后可进入回归集，与线上挖掘样本互补。闭环里样本字段对齐到 SingleTurnSample 或 MultiTurnSample 契约，必选列缺失时由校验层在打分前拒绝；回写前先确认样本类型与指标类型匹配，避免多轮样本被单轮指标跳过。

### 四、动手验证

对应 demo 为 `demos/demo_23_feedback_loop.py`，快照为 `outputs/expected/demo_23_feedback_loop.txt`。运行命令：

```
python3 demos/run_all.py --check --only demo_23_feedback_loop
```

快照实测要点：首轮评测聚合与 bad case 挖掘；bad case 还原为深拷贝新样本；回写后长度 4→5；回归聚合对比；回归数据集 JSONL 落盘 5 行。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 首轮聚合 | `old_aggregate: {"faithfulness": 0.625}` | 仅 faithfulness 指标参与闭环演示 |
| bad case | `[{"index": 3, "reason": "0/1 claims supported by contexts", "score": 0.0}]` | 严格小于阈值 0.5 |
| 新样本 | `new_sample_count: 1`；`first_user_input: "智能调度系统由哪个部门运维？"` | 深拷贝克隆，非原样本引用 |
| 回写长度 | `len_before: 4`；`appended: 1`；`len_after: 5` | 逐条 append 计数 |
| 回归聚合 | `new_aggregate: {"faithfulness": 0.5}`；`aggregate_delta: {"faithfulness": -0.125}` | 回归集加入失败样本后均值被拉低 |
| JSONL 落盘 | `jsonl_path: "<WORK>/demo_23/regression.jsonl"`；`jsonl_lines: 5` | 逐行序列化 5 条样本 |

快照中 faithfulness 从 0.625 降到 0.5，是因为回归集加入了一条 0.0 分样本：原 4 条为两条 1.0、一条 0.5、一条 0.0，均值 2.5/4=0.625；追加克隆的 0.0 样本后为两条 1.0、一条 0.5、两条 0.0，均值 2.5/5=0.5。这个下降是回归集固化失败样本的预期结果，不代表系统变差；下一轮检索或提示词修复后，该样本分数回升，聚合才会回到基线以上。

生产对接时闭环还要补三件事：bad case 经人工复核再入回归集，避免 judge 误判被固化；回归集按版本落盘留痕，新增样本带来源标注；每轮回归对比基线与本次聚合，失败项接入第 22 章门禁告警。真实仓库不内置这套挖掘与回写流程，mini 模块只镜像样本克隆与追加两步，样本库存储、复核队列与版本管理在外部系统完成。

小实验（不改快照）：在追加样本后修改新样本的 retrieved_contexts，核对原样本对应字段是否被改动；再把 bad case 阈值改成 0.0，观察命中列表是否清空。另可对照真实侧 SampleAnnotation 结构，理解人工复核字段在生产回灌时落在哪类样本对象上。

### 五、自测题与答案

1. 真实仓库是否内置 bad case 挖掘与回写流程？feedback.py 的定位是什么？
答：真实仓库只提供数据集存取与 required_columns 契约，不内置挖掘与回写；feedback.py 是 mini 教学补充，演示闭环四步，生产侧可对接内部样本库。证据：`mini_ragas/feedback.py#L1-L11`、`PITFALLS_part3.md` P3-10。

2. 快照中命中的 bad case 下标、分数与理由是什么？新样本数与首条 user_input 是什么？
答：index=3、score=0.0、reason="0/1 claims supported by contexts"；new_sample_count=1，首条 user_input="智能调度系统由哪个部门运维？"。证据：`mini_ragas/feedback.py#L32-L63`、`outputs/expected/demo_23_feedback_loop.txt` `bad_cases`、`new_sample_count`、`first_user_input`。

3. 回写样本是否与原样本共享可变对象？多轮样本如何克隆？
答：不共享；SingleTurnSample 经 deepcopy(to_dict) 构造新实例，MultiTurnSample 先逐条重建消息序列、再 deepcopy 其余字段并弹出 user_input 构造，参考字段随克隆保留。证据：`mini_ragas/feedback.py#L72-L81`、`KERNEL_NOTES.md` 第 14 条。

4. 回写前后数据集长度、回归聚合与 delta 分别是多少？regression.jsonl 几行？
答：len_before=4、appended=1、len_after=5；new_aggregate faithfulness=0.5，aggregate_delta faithfulness=-0.125；regression.jsonl 5 行。证据：`outputs/expected/demo_23_feedback_loop.txt` `len_before`、`appended`、`len_after`、`new_aggregate`、`aggregate_delta`、`jsonl_lines`。

5. 回归集为什么只增不减？生产日志回灌时样本类型如何判别？
答：历史失败样本对应已暴露的缺陷，移除后同类问题可能在新版本复发，因此固化保留；from_list 判别首条 user_input 为 list 则按 MultiTurnSample、否则 SingleTurnSample。证据：`src/ragas/dataset_schema.py#L391-L407`、`outputs/expected/demo_23_feedback_loop.txt` 闭环步骤说明。

## 第 24 章 常见误区与面试表达：指标不是目标、judge 不是真值

### 一、本章目标与前置

读完本章应当能够：把全书二十四章收敛到「指标不是目标、judge 不是真值」两条主线；背出七类常见误区及其源码或快照证据；按「问题—机制—取舍—证据」四段式组织回答，引用本书具体源码行号与快照数字；给出 30 秒与 2 分钟两档自述模板；准备 HR 与面试官可能追问的六个问题；并能用两条复现命令（25 个案例、341 条测试）与四个代表性快照数字证明教学镜像的可复现性。

前置知识：第 1–23 章全部内容，尤其是指标必选列、NaN 口径、Judge/嵌入替代、执行层默认值、门禁与闭环边界。本章不配 demo，动手验证小节引用前面案例的快照与测试命令，不新造案例。

面试中最容易被问倒的不是某个指标公式，而是对评测边界的判断：指标分数是系统质量的代理读数，不是事实真值；judge 模型的判定是被评测对象之一，不是标注标准答案；聚合均值会掩盖样本级失败；检索侧高分可能被重复上下文虚抬；分块粒度跨实验不可比；教学镜像的规则近似不能当成真实判定；教学补充模块不能说成 ragas 内置能力。本章把这些误区逐条对应到源码位置与快照数字，再给出可直接套用的表达结构。

回答这类问题的主线是先承认评测的代理性质，再讲指标受哪些环节影响，最后给可核验的证据：指标读数量化的是当前样本集、当前 judge、当前上下文构成下的相对水平，换样本集或换 judge 后读数不能直接横向比较。判断一套评测 Harness 是否靠谱，看它有没有把样本契约、失败降级、聚合口径、基线对比与反馈闭环讲清楚，而不是看某个指标分数高低。

需要始终守住的口径：真实侧源码只读不装不跑，mini 数值只演示流程与回归快照；第三方对照框架本教程未联网核验，不写版本号与 benchmark 数字；本书提到的所有阈值、默认值与错误文案都有源码锚点，回答时先讲机制再讲取舍，最后给证据。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 指标不是目标 | 指标是质量代理读数，受 judge 偏差、上下文构成、分块粒度影响，不能等同事实真值 | 全书指标章节 |
| judge 不是真值 | 判定 LLM 是被评测对象之一，其输出需结合人工复核与多轮一致性，不能当作标准答案 | 真实 `src/ragas/llms/base.py` |
| 样本级失败 | 聚合均值之外逐样本查看 NaN、0 分与 reason 文本，定位共性问题 | mini `mini_ragas/result.py` |
| 重复上下文虚高 | 重复或噪声上下文拉高精度类指标，需结合 recall 与实体召回交叉看 | 真实 `src/ragas/metrics/` |
| 双轨指标实现 | legacy 顶层 `_*.py` 与 modern `collections/` 并存，旧名经 `_DEPRECATED_METRICS` 兼容 | 真实 `src/ragas/metrics/__init__.py` |
| 遥测开关 | 环境变量 `RAGAS_DO_NOT_TRACK` 关闭遥测；开发者调试变量为 `__RAGAS_DEBUG_TRACKING` | 真实 `src/ragas/_analytics.py` |
| 异常家族 | RagasException 家族（runner/parser/LLM 未完成）与 RagasError 家族（校验/重复/未找到/资源缺失） | 真实 `src/ragas/exceptions.py` |
| 教学补充边界 | gate.py、feedback.py 为 mini 教学镜像，真实仓库无内置阈值门禁与 bad case 回写 | mini `mini_ragas/gate.py`、`feedback.py` |

### 三、真实源码逐段讲解

先看指标实现的双轨口径。真实侧顶层 `metrics/_*.py` 是旧实现，`metrics/collections/` 是新组件架构实现；`metrics/__init__.py` 用 `_DEPRECATED_METRICS` 映射旧类名与实例名到新实现，经模块 `__getattr__` 向后兼容访问，注释指明具体指标应从 `ragas.metrics.collections` 导入。回答指标体系问题时，不要说旧路径已删除不可用，也不要说两份代码是同一副本。

**`src/ragas/metrics/__init__.py · 第 124–140 行`（真实源码）**

```python

# Mapping of deprecated metric names to their actual implementations
_DEPRECATED_METRICS = {
    # Specific metric classes and instances (deprecated, use ragas.metrics.collections)
    "AnswerAccuracy": _AnswerAccuracy,
    "AnswerCorrectness": _AnswerCorrectness,
    "answer_correctness": _answer_correctness,
    "AnswerRelevancy": _AnswerRelevancy,
    "answer_relevancy": _answer_relevancy,
    "AnswerSimilarity": _AnswerSimilarity,
    "answer_similarity": _answer_similarity,
    "AspectCritic": _AspectCritic,
    "BleuScore": _BleuScore,
    "ChrfScore": _ChrfScore,
    "ContextEntityRecall": _ContextEntityRecall,
    "context_entity_recall": _context_entity_recall,
    "ContextPrecision": _ContextPrecision,
```

双轨并存期间，导入旧名经映射落到新实现，运行行为以 collections 为准；新写代码应从 collections 导入具体指标实例。指标基类体系在两侧各有一套字段契约：legacy 指标继承 MetricWithLLM/MetricWithEmbeddings，modern collections 指标走 InstructorBaseRagasLLM 结构化路径；回答接入问题时先确认指标走哪条路径，再讲对应抽象方法。

指标适配的样本类型由 `MetricType` 枚举固定：SINGLE_TURN="single_turn"、MULTI_TURN="multi_turn"；`SingleTurnMetric` 只吃 SingleTurnSample，`MultiTurnMetric` 只吃 MultiTurnSample，不匹配槽位保留 NaN。`Metric.required_columns` 声明各轮次必选列，校验先做类型匹配、再做列存在性，缺列抛 MissingColumnError 或真实侧 ValueError。

失败语义在入口签名上固化：`raise_exceptions: bool = False`、`show_progress: bool = True`；默认 False 时失败行返回 np.nan，True 才上抛。这与测试集合成路径默认 `raise_exceptions=True` 相反，回答时不要套用同一默认值。

**`src/ragas/evaluation.py · 第 360–362 行`（真实源码）**

```python
    raise_exceptions: bool = False,
    column_map: t.Optional[t.Dict[str, str]] = None,
    show_progress: bool = True,
```

遥测口径容易记错变量名：`RAGAS_DO_NOT_TRACK` 取值 `.lower() == "true"` 关闭遥测，`do_not_track()` 经 lru_cache 缓存；开发者调试变量是 `__RAGAS_DEBUG_TRACKING`，带双下划线前缀。`track(event)` 先过 do_not_track 短路，静默失败不上抛。回答环境变量问题时不要写成 RAGAS_DISABLE_TELEMETRY 或 RAGAS_DEBUG_TRACKING（无双下划线）。

**`src/ragas/_analytics.py · 第 41–55 行`（真实源码）**

```python
RAGAS_DO_NOT_TRACK = "RAGAS_DO_NOT_TRACK"
RAGAS_DEBUG_TRACKING = "__RAGAS_DEBUG_TRACKING"


@lru_cache(maxsize=1)
def do_not_track() -> bool:  # pragma: no cover
    # Returns True if and only if the environment variable is defined and has value True
    # The function is cached for better performance.
    return os.environ.get(RAGAS_DO_NOT_TRACK, str(False)).lower() == "true"


@lru_cache(maxsize=1)
def _usage_event_debugging() -> bool:
    # For Ragas developers only - debug and print event payload if turned on
    return os.environ.get(RAGAS_DEBUG_TRACKING, str(False)).lower() == "true"
```

提示词可覆盖性有两层文件语义：`BasePrompt.save(file_path)` 写 JSON，含 ragas_version、language、original_hash，目标文件已存在直接抛 FileExistsError 不覆盖；`load` 读 JSON，ragas_version 与当前 `__version__` 不一致时 logger.warning 提示可能不兼容。版本号本身在源码 checkout 态落到 fallback "unknown version"，打包时由 setuptools_scm 按 git tag 生成 _version.py。

mini 结果模型的边界也要能说清：`EvaluationResult` 持 scores、dataset、binary_columns、run_id、cost 与 metric_results，不持 traces 与 prompt 快照；cost 在无 parser 时为 None，调 `total_tokens()` 抛 RagasError。异常层级在 mini 为 RagasError → ValidationError → MissingColumnError，另有 MetricExecutionError、EvaluatorTimeoutError、GateError、SynthesizerError、CacheKeyError；真实侧分 RagasException 与 RagasError 两个家族。

**`mini_ragas/result.py · 第 57–78 行`（mini 内核）**

```python
@dataclass
class EvaluationResult:
    """一次 ``evaluate()`` 的数据集级结果。

    Attributes:
        scores: ``{指标名: [每条得分, ...]}``，顺序与 ``dataset.samples`` 对齐。
        dataset: 被评测数据集（原样回填）。
        binary_columns: 输出类型为 binary 的指标名列表。
        run_id: 本次评测运行 id（确定性口径下用 uuid 16 进制；demo 可覆盖）。
        cost: 累计 token 用量；``token_usage_parser=None`` 时为 ``None``。
    """

    scores: Dict[str, List[float]]
    dataset: Optional[EvaluationDataset] = None
    binary_columns: List[str] = field(default_factory=list)
    run_id: str = ""
    cost: Optional[TokenUsage] = None
    metric_results: Optional[Dict[str, List[MetricResult]]] = None

    def __post_init__(self) -> None:
        if not self.run_id:
            self.run_id = uuid.uuid4().hex[:12]
```

**`mini_ragas/errors.py · 第 67–100 行`（mini 内核）**

```python
class MissingColumnError(ValidationError):
    """样本缺少指标声明的必选列。

    对应真实侧 ``validate_required_columns``：指标 ``required_columns`` 中
    的列在样本字典 / 样本对象上取不到时上抛；文案必须包含缺失列名，便于
    讲义与测试逐字核对。

    Attributes:
        missing: 缺失列名列表。
    """

    code: str = "missing_column_error"

    def __init__(
        self,
        missing: list[str],
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.missing: list[str] = list(missing)
        message = f"missing required columns: {', '.join(self.missing)}"
        super().__init__(message, details=details)


class MetricExecutionError(RagasError):
    """指标单条计算失败（重试耗尽后仍未成功）。

    对应真实侧执行器把指标调用异常包装上抛的分支；mini 中当
    ``raise_exceptions=True`` 时由 ``Executor`` 转换为该类型。
    """

    code: str = "metric_execution_error"


class EvaluatorTimeoutError(RagasError):
```

异常两侧家族不同：真实侧 RagasException 家族含 runner、parser、LLM 未完成等执行层异常，RagasError 家族含校验、重复、未找到、资源缺失等业务异常；mini 收敛为 RagasError 基类下的 ValidationError、MissingColumnError、MetricExecutionError、EvaluatorTimeoutError、GateError、SynthesizerError、CacheKeyError 一条层级。回答异常处理问题时先区分配置期错误（缺列、类型不符、未知指标）与执行期错误（超时、重试耗尽、脚本耗尽），前者不应进入重试循环。

面试回答按「问题—机制—取舍—证据」四段展开：问题段说明 RAG 迭代中缺可复现质量度量；机制段沿样本契约、指标分流、执行器并发与降级、结果聚合的装配链讲；取舍段讲默认不记成本、缓存无 TTL、门禁与闭环外置；证据段落到本书源码锚点与快照数字。被追问细节时，先界定真实仓库与 mini 镜像的边界，再补具体字段或默认值；不凭印象报版本号与 benchmark，第三方对照产品（DeepEval、TruLens、RAGChecker、观测平台等）本教程未联网核验，只讲定位差异。回答中先给结论再给证据，避免在未核验的版本号与 benchmark 上展开。

七类常见误区按「误区—机制—证据」组织如下。第一，把 Faithfulness 当事实真值：它只统计回答 claim 被检索上下文支持的比例，不判断 claim 本身是否符合外部世界，上下文缺失或 judge 偏差都会拉低或抬高读数。第二，把 judge 当标注：judge 是脚本或模型判定，ScriptedJudge 按脚本出队、HashEmbedding 是哈希向量，mini 分数是词面规则近似；真实侧 judge 一致性需要多轮抽样与人工复核。第三，只看聚合均值：均值过滤 NaN 后求平均，会掩盖单条 0 分与失败 reason，需切片看样本级。第四，用 precision 虚高掩盖重复上下文：上下文重复或噪声片段会抬高排位精度，要结合 Context Recall、实体召回与噪声敏感度交叉判断。第五，分块粒度跨实验不可比：切分策略与块长变化后，同一查询的上下文构成改变，指标读数不能直接对比。第六，把 mini 规则近似当真实判定：分词、claim 重合阈值、含糊词表都是教学口径，数值只用于流程演示与回归快照。第七，把教学补充当 ragas 内置：gate.py 的阈值门禁与 feedback.py 的回写闭环是外部 CI 层自建镜像，真实仓库 v0.4.4 无内置门禁。

### 四、动手验证

本章不配 demo。复现全书案例与测试的两条命令在工程根目录执行：

```
python3 demos/run_all.py --check
python3 -m unittest discover -s tests -t .
```

`run_all.py --check` 逐个运行 25 个案例（两个前置案例加 demo_01 到 demo_23）并与 `outputs/expected/` 快照比对，25/25 PASS；unittest 共 341 条，分布在 12 个测试文件，无 skip、无 error、无 failure。四个最能代表本书的快照数字如下：

| 代表结论 | 快照数字 | 来源 |
| --- | --- | --- |
| 批量评估聚合口径 | faithfulness=0.625、context_recall=1.0，batch_size=2 与 None 聚合一致 | `demo_19_batch_eval.txt` |
| 结果分析切片与失败聚类 | answer_relevancy=0.910667；faithfulness 逐样本 `[1.0, 1.0, 0.5, 0.0]`，0.5 不进聚类 | `demo_21_report.txt` |
| 门禁阈值判定 | faithfulness delta=-0.075，阈值 -0.05 判失败，放宽 -0.1 判通过 | `demo_22_ci_gate.txt` |
| 反馈闭环回归 | faithfulness 0.625→0.5，delta=-0.125，回归集 4→5 条 | `demo_23_feedback_loop.txt` |

30 秒自述模板：我做过一套 RAG 评测 Harness，覆盖样本与数据集模型、Judge 配置、检索侧与生成侧指标、批量执行、报告切片、基线门禁与反馈闭环；评测入口默认失败降级为 NaN、进度条默认开启、不分批；指标读数是代理质量，judge 不是真值，门禁与闭环需要在评测之上的 CI 层自建。

2 分钟自述模板：先讲问题——RAG 迭代中缺少可复现的检索与生成质量度量；再讲机制——样本列契约约束指标输入，指标按单轮/多轮分流，执行器用信号量限流、重试虚拟退避、超时降级 NaN，结果模型按 NaN 过滤聚合；接着讲取舍——默认不记 token 成本，缓存键按函数加参数哈希、无 TTL，阈值门禁不内置、由外部 CI 组装；最后给证据——25 个案例快照与 341 条单测可复现，关键默认值与错误文案可在源码锚点逐条核对。

面试官追问预案六个：一，Faithfulness 为什么不接收 reference？判断：它统计 claim 被上下文支持比例，真值比对走 AnswerCorrectness。二，AnswerRelevancy 反向问题全被判含糊时分数如何处理？判断：乘 0 得 0.0，仅问题全空才记 NaN。三，两条上下文指标的必选列各是什么？判断：Context Precision 与 Context Recall 围绕 retrieved_contexts 与 reference，实体召回另需实体集合口径。四，并发度由谁控制？判断：取 run_config.max_workers，执行器自身不存并发度。五，真实仓库有没有内置门禁？判断：没有，validation 只校验列与类型，CLI 只展示 baseline/delta。六，成本默认记不记？判断：token_usage_parser 缺省 None 时不记，调成本接口抛错。

### 五、自测题与答案

1. 为什么不能把 Faithfulness 分数当成事实真值？
答：Faithfulness 只统计回答 claim 被检索上下文支持的比例，不判断 claim 是否符合外部世界；上下文缺失、judge 偏差或规则近似口径都会影响读数，需结合 reference 侧的 AnswerCorrectness 与人工复核交叉判断。证据：`mini_ragas/metrics_generation.py#L23`、`KERNEL_NOTES.md` 第 21 条。

2. 为什么不能只看聚合均值？样本级失败如何定位？
答：聚合是 NaN 过滤后的算术平均，会掩盖单条 0 分与失败 reason；需用 slice_scores 按维度切片、cluster_failures 按 reason 前缀聚类、per_sample 取下标复盘。证据：`mini_ragas/report.py#L24-L78`、`mini_ragas/result.py#L90-L94`。

3. 真实仓库是否内置阈值门禁与 bad case 回写？gate.py、feedback.py 的定位是什么？
答：均未内置；validation.py 只做列存在性与类型校验，CLI baseline 仅展示差值；gate.py 与 feedback.py 是 mini 教学补充，演示外部 CI 层门禁与闭环，生产侧对接内部样本库。证据：`src/ragas/validation.py#L36-L63`、`mini_ragas/gate.py#L1-L13`、`mini_ragas/feedback.py#L1-L11`。

4. 两条复现命令分别产出什么规模？四个代表性快照数字是多少？
答：`python3 demos/run_all.py --check` 跑 25 个案例并比对快照，25/25 PASS；`python3 -m unittest discover -s tests -t .` 跑 341 条测试、无 skip；代表数字为 faithfulness=0.625、answer_relevancy=0.910667、门禁 delta=-0.075、回归 delta=-0.125。证据：`outputs/expected/demo_19_batch_eval.txt`、`demo_21_report.txt`、`demo_22_ci_gate.txt`、`demo_23_feedback_loop.txt`。

5. 真实侧指标双轨实现与遥测开关变量名分别是什么？
答：legacy 顶层 `_*.py` 与 modern `collections/` 并存，旧名经 `_DEPRECATED_METRICS` 加 `__getattr__` 兼容；遥测关闭变量为 `RAGAS_DO_NOT_TRACK`，开发者调试变量为 `__RAGAS_DEBUG_TRACKING`（双下划线前缀）。证据：`src/ragas/metrics/__init__.py#L124-L160`、`src/ragas/_analytics.py#L41-L55`。

# 附录

本附录汇总面试题与参考答案、术语中英对照、真实侧与 mini 侧源码定位、25 个案例对照表、错误与异常速查、延伸阅读入口与口径边界，供讲义检索、自测复盘与面试准备使用。附录不套五段式；真实侧锚点对应只读源码快照（vibrantlabsai/ragas v0.4.4，commit 8c63f10d500c44efbf24fdb9e2920de2104c321c），mini 侧锚点对应 `mini_ragas/` 离线镜像。凡涉及第三方产品的版本号、参数表与 benchmark 数字，本教程未联网核验，不补仓库外结论。

规模口径（实测）：mini 侧 21 个 `.py`、3,794 行、`__all__` 105 项、`__version__="0.1.0"`；离线测试 341 条、12 个测试文件；demos 25 个案例 25/25 通过。真实侧基线 `src/ragas/` 238 个 `.py`、41,127 行；仓库 `tests/` 110 个 `.py`、`examples/` 59 个文件、`docs/` 144 个 `.md`。

## 附录 A 面试题与参考答案（24 题）

下列 24 题逐章覆盖第 1–24 章；每题先给「面试官想听的机制点」，再给参考答案，答案可回到 mini 源码行号、demo 快照字段或真实侧锚点。标注「压力追问」的题目用于考察边界判断与口径纪律，不是常规背诵题。

### 第 1–9 章：数据模型与合成测试集

1. **对应第 1 章：单轮样本与多轮样本在字段结构上有什么区别？**
   - 面试官想听的机制点：单轮样本是「查询 + 上下文 + 回答 + 真值」四元组；多轮样本的 `user_input` 是消息对象列表，另带参考工具调用与参考主题；两类样本可以在同一数据集里混合，但指标按轮次分流。
   - 参考答案：`SingleTurnSample` 字段含 `user_input`、`retrieved_contexts`、`reference_contexts`、`response`、`reference`、`rubrics`、`persona_name`、`query_style`、`query_length`（`mini_ragas/schema.py#L89`）；`MultiTurnSample.user_input` 为 `HumanMessage`/`AIMessage`/`ToolMessage` 列表，并可携带 `reference_tool_calls`、`reference_topics`（`mini_ragas/schema.py#L126`）。真实侧契约见 `src/ragas/dataset_schema.py#L54-L97` 与 `src/ragas/dataset_schema.py#L100-L122`。快照 `outputs/expected/demo_01_sample_dataset.txt`：`field_keys` 含 `rubrics`，`rubric_attr_exists: false`（样本字段名是 `rubrics`，基类合法列名写作 `rubric`，二者不混用）。

2. **对应第 2 章：列名映射的方向是什么？v1 旧列名会不会自动转换？**
   - 面试官想听的机制点：映射入参方向是「标准列 → 用户列名」，内部反转为「用户列 → 标准列」再搬运值；v1 旧列名（question/contexts/answer/ground_truth）由转换函数自动对齐到 v2 标准列。
   - 参考答案：`remap_column_names` 与 `evaluate(column_map=...)` 的方向为 `{ragas标准列: 用户列名}`，内部反转为 `{用户列: 标准列}`（`mini_ragas/schema.py#L292-L305`；真实侧 `src/ragas/validation.py#L14-L20`）。v1→v2 映射表为 `user_input←question`、`retrieved_contexts←contexts`、`response←answer`、`reference←ground_truth`（`mini_ragas/config.py` `REQUIRED_COLS_V1`；真实侧 `src/ragas/utils.py#L213-L218`）。快照 `outputs/expected/demo_02_load_align.txt`：`column_map` / `inverse_map` 方向成对出现，`missing_columns: ["reference"]`。

3. **对应第 3 章：结果模型里分数、原因、成本是怎么挂的？聚合遇到 NaN 怎么处理？**
   - 面试官想听的机制点：单条判定是 `MetricResult(name, score, reason, tokens_out, metadata)`；数据集级结果是 `EvaluationResult`；聚合时过滤 NaN，全为空返回 NaN 而不是 0；成本槽位缺省为 None，不记账。
   - 参考答案：`MetricResult` 与 `EvaluationResult` 定义在 `mini_ragas/result.py#L29`、`mini_ragas/result.py#L58`；`aggregate` 过滤 NaN、空序列返回 `float('nan')`（`mini_ragas/result.py#L153`）。快照 `outputs/expected/demo_03_result_model.txt`：`per_sample_2` 给出逐指标分数，`filter_valid_faithfulness=[1.0, 0.5]`，`all_nan_aggregate={x: null}`；未传 `token_usage_parser` 时调 `total_tokens()` 抛 `RagasError`（`mini_ragas/result.py#L105`）。

4. **对应第 4 章（压力追问：judge 当标注怎么办？）：评测里的 LLM judge 输出不稳、当一条标注就跑偏，你怎么在工程上兜底？**
   - 面试官想听的机制点：judge 不是真值；工程上用脚本/确定性 judge 做回归基线、用 strictness 多数表决降低单票波动、把 judge 判定与规则兜底路径分开记录，并在报告里保留 reason 便于复盘；不能把 judge 分数直接当成人工标准答案。
   - 参考答案：mini 侧 `ScriptedJudge` 按脚本队列出响应，取值优先级为 `(role, key)` 队列 → `key` 角色桶 → `role` 桶 → 位置队列，耗尽抛 `JudgeScriptExhausted`（`mini_ragas/judge.py#L62`、`mini_ragas/judge.py#L118`）；`AnswerRelevancy.strictness=3` 表示反生成问题条数，`AspectCritic.strictness=1`（`mini_ragas/metrics_generation.py#L58`、`mini_ragas/metrics_custom.py#L72`）。真实侧 judge 缺省回退 OpenAI gpt-4o-mini（`src/ragas/evaluation.py#L176-L179`），但教程纪律明确：mini 的脚本文本判定只用于演示流程与回归快照，不代表真实 LLM 判定（KERNEL_NOTES 第 30 条）。

5. **对应第 5 章：知识图谱的 Node、Relationship 分别携带什么？默认方向与类型是什么？**
   - 面试官想听的机制点：节点带类型、标题、属性表与摘要/嵌入；边连源节点与目标节点，带属性与相似度；默认边单向，节点类型默认 UNKNOWN 空串。
   - 参考答案：`Node`（`type/title/properties/summary/embedding`）、`Relationship`（`source/target/properties/similarity`）、`KnowledgeGraph`（`add_node`/`add_edge`/`nodes`/`relationships`/`from_documents`/`save`/`load`）定义于 `mini_ragas/graph.py#L28`、`L65`、`L96`；`NodeType` 枚举见 `mini_ragas/graph.py#L17`。真实侧 `Relationship.bidirectional=False`、`Node.type=NodeType.UNKNOWN`（`src/ragas/testset/graph.py#L35-L52`、`src/ragas/testset/graph.py#L92-L118`）。快照 `outputs/expected/demo_05_knowledge_graph.txt`：`node_type_counts={document: 4, entity: 13}`，`relationship_bidirectional_default=false`。

6. **对应第 6 章：Transform 在图谱上做什么？Parallel 组合是怎么执行的？**
   - 面试官想听的机制点：变换是对整张图谱做属性 enrich 的可调用对象，覆盖切分、摘要、关键词、标题、实体、主题抽取与相似度/重合度建边；`Parallel` 把多个变换打包为一个节点，mini 内串行执行以保证确定性。
   - 参考答案：`Transform` 基类、`Parallel`、`HeadlineSplitter`、`SummaryExtractor`、`KeyphrasesExtractor`、`TitleExtractor`、`HeadlinesExtractor`、`NERExtractor`、`ThemesExtractor`、`JaccardSimilarityBuilder`、`OverlapScoreBuilder`、`apply_transforms` 定义于 `mini_ragas/transforms.py#L26`、`L36`、`L61`、`L88`、`L115`、`L99`、`L75`、`L133`、`L147`、`L163`、`L182`、`L202`。真实侧抽取器默认属性键为 summary/keyphrases/title/headlines/entities/themes（`src/ragas/testset/transforms/extractors/llm_based.py#L172-L392`）。快照 `outputs/expected/demo_06_transforms.txt`：`property_keys=[entities, headlines, keyphrases, summary, text, themes, title]`，`rel_0/1/2` 记录 similarity 与 overlap。

7. **对应第 7 章：三类合成器分别从图谱的什么属性生成查询？默认分布怎么切分？**
   - 面试官想听的机制点：单跳具体查询围绕单节点实体；多跳抽象查询按主题跨节点聚合；多跳具体查询串联同一节点的多个实体；真实侧按概率 `ceil(n*prob)` 切场景条数，mini 为确定性近似。
   - 参考答案：`SingleHopSpecificQuerySynthesizer`（`property_name="entities"`）、`MultiHopAbstractQuerySynthesizer`（`abstract_property_name="themes"`）、`MultiHopSpecificQuerySynthesizer`（`property_name="entities"`）定义于 `mini_ragas/synthesizers.py#L72`、`L91`、`L116`；`generate_testset` 入口见 `mini_ragas/synthesizers.py#L161`。真实侧三个显式 name 分别为 `single_hop_specific_query_synthesizer`、`multi_hop_abstract_query_synthesizer`、`multi_hop_specific_query_synthesizer`（`src/ragas/testset/synthesizers/single_hop/specific.py#L41-L42` 等）。快照 `outputs/expected/demo_07_synthesizers.txt`：候选数 `single_hop_specific=76`、`multi_hop_abstract=4`、`multi_hop_specific=17`，`testset_size=6`。

8. **对应第 8 章：一条合成样本从场景到可评测答案要经过哪些回填步骤？**
   - 面试官想听的机制点：先从图谱生成查询候选，再回填参考上下文、参考回答；样本可序列化为 JSONL 复用；合成路径的失败默认值与评测路径相反。
   - 参考答案：`generate_testset` 产出 `Testset` 样本列表与元信息（`mini_ragas/synthesizers.py#L138`）；数据集 `to_jsonl`/`from_jsonl` 做存取（`mini_ragas/schema.py#L238`）。真实侧 `generate(testset_size, ..., raise_exceptions=True, ...)`，`testset_size` 必填、`num_personas=3`（`src/ragas/testset/synthesizers/generate.py#L414-L426`）。快照 `outputs/expected/demo_08_generation_flow.txt`：`n_generated=5`，`backfilled_fields=[retrieved_contexts, response, reference]`，`round_trip_equal=true`。

9. **对应第 9 章：去重、可答性、人工复核、隐私授权在真实 ragas 里是内置模块吗？**
   - 面试官想听的机制点：真实侧只提供图谱与变换基础，质控流程（去重、可答性判断、人工复核、PII 脱敏）是评测链路外自建的补充；mini 的规则化可答性只是词面重合近似。
   - 参考答案：mini 包内无 dedup / PII 模块，质控流程为教学补充（DEMO_ISSUES part2 [2-1]）；可答性用 query token 被某篇语料覆盖的重合比 ≥0.5 判定（`mini_ragas/config.py` `DEFAULT_OVERLAP_THRESHOLD=0.5`）。快照 `outputs/expected/demo_09_quality_control.txt`：`before=8`、`after_dedup=5`、`unanswerable_count=4`、`pending=5`、`pii_hit_count=2`。

### 第 10–18 章：检索侧与生成侧指标

10. **对应第 10 章：Context Precision 与 Context Recall 各自度量什么？无相关上下文时 Precision 为什么记 NaN？**
    - 面试官想听的机制点：Precision 看相关上下文排位是否靠前（precision@k 平均），Recall 看 reference 拆出的 claim 是否被上下文支持；没有任何相关上下文时 Precision 无有效排位，记 NaN 而非 0。
    - 参考答案：`ContextPrecision`（average of precision@k over relevant ranks）、`ContextRecall`（reference claim 逐条看是否被任一上下文支持）定义于 `mini_ragas/metrics_retrieval.py#L58`、`L89`。快照 `outputs/expected/demo_10_context_precision_recall.txt`：`hand_avg=0.583333`、`mini_score=0.583333`；无相关上下文 `is_nan=true`、`reason="no relevant context"`；Recall `full=1.0`（1/1）、`partial=0.5`（1/2）。

11. **对应第 11 章：Context Entity Recall 与 Noise Sensitivity 分别看什么？NoiseSensitivity 的 mode 取值域是什么？**
    - 面试官想听的机制点：Entity Recall 算 retrieved 实体集合与 reference 实体集合的交集占比；Noise Sensitivity 度量检索排位对噪声/相关上下文的敏感程度；mode 只允许 `relevant`/`irrelevant`，默认 `relevant`。
    - 参考答案：`ContextEntityRecall`、`NoiseSensitivity` 定义于 `mini_ragas/metrics_retrieval.py#L115`、`L140`；非法 mode 抛 `ValidationError: invalid NoiseSensitivity mode: 'strict' (relevant/irrelevant)`（`mini_ragas/metrics_retrieval.py#L157`）。真实侧 Entity Recall 是 LLM 依赖指标，mini 为词面集合近似（PITFALLS P2-9）。快照 `outputs/expected/demo_11_entities_noise.txt`：缺实体样本 `0.588235`（10/17）；NoiseSensitivity relevant `0.5/1.0`、irrelevant `0.0/1.0`。

12. **对应第 12 章：把线上检索日志接入评测，需要先对齐哪些字段？**
    - 面试官想听的机制点：日志行先映射到标准列（user_input/retrieved_contexts/reference 等），再构造数据集；指标按轮次分流，单轮样本只配单轮指标；column_map 方向不要写反。
    - 参考答案：`EvaluationDataset.from_list` 只认标准列名（`mini_ragas/schema.py#L265`）；`evaluate` 内部 `remap_column_names` 方向为 `{标准列: 用户列名}`（`mini_ragas/evaluate.py#L144-L145`）。快照 `outputs/expected/demo_12_retrieval_eval.txt`：日志接入 precision scores `[1.0, 1.0, 1.0]`；分块对照 `one_chunk=1.0`、`two_chunk_top1=0.5`、`score_diff=0.5`。

13. **对应第 13 章（压力追问：precision 虚高怎么发现？）：检索重复上下文把 Precision 撑得很好看，你怎么识别这种虚高？**
    - 面试官想听的机制点：Precision 只看排位与相关性标注，不校验内容是否重复；发现虚高要看去重率、重复片段占比、上下文唯一性，并把去重后指标与原始指标并排对比；分块粒度与 top-k 回收量同样会拉动分数。
    - 参考答案：mini `ContextPrecision` 不做内容去重（`mini_ragas/metrics_retrieval.py#L58`）；快照 `outputs/expected/demo_13_metric_pitfalls.txt`：同一段复制 3 份时 `precision=1.0`、`duplicate_rate=0.666667`；judge 好/坏样本 gap `0.666667`；分块 recall `1.0 vs 0.5`；脚本耗尽时 `all_nan=true`。报告侧应附上下文去重率作为辅助观测（第 21 章切片与聚类）。

14. **对应第 14 章：Faithfulness 的判定流程是什么？空回答为什么返回 NaN？**
    - 面试官想听的机制点：先把回答拆成 claim，逐条看是否被任一检索上下文支持，支持数/总数为忠实度；拆不出 claim 返回 NaN；Faithfulness 不接收 reference。
    - 参考答案：`Faithfulness` 定义于 `mini_ragas/metrics_generation.py#L23`；拆分工具 `split_claims`（`mini_ragas/utils.py#L83`）。真实侧 `required_columns={user_input, response, retrieved_contexts}`，语句列表为空记 warning 并返回 np.nan（`src/ragas/metrics/_faithfulness.py#L134-L150`、`L182-L194`）。快照 `outputs/expected/demo_14_faithfulness.txt`：共享 scores `[1.0, 1.0, 0.5, 0.0]`；空回答 `is_nan=true`；阈值 0.3 与 0.8 两档结果并列，`aggregate faithfulness=0.625`。

15. **对应第 15 章（压力追问：多维 embedding 下数值能直接比吗？）：Answer Relevancy 的相似度依赖嵌入，换模型或换维度后分数还能横向比较吗？**
    - 面试官想听的机制点：Relevancy 由反向生成问题与原问题的余弦均值构成，分数随嵌入模型/维度变化；跨环境、跨嵌入模型的绝对分数不可直接比较，只能在同一嵌入口径下做回归对比；全部反向问题被判 noncommittal 时乘 0，不是 NaN。
    - 参考答案：`AnswerRelevancy`（`strictness=3`，反向问题 + 余弦均值 + noncommittal 判定）定义于 `mini_ragas/metrics_generation.py#L58`；`HashEmbedding` 为哈希分桶向量，维度固定 `DEFAULT_EMBEDDING_DIM`（`mini_ragas/judge.py#L137`、`mini_ragas/config.py`）。真实侧继承 `MetricWithLLM + MetricWithEmbeddings`，score=cosine 均值 × `int(not all_noncommittal)`（`src/ragas/metrics/_answer_relevance.py#L64-L129`）。快照 `outputs/expected/demo_15_answer_relevancy.txt`：strictness=3 scores `[0.899059, 0.92344, 0.859722, 0.960445]`；noncommittal 样本 `score=0.0`、`all_noncommittal=true`。

16. **对应第 16 章：Answer Correctness 的两部分权重是什么顺序？语义分量在什么条件下可以省略？**
    - 面试官想听的机制点：事实性按 tp/fp/fn 算 F-beta，语义相似度按嵌入余弦；权重顺序为 `(factuality, semantic)`，不可对调；`weights[1]==0` 时不构造 embedding。
    - 参考答案：`AnswerCorrectness`（`weights=(0.75, 0.25)`）定义于 `mini_ragas/metrics_generation.py#L123`；权重非法抛 `ValidationError: weights must be a (factuality, semantic) pair`（`mini_ragas/metrics_generation.py#L142`）。真实侧 `weights[1]==0` 跳过相似度分支（`src/ragas/metrics/_answer_correctness.py#L255-L256`）。快照 `outputs/expected/demo_16_answer_correctness.txt`：默认权重 row3 `0.729312`、row4 `0.098821`；`weights=(1.0, 0.0)` 时 `embeddings_is_none=true`；`aggregate answer_correctness=0.707033`。

17. **对应第 17 章：自定义指标有哪几类口径？DiscreteMetric 的取值域是什么类型？**
    - 面试官想听的机制点：离散档指标输出限定在 `allowed_values` 字符串列表内；方面评审按 definition 给二值评判；RubricsScore 按细则键分档匹配；取值域是字符串列表，不是数值区间。
    - 参考答案：`DiscreteMetric`、`AspectCritic`、`RubricsScore` 定义于 `mini_ragas/metrics_custom.py#L26`、`L72`、`L120`；`allowed_values` 为空抛 `ValidationError: allowed_values must not be empty`（`mini_ragas/metrics_custom.py#L47`）。真实侧 `allowed_values: List[str]` 默认 `["pass", "fail"]`（`src/ragas/metrics/discrete.py#L19-L62`）。快照 `outputs/expected/demo_17_custom_metrics.txt`：pass 判定 `1.0`、fail `0.0`；自定义 `key_term_coverage` aggregate `0.556109`。

18. **对应第 18 章：多轮与 Agent 评测覆盖哪些指标？ToolCallAccuracy 与 ToolCallF1 的匹配口径有什么不同？**
    - 面试官想听的机制点：主题贴合看实际/参考主题的 precision/recall/f1；工具调用准确性看序列对齐，工具调用 F1 看无序集合交集/差集；目标达成看最终回答是否达成参考目标；ToolCallAccuracy 默认严格顺序匹配。
    - 参考答案：`TopicAdherence`（mode ∈ precision/recall/f1，默认 f1）、`ToolCallAccuracy`（`strict_order=True`）、`ToolCallF1`（集合口径）、`GoalAccuracy` 定义于 `mini_ragas/metrics_multiturn.py#L35`、`L92`、`L140`、`L166`。真实侧两者口径差异见 `src/ragas/metrics/_tool_call_accuracy.py#L17-L60` 与 `src/ragas/metrics/_tool_call_f1.py#L56-L68`。快照 `outputs/expected/demo_18_multiturn_tools.txt`：调换顺序样本 strict `0.0`、non-strict `1.0`；ToolCallF1 多调用 `tp=2/fp=1/fn=0 → 0.8`；非法 ToolMessage 顺序报 `ValidationError: ToolMessage cannot appear before any AIMessage (position 1)`。

### 第 19–24 章：工程化与求职

19. **对应第 19 章（压力追问：evaluate 与 generate 的失败默认值为什么相反？）：批量评估的并发、重试、超时、缓存是怎么配置的？**
    - 面试官想听的机制点：`RunConfig` 集中配置超时/重试/退避上限/并发数/种子；`Executor` 用 asyncio 信号量并发，`raise_exceptions=False` 时失败降级为 NaN，`True` 时包装上抛；缓存按函数限定名 + 参数哈希取键；评测路径 `raise_exceptions=False`，合成路径 `raise_exceptions=True`，两套默认值不要混用。
    - 参考答案：`RunConfig`（timeout=180、max_retries=10、max_wait=60、max_workers=16、seed=42）、`Executor` 定义于 `mini_ragas/executor.py#L29`、`L57`；`InMemoryCache`、`FileCache`、`cacher` 定义于 `mini_ragas/cache.py#L37`、`L65`、`L108`；`aevaluate`/`evaluate` 入口见 `mini_ragas/evaluate.py#L114`、`L215`。真实侧默认值见 `src/ragas/run_config.py#L46-L53`、`src/ragas/evaluation.py#L349-L366`。快照 `outputs/expected/demo_19_batch_eval.txt`：RunConfig 默认值与上述一致；`degraded_results=[7, "nan"]`；`raise_exceptions=True` 时上抛 `MetricExecutionError: job failed after 0 retries`；重试 flaky job 调用 3 次最终值 `ok`；内存缓存二次调用命中，FileCache 落盘 `len=1`。

20. **对应第 20 章：接入 LangChain、LlamaIndex、Haystack 分别走哪一层适配？**
    - 面试官想听的机制点：框架接入分 LLM 包装器、Embedding 包装器与 integrations 观测/框架集成三层；Haystack 不在 integrations 目录，适配位于 llms / embeddings 包装器；接入时字段仍按标准列契约对齐。
    - 参考答案：真实侧 `BaseRagasLLM` 抽象 `generate_text`/`agenerate_text`/`is_finished`（`src/ragas/llms/base.py#L69-L108`）；`BaseRagasEmbedding` 抽象 `embed_text`/`aembed_text`（`src/ragas/embeddings/base.py#L29-L65`）；integrations/ 实测 15 个 .py（ag_ui、amazon_bedrock、griptape、helicone、langchain、langgraph、langsmith、llama_index、opik、r2r、swarm、tracing/langfuse、tracing/mlflow 等）。快照 `outputs/expected/demo_20_framework_integration.txt`：三种适配器评测 `faithfulness=1.0`、`context_precision=1.0`；column_map 重映射后键集合 `["response", "retrieved_contexts", "user_input"]`。

21. **对应第 21 章：结果分析怎么做切片、失败聚类和报告输出？**
    - 面试官想听的机制点：按 tag/难度/长度等切片逐指标求均值（NaN 过滤）；按 reason 前缀聚类失败样本；报告渲染为 Markdown 聚合表与逐样本表；run_id 是 uuid 派生，确定性断言前需覆盖或固定。
    - 参考答案：`slice_scores`、`cluster_failures`、`to_markdown` 定义于 `mini_ragas/report.py#L24`、`L52`、`L95`。快照 `outputs/expected/demo_21_report.txt`：默认 4 指标 aggregate `answer_relevancy=0.910667`、`faithfulness=0.625` 等；切片 `persona-1 faithfulness=1.0`、`persona-2 faithfulness=0.25`；失败聚类 threshold=0.5 仅 index=3（score=0.0），0.5 分样本不进聚类；JSONL 4 行。

22. **对应第 22 章（压力追问：真实 ragas v0.4.4 自带阈值门禁吗？）：CI 回归门禁的基线、阈值、对比与告警怎么落地？**
    - 面试官想听的机制点：门禁对比基线与当前 run 的逐指标 delta，按「允许最小 delta」判定，超阈值即失败；但真实仓库无内置阈值门禁，validation 只做列存在性与类型校验，CLI 只展示 baseline/delta；门禁需在外部 CI 层自建。
    - 参考答案：`Baseline`、`ComparisonResult`、`GateReport`、`compare_runs`、`check_gate` 定义于 `mini_ragas/gate.py#L30`、`L43`、`L58`、`L77`、`L106`；未知指标抛 `GateError: metric not present in comparison: 'nope'`（`mini_ragas/gate.py#L126`）。真实侧 `validation.py` 全程只做列存在性与样本类型校验，CLI `evals --baseline` 仅算 baseline 与 delta 展示（`src/ragas/validation.py#L36-L63`、`src/ragas/cli.py#L44-L92`），未找到阈值比较或 pass/fail 阻断逻辑（PITFALLS P3-10）。快照 `outputs/expected/demo_22_ci_gate.txt`：delta `faithfulness=-0.075`；阈值 -0.05 `passed=false`，阈值 -0.1 `passed=true`；`DEFAULT_THRESHOLDS={"faithfulness": -0.05}`。

23. **对应第 23 章：生产反馈闭环怎么把 bad case 沉淀成回归数据集？**
    - 面试官想听的机制点：先挖掘指定指标下低于阈值的 bad case，深拷贝还原为新样本（不与原样本共享可变对象），追加进数据集，下一轮评测作为回归集；闭环流程本身是教学补充，真实仓库只提供数据集存取与列契约。
    - 参考答案：`bad_cases`、`bad_cases_to_samples`、`append_to_dataset` 定义于 `mini_ragas/feedback.py#L32`、`L84`、`L109`。快照 `outputs/expected/demo_23_feedback_loop.txt`：bad case index=3、score=0.0、reason `"0/1 claims supported by contexts"`；新样本数 1；数据集长度 4 → 5；回归 aggregate `faithfulness 0.625 → 0.5`，delta `-0.125`。

24. **对应第 24 章：面试时怎么表述「指标不是目标、judge 不是真值」这条边界？**
    - 面试官想听的机制点：指标是观测手段而非优化目标本身；judge 分数受模型、prompt、嵌入口径影响，不能当人工真值；工程上要区分规则指标与 LLM 指标、固定评测口径、保留 reason 与 traces，并用人工复核样本校验 judge 一致性。
    - 参考答案：mini 规则化近似的分数只用于演示流程、回归快照与教学（KERNEL_NOTES 第 30 条）；真实侧 `MetricResult` 携带 value/reason/traces（`src/ragas/metrics/result.py#L11-L39`），人工反馈与回标数据结构见 `src/ragas/dataset_schema.py#L540-L600`。答题时可结合第 13 章重复上下文虚高、第 15 章嵌入口径不可跨环境比较、第 22 章门禁阈值需自建三条具体案例，说明指标口径必须在报告中固定、分数不可脱离上下文解读。

## 附录 B 术语表

| 术语 | 英文 | 定义 | 出处 |
| --- | --- | --- | --- |
| 单轮样本 | SingleTurnSample | 一条查询 + 检索上下文 + 模型回答 + 参考真值的评测样本 | `mini_ragas/schema.py#L89`；`src/ragas/dataset_schema.py#L54-L97` |
| 多轮样本 | MultiTurnSample | 消息序列 + 参考工具调用 / 参考主题的多轮评测样本 | `mini_ragas/schema.py#L126`；`src/ragas/dataset_schema.py#L100-L122` |
| 评测数据集 | EvaluationDataset | 单 / 多轮样本混合容器，支持 JSONL 存取与列名映射 | `mini_ragas/schema.py#L238`；`src/ragas/dataset_schema.py#L317-L375` |
| 样本类型别名 | Sample | 单 / 多轮样本的 Union 别名（mini 未设公共基类）；真实侧 `BaseSample` 为公共基类 | `mini_ragas/schema.py#L211`；`src/ragas/dataset_schema.py#L29-L51` |
| 用户输入 | user_input | 查询文本（单轮）或消息列表（多轮）的标准列名 | `mini_ragas/config.py` `VALID_COLUMNS` |
| 检索上下文 | retrieved_contexts | 检索管线返回的上下文片段列表，标准列名 | `mini_ragas/config.py` `VALID_COLUMNS` |
| 参考上下文 | reference_contexts | 参考语料片段列表，供 NonLLM 检索指标使用 | `mini_ragas/config.py` `VALID_COLUMNS` |
| 参考真值 | reference | 人工或合成的标准答案文本，供需真值指标比对 | `mini_ragas/config.py` `VALID_COLUMNS` |
| 模型回答 | response | 被测管线给出的回答文本，标准列名 | `mini_ragas/config.py` `VALID_COLUMNS` |
| 单条指标结果 | MetricResult | 单条样本在单个指标上的判定：分数、原因、用量与元数据 | `mini_ragas/result.py#L29`；`src/ragas/metrics/result.py#L11-L39` |
| 数据集级结果 | EvaluationResult | 一次 evaluate 的数据集级结果：scores、dataset、binary_columns、run_id、cost | `mini_ragas/result.py#L58`；`src/ragas/dataset_schema.py#L412-L436` |
| 聚合 | aggregate | 单指标序列均值，NaN 过滤；无有效样本返回 NaN | `mini_ragas/result.py#L153`；`src/ragas/utils.py#L46-L54` |
| NaN 口径 | Not-a-Number | 单条失败在 `raise_exceptions=False` 时记 NaN；聚合过滤 NaN，空序列返回 NaN 而非 0 | `mini_ragas/result.py#L158`；KERNEL_NOTES 第 7 条 |
| token 用量 | TokenUsage | 单模型输入 / 输出 token 记录；相加要求同 model | `mini_ragas/judge.py#L20`；`src/ragas/cost.py#L15-L28` |
| 成本回调 | CostCallbackHandler | 真实侧经 token_usage_parser 逐条追加 TokenUsage 的回调处理器 | `src/ragas/cost.py#L161-L167` |
| 评测判定器 | Judge | 评测中代替 LLM 给出判定/打分的组件；mini 为脚本化响应队列 | `mini_ragas/judge.py#L62` |
| 脚本判定器 | ScriptedJudge | 按 `(role, key)` 或序号出队响应的确定性 judge，耗尽抛 JudgeScriptExhausted | `mini_ragas/judge.py#L62` |
| 哈希嵌入器 | HashEmbedding | token 哈希分桶到固定维度向量的确定性嵌入，仅用于流程演示 | `mini_ragas/judge.py#L137` |
| 余弦相似度 | cosine | 两向量夹角余弦 ∈ [0,1]；零向量返回 0，维度不一致抛 ValidationError | `mini_ragas/judge.py#L172` |
| 提示词混合器 | PromptMixin | 反射收集 PydanticPrompt 实例并按名归并的基类 | `src/ragas/prompt/mixin.py#L17-L39` |
| Pydantic 提示词 | PydanticPrompt | 输入/输出模型 + instruction + examples 的结构化提示词，输出签名由 JSON Schema 生成 | `src/ragas/prompt/pydantic_prompt.py#L82-L99` |
| 知识图谱 | KnowledgeGraph | 内存图谱：节点表 + 边表，供合成器抽取实体 / 主题生成查询 | `mini_ragas/graph.py#L96`；`src/ragas/testset/graph.py#L145-L159` |
| 图谱节点 | Node | 类型、标题、属性表、摘要与嵌入组成的图顶点 | `mini_ragas/graph.py#L28`；`src/ragas/testset/graph.py#L35-L52` |
| 图谱关系 | Relationship | 源节点 → 目标节点 + 属性 + 相似度的有向边，默认单向 | `mini_ragas/graph.py#L65`；`src/ragas/testset/graph.py#L92-L118` |
| 节点类型 | NodeType | 文档 / 分块 / 未知等节点类型枚举 | `mini_ragas/graph.py#L17`；`src/ragas/testset/graph.py#L23-L32` |
| 图谱变换 | Transform | 对整张图谱做属性 enrich 的可调用对象基类 | `mini_ragas/transforms.py#L26`；`src/ragas/testset/transforms/base.py#L32-L46` |
| 并行变换组合 | Parallel | 把多个变换打包为一个节点；mini 内串行执行保证确定性 | `mini_ragas/transforms.py#L36`；`src/ragas/testset/transforms/engine.py#L23-L43` |
| 抽取器 / 切分器 | Extractor / Splitter | 抽取属性或拆分文本的变换子类；真实侧 LLM 抽取器继承 PromptMixin | `src/ragas/testset/transforms/base.py#L120-L236` |
| 关系构建器 | RelationshipBuilder | 基于节点属性或相似度回填图谱边的变换 | `src/ragas/testset/transforms/base.py#L324-L324` |
| 查询合成器 | Synthesizer | 从图谱场景生成查询候选的基类；name 缺省由类名转 snake_case | `mini_ragas/synthesizers.py#L52`；`src/ragas/testset/synthesizers/base.py#L80-L94` |
| 查询长度档 | QueryLength | long / medium / short 查询长度档位 | `mini_ragas/synthesizers.py#L21`；`src/ragas/testset/synthesizers/base.py#L34-L41` |
| 查询风格 | QueryStyle | 具体实体导向 / 抽象主题导向等查询风格 | `mini_ragas/synthesizers.py#L29`；`src/ragas/testset/synthesizers/base.py#L44-L52` |
| 查询场景 | Scenario | 单跳具体 / 多跳抽象 / 多跳具体等合成场景 | `mini_ragas/synthesizers.py#L36` |
| 测试集规模 | testset_size | 合成样本条数；真实侧必填无默认值，mini 校验为正整数 | `mini_ragas/synthesizers.py#L180-L182`；`src/ragas/testset/synthesizers/generate.py#L414-L426` |
| 合成测试集 | Testset / TestsetSample | 合成样本列表 + 元信息；样本回挂 synthesizer_name | `mini_ragas/synthesizers.py#L138`；`src/ragas/testset/synthesizers/testset_schema.py#L20-L59` |
| 指标基类 | Metric | 声明指标名、必选列与输出类型，提供校验后的打分入口 | `mini_ragas/metrics_base.py#L46`；`src/ragas/metrics/base.py#L75-L94` |
| 指标轮次类型 | MetricType | SINGLE_TURN / MULTI_TURN 枚举，约束指标适配的样本类型 | `mini_ragas/metrics_base.py`；`src/ragas/metrics/base.py#L51-L64` |
| 指标输出类型 | MetricOutputType | binary / discrete / continuous / ranking 枚举 | `mini_ragas/metrics_base.py#L29`；`src/ragas/metrics/base.py#L67-L71` |
| LLM / Embedding 指标基类 | MetricWithLLM / MetricWithEmbeddings | 声明 llm / embeddings 依赖并在 init 校验非空的指标基类 | `src/ragas/metrics/base.py#L155-L189`、`L379-L389` |
| 上下文精度 | ContextPrecision | 相关上下文排位靠前位置的 precision@k 平均 | `mini_ragas/metrics_retrieval.py#L58`；`src/ragas/metrics/_context_precision.py#L311-L327` |
| 上下文召回 | ContextRecall | reference 拆为 claim 逐条看是否被检索上下文支持 | `mini_ragas/metrics_retrieval.py#L89`；`src/ragas/metrics/_context_recall.py#L88-L112` |
| 实体检索召回 | ContextEntityRecall | retrieved 实体集合与 reference 实体集合的交集占比 | `mini_ragas/metrics_retrieval.py#L115`；`src/ragas/metrics/_context_entities_recall.py#L91-L123` |
| 噪声敏感度 | NoiseSensitivity | 检索排位对噪声 / 相关上下文的敏感程度；mode 仅 relevant/irrelevant | `mini_ragas/metrics_retrieval.py#L140`；`src/ragas/metrics/_noise_sensitivity.py#L32-L50` |
| 忠实度 | Faithfulness | 回答 claim 被检索上下文支持的比例；不接收 reference | `mini_ragas/metrics_generation.py#L23`；`src/ragas/metrics/_faithfulness.py#L134-L150` |
| 回答相关性 | AnswerRelevancy | 反向生成问题与原问题的余弦相似度均值；strictness 默认 3 | `mini_ragas/metrics_generation.py#L58`；`src/ragas/metrics/_answer_relevance.py#L64-L94` |
| 回答正确性 | AnswerCorrectness | 事实性 F-beta 与语义相似按权重加权；weights 顺序 factuality 在前 | `mini_ragas/metrics_generation.py#L123`；`src/ragas/metrics/_answer_correctness.py#L141-L171` |
| 方面评审 | AspectCritic | 按定义的方面（definition）给出二值评判，strictness 默认 1 | `mini_ragas/metrics_custom.py#L72`；`src/ragas/metrics/_aspect_critic.py#L75-L122` |
| 离散档指标 | DiscreteMetric | 输出限定在 allowed_values 字符串取值域内的指标 | `mini_ragas/metrics_custom.py#L26`；`src/ragas/metrics/discrete.py#L19-L62` |
| 细则打分 | RubricsScore | 按 rubric 键分档匹配样本回答的指标 | `mini_ragas/metrics_custom.py#L120`；`src/ragas/metrics/_domain_specific_rubrics.py#L85-L132` |
| 主题贴合 | TopicAdherence | 实际回答主题与参考主题的 precision / recall / f1，默认 f1 | `mini_ragas/metrics_multiturn.py#L35`；`src/ragas/metrics/_topic_adherence.py#L136-L150` |
| 工具调用准确性 | ToolCallAccuracy | 实际调用与参考调用的对齐程度；默认 strict_order=True 有序对齐 | `mini_ragas/metrics_multiturn.py#L92`；`src/ragas/metrics/_tool_call_accuracy.py#L17-L60` |
| 工具调用 F1 | ToolCallF1 | 按 name+args 集合交集 / 差集计算的无序匹配 F1 | `mini_ragas/metrics_multiturn.py#L140`；`src/ragas/metrics/_tool_call_f1.py#L26-L37` |
| 目标达成 | GoalAccuracy | 多轮任务最终回答是否达成参考目标的二值判定 | `mini_ragas/metrics_multiturn.py#L166`；`src/ragas/metrics/_goal_accuracy.py#L104-L144` |
| 运行配置 | RunConfig | 超时、重试次数、退避上限、并发数、随机种子等执行配置 | `mini_ragas/executor.py#L29`；`src/ragas/run_config.py#L46-L53` |
| 执行器 | Executor | 异步并发执行器：提交零参 job 列表，返回同序结果 | `mini_ragas/executor.py#L57`；`src/ragas/executor.py#L19-L53` |
| 重试退避 | Retry / Backoff | 失败任务按指数退避重试；mini 用虚拟时钟不真 sleep，真实侧为 tenacity 退避 + 抖动 | `mini_ragas/executor.py#L82-L104`；`src/ragas/run_config.py#L61-L96` |
| 缓存接口 | CacheInterface / 缓存后端 | 真实侧缓存抽象 get/set/has_key；磁盘后端默认目录 `.cache` | `src/ragas/cache.py#L16-L46`、`L70-L88` |
| 缓存装饰器 | cacher | 按函数限定名 + 规范化参数哈希取键；backend 为 None 时原样返回函数 | `mini_ragas/cache.py#L108`；`src/ragas/cache.py#L198-L214` |
| 门禁基线 | Baseline | 指标均值快照，供与当前 run 逐指标对比 | `mini_ragas/gate.py#L30` |
| 门禁判定 | Gate / check_gate | 按阈值判定两次评测 delta 是否通过的教学补充组件 | `mini_ragas/gate.py#L106` |
| 反馈闭环 | Feedback Loop | bad case 挖掘 → 样本还原 → 回写数据集 → 回归评测的流程 | `mini_ragas/feedback.py#L84`；`docs/concepts/feedback/index.md` |
| 样本切片 | slice | 按 tag / 难度 / 长度等维度切分样本并逐指标聚合 | `mini_ragas/report.py#L24` |
| 失败聚类 | cluster_failures | 按 reason 前缀聚类低于阈值的失败样本 | `mini_ragas/report.py#L52` |
| 列名映射 | column_map | 标准列与用户列名的映射；方向为 `{标准列: 用户列名}` | `mini_ragas/schema.py#L292-L305`；`src/ragas/validation.py#L14-L20` |
| v1/v2 列名转换 | v1→v2 conversion | question/contexts/answer/ground_truth 自动转为 v2 标准列 | `mini_ragas/config.py` `REQUIRED_COLS_V1`；`src/ragas/utils.py#L213-L239` |
| 含糊回答 | noncommittal | 回避 / 不确定表述；AnswerRelevancy 全部问题命中时分数乘 0 | `mini_ragas/config.py` `NONCOMMITTAL_WORDS`；`src/ragas/metrics/_answer_relevance.py#L114-L129` |
| 表决条数 | strictness | judge 重复判定 / 反生成问题条数；Relevancy 默认 3，AspectCritic 默认 1 | `mini_ragas/metrics_generation.py#L58`；`src/ragas/metrics/_aspect_critic.py#L101` |
| 事实 / 语义权重 | weights | AnswerCorrectness 中事实性与语义相似度的权重对，顺序不可对调 | `mini_ragas/metrics_generation.py#L123`；`src/ragas/metrics/_answer_correctness.py#L168-L177` |
| TP/FP/FN 与 F-beta | TP / FP / FN / F-beta | 命中、误报、漏报计数与调和平均指标；beta 调偏精确或召回 | `mini_ragas/utils.py#L102`；`src/ragas/metrics/utils.py#L1-L22` |
| 实验装饰器 | experiment 装饰器 | 真实侧推荐的实验入口；旧 evaluate/aevaluate 带 DeprecationWarning | `src/ragas/evaluation.py#L447-L453`；`src/ragas/experiment.py#L201-L231` |

## 附录 C 源码定位表与案例对照

### C.1 真实侧源码定位表

下表按章节列出真实侧 `src/ragas/...` 锚点文件与行区间；区间来自只读源码侦察记录（`_work/source_lines_part1/2/3.txt`），未列入未在书中锚定的文件。

默认指标集与执行配置两个高频锚点片段如下：

**`src/ragas/evaluation.py · 第 139–144 行`（真实源码）**

```python
        from ragas.metrics._answer_relevance import answer_relevancy
        from ragas.metrics._context_precision import context_precision
        from ragas.metrics._context_recall import context_recall
        from ragas.metrics._faithfulness import faithfulness

        metrics = [answer_relevancy, context_precision, faithfulness, context_recall]
```

**`src/ragas/run_config.py · 第 46–53 行`（真实源码）**

```python
    -----
    The `__post_init__` method initializes the `rng` attribute as a numpy random
    number generator using the specified seed.
    """

    timeout: int = 180
    max_retries: int = 10
    max_wait: int = 60
```

| 对应章 | 真实侧文件 | 行区间 | 锚点内容 |
| --- | --- | --- | --- |
| 0.1 | `src/ragas/__init__.py` | L16-L25 | `__version__` 动态读取与包级公开导出 |
| 0.1 | `src/ragas/metrics/__init__.py` | L101-L123 | 指标基类公开导出与旧名兼容映射 |
| 0.2 | `src/ragas/executor.py` | L18-L54 | Executor 数据类默认值与字段 |
| 0.2 | `src/ragas/run_config.py` | L18-L60 | RunConfig 字段默认值与 rng 构造 |
| 0.2 | `src/ragas/async_utils.py` | L22-L55 | nest_asyncio 补丁与信号量并发 |
| 0.3 | `src/ragas/metrics/base.py` | L41-L48 | VALID_COLUMNS 合法样本字段 |
| 0.3 | `src/ragas/metrics/base.py` | L51-L94 | MetricType / MetricOutputType 枚举与 Metric 基类 |
| 0.4 | `src/ragas/dataset_schema.py` | L317-L375 | EvaluationDataset 容器与判定方法 |
| 0.4 | `src/ragas/evaluation.py` | L146-L155 | 列映射 → v1 转换 → 数据集装配 → 校验链路 |
| 0.4 | `src/ragas/evaluation.py` | L243-L278 | 逐样本提交与单 / 多轮分流 |
| 1 | `src/ragas/dataset_schema.py` | L54-L97 | SingleTurnSample 字段全 Optional |
| 1 | `src/ragas/dataset_schema.py` | L100-L122 | MultiTurnSample 字段定义 |
| 1 | `src/ragas/dataset_schema.py` | L124-L167 | 消息类型与 ToolMessage 次序校验 |
| 2 | `src/ragas/dataset_schema.py` | L222-L236 | HF Dataset 互转 |
| 2 | `src/ragas/dataset_schema.py` | L272-L299 | CSV / JSONL 存取（无 to_json） |
| 3 | `src/ragas/metrics/result.py` | L11-L39 | MetricResult：value / reason / traces |
| 3 | `src/ragas/dataset_schema.py` | L498-L552 | total_tokens / total_cost 缺 cost_cb 抛错 |
| 4 | `src/ragas/llms/base.py` | L624-L632 | llm_factory 签名与默认 provider |
| 4 | `src/ragas/embeddings/openai_provider.py` | L17-L24 | OpenAI 默认嵌入模型 text-embedding-3-small |
| 4 | `src/ragas/prompt/mixin.py` | L17-L39 | PromptMixin 提示词收集与归并 |
| 4 | `src/ragas/cost.py` | L15-L18 | TokenUsage 字段结构 |
| 4 | `src/ragas/cache.py` | L70-L88 | DiskCacheBackend 默认目录 `.cache` |
| 5 | `src/ragas/testset/graph.py` | L23-L52 | NodeType 枚举与 Node 默认值 |
| 5 | `src/ragas/testset/graph.py` | L92-L118 | Relationship 默认单向 |
| 5 | `src/ragas/testset/graph.py` | L161-L181 | KnowledgeGraph.add 类型分派 |
| 6 | `src/ragas/testset/transforms/base.py` | L32-L46 | BaseGraphTransformation 抽象基类 |
| 6 | `src/ragas/testset/transforms/engine.py` | L23-L77 | Parallel 展开与 apply_transforms |
| 6 | `src/ragas/testset/transforms/extractors/llm_based.py` | L172-L392 | 各抽取器默认属性键 |
| 7 | `src/ragas/testset/synthesizers/base.py` | L80-L94 | BaseSynthesizer name 兜底规则 |
| 7 | `src/ragas/testset/synthesizers/single_hop/specific.py` | L41-L42 | 单跳具体合成器显式 name |
| 7 | `src/ragas/testset/synthesizers/multi_hop/abstract.py` | L32-L35 | 多跳抽象合成器显式 name |
| 7 | `src/ragas/testset/synthesizers/multi_hop/specific.py` | L30-L33 | 多跳具体合成器显式 name |
| 8 | `src/ragas/testset/synthesizers/generate.py` | L414-L426 | generate 签名与 raise_exceptions=True |
| 8 | `src/ragas/testset/synthesizers/utils.py` | L5-L13 | calculate_splitValues 概率切分 |
| 9 | `src/ragas/testset/synthesizers/testset_schema.py` | L46-L78 | Testset / TestsetSample 结构 |
| 9 | `src/ragas/testset/synthesizers/testset_schema.py` | L137-L151 | from_annotated 只收 approved 样本 |
| 10 | `src/ragas/metrics/_context_precision.py` | L82-L108 | LLMContextPrecisionWithReference 契约 |
| 10 | `src/ragas/metrics/_context_recall.py` | L88-L112 | LLMContextRecall 契约与聚合 |
| 11 | `src/ragas/metrics/_context_entities_recall.py` | L91-L131 | ContextEntityRecall 实体交集公式 |
| 11 | `src/ragas/metrics/_noise_sensitivity.py` | L32-L56 | NoiseSensitivity mode 校验 |
| 12 | `src/ragas/metrics/base.py` | L75-L118 | Metric 契约字段与 required_columns 剥离后缀 |
| 12 | `src/ragas/metrics/base.py` | L155-L189 | MetricWithLLM init 校验 |
| 13 | `src/ragas/metrics/base.py` | L392-L513 | SingleTurnMetric 同步 / 异步打分包装 |
| 13 | `src/ragas/validation.py` | L37-L63 | 列存在性与样本类型校验 |
| 14 | `src/ragas/metrics/_faithfulness.py` | L134-L150 | Faithfulness 列契约与输出类型 |
| 14 | `src/ragas/metrics/_faithfulness.py` | L182-L214 | 空语句返回 NaN 与 NLI 判定流程 |
| 15 | `src/ragas/metrics/_answer_relevance.py` | L64-L94 | ResponseRelevancy 契约与 strictness=3 |
| 15 | `src/ragas/metrics/_answer_relevance.py` | L114-L129 | 余弦均值与 noncommittal 乘 0 |
| 16 | `src/ragas/metrics/_answer_correctness.py` | L141-L186 | AnswerCorrectness 权重与校验 |
| 16 | `src/ragas/metrics/_answer_correctness.py` | L223-L269 | F1 与相似度加权聚合 |
| 17 | `src/ragas/metrics/_aspect_critic.py` | L75-L138 | AspectCritic 构造与 odd 票处理 |
| 17 | `src/ragas/metrics/discrete.py` | L19-L62 | DiscreteMetric 取值域校验 |
| 18 | `src/ragas/metrics/_topic_adherence.py` | L136-L150 | TopicAdherence mode 默认 f1 |
| 18 | `src/ragas/metrics/_tool_call_f1.py` | L56-L68 | ToolCallF1 集合口径公式 |
| 19 | `src/ragas/evaluation.py` | L349-L366 | evaluate 默认参数与失败语义 |
| 19 | `src/ragas/executor.py` | L110-L141 | 并发数取自 run_config |
| 19 | `src/ragas/cache.py` | L184-L196 | 缓存键哈希生成 |
| 19 | `src/ragas/cost.py` | L161-L185 | 成本回调与 total_cost 抛错条件 |
| 20 | `src/ragas/llms/base.py` | L69-L108 | BaseRagasLLM 抽象方法 |
| 20 | `src/ragas/embeddings/base.py` | L29-L65 | BaseRagasEmbedding 抽象方法 |
| 21 | `src/ragas/dataset_schema.py` | L438-L456 | EvaluationResult 聚合与 traces 解析 |
| 21 | `src/ragas/dataset.py` | L31-L110 | DataTable 后端同步与加载 |
| 22 | `src/ragas/cli.py` | L44-L92 | baseline 与 delta 表格展示（无 pass/fail 阻断） |
| 22 | `src/ragas/optimizers/genetic.py` | L129-L141 | GeneticOptimizer 优化器入口 |
| 23 | `src/ragas/dataset_schema.py` | L288-L300 | JSONL 逐行序列化与回读 |
| 23 | `src/ragas/backends/registry.py` | L282-L296 | 后端注册表与 entry point 发现 |
| 24 | `src/ragas/_analytics.py` | L41-L55 | 遥测开关环境变量与短路口径 |
| 24 | `src/ragas/exceptions.py` | L4-L111 | 真实侧异常类清单 |

### C.2 mini 侧 21 模块定位表

下表行数由 `wc -l mini_ragas/*.py` 现算，合计 3,794 行；公开导出 `__all__` 105 项，包版本 `__version__="0.1.0"`。

异常基类与多轮消息次序校验两个高频 mini 锚点片段如下：

**`mini_ragas/errors.py · 第 24–66 行`（mini 内核）**

```python
class RagasError(Exception):
    """所有 mini_ragas 业务异常的基类。

    对应真实侧 ``ragas.exceptions.RagasException``：携带固定文案、机器码与
    附加结构化上下文；``details`` 不参与消息拼接，便于教学回放故障快照。

    Attributes:
        message: 固定文案，可直接断言。
        code: 机器可读字符串码（如 ``validation_error``）。
        details: 附加结构化上下文（不参与消息文案）。
    """

    code: str = "ragas_error"

    def __init__(
        self, message: str, details: Optional[Dict[str, Any]] = None
    ) -> None:
        super().__init__(message)
        self.message: str = message
        self.details: Dict[str, Any] = dict(details or {})

    def __str__(self) -> str:  # pragma: no cover - 委托 message
        return self.message

    def to_dict(self) -> Dict[str, Any]:
        """序列化为错误体（``{code, message, details}``）。"""
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


class ValidationError(RagasError):
    """输入 / 配置 / 样本类型校验失败。

    对应真实侧 ``validation.py`` 的列存在性校验与单/多轮类型匹配校验：
    样本类型与指标类型不符、取值域非法、字段缺失但不可缺省等场景上抛。
    """

    code: str = "validation_error"


```

**`mini_ragas/schema.py · 第 148–176 行`（mini 内核）**

```python
        """
        if not isinstance(messages, list):
            raise ValidationError(
                "MultiTurnSample.user_input must be a list of messages"
            )
        seen_assistant = False
        for index, message in enumerate(messages):
            if isinstance(message, HumanMessage):
                continue
            if isinstance(message, AIMessage):
                seen_assistant = True
                continue
            if isinstance(message, ToolMessage):
                if not seen_assistant:
                    raise ValidationError(
                        f"ToolMessage cannot appear before any AIMessage (position {index})"
                    )
                previous = messages[index - 1]
                prev_ok = isinstance(previous, ToolMessage) or (
                    isinstance(previous, AIMessage) and previous.tool_calls is not None
                )
                if not prev_ok:
                    raise ValidationError(
                        f"ToolMessage must follow an AIMessage with tool_calls "
                        f"or another ToolMessage (position {index})"
                    )
                continue
            raise ValidationError(
                f"unsupported message type at position {index}: {type(message).__name__}"
```

| 模块 | 行数 | 职责 | 代表符号 |
| --- | --- | --- | --- |
| `errors.py` | 178 | 异常层级、机器码、固定文案与错误体回放 | `RagasError`、`ValidationError`、`MissingColumnError`、`MetricExecutionError`、`EvaluatorTimeoutError`、`JudgeScriptExhausted`、`GateError`、`SynthesizerError`、`CacheKeyError`、`ERROR_REGISTRY`、`error_from_dict` |
| `config.py` | 153 | 全局常量：版本、合法列、执行默认值、指标默认值与词表 | `__version__`、`VALID_COLUMNS`、`REQUIRED_COLS_V1`、`DEFAULT_TIMEOUT`、`DEFAULT_MAX_RETRIES`、`DEFAULT_MAX_WORKERS`、`DEFAULT_STRICTNESS`、`DEFAULT_WEIGHTS`、`DEFAULT_METRICS`、`NONCOMMITTAL_WORDS` |
| `utils.py` | 115 | 通用工具：分词、实体集、切句、聚合、F1、哈希与命名转换 | `is_nan`、`tokenize`、`entity_set`、`split_sentences`、`split_claims`、`mean`、`f1_score`、`stable_hash`、`camel_to_snake`、`round6` |
| `judge.py` | 181 | 脚本判定器、哈希嵌入、余弦与 token 用量 | `TokenUsage`、`ScriptedJudge`、`HashEmbedding`、`cosine` |
| `schema.py` | 347 | 样本、消息与数据集模型及列映射 / 校验 | `HumanMessage`、`AIMessage`、`ToolMessage`、`SingleTurnSample`、`MultiTurnSample`、`convert_v1_to_v2`、`EvaluationDataset` |
| `result.py` | 160 | 单条 / 数据集级结果模型与聚合 | `MetricResult`、`EvaluationResult`、`process`、`aggregate`、`filter_valid` |
| `graph.py` | 207 | 内存知识图谱节点、边与存取 | `NodeType`、`Node`、`Relationship`、`KnowledgeGraph` |
| `transforms.py` | 214 | 图谱变换与组合流水线 | `Transform`、`Parallel`、`HeadlineSplitter`、`SummaryExtractor`、`KeyphrasesExtractor`、`TitleExtractor`、`HeadlinesExtractor`、`NERExtractor`、`ThemesExtractor`、`JaccardSimilarityBuilder`、`OverlapScoreBuilder`、`apply_transforms` |
| `synthesizers.py` | 213 | 查询场景枚举与三类合成器、测试集生成 | `QueryLength`、`QueryStyle`、`Scenario`、`TestsetSize`、`BaseSynthesizer`、`SingleHopSpecificQuerySynthesizer`、`MultiHopAbstractQuerySynthesizer`、`MultiHopSpecificQuerySynthesizer`、`Testset`、`generate_testset` |
| `metrics_base.py` | 134 | 指标基类体系与校验三段式 | `MetricOutputType`、`MetricType`、`Metric`、`SingleTurnMetric`、`MultiTurnMetric` |
| `metrics_retrieval.py` | 186 | 检索侧四指标 | `ContextPrecision`、`ContextRecall`、`ContextEntityRecall`、`NoiseSensitivity` |
| `metrics_generation.py` | 188 | 生成侧三指标 | `Faithfulness`、`AnswerRelevancy`、`AnswerCorrectness` |
| `metrics_custom.py` | 157 | 自定义离散 / 方面 / 细则指标 | `DiscreteMetric`、`AspectCritic`、`RubricsScore` |
| `metrics_multiturn.py` | 205 | 多轮与 Agent 指标 | `TopicAdherence`、`ToolCallAccuracy`、`ToolCallF1`、`GoalAccuracy` |
| `executor.py` | 137 | 异步并发执行器与运行配置 | `RunConfig`、`Executor` |
| `cache.py` | 134 | 内存 / 文件缓存后端与缓存装饰器 | `InMemoryCache`、`FileCache`、`cacher` |
| `evaluate.py` | 241 | 指标装配、批量评测入口与结果装配 | `resolve_metric`、`aevaluate`、`evaluate` |
| `report.py` | 136 | 切片聚合、失败聚类与 Markdown 报告 | `slice_scores`、`cluster_failures`、`to_markdown` |
| `gate.py` | 151 | CI 回归门禁（教学补充） | `DEFAULT_THRESHOLDS`、`Baseline`、`ComparisonResult`、`GateReport`、`compare_runs`、`check_gate` |
| `feedback.py` | 123 | 反馈闭环（教学补充） | `bad_cases`、`bad_cases_to_samples`、`append_to_dataset` |
| `__init__.py` | 234 | 包公开导出 | `__version__`、`__all__` |

### C.3 25 个案例对照表

快照文件位于 `outputs/expected/`，文件名 stem 与 `demos/` 案例文件 stem 一致；`demos/_support.py`、`demos/run_all.py` 不计入 25 案例。第 24 章为纯面试章，不配 demo。

| # | stem | 对应章 | 快照文件 | 一句话说明 |
| --- | --- | --- | --- | --- |
| 1 | `prelude_01_first_eval_run` | 第零篇 0.4 | `outputs/expected/prelude_01_first_eval_run.txt` | 最小全链路：4 条样本跑默认 4 指标并聚合，演示未记账时报错口径 |
| 2 | `prelude_02_repo_map` | 第零篇 0.1 | `outputs/expected/prelude_02_repo_map.txt` | 仓库地图：真实侧 238 个 .py / 41,127 行与 mini 侧 21 个 .py / 3,794 行 / 105 导出对照 |
| 3 | `demo_01_sample_dataset` | 第 1 章 | `outputs/expected/demo_01_sample_dataset.txt` | 单轮 / 多轮样本字段、JSONL 往返与 ToolMessage 次序校验 |
| 4 | `demo_02_load_align` | 第 2 章 | `outputs/expected/demo_02_load_align.txt` | 列名映射方向、缺失列校验与 v1/v2 对齐演练 |
| 5 | `demo_03_result_model` | 第 3 章 | `outputs/expected/demo_03_result_model.txt` | MetricResult / EvaluationResult、NaN 过滤聚合与成本槽位演示 |
| 6 | `demo_04_judge_config` | 第 4 章 | `outputs/expected/demo_04_judge_config.txt` | ScriptedJudge 四级取值、HashEmbedding 确定性、维度不一致与跨模型用量相加报错 |
| 7 | `demo_05_knowledge_graph` | 第 5 章 | `outputs/expected/demo_05_knowledge_graph.txt` | 节点 / 边构造、邻居查询、类型计数与默认单向口径 |
| 8 | `demo_06_transforms` | 第 6 章 | `outputs/expected/demo_06_transforms.txt` | 切分、摘要、关键词、实体、主题抽取与相似度 / 重合度建边 |
| 9 | `demo_07_synthesizers` | 第 7 章 | `outputs/expected/demo_07_synthesizers.txt` | 三类合成器候选数、persona 循环与规模 / 场景非法输入报错 |
| 10 | `demo_08_generation_flow` | 第 8 章 | `outputs/expected/demo_08_generation_flow.txt` | 场景到样本、参考上下文 / 回答回填与保存复用 |
| 11 | `demo_09_quality_control` | 第 9 章 | `outputs/expected/demo_09_quality_control.txt` | 去重、可答性、待复核队列与 PII 脱敏（教学补充流程） |
| 12 | `demo_10_context_precision_recall` | 第 10 章 | `outputs/expected/demo_10_context_precision_recall.txt` | precision@k 平均与 claim 支持率，无相关上下文记 NaN |
| 13 | `demo_11_entities_noise` | 第 11 章 | `outputs/expected/demo_11_entities_noise.txt` | 实体交集召回与 NoiseSensitivity 两种 mode 对照 |
| 14 | `demo_12_retrieval_eval` | 第 12 章 | `outputs/expected/demo_12_retrieval_eval.txt` | 日志接入字段对齐、分块粒度 × top-k 对 recall 的影响 |
| 15 | `demo_13_metric_pitfalls` | 第 13 章 | `outputs/expected/demo_13_metric_pitfalls.txt` | judge 波动、分块粒度、重复上下文虚高与脚本耗尽降级 NaN |
| 16 | `demo_14_faithfulness` | 第 14 章 | `outputs/expected/demo_14_faithfulness.txt` | claim 拆分、证据支持率与空回答 NaN、阈值档位对照 |
| 17 | `demo_15_answer_relevancy` | 第 15 章 | `outputs/expected/demo_15_answer_relevancy.txt` | 反向问题生成、余弦均值、strictness 对照与 noncommittal 乘 0 |
| 18 | `demo_16_answer_correctness` | 第 16 章 | `outputs/expected/demo_16_answer_correctness.txt` | 事实性 F1 与语义相似加权、权重顺序与零语义权重省略 embedding |
| 19 | `demo_17_custom_metrics` | 第 17 章 | `outputs/expected/demo_17_custom_metrics.txt` | DiscreteMetric / AspectCritic / RubricsScore 与自定义关键词覆盖指标 |
| 20 | `demo_18_multiturn_tools` | 第 18 章 | `outputs/expected/demo_18_multiturn_tools.txt` | 主题贴合、工具调用准确 / F1、目标达成与消息次序报错 |
| 21 | `demo_19_batch_eval` | 第 19 章 | `outputs/expected/demo_19_batch_eval.txt` | RunConfig 默认值、分批一致性、失败降级、重试、超时与缓存命中 |
| 22 | `demo_20_framework_integration` | 第 20 章 | `outputs/expected/demo_20_framework_integration.txt` | LangChain / LlamaIndex / Haystack 三类适配器评测与列映射 |
| 23 | `demo_21_report` | 第 21 章 | `outputs/expected/demo_21_report.txt` | 切片聚合、失败聚类、Markdown 报告与逐样本查看 |
| 24 | `demo_22_ci_gate` | 第 22 章 | `outputs/expected/demo_22_ci_gate.txt` | 基线对比、delta 阈值判定与未知指标门禁报错（教学补充） |
| 25 | `demo_23_feedback_loop` | 第 23 章 | `outputs/expected/demo_23_feedback_loop.txt` | bad case 挖掘、深拷贝回写数据集与回归评测闭环 |

## 附录 D 错误与异常速查

### D.1 异常层级与机器码

下表 9 个异常类逐条对照 `mini_ragas/errors.py`；机器码为类属性 `code`，固定文案在构造时按占位符插值，模板措辞不改写。真实侧对应的列缺失 / 类型不匹配在 `src/ragas/validation.py` 中抛 ValueError 口径，执行器超时与重试耗尽在 `src/ragas/executor.py` / `src/ragas/run_config.py` 链路包装后上抛。

| 异常类 | 机器码 | 触发条件 | 固定文案 / 构造方式 | 出处 |
| --- | --- | --- | --- | --- |
| `RagasError` | `ragas_error` | 所有业务异常基类，内部错误兜底 | `message` 由子类传入；`details` 不参与消息拼接 | `mini_ragas/errors.py#L24` |
| `ValidationError` | `validation_error` | 输入 / 配置 / 样本类型校验失败 | 各模块固定文案（见 D.2） | `mini_ragas/errors.py#L57` |
| `MissingColumnError` | `missing_column_error` | 样本缺少指标声明的必选列 | 构造方式：`MissingColumnError(missing, details=None)`；文案 `missing required columns: <列名列表>` | `mini_ragas/errors.py#L67` |
| `MetricExecutionError` | `metric_execution_error` | 指标单条计算失败，重试耗尽后仍未成功 | 由 Executor 在 `raise_exceptions=True` 时包装上抛，文案 `job failed after <max_retries> retries` | `mini_ragas/errors.py#L90`；`mini_ragas/executor.py#L106` |
| `EvaluatorTimeoutError` | `evaluator_timeout_error` | 单条评测任务超过 `RunConfig.timeout` 仍未完成 | 超时在执行器内包装为该类型；`raise_exceptions=False` 时最终降级 NaN，不单独保留超时类型 | `mini_ragas/errors.py#L100`；`mini_ragas/executor.py` |
| `JudgeScriptExhausted` | `judge_script_exhausted` | ScriptedJudge 脚本响应已耗尽，没有下一条可返回 | 文案 `judge script exhausted: role=<role!r>, key=<key!r>, prompt=<prompt!r>` | `mini_ragas/errors.py#L110`；`mini_ragas/judge.py#L118` |
| `GateError` | `gate_error` | 门禁配置 / 对比口径非法（教学补充，真实仓库无内置阈值门禁） | 文案 `metric not present in comparison: <metric!r>` | `mini_ragas/errors.py#L121`；`mini_ragas/gate.py#L126` |
| `SynthesizerError` | `synthesizer_error` | 测试集合成流程失败：图谱节点不足、查询分布非法等 | 文案如 `unknown scenario: <场景>` / `no synthesizable candidates in knowledge graph` | `mini_ragas/errors.py#L130`；`mini_ragas/synthesizers.py#L191-L200` |
| `CacheKeyError` | `cache_key_error` | 缓存键不存在或缓存后端读写失败 | 文案 `cache miss: <key>` | `mini_ragas/errors.py#L140`；`mini_ragas/cache.py#L46`、`L90` |

### D.2 各模块 raise 文案逐条核对

下表文案逐字取自 `mini_ragas/` 各模块 raise 语句，占位符用 `<...>` 标注；`!r` 表示运行时按 `repr` 插值。

| 模块 | 行号 | 异常类 | 固定文案模板 |
| --- | --- | --- | --- |
| `cache.py` | L46 | `CacheKeyError` | `cache miss: <key>`（内存缓存取未命中键） |
| `cache.py` | L90 | `CacheKeyError` | `cache miss: <key>`（文件缓存取未命中键） |
| `evaluate.py` | L95 | `ValidationError` | `unknown metric: <metric!r>` |
| `evaluate.py` | L97 | `ValidationError` | `unsupported metric type: <类型名>` |
| `evaluate.py` | L162 | `MissingColumnError` | `missing required columns: <列名列表>` |
| `executor.py` | L52 | `ValidationError` | `max_workers must be positive` |
| `executor.py` | L54 | `ValidationError` | `max_retries must be non-negative` |
| `executor.py` | L106 | `MetricExecutionError` | `job failed after <max_retries> retries`（`from last_error`） |
| `feedback.py` | L48 | `ValidationError` | `metric not present in result: <metric!r>` |
| `feedback.py` | L81 | `ValidationError` | `unsupported sample type: <类型名>` |
| `gate.py` | L126 | `GateError` | `metric not present in comparison: <metric!r>`（快照原文：`metric not present in comparison: 'nope'`） |
| `judge.py` | L31 | `ValidationError` | `cannot add token usage for different models: <self.model!r> vs <other.model!r>` |
| `judge.py` | L89 | `ValidationError` | `script must be a dict or a list of strings` |
| `judge.py` | L118 | `JudgeScriptExhausted` | `judge script exhausted: role=<role!r>, key=<key!r>, prompt=<prompt!r>` |
| `judge.py` | L145 | `ValidationError` | `embedding dim must be positive` |
| `judge.py` | L175 | `ValidationError` | `cosine dimension mismatch: <len(a)> vs <len(b)>`（快照原文：`cosine dimension mismatch: 64 vs 32`） |
| `metrics_base.py` | L76 | `ValidationError` | `metric <name!r> expects SingleTurnSample but got MultiTurnSample` |
| `metrics_base.py` | L83 | `ValidationError` | `metric <name!r> expects MultiTurnSample but got SingleTurnSample` |
| `metrics_base.py` | L96 | `MissingColumnError` | `missing required columns: <列名列表>` |
| `metrics_base.py` | L122 | `NotImplementedError` | 基类抽象打分入口未覆写 |
| `metrics_custom.py` | L47 | `ValidationError` | `allowed_values must not be empty`（快照原文即此句） |
| `metrics_custom.py` | L92 | `ValidationError` | `strictness must be positive` |
| `metrics_generation.py` | L79 | `ValidationError` | `strictness must be positive` |
| `metrics_generation.py` | L142 | `ValidationError` | `weights must be a (factuality, semantic) pair`（快照原文即此句） |
| `metrics_multiturn.py` | L49 | `ValidationError` | `invalid TopicAdherence mode: <mode!r> (precision/recall/f1)` |
| `metrics_retrieval.py` | L157 | `ValidationError` | `invalid NoiseSensitivity mode: <mode!r> (relevant/irrelevant)`（快照原文：`invalid NoiseSensitivity mode: 'strict' (relevant/irrelevant)`） |
| `result.py` | L105 | `RagasError` | `token usage is not recorded: pass token_usage_parser to evaluate() before calling total_tokens()` |
| `schema.py` | L150 | `ValidationError` | `MultiTurnSample.user_input must be a list of messages` |
| `schema.py` | L162 | `ValidationError` | `ToolMessage cannot appear before any AIMessage (position <index>)`（快照原文：`ToolMessage cannot appear before any AIMessage (position 1)`；另一快照 position 0） |
| `schema.py` | L170 | `ValidationError` | `ToolMessage must follow an AIMessage with tool_calls or another ToolMessage (position <index>)` |
| `schema.py` | L175 | `ValidationError` | `unsupported message type at position <index>: <类型名>` |
| `schema.py` | L226 | `ValidationError` | `unsupported message role: <role!r>` |
| `schema.py` | L319 | `MissingColumnError` | `missing required columns: <列名列表>`（快照原文：`missing required columns: reference`） |
| `schema.py` | L327 | `ValidationError` | `unexpected sample types in dataset: <已排序类型名列表>` |
| `synthesizers.py` | L64 | `NotImplementedError` | 合成器基类 `synthesize` 未覆写 |
| `synthesizers.py` | L180 | `ValidationError` | `testset_size is required` |
| `synthesizers.py` | L182 | `ValidationError` | `testset_size must be positive` |
| `synthesizers.py` | L184 | `ValidationError` | `num_personas must be positive` |
| `synthesizers.py` | L191 | `SynthesizerError` | `unknown scenario: <未知场景>`（快照原文：`unknown scenario: no_such_scenario`） |
| `synthesizers.py` | L200 | `SynthesizerError` | `no synthesizable candidates in knowledge graph` |
| `transforms.py` | L33 | `NotImplementedError` | 变换基类 `__call__` 未覆写 |

### D.3 `error_from_dict` 码键方向口径差异

- `RagasError.to_dict()` 产出的是机器码 `code`（如 `judge_script_exhausted`、`validation_error`）；而 `ERROR_REGISTRY` 的键是**类名**（如 `JudgeScriptExhausted`、`ValidationError`）（`mini_ragas/errors.py#L151`、`L164`；TEST_ISSUES §2.1）。
- 因此用 `to_dict()` 的结果直接回放进 `error_from_dict` 时，注册表按机器码查不到，一律回落为基类 `RagasError`，消息文本保留；该行为由测试 `test_roundtrip_to_dict_then_from_dict` 固化。
- 更窄的限制：`MissingColumnError.__init__(missing, details=...)` 不接受基类的 `message=` 关键字，`error_from_dict` 按基类签名调用会抛 `TypeError`，无法还原为该子类；测试 `test_restore_missing_column` 固化该 `TypeError`。
- 直接以类名作 `code`（如 `"GateError"`）回放时可以正常命中对应子类。

## 附录 E 延伸阅读与口径边界

### E.1 真实侧必读文件清单

下列路径均在只读源码基线 `_refs/ragas/` 中核对存在；阅读顺序建议先读入口与数据模型，再读指标与执行器，最后回看集成、后端与实验层。

- 入口与评测编排：`src/ragas/evaluation.py`（evaluate / aevaluate、指标装配与结果装配）、`src/ragas/experiment.py`（experiment 装饰器与 version_experiment）、`src/ragas/cli.py`（typer 命令与 baseline/delta 表格）。
- 数据模型与结果：`src/ragas/dataset_schema.py`（SingleTurnSample / MultiTurnSample / EvaluationDataset / EvaluationResult）、`src/ragas/dataset.py`（DataTable / Dataset 与后端同步）、`src/ragas/messages.py`（消息模型）。
- 执行与运行配置：`src/ragas/executor.py`（并发执行器）、`src/ragas/run_config.py`（超时 / 重试 / 并发 / 种子）、`src/ragas/async_utils.py`（信号量与事件循环适配）。
- 缓存与成本：`src/ragas/cache.py`（缓存接口、磁盘后端与 cacher 装饰器）、`src/ragas/cost.py`（TokenUsage 与成本回调）。
- 指标体系：`src/ragas/metrics/base.py`（Metric / MetricType / 轮次分流基类）、`src/ragas/metrics/collections/`（modern 组件架构指标目录，含 answer_correctness、answer_relevancy、context_precision、context_recall、faithfulness、tool_call_accuracy、tool_call_f1、topic_adherence、noise_sensitivity 等子目录）；顶层 `src/ragas/metrics/_*.py` 为 legacy 实现。
- 合成测试集：`src/ragas/testset/graph.py`（图谱模型）、`src/ragas/testset/transforms/`（抽取器 / 切分器 / 关系构建器 / 引擎）、`src/ragas/testset/synthesizers/`（合成器基类、单跳 / 多跳合成器与 generate 总流程）、`src/ragas/testset/persona.py`、`src/ragas/testset/graph_queries.py`。
- LLM 与 Embedding 适配：`src/ragas/llms/base.py`（BaseRagasLLM / 包装器 / Instructor 抽象）、`src/ragas/llms/adapters/`、`src/ragas/llms/haystack_wrapper.py`、`src/ragas/embeddings/base.py`（BaseRagasEmbedding / BaseRagasEmbeddings）、`src/ragas/embeddings/openai_provider.py`、`src/ragas/embeddings/huggingface_provider.py`、`src/ragas/embeddings/litellm_provider.py`、`src/ragas/embeddings/google_provider.py`、`src/ragas/embeddings/haystack_wrapper.py`。
- 提示词：`src/ragas/prompt/pydantic_prompt.py`（结构化提示词与输出解析）、`src/ragas/prompt/mixin.py`、`src/ragas/prompt/base.py`、`src/ragas/prompt/metrics/`（指标提示词目录）。
- 框架与观测集成：`src/ragas/integrations/`（langchain、llama_index、langgraph、langsmith、helicone、opik、amazon_bedrock、griptape、r2r、swarm、ag_ui 与 tracing/langfuse、tracing/mlflow）。
- 后端与优化器：`src/ragas/backends/`（inmemory、local_csv、local_jsonl、gdrive 与注册表）、`src/ragas/optimizers/`（genetic、dspy_optimizer 与基类）、`src/ragas/losses.py`（优化损失抽象）。
- 工程常量与校验：`src/ragas/validation.py`（列存在性与类型匹配校验）、`src/ragas/config.py`（演示配置与优化器默认）、`src/ragas/exceptions.py`（真实侧异常家族）、`src/ragas/utils.py`（safe_nanmean 与通用工具）。

### E.2 口径边界（6 条）

1. **mini 规则近似不等于 LLM 判定**：mini 的 judge 是脚本文本、embedding 是哈希向量、指标是规则化词面比对；所有分数只用于演示流程、回归快照与教学，不代表真实 LLM / 嵌入模型的判定结果（KERNEL_NOTES 第 30 条）。
2. **真实侧只读不装不跑**：教程基线为 vibrantlabsai/ragas v0.4.4（commit 8c63f10d500c44efbf24fdb9e2920de2104c321c），源码仅做锚点精读，未安装、未联网运行；真实侧运行结果、模型表现与成本数字不在本教程口径内。
3. **gate / feedback 是教学补充**：`mini_ragas/gate.py`、`mini_ragas/feedback.py` 为教程在外部 CI 层自建的镜像；真实 ragas v0.4.4 无内置阈值门禁，`validation.py` 只做列存在性与样本类型校验，CLI `evals --baseline` 仅展示 baseline/delta（PITFALLS P3-10）。
4. **第三方工具对照未联网核验**：DeepEval、TruLens、RAGChecker 等第三方工具，以及 Haystack / LangChain / LlamaIndex 之外的框架适配，本教程未联网核验；不写其版本号、参数表与 benchmark 数字。
5. **快照数值依赖 HashEmbedding 维度与 judge 脚本**：快照中的余弦相似度、语义分量与聚合均值随嵌入维度、脚本响应顺序与规则阈值变化；跨环境、跨嵌入模型的绝对分数不可直接比较，回归对比须固定同一口径（DEMO_ISSUES part2 [2-15]）。
6. **不构成生产阈值推荐**：附录与各章给出的门禁阈值、可答性重合阈值、失败聚类阈值均为教学演示值；生产环境的指标阈值、门禁线与人工复核比例，需在自己的金标准样本与语料上回归标定后确定。

### E.3 延伸阅读清单（按主题）

- **评测入口与结果模型**：先读 `src/ragas/evaluation.py` 装配与分流链路，配合 `src/ragas/dataset_schema.py` 的 EvaluationResult 字段与 `src/ragas/metrics/result.py` 的 traces 结构；对应第 3、19、21 章。
- **检索侧指标**：读 `src/ragas/metrics/_context_precision.py`、`_context_recall.py`、`_context_entities_recall.py`、`_noise_sensitivity.py`，再对照 `src/ragas/metrics/collections/` 下同名子目录的 modern 实现；对应第 10–12 章。
- **生成侧指标**：读 `src/ragas/metrics/_faithfulness.py`、`_answer_relevance.py`、`_answer_correctness.py`，重点看 claim 拆分契约、noncommittal 判定与 F-beta / 语义加权；对应第 14–16 章。
- **自定义与多轮指标**：读 `src/ragas/metrics/_aspect_critic.py`、`discrete.py`、`_topic_adherence.py`、`_tool_call_accuracy.py`、`_tool_call_f1.py`、`_goal_accuracy.py`；对应第 17–18 章。
- **合成测试集**：读 `src/ragas/testset/graph.py` 图谱模型，`src/ragas/testset/transforms/` 变换流水线，`src/ragas/testset/synthesizers/` 场景分布与 generate 总流程；对应第 5–9 章。
- **工程化与闭环**：读 `src/ragas/executor.py`、`src/ragas/run_config.py`、`src/ragas/cache.py`、`src/ragas/cost.py`，再看 `src/ragas/experiment.py`、`src/ragas/cli.py` 与 `src/ragas/backends/`；对应第 19–23 章。
- **框架集成与观测**：读 `src/ragas/llms/base.py`、`src/ragas/embeddings/base.py` 抽象契约，再按 `src/ragas/integrations/` 清单看具体包装器与 tracing 上报；对应第 20 章。
- **文档侧概念**：`docs/concepts/` 下组件、指标、反馈、测试数据生成、实验记录与数据集概念说明，可作为源码阅读的概念补充；文档与源码映射以 `_refs/ragas/docs/` 实测文件为准。

附录内引用的真实侧行号均来自只读源码侦察记录；如后续切换基线版本，需重新核对文件路径与行区间，不沿用本附录编号。
