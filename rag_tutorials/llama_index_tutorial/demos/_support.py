"""demos/_support.py —— 32 个案例共用的运行环境、离线模型、输出归一化与快照工具。

设计要点（写案例前先读这一段）：

1. 真实侧需要 ``llama-index-core==0.14.27``（装在工程内的 ``.venv`` 里）。
   只要 ``llama_index`` 不可导入、而 ``.venv\\Scripts\\python.exe`` 存在，本模块会在
   导入时自动用 ``.venv`` 解释器重跑自己 —— 所以案例既可以 ``python demos\\demo_xx.py``，
   也可以 ``.\\.venv\\Scripts\\python.exe demos\\demo_xx.py``。
2. mini 侧（``mini_llamaindex``）零第三方依赖，这个模块对它的导入永远放行。
3. 所有模型都离线：
   - ``DeterministicEmbedding``（真实侧）/ ``mini_llamaindex.MockEmbedding``（mini 侧）
     共用同一套「哈希袋词向量」算法，所以同一段文本在两条轨道上分数完全一致；
   - ``ScriptedLLM``（真实侧）/ ``mini_llamaindex.ScriptedLLM``（mini 侧）按规则回话，不发请求。
4. 输出归一化：绝对路径、随机 UUID（真实侧 ``TextNode.node_id`` 默认是 uuid4）统一替换成占位符，
   保证同一案例在任何机器/任何时刻产出字节级一致的快照。
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "outputs" / "_work"
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _ensure_real_runtime() -> None:
    """当前解释器没有 llama-index-core 时，切到工程 .venv 解释器重跑本脚本。"""
    try:
        import llama_index.core  # noqa: F401
        return
    except Exception:
        pass
    try:
        if VENV_PY.is_file() and Path(sys.executable).resolve() != VENV_PY.resolve():
            os.execv(str(VENV_PY), [str(VENV_PY), str(Path(sys.argv[0]).resolve()), *sys.argv[1:]])
    except Exception:
        pass


_ensure_real_runtime()


def real_available() -> bool:
    try:
        import llama_index.core  # noqa: F401
        return True
    except Exception:
        return False


# ───────────────────────────── 输出与快照 ─────────────────────────────

def fresh_dir(name: str) -> Path:
    """每个案例一个干净的工作目录（位于 outputs/_work/<name>，可随时删除重建）。"""
    d = WORK / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)
    return d


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)


def section(title: str) -> None:
    print(f"\n== {title} ==")


def kv(key: str, value) -> None:
    print(f"- {key}: {value}")


def normalize(text: str) -> str:
    """把绝对路径与随机 id 归一化，使快照在任何机器/任何时候都一致。"""
    out = text.replace("\r\n", "\n")
    for p in (str(WORK), str(ROOT)):
        q = p.replace("\\", "/")
        out = out.replace(q, "<ROOT>" if q.endswith("llama_index_tutorial") else "<WORK>")
        out = out.replace(p, "<ROOT>" if p.endswith("llama_index_tutorial") else "<WORK>")
    out = re.sub(r"file:///[A-Za-z]:/[^\s'\"\)]+", "<FILE_URI>", out)
    out = re.sub(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b", "<UUID>", out)
    return out.rstrip() + "\n"


def snapshot_path(stem: str) -> Path:
    return ROOT / "outputs" / "expected" / f"{stem}.txt"


def run_async(coro):
    """同步跑一个 async 函数（workflow / 异步 agent 案例用）。"""
    return asyncio.run(coro)


# ───────────────────────────── 离线模型（两条轨道共用同一算法） ─────────────────────────────

_TOKEN = re.compile(r"[a-z0-9_]+|[\u4e00-\u9fff]")


def hashed_embedding(text: str, dim: int = 16) -> list[float]:
    """哈希袋词向量：把每个 token 用 md5 映射到某一维并带符号累加，再 L2 归一化。

    这是 mini_llamaindex.MockEmbedding 与真实侧 DeterministicEmbedding 共用的算法：
    只要文本里出现了与 query 相同的词，余弦相似度就会升高，教学里能观察到「检索排序」。
    """
    vec = [0.0] * dim
    for tok in _TOKEN.findall(text.lower()):
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest()[:8], 16)
        vec[h % dim] += 1.0 if ((h >> 8) & 1) == 0 else -1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return [0.0] * dim
    return [round(v / norm, 4) for v in vec]


class _RealModels:
    """惰性构建真实侧离线模型，避免 mini-only 场景导入 llama_index。"""

    DeterministicEmbedding: Any = None
    ScriptedLLM: Any = None


def _build_real_models() -> None:
    if _RealModels.DeterministicEmbedding is not None:
        return

    from llama_index.core.base.embeddings.base import BaseEmbedding
    from llama_index.core.base.llms.types import ChatMessage, ChatResponse, CompletionResponse, LLMMetadata
    from llama_index.core.llms.callbacks import llm_completion_callback
    from llama_index.core.llms.custom import CustomLLM
    from llama_index.core.llms.function_calling import FunctionCallingLLM as _FunctionCallingBase
    from llama_index.core.llms.llm import ToolSelection
    from pydantic import PrivateAttr

    class DeterministicEmbedding(BaseEmbedding):  # type: ignore[misc, valid-type]
        """真实侧离线 embedding：与 mini_llamaindex.MockEmbedding 同算法、同维度。"""

        embed_dim: int = 16

        def __init__(self, embed_dim: int = 16, **kwargs: Any) -> None:
            super().__init__(embed_dim=embed_dim, **kwargs)

        @classmethod
        def class_name(cls) -> str:
            return "DeterministicEmbedding"

        def _get_query_embedding(self, query: str) -> list[float]:
            return hashed_embedding(query, self.embed_dim)

        def _get_text_embedding(self, text: str) -> list[float]:
            return hashed_embedding(text, self.embed_dim)

        async def _aget_query_embedding(self, query: str) -> list[float]:
            return self._get_query_embedding(query)

        async def _aget_text_embedding(self, text: str) -> list[float]:
            return self._get_text_embedding(text)

    class ScriptedLLM(CustomLLM):  # type: ignore[misc, valid-type]
        """真实侧离线 LLM：handler(prompt) -> 回复。不带网络、不带随机。"""

        handler: Any = None
        _calls: list = PrivateAttr(default_factory=list)

        def __init__(self, handler: Callable[[str], str], **kwargs: Any) -> None:
            super().__init__(handler=handler, **kwargs)

        @classmethod
        def class_name(cls) -> str:
            return "ScriptedLLM"

        @property
        def calls(self) -> list[str]:
            """记录每一次送给模型的 prompt（教学里用来观察 prompt 是怎么被拼出来的）。"""
            return list(self._calls)

        @property
        def metadata(self) -> LLMMetadata:
            return LLMMetadata(
                context_window=2048,
                num_output=256,
                is_chat_model=True,
                model_name="scripted-offline",
            )

        @llm_completion_callback()
        def complete(self, prompt: str, formatted: bool = False, **kwargs: Any) -> CompletionResponse:
            # 锁定源码 0.14.27：CustomLLM 只替子类实现了 chat/stream_chat/achat/astream_chat/
            # acomplete/astream_complete，抽象方法 complete / stream_complete 必须子类自己实现
            # （docstring 里写的 “_complete/_stream_complete” 是 0.12 之前的旧口径）。
            self._calls.append(prompt)
            return CompletionResponse(text=self.handler(prompt))

        @llm_completion_callback()
        def stream_complete(self, prompt: str, formatted: bool = False, **kwargs: Any):
            text = self.complete(prompt, formatted=formatted).text
            acc = ""
            for ch in text:
                acc += ch
                yield CompletionResponse(text=acc, delta=ch)

    class ScriptedFunctionCallingLLM(_FunctionCallingBase):  # type: ignore[misc, valid-type]
        """真实侧离线「支持 function calling」的 LLM：驱动 FunctionAgent / AgentWorkflow。

        script(messages, tool_names) 返回：
          ("tool", "<工具名>", {参数...})  →  模型这一轮决定调用工具
          ("answer", "最终回答")          →  模型直接回答
        """

        script: Any = None
        _calls: list = PrivateAttr(default_factory=list)

        def __init__(self, script: Callable[[list, list[str]], tuple], **kwargs: Any) -> None:
            super().__init__(script=script, **kwargs)

        @classmethod
        def class_name(cls) -> str:
            return "ScriptedFunctionCallingLLM"

        @property
        def calls(self) -> list:
            return list(self._calls)

        @property
        def metadata(self) -> LLMMetadata:
            return LLMMetadata(context_window=4096, num_output=256, is_chat_model=True,
                               is_function_calling_model=True, model_name="scripted-fc-offline")

        def _prepare_chat_with_tools(self, tools, user_msg=None, chat_history=None, **kwargs):
            msgs = list(chat_history or [])
            if user_msg is not None:
                msgs.append(ChatMessage(role="user", content=user_msg) if isinstance(user_msg, str) else user_msg)
            return {"messages": msgs, "tools": list(tools)}

        def _respond(self, messages, tools=None) -> ChatResponse:
            names = [t.metadata.name for t in (tools or [])]
            self._calls.append({"last": messages[-1].content if messages else "",
                                "n_messages": len(messages), "tools": names})
            decision = self.script(messages, names)
            if decision[0] == "tool":
                name, args = decision[1], decision[2]
                msg = ChatMessage(role="assistant", content="", additional_kwargs={
                    "tool_calls": [{"id": f"call_{len(self._calls)}", "name": name, "args": args}]
                })
                return ChatResponse(message=msg)
            return ChatResponse(message=ChatMessage(role="assistant", content=decision[1]))

        def chat(self, messages, **kwargs) -> ChatResponse:
            return self._respond(messages, kwargs.get("tools"))

        async def achat(self, messages, **kwargs) -> ChatResponse:
            return self.chat(messages, **kwargs)

        def complete(self, prompt: str, formatted: bool = False, **kwargs) -> CompletionResponse:
            return CompletionResponse(text=self._respond([ChatMessage(role="user", content=prompt)]).message.content)

        async def acomplete(self, prompt: str, formatted: bool = False, **kwargs) -> CompletionResponse:
            return self.complete(prompt, formatted, **kwargs)

        def stream_chat(self, messages, **kwargs):
            yield self.chat(messages, **kwargs)

        async def astream_chat(self, messages, **kwargs):
            # 锁定源码 0.14.27：FunctionCallingLLM.astream_chat_with_tools 里是 ``await self.astream_chat(...)``，
            # 因此 astream_chat 必须是「协程返回异步生成器」，不是 async generator 本身。
            resp = self.chat(messages, **kwargs)

            async def gen():
                yield resp

            return gen()

        def stream_complete(self, prompt: str, formatted: bool = False, **kwargs):
            yield self.complete(prompt, formatted, **kwargs)

        async def astream_complete(self, prompt: str, formatted: bool = False, **kwargs):
            resp = self.complete(prompt, formatted, **kwargs)

            async def gen():
                yield resp

            return gen()

        def get_tool_calls_from_response(self, response, error_on_no_tool_call: bool = True, **kwargs):
            tcs = response.message.additional_kwargs.get("tool_calls") or []
            return [ToolSelection(tool_id=tc.get("id", "call_0"), tool_name=tc["name"], tool_kwargs=tc["args"])
                    for tc in tcs]

    _RealModels.DeterministicEmbedding = DeterministicEmbedding
    _RealModels.ScriptedLLM = ScriptedLLM
    _RealModels.ScriptedFunctionCallingLLM = ScriptedFunctionCallingLLM


def __getattr__(name: str):
    """``from _support import DeterministicEmbedding, ScriptedLLM`` 的惰性入口。"""
    if name in ("DeterministicEmbedding", "ScriptedLLM", "ScriptedFunctionCallingLLM"):
        _build_real_models()
        return getattr(_RealModels, name)
    raise AttributeError(name)


# ───────────────────────────── 常用的固定语料 ─────────────────────────────

# 综合案例与检索案例共用的语料（围绕「车型成本工程」虚构的 6 段小文档，便于人读）
COST_CORPUS: list[dict[str, str]] = [
    {"id": "d_harness", "cat": "线束", "text": "线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%，采购通常按季度调价。"},
    {"id": "d_alum", "cat": "材料", "text": "材料选型：铝合金冲压件比钢板件轻 30% 左右，但材料单价高 20%，综合成本要看轻量化收益。"},
    {"id": "d_bom", "cat": "BOM", "text": "BOM 成本测算：整车 BOM 中电子电器占比提升到 35%，其中域控制器与传感器是主要增量。"},
    {"id": "d_quote", "cat": "报价", "text": "供应商报价分析：报价差异常来自良率假设与年降条款，比价前要先对齐料号、税费与年降。"},
    {"id": "d_pred", "cat": "预测", "text": "成本预测：碳酸锂价格回落后，动力电池包的季度成本预测下调 8%，对应整车毛利改善。"},
    {"id": "d_logi", "cat": "物流", "text": "包装物流：出口件改用可循环包装，单个零件包装成本下降 0.35 元，但返空运费需要另算。"},
]


def corpus_documents() -> list[dict[str, str]]:
    return [dict(x) for x in COST_CORPUS]


def text_of(item: Iterable[str]) -> str:
    return "\n".join(item)