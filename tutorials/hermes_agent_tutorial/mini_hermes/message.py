"""mini_hermes.message —— 内部统一消息格式与严格角色交替校验。

真实源码里 AIAgent 全程使用 OpenAI 风格的 list[dict]（run_agent.py / agent/conversation_loop.py），
三种 API 模式在发请求前各自把这份内部消息转换成自己的 wire 格式（第 8 章）。
"""
from __future__ import annotations

import json
from typing import Any, Iterable

ROLES = ("system", "user", "assistant", "tool")


# ── 构造器 ────────────────────────────────────────────────────────────────
def system(text: str) -> dict[str, Any]:
    return {"role": "system", "content": text}


def user(text: str) -> dict[str, Any]:
    return {"role": "user", "content": text}


def tool_call(call_id: str, name: str, arguments: dict[str, Any] | str) -> dict[str, Any]:
    args = arguments if isinstance(arguments, str) else json.dumps(arguments, ensure_ascii=False, sort_keys=True)
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": args}}


def assistant(
    text: str | None = None,
    tool_calls: list[dict[str, Any]] | None = None,
    reasoning: str | None = None,
) -> dict[str, Any]:
    msg: dict[str, Any] = {"role": "assistant", "content": text or ""}
    if tool_calls:
        msg["tool_calls"] = tool_calls
    if reasoning:
        # 推理内容单独放在 reasoning 字段，回放时按 provider 策略决定是否上送（第 8 章）
        msg["reasoning"] = reasoning
    return msg


def tool_result(call_id: str, name: str, content: str) -> dict[str, Any]:
    return {"role": "tool", "tool_call_id": call_id, "name": name, "content": content}


# ── 只读辅助 ──────────────────────────────────────────────────────────────
def content_text(msg: dict[str, Any]) -> str:
    value = msg.get("content")
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):  # 兼容 blocks 形态
        return "".join(p.get("text", "") for p in value if isinstance(p, dict))
    return str(value)


def assistant_texts(messages: Iterable[dict[str, Any]]) -> list[str]:
    return [content_text(m) for m in messages if m.get("role") == "assistant" and content_text(m)]


def estimate_tokens(messages: list[dict[str, Any]]) -> int:
    """粗略 token 估算：2.75 字符/token（与真实 config_defaults.py 注释同一口径）。"""
    chars = 0
    for m in messages:
        chars += len(content_text(m))
        chars += len(m.get("reasoning") or "")
        for tc in m.get("tool_calls") or []:
            chars += len(tc["function"]["name"]) + len(tc["function"]["arguments"])
    return int(chars / 2.75) + 4 * len(messages)


# ── 严格角色交替校验（prelude_message_alternation）───────────────────────
def validate_alternation(messages: list[dict[str, Any]]) -> list[str]:
    """返回违反严格交替规则的错误列表；空列表表示合法。

    规则（来自内部统一消息格式的约束）：
      R1 首条若是 system，只能出现一次且在最前；
      R2 assistant 之后只能接 tool（若它带 tool_calls）或 user（若它是纯文本答复）；
      R3 一条 assistant 的每个 tool_call 都必须被紧随其后的 tool 消息逐条应答，顺序一致；
      R4 不允许出现没有对应 tool_call 的 tool 消息；
      R5 不允许连续两条 user，也不允许连续两条纯文本 assistant；
      R6 最后一条必须是 assistant 的纯文本答复（才是一次完整回合）。
    """
    errors: list[str] = []
    n = len(messages)
    if n == 0:
        return ["messages 为空"]
    if messages[0].get("role") == "system":
        for i in range(1, n):
            if messages[i].get("role") == "system":
                errors.append(f"[{i}] R1 重复的 system 消息")
    elif any(m.get("role") == "system" for m in messages):
        errors.append("[0] R1 system 消息必须位于最前")

    pending: list[str] = []  # 尚未被应答的 tool_call id 队列
    prev_role: str | None = None
    for i, m in enumerate(messages):
        role = m.get("role")
        if role not in ROLES:
            errors.append(f"[{i}] 未知角色 {role!r}")
            continue
        if pending and role != "tool":
            errors.append(f"[{i}] R3 上一条 assistant 的 tool_calls 未应答完（缺 {pending}）")
            pending = []
        if role == "tool":
            cid = m.get("tool_call_id")
            if not pending:
                errors.append(f"[{i}] R4 孤立的 tool 消息（tool_call_id={cid!r}）")
            elif cid != pending[0]:
                errors.append(f"[{i}] R3 tool 消息顺序或 id 不匹配：期望 {pending[0]!r}，得到 {cid!r}")
                if cid in pending:
                    pending.remove(cid)
                continue
            else:
                pending.pop(0)
            prev_role = "tool"
            continue
        if role == "assistant":
            tcs = m.get("tool_calls") or []
            if tcs and not content_text(m):
                pass  # 纯工具调用
            if prev_role == "assistant" and not pending:
                errors.append(f"[{i}] R5 连续两条 assistant（前一条已是纯文本答复）")
            if prev_role == "tool" and not tcs:
                # tool 之后只允许 assistant（可以是纯文本），合法
                pass
            pending = [tc.get("id") for tc in tcs]
            if any(cid is None for cid in pending):
                errors.append(f"[{i}] tool_call 缺少 id")
        elif role == "user":
            if prev_role == "user":
                errors.append(f"[{i}] R5 连续两条 user")
            prev_role = "user"
            continue
        prev_role = role

    if pending:
        errors.append(f"R3 结尾仍有未应答的 tool_calls：{pending}")
    if messages[-1].get("role") != "assistant" or messages[-1].get("tool_calls"):
        errors.append("R6 最后一条必须是 assistant 的纯文本答复")
    return errors


def check_pairing(messages: list[dict[str, Any]]) -> bool:
    return not validate_alternation(messages)


def tool_pairs(messages: list[dict[str, Any]]) -> list[tuple[int, int]]:
    """返回每个 (assistant tool_calls 下标, 最后一个对应 tool 下标) 的闭区间，压缩边界不能切进去。"""
    spans: list[tuple[int, int]] = []
    i = 0
    n = len(messages)
    while i < n:
        m = messages[i]
        if m.get("role") == "assistant" and m.get("tool_calls"):
            j = i + 1
            while j < n and messages[j].get("role") == "tool":
                j += 1
            spans.append((i, j - 1))
            i = j
        else:
            i += 1
    return spans