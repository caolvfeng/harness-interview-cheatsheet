"""组成 9 · 提示词模板（PromptTemplate 与默认模板常量）。

对应真实源码：``llama-index-core/llama_index/core/prompts/base.py``
（``PromptTemplate``）、``llama-index-core/llama_index/core/prompts/default_prompts.py``
（默认模板）。

mini 版说明：
- 真实 ``PromptTemplate`` 继承 pydantic，附带 ``template_vars`` / ``prompt_type`` /
  ``metadata`` 等字段；本模块只保留「模板串 + 占位符替换」的最小闭环。
- ``format`` 遇到缺失占位符时保留原样（``{name}``），不抛 ``KeyError``，
  与真实 ``format_string`` 的容错口径一致。
"""
from __future__ import annotations

import re

_PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _substitute(template: str, kwargs: dict, *, retain_missing: bool) -> str:
    """把模板里的 ``{name}`` 替换为 kwargs 中的值；缺失占位符按参数决定保留原样。"""

    def repl(match: re.Match) -> str:
        name = match.group(1)
        if name in kwargs:
            return str(kwargs[name])
        if retain_missing:
            return match.group(0)
        raise KeyError(name)

    return _PLACEHOLDER.sub(repl, template)


class PromptTemplate:
    """带命名占位符的提示词模板（真实：``prompts/base.py`` 同名类）。"""

    def __init__(self, template: str) -> None:
        self._template = template

    @property
    def template(self) -> str:
        return self._template

    def partial_format(self, **kwargs) -> "PromptTemplate":
        """部分填充：已提供的占位符被替换，未提供的占位符原样保留。

        返回一个新的 ``PromptTemplate``，不修改原模板（真实：同名方法）。
        """
        return PromptTemplate(_substitute(self._template, kwargs, retain_missing=True))

    def format(self, **kwargs) -> str:
        """填充模板；缺失占位符保留为 ``{name}``，不抛 ``KeyError``。"""
        return _substitute(self._template, kwargs, retain_missing=True)


# ───────────────────────────── 默认模板常量（真实：default_prompts.py） ─────────────────────────────

DEFAULT_TEXT_QA_TEMPLATE = (
    "Context information is below.\n"
    "---------------------\n"
    "{context_str}\n"
    "---------------------\n"
    "Given the context information and not prior knowledge, answer the query.\n"
    "Query: {query_str}\n"
    "Answer: "
)

DEFAULT_REFINE_TEMPLATE = (
    "The original query is as follows: {query_str}\n"
    "We have provided an existing answer: {existing_answer}\n"
    "We have the opportunity to refine the existing answer "
    "(only if needed) with some more context below.\n"
    "------------\n"
    "{context_msg}\n"
    "------------\n"
    "Given the new context, refine the original answer to better answer the query. "
    "If the context isn't useful, return the original answer.\n"
    "Refined Answer: "
)

DEFAULT_SUMMARY_TEMPLATE = (
    "Write a concise summary of the following context:\n"
    "{context_str}\n"
    "Summary: "
)

CHAT_SUMMARY_TEMPLATE = (
    "Summarize the following conversation into a short summary (<= 40 characters):\n"
    "{chat_history}\n"
    "Summary: "
)

HYDE_TEMPLATE = (
    "Write a short passage (<= 60 words) that would answer the question:\n"
    "{query_str}\n"
    "Passage: "
)

CONDENSE_QUESTION_TEMPLATE = (
    "Given the conversation and a follow-up question, rewrite it as a standalone question.\n"
    "Chat history:\n"
    "{chat_history}\n"
    "Follow-up: {question}\n"
    "Standalone question: "
)

DEFAULT_LLM_RERANK_TEMPLATE = (
    "A list of documents is shown below...\n"
    "Query: {query_str}\n"
    "{context_str}\n"
    "Output the chosen document indices separated by commas:"
)

# ReAct 系统提示词（真实：agent/react/templates/system_header_template.md）。
# {tool_desc} 为工具描述清单，{tool_names} 为可用工具名列表。
REACT_SYSTEM_TEMPLATE = (
    "Answer the following questions as best you can. You have access to the following tools:\n"
    "{tool_desc}\n"
    "Use the following format:\n"
    "Thought: you should always think about what to do\n"
    "Action: the action to take, should be one of [{tool_names}]\n"
    "Action Input: the input to the action\n"
    "Observation: the result of the action\n"
    "... (this Thought/Action/Action Input/Observation cycle can repeat multiple times)\n"
    "Thought: I now know the final answer\n"
    "Answer: the final answer to the original input question\n"
)
