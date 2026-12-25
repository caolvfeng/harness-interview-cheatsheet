"""mini_hermes.trajectory —— 会话 → ShareGPT 轨迹导出与校验。

真实源码：agent/trajectory.py（redact_trajectory_value、convert_scratchpad_to_think、save_trajectory）、
batch_runner.py（批量生成轨迹）。讲义第 17 章逐段讲。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import message as M

REDACTIONS = [
    (re.compile(r"sk-[A-Za-z0-9]{8,}"), "sk-***REDACTED***"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "***@***"),
    (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "***PHONE***"),
    (re.compile(r"(?i)(password|api[_-]?key|token)\s*[:=]\s*\S+"), r"\1=***REDACTED***"),
]


def redact(text: str) -> str:
    for pat, repl in REDACTIONS:
        text = pat.sub(repl, text)
    return text


def _one(value: str) -> str:
    """取原始文本（去掉首尾空白）——是否脱敏由 to_sharegpt 的 fix 回调统一决定。"""
    return (value or "").strip()


def to_sharegpt(messages: list[dict[str, Any]], *, system: str | None = None, redact_enabled: bool = True) -> dict[str, Any]:
    """ShareGPT：from ∈ system / human / gpt / tool；工具调用与结果折成文本块附在对应回合。"""
    fix = (lambda s: redact(s)) if redact_enabled else (lambda s: s)
    conv: list[dict[str, str]] = []
    if system:
        conv.append({"from": "system", "value": fix(_one(system))})
    for m in messages:
        role = m.get("role")
        if role == "user":
            if m.get("content"):
                conv.append({"from": "human", "value": fix(_one(M.content_text(m)))})
        elif role == "assistant":
            parts: list[str] = []
            if m.get("reasoning"):
                parts.append(f"<think>\n{fix(m['reasoning'].strip())}\n</think>")
            if M.content_text(m):
                parts.append(fix(M.content_text(m).strip()))
            for tc in m.get("tool_calls") or []:
                parts.append(f'<tool_call>{{"name": "{tc["function"]["name"]}", "arguments": {tc["function"]["arguments"]}}}</tool_call>')
            if parts:
                conv.append({"from": "gpt", "value": "\n".join(parts)})
        elif role == "tool":
            conv.append({"from": "tool", "value": fix(f"[{m.get('name', 'tool')}] " + M.content_text(m).strip())})
    return {"conversations": conv, "meta": {"format": "sharegpt", "turns": sum(1 for c in conv if c["from"] in ("human", "gpt"))}}


def validate_sharegpt(obj: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    conv = obj.get("conversations")
    if not isinstance(conv, list) or not conv:
        return ["conversations 缺失或为空"]
    allowed = {"system", "human", "gpt", "tool"}
    prev = None
    for i, item in enumerate(conv):
        if not isinstance(item, dict) or set(item) != {"from", "value"}:
            errors.append(f"[{i}] 结构必须是 from/value")
            continue
        if item["from"] not in allowed:
            errors.append(f"[{i}] 未知 from={item['from']!r}")
        if not isinstance(item["value"], str) or not item["value"]:
            errors.append(f"[{i}] value 必须是非空字符串")
        if item["from"] == "human" and prev == "human":
            errors.append(f"[{i}] 连续两条 human")
        if item["from"] == "gpt" and prev == "gpt":
            errors.append(f"[{i}] 连续两条 gpt")
        prev = item["from"]
    if conv[0]["from"] not in ("system", "human"):
        errors.append("首条必须是 system 或 human")
    if conv[-1]["from"] != "gpt":
        errors.append("末条必须是 gpt")
    if not any(c["from"] == "human" for c in conv) or not any(c["from"] == "gpt" for c in conv):
        errors.append("至少需要一轮 human/gpt")
    return errors


def save_trajectory(obj: dict[str, Any], path: Path | str, *, completed: bool = True) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = dict(obj)
    payload.setdefault("meta", {})["completed"] = completed
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def batch_export(sessions: list[list[dict[str, Any]]], *, system: str | None = None) -> list[dict[str, Any]]:
    """batch_runner 的最小等价物：同一 system 下把多条会话导出为轨迹列表。"""
    out = []
    for i, msgs in enumerate(sessions):
        traj = to_sharegpt(msgs, system=system)
        traj["meta"]["task_id"] = f"task_{i + 1:03d}"
        errors = validate_sharegpt(traj)
        traj["meta"]["valid"] = not errors
        out.append(traj)
    return out