"""异步执行器：并发限流、重试退避、超时与失败降级。

真实源码锚点
------------
- 真实侧 ``src/ragas/executor.py``（``Executor``，jobs / raise_exceptions /
  batch_size）与 ``src/ragas/run_config.py#L46-L60``（``RunConfig``：timeout=180、
  max_retries=10、max_wait=60、max_workers=16、seed=42）；并发信号量见
  ``async_utils.py#L58-L96``。

mini 简化点
-----------
- 用 ``asyncio.Semaphore`` 限流；重试为指数退避口径但使用虚拟时钟（不真
  sleep，保证 demo 快）；超时经 ``asyncio.wait_for``；失败且
  ``raise_exceptions=False`` 时该 job 记 ``float('nan')``，结果顺序与输入一致。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, List, Optional, Sequence, Tuple

from . import config
from .errors import EvaluatorTimeoutError, MetricExecutionError, ValidationError
from .utils import is_nan


@dataclass
class RunConfig:
    """执行配置（对齐真实侧 ``ragas.run_config.RunConfig`` 默认值）。

    Attributes:
        timeout: 单条任务超时秒数，默认 180。
        max_retries: 最大重试次数，默认 10。
        max_wait: 退避上限秒数，默认 60。
        max_workers: 并发 worker 数，默认 16。
        seed: 随机种子，默认 42（mini 退避抖动由该种子派生）。
        exception_types: 可重试的异常类型元组。
        log_tenacity: 是否记录重试日志（mini 仅记账，不打日志）。
    """

    timeout: int = config.DEFAULT_TIMEOUT
    max_retries: int = config.DEFAULT_MAX_RETRIES
    max_wait: int = config.DEFAULT_MAX_WAIT
    max_workers: int = config.DEFAULT_MAX_WORKERS
    seed: int = config.DEFAULT_SEED
    exception_types: Tuple[type, ...] = (Exception,)
    log_tenacity: bool = False

    def __post_init__(self) -> None:
        if self.max_workers <= 0:
            raise ValidationError("max_workers must be positive")
        if self.max_retries < 0:
            raise ValidationError("max_retries must be non-negative")


class Executor:
    """异步并发执行器：提交零参 job 列表，返回同序结果。

    Args:
        run_config: 执行配置；缺省 ``RunConfig()``。
        raise_exceptions: 失败是否上抛；默认 ``False``（与 evaluate 口径一致）。
        show_progress: 是否累计完成计数（mini 不渲染进度条，仅记账）。
        batch_size: 分批大小；缺省 ``None`` 表示单批全量并发。
    """

    def __init__(
        self,
        run_config: Optional[RunConfig] = None,
        raise_exceptions: bool = False,
        show_progress: bool = True,
        batch_size: Optional[int] = None,
    ) -> None:
        self.run_config = run_config or RunConfig()
        self.raise_exceptions = raise_exceptions
        self.show_progress = show_progress
        self.batch_size = batch_size
        self.completed = 0

    # -- 单条 job -------------------------------------------------------------

    def _backoff_seconds(self, attempt: int) -> float:
        """虚拟退避秒数（指数 capped at max_wait；mini 不真 sleep）。"""
        raw = min(self.run_config.max_wait, 2 ** attempt)
        return float(raw)

    async def _run_one(self, func: Callable[[], Any]) -> Any:
        """带重试 / 超时执行单条 job；失败按 ``raise_exceptions`` 口径处理。"""
        attempt = 0
        last_error: Optional[BaseException] = None
        while attempt <= self.run_config.max_retries:
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(func), timeout=self.run_config.timeout
                )
            except asyncio.TimeoutError as exc:
                last_error = EvaluatorTimeoutError(
                    f"job timed out after {self.run_config.timeout}s"
                )
            except self.run_config.exception_types as exc:
                last_error = exc
            attempt += 1
            # 虚拟退避：仅计算退避时长，不阻塞事件循环（mini 确定性口径）。
            self._backoff_seconds(attempt)
        if self.raise_exceptions:
            raise MetricExecutionError(
                f"job failed after {self.run_config.max_retries} retries"
            ) from last_error
        return float("nan")

    # -- 批量调度 -------------------------------------------------------------

    async def _run_batch(self, jobs: Sequence[Callable[[], Any]]) -> List[Any]:
        semaphore = asyncio.Semaphore(self.run_config.max_workers)

        async def bound(job: Callable[[], Any]) -> Any:
            async with semaphore:
                result = await self._run_one(job)
                self.completed += 1
                return result

        return await asyncio.gather(*[bound(job) for job in jobs])

    async def arun(self, jobs: Sequence[Callable[[], Any]]) -> List[Any]:
        """异步执行 job 列表，返回同序结果。"""
        if self.batch_size is None:
            return await self._run_batch(list(jobs))
        results: List[Any] = []
        job_list = list(jobs)
        for start in range(0, len(job_list), self.batch_size):
            batch = job_list[start : start + self.batch_size]
            results.extend(await self._run_batch(batch))
        return results

    def run(self, jobs: Sequence[Callable[[], Any]]) -> List[Any]:
        """同步入口：在新事件循环中执行并返回结果。"""
        return asyncio.run(self.arun(jobs))
