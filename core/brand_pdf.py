"""Corporate PDF layout shared by every SpectraFind report (reportlab, standard PDF base fonts).

Page 1 opens with a cover band: spectrum rule, product line, document title and subtitle, document ID, date and a
key-facts grid; an optional verdict badge. Every page carries a running header (product, document title, document
ID) and a footer (trademark and copyright of Ayudyog Private Limited, confidentiality note, page X of Y).
Under an academic licence every page also says "Academic licence - not for commercial use" (core/licence_tier.py).
"""

import hashlib
import re
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

from config.license_config import APP_VERSION, COPYRIGHT, OWNER, PRODUCT
from core import licence_tier

INK = colors.HexColor("#111827")
MUTE = colors.HexColor("#646E84")
BRAND = colors.HexColor("#4F46E5")
BRAND_TINT = colors.HexColor("#EEF0FE")
LINE = colors.HexColor("#DEE2EE")
RAISED = colors.HexColor("#F6F7FB")
OK = colors.HexColor("#047857")
OK_TINT = colors.HexColor("#ECFDF5")
BAD = colors.HexColor("#B91C1C")
BAD_TINT = colors.HexColor("#FEF2F2")
WARN = colors.HexColor("#B45309")
WARN_TINT = colors.HexColor("#FFFBEB")
SPECTRUM = ["#7C3AED", "#2563EB", "#06B6D4", "#10B981", "#EAB308", "#F97316"]

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
CONTENT_W = PAGE_W - 2 * MARGIN
TM_TEXT = f"SpectraFind(TM) is a trademark of {OWNER}, Kolkata, India."

_SUBS = {"≤": "<=", "≥": ">=", "–": "-", "—": "-", "→": "->", "σ": "s", "×": "x", "−": "-", "Σ": "sum ",
         "λ": "lambda", "χ": "chi", "α": "alpha", "·": "*", "’": "'", "“": '"', "”": '"', "…": "...", "≈": "~",
         "•": "-", "\u2122": "(TM)"}


def esc(s):
    """Text for a Paragraph: characters outside cp1252 replaced, markup characters escaped."""
    s = "" if s is None else str(s)
    for k, v in _SUBS.items():
        s = s.replace(k, v)
    s = s.encode("cp1252", "replace").decode("cp1252")
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def plain(s):
    return esc(s).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")


def num(x, d=4):
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.{d}g}" if abs(x) >= 1e5 or (x != 0 and abs(x) < 1e-3) else f"{x:.{d}f}"
    return str(x)


def doc_id(kind, *parts):
    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:8].upper()
    return f"SF-{kind}-{datetime.now(timezone.utc):%Y%m%d}-{h}"


# ─────────────────────────────── styles ───────────────────────────────
ST = {
    "eyebrow": ParagraphStyle("eyebrow", fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=MUTE),
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=INK),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=10.5, leading=14, textColor=MUTE),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11.5, leading=15, textColor=INK, spaceBefore=10,
                         spaceAfter=5),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9, leading=12.5, textColor=INK),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8, leading=10.5, textColor=INK),
    "muted": ParagraphStyle("muted", fontName="Helvetica", fontSize=8, leading=10.5, textColor=MUTE),
    "th": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=7.5, leading=10, textColor=MUTE),
    "factk": ParagraphStyle("factk", fontName="Helvetica-Bold", fontSize=7, leading=9, textColor=MUTE),
    "factv": ParagraphStyle("factv", fontName="Helvetica", fontSize=9, leading=11.5, textColor=INK),
    "mono": ParagraphStyle("mono", fontName="Courier", fontSize=7.5, leading=10, textColor=INK),
}


def P(text, style="body", markup=False):
    """Paragraph; text is escaped unless markup=True (then only <b>, <i>, <font> written by this package)."""
    return Paragraph(text if markup else esc(text).replace("\n", "<br/>"), ST[style] if isinstance(style, str) else style)


def h2(text):
    return P(text, "h2")


def table(rows, widths, header=True, zebra=True, styles=()):
    """Branded table. rows: lists of strings or flowables; strings become small Paragraphs."""
    data = []
    for i, row in enumerate(rows):
        data.append([c if not isinstance(c, (str, int, float)) and c is not None else
                     P(str(c) if c is not None else "", "th" if (header and i == 0) else "small") for c in row])
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4.5),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5), ("LEFTPADDING", (0, 0), (-1, -1), 6),
          ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
          ("BOX", (0, 0), (-1, -1), 0.6, LINE)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), RAISED), ("LINEBELOW", (0, 0), (-1, 0), 0.8, BRAND)]
    if zebra:
        for r in range(1 if header else 0, len(data)):
            if (r % 2 == 0) == header:
                st.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#FBFBFD")))
    t.setStyle(TableStyle(st + list(styles)))
    return t


def kv_table(pairs, key_w=46 * mm):
    rows = [[P(k, "factk"), v if not isinstance(v, str) else P(v, "small")] for k, v in pairs]
    return table(rows, [key_w, CONTENT_W - key_w], header=False, zebra=False,
                 styles=[("BACKGROUND", (0, 0), (0, -1), RAISED)])


def badge(status):
    """Coloured verdict pill: PASS / FAIL / anything else (amber)."""
    fg, bg = {"PASS": (OK, OK_TINT), "FAIL": (BAD, BAD_TINT)}.get(status, (WARN, WARN_TINT))
    t = Table([[Paragraph(f'<font color="{fg.hexval()}"><b>{esc(status)}</b></font>',
                          ParagraphStyle("b", fontName="Helvetica-Bold", fontSize=9, leading=11, alignment=1))]],
              colWidths=[24 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.6, fg),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t


def status_text(status):
    fg = {"PASS": OK, "Pass": OK, "FAIL": BAD}.get(status, WARN)
    return Paragraph(f'<font color="{fg.hexval()}"><b>{esc(status)}</b></font>', ST["small"])


def cover(title, subtitle, document_id, facts, verdict=None, eyebrow="REPORT"):
    """Cover band for page 1. facts: list of (label, value) shown as a 3-column grid."""
    head = [P(f"{PRODUCT.upper()}  ·  {eyebrow}".replace("·", "-"), "eyebrow"), Spacer(1, 3), P(title, "title")]
    if subtitle:
        head += [Spacer(1, 3), P(subtitle, "subtitle")]
    right = [P("DOCUMENT ID", "factk"), P(document_id, "factv"), Spacer(1, 4),
             P("ISSUED", "factk"), P(f"{datetime.now(timezone.utc):%d %b %Y, %H:%M} UTC", "factv")]
    if verdict:
        right += [Spacer(1, 6), badge(verdict)]
    top = Table([[head, right]], colWidths=[CONTENT_W - 52 * mm, 52 * mm])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("LINEBEFORE", (1, 0), (1, 0), 0.6, LINE),
                             ("LEFTPADDING", (1, 0), (1, 0), 10)]))
    out = [top, Spacer(1, 10)]
    if licence_tier.is_academic():
        facts = list(facts or []) + [("Licence", "Academic - not for commercial use")]
    if facts:
        cells = [[P(k.upper(), "factk"), P(v, "factv")] for k, v in facts]
        rows = []
        for i in range(0, len(cells), 3):
            # pad the last row with empty flowables (a list of plain strings is not a valid cell)
            chunk = cells[i:i + 3] + [[Spacer(1, 0), Spacer(1, 0)]] * (3 - len(cells[i:i + 3]))
            rows.append([c for c in chunk])
        grid = Table([[[a, b] for a, b in row] for row in rows], colWidths=[CONTENT_W / 3] * 3)
        grid.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), RAISED), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                                  ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.white), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                  ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                                  ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
        out += [grid, Spacer(1, 6)]
    return out


def signatures(roles=("Prepared by", "Reviewed by", "Approved by (QA)")):
    rows = [["Role", "Name", "Signature", "Date"]] + [[r, "", "", ""] for r in roles]
    t = table(rows, [42 * mm, 50 * mm, 50 * mm, CONTENT_W - 142 * mm], zebra=False)
    t._argH[1:] = [14 * mm] * len(roles)
    return KeepTogether([h2("Signatures and approval"), t, Spacer(1, 4),
                         P("Handwritten signatures until electronic signatures (21 CFR Part 11) are enabled.", "muted")])


# ─────────────────────────────── page decoration ───────────────────────────────
def _numbered_canvas(title, document_id, confidential, academic=False):
    class NumberedCanvas(rl_canvas.Canvas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pages)
            for state in self._pages:
                self.__dict__.update(state)
                self._decorate(total)
                super().showPage()
            super().save()

        def _decorate(self, total):
            c = self
            seg = PAGE_W / len(SPECTRUM)
            for i, col in enumerate(SPECTRUM):
                c.setFillColor(colors.HexColor(col))
                c.rect(i * seg, PAGE_H - 3, seg + 0.5, 3, stroke=0, fill=1)
            c.setFont("Helvetica-Bold", 8)
            c.setFillColor(INK)
            c.drawString(MARGIN, PAGE_H - 11 * mm, f"{PRODUCT}(TM)")
            c.setFont("Helvetica", 8)
            c.setFillColor(MUTE)
            c.drawString(MARGIN + 24 * mm, PAGE_H - 11 * mm, plain(title)[:80])
            c.drawRightString(PAGE_W - MARGIN, PAGE_H - 11 * mm, document_id)
            c.setStrokeColor(LINE)
            c.setLineWidth(0.6)
            c.line(MARGIN, PAGE_H - 13.5 * mm, PAGE_W - MARGIN, PAGE_H - 13.5 * mm)
            c.line(MARGIN, 15 * mm, PAGE_W - MARGIN, 15 * mm)
            c.setFont("Helvetica", 7)
            c.drawString(MARGIN, 10.5 * mm, f"{TM_TEXT}  {plain(COPYRIGHT)}")
            if confidential:
                c.drawString(MARGIN, 7 * mm, plain(confidential))
            c.setFont("Helvetica-Bold", 7.5)
            c.setFillColor(INK)
            c.drawRightString(PAGE_W - MARGIN, 10.5 * mm, f"Page {self._pageNumber} of {total}")
            if academic:
                c.setFont("Helvetica-Bold", 7.5)
                c.setFillColor(WARN)
                c.drawRightString(PAGE_W - MARGIN, 7 * mm, licence_tier.NOTICE.upper())
                c.drawRightString(PAGE_W - MARGIN, PAGE_H - 7 * mm, licence_tier.NOTICE)
    return NumberedCanvas


def build(path, story, *, title, document_id, author="", subject="", keywords="",
          confidential="Confidential. Generated by SpectraFind; do not alter."):
    academic = licence_tier.is_academic()
    if academic:
        keywords = f"{keywords}, {licence_tier.NOTICE}" if keywords else licence_tier.NOTICE
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=20 * mm,
                            bottomMargin=20 * mm, title=plain(title), author=plain(author), subject=plain(subject),
                            keywords=plain(keywords), creator=f"{PRODUCT} {APP_VERSION}", producer=f"{PRODUCT} {APP_VERSION}")
    doc.build(story, canvasmaker=_numbered_canvas(title, document_id, confidential, academic))
    return path


# ─────────────────────────────── text reports ───────────────────────────────
_KV = re.compile(r"^\s*([A-Za-z][^:]{1,60}):\s+(.+)$")


def text_report(path, title, text, kind="MOD", subtitle=None):
    """Corporate PDF from a plain-text report: 'Key: value' lines become tables, other lines paragraphs,
    blank lines and '[name]' lines start sections."""
    lines = text.split("\n")
    head = lines[0].strip() if lines else title
    did = doc_id(kind, title, text)
    story = cover(title, subtitle or head, did, [("Software", f"{PRODUCT} {APP_VERSION}"),
                                                 ("Report type", "Model development and validation"),
                                                 ("Owner", OWNER)], eyebrow="MODEL REPORT")
    pairs, paras = [], []

    def flush():
        nonlocal pairs, paras
        if pairs:
            story.append(kv_table(pairs, 58 * mm))
            story.append(Spacer(1, 6))
        for p in paras:
            story.append(p)
        pairs, paras = [], []

    for raw in lines[1:]:
        line = raw.rstrip()
        if not line.strip():
            flush()
            continue
        if line.strip().startswith("[") and line.strip().endswith("]"):
            flush()
            story.append(h2(line.strip()[1:-1]))
            continue
        m = _KV.match(line)
        if m and not line.startswith("    "):
            # "R²: 0.9   RMSEP: 0.1   SEP: 0.1" -> one row per metric
            for part in re.split(r"\s{2,}(?=[A-Za-z][^:()]{0,30}:\s)", line.strip()):
                mm_ = _KV.match(part)
                if mm_:
                    pairs.append((mm_.group(1).strip(), mm_.group(2).strip()))
                elif pairs:
                    pairs[-1] = (pairs[-1][0], pairs[-1][1] + "  " + part)
        elif line.startswith("    ") and pairs:
            k, v = pairs[-1]
            pairs[-1] = (k, v + "\n" + line.strip())
        elif len(line) < 70 and not line.endswith("."):
            flush()
            story.append(h2(line.strip()))
        else:
            flush()
            paras.append(P(line.strip(), "muted"))
    flush()
    story.append(Spacer(1, 10))
    story.append(signatures())
    return build(path, story, title=title, document_id=did, subject=head)
