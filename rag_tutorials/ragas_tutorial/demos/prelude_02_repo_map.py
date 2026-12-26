# -*- coding: utf-8 -*-
"""prelude_02_repo_map —— 第零篇 0.1：真实侧 vs mini 侧的仓库规模地图。

展示什么
--------
1. 真实 ragas v0.4.4 仓库分层规模（硬编码自 ``_work/source_lines_part1.txt`` 全局事实，
   只读源码、未在本机遍历运行）；
2. mini 侧用 ``pathlib`` 现算自身包的公开导出项数、``.py`` 文件数与总行数；
3. 真实侧顶层文件 / 子包与 mini 模块的对照表。

对应讲义：第零篇 0.1「仓库地图与『评测即 Harness』定位」。
真实锚点：``src/ragas/__init__.py``、``src/ragas/metrics/__init__.py``、
``src/ragas/testset/__init__.py``；mini 镜像：``mini_ragas/__init__.py``。
口径说明：真实侧数字来自只读源码侦察清单，本教程未安装未运行真实 ragas；不打印真实侧绝对路径。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

import _support as S  # noqa: E402
import mini_ragas  # noqa: E402

MINI_DIR = ROOT / "mini_ragas"

# 真实侧规模（来源 _work/source_lines_part1.txt 全局事实，commit 8c63f10d，硬编码）
REAL_TOTAL = {"py_files": 238, "lines": 41127, "top_level_py_files": 22, "top_level_lines": 6269}

REAL_SUBS = {
    "metrics": {"py_files": 114, "lines": 15683, "note": "顶层 37/8014，collections/ 77/7669"},
    "testset": {"py_files": 33, "lines": 4908},
    "llms": {"py_files": 9, "lines": 2334},
    "embeddings": {"py_files": 8, "lines": 2130},
    "prompt": {"py_files": 22, "lines": 3755},
    "integrations": {"py_files": 15, "lines": 2996},
    "backends": {"py_files": 8, "lines": 1642},
    "optimizers": {"py_files": 7, "lines": 1410},
}

REAL_ATTACH = {"tests_py_files": 110, "tests_lines": 25978, "examples_files": 59, "docs_files": 243}

# 真实侧顶层单文件 / 子包 → mini 模块对照（路径均相对仓库根，不含绝对路径）
REAL_TO_MINI = [
    ("evaluation.py", "evaluate.py", "批量评测入口 evaluate / aevaluate"),
    ("dataset_schema.py", "schema.py", "SingleTurn / MultiTurn 样本与数据集存取"),
    ("metrics/_faithfulness.py", "metrics_generation.py", "Faithfulness 忠实度指标"),
    ("metrics/_answer_relevance.py", "metrics_generation.py", "AnswerRelevancy 回答相关性"),
    ("metrics/_context_precision.py", "metrics_retrieval.py", "ContextPrecision 上下文精度"),
    ("metrics/_context_recall.py", "metrics_retrieval.py", "ContextRecall 上下文召回"),
    ("metrics/result.py", "result.py", "MetricResult / EvaluationResult 与聚合"),
    ("testset/graph.py", "graph.py", "Node / Relationship / KnowledgeGraph"),
    ("testset/transforms/", "transforms.py", "切分 / 抽取 / 相似度构建器"),
    ("testset/synthesizers/", "synthesizers.py", "单跳 / 多跳合成器与 generate_testset"),
    ("cost.py", "judge.py", "TokenUsage 用量记录与脚本化 judge"),
    ("validation.py", "schema.py", "列名映射与必选列校验"),
    ("run_config.py", "executor.py", "RunConfig / Executor 执行器"),
    ("cache.py", "cache.py", "缓存后端与 cacher 装饰器"),
    ("utils.py", "utils.py", "分词 / 切句 / 聚合 / 哈希工具"),
]


def main() -> None:
    print("prelude_02_repo_map — 真实 ragas v0.4.4 与 mini_ragas 教学镜像的规模地图")

    print(S.section("0.1.1 真实侧仓库总规模（只读源码侦察清单，硬编码）"))
    print(S.kv("real_total", REAL_TOTAL))
    print(S.kv("real_attachments", REAL_ATTACH))

    print(S.section("0.1.2 真实侧子包分层（文件数 / 行数）"))
    for name, value in REAL_SUBS.items():
        print(S.kv(name, value))

    print(S.section("0.1.3 mini_ragas 包本地实测（Path.glob 现算，跨端一致）"))
    py_files = sorted(p.name for p in MINI_DIR.glob("*.py"))
    total_lines = sum(
        len(p.read_text(encoding="utf-8").splitlines()) for p in MINI_DIR.glob("*.py")
    )
    print(S.kv("mini_version", mini_ragas.__version__))
    print(S.kv("mini_python_files", len(py_files)))
    print(S.kv("mini_total_lines", total_lines))
    print(S.kv("mini_exports", len(mini_ragas.__all__)))
    print(S.kv("mini_files", py_files))

    print(S.section("0.1.4 真实侧顶层文件 / 子包 → mini 模块对照"))
    for real, mini, role in REAL_TO_MINI:
        print(S.kv(real, {"mini": mini, "role": role}))

    print(S.section("0.1.5 口径边界"))
    print(S.kv("note", "真实 ragas v0.4.4 仅作源码锚点对照，未安装未运行；mini 指标为规则化近似，不代表真实 LLM 判定。"))


if __name__ == "__main__":
    main()
