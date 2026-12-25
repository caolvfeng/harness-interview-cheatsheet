"""demos/_support.py —— 32 个案例共用的工作目录、输出归一化与快照工具。"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "outputs" / "_work"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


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
    for p in (str(WORK), str(ROOT), str(WORK).replace("\\", "/"), str(ROOT).replace("\\", "/")):
        out = out.replace(p, "<ROOT>" if p.endswith(("hermes_agent_tutorial", "hermes_agent_tutorial/")) else "<WORK>")
    out = re.sub(r"\bs_[0-9a-f]{8}\b", "s_<ID>", out)
    out = re.sub(r"\btask_[0-9a-f]{6}\b", "task_<ID>", out)
    out = re.sub(r"\bjob_[0-9a-f]{6}\b", "job_<ID>", out)
    out = re.sub(r"\bacp_[0-9a-f]{8}\b", "acp_<ID>", out)
    out = re.sub(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "<UUID>", out)
    return out.rstrip() + "\n"


def snapshot_path(stem: str) -> Path:
    return ROOT / "outputs" / "expected" / f"{stem}.txt"