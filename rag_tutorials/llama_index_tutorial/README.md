# LlamaIndex 工程化教程（基于真实 llama-index-core 0.14.27 与 mini_llamaindex）

面向 Agent 工程师求职与工程落地的**机制级** LlamaIndex 教程：真实侧精读 `llama-index-core 0.14.27`，mini 侧用零第三方依赖的 `mini_llamaindex`（22 个 `.py` / 4,605 行，Python ≥3.12）把每一层机制摊开。两条轨道跑同一份语料、同一套离线模型，输出逐位可比。

**基线**：`run-llama/llama_index` main commit `84453fa`，`llama-index-core 0.14.27`（仓库 `pyproject.toml` 版本号；PyPI 最新发布为 0.14.26）。全程离线，不依赖 LlamaParse 云服务与任何 API Key。

## 讲义

`LlamaIndex_工程化教程_基于真实llama-index-core与mini_llamaindex源码.md`

- 结构：第零篇 前置课（4 节）+ 六篇 31 章 + 附录 A–E
- 六篇：① 数据基元与摄取 ② 向量化、索引与存储 ③ 检索、路由与查询理解 ④ 回答合成与对话 ⑤ 工具、代理与工作流 ⑥ 生产化、评测、综合与对照
- 每章五段式：本章目标与前置 → 术语卡 → 真实源码逐段讲解 → 动手验证 → 自测题与答案
- 讲义中的代码块已内嵌（标注来源文件与行号），无需额外源码副本即可阅读

## 目录结构

```text
llama_index_tutorial/
├── LlamaIndex_工程化教程_基于真实llama-index-core与mini_llamaindex源码.md
├── mini_llamaindex/     # 教学内核：22 个 .py / 4,605 行，顶层 __all__ 101 个名字
├── demos/               # 32 个离线案例（prelude_01–02 + demo_01..30）+ _support.py + run_all.py
├── tests/               # 10 个 unittest 文件 / 310 条；test_10_real_parity 为真实侧对照（缺包时 skip）
├── outputs/expected/    # 32 份确定性输出快照
└── README.md
```

## 快速开始

```powershell
cd rag_tutorials\llama_index_tutorial
pip install llama-index-core==0.14.27                        # demo 快照含真实侧对照，需装此包
python demos\run_all.py --check                              # 全部 32 个案例与快照比对
python demos\run_all.py --check demo_08                      # 只跑单个案例（位置参数，不支持 --only）
python -m unittest discover -s tests -t .                    # 310 条单元测试（纯标准库可跑）
```

- `demos` 依赖 `llama-index-core==0.14.27`：`demos/_support.py` 要 `from llama_index.core...` 取真实侧对照结果，`outputs/expected` 快照含真实侧段落。装上后 demos `32 通过 / 0 失败`；未装包时 demos 全部失败（`ModuleNotFoundError: No module named 'llama_index'`）。
- `tests` 纯标准库即可运行：`310 tests OK (skipped=6)`（6 条为真实 `llama-index-core` 对照，缺包自动 skip）；装上 `llama-index-core==0.14.27` 后 `310 tests OK` 全跑。
- `demos/run_all.py` 若发现当前解释器导入不到 `llama_index` 且工程内有 `.venv\Scripts\python.exe`，会自动切到 `.venv` 解释器再跑。

## 已知边界

- 2026 年官方重心转向 LlamaParse / LlamaCloud，但开源 `llama-index-core` 仍是数据基元、索引、检索、合成、代理、Workflow 的抽象层；本教程不依赖云端解析。
- 文档 / 旧教程与锁定源码冲突处两写；讲义以 `0.14.27` 源码为准。
- 讲义中真实侧只给源码锚点与内嵌片段，不编造真实运行结果；凡「运行输出」均来自 `mini_llamaindex` 与 `demos`。
- mini 与真实侧的已知差异（如 `SummaryIndex` 缺省合成模式对齐为 `compact`、`KeywordNodePostprocessor.required_keywords` 真实 OR / mini AND）在讲义对应章节标注为「mini 简化」。