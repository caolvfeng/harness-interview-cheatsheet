# -*- coding: utf-8 -*-
"""mini_ragflow.errors —— RAGFlow 异常族。

真实侧异常定义散落在 Go 服务 `internal/handler`、`internal/service` 的错误类型与
`internal/common/error.go` 一类位置；mini 按「可被 ``except RagFlowError`` 统一捕获」
设计，根异常带稳定的 ``code`` 字段，便于讲义与测试断言错误类别。
"""


class RagFlowError(Exception):
    """所有 mini_ragflow 异常的根。

    Attributes:
        message: 人类可读错误文案（契约固定文案，见 PROJECT_SPEC 第 4 节）。
        code: 机器可读错误码，默认取子类名小写下划线形式。
    """

    code: str = "ragflow_error"

    def __init__(self, message: str = "", code: str = "") -> None:
        super().__init__(message)
        self.message = message
        if code:
            self.code = code

    def __str__(self) -> str:
        return self.message


class ValidationError(RagFlowError):
    """入参取值非法（未知方法、缺键、类型不符等）。"""

    code = "validation_error"


class NotFoundError(RagFlowError):
    """资源不存在（知识库、文档、任务、会话、工具等）。"""

    code = "not_found"


class PermissionDeniedError(RagFlowError):
    """跨租户访问或 scope 不足。"""

    code = "permission_denied"


class TaskStateError(RagFlowError):
    """任务状态机非法转换（如对已完成任务再次 complete）。"""

    code = "task_state_error"


class ParseError(RagFlowError):
    """DeepDoc 解析 / 分块阶段失败。"""

    code = "parse_error"


class RetrievalError(RagFlowError):
    """检索引擎模式、过滤字段或召回过程非法。"""

    code = "retrieval_error"


class SecurityError(RagFlowError):
    """上传校验、注入扫描、SSRF 等安全拦截。"""

    code = "security_error"


class WorkflowError(RagFlowError):
    """Canvas 工作流 DSL 校验或运行期错误。"""

    code = "workflow_error"


class ConfigError(RagFlowError):
    """模型 / 组件 / 配置注册与解析错误。"""

    code = "config_error"
