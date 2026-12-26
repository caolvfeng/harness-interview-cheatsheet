# -*- coding: utf-8 -*-
"""第 16 章 角色化 LLM：EXTRACT / QUERY / KEYWORDS / VLM 分开配置与路由。

演示机制（mini_lightrag）
-------------------------
- ``LLMRole`` 枚举值与角色路由：``RoleLLM.routes`` 各角色调用计数、``model_routes``
  模型标签、``token_usage`` 汇总、``summary()`` 快照；
- ``ScriptedLLM`` 脚本队列耗尽后返回空串（不抛异常），``remaining`` 暴露各角色剩余条数；
- 真实侧角色键 / env 前缀口径对照。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73）
------------------------------------------------------
- 角色分组注册表：``lightrag/llm_roles.py``（注册键小写 ``extract/keyword/query/vlm``）；
- 角色配置回落：``lightrag/lightrag.py``（未配置的角色回落基础 ``llm_model_func``）；
- env 前缀大写：``EXTRACT/KEYWORD/QUERY/VLM`` 对应环境变量分组。

口径边界
--------
mini 枚举值写作 ``keywords``（复数），真实侧注册键为 ``keyword``（单数）；脚本 LLM 不联网，
token 为教学估算。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import build_engine, kv, section
from mini_lightrag import LLMRole, MODEL_ROUTES, ROLE_NAMES, RoleLLM, ScriptedLLM, QueryParam


def main() -> None:
    print(section("16.1 角色枚举与默认路由表"))
    print(kv("role_values", [r.value for r in LLMRole]))
    print(kv("role_names", dict(sorted(ROLE_NAMES.items()))))
    print(kv("model_routes", dict(sorted(MODEL_ROUTES.items()))))

    print(section("16.2 一次导入 + 查询后的路由计数与用量"))
    engine, _ = build_engine()
    engine.query("冷链专线与调度系统", QueryParam(mode="mix", top_k=10))
    summary = engine.llm.summary()
    print(kv("summary", summary))
    print(kv("routes", dict(sorted(engine.llm.routes.items()))))
    print(kv("token_usage", engine.llm.token_usage))

    print(section("16.3 ScriptedLLM 队列耗尽：空串与剩余条数"))
    backend = ScriptedLLM({LLMRole.QUERY: ["第一条脚本回答"]})
    first = backend.complete(LLMRole.QUERY, "提示词一")
    second = backend.complete(LLMRole.QUERY, "提示词二")
    print(kv("first_response", first))
    print(kv("second_response", second))
    print(kv("remaining", backend.remaining))
    print(kv("calls", backend.token_usage["calls"]))

    print(section("16.4 真实侧口径（只读锚点，未运行真实模型）"))
    print(kv("real_role_keys", ["extract", "keyword", "query", "vlm"]))
    print(kv("real_env_prefixes", ["EXTRACT", "KEYWORD", "QUERY", "VLM"]))
    print(kv("fallback", "未配置角色回落基础 llm_model_func；mini 未配置角色为空脚本 ScriptedLLM，返回空串并记账"))


if __name__ == "__main__":
    main()
