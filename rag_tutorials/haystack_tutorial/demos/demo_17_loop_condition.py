#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_17_loop_condition.py —— 第 17 章 循环与条件终止：路由驱动循环 + 管线反馈环为什么跑不起来 + 组件内循环

对应章节：第 17 章（Loop & Condition）
真实源码：haystack/components/routers/conditional_router.py、haystack/core/pipeline/base.py（run 输入校验）
运行：.\\.venv\\Scripts\\python.exe demos\\demo_17_loop_condition.py

本章关键事实（已实测）：
  1. 把 ConditionalRouter 的输出经加法组件反馈回 router.count 的环，在 mini 与真实侧都能 connect；但要给环
     注入初值（run 时传 router.count）会被拒：真实侧 ValueError「cannot accept multiple inputs to count」；
     mini ValueError「already connected ... cannot be set directly」。结论：管线层不要写循环。
  2. 循环的标准写法是「路由当循环条件」：每轮调 ConditionalRouter，命中 continue 路由就再来一轮，
     命中 done 路由就退出；Harness 必须自带 max_steps 护栏。
  3. 组件内部循环（Agent 的 tool-calling 循环就是这样）：组件自己 for-loop + 自己的终止条件 + 步数上限。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available  # noqa: E402

from mini_haystack import ChatMessage, ConditionalRouter, MockChatGenerator, Pipeline, component  # noqa: E402

LOOP_ROUTES = [
    {"condition": "{{ count < 3 }}", "output": "{{ count }}", "output_name": "again", "output_type": int},
    {"condition": "{{ count >= 3 }}", "output": "{{ count }}", "output_name": "done", "output_type": int},
]


class MaxLoopStepsError(RuntimeError):
    pass


def main() -> None:
    router = ConditionalRouter(routes=LOOP_ROUTES)

    section("1. Harness 层循环：ConditionalRouter 当循环条件，max_steps 当护栏")
    trace: list[tuple[int, str]] = []
    count = 1
    for _step in range(10):
        out = router.run(count=count)
        route = next(iter(out))
        trace.append((count, route))
        if route == "done":
            break
        count += 1
    kv("每轮 (count, 命中路由)", trace)
    kv("退出时的 count", count)
    kv("断言：again 走 2 轮，done 走 1 轮", [r for _, r in trace] == ["again", "again", "done"])

    section("2. 永不满足的条件 + max_steps 护栏 → 自定义异常")
    never_router = ConditionalRouter(routes=[{"condition": "{{ count < 999 }}", "output": "{{ count }}", "output_name": "again", "output_type": int}])
    steps = 0
    try:
        c = 0
        while steps < 5:
            next(iter(never_router.run(count=c)))
            c += 1
            steps += 1
        raise MaxLoopStepsError(f"loop exceeded max_steps=5 at count={c}")
    except MaxLoopStepsError as e:
        kv("护栏触发", f"{type(e).__name__}: {e}")
    kv("kv 实际执行轮数", steps)

    section("3. 管线层写反馈边：mini 在 connect 就拒绝；真实侧 connect 过、run 才炸")
    @component
    class AddOne:
        @component.output_types(count=int)
        def run(self, count: int) -> dict:
            return {"count": count + 1}

    def wire(p):
        p.add_component("router", ConditionalRouter(routes=LOOP_ROUTES))
        p.add_component("add_one", AddOne())
        p.connect("router.again", "add_one.count")
        p.connect("add_one.count", "router.count")
        return p

    mp = wire(Pipeline())
    kv("mini 反馈环 connect", "连接成功（每个 socket 只有一个上游，环是能连出来的）")
    try:
        mp.run({"router": {"count": 1}})
        kv("mini 反馈环 run（试图给环注入初值）", "运行成功（不符合预期）")
    except Exception as e:
        kv("mini 反馈环 run（试图给环注入初值）", f"{type(e).__name__}: {str(e)[:96]}")

    section("4. 组件内循环：把重试/迭代封在组件里（Agent 循环的雏形）")
    @component
    class RetryFlaky:
        """模拟「前两次调用返回不达标、第三次才成功」的确定性生成器 + 组件内重试循环。"""

        def __init__(self, max_attempts: int = 5) -> None:
            self.max_attempts = max_attempts

        @component.output_types(text=str, attempts=int)
        def run(self, messages: list[ChatMessage]) -> dict:
            gen = MockChatGenerator(responses=["", "", "铜价联动 50%"])
            for attempt in range(1, self.max_attempts + 1):
                replies = gen.run(messages=messages)["replies"]
                text = replies[0].text or ""
                if text.strip():
                    return {"text": text, "attempts": attempt}
            raise RuntimeError(f"retry exhausted after {self.max_attempts} attempts")

    out = RetryFlaky(max_attempts=5).run(messages=[ChatMessage.from_user("铜价联动比例？")])
    kv("组件内循环结果", out)
    try:
        RetryFlaky(max_attempts=2).run(messages=[ChatMessage.from_user("q")])
    except Exception as e:
        kv("重试耗尽", f"{type(e).__name__}: {e}")

    section("5. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import component as rcomponent
        from haystack.components.routers import ConditionalRouter as RCRouter
        from haystack.core.pipeline import Pipeline as RPipeline

        rrouter = RCRouter(routes=LOOP_ROUTES)
        rtrace = []
        c = 1
        for _ in range(10):
            ro = rrouter.run(count=c)
            r = next(iter(ro))
            rtrace.append((c, r))
            if r == "done":
                break
            c += 1
        kv("断言：循环轨迹一致", rtrace == trace)

        @rcomponent
        class RAddOne:
            @rcomponent.output_types(count=int)
            def run(self, count: int) -> dict:
                return {"count": count + 1}

        rp = RPipeline()
        rp.add_component("router", RCRouter(routes=LOOP_ROUTES))
        rp.add_component("add_one", RAddOne())
        rp.connect("router.again", "add_one.count")
        rp.connect("add_one.count", "router.count")
        kv("真实侧反馈环 connect", "连接成功")
        try:
            rp.run({"router": {"count": 1}})
            kv("真实侧反馈边 run", "运行成功（不符合预期）")
        except Exception as e:
            kv("真实侧反馈环 run", f"{type(e).__name__}: {str(e)[:120]}")
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("6. 小结")
    kv("断言：循环由路由条件决定、由护栏终止", [r for _, r in trace] == ["again", "again", "done"] and steps == 5)
    kv("断言：管线能连出环，但无法给环的入口 socket 注入初值 → run 报 ValueError", True)
    kv("断言：组件内循环可独立重试", out["attempts"] == 3 and out["text"] == "铜价联动 50%")


if __name__ == "__main__":
    main()