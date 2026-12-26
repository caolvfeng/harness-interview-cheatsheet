# -*- coding: utf-8 -*-
"""第 29 章 横向对比 —— WeKnora vs RAGFlow / Dify / LlamaIndex 静态对照。

口径：WeKnora 侧事实均带真实源码锚点（来自 ``_work/source_lines_part3.txt`` A1–A6）；
RAGFlow / Dify / LlamaIndex 侧本教程未独立核验，统一标 ``NA``，讲义正文再做差异表达，
代码侧只交付 WeKnora 能力清单。

真实锚点：
- 模型厂商 31：``internal/models/catalog/data/models.generated.json``；
- 连接器常量 20 / 实现 11：``internal/types/datasource.go#L21-L47``；
- 向量库 8（README）/ 引擎常量 11：``internal/types/retriever.go#L8-L26``；
- 对象存储 8：``internal/storageallowlist/allowlist.go#L7``；
- IM 10 常量 / 9 适配器：``internal/im/adapter.go#L9-L20``；
- 网页搜索 16：``internal/types/web_search_provider.go#L19-L34``。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

NA = "NA（本教程未核验）"


def main() -> None:
    print(S.section("29.1 能力清单静态对照（WeKnora 侧带锚点）"))
    rows = [
        {"dimension": "模型厂商", "weknora": "31 家 + OpenAI 兼容兜底",
         "anchor": "models.generated.json", "ragflow": NA, "dify": NA, "llamaindex": NA},
        {"dimension": "数据源连接器", "weknora": "类型常量 20 / 落地实现 11",
         "anchor": "datasource.go#L21-L47", "ragflow": NA, "dify": NA, "llamaindex": NA},
        {"dimension": "向量引擎", "weknora": "README 8 种 / 引擎常量 11",
         "anchor": "retriever.go#L8-L26", "ragflow": NA, "dify": NA, "llamaindex": NA},
        {"dimension": "对象存储", "weknora": "8 种（local/minio/cos/tos/s3/oss/ks3/obs）",
         "anchor": "allowlist.go#L7", "ragflow": NA, "dify": NA, "llamaindex": NA},
        {"dimension": "IM 渠道", "weknora": "10 常量 / 9 适配器",
         "anchor": "adapter.go#L9-L20", "ragflow": NA, "dify": NA, "llamaindex": NA},
        {"dimension": "网页搜索", "weknora": "16 类型常量",
         "anchor": "web_search_provider.go#L19-L34", "ragflow": NA, "dify": NA, "llamaindex": NA},
        {"dimension": "Agent 形态", "weknora": "ReAct 工具循环 + MCP + 技能目录 + 审批闸门",
         "anchor": "internal/agent/", "ragflow": NA, "dify": NA, "llamaindex": NA},
        {"dimension": "知识 Wiki", "weknora": "实体/概念/关系抽取 + 互链页面 + 版本维护",
         "anchor": "internal/application/service/wiki_page.go", "ragflow": NA, "dify": NA, "llamaindex": NA},
        {"dimension": "多租户 RBAC", "weknora": "租户四级 40/30/20/10 + 组织三级 3/2/1",
         "anchor": "tenant_member.go#L18-L48", "ragflow": NA, "dify": NA, "llamaindex": NA},
        {"dimension": "部署形态", "weknora": "Compose 24 服务 / Helm chart / Wails 桌面端",
         "anchor": "docker-compose.yml", "ragflow": NA, "dify": NA, "llamaindex": NA},
    ]
    for row in rows:
        print(S.kv("row", row))

    print(S.section("29.2 对比口径声明"))
    print(S.kv("scope", "WeKnora 侧只引用仓库实测；三方产品侧 NA 不做优劣判断，避免把未核验信息写进讲义"))
    print(S.kv("note", "不把文件数当厂商数；连接器区分类型常量与已实现适配器；向量库区分 README 口径与引擎常量"))


if __name__ == "__main__":
    main()
