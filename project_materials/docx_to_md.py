"""Экспорт документа, собранного docgen, в Markdown (для сценария защиты)."""
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.table import Table
from docx.text.paragraph import Paragraph

src = Path(sys.argv[1])
dst = Path(sys.argv[2])

doc = Document(str(src))
out = []


def is_bold(p):
    runs = [r for r in p.runs if r.text.strip()]
    return bool(runs) and all(r.bold for r in runs)


def run_size(p):
    sizes = [r.font.size.pt for r in p.runs if r.text.strip() and r.font.size]
    return max(sizes) if sizes else 14


def table_md(t: Table):
    rows = []
    for row in t.rows:
        cells = [c.text.replace("\n", " ").replace("|", "\\|").strip() for c in row.cells]
        rows.append(cells)
    if not rows:
        return []
    width = len(rows[0])
    lines = ["| " + " | ".join(rows[0]) + " |",
             "|" + "|".join(["---"] * width) + "|"]
    for r in rows[1:]:
        r = (r + [""] * width)[:width]
        lines.append("| " + " | ".join(r) + " |")
    return lines


list_mode = False
for child in doc.element.body.iterchildren():
    tag = child.tag.split("}")[-1]
    if tag == "tbl":
        if list_mode:
            out.append("")
            list_mode = False
        out.extend(table_md(Table(child, doc)))
        out.append("")
        continue
    if tag != "p":
        continue
    p = Paragraph(child, doc)
    text = p.text.strip()
    if not text:
        if list_mode:
            out.append("")
            list_mode = False
        out.append("")
        continue

    is_numbered = text[:2].strip().rstrip(".").isdigit() and bool(p.paragraph_format.left_indent)
    if not is_numbered and list_mode:
        out.append("")
        list_mode = False

    if is_numbered:
        out.append(text)
        list_mode = True
    elif is_bold(p):
        size = run_size(p)
        if size >= 15:
            out.extend(["# " + text, ""])
        elif text.lower().startswith("вопрос"):
            out.extend(["### " + text, ""])
        else:
            out.extend(["## " + text, ""])
    elif p.alignment == WD_ALIGN_PARAGRAPH.CENTER:
        out.extend([text, ""])
    else:
        out.extend([text, ""])

lines = []
for line in out:
    if line == "" and lines and lines[-1] == "":
        continue
    lines.append(line)
dst.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
print("saved", dst)
