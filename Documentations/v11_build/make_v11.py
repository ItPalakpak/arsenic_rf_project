"""Build "(revised v11).docx" from "(revised v10).docx" (stdlib only): even diagram borders and new font sizes.
usage: py -I make_v11.py v10.docx v11.docx --figs <pit_figures folder> --fig6 fig06_architecture.png

Sizes, set in the styles (direct sizes after the cover page are removed):
  Heading 1 and the "Table of Contents" title 14 pt, Heading 2 and 4 12 pt,
  Heading 3 (used only for table and figure titles) 11 pt bold, everything else 11 pt.
The cover page keeps its own sizes. Open the result in Word once to update the contents table.
"""
import argparse, importlib.util, pathlib, re, zipfile

_spec = importlib.util.spec_from_file_location(
    "make_v10", pathlib.Path(__file__).resolve().parent.parent / "v10_build" / "make_v10.py")
v10 = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(v10)
must = v10.must

SIZES = {"Normal": 22, "Heading1": 28, "Heading2": 24, "Heading3": 22, "Heading4": 24,
         "Heading1Char": 28, "Heading2Char": 24, "Heading3Char": 22, "Heading4Char": 24}  # half-points
T2_WIDTHS = [2290, 1380, 1215, 1130, 1155, 2180]  # Table 2: alpha_Priestley_Taylor fits on one line at 11 pt
FIGURES = {"Figure 2. ": "fig01_preparation.png", "Figure 3. ": "fig02_forest.png", "Figure 4. ": "fig_tree_example.png",
           "Figure 5. ": "fig03_workflow.png", "Figure 8. ": "fig06_confusion.png", "Figure 13A. ": "flowchart_part1.png", "Figure 13B. ": "flowchart_part2.png",
           "Figure 13C. ": "flowchart_part3.png"}
TEXT = [("diamonds are decisions, and boxes with a thick border are key steps.", "and diamonds are decisions.")]
SZ = re.compile(r'<w:sz(?:Cs)? w:val="\d+"/>')


def set_style_size(styles, sid, size):
    m = re.search(rf'<w:style [^>]*w:styleId="{sid}"[^>]*>.*?</w:style>', styles, re.S)
    if not m and sid.endswith("Char"):
        return styles
    must(m, f"style {sid} not found")
    s = SZ.sub("", m.group(0))
    new = f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    if "<w:rPr>" in s:
        # the schema puts sz after color/spacing/kern and before lang and ligatures
        body = re.search(r"<w:rPr>(.*?)</w:rPr>", s, re.S).group(1)
        cut = re.search(r"<w:(?:highlight|u|effect|lang)\b|<w14:", body)
        at = cut.start() if cut else len(body)
        s = s.replace(f"<w:rPr>{body}</w:rPr>", f"<w:rPr>{body[:at]}{new}{body[at:]}</w:rPr>", 1)
    else:
        s = s.replace("</w:style>", f"<w:rPr>{new}</w:rPr></w:style>")
    return styles[:m.start()] + s + styles[m.end():]


def header_row(row):
    """Repeat this row on every page and keep it with the row below."""
    if "<w:tblHeader/>" not in row:
        must("<w:trPr>" in row, "table header row has no row properties")
        row = row.replace("<w:trPr>", "<w:trPr><w:tblHeader/>", 1)
    return keep_with_next(row)


def keep_with_next(row):
    def keep(m):
        p = m.group(0)
        if "<w:keepNext/>" in p:
            return p
        if "<w:pPr>" in p:
            style = re.search(r'<w:pPr>(<w:pStyle [^>]*/>)?', p).group(0)
            return p.replace(style, style + "<w:keepNext/>", 1)
        return re.sub(r"^(<w:p(?: [^>]*)?>)", r"\1<w:pPr><w:keepNext/></w:pPr>", p, count=1)
    return v10.PARA_RE.sub(keep, row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--figs", required=True); ap.add_argument("--fig6", required=True)
    a = ap.parse_args()
    must(pathlib.Path(a.src).resolve() != pathlib.Path(a.dst).resolve(), "the output would overwrite the input")
    zin = zipfile.ZipFile(a.src)
    parts = {n: zin.read(n) for n in zin.namelist()}
    doc = parts["word/document.xml"].decode("utf8")
    styles = parts["word/styles.xml"].decode("utf8")
    rels = parts["word/_rels/document.xml.rels"].decode("utf8")

    # 1. sizes in the styles
    for sid, size in SIZES.items():
        styles = set_style_size(styles, sid, size)
    must(re.search(r'w:styleId="Title"[^>]*>.*?<w:sz w:val="56"/>', styles, re.S), "cover style (Title) lost its size")

    # 2. no direct sizes after the cover page
    start = doc.find("<w:sdt>")
    must(0 < start and "Table of Contents" in v10.para_text(doc[start:doc.find("</w:sdt>")]), "contents table not found")
    cover, rest = doc[:start], doc[start:]
    rest, n = SZ.subn("", rest)
    rest = rest.replace("<w:rPr></w:rPr>", "")
    print(f"  direct sizes removed: {n}")
    must(n >= 300, "fewer direct sizes than expected")

    # 3. Heading 3 must hold table and figure titles only, or 11 pt would hit a real sub header
    caps = [v10.para_text(p) for p in v10.PARA_RE.findall(rest) if '<w:pStyle w:val="Heading3"/>' in p]
    must(len(caps) == 27 and all(re.match(r"(Table|Figure) \d+[A-C]?\. ", c) for c in caps), f"unexpected Heading 3: {caps}")

    # 4. tables: header rows repeat and stay with the first row, rows do not split, wider first column in Table 2
    tables = re.findall(r"<w:tbl>.*?</w:tbl>", rest, re.S)
    must(len(tables) == 9, f"{len(tables)} tables, expected 9")
    for k, t in enumerate(tables):
        rows = re.findall(r"<w:tr[ >].*?</w:tr>", t, re.S)
        new = [header_row(rows[0])] + rows[1:]
        if k != 1:  # every table but the long Table 2 stays whole on one page
            new = new[:1] + [keep_with_next(r) for r in new[1:-1]] + new[-1:]
        new = [r if "<w:cantSplit/>" in r else r.replace("<w:trPr>", "<w:trPr><w:cantSplit/>", 1) for r in new]
        t2 = t
        for old, r in zip(rows, new):
            t2 = t2.replace(old, r, 1)
        if k == 1:
            must("Feature (column)" in v10.para_text(rows[0]), "Table 2 is not the second table")
            grid = "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{w}"/>' for w in T2_WIDTHS) + "</w:tblGrid>"
            t2 = re.sub(r"<w:tblGrid>.*?</w:tblGrid>", grid, t2, flags=re.S)
            w = iter(T2_WIDTHS * len(rows))
            t2, c = re.subn(r'<w:tcW w:w="\d+"', lambda _: f'<w:tcW w:w="{next(w)}"', t2)
            must(c == 6 * len(rows), f"Table 2 has {c} cells, expected {6 * len(rows)}")
        rest = rest.replace(t, t2, 1)
    doc = cover + rest

    # 5. text about the thick borders
    for old, new in TEXT:
        doc, n = v10.replace_text_everywhere(doc, old, new, start=doc.find("</w:sdt>"))
        print(f"  text {old[:40]!r}: {n}")
        must(n == 1, f"text not found once: {old}")
    must("thick" not in v10.para_text(doc), "the text still mentions thick borders")

    # 6. figures, at the width they had
    media = {}
    for cap, name in FIGURES.items():
        doc = v10.replace_figure(doc, rels, media, cap, str(pathlib.Path(a.figs) / name))
    doc = v10.replace_figure(doc, rels, media, "Figure 6. System architecture", a.fig6)
    must(len(media) == 9, f"{len(media)} image files replaced, expected 9")
    parts.update(media)

    must(not SZ.search(doc[doc.find("<w:sdt>"):]), "a direct size is left after the cover")
    must(doc[:doc.find("<w:sdt>")] == cover, "the cover page changed")
    parts["word/document.xml"] = doc.encode("utf8")
    parts["word/styles.xml"] = styles.encode("utf8")
    with zipfile.ZipFile(a.dst, "w", zipfile.ZIP_DEFLATED) as z:
        for n in zin.namelist():
            z.writestr(n, parts[n])
    print("wrote", a.dst)


if __name__ == "__main__":
    main()
