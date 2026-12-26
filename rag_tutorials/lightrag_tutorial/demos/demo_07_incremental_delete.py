# -*- coding: utf-8 -*-
"""第 7 章 增量更新与删除：只抽新增、图谱合并、删除一致性清理。

演示机制
--------
1. 先插 doc-a / doc-b，再增量插 doc-c / doc-d：EXTRACT 角色调用次数只按新增 chunk
   计数；重复 ``doc_id`` 抛固定文案 ``ConflictError``；
3. 删除 doc-b 后，仅被 doc-b 引用的实体 / 关系清理，被其他文档仍引用的（冷藏车厢）
   保留；
4. 删完全部文档：四类存储全部回到 0——孤立实体按「失去全部邻居，且来源片段已删除
   或已不在 chunk KV」判定回收，跨文档共享实体在最后一个引用片段消失后也被清理。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- 增量插入主流程：``lightrag/lightrag.py`` 的 ``ainsert`` / ``insert``；
- 删除主流程：``lightrag/lightrag.py`` 的 ``adelete_by_doc_id``；
- 真实侧删除涉及多后端一致性与引用计数；mini 按来源片段归属清理，不做跨后端事务。

口径说明：mini 无跨后端事务与重算；被其他文档仍引用的实体 / 关系保留，孤立节点才
从图谱与画像 KV / 向量库同步移除。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_lightrag import ConflictError
from mini_lightrag.llm import LLMRole


def _extract_calls(engine) -> int:
    return engine.llm.routes[LLMRole.EXTRACT.value]


def main() -> None:
    engine, _ = S.build_engine(insert=False)

    print(S.section("7.1 第一批插入：doc-a / doc-b"))
    engine.insert([S.CORPUS[0], S.CORPUS[1]])
    calls_batch1 = _extract_calls(engine)
    print(S.kv("extract_calls_batch1", calls_batch1))
    print(S.kv("stats_batch1", engine.astats()))

    print(S.section("7.2 第二批增量插入：doc-c / doc-d（只对新增 chunk 调 EXTRACT）"))
    engine.insert([S.CORPUS[2], S.CORPUS[3]])
    calls_batch2 = _extract_calls(engine)
    print(S.kv("extract_calls_batch2", calls_batch2))
    print(S.kv("extract_calls_increment", calls_batch2 - calls_batch1))
    print(S.kv("stats_batch2", engine.astats()))

    print(S.section("7.3 重复 doc_id：固定冲突报错"))
    try:
        engine.insert([S.CORPUS[0]])
    except ConflictError as exc:
        print(S.kv("error_type", type(exc).__name__))
        print(S.kv("error_message", exc.message))

    print(S.section("7.4 删除 doc-b：孤立实体清理，被引用实体保留"))
    removed = engine.delete_doc("doc-b")
    print(S.kv("delete_result", removed))
    remaining = sorted(engine.graph.nodes)
    print(S.kv("remaining_entities", remaining))
    print(S.kv("华南冷链专线_retained", "华南冷链专线" in remaining))
    print(S.kv("冷藏车厢_retained", "冷藏车厢" in remaining))
    print(S.kv("运营部_retained", "运营部" in remaining))
    print(S.kv("陈思远_retained", "陈思远" in remaining))
    print(S.kv("stats_after_delete_b", engine.astats()))

    print(S.section("7.5 删完全部文档：清理口径与计数"))
    for doc in S.CORPUS:
        try:
            engine.delete_doc(doc["doc_id"])
        except Exception:  # noqa: BLE001 - 已被前面步骤删掉的文档跳过
            pass
    final = engine.astats()
    residual = sorted(engine.graph.nodes)
    print(S.kv("final_stats", final))
    print(S.kv("isolated_remaining_entities", residual))
    print(S.kv("residual_note", "mini 孤立节点判定：失去全部邻居且来源片段已删除或不在 chunk KV → 同步清理画像 KV 与向量；真实侧按引用计数与多后端一致性处理"))
    print(S.kv("zero_checks", {
        "documents": final["documents"] == 0,
        "chunks": final["chunks"] == 0,
        "entities": final["entities"] == 0,
        "relations": final["relations"] == 0,
        "entity_kv": final["entity_kv"] == 0,
        "relation_kv": final["relation_kv"] == 0,
        "vectors": final["vectors"] == 0,
    }))


if __name__ == "__main__":
    main()
