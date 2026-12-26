# -*- coding: utf-8 -*-
"""第零篇 0.1 仓库与多语言读法 —— 打印 mini_ragflow 包内 17 个 Python 文件与其真实
Go 包路径的对照、mini_ragflow.__version__，以及真实 RAGFlow 仓库（commit 229eb4dc）
的目录统计硬编码常量。真实源码不在本教程稀疏检出运行侧内，路径仅作锚点说明；
真实源码为只读锚点，本案例不探测其是否存在（保证 Windows/VM 快照逐字节一致）。

真实锚点：internal/（Go 服务端）、cmd/（Go 可执行入口）、sdk/python/ragflow_sdk（Python SDK）；
commit 229eb4dc。本案例离线确定性运行：无随机、无时间、文件列表先排序。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
import mini_ragflow

ROOT = S.ROOT
MINI_DIR = ROOT / "mini_ragflow"

# mini_ragflow 模块 → 真实 RAGFlow Go 包 / SDK 文件锚点（commit 229eb4dc）
REAL_MAP = {
    "__init__.py": "包入口：re-export 全部公开符号（真实侧由 internal/server 装配路由与依赖）",
    "errors.py": "internal/handler、internal/common（错误类型与 code）",
    "entities.py": "internal/entity/dataset.go、document.go、tenant.go、tenant_model.go",
    "repo.py": "internal/dao（GORM 仓储）、internal/service（访问层）",
    "queue.py": "internal/ingestion（broker/租约/心跳/重试/过期回收）",
    "deepdoc.py": "internal/deepdoc（版面分析、表格结构、OCR、阅读顺序）",
    "chunker.py": "internal/parser/splitter、internal/parser/chunk",
    "embedding.py": "internal/service（embedding 模型驱动）、internal/engine（向量索引）",
    "docengine.py": "internal/engine（Infinity/ES/OpenSearch 后端抽象）",
    "retrieval.py": "internal/rag（向量/全文召回、RRF、rerank、阈值过滤）",
    "llm.py": "internal/service（OpenAI 兼容模型驱动、SSE 流式）",
    "knowledge.py": "internal/agentic_rag（GraphRAG）、摄取管线 RAPTOR 层级编译",
    "dialog.py": "internal/service（会话管理、prompt 组装、reference、拒答）",
    "workflow.py": "internal/agent/canvas、internal/agent/component",
    "agent.py": "internal/agent（工具循环/规划/证据）、internal/mcp",
    "security.py": "internal/permission、internal/handler（上传校验）、internal/common/http.go（SSRF）",
    "evalmetrics.py": "internal/observability 与检索/生成评测脚本",
}

# commit 229eb4dc 实测规模（硬编码，避免运行时遍历真实源码）
REAL_STATS = {
    "internal_go_files": 4254,
    "internal_go_lines": 1_329_168,
    "cmd_go_files": 9,
    "cmd_go_lines": 1_290,
    "sdk_python_files": 21,
}


def main() -> None:
    print(S.section("0.1.1 mini_ragflow 包内 Python 文件与真实 Go 锚点对照"))
    py_files = sorted(p.name for p in MINI_DIR.glob("*.py"))
    mapping = [{"mini_file": name, "real_anchor": REAL_MAP[name]} for name in py_files]
    print(S.kv("mini_python_files", mapping))
    print(S.kv("mini_file_count", len(py_files)))

    print(S.section("0.1.2 mini_ragflow 版本"))
    print(S.kv("version", mini_ragflow.__version__))

    print(S.section("0.1.3 真实 RAGFlow 仓库规模（commit 229eb4dc，硬编码实测）"))
    for key, value in REAL_STATS.items():
        print(S.kv(key, value))

    print(S.section("0.1.4 多语言读法口径"))
    print(S.kv("languages", [
        "Go：internal/ + cmd/，服务端解析、引擎、检索、Agent 全部在 Go",
        "Python：sdk/python/ragflow_sdk（SDK）与 test/ 下用例，无独立 Python 服务",
        "TypeScript：web/ 前端（不在本教程稀疏检出内，仅作概念引用）",
    ]))

    print(S.section("0.1.5 真实源码检出位置（只读锚点，不在快照中探测是否存在）"))
    print(S.kv("refs_dir", "../_refs/ragflow（Windows 为 ../_refs/ragflow_src）"))
    print(S.kv("refs_note", "按 README 的稀疏检出命令自行准备，教程不依赖其可导入"))


if __name__ == "__main__":
    main()
