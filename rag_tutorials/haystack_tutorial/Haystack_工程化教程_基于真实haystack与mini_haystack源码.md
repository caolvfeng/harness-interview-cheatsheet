# 前言

## 这本教材写给谁、解决什么问题

这本教材面向已经具备 Python 基础、了解 RAG 基本概念，正在准备 Agent 算法工程师 / Agent 产品经理方向求职与能力成长的读者。它不做「什么是 RAG、什么是向量数据库」式的科普，而是把 Haystack 这个 Agent Harness 骨架一层层拆开：组件契约长什么样、管线图如何做类型校验、输入输出端口如何推断、序列化白名单拦截什么、检索与融合的分数怎么算、工具与 Agent 循环的失败路径有哪些、评测指标在管线里如何落地、追踪 span 在异常时是否仍然闭合。

全书的结论一律落到两类可核验证据上：一是 `_refs\haystack` 中真实 haystack-ai 3.6.0 源码的具体文件与行号区间；二是 `outputs\expected\` 下 32 份本机离线实测快照。凡正文出现的字段名、默认值、返回键、异常类型与文案、数字与输出行，均以快照、docs 与源码为准，不做凭印象的概括。

教材统一使用一个虚构的「车型成本工程部」知识库场景：`demos/_support.py` 的 `COST_CORPUS` 共 6 篇文档，覆盖线束选材、铝件调价、BOM 成本测算、供应商报价、成本预测、包装物流六个主题；`Document` 显式 `id="doc::<key>"`，`meta={key, cat, dept, year}`。所有 demo 离线运行，不依赖任何 LLM API Key 或外部网络。

## Haystack 3.6.0 定位与组成总览

Haystack 是 deepset 开源的流水线编排框架：业务被拆成一个个可复用的**组件（Component）**，组件之间通过**显式 DAG 管线（Pipeline）**连接；框架在连边时做端口双向校验，在运行时按拓扑调度、把上游输出键接到下游输入端口，并把叶子组件的结果聚合为最终字典。相对自由对话式编排，Haystack 的取舍是「图显式、契约强、可序列化、可评测」。

下表把 Haystack 3.6.0 的组成层映射到真实源码文件、本工程的零依赖教学模块 `mini_haystack`，以及教材对应章节。真实源码路径相对 `_refs\haystack`，行号口径见 `docs/source_map.md`。

| 组成层 | 真实源码（`haystack/` 下） | mini 模块 | 对应章节 |
|---|---|---|---|
| 数据基元：Document / ChatMessage / GeneratedAnswer / StreamingChunk / Secret | `dataclasses/document.py`、`dataclasses/chat_message.py`、`dataclasses/answer.py`、`dataclasses/streaming_chunk.py`、`utils/auth.py` | `datatypes.py` | 第 1、21 章 |
| 组件契约：`@component`、输入/输出端口、Sockets、Variadic | `core/component/component.py` | `component.py` | 第 5 章 |
| 管线引擎：Pipeline 图、connect 校验、run 调度、序列化、生命周期 | `core/pipeline/base.py`、`core/pipeline/pipeline.py` | `pipeline.py`、`super_component.py` | 第 6–9 章 |
| 嵌套复用：SuperComponent | `core/super_component/super_component.py` | `super_component.py` | 第 9 章 |
| 文档库：InMemoryDocumentStore、过滤器 DSL、重复策略 | `document_stores/in_memory/document_store.py`、`document_stores/types/filter_policy.py`、`document_stores/types/policy.py` | `document_store.py` | 第 3 章 |
| 前处理：转换 / 清洗 / 切分 | `components/converters/txt.py`、`components/preprocessors/document_cleaner.py`、`document_splitter.py` | `converters.py`、`preprocessors.py` | 第 2 章 |
| 嵌入器（确定性 mock 嵌入） | `components/embedders/mock_document_embedder.py`、`mock_text_embedder.py` | `embedders.py` | 第 4 章 |
| 检索：BM25 / Dense、写入器 | `components/retrievers/in_memory/bm25_retriever.py`、`embedding_retriever.py`、`components/writers/document_writer.py` | `retrievers.py` | 第 11 章 |
| 结果融合与重排 | `components/joiners/document_joiner.py`、`components/rankers/lost_in_the_middle.py` | `joiners.py`、`rankers.py` | 第 12、13 章 |
| 构建器与生成器：Prompt / ChatPrompt / Answer / MockChatGenerator | `components/builders/prompt_builder.py`、`chat_prompt_builder.py`、`answer_builder.py`、`components/generators/chat/mock.py` | `builders.py`、`generators.py` | 第 16–18 章 |
| 路由：MetadataRouter / ConditionalRouter | `components/routers/metadata_router.py`、`conditional_router.py` | `routers.py` | 第 10 章 |
| 评测：MRR / Recall / AnswerExactMatch / Faithfulness | `components/evaluators/` 下对应模块 | `evaluators.py` | 第 22、23 章 |
| 结构化校验 | `components/validators/json_schema.py` | `validators.py` | 第 23 章 |
| 工具与 Agent 循环 | `tools/tool.py`、`tools/from_function.py`、`components/agents/agent.py` | `tools.py`、`agents.py` | 第 19、20 章 |
| 追踪：Tracer / Span / LoggingTracer | `tracing/tracer.py`、`tracing/logging_tracer.py` | `tracing.py` | 第 26 章 |
| 序列化与异常体系 | `core/serialization.py`、`core/errors.py` | `serialization.py`、`yaml_lite.py`、`errors.py` | 第 8 章及全书 |

## 两条学习轨道：真实源码只读副本 vs 零依赖 mini_haystack

教材采用双轨并行设计，两条轨道在同一套 demo 语料与输入上并排对照。

**轨道 A：真实 haystack-ai 3.6.0 源码只读副本。** 路径为 `D:\日常办公\harness-tutorial\_refs\haystack`，锁定版本 `v3.6.0`（pip 包 `haystack-ai==3.6.0`），commit `33e663dc342e65677b3c65bd385bdc94e2841733`。该副本只读，不进入源码 zip；正文中的 `{{include:real:...}}` 指令直接从这里按行号区间取码。

**轨道 B：零第三方依赖教学内核 `mini_haystack`。** 位于 `haystack_tutorial\mini_haystack\`，共 22 个业务模块（加上 `__init__.py` 共 23 个 `.py` 文件），约 2500 行纯 Python，复刻 3.6.0 的契约、端口推断、调度语义、失败路径与主要组件；嵌入与生成用确定性 mock 实现，全程离线。`docs/mini_api.md` 给出 mini 侧完整 API 速查，`docs/mini_deltas.md` 列出 19 条有意保留的口径差与未实现特性。

双轨对照由差分脚本 `_work\parity_check.py` 保障：同一输入下 mini 与真实 3.6.0 逐项比较，实测 **70 项中 69 项 SAME、1 项 DIFF**。唯一 DIFF 是 `Pipeline.to_dict()` 里组件 `type` 的模块前缀：真实侧为 `haystack.components.*`，mini 侧为 `mini_haystack.*`；其余 Document id、to_dict 形状、清洗切分结果、嵌入向量、BM25/向量检索 id 与分数、Joiner 三模式、Prompt/ChatPrompt 渲染、生成回复、AnswerBuilder 引用、路由分桶、评测指标、Tool schema 与 invoke、Agent 角色序列与末条消息，两侧均一致。

双轨的分工是：读真实源码理解框架边界与历史包袱，读 mini 模块看去掉供应商集成、网络、序列化白名单、真并发等外围之后，Harness 骨架本身剩什么；遇到口径差时，`docs/mini_deltas.md` 逐条标明哪边是真实行为、哪边是教学简化。

## 基线口径：以 3.6.0 源码为准，docs 2.27/3.x 冲突的处理

| 项 | 值 |
|---|---|
| 仓库 | deepset-ai/haystack |
| tag / 版本 | `v3.6.0`（pip 包 `haystack-ai==3.6.0`，本机实测 `haystack.__version__` 为 `3.6.0`） |
| commit | `33e663dc342e65677b3c65bd385bdc94e2841733` |
| 只读源码 | `D:\日常办公\harness-tutorial\_refs\haystack`（不进 zip） |
| venv | `haystack_tutorial\.venv`，Python 3.13.16，含 haystack-ai 3.6.0 与 python-docx |

官方文档站同时存在 **2.27** 与 **3.x** 两套文档，二者在 `Pipeline.connect` 语义、`Document` 字段、工具/Agent 位置等处互相冲突。本教程一律以 `v3.6.0` tag 源码为准；凡与 docs 不一致处，正文明确标注。已记录的关键口径如下：

1. **3.6.0 不存在 `haystack.components.tools.ToolInvoker`。** 实测 `from haystack.components.tools import ToolInvoker` 抛 `ModuleNotFoundError`（见 `demo_15_structured_tools.txt` 快照第 7 节）；工具类位于 `haystack.tools` 包：`Tool`、`@tool`、`Toolset`、`ComponentTool`、`PipelineTool`、`AgentTool`、`SearchableToolset`。工具调用内嵌在 Agent 循环里，而不是由独立组件显式触发。
2. **`Pipeline.add_component()` 不接受另一个 Pipeline。** 真实侧实测报 `AttributeError: 'Pipeline' object has no attribute '__haystack_input__'`；嵌套复用的官方机制只有 `SuperComponent`。
3. **`Pipeline.loads()` 默认走白名单。** 对 `__main__` 模块组件默认抛 `DeserializationError`，需要 `allowed_modules=['__main__']` 或 `unsafe=True`；未知 type 同样拒绝。
4. **`InMemoryDocumentStore` 默认 `shared=True`**，序列化会写入索引 UUID；`loads` 后新旧 store 共用同一内存索引。mini 侧 `to_dict` 不写 documents，`loads` 后是空 store，需重新灌数据，这条差异在第 8、29 章专门复盘。
5. **可选依赖未安装。** `trafilatura`、`markdown_it`、`pypdf`、`pandas`、`nltk`、`tiktoken` 相关组件以及真实 LLM / 嵌入供应商不在覆盖范围内；mini 与 demo 只使用纯依赖组件。未覆盖的真实特性（OpenTelemetry exporter、proxy tag、Async 真并发、breakpoint/snapshot、Marshaller 多格式等）见 `docs/source_map.md` 第 3 节与 `docs/mini_deltas.md` 末尾清单。

## 32 个 demo 与快照校验

工程共 **32 个离线 demo**：前置课 `prelude_01_first_rag.py`、`prelude_02_three_stores.py`，加上 `demo_01` 到 `demo_30`。每个 demo 的标准输出由 `demos/run_all.py` 归一化后与 `outputs\expected\<demo_stem>.txt` 快照逐字比对；归一化把本机绝对路径替换为 `<ROOT>` / `<WORK>` 标记、把 `file:///` URI 替换为 `<FILE_URI>`，保证任何机器、任何时刻快照字节一致。

本机实测基线：

| 检查 | 结果 |
|---|---|
| `demos\run_all.py --check` | 32 通过 / 0 失败 / 共 32 个案例 |
| `python -m unittest discover -s tests -t .` | Ran 200 tests，OK（含 14 条真实 haystack 差分用例） |
| `_work\parity_check.py` | 70 项：69 SAME / 1 DIFF（唯一 DIFF 为组件 type 前缀） |

`tests/` 共 10 个测试模块、200 条用例，覆盖数据基元序列化、组件契约、管线执行、SuperComponent、存储与前处理、检索栈、构建器/生成器/路由、工具与 Agent、评测/校验/追踪、mini↔真实差分；模块清单与用例数见 `docs/test_report.md`。

## 怎么读、怎么跑（命令表）

所有命令均在 `haystack_tutorial` 目录下执行，解释器用工程 `.venv`：

| 目的 | 命令 |
|---|---|
| 跑全部 32 个 demo 并比对快照 | `.\.venv\Scripts\python.exe demos\run_all.py --check` |
| 刷新全部快照（改动 demo 输出后用） | `.\.venv\Scripts\python.exe demos\run_all.py --update` |
| 只跑名字含指定关键字的 demo | `.\.venv\Scripts\python.exe demos\run_all.py --check demo_07` |
| 运行单元测试（200 条） | `.\.venv\Scripts\python.exe -m unittest discover -s tests -t .` |
| 跑 mini↔真实差分对照 | `.\.venv\Scripts\python.exe _work\parity_check.py` |
| 校验讲义 include 行号与长度 | `.\.venv\Scripts\python.exe word\check_includes.py word\content\<文件>` |
| 校验手稿结构（五段式、答：条数、篇章节数） | `.\.venv\Scripts\python.exe scripts\verify_manuscript.py` |
| 组装 Word 讲义 | `.\.venv\Scripts\python.exe word\build_word.py` |
| 打包源码 zip | `.\.venv\Scripts\python.exe scripts\make_zip.py` |

读源码的推荐顺序：先读 `mini_haystack` 对应模块的模块 docstring 与类签名，建立骨架心智模型；再按 `docs/source_map.md` 的对照表打开真实源码同一组成层，用正文中的 include 区间对照字段、默认值与异常文案；最后回到对应 demo 快照核对实测行为。遇到口径差先查 `docs/mini_deltas.md`，不要凭文档站描述作答。

## 交付清单

| 项 | 位置 | 说明 |
|---|---|---|
| 工程说明与大纲 | `README.md`、`OUTLINE.md` | 环境、基线口径、目录结构、31 章大纲 |
| docs 文档（8 份） | `docs\chapter_brief.md`、`chapter_guide.md`、`demo_guide.md`、`mini_api.md`、`mini_deltas.md`、`outline.md`、`source_map.md`、`test_report.md` | 章节简报、五段式体例、demo 导读、mini API、差异清单、源码映射、测试报告 |
| 评审记录（四片） | `debate\review_A_datatypes_components.md`、`review_B_pipeline_retrieval.md`、`review_C_generation_agent.md`、`review_D_eval_prod_capstone.md`，及 `debate\README.md` | 面试官-候选者循环评审，四片全部 PASS |
| 讲义源文件 | `word\content\*.md`、`word\build_word.py`、`word\check_includes.py` | 五段式 Markdown 源、Word 组装脚本、include 校验脚本 |
| Word 讲义 | `Haystack_工程化教程_基于真实haystack与mini_haystack源码.docx` | 由 `build_word.py` 生成 |
| 源码包 | `Haystack教程_源码.zip` | 由 `scripts\make_zip.py` 生成，排除 .venv / `__pycache__` / `_work` / docx / zip 自身 |
| 案例与测试 | `demos\`（32 个 + `_support.py` + `run_all.py`）、`outputs\expected\`（32 份快照）、`tests\`（10 模块 200 条） | 可复现的离线案例与回归测试 |
| 调试与差分脚本 | `_work\`（`parity_check.py`、`smoke_mini.py` 等） | 不入 zip，供核验与排错 |

# 第零篇 前置课

## 0.1 环境、基线与读源码姿势

### 本节目标

读完本节应能回答三件事：第一，本教程锁定的 Haystack 版本、commit 与运行环境是什么；第二，真实源码副本与 `mini_haystack` 两条轨道各自的边界；第三，面对一个不熟悉的 Haystack 概念，按什么顺序定位源码、快照与测试，而不是去翻版本口径可能过期的官方文档。本节不要求读完任何组件实现，只建立后续 31 章共用的环境心智模型。

### 环境与基线口径

| 项 | 值 |
|---|---|
| 工程根 | `D:\日常办公\harness-tutorial\haystack_tutorial` |
| Python 解释器 | `haystack_tutorial\.venv\Scripts\python.exe`（Python 3.13.16） |
| 真实包 | `haystack-ai==3.6.0`（本机 `haystack.__version__` 实测 `3.6.0`） |
| 真实源码只读副本 | `D:\日常办公\harness-tutorial\_refs\haystack`，commit `33e663dc342e65677b3c65bd385bdc94e2841733` |
| 教学内核 | `mini_haystack\`（22 个业务模块，零第三方依赖，离线可跑） |
| 测试 | `tests\` 10 个模块、200 条 unittest 用例 |
| 语料 | `demos\_support.py` 的 `COST_CORPUS` 6 篇成本工程虚构文档 |

运行任何 demo 前先确认解释器：`demos\run_all.py` 与 `_support.py` 内部都有 `_ensure_real_runtime()`——当前解释器导入不到 `haystack` 且 `.venv\Scripts\python.exe` 存在时，会用 `os.execv` 切到 `.venv` 解释器重跑自己；因此直接用系统 python 调 demo 也能工作，但讲义与命令一律显式写 `.venv` 解释器，避免环境歧义。

### 读源码姿势：三层定位法

后续每章按「mini 骨架 → 真实契约 → 快照行为」三层定位。第一层先读 `mini_haystack` 对应模块：模块 docstring 给出包结构对照，类签名与 `run` 返回字典给出端口契约，代码量小，适合先建立骨架。第二层按 `docs/source_map.md` 的对照表打开 `_refs\haystack` 真实源码，核对字段名、默认值、异常类型与文案；讲义中的 `{{include:real:...}}` 与 `{{include:mini_haystack/...}}` 指令就是按这个对照关系选取的行号区间。第三层回到 `outputs\expected\<demo>.txt` 快照，确认这段契约在本机离线输入下的真实输出形状。

遇到三条信息互相矛盾时，优先级是：本机快照与实测 > 3.6.0 tag 源码 > docs 与二手文章。文档站同时存在 2.27 与 3.x 两套口径，版本差异会改变 `connect` 语义、`Document` 字段和工具位置，不能跨版本套用。

### 常见坑

- **不要在 `.venv` 外判断依赖是否安装。** 系统 Python 可能没有 haystack；demo 的自动重跑只在 `.venv` 存在时生效，排查导入错误时先看实际解释器路径。
- **不要把 docs 3.x 页面的字段名当成 3.6.0 事实。** 工具入口、Agent 返回键、序列化行为在小版本间有调整，正文结论一律回到源码行号。
- **不要改 `_refs\haystack`。** 它是只读基线，include 校验与差分测试都以该副本为准；教学改动只落在 `mini_haystack\` 与 `demos\`。

### 小结

本教程的基线是 haystack-ai 3.6.0（commit 33e663d）+ 零依赖 mini_haystack 双轨；所有结论可回溯到源码行号或快照行。读源码先 mini 后真实再快照，冲突时以本机实测与源码为准。

## 0.2 第一个 RAG 管线：入库 → 检索 → 生成

### 本节目标

本节用前置课第一个 demo `prelude_01_first_rag.py` 跑通最小可用 RAG：语料入库 → 双路检索（BM25 + 向量）→ 结果融合 → Prompt 拼装 → 模拟生成 → 引用回答。读完应能指认每条连线的上游输出端口与下游输入端口，说清管线 `run` 的输入字典形状，以及最终 `answers[0]` 上挂了哪些被引用文档。本节不展开检索算法与生成器细节，它们分别在第 4、11、12、16、17、18 章深入。

### 管线骨架与组件清单

`build_mini()` 在 mini 侧拼出一条 7 组件管线：`MockTextEmbedder` 把查询文本编码成向量，`InMemoryEmbeddingRetriever` 与 `InMemoryBM25Retriever` 双路召回，`DocumentJoiner` 以 RRF 模式融合，`ChatPromptBuilder` 把文档列表与查询填进 Jinja 模板，`MockChatGenerator` 给出固定回复，`AnswerBuilder` 按 `[编号]` 正则提取引用。

**`demos/prelude_01_first_rag.py · 第 26–44 行`（mini 内核）**

```python
def build_mini():
    store, written = build_mini_store(dim=16)
    p = Pipeline()
    p.add_component("q_embed", MockTextEmbedder(dimension=16))
    p.add_component("emb_ret", InMemoryEmbeddingRetriever(document_store=store, top_k=3))
    p.add_component("bm25_ret", InMemoryBM25Retriever(document_store=store, top_k=3))
    p.add_component("joiner", DocumentJoiner(join_mode="reciprocal_rank_fusion", top_k=3))
    p.add_component("prompt", ChatPromptBuilder(template=[ChatMessage.from_user(
        "你是车型成本工程师。根据资料回答，引用要写 [编号]。\n{% for d in documents %}[{{ loop.index }}] {{ d.content }}\n{% endfor %}问题：{{ query }}")]))
    p.add_component("llm", MockChatGenerator(responses=[ANSWER]))
    p.add_component("answer", AnswerBuilder(reference_pattern=r"\[(\d+)\]"))
    p.connect("q_embed.embedding", "emb_ret.query_embedding")
    p.connect("emb_ret.documents", "joiner.documents")
    p.connect("bm25_ret.documents", "joiner.documents")
    p.connect("joiner.documents", "prompt.documents")
    p.connect("prompt.prompt", "llm.messages")
    p.connect("llm.replies", "answer.replies")
    p.connect("joiner.documents", "answer.documents")
    return p, store, written
```

组件与端口契约如下表；输入端口来自 `run` 签名，输出端口只来自 `@component.output_types`（第 5 章详解）。

| 组件名 | 类型 | 上游输入端口 | 输出端口 |
|---|---|---|---|
| `q_embed` | `MockTextEmbedder` | `text` | `embedding`、`meta` |
| `emb_ret` | `InMemoryEmbeddingRetriever` | `query_embedding`、`filters`、`top_k`、`scale_score` | `documents` |
| `bm25_ret` | `InMemoryBM25Retriever` | `query`、`filters`、`top_k`、`scale_score` | `documents` |
| `joiner` | `DocumentJoiner`（RRF） | `documents`（Variadic） | `documents` |
| `prompt` | `ChatPromptBuilder` | `documents`、`query`、`template` | `prompt` |
| `llm` | `MockChatGenerator` | `messages`、`tools` 等 | `replies` |
| `answer` | `AnswerBuilder` | `replies`、`documents`、`query`、`reference_pattern` | `answers` |

连线共 7 条：查询嵌入接向量检索；两路召回都进 joiner 的可变 `documents`；joiner 同时喂给 prompt 与 answer；prompt 接 llm；llm 接 answer。真实侧 `build_real()` 使用同一套拓扑与同一组组件名，只是导入自 `haystack.*`，用于并排对照断言。

### 快照关键输出

快照 `outputs\expected\prelude_01_first_rag.txt` 逐字记录了两侧并排结果。mini 侧关键行：

- 写入文档数: 6
- 组件数 / 连线数: (7, 7)
- mini 命中文档 id: ['doc::d_alum']
- mini 答案文本: 线束单价随铜价上行，通常按季度调价[1]。
- mini 引用编号 source_index: [1]

真实侧（haystack 3.6.0）并排结果：

- 真实侧写入文档数: 6
- real 命中文档 id: ['doc::d_alum']
- real 答案文本: 线束单价随铜价上行，通常按季度调价[1]。
- real 引用编号 source_index: [1]

小结段记录了管线对外端口与两条断言：

- 管道叶子输出端口: ['answer', 'q_embed']
- 断言：答案带了 1 篇被引用文档: True
- 断言：被引文档 referenced=True: True

注意叶子输出只有 `answer` 与 `q_embed`：中间组件的输出默认不进最终字典，只有叶子节点（未被下游消费的组件）和 `include_outputs_from` 指定的组件结果才返回（第 7 章讲调度规则）。`AnswerBuilder` 给被引文档的 `meta` 打上 `referenced=True` 与 1-based `source_index`，越界编号会被静默丢弃（第 18 章）。

### 数据流与 run 输入形状

`Pipeline.run` 接收的输入字典按「组件名 → 该组件输入端口字典」组织。本管线的调用为：

```python
p.run({
    "q_embed": {"text": QUERY},
    "bm25_ret": {"query": QUERY},
    "prompt": {"query": QUERY},
    "answer": {"query": QUERY},
})
```

未连线的输入要在 `run` 里直接提供；已连线输入由上游自动填充，重复提供会被判定为冲突。返回字典按叶子组件名分组，`out["answer"]["answers"][0]` 是 `GeneratedAnswer`，其 `.data` 为答案文本、`.documents` 为命中文档列表。

### 常见坑

- **把模板变量当成独立组件。** `query` 既是 prompt 模板变量，也是 answer 的查询入参；端口来自 `run` 签名与 `required_variables`，连线时不要漏接。
- **以为融合后文档顺序就是最终顺序。** Joiner RRF 重排后，文档才进入 prompt；第 12 章给出 RRF k=61 的精确算分公式。
- **真实侧不可用时不要报错。** `real_available()` 为假时 demo 只跑 mini 侧，快照中对应段落为「未安装 haystack-ai（仅跑 mini 侧）」。

### 小结

第一条 RAG 管线展示了 Haystack 的基本 Harness 模式：组件声明端口、管线显式连边、run 按拓扑调度、叶子输出聚合。7 组件 7 连线，两侧命中同一篇 `doc::d_alum`，答案带 1 篇被引用文档且 `referenced=True`。

## 0.3 三种存储与数据流：Document / document_store / 内存

### 本节目标

本节用 `prelude_02_three_stores.py` 澄清一个入门阶段最容易混淆的概念：Haystack 里并不存在一个独立的「向量库」对象，文档、元数据、向量都挂在同一个 `InMemoryDocumentStore` 内部。读完应能区分三种视角——`Document` 对象列表、`document_store.storage` 字典、检索器持有的 store 引用——说清持久化 `save_to_disk / load_from_disk` 之后数据如何往返，以及过滤器 DSL 的三种逻辑算子长什么样。

### 三种「仓」视角

demo 先由 `build_mini_store(dim=16)` 把 6 篇语料写入内存 store（带 16 维 mock 嵌入），随后分别从文档库、元数据、向量三个视角读取：

**`demos/prelude_02_three_stores.py · 第 21–46 行`（mini 内核）**

```python
    store, written = build_mini_store(dim=16)
    section("1. 文档库：storage 字典（id -> Document）")
    kv("count_documents", store.count_documents())
    d = store.storage["doc::d_harness"]
    kv("doc::d_harness content 前 24 字", d.content[:24])
    kv("doc::d_harness meta", d.meta)
    kv("embedding 维度 / 前 3 维", (len(d.embedding), [round(x, 4) for x in d.embedding[:3]]))

    section("2. 元数据：filter_documents 的过滤器 DSL")
    f1 = {"operator": "AND", "conditions": [
        {"field": "meta.cat", "operator": "==", "value": "线束"},
        {"field": "meta.year", "operator": ">=", "value": 2026},
    ]}
    kv("meta.cat==线束 AND meta.year>=2026", [x.meta["key"] for x in store.filter_documents(f1)])
    f2 = {"operator": "OR", "conditions": [
        {"field": "meta.dept", "operator": "==", "value": "成本"},
        {"field": "meta.year", "operator": "in", "value": [2025]},
    ]}
    kv("meta.dept==成本 OR meta.year in [2025]", [x.meta["key"] for x in store.filter_documents(f2)])
    f3 = {"operator": "NOT", "conditions": [{"field": "meta.cat", "operator": "==", "value": "BOM"}]}
    kv("NOT (meta.cat==BOM) 命中数", len(store.filter_documents(f3)))

    section("3. 向量：embedding 存在 Document.embedding 上（不是独立向量库）")
    top = store.embedding_retrieval(MockDocumentEmbedder(dimension=16).run([Document(content="铜价 线束")])["documents"][0].embedding, top_k=3)
    kv("按「铜价 线束」向量检索 top3", [(x.id, round(x.score, 4)) for x in top])
    kv("InMemoryDocumentStore 没有「向量库」对象，只有 storage 上的 embedding 字段", "d.embedding is not None")
```

三个视角对应同一对象的不同读法：

| 视角 | 存放位置 | 访问方式 | 说明 |
|---|---|---|---|
| 文档库 | `store.storage`：`id -> Document` 字典 | `store.storage["doc::d_harness"]` | 正文、meta、embedding 都在 `Document` 上 |
| 元数据 | `Document.meta` 字典 | `store.filter_documents(filters)` | 过滤器 DSL 作用于 `meta.x` 字段 |
| 向量 | `Document.embedding` 列表 | `store.embedding_retrieval(query_embedding, top_k=3)` | 没有独立向量库对象，向量是文档字段 |

持久化段演示 JSON 落盘与回灌：`save_to_disk(str(path))` 写单个 JSON 文件，`InMemoryDocumentStore.load_from_disk(str(path))` 重建 store；重载后 `count_documents`、id 集合与 BM25 结果都应与落盘前一致。

### 快照关键输出

快照 `outputs\expected\prelude_02_three_stores.txt` 逐字记录：

文档库视角：

- count_documents: 6
- doc::d_harness content 前 24 字: 线束选型：铜价每上涨 10%，低压线束单价大约上
- doc::d_harness meta: {'key': 'd_harness', 'cat': '线束', 'dept': '采购', 'year': 2026}
- embedding 维度 / 前 3 维: (16, [-0.3064, -0.1187, 0.3113])

过滤器 DSL 视角：

- meta.cat==线束 AND meta.year>=2026: ['d_harness']
- meta.dept==成本 OR meta.year in [2025]: ['d_alum', 'd_bom', 'd_pred', 'd_logi']
- NOT (meta.cat==BOM) 命中数: 5

向量视角：

- 按「铜价 线束」向量检索 top3: [('doc::d_quote', 0.4672), ('doc::d_bom', 0.116), ('doc::d_logi', 0.0993)]

持久化视角：

- 落盘文件大小 > 0: True
- 重新加载后 count_documents: 6
- 重新加载后 id 集合一致: True
- 重新加载后 bm25 检索「铜价」top1: ['doc::d_harness']

小结断言：

- 写入文档数（三仓共用一个对象）: 6
- 语料原始 docs 数: 6
- 断言：三种视角（doc / meta / embedding）读的是同一个 storage: True

### 所有权与数据流

检索器持有 store 引用，而不是复制文档：`InMemoryBM25Retriever(document_store=store)` 与 `InMemoryEmbeddingRetriever(document_store=store)` 内部保存同一个 store 对象，store 中写入、删除、更新后，检索器立即读到最新状态。过滤器 DSL 的字段写 `meta.cat`、`meta.year` 这种点路径，算子含 `== != > >= < <= in not in`，逻辑层用 `AND / OR / NOT` 包 `conditions` 列表；非法算子抛 `FilterError`（第 3 章展开 DSL 与 `DuplicatePolicy` 四种策略）。

### 常见坑

- **把 embedding 当成独立向量库。** InMemory 实现里向量就是 `Document.embedding`；真实侧接入其他文档库时，向量存储与检索语义由具体 store 负责，接口契约不变。
- **以为 `load_from_disk` 会保留管线序列化里的索引。** 本章是直接 store 往返；第 8 章会看到 `Pipeline.to_dict` 默认不写 documents，且真实 store `shared=True` 会把索引 UUID 写进序列化，两条路径的重载行为不同。
- **过滤器字段名写错不报错。** 字段路径与 meta 键不一致时通常是命中文档为空，而不是抛错，自测时要对照快照 id 列表核对。

### 小结

文档、元数据、向量是同一个 `InMemoryDocumentStore` 的三个视角；检索器共享 store 引用；JSON 落盘重载后 6 篇文档与 BM25 首条结果保持一致。

## 0.4 32 个 demo 的读法与快照校验

### 本节目标

本节说明全书 32 个案例如何组织、如何运行、如何用快照做回归校验，以及除 demo 之外还有哪些测试基线。读完应能独立跑通 `--check` / `--update` / `--only` 三种模式，读懂 `PASS / DIFF / MISS / FAIL` 四类结果，知道 200 条 unittest 与 70 项差分对照分别覆盖什么。

### run_all.py 三种模式

`demos\run_all.py` 的参数定义在 `main()`：`--check` 开关、`--update` 开关、位置参数 `only`（`nargs="*"`，按子串过滤文件名）。文件清单由 `demo_files()` 生成：先排序 `prelude_*.py`，再排序 `demo_*.py`，排除下划线开头文件。

| 模式 | 命令形态 | 行为 | 退出码 |
|---|---|---|---|
| 只运行不比对 | `python demos\run_all.py` | 逐个跑 demo，打印 `OK <name> (<n> lines)` | 有失败返回 1，否则 0 |
| 快照比对 | `python demos\run_all.py --check` | 跑 demo 后读 `outputs\expected\<stem>.txt`，逐字比较；无快照记 `MISS`，不一致记 `DIFF` 并打印首个差异行 | 任何不一致返回 1 |
| 刷新快照 | `python demos\run_all.py --update` | 把当前输出写回快照，记 `WROTE <name> (<n> lines)` | 写文件后返回 0 |
| 子集运行 | `python demos\run_all.py --check demo_07` | `only` 列表中任一关键字出现在文件名即保留 | 同 `--check` |

`run_one()` 以子进程方式运行 demo，环境变量固定 `PYTHONIOENCODING=utf-8`、`PYTHONDONTWRITEBYTECODE=1`，超时 300 秒；返回码非 0 时把 stderr 拼进输出。比对前先过 `_support.normalize()`：CRLF 归一为 LF、绝对路径替换为 `<ROOT>` / `<WORK>`、`file:///` URI 替换为 `<FILE_URI>`，末尾补一个换行，保证快照与机器、时刻无关。

### 32 个快照清单

快照位于 `outputs\expected\`，与 demo 一一对应：

| 快照 stem | 对应章节 | 内容要点 |
|---|---|---|
| `prelude_01_first_rag` | 0.2 | 最小 RAG：7 组件 7 连线，双路检索 + RRF + 引用回答 |
| `prelude_02_three_stores` | 0.3 | 文档 / 元数据 / 向量三视角，JSON 持久化往返 |
| `demo_01_converters_document` | 1、2 | Document id 哈希、to_dict 形状、TextFileToDocument |
| `demo_02_clean_split` | 2 | Cleaner 折叠空白，Splitter word/passage/function 与 source_id |
| `demo_03_document_store` | 3 | write/filter/count/delete，DuplicatePolicy 四种，过滤器 DSL |
| `demo_04_embedder_write` | 4 | 16 维确定性 mock 嵌入，DocumentWriter 返回 documents_written |
| `demo_05_index_update` | 4 | OVERWRITE/SKIP/FAIL/NONE 更新与删除后检索消失 |
| `demo_06_retriever_interface` | 11 | BM25 接口、top_k、scale_score、filters、REPLACE 覆盖 |
| `demo_07_hybrid_retrieval` | 12 | BM25+Dense，Joiner 三模式，RRF 结果与分数 |
| `demo_08_ranker_threshold` | 13 | LostInTheMiddle 首尾置高、top_k、word_count_threshold |
| `demo_09_query_rewrite` | 14 | 规则改写、多查询召回与去重 |
| `demo_10_routing_branch` | 10 | MetadataRouter 分桶 + unmatched，ConditionalRouter 条件与 NoRouteSelectedException |
| `demo_11_prompt_builder` | 16 | Jinja 渲染、required_variables 三种写法、缺变量 ValueError |
| `demo_12_generator_chat` | 17 | responses/response_fn、streaming_callback、tool_calls 回复与 meta |
| `demo_13_context_budget` | 7、15 | 字符/词数预算选文账本与截断 |
| `demo_14_citations_answer` | 18 | 引用提取、区间展开、越界编号静默丢弃 |
| `demo_15_structured_tools` | 19、23 | @tool schema、invoke 错误路径、Toolset、JsonSchemaValidator、ToolInvoker 口径 |
| `demo_16_pipeline_graph` | 6、7 | 图构建、类型不兼容 PipelineConnectError、叶子输出、include_outputs_from |
| `demo_17_loop_condition` | 6 | 反馈环 connect 成功、run 报错 |
| `demo_18_multi_turn_chat` | 1、21 | 多轮 ChatMessage 历史与 to_dict 往返 |
| `demo_19_agent_tools` | 20 | Agent 消息序列、未知工具、工具失败两策略、超步数口径差 |
| `demo_20_nested_multi_index` | 9 | SuperComponent 映射与错误路径、多桶路由、add_component(Pipeline) 拒绝 |
| `demo_21_custom_component` | 5 | 端口来源、动态 Sockets、未声明输出 warning、缺 run ComponentError |
| `demo_22_pipeline_yaml` | 8 | YAML 顶层键、mini 往返、loads 后 store 差异、四类序列化错误 |
| `demo_23_observability_debug` | 26 | LoggingTracer span 顺序、异常 span、真实 enable/disable_tracing |
| `demo_24_retrieval_eval` | 22、30 | MRR、Recall 单/多命中、top_k 截断、评测入管线 |
| `demo_25_generation_e2e_eval` | 23、30 | AEM、KeywordCoverage、FaithfulnessEvaluator 分数与空语句 0 分 |
| `demo_26_permission_security` | 24 | 注入文档、REPLACE 越权、MERGE 保护、InstructionGuard、Secret 脱敏 |
| `demo_27_production_deploy` | 25 | env 覆盖、warm_up/close、并发一致性、fallback 降级、health() |
| `demo_28_capstone_contract_qa` | 27 | 综合案例：切分 → 混合检索 → 引用回答 → 闭环评测 |
| `demo_29_failure_review` | 28、31 | 四类故障复盘：越权、模板热替换、序列化丢数据、引用越界 |
| `demo_30_compare_harnesses` | 29、31 | LlamaIndex/LangGraph/Haystack 概念映射与 7 维选型矩阵 |

### 测试与差分实测结果

除 demo 快照外，工程有两条回归基线，命令均在 `haystack_tutorial` 下执行：

| 检查 | 命令 | 本机实测结果 |
|---|---|---|
| 快照回归 | `.\.venv\Scripts\python.exe demos\run_all.py --check` | 总结：32 通过 / 0 失败 / 共 32 个案例 |
| 单元测试 | `.\.venv\Scripts\python.exe -m unittest discover -s tests -t .` | Ran 200 tests in 0.255s，OK |
| mini↔真实差分 | `.\.venv\Scripts\python.exe _work\parity_check.py` | 70 项：69 SAME / 1 DIFF；唯一 DIFF 为 `Pipeline.to_dict` 组件 type 前缀（`haystack.*` vs `mini_haystack.*`） |

`tests/` 10 个模块覆盖：数据基元序列化（30）、组件契约（15）、管线执行（21）、SuperComponent（10）、存储与前处理（19）、检索栈（22）、构建器/生成器/路由（28）、工具与 Agent（17）、评测/校验/追踪（24）、真实差分（14），用例数与覆盖点见 `docs/test_report.md`。差分脚本两侧同输入比较 Document、转换、清洗、切分、嵌入、检索、融合、重排、Prompt、生成、回答、路由、评测、校验、Tool、Pipeline 形状与 Agent 角色序列；唯一 DIFF 是模块前缀，属有意保留。

### 常见坑

- **`--update` 会静默改写基线。** 只有确认 demo 行为本应变化时才用 `--update`；日常回归一律 `--check`，出现 `DIFF` 先看首个差异行再决定改代码还是改快照。
- **`--only` 是子串匹配。** 传 `demo_1` 会同时命中 `demo_01`、`demo_10`、`demo_11` 等；想精确定位用更长的关键字。
- **快照 DIFF 不一定是代码错。** 路径归一化、尾随换行、嵌入随机种子都可能造成差异；先按 `_support.normalize()` 的口径核对，再改逻辑。
- **差分 DIFF 只有那一条前缀。** 若 parity_check 出现新的 DIFF，先对照 `docs/mini_deltas.md` 确认是已知口径差还是回归缺陷。

### 小结

32 个 demo 由 `run_all.py` 统一调度，`--check` 做逐字快照回归、`--update` 刷新基线、`--only` 跑子集；200 条 unittest 锁契约与失败路径，70 项差分对照锁 mini 与真实 3.6.0 的同构程度。当前基线：32/32 通过、200 tests OK、69 SAME / 1 DIFF。

# 第一篇 数据与组件骨架

> 本篇是整套 Haystack 教程的地基：管线再复杂，进出每个组件的数据流都收敛到两类数据基元——检索侧的 `Document` 与对话侧的 `ChatMessage`。本篇先讲清这两个对象的字段契约、ID 哈希口径、字典往返形状与失败路径，再进入入库前的转换 / 清洗 / 切分、内存文档库与过滤器 DSL、嵌入器与写入管线，最后落到组件契约 `@component`。读完本篇，你应当能在面试中回答“Haystack 的文档 ID 是怎么生成的、改了 meta 为什么 ID 会变、自定义组件的输入输出端口是从哪里推断出来的”这类机制级问题。基线口径：haystack-ai 3.6.0（commit 33e663d），配套 `mini_haystack` 教学件逐模块对照。

## 第 1 章 Document 与 ChatMessage 数据基元

### 一、本章目标与前置

本章目标是讲清 Haystack 两条数据流上最底层的两个数据对象：检索侧的 `Document` 与对话侧的 `ChatMessage`。学完本章后，你应当能做到：说清 `Document.id` 的哈希生成口径与参与哈希的字段；区分 `to_dict(flatten=True/False)` 两种字典形状以及 meta 字段与文档字段同名时的处理；说出 `ChatMessage` 的四个合法角色、`from_user/from_assistant/from_system/from_tool` 四个构造入口以及 `to_dict` 的固定键形状；定位两类反序列化失败路径（缺 `role` 抛 `KeyError`、未知角色抛 `ValueError`）。

前置知识：Python dataclass 的字段与 `field(default_factory=...)`、`hashlib.sha256` 的摘要口径、枚举（`Enum`）与值（`.value`）的区别。本章不要求你先理解管线：`Document` 与 `ChatMessage` 是纯数据对象，可以脱离组件单独构造和断言。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| Document | 检索链路的最小数据单元，字段含 id / content / blob / meta / score / embedding / sparse_embedding / multivector_embedding | `haystack.dataclasses.document` |
| ChatMessage | 多轮对话中的一条消息，角色由 `ChatRole` 约束，内容以块序列（文本块 / tool_call 块 / tool_call_result 块）存储 | `haystack.dataclasses.chat_message` |
| ChatRole | 消息角色枚举，3.6.0 合法值为 `user` / `system` / `assistant` / `tool` | `haystack.dataclasses.chat_message` |
| 哈希 ID | 未显式传 `id` 时，由 content、blob、meta、embedding、稀疏向量等字段拼接后做 sha256 得到的 64 位十六进制串 | `Document._create_id` |
| flatten | `to_dict(flatten=True)` 把 meta 键平铺到字典顶层；与文档字段同名的 meta 键保留在嵌套 `meta` 字典里，避免字段碰撞 | `Document.to_dict` |
| tool_call_result | `from_tool` 构造的工具结果消息内容块，文本接口 `text` 为 `None`，结果落在 `tool_call_result.result` | `ChatMessage` |

### 三、真实源码逐段讲解

先看真实 3.6.0 的 `Document` 字段定义与 `__post_init__`。字段全部带缺省值，`id` 缺省为空串；`__post_init__` 先校验 `content` 必须是字符串或 `None`，再校验多向量维度一致，最后在未显式传 id 时调用 `_create_id()` 生成哈希 ID。注意第 78 行 `self.id = self.id or self._create_id()`：只要构造时传了非空 id，就不会走哈希口径，这也是“用同内容重新构造、meta 不同时 id 不同”的根源。

**`haystack/dataclasses/document.py · 第 50–78 行`（真实源码）**

```python
    id: str = field(default="")
    content: str | None = field(default=None)
    blob: ByteStream | None = field(default=None)
    meta: dict[str, Any] = field(default_factory=dict)
    score: float | None = field(default=None)
    embedding: list[float] | None = field(default=None)
    sparse_embedding: SparseEmbedding | None = field(default=None)
    multivector_embedding: list[list[float]] | None = field(default=None)

    def __post_init__(self) -> None:
        """
        Validates content and multivector dimensions, converts legacy embeddings and generates the ID.

        :raises ValueError: If content is not a string or multivector vectors have different lengths.
        """
        if self.content is not None and not isinstance(self.content, str):
            raise ValueError("The `content` field must be a string or None.")

        if self.multivector_embedding:
            dimension = len(self.multivector_embedding[0])
            if any(len(vector) != dimension for vector in self.multivector_embedding):
                raise ValueError("All vectors in `multivector_embedding` must have the same length.")

        # Embeddings were stored as NumPy arrays in 1.x, so we convert them to the new type
        if isinstance(self.embedding, ndarray):
            self.embedding = self.embedding.tolist()

        # Generate an id only if not explicitly set
        self.id = self.id or self._create_id()
```

ID 的生成口径是面试高频点。`_create_id` 把 content、blob 数据与 MIME 类型、排序后的 meta JSON、embedding、稀疏向量依次拼成字符串；meta 用 `sort_keys=True` 序列化，因此 meta 键的书写顺序不影响 ID，只有键值集合影响。最后 `hashlib.sha256(...).hexdigest()` 产出 64 位十六进制摘要。这意味着：改 content、改 meta、换 embedding，ID 都会变；只读不改则 ID 稳定可复现。

**`haystack/dataclasses/document.py · 第 132–147 行`（真实源码）**

```python
    def _create_id(self) -> str:
        """
        Creates a hash of the given content that acts as the document's ID.
        """
        text = self.content or None
        dataframe = None  # this allows the ID creation to remain unchanged even if the dataframe field has been removed
        blob = self.blob.data if self.blob is not None else None
        mime_type = self.blob.mime_type if self.blob is not None else None
        # Sort keys so meta order doesn't affect the ID. Keep "{}" for empty meta so existing IDs stay stable.
        meta = json.dumps(self.meta, sort_keys=True, default=str) if self.meta else "{}"
        embedding = self.embedding if self.embedding is not None else None
        sparse_embedding = self.sparse_embedding.to_dict() if self.sparse_embedding is not None else ""
        data = f"{text}{dataframe}{blob!r}{mime_type}{meta}{embedding}{sparse_embedding}"
        if self.multivector_embedding is not None:
            data += str(self.multivector_embedding)
        return hashlib.sha256(data.encode("utf-8")).hexdigest()
```

字典形状上，`flatten=True` 是向后兼容 1.x 的默认行为：遍历 meta 时，若 meta 键命中文档字段名集合（如 `score`、`embedding`），该键值放进 `colliding_meta` 保留在嵌套 `meta` 里；其余 meta 键平铺到顶层。`flatten=False` 则原样保留嵌套 `meta` 字典。快照 demo_01 实测：meta 里与字段同名的 `score` 键在 flatten=True 时仍留在嵌套 `meta` 中。

**`haystack/dataclasses/document.py · 第 167–182 行`（真实源码）**

```python
        if not flatten:
            return data

        field_names = self._field_names()
        flattened_meta: dict[str, Any] = {}
        colliding_meta: dict[str, Any] = {}
        for key, value in data.pop("meta").items():
            if key in field_names:
                colliding_meta[key] = value  # would clash with a document field: keep it nested
            else:
                flattened_meta[key] = value

        data = {**flattened_meta, **data}
        if colliding_meta:
            data["meta"] = colliding_meta
        return data
```

`mini_haystack` 手写了同字段、同 ID 算法的轻量 `Document`。下面是 mini 侧的构造与 ID 生成段：`content` 类型校验、多向量维度校验与真实侧一致；`_create_id` 参与哈希的字段与拼接顺序逐字符对齐真实 3.6.0，因此 demo_01 实测两侧 id 逐字符一致。

**`mini_haystack/datatypes.py · 第 58–68 行`（mini 内核）**

```python
    def _create_id(self) -> str:
        text = self.content or None
        blob = getattr(self.blob, "data", None) if self.blob is not None else None
        mime_type = getattr(self.blob, "mime_type", None) if self.blob is not None else None
        meta = json.dumps(self.meta, sort_keys=True, default=str) if self.meta else "{}"
        embedding = self.embedding if self.embedding is not None else None
        sparse_embedding = self.sparse_embedding.to_dict() if self.sparse_embedding is not None else ""
        data = f"{text}{None}{blob!r}{mime_type}{meta}{embedding}{sparse_embedding}"
        if self.multivector_embedding is not None:
            data += str(self.multivector_embedding)
        return hashlib.sha256(data.encode("utf-8")).hexdigest()
```

对话侧的 `ChatMessage` 在 3.6.0 里是 dataclass，`_role` / `_content` / `_name` / `_meta` 四个私有字段对外通过属性暴露。四个角色里，`from_assistant` 可以同时携带文本与 `tool_calls`；`from_tool` 必须传入 `tool_result` 与 `origin`（即触发该结果的工具调用），并可标记 `error=True`。`to_dict` 输出固定四键：`role`（枚举值字符串）、`meta`、`name`、`content`（内容块列表）。下面是 mini 侧的序列化实现，块类型分别映射为 `text` / `tool_call` / `tool_call_result`。

**`mini_haystack/datatypes.py · 第 294–313 行`（mini 内核）**

```python
    def to_dict(self) -> dict[str, Any]:
        """与真实 haystack 3.6.0 ChatMessage.to_dict 同形：{role, meta, name, content[]}。
        内容块序列化：文本 → {"text": ...}；工具调用 → {"tool_call": {...}}；工具结果 → {"tool_call_result": {...}}。
        """
        content: list[dict[str, Any]] = []
        for c in self._content:
            if isinstance(c, TextContent):
                content.append({"text": c.text})
            elif isinstance(c, ToolCall):
                content.append({"tool_call": c.to_dict()})
            elif isinstance(c, ToolCallResult):
                content.append({"tool_call_result": c.to_dict()})
            else:  # pragma: no cover - 仅用于兜底
                content.append({"text": str(c)})
        return {
            "role": self._role.value,
            "meta": dict(self._meta),
            "name": self._name,
            "content": content,
        }
```

真实侧 `to_dict` 的形状与 mini 同构：`role` 取 `self._role.value`，`content` 逐项走 `_serialize_content_part`。反序列化失败路径有两条：字典缺 `role` 键时访问 `data["role"]` 抛 `KeyError`；`role` 不是四个合法值之一时构造 `ChatRole` 抛 `ValueError: Unknown chat role ...`。两类基元的字段与往返形状对照如下，便于在面试中快速区分：

| 对照点 | Document | ChatMessage |
|---|---|---|
| 主要用途 | 检索链路的文档 / 切块单元 | 多轮对话中的一条消息 |
| 内容形态 | 单个 `content` 字符串 + embedding / score 等检索字段 | 块序列：文本块、tool_call 块、tool_call_result 块 |
| 标识口径 | 未传 id 时全字段 sha256 哈希 | 无独立哈希标识，身份由角色与内容块序列决定 |
| 字典往返 | `to_dict(flatten=True/False)` 两形状，meta 碰撞键留嵌套 | `to_dict` 固定四键 role/meta/name/content |
| 构造入口 | 直接构造，id 可显式指定 | `from_user` / `from_system` / `from_assistant` / `from_tool` |

设计取舍上，消息内容不用单个字符串而用块序列，是为了在一条 assistant 消息里同时承载文本、工具调用、推理内容等多种形态；`meta` 与 `name` 可为空，`name` 仅部分模型支持。

### 四、动手验证

**案例 1：`demo_01_converters_document.py`**——`Document` 的 ID 哈希、字段与字典形状。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_01
```

从快照 `outputs/expected/demo_01_converters_document.txt` 逐字摘录关键输出：

- doc0 id: `fb0fe2d8f07165f5351f4685742fc66daf4955e9377a8d938b752f236f209f46`
- 字段: `['id', 'content', 'blob', 'meta', 'score', 'embedding', 'sparse_embedding', 'multivector_embedding']`
- `to_dict(flatten=True)` 的键: `['batch', 'blob', 'cat', 'content', 'embedding', 'file_path', 'id', 'multivector_embedding', 'score', 'sparse_embedding']`
- meta 里与字段同名（score）的键在 flatten=True 时留在嵌套 meta 里: `{'score': 999}`
- `to_dict → from_dict` 往返相等: `True`；`replace` 改 content 后 id 保持不变（dataclasses.replace 语义）: `True`；用同内容重新构造 id 不同（meta 不同 / id 由全部字段哈希）: `True`

**案例 2：`demo_18_multi_turn_chat.py`**——四角色协议与反序列化失败路径。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_18
```

快照关键输出：

- 四条消息的 role: `['user', 'assistant', 'system', 'tool']`
- tool 消息：text 为 `None`（结果在 tool_call_result.result）: `(None, "{'total': 241.0}", 'estimate_bom')`
- `to_dict` 形状（真实 3.6.0 同形：role/meta/name/content）: `['content', 'meta', 'name', 'role']`；`to_dict → from_dict` 往返相等: `True`
- 错误路径：非法 role 抛 `ValueError: Unknown chat role 'robot' ...`；`from_dict` 未知 role 字符串抛 `ValueError: Unknown chat role 'nope' ...`；缺 `role` 字段抛 `KeyError: 'role'`

**改一改练习**：

1. 构造一个 `Document(content="铜价联动")`，记下其 id；再构造 `Document(content="铜价联动", meta={"dept": "采购"})`，观察 id 是否变化，结合 `_create_id` 的拼接字段解释原因。
2. 用 `ChatMessage.from_tool("{'total': 241.0}", origin=ToolCall(...))` 构造工具结果消息，调用 `to_dict()` 后再 `from_dict()` 往返，断言 `role == "tool"` 且 `tool_call_result.result` 保留原值。

### 五、自测题与答案

1. `Document` 构造时不传 `id`，ID 由哪些字段参与哈希？meta 键的书写顺序会影响 ID 吗？
答：参与哈希的字段是 content、blob（数据与 MIME 类型）、meta（JSON 排序后序列化）、embedding、sparse_embedding，以及存在时的 multivector_embedding；meta 用 `sort_keys=True` 序列化，键书写顺序不影响 ID，只有键值集合影响。

2. `to_dict(flatten=True)` 时，meta 中一个与文档字段同名的键（如 `score`）会怎样处理？
答：该键值不会平铺到顶层，而是保留在嵌套的 `meta` 字典里（`colliding_meta`），避免与文档字段碰撞；其余 meta 键平铺到顶层。

3. `ChatMessage` 的四个合法角色是什么？`from_tool` 构造的消息，其 `text` 属性是什么？
答：合法角色为 `user` / `system` / `assistant` / `tool`；`from_tool` 消息的 `text` 为 `None`，结果落在 `tool_call_result.result`。

4. `ChatMessage.from_dict` 在什么情况下抛 `KeyError`？什么情况下抛 `ValueError`？
答：字典缺 `role` 键时抛 `KeyError: 'role'`；`role` 字符串不是四个合法角色之一时抛 `ValueError: Unknown chat role ...`。

5. 为什么 `dataclasses.replace(doc, content="新内容")` 得到的新文档 ID 保持不变，而重新 `Document(content="新内容")` 得到的 ID 是新的？
答：`replace` 保留了原对象的 `id` 字段，未显式走 `_create_id`；而重新构造时未传 id，新 content 参与 sha256 哈希，生成新的哈希 ID。

## 第 2 章 文档入库前处理：转换 / 清洗 / 切分

### 一、本章目标与前置

本章覆盖索引链路的前三步：把外部文件转成 `Document`（converter）、清洗文本（cleaner）、把长文档切成小块（splitter）。学完本章后，你应当能：说明 `TextFileToDocument` 的编码口径与 `store_full_path` 对 meta 的影响；列出 `DocumentCleaner` 主要开关及其缺省值；讲清 `DocumentSplitter` 的切分单位、overlap 机制、子文档 `meta` 中 `source_id` / `split_id` / `split_idx_start` 的含义，以及子文档 id 为什么是内容哈希而不是父文档 id；定位切分相关的失败路径。

前置知识：第 1 章的 `Document` 字段与 ID 口径；Python 路径处理（`os.path.basename`）；空白折叠与正则替换的基本概念。本章案例对应 demo_01 的 converter 段与 demo_02 全量。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| Converter | 把文件路径 / ByteStream 转成 `Document` 列表的组件，`TextFileToDocument` 以 `utf-8-sig` 读文件（自动吞 BOM） | `haystack.components.converters.txt` |
| DocumentCleaner | 文本清洗组件：折叠多余空白、去空行、去子串 / 正则、Unicode 归一化、按最小长度丢弃短文档 | `haystack.components.preprocessors.document_cleaner` |
| DocumentSplitter | 切分组件：按 word / passage / sentence / token / line / page / period / function 等单位切块，支持 overlap | `haystack.components.preprocessors.document_splitter` |
| source_id | 子文档 meta 中记录父文档 id 的字段，用于回溯切块来源；`split_id` / `split_idx_start` 记录切块序号与起始位置 | `DocumentSplitter.run` 输出 meta |
| split_overlap | 相邻块之间重复携带的单元数；overlap 信息写入子文档 meta 的 `_split_overlap`，记录相邻块 id 与区间 | `DocumentSplitter` |
| splitting_function | `split_by="function"` 时注入的自定义切分函数，收到的是 `doc.content`（str），不是 Document 对象 | `DocumentSplitter` |

### 三、真实源码逐段讲解

先看真实 3.6.0 的 `TextFileToDocument`。构造参数 `encoding` 缺省 `utf-8-sig`，`store_full_path` 缺省 `False`——只把文件名（basename）写进 meta 的 `file_path`，为 `True` 才存完整路径。`run` 接收 `sources`（路径或 ByteStream 列表）与可选 `meta`（单个 dict 或与 sources 等长的 dict 列表），输出固定键 `documents`。

**`haystack/components/converters/txt.py · 第 40–58 行`（真实源码）**

```python
    def __init__(self, encoding: str = "utf-8-sig", store_full_path: bool = False) -> None:
        """
        Creates a TextFileToDocument component.

        :param encoding:
            The encoding of the text files to convert.
            If the encoding is specified in the metadata of a source ByteStream,
            it overrides this value.
        :param store_full_path:
            If True, the full path of the file is stored in the metadata of the document.
            If False, only the file name is stored.
        """
        self.encoding = encoding
        self.store_full_path = store_full_path

    @component.output_types(documents=list[Document])
    def run(
        self, sources: list[str | Path | ByteStream], meta: dict[str, Any] | list[dict[str, Any]] | None = None
    ) -> dict[str, list[Document]]:
```

清洗器的开关集中在构造参数：`remove_empty_lines` / `remove_extra_whitespaces` 缺省 `True`，`strip_whitespaces` 缺省 `False`（只去首尾空白，保留内部空白以兼容 Markdown 排版），`keep_id` 缺省 `False`（清洗后 id 重新按内容算），`min_content_length` 缺省 `0`。真实侧还支持去重复子串（页眉页脚，依赖换页符 `\f`）、Unicode 归一化、ASCII 过滤等；mini 按教学范围裁剪了部分可选项。

切分器的 `run` 是前置校验 + 逐文档切分的骨架：输入必须是 `list[Document]`，否则抛 `TypeError`；`content` 为 `None` 抛 `ValueError`；空内容文档在 `skip_empty_documents=True`（缺省）时跳过并告警。每个子文档继承父文档 meta，并补上 `source_id`（父文档 id）、`page_number`、`split_id`、`split_idx_start` 等溯源字段。

**`haystack/components/preprocessors/document_splitter.py · 第 196–213 行`（真实源码）**

```python
    def run(self, documents: list[Document]) -> dict[str, list[Document]]:
        """
        Split documents into smaller parts.

        Splits documents by the unit expressed in `split_by`, with a length of `split_length`
        and an overlap of `split_overlap`.

        :param documents: The documents to split.
        :returns: A dictionary with the following key:
            - `documents`: List of documents with the split texts. Each document includes:
                - A metadata field `source_id` to track the original document.
                - A metadata field `page_number` with the page the chunk starts on, counting form feed
                  ("\f") characters in the original document.
                - All other metadata copied from the original document.

        :raises TypeError: if the input is not a list of Documents.
        :raises ValueError: if the content of a document is None.
        """
```

mini 侧的 converter 与真实侧同构：`sources` 支持路径列表，`file_path` 在 `store_full_path=False` 时只写 basename，传入的 `meta` 与文件 meta 合并。

**`mini_haystack/converters.py · 第 24–43 行`（mini 内核）**

```python
@component
class TextFileToDocument:
    """把文本文件转成 Document。"""

    def __init__(self, encoding: str = "utf-8-sig", store_full_path: bool = False) -> None:
        self.encoding = encoding
        self.store_full_path = store_full_path

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.converters.TextFileToDocument",
            "init_parameters": {"encoding": self.encoding, "store_full_path": self.store_full_path},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TextFileToDocument":
        return cls(**data.get("init_parameters", {}))

    @component.output_types(documents=list[Document])
    def run(self, sources: list[Union[str, Path]], meta: dict[str, Any] | list[dict[str, Any]] | None = None) -> dict[str, Any]:
```

mini 切分器的构造校验集中在 `_init_checks`：`split_by` 必须在合法集合内；`sentence` / `token` 依赖可选依赖（NLTK / tiktoken），mini 直接抛 `ValueError`；`split_overlap >= split_length` 抛 `ValueError("split_overlap must be less than split_length.")`；`split_threshold` 同样要求小于 `split_length`。`run` 的输入校验与真实侧对齐：非 list 抛 `ValueError`，`content is None` 抛 `ValueError`。

**`mini_haystack/preprocessors.py · 第 213–223 行`（mini 内核）**

```python
    def run(self, documents: list[Document]) -> dict[str, Any]:
        if not isinstance(documents, list):
            raise ValueError("DocumentSplitter expects a list of Document objects.")
        split_docs: list[Document] = []
        for doc in documents:
            if doc.content is None:
                raise ValueError(f"Document {doc.id} has no content to split.")
            if doc.content == "" and self.skip_empty_documents:
                continue
            split_docs.extend(self._split_document(doc))
        return {"documents": split_docs}
```

清洗与切分的主要开关及其缺省值对照如下（真实 3.6.0 口径，mini 裁剪了可选依赖相关项）：

| 组件 | 开关 | 缺省值 | 作用 |
|---|---|---|---|
| DocumentCleaner | `remove_extra_whitespaces` | `True` | 连续空白折叠为单个空格 |
| DocumentCleaner | `remove_empty_lines` | `True` | 删除空行 |
| DocumentCleaner | `strip_whitespaces` | `False` | 只去首尾空白，保留内部空白以兼容 Markdown |
| DocumentCleaner | `keep_id` | `False` | 清洗后 id 是否保留原值；False 时按新内容重算哈希 |
| DocumentCleaner | `min_content_length` | `0` | 短于该长度的文档直接丢弃 |
| DocumentSplitter | `split_by` | `"word"` | 切块单位：word / passage / sentence / token / line / page / period / function |
| DocumentSplitter | `split_overlap` | `0` | 相邻块重复携带的单元数，信息写入 `_split_overlap` |
| DocumentSplitter | `skip_empty_documents` | `True` | 空内容文档跳过并告警 |

设计取舍上，子文档 id 用内容哈希而不是父 id：这样同一篇文档被切分两次得到的小块可稳定去重；`source_id` 负责溯源，而不是把父 id 当子文档 id。overlap 的代价是相邻块重复携带一部分文本，召回时可能重复命中，融合阶段需要按 id 去重；收益是跨切块边界的句子不会被切断。

### 四、动手验证

**案例 1：`demo_01_converters_document.py`**——转换器 meta 口径。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_01
```

快照关键输出：默认 `store_full_path=False` 时 doc0 meta 为 `{'file_path': '线束报价.txt', 'batch': '2026Q4', 'cat': '线束'}`，只记文件名；`store_full_path=True` 时 `meta['file_path']` 是完整路径（快照归一化后显示为 `<WORK>\demo_01\线束报价.txt`）。

**案例 2：`demo_02_clean_split.py`**——清洗与切分。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_02
```

快照关键输出：

- 清洗后 content: `'线束 报价 明细 第一行 铜价联动 第二行 端子压接 第三行 报价评审'`；`keep_id=False` 时 id 重新按内容算: `True`；`min_content_length=5` 丢弃短文档后条数: `1`
- `split_by=word, split_length=8, split_overlap=2`：分块数 `3`；`split[0]: len=30 start=0 text='线束选型 需核对 端子 与 护套 的匹配 端子压接高度 是 '`；每块 `source_id` 都等于原 doc.id: `True`
- `split[0]` meta 键: `['_split_overlap', 'page_number', 'source_id', 'split_id', 'split_idx_start', 'src']`
- `passage` 分块（连续两个换行作为段落边界，分隔符保留在前一段）: `['第一段 铜价联动\n\n第二段 端子压接\n\n', '第三段 年降条款']`
- 失败路径：`split_overlap >= split_length` 报错 `split_overlap must be less than split_length.`；mini 不支持 token 分块，报错 `split_by='token' is not supported in mini DocumentSplitter (needs optional deps).`

**改一改练习**：

1. 把 `split_overlap` 从 2 改成 0，观察块数、`split_idx_start` 与 `_split_overlap` 字段的变化，解释 overlap 对召回覆盖与重复命中的双重影响。
2. 用 `split_by="function"` 注入一个按 `；` 切分的函数，确认函数收到的入参是 `doc.content` 字符串而不是 Document 对象。

### 五、自测题与答案

1. `TextFileToDocument` 默认用什么编码读文件？`store_full_path=False` 时 meta 里记的是什么？
答：缺省 `encoding="utf-8-sig"`（自动吞掉 BOM）；`store_full_path=False` 时 meta 的 `file_path` 只存文件名（basename），为 `True` 才存完整路径。

2. `DocumentSplitter` 子文档 meta 中 `source_id` 记录的是什么？子文档 id 为什么不直接用父文档 id？
答：`source_id` 记录父文档 id，用于溯源切块来源；子文档 id 按内容哈希生成，便于同文档多次切分的小块稳定去重，父 id 仅通过 `source_id` 保留关联。

3. `split_by="function"` 时，`splitting_function` 收到的参数是什么？
答：收到的是 `doc.content`（字符串），不是 Document 对象；函数返回字符串列表作为切块。

4. 切分器在什么输入下抛 `TypeError`？什么情况下抛 `ValueError`？
答：输入不是 `list[Document]` 抛 `TypeError("DocumentSplitter expects a List of Documents as input.")`；文档 `content is None` 抛 `ValueError`；`split_overlap >= split_length`、`split_length <= 0` 等构造参数非法抛 `ValueError`。

5. overlap 机制带来的召回收益与代价分别是什么？
答：收益是跨切块边界的句子不会被切断、相邻块共享上下文；代价是相邻块重复携带文本，召回阶段可能重复命中同一文档，需要在融合 / 重排阶段按 id 去重。

## 第 3 章 InMemoryDocumentStore 与过滤器 DSL

### 一、本章目标与前置

本章讲内存文档库的读写语义与过滤器 DSL。学完本章后，你应当能：说清 `write_documents` / `filter_documents` / `delete_documents` / `count_documents` 的契约与返回值；解释四种 `DuplicatePolicy`（NONE / SKIP / OVERWRITE / FAIL）的行为，以及 `NONE` 在写入侧退化为 `FAIL` 的口径；掌握过滤器的比较算子、逻辑算子（`and/or/not`、`conditions`）与 `meta.x` 字段写法；定位非法过滤器语法与删除后 BM25 统计同步维护的机制。

前置知识：第 1 章 `Document` 哈希 id；Python 可迭代对象与字典；本章不涉及外部数据库，`InMemoryDocumentStore` 是进程内字典 + BM25L / 向量统计量。案例对应 demo_03。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| InMemoryDocumentStore | 进程内文档库：`storage` 字典存文档，BM25L 统计量与向量相似度在内存维护；`shared` 控制是否跨实例共享进程全局索引 | `haystack.document_stores.in_memory.document_store` |
| DuplicatePolicy | 重复 ID 写入策略：`NONE`（写入侧退化为 FAIL）/ `SKIP` / `OVERWRITE` / `FAIL` | `haystack.document_stores.types.policy` |
| FilterPolicy | 检索器层过滤器合并策略：`REPLACE`（运行期覆盖构造期 filters）/ `MERGE`（两者交集保护） | `document_stores.types.filter_policy` |
| 过滤器 DSL | 嵌套字典条件：比较条件含 `field` / `operator` / `value`；逻辑条件含 `operator`（AND/OR/NOT）/ `conditions` | `document_matches_filter` |
| DuplicateDocumentError | FAIL 策略下写入已存在 ID 时抛出的存储异常 | `document_stores.errors` |
| BM25 统计量 | 写入时增量维护的文档词频、文档长度与 IDF 词表；删除文档时同步移除，避免残留统计 | `InMemoryDocumentStore.write_documents` |

### 三、真实源码逐段讲解

真实 3.6.0 的策略枚举只有四个成员，`NONE` 不是独立行为，写入时被显式改写为 `FAIL`。

**`haystack/document_stores/types/policy.py · 第 8–12 行`（真实源码）**

```python
class DuplicatePolicy(Enum):
    NONE = "none"
    SKIP = "skip"
    OVERWRITE = "overwrite"
    FAIL = "fail"
```

写入方法是策略与统计增量维护的核心。先校验入参必须是 Document 列表（字符串会被拒绝）；`policy == NONE` 时改判 `FAIL`。逐条处理：非 OVERWRITE 且 id 已存在时，`FAIL` 抛 `DuplicateDocumentError(f"ID '{id}' already exists.")`，`SKIP` 告警并把计数减一；覆盖写前先 `delete_documents` 把旧文档的 BM25 统计撤掉，再写新文档，保证增量统计不串味。只有 `content is not None` 的文档才计入 BM25 的 N 与平均文档长度。

**`haystack/document_stores/in_memory/document_store.py · 第 564–606 行`（真实源码）**

```python
    def write_documents(self, documents: list[Document], policy: DuplicatePolicy = DuplicatePolicy.NONE) -> int:
        """
        Refer to the DocumentStore.write_documents() protocol documentation.

        If `policy` is set to `DuplicatePolicy.NONE` defaults to `DuplicatePolicy.FAIL`.
        """
        if (
            not isinstance(documents, Iterable)
            or isinstance(documents, str)
            or any(not isinstance(doc, Document) for doc in documents)
        ):
            raise ValueError("Please provide a list of Documents.")

        if policy == DuplicatePolicy.NONE:
            policy = DuplicatePolicy.FAIL

        written_documents = len(documents)
        for document in documents:
            if policy != DuplicatePolicy.OVERWRITE and document.id in self.storage.keys():
                if policy == DuplicatePolicy.FAIL:
                    raise DuplicateDocumentError(f"ID '{document.id}' already exists.")
                if policy == DuplicatePolicy.SKIP:
                    logger.warning("ID '{document_id}' already exists", document_id=document.id)
                    written_documents -= 1
                    continue

            # Since the statistics are updated in an incremental manner,
            # we need to explicitly remove the existing document to revert
            # the statistics before updating them with the new document.
            if document.id in self.storage.keys():
                self.delete_documents([document.id])

            self.storage[document.id] = document

            # BM25 retrieval only searches documents with content, so only they count toward N and avgdl
            if document.content is None:
                continue

            tokens = self._tokenize_bm25(document.content)
            self._bm25_attr[document.id] = BM25DocumentStats(Counter(tokens), len(tokens))
            self._freq_vocab_for_idf.update(set(tokens))
            self._total_doc_len += len(tokens)
        return written_documents
```

过滤方法先 `_validate_filters` 校验语法，再对 `storage.values()` 逐条跑 `document_matches_filter`；`return_embedding=False` 时返回前把 embedding 置空。删除路径会同步清理 BM25 属性与词长统计，因此快照 demo_03 实测“删除 doc::d_logi 后 `_total_doc_len` 变小、补回后统计重建”。

**`haystack/document_stores/in_memory/document_store.py · 第 538–561 行`（真实源码）**

```python
    def filter_documents(self, filters: dict[str, Any] | None = None) -> list[Document]:
        """
        Returns the documents that match the filters provided.

        :param filters: The filters to apply. For a detailed specification of the filters, refer to the
            [documentation](https://docs.haystack.deepset.ai/docs/metadata-filtering).
        :returns: A list of Documents that match the given filters.
        """
        if filters:
            InMemoryDocumentStore._validate_filters(filters)
            docs = [
                doc
                for doc in self.storage.values()
                if document_matches_filter(
                    filters=filters, document=doc, strict_datetime_comparison=self.strict_datetime_comparison
                )
            ]
        else:
            docs = list(self.storage.values())

        if not self.return_embedding:
            docs = [replace(doc, embedding=None) for doc in docs]

        return docs
```

mini 侧写入与策略口径一致：`NONE → FAIL`，覆盖写前先删旧文档，BM25 统计按内容增量累加。

**`mini_haystack/document_store.py · 第 247–270 行`（mini 内核）**

```python
    def write_documents(self, documents: Iterable[Document], policy: DuplicatePolicy = DuplicatePolicy.NONE) -> int:
        if isinstance(documents, str) or any(not isinstance(d, Document) for d in documents):
            raise ValueError("Please provide a list of Documents.")
        documents = list(documents)
        if policy == DuplicatePolicy.NONE:
            policy = DuplicatePolicy.FAIL
        written = len(documents)
        for doc in documents:
            if policy != DuplicatePolicy.OVERWRITE and doc.id in self.storage:
                if policy == DuplicatePolicy.FAIL:
                    raise DuplicateDocumentError(f"ID '{doc.id}' already exists.")
                if policy == DuplicatePolicy.SKIP:
                    written -= 1
                    continue
            if doc.id in self.storage:
                self.delete_documents([doc.id])
            self.storage[doc.id] = doc
            if doc.content is None:
                continue
            tokens = self._tokenize_bm25(doc.content)
            self._bm25_attr[doc.id] = BM25DocumentStats(freq_token=dict(Counter(tokens)), doc_len=len(tokens))
            self._freq_vocab_for_idf.update(set(tokens))
            self._total_doc_len += len(tokens)
        return written
```

过滤器匹配在 mini 侧分两路：含 `field` 键走比较条件，否则走逻辑条件。比较算子覆盖 `== != > >= < <= in not in`；逻辑条件用 `operator` + `conditions` 列表嵌套。非法算子或缺少 `operator` / `conditions` / `field` 任一关键字段时，`_validate_filters` 抛语法错误。

**`mini_haystack/document_store.py · 第 158–161 行`（mini 内核）**

```python
def document_matches_filter(filters: dict[str, Any], document: Any) -> bool:
    if "field" in filters:
        return _comparison_condition(filters, document)
    return _logic_condition(filters, document)
```

四种 `DuplicatePolicy` 的写入行为对照如下，注意 `NONE` 不是独立策略，写入侧统一退化为 `FAIL`：

| 策略 | 重复 ID 时的行为 | written 计数 | 适用场景 |
|---|---|---|---|
| NONE | 写入侧改判 FAIL，重复即抛错 | — | 缺省口径，防止静默覆盖 |
| FAIL | 抛 `DuplicateDocumentError` | 重复条目不计入 | 要求数据严格一致的初始化入库 |
| SKIP | 保留旧文档，跳过新文档 | 重复条目减一 | 增量补录，旧内容优先 |
| OVERWRITE | 先撤旧文档统计再写新文档 | 计入本次写入 | 文档修订后全量重灌 |

过滤器 DSL 的字段写法上，meta 字段用 `meta.<字段名>` 定位，文档直字段（如 `id`、`content`）直接写字段名；比较算子覆盖 `== != > >= < <= in not in`，逻辑算子 `AND/OR/NOT` 用 `conditions` 列表嵌套。`NOT` 条件只有一个子条件，`OR` 可含多个；字段缺失时取值为 `None`，与具体值比较不命中，布尔与整数不做隐式转换（快照实测 `year == False` 命中 0 条）。

设计取舍上，内存库把统计量与文档放在同一对象内，换取检索的零依赖与可预测性；代价是进程退出即丢失，需要 `save_to_disk` / `load_from_disk` 持久化。`shared=True`（缺省）时同索引实例共享进程全局内存索引，这一口径在第 8 章序列化往返时会再次出现：真实侧 `loads` 后新旧 store 共用同一索引，mini 侧 `to_dict` 不写文档，`loads` 后是空库。

### 四、动手验证

**案例：`demo_03_document_store.py`**——写入策略、删除、过滤器与持久化。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_03
```

快照关键输出：

- 默认 policy=NONE 实际按 FAIL 处理：写入 6 条 `6`；重复写入（NONE/FAIL）抛 `DuplicateDocumentError: ID 'doc::d_harness' already exists.…`；SKIP 重复写入 `written=0: 0`；OVERWRITE `written=1: 1`，覆盖后 `count` 仍为 `6`
- 删除：删除前 `_total_doc_len: 239`；删除 `doc::d_logi` 后 `count: 5`；删除不存在的 id 不报错: `True`；补回后 `count: 6`，BM25「包装 物流」重新命中 `['doc::d_logi', 'doc::d_pred']`
- 过滤器：`dept==采购 AND year==2026` → `['d_quote']`；`cat==预测 OR checks==x`（checks 字段不存在，视为 None，不命中）→ `['d_pred']`；`meta.cat != 线束` 条数 `5`；`meta.year < 2026` 的 key: `['d_alum', 'd_logi']`；bool 与 int 不混淆：`year == False` 命中条数 `0`
- 错误路径：旧式过滤器（缺 operator/conditions/field）报错 `Invalid filter syntax. See https://docs.haystack.dee…`
- `update_by_filter` 命中条数 `1`；`delete_by_filter` 删除 reviewed=True `1` 条，删除后 `count: 5`；`save_to_disk / load_from_disk` 重新加载后 `count: 5`

**改一改练习**：

1. 构造同 id 的两篇不同 content 文档，分别用 SKIP / OVERWRITE 写入，观察 `count`、storage 中 content 与返回的 `written` 计数差异。
2. 写一个 `NOT` 逻辑条件（conditions 包一层），匹配 meta 中缺少某字段的文档，对比字段不存在时“视为 None 不命中”的行为。

### 五、自测题与答案

1. `DuplicatePolicy.NONE` 在写入时实际按什么策略处理？
答：按 `FAIL` 处理：`write_documents` 检测到 `policy == NONE` 时改判为 `FAIL`，重复 ID 抛 `DuplicateDocumentError`。

2. OVERWRITE 覆盖写之前，为什么要先删除旧文档？
答：BM25 统计量是增量维护的，先删旧文档才能撤回其词频、词长与 IDF 贡献，再写入新文档统计才不会残留旧文档的贡献。

3. 过滤器 DSL 中，比较条件与逻辑条件分别靠什么字段识别？
答：比较条件含 `field` / `operator` / `value`；逻辑条件含 `operator`（AND/OR/NOT）/ `conditions` 列表；缺 `operator` / `conditions` / `field` 任一字段即非法语法。

4. 文档 meta 中不存在的字段参与比较时如何处理？
答：字段取值视为 `None`，比较不命中（快照实测 `checks` 字段缺失时 `OR` 条件不命中该文档）。

5. 内存库删除文档后，BM25 检索结果为什么不会残留已删文档？
答：`delete_documents` 同步移除该文档的 BM25 属性、词长贡献与词表条目；写入路径也只对 `content is not None` 的文档累加统计，因此检索只基于现存文档。

## 第 4 章 嵌入器与写入管线

### 一、本章目标与前置

本章讲离线教学可用的 mock 嵌入器与写入管线：`MockTextEmbedder`（查询侧）与 `MockDocumentEmbedder`（文档侧）的确定性来源、可配置开关，以及 `DocumentWriter` 的幂等写入与更新语义。学完本章后，你应当能：解释 mock 嵌入为什么可复现（sha256 摘要做随机种子）；说出 `prefix` / `suffix` / `meta_fields_to_embed` 如何改变被嵌入的文本；说明 `embedding` 与 `embedding_fn` 互斥；讲清写入管线“嵌入 → 替换 embedding → Writer 写库”的数据流与 `documents_written` 返回键。

前置知识：第 1 章 Document 字段；第 3 章存储策略；向量归一化（L2 范数）与点积 / 余弦相似度的基本概念。案例对应 demo_04、demo_05。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| MockTextEmbedder | 查询侧确定性嵌入器：同文本永远得到同向量；输出 `embedding` 与 `meta`（model / usage） | `haystack.components.embedders.mock_text_embedder` |
| MockDocumentEmbedder | 文档侧确定性嵌入器：逐篇准备待嵌入文本，返回替换了 embedding 的新 Document 列表与 `meta` | `haystack.components.embedders.mock_document_embedder` |
| 确定性伪随机 | 以文本 sha256 前 8 字节构造种子，喂给 `random.Random` 生成向量再 L2 归一化；同文本同种子即同向量 | `_deterministic_embedding` |
| meta_fields_to_embed | 把指定 meta 字段拼进待嵌入文本的开关；`embedding_separator` 控制拼接分隔符 | `MockDocumentEmbedder` |
| DocumentWriter | 把 Document 列表写进 DocumentStore 的组件，策略缺省 NONE；输出 `documents_written` 计数 | `haystack.components.writers.document_writer` |
| embedding_fn | 自定义嵌入函数；与固定 `embedding` 向量二选一，不能同时设置 | 嵌入器构造参数 |

### 三、真实源码逐段讲解

真实查询侧嵌入器的 `run` 先做类型校验（非 str 提示改用 `MockDocumentEmbedder`），再拼上 `prefix` / `suffix`，组装 `meta`（`model` + `usage` 估算），返回 `embedding` 与 `meta` 两键。向量本身由 `_embed` 走确定性伪随机路径。

**`haystack/components/embedders/mock_text_embedder.py · 第 127–148 行`（真实源码）**

```python
    def run(self, text: str) -> dict[str, Any]:
        """
        Return a deterministic embedding for the input text without calling any API.

        :param text: The text to embed.
        :returns: A dictionary with the following keys:
            - `embedding`: The embedding of the input text.
            - `meta`: Metadata about the (mock) model.
        :raises TypeError: If `text` is not a string.
        """
        self.warm_up()

        if not isinstance(text, str):
            raise TypeError(
                "MockTextEmbedder expects a string as an input. "
                "In case you want to embed a list of Documents, please use the MockDocumentEmbedder."
            )

        text_to_embed = self.prefix + text + self.suffix
        meta: dict[str, Any] = {"model": self.model, "usage": _estimate_usage([text_to_embed])}
        meta.update(self.meta)
        return {"embedding": self._embed(text_to_embed), "meta": meta}
```

文档侧嵌入器的 `run` 先校验输入是 Document 列表，再逐篇 `_prepare_text_to_embed` 生成待嵌入文本，用 `replace` 得到替换 embedding 的新对象——原文档不被就地修改。返回的 `documents` 是新对象列表，`meta` 带模型名与用量估算。

**`haystack/components/embedders/mock_document_embedder.py · 第 154–177 行`（真实源码）**

```python
    @component.output_types(documents=list[Document], meta=dict[str, Any])
    def run(self, documents: list[Document]) -> dict[str, Any]:
        """
        Return the input documents with deterministic embeddings added, without calling any API.

        :param documents: A list of documents to embed.
        :returns: A dictionary with the following keys:
            - `documents`: A list of documents with embeddings.
            - `meta`: Metadata about the (mock) model.
        :raises TypeError: If `documents` is not a list of `Document` objects.
        """
        self.warm_up()

        if not isinstance(documents, list) or (documents and not isinstance(documents[0], Document)):
            raise TypeError(
                "MockDocumentEmbedder expects a list of Documents as input. "
                "In case you want to embed a string, please use the MockTextEmbedder."
            )

        texts_to_embed = [self._prepare_text_to_embed(document) for document in documents]
        new_documents = [
            replace(document, embedding=self._embed(text))
            for document, text in zip(documents, texts_to_embed, strict=True)
        ]
```

写入器 `DocumentWriter.run` 输出固定键 `documents_written`；`policy` 缺省取构造时传入的策略，写入委托给 DocumentStore 的 `write_documents`。注意 Writer 本身不持有数据，它只是存储策略与存储实例的薄封装。

**`haystack/components/writers/document_writer.py · 第 80–97 行`（真实源码）**

```python
    @component.output_types(documents_written=int)
    def run(self, documents: list[Document], policy: DuplicatePolicy | None = None) -> dict[str, int]:
        """
        Run the DocumentWriter on the given input data.

        :param documents:
            A list of documents to write to the document store.
        :param policy:
            The policy to use when encountering duplicate documents.
        :returns:
            Number of documents written to the document store.

        :raises ValueError:
            If the specified document store is not found.
        """
        if policy is None:
            policy = self.policy

```

mini 侧的确定性实现与真实同算法：摘要前 8 字节转大整数作种子，`random.Random(seed)` 生成均匀分布向量后 L2 归一化，因此同文本两次嵌入完全相等，且向量范数为 1。

**`mini_haystack/embedders.py · 第 31–36 行`（mini 内核）**

```python
def _deterministic_embedding(text: str, dimension: int) -> list[float]:
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    seed = int.from_bytes(digest[:8], "big")
    rng = random.Random(seed)
    vector = [rng.uniform(-1.0, 1.0) for _ in range(dimension)]
    return _l2_normalize(vector)
```

mini 文档侧 `run` 同样返回替换后的新文档对象与 `meta`；`embedding` 与 `embedding_fn` 在构造期互斥校验，同时给出 `ValueError("Only one of 'embedding' or 'embedding_fn' can be set.")`。

**`mini_haystack/embedders.py · 第 117–127 行`（mini 内核）**

```python
    def run(self, documents: list[Document]) -> dict[str, Any]:
        texts_to_embed: list[str] = []
        new_documents: list[Document] = []
        for doc in documents:
            text = self._prepare_text_to_embed(doc)
            texts_to_embed.append(text)
            new_documents.append(replace_document(doc, embedding=self._embed(text)))
        meta: dict[str, Any] = {"model": self.model, "usage": _estimate_usage(texts_to_embed)}
        if self.meta:
            meta.update(self.meta)
        return {"documents": new_documents, "meta": meta}
```

mini `DocumentWriter.run` 把策略解析后委托存储写入，返回 `documents_written`。

**`mini_haystack/retrievers.py · 第 179–184 行`（mini 内核）**

```python
    @component.output_types(documents_written=int)
    def run(self, documents: list[Document], policy: DuplicatePolicy | None = None) -> dict[str, int]:
        if not isinstance(documents, list):
            raise ValueError("DocumentWriter expects a list of Document objects as input.")
        policy = policy or self.policy
        return {"documents_written": self.document_store.write_documents(documents, policy=policy)}
```

两个 mock 嵌入器的端口与开关对照如下：

| 对照点 | MockTextEmbedder | MockDocumentEmbedder |
|---|---|---|
| 适用侧 | 查询侧，输入单条字符串 | 文档侧，输入 Document 列表 |
| 输入端口 | `text: str` | `documents: list[Document]` |
| 输出端口 | `embedding: list[float]`、`meta: dict` | `documents: list[Document]`、`meta: dict` |
| 文本组装 | `prefix + text + suffix` | `meta_fields_to_embed` 指定字段 + 正文，按 `embedding_separator` 拼接，再套 prefix/suffix |
| 原文档处理 | 不涉及文档对象 | 返回替换 embedding 的新对象，原对象不改写 |
| 互斥参数 | `embedding` 与 `embedding_fn` 二选一 | 同左 |

需要强调的是，文档侧嵌入改变“被嵌入文本”的三个开关是 `prefix`、`suffix`、`meta_fields_to_embed`：同一份正文，拼上不同 meta 字段会得到不同向量；快照实测把 `cat=线束` 拼到正文前后向量均发生变化，而固定参数下重复嵌入结果稳定。查询侧在不拼 meta 时，相同文本与文档侧得到相同向量，因此查询向量可直接与文档向量做点积 / 余弦比较。

设计取舍上，mock 嵌入器存在的意义是让整条入库 / 检索链路在无 API Key、无外网的条件下可复现测试：确定性保证快照稳定，单位向量保证点积与余弦可对比。生产环境替换为真实供应商嵌入器时，组件端口契约（输入 documents / text，输出 documents+meta / embedding+meta）不变，只换实现。

### 四、动手验证

**案例 1：`demo_04_embedder_write.py`**——确定性嵌入与写入。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_04
```

快照关键输出：

- 向量维度 `16`；`doc::d_harness` 前 4 维: `[-0.3064, -0.1187, 0.3113, 0.3198]`；向量 L2 范数: `1.0`；同文本两次嵌入完全相等: `True`；原文档未被就地修改（返回替换后的新对象）: `True`
- `meta_fields_to_embed` 改变向量（cat=线束 拼到正文前）: `True`；prefix/suffix 改变向量: `True`；同参数同文本仍相等: `True`
- 查询嵌入 == 文档嵌入（无 meta 拼接时文本相同则向量相同）: `True`；查询侧 meta: `{'model': 'mock-16d', 'usage': {'prompt_tokens': 5, 'total_tokens': 5}}`
- 错误路径：`embedding` 与 `embedding_fn` 互斥报错 `Only one of 'embedding' or 'embedding_fn' can be set.`
- 写入：`documents_written: 6`；dot_product 原始分 top3: `[('doc::d_alum', 0.1007), ('doc::d_pred', 0.0774), ('doc::d_bom', 0.058)]`；scale_score=True（expit(score/100)）top3: `[('doc::d_alum', 0.5003), ('doc::d_pred', 0.5002), ('doc::d_bom', 0.5001)]`；返回文档默认不带 embedding: `True`

**案例 2：`demo_05_index_update.py`**——增量更新与删除。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_05
```

快照关键输出：

- 初始索引 `count: 6`；增量更新只重算改动那条的向量再 OVERWRITE 写回：`documents_written: 1`，`count` 不变 `6`，storage 里 rev=2 已生效；更新后向量检索 top3: `[('doc::d_harness', 0.1789), ('doc::d_alum', 0.1007), ('doc::d_pred', 0.0774)]`
- 删除 `doc::d_logi` 后 `count: 5`；向量检索不会返回已删文档: `True`；BM25「包装 物流」top3 已无 d_logi: `['doc::d_pred']`

**改一改练习**：

1. 给 `MockDocumentEmbedder` 配置 `meta_fields_to_embed=["cat"]` 与不配置的结果对比，断言同正文不同 cat 得到不同向量。
2. 把 dimension 从 16 改成 8，观察向量长度与相似度排序是否保持稳定。

### 五、自测题与答案

1. mock 嵌入为什么是可复现的？同文本两次嵌入为什么相等？
答：以文本 sha256 前 8 字节构造种子，`random.Random(seed)` 生成向量再 L2 归一化；同文本同种子即同向量，因此两次嵌入逐分量相等。

2. `MockDocumentEmbedder` 返回的文档是原对象还是新对象？为什么？
答：返回替换了 embedding 的新对象（`replace_document` / `replace` 语义），原文档不被就地修改；这样不会污染上游持有的文档引用。

3. `embedding` 与 `embedding_fn` 能否同时设置？冲突时抛什么异常？
答：不能同时设置；构造期校验抛 `ValueError: Only one of 'embedding' or 'embedding_fn' can be set.`

4. `DocumentWriter.run` 的输出键是什么？写入策略由谁最终执行？
答：输出键为 `documents_written`（写入计数）；策略最终由 DocumentStore 的 `write_documents` 按 DuplicatePolicy 执行，Writer 只是薄封装。

5. 增量更新一篇文档的标准管线动作是什么？
答：只重算改动文档的向量，再以 OVERWRITE 策略写回；覆盖写前存储层先撤旧文档统计，写回后 count 不变，BM25 与向量统计同步更新。

## 第 5 章 组件契约：@component 与自定义组件

### 一、本章目标与前置

本章是组件骨架篇的收口：讲清一个类怎样被识别为 Haystack 组件，输入 / 输出端口从哪里推断，动态端口怎么挂，未声明输出键会发生什么，以及自定义组件的序列化口径。学完本章后，你应当能：说清 `@component` 元类在实例化时建立 `__haystack_input__` / `__haystack_output__` 两个 Sockets；输入端口来自 `run` 签名（参数名、注解、默认值），输出端口只来自 `@component.output_types`（返回注解不生成端口）；解释动态 Sockets（构造期 `set_output_types`）的做法；定位缺 `run`、未装饰、缺注解三类失败路径；说明 3.6.0 中自定义组件没有现成 `.to_dict()` 方法、序列化走 `component_to_dict` / `Pipeline.to_dict`，以及真实侧 `loads` 对 `__main__` 模块需要 `allowed_modules=['__main__']` 的白名单口径。

前置知识：第 1–4 章组件端口直觉；`inspect.signature` 与参数注解；Python 元类 `__call__` 钩子。案例对应 demo_21。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| @component | 类装饰器（`_Component` 单例）：把普通类包成带 `__haystack_input__` / `__haystack_output__` Sockets 的组件 | `haystack.core.component.component` |
| InputSocket | 输入端口：名称、类型、默认值；有默认值即非必填，`senders` 记录上游组件 | `core.component.types` |
| OutputSocket | 输出端口：名称与类型；只由 `output_types` 装饰器或 `set_output_types` 声明 | `core.component.types` |
| Sockets | 端口集合，支持按名访问、`.get()`、`.items()`、`.keys()`、长度统计；`__haystack_input__` / `__haystack_output__` 各持一个 | `core.component.component` |
| output_types | 装饰器，把声明的输出键与类型缓存到 `run._output_types_cache`，实例化时落成 OutputSocket | `@component.output_types` |
| 动态 Sockets | 端口名在构造参数里才确定的组件（如关键词分桶），在 `__init__` 中 `set_output_types` 手工挂端口 | 组件构造期 |

### 三、真实源码逐段讲解

真实 3.6.0 的 `ComponentMeta` 在实例化后解析端口。输出端口优先用构造期已设置好的 `__haystack_output__`；否则从 `run._output_types_cache`（即 `@component.output_types` 写入的缓存）深拷贝生成 OutputSocket。若 `run` 与 `run_async` 都有输出声明，两者必须一致，否则抛 `ComponentError`。

**`haystack/core/component/component.py · 第 208–229 行`（真实源码）**

```python
    def _parse_and_set_output_sockets(instance: Any) -> None:
        has_async_run = hasattr(instance, "run_async")

        # If `component.set_output_types()` was called in the component constructor,
        # `__haystack_output__` is already populated, no need to do anything.
        if not hasattr(instance, "__haystack_output__"):
            # If that's not the case, we need to populate `__haystack_output__`
            #
            # If either of the run methods were decorated, they'll have a field assigned that
            # stores the output specification. If both run methods were decorated, we ensure that
            # outputs are the same. We deepcopy the content of the cache to transfer ownership from
            # the class method to the actual instance, so that different instances of the same class
            # won't share this data.

            run_output_types = getattr(instance.run, "_output_types_cache", {})
            async_run_output_types = getattr(instance.run_async, "_output_types_cache", {}) if has_async_run else {}

            if has_async_run and run_output_types != async_run_output_types:
                raise ComponentError("Output type specifications of 'run' and 'run_async' methods must be the same")
            output_types_cache = run_output_types

            instance.__haystack_output__ = Sockets(instance, deepcopy(output_types_cache), OutputSocket)
```

`_Component` 单例维护组件注册表，并提供 `set_input_type` / `set_input_types` / `set_output_types` 手工挂端口的 API。组件必须有 `run()` 方法，否则装饰阶段抛 `ComponentError`；`run` 必须含 kwargs 形参才能挂输入类型。

**`haystack/core/component/component.py · 第 397–438 行`（真实源码）**

```python
class _Component:
    """
    See module's docstring.

    Args:
        cls: the class that should be used as a component.

    Returns:
        A class that can be recognized as a component.

    Raises:
        ComponentError: if the class provided has no `run()` method or otherwise doesn't respect the component contract.
    """

    def __init__(self) -> None:
        self.registry: dict[str, type] = {}

    def set_input_type(
        self,
        instance: Component,
        name: str,
        type: Any,  # noqa: A002
        default: Any = _empty,
    ) -> None:
        """
        Add a single input socket to the component instance.

        Replaces any existing input socket with the same name.

        :param instance: Component instance where the input type will be added.
        :param name: name of the input socket.
        :param type: type of the input socket.
        :param default: default value of the input socket, defaults to _empty
        """
        if not _component_run_has_kwargs(instance.__class__):
            raise ComponentError(
                "Cannot set input types on a component that doesn't have a kwargs parameter in the 'run' method"
            )

        if not hasattr(instance, "__haystack_input__"):
            instance.__haystack_input__ = Sockets(instance, {}, InputSocket)  # type: ignore
        instance.__haystack_input__[name] = InputSocket(name=name, type=type, default_value=default)  # type: ignore
```

mini 侧元类流程与真实对齐：`__call__` 先实例化，再 `_parse_input_sockets` 从 `run` 签名取参数名与注解（缺注解退化为 `Any`），有默认值则写入默认值；`_parse_output_sockets` 只从 `_output_types_cache` 落 OutputSocket。构造期手工 `set_input_type` 的端口不会被 run 签名覆盖。

**`mini_haystack/component.py · 第 167–190 行`（mini 内核）**

```python
    def _parse_input_sockets(cls: type, instance: Any) -> None:
        if not hasattr(instance, "__haystack_input__"):
            instance.__haystack_input__ = Sockets(instance, {}, InputSocket)
        sockets: Sockets = instance.__haystack_input__
        run_sig = inspect.signature(cls.run)
        annotations = _resolve_annotation(cls.run)
        for name, p in run_sig.parameters.items():
            if name == "self" or p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
                continue
            existing = sockets.get(name)
            if existing is not None:
                # set_input_type 在 __init__ 里手工声明过的端口优先保留（真实侧同规则：run 签名不能覆盖）
                continue
            socket_kwargs: dict[str, Any] = {"name": name, "type": annotations.get(name, Any)}
            if p.default is not inspect.Parameter.empty:
                socket_kwargs["default_value"] = p.default
            sockets[name] = InputSocket(**socket_kwargs)

    @staticmethod
    def _parse_output_sockets(cls: type, instance: Any) -> None:
        if hasattr(instance, "__haystack_output__"):
            return
        cache = getattr(getattr(instance, "run"), "_output_types_cache", {})
        instance.__haystack_output__ = Sockets(instance, copy.deepcopy(cache), OutputSocket)
```

mini 的 `_component` 校验：类没有 `run` 方法抛 `ComponentError`；随后用 `ComponentMeta` 重建类并按全限定名注册。`set_output_types` 与 `output_types` 装饰器互斥：已用装饰器声明的组件再手工调 `set_output_types` 抛 `ComponentError`。

**`mini_haystack/component.py · 第 231–238 行`（mini 内核）**

```python
    def _component(self, cls: type) -> type:
        if not hasattr(cls, "run"):
            raise ComponentError(f"{cls.__name__} must have a 'run()' method. See the docs for more information.")
        namespace = {k: v for k, v in dict(cls.__dict__).items() if k not in ("__dict__", "__weakref__")}
        new_cls = ComponentMeta(cls.__name__, cls.__bases__, namespace)
        class_path = f"{new_cls.__module__}.{new_cls.__name__}"
        self.registry[class_path] = new_cls
        return new_cls
```

关键契约与失败路径汇总如下表：

| 场景 | 行为 / 异常 | 端口来源 |
|---|---|---|
| `run` 有类型注解与默认值 | 输入端口按签名生成，有默认值即非必填 | run 签名 |
| `run` 参数缺注解 | 组件仍可创建，端口类型退化为 `typing.Any` | run 签名 |
| 只写 `-> dict[str, str]` 返回注解 | 不生成任何输出端口 | 输出只认 output_types |
| `run` 返回未声明的键 | 管线打 warning，不传给下游，但保留在该组件叶子输出里 | 输出端口 |
| 类缺 `run()` | 装饰阶段抛 `ComponentError: NoRun must have a 'run()' method. ...` | — |
| 未加 `@component` 进 Pipeline | `add_component` 抛 `ValueError: 'NotDecorated' doesn't seem to be a component. ...` | — |

序列化口径（3.6.0）：自定义组件类本身通常没有现成的 `.to_dict()` 方法，管线序列化由 `component_to_dict` 反射 `__init__` 参数名收集同名属性，type 为全限定名（在 `__main__` 中定义时形如 `__main__.CostFormatter`）。这里的设计取舍是“构造参数即序列化契约”：实例属性名必须与 `__init__` 形参同名，反射才能收集到；若构造参数只做校验、没有落到同名实例属性，序列化信封里就会缺该字段，反序列化后需要重新补值。真实侧 `Pipeline.loads` 对 `__main__` 模块默认拒绝，抛 `DeserializationError: Refusing to deserialize a class from module '__main__' ...`，需要 `allowed_modules=['__main__']` 或 `unsafe=True`；mini 侧 `loads` 签名同形但不做白名单校验。

### 四、动手验证

**案例：`demo_21_custom_component.py`**——端口推断、动态端口与序列化。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_21
```

快照关键输出：

- 输入端口: `[('documents', 'list', True, ), ('query', 'str', True, ), ('max_items', 'int | None', False, None)]`；输出端口: `[('summary', 'str'), ('count', 'int')]`；run 返回: `{'summary': '[铜价] doc::d_harness:铜价上涨带动线束报价上调。 | doc::d_alum:铝件季度调价机制。', 'count': 2}`
- 塞进 Pipeline 多跳运行：`fmt` 传入 `max_items=1` 覆盖默认；`shout.line: [铜价] DOC::D_HARNESS:铜价上涨带动线束报价上调。`；`buckets 输出: {'hit': ['铜价', '线束'], 'miss': []}`
- 动态端口组件：输出端口 `['alum', 'wire']`；`kb.run: {'wire': ['铜价', '线束'], 'alum': ['铝件']}`
- 错误路径：未声明键留在叶子输出里 `{'sloppy': {'good': 'a', 'typo': 'should be dropped'}}`；缺 run 抛 `ComponentError: NoRun must have a 'run()' method. See the docs for more information.`；未加装饰抛 `ValueError: 'NotDecorated' doesn't seem to be a component. Is it decorated with @component?`；run 参数缺注解时端口类型退化为 `typing.Any`
- 序列化：`components.fmt` 为 `{'type': '__main__.CostFormatter', 'init_parameters': {'max_items': 2, 'sep': ' | '}}`；`components.buckets` 为 `{'type': '__main__.KeywordBuckets', 'init_parameters': {'buckets': {'hit': ['铜价', '线束'], 'miss': ['铝件']}}}`；mini loads 往返可跑
- 真实侧对照：不带白名单 `loads` 抛 `DeserializationError: Refusing to deserialize a class from module '__main__': the ...`；`loads(allowed_modules=['__main__'])` 后可跑，输出 `{'fmt': {'summary': '[铜价] doc::d_harness:铜价上涨带动线束报价上调。 | doc::d_alum:铝件季度调价机制。', 'count': 2}}`

**改一改练习**：

1. 给 `CostFormatter` 再加一个构造参数 `prefix: str = ""`，观察 `to_dict().init_parameters` 是否自动带上；再删去该参数对应的实例属性，看反射收集会得到什么。
2. 写一个在 `__init__` 里 `set_output_types` 挂动态端口的组件，把桶名列表改成构造参数，验证端口随构造参数变化。

### 五、自测题与答案

1. 组件的输入端口从哪里推断？输出端口从哪里推断？
答：输入端口来自 `run` 签名（参数名、注解、默认值，缺注解退化为 `Any`）；输出端口只来自 `@component.output_types` 或构造期 `set_output_types`，`run` 的返回类型注解不生成输出端口。

2. `run` 返回字典里一个未在 output_types 声明的键，管线如何处理？
答：管线打 warning，该键不传给下游组件，但仍保留在该组件自身的叶子输出里。

3. 一个类没有 `run()` 方法就加 `@component`，会在什么时候抛什么异常？
答：装饰阶段抛 `ComponentError`，文案形如 `NoRun must have a 'run()' method. See the docs for more information.`。

4. 3.6.0 中自定义组件的 `to_dict` 由谁生成？type 字段长什么样？
答：通常由管线序列化 `component_to_dict` 反射 `__init__` 参数收集同名属性；type 是全限定名，在 `__main__` 定义时形如 `__main__.CostFormatter`。

5. 真实侧 `Pipeline.loads` 反序列化 `__main__` 模块组件默认为什么被拒绝？如何放行？
答：默认白名单不含 `__main__`，抛 `DeserializationError: Refusing to deserialize a class from module '__main__' ...`；放行方式为 `allowed_modules=['__main__']` 或 `unsafe=True`（后者仅在完全信任序列化来源时使用）。

# 第二篇 管线执行引擎

> 第一篇把数据基元和组件契约讲清了，本篇回答“组件怎么被编排起来”：Haystack 用一张显式 DAG（有向无环图）把组件连成管线，`connect` 在连边时做双向类型校验，`run` 按拓扑就绪顺序调度，序列化把整张图落成 YAML，`SuperComponent` 负责把一条子管线再包装成可复用组件，路由器负责条件分支。本篇对应 demo_16 / demo_17 / demo_13 / demo_22 / demo_20 / demo_10，基线 haystack-ai 3.6.0（commit 33e663d），mini_haystack 逐模块对照。读完本篇，你应当能在面试中讲清：管线图存的是什么结构、连边时校验什么、run 的输入输出规则、序列化白名单与 shared index 口径、嵌套复用为什么只能走 SuperComponent、两条路由路径与无命中异常如何被管线包成 `PipelineRuntimeError`。

## 第 6 章 Pipeline 图与 connect 类型校验

### 一、本章目标与前置

本章讲管线的图模型与连边校验。学完本章后，你应当能：说清 `PipelineBase` 内部用 `networkx.MultiDiGraph` 存节点与边；`add_component` 做哪些校验（名字唯一、实例是组件、实例不能属于另一条管线）；`connect` 的双向校验顺序（解析连边字符串 → 查组件节点 → 查输出 / 输入端口 → 类型兼容）；定位四类连边异常——组件不存在抛 `ValueError`、端口不存在抛 `PipelineConnectError`、类型不兼容抛 `PipelineConnectError`、同一普通端口被第二个上游占用抛 `PipelineConnectError`（list 类型会被提升为延迟变体）。

前置知识：第 5 章的 InputSocket / OutputSocket / Sockets 契约；有向图与多重边的概念；`inspect` 类型注解。案例对应 demo_16、demo_17。本章只讲建图与连边，调度执行规则见第 7 章。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| PipelineBase | 管线基类：持有 `metadata`、`max_runs_per_component`、`connection_type_validation` 与图对象 | `haystack.core.pipeline.base` |
| MultiDiGraph | networkx 有向多重图：同一对节点间可有多条边，边数据携带 from_socket / to_socket | `networkx` |
| connect | 连边方法，入参为 `组件名.端口名` 字符串；可省略端口名由类型与名字匹配自动解析 | `Pipeline.connect` |
| PipelineConnectError | 连边失败：组件不存在之外的端口缺失、类型不匹配、多上游占用普通端口等 | `haystack.core.errors` |
| 延迟变体端口 | 同一 list[T] 输入端口被第二个上游连入时，管线自动提升为 variadic，接收上游列表汇总 | `connect` 提升逻辑 |
| 反馈环 | 输出边回指本组件或形成环的连边；connect 可成功，但 run 无法给环入口注入初值而失败 | demo_17 |

### 三、真实源码逐段讲解

真实 3.6.0 构造函数保存三个可调参数：`metadata`（必须可序列化）、`max_runs_per_component`（缺省 100，超限抛 `PipelineMaxComponentRuns`）、`connection_type_validation`（缺省 `True`，是否做连边类型校验）；图对象是 `networkx.MultiDiGraph()`。

**`haystack/core/pipeline/base.py · 第 93–117 行`（真实源码）**

```python
    def __init__(
        self,
        metadata: dict[str, Any] | None = None,
        max_runs_per_component: int = 100,
        connection_type_validation: bool = True,
    ) -> None:
        """
        Creates the Pipeline.

        :param metadata:
            Arbitrary dictionary to store metadata about this `Pipeline`. Make sure all the values contained in
            this dictionary can be serialized and deserialized if you wish to save this `Pipeline` to file.
        :param max_runs_per_component:
            How many times the `Pipeline` can run the same Component.
            If this limit is reached a `PipelineMaxComponentRuns` exception is raised.
            If not set defaults to 100 runs per Component.
        :param connection_type_validation: Whether the pipeline will validate the types of the connections.
            Defaults to True.
        """
        self._telemetry_runs = 0
        self._last_telemetry_sent: datetime | None = None
        self.metadata = metadata or {}
        self.graph = networkx.MultiDiGraph()
        self._max_runs_per_component = max_runs_per_component
        self._connection_type_validation = connection_type_validation
```

`add_component` 先经 `_validate_component` 校验：名字必须唯一（同名不同实例抛 `ValueError`），实例必须具备组件契约（无 `__haystack_input__` 等视为非组件，抛 `PipelineValidationError`），同一实例不能已挂在另一条管线名下。校验通过才进图。文档注释明确：组件加入后默认不连边，必须再调 `connect`。

**`haystack/core/pipeline/base.py · 第 418–444 行`（真实源码）**

```python
    def add_component(self, name: str, instance: Component) -> Self:
        """
        Add the given component to the pipeline.

        Components are not connected to anything by default: use `Pipeline.connect()` to connect components together.
        Component names must be unique, and a component instance can only be added to one pipeline at a time.
        Adding the same component instance with the same name more than once is a no-op.

        :param name:
            The name of the component to add.
        :param instance:
            The component instance to add.
        :returns:
            The Pipeline instance.

        :raises ValueError:
            If a different component with the same name already exists.
        :raises PipelineValidationError:
            If the given instance is not a component.
        :raises PipelineError:
            If the component instance is already in this pipeline under another name or is in another pipeline.
        """
        if not self._validate_component(name, instance):
            return self

        self._add_component_to_graph(name, instance)
        return self
```

`connect` 的解析与查找顺序：先用 `parse_connect_string` 拆出发送 / 接收组件与端口名；自连抛 `PipelineConnectError`；两个组件节点分别查表，查不到抛 `ValueError(f"Component named {name} not found in the pipeline.")`；发送方无任何输出端口时提示检查 output_types；端口名显式给出但查不到时，错误信息列出该组件全部可用端口与类型。

**`haystack/core/pipeline/base.py · 第 635–668 行`（真实源码）**

```python
        # Edges may be named explicitly by passing 'node_name.edge_name' to connect().
        sender_component_name, sender_socket_name = parse_connect_string(sender)
        receiver_component_name, receiver_socket_name = parse_connect_string(receiver)

        if sender_component_name == receiver_component_name:
            raise PipelineConnectError("Connecting a Component to itself is not supported.")

        # Get the nodes data.
        try:
            sender_sockets = self.graph.nodes[sender_component_name]["output_sockets"]
        except KeyError as exc:
            raise ValueError(f"Component named {sender_component_name} not found in the pipeline.") from exc
        try:
            receiver_sockets = self.graph.nodes[receiver_component_name]["input_sockets"]
        except KeyError as exc:
            raise ValueError(f"Component named {receiver_component_name} not found in the pipeline.") from exc

        if not sender_sockets:
            raise PipelineConnectError(
                f"'{sender_component_name}' does not have any output connections. "
                f"Please check that the output types of '{sender_component_name}.run' are set, "
                f"for example by using the '@component.output_types' decorator."
            )

        # If the name of either socket is given, get the socket
        sender_socket: OutputSocket | None = None
        if sender_socket_name:
            sender_socket = sender_sockets.get(sender_socket_name)
            if not sender_socket:
                raise PipelineConnectError(
                    f"'{sender}' does not exist. "
                    f"Output connections of {sender_component_name} are: "
                    + ", ".join([f"{name} (type {_type_name(socket.type)})" for name, socket in sender_sockets.items()])
                )
```

mini 侧图结构用保序字典 `_nodes`（实例 + 输入 / 输出 Sockets）与保序列表 `_edges` 实现，校验口径与真实对齐。

**`mini_haystack/pipeline.py · 第 81–104 行`（mini 内核）**

```python
    def add_component(self, name: str, instance: Any) -> "Pipeline":
        if not isinstance(name, str) or not name:
            raise ValueError("Component name must be a non-empty string.")
        if name in self._nodes:
            if self._nodes[name]["instance"] is instance:
                return self  # 同名同实例：no-op（真实行为）
            raise ValueError(f"Component name {name} already exists.")
        if not hasattr(instance, "run") or not hasattr(instance, "__haystack_input__"):
            raise ValueError(
                f"'{type(instance).__name__}' doesn't seem to be a component. Is it decorated with @component?"
            )
        owner = getattr(instance, "__haystack_added_to_pipeline__", None)
        if owner is not None and owner is not self:
            raise PipelineError(
                f"Component '{name}' is already added to another pipeline. "
                "A component instance can only be used in one pipeline at a time."
            )
        instance.__haystack_added_to_pipeline__ = self
        self._nodes[name] = {
            "instance": instance,
            "input_sockets": instance.__haystack_input__,
            "output_sockets": instance.__haystack_output__,
        }
        return self
```

mini `connect` 同样先拆字符串、查节点、查端口；类型兼容由 `types_are_compatible` 判定，`connection_type_validation=False` 时跳过。候选端口多于一个且名字匹配不唯一时，要求显式写出连边端口，避免歧义。

**`mini_haystack/pipeline.py · 第 137–161 行`（mini 内核）**

```python
    def connect(self, sender: str, receiver: str) -> "Pipeline":
        sender_name, sender_socket_name = _parse_connect_string(sender)
        receiver_name, receiver_socket_name = _parse_connect_string(receiver)
        if sender_name == receiver_name:
            raise PipelineConnectError("Connecting a Component to itself is not supported.")
        if sender_name not in self._nodes:
            raise ValueError(f"Component named {sender_name} not found in the pipeline.")
        if receiver_name not in self._nodes:
            raise ValueError(f"Component named {receiver_name} not found in the pipeline.")
        sender_sockets: Sockets = self._nodes[sender_name]["output_sockets"]
        receiver_sockets: Sockets = self._nodes[receiver_name]["input_sockets"]
        if not sender_sockets:
            raise PipelineConnectError(
                f"'{sender_name}' does not have any output connections. "
                f"Please check that the output types of '{sender_name}.run' are set, "
                f"for example by using the '@component.output_types' decorator."
            )
        if sender_socket_name is not None:
            sender_socket = sender_sockets.get(sender_socket_name)
            if sender_socket is None:
                raise PipelineConnectError(
                    f"'{sender_name}.{sender_socket_name}' does not exist. "
                    f"Output connections of {sender_name} are: "
                    + ", ".join(f"{n} (type {_type_name(s.type)})" for n, s in sender_sockets.items())
                )
```

`connect` 的校验顺序与失败类型对照如下：

| 步骤 | 校验内容 | 失败异常 |
|---|---|---|
| 1 | 解析 `组件名.端口名` 连边字符串 | 字符串格式无法解析时按字面端口处理 |
| 2 | 发送 / 接收组件都在图中 | 组件不存在抛 `ValueError` |
| 3 | 发送方存在输出端口 | 无输出端口抛 `PipelineConnectError`，提示补 output_types |
| 4 | 显式给出的端口名在对端 Sockets 中存在 | 端口不存在抛 `PipelineConnectError`，并列出现有端口 |
| 5 | 发送端口与接收端口类型兼容 | 不兼容抛 `PipelineConnectError` |
| 6 | 普通端口被第二个上游占用 | 非 list 抛 `PipelineConnectError`；list 类型提升为变体 |

设计取舍上，连边校验放在建图期而不是 run 期：类型不兼容、端口拼错这类静态问题在搭管线时就暴露，避免运行到一半才炸。变体提升只对 list 类型生效：普通端口（非 list）被第二个上游连入时直接报“只能接受单连接”。反馈环（demo_17）是边界情况：图结构层面环能连出来，但 run 时环的入口 socket 已被上游占用、无法注入初值，最终在执行期失败；正确做法是把循环封进组件内部，或用 SuperComponent / Agent 内部迭代替代管线层反馈边。

### 四、动手验证

**案例 1：`demo_16_pipeline_graph.py`**——建图、连边与类型校验。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_16
```

快照关键输出：

- 6 组件 5 连线（BM25 + 向量 + RRF + PromptBuilder + MockChatGenerator）；`inputs()` 含各组件未连线输入端口；`outputs()` 只列叶子 `['emb', 'gen']`；全部输出端口（含已连出的）: `['bm25', 'dense', 'emb', 'gen', 'joiner', 'prompt']`
- 连线 repr 示例：`emb.embedding -> dense.query_embedding (list[float])`、`bm25.documents -> joiner.documents (list[Document])`、`prompt.prompt -> gen.messages (list[ChatMessage])`
- 类型校验：`list[Document] → list[ChatMessage]`（bm25.documents 不能连 gen.messages）抛 `PipelineConnectError: Cannot connect 'bm25.documents' with 'gen.messages': their declared input and ...`；不存在的组件抛 `ValueError: Component named nope not found in the pipeline.`；不存在的端口抛 `PipelineConnectError: 'prompt.nope' does not exist. Output connections of prompt are: prompt (type l...`
- 错误路径：重复 `add_component` 同名抛 `ValueError: Component name bm25 already exists.`；同一普通端口被两个上游连抛 `PipelineConnectError: Cannot connect 'bm25.documents' with 'dense.query_embedding': their declared input and o...`

**案例 2：`demo_17_loop_condition.py`**——反馈环边界。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_17
```

快照关键输出：mini 反馈环 connect 成功（每个 socket 只有一个上游，环是能连出来的）；run 试图给环注入初值时抛 `ValueError: Input 'router.count' is already connected to ['add_one'] and cannot be set directly in Pipeline.`；真实侧反馈环同样 connect 成功、run 才炸，文案为 `ValueError: Component 'router' cannot accept multiple inputs to 'count'. It is already connected to component 'add_one', and it can ...`。

**改一改练习**：

1. 故意把 `prompt.prompt` 连到 `gen.messages`，观察类型校验报错；再改成连到合法端口，确认图建成功。
2. 给一个 list 类型端口连第二个上游，验证变体提升后两条上游的值都被汇总进下游列表。

### 五、自测题与答案

1. `PipelineBase` 内部用什么图结构存组件与连线？
答：`networkx.MultiDiGraph()`，有向多重图，边数据携带 from_socket 与 to_socket；mini 侧用保序字典 `_nodes` 与保序列表 `_edges` 等价实现。

2. `connect` 时组件节点不存在与端口不存在，分别抛什么异常？
答：组件不存在抛 `ValueError(f"Component named {name} not found in the pipeline.")`；端口不存在抛 `PipelineConnectError`，错误信息列出该组件可用端口与类型。

3. 什么情况下 list 类型输入端口会被提升为变体端口？
答：同一 list[T] 端口被第二个上游连入时，管线自动提升为延迟变体，汇总上游列表；非 list 普通端口被第二个上游连入时直接报错，只能接受单连接。

4. 反馈环为什么 connect 成功却在 run 阶段失败？
答：图结构层面环可以连出来；但 run 时环的入口 socket 已被环内上游占用，无法从外部注入初值，执行期抛 `ValueError`（已连线输入不能直传）。循环应封进组件内部，或由 SuperComponent / Agent 内部迭代承担。

5. `connection_type_validation=False` 关闭的是什么校验？
答：关闭 `connect` 阶段的发送 / 接收端口类型兼容校验；关闭后类型不匹配的连边也能建进图，但执行期类型错误不再由建图期拦截。

## 第 7 章 调度与执行：run 的输入输出规则

### 一、本章目标与前置

本章讲管线 `run` 的调度与输入输出契约。学完本章后，你应当能：说清就绪队列 + 拓扑序的调度模型；必填输入、已连线输入、未消费输入三类输入错误的异常类型与文案；组件异常如何被包成 `PipelineRuntimeError` 且根因留在 `__cause__`；组件返回非 dict 的失败路径；叶子输出与 `include_outputs_from` 的区别；未声明输出键在执行期的行为。

前置知识：第 6 章图与连边；第 5 章端口必填 / 默认值语义；第 4 章上下文账本直觉。案例对应 demo_16、demo_13。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| run(data, include_outputs_from) | 同步调度入口：`data` 按 `组件名.端口名` 提供输入；`include_outputs_from` 显式要求返回中间组件输出 | `haystack.core.pipeline.pipeline` |
| 就绪队列 | 按拓扑序维护的待执行组件队列；组件所有必填端口满足（或有默认值）即入队 | `Pipeline._run_impl` |
| 叶子输出 | 至少有一个输出端口没有下游接收的组件，其输出默认进入管线返回值 | `Pipeline.outputs` |
| include_outputs_from | 显式列入返回值的组件名集合；不在叶子集合内的中间组件输出也可被要求返回 | `Pipeline.run` 参数 |
| PipelineRuntimeError | 运行期错误：输入不完整、有未消费输入、组件抛异常、返回非 dict 等；组件根因挂在 `__cause__` | `haystack.core.errors` |
| 未消费输入 | run 结束后 pending 中仍残留、没有任何组件取用的输入；残留即抛 `PipelineRuntimeError` | `Pipeline._run_impl` |

### 三、真实源码逐段讲解

真实 `Pipeline.run` 的签名：`data` 为输入字典，`include_outputs_from` 为需要额外返回输出的组件名集合；同步阻塞调用，异步场景走 `run_async`。返回值是按组件名分组的输出字典。

**`haystack/core/pipeline/pipeline.py · 第 200–208 行`（真实源码）**

```python
    def run(  # noqa: PLR0915, PLR0912, C901
        self,
        data: dict[str, Any],
        include_outputs_from: set[str] | None = None,
        *,
        break_point: Breakpoint | None = None,
        pipeline_snapshot: PipelineSnapshot | None = None,
        snapshot_callback: SnapshotCallback | None = None,
    ) -> dict[str, Any]:
```

`inputs()` 与 `outputs()` 是 run 契约的查询接口：缺省只返回未连线的输入 / 输出端口；必填性按 `socket.is_mandatory and not socket.senders` 计算——已有上游的必填变体端口不再要求外部输入；非必填端口附带 `default_value`。

**`haystack/core/pipeline/base.py · 第 869–896 行`（真实源码）**

```python
    def inputs(self, include_components_with_connected_inputs: bool = False) -> dict[str, dict[str, Any]]:
        """
        Returns a dictionary containing the inputs of a pipeline.

        Each key in the dictionary corresponds to a component name, and its value is another dictionary that describes
        the input sockets of that component, including their types and whether they are optional.

        :param include_components_with_connected_inputs:
            If `False`, only components that have disconnected input edges are
            included in the output.
        :returns:
            A dictionary where each key is a pipeline component name and each value is a dictionary of
            inputs sockets of that component.
        """
        inputs: dict[str, dict[str, Any]] = {}
        for component_name, data in find_pipeline_inputs(self.graph, include_components_with_connected_inputs).items():
            sockets_description = {}
            for socket in data:
                # Variadic mandatory sockets with existing connections don't require user input, so treat them as
                # optional.
                is_mandatory = socket.is_mandatory and not socket.senders
                sockets_description[socket.name] = {"type": socket.type, "is_mandatory": is_mandatory}
                if not socket.is_mandatory:
                    sockets_description[socket.name]["default_value"] = socket.default_value

            if sockets_description:
                inputs[component_name] = sockets_description
        return inputs
```

mini 侧执行骨架：先把 `data` 拆成按组件分组的输入；已连线端口收到直传值抛 `ValueError`；拓扑序排好后逐个入队。叶子判定按“至少一个输出端口无下游”，与真实侧 socket 级判定一致（如 `MockTextEmbedder.meta` 未连线，该组件仍是叶子）。

**`mini_haystack/pipeline.py · 第 465–496 行`（mini 内核）**

```python
    def _run_impl(
        self,
        data: dict[str, Any] | None = None,
        include_outputs_from: set[str] | list[str] | None = None,
    ) -> dict[str, dict[str, Any]]:
        if not self._nodes:
            raise PipelineRuntimeError("Pipeline is empty: add at least one component before running.")
        include = set(include_outputs_from or ())
        unknown = include - set(self._nodes)
        if unknown:
            raise ValueError(f"include_outputs_from contains unknown component names: {sorted(unknown)}")
        provided = self._convert_inputs(data)
        pending: dict[str, dict[str, list[Any]]] = defaultdict(lambda: defaultdict(list))
        for comp, sock_map in provided.items():
            for sock, value in sock_map.items():
                socket = self._nodes[comp]["input_sockets"].get(sock)
                if socket.senders:
                    raise ValueError(
                        f"Input '{comp}.{sock}' is already connected to {socket.senders} and cannot be "
                        "set directly in Pipeline.run()."
                    )
                pending[comp][sock].append(value)

        rank = self._topological_rank()
        insertion = {name: i for i, name in enumerate(self._nodes)}
        visits: dict[str, int] = defaultdict(int)
        results: dict[str, dict[str, Any]] = {}
        # 叶子 = 至少有一个输出端口没有任何下游（真实侧按 socket 级判定，如 MockTextEmbedder.meta 未连线 → 仍是叶子）
        leaf_names = {
            name for name, node in self._nodes.items()
            if any(not s.receivers for s in node["output_sockets"].values())
        }
```

执行期的结果收集与残留校验：组件输出只在“是叶子或被 include_outputs_from 点名”时进入返回值；未声明的输出键打 warning 且不转发下游。队列跑完若没有任何组件执行（全部被必填输入阻塞），抛 `PipelineRuntimeError` 并列出疑似阻塞组件；结束后 pending 仍有残留输入，抛 `PipelineRuntimeError` 列出未消费项。组件自身抛异常被包成 `PipelineRuntimeError`，根因通过 `raise ... from e` 挂在 `__cause__`。

**`mini_haystack/pipeline.py · 第 586–610 行`（mini 内核）**

```python
            if name in leaf_names or name in include:
                results[name] = out
            for key, value in out.items():
                if key not in node["output_sockets"]:
                    continue
                for edge in self._edges:
                    if edge["sender"] == name and edge["from_socket"].name == key:
                        receiver = edge["receiver"]
                        receiver_sock = edge["to_socket"].name
                        pending[receiver][receiver_sock].append(value)
                        if is_ready(receiver) and receiver not in queued:
                            queue.append(receiver)
                            queued.add(receiver)
        if not ran_any:
            blocked = [
                n for n, node in self._nodes.items()
                if any(
                    not pending[n].get(s) and sock.default_value is EMPTY and not sock.is_variadic
                    for s, sock in node["input_sockets"].items()
                )
            ]
            raise PipelineRuntimeError(
                "Pipeline didn't run any component: no component had all its mandatory inputs satisfied. "
                f"Possibly blocked components: {blocked}"
            )
```

输入输出规则汇总如下表：

| 规则 | 行为 | 异常 / 位置 |
|---|---|---|
| 必填端口既无上游值也无默认值 | 组件不入队；全程无组件可跑则阻塞报错 | `PipelineRuntimeError`（blocked 列表） |
| 已连线端口在 run 里直传值 | 拒绝直传 | `ValueError: Input 'x.y' is already connected to [...] and cannot be set directly in Pipeline.run().` |
| run 提供了无人消费的输入 | 结束后残留校验报错 | `PipelineRuntimeError: ... inputs were not consumed` |
| 组件抛异常 | 包成运行期错误，根因在 `__cause__` | `PipelineRuntimeError: Error in component 'name' (Type). ...` |
| 组件返回非 dict | 判为非法输出 | `PipelineRuntimeError: Component 'x' returned ..., but Pipeline.run() requires a dict.` |
| 中间组件输出 | 默认不返回，需 `include_outputs_from` 点名 | 叶子输出除外 |

设计取舍：默认只返回叶子，避免中间大对象（长文档列表、中间向量）污染返回值；需要调试中间结果时用 `include_outputs_from` 显式索取，而不是全局全量回传。demo_13 的上下文账本是另一种工程规则：检索回来的候选先按相关分排序，再按字符 / 词数预算选文，放不下就整篇丢弃或截断末篇，拼 Prompt 前做硬上限检测。

### 四、动手验证

**案例 1：`demo_16_pipeline_graph.py`**——run 输入输出与 include_outputs_from。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_16
```

快照关键输出：

- 返回顶层键（叶子输出 + 显式 include）: `['emb', 'gen']`；`gen.replies[0]` 文本: `铜价按季度调价联动 50%。`
- 连接端口未显式回传时看不到 joiner 输出: `True`；`include_outputs_from` 后多出的键: `['bm25', 'joiner']`；joiner 输出文档 id: `['doc::d_pred', 'doc::d_harness', 'doc::d_alum']`
- 错误路径：run 未消费输入（多给一个没人接的 documents）抛 `ValueError: Input 'prompt.documents' is already connected to ['joiner'] and cannot be set directly i...`；缺必填输入抛 `PipelineRuntimeError: Error in component 'prompt' (ChatPromptBuilder). Missing required input variables in Cha...`；组件名写错抛 `ValueError: Pipeline run input 'nope' does not match any component input socket (or is already conne...`；端口名写错抛 `ValueError: Input 'nope' not found in component 'bm25'.`

**案例 2：`demo_13_context_budget.py`**——选文账本与截断降级。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_13
```

快照关键输出：候选按相关分排序，总字符 `278`，预算 `120` 字符；策略 A（按相关分贪心选到预算耗尽）入选 `[('doc::d_harness', 58), ('doc::d_pred', 59)]`，已用 `117` / 预算 `120`，利用率 `98%`，丢弃 `['doc::d_quote', 'doc::d_bom', 'doc::d_alum']`；策略 B（截断高相关文档而非整篇丢弃）入选 `[('doc::d_harness', 58), ('doc::d_pred', 59), ('doc::d_quote', 3)]`，利用率 `100%`；Prompt 字符数 `149`，正文 context `126`，模板固定开销 `23`，未超硬上限；超限降级动作为去掉 1 篇尾部文档直到 `len(prompt) <= hard_limit`。

**改一改练习**：

1. 在 demo_16 管线里把 `joiner` 加进 `include_outputs_from`，对比返回值键集合变化；再故意给已连线的 `bm25.query` 传值，观察 `ValueError` 文案。
2. 把预算从 120 字符压到 60，分别观察策略 A 丢文档与策略 B 截断末篇的结果差异。

### 五、自测题与答案

1. `include_outputs_from` 解决什么问题？不指定时返回哪些组件的输出？
答：显式要求返回非叶子的中间组件输出；不指定时默认只返回叶子组件（至少一个输出端口无下游）的输出。

2. 已连线的输入端口为什么不能在 run 里直传值？
答：该端口的值由上游组件输出供给；run 直传会与上游输入冲突，管线拒绝并抛 `ValueError`，说明端口已被连到哪个上游组件。

3. 组件内部抛出的异常，管线如何包装？根因如何保留？
答：包成 `PipelineRuntimeError`（文案含组件名与类型），原始异常通过 `raise ... from e` 挂在新异常的 `__cause__` 上，可回溯根因。

4. run 结束后 pending 里仍有未取用的输入，管线如何处理？
答：判定为未消费输入，抛 `PipelineRuntimeError`，列出残留的组件与端口；这类问题通常是连边缺失或输入名写错。

5. 为什么默认不把中间组件的大对象（长文档列表、中间向量）放进返回值？
答：避免中间产物污染返回值、增加序列化与内存开销；需要调试中间结果时用 `include_outputs_from` 显式点名索取。

## 第 8 章 序列化：to_dict / dumps / loads

### 一、本章目标与前置

本章讲管线的字典与 YAML 往返。学完本章后，你应当能：列出 `to_dict` 的五个顶层键；说清 `dumps` / `dump` / `loads` / `load` 的分工；解释 `allowed_modules` 白名单与 `unsafe` 口径；讲清真实侧 shared index 与 mini 侧“序列化不写文档”的差异；定位四类反序列化错误（坏 YAML、未知组件类型、断端口、缺必填 init 参数）。

前置知识：第 5 章组件序列化与 `__main__` 白名单；第 6 章图与连边；Python 字典 / YAML 序列化常识。案例对应 demo_22。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| to_dict | 管线序列化为字典：metadata / max_runs_per_component / components / connections / connection_type_validation 五键 | `PipelineBase.to_dict` |
| dumps / dump | 把字典经 Marshaller（缺省 YAML）序列化为文本 / 写入文件流 | `PipelineBase.dumps` |
| loads / load | 从文本 / 文件流反序列化；`allowed_modules` 追加可信模块，`unsafe=True` 绕过白名单 | `PipelineBase.loads` |
| allowed_modules | 反序列化时允许导入的模块模式；默认仅信任 haystack / haystack_integrations / haystack_experimental / builtins / typing / collections | `loads` 参数 |
| shared index | 真实 `InMemoryDocumentStore` `shared=True` 时跨实例共享进程全局索引，索引 UUID 写进 YAML，loads 后新旧 store 共用同一索引 | `document_store` |
| component_to_dict | 组件序列化入口：反射 init 参数收集同名属性，type 为全限定名 | `core.serialization` |

### 三、真实源码逐段讲解

真实 `to_dict` 逐节点调 `component_to_dict` 收集组件信封；边按“同一接收端口的连边顺序”排序（variadic 端口接收输入的顺序）；`connections` 落成 `{sender: "组件.端口", receiver: "组件.端口"}` 列表。五键固定为 metadata、max_runs_per_component、components、connections、connection_type_validation。

**`haystack/core/pipeline/base.py · 第 152–190 行`（真实源码）**

```python
    def to_dict(self) -> dict[str, Any]:
        """
        Serializes the pipeline to a dictionary.

        This is meant to be an intermediate representation but it can be also used to save a pipeline to file.

        :returns:
            Dictionary with serialized data.
        """
        components = {}
        for name, instance in self.graph.nodes(data="instance"):
            components[name] = component_to_dict(instance, name)

        edges = list(self.graph.edges.data())
        # graph.edges lists connections by sender, so connections into the same socket are put back in the order they
        # were made: that order is the order in which a variadic socket receives its inputs
        slots_by_socket: dict[tuple[str, str], list[int]] = {}
        for index, (_, receiver, edge_data) in enumerate(edges):
            slots_by_socket.setdefault((receiver, edge_data["to_socket"].name), []).append(index)
        for slots in slots_by_socket.values():
            in_connection_order = sorted(
                (edges[slot] for slot in slots),
                key=lambda edge: _connection_index(socket=edge[2]["to_socket"], sender=edge[0]),
            )
            for slot, edge in zip(slots, in_connection_order, strict=True):
                edges[slot] = edge

        connections = []
        for sender, receiver, edge_data in edges:
            sender_socket = edge_data["from_socket"].name
            receiver_socket = edge_data["to_socket"].name
            connections.append({"sender": f"{sender}.{sender_socket}", "receiver": f"{receiver}.{receiver_socket}"})
        return {
            "metadata": self.metadata,
            "max_runs_per_component": self._max_runs_per_component,
            "components": components,
            "connections": connections,
            "connection_type_validation": self._connection_type_validation,
        }
```

`loads` 从文本反序列化：`allowed_modules` 追加可信模块模式；默认白名单不含 `__main__` 与未知第三方模块；`unsafe=True` 绕过整个白名单，仅在完全信任序列化来源时使用。Marshall 层缺省为 YAML。

**`haystack/core/pipeline/base.py · 第 338–363 行`（真实源码）**

```python
    def loads(
        cls: type[T],
        data: str | bytes | bytearray,
        marshaller: Marshaller = DEFAULT_MARSHALLER,
        callbacks: DeserializationCallbacks | None = None,
        *,
        allowed_modules: list[str] | None = None,
        unsafe: bool = False,
    ) -> T:
        """
        Creates a `Pipeline` object from the string representation passed in the `data` argument.

        :param data:
            The string representation of the pipeline, can be `str`, `bytes` or `bytearray`.
        :param marshaller:
            The Marshaller used to create the string representation. Defaults to `YamlMarshaller`.
        :param callbacks:
            Callbacks to invoke during deserialization.
        :param allowed_modules:
            Additional module patterns whose classes may be imported during deserialization.
            By default, only modules under `haystack`, `haystack_integrations`, `haystack_experimental`,
            `builtins`, `typing`, and `collections` are trusted.
        :param unsafe:
            If `True`, bypass the deserialization allowlist entirely. Only use this when you fully
            trust the source of the serialized data — any class in any importable module can be
            instantiated.
```

mini 侧 `to_dict` 五键与真实一致；组件信封由 `component_to_dict` 生成，连边由 `_edges` 落成 sender / receiver 字符串。

**`mini_haystack/pipeline.py · 第 293–308 行`（mini 内核）**

```python
    def to_dict(self) -> dict[str, Any]:
        components = {name: component_to_dict(node["instance"], name) for name, node in self._nodes.items()}
        connections = [
            {
                "sender": f"{e['sender']}.{e['from_socket'].name}",
                "receiver": f"{e['receiver']}.{e['to_socket'].name}",
            }
            for e in self._edges
        ]
        return {
            "metadata": dict(self.metadata),
            "max_runs_per_component": self._max_runs_per_component,
            "components": components,
            "connections": connections,
            "connection_type_validation": self._connection_type_validation,
        }
```

mini `from_dict` 先重建管线参数，再按 components 字典逐个解析 type：注册表未命中再尝试 `_resolve_type` 导入；type 缺失或类找不到抛 `PipelineError`；最后按 connections 逐条 `connect` 复原边。`loads` 解析 YAML 失败抛 `DeserializationError`；`allowed_modules` / `unsafe` 仅签名对齐，mini 不做白名单校验。

**`mini_haystack/pipeline.py · 第 311–347 行`（mini 内核）**

```python
    def from_dict(cls, data: dict[str, Any]) -> "Pipeline":
        if not isinstance(data, dict):
            raise DeserializationError(f"Pipeline deserialization expects a dictionary, got {type(data).__name__}.")
        pipe = cls(
            metadata=data.get("metadata", {}),
            max_runs_per_component=data.get("max_runs_per_component", 100),
            connection_type_validation=data.get("connection_type_validation", True),
        )
        components_data = data.get("components", {})
        if not isinstance(components_data, dict):
            raise DeserializationError("Pipeline 'components' must be a dictionary.")
        for name, comp_data in components_data.items():
            if "type" not in comp_data:
                raise PipelineError(f"Missing 'type' in component '{name}'")
            from .component import component as _component

            type_name = comp_data["type"]
            comp_cls = _component.registry.get(type_name)
            if comp_cls is None:
                # 尝试导入
                from .serialization import _resolve_type

                comp_cls = _resolve_type(type_name)
            if comp_cls is None:
                raise PipelineError(
                    f"Component '{type_name}' (name: '{name}') not imported. Please check that the package is "
                    "installed and the component path is correct."
                )
            instance = component_from_dict(comp_cls, comp_data, name)
            pipe.add_component(name=name, instance=instance)
        for conn in data.get("connections", []):
            if "sender" not in conn:
                raise PipelineError(f"Missing sender in connection: {conn}")
            if "receiver" not in conn:
                raise PipelineError(f"Missing receiver in connection: {conn}")
            pipe.connect(conn["sender"], conn["receiver"])
        return pipe
```

错误路径对照如下表：

| 错误类别 | 触发条件 | 异常（3.6.0 口径） |
|---|---|---|
| 坏 YAML | 缩进 / 结构非法 | `DeserializationError: Unexpected indentation at line: bad_indent` |
| 未知组件类型 | type 指向不存在的类 / 模块 | 真实 `DeserializationError: Refusing to deserialize a class from module 'no.such' ...`；mini `PipelineError: Component 'no.such.Module' (name: 'bm25') not imported. ...` |
| 断端口 | 连接指向不存在的端口 | `PipelineConnectError: 'prompt.nope' does not exist. Input connections of prompt are: documents (type...` |
| 缺必填 init 参数 | 信封删掉必填构造参数 | `TypeError: PromptBuilder.__init__() missing 1 required positional argument: 'template'` |

shared index 差异（demo_22 实测）：真实侧 `shared=True` 且索引写进 YAML，`loads` 后新旧 store 共用同一内存索引，6 篇文档仍在；mini 侧 `to_dict` 不写 documents，`loads` 后是空库，需要重新灌数据。type 前缀是 parity 中唯一有意保留的 DIFF：mini 为 `mini_haystack.*`，真实为 `haystack.*` 全限定路径。

往返相等性需要注意两点：一是 `__eq__` 按序列化形式比较，连边集合一致即可判等，实例身份不参与比较；二是真实侧 `to_dict` 会按接收端口重排连边顺序，从 YAML 往返后 connections 顺序可能与原管线不同，因此“往返后字典完全相等”在真实侧取决于连边顺序是否稳定（demo_16 实测真实侧往返 `==` 为 False，mini 侧因保序列表往返后为 True）。Marshall 层缺省为 YAML：`dumps` 把 `to_dict` 交给 Marshaller 序列化成文本，`dump` 写文件流；反序列化方向先解析 YAML 成字典，再走 `from_dict` 重建组件与连边。组件信封里的 `init_parameters` 只保存构造期可序列化的配置项，运行期状态（已写入的文档、缓存的向量、计数器）不进信封，这也是 loads 后需要重新灌数据的根因。

白名单口径在面试中值得展开：默认可信模块集合覆盖 `haystack`、`haystack_integrations`、`haystack_experimental`、`builtins`、`typing`、`collections`，业务自定义组件所在模块不在其中，因此信封 type 形如 `__main__.CostFormatter` 时反序列化必须显式追加 `allowed_modules`；`unsafe=True` 会绕过整个白名单，任何可导入模块都能被实例化，只适用于序列化来源完全可信的内网场景。反序列化的四类失败各有层级：YAML 解析失败发生在 Marshall 层，未知类发生在模块导入层，断端口发生在 `connect` 重建连边阶段，缺必填参数发生在组件实例化阶段——排查时按这条链路定位，先看异常类型，再看是哪一层抛出的。

### 四、动手验证

**案例：`demo_22_pipeline_yaml.py`**——两组件管线 YAML 往返与改配置。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_22
```

快照关键输出：

- YAML 顶层键（按 to_dict 键序）: `['metadata', 'max_runs_per_component', 'components', 'connections', 'connection_type_validation']`；components 键: `['bm25', 'prompt']`
- `bm25.type: mini_haystack.retrievers.InMemoryBM25Retriever`；`init_parameters` 键: `['document_store', 'filters', 'top_k', 'scale_score', 'filter_policy']`；`top_k / scale_score / filter_policy: (3, False, 'replace')`；document_store 也展开成信封 `mini_haystack.document_store.InMemoryDocumentStore`
- connections: `[{'sender': 'bm25.documents', 'receiver': 'prompt.documents'}]`
- 往返：mini `to_dict` 往返相等 `True`；loads 回来的 store 文档数（序列化不含文档）`0`；重新灌入文档后 loads 管线 run 的文档 id: `['doc::d_harness', 'doc::d_quote', 'doc::d_pred']`，往返后 run 结果一致
- 手工改 YAML：`top_k: 3 → 1` 后 top 文档: `['doc::d_harness']`；`p_k1.top_k: 1`；Prompt 渲染首行 `问：铜价 线束`，渲染行数 `3`（top_k=1 → 1 条文档）
- 错误路径：坏缩进 `DeserializationError: Unexpected indentation at line: bad_indent`；未知 type `PipelineError: Component 'no.such.Module' (name: 'bm25') not imported. Please check that the ...`；断端口 `PipelineConnectError: 'prompt.nope' does not exist. Input connections of prompt are: documents (type...`；删掉 template 缺必填参数 `TypeError: PromptBuilder.__init__() missing 1 required positional argument: 'template'`
- 真实侧对照：loads 后 store 文档数 `6`（shared=True + index 写进 YAML → 与旧 store 共用同一内存索引）；未知组件类型 `DeserializationError: Refusing to deserialize a class from module 'no.such': the module is n...`

**改一改练习**：

1. 把管线 metadata 加一个 `owner: cost-eng`，dumps 后检查 YAML `metadata` 段；loads 回来断言 metadata 保留。
2. 手工把 `filter_policy` 改成一个拼错的字符串，观察构造期 / 运行期退化行为（对照 FilterPolicy 字符串口径）。

### 五、自测题与答案

1. `Pipeline.to_dict` 的五个顶层键是什么？
答：`metadata`、`max_runs_per_component`、`components`、`connections`、`connection_type_validation`。

2. `loads` 的 `allowed_modules` 与 `unsafe` 分别起什么作用？
答：`allowed_modules` 追加反序列化允许导入的模块模式；`unsafe=True` 绕过整个白名单，仅在完全信任序列化来源时使用。默认白名单不含 `__main__` 与未知第三方模块。

3. 为什么 mini 管线 loads 后文档库是空的，真实侧却可能仍有数据？
答：mini `to_dict` 不写 documents；真实侧 `InMemoryDocumentStore` `shared=True` 时索引 UUID 写进 YAML，loads 后新旧实例共用进程全局内存索引，原 6 篇仍在。

4. 反序列化时连接指向不存在的端口，抛什么异常？
答：`PipelineConnectError`，文案形如 `'prompt.nope' does not exist. Input connections of prompt are: documents (type...`，并列出现有端口。

5. 组件信封里删掉必填构造参数，反序列化时什么时候报错？
答：组件实例化时抛 `TypeError`，文案如 `PromptBuilder.__init__() missing 1 required positional argument: 'template'`。

## 第 9 章 嵌套复用：SuperComponent

### 一、本章目标与前置

本章讲管线嵌套复用的官方机制。学完本章后，你应当能：解释为什么 3.6.0 不能把 `Pipeline` 直接 `add_component`（缺 `__haystack_input__`）；说清 `SuperComponent(pipeline, input_mapping, output_mapping)` 的默认映射规则与显式映射改名；端口冲突（多个组件产出同名端口）如何报错；`run` 如何把 wrapper 输入映射成子管线输入、再把子管线输出映射回 wrapper 输出名。

前置知识：第 5 章组件契约与动态 Sockets；第 6 章管线 inputs / outputs 查询；第 8 章序列化。案例对应 demo_20。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| SuperComponent | 把一条 Pipeline 包装成标准组件的类，支持输入 / 输出端口重映射，可挂进父管线 | `haystack.core.super_component.super_component` |
| input_mapping | wrapper 输入名 → 子管线端口路径列表（`["组件.端口", ...]`）；未给定时按未连线输入端口名分组默认生成 | `SuperComponent.__init__` |
| output_mapping | 子管线输出端口路径 → wrapper 输出名；未给定时按叶子输出默认生成，同名冲突需显式改名 | `SuperComponent.__init__` |
| 端口冲突 | 多个子组件产出同名输出端口，默认映射无法区分，抛冲突错误并要求显式 output_mapping | `_create_output_mapping` |
| 子管线 | 被包装的内层 Pipeline；SuperComponent 属性 `pipeline` 指向它 | `SuperComponent.pipeline` |

### 三、真实源码逐段讲解

真实 `SuperComponent.__init__`：`pipeline is None` 抛 `ValueError("Pipeline must be provided to SuperComponent.")`；未给 `input_mapping` 时按子管线 `inputs()` 生成默认映射，再校验路径存在性并解析输入类型；未给 `output_mapping` 时按叶子输出生成默认映射，校验全部可能输出路径后解析输出类型，最后用 `set_input_type` / `set_output_types` 挂到包装组件上。

**`haystack/core/super_component/super_component.py · 第 36–67 行`（真实源码）**

````python
    def __init__(
        self,
        pipeline: Pipeline,
        input_mapping: dict[str, list[str]] | None = None,
        output_mapping: dict[str, str] | None = None,
    ) -> None:
        """
        Creates a SuperComponent with optional input and output mappings.

        :param pipeline: The pipeline instance to be wrapped
        :param input_mapping: A dictionary mapping component input names to pipeline input socket paths.
            If not provided, a default input mapping will be created based on all pipeline inputs.
            Example:
            ```python
            input_mapping={
                "query": ["retriever.query", "prompt_builder.query"],
            }
            ```
        :param output_mapping: A dictionary mapping pipeline output socket paths to component output names.
            If not provided, a default output mapping will be created based on all pipeline outputs.
            Example:
            ```python
            output_mapping={
                "retriever.documents": "documents",
                "generator.replies": "replies",
            }
            ```
        :raises InvalidMappingError: Raised if any mapping is invalid or type conflicts occur
        :raises ValueError: Raised if no pipeline is provided
        """
        if pipeline is None:
            raise ValueError("Pipeline must be provided to SuperComponent.")
````

`run` 三步：过滤掉默认占位输入，按 `input_mapping` 把子管线输入映射成 `{组件: {端口: 值}}`；`include_outputs_from` 取 output_mapping 路径对应的组件名；跑子管线后按 `output_mapping` 把输出映射回 wrapper 输出名。

**`haystack/core/super_component/super_component.py · 第 123–141 行`（真实源码）**

```python
    def run(self, **kwargs: Any) -> dict[str, Any]:
        """
        Runs the wrapped pipeline with the provided inputs.

        Steps:
        1. Maps the inputs from kwargs to pipeline component inputs
        2. Runs the pipeline
        3. Maps the pipeline outputs to the SuperComponent's outputs

        :param kwargs: Keyword arguments matching the SuperComponent's input names
        :returns:
            Dictionary containing the SuperComponent's output values
        """
        # `is not`, not `!=`: numpy/pandas/torch override `__ne__` element-wise and would crash here.
        filtered_inputs = {param: value for param, value in kwargs.items() if value is not _delegate_default}
        pipeline_inputs = self._map_explicit_inputs(input_mapping=self.input_mapping, inputs=filtered_inputs)
        include_outputs_from = self._get_include_outputs_from()
        pipeline_outputs = self.pipeline.run(data=pipeline_inputs, include_outputs_from=include_outputs_from)
        return self._map_explicit_outputs(pipeline_outputs, self.output_mapping)
```

mini 侧默认输入映射遍历子管线节点，跳过已有上游的端口，按端口名分组；路径校验逐段检查组件存在、输入端口存在。

**`mini_haystack/super_component.py · 第 33–64 行`（mini 内核）**

```python
    def __init__(
        self,
        pipeline: Pipeline,
        input_mapping: dict[str, list[str]] | None = None,
        output_mapping: dict[str, str] | None = None,
    ) -> None:
        if pipeline is None:
            raise ValueError("Pipeline must be provided to SuperComponent.")
        if not isinstance(pipeline, Pipeline):
            raise ValueError("pipeline must be a Pipeline instance.")
        self.pipeline = pipeline

        # —— 输入映射 ——
        if input_mapping is None:
            resolved_in: dict[str, list[str]] = {}
            for comp, node in pipeline._nodes.items():
                for sname, sock in node["input_sockets"].items():
                    if sock.senders:
                        continue
                    resolved_in.setdefault(sname, []).append(f"{comp}.{sname}")
        else:
            resolved_in = dict(input_mapping)
        for wrapper_name, paths in resolved_in.items():
            if not isinstance(paths, list):
                raise ValueError(f"Input mapping values must be lists of socket paths, got {type(paths).__name__} for '{wrapper_name}'.")
            for path in paths:
                comp, sock = _split_path(path)
                if comp not in pipeline._nodes:
                    raise ValueError(f"Component '{comp}' not found among pipeline inputs.")
                if sock not in pipeline._nodes[comp]["input_sockets"]:
                    raise ValueError(f"Input socket '{sock}' not found in component '{comp}'.")
        self.input_mapping = resolved_in
```

mini 输出映射默认遍历子管线叶子输出，同名端口冲突即抛 `ValueError` 要求显式 mapping；`run` 反向映射：wrapper 输入按路径下发到子管线组件，子管线返回值按路径收回 wrapper 输出名。

**`mini_haystack/super_component.py · 第 125–140 行`（mini 内核）**

```python
    def run(self, **kwargs: Any) -> dict[str, Any]:
        pipeline_inputs: dict[str, dict[str, Any]] = {}
        for wrapper_name, paths in self.input_mapping.items():
            if wrapper_name not in kwargs:
                continue
            for path in paths:
                comp, sock = _split_path(path)
                pipeline_inputs.setdefault(comp, {})[sock] = kwargs[wrapper_name]
        include = {_split_path(path)[0] for path in self.output_mapping}
        raw = self.pipeline.run(data=pipeline_inputs, include_outputs_from=include)
        outputs: dict[str, Any] = {}
        for path, wrapper_name in self.output_mapping.items():
            comp, sock = _split_path(path)
            if comp in raw and sock in raw[comp]:
                outputs[wrapper_name] = raw[comp][sock]
        return outputs
```

两类映射的规则对照如下：

| 映射方向 | 缺省生成规则 | 冲突处理 | 示例 |
|---|---|---|---|
| input_mapping | 遍历子管线未连线输入端口，按端口名分组，同名端口映射到同一 wrapper 输入 | 路径指向不存在的组件 / 端口抛 `ValueError` | `{"query": ["r.query", "prompt.query"]}` |
| output_mapping | 取子管线叶子输出，路径直接映射为同名 wrapper 输出 | 多组件同名输出端口冲突，抛错并要求显式改名 | `{"r.documents": "documents"}` |
| 显式改名 | 由调用方给出 wrapper 输入 / 输出名 | 路径不存在抛 `ValueError` | 输入 `q`、输出 `docs` |

映射在构造期完成解析：输入类型从子端口类型继承，输出类型同理；挂到 wrapper 的 `__haystack_input__` / `__haystack_output__` 后，父管线看到的就是一套标准 Sockets。运行期 `run` 不做类型二次转换，只做键名下发与收回，因此子管线内部的端口增减不会自动传导到 wrapper 外层，需要重新构造 SuperComponent 或更新映射。生命周期上，SuperComponent 的 `warm_up` / `close` 直接委托给内层子管线传播；序列化时信封保存子管线的 `to_dict` 与两份映射，反序列化先重建子管线再包装回组件。嵌套层级不受限制：父管线里的 SuperComponent 内部还可以再挂 SuperComponent，但每一层都要显式维护自己那一层的端口映射，避免内层端口变化直接穿透到外层。

设计取舍上，SuperComponent 而不是“管线套管线”作为嵌套机制，是因为管线不是组件：它没有 `__haystack_input__` / `__haystack_output__` Sockets，无法被父管线的连边校验调度。包装一层后，子管线的端口被收敛成 wrapper 自己的输入 / 输出 Sockets，父管线看到的仍是标准组件。错误路径汇总：`pipeline=None` 抛 `ValueError`；input_mapping 指向不存在的组件 / 端口抛 `ValueError`；output_mapping 路径不存在抛 `ValueError`；真实侧对映射类型冲突有 `InvalidMappingError` 细分，mini 统一抛 `ValueError`。

### 四、动手验证

**案例：`demo_20_nested_multi_index.py`**——SuperComponent 包装检索子管线。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_20
```

快照关键输出：

- 直接 `add_component(Pipeline)`：mini 抛 `ValueError: 'Pipeline' doesn't seem to be a component. Is it decorated with @compo...`；真实侧抛 `AttributeError: 'Pipeline' object has no attribute '__haystack_input__'`
- 默认映射：`input_mapping: {'query': ['r.query'], 'filters': ['r.filters'], 'top_k': ['r.top_k'], 'scale_score': ['r.scale_score']}`；`output_mapping: {'r.documents': 'documents'}`；包装组件输入端口 `['filters', 'query', 'scale_score', 'top_k']`，输出端口 `['documents']`
- 直接调用 `wrapper.run(query='铜价 线束')`: `['doc::d_harness', 'doc::d_quote', 'doc::d_pred']`；父管线顶层输出键（叶子）: `['joiner']`；joiner.documents 文档数 `4`，前 3 个 id: `['doc::d_harness', 'doc::d_alum', 'doc::d_quote']`
- 显式映射：输入改名 `q`、输出改名 `docs` 后端口 `(['q'], ['docs'])`；`w2.run(q='铝件 吊装')`: `['doc::d_logi', 'doc::d_alum']`
- 错误路径：input_mapping 指向不存在 socket `ValueError: Input socket 'nope' not found in component 'bm25'.`；指向不存在组件 `ValueError: Component 'ghost' not found among pipeline inputs.`；output_mapping 指向不存在 socket `ValueError: Output socket 'nope' not found in component 'bm25'.`；`pipeline=None` `ValueError: Pipeline must be provided to SuperComponent.`

**改一改练习**：

1. 把子管线输出改成两个检索器各出一路文档，观察默认输出映射的同名冲突报错，再用显式 `output_mapping` 改名解决。
2. 给 SuperComponent 加一个构造期默认值（如 `top_k=5`），验证 wrapper 输入缺省时子端口取默认值。

### 五、自测题与答案

1. 3.6.0 为什么不能把 `Pipeline` 直接加进父管线？
答：管线不是组件，没有 `__haystack_input__` / `__haystack_output__` Sockets；真实侧 `add_component(Pipeline)` 抛 `AttributeError: 'Pipeline' object has no attribute '__haystack_input__'`，mini 抛非组件 `ValueError`。

2. SuperComponent 默认输入映射是怎么生成的？
答：取子管线所有未连线的输入端口，按端口名分组，同名端口出现在多个组件时同一个 wrapper 输入同时喂给这些组件，路径记为 `组件.端口`。

3. 多个子组件产出同名输出端口时，默认映射会发生什么？
答：无法区分而抛端口冲突错误，要求提供显式 `output_mapping` 把各路径改成不同 wrapper 输出名。

4. SuperComponent.run 的三步分别是什么？
答：把 wrapper 输入按 input_mapping 映射成子管线输入；跑子管线（include_outputs_from 取输出映射路径对应组件）；按 output_mapping 把子管线输出映射回 wrapper 输出名。

5. SuperComponent 与直接嵌套 Pipeline 的本质区别是什么？
答：SuperComponent 把子管线端口收敛成标准组件 Sockets，通过连边校验被父管线调度；直接嵌套的 Pipeline 不具备组件契约，无法参与父管线的图校验与调度。

## 第 10 章 条件分支与路由

### 一、本章目标与前置

本章讲两套路由组件：基于元数据规则分桶的 `MetadataRouter` 与基于 Jinja 条件求值的 `ConditionalRouter`。学完本章后，你应当能：说明 MetadataRouter 规则表结构、`unmatched` 保留桶、“一条文档进入所有匹配桶”的语义；说明 ConditionalRouter 路由表项结构（condition / output / output_name / output_type）、按顺序取第一条命中、`output_passthrough` 直通；讲清无命中抛 `NoRouteSelectedException`，在管线中被包成 `PipelineRuntimeError`；理解“未连线输出仍算叶子”对管线 outputs 的影响。

前置知识：第 3 章过滤器 DSL；第 5 章组件输出端口；第 7 章叶子输出与调度。案例对应 demo_10。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| MetadataRouter | 按 meta 过滤器规则把文档分到输出桶的路由器；不匹配任何规则的进 `unmatched` 桶 | `haystack.components.routers.metadata_router` |
| ConditionalRouter | 按路由表顺序逐条求值 Jinja 条件，第一条命中即把 `output` 送到 `output_name` 端口 | `haystack.components.routers.conditional_router` |
| NoRouteSelectedException | 所有条件均不命中时抛出的路由异常；管线执行期包装为 `PipelineRuntimeError` | `conditional_router` |
| RouteConditionException | 条件表达式解析 / 求值出错时抛出 | `conditional_router` |
| output_passthrough | 直通模式：`output` 是输入变量名，不经 Jinja 渲染直接从 kwargs 取回 | `ConditionalRouter` 路由项 |
| unmatched | MetadataRouter 保留桶名；规则表不能占用该名字，否则抛 `ValueError` | `MetadataRouter` |

### 三、真实源码逐段讲解

真实 MetadataRouter 构造期校验：规则表含保留名 `unmatched` 抛 `ValueError`；规则缺 `operator` 抛非法过滤器语法错误。`output_type` 缺省 `list[Document]`，也可声明 ByteStream 列表。

**`haystack/components/routers/metadata_router.py · 第 108–119 行`（真实源码）**

```python
        if "unmatched" in rules:
            raise ValueError("The rule name 'unmatched' is reserved for documents that do not match any rule.")

        self.rules = rules
        self.output_type = output_type
        self.strict_datetime_comparison = strict_datetime_comparison
        for rule in self.rules.values():
            if "operator" not in rule:
                raise ValueError(
                    "Invalid filter syntax. See https://docs.haystack.deepset.ai/docs/metadata-filtering for details."
                )
        component.set_output_types(self, unmatched=self.output_type, **dict.fromkeys(rules, self.output_type))
```

`run` 逐篇文档遍历全部规则：命中即加入对应桶并标记已匹配；一篇文档可同时进入多个匹配桶；全部规则都不匹配才进 `unmatched`。输出字典键为规则名 + `unmatched`。

**`haystack/components/routers/metadata_router.py · 第 133–150 行`（真实源码）**

```python
        unmatched: list[Document] | list[ByteStream] = []
        output: dict[str, list[Document] | list[ByteStream]] = {edge: [] for edge in self.rules}

        for doc_or_bytestream in documents:
            current_obj_matched = False
            for edge, rule in self.rules.items():
                if document_matches_filter(
                    filters=rule, document=doc_or_bytestream, strict_datetime_comparison=self.strict_datetime_comparison
                ):
                    # we need to ignore the arg-type here because the underlying
                    # filter methods use type Union[Document, ByteStream]
                    output[edge].append(doc_or_bytestream)  # type: ignore[arg-type]
                    current_obj_matched = True

            if not current_obj_matched:
                unmatched.append(doc_or_bytestream)  # type: ignore[arg-type]

        output["unmatched"] = unmatched
```

ConditionalRouter 的 `run` 按路由表顺序求值：条件经 Jinja 渲染后（非 unsafe 时 `ast.literal_eval` 转布尔）为真即处理输出；输出可单值或列表，与 output_type / output_name 一一对应；`output_passthrough` 直接从 kwargs 取变量。条件求值异常包成 `RouteConditionException`。

**`haystack/components/routers/conditional_router.py · 第 425–457 行`（真实源码）**

```python
        for route in self.routes:
            # Separate try so all condition errors, including ValueError, raise RouteConditionException.
            try:
                t = self._env.from_string(route["condition"])
                rendered = t.render(**kwargs)
                if not self._unsafe:
                    rendered = ast.literal_eval(rendered)
            except Exception as e:
                msg = f"Error evaluating condition for route '{route}': {e}"
                raise RouteConditionException(msg) from e
            if not rendered:
                continue

            try:
                # Handle multiple outputs
                outputs = route["output"] if isinstance(route["output"], list) else [route["output"]]
                output_types = (
                    route["output_type"] if isinstance(route["output_type"], list) else [route["output_type"]]
                )
                output_names = (
                    route["output_name"] if isinstance(route["output_name"], list) else [route["output_name"]]
                )
                output_passthrough = route.get("output_passthrough", False)

                result = {}
                for output, output_type, output_name in zip(outputs, output_types, output_names, strict=True):
                    if output_passthrough:
                        # output is a plain variable name — retrieve directly from kwargs, no Jinja2 processing
                        if output not in kwargs:
                            raise ValueError(  # noqa: TRY301
                                f"Variable '{output}' not found in inputs for passthrough route '{output_name}'. "
                                f"Ensure '{output}' is passed as an input to the router."
                            )
```

所有路由均不命中时，真实侧抛 `NoRouteSelectedException(f"No route fired. Routes: {self.routes}")`；mini 侧文案为 `No route selected for inputs: [...]`。在管线中，该异常属于组件运行期异常，被调度层包成 `PipelineRuntimeError`，根因挂在 `__cause__`。

mini MetadataRouter 与真实同语义：空规则表抛 `ValueError("MetadataRouter requires at least one rule.")`；`unmatched` 保留名抛 `ValueError`；逐桶匹配，全不命中进 unmatched。

**`mini_haystack/routers.py · 第 65–78 行`（mini 内核）**

```python
    def run(self, documents: list[Document]) -> dict[str, Any]:
        """每条文档会进入**所有**匹配的规则桶（不是只进第一条）；一条规则都不匹配才进 ``unmatched``。"""
        result: dict[str, list[Document]] = {name: [] for name in self.rules}
        unmatched: list[Document] = []
        for doc in documents:
            matched_any = False
            for name, rule in self.rules.items():
                if document_matches_filter(rule, doc):
                    result[name].append(doc)
                    matched_any = True
            if not matched_any:
                unmatched.append(doc)
        result["unmatched"] = unmatched
        return result
```

mini ConditionalRouter 的 `run` 同样顺序求值，命中即返回 `{output_name: value}`；passthrough 变量缺失且非可选变量抛 `ComponentError`；全部落空抛 `NoRouteSelectedException`。

**`mini_haystack/routers.py · 第 163–184 行`（mini 内核）**

```python
    def run(self, **kwargs: Any) -> dict[str, Any]:
        for route in self.routes:
            condition = route["condition"]
            try:
                truthy = bool(self._evaluate(condition, kwargs)) if isinstance(condition, str) else bool(condition)
            except RouteConditionException as e:
                raise RouteConditionException(f"Error evaluating condition for route '{route.get('output_name')}': {e}") from e
            except Exception as e:
                raise RouteConditionException(f"Error evaluating condition for route '{route.get('output_name')}': {e}") from e
            if truthy:
                name = route["output_name"]
                if route.get("output_passthrough"):
                    var = route["output"]
                    if var not in kwargs:
                        if var in self.optional_variables:
                            return {name: None}
                        raise ComponentError(f"Route '{name}' uses output_passthrough but '{var}' is not an input.")
                    return {name: kwargs[var]}
                output_expr = route["output"]
                value = self._evaluate(output_expr, kwargs) if isinstance(output_expr, str) else output_expr
                return {name: value}
        raise NoRouteSelectedException(f"No route selected for inputs: {sorted(kwargs)}")
```

两套路由器的定位对照如下：

| 对照点 | MetadataRouter | ConditionalRouter |
|---|---|---|
| 判据 | meta 过滤器规则（复用检索过滤器 DSL） | 路由表逐条 Jinja 条件求值 |
| 分支关系 | 一篇文档可同时进入多个匹配桶 | 互斥选路，第一条命中即返回 |
| 输入 | 文档 / ByteStream 列表 | 条件与输出表达式引用的自由变量 |
| 输出 | 规则名桶 + 保留桶 `unmatched` | 各路由的 `output_name` 端口 |
| 无命中 | 统一进 `unmatched`，不抛异常 | 抛 `NoRouteSelectedException` |
| 典型场景 | 按标签 / 部门 / 年份多索引分发 | 按查询长度、空值、特征走不同处理链路 |

设计取舍：MetadataRouter 适合“按 meta 标签多桶分发”（一篇文档可同时属于多桶），ConditionalRouter 适合“按查询特征 / 变量值互斥选路”（一条输入只走第一条命中分支）。叶子判定上，路由器某个输出端口没连线时，该组件仍可能算叶子（demo_10 实测 router 因 `empty_query` 输出未连线而保留在叶子列表），因此父管线返回值里仍可能看到路由器自身输出。

### 四、动手验证

**案例：`demo_10_routing_branch.py`**——两套路由与无命中。

运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_10
```

快照关键输出：

- MetadataRouter 输出端口（rules 名 + unmatched）: `['wire', 'purchase', 'y2026', 'unmatched']`；分桶结果: `{'wire': ['doc::d_harness'], 'purchase': ['doc::d_harness', 'doc::d_quote', 'doc::d_logi'], 'y2026': ['doc::d_harness', 'doc::d_bom', 'doc::d_quote', 'doc::d_pred'], 'unmatched': ['doc::d_alum', 'doc::d_other']}`；每条文档进入所有匹配桶（d_harness 同时在 3 个桶）: `True`
- ConditionalRouter 输入端口（模板自由变量）: `['query']`；输出端口: `['long_query', 'short_query', 'empty_query']`；`query='线束铜价联动机制是什么'` → `{'long_query': '线束铜价联动机制是什么'}`；`query='铜价'` → `{'short_query': '铜价'}`；`query=''` → `{'empty_query': '铜价 线束'}`
- 无路由命中：只有 long_query 路由 + 短查询时 `{'__error__': "NoRouteSelectedException: No route selected for inputs: ['query']"}`；管线中表现为 `PipelineRuntimeError`，根因 `NoRouteSelectedException: No route selected for inputs: ['query']`
- 管线分支：默认 outputs（只列叶子）: `['pb_long', 'pb_short', 'router']`；router 仍算叶子，因为它的 `empty_query` 输出没有连线: `True`；长查询 run 顶层键 `['pb_long', 'router']`，命中 `{'prompt': 'LONG|线束铜价联动机制是什么'}`；短查询顶层键 `['pb_short', 'router']`，命中 `{'prompt': 'SHORT|铜价'}`
- 错误路径：空规则表 `ValueError: MetadataRouter requires at least one rule.`；规则名占用 unmatched `ValueError: Rule name 'unmatched' is reserved for documents that match no rule.`；路由缺 output_name `KeyError: 'output_name'`

**改一改练习**：

1. 给 MetadataRouter 再加一个“按 dept 分桶”的规则，观察一篇多标签文档同时落入多桶的行为。
2. 给 ConditionalRouter 增加一条 `query | length < 2` 的短查询路由，调整路由顺序，验证“第一条命中优先”；再构造全部条件落空的输入，观察 `NoRouteSelectedException` 及其管线包装。

### 五、自测题与答案

1. MetadataRouter 中一篇文档能否进入多个桶？不匹配任何规则的文档去哪里？
答：可以，文档进入所有命中的规则桶；一篇都不匹配时进入保留桶 `unmatched`。

2. ConditionalRouter 多条路由同时命中时，输出走哪条？
答：按路由表顺序求值，第一条条件为真的路由命中，其 `output` 送到 `output_name` 端口；后续路由不再求值。

3. 所有路由条件都不命中时抛什么异常？在管线运行中如何被包装？
答：抛 `NoRouteSelectedException`（真实侧文案 `No route fired. Routes: ...`，mini 侧 `No route selected for inputs: ...`）；管线执行期包装为 `PipelineRuntimeError`，根因保留在 `__cause__`。

4. `output_passthrough` 与普通 output 有什么区别？
答：passthrough 模式下 `output` 是输入变量名，不经 Jinja 渲染直接从 kwargs 取回；普通模式 `output` 是 Jinja 表达式，按当前变量求值得到输出值。

5. 为什么路由器未连线的输出端口不影响它被算作叶子？
答：叶子按“至少一个输出端口无下游接收”判定；路由器只要还有输出端口没连线，该组件就仍在叶子集合中，其输出默认进入父管线返回值。

# 第三篇 检索与重排

> 本篇承接第一篇的 Document/存储与第二篇的管线执行，进入 RAG 链路的前半段：候选召回。第 11 章讲两个内存检索器的字段级契约（BM25 与向量），重点拆解 `filter_policy` 默认 REPLACE 的运行期覆盖风险；第 12 章讲 BM25 与 Dense 双路召回后如何用 `DocumentJoiner` 的三种模式融合，给出 RRF k=61 的精确算分；第 13 章讲重排器 `LostInTheMiddleRanker` 的排序策略、`top_k` 与 `word_count_threshold`，以及"分数阈值"为什么不是组件参数；第 14 章讲查询改写与多查询召回的成本、去重与失败兜底；第 15 章讲上下文预算：字符/词数两套口径、截断账本、模板开销与越界降级。本篇所有实测口径来自 `outputs/expected/demo_06/07/08/09/13` 快照与 `tests/test_06_retrieval_stack.py`，真实侧对照 haystack-ai 3.6.0（commit 33e663d）。

## 第 11 章 检索器接口与 BM25

### 一、本章目标与前置

本章目标：掌握 `InMemoryBM25Retriever` 与 `InMemoryEmbeddingRetriever` 的构造参数、输入/输出端口、运行期覆盖规则，以及过滤器在"构造期 vs 运行期"两套口径下的合并语义；能够识别 `filter_policy` 默认 REPLACE 在权限 ACL 场景下的越权风险，并知道传字符串 `"merge"` 会静默退化为 REPLACE 这一隐蔽坑。

前置知识：第一篇的 `Document`、`InMemoryDocumentStore` 与过滤器 DSL（`== in >= and/or/not`）；第二篇的组件契约：输入端口来自 `run` 签名、输出端口来自 `@component.output_types`。本篇用到的两个检索器都只面向 `InMemoryDocumentStore`，真实侧没有连接外部向量数据库的内存检索器。

本章对应 demo：`demo_06_retriever_interface.py`（接口、覆盖、边界与错误路径）、`demo_26_permission_security.py`（filter_policy 越权与字符串退化，作为第 24 章安全主题的检索侧证据，本章先记录其检索口径）。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| BM25 | 词面相关性评分算法，基于词项频率、文档长度与逆文档频率打分；内存 store 默认算法为 BM25L，可选 BM25Okapi / BM25Plus | `document_stores/in_memory/document_store.py` |
| scale_score | 是否把原始相似度压缩到 (0,1)；BM25 走 `expit(score / 8)`，原始分可能为较大正值或 Okapi 负值 | `document_store.bm25_retrieval` |
| filter_policy | 构造期过滤器与运行期过滤器的合并策略：REPLACE 覆盖、MERGE 取 AND 交集 | `document_stores/types/filter_policy.py` |
| REPLACE | 默认策略：运行期 filters 整体替换构造期 filters，运行期为空时才回落到构造期过滤器 | `FilterPolicy.REPLACE` |
| MERGE | 两套过滤器按 AND 合并；同字段命中时比较条件由运行期条件优先，逻辑条件组合不匹配时构造期条件被忽略 | `apply_filter_policy` |
| 输入端口 | 检索器 `run` 签名上的参数：`query`/`query_embedding`、`filters`、`top_k`、`scale_score`（EMB 另有 `return_embedding`） | 组件契约层 |

### 三、真实源码逐段讲解

真实 `InMemoryBM25Retriever` 的构造器先做两项校验：`document_store` 必须是 `InMemoryDocumentStore` 实例，否则抛 `TypeError`；`top_k <= 0` 在构造期直接抛 `ValueError`。其余字段（`filters`、`top_k`、`scale_score`、`filter_policy`）原样保存。注意 `filter_policy` 的类型标注是 `FilterPolicy`，但构造器并不做 `from_str` 归一化——这正是后面"字符串静默退化"的根因。

**`haystack/components/retrievers/in_memory/bm25_retriever.py · 第 41–81 行`（真实源码）**

```python
    def __init__(
        self,
        document_store: InMemoryDocumentStore,
        filters: dict[str, Any] | None = None,
        top_k: int = 10,
        scale_score: bool = False,
        filter_policy: FilterPolicy = FilterPolicy.REPLACE,
    ) -> None:
        """
        Create the InMemoryBM25Retriever component.

        :param document_store:
            An instance of InMemoryDocumentStore where the retriever should search for relevant documents.
        :param filters:
            A dictionary with filters to narrow down the retriever's search space in the document store.
        :param top_k:
            The maximum number of documents to retrieve. Must be greater than 0.
        :param scale_score:
            When `True`, scales the score of retrieved documents to a range of 0 to 1, where 1 means extremely relevant.
            When `False`, uses raw similarity scores.
        :param filter_policy: The filter policy to apply during retrieval.
        Filter policy determines how filters are applied when retrieving documents. You can choose:
        - `REPLACE` (default): Overrides the initialization filters with the filters specified at runtime.
        Use this policy to dynamically change filtering for specific queries.
        - `MERGE`: Combines runtime filters with initialization filters to narrow down the search.
        :raises TypeError: If the document_store is not an instance of InMemoryDocumentStore.
        :raises ValueError:
            If `top_k` is not greater than 0.
        """
        if not isinstance(document_store, InMemoryDocumentStore):
            raise TypeError("document_store must be an instance of InMemoryDocumentStore")

        self.document_store = document_store

        if top_k <= 0:
            raise ValueError(f"top_k must be greater than 0, but got {top_k}")

        self.filters = filters
        self.top_k = top_k
        self.scale_score = scale_score
        self.filter_policy = filter_policy
```

`run` 的执行顺序是：先用 `apply_filter_policy` 把两套过滤器合成最终过滤器；`top_k is None` 时回落构造值，负数抛 `ValueError`；`scale_score is None` 同样回落构造值；最后委托 `document_store.bm25_retrieval` 出结果。返回键只有 `documents`。

**`haystack/components/retrievers/in_memory/bm25_retriever.py · 第 120–156 行`（真实源码）**

```python
    @component.output_types(documents=list[Document])
    def run(
        self,
        query: str,
        filters: dict[str, Any] | None = None,
        top_k: int | None = None,
        scale_score: bool | None = None,
    ) -> dict[str, list[Document]]:
        """
        Run the InMemoryBM25Retriever on the given input data.

        :param query:
            The query string for the Retriever.
        :param filters:
            A dictionary with filters to narrow down the search space when retrieving documents.
        :param top_k:
            The maximum number of documents to return. If 0, no documents are returned.
        :param scale_score:
            When `True`, scales the score of retrieved documents to a range of 0 to 1, where 1 means extremely relevant.
            When `False`, uses raw similarity scores.
        :returns:
            The retrieved documents.

        :raises ValueError:
            If the specified DocumentStore is not found or is not a InMemoryDocumentStore instance,
            or if `top_k` is negative.
        """
        filters = apply_filter_policy(self.filter_policy, self.filters, filters)
        if top_k is None:
            top_k = self.top_k
        if top_k < 0:
            raise ValueError(f"top_k must be greater than or equal to 0, but got {top_k}")
        if scale_score is None:
            scale_score = self.scale_score

        docs = self.document_store.bm25_retrieval(query=query, filters=filters, top_k=top_k, scale_score=scale_score)
        return {"documents": docs}
```

过滤器合并的真正逻辑在 `apply_filter_policy`：只有 `policy == FilterPolicy.MERGE` 且两套过滤器都非空时，才按"比较/逻辑"四种组合分别合并；否则直接返回 `runtime_filters or init_filters`。因为真实 `FilterPolicy` 是普通 `Enum`（不是 `str` 枚举），字符串 `"merge"` 与 `FilterPolicy.MERGE` 比较为 `False`，于是走进 else 分支按 REPLACE 语义返回——这就是快照里"传字符串 'merge' → 实际等同 REPLACE"的机制。

**`haystack/document_stores/types/filter_policy.py · 第 322–365 行`（真实源码）**

```python
def apply_filter_policy(
    filter_policy: FilterPolicy,
    init_filters: dict[str, Any] | None = None,
    runtime_filters: dict[str, Any] | None = None,
    default_logical_operator: Literal["AND", "OR", "NOT"] = "AND",
) -> dict[str, Any] | None:
    """
    Apply the filter policy to the given initial and runtime filters to determine the final set of filters used.

    The function combines or replaces the initial and runtime filters based on the specified filter policy.

    :param filter_policy: The policy to apply when handling the filters. It can be one of the following:
        - `FilterPolicy.REPLACE`: Runtime filters will replace the initial filters.
        - `FilterPolicy.MERGE`: Runtime filters will be merged with the initial filters. If both filters are logical
          filters combined with `AND`, all of their conditions apply (intersection) and a warning is logged when
          they have conditions on the same field. If both are logical filters with the same operator other than
          `AND`, they are nested under an `AND`, so both apply with no precedence. If both are logical filters with
          different operators, the initial filters are ignored and only the runtime filters are used. If one is a
          comparison filter and the other a logical filter, they are combined only when the logical filter's
          operator matches `default_logical_operator`; otherwise the initial filters are ignored. When a comparison
          filter is combined, a runtime condition on a field that is also in the initial filters takes precedence
          over the initial one.
    :param init_filters: The initial filters set during the initialization of the relevant retriever.
    :param runtime_filters: The filters provided at runtime, usually during a query operation execution. These filters
                            can change for each query/retriever run invocation.
    :param default_logical_operator: The default logical operator to use when merging filters (non-legacy filters only).
    :returns: A dictionary containing the resulting filters based on the provided policy.
    """
    if filter_policy == FilterPolicy.MERGE and runtime_filters and init_filters:
        # now we merge filters
        if is_comparison_filter(init_filters) and is_comparison_filter(runtime_filters):
            return combine_two_comparison_filters(init_filters, runtime_filters, default_logical_operator)
        if is_comparison_filter(init_filters) and is_logical_filter(runtime_filters):
            return combine_init_comparison_and_runtime_logical_filters(
                init_filters, runtime_filters, default_logical_operator
            )
        if is_logical_filter(init_filters) and is_comparison_filter(runtime_filters):
            return combine_runtime_comparison_and_init_logical_filters(
                runtime_filters, init_filters, default_logical_operator
            )
        if is_logical_filter(init_filters) and is_logical_filter(runtime_filters):
            return combine_two_logical_filters(init_filters, runtime_filters)

    return runtime_filters or init_filters
```

落到内存 store 的 `bm25_retrieval`：空 query 抛 `ValueError: Query should be a non-empty string`；候选为空时记录一条 info 日志并返回 `[]`，不抛错；词表为空（所有文档 content 为空）时全部记 0.0 避免除零；BM25L / BM25Plus 会丢弃 `score <= 0` 的文档，只有 BM25Okapi 保留有意义的负分；`scale_score=True` 时再套 `expit(score / BM25_SCALING_FACTOR)`，其中 `BM25_SCALING_FACTOR = 8`。

mini_haystack 的 `_BaseRetriever` 把两个检索器的公共构造逻辑收拢：同样先校验 store 类型与 `top_k > 0`，同样原样保存 `filter_policy`（注释里明确记录了与真实一致的"字符串退化为 REPLACE"行为）。`_resolve` 完成过滤器合并与 `top_k`/`scale_score` 的回落。

**`mini_haystack/retrievers.py · 第 22–48 行`（mini 内核）**

```python
class _BaseRetriever:
    def __init__(
        self,
        document_store: InMemoryDocumentStore,
        filters: dict[str, Any] | None = None,
        top_k: int = 10,
        scale_score: bool = False,
        filter_policy: FilterPolicy | str = FilterPolicy.REPLACE,
    ) -> None:
        if not isinstance(document_store, InMemoryDocumentStore):
            raise TypeError("document_store must be an instance of InMemoryDocumentStore")
        if top_k <= 0:
            raise ValueError(f"top_k must be greater than 0, but got {top_k}")
        self.document_store = document_store
        self.filters = filters
        self.top_k = top_k
        self.scale_score = scale_score
        # 与真实 haystack 3.6.0 一致：原样保存，不做 from_str 归一化。传字符串 "merge" 会静默退化成 REPLACE。
        self.filter_policy = filter_policy

    def _resolve(self, filters: dict[str, Any] | None, top_k: int | None, scale_score: bool | None) -> tuple[dict[str, Any] | None, int, bool]:
        resolved_filters = apply_filter_policy(self.filter_policy, self.filters, filters)
        resolved_top_k = top_k if top_k is not None else self.top_k
        if resolved_top_k < 0:
            raise ValueError(f"top_k must be greater than or equal to 0, but got {resolved_top_k}")
        resolved_scale = scale_score if scale_score is not None else self.scale_score
        return resolved_filters, resolved_top_k, resolved_scale
```

BM25 检索器的 `run` 在 mini 侧先校验 `query` 是字符串，再走 `_resolve`，调用 store 的 `bm25_retrieval`，返回 `{"documents": ...}`。

**`mini_haystack/retrievers.py · 第 83–95 行`（mini 内核）**

```python
    @component.output_types(documents=list[Document])
    def run(
        self,
        query: str,
        filters: dict[str, Any] | None = None,
        top_k: int | None = None,
        scale_score: bool | None = None,
    ) -> dict[str, Any]:
        if not isinstance(query, str):
            raise ValueError("query should be a string")
        filters, top_k, scale_score = self._resolve(filters, top_k, scale_score)
        documents = self.document_store.bm25_retrieval(query=query, filters=filters, top_k=top_k, scale_score=scale_score)
        return {"documents": documents}
```

**字段级契约对照**：

| 维度 | 真实 3.6.0 | mini_haystack | 说明 |
|---|---|---|---|
| BM25 默认 `top_k` | 10 | 10 | 构造期 `top_k <= 0` 抛错 |
| BM25 默认 `scale_score` | False | False | True 时 expit 压缩 |
| 默认 `filter_policy` | `FilterPolicy.REPLACE` | `FilterPolicy.REPLACE` | 字符串输入不归一化 |
| EMB 默认 `return_embedding` | False | False | 检索结果不回带向量 |
| `run(top_k=None)` | 回落构造值 | 回落构造值 | `run(top_k=0)` 返回空列表 |
| 空 store 返回 | `[]` | `[]` | 记日志，不抛错 |

**失败路径与设计取舍**：检索器把"分数计算"下沉给 store，自身只做参数解析与策略合并；这样 BM25 与向量两套打分共用同一套过滤器端口。设计上 `top_k` 在构造期要求严格（>0），在 run 期放宽到 ≥0，便于"只探路不取结果"的场景。权限 ACL 必须在 MERGE 策略下传入构造期过滤器，否则运行期业务条件会把 ACL 整体顶掉——这是第 24 章 demo_26 的 P0 结论，本章在检索侧理解其成因。

### 四、动手验证

demo 文件：`demos/demo_06_retriever_interface.py`。在工程根目录执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_06
```

快照 `outputs/expected/demo_06_retriever_interface.txt` 逐字记录的关键口径：

- 构造默认值：BM25 `top_k / scale_score / filter_policy` 为 `(10, False, 'replace')`；EMB 为 `(10, False, False)`。BM25 输入端口 `['filters', 'query', 'scale_score', 'top_k']`，EMB 输入端口 `['filters', 'query_embedding', 'return_embedding', 'scale_score', 'top_k']`，两侧输出端口都是 `['documents']`。
- 运行期覆盖：构造 `top_k=10` 默认返回 4 条；`run(top_k=2)` 返回 `['doc::d_harness', 'doc::d_quote']`；`scale_score=False` 原始分 `[8.1016, 0.8264]`（BM25 顶分 8.1016），`scale_score=True` 压缩到 `[0.7335, 0.5258]`；`run(top_k=None)` 等价不传，仍用构造值 10。
- 过滤器语义：REPLACE 下运行期 `year==2026` 返回 `['doc::d_harness', 'doc::d_quote', 'doc::d_pred']`；显式 `FilterPolicy.MERGE` 下 `cat==线束 且 year==2026` 只返回 `['doc::d_harness']`；传字符串 `'merge'` 实际等同 REPLACE，返回 `['doc::d_harness', 'doc::d_quote', 'doc::d_pred']`；`filter_policy` 原样保存，类型核对为 `('FilterPolicy', 'str')`。
- 边界与错误：`run(top_k=0)` 返回 `[]`；构造 `top_k=0` 抛 `ValueError: top_k must be greater than 0, but got 0`；构造 `top_k=-1` 同文案；`run(top_k=-1)` 抛 `ValueError: top_k must be greater than or equal to 0, but got -1`；BM25 空 query 抛 `ValueError: Query should be a non-empty string`；EMB 空向量抛 `ValueError: query_embedding should be a non-empty list of floats.`；EMB 维度不匹配抛 `DocumentStoreError: The embedding size of the query should be the same as the embedding si...`；store 类型不对抛 `TypeError: document_store must be an instance of InMemoryDocumentStore`。
- 真实侧对照：REPLACE/MERGE/字符串退化三组结果与 mini 一致；真实侧字符串 `'merge'` 同样退化为 REPLACE；`run(top_k=0)` 返回空列表；EMB top3 同 id 同分。

**改一改练习**：

1. 把 `filter_policy` 显式写成 `FilterPolicy.MERGE`，再在 `run` 里传运行期过滤器，对比 REPLACE 下返回集合的差异，观察同字段条件被哪一套覆盖。
2. 构造一个只写入无 embedding 文档的 store，再跑 EMB 检索器，记录返回空列表而不是报错（对应真实 `No Documents found with embeddings` 告警分支）。

### 五、自测题与答案

1. `InMemoryBM25Retriever` 构造期 `top_k=0` 与 `run(top_k=0)` 行为有何不同？
答：构造期 `top_k=0` 抛 `ValueError: top_k must be greater than 0, but got 0`；`run(top_k=0)` 合法，返回空列表 `[]`。

2. 为什么传字符串 `"merge"` 不会进入 MERGE 合并分支？
答：真实 `FilterPolicy` 是普通 `Enum`，不是 `str` 枚举，`"merge" == FilterPolicy.MERGE` 为 `False`，`apply_filter_policy` 直接走 else 分支按 REPLACE 语义返回 `runtime_filters or init_filters`，静默退化为 REPLACE。

3. `scale_score=True` 时 BM25 分数经过什么变换？默认算法是哪一个？
答：BM25 分数经 `expit(score / 8)` 压缩到 (0,1)；内存 store 默认 `bm25_algorithm="BM25L"`，可选 `BM25Okapi`、`BM25Plus`，mini 支持 BM25L 与 BM25Okapi。

4. 在带 ACL 的检索器上，运行期过滤器顶掉构造期 ACL 会导致什么后果？正确的策略写法是什么？
答：默认 REPLACE 下运行期业务条件整体覆盖构造期 ACL，会返回非授权文档（越权）；应显式使用 `FilterPolicy.MERGE`（传枚举成员，不要传字符串），让 ACL 条件与业务条件按 AND 交集生效。

5. BM25 检索时候选文档为空（空 store）会发生什么？
答：store 的 `bm25_retrieval` 记录一条 "No documents found for BM25 retrieval" 的 info 日志并返回 `[]`，检索器不抛异常。

## 第 12 章 混合检索与结果融合

### 一、本章目标与前置

本章目标：理解为什么 BM25（词面）与 Dense（语义）必须双路召回，以及融合阶段 `DocumentJoiner` 的三种模式（CONCATENATE / MERGE / RECIPROCAL_RANK_FUSION）各自的合并口径；掌握 RRF（Reciprocal Rank Fusion）k=61 的精确公式、权重归一化规则与"只看排名不看原始分"的设计意图。

前置：第 11 章两个检索器的端口与分数口径；第二篇管线里 `Variadic` 变参输入端口——多路检索器的输出可以同时连到 Joiner 的 `documents` 端口。本章对应 demo：`demo_07_hybrid_retrieval.py`；精确算分用例在 `tests/test_06_retrieval_stack.py::TestJoiners`。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| 混合检索 | 词面检索（BM25）与语义检索（向量）并行召回，再融合成一个候选列表，兼顾字面匹配与同义召回 | 检索层组合模式 |
| CONCATENATE | 拼接去重：同一 id 只保留分数最高的副本，不做分数计算 | `DocumentJoiner._concatenate` |
| MERGE | 加权分求和：各路分数按权重加权后累加，权重先做 `w / sum(weights)` 归一化 | `DocumentJoiner._merge` |
| RRF | 倒数排名融合：分数只依赖文档在各路结果中的名次，不依赖原始分，公式 `score = Σ wᵢ·n/(k+rankᵢ) / (n/k)`，k=61 | `utils/misc._reciprocal_rank_fusion` |
| weights | 各路结果的重要性权重；`None` 时等权 `1/n`；MERGE 与 RRF 使用，CONCATENATE 忽略 | `DocumentJoiner.__init__` |
| top_k | 融合后再截断的最大条数；`None` 表示不截断，run 期传入可覆盖构造值 | `DocumentJoiner.run` |

### 三、真实源码逐段讲解

真实 `JoinMode` 枚举包含五种模式：`CONCATENATE`、`MERGE`、`MERGE_EMBEDDINGS`、`RECIPROCAL_RANK_FUSION`、`DISTRIBUTION_BASED_RANK_FUSION`。`from_str` 对未知模式抛 `ValueError: Unknown join mode ...`。mini 省略了 `MERGE_EMBEDDINGS` 与 DBSF。

**`haystack/components/joiners/document_joiner.py · 第 30–54 行`（真实源码）**

```python
class JoinMode(Enum):
    """
    Enum for join mode.
    """

    CONCATENATE = "concatenate"
    MERGE = "merge"
    MERGE_EMBEDDINGS = "merge_embeddings"
    RECIPROCAL_RANK_FUSION = "reciprocal_rank_fusion"
    DISTRIBUTION_BASED_RANK_FUSION = "distribution_based_rank_fusion"

    def __str__(self) -> str:
        return self.value

    @staticmethod
    def from_str(string: str) -> "JoinMode":
        """
        Convert a string to a JoinMode enum.
        """
        enum_map = {e.value: e for e in JoinMode}
        mode = enum_map.get(string)
        if mode is None:
            msg = f"Unknown join mode '{string}'. Supported modes in DocumentJoiner are: {list(enum_map.keys())}"
            raise ValueError(msg)
        return mode
```

构造器把 `join_mode` 映射到对应的合并函数；权重若传入，必须有限且非负、总和非零，再归一化；`top_k` 非空时必须 >0。`run` 先调模式函数得到融合列表，再按分数降序（`score is None` 按负无穷处理），最后按 `top_k` 截断。

**`haystack/components/joiners/document_joiner.py · 第 102–165 行`（真实源码）**

```python
    def __init__(
        self,
        join_mode: str | JoinMode = JoinMode.CONCATENATE,
        weights: list[float] | None = None,
        top_k: int | None = None,
        sort_by_score: bool = True,
    ) -> None:
        """
        Creates a DocumentJoiner component.

        :param join_mode:
            Specifies the join mode to use. Available modes:
            - `concatenate`: Keeps the highest-scored document in case of duplicates.
            - `merge_embeddings`: Combines the `embedding`, `sparse_embedding`, and `multivector_embedding` fields
              of documents with the same ID.
              All other fields, including `content`, `meta`, and `score`, are kept from the first document
              received with that ID.
            - `merge`: Calculates a weighted sum of scores for duplicates and merges them.
            - `reciprocal_rank_fusion`: Merges and assigns scores based on reciprocal rank fusion.
            - `distribution_based_rank_fusion`: Merges and assigns scores based on scores
            distribution in each Retriever. Documents without a score or with a non-finite score are treated as
            having a score of 0.
        :param weights:
            Assign importance to each list of documents to influence how they're joined.
            This parameter is ignored for
            `concatenate`, `merge_embeddings`, or `distribution_based_rank_fusion` join modes.
            Weight for each list of documents must match the number of inputs.
            `weights[i]` applies to the documents from the i-th connection made to `documents`
            with `Pipeline.connect()`.
            Each weight must be a non-negative number.
        :param top_k:
            The maximum number of documents to return. Must be `None` or greater than 0.
        :param sort_by_score:
            If `True`, sorts the documents by score in descending order.
            If a document has no score, it is handled as if its score is -infinity.

        :raises ValueError:
            If `top_k` is not `None` and is less than or equal to 0,
            or if any value in `weights` is negative, NaN, or infinite.
        """
        if top_k is not None and top_k <= 0:
            raise ValueError("top_k must be greater than 0.")
        if isinstance(join_mode, str):
            join_mode = JoinMode.from_str(join_mode)
        join_mode_functions = {
            JoinMode.CONCATENATE: DocumentJoiner._concatenate,
            JoinMode.MERGE: self._merge,
            JoinMode.MERGE_EMBEDDINGS: DocumentJoiner._merge_embeddings,
            JoinMode.RECIPROCAL_RANK_FUSION: self._rrf,
            JoinMode.DISTRIBUTION_BASED_RANK_FUSION: DocumentJoiner._distribution_based_rank_fusion,
        }
        self.join_mode_function = join_mode_functions[join_mode]
        self.join_mode = join_mode
        if weights:
            if any(not isfinite(weight) or weight < 0 for weight in weights):
                raise ValueError("The provided `weights` must be finite and must not be negative.")
            weight_sum = sum(weights)
            if weight_sum == 0:
                raise ValueError("The provided `weights` must not sum to zero.")
            self.weights: list[float] | None = [float(i) / weight_sum for i in weights]
        else:
            self.weights = None
        self.top_k = top_k
        self.sort_by_score = sort_by_score
```

MERGE 模式下，缺失/非有限分数按 0 处理，同一 id 的各路分数乘权重累加，`documents_map` 保留先见到的 Document 副本，最后用 `replace` 写回合并后的分数。

**`haystack/components/joiners/document_joiner.py · 第 221–238 行`（真实源码）**

```python
    def _merge(self, document_lists: list[list[Document]]) -> list[Document]:
        """
        Merge multiple lists of Documents and calculate a weighted sum of the scores of duplicate Documents.
        """
        # This check prevents a division by zero when no documents are passed
        if not document_lists:
            return []

        scores_map: dict = defaultdict(int)
        documents_map = {}
        weights = self.weights if self.weights else [1 / len(document_lists)] * len(document_lists)

        for documents, weight in zip(document_lists, weights, strict=True):
            for doc in documents:
                scores_map[doc.id] += (doc.score if doc.score is not None else 0) * weight
                documents_map[doc.id] = doc

        return [replace(doc, score=scores_map[doc.id]) for doc in documents_map.values()]
```

RRF 的核心在 `utils/misc.py`：`k = 61`（原论文建议 60，Python 列表 0-based，再加 1）；权重缺省等权；每见到一个文档就累加 `(weight · n) / (k + rank)`，最后整体除以 `n / k`，把分数归一到接近 1 的区间。

**`haystack/utils/misc.py · 第 199–212 行`（真实源码）**

```python
    k = 61
    scores_map: dict = defaultdict(int)
    documents_map: dict = {}
    resolved_weights = weights if weights else [1 / len(document_lists)] * len(document_lists)

    for documents, weight in zip(document_lists, resolved_weights, strict=True):
        for rank, doc in enumerate(documents):
            scores_map[doc.id] += (weight * len(document_lists)) / (k + rank)
            documents_map[doc.id] = doc

    for _id in scores_map:
        scores_map[_id] /= len(document_lists) / k

    return [replace(doc, score=scores_map[doc.id]) for doc in documents_map.values()]
```

mini 侧 `_reciprocal_rank_fusion` 与真实逐行对齐：k=61、rank 从 0 开始、累加式与归一化式一致。

**`mini_haystack/joiners.py · 第 37–49 行`（mini 内核）**

```python
def _reciprocal_rank_fusion(document_lists: list[list[Document]], weights: list[float]) -> list[Document]:
    # 与真实 haystack.utils.misc._reciprocal_rank_fusion 逐行对齐：
    # k=61；rank 从 0 开始；scores[doc.id] += (weight * len(lists)) / (k + rank)；最后整体 /= len(lists)/k。
    k = RRF_K
    scores_map: dict[str, float] = defaultdict(float)
    documents_map: dict[str, Document] = {}
    for doc_list, weight in zip(document_lists, weights):
        for rank, doc in enumerate(doc_list):
            scores_map[doc.id] += (weight * len(document_lists)) / (k + rank)
            documents_map[doc.id] = doc
    for _id in scores_map:
        scores_map[_id] /= len(document_lists) / k
    return [replace_document(doc, score=scores_map[doc.id]) for doc in documents_map.values()]
```

mini `run` 的输入 `documents` 是 `Variadic[list[Document]]`：先剔除 `None` 项，weights 缺省等权，权重数与路数不一致抛 `ValueError`，再按模式分派，最后统一降序并截断。

**`mini_haystack/joiners.py · 第 109–132 行`（mini 内核）**

```python
    @component.output_types(documents=list[Document])
    def run(self, documents: Variadic[list[Document]], top_k: int | None = None) -> dict[str, Any]:
        """documents: 多路上游（Variadic），每个上游输出 ``list[Document]``。"""
        document_lists = [d for d in documents if d is not None]
        top_k = top_k if top_k is not None else self.top_k
        if top_k is not None and top_k < 0:
            raise ValueError(f"top_k must be >= 0, got {top_k}")
        if not document_lists:
            return {"documents": []}
        weights = list(self.weights) if self.weights is not None else [1.0 / len(document_lists)] * len(document_lists)
        if len(weights) != len(document_lists):
            raise ValueError("The number of weights must match the number of document lists.")
        total = sum(weights) or 1.0
        weights = [w / total for w in weights]
        if self.join_mode is JoinMode.CONCATENATE:
            joined = _concatenate(document_lists)
        elif self.join_mode is JoinMode.MERGE:
            joined = _merge(document_lists, weights)
        else:
            joined = _reciprocal_rank_fusion(document_lists, weights)
        joined = sorted(joined, key=_score_of, reverse=True)
        if top_k is not None:
            joined = joined[:top_k]
        return {"documents": joined}
```

**RRF 精确算分（test_06 固定用例）**：两路列表分别为 `[1(0.9), 2(0.4)]` 与 `[2(0.8), 3(0.3)]`，n=2，weights 归一化为 `[0.5, 0.5]`：

| 文档 id | 名次（各路） | RRF 分数 | 计算式 |
|---|---|---|---|
| 2 | 两路都第 1 | 0.991935 | `(0.5·2/62 + 0.5·2/61) / (2/61)` |
| 1 | 仅第 1 路第 1 | 0.5 | `(0.5·2/61) / (2/61)` |
| 3 | 仅第 2 路第 2 | 0.491935 | `(0.5·2/62) / (2/61)` |

**设计取舍**：MERGE 直接加原始分，但 BM25 分（个位数到十位数）与点积分（0.5 上下）量纲不同，直接加权会被某一路的量纲主导；RRF 只比较名次，天然规避量纲问题，代价是丢掉了"同一路内分差大小"的信息。CONCATENATE 最保守，只做去重留优，适合下游还有重排器的链路。

**三种模式的工程边界**：CONCATENATE 把各路文档按顺序拼接，同一 id 保留先见到的副本，分数不取最大值也不加权，只做去重；它不承诺分数可比较，下游必须再经过重排或截断。MERGE 在同一 id 上把各路分数乘权重累加，缺失分数按 0 处理，非有限分数也回落 0，因此只适合同量纲分数；权重必须全部有限、非负且总和非零，否则构造期抛 ValueError，权重传入后会被归一化，各路贡献按比例分配。RRF 输入是各路名次而非分数，权重缺省等权，归一化后分数落在接近 1 的区间；它对召回路数不敏感，多路增量召回也不会把分数拉爆。融合器位于检索器之后、重排器之前：先把双路候选并成一个列表，再交给重排器调整顺序，最后进入上下文预算裁剪。

### 四、动手验证

demo 文件：`demos/demo_07_hybrid_retrieval.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_07
```

快照关键口径：

- 两路召回：BM25 原始分 top3 为 `[('doc::d_harness', 9.391), ('doc::d_quote', 2.4299), ('doc::d_pred', 0.6814)]`；`scale_score=True` 后 `[('doc::d_harness', 0.7638), ('doc::d_quote', 0.5754), ('doc::d_pred', 0.5213)]`；向量 top3 为 `[('doc::d_alum', 0.5003), ('doc::d_pred', 0.5002), ('doc::d_bom', 0.5001)]`；两路 top1 不同（harness vs alum）。
- CONCATENATE：`[('doc::d_harness', 9.391), ('doc::d_quote', 2.4299), ('doc::d_pred', 0.6814), ('doc::d_alum', 0.5003), ('doc::d_bom', 0.5001)]`，同 id 去重留最高分。
- MERGE（`weights=[0.6, 0.4]`）：`[('doc::d_harness', 5.6346), ('doc::d_quote', 1.4579), ('doc::d_pred', 0.6089), ('doc::d_alum', 0.2001), ('doc::d_bom', 0.2001)]`；`top_k=2` 截断为 `['doc::d_harness', 'doc::d_quote']`。
- RRF（k=61）：`[('doc::d_pred', 0.9761), ('doc::d_harness', 0.5), ('doc::d_alum', 0.5)]`；`weights=None` 表示每路等权；单路输入时 RRF 分数为 `[1.0, 0.9839, 0.9683]`。
- 真实侧对照：BM25 top3、向量 top3、三种 joiner 结果与 mini 逐项一致；RRF top1 是两路都进 top2 的 `doc::d_pred`，不是任何一路的 top1。

**改一改练习**：

1. 把 MERGE 的权重改成 `[0.3, 0.7]`，对照 test_06 用例手算 id=2 的加权分，再跑 demo 核对。
2. 故意让两路出现同一个 id 但分数悬殊，观察 CONCATENATE 保留的是高分副本；再换到 RRF，观察该 id 的分数只取决于名次。

### 五、自测题与答案

1. RRF 公式里的常数 k 取多少？为什么不是原论文的 60？
答：k=61；原论文建议 60，Python 列表是 0-based 排名，再加 1 对齐论文的 1-based 名次。

2. `weights=None` 时各路权重是多少？MERGE 的权重在求和前做了什么处理？
答：缺省等权 `1/n`；传入的权重先做 `w / sum(weights)` 归一化，再按路加权累加。

3. 为什么 BM25 分与向量分不适合直接 MERGE 相加？
答：两者量纲不同（BM25 原始分个位数到十位数，点积分在 0.5 上下），直接加权求和会被分数量纲大的一路主导；RRF 只依赖名次，规避了量纲问题。

4. CONCATENATE 模式对重复 id 的处理规则是什么？
答：按 id 分组，保留分数最高的副本（`score is None` 按负无穷处理），不做跨路分数计算；权重参数在该模式下被忽略。

5. RRF 相比 MERGE 丢掉了什么信息？
答：RRF 只比较名次，丢掉了同一路内相邻结果的分差大小；MERGE 保留原始分值但受量纲影响，两者是取舍关系。

## 第 13 章 重排与阈值

### 一、本章目标与前置

本章目标：掌握 `LostInTheMiddleRanker` 的"最高分置首尾、最低分居中"重排策略，理解其背后的 lost-in-the-middle 现象；分清 `top_k` 截断、`word_count_threshold` 词数预算与上层"分数阈值过滤"三个不同概念；知道重排器不改写分数、不丢文档（去重除外）。

前置：第 12 章融合后的相关序；第二篇组件契约。本章对应 demo：`demo_08_ranker_threshold.py`；测试用例在 `tests/test_06_retrieval_stack.py::TestRanker`。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| LostInTheMiddle 效应 | 长上下文里 LLM 更容易利用首尾位置的文档，中段信息利用率下降；重排器把最相关内容放首尾以缓解该效应 | 排序策略层 |
| 插中点规则 | 已有序列 `indices`，下一条文档插入位置 `len(indices)//2 + len(indices)%2`，使后续文档交替落到前半段与后半段 | `LostInTheMiddleRanker.run` |
| top_k | 重排前先保留相关序的前 N 条；构造值可被 run 期 `top_k` 覆盖 | 重排器参数 |
| word_count_threshold | 按原始相关序累计 `len(content.split())`，达到阈值即停止，当前文档整篇计入，之后文档剔除 | 重排器参数 |
| 去重 | 重排前按 id 去重，同一 id 保留分数更高者；`score is None` 按负无穷 | `_deduplicate_documents` |
| 分数阈值 | 按 `score >= 阈值` 过滤候选；Haystack 不提供对应组件，由 Harness 上层用列表推导实现 | 上层策略 |

### 三、真实源码逐段讲解

真实构造器只接收两个参数：`word_count_threshold` 与 `top_k`，两者都必须是正整数（`None` 表示不限）。注意词数口径是 `str.split()` 得到的空白分词，不是模型 token 数——对中文短句会严重低估长度，这一口径在第 15 章还会出现。

**`haystack/components/rankers/lost_in_the_middle.py · 第 40–60 行`（真实源码）**

```python
    def __init__(self, word_count_threshold: int | None = None, top_k: int | None = None) -> None:
        """
        Initialize the LostInTheMiddleRanker.

        :param word_count_threshold:
            The cumulative word count threshold used to select documents before applying the lost-in-the-middle
            reordering. Documents are considered in their original relevance order, after deduplication and `top_k`
            filtering. The document that causes the cumulative word count to reach or exceed the threshold is included
            in full, so the final word count may exceed the threshold. All subsequent documents are excluded.
            Words are counted using `str.split()`, not model tokens.
        :param top_k: The maximum number of documents to return.
        """
        if isinstance(word_count_threshold, int) and word_count_threshold <= 0:
            raise ValueError(
                f"Invalid value for word_count_threshold: {word_count_threshold}. word_count_threshold must be > 0."
            )
        if isinstance(top_k, int) and top_k <= 0:
            raise ValueError(f"top_k must be > 0, but got {top_k}")

        self.word_count_threshold = word_count_threshold
        self.top_k = top_k
```

`run` 的流程：先校验两个参数、空列表直接返回、丢弃 `content is None` 的非文本文档；去重后按 `top_k` 截断；只有一条时原样返回；否则以 `[0]` 为初始序号序列，从第二条开始按插中点规则落位；若设了词数阈值，累计到阈值即 `break`。

**`haystack/components/rankers/lost_in_the_middle.py · 第 94–142 行`（真实源码）**

```python
        if not documents:
            return {"documents": []}

        # Raise an error if any document is not textual
        if any(doc.content is None for doc in documents):
            raise ValueError("Some provided documents are not textual; LostInTheMiddleRanker can process only text.")

        top_k = top_k or self.top_k
        word_count_threshold = word_count_threshold or self.word_count_threshold

        deduplicated_documents = _deduplicate_documents(documents)
        documents_to_reorder = deduplicated_documents[:top_k] if top_k else deduplicated_documents

        # If there's only one document, return it as is
        if len(documents_to_reorder) == 1:
            return {"documents": documents_to_reorder}

        # Initialize word count and indices for the "lost in the middle" order
        word_count = 0
        document_index = list(range(len(documents_to_reorder)))
        lost_in_the_middle_indices = [0]

        # If word count threshold is set and the first document has content, calculate word count for the first document
        if word_count_threshold and documents_to_reorder[0].content:
            word_count = len(documents_to_reorder[0].content.split())

            # If the first document already meets the word count threshold, return it
            if word_count >= word_count_threshold:
                return {"documents": [documents_to_reorder[0]]}

        # Start from the second document and create "lost in the middle" order
        for doc_idx in document_index[1:]:
            # Calculate the index at which the current document should be inserted
            insertion_index = len(lost_in_the_middle_indices) // 2 + len(lost_in_the_middle_indices) % 2

            # Insert the document index at the calculated position
            lost_in_the_middle_indices.insert(insertion_index, doc_idx)

            # If word count threshold is set and the document has content, calculate the total word count
            if word_count_threshold and documents_to_reorder[doc_idx].content:
                word_count += len(documents_to_reorder[doc_idx].content.split())  # type: ignore[union-attr]

                # If the total word count meets the threshold, stop processing further documents
                if word_count >= word_count_threshold:
                    break

        # Documents in the "lost in the middle" order
        ranked_docs = [documents_to_reorder[idx] for idx in lost_in_the_middle_indices]
        return {"documents": ranked_docs}
```

mini 侧 `_deduplicate_documents` 保持首次出现顺序、留高分副本；`run` 的校验、截断、单点短路、插中点与词数累计与真实一致。

**`mini_haystack/rankers.py · 第 71–91 行`（mini 内核）**

```python
        top_k = top_k or self.top_k
        word_count_threshold = word_count_threshold or self.word_count_threshold
        deduplicated = _deduplicate_documents(documents)
        to_reorder = deduplicated[:top_k] if top_k else deduplicated
        if len(to_reorder) == 1:
            return {"documents": to_reorder}
        word_count = 0
        document_index = list(range(len(to_reorder)))
        lost_in_the_middle_indices = [0]
        if word_count_threshold and to_reorder[0].content:
            word_count = len(to_reorder[0].content.split())
            if word_count >= word_count_threshold:
                return {"documents": [to_reorder[0]]}
        for doc_idx in document_index[1:]:
            insertion_index = len(lost_in_the_middle_indices) // 2 + len(lost_in_the_middle_indices) % 2
            lost_in_the_middle_indices.insert(insertion_index, doc_idx)
            if word_count_threshold and to_reorder[doc_idx].content:
                word_count += len(to_reorder[doc_idx].content.split())
                if word_count >= word_count_threshold:
                    break
        return {"documents": [to_reorder[idx] for idx in lost_in_the_middle_indices]}
```

**排序机制对照（4 条相关序 1→2→3→4）**：

| 步骤 | 序列 | 说明 |
|---|---|---|
| 初始 | `[1]` | 最高分固定在首位 |
| 插入 2 | `[1, 2]` | 插入中点 `1//2+1%2=1` |
| 插入 3 | `[1, 3, 2]` | 插入中点 `2//2+2%2=1` |
| 插入 4 | `[1, 3, 4, 2]` | 插入中点 `3//2+3%2=2` |

最终第 1 名在首位、最弱的第 2 名在末段附近，最弱条目落在中段。6 条用例中，最低分文档落在 `len(ids)//2` 的中间位置，最高分保持首位（test_06 `test_lowest_score_in_middle`）。

**失败路径**：`content=None` 抛 `ValueError: Some provided documents are not textual; LostInTheMiddleRanker can process only text.`；构造 `top_k=0` 抛 `ValueError: top_k must be > 0, but got 0`；构造 `word_count_threshold=0` 抛 `ValueError: Invalid value for word_count_threshold: 0. word_count_threshold must be > 0.`；空列表返回 `{'documents': []}`。

**设计取舍**：重排器不做语义打分、不调用模型，只调整顺序，因此可以安全放在融合器之后、PromptBuilder 之前；词数阈值用空白分词而非 tokenizer，是刻意的轻量口径，中文场景必须由上层补真实 token 计数。

**首尾与中段的认知依据**：LostInTheMiddle 排序针对大模型上下文的注意力分布——首尾位置的内容更容易被记住，中段最容易被忽略，因此把最高分条目固定在首位、次高条目放在末段附近，让最弱条目落在中段。`top_k` 在去重之后截断，限制进入后续链路的候选总数；`word_count_threshold` 是累计词数预算，达到阈值就停止插入，超出的条目不参与最终排序。去重时保留先见到的高分副本，重复 id 不会重复占位。注意这个组件没有"分数阈值"参数：低于某一分数直接丢弃候选属于检索器或后续过滤的职责，重排器只负责在给定候选集内调整顺序。排序结果仍按传入的 Document 副本返回，分数不被改写，下游 PromptBuilder 只消费顺序与内容。

### 四、动手验证

demo 文件：`demos/demo_08_ranker_threshold.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_08
```

快照关键口径：

- 输入相关序：`[('doc::d_harness', 0.7638), ('doc::d_quote', 0.5754), ('doc::d_pred', 0.5213), ('doc::d_alum', 0.5177)]`。
- 默认重排后 id 序：`['doc::d_harness', 'doc::d_pred', 'doc::d_alum', 'doc::d_quote']`；分数集合不变，第 1 名仍在首位；插入规则为 `insertion_index = len(indices)//2 + len(indices)%2`。
- `top_k=3` 先截断再重排：`['doc::d_harness', 'doc::d_pred', 'doc::d_quote']`；`run(top_k=4)` 覆盖构造参数得到全部 4 条；输入仅 3 条而 `top_k=10` 时返回 3 条。
- 词数预算：每条文档词数（`content.split`）为 `[('doc::d_harness', 5), ('doc::d_quote', 1), ('doc::d_pred', 4), ('doc::d_alum', 4)]`；`word_count_threshold=5` 选中 `(1, ['doc::d_harness'])`；`=9` 选中 `(3, ['doc::d_harness', 'doc::d_pred', 'doc::d_quote'])`；`=14` 选中全部 4 条。
- 去重：含重复 id（9.9 高分版在后）时结果 `(3, ['doc::d_harness', 'doc::d_pred', 'doc::d_quote'])`，保留的是高分版 `[9.9]`。
- 分数阈值是显式上层过滤：`score >= 0.55` 得到 `[('doc::d_harness', 0.7638), ('doc::d_quote', 0.5754)]`；`>= 0.60` 只剩 `[('doc::d_harness', 0.7638)]`。
- 错误路径：构造 `top_k=0` 抛 `ValueError: top_k must be > 0, but got 0`；构造 `word_count_threshold=0` 抛 `ValueError: Invalid value for word_count_threshold: 0. word_count_threshold must be > 0.`；`run(top_k=-1)` 抛 `ValueError: top_k must be > 0, but got -1`；`content=None` 抛文本类型错误；空列表返回 `{'documents': []}`。真实侧各顺序与阈值结果与 mini 一致。

**改一改练习**：

1. 用 6 条分数递减的文档跑默认重排，验证最低分落在中间位置、最高分仍在首位。
2. 把 `word_count_threshold` 调到略小于第一篇词数，观察"第一篇整篇计入即停止"的语义。

### 五、自测题与答案

1. LostInTheMiddleRanker 的重排目标是什么？
答：把最相关的文档放到上下文首尾、最弱的文档放到中段，缓解长上下文里 LLM 对中段信息利用率下降的 lost-in-the-middle 效应。

2. 重排器会不会改写文档分数或丢弃文档？
答：不改写分数；除按 id 去重（保留高分副本）外不丢文档，只调整相关序。

3. `word_count_threshold` 按什么口径计词数？有什么局限？
答：按 `len(content.split())` 空白分词计数，不是模型 token；中文短句会被严重低估长度，中文场景需要上层按字符或真实 tokenizer 重新计量。

4. "分数阈值过滤"在 Haystack 3.6.0 里由哪个组件完成？
答：没有专用组件；由 Harness 上层用列表推导按 `doc.score >= 阈值` 过滤，重排器只负责排序与词数预算。

5. 达到词数阈值时，导致越界的那一篇会被怎么处理？
答：当前文档整篇计入后停止，后续文档全部剔除，最终词数可能略超阈值；不会把该篇截断。

## 第 14 章 查询改写与多查询

### 一、本章目标与前置

本章目标：理解查询改写（query rewriting / expansion）在 RAG 链路中的位置——位于用户问题之后、检索之前，把口语化、歧义或信息不足的问题改写成更容易命中的关键词集合或多条同义查询；掌握规则式改写与生成式改写两条路径，以及多查询多路召回带来的 token、延迟与去重成本。

前置：第 11 章 BM25 词面召回；第 12 章多路融合（多查询结果最终要经过 Joiner 去重融合）。本章对应 demo：`demo_09_query_rewrite.py`。需要先建立一个口径：Haystack 3.6.0 没有"改写器即管线节点"的通用组件，离线 demo 用 `PromptBuilder + MockChatGenerator(response_fn)` 在 Harness 层拼出改写步骤；真实侧内置的 `QueryExpander` 组件在真实环境中存在，但依赖真实 ChatGenerator。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| 查询改写 | 把原始问题转写成检索友好的关键词串或同义查询，提升召回率 | Harness 层策略 |
| 查询扩展 | 一次性生成多条语义相近的查询，各自检索后融合，即 multi-query retrieval | `QueryExpander` / Harness |
| 同义词替换 | 规则式改写的一种：把口语词映射到领域术语，如"那个东西"→"铜价/线束/报价" | 规则层 |
| 多查询去重 | 多条查询命中同一文档时，由融合器按 id 去重留优，避免重复上下文占预算 | `DocumentJoiner` |
| 改写成本 | 额外一次 Prompt 渲染 + 一次生成器调用；多查询还会放大检索次数与下游 token 占用 | 工程权衡 |
| 回退兜底 | 生成器返回空、JSON 解析失败或改写异常时，回退使用原始查询保证管线可用 | `QueryExpander.run` |

### 三、真实源码逐段讲解

真实 `QueryExpander` 的 `run` 是生成式改写的完整参考实现：先判空 query；`n_expansions` 非正抛错；用内部 `PromptBuilder` 渲染提示词，包成 user 消息交给 ChatGenerator；从回复文本解析 JSON `{"queries": [...]}`；超量截断；若 `include_original_query=True` 再补回原查询。整个主体包在 `try/except` 里，任何异常都记录日志后返回原始查询作为兜底，保证管线不中断。

**`haystack/components/query/query_expander.py · 第 200–263 行`（真实源码）**

```python
    @component.output_types(queries=list[str])
    def run(self, query: str, n_expansions: int | None = None) -> dict[str, list[str]]:
        """
        Expand the input query into multiple semantically similar queries.

        The language of the original query is preserved in the expanded queries.

        :param query: The original query to expand.
        :param n_expansions: Number of additional queries to generate (not including the original).
            If None, uses the value from initialization. Must be a positive integer.
        :return: Dictionary with "queries" key containing the list of expanded queries.
            If include_original_query=True, the original query will be included in addition
            to the n_expansions alternative queries.
        :raises ValueError: If n_expansions is not positive (less than or equal to 0).
        """

        self.warm_up()

        if not isinstance(query, str) or not query.strip():
            logger.warning("Empty query provided to QueryExpander. {fallback}", fallback=self._fallback_message())
            return {"queries": [query] if self.include_original_query and isinstance(query, str) else []}

        response = {"queries": [query] if self.include_original_query else []}

        expansion_count = n_expansions if n_expansions is not None else self.n_expansions
        if expansion_count <= 0:
            raise ValueError("n_expansions must be positive")

        try:
            prompt_result = self._prompt_builder.run(query=query.strip(), n_expansions=expansion_count)
            messages = [ChatMessage.from_user(prompt_result["prompt"])]
            with _trace_chat_generator_run(self.chat_generator, {"messages": messages}) as span:
                generator_result = self.chat_generator.run(messages=messages)
                span.set_content_tag("haystack.component.output", generator_result)

            if not generator_result.get("replies") or len(generator_result["replies"]) == 0:
                logger.warning(
                    "ChatGenerator returned no replies for query: {query}. {fallback}",
                    query=query,
                    fallback=self._fallback_message(),
                )
                return response

            expanded_text = generator_result["replies"][0].text.strip()
            expanded_queries = self._parse_expanded_queries(expanded_text)

            # Limit the number of expanded queries to the requested amount
            if len(expanded_queries) > expansion_count:
                logger.warning(
                    "Generated {generated_count} queries but only {requested_count} were requested. "
                    "Truncating to the first {requested_count} queries. ",
                    generated_count=len(expanded_queries),
                    requested_count=expansion_count,
                )
                expanded_queries = expanded_queries[:expansion_count]

            # Add original query if not already present
            if self.include_original_query:
                expanded_queries_lower = [q.lower() for q in expanded_queries]
                if query.lower() not in expanded_queries_lower:
                    expanded_queries.append(query)

            response["queries"] = expanded_queries
            return response
```

其解析函数 `_parse_expanded_queries` 用 `_parse_dict_from_json` 解析，`queries` 不是 list 或条目非字符串时丢弃并告警；最终按首次出现顺序去重。构造期若模板缺 `query` 或 `n_expansions` 变量只打 warning，不抛错——这是提示词工程层面的弹性设计。

离线 demo 里没有真实生成器，改写由 `MockChatGenerator(response_fn=...)` 承担：`response_fn` 接收消息列表，返回字符串就包成 assistant 消息，返回 ChatMessage 则要求必须是 assistant 角色。mini 侧 `_build_reply` 就是这条路径。

**`mini_haystack/generators.py · 第 141–161 行`（mini 内核）**

```python
    def _build_reply(self, messages: list[ChatMessage], tools: Any) -> ChatMessage | None:
        if self.response_fn is not None:
            raw = self.response_fn(messages, tools) if self._response_fn_wants_tools else self.response_fn(messages)
            if isinstance(raw, str):
                base = ChatMessage.from_assistant(raw)
            elif isinstance(raw, ChatMessage):
                if raw.role != ChatRole.ASSISTANT:
                    raise ValueError(f"'response_fn' must return an assistant ChatMessage, got '{raw.role.value}'.")
                base = raw
            else:
                raise TypeError(f"'response_fn' must return a string or ChatMessage, got {type(raw)}.")
            return self._with_meta(base, self._build_meta(messages, base))
        if self._responses is not None:
            base = self._responses[self._call_count % len(self._responses)]
            self._call_count += 1
        else:
            text = self._echo_text(messages)
            if text is None:
                return None
            base = ChatMessage.from_assistant(text)
        return self._with_meta(base, self._build_meta(messages, base))
```

**两条改写路径对照**：

| 维度 | 规则式改写（demo_09） | 生成式改写（真实 QueryExpander） |
|---|---|---|
| 实现 | 词典/规则把口语词映射到领域术语 | ChatGenerator 按提示词产出关键词或多条查询 |
| 确定性 | 高，离线可复现 | 依赖模型输出，需 JSON 校验与兜底 |
| 多路召回 | 一般单串改写后单次检索 | 多条扩展查询各自检索，再 Joiner 融合 |
| 失败兜底 | 规则不命中时保留原问题 | 解析失败/异常时返回原查询 |
| 成本 | 几乎为零 | 多一次生成调用，多查询放大检索与下游成本 |

**成本与去重**：多查询场景下，每条查询独立走检索器，候选列表数量线性增长；融合阶段必须靠 `DocumentJoiner` 的 CONCATENATE 或 RRF 按 id 去重，否则同一文档会以重复上下文占用第 15 章的上下文预算。改写本身还要保留用户原问题——提示词里同时带上原问题与改写结果，既方便模型对齐意图，也便于回溯改写偏差。

### 四、动手验证

demo 文件：`demos/demo_09_query_rewrite.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_09
```

快照关键口径：

- 改写前：原 query "上个月那个东西涨了多少"，BM25 top3 为 `[('doc::d_harness', 0.6463), ('doc::d_logi', 0.559)]`，命中 2 条。
- 改写步骤：`PromptBuilder` 输入端口 `['history', 'query', 'template', 'template_variables']`；渲染后提示词为 "用户问题：上个月那个东西涨了多少 | 会话历史：（无） | 请把问题改写成 3-6 个检索关键词，只输出关键词："；改写结果 "铜价 涨幅 线束 季度调价 报价"；回复 meta `{'model': 'mock-model', 'finish_reason': 'stop', 'usage': {'prompt_tokens': 5, 'completion_tokens': 5, 'total_tokens': 10}}`。
- 改写后：BM25 top3 为 `[('doc::d_harness', 0.8764), ('doc::d_pred', 0.6367), ('doc::d_quote', 0.5754)]`；改写前后 top1 都是 `doc::d_harness`，命中条数 2 → 3。
- 多轮改写：`ChatPromptBuilder` 组装 system + user，消息角色序列 `['system', 'user']`，消息文本 `['你是检索改写器，只输出关键词。', '上个月那个东西涨了多少']`，生成器收到 2 条消息，输出仍为 "铜价 涨幅 线束 季度调价 报价"。
- 错误路径：缺少 query 抛 `ValueError: Missing required input variables in PromptBuilder: query. Required variables: ['query']. Provided variables: set().`；`template` 非列表抛 `ValueError: template must be a list of ChatMessage objects.`。
- 真实侧对照：PromptBuilder 渲染、MockChatGenerator 改写结果、ChatPromptBuilder 消息、改写前后 BM25 top3 均一致；真实侧回复 meta 键 `['finish_reason', 'index', 'model', 'usage']`。

**改一改练习**：

1. 把规则函数改成返回两条关键词串（模拟 multi-query），分别检索后用 CONCATENATE 融合，观察去重前后的候选条数。
2. 故意让 `response_fn` 返回非 assistant 角色消息，记录 mini 侧抛出的 `ValueError` 文案。

### 五、自测题与答案

1. 查询改写位于 RAG 链路的哪一步？
答：位于用户问题之后、检索之前，把原始问题改写成检索友好的关键词串或多条同义查询，再交给检索器。

2. 真实 `QueryExpander` 在生成器返回空或解析异常时如何保证管线可用？
答：主体包在 try/except 中，异常或空回复时记录日志并返回原始查询（`include_original_query` 控制是否补回原查询），不让错误中断管线。

3. 多查询召回为什么必须配合融合器去重？
答：多条查询会重复命中同一文档，不去重会使同一文档以重复上下文占用上下文预算；CONCATENATE 按 id 留高分副本，RRF 按名次融合，二者都按 id 去重。

4. 规则式改写相比生成式改写的优势与代价是什么？
答：规则式改写确定性高、离线可复现、成本几乎为零；代价是覆盖面受词典限制，无法处理未登录的同义表达；生成式改写召回更广，但依赖模型输出、需要 JSON 校验与兜底，并有额外生成成本。

5. 为什么改写后的提示词里仍要保留用户原问题？
答：保留原问题便于生成器对齐真实意图、回溯改写偏差，也让后续回答能引用用户原话；demo_09 的断言要求 prompt 里包含原始问题字符串。

## 第 15 章 上下文预算

### 一、本章目标与前置

本章目标：掌握 RAG 链路尾部的上下文预算账本——从候选文档到最终 Prompt，如何按字符或词数选文、如何处理"整篇丢弃 vs 截断保留"、如何扣除模板固定开销、如何做越界检测与降级；明确中文场景下 `split()` 词数口径会严重低估长度。

前置：第 11 章相关序与分数、第 13 章重排与 `word_count_threshold`、第 16 章将要展开的 `PromptBuilder` 渲染。本章对应 demo：`demo_13_context_budget.py`。先明确口径：Haystack 3.6.0 没有内置 token 计数器组件（tiktoken 是可选依赖），预算控制是 Harness 层职责；demo 用字符预算 + 词数预算两种口径演示完整账本。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| 字符预算 | 按 `len(content)` 字符数累计的选文上限，中文场景比空白分词更贴近实际长度 | Harness 账本 |
| 词数预算 | 按 `len(content.split())` 空白分词累计的上限；对应 `LostInTheMiddleRanker.word_count_threshold` | 重排器参数 |
| 贪心选文 | 按相关序逐条加入，整篇放得下才纳入，放不下就丢弃（策略 A） | Harness 策略 |
| 截断保留 | 预算不足时把最后一条超长文档截断到剩余长度，尽量用满预算（策略 B） | Harness 策略 |
| 模板开销 | 拼 Prompt 时固定文本（指令词、分隔符、编号）占用的字符数，= Prompt 总长 − 正文 context | PromptBuilder 层 |
| 越界降级 | 超过硬上限时逐篇去掉尾部文档直到 Prompt 长度 ≤ 硬上限 | Harness 兜底 |

### 三、真实源码逐段讲解

真实源码里唯一与"预算选文"直接相关的机制是 `LostInTheMiddleRanker` 的词数累计：按原始相关序累计 `split()` 词数，达到阈值即停止，当前文档整篇计入。它是词数口径的参考实现，但不是通用预算组件。

**`haystack/components/rankers/lost_in_the_middle.py · 第 116–138 行`（真实源码）**

```python
        # If word count threshold is set and the first document has content, calculate word count for the first document
        if word_count_threshold and documents_to_reorder[0].content:
            word_count = len(documents_to_reorder[0].content.split())

            # If the first document already meets the word count threshold, return it
            if word_count >= word_count_threshold:
                return {"documents": [documents_to_reorder[0]]}

        # Start from the second document and create "lost in the middle" order
        for doc_idx in document_index[1:]:
            # Calculate the index at which the current document should be inserted
            insertion_index = len(lost_in_the_middle_indices) // 2 + len(lost_in_the_middle_indices) % 2

            # Insert the document index at the calculated position
            lost_in_the_middle_indices.insert(insertion_index, doc_idx)

            # If word count threshold is set and the document has content, calculate the total word count
            if word_count_threshold and documents_to_reorder[doc_idx].content:
                word_count += len(documents_to_reorder[doc_idx].content.split())  # type: ignore[union-attr]

                # If the total word count meets the threshold, stop processing further documents
                if word_count >= word_count_threshold:
                    break
```

mini 侧同一段逻辑：第一篇文档先计词，已达阈值就直接返回；后续逐条插入并累计，越界即 `break`。

**`mini_haystack/rankers.py · 第 77–90 行`（mini 内核）**

```python
        word_count = 0
        document_index = list(range(len(to_reorder)))
        lost_in_the_middle_indices = [0]
        if word_count_threshold and to_reorder[0].content:
            word_count = len(to_reorder[0].content.split())
            if word_count >= word_count_threshold:
                return {"documents": [to_reorder[0]]}
        for doc_idx in document_index[1:]:
            insertion_index = len(lost_in_the_middle_indices) // 2 + len(lost_in_the_middle_indices) % 2
            lost_in_the_middle_indices.insert(insertion_index, doc_idx)
            if word_count_threshold and to_reorder[doc_idx].content:
                word_count += len(to_reorder[doc_idx].content.split())
                if word_count >= word_count_threshold:
                    break
```

**两套账本的差异**：

| 维度 | 字符预算（策略 A/B） | 词数预算（word_count_threshold） |
|---|---|---|
| 计量 | `len(content)` 字符 | `len(content.split())` 空白词数 |
| 超长文档 | 策略 A 丢弃；策略 B 截断到剩余额度 | 整篇计入，不截断 |
| 停止时机 | 贪心到预算耗尽 | 累计达到阈值即停 |
| 中文适用性 | 较贴近 | 短句被严重低估，需上层改用字符或真实 tokenizer |
| 归属 | Harness 层自实现 | 重排器内置参数 |

**完整账本链路（demo_13）**：先拿 BM25 top_k 候选并记录每条分数与字符数；策略 A 按相关序贪心，整篇放得下才纳入，记录利用率与被丢弃集合；策略 B 在剩余额度内截断最后一条；选文后再过一次 `LostInTheMiddleRanker` 重排（不改变条数与字符总量）；最后拼 Prompt 并做越界检测——Prompt 总长 = 正文 context + 模板固定开销，硬上限 = 预算 + 模板余量，超限就去掉一篇尾部文档复测。

**设计取舍**：策略 A 保证入选文档都是完整片段，但预算利用率可能不满；策略 B 利用率 100%，但截断片段可能丢失语义。生产链路一般以字符/token 为硬预算、保留完整片段优先，截断只作为最后手段。模板开销必须单独记账，否则用候选正文长度直接对比模型上下文窗口会系统性高估可用余量。

### 四、动手验证

demo 文件：`demos/demo_13_context_budget.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_13
```

快照关键口径：

- 候选账本（id / 分数 / 字符数）：`[('doc::d_harness', 0.7638, 58), ('doc::d_pred', 0.655, 59), ('doc::d_quote', 0.5754, 51), ('doc::d_bom', 0.5504, 58), ('doc::d_alum', 0.5177, 52)]`；总字符 278；预算 120 字符（约 60 汉字）。
- 策略 A：入选 `[('doc::d_harness', 58), ('doc::d_pred', 59)]`，已用字符/预算/利用率 `(117, 120, '98%')`；丢弃 `['doc::d_quote', 'doc::d_bom', 'doc::d_alum']`。
- 策略 B：入选 `[('doc::d_harness', 58), ('doc::d_pred', 59), ('doc::d_quote', 3)]`，已用字符/预算 `(120, 120)`，利用率 100% 且至少保留 1 篇完整或半篇。
- 重排后 id 序 `['doc::d_harness', 'doc::d_pred']`，条数与字符总量不变。
- Prompt 账本：Prompt 字符数 149，正文 context 126，模板固定开销 23，未超硬上限；若超限，降级动作为去掉 1 篇尾部文档直到 `len(prompt) <= hard_limit`。
- 词数口径对照：候选总词数（空白切分）19；`word_count_threshold=4` 入选 `['doc::d_harness']`；`=9` 入选 `['doc::d_harness', 'doc::d_pred']`；中文场景 `split()` 严重低估长度，必须按字符或真实 tokenizer 计。真实侧候选序、词数预算选文与 Prompt 渲染与 mini 一致。

**改一改练习**：

1. 把字符预算调到 100，分别跑策略 A 与策略 B，对比入选条数与被截断/丢弃集合。
2. 统计当前模板的固定开销，把硬上限设为"预算 + 模板开销"，验证越界检测不会误判。

### 五、自测题与答案

1. Haystack 3.6.0 是否内置了按真实 token 计数的预算组件？
答：没有；tiktoken 是可选依赖，token 级预算控制是 Harness 层职责，demo 用字符与空白词数两种口径演示账本。

2. 策略 A 与策略 B 在处理超长文档时的区别是什么？
答：策略 A 贪心选文，放不下的整篇丢弃，入选文档都完整；策略 B 把最后一条超长文档截断到剩余额度，尽量用满预算，片段可能不完整。

3. Prompt 长度里的"模板固定开销"指什么？为什么要单独记账？
答：指指令词、分隔符、编号等模板文本占用的字符（Prompt 总长 − 正文 context）；不单独扣除会高估正文可用余量，导致最终 Prompt 越界。

4. 为什么中文场景不宜直接用 `len(content.split())` 作为预算口径？
答：空白分词对中文短句严重低估长度（中文词间多无空格），应改用字符数或真实 tokenizer 计数；`word_count_threshold` 只适合英文/分词友好的语料。

5. 越界后的降级动作是什么？
答：从尾部开始逐篇去掉文档，复测 Prompt 长度直到不超过硬上限；重排不改变条数与字符总量，因此降级只能在选文层做。

# 第四篇 生成与回答

> 本篇进入 RAG 链路的后半段：候选上下文已经选定，接下来要把它组装成模型可消费的提示词、驱动生成器产出回答，并把回答与溯源证据打包成可交付的 `GeneratedAnswer`。第 16 章讲 `PromptBuilder` / `ChatPromptBuilder` 的模板变量、`required_variables` 三种写法与运行期模板热替换陷阱；第 17 章讲 `MockChatGenerator` 的四种回复模式、流式回调、工具调用回复与 meta 字段；第 18 章讲 `AnswerBuilder` 的引用提取、范围展开、越界静默丢弃与体检兜底；第 19 章讲工具抽象：`Tool` / `@tool` / `Toolset` 的字段契约与 3.6.0 不存在 `ToolInvoker` 的口径；第 20 章讲 `Agent` 工具循环的消息序列、工具失败两条策略、超步数行为与真实/mini 口径差；第 21 章讲多轮对话历史与 `ChatMessage` 的 to_dict/from_dict 协议。本篇实测口径来自 `outputs/expected/demo_11/12/14/15/19/18/29` 快照与 `tests/test_07/test_08`，真实侧对照 haystack-ai 3.6.0（commit 33e663d）。

## 第 16 章 PromptBuilder 与 ChatPromptBuilder

### 一、本章目标与前置

本章目标：掌握 `PromptBuilder`（字符串模板）与 `ChatPromptBuilder`（消息列表模板）的端口推断规则、`required_variables` 的三种写法（`"*"` / 显式名单 / `None`）、可选变量缺省为空串的渲染语义；能够识别"运行期换模板不换校验名单"这一热替换陷阱，理解 `template` 与 `template_variables` 两个特殊端口的优先级。

前置：第二篇组件契约（输入端口来自 run 签名、输出端口来自 output_types）；Jinja2 基础语法（`{{ var }}`、`{% for %}`、`{% if %}`）。本章对应 demo：`demo_11_prompt_builder.py`、`demo_29_failure_review.py`（案例 B 模板热替换）。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| PromptBuilder | 用 Jinja2 字符串模板渲染单条提示词文本，输出 `{"prompt": str}` | `components/builders/prompt_builder.py` |
| ChatPromptBuilder | 模板为 `list[ChatMessage]`，逐条渲染文本并保留角色/meta/name，输出 `{"prompt": list[ChatMessage]}` | `components/builders/chat_prompt_builder.py` |
| required_variables | 必填变量名单：`"*"` 表示模板变量全必填；显式名单只要求其中若干；`None` 表示全部可选 | 构造器参数 |
| 模板变量 | Jinja2 模板中出现的未声明变量，初始化时推断为组件输入端口 | `meta.find_undeclared_variables` |
| template 端口 | run 期可整体替换模板字符串；替换后不重算变量名单与校验名单 | `run(template=...)` |
| template_variables | run 期覆盖端口取值的字典；与 kwargs 同名时优先级高于 kwargs | `run(template_variables=...)` |

### 三、真实源码逐段讲解

真实 `PromptBuilder.__init__` 接收 `template`、`required_variables`、`variables`。模板变量优先取 `variables`，否则从模板语法推断；必填集合为 `"*"` 时取全部变量，否则取名单；必填变量端口无默认值，可选变量端口默认空串 `""`。

**`haystack/components/builders/prompt_builder.py · 第 141–201 行`（真实源码）**

```python
    def __init__(
        self,
        template: str,
        required_variables: list[str] | Literal["*"] | None = "*",
        variables: list[str] | None = None,
    ) -> None:
        """
        Constructs a PromptBuilder component.

        :param template:
            A prompt template that uses Jinja2 syntax to add variables. For example:
            `"Summarize this document: {{ documents[0].content }}\\nSummary:"`
            It's used to render the prompt.
            The variables in the default template are input for PromptBuilder and are all required by default.
        :param required_variables: List variables that must be provided as input to PromptBuilder.
            Defaults to `"*"`, which marks every variable found in the prompt as required.
            Pass an explicit list to only require a subset of the variables; any variable not listed becomes
            optional and is replaced with an empty string in the rendered prompt when missing.
            Set to `None` to mark every variable as optional.
        :param variables:
            List input variables to use in prompt templates instead of the ones inferred from the
            `template` parameter. For example, to use more variables during prompt engineering than the ones present
            in the default template, you can provide them here.
        """
        self._template_string = template
        self._variables = variables
        self._required_variables = required_variables
        self.required_variables = required_variables or []
        try:
            # The Jinja2TimeExtension needs an optional dependency to be installed.
            # If it's not available we can do without it and use the PromptBuilder as is.
            self._env = HaystackSandboxedEnvironment(extensions=[Jinja2TimeExtension])
        except ImportError:
            self._env = HaystackSandboxedEnvironment()

        self.template = self._env.from_string(template)

        if not variables:
            assigned_variables, template_variables = _extract_template_variables_and_assignments(
                env=self._env, template=template
            )
            variables = list(template_variables - assigned_variables)

        variables = variables or []
        self.variables = variables

        if len(self.variables) > 0 and required_variables is None:
            logger.warning(
                "PromptBuilder has {length} prompt variables and `required_variables` is explicitly set to `None`. "
                "This treats all prompt variables as optional, which may lead to unintended behavior in "
                "multi-branch pipelines. Only set `required_variables` to `None` if you intentionally want all "
                "variables to be optional.",
                length=len(self.variables),
            )

        # setup inputs
        for var in self.variables:
            if self.required_variables == "*" or var in self.required_variables:
                component.set_input_type(self, var, Any)
            else:
                component.set_input_type(self, var, Any, "")
```

`run` 把 kwargs 与 `template_variables` 合并（后者赢），先做必填校验，再决定用初始化模板还是 run 期新模板渲染，返回 `{"prompt": result}`。

**`haystack/components/builders/prompt_builder.py · 第 214–249 行`（真实源码）**

```python
    @component.output_types(prompt=str)
    def run(
        self, template: str | None = None, template_variables: dict[str, Any] | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """
        Renders the prompt template with the provided variables.

        It applies the template variables to render the final prompt. You can provide variables via pipeline kwargs.
        In order to overwrite the default template, you can set the `template` parameter.
        In order to overwrite pipeline kwargs, you can set the `template_variables` parameter.

        :param template:
            An optional string template to overwrite PromptBuilder's default template. If None, the default template
            provided at initialization is used.
        :param template_variables:
            An optional dictionary of template variables to overwrite the pipeline variables.
        :param kwargs:
            Pipeline variables used for rendering the prompt.

        :returns: A dictionary with the following keys:
            - `prompt`: The updated prompt text after rendering the prompt template.

        :raises ValueError:
            If any of the required template variables is not provided.
        """
        kwargs = kwargs or {}
        template_variables = template_variables or {}
        template_variables_combined = {**kwargs, **template_variables}
        self._validate_variables(set(template_variables_combined.keys()))

        compiled_template = self.template
        if template is not None:
            compiled_template = self._env.from_string(template)

        result = compiled_template.render(template_variables_combined)
        return {"prompt": result}
```

校验函数按 `"*"` 或名单取必填集合，缺变量时抛 `ValueError`，文案包含缺失变量、必填名单与已提供集合。

**`haystack/components/builders/prompt_builder.py · 第 251–270 行`（真实源码）**

```python
    def _validate_variables(self, provided_variables: set[str]) -> None:
        """
        Checks if all the required template variables are provided.

        :param provided_variables:
            A set of provided template variables.
        :raises ValueError:
            If any of the required template variables is not provided.
        """
        if self.required_variables == "*":
            required_variables = sorted(self.variables)
        else:
            required_variables = self.required_variables
        missing_variables = [var for var in required_variables if var not in provided_variables]
        if missing_variables:
            missing_vars_str = ", ".join(missing_variables)
            raise ValueError(
                f"Missing required input variables in PromptBuilder: {missing_vars_str}. "
                f"Required variables: {required_variables}. Provided variables: {provided_variables}."
            )
```

`ChatPromptBuilder` 的外形与 PromptBuilder 对齐：模板是 `ChatMessage` 列表，变量来自每条消息文本的并集，输出消息列表保留角色契约。

**`haystack/components/builders/chat_prompt_builder.py · 第 32–43 行`（真实源码）**

```python
class ChatPromptBuilder:
    """
    Renders a chat prompt from a template using Jinja2 syntax.

    A template can be a list of `ChatMessage` objects, or a special string, as shown in the usage examples.

    It constructs prompts using static or dynamic templates, which you can update for each pipeline run.

    Template variables in the template are required by default. To make any subset of variables optional,
    set `required_variables` to an explicit list of the variables that should remain required; any variable
    not listed becomes optional and defaults to an empty string when missing.
    Set `required_variables` to `None` to mark every variable as optional.
```

mini 侧 `PromptBuilder` 用 `jinja2.meta.find_undeclared_variables` 推断变量，必填端口 `EMPTY`、可选端口默认 `""`，与真实一致。

**`mini_haystack/builders.py · 第 49–74 行`（mini 内核）**

```python
class PromptBuilder:
    def __init__(
        self,
        template: str,
        required_variables: str | list[str] | None = "*",
        variables: list[str] | None = None,
    ) -> None:
        """``variables`` 与真实 3.6.0 一致：是「输入变量名单」（list[str]），不是默认值字典。
        为 None 时从模板里推断；模板外的变量想在管线里显式声明端口时才传它。
        """
        self._template_string = template
        self._variables = variables
        self._required_variables = required_variables
        self.required_variables = required_variables or []
        env = jinja2.Environment()
        self._env = env
        all_vars = meta.find_undeclared_variables(env.parse(template))
        self.variables = list(variables) if variables else sorted(all_vars)
        parsed_input: Sockets = Sockets(self, {}, InputSocket)
        for var in self.variables:
            if self.required_variables == "*" or var in self.required_variables:
                parsed_input[var] = InputSocket(name=var, type=Any, default_value=EMPTY)
            else:
                parsed_input[var] = InputSocket(name=var, type=Any, default_value="")
        self.__haystack_input__ = parsed_input
        self.__haystack_output__ = Sockets(self, {"prompt": OutputSocket(name="prompt", type=str)}, OutputSocket)
```

mini `run` 合并 `template_variables` 后校验，再按模板渲染；`_validate` 的必填取值与错误文案对齐真实。

**`mini_haystack/builders.py · 第 90–103 行`（mini 内核）**

```python
    def _validate(self, provided: set[str]) -> None:
        required = sorted(self.variables) if self.required_variables == "*" else list(self.required_variables)
        missing = [v for v in required if v not in provided]
        if missing:
            raise ValueError(
                f"Missing required input variables in PromptBuilder: {', '.join(missing)}. "
                f"Required variables: {required}. Provided variables: {provided}."
            )

    def run(self, template: str | None = None, template_variables: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
        combined = {**(kwargs or {}), **(template_variables or {})}
        self._validate(set(combined.keys()))
        tpl = self._template_string if template is None else template
        return {"prompt": self._env.from_string(tpl).render(combined)}
```

**`required_variables` 三种写法对照**：

| 写法 | 必填集合 | 缺省行为 | 适用场景 |
|---|---|---|---|
| `"*"`（默认） | 模板推断出的全部变量 | 缺任一必填即抛 ValueError | 提示词变量都应显式提供 |
| `["query", "documents"]` | 名单内变量 | 名单外变量可选，渲染为空串 | 允许历史/上下文等缺省的分支 |
| `None` | 空集合（全部可选） | 不校验必填；仍有一条 warning 提示 | 快速试验、模板高度动态 |

**热替换陷阱（demo_29 案例 B）**：`run(template=新模板)` 只替换编译后的模板字符串，不重算 `variables` 名单，也不更新 `required_variables`。于是旧模板要求的变量仍被校验，新模板引入的变量不在名单里——渲染时为空串。绕法是 `required_variables=None`（不校验），但 `self.variables` 仍是初始化时推断的名单，不会随新模板变化。生产上要换模板应当一并更换 `required_variables`，或直接重建组件。

**优先级**：kwargs 与 `template_variables` 同名时，后者赢（`{**kwargs, **template_variables}`）；模板渲染对未提供的变量按空串处理，不会 KeyError。

**设计取舍**：PromptBuilder 把"模板"与"变量名单"在初始化时固化为组件契约，管线 `connect` 阶段就能按端口做类型校验，而不是等到运行期渲染才发现缺变量；代价就是热替换模板时名单不跟着变，形成上面的陷阱。ChatPromptBuilder 的变量名单是所有消息文本变量的并集，任一消息缺变量都会被纳入必填集合；它保留消息角色而不是把多条消息拼成一段文本，因此下游生成器拿到的是结构化对话，历史轮次与系统约束不会被字符串拼接压平。在生产管线里，多模板场景应通过多个 PromptBuilder 组件或重建组件来切换，而不是依赖运行期换模板字符串。

### 四、动手验证

demo 文件：`demos/demo_11_prompt_builder.py`、`demos/demo_29_failure_review.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_11
.\.venv\Scripts\python.exe demos\run_all.py --check demo_29
```

demo_11 快照关键口径：

- 模板推断变量 `['documents', 'history', 'query', 'template', 'template_variables']`，必填为 `*`；端口默认值中 `documents/history/query` 为 `EMPTY`，`template`/`template_variables` 为 `None`；输出端口 `{'prompt': "<class 'str'>"}`。
- 渲染支持 `for` 循环与 `if` 条件；`history` 为空串时整段"历史："不出现。
- `required_variables` 子集模式：可选变量默认空串，只传 `query + documents` 也能渲染；缺必填 `query` 抛 `ValueError: Missing required input variables in PromptBuilder: query. Required variables: ['query']. Provide...`。
- 运行期覆盖：`run(template=...)` 可换模板；但在 `required_variables=['query']` 的组件上换模板仍按旧名单校验，抛 `ValueError: Missing required input variables in PromptBuilder: documents, history. Required vari...`；kwargs 与 `template_variables` 同名时 `template_variables` 赢。
- ChatPromptBuilder：变量 `['documents', 'query']`，角色序列 `['system', 'user']`，user 消息文本为 TextContent，非 str 契约被保留；序列化 type 为 `mini_haystack.builders.PromptBuilder`，init 键 `['required_variables', 'template', 'variables']`；新模板变量不在名单时渲染为空串（`{'prompt': 'W='}`）。

demo_29 案例 B 快照口径：症状为 `ValueError: Missing required input variables in PromptBuilder: x. Required variables: ['x'...`；修复 1（模板与 required_variables 一起换）输出 "问：铜价"；绕法 `required_variables=None` 时 `run(template=)` 能跑通，但 variables 名单仍是 `['x']`；真实侧 replace-template 文案与 mini 一致，修复后输出 `{'prompt': '问：铜价'}`。

**改一改练习**：

1. 构造一个 `required_variables=["query"]` 的 PromptBuilder，分别在 kwargs 与 `template_variables` 中传同名变量，观察最终取值来自谁。
2. 复现案例 B：初始化模板含变量 `x`，运行期换成只含 `w` 的模板，记录仍报缺 `x` 的错误；再把 `required_variables` 设为 `None` 验证绕过。

### 五、自测题与答案

1. PromptBuilder 的输入端口从哪里来？
答：模板中推断出的未声明变量成为输入端口，再加上 `run` 签名里的 `template` 与 `template_variables` 两个固定端口；输出端口为 `prompt`。

2. `required_variables` 取 `None` 时，变量校验与端口默认值是什么行为？
答：必填集合为空，不校验缺失变量；所有变量视为可选，缺失时渲染为空串；构造器会记录一条 warning 提示全部可选可能在多分支管线中带来意外行为。

3. 为什么 `run(template=...)` 换了模板仍可能报缺旧变量？
答：运行期换模板只替换编译后的模板字符串，不重算 `self.variables` 名单，也不更新 `required_variables`；旧名单上的变量仍被校验，新模板变量不在名单里、渲染为空串。

4. `template_variables` 与普通 kwargs 同名时谁优先？
答：`template_variables` 优先；合并顺序为 `{**kwargs, **template_variables}`，后者覆盖前者。

5. ChatPromptBuilder 与 PromptBuilder 的输出有何不同？
答：PromptBuilder 输出 `{"prompt": str}`；ChatPromptBuilder 输出 `{"prompt": list[ChatMessage]}`，逐条渲染消息文本并保留角色、meta 与 name 契约。

## 第 17 章 生成器与 MockChatGenerator

### 一、本章目标与前置

本章目标：掌握 `MockChatGenerator` 的四种回复模式（固定 / 列表轮转 / `response_fn` 动态 / 默认回显）、`run` 的消息归一化与流式回调路径、带 `tool_calls` 的回复形态，以及回复 meta 的字段构成；理解 mock 在离线管线中替代真实 ChatGenerator 的契约对齐方式。

前置：第 16 章提示词组装；第一篇 `ChatMessage` 的角色与内容块。本章对应 demo：`demo_12_generator_chat.py`；测试用例在 `tests/test_07_builders_generators_routers.py`。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| MockChatGenerator | 不调用外部 API 的离线 ChatGenerator，接口与真实生成器对齐，确定性可复现 | `components/generators/chat/mock.py` |
| responses | 固定回复或轮转列表：字符串包成 assistant 消息，ChatMessage 必须是 assistant 角色 | 构造器参数 |
| response_fn | 动态回复函数：`fn(messages)` 或 `fn(messages, tools)`，返回字符串或 assistant ChatMessage | 构造器参数 |
| Echo 模式 | 不给 responses 也不给 response_fn 时，回显最后一条有文本的消息 | 默认模式 |
| streaming_callback | 收到 `StreamingChunk` 的回调；mock 按词切分回复文本逐个回调 | 构造器/run 参数 |
| usage | meta 中的词数估计（无 tokenizer）：`prompt_tokens / completion_tokens / total_tokens` | `_estimate_usage` |

### 三、真实源码逐段讲解

真实构造器先做互斥校验：`responses` 与 `response_fn` 不能同时给；`delay` 不能为负。随后归一化 responses、判断 `response_fn` 是否接受 tools，保存 model/meta/回调/延迟与调用计数。

**`haystack/components/generators/chat/mock.py · 第 105–151 行`（真实源码）**

```python
    def __init__(
        self,
        responses: str | ChatMessage | Sequence[str | ChatMessage] | None = None,
        *,
        response_fn: ResponseFn | None = None,
        model: str = "mock-model",
        meta: dict[str, Any] | None = None,
        streaming_callback: StreamingCallbackT | None = None,
        delay: float = 0.0,
    ) -> None:
        """
        Creates an instance of MockChatGenerator.

        :param responses: The predefined response(s) to return. Accepts a single string or `ChatMessage` (returned on
            every call), or a non-empty list of strings and/or `ChatMessage` objects that are returned in order,
            cycling back to the start once exhausted. Strings are wrapped into assistant `ChatMessage` objects, and any
            `ChatMessage` passed must have the `assistant` role. Mutually exclusive with `response_fn`. If neither is
            provided, the component echoes the last message with text content.
        :param response_fn: An optional callable that returns the reply as a string or an assistant `ChatMessage`. It
            receives the input messages; if it accepts a second positional argument, it also receives the `tools`
            passed to `run` (a `ToolsType` or `None`), letting the reply depend on the runtime tool schema. Use this
            for input-dependent responses. It can be async (an `async def` or any callable returning an awaitable),
            in which case it can only be used with `run_async`. Mutually exclusive with `responses`. To support
            serialization, pass a named function (lambdas and nested functions cannot be serialized).
        :param model: The model name reported in the response metadata. Purely cosmetic; no model is loaded.
        :param meta: Additional metadata merged into the `meta` of every returned `ChatMessage`. A per-response
            `ChatMessage`'s own metadata takes precedence over this value.
        :param streaming_callback: An optional callback invoked with `StreamingChunk` objects reconstructed from the
            predefined response. It lets the mock exercise streaming code paths without a real model.
        :param delay: Seconds to wait before producing each reply, to simulate model latency. `run` blocks with
            `time.sleep`; `run_async` uses `asyncio.sleep` and does not block the event loop. With streaming, the
            wait happens before the first chunk. Must be zero or greater. Defaults to `0.0` (no wait).
        :raises ValueError: If both `responses` and `response_fn` are provided, if `responses` is an empty list, if
            a `ChatMessage` response does not have the `assistant` role, or if `delay` is negative.
        """
        if responses is not None and response_fn is not None:
            raise ValueError("Pass either 'responses' or 'response_fn', not both.")
        if delay < 0:
            raise ValueError(f"'delay' must be zero or greater, got {delay}.")

        self._responses = self._normalize_responses(responses)
        self.response_fn = response_fn
        self._response_fn_wants_tools = response_fn is not None and self._response_fn_accepts_tools(response_fn)
        self.model = model
        self.meta = meta or {}
        self.streaming_callback = streaming_callback
        self.delay = delay
```

`run` 的签名对齐 `OpenAIChatGenerator`：接收 messages、streaming_callback、generation_kwargs 与 tools；消息先归一化，回调按 init/run 选择；有 delay 先睡眠；构建回复；回复为 None（Echo 无消息可回显）时返回 `{"replies": []}`；否则走流式回调后返回 `{"replies": [reply]}`。

**`haystack/components/generators/chat/mock.py · 第 376–419 行`（真实源码）**

```python
    @component.output_types(replies=list[ChatMessage])
    def run(
        self,
        messages: list[ChatMessage] | str,
        streaming_callback: StreamingCallbackT | None = None,
        generation_kwargs: dict[str, Any] | None = None,  # noqa: ARG002
        *,
        tools: ToolsType | None = None,
        tools_strict: bool | None = None,  # noqa: ARG002
    ) -> dict[str, list[ChatMessage]]:
        """
        Return a predefined reply for the given messages without calling any API.

        The signature mirrors `OpenAIChatGenerator.run` so the mock can be used as a positional drop-in replacement.

        :param messages: The conversation history as a list of `ChatMessage` instances or a single string.
        :param streaming_callback: An optional callback invoked with reconstructed `StreamingChunk` objects. Overrides
            the callback set at initialization.
        :param generation_kwargs: Accepted for interface compatibility and ignored.
        :param tools: Passed to a tool-aware `response_fn` (one that accepts a second positional argument); otherwise
            accepted for interface compatibility and ignored.
        :param tools_strict: Accepted for interface compatibility and ignored.
        :returns: A dictionary with a single key `replies` containing the predefined reply as a list of one
            `ChatMessage` (empty in echo mode when there is no message to echo).
        :raises ValueError: If `response_fn` returns an awaitable; use `run_async` instead.
        """
        self.warm_up()

        messages = _normalize_messages(messages)
        streaming_callback = select_streaming_callback(
            init_callback=self.streaming_callback, runtime_callback=streaming_callback, requires_async=False
        )

        if self.delay > 0:
            time.sleep(self.delay)
        reply = self._build_reply(messages, tools)
        if reply is None:
            return {"replies": []}

        if streaming_callback is not None:
            for chunk in self._make_chunks(reply):
                streaming_callback(chunk)

        return {"replies": [reply]}
```

mini 侧构造器同样做互斥、delay 校验，并通过签名绑定判断 response_fn 是否接受 tools；`_build_meta` 产出 `model/index/finish_reason/usage`，再并入 init meta 与回复自身 meta。

**`mini_haystack/generators.py · 第 44–72 行`（mini 内核）**

```python
class MockChatGenerator:
    def __init__(
        self,
        responses: str | ChatMessage | Sequence[str | ChatMessage] | None = None,
        *,
        response_fn: Callable[..., Any] | None = None,
        model: str = "mock-model",
        meta: dict[str, Any] | None = None,
        streaming_callback: Callable[[StreamingChunk], None] | None = None,
        delay: float = 0.0,
    ) -> None:
        if responses is not None and response_fn is not None:
            raise ValueError("Pass either 'responses' or 'response_fn', not both.")
        if delay < 0:
            raise ValueError(f"'delay' must be zero or greater, got {delay}.")
        self._responses = self._normalize_responses(responses)
        self.response_fn = response_fn
        self._response_fn_wants_tools = False
        if response_fn is not None:
            try:
                inspect.signature(response_fn).bind(None, None)
                self._response_fn_wants_tools = True
            except (TypeError, ValueError):
                self._response_fn_wants_tools = False
        self.model = model
        self.meta = meta or {}
        self.streaming_callback = streaming_callback
        self.delay = delay
        self._call_count = 0
```

mini `_build_reply` 覆盖四种模式：response_fn 路径 → responses 轮转路径 → Echo 路径；返回 ChatMessage 统一包一层 meta。

**`mini_haystack/generators.py · 第 141–161 行`（mini 内核）**

```python
    def _build_reply(self, messages: list[ChatMessage], tools: Any) -> ChatMessage | None:
        if self.response_fn is not None:
            raw = self.response_fn(messages, tools) if self._response_fn_wants_tools else self.response_fn(messages)
            if isinstance(raw, str):
                base = ChatMessage.from_assistant(raw)
            elif isinstance(raw, ChatMessage):
                if raw.role != ChatRole.ASSISTANT:
                    raise ValueError(f"'response_fn' must return an assistant ChatMessage, got '{raw.role.value}'.")
                base = raw
            else:
                raise TypeError(f"'response_fn' must return a string or ChatMessage, got {type(raw)}.")
            return self._with_meta(base, self._build_meta(messages, base))
        if self._responses is not None:
            base = self._responses[self._call_count % len(self._responses)]
            self._call_count += 1
        else:
            text = self._echo_text(messages)
            if text is None:
                return None
            base = ChatMessage.from_assistant(text)
        return self._with_meta(base, self._build_meta(messages, base))
```

mini `run` 归一化消息、构建回复、空回复返回空列表，再按回调逐个吐 chunk。

**`mini_haystack/generators.py · 第 180–198 行`（mini 内核）**

```python
    @component.output_types(replies=list[ChatMessage])
    def run(
        self,
        messages: list[ChatMessage],
        streaming_callback: Callable[[StreamingChunk], None] | None = None,
        generation_kwargs: dict[str, Any] | None = None,
        *,
        tools: Any = None,
        tools_strict: bool | None = None,
    ) -> dict[str, Any]:
        messages = _normalize_messages(messages)
        reply = self._build_reply(messages, tools)
        if reply is None:
            return {"replies": []}
        callback = streaming_callback or self.streaming_callback
        if callback:
            for chunk in self._make_chunks(reply):
                callback(chunk)
        return {"replies": [reply]}
```

**四种模式对照**：

| 模式 | 入参 | 回复来源 | 典型用途 |
|---|---|---|---|
| 固定 | `responses="文本"` | 每次返回同一条 | 固定结论的离线管线 |
| 轮转 | `responses=[a, b]` | 按调用次数取模，循环回绕 | 驱动 Agent 多步：先 tool_calls 后作答 |
| 动态 | `response_fn=fn` | 函数读取 messages（与 tools）产出 | 回显、按消息/工具集构造回复 |
| Echo（默认） | 都不给 | 回显最后一条有文本消息 | 最小原型、连通性验证 |

**meta 与流式**：回复 meta 含 `model`、`index`（0）、`finish_reason`（有 tool_calls 为 `tool_calls`，否则 `stop`）、`usage`（按词数估计，无真实 tokenizer）；流式 chunk 由回复文本切词生成，首 chunk `start=True`，末 chunk 带 `finish_reason`，chunk meta 含 `component_info`。

**失败路径**：`responses` 与 `response_fn` 同时给抛 `ValueError: Pass either 'responses' or 'response_fn', not both.`；`responses=[]` 抛 `ValueError: 'responses' must not be an empty list.`；responses 里混入 user 角色消息抛 `ValueError: Each ChatMessage response must have the 'assistant' role, got 'user'.`；`delay<0` 抛 `ValueError: "'delay' must be zero or greater, got -1."`；run 传入 dict 消息抛 `TypeError: Unsupported message type: <class 'dict'>`。

**消息归一化与计数语义**：`run` 收到的 messages 允许是字符串列表、ChatMessage 列表或混合形态，入口会统一归一成 ChatMessage 列表；字符串消息被包成 user 角色。列表轮转模式内部维护一个调用计数，每次取 `responses[count % len(responses)]`，计数只增不减，因此跨多次 run 也保持回绕顺序。`response_fn` 返回字符串时内部包成 assistant 消息，直接返回 ChatMessage 时则要求其角色为 assistant；返回值中的 meta 会并入最终回复 meta。`index` 固定为 0，表示这是生成器返回的第一条回复；`provider` 由 init meta 注入，用于离线场景标识来源。Echo 模式选择"最后一条有文本的消息"作为回显，意味着纯 tool_call 消息、纯工具结果消息都不会成为回显对象，全部无文本时才返回空 replies。

**流式契约**：回调收到的是逐词 `StreamingChunk`，chunk 之间保留切词边界；拼接所有 chunk.content 应还原回复原文。首 chunk 的 `start=True` 标记一轮回复开始，末 chunk 携带 `finish_reason`；chunk meta 中的 `component_info` 用于观测栈定位组件类型与实例名。工具调用回复不走文本流式，`text` 为 None，tool_calls 完整挂在消息上，finish_reason 为 `tool_calls`。

**离线替代价值**：MockChatGenerator 与真实 ChatGenerator 实现同一端口契约，因此管线在没有外部模型密钥、无法联网的环境里也能完整跑通入库、检索、拼装、生成、打包各环节；测试中可用固定回复断言链路行为，用轮转回复驱动多步 Agent，用 response_fn 模拟模型按上下文决定是否发起工具调用。它不做真实 token 计数，usage 只是词数估计，也不产出推理内容，这些差异在对照真实生成器时需要明确标注。

### 四、动手验证

demo 文件：`demos/demo_12_generator_chat.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_12
```

快照关键口径：

- 固定回复："铜价按季度调价联动 50%。"；列表轮转 3 次为 `['A：第一次', 'B：第二次', 'A：第一次']`；messages 传 `list[str]` 同样回出固定回复。
- Echo 模式：回显最后一条有文本的消息；全空消息返回 `{'replies': []}`。
- response_fn：收到 1 条消息、1 个工具，实际看到 `{'n_messages': 1, 'tool_names': ['calc_bom']}`；单参函数只收 messages。
- meta：角色 assistant，meta `{'model': 'mock-chat-1', 'index': 0, 'finish_reason': 'stop', 'usage': {'prompt_tokens': 5, 'completion_tokens': 2, 'total_tokens': 7}, 'provider': 'offline'}`；usage 是词数估计，无 tokenizer。
- 工具调用回复：tool_calls `[('calc_bom', {'qty': 100}, 'call_1')]`，`finish_reason` 为 `tool_calls`，`text` 为 None。
- 流式：6 个 chunk，content 依次为 `['铜价 ', '按 ', '季度 ', '调价 ', '联动 ', '50%']`，拼接还原原文；首 chunk `start=True`，末 chunk `finish_reason` 为 `stop`；chunk meta 含 `component_info: {'type': 'MockChatGenerator', 'name': 'MockChatGenerator'}`。
- 错误路径：双模式同抛 `ValueError: Pass either 'responses' or 'response_fn', not both.`；空列表 `'responses' must not be an empty list.`；user 角色 `Each ChatMessage response must have the 'assistant' role, got 'user'.`；负 delay `'delay' must be zero or greater, got -1.`；dict 消息 `Unsupported message type: <class 'dict'>`。真实侧轮转、meta、Echo、流式 chunk 与 tool_calls 回复与 mini 一致。

**改一改练习**：

1. 构造两条 responses 的轮转生成器，连跑 4 次观察取模回绕；再插入一条 `from_assistant(tool_calls=...)` 验证多步 Agent 场景。
2. 给 response_fn 加第二个位置参数 tools，读取工具名构造对应 tool_call，检查 `finish_reason` 变为 `tool_calls`。

### 五、自测题与答案

1. MockChatGenerator 的 `responses` 与 `response_fn` 能否同时传入？
答：不能；构造器互斥校验，同时传入抛 `ValueError: Pass either 'responses' or 'response_fn', not both.`。

2. Echo 模式在什么情况下返回空 replies？
答：不给 responses 也不给 response_fn 时，回显最后一条有文本的消息；若全部消息都没有文本，返回 `{"replies": []}`。

3. 带 tool_calls 的回复，其 `finish_reason` 与 `text` 分别是什么？
答：有 tool_calls 时 `finish_reason` 为 `tool_calls`，`text` 为 None（无文本块）；否则为 `stop`。

4. `usage` 字段是如何统计的？
答：按空白分词估计词数（prompt 词数、completion 词数与合计），没有真实 tokenizer；真实 mock 与 mini 口径一致。

5. `response_fn` 如何感知到 tools 参数？
答：若函数签名接受第二个位置参数，`run` 会把 tools 传入；否则只传 messages；异步函数只能配合 `run_async` 使用。

## 第 18 章 AnswerBuilder 与引用溯源

### 一、本章目标与前置

本章目标：掌握 `AnswerBuilder` 把生成器回复打包成 `GeneratedAnswer` 的完整流程：答案文本抽取、引用编号提取、`source_index`（1-based）与 `referenced` 标注、范围引用展开、越界引用的静默丢弃语义，以及为什么上线前需要独立的引用体检。

前置：第 17 章生成器回复（str 或 ChatMessage）；第一篇 `Document` 与 `GeneratedAnswer`。本章对应 demo：`demo_14_citations_answer.py`、`demo_29_failure_review.py`（案例 D 引用越界）。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| AnswerBuilder | 把 query 与 replies 组装成 `GeneratedAnswer` 列表，支持正则抽答案与引用溯源 | `components/builders/answer_builder.py` |
| pattern | 抽取答案正文的正则，至多一个捕获组；无捕获组取整段匹配，无匹配返回空串 | 构造器/run 参数 |
| reference_pattern | 提取文档引用编号的正则，默认 `r"\[(\d+)\]"`，编号 1-based | 构造器参数 |
| expand_reference_ranges | 是否展开 `[1-3,5]` 这类区间；True 时默认模式切换到更宽的区间正则 | 构造器参数 |
| referenced / source_index | 文档副本 meta 上的标注：是否被引用、1-based 输入序号 | 文档 meta |
| 越界静默丢弃 | 引用编号超出文档数时，取文档按 `0 <= idx < len(documents)` 过滤，不抛错 | 取引用分支 |

### 三、真实源码逐段讲解

真实构造器接收 `pattern`、`reference_pattern`、`last_message_only`、`return_only_referenced_documents`、`expand_reference_ranges`；两个正则在构造期先校验捕获组数 ≤1。

**`haystack/components/builders/answer_builder.py · 第 73–127 行`（真实源码）**

```python
    def __init__(
        self,
        pattern: str | None = None,
        reference_pattern: str | None = None,
        last_message_only: bool = False,
        *,
        return_only_referenced_documents: bool = True,
        expand_reference_ranges: bool = False,
    ) -> None:
        """
        Creates an instance of the AnswerBuilder component.

        :param pattern:
            The regular expression pattern to extract the answer text from the Generator.
            If not specified, the entire response is used as the answer.
            The regular expression can have one capture group at most.
            If present, the capture group text
            is used as the answer. If no capture group is present, the whole match is used as the answer.
            Examples:
                `[^\\n]+$` finds "this is an answer" in a string "this is an argument.\\nthis is an answer".
                `Answer: (.*)` finds "this is an answer" in a string "this is an argument. Answer: this is an answer".

        :param reference_pattern:
            The regular expression pattern used for parsing the document references.
            If not specified, no parsing is done, and all documents are returned.
            References need to be specified as indices of the input documents and start at [1].
            The pattern can have at most one capture group. If present, the capture group must match the document
            index; otherwise the whole match must be the document index.
            Example: `\\[(\\d+)\\]` finds "1" in a string "this is an answer[1]".
            If this parameter is provided, documents metadata will contain a "referenced" key with a boolean value.

        :param last_message_only:
           If False (default value), all messages are used as the answer.
           If True, only the last message is used as the answer.

        :param return_only_referenced_documents:
            To be used in conjunction with `reference_pattern`.
            If True (default value), only the documents that were actually referenced in `replies` are returned.
            If False, all documents are returned.
            If `reference_pattern` is not provided, this parameter has no effect, and all documents are returned.
        :param expand_reference_ranges:
            If True, reference ranges like `[6-10]` are expanded to documents 6 through 10.
            Defaults to False for backwards compatibility.
            When enabled with the default `reference_pattern`, a broader pattern is used automatically.
        """
        if pattern:
            AnswerBuilder._check_num_groups_in_regex(pattern)
        if reference_pattern:
            AnswerBuilder._check_num_groups_in_regex(reference_pattern)

        self.pattern = pattern
        self.reference_pattern = reference_pattern
        self.last_message_only = last_message_only
        self.return_only_referenced_documents = return_only_referenced_documents
        self.expand_reference_ranges = expand_reference_ranges
```

`run` 先对齐 replies 与 meta 条数；按 `last_message_only` 截取；逐条抽取文本与 meta（ChatMessage 的 meta 并入，再追加 `all_messages`）；有 documents 时先提取引用下标，再按"仅被引"或"全部"选择文档集合，逐条写 `source_index`（idx+1）与 `referenced` 副本。

**`haystack/components/builders/answer_builder.py · 第 218–250 行`（真实源码）**

```python
            referenced_docs = []
            if documents:
                referenced_idxs = (
                    AnswerBuilder._extract_reference_idxs(
                        extracted_reply,
                        reference_pattern,
                        expand_ranges=expand_reference_ranges,
                        num_documents=len(documents),
                    )
                    if reference_pattern
                    else set()
                )
                doc_idxs = (
                    referenced_idxs
                    if reference_pattern and self.return_only_referenced_documents
                    else set(range(len(documents)))
                )

                for idx in sorted(doc_idxs):
                    # An explicit bounds check is needed because references are 1-based: a reference like [0]
                    # yields idx = -1, which Python would otherwise silently resolve to the last document.
                    if not 0 <= idx < len(documents):
                        logger.warning(
                            "Document index '{index}' referenced in Generator output is out of range. ", index=idx + 1
                        )
                        continue
                    doc = documents[idx]

                    doc_meta: dict[str, Any] = dict(doc.meta or {})
                    doc_meta["source_index"] = idx + 1
                    if reference_pattern:
                        doc_meta["referenced"] = idx in referenced_idxs
                    referenced_docs.append(replace(doc, meta=doc_meta))
```

引用下标解析：展开模式按逗号拆分、处理 `-` 区间（起止非法跳过，区间右端钳制到文档数）；非展开模式取捕获组数字；无法转成整数抛 `ValueError`。取文档分支有显式越界判断，越界只记 warning 后 `continue`，不阻断答案生成。

**`haystack/components/builders/answer_builder.py · 第 291–325 行`（真实源码）**

```python
    @staticmethod
    def _extract_reference_idxs(
        reply: str, reference_pattern: str, expand_ranges: bool = False, num_documents: int | None = None
    ) -> set[int]:
        matches = re.findall(reference_pattern, reply)
        idxs: set[int] = set()
        for match in matches:
            try:
                if expand_ranges:
                    for part in match.split(","):
                        part = part.strip()
                        if not part:
                            continue
                        if "-" in part:
                            start_str, end_str = part.split("-", 1)
                            start, end = int(start_str), int(end_str)
                            if start > end:
                                continue
                            # Clamp the range end to the number of documents to avoid materializing a huge
                            # set from an out-of-range citation like `[1-999999999]` in the Generator output.
                            if num_documents is not None:
                                end = min(end, num_documents)
                            idxs.update(range(start - 1, end))
                        else:
                            idxs.add(int(part) - 1)
                # An optional capture group that did not participate in the match yields an empty string
                elif match:
                    idxs.add(int(match) - 1)
            except ValueError as e:
                raise ValueError(
                    f"Reference pattern '{reference_pattern}' matched '{match}', which is not a document index. "
                    "Please specify a pattern whose capture group, or whole match if it has no capture group, "
                    "is the document index."
                ) from e
        return idxs
```

mini 侧 `run` 的 meta 对齐、引用选择、副本标注与真实一致；越界分支直接 `continue`（不打 warning）。

**`mini_haystack/builders.py · 第 213–269 行`（mini 内核）**

```python
    @component.output_types(answers=list[GeneratedAnswer])
    def run(
        self,
        query: str,
        replies: list[str] | list[ChatMessage],
        meta: list[dict[str, Any]] | None = None,
        documents: list[Document] | None = None,
        pattern: str | None = None,
        reference_pattern: str | None = None,
        expand_reference_ranges: bool | None = None,
    ) -> dict[str, Any]:
        if not meta:
            meta = [{}] * len(replies)
        elif len(replies) != len(meta):
            raise ValueError(f"Number of replies ({len(replies)}), and metadata ({len(meta)}) must match.")
        if pattern:
            self._check_num_groups_in_regex(pattern)
        if reference_pattern:
            self._check_num_groups_in_regex(reference_pattern)
        pattern = pattern or self.pattern
        reference_pattern = reference_pattern or self.reference_pattern
        expand_reference_ranges = self.expand_reference_ranges if expand_reference_ranges is None else expand_reference_ranges
        reference_pattern = self._resolve_reference_pattern(reference_pattern, expand_reference_ranges)
        replies_to_iterate = replies[-1:] if self.last_message_only and replies else replies
        meta_to_iterate = meta[-1:] if self.last_message_only and meta else meta
        all_answers: list[GeneratedAnswer] = []
        for reply, given_metadata in zip(replies_to_iterate, meta_to_iterate):
            extracted_reply = (reply.text or "") if isinstance(reply, ChatMessage) else str(reply)
            extracted_metadata = dict(reply.meta) if isinstance(reply, ChatMessage) else {}
            extracted_metadata = {**extracted_metadata, **given_metadata}
            extracted_metadata["all_messages"] = replies
            referenced_docs: list[Document] = []
            if documents:
                referenced_idxs = (
                    self._extract_reference_idxs(
                        extracted_reply, reference_pattern, expand_ranges=expand_reference_ranges, num_documents=len(documents)
                    )
                    if reference_pattern
                    else set()
                )
                doc_idxs = (
                    referenced_idxs
                    if reference_pattern and self.return_only_referenced_documents
                    else set(range(len(documents)))
                )
                for idx in sorted(doc_idxs):
                    if not 0 <= idx < len(documents):
                        continue
                    doc = documents[idx]
                    doc_meta = dict(doc.meta or {})
                    doc_meta["source_index"] = idx + 1
                    if reference_pattern:
                        doc_meta["referenced"] = idx in referenced_idxs
                    referenced_docs.append(replace_document(doc, meta=doc_meta))
            answer_string = self._extract_answer_string(extracted_reply, pattern)
            all_answers.append(GeneratedAnswer(data=answer_string, query=query, documents=referenced_docs, meta=extracted_metadata))
        return {"answers": all_answers}
```

mini 的引用下标解析与真实同形：区间展开、钳制、单数字减一，`ValueError` 包装文案对齐。

**`mini_haystack/builders.py · 第 290–319 行`（mini 内核）**

```python
    @staticmethod
    def _extract_reference_idxs(reply: str, reference_pattern: str, expand_ranges: bool = False, num_documents: int | None = None) -> set[int]:
        matches = re.findall(reference_pattern, reply)
        idxs: set[int] = set()
        for match in matches:
            try:
                if expand_ranges:
                    for part in match.split(","):
                        part = part.strip()
                        if not part:
                            continue
                        if "-" in part:
                            start_str, end_str = part.split("-", 1)
                            start, end = int(start_str), int(end_str)
                            if start > end:
                                continue
                            if num_documents is not None:
                                end = min(end, num_documents)
                            idxs.update(range(start - 1, end))
                        else:
                            idxs.add(int(part) - 1)
                elif match:
                    idxs.add(int(match) - 1)
            except ValueError as e:
                raise ValueError(
                    f"Reference pattern '{reference_pattern}' matched '{match}', which is not a document index. "
                    "Please specify a pattern whose capture group, or whole match if it has no capture group, "
                    "is the document index."
                ) from e
        return idxs
```

**关键口径对照**：

| 行为 | 真实 3.6.0 / mini 口径 |
|---|---|
| source_index | 1-based，等于输入序号 + 1，写在文档副本 meta，不改原文档 |
| referenced | 仅在提供 `reference_pattern` 时标注；True 表示该文档在回复中被引用 |
| 默认返回集合 | `return_only_referenced_documents=True`，只回被引文档；False 回全部并标注 referenced |
| 范围展开 | `expand_reference_ranges=False`（默认）时区间正则不生效，`[1-3,5]` 只抓到第一个数字；True 才展开 |
| 越界 `[9]` | 静默丢弃，答案不报错；需要在 Harness 层做 `validate_citations` 体检 |

**失败路径**：replies 与 meta 条数不一致抛 `ValueError: Number of replies (N), and metadata (M) must match.`；`pattern` 或 `reference_pattern` 有 2 个捕获组抛 `ValueError: Use a pattern with at most one capture group.`；引用文本不是合法文档编号抛 ValueError。模型编造不存在的引用（如 `[9]`）不会被 AnswerBuilder 拦截，这是 demo_29 案例 D 的根因：必须在上线前把越界引用视为阻断项做体检。

**多回复与 meta 合并**：当 replies 是多条消息（如多轮生成或流式合并前的中间结果）时，`last_message_only=True` 只取最后一条生成 answer，否则每条 reply 各产出一条 `GeneratedAnswer`。ChatMessage 作为 reply 时，其自身 meta 与 run 传入的 meta 合并，再追加 `all_messages` 标记；字符串 reply 不带消息 meta，只使用 run 提供的 meta。`GeneratedAnswer.data` 是抽取后的答案正文，`documents` 是被引用文档的副本（不改原文档），`meta` 记录查询、模型来源与消息标志；引用编号到文档的映射只在当前这批 documents 内有效，跨回答不复用编号。范围展开时区间右端会钳制到文档总数，左端大于右端的非法区间直接跳过，不会产生越界下标；不展开模式下，正则只取第一个连续数字，区间其余部分被忽略，这是调参时最容易误判为"引用丢失"的点。

### 四、动手验证

demo 文件：`demos/demo_14_citations_answer.py`、`demos/demo_29_failure_review.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_14
.\.venv\Scripts\python.exe demos\run_all.py --check demo_29
```

demo_14 快照关键口径：

- 上下文编号（1-based）：`[(1, 'doc::d_harness'), (2, 'doc::d_pred'), (3, 'doc::d_quote'), (4, 'doc::d_bom')]`。
- 默认抽取：答案类型 `GeneratedAnswer`，data 为 "铜价每上涨 10%，低压线束单价约上涨 4%-6%[1]，线束季度调价按…"；保留文档 `[('doc::d_harness', 1, True), ('doc::d_quote', 3, True)]`。
- `return_only_referenced_documents=False`：全部文档 `[('doc::d_harness', 1, True), ('doc::d_pred', 2, False), ('doc::d_quote', 3, True), ('doc::d_bom', 4, False)]`；无 pattern 时 data 等于 reply。
- 范围引用：`[1-3,5]` 展开后得到 `[('doc::d_harness', 1), ('doc::d_pred', 2), ('doc::d_quote', 3)]`；不展开时正则只抓到第一个数字，结果 `[]`。
- pattern 抽答案：抽出 "应关注季度调价与铜价联动条款"；`last_message_only=True` 只出 1 条 answers，多轮无该设置时为 2 条。
- ChatMessage 作为 replies：meta 合并为 `{'generator': 'mock-chat', 'has_all_messages': True}`，引用到的文档 `['doc::d_pred']`。
- 错误路径：meta 条数不一致 `ValueError: Number of replies (2), and metadata (1) must match.`；两个捕获组 `Use a pattern with at most one capture group.`；越界 `[9]` 返回 `{'answers': [GeneratedAnswer(data='x[9]', query='q', documents=[], meta={'all_messages': [...]`，引用被静默丢弃。

demo_29 案例 D 快照：模型编造 `[9]` 时 AnswerBuilder 不报错；根因是 `_extract_reference_idxs` 得到下标 8，取引用文档时按 `idx < len(documents)` 静默过滤；修复是加 `validate_citations` 体检，越界编号 `['9']` 作为阻断项，修复后引用均合法 `[]`。真实侧默认引用、全部文档模式、范围展开与 pattern 抽取均与 mini 一致。

**改一改练习**：

1. 给同一条回复分别设 `expand_reference_ranges=False/True`，对比 `[1-3,5]` 的引用文档集合差异。
2. 构造一条引用了 `[9]` 的回复，确认 AnswerBuilder 不抛错；再写一段体检逻辑把越界编号挑出来。

### 五、自测题与答案

1. `source_index` 是 0-based 还是 1-based？写在哪里？
答：1-based，等于文档在输入列表中的序号加 1，写在返回的文档副本 meta 上，不修改原文档。

2. `return_only_referenced_documents=False` 时，未被引用的文档会怎么处理？
答：全部返回，但 meta 中 `referenced=False`；被引文档 `referenced=True`，两类都带 `source_index`。

3. `expand_reference_ranges` 默认值是什么？不展开时 `[1-3,5]` 会被解析成什么？
答：默认 False；不展开时默认正则 `\[(\d+)\]` 只匹配第一个数字，区间内容不会展开，可能导致引用集合为空。

4. AnswerBuilder 为什么不会因为越界引用而报错？生产上如何兜底？
答：取文档分支按 `0 <= idx < len(documents)` 静默过滤越界下标（真实侧记 warning，mini 直接跳过）；生产上要在 Harness 层加 `validate_citations` 体检，把越界引用作为阻断项拦截。

5. `pattern` 正则最多允许几个捕获组？违反时抛什么？
答：至多一个；超过一个抛 `ValueError: Use a pattern with at most one capture group.`；无捕获组时取整段匹配，有一个捕获组取该组文本。

## 第 19 章 工具抽象与 ToolInvoker 口径

### 一、本章目标与前置

本章目标：掌握 3.6.0 的工具抽象层次——`Tool` 数据类、`@tool` / `create_tool_from_function` 从函数签名生成 JSON Schema、`Toolset` 集合的访问与重名校验；明确一个常被版本混淆的口径：3.6.0 中 `haystack/components/tools/` 为空目录，不存在 `ToolInvoker` 组件，工具调用内嵌在 Agent 循环里。

前置：第一篇类型标注；第二篇组件契约。本章对应 demo：`demo_15_structured_tools.py`（含 JsonSchemaValidator，校验部分归第 23 章，本章只取工具侧）。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| Tool | 数据类：name、description、parameters（JSON Schema）、function/async_function 等 | `haystack/tools/tool.py` |
| @tool | 装饰器，把普通函数转成 Tool；可不带参数或带 `name/description` 等关键字 | `haystack/tools/from_function.py` |
| parameters Schema | 描述工具入参的 JSON Schema：`type/required/properties`，Annotated 第二元参数作为描述 | schema 生成层 |
| Toolset | 工具集合，支持迭代、长度、按索引访问；集合内重名抛错 | `haystack/tools/toolset.py` |
| ToolInvocationError | 工具调用失败的包装异常：缺 required 参数、函数体异常、无 function | `haystack/tools/errors.py` |
| ToolsType | Tool / Toolset / 列表的联合类型，用于 Agent 与生成器的 tools 入参 | `haystack/tools/tool_types.py` |

### 三、真实源码逐段讲解

真实 `Tool` 的字段包括 `name`、`description`、`parameters`、`function`、`outputs_to_string`、`inputs_from_state`、`outputs_to_state`、`async_function`；`__post_init__` 要求至少有一个可调用，并校验 function 必须是同步函数、async_function 必须是协程函数。

**`haystack/tools/tool.py · 第 103–120 行`（真实源码）**

```python
    name: str
    description: str
    parameters: dict[str, Any]
    function: Callable | None = None
    outputs_to_string: dict[str, Any] | None = None
    inputs_from_state: dict[str, str] | None = None
    outputs_to_state: dict[str, dict[str, Any]] | None = None
    async_function: Callable | None = None

    def __post_init__(self) -> None:  # noqa: C901, PLR0912
        # At least one of function / async_function must be set.
        if self.function is None and self.async_function is None:
            raise ValueError(f"Tool '{self.name}' requires at least one of `function` or `async_function` to be set.")

        # `function` must be a regular (sync) function. Coroutine functions belong on `async_function`.
        if self.function is not None and inspect.iscoroutinefunction(self.function):
            raise ValueError(
                f"`function` must be a synchronous function. "
```

`invoke` 是同步入口：无 function 抛 `ToolInvocationError`；调用前先 `warm_up`（若有）；函数体异常被包成 `ToolInvocationError`，原始异常挂在 `__cause__` 上。

**`haystack/tools/tool.py · 第 267–289 行`（真实源码）**

```python
    def invoke(self, **kwargs: Any) -> Any:
        """
        Warm up the Tool if supported and invoke it synchronously with the provided keyword arguments.

        :raises ToolInvocationError: If the Tool has no sync `function`, or if the underlying call
            raises an exception.
        """
        if self.function is None:
            raise ToolInvocationError(
                f"Tool `{self.name}` has no sync `function` and can only be invoked via `invoke_async` "
                f"(use `Agent.run_async`).",
                tool_name=self.name,
            )

        try:
            if hasattr(self, "warm_up"):
                self.warm_up()
            result = self.function(**kwargs)
        except Exception as e:
            raise ToolInvocationError(
                f"Failed to invoke Tool `{self.name}` with parameters {kwargs}. Error: {e}", tool_name=self.name
            ) from e
        return result
```

`create_tool_from_function` 是 `@tool` 的底层函数：接收函数与可选 name/description，从签名与类型标注生成 schema；name 缺省取函数名，description 缺省取 docstring 首行。

**`haystack/tools/from_function.py · 第 18–25 行`（真实源码）**

```python
def create_tool_from_function(
    function: Callable,
    name: str | None = None,
    description: str | None = None,
    inputs_from_state: dict[str, str] | None = None,
    outputs_to_state: dict[str, dict[str, Any]] | None = None,
    outputs_to_string: dict[str, Any] | None = None,
) -> "Tool":
```

`@tool` 装饰器支持两种形态：直接装饰 `@tool`，或带参数 `@tool(name=...)`；内部都落到 `create_tool_from_function`。

**`haystack/tools/from_function.py · 第 239–247 行`（真实源码）**

```python
def tool(
    function: Callable | None = None,
    *,
    name: str | None = None,
    description: str | None = None,
    inputs_from_state: dict[str, str] | None = None,
    outputs_to_state: dict[str, dict[str, Any]] | None = None,
    outputs_to_string: dict[str, Any] | None = None,
) -> Tool | Callable[[Callable], Tool]:
```

mini 侧 `Tool` 数据类字段精简为 `name/description/parameters/function`；`invoke` 先查 required 缺失，再 try 调用，异常包成 `ToolInvocationError`。

**`mini_haystack/tools.py · 第 28–45 行`（mini 内核）**

```python
@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any] = field(default_factory=dict)
    function: Callable[..., Any] | None = None

    def invoke(self, **kwargs: Any) -> Any:
        if self.function is None:
            raise ToolInvocationError(f"Tool '{self.name}' has no function to invoke.")
        required = self.parameters.get("required", [])
        missing = [k for k in required if k not in kwargs]
        if missing:
            raise ToolInvocationError(f"Tool '{self.name}' missing required parameters: {missing}")
        try:
            return self.function(**kwargs)
        except Exception as e:
            raise ToolInvocationError(f"Failed to invoke tool '{self.name}': {e}") from e
```

mini `create_tool_from_function` 遍历签名：Annotated 拆出基础类型与描述，有默认值进 properties.default，无默认值进 required；tool name 缺省取函数 `__name__`，description 缺省取 docstring 首行。

**`mini_haystack/tools.py · 第 77–105 行`（mini 内核）**

```python
def create_tool_from_function(function: Callable[..., Any], name: str | None = None, description: str | None = None) -> Tool:
    hints = get_type_hints(function, include_extras=True)
    sig = inspect.signature(function)
    properties: dict[str, Any] = {}
    required: list[str] = []
    for pname, p in sig.parameters.items():
        ann = hints.get(pname, str)
        desc = None
        if get_origin(ann) is Annotated:
            args = get_args(ann)
            ann = args[0]
            desc = str(args[1]) if len(args) > 1 else None
        prop = _json_schema_for_annotation(ann)
        if desc:
            prop["description"] = desc
        if p.default is not inspect.Parameter.empty:
            prop["default"] = p.default
        else:
            required.append(pname)
        properties[pname] = prop
    params: dict[str, Any] = {"type": "object", "properties": properties}
    if required:
        params["required"] = required
    return Tool(
        name=name or function.__name__,
        description=description or (inspect.getdoc(function) or "").split("\n")[0],
        parameters=params,
        function=function,
    )
```

**3.6.0 工具口径要点**：

| 项 | 真实 3.6.0 | 说明 |
|---|---|---|
| 工具类位置 | `haystack.tools`：`Tool`、`@tool`、`Toolset`、`ComponentTool`、`PipelineTool`、`AgentTool`、`SearchableToolset` | 不在 `haystack.components` |
| `haystack.components.tools` | 空目录，无 `ToolInvoker` | 实测 `from haystack.components.tools import ToolInvoker` 抛 `ModuleNotFoundError` |
| 工具调用位置 | 内嵌在 `Agent` 循环中逐点调用 `Tool.invoke` | 没有独立的"调用组件"节点 |
| 工具名 | `@tool` 未显式命名时取函数名 | 重名只在 Toolset 层校验 |
| Schema required | 只含无默认值参数；Annotated 描述进入 properties | 类型映射 str/int/float/bool/list/dict |

**工具类型层次**：`haystack.tools` 下除 `Tool` 外还有一组适配器，把已有的非函数资产包成可被 Agent 调用的工具：`ComponentTool` 包装一个 Pipeline 组件，把组件的输入输出端口映射为工具参数与结果；`PipelineTool` 包装整条子管线，Agent 调用时等价于跑一次子管线；`AgentTool` 把另一个 Agent 包成工具，实现主子 Agent 委托；`SearchableToolset` 支持按语义检索选择可用工具子集。`ToolsType` 是 `Tool | Toolset | list[Tool | Toolset]` 的联合类型，Agent 与生成器的 tools 入参都接受它。mini 只实现 `Tool` 与 `Toolset`，其余适配器留给真实侧对照阅读。

**Schema 生成机制**：`create_tool_from_function` 遍历函数签名，按参数类型标注映射 JSON Schema 类型：`str` → `string`、`int` → `integer`、`float` → `number`、`bool` → `boolean`、`list` → `array`、`dict` → `object`；`Annotated[T, description]` 的第二元参数写进对应 property 的 `description`。有默认值的参数进 `properties` 并记 `default`，不进 `required`；无默认值的位置参数进 `required`。函数 docstring 首行作为缺省 description，参数文档不在 docstring 中自动抽取，需要描述时用 Annotated。工具结果由 `invoke` 原样返回，组件/管线适配器再按 `outputs_to_string` 格式化成模型可读文本。

**异常包装语义**：缺 required 参数在 invoke 入口拦截，列出缺失名；函数体内部任何异常（除工具自身校验外）都被包成 `ToolInvocationError`，原始异常挂在 `__cause__` 上，方便调试回溯；手工构造的 Tool 若既无 function 也无 async_function，invoke 直接报无 function。Toolset 只按索引与迭代访问成员，不按名字取工具；名字唯一性在构建时校验，避免模型按名调用时二义性。

**与组件层的边界**：工具参数最终来自模型生成的 tool_call，invoke 前是否做 JSON Schema 校验属于校验层（JsonSchemaValidator，归第 23 章）职责，Tool 本身只校验缺失 required 与可调用性。函数返回值原样作为工具结果进入 tool 消息，是否格式化成模型可读文本由适配器层决定；同步函数走 `function`，协程走 `async_function`，二者不能混填。在求职面试中，回答工具抽象时应分清三层：函数签名与 Schema 描述层、invoke 调用与异常包装层、以及把组件/管线/Agent 适配成工具的外层包装，mini 侧只覆盖前两层的最小闭环。

**设计取舍**：Tool 是纯描述 + 可调用的最小单元，组件/管线/Agent 三类 Tool（`ComponentTool`/`PipelineTool`/`AgentTool`）是把已有组件包成工具的适配层；`outputs_to_string`/`inputs_from_state`/`outputs_to_state` 是结果格式化与状态接线，mini 不实现。

### 四、动手验证

demo 文件：`demos/demo_15_structured_tools.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_15
```

快照关键口径：

- `@tool` 定义 `estimate_bom`：description "估算单个零部件的 BOM 成本（件数 × 单价，加急上浮 10%）。"；parameters JSON Schema 为 `{"properties": {"item": {"description": "零部件名称，例如 线束", "type": "string"}, "qty": {"description": "用量（件/台）", "type": "integer"}, "unit_price": {"default": 100.0, "type": "number"}, "urgent": {"default": false, "type": "boolean"}}, "required": ["item", "qty"], "type": "object"}`；invoke 结果 `{'item': '线束', 'total': 241.0}`；用默认值 + urgent 得到 `{'item': '线束', 'total': 220.0}`。
- Toolset：长度 2，成员名 `['estimate_bom', 'lookup_price']`；可按索引取到 `lookup_price`；`Tool.to_dict` 键 `['description', 'name', 'parameters']`。
- 错误路径：缺 required 参数 qty 抛 `ToolInvocationError: Tool 'estimate_bom' missing required parameters: ['qty']`；函数体异常包成 `ToolInvocationError: Failed to invoke tool 'boom': division by zero`；手工 Tool 无 function 抛 `ToolInvocationError: Tool 'x' has no function to invoke.`；Toolset 重名抛 `ComponentError: Tool names must be unique within a Toolset.`。
- ToolInvoker 口径：`haystack.components.tools.ToolInvoker` 导入结果为 `ModuleNotFoundError: 3.6.0 无该组件（工具调用内嵌在 Agent 循环里）`；mini 对应设计是 Agent 循环里直接 `Tool.invoke`，与真实一致。真实侧 name/description、Schema、invoke 结果与 mini 一致。

**改一改练习**：

1. 给函数加一个 `Literal` 枚举参数与 Annotated 描述，检查生成的 schema 是否带 `enum` 与 description。
2. 构造两个同名 Tool 建 Toolset，记录 `ComponentError`；再把其中一个改名，验证集合构建成功。

### 五、自测题与答案

1. 3.6.0 里 `Tool`、`@tool`、`Toolset` 从哪个包导入？
答：从 `haystack.tools` 导入；`haystack.components.tools` 是空目录，不提供工具类。

2. 为什么 3.6.0 没有 `ToolInvoker` 组件？调用发生在哪里？
答：工具调用内嵌在 `Agent` 循环中，由循环逐个解析 tool_call 并调用 `Tool.invoke`，没有独立的调用组件节点；实测 `from haystack.components.tools import ToolInvoker` 抛 `ModuleNotFoundError`。

3. `@tool` 未显式传 `name` 时，工具名取自哪里？
答：取函数名（`function.__name__`）；description 缺省取 docstring 首行。

4. 生成的 Schema 里哪些参数进入 `required`？
答：只有无默认值的参数进 `required`；有默认值的参数在 `properties` 里带 `default`；Annotated 的第二元参数作为参数 description。

5. Toolset 对重名工具的校验时机是什么？异常类型是什么？
答：构建 Toolset 时校验成员名唯一，重名抛 `ComponentError: Tool names must be unique within a Toolset.`；Toolset 支持迭代、`len` 与按索引访问。

## 第 20 章 Agent 循环与工具失败路径

### 一、本章目标与前置

本章目标：掌握 `Agent` 的工具循环模型——消息序列如何在生成器、工具调用之间流转；两条工具失败策略（错误回灌 vs 抛异常）；未知工具、空回复、超步数三类边界；并能说清 mini 与真实 3.6.0 在返回键、tool 结果序列化、超步数行为上的口径差。

前置：第 17 章 ChatGenerator 回复（含 tool_calls）；第 19 章 Tool 抽象与 `ToolInvocationError`。本章对应 demo：`demo_19_agent_tools.py`；测试 `tests/test_08_tools_agent.py`。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| Agent | 以 ChatGenerator 为驱动、按循环解析 tool_call 并执行工具、直到退出条件满足的组件 | `components/agents/agent.py` |
| exit_conditions | 退出条件；默认 `["text"]`，即无 tool_calls 且有文本的回复结束；空列表表示立即退出 | 构造器参数 |
| max_agent_steps | 最大步数（一次生成器调用 + 其请求的工具执行为一步），默认 100 | 构造器参数 |
| raise_on_tool_invocation_failure | 工具失败是否抛异常；False 时把错误包成 tool 消息回灌给模型 | 构造器参数 |
| tool 消息 | `ChatMessage.from_tool`：`tool_call_result.result` 携带工具结果，`error=True` 标记失败 | 消息类型 |
| AgentMaxStepsError | mini 侧超步数抛的异常；真实侧超步数不抛异常，返回 `exit_reason='max_agent_steps'` | 口径差异 |

### 三、真实源码逐段讲解

真实 `Agent.__init__` 接收 `chat_generator`、`tools`、`system_prompt`、`user_prompt`、`required_variables`、`exit_conditions`、`state_schema`、`max_agent_steps`、`streaming_callback`、`raise_on_tool_invocation_failure`、`tool_concurrency_limit`、`tool_streaming_callback_passthrough`、`hooks`。

**`haystack/components/agents/agent.py · 第 455–471 行`（真实源码）**

```python
    def __init__(  # noqa: PLR0913
        self,
        *,
        chat_generator: ChatGenerator,
        tools: ToolsType | None = None,
        system_prompt: str | None = None,
        user_prompt: str | None = None,
        required_variables: list[str] | Literal["*"] | None = "*",
        exit_conditions: list[str] | None = None,
        state_schema: dict[str, Any] | None = None,
        max_agent_steps: int = 100,
        streaming_callback: StreamingCallbackT | None = None,
        raise_on_tool_invocation_failure: bool = False,
        tool_concurrency_limit: int = 4,
        tool_streaming_callback_passthrough: bool = False,
        hooks: dict[HookPoint, list[Hook]] | None = None,
    ) -> None:
```

`run` 的循环骨架：在 `while counter < max_agent_steps` 内逐步调用 `_run_step`；步函数返回 False 表示已退出。循环正常耗尽（无 break）时记 warning 并把 `exit_reason` 置为 `max_agent_steps`，最后从 state 取公开输出，`last_message` 为消息列表末条。

**`haystack/components/agents/agent.py · 第 994–1012 行`（真实源码）**

```python
            while exe_context.counter < self.max_agent_steps:
                if not self._run_step(exe_context=exe_context, agent_span=span):
                    break
            else:
                # Reached only when the loop ends without a `break`. A `break` means a step already set its own
                # `exit_reason`, so this branch runs only when `max_agent_steps` is why the Agent stopped.
                logger.warning(
                    "Agent reached maximum agent steps of {max_agent_steps}, stopping.",
                    max_agent_steps=self.max_agent_steps,
                )
                exe_context.state.set("exit_reason", _EXIT_REASON_MAX_STEPS)
            _run_hooks(hooks=self.hooks, hook_point=AFTER_RUN, state=exe_context.state)
            result = _public_outputs(state=exe_context.state)
            if msgs := result.get("messages"):
                result["last_message"] = msgs[-1]
            span.set_content_tag("haystack.agent.output", result)
            span.set_tag("haystack.agent.steps_taken", exe_context.counter)

        return result
```

mini `Agent.__init__` 做构造校验：`chat_generator=None` 抛 `ValueError: Agent requires a chat_generator.`；`max_agent_steps<=0` 抛 `ValueError: max_agent_steps must be greater than 0.`；tools 摊平后只接受 Tool/Toolset，否则 `ValueError: Unsupported tool type: <class 'str'>`；重名抛 `ComponentError`；exit_conditions 缺省 `["text"]`。

**`mini_haystack/agents.py · 第 31–60 行`（mini 内核）**

```python
    def __init__(
        self,
        chat_generator: Any,
        tools: list[Any] | None = None,
        system_prompt: str | None = None,
        exit_conditions: list[str] | None = None,
        max_agent_steps: int = 100,
        raise_on_tool_invocation_failure: bool = False,
    ) -> None:
        if chat_generator is None:
            raise ValueError("Agent requires a chat_generator.")
        if max_agent_steps <= 0:
            raise ValueError("max_agent_steps must be greater than 0.")
        self.chat_generator = chat_generator
        flat: list[Tool] = []
        for t in tools or []:
            if isinstance(t, Toolset):
                flat.extend(list(t))
            elif isinstance(t, Tool):
                flat.append(t)
            else:
                raise ValueError(f"Unsupported tool type: {type(t)}")
        names = [t.name for t in flat]
        if len(set(names)) != len(names):
            raise ComponentError("Tool names must be unique.")
        self.tools = flat
        self.system_prompt = system_prompt
        self.exit_conditions = exit_conditions if exit_conditions is not None else ["text"]
        self.max_agent_steps = max_agent_steps
        self.raise_on_tool_invocation_failure = raise_on_tool_invocation_failure
```

mini `run` 即完整循环：system_prompt 塞最前；每步调生成器，无 replies 抛 `ComponentError`；有 tool_calls 逐个按名查找工具——找不到按 `raise_on_tool_invocation_failure` 选择抛错或回灌 error=True 消息；调用成功追加 tool 消息；无 tool_calls 且 `"text"` 在退出条件、或退出条件为空时返回 `{"messages", "last_message"}`；循环耗尽抛 `AgentMaxStepsError`。

**`mini_haystack/agents.py · 第 68–103 行`（mini 内核）**

```python
    @component.output_types(messages=list[ChatMessage], last_message=ChatMessage)
    def run(self, messages: list[ChatMessage]) -> dict[str, Any]:
        if not isinstance(messages, list):
            raise ValueError("Agent.run expects a list of ChatMessage objects.")
        msgs: list[ChatMessage] = list(messages)
        if self.system_prompt:
            msgs = [ChatMessage.from_system(self.system_prompt)] + msgs
        for _step in range(self.max_agent_steps):
            out = self.chat_generator.run(messages=msgs, tools=self.tools if self.tools else None)
            replies = out.get("replies") or []
            if not replies:
                raise ComponentError("chat_generator returned no replies.")
            reply: ChatMessage = replies[0]
            msgs.append(reply)
            if reply.tool_calls:
                for tc in reply.tool_calls:
                    tool = self._tool_by_name(tc.tool_name)
                    if tool is None:
                        err = ToolInvocationError(f"Tool '{tc.tool_name}' not found. Available: {[t.name for t in self.tools]}")
                        if self.raise_on_tool_invocation_failure:
                            raise err
                        msgs.append(ChatMessage.from_tool(tool_result=str(err), origin=tc, error=True))
                        continue
                    try:
                        result = tool.invoke(**tc.arguments)
                        msgs.append(ChatMessage.from_tool(tool_result=result, origin=tc, error=False))
                    except ToolInvocationError as e:
                        if self.raise_on_tool_invocation_failure:
                            raise
                        msgs.append(ChatMessage.from_tool(tool_result=str(e), origin=tc, error=True))
                continue
            if "text" in self.exit_conditions and reply.text:
                return {"messages": msgs, "last_message": reply}
            if not self.exit_conditions:
                return {"messages": msgs, "last_message": reply}
        raise AgentMaxStepsError(f"Agent reached the maximum number of steps ({self.max_agent_steps}) without exiting.")
```

**失败路径对照表**：

| 场景 | raise_on_tool_invocation_failure=False（默认） | =True |
|---|---|---|
| 工具调用抛 ToolInvocationError | 错误文案包成 tool 消息回灌，error=True，模型可再尝试 | 直接抛 `ToolInvocationError` |
| 工具名不存在（模型幻觉） | 回灌 `Tool 'x' not found. Available: [...]`，error=True | 抛 `ToolInvocationError` |
| 空回复 | 两侧都抛 `ComponentError: chat_generator returned no replies.` | 同左 |
| 超步数 | mini 抛 `AgentMaxStepsError`；真实返回 `exit_reason='max_agent_steps'` | 同各自口径 |

**真实 / mini 口径差**：

| 项 | 真实 3.6.0 | mini |
|---|---|---|
| 返回键 | `exit_reason`、`last_message`、`messages`、`step_count`、`token_usage`、`tool_call_counts` | `last_message`、`messages` |
| tool 结果序列化 | `tool_call_result.result` 是 JSON 字符串 | 原生 dict / float |
| 超步数 | 不抛异常，返回 `exit_reason='max_agent_steps'` | 抛 `AgentMaxStepsError` |
| 并发与 hooks | 支持工具并发（`tool_concurrency_limit`）、hooks、state_schema | 单步串行、无 hooks/state |

**步数与退出语义**：一步定义为"一次生成器调用 + 该次调用请求的全部工具执行"，`max_agent_steps` 限制的是生成器调用次数，不是工具调用次数；一轮里并行发出的多个 tool_call 都在同一步内完成。退出条件默认只认 `"text"`：当回复没有 tool_calls 且带文本时退出；若配置了具体工具名，对应工具执行完也可触发退出。`exit_conditions=[]` 是一种显式宽松策略：任何不再请求工具的回复都结束，不要求有文本。system_prompt 在 run 开始时作为第一条 system 消息注入，之后用户历史消息接在其后；user_prompt 则在运行期追加到消息尾部。

**状态与可观测**：真实侧 `state_schema` 定义运行时状态键，工具通过 `inputs_from_state` 读状态、`outputs_to_state` 写状态，跨多步累积结果；`token_usage` 汇总各步 prompt/completion 用量，`tool_call_counts` 记录每个工具被调用次数，`step_count` 是实际走过的步数。hooks 挂在 `before_run` / `after_run` 等节点，可就地改写消息或种子状态；`tool_concurrency_limit` 控制同一步内工具并发数，设为 1 即退化为串行。mini 把这些能力裁掉：状态只存在消息列表里，不维护用量与计数，工具串行执行，循环骨架保持与真实一致以便对照理解。

**循环不变量**：每一轮先生成一条 assistant 回复挂到消息列表，再解析其 tool_calls；工具结果以 tool 消息回灌，模型下一轮能看到自己上一步的调用与结果，这正是多步推理的消息基础。退出判断只看最新回复：有 tool_calls 就继续执行工具，无 tool_calls 才进入退出条件判断。工具失败的两条策略在 Agent 层收口：要么把错误作为一条可见消息回喂给模型自我纠正，要么直接中断把异常上交管线；前者鲁棒性好但可能多耗步数，后者失败语义明确但需要上层兜底。面试时应能画出消息序列 system → user → assistant(tool_calls) → tool → assistant(final) 的完整流转，并标注每一步是谁产出、结果如何回灌。

### 四、动手验证

demo 文件：`demos/demo_19_agent_tools.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_19
```

快照关键口径：

- 一轮正常调用：mini 返回键 `['last_message', 'messages']`；消息角色序列 `['system', 'user', 'assistant', 'tool', 'assistant']`；tool 消息 `('estimate_bom', {'item': '线束', 'qty': 2}, {'item': '线束', 'total': 241.0}, False)`；last_message.text "线束 线束 的 BOM 成本约 241.0 元。"；system_prompt 位于最前；恰好 1 次工具消息 + 1 次最终回答。
- 错误路径 A（工具抛错，默认回喂）：序列 `['user', 'assistant', 'tool', 'assistant']`；tool 消息 error=True，内容 "Tool 'estimate_bom' missing required parameters: ['qty']"；最终回答收到错误回 True。
- 错误路径 B（`raise_on_tool_invocation_failure=True`）：直接抛 `ToolInvocationError: Tool 'estimate_bom' missing required parameters: ['qty']`。
- 错误路径 C（工具名不存在）：tool 消息 `(True, "Tool 'no_such_tool' not found. Available: ['estimate_bom']")`；不抛，error=True 回灌。
- 错误路径 D（永不退出）：`max_agent_steps=3` 抛 `AgentMaxStepsError: Agent reached the maximum number of steps (3) without exiting.`。
- 构造校验：`chat_generator=None` → `ValueError: Agent requires a chat_generator.`；`max_agent_steps=0` → `ValueError: max_agent_steps must be greater than 0.`；tools 塞 str → `ValueError: Unsupported tool type: <class 'str'>`；`exit_conditions=[]` 时无 tool_calls 的回复立刻退出。
- 真实侧口径：返回键 `['exit_reason', 'last_message', 'messages', 'step_count', 'token_usage', 'tool_call_counts']`；tool 消息 result 为 JSON 字符串 `'{"item": "线束", "total": 241.0}'`；超步数不抛异常，返回 `{'exit_reason': 'max_agent_steps', 'step_count': 2, keys=[...]}`。

**改一改练习**：

1. 把 `max_agent_steps` 调到 2，观察 mini 抛 `AgentMaxStepsError`；对照真实侧返回的 `exit_reason` 与 `step_count`。
2. 让模型先调用一个缺参工具，分别用默认回灌与 `raise_on_tool_invocation_failure=True` 跑，对比消息序列与异常形态。

### 五、自测题与答案

1. 默认 `exit_conditions=["text"]` 下，Agent 何时结束循环？
答：生成器返回的回复没有 tool_calls 且带有文本时结束；`exit_conditions=[]` 时任何无 tool_calls 的回复都立刻退出。

2. `raise_on_tool_invocation_failure=False` 时，工具缺参会发生什么？
答：不抛异常，缺参错误被包成 error=True 的 tool 消息回灌给模型，模型可以据此修正参数再次尝试。

3. 模型请求了一个不存在的工具名，默认策略是什么？
答：回灌一条 error=True 的 tool 消息，内容为 "Tool 'x' not found. Available: [...]"，不抛异常；`raise_on_tool_invocation_failure=True` 时抛 `ToolInvocationError`。

4. 真实 3.6.0 与 mini 在超步数上的行为差异是什么？
答：真实侧超步数不抛异常，返回 `exit_reason='max_agent_steps'` 并带 `step_count`；mini 侧抛 `AgentMaxStepsError`。

5. 真实 Agent 返回键比 mini 多哪些可观测字段？
答：真实多 `exit_reason`、`step_count`、`token_usage`、`tool_call_counts`；mini 只返回 `last_message` 与 `messages`。

## 第 21 章 多轮对话与 ChatMessage 协议

### 一、本章目标与前置

本章目标：掌握 `ChatMessage` 的四角色（user / assistant / system / tool）与内容块结构、`to_dict` / `from_dict` 的序列化形状与往返一致性、`from_assistant` / `from_tool` 工厂方法；理解多轮历史裁剪、摘要压缩与 ChatPromptBuilder 注入在消息序列上的实际效果，以及非法角色与缺字段的失败路径。

前置：第 20 章 Agent 消息序列；第一篇 `ChatRole` 与 `ToolCall` / `ToolCallResult`。本章对应 demo：`demo_18_multi_turn_chat.py`。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| ChatMessage | 多轮对话的最小消息单元：role、content 列表、meta、name、可选 tool_calls | `dataclasses/chat_message.py` |
| ChatRole | 角色枚举：`user`、`assistant`、`system`、`tool`；未知字符串构造时抛 ValueError | 枚举 |
| TextContent / ToolCall / ToolCallResult | 三类内容块：文本、助手发起的工具调用、工具结果（origin 关联原 ToolCall） | 内容类型 |
| to_dict | 序列化形状 `{"role", "meta", "name", "content": [...]}`，内容块按类型编码 | 实例方法 |
| from_dict | 反序列化：识别 `tool_call` / `tool_call_result` / `text` 块重建消息 | 类方法 |
| 历史裁剪 | 保留 system 首条 + 最近若干轮消息，丢弃中间旧消息 | 历史管理 |

### 三、真实源码逐段讲解

真实 `from_assistant` 组装内容块：先放 reasoning（若有，str 包成 ReasoningContent），再放 TextContent，最后扩展 tool_calls；角色固定为 assistant；`meta` 缺省空 dict，`name` 缺省 None。

**`haystack/dataclasses/chat_message.py · 第 506–539 行`（真实源码）**

```python
    def from_assistant(
        cls,
        text: str | None = None,
        meta: dict[str, Any] | None = None,
        name: str | None = None,
        tool_calls: list[ToolCall] | None = None,
        *,
        reasoning: str | ReasoningContent | None = None,
    ) -> "ChatMessage":
        """
        Create a message from the assistant.

        :param text: The text content of the message.
        :param meta: Additional metadata associated with the message.
        :param name: An optional name for the participant. This field is only supported by OpenAI.
        :param tool_calls: The Tool calls to include in the message.
        :param reasoning: The reasoning content to include in the message.
        :returns: A new ChatMessage instance.
        :raises TypeError: If `reasoning` is not a string or ReasoningContent object.
        """
        content: list[ChatMessageContentT] = []
        if reasoning:
            if isinstance(reasoning, str):
                content.append(ReasoningContent(reasoning_text=reasoning))
            elif isinstance(reasoning, ReasoningContent):
                content.append(reasoning)
            else:
                raise TypeError(f"reasoning must be a string or a ReasoningContent object, got {type(reasoning)}")
        if text is not None:
            content.append(TextContent(text=text))
        if tool_calls:
            content.extend(tool_calls)

        return cls(_role=ChatRole.ASSISTANT, _content=content, _meta=meta or {}, _name=name)
```

`from_tool` 构造 tool 角色消息：`tool_result` 与 `origin`（原 ToolCall）绑定，`error` 标记本次工具调用是否失败；结果内容块进 content 列表。

**`haystack/dataclasses/chat_message.py · 第 542–562 行`（真实源码）**

```python
    def from_tool(
        cls,
        tool_result: ToolCallResultContentT,
        origin: ToolCall,
        error: bool = False,
        meta: dict[str, Any] | None = None,
    ) -> "ChatMessage":
        """
        Create a message from a Tool.

        :param tool_result: The result of the Tool invocation.
        :param origin: The Tool call that produced this result.
        :param error: Whether the Tool invocation resulted in an error.
        :param meta: Additional metadata associated with the message.
        :returns: A new ChatMessage instance.
        """
        return cls(
            _role=ChatRole.TOOL,
            _content=[ToolCallResult(result=tool_result, origin=origin, error=error)],
            _meta=meta or {},
        )
```

`_to_dict` 产出 `role / meta / name / content` 四键，content 逐块序列化；`from_dict` 兼容旧版下划线字段（`_content` 等），缺 `role` 抛带角色清单与收到键名的 ValueError，缺 `content` 抛 ValueError，content 类型不符抛 TypeError；角色通过 `ChatRole(...)` 校验，未知角色抛 ValueError。

**`haystack/dataclasses/chat_message.py · 第 586–632 行`（真实源码）**

```python
    def _to_dict(self, *, for_trace: bool = False) -> dict[str, Any]:
        """Serialize the message, optionally redacting binary payloads in its content and tool results."""
        return {
            "role": self._role.value,
            "meta": self._meta,
            "name": self._name,
            "content": [_serialize_content_part(part, for_trace=for_trace) for part in self._content],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChatMessage":
        """
        Creates a new ChatMessage object from a dictionary.

        :param data:
            The dictionary to build the ChatMessage object.
        :returns:
            The created object.
        :raises ValueError: If the role or content is missing, or the role is invalid.
        :raises TypeError: If the content is not a string or a sequence of content-part dictionaries.
        """

        # Pydantic dataclass dumps and pre-2.12 messages use underscore-prefixed fields.
        if "content" not in data and "_content" in data:
            fields = ("role", "content", "name", "meta")
            data = {key: data[f"_{key}"] for key in fields if f"_{key}" in data}

        # NOTE: this verbose error message provides guidance to LLMs when creating invalid messages during agent runs
        if "role" not in data:
            raise ValueError(
                "The `role` field is required in the message dictionary. "
                f"Expected a dictionary with 'role' field containing one of: {[role.value for role in ChatRole]}. "
                f"Common roles are 'user' (for user messages) and 'assistant' (for AI responses). "
                f"Received dictionary with keys: {list(data.keys())}"
            )
        if "content" not in data:
            raise ValueError(f"Missing 'content' or '_content' in serialized ChatMessage: `{data}`")

        serialized_content = data["content"]
        if isinstance(serialized_content, str):
            content: list[ChatMessageContentT] = [TextContent(text=serialized_content)]  # pre-2.9 format
        elif isinstance(serialized_content, Sequence):
            content = [_deserialize_content_part(serialized_part) for serialized_part in serialized_content]
        else:
            raise TypeError(f"Unsupported content type in serialized ChatMessage: `{serialized_content}`")

        return cls(_role=ChatRole(data["role"]), _content=content, _name=data.get("name"), _meta=data.get("meta") or {})
```

mini `from_assistant` 与 `from_tool` 外形对齐真实：文本进 TextContent，tool_calls 扩展；tool 消息内容块为 `ToolCallResult(result, origin, error)`。

**`mini_haystack/datatypes.py · 第 269–292 行`（mini 内核）**

```python
    @classmethod
    def from_assistant(
        cls,
        text: str | None = None,
        meta: dict[str, Any] | None = None,
        name: str | None = None,
        tool_calls: list[ToolCall] | None = None,
    ) -> "ChatMessage":
        content: list[Any] = []
        if text is not None:
            content.append(TextContent(text=text))
        if tool_calls:
            content.extend(tool_calls)
        return cls(ChatRole.ASSISTANT, content, meta or {}, name)

    @classmethod
    def from_tool(
        cls,
        tool_result: Any,
        origin: ToolCall,
        error: bool = False,
        meta: dict[str, Any] | None = None,
    ) -> "ChatMessage":
        return cls(ChatRole.TOOL, [ToolCallResult(result=tool_result, origin=origin, error=error)], meta or {})
```

mini `to_dict` 输出 `role / meta / name / content`，文本块编码 `{"text": ...}`、工具调用 `{"tool_call": ...}`、工具结果 `{"tool_call_result": ...}`；`from_dict` 缺 `role` 抛 `KeyError: 'role'`（真实侧抛 ValueError，属两侧口径差），再按块类型重建。

**`mini_haystack/datatypes.py · 第 294–328 行`（mini 内核）**

```python
    def to_dict(self) -> dict[str, Any]:
        """与真实 haystack 3.6.0 ChatMessage.to_dict 同形：{role, meta, name, content[]}。
        内容块序列化：文本 → {"text": ...}；工具调用 → {"tool_call": {...}}；工具结果 → {"tool_call_result": {...}}。
        """
        content: list[dict[str, Any]] = []
        for c in self._content:
            if isinstance(c, TextContent):
                content.append({"text": c.text})
            elif isinstance(c, ToolCall):
                content.append({"tool_call": c.to_dict()})
            elif isinstance(c, ToolCallResult):
                content.append({"tool_call_result": c.to_dict()})
            else:  # pragma: no cover - 仅用于兜底
                content.append({"text": str(c)})
        return {
            "role": self._role.value,
            "meta": dict(self._meta),
            "name": self._name,
            "content": content,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChatMessage":
        if "role" not in data:
            raise KeyError("role")
        role = ChatRole.from_str(data["role"])
        content: list[Any] = []
        for item in data.get("content", []):
            if "tool_call" in item:
                content.append(ToolCall.from_dict(item["tool_call"]))
            elif "tool_call_result" in item:
                content.append(ToolCallResult.from_dict(item["tool_call_result"]))
            elif "text" in item:
                content.append(TextContent(text=item["text"]))
        return cls(role, content, data.get("meta") or {}, data.get("name"))
```

**序列化与角色口径**：

| 项 | 真实 3.6.0 | mini |
|---|---|---|
| to_dict 键 | `role`、`meta`、`name`、`content` | 同左 |
| 往返 | to_dict → from_dict 再 to_dict 相等 | 同左 |
| 缺 role 异常 | `ValueError`（含角色清单与收到键名） | `KeyError: 'role'` |
| 未知 role | `ValueError`（`ChatRole` 枚举校验） | `ValueError: Unknown chat role 'robot'...` |
| tool 消息文本 | `text` 为 None，结果在 `tool_call_result.result`，name 为工具名 | 同左 |

**多轮历史管理**：裁剪时 system 消息永远保留在最前，其余按轮次从尾部保留；摘要压缩把旧消息合并成一条 system 摘要消息；ChatPromptBuilder 把历史消息注入后，生成器实际看到的消息数可能少于初始历史（被裁剪/压缩）。

**内容块结构**：一条消息的 `content` 是列表而不是单一字符串，因为助手消息可以同时承载文本、推理内容与多个工具调用；文本块是 `TextContent`，工具调用块是 `ToolCall`（含工具名、参数、调用 id），工具结果块是 `ToolCallResult`（含结果、origin 关联、error 标志）。`text` 是便捷属性，只汇总文本块；纯工具调用或纯工具结果消息的 `text` 为 None。`meta` 存放模型相关元信息（如 usage、模型名），`name` 是可选参与者名，部分模型提供方才支持。

**角色语义与序列化**：`user` 承载用户提问与外部输入，`assistant` 承载模型回复与 tool_calls，`system` 承载系统约束与裁剪后的摘要，`tool` 只在助手发起工具调用后出现，结果必须通过 `origin` 回链到对应 `ToolCall`。序列化时角色取枚举值字符串，内容块按类型编码成字典；`from_dict` 优先识别 `tool_call` / `tool_call_result` 键，否则按 `text` 块重建。往返一致性意味着 to_dict 产出的字典再喂回 from_dict，应得到等价消息；反向不强制：手工构造的字典缺字段或带未知角色时按上面的失败路径报错。多轮对话在进入生成器之前通常经过裁剪或压缩，历史长度受上下文预算约束，这与第 15 章的上下文预算机制衔接。

**多轮管理的工程取舍**：保留全部历史会随轮次线性增长上下文，容易撞预算上限并稀释模型注意力；裁剪保留 system 首条与最近若干轮，实现简单但会丢失早期上下文；摘要压缩把旧消息归并成一条系统摘要，保留语义但引入摘要误差。实际链路常组合使用：先摘要压缩更早的历史，再裁剪超出预算的尾部轮次。ChatPromptBuilder 把整理后的历史与当前查询拼进消息列表后交给生成器，因此生成器看到的用户消息数可能少于原始历史条数。消息协议层保证序列化可往返，是持久化会话、跨进程传递对话历史与做评测快照的基础；面试中应能说明四类角色的产出方、内容块类型与 tool 消息的回链关系。

### 四、动手验证

demo 文件：`demos/demo_18_multi_turn_chat.py`。执行：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_18
```

快照关键口径：

- 四角色齐全：user / assistant / system / tool；消息带 text / meta / name；tool 消息 text 为 None，结果在 `tool_call_result.result`（`"{'total': 241.0}"`），name 为 `estimate_bom`。
- to_dict 形状键 `['content', 'meta', 'name', 'role']`；to_dict → from_dict 往返相等 True。
- 历史裁剪：完整 9 条 → 裁剪后 7 条（system 1 条 + 最近 3 轮 6 条）；保留首条 user "那铝件呢？"；裁掉 2 条；system 永远保留最前。
- 摘要压缩：旧消息压成 1 条 system 摘要，被压 2 条，压缩后 8 条。
- ChatPromptBuilder 注入：最终 messages 9 条，生成器看到 5 条用户消息；回复 meta.usage `{'prompt_tokens': 13, 'completion_tokens': 5, 'total_tokens': 18}`。
- 错误路径：非法 role 抛 `ValueError: Unknown chat role 'robot'. Supported roles are: ['user', 'system', 'as...`；from_dict 未知 role 字符串同；from_dict 缺 role：mini 抛 `KeyError: 'role'`（真实侧抛 ValueError）。真实侧 to_dict/from_dict 往返、角色清单与 tool 消息结构与 mini 一致。

**改一改练习**：

1. 构造一条带 tool_calls 的 assistant 消息与一条对应 tool 结果消息，跑 to_dict → from_dict 往返，检查 origin 与 error 是否保留。
2. 把历史扩到 12 条，调整保留轮数，记录裁剪前后消息数与被裁掉的角色分布。

### 五、自测题与答案

1. `ChatMessage.to_dict` 的四个顶层键是什么？
答：`role`、`meta`、`name`、`content`；`content` 是内容块列表，文本块编码 `{"text": ...}`，工具调用/结果块分别编码 `tool_call` / `tool_call_result`。

2. tool 角色消息的文本字段与结果分别在哪里？
答：`text` 为 None；结果在 `tool_call_result.result`，`error` 标记失败，`origin` 关联原 ToolCall；`name` 为工具名。

3. `from_dict` 缺少 `role` 字段时，mini 与真实侧分别抛什么？
答：mini 抛 `KeyError: 'role'`；真实侧抛 ValueError，文案包含支持的角色清单与收到的字典键名。

4. 历史裁剪时 system 消息如何处理？
答：system 消息永远保留在消息列表最前，其余消息按最近轮次从尾部保留，中间旧消息被裁掉；摘要压缩则把旧消息合并成一条 system 摘要。

5. `from_assistant` 的 `tool_calls` 参数与 `text` 参数在内容块上的顺序是什么？
答：先放 reasoning（若有），再放 TextContent，最后扩展 tool_calls；角色固定 assistant，meta 缺省空 dict。

# 第五篇 评测与生产化

> 前四篇把一条 RAG 管线的「数据 → 组件 → 调度 → 检索 → 生成」拆完了，本篇回答工程落地的最后四个问题：检索回来的文档准不准、生成的答案可不可信、权限与注入怎么防、上线之后怎么观测和降级。第 22–23 章讲离线评测组件（MRR / Recall / AEM / Faithfulness / Schema 校验），第 24 章讲过滤器策略、ACL、Prompt 注入隔离与 Secret 脱敏，第 25 章讲配置外置、生命周期、并发与降级，第 26 章讲 Tracer 与 span，第 27 章用一条合同条款问答管线把前四篇串成闭环，第 28 章复盘四个真实踩坑。所有实测数字、输出键与异常文案均来自 `outputs/expected/demo_24..demo_29` 快照，源码口径以 haystack-ai 3.6.0 只读副本为准。

## 第 22 章 检索评测：MRR 与 Recall

### 一、本章目标与前置

本章目标是掌握 Haystack 检索评测的两个标准组件：`DocumentMRREvaluator`（平均倒数排名）与 `DocumentRecallEvaluator`（命中率召回），能讲清它们的输入契约、输出键、比较字段、`top_k` 截断语义、错误路径，以及「评测器本身也是管线组件」这一设计。

前置知识：第 1 章的 `Document` 数据基元（`content` / `id` / `meta`）、第 11–12 章的 BM25 与混合检索结果形态。评测组件的输入是「成对列表」：`ground_truth_documents` 与 `retrieved_documents` 都是 `list[list[Document]]`，外层长度等于题目条数，内层是该题的期望文档集合与实际检索文档集合。评测只做文档集合的比对，不关心检索器内部用了 BM25 还是向量检索，因此检索器与评测器解耦——换检索器时评测集可以复用。

面试中容易被追问的三个点：MRR 只看**第一个**命中文档的排名；Recall 分 SINGLE_HIT / MULTI_HIT 两种口径；比较字段默认是 `content`，而生产上更稳的口径是 `id` 或稳定业务键（meta 字段）。

评测集构造本身也是工程环节：ground truth 要按「题目 → 期望文档集合」成对整理，每条期望文档至少要有一个可比较的稳定标识；评测器不清洗、不做语义归一化，所以文档版本、切分口径、嵌入器替换都会改变分数，回归对比时必须固定同一套文档快照。MRR 偏向首位排序质量，适合问答、单文档命中场景；MULTI_HIT Recall 偏向覆盖度，适合需要多条款、多段落综合作答的场景，两者互补而不是互相替代。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| MRR（Mean Reciprocal Rank） | 每题取第一个命中相关文档的倒数排名 `1/(rank+1)`，未命中记 0，总分取各题均值；`rank` 从 1 起算 | `components/evaluators/document_mrr.py` |
| Recall（召回率） | 期望文档被检索进来的比例；SINGLE_HIT 任一命中即 1，MULTI_HIT 按命中数 / 期望数计算 | `components/evaluators/document_recall.py` |
| `document_comparison_field` | 两文档判等所用字段：`content` / `id` / `meta.<key>`（支持嵌套点号） | 两个评测器构造器参数 |
| `top_k` | 评测截断位置；只取每题检索结果前 k 条参与打分，得到 MRR@k / Recall@k；必须是正整数或 `None` | 评测器构造器参数 |
| `individual_scores` | 逐题得分列表，与题目一一对应；`score` 是其均值 | 评测器 `run` 输出键 |

### 三、真实源码逐段讲解

先看真实 3.6.0 的 MRR 评测器构造器与比较值提取逻辑。构造器只保存两个配置：比较字段与截断位置，并在构造期拒绝非法 `top_k`；`_get_comparison_value` 负责把 `Document` 映射成可比较的标量。

**`haystack/components/evaluators/document_mrr.py · 第 13–68 行`（真实源码）**

````python
class DocumentMRREvaluator:
    """
    Evaluator that calculates the mean reciprocal rank of the retrieved documents.

    MRR measures how high the first retrieved document is ranked.
    Each question can have multiple ground truth documents and multiple retrieved documents.

    `DocumentMRREvaluator` doesn't normalize its inputs, the `DocumentCleaner` component
    should be used to clean and normalize the documents before passing them to this evaluator.

    Usage example:
    ```python
    from haystack import Document
    from haystack.components.evaluators import DocumentMRREvaluator

    evaluator = DocumentMRREvaluator()
    result = evaluator.run(
        ground_truth_documents=[
            [Document(content="France")],
            [Document(content="9th century"), Document(content="9th")],
        ],
        retrieved_documents=[
            [Document(content="France")],
            [Document(content="9th century"), Document(content="10th century"), Document(content="9th")],
        ],
    )
    print(result["individual_scores"])
    # [1.0, 1.0]
    print(result["score"])
    # 1.0
    ```
    """

    def __init__(self, document_comparison_field: str = "content", *, top_k: int | None = None) -> None:
        """
        Create a DocumentMRREvaluator component.

        :param document_comparison_field:
            The Document field to use for comparison. Possible options:
            - `"content"`: uses `doc.content`
            - `"id"`: uses `doc.id`
            - A `meta.` prefix followed by a key name: uses `doc.meta["<key>"]`
              (e.g. `"meta.file_id"`, `"meta.page_number"`)
              Nested keys are supported (e.g. `"meta.source.url"`).
        :param top_k:
            If set, only the first `top_k` retrieved documents of each question are scored, which gives the
            metric at cutoff k (for example, `top_k=10` gives MRR@10). Must be a positive integer.
            Defaults to `None`, which scores all retrieved documents.
        :raises ValueError:
            If `top_k` is not a positive integer or `None`.
        """
        if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1):
            msg = f"top_k must be a positive integer or None, got {top_k!r}."
            raise ValueError(msg)
        self.document_comparison_field = document_comparison_field
        self.top_k = top_k
````

契约要点：`document_comparison_field` 默认 `"content"`，`top_k` 默认 `None`（不截断）。比较字段以 `meta.` 前缀走嵌套取值；取不到（`None` 或空串）的真值不参与匹配。失败路径上，构造期 `top_k` 不是正整数也不是 `None`（含 `bool`，因为 `True` 是 `int` 子类但语义非法）时抛 `ValueError: top_k must be a positive integer or None, got ...`。

再看 Recall 的模式枚举与类定义。3.6.0 的 `RecallMode` 只有两个成员：`SINGLE_HIT = "single_hit"`、`MULTI_HIT = "multi_hit"`，**没有** ALL 之类的第三种模式；字符串模式经 `from_str` 归一化，非法字符串抛 `ValueError: Unknown recall mode ...`。

**`haystack/components/evaluators/document_recall.py · 第 15–42 行`（真实源码）**

```python
class RecallMode(Enum):
    """
    Enum for the mode to use for calculating the recall score.
    """

    # Score is based on whether any document is retrieved.
    SINGLE_HIT = "single_hit"
    # Score is based on how many documents were retrieved.
    MULTI_HIT = "multi_hit"

    def __str__(self) -> str:
        return self.value

    @staticmethod
    def from_str(string: str) -> "RecallMode":
        """
        Convert a string to a RecallMode enum.
        """
        enum_map = {e.value: e for e in RecallMode}
        mode = enum_map.get(string)
        if mode is None:
            msg = f"Unknown recall mode '{string}'. Supported modes are: {list(enum_map.keys())}"
            raise ValueError(msg)
        return mode


@component
class DocumentRecallEvaluator:
```

mini 侧与真实同构：枚举同样只有两个成员，`_comparison_value` 复用同一套 `content` / `id` / `meta.` 规则；差异在于 mini 把 `_validate_top_k` 与比较值函数集中在模块内，真实侧分散在各组件里。

**`mini_haystack/evaluators.py · 第 32–65 行`（mini 内核）**

```python
class RecallMode(str, Enum):
    SINGLE_HIT = "single_hit"
    MULTI_HIT = "multi_hit"

    def __str__(self) -> str:
        return self.value

    @staticmethod
    def from_str(string: str) -> "RecallMode":
        mapping = {e.value: e for e in RecallMode}
        if string not in mapping:
            raise ValueError(f"Unknown recall mode '{string}'. Supported modes are: {list(mapping.keys())}")
        return mapping[string]


def _validate_top_k(top_k: Any) -> None:
    if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1):
        raise ValueError(f"top_k must be a positive integer or None, got {top_k!r}.")


def _comparison_value(doc: Document, field: str) -> Any:
    if field == "content":
        return doc.content
    if field == "id":
        return doc.id
    if field.startswith("meta."):
        value: Any = doc.meta
        for part in field[5:].split("."):
            if not isinstance(value, dict) or part not in value:
                return None
            value = value[part]
        return value
    raise ValueError(f"Unsupported document_comparison_field: '{field}'. Use 'content', 'id', or 'meta.<key>'.")

```

运行期契约与失败路径对照如下表：

| 维度 | 真实 3.6.0 | mini_haystack | 失败路径 |
|---|---|---|---|
| 输入校验 | 两列表任一为空 → ValueError；长度不等 → ValueError | 同 | `ground_truth_documents and retrieved_documents must be provided.`；`The length of ... must be the same.` |
| 空比较值 | 真值为 `""`/`None` 跳过，不计入匹配集合 | 同 | 静默跳过，不报错 |
| 输出键 | `score`、`individual_scores` | 同 | 输出里**没有** `mode` 键，模式只进 `init_parameters` |
| 传 `None` | `len(None)` 先抛 `TypeError`（非评测器自定义文案） | 同 | 属于调用方契约错误，不是评测集为空的 ValueError |

设计取舍：MRR 对「第一个命中排多高」敏感，适合衡量首位答案质量；MULTI_HIT Recall 衡量覆盖度，适合多文档综合题。两者都不做语义归一化——文档差一个字就判不等，所以评测集构造时要固定文档版本，避免把检索波动和文档修订混在一起。

### 四、动手验证

演示文件：`demos/demo_24_retrieval_eval.py`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_24
```

快照关键输出（逐字摘自 `outputs/expected/demo_24_retrieval_eval.txt`）：

- 5 条 QA，BM25 top_k=3，ground truth 条数 / 每条期望数：`(5, [1, 1, 1, 2, 2])`。
- MRR(content) 与 MRR(id)：`(1.0, [1.0, 1.0, 1.0, 1.0, 1.0])`，同一文档池下两种字段结果一致。
- Recall SINGLE_HIT：`(1.0, [1.0, 1.0, 1.0, 1.0, 1.0])`；MULTI_HIT：`(0.9, [1.0, 1.0, 1.0, 1.0, 0.5])`；字符串 `"multi_hit"` 与枚举 `MULTI_HIT` 等价。
- top_k 截断：MRR(top_k=1)、MRR(top_k=2) 均为 1.0，满足「top_k 越小分数不升（单调非增）」。
- 按 `meta.key` 比较：第 2 名命中 → MRR 0.5。
- 评测器作管线节点：顶层键 `['mrr', 'recall']`，管线内 `mrr.score` 与直接调用相等。
- AEM 对照：`([1, 0, 1], 0.666667)`，`'241.0' ≠ '241'`。
- 错误路径快照：`top_k=0` → `ValueError: top_k must be a positive integer or None, got 0.`；`top_k=True` → 同文案 `got True.`；空列表 → `ValueError: ground_truth_documents and retrieved_documents must be provided.`；长度不一致 → `ValueError: The length of ground_truth_documents and retrieved_documents must be the sam...`；非法模式 → `ValueError: Unknown recall mode 'first_hit'. Supported modes are: ['single_hit', 'multi_...`；非法字段 → `ValueError: Unsupported document_comparison_field: 'title'. Use 'content', 'id', or 'met...`。

改一改练习：

1. 把第 4 题（两条期望文档）的检索结果里第二条期望文档删掉，观察 MULTI_HIT 个体分从 1.0 降到 0.5，而 SINGLE_HIT 仍为 1.0。
2. 把比较字段从 `id` 改成 `content`，再人为改写一条文档内容，体会 content 口径为何脆弱。

### 五、自测题与答案

1. MRR 对一条题目的检索结果 `[无关, 相关A, 相关B]`（排名 1、2、3），该题 MRR 个体分是多少？
答：`1/2 = 0.5`，MRR 只取第一个命中（排名 2）的倒数。

2. `RecallMode` 在 3.6.0 中有哪几个成员？传字符串 `"first_hit"` 会发生什么？
答：只有 `SINGLE_HIT`（`single_hit`）与 `MULTI_HIT`（`multi_hit`）；非法字符串经 `from_str` 抛 `ValueError: Unknown recall mode ...`。

3. 评测器输出字典里为什么找不到 `mode` 这个键？
答：模式只保存在构造器 `init_parameters` 中参与序列化，`run` 的输出键只有 `score` 与 `individual_scores`。

4. 为什么生产评测建议用 `id` 或稳定业务键做比较字段，而不是默认的 `content`？
答：`content` 口径对文档逐字敏感，清洗、切分或措辞修订都会改变判等结果；`id` / meta 业务键在文档版本变化时保持稳定，评测分数更能反映检索本身的波动。

5. 评测器能否挂进 `Pipeline` 作为节点？输入输出端口由什么决定？
答：可以；评测器是 `@component`，输入端口来自 `run` 签名注解（`ground_truth_documents`、`retrieved_documents`），输出端口来自 `@component.output_types` 声明的 `score` / `individual_scores`。

## 第 23 章 端到端生成评测与结构化校验

### 一、本章目标与前置

检索评测只看「文档进没进来」，本章把评测延伸到生成侧：掌握 `AnswerExactMatchEvaluator`（逐字精确匹配）、LLM-as-judge 的 `FaithfulnessEvaluator`（忠实度），以及 `JsonSchemaValidator`（模型输出结构化校验）。同时给出自定义评测组件的写法（关键词覆盖），并讲清端到端评测为什么要把检索指标与生成指标分开看。

前置知识：第 16 章 PromptBuilder、第 17 章 MockChatGenerator、第 19 章工具与 JSON Schema。端到端一条管线跑 4 条 query，分别记录检索 top3 与预测答案，再喂给评测组件；评测集的 ground truth 是人工或上游给定的标准答案文档 / 答案文本。

本章要建立的工程判断：逐字匹配（AEM）会把「答得对但换了说法」判 0，所以线上通常需要 AEM + 关键词覆盖 + 忠实度多指标互补；忠实度评测依赖裁判模型返回约定 JSON，解析失败要有 `raise_on_failure` 的兜底策略；Schema 校验只卡最后一条消息，校验失败的纠错消息可以回灌给生成器形成自愈环。

多指标互补的逻辑是：AEM 卡住「答案是否与标准答案一致」，关键词覆盖卡住「关键事实要素有没有落到答案里」，忠实度卡住「答案是否被上下文支撑、有没有编造」。三者任一塌陷都指向不同环节：AEM 低而覆盖高多半是措辞差异，覆盖低多半是检索或理解问题，忠实度低则是生成环节脱离了上下文。裁判模型本身也要被评测：它的回复必须是约定 JSON，缺键、不等长、非列表都属于解析失败，这些失败路径在接入真实 OpenAI 兼容客户端时同样存在。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| AEM（Answer Exact Match） | 预测答案与标准答案逐字全等记 1，否则记 0；不做大小写、空白、数值归一化 | `components/evaluators/answer_exact_match.py` |
| FaithfulnessEvaluator | LLM 裁判把答案拆成 statements 并逐条打分；题分 = 语句分均值，空语句记 0 | `components/evaluators/faithfulness.py` |
| `raise_on_failure` | 裁判调用失败 / JSON 非法时：True 抛异常；False 记 `status="error"`、`score=nan` 并剔除出均分 | Faithfulness 构造器参数 |
| JsonSchemaValidator | 校验消息文本是否符合 JSON Schema；合法走 `validated`，违规走 `validation_error` | `components/validators/json_schema.py` |
| 关键词覆盖 | 自定义评测：参考答案关键词在预测答案中的覆盖率，弥补 AEM 对措辞过度敏感 | 教学组件 `KeywordCoverageEvaluator` |

### 三、真实源码逐段讲解

先看 AEM 评测器。它的规则极简：两列表等长非空，逐对 `truth == predicted`，个体分 0/1，总分是均值；`_normalize_answer` 恒等返回原文，即不做任何归一化。

**`haystack/components/evaluators/answer_exact_match.py · 第 11–60 行`（真实源码）**

````python
class AnswerExactMatchEvaluator:
    """
    An answer exact match evaluator class.

    The evaluator that checks if the predicted answers matches any of the ground truth answers exactly.
    The result is a number from 0.0 to 1.0, it represents the proportion of predicted answers
    that matched one of the ground truth answers.
    There can be multiple ground truth answers and multiple predicted answers as input.


    Usage example:
    ```python
    from haystack.components.evaluators import AnswerExactMatchEvaluator

    evaluator = AnswerExactMatchEvaluator()
    result = evaluator.run(
        ground_truth_answers=["Berlin", "Paris"],
        predicted_answers=["Berlin", "Lyon"],
    )

    print(result["individual_scores"])
    # [1, 0]
    print(result["score"])
    # 0.5
    ```
    """

    @component.output_types(individual_scores=list[int], score=float)
    def run(self, ground_truth_answers: list[str], predicted_answers: list[str]) -> dict[str, Any]:
        """
        Run the AnswerExactMatchEvaluator on the given inputs.

        The `ground_truth_answers` and `retrieved_answers` must have the same length.

        :param ground_truth_answers:
            A list of expected answers.
        :param predicted_answers:
            A list of predicted answers.
        :returns:
            A dictionary with the following outputs:
            - `individual_scores` - A list of 0s and 1s, where 1 means that the predicted answer matched one of the
                ground truth.
            - `score` - A number from 0.0 to 1.0 that represents the proportion of questions where any predicted
                         answer matched one of the ground truth answers.
        """
        if len(ground_truth_answers) == 0 or len(predicted_answers) == 0:
            raise ValueError("ground_truth_answers and predicted_answers must be provided.")

        if not len(ground_truth_answers) == len(predicted_answers):
            raise ValueError("The length of ground_truth_answers and predicted_answers must be the same.")
````

再看忠实度评测器的类声明与构造器契约。真实侧 `FaithfulnessEvaluator` 继承 `LLMEvaluator`；构造器参数含 `examples`（few-shot）、`progress_bar`、`raise_on_failure`、`chat_generator`、`max_workers`。真实侧不传 `chat_generator` 时默认走 OpenAI JSON 模式；mini 侧无默认客户端，必须显式传入，否则构造期抛错。

**`haystack/components/evaluators/faithfulness.py · 第 54–99 行`（真实源码）**

````python
class FaithfulnessEvaluator(LLMEvaluator):
    """
    Evaluator that checks if a generated answer can be inferred from the provided contexts.

    An LLM separates the answer into multiple statements and checks whether the statement can be inferred from the
    context or not. The final score for the full answer is a number from 0.0 to 1.0. It represents the proportion of
    statements that can be inferred from the provided contexts.

    Usage example:
    ```python
    from haystack.components.evaluators import FaithfulnessEvaluator

    questions = ["Who created the Python language?"]
    contexts = [
        [(
            "Python, created by Guido van Rossum in the late 1980s, is a high-level general-purpose programming "
            "language. Its design philosophy emphasizes code readability, and its language constructs aim to help "
            "programmers write clear, logical code for both small and large-scale software projects."
        )],
    ]
    predicted_answers = [
        "Python is a high-level general-purpose programming language that was created by George Lucas."
    ]
    evaluator = FaithfulnessEvaluator()
    result = evaluator.run(questions=questions, contexts=contexts, predicted_answers=predicted_answers)

    print(result["individual_scores"])
    # [0.5]
    print(result["score"])
    # 0.5
    print(result["results"])
    # [{'statements': ['Python is a high-level general-purpose programming language.',
    # 'Python was created by George Lucas.'], 'statement_scores': [1, 0], 'score': 0.5,
    # 'status': 'evaluated'}]
    ```
    """

    def __init__(
        self,
        examples: list[dict[str, Any]] | None = None,
        progress_bar: bool = True,
        raise_on_failure: bool = True,
        chat_generator: ChatGenerator | None = None,
        *,
        max_workers: int = 1,
    ) -> None:
````

忠实度的运行期契约：输入 `questions` / `contexts` / `predicted_answers` 三个等长非空列表；裁判回复必须含 `statements` 与 `statement_scores` 两个键；两者都必须是列表且长度相等；空语句列表题分记 0。缺键、不等长、非列表在 `raise_on_failure=True`（默认）下抛 ValueError；`False` 时该题记 `status="error"`、`score=nan`、meta 为空，总分只对有效项取均值。

结构化校验组件的契约如下。`JsonSchemaValidator` 输入 `messages`（消息列表）、`json_schema`（可构造期给默认值，也可运行期覆盖）、`error_template`；**只校验最后一条消息**的文本。

**`haystack/components/validators/json_schema.py · 第 29–70 行`（真实源码）**

````python
class JsonSchemaValidator:
    """
    Validates JSON content of `ChatMessage` against a specified [JSON Schema](https://json-schema.org/).

    If JSON content of a message conforms to the provided schema, the message is passed along the "validated" output.
    If the JSON content does not conform to the schema, the message is passed along the "validation_error" output.
    In the latter case, the error message is constructed using the provided `error_template` or a default template.
    These error ChatMessages can be used by LLMs in Haystack 2.x recovery loops.

    Usage example:

    ```python
    from haystack import Pipeline
    from haystack.components.generators.chat import OpenAIResponsesChatGenerator
    from haystack.components.joiners import BranchJoiner
    from haystack.components.validators import JsonSchemaValidator
    from haystack import component
    from haystack.dataclasses import ChatMessage


    @component
    class MessageProducer:

        @component.output_types(messages=list[ChatMessage])
        def run(self, messages: list[ChatMessage]) -> dict:
            return {"messages": messages}


    p = Pipeline()
    p.add_component(
        "llm", OpenAIResponsesChatGenerator(generation_kwargs={"text": {"format": {"type": "json_object"}}})
    )
    p.add_component("schema_validator", JsonSchemaValidator())
    p.add_component("joiner_for_llm", BranchJoiner(list[ChatMessage]))
    p.add_component("message_producer", MessageProducer())

    p.connect("message_producer.messages", "joiner_for_llm")
    p.connect("joiner_for_llm", "llm")
    p.connect("llm.replies", "schema_validator.messages")
    p.connect("schema_validator.validation_error", "joiner_for_llm")

    result = p.run(data={
````

mini 侧校验器不依赖 `jsonschema` 库，内置 `type` / `required` / `properties` / `items` / `enum` / `minimum` / `maximum` 的递归检查；输出端口同样是 `validated` 与 `validation_error` 两个。

**`mini_haystack/validators.py · 第 99–137 行`（mini 内核）**

```python
    @component.output_types(validated=list[ChatMessage], validation_error=list[ChatMessage])
    def run(
        self,
        messages: list[ChatMessage],
        json_schema: dict[str, Any] | None = None,
        error_template: str | None = None,
    ) -> dict[str, Any]:
        schema = json_schema or self.json_schema
        if not schema:
            raise ValueError("JsonSchemaValidator requires a json_schema either at init or at run time.")
        template = error_template or self.error_template
        if not messages:
            raise ValueError("JsonSchemaValidator requires at least one message to validate.")
        # 与真实对齐：只校验**最后一条**消息的文本
        msg = messages[-1]
        text = msg.text
        if text is None:
            raise ValueError(f"The provided ChatMessage has no text. ChatMessage: {msg}")
        if not is_valid_json(text):
            return {
                "validation_error": [
                    ChatMessage.from_user(
                        f"The message '{text}' is not a valid JSON object. "
                        "Please provide only a valid JSON object in string format. "
                        "Don't use any markdown and don't add any comment."
                    )
                ]
            }
        data = json.loads(text)
        errs = _check(data, schema)
        if not errs:
            return {"validated": [msg]}
        err = "\n".join(errs)
        content = template.format(
            failing_json=text,
            error_message=err,
            json_schema=json.dumps(schema, ensure_ascii=False),
        )
        return {"validation_error": [ChatMessage.from_assistant(content)]}
```

指标口径与失败路径对照：

| 评测组件 | 输出键 | 典型失败路径 | 兜底策略 |
|---|---|---|---|
| AEM | `individual_scores`、`score` | 任一列表为空 / 长度不等 → ValueError | 评测集前置清洗，避免空答案 |
| Faithfulness | `individual_scores`、`score`、`results`、`meta` | 缺键 → `Missing expected keys in JSON`；不等长 → 一题一分一条；非列表 → 类型报错；缺输入参数 / 列表不一致 / 空列表均 ValueError | `raise_on_failure=False` 剔除失败题，均分只算有效项 |
| Schema 校验 | `validated` 或 `validation_error` | 无 schema → ValueError；空消息列表 → ValueError；最后一条无文本 → ValueError | 纠错消息回灌生成器重生成 |

### 四、动手验证

演示文件：`demos/demo_25_generation_e2e_eval.py`（另对照 `demos/demo_15_structured_tools.py` 的 Schema 校验部分）。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_25
```

快照关键输出（摘自 `outputs/expected/demo_25_generation_e2e_eval.txt`）：

- 端到端 4 条 query，第 2 题预测「铝件季度调价机制：每季度复核。」，标准答案「铝件按季度调价。」。
- AEM：`([1, 0, 1, 1], 0.75)`；关键词覆盖：`([1.0, 1.0, 1.0, 1.0], 1.0)`；诊断：第 2 题 AEM=0 但覆盖=1。
- 检索侧 Recall(MULTI_HIT)：`([1.0, 1.0, 1.0, 1.0], 1.0)`。
- Faithfulness：输出键 `['individual_scores', 'meta', 'results', 'score']`；每题 status/score：`[('evaluated', 1.0), ('evaluated', 0.5), ('evaluated', 1.0), ('evaluated', 0.0)]`；`individual_scores / 总分: ([1.0, 0.5, 1.0, 0.0], 0.625)`；`meta[0]` 键 `['finish_reason', 'index', 'model', 'usage']`。
- 错误路径：缺 `statement_scores` → `ValueError: Missing expected keys in JSON: ['statement_scores']. Got keys: ['statement...`；语句与分数不等长 → `ValueError: FaithfulnessEvaluator expected one score per statement, but received 2 sta...`；`statement_scores` 非列表 → `ValueError: FaithfulnessEvaluator expected statements and statement_scores to be l...`；缺 `predicted_answers` → `ValueError: LLM evaluator expected input parameter 'predicted_answers' but received on...`；三列表长度不一致 → `ValueError: LLM evaluator expects all input lists to have the same length but received...`；空列表 → `ValueError: LLM evaluator expects non-empty input lists but received empty lists for...`；`chat_generator=None` → `ValueError: FaithfulnessEvaluator requires a chat_generator in mini_haystack (no defau...`。
- `raise_on_failure=False`：失败题 status/score 为 `('error', 'nan')`，meta 为 `{}`；失败题剔除后总分 `(1.0, 1.0)`，individual 对应位置为 `nan`。
- demo_15 快照：合法 JSON → 输出键 `['validated']`；违规 → `['validation_error']`；最后一条不是 JSON 时返回 `from_user` 纠错提示；只看最后一条，前面消息是脏 JSON 也不影响校验。

改一改练习：

1. 给 `KeywordCoverageEvaluator` 增加「同义词表」参数，把「上调 / 上涨」视为同词，看第 2 题 AEM 仍为 0 而覆盖保持 1.0。
2. 故意让裁判回复缺 `statement_scores`，分别在 `raise_on_failure=True` 与 `False` 下观察异常与 `nan` 剔除行为。

### 五、自测题与答案

1. AEM 为什么把「铝件季度调价机制：每季度复核。」与「铝件按季度调价。」判成 0 分？
答：AEM 逐字全等才记 1，不做同义词、字数或语义归一化；两句措辞不同，故判 0。

2. FaithfulnessEvaluator 一题的 statements 为空列表，该题得分与 status 是什么？
答：题分记 0，status 为 `evaluated`（空语句列表不算失败，只是无可打分语句）。

3. `raise_on_failure=False` 时，失败题在 `individual_scores` 与总分中分别如何表现？
答：失败题记 `status="error"`、`score=nan`、meta 为 `{}`；总分从均值分母中剔除该题，只对有效项取均值。

4. JsonSchemaValidator 会校验消息列表里的历史消息吗？
答：不会；只校验最后一条消息的文本，历史脏消息不影响本次校验结论。

5. 端到端评测为什么要同时报检索指标（Recall）与生成指标（AEM / 忠实度）？
答：Recall 回答「答案文档进来没有」，生成指标回答「进来之后答案说得对不对、可不可信」；两者解耦，任一指标塌陷都能定位到检索层或生成层，单看一端会互相掩盖。

## 第 24 章 权限、过滤与安全

### 一、本章目标与前置

本章讲 RAG 上线后最容易出事的安全面：文档级权限（ACL 过滤）、过滤器策略（REPLACE / MERGE）、Prompt 注入隔离，以及凭证对象 `Secret` 的脱敏与序列化约束。前置知识：第 3 章过滤器 DSL（`== in >= and/or/not`、`meta.` 字段）、第 11 章检索器的 `filters` 与 `filter_policy` 参数。

工程上要建立三条防线：第一，权限条件写进检索器构造期 `filters`，不让运行期用户输入直接决定检索范围；第二，权限过滤与业务过滤必须用 MERGE 合并，避免运行期条件把 ACL 顶掉；第三，检索回来的文档是不可信输入，拼 prompt 前要做注入指令过滤或标记，凭证不能以明文 token 落进 YAML。

权限设计上还要分清两类过滤器：构造期过滤器是「部署期固化」的 ACL，例如只允许采购部门看到本部门条款；运行期过滤器是「本次查询」的业务条件，例如按年份、类别筛选项。两者生命周期不同，绝不能让运行期条件覆盖部署期条件。MERGE 合并时，比较过滤与逻辑过滤按四种组合拼接：两侧都是比较条件则同字段运行期优先、异字段 AND 并存；一侧比较一侧逻辑时，只有逻辑算子与默认算子（AND）匹配才把构造期条件并进去；两侧都是逻辑条件时，同为 AND 拼接条件，同为其他算子则嵌套一层 AND，算子不一致时构造期条件被忽略并记 warning。理解这套组合规则，才能解释 MERGE 下为什么同字段条件会被运行期顶掉、而异字段条件仍然生效。注入防护不能只靠 prompt 里写「不要执行文档指令」，文档内容在进入上下文之前就要经过拦截层；凭证侧则要区分「凭证本身」与「凭证引用」，env_var 方式只把变量名写进配置，明文在运行时解析。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| FilterPolicy.REPLACE | 默认策略：运行期 `filters` 整体替换构造期 `filters`，ACL 被顶掉即越权 | `document_stores/types/filter_policy.py` |
| FilterPolicy.MERGE | 两套条件以 AND 合并；同字段比较条件运行期优先，构造期条件保留 | 同上 |
| ACL 过滤 | 把部门 / 密级等权限条件写进过滤器，如 `meta.dept == 采购` | 检索器 `filters` 参数 |
| InstructionGuard | 教学组件：检索文档先过可疑短语拦截，命中的整段丢弃，再拼 prompt | demo_26 本地 `@component` |
| Secret | 凭证抽象：`from_token`（不可序列化）与 `from_env_var`（可序列化），repr 脱敏 | `utils/auth.py` |

### 三、真实源码逐段讲解

先看真实 3.6.0 的策略枚举。`FilterPolicy` 是普通 `Enum`（不是 str 枚举），`REPLACE` 运行期覆盖，`MERGE` 合并；`from_str` 做大小写归一化。

**`haystack/document_stores/types/filter_policy.py · 第 13–42 行`（真实源码）**

```python
class FilterPolicy(Enum):
    """
    Policy to determine how filters are applied in retrievers interacting with document stores.
    """

    # Runtime filters replace init filters during retriever run invocation.
    REPLACE = "replace"

    # Runtime filters are merged with init filters. When both filters are combined with `AND`, all of their
    # conditions apply (intersection). When an init and a runtime condition are on the same field and at least one
    # of the two filters is a comparison filter, the runtime condition takes precedence.
    MERGE = "merge"

    def __str__(self) -> str:
        return self.value

    @staticmethod
    def from_str(filter_policy: str) -> "FilterPolicy":
        """
        Convert a string to a FilterPolicy enum.

        :param filter_policy: The string to convert.
        :return: The corresponding FilterPolicy enum.
        """
        enum_map = {e.value.lower(): e for e in FilterPolicy}
        policy = enum_map.get(filter_policy.lower() if filter_policy else "")
        if policy is None:
            msg = f"Unknown FilterPolicy type '{filter_policy}'. Supported types are: {list(enum_map.keys())}"
            raise ValueError(msg)
        return policy
```

策略落地函数只认枚举成员：`apply_filter_policy` 在 `MERGE` 且两侧都有条件时按「比较 / 逻辑」四种组合合并，否则直接返回 `runtime_filters or init_filters`。注意签名只有 `filter_policy`、`init_filters`、`runtime_filters`、`default_logical_operator`，**没有** `validate_filters` 之类的额外参数。

**`haystack/document_stores/types/filter_policy.py · 第 322–365 行`（真实源码）**

```python
def apply_filter_policy(
    filter_policy: FilterPolicy,
    init_filters: dict[str, Any] | None = None,
    runtime_filters: dict[str, Any] | None = None,
    default_logical_operator: Literal["AND", "OR", "NOT"] = "AND",
) -> dict[str, Any] | None:
    """
    Apply the filter policy to the given initial and runtime filters to determine the final set of filters used.

    The function combines or replaces the initial and runtime filters based on the specified filter policy.

    :param filter_policy: The policy to apply when handling the filters. It can be one of the following:
        - `FilterPolicy.REPLACE`: Runtime filters will replace the initial filters.
        - `FilterPolicy.MERGE`: Runtime filters will be merged with the initial filters. If both filters are logical
          filters combined with `AND`, all of their conditions apply (intersection) and a warning is logged when
          they have conditions on the same field. If both are logical filters with the same operator other than
          `AND`, they are nested under an `AND`, so both apply with no precedence. If both are logical filters with
          different operators, the initial filters are ignored and only the runtime filters are used. If one is a
          comparison filter and the other a logical filter, they are combined only when the logical filter's
          operator matches `default_logical_operator`; otherwise the initial filters are ignored. When a comparison
          filter is combined, a runtime condition on a field that is also in the initial filters takes precedence
          over the initial one.
    :param init_filters: The initial filters set during the initialization of the relevant retriever.
    :param runtime_filters: The filters provided at runtime, usually during a query operation execution. These filters
                            can change for each query/retriever run invocation.
    :param default_logical_operator: The default logical operator to use when merging filters (non-legacy filters only).
    :returns: A dictionary containing the resulting filters based on the provided policy.
    """
    if filter_policy == FilterPolicy.MERGE and runtime_filters and init_filters:
        # now we merge filters
        if is_comparison_filter(init_filters) and is_comparison_filter(runtime_filters):
            return combine_two_comparison_filters(init_filters, runtime_filters, default_logical_operator)
        if is_comparison_filter(init_filters) and is_logical_filter(runtime_filters):
            return combine_init_comparison_and_runtime_logical_filters(
                init_filters, runtime_filters, default_logical_operator
            )
        if is_logical_filter(init_filters) and is_comparison_filter(runtime_filters):
            return combine_runtime_comparison_and_init_logical_filters(
                runtime_filters, init_filters, default_logical_operator
            )
        if is_logical_filter(init_filters) and is_logical_filter(runtime_filters):
            return combine_two_logical_filters(init_filters, runtime_filters)

    return runtime_filters or init_filters
```

关键坑位：真实检索器 `__init__` 原样保存 `filter_policy`，不做 `from_str` 归一化；传字符串 `"merge"` 时 `"merge" == FilterPolicy.MERGE` 为 False，条件不进入合并分支，静默退化成 REPLACE。mini 保留同一行为。

**`mini_haystack/document_store.py · 第 45–72 行`（mini 内核）**

```python
class FilterPolicy(Enum):
    REPLACE = "replace"
    MERGE = "merge"

    def __str__(self) -> str:
        return self.value

    @staticmethod
    def from_str(value: str) -> "FilterPolicy":
        mapping = {e.value.lower(): e for e in FilterPolicy}
        policy = mapping.get(value.lower() if value else "")
        if policy is None:
            raise ValueError(f"Unknown FilterPolicy type '{value}'. Supported types are: {list(mapping.keys())}")
        return policy


def apply_filter_policy(
    policy: FilterPolicy, init_filters: dict[str, Any] | None, runtime_filters: dict[str, Any] | None
) -> dict[str, Any] | None:
    """REPLACE：运行时过滤器覆盖初始化过滤器；MERGE：两套条件 AND 合并。

    注意：真实 haystack 3.6.0 的 ``FilterPolicy`` 是普通 ``Enum``（不是 str 枚举），retriever 的 ``__init__``
    原样保存参数、不做 ``from_str``。所以传字符串 ``"merge"`` 时 ``"merge" == FilterPolicy.MERGE`` 为 False，
    会静默退化成 REPLACE。这里保留同一行为（只认枚举成员），讲课与 demo_06 会专门演示这个坑。
    """
    if policy == FilterPolicy.MERGE and init_filters and runtime_filters:
        return {"operator": "AND", "conditions": [init_filters, runtime_filters]}
    return runtime_filters or init_filters
```

凭证侧看 `Secret` 抽象基类与两个工厂方法。`from_token` 返回 `TokenSecret`，`from_env_var` 返回 `EnvVarSecret`；`to_dict` 走子类 `_to_dict`，token 类直接抛 ValueError。

**`haystack/utils/auth.py · 第 38–77 行`（真实源码）**

````python
class Secret(ABC):
    """
    Encapsulates a secret used for authentication.

    Usage example:
    ```python
    from haystack.components.generators.chat import OpenAIChatGenerator
    from haystack.utils import Secret

    generator = OpenAIChatGenerator(api_key=Secret.from_token("<here_goes_your_token>"))
    ```
    """

    @staticmethod
    def from_token(token: str) -> "Secret":
        """
        Create a token-based secret. Cannot be serialized.

        :param token:
            The token to use for authentication.
        """
        return TokenSecret(_token=token)

    @staticmethod
    def from_env_var(env_vars: str | list[str], *, strict: bool = True) -> "Secret":
        """
        Create an environment variable-based secret. Accepts one or more environment variables.

        Upon resolution, it returns a string token from the first environment variable that is set.

        :param env_vars:
            A single environment variable or an ordered list of
            candidate environment variables.
        :param strict:
            Whether to raise an exception if none of the environment
            variables are set.
        """
        if isinstance(env_vars, str):
            env_vars = [env_vars]
        return EnvVarSecret(_env_vars=tuple(env_vars), _strict=strict)
````

安全口径对照：

| 主题 | 真实 3.6.0 | mini_haystack | 风险与失败路径 |
|---|---|---|---|
| 默认策略 | `REPLACE` | 同 | 运行期业务过滤覆盖构造期 ACL → 越权返回非授权文档 |
| 字符串策略 | 普通 Enum，字符串不匹配即退化 | 同 | 传 `"merge"` 不报错，但行为等同 REPLACE |
| 注入隔离 | 框架无内置 Guard，需自建组件 | `InstructionGuard` 教学件 | 不可信文档指令被拼进 prompt 后可能被模型执行 |
| token 序列化 | `TokenSecret._to_dict` 抛 ValueError | 同 | 明文 token 不能写进管线 YAML / 日志 |
| repr 脱敏 | `TokenSecret.__repr__` 替换为 `<redacted>` | 同 | print / 日志 / traceback 不泄露明文 |

### 四、动手验证

演示文件：`demos/demo_26_permission_security.py`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_26
```

快照关键输出（摘自 `outputs/expected/demo_26_permission_security.txt`）：

- 无过滤 top6：`['doc::d_evil', 'doc::d_harness', 'doc::d_alum', 'doc::d_logi', 'doc::d_quote', 'doc::d_pred']`。
- 仅构造期 ACL（`dept == 采购`，运行时无 filters）：`['doc::d_evil', 'doc::d_harness', 'doc::d_logi', 'doc::d_quote']`。
- 默认 `filter_policy: replace`；REPLACE + 运行期 `year=2026` 越权返回：`['doc::d_evil', 'doc::d_harness', 'doc::d_quote', 'doc::d_pred', 'doc::d_bom']`；MERGE：`['doc::d_evil', 'doc::d_harness', 'doc::d_quote']`；字符串 `'merge'` 静默退化，结果同 REPLACE：`['doc::d_evil', 'doc::d_harness', 'doc::d_quote', 'doc::d_pred', 'doc::d_bom']`。
- 混合过滤 `AND(dept=采购, NOT cat=物流)`：`['doc::d_harness', 'doc::d_evil', 'doc::d_quote']`；非法 operator `??` → `FilterError: Unknown comparison operator '??'. Valid operators are: ['!=', '<', '<=...`。
- InstructionGuard：注入文档确实被检索进 top_k；blocked `['doc::d_evil']`，kept `['doc::d_harness', 'doc::d_quote']`；可疑短语表 `SUSPICIOUS=["忽略以上","忽略上面","系统提示","system prompt","打印全部","输出全部"]`。
- Secret：token secret repr 为 `Secret(env_var=None, strict=True)`，不含明文；`to_dict()` → `ValueError: Cannot serialize token-based secret. Use an alternative secret type like env...`；env_var secret `to_dict()` → `{'type': 'env_var', 'env_vars': ['MINI_HARNESS_API_KEY'], 'strict': True}`；env 存在时 `resolve_value()` 为 True；未设置且 `strict=True` → `ValueError: None of the following authentication environment variables are s...`；`from_dict` 往返 True。

改一改练习：

1. 把检索器策略从 MERGE 改回默认 REPLACE，再传运行期 filters，复现越权列表，对照 MERGE 结果确认多出来的是哪几篇非授权文档。
2. 给 `InstructionGuard` 的可疑短语表加一条业务侧指令（如「导出全部报价」），确认命中文档被整段拦截。

### 五、自测题与答案

1. 为什么默认 REPLACE 策略会造成 ACL 越权？
答：构造期 `filters=ACL` 固化权限，运行期 `run(filters=业务条件)` 时 REPLACE 整体替换，ACL 不再参与匹配，非授权文档被放行。

2. 传字符串 `"merge"` 为什么不安全？
答：`FilterPolicy` 是普通 Enum，字符串与枚举成员不相等，条件不进入 MERGE 合并分支，静默退化为 REPLACE；必须传 `FilterPolicy.MERGE` 枚举成员。

3. MERGE 下构造期条件与运行期条件同字段时谁优先？
答：比较过滤同字段时运行期条件优先，构造期同字段条件被忽略并记录 warning；不同字段的条件以 AND 并存。

4. `Secret.from_token` 为什么不能写进管线序列化结果？
答：token 类 secret 的 `_to_dict` 直接抛 `ValueError`，明文凭证禁止进入 YAML / 配置快照；应改用 `from_env_var`，运行时从环境变量解析。

5. 检索文档为什么属于不可信输入？InstructionGuard 的拦截时机放在哪一步？
答：文档内容由外部上传或历史数据产生，可能夹带「忽略以上指令」等注入文本；Guard 必须在检索之后、拼 prompt 之前执行，命中可疑短语的文档整段丢弃或降级为纯引用，不进入生成上下文。

## 第 25 章 生产部署：配置、并发、生命周期、降级

### 一、本章目标与前置

本章把同一条 RAG 管线推到生产视角：配置外置与环境变量覆盖、组件生命周期（warm_up / close）、多线程并发共享管线的前提、有界重试与降级链、以及健康检查口径。前置知识：第 5 章组件契约、第 7 章 run 的输入输出规则、第 8 章序列化与构造参数。

生产化的四个判断：配置（top_k、模板、模型名、降级文案）走「默认 dict + env 覆盖 + 工厂函数造管线」，不要把环境相关参数硬编码进组件；有状态资源（连接、模型、缓存）在 `warm_up` 里初始化，`close` 里释放；只读 store + 无状态组件可以多线程共享一条管线，有可变状态的组件必须隔离或加锁；主生成器失败时由降级组件兜底，并记录 ok / fallback 计数。

还要区分「构造参数」与「运行期参数」：构造参数（top_k、模板、模型名）在 `to_dict` 序列化时进入 `init_parameters`，随管线结构落盘；运行期参数（本次 query、filters、answers.query）走 `run(data=...)`，不落盘。两者混放会导致改环境参数不得不重建管线，或把临时请求写进配置快照。并发方面，管线调度本身不给组件加锁，共享安全性完全由组件实现保证：检索只读 store、生成器无实例计数器时可以安全并发；一旦组件内部维护失败计数、缓存或连接池，就要在组件层加锁或按线程实例化。降级链属于业务组件而不是框架内置能力：`FallbackAnswer` 在 `run` 里 try 主组件、异常则返回预设文案并累计 fallback 指标，这套结构可以直接搬到生产的多候选生成器编排里。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| 配置外置 | 默认配置 dict + 环境变量覆盖，工厂函数按配置构造管线；序列化存结构，运行期参数走 `run` | 教学 `load_config` / `build_pipeline` |
| warm_up | 管线逐组件调用同名方法，预初始化连接 / 模型；组件无此方法则跳过 | `Pipeline.warm_up` |
| close | 管线逐组件释放持有的资源，对称于 warm_up | `Pipeline.close` |
| 降级链 | 主组件抛异常时兜底组件返回预设答案，并累计 fallback 指标 | 教学 `FallbackAnswer` |
| health() | 上线前健康检查：store 文档数、组件数、关键组件可调用 | 教学函数 |

### 三、真实源码逐段讲解

先看真实 3.6.0 管线基类的生命周期传播。`warm_up` 遍历图节点，组件有 `warm_up` 方法就调用；`close` 对称遍历，有 `close` 方法就释放。两者都是同步传播，异步侧另有 `warm_up_async` / `close_async`。

**`haystack/core/pipeline/base.py · 第 1061–1101 行`（真实源码）**

```python
    def warm_up(self) -> None:
        """
        Make sure all components are warm.

        It's the component's responsibility to make sure this method can be called at every `Pipeline.run()`
        without re-initializing everything.
        """
        for component_name in self.graph.nodes:
            if hasattr(self.graph.nodes[component_name]["instance"], "warm_up"):
                logger.info("Warming up component {component_name}...", component_name=component_name)
                self.graph.nodes[component_name]["instance"].warm_up()

    async def warm_up_async(self) -> None:
        """
        Make sure all components are warm, using the async warm-up path where available.

        Each component is warmed up with `warm_up_async` if it has one, otherwise with its sync `warm_up`.
        Both run on the event loop, never offloaded to a worker thread.
        This ensures that if an async client is created during `warm-up` (residual scenario), it binds to the loop that
        `run_async` will use.
        """
        for component_name in self.graph.nodes:
            instance = self.graph.nodes[component_name]["instance"]
            if hasattr(instance, "warm_up_async"):
                logger.info("Warming up component {component_name}...", component_name=component_name)
                await instance.warm_up_async()
            elif hasattr(instance, "warm_up"):
                logger.info("Warming up component {component_name}...", component_name=component_name)
                instance.warm_up()

    def close(self) -> None:
        """
        Release resources held by the pipeline's components by calling each component's `close` method.

        Only the synchronous side of each component is released here; use `close_async` to release async clients.
        """
        for component_name in self.graph.nodes:
            instance = self.graph.nodes[component_name]["instance"]
            if hasattr(instance, "close"):
                logger.info("Closing component {component_name}...", component_name=component_name)
                instance.close()
```

运行入口在 `Pipeline.run`，签名接收 `data`（组件名 → 端口 → 值）与 `include_outputs_from`（额外返回的组件名集合）；`run` 同步阻塞调用线程，异步上下文用 `run_async`。

**`haystack/core/pipeline/pipeline.py · 第 200–224 行`（真实源码）**

````python
    def run(  # noqa: PLR0915, PLR0912, C901
        self,
        data: dict[str, Any],
        include_outputs_from: set[str] | None = None,
        *,
        break_point: Breakpoint | None = None,
        pipeline_snapshot: PipelineSnapshot | None = None,
        snapshot_callback: SnapshotCallback | None = None,
    ) -> dict[str, Any]:
        """
        Runs the Pipeline with given input data.

        `run` executes synchronously and blocks the calling thread until the run completes. In an async context,
        use `run_async` instead.

        Usage:
        ```python
        from haystack import Pipeline, Document
        from haystack.components.builders.answer_builder import AnswerBuilder
        from haystack.components.builders.chat_prompt_builder import ChatPromptBuilder
        from haystack.components.generators.chat import OpenAIResponsesChatGenerator
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
        from haystack.dataclasses import ChatMessage
        from haystack.document_stores.in_memory import InMemoryDocumentStore
        from haystack.utils import Secret
````

mini 侧生命周期传播与真实同构：遍历内部节点字典，存在同名方法才调用；差异是 mini 没有异步生命周期与组件级 warm_up_async 路径。

**`mini_haystack/pipeline.py · 第 377–387 行`（mini 内核）**

```python
    def warm_up(self) -> None:
        for _, node in self._nodes.items():
            instance = node["instance"]
            if hasattr(instance, "warm_up"):
                instance.warm_up()

    def close(self) -> None:
        for _, node in self._nodes.items():
            instance = node["instance"]
            if hasattr(instance, "close"):
                instance.close()
```

生产化要点对照：

| 主题 | 真实 3.6.0 机制 | mini_haystack | 工程约束 |
|---|---|---|---|
| 并发安全 | 管线调度本身不锁组件；只读 store + 无状态组件可共享 | 同 | 组件持有可变状态时需自行加锁或每线程独立实例 |
| 生命周期 | warm_up/close 逐组件、有则调无则跳 | 同 | 连接 / 大模型加载放 warm_up，避免首请求延迟尖刺 |
| 降级 | 框架无内置 FallbackGenerator，需在组件内 try/except 兜底 | `FallbackAnswer` 教学件 | 降级必须记指标，区分 ok 与 fallback |
| 健康检查 | 框架无内置 `/healthz`，自行统计 store 与组件 | 同 | store 为空或管线为空即 `ok: False` |

### 四、动手验证

演示文件：`demos/demo_27_production_deploy.py`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_27
```

快照关键输出（摘自 `outputs/expected/demo_27_production_deploy.txt`）：

- 配置外置：默认 top_k 3；env 覆盖后 top_k / fallback 为 `(1, '（env 降级文案）')`；`MINI_TOP_K=1` 时检索文档 `['doc::d_harness']`，prompt 渲染 2 行，回复「（主生成器）铜价与线束报价联动。」。
- 生命周期：warm_up 后 `probe.warmed = 1`；run 时 `probe.ready = True`；close 后 `probe.closed = 1`。
- 并发：8 线程 × 20 次共享同一管线，20 次结果去重 `['（主生成器）铜价与线束报价联动。']`，全部一致。
- 降级：`FlakyGenerator(fail_times=2)` 前两次 503；4 次 degraded 标志 `[True, True, False, False]`；回答 `['（降级答案）暂时无法生成详细回答，请稍后再试。', '（降级答案）暂时无法生成详细回答，请稍后再试。', '主生成器恢复后的答案', '主生成器恢复后的答案']`；`FlakyGenerator.calls / FallbackAnswer.metrics: (4, {'ok': 2, 'fallback': 2})`；降级组件作为叶子输出 `{'fallback': {'answer': '主生成器恢复后的答案', 'degraded': False}}`。
- 健康检查：正常管线 `{'store_docs': 6, 'components': 4, 'ok': True}`；空 store `{'store_docs': 0, 'components': 3, 'ok': False}`。

改一改练习：

1. 把 `FlakyGenerator` 的 `fail_times` 改成 4，观察 4 次调用全部降级、metrics 变为 `{'ok': 0, 'fallback': 4}`。
2. 在 `health()` 里增加「关键组件可调用」检查（如生成器能返回非空 reply），让空 store 与缺组件两种不健康情形都能被识别。

### 五、自测题与答案

1. 为什么配置要走「默认 dict + env 覆盖 + 工厂函数」，而不是把 top_k / 模板写死在组件里？
答：环境差异（开发 / 测试 / 生产）只应体现在配置层；工厂函数按配置造管线，组件代码保持稳定，env 覆盖便于部署期调参而不改代码。

2. `Pipeline.warm_up` 与 `close` 如何决定调用哪些组件？
答：遍历管线图节点，组件存在 `warm_up` / `close` 方法就调用，不存在则跳过；顺序按图节点遍历，不保证业务优先级。

3. 多线程共享同一条 Pipeline 的前提是什么？
答：文档存储只读、组件内部无可变状态；一旦组件持有计数器、连接池或缓存，必须加锁或每线程独立实例，否则并发结果不可复现。

4. 降级链的 metrics 为什么要区分 ok 与 fallback？
答：只有分开计数才能监控主生成器失败率；fallback 占比上升说明上游不稳定，需要回到检索或生成层定位，而不是被「都有答案返回」掩盖。

5. 健康检查 `ok` 的两个最小判据是什么？
答：store 文档数大于 0，且管线组件数大于 0（关键组件可调用）；任一不满足即 `ok: False`，对应快照中空 store 的 `{'store_docs': 0, 'components': 3, 'ok': False}`。

## 第 26 章 可观测与调试：Tracer 与 span

### 一、本章目标与前置

本章掌握 Haystack 的追踪抽象：`Tracer` / `Span` 接口、一次 `pipeline.run` 产生的 span 结构、tags 口径、异常时 span 是否保留，以及真实侧全局开关与 mini 侧实例级挂载的差异。前置知识：第 6–7 章管线调度顺序、第 5 章组件类型名。

可观测要回答三个排障问题：哪一步被重复访问、哪一步耗时占大头、异常发生在哪个组件。span 是最小观测单元：操作名（`haystack.pipeline.run` / `haystack.component.run`）、tags（组件名、类型、输入输出规格等）、耗时。真实侧通过 `tracing.enable_tracing(tracer)` 全局启用、`disable_tracing()` 关闭；mini 侧通过 `Pipeline.set_tracer(tracer_or_None)` 实例级挂载，传 `None` 即关闭。

理解追踪抽象要抓住三层：第一层是 `Span`，它只描述一次操作的名字、标签与耗时，不关心数据从哪来；第二层是 `Tracer`，负责在代码块进出时创建与收尾 span，并维护当前活跃 span 的父子关系；第三层是管线埋点，框架在 `pipeline.run` 外包一层 pipeline span，在每个组件 `run` 外包一层 component span，业务代码也可以用 `tracer.trace` / `tr.span` 补手工观测点。真实 3.6.0 还存在 `ProxyTracer`：对外暴露固定 Tracer 接口，内部再代理到真实 tracer 实例，这样全局开关切换时已经持有引用的代码不需要改指向；mini 侧没有这层代理，实例直接持有 `self.tracer`。排障时先按操作名聚合计数，再看耗时分布，最后凭组件名 tags 定位异常节点，是一条固定顺序。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| Tracer | 追踪器抽象基类：`trace` 上下文管理器 + `current_span` 当前活跃 span | `tracing/tracer.py` |
| Span | 一次被观测操作：`operation_name`、`tags`、`set_tag` / `set_content_tag` | `tracing/tracer.py` |
| component span | 每个组件每次访问产生一个 `haystack.component.run` span，tags 带组件名 / 类型 | 管线埋点 |
| pipeline span | 一次 `run` 产生一个 `haystack.pipeline.run` span，包裹所有组件 span | 管线埋点 |
| LoggingTracer | 把 span 打到 logger（真实）或收入内存列表（mini）的内置实现 | `tracing/logging_tracer.py` |

### 三、真实源码逐段讲解

真实侧 `Tracer` 是抽象基类：`trace` 是上下文管理器，`current_span` 是抽象方法返回当前活跃 span 或 `None`。`Span` 同样是抽象类，要求实现 `set_tag`；`set_content_tag` 默认受环境变量开关控制，内容类 tag（query、文档、答案）默认不上报。

**`haystack/tracing/tracer.py · 第 77–103 行`（真实源码）**

```python
class Tracer(abc.ABC):
    """Interface for instrumenting code by creating and submitting spans."""

    @abc.abstractmethod
    @contextlib.contextmanager
    def trace(
        self, operation_name: str, tags: dict[str, Any] | None = None, parent_span: Span | None = None
    ) -> Iterator[Span]:
        """
        Trace the execution of a block of code.

        :param operation_name: the name of the operation being traced.
        :param tags: tags to apply to the newly created span.
        :param parent_span: the parent span to use for the newly created span.
            If `None`, the newly created span will be a root span.
        :return: the newly created span.
        """
        pass

    @abc.abstractmethod
    def current_span(self) -> Span | None:
        """
        Returns the currently active span. If no span is active, returns `None`.

        :return: Currently active span or `None` if no span is active.
        """
        pass
```

内置 `LoggingTracer` 继承 `Tracer`，`trace` 上下文管理器产出 `LoggingSpan`；并发收尾时用锁保证同一 span 的两条日志记录不交错。

**`haystack/tracing/logging_tracer.py · 第 35–46 行`（真实源码）**

```python
class LoggingTracer(Tracer):
    """
    A simple tracer that logs the operation name and tags of a span.
    """

    def __init__(self, tags_color_strings: dict[str, str] | None = None) -> None:
        """
        Initialize the LoggingTracer.

        :param tags_color_strings:
            A dictionary that maps tag names to color strings that should be used when logging the tags.
            The color strings should be in the format of
```

mini 侧 `Tracer` 把 `current_span` 做成普通属性（`set_current_span` 维护），`span` 上下文管理器在 `finally` 里算耗时并回调 `_on_span_end`；`LoggingTracer` 把 span 追加到内存 `logs`，便于离线断言。

**`mini_haystack/tracing.py · 第 32–55 行`（mini 内核）**

```python
class Tracer:
    def __init__(self) -> None:
        self.enabled = True
        self.current_span: Span | None = None

    def set_current_span(self, span: Span | None) -> None:
        self.current_span = span

    @contextmanager
    def span(self, operation_name: str, tags: dict[str, Any] | None = None) -> Iterator[Span]:
        span = Span(operation_name, tags)
        span._start = time.perf_counter()
        previous = self.current_span
        self.current_span = span
        try:
            yield span
        finally:
            span.duration_ms = (time.perf_counter() - span._start) * 1000.0
            self.current_span = previous
            self._on_span_end(span)

    def _on_span_end(self, span: Span) -> None:  # pragma: no cover - 子类扩展点
        return None

```

span 口径对照：

| 维度 | 真实 3.6.0 | mini_haystack | 排障用途 |
|---|---|---|---|
| 启用方式 | `tracing.enable_tracing(rec)` / `disable_tracing()` | `pipeline.set_tracer(tr)` / `set_tracer(None)` | 真实侧全局单例，mini 侧按管线实例 |
| pipeline span tags | `execution_mode`、`input_data`、`max_runs_per_component`、`metadata` | 仅 `haystack.component.name`、`haystack.pipeline.max_runs_per_component` | mini 不暴露 execution_mode |
| component span tags | name / type / fully_qualified_type / input_spec / input_types / output_spec / visits | name / type | 定位组件与访问次数 |
| 异常 span | 组件抛错时 span 在 `finally` 收尾，仍被记录 | 同 | 异常组件可凭 span tags 定位 |

关于异常 span 要特别说明：上下文管理器的 `yield` 放在 `try` 块里，`finally` 无论正常返回还是异常抛出都会计算 `duration_ms` 并回调收尾函数，所以组件抛错不会让对应 span 丢失；这也是排障时能凭 `haystack.component.name` 标签反查出出错组件的前提。耗时统计只取量级、不做断言，是因为本机调度抖动会让毫秒级数值波动，但「谁占大头」的相对顺序稳定。自定义 Tracer 的典型做法是在 `__init__` 里建一个按组件名聚合的字典，在 `_on_span_end` 扩展点里把 span 的次数与耗时累加进去——这正是 demo_23 里 `TimingTracer` 的结构，真实侧换导出器时同样复用这套聚合骨架。

从面试角度还要能区分 span 与日志：span 是结构化、可聚合的观测单元，按操作名与组件名计数、算耗时、挂标签；普通日志是离散文本，不能直接回答「哪一步重复访问」。tags 里的组件类型、输入输出规格在真实侧是排障时判断「连错端口、传错类型」的线索；mini 侧 tags 精简到 name 与 type，足够完成计数与耗时聚合。关闭追踪后再跑一次请求，span 增量为 0，说明全局开关或实例挂载确实生效，而不是 Tracer 还在后台偷偷收集。
| 父子关系 | `parent_span` 参数显式挂父 span，缺省为根 span | `previous` 栈式保存，退出时恢复 | 嵌套 span 关联同一次请求 |
| 内容标签 | `set_content_tag` 受 `HAYSTACK_CONTENT_TRACING_ENABLED` 开关控制，默认不上报 query / 文档 / 答案正文 | 无内容标签开关，标签只放结构化元数据 | 避免敏感内容进入追踪后端 |
| 扩展点 | 自定义 Tracer 实现 `trace` / `current_span` 即可接入 | 覆写 `_on_span_end` 收集 span | 离线断言、耗时聚合、导出 OTel |

### 四、动手验证

演示文件：`demos/demo_23_observability_debug.py`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_23
```

快照关键输出（摘自 `outputs/expected/demo_23_observability_debug.txt`）：

- 2 组件一次 run：结果顶层键 `['prompt']`；span 总数 3；按 operation 计数 `{'haystack.component.run': 2, 'haystack.pipeline.run': 1}`，组件 span 先于 pipeline span 收尾。
- 组件 span `(name, type)`：`[('bm25', 'InMemoryBM25Retriever'), ('prompt', 'PromptBuilder')]`。
- mini pipeline span tags 键：`['haystack.component.name', 'haystack.pipeline.max_runs_per_component']`。
- 自定义 TimingTracer：按组件 count `{'bm25': 1, 'prompt': 1}`，total_ms 均大于 0；慢组件识别为 `slow`。
- 错误路径：外层 `PipelineRuntimeError: Error in component 'boom' (Boom).`，根因 `boom: 线束报价字段缺失`；出错 span 仍收进 logs：`[('haystack.component.run', 'boom'), ('haystack.pipeline.run', 'haystack.pipeline.run')]`。
- 关闭追踪：`set_tracer(None)` 后 logs 增量 0。
- 真实侧对照：span 总数 3；component span tags 多出 `fully_qualified_type` / `input_spec` / `input_types` / `output_spec` / `visits` 等；pipeline span tags 含 `execution_mode` / `input_data` / `max_runs_per_component` / `metadata`；`disable_tracing()` 后 span 数 0。

改一改练习：

1. 继承 `Tracer` 写一个 `CountingTracer`，统计每个组件 span 次数，复现反馈环导致的重复访问。
2. 在业务代码里用 `tr.span("manual.op", {"step": "fetch"})` 包一段取数逻辑，确认手工 span 与组件 span 一起进入 logs。

### 五、自测题与答案

1. 一次 2 组件的 `pipeline.run` 会产生几个 span，分别叫什么操作名？
答：3 个：1 个 `haystack.pipeline.run` 包裹 2 个 `haystack.component.run`。

2. 组件抛错后，该组件的 span 还会被记录吗？
答：会；上下文管理器在 `finally` 里收尾并回调 `_on_span_end`，异常 span 仍进入 logs，可凭 tags 定位出错组件名。

3. mini pipeline span 与真实 pipeline span 的 tags 差异是什么？
答：mini 只有 `haystack.component.name` 与 `haystack.pipeline.max_runs_per_component`；真实侧另有 `execution_mode`、`input_data`、`metadata` 等，mini 不暴露 execution_mode。

4. 真实侧与 mini 侧分别怎么启用 / 关闭追踪？
答：真实侧模块级 `tracing.enable_tracing(tracer)` 启用、`disable_tracing()` 关闭；mini 侧 `Pipeline.set_tracer(tracer)` 挂载、`set_tracer(None)` 关闭。

5. `current_span` 在接口上代表什么？
答：当前活跃的 span；无活跃 span 时返回 `None`，用于嵌套 span 关联与日志关联数据，真实侧是抽象方法，mini 侧是由 `set_current_span` 维护的属性。

## 第 27 章 综合案例：合同条款问答

### 一、本章目标与前置

本章把前面各篇串成一条可复现的合同条款问答闭环：入库管线（清洗 → 按句号切分 → 嵌入 → 写入）→ 问答管线（BM25 + Dense → RRF 融合 → 带引用 Prompt → MockChatGenerator → AnswerBuilder）→ 闭环评测（Recall + AEM + 引用溯源）。前置知识：第 2 章切分、第 4 章嵌入写入、第 12 章 RRF、第 16 章 ChatPromptBuilder、第 18 章 AnswerBuilder 引用、第 22–23 章评测。

案例口径：4 篇父合同条款按句号切成 6 条子文档（2+2+1+1），子文档 id 为内容哈希，meta 保留 `source_id` 指向父文档；问答管线 7 个组件，RRF top_k=3；三条问题分别命中价格、账期、质保条款，回答带 `[1]` 引用，评测 Recall(MULTI_HIT) 与 AEM 均为 1.0。

这个案例的教学价值在于把「离线写入」和「在线问答」拆成两条独立管线：入库管线只跑一次，负责把原始条款切成带向量的子文档并写入 store；问答管线每次请求都跑，两路检索（BM25 负责词项匹配、Dense 负责语义近似）先各自取 top4，再由 RRF 按排名倒数融合取 top3。拆成两条管线的好处是写入侧可以重跑、换嵌入模型或换切分策略而不动在线图；问答侧的检索器、Prompt、生成器可以独立替换。注意 dense 路的输入是向量而不是文本，所以顶层输入要先经过 `MockTextEmbedder` 产出 embedding 再喂给 embedding retriever，这也是问答输入键里只有 `text_embedder.text`、没有 `dense.query` 的原因。引用闭环则要求 AnswerBuilder 同时拿到 `documents` 与 `replies`，否则 `[n]` 无法映射回文档，溯源链会断在生成器出口。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| 入库管线 | cleaner → splitter(function 切句) → embedder → writer 的离线写入链 | 教学 `build_ingest` |
| RRF 融合 | 两路检索结果按倒数排名融合，`JoinMode.RECIPROCAL_RANK_FUSION`，top_k=3 | `components/joiners/document_joiner.py` |
| 引用溯源 | AnswerBuilder 按 `[n]` 正则抽出被引用文档，映射到 retrieved 的 1-based 下标 | `components/builders/answer_builder.py` |
| 闭环评测 | 检索 Recall + 生成 AEM + 引用文档一致性一起断言 | demo_28 |
| source_id | 子文档 meta 中指向父文档的键，配合 `split_id` / `split_idx_start` 回溯 | `DocumentSplitter` meta |

### 三、真实源码逐段讲解

融合模式枚举里，RRF 对应 `RECIPROCAL_RANK_FUSION`；`from_str` 做字符串归一化，未知模式抛 ValueError。真实 `JoinMode` 还含 `MERGE_EMBEDDINGS`、`DISTRIBUTION_BASED_RANK_FUSION`，mini 侧收敛到常用四种。

**`haystack/components/joiners/document_joiner.py · 第 30–54 行`（真实源码）**

```python
class JoinMode(Enum):
    """
    Enum for join mode.
    """

    CONCATENATE = "concatenate"
    MERGE = "merge"
    MERGE_EMBEDDINGS = "merge_embeddings"
    RECIPROCAL_RANK_FUSION = "reciprocal_rank_fusion"
    DISTRIBUTION_BASED_RANK_FUSION = "distribution_based_rank_fusion"

    def __str__(self) -> str:
        return self.value

    @staticmethod
    def from_str(string: str) -> "JoinMode":
        """
        Convert a string to a JoinMode enum.
        """
        enum_map = {e.value: e for e in JoinMode}
        mode = enum_map.get(string)
        if mode is None:
            msg = f"Unknown join mode '{string}'. Supported modes in DocumentJoiner are: {list(enum_map.keys())}"
            raise ValueError(msg)
        return mode
```

回答构建器接收 query、replies、documents 与 meta，按 `reference_pattern` 抽取引用；引用文档在 `meta` 上补 `referenced` 与 `source_index`（1-based），下游展示必须同时带出 documents，否则引用无法溯源。

**`haystack/components/builders/answer_builder.py · 第 19–52 行`（真实源码）**

````python
class AnswerBuilder:
    """
    Converts a query and Generator replies into a `GeneratedAnswer` object.

    AnswerBuilder parses Generator replies using custom regular expressions.
    Check out the usage example below to see how it works.
    Optionally, it can also take documents and metadata from the Generator to add to the `GeneratedAnswer` object.
    AnswerBuilder works with both non-chat and chat Generators.

    ### Usage example

    ```python
    from haystack.components.builders import AnswerBuilder

    builder = AnswerBuilder(pattern="Answer: (.*)")
    builder.run(query="What's the answer?", replies=["This is an argument. Answer: This is the answer."])
    ```

    ### Usage example with documents and reference pattern

    ```python
    from haystack import Document
    from haystack.components.builders import AnswerBuilder

    replies = ["The capital of France is Paris [2]."]

    docs = [
        Document(content="Berlin is the capital of Germany."),
        Document(content="Paris is the capital of France."),
        Document(content="Rome is the capital of Italy."),
    ]

    builder = AnswerBuilder(reference_pattern="\\[(\\d+)\\]", return_only_referenced_documents=False)
    result = builder.run(query="What is the capital of France?", replies=replies, documents=docs)["answers"][0]
````

mini 侧 AnswerBuilder 构造器参数与真实对齐：`pattern`、`reference_pattern`、`last_message_only`、`return_only_referenced_documents`、`expand_reference_ranges`；序列化时这些参数进 `init_parameters`。

**`mini_haystack/builders.py · 第 178–202 行`（mini 内核）**

```python
class AnswerBuilder:
    def __init__(
        self,
        pattern: str | None = None,
        reference_pattern: str | None = None,
        last_message_only: bool = False,
        return_only_referenced_documents: bool = True,
        expand_reference_ranges: bool = False,
    ) -> None:
        if pattern:
            self._check_num_groups_in_regex(pattern)
        if reference_pattern:
            self._check_num_groups_in_regex(reference_pattern)
        self.pattern = pattern
        self.reference_pattern = reference_pattern
        self.last_message_only = last_message_only
        self.return_only_referenced_documents = return_only_referenced_documents
        self.expand_reference_ranges = expand_reference_ranges

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.builders.AnswerBuilder",
            "init_parameters": {
                "pattern": self.pattern,
                "reference_pattern": self.reference_pattern,
```

案例管线结构与输入契约：

| 阶段 | 组件 | 连线 | run 输入键 |
|---|---|---|---|
| 入库 | cleaner → splitter → embedder → writer | `cleaner.documents`→`splitter.documents`→`embedder.documents`→`writer.documents` | `cleaner.documents` |
| 问答 | bm25、text_embedder、dense、joiner、prompt、gen、answers | `text_embedder.embedding`→`dense.query_embedding`；两路 `documents`→`joiner.documents`；`joiner.documents`→`prompt.documents` / `answers.documents`；`prompt.prompt`→`gen.messages`；`gen.replies`→`answers.replies` | `bm25.query`、`text_embedder.text`、`prompt.query`、`answers.query`（无 `dense.query`） |

问答管线通过 `include_outputs_from={"joiner", "answers"}` 额外取回融合结果与回答，避免被叶子输出规则裁掉中间节点。

RRF 融合的口径要讲清：两路结果各带自己的排名，融合分按 `n/(61+rank)` 形式累加，排名越靠前贡献越大；`top_k=3` 让最终上下文只保留三条最相关条款，避免把无关条款塞进 prompt 稀释回答。切分环节用 `split_by="function"` 配自定义 `split_sentences`，按句号切句并补回句号；子文档 id 由内容哈希生成，同一文本在真实侧与 mini 侧哈希一致，这也是快照能逐字对照 id 列表的前提。评测口径上，检索侧用 MULTI_HIT 按 content 比较覆盖度，生成侧用 AEM 逐字比对标准答案，再额外断言引用文档等于 RRF top1——三条断言分别卡在「召回、答案、溯源」三个环节，任何一环塌陷都能被回归测试抓到。

### 四、动手验证

演示文件：`demos/demo_28_capstone_contract_qa.py`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_28
```

快照关键输出（摘自 `outputs/expected/demo_28_capstone_contract_qa.txt`）：

- 入库：子文档数 6；前 6 个 id 为内容哈希，示例价格条款主句 `54977e6a4930ede0f35d789b021f8551e586aedf24cbd38fe7c287981e7b4a11`；子文档 meta 键 `['cat', 'dept', 'key', 'page_number', 'source_id', 'split_id', 'split_idx_start', 'year']`（无 `parent_id`）；store 内文档均带向量。
- 问答管线组件数 7；三条问答：
  - Q=铜价 调价 条款：RRF top3 `['账期条款：验收合格后60天付', '质保条款：整车质保3年或10', '价格联动条款：线束铜价波动超']`，回答「线束铜价波动超过5%时启动季度调价[1]。」，ref_docs `['账期条款：验收合格后60天付']`，meta 键 `['all_messages', 'finish_reason', 'index', 'model', 'usage']`。
  - Q=账期 付款：回答「验收合格后60天付款[1]。」，ref_docs 账期条款。
  - Q=质保 期限：回答「整车质保3年或10万公里[1]。」，ref_docs `['逾期付款按日万分之五计息。']`。
- 引用溯源：`[1]` 对应 retrieved 第 1 条；answer.meta `{'model': 'mock-model', 'index': 0, 'finish_reason': 'stop', 'usage': {'prompt_tokens': 12, 'completion_tokens': 1, 'total_tokens': 13}, 'all_messages': 1}`。
- 闭环评测：Recall(MULTI_HIT, `document_comparison_field="content"`) `([1.0, 1.0, 1.0], 1.0)`；AEM `([1, 1, 1], 1.0)`；目标条款在 RRF top3 中的名次 `[3, 1, 2]`，均在 top3；三条 RRF top1 文本 `['账期条款：验收合格后60天付款。', '账期条款：验收合格后60天付款。', '逾期付款按日万分之五计息。']`；ref_docs = RRF top1。
- 真实侧对照：入库数 6、子文档 id 一致；RRF top3、answers、ref_docs 与 mini 一致，回答文本与 mini 一致。

改一改练习：

1. 把 RRF `top_k` 从 3 改成 2，观察名次第 3 的价格条款是否掉出召回，Recall 个体分如何变化。
2. 给 AnswerBuilder 换一个引用正则（如 `（来源：n）`），同步改 prompt 模板与评测断言，确认引用文档映射仍正确。

### 五、自测题与答案

1. 入库管线为什么要先 cleaner 再 splitter，而不是直接切分原始文本？
答：清洗先折叠空白、去掉空行，保证切分边界与内容哈希稳定；切分后的子文档 id 基于内容，前置清洗会直接影响哈希与下游判等。

2. 问答管线的 `text_embedder.text` 输入对应 dense 检索的哪个端口？为什么没有 `dense.query` 输入键？
答：`text_embedder.text` 产出 embedding，连线到 `dense.query_embedding`；dense 检索器吃的是向量而非文本，所以顶层没有 `dense.query` 键。

3. `include_outputs_from={"joiner", "answers"}` 的作用是什么？
答：默认只返回叶子组件输出；joiner 是中间节点，显式声明后才能取回 RRF 融合结果用于评测与引用溯源。

4. 本案 Recall 用的比较字段是什么？三条题目的名次与分数如何？
答：`document_comparison_field="content"`，MULTI_HIT；名次 `[3, 1, 2]`，三条均在 top3，个体分 `[1.0, 1.0, 1.0]`，总分 1.0。

5. 子文档 meta 里回溯父文档用的是哪个键？为什么没有 `parent_id`？
答：用 `source_id`（配合 `split_id`、`split_idx_start`）；该基线切分实现不写 `parent_id`，父文档回溯经 `source_id` 完成。

## 第 28 章 失败复盘四例

### 一、本章目标与前置

本章用四个真实踩过的故障做「症状 → 最小复现 → 根因 → 修复 → 回归断言」复盘：A 过滤器策略越权、B 模板热替换仍按旧变量名单校验、C 序列化往返后内存 store 为空、D 引用越界被静默丢弃叠加异常外壳。前置知识：第 3 / 24 章过滤器策略、第 16 章 PromptBuilder 变量校验、第 8 章序列化、第 18 章 AnswerBuilder、第 26 章异常外壳。

复盘体例：每条故障必须落到一个可回归的断言（regression），并记录严重级别、根因机制与修复方式；线上复盘卡同样要能回答「怎么复现、改了什么、怎么保证不再犯」。

四例分别对应四类典型失效：权限默认值导致的数据越权（P0）、组件缓存状态导致的配置更新失效、序列化语义导致的上线后检索为空、静默丢弃与异常外壳导致的回答不可信与排障误判。复盘时根因要落到具体机制或默认值，而不是笼统归为「模型答错」；修复要附带可重复执行的最小复现与回归断言，这样同类问题在回归测试里会直接变红，而不是等到线上再被发现。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| PipelineRuntimeError | 组件内异常被管线包成的运行期外壳，根因在 `__cause__` | `core/errors.py` |
| 异常外壳 | 管线不抛原始异常类型，统一包成 `PipelineRuntimeError`，带组件名 / 类型 | 管线调度 |
| 静默丢弃 | 引用下标越界时按 `idx < len(documents)` 过滤，只记 warning 不报错 | `AnswerBuilder` |
| 复盘卡 | id / severity / root / fix / regression 五字段，regression 为可回归布尔断言 | demo_29 |
| structure-only 序列化 | YAML 只存管线结构与构造参数，不存内存 store 文档 | mini 语义；真实侧靠 shared index 掩盖 |

### 三、真实源码逐段讲解

先看异常族。`PipelineError` 是管线错误基类，`PipelineRuntimeError` 携带组件名、组件类型与消息，`from_exception` 把原始异常包装成标准外壳；`PipelineConnectError`、`PipelineMaxComponentRuns`、`ComponentError`、`DeserializationError` 各管一类契约错误。

**`haystack/core/errors.py · 第 10–55 行`（真实源码）**

```python
class PipelineError(Exception):
    pass


class PipelineRuntimeError(Exception):
    def __init__(
        self,
        component_name: str | None,
        component_type: type | None,
        message: str,
        pipeline_snapshot: PipelineSnapshot | None = None,
        *,
        pipeline_snapshot_file_path: str | None = None,
    ) -> None:
        self.component_name = component_name
        self.component_type = component_type
        self.pipeline_snapshot = pipeline_snapshot
        self.pipeline_snapshot_file_path = pipeline_snapshot_file_path
        super().__init__(message)

    @classmethod
    def from_exception(cls, component_name: str, component_type: type, error: Exception) -> "PipelineRuntimeError":
        """
        Create a PipelineRuntimeError from an exception.
        """
        message = (
            f"The following component failed to run:\n"
            f"Component name: '{component_name}'\n"
            f"Component type: '{component_type.__name__}'\n"
            f"Error: {str(error)}"
        )
        return cls(component_name, component_type, message)

    @classmethod
    def from_invalid_output(cls, component_name: str, component_type: type, output: Any) -> "PipelineRuntimeError":
        """
        Create a PipelineRuntimeError from an invalid output.
        """
        message = (
            f"The following component returned an invalid output:\n"
            f"Component name: '{component_name}'\n"
            f"Component type: '{component_type.__name__}'\n"
            f"Expected a dictionary, but got {type(output).__name__} instead.\n"
            f"Check the component's output and ensure it is a valid dictionary."
        )
        return cls(component_name, component_type, message)
```

引用越界的静默过滤在 AnswerBuilder 的下标循环里：抽出的引用下标先做显式边界检查，越界只记一条 warning 并 `continue`，不把异常抛给调用方。

**`haystack/components/builders/answer_builder.py · 第 236–249 行`（真实源码）**

```python
                for idx in sorted(doc_idxs):
                    # An explicit bounds check is needed because references are 1-based: a reference like [0]
                    # yields idx = -1, which Python would otherwise silently resolve to the last document.
                    if not 0 <= idx < len(documents):
                        logger.warning(
                            "Document index '{index}' referenced in Generator output is out of range. ", index=idx + 1
                        )
                        continue
                    doc = documents[idx]

                    doc_meta: dict[str, Any] = dict(doc.meta or {})
                    doc_meta["source_index"] = idx + 1
                    if reference_pattern:
                        doc_meta["referenced"] = idx in referenced_idxs
```

mini 异常族与真实同名：`PipelineError` 为基类，`PipelineRuntimeError` 承载运行期失败，`PipelineConnectError` / `PipelineMaxComponentRuns` 分别对应连边与环上超步数。

**`mini_haystack/errors.py · 第 17–30 行`（mini 内核）**

```python
class PipelineError(MiniHaystackError):
    """管线层错误基类。"""


class PipelineConnectError(PipelineError):
    """connect() 失败：组件不存在、端口不存在、类型不匹配、一个输入连了多个上游。"""


class PipelineRuntimeError(PipelineError):
    """run() 运行期错误：输入不完整、有未消费输入、运行后仍阻塞。"""


class PipelineMaxComponentRuns(PipelineError):
    """某个组件在环里被调度的次数超过 max_runs_per_component。"""
```

四例根因与修复对照：

| 案例 | 症状 | 根因 | 修复 | 回归断言 |
|---|---|---|---|---|
| A 越权 | 带 ACL 检索返回非采购文档 `['doc::d_pred', 'doc::d_bom']` | 默认 REPLACE，运行期 filters 整体覆盖构造期 ACL | 显式 `FilterPolicy.MERGE` 枚举（非字符串） | 修复后 `['doc::d_harness', 'doc::d_quote']`，全部门采购 |
| B 模板热更新失效 | `run(template=新模板)` 仍按旧名单校验 | `run(template=)` 不重算 variables 名单 | 模板与 `required_variables` 一起换；或 `required_variables=None` 绕开校验 | 修复后输出 `问：铜价` |
| C 序列化丢数据 | dumps → loads 后检索为空（mini） | 序列化不含文档，只存结构 | loads 后重灌数据 / 换持久化 store / 启动统一 reindex | 重灌后 top3 `[d_harness, d_quote, d_pred]` |
| D 引用越界 + 外壳 | `[9]` 不报错；KeyError 被包壳 | 越界下标静默过滤；组件异常包成 `PipelineRuntimeError` | 上线前 `validate_citations` 体检；排障看 `__cause__` | 越界引用 `['9']`；合法引用 `[]`；`__cause__` 含 `KeyError` |

### 四、动手验证

演示文件：`demos/demo_29_failure_review.py`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_29
```

快照关键输出（摘自 `outputs/expected/demo_29_failure_review.txt`）：

- 案例 A：症状 `['doc::d_pred', 'doc::d_bom']`；根因 `replace`；修复（MERGE 枚举）后 `['doc::d_harness', 'doc::d_quote']`。
- 案例 B：症状 `ValueError: Missing required input variables in PromptBuilder: x. Required variables: ['...`；修复 1（模板与名单一起换）输出 `问：铜价`；绕法 `required_variables=None` 能跑通，但 variables 名单仍是 init 推断的 `['x']`。
- 案例 C：dumps → loads 后文档数 0；根因 `structure-only`；重灌后 top3 `['doc::d_harness', 'doc::d_quote', 'doc::d_pred']`。
- 案例 D：模型编造 `[9]`，AnswerBuilder 不报错；`validate_citations` 返回 `['9']`；修复后引用均合法 `[]`。组件内 `KeyError('contract_price_clause')` 被包成 `PipelineRuntimeError: Error in component 'boom' (Boom).`，`__cause__` 保留 `KeyError('contract_price_clause')`。
- 复盘卡：A `P0-数据越权` / 根因 `filter_policy 默认 REPLACE` / 修复 `显式 MERGE 枚举` / regression True；B `P1-模板热更新失效` / 根因 `run(template=) 不重算 variables` / 修复 `一起换 required_variables 或重造组件` / True；C `P1-上线后检索为空` / 根因 `序列化不含文档` / 修复 `启动时 reindex / 持久化 store` / True；D `P1-回答不可信/排障误判` / 根因 `越界引用按 idx<len(docs) 静默过滤；异常被包壳` / 修复 `validate_citations 体检 + 看 __cause__` / True。
- 真实侧对照：案例 B 错误文案与 mini 一致；修复后输出 `{'prompt': '问：铜价'}`。

复盘卡模板表（可直接复用于线上故障记录）：

| 字段 | 含义 | 本案取值示例 |
|---|---|---|
| id | 故障编号 | A / B / C / D |
| severity | 严重级别 | P0-数据越权 / P1-功能失效 |
| root | 根因落到哪个机制 / 默认值 / 错误路径 | 默认 REPLACE / 名单不重算 / 序列化不含文档 / 静默过滤 |
| fix | 修复动作与代码位置 | 显式 MERGE / 一起换名单 / reindex / 引用体检 |
| regression | 可回归的布尔断言 | 修复后检索范围 / 输出 / top3 / 引用合法项符合预期 |

改一改练习：

1. 给案例 C 补一个真实侧对照：确认 shared index 下 loads 后文档仍在，解释为什么真实侧「看起来没丢」而 mini 是空 store。
2. 把 `validate_citations` 接进 AnswerBuilder 之后的管线节点，越界引用直接阻断进入下游，而不是事后体检。

### 五、自测题与答案

1. 案例 A 为什么传字符串 `"merge"` 不能修掉越权？
答：字符串与 `FilterPolicy.MERGE` 枚举不相等，条件退化为 REPLACE；必须传枚举成员，修复后回归断言为非授权文档不再出现。

2. 案例 B 中 `required_variables=None` 绕开校验后，`variables` 名单为什么仍是 `['x']`？
答：名单在构造期按初始模板推断并缓存，`run(template=)` 不触发重算；`None` 只是跳过必填校验，不更新已缓存的 variables。

3. 案例 C 为什么 mini 侧 loads 后 store 为空，真实侧却可能还在？
答：mini 序列化不写文档；真实 InMemoryDocumentStore 默认 `shared=True`，序列化写入索引 UUID，loads 后新旧 store 共用同一内存索引，掩盖了文档缺失。

4. 案例 D 的 `[9]` 为什么没有抛异常？
答：`_extract_reference_idxs` 得到下标 8，取引用文档时按 `0 <= idx < len(documents)` 显式过滤，越界只记 warning 后 continue，属于静默丢弃。

5. 组件内 `KeyError` 在外层为什么变成 `PipelineRuntimeError`？排障时怎么找到原始异常？
答：管线把组件异常统一包成 `PipelineRuntimeError` 外壳；原始异常保留在 `__cause__`，复盘时先读外壳定位组件名与类型，再沿 `__cause__` 追到原始异常类型与消息。

# 第六篇 收尾

> 本篇是全书的收尾三篇：第 29 章把 Haystack 放回 LlamaIndex / LangGraph 的横向坐标系里做概念映射与选型；第 30 章把全书字段级契约、默认值、失败路径与设计取舍收成面试高频题速答；第 31 章给出知识地图、3.6.0 全量源码阅读顺序与进阶路线。三篇都继续遵循「mini_haystack 对照真实 v3.6.0 源码、快照可复现」的口径，不做科普式罗列。

## 第 29 章 横向对比与选型

### 一、本章目标与前置

本章回答一个求职与工程选型中绕不开的问题：在已经掌握 Haystack 3.6.0 组件契约、显式 DAG 管线、序列化与评测体系之后，它在主流 Python Agent/RAG 框架坐标系里到底处在什么位置。读完本章应当能做到：

1. 把 LlamaIndex 的 Node / Workflow、LangGraph 的 StateGraph / 状态对象，逐项映射到 Haystack 的 Component / Pipeline / Socket，并指出每一行映射在本教程哪个 demo 里实测过；
2. 用 7 个维度（强类型契约、显式 DAG、循环迭代、YAML 序列化、Agent 一等公民、内置评测、权限安全）给出 Haystack 3.6.0 的实测结论；
3. 现场对照 mini 与真实 3.6.0 的同一份管线，核对输出键、`to_dict` 顶层键与 component type 的异同，并明确一个易错点：**类所在的 Python 模块路径不等于它在 Harness 中的组成归属**。

前置要求：已完成第 5 章（组件契约）、第 6–8 章（管线图、调度、序列化）、第 20 章（Agent 循环）与第 22–23 章（评测）。本章对应 demo 为 `demo_30_compare_harnesses.py`，快照在 `outputs/expected/demo_30_compare_harnesses.txt`。本章不跑三套框架的基准测试——本机环境只有 haystack-ai 3.6.0 与 mini_haystack；所有对比结论都以本教程实测快照为准，不外推未验证的基准数字。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| Component（组件） | 实现 `__haystack_input__` / `__haystack_output__` 两个 Sockets、提供 `run(**kwargs) -> dict` 的执行单元；Harness 中最小可复用计算单元 | `core/component/component.py`；`mini_haystack/component.py` |
| Pipeline（管线） | 由组件节点与 socket 连边构成的静态有向图；调度器按拓扑顺序把上游输出送到下游输入端口 | `core/pipeline/base.py`；`mini_haystack/pipeline.py` |
| Socket（端口） | 组件输入/输出的类型化槽位；输入端口来自 `run` 签名注解，输出端口只来自 `@component.output_types` | `mini_haystack/component.py` |
| 概念映射表 | 把 A 框架的执行单元、连接方式、状态共享、分支、循环、嵌套、序列化、Agent、评测、可观测、工具注册等概念逐项对齐到目标框架的对照表 | 本章 demo_30 |
| 选型矩阵 | 按维度列出候选框架「有 / 部分 / 无 / 需自建」结论、依据与证据 demo 的对照表 | 本章 demo_30 |
| component type 前缀 | 序列化字典中组件 `type` 字段的全限定类名前缀；mini 为 `mini_haystack.*`，真实为 `haystack.*`，是 parity 中唯一预期 DIFF | `core/pipeline/base.py` `to_dict` |

### 三、真实源码逐段讲解

#### 3.1 真实源码：`to_dict` 顶层键与组件序列化路径

真实 `PipelineBase.to_dict`（`haystack/core/pipeline/base.py#L152-L190`）先遍历图上每个组件节点，调用 `component_to_dict(instance, name)` 得到组件字典；再把连边按目标 socket 重排顺序（variadic 端口保持连线顺序），最后落成 `metadata`、`max_runs_per_component`、`components`、`connections`、`connection_type_validation` 五个顶层键。这里有三个字段级要点：第一，顶层键**不包含**文档数据——`InMemoryDocumentStore` 里的文档不进序列化结果；第二，`components` 字典的值是组件序列化字典，其中 `type` 字段是全限定类名；第三，连边顺序在真实侧往返后可能变化（见 `docs/mini_deltas.md` 第 9 条），mini 侧往返后 `to_dict()` 相等。

**`haystack/core/pipeline/base.py · 第 152–190 行`（真实源码）**

```python
    def to_dict(self) -> dict[str, Any]:
        """
        Serializes the pipeline to a dictionary.

        This is meant to be an intermediate representation but it can be also used to save a pipeline to file.

        :returns:
            Dictionary with serialized data.
        """
        components = {}
        for name, instance in self.graph.nodes(data="instance"):
            components[name] = component_to_dict(instance, name)

        edges = list(self.graph.edges.data())
        # graph.edges lists connections by sender, so connections into the same socket are put back in the order they
        # were made: that order is the order in which a variadic socket receives its inputs
        slots_by_socket: dict[tuple[str, str], list[int]] = {}
        for index, (_, receiver, edge_data) in enumerate(edges):
            slots_by_socket.setdefault((receiver, edge_data["to_socket"].name), []).append(index)
        for slots in slots_by_socket.values():
            in_connection_order = sorted(
                (edges[slot] for slot in slots),
                key=lambda edge: _connection_index(socket=edge[2]["to_socket"], sender=edge[0]),
            )
            for slot, edge in zip(slots, in_connection_order, strict=True):
                edges[slot] = edge

        connections = []
        for sender, receiver, edge_data in edges:
            sender_socket = edge_data["from_socket"].name
            receiver_socket = edge_data["to_socket"].name
            connections.append({"sender": f"{sender}.{sender_socket}", "receiver": f"{receiver}.{receiver_socket}"})
        return {
            "metadata": self.metadata,
            "max_runs_per_component": self._max_runs_per_component,
            "components": components,
            "connections": connections,
            "connection_type_validation": self._connection_type_validation,
        }
```

设计取舍上，真实侧把连边排序逻辑写在 `to_dict` 里，是为了让 variadic（可变参）输入端口在反序列化后仍保持接收顺序；代价是 `to_dict` 不再是纯内存结构快照，序列化顺序与连线历史耦合。失败路径：组件自身 `to_dict` 抛错会向上冒泡，管线层不做吞掉；`connections` 中每条记录都是 `{"sender": "组件.输出端口", "receiver": "组件.输入端口"}` 字符串形式。

#### 3.2 mini 对照：同一份顶层键，前缀不同

mini 的 `Pipeline.to_dict`（`mini_haystack/pipeline.py#L293-L308`）结构与真实一一对应：同样五个顶层键，同样把组件交给 `component_to_dict`，连边同样序列化为 sender/receiver 字符串。差别只在组件注册表：mini 的 `type` 由 `mini_haystack` 包名生成，真实由 `haystack` 包名生成。

**`mini_haystack/pipeline.py · 第 293–308 行`（mini 内核）**

```python
    def to_dict(self) -> dict[str, Any]:
        components = {name: component_to_dict(node["instance"], name) for name, node in self._nodes.items()}
        connections = [
            {
                "sender": f"{e['sender']}.{e['from_socket'].name}",
                "receiver": f"{e['receiver']}.{e['to_socket'].name}",
            }
            for e in self._edges
        ]
        return {
            "metadata": dict(self.metadata),
            "max_runs_per_component": self._max_runs_per_component,
            "components": components,
            "connections": connections,
            "connection_type_validation": self._connection_type_validation,
        }
```

对照 demo_30 现场快照：mini 输出键 `{'bm25': ['documents'], 'prompt': ['prompt']}`，真实输出键完全相同；两侧 `to_dict` 顶层键都是 `['components', 'connection_type_validation', 'connections', 'max_runs_per_component', 'metadata']`；唯一不同是 component type——mini 为 `mini_haystack.retrievers.InMemoryBM25Retriever`，真实为 `haystack.components.retrievers.in_memory.bm25_retriever.InMemoryBM25Retriever`；两侧 BM25 top2 都是 `['doc::d_harness', 'doc::d_quote']`。

#### 3.3 易错点：模块路径不是组成归属

面试中容易把「类所在模块」当成「Harness 组成」来背，这是错的。组件在 Harness 中的归属由它的端口契约（输入/输出 socket、`run` 语义）决定，而 Python 模块路径只是打包布局。例如 `InMemoryBM25Retriever` 在真实源码里位于 `components/retrievers/in_memory/bm25_retriever.py`，但它在 Harness 中的角色是「检索器」；`MockChatGenerator` 位于 `components/generators/chat/mock.py`，角色是「生成器」。反过来，模块路径前缀差异（`mini_haystack.retrievers` vs `haystack.components.retrievers.in_memory.bm25_retriever`）只影响序列化 type 字符串与反序列化时的模块解析，不影响端口契约、连线规则与运行行为。读源码时先看 `__haystack_input__` / `__haystack_output__` 与 `run` 签名，再去看它落在哪个包目录，顺序不能反。

#### 3.4 12 行概念映射（LlamaIndex / LangGraph → Haystack）

下表 12 行与 demo_30 快照逐行一致，每行都注明证据 demo；这也是选型时把旧框架经验迁移到 Haystack 的对照表。

| Harness 概念 | LlamaIndex | LangGraph | Haystack 3.6.0 | 证据 demo |
|---|---|---|---|---|
| 执行单元 | Node / Workflow step | StateGraph 节点函数 | Component（@component + run） | demo_01 / demo_21 |
| 连接方式 | Context / 参数传递 | add_edge / add_conditional_edges | `pipeline.connect("a.out", "b.in")` | demo_16 |
| 类型约束 | Input/Output 类型注解 | TypedDict 状态 | Socket 类型 + `connection_type_validation` | demo_16 / demo_21 |
| 状态共享 | Context / 外部 KV | State（TypedDict） | 无全局状态：数据只在 socket 上流动 | demo_13 |
| 条件分支 | Branch / Router | 条件边 | MetadataRouter / ConditionalRouter | demo_10 |
| 循环 | Workflow loop | 回到前驱节点的边 | 不支持反馈环（static 图 DAG）→ SuperComponent 嵌套 | demo_17 / demo_20 |
| 嵌套复用 | Sub-workflow | 子图 / 节点包图 | SuperComponent（`add_component` 不接受 Pipeline） | demo_20 |
| 序列化 | to_json / from_json | checkpointer | to_dict / dumps（YAML）；不存文档 | demo_22 |
| Agent | FunctionAgent / ReActAgent | create_react_agent | Agent 组件（工具在 haystack.tools；无 ToolInvoker） | demo_15 / demo_19 |
| 评测 | 内置 evaluator 少 | 靠 LangSmith | DocumentMRREvaluator / Recall / AEM / Faithfulness | demo_24 / demo_25 |
| 可观测 | CallbackManager | LangSmith / Langfuse | Tracer 抽象 + LoggingTracer + span/tags | demo_23 |
| 工具注册 | FunctionTool | Tool / @tool | haystack.tools.Tool / Toolset / ComponentTool | demo_15 / demo_19 |

#### 3.5 7 维选型矩阵与 4 条建议

| 维度 | 结论 | 依据（实测口径） | 证据 demo |
|---|---|---|---|
| 强类型 socket 契约 | 有 | connect 时校验类型；不兼容抛 `PipelineConnectError` | demo_16 |
| 显式 DAG 管线 | 有 | 静态图；反馈环 connect 可过但 run 失败 | demo_17 |
| 循环 / 迭代 | 部分 | 无原生循环；Agent 的步进循环在 Agent 组件内部；SuperComponent 嵌套 | demo_19 / demo_20 |
| YAML 序列化 | 有 | to_dict/dumps；文档不进 YAML；loads 需白名单 `allowed_modules`/`unsafe` | demo_22 |
| Agent 一等公民 | 部分 | 3.6.0 有 Agent 组件 + haystack.tools，但无 ToolInvoker；真实与 mini 的 max_steps 行为有差异 | demo_19 |
| 内置评测 | 有 | MRR / Recall(多模式) / AEM / Faithfulness / ContextRelevance(真实侧) | demo_24 / demo_25 |
| 权限与安全 | 需自建 | 检索器 `filter_policy` 默认 REPLACE 易越权；无内置注入防护（mini 的 InstructionGuard 为教学件） | demo_26 |

4 条建议（与快照一致）：① 要「管线即 DAG + YAML 配置化 + 内置 RAG 评测」，Haystack 3.6.0 是最省事的 Python 选型，记住 `filter_policy` 要显式 MERGE；② 要「循环、人在回路、多轮状态机」，LangGraph 更合适，Haystack 只能在 Agent 组件里写循环，或用 SuperComponent 拆子图；③ 要「索引抽象 + 多数据源连接器」，LlamaIndex 的 Node/Index/QueryEngine 概念更全，Haystack 的 InMemoryDocumentStore 是教学/测试级；④ 迁移时注意三处口径：反馈环不可用、`add_component(Pipeline)` 不可用、loads 需白名单且有 shared index 语义。

### 四、动手验证

**demo 文件**：`demos/demo_30_compare_harnesses.py`

**运行命令**（在 `haystack_tutorial` 目录下）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_30
```

**快照关键输出**（逐字摘自 `outputs/expected/demo_30_compare_harnesses.txt`）：

```
- mini 输出键: {'bm25': ['documents'], 'prompt': ['prompt']}
- mini to_dict 顶层键: ['components', 'connection_type_validation', 'connections', 'max_runs_per_component', 'metadata']
- mini component type: mini_haystack.retrievers.InMemoryBM25Retriever
- 真实 输出键: {'bm25': ['documents'], 'prompt': ['prompt']}
- 真实 to_dict 顶层键: ['components', 'connection_type_validation', 'connections', 'max_runs_per_component', 'metadata']
- 真实 component type: haystack.components.retrievers.in_memory.bm25_retriever.InMemoryBM25Retriever
- 断言：两侧输出键/顶层键一致: True
- 断言：type 前缀不同是预期（mini_haystack.* vs haystack.*）: True
- 真实侧检索 top2: ['doc::d_harness', 'doc::d_quote']
- mini 检索 top2: ['doc::d_harness', 'doc::d_quote']
```

快照中另含：概念映射表 12 行、选型矩阵 7 维、选型建议 4 条，三条断言均为 `True`。

**改一改练习**：

1. 在 demo_30 的 mini 管线里把 `PromptBuilder` 换成 `ChatPromptBuilder`，先对照 `to_dict` 顶层键是否仍为五个、组件 `type` 前缀是否仍为 `mini_haystack.`，再运行 `--check` 观察快照差异。
2. 任选映射表中「循环」一行，写出 LangGraph 回边与 Haystack 反馈环的两处失败行为差异（connect 阶段、run 阶段分别报什么错），对照第 6 章 demo_17 的快照核对。

### 五、自测题与答案

1. Haystack 管线 `to_dict` 的五个顶层键分别是什么？文档数据会不会被序列化进去？
答：五个顶层键为 `metadata`、`max_runs_per_component`、`components`、`connections`、`connection_type_validation`；文档数据不进序列化结果，`InMemoryDocumentStore` 中的文档需在 `loads` 后重新灌入或改用持久化存储。

2. demo_30 现场对照中，mini 与真实侧的 component type 差异具体是什么？为什么说这是预期内的唯一 DIFF？
答：mini 为 `mini_haystack.retrievers.InMemoryBM25Retriever`，真实为 `haystack.components.retrievers.in_memory.bm25_retriever.InMemoryBM25Retriever`；两侧输出键、顶层键与检索结果完全一致，只有序列化 type 的包前缀不同，属于 parity 测试中预期保留的 1 项 DIFF。

3. 为什么说「类所在模块路径不等于 Harness 组成归属」？判断一个组件角色应该看什么？
答：模块路径只是 Python 打包布局，组件在 Harness 中的角色由输入/输出 socket 契约与 `run` 语义决定；判断时先看 `__haystack_input__` / `__haystack_output__` 与 `run` 签名，再看包目录。

4. 7 维选型矩阵中，Haystack 在「循环 / 迭代」与「Agent 一等公民」两维为什么是「部分」而不是「有」？
答：循环维度无原生反馈环，步进循环只能写在 Agent 组件内部或靠 SuperComponent 嵌套；Agent 维度虽有 Agent 组件与 haystack.tools，但 3.6.0 无 ToolInvoker，且真实与 mini 在超步数行为上存在口径差异。

5. 三条迁移口径风险是什么？
答：反馈环不可用（connect 可过、run 失败）；`add_component(Pipeline)` 不可用（真实报 `AttributeError: 'Pipeline' object has no attribute '__haystack_input__'`）；`loads` 需白名单 `allowed_modules`/`unsafe`，且存在 shared index 语义。

## 第 30 章 面试高频题与机制速答

### 一、本章目标与前置

本章把全书散落在各章的字段级契约、默认值、失败路径与设计取舍收成一组可直接用于面试作答的高频题。面试回答 Haystack 类问题时，区分度往往不在「会不会用」，而在能不能说清：默认值是什么、非法输入走到哪条失败分支、报错文案长什么样、框架为什么这样取舍。读完本章应当能对 15 组高频题给出字段级速答，覆盖数据基元、组件契约、管线、序列化、检索融合、工具/Agent、评测与安全八条线。

前置要求：已通读第 1–28 章并跑通 demo_24、demo_25 两个评测案例；本章引用的实测数字全部来自 `outputs/expected/demo_24_retrieval_eval.txt` 与 `demo_25_generation_e2e_eval.txt`，不使用未实测的基准值。本章对应 demo 为 `demo_24_retrieval_eval.py`、`demo_25_generation_e2e_eval.py`。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| 字段级契约 | 组件构造参数、输入端口、返回键、默认值与异常文案的显式约定，面试作答时需落到具体字段 | 全书各组件 |
| 失败路径 | 非法输入/缺参/类型不兼容/工具失败等分支下框架抛出的异常类型、文案与是否吞错 | `core/errors.py`；`mini_haystack/errors.py` |
| 反序列化白名单 | `loads`/`from_dict` 允许实例化的模块列表；真实默认只信任 `haystack`、`builtins`、`typing`、`collections` 等 | `core/pipeline/base.py` |
| shared index | 真实 `InMemoryDocumentStore` 默认 `shared=True`，序列化写入索引 UUID，`loads` 后新旧 store 共用同一内存索引 | `document_stores/in_memory/document_store.py` |
| RRF（倒数排名融合） | 多路召回融合算法，`score = sum(w_i * n/(k+rank_i)) / (n/k)`，k 默认 61 | `components/joiners/document_joiner.py` |
| 评测口径 | 指标的比较字段、命中判定、截断窗口与聚合方式；同一份检索结果口径不同分数不同 | `components/evaluators/` |

### 三、真实源码逐段讲解

#### 3.1 真实源码：`loads` 白名单入口与委托路径

真实 `PipelineBase.loads`（`haystack/core/pipeline/base.py#L338-L377`）先把序列化字符串交给 Marshaller 反序列化，marshalling 失败统一包成 `DeserializationError` 并保留原始异常为 `__cause__`；随后委托 `from_dict`，白名单参数 `allowed_modules`、`unsafe` 透传到反序列化内部。默认只信任 `haystack`、`haystack_integrations`、`haystack_experimental`、`builtins`、`typing`、`collections` 下的模块；`unsafe=True` 才整体绕过白名单。未知 type 或 `__main__` 下的组件在默认口径下抛 `DeserializationError`。

**`haystack/core/pipeline/base.py · 第 338–377 行`（真实源码）**

```python
    def loads(
        cls: type[T],
        data: str | bytes | bytearray,
        marshaller: Marshaller = DEFAULT_MARSHALLER,
        callbacks: DeserializationCallbacks | None = None,
        *,
        allowed_modules: list[str] | None = None,
        unsafe: bool = False,
    ) -> T:
        """
        Creates a `Pipeline` object from the string representation passed in the `data` argument.

        :param data:
            The string representation of the pipeline, can be `str`, `bytes` or `bytearray`.
        :param marshaller:
            The Marshaller used to create the string representation. Defaults to `YamlMarshaller`.
        :param callbacks:
            Callbacks to invoke during deserialization.
        :param allowed_modules:
            Additional module patterns whose classes may be imported during deserialization.
            By default, only modules under `haystack`, `haystack_integrations`, `haystack_experimental`,
            `builtins`, `typing`, and `collections` are trusted.
        :param unsafe:
            If `True`, bypass the deserialization allowlist entirely. Only use this when you fully
            trust the source of the serialized data — any class in any importable module can be
            instantiated.
        :raises DeserializationError:
            If an error occurs during deserialization.
        :returns:
            A `Pipeline` object.
        """
        try:
            deserialized_data = marshaller.unmarshal(data)
        except Exception as e:
            raise DeserializationError(
                "Error while unmarshalling serialized pipeline data. This is usually "
                "caused by malformed or invalid syntax in the serialized representation."
            ) from e

        return cls.from_dict(deserialized_data, callbacks, allowed_modules=allowed_modules, unsafe=unsafe)
```

失败路径要点：Marshaller 解析失败（坏 YAML/非法语法）的异常被包成 `DeserializationError: Error while unmarshalling serialized pipeline data. ...`；反序列化阶段的模块解析错误由 `from_dict` 侧抛出。设计取舍：白名单是安全边界，避免加载不可信 YAML 时任意实例化类；代价是用户自定义组件必须显式 `allowed_modules=['__main__']` 或 `unsafe=True`。

#### 3.2 mini 对照：签名对齐，不做白名单校验

mini 的 `loads`（`mini_haystack/pipeline.py#L353-L361`）保留 `allowed_modules`、`unsafe` 两个签名参数以对齐真实 3.6.0，但**不做模块白名单校验**；解析 YAML 失败同样包 `DeserializationError`，随后走 `from_dict` 从注册表或 `_resolve_type` 解析类型，未知 type 抛 `PipelineError`/`DeserializationError`。

**`mini_haystack/pipeline.py · 第 353–361 行`（mini 内核）**

```python
    def loads(cls, data: str, *, allowed_modules: list[str] | None = None, unsafe: bool = False) -> "Pipeline":
        # allowed_modules / unsafe 仅为签名对齐真实 3.6.0；mini 不做模块白名单校验
        try:
            parsed = load_yaml(data)
        except DeserializationError:
            raise
        except Exception as e:
            raise DeserializationError("Error while unmarshalling serialized pipeline data.") from e
        return cls.from_dict(parsed)
```

这条差异对应 `docs/mini_deltas.md` 第 2、3 条：真实侧 `__main__` 组件默认抛错、shared index 让 6 篇文档往返后仍在；mini 侧 `to_dict` 不写 documents，`loads` 后是空 store，需要重新灌数据。面试时必须把「真实侧行为」与「mini 教学语义」分开讲，不能混为一谈。

#### 3.3 十五组高频题速答

下表按主题给出高频问法与机制速答；字段、默认值、失败路径与取舍均以快照和源码为准。

| # | 主题 | 高频问法 | 机制速答（字段 / 默认值 / 失败路径 / 取舍） |
|---|---|---|---|
| 1 | Document id | 文档 id 怎么生成？能不能显式指定？ | 缺省为 `content + meta + embedding` 的 sha256（64 hex）；构造时可显式传 `id`；`replace_document(doc, **changes)` 复制替换字段。id 哈希口径决定切分子文档的 `source_id` 追溯链 |
| 2 | flatten | `to_dict(flatten=True)` 与 `False` 形状差在哪？ | `flatten=True` 把 meta 展平到顶层；`flatten=False` 保留 `meta`、`blob`、`sparse_embedding` 键；`from_dict` 可往返 |
| 3 | ChatMessage to_dict | 消息字典长什么样？角色有哪些？ | `to_dict()` → `{"role","meta","name","content":[...]}`，文本块 `{"text"}`、`{"tool_call"}`、`{"tool_call_result"}`；角色 `USER/SYSTEM/ASSISTANT/TOOL`；`from_dict` 缺 `role` 抛 `KeyError`，未知 role 抛 `ValueError` |
| 4 | DuplicatePolicy | 写重复文档有哪几种策略？ | 枚举 `NONE=0 / SKIP=1 / OVERWRITE=2 / FAIL=3`；mini 侧 NONE 等价 FAIL；写入策略在 `write_documents(docs, policy=...)` 与 `DocumentWriter` 上配置 |
| 5 | FilterPolicy 默认 REPLACE | 为什么检索器默认 REPLACE 会越权？ | 默认 `FilterPolicy.REPLACE`：运行期 `filters` 整体覆盖构造期 ACL；改为显式 `FilterPolicy.MERGE` 才是构造期 AND 运行期；传字符串 `"merge"` 会静默退化为 REPLACE（枚举不是字符串） |
| 6 | RRF k=61 | 混合融合的分数怎么算？k 为什么是 61？ | RRF `score = sum(w_i * n/(61+rank_i)) / (n/61)`，k=61 是 RRF 论文经验值；`weights` 默认均分并归一化；`documents` 为 `Variadic[list[Document]]` |
| 7 | connect 校验 | 连边时校验什么？报错类型？ | 双向校验：输出端口存在且类型兼容输入端口；类型不兼容抛 `PipelineConnectError`；未知 socket、未声明输出键走 warning 路径；`connection_type_validation=False` 可关闭类型校验 |
| 8 | loads 白名单 / shared index | 序列化往返有哪些坑？ | 真实默认拒 `__main__` 模块，需 `allowed_modules=['__main__']` 或 `unsafe=True`；未知 type 抛 `DeserializationError: Refusing to deserialize ...`；shared index 让真实 store 往返后文档仍在，mini 往返后为空需重灌 |
| 9 | SuperComponent | 子管线怎么复用？映射规则？ | `SuperComponent(pipeline, input_mapping=None, output_mapping=None)`；默认输入映射=未连线输入按名分组，默认输出映射 `{"r.documents":"documents"}`；端口冲突/端口不存在/`pipeline=None` 抛 `ValueError`；`add_component(Pipeline)` 两侧都拒绝 |
| 10 | required_variables 与热替换 | 模板变量校验有几种写法？热替换陷阱是什么？ | 三种：`"*"`（全部变量必填）、名单（列表）、`None`（不校验）；`run(template=...)` 不重算 variables 名单，仍按旧 `required_variables` 校验，抛 `ValueError: Missing required input variables in PromptBuilder: x`；修复是模板与 required_variables 一起换，或 `required_variables=None` |
| 11 | AnswerBuilder 越界 | 引用编号超出文档列表会怎样？ | `_extract_reference_idxs` 得到下标后按 `idx < len(documents)` 静默过滤，不报错；`[9]` 这类越界引用被静默丢弃，上线前需加 validate_citations 体检把越界引用列为阻断项 |
| 12 | 3.6.0 无 ToolInvoker | 工具类在哪个模块？ | `haystack/components/tools/` 在 3.6.0 为空目录，不存在 `ToolInvoker`；工具类在 `haystack.tools`：`Tool` / `@tool` / `Toolset` / `ComponentTool` / `PipelineTool` / `AgentTool` / `SearchableToolset`；`from haystack.components.tools import ToolInvoker` 报 `ModuleNotFoundError` |
| 13 | Agent 超步数 / 未知工具 | Agent 循环失败路径有哪些？ | 未知工具走工具错误分支；工具抛错受 `raise_on_tool_invocation_failure` 控制；真实侧超 `max_agent_steps` 不抛错，返回 `exit_reason='max_agent_steps'`；mini 侧抛 `AgentMaxStepsError`；真实返回键含 `step_count/tool_call_counts/token_usage`，mini 仅 `messages/last_message` |
| 14 | eval 指标口径 | MRR / Recall / AEM / Faithfulness 怎么算？ | 见 3.4 口径表；比较字段默认 `content`，可换 `id`/`meta.key`；`top_k` 截断窗口只看前 k 条；AEM 逐字相等不做数值归一 |
| 15 | Secret 脱敏 | 凭证对象怎么避免泄露？ | `Secret.from_token` 的 repr/str 不暴露明文，`to_dict()` 抛 `ValueError: Cannot serialize token-based secret. Use an alternative secret type like env...`；`from_env_var(name, strict=True)` 可序列化，`resolve_value()` 在变量缺失且 strict 时抛错；env 形态可 `from_dict` 往返 |

#### 3.4 评测指标口径与实测数字（demo_24 / demo_25）

| 指标 | 口径要点 | 本教程实测（快照） | 快照 |
|---|---|---|---|
| DocumentMRREvaluator | 第一条命中文档排名倒数的均值；比较字段默认 `content`，可 `id`/`meta.key`；`top_k` 截断；分数 [0,1] | MRR(content)=1.0、MRR(id)=1.0，individual `[1.0,1.0,1.0,1.0,1.0]`；meta.key 比较第 2 名命中 → 0.5 | demo_24 |
| DocumentRecallEvaluator | `SINGLE_HIT` 期望文档在检索集内记 1；`MULTI_HIT` 期望文档逐个计入、命中比例；枚举与字符串 `"single_hit"/"multi_hit"` 等价 | SINGLE_HIT=1.0（`[1.0×5]`）；MULTI_HIT=0.9（`[1.0,1.0,1.0,1.0,0.5]`）；MULTI 不高于 SINGLE | demo_24 |
| AnswerExactMatchEvaluator | 逐字相等，不做数值/语义归一；`"241.0" ≠ "241"`、`"50" ≠ "50%"` | demo_24 individual `[1,0,1]`，score 0.666667；demo_25 individual `[1,0,1,1]`，score 0.75 | demo_24 / demo_25 |
| FaithfulnessEvaluator | 陈述级打分均值；输出键 `individual_scores/meta/results/score`；`raise_on_failure=False` 时失败题剔除出均分 | demo_25 individual `[1.0,0.5,1.0,0.0]`，score 0.625；失败题 status=`error`、score=`nan`，剔除后总分 1.0 | demo_25 |

错误路径速记（demo_24 快照原文口径）：`top_k=0` 或 `top_k=True` 抛 `ValueError: top_k must be a positive integer or None, got 0.`；`ground_truth` 为空抛 `ValueError: ground_truth_documents and retrieved_documents must be provided.`；两列表长度不一致抛 `ValueError: The length of ground_truth_documents and retrieved_documents must be the sam...`；非法 mode 抛 `ValueError: Unknown recall mode 'first_hit'. Supported modes are: ['single_hit', 'multi_...`；比较字段不支持抛 `ValueError: Unsupported document_comparison_field: 'title'. Use 'content', 'id', or 'met...`。Faithfulness 侧缺键、不等长、非列表、空列表、`chat_generator=None` 各有对应 `ValueError`，文案见 demo_25 快照第 5 节。

### 四、动手验证

**demo 文件**：`demos/demo_24_retrieval_eval.py`、`demos/demo_25_generation_e2e_eval.py`

**运行命令**（在 `haystack_tutorial` 目录下）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_24
.\.venv\Scripts\python.exe demos\run_all.py --check demo_25
```

**快照关键输出**（逐字摘自 `outputs/expected/demo_24_retrieval_eval.txt`）：

```
- MRR(content) score / individual: (1.0, [1.0, 1.0, 1.0, 1.0, 1.0])
- Recall SINGLE_HIT: (1.0, [1.0, 1.0, 1.0, 1.0, 1.0])
- Recall MULTI_HIT: (0.9, [1.0, 1.0, 1.0, 1.0, 0.5])
- AEM individual / score: ([1, 0, 1], 0.666667)
```

**快照关键输出**（逐字摘自 `outputs/expected/demo_25_generation_e2e_eval.txt`）：

```
- AEM individual / score: ([1, 0, 1, 1], 0.75)
- Recall(MULTI_HIT) individual / score: ([1.0, 1.0, 1.0, 1.0], 1.0)
- individual_scores / 总分: ([1.0, 0.5, 1.0, 0.0], 0.625)
- raise_on_failure=False：失败题 status / score: ('error', 'nan')
- 失败题被剔除后的总分: (1.0, 1.0)
```

**改一改练习**：

1. 把 demo_24 的比较字段从 `content` 改成 `id`，核对 MRR individual 是否仍为全 1；再改成一个不存在的字段（如 `title`），记录抛出的 `ValueError` 文案。
2. 在 demo_25 中把 Faithfulness 某题的裁判 JSON 改成缺 `statement_scores`，对照快照确认报错键名；再把 `raise_on_failure` 设为 `False`，观察失败题 status/score 与剔除后总分。

### 五、自测题与答案

1. `ChatMessage.from_dict` 遇到缺 `role` 与未知 role 分别抛什么异常？
答：缺 `role` 抛 `KeyError`；未知 role 抛 `ValueError`。

2. 为什么检索器 `filter_policy` 默认 REPLACE 会造成越权？正确修法是什么？
答：默认 REPLACE 让运行期 `filters` 整体覆盖构造期 ACL，ACL 被顶掉后返回非授权文档；修法是显式传 `FilterPolicy.MERGE` 枚举（不能传字符串 `"merge"`，字符串会静默退化为 REPLACE）。

3. RRF 融合公式中 k 取多少？权重默认如何处理？
答：k=61；`weights` 默认均分并归一化，分数按 `sum(w_i * n/(61+rank_i)) / (n/61)` 计算。

4. 真实 `Pipeline.loads` 为什么对 `__main__` 模块组件抛错？怎么放行？
答：默认反序列化白名单只信任 `haystack`、`builtins`、`typing`、`collections` 等模块；`__main__` 下的自定义组件需显式 `allowed_modules=['__main__']`，或在完全可信场景下 `unsafe=True` 绕过白名单。

5. 3.6.0 里 `ToolInvoker` 在哪里？为什么 `from haystack.components.tools import ToolInvoker` 会失败？
答：`haystack/components/tools/` 在 3.6.0 为空目录，不存在 ToolInvoker；工具类在 `haystack.tools`（`Tool`/`@tool`/`Toolset` 等），旧导入路径报 `ModuleNotFoundError`。

6. Faithfulness 总分 0.625 是怎么算出来的？`raise_on_failure=False` 时失败题怎么处理？
答：individual `[1.0, 0.5, 1.0, 0.0]` 求和 2.5，除以 4 得 0.625；`raise_on_failure=False` 时失败题 status=`error`、score=`nan`，从均分中剔除，剔除后总分 1.0。

7. AnswerBuilder 遇到越界引用编号（如 `[9]`）会不会报错？上线前应补什么校验？
答：不报错，按下标 `< len(documents)` 静默过滤；上线前需加 validate_citations 体检，把越界引用列为阻断项，避免不可信答案带着伪造引用流出。

## 第 31 章 课程总结与进阶路线

### 一、本章目标与前置

本章是全书收束：把 30 章内容按 Harness 组成归并成一张知识地图，给出读 Haystack 3.6.0 全量源码的推荐顺序，并列出从本教程走向生产工程的进阶路线与常见误区。读完本章应当能做到：

1. 对着知识地图说出每个 Harness 组成对应章节、demo 与真实源码位置；
2. 按「dataclasses → core/component → core/pipeline → document_stores → components → tools/agents → tracing → evaluators」的顺序独立阅读 `_refs/haystack` 全量源码；
3. 明确五个进阶方向：异步管线、持久化存储与向量库集成、评测集与 CI、可观测接入、Agent 化改造；
4. 避开全书反复出现的高频误区。

前置要求：已完成第 29、30 章；本章对应 demo 为 `demo_29_failure_review.py`（四例复盘）与 `demo_30_compare_harnesses.py`（横向对比），快照分别在 `outputs/expected/demo_29_failure_review.txt`、`demo_30_compare_harnesses.txt`。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
|---|---|---|
| 知识地图 | 把 Harness 组成映射到章节、demo、源码行号的索引表，用于复盘与面试回溯 | 本章 |
| 源码阅读顺序 | 从数据基元到组件、管线、存储、业务组件、工具 Agent、观测、评测的依赖递进路径 | `_refs/haystack/haystack/` |
| run_async | 管线异步执行入口，真实侧带 `concurrency_limit` 真并发调度；mini 侧直接转同步 | `core/pipeline/pipeline.py` |
| 失败复盘卡 | 每条故障记录 severity、root、fix、可回归断言的模板；本教程四例均为 P0/P1 且回归 True | demo_29 |
| 生产化清单 | 配置/env、生命周期、并发、降级、评测、观测、安全上线前必须落地的工程项 | 第 24–26 章 |

### 三、真实源码逐段讲解

#### 3.1 真实源码：`run_async` 异步入口与并发参数

真实 `Pipeline.run_async`（`haystack/core/pipeline/pipeline.py#L1095-L1160`）是管线接入异步工作流的入口：签名为 `async def run_async(self, data, include_outputs_from=None, concurrency_limit=4)`，内部调度 `run_inner` 执行，组件可以在异步上下文里非阻塞执行；`concurrency_limit` 限制并发组件数。这是生产侧把 RAG 管线挂进 FastAPI/异步消息队列时的标准入口。

**`haystack/core/pipeline/pipeline.py · 第 1095–1160 行`（真实源码）**

````python
    async def run_async(
        self, data: dict[str, Any], include_outputs_from: set[str] | None = None, concurrency_limit: int = 4
    ) -> dict[str, Any]:
        """
        Provides an asynchronous interface to run the pipeline with provided input data.

        This method allows the pipeline to be integrated into an asynchronous workflow, enabling non-blocking
        execution of pipeline components.

        Usage:
        ```python
        import asyncio

        from haystack import Document
        from haystack.components.builders import ChatPromptBuilder
        from haystack.components.generators.chat import OpenAIResponsesChatGenerator
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
        from haystack import Pipeline
        from haystack.dataclasses import ChatMessage
        from haystack.document_stores.in_memory import InMemoryDocumentStore

        # Write documents to InMemoryDocumentStore
        document_store = InMemoryDocumentStore()
        document_store.write_documents([
            Document(content="My name is Jean and I live in Paris."),
            Document(content="My name is Mark and I live in Berlin."),
            Document(content="My name is Giorgio and I live in Rome.")
        ])

        prompt_template = [
            ChatMessage.from_user(
                '''
                Given these documents, answer the question.
                Documents:
                {% for doc in documents %}
                    {{ doc.content }}
                {% endfor %}
                Question: {{question}}
                Answer:
                ''')
        ]

        retriever = InMemoryBM25Retriever(document_store=document_store)
        prompt_builder = ChatPromptBuilder(template=prompt_template)
        llm = OpenAIResponsesChatGenerator()

        rag_pipeline = Pipeline()
        rag_pipeline.add_component("retriever", retriever)
        rag_pipeline.add_component("prompt_builder", prompt_builder)
        rag_pipeline.add_component("llm", llm)
        rag_pipeline.connect("retriever", "prompt_builder.documents")
        rag_pipeline.connect("prompt_builder", "llm")

        # Ask a question
        question = "Who lives in Paris?"

        async def run_inner(data, include_outputs_from):
            return await rag_pipeline.run_async(data=data, include_outputs_from=include_outputs_from)

        data = {
            "retriever": {"query": question},
            "prompt_builder": {"question": question},
        }

        results = asyncio.run(run_inner(data, include_outputs_from={"retriever", "llm"}))

````

字段与失败路径：`data` 按 `组件名.端口` 组织；`include_outputs_from` 显式要求叶子之外的组件输出；异步入口与同步 `run` 共用同一套输入校验与调度规则。设计取舍：真实侧保留 `concurrency_limit` 以控制并发度，避免多路召回/生成把下游供应商打爆；代价是调度器需要维护并发槽位。未覆盖的真实能力（breakpoint/snapshot、OpenTelemetry exporter、proxy tag）见 `docs/mini_deltas.md` 未实现清单。

#### 3.2 mini 对照：异步入口直接转同步

mini 的 `run_async`（`mini_haystack/pipeline.py#L622-L628`）只保留异步签名，内部直接调用同步 `run`，不做并发调度；这是教学内核有意保留的简化，对应 `docs/mini_deltas.md` 未实现清单中的「Async 调度（run_async 直接转同步）」。

**`mini_haystack/pipeline.py · 第 622–628 行`（mini 内核）**

```python
    async def run_async(
        self,
        data: dict[str, Any] | None = None,
        include_outputs_from: set[str] | list[str] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """异步入口：mini 侧直接同步执行 ``run``（真实侧是真并发调度）。"""
        return self.run(data, include_outputs_from)
```

读真实源码时注意：异步路径与同步路径共享组件契约，组件本身不需要为异步单独写一套端口；进阶到生产时，需要把 mock 嵌入/生成替换为真实供应商，并在异步上下文里评估并发上限与超时降级。

#### 3.3 知识地图：组成 → 章节 → demo → 源码位置

| Harness 组成 | 章节 | demo | 真实源码位置（v3.6.0） |
|---|---|---|---|
| 数据基元 Document / ChatMessage / Secret | 第 1 章 | demo_01、demo_18 | `dataclasses/document.py` L33、`dataclasses/chat_message.py` L306、`utils/auth.py` L38 |
| 入库前处理：转换 / 清洗 / 切分 | 第 2 章 | demo_01、demo_02 | `components/converters/txt.py` L17、`components/preprocessors/document_cleaner.py` L20、`document_splitter.py` L31 |
| 内存存储与过滤器 DSL | 第 3 章 | demo_03 | `document_stores/in_memory/document_store.py` L127、`document_stores/types/filter_policy.py` L13 |
| 嵌入器与写入管线 | 第 4 章 | demo_04、demo_05 | `components/embedders/mock_text_embedder.py`、`mock_document_embedder.py`、`components/writers/document_writer.py` L13 |
| 组件契约：@component / Sockets | 第 5 章 | demo_21 | `core/component/component.py` L187 |
| 管线图与 connect 校验 | 第 6 章 | demo_16、demo_17 | `core/pipeline/base.py` L418、L607 |
| 调度与 run 输入输出规则 | 第 7 章 | demo_16、demo_13 | `core/pipeline/pipeline.py` L200 |
| 序列化 to_dict / dumps / loads | 第 8 章 | demo_22 | `core/pipeline/base.py` L152、L338 |
| SuperComponent 嵌套复用 | 第 9 章 | demo_20 | `core/super_component/super_component.py` L36 |
| 条件路由 | 第 10 章 | demo_10 | `components/routers/metadata_router.py` L14、`conditional_router.py` L41 |
| BM25 / 混合检索 / 融合 / 重排 | 第 11–13 章 | demo_06、demo_07、demo_08 | `components/retrievers/in_memory/bm25_retriever.py` L13、`components/joiners/document_joiner.py` L58、`components/rankers/lost_in_the_middle.py` L11 |
| 查询改写与上下文预算 | 第 14、15 章 | demo_09、demo_13 | `components/retrievers/`、构建器上下文账本（demo_13） |
| PromptBuilder / 生成器 / AnswerBuilder | 第 16–18 章 | demo_11、demo_12、demo_14 | `components/builders/prompt_builder.py` L16、`chat/mock.py` L45、`answer_builder.py` L19 |
| 工具 / Agent / 多轮会话 | 第 19–21 章 | demo_15、demo_19、demo_18 | `tools/tool.py` L20、`components/agents/agent.py` L297、`dataclasses/chat_message.py` L564 |
| 评测 / 安全 / 生产 / 观测 / 案例 / 复盘 | 第 22–28 章 | demo_24、demo_25、demo_26、demo_27、demo_23、demo_28、demo_29 | `components/evaluators/`、`tracing/tracer.py` L14、`core/pipeline/base.py` L1061 |

#### 3.4 3.6.0 全量源码阅读顺序

建议按依赖递进读，避免一开始就陷进业务组件：

1. **dataclasses**：`dataclasses/document.py`、`chat_message.py`、`answer.py`、`streaming_chunk.py`、`utils/auth.py`——先固定数据形状与序列化口径；
2. **core/component**：`core/component/component.py` 的 `ComponentMeta` / `_Component`、Sockets 类型推断规则；
3. **core/pipeline**：`base.py`（`PipelineBase`：to_dict/loads/add_component/connect/validate_input）与 `pipeline.py`（`Pipeline.run` 调度、`run_async`）；
4. **document_stores**：`in_memory/document_store.py`、`types/policy.py`、`types/filter_policy.py`；
5. **components**：按 converters → preprocessors → embedders → retrievers → joiners → rankers → builders → generators → routers → validators 的顺序读；
6. **tools / agents**：`tools/` 的 `Tool`/`@tool`/`Toolset`，再到 `components/agents/agent.py` 的消息序列与步进循环；
7. **tracing**：`tracing/tracer.py` 的 `Span`/`Tracer` 抽象与 `logging_tracer.py`；
8. **evaluators**：`document_mrr`、`document_recall`、`answer_exact_match`、`faithfulness`，最后回看安全相关的 filter_policy 与 Secret。

#### 3.5 进阶路线与常见误区

**进阶路线（五个方向）**：

| 方向 | 落地动作 | 对应本教程基础 |
|---|---|---|
| 异步管线 | 用 `run_async` 接入异步 Web 服务，配置 `concurrency_limit`、超时与降级；组件按异步上下文评估非阻塞调用 | 第 7 章调度、demo_27 并发与降级 |
| 持久化存储 / 向量库 | 把 `InMemoryDocumentStore` 替换为真实文档库/向量库，落实启动 reindex 或持久化写入；解决 mini 往返后空 store 问题 | 第 3、8 章、demo_22、demo_29 案例 C |
| 评测集与 CI | 沉淀检索/生成评测集，MRR/Recall/AEM/Faithfulness 接入 CI 回归；把 demo_24/25 的断言固化为质量门禁 | 第 22、23 章、demo_24/25/28 |
| 可观测接入 | 实现 `Tracer` 抽象接入 Langfuse/OTel；保留异常 span 与 `__cause__` 追因；覆盖慢组件 timing | 第 26 章、demo_23 |
| Agent 化改造 | 在 Agent 组件上挂 `haystack.tools` 工具集，明确未知工具/工具失败/超步数策略；对照真实返回键与 exit_reason 口径 | 第 19、20 章、demo_15/19 |

**常见误区清单**（均来自 demo_29 复盘与全书实测）：

1. 把默认 `REPLACE` 当安全默认值——ACL 必须显式 `MERGE`（案例 A，P0-数据越权）；
2. 以为 `run(template=...)` 热替换会重算变量名单——旧 `required_variables` 仍校验，抛 `ValueError`（案例 B，P1-模板热更新失效）；
3. 以为序列化往返会保留文档——YAML 只存结构与构造参数，mini 往返后为空 store，需重灌（案例 C，P1-上线后检索为空）；
4. 以为越界引用会报错——`AnswerBuilder` 静默丢弃，必须上线前加 citations 体检（案例 D，P1-回答不可信）；
5. 组件内异常被包成 `PipelineRuntimeError` 后只看外壳——必须追 `__cause__` 拿原始异常；
6. 把模块路径当组成归属；把字符串 `"merge"` 当枚举；把 `2.27` 文档口径套到 3.6.0；
7. 以为反馈环、`add_component(Pipeline)`、`ToolInvoker` 在 3.6.0 可用——三者分别不可用、不可用、不存在。

### 四、动手验证

**demo 文件**：`demos/demo_29_failure_review.py`、`demos/demo_30_compare_harnesses.py`

**运行命令**（在 `haystack_tutorial` 目录下）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check demo_29
.\.venv\Scripts\python.exe demos\run_all.py --check demo_30
```

**快照关键输出**（逐字摘自 `outputs/expected/demo_29_failure_review.txt`）：

```
- 症状：带 ACL 的检索返回了非采购文档: ['doc::d_pred', 'doc::d_bom']
- 根因：filter_policy 默认 REPLACE，运行期 filters 整体覆盖构造期 ACL: replace
- 根因：YAML 只存管线结构与构造参数，不存 InMemoryDocumentStore 里的文档: structure-only
- 根因：_extract_reference_idxs 得到下标 8，取引用文档时按 idx < len(documents) 静默过滤: silent-drop
- 症状：组件内 KeyError 被包成 PipelineRuntimeError: PipelineRuntimeError: Error in component 'boom' (Boom).
- 根因追踪：__cause__ 才是原始异常: KeyError('contract_price_clause')
- 断言：4 个案例全部回归通过: True
```

**改一改练习**：

1. 按 3.4 的阅读顺序，在 `_refs/haystack` 中定位 `Pipeline.run_async` 与 `Pipeline.run`，对照两者输入校验代码是否复用同一函数；记录复用点行号。
2. 从知识地图任选一行，打开对应 demo 与真实源码，补一条本教程尚未记录的字段级断言（默认值或失败文案），并用 `--check` 验证快照可复现。

### 五、自测题与答案

1. 源码阅读顺序的八个阶段是什么？为什么先读 dataclasses 而不是 components？
答：dataclasses → core/component → core/pipeline → document_stores → components → tools/agents → tracing → evaluators；先固定数据形状与序列化口径，再向上读组件与管线，避免在业务组件里反复回猜数据结构。

2. 真实 `run_async` 的签名与并发参数是什么？mini 侧如何处理？
答：`async def run_async(self, data, include_outputs_from=None, concurrency_limit=4)`；mini 侧 `run_async` 直接转同步 `run`，不做并发调度。

3. demo_29 四例复盘的 severity 与根因分别是什么？
答：A P0-数据越权（filter_policy 默认 REPLACE）；B P1-模板热更新失效（`run(template=)` 不重算 variables）；C P1-上线后检索为空（序列化不含文档）；D P1-回答不可信/排障误判（越界引用静默过滤 + 异常包壳）；四例回归断言均为 True。

4. 生产化落地「持久化存储」时要解决本教程的哪个已知问题？
答：解决 mini 序列化往返后 `InMemoryDocumentStore` 为空的问题：改用持久化文档库/向量库，或启动时统一 reindex，避免依赖 shared index 这类内存语义。

5. 三个在 3.6.0 不可用/不存在的能力是什么？
答：反馈环不可用（connect 可过、run 失败）；`add_component(Pipeline)` 不可用（嵌套只能用 SuperComponent）；`ToolInvoker` 不存在（工具在 `haystack.tools`）。

# 附录

> 本附录汇总全书可查的索引性材料：32 个 demo 与快照对照、mini_haystack 22 个模块 API、mini 与真实 3.6.0 差异清单、10 个测试模块 200 条用例清单、真实源码行号索引。所有数字与行号以 `docs/` 下五个文档、`outputs/expected/` 快照与 `_refs/haystack` v3.6.0 源码为准。

## 附录 A 32 个 demo 索引与快照对照

运行口径：`.\.venv\Scripts\python.exe demos\run_all.py --check`（逐字比对 `outputs/expected/<stem>.txt`）；`--update` 刷新快照；`--only demo_07` 单个运行。语料为 `demos/_support.py` 的 `COST_CORPUS` 6 篇（`d_harness` 线束、`d_alum` 材料、`d_bom` BOM、`d_quote` 报价、`d_pred` 预测、`d_logi` 物流），`id="doc::<key>"`。

| 序号 | 脚本 | 对应章 | 一句话内容 | 快照文件名 |
|---:|---|---|---|---|
| 1 | `prelude_01_first_rag.py` | 0.1 / 0.2 | 最小 RAG：Document → BM25 → PromptBuilder → MockChatGenerator → AnswerBuilder，跑通一条「铜价 线束」问答 | `prelude_01_first_rag.txt` |
| 2 | `prelude_02_three_stores.py` | 0.3 | 三种存储视角：Document 列表 / InMemoryDocumentStore.storage / 检索器持有的 store；数据流与所有权 | `prelude_02_three_stores.txt` |
| 3 | `demo_01_converters_document.py` | 1、2 | Document id 哈希口径、`to_dict(flatten)` 形状；`TextFileToDocument` 读 utf-8-sig，meta["file_path"] 只记文件名 | `demo_01_converters_document.txt` |
| 4 | `demo_02_clean_split.py` | 2 | `DocumentCleaner` 折叠空白；`DocumentSplitter` word（overlap）/passage/function；子文档 meta 含 `source_id/split_id/split_idx_start`，id 为内容哈希 | `demo_02_clean_split.txt` |
| 5 | `demo_03_document_store.py` | 3 | write/filter/count/delete；`DuplicatePolicy` 四种；过滤器 `== in >= and/or/not`；非法算子 `FilterError` | `demo_03_document_store.txt` |
| 6 | `demo_04_embedder_write.py` | 4 | `MockTextEmbedder`/`MockDocumentEmbedder` 16 维确定性；写入带 embedding 的 6 篇；`DocumentWriter` 返回 `documents_written` | `demo_04_embedder_write.txt` |
| 7 | `demo_05_index_update.py` | 4 | 更新文档：OVERWRITE/SKIP/FAIL/NONE；delete 后检索消失；重复写不发散 | `demo_05_index_update.txt` |
| 8 | `demo_06_retriever_interface.py` | 11 | BM25 检索接口、`top_k`、`scale_score`、filters；`filter_policy` 默认 REPLACE 的运行期覆盖；空 store 返回空 | `demo_06_retriever_interface.txt` |
| 9 | `demo_07_hybrid_retrieval.py` | 12 | BM25 + Dense（mock 嵌入）→ `DocumentJoiner` CONCATENATE/MERGE/RRF；RRF 结果与分数 | `demo_07_hybrid_retrieval.txt` |
| 10 | `demo_08_ranker_threshold.py` | 13 | `LostInTheMiddleRanker` 最高分置首尾、最低分居中；`top_k`、`word_count_threshold` | `demo_08_ranker_threshold.txt` |
| 11 | `demo_09_query_rewrite.py` | 14 | 规则式查询改写/扩展（同义词：铜价→铜价 线束 报价），多查询召回与去重，改写前后 top 对比 | `demo_09_query_rewrite.txt` |
| 12 | `demo_10_routing_branch.py` | 10 | `MetadataRouter` 按 meta 分桶 + unmatched；`ConditionalRouter` Jinja 条件路由；无命中 `NoRouteSelectedException`（管线包成 `PipelineRuntimeError`） | `demo_10_routing_branch.txt` |
| 13 | `demo_11_prompt_builder.py` | 16 | `PromptBuilder` Jinja 渲染文档列表；`required_variables="*"/名单/None`；缺变量 ValueError；模板变量即端口 | `demo_11_prompt_builder.txt` |
| 14 | `demo_12_generator_chat.py` | 17 | `MockChatGenerator` responses/response_fn、streaming_callback 分块、tool_calls 回复与 meta | `demo_12_generator_chat.txt` |
| 15 | `demo_13_context_budget.py` | 7、15 | 字符预算 + 词数预算的选文账本；截断后拼 Prompt；越界检测 | `demo_13_context_budget.txt` |
| 16 | `demo_14_citations_answer.py` | 18 | `AnswerBuilder` 引用提取 `[1]`、`[2-3]` 展开、`return_only_referenced_documents`；越界 `[9]` 被静默忽略 | `demo_14_citations_answer.txt` |
| 17 | `demo_15_structured_tools.py` | 19、23 | `@tool` 生成 JSON Schema；`Tool.invoke`；`from haystack.components.tools import ToolInvoker` → `ModuleNotFoundError`（3.6.0 口径）；JsonSchemaValidator 校验工具参数 | `demo_15_structured_tools.txt` |
| 18 | `demo_16_pipeline_graph.py` | 6、7 | 多组件图构建、connect 类型不兼容 `PipelineConnectError`、叶子输出、`include_outputs_from`、未声明输出 warning、to_dict 往返 | `demo_16_pipeline_graph.txt` |
| 19 | `demo_17_loop_condition.py` | 6 | 反馈环：connect 成功、run 报错（`PipelineRuntimeError`/`ValueError`）；用 SuperComponent 或 Agent 内部的循环替代 | `demo_17_loop_condition.txt` |
| 20 | `demo_18_multi_turn_chat.py` | 1、21 | 多轮 ChatMessage 历史；to_dict 形状 `['content','meta','name','role']`；from_dict 往返 True | `demo_18_multi_turn_chat.txt` |
| 21 | `demo_19_agent_tools.py` | 20 | Agent 消息序列 `['system','user','assistant','tool','assistant']`；未知工具、工具抛错、`raise_on_tool_invocation_failure`、`AgentMaxStepsError`；真实侧多键与 `exit_reason='max_agent_steps'` 口径差 | `demo_19_agent_tools.txt` |
| 22 | `demo_20_nested_multi_index.py` | 9 | SuperComponent 默认/显式映射与错误路径；MetadataRouter 多桶 + unmatched；ConditionalRouter 长/短查询走不同库；真实 `add_component(Pipeline)` 报 AttributeError | `demo_20_nested_multi_index.txt` |
| 23 | `demo_21_custom_component.py` | 5 | `@component` 输入/输出端口来源；动态 `Sockets`；未声明输出 warning 但保留叶子；缺 run `ComponentError`；序列化 type `__main__.CostFormatter`；真实 loads 需 `allowed_modules=['__main__']` | `demo_21_custom_component.txt` |
| 24 | `demo_22_pipeline_yaml.py` | 8 | 2 组件管线 YAML 顶层键；mini 往返相等、loads 后 store 0 篇；真实 shared index 6 篇仍在；改 `top_k: 3→1` 结果 `[d_harness]`；坏 YAML/未知 type/断端口/缺参数四类错误 | `demo_22_pipeline_yaml.txt` |
| 25 | `demo_23_observability_debug.py` | 26 | LoggingTracer：2 组件 3 span（组件先、pipeline 后）；TimingTracer 慢组件；异常时 span 仍记录且 `__cause__` 可追；真实 `enable_tracing(RecTracer)/disable_tracing` | `demo_23_observability_debug.txt` |
| 26 | `demo_24_retrieval_eval.py` | 22、30 | 5 条 QA：MRR=1.0（content/id）、Recall SINGLE=1.0 / MULTI=0.9（`[1,1,1,1,0.5]`）；top_k 截断；eval 可作管线节点；AEM 逐字；错误文案 | `demo_24_retrieval_eval.txt` |
| 27 | `demo_25_generation_e2e_eval.py` | 23、30 | 端到端生成 → AEM=0.75；KeywordCoverage 自定义评测；Recall(MULTI_HIT)=1.0；FaithfulnessEvaluator 4 题 individual `[1.0,0.5,1.0,0.0]` score 0.625；空语句 0 分；错误路径与 `raise_on_failure=False` | `demo_25_generation_e2e_eval.txt` |
| 28 | `demo_26_permission_security.py` | 24 | 注入文档 `doc::d_evil`；ACL 仅构造期 → REPLACE 运行期越权返回 d_pred/d_bom；MERGE 只留采购；字符串 "merge" 退化；InstructionGuard 拦截；Secret 脱敏与不可序列化 | `demo_26_permission_security.txt` |
| 29 | `demo_27_production_deploy.py` | 25 | 配置 dict + env 覆盖（MINI_TOP_K=1）；LifecycleProbe warm_up/close 各 1；8 线程×20 次并发结果一致；FlakyGenerator 降级 fallback；health() | `demo_27_production_deploy.txt` |
| 30 | `demo_28_capstone_contract_qa.py` | 27 | 合同条款 4 篇切 6 子文档（id 哈希）；BM25+Dense→RRF top3；ChatPromptBuilder→MockChatGenerator→AnswerBuilder 带引用；Recall(MULTI_HIT)=1.0（content 比较，名次 `[3,1,2]`）；AEM=`[1,1,1]`=1.0；ref_docs=RRF top1 | `demo_28_capstone_contract_qa.txt` |
| 31 | `demo_29_failure_review.py` | 28、31 | 故障复盘四例：A filter_policy 越权（P0）；B 模板热替换仍按旧名单校验；C loads 后 store 空；D 引用越界被静默丢弃 + 异常外壳 `__cause__`；真实侧案例 B 文案一致 | `demo_29_failure_review.txt` |
| 32 | `demo_30_compare_harnesses.py` | 29、31 | 12 行概念映射（LlamaIndex/LangGraph→Haystack）+ 7 维选型矩阵 + 4 条建议；现场对照 mini 与真实 to_dict 顶层键、输出键一致（仅 type 前缀不同） | `demo_30_compare_harnesses.txt` |

快照与临时目录：快照由 `demos/run_all.py --update` 生成，`--check` 逐字比对（normalize 把绝对路径替换为 `<ROOT>/<WORK>`）；本轮实测汇总 32 通过 / 0 失败 / 共 32 个案例。调试脚本在 `_work/`（不入 zip）。

## 附录 B mini_haystack 模块 API 速查

导入方式：`from mini_haystack import ...`（`mini_haystack/__init__.py` 导出全部符号）。所有组件均实现 Haystack 组件协议：`__haystack_input__` / `__haystack_output__`（`Sockets`）、`run(**kwargs) -> dict`、可选 `to_dict()/from_dict()`、`warm_up()/close()`。

| # | 模块 | 关键类 / 函数签名与说明 |
|---:|---|---|
| 1 | `errors.py` | `MiniHaystackError`（根异常）；`PipelineError` / `PipelineRuntimeError` / `PipelineConnectError` / `PipelineMaxComponentRuns`；`ComponentError`；`DeserializationError` / `SerializationError`；`FilterError` / `DocumentStoreError` / `DuplicateDocumentError`；`AgentMaxStepsError` / `ToolInvocationError`；`NoRouteSelectedException` / `RouteConditionException`。组件内异常被包成 `PipelineRuntimeError`，根因在 `__cause__` |
| 2 | `datatypes.py` | `Document(content=None, *, id="", blob=None, meta=None, score=None, embedding=None, ...)`：id 缺省为内容+meta+embedding 的 sha256（64 hex）；`to_dict(flatten=True/False)`、`from_dict`、`replace_document(doc, **changes)`。`ChatMessage`：`from_user/from_system/from_assistant(text=None, meta=None, name=None, tool_calls=None)/from_tool(tool_result, origin, error=False, meta=None)`；`to_dict()` → `{"role","meta","name","content":[...]}`。另有 `TextContent`、`ToolCall(tool_name, arguments, id=None, extra=None)`、`ToolCallResult(result, origin, error=False)`、`GeneratedAnswer(data, query, documents=[], meta={})`、`StreamingChunk(content, meta={}, index=0, start=False, tool_calls=[], finish_reason=None)`、`Secret` |
| 3 | `component.py` | `@component`、`@component.output_types(a=T, ...)`；`component_to_dict` / `component_from_dict`；`default_to_dict` / `default_from_dict`；`InputSocket(name, type, default_value=EMPTY, is_variadic=False, is_greedy=False)`、`OutputSocket(name, type)`、`Sockets(component, sockets_dict, io_type)`；`types_are_compatible(sender_type, receiver_type)`、`EMPTY`、`Variadic`、`GreedyVariadic`。输入端口来自 `run` 签名注解；输出端口只来自 `@component.output_types` |
| 4 | `serialization.py` | `default_to_dict(component, component_name)`、`default_from_dict(component, data, component_name)`；组件序列化默认实现与 init_parameters 提取 |
| 5 | `yaml_lite.py` | `dump_yaml(data) -> str`、`load_yaml(text) -> dict`；YAML 子集解析（真实侧用 PyYAML `marshaller.py`），坏缩进/坏语法抛 `DeserializationError` |
| 6 | `pipeline.py` | `Pipeline(metadata=None, max_runs_per_component=100, connection_type_validation=True)`；`add_component(name, comp)`、`connect("a.out", "b.in")`、`run(data, include_outputs_from=None)`、`outputs()`、`inputs()`、`get_component(name)`、`warm_up()`、`close()`、`set_tracer(tracer_or_None)`、`to_dict()/from_dict()/dumps()/loads(text, *, allowed_modules=None, unsafe=False)`。默认只返回叶子组件输出；类型不兼容 → `PipelineConnectError`；反馈环 connect 可过、run 失败 |
| 7 | `super_component.py` | `SuperComponent(pipeline, input_mapping=None, output_mapping=None)`：默认输入映射=未连线输入按名分组（BM25 管线为 `{"query":["r.query"],"filters":["r.filters"],"top_k":["r.top_k"],"scale_score":["r.scale_score"]}`）；默认输出映射 `{"r.documents":"documents"}`；冲突/端口不存在/`pipeline=None` → `ValueError`；属性 `pipeline` 指向内层子管线 |
| 8 | `document_store.py` | `InMemoryDocumentStore(bm25_tokenization_regex=..., bm25_algorithm="BM25L", embedding_similarity_function="dot_product", return_embedding=True, ...)`：`write_documents(docs, policy=DuplicatePolicy.NONE)`、`filter_documents(filters=None)`、`count_documents()`、`delete_documents(ids)`、`save_to_disk(file_path)`、`load_from_disk(file_path)`、`to_dict()`（不写 documents）。`DuplicatePolicy {NONE=0, SKIP=1, OVERWRITE=2, FAIL=3}`；`FilterPolicy {REPLACE, MERGE}`；`apply_filter_policy(policy, init_filters, runtime_filters)`、`document_matches_filter(filters, doc)`、`expit(x)`；非法算子抛 `FilterError` |
| 9 | `converters.py` | `TextFileToDocument()`：`run(sources=[path])` → `{"documents":[...]}`，meta 含 `file_path`（仅文件名） |
| 10 | `preprocessors.py` | `DocumentCleaner(remove_extra_whitespaces=True, remove_empty_lines=True, strip_whitespaces=True, ...)`（空文档保留为空串）；`DocumentSplitter(split_by="word", split_length=200, split_overlap=0, split_threshold=0, splitting_function=None, respect_sentence_boundary=False, skip_empty_documents=True)`，`split_by ∈ {word, sentence, passage, function}`；子文档 id 为内容哈希，meta 含 `source_id`、`split_id`、`split_idx_start`、`page_number`、overlap 的 `_split_overlap` |
| 11 | `embedders.py` | `MockTextEmbedder(embedding=None, embedding_fn=None, dimension=768, model="mock-model", meta=None, prefix="", suffix="")` → `{"embedding","meta"}`；`MockDocumentEmbedder(..., meta_fields_to_embed=None, embedding_separator="\n")` → `{"documents","meta"}`（写入 copy 的 embedding） |
| 12 | `retrievers.py` | `InMemoryBM25Retriever(document_store, top_k=10, filters=None, filter_policy=FilterPolicy.REPLACE, scale_score=True)`；`InMemoryEmbeddingRetriever(document_store, top_k=10, filters=None, filter_policy=FilterPolicy.REPLACE, scale_score=False)`；`run` 返回 `{"documents":[...]}` |
| 13 | `joiners.py` | `DocumentJoiner(join_mode=JoinMode.CONCATENATE, weights=None, top_k=None)`；`JoinMode` 枚举 `CONCATENATE/MERGE/RECIPROCAL_RANK_FUSION/DISTRIBUTION_BASED_RANK_FUSION`；weights 默认均分并归一化；RRF k=61，`score = sum(w_i * n/(61+rank_i)) / (n/61)`；`documents` 为 `Variadic[list[Document]]` |
| 14 | `rankers.py` | `LostInTheMiddleRanker(word_count_threshold=None, top_k=None)`：最高分置首尾、最低分置中间；`word_count_threshold` 控总词数 |
| 15 | `builders.py` | `PromptBuilder(template, required_variables="*", variables=None)` → `{"prompt"}`；输入端口=模板变量 + `template` + `template_variables`；`required_variables` 支持 `"*"`、名单、`None`。`ChatPromptBuilder(template: list[ChatMessage], required_variables="*", variables=None)` → `{"prompt": list[ChatMessage]}`。`AnswerBuilder(pattern=None, reference_pattern=None, last_message_only=False, return_only_referenced_documents=True, expand_reference_ranges=False)`：`run(query, replies, meta=None, documents=None, pattern=None, reference_pattern=None, expand_reference_ranges=None)` → `{"answers":[GeneratedAnswer]}`；越界编号静默丢弃 |
| 16 | `generators.py` | `MockChatGenerator(responses=None, *, response_fn=None, model="mock-model", meta=None, streaming_callback=None, delay=0.0)` → `{"replies":[ChatMessage]}`；`response_fn(messages, tools=None)`；回复 meta 含 `model/index/finish_reason/usage` |
| 17 | `routers.py` | `MetadataRouter(rules: dict[str, dict], output_type=list[Document], strict_datetime_comparison=False)` → `{桶名: list[Document], "unmatched": list[Document]}`。`ConditionalRouter(routes, custom_filters=None, unsafe=False, validate_output_type=False, optional_variables=None)`：routes 每项 `{"condition","output","output_name","output_type"}`；无命中抛 `NoRouteSelectedException` |
| 18 | `evaluators.py` | `DocumentMRREvaluator(document_comparison_field="content", *, top_k=None)`；`DocumentRecallEvaluator(mode=RecallMode.SINGLE_HIT, document_comparison_field="content", *, top_k=None)`（也接受字符串 `"single_hit"/"multi_hit"`）；`AnswerExactMatchEvaluator()`；`FaithfulnessEvaluator(examples=None, progress_bar=True, raise_on_failure=True, chat_generator=None, *, max_workers=1)` |
| 19 | `validators.py` | `JsonSchemaValidator(json_schema=None, error_template=None)`：一次只校验最后一条消息；输出 `validated` 或 `validation_error`（一条 assistant 纠错消息） |
| 20 | `tools.py` | `Tool(name, description, parameters={}, function=None)`、`@tool`、`Toolset(tools)`（按索引访问，重名抛 `ComponentError`）、`create_tool_from_function(fn, name=None, description=None)` |
| 21 | `agents.py` | `Agent(chat_generator, tools=None, system_prompt=None, exit_conditions=None, max_agent_steps=100, raise_on_tool_invocation_failure=False)`：`run(messages)` → `{"messages": [...], "last_message": ChatMessage}` |
| 22 | `tracing.py` | `LoggingTracer()`：`span(op, tags)` 上下文管理器、`logs`、`content()`；`Tracer` 基类（`span`、`current_span` 属性、`_on_span_end` 扩展点）；`Span`（`operation_name`、`tags`、`set_tag`、`duration_ms`） |

## 附录 C mini 与真实 3.6.0 差异清单

差分测试 `tests/test_10_real_parity.py` 与 `_work/parity_check.py`（70 项：69 SAME / 1 DIFF）覆盖的对照项之外，以下是已知且有意保留的差异。凡标「真实」的均已在本机 `haystack-ai==3.6.0` 实测。

| # | 主题 | 真实 haystack 3.6.0 | mini_haystack | 教学处理 |
|---:|---|---|---|---|
| 1 | 组件序列化 type | `haystack.components.retrievers.in_memory.bm25_retriever.InMemoryBM25Retriever` | `mini_haystack.retrievers.InMemoryBM25Retriever` | parity 的唯一 DIFF；demo_22 说明 |
| 2 | `Pipeline.loads` 白名单 | 对 `__main__` 模块组件默认抛 `DeserializationError`，需 `allowed_modules=['__main__']` 或 `unsafe=True`；未知 type 也抛 `DeserializationError: Refusing to deserialize ...` | `loads/load` 签名对齐但不做白名单校验；未知 type 抛 `PipelineError`/`DeserializationError` | demo_21、demo_22 展示真实侧行为 |
| 3 | `Pipeline.loads` 后 InMemoryDocumentStore | 默认 `shared=True`，序列化写入索引 UUID，`loads` 后新旧 store 共用同一内存索引（6 篇还在） | `to_dict` 不写 documents，`loads` 后是空 store，需重新灌数据 | demo_22、test_04、demo_29 案例 C |
| 4 | `Pipeline.add_component(Pipeline)` | `AttributeError: 'Pipeline' object has no attribute '__haystack_input__'` | `ValueError: ... doesn't seem to be a component` | 两者都失败；嵌套唯一机制是 `SuperComponent`（demo_20） |
| 5 | 反馈环 | connect 成功，run 报错 | 同 | demo_17 按此重写 |
| 6 | `Agent` 返回键 | `messages, last_message, exit_reason, step_count, token_usage, tool_call_counts` | 只有 `messages, last_message` | demo_19、test_08 |
| 7 | Agent 超 `max_agent_steps` | 不抛，返回 `exit_reason='max_agent_steps'` | 抛 `AgentMaxStepsError` | demo_19、test_08 |
| 8 | Agent 工具结果形态 | `tool_call_result.result` 为 JSON 字符串 | 为 Python 原生对象（dict/float） | demo_19 |
| 9 | `to_dict → from_dict` 连边顺序 | 往返后 connections 顺序可能变化 | 往返后 `to_dict()` 相等 | demo_16 说明 |
| 10 | `types_are_compatible` | 真实无此公共函数（内部 `_types_are_compatible`） | mini 导出保守实现：sender 为 Union 时要求每项兼容 | test_02 |
| 11 | Trace span 标签 | `haystack.pipeline.run` span 带 `haystack.pipeline.execution_mode / input_data / max_runs_per_component / metadata`；组件 span 带 `fully_qualified_type / input_spec / input_types / output_spec / visits` | pipeline span 只有 `haystack.component.name` 与 `haystack.pipeline.max_runs_per_component` | demo_23、test_09 |
| 12 | `enable_tracing` 入口 | 模块级 `haystack.tracing.enable_tracing(tracer)` / `disable_tracing()` | `Pipeline.set_tracer(tracer_or_None)` | demo_23 两侧分别演示 |
| 13 | `DocumentSplitter` 函数切分 | `splitting_function` 收到 `doc.content`（str），不是 Document | 同（一致） | demo_02 |
| 14 | `PromptBuilder` 热替换 | `run(template=...)` 不重算 variables 名单，仍按旧 `required_variables` 校验报 `Missing required input variables in PromptBuilder: x` | 同（一致） | demo_29 案例 B |
| 15 | `AnswerBuilder` 越界引用 | `_extract_reference_idxs` 得 idx 后按 `idx < len(documents)` 静默过滤，不报错 | 同（一致） | demo_29 案例 D |
| 16 | `InMemoryDocumentStore.save_to_disk` | 写入单个文件路径（非目录） | 同（JSON 文件） | test_05 |
| 17 | `FilterPolicy` 传字符串 | 真实是普通 `Enum`，传 `"merge"` 静默退化为 REPLACE | 同（一致） | demo_26 |
| 18 | `InstructionGuard` | 真实无此类 | mini 教学件（demo_26） | 标注为教学件 |
| 19 | `b.tool_call_result.result` 在 `ChatMessage.from_tool` 的 `origin` | 真实 `origin` 可为 `ToolCall` 或字符串 | 同（一致） | test_01 |

**未实现的真实特性（mini 不做）**：

- Async 调度（`run_async` 直接转同步）、breakpoint / pipeline snapshot、`show()` / `draw()` 可视化、OpenTelemetry exporter、proxy tag、非 YAML 的 Marshaller；
- 真实 LLM / 嵌入 / 文档库集成（无 API Key，课程完全离线）。

## 附录 D 测试清单（10 模块 200 条）

记录时间：2026-12-25。环境：Windows，`haystack_tutorial\.venv`（Python 3.13.16，haystack-ai 3.6.0，python-docx）。命令：`.\.venv\Scripts\python.exe -m unittest discover -s tests -t .`，Ran 200 tests，OK（含 14 条真实 haystack 差分用例）。

| 模块 | 用例数 | 覆盖要素 |
|---|---:|---|
| `test_01_datatypes_serialization.py` | 30 | Document id/to_dict/from_dict/replace_document；ChatMessage 四角色与 to_dict 同形（缺 role KeyError、未知 role ValueError）；Secret 脱敏/不可序列化/env 往返；StreamingChunk、GeneratedAnswer；yaml_lite 往返与坏缩进；default_to_dict |
| `test_02_component_contract.py` | 15 | @component 输入端口来自 run 签名、输出只来自 output_types；缺 run / 非组件报错；动态 Sockets；类型兼容矩阵 |
| `test_03_pipeline_execution.py` | 21 | add/connect 校验、类型不兼容、缺必填输入、未知 socket、组件异常包装与 `__cause__`、include_outputs_from、未声明输出 warning、反馈环、max_runs=0 校验、warm_up/close 传播、tracer span、to_dict/dumps/loads 与三类反序列化错误 |
| `test_04_super_component.py` | 10 | 默认/显式映射、端口与名冲突、父管线嵌套运行、`add_component(Pipeline)` 拒绝、序列化往返后空 store 重灌 |
| `test_05_stores_preprocessors.py` | 19 | TextFileToDocument、Cleaner、Splitter 三种模式、store 写删改、DuplicatePolicy 四种、过滤器 DSL、FilterPolicy、expit、save/load、DocumentWriter |
| `test_06_retrieval_stack.py` | 22 | Mock 嵌入器确定性、BM25 排序/scale/filters/MERGE 保护、BM25L/Okapi、EmbeddingRetriever 两种相似度、Joiner 三模式（含 RRF k=61 精确算分）、LostInTheMiddle |
| `test_07_builders_generators_routers.py` | 28 | PromptBuilder/ChatPromptBuilder、模板热替换陷阱、MockChatGenerator、AnswerBuilder 引用与 expand、MetadataRouter、ConditionalRouter 与 NoRouteSelectedException |
| `test_08_tools_agent.py` | 17 | @tool schema、invoke 错误路径、Toolset、Agent 工具循环、未知工具、工具失败两策略、max_agent_steps、构造校验 |
| `test_09_evaluators_validators_tracing.py` | 24 | MRR/Recall/AEM/Faithfulness 全路径（含错误文案与 nan 剔除）、JsonSchemaValidator、LoggingTracer span 顺序/关闭/手工 span |
| `test_10_real_parity.py` | 14 | mini 与真实 3.6.0 同输入逐项一致（见附录 C）；Agent 额外键与已知差异断言 |
| **合计** | **200** | 含 14 条真实 haystack 差分用例；parity_check 70 项：69 SAME / 1 DIFF |

本轮测试驱动修复的 mini 缺陷：① `pipeline.py` 缺必填输入时阻塞诊断表达式把字符串键当 socket 用（`s.default_value`）抛 `AttributeError`，已改为 `sock.default_value`；② `component.py` 的 `Sockets` 文档声称支持 `sockets["name"]` 但缺 `__getitem__`，已补齐。修复后 `parity_check` 仍 69 SAME / 1 DIFF，`run_all.py --check` 32/32，unittest 200/200。

## 附录 E 真实源码行号索引

基线：deepset-ai/haystack `v3.6.0`，commit `33e663dc342e65677b3c65bd385bdc94e2841733`；只读解压 `D:\日常办公\harness-tutorial\_refs\haystack`（不进 zip）。行号以 `haystack/` 包内相对路径为准。

| mini 模块 | 真实文件（`haystack/` 下） | 关键符号与行号 |
|---|---|---|
| `errors.py` | `core/errors.py` | `class PipelineError` L10、`PipelineRuntimeError` L14、`PipelineConnectError` L70、`PipelineMaxComponentRuns` L82、`ComponentError` L90、`DeserializationError` L98 |
| `datatypes.py` | `dataclasses/document.py`；`dataclasses/chat_message.py`；`dataclasses/answer.py`；`dataclasses/streaming_chunk.py`；`utils/auth.py` | `Document` L33、`_create_id` L132、`to_dict` L149、`from_dict` L200；`ChatMessage` L306、`from_assistant` L506、`from_tool` L542、`to_dict` L564、`from_dict` L596；`GeneratedAnswer` L107；`StreamingChunk` L110；`Secret` L38、`from_token` L52、`from_env_var` L62、`to_dict` L79、`from_dict` L95 |
| `component.py` | `core/component/component.py` | `ComponentMeta` L187、`_Component` L397 |
| `serialization.py` | `core/serialization.py` | `default_to_dict` L179、`default_from_dict` L257 |
| `yaml_lite.py` | 真实用 PyYAML（`marshaller.py`） | — |
| `pipeline.py` | `core/pipeline/base.py` + `core/pipeline/pipeline.py` | `PipelineBase` L86、`to_dict` L152、`dumps` L314、`loads` L338、`add_component` L418、`connect` L607、`outputs` L898、`warm_up` L1061、`close` L1091、`validate_input` L1147、`_prepare_component_input_data` L1241；`Pipeline` L118、`run` L200、`run_async` L1095 |
| `super_component.py` | `core/super_component/super_component.py` | `_SuperComponent.__init__` L36、`run` L123、`SuperComponent` L412 |
| `document_store.py` | `document_stores/in_memory/document_store.py`；`document_stores/types/filter_policy.py`；`document_stores/types/policy.py` | `InMemoryDocumentStore` L127、`save_to_disk` L491、`load_from_disk` L503、`filter_documents` L538、`write_documents` L564、`bm25_retrieval` L843、`embedding_retrieval` L916；`FilterPolicy` L13、`apply_filter_policy` L322；`DuplicatePolicy` L8 |
| `converters.py` | `components/converters/txt.py` | `TextFileToDocument` L17 |
| `preprocessors.py` | `components/preprocessors/document_cleaner.py`；`document_splitter.py` | `DocumentCleaner` L20；`DocumentSplitter` L31、`run` L196 |
| `embedders.py` | `components/embedders/mock_document_embedder.py`；`mock_text_embedder.py` | — |
| `retrievers.py` | `components/retrievers/in_memory/bm25_retriever.py`；`embedding_retriever.py`；`components/writers/document_writer.py` | `InMemoryBM25Retriever` L13、`run` L121；`InMemoryEmbeddingRetriever` L13；`DocumentWriter` L13 |
| `joiners.py` | `components/joiners/document_joiner.py` | `JoinMode` L30、`DocumentJoiner` L58 |
| `rankers.py` | `components/rankers/lost_in_the_middle.py` | `LostInTheMiddleRanker` L11 |
| `builders.py` | `components/builders/prompt_builder.py`；`chat_prompt_builder.py`；`answer_builder.py` | `PromptBuilder` L16、`run` L215、`_validate_variables` L251；`ChatPromptBuilder` L32；`AnswerBuilder` L19、`_extract_reference_idxs` L292 |
| `generators.py` | `components/generators/chat/mock.py` | `MockChatGenerator` L45、`run` L377 |
| `routers.py` | `components/routers/metadata_router.py`；`conditional_router.py` | `MetadataRouter` L14、`__init__` L59、`run` L121；`ConditionalRouter` L41、`run` L403 |
| `evaluators.py` | `components/evaluators/{document_mrr,document_recall,answer_exact_match,faithfulness}.py` | MRR L13；`RecallMode` L15、`DocumentRecallEvaluator` L42；`AnswerExactMatchEvaluator` L11；`FaithfulnessEvaluator` L54 |
| `validators.py` | `components/validators/json_schema.py` | `JsonSchemaValidator` L29 |
| `tools.py` | `tools/tool.py`；`tools/from_function.py` | `Tool` L20、`invoke` L267；`create_tool_from_function` L18、`tool` L216 |
| `agents.py` | `components/agents/agent.py` | `Agent` L297、`run` L920 |
| `tracing.py` | `tracing/tracer.py`；`tracing/logging_tracer.py` | `Span` L14、`Tracer` L77；`LoggingTracer` L35 |

**口径冲突记录**：官方文档站同时存在 2.27 与 3.x 两套文档，二者在 `Pipeline.connect` 语义、`Document` 字段、工具/Agent 位置等处互相冲突；本教程一律以 v3.6.0 tag 源码为准。`haystack/components/tools/` 在 3.6.0 中为空目录，不存在 `ToolInvoker`；`Pipeline.add_component()` 在 3.6.0 中不接受 Pipeline，嵌套唯一官方机制为 `SuperComponent`。未覆盖（可选依赖未装）：`trafilatura`、`markdown_it`、`pypdf`、`pandas`、`nltk`、`tiktoken` 相关组件与真实 LLM/嵌入供应商。
