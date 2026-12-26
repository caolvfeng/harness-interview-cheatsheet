"""mini_haystack/errors.py —— 与真实 haystack 错误类同名的教学异常族（零依赖）。

真实侧把这些异常分散在 haystack.core.errors / haystack.errors / haystack.document_stores.errors，
mini 侧集中在一个文件里。类名对齐，便于讲义里做「真实 vs mini」对照。
"""
from __future__ import annotations


class MiniHaystackError(Exception):
    """所有 mini_haystack 异常的基类（真实 haystack 没有这个共同基类）。"""


class ComponentError(MiniHaystackError):
    """组件违反契约（缺 run、输出类型不一致、重复设置等）。"""


class PipelineError(MiniHaystackError):
    """管线层错误基类。"""


class PipelineConnectError(PipelineError):
    """connect() 失败：组件不存在、端口不存在、类型不匹配、一个输入连了多个上游。"""


class PipelineRuntimeError(PipelineError):
    """run() 运行期错误：输入不完整、有未消费输入、运行后仍阻塞。"""


class PipelineMaxComponentRuns(PipelineError):
    """某个组件在环里被调度的次数超过 max_runs_per_component。"""


class SerializationError(MiniHaystackError):
    """组件 to_dict() 返回了不可序列化的值。"""


class DeserializationError(MiniHaystackError):
    """from_dict()/loads() 失败。"""


class DocumentStoreError(MiniHaystackError):
    """DocumentStore 层错误。"""


class DuplicateDocumentError(DocumentStoreError):
    """DuplicatePolicy.FAIL 下写入已存在的文档 ID。"""


class FilterError(MiniHaystackError):
    """过滤器语法非法。"""