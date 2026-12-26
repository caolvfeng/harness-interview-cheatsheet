"""双级关键词抽取（high-level / low-level）。

真实源码锚点
------------
- 真实 LightRAG 在 ``lightrag/operate.py`` 查询前调用 KEYWORDS 角色 LLM 抽取
  high-level（主题概念）与 low-level（具体实体 / 限定词）两级关键词，分别用于
  global 关系检索与 local 实体检索；解析失败有规则兜底。

mini 简化点
-----------
- LLM 响应按 ``high-level:`` / ``low-level:`` 前缀解析；脚本缺失或解析为空时
  退回确定性规则分词，保证查询链路可复现。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .llm import LLMRole, RoleLLM

#: high-level 关键词标签（对应真实侧关键词 prompt 输出前缀）。
HL_KEYWORDS = "high-level"
#: low-level 关键词标签。
LL_KEYWORDS = "low-level"

_WORD = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]+")


@dataclass
class KeywordResult:
    """双级关键词结果。

    Attributes:
        high_level: 主题 / 概念级关键词。
        low_level: 实体 / 限定词级关键词。
        source: 取值来源（``llm`` 或 ``fallback``），教学断言用。
    """

    high_level: List[str] = field(default_factory=list)
    low_level: List[str] = field(default_factory=list)
    source: str = "fallback"


def fallback_keywords(query: str) -> KeywordResult:
    """规则兜底分词：英文实词 / 中文单字与词，确定性排序。

    对应真实侧关键词解析失败时的退化路径；mini 不做词性标注，按长度粗分两级。
    """
    words = [w for w in _WORD.findall(query.lower()) if w.strip()]
    high = sorted({w for w in words if len(w) >= 3 or re.match(r"[\u4e00-\u9fff]{2,}", w)})
    low = sorted(set(words))
    return KeywordResult(high_level=high, low_level=low, source="fallback")


def _parse_lines(response: str) -> Dict[str, List[str]]:
    """解析 ``high-level: a, b`` / ``low-level: c`` 两类行。

    分隔符兼容逗号与空白；中文连续字 / 英文数字词各自成词项，确定性排序。
    """
    parsed: Dict[str, List[str]] = {HL_KEYWORDS: [], LL_KEYWORDS: []}
    for raw_line in response.splitlines():
        line = raw_line.strip().lower()
        for label in (HL_KEYWORDS, LL_KEYWORDS):
            if line.startswith(label + ":"):
                body = line.split(":", 1)[1]
                tokens = [
                    token
                    for token in re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", body)
                    if token.strip()
                ]
                parsed[label] = sorted(set(tokens))
    return parsed


def extract_keywords(query: str, llm: Optional[RoleLLM] = None) -> KeywordResult:
    """抽取双级关键词；LLM 为空 / 响应为空时走规则兜底。

    对应真实侧 ``operate`` 中的关键词抽取步骤：high-level 供 global 检索，
    low-level 供 local 实体检索。
    """
    if not query.strip():
        return KeywordResult(source="fallback")

    parsed: Dict[str, List[str]]
    if llm is None:
        parsed = _parse_lines("")
        source = "fallback"
    else:
        response = llm.complete(LLMRole.KEYWORDS, f"抽取两级关键词：{query}")
        parsed = _parse_lines(response)
        source = "llm" if parsed[HL_KEYWORDS] or parsed[LL_KEYWORDS] else "fallback"

    if source == "fallback":
        fallback = fallback_keywords(query)
        return fallback

    return KeywordResult(
        high_level=parsed[HL_KEYWORDS],
        low_level=parsed[LL_KEYWORDS],
        source=source,
    )
