"""抽取产物归并：名称规范化、描述合并、去重。

真实源码锚点
------------
- 真实 LightRAG 在 ``lightrag/operate.py`` 归并阶段做实体名称规范化（去大小写 /
  空白 / 全角差异）、描述拼接与去重，关系按端点归并；度数在 KG 层累计。

mini 简化点
-----------
- 不做别名表 / 同义词聚类：同名（规范化后）即合并；描述按句子去重后截断；
- 全部确定性：归并结果按名称排序输出，不依赖集合遍历顺序。
"""

from __future__ import annotations

import re
import unicodedata
from typing import Dict, List, Tuple

from .types import EntityNode, Relation

#: 描述合并最大字符长度（对应真实侧描述截断配置）。
MAX_DESCRIPTION_LEN: int = 512

#: 重复关系权重口径：True 取最大值，False 累加（对应真实侧权重合并策略）。
DUPLICATE_KEEP_MAX: bool = True


def normalize_name(name: str) -> str:
    """规范化实体 / 关系名：NFKC、全角转半角、去首尾与冗余空白、统一小写。

    对应真实侧名称归一化；mini 不保留大小写差异，便于确定性哈希与键查找。
    """
    if name is None:
        return ""
    text = unicodedata.normalize("NFKC", str(name))
    text = text.translate(_FULLWIDTH_MAP)
    text = re.sub(r"\s+", " ", text).strip()
    return text.lower()


def _fullwidth_translation() -> Dict[int, str]:
    table: Dict[int, str] = {}
    for code in range(0xFF01, 0xFF5E):
        table[code] = chr(code - 0xFEE0)
    table[0x3000] = " "
    return table


_FULLWIDTH_MAP: Dict[int, str] = _fullwidth_translation()


def _split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[。！？!?；;.])", text)
    return [p.strip() for p in parts if p and p.strip()]


def merge_description(old: str, new: str, max_len: int = MAX_DESCRIPTION_LEN) -> str:
    """合并两段描述：句子级去重，超长按长度截断。

    对应真实侧实体 / 关系描述拼接去重；mini 句子边界按中英文句读近似。
    """
    sentences: List[str] = []
    seen: set[str] = set()
    for source in (old or "", new or ""):
        for sent in _split_sentences(source):
            if sent not in seen:
                seen.add(sent)
                sentences.append(sent)
    merged = " ".join(sentences)
    if len(merged) > max_len:
        merged = merged[: max_len - 1].rstrip() + "…"
    return merged


def normalize_relation_key(src: str, tgt: str) -> str:
    """生成关系键：规范化端点后的 ``src->tgt``（有向，确定性排序无关于端点顺序）。"""
    return f"{normalize_name(src)}->{normalize_name(tgt)}"


def merge_entities(entities: List[Dict[str, object]]) -> Dict[str, EntityNode]:
    """归并实体列表为 ``{规范化名称: EntityNode}``。

    同名实体合并描述、保留首次出现的类型与片段编号；空名称丢弃。
    """
    merged: Dict[str, EntityNode] = {}
    for record in entities:
        name = normalize_name(str(record.get("name", "")))
        if not name:
            continue
        description = str(record.get("description", ""))
        entity_type = str(record.get("type", "UNKNOWN"))
        source_id = str(record.get("source_id", ""))
        if name in merged:
            node = merged[name]
            node.description = merge_description(node.description, description)
        else:
            merged[name] = EntityNode(
                name=name,
                type=entity_type,
                description=description,
                source_id=source_id,
                degree=0,
                community="",
            )
    return dict(sorted(merged.items()))


def merge_relations(relations: List[Dict[str, object]]) -> Dict[str, Relation]:
    """归并关系列表为 ``{关系键: Relation}``。

    同键关系合并描述与关键词；权重按 ``DUPLICATE_KEEP_MAX`` 取最大或累加封顶。
    """
    merged: Dict[str, Relation] = {}
    for record in relations:
        src = normalize_name(str(record.get("src", "")))
        tgt = normalize_name(str(record.get("tgt", "")))
        if not src or not tgt:
            continue
        key = normalize_relation_key(src, tgt)
        keywords = record.get("keywords", [])
        if isinstance(keywords, str):
            keywords = [k.strip() for k in keywords.split(",") if k.strip()]
        keywords = [str(k) for k in keywords]
        description = str(record.get("description", ""))
        weight = float(record.get("weight", 1.0))
        source_id = str(record.get("source_id", ""))

        if key in merged:
            rel = merged[key]
            rel.description = merge_description(rel.description, description)
            kw_seen = set(rel.keywords)
            for kw in keywords:
                if kw not in kw_seen:
                    rel.keywords.append(kw)
                    kw_seen.add(kw)
            rel.keywords.sort()
            rel.weight = max(rel.weight, weight) if DUPLICATE_KEEP_MAX else min(rel.weight + weight, 10.0)
        else:
            merged[key] = Relation(
                src=src,
                tgt=tgt,
                description=description,
                keywords=sorted(keywords),
                weight=weight,
                source_id=source_id,
            )
    return dict(sorted(merged.items()))
