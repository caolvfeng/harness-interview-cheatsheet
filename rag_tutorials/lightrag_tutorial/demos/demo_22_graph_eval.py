# -*- coding: utf-8 -*-
"""第 22 章 图构建评测 —— 抽取准确率 / 召回 / 覆盖 / 重复率（mini 教学评测）。

演示机制
--------
用固定语料的金标准实体 / 关系与一个“删 2 实体 + 增 1 错实体 + 1 条重复关系”的
预测结果，跑 ``eval.extraction_report``，打印实体 / 关系的 precision、recall、F1、
coverage 与 duplicate_rate；并以 gold-vs-gold 作为全 1.0 对照。

诚实口径（必须先读）
--------------------
**真实 LightRAG 仓库没有内置这些图构建指标**：``lightrag/evaluation/`` 只有
``eval_rag_quality.py``（RAGAS 答案质量）、``offline_retrieval_check.py``（离线 oracle
召回）、``compare_eval_runs.py``（配对 run 对比）三类脚本；precision/recall/重复率是
mini_lightrag 为教学自造的确定性集合指标，不得反写为真实仓库能力。

对应真实源码机制（HKUDS/LightRAG v1.5.9，commit df498b73）
-------------------------------------------------------
- RAGAS 指标名：``lightrag/evaluation/eval_rag_quality.py`` L162-165
  （faithfulness / answer_relevance / context_recall / context_precision，由外部 RAGAS 打分）；
- 离线召回：``lightrag/evaluation/offline_retrieval_check.py`` L170-183（oracle 加载与审计）；
- 配对对比：``lightrag/evaluation/compare_eval_runs.py`` L143-164（两份导出 run 比对）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import EXTRACT_BY_DOC, section, kv  # noqa: E402
from mini_lightrag import extraction_report, precision_recall, entity_names, relation_keys  # noqa: E402


def _gold() -> dict:
    entities, relations = [], []
    for body in EXTRACT_BY_DOC.values():
        import json
        data = json.loads(body)
        entities.extend(data["entities"])
        relations.extend(data["relations"])
    return {"entities": entities, "relations": relations}


def main() -> None:
    print(section("22.1 诚实口径声明"))
    print(kv("note", "真实 LightRAG 仓库无图构建抽取 precision/recall/重复率指标；本案例指标来自 mini_lightrag 教学评测"))

    gold = _gold()
    print(kv("gold_counts", {"entities": len(gold["entities"]), "relations": len(gold["relations"])}))

    print(section("22.2 gold-vs-gold 对照（全 1.0）"))
    baseline = extraction_report(gold, gold)
    print(kv("baseline_report", baseline))

    print(section("22.3 预测结果：删 2 实体 + 增 1 错实体 + 实体重复 1 次 + 关系重复 1 条"))
    kept = [e for e in gold["entities"] if e["name"] not in ("陈思远", "信息部")]
    pred_entities = list(kept)
    pred_entities.append({"name": "虚构零部件", "type": "product", "description": "预测中多出来的错误实体"})
    pred_entities.append(kept[0])  # 重复第一条实体名
    pred_relations = list(gold["relations"])
    pred_relations.append(gold["relations"][0])  # 重复第一条关系
    pred = {"entities": pred_entities, "relations": pred_relations}
    print(kv("pred_counts", {"entities": len(pred["entities"]), "relations": len(pred["relations"])}))

    report = extraction_report(gold, pred)
    print(kv("pred_report", report))

    gold_ent = entity_names(gold["entities"])
    pred_ent = entity_names(pred["entities"])
    gold_rel = relation_keys(gold["relations"])
    pred_rel = relation_keys(pred["relations"])
    ent_p, ent_r = precision_recall(gold_ent, pred_ent)
    rel_p, rel_r = precision_recall(gold_rel, pred_rel)
    print(kv("entity_pr_direct", {"precision": round(ent_p, 6), "recall": round(ent_r, 6)}))
    print(kv("relation_pr_direct", {"precision": round(rel_p, 6), "recall": round(rel_r, 6)}))
    print(kv("entity_missed", sorted(gold_ent - pred_ent)))
    print(kv("entity_extra", sorted(pred_ent - gold_ent)))
    print(kv("gold_entity_names", sorted(gold_ent)))

    print(section("22.4 指标口径与真实侧对照"))
    print(kv("entity_recall_lt_one", report["entity_recall"] < 1.0))
    print(kv("entity_missed", ["陈思远", "信息部"]))
    print(kv("relation_recall", report["relation_recall"]))
    print(kv("duplicate_rate", report["duplicate_rate"]))
    print(kv("duplicate_note", "duplicate_rate 按实体名重复次数统计；关系重复在集合口径下不计入重复率"))
    print(kv("real_eval_scripts", ["eval_rag_quality.py", "offline_retrieval_check.py", "compare_eval_runs.py"]))
    print(kv("ragas_metrics", ["faithfulness", "answer_relevance", "context_recall", "context_precision"]))
    print(kv("ragas_note", "RAGAS 指标由外部 RAGAS 库计算，仓库内无自研忠实度判定函数"))


if __name__ == "__main__":
    main()
