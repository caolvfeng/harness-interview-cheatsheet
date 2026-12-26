"""角色化脚本 LLM（教学镜像，不联网）。

真实源码锚点
------------
- 真实 LightRAG 在 ``lightrag/llm_roles.py`` 把 LLM 调用按角色分组：
  ``extract`` / ``query`` / ``keywords`` / ``vlm`` 可分别配置模型与参数；
  ``lightrag/llm/`` 下各 provider 提供 ``complete`` / ``achat`` 等接口，
  token 用量回写 ``pipeline_metrics``。

mini 简化点
-----------
- 不接真实模型：``ScriptedLLM`` 按角色分桶、按调用顺序出队脚本响应；
  每次调用记账 prompt / response 的估算 token，便于讲义对照成本模型。
- 全部确定性：响应顺序由脚本列表决定，不依赖随机数；脚本耗尽返回空串并
  记账，不抛异常。
"""

from __future__ import annotations

from collections import OrderedDict
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from .errors import QueryError
from .types import estimate_tokens


class LLMRole(str, Enum):
    """LLM 角色枚举，对应真实侧 ``llm_roles`` 的角色分组。"""

    EXTRACT = "extract"
    QUERY = "query"
    KEYWORDS = "keywords"
    VLM = "vlm"


#: 角色名 → 默认模型标签（对应真实侧 ``config.ini`` 中各角色模型配置）。
MODEL_ROUTES: Dict[str, str] = {
    LLMRole.EXTRACT.value: "scripted-extract-model",
    LLMRole.QUERY.value: "scripted-query-model",
    LLMRole.KEYWORDS.value: "scripted-keywords-model",
    LLMRole.VLM.value: "scripted-vlm-model",
}

#: 角色枚举值 → 枚举成员（字符串入参归一化用）。
ROLE_NAMES: Dict[str, LLMRole] = {r.value: r for r in LLMRole}


def estimate_text_tokens(text: str) -> int:
    """文本 token 估算（委托 ``types.estimate_tokens``），供 token 记账复用。"""
    return estimate_tokens(text)


def _normalize_role(role: Union[LLMRole, str]) -> LLMRole:
    """把字符串 / 枚举归一为 ``LLMRole``，未知角色抛 ``QueryError``。"""
    if isinstance(role, LLMRole):
        return role
    if role in ROLE_NAMES:
        return ROLE_NAMES[role]
    raise QueryError(f"unknown llm role: {role}")


def default_role_llm() -> RoleLLM:
    """返回空脚本的默认 ``RoleLLM``（所有角色调用返回空串，记账仍生效）。"""
    return RoleLLM()


class ScriptedLLM:
    """按脚本出队的确定性 LLM。

    机制：构造时传入脚本；``complete`` 按角色取对应队列，弹出第 N 条响应。
    脚本形态：

    - ``Dict[LLMRole, List[str]]``：按角色分桶；
    - ``List[str]``：所有角色共用一条队列；
    - ``str``：单条固定响应（重复使用）。

    Args:
        script: 响应脚本（见上）。
        model_label: 模型标签，记账与展示用。
    """

    def __init__(
        self,
        script: Optional[Union[Dict[str, List[str]], List[str], str]] = None,
        model_label: str = "scripted-model",
    ) -> None:
        self.model_label: str = model_label
        self._buckets: Dict[str, List[str]] = OrderedDict()
        self._single: Optional[str] = None

        if isinstance(script, dict):
            for role, items in script.items():
                key = _normalize_role(role).value
                self._buckets[key] = list(items)
        elif isinstance(script, list):
            self._buckets["*"] = list(script)
        elif isinstance(script, str):
            self._single = script
        self.calls: List[Dict[str, Any]] = []
        self.token_usage: Dict[str, int] = {
            "prompt_tokens": 0,
            "response_tokens": 0,
            "calls": 0,
        }

    def complete(self, role: Union[LLMRole, str], prompt: str, **kw: Any) -> str:
        """返回脚本化响应并记账。

        Args:
            role: 调用角色（``LLMRole`` 或其字符串值）。
            prompt: 输入 prompt（仅记账，不参与响应生成）。
            **kw: 预留参数（temperature 等），mini 忽略。
        """
        r = _normalize_role(role)
        response = self._next_response(r)
        prompt_tokens = estimate_text_tokens(prompt)
        response_tokens = estimate_text_tokens(response)
        self.calls.append(
            {
                "role": r.value,
                "prompt": prompt,
                "response": response,
                "prompt_tokens": prompt_tokens,
                "response_tokens": response_tokens,
                "kwargs": dict(kw),
            }
        )
        self.token_usage["prompt_tokens"] += prompt_tokens
        self.token_usage["response_tokens"] += response_tokens
        self.token_usage["calls"] += 1
        return response

    def _next_response(self, role: LLMRole) -> str:
        if self._single is not None:
            return self._single
        bucket = self._buckets.get(role.value) or self._buckets.get("*")
        if bucket is None:
            return ""
        if bucket:
            return bucket.pop(0)
        return ""

    @property
    def remaining(self) -> Dict[str, int]:
        """各角色脚本剩余条数（教学断言用）。"""
        return {k: len(v) for k, v in self._buckets.items()}


class RoleLLM:
    """四角色路由 LLM：EXTRACT / QUERY / KEYWORDS / VLM 各配一个 ``ScriptedLLM``。

    对应真实侧 ``lightrag_roles`` 分层配置：查询链路按调用角色把请求分发到
    对应模型；mini 记录每个角色的路由次数，便于讲义对照“角色分开配置”。
    """

    def __init__(
        self,
        extract: Optional[ScriptedLLM] = None,
        query: Optional[ScriptedLLM] = None,
        keywords: Optional[ScriptedLLM] = None,
        vlm: Optional[ScriptedLLM] = None,
        model_routes: Optional[Dict[str, str]] = None,
    ) -> None:
        self._backends: Dict[str, ScriptedLLM] = {
            LLMRole.EXTRACT.value: extract or ScriptedLLM(),
            LLMRole.QUERY.value: query or ScriptedLLM(),
            LLMRole.KEYWORDS.value: keywords or ScriptedLLM(),
            LLMRole.VLM.value: vlm or ScriptedLLM(),
        }
        self.model_routes: Dict[str, str] = dict(model_routes or MODEL_ROUTES)
        self.routes: Dict[str, int] = {r.value: 0 for r in LLMRole}

    def complete(self, role: Union[LLMRole, str], prompt: str, **kw: Any) -> str:
        """按角色路由到对应后端完成一次调用，并累加路由计数。"""
        r = _normalize_role(role)
        self.routes[r.value] += 1
        backend = self._backends[r.value]
        return backend.complete(r, prompt, **kw)

    def backend(self, role: Union[LLMRole, str]) -> ScriptedLLM:
        """取角色对应的后端实例（测试 / 快照直接读记账用）。"""
        return self._backends[_normalize_role(role).value]

    @property
    def token_usage(self) -> Dict[str, int]:
        """汇总四角色 token 用量。"""
        total = {"prompt_tokens": 0, "response_tokens": 0, "calls": 0}
        for backend in self._backends.values():
            for key in total:
                total[key] += backend.token_usage[key]
        return total

    def summary(self) -> Dict[str, Any]:
        """路由次数 + 用量快照（确定性顺序输出）。"""
        return {
            "routes": dict(sorted(self.routes.items())),
            "model_routes": dict(sorted(self.model_routes.items())),
            "token_usage": self.token_usage,
        }
