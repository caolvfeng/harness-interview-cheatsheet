# -*- coding: utf-8 -*-
"""第 26 章 生成评测 —— faithfulness / citation_accuracy / refusal_accuracy。

真实锚点：internal/observability 与离线评测脚本（答案忠实度、引用准确率、拒答判定）；
commit 229eb4dc。指标均为 mini 确定性版本：答案 CJK 二元组覆盖率、引用对匹配比例、
拒答标签一致比例；浮点统一 round 4。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import citation_accuracy, faithfulness, refusal_accuracy


def demo_faithfulness() -> None:
    print(S.section("26.1 忠实度 faithfulness：答案陈述是否落在检索上下文内"))
    contexts = ["线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%。"]
    cases = [
        ("高忠实度（表述来自上下文）", "线束单价随铜价上涨，低压线束单价大约上涨 4% 到 6%。"),
        ("低忠实度（引入上下文外结论）", "动力电池包季度成本预测下调 8%，碳酸锂价格回落。"),
    ]
    for label, answer in cases:
        print(S.kv("case", {
            "label": label,
            "answer": answer,
            "score": faithfulness(answer, contexts),
        }))


def demo_citation() -> None:
    print(S.section("26.2 引用准确率 citation_accuracy：引用与黄金 (chunk_id, page_num) 对匹配"))
    cases = [
        {
            "label": "全部命中",
            "citations": [
                {"chunk_id": "chunk-0001", "page_num": 1},
                {"chunk_id": "chunk-0002", "page_num": 2},
            ],
            "gold": [("chunk-0001", 1), ("chunk-0002", 2)],
        },
        {
            "label": "部分错位（1 对匹配，1 对引到错误块）",
            "citations": [
                {"chunk_id": "chunk-0001", "page_num": 1},
                {"chunk_id": "chunk-0002", "page_num": 2},
            ],
            "gold": [("chunk-0001", 1), ("chunk-0009", 3)],
        },
    ]
    for case in cases:
        print(S.kv("case", {
        "label": case["label"],
        "citations": case["citations"],
        "gold_pairs": [list(pair) for pair in case["gold"]],
        "score": citation_accuracy(case["citations"], case["gold"]),
    }))


def demo_refusal() -> None:
    print(S.section("26.3 拒答准确率 refusal_accuracy：含拒答正确与误拒答"))
    labels = [True, True, False, False]
    predicted = [True, False, False, True]
    breakdown = {
        "拒答正确": sum(1 for g, p in zip(labels, predicted) if g and p),
        "漏拒答": sum(1 for g, p in zip(labels, predicted) if g and not p),
        "误拒答": sum(1 for g, p in zip(labels, predicted) if not g and p),
        "应答正确": sum(1 for g, p in zip(labels, predicted) if not g and not p),
    }
    print(S.kv("case", {
        "labels": labels,
        "predicted": predicted,
        "breakdown": breakdown,
        "score": refusal_accuracy(labels, predicted),
    }))


def main() -> None:
    demo_faithfulness()
    demo_citation()
    demo_refusal()


if __name__ == "__main__":
    main()
