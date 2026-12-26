"""确定性重排（词覆盖度打分）。

真实源码锚点
------------
- 真实 LightRAG 的重排在 ``lightrag/rerank.py``：可配置 cross-encoder / LLM
  重排器，对检索结果二次打分；未配置时保持检索原序。

mini 简化点
-----------
- 重打分用查询词与文本的词覆盖计数（确定性、不联网）；打分异常时降级为原序，
  对应真实侧重排器不可用时的兜底路径。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

_WORD = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]")


def score_overlap(query: str, text: str) -> int:
    """查询词在文本中的覆盖计数（去重后统计命中词项数）。"""
    q_words = set(_WORD.findall(query.lower()))
    t_words = set(_WORD.findall(text.lower()))
    return len(q_words & t_words)


def rerank(query: str, hits: List[Dict[str, Any]], top_k: Optional[int] = None) -> List[Dict[str, Any]]:
    """对检索结果按词覆盖度重排；同分按 id 升序；失败降级原序。

    Args:
        query: 查询文本。
        hits: ``{id, text, score?}`` 列表。
        top_k: 返回上限；缺省返回全部。
    """
    if not hits:
        return []
    try:
        scored: List[tuple[int, str, Dict[str, Any]]] = []
        for hit in hits:
            overlap = score_overlap(query, str(hit.get("text", "")))
            scored.append((overlap, str(hit.get("id", "")), hit))
        scored.sort(key=lambda item: (-item[0], item[1]))
        result = [hit for _, _, hit in scored]
    except Exception:
        result = list(hits)
    if top_k is not None and top_k >= 0:
        result = result[:top_k]
    return result
