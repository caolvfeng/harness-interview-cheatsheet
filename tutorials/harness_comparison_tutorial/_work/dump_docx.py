# -*- coding: utf-8 -*-
"""Dump the 7 tutorial docx files to plain text (headings + tables) for fact extraction."""
import os, sys, json
from docx import Document

BASE = r"D:\日常办公\harness-tutorial"
OUT = r"D:\日常办公\harness-tutorial\harness_comparison_tutorial\_work"
DOCS = {
    "pi": r"pi_agent_tutorial\PI_Agent_工程化教程_基于真实pi源码.docx",
    "da": r"deepagents_tutorial\DeepAgents_工程化教程_基于真实deepagents源码.docx",
    "dsh": r"dsh_tutorial\DeepSeek_Harness_工程化教程_基于真实DSH与mini_dsh源码.docx",
    "oc": r"opencode_tutorial\OpenCode_工程化教程_基于真实opencode与mini_opencode源码.docx",
    "df": r"deerflow_tutorial\DeerFlow_工程化教程_基于真实deer-flow与mini_deerflow源码.docx",
    "codex": r"codex_cli_tutorial\Codex_CLI_工程化教程_基于真实codex与mini_codex源码.docx",
    "hermes": r"hermes_agent_tutorial\Hermes_Agent_工程化教程_基于真实hermes-agent与mini_hermes源码.docx",
}

def iter_block_items(doc):
    from docx.oxml.ns import qn
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == qn('w:p'):
            yield Paragraph(child, doc)
        elif child.tag == qn('w:tbl'):
            yield Table(child, doc)

def dump(key, rel):
    path = os.path.join(BASE, rel)
    doc = Document(path)
    lines = []
    heads = []
    ntab = 0
    for blk in iter_block_items(doc):
        if blk.__class__.__name__ == 'Paragraph':
            style = blk.style.name if blk.style is not None else ''
            txt = blk.text.strip()
            if not txt:
                continue
            if style.startswith('Heading') or style.startswith('标题'):
                lines.append("\n### [%s] %s" % (style, txt))
                heads.append((style, txt))
            else:
                lines.append(txt)
        else:
            ntab += 1
            lines.append("\n[TABLE %d]" % ntab)
            for row in blk.rows:
                cells = [c.text.replace('\n', ' / ').strip() for c in row.cells]
                lines.append(" | ".join(cells))
            lines.append("[/TABLE]\n")
    outp = os.path.join(OUT, "text_%s.txt" % key)
    with open(outp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    with open(os.path.join(OUT, "heads_%s.json" % key), "w", encoding="utf-8") as f:
        json.dump(heads, f, ensure_ascii=False, indent=1)
    print(key, "chars", sum(len(x) for x in lines), "paras", len(lines), "tables", ntab, "heads", len(heads))

for k, r in DOCS.items():
    dump(k, r)