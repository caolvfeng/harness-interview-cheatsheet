# -*- coding: utf-8 -*-
"""第 26 章 失败复盘 —— 抽取错漏、归并过度、删除残留、token 爆炸 四类故障。

每类故障一个可复现小实验，按「现象 → 根因 → 修法」输出：

1. 抽取错漏：脚本少抽 2 个实体，eval 报告 entity recall < 1；
2. 归并过度：大小写 / 全角空格差异被 ``normalize_name`` 归一，同名实体被合并；
3. 删除残留：删 doc-b 后「冷藏车厢」因 doc-d 仍引用而保留（degree>0）；四篇删完按来源片段存活判定回 0；
4. token 爆炸：mix 原始候选 23 条，预算 1200 vs 100000 下保留条数与 token 对比。

对应真实源码机制（HKUDS/LightRAG v1.5.9，commit df498b73）
-------------------------------------------------------
- 抽取容错：``lightrag/operate.py`` L6002-6060（json_repair 本地修复，不可恢复告警空结果）；
- 名称归一：``lightrag/operate.py`` 归并阶段（别名 / 描述对齐，mini 仅 NFKC + 全角 + 空白）；
- 删除一致性：``lightrag/lightrag.py`` L8948-8950（adelete_by_doc_id，被引用实体保留）；
- 预算裁剪：``lightrag/operate.py``（max_total_tokens 子预算与 chunk 可用额推导）。

口径边界：故障现象与计数均来自 mini_lightrag 离线可复现实验；不编造真实仓库运行结果。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import EXTRACT_BY_DOC, build_engine, section, kv  # noqa: E402
from mini_lightrag import (  # noqa: E402
    QueryParam,
    assemble_context,
    extraction_report,
    extract_keywords,
    merge_entities,
    normalize_name,
)
from mini_lightrag.query import build_mix_context  # noqa: E402

QUESTION = "星舟物流的冷链专线与客户配送合同是怎样的？"


def _gold() -> dict:
    import json
    entities, relations = [], []
    for body in EXTRACT_BY_DOC.values():
        data = json.loads(body)
        entities.extend(data["entities"])
        relations.extend(data["relations"])
    return {"entities": entities, "relations": relations}


def main() -> None:
    print(section("26.1 故障一：抽取错漏（recall < 1）"))
    gold = _gold()
    pred_entities = [e for e in gold["entities"] if e["name"] not in ("陈思远", "信息部")]
    pred = {"entities": pred_entities, "relations": gold["relations"]}
    report = extraction_report(gold, pred)
    print(kv("phenomenon", {"entity_recall": report["entity_recall"], "entity_precision": report["entity_precision"]}))
    print(kv("root_cause", "抽取脚本 / 模型漏掉 2 个实体，召回缺口直接体现在 entity recall"))
    print(kv("fix", "补 gleaning 二轮补抽 / 校验实体类型覆盖；评测侧按实体名集合统计 recall"))

    print(section("26.2 故障二：归并过度（同名被归一）"))
    raw_records = [
        {"name": "星舟物流", "type": "organization", "description": "记录 A"},
        {"name": "星舟物流", "type": "organization", "description": "记录 B"},
        {"name": "星舟物流　", "type": "organization", "description": "全角空格记录 C"},
    ]
    raw_names = [r["name"] for r in raw_records]
    merged = merge_entities(raw_records)
    print(kv("raw_names", raw_names))
    print(kv("normalized_sample", [normalize_name(n) for n in raw_names]))
    print(kv("phenomenon", {"raw_records": len(raw_records), "merged_entities": len(merged)}))
    print(kv("root_cause", "normalize_name 做 NFKC / 全角转半角 / 空白折叠 / 小写，同名即合并，无别名表"))
    print(kv("fix", "跨文档实体消歧需别名映射与描述对齐；mini 不做同义词聚类，同名即视为同一实体"))

    print(section("26.3 故障三：删除残留（被引用实体保留，全删回 0）"))
    engine, _ = build_engine()
    engine.delete_doc("doc-b")
    node = engine.graph.get_node("冷藏车厢")
    astats_after_b = engine.astats()
    print(kv("after_delete_doc_b", {
        "entities": astats_after_b["entities"],
        "relations": astats_after_b["relations"],
        "entity_kv": astats_after_b["entity_kv"],
        "relation_kv": astats_after_b["relation_kv"],
        "vectors": astats_after_b["vectors"],
    }))
    print(kv("refrigerator_car_kept", node is not None))
    print(kv("refrigerator_car_source", None if node is None else node.source_id))
    print(kv("refrigerator_car_degree", None if node is None else node.degree))
    print(kv("root_cause", "冷藏车厢仍被 doc-d 的调度系统关系引用（degree>0），删除时按邻居存在性保留；其来源片段 chk-0002 已随 doc-b 移除"))

    for doc_id in ("doc-a", "doc-c", "doc-d"):
        engine.delete_doc(doc_id)
    astats_all = engine.astats()
    print(kv("after_delete_all", {
        "documents": astats_all["documents"],
        "chunks": astats_all["chunks"],
        "entities": astats_all["entities"],
        "relations": astats_all["relations"],
        "entity_kv": astats_all["entity_kv"],
        "relation_kv": astats_all["relation_kv"],
        "vectors": astats_all["vectors"],
    }))
    print(kv("fix", "修复口径：孤立判定按来源片段是否存活（无邻居 且 source_id 所属 chunk 已不在 chunk_kv）；被其他文档引用的实体 / 关系保留，四篇删完计数回基线零点"))
    print(kv("old_rule_note", "旧口径只按本次被删 chunk 的 source_id 判定孤立，会留下后来失去引用的孤儿节点；该口径已判为错误实现"))

    print(section("26.4 故障四：token 爆炸（预算裁剪对比）"))
    # 重新建一个含语料的引擎取 mix 原始候选。
    fresh, _ = build_engine()
    kws = extract_keywords(QUESTION, fresh.llm)
    raw = build_mix_context(fresh, QUESTION, kws, QueryParam(mode="mix", top_k=10))
    print(kv("raw_candidates", len(raw)))
    for budget in (200, 1200, 100000):
        ctx = assemble_context(raw, budget, top_k=None)
        print(kv(f"budget_{budget}", {
            "kept": len(ctx.contexts),
            "token_estimate": ctx.token_estimate,
            "dropped": ctx.dropped,
        }))
    print(kv("root_cause", "上下文预算有限时超预算证据被裁剪；预算过大则上下文膨胀、prompt token 与成本上升"))
    print(kv("fix", "按 entity/relation/chunk 子预算分配；超预算条目计入 dropped，评测侧同时记录召回与裁剪条数"))


if __name__ == "__main__":
    main()
