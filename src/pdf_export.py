"""
PDF versions of the spreadsheet exports: a titled report page with tables and page numbers.

serve.py uses it for GET /runs.pdf, GET /predictions.pdf and POST /compare.pdf. The rows come from
the same functions as the CSV files, so both exports always hold the same data. Wide tables are
split into named parts (the first column repeats in each part) and printed landscape.
Needs reportlab (requirements.txt); without it the rest of the server still works.
"""
import io
import time
import unicodedata
from xml.sax.saxutils import escape

INK, ACCENT, LINE, BAND = "#201b17", "#55652a", "#cfc6b6", "#f6f1e7"  # the page's ink, olive and paper
SIZE, PAD, WIDEST = 8, 5, 190   # table text size, cell padding, widest column (points)
MARGIN = 40


class Missing(RuntimeError):
    """reportlab is not installed."""


def plain(v):
    """Cell text for the PDF. The built-in fonts cover Western European letters, so anything else is
    reduced to its base letter, or ? when it has none."""
    if v is None or v == "":
        return "-"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.4f}".rstrip("0").rstrip(".") if abs(v) < 1e6 else f"{v:g}"
    s = str(v).replace("−", "-").replace("≥", ">=").replace("≤", "<=").replace("α", "alpha")
    out = []
    for c in s:
        try:
            c.encode("cp1252")
        except UnicodeEncodeError:
            c = "".join(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x))
            c = c.encode("cp1252", "replace").decode("cp1252")
        out.append(c)
    return "".join(out)


def is_group(row):
    """A row with text only in its first cell is a heading inside the table."""
    return len(row) > 1 and row[0] not in (None, "") and all(c in (None, "") for c in row[1:])


def build(title, intro, parts, when=None, compress=True):
    """PDF bytes. `parts` is a list of (heading or None, header row, data rows)."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_RIGHT
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.pdfbase.pdfmetrics import stringWidth
        from reportlab.pdfgen import canvas
        from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle
    except ImportError:
        raise Missing("PDF export needs the reportlab package: run pip install -r requirements.txt, "
                      "then restart the server. The Excel export works without it.")

    def style(name, font="Helvetica", size=SIZE, **kw):
        return ParagraphStyle(name, fontName=font, fontSize=size, leading=size * 1.3,
                              textColor=kw.pop("color", colors.HexColor(INK)), **kw)

    body, num = style("body"), style("num", alignment=TA_RIGHT)
    head, headnum = style("head", "Helvetica-Bold"), style("headnum", "Helvetica-Bold", alignment=TA_RIGHT)
    group = style("group", "Helvetica-Bold", color=colors.HexColor(ACCENT))
    h1 = style("h1", "Helvetica-Bold", 17, spaceAfter=4)
    h2 = style("h2", "Helvetica-Bold", 11, spaceBefore=14, spaceAfter=6, color=colors.HexColor(ACCENT), keepWithNext=1)
    small = style("small", size=9, spaceAfter=8)
    when = when or time.strftime("%Y-%m-%d %H:%M")

    def widths(cols, rows):
        """(smallest, natural) width per column: its longest word and its longest text (capped)."""
        lo, nat = [], []
        for i, name in enumerate(cols):
            texts = [(plain(name), "Helvetica-Bold")] + [(plain(r[i]), "Helvetica") for r in rows if not is_group(r)]
            word = max(stringWidth(w, f, SIZE) for t, f in texts for w in (t.split() or [""]))
            full = max(stringWidth(t, f, SIZE) for t, f in texts)
            lo.append(min(word, WIDEST) + 2 * PAD + 2)
            nat.append(min(max(full, word), WIDEST) + 2 * PAD + 2)
        return lo, nat

    measured = [widths(cols, rows) for _, cols, rows in parts]
    wide = any(sum(nat) > A4[0] - 2 * MARGIN for _, nat in measured)
    page = landscape(A4) if wide else A4
    room = page[0] - 2 * MARGIN - 12  # the page frame adds 6 points of padding on each side

    story = [Paragraph(escape(plain(title)), h1), Paragraph(escape(plain(f"Exported {when}. {intro}")), small)]
    for (heading, cols, rows), (lo, nat) in zip(parts, measured):
        if heading:
            story.append(Paragraph(escape(plain(heading)), h2))
        if not rows:
            story.append(Paragraph("Nothing to show yet.", body))
            continue
        total, least = sum(nat), sum(lo)
        if total > room:  # give up extra width first; long words are broken only as a last resort
            k = max(0, (room - least) / (total - least)) if total > least else 0
            w = [a + (b - a) * k for a, b in zip(lo, nat)]
            w = [x * min(1, room / sum(w)) for x in w]
        else:
            w = [x * room / total for x in nat]
        right = [i > 0 and any(isinstance(r[i], (int, float)) for r in rows) for i in range(len(cols))]
        data = [[Paragraph(escape(plain(c)), headnum if right[i] else head) for i, c in enumerate(cols)]]
        looks = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), PAD),
                 ("RIGHTPADDING", (0, 0), (-1, -1), PAD), ("TOPPADDING", (0, 0), (-1, -1), 4),
                 ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(BAND)),
                 ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor(ACCENT)),
                 ("LINEBELOW", (0, 1), (-1, -1), .4, colors.HexColor(LINE)),
                 ("BOX", (0, 0), (-1, -1), .6, colors.HexColor(LINE))]
        for n, r in enumerate(rows, 1):
            if is_group(r):
                data.append([Paragraph(escape(plain(r[0])), group)] + [""] * (len(cols) - 1))
                looks += [("SPAN", (0, n), (-1, n)), ("TOPPADDING", (0, n), (-1, n), 9)]
            else:
                data.append([Paragraph(escape(plain(c)), num if right[i] else body) for i, c in enumerate(r)])
        story += [LongTable(data, colWidths=w, repeatRows=1, style=TableStyle(looks)), Spacer(1, 4)]

    class Numbered(canvas.Canvas):
        """Holds the pages back until the end, so each one can say "Page 2 of 5"."""
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.held = []

        def showPage(self):
            self.held.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            for p in self.held:
                self.__dict__.update(p)
                self.setFont("Helvetica", 8)
                self.setFillColor(colors.HexColor("#62594d"))
                self.drawString(MARGIN + 6, 24, plain(f"Arsenic risk map · {title}"))
                self.drawRightString(page[0] - MARGIN - 6, 24, f"Page {self._pageNumber} of {len(self.held)}")
                super().showPage()
            super().save()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=page, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=38, bottomMargin=44,
                      title=plain(title), author="Arsenic risk map", pageCompression=int(compress)
                      ).build(story, canvasmaker=Numbered)
    return buf.getvalue()


def split(head, rows, groups, per=11):
    """Cut one wide table into named parts. `groups` is [(heading, [column names])]; the first column
    repeats in every part, and a group with more than `per` columns goes on in further parts."""
    at, out = {c: i for i, c in enumerate(head)}, []
    for name, cols in groups:
        cols = [c for c in cols if c in at]
        parts = -(-len(cols) // per)
        each = -(-len(cols) // max(parts, 1)) or 1  # even parts, so no part is left with one lone column
        for k in range(0, len(cols), each):
            some = [head[0]] + cols[k:k + each]
            more = f" ({k // each + 1} of {parts})" if parts > 1 else ""
            out.append((name + more, [c.replace("_", " ") for c in some], [[r[at[c]] for c in some] for r in rows]))
    return out


def runs_pdf(head, rows, **kw):
    """All saved runs; `head` and `rows` are runs.table()."""
    meta = ["note", "created", "trees", "regions", "folds", "region_layouts", "threshold_ugL", "places",
            "unsafe_share", "n_clues"]
    imp = [c for c in head if c.startswith("importance_")]
    scores = [c for c in head[1:] if c not in meta + imp + ["clues"]]
    n = len(rows)
    return build("Run history", f"{n} saved run{'' if n == 1 else 's'}, newest first: settings, scores and clue "
                 "importance. Same data as the Excel (CSV) export. Regions scores come from places the model never saw.",
                 split(head, rows, [("Settings", meta), ("Scores", scores), ("Clue importance", imp),
                                    ("Clues used", ["clues"])]) if rows else [(None, ["Run"], [])], **kw)


def predictions_pdf(head, rows, fixed, **kw):
    """Saved what-if predictions; `head` and `rows` are saved_predictions.table()."""
    n = len(rows)
    return build("Saved predictions", f"{n} saved prediction{'' if n == 1 else 's'} from What if?, newest first. "
                 "Same data as the Excel (CSV) export. The score ranks places; the chance is calibrated.",
                 split(head, rows, [("Predictions", fixed[1:]), ("Clue values", [c for c in head if c not in fixed])])
                 if rows else [(None, ["Saved"], [])], **kw)


def compare_pdf(a, b, rows, **kw):
    """The run A / run B table as the page shows it: `rows` is a list of [item, run A, run B, change]."""
    if not isinstance(rows, list) or not 0 < len(rows) <= 300:
        raise ValueError("expected 1 to 300 rows")
    for r in rows:
        if not (isinstance(r, list) and len(r) == 4 and all(isinstance(c, str) and len(c) <= 2000 for c in r)):
            raise ValueError("each row must be 4 short texts")
    return build("Run comparison", f"Run A is {a}. Run B is {b}. B - A is the change; for scores, higher is better.",
                 [(None, ["Item", f"Run A ({a})", f"Run B ({b})", "B - A"], rows)], **kw)
