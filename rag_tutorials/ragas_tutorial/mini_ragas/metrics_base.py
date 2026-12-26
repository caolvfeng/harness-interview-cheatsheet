"""指标基类体系：输出类型枚举、Metric 契约与单 / 多轮分流。

真实源码锚点
------------
- 真实侧 ``src/ragas/metrics/base.py``：``MetricOutputType``（L67-L71）、
  ``Metric``（L75-L94）、``SingleTurnMetric``（L392-L410）、
  ``MultiTurnMetric``（L516-L535）；跨类型校验见 ``validation.py#L50-L63``。

mini 简化点
-----------
- mini 只有一套基类（不照搬 legacy / collections 双轨）；``score`` 负责
  类型校验 + 必选列校验，子类只实现 ``_score``；``ascore`` 是 ``score`` 的
  asyncio 包装，不真发起远程调用。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Tuple

from .errors import MissingColumnError, ValidationError
from .result import MetricResult
from .schema import MultiTurnSample, Sample, SingleTurnSample
from .utils import camel_to_snake


class MetricOutputType(Enum):
    """指标输出类型（对应真实侧 ``MetricOutputType``）。"""

    BINARY = "binary"
    DISCRETE = "discrete"
    CONTINUOUS = "continuous"
    RANKING = "ranking"


class MetricType(Enum):
    """指标适配的样本轮次类型。"""

    SINGLE_TURN = "single_turn"
    MULTI_TURN = "multi_turn"


@dataclass
class Metric:
    """指标基类：声明指标名、必选列与输出类型，提供校验后的打分入口。

    Attributes:
        name: 指标名（snake_case；缺省由类名转换）。
        required_columns: 必选列名元组。
        output_type: 输出类型，默认 continuous。
    """

    name: str = ""

    # 下面三项是类属性式声明（不带类型注解，不进 dataclass 字段列表），
    # 子类直接覆写类属性即可，不会被基类生成的 __init__ 覆盖。
    required_columns = ()
    output_type = MetricOutputType.CONTINUOUS

    #: 适配的样本轮次（子类覆写）。
    metric_type = MetricType.SINGLE_TURN

    def __post_init__(self) -> None:
        if not self.name:
            self.name = camel_to_snake(type(self).__name__)

    # -- 校验与打分 -----------------------------------------------------------

    def _check_sample_type(self, sample: Sample) -> None:
        """校验样本轮次与指标类型匹配；不匹配抛 ``ValidationError``。"""
        if self.metric_type == MetricType.SINGLE_TURN and isinstance(
            sample, MultiTurnSample
        ):
            raise ValidationError(
                f"metric {self.name!r} expects SingleTurnSample but got "
                "MultiTurnSample"
            )
        if self.metric_type == MetricType.MULTI_TURN and isinstance(
            sample, SingleTurnSample
        ):
            raise ValidationError(
                f"metric {self.name!r} expects MultiTurnSample but got "
                "SingleTurnSample"
            )

    def _check_required_columns(self, sample: Sample) -> None:
        """校验必选列齐全；缺列抛 ``MissingColumnError``（文案含列名）。"""
        missing = [
            column
            for column in self.required_columns
            if sample.get(column) is None
        ]
        if missing:
            raise MissingColumnError(missing)

    def score(self, sample: Sample) -> MetricResult:
        """校验后打分入口：类型校验 → 列校验 → 子类 ``_score``。

        Args:
            sample: 单轮 / 多轮样本。

        Returns:
            ``MetricResult``，``name`` 回填指标名。
        """
        self._check_sample_type(sample)
        self._check_required_columns(sample)
        result = self._score(sample)
        if not result.name:
            result.name = self.name
        return result

    async def ascore(self, sample: Sample) -> MetricResult:
        """异步打分入口：``score`` 的 asyncio 包装（mini 不真并发远程调用）。"""
        return await asyncio.to_thread(self.score, sample)

    # -- 子类实现 -------------------------------------------------------------

    def _score(self, sample: Sample) -> MetricResult:
        """子类覆写：返回 ``MetricResult``（校验已在基类完成）。"""
        raise NotImplementedError


class SingleTurnMetric(Metric):
    """单轮指标基类：只适配 ``SingleTurnSample``。"""

    metric_type: MetricType = MetricType.SINGLE_TURN


class MultiTurnMetric(Metric):
    """多轮指标基类：只适配 ``MultiTurnSample``。"""

    metric_type: MetricType = MetricType.MULTI_TURN
