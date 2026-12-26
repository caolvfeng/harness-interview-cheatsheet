# -*- coding: utf-8 -*-
"""第 14 章 LLM 适配与生成：ScriptedModel 命中/兜底、calls/seen、chat 与 stream、自定义适配器、prompt 模板。

演示 ``ScriptedModel`` 规则命中与 default 兜底、``calls`` 计数与 ``seen`` 消息记录；
``stream`` 拼接等于 ``chat`` 结果；自定义 ``LLMAdapter`` 子类实现 chat；
``render_prompt`` 填充 ``PROMPT_TEMPLATES["qa_ragflow"]``；缺键抛 ``ValidationError``。

真实锚点：internal/service/chat_completion.go: completionWriter（commit 229eb4dc）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S  # noqa: E402
from mini_ragflow import (  # noqa: E402
    LLMAdapter,
    PROMPT_TEMPLATES,
    ScriptedModel,
    ValidationError,
    render_prompt,
)


class EchoAdapter(LLMAdapter):
    """自定义适配器：把最后一条 user 消息原样回显（模拟生产侧的厂商驱动）。"""

    def chat(self, messages: list[dict]) -> str:
        return "ECHO:" + messages[-1]["content"]


def main() -> None:
    # ── 1. 规则命中与兜底 ───────────────────────────────────────────────
    print(S.section("ScriptedModel 命中与兜底"))
    model = ScriptedModel(rules=[("线束", "线束答案 [ID:0]")], default="兜底答复")
    hit = model.chat([{"role": "user", "content": "线束选型怎么看"}])
    print(S.kv("hit_reply", hit))
    miss = model.chat([{"role": "user", "content": " unrelated xyz 无关问题"}])
    print(S.kv("miss_reply", miss))

    print(S.section("calls / seen 记录"))
    print(S.kv("calls", model.calls))
    print(S.kv("seen", model.seen))

    # ── 2. stream 拼接 == chat 结果 ─────────────────────────────────────
    print(S.section("stream 拼接"))
    stream_text = "".join(model.stream([{"role": "user", "content": "线束报价"}]))
    print(S.kv("stream", stream_text))
    print(S.kv("stream_equal_rule_reply", stream_text == "线束答案 [ID:0]"))
    print(S.kv("calls_after_stream", model.calls))

    # ── 3. 自定义 LLMAdapter 子类 ─────────────────────────────────────
    print(S.section("自定义适配器"))
    echo = EchoAdapter()
    print(S.kv("custom_chat", echo.chat([{"role": "user", "content": "hi"}])))
    print(S.kv("custom_stream", "".join(echo.stream([{"role": "user", "content": "hi"}], chunk_size=3))))

    # ── 4. prompt 模板填充 ─────────────────────────────────────────────
    print(S.section("render_prompt qa_ragflow"))
    prompt = render_prompt(PROMPT_TEMPLATES["qa_ragflow"], context="已知分块内容", question="成本怎么算")
    print(S.kv("prompt", prompt))
    print(S.kv("has_context", "已知分块内容" in prompt))
    print(S.kv("has_question", "成本怎么算" in prompt))

    # ── 5. 缺键抛 ValidationError ───────────────────────────────────────
    print(S.section("缺键校验"))
    try:
        render_prompt("背景: {context} 问题: {question}", context="只有背景")
    except ValidationError as exc:
        print(S.kv("error_code", exc.code))
        print(S.kv("error_message", str(exc)))


if __name__ == "__main__":
    main()
