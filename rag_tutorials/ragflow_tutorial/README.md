# RAGFlow 工程化教程（基于真实 RAGFlow 与 mini_ragflow）

以 `infiniflow/ragflow` 真实源码为基线，配一个纯 Python 教学内核 `mini_ragflow`（17 个 `.py` / 2,707 行，零第三方依赖），用 32 个离线 demo 讲清深度文档解析、知识编译、检索问答、Agent/工作流、平台工程与评测。

**基线**：`infiniflow/ragflow` commit `229eb4dcff41d67b3548c4960edbb5e2cf904054`（2026-12-25）。该版本服务端已整体 Go 化：`internal/` 4,254 个 `.go` / 1,329,168 行、`cmd/` 9 个 / 1,290 行；Python 只剩 `sdk/python/ragflow_sdk` 与 `test/`。因此教程采用双轨：**真实 Go 源码只读锚点（讲义内嵌片段）+ 纯 Python `mini_ragflow` 离线镜像**。

## 讲义

`RAGFlow_工程化教程_基于真实RAGFlow与mini_ragflow源码.md`

- 结构：第零篇 前置课（4 节）+ 六篇 31 章 + 附录 A–E
- 六篇：① 摄取与知识编译（第 1–7 章）② 检索与问答（第 8–13 章）③ 生成与 Agent（第 14–18 章）④ 平台工程（第 19–24 章）⑤ 评测与综合（第 25–29 章）⑥ 求职（第 30–31 章）
- 每章五段式：本章目标与前置 → 术语卡 → 真实源码逐段讲解 → 动手验证 → 自测题与答案

## 目录结构

```text
ragflow_tutorial/
├── RAGFlow_工程化教程_基于真实RAGFlow与mini_ragflow源码.md
├── mini_ragflow/        # 教学内核：17 个 .py / 2,707 行（errors / entities / repo / queue / deepdoc / chunker / embedding / docengine / retrieval / llm / knowledge / dialog / workflow / agent / security / evalmetrics）
├── demos/               # 32 个离线案例（prelude_01–02 + demo_01..30）+ _support.py + run_all.py
├── tests/               # 12 个 unittest 文件 / 297 条
├── outputs/expected/    # 32 份确定性输出快照
└── README.md
```

## 快速开始

```powershell
cd rag_tutorials\ragflow_tutorial
python demos\run_all.py --check                      # 全部 32 个案例与快照比对（纯标准库）
python demos\run_all.py --check --only demo_03
python -m unittest discover -s tests -t .            # 297 条单元测试
```

实测（纯标准库，无需安装任何第三方包）：demos `32 通过 / 0 失败`；tests `Ran 297 tests ... OK`。

## 已知边界

- 真实 RAGFlow 是 Go 服务 + 基础设施依赖（MySQL / 文档引擎 / 队列等），不可直接 import；本教程真实侧只读不改，运行输出一律来自 `mini_ragflow` 与 `demos`，快照只记 mini 实测输出。
- mini 相对真实侧的简化：内存 DB vs MySQL、内存文档引擎 vs 8 种后端、哈希向量 vs 真实 embedding、词典/规则抽取 vs LLM NER、`ScriptedModel` vs 真实 LLM、单进程队列 vs NATS JetStream + Kvrocks、无鉴权中间件、无 Canvas DSL 解释器、演示级 OCR、评测只做指标函数等；逐条登记在讲义「已知简化与差异」及对应章节。
- 语料为成本工程场景虚构文档，仅用于离线演示，不对应任何真实供应商、零件或报价数据。