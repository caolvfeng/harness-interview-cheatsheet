"""Codex CLI 工程化教程 · Word 讲义构建脚本。

数据来源：
  - word/chapters/*.json               35 节五段式章节数据（Prelude 4 + ch01..ch31）
  - mini_codex/*.ts                    教学内核源码（按 refs 的符号名截取）
  - demos/*.mjs + outputs/expected/*   每个案例的源码与快照
  - _refs/codex/codex-rs/...           真实 openai/codex 源码（按 realRefs 的行号截取）

用法：python word/build_word.py
"""
from collections import OrderedDict
from pathlib import Path
import json
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'mini_codex'
DEMOS = ROOT / 'demos'
SNAPS = ROOT / 'outputs' / 'expected'
CHAPTERS_DIR = Path(__file__).resolve().parent / 'chapters'
TESTS = ROOT / 'tests'
REF_ROOT = ROOT.parent / '_refs' / 'codex'
OUT = ROOT / 'Codex_CLI_工程化教程_基于真实codex与mini_codex源码.docx'

BASELINE_COMMIT = '6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2'

PART_ORDER = [
    '第零篇 前置课',
    '第一篇 架构底座与运行脊柱',
    '第二篇 上下文、知识与压缩',
    '第三篇 工具系统与执行环境',
    '第四篇 治理、扩展与多代理',
    '第五篇 协议、前端与交付形态',
    '第六篇 综合复盘与求职',
]

REQUIRED_KEYS = ['part', 'title', 'demo', 'refs', 'points', 'terms', 'real', 'explain', 'verify', 'quiz']


def load_chapters():
    files = sorted(CHAPTERS_DIR.glob('*.json'))
    chapters = []
    for path in files:
        data = json.loads(path.read_text(encoding='utf-8'))
        missing = [key for key in REQUIRED_KEYS if key not in data]
        if missing:
            raise ValueError(f'{path.name} 缺少字段: {missing}')
        data.setdefault('realRefs', [])
        data['_file'] = path.name
        chapters.append(data)
    if len(chapters) != 35:
        raise ValueError(f'期望 35 节章节数据，实际 {len(chapters)} 个文件: {[c["_file"] for c in chapters]}')
    return chapters


def set_font(style, east_asia='宋体', western='Times New Roman', size=12, bold=False, color=None):
    style.font.name = western
    style.font.size = Pt(size)
    style.font.bold = bold
    if color:
        style.font.color.rgb = RGBColor(*color)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    rfonts.set(qn('w:eastAsia'), east_asia)


def shade_paragraph(paragraph, fill='F2F2F2'):
    p_pr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:fill'), fill)
    p_pr.append(shd)


def add_field(paragraph, field_code):
    run = paragraph.add_run()
    fld_char1 = OxmlElement('w:fldChar')
    fld_char1.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = field_code
    fld_char2 = OxmlElement('w:fldChar')
    fld_char2.set(qn('w:fldCharType'), 'separate')
    text = OxmlElement('w:t')
    text.text = '打开文档后按 F9（或右键更新域）以生成目录'
    fld_char3 = OxmlElement('w:fldChar')
    fld_char3.set(qn('w:fldCharType'), 'end')
    run._r.append(fld_char1)
    run._r.append(instr)
    run._r.append(fld_char2)
    run._r.append(text)
    run._r.append(fld_char3)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld1 = OxmlElement('w:fldChar')
    fld1.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = 'PAGE'
    fld2 = OxmlElement('w:fldChar')
    fld2.set(qn('w:fldCharType'), 'end')
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)


def extract_symbol(path: Path, symbol: str) -> str:
    lines = path.read_text(encoding='utf-8').splitlines()
    patterns = [
        re.compile(rf'^export\s+class\s+{re.escape(symbol)}\b'),
        re.compile(rf'^class\s+{re.escape(symbol)}\b'),
        re.compile(rf'^export\s+(async\s+)?function\s+{re.escape(symbol)}\b'),
        re.compile(rf'^(async\s+)?function\s+{re.escape(symbol)}\b'),
        re.compile(rf'^export\s+const\s+{re.escape(symbol)}\b'),
        re.compile(rf'^export\s+interface\s+{re.escape(symbol)}\b'),
        re.compile(rf'^export\s+type\s+{re.escape(symbol)}\b'),
        re.compile(rf'^const\s+{re.escape(symbol)}\b'),
    ]
    start = None
    for index, line in enumerate(lines):
        if any(pattern.match(line) for pattern in patterns):
            start = index
            break
    if start is None:
        raise ValueError(f'未找到符号 {symbol} in {path}')
    end = len(lines)
    for index in range(start + 1, len(lines)):
        if re.match(r'^(export\s+|class\s+|function\s+|const\s+|interface\s+|type\s+|async\s+function\s+)', lines[index]):
            end = index
            break
    return '\n'.join(lines[start:end]).rstrip()


def load_ref(file_name: str, symbols):
    path = ROOT / file_name if file_name in ('package.json', 'tsconfig.json', 'README.md') else SRC / file_name
    if not symbols:
        return path.read_text(encoding='utf-8').rstrip()
    return '\n\n'.join(extract_symbol(path, symbol) for symbol in symbols)


def load_real_ref(path_text: str, start: int, end: int, note: str = ''):
    path = REF_ROOT / path_text
    if not path.exists():
        raise FileNotFoundError(f'真实源码不存在: {path}')
    lines = path.read_text(encoding='utf-8', errors='ignore').splitlines()
    excerpt = '\n'.join(lines[start - 1:end]).rstrip()
    if len(excerpt) > 5200:
        excerpt = excerpt[:5200].rstrip() + '\n…（此处截断，完整内容见真实源码）'
    return excerpt, note


def add_mono(doc, code, size=8.5, fill='F2F2F2'):
    for line in code.splitlines():
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Pt(0)
        paragraph.paragraph_format.left_indent = Pt(6)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        shade_paragraph(paragraph, fill)
        run = paragraph.add_run(line if line else ' ')
        run.font.name = 'Consolas'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), 'Consolas')
        run.font.size = Pt(size)
        run.font.color.rgb = RGBColor(32, 32, 32)


def add_heading(doc, text, level):
    paragraph = doc.add_heading(text, level=level)
    for run in paragraph.runs:
        run.font.color.rgb = RGBColor(0, 0, 0)
        run.font.name = 'Times New Roman'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')
    return paragraph


def add_terms_table(doc, terms):
    table = doc.add_table(rows=len(terms) + 1, cols=2)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ['术语', '含义与在本教程中的位置']
    widths = [Cm(4.2), Cm(11.8)]
    for row_index, row in enumerate(table.rows):
        values = headers if row_index == 0 else list(terms[row_index - 1])
        for col_index, value in enumerate(values):
            cell = row.cells[col_index]
            cell.width = widths[col_index]
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.first_line_indent = Pt(0)
            paragraph.paragraph_format.space_after = Pt(3)
            run = paragraph.add_run(str(value))
            run.font.name = 'Times New Roman'
            run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            run.font.size = Pt(10.5)
            run.font.bold = row_index == 0
            if row_index == 0:
                tc_pr = cell._tc.get_or_add_tcPr()
                shd = OxmlElement('w:shd')
                shd.set(qn('w:val'), 'clear')
                shd.set(qn('w:fill'), 'E7E6E6')
                tc_pr.append(shd)
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement('w:tblHeader')
    tbl_header.set(qn('w:val'), 'true')
    tr_pr.append(tbl_header)


def snapshot_name_for(demo_file: str) -> str:
    stem = demo_file[:-4]
    if stem.startswith('demo_'):
        return stem[len('demo_'):] + '.json'
    return stem + '.json'


def load_snapshot(demo_file: str):
    if not demo_file:
        return None
    path = SNAPS / snapshot_name_for(demo_file)
    if not path.exists():
        return None
    return path.read_text(encoding='utf-8').rstrip()


def count_demos():
    return sorted(p.name for p in DEMOS.glob('*.mjs') if p.name != 'run_all.mjs')


def count_tests():
    result = []
    for path in sorted(TESTS.glob('*.test.mjs')):
        text = path.read_text(encoding='utf-8')
        count = len(re.findall(r'^test\(', text, flags=re.M))
        result.append((path.name, count))
    return result


def collect_glossary(chapters):
    seen = OrderedDict()
    for chapter in chapters:
        for term, meaning in chapter['terms']:
            if term not in seen:
                seen[term] = meaning
    return seen


def collect_chapter_notes(chapter):
    """章节可选的 supplement 段落（讲失败模式/生产加固），openCode 版本的 SUPPLEMENTS 平移到 JSON。"""
    return chapter.get('supplement', [])


def build():
    chapters = load_chapters()
    order_index = {part: idx for idx, part in enumerate(PART_ORDER)}
    chapters.sort(key=lambda chapter: (order_index.get(chapter['part'], 99), chapter['_file']))

    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

    normal = doc.styles['Normal']
    set_font(normal, '宋体', 'Times New Roman', 11)
    normal.paragraph_format.first_line_indent = Pt(22)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(3)

    for name, size in [('Title', 20), ('Heading 1', 16), ('Heading 2', 14), ('Heading 3', 12)]:
        style = doc.styles[name]
        set_font(style, '黑体', 'Times New Roman', size, bold=True, color=(0, 0, 0))

    demo_files = count_demos()
    test_files = count_tests()
    total_asserts = sum(count for _, count in test_files)

    title = doc.add_paragraph(style='Title')
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run('Codex CLI 工程化教程')
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run('基于真实 openai/codex 源码与可运行 mini_codex 源码')
    subtitle.runs[0].font.size = Pt(13)
    lead = doc.add_paragraph(
        f'定位：面向 Agent 算法工程师与 Agent 产品经理求职的机制级、项目驱动、可验收学习材料。'
        f'五段式结构覆盖 4 节前置课、6 篇 31 章与 5 个附录；源码基线 openai/codex commit {BASELINE_COMMIT[:12]}。'
    )
    lead.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()

    toc_heading = doc.add_paragraph(style='Heading 1')
    toc_heading.add_run('目录')
    add_field(doc.add_paragraph(), r'TOC \o "1-2" \h \z \u')
    doc.add_page_break()

    add_heading(doc, '使用说明', 1)
    for item in [
        '每一节按五段式组织：本章目标与前置、术语卡、真实源码与 mini 源码讲解、动手验证、自测题与答案。',
        '源码讲解分两层：先看真实 openai/codex（Rust）对应文件与行号，再看教学内核 mini_codex（TypeScript）的可运行实现与逐段解释。',
        f'所有案例均可离线运行：node demos/<文件> 单独运行，node demos/run_all.mjs --check 校验 {len(demo_files)} 份快照，node --test tests/*.test.mjs 跑 {len(test_files)} 个测试文件 {total_asserts} 条断言。',
        f'真实源码基线：openai/codex commit {BASELINE_COMMIT}（本地路径 _refs/codex）；教学内核零第三方依赖，Node 22 原生类型剥离直接运行。',
        '完整源码与 README 见随附的 Codex_CLI教程_源码.zip；遇到不一致以 zip 内实际代码与快照为准。',
    ]:
        doc.add_paragraph(item, style='List Bullet')

    doc.add_page_break()
    current_part = None
    for chapter in chapters:
        if chapter['part'] != current_part:
            current_part = chapter['part']
            add_heading(doc, current_part, 1)
        add_heading(doc, chapter['title'], 2)

        add_heading(doc, '一、本章目标与前置', 3)
        for point in chapter['points']:
            doc.add_paragraph(point, style='List Bullet')

        add_heading(doc, '二、术语卡', 3)
        add_terms_table(doc, chapter['terms'])

        add_heading(doc, '三、真实源码与 mini 源码讲解', 3)
        doc.add_paragraph('真实源码对应：' + chapter['real'])
        for entry in chapter.get('realRefs', []):
            path_text, start, end = entry[0], int(entry[1]), int(entry[2])
            note = entry[3] if len(entry) > 3 else ''
            label = f'真实源码节选：{path_text}:{start}-{end}' + (f'（{note}）' if note else '')
            doc.add_paragraph(label)
            excerpt, _ = load_real_ref(path_text, start, end, note)
            add_mono(doc, excerpt, size=8.0, fill='EEF3FA')
        for file_name, symbols in chapter['refs']:
            label = f'教学内核源码：mini_codex/{file_name}' + (f'（符号：{", ".join(symbols)}）' if symbols else '（完整文件）')
            doc.add_paragraph(label)
            add_mono(doc, load_ref(file_name, symbols))
        for paragraph_text in chapter['explain'] + collect_chapter_notes(chapter):
            doc.add_paragraph(paragraph_text)

        if chapter['demo']:
            demo_path = DEMOS / chapter['demo']
            if not demo_path.exists():
                raise FileNotFoundError(f'案例不存在: {demo_path}')
            doc.add_paragraph('配套案例源码：demos/' + chapter['demo'])
            add_mono(doc, demo_path.read_text(encoding='utf-8').rstrip())
            snapshot = load_snapshot(chapter['demo'])
            if snapshot:
                doc.add_paragraph('案例输出快照：outputs/expected/' + snapshot_name_for(chapter['demo']))
                lines = snapshot.splitlines()
                limited = '\n'.join(lines[:70])
                if len(lines) > 70:
                    limited += f'\n...（快照共 {len(lines)} 行，完整内容见 outputs/expected）'
                add_mono(doc, limited)

        add_heading(doc, '四、动手验证', 3)
        doc.add_paragraph(chapter['verify'])

        add_heading(doc, '五、自测题与答案', 3)
        for index, (question, answer) in enumerate(chapter['quiz'], start=1):
            q = doc.add_paragraph()
            q.paragraph_format.first_line_indent = Pt(0)
            q_run = q.add_run(f'问题 {index}：{question}')
            q_run.font.bold = True
            doc.add_paragraph('参考答案：' + answer)

    # ---------------- 附录 ----------------
    add_heading(doc, '附录 A 术语表', 1)
    for term, definition in collect_glossary(chapters).items():
        doc.add_paragraph(f'{term}：{definition}')

    add_heading(doc, f'附录 B 案例索引（{len(demo_files)} 个）', 1)
    for chapter in chapters:
        if chapter['demo']:
            doc.add_paragraph(f'{chapter["title"]} → demos/{chapter["demo"]}', style='List Bullet')
    other_demos = [name for name in demo_files if all((c['demo'] or '') != name for c in chapters)]
    for name in other_demos:
        doc.add_paragraph(f'（附加案例）demos/{name}', style='List Bullet')

    add_heading(doc, '附录 C 命令速查', 1)
    for command in [
        'node demos/run_all.mjs --list',
        'node demos/run_all.mjs',
        'node demos/run_all.mjs --check',
        'node --test tests/*.test.mjs',
        'node scripts/snapshot_one.mjs demos/demo_03_agent_loop.mjs',
        'node demos/demo_29_security_review.mjs',
        'python word/build_word.py',
    ]:
        doc.add_paragraph(command, style='List Bullet')

    add_heading(doc, f'附录 D 测试清单（{len(test_files)} 个文件 / {total_asserts} 条断言）', 1)
    for file_name, count in test_files:
        doc.add_paragraph(f'{file_name}（{count}）：见 tests/{file_name}', style='List Bullet')

    add_heading(doc, '附录 E 学习进度与去重记录模板', 1)
    progress = doc.add_table(rows=4, cols=4)
    progress.style = 'Table Grid'
    progress_rows = [
        ['章', '案例/命令', '产物', '验收状态'],
        ['示例：第 3 章', 'node demos/demo_03_agent_loop.mjs', '快照 03_agent_loop.json', '通过/待复盘'],
        ['', '', '', ''],
        ['', '', '', ''],
    ]
    for r, values in enumerate(progress_rows):
        for c, value in enumerate(values):
            cell = progress.rows[r].cells[c]
            cell.width = Cm(3.6 if c == 0 else 4.4)
            run = cell.paragraphs[0].add_run(value)
            run.font.name = 'Times New Roman'
            run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            run.font.size = Pt(10.5)
            run.font.bold = r == 0

    add_page_number(doc.sections[0].footer.paragraphs[0])
    doc.save(OUT)
    print(f'生成: {OUT}')
    print(f'章节: {len(chapters)} / 案例: {len(demo_files)} / 测试文件: {len(test_files)} / 断言: {total_asserts}')


if __name__ == '__main__':
    build()