# LightRAG 工程化教程（基于真实 LightRAG v1.5.9 与 mini_lightrag）

以 `HKUDS/LightRAG` 真实源码为基线，配一个纯 Python 教学内核 `mini_lightrag`（21 个 `.py` / 3,561 行，零第三方依赖），用 29 个离线 demo 讲清图索引管线（分块 → 实体/关系抽取 → 归并建图 → 四类存储）、双层检索、生成与编排、增量更新与工程化。

**基线**：`HKUDS/LightRAG` tag **v1.5.9**（`__api_version__="0363"`），commit `df498b73c5f8717f5ec8dcc4adbc1c680a918d17`，包名 `lightrag-hku`，MIT，`requires-python >=3.11`。实测规模：`lightrag/` 215 个 `.py` / 214,189 行。真实侧只读不装不跑 → 双轨：**真实源码只读锚点（讲义内嵌片段）+ 纯 Python `mini_lightrag` 离线镜像**。

## 讲义

`LightRAG_工程化教程_基于真实LightRAG与mini_lightrag源码.md`

- 结构：第零篇 前置课（4 节）+ 五篇 28 章 + 附录 A–E
- 五篇：① 图索引（第 1–7 章）② 检索（第 8–13 章）③ 生成与编排（第 14–18 章）④ 工程化（第 19–24 章）⑤ 综合与求职（第 25–28 章）
- 每章五段式：本章目标与前置 → 术语卡 → 真实源码逐段讲解 → 动手验证 → 自测题与答案

## 目录结构

```text
lightrag_tutorial/
├── LightRAG_工程化教程_基于真实LightRAG与mini_lightrag源码.md
├── mini_lightrag/       # 教学内核：21 个 .py / 3,561 行，顶层 __all__ 127 项
├── demos/               # 29 个离线案例（prelude_01–02 + demo_01..27）+ _support.py + run_all.py
├── tests/               # 12 个 unittest 文件 / 300 条
├── outputs/expected/    # 29 份确定性输出快照
└── README.md
```

## 快速开始

```powershell
cd rag_tutorials\lightrag_tutorial
python demos\run_all.py --check                      # 全部 29 个案例与快照比对（纯标准库）
python demos\run_all.py --check --only demo_04
python -m unittest discover -s tests -t .            # 300 条单元测试
```

实测（纯标准库，无需安装任何第三方包）：demos `29 通过 / 0 失败`；tests `Ran 300 tests ... OK`。

## 已知边界

- 本教程未安装、未运行真实 `lightrag` 包；凡「运行输出」均来自 `mini_lightrag` 与 `demos`，快照只记 mini 实测输出，真实侧只做源码锚点对照。
- 核对真实源码时几处易错口径（讲义按基线源码核实）：默认查询模式 `mix`（真实侧第六种 `bypass` 不走检索，mini 只实现五模式）；`top_k 40 / chunk_top_k 20 / total 30000（含 200 buffer）/ cosine 0.2`；gleaning 只追加一轮；`CHUNK_SIZE=1200`、`OVERLAP=100`；DocStatus 真实 8 成员（mini 4）；`enable_llm_cache` 默认 True 且缓存无 TTL。
- 真实评测只有外部 RAGAS 打分 + oracle 召回 + 配对 run 对比，**没有**图构建抽取 P/R 指标与五模式并排 harness；讲义不做反写。
- mini 相对真实侧的简化：内存 KV/向量/图存储 vs JsonKV / NanoVectorDB / NetworkX / JsonDocStatus、哈希向量 vs 真实 embedding、`ScriptedLLM` vs 真实 LLM 角色、四角色路由计数为教学镜像、无 tiktoken 精确分词、无 API 服务。
- 与 Microsoft GraphRAG 等第三方的横向对比只做定性维度对照，不引用未核验的版本号与 benchmark 数字。