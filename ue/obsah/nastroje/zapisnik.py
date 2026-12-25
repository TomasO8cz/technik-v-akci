#!/usr/bin/env python3
"""Studijní zápis ke každé kapitole: kapitoly/*.json + zapisnik/doplnky.yaml -> zapisnik/NN-id.json, .pdf a .docx.

    python3 ue/obsah/nastroje/zapisnik.py        # všech 29
    python3 ue/obsah/nastroje/zapisnik.py 06     # jen jedna kapitola

Spouštět po sestav.py. Potřebuje PyYAML, reportlab, python-docx a písmo DejaVu Sans.
"""
import datetime, glob, json, os, random, re, sys
import yaml
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CIL = os.path.join(KOREN, "zapisnik")
D = yaml.safe_load(open(os.path.join(CIL, "doplnky.yaml"), encoding="utf-8"))
PRIBEH = re.compile(r"SidiVolt|Stopa:|Finále:|V Kníničkách")
INDEX = re.compile(r"\b([A-Za-zΔ])_([A-Za-zΔ]+)\b")   # X_L se v dokumentu píše s dolním indexem
PRIKLADU, OTAZEK = 8, 12
MODRA = "1F4E79"


def cisty(t):
    return re.sub(r"</?b>", "", t)


def veliciny(vzorec, zn):
    """Značky použité ve vzorci s významem a jednotkou."""
    klice = sorted(zn, key=len, reverse=True)
    vyraz = "|".join(rf"(?<![^\W\d_]){re.escape(k)}(?!(?!²)[^\W\d_]|[₀-₉ₑᵢᵣₘ_])" if k != "ⁿ" else "ⁿ" for k in klice)
    nalez = list(dict.fromkeys(re.findall(vyraz, vzorec)))
    return [{"znacka": "n" if k == "ⁿ" else k, "nazev": zn[k][0], "jednotka": zn[k][1]} for k in nalez]


def rovnomerne(polozky, pocet):
    """Vybere nejvýš pocet položek střídavě z témat a vrátí je v původním pořadí."""
    temata = {}
    for x in polozky:
        temata.setdefault(x["tema"], []).append(x)
    vyber = []
    while len(vyber) < pocet and any(temata.values()):
        for s in temata.values():
            if s and len(vyber) < pocet:
                vyber.append(s.pop(0)["id"])
    return [x for x in polozky if x["id"] in vyber]


def zapis(k):
    d = D["kapitoly"][k["id"][:2]]
    zn = {**D["znacky"], **d.get("znacky", {})}
    temata = list(dict.fromkeys(c["tema"] for c in k["vyklad"]))
    vzorce = []
    for r in d["vzorce"]:
        nazev, v = r.split(" | ")
        vzorce.append({"nazev": nazev, "vzorec": v, "veliciny": veliciny(v, zn)})
    shrnuti = list(dict.fromkeys(n for m in k["mise"] for n in m["poznamky"] if not PRIBEH.search(n)))
    priklady = rovnomerne([q for q in k["otazky"] if q.get("postup")], PRIKLADU)
    pouzite = {q["id"] for q in priklady}
    otazky = []
    for q in rovnomerne([q for q in k["otazky"] if q["id"] not in pouzite], max(OTAZEK, 2 * len(temata))):
        p = list(range(4))
        random.Random("zapis-" + q["id"]).shuffle(p)
        otazky.append({"id": q["id"], "tema": q["tema"], "text": q["text"].replace("srovnání v zápisníku", "srovnání"), "moznosti": [q["moznosti"][i] for i in p],
                       "spravna": p.index(q["spravna"]), "vysvetleni": q["vysvetleni"]})
    return {"id": k["id"], "poradi": k["poradi"], "nazev": k["tema"], "mestska_cast": k["mestska_cast"], "cile": k["cile"],
            "temata": [{"nazev": t, "vyklad": [{a: c[a] for a in ("id", "nazev", "text", "priklad") if c.get(a)} for c in k["vyklad"] if c["tema"] == t]} for t in temata],
            "vzorce": vzorce,
            "priklady": [{"id": q["id"], "zadani": q["text"], "postup": q["postup"], "vysledek": q["moznosti"][q["spravna"]], "vysvetleni": q["vysvetleni"]} for q in priklady],
            "bezpecnost": d["bezpecnost"], "shrnuti": shrnuti, "otazky": otazky,
            "pdf": k["id"] + ".pdf", "docx": k["id"] + ".docx"}


def nadpis(z):
    return f"{z['poradi']}. {z['nazev']}"


def legenda(v):
    return "; ".join(f"{x['znacka']} … {x['nazev']}" + ("" if x["jednotka"] == "bez jednotky" else f" ({x['jednotka']})") for x in v["veliciny"])


def moznosti(q):
    """Krátké možnosti na jeden řádek, střední do dvou sloupců (tabulátor), dlouhé pod sebe."""
    m = [f"{'abcd'[j]}) {x}" for j, x in enumerate(q["moznosti"])]
    if sum(map(len, m)) <= 85:
        return [("\u00a0" * 5 + " ").join(x.replace(" ", "\u00a0") for x in m)]
    return ["\t".join(m[:2]), "\t".join(m[2:])] if max(map(len, m)) <= 46 else m


POZN = "Studijní zápis ze hry Technik v akci. Před použitím ve výuce ho má zkontrolovat učitel."


# ---------------------------------------------------------------- PDF
def pdf(z, cesta):
    if "DV" not in pdfmetrics.getRegisteredFontNames():
        for n, f in (("DV", "DejaVuSans"), ("DVB", "DejaVuSans-Bold")):
            pdfmetrics.registerFont(TTFont(n, f"/usr/share/fonts/truetype/dejavu/{f}.ttf"))
        pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB", italic="DV", boldItalic="DVB")
    modra = colors.HexColor("#" + MODRA)
    s = lambda n, **a: ParagraphStyle(n, **{**dict(fontName="DV", fontSize=9.2, leading=12.1, alignment=TA_LEFT, spaceAfter=2.5), **a})
    T, M = s("t"), s("m", fontSize=8.6, leading=11.2)
    H0 = s("h0", fontName="DVB", fontSize=20, leading=25, textColor=modra, spaceAfter=4)
    H1 = s("h1", fontName="DVB", fontSize=12.5, leading=16, textColor=colors.white, backColor=modra, borderPadding=(3, 6, 4, 6), leftIndent=6, rightIndent=6, spaceBefore=13, spaceAfter=8, keepWithNext=1)
    H3 = s("h3", fontName="DVB", fontSize=9.8, textColor=modra, spaceBefore=6, spaceAfter=1, keepWithNext=1)
    B = s("b", leftIndent=16, bulletIndent=2, spaceAfter=1.5)
    PR = s("p", leftIndent=8, borderPadding=3, backColor=colors.HexColor("#EEF4FA"), spaceBefore=2, spaceAfter=6)
    e = lambda t: INDEX.sub(r"\1<sub>\2</sub>", re.sub(r"&lt;(/?b)&gt;", r"<\1>", t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")))
    P = lambda t, st=T, **a: Paragraph(e(t), st, **a)
    def volby(r):
        if "\t" not in r[0]:
            return [P(m, B) for m in r]
        t = Table([[P(m, B) for m in x.split("\t")] for x in r], colWidths=[8.8 * cm] * 2)
        t.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
        return [t]
    oddil = lambda n: [P(n, H1)]
    x = [P(nadpis(z), H0), P(f"Městská část {z['mestska_cast']}", M), P("Co po kapitole umíš", H1)]
    x += [P(c, B, bulletText="•") for c in z["cile"]]
    for t in z["temata"]:
        x += oddil(t["nazev"])
        for c in t["vyklad"]:
            x.append(KeepTogether([P(c["nazev"], H3), P(c["text"])] + ([P("<b>Příklad:</b> " + c["priklad"], PR)] if c.get("priklad") else [])))
    x += oddil("Vzorce")
    tab = Table([[P("<b>Co se počítá</b>", M), P("<b>Vzorec</b>", M), P("<b>Význam značek</b>", M)]] + [[P(v["nazev"], M), P(f"<b>{v['vzorec']}</b>", M), P(legenda(v), M)] for v in z["vzorce"]],
                colWidths=[4.4 * cm, 5 * cm, 8 * cm], repeatRows=1)
    tab.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B8C4D0")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE8F3")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    x.append(tab)
    if z["priklady"]:
        x += oddil("Řešené příklady")
        for i, q in enumerate(z["priklady"], 1):
            x.append(KeepTogether([P(f"{i}. {q['zadani']}", H3)] + [P(" ".join(q["postup"]) + f" <b>Výsledek: {q['vysledek']}</b>")]))
    x += oddil("Shrnutí")
    x += [P(c, B, bulletText="•") for c in z["shrnuti"]]
    x.append(KeepTogether([P("Bezpečnost", H1)] + [P(c, B, bulletText="!") for c in z["bezpecnost"]]))
    x += oddil("Otázky k opakování")
    for i, q in enumerate(z["otazky"], 1):
        x.append(KeepTogether([P(f"{i}. {q['text']}", H3)] + volby(moznosti(q))))
    x += oddil("Řešení otázek")
    for i, q in enumerate(z["otazky"], 1):
        x.append(P(f"<b>{i}. {'abcd'[q['spravna']]})</b> {q['vysvetleni']}", M))

    def pata(c, d):
        c.setFont("DV", 7.5)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(1.8 * cm, 0.9 * cm, POZN)
    SimpleDocTemplate(cesta, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm, topMargin=1.4 * cm, bottomMargin=1.6 * cm, title=nadpis(z), author="Technik v akci", lang="cs", invariant=1).build(x, onFirstPage=pata, onLaterPages=pata)


# ---------------------------------------------------------------- Word
def docx(z, cesta):
    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.6)
    sec.top_margin = sec.bottom_margin = Cm(1.4)
    d.core_properties.title, d.core_properties.author, d.core_properties.language = nadpis(z), "Technik v akci", "cs-CZ"
    d.core_properties.created = d.core_properties.modified = datetime.datetime(2026, 1, 1)
    st = d.styles
    for n, v in (("Normal", 10), ("Title", 20), ("Heading 1", 13), ("Heading 2", 12), ("Heading 3", 10.5)):
        f = st[n].font
        f.name, f.size = "Calibri", Pt(v)
        rf = st[n].element.get_or_add_rPr().get_or_add_rFonts()
        for a in list(rf.attrib):
            if "heme" in a:
                del rf.attrib[a]
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), "Calibri")
        if n != "Normal":
            f.color.rgb = RGBColor.from_string("FFFFFF" if n == "Heading 1" else MODRA)
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "cs-CZ")
    st["Normal"].element.get_or_add_rPr().append(lang)
    st["Normal"].paragraph_format.space_after = Pt(3)
    st["Normal"].paragraph_format.line_spacing = 1.0
    st["List Bullet"].paragraph_format.space_after = Pt(1)
    for n, a, b in (("Heading 1", 10, 5), ("Heading 3", 5, 0)):
        st[n].paragraph_format.space_before, st[n].paragraph_format.space_after = Pt(a), Pt(b)
    pruh = OxmlElement("w:shd")
    for a, b in (("val", "clear"), ("color", "auto"), ("fill", MODRA)):
        pruh.set(qn("w:" + a), b)
    ppr = st["Heading 1"].element.get_or_add_pPr()
    ppr.insert_element_before(pruh, "w:tabs", "w:spacing", "w:ind", "w:jc", "w:outlineLvl")

    def text(p, t):
        for i, c in enumerate(re.split(r"</?b>", t)):
            for j, u in enumerate(INDEX.sub("\\1\0\\2\0", c).split("\0")):
                if u:
                    r = p.add_run(u)
                    r.bold = bool(i % 2)
                    if j % 2:
                        r.font.subscript = True
        return p
    P = lambda t, styl=None: text(d.add_paragraph(style=styl), t)

    def oddil(n):
        d.add_heading(n, 1)
    d.add_paragraph(nadpis(z), style="Title")
    P(f"Městská část {z['mestska_cast']}")
    d.add_heading("Co po kapitole umíš", 1)
    for c in z["cile"]:
        P(c, "List Bullet")
    for t in z["temata"]:
        oddil(t["nazev"])
        for c in t["vyklad"]:
            d.add_heading(c["nazev"], 3)
            P(c["text"])
            if c.get("priklad"):
                P("<b>Příklad:</b> " + c["priklad"]).paragraph_format.left_indent = Cm(0.7)
    oddil("Vzorce")
    tab = d.add_table(1, 3, style="Table Grid")
    tab.autofit = False
    for r in [("<b>Co se počítá</b>", "<b>Vzorec</b>", "<b>Význam značek</b>")] + [(v["nazev"], f"<b>{v['vzorec']}</b>", legenda(v)) for v in z["vzorce"]]:
        bunky = tab.rows[0].cells if r[0].startswith("<b>") else tab.add_row().cells
        for b, t, s in zip(bunky, r, (4.3, 5.2, 7.5)):
            b.width = Cm(s)
            text(b.paragraphs[0], t)
    for r in tab.rows:
        r._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    h = OxmlElement("w:tblHeader")
    tab.rows[0]._tr.get_or_add_trPr().append(h)
    if z["priklady"]:
        oddil("Řešené příklady")
        for i, q in enumerate(z["priklady"], 1):
            d.add_heading(f"{i}. {q['zadani']}", 3)
            P(" ".join(q["postup"]) + f" <b>Výsledek: {q['vysledek']}</b>")
    oddil("Shrnutí")
    for c in z["shrnuti"]:
        P(c, "List Bullet")
    d.add_heading("Bezpečnost", 1)
    for c in z["bezpecnost"]:
        P(c, "List Bullet")
    oddil("Otázky k opakování")
    for i, q in enumerate(z["otazky"], 1):
        d.add_heading(f"{i}. {q['text']}", 3)
        radky = moznosti(q)
        for j, m in enumerate(radky):
            p = P(m)
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(9))
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.keep_with_next = j < len(radky) - 1
    oddil("Řešení otázek")
    for i, q in enumerate(z["otazky"], 1):
        P(f"<b>{i}. {'abcd'[q['spravna']]})</b> {q['vysvetleni']}")
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.add_run(POZN).font.size = Pt(8)
    d.save(cesta)


if __name__ == "__main__":
    seznam = []
    for c in glob.glob(os.path.join(KOREN, "kapitoly", "[0-9]*.json")):
        z = zapis(json.load(open(c, encoding="utf-8")))
        seznam.append({a: z[a] for a in ("id", "poradi", "nazev", "pdf", "docx")})
        if sys.argv[1:] and z["id"][:2] not in sys.argv[1:]:
            continue
        zaklad = os.path.join(CIL, z["id"])
        json.dump(z, open(zaklad + ".json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        pdf(z, zaklad + ".pdf")
        docx(z, zaklad + ".docx")
    json.dump(sorted(seznam, key=lambda z: z["poradi"]), open(os.path.join(CIL, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
