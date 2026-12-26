"""mini_ragas 异常层级：全部业务异常的类型与固定文案口径。

真实源码锚点
------------
- 真实侧 ``src/ragas/exceptions.py`` 定义 ``RagasException`` 基类与各业务子类；
  列缺失 / 样本类型不匹配在 ``src/ragas/validation.py`` 中抛 ``ValueError`` 口径；
  执行器超时、重试耗尽在 ``src/ragas/executor.py`` / ``src/ragas/run_config.py``
  链路包装后上抛。

mini 简化点
-----------
- 零第三方依赖：不引入 pydantic 校验链与异常 cause 包装，全部为 Python 内置
  ``Exception`` 子类；每个异常携带机器可读 ``code`` 与固定文案模板，快照与
  测试按文案逐字断言，运行时只在占位符处插值，不改变模板措辞。
- 与真实侧口径对齐：缺列异常文案必须含列名；单/多轮类型不匹配抛
  ``ValidationError``；judge 脚本耗尽抛 ``JudgeScriptExhausted``。
"""

from __future__ import annotations

from typing import Any, Dict, Optional


class RagasError(Exception):
    """所有 mini_ragas 业务异常的基类。

    对应真实侧 ``ragas.exceptions.RagasException``：携带固定文案、机器码与
    附加结构化上下文；``details`` 不参与消息拼接，便于教学回放故障快照。

    Attributes:
        message: 固定文案，可直接断言。
        code: 机器可读字符串码（如 ``validation_error``）。
        details: 附加结构化上下文（不参与消息文案）。
    """

    code: str = "ragas_error"

    def __init__(
        self, message: str, details: Optional[Dict[str, Any]] = None
    ) -> None:
        super().__init__(message)
        self.message: str = message
        self.details: Dict[str, Any] = dict(details or {})

    def __str__(self) -> str:  # pragma: no cover - 委托 message
        return self.message

    def to_dict(self) -> Dict[str, Any]:
        """序列化为错误体（``{code, message, details}``）。"""
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


class ValidationError(RagasError):
    """输入 / 配置 / 样本类型校验失败。

    对应真实侧 ``validation.py`` 的列存在性校验与单/多轮类型匹配校验：
    样本类型与指标类型不符、取值域非法、字段缺失但不可缺省等场景上抛。
    """

    code: str = "validation_error"


class MissingColumnError(ValidationError):
    """样本缺少指标声明的必选列。

    对应真实侧 ``validate_required_columns``：指标 ``required_columns`` 中
    的列在样本字典 / 样本对象上取不到时上抛；文案必须包含缺失列名，便于
    讲义与测试逐字核对。

    Attributes:
        missing: 缺失列名列表。
    """

    code: str = "missing_column_error"

    def __init__(
        self,
        missing: list[str],
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.missing: list[str] = list(missing)
        message = f"missing required columns: {', '.join(self.missing)}"
        super().__init__(message, details=details)


class MetricExecutionError(RagasError):
    """指标单条计算失败（重试耗尽后仍未成功）。

    对应真实侧执行器把指标调用异常包装上抛的分支；mini 中当
    ``raise_exceptions=True`` 时由 ``Executor`` 转换为该类型。
    """

    code: str = "metric_execution_error"


class EvaluatorTimeoutError(RagasError):
    """单条评测任务超过 ``RunConfig.timeout`` 仍未完成。

    对应真实侧 ``run_config.py`` 超时配置与 executor 的 wait_for 链路；
    mini 用虚拟时钟口径记录超时，不依赖真实墙钟休眠。
    """

    code: str = "evaluator_timeout_error"


class JudgeScriptExhausted(RagasError):
    """``ScriptedJudge`` 的脚本响应已耗尽，没有下一条可返回。

    对应真实侧 LLM 无响应 / 回环修复耗尽的分支；mini 脚本化 judge 在
    序号队列或 ``(role, key)`` 字典都取不到响应时上抛，提示补脚本或放宽
    ``raise_exceptions`` 口径。
    """

    code: str = "judge_script_exhausted"


class GateError(RagasError):
    """门禁配置 / 对比口径非法（教学补充，真实仓库无内置阈值门禁）。

    对应教程第 22 章自建 CI 门禁层：阈值方向非法、基线缺失指标等场景。
    """

    code: str = "gate_error"


class SynthesizerError(RagasError):
    """测试集合成流程失败（图谱节点不足、查询分布非法等）。

    对应真实侧 ``testset/synthesizers/`` 合成链路的上抛分支；mini 中
    图谱无可抽实体、样本数无法满足 ``testset_size`` 等场景使用。
    """

    code: str = "synthesizer_error"


class CacheKeyError(RagasError):
    """缓存键不存在或缓存后端读写失败。

    对应真实侧 ``src/ragas/cache.py`` 缓存后端的键缺失分支；mini 内存 /
    文件缓存取未命中键时上抛（``get`` 与 ``lookup`` 口径分离）。
    """

    code: str = "cache_key_error"


#: 异常类注册表：错误体还原与教程断言按类名映射。
ERROR_REGISTRY: Dict[str, type] = {
    "RagasError": RagasError,
    "ValidationError": ValidationError,
    "MissingColumnError": MissingColumnError,
    "MetricExecutionError": MetricExecutionError,
    "EvaluatorTimeoutError": EvaluatorTimeoutError,
    "JudgeScriptExhausted": JudgeScriptExhausted,
    "GateError": GateError,
    "SynthesizerError": SynthesizerError,
    "CacheKeyError": CacheKeyError,
}


def error_from_dict(payload: Dict[str, Any]) -> RagasError:
    """把错误体字典还原为异常实例（教学回放用）。

    Args:
        payload: ``{code, message, details}`` 结构；``code`` 缺省回退基类。

    Returns:
        注册表中对应异常类的实例；未知 code 回退 ``RagasError``。
    """
    name = str(payload.get("code", "ragas_error"))
    cls = ERROR_REGISTRY.get(name, RagasError)
    return cls(
        message=str(payload.get("message", "")),
        details=dict(payload.get("details") or {}),
    )
