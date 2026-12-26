"""synthesize.py —— RAG 组成 9（响应合成层：提示词装箱 + 五种合成模式）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/base/response/schema.py               —— Response
- llama_index/core/indices/prompt_helper.py              —— PromptHelper
- llama_index/core/response_synthesizers/base.py         —— BaseSynthesizer 契约
- llama_index/core/response_synthesizers/refine.py       —— Refine
- llama_index/core/response_synthesizers/compact_and_refine.py —— CompactAndRefine
- llama_index/core/response_synthesizers/tree_summarize.py —— TreeSummarize
- llama_index/core/response_synthesizers/simple_summarize.py —— SimpleSummarize
- llama_index/core/response_synthesizers/accumulate.py    —— Accumulate
- llama_index/core/response_synthesizers/factory.py       —— get_response_synthesizer
- llama_index/core/query_engine/retriever_query_engine.py —— RetrieverQueryEngine

mini 版简化：
- 真实合成器挂 CallbackManager / 异步流式 / 结构化输出 / 多模态，mini 版全部同步纯文本；
- PromptHelper 真实版按 tokenizer + overlap 装箱并可截断子块，mini 版按整箱 token 数装箱、不截断；
- 每种模式的 metadata 统一回写 llm_calls（CompactAndRefine 额外回写 packs）。
"""
from __future__ import annotations

import functools
from dataclasses import dataclass, field
from typing import Any, Optional

from .llms import LLM, count_tokens
from .observability import get_dispatcher
from .postprocessors import apply_postprocessors
from .prompts import (
    DEFAULT_REFINE_TEMPLATE,
    DEFAULT_SUMMARY_TEMPLATE,
    DEFAULT_TEXT_QA_TEMPLATE,
    PromptTemplate,
)
from .schema import NodeWithScore, QueryBundle
from .settings import Settings


@dataclass
class Response:
    """查询结果：答案文本 + 来源节点 + 元数据。

    对应真实：llama_index/core/response/schema.py 的 Response。
    """

    response: str
    source_nodes: list[NodeWithScore] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


class PromptHelper:
    """提示词装箱：把节点按序塞进不超过 max_input_size token 的箱子。

    对应真实：llama_index/core/indices/prompt_helper.py 的 PromptHelper。
    mini 版简化：真实版支持 overlap、子块截断、chat prompt，mini 版只做整箱装箱。
    """

    def __init__(
        self,
        context_window: int = 2048,
        num_output: int = 256,
        chunk_overlap_ratio: float = 0.1,
    ) -> None:
        self.context_window = context_window
        self.num_output = num_output
        self.chunk_overlap_ratio = chunk_overlap_ratio
        self.max_input_size = context_window - num_output

    def repack(
        self,
        nodes: list[NodeWithScore],
        prompt_template: PromptTemplate,
        query_str: str,
    ) -> list[list[NodeWithScore]]:
        boxes: list[list[NodeWithScore]] = []
        current: list[NodeWithScore] = []
        for nws in nodes:
            trial = current + [nws]
            context_str = "\n\n".join(n.node.get_content("llm") for n in trial)
            prompt = prompt_template.format(context_str=context_str, query_str=query_str)
            if count_tokens(prompt) <= self.max_input_size or not current:
                current = trial
            else:
                boxes.append(current)
                current = [nws]
        if current:
            boxes.append(current)
        return boxes


def _traced_synthesize(fn):
    """给合成器的 ``synthesize`` 套一层 ``synthesis`` span（幂等，用 ``_mini_traced`` 标记）。"""

    @functools.wraps(fn)
    def wrapper(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        with get_dispatcher().ctx(
            "synthesis", f"{type(self).__name__}.synthesize", n_nodes=len(nodes)
        ):
            return fn(self, query_bundle, nodes)

    wrapper._mini_traced = True  # type: ignore[attr-defined]
    return wrapper


class ResponseSynthesizer:
    """合成器基类：空节点返回 "Empty Response"。

    对应真实：llama_index/core/response_synthesizers/base.py 的 BaseSynthesizer。

    可观测埋点（对应真实 CallbackManager 的 on_synthesize_start/end）：
    ``synthesize`` 进入时开一个 ``synthesis`` span。子类各自覆盖了 ``synthesize``，
    所以经 ``__init_subclass__`` 在类定义完成后自动给子类的 ``synthesize`` 套一层
    ``_traced_synthesize``，保证五种模式（refine/compact/tree_summarize/
    simple_summarize/accumulate）都在 ``dispatcher.spans`` 里留下一条记录。
    """

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        fn = cls.__dict__.get("synthesize")
        if fn is not None and not getattr(fn, "_mini_traced", False):
            cls.synthesize = _traced_synthesize(fn)  # type: ignore[assignment]

    def __init__(
        self,
        llm: Optional[LLM] = None,
        text_qa_template: Optional[PromptTemplate] = None,
        refine_template: Optional[PromptTemplate] = None,
        prompt_helper: Optional[PromptHelper] = None,
        summary_template: Optional[PromptTemplate] = None,
    ) -> None:
        self._llm = llm or Settings.resolve_llm()
        self._text_qa_template = text_qa_template or PromptTemplate(DEFAULT_TEXT_QA_TEMPLATE)
        self._refine_template = refine_template or PromptTemplate(DEFAULT_REFINE_TEMPLATE)
        self._summary_template = summary_template or PromptTemplate(DEFAULT_SUMMARY_TEMPLATE)
        self._prompt_helper = prompt_helper or PromptHelper()

    @_traced_synthesize
    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        raise NotImplementedError

    # ── 公共小工具 ──
    @staticmethod
    def _content(nws: NodeWithScore) -> str:
        return nws.node.get_content("llm")


class Refine(ResponseSynthesizer):
    """逐节点精炼：首节点直答，后续节点带着既有答案精炼。

    对应真实：llama_index/core/response_synthesizers/refine.py 的 Refine。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        query_str = query_bundle.query_str
        answer = self._llm.complete(
            self._text_qa_template.format(
                query_str=query_str, context_str=self._content(nodes[0])
            )
        ).text
        calls = 1
        for nws in nodes[1:]:
            answer = self._llm.complete(
                self._refine_template.format(
                    query_str=query_str,
                    existing_answer=answer,
                    context_msg=self._content(nws),
                )
            ).text
            calls += 1
        return Response(
            response=answer,
            source_nodes=nodes,
            metadata={"llm_calls": calls},
        )


class CompactAndRefine(Refine):
    """先按上下文窗口装箱，再逐箱 Refine。

    对应真实：llama_index/core/response_synthesizers/compact_and_refine.py 的 CompactAndRefine。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        boxes = self._prompt_helper.repack(nodes, self._text_qa_template, query_bundle.query_str)
        answer: Optional[str] = None
        calls = 0
        for box in boxes:
            context_str = "\n\n".join(self._content(nws) for nws in box)
            if answer is None:
                answer = self._llm.complete(
                    self._text_qa_template.format(
                        query_str=query_bundle.query_str, context_str=context_str
                    )
                ).text
            else:
                answer = self._llm.complete(
                    self._refine_template.format(
                        query_str=query_bundle.query_str,
                        existing_answer=answer,
                        context_msg=context_str,
                    )
                ).text
            calls += 1
        return Response(
            response=answer or "Empty Response",
            source_nodes=nodes,
            metadata={"llm_calls": calls, "packs": len(boxes)},
        )


class TreeSummarize(ResponseSynthesizer):
    """自底向上两两合并摘要，直到只剩一条。

    对应真实：llama_index/core/response_synthesizers/tree_summarize.py 的 TreeSummarize。
    奇数个节点自动晋级下一轮；单节点也走一次 summary 模板。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        cur = [self._content(nws) for nws in nodes]
        calls = 0
        if len(cur) == 1:
            answer = self._llm.complete(
                self._summary_template.format(context_str=cur[0])
            ).text
            calls = 1
        else:
            while len(cur) > 1:
                nxt: list[str] = []
                i = 0
                while i < len(cur):
                    if i + 1 < len(cur):
                        merged = self._llm.complete(
                            self._summary_template.format(
                                context_str=cur[i] + "\n\n" + cur[i + 1]
                            )
                        ).text
                        calls += 1
                        nxt.append(merged)
                        i += 2
                    else:
                        nxt.append(cur[i])
                        i += 1
                cur = nxt
            answer = cur[0]
        return Response(
            response=answer,
            source_nodes=nodes,
            metadata={"llm_calls": calls},
        )


class SimpleSummarize(ResponseSynthesizer):
    """全部节点拼成一段上下文，一次生成摘要。

    对应真实：llama_index/core/response_synthesizers/simple_summarize.py 的 SimpleSummarize。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        context_str = "\n\n".join(self._content(nws) for nws in nodes)
        tokens = count_tokens(context_str)
        if tokens > self._prompt_helper.max_input_size:
            # mini 版简化：真实版按 tokenizer 截断到预算内，这里按 token 列表截断
            token_list = context_str.split(" ")
            context_str = " ".join(token_list[: self._prompt_helper.max_input_size])
        answer = self._llm.complete(
            self._summary_template.format(context_str=context_str)
        ).text
        return Response(
            response=answer,
            source_nodes=nodes,
            metadata={"llm_calls": 1},
        )


class Accumulate(ResponseSynthesizer):
    """每个节点单独作答，答案按顺序拼接。

    对应真实：llama_index/core/response_synthesizers/accumulate.py 的 Accumulate。
    """

    def synthesize(self, query_bundle: QueryBundle, nodes: list[NodeWithScore]) -> Response:
        if not nodes:
            return Response(response="Empty Response", source_nodes=[], metadata={})
        answers: list[str] = []
        for nws in nodes:
            answers.append(
                self._llm.complete(
                    self._text_qa_template.format(
                        query_str=query_bundle.query_str, context_str=self._content(nws)
                    )
                ).text
            )
        return Response(
            response="\n".join(answers),
            source_nodes=nodes,
            metadata={"llm_calls": len(nodes)},
        )


def get_response_synthesizer(
    response_mode: str = "compact",
    llm: Optional[LLM] = None,
    text_qa_template: Optional[PromptTemplate] = None,
    refine_template: Optional[PromptTemplate] = None,
    prompt_helper: Optional[PromptHelper] = None,
) -> ResponseSynthesizer:
    """按 response_mode 选合成器（对应真实 response_synthesizers/factory.py）。"""
    mapping = {
        "refine": Refine,
        "compact": CompactAndRefine,
        "tree_summarize": TreeSummarize,
        "simple_summarize": SimpleSummarize,
        "accumulate": Accumulate,
    }
    if response_mode not in mapping:
        raise ValueError(f"未知 response_mode: {response_mode!r}")
    return mapping[response_mode](
        llm=llm,
        text_qa_template=text_qa_template,
        refine_template=refine_template,
        prompt_helper=prompt_helper,
    )


class RetrieverQueryEngine:
    """检索器 + 后处理链 + 合成器的标准查询引擎。

    对应真实：llama_index/core/query_engine/retriever_query_engine.py。
    """

    def __init__(
        self,
        retriever: Any,
        response_synthesizer: Optional[ResponseSynthesizer] = None,
        node_postprocessors: Optional[list[Any]] = None,
        filters: Any = None,
    ) -> None:
        self._retriever = retriever
        self._response_synthesizer = response_synthesizer
        self._node_postprocessors = node_postprocessors or []
        self._filters = filters

    def retrieve(self, query_str: str) -> list[NodeWithScore]:
        return self._retriever.retrieve(query_str, filters=self._filters)

    def query(self, query_str: str) -> Response:
        nodes = self.retrieve(query_str)
        nodes = apply_postprocessors(nodes, self._node_postprocessors, query_str=query_str)
        synthesizer = self._response_synthesizer or get_response_synthesizer(
            llm=Settings.resolve_llm()
        )
        return synthesizer.synthesize(QueryBundle(query_str=query_str), nodes)
