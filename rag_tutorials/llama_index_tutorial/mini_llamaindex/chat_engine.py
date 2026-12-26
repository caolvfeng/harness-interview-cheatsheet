"""chat_engine.py —— RAG 组成 10（对话引擎 Chat Engine）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/chat_engine/simple.py            —— SimpleChatEngine
- llama_index/core/chat_engine/condense_question.py —— CondenseQuestionChatEngine
- llama_index/core/chat_engine/context.py           —— ContextChatEngine
- llama_index/core/chat_engine/types.py              —— BaseChatEngine 契约

mini 版简化：
- 真实 ChatEngine 支持流式（stream_chat / achat_stream）、多轮 chat_mode 与
  CondensePlusContext 组合；mini 版只实现同步单轮 ``chat()``；
- 真实 ContextChatEngine 用可插拔 context_template 拼装检索上下文；mini 版沿用默认拼装格式；
- 后处理链直接调用各 postprocessor 的 ``postprocess_nodes``，未引入 postprocessors 模块的聚合函数。
"""
from __future__ import annotations

from typing import Any, Optional

from .llms import ChatMessage, LLM
from .memory import ChatMemoryBuffer
from .prompts import CONDENSE_QUESTION_TEMPLATE
from .synthesize import Response


class BaseChatEngine:
    """对话引擎契约（真实：``chat_engine/types.py`` 的 BaseChatEngine）。"""

    def chat(self, message: str) -> Response:
        """进行一轮对话，返回 ``Response``。子类必须覆盖。"""
        raise NotImplementedError

    def reset(self) -> None:
        """清空对话历史。默认空实现。"""
        return None


class SimpleChatEngine(BaseChatEngine):
    """纯对话引擎：不检索外部知识，只把 system + 历史 + 本轮消息送给 LLM。

    真实对应：``llama_index.core.chat_engine.simple.SimpleChatEngine``。
    """

    def __init__(self, llm: LLM, memory: Optional[ChatMemoryBuffer] = None,
                 system_prompt: str = "You are a helpful assistant.") -> None:
        self.llm = llm
        self.memory = memory or ChatMemoryBuffer()
        self.system_prompt = system_prompt

    def chat(self, message: str) -> Response:
        messages = [ChatMessage(role="system", content=self.system_prompt)]
        messages.extend(self.memory.get())
        messages.append(ChatMessage(role="user", content=message))

        response = self.llm.chat(messages)
        self.memory.put(ChatMessage(role="user", content=message))
        self.memory.put(ChatMessage(role="assistant", content=response.message.content))
        return Response(response=response.message.content, source_nodes=[],
                        metadata={"system_prompt": self.system_prompt})

    def reset(self) -> None:
        self.memory.reset()


class CondenseQuestionChatEngine(BaseChatEngine):
    """先把多轮对话压成独立问题，再交给查询引擎回答。

    真实对应：``llama_index.core.chat_engine.condense_question.CondenseQuestionChatEngine``。
    """

    def __init__(self, query_engine: Any, memory: ChatMemoryBuffer, llm: LLM,
                 condense_prompt: Optional[str] = None) -> None:
        self.query_engine = query_engine
        self.memory = memory
        self.llm = llm
        self.condense_prompt = condense_prompt or CONDENSE_QUESTION_TEMPLATE

    def chat(self, message: str) -> Response:
        history = self.memory.get()
        if history:
            history_text = "\n".join(f"{m.role}: {m.content}" for m in history)
            standalone = self.llm.complete(
                self.condense_prompt.format(chat_history=history_text, question=message)
            ).text.strip()
        else:
            # 记忆为空时跳过 condense，直接用原问题（真实行为一致）。
            standalone = message

        response = self.query_engine.query(standalone)
        response.metadata["condensed_question"] = standalone
        self.memory.put(ChatMessage(role="user", content=message))
        self.memory.put(ChatMessage(role="assistant", content=response.response))
        return response

    def reset(self) -> None:
        self.memory.reset()


class ContextChatEngine(BaseChatEngine):
    """先检索上下文，再把检索节点拼进 system prompt 的对话引擎。

    真实对应：``llama_index.core.chat_engine.context.ContextChatEngine``。
    """

    def __init__(self, retriever: Any, llm: LLM, memory: Optional[ChatMemoryBuffer] = None,
                 system_prompt: str = "You are a helpful assistant.",
                 node_postprocessors: Optional[list[Any]] = None,
                 context_template: Optional[str] = None) -> None:
        self.retriever = retriever
        self.llm = llm
        self.memory = memory or ChatMemoryBuffer()
        self.system_prompt = system_prompt
        self.node_postprocessors = list(node_postprocessors or [])
        self.context_template = context_template

    def chat(self, message: str) -> Response:
        nodes = self.retriever.retrieve(message)
        for postprocessor in self.node_postprocessors:
            nodes = postprocessor.postprocess_nodes(nodes, message)

        context_lines = [f"[{i + 1}] {node.node.text}" for i, node in enumerate(nodes)]
        context_text = "\n".join(context_lines)
        if self.context_template is not None:
            system_content = self.context_template.format(context_str=context_text)
        else:
            system_content = f"{self.system_prompt}\n\nContext:\n{context_text}"

        messages = [ChatMessage(role="system", content=system_content)]
        messages.extend(self.memory.get())
        messages.append(ChatMessage(role="user", content=message))

        response = self.llm.chat(messages)
        self.memory.put(ChatMessage(role="user", content=message))
        self.memory.put(ChatMessage(role="assistant", content=response.message.content))
        return Response(response=response.message.content, source_nodes=nodes,
                        metadata={"system_prompt": system_content})

    def reset(self) -> None:
        self.memory.reset()
