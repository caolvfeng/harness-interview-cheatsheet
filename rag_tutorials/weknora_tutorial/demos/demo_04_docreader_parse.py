# -*- coding: utf-8 -*-
"""第 4 章 DocReader 解析服务 —— 演示 Markdown/HTML 转 Markdown、表格抽取、图片抽取、
演示 OCR 纠错词表与错误返回（解析失败不抛异常，写入 error 字段）。

真实锚点：
- gRPC proto 五个 RPC：``docreader/proto/docreader.proto#L5-L25``；
- Servicer 持有 Parser 与预处理执行器：``docreader/main.py#L165-L185``；
- 解析引擎注册表：``docreader/parser/registry.py#L160-L215``；
- 图片预处理上限：``docreader/preprocess.py#L30-L38``。
mini 模块：mini_weknora/docreader.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import parse_document, html_to_markdown, extract_tables, extract_images, ocr_fix

HTML = """<html>
<h1>供应商准入说明</h1>
<ul><li>提交资质材料</li><li>现场质量审核</li></ul>
<table><tr><th>档位</th><th>评级</th></tr><tr><td>A 档</td><td>优先采购</td></tr></table>
</html>"""


def main() -> None:
    print(S.section("4.1 Markdown 解析：标题 / 表格 / 块 / OCR 事件"))
    parsed = parse_document("差旅费报销制度.md", S.policy_text("travel_expense"))
    print(S.kv("kind", parsed.kind))
    print(S.kv("tables", parsed.tables))
    print(S.kv("images", parsed.images))
    print(S.kv("block_count", len(parsed.blocks)))
    print(S.kv("ocr_events", parsed.ocr_events))
    print(S.kv("error", parsed.error))

    print(S.section("4.2 HTML → Markdown（标题 / 列表 / 表格）"))
    md = html_to_markdown(HTML)
    print(S.kv("markdown", md))
    print(S.kv("html_tables", extract_tables(md)))

    print(S.section("4.3 图片抽取（![alt](src)）"))
    image_md = "## 附图\n![组织架构图](images/org.png)\n![流程图](images/flow.svg)"
    print(S.kv("images", extract_images(image_md)))

    print(S.section("4.4 演示 OCR 纠错（独立误识别字符 → 数字）"))
    fixed, events = ocr_fix("O 100  S 50  住宿费")
    print(S.kv("fixed", fixed))
    print(S.kv("events", events))

    print(S.section("4.5 错误返回：不支持的扩展名 / 空解析"))
    bad = parse_document("slides.ppt", "占位内容")
    print(S.kv("unsupported", {"kind": bad.kind, "error": bad.error}))
    csv_doc = parse_document("费用明细.csv", "类别,金额\n交通,80\n住宿,260")
    print(S.kv("csv", {"kind": csv_doc.kind, "tables": csv_doc.tables, "error": csv_doc.error}))


if __name__ == "__main__":
    main()
