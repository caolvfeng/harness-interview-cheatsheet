"""mini_lightrag 错误体系。

真实源码锚点
------------
- 真实 LightRAG 的异常集中在 ``lightrag/exceptions.py``（``LightRAGException``
  基类与各业务子类），API 层 ``lightrag/api/lightrag_server.py`` 再把异常映射为
  HTTP 状态码；LLM / 抽取链路的失败在 ``lightrag/operate.py`` 中被包装上抛。

mini 简化点
-----------
- 零第三方依赖：不引入异常链 / cause 包装，全部为 Python 内置 ``Exception`` 子类；
  每个异常同时携带机器可读 ``code`` 与 HTTP 风格 ``status``，供教程断言逐字匹配。
- 错误消息文案固定（见下方“固定文案速查”），快照与测试都以文案为准，运行时
  只在允许的占位符处插值，不改变模板措辞。

固定文案速查（附录 D 逐字引用，禁止改动）
------------------------------------------
- ``ValidationError("overlap must be smaller than chunk_size")``
- ``ValidationError("unknown chunk strategy: <name>")``
- ``ExtractionError("invalid extraction json: <reason>")``
- ``NotFoundError("document not found: <doc_id>")``
- ``QueryError("unknown query mode: <mode>")``
- ``ValidationError("missing prompt variable: <name>")``
- ``ConflictError("document already exists: <doc_id>")``
- ``StorageError("storage backend failure: <reason>")``
"""

from __future__ import annotations

from typing import Any, Dict, Optional


class LightRAGError(Exception):
    """所有 mini_lightrag 业务异常的基类。

    对应真实侧 ``lightrag.exceptions.LightRAGException``：携带固定文案、机器码
    与状态码；附加结构化 ``details`` 不参与消息拼接。

    Attributes:
        message: 固定文案，可直接断言。
        code: 机器可读字符串码（如 ``validation_error``）。
        status: HTTP 风格状态码。
        details: 附加结构化上下文（不参与消息文案）。
    """

    code: str = "lightrag_error"
    status: int = 500

    def __init__(
        self, message: str, details: Optional[Dict[str, Any]] = None
    ) -> None:
        super().__init__(message)
        self.message: str = message
        self.details: Dict[str, Any] = dict(details or {})

    def __str__(self) -> str:  # pragma: no cover - 委托 message
        return self.message

    def to_dict(self) -> Dict[str, Any]:
        """序列化为 API 响应体（``{code, message, status}``）。"""
        return {
            "code": self.code,
            "message": self.message,
            "status": self.status,
            "details": self.details,
        }


class ValidationError(LightRAGError):
    """输入 / 配置校验失败（HTTP 400）。

    对应真实侧 ``lightrag/query_validation.py`` 与 chunker 配置校验：参数取值
    不合法时上抛，文案固定，占位符只放取值。
    """

    code: str = "validation_error"
    status: int = 400


class NotFoundError(LightRAGError):
    """目标资源不存在（HTTP 404）。

    对应真实侧按 ``doc_id`` 检索文档状态 / 画像未命中的分支；mini 中删除、
    查询不存在文档时上抛。
    """

    code: str = "not_found"
    status: int = 404


class StorageError(LightRAGError):
    """存储后端读写失败（HTTP 500）。

    对应真实侧 KG / KV / Vector / DocStatus 四类存储后端的异常包装；mini 内存
    实现中用于键缺失、类型不符等兜底错误。
    """

    code: str = "storage_error"
    status: int = 500


class ExtractionError(LightRAGError):
    """实体关系抽取产物解析失败（HTTP 422）。

    对应真实侧 ``lightrag/operate.py`` 中 LLM 返回 JSON 解析 / 字段校验失败的
    分支；mini 在 ``parse_extraction_json`` 容错失败后上抛。
    """

    code: str = "extraction_error"
    status: int = 422


class QueryError(LightRAGError):
    """查询链路失败（HTTP 400）。

    对应真实侧查询模式、参数与上下文组装校验；mini 中未知模式、上下文为空等
    分支上抛。
    """

    code: str = "query_error"
    status: int = 400


class ConflictError(LightRAGError):
    """资源冲突（HTTP 409）。

    对应真实侧重复插入同一 ``doc_id`` 的去重 / upsert 分支；mini 默认口径为
    拒绝重复插入并上抛，详见 ``pipeline.LightRAGEngine.insert`` docstring。
    """

    code: str = "conflict"
    status: int = 409


#: 异常类注册表：``api.handle_request`` 按类名映射状态码与响应体。
ERROR_REGISTRY: Dict[str, type] = {
    "LightRAGError": LightRAGError,
    "ValidationError": ValidationError,
    "NotFoundError": NotFoundError,
    "StorageError": StorageError,
    "ExtractionError": ExtractionError,
    "QueryError": QueryError,
    "ConflictError": ConflictError,
}


def error_from_dict(payload: Dict[str, Any]) -> LightRAGError:
    """把 API 错误响应体还原为异常实例（教学用，便于回放故障快照）。"""
    name = str(payload.get("code", "lightrag_error"))
    cls = ERROR_REGISTRY.get(name, LightRAGError)
    return cls(
        message=str(payload.get("message", "")),
        details=dict(payload.get("details") or {}),
    )
