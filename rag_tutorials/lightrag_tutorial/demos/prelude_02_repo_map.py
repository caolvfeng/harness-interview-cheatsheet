# -*- coding: utf-8 -*-
"""第零篇 0.1 仓库地图与实测规模 —— 打印真实 LightRAG v1.5.9 仓库的分层规模硬编码
常量（侦察清单实测，不在本机遍历真实源码），再运行时统计 ``mini_lightrag`` 包自身的
模块数、行数与公开导出项数。

演示机制
--------
1. 真实侧仓库分层：``lightrag/`` 顶层主文件 + ``api/chunker/evaluation/kg/llm/parser/
   sidecar/tools`` 子包；附属目录 ``tests/examples/docs``；
2. mini 侧用 ``pathlib`` 确定性遍历自身目录，跨 VM / Windows 两端结果逐字一致。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- 版本号：``lightrag/_version.py``（``__version__="1.5.9"``、``__api_version__="0363"``）；
- 顶层主文件：``lightrag/lightrag.py``、``operate.py``、``prompt.py``、``types.py``、
  ``constants.py``、``base.py``、``rerank.py``、``llm_roles.py``、``utils.py`` 等；
- 子包注册表：``lightrag/kg/__init__.py``。

口径说明：真实侧 WebUI 目录 ``lightrag_webui/`` 不进本教程 include、不进源码包；
mini 包内不探测真实源码是否存在。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
import mini_lightrag

ROOT = S.ROOT
MINI_DIR = ROOT / "mini_lightrag"

# commit df498b73 实测规模（硬编码；来源 _work/CORPUS.md §1，不运行时遍历真实源码）
REAL_PACKAGE = {
    "lightrag_top_level": {"py_files": 34, "lines": 61887},
    "api": {"py_files": 19, "routers": 7, "lines": 9723},
    "chunker": {"py_files": 8, "lines": 5375},
    "evaluation": {"py_files": 4, "lines": 2600},
    "kg": {"py_files": 26, "lines": 58345},
    "llm": {"py_files": 21, "lines": 11080},
    "parser": {"py_files": 17, "lines": 5040},
    "sidecar": {"py_files": 5, "lines": 1378},
    "tools": {"py_files": 22, "lines": 17805},
}

REAL_REPO_TOTAL = {"py_files": 215, "lines": 214189}

REAL_ATTACHMENTS = {
    "tests_py_files": 894,
    "examples_files": 30,
    "docs_md_files": 74,
}

REAL_VERSION = {"package": "lightrag-hku", "version": "1.5.9", "api_version": "0363", "license": "MIT"}

REAL_TOP_LEVEL_FILES = [
    "lightrag.py", "operate.py", "prompt.py", "types.py", "constants.py", "base.py",
    "pipeline.py", "rerank.py", "namespace.py", "llm_roles.py", "utils.py",
    "utils_graph.py", "utils_pipeline.py", "prompt_multimodal.py",
    "multimodal_context.py", "query_doc_scope.py", "query_validation.py",
    "config_anchor.py", "config_shards.py", "config_store.py",
    "pipeline_metrics.py", "tiktoken_cache.py", "storage_migrations.py",
]


def main() -> None:
    print(S.section("0.1.1 真实侧版本与仓库总规模（commit df498b73，硬编码）"))
    print(S.kv("version", REAL_VERSION))
    print(S.kv("package_total", REAL_REPO_TOTAL))

    print(S.section("0.1.2 lightrag/ 分层规模（子包实测文件数 / 行数）"))
    for key, value in REAL_PACKAGE.items():
        print(S.kv(key, value))

    print(S.section("0.1.3 附属目录与顶层主文件"))
    print(S.kv("attachments", REAL_ATTACHMENTS))
    print(S.kv("top_level_files", REAL_TOP_LEVEL_FILES))

    # mini 包本地统计：确定性遍历自身目录，不触碰真实源码。
    py_files = sorted(p.name for p in MINI_DIR.glob("*.py"))
    total_lines = sum(
        len(p.read_text(encoding="utf-8").splitlines()) for p in MINI_DIR.glob("*.py")
    )
    print(S.section("0.1.4 mini_lightrag 包本地统计"))
    print(S.kv("version", mini_lightrag.__version__))
    print(S.kv("mini_python_files", len(py_files)))
    print(S.kv("mini_total_lines", total_lines))
    print(S.kv("mini_exports", len(mini_lightrag.__all__)))
    print(S.kv("mini_files", py_files))

    print(S.section("0.1.5 口径边界"))
    print(S.kv("lightrag_webui", "not included"))
    print(S.kv("refs_dir", "../_refs/lightrag（Windows 为 ../_refs/lightrag_src）"))
    print(S.kv("refs_note", "按 README 的稀疏检出命令自行准备，教程不依赖其可导入"))


if __name__ == "__main__":
    main()
