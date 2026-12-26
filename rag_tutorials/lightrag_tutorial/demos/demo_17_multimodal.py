# -*- coding: utf-8 -*-
"""第 17 章 多模态：MinerU/Docling 产物结构的 mini 镜像与图片 / 表格角色分流。

演示机制（mini_lightrag）
-------------------------
- 自造一份 sidecar 条目列表（drawing / table / formula / text），按真实侧分工分流：
  ``drawing`` → VLM 角色，``table`` / ``formula`` → EXTRACT 角色，``text`` 不调多模态角色；
- 统计各角色调用次数；VLM 脚本为空（对应 ``VLM_PROCESS_ENABLE=False``）时给出
  “跳过并记 warning（教学模拟）”的对照。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73）
------------------------------------------------------
- 角色分流：``lightrag/pipeline.py``（drawing 走 vlm，表格 / 公式走 extract）；
- 开关：``lightrag/lightrag.py``（``VLM_PROCESS_ENABLE`` 默认 False，关闭时逐条记 warning
  跳过、不调 VLM）；
- 解析适配器：``lightrag/parser/external/mineru/parser.py``、``lightrag/parser/external/docling/parser.py``；
- 多模态提示：``lightrag/prompt_multimodal.py``；sidecar 产物结构见 ``lightrag/sidecar/``。

口径边界
--------
mini 不实现文档解析与真实图片描述；MinerU / Docling 只是解析器引擎，产出 sidecar JSON，
不等于 VLM 直接生成图描述。
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import kv, section
from mini_lightrag import LLMRole, RoleLLM, ScriptedLLM

EMPTY_EXTRACT = json.dumps({"entities": [], "relations": []}, ensure_ascii=False)

SIDECAR = [
    {"item_id": "img-01", "type": "drawing", "text": "冷链网络拓扑图"},
    {"item_id": "tbl-01", "type": "table", "text": "线路温控参数表"},
    {"item_id": "formula-01", "type": "formula", "text": "温控偏差计算公式"},
    {"item_id": "img-02", "type": "drawing", "text": "分拣线布局图"},
    {"item_id": "txt-01", "type": "text", "text": "普通正文片段，不进入多模态分流"},
]

DRAWING_ROLE = LLMRole.VLM
STRUCTURE_ROLE = LLMRole.EXTRACT


def _route(item: dict) -> str | None:
    if item["type"] == "drawing":
        return LLMRole.VLM.value
    if item["type"] in ("table", "formula"):
        return LLMRole.EXTRACT.value
    return None


def main() -> None:
    print(section("17.1 sidecar 条目与角色分流（VLM 已配置脚本）"))
    llm = RoleLLM(
        extract=ScriptedLLM({LLMRole.EXTRACT: [EMPTY_EXTRACT] * 10}),
        keywords=ScriptedLLM({LLMRole.KEYWORDS: [""]}),
        query=ScriptedLLM({LLMRole.QUERY: [""]}),
        vlm=ScriptedLLM({LLMRole.VLM: ["图：冷链网络拓扑示意图", "图：分拣线布局示意图"]}),
    )
    print(kv("sidecar_items", len(SIDECAR)))
    print(kv("type_counts", dict(sorted(Counter(i["type"] for i in SIDECAR).items()))))
    print(kv("drawing_role", DRAWING_ROLE.value))
    print(kv("structure_role", STRUCTURE_ROLE.value))
    routing = []
    for item in SIDECAR:
        role = _route(item)
        if role is None:
            routing.append({"item": item["item_id"], "type": item["type"], "role": None, "action": "text-skip"})
            continue
        response = llm.complete(role, f"处理 {item['type']}: {item['text']}")
        routing.append({"item": item["item_id"], "type": item["type"], "role": role, "action": "called", "response": response})
    print(kv("routing", routing))
    print(kv("routes", dict(sorted(llm.routes.items()))))

    print(section("17.2 VLM 关闭对照：空脚本跳过并记 warning（教学模拟）"))
    disabled = RoleLLM(
        extract=ScriptedLLM({LLMRole.EXTRACT: [EMPTY_EXTRACT] * 10}),
        keywords=ScriptedLLM({LLMRole.KEYWORDS: [""]}),
        query=ScriptedLLM({LLMRole.QUERY: [""]}),
        vlm=ScriptedLLM({LLMRole.VLM: []}),
    )
    warnings = []
    skipped = 0
    for item in SIDECAR:
        if item["type"] != "drawing":
            continue
        response = disabled.complete(LLMRole.VLM, f"处理 {item['type']}: {item['text']}")
        if not response.strip():
            skipped += 1
            warnings.append(f"warning: VLM_PROCESS_ENABLE=false, skip {item['item_id']}")
    print(kv("skipped_drawings", skipped))
    print(kv("disabled_vlm_calls", disabled.routes["vlm"]))
    print(kv("warnings", warnings))
    print(kv("vlm_remaining", disabled.backend(LLMRole.VLM).remaining))

    print(section("17.3 真实侧口径（只读锚点，未运行真实模型）"))
    print(kv("real_vlm_process_enable_default", False))
    print(kv("real_split", "drawing→vlm；table/formula→extract；MinerU/Docling 只产出 sidecar JSON"))
    print(kv("parser_role", "MinerU/Docling 是文档解析器引擎，产出 sidecar JSON，不等于 VLM 生成图描述"))
    print(kv("note", "VLM 关闭时逐条记 warning 跳过、不调 VLM；mini 用空脚本 + 教学 warning 模拟该分支"))


if __name__ == "__main__":
    main()
