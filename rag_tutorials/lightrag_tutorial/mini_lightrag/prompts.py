"""Prompt 模板与渲染。

真实源码锚点
------------
- 真实 LightRAG 的 prompt 集中在 ``lightrag/prompt.py``（实体关系抽取、关键词、
  local / global / naive 生成等），分隔符常量在 ``lightrag/constants.py``；
  模板变量在调用前由 ``operate.py`` 填充。

mini 简化点
-----------
- 模板保留真实侧的占位符风格（``{tuple_delimiter}`` 等），但不接外部 prompt
  文件；``render`` 做严格变量校验，缺变量抛固定文案的 ``ValidationError``。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from .errors import ValidationError

#: 元组内字段分隔符（真实侧 ``TUPLE_DELIMITER``）。
TUPLE_DELIMITER = "|"
#: 记录之间分隔符（真实侧 ``RECORD_DELIMITER``）。
RECORD_DELIMITER = "##"
#: 关键词列表分隔符（真实侧关键词 prompt 中的分隔符）。
KEYWORDS_DELIMITER = ","
#: high-level / low-level 关键词在 LLM 输出中的标签前缀。
HL_KEYWORD_LABEL = "high-level"
LL_KEYWORD_LABEL = "low-level"

EXTRACTION_PROMPT = """你是知识图谱抽取助手。从下面的文本中抽取实体与关系。

实体类型候选：{entity_types}
输出格式：每条记录一行，字段用 {tuple_delimiter} 分隔，记录之间用 {record_delimiter} 分隔。
实体记录：ENTITY{tuple_delimiter}名称{tuple_delimiter}类型{tuple_delimiter}描述
关系记录：RELATION{tuple_delimiter}起点{tuple_delimiter}终点{tuple_delimiter}关键词{tuple_delimiter}描述

文本：
{input_text}
"""

KEYWORDS_PROMPT = """从查询中抽取两级关键词。
high-level：概括主题与抽象概念；low-level：具体名词、实体与限定词。
输出两行，分别以“high-level:”和“low-level:”开头，关键词用 {keywords_delimiter} 分隔。

查询：{query}
"""

NAIVE_GENERATION_PROMPT = """仅依据下面的原文片段回答问题；片段不足时明确说明证据不足。

片段：
{chunk_context}

问题：{query}
"""

LOCAL_GENERATION_PROMPT = """依据下面的局部图上下文（实体描述、关系描述与相关片段）回答问题。
每条证据带来源标签（entity / relation / chunk）。

局部图上下文：
{context_data}

问题：{query}
"""

GLOBAL_GENERATION_PROMPT = """依据下面的全局关系主题回答问题；不要引用未出现的关系。

全局关系上下文：
{relation_context}

问题：{query}
"""

HYBRID_GENERATION_PROMPT = """综合局部实体关系与全局关系主题回答问题。

局部上下文：
{local_context}

全局上下文：
{global_context}

问题：{query}
"""

MIX_GENERATION_PROMPT = """综合局部图、全局关系与原文片段回答问题；引用时标注来源。

局部上下文：
{local_context}

全局上下文：
{global_context}

片段上下文：
{chunk_context}

问题：{query}
"""

#: 模板注册表（讲义按名引用，对应真实侧 ``prompt.py`` 中的模板常量）。
PROMPT_REGISTRY: Dict[str, str] = {
    "extraction": EXTRACTION_PROMPT,
    "keywords": KEYWORDS_PROMPT,
    "naive_generation": NAIVE_GENERATION_PROMPT,
    "local_generation": LOCAL_GENERATION_PROMPT,
    "global_generation": GLOBAL_GENERATION_PROMPT,
    "hybrid_generation": HYBRID_GENERATION_PROMPT,
    "mix_generation": MIX_GENERATION_PROMPT,
}

_PLACEHOLDER = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def render(template: str, **kw: Any) -> str:
    """填充模板变量；缺变量抛 ``ValidationError("missing prompt variable: <name>")``。

    对应真实侧 prompt 渲染前的变量绑定；mini 严格校验，防止讲义示例漏填占位符。
    """
    needed = sorted(set(_PLACEHOLDER.findall(template)))
    for name in needed:
        if name not in kw:
            raise ValidationError(f"missing prompt variable: {name}")
    result = template
    for name, value in kw.items():
        result = result.replace("{" + name + "}", str(value))
    return result


def required_variables(template: str) -> List[str]:
    """返回模板所需占位符名（去重排序，教学 / 测试用）。"""
    return sorted(set(_PLACEHOLDER.findall(template)))
