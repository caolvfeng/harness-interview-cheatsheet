# RAGAS 工程化教程（基于真实 ragas v0.4.4 与 mini_ragas）

以 `vibrantlabsai/ragas` 真实源码为基线，配一个纯 Python 教学内核 `mini_ragas`（21 个 `.py` / 3,794 行，零第三方依赖），用 25 个离线 demo 讲清 RAG 评测的数据模型、合成测试集、检索侧与生成侧指标、批量执行与回归门禁闭环。

**基线**：`vibrantlabsai/ragas` tag **v0.4.4**，commit `8c63f10d500c44efbf24fdb9e2920de2104c321c`，包名 `ragas`，Apache-2.0，`requires-python >=3.9`。实测规模：`src/ragas/` 238 个 `.py` / 41,127 行。真实侧只读不装不跑 → 双轨：**真实源码只读锚点（讲义内嵌片段）+ 纯 Python `mini_ragas` 离线镜像**。

## 讲义

`RAGAS_工程化教程_基于真实ragas与mini_ragas源码.md`

- 结构：第零篇 前置课（4 节）+ 五篇 24 章 + 附录 A–E
- 五篇：① 数据模型（第 1–4 章）② 合成测试集（第 5–9 章）③ 检索侧指标（第 10–13 章）④ 生成侧指标（第 14–18 章）⑤ 工程化与求职（第 19–24 章）
- 每章五段式：本章目标与前置 → 术语卡 → 真实源码逐段讲解 → 动手验证 → 自测题与答案

## 目录结构

```text
ragas_tutorial/
├── RAGAS_工程化教程_基于真实ragas与mini_ragas源码.md
├── mini_ragas/          # 教学内核：21 个 .py / 3,794 行，顶层 __all__ 105 项
├── demos/               # 25 个离线案例（prelude_01–02 + demo_01..23）+ _support.py + run_all.py
├── tests/               # 12 个 unittest 文件 / 341 条
├── outputs/expected/    # 25 份确定性输出快照
└── README.md
```

## 快速开始

```powershell
cd rag_tutorials\ragas_tutorial
python demos\run_all.py --check                      # 全部 25 个案例与快照比对（纯标准库）
python demos\run_all.py --check --only demo_09
python -m unittest discover -s tests -t .            # 341 条单元测试
```

实测（纯标准库，无需安装任何第三方包）：demos `25 通过 / 0 失败`；tests `Ran 341 tests ... OK`。

## 已知边界

- 本教程未安装、未运行真实 `ragas` 包；凡「运行输出」均来自 `mini_ragas` 与 `demos`，快照只记 mini 实测输出，真实侧只做源码锚点对照。
- 教学补充模块：`gate.py`（基线对比与阈值门禁）、`feedback.py`（bad case 挖样并追加回归集）是教程在外部 CI 层自建的镜像；真实仓库 v0.4.4 **无内置阈值门禁**，CLI baseline 对比仅展示 baseline 与 delta，`validation.py` 只做列存在性与单/多轮类型校验。
- 几处易错口径（讲义按基线源码核实）：默认 4 指标 `answer_relevancy / context_precision / faithfulness / context_recall`；AnswerRelevancy `strictness=3`；AnswerCorrectness `weights=(0.75, 0.25)` 事实性在前；Faithfulness 不接收 reference；空 claim / 空回答记 NaN 而非 0；上下文 Precision 全不相关时为 0.0 而非 NaN。
- mini 相对真实侧的简化：哈希向量 vs 真实 embedding、脚本化 `Judge` vs 真实 LLM、内存样本仓库 vs 真实 Dataset/执行器；与 DeepEval / TruLens / RAGChecker 等第三方对照只做定性维度对照，不引用未核验数字。