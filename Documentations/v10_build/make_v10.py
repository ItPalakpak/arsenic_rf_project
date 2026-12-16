"""Build "(revised v10).docx" from "(revised v9).docx" (stdlib only).
usage: py -I make_v10.py v9.docx v10.docx --fig6 fig06.png [--fig13c f.png --fig14 a.png --fig15 b.png --fig16 c.png] [--text edits.json]
"""
import argparse, html, json, re, struct, sys, zipfile

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

def png_size(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    return struct.unpack(">II", data[16:24])

def esc(s):
    return html.escape(s, quote=False)

T_RE = re.compile(r'<w:t(?: [^>]*)?>(.*?)</w:t>|<w:t(?: [^>]*)?/>', re.S)

def para_text(p):
    return "".join(html.unescape(m.group(1) or "") for m in T_RE.finditer(p))

def replace_in_para(p, old, new):
    n = 0; seen = 0  # go on after each replacement: the new text may contain the old one
    while True:
        ts = [(m.start(), m.end(), html.unescape(m.group(1) or "")) for m in T_RE.finditer(p)]
        joined = "".join(t for _, _, t in ts)
        k = joined.find(old, seen)
        if k < 0:
            return p, n
        n += 1
        end = k + len(old); seen = k + len(new)
        pos = 0; newtexts = []
        placed = False
        for s, e, t in ts:
            a, b = pos, pos + len(t)
            if b <= k or a >= end:
                newtexts.append(t)
            else:
                pre = t[: max(0, k - a)]
                post = t[max(0, end - a):] if end < b else ""
                mid = "" if placed else new
                placed = True
                newtexts.append(pre + mid + post)
            pos = b
        out = []; last = 0
        for (s, e, _), t in zip(ts, newtexts):
            out.append(p[last:s]); out.append(f'<w:t xml:space="preserve">{esc(t)}</w:t>'); last = e
        out.append(p[last:])
        p = "".join(out)

PARA_RE = re.compile(r'<w:p[ >](?:(?!<w:p[ >]).)*?</w:p>', re.S)

def replace_text_everywhere(doc, old, new, start=0, stop=None):
    stop = len(doc) if stop is None else stop
    total = 0
    def fix(m):
        nonlocal total
        p = m.group(0)
        if old not in para_text(p):
            return p
        p2, n = replace_in_para(p, old, new); total += n
        return p2
    doc = doc[:start] + PARA_RE.sub(fix, doc[start:stop]) + doc[stop:]
    return doc, total

def must(cond, msg):
    if not cond:
        sys.exit("STOP: " + msg)

REFS = [
 [("World Health Organization, ", 0), ("Guidelines for Drinking-Water Quality: Fourth Edition Incorporating the First and Second Addenda", 1),
  (". Geneva, Switzerland: WHO, 2022. [Online]. Available: https://www.who.int/publications/i/item/9789240045064", 0)],
 [("K. L. B. Solis, R. Q. Macasieb, R. C. Parangat, A. C. Resurreccion, and J. D. Ocon, “Spatiotemporal variation of groundwater arsenic in Pampanga, Philippines,” ", 0),
  ("Water", 1), (", vol. 12, no. 9, Art. no. 2366, 2020, doi: 10.3390/w12092366.", 0)],
 [("G. L. C. Apostol, S. Valenzuela, and X. Seposo, “Arsenic in groundwater sources from selected communities surrounding Taal Volcano, Philippines: An exploratory study,” ", 0),
  ("Earth", 1), (", vol. 3, no. 1, pp. 448–459, 2022, doi: 10.3390/earth3010027.", 0)],
 [("J. Podgorski and M. Berg, “Global threat of arsenic in groundwater,” ", 0), ("Science", 1),
  (", vol. 368, no. 6493, pp. 845–850, 2020, doi: 10.1126/science.aba1510.", 0)],
 [("J. Podgorski and M. Berg, “Data for: Global threat of arsenic in groundwater,” Eawag: Swiss Federal Institute of Aquatic Science and Technology, 2020. [Dataset]. doi: 10.25678/0001ZT.", 0)],
 [("L. Breiman, “Random forests,” ", 0), ("Mach. Learn.", 1), (", vol. 45, no. 1, pp. 5–32, 2001, doi: 10.1023/A:1010933404324.", 0)],
 [("S. E. Fick and R. J. Hijmans, “WorldClim 2: New 1-km spatial resolution climate surfaces for global land areas,” ", 0),
  ("Int. J. Climatol.", 1), (", vol. 37, no. 12, pp. 4302–4315, 2017, doi: 10.1002/joc.5086.", 0)],
 [("R. J. Zomer, A. Trabucco, D. A. Bossio, and L. V. Verchot, “Climate change mitigation: A spatial analysis of global land suitability for clean development mechanism afforestation and reforestation,” ", 0),
  ("Agric. Ecosyst. Environ.", 1), (", vol. 126, no. 1–2, pp. 67–80, 2008, doi: 10.1016/j.agee.2008.01.014.", 0)],
 [("A. Trabucco and R. J. Zomer, “Global high-resolution soil-water balance,” figshare, 2019. [Dataset]. doi: 10.6084/m9.figshare.7707605.", 0)],
 [("D. Yamazaki ", 0), ("et al.", 1), (", “A high-accuracy map of global terrain elevations,” ", 0), ("Geophys. Res. Lett.", 1),
  (", vol. 44, no. 11, pp. 5844–5853, 2017, doi: 10.1002/2017GL072874.", 0)],
 [("T. Hengl ", 0), ("et al.", 1), (", “SoilGrids250m: Global gridded soil information based on machine learning,” ", 0), ("PLOS ONE", 1),
  (", vol. 12, no. 2, Art. no. e0169748, 2017, doi: 10.1371/journal.pone.0169748.", 0)],
 [("D. R. Roberts ", 0), ("et al.", 1), (", “Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure,” ", 0),
  ("Ecography", 1), (", vol. 40, no. 8, pp. 913–929, 2017, doi: 10.1111/ecog.02881.", 0)],
 [("F. Pedregosa ", 0), ("et al.", 1), (", “Scikit-learn: Machine learning in Python,” ", 0), ("J. Mach. Learn. Res.", 1),
  (", vol. 12, pp. 2825–2830, 2011. [Online]. Available: https://jmlr.org/papers/v12/pedregosa11a.html", 0)],
 [("B. Zadrozny and C. Elkan, “Transforming classifier scores into accurate multiclass probability estimates,” in ", 0),
  ("Proc. 8th ACM SIGKDD Int. Conf. Knowl. Discov. Data Min.", 1), (", Edmonton, AB, Canada, 2002, pp. 694–699, doi: 10.1145/775047.775151.", 0)],
]

CITES = [
 ("Podgorski and Berg (2020a, 2020b)", "Podgorski and Berg [4], [5]"),
 ("Podgorski and Berg (2020a)", "Podgorski and Berg [4]"),
 ("Podgorski and Berg (2020b)", "Podgorski and Berg [5]"),
 (" (Podgorski & Berg, 2020a)", " [4]"), (" (Podgorski & Berg, 2020b)", " [5]"),
 ("Podgorski & Berg (2020b)", "Podgorski & Berg [5]"),
 ("(WHO, 2022)", "(WHO) [1]"),
 (" (Apostol et al., 2022)", " [3]"), ("Apostol et al. (2022)", "Apostol et al. [3]"),
 ("Solis et al. (2020)", "Solis et al. [2]"), (" (Solis et al., 2020)", " [2]"),
 (" (Breiman, 2001)", " [6]"),
 ("Fick & Hijmans (2017)", "Fick & Hijmans [7]"),
 ("Zomer et al. (2008)", "Zomer et al. [8]"),
 ("Trabucco & Zomer (2019)", "Trabucco & Zomer [9]"),
 ("Yamazaki et al. (2017)", "Yamazaki et al. [10]"),
 ("Hengl et al. (2017)", "Hengl et al. [11]"),
 (" (Roberts et al., 2017)", " [12]"),
 (" (Pedregosa et al., 2011)", " [13]"),
 (" (Zadrozny & Elkan, 2002)", " [14]"),
]

DESCRIPTIONS = {
 "precip": "Rain a place gets in a year; more rain flushes groundwater faster.",
 "temp": "Average air temperature over the year; warmer places lose more water to the air.",
 "aridity": "How dry the climate is; higher values mean drier land where arsenic can build up.",
 "pet": "Most water that sun and plants could take from wet ground in a year.",
 "aet": "Water that is really lost to the air, limited by the rain that falls.",
 "alpha_Priestley_Taylor": "Share of the possible water loss that happens; low values mean often-dry soil.",
 "twi": "High values mark flat, low ground where water collects and stays still.",
 "clay_topsoil": "Clay share in the top soil; clay slows water seeping into the ground.",
 "sand_subsoil": "Sand share 2 m down; sandy layers let water and arsenic move easily.",
 "pH_subsoil": "Soil pH 2 m down, stored ×10 (65.6 = pH 6.56); higher pH can free arsenic.",
 "fluvisols": "Chance the soil is a young river deposit, where arsenic often enters groundwater.",
 "As_ppb": "Target: 1 if arsenic is above 10 µg/L (unsafe), 0 if at or below (safe).",
}
T2_WIDTHS = [2250, 1350, 1150, 1250, 1200, 2160]

FOOTER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
 f'<w:ftr xmlns:w="{W_NS}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
 '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
 '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
 '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
 '</w:p></w:ftr>')

def replace_figure(doc, rels, media, caption, png, width_emu=None):
    body = doc.find("</w:sdt>")
    c = doc.find(">" + caption, body)
    must(c > 0, f"caption not found: {caption}")
    d0 = doc.rfind("<w:drawing>", body, c)
    d1 = doc.find("</w:drawing>", d0) + len("</w:drawing>")
    must(d0 > 0 and d1 < c, f"no drawing before {caption}")
    drw = doc[d0:d1]
    rid = re.search(r'r:embed="([^"]+)"', drw).group(1)
    target = re.search(rf'Id="{rid}"[^>]*Target="([^"]+)"', rels) or re.search(rf'Target="([^"]+)"[^>]*Id="{rid}"', rels)
    target = "word/" + target.group(1)
    data = open(png, "rb").read()
    must(target.endswith(".png"), f"{caption}: image part is {target}, expected png")
    media[target] = data
    w, h = png_size(data)
    cx = width_emu or int(re.search(r'<wp:extent cx="(\d+)"', drw).group(1))
    cy = int(cx * h / w)
    drw2 = re.sub(r'(<wp:extent cx=")\d+(" cy=")\d+', rf'\g<1>{cx}\g<2>{cy}', drw)
    drw2 = re.sub(r'(<a:ext cx=")\d+(" cy=")\d+', rf'\g<1>{cx}\g<2>{cy}', drw2)
    drw2 = re.sub(r'<a:srcRect[^>]*/>', '<a:srcRect/>', drw2)
    return doc[:d0] + drw2 + doc[d1:]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("dst")
    ap.add_argument("--fig6", required=True)
    ap.add_argument("--fig13c"); ap.add_argument("--fig14"); ap.add_argument("--fig15"); ap.add_argument("--fig16")
    ap.add_argument("--text")
    a = ap.parse_args()

    zin = zipfile.ZipFile(a.src)
    parts = {n: zin.read(n) for n in zin.namelist()}
    doc = parts["word/document.xml"].decode("utf8")
    rels = parts["word/_rels/document.xml.rels"].decode("utf8")

    s0 = doc.find("<w:sdt>"); s1 = doc.find("</w:sdt>")
    must(doc.count("<w:t>Contents</w:t>", s0, s1) == 1, "TOC title not found")
    doc = doc[:s0] + doc[s0:s1].replace("<w:t>Contents</w:t>", "<w:t>Table of Contents</w:t>") + doc[s1:]

    s1 = doc.find("</w:sdt>") + len("</w:sdt>")
    bg = doc.find("<w:t>I. Background of the Problem</w:t>", s1)
    pstart = doc.rfind("<w:p ", s1, bg)
    gap = doc[s1:pstart]
    must("<w:t" not in gap and "<w:drawing" not in gap, "unexpected content between TOC and section I")
    bm = re.search(r'<w:bookmarkStart w:id="(\d+)" w:name="(_Toc\d+)"/>', gap)
    final = doc[doc.rfind("<w:sectPr"):doc.rfind("</w:sectPr>") + len("</w:sectPr>")]
    first_sect = re.sub(r'<w:sectPr[^>]*>', '<w:sectPr>', final)
    brk = f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/>{first_sect}</w:pPr></w:p>'
    doc = doc[:s1] + brk + doc[pstart:]
    if bm:
        bg = doc.find("<w:t>I. Background of the Problem</w:t>", s1)
        rstart = doc.rfind("<w:r>", s1, bg)
        doc = doc[:rstart] + bm.group(0) + doc[rstart:]
    fs = doc.rfind("<w:sectPr")
    fe = doc.find(">", fs) + 1
    doc = doc[:fe] + '<w:footerReference w:type="default" r:id="rIdV10Ftr"/>' + doc[fe:]
    doc = re.sub(r'(<w:pgMar [^>]*/>)(<w:cols)', r'\1<w:pgNumType w:start="1"/>\2', doc[:]) if doc.count("<w:pgMar ") else doc
    first_idx = doc.find('<w:pgNumType w:start="1"/>')
    if first_idx < doc.rfind("<w:sectPr"):
        doc = doc[:first_idx] + doc[first_idx + len('<w:pgNumType w:start="1"/>'):]
    must(doc.count('<w:pgNumType w:start="1"/>') == 1, "page numbering not set")
    parts["word/footer_v10.xml"] = FOOTER.encode("utf8")
    rels = rels.replace("</Relationships>",
        '<Relationship Id="rIdV10Ftr" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer_v10.xml"/></Relationships>')
    ct = parts["[Content_Types].xml"].decode("utf8")
    if "/word/footer_v10.xml" not in ct:
        ct = ct.replace("</Types>", '<Override PartName="/word/footer_v10.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>')
    parts["[Content_Types].xml"] = ct.encode("utf8")
    s0 = doc.find("<w:sdt>"); s1 = doc.find("</w:sdt>")
    toc = doc[s0:s1]
    first = re.search(r'PAGEREF _Toc\d+ \\h </w:instrText>.*?fldCharType="separate"/></w:r><w:r[^>]*>(?:<w:rPr>(?:(?!</w:rPr>).)*</w:rPr>)?<w:t>(\d+)</w:t>', toc, re.S)
    shift = int(first.group(1)) - 1 if first else 0
    toc = re.sub(r'(PAGEREF _Toc\d+ \\h </w:instrText>.*?fldCharType="separate"/></w:r><w:r[^>]*>(?:<w:rPr>(?:(?!</w:rPr>).)*</w:rPr>)?<w:t>)(\d+)(</w:t>)',
                 lambda m: m.group(1) + str(max(1, int(m.group(2)) - shift)) + m.group(3), toc, flags=re.S)
    doc = doc[:s0] + toc + doc[s1:]
    st = parts["word/settings.xml"].decode("utf8")
    if "<w:updateFields" not in st:
        st = re.sub(r'(<w:settings[^>]*>)', r'\1<w:updateFields w:val="true"/>', st, count=1)
    parts["word/settings.xml"] = st.encode("utf8")

    body = doc.find("</w:sdt>")

    cap = doc.find(">Table 2. Dataset Features and Target<", body)
    t0 = doc.find("<w:tbl>", cap); t1 = doc.find("</w:tbl>", t0) + len("</w:tbl>")
    tbl = doc[t0:t1]
    tbl = re.sub(r'<w:tblGrid>.*?</w:tblGrid>', "<w:tblGrid>" + "".join(f'<w:gridCol w:w="{w}"/>' for w in T2_WIDTHS) + "</w:tblGrid>", tbl, flags=re.S)
    rows = re.findall(r'<w:tr[ >].*?</w:tr>', tbl, re.S)
    must(len(rows) == 13, f"Table 2 has {len(rows)} rows, expected 13")
    new_rows = []
    for i, r in enumerate(rows):
        cells = re.findall(r'<w:tc>.*?</w:tc>', r, re.S)
        must(len(cells) == 5, "Table 2 row without 5 cells")
        cells = [re.sub(r'<w:tcW w:w="\d+"', f'<w:tcW w:w="{w}"', c) for c, w in zip(cells, T2_WIDTHS)]
        key = para_text(cells[0]).split()[0] if para_text(cells[0]).strip() else ""
        if i == 0:
            text, bold = "Description", True
        else:
            must(key in DESCRIPTIONS, f"no description for {key!r}")
            text, bold = DESCRIPTIONS[key], False
        shd = '<w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/>' if i == 0 else ""
        rpr = "<w:rPr>" + ("<w:b/>" if bold else "") + '<w:sz w:val="20"/></w:rPr>'
        newc = (f'<w:tc><w:tcPr><w:tcW w:w="{T2_WIDTHS[5]}" w:type="dxa"/>{shd}</w:tcPr>'
                f'<w:p><w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r></w:p></w:tc>')
        cells.append(newc)
        cells = [re.sub(r'<w:sz w:val="22"/>', '<w:sz w:val="20"/>', c) for c in cells]
        head = r[: r.find("<w:tc>")]; tail = r[r.rfind("</w:tc>") + len("</w:tc>"):]
        if i == 0:  # repeat the header on every page and keep it with the first data row
            must("<w:trPr>" in head, "Table 2 header row has no row properties")
            head = head.replace("<w:trPr>", "<w:trPr><w:tblHeader/>", 1)
            must(all("<w:pPr>" not in c for c in cells), "Table 2 header cell already has paragraph properties")
            cells = [re.sub(r'(<w:p(?: [^>]*)?>)', r'\1<w:pPr><w:keepNext/></w:pPr>', c) for c in cells]
        new_rows.append(head + "".join(cells) + tail)
    for old, new in zip(rows, new_rows):
        tbl = tbl.replace(old, new, 1)
    doc = doc[:t0] + tbl + doc[t1:]

    for label in ("Limitations:", "Recommendations:"):
        pat = re.compile(r'<w:r><w:rPr><w:b/>(?:<w:bCs/>)?</w:rPr><w:t>' + label + r'</w:t></w:r>(<w:r>(?:<w:rPr>(?:(?!</w:rPr>).)*</w:rPr>)?<w:t xml:space="preserve">) ')
        doc, n = pat.subn(r'\1', doc[:])
        must(n == 1, f"label {label} not removed (n={n})")

    body = doc.find("</w:sdt>")
    for old, new in CITES:
        doc, n = replace_text_everywhere(doc, old, new, start=body, stop=doc.rfind("<w:t>XVI. References</w:t>"))
        print(f"  cite {old.strip()!r}: {n}")
    ref_h = doc.rfind("<w:t>XVI. References</w:t>")
    p_end = doc.find("</w:p>", ref_h) + len("</w:p>")
    last_sect = doc.rfind("<w:sectPr")
    old_refs = doc[p_end:last_sect]
    must(old_refs.count("<w:p ") >= 14 and "<w:tbl" not in old_refs and "<w:drawing" not in old_refs, "references block looks wrong")
    out = []
    for i, segs in enumerate(REFS, 1):
        runs = f'<w:r><w:t xml:space="preserve">[{i}]</w:t></w:r><w:r><w:tab/></w:r>'
        for text, it in segs:
            runs += "<w:r>" + ("<w:rPr><w:i/><w:iCs/></w:rPr>" if it else "") + f'<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'
        out.append('<w:p><w:pPr><w:tabs><w:tab w:val="left" w:pos="567"/></w:tabs><w:spacing w:after="120"/>'
                   '<w:ind w:left="567" w:hanging="567"/><w:jc w:val="left"/></w:pPr>' + runs + "</w:p>")
    doc = doc[:p_end] + "".join(out) + doc[last_sect:]

    if a.text:
        for old, new in json.load(open(a.text, encoding="utf8")):
            doc, n = replace_text_everywhere(doc, old, new, start=doc.find("</w:sdt>"))
            print(f"  text {old[:40]!r}: {n}")
            must(n >= 1, f"text not found: {old[:60]}")

    left = re.findall(r'\([A-Z][^()]{0,60}?(?:19|20)\d\d[ab]?\)', para_text(doc[doc.find("</w:sdt>"):ref_h]))
    if left:
        print("  WARNING possible author-year citations left:", left)

    media = {}
    doc = replace_figure(doc, rels, media, "Figure 6. System architecture", a.fig6, width_emu=5943600)
    if a.fig13c:
        doc = replace_figure(doc, rels, media, "Figure 13C. ", a.fig13c)
    for cap_, f in (("Figure 14. ", a.fig14), ("Figure 15. ", a.fig15), ("Figure 16. ", a.fig16)):
        if f:
            doc = replace_figure(doc, rels, media, cap_, f, width_emu=5943600)
    parts.update(media)

    parts["word/document.xml"] = doc.encode("utf8")
    parts["word/_rels/document.xml.rels"] = rels.encode("utf8")
    with zipfile.ZipFile(a.dst, "w", zipfile.ZIP_DEFLATED) as z:
        for n in zin.namelist():
            z.writestr(n, parts[n])
        for n in parts:
            if n not in zin.namelist():
                z.writestr(n, parts[n])
    print("wrote", a.dst)

if __name__ == "__main__":
    main()
