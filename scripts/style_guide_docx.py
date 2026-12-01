"""Met en forme le guide converti par pandoc : police, marges A4, tableaux à bordures fines, images à la largeur de page."""
import sys
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

src, dst = sys.argv[1], sys.argv[2]
d = Document(src)
for s in d.sections:
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2.2)
    s.top_margin = s.bottom_margin = Cm(2.2)
by_name = {s.name.lower(): s for s in d.styles}
def font(name, size, bold=None, color=RGBColor(0, 0, 0)):
    s = by_name.get(name)
    if s is None:
        return
    s.font.name, s.font.size, s.font.color.rgb = "Calibri", Pt(size), color
    if bold is not None:
        s.font.bold = bold
for n in ("normal", "body text", "first paragraph", "compact"):
    font(n, 11)
font("title", 24, True); font("subtitle", 14, False, RGBColor(0x40, 0x40, 0x40))
font("heading 1", 16, True); font("heading 2", 13, True); font("heading 3", 11.5, True)
font("table caption", 9.5, None, RGBColor(0x40, 0x40, 0x40)); font("image caption", 9.5, None, RGBColor(0x40, 0x40, 0x40))
usable = d.sections[0].page_width - d.sections[0].left_margin - d.sections[0].right_margin
for shape in d.inline_shapes:
    if shape.width > usable:
        ratio = usable / shape.width
        shape.width, shape.height = int(shape.width * ratio), int(shape.height * ratio)
for t in d.tables:
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4"); el.set(qn("w:color"), "808080")
        borders.append(el)
    t._tbl.tblPr.append(borders)
    for c in t.rows[0].cells:
        for p in c.paragraphs:
            for r in p.runs:
                r.bold = True
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9.5)
d.save(dst)
