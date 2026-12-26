# -*- coding: utf-8 -*-
"""demos/_support.py —— 32 个 LangGraph 案例共用的运行环境、语料、脚本化模型与快照工具。

设计要点：
1. 案例默认只依赖 ``mini_langgraph``（零第三方依赖）；真实侧对照用 ``real_available()`` 探测，
   在工程 ``.venv``（langgraph 1.3.6 + langchain-core 1.9.6）里运行才执行真实段落。
2. 全部离线：不调用任何远程 API。``LANGCHAIN_TRACING_V2`` / ``LANGSMITH_TRACING`` 强制为 false，
   避免触发 LangSmith 上报（实测断网时否则会打印 Forbidden 噪声）。
3. 模型：``ScriptedModel``（按脚本依次返回 AIMessage，支持 tool_calls）；嵌入/检索用本文件里的
   确定性哈希与 BM25-lite（中文按字符二元组切词）。
4. 输出归一化：uuid / 32 位 hex / ISO 时间戳替换为 ``<UUID>`` / ``<HEX32>`` / ``<TS>``，
   绝对路径替换为 ``<ROOT>`` / ``<WORK>``，保证任何机器、任何时刻快照字节一致。
"""
import hashlib
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "outputs" / "_work"
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"

os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_API_KEY"] = ""
os.environ["ANONYMIZED_TELEMETRY"] = "false"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

_UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_HEX32_RE = re.compile(r"\b[0-9a-fA-F]{32}\b")
_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?")


def _ensure_venv() -> None:
    """当前解释器没有 langgraph 时，切到工程 .venv 解释器重跑本脚本。"""
    try:
        import langgraph  # noqa: F401
        return
    except Exception:
        pass
    try:
        if VENV_PY.is_file() and Path(sys.executable).resolve() != VENV_PY.resolve():
            os.execv(str(VENV_PY), [str(VENV_PY), str(Path(sys.argv[0]).resolve()), *sys.argv[1:]])
    except Exception:
        pass


def real_available() -> bool:
    try:
        import langgraph  # noqa: F401
        from langgraph.checkpoint.memory import InMemorySaver  # noqa: F401
        return True
    except Exception:
        return False


class RealNS:
    """把真实 langgraph 的分散导出收拢成一个「命名空间对象」，让同一段建图代码可对 mini / real 复用。

    用法：``mod = mini_langgraph`` 或 ``mod = real_ns()``；之后 ``mod.StateGraph / mod.START / mod.END /
    mod.Send / mod.Command / mod.interrupt / mod.InMemorySaver / mod.InMemoryStore / mod.ToolNode /
    mod.tools_condition / mod.create_react_agent / mod.add_messages / mod.MessagesState`` 全部可用。
    """

    def __getattr__(self, name: str) -> Any:
        import langgraph.graph as g
        from langgraph.checkpoint.memory import InMemorySaver
        from langgraph.prebuilt import ToolNode, create_react_agent, tools_condition
        from langgraph.store.memory import InMemoryStore
        from langgraph.types import Command, Interrupt, Send, interrupt

        table = {
            "StateGraph": g.StateGraph, "START": g.START, "END": g.END,
            "add_messages": g.add_messages, "MessagesState": g.MessagesState,
            "Send": Send, "Command": Command, "interrupt": interrupt, "Interrupt": Interrupt,
            "InMemorySaver": InMemorySaver, "InMemoryStore": InMemoryStore,
            "ToolNode": ToolNode, "tools_condition": tools_condition, "create_react_agent": create_react_agent,
        }
        if name in table:
            return table[name]
        raise AttributeError(name)


def real_ns() -> RealNS:
    return RealNS()


# ───────────────────────────── 输出与快照 ─────────────────────────────

def fresh_dir(name: str) -> Path:
    d = WORK / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)
    return d


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)


def section(title: str) -> None:
    print(f"\n== {title} ==")


def kv(key: str, value: Any) -> None:
    print(f"- {key}: {value}")


def normalize(text: str) -> str:
    out = text.replace("\r\n", "\n")
    for p in (str(WORK), str(ROOT)):
        q = p.replace("\\", "/")
        tag = "<ROOT>" if p.endswith("langgraph_tutorial") else "<WORK>"
        out = out.replace(q, tag).replace(p, tag)
    out = _UUID_RE.sub("<UUID>", out)
    out = _HEX32_RE.sub("<HEX32>", out)
    out = _TS_RE.sub("<TS>", out)
    return out.rstrip() + "\n"


def snapshot_path(stem: str) -> Path:
    return ROOT / "outputs" / "expected" / f"{stem}.txt"


# ───────────────────────────── 固定语料（6 段，成本工程虚构） ─────────────────────────────

COST_CORPUS: list[dict[str, Any]] = [
    {"key": "d_harness", "cat": "线束", "dept": "采购", "year": 2026,
     "text": "线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%，采购通常按季度调价，报价评审需关注铜价联动条款。"},
    {"key": "d_alum", "cat": "材料", "dept": "材料", "year": 2025,
     "text": "材料选型：铝合金冲压件比钢板件轻 30% 左右，但材料单价高 20%，综合成本要看轻量化收益与焊接工艺。"},
    {"key": "d_bom", "cat": "BOM", "dept": "成本", "year": 2026,
     "text": "BOM 成本测算：整车 BOM 中电子电器占比提升到 35%，其中域控制器与传感器是主要增量，测算要区分硬件与软件。"},
    {"key": "d_quote", "cat": "报价", "dept": "采购", "year": 2026,
     "text": "供应商报价分析：报价差异常来自良率假设与年降条款，比价前要先对齐料号、税费与年降，再比较单价与工艺费。"},
    {"key": "d_pred", "cat": "预测", "dept": "成本", "year": 2026,
     "text": "成本预测：碳酸锂价格回落后，动力电池包的季度成本预测下调 8%，对应整车毛利改善，预测模型输入为历史 BOM 与锂价。"},
    {"key": "d_logi", "cat": "物流", "dept": "采购", "year": 2025,
     "text": "包装物流：出口件改用可循环包装，单个零件包装成本下降 0.35 元，但返空运费需要另算，物流费率按距离与体积分档。"},
]


def corpus_items() -> list[dict[str, Any]]:
    return [dict(x) for x in COST_CORPUS]


# ───────────────────────────── 确定性检索（BM25-lite，中文二元组） ─────────────────────────────

def tokenize(text: str) -> list[str]:
    """中文按字符二元组 + ASCII 单词小写切词（确定性、无第三方依赖）。"""
    toks: list[str] = []
    for m in re.finditer(r"[A-Za-z0-9]+|[\u4e00-\u9fff]+", text or ""):
        piece = m.group(0)
        if re.match(r"[A-Za-z0-9]+", piece):
            toks.append(piece.lower())
        else:
            if len(piece) == 1:
                toks.append(piece)
            toks.extend(piece[i:i + 2] for i in range(len(piece) - 1))
    return toks


_AVGDL: float | None = None


def bm25_scores(query: str, corpus: Sequence[dict] | None = None, *, k1: float = 1.5, b: float = 0.75) -> list[tuple[str, float]]:
    corpus = list(corpus) if corpus is not None else COST_CORPUS
    docs = [tokenize(d["text"]) for d in corpus]
    n = len(docs)
    avgdl = sum(len(d) for d in docs) / max(n, 1)
    df: dict[str, int] = {}
    for d in docs:
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    q = tokenize(query)
    scored: list[tuple[str, float]] = []
    for item, d in zip(corpus, docs):
        tf: dict[str, int] = {}
        for t in d:
            tf[t] = tf.get(t, 0) + 1
        s = 0.0
        for t in q:
            if t not in tf:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * (tf[t] * (k1 + 1)) / (tf[t] + k1 * (1 - b + b * len(d) / avgdl))
        if s > 0:
            scored.append((item["key"], round(s, 4)))
    scored.sort(key=lambda kv_: (-kv_[1], kv_[0]))
    return scored


def retrieve(query: str, k: int = 2, corpus: Sequence[dict] | None = None) -> list[dict]:
    """返回 top-k 文档 dict（附加 score）。"""
    corpus = list(corpus) if corpus is not None else COST_CORPUS
    by_key = {d["key"]: d for d in corpus}
    return [dict(by_key[key], score=score) for key, score in bm25_scores(query, corpus)[:k]]


# ───────────────────────────── 脚本化模型 ─────────────────────────────

class ScriptedModel:
    """脚本化对话模型：按 ``replies`` 顺序返回 AIMessage；耗尽后重复最后一条。

    ``replies`` 的元素可以是 AIMessage 对象，也可以是可调用 ``fn(messages) -> AIMessage``。
    ``bind_tools(tools)`` 返回自身，兼容真实 ``create_react_agent`` 与 mini 的 ``create_react_agent``。
    """

    def __init__(self, replies: Sequence[Any]):
        self.replies = list(replies)
        self.calls = 0
        self.seen: list[Any] = []

    def bind_tools(self, tools: Any) -> "ScriptedModel":
        return self

    def invoke(self, messages: Sequence[Any]) -> Any:
        self.seen.append(list(messages))
        idx = min(self.calls, len(self.replies) - 1)
        self.calls += 1
        r = self.replies[idx]
        return r(messages) if callable(r) else r

    def __call__(self, messages: Sequence[Any]) -> Any:
        return self.invoke(messages)


def last_text(messages: Sequence[Any]) -> str:
    """取最后一条消息的文本内容（兼容 langchain 与 mini 的消息类）。"""
    if not messages:
        return ""
    m = messages[-1]
    return str(getattr(m, "content", m))


def role_of(m: Any) -> str:
    return {"human": "user", "ai": "assistant", "tool": "tool", "system": "system"}.get(getattr(m, "type", ""), getattr(m, "type", "?"))


def msg_dicts(messages: Sequence[Any]) -> list[dict]:
    """快照友好：[(role, content)] 或带 tool_calls / name / tool_call_id。"""
    out = []
    for m in messages:
        d: dict[str, Any] = {"role": role_of(m), "content": getattr(m, "content", "")}
        tc = getattr(m, "tool_calls", None)
        if tc:
            d["tool_calls"] = [{"name": c.get("name"), "args": c.get("args"), "id": c.get("id")} for c in tc]
        if role_of(m) == "tool":
            d["name"] = getattr(m, "name", None)
            d["tool_call_id"] = getattr(m, "tool_call_id", None)
            d["status"] = getattr(m, "status", None)
        out.append(d)
    return out


def hash_embed(text: str, dim: int = 16) -> list[float]:
    """确定性哈希袋词向量（md5(token) → 桶 → 符号 → L2 归一化，4 位小数）。"""
    vec = [0.0] * dim
    for tok in tokenize(text):
        h = hashlib.md5(tok.encode("utf-8")).digest()
        idx = h[0] % dim
        sign = 1.0 if h[1] % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 4) for v in vec]


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    return round(sum(x * y for x, y in zip(a, b)), 4)


def vec_search(query: str, k: int = 2) -> list[tuple[str, float]]:
    qv = hash_embed(query)
    scored = [(d["key"], cosine(qv, hash_embed(d["text"]))) for d in COST_CORPUS]
    scored = [s for s in scored if s[1] > 0]
    scored.sort(key=lambda kv_: (-kv_[1], kv_[0]))
    return scored[:k]


__all__ = [
    "ROOT", "WORK", "real_available", "fresh_dir", "dumps", "section", "kv", "normalize", "snapshot_path",
    "COST_CORPUS", "corpus_items", "tokenize", "bm25_scores", "retrieve", "ScriptedModel", "last_text",
    "role_of", "msg_dicts", "hash_embed", "cosine", "vec_search",
]