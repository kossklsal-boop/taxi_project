"""Сборка инструкции .docx из Markdown-файла."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
sys.path.insert(0, str(HERE))

from docgen import (FONT, MONO, _set_run_font, caption, h1, h2, h3, page_break)
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

SRC = PROJECT / "Инструкция_запуск_и_работа.md"
OUT = PROJECT / "Инструкция_запуск_и_работа.docx"

doc = Document()
section = doc.sections[0]
section.page_width = Cm(21.0)
section.page_height = Cm(29.7)
section.top_margin = Cm(2.0)
section.bottom_margin = Cm(2.0)
section.left_margin = Cm(2.0)
section.right_margin = Cm(1.5)

normal = doc.styles["Normal"]
normal.font.name = FONT
normal.font.size = Pt(12)
normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
normal.paragraph_format.space_after = Pt(4)
normal.paragraph_format.line_spacing = 1.15

INLINE = re.compile(r"(\*\*.+?\*\*|`.+?`)")


def add_inline(p, text, size=12):
    for chunk in INLINE.split(text):
        if not chunk:
            continue
        if chunk.startswith("**") and chunk.endswith("**"):
            r = p.add_run(chunk[2:-2])
            _set_run_font(r, size=size, bold=True)
        elif chunk.startswith("`") and chunk.endswith("`"):
            r = p.add_run(chunk[1:-1])
            _set_run_font(r, name=MONO, size=size - 1.5)
        else:
            r = p.add_run(chunk)
            _set_run_font(r, size=size)


def shade(p, fill="F4F4F4"):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.insert_element_before(shd, "w:tabs", "w:suppressAutoHyphens", "w:kinsoku",
                              "w:wordWrap", "w:overflowPunct", "w:topLinePunct",
                              "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi",
                              "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind",
                              "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap",
                              "w:jc", "w:textDirection", "w:textAlignment",
                              "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle",
                              "w:rPr", "w:sectPr", "w:pPrChange")


def table_borders(t):
    tblPr = t._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "808080")
        borders.append(el)
    tblPr.insert_element_before(borders, "w:shd", "w:tblLayout", "w:tblCellMar",
                                "w:tblLook", "w:tblCaption", "w:tblDescription")


def add_table(rows):
    cols = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=cols)
    t.autofit = True
    table_borders(t)
    for ri, row in enumerate(rows):
        for ci in range(cols):
            cell = t.cell(ri, ci)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.line_spacing = 1.0
            add_inline(p, row[ci] if ci < len(row) else "", size=10.5)
            for run in p.runs:
                if ri == 0:
                    run.bold = True
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)


def add_code(lines):
    for line in lines:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.first_line_indent = Cm(0)
        pf.left_indent = Cm(0.3)
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.0
        shade(p)
        r = p.add_run(line if line else " ")
        _set_run_font(r, name=MONO, size=9.5)
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)


def add_list_item(text, marker):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Cm(0)
    pf.left_indent = Cm(0.8)
    pf.space_before = Pt(0)
    pf.space_after = Pt(2)
    add_inline(p, f"{marker} {text}", size=12)


lines = SRC.read_text(encoding="utf-8").splitlines()
i = 0

# титул
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(60)
p.paragraph_format.space_after = Pt(12)
r = p.add_run("Инструкция по запуску и работе с проектом")
_set_run_font(r, size=18, bold=True)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(4)
r = p.add_run("Дисциплина «Технологии информационных сетей» · Вариант №3")
_set_run_font(r, size=13)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(4)
r = p.add_run("Файзуллин А. Р., группа ИВТ-ИПОАС-104М")
_set_run_font(r, size=13)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(40)
r = p.add_run("2026")
_set_run_font(r, size=12)
page_break(doc)

while i < len(lines):
    line = lines[i]
    stripped = line.strip()

    if stripped.startswith("```"):
        i += 1
        block = []
        while i < len(lines) and not lines[i].strip().startswith("```"):
            block.append(lines[i])
            i += 1
        i += 1
        add_code(block)
        continue

    if stripped.startswith("|"):
        block = []
        while i < len(lines) and lines[i].strip().startswith("|"):
            row = lines[i].strip()
            i += 1
            if re.fullmatch(r"\|[\s:\-|]+\|", row):
                continue
            cells = [c.strip() for c in row.strip("|").split("|")]
            block.append(cells)
        add_table(block)
        continue

    if not stripped:
        i += 1
        continue

    if stripped == "---":
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        i += 1
        continue

    if stripped.startswith("# "):
        if i == 0:
            i += 1
            continue
        h1(doc, stripped[2:].strip())
    elif stripped.startswith("## "):
        h2(doc, stripped[3:].strip())
    elif stripped.startswith("### "):
        h3(doc, stripped[4:].strip())
    elif stripped.startswith("> "):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.8)
        p.paragraph_format.space_after = Pt(6)
        add_inline(p, stripped[2:].strip(), size=11)
        for r in p.runs:
            r.italic = True
    elif stripped.startswith("- [ ] "):
        add_list_item(stripped[6:].strip(), "\u2610")
    elif stripped.startswith("- "):
        add_list_item(stripped[2:].strip(), "\u2013")
    elif re.match(r"^\d+\.\s", stripped):
        add_list_item(re.sub(r"^\d+\.\s", "", stripped), stripped.split(".")[0] + ".")
    else:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        add_inline(p, stripped, size=12)
    i += 1

# подчистить пустые хвостовые абзацы
body = doc.element.body
for child in list(body)[-3:]:
    if child.tag.endswith("}p") and not "".join(child.itertext()).strip():
        body.remove(child)

doc.save(OUT)
print("saved", OUT, "paragraphs", len(doc.paragraphs), "tables", len(doc.tables))
