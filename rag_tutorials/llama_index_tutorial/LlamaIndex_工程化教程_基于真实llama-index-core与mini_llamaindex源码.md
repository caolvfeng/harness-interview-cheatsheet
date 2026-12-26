# 前言

## 这本教材写给谁、解决什么问题

这是一本面向 **Agent 工程师求职与工程落地** 的 LlamaIndex 机制级教程，不是 API 手册。读完之后你应当能回答三类问题：LlamaIndex 的每一层留了哪些参数、默认值为什么这么定；失败了错在哪一层；如果让你从零实现一个 RAG 内核，你要写哪 21 个模块、每个模块的字段级契约是什么。

LlamaIndex 在 0.14.x 这一代已经不是「一个向量索引」，而是一条完整的 RAG 流水线加一套代理工作流引擎：文档进来要经过读取、切分、去重、向量化、三库落盘（docstore / index_store / vector_store），查询出去要经过检索、路由、查询变换、后处理重排、提示词装箱、回答合成，再往上是对话记忆、ChatEngine、工具、ReAct 与 Function Calling 代理、Workflow 事件引擎、可观测埋点与评测。`llama-index-core 0.14.27` 一共 480 个 `.py` 文件，真正的难点不在「怎么调」，而在**每层留了什么参数、默认值背后是什么代价、失败时错在哪一层**。

本教程按 **RAG 十二组成** 组织，而不是按真实仓库的 module 名（`indices/`、`retrievers/`、`query_engine/`…）组织。原因很实际：面试里被追问「你讲一下 RAG 的完整链路」时，能讲清组成与组成之间的契约，比能背出目录名有用得多；而真实仓库的目录名会把你带进「先学 40 个包」的低效路径。

| 编号 | 组成 | 主要真实源码 | mini 模块 | 章 |
|---|---|---|---|---|
| 1 | 数据基元 Schema | `schema.py` | `schema` / `prompts` | 2–3 |
| 2 | 摄取与切分 Ingestion | `readers/`、`node_parser/`、`ingestion/` | `readers` / `splitters` / `ingestion` | 4–5 |
| 3 | 向量化 Embedding | `embeddings/`、`settings.py` | `embeddings` / `settings` | 6–7 |
| 4 | 索引编制 Indexing | `indices/` | `indices` | 8–9 |
| 5 | 存储与持久化 Storage | `storage/`、`vector_stores/` | `stores` | 10–11 |
| 6 | 检索 Retrieval | `base/base_retriever.py`、`indices/vector_store/` | `retrievers` | 12 |
| 7 | 查询变换 Query Transformation | `indices/query/query_transform/`、`query_engine/sub_question_query_engine.py` | `query` | 13–14 |
| 8 | 后处理与重排 Postprocessing | `postprocessor/` | `postprocessors` | 15–16 |
| 9 | 回答合成 Synthesis | `response_synthesizers/`、`prompts/` | `synthesize` | 18–20 |
| 10 | 对话与记忆 Chat & Memory | `memory/`、`chat_engine/` | `memory` / `chat_engine` | 21–22 |
| 11 | 工具与代理 Tools & Agents | `tools/`、`agent/` | `tools` / `agents` | 23–25、27 |
| 12 | 工作流、可观测与评测 | `workflow/`（实为再导出）、`instrumentation/`、`evaluation/` | `workflow` / `observability` / `evaluation` | 26、28 |

第 1 章是全景，第 17 章（QueryFusionRetriever）与第 29–31 章属于跨组成内容（多路融合、综合案例、对照与面试），不单独占编号。

## 两条轨道：真实侧读契约，mini 侧读机制

真实 `llama-index-core` 的抽象很深：一个 `VectorStoreIndex.from_documents` 会穿过 `run_transformations`、`StorageContext`、`Docstore`、`VectorStore`、`IndexStore`、`BaseEmbedding`、`BaseNode` 八层，每层都是抽象基类 + 回调 + 异步轨道 + Pydantic 模型。直接读它容易被框架样板淹没；只看简化版又容易学不到真实契约的默认值和失败路径。

所以本教程每条结论都跑在**两条轨道**上：

- **真实侧**：`llama-index-core 0.14.27`（本地源码安装）+ 两个离线脚本化模型（`DeterministicEmbedding`、`ScriptedLLM` / `ScriptedFunctionCallingLLM`）。不调用任何远程 API，不需要 key，断网可跑。
- **mini 侧**：`mini_llamaindex`，21 个模块、Python 3.12+ 标准库、**零第三方依赖**，与真实侧按组成一一对照，用「哈希袋词向量 + 脚本化 LLM」把每一层机制摊开。

两条轨道的模型算法是**逐位一致**的：`mini_llamaindex.MockEmbedding(16)` 与真实侧的 `DeterministicEmbedding(16)` 用同一套 md5 哈希袋词向量，所以同一语料、同一 chunk 参数下，两侧检索出的 `NodeWithScore.score` 一致到 4 位小数。案例里每一条 `same=True` 断言都是真实跑出来的对照结果，不是写在纸面上的承诺。

## 怎么读、怎么跑

正文按「第零篇 4 节前置课 → 六篇 31 章 → 附录 A–E」组织；每章固定五段式：**一、本章目标与前置；二、术语卡；三、真实源码逐段讲解；四、动手验证；五、自测题与答案**。每章都对应一个可离线运行的案例（`demos/` 下 32 个案例脚本：`prelude_01–02` 与 `demo_01–30`，另含 `run_all.py`、`_support.py` 两个工具脚本，共 34 个 `.py`），案例的确定性输出固化在 `outputs/expected/` 里，讲义里出现的每个数字都能在快照里对上。

工程目录 `D:\日常办公\harness-tutorial\llama_index_tutorial` 下的五条常用命令（在工程根目录的 PowerShell 里执行）：

```powershell
# 1) 跑单个案例（自动切到 .venv 解释器）
python demos\run_all.py --check prelude_01
# 2) 全量 32 个案例与快照比对
python demos\run_all.py --check
# 3) 单元测试（默认 python 下真实对照文件会 SKIP；换 .venv 解释器则真跑）
python -m unittest discover -s tests -t .
# 4) 校验讲义里的源码 include 区间（≤70 行、行号不越界）
python word\check_includes.py
# 5) 构建 Word 讲义（需要真实源码副本 _refs\llama_index）
python word\build_word.py
```

`mini_llamaindex` 不依赖 `.venv`，用任何 Python 3.12+ 解释器都能导入；真实侧案例需要 `.venv\Scripts\python.exe`（已装 `llama-index-core 0.14.27`），`demos\_support.py` 会在发现当前解释器导入不到 `llama_index` 时自动切过去。

## 三条口径（全书一致）

1. **公司重心 vs 开源工具集**：2026 年 LlamaIndex 公司的商业重心转向云端文档解析服务 LlamaParse / LlamaCloud，而开源 `llama-index-core` 仍是开放的工具集与抽象层（数据基元、索引、检索、合成、代理、Workflow），完全 offline 可用。本教程**不依赖 LlamaParse 云服务**，也不依赖任何付费 API；凡涉及「解析质量」「版面还原」这类 LlamaParse 的卖点，本教程只讲它在组成里的位置，不把它当依赖。
2. **版本口径**：基线锁定 `run-llama/llama_index` main 的 commit `84453fa`（2026-12-21 UTC），`llama-index-core/pyproject.toml` 写 `version = "0.14.27"`，而 PyPI 上最新发布是 `0.14.26`——`0.14.27` 是 main 上尚未发布到 PyPI 的版本。真实侧因此用仓库源码安装，实测 `llama_index.core.__version__ == "0.14.27"`。
3. **文档口径 vs 锁定源码口径**：凡官方文档、旧教程与锁定源码冲突处，讲义两写（「文档口径：…；锁定源码口径：…（文件:行号）」），并在 `docs/source_map.md` 的「口径对照」表登记。已核实且全书反复出现的几条：`CustomLLM` 的 docstring 说子类要实现 `_complete/_stream_complete`，而锁定源码的抽象方法是 `complete/stream_complete`；`TextNode` 不在 `llama_index.core` 顶层 `__all__` 里；`VectorStoreIndex` 上没有 `index_store` 属性（在 `storage_context.index_store`）；`SimpleIndexStore` 没有 `index_structs_by_id`（方法是 `index_structs()`）；`BaseEmbedding` 在 `base/embeddings/base.py`；`llama_index/core/workflow/*.py` 只是再导出，引擎实体在独立包 `workflows`；`agent/workflow/multi_agent_workflow.py` 定义的类是 `AgentWorkflow` 而不是 `MultiAgentWorkflow`；真实 `MockEmbedding` 返回常量向量 `[0.5] * dim`，拿它做检索等于不排序——这正是两条轨道都改用哈希袋词向量的原因。

## 交付物与配套材料

| 交付物 | 位置 |
|---|---|
| Word 讲义 | `LlamaIndex_工程化教程_基于真实llama-index-core与mini_llamaindex源码.docx` |
| 源码包 | `LlamaIndex教程_源码.zip` |
| 教学内核 | `mini_llamaindex/`（21 模块 + `__init__.py`，零第三方依赖） |
| 案例与快照 | `demos/`（32 个）、`outputs/expected/`（32 份） |
| 测试 | `tests/`（10 个 unittest 文件，含真实侧对照） |
| 文档 | `README.md`、`docs/outline.md`、`docs/source_map.md`、`docs/chapter_guide.md`、`docs/chapter_brief.md`、`docs/mini_api.md`、`docs/mini_deltas.md`、`docs/demo_guide.md`、`docs/test_report.md` |
| 评审记录 | `debate/`（面试官视角与候选者视角的多轮评审与修订结论） |

## 一条阅读建议

如果离面试只有三天：先读第零篇 0.1 与第 1 章的 12 组成表，再读第 12、18、19 章（检索、装箱、五种合成模式）与第 24–27 章（代理与工作流），最后用附录 C 的 30 道面试题自测。如果有两周：按顺序读，每章至少亲手跑一遍对应案例，把快照里的数字与自己心里的预期对一遍——对不上的地方，往往就是那一层默认值在起作用。如果要动手改框架或做选型：先把 `mini_llamaindex` 的 21 个模块通读一遍并跑通 `tests/`，再回到真实源码看每一层多了哪些抽象、多了哪些代价。

# 第零篇 前置课：读这本书之前先跑通一次 RAG

本篇是全书的热身，不采用后面章节的五段式结构，目标只有一个：在精读任何一个抽象基类之前，先把一次「提问 → 检索 → 带出处的答案」在两条轨道上跑通，并建立三个贯穿全书的心智模型：RAG 是一条由十二个动作串起来的流水线；LlamaIndex 的索引不是一份数据，而是 docstore、index_store、vector_store 三套库的协同；读真实源码时先认版本边界，再按组成顺序读，而不是按目录名从头翻到尾。本篇对应的两个可运行案例是 `prelude_01_first_rag` 与 `prelude_02_three_stores`，所有数字都来自 `outputs/expected/` 下的快照，可逐条核对。

## 0.1 RAG 是什么：一次查询背后的十二个动作

### 一次提问走完的十二个动作

RAG（Retrieval-Augmented Generation，检索增强生成）要解决的问题是：大模型的参数里没有你公司的私有资料，于是先从私有资料里把相关片段捞出来，再连同问题一起交给模型生成答案。本教程后面的章节把这条流水线拆成十二个组成，编号与 `docs/outline.md` 的十二组成表一致。下面用一条贯穿全书的虚构场景走完整链路：车型成本工程部的工程师问「铜价上涨对线束成本的影响」，知识库由 `demos/_support.py` 里 `COST_CORPUS` 的六篇虚构成本文档构成。

1）**读取（Reader）**：外部资料先要变成框架能处理的 `Document`。真实侧契约是 `BaseReader.load_data`（`readers/base.py:19`），目录加载走 `SimpleDirectoryReader`，字符串列表走 `StringIterableReader`。读取这一步决定文档 id、元数据（metadata）和原始文本从哪里来；本教程离线案例直接由 `corpus_documents()` 给出六篇字典，省去文件解析环节。加载器的扩展点是文件解析器工厂：真实侧按扩展名选择解析器，本教程语料是纯文本，不触发 PDF、表格等复杂解析。

2）**切分（NodeParser / Splitter）**：整篇文档太长，无法直接送进模型，也无法做细粒度检索，于是按句子和 token 切成若干 `TextNode`。真实侧主类是 `SentenceSplitter`（`node_parser/text/sentence.py:34`），关键参数是 `chunk_size` 与 `chunk_overlap`；切出来的每个节点通过 `relationships` 挂血缘：`SOURCE` 指向原文档，相邻节点互指 `PREVIOUS` / `NEXT`。本教程案例用 `chunk_size=64`、`chunk_overlap=8`。

3）**向量化（Embedding）**：每个节点文本被嵌入模型映射成一个固定维度的向量，供后面算相似度。真实侧基类是 `BaseEmbedding`（`base/embeddings/base.py:72`），批量入口是 `get_text_embedding_batch`。本教程两条轨道都用 16 维的「哈希袋词向量」：真实侧 `_support.DeterministicEmbedding(16)`，mini 侧 `MockEmbedding(16)`，两者算法逐位一致；注意真实自带的 `MockEmbedding` 返回常量向量 `[0.5] * embed_dim`，对所有文本相同，拿它做检索等于不排序，所以教程不用它。

4）**三库落盘（Storage）**：切分后的节点要同时写进三套库——docstore 存节点本体，vector_store 存向量、血缘与元数据，index_store 存索引结构。一次构建是「三写」，这一步是 0.3 节的主题。

5）**检索（Retrieval）**：查询被向量化后，在向量库里算余弦相似度，取相似度最高的 `similarity_top_k` 个节点，包成 `NodeWithScore`（节点 + 分数）返回。真实侧检索器基类是 `BaseRetriever`（`base/base_retriever.py:34`），向量索引检索器是 `VectorIndexRetriever`（`indices/vector_store/retrievers/retriever.py:24`）。

6）**路由（Router）**：当知识被拆成多个索引、多个工具或多个查询引擎时，需要先由选择器（selector）挑一条入口，再把查询转发给对应的检索器。真实侧对应 `RouterRetriever`（`retrievers/router_retriever.py:20`）与 `RouterQueryEngine`（`query_engine/router_query_engine.py:95`）；单索引场景这一步可以省略。

7）**查询变换（Query Transformation）**：原始问题可能不够适合检索。HyDE 让模型先写一段假设答案再用它去检索；子问题拆分把复杂问题拆成若干可分别查询的小问题；多路查询把多个改写问题的结果合并。每做一次变换，往往多一次 LLM 调用或多一次 embedding 调用，这是成本账里必须记的一笔。

8）**后处理与重排（Postprocessing）**：检索回来的候选还要再过一道链：按相似度 cutoff 过滤、按关键词必含/排除过滤、用窗口元数据替换文本、必要时让 LLM 直接重排候选顺序。真实侧抽象基类是 `BaseNodePostprocessor`（`postprocessor/types.py:12`），公开入口 `postprocess_nodes`（`types.py:35`），抽象钩子 `_postprocess_nodes`（`types.py:50`）；`postprocessor/node.py:70` 是子类 `SimilarityPostprocessor`，不是基类本身。后处理链有严格的顺序语义：先过滤再重排，调换顺序结果会不同。

9）**装箱（PromptHelper）**：模型上下文窗口有限，候选节点不能一股脑塞进去。`PromptHelper`（`indices/prompt_helper.py:45`）按 `context_window`、`num_output`、`chunk_overlap_ratio` 把节点装进若干「箱子」，每箱格式化后的 prompt token 数不超过上限；这一步决定后面要调用几次 LLM。

10）**回答合成（Synthesis）**：选中的节点文本经模板拼成上下文，交给 LLM 生成答案。合成模式有五种：refine（逐节点精炼，N 次调用）、compact（先装箱再逐箱 refine）、tree_summarize（自底向上合并）、simple（一次塞完）、accumulate（逐节点抽答案再拼接）。不同模式的 LLM 调用次数和 token 上限不同，第 19 章逐一对照。

11）**出处（Citations）**：答案不能只给文本，还要带回 `Response.source_nodes`，即回答依据的节点及其 metadata，使结论可以回指到原文片段；需要编号引用时用 `CitationQueryEngine`（`query_engine/citation_query_engine.py:158`）。出处字段也是判断「答非所问」的主要依据。

12）**评测与可观测（Observability / Evaluation）**：流水线全程要留下可观测事件（LLM 调用、检索、合成各一个 span），并用评测器量化效果：忠实度（答案是否被上下文支持）、相关性（答案是否回答了问题）、检索指标（hit_rate、MRR 等）。真实侧评测器在 `evaluation/` 目录，检索指标在 `evaluation/retrieval/metrics.py:16` 起。没有这一层，出了问题只能猜是哪一环错了。

### 为什么朴素向量检索不够

把第 5 步单独抽出来，很容易形成一个朴素理解：「文本切片 → 算向量 → 查询找最近邻 → 把最近邻喂给模型」。这个理解能跑通演示，但在真实资料上会在五个面上出问题，后面章节的大部分组件都是为了补这五个洞。

1）**召回面**：向量近邻只度量语义距离，不保证答案包含在被召回的片段里。同义词改写、行业长尾术语、中英文混排都会让正确块与查询的向量距离偏远；单靠向量召回可能根本没把含答案的节点捞上来。这正是查询变换（多路召回、HyDE）、关键词表索引、多路融合（RRF）存在的理由。

2）**排序面**：相似度高不等于答案相关。向量相似度受措辞、长度、停用词影响，噪声块可能排在真相关块前面；top-k 名额有限，排序差一点就会把有用信息挤出上下文。于是需要后处理 cutoff、关键词过滤和 LLM 重排来纠正顺序，而不是直接信向量分数。

3）**预算面**：上下文窗口是硬约束。top-k 取太多，装箱后塞不下、token 成本爆掉；取太少又召回不全。`similarity_top_k`、`chunk_size`、`chunk_overlap`、`PromptHelper` 的装箱上限彼此耦合，孤立调任何一个参数都会出问题；第 19、21 章会把这些参数之间的取舍讲透。

4）**出处面**：向量库返回的是片段而不是结论。如果合成器拿不到 `source_nodes`，答案就无法归因；更隐蔽的是检索为空时，合成器仍可能输出自由文本，看起来像答案实则没有依据。判断回答是否「答非所问」，必须回到出处节点和元数据，而不是只读回答文本。

5）**多轮面**：单轮检索假设问题自包含。多轮对话里「这个报价再对比一下」「换成铝合金件呢」这类追问带着指代和省略，直接拿去检索必然偏题。需要先把追问结合历史压成独立问题（CondenseQuestionChatEngine，`chat_engine/condense_question.py:51`），并由记忆模块管理历史消息的 token 截断；记忆截断丢首轮消息是多轮场景的典型失败模式。

### 本节要记住的三件事

1）RAG 不是「向量检索 + 大模型」两段式，而是读取、切分、向量化、三库、检索、路由、变换、后处理、装箱、合成、出处、评测十二个动作的流水线；后面每一章都对应其中一个或几个动作，出了问题先定位到具体动作，再查该层参数。

2）朴素向量检索在召回、排序、预算、出处、多轮五个面上都有先天缺口；框架里的路由器、变换器、后处理器、装箱器、记忆模块、评测器，分别对应这些缺口，不是可有可无的高级功能。

3）本教程的组织方式按这十二个动作展开，而不是按真实仓库的目录名展开；读源码时先知道自己在看哪一个动作，再去目录里找对应文件。

## 0.2 LlamaIndex 最小骨架：五行代码背后发生了什么

### 五行代码的调用链

把一次最小 RAG 压缩到骨架上，核心只有三个对象：先把文档喂给索引，索引暴露查询引擎，查询引擎回答问题。真实侧 `prelude_01_first_rag.py` 的主体如下（第 50–64 行，真实侧分支）：

**`demos/prelude_01_first_rag.py · 第 50–64 行`（mini 内核）**

```python
def main() -> None:
    section("1. 真实侧（llama-index-core 0.14.27，离线脚本化模型）")
    real_settings = lc.Settings
    real_settings.llm = ScriptedLLM(lambda p: ANSWER)
    real_settings.embed_model = DeterministicEmbedding(16)
    real_idx = lc.VectorStoreIndex.from_documents(
        _real_docs(), transformations=[RealSplitter(chunk_size=64, chunk_overlap=8)]
    )
    real_engine = real_idx.as_query_engine(similarity_top_k=2)
    real_resp = real_engine.query(QUERY)
    real_top = [(n.node.ref_doc_id, round(n.score, 4)) for n in real_resp.source_nodes]
    kv("回答文本", real_resp.response)
    kv("top 节点 (ref_doc_id, score)", real_top)
    kv("docstore.docs 节点数", len(real_idx.docstore.docs))
    kv("index_struct.nodes_dict 条数", len(real_idx.index_struct.nodes_dict))
```

对应三行关键调用：`VectorStoreIndex.from_documents(...)` 完成读取之后的切分、向量化与三库落盘；`index.as_query_engine(similarity_top_k=2)` 把索引包成检索查询引擎；`engine.query(QUERY)` 走完检索、后处理、合成并带回出处。下面按真实源码的调用顺序逐层拆。

第一层是 `from_documents`。真实侧 `BaseIndex.from_documents` 定义在 `indices/base.py:89-129`，这是所有索引类型共用的入口：

**`llama-index-core/llama_index/core/indices/base.py · 第 89–129 行`（真实源码）**

```python
    def from_documents(
        cls: Type[IndexType],
        documents: Sequence[Document],
        storage_context: Optional[StorageContext] = None,
        show_progress: bool = False,
        callback_manager: Optional[CallbackManager] = None,
        transformations: Optional[List[TransformComponent]] = None,
        **kwargs: Any,
    ) -> IndexType:
        """
        Create index from documents.

        Args:
            documents (Sequence[Document]]): List of documents to
                build the index from.

        """
        storage_context = storage_context or StorageContext.from_defaults()
        docstore = storage_context.docstore
        callback_manager = callback_manager or Settings.callback_manager
        transformations = transformations or Settings.transformations

        with callback_manager.as_trace("index_construction"):
            for doc in documents:
                docstore.set_document_hash(doc.id_, doc.hash)

            nodes = run_transformations(
                documents,  # type: ignore
                transformations,
                show_progress=show_progress,
                **kwargs,
            )

            return cls(
                nodes=nodes,
                storage_context=storage_context,
                callback_manager=callback_manager,
                show_progress=show_progress,
                transformations=transformations,
                **kwargs,
            )
```

这段代码里能看到四条契约：1）`storage_context` 缺省时调用 `StorageContext.from_defaults()` 新建一套三库；2）每个文档先 `set_document_hash(doc.id_, doc.hash)` 登记内容哈希，供后面增量更新与去重比对；3）`run_transformations` 按顺序执行变换链，默认变换链来自 `Settings.transformations`，第一个变换就是节点解析器（切分器）；4）最后 `cls(nodes=nodes, ...)` 构造索引对象，把节点交给具体索引类型的 `_build_index_from_nodes`。

第二层是 `_build_index_from_nodes`。真实侧 `VectorStoreIndex._build_index_from_nodes`（`indices/vector_store/base.py:260`）先建索引结构，再由 `_add_nodes_to_index` 把节点写进向量库与文档库；mini 侧对应实现把这条顺序摊得很平，见 `mini_llamaindex/indices.py:165-192`：

**`mini_llamaindex/indices.py · 第 165–192 行`（mini 内核）**

```python
    @classmethod
    def from_documents(
        cls,
        documents: list[Document],
        storage_context: Optional[StorageContext] = None,
        embed_model: Any = None,
        transformations: Optional[list[Any]] = None,
        **kwargs: Any,
    ) -> "VectorStoreIndex":
        storage_context = storage_context or StorageContext.from_defaults()
        index = cls(None, storage_context, embed_model=embed_model,
                    transformations=transformations)
        cur_nodes: list[Any] = list(documents)
        for transform in index.transformations:
            cur_nodes = transform.transform(cur_nodes)
        index._build_index_from_nodes(cur_nodes)
        return index

    def _build_index_from_nodes(self, nodes: list[TextNode]) -> IndexDict:
        embeddings = self.embed_model.get_text_embedding_batch(
            [n.get_content("embed") for n in nodes]
        )
        self.vector_store.add(nodes, embeddings)
        self.docstore.add_documents(nodes)
        for node in nodes:
            self.index_struct.nodes_dict[node.node_id] = node.text
        self.storage_context.index_store.add_index_struct(self.index_struct)
        return self.index_struct
```

mini 的 `from_documents`（第 165–181 行）与真实侧同构：缺省 `StorageContext.from_defaults()`，逐个执行 `transform.transform` 把 Document 变成 TextNode，再调 `_build_index_from_nodes`。后者（第 183–192 行）的顺序是：批量算 embedding → `vector_store.add` 写向量与血缘元数据 → `docstore.add_documents` 写节点本体 → 把 `node_id → 节点文本` 记进 `index_struct.nodes_dict` → `index_store.add_index_struct` 登记索引结构。这个「四步顺序」就是第 8 章「一次三写」的最小版本；真实侧多了异步轨道、回调 trace、空内容节点过滤等样板，机制顺序一致。

第三层是 `as_query_engine` 到 `query`。`as_query_engine` 内部先 `as_retriever` 造出 `VectorIndexRetriever`（绑定 `similarity_top_k`、filters、embed_model、vector_store），再包成 `RetrieverQueryEngine`。`query()` 的执行顺序是：检索候选节点 → 跑后处理链 → 调合成器生成 `Response`，`Response.source_nodes` 带回出处。本案例没有挂显式后处理器和变换器，所以链路就是检索 → 合成两段。

所谓「五行代码」，数的是业务作者肉眼可见的调用：构造文档列表、设置全局模型、`from_documents` 建索引、`as_query_engine` 包引擎、`query` 提问。但这五行下面压着三层框架样板：真实侧 `from_documents` 还要穿过回调 trace、文档哈希登记、变换链调度、异步/同步双轨；mini 侧把这些样板裁掉，只留调度顺序。对照 prelude_01 脚本的真实侧分支：第 52–54 行先把 `Settings.llm` 设为 `ScriptedLLM(lambda p: ANSWER)`、`Settings.embed_model` 设为 `DeterministicEmbedding(16)`，第 55–57 行才调 `from_documents`；mini 侧对应第 67–71 行，`MiniSettings.llm`、`MiniSettings.embed_model` 先就位，再 `MiniIndex.from_documents`。也就是说，模型依赖是经全局 `Settings` 注入的，建索引之前必须先解决「用哪个 LLM、用哪个 embedding」这两个依赖；不显式传参时，框架就去问 Settings。

`as_query_engine` 暴露的参数都是穿透参数：`similarity_top_k` 传给检索器决定返回几个候选；`filters` 传给检索器做元数据过滤；`response_synthesizer` 可替换默认合成器；`node_postprocessors` 挂后处理链。本案例只传了 `similarity_top_k=2`，所以检索器取前两名，合成器走默认模式，后处理链为空。查询返回的 `Response` 在两侧都是三字段 dataclass：`response: Optional[str]`、`source_nodes: List[NodeWithScore]`、`metadata: Optional[Dict[str, Any]]`（真实 `base/response/schema.py:14-28`；mini `synthesize.py:40-48`，`metadata` 为普通 dict）；锁定 commit 里不存在名为 `ResponseMetadata` 的类型，`metadata` 就是普通字典，由合成器按 `node_id → node.metadata` 回填。`source_nodes` 是 `NodeWithScore` 列表，每项含节点本体与分数，分数经余弦计算后保留 4 位小数。

这条链路上有几个默认失败路径，先混个脸熟，后面章节会逐一展开：1）模型未配置时，真实侧 `Settings.llm` 惰性解析到 `default`（即 OpenAI），本机缺 key 会在调用时报错；mini 侧 `resolve_llm()` 直接抛 `ValueError("mini 不内置任何模型：请先设置 Settings.llm")`。2）检索候选为空时，合成器不会编造检索结果，而是返回 `Empty Response` 之类的空响应，但回答文本本身仍可能是模型自由生成的，必须靠 `source_nodes` 判断出处是否存在。3）向量分数并列时，两侧兜底策略不同：真实侧 `get_top_k_embeddings` 只按分数排序（`indices/query/embedding_utils.py:36`），并列顺序跟随输入/堆顺序，没有 node_id 二级键；mini 侧额外按 `node_id` 升序兜底（`mini_llamaindex/stores.py:385`）。本案例分数不并列，快照确定性来自固定语料、固定切分参数与固定哈希向量算法，不依赖并列兜底。4）真实侧比 mini 侧多出来的样板包括异步轨道（`aretrieve` / `achat` 等）、回调事件、Pydantic 模型校验、进度条与 embedding 缓存；这些不改变机制顺序，只增加工程复杂度。

从索引对象的属性看，真实侧 `BaseIndex`（`indices/base.py:64-86`）基类持有的私有字段是 `_storage_context`（三库容器）、`_docstore`、`_vector_store`、`_graph_store`、`_index_struct`、`_transformations`，`docstore` / `vector_store` 经属性穿透自存储上下文；基类上**没有** `_embed_model` 字段——embedding 模型是 `VectorStoreIndex` 构造器内 `resolve_embed_model` 解析后才持有的（`indices/vector_store/base.py:70-72`），属于向量索引子类的句柄，不是所有索引通用的基类字段。构造索引时显式传入的变换链优先；没传就回落到 `Settings` 上的全局配置，这就是「显式传参优先于全局注入」的解析顺序。mini 的 `BaseIndex`（`mini_llamaindex/indices.py:102-132`）把 `embed_model` 与 `transformations` 直接存为属性：`embed_model` 取 `self._embed_model or Settings.resolve_embed_model()`，`transformations` 取显式值或 `Settings.transformations` 或默认节点解析器。理解这个回落顺序，后面读第 7 章 Settings 注入和第 8 章构建管线时，就不会分不清某个模型对象来自参数还是来自全局。

### 真实侧与 mini 侧并排跑

为了让「机制一致、样板不同」这件事可验证，`prelude_01_first_rag.py` 在同一个进程里并排跑两条轨道：同一套 `COST_CORPUS` 语料，同样 `chunk_size=64`、`chunk_overlap=8`，embedding 维度都是 16，LLM 用同一个 `ScriptedLLM(handler)`，handler 固定返回离线答案。两侧的差异只在框架样板：真实侧走 `llama-index-core 0.14.27` 的完整抽象，mini 侧走零第三方依赖的 `mini_llamaindex`。

快照 `outputs/expected/prelude_01_first_rag.txt` 里的对照结果：第 3 行与第 9 行，两侧回答文本完全相同，都是「离线答案：铜价上行会推高低压线束单价，需按季度跟踪铜价。」；第 4 行与第 10 行，两侧 top 节点一致，为 `[('d_harness', 0.5647), ('d_pred', 0.559)]`，第一名是线束文档、第二名是成本预测文档，分数保留 4 位小数；第 5 行与第 11 行，`docstore.docs` 节点数都是 6；第 6 行与第 12 行，`index_struct.nodes_dict` 条数都是 6。

快照第 15–19 行是五条一致性断言：top1 一致、top2 一致、docstore 节点数一致、nodes_dict 条数一致、回答文本一致，结果全部 `True`。第 20 行的已知差异必须如实写明：两侧 prompt 的包装文本逐字不同（真实走 `messages_to_prompt`，mini 按 role 拼行）；真实侧 node_id 取文档显式 `doc_id`，mini 侧复用 node_id，节点内部哈希口径也不同，因此案例不比 id 与 hash，只比语义字段——答案文本、分数、节点数、调用次数、metadata 键。

这里要理解「并排跑」成立的前提，而不是把它当成框架通用承诺。两侧对齐靠的是四个固定条件：同一套六篇语料；同一套切分参数（`chunk_size=64`、`chunk_overlap=8`）；同一套 embedding 算法与维度（16 维哈希袋词向量，余弦公式与四舍五入口径一致）；同一个脚本化 LLM handler。只要这四条不变，检索分数就能对齐到 4 位小数，节点计数也必然一致；换成真实远程 embedding、换 chunk 参数、换合成模式，对照表就需要重新标定。案例里的 `same=True` 断言是这种对齐约定的验收，不是框架在任何配置下都行为一致的保证。

从学习角度看，这个最小骨架暴露了三件后面反复用到的事：1）索引对象本身不存可检索的向量，它只是持有 `index_struct` 与 `storage_context` 的句柄，真正的数据在三库里；2）查询引擎是检索器与合成器的包装，检索与合成之间隔着后处理链，参数可以逐层穿透；3）模型依赖经 `Settings` 全局注入，案例里先设 Settings 再建索引，顺序不能反。

### 动手验证

命令：在工程根目录执行 `python demos\run_all.py --check prelude_01`（`--check` 表示运行后与快照逐行比对，`prelude_01` 是案例名过滤；本机实测 `PASS prelude_01_first_rag.py`）。

对照快照 `outputs/expected/prelude_01_first_rag.txt`：1）看第 3、9 行回答文本是否一致；2）看第 4、10 行 top 节点与分数 `0.5647`、`0.559` 是否一致；3）看第 5–6、11–12 行两个计数 6 是否一致；4）看第 15–19 行五条断言是否为 `True`。如果自己改了 `chunk_size` 或 `similarity_top_k`，节点数与 top 顺序可能变化，快照会在比对时返回非 0；恢复参数后再跑即可。

动手时可以留意脚本里的两个对照细节：`_real_docs()` 用 `RealDocument(text=..., doc_id=x["id"], metadata={"cat": ...})`，`_mini_docs()` 用 `MiniDocument(text=..., node_id=x["id"], metadata=...)`，两侧都把六篇文档的 id 显式固定下来，避免 uuid 随机值混进快照；查询串固定为「铜价上涨对线束成本的影响」，离线答案固定为「离线答案：铜价上行会推高低压线束单价，需按季度跟踪铜价。」。真实侧与 mini 侧的设置代码结构平行，读的时候左右对照即可看出哪些是框架注入、哪些是业务数据。

## 0.3 索引不是一份数据：三库心智模型

### 三库各存什么

新手最容易形成的误解是：「建了一个索引，就有一份装着所有文档的数据。」真实情况是，一次 `from_documents` 把节点拆分到三套职责不同的库里，索引结构本身只是其中一套库里的一条记录。下面按 `docs/source_map.md` 第 10 章的锚点，结合 `mini_llamaindex/stores.py` 与真实 `storage/` 目录逐一说明。

**docstore（文档/节点库）**：存的是被切分后的 `TextNode`，键是 `node_id`，值是节点本体（文本、metadata、血缘关系），不是原始整篇文档。真实侧 `SimpleDocumentStore`（`storage/docstore/simple_docstore.py:20`）继承 `KVDocumentStore`，节点集合通过 `docs` 属性暴露（`storage/docstore/keyval_docstore.py:82`）；另外维护一张 `ref_doc_info`：`ref_doc_id → RefDocInfo`，`RefDocInfo` 里有 `node_ids`（该文档切出的节点 id 列表）与 `metadata`，读取入口是 `get_ref_doc_info`（`keyval_docstore.py:401`）与 `get_all_ref_doc_info`（`keyval_docstore.py:423`）。mini 侧 `SimpleDocumentStore`（`stores.py:170`）直接用进程内字典：`docs: dict[str, BaseNode]`、`ref_doc_info: dict[str, set[str]]`，另加 `doc_hashes` 登记内容哈希。mini 版简化：真实底层走可插拔 KVStore（fsspec / Redis / Mongo 等），mini 全部是进程内 dict + JSON 落盘；真实经方法返回 `RefDocInfo` 对象，mini 直接暴露字典下标。

节点本体上有哪些字段值得记住：`node_id`（默认 uuid4 字符串）、`text`、`metadata`、`relationships`（血缘字典）、`excluded_embed_metadata_keys` 与 `excluded_llm_metadata_keys`（决定哪些元数据不进 embedding、不进 LLM prompt）、`hash`（内容哈希，真实为 sha256、mini 为 md5，用于去重与增量比对）。docstore 之所以存节点而不是存整篇文档，是因为检索与合成的最小单位是切分后的块；原始文档只通过 `SOURCE` 血缘与 `ref_doc_info` 反向索引被引用。内容哈希在真实侧由 `BaseIndex.from_documents` 开头的 `set_document_hash(doc.id_, doc.hash)` 登记，mini 侧由 `doc_hashes` 字典登记，后续重复导入、`refresh` 比对都靠它判断文档是否变化。

**index_store（索引结构库）**：存索引结构对象 `IndexDict`，键是 `index_id`。向量索引的 `IndexDict` 里有 `nodes_dict`：锁定源码 `data_structs/data_structs.py:203` 写入的是 `vector_id → node.node_id`（旧教程说的「存文本摘要」是文档口径，不要照抄），mini 简化成 `node_id → node.text`（`indices.py:190`）；关键词表索引额外有一张 `table: keyword → [node_id]`。真实侧 `SimpleIndexStore`（`storage/index_store/simple_index_store.py:19`）取索引结构的方法是 `index_structs()`；口径对照里特别登记过：它**没有** `index_structs_by_id` 这个字典属性，旧教程写法是错的。mini 侧 `SimpleIndexStore`（`stores.py:272`）结构对应，方法名同样是 `index_structs()`。

这里要区分两个容易混的概念：`index_struct` 是内存里的索引结构对象（`IndexDict`），`index_store` 是装这些对象的库；`VectorStoreIndex` 实例上暴露的是 `index_struct`、`docstore`、`vector_store`、`storage_context`，**没有** `index_store` 属性，要访问 `storage_context.index_store`（口径对照表 #3）。一个进程里可以并存多个索引结构（多个 `VectorStoreIndex`、`SummaryIndex` 等），它们各自的 `IndexDict` 都登记在同一个 `index_store` 里，按 `index_id` 区分；这也是为什么持久化重载时要先从 index_store 取回结构，再挂回对应的存储上下文。

**vector_store（向量库）**：存检索直接用到的三份派生数据。真实侧 `SimpleVectorStoreData`（`vector_stores/simple.py:48`）含三个字段：`embedding_dict: node_id → 向量`（L59）、`text_id_to_ref_doc_id: node_id → ref_doc_id`（L60）、`metadata_dict: node_id → metadata`（L61）；`add` 时在 L181–188 逐节点写入。mini 侧 `SimpleVectorStore`（`stores.py:323`）的 `data` 字典沿用同一结构，另多一个 `text: node_id → 节点文本` 键。mini 版简化：真实 `data` 是 Pydantic 数据模型、经属性访问；mini 是普通 dict、按下标访问；真实向量库可对接外部向量数据库适配器，mini 只做内存余弦检索。

查询时向量库做三件事：按 `metadata_dict` 里的元数据过 filters（缺字段的条件按不命中处理）；对通过过滤的节点算查询向量与 `embedding_dict` 中向量的余弦相似度；分数降序取前 `similarity_top_k` 个，包成 `NodeWithScore`。并列兜底只在 mini 侧按 `node_id` 升序（`stores.py:385`），真实侧并列不做二级排序，顺序跟随输入。注意 `text_id_to_ref_doc_id` 这条血缘在检索结果里用来回填 `ref_doc_id`，`metadata_dict` 用来做过滤和展示，三份数据缺一不可。落盘口径也有差异：mini 持久化写四个 JSON（`docstore.json / index_store.json / vector_store.json / kvstore.json`）；真实简单实现落盘五个文件（`default__vector_store`、`docstore`、`graph_store`、`image__vector_store`、`index_store`），图存储与图像命名空间在 mini 里被裁掉。

三套库的容器是 `StorageContext`。真实侧定义在 `storage/storage_context.py:52-71`，是一个 dataclass：

**`llama-index-core/llama_index/core/storage/storage_context.py · 第 52–71 行`（真实源码）**

```python
@dataclass
class StorageContext:
    """
    Storage context.

    The storage context container is a utility container for storing nodes,
    indices, and vectors. It contains the following:
    - docstore: BaseDocumentStore
    - index_store: BaseIndexStore
    - vector_store: BasePydanticVectorStore
    - graph_store: GraphStore
    - property_graph_store: PropertyGraphStore (lazily initialized)

    """

    docstore: BaseDocumentStore
    index_store: BaseIndexStore
    vector_stores: Dict[str, SerializeAsAny[BasePydanticVectorStore]]
    graph_store: GraphStore
    property_graph_store: Optional[PropertyGraphStore] = None
```

注意真实侧字段是 `vector_stores: Dict[str, ...]`（按命名空间区分的向量库字典，还含 image 命名空间），另有 `graph_store` 与 `property_graph_store`；mini 侧把这些裁成四个字段，见 `mini_llamaindex/stores.py:412-430`：

**`mini_llamaindex/stores.py · 第 412–430 行`（mini 内核）**

```python
class StorageContext:
    """聚合 docstore / index_store / vector_store / kvstore 的上下文容器。

    对应真实：llama_index/core/storage/storage_context.py。
    mini 版简化：真实实现额外有 graph_store / property_graph_store / 多命名空间向量库，
    mini 版只保留四类存储，落盘为四个 JSON 文件。
    """

    def __init__(
        self,
        docstore: Optional[SimpleDocumentStore] = None,
        index_store: Optional[SimpleIndexStore] = None,
        vector_store: Optional[SimpleVectorStore] = None,
        kvstore: Optional[SimpleKVStore] = None,
    ) -> None:
        self.docstore = docstore or SimpleDocumentStore()
        self.index_store = index_store or SimpleIndexStore()
        self.vector_store = vector_store or SimpleVectorStore()
        self.kvstore = kvstore or SimpleKVStore()
```

mini 版简化：去掉了图存储、属性图存储、多命名空间向量库，落盘为四个 JSON 文件；真实 `from_defaults` 还支持 `fs`（fsspec 文件系统）与 `persist_dir` 加载路径，mini 只保留本地目录加载。

### 血缘关系与删除的三库联动

三库之间靠血缘关系串起来。节点上的 `relationships` 是 `NodeRelationship → RelatedNodeInfo` 的字典：`SOURCE`（值 "1"）指向它所属的原始文档节点，`PREVIOUS`（值 "2"）/ `NEXT`（值 "3"）指向同一文档内相邻的切分节点，`PARENT`（值 "4"）/ `CHILD`（值 "5"）用于层级切分。`RelatedNodeInfo` 携带 `node_id`、`node_type`、`metadata`、`hash`；节点的 `ref_doc_id` 属性就是从 `SOURCE` 关系取出来的。docstore 的 `ref_doc_info` 本质是 `SOURCE` 血缘的反向索引：给一个 `ref_doc_id`，能查出它名下全部节点 id；vector_store 的 `text_id_to_ref_doc_id` 又把每个节点反指回所属文档。这三张关系网决定了「删一个文档」必须三处一起动手。

删除入口是 `delete_ref_doc(ref_doc_id, delete_from_docstore=...)`。真实侧实现在 `indices/vector_store/base.py:423-431`：先 `_vector_store.delete(ref_doc_id)` 清向量库，再 `_delete_from_index_struct(ref_doc_id)` 清索引结构里的节点记录，`delete_from_docstore` 为真时 `_delete_from_docstore(ref_doc_id)` 清 docstore，最后 `index_store.add_index_struct` 重新登记索引结构。mini 侧对应 `indices.py:203-209`：从 `docstore.ref_doc_info` 取出 node_ids → `vector_store.delete_nodes` → 条件删 docstore → 从 `index_struct.nodes_dict` 剔除节点 id。

这里有一个容易踩的默认值差异：真实侧 `delete_ref_doc` 的 `delete_from_docstore` 默认 `False`（`base.py:424`），mini 侧默认 `True`（`indices.py:203`）；两个口径下「删完之后 docstore 里是否还留节点」不同，案例 `prelude_02` 两侧都显式传 `delete_from_docstore=True` 来对齐行为。

为什么必须三库联动？如果只删 vector_store，向量与元数据成为孤儿残留，下次检索可能按旧 metadata 过滤出悬空节点；如果只删 docstore，索引结构与向量库还指向取不到正文的节点，合成时拿不到文本，`source_nodes` 里挂着空壳；如果只清索引结构，docstore 与向量库里的数据不可达却仍占空间，重复导入时还会触发哈希去重的误判。三种残留都是静默的：检索不报错、建索引不报错，只是结果慢慢变脏。反过来看，构建时的「三写」顺序（向量库 → docstore → 索引结构 → index_store 登记）与删除时的「三删」顺序互为镜像，理解了这条镜像，第 10、11 章的持久化与增量更新就不会迷路。

还有一个容易被忽略的联动点：删完之后 index_store 里登记的索引结构要重新写回（真实侧 `delete_ref_doc` 末尾 `add_index_struct(self._index_struct)`），因为 `index_struct.nodes_dict` 已经被改掉，持久化时必须以最新结构为准。增量场景里 `refresh_ref_doc` 本质是「按哈希比对后删旧插新」：先识别旧文档名下的节点集合，走一遍三删，再对新文本走一遍三写；mini 侧简化为直接删旧插新，真实侧会先做内容哈希比对，未变化的文档不重建。

### 动手验证

案例 `prelude_02_three_stores.py` 先在两条轨道上建索引，快照 `outputs/expected/prelude_02_three_stores.txt` 第 3–9 行（真实侧）与第 13–19 行（mini 侧）列出建库后七项计数：`docstore_docs=6`、`ref_doc_info=6`、`index_structs=1`、`nodes_dict=6`、`embedding_dict=6`、`text_id_to_ref=6`、`metadata_dict=6`；第 10 行与第 20 行的 `ref_ids` 都是 `['d_alum', 'd_bom', 'd_harness', 'd_logi', 'd_pred', 'd_quote']` 六篇。这里 `ref_doc_info=6` 表示六篇来源文档各有一条血缘记录，`index_structs=1` 表示只有一个索引结构，计数口径两侧一致。

随后两侧都执行 `delete_ref_doc('d_harness', delete_from_docstore=True)`。快照第 23–28 行（真实侧）与第 30–35 行（mini 侧）记录删除后六项计数都降到 5：`docstore_docs=5`、`ref_doc_info=5`、`nodes_dict=5`、`embedding_dict=5`、`text_id_to_ref=5`、`metadata_dict=5`；第 29 行与第 36 行剩余 `ref_ids` 都是 `['d_alum', 'd_bom', 'd_logi', 'd_pred', 'd_quote']`。第 39–41 行三条断言：删除前计数一致、删除后计数一致、剩余文档集合一致，全部 `True`。第 42 行已知差异：真实 docstore 底层是 KVStore、文档哈希单独登记在 ref_doc 集合，mini 用进程内 dict；真实 vector_store.data 是 dataclass 属性访问，mini 是 dict 下标访问；三库的键集合与计数口径一致。

读这组计数时要注意粒度：本案例语料很短，六篇文档每篇只切出一个节点，所以 `docstore_docs=6` 与 `ref_doc_info=6` 数字相同；在更长的文档上，一篇文档对应多个节点，`docstore_docs`（节点数）会大于 `ref_doc_info`（文档数）。`nodes_dict=6` 与向量库三个字典的 6 都是节点粒度；`index_structs=1` 是索引结构粒度，一个索引结构名下挂全部节点。删除时减少的是节点：`d_harness` 名下的节点被清掉，血缘记录随之消失，所以文档计数与节点计数同步从 6 降到 5。

命令：在工程根目录执行 `python demos\run_all.py --check prelude_02`（本机实测 `PASS prelude_02_three_stores.py`）。核对时先对照第 3–10、13–20 行的建库计数，再对照第 23–36 行的删除后计数，最后确认第 39–41 行断言为 `True`。

## 0.4 版本边界、仓库地图与阅读方法

### 0.14.27 与旧教程的差异

读真实源码前，必须先锁死版本边界，否则按网上旧教程写的代码会对不上签名。本教程基线是 `run-llama/llama_index` main 的 commit `84453fa82764fb8053e4ab9e32d68be486f1230d`（2026-12-21 UTC），精读包是 `llama-index-core`。版本口径有两条：1）仓库 main 的 `llama-index-core/pyproject.toml` 第 37 行写 `version = "0.14.27"`，第 40 行 `requires-python = ">=3.11,<4.0"`，第 42 行 `license = "MIT"`；而 PyPI 上最新发布是 `0.14.26`，也就是说 `0.14.27` 是 main 上尚未发布到 PyPI 的版本，不能从 PyPI 直接装。2）真实侧用仓库源码本地安装，实测 `llama_index.core.__version__ == "0.14.27"`；配套依赖含 `llama-index-workflows 2.26.1`、`llama-index-instrumentation 0.6.0`、`pydantic 2.14.4`、`sqlalchemy 2.1.10`。

旧教程（0.10/0.11 时代）里常见、在 0.14.27 已经迁移或废弃的 API，对照如下，详细登记见 `docs/source_map.md` 口径对照表与 `docs/mini_deltas.md`：

1）**ServiceContext 已废弃**。旧写法把 llm、embed_model、节点解析器打包进 `ServiceContext` 全局注入；锁定源码里 `service_context.py` 只剩 48 行兼容壳，`class ServiceContext` 在第 4 行，docstring 注明 Deprecated，建议改用 `llama_index.settings.Settings`；旧入口 `set_global_service_context` 在第 41 行。mini 版不实现 `ServiceContext`，只保留 `Settings` 单例。

2）**GPT 前缀类名是别名**。旧教程里的 `GPTVectorStoreIndex` 在 `indices/vector_store/base.py:487` 只是 `VectorStoreIndex` 的别名；`GPTListIndex`、`ListIndex` 在 `indices/list/base.py:153`、`156` 都是 `SummaryIndex` 的别名。新代码直接用真名，别名只用于读老项目。

3）**chat_mode 字符串是旧入口**。旧 ChatEngine 工厂用 `chat_mode="best"/"condense_question"/"context"` 字符串选引擎；锁定源码里 `ChatMode` 枚举在 `chat_engine/types.py:444`，`BaseChatEngine` 在第 383 行，新写法是直接实例化对应引擎类（`SimpleChatEngine`、`CondenseQuestionChatEngine`、`ContextChatEngine` 等），不再走字符串分发。

4）**导入路径迁移**。部分文档把查询引擎放在 `indices/query/query_engine/` 下，锁定源码顶层就是 `query_engine/` 目录（`retriever_query_engine.py:25`、`router_query_engine.py:95`、`sub_question_query_engine.py:37`、`citation_query_engine.py:158`）；`BaseEmbedding` 在 `base/embeddings/base.py:72`，`llama_index.core.embeddings` 只是再导出，没有 `embeddings/base.py`。

5）**再导出壳的陷阱**。`llama_index/core/workflow/*.py` 与 `instrumentation/*.py` 多数文件只有 1 行，是再导出；Workflow 引擎实体在独立包 `llama-index-workflows`（顶层模块名 `workflows`），事件与 dispatcher 在 `llama-index-instrumentation` 包。读源码时看到壳文件不要停，要跳到实体包。

补一句版本锁定的实际含义：基线 commit `84453fa` 对应一条具体的合并记录，本教程引用的每个文件路径、类名、行号都在这个 commit 上核对过；`_refs/llama_index` 是该 commit 的本地只读副本，真实侧 `pip install` 的就是这份源码，而不是 PyPI 上的 `0.14.26`。真实侧要求 Python `>=3.11,<4.0`，工程内 `.venv` 已装好依赖；mini 侧要求 Python 3.12+，只用标准库，可在任意解释器下导入。两条轨道都不联网：embedding 是哈希袋词向量，LLM 是脚本化回话，不存在远程模型调用与 key 配置，这也是快照能在任何机器上逐行复现的前提。

### 仓库地图：480 个文件怎么读

锁定 commit 实测 `llama-index-core/llama_index/core/` 共 480 个 `.py` 文件。按十二组成归并后的目录地图（行数与文件数来自 `docs/source_map.md` 第 0 节）：

| 目录 | 角色 | 对应组成 |
|---|---|---|
| `schema.py` | 节点、文档、血缘、打分节点等数据基元 | 1 |
| `readers/`、`node_parser/`、`ingestion/` | 加载器、切分解析、摄取管线与缓存 | 2 |
| `embeddings/`、`base/embeddings/`、`settings.py` | 嵌入模型、全局 Settings 注入 | 3 |
| `indices/`（90 个文件） | 向量/列表/关键词表/文档摘要等索引与索引内检索器 | 4 |
| `storage/`（20 个文件）、`vector_stores/` | docstore、index_store、kvstore、向量库 | 5 |
| `retrievers/`（6 个文件） | 跨索引检索器：路由、融合、自动合并、递归 | 6 |
| `indices/query/`、`query_engine/`（21 个文件） | 查询变换、查询引擎、子问题、引用引擎 | 7、9 |
| `postprocessor/` | 节点后处理链与重排 | 8 |
| `response_synthesizers/`（16 个文件） | 五种合成模式与合成器工厂 | 9 |
| `memory/`、`chat_engine/` | 记忆缓冲、摘要记忆、各 ChatEngine | 10 |
| `tools/`、`agent/`（18 个文件） | 工具契约、ReAct、FunctionAgent、AgentWorkflow | 11 |
| `workflow/`、`instrumentation/`、`evaluation/` | 工作流引擎壳、可观测事件、评测器与检索指标 | 12 |

建议的阅读顺序与流水线方向一致：先读 `schema.py` 认清基元字段，再读读取与切分，然后 embeddings 与 Settings，接着 indices 构建管线与 storage 三库，再往检索、变换、后处理、合成走，最后是记忆、工具代理、工作流与评测。每读一层先回答三个问题：这一层的输入对象是什么、输出对象是什么、留了哪些参数和默认值；带着这三个问题读 480 个文件，比按目录字母序翻效率高得多。

选择这条顺序的理由是依赖方向：后面每一层都消费前面一层的产物。检索器消费节点与向量，合成器消费检索回来的节点，记忆与代理消费合成结果，评测器消费整条链路的产物。反过来从代理或工作流入口读，会不断跳到尚未认识的基元与存储结构里，追上下文的成本很高。遇到再导出壳文件（`workflow/`、`instrumentation/`）时，按口径对照表 #6、#7 直接跳到实体包，不要在壳文件里停留；遇到目录名与组成不一致（查询引擎在顶层 `query_engine/` 而不在 `indices/query/`），以 `docs/source_map.md` 的锚点为准。

### 两条轨道的运行手册

工程内配套：`mini_llamaindex/` 22 个 `.py` 共 4605 行，顶层 `__all__` 导出 101 个名字，零第三方依赖；`demos/` 34 个 `.py` 共 4406 行（32 个案例 + `run_all.py` + `_support.py`）；`outputs/expected/` 32 份快照共 997 行，单份最大 53 行；`tests/` 10 个 unittest 文件，本机默认解释器下 `Ran 310 tests ... OK (skipped=6)`，6 条是真实侧对照用例、在缺 `.venv` 时跳过，换 `.venv` 解释器则真跑。

五条常用命令（工程根目录 PowerShell）：

```powershell
# 1) 跑单个案例并与快照比对（参数为案例名片段，如 prelude_01）
python demos\run_all.py --check prelude_01
# 2) 全量 32 个案例与快照比对，任何不一致返回非 0
python demos\run_all.py --check
# 3) 单元测试
python -m unittest discover -s tests -t .
# 4) 校验讲义源码 include 区间（≤70 行、行号不越界）
python word\check_includes.py
# 5) 构建 Word 讲义（需要真实源码副本 _refs\llama_index）
python word\build_word.py
```

`demos/_support.py` 负责运行环境：真实侧解释器缺失时自动切到 `.venv\Scripts\python.exe`；离线模型包括 `DeterministicEmbedding`（真实侧）/ `MockEmbedding`（mini 侧）共用哈希袋词向量算法，`ScriptedLLM` / `ScriptedFunctionCallingLLM` 按规则回话不发请求；输出归一化把绝对路径与随机 UUID 替换成占位符，保证快照字节级可复现。

贯穿案例的语料 `COST_CORPUS`（`_support.py` 第 317–324 行）是六篇围绕车型成本工程的虚构小文档，检索与综合案例都用它：

| id | 类别 | 内容要点 |
|---|---|---|
| `d_harness` | 线束 | 铜价每涨 10%，低压线束单价约涨 4%–6%，按季度调价 |
| `d_alum` | 材料 | 铝合金冲压件比钢板件轻约 30%，单价高约 20%，看轻量化收益 |
| `d_bom` | BOM | 电子电器占整车 BOM 提升到 35%，域控制器与传感器是主要增量 |
| `d_quote` | 报价 | 报价差异来自良率假设与年降条款，比价前先对齐料号、税费与年降 |
| `d_pred` | 预测 | 碳酸锂回落后动力电池包季度成本预测下调 8% |
| `d_logi` | 物流 | 可循环包装使单件包装成本降 0.35 元，返空运费另算 |

这六篇虚构文档会在后续检索、过滤、重排、合成、记忆与综合案例里反复复用：短文本便于人工核对每个节点的归属，类别字段 `cat` 供元数据过滤案例使用，不同文档的措辞差异便于观察向量相似度排序。后续章节出现「同一语料」「同一份快照」时，指的都是这六篇；读到具体案例时可以回到 `_support.py` 第 317–324 行核对原文，不要凭印象补数字。

全局依赖注入走 `Settings`。真实侧 `settings.py` 共 291 行，末尾第 291 行 `Settings = _Settings()` 是全局单例；`llm`、`embed_model` 是惰性属性，未配置时解析到 `default`（真实侧落到 OpenAI，需要 key），另有 callback_manager、prompt_helper、tokenizer 等一整套配置。mini 侧 `settings.py` 共 54 行，只保留 llm、embed_model、node_parser、transformations、chunk_size、chunk_overlap 六个字段；未配置时 `resolve_llm()` / `resolve_embed_model()` 直接抛 `ValueError`，强制显式注入离线模型。mini 全文如下，读后面章节前先认下这张最小配置表：

**`mini_llamaindex/settings.py · 第 1–54 行`（mini 内核）**

```python
"""组成 3 · 全局依赖注入（Settings 单例）。

对应真实源码：``llama-index-core/llama_index/core/settings.py``（``_Settings`` / 全局单例 ``Settings``）。

mini 版说明：
- 真实 ``Settings`` 是 dataclass，带 ``ServiceContext`` 兼容壳、callback_manager、
  prompt_helper 等一整套惰性解析；本模块只保留 llm / embed_model / node_parser /
  transformations / chunk_size / chunk_overlap 六个字段与三个 resolve 方法。
- 真实侧未配置时会 ``resolve_llm("default")`` 落到 OpenAI；mini 不内置任何模型，
  未配置即抛 ``ValueError``，强制显式注入离线模型。
"""
from __future__ import annotations

from .embeddings import BaseEmbedding
from .llms import LLM
from .splitters import SentenceSplitter


class _Settings:
    """全局配置（教学内核内单例）。"""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """恢复默认空配置（真实：构造时的惰性初值口径）。"""
        self.llm: LLM | None = None
        self.embed_model: BaseEmbedding | None = None
        self.node_parser: object | None = None
        self.transformations: list | None = None
        self.chunk_size = 1024
        self.chunk_overlap = 20

    def resolve_llm(self) -> LLM:
        if self.llm is None:
            raise ValueError("mini 不内置任何模型：请先设置 Settings.llm")
        return self.llm

    def resolve_embed_model(self) -> BaseEmbedding:
        if self.embed_model is None:
            raise ValueError("mini 不内置任何模型：请先设置 Settings.embed_model")
        return self.embed_model

    def resolve_node_parser(self) -> SentenceSplitter:
        """未显式配置节点解析器时，返回默认 ``SentenceSplitter``。"""
        if self.node_parser is None:
            return SentenceSplitter(
                chunk_size=self.chunk_size, chunk_overlap=self.chunk_overlap
            )
        return self.node_parser


# 全局单例（真实：settings.py 末尾 ``Settings = _Settings()``）
Settings = _Settings()
```

### 口径三条

1）**公司重心与开源工具集分开看**。2026 年 LlamaIndex 公司的商业重心转向云端文档解析服务 LlamaParse / LlamaCloud；开源 `llama-index-core` 仍是开放的工具集与抽象层，数据基元、索引、检索、合成、代理、Workflow 都可完全 offline 使用。本教程不依赖 LlamaParse 云服务，也不依赖任何付费 API；涉及解析质量、版面还原这类云端卖点时，只讲它在流水线中的位置，不当作依赖。

2）**版本口径以锁定源码为准**。引用路径写 `llama-index-core/llama_index/core/...`；凡涉及版本号、类名、方法名，以 `_refs/llama_index` 本地副本的锁定 commit 为准，不引用 PyPI 包的旧版本行为。

3）**文档与源码冲突时两写**。官方文档或旧教程与锁定源码不一致处，讲义写成「文档口径：…；锁定源码口径：…（文件:行号）」，并在 `docs/source_map.md` 口径对照表登记；已核实的十三条包括 `CustomLLM` 抽象方法名、`TextNode` 不在顶层导出、`index.index_store` 属性不存在、`SimpleIndexStore` 无 `index_structs_by_id`、`BaseEmbedding` 位置、workflow/instrumentation 为再导出壳、`AgentWorkflow` 类名、`MockEmbedding` 为常量向量等。mini 与真实的行为差异只写 `docs/mini_deltas.md` 登记过的条目；已对齐项（RRF、relative_score、摄取去重、simple/refine/accumulate/compact 四模式调用次数等）不再说成差异；tree_summarize 调用次数两侧不同（真实 repack 后 1 次 vs mini 配对 3 次），属未对齐项。

# 第一篇 数据基元与摄取（组成 1–2）

本篇进入整条 RAG 链路的最上游：文档以什么数据结构进入框架（组成 1 · 数据基元 Schema），又经过哪些加载器、切分器与管线被加工成可检索的节点（组成 2 · 摄取与切分 Ingestion）。第 1 章先给全景定位，把 LlamaIndex 在 2026 年的产品口径、开源包结构、12 组成划分与两条轨道的可比性讲清；第 2 章拆解 `Document` / `Node` / `TextNode` / `NodeRelationship` / `NodeWithScore` / `QueryBundle` 这几个贯穿全书的基元字段；第 3 章讲 metadata 字段如何参与 embedding、LLM prompt 与过滤器，以及 `MetadataFilter` / `MetadataFilters` 的组合语义；第 4 章讲 Reader 抽象契约与 `SimpleDirectoryReader`、`StringIterableReader` 的 doc id 来源；第 5 章讲 `SentenceSplitter` 切块、节点血缘挂接与 `IngestionPipeline` 的去重、缓存与 docstore 策略。

本篇真实侧基线仍是 `llama-index-core 0.14.27`（仓库 main commit `84453fa`，本地源码安装，实测 `llama_index.core.__version__ == "0.14.27"`；PyPI 最新发布为 0.14.26），mini 侧对应 `mini_llamaindex` 同名模块；案例脚本在 `demos\`，确定性输出固化在 `outputs\expected\`，讲义里出现的每个条数、长度、调用次数都能在快照里逐字对上。

## 第 1 章 全景：LlamaIndex 的定位、12 组成与两条轨道

### 一、本章目标与前置

本章目标：

1）讲清 LlamaIndex 在 2026 年的产品口径与开源边界：公司商业重心转向云端文档解析 LlamaParse / LlamaCloud，但开源 `llama-index-core` 仍是完整开放的工具集，本教程不依赖任何付费 API，断网可跑。
2）建立全书的组织坐标：按 RAG 十二组成而非仓库 module 名理解框架，记住每个组成对应的真实源码目录、mini 模块与章节区间。
3）用实测事实锚定真实侧的版本与导出口径：`__version__`、顶层 `__all__` 44 个名字、`TextNode` 不在顶层导出、`Workflow` 实体在独立包、`FunctionAgent` / `ReActAgent` 的真实模块路径。
4）讲清两条轨道为什么可比：同一语料、同一哈希袋词向量（md5 袋词 + L2 归一化 + 4 位小数）、同一余弦公式，两侧检索分数一致到 4 位小数；模块命名口径不同不影响组成层对齐。

前置：第零篇 0.1（一次查询背后的十二个动作）、0.2（最小骨架）、0.3（三库心智模型）。对应案例 `demo_01_twelve_components.py`，快照 `outputs\expected\demo_01_twelve_components.txt`。本章属全景章，不单独占组成编号。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 数据基元 | Schema | 框架内一切可检索对象的类型定义，真实集中在 `llama_index/core/schema.py`，mini 对应 `mini_llamaindex/schema.py`；本篇组成 1 |
| 摄取与切分 | Ingestion | 加载器、节点解析器与摄取管线的统称，真实在 `readers/`、`node_parser/`、`ingestion/`，mini 在 `readers.py`、`splitters.py`、`ingestion.py`；本篇组成 2 |
| 顶层导出名单 | `__all__` | `llama_index.core` 顶层 `__all__` 实测 44 个名字（`core/__init__.py:93-L140`）；`TextNode` 不在其中，须 `from llama_index.core.schema import TextNode` |
| 两条轨道 | real vs mini | 真实侧 `llama-index-core 0.14.27` + 离线脚本化模型；mini 侧 `mini_llamaindex`（22 个文件、21 个业务模块，零第三方依赖）；按 12 组成一一对照 |
| 哈希袋词向量 | hashed bag-of-words embedding | 真实侧 `demos/_support.py` 的 `DeterministicEmbedding(16)` 与 mini `MockEmbedding(16)` 逐位一致：md5 袋词计数、L2 归一化、round 4；是两侧分数可比的算法基础 |
| 工作流壳与真身 | workflow shell vs engine | `llama_index/core/workflow/*.py` 多为 1 行再导出，引擎实体在独立包 `llama-index-workflows`（顶层模块名 `workflows`）；快照实测 `Workflow.__module__ == "workflows.workflow"` |
| LlamaParse / LlamaCloud | — | 公司侧云端文档解析与数据接入服务；本教程不安装、不调用，凡版面还原类卖点只标注其产品位置，不作为运行依赖 |

### 三、真实源码逐段讲解

先看真实侧顶层导出名单。真实侧所有可从 `llama_index.core` 直接 `import` 的符号都列在 `core/__init__.py` 的 `__all__` 里，这份名单同时决定了文档示例里哪些写法是合法的。

**`llama-index-core/llama_index/core/__init__.py · 第 93–140 行`（真实源码）**

```python
__all__ = [
    "StorageContext",
    "ServiceContext",
    "ComposableGraph",
    # indices
    "SummaryIndex",
    "VectorStoreIndex",
    "SimpleKeywordTableIndex",
    "KeywordTableIndex",
    "RAKEKeywordTableIndex",
    "TreeIndex",
    "DocumentSummaryIndex",
    "KnowledgeGraphIndex",
    "PropertyGraphIndex",
    # indices - legacy names
    "GPTKeywordTableIndex",
    "GPTSimpleKeywordTableIndex",
    "GPTRAKEKeywordTableIndex",
    "GPTListIndex",
    "ListIndex",
    "GPTTreeIndex",
    "GPTVectorStoreIndex",
    "GPTDocumentSummaryIndex",
    "Prompt",
    "PromptTemplate",
    "BasePromptTemplate",
    "ChatPromptTemplate",
    "SelectorPromptTemplate",
    "Response",
    "Document",
    "SimpleDirectoryReader",
    "MockEmbedding",
    "SQLDatabase",
    "SQLDocumentContextBuilder",
    "SQLContextBuilder",
    "PromptHelper",
    "IndexStructType",
    "load_graph_from_storage",
    "load_index_from_storage",
    "load_indices_from_storage",
    "QueryBundle",
    "get_response_synthesizer",
    "set_global_service_context",
    "set_global_handler",
    "set_global_tokenizer",
    "get_tokenizer",
    "Settings",
]
```

这份名单共 44 个名字（快照第 20 行 `core.__all__ 名字数: 44`），覆盖索引类（`SummaryIndex`、`VectorStoreIndex`、`KeywordTableIndex` 等）、模板与提示词、`Response`、`Document`、`SimpleDirectoryReader`、`MockEmbedding`、`QueryBundle`、`Settings` 等。注意名单里有 `Document`（L122）和 `QueryBundle`（L133），**没有 `TextNode`**——快照第 19 行实测 `TextNode 在 core.__all__ 中: False`，第 24 行给出真实导入路径 `llama_index.core.schema`。这是一条典型的「文档口径与源码口径容易打架」的位置：旧教程常写 `from llama_index.core import TextNode`，锁定源码口径是必须从 `llama_index.core.schema` 导入（`schema.py:765`）。名单里还保留了大量 `GPT` 前缀的历史别名（`GPTListIndex`、`GPTVectorStoreIndex` 等），它们是向后兼容层，不是新 API。

再看版本口径。真实侧 `__version__` 由 `importlib.metadata.version("llama-index-core")` 从已安装包元数据读出；锁定源码副本里 `pyproject.toml` 声明的版本如下。

**`llama-index-core/pyproject.toml · 第 37–42 行`（真实源码）**

```toml
version = "0.14.27"
description = "Interface between LLMs and your data"
authors = [{name = "Jerry Liu", email = "jerry@llamaindex.ai"}]
requires-python = ">=3.11,<4.0"
readme = "README.md"
license = "MIT"
```

`pyproject.toml:37` 写 `version = "0.14.27"`，`requires-python = ">=3.11,<4.0"`，`license = "MIT"`。口径说明：PyPI 上最新发布是 0.14.26，0.14.27 是 main 上尚未发布到 PyPI 的版本；真实侧用仓库源码安装，快照第 18 行实测 `llama_index.core.__version__: 0.14.27`。本教程凡引用版本号，一律以源码安装后的实测 `__version__` 为准，不套用 PyPI 版本号。

mini 侧的顶层导出对照如下。mini 的 `__init__.py` 只做再导出，公开符号集中在 `__all__`。

**`mini_llamaindex/__init__.py · 第 167–211 行`（mini 内核）**

```python
__all__ = [
    # 1 schema
    "Document", "TextNode", "Node", "BaseNode", "NodeRelationship", "RelatedNodeInfo",
    "NodeWithScore", "QueryBundle",
    # 2 prompts
    "PromptTemplate",
    # 3 llms
    "ChatMessage", "CompletionResponse", "ChatResponse", "LLM", "ScriptedLLM", "MockLLM",
    "count_tokens",
    # 4 embeddings
    "BaseEmbedding", "MockEmbedding", "hashed_embedding", "cosine_similarity",
    # 5 settings
    "Settings",
    # 6 readers
    "BaseReader", "StringIterableReader", "SimpleDirectoryReader",
    # 7 splitters
    "SentenceSplitter", "SentenceWindowNodeParser", "HierarchicalNodeParser",
    "get_leaf_nodes",
    # 8 ingestion + stores + indices
    "IngestionPipeline", "IngestionCache", "DocstoreStrategy",
    "MetadataFilter", "MetadataFilters", "FilterOperator",
    "SimpleKVStore", "SimpleDocumentStore", "SimpleIndexStore", "SimpleVectorStore",
    "StorageContext",
    "IndexDict", "VectorStoreIndex", "SummaryIndex", "KeywordTableIndex",
    # 9 retrievers
    "BaseRetriever", "VectorIndexRetriever", "SummaryIndexRetriever",
    "KeywordTableRetriever", "RouterRetriever", "LLMSingleSelector",
    "QueryFusionRetriever", "AutoMergingRetriever", "RecursiveRetriever",
    # 10 postprocessors
    "BaseNodePostprocessor", "SimilarityPostprocessor", "KeywordNodePostprocessor",
    "MetadataReplacementPostProcessor", "LLMRerank", "apply_postprocessors",
    # 11 query + synthesize
    "BaseQueryTransform", "HyDEQueryTransform", "TransformQueryEngine",
    "SubQuestionQueryEngine", "Response", "PromptHelper", "get_response_synthesizer",
    "RetrieverQueryEngine",
    # 12 memory / chat_engine / tools / workflow / agents / observability / evaluation
    "ChatMemoryBuffer", "ChatSummaryMemoryBuffer", "SimpleComposableMemory", "SimpleChatStore",
    "BaseChatEngine", "SimpleChatEngine", "CondenseQuestionChatEngine", "ContextChatEngine",
    "ToolMetadata", "ToolOutput", "BaseTool", "FunctionTool", "QueryEngineTool", "RetrieverTool",
    "Event", "StartEvent", "StopEvent", "Context", "Workflow", "WorkflowRuntimeError", "step",
    "ReActAgent", "ReActOutputParser", "FunctionAgent", "AgentWorkflow", "ScriptedFunctionLLM",
    "Span", "EventHandler", "Dispatcher", "get_dispatcher", "reset_dispatcher",
    "InMemorySpanHandler",
    "FaithfulnessEvaluator", "RelevancyEvaluator", "RetrieverEvaluator",
]
```

与真实侧相反，mini 把 `TextNode` 放进了顶层导出（L169），所以 mini 侧可以直接 `from mini_llamaindex import TextNode`；快照第 35 行的断言 2 正是区分这一口径：真实侧 `TextNode` 不在顶层 `__all__`，mini 侧由顶层导出。mini 的 `__all__` 按 12 组成分组注释（schema / prompts / llms / embeddings / settings / readers / splitters / ingestion+stores+indices / retrievers / postprocessors / query+synthesize / memory 之后），分组顺序与本书篇章一致。

案例里的 12 组成对照表来自脚本常量，便于与本篇及后续各章的章节映射互查。

**`demos/demo_01_twelve_components.py · 第 37–50 行`（mini 内核）**

```python
COMPONENTS = [
    ("1", "数据基元 Schema", "schema.py", "schema / prompts", "2-3"),
    ("2", "摄取与切分 Ingestion", "readers/、node_parser/、ingestion/", "readers / splitters / ingestion", "4-5"),
    ("3", "向量化 Embedding", "embeddings/、settings.py", "embeddings / settings", "6-7"),
    ("4", "索引编制 Indexing", "indices/", "indices", "8-9"),
    ("5", "存储与持久化 Storage", "storage/、vector_stores/", "stores", "10-11"),
    ("6", "检索 Retrieval", "base/base_retriever.py、indices/vector_store/", "retrievers", "12"),
    ("7", "查询变换 Query Transformation", "indices/query/query_transform/", "query", "13-14"),
    ("8", "后处理与重排 Postprocessing", "postprocessor/", "postprocessors", "15-16"),
    ("9", "回答合成 Synthesis", "response_synthesizers/、prompts/", "synthesize", "18-20"),
    ("10", "对话与记忆 Chat & Memory", "memory/、chat_engine/", "memory / chat_engine", "21-22"),
    ("11", "工具与代理 Tools & Agents", "tools/、agent/", "tools / agents", "23-25、27"),
    ("12", "工作流/可观测/评测", "workflow/、instrumentation/、evaluation/", "workflow / observability / evaluation", "26、28"),
]
```

按查询链路把 12 组成串一遍：组成 1 数据基元定义节点与查询包；组成 2 摄取与切分把文档变成节点；组成 3 向量化把节点文本变成向量；组成 4 索引编制把节点与向量组织成可检索结构；组成 5 存储与持久化负责三库落盘；组成 6 检索按查询召回候选；组成 7 查询变换改写问题或拆分子问题；组成 8 后处理与重排筛掉低相关、扩展窗口；组成 9 回答合成把候选节点拼成答案；组成 10 对话与记忆管理多轮上下文；组成 11 工具与代理让模型调用外部能力；组成 12 工作流、可观测与评测负责编排、埋点与指标。后续每一章都能落回这条链路的某一环，面试被追问「讲一下 RAG 完整链路」时，按这十二个环节顺序展开即可。

真实侧包体量与目录分布（锁定 commit 实测，`docs/source_map.md` 第 0 节）：`llama-index-core` 共 480 个 `.py`，其中 `indices/` 90 个、`query_engine/` 21 个、`retrievers/` 6 个、`response_synthesizers/` 16 个、`node_parser/` 25 个、`ingestion/` 7 个、`storage/` 20 个、`agent/` 18 个、`evaluation/` 18 个；`workflow/` 与 `instrumentation/` 目录下多数文件只有 1 行再导出。`llama-index-integrations/` 下各向量库、LLM、加载器子包本教程不安装、不依赖。阅读顺序建议：先按本篇组成 1–2 读 schema 与摄取，再向检索、合成、代理方向扩；遇到 `workflow/`、`instrumentation/` 的壳文件，先看它 re-export 了哪个真身包，不要在壳目录里找引擎实现。

运行时依赖口径（实测 `pip show`）：`llama-index-workflows 2.26.1`、`llama-index-instrumentation 0.6.0`、`pydantic 2.14.4`、`sqlalchemy 2.1.10`。版本边界上还要注意：`ServiceContext` 在 0.14.x 是已废弃占位壳——`__init__`、`from_defaults`、`set_global_service_context` 调用即抛 `ValueError`（`service_context.py:13-L19/21-L38/41-L47`），并不保留可工作的旧行为，新代码用 `Settings` 全局注入；旧教程里的 `GPT*` 索引类名只是向后兼容别名。

包分层上，真实侧把框架拆成 `core` 与 `integrations` 两层：核心契约、基元、索引、检索、合成、代理骨架都在 core；具体向量库、外部 LLM、文档解析器作为独立集成包按需安装。这样拆包的取舍是：core 保持小而稳，接入新数据源不用改动核心；代价是集成版本要与 core 版本对齐，缺包时对应的 Reader 或 VectorStore 才会报错。`Workflow` 与 `Instrumentation` 更进一步拆成独立依赖包，core 目录下只留再导出壳，目的是把事件编排与观测埋点的演进节奏和核心 schema 解耦。mini 侧没有这层分包，全部实现压在 22 个 `.py` 内，代价是缺少抽象隔离，收益是零第三方依赖、可单文件通读；两条轨道在这一层的差异属于工程组织方式，不是算法差异。

十二个组成之间有几处边界最容易在面试里被问混。组成 3 向量化只负责把文本映射成向量，不负责存储与检索；组成 4 索引编制才决定节点与向量怎么组织。组成 6 检索器只召回节点与分数，组成 9 回答合成才把候选节点送进 LLM；查询引擎是检索器加上合成器的编排外壳，本身不重复实现检索或生成。组成 11 工具与代理里，工具是给模型调用的外部能力包装，代理是在循环里决策下一步调哪个工具；工作流（组成 12）则是把多步骤编排成显式事件流转。读后续章节时先判断一段代码属于哪一环，再看它和上下游怎么交接，比按文件名归类更可靠。

工程对照时还要注意 core 内目录与组成是多对一关系：一个组成可能跨多个目录，一个目录也可能服务多个组成，不要把目录名当成组成名。快照第 36 行把模块命名差异单列为已知差异，正是为了提醒读者：真实侧代理被拆到 `agent/workflow/` 子包、工作流实体在独立包，mini 合并进 `agents.py`，这些都不影响组成 11、12 的职责划分。后续章节对照真实与 mini 时，先在组成层确认是同一个契约，再看具体实现走了哪条模块路径。

两条轨道的对齐约定（`docs/mini_api.md` 第 23 节）：1）真实侧用 `demos/_support.py` 的 `DeterministicEmbedding(16)`、`ScriptedLLM`、`ScriptedFunctionCallingLLM`，mini 侧用 `MockEmbedding(16)`、`ScriptedLLM`、`ScriptedFunctionLLM`；2）同一语料、同一 embedding 维度、同一 chunk 参数，两侧 `NodeWithScore.score` 对齐到 4 位小数；3）打印时 uuid 之外的随机量由 `_support.normalize` 统一替换为 `<UUID>`；4）两侧 prompt 文本不要求逐字一致（真实侧 `messages_to_prompt` 包装不同），对照只比语义字段：答案文本、分数、节点数、LLM 调用次数、metadata 键、决策结果。

关于两条轨道的可比性，需要把「算法可比」与「模块命名可比」分开讲。算法层：两侧都用同一套哈希袋词向量，查询侧聚合、余弦相似度、4 位小数口径一致，因此同一语料、同一 chunk 参数下，两侧检索出的 `NodeWithScore.score` 可以对齐到 4 位小数（快照第 27、28 行两侧 LLM 调用次数都是 1，第 34 行断言 1 为 True）。模块命名层则存在明确口径差异：快照第 21 行实测 `Workflow.__module__: workflows.workflow`，即引擎在独立包 `llama-index-workflows`；第 22、23 行实测 `FunctionAgent` 位于 `llama_index.core.agent.workflow.function_agent`、`ReActAgent` 位于 `llama_index.core.agent.workflow.react_agent`；而 mini 侧把代理合并进 `mini_llamaindex.agents`（快照第 30、31 行）。快照第 36 行的已知差异已写明：模块命名口径不同，但 12 组成划分一一对应。面试时不要把「类所在的 Python 模块」当成「组成归属」——组成归属看它在 RAG 链路里承担的职责，模块路径只是实现组织方式。

### 四、动手验证

命令（工程根目录 PowerShell，真实侧自动走 `.venv`）：

```powershell
python demos\run_all.py --check demo_01
```

快照 `outputs\expected\demo_01_twelve_components.txt` 关键行：

1）版本与导出探测（第 18–24 行）：`llama_index.core.__version__: 0.14.27`；`TextNode 在 core.__all__ 中: False`；`core.__all__ 名字数: 44`；`Workflow.__module__: workflows.workflow`；`FunctionAgent.__module__: llama_index.core.agent.workflow.function_agent`；`ReActAgent.__module__: llama_index.core.agent.workflow.react_agent`；`TextNode 真实导入路径: llama_index.core.schema`。
2）两侧并排查询（第 27、28 行）：真实侧与 mini 侧 LLM 调用次数都是 1；第 29–31 行给出 mini 三个类的模块名 `mini_llamaindex.workflow`、`mini_llamaindex.agents`。
3）断言（第 34、35 行）：两侧 LLM 调用次数一致为 True；`TextNode` 导出口径区分断言为 True；第 36 行记录已知差异（Workflow 真身包、代理子包 vs mini 合并模块）。

预期—实测—排查的推理链：断言成立的前提是版本、导入层、确定性 embedding 三者同时满足。若第 18 行版本不是 0.14.27，先确认当前解释器是否指向 `.venv`、安装是否为源码安装，而不是先怀疑源码；若第 19 行 `TextNode` 导出口径与预期相反，先查 `core/__init__.py` 的 `__all__` 在你实际安装的版本里是否被改过；若两侧分数对不上，先核对 `_support.py` 里确定性 embedding 的维度、哈希口径与归一化方式是否被动过，再去看余弦公式。快照里所有机器相关的随机量（uuid、时间戳）都已由归一化函数替换成占位符，对照时不要拿这类字符串逐字比较；预期只比语义字段：答案文本、分数、节点数、调用次数、metadata 键与决策结果。

### 五、自测题与答案

1）机制题：为什么本教程说 `TextNode` 不能从 `llama_index.core` 顶层导入？合法导入写法是什么？
答：`llama_index/core/__init__.py:93-L140` 的顶层 `__all__` 共 44 个名字，其中只有 `Document`、`QueryBundle`，没有 `TextNode`；快照第 19 行实测 `TextNode 在 core.__all__ 中: False`。合法写法是 `from llama_index.core.schema import TextNode`（`schema.py:765`）。mini 侧相反，`TextNode` 在 `mini_llamaindex/__init__.py:169` 的顶层导出名单里。

2）机制题：快照实测 `Workflow.__module__ == "workflows.workflow"`，这说明 `llama_index/core/workflow/` 目录扮演什么角色？引擎实现在哪里？
答：`llama_index/core/workflow/*.py` 多为 1 行再导出（壳），引擎实体在独立包 `llama-index-workflows`，顶层模块名是 `workflows`，所以类的 `__module__` 是 `workflows.workflow` 而不是 `llama_index.core.workflow`。这一口径见 `docs/source_map.md` 对照表第 6 条；读源码时先看壳文件的 import 再追真身，不要在壳目录里找引擎实现。

3）失败现场排障：你按某篇旧教程写 `from llama_index.core import TextNode`，本地 `python` 直接报 `ImportError: cannot import name 'TextNode'`，但机器上 `llama_index.core` 可以正常导入。请判断错在哪一层、怎么修。
答：错在导出层，不在安装层：包能导入说明安装成功，报错只是 `TextNode` 不在顶层 `__all__`（`core/__init__.py:93-L140`，快照第 19 行 False）。修复：改成 `from llama_index.core.schema import TextNode`。若仍报错，再检查真实侧是否用了源码安装、版本是否为 0.14.27（快照第 18 行）。

4）面试追问：两条轨道为什么能对齐到 4 位小数？如果真实侧换成 OpenAI 的 `text-embedding-3-small`，这个对照还成立吗？
答：可比的前提是两侧 embedding 算法逐位一致——真实 `DeterministicEmbedding(16)` 与 mini `MockEmbedding(16)` 同为 md5 袋词计数、L2 归一化、round 4，余弦公式一致，所以同语料同参数下分数可对齐到 4 位小数（快照第 27、28 行两侧调用次数一致，第 34 行断言 True）。换成外部商用向量模型后，向量空间与归一化口径都变了，两侧分数不再逐位可比，只能比召回集合与排序趋势；这也是本教程真实侧刻意使用离线确定性 embedding、不接付费 API 的原因。

## 第 2 章 数据基元：Document / Node / 血缘关系

### 一、本章目标与前置

本章目标：

1）讲清真实侧节点类型的继承与字段契约：`BaseNode` 的 `id_`（`node_id` 别名）、`metadata`、`excluded_embed_metadata_keys`、`excluded_llm_metadata_keys`、`relationships`，以及 `get_content(mode)`、`as_related_node_info`、`hash` 三个方法/属性的口径。
2）讲清 `NodeRelationship` 五种关系（SOURCE / PREVIOUS / NEXT / PARENT / CHILD）与 `RelatedNodeInfo` 的字段，以及 `ref_doc_id`、`prev_node`、`next_node` 等快捷属性是怎么从血缘映射里取出来的。
3）对照真实与 mini 的口径差异：真实 hash 是 sha256（text + metadata）64 位 hex，mini 是 md5(text) 32 位 hex；真实 metadata 拼接用换行符，mini 用 `", "`；真实 `RelatedNodeInfo.node_type` 经枚举序列化，mini 直接存字符串。
4）认识检索结果封装 `NodeWithScore` 与查询载体 `QueryBundle` 的字段含义，为第 12 章检索器与第 14 章查询变换打基础。

前置：第 1 章 12 组成坐标；第零篇 0.3 三库与血缘心智模型。对应案例 `demo_02_schema_nodes.py`，快照 `outputs\expected\demo_02_schema_nodes.txt`。本章属组成 1（数据基元）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 节点基类 | BaseNode | 真实定义于 `schema.py:264`；字段含 `id_`（默认 `str(uuid.uuid4())`，36 字符带连字符）、`metadata: dict`、两条 excluded 键表、`relationships: dict`；mini 对应 `schema.py:93` |
| 文本节点 | TextNode | 真实 `schema.py:765`，`text` 默认 `""`，另有 `mimetype="text/plain"`、`start_char_idx`、`end_char_idx`；hash 为 sha256(text+metadata) 64 位 |
| 文档节点 | Document | 真实 `schema.py:1097`，继承 `Node`；构造期把 `doc_id` 迁入 `id_`、`extra_info` 迁入 `metadata`，属向后兼容口径 |
| 血缘关系 | NodeRelationship | 枚举五种：SOURCE="1"、PREVIOUS="2"、NEXT="3"、PARENT="4"、CHILD="5"（真实 `schema.py:207` 用 `auto()` 序号，混合 `str, Enum` 基类下运行期值也是字符串 '1'–'5'；mini `schema.py:24` 直接写字面量字符串，两侧运行期值类型一致） |
| 血缘信息 | RelatedNodeInfo | 字段 `node_id: str`、`node_type`、`metadata: dict`、`hash: Optional[str]`；真实 `schema.py:249`，node_type 经枚举序列化 |
| 内容模式 | MetadataMode | ALL / EMBED / LLM / NONE（`schema.py:242`）；决定 `get_content` / `get_metadata_str` 保留哪些 metadata 键 |
| 带分数节点 | NodeWithScore | `node: BaseNode` + `score: Optional[float]`（`schema.py:1035`）；`node_id` 是代理到节点的快捷属性；快照口径分数如 0.7123 |
| 查询包 | QueryBundle | `query_str: str`，真实另有 `custom_embedding_strs` 与 `embedding`（`schema.py:1449`）；mini 字段名直接为 `embedding_strs` |

### 三、真实源码逐段讲解

先看血缘枚举、内容模式与血缘信息结构。真实侧关系枚举与节点内容模式都集中在 `schema.py` 前部。

**`llama-index-core/llama_index/core/schema.py · 第 207–253 行`（真实源码）**

```python
class NodeRelationship(str, Enum):
    """
    Node relationships used in `BaseNode` class.

    Attributes:
        SOURCE: The node is the source document.
        PREVIOUS: The node is the previous node in the document.
        NEXT: The node is the next node in the document.
        PARENT: The node is the parent node in the document.
        CHILD: The node is a child node in the document.

    """

    SOURCE = auto()
    PREVIOUS = auto()
    NEXT = auto()
    PARENT = auto()
    CHILD = auto()


class ObjectType(str, Enum):
    TEXT = auto()
    IMAGE = auto()
    INDEX = auto()
    DOCUMENT = auto()
    MULTIMODAL = auto()


class Modality(str, Enum):
    TEXT = auto()
    IMAGE = auto()
    AUDIO = auto()
    VIDEO = auto()


class MetadataMode(str, Enum):
    ALL = "all"
    EMBED = "embed"
    LLM = "llm"
    NONE = "none"


class RelatedNodeInfo(BaseComponent):
    node_id: str
    node_type: Annotated[ObjectType, EnumNameSerializer] | str | None = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    hash: Optional[str] = None
```

`NodeRelationship`（L207）用 `auto()` 生成序号，五种关系分别是 SOURCE（源文档）、PREVIOUS（同文档前驱）、NEXT（同文档后继）、PARENT（父节点）、CHILD（子节点，可一对多）。`MetadataMode`（L242）四个取值：`ALL` 保留全部 metadata，`EMBED` 供 embedding 用，`LLM` 供提示词用，`NONE` 不带 metadata。`RelatedNodeInfo`（L249）只存定位所需的四样东西：`node_id`、`node_type`、`metadata`、`hash`——不存节点正文，这样血缘图可以轻量地在节点间引用。注意 L251 的 `node_type` 带 `EnumNameSerializer`，序列化时枚举名而非原始值；mini 侧 `node_type` 直接存类名字符串（`mini_llamaindex/schema.py:43`），这是快照第 46 行记录的已知差异之一。

再看 `BaseNode` 的字段层。真实侧节点是 pydantic 模型，字段带校验与默认工厂。

**`llama-index-core/llama_index/core/schema.py · 第 275–301 行`（真实源码）**

```python
    id_: str = Field(
        default_factory=lambda: str(uuid.uuid4()), description="Unique ID of the node."
    )
    embedding: Optional[List[float]] = Field(
        default=None, description="Embedding of the node."
    )

    """"
    metadata fields
    - injected as part of the text shown to LLMs as context
    - injected as part of the text for generating embeddings
    - used by vector DBs for metadata filtering

    """
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="A flat dictionary of metadata fields",
        alias="extra_info",
    )
    excluded_embed_metadata_keys: List[str] = Field(
        default_factory=list,
        description="Metadata keys that are excluded from text for the embed model.",
    )
    excluded_llm_metadata_keys: List[str] = Field(
        default_factory=list,
        description="Metadata keys that are excluded from text for the LLM.",
    )
```

`id_`（L275-L277）的 `default_factory` 是 `str(uuid.uuid4())`：不指定 id 时，节点在构造瞬间得到一个 uuid4 字符串，实测长度 36、含连字符（快照第 10、11 行）。`metadata`（L289-L293）是扁平字典，别名为 `extra_info`，旧代码传 `extra_info` 会被兼容迁入。`excluded_embed_metadata_keys`（L294-L297）与 `excluded_llm_metadata_keys`（L298-L301）是两张排除表：只在对应模式下生效，embed 表不影响 LLM 提示词，反之亦然。`relationships`（L302-L308）是血缘映射，键为 `NodeRelationship`，值可以是单条 `RelatedNodeInfo` 或其列表（CHILD 一对多）。

字段默认值的取舍上，真实侧 `metadata`、`relationships`、两张 excluded 表都用 `default_factory=dict` / `list`，而不是直接写空字典或空列表：pydantic 模型里可变对象若作为类级默认值被多个实例共享，后续某一节点修改字典就会污染其他节点，工厂每次构造新实例才能避免这种串扰。`id_` 用 `default_factory` 调 uuid4，同样是为了让每个实例拿到不同 id。`node_id` 不是独立字段，而是代理到 `id_` 的可读写属性（`schema.py:383-L388`）：外部代码习惯写 `node_id`，内部存储用 `id_`，两者始终同值；mini 直接在构造期把 `node_id` 与 `doc_id` 归一到同一个实例属性，没有这层 property 代理。

metadata 如何按模式过滤、拼成字符串，在 `get_metadata_str`。

**`llama-index-core/llama_index/core/schema.py · 第 337–358 行`（真实源码）**

```python
    def get_metadata_str(self, mode: MetadataMode = MetadataMode.ALL) -> str:
        """Metadata info string."""
        if mode == MetadataMode.NONE:
            return ""

        usable_metadata_keys = set(self.metadata.keys())
        if mode == MetadataMode.LLM:
            for key in self.excluded_llm_metadata_keys:
                if key in usable_metadata_keys:
                    usable_metadata_keys.remove(key)
        elif mode == MetadataMode.EMBED:
            for key in self.excluded_embed_metadata_keys:
                if key in usable_metadata_keys:
                    usable_metadata_keys.remove(key)

        return self.metadata_separator.join(
            [
                self.metadata_template.format(key=key, value=str(value))
                for key, value in self.metadata.items()
                if key in usable_metadata_keys
            ]
        )
```

`get_metadata_str`（L337）先处理 NONE 模式直接返回空串；LLM 模式从可用键集合里剔除 `excluded_llm_metadata_keys`，EMBED 模式剔除 `excluded_embed_metadata_keys`；最后用 `metadata_separator`（默认 `"\n"`，L316-L320）把 `metadata_template` 格式化后的 `key: value` 逐项连接。快照第 6 行 ALL 模式输出 `'cat: 线束\nyear: 2026\n\n线束单价随铜价上涨'`，第 7、8 行 EMBED / LLM 模式都剔除了 `year`，只剩 `cat: 线束`；第 9 行 NONE 模式只留正文。mini 对照见本章后段：mini 用 `", "` 连接（`mini_llamaindex/schema.py:182`），所以快照第 25 行 ALL 模式是 `'cat: 线束, year: 2026\n\n...'`。

`TextNode` 的字段与 hash 口径如下。

**`llama-index-core/llama_index/core/schema.py · 第 778–803 行`（真实源码）**

```python
    text: str = Field(default="", description="Text content of the node.")
    mimetype: str = Field(
        default="text/plain", description="MIME type of the node content."
    )
    start_char_idx: Optional[int] = Field(
        default=None, description="Start char index of the node."
    )
    end_char_idx: Optional[int] = Field(
        default=None, description="End char index of the node."
    )
    text_template: str = Field(
        default=DEFAULT_TEXT_NODE_TMPL,
        description=(
            "Template for how text is formatted, with {content} and "
            "{metadata_str} placeholders."
        ),
    )

    @classmethod
    def class_name(cls) -> str:
        return "TextNode"

    @property
    def hash(self) -> str:
        doc_identity = str(self.text) + str(self.metadata)
        return str(sha256(doc_identity.encode("utf-8", "surrogatepass")).hexdigest())
```

`TextNode`（L778 起）携带 `text`、`mimetype`、`start_char_idx`、`end_char_idx` 与文本模板；L801-L803 的 `hash` 把 `str(self.text) + str(self.metadata)` 拼接后做 sha256，返回 64 位 hex。快照第 4 行实测真实文档 hash 长度 64，第 5 行前 12 位 `98e96adda52c`；第 12 行 TextNode hash 同样 64 位。设计取舍上，hash 参与 metadata 是为了让「正文相同但分类标签不同」的节点得到不同哈希，便于摄取管线按内容识别变更；代价是 metadata 里的非确定字段（如时间戳）会让 hash 不稳定，这一点在第 3 章过滤与第 5 章去重里还要用到。

真实侧类型继承需要单独说清：`BaseNode` 之下有两条并行分支——`Node`（`schema.py:638`，容器化 `text_resource` / `image_resource` / `audio_resource` / `video_resource`）与 `TextNode`（`schema.py:765`，纯文本）；`Document`（`schema.py:1097`）继承 `Node`。构造期兼容逻辑在 `Document.__init__`（L1104-L1126）：`doc_id` 迁入 `id_`，`extra_info` 迁入 `metadata`。mini 侧链路更短：`BaseNode → TextNode → Node → Document`（`mini_llamaindex/schema.py:248/256/264`），`Document` 没有独立 `doc_metadata`、`ref_doc_info` 等字段，统一复用 `node_id` 与 `metadata`（`mini_llamaindex/schema.py:267-L268` 注释）。

`Document` 的兼容逻辑要特别注意：`doc_id` 与 `extra_info` 是旧版别名，构造期在 `__init__` 里先 `pop` 出来再迁入 `id_` / `metadata`；如果同时传了旧别名和新字段，源码只打一条 deprecation 警告、以新字段为准，不会抛错（`schema.py:1112-L1126`）。这意味着读旧代码时看到 `Document(doc_id=..., extra_info=...)` 不必当成两个独立存储位置。真实侧 `Node` 容器化多模态资源后，纯文本节点走 `TextNode`，多模态容器走 `Node` 分支；mini 把两条分支压成一条 `BaseNode → TextNode → Node → Document`，没有 `MediaResource` 这层资源封装，图片、音频、视频在 mini 里暂不建模，这是两条轨道在类型层的明确边界。

`ObjectType`（`schema.py:227`）与 `Modality`（`schema.py:235`）枚举标注节点类型与模态；`RelatedNodeInfo.node_type` 经 `EnumNameSerializer` 序列化枚举名，这是快照第 16 行真实血缘信息带 `node_type`、mini 第 35 行直接存字符串的原因。`MediaResource`（`schema.py:507`）封装文本/图片/音频/视频资源及其自身 hash，`Node` 的四类 `*_resource` 字段都指向它。`get_content_blocks`（`schema.py:332`）把节点拆成内容块列表（metadata 块 + 文本块），供多模态合成器按块拼装；文本模板 `text_template` 用 `{content}` 与 `{metadata_str}` 两个占位符控制排版。序列化层上，真实 `BaseComponent`（`schema.py:81`）提供 `class_name()`、`model_dump`/`dict`、`to_json`/`from_json` 与状态存取方法，反序列化靠 `class_name` 选回子类；mini 用普通 `to_dict`/`from_dict` 复刻同一契约，`_CLASS_MAP`（`schema.py:276-L281`）维护类名字符串到子类的映射。

mini 基元的构造字段与内容方法对照如下。

**`mini_llamaindex/schema.py · 第 102–121 行`（mini 内核）**

```python
    def __init__(
        self,
        *,
        node_id: Optional[str] = None,
        doc_id: Optional[str] = None,
        text: str = "",
        metadata: Optional[dict] = None,
        relationships: Optional[dict] = None,
        excluded_embed_metadata_keys: Optional[list[str]] = None,
        excluded_llm_metadata_keys: Optional[list[str]] = None,
    ) -> None:
        # 对齐真实 Document：``doc_id`` 是 ``node_id`` 的别名，两者可任传其一
        self.node_id = node_id or doc_id or str(uuid4())
        self.text = text
        self.metadata = dict(metadata or {})
        self.relationships: dict[NodeRelationship, RelatedNodeInfo] = dict(
            relationships or {}
        )
        self.excluded_embed_metadata_keys = list(excluded_embed_metadata_keys or [])
        self.excluded_llm_metadata_keys = list(excluded_llm_metadata_keys or [])
```

mini `BaseNode.__init__`（L102）把 `node_id` 与 `doc_id` 视为别名：`self.node_id = node_id or doc_id or str(uuid4())`（L114）；`metadata` 复制成新字典，两张 excluded 表各自转列表。字段集合与真实对齐：`text`、`metadata`、`relationships`、`excluded_embed/llm_metadata_keys`。mini 没有 pydantic 校验层，字段合法性由调用方与测试保证——这是 mini 为零依赖付出的简化。

**`mini_llamaindex/schema.py · 第 164–210 行`（mini 内核）**

```python
    def get_metadata_str(self, mode: str = "all") -> str:
        """把 metadata 拼成 ``"k: v"`` 串，字段间用 ``", "`` 连接。

        mode:
        - ``"all"``：全部 metadata；
        - ``"embed"``：剔除 ``excluded_embed_metadata_keys``；
        - ``"llm"``：剔除 ``excluded_llm_metadata_keys``；
        - ``"none"``：返回空串。
        """
        if mode == "none":
            return ""

        usable = set(self.metadata.keys())
        if mode == "llm":
            usable -= set(self.excluded_llm_metadata_keys)
        elif mode == "embed":
            usable -= set(self.excluded_embed_metadata_keys)

        return ", ".join(
            f"{key}: {self.metadata[key]}" for key in self.metadata if key in usable
        )

    def get_content(self, metadata_mode: str = "all") -> str:
        """节点对外的完整文本。

        ``metadata_mode == "none"`` 时只返回 ``text``；否则元数据非空时返回
        ``f"{metadata_str}\\n\\n{text}"``，元数据为空时仍只返回 ``text``。
        """
        if metadata_mode == "none":
            return self.text
        metadata_str = self.get_metadata_str(mode=metadata_mode)
        if not metadata_str.strip():
            return self.text
        return f"{metadata_str}\n\n{self.text}"

    def as_related_node_info(self) -> RelatedNodeInfo:
        """把自身压缩成一条血缘信息（真实：同名方法）。"""
        return RelatedNodeInfo(
            node_id=self.node_id,
            node_type=self.class_name(),
            metadata=dict(self.metadata),
            hash=self.hash(),
        )

    def hash(self) -> str:
        """内容哈希：仅对 ``self.text`` 求 md5（与真实 ``BaseNode.hash`` 口径一致）。"""
        return hashlib.md5(self.text.encode("utf-8")).hexdigest()
```

mini `get_metadata_str`（L164）的模式语义与真实一致：`none` 空串、`llm` 剔除 LLM 排除键、`embed` 剔除 embed 排除键；差异在 L182 用 `", "` 连接。`get_content`（L186）在非 NONE 模式且 metadata 非空时拼成 `f"{metadata_str}\n\n{text}"`。`as_related_node_info`（L199）把自身压成 `RelatedNodeInfo`，`node_type` 取 `class_name()` 字符串；`hash()`（L208-L210）只对 `self.text` 求 md5，32 位 hex。快照第 23、31 行实测 mini hash 长度 32，第 35 行血缘信息键为 `['hash', 'metadata', 'node_id', 'node_type']`（比真实少 `class_name`，见快照第 16 行）。

检索结果封装 `NodeWithScore` 在真实侧 `schema.py:1035`：`node` 与 `score` 两字段，`node_id`（L1059）代理到 `self.node.node_id`，`get_score`（L1043）在 `score is None` 时返回 0.0；快照第 18、37 行两侧分数都是 0.7123，第 19、38 行节点 `node_id` 经归一化显示为 `<UUID>`。查询载体 `QueryBundle`（真实 `schema.py:1449`）以 `query_str` 为原始问题，`custom_embedding_strs` 为空时属性 `embedding_strs` 回退为 `[query_str]`（L1471-L1478）；mini 字段直接叫 `embedding_strs`，构造时空列表默认补成 `[query_str]`（`mini_llamaindex/schema.py:84-L87`）。

序列化往返的取舍上，真实 `BaseComponent` 靠 `class_name()` 把具体子类写进字典，反序列化时按类名选回对应类型；`RelatedNodeInfo` 不存正文，所以血缘引用在节点落盘后仍能通过 id 重建。mini 的 `_CLASS_MAP` 用类名字符串到子类的字典复刻这条链路，代价是新增节点类型时要在映射表里手工登记；真实侧靠 pydantic 模型的类型注册表，mini 靠手工映射。两条轨道序列化后的字段集合基本对齐，差异只在 `class_name` 是否出现在血缘信息键里（快照第 16、35 行）。

反向看，基元层的稳定字段是后续所有章节的公共语言：索引、检索、合成、代理都只依赖 `node_id`、`text`、`metadata`、血缘与 hash 这套字段，不关心读取器从哪种文件格式进来；这套契约隔离了上游数据源与下游算法，是框架可插拔的基础。

血缘快捷属性在真实 `Node` 类内：`prev_node`（`schema.py:407`）、`next_node`（L418）、`parent_node`（L429）、`child_nodes`（L440）、`ref_doc_id`（L451）都从 `relationships` 字典按 `NodeRelationship` 取条目，取不到返回 `None`；`child_nodes` 允许一对多，返回列表。五种关系里，SOURCE/PREVIOUS/NEXT 由切分器在切块时挂出，PARENT/CHILD 留给自动合并检索（第 16 章）做层级折叠：子块先被召回，再沿 PARENT 上溯到父块，把更完整的上下文送进合成器。`ref_doc_id` 读的是 SOURCE 条目的 `node_id`，用于在 docstore 里反查源文档。

`get_content` 的拼接顺序在两侧一致：先算 metadata 字符串，再按模式决定保留哪些键；非 NONE 且 metadata 非空时用双换行把 metadata 串与正文隔开。模板占位符缺省时，正文与 metadata 直接拼；若 metadata 值不可序列化，`str()` 兜底转字符串，不会在拼接阶段抛错。失败路径上，血缘关系字典里存的是 `RelatedNodeInfo` 而不是节点本体，序列化与反序列化都只搬 id、类型、metadata 与 hash；代码里若通过快捷属性拿到 `None`，先查对应关系键是否被挂过，而不是假设邻居一定存在。查询包 `QueryBundle` 除了 `query_str` 还可带已算好的 embedding 与自定义检索串；空 `embedding_strs` 回退为 `[query_str]`，保证下游总有一个可向量化的字符串。

### 四、动手验证

命令（工程根目录 PowerShell，真实侧自动走 `.venv`）：

```powershell
python demos\run_all.py --check demo_02
```

快照 `outputs\expected\demo_02_schema_nodes.txt` 关键行：

1）真实侧（第 3–19 行）：`doc.doc_id: d1`；hash 长度 64、前 12 位 `98e96adda52c`；四种 `get_content` 输出依次为 all 含 `cat/year`、embed/llm 仅含 `cat`、none 仅正文；TextNode 默认 node_id 长度 36、含连字符 True；`ref_doc_id: d1`、`prev_node.node_id: prev-1`、`next_node.node_id: next-1`；血缘信息键 `['class_name', 'hash', 'metadata', 'node_id', 'node_type']`；`NodeWithScore.score: 0.7123`。
2）mini 侧（第 22–38 行）：`doc.node_id: d1`；hash 长度 32、前 12 位 `73021f6aecae`；ALL 模式 metadata 用 `", "` 连接；node_id 长度 36、含连字符 True；血缘邻居与分数两侧一致；血缘信息键 `['hash', 'metadata', 'node_id', 'node_type']`。
3）断言（第 41–45 行）：SOURCE 血缘、PREVIOUS/NEXT 邻居、NodeWithScore 分数、NONE 模式正文、excluded 键在 embed/llm 剔除而 all 保留，五项两侧同语义断言均为 True；第 46 行记录已知差异（哈希算法与长度、分隔符、node_type 序列化口径）。

预期—实测—排查：先看四种内容模式的输出是否符合排除表语义，再比对两侧血缘与分数。若某节点 LLM 上下文里仍出现已排除的键，先确认排除键写进的是 `excluded_llm_metadata_keys` 而不是 embed 表；若 hash 每次运行都变，先检查 metadata 里是否混进了时间戳、序号这类易变值（真实 hash 含 metadata，见快照第 4、12 行口径）；若血缘快捷属性返回 `None`，先看关系键在 `relationships` 字典里是否存在。快照里真实 hash 64 位、mini 32 位本就不做逐字相等断言，对照时只比血缘邻居 id、分数与 NONE 模式正文，不要拿哈希值逐字比。

### 五、自测题与答案

1）机制题：`BaseNode` 默认 `node_id` 是怎么生成的？实测长什么样？
答：真实侧 `id_` 字段（`schema.py:275-L277`）`default_factory=lambda: str(uuid.uuid4())`，`node_id` 属性（L383-L388）代理到 `id_`；快照第 10、11 行实测默认 node_id 长度 36、含连字符，即 uuid4 的标准字符串形态。mini 侧 `schema.py:114` 同为 `str(uuid4())`。

2）机制题：`excluded_embed_metadata_keys` 与 `excluded_llm_metadata_keys` 各自在什么位置生效？两张表会不会互相影响？
答：两张表互不影响。`get_metadata_str`（真实 `schema.py:337-L358`）在 LLM 模式只剔除 `excluded_llm_metadata_keys`，在 EMBED 模式只剔除 `excluded_embed_metadata_keys`；ALL 模式两张表都不剔除，NONE 模式不保留任何 metadata。快照第 7、8 行 embed/llm 均剔除 `year`，第 6 行 all 保留 `year`；对应断言是第 45 行断言 5「excluded 键在 embed/llm 剔除、all 保留（两侧同语义）: True」（第 16、18 行是血缘信息键与分数，不是断言行）。

3）失败现场排障：你给节点设置了 `excluded_llm_metadata_keys=["year"]`，但合成阶段送进 LLM 的上下文里仍然出现了 `year`；检查发现 embedding 文本里也没有 `year`。请定位原因。
答：先核对模式：`excluded_llm_metadata_keys` 只在 LLM 模式生效，若拼装提示词时用的是 `get_content(MetadataMode.ALL)` 或自定义模板直接读 `metadata` 字典，排除表不会介入。合法路径是合成器取 `get_content("llm")`（快照第 8 行口径）；若仍出现，再查是否在节点构造后手动把 `year` 塞进了模板上下文。embedding 文本里没有 `year` 与 LLM 排除表无关，说明 embed 排除路径是通的。

4）面试追问：真实与 mini 的节点 hash 为什么不做逐字相等断言？设计上 hash 参与 metadata 有什么代价？
答：算法口径不同——真实 `TextNode.hash`（`schema.py:801-L803`）是 sha256(text+metadata) 64 位 hex，mini `hash()`（`mini_llamaindex/schema.py:208-L210`）是 md5(text) 32 位 hex，快照第 4/23 行长度 64 vs 32，第 46 行已声明哈希值不做相等断言。代价是：metadata 中若含易变字段（时间戳、批次号、动态排序权重），节点 hash 会随之变化，摄取去重时会被误判为新文档；所以进 metadata 的字段应尽量是稳定的业务标签（车型、零件类别、年份），易变状态不要放 metadata。

## 第 3 章 Metadata 与过滤：从字段到过滤器

### 一、本章目标与前置

本章目标：

1）讲清 `MetadataFilter` / `MetadataFilters` / `FilterOperator` / `FilterCondition` 的字段与位置：真实定义在 `vector_stores/types.py`，mini 对应 `stores.py`。
2）讲清 metadata 进入 embedding 文本与 LLM 提示词的两条路径（第 2 章 `get_metadata_str` 模式），以及 `exclude` 键如何在这两条路径上分别剔除字段。
3）讲清过滤组合语义：AND / OR 合并、缺字段判 False、GT/GTE/LT/LTE 走数字比较、非数字比较返回 False；嵌套 `MetadataFilters` 的处理。
4）对照真实与 mini 的算子集合差异：真实另有 ANY / ALL / TEXT_MATCH / TEXT_MATCH_INSENSITIVE / IS_EMPTY，mini 只实现 9 个算子；真实 `condition` 是枚举，mini 直接用字符串。

前置：第 2 章 `BaseNode` metadata、excluded 键表与 `MetadataMode`；第 1 章 12 组成。对应案例 `demo_03_metadata_filters.py`，快照 `outputs\expected\demo_03_metadata_filters.txt`。本章属组成 1（数据基元），过滤能力在组成 6 检索时被绑定使用。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 单条过滤器 | MetadataFilter | 真实 `vector_stores/types.py:94`；字段 `key: str`、`value`（StrictInt/Float/Str 或其列表）、`operator: FilterOperator`，默认 EQ |
| 过滤器组合 | MetadataFilters | 真实 `types.py:142`；`filters: List[Union[MetadataFilter, MetadataFilters]]` 可嵌套，`condition: FilterCondition` 默认 AND |
| 比较算子 | FilterOperator | 真实 `types.py:63`：EQ/GT/LT/NE/GTE/LTE/IN/NIN/ANY/ALL/TEXT_MATCH/TEXT_MATCH_INSENSITIVE/CONTAINS/IS_EMPTY；mini 仅 EQ/NE/GT/GTE/LT/LTE/IN/NIN/CONTAINS |
| 组合条件 | FilterCondition | 真实 `types.py:85`：AND="and"、OR="or"、NOT="not"；mini `condition` 用字符串 `"and"` / `"or"` |
| 排除键表 | excluded metadata keys | 节点上的 `excluded_embed_metadata_keys` / `excluded_llm_metadata_keys`，决定 metadata 不进 embedding 文本或 LLM 上下文，不影响向量库过滤 |
| 缺字段语义 | missing-field fallback | 节点 metadata 中不存在过滤器 `key` 时，该条过滤判 False（含 IN/NIN），快照第 6、12 行缺字段 `supplier` 命中为空 |
| 数字比较 | numeric comparison | GT/GTE/LT/LTE 先把两侧 coercion 成数字，任一转不动返回 False；mini `stores.py:65-L70` 的 `_coerce_number` |

### 三、真实源码逐段讲解

先看真实侧算子、组合条件与单条过滤器定义。过滤器结构虽服务向量库，但类型定义放在 `vector_stores/types.py`。

**`llama-index-core/llama_index/core/vector_stores/types.py · 第 63–115 行`（真实源码）**

```python
class FilterOperator(str, Enum):
    """Vector store filter operator."""

    # TODO add more operators
    EQ = "=="  # default operator (string, int, float)
    GT = ">"  # greater than (int, float)
    LT = "<"  # less than (int, float)
    NE = "!="  # not equal to (string, int, float)
    GTE = ">="  # greater than or equal to (int, float)
    LTE = "<="  # less than or equal to (int, float)
    IN = "in"  # In array (string or number)
    NIN = "nin"  # Not in array (string or number)
    ANY = "any"  # Contains any (array of strings)
    ALL = "all"  # Contains all (array of strings)
    TEXT_MATCH = "text_match"  # full text match (allows you to search for a specific substring, token or phrase within the text field)
    TEXT_MATCH_INSENSITIVE = (
        "text_match_insensitive"  # full text match (case insensitive)
    )
    CONTAINS = "contains"  # metadata array contains value (string or number)
    IS_EMPTY = "is_empty"  # the field is not exist or empty (null or empty array)


class FilterCondition(str, Enum):
    """Vector store filter conditions to combine different filters."""

    # TODO add more conditions
    AND = "and"
    OR = "or"
    NOT = "not"  # negates the filter condition


class MetadataFilter(BaseModel):
    r"""
    Comprehensive metadata filter for vector stores to support more operators.

    Value uses Strict types, as int, float and str are compatible types and were all
    converted to string before.

    See: https://docs.pydantic.dev/latest/usage/types/#strict-types
    """

    key: str
    value: Optional[
        Union[
            StrictInt,
            StrictFloat,
            StrictStr,
            List[StrictStr],
            List[StrictFloat],
            List[StrictInt],
        ]
    ]
    operator: FilterOperator = FilterOperator.EQ
```

`FilterOperator`（L63）覆盖等值、大小比较、集合包含、数组包含、全文匹配与空值判断；注释里标了 `TODO add more operators`，说明算子集本身在演进。`FilterCondition`（L85）提供 AND / OR / NOT 三种组合。`MetadataFilter`（L94）用 Strict 类型约束 value：int、float、str 及其列表都可，避免旧版本里数值与字符串被 silently 转成字符串比较的坑；`operator` 默认 EQ（L115）。L104-L114 的 value 联合类型里，`List[StrictStr]` / `List[StrictFloat]` / `List[StrictInt]` 服务 IN/NIN 与 ANY/ALL 这类集合算子。

Strict 类型带来的失败路径：`StrictInt` / `StrictFloat` / `StrictStr` 不做隐式类型转换，异常是 pydantic 的 `ValidationError`，发生在 `MetadataFilter` / `MetadataFilters` **模型构造期**（`types.py:94-L115` 的 pydantic `BaseModel`），而不是检索比较期；把数字字段写成字符串、或反过来，构造过滤器的那一刻就抛错，不会留到后续 `_match_one` 才暴露问题。这层校验的代价是构造过滤器时必须保证 value 类型与 metadata 里的实际类型一致；收益是避免旧版本里 int、float、str 被统一转成字符串后比较、大小比较失真。`value` 可为空，空值配合 IS_EMPTY 算子表达「字段不存在或为空」的判定。mini 侧 `MetadataFilter` 是普通 dataclass（`stores.py:49-L62`），构造期不做类型校验，类型错配要等到比较期才按 `_coerce_number` 口径判 False。

组合结构 `MetadataFilters` 如下。

**`llama-index-core/llama_index/core/vector_stores/types.py · 第 142–148 行`（真实源码）**

```python
class MetadataFilters(BaseModel):
    """Metadata filters for vector stores."""

    # Exact match filters and Advanced filters with operators like >, <, >=, <=, !=, etc.
    filters: List[Union[MetadataFilter, ExactMatchFilter, "MetadataFilters"]]
    # and/or such conditions for combining different filters
    condition: Optional[FilterCondition] = FilterCondition.AND
```

`filters` 列表的元素类型是 `Union[MetadataFilter, ExactMatchFilter, "MetadataFilters"]`（L146），即过滤器可以嵌套成子组；`condition` 默认 AND（L148）。`ExactMatchFilter = MetadataFilter`（L139）只是旧名别名，保留给旧向量库与 AutoRetriever。文档口径提示：旧教程常写字典式 `{"key": value}` 过滤，锁定源码口径是构造 `MetadataFilter` / `MetadataFilters` 对象；`from_dict`（L150-L161）已标 deprecated，新代码直接用构造函数。

过滤条件在检索链路中的绑定时机：检索器拿到查询后，把节点 metadata 与 `MetadataFilters` 一起交给向量库或进程内存储；外部向量库可能把条件下推到存储侧按索引筛，进程内存储则在内存里逐条判定。过滤器对象本身不持有节点数据，只携带 key、value、operator 与组合条件，因此可以在索引构造、检索配置或查询阶段复用。`ExactMatchFilter` 只是 `MetadataFilter` 的旧名别名（L139），保留给旧向量库与 AutoRetriever，新代码不应再按旧类型判断。组合条件默认 AND，显式传 OR 才取并集；嵌套子组在递归求值时作为独立整体参与外层合并。

metadata 进入 embedding 与 LLM 的路径仍回到第 2 章的 `get_metadata_str`，这里重看排除键生效点。

**`llama-index-core/llama_index/core/schema.py · 第 337–358 行`（真实源码）**

```python
    def get_metadata_str(self, mode: MetadataMode = MetadataMode.ALL) -> str:
        """Metadata info string."""
        if mode == MetadataMode.NONE:
            return ""

        usable_metadata_keys = set(self.metadata.keys())
        if mode == MetadataMode.LLM:
            for key in self.excluded_llm_metadata_keys:
                if key in usable_metadata_keys:
                    usable_metadata_keys.remove(key)
        elif mode == MetadataMode.EMBED:
            for key in self.excluded_embed_metadata_keys:
                if key in usable_metadata_keys:
                    usable_metadata_keys.remove(key)

        return self.metadata_separator.join(
            [
                self.metadata_template.format(key=key, value=str(value))
                for key, value in self.metadata.items()
                if key in usable_metadata_keys
            ]
        )
```

关键区分：**过滤排除键与向量库过滤器是两套机制**。`excluded_embed/llm_metadata_keys` 决定的是节点文本内容——embedding 时用 `get_content("embed")`、合成时用 `get_content("llm")`，排除键不进这两段文本；而 `MetadataFilters` 是检索阶段在向量库/检索器侧按 metadata 字段筛节点，字段是否在排除表里不影响过滤器读取。快照第 15、16 行：`excluded_llm_metadata_keys=["year"]` 后，LLM 模式不含 `year`（False），ALL 模式仍含 `year`（True）；第 17、18 行 mini 同语义。

mini 侧算子与过滤器对象对照如下。

**`mini_llamaindex/stores.py · 第 34–62 行`（mini 内核）**

```python
class FilterOperator(str, Enum):
    """元数据比较运算符（对齐 vector_stores/types.py 的 FilterOperator）。"""

    EQ = "=="
    NE = "!="
    GT = ">"
    GTE = ">="
    LT = "<"
    LTE = "<="
    IN = "in"
    NIN = "nin"
    CONTAINS = "contains"


@dataclass
class MetadataFilter:
    """单条 metadata 过滤条件。"""

    key: str
    value: Any
    operator: FilterOperator = FilterOperator.EQ


@dataclass
class MetadataFilters:
    """过滤条件组合；condition 为 "and" / "or"。filters 可嵌套 MetadataFilters。"""

    filters: list[MetadataFilter | "MetadataFilters"]
    condition: str = "and"
```

mini `FilterOperator`（L34）只实现 9 个算子；`MetadataFilter`（L49）是 dataclass，`key`、`value`、`operator` 默认 EQ；`MetadataFilters`（L58）`condition` 直接是字符串 `"and"` / `"or"`，`filters` 同样允许嵌套 `MetadataFilters`。与真实的口径差异：真实 `condition` 是枚举（`.value` 为 and/or/not），mini 用字符串；算子集上真实多出 ANY/ALL/TEXT_MATCH/TEXT_MATCH_INSENSITIVE/IS_EMPTY，CONTAINS 两侧都有（快照第 25 行已知差异）。

两侧同一契约、不同实现的对照要点：真实 `MetadataFilter` 是 pydantic `BaseModel`，字段带类型校验与默认值；mini 是普通 dataclass，构造期不做类型校验，合法性靠调用方与测试保证。组合条件真实是 `FilterCondition` 枚举，序列化时落枚举值；mini 直接存 `"and"` / `"or"` 字符串。行为上两侧对齐的部分是：缺字段判 False、大小比较先转数字、IN/NIN 做集合包含、AND/OR 按子组布尔值合并；未对齐的部分是算子全集、NOT 组合条件与类型校验层。写跨库过滤代码时，应只使用两侧都实现的算子，避免依赖真实侧独有算子导致 mini 或其他集成行为不一致。

mini 单条判定与组合判定的实现如下。

**`mini_llamaindex/stores.py · 第 73–119 行`（mini 内核）**

```python
def _match_one(metadata: dict[str, Any], flt: MetadataFilter) -> bool:
    """判断单条 filter 是否命中；缺字段一律 False（含 IN/NIN）。"""
    if flt.key not in metadata:
        return False
    meta_value = metadata[flt.key]
    op = flt.operator
    if op == FilterOperator.EQ:
        return meta_value == flt.value
    if op == FilterOperator.NE:
        return meta_value != flt.value
    if op in (FilterOperator.GT, FilterOperator.GTE, FilterOperator.LT, FilterOperator.LTE):
        a, b = _coerce_number(meta_value), _coerce_number(flt.value)
        if a is None or b is None:
            return False
        if op == FilterOperator.GT:
            return a > b
        if op == FilterOperator.GTE:
            return a >= b
        if op == FilterOperator.LT:
            return a < b
        return a <= b
    if op == FilterOperator.IN:
        return meta_value in flt.value
    if op == FilterOperator.NIN:
        return meta_value not in flt.value
    if op == FilterOperator.CONTAINS:
        return str(flt.value) in str(meta_value)
    return False


def _matches(node: "BaseNode | dict[str, Any] | None", filters: Optional[MetadataFilters]) -> bool:
    """按 condition 合并过滤；node 可为 BaseNode 或裸 metadata dict。

    缺字段时该条 filter 视为 False；filters 为 None 直接放行。
    """
    if filters is None:
        return True
    metadata = node.metadata if isinstance(node, BaseNode) else (node or {})
    results: list[bool] = []
    for flt in filters.filters:
        if isinstance(flt, MetadataFilters):
            results.append(_matches(metadata, flt))
        else:
            results.append(_match_one(metadata, flt))
    if filters.condition == "or":
        return any(results)
    return all(results)
```

`_match_one`（L73）先判缺字段：`flt.key not in metadata` 直接返回 False（L75-L76），IN/NIN 也在此语义下不命中。等值/不等值直接比较；大小比较走 `_coerce_number`（L65-L70）把两侧转 float，任一为 None 返回 False（L85-L86），避免把 `"2026"` 与 `2025` 当字符串乱比；IN/NIN 做集合包含；CONTAINS 把两侧 `str()` 后子串包含。`_matches`（L103）递归处理嵌套子组：元素是 `MetadataFilters` 就递归调 `_matches`，否则调 `_match_one`；`condition == "or"` 用 `any`，否则 `all`（L117-L119）。快照第 9–12 行 mini 四类条件命中集合与真实第 3–6 行逐字一致：EQ `cat=线束` → `['d_harness']`；GT `year>2025` → `['d_bom', 'd_harness', 'd_pred']`；OR `cat=线束/材料` → `['d_alum', 'd_harness']`；缺字段 `supplier` → `[]`。

过滤发生在哪一层，取决于向量库实现：外部向量库通常把 `MetadataFilters` 下推到存储侧按索引过滤；进程内 `SimpleVectorStore` 在 `query()` 里先按 metadata 过滤再算余弦。无论哪一层，判定输入都是节点 `metadata` 字典，与 `get_content` 是否带 metadata 无关。组合结构上，`MetadataFilters.filters` 允许嵌套子组，真实 `FilterCondition.NOT` 对整组条件取反；求值时先递归算出每个子组的布尔值，再按外层 AND/OR 合并。mini 未实现 NOT，`condition` 只认 `"and"` / `"or"`，遇到嵌套子组同样递归（`stores.py:112-L116`）。

字段选择上，适合做过滤字段的是稳定、低基数、业务可读的标签（车型、零件类别、年份、供应商等级）；高基数字段（报价金额、备注全文）更适合走相似度召回。同一字段进 embedding、进 LLM 上下文、参与过滤这三张用途互不冲突；排除键与过滤器的分工已在前面机制段交代，这里只补充稳定性约束：metadata 参与节点 hash（真实 `schema.py:802`），过滤字段取值变更会改变节点哈希、进而影响摄取去重，所以静态标签放心做过滤，动态状态字段不要进 metadata。

空值与列表语义上要分清：IN/NIN 的 `value` 是列表，判定是 metadata 字段值是否在列表内；ANY/ALL 反过来，看 metadata 字段值（列表）是否与条件列表有任一/全部交集。EQ 对列表值不做展开，整体相等才命中；IS_EMPTY 覆盖字段缺失、空字符串与空列表三种情况。组合求值时，先递归算完最内层子组，再向上合并；NOT 只作用于整组条件，不能对单条算子取反。排查命中集合不对时，先逐条打印每条过滤器的 `key`、`value`、`operator` 与节点 metadata 实际类型，再看组合条件是 AND 还是 OR，而不是先怀疑向量库检索逻辑。

算子全集与序列化上，真实 `FilterOperator`（`types.py:63`）除 EQ/NE/IN/NIN/GT/GTE/LT/LTE/CONTAINS 外，还提供 ANY/ALL（列表任一/全部满足）、TEXT_MATCH/TEXT_MATCH_INSENSITIVE（子串匹配）、IS_EMPTY（空值判定）；mini（`stores.py:34-L45`）实现 EQ/NE/GT/GTE/LT/LTE/IN/NIN/CONTAINS，其余算子落到空集。`MetadataFilter` 构造后可 `to_dict` 序列化；真实 `from_dict` 已标 deprecated（`types.py:150-L161`），新代码直接构造或走 pydantic 解析，不要在业务代码里依赖旧反序列化入口。过滤条件随索引/向量库落盘时，算子名以枚举值字符串为准，跨版本升级时要核对算子枚举是否被重命名。

### 四、动手验证

命令（工程根目录 PowerShell，真实侧自动走 `.venv`）：

```powershell
python demos\run_all.py --check demo_03
```

快照 `outputs\expected\demo_03_metadata_filters.txt` 关键行：

1）真实侧（第 3–6 行）：`eq cat=线束: ['d_harness']`；`GT year>2025: ['d_bom', 'd_harness', 'd_pred']`；`OR cat=线束/材料: ['d_alum', 'd_harness']`；`eq 缺字段 supplier: []`。
2）mini 侧（第 9–12 行）：四类条件命中集合与真实逐字相同。
3）排除键语义（第 15–18 行）：真实 LLM 模式含 `year: False`、ALL 模式含 `year: True`；mini LLM 模式 False、ALL 模式 True。
4）断言（第 21–24 行）：EQ、GT、OR 命中集合两侧一致，缺字段两侧都为空；第 25 行记录已知差异（condition 枚举 vs 字符串、算子集大小、缺字段判 False 语义一致）。

预期—实测—排查：先按组合条件逐步核验单条过滤器，再看合并结果。命中集合偏小时，先查是否误用 AND 把本应 OR 的条件连在一起；某条大小比较不命中，先核对 metadata 里年份字段的实际类型与值；缺字段节点被误判时，对照快照第 6、12 行口径——缺字段一律判 False，需要「字段不存在也算命中」时改用 IS_EMPTY 类语义。两侧命中集合应逐字一致；若只有一侧为空，先检查该侧算子名与 condition 取值是否落在已实现集合内。

### 五、自测题与答案

1）机制题：`MetadataFilter` 的 `value` 为什么用 StrictInt / StrictFloat / StrictStr 及其列表，而不是宽松 `Any`？
答：真实 `types.py:105-L114` 用 Strict 类型是为了让数值与字符串在比较期就被区分，避免旧版本里 `"2026"` 与 `2025` 被统一转字符串后比较、`GT` 结果失真。异常类型是 pydantic `ValidationError`，时机在 `MetadataFilter` / `MetadataFilters` 模型构造期（`types.py:94-L115`），不是检索比较期；mini 没有 pydantic 类型层，对应做法是 `_coerce_number`（`stores.py:65-L70`）在大小比较时显式转 float，转不动即 False。排查顺序：先看报错栈停在构造过滤器还是 `_match_one` 阶段——构造期抛 `ValidationError` 就核对 value 字面量类型与 metadata 实际类型是否一致；需要列表值时确认传的是同类型列表，而不是把多个值塞进字符串；比较期才判 False 的，再回到 metadata 字段类型与 `_coerce_number` 口径。

2）机制题：OR 条件里两个过滤器分别命中不同节点，`MetadataFilters.condition="or"` 的合并规则是什么？嵌套子组怎么处理？
答：mini `_matches`（`stores.py:117-L119`）对各条判定结果 `any(results)`（or）或 `all(results)`（and）；遇到嵌套 `MetadataFilters` 递归调用 `_matches`（L113-L114）。真实侧 `MetadataFilters.filters`（`types.py:146`）同样允许嵌套 `MetadataFilters`，组合条件由 `FilterCondition` 决定 AND/OR/NOT。快照第 5、11 行 OR `cat=线束/材料` 命中 `['d_alum', 'd_harness']`，即两条取并集。

3）失败现场排障：你写了 `MetadataFilter(key="year", value=2025, operator=FilterOperator.GT)`，结果把 `year="2026"` 的节点也漏掉了；另一台机器上同样代码能正常过滤。请分析可能原因。
答：典型原因是类型口径：`year` 在部分节点 metadata 里存成字符串 `"2026"`，大小比较未做数字 coercion 时字符串比较会把 `"2026"` 排到 `2025` 之后的判断走错分支；mini 口径是转不动数字即 False（`stores.py:83-L93`），真实侧依赖 Strict 类型与向量库实现。排查时先打印各节点 `metadata["year"]` 的类型，统一成整数再过滤；快照第 4、10 行 GT 命中 `['d_bom', 'd_harness', 'd_pred']` 对应的都是整数年份。

4）面试追问：过滤器读得到 `excluded_llm_metadata_keys` 排除掉的字段吗？两套机制会不会互相影响？
答：互不影响。排除键表（`schema.py:294-L301`）只作用于 `get_content("embed"/"llm")` 产出的节点文本，决定字段进不进 embedding 上下文与 LLM 上下文；`MetadataFilters` 是检索阶段按 metadata 字典筛节点，读取的是原始 `metadata`，排除表不介入。快照第 15、16 行证明排除键只在对应模式剔除、ALL 模式保留。反过来说，若希望某字段能被过滤但不进 LLM 上下文，把它放进 `excluded_llm_metadata_keys` 即可，过滤路径不受影响。

## 第 4 章 加载器：Reader 契约与 SimpleDirectoryReader

### 一、本章目标与前置

本章目标：

1）讲清 `BaseReader.load_data` 的抽象契约：同步 `load_data` 与惰性 `lazy_load_data` 的关系，异步 `aload_data` / `alazy_load_data` 是怎么包一层的。
2）讲清 `SimpleDirectoryReader` 的构造参数：`input_dir` / `input_files`、`required_exts`、`recursive`、`exclude`、`filename_as_id`、`file_extractor`、`exclude_hidden` / `exclude_empty`，以及参数之间的耦合（`input_dir` 与 `input_files` 至少给一个）。
3）讲清 doc id 的两条来源：默认 uuid4 与 `filename_as_id=True` 时取文件路径；`file_path` / `file_name` metadata 的口径差异。
4）对照真实与 mini：真实 `StringIterableReader.load_data` 只收 `texts`（传 `doc_ids` 抛 `TypeError`），mini 是扩展形参；真实 `file_path` 是绝对路径，mini 是相对 `input_dir` 的 posix 路径；真实支持几十种扩展名与解析器工厂，mini 只读 `.txt/.md`。

前置：第 2 章 `Document` 基元与 `doc_id` 别名口径。对应案例 `demo_04_readers.py`，快照 `outputs\expected\demo_04_readers.txt`。本章属组成 2（摄取与切分）的加载段。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 读取器基类 | BaseReader | 真实 `readers/base.py:19`；`load_data` 默认实现调 `list(lazy_load_data)`，子类覆盖 `lazy_load_data` 或 `load_data`；mini 对应 `readers.py:25` |
| 目录读取器 | SimpleDirectoryReader | 真实 `readers/file/base.py:208`；按扩展名选解析器，每文件一个 `Document`；mini 只读 `.txt/.md` |
| 字符串读取器 | StringIterableReader | 真实 `readers/string_iterable.py:9`；`load_data(texts: List[str])` 每串一个 `Document`，不接受 `doc_ids` |
| 文件名即 id | filename_as_id | `bool`，默认 False；True 时 doc_id 取文件路径字符串，False 时 doc_id 为 uuid4（36 字符） |
| 扩展名白名单 | required_exts | `Optional[list[str]]`，如 `[".txt", ".md"]`；不在名单内的文件跳过，快照第 30 行 `skip.log` 被跳过 |
| 递归开关 | recursive | `bool`，默认 False；False 只读当前目录，True 才走子目录（mini `readers.py:53` 对应 `rglob`） |
| 排除名单 | exclude | 文件名集合（不含目录），命中即跳过；真实另有 `exclude_hidden=True`、`exclude_empty=False` |
| 文件元数据 | file metadata | 每个文档 `metadata` 含 `file_name`（文件名）与 `file_path`（真实绝对路径 / mini 相对 posix 路径） |

### 三、真实源码逐段讲解

先看 Reader 抽象基类。真实侧读取器分同步与惰性两条轨道，异步方法只是线程包装。

**`llama-index-core/llama_index/core/readers/base.py · 第 19–46 行`（真实源码）**

```python
class BaseReader(ABC):  # pragma: no cover
    """Utilities for loading data from a directory."""

    def lazy_load_data(self, *args: Any, **load_kwargs: Any) -> Iterable[Document]:
        """Load data from the input directory lazily."""
        raise NotImplementedError(
            f"{self.__class__.__name__} does not provide lazy_load_data method currently"
        )

    async def alazy_load_data(
        self, *args: Any, **load_kwargs: Any
    ) -> Iterable[Document]:
        """Load data from the input directory lazily."""
        # Threaded async - just calls the sync method with to_thread. Override in subclasses for real async implementations.
        return await asyncio.to_thread(self.lazy_load_data, *args, **load_kwargs)

    def load_data(self, *args: Any, **load_kwargs: Any) -> List[Document]:
        """Load data from the input directory."""
        return list(self.lazy_load_data(*args, **load_kwargs))

    async def aload_data(self, *args: Any, **load_kwargs: Any) -> List[Document]:
        """Load data from the input directory."""
        return await asyncio.to_thread(self.load_data, *args, **load_kwargs)

    def load_langchain_documents(self, **load_kwargs: Any) -> List["LCDocument"]:
        """Load data in LangChain document format."""
        docs = self.load_data(**load_kwargs)
        return [d.to_langchain_format() for d in docs]
```

`BaseReader`（L19）把 `lazy_load_data`（L22）定义为惰性迭代入口，默认抛 `NotImplementedError`；`load_data`（L35）的默认实现是 `list(self.lazy_load_data(...))`，即惰性迭代物落回列表。这意味着子类既可以只覆盖 `lazy_load_data`（大数据量流式读取），也可以直接覆盖 `load_data`。异步轨道 `alazy_load_data`（L28-L33）用 `asyncio.to_thread` 调同步惰性方法，`aload_data`（L39-L41）同理——没有独立异步实现，异步只是线程池包装。`load_langchain_documents`（L43-L46）是兼容性出口，把每个 `Document` 转成 LangChain 格式。`BasePydanticReader`（L49）在基类之上叠 pydantic 序列化与 `is_remote` 标记，远程数据源（S3、数据库等）用它。

Reader 契约的设计取舍是把「读什么」与「怎么读」分开：基类只规定返回 `List[Document]`，解析器选择、编码、错误处理都在具体读取器内；`file_extractor` 是扩展名到解析器工厂的映射表（`file/base.py:208`），未命中扩展名就走默认纯文本路径。接入新数据源时，先判断是否需要远程标记：需要鉴权、流控或分批拉取的，继承 `BasePydanticReader` 并置 `is_remote=True`；纯本地文件直接继承 `BaseReader`。异步轨道在契约层只是线程包装，真实高并发场景应在外层用 asyncio 调度多个读取器，而不是期待读取器内部提供独立异步实现。

契约层的输入输出要固定下来：`load_data` 返回 `List[Document]`，目录读取器默认每个文件产出一个 `Document`，文档正文来自文件解析结果，元数据由 `file_metadata` 函数填充。`BasePydanticReader` 在 `BaseReader` 之上叠 pydantic 序列化与 `is_remote` 标记：远程读取器需要把自身配置持久化、并在检索链路里被识别为外部数据源，这层抽象带来的代价是读取器构造参数要符合 pydantic 模型约束；本地纯文本读取器不需要这层时直接继承 `BaseReader` 即可。

`StringIterableReader` 的契约最简单，也最能看清 doc id 来源。

**`llama-index-core/llama_index/core/readers/string_iterable.py · 第 37–43 行`（真实源码）**

```python
    def load_data(self, texts: List[str]) -> List[Document]:
        """Load the data."""
        results = []
        for text in texts:
            results.append(Document(text=text))

        return results
```

`load_data`（L37）签名只收 `texts: List[str]`，循环内 `Document(text=text)` 构造——没有 `doc_ids` 形参，Document 的 id 走 `BaseNode` 默认工厂生成 uuid4。快照第 19 行实测：向真实读取器传 `doc_ids=["s1", "s2"]` 抛 `TypeError`；第 20、21 行不传 doc_ids 时两个字符串文档，首个 doc_id 长度 36。文档口径提示：mini 的 `StringIterableReader.load_data(texts, **kwargs)` 从 kwargs 取 `doc_ids`（`mini_llamaindex/readers.py:36`），这是 mini 扩展形参，不是真实 API。

`SimpleDirectoryReader` 的构造参数与默认值如下。

**`llama-index-core/llama_index/core/readers/file/base.py · 第 249–303 行`（真实源码）**

```python
    def __init__(
        self,
        input_dir: Optional[Union[Path, str]] = None,
        input_files: Optional[list] = None,
        exclude: Optional[list] = None,
        exclude_hidden: bool = True,
        exclude_empty: bool = False,
        errors: str = "ignore",
        recursive: bool = False,
        encoding: str = "utf-8",
        filename_as_id: bool = False,
        required_exts: Optional[list[str]] = None,
        file_extractor: Optional[dict[str, BaseReader]] = None,
        num_files_limit: Optional[int] = None,
        file_metadata: Optional[Callable[[str], dict]] = None,
        raise_on_error: bool = False,
        fs: fsspec.AbstractFileSystem | None = None,
    ) -> None:
        """Initialize with parameters."""
        super().__init__()

        if not input_dir and not input_files:
            raise ValueError("Must provide either `input_dir` or `input_files`.")

        self.fs = fs or get_default_fs()
        self.errors = errors
        self.encoding = encoding

        self.exclude = exclude
        self.recursive = recursive
        self.exclude_hidden = exclude_hidden
        self.exclude_empty = exclude_empty
        self.required_exts = required_exts
        self.num_files_limit = num_files_limit
        self.raise_on_error = raise_on_error
        _Path = Path if is_default_fs(self.fs) else PurePosixPath

        if input_files:
            self.input_files = []
            for path in input_files:
                if not self.fs.isfile(path):
                    raise ValueError(f"File {path} does not exist.")
                input_file = _Path(path)
                self.input_files.append(input_file)
        elif input_dir:
            if not self.fs.isdir(input_dir):
                raise ValueError(f"Directory {input_dir} does not exist.")
            self.input_dir = _Path(input_dir)
            self.exclude = exclude
            self.input_files = self._add_files(self.input_dir)

        self.file_extractor = file_extractor or {}
        self.file_metadata = file_metadata or _DefaultFileMetadataFunc(self.fs)
        self.filename_as_id = filename_as_id

```

`__init__`（L249）先做硬约束：`input_dir` 与 `input_files` 都没给就抛 `ValueError("Must provide either input_dir or input_files.")`（L270-L271）。`recursive` 默认 False（L257），`filename_as_id` 默认 False（L259），`required_exts` 默认 None（L260，即走内置扩展名集合），`file_extractor` 默认空 dict（L261，内置 `DEFAULT_FILE_READER_CLS` 工厂兜底）。L273 取默认文件系统（可换 fsspec 远程 fs）；L286-L298 处理显式文件列表或目录扫描，目录不存在抛 `ValueError`。`file_metadata` 默认 `_DefaultFileMetadataFunc`（L301），负责产出 `file_name` / `file_path` 等元数据；`filename_as_id` 存到 L303。其余参数耦合：`exclude_hidden` 默认 True 跳过点文件，`exclude_empty` 默认 False 保留空文件，`encoding` 默认 utf-8，`errors` 默认 `"ignore"`，`raise_on_error` 默认 False（单文件读失败不中断整批）。

参数之间的耦合值得逐条核对：`input_dir` 与 `input_files` 二选一，都不传由构造器硬校验；`required_exts` 收窄后，不在白名单内的扩展名直接跳过，快照第 30 行 `skip.log` 即因扩展名被排除；`recursive` 控制是否下钻子目录，`exclude` 按文件名匹配，与目录路径无关。解码失败由 `errors` 与 `encoding` 控制，`raise_on_error=False` 时单个文件解析失败只跳过该文件、不中断整批；`file_extractor` 未命中的扩展名走默认纯文本读取，需要 PDF 等专用解析时必须挂对应工厂并确认解析包已安装。mini 侧没有解析器工厂层，内置白名单只有 `.txt`、`.md`，其他扩展名在列文件阶段就被跳过。

mini 侧读取器对照如下。

**`mini_llamaindex/readers.py · 第 25–41 行`（mini 内核）**

```python
class BaseReader:
    """Reader 抽象基类（真实：``readers/base.py`` 同名类）。"""

    def load_data(self, **kwargs) -> list[Document]:
        raise NotImplementedError


class StringIterableReader(BaseReader):
    """把字符串列表逐个变成 ``Document``（真实：``readers/string_iterable.py`` 同名类）。"""

    def load_data(self, texts: list[str], **kwargs) -> list[Document]:
        doc_ids: Optional[Sequence[str]] = kwargs.get("doc_ids")
        documents: list[Document] = []
        for index, text in enumerate(texts):
            node_id = str(doc_ids[index]) if doc_ids and index < len(doc_ids) else None
            documents.append(Document(text=text, node_id=node_id))
        return documents
```

mini `BaseReader.load_data`（L28）抛 `NotImplementedError`，比真实少惰性/异步轨道；`StringIterableReader.load_data`（L35）从 `kwargs.get("doc_ids")` 取自定义 id，`index < len(doc_ids)` 时用指定 id，否则 `Document` 走 uuid4（L39-L40）。快照第 22、23 行：mini 两个字符串文档，`doc_ids: ['s1', 's2']` 被接受。

**`mini_llamaindex/readers.py · 第 47–63 行`（mini 内核）**

```python
    def __init__(
        self,
        input_dir: str | Path,
        *,
        required_exts: Optional[Sequence[str]] = None,
        filename_as_id: bool = False,
        recursive: bool = False,
        exclude: Optional[Sequence[str]] = None,
        file_extractor: object = None,
    ) -> None:
        self.input_dir = Path(input_dir)
        self.required_exts = set(required_exts) if required_exts else set(_DEFAULT_EXTS)
        self.filename_as_id = filename_as_id
        self.recursive = recursive
        self.exclude = set(exclude) if exclude else set()
        # mini 版简化：真实 file_extractor 是扩展名→解析器工厂的映射，mini 不接入解析器。
        self.file_extractor = file_extractor
```

mini `SimpleDirectoryReader.__init__`（L47）参数集与真实对齐：`required_exts` 缺省用内置 `{".txt", ".md"}`（L22、L58），`filename_as_id`、`recursive`、`exclude` 同名同义；`file_extractor` 保留占位但不接入解析器（L62-L63 注释：真实是扩展名→解析器工厂映射，mini 不接入）。

**`mini_llamaindex/readers.py · 第 80–100 行`（mini 内核）**

```python
    def load_data(self) -> list[Document]:
        documents: list[Document] = []
        base = self.input_dir
        files = self._iter_files()
        # 结果按文件相对路径排序（确定性，不依赖文件系统遍历顺序）。
        files.sort(key=lambda p: p.relative_to(base).as_posix())

        for path in files:
            text = path.read_text(encoding="utf-8")
            # 换行统一为 "\n"（真实：按 encoding 解码，errors 策略 mini 固定为严格 utf-8）。
            text = text.replace("\r\n", "\n").replace("\r", "\n")

            rel_posix = path.relative_to(base).as_posix()
            metadata = {
                "file_path": rel_posix,
                "file_name": path.name,
            }
            node_id = os.path.abspath(path) if self.filename_as_id else None
            documents.append(Document(text=text, node_id=node_id, metadata=metadata))

        return documents
```

mini `load_data`（L80）先列文件（`_iter_files` L65-L78：目录不存在返回空、排除名单命中跳过、扩展名不在白名单跳过），结果按相对路径 posix 排序保证确定性（L85）。每个文件读 utf-8 文本、换行统一为 `"\n"`（L88-L90）；metadata 写 `file_path=rel_posix`（相对 `input_dir`）、`file_name=path.name`（L92-L96）；`filename_as_id=True` 时 `node_id=os.path.abspath(path)`（L97），否则 None 走 uuid4。快照第 12、15 行 mini `file_path` 是 `a.txt` / `b.md` 相对路径；第 5、8 行真实 `file_path` 是 `<WORK>\demo_04\a.txt` 绝对路径。doc id 口径两侧一致：`filename_as_id=False` 时 doc_id 都是 36 位 uuid（快照第 26、27 行）；`filename_as_id=True` 时取路径字符串（快照第 6、9、13、16 行）。

真实 `SimpleDirectoryReader` 还混入两个能力层：`ResourcesReaderMixin`（`base.py:59`，`list_resources` / `get_resource_info` / `load_resource`）与 `FileSystemReaderMixin`（`file/base.py:38`，`read_file_content`），使目录读取器既能按目录批量读，也能按资源 id 单点读。`fs` 参数接受任意 fsspec 文件系统（`file/base.py:265`），本地为默认实现，换 S3、压缩包等只需换 fs，读取主流程不变。失败路径参数集中在构造器：`errors="ignore"`（L256）控制解码错误处理，`encoding="utf-8"`（L258），`raise_on_error=False`（L264）表示单个文件解析失败不中断整批；`exclude_hidden=True`（L254）跳过点文件，`exclude_empty=False`（L255）保留空文件，`num_files_limit`（L262）限制最大读取文件数；`file_metadata`（L263）可传入自定义函数覆盖默认元数据产出。

同一契约两侧对照：真实有同步与惰性两条轨道，异步方法只是线程包装；mini 只有同步 `load_data`，惰性与异步轨道缺失，大数据量场景需外层分批。doc id 来源上，真实字符串读取器不接 `doc_ids`，传了直接 `TypeError`；mini 从 kwargs 取 `doc_ids`，是对契约的扩展，不代表真实 API 支持。路径元数据上，真实写绝对路径、mini 写相对 posix 路径，`filename_as_id=False` 时两侧 doc_id 都是 36 位 uuid。扩展名面是功能边界差异：真实靠 `file_extractor` 工厂表挂多格式解析，mini 只读纯文本，对照案例里只比文本读取结果与元数据字段。

doc id 稳定性与增量更新要分开看：`filename_as_id=True` 时路径作为稳定主键，适合文件位置长期固定的语料，路径变动会被识别为新文档；默认 uuid 与文件位置解耦，但跨批次运行无法靠 id 认出同一文档，增量更新要靠第 5 章管线的内容哈希比对。mini `file_path` 写相对 posix 路径（`readers.py:92`），真实写绝对路径，快照里经 `<WORK>` 归一化后展示，二者口径差异只影响可读性，不影响读取契约。

读取器契约在真实与 mini 之间的功能边界还体现在资源抽象：真实侧通过两个 mixin 同时支持批量目录读取与按资源 id 单点读取，fs 层可换 fsspec 实现；mini 只有本地目录与字符串两条读取路径，没有远程文件系统与资源枚举接口。接入新格式时，真实侧挂对应解析器工厂即可进入 `file_extractor` 映射，mini 侧需要在读取器内扩展文本解析逻辑。案例对照时，字符串读取器的行为两侧一致：每串一个文档，元数据由读取器填充，文档正文不做改写。

读取器产出的 Document 直接进入摄取管线，metadata 里的 `file_name`、`file_path` 后续可被过滤字段复用；`file_metadata` 自定义函数可以在读取阶段补进业务标签，免去管线二次回填。文件名即 id 的开关只影响主键取值，不影响元数据填充与正文读取；远程读取器接入时，`is_remote` 标记供上层识别数据来源，不改变 `load_data` 的返回类型。

### 四、动手验证

命令（工程根目录 PowerShell，真实侧自动走 `.venv`）：

```powershell
python demos\run_all.py --check demo_04
```

快照 `outputs\expected\demo_04_readers.txt` 关键行：

1）目录加载（第 3–16 行）：真实侧 doc 数 2，`a.txt` 的 `file_path` / `doc_id` 为 `<WORK>\demo_04\a.txt`，`b.md` 同理；mini 侧 doc 数 2，`file_path` 为 `a.txt` / `b.md` 相对路径，`doc_id` 仍为绝对路径字符串。`skip.log` 未被读取。
2）字符串读取器（第 19–23 行）：真实侧传 `doc_ids` 抛 `TypeError`；不传时两个字符串文档、首个 doc_id 长度 36；mini 侧两个文档且 `doc_ids: ['s1', 's2']`。
3）uuid 模式（第 26、27 行）：`filename_as_id=False` 时两侧 doc_id 长度都是 36。
4）断言（第 30–32 行）：doc 数两侧一致（=2，`skip.log` 被跳过）、`file_name` 集合一致、uuid 长度一致；第 33 行记录已知差异（file_path 绝对 vs 相对、doc_ids 形参有无、扩展名支持面）。

预期—实测—排查：先核对读到的文档数与文件清单，再看每个文档的 id 与元数据。文档数比预期少时，按顺序查：扩展名是否在 `required_exts` 白名单内、文件名是否命中 `exclude`、是否被 `exclude_hidden` / `exclude_empty` 滤掉、解析包是否缺失且 `raise_on_error=False` 静默跳过。`doc_id` 对不上时，先确认 `filename_as_id` 开关：True 取路径字符串，False 走 uuid；路径元数据两侧口径不同，不要拿绝对路径与相对路径逐字比。字符串读取器报 `TypeError` 说明形参传错位置，真实侧只接受 `texts` 列表。远程数据源接入时，读取器继承 `BasePydanticReader` 并标记 `is_remote`；本地文件路径不进入远程资源枚举。对照案例未涉及远程读取，快照中的文件清单均来自本地目录。

### 五、自测题与答案

1）机制题：`BaseReader.load_data` 与 `lazy_load_data` 的默认实现关系是什么？子类最常见的覆盖点是哪个？
答：真实 `readers/base.py:35-L37`，`load_data` 默认实现是 `list(self.lazy_load_data(*args, **load_kwargs))`；`lazy_load_data`（L22）默认抛 `NotImplementedError`。子类通常覆盖 `lazy_load_data` 提供惰性迭代，或直接覆盖 `load_data` 一次性返回；异步方法 `aload_data` / `alazy_load_data` 只用 `asyncio.to_thread` 包同步轨道，没有独立实现。

2）机制题：`SimpleDirectoryReader` 同时不传 `input_dir` 和 `input_files` 会怎样？`required_exts` 与 `exclude` 的筛选顺序是什么口径？
答：构造期抛 `ValueError("Must provide either input_dir or input_files.")`（`file/base.py:270-L271`）。筛选口径：真实在 `_add_files` 扫描时先按目录/递归收集，再按扩展名、隐藏文件、空文件、`exclude` 名单过滤；mini `_iter_files`（`readers.py:70-L77`）依次判文件、exclude 命中、扩展名白名单。快照第 30 行证明 `.log` 扩展名不在 `.txt/.md` 名单内即被跳过。

3）失败现场排障：你用 `SimpleDirectoryReader(input_dir="data")` 加载一个含 `report.pdf` 的目录，结果文档数比预期少，且没有报错。请列出排查顺序。
答：1）先看 `required_exts` 是否被显式收窄，默认内置工厂虽支持多扩展名，但显式传 `[".txt", ".md"]` 会把 PDF 排除；2）查 `exclude` 名单与 `exclude_hidden` / `exclude_empty` 是否把文件滤掉；3）真实 PDF 解析依赖 `file_extractor` 对应解析器（如 pypdf），缺包时 `raise_on_error=False`（默认）会静默跳过；4）核对 `recursive` 是否需要 True。mini 侧只读 `.txt/.md`（`readers.py:22`），PDF 一律不读，这一限制在 `docs/mini_deltas.md` 组成 2 已登记。

4）面试追问：为什么 `filename_as_id=False` 时用 uuid 做 doc id，而不是用文件名？什么时候才该开 `filename_as_id=True`？
答：文件名可能重复（不同子目录同名文件）、会改名、也可能含不稳定字符，uuid4 保证批次内唯一且不暴露路径；默认 uuid 让文档身份与存储位置解耦。`filename_as_id=True` 适合「文件路径就是稳定业务主键」的场景（固定目录、文件不改名、需要按路径回溯原文），代价是路径变动会被识别为新文档；快照第 6、13 行可见 True 模式下 doc_id 与 file_path 同值。批量语料去重、增量更新时，更常见的是走第 5 章摄取管线按内容哈希去重，而不是把文件名当稳定 id。

## 第 5 章 切分与摄取管线：SentenceSplitter 与 IngestionPipeline

### 一、本章目标与前置

本章目标：

1）讲清节点解析器的接口层次：`NodeParser` → `TextSplitter` → `MetadataAwareTextSplitter`，以及 `SentenceSplitter` 的 `chunk_size` / `chunk_overlap` / `paragraph_separator` / `secondary_chunking_regex` 参数与默认值、约束校验（overlap 不能大于 size）。
2）讲清楚切块产出的节点如何挂 SOURCE / PREVIOUS / NEXT 血缘：源文档指向、相邻节点互指，首块无前驱、末块无后继的拓扑。
3）讲清 `IngestionPipeline` 的处理顺序：docstore 去重 → 缓存命中判断 → 顺次执行 transformations → 写 docstore（与向量库）；`IngestionCache` 的键口径；`docstore_strategy` 三种策略的语义。
4）对照真实与 mini：真实策略 `upserts / duplicates_only / upserts_and_delete`，mini 为 `upserts / duplicates_only / update`；真实缓存按逐 transformation 节点哈希落 KVStore，mini 按文档整体 + 转换类名串联；两侧第二次运行同一批文档都产出 `nodes_out=0`。

前置：第 2 章节点血缘与 hash、第 4 章文档加载；第 3 章 metadata 过滤。对应案例 `demo_05_splitting_pipeline.py`，快照 `outputs\expected\demo_05_splitting_pipeline.txt`。本章属组成 2（摄取与切分）的切分段与管线段。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 节点解析器 | NodeParser | 真实 `node_parser/interface.py:50`；抽象方法 `_parse_nodes`，字段 `include_metadata=True`、`include_prev_next_rel=True`、`id_func` 默认 `default_id_func` |
| 文本切分器 | TextSplitter | 真实 `interface.py:210`；抽象 `split_text(text) -> List[str]`，`_parse_nodes` 按节点切块并经 `build_nodes_from_splits` 挂血缘 |
| 句子切分器 | SentenceSplitter | 真实 `node_parser/text/sentence.py:34`；`chunk_size` 默认 1024 token、`chunk_overlap` 默认 200、`paragraph_separator="\n\n\n"`；mini 默认 overlap 20 |
| 摄取管线 | IngestionPipeline | 真实 `ingestion/pipeline.py:262`；顺次跑 transformations，配合 docstore 去重、cache 命中、向量库写入；mini 对应 `ingestion.py:59` |
| 摄取缓存 | IngestionCache | 真实 `ingestion/cache.py:17`，底层 SimpleKVStore，键为 sha256(节点内容 + transformation 配置)（`pipeline.py:58-L69`）；mini `ingestion.py:32`，键 `f"{transform_name}:{doc_hash}"`，进程内 dict |
| 文档存储策略 | DocstoreStrategy | 真实三值 `UPSERTS / DUPLICATES_ONLY / UPSERTS_AND_DELETE`（`pipeline.py:257-L259`）；mini 三值 `UPSERTS / DUPLICATES_ONLY / UPDATE`（`ingestion.py:27-L29`） |
| 内容哈希去重 | content-hash dedup | 管线按文档/节点 hash 判断是否已处理；快照第 18、22 行第二次运行产出 0，第 24 行 mini `duplicates_skipped=6` |
| 血缘挂接 | relationship wiring | 切块后每节点 SOURCE 指回文档，相邻节点 PREVIOUS/NEXT 互指；快照第 4–8、10–13 行首块无前驱、末块无后继 |

### 三、真实源码逐段讲解

先看解析器接口层。真实侧解析器继承自 `TransformComponent`，字段与抽象方法如下。

**`llama-index-core/llama_index/core/node_parser/interface.py · 第 50–66 行`（真实源码）**

```python
class NodeParser(TransformComponent, ABC):
    """Base interface for node parser."""

    model_config = ConfigDict(arbitrary_types_allowed=True)
    include_metadata: bool = Field(
        default=True, description="Whether or not to consider metadata when splitting."
    )
    include_prev_next_rel: bool = Field(
        default=True, description="Include prev/next node relationships."
    )
    callback_manager: CallbackManager = Field(
        default_factory=lambda: CallbackManager([]), exclude=True
    )
    id_func: IdFuncCallable = Field(
        default=default_id_func,
        description="Function to generate node IDs.",
    )
```

`NodeParser`（L50）四个字段：`include_metadata=True`（切块是否考虑 metadata）、`include_prev_next_rel=True`（是否挂前后邻居关系）、`callback_manager`（默认空回调列表）、`id_func`（默认 `default_id_func`，决定节点 id 生成）。抽象方法是 `_parse_nodes`（L68-L74，本章 include 区间外）；`_aparse_nodes`（L76-L82）默认直接同步调 `_parse_nodes`，异步轨道同样是包一层。`TextSplitter`（`interface.py:210`）在其上规定 `split_text(text) -> List[str]`（L212），`_parse_nodes`（L218-L230）逐个节点调 `split_text(node.get_content())`，再交 `build_nodes_from_splits` 生成带血缘的子节点；`MetadataAwareTextSplitter`（L233）进一步要求 `split_text_metadata_aware`，切块时把 metadata 预留进块长预算。

三层接口的职责逐层收窄：`NodeParser` 定义解析器通用配置与节点产出契约，`TextSplitter` 抽象出「把一段文本切成字符串列表」的 `split_text`，`MetadataAwareTextSplitter` 再要求切块时感知 metadata、给元数据预留块长预算。子类只要实现最底层的抽象方法，上层通用逻辑（metadata 是否继承、邻居关系是否挂、id 怎么生成）都在基类完成。失败路径上，`split_text` 返回空列表时子节点不会凭空产生；解析器接受的输入是 Document 或 TextNode，管线先把文档包成单节点列表再交给变换链。

`SentenceSplitter` 的构造与参数校验如下。

**`llama-index-core/llama_index/core/node_parser/text/sentence.py · 第 68–100 行`（真实源码）**

```python
    def __init__(
        self,
        separator: str = " ",
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = SENTENCE_CHUNK_OVERLAP,
        tokenizer: Optional[Callable] = None,
        paragraph_separator: str = DEFAULT_PARAGRAPH_SEP,
        chunking_tokenizer_fn: Optional[Callable[[str], List[str]]] = None,
        secondary_chunking_regex: Optional[str] = CHUNKING_REGEX,
        callback_manager: Optional[CallbackManager] = None,
        include_metadata: bool = True,
        include_prev_next_rel: bool = True,
        id_func: Optional[Callable] = None,
    ):
        """Initialize with parameters."""
        if chunk_overlap > chunk_size:
            raise ValueError(
                f"Got a larger chunk overlap ({chunk_overlap}) than chunk size "
                f"({chunk_size}), should be smaller."
            )
        id_func = id_func or default_id_func
        callback_manager = callback_manager or CallbackManager([])
        super().__init__(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            secondary_chunking_regex=secondary_chunking_regex,
            separator=separator,
            paragraph_separator=paragraph_separator,
            callback_manager=callback_manager,
            include_metadata=include_metadata,
            include_prev_next_rel=include_prev_next_rel,
            id_func=id_func,
        )
```

`__init__`（L68）先做硬校验：`chunk_overlap > chunk_size` 直接抛 `ValueError`（L83-L87）——重叠不能比块本身还大，这是切块器最常见的参数错误。`id_func` 缺省 `default_id_func`（L88），回调管理器缺省空列表。切分函数链在 L101-L121：`_split_fns` 先按段落分隔 `paragraph_separator`（默认 `"\n\n\n"`，`constants` 与 `sentence.py:24`），再走句子分词器；`_sub_sentence_split_fns` 在长句内按 `secondary_chunking_regex`（默认 `CHUNKING_REGEX`）、空格、字符逐级回退。默认 `chunk_size` 取自 `DEFAULT_CHUNK_SIZE=1024` token（`constants.py:10`），`chunk_overlap` 默认 `SENTENCE_CHUNK_OVERLAP=200`（`sentence.py:22`）。注意 mini 默认 overlap 是 20（`mini_llamaindex/splitters.py:130`），两侧默认值不同，案例里都显式传 `chunk_size=64, chunk_overlap=8` 避免默认值干扰对照。

切块血缘由 `TextSplitter._parse_nodes` → `build_nodes_from_splits` 完成：每个子节点 SOURCE 指回原文档，相邻子节点 PREVIOUS/NEXT 互指；`include_prev_next_rel=False` 时不挂邻居关系。快照拓扑（真实第 4–8 行、mini 第 10–13 行）：每个文档的首块 `prev=无`，末块 `next=无`，中间块两者都有；SOURCE 指向的文档两侧一致（断言 1、2 为 True，快照第 38、39 行）。

切块参数的取舍：`chunk_size` 控制每块目标长度（token 口径），`chunk_overlap` 让相邻块回带尾部文本，避免句子边界被切断后语义丢失；重叠大于块长在构造期直接拒绝，否则会出现整段文本重复进块的退化。`paragraph_separator` 先按段落切，段内再按句子边界；长句内依次按正则、空格、字符回退。两侧默认值不同（真实 overlap 200、mini 20），所以案例显式传同一组参数；分词算法不同导致块数不做相等断言，只比血缘拓扑与节点归属。

去重策略枚举与管线处理段如下。

**`llama-index-core/llama_index/core/ingestion/pipeline.py · 第 242–259 行`（真实源码）**

```python
class DocstoreStrategy(str, Enum):
    """
    Document de-duplication de-deduplication strategies work by comparing the hashes or ids stored in the document store.
       They require a document store to be set which must be persisted across pipeline runs.

    Attributes:
        UPSERTS:
            ('upserts') Use upserts to handle duplicates. Checks if the a document is already in the doc store based on its id. If it is not, or if the hash of the document is updated, it will update the document in the doc store and run the transformations.
        DUPLICATES_ONLY:
            ('duplicates_only') Only handle duplicates. Checks if the hash of a document is already in the doc store. Only then it will add the document to the doc store and run the transformations
        UPSERTS_AND_DELETE:
            ('upserts_and_delete') Use upserts and delete to handle duplicates. Like the upsert strategy but it will also delete non-existing documents from the doc store

    """

    UPSERTS = "upserts"
    DUPLICATES_ONLY = "duplicates_only"
    UPSERTS_AND_DELETE = "upserts_and_delete"
```

`DocstoreStrategy`（L242）三值：`UPSERTS`（L257，按 id + 哈希比对，未见过或哈希变了才更新并重跑变换）、`DUPLICATES_ONLY`（L258，只按哈希判断重复，已存在才不处理）、`UPSERTS_AND_DELETE`（L259，在 upsert 基础上删掉本次已不存在的旧文档）。docstring（L243-L253）明确：策略依赖跨管线运行的持久化 docstore，靠比对存储的哈希或 id 工作。

**`llama-index-core/llama_index/core/ingestion/pipeline.py · 第 451–507 行`（真实源码）**

```python
    def _handle_duplicates(
        self,
        nodes: Sequence[BaseNode],
    ) -> Sequence[BaseNode]:
        """Handle docstore duplicates by checking all hashes."""
        assert self.docstore is not None

        existing_hashes = self.docstore.get_all_document_hashes()
        current_hashes: set[str] = set()
        nodes_to_run = []
        for node in nodes:
            if node.hash not in existing_hashes and node.hash not in current_hashes:
                self.docstore.set_document_hash(node.id_, node.hash)
                nodes_to_run.append(node)
                current_hashes.add(node.hash)

        return nodes_to_run

    def _handle_upserts(
        self,
        nodes: Sequence[BaseNode],
    ) -> Sequence[BaseNode]:
        """Handle docstore upserts by checking hashes and ids."""
        assert self.docstore is not None

        doc_ids_from_nodes = set()
        deduped_nodes_to_run = []
        for node in nodes:
            ref_doc_id = node.ref_doc_id if node.ref_doc_id else node.id_
            doc_ids_from_nodes.add(ref_doc_id)
            existing_hash = self.docstore.get_document_hash(ref_doc_id)
            if not existing_hash:
                # document doesn't exist, so add it
                deduped_nodes_to_run.append(node)
            elif existing_hash and existing_hash != node.hash:
                self.docstore.delete_ref_doc(ref_doc_id, raise_error=False)

                if self.vector_store is not None:
                    self.vector_store.delete(ref_doc_id)

                deduped_nodes_to_run.append(node)
            else:
                continue  # document exists and is unchanged, so skip it

        if self.docstore_strategy == DocstoreStrategy.UPSERTS_AND_DELETE:
            # Identify missing docs and delete them from docstore and vector store
            existing_doc_ids_before = set(
                self.docstore.get_all_document_hashes().values()
            )
            doc_ids_to_delete = existing_doc_ids_before - doc_ids_from_nodes
            for ref_doc_id in doc_ids_to_delete:
                self.docstore.delete_document(ref_doc_id)

                if self.vector_store is not None:
                    self.vector_store.delete(ref_doc_id)

        return deduped_nodes_to_run
```

`_handle_duplicates`（L451）取 `get_all_document_hashes()` 已有哈希集合，节点 hash 既不在已有集合、也不在本轮当前集合里，才登记哈希并进入待跑列表（L461-L465）；这是 DUPLICATES_ONLY 路径。`_handle_upserts`（L469）以 `ref_doc_id`（缺省取 `node.id_`）定位旧记录：无记录直接入列；哈希变了先 `delete_ref_doc`（L486）并在有向量库时 `vector_store.delete`（L488-L489），再入列；未变则 `continue` 跳过（L492-L493）。`UPSERTS_AND_DELETE` 额外计算「旧有、本次未出现」的 doc_id 集合并删除（L495-L505）。管线 `run`（L539）在 docstore 存在但 vector_store 为 None 时，upsert/delete 语义回退 `duplicates_only` 并发 UserWarning（L574-L588），快照第 41 行已知差异亦记录这一回退口径。

三策略的适用场景：`DUPLICATES_ONLY` 最保守，只按哈希跳过重复，不删旧记录，适合只追加的语料；`UPSERTS` 按 id 与哈希识别变更，文档更新后删旧节点重跑；`UPSERTS_AND_DELETE` 再额外清掉本次已不存在的旧文档，适合目录与 docstore 保持一一对应。策略生效的前提是 docstore 跨运行持久化，否则没有旧哈希可比对。docstore 存在但向量库为空时，upsert/delete 缺少可删的向量，真实侧回退 `duplicates_only`；这也是快照第 41 行记录的回退口径。

实际工程里选策略前先问语料是否会被删除或更新：只追加用 duplicates_only，会更新用 upserts，需要目录与库严格对齐才用 upserts_and_delete；没有持久化 docstore 时，策略之间的差异无法体现，重复识别也无从比对历史哈希。

缓存侧，真实 `IngestionCache`（`ingestion/cache.py:17`）底层是 SimpleKVStore，`put` 把节点序列化成 JSON 存 `nodes` 键（L27-L34），`get` 反序列化回节点（L36-L46）；缓存键由节点内容与 transformation 配置串接后求 sha256（`pipeline.py:58-L69` `get_transformation_hash`）。失效条件上，`nodes_str` 取全部 metadata 模式下的节点内容（L62-L64），`transform_string` 来自 `transformation.to_dict()` 经 `remove_unstable_values` 过滤后的配置快照（L66-L67）：切块器 `chunk_size`、`chunk_overlap` 等参数或 transformation 类型发生变化，都会进哈希从而缓存 miss；代价是配置快照要序列化进哈希、键计算略重，但换来参数变更后不会误命中旧结果。mini 对照如下。

**`mini_llamaindex/splitters.py · 第 127–152 行`（mini 内核）**

```python
class SentenceSplitter(_Transform):
    """按句子偏好切块的节点解析器（真实：``text/sentence.py`` 同名类）。"""

    def __init__(self, chunk_size: int = 1024, chunk_overlap: int = 20) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split_text(self, text: str) -> list[str]:
        return split_text(text, self.chunk_size, self.chunk_overlap)

    def get_nodes_from_documents(
        self, documents: list[Document], show_progress: bool = False
    ) -> list[TextNode]:
        nodes: list[TextNode] = []
        for doc in documents:
            doc_info = doc.as_related_node_info()
            prev: Optional[TextNode] = None
            for piece in self.split_text(doc.text):
                node = TextNode(text=piece, metadata=dict(doc.metadata))
                node.relationships[NodeRelationship.SOURCE] = doc_info
                if prev is not None:
                    node.relationships[NodeRelationship.PREVIOUS] = prev.as_related_node_info()
                    prev.relationships[NodeRelationship.NEXT] = node.as_related_node_info()
                nodes.append(node)
                prev = node
        return nodes
```

mini `SentenceSplitter`（L127）只保留 `chunk_size=1024, chunk_overlap=20` 两参数；`get_nodes_from_documents`（L137）逐文档切块：先取文档 `as_related_node_info()`（L142），每片文本建 `TextNode`、metadata 复制文档 metadata（L145），SOURCE 挂文档（L146），有前驱时 PREVIOUS/NEXT 互指（L147-L149）。mini 切句按 `。！？.!?` 与换行边界（`splitters.py:30`），重叠为 token 级回带上一块尾部；真实侧用 nltk punkt 多级回退，所以两侧块数与每块长度不做相等断言（快照第 3、9 行：真实 5 块、mini 4 块）。

mini 管线的去重分支与缓存写入如下。

**`mini_llamaindex/ingestion.py · 第 97–125 行`（mini 内核）**

```python
        for doc in documents:
            doc_hash = doc.hash()
            doc_id = getattr(doc, "doc_id", None) or doc.node_id

            # 1) docstore 去重（对齐真实 ingestion/pipeline.py 的 _handle_duplicates / _handle_upserts）：
            #    - UPSERTS / DUPLICATES_ONLY：docstore 里已有同内容哈希 → 跳过（duplicates_skipped += 1）
            #    - UPDATE：按 doc_id 查旧哈希；有旧记录先删旧节点（docstore + vector_store）再重算
            if self.docstore is not None:
                if self.docstore_strategy == DocstoreStrategy.UPDATE:
                    # 先按 doc_id 找旧记录；找不到（Document 每次实例化换 id）再按内容哈希找
                    # 上一次由管线登记、且带子节点的文档记录
                    old_doc_id = None
                    if self.docstore.get_document_hash(doc_id) is not None:
                        old_doc_id = doc_id
                    else:
                        for k, h in self.docstore.doc_hashes.items():
                            if h == doc_hash and k in self.docstore.ref_doc_info:
                                old_doc_id = k
                                break
                    if old_doc_id is not None:
                        old_ids = set(self.docstore.ref_doc_info.get(old_doc_id, set()))
                        if old_doc_id in self.docstore.docs:
                            old_ids.add(old_doc_id)
                        self.docstore.delete_document(old_doc_id, raise_error=False)
                        if self.vector_store is not None and hasattr(self.vector_store, "delete_nodes") and old_ids:
                            self.vector_store.delete_nodes(sorted(old_ids))
                elif doc_hash in self.docstore.get_all_document_hashes():
                    report["duplicates_skipped"] += 1
                    continue
```

mini `run`（L83 起）逐文档处理：`doc_hash = doc.hash()`（L98）。UPDATE 策略先按 `doc_id` 查旧记录，找不到再按内容哈希在 `ref_doc_info` 里找带子节点的旧记录（L105-L115），找到后删旧节点并清向量库（L116-L122）；UPSERTS / DUPLICATES_ONLY 路径下，`doc_hash in get_all_document_hashes()` 即跳过并 `duplicates_skipped += 1`（L123-L125）。

**`mini_llamaindex/ingestion.py · 第 127–157 行`（mini 内核）**

```python
            # 2) 缓存：命中则不重跑 transformations
            cache_key = self._cache_key(doc_hash)
            cached = self.cache.get(cache_key)
            if cached is not None:
                nodes = cached
                report["cache_hits"] += 1
            else:
                nodes: list[Document | TextNode] = [doc]
                for transformation in self.transformations:
                    nodes = transformation.transform(nodes)
                self.cache.put(cache_key, nodes)

            # 3) 写 docstore（节点库 node_id → node；血缘 ref_doc_id 由 docstore 侧登记），
            #    并把「文档 → 内容哈希」登记进去，供下次去重按哈希命中
            if self.docstore is not None:
                self.docstore.add_documents(nodes)
                self.docstore.set_document_hash(doc_id, doc_hash)

            # 4) 有向量库且有 embedding 模型时，向量化并写入向量库
            if self.vector_store is not None and self.embed_model is not None:
                embeddings = [
                    self.embed_model.get_text_embedding(node.get_content("embed"))
                    for node in nodes
                ]
                self.vector_store.add(nodes, embeddings)

            out.extend(nodes)

        report["nodes_out"] = len(out)
        self.last_report = report
        return out
```

缓存键 `f"{transform_name}:{doc_hash}"`（L79-L81），`transform_name` 只由各 transformation 的 `type(t).__name__` 拼成（L80），不含任何参数配置；`cache.get` 命中就直接取缓存节点、`cache_hits += 1`（L129-L132）；未命中顺次调 `transformation.transform(nodes)` 并回填缓存（L133-L137）。与真实侧的不对称代价：mini 缓存键只认类名与文档哈希，切块器参数改了但类名没变，旧缓存仍会被误命中；真实侧把配置快照进哈希，参数变更即 miss。随后写 docstore：`add_documents(nodes)` 并 `set_document_hash(doc_id, doc_hash)`（L141-L143）；有向量库与 embedding 模型时逐节点 `get_text_embedding(node.get_content("embed"))` 后 `vector_store.add`（L146-L151）。运行后 `last_report` 记录 `documents / cache_hits / duplicates_skipped / nodes_out`（L89-L94、L155）。快照第 24–26 行：mini 第二次运行 `duplicates_skipped=6`、`nodes_out=0`、`cache_hits=0`——重复文档在去重阶段就被跳过，没走到缓存。

解析器对外有两个入口：`get_nodes_from_documents(documents)` 面向文档列表，`transform(nodes)` 面向管线，接受 Document 或 TextNode；mini `_Transform.transform`（`splitters.py:122-L124`）只是把输入包成列表再调 `get_nodes_from_documents`。真实 `IngestionCache` 底层是 SimpleKVStore，可 `persist` 到目录（`cache.py:55-L62`），`from_persist_path` 重载（L64-L75）；mini 缓存是进程内 dict，不落盘。`run` 的 `num_workers>1` 时真实侧走 `multiprocessing.Pool` spawn 多进程分批（`pipeline.py:606-L619`），本教程案例均为单进程顺序执行。节点入参上，`include_metadata` 控制切分后是否继承文档 metadata，`include_prev_next_rel` 控制是否挂邻居关系，`id_func` 缺省用文档 hash 派生节点 id——这些开关在真实 `NodeParser` 与 `TextSplitter` 基类中定义，mini 只实现默认行为。

半写失败路径要单独交代：两侧写库都不是事务，没有回滚、幂等补偿或两阶段提交，中途崩溃会留下不一致状态，且两侧写库顺序相反。真实侧先 `vector_store.add`（`pipeline.py:650-L653`，仅加入 embedding 非 None 的节点）再 `_update_docstore`（L655-L660）；若写向量库后、更新 docstore 前崩溃，docstore 未登记哈希与 id，重跑会把该文档当作未处理重新变换并再写一次向量库，向量侧可能残留上一轮未删除的重复节点，需先手动清掉向量库旧节点再重跑。mini 侧先 `add_documents` 并 `set_document_hash`（`ingestion.py:141-L143`）再 `vector_store.add`（L146-L151）；若 docstore 已登记哈希、向量库写入前崩溃，重跑按 `doc_hash` 命中去重直接跳过，向量侧永久缺这批节点、不会自动补写，恢复只能手动清 docstore 对应哈希后重跑。排查这类半写时，先分别核对 docstore 哈希集合与向量库节点数是否一致，再按两侧写库顺序判断缺的是哪一侧，不要默认重跑一次就能自愈。

管线一次 `run` 的前段顺序两侧一致：先 docstore 去重（按哈希或 id 判定已处理），再查摄取缓存，未命中才顺次执行各 transformation；末段写库顺序相反——真实侧先写向量库再更新 docstore，mini 侧先写 docstore 再写向量库，两侧都没有事务回滚。报告字段记录输入文档数、缓存命中数、重复跳过数与本次产出节点数。两侧对齐点是去重—缓存—变换的前段顺序与血缘挂接；未对齐点是策略枚举、缓存键口径、哈希算法与末段写库顺序。缓存可持久化的真实侧重启后仍能命中历史结果，mini 缓存随进程结束清空。

### 四、动手验证

命令（工程根目录 PowerShell，真实侧自动走 `.venv`）：

```powershell
python demos\run_all.py --check demo_05
```

快照 `outputs\expected\demo_05_splitting_pipeline.txt` 关键行：

1）切块（第 3–13 行）：真实侧 5 块（块 0 `ref=d_harness` 字符数 32 前驱无后继有；块 1 50 前驱有后继有；块 2 42 前驱有后继无；块 3 `ref=d_alum` 49 前驱无后继有；块 4 44 前驱有后继无）；mini 侧 4 块（token 数 49 / 53 / 38 / 48，邻居拓扑同真实）。
2）管线两次运行（第 16–26 行）：真实第一次产出 6 节点、docstore 6；第二次产出 0、docstore 仍 6；mini 第一次 6、docstore 6；第二次 0、docstore 6；mini 第二次 `duplicates_skipped=6`、`nodes_out=0`、`cache_hits=0`。
3）策略枚举（第 29–32 行）：真实取值 `['upserts', 'duplicates_only', 'upserts_and_delete']`，无 UPDATE；mini 取值 `['upserts', 'duplicates_only', 'update']`，有 UPDATE。
4）断言（第 38–40 行）：SOURCE 指向一致、首尾块拓扑一致、第二次运行后 docstore 节点数不增加、两侧第二次产出均为 0；第 41 行记录已知差异（分词器/切块算法不同不比对块数；策略枚举口径；哈希口径真实 sha256(text+metadata) vs mini md5(text)）。

预期—实测—排查：先看切块拓扑是否符合「首块无前驱、末块无后继、SOURCE 指回文档」，再看两次运行的产出节点数。第二次运行仍产出节点，先查 docstore 是否持久化、文档哈希是否因 metadata 易变字段而每次不同；`cache_hits` 偏高或偏低要先看去重是否先于缓存生效。块数与每块长度两侧不做相等断言，对照只比邻居拓扑、SOURCE 归属与产出节点数；策略枚举对不上时，先确认用的是真实三值还是 mini 的 update 取值。

### 五、自测题与答案

1）机制题：`SentenceSplitter` 对 `chunk_overlap` 与 `chunk_size` 的关系有什么硬校验？默认块长与重叠各是多少？
答：真实 `sentence.py:83-L87`，`chunk_overlap > chunk_size` 抛 `ValueError("Got a larger chunk overlap ... than chunk size ...")`。默认 `chunk_size=DEFAULT_CHUNK_SIZE=1024` token（`constants.py:10`），`chunk_overlap=SENTENCE_CHUNK_OVERLAP=200`（`sentence.py:22`）；段落分隔默认 `"\n\n\n"`，长句内按正则、空格、字符逐级回退。mini 默认 overlap 为 20（`splitters.py:130`），案例对照时两侧都显式传 64 / 8。

2）机制题：`IngestionPipeline` 一次 `run` 的处理顺序是什么？缓存命中与 docstore 去重谁先谁后？
答：顺序为：先 docstore 去重（`_handle_duplicates` / `_handle_upserts`，按哈希或 id 判定已处理），再查 `IngestionCache` 命中与否，未命中才顺次执行各 transformation，最后写 docstore（登记文档哈希）与向量库。mini 实现见 `ingestion.py:104-L137`：去重 continue 之后才到缓存 L129。快照第 24–26 行第二次运行 `duplicates_skipped=6`、`cache_hits=0`，正说明重复文档死在去重阶段，没有进入缓存。

3）失败现场排障：你把同一批文档喂给管线两次，第二次 `nodes_out` 不为 0，docstore 节点数也翻了一倍；检查发现文档正文没变，只是 metadata 里多了个每次运行都变的 `run_timestamp`。请定位根因并给出修复。
答：根因在哈希口径：真实 `TextNode.hash`（`schema.py:801-L803`）把 `str(text) + str(metadata)` 一起进 sha256，metadata 里的易变时间戳让哈希每次不同，upsert/重复判定都视为新文档；mini `hash()`（`schema.py:208-L210`）虽只对 text，但管线登记的文档哈希同样会随易变字段口径失配。修复：把 `run_timestamp` 这类易变状态移出 metadata（放管线日志或独立状态表），metadata 只保留稳定业务标签；随后清空旧 docstore 重跑，再观察第二次 `nodes_out=0`（快照第 18、22 行口径）。

4）面试追问：真实 `UPSERTS_AND_DELETE` 与 mini `UPDATE` 是不是一回事？真实为什么没有独立 `UPDATE` 策略？
答：不是一回事。真实三值是 `upserts / duplicates_only / upserts_and_delete`（`pipeline.py:257-L259`）：`upserts` 按 id+哈希比对更新，`upserts_and_delete` 额外删除本次缺失的旧文档；`UPDATE` 在真实侧不是枚举值，更新语义并入了 `upserts` 的「哈希变了先删旧再重算」（`pipeline.py:485-L491`）。mini 把「删旧重建」独立成 `update` 策略（`ingestion.py:29`），先按 doc_id、再按内容哈希找旧记录，删旧节点后重算（`ingestion.py:105-L122`）。快照第 29–32 行两侧策略集合不同：真实无 UPDATE、mini 无 `upserts_and_delete`；选策略时要按「是否需要清理消失的文档」与「是否允许就地更新」两个维度对照，不能按名字直译。

# 第二篇 向量化、索引与存储（组成 3–5）

本篇承接第一篇的数据基元与摄取：文档已经变成 `TextNode`，接下来要解决三件事——把文本变成可比较的向量（组成 3）、把节点组织成可检索的索引结构（组成 4）、把这些节点与向量可靠地落盘并支持增量更新（组成 5）。第 6–7 章讲向量化与全局配置注入，第 8–9 章讲索引编制管线与四种索引结构的选型代价，第 10–11 章讲持久化、重载与增删改。本篇所有案例均离线可跑，真实侧用 `demos/_support.py` 的 `DeterministicEmbedding`，mini 侧用 `mini_llamaindex.MockEmbedding`，两条轨道的哈希袋词向量算法逐位一致，检索分数对齐到 4 位小数。

## 第 6 章 Embedding：从文本到向量与批量边界

### 一、本章目标与前置

1）讲清 `BaseEmbedding` 的四个对外方法与两个抽象钩子：文本向量、查询向量、批量文本向量、多查询聚合向量各自的契约与默认行为。
2）区分真实侧与 mini 侧的抽象深度：真实侧另有异步全套、进度条、回调、embedding 缓存、限流器；mini 侧只保留四个同步方法。
3）理解本教程为什么不用真实内置的 `MockEmbedding`：它对所有文本返回同一个常量向量，检索排序在数学上等价于随机，不能用来观察 RAG 链路。
4）掌握哈希袋词向量（hash bag-of-words）的构造规则：token 切分、md5 哈希映射到维、带符号累加、L2 归一化、四舍五入到 4 位小数。
5）能用快照里的三对余弦分数（1.0 / 0.3576 / -0.0858）验证两侧算法逐位一致。

前置章节：第 2 章 `TextNode` / `BaseNode`；第 5 章切分后节点进入索引前的最后一步就是向量化。对应案例：`demo_06_embeddings.py`；对应 RAG 组成编号 3（向量化 Embedding）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 嵌入模型 | Embedding Model | 把文本映射为定长浮点向量的模型；真实侧基类 `BaseEmbedding`，`embed_batch_size` 默认 `DEFAULT_EMBED_BATCH_SIZE`，取值范围 `gt=0, le=2048`。 |
| 文本向量 | Text Embedding | 对入库文档文本计算的向量；入口 `get_text_embedding(text)`，最终落在子类抽象钩子 `_get_text_embedding`。 |
| 查询向量 | Query Embedding | 对查询语句计算的向量；入口 `get_query_embedding(query)`，落在 `_get_query_embedding`；许多模型会给查询文本前置指令模板，文档与查询走不同钩子。 |
| 批量向量 | Batch Embedding | 一次输入多条文本、分批 flush 的向量列表；`get_text_embedding_batch(texts, show_progress=False)`，按 `embed_batch_size` 切批。 |
| 聚合向量 | Aggregated Embedding | 多条查询向量先求均值再归一化；`get_agg_embedding_from_queries(queries, agg_fn=None)`，默认聚合函数 `mean_agg`。 |
| 余弦相似度 | Cosine Similarity | 点积除以两个范数之积；默认 `SimilarityMode.DEFAULT = "cosine"`，取值区间 `[-1, 1]`，自相似为 1.0。 |
| 哈希袋词向量 | Hashed Bag-of-Words | 教学用离线算法：token 经 md5 取前 8 位十六进制转整数，`h % dim` 定位、`((h>>8)&1)` 决定正负号，累加后 L2 归一化，分量 `round(x, 4)`。 |

### 三、真实源码逐段讲解

真实源码在 `llama-index-core/llama_index/core/base/embeddings/base.py`（注意：**不在** `llama_index/core/embeddings/base.py`，后者不存在；`llama_index/core/embeddings/__init__.py` 只是把 `base/embeddings/base.py` 再导出）。mini 对应在 `mini_llamaindex/embeddings.py`。

先看相似度枚举与相似度函数。`SimilarityMode` 定义了三种口径：余弦（默认）、点积、欧氏距离（返回负距离以保持与余弦一致的排序方向）。`mean_agg` 是多条向量的默认聚合：先转 numpy 数组按列求均值再转回 list。`similarity` 函数在余弦分支里先算点积、再算两个范数之积，相除得到余弦；零范数场景由调用方保证。

**`llama-index-core/llama_index/core/base/embeddings/base.py · 第 39–69 行`（真实源码）**

```python
class SimilarityMode(str, Enum):
    """Modes for similarity/distance."""

    DEFAULT = "cosine"
    DOT_PRODUCT = "dot_product"
    EUCLIDEAN = "euclidean"


def mean_agg(embeddings: List[Embedding]) -> Embedding:
    """Mean aggregation for embeddings."""
    if not embeddings:
        raise ValueError("No embeddings to aggregate")

    return np.array(embeddings).mean(axis=0).tolist()


def similarity(
    embedding1: Embedding,
    embedding2: Embedding,
    mode: SimilarityMode = SimilarityMode.DEFAULT,
) -> float:
    """Get embedding similarity."""
    if mode == SimilarityMode.EUCLIDEAN:
        # Using -euclidean distance as similarity to achieve same ranking order
        return -float(np.linalg.norm(np.array(embedding1) - np.array(embedding2)))
    elif mode == SimilarityMode.DOT_PRODUCT:
        return np.dot(embedding1, embedding2)
    else:
        product = np.dot(embedding1, embedding2)
        norm = np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
        return product / norm
```

余弦相似度只看方向不看长度：两个向量夹角为 0 时值为 1.0（自相似，快照第 15 行），方向相反时为 -1.0，正交时为 0；点积口径则同时受向量长度影响，长文本天然点积偏大，所以需要归一化后再比较。欧氏分支返回的是负距离：`-‖a-b‖`，距离越近值越大，排序方向与余弦一致，避免调用方拿到正数距离后还要自己反转。`mean_agg` 先 `np.array(embeddings).mean(axis=0)` 按列求均值，再 `.tolist()` 转回 Python list；空列表直接抛 `ValueError("No embeddings to aggregate")`，这是聚合入口唯一的显式失败分支。真实侧相似度计算走 numpy，mini 侧走纯 Python 点积与范数，两条轨道在归一化后结果对齐到 4 位小数（快照第 17、20、23 行三对一致均为 `True`）。

`get_agg_embedding_from_queries` 是多查询聚合入口：先逐条调 `get_query_embedding` 拿到向量列表，再交给 `agg_fn`（缺省 `mean_agg`）。真实侧同时提供异步镜像 `aget_agg_embedding_from_queries`，mini 只保留同步版本。

**`llama-index-core/llama_index/core/base/embeddings/base.py · 第 251–259 行`（真实源码）**

```python
    def get_agg_embedding_from_queries(
        self,
        queries: List[str],
        agg_fn: Optional[Callable[..., Embedding]] = None,
    ) -> Embedding:
        """Get aggregated embedding from multiple queries."""
        query_embeddings = [self.get_query_embedding(query) for query in queries]
        agg_fn = agg_fn or mean_agg
        return agg_fn(query_embeddings)
```

聚合场景出现在查询扩展之后：同一问题被改写成多条等价查询（第 14 章 HyDE、第 17 章 QueryFusion 都会用到多条查询向量），如果逐条检索再合并结果，召回列表会重复；先把多条查询向量聚成一条再检索，等于在向量空间里取一个「平均意图方向」。默认聚合是先求算术均值，再由调用侧按需要重新归一化；`agg_fn` 参数允许替换成最大值向量、加权均值等口径。注意均值向量不一定保持原范数，下游若做余弦比较可以不再归一化，但做点积比较就必须先补归一化，否则平均长度会拉低分数。真实侧异步镜像 `aget_agg_embedding_from_queries` 逐条 `await` 查询向量再聚合，mini 侧没有异步轨道。

再看批量入口。`get_text_embedding_batch` 维护一个 `cur_batch` 缓冲区：遍历文本、追加进当前批，遇到「最后一条」或「批大小达到 `embed_batch_size`」就 flush 一次。每次 flush 才发一次模型调用（真实侧还有 `_get_text_embeddings_cached` 走缓存分支、`rate_limiter.acquire()` 走限流），并通过 dispatcher 发 `EmbeddingStartEvent` / `EmbeddingEndEvent`。mini 版简化：没有批大小切分、没有进度条、没有回调与缓存，直接对每条文本调 `get_text_embedding`。

**`llama-index-core/llama_index/core/base/embeddings/base.py · 第 486–535 行`（真实源码）**

```python
    def get_text_embedding_batch(
        self,
        texts: List[str],
        show_progress: bool = False,
        **kwargs: Any,
    ) -> List[Embedding]:
        """Get a list of text embeddings, with batching."""
        cur_batch: List[str] = []
        result_embeddings: List[Embedding] = []

        queue_with_progress = enumerate(
            get_tqdm_iterable(texts, show_progress, "Generating embeddings")
        )

        model_dict = self.to_payload()
        for idx, text in queue_with_progress:
            cur_batch.append(text)
            if idx == len(texts) - 1 or len(cur_batch) == self.embed_batch_size:
                # flush
                dispatcher.event(
                    EmbeddingStartEvent(
                        model_dict=model_dict,
                    )
                )
                with self.callback_manager.event(
                    CBEventType.EMBEDDING,
                    payload={EventPayload.SERIALIZED: model_dict},
                ) as event:
                    if self.rate_limiter is not None:
                        self.rate_limiter.acquire()
                    if not self.embeddings_cache:
                        embeddings = self._get_text_embeddings(cur_batch)
                    elif self.embeddings_cache is not None:
                        embeddings = self._get_text_embeddings_cached(cur_batch)
                    result_embeddings.extend(embeddings)
                    event.on_end(
                        payload={
                            EventPayload.CHUNKS: cur_batch,
                            EventPayload.EMBEDDINGS: embeddings,
                        },
                    )
                dispatcher.event(
                    EmbeddingEndEvent(
                        chunks=cur_batch,
                        embeddings=embeddings,
                    )
                )
                cur_batch = []

        return result_embeddings
```

批量边界由两个条件共同决定：`idx == len(texts) - 1`（最后一条）或 `len(cur_batch) == self.embed_batch_size`（批满）。`embed_batch_size` 默认 `DEFAULT_EMBED_BATCH_SIZE = 10`（`constants.py` 第 8 行），字段约束 `gt=0, le=2048`；超过 2048 会被 pydantic 校验拦下。批大小的取舍是：批越大，模型调用次数越少、吞吐越高，但单批内任一条失败会拖垮整批，长文本场景还可能撞模型上下文上限；批越小，失败重试粒度越细，但往返次数与限流压力上升。真实侧每次 flush 先经 `rate_limiter.acquire()` 取令牌，再判断 `embeddings_cache` 是否命中：命中走 `_get_text_embeddings_cached`，未命中调 `_get_text_embeddings(cur_batch)`；两条事件经 dispatcher 发出供观测层打点。`show_progress` 只控制 `get_tqdm_iterable` 的进度条显示，不改变向量内容与批边界。mini 版简化：没有批大小切分、没有进度条、没有回调与缓存，直接对每条文本调 `get_text_embedding`，返回顺序与输入顺序一致。

`MockEmbedding` 的坑必须单独看。它的 `_get_vector` 直接返回 `[0.5] * self.embed_dim`：文本参数完全不参与计算，两段完全不同的文本拿到的是同一个向量。快照第 26–27 行实测：前 3 维 `[0.5, 0.5, 0.5]`，两段不同文本向量相同为 `True`。在这种向量上算余弦，任何两条文本的相似度都是 1.0，排序没有信息量——所以本教程两条轨道都改用哈希袋词向量。

**`llama-index-core/llama_index/core/embeddings/mock_embed_model.py · 第 10–46 行`（真实源码）**

```python
class MockEmbedding(BaseEmbedding):
    """
    Mock embedding.

    Used for token prediction.

    Args:
        embed_dim (int): embedding dimension

    """

    embed_dim: int

    def __init__(self, embed_dim: int, **kwargs: Any) -> None:
        """Init params."""
        super().__init__(embed_dim=embed_dim, **kwargs)

    @classmethod
    def class_name(cls) -> str:
        return "MockEmbedding"

    def _get_vector(self) -> List[float]:
        return [0.5] * self.embed_dim

    async def _aget_text_embedding(self, text: str) -> List[float]:
        return self._get_vector()

    async def _aget_query_embedding(self, query: str) -> List[float]:
        return self._get_vector()

    def _get_query_embedding(self, query: str) -> List[float]:
        """Get query embedding."""
        return self._get_vector()

    def _get_text_embedding(self, text: str) -> List[float]:
        """Get text embedding."""
        return self._get_vector()
```

这个坑要从数学上讲清：向量 `[0.5]*d` 与自身的点积是 `0.25*d`，范数是 `0.5*√d`，余弦恒为 1.0；任意两段不同文本拿到同一个向量，两两余弦都是 1.0，向量空间里所有文本挤在同一个点上，top-k 召回退化为按入库顺序返回。`_get_query_embedding` 与 `_get_text_embedding` 都转调同一个 `_get_vector`，异步钩子 `_aget_query_embedding` / `_aget_text_embedding` 同样返回常量。它的设计用途是「token 预测」与单元测试占位，不是生产检索；旧教程若拿它演示向量检索，看到的排序结果没有参考价值。快照第 27 行实测两段不同文本向量相同为 `True`，第 28 行对照 mini 侧前 3 维 `[-0.1715, 0.0, 0.0]`，非常量。

mini 侧的哈希袋词向量与 `demos/_support.py` 的 `hashed_embedding` 逐位一致。token 规则是正则 `[a-z0-9_]+|[一-鿿]` 对 `text.lower()` 取词；每个 token 的 md5 前 8 位十六进制转整数 `h`，`h % dim` 落到某一维，`((h >> 8) & 1) == 0` 记 `+1` 否则记 `-1`；累加完若范数为零返回全零，否则各分量除以范数并 `round(..., 4)`。`cosine_similarity` 是纯 Python 点积/范数，任一零向量返回 0.0，结果同样 `round(..., 4)`。

**`mini_llamaindex/embeddings.py · 第 19–42 行`（mini 内核）**

```python
def hashed_embedding(text: str, dim: int = 16) -> list[float]:
    """哈希袋词向量：每个 token 用 md5 映射到某一维并带符号累加，再 L2 归一化。

    - 符号：``md5(tok)`` 前 8 位十六进制转整数 ``h``，``((h >> 8) & 1) == 0`` 为 +1，否则 -1；
    - 全零向量返回全零；非零向量各分量除以 L2 范数后 ``round(..., 4)``。
    """
    vec = [0.0] * dim
    for tok in tokenize(text):
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:8], 16)
        vec[h % dim] += 1.0 if ((h >> 8) & 1) == 0 else -1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return [0.0] * dim
    return [round(v / norm, 4) for v in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """余弦相似度：点积 / (|a|·|b|)；任一零向量返回 0.0；结果 ``round(..., 4)``。"""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return round(dot / (norm_a * norm_b), 4)
```

哈希袋词向量属于「稀疏向量哈希到固定维」的简化模型：每个 token 不单独占一维，而是经 md5 散列到 `dim` 维之一，同维正负号抵消后累加。这带来两个工程特性：一是维度固定，`dim` 越小冲突越多、区分度越差，案例统一用 16 维；二是可解释性弱于传统词袋，无法直接说出「第 3 维对应哪个词」，但胜在离线、确定性强、不依赖词典。符号位取 `((h >> 8) & 1)`：hash 整数第 8 位为 0 记 `+1`、为 1 记 `-1`，让同维冲突的两个词倾向于互相抵消而不是叠加；若全部记正号，同义词与无关词的冲突会混在一起。归一化在累加之后做：先算 L2 范数，范数为零（空文本或 token 全未命中）返回全零向量，否则各分量除范数并 `round(..., 4)`；`cosine_similarity` 任一向量为零返回 0.0，避免除零。token 规则与真实侧 `DeterministicEmbedding` 共用 `demos/_support.py` 同一套正则，所以两侧同一文本逐位相等（快照第 5 行）。

mini 的 `BaseEmbedding` 与真实侧同名类对齐：四个方法签名一致，但只有 `get_text_embedding`、`get_query_embedding` 两个方法在基类抛 `NotImplementedError`，由 `MockEmbedding` 覆写；批量与聚合方法带默认实现。`MockEmbedding(embed_dim=16)` 把文本与查询都交给 `hashed_embedding`，所以 `get_query_embedding` 与 `get_text_embedding` 在本算法下结果相同——快照第 11–12 行实测两侧 `get_query==get_text` 均为 `True`。

**`mini_llamaindex/embeddings.py · 第 45–83 行`（mini 内核）**

```python
class BaseEmbedding:
    """Embedding 抽象基类（真实：``base/embeddings/base.py`` 同名类）。"""

    def get_text_embedding(self, text: str) -> list[float]:
        raise NotImplementedError

    def get_query_embedding(self, query: str) -> list[float]:
        raise NotImplementedError

    def get_text_embedding_batch(
        self, texts: list[str], show_progress: bool = False
    ) -> list[list[float]]:
        """批量文本向量（真实：``get_text_embedding_batch``，含进度条回调，mini 省略）。"""
        return [self.get_text_embedding(text) for text in texts]

    def get_agg_embedding_from_queries(self, queries: list[str]) -> list[float]:
        """多条查询向量取均值后再 L2 归一化（真实：``mean_agg`` 聚合口径）。"""
        if not queries:
            return []
        embeddings = [self.get_query_embedding(q) for q in queries]
        dim = len(embeddings[0])
        mean_vec = [sum(e[d] for e in embeddings) / len(embeddings) for d in range(dim)]
        norm = math.sqrt(sum(v * v for v in mean_vec))
        if norm == 0.0:
            return [0.0] * dim
        return [round(v / norm, 4) for v in mean_vec]


class MockEmbedding(BaseEmbedding):
    """离线哈希袋词向量（真实 ``MockEmbedding`` 为常量向量，mini 替换为本算法）。"""

    def __init__(self, embed_dim: int = 16) -> None:
        self.embed_dim = embed_dim

    def get_text_embedding(self, text: str) -> list[float]:
        return hashed_embedding(text, self.embed_dim)

    def get_query_embedding(self, query: str) -> list[float]:
        return hashed_embedding(query, self.embed_dim)
```

接口契约上，mini 的四个方法与真实侧同名同参：`get_text_embedding`、`get_query_embedding`、`get_text_embedding_batch(texts, show_progress=False)`、`get_agg_embedding_from_queries(queries)`；基类只有前两个单条方法抛 `NotImplementedError`，批量方法（列表推导逐条调）与聚合方法（逐条查询向量取均值后再 L2 归一化）都有默认实现。与真实侧的差距集中在横切层：mini 没有异步 `aget_*` 全套、没有 `embeddings_cache` 字段、没有 `rate_limiter`、没有 `embed_batch_size` 配置、没有 dispatcher 事件与 callback_manager；`get_text_embedding_batch` 直接列表推导逐条调用。`MockEmbedding(embed_dim=16)` 的文本与查询都走 `hashed_embedding`，所以本算法下查询向量与文本向量同构——快照第 11–12 行实测两侧 `get_query==get_text` 均为 `True`；接入真实模型时这两个钩子通常会分别实现，不能把这条等价关系带到生产链路。

### 四、动手验证

命令（工程根目录 PowerShell）：

```powershell
python demos\run_all.py --check demo_06_embeddings
```

快照文件：`outputs/expected/demo_06_embeddings.txt`。应核对的关键行：

1）第 3–5 行：同一文本两侧前 4 维都是 `[-0.1715, 0.0, 0.0, 0.1715]`，「向量逐位相等」为 `True`。
2）第 8–12 行：批量长度两侧都是 2，batch 两侧逐位相等；`get_query==get_text` 两侧均为 `True`。
3）第 15–23 行：三对余弦分数依次为 1.0 / 0.3576 / -0.0858，两侧一致到 4 位小数。对 1 是同文本自相似（1.0）；对 2 是「线束成本」与「电池包成本预测」这类共享部分词的近邻（0.3576）；对 3 是「线束成本」与「包装物流」这类几乎不共享词的文本（-0.0858，负值来自哈希符号抵消）。
4）第 26–28 行：真实 `MockEmbedding` 前 3 维 `[0.5, 0.5, 0.5]`、两段文本向量相同；mini `MockEmbedding` 前 3 维 `[-0.1715, 0.0, 0.0]`，是非常量的哈希袋词向量。
5）第 31–34 行：四条断言（同一文本逐位相等、批量逐位相等、三对分数一致、自相似 1.0）全部 `True`。
6）对不上时的排查顺序：向量逐位相等失败，先查维度是否一致、token 正则是否同一套、归一化 `round(..., 4)` 口径是否一致；余弦分数对不上，先确认是不是误用了真实内置 `MockEmbedding` 常量向量（任意两条余弦都是 1.0）；批量长度对不上，先查 `embed_batch_size` 切批与 `show_progress` 参数；聚合结果异常，先确认查询向量列表是否为空、均值向量是否需要补归一化。

### 五、自测题与答案

1）机制题：真实侧 `BaseEmbedding` 为什么把对外入口 `get_text_embedding` 与子类要实现的 `_get_text_embedding` 分成两层？直接让子类覆写入口方法会丢掉哪些横切能力？

答：入口方法负责 dispatcher 埋点、callback_manager 事件、embedding 缓存读写、限流器 acquire，子类钩子只负责「把一条文本变成向量」（`base/embeddings/base.py` 第 400–413 行的缓存与限流分支可见）。若直接覆写入口，缓存、限流、回调与观测事件全部丢失；子类只需实现 `_get_query_embedding` / `_get_text_embedding` 两个抽象方法即可接入整套横切设施。

2）机制题：批量入口按 `embed_batch_size` 切批而不是一条一条调模型，设计上的代价与收益是什么？`show_progress` 控制的是哪一层的反馈？

答：收益是把 N 次模型调用压成 `ceil(N / batch_size)` 次，降低网络往返与接口限流压力；代价是批内文本必须等齐才能 flush，长尾文本会拖慢整批。`show_progress` 经 `get_tqdm_iterable` 控制 tqdm 进度条（`base/embeddings/base.py` 第 496–498 行），只影响观察反馈，不影响向量结果。

3）失败现场排障：案例里用真实 `MockEmbedding` 建索引后查询，无论问什么都返回同一批节点、分数全部相同；请定位原因并给出最小修复。

答：真实 `MockEmbedding._get_vector` 返回 `[0.5]*dim`，与文本无关，任意两条文本余弦都是 1.0，排序等价于随机（`embeddings/mock_embed_model.py` 第 31–32 行）。最小修复是换用可区分文本的离线 `DeterministicEmbedding(16)`（`demos/_support.py`），mini 侧用 `MockEmbedding(16)`；不要把常量向量塞进任何需要排序的检索链路。

4）面试追问：如果接入真实的 OpenAI 或本地 embedding 模型，`get_text_embedding` 与 `get_query_embedding` 为什么常常需要分别实现？混用同一个向量会有什么后果？

答：文档侧与查询侧的最优向量空间不一致：很多商用模型会给查询文本前置「Represent the question for retrieving supporting documents」之类指令，入库文档则前置「Represent the document for retrieval」。若两侧共用同一钩子、不区分指令，查询与文档可能落到不同子空间，余弦相似度被系统性压低；真实 `BaseEmbedding` 因此保留 `_get_query_embedding` 与 `_get_text_embedding` 两个抽象钩子分别承载。

## 第 7 章 Settings 与全局依赖注入

### 一、本章目标与前置

1）讲清 `Settings` 单例的结构：`_Settings` 类 + 模块末尾 `Settings = _Settings()`，`llm` / `embed_model` / `node_parser` 等字段的 property getter 惰性解析。
2）理解「全局默认」与「显式传参」的优先级：构造索引时显式传入的 `embed_model` 覆盖 `Settings.embed_model`，快照第 11–12 行实测显式维度 8 胜出。
3）区分真实侧与 mini 侧的未配置行为：真实侧惰性解析默认落到 OpenAI（本机未装 `llama-index-llms-openai`，读取抛 `ImportError`）；mini 侧未配置直接抛 `ValueError`，强制显式注入离线模型。
4）知道 `ServiceContext` 在 0.14.27 只剩兼容壳：构造函数与 `from_defaults` 都直接抛 `ValueError`，旧教程里的 `ServiceContext.from_defaults(...)` 写法已不可用。
5）判断什么时候该改全局 `Settings`、什么时候该在构造索引时显式传参。

前置章节：第 6 章 `BaseEmbedding`；本章回答「索引构建时模型对象从哪里来」。对应案例：`demo_07_settings.py`；对应 RAG 组成编号 3（向量化与配置）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 全局配置 | Global Settings | 进程内单例；真实侧 `llama_index/core/settings.py` 的 `_Settings` dataclass，模块末尾实例化为 `Settings`；mini 侧 `mini_llamaindex/settings.py` 同名单例。 |
| 惰性解析 | Lazy Resolution | 字段为 `None` 时才在 property getter 里调 `resolve_llm` / `resolve_embed_model`；读取后结果写回 `_llm` / `_embed_model` 缓存。 |
| 显式覆盖 | Explicit Override | 构造索引/查询引擎时把模型对象作为参数传入；优先级高于全局 `Settings`，作用域只限当前索引对象。 |
| 节点解析器 | Node Parser | 把 `Document` 切成 `TextNode` 的变换组件；`Settings.node_parser` 缺省时解析为默认 `SentenceSplitter`。 |
| 兼容壳 | Compatibility Shell | 旧 API 保留类名但构造即抛错；`ServiceContext` 在 0.14.27 的 `service_context.py` 共 48 行，`from_defaults` 与 `set_global_service_context` 同样抛错。 |
| 解析入口 | Resolve Entry | 字符串或模型对象到具体模型实例的转换；真实侧 `resolve_llm` / `resolve_embed_model` 在 `llms/utils.py`、`embeddings/loading.py`，mini 侧是 `Settings` 上的实例方法。 |

### 三、真实源码逐段讲解

真实源码在 `llama-index-core/llama_index/core/settings.py`（291 行）；mini 对应在 `mini_llamaindex/settings.py`。

`_Settings` 是一个 dataclass，`_llm`、`_embed_model`、`_node_parser`、`_transformations` 等字段初值都是 `None`，走「需要时才解析」的惰性路径。`llm` 的 property getter：若 `_llm is None` 就调 `resolve_llm("default")` 解析出默认模型，再把注入的 callback_manager 挂上去；setter 则先 `resolve_llm(llm)` 再写回。注意真实侧对外没有公开的 `resolve_llm()` 方法，同一性判断是用 `Settings.llm is 注入对象` 完成的。

**`llama-index-core/llama_index/core/settings.py · 第 18–49 行`（真实源码）**

```python
@dataclass
class _Settings:
    """Settings for the Llama Index, lazily initialized."""

    # lazy initialization
    _llm: Optional[LLM] = None
    _embed_model: Optional[BaseEmbedding] = None
    _callback_manager: Optional[CallbackManager] = None
    _tokenizer: Optional[Callable[[str], List[Any]]] = None
    _node_parser: Optional[NodeParser] = None
    _prompt_helper: Optional[PromptHelper] = None
    _chat_prompt_helper: Optional[ChatPromptHelper] = None
    _transformations: Optional[List[TransformComponent]] = None

    # ---- LLM ----

    @property
    def llm(self) -> LLM:
        """Get the LLM."""
        if self._llm is None:
            self._llm = resolve_llm("default")

        if self._callback_manager is not None:
            self._llm.callback_manager = self._callback_manager

        return self._llm

    @llm.setter
    def llm(self, llm: LLMType) -> None:
        """Set the LLM."""
        self._llm = resolve_llm(llm)

```

dataclass 的字段以下划线开头（`_llm`、`_embed_model`、`_node_parser`、`_transformations`…），对外暴露的同名属性是 property 而非字段。getter 的两段式语义值得记住：首次读取时 `_llm is None`，调 `resolve_llm("default")` 解析出模型实例写回 `_llm`，之后直接返回缓存；若 `_callback_manager` 已注入，再把同一个回调管理器挂到模型对象上。setter 不走「直接赋值」：先 `resolve_llm(llm)` 把字符串/对象规范化成实例，再写回 `_llm`，这意味着传入字符串模型名也能被解析。真实侧 `_Settings` 上没有对外公开的 `resolve_llm()` 方法，案例第 47 行判断同一性用的是 `lc.Settings.llm is real_llm`，而不是调解析方法；快照第 3、6 行两侧 `is` 均为 `True`。惰性解析的代价是异常推迟到首次读取：导入 `llama_index.core` 本身不触发模型依赖，未配置时读取 `Settings.llm` 才会抛错。

`embed_model` 的结构与 `llm` 对称：getter 惰性调 `resolve_embed_model("default")`，setter 先解析再写回。`node_parser`、`chunk_size`、`chunk_overlap`、`prompt_helper`、`transformations` 等其余字段在同文件按同样的 property 模式成对出现；`transformations` 是一个变换组件列表，索引构建时经 `run_transformations` 顺次执行。

**`llama-index-core/llama_index/core/settings.py · 第 62–76 行`（真实源码）**

```python
    @property
    def embed_model(self) -> BaseEmbedding:
        """Get the embedding model."""
        if self._embed_model is None:
            self._embed_model = resolve_embed_model("default")

        if self._callback_manager is not None:
            self._embed_model.callback_manager = self._callback_manager

        return self._embed_model

    @embed_model.setter
    def embed_model(self, embed_model: EmbedType) -> None:
        """Set the embedding model."""
        self._embed_model = resolve_embed_model(embed_model)
```

`embed_model` getter 同样在 `None` 时调 `resolve_embed_model("default")`，setter 先解析再写回。同文件其余字段按同一模式成对出现：`node_parser` 未配置时解析为默认 `SentenceSplitter`；`chunk_size` / `chunk_overlap` 是切分默认参数；`prompt_helper` / `chat_prompt_helper` 管上下文装箱；`transformations` 是变换组件列表，索引构建时交 `run_transformations` 顺次执行。默认解析路径要讲清：`resolve_llm("default")` 走 `llms/utils.py` 第 51–62 行，先 `from llama_index.llms.openai import OpenAI`，包缺失则抛 `ImportError("llama-index-llms-openai package not found")`；`resolve_embed_model("default")` 走 `embeddings/loading.py` 第 12 行懒加载 `OpenAIEmbedding`。本教程真实侧本机未装这两个集成包，也不配置 API key，所以读取未配置模型时抛 `ImportError`（快照第 15 行实测），而不是在导入期报错。

`ServiceContext` 的现状要特别说明。旧教程里常见的 `ServiceContext.from_defaults(llm=..., embed_model=...)` 在 0.14.27 已经不能用：`__init__` 与 `from_defaults` 第一行就是 `raise ValueError`，异常文案指向 `Settings` 迁移文档。`set_global_service_context` 函数同样抛错。文档口径：0.10/0.11 教程以 `ServiceContext` 为全局容器；锁定源码口径：0.14.27 只保留类名与函数名作为报错壳（`service_context.py` 第 13–19 行）。

**`llama-index-core/llama_index/core/service_context.py · 第 4–19 行`（真实源码）**

```python
class ServiceContext:
    """
    Service Context container.

    NOTE: Deprecated, use llama_index.settings.Settings instead or pass in
    modules to local functions/methods/interfaces.

    """

    def __init__(self, **kwargs: Any) -> None:
        raise ValueError(
            "ServiceContext is deprecated. Use llama_index.settings.Settings instead, "
            "or pass in modules to local functions/methods/interfaces.\n"
            "See the docs for updated usage/migration: \n"
            "https://docs.llamaindex.ai/en/stable/module_guides/supporting_modules/service_context_migration/"
        )
```

迁移对照可以按三条记：旧代码 `ServiceContext.from_defaults(llm=..., embed_model=..., node_parser=...)` 对应新写法 `Settings.llm = ...`、`Settings.embed_model = ...`、`Settings.node_parser = ...`；旧代码把 service_context 传给 `VectorStoreIndex.from_documents(..., service_context=ctx)` 对应新写法要么走全局 `Settings`，要么在构造索引时按参数显式传模型/解析器；旧函数 `set_global_service_context(ctx)` 已无对应物，直接删除。`service_context.py` 共 48 行，除类定义外只有 `from_defaults` 类方法与 `set_global_service_context` 函数，三者构造/调用第一行都是同一个 `ValueError`，异常文案附迁移文档链接。文档口径：0.10/0.11 教程以 `ServiceContext` 为全局容器；锁定源码口径：0.14.27 只保留类名与函数名作为报错壳。

mini 侧的 `_Settings` 是普通类（不是 dataclass），`reset()` 把六个字段恢复空值：`llm` / `embed_model` / `node_parser` / `transformations` / `chunk_size=1024` / `chunk_overlap=20`。`resolve_llm()` 与 `resolve_embed_model()` 在字段为 `None` 时直接抛 `ValueError("mini 不内置任何模型：请先设置 …")`；`resolve_node_parser()` 在未配置节点解析器时返回默认 `SentenceSplitter`。mini 不实现 `ServiceContext`。

**`mini_llamaindex/settings.py · 第 19–54 行`（mini 内核）**

```python
class _Settings:
    """全局配置（教学内核内单例）。"""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """恢复默认空配置（真实：构造时的惰性初值口径）。"""
        self.llm: LLM | None = None
        self.embed_model: BaseEmbedding | None = None
        self.node_parser: object | None = None
        self.transformations: list | None = None
        self.chunk_size = 1024
        self.chunk_overlap = 20

    def resolve_llm(self) -> LLM:
        if self.llm is None:
            raise ValueError("mini 不内置任何模型：请先设置 Settings.llm")
        return self.llm

    def resolve_embed_model(self) -> BaseEmbedding:
        if self.embed_model is None:
            raise ValueError("mini 不内置任何模型：请先设置 Settings.embed_model")
        return self.embed_model

    def resolve_node_parser(self) -> SentenceSplitter:
        """未显式配置节点解析器时，返回默认 ``SentenceSplitter``。"""
        if self.node_parser is None:
            return SentenceSplitter(
                chunk_size=self.chunk_size, chunk_overlap=self.chunk_overlap
            )
        return self.node_parser


# 全局单例（真实：settings.py 末尾 ``Settings = _Settings()``）
Settings = _Settings()
```

mini 的字段清单比真实侧少：`llm` / `embed_model` / `node_parser` / `transformations` / `chunk_size=1024` / `chunk_overlap=20`，没有 callback_manager、prompt_helper、tokenizer、`pydantic_program_mode` 等字段。`reset()` 把这些字段恢复空值，案例第 79 行在跑未配置分支前先 `MiniSettings.reset()`，避免上一段注入对象残留。解析行为与真实侧相反：真实侧默认回落到 OpenAI，本机缺包抛 `ImportError`；mini 侧不内置任何模型，`resolve_llm()` / `resolve_embed_model()` 在字段为 `None` 时直接抛 `ValueError`，异常文案提示先设置对应字段（快照第 16、17 行实测两个均为 `ValueError`）。`resolve_node_parser()` 是唯一带默认值的解析：未配置节点解析器时返回 `SentenceSplitter(chunk_size=self.chunk_size, chunk_overlap=self.chunk_overlap)`。mini 不实现 `ServiceContext`，也没有旧全局容器的兼容壳。

显式传参覆盖全局的机制在索引构造器里体现：真实 `VectorStoreIndex.__init__` 里 `self._embed_model = resolve_embed_model(embed_model or Settings.embed_model, ...)`——`or` 短路语义是传了 `embed_model` 就用传入对象，没传才回落到全局；`llm`、`node_parser`、`transformations` 的覆盖路径对称。案例第 64–68 行：全局注入 16 维 embedding，`from_documents(..., embed_model=DeterministicEmbedding(8))` 显式传 8 维，建出的索引向量维度实测为 8；mini 侧同构（`MockEmbedding(8)`），快照第 11–12 行两侧维度均为 8。覆盖只作用于当前索引对象：构造器把模型实例存进 `self._embed_model`，之后再改 `Settings.embed_model` 不会回写已建好的索引；反过来，先建索引后改全局，新索引才用新模型。

什么时候改全局、什么时候显式传参，可以按作用域判断：单进程单链路、默认模型统一，把模型写进 `Settings` 最省事；同一进程要并存两套模型（不同 embedding 维度、不同 LLM 版本对照）、测试要替换桩模型、或某条链路需要独立配置，就按构造参数显式传入，避免全局字段被反复改写。多索引共享同一套模型时，全局 `Settings` 放默认值；索引级差异一律显式覆盖。

setter 与 getter 成对：`Settings.llm = obj` 先 `resolve_llm(obj)` 规范化再写回 `_llm`，传字符串模型名也能被解析；读取后结果缓存在 `_llm` 字段，后续读取不再走解析。未配置字段读取时才抛错，导入 `llama_index.core` 本身不触发模型依赖；案例第 72–73 行把 `_llm` / `_embed_model` 清成 `None` 就是为了复现这条惰性路径。

setter 路径的失败时机要分清：getter 是惰性解析，`_llm is None` 时首次读取才抛 `ImportError` / `ValueError`；setter 不是惰性的——`settings.py` 第 48 行 `self._llm = resolve_llm(llm)`、第 76 行 `self._embed_model = resolve_embed_model(embed_model)` 在赋值当下就完成解析，传入无法解析的字符串或非法对象时异常在赋值这一行抛出，不会推迟到首次读取。`resolve_llm` 收到模型实例直接返回，收到 `"default"` 走 OpenAI 默认路径（本机缺包抛 `ImportError`），收到未知模型名则按提供方解析失败抛 `ValueError`；`embed_model` 对称走 `resolve_embed_model`。快照第 15–17 行只覆盖了「未配置读取」分支，未覆盖 setter 非法入参分支，排障时要区分异常来自 getter 还是 setter。

索引构造器拿到 `transformations` 后存进 `self._transformations`，后续 `insert` 新文档时复用同一份变换列表切分；如果构造时显式传了 transformations，全局 `Settings.transformations` 之后被修改不会影响这个已建好的索引。节点解析器的回落链是：构造参数 `node_parser` → `Settings.node_parser` → `SentenceSplitter` 默认；切分参数 `chunk_size` / `chunk_overlap` 只在构造默认解析器时取用，已显式传入解析器的索引不受全局切分参数影响。

全局配置的作用域是进程内单例：`Settings` 模块级对象在进程启动时实例化一次，多线程/多协程共享同一实例；测试场景改完全局字段要记得 `reset()` 或显式还原，避免用例之间串配置。案例第 79 行 mini 侧先 `reset()` 再跑未配置分支，就是这个原因；真实侧无公开 `reset` 方法，需要手动把各字段赋回原值。全局字段一旦被索引构造器读取，解析结果缓存在 `_llm` / `_embed_model` 私有字段，后续改全局不影响已构造索引，这一点与显式传参的作用域一致。

字段之间还有耦合：`Settings.transformations` 未配置时回落到默认节点解析器，`resolve_node_parser()` 内部用 `chunk_size` / `chunk_overlap` 造 `SentenceSplitter`；改 `Settings.chunk_size` 会影响后续未显式传解析器的索引。失败路径上要区分两类缺失：`llm` 只在合成回答、抽关键词、选检索器时才被读取，建库阶段可能不触发；`embed_model` 在 `_build_index_from_nodes` 算向量时就读取，未配置会在建库阶段暴露。案例第 72–73 行直接把 `lc.Settings._llm` / `_embed_model` 清成 `None` 来复现惰性路径——真实侧私有字段以 `_` 开头、对外没有 `resolve_llm()` 方法，mini 侧则暴露 `resolve_llm()` / `resolve_embed_model()` 实例方法，这是两侧 API 形态的一处明确差异。

### 四、动手验证

命令（工程根目录 PowerShell）：

```powershell
python demos\run_all.py --check demo_07_settings
```

快照文件：`outputs/expected/demo_07_settings.txt`。应核对的关键行：

1）第 3–8 行：两侧 `Settings.llm` / `embed_model` / `node_parser` 与注入对象同一身份（`is` 为 `True`），说明赋值后全局单例持有的就是传入对象。
2）第 11–12 行：显式传入 8 维 embedding 后，两侧索引向量维度都是 8，覆盖了全局 16 维。
3）第 15–17 行：未配置模型时，真实侧读取 `Settings.llm` 异常类型为 `ImportError`（本机未装 `llama-index-llms-openai`，默认解析走 OpenAI 路径）；mini 侧 `resolve_llm()` 与 `resolve_embed_model()` 均抛 `ValueError`。
4）第 20–22 行：三条同一性/覆盖断言全部 `True`；第 23 行小结记录了两侧解析行为的已知差异：真实 Settings 是 dataclass、property getter 惰性解析、默认落 OpenAI、本机缺包抛 `ImportError`；mini 未配置直接抛 `ValueError`，且提供公开的 `resolve_llm()` / `resolve_embed_model()` 方法。
5）案例第 44–46 行（真实）与第 54–56 行（mini）依次给 `Settings.llm` / `embed_model` / `node_parser` 赋值，第 47–49、57–59 行用 `is` 判断同一性；注意真实侧判断不能写成 `Settings.llm is None` 之外的解析方法调用，因为 `_Settings` 未暴露公开解析入口。

### 五、自测题与答案

1）机制题：真实 `Settings.llm` 为什么要设计成 property 而不是普通属性？惰性解析避免了什么、又引入了什么风险？

答：普通属性在模块导入期就必须持有模型实例，会强制进程启动即加载模型；property 把模型实例化推迟到第一次读取。收益是未用到模型的场景不加载模型、不触发 API key 依赖；风险是「读取即可能抛错」——未配置且默认模型依赖缺失时，异常发生在 getter 而非构造期，调用栈位置靠后，排障时要回到 `Settings` 字段读取点定位（快照第 15 行实测真实侧异常类型为 `ImportError`）。

2）机制题：索引构造时 `embed_model or Settings.embed_model` 这个表达式的短路语义是什么？什么情况下会出现「传了参却没生效」的误判？

答：`or` 先求左值，左值非 `None` 即采用传入对象，否则回落全局。「传了参没生效」通常不是覆盖失败，而是传入对象本身被后续构造逻辑复用、或索引对象内部另有缓存；检查时应像案例第 65 行那样直接读 `index.vector_store.data.embedding_dict` 里实际落库向量的维度，而不是只看传入参数。

3）失败现场排障：旧代码里 `from llama_index.core import ServiceContext; ctx = ServiceContext.from_defaults(llm=..., embed_model=...)` 升级到 0.14.27 后抛 `ValueError`，异常文案提示迁移到 `Settings`。请给出迁移后的等价写法。

答：删掉 `ServiceContext` 容器，改为直接写全局单例：`from llama_index.core import Settings; Settings.llm = llm_obj; Settings.embed_model = emb_obj`；或在构造 `VectorStoreIndex.from_documents(..., llm=..., embed_model=...)` 时按对象显式传入。`service_context.py` 第 13–19 行的 `from_defaults` 与 `__init__` 均直接 `raise ValueError`，没有保留任何兜底分支。

4）面试追问：多租户或多模型场景下，为什么不建议把不同模型对象都塞进全局 `Settings`，而应按索引显式传参？

答：`Settings` 是进程内单例，全局字段在对象之间共享；先注入 A 模型、后改全局为 B 模型，已经建好的索引仍持有 A，但后续新索引会用 B，容易出现「同库不同向量空间」的静默错误。多模型场景应让每个索引持有自己的 `embed_model` / `llm` 实例（显式参数覆盖路径），全局 `Settings` 只放默认值；需要隔离的两条链路甚至应分进程部署。

## 第 8 章 VectorStoreIndex 构建管线：一次三写

### 一、本章目标与前置

1）顺着 `VectorStoreIndex.from_documents` 走到节点入库，讲清 `run_transformations` → `_build_index_from_nodes` 的完整管线。
2）定位「一次三写」的落点：节点进 docstore、向量与元数据进 vector_store、索引结构（nodes_dict + index_id）进 index_store，三处的键集合在快照第 3–6 行实测完全相等。
3）分清 `index.index_struct` 与 `storage_context.index_store.index_structs()` 的关系：`VectorStoreIndex` 上**没有** `index_store` 属性，`index_store` 挂在 `storage_context` 上。
4）理解 `IndexDict` 两个字段：`index_id`（uuid4）与 `nodes_dict`（vector store id → node 标识）；真实与 mini 在 `nodes_dict` 存值口径上有差异。
5）对照快照第 12 / 24 行：同一语料两侧 top1 分数与出处一致（0.5647 / `d_harness`）。

前置章节：第 5 章 `IngestionPipeline` / `SentenceSplitter`；第 6 章 embedding 入口；第 7 章模型注入。对应案例：`demo_08_vector_index_build.py`；对应 RAG 组成编号 4（索引编制 Indexing）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 向量索引 | VectorStoreIndex | 最常用的索引类型；节点文本经 embedding 后存向量库，查询按余弦相似度 top-k 召回；类定义在 `indices/vector_store/base.py:36`。 |
| 索引结构 | IndexStruct | 索引的可序列化骨架；向量索引用 `IndexDict`，字段 `index_id`（uuid4 字符串）与 `nodes_dict`（dict）。 |
| 节点字典 | nodes_dict | `IndexDict.nodes_dict`：vector store 标识到节点标识的映射；真实存 `node.node_id`，mini 存节点原文（见本章第三节差异说明）。 |
| 三写 | Three Writes | 构建索引时同一批节点写入三处：docstore（节点对象）、vector_store（向量 + 元数据）、index_store（索引结构）。 |
| 变换管线 | Transformations | 从 `Document` 到 `TextNode` 的顺次变换列表；`from_documents` 经 `run_transformations` 执行，缺省为 `Settings.transformations`。 |
| 引用文档 | Ref Doc | 节点经 SOURCE 关系指回的源文档；`node.ref_doc_id` 即该文档 id，删除与刷新都按 `ref_doc_id` 联动。 |

### 三、真实源码逐段讲解

真实源码在 `llama-index-core/llama_index/core/indices/base.py` 与 `llama-index-core/llama_index/core/indices/vector_store/base.py`；索引结构定义在 `llama-index-core/llama_index/core/data_structs/data_structs.py`。mini 对应在 `mini_llamaindex/indices.py`。

先看 `BaseIndex.from_documents`：入口先拿或建一个 `StorageContext`，把 `transformations` 解析为显式传入或 `Settings.transformations`，然后逐条文档登记文档哈希，再交 `run_transformations` 切分/变换成节点列表，最后 `cls(nodes=nodes, ...)` 构造索引对象。注意这里只做文档→节点的变换，向量与三库写入发生在构造器内部。

**`llama-index-core/llama_index/core/indices/base.py · 第 89–129 行`（真实源码）**

```python
    def from_documents(
        cls: Type[IndexType],
        documents: Sequence[Document],
        storage_context: Optional[StorageContext] = None,
        show_progress: bool = False,
        callback_manager: Optional[CallbackManager] = None,
        transformations: Optional[List[TransformComponent]] = None,
        **kwargs: Any,
    ) -> IndexType:
        """
        Create index from documents.

        Args:
            documents (Sequence[Document]]): List of documents to
                build the index from.

        """
        storage_context = storage_context or StorageContext.from_defaults()
        docstore = storage_context.docstore
        callback_manager = callback_manager or Settings.callback_manager
        transformations = transformations or Settings.transformations

        with callback_manager.as_trace("index_construction"):
            for doc in documents:
                docstore.set_document_hash(doc.id_, doc.hash)

            nodes = run_transformations(
                documents,  # type: ignore
                transformations,
                show_progress=show_progress,
                **kwargs,
            )

            return cls(
                nodes=nodes,
                storage_context=storage_context,
                callback_manager=callback_manager,
                show_progress=show_progress,
                transformations=transformations,
                **kwargs,
            )
```

`from_documents` 是文档入口，职责分四步：先 `storage_context or StorageContext.from_defaults()` 拿到或新建存储上下文；再把 `transformations` 解析为显式传入或 `Settings.transformations`；然后逐条文档 `docstore.set_document_hash(doc.id_, doc.hash)` 登记文档哈希，供第 11 章 `refresh_ref_docs` 做增量比对；哈希记录与节点对象分开存放，后续刷新靠它判断内容是否变化。最后 `run_transformations(documents, transformations, ...)` 把文档顺次切分、变换成节点列表，交构造器 `cls(nodes=nodes, ...)`。这一层不碰向量、不写三库，只负责文档到节点；索引对象拿到的已经是 `TextNode` 序列。`callback_manager` 同样回落全局 `Settings.callback_manager`，贯穿后续埋点。

构造器 `BaseIndex.__init__` 完成存储接线：`storage_context` 缺省 `StorageContext.from_defaults()`，`docstore` / `vector_store` / `graph_store` 都从 `storage_context` 取出；`index_struct` 为 `None` 时调 `build_index_from_nodes` 构建，最后 `index_store.add_index_struct(self._index_struct)` 把索引结构登记进 index_store。第 49–52 行的校验值得记住：`index_struct` 与 `nodes` 不能同时给；`nodes` 里混入 `Document` 会抛错，提示必须走 `from_documents`。

**`llama-index-core/llama_index/core/indices/base.py · 第 37–84 行`（真实源码）**

```python
    def __init__(
        self,
        nodes: Optional[Sequence[BaseNode]] = None,
        objects: Optional[Sequence[IndexNode]] = None,
        index_struct: Optional[IS] = None,
        storage_context: Optional[StorageContext] = None,
        callback_manager: Optional[CallbackManager] = None,
        transformations: Optional[List[TransformComponent]] = None,
        show_progress: bool = False,
        **kwargs: Any,
    ) -> None:
        """Initialize with parameters."""
        if index_struct is None and nodes is None and objects is None:
            raise ValueError("One of nodes, objects, or index_struct must be provided.")
        if index_struct is not None and nodes is not None and len(nodes) >= 1:
            raise ValueError("Only one of nodes or index_struct can be provided.")
        # This is to explicitly make sure that the old UX is not used
        if nodes is not None and len(nodes) >= 1 and not isinstance(nodes[0], BaseNode):
            if isinstance(nodes[0], Document):
                raise ValueError(
                    "The constructor now takes in a list of Node objects. "
                    "Since you are passing in a list of Document objects, "
                    "please use `from_documents` instead."
                )
            else:
                raise ValueError("nodes must be a list of Node objects.")

        self._storage_context = storage_context or StorageContext.from_defaults()
        self._docstore = self._storage_context.docstore
        self._show_progress = show_progress
        self._vector_store = self._storage_context.vector_store
        self._graph_store = self._storage_context.graph_store
        self._callback_manager = callback_manager or Settings.callback_manager

        objects = objects or []
        self._object_map = {obj.index_id: obj.obj for obj in objects}
        for obj in objects:
            obj.obj = None  # clear the object to avoid serialization issues

        with self._callback_manager.as_trace("index_construction"):
            if index_struct is None:
                nodes = nodes or []
                index_struct = self.build_index_from_nodes(
                    nodes + objects,  # type: ignore
                    **kwargs,  # type: ignore
                )
            self._index_struct = index_struct
            self._storage_context.index_store.add_index_struct(self._index_struct)
```

构造器里的存储接线顺序要记牢：`storage_context` 缺省新建；`docstore`、`vector_store`、`graph_store` 依次从上下文取出挂到私有字段；`index_struct` 为 `None` 时调 `build_index_from_nodes(nodes + objects)` 构建，构建完成后 `index_store.add_index_struct(self._index_struct)` 把结构登记进索引库；登记按 `index_id` 幂等，同 id 重复加入覆盖旧结构；多索引挂同一上下文时 index_store 内保留多条结构，检索前要先定位本索引的 `index_struct`。最后 `self._transformations = transformations or Settings.transformations`，变换列表留作后续 `insert` 使用。第 49–52 行两条校验：`index_struct` 与 `nodes` 不能同时提供；`nodes[0]` 若是 `Document` 直接抛错，提示走 `from_documents`。第 54–62 行则拦截把 `Document` 混进节点列表的旧写法，保证构造器永远接收节点对象。校验失败时异常类型为 `ValueError`，错误信息指明应走 `from_documents`；构造器不接受「文档 + 节点」混合入参，这是文档入口与节点入口分离的硬约束。

`VectorStoreIndex._add_nodes_to_index` 是三写的核心。节点先经 `_get_node_with_embedding` 批量算 embedding，再 `self._vector_store.add(nodes_batch, ...)` 写向量库；随后按「向量库是否存文本」分支：不存文本（或 `store_nodes_override=True`）时，节点去掉 embedding 副本后 `index_struct.add_node(...)` 进索引结构、`docstore.add_documents(...)` 进节点库；存文本的向量库只把 `ImageNode` / `IndexNode` 这类特殊节点补进后两处。写完回到构造器，再由 index_store 登记索引结构。

**`llama-index-core/llama_index/core/indices/vector_store/base.py · 第 219–258 行`（真实源码）**

```python
    def _add_nodes_to_index(
        self,
        index_struct: IndexDict,
        nodes: Sequence[BaseNode],
        show_progress: bool = False,
        **insert_kwargs: Any,
    ) -> None:
        """Add document to index."""
        if not nodes:
            return

        for nodes_batch in iter_batch(nodes, self._insert_batch_size):
            nodes_batch = self._get_node_with_embedding(nodes_batch, show_progress)
            new_ids = self._vector_store.add(nodes_batch, **insert_kwargs)

            if not self._vector_store.stores_text or self._store_nodes_override:
                # NOTE: if the vector store doesn't store text,
                # we need to add the nodes to the index struct and document store
                for node, new_id in zip(nodes_batch, new_ids):
                    # NOTE: remove embedding from node to avoid duplication
                    node_without_embedding = node.model_copy()
                    node_without_embedding.embedding = None

                    index_struct.add_node(node_without_embedding, text_id=new_id)
                    self._docstore.add_documents(
                        [node_without_embedding], allow_update=True
                    )
            else:
                # NOTE: if the vector store keeps text,
                # we only need to add image and index nodes
                for node, new_id in zip(nodes_batch, new_ids):
                    if isinstance(node, (ImageNode, IndexNode)):
                        # NOTE: remove embedding from node to avoid duplication
                        node_without_embedding = node.model_copy()
                        node_without_embedding.embedding = None

                        index_struct.add_node(node_without_embedding, text_id=new_id)
                        self._docstore.add_documents(
                            [node_without_embedding], allow_update=True
                        )
```

三写顺序在这段里可见：先 `_get_node_with_embedding` 批量算向量，再 `self._vector_store.add(nodes_batch, ...)` 落向量库；随后按 `self._vector_store.stores_text or self._store_nodes_override` 分两支。不存文本（或强制覆盖）时，把节点 `model_copy` 一份、清掉副本上的 `embedding`（避免向量在两库重复存储），`index_struct.add_node` 写索引结构，`docstore.add_documents([node_without_embedding], allow_update=True)` 写节点库；向量库自己存文本时，只把 `ImageNode` / `IndexNode` 这类特殊节点补进后两处。`allow_update=True` 表示同 node_id 可覆盖写，重复插入不会冲突。`insert_batch_size` 默认 2048（`vector_store/base.py` 构造器参数），节点按批喂给向量库。写完回到构造器，索引结构再统一登记进 index_store。

`IndexDict` 本体：`nodes_dict` 是 `Dict[str, str]`，`doc_id_dict` 与 `embeddings_dict` 两个字段在注释里标为 deprecated、当前未用。`add_node` 以 vector store id 为键、`node.node_id` 为值写入 `nodes_dict`；`delete` 按键删除。结构字典本身不做跨库一致性校验，三库对齐靠构建与删除流程保证。文档口径：部分旧教程把 `nodes_dict` 描述为「文本摘要表」；锁定源码口径：`data_structs.py` 第 203 行写入的是 `node.node_id`（node_id 到 node_id 的映射），是否存文本取决于向量库 `stores_text` 分支。

**`llama-index-core/llama_index/core/data_structs/data_structs.py · 第 179–209 行`（真实源码）**

```python
class IndexDict(IndexStruct):
    """A simple dictionary of documents."""

    # TODO: slightly deprecated, should likely be a list or set now
    # mapping from vector store id to node doc_id
    nodes_dict: Dict[str, str] = field(default_factory=dict)

    # TODO: deprecated, not used
    # mapping from node doc_id to vector store id
    doc_id_dict: Dict[str, List[str]] = field(default_factory=dict)

    # TODO: deprecated, not used
    # this should be empty for all other indices
    embeddings_dict: Dict[str, List[float]] = field(default_factory=dict)

    def add_node(
        self,
        node: BaseNode,
        text_id: Optional[str] = None,
    ) -> str:
        """Add text to table, return current position in list."""
        # # don't worry about child indices for now, nodes are all in order
        # self.nodes_dict[int_id] = node
        vector_id = text_id if text_id is not None else node.node_id
        self.nodes_dict[vector_id] = node.node_id

        return vector_id

    def delete(self, doc_id: str) -> None:
        """Delete a Node."""
        del self.nodes_dict[doc_id]
```

`add_node` 的键与值来源：`text_id` 缺省取 `node.node_id`，`vector_id` 缺省同 `text_id`；写入 `nodes_dict[vector_id] = node.node_id`，即向量库标识到节点标识的映射。`delete` 只按键移除结构条目，不反向删向量库与 docstore，后两者由 `_add_nodes_to_index` 对应的删除流程负责。多个索引结构共存于同一 index_store 时，`nodes_dict` 只描述本索引的映射，跨索引取节点要经 `index_id` 区分。

`IndexDict` 的 `index_id` 由上层 `IndexStruct` 基类生成 uuid4 字符串；`nodes_dict` 键是 vector store id（缺省等于 `node.node_id`），值是节点标识。`doc_id_dict` 注释标 deprecated、当前未用，`embeddings_dict` 同样未用——向量不落在索引结构里，而在 vector_store。`add_node` 接收 `node` 与可选 `text_id`：`text_id` 缺省取 `node.node_id`，写入 `nodes_dict[vector_id] = node.node_id`；`delete` 按键从字典移除。文档口径：部分旧教程把 `nodes_dict` 描述为「文本摘要表」；锁定源码口径：`data_structs.py` 第 203 行写入的是 `node.node_id`，是否额外存文本取决于向量库 `stores_text` 分支。

mini 的 `IndexDict` 是 dataclass，除 `index_id` / `nodes_dict` 外还带 `summary`（索引级摘要）与 `table`（关键词表索引专用）两个字段，`to_dict` / `from_dict` 负责持久化序列化。

**`mini_llamaindex/indices.py · 第 65–93 行`（mini 内核）**

```python
@dataclass
class IndexDict:
    """索引结构（对应真实 indices/vector_store/base.py 的 IndexDict）。

    nodes_dict: node_id -> 节点文本；summary: 索引级摘要；
    table: 关键词表索引专用，keyword -> [node_id,...]。
    """

    index_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    nodes_dict: dict[str, str] = field(default_factory=dict)
    summary: Optional[str] = None
    table: dict[str, list[str]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index_id": self.index_id,
            "nodes_dict": dict(self.nodes_dict),
            "summary": self.summary,
            "table": {k: list(v) for k, v in self.table.items()},
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "IndexDict":
        return cls(
            index_id=d.get("index_id") or str(uuid.uuid4()),
            nodes_dict=dict(d.get("nodes_dict", {})),
            summary=d.get("summary"),
            table={k: list(v) for k, v in d.get("table", {}).items()},
        )
```

mini 的 `IndexDict` 除 `index_id` / `nodes_dict` 外，`summary` 留给索引级摘要，`table` 是关键词表索引专用的倒排表（关键词 → 节点 id 列表）；`to_dict` / `from_dict` 把字典与可序列化结构互转，供第 10 章落盘读回。与真实的字段差异：真实 `doc_id_dict` / `embeddings_dict` 两个废弃字段在 mini 里没有对应物；mini 把关键词表直接并到 `IndexDict` 上，不再单开结构类。

mini 的 `_build_index_from_nodes` 顺序与真实同构：先批量算 embedding，`vector_store.add(nodes, embeddings)`，再 `docstore.add_documents(nodes)`，然后逐节点写 `nodes_dict`，最后 `index_store.add_index_struct`。与真实的两处差异：mini `nodes_dict` 直接存节点原文（真实存 node_id）；mini 没有「向量库是否存文本」的分支判断。

**`mini_llamaindex/indices.py · 第 183–192 行`（mini 内核）**

```python
    def _build_index_from_nodes(self, nodes: list[TextNode]) -> IndexDict:
        embeddings = self.embed_model.get_text_embedding_batch(
            [n.get_content("embed") for n in nodes]
        )
        self.vector_store.add(nodes, embeddings)
        self.docstore.add_documents(nodes)
        for node in nodes:
            self.index_struct.nodes_dict[node.node_id] = node.text
        self.storage_context.index_store.add_index_struct(self.index_struct)
        return self.index_struct
```

mini 构建管线的四步：`get_text_embedding_batch` 按 `n.get_content("embed")` 取入库文本算向量；`vector_store.add(nodes, embeddings)`；`docstore.add_documents(nodes)`；逐节点写 `nodes_dict`，最后 `index_store.add_index_struct`。与真实的两处差异：一是 `nodes_dict` 直接存节点原文（真实存 node_id），所以 mini 重载时不靠 docstore 也能从结构里取文本；二是没有「向量库是否存文本」的分支判断，节点一律同时进 vector_store 与 docstore。`get_content("embed")` 对应真实侧入库前按 `MetadataMode.EMBED` 过滤元数据，避免 excluded 键进入向量文本。

关于「`index.index_struct` 与 `storage_context.index_store` 的区别」：`index_struct` 是索引对象持有的当前索引结构引用，生命周期跟索引走；`storage_context.index_store` 是一个跨索引的登记表，`index_structs()` 返回其中全部索引结构列表。多个索引挂在同一 `StorageContext` 上时，`index_store.index_structs()` 会含多条记录，按 `index_id` 才能对上具体索引；单索引场景下取列表第 0 条即可，案例第 56–57 行即如此对照。`SimpleIndexStore` 没有 `index_structs_by_id` 属性，方法名是 `index_structs()`。案例第 56–57 行取 `index_store.index_structs()[0]` 与 `index.index_struct.index_id` 比对，实测两者相同——构造器最后一步就是把这个结构登记进 index_store。真实 `VectorStoreIndex` 本身不暴露 `index_store` 属性，访问入口是 `index.storage_context.index_store`；讲义与排障时若写成 `index.index_store`，会拿到 `AttributeError`。

三写键集合的对齐关系：docstore 键是 `node.node_id`，vector_store 的 `embedding_dict` 键也是 node_id，`IndexDict.nodes_dict` 键是 vector store id（缺省同 node_id）、值是 node_id；快照第 3–6 行把这三个集合两两相等作为一致性断言。任一处漏写都会让集合对不齐：向量库有向量而 docstore 无节点，检索到 node_id 后取不到原文；结构有键而向量库无向量，相似度回退不到候选。构建后应像案例那样把三库键集合两两求交，相等才视为三写完整。

三类边界失败要单独记：① 空输入：`documents=[]` 时 `run_transformations` 返回空节点列表，构造器 `build_index_from_nodes([])` 建出空结构，不抛错；构造器校验（`base.py` 第 49–52 行）只拦「nodes / objects / index_struct 三者全空」与「index_struct 与 nodes 同时给」，不拦空节点列表。② 重复文档：节点 id 由 uuid4 生成，同一文档第二次 `from_documents` 会切出新 node_id，三库各自追加重复节点；索引层本身不做内容去重，去重由摄取管线的 `docstore_strategy` / 文档哈希登记负责，不能指望索引兜底。③ 半写入失败：三写没有事务回滚，`vector_store.add` 成功后若 `docstore.add_documents` 抛错，向量库与结构已写入、docstore 缺节点，留下中间态脏数据；`IndexDict` 结构字典不做跨库一致性校验，重试前要先按三键集合对账清理半成品。

### 四、动手验证

命令（工程根目录 PowerShell）：

```powershell
python demos\run_all.py --check demo_08_vector_index_build
```

快照文件：`outputs/expected/demo_08_vector_index_build.txt`。应核对的关键行：

1）第 3–6 行（真实侧）：`docstore.docs` 节点数 6、`vector_store.embedding_dict` 键数 6、`index_struct.nodes_dict` 键数 6，三集合相等为 `True`；mini 侧第 15–18 行同样 6 / 6 / 6、三集合相等。
2）第 7–8 行 / 第 19–20 行：`index_struct.index_id` 与 index_store 内登记的 index_id 相同；第 9 行 / 第 21 行 embedding 维度 16；第 10 行 / 第 22 行节点 `ref_doc_id` 示例为 `d_alum`。
3）第 11–12 行（真实）与第 23–24 行（mini）：查询返回 2 个 source_nodes，top 结果两侧均为 `[(0.5647, 'd_harness'), (0.559, 'd_pred')]`。
4）第 27–29 行：节点数、ref_doc_id 集合、top1 分数与出处三条一致性断言两侧均 `True`；第 30 行小结记录已知差异：真实 docstore 经 `get_all_ref_doc_info()` 取 ref 映射、无 `ref_doc_info` 直属性。
5）第 9 行：embedding 维度 16，与 `DeterministicEmbedding(16)` 一致；第 10 行节点 `ref_doc_id` 示例 `d_alum`，说明节点经 SOURCE 关系挂回源文档；第 11 行 source_nodes 数量 2，即 top-k=2 的召回宽度。

变换列表的执行顺序即 `run_transformations` 内的顺序：先切分（`SentenceSplitter`），再依次跑其他变换（元数据抽取、过滤等）；变换结果节点携带 `relationships` 与 `metadata` 进入三写。`from_documents` 把解析出的 `transformations` 显式传给构造器，构造器存回 `self._transformations`，`insert` 新文档时复用同一列表，避免建库与增量插入的切分口径不一致。

查询路径与三写是对称的：retriever 拿查询向量在 vector_store 算余弦 top-k，命中 vector store id → 经 `nodes_dict` / docstore 取回 `TextNode` 原文再交 LLM 合成。所以三写任一环节缺键，故障都会在查询侧表现为「召回为空」或「命中节点取不出原文」，而不是在建库时报错；排障顺序应先比对三库键集合（快照第 3–6 行的做法），再查向量分数。

### 五、自测题与答案

1）机制题：`from_documents` 里 `run_transformations` 执行完才构造索引，为什么不把切分放进 `VectorStoreIndex.__init__`？这样分层的契约收益是什么？

答：`from_documents` 是「文档入口」，构造器是「节点入口」，两者解耦后：已有节点列表可以直接走构造器（`insert_nodes` / 重载场景），不必再过一遍切分；变换列表可以替换/复用，索引结构本身不关心节点怎么来。真实 `BaseIndex.__init__` 第 54–60 行还专门拦截把 `Document` 混进 `nodes` 的调用，强制回到 `from_documents` 入口。

2）机制题：三写之中，哪一处失败会让「能检索到节点但查不到节点详情」？为什么？

答：向量库命中返回的是节点标识/引用，节点正文与元数据在 docstore；若 vector_store 写入成功而 docstore 写入失败，检索能召回候选，但合成阶段拿不到节点正文，表现为「有结果、无内容」。反之 docstore 在而向量库缺失则检索阶段就召回不到。三键集合相等（快照第 6 行）是构建后最直接的一致性检查。

3）失败现场排障：代码里写 `index.index_store.index_structs()` 报 `AttributeError`；同一对象上 `index.index_struct` 却能正常访问。请解释原因并给出正确写法。

答：`VectorStoreIndex` 没有 `index_store` 属性（口径对照表第 3 条）；`index_store` 挂在 `storage_context` 上。正确写法是 `index.storage_context.index_store.index_structs()`。`index.index_struct` 是索引对象持有的当前结构引用，与 index_store 内登记的列表是两个访问路径。

4）面试追问：如果向量库后端换成外部库（如 Milvus / Qdrant），节点对象还需要进 docstore 吗？`stores_text` 分支判断的工程意义是什么？

答：外部向量库通常只存向量与标量过滤字段，不存完整节点正文，节点对象仍需进 docstore 供合成阶段取正文；`stores_text=True` 的后端（如部分内置实现）自己存文本时，docstore 可以只补特殊节点以减少写放大。`_add_nodes_to_index` 第 234 行的分支就是按后端能力决定后两处写多少，选型时要确认目标后端的 `stores_text` 行为，避免正文被漏掉。

## 第 9 章 其他索引类型：Summary / KeywordTable / DocumentSummary

### 一、本章目标与前置

1）对照四种索引结构：`SummaryIndex`（旧名 `ListIndex` / `GPTListIndex`）、`KeywordTableIndex`、`DocumentSummaryIndex`，以及仅作选型对照的 `PropertyGraphIndex`。
2）讲清每种索引「建库花不花 LLM 调用、检索走哪条路径」：向量索引靠相似度，摘要索引靠全量遍历后汇总，关键词表靠关键词倒排，文档摘要索引靠先摘要再向量化摘要。
3）用快照实测的调用次数说明选型代价：真实 KeywordTable 建表 3 次 LLM 调用、查询 1 次；DocumentSummary 建库 3 次 LLM 调用、3 个摘要节点；Summary 查询合成模式两侧缺省均为 `COMPACT` 装箱，3 个节点装成 1 个 prompt、各 1 次 LLM 调用；`tree_summarize` 需显式传入。
4）如实写出 mini 边界：mini 只实现 `SummaryIndex` / `KeywordTableIndex`，`DocumentSummaryIndex` 未实现；关键词抽取是规则词表，不调 LLM。
5）理解不同索引不是「谁先进谁出场」，而是召回路径与成本结构不同，需要按语料形态与查询形态选型。

前置章节：第 8 章向量索引管线；第 6–7 章模型与配置注入。对应案例：`demo_09_index_types.py`；对应 RAG 组成编号 4（索引编制）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 摘要索引 | SummaryIndex | 节点按序列表存储，检索时返回全部节点交合成器汇总；旧名 `ListIndex`，`GPTListIndex` 为更早期别名（`list/base.py:153/156`）。 |
| 关键词表索引 | KeywordTableIndex | 节点先抽关键词，再建「关键词 → 节点 id 集合」倒排表；查询用查询关键词命中倒排。 |
| 文档摘要索引 | DocumentSummaryIndex | 逐文档先调 LLM 生成摘要节点，再向量化摘要；检索命中摘要节点后回溯原节点。 |
| 召回模式 | Retriever Mode | 摘要索引检索模式：`default`（全量遍历）/ `embedding`（按向量）/ `llm`（按 LLM 选择），枚举 `ListRetrieverMode`。 |
| 关键词抽取 | Keyword Extraction | 真实 `KeywordTableIndex` 默认用 LLM 按模板抽词；mini 用 tokenize → 去停用词 → 去重保序、最多 8 个的规则算法。 |
| 树形汇总 | Tree Summarize | 合成器模式之一（需显式传入，非缺省）：真实先 repack 打包再合并（4 节点打成 1 块 → 1 次），mini 按配对两两合并（3 次），两侧调用次数属未对齐项，详见第 19 章（demo_19）。 |

### 三、真实源码逐段讲解

真实源码分布在 `llama-index-core/llama_index/core/indices/list/base.py`、`indices/keyword_table/base.py`、`indices/document_summary/base.py`；mini 对应在 `mini_llamaindex/indices.py`。

`SummaryIndex` 不向量化：`_build_index_from_nodes` 遍历节点逐个 `index_struct.add_node(n)`，节点顺序就是入库顺序。`as_retriever` 的 `retriever_mode` 缺省 `DEFAULT`，返回 `SummaryIndexRetriever`（全量遍历）；选 `EMBEDDING` 走 `SummaryIndexEmbeddingRetriever`，选 `LLM` 走 `SummaryIndexLLMRetriever`。查询引擎的合成模式缺省为 `COMPACT`（`retriever_query_engine.py` 第 71 行 `response_mode: ResponseMode = ResponseMode.COMPACT`）：节点全部召回后装箱进一个 prompt 交 LLM；`tree_summarize` 是可选模式，需显式传入。

**`llama-index-core/llama_index/core/indices/list/base.py · 第 29–67 行`（真实源码）**

```python
class SummaryIndex(BaseIndex[IndexList]):
    """
    Summary Index.

    The summary index is a simple data structure where nodes are stored in
    a sequence. During index construction, the document texts are
    chunked up, converted to nodes, and stored in a list.

    During query time, the summary index iterates through the nodes
    with some optional filter parameters, and synthesizes an
    answer from all the nodes.

    Args:
        text_qa_template (Optional[BasePromptTemplate]): A Question-Answer Prompt
            (see :ref:`Prompt-Templates`).
            NOTE: this is a deprecated field.
        show_progress (bool): Whether to show tqdm progress bars. Defaults to False.

    """

    index_struct_cls = IndexList

    def __init__(
        self,
        nodes: Optional[Sequence[BaseNode]] = None,
        objects: Optional[Sequence[IndexNode]] = None,
        index_struct: Optional[IndexList] = None,
        show_progress: bool = False,
        **kwargs: Any,
    ) -> None:
        """Initialize params."""
        super().__init__(
            nodes=nodes,
            index_struct=index_struct,
            show_progress=show_progress,
            objects=objects,
            **kwargs,
        )

```

`SummaryIndex` 的索引结构就是一个节点序列，建库不调 LLM、不算向量，成本最低；检索路径取决于 `retriever_mode`：`DEFAULT` 全量返回节点，节点多则合成上下文膨胀，适合短文档或需要逐段通读的场景；`EMBEDDING` 在节点向量上做相似度筛选，节点多时降低召回宽度；`LLM` 让 LLM 从候选里选相关节点，额外多一次选择调用。合成模式缺省 `COMPACT`：召回节点装箱成一个 prompt，快照第 3 行 Summary 节点 3、查询 1 次调用、source 3，即 compact 装箱后一次 LLM 调用拿到汇总，并非 `tree_summarize` 树形 repack。旧名 `ListIndex` / `GPTListIndex` 在第 153、156 行以别名保留，旧教程导入路径需按新类名改。三种检索模式的取舍：`DEFAULT` 全量遍历，节点少时最可靠，节点多则上下文超长；`EMBEDDING` 靠向量筛节点，降低召回宽度但依赖 embedding 质量；`LLM` 让模型选节点，多一次选择调用，适合候选集大、语义选择成本高的场景。合成模式与检索模式独立：检索决定送多少节点，汇总决定怎么装箱与合并。

各模式的依赖失败路径：`DEFAULT` 不额外依赖模型；`EMBEDDING` 在 `as_retriever` 构造时取 `embed_model = embed_model or Settings.embed_model`（`list/base.py` 第 84 行），未配置 embed_model 会在构造 retriever 时经全局解析抛错（与第 7 章「embed_model 读取时机早」一致）；`LLM` 模式取 `llm = llm or Settings.llm`（第 89 行），未配置 llm 同样在构造 retriever 时解析，而非等到查询合成阶段。选型时 EMBEDDING 链路先确认 embedding 可用，LLM 链路先确认 llm 可用；`demo_09` 只覆盖 DEFAULT 模式，另两种模式的失败面需按上述读取时机判断。

`KeywordTableIndex` 的建表入口在 `_add_nodes_to_index`：逐节点抽关键词，`index_struct.add_node(list(keywords), n)` 把关键词与节点写进倒排表。`_extract_keywords` 是抽象钩子，`KeywordTableIndex` 的覆写实现调 `self._llm.predict(self.keyword_extract_template, text=text)`，再从返回文本里按 `KEYWORDS:` 前缀解析关键词集合——所以建表本身就要为每个节点付一次 LLM 调用。

**`llama-index-core/llama_index/core/indices/keyword_table/base.py · 第 138–153 行`（真实源码）**

```python
    def _add_nodes_to_index(
        self,
        index_struct: KeywordTable,
        nodes: Sequence[BaseNode],
        show_progress: bool = False,
    ) -> None:
        """Add document to index."""
        nodes_with_progress = get_tqdm_iterable(
            nodes, show_progress, "Extracting keywords from nodes"
        )
        for n in nodes_with_progress:
            keywords = self._extract_keywords(
                n.get_content(metadata_mode=MetadataMode.LLM)
            )
            index_struct.add_node(list(keywords), n)

```

**`llama-index-core/llama_index/core/indices/keyword_table/base.py · 第 237–243 行`（真实源码）**

```python
    def _extract_keywords(self, text: str) -> Set[str]:
        """Extract keywords from text."""
        response = self._llm.predict(
            self.keyword_extract_template,
            text=text,
        )
        return extract_keywords_given_response(response, start_token="KEYWORDS:")
```

倒排表的键是关键词、值是命中节点 id 集合；检索时把查询文本同样抽词，命中词对应节点取并集作为召回。建表成本随节点数线性增长：每个节点一次 `llm.predict`，`max_keywords_per_chunk=10` 限制单节点抽词上限；查询时再抽一次查询关键词。快照第 6–9 行实测真实 KeywordTable 建表 3 次 LLM 调用、抽出关键词 `['成本','材料','物流','线束','预测']`、查询 1 次、source 3；关键词表适合术语明确、关键词可枚举的业务语料，同义词与口语化问法召回弱。旧别名 `GPTKeywordTableIndex` 在第 255 行保留。

`DocumentSummaryIndex` 先按 `ref_doc_id` 把节点归组，每组调 `response_synthesizer.synthesize` 生成摘要节点，写进 docstore；摘要节点再经 `embed_nodes` 向量化后写入向量库，`embed_summaries=True` 是默认值。检索时命中的是摘要节点，再经 SOURCE 关系回溯原节点。`ref_doc_id` 为 `None` 的节点在建库时直接抛 `ValueError`（第 174–178 行）。

**`llama-index-core/llama_index/core/indices/document_summary/base.py · 第 165–206 行`（真实源码）**

```python
    def _add_nodes_to_index(
        self,
        index_struct: IndexDocumentSummary,
        nodes: Sequence[BaseNode],
        show_progress: bool = False,
    ) -> None:
        """Add nodes to index."""
        doc_id_to_nodes = defaultdict(list)
        for node in nodes:
            if node.ref_doc_id is None:
                raise ValueError(
                    "ref_doc_id of node cannot be None when building a document "
                    "summary index"
                )
            doc_id_to_nodes[node.ref_doc_id].append(node)

        summary_node_dict = {}
        items = doc_id_to_nodes.items()
        iterable_with_progress = get_tqdm_iterable(
            items, show_progress, "Summarizing documents"
        )

        for doc_id, nodes in iterable_with_progress:
            print(f"current doc id: {doc_id}")
            nodes_with_scores = [NodeWithScore(node=n) for n in nodes]
            # get the summary for each doc_id
            summary_response = self._response_synthesizer.synthesize(
                query=self._summary_query,
                nodes=nodes_with_scores,
            )
            summary_response = cast(Response, summary_response)
            docid_first_node = doc_id_to_nodes.get(doc_id, [TextNode()])[0]
            summary_node_dict[doc_id] = TextNode(
                text=summary_response.response,
                relationships={
                    NodeRelationship.SOURCE: RelatedNodeInfo(node_id=doc_id)
                },
                metadata=docid_first_node.metadata,
                excluded_embed_metadata_keys=docid_first_node.excluded_embed_metadata_keys,
                excluded_llm_metadata_keys=docid_first_node.excluded_llm_metadata_keys,
            )
            self.docstore.add_documents([summary_node_dict[doc_id]])
```

`DocumentSummaryIndex` 的建库分两段：先按 `ref_doc_id` 归组，每个文档组调一次 `synthesize` 生成摘要节点，摘要节点存进 docstore；再 `embed_summaries=True`（默认）把摘要向量化写进向量库，检索命中的是摘要节点，再经 SOURCE 关系回溯原节点。成本结构是「每文档一次摘要调用 + 摘要向量化」，适合长文档集合：检索先对摘要做粗筛，避免直接在细碎节点上召回。`ref_doc_id` 为 `None` 在建库时直接抛 `ValueError`（第 174–178 行），因为归组键缺失；快照第 13–14 行实测建库 3 次 LLM 调用、摘要节点 3。回溯路径上，摘要节点经 SOURCE 关系挂回所属原节点集合；合成阶段命中摘要后可取回相关原文，避免摘要抹掉细粒度事实。代价是摘要质量直接决定召回质量，摘要过短会漏掉关键实体；`embed_summaries=True` 把摘要也向量化，检索在摘要空间做粗筛，原节点不直接参与向量匹配。

mini 的 `SummaryIndex`：`_build_index_from_nodes` 只写 docstore 与 `nodes_dict`，不碰向量库；mini `as_query_engine` 缺省按 `compact` 构造合成器（`mini_llamaindex/indices.py` 第 291–295 行），与真实缺省 `COMPACT` 对齐。两侧 compact 都是把召回节点装箱成 1 个 prompt、各 1 次 LLM 调用；快照第 4 行真实 Summary 查询 1 次、第 18 行 mini 1 次，两侧计数一致。`tree_summarize` 两侧仍未对齐：真实先 repack 打成 1 块再合并，mini 按配对两两合并，该项只在第 19 章（demo_19）展开，本章不展开配对轮次细节。

**`mini_llamaindex/indices.py · 第 250–277 行`（mini 内核）**

```python
class SummaryIndex(BaseIndex):
    """摘要/列表索引：不向量化，整库节点按顺序检索（SummaryIndexRetriever 返回全部节点）。

    对应真实：llama_index/core/indices/list/base.py（ListIndex）。
    """

    @classmethod
    def from_documents(
        cls,
        documents: list[Document],
        storage_context: Optional[StorageContext] = None,
        transformations: Optional[list[Any]] = None,
        **kwargs: Any,
    ) -> "SummaryIndex":
        storage_context = storage_context or StorageContext.from_defaults()
        index = cls(IndexDict(), storage_context, transformations=transformations)
        cur_nodes: list[Any] = list(documents)
        for transform in index.transformations:
            cur_nodes = transform.transform(cur_nodes)
        index._build_index_from_nodes(cur_nodes)
        return index

    def _build_index_from_nodes(self, nodes: list[TextNode]) -> IndexDict:
        self.docstore.add_documents(nodes)
        for node in nodes:
            self.index_struct.nodes_dict[node.node_id] = node.text
        self.storage_context.index_store.add_index_struct(self.index_struct)
        return self.index_struct
```

mini Summary 的合成模式与真实缺省对齐：两侧都缺省 `COMPACT`，把 3 个节点装箱成 1 个 prompt，各 1 次 LLM 调用。快照第 17–19 行实测 mini Summary 节点 3、查询 1 次、source 3，与真实第 3–5 行的 3 / 1 / 3 对照，召回节点集合与调用次数两侧一致。`tree_summarize` 需显式传入，其 repack 与配对策略的实现差异属未对齐项，见第 19 章（demo_19）。mini Summary 不碰向量库，结构与真实 `SummaryIndex` 同构。

mini 的 `KeywordTableIndex`：`_build_index_from_nodes` 先写 docstore 与 `nodes_dict`，再逐节点调 `_default_keyword_extract` 抽词，关键词表写进 `index_struct.table`。抽词规则：tokenize 后去停用词、英文/数字保留长度 ≥2 的词、中文按单字成 token、去重保序、最多 8 个；不调 LLM，所以 mini 建表不产生 LLM 调用。

**`mini_llamaindex/indices.py · 第 303–354 行`（mini 内核）**

```python
class KeywordTableIndex(BaseIndex):
    """关键词表索引：节点 → 关键词 → 节点 id 倒排表。

    对应真实：llama_index/core/indices/keyword_table/base.py。
    """

    def __init__(
        self,
        index_struct: IndexDict,
        storage_context: StorageContext,
        embed_model: Any = None,
        transformations: Optional[list[Any]] = None,
        keyword_extract_fn: Any = None,
    ) -> None:
        super().__init__(index_struct, storage_context, embed_model=embed_model,
                         transformations=transformations)
        self._keyword_extract_fn = keyword_extract_fn or _default_keyword_extract

    @classmethod
    def from_documents(
        cls,
        documents: list[Document],
        storage_context: Optional[StorageContext] = None,
        transformations: Optional[list[Any]] = None,
        keyword_extract_fn: Any = None,
        **kwargs: Any,
    ) -> "KeywordTableIndex":
        storage_context = storage_context or StorageContext.from_defaults()
        index = cls(
            IndexDict(),
            storage_context,
            transformations=transformations,
            keyword_extract_fn=keyword_extract_fn,
        )
        cur_nodes: list[Any] = list(documents)
        for transform in index.transformations:
            cur_nodes = transform.transform(cur_nodes)
        index._build_index_from_nodes(cur_nodes)
        return index

    def _build_index_from_nodes(self, nodes: list[TextNode]) -> IndexDict:
        table: dict[str, list[str]] = {}
        self.docstore.add_documents(nodes)
        for node in nodes:
            self.index_struct.nodes_dict[node.node_id] = node.text
            for kw in self._keyword_extract_fn(node.text):
                table.setdefault(kw, [])
                if node.node_id not in table[kw]:
                    table[kw].append(node.node_id)
        self.index_struct.table = table
        self.storage_context.index_store.add_index_struct(self.index_struct)
        return self.index_struct
```

mini 抽词是规则算法：`tokenize` 后去停用词，英文/数字保留长度 ≥2 的词，中文按单字成 token，去重保序，单节点最多 8 个词；抽词不调 LLM，所以 mini 建表不产生 LLM 调用。快照第 20 行实测 mini 关键词共 22 个；第 21 行「查询 LLM 调用次数 1」不是抽词——mini 的倒排检索是规则匹配、不调 LLM，这 1 次是 `as_query_engine().query()` 走到 `ResponseSynthesizer` 用 `ScriptedLLM` 合成答案的那一次；真实侧第 8 行同样是 1，但那只统计了传给索引的 `llm_k`（合成调用），真实 `KeywordTableIndex.as_retriever` 缺省 `retriever_mode=DEFAULT` 会另用 `Settings.llm` 做一次查询关键词抽取，该调用记在 `Settings.llm`（`llm_s`）上、不在快照计数口径里（本机探针复核：一次真实 KeywordTable 查询 `llm_k +1`、`llm_s +1`），第 22 行 source 1；第 23 行 `hasattr(m, "DocumentSummaryIndex")=False`，确认 mini 未实现文档摘要索引。规则词表的召回覆盖面受停用词表与分词限制，不能复现真实 LLM 抽词的语义归纳能力。快照第 20 行 22 个关键词是规则算法在 3 篇语料上的全部抽词结果，单节点上限 8 个；真实 LLM 抽词更偏向术语归纳，两侧词表不可直接比对。

选型对照上还应知道 `PropertyGraphIndex`（属性图索引）：节点与边按图结构存储，适合实体关系追问场景；本教程离线案例不涉及它，mini 同样未实现。它与向量索引的区别是检索沿图边扩展，而不是按向量相似度邻域。索引类型选型不是互斥的：生产链路可在路由层并行向量索引与关键词表，按查询形态分流；摘要索引与文档摘要索引适合作为长文档前置粗筛，再回溯原节点。本教程案例覆盖前三类可离线运行的索引，图索引仅作选型对照。

四类索引的成本对照可以按三条记：建库是否调 LLM（Summary 不调、KeywordTable 逐节点调、DocumentSummary 逐文档调摘要）、检索是否向量化（VectorStore / DocumentSummary 走向量，Summary 默认全量，KeywordTable 走倒排）、召回粒度（节点级 / 文档级摘要）。建库成本对照：Summary 不调 LLM、不算向量；KeywordTable 逐节点抽词付 LLM；DocumentSummary 逐文档付摘要调用；VectorStore 只算向量不调 LLM（合成阶段除外）。检索成本对照：Summary 默认全量，KeywordTable 倒排命中，VectorStore / DocumentSummary 向量近邻。选型时先看查询形态：事实单点召回用向量索引，术语明确检索用关键词表，长文档通读汇总用摘要索引，实体关系追问再评估图索引。

### 四、动手验证

命令（工程根目录 PowerShell）：

```powershell
python demos\run_all.py --check demo_09_index_types
```

快照文件：`outputs/expected/demo_09_index_types.txt`。应核对的关键行：

1）真实侧第 3–5 行：Summary 节点数 3、查询 LLM 调用 1 次、source_nodes 3 个。
2）真实侧第 6–9 行：KeywordTable 建表 LLM 调用 3 次（3 个节点各一次），关键词 `['成本', '材料', '物流', '线束', '预测']`，查询 LLM 调用 1 次，source_nodes 3 个。
3）真实侧第 13–14 行：DocumentSummary 建库 LLM 调用 3 次、摘要节点 3 个；第 10–12 行的 `current doc id` 打印对应三个源文档。
4）mini 侧第 17–19 行：Summary 节点 3、查询 1 次调用、source_nodes 3（与真实第 3–5 行计数一致）；第 20 行关键词共 22 个（规则词表结果），第 21 行查询 1 次、第 22 行 source_nodes 1 个；第 23 行：mini 未实现 `DocumentSummaryIndex`，`hasattr(m, "DocumentSummaryIndex")` 为 `False`。
5）第 27–29 行：节点数、source_nodes 数、关键词表非空三条一致性断言两侧均 `True`；第 30 行小结记录关键词抽取与摘要索引的已知差异。

### 五、自测题与答案

1）机制题：同样是「召回全部节点再汇总」，`SummaryIndex` 与直接用 `VectorStoreIndex` 召回 top-k 相比，覆盖范围与成本各是什么取舍？

答：`SummaryIndex` 不做向量相似度截断，所有节点进入合成上下文，覆盖最全但上下文最长、合成 token 成本最高，适合文档量小、问题需要全局归纳的场景；向量索引只取 top-k，覆盖受相似度阈值与 top_k 限制，成本低但可能漏掉低相似度但相关的节点。文档综述类问题选摘要索引，单点事实检索选向量索引。

2）机制题：`KeywordTableIndex` 建表要付 LLM 调用，查询还要不要再调一次 LLM？关键词表召回与向量召回的本质差别是什么？

答：默认链路下建表为每个节点抽一次词（快照第 6 行实测真实建表 3 次），查询再为查询文本抽一次词（快照第 8 行实测查询 1 次）。本质差别：向量召回是连续空间的相似度近邻，容忍同义不同词；关键词表是离散倒排匹配，命中依赖词面重合，对同义词不友好，但可解释性强、关键词可人工维护。

3）失败现场排障：`DocumentSummaryIndex` 建库时报 `ValueError: ref_doc_id of node cannot be None`，但节点明明有正文。最可能的原因是什么？

答：节点缺少 SOURCE 血缘，`ref_doc_id` 为 `None`——该索引按文档归组生成摘要，必须知道每个节点属于哪个源文档（`document_summary/base.py` 第 174–178 行）。先检查切分链路是否保留了文档来源关系；直接用裸 `TextNode` 构造索引时要手动补 `relationships[SOURCE]`。

4）面试追问：什么场景下应该选 `DocumentSummaryIndex`，而不是 `VectorStoreIndex`？摘要节点会不会丢失细粒度信息？怎么补救？

答：文档多、单文档内部信息密、问题常是「这份文档讲了什么」时，摘要索引先把每篇压成摘要，检索在摘要层做，召回更聚焦、上下文更短；代价是细粒度事实可能被摘要抹掉。补救方式是命中摘要节点后回溯其原节点（SOURCE 关系），把相关原文一并送合成器；对事实精度要求高的场景，仍应保留向量索引做细粒度召回，两者可在路由层并行。

## 第 10 章 StorageContext 与持久化

### 一、本章目标与前置

1）讲清 `StorageContext` 四件套：docstore（节点库）、index_store（索引结构库）、vector_store（向量库）、kvstore（通用键值库）；真实侧另有 graph_store / property_graph_store 与多命名空间向量库。
2）定位 `SimpleVectorStore.data` 的三个字典：`embedding_dict`（node_id → 向量）、`text_id_to_ref_doc_id`（node_id → 源文档 id）、`metadata_dict`（node_id → 元数据）；mini 多一个 `text` 键存节点原文。
3）对照落盘清单：真实 5 个 json（`default__vector_store` / `docstore` / `graph_store` / `image__vector_store` / `index_store`），mini 4 个 json（`docstore` / `index_store` / `kvstore` / `vector_store`）。
4）重载两条路径：真实 `StorageContext.from_defaults(persist_dir=...)` + `load_index_from_storage`；mini 用 `StorageContext.from_persist_dir(dir)` + `VectorStoreIndex(index_struct=..., storage_context=ctx)` 手动挂回。
5）理解 `SimpleKVStore` 的角色：进程内 dict + JSON 序列化，是索引结构、文档哈希、缓存等旁路数据的通用容器。

前置章节：第 8 章三写落点；第 5 章文档哈希。对应案例：`demo_10_persist.py`；对应 RAG 组成编号 5（存储与持久化 Storage）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 存储上下文 | StorageContext | 聚合各存储后端的容器；真实字段 `docstore` / `index_store` / `vector_stores` / `graph_store` / `property_graph_store`；mini 为 `docstore` / `index_store` / `vector_store` / `kvstore` 四件套。 |
| 节点库 | Document Store | 存节点对象（key = node_id）与 `ref_doc_info` 映射；真实 `SimpleDocumentStore`，mini 直接暴露 `docs` / `ref_doc_info` 字典。 |
| 向量库 | Vector Store | 存 embedding_dict、ref_doc_id 映射、metadata_dict；内置 `SimpleVectorStore` 为进程内 dict 实现。 |
| 索引结构库 | Index Store | 存 `IndexStruct`（含 `index_id` 与节点映射）；方法 `index_structs()` 返回列表副本，无 `index_structs_by_id` 属性。 |
| 键值库 | KV Store | 通用键值容器；`SimpleKVStore` 内存 dict + `persist(path)` / `from_persist_path(path)` JSON 序列化。 |
| 持久化目录 | Persist Dir | `StorageContext.persist(persist_dir)` 落盘目录；缺省 `DEFAULT_PERSIST_DIR = "./storage"`，文件按命名空间前缀区分。 |

### 三、真实源码逐段讲解

真实源码在 `llama-index-core/llama_index/core/storage/storage_context.py`、`vector_stores/simple.py`、`storage/kvstore/simple_kvstore.py`；mini 对应在 `mini_llamaindex/stores.py`。

`StorageContext` 字段直接声明在类上：`docstore`、`index_store`、`vector_stores`（dict，支持多命名空间）、`graph_store`、`property_graph_store`（可选）。`from_defaults` 缺省各自 new 一个内置实现；传了 `persist_dir` 则改为从目录读回各后端。

**`llama-index-core/llama_index/core/storage/storage_context.py · 第 53–72 行`（真实源码）**

```python
class StorageContext:
    """
    Storage context.

    The storage context container is a utility container for storing nodes,
    indices, and vectors. It contains the following:
    - docstore: BaseDocumentStore
    - index_store: BaseIndexStore
    - vector_store: BasePydanticVectorStore
    - graph_store: GraphStore
    - property_graph_store: PropertyGraphStore (lazily initialized)

    """

    docstore: BaseDocumentStore
    index_store: BaseIndexStore
    vector_stores: Dict[str, SerializeAsAny[BasePydanticVectorStore]]
    graph_store: GraphStore
    property_graph_store: Optional[PropertyGraphStore] = None

```

缺省后端清单：docstore 用 `SimpleDocumentStore`，index_store 用 `SimpleIndexStore`，向量库用 `SimpleVectorStore`，图存储用内置图库；这些缺省实现全部进程内 dict，重启即失，必须经 `persist` 落盘才能跨进程保留。案例全程使用缺省内置实现，离线可跑，不接外部向量库服务。内置后端适合教学与小规模原型，生产规模下 docstore、index_store、kvstore 可逐步替换为持久化后端，向量库按检索能力选型。

`from_defaults` 是构造主入口：缺省参数分别新建 `SimpleDocumentStore`、`SimpleIndexStore`、`SimpleVectorStore` 与图存储；传 `persist_dir` 时各后端从目录读回，传 `docstore` / `index_store` / `vector_store` 等参数则用显式注入的后端。`vector_stores` 是 dict 而非单字段，键为命名空间（缺省 `"default"`），值为向量库实例——图像节点与文本节点可分库存放，所以快照里同时出现 `default__vector_store.json` 与 `image__vector_store.json`。`graph_store` 是知识图库，`property_graph_store` 可选；两者在纯文本向量索引链路里不参与。

`persist` 方法先把路径拼成 `persist_dir / <fname>`，依次持久化 docstore、index_store、graph_store；有 property_graph_store 时再持久化它；最后遍历 `vector_stores`，每个向量库按命名空间前缀落盘（`{namespace}__{vector_store_fname}`）。快照第 3 行实测真实侧落盘 5 个文件：`default__vector_store.json`、`docstore.json`、`graph_store.json`、`image__vector_store.json`、`index_store.json`。

**`llama-index-core/llama_index/core/storage/storage_context.py · 第 151–202 行`（真实源码）**

```python
    def persist(
        self,
        persist_dir: Union[str, os.PathLike] = DEFAULT_PERSIST_DIR,
        docstore_fname: str = DOCSTORE_FNAME,
        index_store_fname: str = INDEX_STORE_FNAME,
        vector_store_fname: str = VECTOR_STORE_FNAME,
        image_store_fname: str = IMAGE_STORE_FNAME,
        graph_store_fname: str = GRAPH_STORE_FNAME,
        pg_graph_store_fname: str = PG_FNAME,
        fs: Optional[fsspec.AbstractFileSystem] = None,
    ) -> None:
        """
        Persist the storage context.

        Args:
            persist_dir (str): directory to persist the storage context

        """
        if fs is not None:
            persist_dir = str(persist_dir)  # NOTE: doesn't support Windows here
            docstore_path = concat_dirs(persist_dir, docstore_fname)
            index_store_path = concat_dirs(persist_dir, index_store_fname)
            graph_store_path = concat_dirs(persist_dir, graph_store_fname)
            pg_graph_store_path = concat_dirs(persist_dir, pg_graph_store_fname)
        else:
            persist_dir = Path(persist_dir)
            docstore_path = str(persist_dir / docstore_fname)
            index_store_path = str(persist_dir / index_store_fname)
            graph_store_path = str(persist_dir / graph_store_fname)
            pg_graph_store_path = str(persist_dir / pg_graph_store_fname)

        self.docstore.persist(persist_path=docstore_path, fs=fs)
        self.index_store.persist(persist_path=index_store_path, fs=fs)
        self.graph_store.persist(persist_path=graph_store_path, fs=fs)

        if self.property_graph_store:
            self.property_graph_store.persist(persist_path=pg_graph_store_path, fs=fs)

        # save each vector store under it's namespace
        for vector_store_name, vector_store in self.vector_stores.items():
            if fs is not None:
                vector_store_path = concat_dirs(
                    str(persist_dir),
                    f"{vector_store_name}{NAMESPACE_SEP}{vector_store_fname}",
                )
            else:
                vector_store_path = str(
                    Path(persist_dir)
                    / f"{vector_store_name}{NAMESPACE_SEP}{vector_store_fname}"
                )

            vector_store.persist(persist_path=vector_store_path, fs=fs)
```

落盘顺序固定：docstore → index_store → graph_store → property_graph_store（若存在）→ 遍历 `vector_stores`。向量库文件名按 `{namespace}__{vector_store_fname}` 拼前缀，命名空间不同则文件名不同，多库互不覆盖。快照第 3 行实测 5 个文件：`default__vector_store.json` 是文本向量库，`image__vector_store.json` 是图像命名空间库，`docstore.json` / `index_store.json` / `graph_store.json` 各一。持久化经 `fsspec` 抽象文件系统，本地默认 file 协议；缺省目录常量 `DEFAULT_PERSIST_DIR = "./storage"`。重载对称地由 `from_defaults(persist_dir=...)` 调各后端的 `from_persist_dir` 读回；空目录或缺文件时是否兜底成空实例取决于具体后端：mini 侧返回空实例，真实侧 `SimpleKVStore` 路径会抛文件不存在类异常。读回顺序不影响最终状态，因为三库各自按键独立存储；重载后第一件事是验证 index_store 内结构数量与落盘前一致，再比对向量分数。

持久化目录与文件名由上下文统一管理，后端不自带目录概念；换用外部向量库时，节点库与索引结构库的落盘仍走内置后端，外部库自己管理向量存储，上下文只持有引用。

`SimpleVectorStoreData` 是 pydantic 风格的数据模型：`embedding_dict` / `text_id_to_ref_doc_id` / `metadata_dict` 三个字典；`SimpleVectorStore.stores_text = False`，即向量库自己不存节点正文。mini 的 `data` 是普通 dict，多一个 `text` 键存节点原文（`mini_llamaindex/stores.py` 第 335–340 行）。

**`llama-index-core/llama_index/core/vector_stores/simple.py · 第 47–61 行`（真实源码）**

```python
@dataclass
class SimpleVectorStoreData(DataClassJsonMixin):
    """
    Simple Vector Store Data container.

    Args:
        embedding_dict (Optional[dict]): dict mapping node_ids to embeddings.
        text_id_to_ref_doc_id (Optional[dict]):
            dict mapping text_ids/node_ids to ref_doc_ids.

    """

    embedding_dict: Dict[str, List[float]] = field(default_factory=dict)
    text_id_to_ref_doc_id: Dict[str, str] = field(default_factory=dict)
    metadata_dict: Dict[str, Any] = field(default_factory=dict)
```

三个字典的分工：`embedding_dict` 键 node_id、值为向量列表；`text_id_to_ref_doc_id` 键 node_id、值为源文档 id，删除与刷新按它联动；`metadata_dict` 键 node_id、值为节点过滤元数据 dict。`SimpleVectorStore.stores_text = False`，即向量库自己不存节点正文，正文在 docstore；`add` 按节点向量写三字典，`delete` 按键清三字典。mini 的 `data` 是普通 dict，多一个 `text` 键存节点原文（`stores.py` 第 335–340 行），因此 mini 重载不依赖 docstore 也能从向量库取文本。

外部后端要实现的契约落在 `vector_stores/types.py` 的 `VectorStore` Protocol 与 `BasePydanticVectorStore`：字段 `stores_text`（是否自带正文）、`is_embedding_query`（缺省 `True`）；方法 `client`（属性）、`add(nodes, **kwargs) -> List[str]`（返回节点 id）、`delete(ref_doc_id, **kwargs)`、`query(query: VectorStoreQuery, **kwargs) -> VectorStoreQueryResult`；异步镜像 `async_add` / `adelete` / `aquery` 缺省回退到同步版；`persist(persist_path, fs)` 缺省空实现。`BasePydanticVectorStore` 上 `client` / `add` / `delete` / `query` 是 `@abstractmethod`，`get_nodes` 为可选覆盖。选型时还要核对两件后端能力：`stores_text` 为 `False` 时正文必须留在 docstore；`MetadataFilters` 支持的过滤算子（EQ/NE/GT/GTE/LT/LTE/IN/NIN/CONTAINS 等）是否在目标后端落地，过滤算子不支持时检索会静默漏掉候选。

`SimpleKVStore`：内部 `_collections_mappings` 是 dict；`persist` 写 JSON 文件（目录不存在则创建），`from_persist_path` 读 JSON 重建。真实侧经 `fsspec` 抽象文件系统，本地默认 file 协议；mini 用 `pathlib` 直接写文件。

**`llama-index-core/llama_index/core/storage/kvstore/simple_kvstore.py · 第 16–56 行`（真实源码）**

```python
class SimpleKVStore(MutableMappingKVStore[dict]):
    """
    Simple in-memory Key-Value store.

    Args:
        data (Optional[DATA_TYPE]): data to initialize the store with

    """

    def __init__(
        self,
        data: Optional[DATA_TYPE] = None,
    ) -> None:
        """Init a SimpleKVStore."""
        super().__init__(mapping_factory=dict)

        if data is not None:
            self._collections_mappings = data.copy()

    def persist(
        self, persist_path: str, fs: Optional[fsspec.AbstractFileSystem] = None
    ) -> None:
        """Persist the store."""
        fs = fs or fsspec.filesystem("file")
        dirpath = os.path.dirname(persist_path)
        if not fs.exists(dirpath):
            fs.makedirs(dirpath)

        with fs.open(persist_path, "w", encoding="utf-8") as f:
            f.write(json.dumps(self._collections_mappings))

    @classmethod
    def from_persist_path(
        cls, persist_path: str, fs: Optional[fsspec.AbstractFileSystem] = None
    ) -> "SimpleKVStore":
        """Load a SimpleKVStore from a persist path and filesystem."""
        fs = fs or fsspec.filesystem("file")
        logger.debug(f"Loading {__name__} from {persist_path}.")
        with fs.open(persist_path, "rb") as f:
            data = json.load(f)
        return cls(data)
```

`SimpleKVStore` 的集合模型：`_collections_mappings` 顶层键为集合名，值是该集合内的键值映射；同一集合内 `put` 覆盖同键值，跨集合互不影响。JSON 序列化只保留可序列化类型，数值、字符串、列表、字典往返保留；不可序列化对象需要先转成 dict。缺文件守卫两侧不同：真实 `SimpleKVStore.from_persist_path` 直接 `fs.open(persist_path, "rb")` 读取（`simple_kvstore.py` 第 54–55 行），文件不存在会抛文件不存在类异常，没有 `exists/is_file` 判断；mini 才在 `stores.py` 第 162–163 行先 `if not p.is_file(): return cls()`，缺文件返回空实例。

`SimpleKVStore` 是旁路数据的通用容器：内部 `_collections_mappings` 按集合名分键值映射；`put` / `get` / `delete` 操作单条，`persist(path)` 把全部集合序列化成 JSON 落盘（目录不存在则创建），`from_persist_path(path)` 读 JSON 重建映射。索引结构、文档哈希、缓存等不适合进节点库或向量库的数据都走这里；真实侧经 `fsspec` 读写，本地默认 file 协议。快照第 15–16 行实测读回 `{'part': '线束', 'unit': 12.5}`，数值与字符串类型在 JSON 往返后保留。KV 数据不参与向量相似度检索，只供旁路读取；落盘清单中真实侧 `kvstore.json` 合并在索引/文档哈希等后端内，mini 单独成文件（快照第 9 行）。

mini 的 `StorageContext` 构造器缺省各 new 一个内置实现；`persist` 固定写四个 JSON：`docstore.json` / `index_store.json` / `vector_store.json` / `kvstore.json`；`from_persist_dir` 从这四个文件分别读回。mini 没有 graph_store / property_graph_store / 多命名空间向量库。

**`mini_llamaindex/stores.py · 第 412–466 行`（mini 内核）**

```python
class StorageContext:
    """聚合 docstore / index_store / vector_store / kvstore 的上下文容器。

    对应真实：llama_index/core/storage/storage_context.py。
    mini 版简化：真实实现额外有 graph_store / property_graph_store / 多命名空间向量库，
    mini 版只保留四类存储，落盘为四个 JSON 文件。
    """

    def __init__(
        self,
        docstore: Optional[SimpleDocumentStore] = None,
        index_store: Optional[SimpleIndexStore] = None,
        vector_store: Optional[SimpleVectorStore] = None,
        kvstore: Optional[SimpleKVStore] = None,
    ) -> None:
        self.docstore = docstore or SimpleDocumentStore()
        self.index_store = index_store or SimpleIndexStore()
        self.vector_store = vector_store or SimpleVectorStore()
        self.kvstore = kvstore or SimpleKVStore()

    @classmethod
    def from_defaults(
        cls,
        docstore: Optional[SimpleDocumentStore] = None,
        index_store: Optional[SimpleIndexStore] = None,
        vector_store: Optional[SimpleVectorStore] = None,
        kvstore: Optional[SimpleKVStore] = None,
        persist_dir: str | os.PathLike | None = None,
    ) -> "StorageContext":
        if persist_dir is not None:
            return cls.from_persist_dir(persist_dir)
        return cls(
            docstore=docstore,
            index_store=index_store,
            vector_store=vector_store,
            kvstore=kvstore,
        )

    def persist(self, persist_dir: str | os.PathLike) -> None:
        d = Path(persist_dir)
        d.mkdir(parents=True, exist_ok=True)
        self.docstore.persist(d / "docstore.json")
        self.index_store.persist(d / "index_store.json")
        self.vector_store.persist(d / "vector_store.json")
        self.kvstore.persist(d / "kvstore.json")

    @classmethod
    def from_persist_dir(cls, persist_dir: str | os.PathLike) -> "StorageContext":
        d = Path(persist_dir)
        return cls(
            docstore=SimpleDocumentStore.from_persist_path(d / "docstore.json"),
            index_store=SimpleIndexStore.from_persist_path(d / "index_store.json"),
            vector_store=SimpleVectorStore.from_persist_path(d / "vector_store.json"),
            kvstore=SimpleKVStore.from_persist_path(d / "kvstore.json"),
        )
```

mini 四件套为 docstore、index_store、vector_store、kvstore；`persist` 固定写四个 JSON：`docstore.json` / `index_store.json` / `vector_store.json` / `kvstore.json`，`from_persist_dir` 按文件名分别读回，文件缺失时对应后端新建空实例。与真实的边界：mini 没有 graph_store / property_graph_store，也没有多命名空间 `vector_stores` dict，只有单向量库；落盘清单因此比真实少一个图像命名空间库与图库。

mini `SimpleVectorStore` 的 `data` 字典四个键：`embedding_dict`、`text_id_to_ref_doc_id`、`metadata_dict`、`text`；`add` 同时写四个字典，`delete` 同时删四个键。

**`mini_llamaindex/stores.py · 第 323–340 行`（mini 内核）**

```python
class SimpleVectorStore:
    """内存向量库：余弦相似度 + metadata 过滤。

    对应真实：llama_index/core/vector_stores/simple.py（SimpleVectorStore）。
    data 结构对齐真实实现：
        embedding_dict:        node_id -> 向量
        text_id_to_ref_doc_id: node_id -> ref_doc_id
        metadata_dict:        node_id -> metadata
        text:                 node_id -> 节点文本
    """

    def __init__(self, data: dict[str, Any] | None = None) -> None:
        self.data: dict[str, Any] = data or {
            "embedding_dict": {},
            "text_id_to_ref_doc_id": {},
            "metadata_dict": {},
            "text": {},
        }
```

mini `add` 同时写 `embedding_dict`、`text_id_to_ref_doc_id`、`metadata_dict`、`text` 四键；`delete` 按键同时删四个字典，任一字典缺键不抛错。`text` 键是 mini 与真实内置向量库最明显的结构差异：真实 `stores_text=False`，正文只在 docstore；mini 向量库自带正文，重载后即使 docstore 读回失败，检索结果仍可取文本。

重载路径对照：真实侧案例第 64–65 行先 `StorageContext.from_defaults(persist_dir=...)` 读回各后端，再 `load_index_from_storage(ctx2, embed_model=...)` 经 `indices/loading.py` 的注册表按索引结构类型选回索引类；注册表按 `index_struct.get_type()` 映射到 `VectorStoreIndex` 等类，索引结构随上下文一起读回。mini 没有独立加载入口，案例第 82–84 行先 `from_persist_dir` 取回上下文，再 `VectorStoreIndex(storage_context=..., embed_model=...)` 构造后把 `index_store.index_structs()[0]` 手动挂回 `index_struct`；若不挂回，索引对象持有的结构引用为空，检索取不到节点映射。真实侧注册表按结构类型选类，索引对象构造时即绑定结构；mini 构造器不自动读 index_store，必须显式挂回，这是两侧重载入口最容易漏的一步。

持久化是各后端自管序列化：`StorageContext.persist` 只负责拼目录与文件名，docstore、index_store、vector_store、kvstore 各自实现 `persist` / `from_persist_dir`；换成外部后端时，后端必须自行实现这套持久化接口，否则上下文无法落盘。缺文件守卫要逐后端看：mini 侧各后端在 `from_persist_dir` 内对缺失文件返回空实例；真实侧 `SimpleKVStore` 无存在性判断，docstore / index_store 内部包的也是同一个 `SimpleKVStore`，缺文件会向上抛文件不存在类异常，不兜底成空实例。

持久化一致性的检查点：重载前后比对 top 分数与出处（快照第 4–6、10–12 行），向量、ref_doc_id 映射、节点正文三者必须同时读回；KV 旁路数据单独校验（快照第 15–16 行）。落盘文件数差异不影响检索正确性，只反映两侧后端覆盖范围不同。

`StorageContext` 也支持显式拼装：构造参数 `docstore` / `index_store` / `vector_store` / `graph_store` 等传入即用注入实现，未传的字段才由 `from_defaults` 新建。这套拼装机制是多索引共享后端的基础：两个 `VectorStoreIndex` 传同一个 `StorageContext`，节点库与索引结构库共用，向量库则按命名空间区分；切换后端时只需替换上下文里的某一个存储对象，索引对象本身不改。mini 四件套同样支持构造注入，只是没有图存储与多命名空间。

文档哈希在真实侧存于 docstore 的 `ref_doc_info` 映射中，`refresh_ref_docs` 读的也是这条记录；kvstore 则承接索引级旁路数据与缓存。后端选型边界：向量库按相似度检索能力选型，docstore 按节点对象存取与文档哈希联动选型，index_store 体量小通常沿用内置 KV 后端，kvstore 可接独立缓存层。案例全程使用内置实现，离线可跑，不依赖外部向量库服务或付费 API。

### 四、动手验证

命令（工程根目录 PowerShell）：

```powershell
python demos\run_all.py --check demo_10_persist
```

快照文件：`outputs/expected/demo_10_persist.txt`。应核对的关键行：

1）第 3 行：真实侧落盘文件 5 个，清单为 `['default__vector_store.json', 'docstore.json', 'graph_store.json', 'image__vector_store.json', 'index_store.json']`；第 9 行 mini 侧 4 个：`['docstore.json', 'index_store.json', 'kvstore.json', 'vector_store.json']`。
2）第 4–6 行（真实）与第 10–12 行（mini）：重载前后 top 均为 `[(0.5647, 'd_harness'), (-0.0426, 'd_alum')]`，重载前后分数一致为 `True`。
3）第 15–16 行：`SimpleKVStore` 读回 `{'part': '线束', 'unit': 12.5}`，两侧相等。
4）第 19–20 行：重载后 top1、KVStore 读回值两条一致性断言两侧均 `True`；第 21 行小结记录落盘文件数与重载入口的已知差异。
5）逐文件理解：`docstore.json` 存节点对象与 ref 映射，`index_store.json` 存索引结构骨架，`vector_store.json` 存向量、ref_doc_id 映射与元数据；真实侧 `default__` / `image__` 前缀对应命名空间，mini 单库无前缀。重载后若 top 分数与落盘前一致，说明向量与映射读回成功；若只读到向量、正文缺失，则检查 docstore 文件是否完整。`index_store` 文件存的是结构骨架，不含向量与正文；骨架缺失时检索无法把向量命中映射回节点，重载后应先确认结构数量与落盘前一致。

### 五、自测题与答案

1）机制题：`StorageContext` 为什么不把 docstore / vector_store / index_store 直接做成三个全局单例，而要包一层上下文容器？

答：容器化后同一进程可以持有多套独立存储（多索引、多租户、多实验），索引对象经 `storage_context` 间接访问后端，切换后端或换目录时改动集中在上下文构造；三个全局单例则会让索引之间互相串数据。`BaseIndex.__init__` 第 64–67 行就是从注入的上下文取出三库，而不是直接访问全局实现。

2）机制题：`SimpleVectorStore.data` 里为什么要单独存 `text_id_to_ref_doc_id`？向量库命中节点后，合成阶段为什么还要回 docstore 取节点对象？

答：向量库只存检索需要的向量、ref_doc_id 与过滤元数据；`ref_doc_id` 用于删除/刷新时按文档联动，也用于结果出处回溯。节点正文与完整 metadata 在 docstore；`stores_text=False` 的内置向量库不存正文，合成阶段必须凭 node_id 回 docstore 取节点对象，否则只有标识没有内容。

3）失败现场排障：重载索引后查询报「index_store 里没有索引结构」，但目录里 json 文件都在。最可能挂在哪一步？

答：`StorageContext.from_persist_dir` 读回了各后端，但索引对象的 `index_struct` 没有挂回去——mini 侧必须手动 `index.index_struct = ctx.index_store.index_structs()[0]`（案例第 84 行）；真实侧 `load_index_from_storage` 会经注册表自动完成这一步。检查顺序：先确认 index_store 内 `index_structs()` 非空，再确认索引对象持有的 `index_struct` 引用与之一致。

4）面试追问：生产环境把内置 `SimpleVectorStore` 换成外部向量库时，docstore / index_store / kvstore 是否也要一起换？选型上各后端的替换边界在哪里？

答：向量库替换边界最清晰：实现 `BasePydanticVectorStore` 接口即可接入，docstore / index_store / kvstore 仍可用内置或换 KV 后端；docstore 适合接文档库/对象存储，index_store 数据量小、通常可沿用 KV 后端，kvstore 多用于缓存与旁路数据。替换前要确认后端的 `stores_text` 行为、过滤算子支持与持久化语义，避免正文或元数据被漏掉。

## 第 11 章 增量更新、删除与 refresh

### 一、本章目标与前置

1）讲清 `insert(document)` 与 `insert_nodes(nodes)` 的分工：前者先跑变换切分再入库，后者直接接节点列表。
2）拆解 `delete_ref_doc(ref_doc_id, delete_from_docstore=True)` 的三库联动：向量库按 ref_doc_id 删、索引结构删节点、docstore 按开关决定是否删节点对象。
3）对照真实与 mini 的刷新 API：真实是已弃用的 `refresh_ref_docs([doc]) -> List[bool]`（按文档哈希比对，无变化不重算），mini 是单数 `refresh_ref_doc(doc)`（删旧插新的简化实现）；真实没有 `refresh_ref_doc` 单数方法。
4）理解重复文档与 hash 去重：`from_documents` 先 `set_document_hash` 登记，`refresh_ref_docs` 靠哈希判断「变没变」。
5）用快照实测计数：初始 3/3/3 → insert 后 4/4/4 → delete 后回到 3/3/3，两侧一致。

前置章节：第 8 章三写落点；第 10 章持久化与重载。对应案例：`demo_11_incremental.py`；对应 RAG 组成编号 5（存储与持久化）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 插入文档 | insert | 对一个 `Document` 先跑 `transformations` 切分，再把节点列表入库；`BaseIndex.insert` 调 `run_transformations` 后 `insert_nodes`。 |
| 插入节点 | insert_nodes | 直接接收节点列表入库；`docstore.add_documents(nodes, allow_update=True)` 后 `_insert(nodes)`，再登记索引结构。 |
| 按文档删除 | delete_ref_doc | 按 `ref_doc_id` 联动删三库；`delete_from_docstore` 控制是否连 docstore 节点对象一起删。 |
| 文档哈希 | Document Hash | 真实侧 sha256，输入为「metadata_str + 文本/多媒体资源标识」按 `-` 拼接（`schema.py` 第 748–762 行）；mini 为 md5(text)。`refresh_ref_docs` 比对新旧哈希决定是否更新，无变化则不重算 embedding 与 LLM。 |
| 刷新 | refresh_ref_docs | 已弃用 API 名；逐文档比对哈希：未入库则插入，哈希变了则删旧插新，返回 `List[bool]` 标记各文档是否被刷新。 |
| 弃用别名 | Deprecated Alias | `refresh()` 旧入口内部转发到 `refresh_ref_docs` 并打 warning；`update()` 转发到 `update_ref_doc`。 |

### 三、真实源码逐段讲解

真实源码在 `llama-index-core/llama_index/core/indices/base.py` 与 `indices/vector_store/base.py`；mini 对应在 `mini_llamaindex/indices.py`。

先看插入入口。`BaseIndex.insert` 对单个文档跑 `run_transformations` 得到节点列表，再交 `insert_nodes`；`insert_nodes` 先 `docstore.add_documents(nodes, allow_update=True)`，再 `_insert(nodes)` 写入向量库与索引结构，最后 `index_store.add_index_struct` 登记。注意 `insert_nodes` 与 `_insert` 分离，是为了让向量索引等子类覆写入库细节而不动节点入库顺序。

**`llama-index-core/llama_index/core/indices/base.py · 第 229–239 行`（真实源码）**

```python
    def insert(self, document: Document, **insert_kwargs: Any) -> None:
        """Insert a document."""
        with self._callback_manager.as_trace("insert"):
            nodes = run_transformations(
                [document],
                self._transformations,
                show_progress=self._show_progress,
                **insert_kwargs,
            )

            self.insert_nodes(nodes, **insert_kwargs)
```

插入两条路径的分工：`insert` 是文档入口，对单个文档跑 `run_transformations` 切分得到节点列表，再交 `insert_nodes` 入库；哈希登记发生在 `insert_nodes` 之后——真实 `insert` 先 `run_transformations`（`base.py` 第 232–237 行），再 `insert_nodes`（第 239 行），最后才 `self.docstore.set_document_hash(document.id_, document.hash)`（第 240 行）。`from_documents` 的顺序相反：先循环 `set_document_hash`（第 112–113 行），再 `run_transformations`（第 115 行）。后续 `refresh_ref_docs` 比对的就是这条哈希；`insert_nodes` 不登记文档哈希，直接接节点列表，调用方需自行保证节点来源与元数据完整。
`insert_nodes` 是节点入口，先 `docstore.add_documents(nodes, allow_update=True)` 把节点对象写进节点库（同 node_id 覆盖），再交子类 `_insert(nodes)` 写向量库与索引结构，最后 `index_store.add_index_struct` 重新登记结构。`insert_nodes` 与 `_insert` 分离，是为了让向量索引等子类覆写入库细节（批量算向量、三写分支）而不动节点入库顺序；后续 `insert` 新文档复用构造时存下的 `self._transformations`，切分参数与建库时一致。

`delete_nodes` 先删向量库，再按「向量库是否存文本」分支决定是否删索引结构与 docstore；`delete_ref_doc` 按 `ref_doc_id` 取该文档的全部节点 id：先 `self._vector_store.delete(ref_doc_id, ...)`，再 `_delete_from_index_struct` 删结构节点，`delete_from_docstore=True` 时 `_delete_from_docstore` 连节点对象一起删，最后重新登记索引结构。真实 `delete_ref_doc` 的 `delete_from_docstore` 默认 `False`（`vector_store/base.py:424`），节点对象默认留在 docstore；mini 默认 `True`。

**`llama-index-core/llama_index/core/indices/vector_store/base.py · 第 385–431 行`（真实源码）**

```python
    def delete_nodes(
        self,
        node_ids: List[str],
        delete_from_docstore: bool = False,
        **delete_kwargs: Any,
    ) -> None:
        """
        Delete a list of nodes from the index.

        Args:
            node_ids (List[str]): A list of node_ids from the nodes to delete

        """
        # delete nodes from vector store
        self._vector_store.delete_nodes(node_ids, **delete_kwargs)

        # delete from docstore only if needed
        if (
            not self._vector_store.stores_text or self._store_nodes_override
        ) and delete_from_docstore:
            for node_id in node_ids:
                self._index_struct.delete(node_id)
                self._docstore.delete_document(node_id, raise_error=False)
            self._storage_context.index_store.add_index_struct(self._index_struct)

    def _delete_from_index_struct(self, ref_doc_id: str) -> None:
        # delete from index_struct only if needed
        if not self._vector_store.stores_text or self._store_nodes_override:
            ref_doc_info = self._docstore.get_ref_doc_info(ref_doc_id)
            if ref_doc_info is not None:
                for node_id in ref_doc_info.node_ids:
                    self._index_struct.delete(node_id)

    def _delete_from_docstore(self, ref_doc_id: str) -> None:
        # delete from docstore only if needed
        if not self._vector_store.stores_text or self._store_nodes_override:
            self._docstore.delete_ref_doc(ref_doc_id, raise_error=False)

    def delete_ref_doc(
        self, ref_doc_id: str, delete_from_docstore: bool = False, **delete_kwargs: Any
    ) -> None:
        """Delete a document and its nodes by using ref_doc_id."""
        self._vector_store.delete(ref_doc_id, **delete_kwargs)
        self._delete_from_index_struct(ref_doc_id)
        if delete_from_docstore:
            self._delete_from_docstore(ref_doc_id)
        self._storage_context.index_store.add_index_struct(self._index_struct)
```

`delete_ref_doc` 的联动顺序：先按 `ref_doc_id` 从 docstore 取出该文档全部节点 id；`self._vector_store.delete(ref_doc_id, node_id=...)` 清向量库；`_delete_from_index_struct` 删结构里的节点映射；`delete_from_docstore=True` 时 `_delete_from_docstore` 连节点对象一起删；最后重新登记索引结构。真实 `delete_ref_doc` 的 `delete_from_docstore` 默认 `False`（`vector_store/base.py:424`），节点对象默认留在 docstore，便于历史回溯与再次刷新；mini 默认 `True`，不传即三库齐删。删除是按文档维度联动，不是按向量相似度，误删范围由 `ref_doc_id` 边界决定。失败路径上：向量库删除成功而结构删除失败，会留下结构里指向已删向量的悬空条目；docstore 未删（真实默认 `False`）则节点对象可再次刷新使用。`delete_from_docstore=False` 的语义是保留历史节点供回溯，`True` 则彻底清除；切换开关前先确认下游是否还有引用这些节点的缓存或外部记录。删除完成后三库计数应同步回落，快照第 6 行 3/3/3 即删除后的联动结果。

`refresh_ref_docs` 是增量更新的核心：逐条文档取已存哈希，未入库则插入并标记 `True`；哈希不一致则 `update_ref_doc`（删旧插新）并标记 `True`；哈希相同则不动、标记 `False`。返回 `refreshed_documents` 布尔列表。旧入口 `refresh()` 内部转发到本方法并打弃用 warning；`update_ref_doc` 则是「先删后插」的无条件更新。

**`llama-index-core/llama_index/core/indices/base.py · 第 412–452 行`（真实源码）**

```python
    def refresh(
        self, documents: Sequence[Document], **update_kwargs: Any
    ) -> List[bool]:
        """
        Refresh an index with documents that have changed.

        This allows users to save LLM and Embedding model calls, while only
        updating documents that have any changes in text or metadata. It
        will also insert any documents that previously were not stored.
        """
        logger.warning(
            "refresh() is now deprecated, please refer to refresh_ref_docs() to "
            "refresh ingested documents+nodes with an updated list of documents."
            "Use arefresh_ref_docs() for an asynchronous implementation"
        )
        return self.refresh_ref_docs(documents, **update_kwargs)

    def refresh_ref_docs(
        self, documents: Sequence[Document], **update_kwargs: Any
    ) -> List[bool]:
        """
        Refresh an index with documents that have changed.

        This allows users to save LLM and Embedding model calls, while only
        updating documents that have any changes in text or metadata. It
        will also insert any documents that previously were not stored.
        """
        with self._callback_manager.as_trace("refresh_ref_docs"):
            refreshed_documents = [False] * len(documents)
            for i, document in enumerate(documents):
                existing_doc_hash = self._docstore.get_document_hash(document.id_)
                if existing_doc_hash is None:
                    self.insert(document, **update_kwargs.get("insert_kwargs", {}))
                    refreshed_documents[i] = True
                elif existing_doc_hash != document.hash:
                    self.update_ref_doc(
                        document, **update_kwargs.get("update_kwargs", {})
                    )
                    refreshed_documents[i] = True

            return refreshed_documents
```

`refresh_ref_docs` 逐条文档三分支：docstore 无该文档哈希 → `insert` 入库并标记 `True`；已存哈希与新哈希不一致 → `update_ref_doc` 删旧插新并标记 `True`；哈希相同 → 不动、标记 `False`。返回 `refreshed_documents` 布尔列表，顺序与入参一致。`update_ref_doc` 是「先删后插」的无条件更新，不做哈希比对；旧入口 `refresh()` 内部转发到本方法并打弃用 warning，`update()` 转发到 `update_ref_doc`。跳过未变化文档是省成本的关键：不重算 embedding、不触发摘要/汇总类 LLM 调用。返回列表顺序与入参文档顺序一致，`True` 表示该文档被插入或更新，`False` 表示哈希未变被跳过；调用方据此判断哪些链路需要下游通知或重建缓存。`refresh()` 旧入口保留类名转发，调用时会打出弃用 warning，新代码应直接用 `refresh_ref_docs`。

mini 的 `insert` 复用 `transformations` 切分后 `_build_index_from_nodes`；`insert_nodes` 直接交构建管线；`delete_ref_doc` 从 `docstore.ref_doc_info` 取节点 id，向量库 `delete_nodes`，`delete_from_docstore=True` 时删 docstore，再逐节点弹 `nodes_dict`。`refresh_ref_doc` 是简化实现：先 `delete_ref_doc(doc_id, delete_from_docstore=True)` 再 `insert(document)`，不做哈希比对——文档内容没变也会整段重建。

**`mini_llamaindex/indices.py · 第 194–215 行`（mini 内核）**

```python
    def insert(self, document: Document) -> None:
        cur_nodes = document
        for transform in self.transformations:
            cur_nodes = transform.transform([cur_nodes])
        self._build_index_from_nodes(cur_nodes)

    def insert_nodes(self, nodes: list[TextNode]) -> None:
        self._build_index_from_nodes(nodes)

    def delete_ref_doc(self, ref_doc_id: str, delete_from_docstore: bool = True) -> None:
        node_ids = list(self.docstore.ref_doc_info.get(ref_doc_id, set()))
        self.vector_store.delete_nodes(node_ids)
        if delete_from_docstore:
            self.docstore.delete_document(ref_doc_id, raise_error=False)
        for nid in node_ids:
            self.index_struct.nodes_dict.pop(nid, None)

    def refresh_ref_doc(self, document: Document) -> None:
        # mini 版简化：真实版会对比文档 hash 做增量更新，这里直接删旧插新
        doc_id = getattr(document, "doc_id", None) or document.node_id
        self.delete_ref_doc(doc_id, delete_from_docstore=True)
        self.insert(document)
```

mini 三操作与真实同构：`insert` 复用 `transformations` 切分后 `_build_index_from_nodes`；`insert_nodes` 直接交构建管线；`delete_ref_doc` 从 `docstore.ref_doc_info` 取节点 id，向量库 `delete_nodes`，`delete_from_docstore=True` 时删 docstore，再逐节点弹 `nodes_dict`。`refresh_ref_doc` 是简化实现：先 `delete_ref_doc(doc_id, delete_from_docstore=True)` 再 `insert(document)`，不做哈希比对——内容没变也会整段重建，没有「跳过未变化文档」的成本节省。快照第 8、18 行用 `hasattr` 区分：真实无单数 `refresh_ref_doc`、mini 有。mini 刷新不做哈希比对，也就没有「未变化跳过」分支，每次调用都付一次删旧插新；接入生产链路时若文档更新频率低，应优先用真实 `refresh_ref_docs` 的哈希跳过语义，避免重复算向量与重复触发摘要 LLM。

重复文档与哈希去重要注意两层：第一层在 `from_documents` 入口 `docstore.set_document_hash(doc.id_, doc.hash)` 登记（`indices/base.py` 第 113 行）；第二层在 `refresh_ref_docs` 比对哈希跳过未变化文档。`refresh_ref_docs` 的入参是文档列表，返回布尔列表与入参一一对应；案例只刷新一篇文档，返回 `[True]`。`refresh_ref_doc`（mini）没有返回值，刷新结果要靠重新检索或读 docstore 验证。真实侧 `update_ref_doc` 不做哈希判断，调用前确认文档确实需要替换；`insert` 与 `update_ref_doc` 都不清理旧副本，重复调用会留下历史节点，这也是为什么增量更新优先走带哈希比对的 refresh。

哈希基于文档内容计算：真实侧 metadata_str 用 `metadata_separator`（默认 `"\n"`）连接各元数据键，再与文本标识按 `-` 拼接后 sha256；被 `excluded_embed/llm_metadata_keys` 排除的键只影响 EMBED/LLM 模式文本，仍计入 ALL 模式哈希。`ref_doc_id` 相同的文档再次入库才会命中同一记录；`ref_doc_id` 不同即使正文相同也会被当作新文档。教学环境里若同一篇文档重复入库，向量库与索引结构会出现重复节点，需要靠去重链路（`IngestionPipeline` 的 `docstore_strategy`）或 refresh 语义避免，不能依赖索引自身兜底。`refresh_ref_docs` 只比对已登记哈希，首次入库的文档不存在哈希记录，走插入分支；docstore 被外部清空后，哈希记录丢失，刷新会退化为全新插入，不会识别为更新。排障「刷新没生效」时先查 docstore 里该文档的哈希记录是否存在，再看新旧哈希是否一致。`refresh_ref_docs` 对未变化文档返回 `False`，这是正常跳过而非失败；调用方不要把 `False` 当成异常处理。真实侧复数方法接收文档列表，返回列表长度等于入参数量；mini 单数方法无返回值，结果需重新检索确认。`insert_nodes` 的 `add_documents(allow_update=True)` 表示同 node_id 覆盖写：重复插入同一节点对象不会产生第二条记录，重复入库风险主要来自新切分产生不同 node_id 的副本，而不是同一节点重复登记。

删除/刷新后的再查边界要分清：`delete_ref_doc` 按 `ref_doc_id` 取节点 id，向量库、索引结构联动删除；真实默认 `delete_from_docstore=False`，节点对象留在 docstore，再查时向量库与结构已无候选，召回为空而非命中旧节点。若中途只删了部分库，会出现悬空条目：结构/向量命中旧 node_id，回 docstore 取不到正文，合成阶段表现为「有标识、无内容」。历史节点残留的位置对应三库：重切分产生新 uuid 节点 id，旧节点若未被删除会留在 vector_store、docstore、`nodes_dict` 三处；mini `refresh_ref_doc` 无返回值，验证刷新结果只能重新检索或读 docstore，不能靠返回布尔值判断。

### 四、动手验证

命令（工程根目录 PowerShell）：

```powershell
python demos\run_all.py --check demo_11_incremental
```

快照文件：`outputs/expected/demo_11_incremental.txt`。应核对的关键行：

1）第 3 行（真实）与第 13 行（mini）：初始三库计数 `{'docstore': 3, 'vector_store': 3, 'nodes_dict': 3}`。
2）第 4 行（真实）与第 14 行（mini）：`insert` 后三库计数 `{'docstore': 4, 'vector_store': 4, 'nodes_dict': 4}`，新文档三库均可定位为 `True`。
3）第 6 行（真实）与第 16 行（mini）：`delete` 后回到 `{'docstore': 3, 'vector_store': 3, 'nodes_dict': 3}`，被删文档三库均不含为 `True`。
4）第 8 行：真实侧 `hasattr(ridx, "refresh_ref_doc")` 为 `False`；第 9 行 `refresh_ref_docs` 返回 `[True]`；第 10 行刷新后新文本已入库为 `True`。第 18 行：mini 侧 `hasattr(midx, "refresh_ref_doc")` 为 `True`；第 19 行刷新后新文本已入库。
5）第 22–24 行：insert 后计数、delete 后计数、刷新后新文本入库三条一致性断言两侧均 `True`；第 25 行小结记录单数/复数刷新 API 与 `delete_from_docstore` 默认值的已知差异。
6）计数链路按三库口径读：docstore 键数、vector_store 向量条数、`nodes_dict` 键数；初始 3/3/3，insert 新文档后 4/4/4，`delete_ref_doc` 回到 3/3/3，三库同步增减。第 5 行新文档三库均可定位为 `True`，第 7 行被删文档三库均不含为 `True`，分别对应插入与删除的联动完整性。第 9 行 `refresh_ref_docs` 返回 `[True]`，表示该文档被刷新；第 10 行新文本已入库，说明删旧插新完成。
7）`delete_ref_doc` 的 `delete_from_docstore` 默认值两侧相反：真实默认 `False`，删后 docstore 节点仍在；mini 默认 `True`，三库齐删。快照第 25 行小结记录了这一差异，排障时若发现「向量库没了、docstore 还有」，先检查是否走了真实默认值分支。
8）mini 侧 `refresh_ref_doc` 无返回值，不能靠布尔返回值判断刷新是否成功：核对项是刷新后重新检索能命中新文本（快照第 19 行「刷新后新文本已入库」为 `True`），或直接读 docstore 确认新节点存在；真实侧 `refresh_ref_docs` 返回 `[True]` 与入参一一对应，`False` 表示哈希未变被跳过。

### 五、自测题与答案

1）机制题：`insert(document)` 与 `insert_nodes(nodes)` 的适用边界是什么？为什么索引构造器不提供「直接吃 Document」的插入路径？

答：`insert_nodes` 接收已切分好的节点，跳过切分变换，适合程序内已有节点对象的场景；`insert` 接收文档，先跑 `transformations` 切分再入库。构造器不直接吃 `Document` 是为了保持「节点入口」与「文档入口」分离：`BaseIndex.__init__` 第 54–60 行显式拦截 `Document` 混入 `nodes`，强制文档走 `from_documents`，避免切分逻辑在多条路径上重复实现。

2）机制题：`refresh_ref_docs` 为什么能省掉 LLM 与 embedding 调用？它比对的哈希覆盖哪些内容？什么情况下「文本没变但哈希变了」？

答：哈希相同就跳过整段重建，不再算向量、不再触发摘要/汇总类 LLM 调用。哈希口径：真实侧 `hash` 取 `get_metadata_str(mode=MetadataMode.ALL)` 得到元数据串，与文本/多媒体资源标识按 `-` 拼接后做 sha256（`schema.py` 第 749、761–762 行）；元数据字段之间由 `metadata_separator`（默认 `"\n"`，第 316–318 行）连接，mini 分隔符为 `", "`（`mini_deltas.md` 第 26 行）。注意 `excluded_embed_metadata_keys` / `excluded_llm_metadata_keys` 只在 EMBED / LLM 模式下从元数据串剔除（第 343–350 行），哈希用 ALL 模式，被排除的元数据键仍参与哈希；文本没变但 metadata 被改写、或元数据字段增删，哈希也会变。反过来，仅 metadata 差异而正文相同的更新，可能被哈希判为「已变」而重建，这是哈希粒度的固有取舍。

3）失败现场排障：调用 `delete_ref_doc("d_new", delete_from_docstore=True)` 后，向量库与索引结构已删干净，但 docstore 里仍能查到该文档的节点；检查真实默认值时发现没传该参数。请解释原因并说明与 mini 的差别。

答：真实 `delete_ref_doc` 的 `delete_from_docstore` 默认 `False`（`vector_store/base.py:424`），不传该参数时节点对象留在 docstore，只清向量库与索引结构；mini 默认 `True`，不传即删 docstore。若需要三库彻底清除，真实侧必须显式传 `delete_from_docstore=True`；快照第 25 行小结记录了这一默认值差异。

4）面试追问：生产环境文档每天更新，为什么不能每次都 `delete_ref_doc` + `insert` 重建？`refresh_ref_docs` 的增量比对在成本与正确性之间怎么权衡？

答：无条件重建每次都要重算全部 embedding、重跑摘要类 LLM 调用，文档量大时成本与延迟都不可接受；`refresh_ref_docs` 按哈希跳过未变化文档，把调用压到真正变化的部分。代价是哈希粒度偏粗：metadata 改动会触发重建，且文档被拆分/合并后节点 id 变化时，增量比对可能识别为「删旧插新」。工程上要配合摄取管线的去重策略与文档版本号，避免旧版本节点残留在三库中。

# 第三篇 检索、路由与查询理解（组成 6–8）

本篇进入查询侧的前半段：索引已经建好、三库已经落盘，问题来了之后，框架要先把查询变成一次或多次检索调用，再把召回的节点交给后处理链与合成器。六类机制依次是：检索器契约与向量检索器（第 12 章）、多索引路由（第 13 章）、查询变换与子问题拆分（第 14 章）、节点后处理与重排（第 15 章）、句子窗口与自动合并（第 16 章）、多路召回融合（第 17 章）。本篇对应的 RAG 组成编号是 6（检索 Retrieval）、7（查询变换 Query Transformation）、8（后处理与重排 Postprocessing），第 17 章的融合检索器属于跨组成内容。

阅读本篇前应已读完第二篇的索引编制与持久化部分：知道 `VectorStoreIndex.from_documents` 怎么把节点写进 docstore / vector_store / index_store，知道 `NodeWithScore`、`QueryBundle`、`MetadataFilters` 三个数据基元的字段含义。本篇真实侧基线仍是 `llama-index-core 0.14.27`（仓库 main commit `84453fa`，本地源码安装，实测 `llama_index.core.__version__ == "0.14.27"`；PyPI 最新发布为 0.14.26），mini 侧对应 `mini_llamaindex` 同名模块；案例脚本在 `demos\`，确定性输出固化在 `outputs\expected\`，讲义里出现的每个分数、条数、调用次数都能在快照里逐字对上。需要说明：2026 年厂商产品重心已转向 LlamaParse / LlamaCloud，但本篇只讲开源 `llama-index-core` 这个开放工具集，案例不依赖 LlamaParse、不调用任何付费 API；遇到旧文档或教程与锁定源码冲突处，讲义按「文档口径」与「锁定源码口径（文件:行号）」两写，不以旧文档为准。

## 第 12 章 Retriever 契约与 VectorIndexRetriever

### 一、本章目标与前置

本章目标：

1）讲清 `BaseRetriever` 的方法层级：对外暴露的 `retrieve` / `aretrieve` 与子类实现的 `_retrieve` / `_aretrieve` 各自职责，以及同步/异步双轨在基类里是怎么串起来的。
2）讲清 `VectorIndexRetriever` 的构造期字段：`similarity_top_k`、`filters`、`embed_model`、`vector_store`、`node_ids`，以及 `index.as_retriever(**kwargs)` 是怎么把参数穿透进检索器构造函数的。
3）讲清 `NodeWithScore.score` 的来源：余弦相似度、4 位小数口径，以及向量库只存文本/元数据时，检索器如何从 docstore 回填带血缘关系的完整节点。
4）对照真实与 mini 在 filters 绑定时机上的差异：真实只能在构造检索器时绑定，mini 支持 `retrieve(query, filters=...)` 调用时覆盖。

前置：第 8 章 `VectorStoreIndex` 构建管线、第 10 章三库存储结构、第 2 章 `NodeWithScore` / `QueryBundle` 字段。对应案例 `demo_12_retriever.py`，快照 `outputs\expected\demo_12_retriever.txt`。本章属组成 6（检索）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 检索器基类 | BaseRetriever | 真实定义于 `base/base_retriever.py:34`；对外 `retrieve` / `aretrieve`，子类实现 `_retrieve` / `_aretrieve`；mini 对应 `mini_llamaindex/retrievers.py:33` |
| 向量索引检索器 | VectorIndexRetriever | 真实定义于 `indices/vector_store/retrievers/retriever.py:24`；查询向量化后走 vector_store 余弦 top-k；`similarity_top_k` 默认取 `DEFAULT_SIMILARITY_TOP_K` |
| 带分数节点 | NodeWithScore | `node: BaseNode` + `score: Optional[float]`；本章分数为余弦相似度，快照口径 round 到 4 位小数（如 0.6335） |
| 查询包 | QueryBundle | `query_str` 为原始问题；真实字段 `custom_embedding_strs`（属性 `embedding_strs` 回退为 `[query_str]`），`embedding` 为缓存的查询向量；mini 字段名直接为 `embedding_strs` |
| 元数据过滤器 | MetadataFilters | 真实在 `vector_stores/types.py:142`；检索器构造期绑定，`filters=None` 表示不过滤 |
| 嵌入模型 | embed_model | 检索器可用构造期显式传入，否则回退 `index._embed_model`；负责把 `embedding_strs` 聚合成查询向量 |
| 向量库 | vector_store | 检索器可用构造期显式传入，否则回退 `index.vector_store`；`query()` 接收查询向量、top-k、filters，返回候选节点与相似度 |

### 三、真实源码逐段讲解

真实侧检索器基类在 `llama_index/core/base/base_retriever.py`，向量检索器在 `llama_index/core/indices/vector_store/retrievers/retriever.py`；mini 对应 `mini_llamaindex/retrievers.py` 的 `BaseRetriever` 与 `VectorIndexRetriever`。先看真实基类对外的同步入口。

**`llama-index-core/llama_index/core/base/base_retriever.py · 第 191–227 行`（真实源码）**

```python
    @dispatcher.span
    def retrieve(self, str_or_query_bundle: QueryType) -> List[NodeWithScore]:
        """
        Retrieve nodes given query.

        Args:
            str_or_query_bundle (QueryType): Either a query string or
                a QueryBundle object.

        """
        self._check_callback_manager()
        dispatcher.event(
            RetrievalStartEvent(
                str_or_query_bundle=str_or_query_bundle,
            )
        )
        if isinstance(str_or_query_bundle, str):
            query_bundle = QueryBundle(str_or_query_bundle)
        else:
            query_bundle = str_or_query_bundle
        with self.callback_manager.as_trace("query"):
            with self.callback_manager.event(
                CBEventType.RETRIEVE,
                payload={EventPayload.QUERY_STR: query_bundle.query_str},
            ) as retrieve_event:
                nodes = self._retrieve(query_bundle)
                nodes = self._handle_recursive_retrieval(query_bundle, nodes)
                retrieve_event.on_end(
                    payload={EventPayload.NODES: nodes},
                )
        dispatcher.event(
            RetrievalEndEvent(
                str_or_query_bundle=str_or_query_bundle,
                nodes=nodes,
            )
        )
        return nodes
```

这段 `retrieve`（`base/base_retriever.py:192`）做了四件事：`_check_callback_manager()` 兜底回调管理器；把字符串包成 `QueryBundle`；在 `CBEventType.RETRIEVE` 事件轨道里调子类的 `self._retrieve(query_bundle)`；再走 `_handle_recursive_retrieval` 处理 `IndexNode` 的递归展开与按 node_id 去重。注意签名只收 `str_or_query_bundle`，**没有 filters 形参**——过滤条件在构造检索器时就已经存进 `self._filters`，调用时不能再传。事件轨道之外，基类还发了 `RetrievalStartEvent` / `RetrievalEndEvent`，这是可观测埋点，mini 用 dispatcher 的 `retrieval` span 对齐。

再看抽象方法层与异步轨道。

**`llama-index-core/llama_index/core/base/base_retriever.py · 第 262–280 行`（真实源码）**

```python
    @abstractmethod
    def _retrieve(self, query_bundle: QueryBundle) -> List[NodeWithScore]:
        """
        Retrieve nodes given query.

        Implemented by the user.

        """

    # TODO: make this abstract
    # @abstractmethod
    async def _aretrieve(self, query_bundle: QueryBundle) -> List[NodeWithScore]:
        """
        Asynchronously retrieve nodes given query.

        Implemented by the user.

        """
        return self._retrieve(query_bundle)
```

`_retrieve` 是 `@abstractmethod`（L263），子类必须实现；`_aretrieve` 在基类里有默认实现 `return self._retrieve(query_bundle)`（L280），即子类只写同步方法也能跑异步入口，异步轨道只是包了一层。这与 mini 的取舍不同：mini 只有同步 `_retrieve` 加一个 `asyncio.to_thread` 包装的 `aretrieve`（`retrievers.py:57-L62`），没有双抽象方法。

下面看真实向量检索器的构造与字段。

**`llama-index-core/llama_index/core/indices/vector_store/retrievers/retriever.py · 第 42–90 行`（真实源码）**

```python
    def __init__(
        self,
        index: VectorStoreIndex,
        similarity_top_k: int = DEFAULT_SIMILARITY_TOP_K,
        vector_store_query_mode: VectorStoreQueryMode = VectorStoreQueryMode.DEFAULT,
        filters: Optional[MetadataFilters] = None,
        alpha: Optional[float] = None,
        node_ids: Optional[List[str]] = None,
        doc_ids: Optional[List[str]] = None,
        sparse_top_k: Optional[int] = None,
        hybrid_top_k: Optional[int] = None,
        callback_manager: Optional[CallbackManager] = None,
        object_map: Optional[dict] = None,
        embed_model: Optional[BaseEmbedding] = None,
        verbose: bool = False,
        **kwargs: Any,
    ) -> None:
        """Initialize params."""
        self._index = index
        self._vector_store = self._index.vector_store
        self._embed_model = embed_model or self._index._embed_model
        self._docstore = self._index.docstore

        self._similarity_top_k = similarity_top_k
        self._vector_store_query_mode = VectorStoreQueryMode(vector_store_query_mode)
        self._alpha = alpha
        self._node_ids = node_ids
        self._doc_ids = doc_ids
        self._filters = filters
        self._sparse_top_k = sparse_top_k
        self._hybrid_top_k = hybrid_top_k
        self._kwargs: Dict[str, Any] = kwargs.get("vector_store_kwargs", {})

        callback_manager = callback_manager or CallbackManager()
        super().__init__(
            callback_manager=callback_manager,
            object_map=object_map,
            verbose=verbose,
        )

    @property
    def similarity_top_k(self) -> int:
        """Return similarity top k."""
        return self._similarity_top_k

    @similarity_top_k.setter
    def similarity_top_k(self, similarity_top_k: int) -> None:
        """Set similarity top k."""
        self._similarity_top_k = similarity_top_k
```

`VectorIndexRetriever.__init__`（`retriever.py:42`）把 `index`、`vector_store`、`embed_model` 存成私有属性：`self._vector_store = self._index.vector_store`（L61），`self._embed_model = embed_model or self._index._embed_model`（L62），`self._docstore = self._index.docstore`（L63）。`similarity_top_k` 是带 setter 的 property（L82-L90），构造期赋值后运行时仍可读可改；`filters` 存进 `self._filters`（L70），另有 `node_ids` / `doc_ids` / `sparse_top_k` / `hybrid_top_k` / `alpha` 等混合检索相关字段，纯稠密检索用不到。`**kwargs` 被收进 `self._kwargs`（L73），最终透传给 vector_store 的 `query()`。

查询向量化与召回的主体在 `_retrieve`。

**`llama-index-core/llama_index/core/indices/vector_store/retrievers/retriever.py · 第 103–115 行`（真实源码）**

```python
    @dispatcher.span
    def _retrieve(
        self,
        query_bundle: QueryBundle,
    ) -> List[NodeWithScore]:
        if self._needs_embedding():
            if query_bundle.embedding is None and len(query_bundle.embedding_strs) > 0:
                query_bundle.embedding = (
                    self._embed_model.get_agg_embedding_from_queries(
                        query_bundle.embedding_strs
                    )
                )
        return self._get_nodes_with_embeddings(query_bundle)
```

`_retrieve`（`retriever.py:104`）先判断当前模式是否需要嵌入（`_needs_embedding`，L92-L101）；需要嵌入且 `query_bundle.embedding is None` 时，用 `get_agg_embedding_from_queries(query_bundle.embedding_strs)` 把多条查询串聚合（平均后 L2 归一化）成一个查询向量，再交给 `_get_nodes_with_embeddings`。后续 `_determine_nodes_to_fetch`（L146）判断向量库返回的节点是否需要回填：向量库存了文本就只回填非文本节点，只返回 id 时全部从 docstore 取；`_insert_fetched_nodes_into_query_result`（L172）用回填的完整节点替换候选，保证结果节点带上 SOURCE / PARENT / CHILD 等血缘关系。候选分数来自 `query_result.similarities[ind]`（L220-L221），即余弦相似度，快照口径 round 到 4 位小数。

mini 的对照实现如下。

**`mini_llamaindex/retrievers.py · 第 33–69 行`（mini 内核）**

```python
class BaseRetriever:
    """检索器基类：把查询字符串包成 QueryBundle，委托子类 _retrieve。

    对应真实：llama_index/core/indices/base_retriever.py 的 BaseRetriever。
    """

    def __init__(self, filters: Optional[MetadataFilters] = None) -> None:
        self._filters = filters

    def retrieve(
        self,
        query: str | QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        bundle = query if isinstance(query, QueryBundle) else QueryBundle(query_str=str(query))
        # 调用方传入的 filters 非 None 时覆盖自身 filters
        eff_filters = filters if filters is not None else self._filters
        # 可观测埋点（对应真实 CallbackManager：on_retrieve_start/end）
        with get_dispatcher().ctx(
            "retrieval", f"{type(self).__name__}.retrieve",
            query_chars=len(bundle.query_str),
        ):
            return self._retrieve(bundle, eff_filters)

    async def aretrieve(
        self,
        query: str | QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        return await asyncio.to_thread(self.retrieve, query, filters)

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        raise NotImplementedError
```

mini `BaseRetriever`（`retrievers.py:33`）把 filters 存进 `self._filters`（L40），`retrieve` 收一个可选的 `filters` 形参：`eff_filters = filters if filters is not None else self._filters`（L49）——这是与真实的口径差异：**mini 支持调用时覆盖 filters，真实只能构造期绑定**。`aretrieve` 直接 `asyncio.to_thread` 包 `retrieve`（L62），`_retrieve` 抛 `NotImplementedError`（L69）。

**`mini_llamaindex/retrievers.py · 第 78–113 行`（mini 内核）**

```python
    def __init__(
        self,
        index: Any,
        similarity_top_k: int = 2,
        filters: Optional[MetadataFilters] = None,
        embed_model: Any = None,
        vector_store: Any = None,
    ) -> None:
        super().__init__(filters=filters)
        self._index = index
        self.similarity_top_k = similarity_top_k
        self._embed_model = embed_model
        self._vector_store = vector_store

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        embed_model = self._embed_model or self._index.embed_model
        vector_store = self._vector_store or self._index.vector_store
        query_embedding = embed_model.get_agg_embedding_from_queries(query_bundle.embedding_strs)
        results = vector_store.query(
            query_embedding,
            similarity_top_k=self.similarity_top_k,
            filters=filters,
        )
        # 向量库只存文本/元数据，血缘关系（PARENT/CHILD 等）需从 docstore 取回完整节点，
        # 对齐真实 retriever._insert_fetched_nodes_into_query_result 的回填口径。
        docstore = getattr(self._index, "docstore", None)
        if docstore is not None:
            for nws in results:
                full = docstore.get_node(nws.node.node_id)
                if full is not None:
                    nws.node = full
        return results
```

mini `VectorIndexRetriever`（`retrievers.py:78`）字段名与真实对齐：`similarity_top_k`、`filters`、`embed_model`、`vector_store`。`_retrieve`（L92）先解析 `embed_model = self._embed_model or self._index.embed_model`（L97）、`vector_store = self._vector_store or self._index.vector_store`（L98），聚合查询向量后调 `vector_store.query(...)`（L100-L104）。L105-L112 是对齐真实回填口径的实现细节：向量库里只存文本与元数据，血缘关系不在候选对象上，所以要拿 `node_id` 回 docstore 取完整节点替换 `nws.node`；取不到就保留候选对象本身。`as_retriever` 的参数穿透在 mini `indices.py` 里同样是 `**kwargs` 转发：`index.as_retriever(similarity_top_k=3, filters=...)` 直接进检索器构造函数。

把这一层放到整条 RAG 链路上看，几个设计取舍值得单独记住。第一，**检索器是索引的薄包装，不是独立存储**：`VectorIndexRetriever` 自己不保存节点与向量，它只持有 `index` 引用，运行时从 `index.vector_store` 取候选、从 `index.docstore` 回填血缘；换一个底层检索器（摘要检索器、关键词表检索器、路由/融合检索器）遵循的是同一个 `BaseRetriever` 契约，查询引擎只面向 `retrieve()` 返回的 `list[NodeWithScore]` 编程，不关心候选从哪来。第二，**filters 绑定在构造期而非调用期**，原因是过滤条件属于「这个检索器服务哪一片数据」的静态约束：同一个索引可以派生出多个检索器，各自绑定不同的 metadata 范围（材料类、线束类、预测类），调用时临时改 filters 会破坏这种复用语义；真实基类 `retrieve` 签名因此不设 filters 形参，mini 为了教学便利开放了调用时覆盖，这是已标注的差异，不要反推成真实行为。第三，**查询向量化是多串聚合而不是单串编码**：`get_agg_embedding_from_queries` 把 `embedding_strs` 里的多条文本分别编码、求平均后再 L2 归一化，这正是第 14 章 HyDE 能把「假设段落 + 原始问题」一起参与检索的底层入口；如果查询包只有原始问题，聚合结果就是单串编码。第四，**回填是外部向量库接入的必要步骤**：生产上接 FAISS、Qdrant、PGVector 等外部库时，向量库通常只存向量、节点 id 与少量元数据，节点的 SOURCE/PREVIOUS/NEXT/PARENT/CHILD 关系、完整正文都在 docstore；不回填，后续句子窗口替换、父子合并、出处追溯都会拿到缺字段的半截节点。第五，**分数口径要和排序算法对齐**：本章分数是余弦相似度，快照 round 到 4 位小数；摘要类、关键词表类检索器返回的节点 `score=None`，叠相似度阈值或 RRF 之前要先确认 None 的处理口径，避免把无分数节点误当 0 分参与排序。

`as_retriever(**kwargs)` 的穿透路径值得在面试里讲清楚：`VectorStoreIndex.as_retriever`（`indices/vector_store/base.py:112-L124`）内部懒加载 `VectorIndexRetriever`，除了把 `self`、`node_ids`、`callback_manager`、`object_map` 显式传入，其余参数全部 `**kwargs` 转发给构造函数；所以 `similarity_top_k`、`filters`、`embed_model`、`vector_store` 这些构造期字段都能在 `as_retriever(...)` 调用点直接给出，不必先建检索器再改私有属性。反过来，构造函数里没接收的 kwargs 会被收进 `self._kwargs`（`retriever.py:73`，取值为 `kwargs.get("vector_store_kwargs", {})`），最终透传给 vector_store 的 `query()`，这是给特定向量库留的扩展口。

构造期字段的默认值与失败路径值得逐字段交代。1）**`similarity_top_k` 默认取 `DEFAULT_SIMILARITY_TOP_K`**（`retriever.py:45`），不是写死的常数；它是带 setter 的 property（L82-L90），构造之后仍可改写私有字段，但改动不会重建索引、也不影响已经写进向量库的候选。2）**`node_ids` / `doc_ids` 是额外的检索范围约束，与 `filters` 叠加为 AND**（L49-L50、L68-L70）：前者只在指定节点内找，后者只在指定文档下找；它们与 `filters` 是两套约束，filters 走元数据条件、node_ids/doc_ids 走 id 白名单。检索器在 `_build_vector_store_query`（L130-L141）把 `node_ids`、`doc_ids`、`filters` 一并写进同一份 `VectorStoreQuery`，由向量库召回时取交集——三者同时满足才保留，retriever 层不再做第二轮 Python 过滤；若 id 白名单与 filters 互斥，候选集合直接为空，不会出现一方覆盖另一方。纯稠密检索不填时三者都为 `None`。mini `stores.py:368-L372` 同样先按 `node_ids` 白名单跳过、再套 `_matches` 过滤，是同一套 AND 口径（mini 的 query 未接 `doc_ids` 形参）。3）**`_needs_embedding` 决定这一轮要不要编码查询**（L92-L101）：只有向量库是可嵌入查询、且模式不是文本搜索或稀疏检索时才为真；模式不匹配时即使给了 `embed_model` 也不会调用它。4）**`embed_model` 与 `vector_store` 的空值回退**：构造期显式传入就用传入值，否则回退索引绑定的 `_embed_model` / `vector_store`（L61-L62）；如果索引本身没绑嵌入模型、检索器也没传，编码阶段才会在 `get_agg_embedding_from_queries` 处暴露模型缺失，而不是构造期就报错。5）**真实多出来的抽象层代价**：`BaseRetriever` 在入口前加了回调兜底、`QueryBundle` 归一、事件轨道、递归展开与去重几层包装，子类只需实现 `_retrieve`；代价是排查一次召回要分清是入口包装改了候选，还是子类检索逻辑返回了候选。mini 把这些层压平成 `retrieve` 直接调 `_retrieve`，学习时更容易看到主干，落到真实侧再按基类链条逐层对应。

mini 对照这几个字段时同样留了回退：`embed_model`、`vector_store` 不传则取索引绑定值（`retrievers.py:97-L98`），`similarity_top_k` 作为构造期字段保存；差别只在 mini 把 filters 开放成调用时可覆盖，真实侧不开放。排查一侧召回为空时，按「查询串是否进了嵌入聚合、嵌入模型是否回退成功、filters/id 白名单是否把候选过滤干净、docstore 能否回填完整节点」四段顺序定位，不要一上来就怀疑向量库本身。

再补两个基类层面常被追问的点。1）**同步/异步双轨**：`retrieve`（`base/base_retriever.py:192`）与 `aretrieve`（L230）是对外两条入口，分别落到子类的 `_retrieve`（L263）与 `_aretrieve`（L273）；`_aretrieve` 基类默认回退同步实现，子类只写 `_retrieve` 时异步入口照样能跑，只是内部用线程包装。工程上如果底层向量库提供原生异步接口，应显式实现 `_aretrieve`，避免同步阻塞占住事件循环。2）**递归展开与去重**：`retrieve` 末尾的 `_handle_recursive_retrieval` 负责把召回的 `IndexNode`（引用其他索引的节点）继续展开成子节点，并按 node_id 去重；纯稠密检索器返回普通 `TextNode`，这条路径不触发。3）**事件埋点**：`RetrievalStartEvent` / `RetrievalEndEvent` 沿回调管理器发出，检索耗时、候选数、查询串都可被观测 handler 接住；mini 用 dispatcher 的检索 span 对齐这条可观测链。4）**分数 None 的来源**：本章 `VectorIndexRetriever` 走余弦打分，所以候选都带分数；摘要检索器、关键词表检索器等不做相似度计算的实现返回 `score=None`，下游处理器（第 15 章）与融合层（第 17 章）必须先约定 None 口径，这也是快照两侧把 None 分别记 0.0 还是直接丢弃时要先确认契约的原因。

### 四、动手验证

命令（工程根目录 PowerShell，真实侧自动走 `.venv`）：

```powershell
python demos\run_all.py --check demo_12
```

快照 `outputs\expected\demo_12_retriever.txt` 关键行：

1）真实侧 top3（第 4 行）：`[(0.6335, 'd_pred', '成本预测：碳酸锂价格回落后，动力电池包的'), (0.2172, 'd_harness', '线束选型：铜价每上涨 10%，低压线束单'), (0.2132, 'd_alum', '材料选型：铝合金冲压件比钢板件轻 30%')]`，top1 分数 0.6335。
2）异步一致性（第 5 行）：`aretrieve 与 retrieve 结果相同: True`。
3）filters 命中（第 6 行）：`filters=材料 命中: ['d_alum']`，只保留 `cat=材料` 的节点。
4）引擎回填（第 7 行）：`qe.retrieve 与 retriever.retrieve 出处一致: True`；查询引擎 `retrieve()` 暴露的候选与直接调检索器一致。
5）mini 侧第 11–14 行与真实逐项相同；第 17–20 行一致性断言全部 `True`；第 21 行记录已知差异：真实 `retrieve` 不接受 filters 调用参数，mini 支持调用时覆盖，两侧查询引擎均暴露 `retrieve()` 回填检索结果，filters 在两侧都以私有属性保存。

### 五、自测题与答案

1）机制题：真实 `BaseRetriever` 为什么把入口方法叫 `retrieve`、子类实现叫 `_retrieve`？两层各自做什么？

答：基类 `retrieve`（`base/base_retriever.py:192`）负责回调管理、包 `QueryBundle`、挂 RETRIEVE 事件轨道、调子类 `_retrieve`、递归展开与去重；`_retrieve`（L263 抽象方法）由子类实现真正的检索逻辑。异步侧 `aretrieve`（L230）调 `_aretrieve`，基类 `_aretrieve` 默认回退同步 `_retrieve`（L280）。mini 对应 `retrievers.py:42` 与 `retrievers.py:64`。

2）机制题：`VectorIndexRetriever` 的 `embed_model` 与 `vector_store` 都可以不传，不传时从哪里取？

答：构造函数 `retriever.py:61-L62`：`self._vector_store = self._index.vector_store`，`self._embed_model = embed_model or self._index._embed_model`；docstore 来自 `self._index.docstore`（L63）。mini 对应 `retrievers.py:97-L98`，回退 `self._index.embed_model` / `self._index.vector_store`。

3）失败现场排障：你在真实侧手写了一个检索器，构造后调用 `retriever.retrieve("问题", filters=MetadataFilters(...))`，报 `TypeError: retrieve() got an unexpected keyword argument 'filters'`。问题出在哪、怎么改？

答：真实 `BaseRetriever.retrieve` 签名只收 `str_or_query_bundle`（`base/base_retriever.py:192`），filters 只能在构造期绑定：`ridx.as_retriever(filters=FILTER)`（对应 `indices/vector_store/base.py:112-L124` 的 `**kwargs` 穿透）。改法是把 filters 放进 `as_retriever(...)` 或 `VectorIndexRetriever(..., filters=...)`，而不是调用时传。mini `retrievers.py:45` 才支持调用时覆盖，这是两条轨道的已对齐差异，不能当成真实行为。

4）面试追问：向量库返回的候选节点为什么还要回 docstore 回填？不回填会丢什么？

答：向量库侧通常只保存文本、元数据与向量；节点的血缘关系（SOURCE/PREVIOUS/NEXT/PARENT/CHILD）存在 docstore 的完整节点上。真实 `_determine_nodes_to_fetch`（`retriever.py:146`）与 `_insert_fetched_nodes_into_query_result`（L172）负责按 id 回填；若不回填，候选节点拿不到上游文档与父子节点，后续句子窗口、自动合并、出处追溯都会失效。mini 对应 `retrievers.py:105-L112`。

## 第 13 章 路由：RouterRetriever 与 RouterQueryEngine

### 一、本章目标与前置

本章目标：

1）讲清路由的三要素：选择器（selector）、候选工具列表、单选/多选决策；`RouterRetriever` 与 `RouterQueryEngine` 分别挂在检索层与查询引擎层。
2）对照真实与 mini 的工具封装：真实候选是 `Sequence[RetrieverTool]` / `Sequence[QueryEngineTool]`，mini 用 `dict[str, BaseRetriever]`；选择器真实解析 JSON 列表 `[{"choice":1,"reason":...}]`，mini 正则取首个整数。
3）讲清 `RouterQueryEngine` 的真实流程：选择器选定引擎 → 单选直接返回该引擎 Response，多选才走 `combine_responses` 汇总；mini 未实现该引擎，案例只用 `RouterRetriever` 演示，不伪造输出。
4）讲清路由错选的兜底：选择器解析失败时真实抛 `ValueError("Failed to select retriever")`，mini 回退默认检索器或字典第一个键。

前置：第 12 章检索器契约、第 9 章多索引类型、第 23 章工具封装（`QueryEngineTool` / `RetrieverTool` 字段级契约在该章展开）。对应案例 `demo_13_router.py`，快照 `outputs\expected\demo_13_router.txt`。本章属组成 7（路由检索）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 路由检索器 | RouterRetriever | 真实定义于 `retrievers/router_retriever.py:20`；持有 selector 与 `retriever_tools` 列表，检索前先选一个或多个子检索器 |
| 路由查询引擎 | RouterQueryEngine | 真实定义于 `query_engine/router_query_engine.py:95`；持有 selector 与 `query_engine_tools`，选定后返回该引擎的 Response；mini 未实现 |
| 选择器基类 | BaseSelector | 真实在 `base/base_selector.py:79`；public 方法 `select(choices: Sequence[MetadataType], query: QueryType)`，内部再 `_select(choices=..., query=...)`，返回 `SelectorResult`；单选取 `.ind` / `.reason`，多选取 `.inds` / `.reasons`；mini 简化为返回 `(下标, 理由)` 二元组 |
| LLM 单选选择器 | LLMSingleSelector | 真实在 `selectors/llm_selectors.py:49`；经 `SelectionOutputParser` 解析 JSON 列表；mini 在 `retrievers.py:197`，正则取首个合法整数 |
| 检索器工具 | RetrieverTool | 包装子检索器，暴露 `metadata.name` / `metadata.description` 供选择器看到候选描述；真实 `tools/retriever_tool.py` |
| 查询引擎工具 | QueryEngineTool | 包装子查询引擎，字段同 `RetrieverTool`；真实 `tools/query_engine.py` |
| 选择结果 | SelectorResult | 真实含 `selections` 列表，单选时 `result.ind`、`result.reason`，多选时 `result.inds`；索引在选择器内部做了 0 起换算 |

### 三、真实源码逐段讲解

真实侧路由检索器在 `retrievers/router_retriever.py`，路由查询引擎在 `query_engine/router_query_engine.py`，选择器在 `selectors/llm_selectors.py`；mini 对应 `mini_llamaindex/retrievers.py` 的 `LLMSingleSelector` 与 `RouterRetriever`。先看真实路由检索器的构造。

**`llama-index-core/llama_index/core/retrievers/router_retriever.py · 第 35–54 行`（真实源码）**

```python
    def __init__(
        self,
        selector: BaseSelector,
        retriever_tools: Sequence[RetrieverTool],
        llm: Optional[LLM] = None,
        objects: Optional[List[IndexNode]] = None,
        object_map: Optional[dict] = None,
        verbose: bool = False,
    ) -> None:
        self._llm = llm or Settings.llm
        self._selector = selector
        self._retrievers: List[BaseRetriever] = [x.retriever for x in retriever_tools]
        self._metadatas = [x.metadata for x in retriever_tools]

        super().__init__(
            callback_manager=Settings.callback_manager,
            object_map=object_map,
            objects=objects,
            verbose=verbose,
        )
```

`RouterRetriever.__init__`（`router_retriever.py:35`）把候选工具拆成两份：`self._retrievers = [x.retriever for x in retriever_tools]`（L46），`self._metadatas = [x.metadata for x in retriever_tools]`（L47）。注意构造期收的是 `Sequence[RetrieverTool]`，检索器本体从工具的 `.retriever` 字段取；选择器看不到裸检索器，只看得到 `ToolMetadata`（name / description），这正是工具描述质量决定路由准不准的原因。`llm` 缺省回退 `Settings.llm`（L44）。

路由决策与委托在 `_retrieve`。

**`llama-index-core/llama_index/core/retrievers/router_retriever.py · 第 78–106 行`（真实源码）**

```python
    def _retrieve(self, query_bundle: QueryBundle) -> List[NodeWithScore]:
        with self.callback_manager.event(
            CBEventType.RETRIEVE,
            payload={EventPayload.QUERY_STR: query_bundle.query_str},
        ) as query_event:
            result = self._selector.select(self._metadatas, query_bundle)

            if len(result.inds) > 1:
                retrieved_results = {}
                for i, engine_ind in enumerate(result.inds):
                    logger.info(
                        f"Selecting retriever {engine_ind}: {result.reasons[i]}."
                    )
                    selected_retriever = self._retrievers[engine_ind]
                    cur_results = selected_retriever.retrieve(query_bundle)
                    retrieved_results.update({n.node.node_id: n for n in cur_results})
            else:
                try:
                    selected_retriever = self._retrievers[result.ind]
                    logger.info(f"Selecting retriever {result.ind}: {result.reason}.")
                except ValueError as e:
                    raise ValueError("Failed to select retriever") from e

                cur_results = selected_retriever.retrieve(query_bundle)
                retrieved_results = {n.node.node_id: n for n in cur_results}

            query_event.on_end(payload={EventPayload.NODES: retrieved_results.values()})

        return list(retrieved_results.values())
```

`_retrieve`（`router_retriever.py:78`）先 `self._selector.select(self._metadatas, query_bundle)`（L83）。多选分支 `len(result.inds) > 1`（L85）遍历所有选中检索器并按 node_id 合并；单选分支 `result.ind` 定位 `self._retrievers[result.ind]`（L96），调 `selected_retriever.retrieve(query_bundle)`（L101）。L98-L99 是兜底：下标取不到时抛 `ValueError("Failed to select retriever")`，不静默落到第一个检索器。结果按 node_id 去重后返回（L102）。

真实 `RouterQueryEngine` 的查询流程与路由检索器同构，但返回的是 Response 而不是节点。

**`llama-index-core/llama_index/core/query_engine/router_query_engine.py · 第 160–203 行`（真实源码）**

```python
    def _query(self, query_bundle: QueryBundle) -> RESPONSE_TYPE:
        with self.callback_manager.event(
            CBEventType.QUERY, payload={EventPayload.QUERY_STR: query_bundle.query_str}
        ) as query_event:
            result = self._selector.select(self._metadatas, query_bundle)

            if len(result.inds) > 1:
                responses = []
                for i, engine_ind in enumerate(result.inds):
                    log_str = (
                        f"Selecting query engine {engine_ind}: {result.reasons[i]}."
                    )
                    logger.info(log_str)
                    if self._verbose:
                        print_text(log_str + "\n", color="pink")

                    selected_query_engine = self._query_engines[engine_ind]
                    responses.append(selected_query_engine.query(query_bundle))

                if len(responses) > 1:
                    final_response = combine_responses(
                        self._summarizer, responses, query_bundle
                    )
                else:
                    final_response = responses[0]
            else:
                try:
                    selected_query_engine = self._query_engines[result.ind]
                    log_str = f"Selecting query engine {result.ind}: {result.reason}."
                    logger.info(log_str)
                    if self._verbose:
                        print_text(log_str + "\n", color="pink")
                except ValueError as e:
                    raise ValueError("Failed to select query engine") from e

                final_response = selected_query_engine.query(query_bundle)

            # add selected result
            final_response.metadata = final_response.metadata or {}
            final_response.metadata["selector_result"] = result

            query_event.on_end(payload={EventPayload.RESPONSE: final_response})

        return final_response
```

`RouterQueryEngine._query`（`router_query_engine.py:160`）同样先 `select`（L164）。多选时逐个 `query` 收集 responses，再用 `combine_responses`（L35）默认 `TreeSummarize` 汇总（L179-L182）；单选直接 `selected_query_engine.query(query_bundle)`（L195）。最终把 `selector_result` 写进 `final_response.metadata`（L199）。构造期 `self._query_engines = [x.query_engine for x in query_engine_tools]`（L121），`self._summarizer` 缺省新建 `TreeSummarize`（L123-L126）。

选择器的解析口径是本章重点差异。

**`llama-index-core/llama_index/core/selectors/llm_selectors.py · 第 101–118 行`（真实源码）**

```python
    def _select(
        self, choices: Sequence[ToolMetadata], query: QueryBundle
    ) -> SelectorResult:
        # prepare input
        choices_text = _build_choices_text(choices)

        # predict
        prediction = self._llm.predict(
            prompt=self._prompt,
            num_choices=len(choices),
            context_list=choices_text,
            query_str=query.query_str,
        )

        # parse output
        assert self._prompt.output_parser is not None
        parse = self._prompt.output_parser.parse(prediction)
        return _structured_output_to_selector_result(parse)
```

`LLMSingleSelector._select`（`llm_selectors.py:101`）把候选描述拼成文本，`self._llm.predict(...)`（L108），再交给 `self._prompt.output_parser.parse(prediction)`（L117）。解析器是 `SelectionOutputParser`（`output_parsers/selection.py:38`）：先 `_marshal_llm_to_json` 清洗，`json.loads` 成列表，元素必须含 `choice` 与 `reason` 两个键（L33-L35）；JSON 失败再退到 yaml，仍失败抛 `OutputParserException`。`_structured_output_to_selector_result`（`llm_selectors.py:36-L46`）把 `answer.choice - 1` 换成 0 起下标。也就是说真实要求 LLM 回结构化 JSON，解析不通过直接报错，不猜数字。

mini 的对照实现如下。

**`mini_llamaindex/retrievers.py · 第 197–222 行`（mini 内核）**

```python
class LLMSingleSelector(BaseSelector):
    """LLM 单选：拼编号选项 → 解析回复里的第一个整数。

    对应真实：llama_index/core/selectors/llm_selectors.py 的 LLMSingleSelector。
    mini 版简化：真实版用结构化选择器 / 多选分支，mini 版只解析首个合法数字。
    """

    def __init__(self, llm: LLM, prompt_template: Optional[PromptTemplate] = None) -> None:
        self._llm = llm
        self._prompt_template = prompt_template

    def select(self, query_bundle: QueryBundle, choices: list[dict[str, Any]]) -> tuple[int, str]:
        lines: list[str] = []
        for i, choice in enumerate(choices):
            name = choice.get("tool_name") or choice.get("name", "")
            desc = choice.get("tool_description") or choice.get("description", "")
            lines.append(f"{i + 1}. {name}: {desc}")
        prompt = "\n".join(lines) + "\nAnswer with the number:"
        response = self._llm.complete(prompt).text
        numbers = re.findall(r"\d+", response)
        n = len(choices)
        for raw in numbers:
            idx = int(raw)
            if 1 <= idx <= n:
                return idx - 1, response.strip()
        return 0, "parse_failed"
```

mini `LLMSingleSelector`（`retrievers.py:197`）拼 prompt 时编号从 1 开始（L213），回复用 `re.findall(r"\d+", response)`（L216）取所有数字，循环挑第一个落在 `1..n` 区间的（L218-L221）；一个都不合法就回退 `(0, "parse_failed")`（L222）。这是 mini 版简化：真实走结构化 JSON 解析，mini 只做裸序号正则。

**`mini_llamaindex/retrievers.py · 第 225–267 行`（mini 内核）**

```python
class RouterRetriever(BaseRetriever):
    """路由检索器：先用选择器挑一个子检索器，再委托它检索。

    对应真实：llama_index/core/retrievers/router_retriever.py。
    """

    def __init__(
        self,
        selector: BaseSelector,
        retriever_dict: dict[str, BaseRetriever],
        default_retriever: Optional[str] = None,
    ) -> None:
        super().__init__()
        self._selector = selector
        self._retriever_dict = dict(retriever_dict)
        self._default_retriever = default_retriever
        self.last_selection: tuple[Optional[str], str] = (None, "")

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        choices: list[dict[str, Any]] = []
        keys = sorted(self._retriever_dict.keys())
        for key in keys:
            r = self._retriever_dict[key]
            choices.append(
                {
                    "index": len(choices),
                    "tool_name": key,
                    "tool_description": getattr(r, "description", key),
                }
            )
        idx, reason = self._selector.select(query_bundle, choices)
        chosen_key = keys[idx] if 0 <= idx < len(keys) else None
        if chosen_key is None:
            chosen_key = self._default_retriever or keys[0]
        self.last_selection = (chosen_key, reason)
        retriever = self._retriever_dict[chosen_key]
        if hasattr(retriever, "_retrieve"):
            return retriever._retrieve(query_bundle, filters)
        return retriever.retrieve(query_bundle, filters)
```

mini `RouterRetriever`（`retrievers.py:225`）构造收 `retriever_dict: dict[str, BaseRetriever]`（L234），键即工具名。`_retrieve`（L243）按键排序造 choices（L249-L258），`select` 拿到下标后 `chosen_key = keys[idx]`（L260）；越界时 `chosen_key = self._default_retriever or keys[0]`（L262）——这是 mini 对真实 `ValueError` 兜底的简化：解析失败回退默认检索器或字典第一个键。`self.last_selection`（L241）记录本轮 `(键, 理由)`，供案例观测。mini 没有 `RouterQueryEngine`：`hasattr(m, "RouterQueryEngine")` 为 `False`，快照第 16 行如实记录，案例只用路由检索器演示。

路由这一层的机制要点可以拆成「候选怎么暴露给模型」「模型怎么选」「选错怎么收场」三段理解。第一，**候选必须包成工具**：选择器看不到检索器/引擎的内部实现，只看到 `ToolMetadata` 的 name 与 description；模型选不选得中，几乎完全取决于工具描述写得是否覆盖了用户可能的提问措辞。真实 `RetrieverTool` / `QueryEngineTool` 构造时要显式给 `name` 与 `description`，描述越偏「这个索引回答哪类问题」而不是「这个检索器怎么实现」，路由越稳。第二，**单选与多选是同一套选择器的两个分支**：`SelectorResult.inds` 长度大于 1 走多选，遍历所有选中候选合并结果；长度为 1 走单选，直接委托一个。选择器由 `from_defaults(..., select_multi=...)` 配 `LLMMultiSelector` 切换，`RouterRetriever` / `RouterQueryEngine` 自身不判断单选多选，只消费选择器返回的 `inds`。第三，**结构化解析 vs 正则解析的鲁棒性差异**：真实选择器要求模型回 JSON 列表，`SelectionOutputParser` 先清洗、再 `json.loads`、退 yaml、最后抛异常，整条链路对格式偏离是显式报错；mini 正则取首个合法整数，容错更宽但也更容易把模型话里的非候选数字误当成选择结果，所以 mini 额外留了 `default_retriever` 兜底。第四，**检索层路由与引擎层路由的差别只在委托对象**：`RouterRetriever` 把选中的检索器结果合并成节点列表，`RouterQueryEngine` 把选中的引擎 Response 汇总；多选时引擎层要再经 `TreeSummarize` 把多段子答案压成一条，检索层不需要这步汇总。第五，**路由错选的兜底是工程取舍而非默认能力**：真实链路在选择器下标取不到时抛 `ValueError("Failed to select retriever")`，把问题暴露出来而不是静默走错库；mini 回退默认/首个候选，代价是错选不会报错，排查时要先看 `last_selection` 记录的本轮决策。

还要注意一个常被忽略的字段：真实 `RouterQueryEngine._query` 最后把 `selector_result` 写进 `final_response.metadata["selector_result"]`（`router_query_engine.py:199`），线上排查「这次答案到底从哪个库来的」可以直接读这个元数据；`RouterRetriever` 侧则把选中检索器与理由打在日志里（`router_retriever.py:89`、L97）。教学案例里用脚本化 LLM 按调用奇偶返回 1/2，正是为了在离线环境下确定性地覆盖「命中索引 A」「命中索引 B」两条路径，快照第 3–4 行与第 7–8 行的出处序列就是这条决策路径的结果。

真实侧还有两种路由变体需要在面试里分清：`RetrieverRouterQueryEngine`（`query_engine/router_query_engine.py:264`）与 `ToolRetrieverRouterQueryEngine`（L316），它们在 `RouterQueryEngine` 基础上包装不同的委托对象；`combine_responses`（L35）是多选汇总时合并多段 Response 的钩子。`RouterRetriever` 与 `RouterQueryEngine` 共用同一个选择器契约：选择器只认 `ToolMetadata` 的 name/description，返回 `SelectionResult.inds`，委托对象是检索器还是查询引擎由外层容器决定。工程实践上，路由层不要塞太多候选：候选越多、描述越难写清楚，选择器越容易在相近索引之间摇摆；边界清晰的两三个索引走路由最稳，边界模糊时应回到单一索引加后处理。另外要记住选择结果本身是可观测的：真实 `RouterQueryEngine` 把 `selector_result` 写进 Response metadata（`router_query_engine.py:199`），排查「答案从哪个库来」时优先读这个字段，而不是猜检索顺序。

选择结果的数据结构与单/多选切换，是面试里容易被追问的底层细节。1）**`SelectorResult` 内部是 `selections` 列表**（`base/base_selector.py:20` 起，`MultiSelection.selections`；别名 `SelectorResult = MultiSelection` 在 L51；单项 `SingleSelection` 在 L13-L17，含 `index` 与 `reason`）：对外暴露 `.ind` / `.reason` 取第一项（L26-L39），`.inds` / `.reasons` 取整列（L42-L47）。单选时列表长度为 1，多选时长度大于 1；检索器/引擎层判断的是列表长度，而不是单独问「这是不是多选」。2）**选择器本身分单/多选两类**：`LLMSingleSelector`（`llm_selectors.py:49`）与 `LLMMultiSelector`（L140）各自 `from_defaults` 构造；路由容器不内置多选逻辑，只消费选择器给出的 `inds`。3）**编号口径**：选择器 prompt 里候选编号从 1 开始列给模型，解析回来的 `choice` 也要减 1 换成 0 起下标（`llm_selectors.py:36-L46`）；这一步换算漏掉会出现「选了第一个却查到第二个」的错位，属于典型的路由排障点。4）**工具描述怎么写才稳**：`ToolMetadata.name` 用短标识，`description` 写清「这个索引回答哪类问题、不回答哪类问题」，把业务词汇、常见问法覆盖进去；描述若只写检索器实现方式，模型在相近候选间没有区分依据。5）**真实 list 契约与 mini dict 契约的分歧**：真实构造收 `Sequence[RetrieverTool]` / `Sequence[QueryEngineTool]`，检索器本体与元数据从工具字段拆出；mini 收 `dict[str, BaseRetriever]`，键当工具名、值当检索器。分歧只在构造入口，下游「按选定下标/键委托」的主干一致；移植时先把工具列表转成字典，再进 mini 路由。6）**错选排查顺序**：先看选择器返回的 `reason` 与 `inds` 对不对，再看选中候选的描述是否覆盖了问题措辞，最后才看子检索器召回；不要在子检索器里找路由层的问题。7）**工具列表顺序与编号的对应**：真实按传入 `retriever_tools` 的顺序列候选，编号从 1 起，选择器回的 `choice` 减 1 后必须落回同一下标；顺序被打乱或重复构造工具，会造成「描述对得上、委托对象错位」。mini 侧字典按键排序后再造 choices（`retrievers.py:249-L258`），键序与真实列表序不必强求一致，但键名要稳定可读。8）**引擎层路由的额外一步汇总**：多选时查询引擎层要把多段 Response 交给汇总器压成一条，检索层只合并节点列表；这也是 mini 暂缺 `RouterQueryEngine` 的原因——它除了路由还要持有汇总器，教学案例先用 `RouterRetriever` 把选择与委托主干讲清，引擎层的汇总能力对照真实源码理解。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_13
```

快照 `outputs\expected\demo_13_router.txt` 关键行：

1）真实路由检索器（第 3–4 行）：查询 A 命中 `['d_alum', 'd_harness']`，查询 B 命中 `['d_logi', 'd_pred']`，两个查询分别落到材料/线束索引与预测/物流索引。
2）真实路由查询引擎（第 7–8 行）：引擎查询 A 命中 `['d_alum', 'd_harness']`，引擎查询 B 命中 `['d_logi', 'd_pred']`。
3）mini 路由检索器（第 11–13 行）：出处序列与真实一致；`mini 最近一次选择: ('pred_logi', '2')`，即第二次选择命中第二个检索器。
4）mini 引擎路由（第 16–17 行）：`mini 是否实现 RouterQueryEngine: False`，降级说明为「mini 内核未实现 RouterQueryEngine，本案例仅对照 RouterRetriever；真实侧的查询引擎路由能力在 mini 中暂缺，不伪造输出」。
5）第 20–23 行一致性断言通过；第 23 行记录已知差异：真实 `RouterRetriever` 收 `RetrieverTool` 列表、选择器解析 JSON 列表 `[{choice, reason}]`；mini 收 `{名称: 检索器}` 字典、选择器正则解析首个整数；mini 未实现 `RouterQueryEngine`。

### 五、自测题与答案

1）机制题：路由检索器为什么不直接持有 `BaseRetriever` 列表，而要包成 `RetrieverTool`？

答：选择器决策依据是候选的元数据（名称、描述），不是检索器本体。真实 `RouterRetriever.__init__`（`router_retriever.py:46-L47`）把工具拆成 `_retrievers` 与 `_metadatas` 两份；`RetrieverTool` 包装后暴露 `metadata.name` / `metadata.description`。检索器能力再强，工具描述写得含糊，选择器就可能选错。

2）机制题：`RouterQueryEngine` 单选与多选在返回路径上有什么区别？

答：单选直接返回选中引擎的 Response（`router_query_engine.py:195`）；多选逐个 `query` 收集 responses，再走 `combine_responses`（L35）用默认 `TreeSummarize` 汇总（L179-L182）。构造期 `self._summarizer` 缺省新建（L123-L126）。

3）失败现场排障：真实侧你给路由检索器配的脚本化 LLM 回了一句「我建议选第二个，因为更相关」，没有 JSON，路由直接抛异常。真实与 mini 各自会怎么表现？

答：真实 `SelectionOutputParser.parse`（`selection.py:72-L101`）JSON 解析失败退 yaml，仍失败抛 `OutputParserException`，选择器层不猜数字；`RouterRetriever` 下标取不到时再抛 `ValueError("Failed to select retriever")`（`router_retriever.py:98-L99`）。mini 正则取首个合法整数，取不到回退 `(0, "parse_failed")`（`retrievers.py:222`），路由检索器再回退默认检索器或字典第一个键（L262）。

4）面试追问：如果一个问题同时跨两个知识库，路由只选一个检索器会漏召回，框架里的多选路由是怎么处理的？

答：`RouterRetriever` / `RouterQueryEngine` 都看 `result.inds` 长度：多选时遍历所有选中检索器并行/逐个检索，结果按 node_id 合并（检索器层 `router_retriever.py:85-L93`）；查询引擎层多选 responses 交给 `combine_responses` 汇总（`router_query_engine.py:179-L182`）。选择器由 `select_multi` / `LLMMultiSelector` 决定是单选还是多选。

## 第 14 章 查询变换：HyDE 与子问题拆分

### 一、本章目标与前置

本章目标：

1）讲清 `BaseQueryTransform` 的方法层级：真实 `run` / `_run`，mini `transform`；变换产出的 `QueryBundle` 把多条嵌入串挂在 `embedding_strs`（真实字段 `custom_embedding_strs`）上。
2）讲清 `HyDEQueryTransform`：`include_original` 开关、假设文档如何参与嵌入聚合；`TransformQueryEngine` 如何在查询前包一层变换。
3）讲清 `SubQuestionQueryEngine`：规划阶段拆子问题 → 逐子问题调子引擎 → 汇总合成；真实经 `LLMQuestionGenerator` + `response_synthesizer` 构造，mini 用工具字典 + 「子问题|工具名」文本行。
4）算清查询变换多花的 LLM 调用次数：快照里裸查询 1 次、HyDE 包装后 2 次，变换引擎多 1 次。

前置：第 12 章检索器与 `QueryBundle`、第 18 章回答合成（本章只用到合成器接口）、第 6 章嵌入聚合 `get_agg_embedding_from_queries`。对应案例 `demo_14_query_transform.py`，快照 `outputs\expected\demo_14_query_transform.txt`。本章属组成 7（查询变换）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 查询变换基类 | BaseQueryTransform | 真实在 `indices/query/query_transform/base.py:30`；对外 `run(bundle, metadata=None)`，子类实现 `_run`；mini 在 `query.py:24`，方法名 `transform` |
| HyDE 查询变换 | HyDEQueryTransform | 真实在 `base.py:96`；先让 LLM 生成假设答案段落，用段落（可再加原始问题）作为嵌入串；`include_original=True` 为默认 |
| 嵌入串列表 | embedding_strs / custom_embedding_strs | 真实 `QueryBundle` 字段 `custom_embedding_strs`（`schema.py:1467`），属性 `embedding_strs` 回退 `[query_str]`；mini 字段名直接为 `embedding_strs` |
| 变换查询引擎 | TransformQueryEngine | 真实在 `query_engine/transform_query_engine.py:11`；先 `query_transform.run` 再交底层引擎查询；mini 在 `query.py:56` |
| 子问题查询引擎 | SubQuestionQueryEngine | 真实在 `query_engine/sub_question_query_engine.py:37`；构造收 `question_gen`、`response_synthesizer`、`query_engine_tools`；mini 收 `dict` 工具表 + `llm` |
| 子问题 | SubQuestion | 真实由 `BaseQuestionGenerator.generate(metadatas, bundle)` 产出，含 `sub_q` 与目标工具；mini 解析为 `(子问题, 工具名)` 二元组 |
| 问题生成器 | LLMQuestionGenerator | 真实在 `question_gen/llm_generators.py`；把工具元数据与问题交给 LLM，产出结构化子问题列表；mini 无独立生成器，规划 prompt 写在 `SubQuestionQueryEngine.query` 内 |

### 三、真实源码逐段讲解

真实侧变换基类在 `indices/query/query_transform/base.py`，变换引擎在 `query_engine/transform_query_engine.py`，子问题引擎在 `query_engine/sub_question_query_engine.py`；mini 对应 `mini_llamaindex/query.py`。先看真实基类的 `run` 入口。

**`llama-index-core/llama_index/core/indices/query/query_transform/base.py · 第 50–65 行`（真实源码）**

```python
    def run(
        self,
        query_bundle_or_str: QueryType,
        metadata: Optional[Dict] = None,
    ) -> QueryBundle:
        """Run query transform."""
        metadata = metadata or {}
        if isinstance(query_bundle_or_str, str):
            query_bundle = QueryBundle(
                query_str=query_bundle_or_str,
                custom_embedding_strs=[query_bundle_or_str],
            )
        else:
            query_bundle = query_bundle_or_str

        return self._run(query_bundle, metadata=metadata)
```

`BaseQueryTransform.run`（`base.py:50`）接受字符串或 `QueryBundle`：字符串先包成 `QueryBundle(query_str=..., custom_embedding_strs=[query_str])`（L57-L61），再调子类 `_run(query_bundle, metadata=metadata)`（L65）。`__call__` 只是 `run` 的别名（L67-L73）。子类实现 `_run`，不直接实现 `run`——这与检索器 `retrieve` / `_retrieve` 的分层同构。mini 版简化：对外方法名是 `transform`（`query.py:30`），没有 `run` / `__call__` 别名。

HyDE 的构造与 `_run` 如下。

**`llama-index-core/llama_index/core/indices/query/query_transform/base.py · 第 107–150 行`（真实源码）**

```python
    def __init__(
        self,
        llm: Optional[LLM] = None,
        hyde_prompt: Optional[BasePromptTemplate] = None,
        include_original: bool = True,
    ) -> None:
        """
        Initialize HyDEQueryTransform.

        Args:
            llm_predictor (Optional[LLM]): LLM for generating
                hypothetical documents
            hyde_prompt (Optional[BasePromptTemplate]): Custom prompt for HyDE
            include_original (bool): Whether to include original query
                string as one of the embedding strings

        """
        super().__init__()

        self._llm = llm or Settings.llm
        self._hyde_prompt = hyde_prompt or DEFAULT_HYDE_PROMPT
        self._include_original = include_original

    def _get_prompts(self) -> PromptDictType:
        """Get prompts."""
        return {"hyde_prompt": self._hyde_prompt}

    def _update_prompts(self, prompts: PromptDictType) -> None:
        """Update prompts."""
        if "hyde_prompt" in prompts:
            self._hyde_prompt = prompts["hyde_prompt"]

    def _run(self, query_bundle: QueryBundle, metadata: Dict) -> QueryBundle:
        """Run query transform."""
        # TODO: support generating multiple hypothetical docs
        query_str = query_bundle.query_str
        hypothetical_doc = self._llm.predict(self._hyde_prompt, context_str=query_str)
        embedding_strs = [hypothetical_doc]
        if self._include_original:
            embedding_strs.extend(query_bundle.embedding_strs)
        return QueryBundle(
            query_str=query_str,
            custom_embedding_strs=embedding_strs,
        )
```

`HyDEQueryTransform.__init__`（`base.py:107`）：`llm` 缺省回退 `Settings.llm`，`hyde_prompt` 缺省 `DEFAULT_HYDE_PROMPT`，`include_original=True` 为默认（L111、L126-L128）。`_run`（L139）用 `self._llm.predict(self._hyde_prompt, context_str=query_str)` 生成假设段落（L143），`embedding_strs = [hypothetical_doc]`（L144）；`include_original` 为真时 `embedding_strs.extend(query_bundle.embedding_strs)`（L145-L146），最后返回新 `QueryBundle(query_str=query_str, custom_embedding_strs=embedding_strs)`（L147-L150）。语义上 HyDE 拿「假想答案」去和文档向量对齐，缓解短查询与文档措辞不一致；原始问题是否保留由 `include_original` 控制。注意真实属性读取走 `query_bundle.embedding_strs`（L146），落库字段是 `custom_embedding_strs`（L149）。

变换引擎只是一层包装。

**`llama-index-core/llama_index/core/query_engine/transform_query_engine.py · 第 27–50 行`（真实源码）**

```python
    def __init__(
        self,
        query_engine: BaseQueryEngine,
        query_transform: BaseQueryTransform,
        transform_metadata: Optional[dict] = None,
        callback_manager: Optional[CallbackManager] = None,
    ) -> None:
        self._query_engine = query_engine
        self._query_transform = query_transform
        self._transform_metadata = transform_metadata
        super().__init__(callback_manager)

    def _get_prompt_modules(self) -> PromptMixinType:
        """Get prompt sub-modules."""
        return {
            "query_transform": self._query_transform,
            "query_engine": self._query_engine,
        }

    def retrieve(self, query_bundle: QueryBundle) -> List[NodeWithScore]:
        query_bundle = self._query_transform.run(
            query_bundle, metadata=self._transform_metadata
        )
        return self._query_engine.retrieve(query_bundle)
```

`TransformQueryEngine.__init__`（`transform_query_engine.py:27`）保存底层引擎与变换器，另存 `transform_metadata`（L36）。`retrieve`（L46）先 `self._query_transform.run(query_bundle, metadata=self._transform_metadata)`（L47-L48），再交 `self._query_engine.retrieve`（L50）；`_query`（L82-L87）同样先变换再 `query`。也就是说变换发生在检索与合成之前，底层引擎对「原始问题被换成了什么」无感知。

子问题引擎的构造与依赖注入如下。

**`llama-index-core/llama_index/core/query_engine/sub_question_query_engine.py · 第 60–77 行`（真实源码）**

```python
    def __init__(
        self,
        question_gen: BaseQuestionGenerator,
        response_synthesizer: BaseSynthesizer,
        query_engine_tools: Sequence[QueryEngineTool],
        callback_manager: Optional[CallbackManager] = None,
        verbose: bool = True,
        use_async: bool = False,
    ) -> None:
        self._question_gen = question_gen
        self._response_synthesizer = response_synthesizer
        self._metadatas = [x.metadata for x in query_engine_tools]
        self._query_engines = {
            tool.metadata.name: tool.query_engine for tool in query_engine_tools
        }
        self._verbose = verbose
        self._use_async = use_async
        super().__init__(callback_manager)
```

`SubQuestionQueryEngine.__init__`（`sub_question_query_engine.py:60`）收三个强类型依赖：`question_gen`（问题生成器）、`response_synthesizer`（汇总合成器）、`query_engine_tools`（L61-L64）。`self._query_engines` 是按工具名建的字典 `{tool.metadata.name: tool.query_engine}`（L72-L74）。`_query`（L134）先 `self._question_gen.generate(self._metadatas, query_bundle)` 拆子问题（L138），逐个调子引擎，再把节点交给 `self._response_synthesizer.synthesize(...)`（L165-L169）汇总。

mini 的对照实现如下。

**`mini_llamaindex/query.py · 第 34–53 行`（mini 内核）**

```python
class HyDEQueryTransform(BaseQueryTransform):
    """Hypothetical Document Embeddings：先让 LLM 生成一段假设答案，用它参与检索。

    对应真实：llama_index/core/indices/query/query_transform/hyde.py。
    """

    def __init__(self, llm: LLM, include_original: bool = True) -> None:
        self._llm = llm
        self.include_original = include_original
        self.last_hypothetical_document: str = ""

    def transform(self, query_bundle: QueryBundle, **extra: Any) -> QueryBundle:
        query_str = query_bundle.query_str
        hypo = self._llm.complete(HYDE_TEMPLATE.format(query_str=query_str)).text.strip()
        self.last_hypothetical_document = hypo
        if self.include_original:
            embedding_strs = [hypo, query_str]
        else:
            embedding_strs = [hypo]
        return QueryBundle(query_str=query_str, embedding_strs=embedding_strs)
```

mini `HyDEQueryTransform`（`query.py:34`）：`transform`（L45）用 `HYDE_TEMPLATE.format` 调 `self._llm.complete`（L47），`include_original` 为真时 `embedding_strs = [hypo, query_str]`，否则 `[hypo]`（L49-L52），返回 `QueryBundle(query_str=query_str, embedding_strs=embedding_strs)`（L53）。字段名差异：mini 用 `embedding_strs`，真实是 `custom_embedding_strs`；方法名差异：mini `.transform()`，真实 `.run()`。

**`mini_llamaindex/query.py · 第 101–132 行`（mini 内核）**

```python
class SubQuestionQueryEngine:
    """复杂问题拆解为若干子问题，分别交子查询引擎，再汇总成最终答案。

    对应真实：llama_index/core/query_engine/sub_question_query_engine.py。
    """

    def __init__(self, query_engine_tools: dict[str, Any], llm: LLM) -> None:
        self._tools = dict(query_engine_tools)
        self._llm = llm

    def _parse_sub_questions(self, query_str: str, response_text: str) -> list[tuple[str, str]]:
        if not self._tools:
            return []
        first_name = next(iter(self._tools.keys()))
        pairs: list[tuple[str, str]] = []
        for line in response_text.split("\n"):
            line = line.strip()
            if not line or "|" not in line:
                continue
            sub_q, tool_name = line.split("|", 1)
            sub_q = sub_q.strip()
            # 去掉行首序号，如 "1. 子问题"
            sub_q = sub_q.lstrip("0123456789.、 ").strip()
            tool_name = tool_name.strip()
            if not sub_q:
                continue
            if tool_name not in self._tools:
                tool_name = first_name
            pairs.append((sub_q, tool_name))
        if not pairs:
            pairs.append((query_str, first_name))
        return pairs
```

mini `SubQuestionQueryEngine`（`query.py:101`）构造收 `query_engine_tools: dict` 与 `llm`（L107）。`_parse_sub_questions`（L111）按 `|` 拆「子问题 | 工具名」文本行（L120），去掉行首序号（L123）；工具名不在表里回退第一个工具（L127-L128）；一行都解析不出时回退 `(原问题, 第一个工具)`（L130-L131）。这是 mini 版简化：真实经 `LLMQuestionGenerator` 产出结构化子问题，mini 走文本行解析。

**`mini_llamaindex/query.py · 第 134–171 行`（mini 内核）**

```python
    def query(self, query_str: str) -> Response:
        tool_lines = [f"- {name}: {_tool_description(tool)}" for name, tool in self._tools.items()]
        prompt = (
            "Tools:\n" + "\n".join(tool_lines)
            + f"\nQuestion: {query_str}\n"
            + "Generate sub questions in the format: <sub question> | <tool name>, one per line:"
        )
        plan_text = self._llm.complete(prompt).text
        sub_pairs = self._parse_sub_questions(query_str, plan_text)

        sub_records: list[dict[str, str]] = []
        source_nodes: list[NodeWithScore] = []
        seen_ids: set[str] = set()

        for sub_q, tool_name in sub_pairs:
            tool = self._tools[tool_name]
            sub_response = _invoke_tool(tool, sub_q)
            sub_records.append(
                {"question": sub_q, "tool": tool_name, "answer": sub_response.response}
            )
            for nws in sub_response.source_nodes:
                if nws.node.node_id not in seen_ids:
                    seen_ids.add(nws.node.node_id)
                    source_nodes.append(nws)

        summary_lines = [f"Q: {r['question']}\nA: {r['answer']}" for r in sub_records]
        summary_prompt = (
            "Given the following sub questions and answers, summarize the final answer.\n"
            + "\n\n".join(summary_lines)
            + f"\nOriginal question: {query_str}\nFinal answer: "
        )
        final_text = self._llm.complete(summary_prompt).text

        return Response(
            response=final_text,
            source_nodes=source_nodes,
            metadata={"sub_questions": sub_records},
        )
```

mini `query`（`query.py:134`）先拼规划 prompt（L135-L140），`plan_text = self._llm.complete(prompt).text`（L141），解析成 `sub_pairs`（L142）；逐个子问题 `_invoke_tool` 调工具（L149-L150），来源节点按 node_id 去重累加（L154-L157）；最后再拼汇总 prompt，`self._llm.complete(summary_prompt)` 出最终答案（L159-L165），`metadata["sub_questions"]` 记录每个子问题、工具与答案（L170）。

查询变换这一层的核心定位要先讲透：**它不改检索算法，只改喂给检索器的那一束查询文本**，所以变换前后的召回差异，全部来自查询向量与候选向量在嵌入空间里的对齐变化，而不是检索器本身变强。围绕这一定位，几个机制点值得展开。

1）**HyDE 的假设机制**：模型把问题写成一篇「看起来像答案文档」的假设段落，再对这段假设段落编码去检索。真实场景里问题短句与答案长文在嵌入空间分布不一致，是召回偏低的常见原因；假设段落把问题补成了文档口吻，向量更贴近真实文档。`include_original` 控制是否把原始问题一并并入 `embedding_strs`：开启时多串（假设段落 + 原问题）由检索器侧聚合平均，关闭时只编码假设段落；快照第 3 行 on 模式 2 串、第 6 行 off 模式 1 串，正是这个开关的直接观测。

2）**多串聚合的落点**：`HyDEQueryTransform` 只负责生成 `QueryBundle.embedding_strs`，真正把多串编码、平均、归一化的动作发生在下游 `VectorIndexRetriever._retrieve`（第 12 章）；变换类本身不碰 embedding 模型，也不碰向量库，这让它可以被 `TransformQueryEngine` 包在任意引擎外面复用。

3）**`TransformQueryEngine` 的包裹语义**：它在引擎前插一道变换，对外五个入口各自独立调一次变换器——`retrieve`（`transform_query_engine.py:46`）在 L47-L48 先 `self._query_transform.run(...)` 再交 `self._query_engine.retrieve`；`synthesize`（L52）在 L58-L59 各自 `run` 一次；`_query`（L82）在 L84-L85 各自 `run`；异步 `asynthesize`（L67）与 `_aquery`（L89）同理。构造函数（L27-L37）只存 `_query_engine`、`_query_transform`、`_transform_metadata` 三个字段，全文没有跨入口的变换结果缓存：同一次查询里先 `retrieve` 再 `synthesize`，变换器会被调两次，HyDE 的假设段落 LLM 也会跟着跑两次，所谓「三入口共用一份、避免重复调 LLM」在真实侧不成立。L42 是 `_get_prompt_modules` 返回字典里的 `"query_transform"` 键，不是缓存属性。调用次数上，裸查询只在合成时调一次 LLM，套上 HyDE 后变换阶段再加一次生成假设段落的调用，快照真实第 5–7 行（mini 第 21–23 行）「包装后 2 次、比裸查询多 1 次」就是这笔额外成本的口径。

4）**`SubQuestionQueryEngine` 的全流程与成本拆解**：规划阶段 LLM 把复合问题拆成「子问题 → 指定工具」的映射；执行阶段逐子问题走对应工具的检索与合成；汇总阶段再把各子问题答案合成一条总答案。成本由三部分构成：规划 1 次 LLM、每个子问题各自的检索合成、汇总 1 次 LLM。真实案例用脚本化 LLM，规划只发 1 次，汇总走聚合；mini 规划与汇总共用同一个脚本化 LLM，所以快照记 2 次。子问题路由的可靠性同样依赖工具描述，和第 13 章选择器是同一套机理。

5）**真实与 mini 的接口差异**：真实 `BaseQueryTransform.run()` 返回新 `QueryBundle`，属性名 `custom_embedding_strs`，可覆盖 `query_str`；mini 用 `.transform()` 与 `embedding_strs` 字段，只追加编码串不改问题文本。这组差异在写新变换类时必须按所侧契约对齐，不能跨侧混用方法名。

变换家族里还有两个相邻类型值得对照：`IdentityQueryTransform`（`indices/query/query_transform/base.py:76`）是不改 bundle 的直通实现，`DecomposeQueryTransform`（L153）是单步把复杂问题拆成子问题；本章的 `HyDEQueryTransform` 与 `SubQuestionQueryEngine` 分别代表「改写查询文本」与「拆分问题并逐路执行」两条路线。`SubQuestionAnswerPair`（`sub_question_query_engine.py:27`）封装一个子问题与其对应子引擎答案，汇总阶段遍历这组配对。真实问题生成器走独立的 `LLMQuestionGenerator`，把工具元数据与原问题交给 LLM，产出结构化子问题列表；mini 把规划 prompt 内联在 `SubQuestionQueryEngine.query` 里，靠文本行解析还原同样的映射。选型上要区分：问题本身是单一意图、只是表达与文档口吻不一致时，用 HyDE 这类改写即可；问题本身包含多个并列维度（材料、线束、包装），才值得上子问题拆分，因为它要为每个子问题付一轮检索合成，成本随子问题数线性增长。

再把契约细节与失败路径补齐。1）**`QueryBundle` 的字段与属性两写**：真实落库字段是 `custom_embedding_strs`（`schema.py:1467`，可空），对外读的属性是 `embedding_strs`（L1471-L1478）；属性在字段为空时回退 `[query_str]`，若原问题串为空则回退空列表。变换类写新 bundle 时填的是 `custom_embedding_strs`，下游检索器读 `embedding_strs`，不要把字段名和属性名混用。2）**变换结果不跨入口缓存**：真实 `TransformQueryEngine` 没有保存本轮变换结果的属性，`retrieve`、`synthesize`、`_query`（及两个异步入口）每次入口调用都各自再跑一次 `self._query_transform.run(...)`；变换结果只在当前入口内部使用，不会在入口间复用。它能插在底层引擎前面，靠的是构造期持有引擎与变换器两个引用，而不是缓存变换产物；若同一轮里多入口复用，变换器的 LLM 成本会按入口次数重复发生。mini `query.py:66-L68` 的 `query` 同样是每次调用 `transform` 一次，无缓存。3）**子问题与工具的绑定是强约束，失败形态要分清**：真实 `LLMQuestionGenerator.generate`（`llm_generators.py:67-L69`、L81）把 LLM 预测经输出解析器解析成 `List[SubQuestion]`，每个子问题含 `sub_question` 与 `tool_name` 两个字段（`question_gen/types.py:11-L13`）；`_query_subq`（`sub_question_query_engine.py:252-L254`）在 L261 直接 `self._query_engines[sub_q.tool_name]` 取目标引擎，工具名拼错或未注册会在这里抛 `KeyError`。该步被同步版外层 `try/except Exception` 包住（L255；异步版 L245-L250），异常记 `logger.warning` 后返回 `None`；`_query`（L159-L160）用 `filter(None, qa_pairs_all)` 把失败子问题剔除，`_construct_node`（L162）只基于存活配对建节点，最终 `response_synthesizer.synthesize`（L165-L169）只汇总存活子问题的来源节点。也就是说真实侧绑定失败不会静默回退到某个默认工具，而是该子问题被跳过、汇总少一路来源，缺一路答案本身不抛到顶层。mini 解析文本行时工具名不在字典里回退第一个工具（`query.py:127-L128`），一行都解析不出时回退「原问题 + 第一个工具」（L130-L131），这是 mini 为了不中断流程做的兜底，真实侧没有同样的静默回退。4）**执行阶段的去重**：逐子问题召回的节点按 node_id 去重累加（mini `query.py:154-L157`），避免同一文档在多个子问题下重复进入汇总；汇总合成器只看去重后的来源节点。5）**常见失败现场**：规划 LLM 回不出合法子问题、子问题绑定的工具名与注册名不一致、嵌入模型在变换后才被调用，分别对应规划解析、工具路由、模型依赖三处；排查时先看规划产物文本，再看选中工具是否存在，最后看检索召回。6）**方法名与字段名的跨侧分歧**：真实 `run()` / `custom_embedding_strs`，mini `transform()` / `embedding_strs`；写新变换类时按所侧基类签名实现，跨侧移植要改方法名与字段名，不能直接套用。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_14
```

快照 `outputs\expected\demo_14_query_transform.txt` 关键行：

1）HyDE 串数（真实第 3–4 行、mini 第 19–20 行）：`include_original=True 串数: 2`，`include_original=False 串数: 1`。
2）调用次数（真实第 5–7 行、mini 第 21–23 行）：裸查询 LLM 调用 1 次，HyDE 包装后 2 次，`变换引擎比裸查询多 1 次: True`——多出的 1 次就是 HyDE 生成假设文档的调用。
3）真实子问题（第 10–15 行）：`Generated 2 sub questions.`，两条子问题分别是「铝合金材料选型」「线束铜价影响」，命中出处 `['d_alum', 'd_harness', 'd_quote']`；`SubQ 计划阶段 LLM 调用次数: 1`。
4）mini 子问题（第 26–28 行）：出处同样 `['d_alum', 'd_harness', 'd_quote']`，子问题 `['铝合金材料选型', '线束铜价影响']`，`SubQ LLM 调用次数: 2`——规划 1 次加汇总 1 次，因为 mini 规划与汇总共用一个 `m_sub_llm`；真实侧 `r_sub_llm` 只承担 question_gen，汇总走 `Settings.llm`，所以计划阶段录到 1 次。
5）第 31–33 行一致性断言通过；第 34 行记录已知差异：真实 HyDE 无 `.transform`、经 `.run(bundle)` 调用、属性 `custom_embedding_strs`；mini `.transform()`、`embedding_strs`；真实 SubQ 经 `LLMQuestionGenerator` + 合成器、JSON 列表；mini 字典工具 + `问题|工具名` 文本行、按 node_id 去重。

### 五、自测题与答案

1）机制题：`include_original=False` 时 HyDE 产出几条嵌入串？查询字符串本身还在不在？

答：真实 `base.py:144-L149`：`embedding_strs = [hypothetical_doc]`，`include_original` 为假时不 extend，共 1 条；`QueryBundle.query_str` 仍是原始问题（L148），只是原始问题不参与嵌入聚合。快照对应 `include_original=False 串数: 1`。mini 对应 `query.py:51-L53`。

2）机制题：`TransformQueryEngine` 变换发生在检索之前还是合成之前？底层引擎知道查询被换过吗？

答：都在之前。真实 `retrieve`（`transform_query_engine.py:46-L50`）与 `_query`（L82-L87）先 `query_transform.run` 再交底层引擎；底层引擎只看到变换后的 `QueryBundle`，不知道原始问题是什么。mini 对应 `query.py:66-L68`。

3）失败现场排障：你把 `SubQuestionQueryEngine` 构造函数写成 `SubQuestionQueryEngine(query_engine_tools=[qta], llm=my_llm)`，真实侧直接报参数错误。对照真实构造签名找出错在哪。

答：真实构造收 `question_gen`、`response_synthesizer`、`query_engine_tools` 三个位置参数（`sub_question_query_engine.py:61-L64`），不能只传工具列表与 llm；应先 `LLMQuestionGenerator.from_defaults(llm=...)` 与 `get_response_synthesizer(...)` 再传入（案例 `demo_14_query_transform.py:83-L85`）。mini 才收 `(query_engine_tools: dict, llm)`（`query.py:107`），两条轨道签名不要混用。

4）面试追问：子问题拆分为什么要「先规划、逐子问题查、再汇总」，而不是把所有子问题拼进一次检索？

答：规划阶段把跨域问题切成可独立回答的子问题并指定目标工具（真实 `question_gen.generate`，`sub_question_query_engine.py:138`）；逐子问题查避免不同主题的文档互相稀释召回；汇总阶段由合成器把各子答案拼成最终 Response（L165-L169）。代价是每多一个子问题就多一轮子引擎查询，加上规划与汇总两次 LLM 调用，快照 mini 侧录到 2 次调用即规划 + 汇总。

## 第 15 章 NodePostprocessor 家族

### 一、本章目标与前置

本章目标：

1）讲清 `BaseNodePostprocessor` 契约：对外 `postprocess_nodes(nodes, query_bundle/query_str)`，子类实现 `_postprocess_nodes`；后处理链顺次执行，前一个的输出是后一个的输入。
2）逐个过四类后处理器：`SimilarityPostprocessor`（相似度阈值）、`KeywordNodePostprocessor`（必含/排除关键词，真实依赖 spacy）、`MetadataReplacementPostProcessor`（窗口字段替换正文）、`LLMRerank`（LLM 重排）。
3）对照真实与 mini 的解析口径：真实关键词匹配走 spacy `PhraseMatcher`，未装 spacy 抛 `ImportError`；mini 子串匹配。真实重排解析 `answer_num: n, answer_relevance: f` 行格式；mini 正则取裸序号。
4）讲清后处理链的顺序语义与阈值打架的后果：cutoff 过高、关键词排除过宽会把候选清空。

前置：第 12 章检索器召回的 `NodeWithScore` 列表、第 16 章句子窗口（`window` metadata 的来源）。对应案例 `demo_15_postprocessor.py`，快照 `outputs\expected\demo_15_postprocessor.txt`。本章属组成 8（后处理与重排）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 后处理器基类 | BaseNodePostprocessor | 真实在 `postprocessor/types.py:12`；对外 `postprocess_nodes`，子类实现 `_postprocess_nodes`；mini 在 `postprocessors.py:23`，方法名直接 `postprocess_nodes` |
| 相似度后处理器 | SimilarityPostprocessor | 真实在 `postprocessor/node.py:70`；`similarity_cutoff` 默认 0.0，保留 `score >= cutoff` 的节点；`score` 为 None 视为不保留 |
| 关键词后处理器 | KeywordNodePostprocessor | 真实在 `node.py:26`；`required_keywords` / `exclude_keywords`，匹配走 spacy `PhraseMatcher`；mini 子串匹配（小写化） |
| 元数据替换后处理器 | MetadataReplacementPostProcessor | 真实在 `postprocessor/metadata_replacement.py:8`；类名大写 P；用 `target_metadata_key` 对应字段替换正文；mini 新建 `TextNode`，真实原地 `set_content` |
| LLM 重排 | LLMRerank | 真实在 `postprocessor/llm_rerank.py:23`；`top_n` 默认 10，`choice_batch_size` 默认 10；解析 `answer_num: n, answer_relevance: f`；mini 正则取裸序号 |
| 后处理链 | `_apply_node_postprocessors` | 真实在查询引擎 `retriever_query_engine.py:142-L149` 顺次调用；mini `apply_postprocessors`（`postprocessors.py:161`），空链原样返回 |

### 三、真实源码逐段讲解

真实侧契约在 `postprocessor/types.py`，阈值与关键词在 `postprocessor/node.py`，替换在 `postprocessor/metadata_replacement.py`，重排在 `postprocessor/llm_rerank.py`；mini 对应 `mini_llamaindex/postprocessors.py`。先看基类契约。

**`llama-index-core/llama_index/core/postprocessor/types.py · 第 35–48 行`（真实源码）**

```python
    def postprocess_nodes(
        self,
        nodes: List[NodeWithScore],
        query_bundle: Optional[QueryBundle] = None,
        query_str: Optional[str] = None,
    ) -> List[NodeWithScore]:
        """Postprocess nodes."""
        if query_str is not None and query_bundle is not None:
            raise ValueError("Cannot specify both query_str and query_bundle")
        elif query_str is not None:
            query_bundle = QueryBundle(query_str)
        else:
            pass
        return self._postprocess_nodes(nodes, query_bundle)
```

`BaseNodePostprocessor.postprocess_nodes`（`types.py:35`）做参数归一：`query_str` 与 `query_bundle` 同时给抛 `ValueError`（L42-L43）；只给 `query_str` 就包成 `QueryBundle`（L44-L45）；最后调子类 `self._postprocess_nodes(nodes, query_bundle)`（L48）。抽象方法是 `_postprocess_nodes`（L50-L55），另有异步 `apostprocess_nodes` 走 `asyncio.to_thread`（L73-L79）。mini 版简化：对外直接是 `postprocess_nodes`（`postprocessors.py:29`），无 `_postprocess_nodes` 分层、无异步轨道。

相似度阈值处理器如下。

**`llama-index-core/llama_index/core/postprocessor/node.py · 第 70–100 行`（真实源码）**

```python
class SimilarityPostprocessor(BaseNodePostprocessor):
    """Similarity-based Node processor."""

    similarity_cutoff: float = Field(default=0.0)

    @classmethod
    def class_name(cls) -> str:
        return "SimilarityPostprocessor"

    def _postprocess_nodes(
        self,
        nodes: List[NodeWithScore],
        query_bundle: Optional[QueryBundle] = None,
    ) -> List[NodeWithScore]:
        """Postprocess nodes."""
        sim_cutoff_exists = self.similarity_cutoff is not None

        new_nodes = []
        for node in nodes:
            should_use_node = True
            if sim_cutoff_exists:
                similarity = node.score
                if similarity is None:
                    should_use_node = False
                elif cast(float, similarity) < cast(float, self.similarity_cutoff):
                    should_use_node = False

            if should_use_node:
                new_nodes.append(node)

        return new_nodes
```

`SimilarityPostprocessor`（`node.py:70`）字段 `similarity_cutoff: float = Field(default=0.0)`（L73）。`_postprocess_nodes`（L79）：`similarity is None` 直接不保留（L92-L93），`similarity < cutoff` 不保留（L94-L95），其余留下。注意阈值只比分数、不看正文；`score` 为 None 的摘要类节点在这个处理器下会被滤掉。

元数据替换处理器如下。

**`llama-index-core/llama_index/core/postprocessor/metadata_replacement.py · 第 8–31 行`（真实源码）**

```python
class MetadataReplacementPostProcessor(BaseNodePostprocessor):
    target_metadata_key: str = Field(
        description="Target metadata key to replace node content with."
    )

    def __init__(self, target_metadata_key: str) -> None:
        super().__init__(target_metadata_key=target_metadata_key)

    @classmethod
    def class_name(cls) -> str:
        return "MetadataReplacementPostProcessor"

    def _postprocess_nodes(
        self,
        nodes: List[NodeWithScore],
        query_bundle: Optional[QueryBundle] = None,
    ) -> List[NodeWithScore]:
        for n in nodes:
            replacement = n.node.metadata.get(self.target_metadata_key)
            if replacement is None:
                replacement = n.node.get_content(metadata_mode=MetadataMode.NONE)
            n.node.set_content(replacement)

        return nodes
```

`MetadataReplacementPostProcessor`（`metadata_replacement.py:8`）构造只收 `target_metadata_key`（L13）。`_postprocess_nodes`（L20）遍历候选：`replacement = n.node.metadata.get(target_metadata_key)`（L26），键缺失时回退 `get_content(metadata_mode=NONE)`（L27-L28），然后 `n.node.set_content(replacement)`（L29）原地改正文。类名注意大写 P：真实类名是 `MetadataReplacementPostProcessor`，文档/旧教程常写成小写 `Postprocessor`，属口径对照项。mini 版简化：不原地改，而是新建一个 `TextNode`（`postprocessors.py:96-L101`），node_id 不变、保留 score。

LLM 重排的结果解析如下。

**`llama-index-core/llama_index/core/postprocessor/llm_rerank.py · 第 112–129 行`（真实源码）**

```python
    def _postprocess_nodes(
        self,
        nodes: List[NodeWithScore],
        query_bundle: Optional[QueryBundle] = None,
    ) -> List[NodeWithScore]:
        if query_bundle is None:
            raise ValueError("Query bundle must be provided.")
        if len(nodes) == 0:
            return []

        initial_results: List[NodeWithScore] = []
        for nodes_batch in self._get_node_batches(nodes):
            # call each batch independently
            raw_response = self.llm.predict(
                self.choice_select_prompt,
                **self._get_predict_kwargs(nodes_batch, query_bundle.query_str),
            )
            initial_results.extend(self._parse_raw_response(raw_response, nodes_batch))
```

`LLMRerank._postprocess_nodes`（`llm_rerank.py:112`）先要求 `query_bundle` 非空（L117-L118），候选为空返回 `[]`（L119-L120）；按 `choice_batch_size` 分批（L123），每批 `self.llm.predict(...)`（L125-L128），再 `_parse_raw_response` 解析。`_parse_raw_response`（L98-L110）用默认 `default_parse_choice_select_answer_fn` 解析 `answer_num: n, answer_relevance: f` 行格式（`indices/utils.py:120-L167`），返回序号与相关度，`NodeWithScore.score = relevance`（L107-L109）。关键词处理器的 spacy 依赖在 `node.py:43-L48`：`import spacy` 失败直接 `raise ImportError("Spacy is not installed, please install it with `pip install spacy`.")`，本机未装 spacy，案例走降级跳过。

mini 的对照实现如下。

**`mini_llamaindex/postprocessors.py · 第 23–48 行`（mini 内核）**

```python
class BaseNodePostprocessor:
    """后处理器基类：对检索结果列表做过滤 / 替换 / 重排。

    对应真实：llama_index/core/postprocessor/types.py 的 BaseNodePostprocessor。
    """

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        raise NotImplementedError


class SimilarityPostprocessor(BaseNodePostprocessor):
    """按相似度阈值过滤：保留 score >= similarity_cutoff 的节点。"""

    def __init__(self, similarity_cutoff: float = 0.0) -> None:
        self.similarity_cutoff = similarity_cutoff

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        return [nws for nws in nodes if (nws.score or 0.0) >= self.similarity_cutoff]
```

mini `BaseNodePostprocessor`（`postprocessors.py:23`）只声明 `postprocess_nodes` 抛 `NotImplementedError`（L29-L34）。`SimilarityPostprocessor`（L37）`similarity_cutoff` 默认 0.0（L40-L41），保留 `(nws.score or 0.0) >= cutoff`（L48）；与真实的差别是 None 记 0.0 而不是直接丢弃。

**`mini_llamaindex/postprocessors.py · 第 51–105 行`（mini 内核）**

```python
class KeywordNodePostprocessor(BaseNodePostprocessor):
    """关键词包含 / 排除过滤：判断依据是 node.get_content()（含 metadata），子串匹配（小写化）。"""

    def __init__(
        self,
        required_keywords: Optional[list[str]] = None,
        exclude_keywords: Optional[list[str]] = None,
    ) -> None:
        self.required_keywords = required_keywords or []
        self.exclude_keywords = exclude_keywords or []

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        kept: list[NodeWithScore] = []
        for nws in nodes:
            content = nws.node.get_content().lower()
            if any(kw.lower() not in content for kw in self.required_keywords):
                continue
            if any(kw.lower() in content for kw in self.exclude_keywords):
                continue
            kept.append(nws)
        return kept


class MetadataReplacementPostProcessor(BaseNodePostprocessor):
    """用节点 metadata 里的某个字段替换正文（句子窗口检索的典型用法）。

    对应真实：llama_index/core/postprocessor/metadata_replacement.py。
    """

    def __init__(self, target_metadata_key: str = "window") -> None:
        self.target_metadata_key = target_metadata_key

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        out: list[NodeWithScore] = []
        for nws in nodes:
            metadata = dict(nws.node.metadata)
            if self.target_metadata_key in metadata:
                new_node = TextNode(
                    node_id=nws.node.node_id,
                    text=str(metadata[self.target_metadata_key]),
                    metadata=metadata,
                    relationships=dict(nws.node.relationships),
                )
                out.append(NodeWithScore(node=new_node, score=nws.score))
            else:
                out.append(nws)
        return out
```

mini `KeywordNodePostprocessor`（L51）：判断依据 `nws.node.get_content().lower()`（L69），`required_keywords` 任一不在则跳过（L70-L71），即要求全部 required 关键词都出现才保留（AND）；`exclude_keywords` 任一命中则跳过（L72-L73）。mini 版简化：真实用 spacy `PhraseMatcher` 做短语匹配、required 为任一命中即留（OR），mini 是小写化子串包含、required 为全部出现才留（AND），required 口径两侧不同；exclude 两侧都是任一命中即剔。`MetadataReplacementPostProcessor`（L78）：键在 metadata 里就新建 `TextNode`（L96-L101），否则保留原候选；正文换成窗口字段，node_id 与 score 保留。

**`mini_llamaindex/postprocessors.py · 第 108–158 行`（mini 内核）**

```python
class LLMRerank(BaseNodePostprocessor):
    """LLM 重排序：让模型从候选里挑序号，按模型顺序返回前 top_n。

    对应真实：llama_index/core/postprocessor/llm_rerank.py。
    mini 版简化：真实版带候选压缩 / 结构化输出，mini 版正则解析序号；
    重排后保留原 score，原为 None 则记 0.0。
    """

    def __init__(
        self,
        llm: LLM,
        top_n: int = 2,
        prompt_template: Optional[Any] = None,
    ) -> None:
        self._llm = llm
        self.top_n = top_n
        self._prompt_template = prompt_template
        self.last_prompt: str = ""

    def _build_prompt(self, nodes: list[NodeWithScore]) -> str:
        lines: list[str] = []
        for i, nws in enumerate(nodes, start=1):
            content = nws.node.get_content()[:80]
            lines.append(f"{i}. text: {content}")
        return "\n".join(lines)

    def postprocess_nodes(
        self,
        nodes: list[NodeWithScore],
        query_str: Optional[str] = None,
    ) -> list[NodeWithScore]:
        if not nodes:
            return []
        prompt = self._build_prompt(nodes)
        self.last_prompt = prompt
        response = self._llm.complete(prompt).text
        numbers = re.findall(r"\d+", response)
        picked: list[int] = []
        for raw in numbers:
            idx = int(raw)
            if 1 <= idx <= len(nodes) and (idx - 1) not in picked:
                picked.append(idx - 1)
        if not picked:
            picked = list(range(min(self.top_n, len(nodes))))
        picked = picked[: self.top_n]
        out: list[NodeWithScore] = []
        for idx in picked:
            nws = nodes[idx]
            score = nws.score if nws.score is not None else 0.0
            out.append(NodeWithScore(node=nws.node, score=score))
        return out
```

mini `LLMRerank`（L108）构造收 `llm`、`top_n=2`、可选 `prompt_template`（L116-L120）。`_build_prompt` 把每条候选截前 80 字符编号列出（L127-L132）；`postprocess_nodes`（L134）用 `re.findall(r"\d+", response)` 取裸序号（L144），去重、校验 1..N（L146-L149），解析失败回退前 `top_n` 个（L150-L151），重排后保留原 score、原为 None 记 0.0（L156）。真实解析 `answer_num: n, answer_relevance: f` 行格式并回填相关度分数，mini 不解析相关度。

后处理器这一层在链路上的位置要先明确：**它发生在检索器召回之后、答案合成之前**，输入是检索器给出的 `list[NodeWithScore]`，输出是同类型但被过滤、替换或重排后的候选列表。查询引擎 `_apply_node_postprocessors`（`retriever_query_engine.py:142-L149`）按挂载顺序逐个调用，每一步都可能改变候选集合与顺序；mini 对应 `apply_postprocessors`（`postprocessors.py:161`），因此后处理链的顺序语义是「先过滤、再替换、最后重排」最稳：先相似度 cutoff 砍掉低分噪声，再做元数据正文替换，最后 LLM 重排，能把喂给重排模型的候选压到最少、省一笔 LLM 调用；顺序反过来会让重排模型先读进本该被滤掉的噪声，成本与质量都变差。

逐类机制补充如下。1）**`SimilarityPostprocessor` 的 None 口径**：真实 `score is None` 直接丢弃（`node.py:92-L93`），`score < cutoff` 丢弃；mini 把 None 记 0.0 再比较，这是已标注的行为差异，接摘要类等无分数节点时两侧结果可能不同，选型时要先确认候选是否带分数。2）**关键词匹配的依赖与算法**：真实 `KeywordNodePostprocessor` 带 `required_keywords` / `exclude_keywords` / `lang` 三个字段（`node.py:29-L31`），`lang` 默认 `"en"`，`nlp = spacy.blank(self.lang)`（L51）建空语言模型，两个 `PhraseMatcher` 都挂在这个 nlp 的词表上（L52-L55）；`import spacy` 失败在构造期直接 `ImportError`（L43-L48），不是检索期才报错。匹配走 `PhraseMatcher`，能识别短语边界，比纯子串更不容易误命中；但短语匹配依赖该语言模型的分词与词典，中文语料下 `lang="en"` 的适配会影响命中边界，换语言要显式传 `lang`。`required_keywords` 是「任一 required 短语命中即留」的析取语义（OR，L61 `not required_matcher(doc)` 才跳过），`exclude_keywords` 是「任一命中即剔」的析取语义（OR，L63）；两组条件同时存在时先满足 required、再排除 exclude。这是与 mini 的口径分歧：mini 用小写化子串包含，required 是「全部出现才留」的合取语义（AND，`postprocessors.py:70-L71`），exclude 两侧一致；mini 缺短语边界、词形归一化与 lang 语言模型。3）**元数据替换的副作用**：真实 `set_content` 是原地修改节点对象，同一个 `NodeWithScore` 在别的检索结果里复用时正文也会被替换；mini 新建 `TextNode` 避免原地污染，node_id 不变以维持出处追溯。键缺失时回退原始正文，不要让候选正文变成空串。4）**LLM 重排的批次与解析失败路径**：`choice_batch_size` 控制一批喂给重排模型多少条，候选超出时分批；`top_n` 只保留排序后的前 N。解析器要求每条回 `answer_num: n, answer_relevance: f` 行，序号越界或格式错乱时按约定回退，真实侧解析失败会抛 `OutputParserException`，mini 回退前 `top_n` 个原序候选。5）**重排分数回填**：真实用模型给的相关度覆盖原相似度，mini 不解析相关度、只按模型返回的序号重排，保留原 score；所以看重排后的绝对分数时，两侧口径不同，只能比较顺序。

除本章演示的四类，真实后处理家族还有两个常用变体：`PrevNextNodePostprocessor`（`postprocessor/node.py:149`）按节点血缘把候选的前/后邻居补进结果集，依赖摄取阶段写好的 PREVIOUS/NEXT 关系；`LongContextReorder`（L366）把长上下文候选重排成「重要内容夹在两端」的顺序，缓解模型对中段内容注意力衰减。后处理基类 `BaseNodePostprocessor.postprocess_nodes`（`postprocessor/types.py:35`）的入口同时接受 `query_str` 与 `query_bundle`，二者互斥（L42-L43），实现时先归一化成 `QueryBundle`；写自定义处理器要守住同一契约：输入输出都是 `list[NodeWithScore]`，不在处理器里直接触发检索或合成，保持后处理链纯过滤/变换/重排的定位。

把四类处理器的真实与 mini 实现口径并到一张对照表里，方便面试时逐项说清分歧落点。

| 处理器 | 真实侧关键口径 | mini 侧对应口径 | 分歧落点 |
|---|---|---|---|
| 相似度阈值 | `similarity_cutoff` 默认 0.0；`score is None` 直接丢弃，`score < cutoff` 丢弃（`node.py:92-L95`） | None 记 0.0 再参与 `>= cutoff` 比较（`postprocessors.py:48`） | 无分数节点两侧去留不同 |
| 关键词 | spacy `PhraseMatcher` 短语匹配，`lang="en"` 建空语言模型；`import spacy` 失败构造期抛 `ImportError`；required 任一命中即留（OR）、exclude 任一命中即剔（`node.py:29-L31`、L43-L65） | 小写化子串包含；required 全部出现才留（AND）、exclude 任一命中即剔（`postprocessors.py:69-L73`） | required 合取/析取口径、匹配粒度、依赖与报错时机不同 |
| 元数据替换 | 原地 `set_content` 改正文，节点对象不变（`metadata_replacement.py:29`） | 新建 `TextNode`，复制 node_id/血缘、保留 score（`postprocessors.py:96-L101`） | 是否原地污染复用节点 |
| LLM 重排 | `top_n` 默认 10、`choice_batch_size` 默认 10；解析 `answer_num` 与 `answer_relevance`，回填相关度分数（`llm_rerank.py:40-L43`、L107-L109） | 正则取裸序号，保留原 score，None 记 0.0（`postprocessors.py:144-L156`） | 解析格式、分数回填、失败回退不同 |

补几条设计层面的取舍。1）**处理器应当是无状态的**：除 LLM 重排这类持有模型引用的处理器外，过滤与替换处理器不积累跨轮次状态；链上每个处理器只看当前候选列表与查询包，避免上一轮候选影响这一轮。2）**输入输出类型保持不变**：后处理器不改变节点类型、不把 `NodeWithScore` 拆成裸文本，这样链上可以任意串联，合成器拿到的仍是统一结构。3）**LLM 类处理器的额外成本**：重排要把候选分批喂给模型、按批调用，`choice_batch_size` 控制单批条数，`top_n` 只留前列；候选越多、批越大，调用与 token 成本越高，所以工程上先过滤再重排，把进入重排的候选压到最少。4）**prompt 模板随模型类型切换**：真实 `LLMRerank` 在构造期按是否聊天模型选默认提示模板（`llm_rerank.py:45-L48`），解析函数也可注入自定义实现；mini 用固定模板与裸序号正则等价演示。5）**空列表传导**：链上一步把候选滤空，后续处理器拿到的就是空列表，不会反向召回；排查「最终没答案」时沿链倒着看是哪一步清空的。6）**基类分层的真实/mini 对照**：真实 `postprocess_nodes` 入口先做 `query_str` / `query_bundle` 归一，再调子类 `_postprocess_nodes`，另有异步轨道；mini 对外直接是 `postprocess_nodes`，没有 `_postprocess_nodes` 分层与异步包装。写自定义处理器时，真实侧实现 `_postprocess_nodes` 即可，mini 侧实现 `postprocess_nodes`，方法名与分层不要跨侧照搬。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_15
```

快照 `outputs\expected\demo_15_postprocessor.txt` 关键行：

1）真实侧阈值过滤（第 3–4 行）：原始候选 `['d_harness', 'd_alum', 'd_logi', 'd_bom']`，阈值 0.35 后 `['d_harness', 'd_alum', 'd_logi']`（`d_bom` 被滤掉，快照只记出处不列分数）。
2）真实关键词（第 5–6 行）：`关键词后处理异常: ImportError: Spacy is not installed, please install it with `pip install spacy`.`，降级跳过，排除后出处仍为 `['d_harness', 'd_alum', 'd_logi']`。
3）真实窗口替换（第 7 行）：`[('d_harness', '窗口：线束铜价与单价'), ('d_alum', '窗口：铝合金轻量化收'), ('d_logi', '窗口：可循环包装成本')]`，正文已换成 `window` 字段。
4）mini 侧（第 10–13 行）：阈值后 `['d_harness', 'd_alum', 'd_logi']`；关键词排除「包装」后 `['d_harness', 'd_alum']`（`d_logi` 被滤掉）；窗口替换后 `[('d_harness', '窗口：线束铜价与单价'), ('d_alum', '窗口：铝合金轻量化收')]`。
5）LLMRerank（第 16–19 行）：两侧重排前顺序都是 `['线束选型：铜价上涨 ', '材料选型：铝合金冲压', '包装物流：出口件改用']`，重排后出处 `['d_alum', 'd_harness']`，脚本化 LLM 把第 2 条翻到第 1 位。
6）第 22–24 行一致性断言通过；第 25 行记录已知差异：真实 `KeywordNodePostprocessor` 依赖 spacy（未装抛 ImportError，案例降级跳过），mini 子串匹配；真实 LLMRerank 解析 `answer_num: n, answer_relevance: f`，mini 正则裸数字；真实窗口替换原地 `set_content`，mini 新建 `TextNode`。另注意：真实 `SentenceWindowNodeParser` 离线依赖 nltk 分句、不按中文「。」切分，故本案例两侧都用显式构造的候选节点直接演示后处理链。

### 五、自测题与答案

1）机制题：`SimilarityPostprocessor` 遇到 `score=None` 的节点为什么会被滤掉？

答：真实 `node.py:91-L93`：`similarity = node.score`，`similarity is None` 时 `should_use_node = False`。摘要类检索器（如 `SummaryIndexRetriever`）返回的节点 score 为 None，叠一层相似度阈值后会被清空，选型时要注意组合。mini 对应 `postprocessors.py:48`，None 记 0.0 参与比较。

2）机制题：`MetadataReplacementPostProcessor` 替换正文后，node_id、metadata、score 怎么处理？真实与 mini 有什么差别？

答：真实 `metadata_replacement.py:25-L30` 原地 `set_content(replacement)`，节点对象不变；mini `postprocessors.py:96-L101` 新建 `TextNode`，`node_id` 与 `relationships` 复制、`score` 保留。metadata 键本身在两侧都保留；键缺失时真实回退无 metadata 正文（L27-L28），mini 保留原候选。

3）失败现场排障：真实侧你把 `KeywordNodePostprocessor(exclude_keywords=["包装"])` 直接挂到链上，导入后第一次调用就抛 `ImportError`。快照里是怎么处理的？生产上怎么绕过？

答：真实匹配器在 `node.py:43-L48` `import spacy`，失败抛 `ImportError: Spacy is not installed, please install it with `pip install spacy`.`；快照第 5 行如实记录该异常，案例 try/except 后降级跳过关键词步（第 6 行）。生产绕过二选一：装 spacy 并加载语言模型；或改用不依赖 spacy 的关键词过滤（mini 子串匹配口径，或在前处理 metadata 上做规则过滤）。

4）面试追问：后处理链顺次执行，前一个处理器把节点滤空了，后一个会怎样？阈值 cutoff 与关键词排除怎么配合才不会误删？

答：mini `apply_postprocessors`（`postprocessors.py:161-L172`）把当前列表作为下一个处理器的输入，列表为空则后续都拿到空列表。链路顺序的取舍结论是：先宽阈值过滤、再关键词/窗口替换、最后 LLM 重排（理由见本章正文机制段），cutoff 不要设到接近 top1 分数。

## 第 16 章 句子窗口与自动合并（AutoMerging）

### 一、本章目标与前置

本章目标：

1）讲清 `SentenceWindowNodeParser`：每句一个节点，前后 `window_size` 句拼进 `window` metadata，原句存 `original_text`；检索命中单句后由替换后处理器补回窗口上下文。
2）讲清 `HierarchicalNodeParser`：多级 chunk_size 切出父子层级，`PARENT` / `CHILD` 关系怎么挂，`get_leaf_nodes` 怎么认叶子。
3）讲清 `AutoMergingRetriever`：叶子命中比例超过 `simple_ratio_thresh` 就回退父节点；真实递归向上合并、父分数取子节点均分，mini 只合并一层、父分数置 None、用 `last_merges` 记录明细。
4）理解两种解析器的工程取舍：句子窗口保局部连贯、层级合并保整体上下文，代价是节点数与存储放大。

前置：第 5 章切分与血缘关系、第 15 章 `MetadataReplacementPostProcessor`（窗口字段替换正文）、第 12 章检索器回填。对应案例 `demo_16_sentence_window_auto_merging.py`，快照 `outputs\expected\demo_16_sentence_window_auto_merging.txt`。本章属组成 8（层级检索）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 句子窗口解析器 | SentenceWindowNodeParser | 真实在 `node_parser/text/sentence_window.py:21`；`window_size` 默认 3，`window_metadata_key` 默认 `"window"`，`original_text_metadata_key` 默认 `"original_text"` |
| 层级解析器 | HierarchicalNodeParser | 真实在 `node_parser/relational/hierarchical.py:76`；`chunk_sizes` 按层级从大到小；父节点挂 `CHILD` 列表，子节点挂 `PARENT` |
| 父子关系 | PARENT / CHILD | `NodeRelationship.PARENT="4"`、`CHILD="5"`；子节点记录父节点引用，父节点记录子节点信息列表 |
| 叶子节点 | leaf node | 没有 `CHILD` 关系的节点；真实 `get_leaf_nodes` 在 `hierarchical.py:25`，mini `splitters.py:237` |
| 自动合并检索器 | AutoMergingRetriever | 真实在 `retrievers/auto_merging_retriever.py:26`；`simple_ratio_thresh` 默认 0.5；叶子命中占比超阈值就用父节点替换这组子节点 |
| 合并阈值 | simple_ratio_thresh | 子节点命中数 / 父节点子节点总数；大于阈值才合并；真实按子节点均分回填父分数，mini 父分数置 None |

### 三、真实源码逐段讲解

真实侧窗口解析器在 `node_parser/text/sentence_window.py`，层级解析器在 `node_parser/relational/hierarchical.py`，自动合并检索器在 `retrievers/auto_merging_retriever.py`；mini 对应 `mini_llamaindex/splitters.py` 与 `retrievers.py`。先看窗口解析器的字段定义。

**`llama-index-core/llama_index/core/node_parser/text/sentence_window.py · 第 35–52 行`（真实源码）**

```python
    sentence_splitter: Callable[[str], List[str]] = Field(
        default_factory=split_by_sentence_tokenizer,
        description="The text splitter to use when splitting documents.",
        exclude=True,
    )
    window_size: int = Field(
        default=DEFAULT_WINDOW_SIZE,
        description="The number of sentences on each side of a sentence to capture.",
        gt=0,
    )
    window_metadata_key: str = Field(
        default=DEFAULT_WINDOW_METADATA_KEY,
        description="The metadata key to store the sentence window under.",
    )
    original_text_metadata_key: str = Field(
        default=DEFAULT_OG_TEXT_METADATA_KEY,
        description="The metadata key to store the original sentence in.",
    )
```

`SentenceWindowNodeParser`（`sentence_window.py:21`）三个核心字段：`window_size` 默认 `DEFAULT_WINDOW_SIZE = 3`（L40-L43，`gt=0`），`window_metadata_key` 默认 `"window"`（L45-L48），`original_text_metadata_key` 默认 `"original_text"`（L49-L52）。句子切分器默认 `split_by_sentence_tokenizer`（L35-L39），离线依赖 nltk punkt 多级回退；这也是快照里真实侧分句口径与 mini 不同、节点总数不一致的原因。

层级关系与叶子识别如下。

**`llama-index-core/llama_index/core/node_parser/relational/hierarchical.py · 第 14–31 行`（真实源码）**

```python
def _add_parent_child_relationship(parent_node: BaseNode, child_node: BaseNode) -> None:
    """Add parent/child relationship between nodes."""
    child_list = parent_node.child_nodes or []
    child_list.append(child_node.as_related_node_info())
    parent_node.relationships[NodeRelationship.CHILD] = child_list

    child_node.relationships[NodeRelationship.PARENT] = (
        parent_node.as_related_node_info()
    )


def get_leaf_nodes(nodes: List[BaseNode]) -> List[BaseNode]:
    """Get leaf nodes."""
    leaf_nodes = []
    for node in nodes:
        if NodeRelationship.CHILD not in node.relationships:
            leaf_nodes.append(node)
    return leaf_nodes
```

`_add_parent_child_relationship`（`hierarchical.py:14`）：父节点 `CHILD` 列表追加子节点 `as_related_node_info()`（L16-L18），子节点 `PARENT` 挂父节点引用（L20-L22）。`get_leaf_nodes`（L25）遍历所有节点，没有 `CHILD` 关系的即为叶子（L28-L30）。`HierarchicalNodeParser`（L76）按 `chunk_sizes` 从大到小递归切分，父节点 chunk 大、子节点 chunk 小，父子之间有文本重叠。

自动合并检索器的构造如下。

**`llama-index-core/llama_index/core/retrievers/auto_merging_retriever.py · 第 35–54 行`（真实源码）**

```python
    def __init__(
        self,
        vector_retriever: VectorIndexRetriever,
        storage_context: StorageContext,
        simple_ratio_thresh: float = 0.5,
        verbose: bool = False,
        callback_manager: Optional[CallbackManager] = None,
        object_map: Optional[dict] = None,
        objects: Optional[List[IndexNode]] = None,
    ) -> None:
        """Init params."""
        self._vector_retriever = vector_retriever
        self._storage_context = storage_context
        self._simple_ratio_thresh = simple_ratio_thresh
        super().__init__(
            callback_manager=callback_manager,
            object_map=object_map,
            objects=objects,
            verbose=verbose,
        )
```

`AutoMergingRetriever.__init__`（`auto_merging_retriever.py:35`）收 `vector_retriever`、`storage_context`、`simple_ratio_thresh=0.5`（L39）。它不直接向量化，而是包一个底层向量检索器：先按叶子召回，再判断要不要把同组叶子换成父节点。`storage_context` 用于从 docstore 取父节点完整对象。

合并判定与分数回填在 `_get_parents_and_merge`。

**`llama-index-core/llama_index/core/retrievers/auto_merging_retriever.py · 第 83–125 行`（真实源码）**

```python
        for parent_node_id, parent_node in parent_nodes.items():
            parent_child_nodes = parent_node.child_nodes
            parent_num_children = len(parent_child_nodes) if parent_child_nodes else 1
            parent_cur_children = parent_cur_children_dict[parent_node_id]
            ratio = len(parent_cur_children) / parent_num_children

            # if ratio is high enough, merge
            if ratio > self._simple_ratio_thresh:
                node_ids_to_delete.update(
                    set({n.node.node_id for n in parent_cur_children})
                )

                parent_node_text = truncate_text(
                    parent_node.get_content(metadata_mode=MetadataMode.NONE), 100
                )
                info_str = (
                    f"> Merging {len(parent_cur_children)} nodes into parent node.\n"
                    f"> Parent node id: {parent_node_id}.\n"
                    f"> Parent node text: {parent_node_text}\n"
                )
                logger.info(info_str)
                if self._verbose:
                    print(info_str)

                # add parent node
                # can try averaging score across embeddings for now

                avg_score = sum(
                    [n.get_score() or 0.0 for n in parent_cur_children]
                ) / len(parent_cur_children)
                parent_node_with_score = NodeWithScore(
                    node=parent_node, score=avg_score
                )
                nodes_to_add[parent_node_id] = parent_node_with_score

        # delete old child nodes, add new parent nodes
        new_nodes = [n for n in nodes if n.node.node_id not in node_ids_to_delete]
        # add parent nodes
        new_nodes.extend(list(nodes_to_add.values()))

        is_changed = len(node_ids_to_delete) > 0

        return new_nodes, is_changed
```

按父节点分组后，`parent_num_children = len(parent_child_nodes) or 1`（L85），`ratio = len(parent_cur_children) / parent_num_children`（L87）。`ratio > self._simple_ratio_thresh`（L90）时：删掉这组子节点（L91-L93），取父节点正文截断 100 字符记日志（L95-L105），父节点分数 `avg_score = sum(子节点分数) / len(子节点)`（L110-L112），包成 `NodeWithScore(node=parent_node, score=avg_score)` 加入结果（L113-L116）。未达阈值的子节点保留。`_retrieve`（L176-L194）先 `_vector_retriever.retrieve`，再 `_try_merging`，`while is_changed` 递归向上（L187-L188），最后按分数降序排（L192）。`_fill_in_nodes`（L127）还会把相邻缺失的邻居节点补进来。

mini 的对照实现如下。

**`mini_llamaindex/splitters.py · 第 155–194 行`（mini 内核）**

```python
class SentenceWindowNodeParser(_Transform):
    """句子窗口解析：每句一个节点，窗口句段写进 metadata（真实：``text/sentence_window.py``）。"""

    def __init__(
        self,
        window_size: int = 3,
        window_metadata_key: str = "window",
        original_text_metadata_key: str = "original_text",
    ) -> None:
        self.window_size = window_size
        self.window_metadata_key = window_metadata_key
        self.original_text_metadata_key = original_text_metadata_key

    def get_nodes_from_documents(
        self, documents: list[Document], show_progress: bool = False
    ) -> list[TextNode]:
        nodes: list[TextNode] = []
        for doc in documents:
            sentences = _split_sentences(doc.text)
            doc_info = doc.as_related_node_info()
            prev: Optional[TextNode] = None
            for index, sentence in enumerate(sentences):
                window = sentences[
                    max(0, index - self.window_size) : min(
                        index + self.window_size + 1, len(sentences)
                    )
                ]
                metadata = dict(doc.metadata)
                metadata[self.original_text_metadata_key] = sentence
                metadata[self.window_metadata_key] = " ".join(window)

                node = TextNode(text=sentence, metadata=metadata)
                node.relationships[NodeRelationship.SOURCE] = doc_info
                if prev is not None:
                    node.relationships[NodeRelationship.PREVIOUS] = prev.as_related_node_info()
                    prev.relationships[NodeRelationship.NEXT] = node.as_related_node_info()
                nodes.append(node)
                prev = node
        return nodes

```

mini `SentenceWindowNodeParser`（`splitters.py:155`）字段与真实同名：`window_size=3`、`window_metadata_key="window"`、`original_text_metadata_key="original_text"`（L158-L166）。`get_nodes_from_documents`（L168）按句切，每句一个 `TextNode`，窗口取 `[max(0, i-window_size) : min(i+window_size+1, len(sentences))]`（L177-L181），`original_text` 存原句、`window` 存拼接窗口（L183-L184），SOURCE 与 PREVIOUS/NEXT 关系照挂（L187-L190）。mini 版简化：分句按 `。！？.!?\n` 边界，不走 nltk。

**`mini_llamaindex/retrievers.py · 第 374–433 行`（mini 内核）**

```python
class AutoMergingRetriever(BaseRetriever):
    """叶子节点命中比例超阈值时，向上合并到父节点返回。

    对应真实：llama_index/core/retrievers/auto_merging_retriever.py。
    mini 版简化：真实版会沿层级递归向上合并多级，mini 版只做一层父子合并。
    """

    def __init__(
        self,
        vector_retriever: BaseRetriever,
        storage_context: Any,
        simple_ratio_thresh: float = 0.5,
    ) -> None:
        super().__init__()
        self._vector_retriever = vector_retriever
        self._storage_context = storage_context
        self.simple_ratio_thresh = simple_ratio_thresh
        self.last_merges: list[tuple[str, int, int]] = []

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        children = self._vector_retriever.retrieve(query_bundle, filters)
        groups: dict[str, list[NodeWithScore]] = {}
        order: list[str] = []
        for nws in children:
            parent = nws.node.parent_node
            parent_id = parent.node_id if parent is not None else None
            if parent_id is None:
                continue
            groups.setdefault(parent_id, [])
            if parent_id not in order:
                order.append(parent_id)
            groups[parent_id].append(nws)

        merged: list[NodeWithScore] = []
        used: set[str] = set()
        self.last_merges = []
        for parent_id in order:
            group = groups[parent_id]
            parent = self._storage_context.docstore.get_node(parent_id)
            if parent is None:
                merged.extend(group)
                continue
            total_children = len(parent.child_nodes)
            ratio = len(group) / total_children if total_children else 0.0
            if ratio > self.simple_ratio_thresh:
                self.last_merges.append((parent_id, len(group), total_children))
                merged.append(NodeWithScore(node=parent, score=None))
                used.update(n.node.node_id for n in group)
            else:
                merged.extend(group)

        # 未被合并的无父节点子节点保持原顺序
        for nws in children:
            if nws.node.node_id not in used and nws.node.parent_node is None:
                merged.append(nws)
        return merged
```

mini `AutoMergingRetriever`（`retrievers.py:374`）构造收 `vector_retriever`、`storage_context`、`simple_ratio_thresh=0.5`（L381-L390），`last_merges: list[tuple[str, int, int]]`（L391）记录合并明细。`_retrieve`（L393）先 `self._vector_retriever.retrieve`（L398），按 `parent_node.node_id` 分组（L401-L409）；每组 `parent = docstore.get_node(parent_id)`（L416），`ratio = len(group) / total_children`（L421），`ratio > thresh` 时记 `last_merges`（L423）、用父节点 `NodeWithScore(node=parent, score=None)` 替换（L424），并标记子节点已用（L425）；未合并的无父节点子节点保持原顺序补回（L430-L432）。mini 版简化：只合并一层、父分数置 None、不做邻居补全、不递归向上；真实递归合并、父分数取子均分、含 `_fill_in_nodes`。

这一章解决的是「切块粒度与上下文完整性」的矛盾，两种 Parser 对应两种思路。

1）**句子窗口（`SentenceWindowNodeParser`）**：先把全文按句子切成小句子，再以每个句子为中心取前后 `window_size` 句拼成窗口文本作为节点正文，窗口原文写进 metadata 的 `window_metadata_key`，原句写进 `original_text_metadata_key`。检索命中的是单句，但喂给合成的是相邻句子组成的完整语境；检索后通常配第 15 章的 `MetadataReplacementPostProcessor`，把正文从原句替换成窗口字段。`window_size` 越大上下文越完整，但单节点越长、向量越被稀释、召回越粗；默认 3 表示前后各 3 句。分句算法依赖底层分句器，真实侧与 mini 侧实现不同，所以快照里两侧节点总数、叶子数会有差异，教学只比较元数据键集合、父子结构与合并决策这类契约字段，不比较绝对条数。

2）**层级解析（`HierarchicalNodeParser`）**：`chunk_sizes` 从大到小逐级切块，先切大块作为父节点，再把大块切成小块作为叶子节点；`get_leaf_nodes` 只取最底层叶子参与向量化，`_add_parent_child_relationship` 在叶子与父节点之间挂 PARENT/CHILD 双向元数据。检索只打叶子（粒度细、匹配准），命中后再向上回溯父节点补上下文（粒度粗、语境全）。

3）**自动合并（`AutoMergingRetriever`）的判定**：底层检索器先召回叶子，按 `parent_node.node_id` 分组；对每个父节点算 `ratio = 本组命中叶子数 / 父节点叶子总数`，`ratio > simple_ratio_thresh`（默认 0.5）就认为「这一片父章节被多点命中」，回退用父节点替换这组叶子，避免只给零散短句；未达阈值的叶子保留。真实 `_get_parents_and_merge`（`auto_merging_retriever.py:56-L125`）在合并后继续向上一层递归（`_retrieve` L187-L188 的 while 循环），父分数取被合并子节点分数的均分（L110-L115），`_fill_in_nodes` 还会补进父节点的相邻兄弟以补足语境；mini 只做一层合并、父分数置 None、不递归、不补邻居，合并明细写在 `last_merges`。

4）**阈值与代价的取舍**：阈值越低越容易合并成父节点，上下文完整但候选变长、合成 token 变多；阈值越高越保留叶子，召回细但语境碎。父子关系必须先在摄取阶段写进 docstore，合并时 `docstore.get_node(parent_id)` 才能取到父节点；血缘缺失时合并决策退化为保留叶子。快照第 25–34 行的差异正来自这一组取舍：真实合并后 1 个父节点、无 `last_merges` 暴露；mini 合并后 3 个节点、`last_merges` 记录 `(父 id, 命中 2, 子共 2)`。

落地时还有两个工程前提需要确认。第一，**血缘必须在摄取阶段写全**：自动合并靠 `parent_node.node_id` 分组，父节点要能从 docstore 按 id 取回；如果摄取时只存了叶子、没建父子关系，`docstore.get_node(parent_id)` 取不到，合并决策退化为保留叶子。第二，**层级解析只向量化叶子**：`get_leaf_nodes`（`hierarchical.py:25`）只把最底层小节点送进向量库，父节点不参与相似度打分，因此检索粒度始终细、命中后再向上回溯补语境；窗口解析则是另一条路线，它不建父子层级，靠 metadata 的 `window` 字段在检索后由替换处理器补回相邻句。两条路线常被混用，区分标准是：上下文是否需要按父章节整块回退、是否存在跨句的层级归属。第三，**节点数与 token 代价**：窗口大小、层级层数、阈值都决定最终喂给合成器的节点长度，节点越多越长，合成阶段上下文越挤；线上应结合检索评测指标（命中率、MRR）与合成 token 成本一起调参，而不是只看召回条数。

再补两个层级解析的结构细节。1）**`chunk_sizes` 按层级从大到小排列**（`hierarchical.py:95-L100`）：第一个尺寸切顶层父节点，后续尺寸依次切出更细的子节点；父子正文之间存在文本重叠（L82-L84），这是父节点能独立成段的前提。默认块间重叠由 `chunk_overlap` 控制（`from_defaults` L116），重叠过小会让父子在边界处各说一半，重叠过大又会放大节点冗余。2）**层级带来节点数放大**：同一篇文档既要存父块、又要存子块，docstore 与向量库存放的节点总数高于单层切分；只有最底层叶子参与向量化，父块不打相似度分，因此放大主要体现在存储与血缘维护，不体现在检索计算量上。3）**两种解析器的对照边界**：句子窗口不建父子层级，上下文靠 metadata 邻句在检索后补回；层级合并建父子层级，上下文靠命中叶子向上回溯父节点补回。前者换的是相邻句，后者换的是同章节父块；混用时先确定要补的是「局部连贯」还是「章节整体」，再选对应解析器。4）**合并决策的退化条件**：父节点在 docstore 取不到、子节点没有 PARENT 关系、命中占比未过阈值，任一成立都保留叶子；真实侧递归向上与邻居补全在血缘缺失时同样退化，mini 一层合并在结构上更简单，但代价是多层章节语境补不回来。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_16
```

快照 `outputs\expected\demo_16_sentence_window_auto_merging.txt` 关键行：

1）句子窗口（第 3–14 行）：真实侧节点数 6、mini 侧 7（分句算法不同，总数不要求一致）；两侧 node0 metadata 键都是 `['cat', 'original_text', 'window']`，`original_text == 正文`，`window` 与 `original_text` 一致（`window_size=1` 时窗口只有本句）。
2）层级解析（第 17–22 行，`chunk_sizes=[64, 24]`）：真实侧总节点 / 父节点 / 叶子 `68 / 6 / 62`，首个父节点子节点数 4；mini 侧 `18 / 6 / 12`，首个父节点子节点数 2；断言父节点数量一致（6=6）、每个父节点都挂有子节点，均 `same=True`。
3）自动合并（第 25–34 行，`simple_ratio_thresh=0.5`）：两侧底层检索器子节点命中数都是 4；真实侧合并后返回 1 个节点、合并出父节点 `True`，`真实侧 暴露 last_merges 属性: False`；mini 侧合并后返回 3 个节点、合并出父节点 `True`，`last_merges: [('<UUID>', 2, 2)]`（2 个子节点命中、父节点共 2 个子节点）。
4）第 37 行：一致性断言通过数 `6 / 6`；第 38 行记录差异 1：真实递归向上合并、父分数子均分；mini 只合并一层、父分数置 None、`last_merges` 记明细；第 39 行记录差异 2：分句/切块算法不同，两侧节点总数、叶子数会有差异，教学只比较键集合、父子结构与合并决策这类契约字段。

### 五、自测题与答案

1）机制题：句子窗口解析器为什么把前后句子写进 metadata，而不是直接把窗口文本当节点正文？

答：检索是按单句向量化的，节点正文必须是本句，否则嵌入被邻句稀释；窗口上下文留给后处理阶段补回。真实 `sentence_window.py:40-L52` 把窗口存 `window`、原句存 `original_text`，命中后由 `MetadataReplacementPostProcessor` 用窗口字段替换正文（第 15 章）。mini 对应 `splitters.py:177-L184`。

2）机制题：自动合并判定的 `ratio` 怎么算？阈值默认多少？达到阈值后父节点分数取什么口径？

答：`ratio = 命中子节点数 / 父节点子节点总数`（`auto_merging_retriever.py:85-L87`），阈值 `simple_ratio_thresh=0.5`（L39）。达到阈值时真实父分数取子节点分数均分（L110-L115）；mini 父分数置 None（`retrievers.py:424`），并在 `last_merges` 记录 `(parent_id, 命中数, 子节点总数)`。

3）失败现场排障：你用 `AutoMergingRetriever` 包了检索器，结果返回的父节点正文半截、没有邻句。真实与 mini 各自缺了什么能力？

答：真实 `_fill_in_nodes`（`auto_merging_retriever.py:127-L164`）会把相邻缺失邻居补进结果，`_try_merging`（L166-L174）递归调用直到不再变化（L187-L188）；mini 版简化只做一层父子合并、不做邻居补全、不递归（`retrievers.py:374` 注释与 L393-L433）。父节点正文半截也可能是层级解析时父 chunk 切得太短，需要回看 `HierarchicalNodeParser.chunk_sizes` 配置。

4）面试追问：句子窗口与层级自动合并解决的是同一个问题吗？二者在召回链路上怎么配合？

答：不是同一个问题。句子窗口解决「单句命中但上下文断裂」，靠 metadata 存窗口、后处理替换正文；层级合并解决「叶子太碎、命中分散时整段上下文丢失」，靠父子层级把同组叶子回退成父节点。链路通常是：层级解析建索引 → 叶子召回 → 自动合并回退父节点 → 句子窗口节点再经替换后处理器补上下文。快照里两类机制的节点总数允许不同，只比对键集合、父子结构与合并决策（`demo_16` 第 39 行）。

## 第 17 章 QueryFusionRetriever：多路召回与 RRF

### 一、本章目标与前置

本章目标：

1）讲清 `QueryFusionRetriever` 的四种融合模式：`reciprocal_rerank`（RRF）、`relative_score`、`dist_based_score`、`simple`，以及各自的分数口径。
2）推导 RRF 公式 `1/(rank+60)`（rank 从 0 起，k=60），对照快照实测数字：`[(0.0333, 'd_harness'), (0.0328, 'd_logi'), (0.0161, 'd_pred')]`。
3）讲清 `num_queries` 与扩展问题生成：`num_queries=1` 不调 LLM；`num_queries>1` 时生成 `num_queries-1` 条扩展问题，快照录到 1 次 LLM 调用。
4）对照真实与 mini 的差异：mini 无检索器权重、`dist_based_score` 复用 MinMax、relative_score 平局顺序不稳定所以只比多重集；真实 `retriever_weights` 归一化、距离分按均值 ±3σ。

前置：第 12 章向量检索器、第 14 章查询变换（扩展问题同源思路）、第 6 章嵌入与相似度。对应案例 `demo_17_fusion.py`，快照 `outputs\expected\demo_17_fusion.txt`。本章属跨组成 6–7（多路融合）。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 融合检索器 | QueryFusionRetriever | 真实在 `retrievers/fusion_retriever.py:33`；持有多个底层检索器，跨检索器 × 跨查询召回后按模式融合；mini 在 `retrievers.py:273` |
| 融合模式枚举 | FUSION_MODES | 真实在 `fusion_retriever.py:24`：`reciprocal_rerank` / `relative_score` / `dist_based_score` / `simple` |
| 倒数排名融合 | RRF | Reciprocal Rank Fusion；每条结果贡献 `1/(rank+60)`，rank 从 0 起，k=60；快照 top1 分数 0.0333 |
| 相对分融合 | relative_score | 结果集内 MinMax 归一化到 0–1，再乘检索器权重、除以查询数累加；快照分数多重集 `[0.0, 0.5, 0.5]` |
| 距离分融合 | dist_based_score | 真实按分数均值 ±3σ 定 min/max 归一化；mini 复用 MinMax 口径 |
| 扩展问题数 | num_queries | 真实默认 4；`num_queries>1` 时 LLM 生成 `num_queries-1` 条扩展问题；快照 num_queries=2 时录到 1 次 LLM 调用 |
| 检索器权重 | retriever_weights | 真实可传，缺省等权 `1/len(retrievers)` 并归一化到和为 1；mini 不支持，权重恒为 1 |

### 三、真实源码逐段讲解

真实侧融合检索器在 `llama_index/core/retrievers/fusion_retriever.py`；mini 对应 `mini_llamaindex/retrievers.py`。先看模式枚举与构造。

**`llama-index-core/llama_index/core/retrievers/fusion_retriever.py · 第 24–30 行`（真实源码）**

```python
class FUSION_MODES(str, Enum):
    """Enum for different fusion modes."""

    RECIPROCAL_RANK = "reciprocal_rerank"  # apply reciprocal rank fusion
    RELATIVE_SCORE = "relative_score"  # apply relative score fusion
    DIST_BASED_SCORE = "dist_based_score"  # apply distance-based score fusion
    SIMPLE = "simple"  # simple re-ordering of results based on original scores
```

`FUSION_MODES`（`fusion_retriever.py:24`）四个值：`RECIPROCAL_RANK = "reciprocal_rerank"`（L27）、`RELATIVE_SCORE = "relative_score"`（L28）、`DIST_BASED_SCORE = "dist_based_score"`（L29）、`SIMPLE = "simple"`（L30）。模式是字符串枚举，构造时 `mode` 缺省 `SIMPLE`（L39）。

构造与权重归一化如下。

**`llama-index-core/llama_index/core/retrievers/fusion_retriever.py · 第 34–61 行`（真实源码）**

```python
    def __init__(
        self,
        retrievers: List[BaseRetriever],
        llm: Optional[LLMType] = None,
        query_gen_prompt: Optional[str] = None,
        mode: FUSION_MODES = FUSION_MODES.SIMPLE,
        similarity_top_k: int = DEFAULT_SIMILARITY_TOP_K,
        num_queries: int = 4,
        use_async: bool = True,
        verbose: bool = False,
        callback_manager: Optional[CallbackManager] = None,
        objects: Optional[List[IndexNode]] = None,
        object_map: Optional[dict] = None,
        retriever_weights: Optional[List[float]] = None,
    ) -> None:
        self.num_queries = num_queries
        self.query_gen_prompt = query_gen_prompt or QUERY_GEN_PROMPT
        self.similarity_top_k = similarity_top_k
        self.mode = mode
        self.use_async = use_async

        self._retrievers = retrievers
        if retriever_weights is None:
            self._retriever_weights = [1.0 / len(retrievers)] * len(retrievers)
        else:
            # Sum of retriever_weights must be 1
            total_weight = sum(retriever_weights)
            self._retriever_weights = [w / total_weight for w in retriever_weights]
```

`QueryFusionRetriever.__init__`（L34）：`num_queries` 默认 4（L41、L49），`similarity_top_k` 缺省 `DEFAULT_SIMILARITY_TOP_K`（L40），`use_async=True`（L42）。`retriever_weights` 缺省等权 `[1.0/len(retrievers)]`（L56-L57）；显式传入时 `total_weight = sum(retriever_weights)`，再归一化 `w/total_weight`（L59-L61），保证权重和为 1。mini 版简化：构造无 `retriever_weights` 形参，权重恒为 1。

RRF 融合主体如下。

**`llama-index-core/llama_index/core/retrievers/fusion_retriever.py · 第 113–148 行`（真实源码）**

```python
    def _reciprocal_rerank_fusion(
        self, results: Dict[Tuple[str, int], List[NodeWithScore]]
    ) -> List[NodeWithScore]:
        """
        Apply reciprocal rank fusion.

        The original paper uses k=60 for best results:
        https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf
        """
        k = 60.0  # `k` is a parameter used to control the impact of outlier rankings.
        fused_scores = {}
        hash_to_node = {}

        # compute reciprocal rank scores
        for nodes_with_scores in results.values():
            for rank, node_with_score in enumerate(
                sorted(nodes_with_scores, key=lambda x: x.score or 0.0, reverse=True)
            ):
                hash = node_with_score.node.hash
                hash_to_node[hash] = node_with_score
                if hash not in fused_scores:
                    fused_scores[hash] = 0.0
                fused_scores[hash] += 1.0 / (rank + k)

        # sort results
        reranked_results = dict(
            sorted(fused_scores.items(), key=lambda x: x[1], reverse=True)
        )

        # adjust node scores
        reranked_nodes: List[NodeWithScore] = []
        for hash, score in reranked_results.items():
            reranked_nodes.append(hash_to_node[hash])
            reranked_nodes[-1].score = score

        return reranked_nodes
```

`_reciprocal_rerank_fusion`（L113）：k=60.0（L122，注释引自 Cormack 等 RRF 论文）。每个结果集内按分数降序排，`enumerate(..., rank=...)` 从 0 起（L128-L130），`fused_scores[hash] += 1.0 / (rank + k)`（L135）。RRF 只用排名、不用原始相似度，因此对不同检索器的分数尺度不敏感；同一节点在多个结果集出现，贡献累加。最后按融合分降序，`reranked_nodes[-1].score = score`（L146）。去重键用节点 `hash`（L131）。

相对分与距离分口径如下。

**`llama-index-core/llama_index/core/retrievers/fusion_retriever.py · 第 150–196 行`（真实源码）**

```python
    def _relative_score_fusion(
        self,
        results: Dict[Tuple[str, int], List[NodeWithScore]],
        dist_based: Optional[bool] = False,
    ) -> List[NodeWithScore]:
        """Apply relative score fusion."""
        # MinMax scale scores of each result set (highest value becomes 1, lowest becomes 0)
        # then scale by the weight of the retriever
        min_max_scores = {}
        for query_tuple, nodes_with_scores in results.items():
            if not nodes_with_scores:
                min_max_scores[query_tuple] = (0.0, 0.0)
                continue
            scores = [
                node_with_score.score or 0.0 for node_with_score in nodes_with_scores
            ]
            if dist_based:
                # Set min and max based on mean and std dev
                mean_score = sum(scores) / len(scores)
                std_dev = (
                    sum((x - mean_score) ** 2 for x in scores) / len(scores)
                ) ** 0.5
                min_score = mean_score - 3 * std_dev
                max_score = mean_score + 3 * std_dev
            else:
                min_score = min(scores)
                max_score = max(scores)
            min_max_scores[query_tuple] = (min_score, max_score)

        for query_tuple, nodes_with_scores in results.items():
            for node_with_score in nodes_with_scores:
                min_score, max_score = min_max_scores[query_tuple]
                # Scale the score to be between 0 and 1
                if max_score == min_score:
                    node_with_score.score = 1.0 if max_score > 0 else 0.0
                else:
                    node_with_score.score = (node_with_score.score - min_score) / (
                        max_score - min_score
                    )
                # Scale by the weight of the retriever
                retriever_idx = query_tuple[1]
                existing_score = node_with_score.score or 0.0
                node_with_score.score = (
                    existing_score * self._retriever_weights[retriever_idx]
                )
                # Divide by the number of queries
                node_with_score.score /= self.num_queries
```

`_relative_score_fusion`（L150）：普通模式 `min_score = min(scores)`、`max_score = max(scores)`（L175-L176）；`dist_based=True` 时 `mean_score - 3*std_dev` 与 `mean_score + 3*std_dev`（L166-L173）。归一化后 `existing_score * self._retriever_weights[retriever_idx]`（L192-L194），再 `/= self.num_queries`（L196）；跨结果集按 hash 累加（L199-L209）。`simple` 模式（L213-L230）对重复节点取 `max(旧, 新)`（L223-L226），即保留同一节点各结果集的最大原始分数，不累加。

mini 的对照实现如下。

**`mini_llamaindex/retrievers.py · 第 273–307 行`（mini 内核）**

```python
class QueryFusionRetriever(BaseRetriever):
    """多路检索结果融合：RRF / 相对分 / 简单排序。

    对应真实：llama_index/core/retrievers/fusion_retriever.py。
    mini 版简化：真实版支持检索器权重、异步并发、距离分融合，mini 版同步合并。
    """

    def __init__(
        self,
        retrievers: list[BaseRetriever],
        mode: str = "reciprocal_rerank",
        similarity_top_k: int = 2,
        num_queries: int = 1,
        llm: Optional[LLM] = None,
        query_gen_prompt: str = "{query}\nGenerate {num_queries} alternative questions, one per line:",
    ) -> None:
        super().__init__()
        self._retrievers = list(retrievers)
        self.mode = mode
        self.similarity_top_k = similarity_top_k
        self.num_queries = num_queries
        self._llm = llm
        self._query_gen_prompt = query_gen_prompt
        self.last_queries: list[str] = []
        self.last_retrieved_counts: dict[str, int] = {}

    def _expand_queries(self, query_str: str) -> list[str]:
        queries = [query_str]
        llm = self._llm or Settings.llm
        if self.num_queries > 1 and llm is not None:
            prompt = self._query_gen_prompt.format(num_queries=self.num_queries - 1, query=query_str)
            response = llm.complete(prompt).text
            expanded = [q.strip() for q in response.split("\n") if q.strip()]
            queries.extend(expanded[: self.num_queries - 1])
        return queries
```

mini `QueryFusionRetriever`（`retrievers.py:273`）构造字段：`retrievers`、`mode`、`similarity_top_k=2`、`num_queries=1`、`llm`、`query_gen_prompt`（L280-L288），`last_queries` 与 `last_retrieved_counts` 为观测字段（L296-L297）。`_expand_queries`（L299）：`queries = [query_str]`（L300）；`num_queries > 1` 且有 LLM 时按 prompt 生成扩展问题，截取 `num_queries-1` 条（L302-L306）。快照 num_queries=1 时不进扩展分支，`last_queries` 只有原始问题。

**`mini_llamaindex/retrievers.py · 第 309–368 行`（mini 内核）**

```python
    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        queries = self._expand_queries(query_bundle.query_str)
        self.last_queries = queries

        node_map: dict[str, NodeWithScore] = {}
        accum: dict[str, float] = {}
        self.last_retrieved_counts = {}

        # 每个 (retriever, query) 构成一个结果集，对齐真实 fusion_retriever 的 results[(query, retriever)]
        result_sets: list[tuple[str, list[NodeWithScore]]] = []
        for retriever in self._retrievers:
            count = 0
            for q in queries:
                results = retriever._retrieve(QueryBundle(query_str=q), filters)
                count += len(results)
                for nws in results:
                    node_map[nws.node.node_id] = nws
                result_sets.append((getattr(retriever, "__class__", retriever).__name__, results))
            self.last_retrieved_counts[getattr(retriever, "__class__", retriever).__name__] = count

        if self.mode == "reciprocal_rerank":
            # RRF：rank 从 0 起（对齐真实 `enumerate(...)`），贡献 1/(rank + 60)
            for _name, results in result_sets:
                ranked = sorted(results, key=lambda nws: (-(nws.score or 0.0), nws.node.node_id))
                for rank, nws in enumerate(ranked, start=0):
                    nid = nws.node.node_id
                    accum[nid] = accum.get(nid, 0.0) + 1.0 / (rank + 60.0)
        elif self.mode in ("relative_score", "dist_based_score"):
            # 相对分融合：每个结果集内先 MinMax 归一化，再按 1/num_queries 缩放后累加
            # （对齐真实 `_relative_score_fusion`；mini 不设 retriever 权重，权重恒为 1）
            for _name, results in result_sets:
                if not results:
                    continue
                scores = [nws.score or 0.0 for nws in results]
                min_score, max_score = min(scores), max(scores)
                for nws in results:
                    s = nws.score or 0.0
                    if max_score == min_score:
                        scaled = 1.0 if max_score > 0 else 0.0
                    else:
                        scaled = (s - min_score) / (max_score - min_score)
                    nid = nws.node.node_id
                    accum[nid] = accum.get(nid, 0.0) + scaled / max(len(queries), 1)
        else:
            # simple：直接累加原始分数（None 记 0）
            for _name, results in result_sets:
                for nws in results:
                    nid = nws.node.node_id
                    accum[nid] = accum.get(nid, 0.0) + (nws.score if nws.score is not None else 0.0)

        ordered = sorted(accum.items(), key=lambda kv: (-kv[1], kv[0]))
        fused: list[NodeWithScore] = []
        for nid, total in ordered[: self.similarity_top_k]:
            node = node_map[nid].node
            fused.append(NodeWithScore(node=node, score=round(total, 4)))
        return fused
```

mini `_retrieve`（L309）：先展开查询（L314），对每个 `(retriever, query)` 调 `_retrieve` 收集结果集（L323-L331）。`reciprocal_rerank` 分支按分数降序、`enumerate(start=0)`，贡献 `1.0/(rank+60.0)`（L336-L339），与真实 RRF 对齐。`relative_score` / `dist_based_score` 分支共用 MinMax：`scaled = (s-min)/(max-min)`（L347-L353），再 `/len(queries)` 累加（L355）——`dist_based_score` 在 mini 复用 MinMax，是已标注差异。`simple` 分支直接累加原始分数（None 记 0，L357-L361）——mini 版简化：真实 `_simple_fusion` 对重复节点取 max，mini 是累加，多路召回同一节点重复出现时两侧合并分不同。最终按累加分降序、并列按 node_id 升序，取前 `similarity_top_k`，分数 round 4 位（L363-L367）。

多路召回要解决的问题是：**单检索器、单查询只覆盖一种语义视角**，换不同检索器（向量、关键词、BM25 类）或换改写后的多条查询，召回的候选集合互补；融合层把多份排序列表合成一份最终榜单。理解四种融合模式的关键，是看清它们各自用「排名」还是「原始分数」、用哪种归一化口径。

1）**RRF（`reciprocal_rerank`）**：只看每个候选在各自结果集里的名次，不看原始相似度。公式 `score = Σ 1/(rank + k)`，k=60.0（`fusion_retriever.py:122`），rank 从 0 起（L128-L130）。因为只依赖名次，RRF 对不同检索器分数尺度不一致天然鲁棒，也不需要跨结果集对齐分数；同一候选在多个结果集出现，贡献累加。快照 RRF 榜单 `[(0.0333, 'd_harness'), (0.0328, 'd_logi'), (0.0161, 'd_pred')]` 可按公式复核：0.0333 ≈ `2/(0+60)`（两路均 rank 0，各贡献 1/60）、0.0328 ≈ `2/(1+60)`（两路均 rank 1，各贡献 1/61，合计 2/61≈0.0328），这两个节点在两路结果集都上榜、贡献累加；0.0161 ≈ `1/(rank+60)` 单路贡献量级，只在一路上榜。

2）**`relative_score`（相对分）**：先在每个结果集内做 MinMax 归一化到 `[0,1]`，再乘检索器权重、按查询数平均，跨结果集累加。快照该模式 3 条候选的归一化多重集为 `[0.0, 0.5, 0.5]`，这是组内 MinMax 的端点与中点；归一化后只比多重集，不纠结并列顺序——同分时 tie-break 不稳定，所以快照断言只比分数多重集。

3）**`dist_based_score`（距离分）**：真实口径用均值 ±3 个标准差界定上下界（`fusion_retriever.py:166-L173`），比 MinMax 对离群值更稳；mini 复用 MinMax，这是已标注差异，两侧在离群候选上的归一化值可能不同。

4）**`simple`（简单融合）**：真实侧不归一化、不取累加，取同一候选在各结果集里的最大原始分数（`fusion_retriever.py:223-L226`），保留原始相似度口径；mini 版简化为累加各路原始分数（`retrievers.py:357-L361`），重复节点的合并分两侧不同。

5）**查询扩展与权重**：`num_queries` 控制除原始问题外由 LLM 生成的改写条数（`_get_queries` L96-L111），扩展本身要付一次 LLM 调用；`retriever_weights` 在真实侧显式传入时按总和归一化到和为 1，mini 无权重形参、权重恒 1。去重键用节点 hash，跨结果集同一节点只保留一条；真实侧不暴露 `last_queries`，mini 用 `last_queries` 记录本轮实际查询文本供观测。快照里被两侧结果断言覆盖的只有模式枚举（第 3–4 行）、RRF（第 7–14 行）与 relative_score（第 17–25 行）；`dist_based_score` 与 `simple` 的合并结果未出现在本快照，相关对齐项只对照 RRF 与 relative_score 的分数多重集，不把四模式结果都算成已断言对齐。

工程选型上再补三点。1）**并行与查询生成**：真实 `QueryFusionRetriever` 构造收 `use_async`（`fusion_retriever.py:42`），多检索器并发召回时走异步通道；`num_queries` 除了控制改写条数，还决定扩展阶段那次 LLM 调用是否发生，`num_queries=1` 不调扩展模型，快照 `last_queries` 只有原始问题。2）**互补性来自检索器/查询差异**：融合有价值的前提是各路召回集合确实互补——向量检索偏语义、关键词/BM25 类偏词面命中，改写查询换表达视角；若各路用的是同一个向量检索器、同一查询，融合只是重复排序，不会提升召回。3）**去重与名次口径**：跨结果集同一节点按 hash 归并，RRF 只认名次不认分数，因此融合前各路的 top_k 都要给足，否则后面名次被压没、RRF 贡献趋近 0；真实侧用 `hash_to_node` 与 `fused_scores` 两个字典按节点 hash 归并（`fusion_retriever.py:124`、L131-L135），mini 以字典累加实现同样的归并语义。4）**与后处理的衔接**：融合返回的候选仍会进入第 15 章后处理链，相似度 cutoff、LLM 重排在融合之后再叠一层，顺序上先融合去重、再过滤重排最省调用。

构造期字段与扩展查询的解析细节，是面试和排障里容易被追问的部分。1）**字段默认值**：`mode` 缺省 `SIMPLE`（`fusion_retriever.py:39`），`similarity_top_k` 缺省 `DEFAULT_SIMILARITY_TOP_K`（L40），`num_queries` 默认 4（L41、L49），`use_async=True`（L42、L53）；`llm` 未显式传入时回退 `Settings.llm`（L62-L64），查询生成模板缺省用 `QUERY_GEN_PROMPT`（L50）。2）**扩展问题的解析口径**：`_get_queries`（L96-L111）先把模板填上查询串与扩展条数，调 LLM 后剥掉包裹的反引号、按换行拆分、去掉空串，再截取前 `num_queries-1` 条（L111）；模型多返回的问题会被截断，空回复则扩展集合为空、只剩原始问题。3）**RRF 名次排序的空值口径**：每个结果集内部按 `score or 0.0` 降序排（L129），无分数节点按 0 分参与名次；k=60.0 用来控制离群名次对融合分的影响，k 越大名次之间的分差被压得越平。4）**权重与归一化**：`retriever_weights` 缺省等权 `1/len(retrievers)`（L56-L57）；显式传入时先求总和再逐项相除归一化到和为 1（L59-L61），避免各路权重尺度不一压过归一化效果。

四种模式按「是否信原始分数、用哪种归一化」可以归纳成一张对照。

| 模式 | 用排名还是原始分 | 归一化/合并口径 | 适用场景 |
|---|---|---|---|
| `reciprocal_rerank` | 只看排名 | `1/(rank+60)` 跨集累加，不跨集对齐分数 | 各路分数尺度不可比、来源异构 |
| `relative_score` | 用原始分 | 集内 MinMax 到 0–1，乘权重、除查询数后累加 | 尺度一致、希望保留相似度强弱 |
| `dist_based_score` | 用原始分 | 均值 ±3σ 界定上下界归一化（真实），离群更稳 | 候选分数分布偏斜、有离群值 |
| `simple` | 用原始分 | 同节点取各路最大分，不归一化不累加 | 只想保留最强单路信号 |

5）**模式选型顺序**：先判断各路分数能不能直接比；不能比就走 RRF，能比再看分布是否偏斜，偏斜用距离分，规整用相对分，只想取最强信号用 simple。6）**常见排障点**：融合后某路候选几乎不上榜，先查该路 `top_k` 是否给足、权重是否被归一化压低；扩展查询没生效，先看 `num_queries` 是否为 1、`llm` 是否回退成功；同分节点顺序对不上，属于平局 tie-break 不稳定，只比分数多重集、不比文档顺序。7）**真实与 mini 分歧落点**：mini 无权重形参、权重恒 1；`dist_based_score` 复用 MinMax 而非 3σ；平局按 node_id 升序、真实按插入顺序；真实不暴露 `last_queries`，mini 用该字段记录本轮查询。这些分歧在快照第 29–32 行逐条标注，教学对照时逐项对应，不混为一谈。8）**各路检索器遵循同一契约**：融合层只把每个底层检索器当成返回 `list[NodeWithScore]` 的对象，不关心它是向量、关键词还是混合检索；因此新增一路召回，只需把同契约检索器加进 `retrievers` 列表，融合与归一化逻辑不用改。9）**去重键与最终截断**：跨结果集同一节点按节点 hash 归并，融合完成后再按融合分取前 `similarity_top_k`；各路给进融合的候选数不足、或最终截断过严，都会让后处理链看到的候选偏少，调参时要把各路 `top_k`、融合 `similarity_top_k` 与后处理 cutoff 串起来看。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_17
```

快照 `outputs\expected\demo_17_fusion.txt` 关键行：

1）模式枚举（第 3–4 行）：真实与 mini 可用模式都是 `['reciprocal_rerank', 'relative_score', 'dist_based_score', 'simple']`。
2）RRF（num_queries=1，第 7–14 行）：真实与 mini 结果同为 `[(0.0333, 'd_harness'), (0.0328, 'd_logi'), (0.0161, 'd_pred')]`；真实侧不暴露 `last_queries`（第 8 行 `False`），mini 侧 `last_queries: ['线束 铜价 单价 上涨']`（第 10 行，原始问题未扩展）。条数 3、top1 `d_harness`、top1 分数 0.0333、`(score, ref)` 序列四项断言全部 `same=True`。
3）relative_score（num_queries=2，第 17–25 行）：两侧条数都是 3，分数多重集（升序）都是 `[0.0, 0.5, 0.5]`，扩展问题生成 LLM 调用次数都是 1。注意本模式只比条数与分数多重集，不比文档顺序。
4）第 28 行：一致性断言通过数 `7 / 7`；第 29–32 行记录四条已知差异：mini 无检索器权重（恒为 1，真实可传 `retriever_weights`）；`dist_based_score` mini 复用 MinMax、真实按均值 ±3σ；relative_score 平局/零分 tie-break 顺序不稳定（mini 按随机 uuid 节点 id 排序，真实按插入顺序），故只比多重集；真实不暴露 `last_queries`，mini 用该字段记录本轮扩展问题。

### 五、自测题与答案

1）机制题：写出 RRF 单条结果的贡献公式，rank 从几起、k 取多少。

答：`1/(rank+60)`，rank 从 0 起，k=60.0（`fusion_retriever.py:122`、L128-L135；mini `retrievers.py:337-L339` 对齐）。快照 top1 0.0333 ≈ 2/60、第二名 0.0328 ≈ 2/61（两路均上榜、贡献累加），0.0161 为单路贡献，可按 rank 复核。

2）机制题：`num_queries=1` 与 `num_queries=2` 在 LLM 调用与查询集合上差什么？

答：真实 `_get_queries`（`fusion_retriever.py:96-L111`）与 mini `_expand_queries`（`retrievers.py:299-L307`）：`num_queries=1` 不生成扩展问题，查询集合只有原始问题；`num_queries>1` 时调 LLM 生成 `num_queries-1` 条。快照 num_queries=2 录到 1 次生成调用（第 19、22 行）。

3）失败现场排障：你把 `dist_based_score` 模式下两侧分数对齐到文档顺序，发现 mini 与真实对不上。快照口径怎么解释？

答：真实距离分按 `mean_score ± 3*std_dev` 定 min/max（`fusion_retriever.py:166-L173`），mini 复用 relative_score 的 MinMax（`retrievers.py:340-L355`），两者归一化尺度不同，分数不可逐位对齐。快照第 30 行已标注该差异；教学上该模式只做机制对照，不比分数绝对值。

4）面试追问：RRF 为什么比直接累加原始相似度更适合多路召回？relative_score 什么时候反而更合适？

答：不同检索器的相似度尺度不可比（有的余弦 0–1、有的内积无界），RRF 只用排名、对尺度不敏感，冷门高排名节点也能累加出分（`fusion_retriever.py:113-L148`）。当各路检索器分数尺度一致、且希望保留原始相似度强弱时，relative_score 用集内 MinMax 归一化后加权累加更直观；快照 relative_score 多重集 `[0.0, 0.5, 0.5]` 即归一化结果。平局节点顺序不稳定时只比多重集，不比文档顺序（快照第 31 行）。

# 第四篇 回答合成与对话（组成 9–10）

到第三篇为止，一条查询已经走完了检索、路由、查询变换与后处理，手里拿到的是一组排好序的 `NodeWithScore`。本篇处理流水线的最后两段：**组成 9 回答合成（Synthesis）**——把节点文本、查询串和提示词模板拼成完整 prompt，交给 LLM 产出答案；**组成 10 对话与记忆（Chat & Memory）**——把单轮问答升级成多轮对话，用记忆缓冲、摘要缓冲和可组合记忆管理历史上下文，再由 ChatEngine 家族把记忆、检索、合成串成不同的对话形态。

本篇五章对应案例依次为 `demo_18_synthesizer_prompts.py`、`demo_19_synthesis_modes.py`、`demo_20_citations.py`、`demo_21_memory.py`、`demo_22_chat_engines.py`，快照在 `outputs/expected/` 下同名 `.txt`。真实侧基线为 `llama-index-core 0.14.27`（源码安装，commit `84453fa`），mini 侧为 `mini_llamaindex`（零第三方依赖）。本篇所有调用次数、节点数、截断条数均逐字来自快照；真实源码路径相对 `_refs/llama_index`。

## 第 18 章 ResponseSynthesizer 与 PromptHelper

### 一、本章目标与前置

1）理解合成层在 RAG 流水线里的位置：检索与后处理输出 `list[NodeWithScore]`，合成层负责把这些节点的 `get_content(MetadataMode.LLM)`、查询串、提示词模板装配成完整 prompt，调用 LLM，并把答案文本、来源节点、元信息封装成 `Response` 返回。
2）掌握 `BaseSynthesizer` 的模板方法契约：公共入口 `synthesize` 做空节点判断、事件埋点和结果封装，具体合成逻辑下放到子类；区分真实侧的 `get_response` 抽象方法与 mini 侧子类覆盖 `synthesize` 的两种组织方式。
3）掌握 `PromptHelper` 的三个预算参数 `context_window` / `num_output` / `chunk_overlap_ratio`，以及可用上下文是怎么扣减出来的；理解真实侧与 mini 侧在可用上下文属性、`repack` 返回结构上的差异。
4）熟悉三个默认提示词模板：真实侧 `DEFAULT_TEXT_QA_PROMPT` / `DEFAULT_REFINE_PROMPT` / `DEFAULT_SUMMARY_PROMPT`（mini 侧对应 `DEFAULT_TEXT_QA_TEMPLATE` / `DEFAULT_REFINE_TEMPLATE` / `DEFAULT_SUMMARY_TEMPLATE`），以及模板占位符是怎样被 `format` 替换成完整字符串的。
5）前置章节：第 2 章 `TextNode` / `NodeWithScore` / `QueryBundle`，第 12 章检索器契约。对应案例 `demo_18_synthesizer_prompts.py`，组成编号 9。

从流水线位置看，合成层是查询方向的最后一个「模型消费者」：它之前的检索器、路由、后处理链都只处理节点与分数，不接触 LLM；合成层是第一条把节点文本送进 prompt、送进 LLM 的环节。这一章要建立的心智模型是：合成器 = 提示词装配器 + LLM 调用收口器，它不做检索决策，也不做置信度判断，只把给定节点文本按模板组织好。后续第 19 章的五种模式只是「装配顺序与调用轮次」不同，第 20 章的出处问题也发生在这个收口环节返回的 `Response` 上。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 合成器基类 | BaseSynthesizer | 真实侧位于 `response_synthesizers/base.py:64`，持有 `_llm`、`_prompt_helper`、`_streaming`、`_empty_response`（默认 `"Empty Response"`）；mini 对应 `ResponseSynthesizer`（`mini_llamaindex/synthesize.py:105`）。 |
| 上下文窗口 | context_window | 模型一次可吃下的 token 上限；真实默认 `DEFAULT_CONTEXT_WINDOW = 3900`（`constants.py:4`），mini `PromptHelper` 默认 `2048`（`synthesize.py:60`）。 |
| 输出预留 | num_output | 为模型生成的回答预留的 token 数；真实默认 `DEFAULT_NUM_OUTPUTS = 256`（`constants.py:5`），mini 默认 `256`（`synthesize.py:61`）。 |
| 重叠比例 | chunk_overlap_ratio | 装箱切块时相邻块重叠占块长的比例，真实与 mini 默认 `0.1`；真实字段 `ge=0.0, le=1.0`（`prompt_helper.py:77-82`）。 |
| 可用输入预算 | max_input_size | mini 暴露的属性，`max_input_size = context_window - num_output`（`synthesize.py:67`）；真实侧没有该公开属性，可用上下文在每次装箱时临时扣除模板 token（`prompt_helper.py:146-165`）。 |
| 提示词模板 | PromptTemplate | 带命名占位符（如 `{context_str}`、`{query_str}`）的模板串；`partial_format` 保留未填占位符，`format` 缺失占位符保留原样不抛 `KeyError`（mini `prompts.py:44-53`）。 |
| 文本 QA 模板 | DEFAULT_TEXT_QA_PROMPT / `*_TEMPLATE` | 首节点直答用的模板，占位符 `context_str`、`query_str`；真实常量 `DEFAULT_TEXT_QA_PROMPT`（`default_prompts.py:109`，模板串 `:99`），mini 常量 `DEFAULT_TEXT_QA_TEMPLATE`（`prompts.py:58`）。 |
| 精炼模板 | DEFAULT_REFINE_PROMPT / `*_TEMPLATE` | 带既有答案做精炼时用的模板，占位符 `query_str`、`existing_answer`、`context_msg`；真实常量 `DEFAULT_REFINE_PROMPT`（`default_prompts.py:94`，模板串 `:81`），mini 常量 `DEFAULT_REFINE_TEMPLATE`（`prompts.py:68`）。 |
| 摘要 / 树汇总模板 | DEFAULT_SUMMARY_PROMPT、DEFAULT_TREE_SUMMARIZE_PROMPT / `*_TEMPLATE` | 真实 `DEFAULT_SUMMARY_PROMPT`（`default_prompts.py:22`，模板串 `:10`）是普通摘要模板，占位符 `context_str`；真实树状汇总模板 `DEFAULT_TREE_SUMMARIZE_PROMPT`（`:123`，模板串 `:113-122`）另含 `{query_str}`；mini 常量 `DEFAULT_SUMMARY_TEMPLATE`（`prompts.py:81`）对应真实 `DEFAULT_SUMMARY_PROMPT`，不含查询占位符。 |
| 装箱 | repack | 把若干节点文本按可用上下文打成若干箱；真实返回 `List[str]` 文本块（`prompt_helper.py:277-296`），mini 返回 `List[List[NodeWithScore]]`（`synthesize.py:69-88`）。 |

### 三、真实源码逐段讲解

真实合成器基类在 `response_synthesizers/base.py:64`，mini 对应 `mini_llamaindex/synthesize.py` 的 `ResponseSynthesizer`。先看真实基类的构造与字段：

**`llama-index-core/llama_index/core/response_synthesizers/base.py · 第 64–106 行`（真实源码）**

```python
class BaseSynthesizer(PromptMixin, DispatcherSpanMixin):
    """Response builder class."""

    def __init__(
        self,
        llm: Optional[LLM] = None,
        callback_manager: Optional[CallbackManager] = None,
        prompt_helper: Optional[PromptHelper] = None,
        chat_prompt_helper: Optional[ChatPromptHelper] = None,
        streaming: bool = False,
        output_cls: Optional[Type[BaseModel]] = None,
        empty_response: Optional[str] = None,
        multimodal: bool = False,
    ) -> None:
        """Init params."""
        self._llm = llm or Settings.llm

        if callback_manager:
            self._llm.callback_manager = callback_manager

        self._callback_manager = callback_manager or Settings.callback_manager
        self._streaming = streaming
        self._output_cls = output_cls
        self._empty_response = empty_response or "Empty Response"
        self._multimodal = multimodal
        self._prompt_helper: PromptHelper
        if multimodal:
            if not is_chat_model(self._llm):
                raise ValueError("Multimodal synthesis requires a chat LLM.")
        self._prompt_helper = (
            prompt_helper
            or Settings._prompt_helper
            or PromptHelper.from_llm_metadata(
                self._llm.metadata,
            )
        )
        self._chat_prompt_helper = (
            chat_prompt_helper
            or Settings._chat_prompt_helper
            or ChatPromptHelper.from_llm_metadata(
                self._llm.metadata,
            )
        )
```

这段要抓住四个字段级事实：1）`_llm` 缺省取 `Settings.llm`，mini 则取 `Settings.resolve_llm()`，未配置时抛 `ValueError`（mini 口径差异，见第 7 章）；2）`_empty_response` 默认 `"Empty Response"`，空节点时统一返回这个文案；3）`_prompt_helper` 可以由调用方显式注入，缺省走 `Settings._prompt_helper`，再缺省按 `llm.metadata` 的 `context_window` / `num_output` 构造；4）真实基类还带 `callback_manager`、`streaming`、`output_cls`、`multimodal` 等合成期选项，mini 全部省略，只留同步纯文本。

除此之外，真实基类还持有几项合成期能力：`streaming=True` 时答案以生成器形式返回 `StreamingResponse`；`multimodal=True` 时改走 `get_response_from_messages`，节点以 `ChatMessage` blocks 而不是文本块进入。这些能力在 `_prepare_response_output`（`base.py:184-229`）里按返回类型分流：当 `self._llm` 本身已是 `StructuredLLM` 时，才 `model_validate_json` 封 `PydanticResponse`（L194-201）；`self._output_cls` 非空且返回值已是该实例时封 `PydanticResponse`（L222-225）；字符串封 `Response`、生成器封 `StreamingResponse`、`AsyncGenerator` 封 `AsyncStreamingResponse`，都不是字符串或生成器则抛 `ValueError`（L227-229）。注意基类本身不负责把普通 LLM 包装成 `StructuredLLM`，这层包装发生在工厂/模型装配侧。mini 为零依赖裁剪，这几种返回类型都不区分，统一返回 dataclass `Response`。

真实基类的抽象方法有两条并行轨道：`get_response` 同步与 `aget_response` 异步（`base.py:131-149`），另为多模态预留 `get_response_from_messages` / `aget_response_from_messages`。mini 没有异步轨道，子类只覆盖一个同步 `synthesize`。这个差异在阅读真实源码时很关键：看到 `aget_response` 不必当成另一套业务逻辑，它与同步版共享同一套模板与节点抽取，只是协程包装。

真实侧把 `synthesize` 做成模板方法：入口负责事件埋点、空节点短路、查询串打包成 `QueryBundle`、抽取节点文本，然后调用抽象方法 `get_response`（或异步 `aget_response`）；子类实现的是后者，而不是覆盖 `synthesize`。

**`llama-index-core/llama_index/core/response_synthesizers/base.py · 第 231–265 行`（真实源码）**

```python
    @dispatcher.span
    def synthesize(
        self,
        query: QueryTextType,
        nodes: List[NodeWithScore],
        additional_source_nodes: Optional[Sequence[NodeWithScore]] = None,
        **response_kwargs: Any,
    ) -> RESPONSE_TYPE:
        dispatcher.event(
            SynthesizeStartEvent(
                query=query,
            )
        )

        if len(nodes) == 0:
            if self._streaming:
                empty_response_stream = StreamingResponse(
                    response_gen=self._empty_response_generator()
                )
                dispatcher.event(
                    SynthesizeEndEvent(
                        query=query,
                        response=empty_response_stream,
                    )
                )
                return empty_response_stream
            else:
                empty_response = Response(self._empty_response)
                dispatcher.event(
                    SynthesizeEndEvent(
                        query=query,
                        response=empty_response,
                    )
                )
                return empty_response
```

注意 `synthesize` 的空节点分支（L245-L265）：`len(nodes) == 0` 时直接返回 `Response(self._empty_response)`，不会调用 LLM；非流式返回 `Response`，流式返回 `StreamingResponse`。抽象方法 `get_response` 在 `base.py:131-139`，签名是 `(query_str, text_chunks, **response_kwargs) -> RESPONSE_TEXT_TYPE`。mini 的组织方式更直接：基类 `synthesize` 只做空节点判断后 `raise NotImplementedError`，五个子类各自覆盖 `synthesize`（`synthesize.py:137-141`）。

下面看 `PromptHelper` 的预算扣减。真实侧可用上下文不是一个存好的属性，而是每次装箱时用模板 token、查询 token、输出预留现场算出来：

**`llama-index-core/llama_index/core/indices/prompt_helper.py · 第 146–165 行`（真实源码）**

```python
    def _get_available_context_size(self, num_prompt_tokens: int) -> int:
        """
        Get available context size.

        This is calculated as:
            available context window = total context window
                - input (partially filled prompt)
                - output (room reserved for response)

        Notes:
        - Available context size is further clamped to be non-negative.

        """
        context_size_tokens = self.context_window - num_prompt_tokens - self.num_output
        if context_size_tokens < 0:
            raise ValueError(
                f"Calculated available context size {context_size_tokens} was"
                " not non-negative."
            )
        return context_size_tokens
```

公式是 `可用上下文 = context_window - 已填模板 prompt token - num_output`（L159）。一旦结果为负，直接抛 `ValueError`（L160-164）。这对应快照 `demo_18` 第 53 行的探测备注：`PromptHelper(context_window=200, num_output=50)` 在 refine/compact 装箱时会因扣除模板 token 后块长为负而抛 `ValueError`，案例因此按可用口径取 `2048/50`。

块长换算的完整链条要追到 `_get_available_chunk_size`（`prompt_helper.py:178-230`），面试追问「chunk_size 到底怎么算出来的」时按这条链回答：1）先算 `num_prompt_tokens`——纯文本模板取空模板串词元（L209-210），chat 模板取空消息序列词元（L203-207），再叠加工具 schema 词元与系统提示词元（L212-224）；2）调 `_get_available_context_size` 得到可用上下文（L226，负值在 L160-164 抛错）；3）`result = available_context_size // num_chunks - padding`（L227，`padding` 默认 5，为格式化留白），若设了 `chunk_size_limit` 再取 `min`（L228-229）。重叠在 `get_text_splitter_given_prompt` 里推导：`chunk_overlap = int(chunk_overlap_ratio * chunk_size)`（L249）；`chunk_size <= 0` 时在 L247-248 抛 `ValueError: Chunk size ... is not positive`。也就是说负值判定分两层：上下文可用空间为负抛在 `_get_available_context_size`，块长为负抛在 `get_text_splitter_given_prompt`。

真实 `repack` 的输入是模板与文本块列表，输出是重打包后的文本块列表：

**`llama-index-core/llama_index/core/indices/prompt_helper.py · 第 277–296 行`（真实源码）**

```python
    def repack(
        self,
        prompt: BasePromptTemplate,
        text_chunks: Sequence[str],
        padding: int = DEFAULT_PADDING,
        llm: Optional[LLM] = None,
        tools: Optional[List["BaseTool"]] = None,
    ) -> List[str]:
        """
        Repack text chunks to fit available context window.

        This will combine text chunks into consolidated chunks
        that more fully "pack" the prompt template given the context_window.

        """
        text_splitter = self.get_text_splitter_given_prompt(
            prompt, padding=padding, llm=llm, tools=tools
        )
        combined_str = "\n\n".join([c.strip() for c in text_chunks if c.strip()])
        return text_splitter.split_text(combined_str)
```

`repack` 先 `get_text_splitter_given_prompt` 算出受预算约束的块长（含 `chunk_overlap_ratio` 推导出的重叠），把所有块 `"\n\n"` 连成一段，再交给 `TokenTextSplitter.split_text` 切成带重叠的文本块。也就是说真实侧的装箱是「先合并再二次切分」，子块超长会被 tokenizer 截断；mini 版简化为「按整箱 token 数贪心装箱，单节点超预算不截断、单独成箱」。

真实装箱里还有两个容易被忽略的设计点。1）重叠：`chunk_overlap_ratio` 推导出的重叠是块长的比例（`prompt_helper.py:249`），相邻文本块保留尾部重叠，避免切分位置把一句关键结论截断在两块边界之外；mini 的装箱是节点级分组，块之间没有文本重叠。2）子块截断：`truncate` 方法（`prompt_helper.py:257-275`）在只有一块文本但超预算时，按 tokenizer 把该块截断到预算内；mini 的 `SimpleSummarize` 只做词列表级截断（`synthesize.py:271-274`），`repack` 装箱不截断子块。默认值口径也要注意：真实 `DEFAULT_CONTEXT_WINDOW = 3900`、`DEFAULT_NUM_OUTPUTS = 256`（`constants.py:4-5`），mini `PromptHelper` 默认 `2048 / 256`（`synthesize.py:60-61`）；`num_output` 留的是回答空间，`context_window` 扣掉模板与回答之后才是上下文可用空间，三者是耦合关系，不能只调其中一个。

| 对比项 | 真实侧 | mini 侧 |
|---|---|---|
| 可用上下文 | 装箱时临时扣除模板 token，无公开属性 | `max_input_size = context_window - num_output` 公开属性 |
| repack 返回 | `List[str]` 文本块，合并后二次切分 | `List[List[NodeWithScore]]` 节点分组 |
| 重叠 | 块间按比例重叠 | 节点分组，无文本重叠 |
| 单节点超预算 | 截断子块；预算为负抛 `ValueError` | 单独成箱，不截断内容 |
| 模板缺省 | 选择器模板（`DEFAULT_TEXT_QA_PROMPT_SEL` 等） | 固定字符串模板常量 |

mini 侧 `PromptHelper` 与基类的最小闭环：

**`mini_llamaindex/synthesize.py · 第 51–88 行`（mini 内核）**

```python
class PromptHelper:
    """提示词装箱：把节点按序塞进不超过 max_input_size token 的箱子。

    对应真实：llama_index/core/indices/prompt_helper.py 的 PromptHelper。
    mini 版简化：真实版支持 overlap、子块截断、chat prompt，mini 版只做整箱装箱。
    """

    def __init__(
        self,
        context_window: int = 2048,
        num_output: int = 256,
        chunk_overlap_ratio: float = 0.1,
    ) -> None:
        self.context_window = context_window
        self.num_output = num_output
        self.chunk_overlap_ratio = chunk_overlap_ratio
        self.max_input_size = context_window - num_output

    def repack(
        self,
        nodes: list[NodeWithScore],
        prompt_template: PromptTemplate,
        query_str: str,
    ) -> list[list[NodeWithScore]]:
        boxes: list[list[NodeWithScore]] = []
        current: list[NodeWithScore] = []
        for nws in nodes:
            trial = current + [nws]
            context_str = "\n\n".join(n.node.get_content("llm") for n in trial)
            prompt = prompt_template.format(context_str=context_str, query_str=query_str)
            if count_tokens(prompt) <= self.max_input_size or not current:
                current = trial
            else:
                boxes.append(current)
                current = [nws]
        if current:
            boxes.append(current)
        return boxes
```

mini 把可用上下文直接算成属性 `max_input_size = context_window - num_output`（L67）；`repack` 逐个节点尝试装箱，`count_tokens(prompt) <= max_input_size` 或当前箱为空时才装进去，否则封箱另开。`not current` 这个条件保证单节点就超预算时也单独成箱，不会丢节点。mini 版简化：真实有重叠切分与子块截断、有 chat prompt 装箱分支，mini 只做整箱文本装箱。

**`mini_llamaindex/synthesize.py · 第 105–141 行`（mini 内核）**

```python
class ResponseSynthesizer:
    """合成器基类：空节点返回 "Empty Response"。

    对应真实：llama_index/core/response_synthesizers/base.py 的 BaseSynthesizer。

    可观测埋点（对应真实 CallbackManager 的 on_synthesize_start/end）：
    ``synthesize`` 进入时开一个 ``synthesis`` span。子类各自覆盖了 ``synthesize``，
    所以经 ``__init_subclass__`` 在类定义完成后自动给子类的 ``synthesize`` 套一层
    ``_traced_synthesize``，保证五种模式（refine/compact/tree_summarize/
    simple_summarize/accumulate）都在 ``dispatcher.spans`` 里留下一条记录。
    """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        fn = cls.__dict__.get("synthesize")
        if fn is not None and not getattr(fn, "_mini_traced", False):
            cls.synthesize = _traced_synthesize(fn)  # type: ignore[assignment]

    def __init__(
        self,
        llm: Optional[LLM] = None,
        text_qa_template: Optional[PromptTemplate] = None,
        refine_template: Optional[PromptTemplate] = None,
        prompt_helper: Optional[PromptHelper] = None,
        summary_template: Optional[PromptTemplate] = None,
    ) -> None:
        self._llm = llm or Settings.resolve_llm()
        self._text_qa_template = text_qa_template or PromptTemplate(DEFAULT_TEXT_QA_TEMPLATE)
        self._refine_template = refine_template or PromptTemplate(DEFAULT_REFINE_TEMPLATE)
        self._summary_template = summary_template or PromptTemplate(DEFAULT_SUMMARY_TEMPLATE)
        self._prompt_helper = prompt_helper or PromptHelper()

    @_traced_synthesize
    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        raise NotImplementedError
```

mini 基类 `__init__` 三个模板分别缺省取 mini 侧常量 `DEFAULT_TEXT_QA_TEMPLATE` / `DEFAULT_REFINE_TEMPLATE` / `DEFAULT_SUMMARY_TEMPLATE`（L132-134），对应真实侧的 `DEFAULT_TEXT_QA_PROMPT` / `DEFAULT_REFINE_PROMPT` / `DEFAULT_SUMMARY_PROMPT`；`synthesize` 空节点返回 `Response("Empty Response", [], {})`（L139-140）。子类经 `__init_subclass__` 自动套一层 `synthesis` span（L117-121），对应真实侧的 `dispatcher.span` 埋点。

三个默认模板在 mini 侧的定义如下：

**`mini_llamaindex/prompts.py · 第 58–85 行`（mini 内核）**

```python
DEFAULT_TEXT_QA_TEMPLATE = (
    "Context information is below.\n"
    "---------------------\n"
    "{context_str}\n"
    "---------------------\n"
    "Given the context information and not prior knowledge, answer the query.\n"
    "Query: {query_str}\n"
    "Answer: "
)

DEFAULT_REFINE_TEMPLATE = (
    "The original query is as follows: {query_str}\n"
    "We have provided an existing answer: {existing_answer}\n"
    "We have the opportunity to refine the existing answer "
    "(only if needed) with some more context below.\n"
    "------------\n"
    "{context_msg}\n"
    "------------\n"
    "Given the new context, refine the original answer to better answer the query. "
    "If the context isn't useful, return the original answer.\n"
    "Refined Answer: "
)

DEFAULT_SUMMARY_TEMPLATE = (
    "Write a concise summary of the following context:\n"
    "{context_str}\n"
    "Summary: "
)
```

mini 的 `DEFAULT_TEXT_QA_TEMPLATE` 用 `{context_str}` 包上下文、`{query_str}` 放查询；`DEFAULT_REFINE_TEMPLATE` 多了 `{existing_answer}`；`DEFAULT_SUMMARY_TEMPLATE` 只有 `{context_str}`。真实侧要区分两个常量：普通摘要模板 `DEFAULT_SUMMARY_PROMPT`（`default_prompts.py:22`），树状汇总模板 `DEFAULT_TREE_SUMMARIZE_PROMPT`（`:123`，`PromptTemplate` 包装；模板串 `DEFAULT_TREE_SUMMARIZE_TMPL` 在 `:113-122`），树模板串「Context information from multiple sources is below…」并保留 `{query_str}`，与 mini 的摘要模板措辞不同，但占位替换机制一致。

模板替换有两个接口要分清：`partial_format` 只填已知占位符，未填的保留原样，返回新模板（mini `prompts.py:44-49`）；`format` 直接产出最终字符串，缺失占位符同样保留为 `{name}` 而不是抛 `KeyError`（mini `prompts.py:51-53`）。真实合成器在调 LLM 之前大量使用 `partial_format` 把 `query_str` 先固定下来（例如 `accumulate.py:83`、`compact_and_refine.py:53-54`），剩下 `context_str` / `context_msg` 留给每轮节点填。模板占位符必须与合成器传入的 kwargs 键名一一对应：QA 模板用 `context_str`、`query_str`，refine 模板用 `existing_answer`、`context_msg`，树模板用 `context_str`、`query_str`；键名写错时，容错口径下占位符会原样留在 prompt 里，不会立刻报错，属于需要靠快照 prompt 文本自查的失败模式。

拼装到完整字符串后，送到 LLM 的就是 `PromptTemplate.format(**kwargs)` 的返回值；节点文本来自 `node.get_content(MetadataMode.LLM)`（真实 `base.py:291`），metadata 按 LLM 模式过滤后再进上下文，避免 excluded metadata 进入 prompt。

模板到完整字符串的拼装过程：`PromptTemplate.format(**kwargs)` 把模板里的 `{name}` 逐个替换为实参；缺失占位符保留原样。快照 `demo_18` 第 12 行报出占位符 `['context_str', 'query_str']`，第 13-14 行两侧完整 prompt 长度都是 `296`，第 16-34 行给出拼装后的完整文本并断言 `same=True`（第 34 行）：真实与 mini 的模板串、换行、占位符替换结果逐字一致。

### 四、动手验证

命令（工程根目录 PowerShell）：

```powershell
python demos\run_all.py --check demo_18
```

快照 `outputs/expected/demo_18_synthesizer_prompts.txt` 关键行：

1）PromptHelper 预算：第 2-9 行，`context_window=2048, num_output=50`；真实侧不暴露 `max_input_size` 属性（第 5 行 `False`），mini 侧 `max_input_size: 1998`（第 7 行，即 `2048 - 50`）；两侧 `context_window`、`num_output` 断言一致（第 8-9 行 `same=True`）。
2）模板格式化：第 12 行占位符；第 13-14 行完整 prompt 长度 `296`；第 16-34 行拼装后的完整文本，第 34 行 `same=True`。
3）repack 装箱：第 37-39 行，4 个短节点两侧都打成 1 箱（真实 `List[str]`、mini `List[List[NodeWithScore]]`），断言 `same=True`。
4）compact 合成器：第 42-47 行，两侧 LLM 调用次数都是 1，回答都是 `ANSWER`。
5）对照小结：第 50 行 `6 / 6` 通过；第 51-53 行登记两条已知差异与一条 ValueError 探测备注。

跑这一案例时要把三个观察点串起来看：PromptHelper 的预算参数决定装箱边界，模板占位符决定最终 prompt 的拼装结果，compact 合成器再按箱决定 LLM 调用次数。第 13-14 行的完整 prompt 长度 `296` 是模板固定文本加上 4 段节点文本、查询串「成本构成」后的总长度；第 37-39 行装箱数为 1，说明这 4 个短节点在 `2048/50` 预算下根本没有触发二次切分，所以 compact 只产生 1 次调用（第 42-47 行）。如果把 `context_window` 压到很小，同一组节点会被打成多箱，compact 的调用次数会随箱数上升——这就是第 18 章参数与第 19 章调用次数之间的耦合关系。

### 五、自测题与答案

1）（机制题）真实 `BaseSynthesizer.synthesize` 在空节点时走哪条分支？会不会调用 LLM？
答：空节点分支在 `base.py:245-265`，`len(nodes) == 0` 时直接返回 `Response(self._empty_response)`（`_empty_response` 默认 `"Empty Response"`，`base.py:87`），不经过 `get_response`，不调用 LLM。mini 对应 `synthesize.py:139-140`，返回 `Response("Empty Response", [], {})`。

2）（机制题）`PromptHelper` 的可用上下文是怎么算出来的？为什么 `context_window=200, num_output=50` 会抛 `ValueError`？
答：真实侧 `_get_available_context_size` 公式为 `context_window - num_prompt_tokens - num_output`（`prompt_helper.py:159`），结果为负则抛 `ValueError`（L160-164）。模板本身还要占用 token，扣除模板 token 后块长可能变成负数；快照 `demo_18` 第 53 行记录了这个探测结果。mini 不做模板 token 临时扣除，`max_input_size = context_window - num_output`（`synthesize.py:67`），mini 侧不会因模板扣减抛这个错。

3）（失败现场排障）案例里把 `num_output` 设得接近 `context_window`，compact 合成器一进来就报 `ValueError: Calculated available context size ... was not non-negative`。定位这是哪一层、怎么改。
答：这是 `PromptHelper` 装箱预算层报错，不是 LLM 返回错误。真实抛错点在 `prompt_helper.py:160-164`，由 `_get_available_chunk_size`（L178-230）在算块长时调用。修法是增大 `context_window`、减小 `num_output`，或缩短 `text_qa_template` / `refine_template` 的模板固定文本；案例按快照第 53 行的口径使用 `2048/50`。

4）（面试追问）`PromptHelper` 真实 `repack` 返回 `List[str]`，mini 返回 `List[List[NodeWithScore]]`，这个差异会影响上层调用吗？面试里你怎么解释这个取舍？
答：不影响上层的语义——装箱数、每箱装哪些节点在快照 `demo_18` 第 37-39 行一致。差异来自抽象层级：真实 `repack` 合并后再二次切分，节点身份在切分中被打散，所以只能返回文本块；mini 保留节点身份以便后续把 `NodeWithScore.score`、`metadata` 带进答案的 `source_nodes`，所以返回节点分组。边界要说清：repack 打散的只是进入 prompt 的内部文本块身份，对外回传的 `source_nodes` 仍是检索阶段得到的原始 `NodeWithScore` 列表（`base.py:177-182` 的 `_get_metadata_for_response` 从原始 `nodes` 回填），不会因为 repack 变成箱内子块。面试时应说明：真实侧把「节点 → 文本」的映射交给合成器与 `source_nodes` 另行维护，mini 为了零依赖与可观测性保留了分组结构。

## 第 19 章 五种合成模式：refine / compact / tree_summarize / simple / accumulate

### 一、本章目标与前置

1）逐一讲清五种合成模式的算法骨架：首节点用什么模板、后续节点用什么模板、LLM 调用次数与节点数的关系。
2）掌握 `get_response_synthesizer(response_mode=...)` 的字符串到类的映射，以及未知模式的失败路径。
3）用 `demo_19_synthesis_modes.txt` 的实测数字对齐五种模式在同一组 4 节点上的真实调用次数，注意 tree_summarize 在真实与 mini 两侧的机制差异。
4）理解空节点合成的统一行为：`Empty Response`、`source_nodes` 为空、LLM 调用 0 次。
5）掌握 accumulate 答案拼接格式在两侧的差异，以及 compact 模式的箱数元信息。前置：第 18 章合成器基类与 PromptHelper。对应案例 `demo_19_synthesis_modes.py`，组成编号 9。

五种模式本质上是同一个问题的不同解法：拿到 N 个节点，决定「怎么把节点文本分批送进 LLM、送几次、答案怎么收口」。理解这一章时可以沿两条轴看：调用轮次轴（一次塞完、逐段精炼、配对合并、逐段独立）和答案语义轴（单一汇总答案、逐段精炼答案、并列证据清单）。调用次数直接对应 LLM 成本与延迟，答案语义决定输出形态是否适合业务场景；两者必须一起看，不能只挑调用最少的模式。快照里同一组 4 个节点固定脚本化 LLM 回 `ANSWER`，目的是把「模式差异」隔离成纯调用次数与拼接格式差异，不掺杂模型回答质量。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 精炼模式 | Refine | 首节点走 `text_qa_template`，其余每个节点带着既有答案走 `refine_template`；N 个节点 N 次 LLM 调用（真实 `refine.py:196`，mini `synthesize.py:149`）。 |
| 紧凑精炼 | CompactAndRefine | 先用 `PromptHelper.repack` 把节点打成箱，再逐箱走 Refine；调用次数等于箱数（真实 `compact_and_refine.py:13`，mini `synthesize.py:181`）。 |
| 树状汇总 | TreeSummarize | 自底向上合并节点文本再摘要；真实先 repack 成箱，mini 按配对两两合并（真实 `tree_summarize.py:20`，mini `synthesize.py:217`）。 |
| 单次汇总 | SimpleSummarize | 全部节点拼成一段上下文，一次 LLM 调用；超长按 PromptHelper 预算截断（真实 `simple_summarize.py:18`，mini `synthesize.py:260`）。 |
| 逐节点累加 | Accumulate | 每个节点单独走一次文本 QA，再把各段答案拼接；N 个节点 N 次调用（真实 `accumulate.py:21`，mini `synthesize.py:285`）。 |
| 响应模式 | response_mode | `get_response_synthesizer` 的选择参数；真实是 `ResponseMode` 枚举（定义在 `response_synthesizers/type.py:4`，`factory.py:33` 为 import 行），mini 接受字符串；未知模式两侧都抛 `ValueError`。 |
| 箱数 | packs | mini compact 模式写入 `Response.metadata["packs"]` 的装箱数（`synthesize.py:213`）；真实侧不回写这个字段。 |
| 调用次数元信息 | llm_calls | mini 统一回写 `Response.metadata["llm_calls"]`（`synthesize.py:177` 等）；真实 metadata 以节点 `node_id` 为键（`base.py:177-182`）。 |
| 空回答 | Empty Response | 节点为空时的合成文案；两侧快照均为 `'Empty Response'`，0 个来源节点、0 次 LLM 调用。 |
| 拼接分隔符 | separator | accumulate 各段答案之间的分隔串；真实默认 `"\n---------------------\n"`（`accumulate.py:132`），mini 直接用 `"\n"` 拼接（`synthesize.py:304`）。 |

### 三、真实源码逐段讲解

工厂函数 `get_response_synthesizer` 在 `response_synthesizers/factory.py:38`，按 `response_mode` 实例化对应类。真实侧的分支映射（节选）：

**`llama-index-core/llama_index/core/response_synthesizers/factory.py · 第 90–124 行`（真实源码）**

```python
    if response_mode == ResponseMode.REFINE:
        return Refine(
            llm=llm,
            callback_manager=callback_manager,
            prompt_helper=prompt_helper,
            chat_prompt_helper=chat_prompt_helper,
            text_qa_template=text_qa_template,
            refine_template=refine_template,
            chat_content_qa_template=chat_content_qa_template,
            chat_content_refine_template=chat_content_refine_template,
            output_cls=output_cls,
            streaming=streaming,
            structured_answer_filtering=structured_answer_filtering,
            program_factory=program_factory,
            verbose=verbose,
            multimodal=multimodal,
        )
    elif response_mode == ResponseMode.COMPACT:
        return CompactAndRefine(
            llm=llm,
            callback_manager=callback_manager,
            prompt_helper=prompt_helper,
            chat_prompt_helper=chat_prompt_helper,
            text_qa_template=text_qa_template,
            refine_template=refine_template,
            chat_content_qa_template=chat_content_qa_template,
            chat_content_refine_template=chat_content_refine_template,
            output_cls=output_cls,
            streaming=streaming,
            structured_answer_filtering=structured_answer_filtering,
            program_factory=program_factory,
            verbose=verbose,
            multimodal=multimodal,
        )
    elif response_mode == ResponseMode.TREE_SUMMARIZE:
```

`ResponseMode.REFINE` → `Refine`，`COMPACT` → `CompactAndRefine`，`TREE_SUMMARIZE` → `TreeSummarize`；模板缺省分别取 `DEFAULT_TEXT_QA_PROMPT_SEL`、`DEFAULT_REFINE_PROMPT_SEL`、`DEFAULT_TREE_SUMMARIZE_PROMPT_SEL`（L62-65）。工厂后半段还映射 `SIMPLE_SUMMARIZE`、`GENERATION`、`ACCUMULATE`、`COMPACT_ACCUMULATE`、`NO_TEXT`、`CONTEXT_ONLY`（`factory.py:138-196`），都不匹配则 `raise ValueError(f"Unknown mode: {response_mode}")`（L197-198）。mini 的映射表是字典：`refine/compact/tree_summarize/simple_summarize/accumulate` 五个键，未知键抛 `ValueError(f"未知 response_mode: ...")`（`synthesize.py:318-326`）。

工厂没展开的几个模式也要知道边界：`GENERATION` 不取任何节点上下文，直接用 LLM 生成（对应无检索的纯对话）；`NO_TEXT` 把节点文本塞回上下文但不调用 LLM，答案就是节点文本；`CONTEXT_ONLY` 把拼接后的节点上下文原样作为答案；`COMPACT_ACCUMULATE` 是 accumulate 的装箱版本，先 repack 再逐箱独立 QA。这些模式在 mini 字典里没有对应键，属于真实侧更细的语义分层。`ResponseMode` 枚举本体定义在 `response_synthesizers/type.py:4`（九个成员 `:7/:17/:25/:31/:39/:42/:45/:48/:51`），`factory.py:33` 只是 import；传字符串时工厂内部做归一化；调用方最常见的错误是把枚举值的下划线写法（如 `COMPACT_ACCUMULATE`）当成字符串模式传入，落到未知模式分支。

合成器在工厂里还会被统一装配两件东西：一是 `llm`，缺省从 `Settings.llm` 解析；二是 `prompt_helper`，缺省从 `Settings._prompt_helper` 解析。也就是说同一个 `response_mode`，换一套 LLM 上下文窗口，compact 与 tree 的装箱边界、进而调用次数都可能变。案例用固定脚本化 LLM 就是为了把这个变量固定住，让调用次数只反映模式算法。

Accumulate 的算法与答案格式化：

**`llama-index-core/llama_index/core/response_synthesizers/accumulate.py · 第 150–172 行`（真实源码）**

```python
    def get_response(
        self,
        query_str: str,
        text_chunks: Sequence[str],
        separator: str = "\n---------------------\n",
        **response_kwargs: Any,
    ) -> RESPONSE_TEXT_TYPE:
        if self._streaming:
            raise ValueError("Unable to stream in Accumulate response mode")

        tasks = [
            self._give_responses(
                query_str, text_chunk, use_async=self._use_async, **response_kwargs
            )
            for text_chunk in text_chunks
        ]

        outputs = self.flatten_list(tasks)

        if self._use_async:
            outputs = run_async_tasks(outputs)

        return self._format_response(outputs, separator)
```

每个文本块独立交给 `_give_responses` 跑一次预测（L160-165），结果先展平（`flatten_list`，L64-65），再由 `_format_response` 编号拼接。`_format_response` 在 `accumulate.py:67-74`：每段答案包成 `f"Response {index + 1}: {item}"`，用 `separator`（默认 `"\n---------------------\n"`）连接。快照 `demo_19` 第 23 行的真实回答正是 `Response 1: ANSWER\n---------------------\nResponse 2: ANSWER\n...`。

Accumulate 还有一个工程要点：`_give_responses` 支持 `use_async`（`accumulate.py:169`），各块之间互不依赖，可以并发发请求以压缩墙钟时间；但注意并发不等于节省 token——每个块都要走一遍完整 QA 模板，token 消耗仍是 N 份。mini 没有异步轨道，按节点串行预测。另外 accumulate 的答案语义是「并列清单」，各段结论之间不做互相校正：若第 1 段和第 2 段结论冲突，拼接后会同时保留两段原文，需要上层模板或人工再裁决；这与 refine 每轮都拿既有答案回炉、tree 逐层合并去重的收口方式形成对照。

TreeSummarize 的真实骨架是「先 repack，再判单块，再递归合并」：

**`llama-index-core/llama_index/core/response_synthesizers/tree_summarize.py · 第 86–107 行`（真实源码）**

```python
        text_chunks = self._prompt_helper.repack(
            summary_template, text_chunks=text_chunks, llm=self._llm
        )

        if self._verbose:
            print(f"{len(text_chunks)} text chunks after repacking")

        # give final response if there is only one chunk
        if len(text_chunks) == 1:
            response: RESPONSE_TEXT_TYPE
            if self._streaming:
                response = await self._llm.astream(
                    summary_template, context_str=text_chunks[0], **response_kwargs
                )
            else:
                if self._output_cls is None:
                    response = await self._llm.apredict(
                        summary_template,
                        context_str=text_chunks[0],
                        **response_kwargs,
                    )
                else:
```

L86-88 先用 `prompt_helper.repack` 把节点打成受上下文窗口约束的箱；只剩一块时直接对这块调一次 LLM（L94-107）。这意味着真实 tree_summarize 的调用次数首先取决于 repack 后箱数：4 个短节点被 repack 成 1 块时，只调 1 次 LLM。mini 没有 repack 前置步骤，按配对两两合并。

多块路径的递归层语义要讲清：进入 `else` 分支后（`tree_summarize.py:118-153`），当前层的每一块各自交给一次 `apredict`（L121-128），异步侧用 `asyncio.gather` 并行收拢（L129），同步侧 `use_async=True` 时走 `run_async_tasks`（L218），否则逐块串行 `predict`（L230-238）；各段摘要组成新的 `text_chunks` 后，递归调用 `aget_response` / `get_response` 进入下一层（L149-153、L257-259），直到只剩一块才收口。同层调用次数等于当前层块数，层数由「块数逐层减少到 1」决定；它不是二叉配对树，而是每层把所有块并行摘要后再递归合并。快照 `demo_19` 现场 repack 后只有 1 块，递归根本没进入多块分支，所以真实只调 1 次。

mini 侧 Refine 与 CompactAndRefine 对照：

**`mini_llamaindex/synthesize.py · 第 149–214 行`（mini 内核）**

```python
class Refine(ResponseSynthesizer):
    """逐节点精炼：首节点直答，后续节点带着既有答案精炼。

    对应真实：llama_index/core/response_synthesizers/refine.py 的 Refine。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        query_str = query_bundle.query_str
        answer = self._llm.complete(
            self._text_qa_template.format(
                query_str=query_str, context_str=self._content(nodes[0])
            )
        ).text
        calls = 1
        for nws in nodes[1:]:
            answer = self._llm.complete(
                self._refine_template.format(
                    query_str=query_str,
                    existing_answer=answer,
                    context_msg=self._content(nws),
                )
            ).text
            calls += 1
        return Response(
            response=answer,
            source_nodes=nodes,
            metadata={"llm_calls": calls},
        )


class CompactAndRefine(Refine):
    """先按上下文窗口装箱，再逐箱 Refine。

    对应真实：llama_index/core/response_synthesizers/compact_and_refine.py 的 CompactAndRefine。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        boxes = self._prompt_helper.repack(nodes, self._text_qa_template, query_bundle.query_str)
        answer: Optional[str] = None
        calls = 0
        for box in boxes:
            context_str = "\n\n".join(self._content(nws) for nws in box)
            if answer is None:
                answer = self._llm.complete(
                    self._text_qa_template.format(
                        query_str=query_bundle.query_str, context_str=context_str
                    )
                ).text
            else:
                answer = self._llm.complete(
                    self._refine_template.format(
                        query_str=query_bundle.query_str,
                        existing_answer=answer,
                        context_msg=context_str,
                    )
                ).text
            calls += 1
        return Response(
            response=answer or "Empty Response",
            source_nodes=nodes,
            metadata={"llm_calls": calls, "packs": len(boxes)},
        )
```

Refine（L155-178）：第 1 个节点走 `text_qa_template`（L159-163），`calls=1`；其余节点逐个走 `refine_template`，把上一轮答案填进 `existing_answer`（L165-173），`calls` 累加。CompactAndRefine（L187-214）：先 `repack` 装箱（L190），逐箱处理——第一箱用 QA 模板，后续箱用 refine 模板（L195-209），metadata 同时记 `llm_calls` 与 `packs`（L213）。

refine 与 compact 的模板分工要分清。字段级契约在 `refine.py:467-494`：循环开始时 `response = prev_response`（首轮为 `None`）；每轮从队首取一块，`response is None` 时走 QA 模板——`qa_template.partial_format(query_str=...)`（L475），用首块文本产出初始答案；`response` 非空时走 refine 模板——`refine_template.partial_format(query_str=..., existing_answer=response)`（L478-480），占位符 `existing_answer` 填的就是上一轮答案，`context_msg` 填本轮材料。也就是说 `existing_answer` 不是初始化为空串，而是首轮答案产出后逐轮回写；QA 模板只用于「当前还没有既有答案」的首份材料。`CompactAndRefine` 本身不另写模板分支，它在 `_make_compact_text_chunks`（`compact_and_refine.py:50-59`）里用 `get_biggest_prompt` 取 QA/refine 两者中最长模板做 repack，再把装箱结果交回 `Refine` 的同一循环（L43-48）；装箱本身不改变 refine 的模板语义。若一箱就装下全部节点（如快照第 29-32 行 `packs=1`），compact 的行为退化为一次 QA，调用次数与 simple 相同，但代码路径仍走 refine 体系。

mini 侧 TreeSummarize：

**`mini_llamaindex/synthesize.py · 第 217–257 行`（mini 内核）**

```python
class TreeSummarize(ResponseSynthesizer):
    """自底向上两两合并摘要，直到只剩一条。

    对应真实：llama_index/core/response_synthesizers/tree_summarize.py 的 TreeSummarize。
    奇数个节点自动晋级下一轮；单节点也走一次 summary 模板。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        cur = [self._content(nws) for nws in nodes]
        calls = 0
        if len(cur) == 1:
            answer = self._llm.complete(
                self._summary_template.format(context_str=cur[0])
            ).text
            calls = 1
        else:
            while len(cur) > 1:
                nxt: list[str] = []
                i = 0
                while i < len(cur):
                    if i + 1 < len(cur):
                        merged = self._llm.complete(
                            self._summary_template.format(
                                context_str=cur[i] + "\n\n" + cur[i + 1]
                            )
                        ).text
                        calls += 1
                        nxt.append(merged)
                        i += 2
                    else:
                        nxt.append(cur[i])
                        i += 1
                cur = nxt
            answer = cur[0]
        return Response(
            response=answer,
            source_nodes=nodes,
            metadata={"llm_calls": calls},
        )
```

mini 的配对合并（L235-251）：每轮把列表两两配对，对每对合并文本调一次 summary 模板；奇数个节点自动晋级下一轮（L248-250）。4 个节点在 mini 侧走 `(1,2) → 合并、(3,4) → 合并` 得到 2 段，再合并成 1 段，共 3 次调用；这正是快照第 12 行 `mini 调用次数 3` 的来源。单节点也走一次 summary 模板（L229-233）。

树合并的轮次规律：N 个节点两两配对，每轮合并约 N/2 次，轮次约为 `ceil(log2 N)`；调用次数在 mini 口径下约为 `N - 1`（每合并一段减少一个待处理项，4 节点即 3 次）。真实侧因为 repack 先把材料压成受窗口约束的块，合并树的叶节点是块而不是原始节点，调用次数由块数决定，因此不能直接套 `N - 1`。理解这条差异时，不要把「树状」当成固定二叉树，它只是一种自底向上的多轮归纳，叶子个数取决于装箱结果。

mini 侧 SimpleSummarize 与 Accumulate：

**`mini_llamaindex/synthesize.py · 第 260–307 行`（mini 内核）**

```python
class SimpleSummarize(ResponseSynthesizer):
    """全部节点拼成一段上下文，一次生成摘要。

    对应真实：llama_index/core/response_synthesizers/simple_summarize.py 的 SimpleSummarize。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        context_str = "\n\n".join(self._content(nws) for nws in nodes)
        tokens = count_tokens(context_str)
        if tokens > self._prompt_helper.max_input_size:
            # mini 版简化：真实版按 tokenizer 截断到预算内，这里按 token 列表截断
            token_list = context_str.split(" ")
            context_str = " ".join(token_list[: self._prompt_helper.max_input_size])
        answer = self._llm.complete(
            self._summary_template.format(context_str=context_str)
        ).text
        return Response(
            response=answer,
            source_nodes=nodes,
            metadata={"llm_calls": 1},
        )


class Accumulate(ResponseSynthesizer):
    """每个节点单独作答，答案按顺序拼接。

    对应真实：llama_index/core/response_synthesizers/accumulate.py 的 Accumulate。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        answers: list[str] = []
        for nws in nodes:
            answers.append(
                self._llm.complete(
                    self._text_qa_template.format(
                        query_str=query_bundle.query_str, context_str=self._content(nws)
                    )
                ).text
            )
        return Response(
            response="\n".join(answers),
            source_nodes=nodes,
            metadata={"llm_calls": len(nodes)},
        )
```

SimpleSummarize（L266-282）：全部节点 `"\n\n"` 拼成一段（L269），token 超 `max_input_size` 时按词截断（L271-274），一次 `complete`（L275-277），`llm_calls` 固定 1。Accumulate（L291-307）：每个节点单独 QA（L295-302），答案用 `"\n".join(answers)` 拼接（L304），`llm_calls = len(nodes)`。注意 mini 的拼接没有 `Response N:` 编号，快照第 24 行的 mini 回答是 `'ANSWER\nANSWER\nANSWER\nANSWER'`。

五种模式在 4 节点现场的实测对照（数字照抄快照 `demo_19`，ScriptedLLM 固定回 `ANSWER`）：

| 模式 | 真实调用 | mini 调用 | 节点→prompt 方式 | 答案收口 |
|---|---|---|---|---|
| simple_summarize | 1 | 1 | 全部拼一段，超长截断 | 单轮摘要 |
| tree_summarize | 1 | 3 | 真实先 repack 成 1 块；mini 配对两两合并 | 逐层合并摘要 |
| refine | 4 | 4 | 首节点 QA，其余带既有答案 refine | 逐段精炼后的单一答案 |
| accumulate | 4 | 4 | 每节点独立 QA | 编号并列清单 |
| compact | 1 | 1 | repack 装箱后逐箱 refine | 精炼后的单一答案 |

选型时先看上下文窗口够不够一次性塞下全部节点：够则 simple 最省；不够但节点多、需要逐步精炼则 compact；证据需要逐条罗列、供下游引用则 accumulate；多源信息需要并行归纳去重则 tree。refine 适合答案要随新材料逐步修正、且早期答案可接受被后续材料锚定的场景；它的典型风险是第一节点给出的答案会主导后续每轮 refine，若首个相关节点质量差，误差会一路传导。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_19
```

快照 `outputs/expected/demo_19_synthesis_modes.txt` 关键行（同一组 4 个节点，`ScriptedLLM` 固定回 `ANSWER`）：

1）simple_summarize：第 5-8 行，真实 1 次、mini 1 次，回答 `'ANSWER'`；断言第 33 行 `same=True`。
2）tree_summarize：第 11-14 行，真实 1 次、mini 3 次；机制差异见快照第 47 行——真实 repack 后 4 节点打成 1 块，mini 配对合并 3 次。这是本章两侧调用次数不一致的唯一项。
3）refine：第 17-20 行，真实 4 次、mini 4 次；断言第 34 行 `same=True`。
4）accumulate：第 23-26 行，真实 4 次、mini 4 次；真实答案带 `Response N:` 编号与分隔线，mini 换行直接拼接；断言第 35 行调用次数 `same=True`。
5）compact：第 29-32 行，真实 1 次、mini 1 次；mini metadata 额外记 `packs: 1`（第 32 行）；断言第 36 行 `same=True`。
6）空节点：第 39-43 行，两侧回答 `'Empty Response'`、`source_nodes` 为 0、LLM 调用 0；三条断言均 `same=True`。
7）小结：第 46 行 `7 / 7` 通过；第 47-49 行登记 tree 机制、metadata 口径、accumulate 格式三条差异。

把快照数字和机制对起来看：simple 与 compact 在这组短节点上都只调 1 次，区别在 compact 保留了逐箱 refine 的能力，只是这组数据只装出 1 箱；refine 与 accumulate 都是 4 次，但答案口径完全不同——refine 4 轮围绕同一个答案收敛，accumulate 是 4 段独立结论。tree 是两侧唯一调用次数不一致的模式，原因不是 LLM 行为不同，而是真实多了 repack 前置步骤；这也提示在真实环境观察 tree 调用次数时，要先看 repack 箱数，不能拿节点数直接套合并轮次。空节点分支在所有模式下都走基类短路，不进入子类算法，所以五种模式对空输入的行为一致。

### 五、自测题与答案

1）（机制题）为什么 refine 模式的 LLM 调用次数等于节点数，而 compact 模式等于箱数？
答：Refine 对每个节点都至少产生一次 LLM 调用：首节点 QA、其余节点 refine（mini `synthesize.py:159-173`；真实 `refine.py:196` 起）。CompactAndRefine 在装箱前先 `repack` 成箱，只对每箱调用一次（mini `synthesize.py:190-209`；真实 `compact_and_refine.py:50-59`），所以调用次数随箱数走，箱数少于节点数时调用次数少于节点数。

2）（机制题）tree_summarize 在真实侧为什么 4 个节点只调 1 次 LLM？在 mini 侧为什么是 3 次？
答：真实侧 `tree_summarize.py:86-88` 先 repack，4 个短节点被打成 1 块，L94 判 `len(text_chunks) == 1` 后直接对该块调一次 LLM。mini `synthesize.py:235-251` 没有 repack 前置，按配对两两合并：4 节点先两两合并得 2 段、再合并成 1 段，共 3 次。快照 `demo_19` 第 11-12 行为实测：真实 1、mini 3。

3）（失败现场排障）把 `response_mode` 写成 `"compact_and_refine"`，工厂直接抛 `ValueError`；检查发现节点和 LLM 都正常。问题出在哪？
答：出在模式名映射层，不是检索或 LLM 层。mini 的合法键是 `refine/compact/tree_summarize/simple_summarize/accumulate`（`synthesize.py:318-324`），真实侧对应 `ResponseMode` 枚举值（`factory.py:90-196`）；`compact_and_refine` 既不是 mini 字典键也不是真实枚举值，落到 `ValueError` 分支（mini `synthesize.py:325-326`；真实 `factory.py:197-198`）。应改为 `"compact"`。

4）（面试追问）五种合成模式在调用成本和答案口径上怎么取舍？什么场景选哪种？
答：成本从低到高大致是 simple=1 次、compact=箱数、tree=合并轮次、refine/accumulate=节点数。答案口径上：simple 把全部上下文一次性塞给模型做单轮摘要；refine 带既有答案逐段精炼，答案随节点推进但受早期答案锚定；compact 是 refine 的预算友好版；tree 适合多源并行汇总；accumulate 保留各节点的独立结论，适合需要逐条列证据的场景。面试时可补充：accumulate 的并行度在真实侧由 `use_async` 控制（`accumulate.py:169`），mini 为同步串行。

## 第 20 章 出处、引用与错误回答

### 一、本章目标与前置

1）掌握 `Response` 的三个字段：答案文本、`source_nodes`、`metadata`；理解 `source_nodes` 是判断答案有没有依据的直接证据。
2）认识真实 `CitationQueryEngine`：它如何把节点切成引用块、用引用专用模板在答案里注入 `[1]`/`[2]` 编号；明确 mini 未实现该引擎。
3）理解一个关键失败模式：检索不到节点时，合成层不会主动说「不知道」，`response` 仍是自由文本；必须用 `source_nodes` 是否为空、分数是否过低来判断答非所问。
4）用 `demo_20_citations.txt` 的现场对齐：正常查询返回 3 个来源节点、`cutoff=0.9` 截断后返回 0 个。
5）前置：第 12 章 `NodeWithScore` 与分数，第 15 章 `SimilarityPostprocessor`，第 18-19 章合成层。对应案例 `demo_20_citations.py`，组成编号 9。

这一章回答两个工程问题：一是答案凭什么说自己有据——出处信息存在哪里、怎么回溯；二是答案什么时候不可信——检索为空或分数过低时，系统各层的行为是什么、哪一层应该补拒答。理解本章的关键是把「答案文本」和「证据载体」分开：`response` 是 LLM 生成的自由文本，措辞再完整也不能自证；`source_nodes` 才是本次检索真实返回的证据集合，`metadata` 是合成过程留下的旁注。引用编号（`[1]`、`[2]`）只是把证据编号写进文本，编号到节点的映射仍然要回到 `source_nodes` 核对。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 响应对象 | Response | 合成结果封装：`response` 答案文本、`source_nodes` 来源节点列表、`metadata` 元信息；真实在 `base/response/schema.py:15`，mini 在 `synthesize.py:39`。 |
| 来源节点 | source_nodes | 支撑本次答案的 `NodeWithScore` 列表；顺序通常与检索排序一致，空列表表示本次回答没有检索依据。 |
| 元信息 | metadata | 真实为 `Optional[Dict[str, Any]]`（`schema.py:28`），合成器按 `node_id -> node.metadata` 填键（`base.py:177-182`）；mini 是裸 dict，键为 `llm_calls` / `packs` 等。 |
| 节点与分数 | NodeWithScore | `node` 节点对象加 `score` 相似度分数；`source_nodes[i].node.ref_doc_id` 可回溯到源文档。 |
| 引用查询引擎 | CitationQueryEngine | 真实类位于 `query_engine/citation_query_engine.py:158`，用 `CITATION_QA_TEMPLATE` / `CITATION_REFINE_TEMPLATE` 在答案里生成编号引用；mini 未实现。 |
| 引用块大小 | citation_chunk_size / overlap | 引用切分块长，默认 `DEFAULT_CITATION_CHUNK_SIZE = 512`（`citation_query_engine.py:154`）；另配 `citation_chunk_overlap`，默认 `DEFAULT_CITATION_CHUNK_OVERLAP = 20`（`:155`），构造参数缺省值在 `:184-185`。 |
| 相似度截断 | SimilarityPostprocessor | 后处理器，保留 `score >= similarity_cutoff` 的节点；`cutoff` 越高通过越少，极端情况下清空。 |
| 文档 id | ref_doc_id | 节点经 SOURCE 血缘指向的源文档 id；快照里以 `d_pred` / `d_harness` / `d_logi` 形式出现。 |
| 答非所问 | hallucinated / unsupported answer | 答案文本看起来完整，但 `source_nodes` 为空或分数过低，答案缺乏检索依据；合成层本身不会拦截这种情况。 |
| 查询引擎 | RetrieverQueryEngine | 检索 + 后处理链 + 合成器的标准引擎；`query()` 流程为 retrieve → apply_postprocessors → synthesize（mini `synthesize.py:356-362`）。 |

### 三、真实源码逐段讲解

先看真实 `Response` 结构：

**`llama-index-core/llama_index/core/base/response/schema.py · 第 15–42 行`（真实源码）**

```python
class Response:
    """
    Response object.

    Returned if streaming=False.

    Attributes:
        response: The response text.

    """

    response: Optional[str]
    source_nodes: List[NodeWithScore] = field(default_factory=list)
    metadata: Optional[Dict[str, Any]] = None

    def __str__(self) -> str:
        """Convert to string representation."""
        return self.response or "None"

    def get_formatted_sources(self, length: int = 100) -> str:
        """Get formatted sources text."""
        texts = []
        for source_node in self.source_nodes:
            fmt_text_chunk = truncate_text(source_node.node.get_content(), length)
            doc_id = source_node.node.node_id or "None"
            source_text = f"> Source (Doc id: {doc_id}): {fmt_text_chunk}"
            texts.append(source_text)
        return "\n\n".join(texts)
```

`response` 是可选文本；`source_nodes` 默认空列表；`metadata` 默认为 `None`（L26-28）。`get_formatted_sources`（L34-42）按 `source_nodes` 逐条生成 `> Source (Doc id: ...)` 文本，说明来源信息的载体就是 `source_nodes`，答案文本本身不携带出处。

`Response` 还有两个字段级细节值得注意：一是 `source_nodes` 保留的是 `NodeWithScore` 整体，而不是节点文本的拷贝，所以上层可以从里面取 `score`、`node.metadata`、`node.ref_doc_id`，也可以继续沿血缘链回查源文档；二是 `metadata` 与 `source_nodes` 是两条独立信息通道——metadata 回答「这次合成发生了什么」（调用了几个节点、箱子数、节点 id 映射），source_nodes 回答「这次答案依据了哪些材料」。集成时不能用 metadata 替代出处核验。另外 `response` 字段允许为空：当合成器产出结构化对象或流式响应时，文本答案可能在别的通道上，这时判断有没有依据仍只看 `source_nodes`。

真实侧 metadata 的填法在合成器基类：

**`llama-index-core/llama_index/core/response_synthesizers/base.py · 第 177–182 行`（真实源码）**

```python
    def _get_metadata_for_response(
        self,
        nodes: List[BaseNode],
    ) -> Optional[Dict[str, Any]]:
        """Get metadata for response."""
        return {node.node_id: node.metadata for node in nodes}
```

`_get_metadata_for_response` 返回 `{node.node_id: node.metadata}`（L182）。这解释了快照 `demo_20` 第 6 行真实 metadata 键是 3 个 UUID（显示为 `<UUID>`），而 mini 第 14 行的键是 `['llm_calls', 'packs']`：两侧 metadata 的语义口径不同，不能拿 metadata 键是否相同来判断答案是否一致。

`source_nodes` 里的分数要按检索器口径解释：稀疏检索（BM25/关键词）与向量检索给出的分数尺度不同，RRF 融合后又是一组归一化后的排名分；快照里的 0.5773 / 0.5047 / 0.3302 是该案例检索器输出的相对值，不代表跨场景的绝对置信度。节点顺序通常沿用检索排序，越靠前相关性越高；如果上层做了重排或后处理过滤，顺序会随处理链变化。核验出处时，先遍历 `source_nodes` 取 `node.get_content()` 与 `node.metadata`，必要时再沿节点的 SOURCE 血缘回查 `ref_doc_id`；不要假设 `source_nodes` 与原始文档段落一一对应，一个源文档可能被切成多个节点同时出现在列表里。

工程核验流程建议固化为三步：先看列表是否为空，空则直接拒答；再逐条核对节点文本与答案结论是否对应，重点检查答案中的数字、规格、日期能否在来源中找到；最后才看引用编号是否与 `source_nodes` 顺序一致。分数只作为排序参考，不单独作为采信依据。对面向部门内部的成本场景，价格、材料规格等结论一旦脱离来源节点，风险等级高于普通闲聊答案，因此出处核验在这类落地里应放在合成返回之后、答案展示之前统一拦截，而不是依赖模型自觉标注。

真实 `CitationQueryEngine` 的构造与模板装配：

**`llama-index-core/llama_index/core/query_engine/citation_query_engine.py · 第 179–231 行`（真实源码）**

```python
    def __init__(
        self,
        retriever: BaseRetriever,
        llm: Optional[LLM] = None,
        response_synthesizer: Optional[BaseSynthesizer] = None,
        citation_chunk_size: int = DEFAULT_CITATION_CHUNK_SIZE,
        citation_chunk_overlap: int = DEFAULT_CITATION_CHUNK_OVERLAP,
        text_splitter: Optional[TextSplitter] = None,
        node_postprocessors: Optional[List[BaseNodePostprocessor]] = None,
        callback_manager: Optional[CallbackManager] = None,
        metadata_mode: MetadataMode = MetadataMode.NONE,
        multimodal: bool = False,
    ) -> None:
        self.text_splitter = text_splitter or SentenceSplitter(
            chunk_size=citation_chunk_size, chunk_overlap=citation_chunk_overlap
        )
        self._citation_chunk_size = citation_chunk_size
        self._citation_chunk_overlap = citation_chunk_overlap
        self._multimodal = multimodal
        self._retriever = retriever

        callback_manager = callback_manager or Settings.callback_manager
        llm = llm or Settings.llm

        if response_synthesizer is None:
            synthesizer_kwargs: dict = {
                "llm": llm,
                "callback_manager": callback_manager,
                "text_qa_template": CITATION_QA_TEMPLATE,
                "refine_template": CITATION_REFINE_TEMPLATE,
                "response_mode": ResponseMode.COMPACT,
                "use_async": False,
                "streaming": False,
            }
            if multimodal:
                synthesizer_kwargs["chat_content_qa_template"] = (
                    CITATION_CHAT_CONTENT_QA_TEMPLATE
                )
                synthesizer_kwargs["chat_content_refine_template"] = (
                    CITATION_CHAT_CONTENT_REFINE_TEMPLATE
                )
                synthesizer_kwargs["multimodal"] = True
            self._response_synthesizer = get_response_synthesizer(**synthesizer_kwargs)
        else:
            self._response_synthesizer = response_synthesizer

        self._node_postprocessors = node_postprocessors or []
        self._metadata_mode = metadata_mode

        for node_postprocessor in self._node_postprocessors:
            node_postprocessor.callback_manager = callback_manager

        super().__init__(callback_manager=callback_manager)
```

L192-194 用 `SentenceSplitter` 按 `citation_chunk_size` / `citation_chunk_overlap` 切引用块；L203-221 在未显式传入合成器时，用 `CITATION_QA_TEMPLATE`、`CITATION_REFINE_TEMPLATE` 和 `ResponseMode.COMPACT` 构造内部合成器。引用模板把节点编号填进上下文，让 LLM 在答案里输出 `[1]`、`[2]` 这类编号；`from_args` 是对外工厂入口（`citation_query_engine.py:234` 起），接收 `index`、`llm`、`similarity_top_k` 等。mini 版简化：未实现 `CitationQueryEngine`，案例改用普通 `RetrieverQueryEngine` 对照 `source_nodes` 契约（快照第 10 行 `False`、第 11 行说明）。

引用引擎的编号机制要讲清两点：第一，节点先被切成引用块并重新编号，编号顺序与上下文呈现顺序一致，模板在每块材料前写明「这是来源 1、来源 2」，再要求模型在结论处复用同样编号；第二，编号到节点的对应关系最终仍由 `source_nodes` 给出，模型理论上可能引用了一个未出现的编号，这属于需要核验的输出风险。引用块长度用 `citation_chunk_size`、重叠用 `citation_chunk_overlap` 控制，块太长会稀释编号精度，块太短会割裂材料上下文。与普通合成器相比，引用引擎多做的是「切块编号 + 引用专用模板」，检索、合成收口的骨架仍是 compact 合成器；这也解释了它为什么复用第 19 章的 `ResponseMode.COMPACT`。

mini 侧 `Response` 与标准查询引擎：

**`mini_llamaindex/synthesize.py · 第 39–48 行`（mini 内核）**

```python
@dataclass
class Response:
    """查询结果：答案文本 + 来源节点 + 元数据。

    对应真实：llama_index/core/response/schema.py 的 Response。
    """

    response: str
    source_nodes: list[NodeWithScore] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
```

**`mini_llamaindex/synthesize.py · 第 335–362 行`（mini 内核）**

```python
class RetrieverQueryEngine:
    """检索器 + 后处理链 + 合成器的标准查询引擎。

    对应真实：llama_index/core/query_engine/retriever_query_engine.py。
    """

    def __init__(
        self,
        retriever: Any,
        response_synthesizer: Optional[ResponseSynthesizer] = None,
        node_postprocessors: Optional[list[Any]] = None,
        filters: Any = None,
    ) -> None:
        self._retriever = retriever
        self._response_synthesizer = response_synthesizer
        self._node_postprocessors = node_postprocessors or []
        self._filters = filters

    def retrieve(self, query_str: str) -> list[NodeWithScore]:
        return self._retriever.retrieve(query_str, filters=self._filters)

    def query(self, query_str: str) -> Response:
        nodes = self.retrieve(query_str)
        nodes = apply_postprocessors(nodes, self._node_postprocessors, query_str=query_str)
        synthesizer = self._response_synthesizer or get_response_synthesizer(
            llm=Settings.resolve_llm()
        )
        return synthesizer.synthesize(QueryBundle(query_str=query_str), nodes)
```

mini `Response` 是 dataclass，`metadata` 默认空 dict（L46-48）。`RetrieverQueryEngine.query`（L356-362）顺序明确：`retrieve` 取节点 → `apply_postprocessors` 跑后处理链 → `synthesize` 合成答案。后处理清空节点后，合成层收到空列表，返回 `Empty Response` 文案（见第 19 章），但不会主动生成「知识库里没有」之类的拒答文本。

标准查询引擎的三段式（检索 → 后处理 → 合成）决定了出处信息的传递链：`source_nodes` 在检索后就已确定，后处理只增删节点与分数，合成阶段一般不会改变节点集合；因此答案有没有依据，在合成收口之前其实已经由上游决定。集成时可以在引擎返回后做统一包装：把 `get_formatted_sources` 生成的来源文本附在答案后展示，`source_nodes` 为空时拦截固定话术。`Response` 不是只给最终用户看的对象，子引擎、路由与上层编排也会读取它的 `source_nodes` 做二次判断（例如路由到下一个查询引擎时参考上一轮依据），所以字段契约要保持稳定。

关于「检索不到时合成器不会说不知道」：这条失败模式要从合成层职责边界理解。合成器只负责把给定上下文交给 LLM 并收口答案；如果上游把节点清空了，它既不掌握知识库规模，也不掌握置信度，因此默认不做拒答判断。工程上判断答非所问的手段有两个：1）看 `response.source_nodes` 是否为空（快照第 18-20 行，`cutoff=0.9` 后为 0）；2）看留下来节点的 `score` 是否都低于可信阈值，结合 `ref_doc_id` 检查答案声称的事实能否在来源节点文本里找到。

把这条失败模式落到分层设计上，可信性防线应布置在三层：检索层（`similarity_top_k`、检索阈值）决定能拿到多少候选；后处理层（`SimilarityPostprocessor` 分数截断、元数据过滤）决定留下多少；合成层只做收口，不承担拒答责任。因此「检索不到就说不知道」不能指望 LLM 自觉：在上下文为空或极薄时，模型仍可能用 parametric knowledge 补全一个完整答案。工程做法通常是：`source_nodes` 为空时直接返回固定拒答话术，不走 LLM；分数普遍偏低时把答案降级为「仅参考」并展示来源；关键事实再做一次答案与来源节点的包含核验。`score` 本身没有跨索引、跨模型的绝对可比阈值，同一阈值在不同 embedding 上的分布不同，需要按自己的检索结果分布标定。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_20
```

快照 `outputs/expected/demo_20_citations.txt` 关键行：

1）真实引用引擎（`similarity_top_k=3`）：第 3-6 行，回答 `'根据来源 [1] 与 [2]，线束成本随铜价上涨。'`，`source_nodes` 数 3，来源分数与文档 id 为 `[(0.5773, 'd_pred'), (0.5047, 'd_harness'), (0.3302, 'd_logi')]`，metadata 键为 3 个 UUID。
2）mini 可用性探测：第 9 行 `是否导出 CitationQueryEngine: False`；第 11 行说明改用普通引擎；第 12-14 行 mini 回答、3 个来源节点、`metadata 键: ['llm_calls', 'packs']`；第 15 行两侧 `source_nodes` 数断言 `same=True`。
3）高相似度截断现场：第 17 行起 `SimilarityPostprocessor(similarity_cutoff=0.9)`；第 18-20 行两侧截断后 `source_nodes` 数都是 0，断言 `same=True`。
4）小结：第 24-25 行登记两条差异——mini 不生成引用编号；metadata 口径不同。

读这组现场时要区分「模型有没有被调用」和「答案有没有依据」。高截断现场两侧 `source_nodes` 为 0，按第 19 章的空节点短路，合成层不会调用 LLM，返回的是固定空回答文案；这与「检索到弱相关节点、模型被调用但答案不可信」是两种不同的风险。快照第 3-6 行的正常现场里，分数 0.5773 / 0.5047 / 0.3302 都属于同一批候选，编号引用出现在答案开头；核验时应先按 `source_nodes` 顺序核对编号，再比对答案中的数字与结论是否落在对应节点文本里。mini 侧虽然没有引用引擎，但 `source_nodes` 数量、分数与 doc id 与真实一致，说明出处契约本身是对齐的，缺的只是编号渲染这一层。

### 五、自测题与答案

1）（机制题）一个答案的出处应该看哪个字段？为什么不能只看 `response` 文本？
答：看 `Response.source_nodes`（`schema.py:27`；mini `synthesize.py:47`）。`response` 是自由文本，可能完整、肯定，但不携带出处；`source_nodes` 里的 `NodeWithScore` 记录了来源节点、分数与可回溯的 `ref_doc_id`。真实 `get_formatted_sources` 也是从 `source_nodes` 生成来源文本（`schema.py:34-42`）。

2）（机制题）真实 `CitationQueryEngine` 内部用哪个合成模式和模板？
答：未显式传入合成器时，它用 `CITATION_QA_TEMPLATE`、`CITATION_REFINE_TEMPLATE`、`ResponseMode.COMPACT` 调 `get_response_synthesizer`（`citation_query_engine.py:203-221`）；引用块由 `SentenceSplitter` 按 `citation_chunk_size=512` 默认口径切分（L184、L192-194）。

3）（失败现场排障）线上反馈「RAG 一本正经地回答了一个知识库完全没有的问题」。排查时先看哪些字段？
答：先看 `response.source_nodes` 是否为空（快照第 18-20 行：`cutoff=0.9` 后为 0）；再看剩余节点的 `score` 与 `ref_doc_id`，核对答案中的事实能否在节点文本里找到；同时检查 `SimilarityPostprocessor` 的 `similarity_cutoff` 是否过低、`similarity_top_k` 是否过大。合成层本身不会拒答（`synthesize.py:356-362` 收到空节点只回 `Empty Response` 文案），所以拒答与可信度判断必须在上游检索层或后处理层补。

4）（面试追问）真实与 mini 的 `Response.metadata` 口径不同，集成时应该怎么避免踩坑？
答：真实 metadata 以节点 `node_id` 为键、值为节点 metadata（`base.py:177-182`）；mini metadata 键是 `llm_calls`、`packs` 等合成元信息（`synthesize.py:177, 213`）。集成代码不要假设 metadata 里有某个固定键；需要合成元信息时从 `Response.metadata.get("llm_calls")` 安全取值，需要来源元信息时遍历 `source_nodes[i].node.metadata`。

## 第 21 章 记忆：ChatMemoryBuffer / Summary / Composable

### 一、本章目标与前置

1）理解 `ChatMessage` 的角色与 token 计数口径：消息占用的 token 由 `content` 词元数决定，`get(initial_token_count=...)` 要给系统提示等初始内容预留预算。
2）掌握 `ChatMemoryBuffer` 的截断策略：从最新消息往回取，装得下才保留；真实侧与 mini 侧在单条消息超预算时的处理不同。
3）掌握 `ChatSummaryMemoryBuffer`：超限时把最旧的一批消息交给 LLM 摘要成一条 system 消息；两侧在摘要前缀、保留条数、观测属性上的差异。
4）掌握 `SimpleComposableMemory`：主记忆 + 次记忆源的拼接顺序，以及 `put` 的写入范围；认识 `SimpleChatStore` 仅内存的实现边界。
5）前置：第 18 章 token 预算口径。对应案例 `demo_21_memory.py`，组成编号 10。

记忆层解决的是多轮对话里「上一轮说过什么」的问题：每调一次 LLM，记忆都要被读出来拼进消息序列；预算有限时，旧消息要么被截断、要么被摘要。这一章先建立三条链路：消息是什么（`ChatMessage`）、消息怎么按 token 预算留在内存里（缓冲/摘要两类）、多份记忆怎么组合（主记忆 + 次记忆）。记忆与第 18 章的 prompt 预算是同一套 token 口径：消息占用词元越多，留给本轮上下文和回答的空间越小，所以截断策略本质是在「历史完整性」与「上下文容量」之间取舍。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 对话消息 | ChatMessage | 角色 `role`（`system/user/assistant/tool`）加内容 `content`；mini 为 dataclass（`llms.py`），真实在 `base/llms/types.py`。 |
| 记忆缓冲 | ChatMemoryBuffer | 按 token 预算保留最近对话；`token_limit` 默认真实 3000、mini 3000（`chat_memory_buffer.py:16`；mini `memory.py:60`）。 |
| 初始 token 数 | initial_token_count | 调 `get()` 时已占用的 token（如 system 提示），预算为 `token_limit - initial_token_count`。 |
| 截断条数 | last_truncated | mini 暴露的属性，最近一次 `get()` 丢掉的旧消息条数（`memory.py:116-119`）；真实缓冲不暴露这个属性。 |
| 摘要缓冲 | ChatSummaryMemoryBuffer | 超限消息交给 LLM 摘要成一条 system 消息；`token_limit` 默认真实 2000、mini 600（`chat_summary_memory_buffer.py:19`；mini `memory.py:141`）。 |
| 摘要观测标志 | included_summary | mini 属性，本轮是否产出了摘要消息（`memory.py:146`）；真实缓冲不暴露该标志。 |
| 可组合记忆 | SimpleComposableMemory | 一个主记忆加若干次记忆源；读取时次记忆在前、主记忆在后（真实 `simple_composable_memory.py:14`；mini `memory.py:190`）。 |
| 次记忆源 | secondary_memory_sources | 长期/外部记忆来源列表；真实读取时格式化成一条 system 消息，mini 直接拼消息列表。 |
| 对话存储 | SimpleChatStore | 进程内 dict 对话存储，按 key 存消息列表；真实另有 SQL/Redis 后端，mini 仅内存（mini `memory.py:218`）。 |
| 摘要消息 | summary message | 摘要缓冲产出的 system 消息；mini 内容带 `"Summary: "` 前缀（`memory.py:174`），真实内容为 LLM 原始输出（`chat_summary_memory_buffer.py:292-295`）。 |

### 三、真实源码逐段讲解

消息结构上，`ChatMessage` 至少含 `role` 与 `content`：角色区分 system、user、assistant、tool，内容是本轮文本。token 计数由 LLM 的 tokenizer 决定（真实走 `Settings.llm.metadata` 对应的分词口径，mini 用词列表近似计数）；记忆 `get()` 时统计的是消息序列里每条内容的词元之和，再加上调用方预留的 `initial_token_count`。角色顺序不是自由排列：消息序列通常以 system 开头，user 与 assistant 交替；缓冲在截断时要保证留下的序列不出现「首条是 assistant」这种模型读不懂的开头，这也是下面配对规则存在的原因。

真实 `ChatMemoryBuffer.get` 的截断循环：

**`llama-index-core/llama_index/core/memory/chat_memory_buffer.py · 第 114–153 行`（真实源码）**

```python
    def get(
        self, input: Optional[str] = None, initial_token_count: int = 0, **kwargs: Any
    ) -> List[ChatMessage]:
        """Get chat history."""
        chat_history = self.get_all()

        if initial_token_count > self.token_limit:
            raise ValueError("Initial token count exceeds token limit")

        message_count = len(chat_history)

        cur_messages = chat_history[-message_count:]
        token_count = self._token_count_for_messages(cur_messages) + initial_token_count

        while token_count > self.token_limit and message_count > 1:
            message_count -= 1
            while message_count > 1 and chat_history[-message_count].role in (
                MessageRole.TOOL,
                MessageRole.ASSISTANT,
            ):
                # we cannot have an assistant message at the start of the chat history
                # if after removal of the first, we have an assistant message,
                # we need to remove the assistant message too
                #
                # all tool messages should be preceded by an assistant message
                # if we remove a tool message, we need to remove the assistant message too
                message_count -= 1

            cur_messages = chat_history[-message_count:]
            token_count = (
                self._token_count_for_messages(cur_messages) + initial_token_count
            )

        # catch one message longer than token limit, return the most recent message
        # this allows the LLM to raise an error about the message being too long,
        # rather than having a silent/less obvious failure mode
        if token_count > self.token_limit or message_count <= 0:
            return chat_history[-1:]

        return chat_history[-message_count:]
```

L118 取全部历史；L120-121 若 `initial_token_count` 本身超 `token_limit` 直接抛 `ValueError`。`get(input, initial_token_count=...)` 的 `input` 是可选的本轮消息字符串，缓冲筛选本身不直接消费它，主要留给子类与上下文链路使用。L128-145 从最新消息开始往回数，`token_count > token_limit` 就减少一条；L130-140 是角色配对守卫：回退过程中如果新的队首是 `TOOL` 或 `ASSISTANT`，要连带再删一条——工具消息必须前置一条 assistant 消息、历史首条也不能是孤立 assistant，所以删掉 assistant 时要连带删它对应的 tool/assistant。L150-151 是单条超预算的兜底：只剩一条仍超限时返回最新一条原样，把「消息太长」的报错留给下游 LLM，不在缓冲层静默截断。摘要缓冲有对称的角色守卫 `_handle_assistant_and_tool_messages`（`chat_summary_memory_buffer.py:323-340`），保证拆分出的保留序列同样不以 assistant/tool 开头。mini 版简化：最新一条超预算时把内容截断到预算内，并暴露 `last_truncated`。

截断方向必须记住：缓冲是「保新不保旧」，从最新一条往回装，装不进预算的旧消息被丢弃，而不是丢掉最新消息。配对规则保证语义完整：user 提问与 assistant 回答成对出现，如果删掉一条 assistant，它对应的 tool 消息或上一条 assistant 也要一并删，避免留下孤立的助手发言。两种兜底路径要区分清楚：`initial_token_count > token_limit` 时真实侧在 `chat_memory_buffer.py:120-121` 抛 `ValueError`；mini 构造器与 `get` 都不做初始预算校验，负预算直接进入截断保留分支，不抛异常。单条历史消息超预算时，真实返回最新一条原样、不做内容截断，把过长问题留给 LLM 侧处理，mini 则把该条内容截断到预算内并记录丢弃情况。`token_limit` 本身要求 ≥1，低于 1 在真实侧同样抛参数错误。

真实摘要缓冲 `get`：

**`llama-index-core/llama_index/core/memory/chat_summary_memory_buffer.py · 第 167–199 行`（真实源码）**

```python
    def get(
        self, input: Optional[str] = None, initial_token_count: int = 0, **kwargs: Any
    ) -> List[ChatMessage]:
        """Get chat history."""
        chat_history = self.get_all()
        if len(chat_history) == 0:
            return []

        # Give the user the choice whether to count the system prompt or not
        if self.count_initial_tokens:
            if initial_token_count > self.token_limit:
                raise ValueError("Initial token count exceeds token limit")
            self._token_count = initial_token_count

        (
            chat_history_full_text,
            chat_history_to_be_summarized,
        ) = self._split_messages_summary_or_full_text(chat_history)

        if self.llm is None or len(chat_history_to_be_summarized) == 0:
            # Simply remove the message that don't fit the buffer anymore
            updated_history = chat_history_full_text
        else:
            updated_history = [
                self._summarize_oldest_chat_history(chat_history_to_be_summarized),
                *chat_history_full_text,
            ]

        self.reset()
        self._token_count = 0
        self.set(updated_history)

        return updated_history
```

L181-184 先把历史分成「保留全文」和「待摘要」两批；L186-188 没有 LLM 或没有待摘要消息时只保留全文部分；L190-193 有摘要批次时，产出一条摘要消息并排在全文消息前面。`reset()` 再把更新后的历史写回存储（L195-197）。拆分规则在 `_split_messages_summary_or_full_text`（L234-260）：从最新往回装，装不进预算的消息进入摘要批次；`_handle_assistant_and_tool_messages`（L323-340）保证首条不是 assistant/tool。

摘要缓冲与普通缓冲的取舍在于信息形态：普通缓冲丢弃旧消息后，旧轮次的细节彻底消失；摘要缓冲把旧批次压缩成一段背景文字，保留话题脉络而丢掉措辞细节。摘要消息自身也占 token，因此摘要之后还要回退最旧的保留消息，直到整条序列装得下。摘要由 LLM 生成，模板要求保留关键结论、决定与待办；没有 LLM 可调用时，缓冲退化为只保留全文部分。mini 与真实在观测口径上的差异是：mini 用 `included_summary` 标志本轮是否产出摘要、`last_summarized` 记录被摘要的消息；真实缓冲把这些信息藏在内部状态里，不对外暴露同名属性。快照第 12-17 行两侧保留条数不同，正是摘要前缀与回退口径不同导致，不代表截断方向或角色顺序有差异。

真实可组合记忆的格式化与读取：

**`llama-index-core/llama_index/core/memory/simple_composable_memory.py · 第 86–128 行`（真实源码）**

```python
    def _compose_message_histories(
        self, input: Optional[str] = None, **kwargs: Any
    ) -> List[ChatMessage]:
        """Get chat history."""
        # get from primary
        messages = self.primary_memory.get(input=input, **kwargs)

        # get from secondary
        # TODO: remove any repeated messages in secondary and primary memory
        secondary_histories = []
        for mem in self.secondary_memory_sources:
            secondary_history = mem.get(input, **kwargs)
            secondary_history = [m for m in secondary_history if m not in messages]

            if len(secondary_history) > 0:
                secondary_histories.append(secondary_history)

        # format secondary memory
        if len(secondary_histories) > 0:
            single_secondary_memory_str = self._format_secondary_messages(
                secondary_histories
            )

            # add single_secondary_memory_str to chat_history
            if len(messages) > 0 and messages[0].role == MessageRole.SYSTEM:
                assert messages[0].content is not None
                system_message = messages[0].content.split(
                    DEFAULT_INTRO_HISTORY_MESSAGE
                )[0]
                messages[0] = ChatMessage(
                    content=system_message.strip() + single_secondary_memory_str,
                    role=MessageRole.SYSTEM,
                )
            else:
                messages.insert(
                    0,
                    ChatMessage(
                        content="You are a helpful assistant."
                        + single_secondary_memory_str,
                        role=MessageRole.SYSTEM,
                    ),
                )
        return messages
```

L91 先取主记忆；L95-101 逐个取次记忆并去掉与主记忆重复的消息；L104-107 把所有次记忆交给 `_format_secondary_messages` 拼成一段字符串。L110-118：若主记忆首条是 system，把次记忆文本追加进该 system 消息；否则 L120-127 在头部插一条 system 消息。格式化函数 `_format_secondary_messages`（L63-80）用 intro 模板「Below are a set of relevant dialogues retrieved from potentially several memory sources:」、每个源的 `=====Relevant messages from memory source N=====` 与 outro 包裹，消息行格式为 `\tUSER: 次记忆消息`。

真实 `put` 的写入范围：

**`llama-index-core/llama_index/core/memory/simple_composable_memory.py · 第 138–142 行`（真实源码）**

```python
    def put(self, message: ChatMessage) -> None:
        """Put chat history."""
        self.primary_memory.put(message)
        for mem in self.secondary_memory_sources:
            mem.put(message)
```

真实 `put` 先写主记忆（L140），再遍历所有次记忆源逐个 `put`（L141-142）。mini 版简化：`put` 只写主记忆（`memory.py:202-204`），次记忆源只在读取时参与拼接。

可组合记忆的读法要分清「谁在前」：真实先把次记忆内容聚合成一段背景文本，按 system 消息的位置并入序列，再接主记忆的最近对话；mini 直接把次记忆消息列表拼在主记忆消息之前。真实还做了去重：次记忆与主记忆重复的消息不重复呈现。写入范围的差异影响长期记忆架构：真实认为当前对话应同步更新到各次记忆源，mini 把次记忆当作只读的外部上下文，长期记忆更新要另走链路。`SimpleChatStore` 是记忆背后的持久化抽象：真实可接 SQL、Redis 等后端把消息落到进程外，mini 用进程内 dict，会话结束即丢失；记忆缓冲本身只负责筛选，消息落在哪里由所接的 store 决定。

mini 侧 `ChatMemoryBuffer`：

**`mini_llamaindex/memory.py · 第 50–99 行`（mini 内核）**

```python
class ChatMemoryBuffer:
    """按 token 预算保留最近对话的内存记忆缓冲。

    真实对应：``llama_index.core.memory.chat_memory_buffer.ChatMemoryBuffer``。

    Args:
        token_limit: 本轮记忆允许占用的词元上限。
        chat_history: 初始对话消息列表（``ChatMessage``）。
    """

    def __init__(self, token_limit: int = 3000, chat_history: Optional[list[ChatMessage]] = None) -> None:
        self.token_limit = token_limit
        self._messages: list[ChatMessage] = list(chat_history or [])
        self._last_truncated = 0

    # ── 写入 ──────────────────────────────────────────────────────

    def put(self, message: ChatMessage) -> None:
        """追加一条消息。"""
        self._messages.append(message)

    def put_messages(self, messages: list[ChatMessage]) -> None:
        """批量追加消息。"""
        self._messages.extend(messages)

    # ── 读取 ──────────────────────────────────────────────────────

    def get(self, initial_token_count: int = 0) -> list[ChatMessage]:
        """从最新一条往回取，直到占用词元超过 ``token_limit - initial_token_count``。

        返回结果保持原始时间顺序；``last_truncated`` 记录本次被丢弃的旧消息条数。
        """
        budget = self.token_limit - initial_token_count
        kept_rev: list[ChatMessage] = []
        used = 0
        dropped = 0
        for message in reversed(self._messages):
            tokens = _content_tokens(message)
            if used + tokens <= budget:
                kept_rev.append(message)
                used += tokens
            elif not kept_rev and tokens > budget:
                # 最新一条就超预算：保留它，但把内容截断到能装下（mini 版简化）。
                kept_rev.append(
                    ChatMessage(role=message.role, content=_truncate_content(message.content, budget))
                )
            else:
                dropped += 1
        self._last_truncated = dropped
        return list(reversed(kept_rev))
```

mini `token_limit` 默认 3000（L60）；`get`（L77-99）预算为 `token_limit - initial_token_count`（L82），反向遍历历史：装得下就保留（L88-90），最新一条就超预算时保留截断后的内容（L91-95），其余超预算消息记为 `dropped`（L97），`last_truncated` 记录丢弃条数（L98）。返回时还原时间顺序（L99）。

mini 侧 `ChatSummaryMemoryBuffer`：

**`mini_llamaindex/memory.py · 第 135–184 行`（mini 内核）**

```python
class ChatSummaryMemoryBuffer(ChatMemoryBuffer):
    """超限时把最旧的一批消息摘要成一条 system 消息的记忆缓冲。

    真实对应：``llama_index.core.memory.summary_memory_buffer.ChatSummaryMemoryBuffer``。
    """

    def __init__(self, llm: Any, token_limit: int = 600, chat_history: Optional[list[ChatMessage]] = None,
                 **kwargs: Any) -> None:
        super().__init__(token_limit=token_limit, chat_history=chat_history)
        self._llm = llm
        self.last_summarized: list[ChatMessage] = []
        self.included_summary: bool = False

    def get(self, initial_token_count: int = 0) -> list[ChatMessage]:
        """超预算时摘要最旧消息，返回 [摘要消息] + 最新若干条消息。"""
        budget = self.token_limit - initial_token_count
        kept_rev: list[ChatMessage] = []
        used = 0
        dropped_rev: list[ChatMessage] = []
        for message in reversed(self._messages):
            tokens = _content_tokens(message)
            if used + tokens <= budget:
                kept_rev.append(message)
                used += tokens
            else:
                dropped_rev.append(message)

        kept = list(reversed(kept_rev))
        summarized_old = list(reversed(dropped_rev))

        if not summarized_old:
            self.last_summarized = []
            self.included_summary = False
            return kept

        # 用摘要模板把最旧的一批消息压成一条 system 消息。
        chat_history_text = "\n".join(f"{m.role}: {m.content}" for m in summarized_old)
        prompt = CHAT_SUMMARY_TEMPLATE.format(chat_history=chat_history_text)
        summary_text = self._llm.complete(prompt).text.strip()
        summary_message = ChatMessage(role="system", content=f"Summary: {summary_text}")

        # 摘要消息自身也占 token：从最旧的保留消息起回退，直到摘要 + 保留消息装得下预算。
        summary_tokens = _content_tokens(summary_message)
        while kept and summary_tokens + used > budget:
            oldest = kept.pop(0)
            used -= _content_tokens(oldest)

        self.last_summarized = summarized_old
        self.included_summary = True
        return [summary_message] + kept
```

mini 拆分逻辑与真实同构：反向遍历，装得进预算的进 `kept`，装不进的进 `dropped_rev`（L154-160）。有待摘要消息时，用 `CHAT_SUMMARY_TEMPLATE` 调 LLM（L171-173），摘要消息内容前缀 `"Summary: "`（L174）；摘要消息自身也占 token，L177-180 从最旧的保留消息起回退直到装得下。`included_summary` 标志在 L146 初始化、L183 置真；`last_summarized` 记录被摘要的消息列表（L145）。mini 版简化：摘要结果只在本轮 `get()` 内有效，不缓存历史摘要、不落盘。

mini 侧 `SimpleComposableMemory`：

**`mini_llamaindex/memory.py · 第 190–212 行`（mini 内核）**

```python
class SimpleComposableMemory:
    """主记忆 + 若干次要记忆源的组合记忆。

    真实对应：``llama_index.core.memory.composable_memory.SimpleComposableMemory``。
    读取时次要记忆源排在前，主记忆排在后。
    """

    def __init__(self, primary_memory: ChatMemoryBuffer,
                 secondary_memory_sources: Optional[list[ChatMemoryBuffer]] = None) -> None:
        self.primary_memory = primary_memory
        self.secondary_memory_sources = list(secondary_memory_sources or [])

    def put(self, message: ChatMessage) -> None:
        """写入主记忆。"""
        self.primary_memory.put(message)

    def get(self, initial_token_count: int = 0) -> list[ChatMessage]:
        """拼接全部次要记忆消息（在前）+ 主记忆消息（在后）。"""
        messages: list[ChatMessage] = []
        for source in self.secondary_memory_sources:
            messages.extend(source.get(initial_token_count))
        messages.extend(self.primary_memory.get(initial_token_count))
        return messages
```

mini `get`（L206-212）先逐个取次记忆消息、extend 到列表前，再 extend 主记忆消息；不做 system 消息格式化，也不去重。`SimpleChatStore`（`memory.py:218-234`）是 dict 后端，`add_message` / `get_messages` / `delete_messages` 三个操作，无持久化。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_21
```

快照 `outputs/expected/demo_21_memory.txt` 关键行：

1）`ChatMemoryBuffer(token_limit=12)`：共写入 6 条消息（`第一轮用户`、`第一轮助手`、`第二轮用户`、`第二轮助手`、`第三轮用户`、`第三轮助手`）。第 3-5 行真实侧保留 2 条：`[('user', '第三轮用户'), ('assistant', '第三轮助手')]`，不暴露 `last_truncated`；第 6-9 行 mini 侧同样保留 2 条，`last_truncated: 4`（即丢弃 4 条旧消息）；第 9 行条数断言 `same=True`。
2）`ChatSummaryMemoryBuffer(token_limit=12)`：第 12-14 行真实侧输出 2 条：`[('system', '对话摘要：成本讨论'), ('user', '长对话用户三')]`，不暴露 `included_summary`；第 15-17 行 mini 侧只输出 1 条：`[('system', 'Summary: 对话摘要：成本讨论')]`，`included_summary: True`；第 18 行首条角色断言 `same=True`。
3）`SimpleComposableMemory`：第 21 行真实侧把次记忆格式化成一条 system 消息（含 intro/outro 模板与 `USER: 次记忆消息`），后接主记忆；第 22 行 mini 侧为 `[('user', '次记忆消息'), ('user', '主记忆消息')]`；第 23 行两侧都同时包含主/次内容，`same=True`。
4）小结：第 27-29 行登记三条差异——摘要保留条数与前缀、可组合记忆拼接方式、`put` 写入范围。

读这组现场时，`token_limit=12` 是刻意压到极小的预算，目的是让截断在少量消息内可见，不能把快照里的保留条数当成生产默认值。普通缓冲现场两侧都保留第三轮的 user/assistant 两条，说明「保新不保旧、成对保留」的截断方向一致；`last_truncated=4` 只是 mini 额外报告的丢弃计数。摘要缓冲现场要区分摘要本身和被保留的全文：真实输出里一条 system 摘要加一条最新 user，mini 输出里只剩 system 摘要，差异来自摘要前缀长度与摘要消息自身占预算后的回退口径，不是摘要触发条件不同。可组合现场的观察重点是消息来源：真实背景集中在一条 system 文本里，mini 是两条 user 消息并列，模型读到的内容集合相同，但消息角色形态不同。

### 五、自测题与答案

1）（机制题）`ChatMemoryBuffer.get` 的预算是怎么算的？`initial_token_count` 留的是哪部分内容？
答：预算为 `token_limit - initial_token_count`（mini `memory.py:82`；真实 `chat_memory_buffer.py:126` 把初始 token 计入 `token_count`）。`initial_token_count` 一般是 system 提示 / prefix messages 的 token 占用，真实 `SimpleChatEngine.chat` 会统计 prefix messages 词元后传入（`simple.py:82-95`）。真实侧 `initial_token_count > token_limit` 时抛 `ValueError`（`chat_memory_buffer.py:120-121`）。

2）（机制题）摘要缓冲产出的摘要消息放在消息序列的什么位置？为什么？
答：放在最前面，排在保留下来的全文消息之前（真实 `chat_summary_memory_buffer.py:190-193`；mini `memory.py:184` 返回 `[summary_message] + kept`）。位置在前，是因为 system/摘要消息承担「历史背景」角色，模型先读到背景再读最近几轮全文。

3）（失败现场排障）多轮对话到第三轮就开始遗忘前两轮细节，检查发现记忆缓冲 `token_limit` 设得很小。判断哪些消息被丢、丢了多少，应该看哪个字段？
答：mini 看 `last_truncated`（`memory.py:116-119`，快照 `demo_21` 第 9 行为 `4`），它记录最近一次 `get()` 丢弃的旧消息条数；真实 `ChatMemoryBuffer` 不暴露这个属性，只能对比 `get_all()` 与 `get()` 的差集。若是摘要缓冲，再看 mini 的 `included_summary` 与 `last_summarized`（`memory.py:145-146`）确认哪些消息已被压成摘要。调整方向：增大 `token_limit`，或改用摘要缓冲把旧消息压缩。

4）（面试追问）真实 `SimpleComposableMemory.put` 同时写主记忆和次记忆源，mini 只写主记忆，这个取舍在长期记忆架构上意味着什么？
答：真实把次记忆源当作可被当前对话更新的长期记忆（`simple_composable_memory.py:138-142`），主/次都写入；mini 的次记忆是只读外部上下文（`memory.py:202-204`），当前对话只进主记忆。工程取舍：真实适合「短期会话 + 个人画像长期记忆」联动的场景；只读次记忆更简单、隔离性更好，但要更新长期记忆必须另走写入链路。面试时可结合快照第 29 行三条差异说明：真实格式化 system 消息、mini 直接拼接列表。

## 第 22 章 ChatEngine 家族

### 一、本章目标与前置

1）掌握 `BaseChatEngine` 的契约：`chat`、`stream_chat`、`reset` 与 `chat_history` 属性；区分真实的异步/流式多轨道与 mini 的同步单轮实现。
2）逐一理解三个常用引擎：`SimpleChatEngine` 纯对话、`CondenseQuestionChatEngine` 先压成独立问题再查、`ContextChatEngine` 先检索再拼 system 上下文；认识真实存在而 mini 未实现的 `CondensePlusContextChatEngine`。
3）对齐两轮对话的 LLM 调用次数与 `source_nodes`：Simple 两轮累计 2 次、历史 4 条；Condense 第一轮 1 次、第二轮累计 3 次；Context 两轮各 2 个来源节点、累计调用 1→2 次。
4）认识旧 `ChatMode` 字符串入口及其与引擎类的对应关系。
5）前置：第 21 章记忆，第 18-19 章合成器，第 12 章检索器。对应案例 `demo_22_chat_engines.py`，组成编号 10。

ChatEngine 是在「记忆 + LLM」基础上是否挂检索的编排层：查询引擎（QueryEngine）是一问一答的无状态链路，对话引擎（ChatEngine）则自带记忆，把多轮历史纳入每一轮请求。各引擎的差别可以归纳为两点：一轮请求里走不走检索、如果走检索，是先把追问压成独立问题再查，还是直接用本轮消息查。理解这一章要把引擎的调用序列拆开：哪一步读记忆、哪一步检索、哪一步压缩问题、哪一步合成答案，每一步对应一次 LLM 调用或一次检索动作；快照里的调用次数就是按这条序列数出来的。

还要注意引擎与 QueryEngine 的复用关系：对话引擎内部通常持有一个查询引擎或检索器，第 18-20 章讲过的合成模式、出处节点契约在对话引擎里继续生效；本章新增的只是「记忆 + 编排顺序」这一层。记忆负责把历史带进序列，引擎决定历史与检索上下文以什么顺序、什么形态进入消息，最终再交给同一个 LLM 对话接口。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 对话引擎基类 | BaseChatEngine | 抽象契约，真实在 `chat_engine/types.py:383`；抽象方法 `chat`、`stream_chat`、`achat`、`astream_chat` 与 `chat_history` 属性；mini 基类在 `chat_engine.py:25`。 |
| 纯对话引擎 | SimpleChatEngine | 不检索知识库，system + 记忆 + 本轮消息送 LLM；真实 `simple.py:17`，mini `chat_engine.py:37`。 |
| 问题压缩引擎 | CondenseQuestionChatEngine | 先用记忆把追问压成独立问题，再交给 query engine；真实 `condense_question.py:51`，mini `chat_engine.py:64`。 |
| 上下文引擎 | ContextChatEngine | 先用本轮消息检索节点，拼进 system prompt 再让 LLM 作答；真实 `context.py:56`，mini `chat_engine.py:98`。 |
| 压缩加上下文 | CondensePlusContextChatEngine | 先压缩独立问题、再按问题检索上下文、再送 LLM；真实 `condense_plus_context.py:83`，mini 未实现；本案例快照未实测该引擎（`demo_22` 现场只有 Simple/Condense/Context）。 |
| 对话模式 | ChatMode | 旧枚举入口，值 `simple/condense_question/context/condense_plus_context/react/openai`（`types.py:444-489`）；mini 不做字符串入口。 |
| 压缩问题 | condensed_question | Condense 引擎产出的独立问题；真实 `AgentChatResponse` 不暴露该字段，mini 写入 `metadata["condensed_question"]`。 |
| 对话历史 | chat_history | 引擎记忆中的全部消息；真实经 `chat_history` 属性返回（`simple.py:217-220`），mini 经 `memory.get_all()` 读取。 |
| 系统提示 | system_prompt | 引擎消息序列首条 system 消息；默认 `"You are a helpful assistant."`（mini `chat_engine.py:44, 105`）。 |
| 响应来源 | source_nodes | Context 引擎返回的检索节点；快照中每轮 2 个（`demo_22` 第 31-34 行）。 |

### 三、真实源码逐段讲解

真实 `BaseChatEngine` 契约：

**`llama-index-core/llama_index/core/chat_engine/types.py · 第 383–412 行`（真实源码）**

```python
class BaseChatEngine(DispatcherSpanMixin, ABC):
    """Base Chat Engine."""

    @abstractmethod
    def reset(self) -> None:
        """Reset conversation state."""

    @abstractmethod
    def chat(
        self, message: str, chat_history: Optional[List[ChatMessage]] = None
    ) -> AGENT_CHAT_RESPONSE_TYPE:
        """Main chat interface."""

    @abstractmethod
    def stream_chat(
        self, message: str, chat_history: Optional[List[ChatMessage]] = None
    ) -> StreamingAgentChatResponse:
        """Stream chat interface."""

    @abstractmethod
    async def achat(
        self, message: str, chat_history: Optional[List[ChatMessage]] = None
    ) -> AGENT_CHAT_RESPONSE_TYPE:
        """Async version of main chat interface."""

    @abstractmethod
    async def astream_chat(
        self, message: str, chat_history: Optional[List[ChatMessage]] = None
    ) -> StreamingAgentChatResponse:
        """Async version of main chat interface."""
```

L387 抽象 `reset`；L391-394 抽象 `chat`，返回 `AGENT_CHAT_RESPONSE_TYPE`（`AgentChatResponse` 或流式包装）；L397-400 `stream_chat`；L403-412 异步双轨 `achat` / `astream_chat`。基类还提供 `chat_repl` / `streaming_chat_repl` 交互循环（L414-436）。mini 版简化：基类只留 `chat` 与 `reset`（`chat_engine.py:28-34`），不提供流式与异步轨道。

契约层面有四条行为约定：`chat` 处理一轮完整请求并返回响应对象；`stream_chat` 同一轮但答案以生成器流出；`achat` / `astream_chat` 是对应的协程版本；`reset` 清空记忆，使下一轮对话视为全新会话。`chat_history` 是引擎对外暴露的历史视图，上层可以读取当前会话已积累的消息。真实侧把同步、流式、异步三组接口在抽象层同时声明，子类按需实现；mini 只保留最常用的同步 `chat`。`AgentChatResponse` 在真实侧是结构化响应：除答案文本外还带 `chat_history`、`sources`（来源节点）与元信息；mini 用轻量 dataclass `Response` 对齐同样的三个槽位，字段语义保持一致。

真实 `ChatMode` 枚举：

**`llama-index-core/llama_index/core/chat_engine/types.py · 第 444–473 行`（真实源码）**

```python
class ChatMode(str, Enum):
    """Chat Engine Modes."""

    SIMPLE = "simple"
    """Corresponds to `SimpleChatEngine`.

    Chat with LLM, without making use of a knowledge base.
    """

    CONDENSE_QUESTION = "condense_question"
    """Corresponds to `CondenseQuestionChatEngine`.

    First generate a standalone question from conversation context and last message,
    then query the query engine for a response.
    """

    CONTEXT = "context"
    """Corresponds to `ContextChatEngine`.

    First retrieve text from the index using the user's message, then use the context
    in the system prompt to generate a response.
    """

    CONDENSE_PLUS_CONTEXT = "condense_plus_context"
    """Corresponds to `CondensePlusContextChatEngine`.

    First condense a conversation and latest user message to a standalone question.
    Then build a context for the standalone question from a retriever,
    Then pass the context along with prompt and user message to LLM to generate a response.
    """
```

`SIMPLE`、`CONDENSE_QUESTION`、`CONTEXT`、`CONDENSE_PLUS_CONTEXT` 四个值分别对应四个引擎；`REACT`、`OPENAI` 已标注 Deprecated/unsupported（L475-489）。这是旧版 `index.as_chat_engine(chat_mode=...)` 的字符串入口；锁定源码里引擎实例化主要走各引擎的 `from_defaults`，mini 不保留这个字符串入口。

四个检索/对话形态的选型对照：

| 引擎 | 是否检索 | 一轮内 LLM 动作 | 适用形态 |
|---|---|---|---|
| SimpleChatEngine | 否 | 读记忆 → 直接对话 | 无知识库的纯多轮助手 |
| CondenseQuestionChatEngine | 是（经压缩问题） | 压缩问题 → query engine 查询 | 追问多、实体指代需消解的会话 |
| ContextChatEngine | 是（本轮消息直查） | 检索 → 上下文拼进 system → 作答 | 每轮都需要最新知识库上下文 |
| CondensePlusContextChatEngine | 是（压缩后检索） | 压缩 → 检索 → 内部 CompactAndRefine 合成 | 多轮追问与每轮检索都要的企业会话；本案例快照未实测 |

旧字符串入口的价值是兼容历史调用：传 `chat_mode="simple"` 等枚举名，工厂内部映射到对应引擎类。新代码直接实例化引擎或走 `from_defaults`，不必依赖字符串名；mini 没有这层工厂，构造时直接选定引擎类。

真实 `SimpleChatEngine.chat`：

**`llama-index-core/llama_index/core/chat_engine/simple.py · 第 75–105 行`（真实源码）**

```python
    def chat(
        self, message: str, chat_history: Optional[List[ChatMessage]] = None
    ) -> AgentChatResponse:
        if chat_history is not None:
            self._memory.set(chat_history)
        self._memory.put(ChatMessage(content=message, role="user"))

        if hasattr(self._memory, "tokenizer_fn"):
            initial_token_count = len(
                self._memory.tokenizer_fn(
                    " ".join(
                        [
                            (m.content or "")
                            for m in self._prefix_messages
                            if isinstance(m.content, str)
                        ]
                    )
                )
            )
        else:
            initial_token_count = 0

        all_messages = self._prefix_messages + self._memory.get(
            initial_token_count=initial_token_count
        )

        chat_response = self._llm.chat(all_messages)
        ai_message = chat_response.message
        self._memory.put(ai_message)

        return AgentChatResponse(response=str(chat_response.message.content))
```

L80 先把本轮 user 消息写入记忆；L82-95 统计 prefix messages 作为 `initial_token_count`；L97-99 拼出 `prefix_messages + memory.get(...)`；L101 调 `llm.chat`；L103 把回复消息写入记忆；L105 返回 `AgentChatResponse`。注意真实引擎返回的是 `AgentChatResponse`（带 `chat_history` / `sources` 结构），mini 返回轻量 `Response(response, source_nodes, metadata)`。

Simple 引擎的调用序列里没有检索动作：`system_prompt` 作为前缀，记忆提供历史，本轮 user 消息作为最新输入，三者组成消息序列送 LLM。它的 `source_nodes` 永远为空——本轮答案没有检索依据，只依赖模型参数知识与历史对话。写回记忆的时机要注意：本轮 user 在请求前先入记忆，assistant 回复在响应后入记忆；若 LLM 调用失败，user 消息可能已经留在记忆里，这是无检索引擎在错误恢复上要考虑的细节。`initial_token_count` 统计的是 system 前缀消息的 token，避免前缀占用把记忆预算挤爆，口径与第 21 章普通缓冲一致。

真实 Condense 引擎的压缩方法：

**`llama-index-core/llama_index/core/chat_engine/condense_question.py · 第 117–134 行`（真实源码）**

```python
    def _condense_question(
        self, chat_history: List[ChatMessage], last_message: str
    ) -> str:
        """
        Generate standalone question from conversation context and last message.
        """
        if not chat_history:
            # Keep the question as is if there's no conversation context.
            return last_message

        chat_history_str = messages_to_history_str(chat_history)
        logger.debug(chat_history_str)

        return self._llm.predict(
            self._condense_question_prompt,
            question=last_message,
            chat_history=chat_history_str,
        )
```

`_condense_question`：记忆为空时直接返回原问题（L123-125）；否则把历史转成字符串，用压缩模板调 LLM 生成独立问题（L127-134）。`chat` 主流程（`condense_question.py:177-216`）：取历史 → 压缩问题 → `query_engine.query(condensed_question)`（L200）→ user/assistant 写入记忆 → 返回 `AgentChatResponse`，压缩问题只留在内部日志链路，不在返回对象上暴露字段。

压缩步骤解决的是指代消解：第二轮用户说「那它多少钱」，历史里的实体是上一轮的「线束」，直接拿这句话去检索会匹配不到。压缩模板要求模型结合历史把追问改写成脱离上下文也能理解的独立问句，再交给下游 query engine。压缩调用只在历史非空时发生：第一轮没有历史，直接用原问题，省掉一次调用。压缩问题本身是一个中间产物，不是给用户看的答案；真实侧它进入内部日志与可观测链路，mini 为便于排查把它写进 `metadata["condensed_question"]`。Condense 把检索与对话解耦：压缩结果交给标准查询引擎，答案收口、出处节点都沿用第 18-20 章的合成契约。

mini 侧基类、Simple 与 Condense：

**`mini_llamaindex/chat_engine.py · 第 25–61 行`（mini 内核）**

```python
class BaseChatEngine:
    """对话引擎契约（真实：``chat_engine/types.py`` 的 BaseChatEngine）。"""

    def chat(self, message: str) -> Response:
        """进行一轮对话，返回 ``Response``。子类必须覆盖。"""
        raise NotImplementedError

    def reset(self) -> None:
        """清空对话历史。默认空实现。"""
        return None


class SimpleChatEngine(BaseChatEngine):
    """纯对话引擎：不检索外部知识，只把 system + 历史 + 本轮消息送给 LLM。

    真实对应：``llama_index.core.chat_engine.simple.SimpleChatEngine``。
    """

    def __init__(self, llm: LLM, memory: Optional[ChatMemoryBuffer] = None,
                 system_prompt: str = "You are a helpful assistant.") -> None:
        self.llm = llm
        self.memory = memory or ChatMemoryBuffer()
        self.system_prompt = system_prompt

    def chat(self, message: str) -> Response:
        messages = [ChatMessage(role="system", content=self.system_prompt)]
        messages.extend(self.memory.get())
        messages.append(ChatMessage(role="user", content=message))

        response = self.llm.chat(messages)
        self.memory.put(ChatMessage(role="user", content=message))
        self.memory.put(ChatMessage(role="assistant", content=response.message.content))
        return Response(response=response.message.content, source_nodes=[],
                        metadata={"system_prompt": self.system_prompt})

    def reset(self) -> None:
        self.memory.reset()
```

**`mini_llamaindex/chat_engine.py · 第 64–95 行`（mini 内核）**

```python
class CondenseQuestionChatEngine(BaseChatEngine):
    """先把多轮对话压成独立问题，再交给查询引擎回答。

    真实对应：``llama_index.core.chat_engine.condense_question.CondenseQuestionChatEngine``。
    """

    def __init__(self, query_engine: Any, memory: ChatMemoryBuffer, llm: LLM,
                 condense_prompt: Optional[str] = None) -> None:
        self.query_engine = query_engine
        self.memory = memory
        self.llm = llm
        self.condense_prompt = condense_prompt or CONDENSE_QUESTION_TEMPLATE

    def chat(self, message: str) -> Response:
        history = self.memory.get()
        if history:
            history_text = "\n".join(f"{m.role}: {m.content}" for m in history)
            standalone = self.llm.complete(
                self.condense_prompt.format(chat_history=history_text, question=message)
            ).text.strip()
        else:
            # 记忆为空时跳过 condense，直接用原问题（真实行为一致）。
            standalone = message

        response = self.query_engine.query(standalone)
        response.metadata["condensed_question"] = standalone
        self.memory.put(ChatMessage(role="user", content=message))
        self.memory.put(ChatMessage(role="assistant", content=response.response))
        return response

    def reset(self) -> None:
        self.memory.reset()
```

mini `SimpleChatEngine`（L49-58）：`[system] + memory.get() + [user]` 送 `llm.chat`，回复后 user/assistant 都进记忆，`source_nodes` 为空。mini `CondenseQuestionChatEngine`（L77-92）：记忆为空跳过压缩（L85-86）；压缩问题写入 `response.metadata["condensed_question"]`（L89），这是与真实的观测口径差异——真实 `AgentChatResponse` 没有这个字段。

mini 侧 Context 引擎：

**`mini_llamaindex/chat_engine.py · 第 98–135 行`（mini 内核）**

```python
class ContextChatEngine(BaseChatEngine):
    """先检索上下文，再把检索节点拼进 system prompt 的对话引擎。

    真实对应：``llama_index.core.chat_engine.context.ContextChatEngine``。
    """

    def __init__(self, retriever: Any, llm: LLM, memory: Optional[ChatMemoryBuffer] = None,
                 system_prompt: str = "You are a helpful assistant.",
                 node_postprocessors: Optional[list[Any]] = None,
                 context_template: Optional[str] = None) -> None:
        self.retriever = retriever
        self.llm = llm
        self.memory = memory or ChatMemoryBuffer()
        self.system_prompt = system_prompt
        self.node_postprocessors = list(node_postprocessors or [])
        self.context_template = context_template

    def chat(self, message: str) -> Response:
        nodes = self.retriever.retrieve(message)
        for postprocessor in self.node_postprocessors:
            nodes = postprocessor.postprocess_nodes(nodes, message)

        context_lines = [f"[{i + 1}] {node.node.text}" for i, node in enumerate(nodes)]
        context_text = "\n".join(context_lines)
        if self.context_template is not None:
            system_content = self.context_template.format(context_str=context_text)
        else:
            system_content = f"{self.system_prompt}\n\nContext:\n{context_text}"

        messages = [ChatMessage(role="system", content=system_content)]
        messages.extend(self.memory.get())
        messages.append(ChatMessage(role="user", content=message))

        response = self.llm.chat(messages)
        self.memory.put(ChatMessage(role="user", content=message))
        self.memory.put(ChatMessage(role="assistant", content=response.message.content))
        return Response(response=response.message.content, source_nodes=nodes,
                        metadata={"system_prompt": system_content})
```

mini `ContextChatEngine.chat`（L116-135）：先 `retriever.retrieve(message)` 取节点（L116），跑后处理链（L117-118）；节点编号成 `[i+1] text` 上下文行（L120）；无自定义模板时 system 内容为 `system_prompt + "\n\nContext:\n" + context_text`（L125）；消息序列 `[system] + memory.get() + [user]` 送 LLM（L127-131），返回时 `source_nodes=nodes`（L134）。真实 Context 引擎的差别在 L160-199：内部构造一个 CompactAndRefine 合成器来产出答案，节点同样经 `synthesize`；返回对象 `AgentChatResponse` 的 `source_nodes=nodes`（`context.py:228-239`）。

Context 引擎与 Condense 的分工在于检索用的查询语句：Context 直接用本轮 user 消息去检索，不先做压缩；适合每轮问题本身已经相对完整、且每轮都要拉最新材料的场景。检索节点先编号呈现，再连同 system 提示组成上下文，模型在回答时被要求基于这些材料作答。它的 `source_nodes` 就是本轮检索到的节点，出处契约与第 20 章一致。与 CondensePlusContext 相比，Context 少了压缩环节，因此追问中的指代会直接进入检索，匹配质量依赖本轮文本本身；这也是组合引擎把两步都做上的原因。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_22
```

快照 `outputs/expected/demo_22_chat_engines.txt` 关键行（两轮对话）：

1）SimpleChatEngine：第 3-7 行真实侧第一轮回答 `'助手回答'`、累计 1 次调用，第二轮回答同上、累计 2 次，历史消息 4 条；第 8-12 行 mini 侧同样：第一轮 1 次、第二轮累计 2 次、历史 4 条；第 13-14 行两条断言 `same=True`。历史 4 条 = 两轮的 user + assistant 各两条。
2）CondenseQuestionChatEngine：第 17-21 行真实侧第一轮累计 1 次、第二轮累计 3 次，不暴露 `condensed_question` 字段；第 22-26 行 mini 侧第一轮 1 次、第二轮累计 3 次，`condensed_question: 独立问题：铜价如何影响线束成本`；第 27-28 行两条断言 `same=True`。第二轮新增 2 次：1 次压缩 LLM 调用 + query engine 内部 1 次合成调用，加上第一轮的 1 次，累计 3；第一轮记忆为空跳过压缩。
3）ContextChatEngine：第 31-32 行真实侧第一轮回答 / 2 个 source_nodes / 累计 1 次，第二轮 / 2 个 / 累计 2 次；第 33-34 行 mini 侧同口径；第 35-36 行两条断言 `same=True`。
4）小结：第 39 行 `6 / 6` 通过；第 40-42 行登记三条差异——压缩问题暴露方式、响应结构（真实 `AgentChatResponse` vs mini `Response`）、真实支持流式/chat_mode/CondensePlusContext 而 mini 只实现同步 `chat()`。

对照三组现场时，调用次数要按序列拆解而不是按引擎名记忆。Simple 每轮只发一次对话请求，两轮累计 2 次，历史增长到 4 条。Condense 第二轮多一次压缩调用，之后 query engine 内部再做一次合成，所以累计 3 次；第一轮无历史，压缩被跳过，仍是 1 次。Context 每轮先检索再由内部合成器作答，快照口径下累计 1→2 次，每轮带 2 个来源节点。三组现场的历史条数与 `source_nodes` 数量两侧一致，差异只在响应对象结构和中间产物的暴露方式。选型排障时先判断：问题是否依赖历史指代（需要压缩）、每轮是否必须拉新材料（需要检索），两者都成立再考虑真实侧的 CondensePlusContext。

### 五、自测题与答案

1）（机制题）Condense 引擎第二轮为什么比 Simple 多一次 LLM 调用？
答：Condense 在第二轮先把追问与历史压成独立问题，这次压缩本身是一次 LLM 调用（真实 `condense_question.py:130-134`；mini `chat_engine.py:81-83`），之后再走 query engine 合成。快照 `demo_22` 第 20、25 行：第二轮累计 3 次；Simple 第二轮累计 2 次（第 6、11 行）。第一轮记忆为空时跳过压缩，两侧第一轮都是 1 次（第 18、23 行）。

2）（机制题）ContextChatEngine 的上下文是拼在 system 消息还是 user 消息里？节点编号格式是什么？
答：拼在 system 消息里。mini 无自定义模板时为 `system_prompt + "\n\nContext:\n" + context_text`（`chat_engine.py:125`），上下文行为 `[1] {text}`、`[2] {text}` 编号（L120）；真实 Context 引擎把检索节点交给内部 CompactAndRefine 合成器，system/上下文由可插拔 `context_template` 拼装（`context.py:81-89, 173-187`）。

3）（失败现场排障）用户第二轮问「那它多少钱」，引擎答非所问；检查发现用的是 SimpleChatEngine。问题出在哪、怎么换引擎？
答：Simple 引擎不检索知识库（`simple.py:17-23`；mini `chat_engine.py:37-41`），它只能看到对话历史，无法把「它」映射回上一轮的实体。追问消解需要 CondenseQuestionChatEngine 先压缩独立问题（`condense_question.py:117-134`）；需要每轮都带最新检索上下文则用 ContextChatEngine（`context.py:56`）。两者都需要先有 query engine 或 retriever 作为依赖。

4）（面试追问）CondensePlusContextChatEngine 在真实侧解决什么问题？为什么 mini 先不实现？
答：它把 Condense 与 Context 串起来：`_run_c3` 先压缩出独立问题（`condense_plus_context.py:268`，`skip_condense` 或历史为空时跳过压缩，L179-180），再按独立问题 `_get_nodes` 检索（L274），内部构造一个 `CompactAndRefine` 合成器（L227-254）产出答案（L328）。注意三点：压缩出的独立问题只进日志/`verbose` 输出（L269-271），不写回记忆，记忆里写入的是原始 user 消息与 assistant 回复（L330-335）；该引擎在 `demo_22` 快照里没有实测现场，两轮调用次数（压缩 1 次 + 检索合成 1 次）是按源码序列推断、未由快照数字背书。mini 未实现的原因是零依赖裁剪：它依赖 Condense 的压缩模板、Context 的上下文模板与内部合成器三者联动，mini 当前只保留同步 `chat()` 单轮链路（`memory.py` / `chat_engine.py` 文件头注释，快照第 42 行）。选型上 Condense 适合问题指代消解、Context 适合每轮强检索，组合引擎适合两者都要的企业知识库场景。

# 第五篇 工具、代理与工作流（组成 11）

前四篇走完了「检索—合成—对话」的单条链路：一条问题进来，检索节点、合成答案、记忆回填。从本篇开始，框架向上长出两层：一层是**工具（Tool）**，把函数、查询引擎、检索器统一包装成 LLM 可以调用的动作；另一层是**代理（Agent）与工作流（Workflow）**，把「LLM 出决策 → 调工具 → 回填结果 → 再决策」的循环，以及多个代理之间的交接，交给事件引擎去编排。本篇对应 RAG 十二组成中的组成 11（Tools & Agents），第 26 章同时触及组成 12 的工作流引擎。

阅读顺序上，第 23 章先把工具契约钉死（元数据、参数 schema、调用输出），第 24、25 章分别讲两种代理循环：基于纯文本协议的 ReAct 与基于结构化 tool_calls 的 FunctionAgent；第 26 章下沉到代理脚下的 Workflow 引擎（Event / Step / Context）；第 27 章再讲多代理编排与 handoff。两条轨道继续对齐：真实侧 `llama-index-core 0.14.27`，mini 侧 `mini_llamaindex`；案例依次为 `demo_23_tools.py` 到 `demo_27_multi_agent.py`，快照在 `outputs/expected/` 同名 `.txt`。

## 第 23 章 Tool 契约：FunctionTool / QueryEngineTool / RetrieverTool

### 一、本章目标与前置

1）说清工具的三段式契约：**元数据（ToolMetadata）→ 参数 schema → 调用输出（ToolOutput）**，以及 LLM 在选工具时实际读的是哪几个字段。工具是代理层与 RAG 组件之间的统一接口：无论底层是一个 Python 函数、一个查询引擎还是一个检索器，代理拿到的都是同一个 `call(**kwargs) -> ToolOutput` 形态。
2）看懂 `FunctionTool.from_defaults` 如何从一个普通 Python 函数的签名、类型注解、docstring 反推出 pydantic 参数模型，而不是让使用者手写 schema；理解同步函数、异步函数、带工作流上下文参数的函数在包装层分别怎么落地。
3）掌握两种「把 RAG 组件包成工具」的包装：`QueryEngineTool`（包查询引擎，给自然语言答案）与 `RetrieverTool`（包检索器，给节点集合），以及两者在入参解析、后处理链路上的差别。
4）区分真实侧的分发入口 `tools.calling.call_tool(tool, arguments)` 与 mini 侧直接的 `tool.call(**kwargs)`；理解分发层为什么要在「单参位置调用」与「kwargs 调用」之间做探测和回退，以及工具异常为什么要收成错误输出而不是炸掉主循环。
5）前置：第 12 章的 `BaseRetriever`、第 22 章的 ChatEngine；本章案例 `demos/demo_23_tools.py`，快照 `outputs/expected/demo_23_tools.txt`，对应组成 11 的工具层。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 工具元数据 | ToolMetadata | `tools/types.py:24` 的 dataclass，字段 `description: str`、`name: Optional[str] = None`、`fn_schema: Optional[Type[BaseModel]] = DefaultToolFnSchema`、`return_direct: bool = False`。 |
| 工具输出 | ToolOutput | `tools/types.py:106` 的 pydantic 模型，字段 `blocks`、`tool_name`、`raw_input: Dict[str, Any]`、`raw_output: Any`、`is_error: bool = False`，私有属性 `_exception: Optional[Exception]`。 |
| 函数工具 | FunctionTool | `tools/function_tool.py:71`，继承 `AsyncBaseTool`，包装同步或异步 Python 函数，支持 callback、partial_params 与 Context 参数注入。 |
| 查询引擎工具 | QueryEngineTool | `tools/query_engine.py:17`，把 `BaseQueryEngine.query` 包成单参工具，默认名 `query_engine_tool`，带 `resolve_input_errors` 入参容错。 |
| 检索器工具 | RetrieverTool | `tools/retriever_tool.py:26`，把 `BaseRetriever.retrieve` 包成工具，可挂一串 `node_postprocessors` 后处理链。 |
| 工具选择 | ToolSelection | `llms/llm.py:70`，字段 `tool_id: str`、`tool_name: str`、`tool_kwargs: Dict[str, Any]`，是 Function Calling 链路里「LLM 选了哪个工具、带什么参数」的载体。 |
| 调用分发 | call_tool | `tools/calling.py:27`，接收 `tool` 与参数字典，按「单参数/多参数」决定按位置还是按 kwargs 调用，异常收成 `is_error=True` 的 ToolOutput。 |
| 返回直达 | return_direct | `ToolMetadata.return_direct` 字段；为真时工具输出直接作为代理最终回答，不再回到 LLM 二次加工。 |

### 三、真实源码逐段讲解

真实工具层集中在 `llama_index/core/tools/`：`types.py` 定契约，`function_tool.py` 包函数，`query_engine.py` / `retriever_tool.py` 包 RAG 组件，`calling.py` 负责分发。mini 对应 `mini_llamaindex/tools.py`（136 行），契约同名但字段更薄、能力裁剪到最小闭环。

第一段看真实 `ToolMetadata`。LLM 在拼装 function calling 请求时，要把工具的名字、说明、参数表序列化给模型；`ToolMetadata` 就是这份描述的容器。注意它的默认参数模型 `DefaultToolFnSchema` 只有一个 `input: str` 字段（`types.py:17-20`）——这是给「只接受一个自由文本输入」的工具兜底的：包装查询引擎、检索器这类单参工具时，可以不显式提供 schema。

**`llama-index-core/llama_index/core/tools/types.py · 第 23–46 行`（真实源码）**

```python
@dataclass
class ToolMetadata:
    description: str
    name: Optional[str] = None
    fn_schema: Optional[Type[BaseModel]] = DefaultToolFnSchema
    return_direct: bool = False

    def get_parameters_dict(self) -> dict:
        if self.fn_schema is None:
            parameters = {
                "type": "object",
                "properties": {
                    "input": {"title": "input query string", "type": "string"},
                },
                "required": ["input"],
            }
        else:
            parameters = self.fn_schema.model_json_schema()
            parameters = {
                k: v
                for k, v in parameters.items()
                if k in ["type", "properties", "required", "definitions", "$defs"]
            }
        return parameters
```

`get_parameters_dict`（第 30–46 行）把 `fn_schema` 这个 pydantic 模型转成 OpenAI 风格 JSON schema：`fn_schema` 为 `None` 时退化为单字段 `input` 字符串，否则取 `model_json_schema()` 并只保留 `type/properties/required/definitions/$defs` 这几个键。`fn_schema_str` 属性（第 48–54 行）把它序列化成 JSON 字符串，供 ReAct 提示词里展示「Tool Args」。`get_name`（第 56–60 行）在 `name is None` 时抛 `ValueError`，也就是说工具名不是可选的——只是可以由 `from_defaults` 从函数名自动补上。

`to_openai_tool`（第 89–103 行）在序列化前还检查描述长度：`description` 超过 1024 字符直接抛 `ValueError`，这是平台侧 function description 的硬约束，框架提前替你挡掉。`_sanitize_name`（第 62–72 行）把工具名里不符合 `^[a-zA-Z0-9_-]+$` 的字符替换成下划线，pydantic 泛型名里的方括号这类字符都会被清洗。`return_direct` 是一条编排语义开关：为真时工具输出直达最终回答，代理循环不再把观察值送回 LLM。

第二段看真实 `ToolOutput`。工具调用不是「返回一个字符串」就结束：框架需要保留原始入参、原始返回、异常与错误标记，供上层回填观察值、落日志、判断是否重试。

**`llama-index-core/llama_index/core/tools/types.py · 第 106–144 行`（真实源码）**

```python
class ToolOutput(BaseModel):
    """Tool output."""

    blocks: List[ContentBlock]
    tool_name: str
    raw_input: Dict[str, Any]
    raw_output: Any
    is_error: bool = False

    _exception: Optional[Exception] = PrivateAttr(default=None)

    def __init__(
        self,
        tool_name: str,
        content: Optional[str] = None,
        blocks: Optional[List[ContentBlock]] = None,
        raw_input: Optional[Dict[str, Any]] = None,
        raw_output: Optional[Any] = None,
        is_error: bool = False,
        exception: Optional[Exception] = None,
    ):
        if content and blocks:
            raise ValueError("Cannot provide both content and blocks.")
        if content:
            blocks = [TextBlock(text=content)]
        elif blocks:
            pass
        else:
            blocks = []

        super().__init__(
            tool_name=tool_name,
            blocks=blocks,
            raw_input=raw_input,
            raw_output=raw_output,
            is_error=is_error,
        )

        self._exception = exception
```

`ToolOutput` 内部用 `blocks: List[ContentBlock]` 承载富文本（`TextBlock`/`ImageBlock`/`AudioBlock` 等），`content` 是一个派生属性：把所有 `TextBlock.text` 用换行拼起来（第 146–151 行）。构造器里 `content` 与 `blocks` 二选一，同时给会抛 `ValueError`（第 127–128 行）；两者都不给时 `blocks` 为空列表（第 133–134 行）。错误路径上，`raw_input` 保存调用时的 `args/kwargs`，`is_error` 标记是否失败，`_exception` 用 `PrivateAttr` 挂原始异常——序列化时私有属性不进模型，不会被带到下游。`content` 还是可写属性（第 153–156 行），callback 可以覆盖默认内容。这些字段在 mini 里全部被裁掉，mini 只留 `content/tool_name/raw_output`。

第三段看 `FunctionTool.from_defaults` 如何从函数签名造 schema。使用者给一个普通函数，框架扫它的类型注解、默认值、docstring，抽掉 `self` 与 `Context` 参数，交给 `create_schema_from_function` 生成 pydantic 模型。

**`llama-index-core/llama_index/core/tools/function_tool.py · 第 171–211 行`（真实源码）**

```python
    @classmethod
    def from_defaults(
        cls,
        fn: Optional[Callable[..., Any]] = None,
        name: Optional[str] = None,
        description: Optional[str] = None,
        return_direct: bool = False,
        fn_schema: Optional[Type[BaseModel]] = None,
        async_fn: Optional[AsyncCallable] = None,
        tool_metadata: Optional[ToolMetadata] = None,
        callback: Optional[Callable[[Any], Any]] = None,
        async_callback: Optional[AsyncCallable] = None,
        partial_params: Optional[Dict[str, Any]] = None,
    ) -> "FunctionTool":
        partial_params = partial_params or {}

        if tool_metadata is None:
            fn_to_parse = fn or async_fn
            assert fn_to_parse is not None, "fn must be provided"
            name = name or fn_to_parse.__name__
            docstring = fn_to_parse.__doc__ or ""

            # Get function signature
            fn_sig = inspect.signature(fn_to_parse)
            fn_params = set(fn_sig.parameters.keys())

            # 1. Extract docstring param descriptions
            param_docs, unknown_params = cls.extract_param_docs(docstring, fn_params)

            # 2. Filter context and self in a single pass
            ctx_param_name = None
            has_self = False
            filtered_params = []
            for param in fn_sig.parameters.values():
                if _is_context_param(param.annotation):
                    ctx_param_name = param.name
                    continue
                if param.name == "self":
                    has_self = True
                    continue
                filtered_params.append(param)
```

第 190–191 行：`name` 缺省取函数名，描述缺省取 docstring。第 198 行 `extract_param_docs` 从 docstring 里抽 `:param` / Google 风格 / `@param` 三种注释当参数说明，抽不到的参数名记为 `unknown_params` 忽略。第 204–211 行过滤掉 `Context` 类型参数（工作流上下文不进 schema，运行期由框架注入）与 `self`。第 214–220 行把 FieldInfo 默认值剥成 `empty`，并剔除 `partial_params` 里预绑定的参数；第 227 行缺省描述是 `f"{name}{fn_sig}\n"` 拼接 docstring。第 242 行 `create_schema_from_function` 才真正生成 pydantic `fn_schema`——这就是快照里能读到 `fn_schema.model_fields.keys()` 的来源：schema 是一个真实的 pydantic 模型实例，参数类型、默认值、描述都挂在模型字段上。

包装层对同步/异步函数做了双轨处理（`function_tool.py:47-64`）：异步函数用 `async_to_sync` 包出同步版，同步函数用 `sync_to_async` 丢到线程池跑异步版；`requires_context`（第 110–121 行）扫描签名里的 Context 注解，记下上下文参数名。`call`（第 335–372 行）合并字段默认值、partial_params、调用 kwargs，调 `_fn`，再由 `_parse_tool_output` 把 `BaseNode`/`Document`/`ContentBlock`/普通值分别转成 blocks；callback 若返回 `ToolOutput` 则整体覆盖，返回字符串则覆盖 content。`acall` 是同一条异步轨道。

工具抽象基类的契约也要钉清。`BaseTool`（`types.py:168`）声明两个抽象成员：`metadata` 抽象属性与 `__call__` 抽象方法；`AsyncBaseTool`（第 229 行）在其上补 `call` 与 `acall` 两个抽象方法，`__call__` 默认委托给 `call`。只实现了同步 `call` 的工具可以被 `adapt_to_async_tool`（第 272 行）包成 `AsyncBaseTool`：`BaseToolAsyncAdapter`（第 253 行）的 `acall` 用 `asyncio.to_thread` 把同步调用丢到线程池，这就是「同步工具怎么被异步链路复用」的标准路径。序列化桥接上，`to_openai_function`（第 74–87 行）已标注 `@deprecated`，被 `to_openai_tool`（第 89–103 行）取代；两者差别只在返回外壳：旧版直接给 `name/description/parameters`，新版包成 `{"type": "function", "function": {...}}`。`ToolOutput` 的 `content` 是可写属性（第 153–156 行，setter 把 blocks 重置为单条 TextBlock），`_exception` 是 `PrivateAttr`（第 115 行），不进 pydantic 模型序列化，对外只通过只读属性 `exception`（第 158–161 行）读出。

第四段看真实分发函数 `call_tool`。代理层拿到 `ToolSelection.tool_name` 与 `tool_kwargs` 后，不直接 `tool(**kwargs)`，而是经过这一层：它要判断这个工具是「单参函数」还是「kwargs 函数」，并把异常转成错误输出而不是炸掉主循环。

**`llama-index-core/llama_index/core/tools/calling.py · 第 27–45 行`（真实源码）**

```python
def call_tool(tool: BaseTool, arguments: dict) -> ToolOutput:
    """Call a tool with arguments."""
    try:
        if (
            len(tool.metadata.get_parameters_dict()["properties"]) == 1
            and len(arguments) == 1
        ):
            single_arg = arguments[next(iter(arguments))]
            if isinstance(tool, FunctionTool):
                if _function_tool_accepts_kwargs(tool, arguments):
                    return tool(**arguments)
                return tool(single_arg)
            try:
                return tool(single_arg)
            except Exception:
                # some tools will REQUIRE kwargs, so try it
                return tool(**arguments)
        else:
            return tool(**arguments)
```

第 30–33 行：当 schema 的 properties 只有一个参数、且传入参数也只有一个时，先尝试按 kwargs 调用；`_function_tool_accepts_kwargs` 用 `inspect.signature.bind_partial` 探测函数是否接受这些 kwargs（第 13–24 行），探测失败退化成单参数位置调用。非 FunctionTool 的单参工具（`QueryEngineTool`/`RetrieverTool`）先按位置调，失败再回退 kwargs（第 39–43 行）。第 46–54 行：任何异常都收成 `ToolOutput(is_error=True, exception=e)`，content 写 `"Encountered error: " + str(e)`，代理循环据此回填一条失败观察值而不是终止。`acall_tool`（第 57–85 行）是异步镜像，先 `adapt_to_async_tool` 适配再走同样的探测回退；`call_tool_with_selection`（第 88–108 行）按工具名建字典、按 `ToolSelection` 取工具调用，verbose 时打印调用与输出。

两种 RAG 包装工具的差异值得单独记。`QueryEngineTool._get_query_str`（`query_engine.py:101-113`）依次接受：位置参数第一个、`input` 关键字参数、`resolve_input_errors=True` 时把整个 kwargs 拼成字符串；都没有且 `resolve_input_errors=False` 时抛 `ValueError`。`RetrieverTool.call`（`retriever_tool.py:76-99`）把位置参数与 kwargs 拼成 `k is v` 形式的查询串，先跑检索再依次过 `node_postprocessors`，输出节点 `get_content(MetadataMode.LLM)` 的拼接文本。前者给答案、后者给证据节点，描述里必须写清适用场景。

mini 侧的对应实现如下。`ToolMetadata` 用 dataclass，参数 schema 是一个普通 dict，没有 pydantic 模型；`ToolOutput` 只留三个字段。

**`mini_llamaindex/tools.py · 第 21–45 行`（mini 内核）**

```python
@dataclass
class ToolMetadata:
    """工具元数据（对齐 ``tools/types.py`` 的 ToolMetadata）。"""

    name: str
    description: str
    parameters: dict = field(default_factory=dict)


@dataclass
class ToolOutput:
    """工具调用输出（对齐 ``tools/types.py`` 的 ToolOutput）。"""

    content: str
    tool_name: str
    raw_output: Any = None


class BaseTool:
    """工具抽象基类（对齐 ``tools/types.py`` 的 BaseTool）。"""

    metadata: ToolMetadata

    def call(self, *args: Any, **kwargs: Any) -> ToolOutput:
        raise NotImplementedError
```

mini 的 `FunctionTool` 从 `inspect.signature` 生成简版 schema：每个参数类型一律记为 `"string"`，不读类型注解，也不做 pydantic 校验；缺省名取 `fn.__name__`，缺省描述取 docstring 第一行。

**`mini_llamaindex/tools.py · 第 56–93 行`（mini 内核）**

```python
def _schema_from_signature(fn: Callable) -> dict:
    """从函数签名生成简版参数 schema（mini 版简化：类型一律记为 string）。"""
    sig = inspect.signature(fn)
    properties: dict[str, dict] = {}
    required: list[str] = []
    for param_name, param in sig.parameters.items():
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
            continue
        properties[param_name] = {"type": "string"}
        if param.default is inspect.Parameter.empty:
            required.append(param_name)
    return {"type": "object", "properties": properties, "required": required}


class FunctionTool(BaseTool):
    """包装普通 Python 函数的工具（对齐 ``tools/function_tool.py``）。"""

    def __init__(self, fn: Callable, metadata: ToolMetadata) -> None:
        self.fn = fn
        self.metadata = metadata

    @classmethod
    def from_defaults(cls, fn: Callable, name: Optional[str] = None,
                       description: Optional[str] = None) -> "FunctionTool":
        """按函数名与 docstring 缺省填元数据，签名生成参数 schema。"""
        tool_name = name or fn.__name__
        docstring = (fn.__doc__ or "").strip()
        tool_description = description or (docstring.split("\n")[0] if docstring else "")
        metadata = ToolMetadata(
            name=tool_name,
            description=tool_description,
            parameters=_schema_from_signature(fn),
        )
        return cls(fn=fn, metadata=metadata)

    def call(self, **kwargs: Any) -> ToolOutput:
        raw_output = self.fn(**kwargs)
        return ToolOutput(content=str(raw_output), tool_name=self.metadata.name, raw_output=raw_output)
```

`QueryEngineTool.call` 把 `query_engine.query(query).response` 写进 content；`RetrieverTool.call` 把检索到的节点文本按 `[i] node.text` 编号拼接。mini 没有独立的 `call_tool` 分发模块，等价路径就是代理层直接 `tool.call(**kwargs)`；也不支持 async 函数、callback、partial_params 与 Context 注入。

**`mini_llamaindex/tools.py · 第 96–136 行`（mini 内核）**

```python
class QueryEngineTool(BaseTool):
    """包装查询引擎的工具（对齐 ``tools/query_engine_tool.py``）。"""

    def __init__(self, query_engine: Any, metadata: ToolMetadata) -> None:
        self._query_engine = query_engine
        self.metadata = metadata

    @classmethod
    def from_defaults(cls, query_engine: Any, name: str, description: str) -> "QueryEngineTool":
        metadata = ToolMetadata(name=name, description=description)
        return cls(query_engine=query_engine, metadata=metadata)

    @property
    def query_engine(self) -> Any:
        return self._query_engine

    def call(self, query: str) -> ToolOutput:
        response = self._query_engine.query(query)
        return ToolOutput(content=response.response, tool_name=self.metadata.name, raw_output=response)


class RetrieverTool(BaseTool):
    """包装检索器的工具（对齐 ``tools/retriever_tool.py``）。"""

    def __init__(self, retriever: Any, metadata: ToolMetadata) -> None:
        self._retriever = retriever
        self.metadata = metadata

    @classmethod
    def from_defaults(cls, retriever: Any, name: str, description: str) -> "RetrieverTool":
        metadata = ToolMetadata(name=name, description=description)
        return cls(retriever=retriever, metadata=metadata)

    @property
    def retriever(self) -> Any:
        return self._retriever

    def call(self, query: str) -> ToolOutput:
        nodes = self._retriever.retrieve(query)
        content = "\n\n".join(f"[{i + 1}] {node.node.text}" for i, node in enumerate(nodes))
        return ToolOutput(content=content, tool_name=self.metadata.name, raw_output=nodes)
```

关于「工具描述决定 LLM 选不选你」：无论 ReAct 还是 FunctionCalling，提示词里列出的工具清单由 `metadata.name` 与 `metadata.description` 拼成，模型依据描述判断「这个问题该不该用这个工具」。描述写得含糊、缺少适用场景，模型就不会选；真实侧还有 1024 字符上限。schema 的作用是在模型选中之后，约束参数怎么填，而不是决定选不选。反过来，名字里带非法字符、描述为空，会在序列化或取名字阶段就报错，模型根本看不到这个工具。

从工程选型角度再补一层取舍。真实侧 `FunctionTool` 之所以同时支持 sync 与 async，是因为 RAG 全链路在 Workflow 里都是异步的：同步函数被 `sync_to_async` 丢到线程池，避免阻塞事件循环；异步函数原样保留。`requires_context` 让工具在调用时拿到工作流上下文（读写 store、写事件流），这类参数不进 schema、不暴露给模型，属于「框架注入」而不是「模型填写」。`partial_params` 是预绑定参数：构造工具时先把一部分固定参数写死（比如指定某个文档集合），模型只填剩余参数，适合把同一个底层函数包装成多个场景工具。`_parse_tool_output` 把返回值归一化：节点、文档、ContentBlock 转成对应 block，普通字符串包成 TextBlock，`raw_output` 始终保留原始返回，供日志与回灌使用。

`QueryEngineTool` 与 `RetrieverTool` 的入参容错口径不同：前者 `resolve_input_errors=True` 时，模型传进来的杂散参数会被拼成查询串，而不是因为参数名对不上就报错；后者把检索结果再过一遍 `node_postprocessors` 链（重排序、过滤等），最终输出的是节点文本而不是合成答案。把哪种包成工具，取决于这一轮需要模型拿到「结论」还是「证据」：需要结论用 QueryEngineTool，需要模型基于证据继续推理用 RetrieverTool。失败路径上，真实分发层把工具内部异常收成 `is_error=True` 的 ToolOutput，观察值是错误描述而不是栈回溯，代理循环可以据此换工具或向用户说明；mini 不做这层封装，函数异常会顺着 `call` 直接抛到调用方。

### 四、动手验证

命令：`python demos\demo_23_tools.py`（解释器不可导入 `llama_index` 时，`_support.py` 会自动切到 `.venv\Scripts\python.exe`）。

真实侧（快照第 2–13 行）：`FunctionTool.from_defaults(fn=price_of, name="price_of", description="查零件单价")` 之后，`metadata.name` 为 `price_of`，`metadata.description` 为「查零件单价」；`fn_schema.model_fields.keys()` 排序后为 `['item']`（第 5 行）；`tool.call(item="线束")` 的 `content` 为 `线束: 单价 12.5 元`，`tool_name` 为 `price_of`，`raw_input` 为 `{'args': (), 'kwargs': {'item': '线束'}}`（第 6–8 行）；`QueryEngineTool` 调用返回脚本化离线回答（第 9 行）；`RetrieverTool` 取前 30 字展示（第 10–12 行）；`call_tool(r_tool, {"item": "线束"})` 分发结果与直接调用一致（第 13 行）。

mini 侧（快照第 15–24 行）：`metadata.name/description` 与真实一致；`metadata.parameters` 字典的 properties 键同样为 `['item']`（第 18 行）；`ToolOutput.raw_output` 就是函数原始返回值（第 21 行）；`RetrieverTool` 内容带 `[1]` 编号前缀（第 23 行）；mini 无独立分发函数，`tool.call(**{"item": "线束"})` 即等价路径（第 24 行）。

对照小结（快照第 26–30 行）：工具名一致、`ToolOutput.content` 一致、QueryEngineTool 回答一致，三项均为 `True`；已知差异固定为三处——pydantic `fn_schema` vs 字典 `parameters`、独立 `call_tool` vs 直接 `call`、ToolOutput 字段厚薄。

### 五、自测题与答案

1）机制题：真实 `ToolMetadata.fn_schema` 与 mini `metadata.parameters` 在类型和用途上有什么区别？
答：真实侧 `fn_schema` 是 pydantic `BaseModel` 子类（`tools/types.py:27`，缺省 `DefaultToolFnSchema`），参数类型、默认值、字段描述都挂在模型字段上，序列化走 `model_json_schema()`；快照第 5 行读到的 `['item']` 来自 `fn_schema.model_fields`。mini 侧 `parameters` 是普通 dict（`mini_llamaindex/tools.py:27`），每个参数类型一律记 `"string"`，无 pydantic 校验、不做类型推断。

2）机制题：真实 `ToolOutput` 比 mini 多保留了哪些失败路径字段？
答：真实侧（`tools/types.py:106-115`）有 `raw_input: Dict[str, Any]`、`is_error: bool = False`、私有 `_exception: Optional[Exception]`，`content` 由 `blocks` 派生且支持多模态 blocks；mini（`mini_llamaindex/tools.py:30-36`）只保留 `content/tool_name/raw_output`，原始入参与异常不落模型，也没有富文本 blocks 通道。

3）排障题：案例里工具明明挂上去了，但 LLM 一轮都没调用它，最可能卡在哪一层？
答：先看工具选择层而不是执行层。检查 `metadata.description` 是否写清适用场景（模型靠描述判断选不选），`metadata.name` 是否符合 `^[a-zA-Z0-9_-]+$` 字符约束（`types.py:62-72` 的 `_sanitize_name`）；描述超 1024 字符会在 `to_openai_tool` 直接抛 `ValueError`。如果模型选了但参数填错，才回到 schema 与 `call_tool` 分发层排查；若工具被选中但执行报错，观察 `ToolOutput.is_error` 与 `exception`。

4）面试追问：`call_tool` 为什么不直接 `tool(**arguments)`，还要判断单参/多参？
答：`QueryEngineTool`/`RetrieverTool` 这类包装工具只接受一个自由文本位置参数，而 `FunctionTool` 接受 kwargs；统一走 `tool(**kwargs)` 会在单参函数上报类型错误。`call_tool`（`calling.py:27-45`）先用 `bind_partial` 探测 kwargs 可接受性，单参场景退化到位置调用，并用 try/except 兜底；所有异常收成 `is_error=True` 的 ToolOutput，避免工具失败炸掉代理主循环。异步链路走镜像的 `acall_tool`。

## 第 24 章 ReActAgent：文本循环的完整一轮

### 一、本章目标与前置

1）讲清 ReAct 协议的四段文本：`Thought` / `Action` / `Action Input` / `Observation`，以及收敛分支 `Answer`；理解这套协议为什么是「纯文本」的——模型不返回结构化 tool_calls，框架靠正则从自由文本里抽出决策。
2）读懂 `ReActOutputParser` 如何用正则把 LLM 的自由文本解析成 `ActionReasoningStep` 或 `ResponseReasoningStep`，三种步骤类型各自的 `is_done` 语义；解析失败在真实侧如何变成带重试消息的一轮。
3）区分文档口径里的旧文本循环 ReActAgent 与锁定源码 0.14.27 的 Workflow 版 `ReActAgent`，理解 `max_iterations`、`early_stopping_method` 的作用与耗尽时的异常类型。
4）对照 mini 同步文本循环：解析器三种样例（工具、答案、坏 JSON 回退）、`last_iterations` 可观测字段、工具名找不到时的观察值。
5）前置：第 23 章工具契约、第 21 章记忆；本章案例 `demos/demo_24_react_agent.py`，快照 `outputs/expected/demo_24_react_agent.txt`，对应组成 11 的代理层。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| ReAct 格式化器 | ReActChatFormatter | `agent/react/formatter.py:51`，把工具清单、聊天历史、推理步骤拼成 `ChatMessage` 列表，缺省 `observation_role = MessageRole.USER`。 |
| ReAct 输出解析器 | ReActOutputParser | `agent/react/output_parser.py:69`，把模型文本解析为 `ActionReasoningStep`（调工具）或 `ResponseReasoningStep`（收敛）。 |
| 动作推理步骤 | ActionReasoningStep | `agent/react/types.py:22`，字段 `thought/action/action_input`，`is_done=False`，对应一轮工具调用。 |
| 回答推理步骤 | ResponseReasoningStep | `agent/react/types.py:58`，字段 `thought/response/is_streaming`，`is_done=True`，表示代理收敛。 |
| 观察步骤 | ObservationReasoningStep | `agent/react/types.py:42`，字段 `observation/return_direct`，`is_done` 等于 `return_direct`。 |
| 最大迭代轮次 | max_iterations | `base_agent.py:67` 常量 `DEFAULT_MAX_ITERATIONS = 20`；`run(max_iterations=...)` 可覆盖，超限进入 early-stopping 分支。 |
| 早停方式 | early_stopping_method | `base_agent.py:139`，取值 `"force"`（默认，超限抛错）或 `"generate"`（超限再调一次 LLM 生成回答）。 |
| 重试消息 | retry_messages | `react_agent.py:186-190` / `221-225`，解析失败或空回复时挂在 `AgentOutput` 上，把模型上一条输出加一条纠错提示回填进循环。 |

### 三、真实源码逐段讲解

先给口径结论：**文档口径**上，旧教程（0.10/0.11 时代）的 `ReActAgent` 在 `agent/react/agent.py`，是一个自己跑 while 循环的普通类；**锁定源码口径**：0.14.27 的 `agent/react/` 目录下已经没有 `agent.py`，只剩 `formatter.py`、`output_parser.py`、`prompts.py`、`types.py`；`ReActAgent` 定义在 `agent/workflow/react_agent.py:38`，继承 `BaseWorkflowAgent`，跑在 Workflow 事件循环上，`run` 返回的是可 `await` 的 `WorkflowHandler`。本章以锁定源码为准。

第一段看解析器最底层的两个抽取函数。`extract_tool_use` 用一条正则同时抓 Thought、Action、Action Input 的 JSON；抓不到直接抛 `ValueError`。`parse_action_reasoning_step` 先用 `dirtyjson` 宽松解析 JSON，失败再退回 `action_input_parser`（把单引号转正则抽 `key: "value"`），两层容错都失败才把解析结果交给上层。

**`llama-index-core/llama_index/core/agent/react/output_parser.py · 第 15–25 行`（真实源码）**

```python
def extract_tool_use(input_text: str) -> Tuple[str, str, str]:
    pattern = r"(?:\s*Thought: (.*?)|(.+))\n+Action: ([^\n\(\) ]+).*?\n+Action Input: .*?(\{.*\})"

    match = re.search(pattern, input_text, re.DOTALL)
    if not match:
        raise ValueError(f"Could not extract tool use from input text: {input_text}")

    thought = (match.group(1) or match.group(2)).strip()
    action = match.group(3).strip()
    action_input = match.group(4).strip()
    return thought, action, action_input
```

正则里 `Thought:` 可选、`Action:` 与 `Action Input:` 必须成对出现，`{.*}` 贪婪捕获参数 JSON；第 19–20 行匹配失败即抛 `ValueError: Could not extract tool use from input text`。`extract_final_response`（第 35–46 行）抓 `Thought:...Answer:...` 两段，同样在失败时抛 `ValueError`。

第二段看 `ReActOutputParser.parse` 的分派逻辑。它按 `Thought:` / `Action:` / `Answer:` 三个标记在文本里的先后位置决策：`Action` 优先于 `Answer`；都没有就视为模型直接回答，返回隐式 `ResponseReasoningStep`；最后兜底抛 `ValueError`。

**`llama-index-core/llama_index/core/agent/react/output_parser.py · 第 69–123 行`（真实源码）**

````python
class ReActOutputParser(BaseOutputParser):
    """ReAct Output parser."""

    def parse(self, output: str, is_streaming: bool = False) -> BaseReasoningStep:
        """
        Parse output from ReAct agent.

        We expect the output to be in one of the following formats:
        1. If the agent need to use a tool to answer the question:
            ```
            Thought: <thought>
            Action: <action>
            Action Input: <action_input>
            ```
        2. If the agent can answer the question without any tools:
            ```
            Thought: <thought>
            Answer: <answer>
            ```
        """
        # Use regex to find properly formatted keywords at line boundaries
        thought_match = re.search(r"Thought:", output, re.MULTILINE)
        action_match = re.search(r"Action:", output, re.MULTILINE)
        answer_match = re.search(r"Answer:", output, re.MULTILINE)

        thought_idx = thought_match.start() if thought_match else None
        action_idx = action_match.start() if action_match else None
        answer_idx = answer_match.start() if answer_match else None

        if thought_idx is None and action_idx is None and answer_idx is None:
            # NOTE: handle the case where the agent directly outputs the answer
            # instead of following the thought-answer format
            return ResponseReasoningStep(
                thought="(Implicit) I can answer without any more tools!",
                response=output,
                is_streaming=is_streaming,
            )

        # An "Action" should take priority over an "Answer"
        if (
            action_idx is not None
            and answer_idx is not None
            and action_idx < answer_idx
        ):
            return parse_action_reasoning_step(output)
        elif action_idx is not None and answer_idx is None:
            return parse_action_reasoning_step(output)

        if answer_idx is not None:
            thought, answer = extract_final_response(output)
            return ResponseReasoningStep(
                thought=thought, response=answer, is_streaming=is_streaming
            )

        raise ValueError(f"Could not parse output: {output}")
````

第 90–96 行分别取三个标记的起始下标；第 98–105 行处理「模型不遵循格式、直接给答案」的兜底：返回 `thought="(Implicit) I can answer without any more tools!"` 的回答步骤；第 108–115 行：只要 Action 存在且不晚于 Answer，就走动作分支；第 117–121 行走回答分支。解析出的步骤带 `is_done` 标记：`ResponseReasoningStep.is_done=True` 收敛，`ActionReasoningStep.is_done=False` 继续；`ObservationReasoningStep` 的 `is_done` 等于 `return_direct`。

格式化器一侧（`formatter.py:22-32`）`get_react_tool_descriptions` 把每个工具拼成 `> Tool Name / Tool Description / Tool Args` 三段；`ReActChatFormatter.format`（第 65–104 行）按「system 头 + 聊天历史 + 推理历史」组装消息，推理历史里观察值用 `observation_role`（缺省 USER），其余步骤用 ASSISTANT。`observation_role` 可以改成 `MessageRole.TOOL`，避免工具输出被模型误读成新的用户消息。

第三段看 Workflow 版 `ReActAgent.take_step` 里「解析失败如何变成重试」。模型文本为空，或解析抛 `ValueError`，代理都不把异常抛出，而是构造 `AgentOutput` 并附上 `retry_messages`：模型上一条输出 + 一条纠错提示，要求模型按两种格式之一重发。

**`llama-index-core/llama_index/core/agent/workflow/react_agent.py · 第 192–225 行`（真实源码）**

````python
        try:
            reasoning_step = output_parser.parse(message_content, is_streaming=False)
        except ValueError as e:
            error_msg = (
                f"Error while parsing the output: {e!s}\n\n"
                "The output should be in one of the following formats:\n"
                "1. To call a tool:\n"
                "```\n"
                "Thought: <thought>\n"
                "Action: <action>\n"
                "Action Input: <action_input>\n"
                "```\n"
                "2. To answer the question:\n"
                "```\n"
                "Thought: <thought>\n"
                "Answer: <answer>\n"
                "```\n"
            )

            raw = (
                last_chat_response.raw.model_dump()
                if isinstance(last_chat_response.raw, BaseModel)
                else last_chat_response.raw
            )
            # Return with retry messages to let the LLM fix the error
            return AgentOutput(
                response=last_chat_response.message,
                raw=raw,
                current_agent_name=self.name,
                retry_messages=[
                    last_chat_response.message,
                    ChatMessage(role="user", content=error_msg),
                ],
            )
````

第 193 行 `output_parser.parse` 被 `try/except ValueError` 包住；第 195–209 行拼出格式纠错文本；第 217–225 行返回 `AgentOutput(response=..., retry_messages=[上一条, 纠错提示])`。空回复走同一条路径（第 164–190 行），纠错提示要求模型必须输出 Thought 与 Action/Answer。这就是「解析失败变成重试」的机制：错误消息进下一轮上下文，而不是中断代理。`take_step` 其余环节：第 140–147 行从 context store 读 `current_reasoning` 推理链，交给 formatter 组装；第 228–229 行把新步骤追加回 reasoning 并写回 store；第 249–255 行把动作步骤包成单个 `ToolSelection`（带 uuid4 tool_id）交给工具执行环节。`handle_tool_call_results`（第 264–291 行）把工具结果包成 `ObservationReasoningStep` 追加进推理链；`finalize`（第 293–330 行）收敛后把推理链写进记忆、清掉 scratchpad，并剥掉回答文本里的 `Answer:` 前缀。

重试消息的字段级结构在 `react_agent.py:182-190` 与 `217-225`：`AgentOutput.retry_messages` 是两条消息的列表——第一条是模型上一条 assistant 消息原样回传，第二条是 `ChatMessage(role="user", content=纠错文本)`。纠错文本分两种格式给出：格式一 `Thought: <thought>` / `Action: <tool_name>` / `Action Input: <json_params>`，格式二 `Thought: <thought>` / `Answer: <answer>`（第 197–208 行）；空回复分支（第 165–175 行）要求模型必须输出 thought 与 action/answer。这两条消息经工作流循环并入下一轮输入历史；解析成功的步骤才进 `current_reasoning` 推理链，重试消息不进推理链。观察步骤的直达语义：`ObservationReasoningStep.is_done` 是 `return_direct` 的属性（`types.py:52-55`）；`handle_tool_call_results` 按工具结果顺序逐个回填 `ObservationReasoningStep`（`react_agent.py:271-276`），当 `return_direct` 为真且工具名不是 `handoff` 时，再追加一条 `ResponseReasoningStep` 并 `break`（第 278–289 行），直达结果直接收敛、不再回灌 LLM。

第四段看迭代上限在基类里的落点。`BaseWorkflowAgent.parse_agent_output` 每一轮累加 `num_iterations`，达到 `max_iterations` 后按 `early_stopping_method` 分流：`generate` 走强制生成回答，`force`（默认）抛 `WorkflowRuntimeError`。

**`llama-index-core/llama_index/core/agent/workflow/base_agent.py · 第 534–552 行`（真实源码）**

```python
        max_iterations = await ctx.store.get(
            "max_iterations", default=DEFAULT_MAX_ITERATIONS
        )
        num_iterations = await ctx.store.get("num_iterations", default=0)
        num_iterations += 1
        await ctx.store.set("num_iterations", num_iterations)

        if num_iterations >= max_iterations:
            early_stopping_method = await ctx.store.get(
                "early_stopping_method", default="force"
            )
            if early_stopping_method == "generate":
                return await self._generate_early_stopping_response(ctx, max_iterations)
            else:
                raise WorkflowRuntimeError(
                    f"Max iterations of {max_iterations} reached! Either something went wrong, or you can "
                    "increase the max iterations with `.run(.., max_iterations=...)` "
                    "or use `early_stopping_method='generate'` to generate a final response instead."
                )
```

第 534–539 行从 context store 读上限并累加计数；第 541–546 行 `generate` 分支调 `_generate_early_stopping_response`（第 492–509 行，用 `DEFAULT_EARLY_STOPPING_PROMPT` 再调一次模型收尾）；第 547–552 行 `force` 分支抛 `WorkflowRuntimeError`，文案提示可以调大 `max_iterations` 或改用 `early_stopping_method='generate'`。注意：耗尽时抛的是 `WorkflowRuntimeError`，不是超时异常——快照 `demo_24` 第 23–24 行以实测为准。`streaming` 字段（`base_agent.py:135-138`）控制是否把增量写进事件流；`run` 返回的 `WorkflowHandler` 可以 `await` 取最终结果，也可以 `stream_events()` 订阅中间事件。

mini 侧是同步文本循环，解析器用三条正则把文本切成元组。坏 JSON 不抛错，回退成 `{"input": 原文}`。

**`mini_llamaindex/agents.py · 第 33–66 行`（mini 内核）**

```python
_ACTION_RE = re.compile(r"Action:\s*(.+?)(?:\n|$)")
_ACTION_INPUT_RE = re.compile(r"Action Input:\s*(.+?)(?:\n|$)")
_ANSWER_RE = re.compile(r"Answer:\s*(.+?)(?:\n|$)")


class ReActOutputParser:
    """解析 ReAct 协议输出（Thought / Action / Action Input / Answer）。

    真实对应：``agent/react/output_parser.py`` 的 OutputParser。
    """

    def parse(self, text: str, tool_names: list[str]) -> tuple[str, Any]:
        """返回 ``("tool", (tool_name, action_input_dict))`` 或 ``("response", text)``。"""
        action_match = _ACTION_RE.search(text)
        if action_match is not None:
            tool_name = action_match.group(1).strip()
            input_match = _ACTION_INPUT_RE.search(text)
            if input_match is not None:
                raw_input = input_match.group(1).strip()
                try:
                    args = json.loads(raw_input)
                    if not isinstance(args, dict):
                        args = {"input": raw_input}
                except json.JSONDecodeError:
                    # mini 版简化：解析失败回退成 {"input": raw}，不抛错。
                    args = {"input": raw_input}
            else:
                args = {}
            return ("tool", (tool_name, args))

        answer_match = _ANSWER_RE.search(text)
        if answer_match is not None:
            return ("response", answer_match.group(1).strip())
        return ("response", text)
```

`_ACTION_RE` / `_ACTION_INPUT_RE` / `_ANSWER_RE` 三条正则分别抓动作名、参数、回答；第 52–58 行 JSON 解析失败时回退 `{"input": raw_input}`，解析结果不是 dict 也包一层 `{"input": raw}`；找不到 Action 就找 Answer，都没有把全文当回答返回。

mini 的 `ReActAgent.run` 最多跑 `max_iterations` 轮：每轮 `llm.chat` → 解析 → 命中工具就回填 `Observation:` 消息继续；收敛就返回答案；到达上限返回最后一轮 LLM 文本。`last_iterations` 记录实际轮次，`trace` 留存每步 thought/action/observation/raw_output。

**`mini_llamaindex/agents.py · 第 97–135 行`（mini 内核）**

```python
    def run(self, user_msg: str) -> str:
        messages: list[ChatMessage] = [
            ChatMessage(role="system", content=self._system_prompt()),
            ChatMessage(role="user", content=user_msg),
        ]
        last_text = ""

        for iteration in range(self.max_iterations):
            out = self.llm.chat(messages).message.content
            last_text = out
            parsed = ReActOutputParser().parse(out, self.tool_names)

            if parsed[0] == "response":
                self.last_iterations = iteration + 1
                self.trace.append({"response": parsed[1]})
                return parsed[1]

            _, (tool_name, args) = parsed
            tool = self._find_tool(tool_name)
            if tool is None:
                observation = f"Tool '{tool_name}' not found."
                raw_output: Any = None
            else:
                tool_output = tool.call(**args)
                observation = tool_output.content
                raw_output = tool_output.raw_output

            self.trace.append({
                "thought": out,
                "action": (tool_name, args),
                "observation": observation,
                "raw_output": raw_output,
            })
            messages.append(ChatMessage(role="assistant", content=out))
            messages.append(ChatMessage(role="user", content=f"Observation: {observation}"))

        self.last_iterations = self.max_iterations
        # 到达上限：force 口径返回最后一轮 LLM 文本（mini 版简化：真实侧走强制停止话术）。
        return last_text or "Agent stopped: max iterations reached."
```

第 115–118 行工具名找不到时，观察值写 `Tool '<name>' not found.` 而不是抛错；第 130–131 行把 assistant 原文与 `Observation:` 消息追加进历史；第 133–135 行到达上限后 `last_iterations = max_iterations`，force 口径返回最后一轮文本，没有 `generate` 分支。mini 也没有独立的 formatter 与事件流，系统提示直接由 `REACT_SYSTEM_TEMPLATE` 拼接工具清单生成。

再看格式化器把推理历史怎么变成消息。`ReActChatFormatter.format` 的输入是 `tools`、`chat_history`（用户与模型的历史对话）、`current_reasoning`（本轮推理链）。工具清单经 `get_react_tool_descriptions` 展开成「Tool Name / Tool Description / Tool Args」三段，插进系统提示；聊天历史原样保留；推理链按步骤类型转消息：Thought 与 Action 步骤作为 ASSISTANT 消息，Observation 步骤按 `observation_role` 落位（缺省 USER），Response 步骤同样作为 ASSISTANT。把观察值挂成 USER 角色是常见配置：模型读到「上一轮工具返回」时不会把它误当成新一轮用户指令；若改成 `MessageRole.TOOL`，则需要底层模型支持 tool 角色消息。`observation_role` 暴露在构造器里，属于代理与提示词之间的接缝，换模型族时往往要调这一项。

一轮完整流程在 Workflow 版代理里可以拆成六步：从 context store 读 `current_reasoning` 推理链；formatter 把工具、历史、推理链组装成消息列表；调 LLM；解析响应得到 Action 或 Response；动作步骤包成单个 ToolSelection 交给工具执行环节；工具结果回填成 ObservationReasoningStep 追加进推理链。收敛时 `finalize` 把推理链写进记忆（`memory`）、清空 scratchpad，并剥掉回答文本开头的 `Answer:` 前缀；`ToolCallResult` 等事件通过 `write_event_to_stream` 推给订阅方，外部可以观察每一步工具调用与输出。与旧版普通类代理相比，Workflow 版的差异主要是载体：决策、工具执行、回填都是独立步骤，事件在步骤间流动，因此可以插入并发、流式、重试与人工中断；循环控制仍由基类的 `num_iterations` 计数与 `early_stopping_method` 分流，行为口径与旧版一致。解析失败那条路径要特别注意：真实侧重试消息只进下一轮上下文，不记录为错误事件；mini 侧坏 JSON 被回退成 `{"input": 原文}`，模型可能基于残缺参数继续走，两条容错路线的风险特征不同，离线演示时要按快照口径理解。

文档口径与源码口径的对照要单独留档。旧教程里的 ReAct 代理类位于 `agent/react/agent.py`，自身持有 while 循环，直接 `run` 同步返回；在 0.14.27 源码里，`agent/react/` 目录只剩 formatter、output_parser、prompts 与 types，`agent.py` 已移除，`ReActAgent` 定义在 `agent/workflow/react_agent.py:38`，继承 `BaseWorkflowAgent`，`run` 返回 `WorkflowHandler`，调用方 `await handler.run(...)` 或订阅 `handler.stream_events()`。也就是说，同样叫 ReActAgent，类的载体、调用方式与事件接口都变了；理解本章代码时以 `agent/workflow/react_agent.py` 为准，搜索旧资料时见到 `agent/react/agent.py` 的路径要识别为历史版本。代理基类还暴露 `streaming` 开关、`memory` 注入与 `description` 字段；`run` 的入参除了 `user_msg`，还可以带 `chat_history`、`tool_choice` 等覆盖项，超限与早停行为由基类统一处理。mini 侧没有这层代际差异：`ReActAgent.run(user_msg)` 同步返回字符串，`last_iterations` 与 `trace` 是仅有的运行期观测面。

再补 ReAct 提示词与历史的一条接缝：模型每轮看到的推理链由 formatter 重建，而不是把原始消息流水账堆上去；`current_reasoning` 只含本轮步骤，跨轮历史由 `memory` 保留。这样设计的好处是草稿本可以随收敛清空，不把调试过程泄漏给下一个用户；代价是上下文拼装对 formatter 依赖较强，换模型族时要核对工具描述格式与消息角色是否被正确识别。观察一轮循环时，建议按「输入消息 → 模型文本 → 解析步骤 → 工具执行 → 观察回填」逐段核对：哪一步格式没对齐，问题就出在对应接缝。与 mini 对照，真实侧的观察面还有事件流与 ToolCallResult，可在不改代理逻辑的前提下外挂监控；mini 的 trace 只记录 thought/action/observation 与原始输出，足够离线核对一轮循环。

### 四、动手验证

命令：`python demos\demo_24_react_agent.py`。

真实侧两轮收敛（快照第 2–5 行）：脚本化 LLM 第 1 轮返回 `Thought: 查单价 / Action: price_of / Action Input: {"item": "线束"}`，第 2 轮返回 `Thought: 已拿到 / Answer: 线束单价 12.5 元`；最终答案为 `线束单价 12.5 元`，LLM 调用次数为 2，第一轮 prompt 里已含 `Observation` 协议字样（`True`）。

解析器三样例（快照第 7–10 行）：tool 样例解析为 `ActionReasoningStep action=price_of action_input={'item': '线束'} response=None`；answer 样例解析为 `ResponseReasoningStep action=None action_input=None response=线束单价 12.5 元`；非法 JSON 样例（`Action Input: 线束`）真实侧抛 `ValueError: Could not extract tool use from input te...`（第 10 行）。

mini 侧（快照第 12–20 行）：最终答案同样为 `线束单价 12.5 元`，调用次数 2，`last_iterations` 为 2；解析器返回元组：tool 样例 `('tool', ('price_of', {'item': '线束'}))`，answer 样例 `('response', '线束单价 12.5 元')`，坏 JSON 回退为 `('tool', ('price_of', {'input': '线束'}))`（第 18–20 行）。

上限耗尽实测（快照第 22–27 行）：真实侧 `max_iterations=1` 且脚本一直要求调工具，抛 `WorkflowRuntimeError`，文案 `Max iterations of 1 reached! Either some...`；mini 侧同配置返回最后一轮文本（`Thought: 查单价\nAction: price_of`，前 30 字）。对照小结见第 29–32 行：答案与首轮工具名一致，差异为 Workflow 节点图 vs 同步循环、错误重试 vs 坏 JSON 回退。

### 五、自测题与答案

1）机制题：ReAct 一轮「成功调工具」的输出长什么样，解析后变成什么对象？
答：文本格式为 `Thought: <思考>` / `Action: <工具名>` / `Action Input: <JSON 参数>`（`mini_llamaindex/prompts.py:116-127` 的系统模板）；真实侧解析为 `ActionReasoningStep(thought, action, action_input)`（`types.py:22-34`，`is_done=False`），mini 侧解析为元组 `('tool', (tool_name, action_input_dict))`。快照第 8 行与第 18 行分别是两侧实测结果。

2）机制题：真实侧解析失败为什么不会直接崩掉代理循环？
答：`react_agent.py:192-225` 把 `output_parser.parse` 包在 `try/except ValueError` 里，失败时构造带 `retry_messages` 的 `AgentOutput`（模型上一条 + 纠错提示），由 Workflow 循环回填到下一轮；空回复走相同路径（第 164–190 行）。mini 侧没有重试通道，JSONDecodeError 时回退 `{"input": raw}`（`agents.py:56-58`）。

3）排障题：真实代理跑着跑着抛 `WorkflowRuntimeError: Max iterations of 1 reached!`，有哪两条正规出路？
答：一是调大上限，`agent.run(..., max_iterations=N)`（基类默认 `DEFAULT_MAX_ITERATIONS = 20`，`base_agent.py:67`）；二是把 `early_stopping_method` 从默认 `"force"` 改成 `"generate"`，超限后再调一次 LLM 生成最终回答（`base_agent.py:139-142`、`545-546`）。快照第 23–24 行是 force 口径的实测异常。

4）面试追问：ReActAgent 和下一章的 FunctionAgent 本质区别在哪？
答：ReAct 走纯文本协议，模型在自由文本里写出 `Thought/Action/Action Input`，框架用正则解析（`output_parser.py:69`），模型不需要原生 function calling；FunctionAgent 走结构化 tool_calls，模型在消息的 `additional_kwargs` 里返回工具选择，框架用 `get_tool_calls_from_response` 取 `ToolSelection`。前者可配普通文本 LLM，后者要求 LLM 是 `FunctionCallingLLM`。代价上，ReAct 解析对模型格式遵从度敏感，坏格式要靠重试兜底；FunctionCalling 把格式约束交给模型与平台，解析更稳但绑定模型能力。

## 第 25 章 FunctionAgent 与 AgentWorkflow

### 一、本章目标与前置

1）讲清 `FunctionCallingLLM` 抽象的协议方法：`_prepare_chat_with_tools`、`get_tool_calls_from_response`，以及工具相关的 chat/astream 通道；理解 `metadata.is_function_calling_model` 这个标记位为什么是代理选型的分界线。
2）理解 `FunctionAgent` 的构造期与运行期校验：普通 LLM 传入即抛 `ValueError: LLM must be a FunctionCallingLLM`；mini 对应抛 `TypeError: LLM must implement plan()`；scratchpad 历史与用户历史是怎么分开存放的。
3）看懂离线脚本化 FC LLM 怎么造：`tool_calls` 放在 `ChatMessage.additional_kwargs["tool_calls"]`，返回值经 `get_tool_calls_from_response` 转成 `ToolSelection`；注意 `astream_chat` 必须「协程返回异步生成器」这个异步形态坑。
4）认识 `AgentWorkflow(agents=[...], root_agent=...)` 的单代理编排入口；mini `ScriptedFunctionLLM(planner)` + `plan()` 协议与真实侧的对应关系，以及两侧在循环载体、错误类型上的差异。
5）前置：第 23 章工具、第 24 章 ReAct；本章案例 `demos/demo_25_function_agent_workflow.py`，快照 `outputs/expected/demo_25_function_agent_workflow.txt`，对应组成 11 的 Function Calling 代理。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| Function Calling LLM 抽象 | FunctionCallingLLM | `llms/function_calling.py:24`，继承 `LLM`，在普通聊天之上增加工具入参、tool_calls 解析能力。 |
| 工具会话准备 | _prepare_chat_with_tools | `function_calling.py:169`，抽象方法，把工具列表、用户消息、历史消息整理成底层聊天请求的 kwargs。 |
| 从响应取工具调用 | get_tool_calls_from_response | `function_calling.py:191`，抽象方法，返回 `List[ToolSelection]`；默认实现抛 `NotImplementedError`。 |
| Function 代理 | FunctionAgent | `agent/workflow/function_agent.py:19`，继承 `BaseWorkflowAgent`，`take_step` 里先校验 `llm.metadata.is_function_calling_model`。 |
| 脚本化 FC LLM | ScriptedFunctionCallingLLM | `demos/_support.py:214`，离线实现 `FunctionCallingLLM`，`script` 回调返回 `("tool", name, args)` 或 `("answer", text)`。 |
| 规划协议 | plan(messages, tool_names) | mini 抽象：`plan()` 返回 `("tool", name, args)` 或 `("answer", text)`；`ScriptedFunctionLLM(planner)` 用它驱动 mini `FunctionAgent`。 |
| 草稿本 | scratchpad | FunctionAgent 自己的本轮推理消息列表，键 `scratchpad`，与用户历史分开存进 context store。 |
| 代理工作流 | AgentWorkflow | `agent/workflow/multi_agent_workflow.py:99`，编排多个代理的 Workflow；本章先看单代理再跑，第 27 章讲多代理交接。 |

### 三、真实源码逐段讲解

第一段看 `FunctionCallingLLM` 在普通 `LLM` 上加了什么。`chat_with_tools` / `achat_with_tools` / `stream_chat_with_tools` / `astream_chat_with_tools` 都先调 `_prepare_chat_with_tools` 整理 kwargs，再走底层 `chat/achat/stream_chat/astream_chat`，最后用 `_validate_chat_with_tools_response` 校验响应。

**`llama-index-core/llama_index/core/llms/function_calling.py · 第 24–62 行`（真实源码）**

```python
class FunctionCallingLLM(LLM):
    """
    Function calling LLMs are LLMs that support function calling.
    They support an expanded range of capabilities.

    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        # Help static checkers understand this class hierarchy
        super().__init__(*args, **kwargs)

    def chat_with_tools(
        self,
        tools: Sequence["BaseTool"],
        user_msg: Optional[Union[str, ChatMessage]] = None,
        chat_history: Optional[List[ChatMessage]] = None,
        verbose: bool = False,
        allow_parallel_tool_calls: bool = False,
        tool_required: bool = False,  # if required, LLM should only call tools, and not return a response
        **kwargs: Any,
    ) -> ChatResponse:
        """Chat with function calling."""
        chat_kwargs = self._prepare_chat_with_tools_compat(
            tools,
            user_msg=user_msg,
            chat_history=chat_history,
            verbose=verbose,
            allow_parallel_tool_calls=allow_parallel_tool_calls,
            tool_required=tool_required,
            **kwargs,
        )
        response = self.chat(**chat_kwargs)
        return self._validate_chat_with_tools_response(
            response,
            tools,
            allow_parallel_tool_calls=allow_parallel_tool_calls,
            **kwargs,
        )

```

这段的关键耦合是：工具列表作为 kwargs 传给底层模型，而不是拼进提示词文本；是否允许并行工具调用由 `allow_parallel_tool_calls` 控制，`tool_required=True` 表示模型只允许调工具、不许直接回答。`_prepare_chat_with_tools_compat`（第 137 行起）是兼容层，把旧签名归一到 `_prepare_chat_with_tools`；响应校验在默认实现里原样返回（第 181–189 行），子类可以覆写。流式与异步变体（第 91–114 行）共享同一套准备逻辑，只是出口换成 `stream_chat` / `astream_chat`。

第二段看两个抽象方法。`_prepare_chat_with_tools` 返回底层聊天请求需要的参数字典；`get_tool_calls_from_response` 从 `ChatResponse` 里解析结构化工具选择，输出 `ToolSelection` 列表。

**`llama-index-core/llama_index/core/llms/function_calling.py · 第 169–200 行`（真实源码）**

```python
    def _prepare_chat_with_tools(
        self,
        tools: Sequence["BaseTool"],
        user_msg: Optional[Union[str, ChatMessage]] = None,
        chat_history: Optional[List[ChatMessage]] = None,
        verbose: bool = False,
        allow_parallel_tool_calls: bool = False,
        tool_required: bool = False,  # if required, LLM should only call tools, and not return a response
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Prepare the arguments needed to let the LLM chat with tools."""

    def _validate_chat_with_tools_response(
        self,
        response: ChatResponse,
        tools: Sequence["BaseTool"],
        allow_parallel_tool_calls: bool = False,
        **kwargs: Any,
    ) -> ChatResponse:
        """Validate the response from chat_with_tools."""
        return response

    def get_tool_calls_from_response(
        self,
        response: ChatResponse,
        error_on_no_tool_call: bool = True,
        **kwargs: Any,
    ) -> List[ToolSelection]:
        """Predict and call the tool."""
        raise NotImplementedError(
            "get_tool_calls_from_response is not supported by default."
        )
```

`get_tool_calls_from_response` 默认实现抛 `NotImplementedError`（第 198–199 行），也就是说「会不会读 tool_calls」是 FunctionCalling 与普通 LLM 的分界线。`ToolSelection` 三字段为 `tool_id/tool_name/tool_kwargs`（`llms/llm.py:70-75`），`tool_kwargs` 带一个包校验器：非 dict 输入会被收成空 dict。`predict_and_call`（第 202 行起）是旧的一次性入口：校验标记位 → `chat_with_tools` → 取 tool_calls → `call_tool_with_selection` 逐个执行，按 `error_on_tool_error` 决定是否抛错；它内部仍走工具分发层，不是独立循环。

第三段看 `FunctionAgent.take_step` 的校验与首轮调用。进 `take_step` 第一件事是读 `llm.metadata.is_function_calling_model`，不是 FunctionCalling 模型直接抛错；随后把 scratchpad 历史拼进当前输入，调 `achat_with_tools`，再用 `get_tool_calls_from_response` 取工具调用。

**`llama-index-core/llama_index/core/agent/workflow/function_agent.py · 第 101–129 行`（真实源码）**

```python
    async def take_step(
        self,
        ctx: AgentContext,
        llm_input: List[ChatMessage],
        tools: Sequence[AsyncBaseTool],
        memory: BaseMemory,
    ) -> AgentOutput:
        """Take a single step with the function calling agent."""
        if not self.llm.metadata.is_function_calling_model:
            raise ValueError("LLM must be a FunctionCallingLLM")

        scratchpad: List[ChatMessage] = await ctx.store.get(
            self.scratchpad_key, default=[]
        )
        current_llm_input = [*llm_input, *scratchpad]

        ctx.write_event_to_stream(
            AgentInput(input=current_llm_input, current_agent_name=self.name)
        )

        if self.streaming:
            last_chat_response = await self._get_streaming_response(
                ctx, current_llm_input, tools
            )
        else:
            last_chat_response = await self._get_response(current_llm_input, tools)

        tool_calls = self.llm.get_tool_calls_from_response(  # type: ignore
            last_chat_response, error_on_no_tool_call=False
```

第 109–110 行即快照第 10–11 行那个 `ValueError: LLM must be a FunctionCallingLLM` 的出处。第 112–115 行 scratchpad 是代理自己的本轮推理上下文，与用户历史分开存放。`_get_response`（第 32–50 行）把 `chat_history`、`tools`、`allow_parallel_tool_calls` 打包进 `achat_with_tools`。`initial_tool_choice` 是 `Optional[str]`、缺省 `None`（第 23–26 行）；只有在它非空、且当前输入最后一条消息角色为 `user` 时，才把它作为 `tool_choice` 加进请求（第 42–46 行）；取值沿 tool_choice 约定：`"auto"` 由模型自行决定，`"required"` 必须调工具，传工具名则强制走该工具。第 128–129 行取 tool_calls 时 `error_on_no_tool_call=False`：模型这轮不调工具是合法收敛分支，不算错误。

`take_step` 后半段（第 132–146 行）把模型消息追加进 scratchpad 写回 store，返回 `AgentOutput(tool_calls=...)`；`handle_tool_call_results`（第 148–178 行）按工具调用顺序逐个把结果包成 `role="tool"` 消息、带 `tool_call_id` 追加进 scratchpad（第 156–163 行）；直达分支落在第 165–176 行：`return_direct` 为真且工具名不是 `handoff` 时，追加一条 `role="assistant"` 消息承载直达输出并 `break`，不再回灌 LLM；`finalize`（第 180–196 行）收敛后把 scratchpad 写入记忆并清空。`allow_parallel_tool_calls` 是代理字段、缺省 `True`（第 27–30 行）：为真时模型可以一轮返回多个工具调用，框架并行执行；注意 LLM 方法签名上的同名参数缺省为 `False`（`function_calling.py:41`），代理层把它覆盖为 True。

离线 FC LLM 的实现细节在 `demos/_support.py:214-299`：`metadata.is_function_calling_model=True`；决策为工具调用时，`ChatMessage(role="assistant", content="", additional_kwargs={"tool_calls": [{"id": ..., "name": name, "args": args}]})`；`get_tool_calls_from_response`（第 296–299 行）从 `additional_kwargs["tool_calls"]` 还原成 `ToolSelection`。这里有一个必须注意的坑：`astream_chat_with_tools` 内部是 `await self.astream_chat(...)`，因此 `astream_chat` 必须是「协程返回异步生成器」的形式（async def 内 `return gen()`）；如果把它写成 async generator 本身（`async def astream_chat(...): yield ...`），会得到 `TypeError: object async_generator can't be used in 'await' expression`。离线实现第 275–283 行用「`resp = self.chat(...)` 再 `return gen()`」规避了这个坑。

mini 侧把 FC 协议压成一个 `plan()` 方法。`ScriptedFunctionLLM` 包一个 planner 回调，`plan` 记录规划次数后把决策交回。

**`mini_llamaindex/agents.py · 第 141–157 行`（mini 内核）**

```python
class ScriptedFunctionLLM(ScriptedLLM):
    """脚本化 function-calling LLM：``planner`` 决定本轮调工具还是直接回答。

    真实对应：``demos/_support.ScriptedFunctionCallingLLM`` 的 mini 轨道版本。
    planner(messages, tool_names) 返回：
      ``("tool", "<工具名>", {参数...})`` 或 ``("answer", "最终回答")``。
    """

    def __init__(self, planner: Callable[[list[ChatMessage], list[str]], tuple]) -> None:
        super().__init__(handler=lambda prompt: "")
        self._planner = planner
        self.plan_calls: list[dict[str, Any]] = []

    def plan(self, messages: list[ChatMessage], tool_names: list[str]) -> tuple:
        decision = self._planner(messages, list(tool_names))
        self.plan_calls.append({"n_messages": len(messages), "tools": list(tool_names)})
        return decision
```

`plan_calls` 记录每次规划的消息数与工具名，对应真实侧 `ScriptedFunctionCallingLLM.calls`；planner 返回 `("tool", name, args)` 或 `("answer", text)`，不返回结构化 `ToolSelection`，也不读写 `additional_kwargs`。

mini `FunctionAgent` 构造时不做类型校验，运行期在 `plan` 委托环节检查 LLM 是否有 `plan` 方法，缺失抛 `TypeError`。循环最多 10 轮：`answer` 收敛返回，`tool` 调工具后把 `tool` 角色消息回填。

**`mini_llamaindex/agents.py · 第 160–196 行`（mini 内核）**

```python
class FunctionAgent:
    """function-calling 代理（对齐 ``agent/workflow/function_agent.py``）。"""

    def __init__(self, tools: list[BaseTool], llm: Any, name: str = "agent",
                 description: str = "", can_handoff_to: Optional[list[str]] = None) -> None:
        self.tools = list(tools)
        self.llm = llm
        self.name = name
        self.description = description
        self.can_handoff_to = list(can_handoff_to or [])
        self.tool_names = [tool.metadata.name for tool in self.tools]

    def plan(self, messages: list[ChatMessage], tool_names: list[str]) -> tuple:
        """委托给 LLM 的 ``plan`` 方法；LLM 未实现时抛 TypeError。"""
        planner = getattr(self.llm, "plan", None)
        if planner is None:
            raise TypeError("LLM must implement plan()")
        return planner(messages, tool_names)

    def _find_tool(self, tool_name: str) -> Optional[BaseTool]:
        for tool in self.tools:
            if tool.metadata.name == tool_name:
                return tool
        return tool

    def run(self, user_msg: str) -> str:
        messages: list[ChatMessage] = [ChatMessage(role="user", content=user_msg)]
        for _ in range(10):
            decision = self.plan(messages, self.tool_names)
            if decision[0] == "answer":
                return decision[1]
            _, tool_name, args = decision
            tool = self._find_tool(tool_name)
            output = tool.call(**args) if tool else None
            messages.append(ChatMessage(role="assistant", content=f"tool:{tool_name}"))
            messages.append(ChatMessage(role="tool", content=output.content if output else ""))
        return "Agent stopped: max turns reached."
```

第 174–176 行 `getattr(self.llm, "plan", None)` 为 `None` 即抛 `TypeError`；第 187–196 行单代理循环十轮上限硬编码，超限返回 `"Agent stopped: max turns reached."`（`agents.py:196`）。注意多代理 `AgentWorkflow.run` 超限文案不同，返回 `"AgentWorkflow stopped: max turns reached."`（`agents.py:240`），两类循环不要混用。mini 没有 scratchpad 概念，消息列表里 user/assistant/tool 角色交替追加；工具名找不到时 `output` 为 `None`、回填空内容，不抛错。

`tool_required=True` 是比 `tool_choice` 更强的约束：模型不得直接回答、只能调工具（`function_calling.py:42`）。四个 `*_with_tools` 入口的准备链路与底层调用见本章第一段，此处不重复。`get_tool_calls_from_response` 是出站解析：从响应消息里读结构化选择，规整成 `ToolSelection` 列表；`predict_and_call`（`function_calling.py:202` 起）是旧的一次性封装入口，内部顺序为校验标记位、带工具聊天、取工具调用、逐个 `call_tool_with_selection`，按 `error_on_tool_error` 决定工具失败是否抛出；它不维护多轮循环，真正的循环由代理驱动。

`FunctionAgent` 的构造字段除了 `llm`、`tools`、`description`，还包括 `initial_tool_choice`（仅首轮强制指定工具）、`allow_parallel_tool_calls`（一轮允许返回多个工具调用）、`memory`（记忆句柄）、`system_prompt` 与 `scratchpad` 初始消息。运行期消息分两层：用户历史在 `memory`，本轮推理消息在 scratchpad；`take_step` 组装输入时把 scratchpad 历史拼在当前消息之前，模型看到的上下文是「历史对话 + 本轮草稿」。工具结果回填走 `handle_tool_call_results`：每个工具结果包成一条 `role="tool"` 的消息，`additional_kwargs` 里只带 `tool_call_id`（`function_agent.py:156-163`；工具名不回填进消息，而是保留在 `ToolCallResult.tool_name` 上），追加进 scratchpad；`return_direct=True` 的工具输出直接当 assistant 回答，不再回灌 LLM。`finalize` 在收敛后把 scratchpad 写入 `memory` 并清空，下一轮新对话从干净草稿开始。并行调用时，多个 ToolSelection 在同一轮执行，结果按调用顺序回填；若模型返回的工具调用缺参数，代理层在调用前才发现 schema 不匹配，错误同样经工具分发层收成错误输出。

离线脚本化 FC LLM 的结构值得对照 mini 看懂：真实侧 `ScriptedFunctionCallingLLM` 把决策存在脚本回调里，`chat` 按轮次调用回调——`("tool", name, args)` 构造 assistant 消息，`content` 为空字符串，工具选择写在 `additional_kwargs["tool_calls"]`；`("answer", text)` 把文本写进 `content`。`get_tool_calls_from_response` 从 `additional_kwargs` 还原 `ToolSelection`；`metadata.is_function_calling_model` 恒为 `True`，从而通过 `FunctionAgent` 的构造校验。异步形态那个坑再强调一次：`astream_chat_with_tools` 内部 `await self.astream_chat(...)`，所以 `astream_chat` 必须是「协程返回异步生成器」，即 async def 里先构造生成器再 `return`；写成直接 yield 的 async generator，`await` 时类型不符抛错。mini 侧把这一切压成 `plan()`：planner 同步返回三元组，`ScriptedFunctionLLM` 记录规划次数，`FunctionAgent` 自己在同步循环里决定调工具还是收敛；没有 `additional_kwargs`、没有 tool 角色消息、没有并行调用，十轮上限硬编码。

`AgentWorkflow` 的单代理用法与多代理用法共用同一条构造链路：`agents=[FunctionAgent(...)]`，`root_agent` 缺省取唯一代理；`run(user_msg=...)` 走代理工作流的事件循环，而不是直接调 `llm.chat`。这一层封装在离线演示里看似多余，实际承担了上下文初始化、工具汇集、交接工具挂载与事件流订阅；换成多代理时，同样的 `AgentWorkflow` 构造只需追加代理名单与交接关系，代理自身的 `take_step` 逻辑不改。FunctionAgent 与 ReActAgent 的选型差异在第 24 章已经展开：结构化 tool_calls 让工具选择更稳，但绑定模型的 FunctionCalling 能力；纯文本协议兼容面更广，但要靠正则解析与容错兜底。工程上常见的组合是：对外交接的协调代理用 FunctionAgent，只做内部推理的子代理可以按模型能力选 ReAct。

mini `ScriptedFunctionLLM` 的 planner 协议再补细节：`plan(messages, tool_names)` 接收当前消息列表与可用工具名列表，返回 `("tool", tool_name, args)` 或 `("answer", text)`；`plan_calls` 记录每轮的消息数与决策工具名，供案例核对规划次数。`FunctionAgent` 的同步循环每轮先调 `plan`，`answer` 分支直接返回文本，`tool` 分支按工具名从自身工具集取工具调用；工具不存在时输出为空，回填空内容继续下一轮，直到收敛、十轮上限或队列结束。与真实侧对照，mini 省略了 `metadata.is_function_calling_model` 标记位、`additional_kwargs` 工具选择、tool 角色消息、并行调用与事件流；这些省略不影响离线演示的两条链路（单代理、单代理入工作流），但在迁回真实引擎时需要逐项补齐。

从代理生命周期看，`FunctionAgent` 与 `ReActAgent` 共享基类的记忆与迭代控制：记忆句柄在构造期注入，草稿本每轮清空、收敛后写回；`max_iterations` 与 `early_stopping_method` 的口径完全一致，差别只在决策通道。`ScriptedFunctionCallingLLM` 的脚本顺序决定收敛节奏：演示里第一轮工具调用、第二轮回答，对应快照两次调用；如果脚本提前返回 `("answer", ...)`，代理不会调工具直接收敛。mini 侧 `plan_calls` 计数与真实侧 `calls` 一一对应，核对快照时先看规划次数，再看答案文本，最后比对工具名与参数，能快速定位脚本错位还是循环偏差。另外注意：FunctionAgent 不校验工具 schema 的字段完备性，参数缺省时由工具自身容错；与真实侧工具分发层的入参容错口径一致，模型少填参数不一定报错，观察输出时要按工具实现判断。消息角色上，真实侧工具结果用 `role=tool` 回填，模型据此区分工具返回与新的用户输入；mini 侧统一用普通消息追加，模型靠文本位置识别，这也是两侧在简单拓扑下结果一致、复杂场景易偏差的原因之一。

### 四、动手验证

命令：`python demos\demo_25_function_agent_workflow.py`。

真实侧 FunctionAgent（快照第 2–5 行）：`ScriptedFunctionCallingLLM(planner)` 第 1 轮决策 `("tool", "price_of", {"item": "线束"})`，第 2 轮 `("answer", "线束单价 12.5 元")`；最终答案为 `线束单价 12.5 元`，FC LLM 调用次数为 2。

AgentWorkflow 单代理编排（快照第 7 行）：同一个代理挂进 `AgentWorkflow(agents=[...], root_agent="cost_agent")`，`run(user_msg=...)` 后答案一致。

普通 LLM 校验报错（快照第 9–11 行）：把 `ScriptedLLM`（普通文本模型）传给 `FunctionAgent`，抛 `ValueError`，文案 `LLM must be a FunctionCallingLLM`。

mini 侧（快照第 13–16 行）：`ScriptedFunctionLLM(make_planner())` 驱动 `FunctionAgent`，答案为 `线束单价 12.5 元`，规划次数为 2；挂进 mini `AgentWorkflow` 后答案一致。缺少 `plan()` 协议的普通 LLM 抛 `TypeError: LLM must implement plan()`（第 19–20 行）。

对照小结（第 22–25 行）：单代理答案一致、FC 调用次数一致（两侧均为 2）；差异为校验口径（真实看 `metadata.is_function_calling_model` 抛 ValueError，mini 看 `plan` 方法存在性抛 TypeError）、运行载体（真实 Workflow 事件循环 async handler，mini 同步循环）、handoff 工具名约定（mini 为 `transfer_to_<name>`，第 27 章展开）。

### 五、自测题与答案

1）机制题：`FunctionCallingLLM` 与普通 `LLM` 在协议上的分界线是什么？
答：分界线是 `get_tool_calls_from_response`（`function_calling.py:191-200`）：普通 `LLM` 不解析结构化工具选择，默认实现抛 `NotImplementedError`；FunctionCalling 模型还要能通过 `_prepare_chat_with_tools` 把工具列表喂给底层请求。`metadata.is_function_calling_model` 是这个能力的标记位，`FunctionAgent.take_step` 第 109 行直接读它做校验。

2）机制题：离线 FC LLM 的 `tool_calls` 放在消息的哪个字段，还原成什么结构？
答：放在 `ChatMessage.additional_kwargs["tool_calls"]`，列表元素为 `{"id", "name", "args"}`（`_support.py:254-256`）；`get_tool_calls_from_response`（`_support.py:296-299`）把每条还原成 `ToolSelection(tool_id, tool_name, tool_kwargs)`，字段定义见 `llms/llm.py:70-75`。

3）排障题：案例里把普通 `ScriptedLLM` 传给 `FunctionAgent`，真实侧与 mini 侧分别报什么错、卡在哪一层？
答：真实侧在 `FunctionAgent.take_step` 第 109–110 行检查 `llm.metadata.is_function_calling_model`，不满足抛 `ValueError: LLM must be a FunctionCallingLLM`（快照第 10–11 行）；mini 侧在 `FunctionAgent.plan` 委托时 `getattr(self.llm, "plan", None)` 为 `None`，抛 `TypeError: LLM must implement plan()`（`agents.py:174-176`，快照第 19–20 行）。两类错误都说明：传入的模型不会讲结构化工具调用，需要换成 FunctionCalling 实现。

4）面试追问：`astream_chat` 在 FunctionCalling 链路上有什么异步形态要求？
答：`astream_chat_with_tools` 内部 `await self.astream_chat(...)`（`function_calling.py:114` 起），所以 `astream_chat` 必须是协程返回异步生成器：async def 里构造并 `return gen()`；写成裸 async generator（直接 yield）会被 `await` 到一个 async_generator 对象，抛 `TypeError: object async_generator can't be used in 'await' expression`。离线实现见 `_support.py:275-283`。

## 第 26 章 Workflow 引擎：Event / Step / Context

### 一、本章目标与前置

1）确认 `llama_index.core.workflow` 只是再导出壳：引擎实体在独立包 `llama-index-workflows`（顶层模块名 `workflows`），`Workflow.__module__ == "workflows.workflow"`；分清 core 目录里哪些文件是一行重定向。
2）理解事件驱动模型三要素：`Event`（事件载体）、`@step`（注册的处理步骤）、`Context`（共享状态与事件队列）；步骤分派靠事件类型注解，返回值如何变成入队事件。
3）掌握扇出与汇聚：`ctx.send_event` 向下游投递，`ctx.collect_events` 按期望类型收齐；真实按 Counter 计数重复类型，mini 每种类型只消费一条；`StopEvent(result=...)` 是正常收敛信号。
4）区分终止与异常：真实超时抛 `WorkflowTimeoutError`，上限耗尽抛 `WorkflowRuntimeError`；mini 队列耗尽抛 `WorkflowRuntimeError("no stop event")`，超参 `timeout` 保留但不生效；理解两侧静态拓扑校验与并发能力的差距。
5）前置：第 24、25 章代理都跑在 Workflow 上；本章案例 `demos/demo_26_workflow_engine.py`，快照 `outputs/expected/demo_26_workflow_engine.txt`，对应组成 12 的工作流引擎。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 事件 | Event | 工作流里 step 之间传递的消息基类；自定义事件通常带若干类型化字段，mini 用 kwargs 动态挂属性。 |
| 启动事件 | StartEvent | 工作流入口事件，`run(**kwargs)` 的参数包成 StartEvent 入队。 |
| 终止事件 | StopEvent | 携带 `result`，引擎见到即返回；`result` 为工作流最终结果。 |
| 步骤 | step | `@step` 装饰器标记的方法；引擎扫描类 MRO 上所有带标记的方法注册为步骤。 |
| 上下文 | Context | 持有共享 `store` 字典、事件队列与汇聚缓冲；提供 `get/set/send_event/collect_events/write_event_to_stream`。 |
| 发送事件 | send_event | 把事件放入工作流队列实现扇出；一个步骤可以投递多个事件给多个下游。 |
| 汇聚事件 | collect_events | 给定期望事件类型列表，收齐后按顺序返回；真实支持多实例 Counter 计数，mini 每类型一条。 |
| 工作流运行时错误 | WorkflowRuntimeError | 引擎运行期错误；上限耗尽、队列耗尽等场景抛出；真实另有 `WorkflowTimeoutError` / `WorkflowValidationError` 等独立类型。 |

### 三、真实源码逐段讲解

先看 core 层的壳。`llama_index/core/workflow/` 下的文件大多只有一行业务代码：`workflow.py` 从 `workflows.workflow` 导入 `Workflow`，`context.py` 从 `workflows.context` 导入 `Context`，`errors.py` 从 `workflows.errors` 导入异常族。实体在独立包 `llama-index-workflows 2.26.1`（顶层模块 `workflows`），不在 core 的 480 个 `.py` 里。

**`llama-index-core/llama_index/core/workflow/workflow.py · 第 1–1 行`（真实源码）**

```python
from workflows.workflow import Workflow, WorkflowMeta  # noqa
```

**`llama-index-core/llama_index/core/workflow/context.py · 第 1–1 行`（真实源码）**

```python
from workflows.context import Context  # noqa
```

**`llama-index-core/llama_index/core/workflow/errors.py · 第 1–10 行`（真实源码）**

```python
from workflows.errors import (
    ContextSerdeError,  # noqa
    WorkflowCancelledByUser,  # noqa
    WorkflowConfigurationError,  # noqa
    WorkflowDone,  # noqa
    WorkflowRuntimeError,  # noqa
    WorkflowStepDoesNotExistError,  # noqa
    WorkflowTimeoutError,  # noqa
    WorkflowValidationError,  # noqa
)
```

这也是一条口径对照：官方旧文档常说「Workflow 在 `llama_index/core/workflow/` 实现」，锁定源码口径是 core 仅做再导出，`Workflow.__module__ == "workflows.workflow"`（快照第 3 行实测）。`errors.py:1-10` 再导出的异常族共八个，按导出顺序为：`ContextSerdeError`（上下文序列化/反序列化失败）、`WorkflowCancelledByUser`（运行被取消）、`WorkflowConfigurationError`（跑前逻辑配置错误）、`WorkflowDone`（内部控制流异常，用于终止 worker）、`WorkflowRuntimeError`（步骤执行或事件路由运行期错误）、`WorkflowStepDoesNotExistError`（步骤不存在，遗留类型）、`WorkflowTimeoutError`（运行超时）、`WorkflowValidationError`（签名或拓扑校验失败）。`__init__.py` 再把这些符号汇总导出，所以案例里 `from llama_index.core.workflow import Workflow, StartEvent, StopEvent, Event, Context, step` 可以直接写。

引擎侧的机制（实体在 `workflows` 包，本教程以行为口径描述）：步骤分派看 step 函数里 `ev` 参数的类型注解——注解为哪个 Event 子类，就接受哪类事件；一个步骤可以接收联合类型（如 `TaskA | TaskB`），子类匹配成立即命中，`@step(accept_event_subclasses=...)` 可开关子类感知路由。`@step` 装饰器除了标记方法，还带一组调度配置：`num_workers`（默认 4，该步骤的并发 worker 数，`decorators.py:125/136`）、`retry_policy`（失败重试策略）、`skip_graph_checks`（跳过指定拓扑检查）；自由函数步骤必须用 `@step(workflow=MyWorkflow)` 显式挂到工作流类，`num_workers` 非正整数在构造期抛 `WorkflowValidationError`。构造期引擎还做静态拓扑校验：produced/consumed 事件配对、工作流必须能出现 StopEvent，不满足抛 `WorkflowValidationError` 类错误。运行期队列驱动：取事件 → 找接受该类型的 step → 调用 → 返回值可以是单个 Event、Event 列表或 `None`，列表元素逐个入队（扇出）；`None` 不入队。真实引擎还支持并发任务、事件流订阅、子工作流、上下文序列化（serde）、服务/资源管理器、重试策略与人工中断，这些在 mini 里都没有对应物。

`Context` 的汇聚语义：`collect_events(event, expected)` 把当前事件记进缓冲，逐类检查是否收齐；真实实现按 `Counter` 计数，同一类型来多份可以逐个取走，因此并行扇出多个同类事件是合法的。`send_event` 是扇出通道，`write_event_to_stream` 把事件写进订阅流（对应代理侧的 AgentStream/ToolCallResult）。`store` 是共享键值状态，代理的推理链、草稿本、当前代理名、记忆句柄都挂在这里。

mini 侧把整套引擎压成单线程顺序主循环。事件体系、终止事件、运行时错误先列出来。

**`mini_llamaindex/workflow.py · 第 30–52 行`（mini 内核）**

```python
class Event:
    """工作流事件基类：每个关键字参数变成实例属性。"""

    def __init__(self, **kwargs: Any) -> None:
        for key, value in kwargs.items():
            setattr(self, key, value)


class StartEvent(Event):
    """工作流启动事件（真实：``workflows/event.py`` 的 StartEvent）。"""


class StopEvent(Event):
    """工作流终止事件：``result`` 为最终结果。"""

    def __init__(self, result: Any = None, **kwargs: Any) -> None:
        self.result = result
        super().__init__(**kwargs)


class WorkflowRuntimeError(Exception):
    """工作流运行期错误（对齐 ``workflows/errors.py``）。"""

```

mini 的 `Event` 用 kwargs 动态挂属性；`StopEvent.result` 是最终结果；`WorkflowRuntimeError` 是唯一的引擎异常类型。`StartEvent` 不增加新字段，`run` 的 kwargs 全部成为事件属性。汇聚缓冲按类型存列表，收齐每种期望类型后按 `expected` 顺序弹出返回。

**`mini_llamaindex/workflow.py · 第 85–92 行`（mini 内核）**

```python
    def collect_events(self, event: Event, expected: list[type]) -> Optional[list[Event]]:
        """收集事件；每种期望类型都收齐后按 ``expected`` 顺序返回，否则返回 None。"""
        expected_types = list(expected)
        self._buffer.setdefault(type(event), []).append(event)
        for expected_type in expected_types:
            if not self._buffer.get(expected_type):
                return None
        return [self._buffer[expected_type].pop(0) for expected_type in expected_types]
```

这里是 mini 与真实的关键差异：`collect_events` 每种类型只 `pop(0)` 一条，缓冲里多出来的同类事件不会被本次汇聚取走；真实侧按 Counter 计数，支持多实例。所以 mini 拓扑里「扇出多个同类型事件」必须拆成不同事件类型，否则会丢事件。mini 也不做静态拓扑校验：事件类型靠参数注解 + `typing.get_type_hints` 解析，注解缺失或不是 Event 子类抛 `TypeError`；注解写联合类型时 mini 的解析口径有限，复杂联合分派不保证支持。

mini 主循环如下：StartEvent 入队，逐个弹出事件分派给接受它的步骤；协程结果用 `await` 跑，事件/列表结果入队；见到 StopEvent 返回；队列空且无 StopEvent 抛 `WorkflowRuntimeError("no stop event")`；超过 `max_steps` 抛 `WorkflowRuntimeError("max_steps exceeded")`。

**`mini_llamaindex/workflow.py · 第 159–188 行`（mini 内核）**

```python
    async def run_async(self, **kwargs: Any) -> StopEvent:
        """异步主循环：支持协程 step。"""
        ctx = Context(self)
        queue: list[Event] = [StartEvent(**kwargs)]
        ctx._queue = queue
        step_count = 0

        while queue:
            event = queue.pop(0)
            if isinstance(event, StopEvent):
                return event

            for fn, accepted_type in list(self._steps):
                if not issubclass(type(event), accepted_type):
                    continue
                step_count += 1
                if step_count > self.max_steps:
                    raise WorkflowRuntimeError("max_steps exceeded")
                self.trace.append((getattr(fn, "__name__", str(fn)), type(event).__name__))

                result = fn(ctx, event)
                if inspect.iscoroutine(result):
                    result = await result
                self._enqueue(result, queue)

        raise WorkflowRuntimeError("no stop event")

    def run(self, **kwargs: Any) -> StopEvent:
        """同步入口：内部用 ``asyncio.run`` 驱动异步主循环。"""
        return asyncio.run(self.run_async(**kwargs))
```

第 146–151 行步骤发现：扫描类 MRO（含父类）上所有带 `__workflow_step__` 标记的方法；`add_step` 也可以注册模块级函数。第 171–173 行分派用 `issubclass(type(event), accepted_type)` 做子类匹配。第 179–182 行同步/协程结果统一处理：协程 `await` 后再入队。`trace` 记录每步的方法名与事件类型名，供案例打印观察拓扑；`timeout` 参数在构造器里保留（第 137 行），但主循环没有实现计时，到期不抛超时异常。

真实引擎在这条最小闭环之外还有一整套生产能力。事件队列由引擎调度器管理：同一事件可被多个步骤消费，步骤并发执行时结果按入队顺序处理；`Context` 除了 `store` 共享字典，还持有汇聚缓冲、事件流订阅句柄与资源/服务管理器，`write_event_to_stream` 把中间事件推给外部观测层，代理侧的 `AgentStream`、`ToolCallResult` 都走这条通道。构造期的静态拓扑校验扫描所有步骤的消费事件与生产事件：不可达的步骤、没有下游消费的事件、工作流路径上不可能出现 StopEvent，都会在启动前报错，错误类型是 `WorkflowValidationError` 家族；跑前逻辑配置不通过另抛 `WorkflowConfigurationError`（`representation/validate.py:271-316`）。运行期异常按触发场景分开：`WorkflowTimeoutError` 是单次运行超过 `timeout` 上限（快照 demo_26 第 7–8 行实测）；`WorkflowRuntimeError` 覆盖步骤执行异常与事件路由错误，本版「步骤名不存在」在 `workflow.py:209` 抛 `WorkflowRuntimeError("Step {step} does not exist")`，`WorkflowStepDoesNotExistError` 是导出的遗留类型，2.26.1 运行期未直接 raise；`WorkflowCancelledByUser` 是经 handler 或编程方式取消运行；`ContextSerdeError` 是上下文序列化/反序列化缺字段或序列化失败（`context/context.py:419-436`）；`WorkflowDone` 是内部控制流异常，用于在运行结束时终止 worker。引擎还支持子工作流（把另一个 Workflow 当步骤嵌套）、上下文序列化（serde，把 `Context.store` 与汇聚缓冲快照落盘、中断后恢复）、重试策略与人工审批节点；`max_steps` 限制总步骤执行次数，防止事件循环空转。这些能力对应到代理层：多代理交接、工具并行执行、流式输出与可观测性，都是站在引擎的事件调度与 Context 之上实现的。

mini 主循环是单线程顺序执行，设计取舍也随之清楚：事件入队后按 FIFO 弹出，分派到唯一接受该类型的步骤，没有并发调度器，也没有事件流订阅；`Context.store` 就是一个普通字典，`collect_events` 的缓冲挂在工作流实例上。步骤发现扫描类 MRO 上带 `__workflow_step__` 标记的方法，`add_step` 兼容模块级函数；分派只做 `issubclass` 匹配，参数注解解析失败抛 `TypeError`，但不像真实引擎那样在构造期做全局配对检查——拓扑错误要等到运行期队列耗尽才暴露，表现为 `WorkflowRuntimeError("no stop event")`。返回值入队规则：步骤返回单个 Event 入队一个，返回列表逐个入队，返回 `None` 不入队；StopEvent 一旦入队，主循环立即返回其 `result`，不再消费队列剩余事件。`trace` 记录每一步的方法名与事件类型名，是 mini 里唯一的观测手段；`timeout` 保留参数位但不计时，因此 mini 案例里观察到的终止信号只有 StopEvent 与队列耗尽两种。理解这两条边界，才能在把 mini 演示拓扑迁回真实引擎时，知道哪些行为是引擎补齐的、哪些是拓扑本身需要重写的。

事件与上下文的字段口径再补一层。`Event` 基类不约束字段，自定义事件在子类上声明类型化字段；`StartEvent` 承载 `run(**kwargs)` 的入参，`StopEvent.result` 是工作流最终结果。`Context` 对外暴露 `store`（共享状态）、事件缓冲与 `send_event/collect_events/write_event_to_stream`；真实侧还持有资源管理器与序列化句柄。事件流向是单向的：上游步骤 `send_event` 入队，引擎按类型分派到下游，下游再产出新事件；`collect_events` 不改变事件归属，只是在缓冲里按类型等齐。mini 的事件类与真实同名，但 `store` 之外的字段都不实现，事件也没有流订阅，理解拓扑时把每一步的输入事件类型与输出事件类型对齐，就是这套引擎最核心的心智模型。

迭代上限在引擎层有两道闸：`max_steps` 限制总步骤执行次数，防止事件在拓扑里空转；`timeout` 限制单次运行时长，到期抛 `WorkflowTimeoutError`。真实侧并发调度下，超时与步数计数按全局累计；mini 侧 `max_steps` 对应硬编码上限，`timeout` 不计时，队列耗尽即终止。排查「工作流不返回」时，先确认拓扑里每条路径都能落到 StopEvent，再看事件类型注解是否匹配，最后才考虑步数与超时上限——顺序反过来容易在错误的接缝上耗时。

### 四、动手验证

命令：`python demos\demo_26_workflow_engine.py`。

真实侧扇出汇聚（快照第 2–4 行）：`FanOut` 工作流 `start` 步骤 `send_event(TaskA("a"))`、`send_event(TaskB("b"))`，`collect` 步骤 `collect_events(ev, [TaskA, TaskB])` 收齐后返回 `StopEvent(result=[...])`；`Workflow.__module__` 为 `workflows.workflow`，汇聚结果为 `['a', 'b']`。

无终止事件超时（快照第 6–8 行）：`Drain` 拓扑声明返回 StopEvent 但运行期永不产出，`run(timeout=2)` 抛 `workflows.errors.WorkflowTimeoutError`，文案 `Operation timed out after 2.0 seconds. N...`。

mini 侧（快照第 10–16 行）：同名事件流 `MiniFanOut` 汇聚结果为 `['a', 'b']`，`Workflow.__module__` 为 `mini_llamaindex.workflow`；`MiniDrain` 队列耗尽抛 `mini_llamaindex.workflow.WorkflowRuntimeError`，文案 `no stop event`。对照小结（第 18–21 行）：汇聚结果一致、扇出/汇聚机制一致；差异为实体位置、静态拓扑校验、超时 vs 队列耗尽、Counter 计数 vs 单条消费。

### 五、自测题与答案

1）机制题：Workflow 的一个 step 如何决定自己处理哪类事件？
答：靠 step 函数 `ev` 参数的类型注解：引擎把事件类型与注解做子类匹配（真实 `workflows` 包；mini 在 `workflow.py:111-126` 用 `inspect.signature` + `typing.get_type_hints` 读 `ev` 注解）。注解缺失或不是 Event 子类，mini 抛 `TypeError`；真实构造期还会做 produced/consumed 拓扑配对校验，匹配不上抛 `WorkflowValidationError` 类错误。

2）机制题：`send_event` 与 `collect_events` 分别对应扇出和汇聚的哪一步？
答：`send_event` 把事件投入队列实现扇出——一个步骤可投递多个事件给多个下游（`mini_llamaindex/workflow.py:80-83`）；`collect_events` 是汇聚缓冲——把当前事件记入 buffer，期望类型全部收齐后按 `expected` 顺序返回（第 85–92 行）。真实侧按 Counter 计多实例，mini 每种类型只取一条。

3）排障题：工作流跑完既没有结果也没有报错文案「拓扑不合法」，而是卡住或抛超时，通常是什么问题？
答：真实侧先看有没有路径产出 `StopEvent`：事件断链、步骤类型注解不匹配都会让队列最终耗尽，`timeout` 到期抛 `WorkflowTimeoutError`（快照第 7 行）；mini 侧没有超时与拓扑校验，队列直接耗尽抛 `WorkflowRuntimeError("no stop event")`（快照第 15 行）。排查顺序：核对每个下游 step 的事件类型注解与上游投递事件类型一致，确认汇聚期望类型与扇出类型一一对应；同类多事件在 mini 里要拆成不同类型。

4）面试追问：为什么说 `llama_index.core.workflow` 只是一层壳？
答：`core/workflow/workflow.py` 第 1 行 `from workflows.workflow import Workflow, WorkflowMeta`，`context.py`、`errors.py` 同样是单行再导出；引擎实体在独立包 `llama-index-workflows 2.26.1`。快照第 3 行 `Workflow.__module__ == "workflows.workflow"` 实测证实。core 依赖它而不是内嵌实现，是为了让引擎可以独立版本演进，core 只保留符号导出与兼容层。

## 第 27 章 多智能体：AgentWorkflow 编排与 handoff

### 一、本章目标与前置

1）确认类名口径：`agent/workflow/multi_agent_workflow.py` 定义的是 `AgentWorkflow`，**没有** `MultiAgentWorkflow` 这个类；文件名叫 multi_agent_workflow 只是历史命名。
2）理解 root agent + handoff 交接：真实侧自动生成的交接工具名为 `handoff`，参数 `to_agent` / `reason`；mini 按 `transfer_to_<agent_name>` 前缀识别；交接工具如何按 `can_handoff_to` 名单过滤。
3）分清状态载体：真实侧 `AgentContext` 协议 + context store（memory/agents/can_handoff_to/state/current_agent_name）；mini 侧跨轮状态挂在 `workflow.state`，交接记录在 `workflow.handoffs`。
4）对照三种代理：`ReActAgent`（文本协议）、`FunctionAgent`（结构化 tool_calls）、`CodeActAgent`（写代码并执行）；mini 只实现前两者，没有 `AgentContext` 注册表与 `CodeActAgent`。
5）前置：第 25 章 FunctionAgent、第 26 章 Workflow；本章案例 `demos/demo_27_multi_agent.py`，快照 `outputs/expected/demo_27_multi_agent.txt`，对应组成 11 的多代理编排。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 代理工作流 | AgentWorkflow | `agent/workflow/multi_agent_workflow.py:99`，继承 `Workflow`，持有 `agents: dict[str, BaseWorkflowAgent]` 与 `root_agent`。 |
| 交接工具 | handoff | 真实侧内置异步函数 `multi_agent_workflow.py:73`，参数 `to_agent: str`、`reason: str`，把控制权交给目标代理。 |
| 可交接名单 | can_handoff_to | 代理字段，列出允许交接给的代理名；handoff 时校验当前代理是否在名单内，`None` 表示不限制。 |
| 代理上下文 | AgentContext | `agent/workflow/agent_context.py:16` 的 Protocol，暴露 `store`、`is_running`、`write_event_to_stream`，供代理读写共享状态与写事件流。 |
| 代码代理 | CodeActAgent | `agent/workflow/codeact_agent.py:63`，带 `code_execute_fn` 执行代码；mini 未实现。 |
| 交接记录 | handoffs | mini `AgentWorkflow.state` 里的列表，元素为 `(当前代理, 目标代理)`；真实侧从事件流 `ToolCallResult(tool_name=='handoff')` 统计。 |
| 当前代理 | current agent | 多代理循环里本轮执行决策的代理；handoff 成功后切换到目标代理，store 键 `current_agent_name`。 |
| 工具汇集 | get_tools | `multi_agent_workflow.py:248`，合并代理自有工具、tool_retriever 检索工具与交接工具，并统一适配为异步工具。 |

### 三、真实源码逐段讲解

第一段看真实 `handoff` 内置函数。它从 context store 读 `agents` 名单、`current_agent_name`、`can_handoff_to` 映射；目标代理不在名单或不在可交接范围，返回一段提示文本而不是抛错；合法时把 `next_agent` 写进 store，返回交接结果提示。

**`llama-index-core/llama_index/core/agent/workflow/multi_agent_workflow.py · 第 73–92 行`（真实源码）**

```python
async def handoff(ctx: Context, to_agent: str, reason: str) -> str:
    """Handoff control of that chat to the given agent."""
    agents: list[str] = await ctx.store.get("agents")
    current_agent_name: str = await ctx.store.get("current_agent_name")
    can_handoff_to: dict[str, list[str]] = await ctx.store.get("can_handoff_to")
    if to_agent not in agents:
        valid_agents = ", ".join([x for x in agents if x != current_agent_name])
        return f"Agent {to_agent} not found. Please select a valid agent to hand off to. Valid agents: {valid_agents}"

    if can_handoff_to.get(
        current_agent_name, []
    ) is not None and to_agent not in can_handoff_to.get(current_agent_name, []):
        return f"Agent {to_agent} cannot hand off to {current_agent_name}. Please select a valid agent to hand off to."

    await ctx.store.set("next_agent", to_agent)
    handoff_output_prompt = await ctx.store.get(
        "handoff_output_prompt", default=DEFAULT_HANDOFF_OUTPUT_PROMPT
    )

    return handoff_output_prompt.format(to_agent=to_agent, reason=reason)
```

第 78–80 行：目标代理不存在时给出有效名单；第 82–85 行：名单校验，`can_handoff_to` 为 `None` 视为不限制；第 87 行：`next_agent` 是交接生效的实际落点；第 88–92 行：交接输出提示按 `handoff_output_prompt` 模板格式化（`{to_agent}`、`{reason}` 占位）。代理在工具列表里看到的工具名就是 `handoff`，快照第 3–4 行：triage 工具集为 `['handoff']`，cost_agent 工具集为 `['price_of', 'handoff']`——除自身工具外，每个代理都被挂上交接工具。

交接工具不是手写的，而是 `_get_handoff_tool`（第 216–246 行）按代理动态生成：单代理工作流直接返回 `None`（第 221–222 行）；多代理时把 `{代理名: 描述}` 字典过滤掉自己与不可交接的代理，用 `handoff_prompt` 格式化提示，再 `FunctionTool.from_defaults(async_fn=handoff, return_direct=True)` 造工具。`get_tools`（第 248–267 行）合并自有工具、`tool_retriever` 检索结果与交接工具，最后 `_ensure_tools_are_async` 统一适配成异步工具。

第二段看 `AgentWorkflow` 构造期校验。代理列表不能为空；多代理时每个代理必须有名字和描述；不允许逐代理 `initial_state`；单代理自动以该代理为 root，多代理必须显式给 `root_agent`，且 root 必须在代理名单里。

**`llama-index-core/llama_index/core/agent/workflow/multi_agent_workflow.py · 第 99–150 行`（真实源码）**

```python
class AgentWorkflow(Workflow, PromptMixin, metaclass=AgentWorkflowMeta):
    """A workflow for managing multiple agents with handoffs."""

    def __init__(
        self,
        agents: List[BaseWorkflowAgent],
        initial_state: Optional[Dict] = None,
        root_agent: Optional[str] = None,
        handoff_prompt: Optional[Union[str, BasePromptTemplate]] = None,
        handoff_output_prompt: Optional[Union[str, BasePromptTemplate]] = None,
        state_prompt: Optional[Union[str, BasePromptTemplate]] = None,
        timeout: Optional[float] = None,
        output_cls: Optional[Type[BaseModel]] = None,
        structured_output_fn: Optional[
            Callable[[List[ChatMessage]], Dict[str, Any]]
        ] = None,
        early_stopping_method: Literal["force", "generate"] = "force",
        **workflow_kwargs: Any,
    ):
        super().__init__(timeout=timeout, **workflow_kwargs)
        self.early_stopping_method = early_stopping_method
        if not agents:
            raise ValueError("At least one agent must be provided")

        # Raise an error if any agent has no name or no description
        if len(agents) > 1 and any(
            agent.name == DEFAULT_AGENT_NAME for agent in agents
        ):
            raise ValueError("All agents must have a name in a multi-agent workflow")

        if len(agents) > 1 and any(
            agent.description == DEFAULT_AGENT_DESCRIPTION for agent in agents
        ):
            raise ValueError(
                "All agents must have a description in a multi-agent workflow"
            )

        if any(agent.initial_state for agent in agents):
            raise ValueError(
                "Initial state is not supported per-agent in AgentWorkflow"
            )

        self.agents = {cfg.name: cfg for cfg in agents}
        if len(agents) == 1:
            root_agent = agents[0].name
        elif root_agent is None:
            raise ValueError("Exactly one root agent must be provided")
        else:
            root_agent = root_agent

        if root_agent not in self.agents:
            raise ValueError(f"Root agent {root_agent} not found in provided agents")
```

第 120–121 行空列表报错；第 124–134 行多代理缺名字/描述报错；第 136–139 行逐代理初始状态不支持；第 141–150 行 root 解析与校验。`handoff_prompt` 必须含 `{agent_info}` 占位，`handoff_output_prompt` 必须含 `{to_agent}` 与 `{reason}`（第 155–171 行），`state_prompt` 必须含 `{state}` 与 `{msg}`（第 174–181 行），这些模板校验都在构造期完成，避免运行到中途才发现提示词缺占位符。这些校验在 `run` 之前就完成，避免运行到中途才发现配置不成立。

状态与事件流层面：真实 `AgentContext` 是 duck-typed Protocol（`agent_context.py:15-37`），`take_step` 只依赖 `store`、`is_running`、`write_event_to_stream` 三个能力；非工作流场景可用 `SimpleAgentContext`（第 43–57 行，事件丢弃）满足同一协议。事件类型见 `workflow_events.py`：`AgentInput`、`AgentOutput`、`AgentStream`、`ToolCallResult`。`ToolCallResult` 带 `tool_name`、`tool_kwargs`、`tool_id`、`tool_output: ToolOutput`、`return_direct`（`workflow_events.py:106-115`）。demo 统计交接次数就是遍历 `handler.stream_events()`，挑出 `ToolCallResult` 且 `tool_name == "handoff"` 的事件计数。上下文初始化（`_init_context`，第 269–299 行）依次落 `memory`（缺省 `ChatMemoryBuffer.from_defaults`）、`agents` 名单、`can_handoff_to` 映射、深拷贝的 `state`、`current_agent_name=root_agent`、`handoff_output_prompt`、`max_iterations`。

三种代理的差异对照：`ReActAgent` 输入纯文本协议，解析 Thought/Action；`FunctionAgent` 要求 FunctionCallingLLM，吃结构化 tool_calls；`CodeActAgent`（`codeact_agent.py:63`）额外持有 `code_execute_fn: async def code_execute_fn(code: str) -> Dict[str, Any]`，模型写 Python 代码、框架执行代码拿结果，默认系统提示是代码 act 提示词，内置执行工具名 `execute`。mini 无 `CodeActAgent`，也没有 `AgentContext` 注册表。

mini 侧 `AgentWorkflow` 是同步循环：root 起步，每轮让当前代理 `plan`；`answer` 收敛返回；工具名前缀 `transfer_to_` 命中即交接，记一笔 `(current, target)` 到 `handoffs`，切换 current；普通工具调用后把 tool 消息回填。

**`mini_llamaindex/agents.py · 第 202–240 行`（mini 内核）**

```python
class AgentWorkflow:
    """多智能体编排（对齐 ``agent/workflow/multi_agent_workflow.py`` 的 AgentWorkflow）。

    交接工具名约定为 ``transfer_to_<agent_name>``；跨轮状态挂在 ``self.state``。
    """

    def __init__(self, agents: list[FunctionAgent], root_agent: Optional[str] = None) -> None:
        self.agents: dict[str, FunctionAgent] = {agent.name: agent for agent in agents}
        self.root_agent = root_agent or next(iter(self.agents))
        self.state: dict[str, Any] = {"handoffs": []}
        self.handoffs: list[tuple[str, str]] = self.state["handoffs"]

    def run(self, user_msg: str) -> str:
        current = self.root_agent
        messages: list[ChatMessage] = [ChatMessage(role="user", content=user_msg)]

        for _ in range(10):
            agent = self.agents[current]
            decision = agent.plan(messages, agent.tool_names)

            if decision[0] == "answer":
                return decision[1]

            _, tool_name, args = decision

            if tool_name.startswith("transfer_to_"):
                target = tool_name[len("transfer_to_"):]
                if target in self.agents:
                    self.handoffs.append((current, target))
                    current = target
                messages.append(ChatMessage(role="assistant", content=f"handoff:{tool_name}"))
                continue

            tool = agent._find_tool(tool_name)
            output = tool.call(**args) if tool else None
            messages.append(ChatMessage(role="assistant", content=f"tool:{tool_name}"))
            messages.append(ChatMessage(role="tool", content=output.content if output else ""))

        return "AgentWorkflow stopped: max turns reached."
```

第 211 行 `state` 初始带 `handoffs` 列表，`handoffs` 是它的引用；第 227–233 行前缀识别：`target = tool_name[len("transfer_to_"):]`，目标在 `self.agents` 里才生效，交接消息追加进历史后 `continue` 回到循环开头；第 235–238 行普通工具调用回填 assistant/tool 两条消息；第 240 行多代理循环十轮上限硬编码，超限返回 `"AgentWorkflow stopped: max turns reached."`（与单代理 `agents.py:196` 的 `"Agent stopped: max turns reached."` 文案不同）。mini triage 工具集是空列表（快照第 9 行）——交接工具不是显式挂上的，而是按约定前缀在运行期识别；cost_agent 工具集为 `['price_of']`（第 10 行）。

多代理编排的一轮时序值得拆开看。`AgentWorkflow` 继承 `Workflow`，启动事件把 `user_msg` 带进 `AgentInput`；`current_agent_name` 在上下文里指向 root agent，路由步骤把消息交给当前代理的 `take_step`。代理返回 `AgentOutput`：若带工具调用，工具执行环节跑完后回填结果；其中 `handoff` 工具执行时，把 store 里的 `next_agent` 写回 `current_agent_name`，下一轮路由步骤按这个名字找目标代理。目标代理拿到的上下文是共享的：同一份 `memory`、同一份 `state`，但各自保留自己的草稿与工具集；交接理由 `reason` 会被写进交接输出提示，供目标代理理解上一轮为什么转过来。交接不成立时（目标不存在或不在名单），`handoff` 返回提示文本而非切换，当前代理可以据此重试或收敛。多代理循环同样受迭代上限约束：计数在上下文里累加，超限按基类 `early_stopping_method` 分流；`current_agent` 的切换状态持久化在 store 里，中断恢复时可以从上下文序列化还原。外部观察整条交接链路靠事件流：`AgentInput/AgentOutput` 记录每轮决策，`ToolCallResult` 记录工具调用，demo 里统计 handoff 次数就是过滤 `tool_name == "handoff"` 的事件；mini 侧没有事件流，等价口径是直接读 `workflow.handoffs` 列表。

选型上，多代理系统里常用 `FunctionAgent` 作为交接代理：它的工具选择是结构化的，交接工具与业务工具在同一份 tool_calls 里一起决策，模型不需要在自由文本里写 `Action/Action Input`；`ReActAgent` 更适合单代理或模型只支持纯文本的场景。`CodeActAgent` 面向代码执行型任务，`code_execute_fn` 由调用方注入——可以是本地解释器、沙箱或远程执行服务，模型每轮写代码、看执行结果再迭代，内置工具名 `execute`；mini 内核未实现这条链路，教学演示里多代理全部由 FunctionAgent（mini 侧为 ScriptedFunctionLLM 驱动）承担。

mini 状态对照要记清四个落点：`state` 是工作流实例上的字典，初始放入 `handoffs` 列表；`handoffs` 是 `state` 里那支列表的引用，元素为 `(当前代理, 目标代理)`；交接工具不进代理的工具集，靠 `transfer_to_<name>` 前缀在运行期识别；`tool_names` 只用于 planner 展示工具清单。真实侧对应的四个落点分别是：context store 的 `state`、事件流里的 handoff ToolCallResult、`_get_handoff_tool` 动态生成的 `handoff` 工具、`get_tools` 合并后的工具集。两边在「交接是否生效」的判定上口径一致：目标代理必须在注册名单内；差别只在真实侧多了名单过滤、理由回灌、状态持久化与事件可观测，mini 侧用最简同步路径把这条链路跑通。

构造参数全集在真实侧还要记几项：`AgentWorkflow` 除了 `agents` 与 `root_agent`，还接受 `handoff_prompt`（交接工具说明模板，含 `{agent_info}` 占位）、`handoff_output_prompt`（交接结果提示模板，含 `{to_agent}`、`{reason}`）、`state_prompt`（状态提示模板，含 `{state}`、`{msg}`）、`initial_state`（共享状态初始字典）、`timeout` 与 `early_stopping_method`（透传给代理循环）。`_get_handoff_tool` 按当前代理过滤交接名单：`can_handoff_to` 为 `None` 时列出其他全部代理，给定时只列名单内代理；单代理工作流直接不生成交接工具。`get_tools` 把代理自有工具、`tool_retriever` 检索结果与交接工具合并，再统一适配成异步工具；代理自己看到的工具集，就是这三层合并后的结果。这些接缝在 mini 里都没有对应物：交接工具靠前缀约定识别，状态挂实例字典，提示词使用 mini 固定模板；多代理循环的十轮上限、消息角色与工具回填口径，也与第 25 章单代理 FunctionAgent 保持一致。

多代理状态的共享边界要讲清：`memory` 与 `state` 在工作流上下文里共享，各代理自己的草稿本与工具集不共享；交接时 `reason` 随交接提示带到目标代理，目标代理据此理解任务上下文。handoff 计数在真实侧是事件流统计，在 mini 侧是 `handoffs` 列表，两侧快照都核对交接次数与最终答案；工程扩展时，可交接名单、交接提示与状态初始值是三个最常调整的配置点，代理自身的决策逻辑一般不需要随拓扑改动。与第 26 章对照，AgentWorkflow 本身是一个跑在 Workflow 引擎上的多代理拓扑：事件、步骤、上下文复用同一套引擎抽象，handoff 只是把 `current_agent_name` 改写的一条特殊工具链路。扩展示例时先定代理职责与交接名单，再补工具与提示词，最后挂事件观测。快照对照顺序固定为先答案文本、再交接次数、最后工具集名单；三侧一致即说明代理职责、交接链路与工具汇集都按配置生效。

### 四、动手验证

命令：`python demos\demo_27_multi_agent.py`。

真实侧两代理交接（快照第 2–6 行）：triage 无业务工具，决策调用 `handoff`，参数 `to_agent="cost_agent"`、`reason="价格问题"`；cost_agent 调 `price_of` 后回答。triage 工具集 `['handoff']`，cost_agent 工具集 `['price_of', 'handoff']`，最终答案 `线束单价 12.5 元`，事件流里 `ToolCallResult(tool_name=='handoff')` 计数为 1。

mini 侧（快照第 8–12 行）：triage 决策 `transfer_to_cost_agent`，cost_agent 两轮规划后回答；triage 工具集 `[]`，cost_agent 工具集 `['price_of']`，最终答案 `线束单价 12.5 元`，`workflow.handoffs` 为 `[('triage', 'cost_agent')]`。

对照小结（第 14–17 行）：最终答案一致、handoff 次数一致（均为 1）；差异为交接工具名与参数（真实 `handoff(to_agent, reason)` vs mini `transfer_to_<name>`）、交接计数口径（事件流 vs `workflow.handoffs`）、运行载体（真实 async Workflow 事件循环 vs mini 同步循环）、状态位置（AgentContext store vs `self.state`）。

### 五、自测题与答案

1）机制题：真实侧一次 handoff 在工具层面长什么样，参数是什么？
答：交接是内置工具 `handoff`（`multi_agent_workflow.py:73`），参数 `to_agent: str`（目标代理名）与 `reason: str`（交接理由）；工具调用落在 `ToolSelection.tool_name == "handoff"`，执行函数校验名单后把 `next_agent` 写入 context store。快照第 3–4 行可见 triage 与 cost 代理的工具集里都带 `handoff`；工具由 `_get_handoff_tool` 按名单动态生成，`return_direct=True`。

2）机制题：`AgentWorkflow` 构造期有哪些硬性校验？
答：代理列表不能为空（`multi_agent_workflow.py:120-121`）；多代理必须有名字和描述（第 124–134 行）；不支持逐代理 `initial_state`（第 136–139 行）；多代理必须显式给 `root_agent` 且 root 在名单内（第 142–150 行）；交接与状态提示词占位符缺失同样报错（第 155–181 行）。mini 对应校验很薄：`root_agent` 缺省取第一个代理（`agents.py:210`）。

3）排障题：交接动作没有生效，控制权没转到目标代理，可能是哪两处？
答：一是名单校验：真实侧 `can_handoff_to` 不含目标时，`handoff` 返回提示文本而不是切换（`multi_agent_workflow.py:82-85`）；mini 侧目标名不在 `self.agents` 时前缀匹配被忽略（`agents.py:229-231`）。二是名字/前缀约定：真实工具名是 `handoff`、参数 `to_agent`；mini 工具名必须是 `transfer_to_<agent_name>`，参数为空，写错前缀不会被识别为交接。

4）面试追问：ReActAgent、FunctionAgent、CodeActAgent 各自适合什么场景？
答：ReActAgent 适合只能接纯文本、或需要保留显式 Thought 链的场景，协议是 Thought/Action/Action Input；FunctionAgent 适合有原生 function calling 的模型，工具选择是结构化 ToolSelection；CodeActAgent 适合把任务拆成「写代码—执行代码—看结果」的场景，需要注入 `code_execute_fn` 执行器（`codeact_agent.py:70-75`），执行结果回灌草稿本继续迭代。mini 内核只实现 ReAct 与 Function 两类，CodeActAgent 未提供。

# 第六篇 生产化、评测、综合与对照（组成 12 + 综合）

本篇把前五篇拆开讲过的十二个组成收拢到生产语境：第 28 章补全组成 12 的可观测、评测与限流三块；第 29 章用一个离线端到端案例把 12 组成串成一条完整链路；第 30 章按同一套组成清单与 Haystack、LangChain、RAGFlow、WeKnora 做机制对照；第 31 章汇总各层失败模式、成本项与面试表达。本篇三个案例沿用全书两条轨道：真实侧 `llama-index-core 0.14.27` + 离线脚本化模型，mini 侧 `mini_llamaindex` 零依赖内核；快照里的数字是本机实测固化值，讲义不另行估算。

## 第 28 章 可观测、评测与限流

### 一、本章目标与前置

1）讲清真实侧新一代可观测总线 `instrumentation` 的三件套：`Dispatcher`（事件分发器）、`EventHandler`（事件处理器契约）、事件类型（`*StartEvent/*EndEvent` 类），并说明 `llama_index.core.instrumentation` 只是再导出，实体位于独立包 `llama-index-instrumentation 0.6.0`。
2）讲清旧版 `callbacks`（`CallbackManager`，`callbacks/base.py:28`）与新版 instrumentation 的历史关系：回调仍是 LLM、Embedding 对象上挂着的旧通道，instrumentation 是面向 span 与事件的新总线。
3）讲清三类评测器：`FaithfulnessEvaluator`（忠实度，`evaluation/faithfulness.py:98`）、`RelevancyEvaluator`（相关性，`evaluation/relevancy.py:42`）、`RetrieverEvaluator`（检索评测，`evaluation/retrieval/evaluator.py:16`），并推导 hit_rate 与 MRR 公式、对照快照实测值。
4）讲清限流组件的真实存在与 mini 缺口：真实 `rate_limiter.py` 有 `TokenBucketRateLimiter`（:60）与 `SlidingWindowRateLimiter`（:218），都实现 `acquire` / `async_acquire`；mini 未收录限流组件。
5）前置章节：第 12 章（检索）、第 18–19 章（合成）、第 22 章（ChatEngine）、第 24 章（ReAct 代理）；对应 RAG 组成编号 12（工作流、可观测与评测）。本章案例为 `demo_28_observability_eval.py`。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 事件分发器 | Dispatcher | 全局单例（`get_dispatcher()`），持有 handler 列表，把事件分发给全部处理器；真实实体在 `llama-index-instrumentation` 包。 |
| 事件处理器 | EventHandler | 契约基类，`handle(event, **kwargs)` 同步处理事件，另有 `ahandle` 异步回退；真实类为 `BaseEventHandler`（`event_handlers/base.py`）。 |
| 事件类型 | Event type | 真实侧是类，命名形如 `EmbeddingStartEvent/EndEvent`、`RetrievalStartEvent/EndEvent`、`SynthesizeStartEvent/EndEvent`、`LLMChatStartEvent/EndEvent`、`LLMCompletionStartEvent/EndEvent`、`QueryStartEvent/EndEvent`；mini 侧是字符串 tag（`retrieval`、`llm.complete`、`llm.chat`、`synthesis`）。 |
| 忠实度评测 | Faithfulness | 判断答案是否完全由检索上下文支持；返回 `EvaluationResult`，字段含 `passing: bool`、`score: float`、`feedback: str`。 |
| 相关性评测 | Relevancy | 判断答案是否真正回答了查询；输入同时取 query、上下文与 response，忠实度只看 response 与上下文。 |
| 命中率 | HitRate | 检索指标，默认口径：任一命中文档命中预期集则为 1.0，否则 0.0；另有 granular 口径按全部命中计数（`use_granular_hit_rate=False`）。 |
| 平均倒数排名 | MRR | Mean Reciprocal Rank，默认口径：第一个命中文档排名 r（从 1 起）记 1/r，未命中记 0；多条样本取平均。 |
| 令牌桶限流 | TokenBucketRateLimiter | 支持 RPM（每分钟请求数）与 TPM（每分钟令牌数）双预算，允许初始突发后平滑到持续速率；`num_tokens` 为本次请求估算令牌数。 |
| 回调管理器 | CallbackManager | 旧版事件通道，`on_event_start/on_event_end` 成对触发，内部用 ContextVar 维护 trace 栈与 trace 映射；`callbacks/base.py:28`。 |
| 进程内 span 处理器 | InMemorySpanHandler | mini 实现：把收到的 span 追加到 `self.spans` 列表，教学观察用；真实对应 `BaseSpanHandler` 系列。 |

### 三、真实源码逐段讲解

**真实源码在哪、mini 对应在哪**：真实侧可观测实体在独立包 `llama-index-instrumentation 0.6.0`，`llama-index-core` 的 `core/instrumentation/` 目录多数文件是一行再导出；评测器在 `core/evaluation/`；限流在 `core/rate_limiter.py`。mini 对应模块为 `mini_llamaindex/observability.py`（133 行）与 `mini_llamaindex/evaluation.py`（133 行）。

**第一段：instrumentation 是再导出壳，实体在 instrumentation 包**。`core/instrumentation/__init__.py` 不定义事件与分发器，只从 `llama_index_instrumentation` 导入再导出：

**`llama-index-core/llama_index/core/instrumentation/__init__.py · 第 1–12 行`（真实源码）**

```python
from llama_index_instrumentation import (
    DispatcherSpanMixin,  # noqa
    get_dispatcher,  # noqa
    root_dispatcher,  # noqa
    root_manager,  # noqa
)
from llama_index_instrumentation.dispatcher import (
    DISPATCHER_SPAN_DECORATED_ATTR,  # noqa
    Dispatcher,  # noqa
    Manager,  # noqa
)
from llama_index_instrumentation.event_handlers import NullEventHandler  # noqa
```

这一点和第 26 章讲过的 `workflow/` 目录是同一类口径：`core/workflow/*.py` 多数也是一行再导出，引擎实体在独立包 `llama-index-workflows`（`Workflow.__module__ == "workflows.workflow"`）。判定方式也一样：打开文件看内容，只有 `from ... import` 与 `# noqa` 的就是壳。`get_dispatcher` 返回的是全局分发器实例；demo 里自定义 handler 继承 `BaseEventHandler`，覆盖 `handle`，把 `type(event).__name__` 记进列表——因为真实事件是类，处理时拿到的是实例，分类要按类名前缀（`Embedding`/`Retrieval`/`Synthesize`/`LLM`/`Query`/`GetResponse`）归并。

**真实侧事件与 span 的字段契约**。真实事件基类 `BaseEvent`（`llama_index_instrumentation/base/event.py`）是 Pydantic 模型，字段为：`timestamp: datetime`（缺省当前时间）、`id_: str`（uuid4）、`span_id: Optional[str]`（缺省从 `active_span_id` ContextVar 取）、`tags: Dict[str, Any]`（缺省空字典）；各 `*StartEvent/*EndEvent` 子类再挂自身 payload。span 基类 `BaseSpan`（`span/base.py`）字段为 `id_: str`（uuid4）、`parent_id: Optional[str]`、`tags: Dict`；`SimpleSpan` 另加 `start_time`、`end_time`、`duration`、`metadata`。父子挂接不靠 trace_id 字符串：开 span 时 `dispatcher.py` 用 `active_span_id.set(id_)` 写入 ContextVar，`parent_id` 取该 token 的旧值（旧值缺失则为根 span，`dispatcher.py#L368-L369`）；事件实例的 `span_id` 再从同一 ContextVar 回填，从而把同一调用链上的事件挂到 span 树上。mini 侧把这套机制压成 `Span.trace_id/span_id/parent_span_id` 字段（见第五段），字段名不同但「根节点新生、子节点继承父节点标识」的语义对应。

**旧版 callbacks 与新版 instrumentation 的关系**。在 instrumentation 体系成熟之前，框架的可观测通道是 `callbacks`：`CallbackManager`（`callbacks/base.py:28`）继承 `BaseCallbackHandler`，按事件 start/end 成对触发 `on_event_start` / `on_event_end`，内部用 ContextVar 维护 `trace_stack`（未结束事件栈）与 `trace_map`（事件 id 到子事件的映射），并带 `event_starts_to_ignore` / `event_ends_to_ignore` 忽略表。0.14 这一代，LLM、Embedding、合成器等对象上仍挂着 callback manager 作为兼容通道；而 instrumentation 是新总线：Dispatcher 直接分发事件实例，事件是类、带 span 层级与上下文传播，支持异步事件流、采样与第三方 exporter。理解两者的分工：读旧教程时看到 `callback_manager.on_event_start` 属于旧通道；新写埋点、接 OTel 导出时走 `get_dispatcher()` + `BaseEventHandler`。两条通道在本教程案例里不混用，demo_28 统计的全部来自 instrumentation 事件。

**第二段：忠实度评测器的字段契约**。`FaithfulnessEvaluator` 继承 `BaseEvaluator`，构造时接受 `llm`、`raise_error`、`eval_template`、`refine_template` 四个参数；`llm` 缺省取 `Settings.llm`：

**`llama-index-core/llama_index/core/evaluation/faithfulness.py · 第 98–117 行`（真实源码）**

```python
class FaithfulnessEvaluator(BaseEvaluator):
    """
    Faithfulness evaluator.

    Evaluates whether a response is faithful to the contexts
    (i.e. whether the response is supported by the contexts or hallucinated.)

    This evaluator only considers the response string and the list of context strings.

    Args:
        raise_error(bool): Whether to raise an error when the response is invalid.
            Defaults to False.
        eval_template(Optional[Union[str, BasePromptTemplate]]):
            The template to use for evaluation.
        refine_template(Optional[Union[str, BasePromptTemplate]]):
            The template to use for refining the evaluation.

    """

    def __init__(
```

评测流程是：把 query、检索上下文、答案拼成 YES/NO 模板，交给 LLM 判断，再把结构化结果解析成 `passing` 与 `score`。`raise_error` 控制 LLM 输出无法解析时是抛错还是按未通过处理。`RelevancyEvaluator` 的构造契约同构（`evaluation/relevancy.py:42`），区别在评测提示词：忠实度只问「上下文支不支持答案」，相关性还带上 query 问「答案有没有回答问题」。demo_28 两侧都用 `ScriptedLLM` 固定回 `"YES"`，所以 `passing=True, score=1.0`，这是离线可控的断言，不代表真实模型天然满分。

评测模板自带少量 few-shot 示例（`faithfulness.py` 文件头部的 YES/NO 样例），`eval_template` 可整体替换；`refine_template` 用于多段上下文分批判断时把已有结论精炼到新上下文上。`raise_error=False` 是缺省口径：LLM 输出解析不出 YES/NO 时按未通过处理而不是抛异常；线上若要求评测结果必须可信，可改为 `True` 让解析失败显式暴露。`RelevancyEvaluator` 同构构造，但它的提示词把 query 也放进判定对象：忠实度回答的是「答案有没有越出上下文」，相关性回答的是「答案有没有跑题」，两个指标会同时出现「答案有上下文支持但答非所问」或「切题但上下文不支持」的分歧组合，生产评测里应分开看，不能互相替代。

**第三段：hit_rate 默认口径与 MRR 公式**。`metrics.py` 里 `HitRate` 默认 `use_granular_hit_rate=False`，只判断「任一检索到的 id 是否落在预期集」：

**`llama-index-core/llama_index/core/evaluation/retrieval/metrics.py · 第 62–80 行`（真实源码）**

```python
        if (
            retrieved_ids is None
            or expected_ids is None
            or not retrieved_ids
            or not expected_ids
        ):
            raise ValueError("Retrieved ids and expected ids must be provided")

        if self.use_granular_hit_rate:
            # Granular HitRate calculation: Calculate all hits and divide by the number of expected docs
            expected_set = set(expected_ids)
            hits = sum(1 for doc_id in retrieved_ids if doc_id in expected_set)
            score = hits / len(expected_ids) if expected_ids else 0.0
        else:
            # Default HitRate calculation: Check if there is a single hit
            is_hit = any(id in expected_ids for id in retrieved_ids)
            score = 1.0 if is_hit else 0.0

        return RetrievalMetricResult(score=score)
```

MRR 的默认口径在同文件 L153–L157：遍历检索列表，命中即返回 `1.0 / (i + 1)`（`i` 从 0 起，所以排名从 1 起），全程未命中则 `mrr_score = 0.0`。两条公式都只按 `node_id` 匹配：`RetrieverEvaluator._aget_retrieved_ids_and_texts`（`evaluation/retrieval/evaluator.py`）收集的是 `node.node.node_id`，不读 `ref_doc_id`。多条样本的聚合由评测器汇总；真实侧 `RetrieverEvaluator` 只提供逐条 `evaluate(query, expected_ids)`，返回 `RetrievalMetricResult` 组成的 `metric_vals_dict`，没有批量聚合方法。

**检索评测器的构造字段与返回结构**。`RetrieverEvaluator`（`evaluation/retrieval/evaluator.py:16`）构造字段除 `retriever: BaseRetriever`（必填，Field 声明）外，还有 `node_postprocessors: Optional[List[BaseNodePostprocessor]]`（缺省 `None`，检索后先跑后处理再取 id）；`metrics: List[BaseRetrievalMetric]` 由基类 `BaseRetrievalEvaluator` 持有，通常不经手工构造，而走 `from_metric_names(["hit_rate", "mrr"])` 解析指标名。`evaluate(query, expected_ids, expected_texts=None, mode=RetrievalEvalMode.TEXT)` 返回 `RetrievalEvalResult`（`evaluation/retrieval/base.py:32`）：字段含 `query`、`expected_ids`、`expected_texts`、`retrieved_ids`、`retrieved_texts`、`mode`、`metric_dict`（指标名 → `RetrievalMetricResult`）；其 `metric_vals_dict` 属性（base.py:63-66）把 `metric_dict` 摊平成 `指标名 → score: float`。`expected_texts` 是可选的文本对照输入，本教程案例不传。

两条指标都有 granular 口径可选：`HitRate.use_granular_hit_rate=True` 时按「命中预期文档数 / 预期文档总数」计分，`MRR.use_granular_mrr=True` 时把所有相关文档的倒数排名求和再除以相关文档数；缺省 `False` 时只看第一条命中。`metrics.py` 还提供 `Precision`（:161）、`Recall`（:219）、`NDCG`（:355）等指标，mini 只实现 hit_rate 与 mrr。检索评测的样本组织是「query + expected_ids」一条一组，评测器内部可挂 `node_postprocessors`，先做后处理再取 id 计算，保证评测口径与线上检索链一致。

**第四段：限流抽象基类与令牌桶实现**。`BaseRateLimiter` 是 ABC，强制子类实现同步 `acquire` 与异步 `async_acquire`，这样 LLM 与 Embedding 调用方可以不感知具体限流策略（进程内令牌桶 / 滑动窗口 / 外部 Redis）：

**`llama-index-core/llama_index/core/rate_limiter.py · 第 24–80 行`（真实源码）**

```python
class BaseRateLimiter(ABC):
    """
    Abstract base class for rate limiters.

    All rate limiter implementations must inherit from this class and
    implement :meth:`acquire` (synchronous) and :meth:`async_acquire`
    (asynchronous). This allows swapping in alternative strategies
    (e.g. distributed rate limiting via Redis) without changing the
    calling code in ``BaseLLM`` or ``BaseEmbedding``.
    """

    @abstractmethod
    def acquire(self, num_tokens: int = 0) -> None:
        """
        Block until one request is allowed (synchronous).

        Args:
            num_tokens: Estimated token count for this request.
                Implementations may ignore this if they only track
                request counts.

        """

    @abstractmethod
    async def async_acquire(self, num_tokens: int = 0) -> None:
        """
        Wait until one request is allowed (asynchronous).

        Args:
            num_tokens: Estimated token count for this request.
                Implementations may ignore this if they only track
                request counts.

        """


class TokenBucketRateLimiter(BaseRateLimiter, BaseModel):
    """
    Token-bucket rate limiter for controlling API request throughput.

    Supports both requests-per-minute (RPM) and tokens-per-minute (TPM)
    limiting. Instances can be shared across multiple LLM and embedding
    objects that hit the same API endpoint, so a single budget is enforced
    globally.

    A token-bucket allows an initial burst up to the configured limit,
    then smoothly throttles to the sustained rate. This matches the
    behaviour of most LLM provider rate limits.

    Args:
        requests_per_minute: Maximum requests allowed per minute.
            ``None`` disables request-rate limiting.
        tokens_per_minute: Maximum tokens allowed per minute.
            ``None`` disables token-rate limiting.

    Examples:
        .. code-block:: python
```

`TokenBucketRateLimiter`（:60）是令牌桶：支持 `requests_per_minute` 与 `tokens_per_minute` 两个预算，`None` 表示对应维度不限流；允许突发到桶上限，再平滑到持续速率，贴合多数 LLM 供应商的限流行为。`SlidingWindowRateLimiter`（:218）是滑动窗口口径，60 秒窗口常量在文件头部。mini 版简化：未收录任何限流组件，`hasattr(m, "TokenBucketRateLimiter")` 为 `False`（快照第 33 行）。

**限流器的挂载点与外部实现边界**。真实侧限流器不是挂在 Dispatcher 上，而是作为 LLM 对象字段：`BaseLLM.rate_limiter: Optional[Any]`（`base/llms/base.py:34-38`，注释标注 Expected type: BaseRateLimiter），调用前由 `llms/callbacks.py` 分别在异步路径 `async_acquire()`（L74-75）与同步路径 `acquire()`（L175-176）取令牌，取不到则阻塞等待；Embedding 侧同样有该字段：`BaseEmbedding.rate_limiter: Optional[Any]`（`base/embeddings/base.py:99-104`），取值前调 `rate_limiter.acquire()`（同文件 L171-172），因此同一个限流实例可以在 LLM 与 Embedding 之间共享。要接外部 Redis 等分布式限流，只需实现 `BaseRateLimiter` 的两个抽象方法 `acquire(num_tokens)` 与 `async_acquire(num_tokens)`，把令牌预算核算放到外部存储；框架调用方按同步/异步对偶调用，不感知存储实现。

令牌桶的两个预算维度：`requests_per_minute` 管请求条数，`tokens_per_minute` 管估算令牌数，任一为 `None` 表示该维度不限流；桶内令牌按速率回填，允许初始突发，突发过后平滑到持续速率。限流实例可以在多个 LLM、Embedding 对象之间共享，从而对同一 API 端点执行全局预算；`acquire(num_tokens)` 阻塞到放行，`async_acquire` 是异步对偶，调用方（`BaseLLM` / `BaseEmbedding`）不感知具体策略。`SlidingWindowRateLimiter`（:218）用 60 秒滑动窗口记录请求时间戳，口径更接近「最近一分钟内不超线」，代价是窗口内要维护一份时间序列。两条轨道的事实边界：真实侧两个限流器都在 `core/rate_limiter.py`；mini 未收录限流组件，快照第 33 行 `TokenBucketRateLimiter 存在: False`，不要在 mini 案例里假设存在 acquire 调用。

**第五段：mini 的 span 数据类与内存处理器**。mini 侧把真实的事件类 + span 层级压成同步上下文管理器：`Span` 携带 `name`、`event_type`、`trace_id`、`span_id`、`parent_span_id`、`attributes`；`InMemorySpanHandler` 就是一个列表收集器：

**`mini_llamaindex/observability.py · 第 25–53 行`（mini 内核）**

```python
@dataclass
class Span:
    """一次可观测事件的跨度记录（对齐 ``instrumentation/span.py`` 的 Span）。"""

    name: str
    event_type: str
    trace_id: str
    span_id: str
    parent_span_id: Optional[str] = None
    attributes: dict = field(default_factory=dict)


class EventHandler:
    """事件处理器契约（对齐 ``event_handlers/types.py`` 的 BaseEventHandler）。"""

    def handle(self, span: Span) -> None:
        """子类覆盖：处理一条 span。默认空实现。"""
        return None


class InMemorySpanHandler(EventHandler):
    """进程内收集 span 的处理器（教学默认实现）。"""

    def __init__(self) -> None:
        self.spans: list[Span] = []

    def handle(self, span: Span) -> None:
        self.spans.append(span)

```

`Dispatcher.ctx()` 返回上下文管理器，进入时建 span（继承父 span 的 `trace_id`，根 span 才新生成 uuid4 hex），退出时 `emit` 给全部 handler。mini 版简化：无异步事件流、无采样、无 OTel exporter；trace_id/span_id 用 uuid4；Dispatcher 同时保留一份内部 span 列表便于教学观察。注意 span 层级：检索是独立根 span，因此它与后续合成 span 的 `trace_id` 可能不同。

**第六段：mini 检索评测的 id 匹配与批量聚合**。mini 的 `RetrieverEvaluator` 多一个 `evaluate_queries` 批量方法，且 id 同时匹配 `node_id` 与 `ref_doc_id`：

**`mini_llamaindex/evaluation.py · 第 71–92 行`（mini 内核）**

```python
class RetrieverEvaluator:
    """检索器评测：hit_rate 与 MRR。

    真实对应：``evaluation/retrieval/retriever_eval.py`` 的 RetrieverEvaluator。
    """

    def __init__(self, retriever: Any, metrics: Optional[list[str]] = None) -> None:
        self.retriever = retriever
        self.metrics = list(metrics or ("hit_rate", "mrr"))

    @staticmethod
    def _retrieved_ids(nodes: list[Any]) -> list[set[str]]:
        """逐个节点收集可用于匹配的 id（node_id 与 ref_doc_id）。"""
        ids_per_node: list[set[str]] = []
        for node_with_score in nodes:
            node = node_with_score.node
            ids = {node.node_id}
            ref_doc_id = getattr(node, "ref_doc_id", None)
            if ref_doc_id:
                ids.add(ref_doc_id)
            ids_per_node.append(ids)
        return ids_per_node
```

**`mini_llamaindex/evaluation.py · 第 103–133 行`（mini 内核）**

```python
        individual: list[dict[str, Any]] = []
        hit_sum = 0.0
        mrr_sum = 0.0

        for item in queries:
            query_str = item["query"]
            expected = set(item["expected_ids"])
            nodes = self.retriever.retrieve(query_str)
            retrieved_ids = self._retrieved_ids(nodes)

            hit = 0.0
            mrr = 0.0
            for rank, ids in enumerate(retrieved_ids, start=1):
                if ids & expected:
                    hit = 1.0
                    if mrr == 0.0:
                        mrr = 1.0 / rank
                    break

            hit_sum += hit
            mrr_sum += mrr
            individual.append({"query": query_str, "hit_rate": hit, "mrr": mrr})

        total = len(queries) or 1
        return {
            "metrics": {
                "hit_rate": hit_sum / total,
                "mrr": mrr_sum / total,
            },
            "individual_results": individual,
        }
```

聚合逻辑：逐条样本算 hit 与 mrr，`hit_sum/total`、`mrr_sum/total` 得汇总指标。这与真实侧的口径差异是明确的：真实只按 `node_id`、逐条 `evaluate`；mini 双 id 匹配、批量聚合。mini 的 YES/NO 判定也是前缀匹配大写串，评测器只实现 hit_rate 与 mrr，真实另有 precision/recall/AP 等指标。`evaluate_queries` 的返回形状是 `{"metrics": {"hit_rate": ..., "mrr": ...}, "individual_results": [...]}`，逐条结果挂在 `individual_results` 上便于定位坏样本；真实侧逐条 `evaluate` 返回的是 `RetrievalEvalResult`，`metric_vals_dict` 把每个指标的 `RetrievalMetricResult.score` 摊平成字典。id 匹配口径差异在样本只有 ref_doc_id 时会直接改变结论：真实侧判未命中，mini 侧判命中，跨轨道对照时必须先统一 expected_ids 的取法。mini 评测器的 prompt 也比真实侧短：忠实度拼 query+上下文+答案，相关性只拼 query+答案，没有 few-shot 与 refine 分支。

### 四、动手验证

命令（工程根目录 PowerShell）：

```powershell
python demos\run_all.py --check demo_28_observability_eval
```

快照：`outputs/expected/demo_28_observability_eval.txt`。

1）真实侧事件统计（快照第 3–4 行）：事件总数 `30`；分类计数 `{'embedding': 4, 'llm': 12, 'query': 6, 'retrieval': 4, 'synthesis': 4}`。对照真实事件类名前缀即可理解这个归并表：embedding 事件成对出现，retrieval、synthesis、query 同样成对，llm 一类同时包含 completion 与 chat 两条线。
2）忠实度/相关性（快照第 7–11 行）：Faithfulness `passing: True`、`score: 1.0`、`feedback: 'YES'`；Relevancy `passing: True`、`score: 1.0`。
3）检索评测（快照第 14–16 行）：命中查询 `{'hit_rate': 1.0, 'mrr': 1.0}`；未命中查询 `{'hit_rate': 0.0, 'mrr': 0.0}`；真实侧 `evaluate_queries` 存在性为 `False`。
4）限流探测（快照第 19–21 行）：`TokenBucketRateLimiter 存在: True`、`acquire 可用: True`、`async_acquire 可用: True`。
5）mini 侧 span（快照第 24 行）：span 列表为 `[('retrieval', 'VectorIndexRetriever.retrieve'), ('llm.complete', 'ScriptedLLM.complete'), ('synthesis', 'CompactAndRefine.synthesize'), ('retrieval', 'VectorIndexRetriever.retrieve'), ('llm.chat', 'ScriptedLLM.chat')]`；四类 tag 覆盖均为 `True`（第 25–28 行）。
6）mini 评测（快照第 29–33 行）：Faithfulness/Relevancy 均 `(True, 1.0)`；检索指标 `{'hit_rate': 0.5, 'mrr': 0.5}`（两条样本一命中一未命中，聚合为 0.5）；`evaluate_queries` 存在性 `True`；`TokenBucketRateLimiter 存在: False`。
7）一致性与已知差异（快照第 36–39 行）：两侧都有 retrieval/llm/synthesis span、评测 `passing=True score=1.0`、检索指标 0.5/0.5 三条一致性断言均为 `True`；已知差异为：真实事件是类名事件、mini 是字符串 tag；真实只按 node_id 匹配、mini 双 id；真实无批量聚合、mini 有；真实有限流、mini 未收录。

### 五、自测题与答案

1）机制题：为什么 `llama_index.core.instrumentation` 目录里看不到 Dispatcher 的实现？
答：`core/instrumentation/__init__.py` 是再导出壳，实体在独立包 `llama-index-instrumentation 0.6.0`；与 `workflow/` 目录实体在 `llama-index-workflows` 是同一类口径（见 `core/instrumentation/__init__.py#L1-L12` 的 import 行）。判断方法：文件内容只有 `from llama_index_instrumentation import ...`，实现不在本仓库 core 目录。

2）机制题：一条检索样本命中文档排在第 3 位，MRR 记多少？如果两条样本里另一条完全未命中，样本平均 MRR 是多少？
答：命中样本倒数排名为 1/3（`metrics.py` 默认口径，命中即返回 `1.0 / (i + 1)`，i 从 0 起）；未命中样本为 0.0；两条平均 MRR = (1/3 + 0)/2 ≈ 0.1667。对应快照实测：命中查询 `mrr=1.0`（排在第 1 位），未命中查询 `mrr=0.0`，mini 两条聚合为 `0.5`（快照第 14–15、31 行）。

3）排障题：线上给真实 `RetrieverEvaluator` 喂了 `ref_doc_id` 列表做期望 id，检索明明召回了对应文档，指标却判未命中，问题出在哪？
答：真实侧只按 `node.node.node_id` 匹配（`evaluation/retrieval/evaluator.py` 的 `_aget_retrieved_ids_and_texts`），不读 `ref_doc_id`；用 ref_doc_id 当 expected_ids 必然漏判。可改用节点 node_id，或对照 mini 口径——mini 的 `_retrieved_ids` 同时收集 `node_id` 与 `ref_doc_id`（`mini_llamaindex/evaluation.py#L82-L91`）。

4）面试追问：新版 instrumentation 和旧版 CallbackManager 在生产里应该挂哪一层？
答：Instrumentation 是面向 span/事件的新总线，挂在 Dispatcher 上注册 EventHandler，用于全链路 trace、指标与导出；CallbackManager（`callbacks/base.py:28`）是旧版成对 start/end 回调通道，仍挂在 LLM、Embedding、合成器等对象上承载历史回调。新写可观测能力优先走 instrumentation；旧代码里的 callback handler 属于兼容路径。取舍：instrumentation 抽象更细（事件是类、带 span 层级），但接入第三方 exporter 依赖 instrumentation 包；CallbackManager 简单但事件粒度粗。

5）机制题：`FaithfulnessEvaluator` 与 `RelevancyEvaluator` 的输入差别是什么？为什么脚本回 YES 时 score 一定是 1.0？
答：忠实度只看 response 与检索上下文（答案是否被上下文支持）；相关性同时看 query、上下文与 response（答案是否回答了问题）。score 由 LLM 判定解析得到：脚本固定回 `"YES"`，通过分支记 `score=1.0`，未通过分支记 `0.0`（`mini_llamaindex/evaluation.py#L37-L44` 为同构逻辑）；快照第 7–11、29–30 行两侧均为 `(True, 1.0)`。

## 第 29 章 综合案例：车型成本知识库 RAG 服务（离线端到端）

### 一、本章目标与前置

1）把第 2–27 章讲过的十二个组成在一条链路里跑通：语料构造 → metadata 过滤 → 双语义面路由 → 检索 → 相似度后处理 → CompactAndRefine 合成 → 出处节点 → 对话引擎追问 → 工具封装 → ReAct 代理答题 → 忠实度评测。
2）读清案例里每个对象的构造参数与默认值：`RouterRetriever` 的 selector 与检索工具、`SimilarityPostprocessor` 的阈值、`RetrieverQueryEngine` 的合成器与后处理链、`ContextChatEngine` 的记忆与前缀、`QueryEngineTool` 的 name/description、`ReActAgent` 的 `max_iterations`。
3）对照真实侧与 mini 侧的已知差异：选择器解析口径、ChatEngine 缺省值、代理运行形态（Workflow 事件循环 vs 同步文本循环），两侧合成器同为 CompactAndRefine、阈值同为 0.2。
4）统计整条链路的 LLM 调用预算：五个脚本化模型的 `calls` 相加，快照两侧均为 9。
5）前置章节：第 3 章（metadata 过滤）、第 12–13 章（检索与路由）、第 15 章（后处理）、第 19 章（CompactAndRefine）、第 20 章（source_nodes）、第 22 章（ContextChatEngine）、第 23–24 章（工具与 ReAct）、第 28 章（忠实度评测）。本章案例为 `demo_29_capstone_cost_kb.py`，属跨组成综合案例，不单独占组成编号。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 语料面 | Corpus face | 按 metadata 字段 `cat` 把文档分到「线束」「材料」两个语义面，每面建一个独立 `VectorStoreIndex`。 |
| 路由检索器 | RouterRetriever | 用选择器在多个候选检索器中挑一个，再委托该检索器检索；真实收 `RetrieverTool` 序列，mini 收 `{名称: 检索器}` 字典。 |
| 选择器 | Selector | 从候选元数据 + 查询文本选出一个（或多个）；真实 `LLMSingleSelector` 解析 JSON `[{"choice": n, "reason": "..."}]`，mini 正则取首个合法整数。 |
| 相似度后处理器 | SimilarityPostprocessor | 保留 `score >= similarity_cutoff` 的节点；本案例阈值 `0.2`，两侧一致。 |
| 压缩精炼合成 | CompactAndRefine | 先由 PromptHelper 把节点装箱，再按箱 refine；LLM 调用次数等于箱数；`ResponseMode.COMPACT` 为 `get_response_synthesizer` 默认模式。 |
| 出处节点 | source_nodes | `Response` 上挂载的检索节点列表，元素为 `NodeWithScore`；本章用 `ref_doc_id or node_id` 导出来源标识。 |
| 上下文对话引擎 | ContextChatEngine | 先检索再把上下文拼进 system prompt 的对话引擎；构造可带 memory 与 prefix messages。 |
| 查询引擎工具 | QueryEngineTool | 把 query engine 包成工具，暴露 `name` 与 `description` 给代理选择；description 直接影响 LLM 选不选这个工具。 |
| ReAct 代理 | ReActAgent | 按 Thought → Action → Action Input → Observation 文本循环决策；`max_iterations` 为轮次上限，本案例真实侧传 5。 |
| 调用计数 | calls | `_support.ScriptedLLM` 的私有列表 `_calls`，每次送 prompt 记一条；整条链预算按五路模型 `len(calls)` 相加。 |

### 三、真实源码逐段讲解

**真实源码在哪、mini 对应在哪**：真实链路涉及 `retrievers/router_retriever.py`、`query_engine/retriever_query_engine.py`、`response_synthesizers/factory.py`、`chat_engine/context.py`、`tools/query_engine.py`、`agent/workflow/react_agent.py`、`evaluation/faithfulness.py`；mini 对应 `retrievers.py`、`postprocessors.py`、`synthesize.py`、`chat_engine.py`、`tools.py`、`agents.py`、`evaluation.py`。

**语料与过滤**：案例基础语料是 `_support.COST_CORPUS` 六篇虚构成本文档（线束、材料、BOM、报价、预测、物流各一），再补三篇 EXTRA（`d_harness2` 线束、`d_alum2`/`d_alum3` 材料）；按 `cat in ("线束", "材料")` 过滤后入索引的共五篇：线束面两篇、材料面三篇。过滤发生在构造 `Document` 之前，不入索引的 BOM、报价、预测、物流四篇不参与 embedding 与检索。按 metadata 而不是按文本人工分面，是为了让后续 `MetadataFilter` 与路由选择器都能复用结构化字段：线上语料扩大后，新文档只要带上 `cat` 标签就能进对应语义面，不需要改检索代码。案例里线束面两篇（`d_harness`、`d_harness2`）、材料面三篇（`d_alum`、`d_alum2`、`d_alum3`），两个索引分别构建，互相之间不共享向量空间；跨面问题需要代理层或路由层先选面，不能靠单索引的相似度跨类召回。

**第一段：真实路由检索器的构造契约**。`RouterRetriever` 继承 `BaseRetriever`，构造参数是 `selector` 与 `retriever_tools`：工具序列里每个 `RetrieverTool` 携带检索器本体与元数据，检索器列表与元数据列表分别抽出保存：

**`llama-index-core/llama_index/core/retrievers/router_retriever.py · 第 20–47 行`（真实源码）**

```python
class RouterRetriever(BaseRetriever):
    """
    Router retriever.

    Selects one (or multiple) out of several candidate retrievers to execute a query.

    Args:
        selector (BaseSelector): A selector that chooses one out of many options based
            on each candidate's metadata and query.
        retriever_tools (Sequence[RetrieverTool]): A sequence of candidate
            retrievers. They must be wrapped as tools to expose metadata to
            the selector.

    """

    def __init__(
        self,
        selector: BaseSelector,
        retriever_tools: Sequence[RetrieverTool],
        llm: Optional[LLM] = None,
        objects: Optional[List[IndexNode]] = None,
        object_map: Optional[dict] = None,
        verbose: bool = False,
    ) -> None:
        self._llm = llm or Settings.llm
        self._selector = selector
        self._retrievers: List[BaseRetriever] = [x.retriever for x in retriever_tools]
        self._metadatas = [x.metadata for x in retriever_tools]
```

`_retrieve` 流程是：选择器按候选元数据与 query 选出 choice，再取对应检索器的结果。本案例选择器由 `LLMSingleSelector.from_defaults(llm=r_sel)` 构造，脚本返回 JSON `[{"choice": 1, "reason": "线束面"}]`。选择器的输入是候选元数据（名称、描述）加查询文本，输出是 choice 序号加 reason；真实 `LLMSingleSelector` 把候选编号与描述拼成提示词，解析模型返回的 JSON 列表 `[{"choice": n, "reason": "..."}]`，字段缺失或 JSON 非法会抛 `ValueError`。mini 版简化：`RouterRetriever` 收 `retriever_dict` 字典，`LLMSingleSelector` 正则取首个合法整数（脚本返回 `"2"`），解析失败回退到第 0 个。两者的设计取舍一致：候选描述写得越清楚，选择器越不容易选错；描述缺失时选择器只能按编号猜，这也是第 13 章把「工具/候选描述」单列契约的原因。

**选择器基类的字段契约**。两条选择路线共用同一个基类：`core/base/base_selector.py` 里 `SingleSelection` 是带 `index: int`（选中候选序号，从 0 起）与 `reason: str`（选择理由）的选择结果；`MultiSelection` 持 `selections: List[SingleSelection]`，`SelectorResult = MultiSelection` 别名。抽象方法 `select(choices: Sequence[MetadataType], query: QueryType) -> SelectorResult`（L79-84）：`choices` 元素在调用前被包成 `ToolMetadata`（`name`/`description`）供选择器读取，`query` 是查询文本。两条实现路线：`LLMSingleSelector`（`selectors/llm_selectors.py`）走 LLM 提示词 + JSON 解析；`PydanticSingleSelector`（`pydantic_selectors.py:40`）/`PydanticMultiSelector`（:103）走结构化输出 schema。本案例用前者，脚本回 JSON `[{"choice": 1, "reason": "线束面"}]`。

**第二段：RetrieverQueryEngine 组装检索—后处理—合成**。查询引擎持有检索器、合成器与后处理器列表；合成器缺省由 `get_response_synthesizer` 补建，后处理器缺省为空列表：

**`llama-index-core/llama_index/core/query_engine/retriever_query_engine.py · 第 37–55 行`（真实源码）**

```python
    def __init__(
        self,
        retriever: BaseRetriever,
        response_synthesizer: Optional[BaseSynthesizer] = None,
        node_postprocessors: Optional[List[BaseNodePostprocessor]] = None,
        callback_manager: Optional[CallbackManager] = None,
    ) -> None:
        self._retriever = retriever
        self._response_synthesizer = response_synthesizer or get_response_synthesizer(
            llm=Settings.llm,
            callback_manager=callback_manager or Settings.callback_manager,
        )

        self._node_postprocessors = node_postprocessors or []
        callback_manager = (
            callback_manager or self._response_synthesizer.callback_manager
        )
        for node_postprocessor in self._node_postprocessors:
            node_postprocessor.callback_manager = callback_manager
```

查询顺序是先 `retriever.retrieve`，再逐个跑 `node_postprocessors`，最后交给合成器 `synthesize`。本案例显式传入：合成器 `get_response_synthesizer(llm=r_synth, response_mode=ResponseMode.COMPACT)`，后处理器 `[SimilarityPostprocessor(similarity_cutoff=0.2)]`。

**第三段：案例真实侧链路组装（demo 片段）**。下面这段是案例脚本里真实侧从建索引到代理答题的主体，对应快照第 3–9 行：

**`demos/demo_29_capstone_cost_kb.py · 第 71–90 行`（mini 内核）**

```python
    h_idx = VectorStoreIndex.from_documents(
        [Document(doc_id=d["id"], text=d["text"], metadata={"cat": d["cat"]}) for d in harness_rows])
    a_idx = VectorStoreIndex.from_documents(
        [Document(doc_id=d["id"], text=d["text"], metadata={"cat": d["cat"]}) for d in alum_rows])
    r_h_ret = h_idx.as_retriever(similarity_top_k=2)
    r_a_ret = a_idx.as_retriever(similarity_top_k=2)
    r_rr = RouterRetriever(
        selector=LLMSingleSelector.from_defaults(llm=r_sel),
        retriever_tools=[
            RetrieverTool.from_defaults(r_h_ret, name="线束面", description="线束选型与成本"),
            RetrieverTool.from_defaults(r_a_ret, name="材料面", description="材料选型与成本"),
        ], llm=r_sel)
    r_synthesizer = get_response_synthesizer(llm=r_synth, response_mode=ResponseMode.COMPACT)
    r_qe = RetrieverQueryEngine(
        retriever=r_rr, response_synthesizer=r_synthesizer,
        node_postprocessors=[SimilarityPostprocessor(similarity_cutoff=0.2)])
    r_resp = r_qe.query("线束单价受什么影响")
    r_source = [getattr(n.node, "ref_doc_id", None) or n.node.node_id for n in r_resp.source_nodes]
    kv("知识库回答", r_resp.response)
    kv("source_nodes", r_source)
```

链路要点：1）两个索引分别由线束面、材料面文档构建；2）两个检索器 `similarity_top_k=2`；3）路由检索器挂两个 `RetrieverTool`；4）查询引擎用 CompactAndRefine + 0.2 阈值过滤；5）`r_qe.query("线束单价受什么影响")` 得到首答，`source_nodes` 按 `ref_doc_id or node_id` 导出；6）随后 `ContextChatEngine.from_defaults(retriever=r_rr, llm=r_chat)` 做追问；7）查询引擎被包成 `QueryEngineTool`（name `kb`，description「成本知识库（线束与材料）」）；8）`ReActAgent(tools=[r_kb], llm=r_react, streaming=False)` 在 Workflow 事件循环里 `run(user_msg="线束单价", max_iterations=5)`；9）最后 `FaithfulnessEvaluator(r_eval).evaluate_response(query="线束", response=r_resp)` 评测。

这条链路的可观察结果一一对应快照：首答来自线束面合成，`source_nodes` 导出为 `['d_harness', 'd_harness2']`（快照第 4 行），说明路由选中线束面、两篇线束节点都通过了 0.2 阈值；追问环节由 `ContextChatEngine` 再检索一次并带上记忆，回答补上线束成本结构（第 5 行）；代理环节不直接碰索引，只通过 `kb` 工具拿到查询引擎的结果，两轮脚本化决策后给出 `线束单价 12.5 元`（第 6 行）；评测环节独立于答题链，只对首答做忠实度判定（第 7–8 行）。把链路拆成这五段，是为了定位故障时能分清：是选错面、检索被滤空、合成跑偏、记忆丢上下文，还是代理没调工具。

**第四段：mini 路由检索器字典契约**。mini 侧构造同构，但候选载体是字典：

**`mini_llamaindex/retrievers.py · 第 231–241 行`（mini 内核）**

```python
    def __init__(
        self,
        selector: BaseSelector,
        retriever_dict: dict[str, BaseRetriever],
        default_retriever: Optional[str] = None,
    ) -> None:
        super().__init__()
        self._selector = selector
        self._retriever_dict = dict(retriever_dict)
        self._default_retriever = default_retriever
        self.last_selection: tuple[Optional[str], str] = (None, "")
```

`last_selection` 是 mini 暴露的可观测字段，记录本次选择的候选名与原因串；真实侧等价信息在选择器结果对象里。mini 查询引擎直接 `RetrieverQueryEngine(retriever=m_rr, node_postprocessors=[m.SimilarityPostprocessor(0.2)])`，合成器取缺省 CompactAndRefine。

**第五段：mini ReAct 同步文本循环**。mini 代理是同步文本循环：每轮把系统提示与历史消息交给 LLM，解析 Action/Answer；找到工具就调用并回填 Observation，找不到工具回退 `Tool '...' not found.`：

**`mini_llamaindex/agents.py · 第 97–135 行`（mini 内核）**

```python
    def run(self, user_msg: str) -> str:
        messages: list[ChatMessage] = [
            ChatMessage(role="system", content=self._system_prompt()),
            ChatMessage(role="user", content=user_msg),
        ]
        last_text = ""

        for iteration in range(self.max_iterations):
            out = self.llm.chat(messages).message.content
            last_text = out
            parsed = ReActOutputParser().parse(out, self.tool_names)

            if parsed[0] == "response":
                self.last_iterations = iteration + 1
                self.trace.append({"response": parsed[1]})
                return parsed[1]

            _, (tool_name, args) = parsed
            tool = self._find_tool(tool_name)
            if tool is None:
                observation = f"Tool '{tool_name}' not found."
                raw_output: Any = None
            else:
                tool_output = tool.call(**args)
                observation = tool_output.content
                raw_output = tool_output.raw_output

            self.trace.append({
                "thought": out,
                "action": (tool_name, args),
                "observation": observation,
                "raw_output": raw_output,
            })
            messages.append(ChatMessage(role="assistant", content=out))
            messages.append(ChatMessage(role="user", content=f"Observation: {observation}"))

        self.last_iterations = self.max_iterations
        # 到达上限：force 口径返回最后一轮 LLM 文本（mini 版简化：真实侧走强制停止话术）。
        return last_text or "Agent stopped: max iterations reached."
```

循环上限由 `max_iterations` 控制（构造缺省 5），到达上限时 `force` 口径返回最后一轮 LLM 文本。真实侧对应 `ReActAgent` 跑在 Workflow 事件循环（async handler），带工具错误重试与格式化器；mini 无这些。本案例脚本化代理两轮收敛：第一轮 `Thought: 查知识库 / Action: kb / Action Input: {"query": "线束单价"}`，第二轮 `Thought: 已有依据 / Answer: 线束单价 12.5 元`。两侧代理的差异不仅是同步/异步：真实 Workflow 版带工具错误重试、系统提示格式化器与多轮上下文管理，解析失败可以回到 LLM 重试；mini 同步循环把解析失败回退成 `{"input": raw}` 字典、工具找不到回退固定 observation，不抛错也不重试。因此案例断言比的是外部结果（答案、出处、判定），而不是内部循环结构；运行形态差异已记入快照第 24 行的已知差异。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_29_capstone_cost_kb
```

快照：`outputs/expected/demo_29_capstone_cost_kb.txt`。

1）真实侧（快照第 3–9 行）：知识库回答 `依据知识库：线束单价 12.5 元。`；`source_nodes: ['d_harness', 'd_harness2']`；对话引擎追问 `补充：端子与连接器约占低压线束三成。`；代理答题 `线束单价 12.5 元`；Faithfulness `passing: True`、`score: 1.0`；整条链 LLM 调用总数 `9`。
2）mini 侧（快照第 12–18 行）：知识库回答、source_nodes、追问、代理答题与真实侧逐字一致；mini Faithfulness `True / 1.0`；整条链 LLM 调用总数 `9`。
3）一致性断言（快照第 21–23 行）：知识库首条来源一致、代理答题一致、忠实度判定一致，均为 `True`。
4）已知差异（快照第 24 行）：真实 `RouterRetriever` 收 `RetrieverTool` 列表、选择器解析 JSON `[{choice, reason}]`，mini 收字典、选择器正则取首个整数；真实 `ContextChatEngine.from_defaults` 可带 memory/prefix 缺省值，mini 构造即给默认 memory；真实 ReActAgent 跑在 Workflow 事件循环，mini 是同步文本循环；两侧合成器均为 CompactAndRefine，相似度过滤阈值同为 0.2。

**链路收束表**：每个环节对应哪一章、哪个组成、哪条典型失败模式。

| 链路环节 | 真实对象 | 组成 / 章节 | 典型失败模式（详见第 31 章） |
|---|---|---|---|
| 语料构造与 metadata 挂接 | `Document(doc_id, text, metadata={"cat": ...})` | 组成 1/2，第 2–5 章 | filter 写错字段导致过滤后为空 |
| 语义面过滤 | `cat in ("线束", "材料")` | 组成 1，第 3 章 | metadata 键名与过滤器 key 不一致 |
| 建索引 | `VectorStoreIndex.from_documents` | 组成 3/4，第 6–8 章 | 切分过碎、hash 漂移 |
| 路由选择 | `LLMSingleSelector` + `RouterRetriever` | 组成 7，第 13 章 | 路由错选：选择器解析失败、工具描述不清 |
| 检索 | `as_retriever(similarity_top_k=2)` | 组成 6，第 12 章 | top_k 与 cutoff 打架导致召回为空 |
| 后处理 | `SimilarityPostprocessor(0.2)` | 组成 8，第 15 章 | 阈值过高把全部节点滤掉 |
| 合成 | `CompactAndRefine` | 组成 9，第 19 章 | compact 装箱丢句子 |
| 出处 | `response.source_nodes` | 组成 9，第 20 章 | 检索为空时合成器仍自由作答 |
| 追问记忆 | `ContextChatEngine` | 组成 10，第 22 章 | memory 截断丢首轮 |
| 工具封装 | `QueryEngineTool(name, description)` | 组成 11，第 23 章 | description 过粗导致代理不选工具 |
| 代理决策 | `ReActAgent(max_iterations=5)` | 组成 11，第 24 章 | agent 不收敛、反复 Action 不到 Answer |
| 评测 | `FaithfulnessEvaluator` | 组成 12，第 28 章 | YES/NO 解析口径偏差 |

### 五、自测题与答案

1）机制题：本案例为什么要为线束面、材料面分别建索引，而不是建一个索引再检索？
答：两个语义面对应两组 metadata 与检索上下文，`RouterRetriever` 需要在候选检索器上做选择；分面建索引后，选择器挑中哪一面就只在该面内检索，避免跨面噪声。真实侧候选是 `RetrieverTool` 序列（`router_retriever.py#L35-L47`），mini 侧是 `retriever_dict` 字典（`mini_llamaindex/retrievers.py#L231-L241`）。

2）机制题：整条链 LLM 调用总数 9 是怎么统计出来的？为什么不能把检索次数也算进去？
答：统计口径是五路脚本化模型（选择器、首答合成、追问、ReAct、评测）各自 `len(calls)` 相加，快照两侧均为 `9`（第 9、18 行）。embedding 次数走 Embedding 通道、不计入 LLM calls；检索本身不调用 LLM。案例里每一路都是离线 `ScriptedLLM`，`calls` 逐条记录送给模型的 prompt。

3）排障题：案例把阈值从 0.2 调到 0.9 后，`source_nodes` 变成空列表，但知识库仍输出了一段文字，可能发生了什么？
答：先 `SimilarityPostprocessor` 按 0.9 过滤后节点被滤空，检索到的上下文为空；CompactAndRefine 合成器在上下文为空时不会主动说不知道，仍会按 prompt 生成自由文本。排查顺序：先看后处理前后节点数与 score，再看 `source_nodes` 是否为空，最后对照合成模板。这正是第 20 章讲的「检索不到不等于答案可溯源」。

4）面试追问：`QueryEngineTool` 的 description 写得不好，代理侧会出现什么现象？
答：代理每轮依赖工具的 name/description 决定是否调用、调用哪个；description 过粗或缺失，LLM 可能不选该工具直接作答，或选错工具。真实契约见第 23 章 `ToolMetadata`（`tools/types.py`），本案例 description 为「成本知识库（线束与材料）」（`demos/demo_29_capstone_cost_kb.py#L96`）。

5）机制题：真实侧与 mini 侧的代理运行形态差异是什么？案例断言为什么还能判定一致？
答：真实 `ReActAgent` 跑在 Workflow 事件循环（async handler），带工具错误重试与格式化器；mini 是同步文本循环，解析失败回退字典不抛错（`mini_llamaindex/agents.py#L44-L66、L104-L135`）。案例比较的是外部可观察结果：首答、source_nodes、追问、代理答题与忠实度判定逐项一致（快照第 21–23 行），运行形态差异记入已知差异（第 24 行）。

## 第 30 章 与 Haystack / LangChain / RAGFlow / WeKnora 对照

### 一、本章目标与前置

1）用全书固定的十二组成清单作为统一对照轴，把 LlamaIndex 与 Haystack、LangChain、RAGFlow、WeKnora 放到同一坐标系里：每个系统在「数据基元、摄取切分、向量化、索引、存储、检索、查询变换、后处理、合成、记忆、工具代理、工作流/可观测/评测」上各是什么形态。
2）对照内容以案例内置常量表为准（`demo_30_compare_harnesses.py` 的 `COMPARE` 列表，快照第 3–15 行），不联网核对外部框架最新版本；外部框架列只讲公开机制与设计取舍，不评价优劣。
3）用真实源码三条断言验证「表里说的 LlamaIndex 侧结论在源码里查得到」：`Workflow.__module__`、`RouterQueryEngine` 可导入、五种合成模式映射。
4）对照 mini 侧导出：`Workflow`、`ReActAgent`、`QueryEngineTool` 均在 mini 顶层导出，两侧 Workflow 内核同名。
5）前置章节：第 1 章（12 组成全景）、第 13 章（路由）、第 19 章（五种合成模式）、第 26 章（Workflow）、第 28 章（可观测评测）。本章案例为 `demo_30_compare_harnesses.py`。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 组件 | Component | Haystack 概念：Loader/Embedder/Retriever/Ranker/Generator 等可插拔节点，Pipeline 内串联。 |
| Runnable | Runnable | LangChain 概念：LCEL 可组合单元，链输入输出多为 dict 或文档列表；LangGraph 是其上的状态图编排。 |
| Pipeline | Pipeline / DAG | Haystack 的有向无环图编排，组件按数据依赖接线；RAGFlow 侧称任务流水线。 |
| DeepDoc | DeepDoc | RAGFlow 的文档解析层，负责 PDF/表格/FAQ 等版面抽取，产出 chunk 模板。 |
| 切片 | Slice / chunk | WeKnora 的三级文档模型之一（文档/块/切片），切片绑定检索与评测元数据。 |
| 合成模式映射 | ResponseMode mapping | `get_response_synthesizer(response_mode=...)` 到合成器类的映射；本案例实测五种：refine/compact/tree_summarize/simple_summarize/accumulate。 |
| 对照轴 | Comparison axis | 本书十二组成；对照时不换轴，避免「拿 Haystack 的 Pipeline 比 LlamaIndex 的 Agent」这类错位比较。 |

### 三、真实源码逐段讲解

**五套系统一句话定位**：
1）LlamaIndex：以 Document/Node/NodeWithScore/QueryBundle 一等数据模型贯穿全链，按检索—合成—对话—代理分层的 RAG 框架。
2）Haystack：Pipeline DAG 串联 Component，组件间以 Document 流传递，Embedder/Retriever/Ranker/Generator 均可插拔。
3）LangChain：LCEL Runnable 组合链 + LangGraph 状态图编排，抽象接口对接各类 VectorStore 与模型。
4）RAGFlow：以 DeepDoc 解析与 chunk 模板为核心的工程化 RAG 产品，内置混合检索、任务流水线与日志审计。
5）WeKnora：文档理解 + 检索评测闭环的开源 RAG 框架，文档/块/切片三级模型绑定检索与评测元数据。

对照时先明确三条边界：其一，外部框架列内容来自公开机制概述，案例未联网核对其最新版本，快照第 30 行已注明选型以各自官方文档为准；其二，对照表不评价优劣，只描述「该环节由什么对象承担、数据怎么流动」；其三，同一环节在不同框架里的抽象层级可能不同——有的把合成做成可插拔组件，有的把合成写进链模板，这种差别是设计取舍，不是功能缺失。证据等级上还要再划一刀：LlamaIndex 侧每行结论都有锁定源码锚点可回溯（本章第四段三条断言），而 Haystack / LangChain / RAGFlow / WeKnora 四列在本教程内无源码副本、无快照逐条断言，属于机制定位级证据，等级低于源码锚点，不能当成同等深度的选型依据；需要二次核实的入口方向是各框架官方文档的对应章节（Haystack Component/Pipeline 文档、LangChain Runnable/LangChain/Eval 文档、RAGFlow 检索与评测说明、WeKnora 文档切片与检索评测章节），本教程不联网、不替读者下选型结论。

**按十二组成逐行对照**（内容取自案例内置常量，快照第 3–15 行）：

| 组成 | LlamaIndex | Haystack | LangChain | RAGFlow | WeKnora |
|---|---|---|---|---|---|
| 1 数据基元 Schema | Document/Node/NodeWithScore/QueryBundle 一等模型，扁平 metadata 贯穿全链 | Document dataclass（content/meta/embedding），组件间以 Document 流传递 | Document(page_content, metadata) 轻量结构，链输入输出多为 dict 或文档列表 | 以 chunk 为核心记录（页码/标签/向量），字段由 DeepDoc 抽取 | 文档/块/切片三级模型，切片绑定检索与评测元数据 |
| 2 摄取与切分 | Readers + IngestionPipeline + SentenceSplitter 等 node_parser，变换链可组合 | DocumentLoaders + PreProcessor 清洗切分，Pipeline 节点串联 | DocumentLoader + TextSplitter，切分可挂 Runnable 链 | 内置 DeepDoc 解析 + chunk 模板（表格/PDF/FAQ） | 文档解析与分块策略按知识库类型可配 |
| 3 向量化 Embedding | Embedding 接口 + Settings.embed_model，向量与检索解耦 | Embedder/EmbeddingRetriever 组件，嵌入模型可插拔 | Embeddings 抽象接口，VectorStore 持有嵌入模型 | 对接多模型嵌入服务，入库批量向量化 | 嵌入模型按知识库配置，向量可写入 |
| 4 索引编制 | Vector/Summary/KeywordTable/DocumentSummary 多类 Index | 索引形态由检索器类型决定，DocumentStore 承载 | VectorStore 抽象（FAISS/Chroma…）+ 文档写入封装 | 按知识库建向量集，chunk 与文档版本绑定 | 知识库级索引，向量+关键词混合建索引 |
| 5 存储与持久化 | docstore/index_store/vector_store 分层，可接外部向量库 | DocumentStore 持久化（SQLite/ES…），检索器直连 | VectorStore 实现 + 序列化，记忆与向量库分离 | 文档库/块库/任务库落库，带版本与解析状态 | 文档元数据与向量持久化，支持重建 |
| 6 检索 Retrieval | BaseRetriever + Vector/Summary/Keyword/Router/Fusion 检索器 | BM25/Embedding Retriever，Pipeline 内可多路汇合 | Retriever 抽象 + as_retriever()，可组合 MultiQuery/Ensemble | 混合检索（向量/关键词/重排），按模板召回块 | 多路召回 + 重排，结果带相关性分 |
| 7 查询变换 | QueryTransform/HyDE/SubQuestion/Router 变换 | QueryExpansion/Transformer 组件改写查询 | QueryTransformer Runnable，子问题分解可挂链 | 查询侧模板与关键词扩展，模板驱动 | 查询改写/召回策略可配 |
| 8 后处理与重排 | BaseNodePostprocessor（Similarity/Keyword/Rerank/Metadata 替换） | Ranker 组件（Transformer/LLM rerank）过滤排序 | reranker 包装为 Runnable，后处理函数挂链尾 | 召回后重排模型精排，按相关度截断 | 重排器过滤低分块 |
| 9 回答合成 | Refine/CompactAndRefine/TreeSummarize/SimpleSummarize/Accumulate | Generator 组件以检索上下文拼 prompt 生成答案 | chain/Runnable 拼 prompt → LLM，合成逻辑在链内 | 模板化 prompt 生成，引用块回填 | 上下文拼装 + LLM 生成，可带引用 |
| 10 对话与记忆 | ChatMemoryBuffer + Context/Simple/Condense ChatEngine | Memory 组件 + ChatGenerator，历史显式存取 | Memory 抽象 + LCEL 链，会话状态可外置 | 会话/消息历史落库，多轮上下文可配 | 会话记忆与检索上下文绑定 |
| 11 工具与代理 | Tool/FunctionTool/QueryEngineTool + ReAct/FunctionAgent/AgentWorkflow | Agent 组件 + Tools，Pipeline 内工具调用循环 | Tool + Agent/LCEL/LangGraph 编排，节点图驱动 | 工作流编排问答，工具调用偏应用层 | 检索代理与工具链可挂接 |
| 12 工作流/可观测/评测 | Workflow 事件图 + instrumentation dispatcher + evaluation 评测器 | Pipeline DAG 编排 + tracing（OpenTelemetry），评测靠组件指标 | LangGraph 状态图 + callback/observability，Eval 独立套件 | 任务流水线 + 日志审计，评测偏召回命中率 | 检索评测闭环（命中/相关度），流程可观测 |

读这张表可以分三组看：数据侧（组成 1–5）比基元模型、摄取切分、向量与存储如何分层；检索侧（组成 6–9）比召回入口、查询改写、后处理重排与答案合成；智能体侧（组成 10–12）比记忆状态、工具代理与编排评测。LlamaIndex 的特点是把基元模型与检索/合成分层暴露得最细，合成模式成为一等枚举；Haystack 以组件接线为中心，Document 是贯穿组件流的载体；LangChain 以 Runnable 为组合单元，复杂编排交给 LangGraph 状态图；RAGFlow 偏产品化流水线，DeepDoc 解析与 chunk 模板是其前置重点；WeKnora 强调切片元数据与检索评测闭环。

**第一段：合成器工厂的默认模式与映射**。`get_response_synthesizer` 的 `response_mode` 缺省为 `ResponseMode.COMPACT`；工厂把模式枚举映射到具体合成器类：

**`llama-index-core/llama_index/core/response_synthesizers/factory.py · 第 38–50 行`（真实源码）**

```python
def get_response_synthesizer(
    llm: Optional[LLM] = None,
    prompt_helper: Optional[PromptHelper] = None,
    chat_prompt_helper: Optional[ChatPromptHelper] = None,
    text_qa_template: Optional[BasePromptTemplate] = None,
    refine_template: Optional[BasePromptTemplate] = None,
    summary_template: Optional[BasePromptTemplate] = None,
    simple_template: Optional[BasePromptTemplate] = None,
    chat_content_qa_template: Optional[BasePromptTemplate] = None,
    chat_content_refine_template: Optional[BasePromptTemplate] = None,
    chat_summary_template: Optional[BasePromptTemplate] = None,
    response_mode: ResponseMode = ResponseMode.COMPACT,
    callback_manager: Optional[CallbackManager] = None,
```

模式分支起始行逐行核对（`factory.py`）：`REFINE` L90 → `Refine`、`COMPACT` L107 → `CompactAndRefine`、`TREE_SUMMARIZE` L124 → `TreeSummarize`、`SIMPLE_SUMMARIZE` L138 → `SimpleSummarize`、`ACCUMULATE` L159 → `Accumulate`；另含 `GENERATION` L149、`COMPACT_ACCUMULATE` L172 等分支。前两个分支在 L90–L123，后三个目标分支在 L124–L171，两段 include 分别截到。这是对照表第 9 行 LlamaIndex 列的源码依据；其他框架在合成这一组成上多为「组件/Runnable 拼 prompt 生成」，不暴露这套逐模式的调用次数语义。

**`llama-index-core/llama_index/core/response_synthesizers/factory.py · 第 90–123 行`（真实源码）**

```python
    if response_mode == ResponseMode.REFINE:
        return Refine(
            llm=llm,
            callback_manager=callback_manager,
            prompt_helper=prompt_helper,
            chat_prompt_helper=chat_prompt_helper,
            text_qa_template=text_qa_template,
            refine_template=refine_template,
            chat_content_qa_template=chat_content_qa_template,
            chat_content_refine_template=chat_content_refine_template,
            output_cls=output_cls,
            streaming=streaming,
            structured_answer_filtering=structured_answer_filtering,
            program_factory=program_factory,
            verbose=verbose,
            multimodal=multimodal,
        )
    elif response_mode == ResponseMode.COMPACT:
        return CompactAndRefine(
            llm=llm,
            callback_manager=callback_manager,
            prompt_helper=prompt_helper,
            chat_prompt_helper=chat_prompt_helper,
            text_qa_template=text_qa_template,
            refine_template=refine_template,
            chat_content_qa_template=chat_content_qa_template,
            chat_content_refine_template=chat_content_refine_template,
            output_cls=output_cls,
            streaming=streaming,
            structured_answer_filtering=structured_answer_filtering,
            program_factory=program_factory,
            verbose=verbose,
            multimodal=multimodal,
        )
```

**`llama-index-core/llama_index/core/response_synthesizers/factory.py · 第 124–171 行`（真实源码）**

```python
    elif response_mode == ResponseMode.TREE_SUMMARIZE:
        return TreeSummarize(
            llm=llm,
            callback_manager=callback_manager,
            prompt_helper=prompt_helper,
            chat_prompt_helper=chat_prompt_helper,
            summary_template=summary_template,
            chat_summary_template=chat_summary_template,
            output_cls=output_cls,
            streaming=streaming,
            use_async=use_async,
            verbose=verbose,
            multimodal=multimodal,
        )
    elif response_mode == ResponseMode.SIMPLE_SUMMARIZE:
        return SimpleSummarize(
            llm=llm,
            callback_manager=callback_manager,
            prompt_helper=prompt_helper,
            chat_prompt_helper=chat_prompt_helper,
            text_qa_template=text_qa_template,
            chat_content_qa_template=chat_content_qa_template,
            streaming=streaming,
            multimodal=multimodal,
        )
    elif response_mode == ResponseMode.GENERATION:
        return Generation(
            llm=llm,
            callback_manager=callback_manager,
            prompt_helper=prompt_helper,
            chat_prompt_helper=chat_prompt_helper,
            simple_template=simple_template,
            streaming=streaming,
            multimodal=multimodal,
        )
    elif response_mode == ResponseMode.ACCUMULATE:
        return Accumulate(
            llm=llm,
            callback_manager=callback_manager,
            prompt_helper=prompt_helper,
            chat_prompt_helper=chat_prompt_helper,
            text_qa_template=text_qa_template,
            chat_content_qa_template=chat_content_qa_template,
            output_cls=output_cls,
            streaming=streaming,
            use_async=use_async,
            multimodal=multimodal,
        )
```

**第二段：RouterQueryEngine 是路由在查询引擎层的形态**。对照表第 7、11 行提到 Router 与工具封装，真实侧 `RouterQueryEngine` 收选择器与 `QueryEngineTool` 序列，选出一个候选 query engine 执行：

**`llama-index-core/llama_index/core/query_engine/router_query_engine.py · 第 95–112 行`（真实源码）**

```python
class RouterQueryEngine(BaseQueryEngine):
    """
    Router query engine.

    Selects one out of several candidate query engines to execute a query.

    Args:
        selector (BaseSelector): A selector that chooses one out of many options based
            on each candidate's metadata and query.
        query_engine_tools (Sequence[QueryEngineTool]): A sequence of candidate
            query engines. They must be wrapped as tools to expose metadata to
            the selector.
        summarizer (Optional[TreeSummarize]): Tree summarizer to summarize sub-results.

    """

    def __init__(
        self,
```

注意它与第 13 章讲的 `RouterRetriever` 分层不同：前者路由到 query engine，后者路由到 retriever；两者都把候选包成工具以暴露元数据给选择器。`RouterQueryEngine` 还带可选 `summarizer`，多个候选都被选中时汇总子结果；mini 未实现 `RouterQueryEngine`（见 mini_deltas 组成 6–8），对照时这一组成只在真实侧成立。三条源码断言对应对照表的三处 LlamaIndex 侧结论：Workflow 实体位置（第 12 行）、路由查询引擎可导入（第 7、11 行）、五种合成模式映射（第 9 行），保证表内说法能在锁定源码里逐条查到，而不是文档口径。

**第三段：mini 顶层导出对照**。mini 侧把 Workflow、ReActAgent、QueryEngineTool 一并在 `__init__.py` 导出，保证两条轨道在代理与工具层同名可查：

**`mini_llamaindex/__init__.py · 第 206–210 行`（mini 内核）**

```python
    "Event", "StartEvent", "StopEvent", "Context", "Workflow", "WorkflowRuntimeError", "step",
    "ReActAgent", "ReActOutputParser", "FunctionAgent", "AgentWorkflow", "ScriptedFunctionLLM",
    "Span", "EventHandler", "Dispatcher", "get_dispatcher", "reset_dispatcher",
    "InMemorySpanHandler",
    "FaithfulnessEvaluator", "RelevancyEvaluator", "RetrieverEvaluator",
```

这一段导出对照的意义在于：框架选型时「代理与工具能不能脱离框架独立替换」是一个常见问题。LlamaIndex 侧工具与代理对象围绕基元模型展开，query engine 可以直接包成工具；mini 侧同名导出保证教学内核与真实侧的对象命名一致，读源码时可以先在 mini 里看字段形状，再回真实侧看抽象层。对照表中其他四套系统在这一组成上的形态只描述公开机制：Haystack 的 Agent 组件在 Pipeline 内循环调工具，LangChain 的 Tool 配 LangGraph 节点图驱动，RAGFlow 工具调用偏应用层，WeKnora 检索代理与工具链可挂接；这些描述不构成选型结论。

### 四、动手验证

命令：

```powershell
python demos\run_all.py --check demo_30_compare_harnesses
```

快照：`outputs/expected/demo_30_compare_harnesses.txt`。

1）对照表（快照第 3–15 行）：`COMPARE` 共 12 行，与十二组成一一对应；第 28 行断言「对照表共 12 组成」为 `True`。
2）源码断言 1（快照第 18–19 行）：`Workflow.__module__` 为 `workflows.workflow`，实体位于独立 workflows 包，判定 `True`。
3）源码断言 2（快照第 20 行）：`RouterQueryEngine` 可从 `llama_index.core.query_engine` 导入，为 `True`。
4）源码断言 3（快照第 21–22 行）：五模式映射实测为 `{'refine': 'Refine', 'compact': 'CompactAndRefine', 'tree_summarize': 'TreeSummarize', 'simple_summarize': 'SimpleSummarize', 'accumulate': 'Accumulate'}`，与表内一致，`True`。
5）mini 导出（快照第 25–27、29 行）：mini 侧导出 `Workflow`、`ReActAgent`、`QueryEngineTool` 均为 `True`；两侧 Workflow 内核同名（`RealWorkflow.__name__ == m.Workflow.__name__`）为 `True`。
6）口径说明（快照第 30 行）：本表为机制定位对照，不评价优劣；真实 Workflow 实体在独立包 `llama-index-workflows`（模块名 `workflows.workflow`），mini 实体在 `mini_llamaindex.workflow`；外部框架列内容为公开机制概述，未联网核对其最新版本，选型时以各自官方文档为准。

补充阅读这组断言的方式：断言 1 验证「壳在 core、真身在独立包」这条全书口径在 Workflow 上成立；断言 2 验证路由查询引擎在顶层 `query_engine` 命名空间可导入；断言 3 把工厂实测的类名与对照表第 9 行逐字对齐。三条都属于「表内 LlamaIndex 侧结论可回溯到源码」的证据，不涉及对外部框架版本的核实。

### 五、自测题与答案

1）机制题：为什么对照必须固定十二组成这根轴？
答：不同框架的组织单位不同——Haystack 按 Component/Pipeline，LangChain 按 Runnable/图，RAGFlow 按任务流水线，WeKnora 按知识库；直接比名词会错位。固定十二组成后，每一行回答的都是「这一环节在该框架里由什么对象承担」，对照表快照第 3–15 行即按此轴铺开。

2）机制题：`Workflow.__module__ == "workflows.workflow"` 说明什么？
答：说明 Workflow 实体不在 `llama-index-core` 内，而在独立包 `llama-index-workflows`（快照第 18–19 行）；`core/workflow/*.py` 是再导出壳。这与第 26 章口径一致，选型时要注意 core 包之外还有引擎依赖。

3）排障题：对照表里写「LlamaIndex 合成有五种模式」，在 LangChain/RAGFlow 列找不到对应模式枚举，是否说明它们不支持多轮精炼合成？
答：不能这么推断。其他框架把合成逻辑放在链或模板内，不暴露逐模式的枚举与调用次数语义；机制差异是「模式是否成为一等抽象」，不是「能不能精炼」。对照表只描述各框架承担合成环节的形态，不做能力优劣判定（快照第 30 行口径）。

4）面试追问：Haystack 的 Pipeline 与 LangChain 的 LangGraph 在编排取舍上的差别怎么表述？
答：Pipeline/DAG 是静态接线的组件流，强调节点间数据依赖；LangGraph 是状态图，节点读写共享状态，更适合条件分支与多代理循环。LlamaIndex 侧对应物是 Workflow 事件图（事件驱动 + step 分派）加 ReAct/FunctionAgent。三都是编排层，差别在调度单位（组件/Runnable/事件）与状态模型。

5）机制题：mini 侧为什么没有 `RouterQueryEngine`？对照时这一空格怎么处理？
答：mini 版简化未实现 `RouterQueryEngine` 与 `CitationQueryEngine`（mini_deltas 组成 6–8）；mini 有 `RouterRetriever`。对照时第 7 行路由能力在真实侧有 query engine 与 retriever 两层，mini 只保留 retriever 层；案例快照第 20 行只断言真实侧 `RouterQueryEngine` 可导入。

## 第 31 章 代价、失败模式与面试表达

### 一、本章目标与前置

1）按十二组成汇总常见失败模式，每条给「现象 → 根因 → 怎么查」三段式，便于线上排障时逐层定位。
2）汇总十二组成本项：LLM 调用次数、embedding 次数、存储写放大、后处理与代理轮次等，明确哪些数字有快照依据、哪些是设计量。
3）给出 3 分钟讲清十二组成的口述稿，以及 5 个高频追问的答法，追问覆盖字段级契约、失败路径与设计取舍。
4）本章无独立案例：断言复用 `demo_29_capstone_cost_kb.py`（快照第 3–18、21–24 行）与 `demo_30_compare_harnesses.py`（快照第 18–22、25–30 行），可参照 `demo_28_observability_eval.txt` 的事件与评测计数作为成本观察样本。
5）前置章节：第 2–28 章全部；本章是全书收束，不引入新源码实体。

### 二、术语卡

| 术语 | 英文 | 一句话定义（含字段/默认值/单位） |
|---|---|---|
| 失败模式 | Failure mode | 某一层在特定输入/默认值组合下稳定出错的方式；定位到层才能对症调参。 |
| 写放大 | Write amplification | 同一份节点内容在 docstore、index_store、vector_store 等多处各存一份；存储成本随组成数线性放大。 |
| 轮次预算 | Iteration budget | 代理单次 run 允许的 LLM 决策轮次；`max_iterations` 为上限，超限触发停止策略。 |
| 截断 | Truncation | 记忆或上下文超出 token 预算时丢弃旧内容；按 token 数而非消息条数计。 |
| 命中口径 | Matching criterion | 检索评测时期望 id 与召回 id 的匹配规则：真实只按 node_id，mini 双 id。 |
| 早期停止 | Early stopping | 代理到达上限时的处理：`force` 抛错或返回末轮文本，`generate` 再发一次 LLM 生成收尾答案。 |
| 字段级契约 | Field-level contract | 对象构造参数、字段类型、缺省值与返回形状；面试追问时要能报出具体字段而不是概念。 |

### 三、真实源码逐段讲解

**真实源码在哪**：本章失败模式引用的真实锚点分散在第 2–28 章；此处只收两段与「代理不收敛」「记忆截断」直接相关的源码，便于对照 mini 实现。

**第一段：真实代理的早期停止字段**。`BaseWorkflowAgent` 的 `early_stopping_method` 缺省 `force`，可选 `generate`；构造参数还包含 `tools`、`llm`、`streaming`、`timeout` 等：

**`llama-index-core/llama_index/core/agent/workflow/base_agent.py · 第 139–168 行`（真实源码）**

```python
    early_stopping_method: Literal["force", "generate"] = Field(
        default="force",
        description="Method to handle max iterations. 'force' raises an error (default). 'generate' makes one final LLM call to generate a response.",
    )

    def __hash__(self) -> int:
        """
        Hash by identity.

        Pydantic models are unhashable by default, but the workflows runtime keys
        caches (e.g. its serializer WeakKeyDictionary) on the workflow instance,
        so agents need to be usable as dict keys.
        """
        return id(self)

    def __init__(
        self,
        name: str = DEFAULT_AGENT_NAME,
        description: str = DEFAULT_AGENT_DESCRIPTION,
        system_prompt: Optional[str] = None,
        tools: Optional[List[Union[BaseTool, Callable]]] = None,
        tool_retriever: Optional[ObjectRetriever] = None,
        can_handoff_to: Optional[List[str]] = None,
        llm: Optional[LLM] = None,
        initial_state: Optional[Dict[str, Any]] = None,
        state_prompt: Optional[Union[str, BasePromptTemplate]] = None,
        output_cls: Optional[Type[BaseModel]] = None,
        structured_output_fn: Optional[Callable[[List[ChatMessage]], BaseModel]] = None,
        streaming: bool = True,
        early_stopping_method: Literal["force", "generate"] = "force",
```

`force` 到达上限时抛 `WorkflowRuntimeError`，`generate` 会再发一次 LLM 调用生成收尾答案。这个取舍要记住：省 token 选 force，要可用答案选 generate，但 generate 额外多一次 LLM 调用。

**第二段：到达上限的停止分支**。循环里 `num_iterations` 逐轮累加，达到 `max_iterations` 后按 `early_stopping_method` 分流：

**`llama-index-core/llama_index/core/agent/workflow/base_agent.py · 第 534–551 行`（真实源码）**

```python
        max_iterations = await ctx.store.get(
            "max_iterations", default=DEFAULT_MAX_ITERATIONS
        )
        num_iterations = await ctx.store.get("num_iterations", default=0)
        num_iterations += 1
        await ctx.store.set("num_iterations", num_iterations)

        if num_iterations >= max_iterations:
            early_stopping_method = await ctx.store.get(
                "early_stopping_method", default="force"
            )
            if early_stopping_method == "generate":
                return await self._generate_early_stopping_response(ctx, max_iterations)
            else:
                raise WorkflowRuntimeError(
                    f"Max iterations of {max_iterations} reached! Either something went wrong, or you can "
                    "increase the max iterations with `.run(.., max_iterations=...)` "
                    "or use `early_stopping_method='generate'` to generate a final response instead."
```

`DEFAULT_MAX_ITERATIONS = 20`（`base_agent.py:67`）；案例 `demo_29` 真实侧显式传 `max_iterations=5`。mini 侧缺省 5，到达上限返回末轮文本或提示串（`mini_llamaindex/agents.py#L104-L135`），无 generate 分支。

**第三段：mini 记忆截断的可观测字段**。`ChatMemoryBuffer.get` 从最新消息往回取直到预算用完，被丢弃的旧消息条数记到 `last_truncated`：

**`mini_llamaindex/memory.py · 第 77–98 行`（mini 内核）**

```python
    def get(self, initial_token_count: int = 0) -> list[ChatMessage]:
        """从最新一条往回取，直到占用词元超过 ``token_limit - initial_token_count``。

        返回结果保持原始时间顺序；``last_truncated`` 记录本次被丢弃的旧消息条数。
        """
        budget = self.token_limit - initial_token_count
        kept_rev: list[ChatMessage] = []
        used = 0
        dropped = 0
        for message in reversed(self._messages):
            tokens = _content_tokens(message)
            if used + tokens <= budget:
                kept_rev.append(message)
                used += tokens
            elif not kept_rev and tokens > budget:
                # 最新一条就超预算：保留它，但把内容截断到能装下（mini 版简化）。
                kept_rev.append(
                    ChatMessage(role=message.role, content=_truncate_content(message.content, budget))
                )
            else:
                dropped += 1
        self._last_truncated = dropped
```

真实侧 `ChatMemoryBuffer` 单条消息超预算时抛 `ValueError`，mini 是截断内容并记 `last_truncated`（mini_deltas 组成 10）；排查多轮丢失时先看这个字段，而不是先怀疑 LLM 健忘。

**第四段：mini 代理循环与上限**。同步文本循环里每轮一次 LLM 决策，工具找不到走回退 observation，到达 `max_iterations` 退出：

**`mini_llamaindex/agents.py · 第 104–135 行`（mini 内核）**

```python
        for iteration in range(self.max_iterations):
            out = self.llm.chat(messages).message.content
            last_text = out
            parsed = ReActOutputParser().parse(out, self.tool_names)

            if parsed[0] == "response":
                self.last_iterations = iteration + 1
                self.trace.append({"response": parsed[1]})
                return parsed[1]

            _, (tool_name, args) = parsed
            tool = self._find_tool(tool_name)
            if tool is None:
                observation = f"Tool '{tool_name}' not found."
                raw_output: Any = None
            else:
                tool_output = tool.call(**args)
                observation = tool_output.content
                raw_output = tool_output.raw_output

            self.trace.append({
                "thought": out,
                "action": (tool_name, args),
                "observation": observation,
                "raw_output": raw_output,
            })
            messages.append(ChatMessage(role="assistant", content=out))
            messages.append(ChatMessage(role="user", content=f"Observation: {observation}"))

        self.last_iterations = self.max_iterations
        # 到达上限：force 口径返回最后一轮 LLM 文本（mini 版简化：真实侧走强制停止话术）。
        return last_text or "Agent stopped: max iterations reached."
```

### 四、动手验证

本章无独立案例，复用两份快照做断言核对：

1）成本样本（`demo_29_capstone_cost_kb.txt`）：真实侧与 mini 侧整条链 LLM 调用总数均为 `9`（第 9、18 行）；代理答题、source_nodes、忠实度判定两侧一致（第 21–23 行）。
2）事件样本（`demo_28_observability_eval.txt`）：快照第 1 节标题口径为「一次 query 的事件」；脚本在该节先执行 `qe.query(...)`、再由 `ContextChatEngine` 追问一轮（demo_28 脚本 L71–L74），节内共产生事件 `30` 条，分类计数为 llm `12`、query `6`、retrieval `4`、synthesis `4`、embedding `4`（第 3–4 行）；快照未把 llm=12 拆分到两条链路，讲义不另行拆算。评测器每次 `evaluate_response` 触发一次 LLM 判定（第 7–11 行）。
3）对照断言（`demo_30_compare_harnesses.txt`）：Workflow 实体在独立包、RouterQueryEngine 可导入、五模式映射一致，均为 `True`（第 18–22 行）；mini 导出 Workflow/ReActAgent/QueryEngineTool 为 `True`（第 25–27 行）。

**十二组成本项**：

| 组成 | 成本项 | 口径与快照依据 |
|---|---|---|
| 1 Schema | 节点 hash 与 metadata 序列化 | hash 随 text（真实还拼接 metadata）；节点越多，去重与比对成本越高。 |
| 2 摄取切分 | 切分 token 计数与重叠复制 | chunk_overlap 使相邻块文本重复；切分块数 = embedding 次数的上界。 |
| 3 Embedding | 入库 embedding 次数 + 查询 embedding | 入库每块 1 次 embedding，每次查询至少 1 次；不计入 LLM calls。 |
| 4 索引编制 | nodes_dict 与索引结构写入 | 每节点写入索引字典；多索引（如案例双语义面）成本翻倍。 |
| 5 存储 | 三库写放大 | docstore、index_store、vector_store 各存一份；落盘再序列化一次。 |
| 6 检索 | top_k 距离计算 | 「全量扫描」仅适用进程内 SimpleVectorStore（`vector_stores/simple.py:279` 遍历 `embedding_dict.items()` 逐条算相似度）；接外部 ANN 向量库时扫描量级由其索引结构（HNSW/倒排）决定，top_k 只影响返回长度，不改变近似检索的扫描口径。 |
| 7 查询变换 | 额外 LLM 调用 | HyDE/子问题分解先调一次 LLM 生成假设或子问题，再触发后续检索与合成。 |
| 8 后处理 | 过滤零成本；LLMRerank 按批额外 LLM | Similarity/Keyword 过滤只比分数；LLM 重排每个 choice_batch 一次 LLM。 |
| 9 合成 | 合成 LLM 调用次数 | simple=1、refine=N、compact=箱数、accumulate=N（这四模式两侧已对齐）；tree_summarize 未对齐：真实 repack 后 1 次、mini 配对两两合并 3 次（demo_19 快照 L11–L14、L47）。 |
| 10 记忆 | 历史 token 增长与摘要调用 | 消息随轮次变长；SummaryMemory 超限需一次 LLM 摘要；截断丢弃旧消息。 |
| 11 工具代理 | 每轮一次 LLM | ReAct 每轮决策一次；工具调用本身不走 LLM；`max_iterations` 是轮次上限。 |
| 12 工作流/可观测/评测 | 事件收集 + 评测 LLM | 事件分发型开销小；Faithfulness/Relevancy 每次判定一次 LLM（demo_28 第 7–11 行）。 |

读成本表要分清「确定性成本」与「条件性成本」：入库 embedding、三库写入是随语料规模线性增长的确定性成本；LLM 调用集中在合成、查询变换、代理轮次、评测四个条件性环节，受模式选择与收敛速度影响最大。快照里能直接引用的 LLM 数字是 demo_29 整链 9 次（两侧一致）与 demo_28 事件计数 30 条（其中 llm 类 12）；embedding 次数与存储条目数以对应案例快照为准，讲义不做估算。线上优化的顺序通常是先压条件性 LLM 成本（选合成模式、限制代理轮次、精简评测样本），再看检索质量，最后才动存储结构。

**失败模式清单（现象 → 根因 → 怎么查）**：

| 失败模式 | 现象 | 根因 | 怎么查 |
|---|---|---|---|
| 切分过碎 | 单句孤悬、跨句语义断裂，检索命中却答不连贯 | chunk_size 过小、chunk_overlap 不足 | 打印节点 text 与字数，对照 `SentenceSplitter` 的 chunk_size/chunk_overlap（第 5 章）。 |
| hash 冲突 / id 漂移 | refresh 后旧节点残留，同文档多份副本 | text 变化导致 hash 变；metadata 参与 hash；去重键未对齐 | 比对 `node.hash`、`ref_doc_id` 与摄取去重登记（第 5、11 章）。 |
| filter 写错字段 | 过滤后 0 节点，或过滤器完全不生效 | metadata 键名与 `MetadataFilter.key` 不一致、operator 写错 | 打印节点 metadata 键集合，逐项对过滤器 key 与 `FilterOperator`（第 3 章）。 |
| top_k 与 cutoff 打架 | `source_nodes` 为空，但合成器仍输出文字 | 先取 top_k 再按 similarity_cutoff 过滤，阈值过高把节点滤空 | 看后处理前后节点数与 score，检查 `SimilarityPostprocessor.similarity_cutoff`（第 15、20 章）。 |
| compact 丢句子 | 进 prompt 的上下文少于检索节点数 | PromptHelper 装箱受 context_window/num_output 预算限制 | 打印装箱后的块列表与 token 数，对照 compact 箱数（第 18、19 章）。 |
| memory 截断丢首轮 | 第二轮问答丢失首条用户诉求 | token_limit 超限，旧消息从头部被丢弃 | 看 `last_truncated`/dropped 条数与 `get()` 返回列表首尾（第 21 章）。 |
| agent 不收敛 | 反复 Action 不到 Answer，轮次耗尽 | 工具描述不清、Action 解析失败、工具名错配、循环调用同一工具 | 看 trace 里的 Thought/Action/Observation、`last_iterations`、`max_iterations`（第 24 章）。 |
| collect_events 少收事件 | 汇总结果缺某类事件 | Workflow 汇聚按事件类型消费；mini `collect_events` 每类型只取一条 | 对照事件类型注解与 `collect_events` 调用次数（第 26 章）。 |
| RRF 排名起点错位 | 多路融合排序/分数异常 | rank 从 0 还是 1 起搞错；RRF 常数 k=60 用错 | 对照公式 `1/(rank+60)` 与 demo_17 快照值 0.0333/0.0328（第 17 章）。 |
| 路由错选 | 检索落到无关语义面 | 选择器 JSON 解析失败、候选 description 太粗 | 看选择器 choice/reason 与 `last_selection`，检查工具描述（第 13 章）。 |
| 评测 id 口径偏差 | 召回文档被判未命中 | 真实只按 node_id，mini 同时匹配 ref_doc_id | 对照评测器收集的 id 来源（第 28 章）。 |
| YES/NO 解析偏差 | 脚本回 YES 却判未通过 | 大小写/前缀口径不一致 | 看 `feedback` 与 verdict 的大写前缀匹配（第 28 章）。 |

排查顺序建议从下往上、先数据后模型：先看检索层（召回节点数、score、filter 是否生效），再看合成层（上下文是否装箱、prompt 是否完整），再看对话与代理层（记忆截断、工具选择、轮次上限），最后才怀疑模型本身。每一层都有可观察字段可查：`source_nodes`、`last_selection`、`last_truncated`、`last_iterations`、事件 span 列表，不要在没有字段证据时直接归因到「模型不行」。表内每条失败模式都对应前面章节的具体源码锚点，面试时按「现象—根因—定位字段—调哪个参数」四段讲，比只背概念更有说服力。

### 五、自测题与答案

**3 分钟口述稿（十二组成串讲）**：

「我用 RAG 十二组成来讲 LlamaIndex 的一条链路。第一组成是数据基元：Document、Node、NodeWithScore、QueryBundle，带 metadata 与血缘关系。第二是摄取切分：Reader 读入，SentenceSplitter 切块并挂 SOURCE/PREVIOUS/NEXT，摄取管线负责去重与缓存。第三是向量化：Embedding 接口把文本变成向量，Settings 全局注入模型。第四是索引编制：VectorStoreIndex 构建时把节点写进三库。第五是存储：docstore 存节点本体，index_store 存索引结构，vector_store 存向量，可接外部向量库。第六是检索：BaseRetriever 契约，VectorIndexRetriever 按 top_k 取 NodeWithScore。第七是查询变换：HyDE、子问题拆分、路由，把原问题改写成更适合检索的形态。第八是后处理：相似度过滤、关键词过滤、窗口替换、LLM 重排。第九是合成：五种 ResponseMode 把检索上下文拼成答案，source_nodes 保留出处。第十是对话记忆：ChatMemoryBuffer 按 token 预算截断，ContextChatEngine 先检索再拼 system。第十一是工具与代理：Tool/QueryEngineTool 封装能力，ReActAgent 走 Thought-Action-Observation 循环，FunctionAgent 走结构化 tool_calls，AgentWorkflow 做多代理编排。第十二是工作流、可观测与评测：Workflow 事件图调度，instrumentation Dispatcher 收集事件，evaluation 评测忠实度、相关性与检索指标。整个链路的成本要看三块：LLM 调用次数（合成、变换、代理、评测各一份）、embedding 次数（入库加查询）、存储写放大（三库各一份）。」

**5 个追问答法**：

1）追问（字段级契约）：`BaseTool` 调用的输入输出形状是什么？
答：`tool.call(**kwargs)` 接收工具参数，返回 `ToolOutput`，含 content 与 raw_output；工具元数据在 `ToolMetadata`（name/description/fn_schema）。FunctionTool 从函数签名造 schema；QueryEngineTool 把 query engine 包成工具。证据：第 23 章 `tools/types.py`、`tools/function_tool.py`、`tools/query_engine.py`；案例 `demo_29` 的 `QueryEngineTool(name="kb", description="成本知识库（线束与材料）")`。

2）追问（失败路径）：检索为空时合成器会发生什么？怎么兜底？
答：合成器拿到空上下文仍会按模板生成自由文本，不会主动说不知道；兜底要靠 `source_nodes` 是否为空做判断，或叠加忠实度评测把关。证据：第 20 章出处与错误回答、第 28 章 FaithfulnessEvaluator；失败模式表「top_k 与 cutoff 打架」一行。

3）追问（取舍）：Refine 与 CompactAndRefine 怎么选？
答：Refine 对每个节点做一次 LLM，N 个节点 N 次调用，上下文最充分但成本最高；CompactAndRefine 先装箱，LLM 调用次数等于箱数，省预算但装箱时可能丢句子。取舍：节点少、要求逐句精炼用 Refine；节点多、预算敏感用 CompactAndRefine。证据：第 19 章，工厂映射 `compact → CompactAndRefine`（`factory.py#L107` 起，该区间仅含 compact 分支，demo_30 快照第 21 行）。

4）追问（取舍）：为什么 RouterRetriever 要把检索器包成 RetrieverTool，而不是直接传检索器列表？
答：选择器需要候选的名称与描述来做决策，工具层把检索器本体与元数据（name/description）一起暴露；直接传检索器缺少选择所需的元数据。真实侧收 `RetrieverTool` 序列，mini 用字典映射名称到检索器是教学简化。证据：第 13 章 `router_retriever.py#L35-L47`；快照第 24 行已知差异。

5）追问（失败路径/可观测）：线上收不到某类事件，先查哪一层？
答：先确认走的是哪条通道：instrumentation Dispatcher 上是否注册了 EventHandler、事件类型前缀是否归并正确；再查 Workflow 汇聚是否按类型消费、mini `collect_events` 是否每类型只取一条。真实事件是类（`*StartEvent/*EndEvent`），mini 是字符串 tag，两边口径不能混用。证据：第 26、28 章；demo_28 快照第 4、24 行。

# 附录

本附录汇集五份工程化参考材料：环境与运行手册、真实源码定位表、面试高频问答 30 题、术语表、版本口径与变更记录。附录不再按五段式组织，但所有结论仍与正文同口径：真实侧锚点以 `docs/source_map.md` 为准，mini 侧锚点以 `mini_llamaindex/` 源码为准，可复核的数字均来自 `outputs/expected/` 快照或本机实测命令输出。

## 附录 A 环境与运行手册

### A.1 Python 版本与 `.venv`

本教程工程根目录为 `D:\日常办公\harness-tutorial\llama_index_tutorial`，运行环境为 Windows + PowerShell，不使用 Bash。两条轨道对 Python 解释器的要求不同：

1）**真实侧**：工程内 `.venv\Scripts\python.exe`，实测版本 **Python 3.13.16**；环境内以本地源码方式安装 `llama-index-core 0.14.27`（PyPI 上最新发布为 `0.14.26`，`0.14.27` 尚未上 PyPI）。`llama-index-core` 的 `pyproject.toml` 标注 `requires-python = ">=3.11,<4.0"`、`license = "MIT"`。
2）**mini 侧**：`mini_llamaindex` 零第三方依赖，只使用 Python 标准库，要求 **Python ≥3.12**，用任何满足版本的解释器即可导入，不依赖 `.venv`。
3）PATH 上的默认 `python` 实测同为 3.13.16；`demos\_support.py` 与 `demos\run_all.py` 在导入时会探测当前解释器能否 `import llama_index.core`，探测不到且 `.venv\Scripts\python.exe` 存在时，自动 `os.execv` 切到 `.venv` 解释器重跑当前脚本（`_support.py:38-52`、`run_all.py:30-43`）。因此手动跑案例时既可以直接 `python demos\demo_xx.py`，也可以显式用 `.\.venv\Scripts\python.exe demos\demo_xx.py`。

真实侧依赖包版本（`.venv` 内 `pip show` 实测）：`llama-index-workflows 2.26.1`、`llama-index-instrumentation 0.6.0`、`pydantic 2.14.4`、`sqlalchemy 2.1.10`、`llama-index-core 0.14.27`。

### A.2 离线模型：真实侧与 mini 侧的对应关系

教程不调用任何远程 API、不需要模型密钥、断网可跑。真实侧三个离线模型在 `demos\_support.py` 内惰性构造，mini 侧三个对应实现分别在 `mini_llamaindex` 的 `embeddings.py`、`llms.py`、`agents.py` 三个模块里。两条轨道的 embedding 算法逐位一致，同一段文本在两条轨道上的向量与余弦分数对齐到 4 位小数。

| 角色 | 真实侧（`demos\_support.py`） | mini 侧 | 契约要点 |
|---|---|---|---|
| 离线向量模型 | `DeterministicEmbedding`（`_support.py:147`，惰性构建） | `mini_llamaindex.MockEmbedding`（`embeddings.py:73`） | 同一套 md5 哈希袋词向量：token 经 md5 前 8 位十六进制映射到维、带符号累加、L2 归一化、`round(x, 4)`；`embed_dim` 默认 16。注意：真实内置的 `MockEmbedding` 是常量向量 `[0.5]*dim`，不能用于检索排序，本教程刻意不用它。 |
| 离线对话/补全 LLM | `ScriptedLLM`（`_support.py:171`，继承 `CustomLLM`） | `mini_llamaindex.ScriptedLLM`（`llms.py:72`） | `handler(prompt) -> 回复文本`；`calls` 记录每一次送给模型的 prompt，用于观察 prompt 是怎么被拼出来的；`metadata` 声明 `context_window=2048`、`num_output=256`、`is_chat_model=True`。 |
| 离线 function-calling LLM | `ScriptedFunctionCallingLLM`（`_support.py:214`，继承 `FunctionCallingLLM`） | `mini_llamaindex.ScriptedFunctionLLM`（`agents.py:141`） | `script(messages, tool_names)` 返回 `("tool", 工具名, 参数dict)` 或 `("answer", 最终回答)`；真实侧实现 `_prepare_chat_with_tools` / `get_tool_calls_from_response`，mini 侧抽象为 `plan(messages, tool_names)`。 |

### A.3 命令清单与实测输出

所有命令都在工程根目录 `D:\日常办公\harness-tutorial\llama_index_tutorial` 下执行；建议先设置 `$env:PYTHONIOENCODING='utf-8'`，避免中文路径与中文输出在 Windows 控制台乱码。

**1）单案例快照比对**

```powershell
python demos\run_all.py --check prelude_01
```

实测输出（退出码 0）：

```text
PASS  prelude_01_first_rag.py
总结：1 通过 / 0 失败 / 共 1 个案例
```

位置参数 `only` 是名字子串过滤：`--check` 后面跟案例名片段即可只跑匹配的案例（如 `demo_12` 会匹配 `demo_12_retriever.py`）。

**2）全量 32 个案例与快照比对**

```powershell
python demos\run_all.py --check
```

实测输出（退出码 0，32 个案例逐条 `PASS`）：

```text
PASS  prelude_01_first_rag.py
PASS  prelude_02_three_stores.py
PASS  demo_01_twelve_components.py
……（中间 28 个案例逐条 PASS）……
PASS  demo_29_capstone_cost_kb.py
PASS  demo_30_compare_harnesses.py

总结：32 通过 / 0 失败 / 共 32 个案例
```

**3）单元测试（默认解释器）**

```powershell
python -m unittest discover -s tests -t .
```

实测输出：

```text
................................................................................................................................................................................................................................................................................................................ssssss
----------------------------------------------------------------------
Ran 310 tests in 0.160s

OK (skipped=6)
```

其中 6 条 `SKIP` 来自 `tests/test_10_real_parity.py`：该文件用 `skipUnless` 探测 `llama_index` 是否可导入，默认解释器没有第三方包，真实侧对照用例因此跳过；mini 侧 304 条全部通过。

**4）补充对照：单元测试（`.venv` 解释器，真实侧对照用例真跑）**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

实测输出：

```text
......................................................................................................................................................................................................................................................................................................................
----------------------------------------------------------------------
Ran 310 tests in 0.457s

OK
```

**5）讲义 include 校验**

```powershell
python word\check_includes.py
```

不带参数时校验 `word/content/` 下全部 `.md`；也可以传单个文件路径。校验内容：include 指向的文件存在、行号不越界、单区间不超过 70 行。全部合法时输出「全部 include 合法」。

**6）构建 Word 讲义**

```powershell
python word\build_word.py
```

该命令由讲义包最后统一构建，撰写阶段不运行。`build_word.py` 读取 `word/content/*.md`，按标题层级、表格与 include 指令组装 docx，输出到工程根目录：`LlamaIndex_工程化教程_基于真实llama-index-core与mini_llamaindex源码.docx`；构建时若真实源码根不在默认位置，可用环境变量 `LLAMA_INDEX_SRC_ROOT` 覆盖（`build_word.py:37`）。

### A.4 讲义 include 的解析方式

`build_word.py` 用一条正则识别 include 指令，再按 `real:` 前缀区分真实源码副本与工程内文件；行号为闭区间，解析后给代码块补一行路径与区间头注释。下面这段就是 include 解析与区间裁剪的内核（`word/build_word.py` 第 301–329 行）：

**`word/build_word.py · 第 301–329 行`（mini 内核）**

```python
INCLUDE = re.compile(r"^\{\{include:([^}#]+?)(?:#L(\d+)-L(\d+))?\}\}$")


def expand_include(spec_line: str) -> list[str]:
    match = INCLUDE.match(spec_line.strip())
    if not match:
        raise ValueError(f"无法识别的 include 指令：{spec_line}")
    rel_path, start, end = match.group(1).strip(), match.group(2), match.group(3)
    if rel_path.startswith("real:"):
        sub = rel_path[len("real:"):]
        file_path = (REAL_SRC / sub).resolve()
        display_path = f"llama_index/{sub}"
    else:
        file_path = (PROJECT / rel_path).resolve()
        display_path = rel_path
    if not file_path.is_file():
        raise FileNotFoundError(f"include 指向的文件不存在：{file_path}")
    all_lines = file_path.read_text(encoding="utf-8").splitlines()
    total = len(all_lines)
    if start and end:
        begin, finish = int(start), int(end)
        if begin < 1 or finish > total or begin > finish:
            raise ValueError(f"include 行号越界：{rel_path}#L{begin}-L{finish}（共 {total} 行）")
        chosen = all_lines[begin - 1:finish]
        header = f"# ── {display_path}（第 {begin}–{finish} 行，文件共 {total} 行）"
    else:
        chosen = all_lines
        header = f"# ── {display_path}（全文 {total} 行）"
    return [header] + [line.rstrip() for line in chosen]
```

`check_includes.py` 用同一套正则做静态校验：真实源码路径相对 `D:\日常办公\harness-tutorial\_refs\llama_index`，工程内路径相对工程根；区间超过 70 行或行号越界都会报错。

### A.5 常见故障与排查

| 故障现象 | 原因与定位 | 处理方式 |
|---|---|---|
| 案例脚本报 `ModuleNotFoundError: No module named 'llama_index'` | PATH 上的解释器没有装 `llama-index-core`；`_ensure_real_runtime`（`demos/_support.py:38-52`）探测不到 `llama_index.core` 且 `.venv` 缺失时不会自动 `os.execv` 切换。先跑 `python -c "import llama_index.core"` 定位是哪个解释器缺包 | 确认 `.venv\Scripts\python.exe` 存在；显式用 `.\.venv\Scripts\python.exe` 跑案例，或按 A.1 重新源码安装。 |
| `SentenceSplitter` 出现 metadata 长度相关提示 | 真实侧按 `effective_chunk_size = chunk_size - metadata_len` 判断（`node_parser/text/sentence.py:156-170`）：`effective_chunk_size <= 0` 抛 `ValueError`（L159）；`< 50` tokens 打印一条「结果块不足 50 tokens」提示（L165）。触发原因是 metadata 过长或 `chunk_size` 过小，而非固定的 60 行阈值 | 调大 `chunk_size` 或精简 metadata；提示不阻断流程，`ValueError` 则需先缩小 metadata 再重试。 |
| `KeywordNodePostprocessor` 抛 `ImportError: Spacy is not installed...` | 真实侧关键词后处理依赖 spacy（`postprocessor/node.py:26`），本机未安装时抛该 `ImportError`（`demo_15` 实测降级跳过）；mini 对应实现 `postprocessors.py:51` 为子串匹配 | 案例侧会降级继续；如需真实关键词能力，另行安装 spacy 与对应模型；mini 侧不依赖 spacy。 |
| 误以为可以从 PyPI 直接装到 0.14.27 | PyPI 最新发布是 `0.14.26`，`0.14.27` 是 main 未发布版本；`.venv` 内是本地源码安装 | 不要写 `pip install llama-index-core==0.14.27`；真实侧按源码副本安装（见附录 E）。 |
| Windows 控制台中文路径/中文输出乱码 | 路径含中文，默认编码不是 UTF-8 | 先执行 `$env:PYTHONIOENCODING='utf-8'`；`run_all.py` 子进程已注入该变量，手动跑单案例时同样设置。 |
| 首次 import 出现一次 nltk stopwords 告警 | 首次加载 nltk 停用词表；表已随 `llama_index.core._static/nltk_cache` 自带 | 属于一次性告警，之后不再出现；不需要额外下载语料。 |
| 真实侧未配置 `Settings.llm` 时惰性解析到 OpenAI，缺包/缺 key 抛错 | 真实 Settings 默认惰性解析，未配置会落到 OpenAI；mini 未配置时 `resolve_llm()` 直接抛 `ValueError` | 教学案例一律注入离线 `ScriptedLLM`；生产环境显式配置模型，不要依赖全局默认。 |
| 无 `llama_index` 的解释器下 6 条测试 `SKIP` | `tests/test_10_real_parity.py:163` 用 `@unittest.skipUnless(REAL, ...)` 保护真实侧对照，`REAL` 由 L42 `import llama_index.core` 探测 | 换 `.venv` 解释器跑即可真跑；`SKIP` 不是失败。 |

### A.6 目录结构总览

| 路径 | 内容 | 体量（实测） |
|---|---|---|
| `mini_llamaindex/` | 教学内核：22 个 `.py`（21 个模块 + `__init__.py`），顶层 `__all__` 导出 101 个名字；零第三方依赖 | 4605 行 |
| `demos/` | 32 个案例脚本（`prelude_01–02`、`demo_01–30`）+ `_support.py`（共用环境与离线模型）+ `run_all.py`（批量运行与快照比对） | 34 个 `.py`，共 4406 行（`_support.py` 332、`run_all.py` 113、32 案例 3961） |
| `tests/` | 10 个 `unittest` 文件（`test_01`–`test_10`），含真实侧对照文件 `test_10_real_parity.py` | 310 条用例 |
| `outputs/expected/` | 32 份确定性快照，案例输出与快照逐字节比对；`outputs/_work/` 是运行时工作目录，可随时删除重建 | 32 份快照，共 997 行 |
| `word/` | `build_word.py`（组装 docx）、`check_includes.py`（include 静态校验）、`content/`（讲义 Markdown 分章文件） | — |
| `docs/` | 写作规范与事实基线：`outline.md`、`chapter_brief.md`、`chapter_guide.md`、`source_map.md`、`mini_deltas.md`、`mini_api.md`、`demo_guide.md`、`test_report.md` | — |
| `debate/` | 面试官视角与候选者视角的多轮评审记录与修订结论 | — |
| `_refs/llama_index`（工程外，`D:\日常办公\harness-tutorial\_refs\llama_index`） | 真实源码只读副本，锁定 commit `84453fa`；`llama-index-core/llama_index/core/` 共 480 个 `.py` 文件 | 可用 `LLAMA_INDEX_SRC_ROOT` 覆盖 |
| `scripts/make_zip.py` | 打包源码包 `LlamaIndex教程_源码.zip`，排除 `.venv`、`__pycache__`、`outputs/_work`、docx 与 zip 自身 | 单文件脚本 |

补充两点目录使用约定。`outputs/_work/` 是每个案例运行时创建的干净工作目录（`_support.fresh_dir` 先删后建），里面的持久化文件、中间向量与临时 JSON 都可以随时整体删除，不影响 `outputs/expected/` 下的基准快照；只有在故意改动案例行为、需要重新生成基准时，才用 `python demos\run_all.py --update [名字过滤]` 刷新快照，刷新后必须逐条核对差异，避免把随机输出或错误行为固化进快照。`docs/` 下的 `mini_api.md` 是 mini 侧签名与默认值的查阅入口，`demo_guide.md` 是案例与章节的映射说明，`test_report.md` 是测试体系与已修复缺陷的登记；写讲义或复核结论时，字段默认值优先查 `mini_api.md`，行号锚点优先查 `source_map.md`，快照数字优先查 `outputs/expected/`。

## 附录 B 真实源码定位表

### B.1 定位表读法

下表按 RAG 十二组成分组，列含义为：结论（符号/机制）、真实文件:行号（相对 `llama-index-core/llama_index/core/`，commit `84453fa`）、mini 文件:行号（相对 `mini_llamaindex/`）、对应章节。行号与 `docs/source_map.md` 同源；mini 侧行号为本机源码实测。真实侧未实现或刻意省略的项，mini 侧标注对应说明，不伪造锚点。

使用这张表时先明确三条边界。第一，真实侧路径前缀统一为 `llama-index-core/llama_index/core/`，附录与讲义正文里的简写都省略了此前缀；凡是 `base/` 开头的路径（如 `base/embeddings/base.py`、`base/llms/base.py`、`base/base_retriever.py`）都在 `core/base/` 目录下，不要按旧教程的目录习惯找到 `embeddings/base.py` 或 `llms/base.py`——后者要么不存在，要么只是再导出壳。第二，表中行号是 `class` / `def` 的起始行，不是方法体内部某一行；定位到类后再按方法名往下读，参数默认值与抽象钩子通常在类体前半部分。第三，mini 侧锚点是「机制对齐」而非「逐行翻译」：同一个契约在 mini 里可能合并到一个模块、用更少的字段实现，但对外方法名、输入输出形状与真实侧保持一致；已对齐项（RRF、relative_score、摄取去重、simple/refine/accumulate/compact 四模式调用次数、三库计数、元数据过滤、切块血缘）两侧用快照断言证明一致，未对齐项（含 tree_summarize 调用次数：真实 repack 后 1 次 vs mini 配对 3 次）在 `docs/mini_deltas.md` 第二节如实登记，本表不把简化写成真实行为。

读源码的建议顺序是：先按本表找到真实侧基类文件，读清抽象方法与默认字段；再跳到对应案例快照看这个机制在输入什么、输出什么、分数或条数是多少；最后回到 mini 同名类对照它省略了哪些抽象层（异步轨道、回调、进度条、缓存、pydantic 校验）。这样能区分「框架本身的契约」与「样板代码带来的复杂度」，也是面试时讲清一层机制最稳的路径。

### B.2 组成 1 · 数据基元 Schema（第 2–3 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `NodeRelationship` 五种关系：SOURCE / PREVIOUS / NEXT / PARENT / CHILD | `schema.py:207` | `schema.py:24` | 第 2 章 |
| `BaseNode`：`node_id` 默认 uuid4 字符串、`excluded_embed/llm_metadata_keys` | `schema.py:264`（`id_` 默认值 L276；excluded 键 L294） | `schema.py:93`（构造 L102） | 第 2 章 |
| `BaseNode.get_metadata_str` / `hash` / `as_related_node_info` | `schema.py:337 / 379 / 494` | `schema.py:164 / 208 / 199` | 第 2 章 |
| `TextNode` / `Node` 别名层 / `Document` / `NodeWithScore` / `QueryBundle` | `schema.py:765 / 638 / 1097 / 1035 / 1449` | `schema.py:248 / 256 / 264 / 49 / 74` | 第 2 章 |
| `FilterOperator` / `FilterCondition` / `MetadataFilter` / `MetadataFilters` | `vector_stores/types.py:63 / 85 / 94 / 142` | `stores.py:34 / 49 / 58`（`FilterCondition` mini 未实现） | 第 3 章 |

### B.3 组成 2 · 摄取与切分 Ingestion（第 4–5、16 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `BaseReader` / `BasePydanticReader` / `ReaderConfig` | `readers/base.py:19 / 49 / 223` | `readers.py:25` | 第 4 章 |
| `SimpleDirectoryReader` / `StringIterableReader` | `readers/file/base.py:208`；`readers/string_iterable.py:9` | `readers.py:44 / 32` | 第 4 章 |
| `NodeParser` / `TextSplitter` / `MetadataAwareTextSplitter` 层次 | `node_parser/interface.py:50 / 210 / 233` | `splitters.py:111 / 127` | 第 5 章 |
| `SentenceSplitter`：`chunk_size` / `chunk_overlap` / 段落分隔 / 二级正则 | `node_parser/text/sentence.py:34` | `splitters.py:127`（默认 1024 / 20） | 第 5 章 |
| `SentenceWindowNodeParser` / `HierarchicalNodeParser` | `node_parser/text/sentence_window.py:21`；`node_parser/relational/hierarchical.py:76` | `splitters.py:155 / 196` | 第 16 章 |
| `DocstoreStrategy` / `IngestionPipeline` / `IngestionCache` | `ingestion/pipeline.py:242 / 262`；`ingestion/cache.py:17` | `ingestion.py:24 / 59 / 32` | 第 5 章 |

### B.4 组成 3 · 向量化与 Settings（第 6–7 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `BaseEmbedding`（注意在 `base/embeddings/base.py`，不在 `embeddings/base.py`） | `base/embeddings/base.py:72` | `embeddings.py:45` | 第 6 章 |
| `SimilarityMode` 枚举 / `similarity` 余弦函数 | `base/embeddings/base.py:39 / 55`（L39 枚举、L55 普通函数） | `embeddings.py:35`（余弦函数） | 第 6 章 |
| `MockEmbedding`：常量向量 `[0.5]*embed_dim` | `embeddings/mock_embed_model.py:10`（类）/ `:31`（`_get_vector`） | `embeddings.py:73`（哈希袋词，非常量） | 第 6 章 |
| `Settings` 单例：`llm` / `embed_model` / `node_parser` / `transformations` | `settings.py`（291 行；真实属性惰性解析，内部调 utils 的 `resolve_llm` / `resolve_embed_model`，无公开 `resolve_*` 方法） | `settings.py:19`（mini 暴露 `resolve_llm()` L34 / `resolve_embed_model()` L39） | 第 7 章 |
| `ServiceContext` 兼容壳 / `set_global_service_context`（已废弃） | `service_context.py:4 / 41` | mini 不实现 `ServiceContext` | 第 7 章 |

### B.5 组成 4 · 索引编制 Indexing（第 8–9 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `BaseIndex`：`index_struct` / `docstore` / `_insert` / `as_retriever` | `indices/base.py:25` | `indices.py:96` | 第 8 章 |
| `VectorStoreIndex`：`from_documents` / `_build_index_from_nodes` / `insert` / `delete_ref_doc` / `refresh` | `indices/vector_store/base.py:36` | `indices.py:135`（`from_documents` L166、`_build` L183、`insert` L194、`delete` L203） | 第 8、11 章 |
| `IndexDict`：`nodes_dict` / `index_id`（`index_id` 继承自 `IndexStruct`） | `data_structs/data_structs.py:179`（`nodes_dict`: vector_id→node.node_id，写入 L203） | `indices.py:66`（`nodes_dict`: node_id→node.text，L190） | 第 8 章 |
| `SummaryIndex`（旧名 `ListIndex` / `GPTListIndex`） | `indices/list/base.py:29` | `indices.py:250` | 第 9 章 |
| `BaseKeywordTableIndex` / `KeywordTableIndex` | `indices/keyword_table/base.py:43 / 229` | `indices.py:303` | 第 9 章 |
| `DocumentSummaryIndex`（建索引需 LLM 生成摘要） | `indices/document_summary/base.py:58` | mini 未实现 | 第 9 章 |

### B.6 组成 5 · 存储与持久化 Storage（第 10–11 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `StorageContext`：docstore / index_store / vector_store / kvstore；`persist` / `from_persist_dir` | `storage/storage_context.py:53` | `stores.py:412`（`persist` L450、`from_persist_dir` L459） | 第 10 章 |
| `SimpleDocumentStore`：`docs` / `ref_doc_info` | `storage/docstore/simple_docstore.py:20` | `stores.py:170` | 第 10 章 |
| `KVDocumentStore`（基于 KVStore） | `storage/docstore/keyval_docstore.py:24` | mini 未独立拆分 | 第 10 章 |
| `SimpleIndexStore`：`index_structs()` 方法（无 `index_structs_by_id` 属性） | `storage/index_store/simple_index_store.py:19` | `stores.py:272`（`index_structs()` L287） | 第 10 章 |
| `SimpleKVStore`：`put` / `get` / `persist` | `storage/kvstore/simple_kvstore.py:16` | `stores.py:125` | 第 10 章 |
| `SimpleVectorStore`：`embedding_dict` / `text_id_to_ref_doc_id` / `metadata_dict` | `vector_stores/simple.py:64`（数据模型 L48） | `stores.py:323`（dict 结构，多一个 `text` 键） | 第 10 章 |

### B.7 组成 6 · 检索 Retrieval（第 12、16–17 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `BaseRetriever`：`retrieve`→`_retrieve`；`aretrieve`→`_aretrieve` | `base/base_retriever.py:34` | `retrievers.py:33` | 第 12 章 |
| `VectorIndexRetriever`：`similarity_top_k` / `filters` / 聚合查询向量 | `indices/vector_store/retrievers/retriever.py:24` | `retrievers.py:72` | 第 12 章 |
| `QueryFusionRetriever`：四种融合模式、RRF 常量 `k=60`、`num_queries` | `retrievers/fusion_retriever.py:33`（`FUSION_MODES` L24） | `retrievers.py:273` | 第 17 章 |
| `AutoMergingRetriever`：`simple_ratio_thresh` / `storage_context` | `retrievers/auto_merging_retriever.py:26` | `retrievers.py:374` | 第 16 章 |

### B.8 组成 7 · 查询变换与路由（第 13–14 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `RouterRetriever`：selector + 检索器集合 | `retrievers/router_retriever.py:20` | `retrievers.py:225` | 第 13 章 |
| `RouterQueryEngine` / `RetrieverRouterQueryEngine` / `ToolRetrieverRouterQueryEngine` | `query_engine/router_query_engine.py:95 / 264 / 316` | mini 未实现 RouterQueryEngine | 第 13 章 |
| `BaseQueryTransform` / `IdentityQueryTransform` | `indices/query/query_transform/base.py:30 / 76` | `query.py:24` | 第 14 章 |
| `HyDEQueryTransform`（在 `base.py`，无 `hyde_transform.py`） | `indices/query/query_transform/base.py:96` | `query.py:34` | 第 14 章 |
| `DecomposeQueryTransform` | `indices/query/query_transform/base.py:153` | mini 未独立拆分 | 第 14 章 |
| `SubQuestionQueryEngine` / `SubQuestionAnswerPair` | `query_engine/sub_question_query_engine.py:37 / 27` | `query.py:101` | 第 14 章 |
| `TransformQueryEngine` | `query_engine/transform_query_engine.py:11` | `query.py:56` | 第 14 章 |

### B.9 组成 8 · 后处理与重排 Postprocessing（第 15–16 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `BaseNodePostprocessor` 契约：`postprocess_nodes` | `postprocessor/node.py`（家族基类） | `postprocessors.py:23` | 第 15 章 |
| `SimilarityPostprocessor`：`similarity_cutoff` | `postprocessor/node.py:70` | `postprocessors.py:37`（默认 0.0） | 第 15 章 |
| `KeywordNodePostprocessor`：`required_keywords` / `exclude_keywords`（依赖 spacy） | `postprocessor/node.py:26` | `postprocessors.py:51`（子串匹配） | 第 15 章 |
| `PrevNextNodePostprocessor` / `LongContextReorder` | `postprocessor/node.py:149 / 366` | mini 未实现 | 第 15 章 |
| `MetadataReplacementPostProcessor`（大写 P） | `postprocessor/metadata_replacement.py:8` | `postprocessors.py:78` | 第 15 章 |
| `LLMRerank`：`top_n` / `choice_batch_size` | `postprocessor/llm_rerank.py:23`（真实默认 `top_n=10`、`choice_batch_size=10`，L40/43） | `postprocessors.py:108`（mini 默认 `top_n=2`，L119） | 第 15 章 |

### B.10 组成 9 · 回答合成 Synthesis（第 18–20 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `BaseSynthesizer`：`synthesize` / `get_response` | `response_synthesizers/base.py:64` | `synthesize.py:105` | 第 18 章 |
| `PromptHelper`：`context_window` / `num_output` / `chunk_overlap_ratio` / `repack` | `indices/prompt_helper.py:45` | `synthesize.py:51` | 第 18 章 |
| `get_response_synthesizer`：`response_mode` → 类映射 | `response_synthesizers/factory.py:38` | `synthesize.py:310` | 第 19 章 |
| `Refine` / `CompactAndRefine` / `TreeSummarize` / `SimpleSummarize` / `Accumulate` | `response_synthesizers/refine.py:196`；`compact_and_refine.py:13`；`tree_summarize.py:20`；`simple_summarize.py:18`；`accumulate.py:21` | `synthesize.py:149 / 181 / 217 / 260 / 285` | 第 19 章 |
| `CitationQueryEngine`：引用编号与 `source_nodes` | `query_engine/citation_query_engine.py:158` | mini 未实现 | 第 20 章 |
| `RetrieverQueryEngine`：`as_query_engine()` 默认实现 | `query_engine/retriever_query_engine.py:25` | `synthesize.py:335` | 第 20 章 |

### B.11 组成 10 · 对话与记忆 Chat & Memory（第 21–22 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `ChatMemoryBuffer`：`token_limit` / `get` / `put` | `memory/chat_memory_buffer.py:19`（默认 `DEFAULT_TOKEN_LIMIT=3000`） | `memory.py:50`（默认 3000） | 第 21 章 |
| `ChatSummaryMemoryBuffer`：超限摘要最旧消息 | `memory/chat_summary_memory_buffer.py:26` | `memory.py:135`（默认 600） | 第 21 章 |
| `SimpleComposableMemory`：主记忆 + 次记忆源 | `memory/simple_composable_memory.py:14` | `memory.py:190` | 第 21 章 |
| `BaseChatEngine` / `ChatMode`（旧字符串入口） | `chat_engine/types.py:383 / 444` | `chat_engine.py:25` | 第 22 章 |
| `SimpleChatEngine` / `CondenseQuestionChatEngine` / `ContextChatEngine` / `CondensePlusContextChatEngine` | `chat_engine/simple.py:17`；`condense_question.py:51`；`context.py:56`；`condense_plus_context.py:83` | `chat_engine.py:37 / 64 / 98`（无 PlusContext） | 第 22 章 |

### B.12 组成 11 · 工具与代理 Tools & Agents（第 23–25、27 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `ToolMetadata` / `ToolOutput` / `BaseTool` / `AsyncBaseTool` | `tools/types.py:24 / 106 / 168 / 229` | `tools.py:22 / 31 / 39` | 第 23 章 |
| `FunctionTool`：`from_defaults` / `call` | `tools/function_tool.py:71` | `tools.py:70 / 78 / 91` | 第 23 章 |
| `QueryEngineTool` / `RetrieverTool` | `tools/query_engine.py:17`；`tools/retriever_tool.py:26` | `tools.py:96 / 117` | 第 23 章 |
| `call_tool` / `call_tool_with_selection` 分发 | `tools/calling.py:27 / 88` | mini 等价为 `tool.call(**kwargs)` | 第 23 章 |
| ReAct 格式化器 / 输出解析器 | `agent/react/formatter.py:51`；`agent/react/output_parser.py:69` | `agents.py:38 / 44` | 第 24 章 |
| Workflow 版 `ReActAgent` / `BaseWorkflowAgent` | `agent/workflow/react_agent.py:38`；`base_agent.py:87` | `agents.py:72`（同步文本循环） | 第 24 章 |
| `FunctionCallingLLM`：`_prepare_chat_with_tools` / `get_tool_calls_from_response` | `llms/function_calling.py:24` | `agents.py:141`（`plan` 协议） | 第 25 章 |
| `FunctionAgent`：要求 LLM 为 FunctionCallingLLM | `agent/workflow/function_agent.py:19` | `agents.py:160` | 第 25 章 |
| `AgentWorkflow` / handoff（文件名叫 multi_agent_workflow，类名是 AgentWorkflow） | `agent/workflow/multi_agent_workflow.py:99 / 73` | `agents.py:202` | 第 27 章 |

### B.13 组成 12 · 工作流、可观测与评测（第 26、28 章）

| 结论 | 真实文件:行号 | mini 文件:行号 | 对应章 |
|---|---|---|---|
| `Workflow` / `StartEvent` / `StopEvent` / `Event` / `Context` / `step` | `llama_index/core/workflow/*`（多为 1 行再导出；实体在独立包 `workflows`，`Workflow.__module__ == 'workflows.workflow'`） | `workflow.py:129 / 38 / 42 / 30 / 57 / 102` | 第 26 章 |
| `get_dispatcher` / 事件处理器（实体在 `llama-index-instrumentation`） | `llama_index/core/instrumentation/`（再导出） | `observability.py:89 / 37` | 第 28 章 |
| `FaithfulnessEvaluator` / `RelevancyEvaluator` | `evaluation/faithfulness.py:98`；`evaluation/relevancy.py:42` | `evaluation.py:22 / 47` | 第 28 章 |
| `RetrieverEvaluator` 与 `HitRate` / `MRR` / `Precision` / `Recall` / `NDCG` | `evaluation/retrieval/evaluator.py:16`；`evaluation/retrieval/metrics.py:16 / 83 / 161 / 219 / 355` | `evaluation.py:71`（仅 hit_rate / mrr） | 第 28 章 |
| `TokenBucketRateLimiter` / `SlidingWindowRateLimiter` | `rate_limiter.py:60 / 218` | mini 未收录限流组件 | 第 28 章 |
| `CallbackManager` / `BaseCallbackHandler`（旧回调体系） | `callbacks/base.py:28`；`callbacks/base_handler.py:12` | mini 经 Dispatcher 埋点 | 第 28 章 |

### B.14 证据样例

下面三段是定位表中最容易被误读的真实源码，作为讲义证据样例。第一段是 `BaseNode` 的字段定义：`id_` 的 `default_factory` 是 uuid4，两个 excluded 键控制 metadata 分别不进 embedding 与 LLM prompt。

**`llama-index-core/llama_index/core/schema.py · 第 264–300 行`（真实源码）**

```python
class BaseNode(BaseComponent):
    """
    Base node Object.

    Generic abstract interface for retrievable nodes

    """

    # hash is computed on local field, during the validation process
    model_config = ConfigDict(populate_by_name=True, validate_assignment=True)

    id_: str = Field(
        default_factory=lambda: str(uuid.uuid4()), description="Unique ID of the node."
    )
    embedding: Optional[List[float]] = Field(
        default=None, description="Embedding of the node."
    )

    """"
    metadata fields
    - injected as part of the text shown to LLMs as context
    - injected as part of the text for generating embeddings
    - used by vector DBs for metadata filtering

    """
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="A flat dictionary of metadata fields",
        alias="extra_info",
    )
    excluded_embed_metadata_keys: List[str] = Field(
        default_factory=list,
        description="Metadata keys that are excluded from text for the embed model.",
    )
    excluded_llm_metadata_keys: List[str] = Field(
        default_factory=list,
        description="Metadata keys that are excluded from text for the LLM.",
```

第二段是 `BaseLLM` 的抽象方法：锁定源码要求子类实现的是 `complete` 与 `stream_complete`，而不是 `CustomLLM` docstring 里写的 `_complete` / `_stream_complete`；只实现带下划线的版本会在实例化时抛 `TypeError: Can't instantiate abstract class`。

**`llama-index-core/llama_index/core/base/llms/base.py · 第 112–135 行`（真实源码）**

````python
    @abstractmethod
    def complete(
        self, prompt: str, formatted: bool = False, **kwargs: Any
    ) -> CompletionResponse:
        """
        Completion endpoint for LLM.

        If the LLM is a chat model, the prompt is transformed into a single `user` message.

        Args:
            prompt (str):
                Prompt to send to the LLM.
            formatted (bool, optional):
                Whether the prompt is already formatted for the LLM, by default False.
            kwargs (Any):
                Additional keyword arguments to pass to the LLM.

        Returns:
            CompletionResponse: Completion response from the LLM.

        Examples:
            ```python
            response = llm.complete("your prompt")
            print(response.text)
````

第三段是 RRF 融合的完整循环：`k=60.0`，`rank` 从 0 起枚举，同一节点按各检索器的排名累加 `1/(rank+k)`，最后按融合分降序并回填节点分数。

**`llama-index-core/llama_index/core/retrievers/fusion_retriever.py · 第 113–148 行`（真实源码）**

```python
    def _reciprocal_rerank_fusion(
        self, results: Dict[Tuple[str, int], List[NodeWithScore]]
    ) -> List[NodeWithScore]:
        """
        Apply reciprocal rank fusion.

        The original paper uses k=60 for best results:
        https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf
        """
        k = 60.0  # `k` is a parameter used to control the impact of outlier rankings.
        fused_scores = {}
        hash_to_node = {}

        # compute reciprocal rank scores
        for nodes_with_scores in results.values():
            for rank, node_with_score in enumerate(
                sorted(nodes_with_scores, key=lambda x: x.score or 0.0, reverse=True)
            ):
                hash = node_with_score.node.hash
                hash_to_node[hash] = node_with_score
                if hash not in fused_scores:
                    fused_scores[hash] = 0.0
                fused_scores[hash] += 1.0 / (rank + k)

        # sort results
        reranked_results = dict(
            sorted(fused_scores.items(), key=lambda x: x[1], reverse=True)
        )

        # adjust node scores
        reranked_nodes: List[NodeWithScore] = []
        for hash, score in reranked_results.items():
            reranked_nodes.append(hash_to_node[hash])
            reranked_nodes[-1].score = score

        return reranked_nodes
```

### B.15 定位表使用注意与跨组成锚点

有几类机制横跨多个组成，定位时不要只查单章。第一类是「索引结构」与「存储容器」的拆分：`BaseIndex` / `VectorStoreIndex` 暴露 `index_struct`，而结构的持久化容器在 `StorageContext.index_store` 上，索引对象本身没有 `index_store` 属性；讲三库时必须把 `StorageContext` 作为容器层单独画出来，不能把三库画成索引对象的三个字典。第二类是「查询变换」与「查询引擎」的包装关系：`TransformQueryEngine` 包住一个已有查询引擎，先做查询变换再委托；`SubQuestionQueryEngine` 则先拆子问题、逐个工具查询、最后汇总；两者在真实侧分别位于 `query_engine/transform_query_engine.py` 与 `query_engine/sub_question_query_engine.py`，不要误归到 `indices/query/` 目录下。第三类是「代理」与「工作流引擎」的分层：真实 ReAct / Function / 多代理都跑在 Workflow 事件循环上，`llama_index/core/agent/workflow/` 下是代理层，`llama_index/core/workflow/` 下只是再导出壳，引擎实体在独立包 `workflows` 里。

表中「mini 未实现」的条目，案例侧一律用 `hasattr` 或异常类型如实呈现，不伪造输出。例如 `RouterQueryEngine`、`CitationQueryEngine`、`CondensePlusContextChatEngine`、`CodeActAgent`、`TokenBucketRateLimiter` 在 mini 侧没有对应类；相关案例只对照真实侧与 mini 都实现的部分，并在快照「对照小结」里写明缺失边界。复核锚点时，先用 `docs/source_map.md` 的行号打开真实源码，再用 `docs/mini_api.md` 核对 mini 签名；若改稿后行号漂移，以 `word/check_includes.py` 的区间校验为准——它会检查文件存在、行号不越界、单区间不超过 70 行。

## 附录 C 面试高频问答 30 题

本附录按十二组成分组，共 30 题。每题给出「30 秒答法」（可直接口述的结论，带文件或字段证据）与「追问点」（面试官继续往下挖时应准备的材料）。答法里出现的快照数字均可在 `outputs/expected/` 对应案例文件中检索到。

### C.1 组成 1 · 数据基元 Schema

**C-1 问：`TextNode` 的 `node_id` 默认是怎么来的？为什么快照里看到的是 `<UUID>`？**

30 秒答法：`BaseNode.id_` 的 `default_factory` 是 `lambda: str(uuid.uuid4())`（真实 `schema.py:275-277`，mini `schema.py:102`），所以每个节点默认拿到一个 36 字符带连字符的 uuid4 字符串；快照归一化时 `_support.normalize` 用正则把 uuid 替换成 `<UUID>` 占位符（`_support.py:94`），保证同一案例在任何机器、任何时刻产出字节级一致的快照。

追问点：`node_id` 与 `hash` 的区别——`node_id` 是身份标识、每次新建都不同；`hash` 是内容指纹，真实 `TextNode.hash` 对 `str(text) + str(metadata)` 求 sha256（实现 `schema.py:801-803`；`schema.py:379` 只是 `BaseNode` 上的抽象 property，非实现位置），mini 为 md5(text) 32 位（`schema.py:208`），用于摄取去重与内容比对。

**C-2 问：`NodeRelationship` 有哪几种关系？切分后 SOURCE / PREVIOUS / NEXT 是怎么挂的？**

30 秒答法：五种关系为 SOURCE、PREVIOUS、NEXT、PARENT、CHILD（真实 `schema.py:207`，mini `schema.py:24`）。普通切块后，每个节点挂 SOURCE 指向原文档，同文档的相邻块之间挂 PREVIOUS/NEXT：第一块无前驱、末块无后继，这一拓扑在 `demo_05` 快照的 `prev=无/有`、`next=有/无` 字段里可逐块核对。

追问点：PARENT/CHILD 只在层级切分场景使用，由 `HierarchicalNodeParser` 建立父子链，`AutoMergingRetriever` 沿这条链向上合并（第 16 章，`demo_16`）。

**C-3 问：metadata 的 `excluded_embed_metadata_keys` / `excluded_llm_metadata_keys` 有什么用？**

30 秒答法：metadata 同时参与三处——embedding 文本、LLM 上下文文本、向量库过滤。两个 excluded 键分别声明哪些字段不进入 embedding 侧文本、哪些字段不进入 LLM 侧文本（真实 `schema.py:294-300`，mini `schema.py:93`）；`get_metadata_str(mode)` 按 `MetadataMode`（ALL / EMBED / LLM / NONE）决定保留哪些字段。

追问点：过滤器写的是 metadata 字段名，向量库按 `metadata_dict` 匹配；过滤条件写错字段会直接导致召回为空（第 3 章，`demo_03`）。

### C.2 组成 2 · 摄取与切分

**C-4 问：`SentenceSplitter` 的 `chunk_size` / `chunk_overlap` 语义是什么？块长为什么不会严格等于 `chunk_size`？**

30 秒答法：默认 `chunk_size=1024`、`chunk_overlap=20`（mini `splitters.py:130`；真实 `node_parser/text/sentence.py:34`）。切块按句累加 token，累计超过 `chunk_size` 就闭一块；相邻块之间按 `chunk_overlap` 个 token 回带上一块尾部以保留上下文；单句超长则按 token 硬切。因为切块以句子为单位闭块，单块实际长度通常小于等于 `chunk_size`，不会严格等于。`demo_05` 用 `chunk_size=64, chunk_overlap=8` 实测真实 5 块、mini 4 块（分词口径不同，块数不做相等断言）。

追问点：切分过碎的后果——语义被割裂、血缘链变长、检索到的上下文不完整；`chunk_overlap` 太大则引入重复文本、放大存储与 token 成本。

**C-5 问：`IngestionPipeline` 第二次跑同一批文档为什么 `nodes_out=0`？去重键是什么？**

30 秒答法：管线按内容哈希跳过已处理文档。`demo_05` 快照实测：第一次产出 6 节点、docstore 6；第二次产出 0、docstore 仍为 6。`IngestionCache` 的缓存键是 `f"{transform_hash}:{doc_hash}"`（真实 `ingestion/cache.py:17`）；真实 doc_hash 口径为 sha256(text+metadata)，mini 为 md5(text)，哈希值本身不做相等断言（`mini_deltas.md` 第二节）。

追问点：`DocstoreStrategy` 枚举差异——真实为 `upserts / duplicates_only / upserts_and_delete`（无 `UPDATE`），mini 为 `upserts / duplicates_only / update`（mini 把「删旧重建」独立成策略）；快照 `demo_05` 第 3 节两侧策略取值可对照。

### C.3 组成 3 · 向量化与 Settings

**C-6 问：教程为什么不用真实内置的 `MockEmbedding` 做检索？哈希袋词向量是怎么算的？**

30 秒答法：真实 `MockEmbedding._get_vector` 返回常量 `[0.5] * embed_dim`（`embeddings/mock_embed_model.py:31`，L32 为 `return` 语句行），文本完全不参与计算，任意两段文本向量相同，余弦恒为 1.0，检索没有排序信息量。教程改用哈希袋词向量：token 经 md5 取前 8 位十六进制转整数 `h`，`h % dim` 定位维度，`((h>>8)&1)` 决定正负号，累加后 L2 归一化、分量 `round(x, 4)`（`_support.py:112-125`，mini `embeddings.py:19-32`）。`demo_12` top3 分数两侧一致到 4 位小数：`0.6335 / 0.2172 / 0.2132`。

追问点：余弦相似度 = 点积 / (‖a‖·‖b‖)，任一零向量返回 0.0（mini `embeddings.py:35-42`）；批量向量与多查询聚合分别走 `get_text_embedding_batch` 与 `get_agg_embedding_from_queries`。

**C-7 问：`Settings` 单例和已废弃的 `ServiceContext` 是什么关系？什么时候应该显式传参而不是改全局？**

30 秒答法：`Settings` 是模块级单例（真实 `settings.py`，291 行；mini `settings.py:19`），承载 `llm` / `embed_model` / `node_parser` / `transformations` 等全局依赖。真实 Settings 的模型属性惰性解析，内部调用 utils 的 `resolve_llm` / `resolve_embed_model`，本身不暴露公开 `resolve_*` 方法；mini 才在 `settings.py:34 / 39` 提供 `resolve_llm()` / `resolve_embed_model()` 方法。`ServiceContext` 在 0.14.x 只剩 48 行兼容壳（`service_context.py:4`），旧教程里的 `set_global_service_context` 已废弃。当同一进程并存多个模型、多个索引或多套切分策略时，应当在索引/检索器/合成器构造处显式传参，避免改全局污染其他链路（`demo_07`）。

追问点：真实 Settings 未配置时惰性解析到 OpenAI，缺 key/缺包抛 `ImportError`；mini 未配置时 `resolve_llm()` 直接抛 `ValueError`，两条轨道的失败路径不同。

### C.4 组成 4 · 索引编制

**C-8 问：`VectorStoreIndex.from_documents` 的「一次三写」是哪三写？顺序是什么？**

30 秒答法：节点先进入 docstore（节点本体，key=node_id），再进入 vector_store（embedding_dict、text_id_to_ref_doc_id、metadata_dict），最后写入 index_store 的 `IndexDict`（`nodes_dict` + `index_id`）。真实入口 `indices/vector_store/base.py:36`，mini `indices.py:183`（`_build_index_from_nodes`）。`prelude_02` 快照实测：建索引后 docstore_docs、ref_doc_info、nodes_dict、embedding_dict、text_id_to_ref、metadata_dict 六项均为 6。

追问点：`index.index_struct` 与 `storage_context.index_store` 的区别——索引对象暴露的是 `index_struct` / `docstore` / `vector_store` / `storage_context`，索引结构的持久化容器在 `storage_context.index_store` 上，索引对象本身没有 `index_store` 属性（口径对照表 #3）。排障时按三库计数定位失败环节：docstore 写入失败先看 `docs` / `ref_doc_info` 计数对不上；vector_store 写入失败先看 `embedding_dict` / `text_id_to_ref_doc_id` / `metadata_dict` 缺 id；index_store 写入失败先看 `index_struct.nodes_dict` 缺键（`prelude_02` 六项计数基线均为 6）。

**C-9 问：`SummaryIndex` / `KeywordTableIndex` / `DocumentSummaryIndex` 的选型代价有何差异？**

30 秒答法：`SummaryIndex`（旧名 `ListIndex` / `GPTListIndex`）是节点链表，检索按节点列表走，不建额外向量结构；`KeywordTableIndex` 维护关键词到节点的倒排表，真实侧默认 RAKE / LLM 抽取关键词，mini 为 tokenize → 去停用词 → 去重保序、最多 8 个词；`DocumentSummaryIndex` 在建索引阶段就要调 LLM 生成文档摘要，索引构建成本最高。三类索引的 LLM 调用次数对照见 `demo_09`。

追问点：关键词表适合术语集中、查询关键词明确的语料；向量索引适合语义模糊匹配；文档摘要索引适合长文档概览，但构建期 LLM 成本与摘要质量是主要风险。

**C-10 问：`IndexDict` 存了什么？索引重载时它怎么挂回索引对象？**

30 秒答法：`IndexDict` 存 `nodes_dict` 与 `index_id`（`index_id` 继承自 `IndexStruct`）；真实 `nodes_dict` 为 vector_id→node.node_id（`data_structs/data_structs.py:179`，写入 L203），mini 为 node_id→node.text（`indices.py:66 / 190`）。持久化时随 index_store 落盘；重载时先 `StorageContext.from_persist_dir` 读回三库，再把 `index_struct` 挂回 `VectorStoreIndex(index_struct=..., storage_context=ctx)`（`demo_10`；mini 无独立 `load_index_from_storage` 入口，手动挂回）。

追问点：`from_documents` 走 `cls(None, ...)` 构造，`__init__` 接受 `index_struct=` 与 `nodes=` 二选一（mini `indices.py:141`）；这是测试暴露并修复过的缺陷之一，见 `docs/test_report.md`。

### C.5 组成 5 · 存储与持久化

**C-11 问：docstore / index_store / vector_store 各存什么？为什么删除要三库联动？**

30 秒答法：docstore 存节点本体与 `ref_doc_info`（文档 → 节点集合的血缘）；index_store 存索引结构（`IndexDict`）；vector_store 存向量与向量到文档的映射（mini `stores.py:170 / 272 / 323`；真实 `storage/storage_context.py:53`）。`delete_ref_doc` 必须三处一起删，否则会留下向量孤儿、悬空血缘或索引结构里的失效节点。`prelude_02` 快照实测删除 `d_harness` 后六项计数 6→5，剩余 ref_ids 不含 `d_harness`。

追问点：真实 docstore 底层是 KVStore，文档哈希单独登记在 ref_doc 集合；mini 直接暴露 `docs / ref_doc_info / doc_hashes` 字典（`mini_deltas.md`）。`delete_ref_doc` 的 `delete_from_docstore` 默认值两侧不同：真实默认 `False`（节点留 docstore），mini 默认 `True`。

**C-12 问：`persist` 落盘写几个文件？重载链路是什么？**

30 秒答法：真实侧 `persist` 写出 5 个 JSON：`default__vector_store.json`、`docstore.json`、`graph_store.json`、`image__vector_store.json`、`index_store.json`；mini 写 4 个：`docstore.json`、`index_store.json`、`kvstore.json`、`vector_store.json`（`demo_10` 快照）。真实重载走 `load_index_from_storage(StorageContext.from_defaults(persist_dir=...))`；mini 经 `StorageContext.from_persist_dir` 读回后手动把 `index_struct` 挂回索引对象。重载前后 top 分数一致是重载成功的判据（`demo_10`：`0.5647 / -0.0426` 两侧重载前后相同）。

追问点：`SimpleKVStore` 是三库之下的通用 KV 抽象（mini `stores.py:125`），`KVDocumentStore` 基于它实现；KVStore 读回值在 `demo_10` 第 3 节实测 `{'part': '线束', 'unit': 12.5}`。重载失败的检查项：`index_struct` 未挂回时表现为检索 `source_nodes` 为空或索引结构字典为空；先核对重载后 `index.index_struct.nodes_dict` 非空、`storage_context` 三库可读，再比对重载前后 top 分数一致（`demo_10`：`0.5647 / -0.0426` 两侧重载前后相同）。

### C.6 组成 6 · 检索

**C-13 问：`BaseRetriever` 的 `retrieve` / `_retrieve` 与异步双轨怎么分工？**

30 秒答法：公开方法 `retrieve` 委托给子类钩子 `_retrieve`，`aretrieve` 委托给 `_aretrieve`（真实 `base/base_retriever.py:34`，mini `retrievers.py:33`）。真实侧同步/异步双轨各自带回调与事件；mini 同时暴露公开 `retrieve`（`retrievers.py:42`）与 `aretrieve`（L57），异步轨道由 `aretrieve` 经 `asyncio.to_thread(self.retrieve, ...)` 包装同步 `retrieve`，没有独立的异步 `_aretrieve` 实现。`demo_12` 实测 `aretrieve` 与 `retrieve` 结果相同为 `True`。

追问点：`VectorIndexRetriever` 用 `get_agg_embedding_from_queries` 聚合多条查询向量（`indices/vector_store/retrievers/retriever.py:24`）；`filters` 在真实侧只能构造检索器时绑定，mini 支持调用 `retrieve` 时覆盖（`demo_12` 已知差异）。

**C-14 问：`similarity_top_k` 与 `SimilarityPostprocessor.similarity_cutoff` 打架会发生什么？**

30 秒答法：执行顺序是先按 `top_k` 召回，再用 `cutoff` 过滤分数低于阈值的节点。阈值过高会把候选全部清空：`demo_20` 实测 `cutoff=0.9` 截断后 `source_nodes=0`；空节点进入合成器时返回 `Empty Response`、`source_nodes=0`、`0 次 LLM 调用`（`demo_19` 第 2 节）。所以 `cutoff` 要与分数分布配合，不能脱离召回结果单独调大。

追问点：空答案不一定是「模型不会回答」，也可能是检索层就没召回；排障时先看 `source_nodes` 数量，再看合成层输出。

**C-15 问：RRF 融合公式是什么？`k` 取多少？rank 从几起？**

30 秒答法：RRF 分数为 `1/(rank+k)`，`k=60.0`，`rank` 从 0 起枚举（真实 `fusion_retriever.py:122-135`，mini `retrievers.py:273`）。各检索器的结果按节点 hash 合并累加，再按融合分降序，取前 `similarity_top_k` 个并回填节点分数。`demo_17` 实测 RRF 结果 `0.0333 / 0.0328 / 0.0161`，两侧逐位一致。

追问点：`relative_score` 先在结果集内做 MinMax 归一化，再除以 `num_queries` 累加；`demo_17` 实测分数多重集 `[0.0, 0.5, 0.5]`。`dist_based_score` 真实按均值 ±3σ 的距离分，mini 复用 MinMax 口径（`mini_deltas.md`）。

### C.7 组成 7 · 查询变换与路由

**C-16 问：HyDE 多一次 LLM 调用换什么？`include_original` 控制什么？**

30 秒答法：HyDE 先让 LLM 生成一段假设性回答文档，再把假设文档（可选加上原查询）一起向量化，用「假设答案」的向量方向去召回真实上下文。`include_original=True` 时查询串数为 2（假设文档 + 原查询），`False` 时为 1（`demo_14` 快照）。经 `TransformQueryEngine` 包装后比裸查询多 1 次 LLM 调用（裸查询 1 次、包装后 2 次）。

追问点：`QueryBundle` 上真实字段名是 `custom_embedding_strs`，mini 为 `embedding_strs`；真实方法入口是 `.run(bundle)`，mini 是 `.transform(bundle)`（`mini_deltas.md`）。

**C-17 问：RouterRetriever 路由的三要素是什么？选择器解析格式两侧有何差异？**

30 秒答法：三要素是选择器（selector）、候选检索器集合、单/多选策略。真实侧 `RouterRetriever` 接收 `RetrieverTool` 列表，选择器接口为 `BaseSelector.select(choices: Sequence[ToolMetadata], query: QueryBundle) -> SelectorResult`（`base/base_selector.py:72`），候选项即 `ToolMetadata`（name / description）；`SingleSelection` 结果字段为 `index: int`（0 基）与 `reason: str`（L13-17）。`LLMSingleSelector` 解析 JSON 列表 `[{"choice": 1, "reason": "..."}]`，非 JSON 抛 `ValueError`；mini 侧接收 `dict[str, BaseRetriever]`，选择器用正则取首个整数（`retrievers/router_retriever.py:20`，mini `retrievers.py:225`）。`demo_13` 实测两条查询分别落到材料/线束索引与物流/预测索引。

追问点：`RouterQueryEngine` 直接返回选定 query engine 的 `Response`（`query_engine/router_query_engine.py:95`）；mini 未实现该引擎，案例只对照 RouterRetriever，不伪造输出。选择器另有 embedding 相似度选择器与 pydantic 选择器两条路线，入参形状同为 `choices` 元数据 + 查询包，返回结构同为 `SelectorResult`。

### C.8 组成 8 · 后处理与重排

**C-18 问：NodePostprocessor 链的顺序语义是什么？**

30 秒答法：每个后处理器实现 `postprocess_nodes`，链上前一个的输出就是后一个的输入（真实 `postprocessor/node.py:70` 家族，mini `postprocessors.py:23`）。通常顺序是：过滤类先裁掉低分/不命中节点，替换类改写节点正文，重排类再调整顺序。`demo_15` 的链顺序为：相似度阈值过滤 → 关键词排除 → 窗口正文替换 → LLMRerank 重排。

追问点：mini 入口 `apply_postprocessors` 串联整条链（`postprocessors.py:161`）；重排类只改顺序与分数，不会新增节点，过滤类才减少候选数量。

**C-19 问：`KeywordNodePostprocessor` 本机为什么抛 `ImportError`？真实依赖什么？**

30 秒答法：真实侧关键词后处理依赖 spacy，未安装时抛 `ImportError: Spacy is not installed, please install it with pip install spacy`（`demo_15` 实测降级跳过）；mini 侧用子串匹配实现，不依赖 spacy。参数分两组：`required_keywords`（必须命中）与 `exclude_keywords`（必须排除）（真实 `postprocessor/node.py:26`，mini `postprocessors.py:51`）。

追问点：案例在依赖缺失时降级继续、保留其余后处理器结果，不伪造关键词命中；生产环境若要真实关键词能力，需要安装 spacy 并加载对应语言模型。

**C-20 问：`AutoMergingRetriever` 的 `simple_ratio_thresh` 判定什么？**

30 秒答法：对同一父节点下的子节点集合，若命中子节点数 / 父节点全部子节点数大于阈值（默认 `0.5`），就把父节点作为结果返回（真实 `retrievers/auto_merging_retriever.py:26`，mini `retrievers.py:374`）。`demo_16` 实测 4 个子节点命中、阈值 0.5，两侧都合并出父节点。真实侧沿层级递归向上合并，父节点分数取子节点均分；mini 只合并一层，父节点分数置 `None`，并通过 `last_merges` 记录合并明细。

追问点：窗口能力由 `SentenceWindowNodeParser` 提供：`window_size`（默认 3）句拼接成 `window` 元数据，正文保留单句（`splitters.py:155`）；`MetadataReplacementPostProcessor` 再把窗口正文替换回节点。

### C.9 组成 9 · 回答合成

**C-21 问：五种合成模式各自的 LLM 调用次数口径是什么？**

30 秒答法：`simple_summarize` 一次把全部上下文塞给 LLM，1 次；`refine` 首节点走 text_qa 模板、后续节点走 refine 模板，N 个节点 N 次；`accumulate` 逐节点抽取答案再拼接，N 次；`compact` 先用 PromptHelper 装箱，按箱 refine，调用次数等于箱数；`tree_summarize` 视配对或装箱情况。`demo_19` 实测：simple 1、refine 4、accumulate 4、compact 1；tree_summarize 真实 1 次（4 节点打成 1 块）、mini 3 次（配对两两合并）。

追问点：模式与类的映射由 `get_response_synthesizer(response_mode=...)` 完成（真实 `response_synthesizers/factory.py:38`，mini `synthesize.py:310`）；`demo_30` 快照实测映射表 `{'refine': 'Refine', 'compact': 'CompactAndRefine', 'tree_summarize': 'TreeSummarize', 'simple_summarize': 'SimpleSummarize', 'accumulate': 'Accumulate'}`。

**C-22 问：`PromptHelper` 的 `context_window` / `num_output` / `chunk_overlap_ratio` 怎么装箱？**

30 秒答法：可用预算为 `context_window - num_output`，`repack` 把节点打成 `list[list[NodeWithScore]]`（真实 `indices/prompt_helper.py:45`，mini `synthesize.py:51-69`）；`chunk_overlap_ratio` 控制装箱时相邻上下文的重叠比例。mini 暴露 `max_input_size = context_window - num_output` 属性，真实无该属性，`repack` 返回文本块策略并按 tokenizer 截断子块。compact 模式的箱数记在 mini metadata 的 `packs` 字段（`demo_19` compact 实测 `packs=1`）。

追问点：单节点超过预算时，真实按 tokenizer 截断子块；mini 单节点超预算不截断（`mini_deltas.md`）。compact 装箱若怀疑丢句子，对照 mini metadata 的 `packs`（箱数，与 compact LLM 调用次数相等）与每箱节点数：`demo_19` compact 实测 `packs=1`、4 节点打成 1 箱；箱数异常增多通常意味着上下文预算被切碎。

**C-23 问：检索不到时合成器会「说不知道」吗？怎么从 `Response` 字段判断答非所问？**

30 秒答法：不会。合成器只把检索上下文拼进 prompt 交给 LLM，本身不具备「拒答」逻辑；空节点时返回 `Empty Response`、`source_nodes=0`、`0 次 LLM 调用`（`demo_19` 第 2 节）。判断出处要看 `Response.source_nodes` 及其分数（`demo_20`：3 条 source_nodes，`0.5773 / 0.5047 / 0.3302`）；只有 `CitationQueryEngine` 会在回答里注入 `[1]/[2]` 编号（`query_engine/citation_query_engine.py:158`），mini 未实现该引擎。

追问点：`Response.metadata` 两侧结构不同——真实以节点 id 为键，mini 记 `llm_calls`、`packs` 等合成元信息；答非所问的排查顺序是先看 source_nodes 是否为空，再看分数是否整体偏低，最后才看 LLM 回答本身。

### C.10 组成 10 · 对话与记忆

**C-24 问：`ChatMemoryBuffer` 的 `token_limit` 截断策略是什么？超限丢哪几条？**

30 秒答法：从最新消息往回取，累计 token 数不超过 `limit - initial_token_count`，更早的消息丢弃；默认 `token_limit=3000`（真实 `DEFAULT_TOKEN_LIMIT=3000`，mini `memory.py:60` 同为 3000）。`demo_21` 用 `token_limit=12` 实测保留最近 2 条（第三轮 user/assistant）。预算异常分两种：`initial_token_count > token_limit` 时只有真实侧抛 `ValueError`（`chat_memory_buffer.py:120-121`），mini 不做该守卫、预算为负时直接走截断分支（`mini_llamaindex/memory.py:82-99`）；单条新消息本身超预算时，真实宽松兜底、原样返回最新一条交 LLM 自行处理（`chat_memory_buffer.py:150-152`），mini 则截断该条内容并通过 `last_truncated` 记录丢弃条数。

追问点：`ChatSummaryMemoryBuffer` 超限时把最旧一批消息摘要成一条 system 消息（默认 `token_limit=600`，mini `memory.py:135`）；`SimpleComposableMemory` 把次记忆源与主记忆拼接，真实格式化一条 system 消息，mini 直接拼在主记忆之前。

**C-25 问：Context / CondenseQuestion / Simple 三种 ChatEngine 的区别是什么？**

30 秒答法：`SimpleChatEngine` 纯对话、不检索；`CondenseQuestionChatEngine` 先把多轮历史压缩成一个独立问题，再拿这个问题去查询；`ContextChatEngine` 先检索相关上下文，再拼进 system prompt 回答（真实 `chat_engine/context.py:56`，mini `chat_engine.py:98`）。`demo_22` 实测：Condense 第二轮累计 3 次调用（压缩 1 次 + 查询 1 次 + 第二轮），Context 两轮 `source_nodes=2`。

追问点：`chat_mode` 字符串是旧入口，0.14.x 直接选择引擎类即可；真实返回 `AgentChatResponse`（带 chat_history / sources 结构），mini 返回轻量 `Response`（response / source_nodes / metadata）；`CondensePlusContextChatEngine` 与流式 chat mini 未实现。

### C.11 组成 11 · 工具与代理

**C-26 问：`FunctionTool` 怎么从函数签名造 schema？`ToolOutput` 带哪些字段？**

30 秒答法：`from_defaults` 解析函数签名，生成参数 schema（真实是 pydantic `fn_schema.model_fields`，mini 是 `metadata.parameters` 字典）；调用 `tool.call(**kwargs)` 返回 `ToolOutput`（真实 `tools/function_tool.py:71`，mini `tools.py:78 / 91`）。`demo_23` 实测：工具名 `price_of`，字段 `['item']`，`ToolOutput.content` 为「线束: 单价 12.5 元」。真实 `ToolOutput` 的公开字段为 `raw_input / raw_output / is_error`（`tools/types.py:111-113`），异常存私有属性 `_exception`（L115）并经 property `exception`（L159-161）暴露，mini 保留 `content / tool_name / raw_output`。

追问点：工具描述（`ToolMetadata.description`）直接决定 LLM 选不选这个工具——描述含糊、与其他工具语义重叠会导致选错或不选；`QueryEngineTool` 与 `RetrieverTool` 分别把查询引擎、检索器包成可被代理调用的工具。

**C-27 问：ReAct 一轮循环的文本协议是什么？解析失败怎么处理？**

30 秒答法：协议是 Thought / Action / Action Input：LLM 输出文本 → 解析器抽出工具名与参数 → 执行工具 → 把结果作为 Observation 回填进历史 → 再进下一轮（真实 `agent/react/formatter.py:51`、`output_parser.py:69`，mini `agents.py:38 / 44`）。`demo_24` 两轮收敛、2 次 LLM 调用。非法 JSON 真实侧抛 `ValueError` 交上层重试；mini 回退为 `{"input": 原文}`，不抛错。`max_iterations` 耗尽时真实抛 `WorkflowRuntimeError: Max iterations of N reached!`，mini 返回最后一轮文本。

追问点：真实 `ReActAgent` 是 Workflow 节点图（`agent/workflow/react_agent.py:38`），带流式与重试；mini 是同步文本循环，无 `early_stopping_method` 与工具错误重试，可观测字段为 `last_iterations`。

**C-28 问：FunctionAgent 为什么要求 LLM 必须是 FunctionCallingLLM？handoff 是什么？**

30 秒答法：真实侧校验 `llm.metadata.is_function_calling_model`，不满足抛 `ValueError: LLM must be a FunctionCallingLLM`（`agent/workflow/function_agent.py:19`，`demo_25` 实测）；mini 校验 LLM 是否实现 `plan()` 方法，缺失抛 `TypeError: LLM must implement plan()`。handoff 是代理之间的交接工具：真实自动生成的交接工具名是 `handoff`（参数 `to_agent / reason`），mini 按 `transfer_to_<agent_name>` 约定识别（`multi_agent_workflow.py:99`，mini `agents.py:202`）。`demo_27` 实测交接 1 次，最终答案一致。

追问点：编排入口是 `AgentWorkflow(agents=[...], root_agent=...)`；真实有 `AgentContext` 注册表与跨轮状态，mini 把状态挂在 `self.state`；`CodeActAgent` 真实侧存在，mini 未实现。

### C.12 组成 12 · 工作流、可观测与评测

**C-29 问：Workflow 在 core 目录里为什么大多只有 1 行？实体在哪？**

30 秒答法：`llama_index/core/workflow/*.py` 多为再导出壳，引擎实体在独立包 `llama-index-workflows`（顶层模块名 `workflows`）；`demo_30` 断言 `Workflow.__module__ == 'workflows.workflow'` 为 `True`。`instrumentation/` 同理，事件与 dispatcher 实体在 `llama-index-instrumentation` 包。Workflow 模型：`@step` 按事件类型注解分派，`ctx.send_event` 扇出事件，`ctx.collect_events` 汇聚，`StopEvent(result=...)` 结束运行（mini `workflow.py:102 / 80 / 85 / 42`）。

追问点：mini `Workflow` 是单线程顺序主循环，`timeout` 参数保留但未生效，`collect_events` 每类型只消费一条，事件类型靠参数注解 + `typing.get_type_hints` 解析；真实引擎支持异步事件流、采样与 OTel exporter。

**C-30 问：Faithfulness / Relevancy / RetrieverEvaluator 各评什么？hit_rate 与 MRR 怎么算？**

30 秒答法：`FaithfulnessEvaluator` 评答案是否被检索上下文支撑（忠实度）；`RelevancyEvaluator` 评答案与查询是否相关；`RetrieverEvaluator` 评检索集合质量。检索指标：`hit_rate` 是至少命中一个相关节点的查询占比；`MRR` 是首个相关节点排名倒数的均值（真实 `evaluation/retrieval/metrics.py:16 / 83`，mini `evaluation.py:71`）。`RetrieverEvaluator` 构造字段：`retriever`（必填）、`metrics`（基类 `BaseRetrievalEvaluator` 必填，`evaluation/retrieval/base.py:77`）、`node_postprocessors`（可选列表，默认 `None`，`evaluation/retrieval/evaluator.py:31-33`）；返回 `RetrievalEvalResult`，`metric_dict` 为「指标名 → `RetrievalMetricResult(score)`」，property `metric_vals_dict` 展开为 `Dict[str, float]`（`evaluation/retrieval/base.py:59 / 64`）。`demo_28` 实测：忠实度/相关性 score 1.0；命中查询 `hit_rate=1.0, mrr=1.0`，未命中查询 `0.0 / 0.0`。mini 另提供 `evaluate_queries` 聚合入口，只覆盖 hit_rate 与 mrr；真实另有 precision / recall / AP / NDCG。

追问点：限流组件真实侧有 `TokenBucketRateLimiter`（令牌桶）与 `SlidingWindowRateLimiter`（滑动窗口，`rate_limiter.py:60 / 218`），mini 未收录；评测器 YES/NO 判定两侧都按大写前缀匹配，mini 脚本回 YES 时 score 记 1.0。`evaluate` 逐条跑查询，批量聚合在真实侧需自行遍历结果取 `metric_vals_dict`；`node_postprocessors` 在检索之后、指标计算之前作用于命中节点。

## 附录 D 术语表

下表按出现顺序收录全书核心术语，中英对照并给出含默认值/单位的一句话定义。符号路径默认相对 `llama-index-core/llama_index/core/`；mini 对应项见括注。

| 术语 | 英文 | 定义（含默认值/单位） |
|---|---|---|
| 文档 | Document | 摄取的原始材料对象，继承 `Node`，携带 doc 级元数据与关系；真实 `schema.py:1097`，mini `schema.py:264`。 |
| 文本节点 | TextNode | 切分后的最小可检索单元，含 `text`、`metadata`、`embedding`、血缘关系；真实 `schema.py:765`，mini `schema.py:248`。 |
| 节点基类 | BaseNode | 所有节点的 Pydantic 基类，`id_` 默认 uuid4，`hash` 为内容指纹；真实 `schema.py:264`，mini `schema.py:93`。 |
| 带分数节点 | NodeWithScore | 检索结果包装：`node` + `score: Optional[float]`，附 `node_id` / `get_content()` / `get_score()` 快捷访问；真实 `schema.py:1035`，mini `schema.py:49`。 |
| 查询包 | QueryBundle | 一次查询的载体：`query_str`、查询向量、可选查询串列表；真实字段 `custom_embedding_strs`，mini 为 `embedding_strs`；真实 `schema.py:1449`，mini `schema.py:74`。 |
| 关联节点信息 | RelatedNodeInfo | 血缘引用的精简描述：`node_id` / `node_type` / `metadata` / `hash`；真实 `schema.py:249`，mini `schema.py:39`。 |
| 节点关系 | NodeRelationship | 枚举：SOURCE / PREVIOUS / NEXT / PARENT / CHILD；真实 `schema.py:207`，mini `schema.py:24`。 |
| 元数据模式 | MetadataMode | ALL / EMBED / LLM / NONE，控制 metadata 进入 embedding 侧还是 LLM 侧文本；真实 `schema.py:242`。 |
| 元数据过滤器 | MetadataFilter / MetadataFilters | 单条件（`key` / `value` / `operator`）与条件组合（`filters` + `condition` AND/OR）；真实 `vector_stores/types.py:94 / 142`，mini `stores.py:49 / 58`。 |
| 过滤算子 | FilterOperator | `== != > < >= <= in nin contains` 等；真实 `vector_stores/types.py:63`，mini `stores.py:34`。 |
| 读取器基类 | BaseReader | 加载器契约：`load_data()` 返回 `list[Document]`；真实 `readers/base.py:19`，mini `readers.py:25`。 |
| 目录读取器 | SimpleDirectoryReader | 按扩展名递归读取目录内文件；mini 只读 `.txt/.md`，`file_path` 为相对输入目录的 posix 路径；真实 `readers/file/base.py:208`，mini `readers.py:44`。 |
| 节点解析器 | NodeParser / TextSplitter | 文档 → 节点的变换接口层次；真实 `node_parser/interface.py:50 / 210`，mini `splitters.py:111 / 127`。 |
| 句子切分器 | SentenceSplitter | 按句切块的文本切分器；`chunk_size` 默认 1024、`chunk_overlap` 默认 20；真实 `node_parser/text/sentence.py:34`，mini `splitters.py:127`。 |
| 句子窗口解析器 | SentenceWindowNodeParser | 每句一节点，`window_size`（默认 3）句拼接写入 `window` 元数据；真实 `sentence_window.py:21`，mini `splitters.py:155`。 |
| 层级解析器 | HierarchicalNodeParser | 多层 chunk 分解（默认 `chunk_sizes=(512, 128)`），建立 PARENT/CHILD 链；真实 `hierarchical.py:76`，mini `splitters.py:196`。 |
| 摄取管线 | IngestionPipeline | 串联切分、去重、缓存、docstore upsert 的变换管线；真实 `ingestion/pipeline.py:262`，mini `ingestion.py:59`。 |
| 摄取缓存 | IngestionCache | 按 `transform_hash:doc_hash` 为键缓存节点列表；真实 `ingestion/cache.py:17`，mini `ingestion.py:32`。 |
| 文档存储策略 | DocstoreStrategy | 入库策略枚举：真实 `upserts / duplicates_only / upserts_and_delete`，mini `upserts / duplicates_only / update`；真实 `pipeline.py:242`，mini `ingestion.py:24`。 |
| 嵌入模型基类 | BaseEmbedding | 向量模型抽象：文本/查询/批量/聚合四个入口；真实 `base/embeddings/base.py:72`，mini `embeddings.py:45`。 |
| 占位嵌入 | MockEmbedding | 真实内置占位模型，返回常量 `[0.5]*embed_dim`，检索不排序；mini 同名类替换为哈希袋词向量；真实 `embeddings/mock_embed_model.py:10`，mini `embeddings.py:73`。 |
| 全局设置 | Settings | 模块级单例，承载 `llm` / `embed_model` / `node_parser` / `transformations`；真实属性惰性解析（无公开 `resolve_*` 方法），mini 暴露 `resolve_llm()` / `resolve_embed_model()`；真实 `settings.py`，mini `settings.py:19`。 |
| 索引基类 | BaseIndex | 索引抽象：`index_struct` / `docstore` / `_insert` / `as_retriever`；真实 `indices/base.py:25`，mini `indices.py:96`。 |
| 向量索引 | VectorStoreIndex | 最常用索引：文档 → 切分 → 向量化 → 三写；真实 `indices/vector_store/base.py:36`，mini `indices.py:135`。 |
| 索引结构字典 | IndexDict | 索引持久化结构：`nodes_dict` + `index_id`（`index_id` 继承自 `IndexStruct`）；真实 `data_structs/data_structs.py:179`（`nodes_dict`: vector_id→node.node_id），mini `indices.py:66`（`nodes_dict`: node_id→node.text）。 |
| 摘要索引 | SummaryIndex | 节点链表索引，旧名 `ListIndex` / `GPTListIndex`；真实 `indices/list/base.py:29`，mini `indices.py:250`。 |
| 关键词表索引 | KeywordTableIndex | 关键词到节点的倒排表索引；真实 `keyword_table/base.py:43 / 229`，mini `indices.py:303`。 |
| 存储上下文 | StorageContext | 三库 + KV 容器：docstore / index_store / vector_store / kvstore；真实 `storage/storage_context.py:53`，mini `stores.py:412`。 |
| 文档存储 | SimpleDocumentStore | 节点本体存储：`docs`（key=node_id）与 `ref_doc_info`；真实 `simple_docstore.py:20`，mini `stores.py:170`。 |
| 索引存储 | SimpleIndexStore | 索引结构存储；访问方法是 `index_structs()`，无 `index_structs_by_id` 属性；真实 `simple_index_store.py:19`，mini `stores.py:272`。 |
| 向量存储 | SimpleVectorStore | 进程内向量存储：`embedding_dict` / `text_id_to_ref_doc_id` / `metadata_dict`；真实 `vector_stores/simple.py:64`，mini `stores.py:323`。 |
| KV 存储 | SimpleKVStore | 通用键值存储：`put` / `get` / `persist`；真实 `simple_kvstore.py:16`，mini `stores.py:125`。 |
| 检索器基类 | BaseRetriever | 检索抽象：`retrieve`→`_retrieve`，异步 `aretrieve`→`_aretrieve`；真实 `base/base_retriever.py:34`，mini `retrievers.py:33`。 |
| 向量索引检索器 | VectorIndexRetriever | 按查询向量在 vector_store 召回 top-k；`similarity_top_k` 默认 2；真实 `indices/vector_store/retrievers/retriever.py:24`，mini `retrievers.py:72`。 |
| 融合检索器 | QueryFusionRetriever | 多路召回融合；模式 `reciprocal_rerank / relative_score / dist_based_score / simple`；真实 `fusion_retriever.py:33`，mini `retrievers.py:273`。 |
| 倒数排名融合 | RRF (Reciprocal Rank Fusion) | 融合公式 `1/(rank+k)`，`k=60.0`，rank 从 0 起；真实 `fusion_retriever.py:122-135`。 |
| 自动合并检索器 | AutoMergingRetriever | 子节点命中比例超过 `simple_ratio_thresh`（默认 0.5）则返回父节点；真实 `auto_merging_retriever.py:26`，mini `retrievers.py:374`。 |
| 后处理器基类 | BaseNodePostprocessor | 后处理契约：`postprocess_nodes(nodes, query_bundle)`；真实 `postprocessor/node.py` 家族，mini `postprocessors.py:23`。 |
| 相似度后处理器 | SimilarityPostprocessor | 按 `similarity_cutoff`（默认 0.0）保留分数 ≥ 阈值的节点；真实 `postprocessor/node.py:70`，mini `postprocessors.py:37`。 |
| LLM 重排 | LLMRerank | LLM 对候选节点打分排序；真实 `top_n=10`、`choice_batch_size=10`（`postprocessor/llm_rerank.py:40/43`，类 L23），mini `top_n=2`（`postprocessors.py:119`，类 L108）。 |
| 提示词助手 | PromptHelper | 上下文预算装箱：`context_window` / `num_output` / `chunk_overlap_ratio`；真实 `indices/prompt_helper.py:45`，mini `synthesize.py:51`。 |
| 合成器基类 | BaseSynthesizer | 检索上下文 → 回答的合成抽象；真实 `BaseSynthesizer`（`response_synthesizers/base.py:64`）：公开 `synthesize`（L232）内部调 `get_response`（L132）/ `get_response_from_messages`（L151），不存在 `_synthesize` 钩子；mini 类名 `ResponseSynthesizer`（`synthesize.py:105`）。 |
| 精炼合成 | Refine | 首节点 text_qa、后续节点 refine 迭代；N 节点 N 次 LLM 调用；真实 `refine.py:196`，mini `synthesize.py:149`。 |
| 紧凑精炼 | CompactAndRefine | PromptHelper 装箱后按箱 refine；调用次数 = 箱数；真实 `compact_and_refine.py:13`，mini `synthesize.py:181`。 |
| 树形汇总 | TreeSummarize | 节点自底向上两两合并；调用次数视配对/装箱；真实 `tree_summarize.py:20`，mini `synthesize.py:217`。 |
| 一次性汇总 | SimpleSummarize | 全部上下文一次塞给 LLM，1 次调用；真实 `simple_summarize.py:18`，mini `synthesize.py:260`。 |
| 逐段累加 | Accumulate | 逐节点抽取答案再拼接；N 节点 N 次调用；真实 `accumulate.py:21`，mini `synthesize.py:285`。 |
| 回答响应 | Response | 合成结果：`response` 文本、`source_nodes`、`metadata`；真实 `metadata: Optional[Dict[str, Any]]`（`base/response/schema.py:28`，锁定 commit 内无 `ResponseMetadata` 枚举类），mini 为 dict（记 `llm_calls` / `packs` 等合成元信息）；mini `synthesize.py:40`。 |
| 对话缓冲记忆 | ChatMemoryBuffer | 按 token 预算保留最近消息；`token_limit` 默认 3000；真实 `chat_memory_buffer.py:19`，mini `memory.py:50`。 |
| 摘要记忆缓冲 | ChatSummaryMemoryBuffer | 超限把最旧消息摘要成 system 消息；`token_limit` 默认 600；真实 `chat_summary_memory_buffer.py:26`，mini `memory.py:135`。 |
| 可组合记忆 | SimpleComposableMemory | 主记忆 + 多个次记忆源拼接；真实 `simple_composable_memory.py:14`，mini `memory.py:190`。 |
| 对话引擎基类 | BaseChatEngine | 对话契约：`chat` / `stream_chat` / `reset`；真实 `chat_engine/types.py:383`，mini `chat_engine.py:25`。 |
| 上下文对话引擎 | ContextChatEngine | 先检索再拼 system prompt 的对话引擎；真实 `context.py:56`，mini `chat_engine.py:98`。 |
| 工具基类 | BaseTool | 工具抽象：`metadata`（name / description / fn_schema）+ `call(**kwargs)`；真实 `tools/types.py:168`，mini `tools.py:39`。 |
| 函数工具 | FunctionTool | 从 Python 函数签名造 schema 的工具；真实 `function_tool.py:71`，mini `tools.py:70`。 |
| 工具输出 | ToolOutput | 工具调用结果：`content` / `tool_name` / 原始输入；真实公开字段为 `raw_input / raw_output / is_error`，异常经 `_exception` 私有属性 + `exception` property 暴露（`tools/types.py:111-115,159-161`）；mini `tools.py:31`。 |
| ReAct 代理 | ReActAgent | Thought/Action/Observation 文本循环代理；真实 Workflow 节点图 `react_agent.py:38`，mini 同步循环 `agents.py:72`。 |
| 函数代理 | FunctionAgent | 基于 function calling 的代理，要求 LLM 为 FunctionCallingLLM；真实 `function_agent.py:19`，mini `agents.py:160`。 |
| 代理工作流 | AgentWorkflow | 多代理编排：`agents=[...]` + `root_agent`；真实 `multi_agent_workflow.py:99`，mini `agents.py:202`。 |
| 函数调用 LLM 抽象 | FunctionCallingLLM | 结构化工具调用协议：`_prepare_chat_with_tools` / `get_tool_calls_from_response`；真实 `llms/function_calling.py:24`，mini `agents.py:141`（`plan`）。 |
| 工作流事件 | Event / StartEvent / StopEvent | Workflow 节点间传递的消息；`StopEvent(result=...)` 携带最终结果；mini `workflow.py:30 / 38 / 42`。 |
| 工作流上下文 | Context | Workflow 节点间共享状态与事件通道：`send_event` / `collect_events` / `get` / `set`；mini `workflow.py:57`。 |
| 工作流步骤 | step | 装饰器，把函数注册为 Workflow 节点，按事件类型注解分派；mini `workflow.py:102`。 |
| 调度器 | Dispatcher | 事件/span 分发中枢；真实实体在 `llama-index-instrumentation`，mini `observability.py:89`。 |
| 忠实度评测器 | FaithfulnessEvaluator | 评答案是否被上下文支撑；真实 `faithfulness.py:98`，mini `evaluation.py:22`。 |
| 相关性评测器 | RelevancyEvaluator | 评答案与查询的相关性；真实 `relevancy.py:42`，mini `evaluation.py:47`。 |
| 检索评测器 | RetrieverEvaluator | 评检索集质量；真实 `retrieval/evaluator.py:16`，mini `evaluation.py:71`。 |
| 命中率 | HitRate | 至少命中一个相关节点的查询占比，取值 [0, 1]；真实 `metrics.py:16`。 |
| 平均倒数排名 | MRR (Mean Reciprocal Rank) | 首个相关节点排名倒数的均值，取值 [0, 1]；真实 `metrics.py:83`。 |
| 限流器 | RateLimiter | 令牌桶 `TokenBucketRateLimiter` 与滑动窗口 `SlidingWindowRateLimiter`；真实 `rate_limiter.py:60 / 218`，mini 未收录。 |
| 检索增强生成 | RAG (Retrieval-Augmented Generation) | 先检索私有上下文再交给 LLM 生成答案的链路；本教程按十二组成拆解。 |
| 代理交接 | Handoff | 多代理之间把对话控制权移交给另一个代理的工具能力；真实工具名 `handoff`，mini 约定 `transfer_to_<name>`。 |
| 假设文档检索 | HyDE (Hypothetical Document Embeddings) | LLM 先生成假设答案文档，再用其向量方向召回真实上下文；真实 `query_transform/base.py:96`，mini `query.py:34`。 |
| 子问题查询引擎 | SubQuestionQueryEngine | 把复杂问题拆成子问题逐个查询再汇总；真实 `sub_question_query_engine.py:37`，mini `query.py:101`。 |
| 路由检索器 | RouterRetriever | 选择器 + 候选检索器集合的多路路由；真实 `router_retriever.py:20`，mini `retrievers.py:225`。 |
| 嵌入维度 | embed_dim | 向量长度，教学离线模型默认 16；真实 `MockEmbedding` 由构造参数给定。 |
| 余弦相似度 | Cosine Similarity | 点积 / (‖a‖·‖b‖)，取值 [-1, 1]，零向量参与时记 0.0；mini `embeddings.py:35`。 |
| 块重叠 | chunk_overlap | 相邻切块之间回带的 token 数，默认 20；用于保留跨块上下文。 |

## 附录 E 版本口径与变更记录

### E.1 基线版本信息

| 项 | 口径 |
|---|---|
| 仓库基线 | `run-llama/llama_index` main，commit `84453fa82764fb8053e4ab9e32d68be486f1230d`（短号 `84453fa`，2026-12-21 21:42:52 UTC，提交信息 `feat(anthropic): Add support for Claude Opus 5.6 & Sonnet 5.6 (#25080)`） |
| 精读包 | `llama-index-core 0.14.27`；`pyproject.toml`：`version = "0.14.27"`、`requires-python = ">=3.11,<4.0"`、`license = "MIT"` |
| PyPI 状态 | PyPI 最新发布为 `0.14.26`；`0.14.27` 是 main 上尚未发布到 PyPI 的版本，不能通过 `pip install llama-index-core==0.14.27` 获取 |
| 实测版本 | `.venv` 内 `llama_index.core.__version__ == "0.14.27"`（源码安装） |
| 源码副本 | 默认 `D:\日常办公\harness-tutorial\_refs\llama_index`；可用环境变量 `LLAMA_INDEX_SRC_ROOT` 覆盖（`word/build_word.py:37`） |
| 源码安装命令 | 在工程根目录 PowerShell 执行 `pip install ..\_refs\llama_index\llama-index-core`（即指向源码副本的相对路径安装；`_refs\llama_index` 与教程目录同在 `harness-tutorial` 下）；`.venv` 内同步装好 `llama-index-workflows 2.26.1`、`llama-index-instrumentation 0.6.0`、`pydantic 2.14.4`、`sqlalchemy 2.1.10` |
| 商业口径 | 2026 年 LlamaIndex 公司重心转向 LlamaParse / LlamaCloud 云端文档解析；开源 `llama-index-core` 仍是开放工具集，本教程不依赖 LlamaParse 与任何付费 API |

### E.2 口径对照表（文档 / 旧教程 vs 锁定源码）

下表 13 条与 `docs/source_map.md` 第 2 节同源；凡官方文档或旧教程与锁定源码冲突处，讲义两写，不再另行推断。

| # | 说法（文档或旧教程） | 锁定源码口径（文件:行号） | 讲义处理 |
|---|---|---|---|
| 1 | `CustomLLM` 子类要实现 `_complete` / `_stream_complete` | 抽象方法 `complete` / `stream_complete`（`base/llms/base.py:112`、`base.BaseLLM`）；只实现 `_complete` → `TypeError: Can't instantiate abstract class` | 两写；`_support.ScriptedLLM` 走 `complete` / `stream_complete` |
| 2 | `from llama_index.core import TextNode` | 顶层 `__all__`（44 项）不含 `TextNode`；`TextNode` 在 `schema.py:765` | 讲义一律 `from llama_index.core.schema import TextNode` |
| 3 | `index.index_store` | `VectorStoreIndex` 无 `index_store` 属性；有 `index_struct` / `docstore` / `vector_store` / `storage_context`；index_store 在 `storage_context.index_store` | 三库图按 `storage_context` 画 |
| 4 | `index.index_store.index_structs_by_id` | `SimpleIndexStore` 无此属性，方法是 `index_structs()`（`storage/index_store/simple_index_store.py:19` 起） | 用 `index_structs()` |
| 5 | `from llama_index.core.embeddings.base import BaseEmbedding` | 无 `embeddings/base.py`；`BaseEmbedding` 在 `base/embeddings/base.py:72`，`core.embeddings` 仅再导出 | 写 `base.embeddings.base` |
| 6 | 「Workflow 在 `llama_index/core/workflow/` 实现」 | 该目录文件多为 1 行 re-export；实体在独立包 `llama-index-workflows`（`import workflows`，`Workflow.__module__ == 'workflows.workflow'`） | 讲义说明「壳在 core，真身在 workflows 包」 |
| 7 | 「`instrumentation` 在 core 里实现」 | `instrumentation/` 多数文件 1 行 re-export；事件与 dispatcher 在 `llama-index-instrumentation` 包 | 同上 |
| 8 | `MultiAgentWorkflow` | 无此类；`agent/workflow/multi_agent_workflow.py:99` 定义的是 `AgentWorkflow` | 讲义只用 `AgentWorkflow` |
| 9 | `MockEmbedding` 随机向量 | 返回常量 `[0.5] * embed_dim`（`embeddings/mock_embed_model.py` 的 `_get_vector`），对所有文本相同 → 检索排序无意义 | 用哈希袋词向量 `DeterministicEmbedding` / mini `MockEmbedding` |
| 10 | `HyDEQueryTransform` 在 `hyde_transform.py` | 在 `indices/query/query_transform/base.py:96` | 写 `base.py` |
| 11 | `MetadataReplacementPostprocessor`（小写 p） | 真实类名 `MetadataReplacementPostProcessor`（`postprocessor/metadata_replacement.py:8`） | 统一真名 |
| 12 | 「`llama-index-core` 0.14.27 可以从 PyPI 装」 | PyPI 最新 0.14.26；main 的 `pyproject.toml` 写 0.14.27（未发布） | 真实侧用仓库源码安装；README 写清 |
| 13 | 「`query_engine` 在 `indices/query/query_engine/`」 | 顶层 `query_engine/` 目录（`retriever_query_engine.py:25`、`router_query_engine.py:95`、`sub_question_query_engine.py:37`、`citation_query_engine.py:158`） | include 路径写 `query_engine/...` |

### E.3 旧 API 迁移表（0.10 / 0.11 旧写法 → 0.14.27 写法）

| 旧写法 / 旧概念 | 0.14.27 写法 | 依据文件:行号 |
|---|---|---|
| `ServiceContext.from_defaults(...)` / `set_global_service_context(...)` | 用全局 `Settings` 单例配置 `llm` / `embed_model` / `node_parser` / `transformations`；`ServiceContext` 仅剩 48 行兼容壳 | `service_context.py:4`；`settings.py` |
| `GPTVectorStoreIndex` / `GPTListIndex` 旧类名 | `VectorStoreIndex` / `SummaryIndex`（`ListIndex` 为 `SummaryIndex` 别名） | `indices/vector_store/base.py:36`；`indices/list/base.py:29` |
| `chat_mode="condense_question"` 字符串入口 | 直接实例化对应引擎类：`CondenseQuestionChatEngine` / `ContextChatEngine` / `SimpleChatEngine` / `CondensePlusContextChatEngine` | `chat_engine/types.py:444`；`chat_engine/context.py:56` |
| 旧 `chat_engine` 导入路径（如挂在 `indices/query/` 下） | 顶层 `query_engine/` 目录导入 | `query_engine/retriever_query_engine.py:25` 等 |
| `DocstoreStrategy.upserts_and_delete`（误以为存在 `UPDATE` 策略） | 真实枚举三值 `upserts / duplicates_only / upserts_and_delete`；无 `UPDATE`；「删旧重建」在真实侧由 upsert 比对承担，mini 才独立为 `update` | `ingestion/pipeline.py:242`；`mini_deltas.md` 第二节 |
| `refresh_ref_doc(doc)` 单数方法 | 真实为已弃用的 `refresh_ref_docs([doc]) -> List[bool]`，内部做哈希比对；mini 提供单数 `refresh_ref_doc(doc)`（删旧插新） | `indices/vector_store/base.py:36`；`demo_11_incremental.txt` |
| `from llama_index.core import TextNode` | `from llama_index.core.schema import TextNode` | `schema.py:765`；口径表 #2 |
| `index.index_store` 访问索引存储 | `index.storage_context.index_store` | `storage/storage_context.py:53`；口径表 #3 |
| `SimpleIndexStore.index_structs_by_id` 字典 | `SimpleIndexStore.index_structs()` 方法 | `storage/index_store/simple_index_store.py:19`；口径表 #4 |
| `llama_index.core.embeddings.base.BaseEmbedding` | `llama_index.core.base.embeddings.base.BaseEmbedding` | `base/embeddings/base.py:72`；口径表 #5 |
| `MultiAgentWorkflow` 类 | `AgentWorkflow`（`agent/workflow/multi_agent_workflow.py`） | `multi_agent_workflow.py:99`；口径表 #8 |
| `MetadataReplacementPostprocessor` | `MetadataReplacementPostProcessor`（大写 P） | `postprocessor/metadata_replacement.py:8`；口径表 #11 |
| `CustomLLM` 实现 `_complete` / `_stream_complete` | 实现 `complete` / `stream_complete` 抽象方法 | `base/llms/base.py:112 / 168`；口径表 #1 |
| 用真实 `MockEmbedding` 做检索演示 | 常量向量不产生排序，改用哈希袋词向量（真实 `DeterministicEmbedding` / mini `MockEmbedding`） | `embeddings/mock_embed_model.py:10`；口径表 #9 |

### E.4 变更记录与质量基线

1）**锁定 commit**：讲义所有真实源码锚点均对应 commit `84453fa`（2026-12-21 UTC）；`llama-index-core` 包内 `llama_index/core/` 共 480 个 `.py` 文件，`indices/` 90 个、`query_engine/` 26 个、`retrievers/` 6 个、`response_synthesizers/` 13 个、`node_parser/` 25 个、`ingestion/` 7 个、`storage/` 22 个、`agent/` 16 个。
2）**测试基线**：`python -m unittest discover -s tests -t .` 实测 `Ran 310 tests ... OK (skipped=6)`；`.venv` 解释器下 `Ran 310 tests ... OK`，6 条真实侧对照用例真跑通过。案例基线：`python demos\run_all.py --check` 实测 `32 通过 / 0 失败 / 共 32 个案例`；`outputs/expected/` 32 份快照共 997 行。
3）**测试暴露并已修复的 mini 缺陷**（详见 `docs/test_report.md`）：摄取管线文档去重失效（补 `doc_hashes` 登记表与哈希跳过逻辑）；`NodeWithScore` 缺 `node_id` 快捷属性；`Document` 不接受 `doc_id=` 别名；RRF 排名起点与 relative_score 归一化口径（对齐真实 `1/(rank+60)` 与 MinMax 累加）；`VectorStoreIndex.__init__` 忽略 `index_struct` 关键字。
4）**如实登记的 mini 版简化**：未实现 `DocumentSummaryIndex`、`RouterQueryEngine`、`CitationQueryEngine`、`CondensePlusContextChatEngine`、`CodeActAgent`、`TokenBucketRateLimiter`；`AutoMergingRetriever` 只合并一层；`RouterRetriever` 用 dict 而非 `list[RetrieverTool]`；选择器与 `LLMRerank` 用正则而非 JSON 结构化输出；`Workflow` 单线程、`collect_events` 每类型只消费一条；`RetrieverEvaluator` 多一个 `evaluate_queries` 且 id 双匹配；`FunctionTool` 参数类型一律 `string`。完整差异以 `docs/mini_deltas.md` 第二节为准。
5）**构建与打包**：`python word\build_word.py` 生成 Word 讲义；`python scripts\make_zip.py` 打包源码包 `LlamaIndex教程_源码.zip`，排除 `.venv`、`__pycache__`、`outputs/_work`、`.git`、`.docx` 与 `.zip` 自身。

### E.5 版本核查命令与复现清单

下面的命令用于在新环境复核版本口径，均可在工程根目录 PowerShell 执行。版本断言以运行时实测为准，不以文档描述为准：

1）确认真实侧版本与源码根：`.\.venv\Scripts\python.exe -c "import llama_index.core as c; print(c.__version__)"`，实测输出 `0.14.27`；若环境变量 `LLAMA_INDEX_SRC_ROOT` 被改写，`build_word.py` 与 include 解析会指向该目录下的源码副本。
2）确认基线 commit：在 `_refs\llama_index` 副本内执行 `git log -1 --format="%h %ci %s"`，实测短号 `84453fa`、时间 `2026-12-21`、提交信息为 Anthropic 模型支持相关的 `#25080` 合并提交。
3）确认关键依赖版本：`pip show llama-index-workflows llama-index-instrumentation pydantic sqlalchemy`，实测 `2.26.1 / 0.6.0 / 2.14.4 / 2.1.10`；这些版本随 `.venv` 内的源码安装锁定，不从 PyPI 拉取 `llama-index-core 0.14.27`。
4）复现测试与案例基线：先跑 `python demos\run_all.py --check` 确认 32 个案例快照全部一致，再跑 `python -m unittest discover -s tests -t .` 确认 310 条用例（默认解释器 6 条 SKIP）；换 `.venv` 解释器再跑一次确认 6 条真实侧对照用例真跑通过。
5）复核讲义 include：`python word\check_includes.py` 不带参数时校验 `word/content/` 全部 Markdown；新增或改动源码锚点后必须重跑，确认区间合法、行号不越界。

需要特别说明的口径风险有三处。其一，`0.14.27` 只存在于本地源码副本，PyPI 上不可安装；任何部署文档若写 `pip install llama-index-core==0.14.27` 都会失败，正确做法是指向源码副本安装或锁定可发布的 `0.14.26` 并核对行为差异。其二，真实侧 Workflow 与 instrumentation 的实体分别在独立包 `llama-index-workflows`、`llama-index-instrumentation`，core 目录下的同名文件多为一行再导出；升级时要同时核对这两个独立包的版本，不能只看 `llama-index-core` 版本号。其三，旧教程里的 `ServiceContext`、`GPT*Index` 类名、`chat_mode` 字符串、`MultiAgentWorkflow` 类名等写法在 0.14.27 上已废弃或不存在，迁移时按 E.3 对照表逐项替换；遇到表中未登记的旧写法，先在锁定源码里 grep 符号定义，确认是再导出、别名还是已删除，再决定兼容方案。

### E.6 口径冲突的处理原则与变更登记方式

本教程对「文档口径与锁定源码口径冲突」的处理原则固定为三条：先在锁定 commit `84453fa` 的源码里定位符号定义，以源码行为为准；讲义正文两写，即先写文档或旧教程的说法，再写锁定源码口径并附文件:行号；冲突条目登记到 `docs/source_map.md` 第 2 节的口径对照表，附录 E.2 与该表同源，不新增未经核实的行号。这样做的目的是让读者能区分「框架当前真实行为」与「历史教程残留说法」，避免把已废弃的 API 或再导出壳当成实现入口。

变更登记按来源分三类。第一类是基线变更：commit、包版本、Python 版本要求、依赖包版本发生变化时，更新 E.1 基线表与 `docs/test_report.md` 的环境节，并在新环境重跑五条命令复核。第二类是案例与测试变更：快照刷新（`run_all.py --update`）、用例增删、mini 缺陷修复，都在 `docs/test_report.md` 记录发现方式、根因与修复点；附录 E.4 只汇总结论，不重复展开细节。第三类是 mini 简化登记：任何真实有而 mini 省略的行为，必须写入 `docs/mini_deltas.md` 第二节，并在对应案例快照的「对照小结」里以「已知差异」呈现；讲义正文出现「mini 版简化」字样时，只能引用该表内已登记的条目。后续若升级到新的 llama-index-core 版本，应先重新扫描源码锚点、更新 `source_map.md`，再回填本附录 B 表与 E 表，顺序不能颠倒。
