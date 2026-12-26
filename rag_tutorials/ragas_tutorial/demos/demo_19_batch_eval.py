# -*- coding: utf-8 -*-
"""demo_19_batch_eval —— 第 19 章：批量评估（RunConfig、分批、失败降级、重试、超时、缓存）。

展示什么
--------
1. ``RunConfig`` 默认值：timeout=180 / max_retries=10 / max_wait=60 / max_workers=16 / seed=42；
2. ``batch_size=2`` 与 ``batch_size=None`` 的 aggregate 结果一致；
3. ``raise_exceptions=False`` vs ``True``：缺列在跑前抛 ``MissingColumnError``；执行器层
   正常 job + 抛异常 job，False 记 NaN、True 上抛 ``MetricExecutionError``；
4. 重试：前 2 次抛错第 3 次成功的计数器 job，打印最终值与调用次数；
5. 超时：``RunConfig(timeout=0)`` 确定性触发超时降级；
6. 缓存：``InMemoryCache`` + ``cacher`` 二次调用命中；``FileCache`` 落盘后读回；``clear()``。

对应讲义：第 19 章 §三 RunConfig / §四 分批并发 / §五 失败与重试 / §六 超时 / §七 缓存。
真实锚点：``src/ragas/evaluation.py``、``src/ragas/executor.py``、``src/ragas/run_config.py``、
``src/ragas/cache.py``；mini 不联网、不引入 tenacity / diskcache 第三方依赖。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "demos"))
sys.path.insert(0, str(ROOT))

from _support import fresh_dir, kv, make_dataset, section  # noqa: E402
from mini_ragas import (  # noqa: E402
    Executor,
    FileCache,
    InMemoryCache,
    MetricExecutionError,
    MissingColumnError,
    RunConfig,
    cacher,
    evaluate,
)


def main() -> None:
    print("demo_19_batch_eval — 批量评估：配置、分批、失败降级、重试、超时、缓存")

    print(section("1. RunConfig 默认值（对齐真实侧 run_config.py）"))
    cfg = RunConfig()
    print(kv("defaults", {
        "timeout": cfg.timeout,
        "max_retries": cfg.max_retries,
        "max_wait": cfg.max_wait,
        "max_workers": cfg.max_workers,
        "seed": cfg.seed,
    }))

    print(section("2. 分批大小：batch_size=2 与 None 结果一致"))
    dataset = make_dataset()
    batched = evaluate(dataset, metrics=["faithfulness", "context_recall"], batch_size=2)
    full = evaluate(dataset, metrics=["faithfulness", "context_recall"], batch_size=None)
    agg_b = {k: round(v, 6) for k, v in sorted(batched.aggregate().items())}
    agg_f = {k: round(v, 6) for k, v in sorted(full.aggregate().items())}
    print(kv("aggregate_batch2", agg_b))
    print(kv("aggregate_none", agg_f))
    print(kv("aggregates_equal", agg_b == agg_f))

    print(section("3. raise_exceptions：缺列校验在跑前；执行器失败降级"))
    bad_row = [{"user_input": "q", "retrieved_contexts": ["c"], "response": "r"}]
    try:
        evaluate(bad_row, metrics=["context_recall"])
    except MissingColumnError as exc:
        print(kv("missing_column_error", f"{type(exc).__name__}: {exc}"))

    def normal_job() -> int:
        return 7

    def raising_job() -> None:
        raise RuntimeError("boom")

    degraded = Executor(raise_exceptions=False).run([normal_job, raising_job])
    print(kv("degraded_results", [degraded[0], "nan" if degraded[1] != degraded[1] else degraded[1]]))
    try:
        Executor(run_config=RunConfig(max_retries=0), raise_exceptions=True).run([raising_job])
    except MetricExecutionError as exc:
        print(kv("raise_on_exception", f"{type(exc).__name__}: {exc}"))

    print(section("4. 重试：前 2 次失败、第 3 次成功"))
    calls = {"n": 0}

    def flaky_job() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise ValueError("temporary failure")
        return "ok"

    retried = Executor(run_config=RunConfig(max_retries=3), raise_exceptions=False).run([flaky_job])
    print(kv("retry_value", retried[0]))
    print(kv("call_count", calls["n"]))

    print(section("5. 超时：timeout=0 确定性触发超时降级"))
    timed_out = Executor(run_config=RunConfig(timeout=0, max_retries=0),
                         raise_exceptions=False).run([normal_job])
    print(kv("timeout_degraded", "nan" if timed_out[0] != timed_out[0] else timed_out[0]))
    try:
        Executor(run_config=RunConfig(timeout=0, max_retries=0),
                 raise_exceptions=True).run([normal_job])
    except MetricExecutionError as exc:
        print(kv("timeout_error", f"{type(exc).__name__}: {exc}; cause={type(exc.__cause__).__name__}"))

    print(section("6. 缓存：内存缓存命中与文件缓存落盘"))
    memory = InMemoryCache()
    memo_count = {"n": 0}

    @cacher(memory)
    def expensive(a: int, b: int) -> int:
        memo_count["n"] += 1
        return a + b

    expensive(1, 2)
    expensive(1, 2)
    print(kv("inmemory_calls", memo_count["n"]))
    print(kv("inmemory_len", len(memory)))

    cache_dir = fresh_dir("demo_19")
    file_cache = FileCache(str(cache_dir / "cache.json"))

    @cacher(file_cache)
    def file_expensive(a: int, b: int) -> int:
        return a * b

    file_expensive(3, 4)
    reloaded = FileCache(str(cache_dir / "cache.json"))
    print(kv("filecache_len", len(reloaded)))
    memory.clear()
    print(kv("inmemory_len_after_clear", len(memory)))

    print(section("结论"))
    print("- RunConfig 默认 180s 超时 / 10 次重试 / 60s 退避上限 / 16 并发 / 种子 42。")
    print("- raise_exceptions=False 时失败 job 记 NaN 且不中断整批；True 时重试耗尽上抛 MetricExecutionError。")
    print("- 缓存键由函数限定名与参数规范化表示哈希生成；FileCache 落盘单 JSON，无 TTL / 过期淘汰。")


if __name__ == "__main__":
    main()
