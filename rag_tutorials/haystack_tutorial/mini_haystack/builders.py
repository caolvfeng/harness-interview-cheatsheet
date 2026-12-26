"""mini_haystack/builders.py —— PromptBuilder / ChatPromptBuilder / AnswerBuilder。

对齐真实 haystack 3.6.0：
- ``PromptBuilder(template, required_variables="*", variables=None)``：用 Jinja2 渲染模板；模板里出现的变量
  自动变成组件的输入端口（必填 → 无默认值；可选 → 默认 ""）；缺必填变量抛 ``ValueError``；
  ``run(template=None, template_variables=None, **kwargs)`` → ``{"prompt": str}``；
- ``ChatPromptBuilder(template: list[ChatMessage], required_variables="*", variables=None)``：
  每条消息的文本按 Jinja2 渲染，角色/meta/名称保留 → ``{"prompt": list[ChatMessage]}``；
- ``AnswerBuilder(pattern=None, reference_pattern=None, last_message_only=False,
  return_only_referenced_documents=True, expand_reference_ranges=False)``：
  从回复里用正则抽取答案与引用编号（1-based，支持 ``[1-3,5]`` 展开），为被引文档副本写
  ``meta["source_index"]`` 与 ``meta["referenced"]``，默认只返回被引用文档 → ``{"answers": [GeneratedAnswer]}``。

mini 的简化：PromptBuilder 用 ``jinja2``（已随 haystack 安装）；不支持 ``unsafe``/``custom_filters`` 之外的
复杂选项（ChatPromptBuilder 的逐段 content 渲染简化为按消息 text 渲染）。
"""
from __future__ import annotations

import re
from copy import deepcopy
from typing import Any

import jinja2
from jinja2 import meta

from .component import EMPTY, InputSocket, OutputSocket, Sockets, component
from .datatypes import ChatMessage, Document, GeneratedAnswer, TextContent, replace_document

DEFAULT_REFERENCE_PATTERN = r"\[(\d+)\]"
EXPANDED_REFERENCE_PATTERN = r"\[(\d+(?:[,-]\d+)*)\]"


def _normalize_required(required_variables: str | list[str] | None, all_vars: set[str]) -> set[str]:
    if required_variables == "*":
        return set(all_vars)
    if required_variables is None:
        return set()
    if isinstance(required_variables, str):
        return {required_variables}
    return set(required_variables)


def _render(template: str, variables: dict[str, Any]) -> str:
    env = jinja2.Environment()
    return env.from_string(template).render(**variables)


@component
class PromptBuilder:
    def __init__(
        self,
        template: str,
        required_variables: str | list[str] | None = "*",
        variables: list[str] | None = None,
    ) -> None:
        """``variables`` 与真实 3.6.0 一致：是「输入变量名单」（list[str]），不是默认值字典。
        为 None 时从模板里推断；模板外的变量想在管线里显式声明端口时才传它。
        """
        self._template_string = template
        self._variables = variables
        self._required_variables = required_variables
        self.required_variables = required_variables or []
        env = jinja2.Environment()
        self._env = env
        all_vars = meta.find_undeclared_variables(env.parse(template))
        self.variables = list(variables) if variables else sorted(all_vars)
        parsed_input: Sockets = Sockets(self, {}, InputSocket)
        for var in self.variables:
            if self.required_variables == "*" or var in self.required_variables:
                parsed_input[var] = InputSocket(name=var, type=Any, default_value=EMPTY)
            else:
                parsed_input[var] = InputSocket(name=var, type=Any, default_value="")
        self.__haystack_input__ = parsed_input
        self.__haystack_output__ = Sockets(self, {"prompt": OutputSocket(name="prompt", type=str)}, OutputSocket)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.builders.PromptBuilder",
            "init_parameters": {
                "template": self._template_string,
                "variables": self._variables,
                "required_variables": self._required_variables,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PromptBuilder":
        return cls(**data.get("init_parameters", {}))

    def _validate(self, provided: set[str]) -> None:
        required = sorted(self.variables) if self.required_variables == "*" else list(self.required_variables)
        missing = [v for v in required if v not in provided]
        if missing:
            raise ValueError(
                f"Missing required input variables in PromptBuilder: {', '.join(missing)}. "
                f"Required variables: {required}. Provided variables: {provided}."
            )

    def run(self, template: str | None = None, template_variables: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
        combined = {**(kwargs or {}), **(template_variables or {})}
        self._validate(set(combined.keys()))
        tpl = self._template_string if template is None else template
        return {"prompt": self._env.from_string(tpl).render(combined)}


@component
class ChatPromptBuilder:
    def __init__(
        self,
        template: list[ChatMessage],
        required_variables: str | list[str] | None = "*",
        variables: list[str] | None = None,
    ) -> None:
        if not isinstance(template, list) or not all(isinstance(m, ChatMessage) for m in template):
            raise ValueError("template must be a list of ChatMessage objects.")
        self._template = template
        self._variables = variables
        self._required_variables = required_variables
        self.required_variables = required_variables or []
        env = jinja2.Environment()
        self._env = env
        all_vars: set[str] = set()
        for msg in template:
            all_vars |= meta.find_undeclared_variables(env.parse(msg.text or ""))
        self.variables = list(variables) if variables else sorted(all_vars)
        parsed_input: Sockets = Sockets(self, {}, InputSocket)
        for var in self.variables:
            if self.required_variables == "*" or var in self.required_variables:
                parsed_input[var] = InputSocket(name=var, type=Any, default_value=EMPTY)
            else:
                parsed_input[var] = InputSocket(name=var, type=Any, default_value="")
        self.__haystack_input__ = parsed_input
        self.__haystack_output__ = Sockets(self, {"prompt": OutputSocket(name="prompt", type=list[ChatMessage])}, OutputSocket)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.builders.ChatPromptBuilder",
            "init_parameters": {
                "template": [m.to_dict() for m in self._template],
                "required_variables": self._required_variables,
                "variables": self._variables,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ChatPromptBuilder":
        p = data.get("init_parameters", {})
        return cls(
            template=[ChatMessage.from_dict(m) for m in p.get("template", [])],
            required_variables=p.get("required_variables", "*"),
            variables=p.get("variables"),
        )

    def _validate(self, provided: set[str]) -> None:
        required = sorted(self.variables) if self.required_variables == "*" else list(self.required_variables)
        missing = [v for v in required if v not in provided]
        if missing:
            raise ValueError(
                f"Missing required input variables in ChatPromptBuilder: {', '.join(missing)}. "
                f"Required variables: {required}. Provided variables: {provided}."
            )

    def run(self, template: list[ChatMessage] | None = None, template_variables: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
        messages = self._template if template is None else template
        combined = {**(kwargs or {}), **(template_variables or {})}
        self._validate(set(combined.keys()))
        rendered: list[ChatMessage] = []
        for msg in messages:
            text = self._env.from_string(msg.text or "").render(combined)
            new_content = [
                TextContent(text=text) if isinstance(block, TextContent) else block for block in msg._content
            ]
            rendered.append(ChatMessage(msg._role, new_content, deepcopy(msg._meta), msg._name))
        return {"prompt": rendered}


@component
class AnswerBuilder:
    def __init__(
        self,
        pattern: str | None = None,
        reference_pattern: str | None = None,
        last_message_only: bool = False,
        return_only_referenced_documents: bool = True,
        expand_reference_ranges: bool = False,
    ) -> None:
        if pattern:
            self._check_num_groups_in_regex(pattern)
        if reference_pattern:
            self._check_num_groups_in_regex(reference_pattern)
        self.pattern = pattern
        self.reference_pattern = reference_pattern
        self.last_message_only = last_message_only
        self.return_only_referenced_documents = return_only_referenced_documents
        self.expand_reference_ranges = expand_reference_ranges

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.builders.AnswerBuilder",
            "init_parameters": {
                "pattern": self.pattern,
                "reference_pattern": self.reference_pattern,
                "last_message_only": self.last_message_only,
                "return_only_referenced_documents": self.return_only_referenced_documents,
                "expand_reference_ranges": self.expand_reference_ranges,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AnswerBuilder":
        return cls(**data.get("init_parameters", {}))

    @component.output_types(answers=list[GeneratedAnswer])
    def run(
        self,
        query: str,
        replies: list[str] | list[ChatMessage],
        meta: list[dict[str, Any]] | None = None,
        documents: list[Document] | None = None,
        pattern: str | None = None,
        reference_pattern: str | None = None,
        expand_reference_ranges: bool | None = None,
    ) -> dict[str, Any]:
        if not meta:
            meta = [{}] * len(replies)
        elif len(replies) != len(meta):
            raise ValueError(f"Number of replies ({len(replies)}), and metadata ({len(meta)}) must match.")
        if pattern:
            self._check_num_groups_in_regex(pattern)
        if reference_pattern:
            self._check_num_groups_in_regex(reference_pattern)
        pattern = pattern or self.pattern
        reference_pattern = reference_pattern or self.reference_pattern
        expand_reference_ranges = self.expand_reference_ranges if expand_reference_ranges is None else expand_reference_ranges
        reference_pattern = self._resolve_reference_pattern(reference_pattern, expand_reference_ranges)
        replies_to_iterate = replies[-1:] if self.last_message_only and replies else replies
        meta_to_iterate = meta[-1:] if self.last_message_only and meta else meta
        all_answers: list[GeneratedAnswer] = []
        for reply, given_metadata in zip(replies_to_iterate, meta_to_iterate):
            extracted_reply = (reply.text or "") if isinstance(reply, ChatMessage) else str(reply)
            extracted_metadata = dict(reply.meta) if isinstance(reply, ChatMessage) else {}
            extracted_metadata = {**extracted_metadata, **given_metadata}
            extracted_metadata["all_messages"] = replies
            referenced_docs: list[Document] = []
            if documents:
                referenced_idxs = (
                    self._extract_reference_idxs(
                        extracted_reply, reference_pattern, expand_ranges=expand_reference_ranges, num_documents=len(documents)
                    )
                    if reference_pattern
                    else set()
                )
                doc_idxs = (
                    referenced_idxs
                    if reference_pattern and self.return_only_referenced_documents
                    else set(range(len(documents)))
                )
                for idx in sorted(doc_idxs):
                    if not 0 <= idx < len(documents):
                        continue
                    doc = documents[idx]
                    doc_meta = dict(doc.meta or {})
                    doc_meta["source_index"] = idx + 1
                    if reference_pattern:
                        doc_meta["referenced"] = idx in referenced_idxs
                    referenced_docs.append(replace_document(doc, meta=doc_meta))
            answer_string = self._extract_answer_string(extracted_reply, pattern)
            all_answers.append(GeneratedAnswer(data=answer_string, query=query, documents=referenced_docs, meta=extracted_metadata))
        return {"answers": all_answers}

    @staticmethod
    def _extract_answer_string(reply: str, pattern: str | None = None) -> str:
        if pattern is None:
            return reply
        match = re.search(pattern, reply)
        if match:
            if not match.lastindex:
                return match.group(0)
            return match.group(1)
        return ""

    @staticmethod
    def _resolve_reference_pattern(reference_pattern: str | None, expand_reference_ranges: bool) -> str | None:
        if not reference_pattern or not expand_reference_ranges:
            return reference_pattern
        if reference_pattern == DEFAULT_REFERENCE_PATTERN:
            return EXPANDED_REFERENCE_PATTERN
        return reference_pattern

    @staticmethod
    def _extract_reference_idxs(reply: str, reference_pattern: str, expand_ranges: bool = False, num_documents: int | None = None) -> set[int]:
        matches = re.findall(reference_pattern, reply)
        idxs: set[int] = set()
        for match in matches:
            try:
                if expand_ranges:
                    for part in match.split(","):
                        part = part.strip()
                        if not part:
                            continue
                        if "-" in part:
                            start_str, end_str = part.split("-", 1)
                            start, end = int(start_str), int(end_str)
                            if start > end:
                                continue
                            if num_documents is not None:
                                end = min(end, num_documents)
                            idxs.update(range(start - 1, end))
                        else:
                            idxs.add(int(part) - 1)
                elif match:
                    idxs.add(int(match) - 1)
            except ValueError as e:
                raise ValueError(
                    f"Reference pattern '{reference_pattern}' matched '{match}', which is not a document index. "
                    "Please specify a pattern whose capture group, or whole match if it has no capture group, "
                    "is the document index."
                ) from e
        return idxs

    @staticmethod
    def _check_num_groups_in_regex(pattern: str) -> None:
        num_groups = re.compile(pattern).groups
        if num_groups > 1:
            raise ValueError("Use a pattern with at most one capture group.")