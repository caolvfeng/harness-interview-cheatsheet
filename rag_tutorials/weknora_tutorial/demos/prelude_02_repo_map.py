# -*- coding: utf-8 -*-
"""第零篇 0.1 WeKnora 仓库地图统计 —— 打印三语言分层的实测文件数/行数硬编码常量，
以及 mini_weknora 包自身的文件统计。真实源码只读锚点不在本机探测（Windows 端没有
``_refs/weknora``，探测会导致两端快照不一致）；所有真实侧数字均来自侦察清单
``_work/source_lines_part1/2/3.txt`` 与 ``_work/PITFALLS.md``。

真实锚点：``VERSION``、``go.mod``、``cmd/server/main.go``；commit 97f5362a（v0.9.3）。
mini 模块：mini_weknora 包目录（本地统计，确定性遍历）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
import mini_weknora

ROOT = S.ROOT
MINI_DIR = ROOT / "mini_weknora"

# commit 97f5362a 实测规模（硬编码，不运行时遍历真实源码）
REAL_STATS = {
    "go_internal": {"go_files": 3700, "lines": 909341, "non_test_go": 1572, "test_go": 2128,
                     "top_level_dirs": 43},
    "go_cmd": {"go_files": 19, "lines": 2602},
    "python_docreader": {"py_files": 135, "lines": 28680},
    "python_mcp_server": {"py_files": 26, "lines": 3745, "note": "README 标注 deprecated 旧形态"},
    "frontend_src": {"ts_vue_files": 1023, "lines": 350392},
    "other_go": {"cli_go_files": 306, "client_go_files": 72},
}

# 注册清单实测常量（与 KERNEL_NOTES / PITFALLS 对齐）
CATALOG = {
    "model_providers": 31,
    "model_kinds": ["chat", "embedding", "rerank", "asr", "vision"],
    "connector_type_constants": 20,
    "connector_impl_dirs": 11,
    "im_platform_constants": 10,
    "im_adapter_dirs": 9,
    "vector_engine_constants": 11,
    "vector_impl_dirs": 10,
    "storage_providers": 8,
    "web_search_providers": 16,
    "compose_services": 24,
    "compose_volumes": 16,
    "compose_networks": 2,
    "versioned_migrations_up_down_pairs": 148,
}


def main() -> None:
    print(S.section("0.1.1 三语言分层实测规模（commit 97f5362a，硬编码）"))
    for key, value in REAL_STATS.items():
        print(S.kv(key, value))

    print(S.section("0.1.2 注册清单与部署常量（实测）"))
    print(S.kv("catalog", CATALOG))

    # mini 包本地统计：确定性遍历自身目录，不触碰真实源码
    py_files = sorted(p.name for p in MINI_DIR.glob("*.py"))
    total_lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in MINI_DIR.glob("*.py"))
    print(S.section("0.1.3 mini_weknora 包本地统计"))
    print(S.kv("version", mini_weknora.__version__))
    print(S.kv("mini_python_files", len(py_files)))
    print(S.kv("mini_total_lines", total_lines))
    print(S.kv("mini_files", py_files))

    print(S.section("0.1.4 多语言读法口径"))
    print(S.kv("languages", [
        "Go：internal/ + cmd/，服务端领域模型、检索、Agent、治理全部在 Go",
        "Python：docreader/（gRPC 解析服务）与 mcp-server/（deprecated 旧形态）",
        "Vue 3：frontend/src/，只做结构引用，不在精读范围",
    ]))

    print(S.section("0.1.5 真实源码检出位置（只读锚点，不在快照中探测是否存在）"))
    print(S.kv("refs_dir", "../_refs/weknora（Windows 为 ../_refs/weknora_src）"))
    print(S.kv("refs_note", "按 README 的稀疏检出命令自行准备，教程不依赖其可导入"))


if __name__ == "__main__":
    main()
