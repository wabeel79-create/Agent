"""Export Word (.docx) des livrables, au nom du cabinet."""
from __future__ import annotations

import io
import os

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

CABINET = os.getenv("KAPSI_CABINET", "Cabinet de conseil")


def _rtl_paragraph(p) -> None:
    """Paragraphe de droite à gauche (arabe) : direction du paragraphe et des segments de texte."""
    ppr = p._p.get_or_add_pPr()
    if ppr.find(qn("w:bidi")) is None:
        ppr.append(OxmlElement("w:bidi"))
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for r in p.runs:
        rpr = r._r.get_or_add_rPr()
        if rpr.find(qn("w:rtl")) is None:
            rpr.append(OxmlElement("w:rtl"))


def _rtl_all(d) -> None:
    for p in d.paragraphs:
        _rtl_paragraph(p)
    for t in d.tables:
        tpr = t._tbl.tblPr
        if tpr.find(qn("w:bidiVisual")) is None:
            tpr.append(OxmlElement("w:bidiVisual"))
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    _rtl_paragraph(p)


def to_docx(doc: dict) -> bytes:
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11)

    wide = any(len(s.get("table", {}).get("columns", [])) > 4 for s in doc["sections"])
    if wide:
        sec = d.sections[0]
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = sec.page_height, sec.page_width

    head = d.sections[0].header.paragraphs[0]
    head.text = f"{CABINET} · Kapsi-Q — {doc.get('client', '')}"
    d.add_heading(doc["title"], level=0)
    rtl = doc.get("dir") == "rtl"
    meta = d.add_paragraph(f"التاريخ: {doc.get('date', '')}    الإصدار: 0 (مسودة)" if rtl else f"Date : {doc.get('date', '')}    Version : 0 (projet)")
    meta.runs[0].font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    for s in doc["sections"]:
        d.add_heading(s["heading"], level=1)
        for p in s.get("paragraphs", []):
            d.add_paragraph(p)
        for b in s.get("bullets", []):
            d.add_paragraph(b, style="List Bullet")
        if "table" in s:
            t = s["table"]
            tbl = d.add_table(rows=1, cols=len(t["columns"]))
            tbl.style = "Light Grid Accent 1"
            for i, col in enumerate(t["columns"]):
                tbl.rows[0].cells[i].text = col
            for row in t["rows"]:
                cells = tbl.add_row().cells
                for i, v in enumerate(row):
                    cells[i].text = str(v)
    d.add_paragraph()
    foot = d.add_paragraph(doc.get("footer", ""))
    foot.runs[0].italic = True
    if rtl:
        _rtl_all(d)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
