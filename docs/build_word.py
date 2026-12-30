# -*- coding: utf-8 -*-
"""
בונה את ספר הפרויקט כקובץ Word מסודר (ספר-פרויקט.docx).

כללים:
  * גוף הספר בעברית, RTL בכל פסקה.
  * קוד, נתיבים, מזהים באנגלית וטבלאות קוד — LTR.
  * כותרות Bookmark-אוטומטי + תוכן עניינים (TOC) שמתעדכן בוורד ב-F9.
  * רשימת איורים מובערת (שער + איור 1 + טבלאות).
"""
import io
import os
import re
import sys

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "ספר-פרויקט.docx")

CHAPTERS = [
    "פרק-1-הצעת-הפרויקט", "פרק-2-תקציר-ומבוא", "פרק-3-אפיון-וניתוח-דרישות",
    "פרק-4-האלגוריתם-המרכזי", "פרק-5-ארכיטקטורה-ועיצוב-תוכנה",
    "פרק-6-מימוש-בדיקות-וסיכום",
]

# ![כיתוב](נתיב) — נתיב יחסי לתיקיית docs/
IMAGE_RE = re.compile(r"^!\[(.*?)\]\((.+?)\)\s*$")
IMG_ONE_RE = re.compile(r"!\[(.*?)\]\((.+?)\)")
ROW_RE = re.compile(r"^(?:!\[.*?\]\(.+?\)\s*){2,}$")
MAX_IMG_W_CM = 16.6
MAX_IMG_H_CM = 24.0

INK = RGBColor(0x1C, 0x25, 0x30)
SOFT = RGBColor(0x4A, 0x58, 0x66)
ACCENT = RGBColor(0x1F, 0x6F, 0x6B)

HEB_RE = re.compile(r"[֐-׿יִ-ﭏ]")
MIXED_RE = re.compile(r"[A-Za-z0-9_`/().:\[\]{}<>=-]")


# ---------------------------------------------------------------- low-level
def _el(tag, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items():
        e.set(qn(k), v)
    return e


def rtl_paragraph(paragraph, rtl=True):
    """RTL ברמת הפסקה (וגם עימוד בי-דיוכי)."""
    pPr = paragraph._p.get_or_add_pPr()
    if rtl:
        if pPr.find(qn("w:bidi")) is None:
            pPr.append(_el("w:bidi"))
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    else:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT


def rtl_run(run, rtl=True):
    rPr = run._r.get_or_add_rPr()
    if rtl:
        rPr.append(_el("w:rtl"))
        rPr.append(_el("w:lang", **{"w:bidi": "he-IL"}))
    else:
        rPr.append(_el("w:lang", **{"w:val": "en-US"}))


def shade(cell_or_par, fill):
    pr = cell_or_par._tc.get_or_add_tcPr() if hasattr(cell_or_par, "_tc") else cell_or_par._p.get_or_add_pPr()
    shd = _el("w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": fill})
    pr.append(shd)


def bottom_border(paragraph, color="1F6F6B", size="12"):
    pPr = paragraph._p.get_or_add_pPr()
    pbdr = _el("w:pBdr")
    pbdr.append(_el("w:bottom", **{"w:val": "single", "w:sz": size, "w:space": "2", "w:color": color}))
    pPr.append(pbdr)


def table_borders(table, color="D9E0E7", size="4"):
    tblPr = table._tbl.tblPr
    borders = _el("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(_el(f"w:{edge}", **{"w:val": "single", "w:sz": size, "w:space": "0", "w:color": color}))
    tblPr.append(borders)
    # RTL לטבלה
    tblPr.append(_el("w:bidiVisual"))


def keep_with_next(paragraph):
    pPr = paragraph._p.get_or_add_pPr()
    pPr.append(_el("w:keepNext"))


def add_field(paragraph, instr, placeholder="", rtl=False):
    run = paragraph.add_run()
    fld = _el("w:fldChar", **{"w:fldCharType": "begin"})
    run._r.append(fld)
    run2 = paragraph.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    run2._r.append(it)
    run3 = paragraph.add_run()
    run3._r.append(_el("w:fldChar", **{"w:fldCharType": "separate"}))
    run4 = paragraph.add_run(placeholder)
    run4.font.color.rgb = SOFT
    run4.font.size = Pt(10)
    run5 = paragraph.add_run()
    run5._r.append(_el("w:fldChar", **{"w:fldCharType": "end"}))


# ---------------------------------------------------------------- styles
def setup_styles(doc):
    for section in doc.sections:
        section.page_height, section.page_width = Cm(29.7), Cm(21.0)
        section.top_margin = section.bottom_margin = Cm(2.2)
        section.left_margin = section.right_margin = Cm(2.2)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "David"
    normal.font.size = Pt(11.5)
    normal.font.color.rgb = INK
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = _el("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), "Calibri")
    rfonts.set(qn("w:hAnsi"), "Calibri")
    rfonts.set(qn("w:cs"), "David")
    rfonts.set(qn("w:eastAsia"), "Calibri")
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25

    for lvl, size, color, before, after in (
        (1, 21, ACCENT, 0, 10), (2, 15, ACCENT, 16, 6), (3, 12.5, INK, 12, 4), (4, 11.5, SOFT, 10, 3),
    ):
        st = styles[f"Heading {lvl}"]
        st.font.name = "David"
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = color
        st.font.italic = False
        r = st.element.get_or_add_rPr()
        rf = r.find(qn("w:rFonts"))
        if rf is None:
            rf = _el("w:rFonts")
            r.insert(0, rf)
        rf.set(qn("w:ascii"), "Calibri")
        rf.set(qn("w:hAnsi"), "Calibri")
        rf.set(qn("w:cs"), "David")
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True
        pPr = st.element.get_or_add_pPr()
        if pPr.find(qn("w:bidi")) is None:
            pPr.append(_el("w:bidi"))

    # סגנון קוד
    try:
        code = styles.add_style("CodeBlock", 1)  # paragraph
    except Exception:
        code = styles["CodeBlock"]
    code.font.name = "Consolas"
    code.font.size = Pt(8.5)
    code.font.color.rgb = RGBColor(0x1C, 0x25, 0x30)
    code.paragraph_format.space_before = Pt(4)
    code.paragraph_format.space_after = Pt(8)
    code.paragraph_format.line_spacing = 1.0
    cPr = code.element.get_or_add_pPr()
    cPr.append(_el("w:shd", **{"w:val": "clear", "w:color": "auto", "w:fill": "F5F7F8"}))


# ---------------------------------------------------------------- inline
# **מודגש** (עם קוד בפנים), או `קוד`
INLINE = re.compile(r"(\*\*(?:[^*]|`[^`]*`)+?\*\*|`[^`]+`)")


def _emit(paragraph, text, bold, base_size, default_rtl):
    """כותב קטע טקסט רגיל (ללא סימונים), ומעבד בתוכו `קוד`."""
    for piece in re.split(r"(`[^`]+`)", text):
        if not piece:
            continue
        if piece.startswith("`") and piece.endswith("`") and len(piece) > 2:
            run = paragraph.add_run(piece[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt((base_size or 10.5) - 0.5)
            run.font.color.rgb = RGBColor(0x1F, 0x6F, 0x6B)
            run.bold = bold or None
            rtl_run(run, False)
        else:
            run = paragraph.add_run(piece)
            run.bold = bold or None
            rtl_run(run, has_heb(piece) if default_rtl else False)
            if base_size:
                run.font.size = Pt(base_size)


def add_inline(paragraph, text, base_size=None, default_rtl=True):
    """טקסט רגיל, **מודגש** ו-`קוד` — עם RTL/LTR נכון לכל קטע."""
    text = text.replace("\\|", "|")
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            _emit(paragraph, part[2:-2], True, base_size, default_rtl)
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            _emit(paragraph, part, False, base_size, default_rtl)
        else:
            _emit(paragraph, part, False, base_size, default_rtl)


def has_heb(s):
    return bool(HEB_RE.search(s))


# ---------------------------------------------------------------- blocks
class Book:
    _bm_seq = 0

    def __init__(self, doc):
        self.doc = doc
        self.h1 = 0
        self.h2 = 0
        self.h3 = 0
        self.h4 = 0

    # ---- headings
    def heading(self, level, text):
        if level == 1:
            if self.h1:
                self.doc.add_page_break()
            self.h1 += 1
            self.h2 = self.h3 = self.h4 = 0
        elif level == 2:
            self.h2 += 1
            self.h3 = self.h4 = 0
        elif level == 3:
            self.h3 += 1
            self.h4 = 0
        else:
            self.h4 += 1

        sizes = {1: 21, 2: 15, 3: 12.5, 4: 11.5}
        p = self.doc.add_heading(level=level)
        add_inline(p, text, base_size=sizes[level])
        for run in p.runs:
            run.bold = level <= 3
        rtl_paragraph(p)
        if level == 1:
            bottom_border(p)
        # סימן Bookmark לכותרות (לשימוש בתוכן עניינים ידני / קישורים)
        num = None
        if level == 1:
            num = "ch-%d" % self.h1
        elif level == 2:
            num = "s-%d.%d" % (self.h1, self.h2)
        if num:
            Book._bm_seq += 1
            bm_id = str(Book._bm_seq)
            start = _el("w:bookmarkStart", **{"w:id": bm_id, "w:name": num})
            end = _el("w:bookmarkEnd", **{"w:id": bm_id})
            p._p.insert(0, start)
            p._p.append(end)
        return p

    # ---- paragraph
    def para(self, text, size=None, rtl=None):
        p = self.doc.add_paragraph()
        add_inline(p, text, base_size=size)
        rtl_paragraph(p, rtl if rtl is not None else True)
        return p

    # ---- code
    def code(self, lines):
        if not lines:
            return
        text = "\n".join(lines).rstrip()
        p = self.doc.add_paragraph(style="CodeBlock")
        run = p.add_run(text)
        run.font.name = "Consolas"
        run.font.size = Pt(8.5)
        rtl_run(run, False)
        rtl_paragraph(p, False)
        p.paragraph_format.left_indent = Cm(0.3)
        p.paragraph_format.right_indent = Cm(0.3)

    # ---- list
    def bullets(self, items, ordered=False):
        for i, item in enumerate(items, 1):
            p = self.doc.add_paragraph()
            prefix = f"{i}. " if ordered else "• "
            run = p.add_run(prefix)
            rtl_run(run, True)
            add_inline(p, item, base_size=11)
            rtl_paragraph(p)
            p.paragraph_format.right_indent = Cm(0.6)
            p.paragraph_format.first_line_indent = Cm(-0.4)

    # ---- image + caption
    def image(self, caption, rel_path, base_dir):
        path = os.path.normpath(os.path.join(base_dir, rel_path))
        if not os.path.exists(path):
            print(f"חסר תמונה: {rel_path}", file=sys.stderr)
            return
        try:
            from PIL import Image
            with Image.open(path) as im:
                w_px, h_px = im.size
        except Exception:
            w_px = h_px = None

        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run()
        if w_px and h_px:
            # תמונות רוחביות (תרשימים וצילומי מסך) — עד רוחב הטקסט המלא;
            # תמונות גבוהות (צילומי מסך ארוכים) — עד גובה העמוד (הרוחב מוקטן בהתאם)
            w_cm = min(MAX_IMG_W_CM, w_px / 96.0 * 2.54)
            h_cm = w_cm * h_px / w_px
            if h_cm > MAX_IMG_H_CM:
                h_cm = MAX_IMG_H_CM
                w_cm = h_cm * w_px / h_px
            run.add_picture(path, width=Cm(w_cm))
        else:
            run.add_picture(path, width=Cm(MAX_IMG_W_CM))

        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(12)
        r = cap.add_run(caption)
        r.font.size = Pt(9.5)
        r.font.color.rgb = SOFT
        rtl_run(r, has_heb(caption))
        rtl_paragraph(cap, has_heb(caption))

    # ---- table
    def image_row(self, items, base_dir):
        """שורה של כמה תמונות זו לצד זו, כל אחת עם כיתוב מתחתיה."""
        n = max(1, len(items))
        gap_cm = 0.4
        cell_w = (MAX_IMG_W_CM - gap_cm * (n - 1)) / n
        tbl = self.doc.add_table(rows=2, cols=n)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        for idx, (caption, rel_path) in enumerate(items):
            path = os.path.normpath(os.path.join(base_dir, rel_path))
            if not os.path.exists(path):
                print(f"חסר תמונה: {rel_path}", file=sys.stderr)
                continue
            try:
                from PIL import Image
                with Image.open(path) as im:
                    w_px, h_px = im.size
            except Exception:
                w_px = h_px = None
            cell_img = tbl.cell(0, idx)
            cell_cap = tbl.cell(1, idx)
            for c in (cell_img, cell_cap):
                c.width = Cm(cell_w)
            p = cell_img.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run()
            if w_px and h_px:
                w_cm = min(cell_w, w_px / 96.0 * 2.54)
                h_cm = w_cm * h_px / w_px
                if h_cm > MAX_IMG_H_CM:
                    h_cm = MAX_IMG_H_CM
                    w_cm = h_cm * w_px / h_px
                run.add_picture(path, width=Cm(w_cm))
            else:
                run.add_picture(path, width=Cm(cell_w))
            cp = cell_cap.paragraphs[0]
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.space_after = Pt(10)
            r = cp.add_run(caption)
            r.font.size = Pt(9)
            r.font.color.rgb = SOFT
            rtl_run(r, True)
        # רוחב עמודות מפורש (Word מתעלם מ-cell.width בלי tblGrid)
        for idx in range(n):
            tbl.columns[idx].width = Cm(cell_w)
        # מרווח אחרי הטבלה
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(4)

    def table(self, rows):
        if not rows:
            return
        ncols = max(len(r) for r in rows)
        rows = [r + [""] * (ncols - len(r)) for r in rows]
        t = self.doc.add_table(rows=len(rows), cols=ncols)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        table_borders(t)
        t.autofit = True

        for ri, row in enumerate(rows):
            cells = t.rows[ri].cells
            for ci, val in enumerate(row):
                cell = cells[ci]
                cell.text = ""
                p = cell.paragraphs[0]
                cell_val = val.strip()
                code_like = (
                    cell_val.startswith("`") and cell_val.endswith("`") and len(cell_val) > 2
                ) or (not has_heb(cell_val) and bool(MIXED_RE.search(cell_val)))
                add_inline(p, cell_val, base_size=9.5)
                if ri == 0:
                    for run in p.runs:
                        run.bold = True
                    shade(cell, "EAF4F3")
                else:
                    # zebra
                    if ri % 2 == 0:
                        shade(cell, "FAFBFC")
                    # RTL בתוך התא: פסקה שמאלית רק לתאים באנגלית מלאה
                    rtl_paragraph(p, not (code_like and not has_heb(cell_val)))
                cell.vertical_alignment = 0  # top
                # שוליים קטנים
                tcPr = cell._tc.get_or_add_tcPr()
                mar = _el("w:tcMar")
                for side, w in (("top", 60), ("bottom", 60), ("start", 90), ("end", 90)):
                    mar.append(_el(f"w:{side}", **{"w:w": str(w), "w:type": "dxa"}))
                tcPr.append(mar)
        # שורה ראשונה חוזרת בין דפים
        trPr = t.rows[0]._tr.get_or_add_trPr()
        trPr.append(_el("w:tblHeader"))
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)


# ---------------------------------------------------------------- markdown parsing
def split_tables(lines):
    """מפצל שורות של טבלת markdown לתאים."""
    def cells(line):
        line = line.strip()
        if line.startswith("|"):
            line = line[1:]
        if line.endswith("|"):
            line = line[:-1]
        return [c.strip() for c in re.split(r"(?<!\\)\|", line)]

    out = []
    for line in lines:
        out.append(cells(line))
    if len(out) > 1 and all(re.fullmatch(r":?-{2,}:?", c) for c in out[1] if c):
        out.pop(1)
    return out


def convert_md(book: Book, path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()

        if not s:
            i += 1
            continue

        # code fence
        if s.startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            book.code(buf)
            continue

        # HTML comment
        if s.startswith("<!--"):
            while i < len(lines) and "-->" not in lines[i]:
                i += 1
            i += 1
            continue

        # שורה של כמה תמונות זו לצד זו
        if ROW_RE.match(s):
            parts = IMG_ONE_RE.findall(s)
            book.image_row([(c.strip(), src.strip()) for c, src in parts], os.path.dirname(path))
            i += 1
            continue

        # image
        m = IMAGE_RE.match(s)
        if m:
            book.image(m.group(1).strip(), m.group(2).strip(), os.path.dirname(path))
            i += 1
            continue

        # heading
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            level = min(len(m.group(1)), 4)
            book.heading(level, m.group(2).strip())
            i += 1
            continue

        # horizontal rule
        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", s):
            i += 1
            continue

        # table
        if s.startswith("|"):
            tbl = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                tbl.append(lines[i])
                i += 1
            book.table(split_tables(tbl))
            continue

        # blockquote
        if s.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            for b in buf:
                p = book.para(b)
                for run in p.runs:
                    run.font.color.rgb = SOFT
                p.paragraph_format.right_indent = Cm(0.5)
                shade(p, "EAF4F3")
            continue

        # ordered list
        if re.match(r"^\d+\.\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            book.bullets(items, ordered=True)
            continue

        # unordered list
        if re.match(r"^[-*+]\s+", s):
            items = []
            while i < len(lines) and re.match(r"^[-*+]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*+]\s+", "", lines[i].strip()))
                i += 1
            book.bullets(items)
            continue

        # plain paragraph — join continuation lines
        buf = [s]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (not nxt or nxt.startswith(("|", "```", "#", ">", "![")) or re.match(r"^(\d+\.|[-*+])\s+", nxt)
                    or re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", nxt)):
                break
            buf.append(nxt)
            i += 1
        book.para(" ".join(buf))


# ---------------------------------------------------------------- front matter
def add_title_page(doc):
    def centered(text, size, color, bold=False, rtl=True, space_after=None):
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.font.size = Pt(size)
        run.bold = bold
        run.font.color.rgb = color
        rtl_run(run, rtl)
        rtl_paragraph(p)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if space_after is not None:
            p.paragraph_format.space_after = Pt(space_after)
        return p

    for _ in range(3):
        doc.add_paragraph()
    centered("סמינר שערי דעת - בני ברק", 14, SOFT)
    centered("המחלקה להנדסת תוכנה", 12, SOFT)
    centered("ספר פרויקט גמר", 12.5, ACCENT, bold=True, space_after=18)

    p = centered("Smart Stay", 40, ACCENT, bold=True, rtl=False, space_after=4)
    centered("מערכת חכמה להרשמה ולשיבוץ לנופשים", 17, SOFT, space_after=24)

    fields = [
        ("מוגש על ידי", "חני רובינשטיין, ליבי ורדיגר, מלכי קאהן"),
        ("תעודת זהות", ""),
        ("שם המנחה", "נעמה בן חמו"),
        ("מגמה", "הנדסת תוכנה"),
        ("שנת לימודים", "תשפ״ו"),
        ("תאריך הגשה", "ספטמבר 2026"),
    ]
    for k, v in fields:
        p = doc.add_paragraph()
        r1 = p.add_run(k + ":  ")
        r1.bold = True
        r1.font.color.rgb = SOFT
        rtl_run(r1, True)
        r2 = p.add_run(v if v else "_" * 28)
        rtl_run(r2, True)
        rtl_paragraph(p)
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(10)

    for _ in range(4):
        doc.add_paragraph()
    centered("ספר פרויקט · גרסה 1.0", 10, SOFT)
    doc.add_page_break()


def add_toc(doc):
    book = Book(doc)
    book.heading(1, "תוכן העניינים")
    p = doc.add_paragraph()
    add_field(p, r'TOC \o "1-3" \h \z \u', "תוכן העניינים יתעדכן אוטומטית בעת פתיחת הקובץ")
    rtl_paragraph(p)
    # סימן פסקה שממנו יוזרק תוכן עניינים ידני עם מספרי עמודים (אחרי העימוד בוורד)
    mark = doc.add_paragraph()
    mark.add_run("@@TOC_MARK@@")
    return mark


# ---------------------------------------------------------------- footers
def _add_page_field(paragraph, instr, placeholder, size=9.5):
    """שדה PAGE / NUMPAGES בתוך פסקת כותרת-תחתית."""
    for kind, text in (("begin", None), ("instr", f" {instr} "), ("separate", None),
                       ("text", placeholder), ("end", None)):
        run = paragraph.add_run()
        if kind == "instr":
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = text
            run._r.append(it)
        elif kind == "text":
            run.text = text
            run.font.size = Pt(size)
            run.font.color.rgb = SOFT
        else:
            run._r.append(_el("w:fldChar", **{"w:fldCharType": kind}))


def add_footer(section, text_before="עמוד ", text_between=" מתוך "):
    """מוסיף כותרת-תחתית ממורכזת: 'עמוד X מתוך Y'."""
    section.footer.is_linked_to_previous = False
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rtl_paragraph(p)
    p.paragraph_format.space_before = Pt(6)
    r1 = p.add_run(text_before)
    r1.font.size = Pt(9.5)
    r1.font.color.rgb = SOFT
    rtl_run(r1, True)
    _add_page_field(p, "PAGE", "1")
    r2 = p.add_run(text_between)
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = SOFT
    rtl_run(r2, True)
    _add_page_field(p, "NUMPAGES", "1")


def clear_footer(section):
    """שער ותוכן עניינים — ללא מספור עמודים."""
    section.footer.is_linked_to_previous = False
    for p in section.footer.paragraphs:
        for r in list(p.runs):
            r._r.getparent().remove(r._r)


def restart_numbering(section, start=1):
    """מתחיל מספור עמודים מחדש (w:pgNumType) — חייב לבוא לפני w:cols ב-sectPr."""
    sectPr = section._sectPr
    old = sectPr.find(qn("w:pgNumType"))
    if old is not None:
        sectPr.remove(old)
    pg = _el("w:pgNumType", **{"w:start": str(start)})
    cols = sectPr.find(qn("w:cols"))
    if cols is not None:
        cols.addprevious(pg)
    else:
        sectPr.append(pg)


def enable_update_fields(doc):
    """מבקש מוורד לעדכן את השדות (תוכן העניינים) בעת פתיחת הקובץ."""
    settings = doc.settings.element
    if settings.find(qn("w:updateFields")) is None:
        uf = _el("w:updateFields", **{"w:val": "true"})
        # w:updateFields מופיע אחרי w:defaultTabStop / w:characterSpacingControl
        anchor = settings.find(qn("w:compat"))
        if anchor is not None:
            anchor.addprevious(uf)
        else:
            settings.append(uf)


def mark_footer_fields_dirty(doc):
    """מסמן את שדות העמוד בכותרת-התחתית לעדכון בעת פתיחת הקובץ ב-Word."""
    for section in doc.sections:
        for f in (section.footer, section.first_page_footer, section.even_page_footer):
            if f.is_linked_to_previous:
                continue
            for fc in f._element.iter(qn("w:fldChar")):
                if fc.get(qn("w:fldCharType")) == "begin":
                    fc.set(qn("w:dirty"), "true")


def sync_footer_cache(path, toc_mark=None, _pass=0):
    """מעדכן את הערך השמור בשדות PAGE/NUMPAGES בכותרת-התחתית.

    python-docx כותב "1 מתוך 1" כברירת מחדל; אם הקובץ נצפה בלי עדכון שדות
    (תצוגה מקדימה, דפדפן קבצים) זה מה שנראה. לכן מריצים את וורד (COM)
    לעדכון התוכן-עניינים והשדות, ואם וורד אינו זמין — משאירים את
    w:dirty="true" כדי שוורד יעדכן בעת הפתיחה."""
    import shutil
    import subprocess
    import tempfile
    import zipfile

    ps = r"""
param([string]$docx)
$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
  $doc = $word.Documents.Open($docx, $false, $false)
  $doc.Repaginate()
  $doc.Fields.Update() | Out-Null
  foreach ($t in $doc.TablesOfContents) { $t.Update() }
  $total = [string]$doc.ComputeStatistics(2)
  foreach ($s in $doc.Sections) {
    foreach ($f in $s.Footers) {
      if ($f.Range.Fields.Count -gt 0) {
        $f.Range.Fields.Update() | Out-Null
        foreach ($fld in $f.Range.Fields) {
          if ($fld.Code.Text -match "NUMPAGES") { $fld.Result.Text = $total }
        }
      }
    }
  }
  $doc.Save()
  $doc.Close($false)
  Write-Output ("pages=" + $total)
} finally {
  $word.Quit()
  [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
"""
    tmp_dir = tempfile.mkdtemp(prefix="book_word_")
    ps_path = os.path.join(tmp_dir, "sync.ps1")
    with io.open(ps_path, "w", encoding="utf-8-sig") as fh:
        fh.write(ps)
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_path, path],
            capture_output=True, timeout=300,
        )
        res.stdout = res.stdout.decode("utf-8", "replace")
        res.stderr = res.stderr.decode("utf-8", "replace")
        out = (res.stdout or "").strip().splitlines()
        bm_pages = {}
        if toc_mark is not None:
            bm_pages = pdf_heading_pages(path)
        print("וורד עדכן שדות:", [l for l in out if l.startswith("pages=")] or res.stderr.strip()[:200])
        if toc_mark is not None:
            build_static_toc(path, toc_mark, bm_pages, _pass)
    except Exception as exc:  # וורד לא זמין — נשארים עם w:dirty
        print("וורד לא זמין, השדות יעודכנו בעת פתיחה:", exc)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

def pdf_heading_pages(path):
    """מייצא את הספר ל-PDF (דרך וורד) ומאתר את מספר העמוד של כל כותרת."""
    import subprocess
    import tempfile
    import fitz

    tmp_dir = tempfile.mkdtemp(prefix="book_pdf_")
    pdf = os.path.join(tmp_dir, "book.pdf")
    ps = r"""
param([string]$docx, [string]$pdf)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
  $doc = $word.Documents.Open($docx, $false, $true)
  $doc.Repaginate()
  $doc.ExportAsFixedFormat($pdf, 17)
  $doc.Close($false)
} finally { $word.Quit() }
"""
    ps_path = os.path.join(tmp_dir, "pdf.ps1")
    with io.open(ps_path, "w", encoding="utf-8-sig") as fh:
        fh.write(ps)
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_path, path, pdf],
            capture_output=True, timeout=300,
        )
        doc = fitz.open(pdf)
        # עמוד הגוף הראשון: זה שבו מופיע "פרק 1" בראש העמוד
        body_start = None
        for i in range(len(doc)):
            lines = [l.strip() for l in doc[i].get_text().splitlines() if l.strip()]
            lines = [l for l in lines if not l.startswith("מתוך") and not l.startswith("עמוד")]
            if any(l.replace(" ", "").startswith("פרק1") for l in lines[:6]):
                body_start = i
                break
        if body_start is None:
            return {}
        pages = {}
        for i in range(body_start, len(doc)):
            lines = [l.strip() for l in doc[i].get_text().splitlines() if l.strip()]
            # דילוג על שורת הכותרת-התחתית ("עמוד 3", "מתוך 78")
            lines = [l for l in lines if not l.startswith("מתוך") and not l.startswith("עמוד")]
            pg = i - body_start + 1
            # כותרת יכולה להישבר לכמה שורות ב-PDF: "פרק1", ": הצעת הפרויקט"
            for j, l in enumerate(lines):
                if j + 1 < len(lines):
                    pages.setdefault((l + lines[j + 1]).replace(" ", ""), pg)
                if j + 2 < len(lines):
                    pages.setdefault((l + lines[j + 1] + lines[j + 2]).replace(" ", ""), pg)
                pages.setdefault(l.replace(" ", ""), pg)
        return pages
    finally:
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)


def build_static_toc(path, toc_mark, bm_pages=None, _pass=0):
    """מחליף את התוכן-עניינים של וורד בתוכן סטטי עם מספרי עמודים אמיתיים.

    המעבר הראשון מחליף את ה-TOC של וורד (שאורכו שונה מהתוכן הסטטי) בשורות
    סטטיות; אחריו מחשבים מחדש את מספרי העמודים (כי אורך התוכן השתנה) ומעדכנים
    שוב את השורות — כך שהמספרים תואמים לקובץ הסופי."""
    from docx import Document
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER

    doc = Document(path)
    # איסוף הכותרות (Heading 1/2) שאחרי כותרת "תוכן העניינים"
    entries = []
    toc_started = False
    for p in doc.paragraphs:
        st = p.style.name if p.style is not None else ""
        if st == "Heading 1" and p.text.strip() == "תוכן העניינים":
            toc_started = True
            continue
        if not toc_started:
            continue
        if st.startswith("toc"):
            continue
        if st == "Heading 1":
            lvl = 1
        elif st == "Heading 2":
            lvl = 2
        else:
            continue
        txt = p.text.strip()
        if txt:
            entries.append((lvl, txt))

    # הסרת שורות התוכן הסטטי הקודמות (פסקאות עם טאב ומספר עמוד)
    old_rows = [p for p in doc.paragraphs
                if "	" in p.text and p.text.split("	")[-1].strip().isdigit()]
    for p in old_rows:
        p._p.getparent().remove(p._p)
    # הסרת רשומות ה-TOC שהוורד יצר (סגנון toc 1/2/3)
    for p in list(doc.paragraphs):
        if p.style is not None and p.style.name.startswith("toc"):
            p._p.getparent().remove(p._p)
    # הסרת פסקת הסימון @@TOC_MARK@@
    for p in list(doc.paragraphs):
        if p.text.strip() == "@@TOC_MARK@@":
            p._p.getparent().remove(p._p)

    bm_pages = bm_pages or {}
    new_paras = []
    for lvl, txt in entries:
        pg = bm_pages.get(txt.replace(" ", ""), "")
        np = doc.add_paragraph()
        np.paragraph_format.tab_stops.add_tab_stop(Cm(16.6), WD_TAB_ALIGNMENT.LEFT, WD_TAB_LEADER.DOTS)
        r = np.add_run(txt)
        r.font.size = Pt(11 if lvl == 1 else 10.5)
        r.bold = lvl == 1
        r2 = np.add_run("	")
        r2.font.size = Pt(10.5)
        r3 = np.add_run(str(pg))
        r3.font.size = Pt(10.5)
        rtl_paragraph(np)
        new_paras.append(np)

    # מיקום: אחרי כותרת "תוכן העניינים"
    anchor = None
    for p in doc.paragraphs:
        if p.style is not None and p.style.name == "Heading 1" and p.text.strip() == "תוכן העניינים":
            anchor = p
            break
    if anchor is None:
        print("לא נמצאה כותרת תוכן העניינים")
        return
    anchor_el = anchor._p
    for np in new_paras:
        anchor_el.addnext(np._p)
        anchor_el = np._p
    doc.save(path)
    print("תוכן עניינים סטטי נבנה:", len(new_paras), "שורות")
    if _pass == 0:
        # מעבר שני: אחרי שהתוכן הסטטי נכנס, מחשבים שוב את מספרי העמודים
        # (אורך התוכן השתנה) ומעדכנים NUMPAGES
        sync_footer_cache(path, toc_mark, _pass=1)


# ---------------------------------------------------------------- main
def main():
    doc = Document()
    setup_styles(doc)
    add_title_page(doc)
    toc_mark = add_toc(doc)

    # ---- מעבר לסעיף חדש: גוף הספר (מספור עמודים מתחיל מ-1)
    body_section = doc.add_section(WD_SECTION.NEW_PAGE)
    body_section.page_height, body_section.page_width = Cm(29.7), Cm(21.0)
    body_section.top_margin = body_section.bottom_margin = Cm(2.2)
    body_section.left_margin = body_section.right_margin = Cm(2.2)
    body_section.footer_distance = Cm(1.2)
    clear_footer(doc.sections[0])
    add_footer(body_section)
    restart_numbering(body_section, 1)

    book = Book(doc)
    for ch in CHAPTERS:
        path = os.path.join(HERE, ch + ".md")
        if not os.path.exists(path):
            print(f"חסר פרק: {ch}", file=sys.stderr)
            continue
        convert_md(book, path)

    enable_update_fields(doc)
    mark_footer_fields_dirty(doc)
    doc.core_properties.title = "Smart Stay — ספר פרויקט"
    doc.core_properties.subject = "מערכת הרשמה ושיבוץ לנופשים"
    doc.core_properties.author = ""
    doc.core_properties.language = "he-IL"
    doc.save(OUT)
    sync_footer_cache(OUT, toc_mark)
    print("נבנה:", OUT, f"({round(os.path.getsize(OUT) / 1024)} KB)")


if __name__ == "__main__":
    main()
