# RAG 产品/框架工程化教程（7 套）

面向 Agent 工程师求职与工程落地的 **机制级** RAG 教程：每套以真实开源 RAG 产品为基线，配一个纯标准库教学内核（仅 `mini_haystack` 依赖 `jinja2` 做模板渲染）`mini_*`，用可离线运行的 demo + 确定性快照 + 单元测试把产品骨架逐层摊开。

所有讲义先总后分（全书总图 → 各组件分述），每章五段式（本章目标与前置 → 术语卡 → 真实源码逐段讲解 → 动手验证 → 自测题与答案），代码片段已内嵌在 Markdown 中并标注来源文件与行号。**全部离线**：不接任何模型 API、不需要 Key。

## 教程总览

| # | 教程 | 基线 | 讲义 | 教学内核 | 案例 | 单元测试 | 入口 |
|---|---|---|---|---|---:|---:|---|
| 1 | LlamaIndex | `llama-index-core 0.14.27`（commit `84453fa`） | 第零篇 4 节 + 六篇 31 章 + 附录 | `mini_llamaindex`（22 个 .py / 4,605 行） | 32 | 310 | [讲义](./llama_index_tutorial/LlamaIndex_工程化教程_基于真实llama-index-core与mini_llamaindex源码.md) · [README](./llama_index_tutorial/README.md) |
| 2 | Haystack | `haystack-ai 3.6.0`（commit `33e663d`） | 第零篇 4 节 + 六篇 31 章 + 附录 | `mini_haystack`（23 个 .py / 4,956 行，依赖 `jinja2`） | 32 | 200 | [讲义](./haystack_tutorial/Haystack_工程化教程_基于真实haystack与mini_haystack源码.md) · [README](./haystack_tutorial/README.md) |
| 3 | LangGraph | `langgraph 1.3.6` + `langchain-core 1.9.6` | 第零篇 4 节 + 六篇 31 章 + 附录 | `mini_langgraph`（11 个 .py / 2,194 行） | 32 | 233 | [讲义](./langgraph_tutorial/LangGraph_工程化教程_基于真实langgraph与mini_langgraph源码.md) · [README](./langgraph_tutorial/README.md) |
| 4 | RAGFlow | `infiniflow/ragflow` commit `229eb4d`（Go 服务） | 第零篇 4 节 + 六篇 31 章 + 附录 | `mini_ragflow`（17 个 .py / 2,707 行） | 32 | 297 | [讲义](./ragflow_tutorial/RAGFlow_工程化教程_基于真实RAGFlow与mini_ragflow源码.md) · [README](./ragflow_tutorial/README.md) |
| 5 | WeKnora | `Tencent/WeKnora 0.9.3`（commit `97f5362`，Go 服务） | 第零篇 4 节 + 六篇 30 章 + 附录 | `mini_weknora`（21 个 .py / 3,848 行） | 32 | 292 | [讲义](./weknora_tutorial/WeKnora_工程化教程_基于真实WeKnora与mini_weknora源码.md) · [README](./weknora_tutorial/README.md) |
| 6 | LightRAG | `HKUDS/LightRAG v1.5.9`（commit `df498b7`，MIT） | 第零篇 4 节 + 五篇 28 章 + 附录 | `mini_lightrag`（21 个 .py / 3,561 行） | 29 | 300 | [讲义](./lightrag_tutorial/LightRAG_工程化教程_基于真实LightRAG与mini_lightrag源码.md) · [README](./lightrag_tutorial/README.md) |
| 7 | RAGAS | `vibrantlabsai/ragas v0.4.4`（commit `8c63f10`，Apache-2.0） | 第零篇 4 节 + 五篇 24 章 + 附录 | `mini_ragas`（21 个 .py / 3,794 行） | 25 | 341 | [讲义](./ragas_tutorial/RAGAS_工程化教程_基于真实ragas与mini_ragas源码.md) · [README](./ragas_tutorial/README.md) |

合计 **206 章**、**214 个可运行案例**、**1,973 条单元测试**。

## 统一目录结构

```text
rag_tutorials/
├── <product>_tutorial/
│   ├── <Product>_工程化教程_....md    # 讲义全文（Markdown，代码片段已内嵌）
│   ├── mini_<product>/                # 教学内核（仅 mini_haystack 依赖 jinja2）
│   ├── demos/                         # N 个离线案例 + _support.py + run_all.py
│   ├── tests/                         # unittest 测试
│   ├── outputs/expected/              # N 份确定性输出快照
│   └── README.md                      # 基线、运行命令、实测结果、已知边界
└── README.md
```

每套只保留四类内容：**讲义（Markdown）、示例代码与教学内核、测试与快照、README**。讲义里引用的真实源码只读副本（`_refs/`，数万文件）不进仓库，代码片段已随讲义内嵌。

## 运行方式

各教程目录内执行（PowerShell / bash 同理）：

```powershell
cd rag_tutorials\lightrag_tutorial
python demos\run_all.py --check            # 跑全部案例并比对快照
python demos\run_all.py --check --only demo_07   # 只跑名字含 demo_07 的案例（仅限后 5 套）
python -m unittest discover -s tests -t .  # 单元测试
```

> `run_all.py` 的筛选参数分两种写法：**LlamaIndex / Haystack 用位置参数**（`python demos\run_all.py --check demo_08`，不支持 `--only`）；**LangGraph / RAGFlow / WeKnora / LightRAG / RAGAS 用 `--only demo_07`**。

| 教程 | Python | 额外依赖 | 说明 |
|---|---|---|---|
| LlamaIndex | ≥3.12 | `llama-index-core==0.14.27`（demo 快照必需） | 不装包时 tests 可跑 `310 OK (skipped=6)`（6 条真实对照自动 skip），但 demos 0/32（快照含真实侧对照，`_support.py` 会 import `llama_index.core`）；装包后 demos 32/32、tests 310 OK |
| Haystack | ≥3.11 | `jinja2`（必需，导入 `mini_haystack` 依赖）+ `haystack-ai==3.6.0`（demo 快照必需） | 缺 `jinja2` 时 demos/tests 都在 import 阶段失败；缺 `haystack-ai` 时 demos 0/32（快照含「真实侧对照（haystack 3.6.0）」段落）；两者齐备时 demos 32/32、tests 200 OK |
| LangGraph | ≥3.11 | 无（跑测试）；`langgraph==1.3.6` + `langchain-core==1.9.6`（demo 快照） | demo 快照含「真实 langgraph 1.3.6 对照」段落，未装包时该段落显示不可用、`--check` 不通过（0/32）；tests 233 OK (skipped=1) |
| RAGFlow | ≥3.11 | 无 | 纯标准库；demos 32/32、tests 297 OK |
| WeKnora | ≥3.11 | 无 | 纯标准库；demos 32/32、tests 292 OK |
| LightRAG | ≥3.11 | 无 | 纯标准库；demos 29/29、tests 300 OK |
| RAGAS | ≥3.11（原工程要求 3.9+） | 无 | 纯标准库；demos 25/25、tests 341 OK |

> 以上「实测」为 Windows 侧 Python 3.13.16 系统解释器（未安装任何第三方 RAG 包）复跑结果；装齐依赖后在工程 `.venv`（Python 3.13.16）下 7 套 demos 均全通过、tests 均 OK。

## 建议阅读顺序

1. **先读公共打底**：仓库根的 [`RAG与AgenticRAG_概念框架.md`](../RAG与AgenticRAG_概念框架.md)，建立总图。
2. **检索链路主线**：LlamaIndex（组件抽象最强）→ Haystack（管线编排最典型）→ LangGraph（图编排与状态机）。
3. **产品/服务化**：RAGFlow（深度文档解析 + 知识库服务）→ WeKnora（Go 服务 + 多检索模式 + 权限治理）。
4. **图检索与评测**：LightRAG（图索引 + 双层检索 + 增量更新）→ RAGAS（评测指标 + 合成测试集 + 回归闭环）。