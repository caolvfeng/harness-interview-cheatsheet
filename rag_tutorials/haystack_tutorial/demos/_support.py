"""demos/_support.py —— 32 个案例共用的运行环境、语料、输入构造与快照工具。

设计要点（写案例前先读这一段）：

1. 案例默认只依赖 ``mini_haystack``（零第三方依赖）。需要真实侧对照的案例会 ``from _support import real``，
   只有在工程 ``.venv``（装了 ``haystack-ai==3.6.0``）里运行时才执行真实侧段落；在系统 python 下运行会
   自动用 ``.venv\\Scripts\\python.exe`` 重跑自己（与 llama_index_tutorial 的案例同一套路）。
2. 全部离线：嵌入用 ``MockDocumentEmbedder/MockTextEmbedder``（确定性 sha256 种子 → uniform(-1,1) → L2 归一化），
   对话模型用 ``MockChatGenerator``（固定 / 循环 / ``response_fn`` / 回显）。
3. 输出归一化：绝对路径替换成 ``<ROOT>``/``<WORK>``，保证任何机器、任何时刻快照字节一致。
4. 语料是「比亚迪车型成本工程」虚构的 6 段小文档（线束 / 材料 / BOM / 报价 / 预测 / 物流），人眼可读、分词友好。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "outputs" / "_work"
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    try:  # Windows 管道下默认 GBK/ascii 会 OSError: Invalid argument，统一 utf-8
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _ensure_real_runtime() -> None:
    """当前解释器没有 haystack 时，切到工程 .venv 解释器重跑本脚本（仅在 .venv 存在时）。"""
    try:
        import haystack  # noqa: F401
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
        import haystack  # noqa: F401
        return True
    except Exception:
        return False


# ───────────────────────────── 输出与快照 ─────────────────────────────

def fresh_dir(name: str) -> Path:
    """每个案例一个干净的工作目录（outputs/_work/<name>，可随时删除重建）。"""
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
        tag = "<ROOT>" if p.endswith("haystack_tutorial") else "<WORK>"
        out = out.replace(q, tag).replace(p, tag)
    out = re.sub(r"file:///[A-Za-z]:/[^\s'\"\)]+", "<FILE_URI>", out)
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


def corpus_docs(dim_ignore: int | None = None):
    """把 COST_CORPUS 变成 mini_haystack.Document（显式 id=doc::<key>，meta 放 key/cat/dept/year）。"""
    from mini_haystack import Document

    return [
        Document(content=x["text"], id=f"doc::{x['key']}", meta={"key": x["key"], "cat": x["cat"], "dept": x["dept"], "year": x["year"]})
        for x in COST_CORPUS
    ]


def real_corpus_docs():
    from haystack import Document

    return [
        Document(content=x["text"], id=f"doc::{x['key']}", meta={"key": x["key"], "cat": x["cat"], "dept": x["dept"], "year": x["year"]})
        for x in COST_CORPUS
    ]


def build_mini_store(dim: int = 16, with_embeddings: bool = True):
    """返回 (store, written)：语料写入 InMemoryDocumentStore，默认带上 16 维 MockDocumentEmbedder 向量。"""
    from mini_haystack import DocumentWriter, InMemoryDocumentStore, MockDocumentEmbedder

    docs = corpus_docs()
    if with_embeddings:
        docs = MockDocumentEmbedder(dimension=dim).run(docs)["documents"]
    store = InMemoryDocumentStore()
    written = DocumentWriter(store).run(docs)["documents_written"]
    return store, written


def build_real_store(dim: int = 16, with_embeddings: bool = True):
    from haystack.components.embedders import MockDocumentEmbedder
    from haystack.components.writers import DocumentWriter
    from haystack.document_stores.in_memory import InMemoryDocumentStore

    docs = real_corpus_docs()
    if with_embeddings:
        docs = MockDocumentEmbedder(dimension=dim).run(documents=docs)["documents"]
    store = InMemoryDocumentStore()
    written = DocumentWriter(document_store=store).run(documents=docs)["documents_written"]
    return store, written


def r6(x: float | None) -> float | None:
    return None if x is None else round(float(x), 6)


class Real:
    """惰性导出真实 haystack 包的句柄：``R = Real(); R.Document, R.Pipeline ...``。"""

    def __getattr__(self, name: str) -> Any:
        import haystack
        import haystack.components as _c

        if hasattr(haystack, name):
            return getattr(haystack, name)
        return getattr(_c, name)


real = Real()