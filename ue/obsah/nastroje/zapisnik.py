#!/usr/bin/env python3
"""Studijní zápis ke každé kapitole: kapitoly/*.json + zapisnik/doplnky.yaml -> zapisnik/NN-id.json, .pdf a .docx.

    python3 ue/obsah/nastroje/zapisnik.py        # všech 29
    python3 ue/obsah/nastroje/zapisnik.py 06     # jen jedna kapitola

Spouštět po sestav.py. Potřebuje PyYAML, reportlab, python-docx a písmo DejaVu Sans.
"""
import datetime, glob, json, os, random, re, sys
import yaml

import obrazky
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
from reportlab.platypus import CondPageBreak, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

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


# ---------------------------------------------------------------- PDF
def pdf(z, cesta):
    if "DV" not in pdfmetrics.getRegisteredFontNames():
        for n, f in (("DV", "DejaVuSans"), ("DVB", "DejaVuSans-Bold")):
            pdfmetrics.registerFont(TTFont(n, f"/usr/share/fonts/truetype/dejavu/{f}.ttf"))
        pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB", italic="DV", boldItalic="DVB")
    modra = colors.HexColor("#" + MODRA)
    s = lambda n, **a: ParagraphStyle(n, **{**dict(fontName="DV", fontSize=10.5, leading=15.5, alignment=TA_LEFT, spaceAfter=5), **a})
    T, M = s("t"), s("m", fontSize=9.5, leading=13.5)
    H0 = s("h0", fontName="DVB", fontSize=19, leading=24, textColor=modra, spaceAfter=2)
    H1 = s("h1", fontName="DVB", fontSize=13.5, leading=17, textColor=modra, spaceBefore=12, spaceAfter=6, keepWithNext=1)
    H2 = s("h2", fontName="DVB", fontSize=11, leading=14, spaceBefore=8, spaceAfter=4, keepWithNext=1)
    H3 = s("h3", fontName="DVB", spaceBefore=4, spaceAfter=1, keepWithNext=1)
    B = s("b", leftIndent=12, bulletIndent=2, spaceAfter=2)
    OB = s("o", fontSize=9, leading=12, textColor=colors.HexColor("#555555"), alignment=1, spaceAfter=10)
    PR = s("p", leftIndent=8, borderPadding=5, backColor=colors.HexColor("#EEF4FA"), spaceBefore=3, spaceAfter=9)
    e = lambda t: INDEX.sub(r"\1<sub>\2</sub>", re.sub(r"&lt;(/?b)&gt;", r"<\1>", t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")))
    P = lambda t, st=T, **a: Paragraph(e(t), st, **a)
    x = [P(nadpis(z), H0), P(f"Městská část {z['mestska_cast']}", M), P("Co po kapitole umíš", H1)]
    x += [P(c, B, bulletText="•") for c in z["cile"]]
    x.append(P("Výklad", H1))
    for t in z["temata"]:
        o = t["obrazek"]
        w, h = 16.6 * cm, 16.6 * cm * o["vyska"] / 16
        x.append(CondPageBreak(h + 3 * cm))
        x += [P(t["nazev"], H2), Image(os.path.join(CIL, o["soubor"]), width=w, height=h), P(o["popisek"], OB)]
        for c in t["vyklad"]:
            x.append(KeepTogether([P(c["nazev"], H3), P(c["text"])] + ([P("<b>Příklad:</b> " + c["priklad"], PR)] if c.get("priklad") else [])))
    x.append(P("Vzorce", H1))
    tab = Table([[P("<b>Co se počítá</b>", M), P("<b>Vzorec</b>", M), P("<b>Význam značek</b>", M)]] + [[P(v["nazev"], M), P(f"<b>{v['vzorec']}</b>", M), P(legenda(v), M)] for v in z["vzorce"]],
                colWidths=[4.3 * cm, 5.2 * cm, 7.5 * cm], repeatRows=1)
    tab.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B8C4D0")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE8F3")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    x.append(tab)
    if z["priklady"]:
        for i, q in enumerate(z["priklady"], 1):
            x.append(KeepTogether([P("Řešené příklady", H1)] * (i == 1) + [P(f"{i}. {q['zadani']}", H3)] + [P(k, B, bulletText="•") for k in q["postup"]] + [P(f"<b>Výsledek: {q['vysledek']}</b>")]))
    x.append(P("Bezpečnost", H1))
    x += [P(c, B, bulletText="!") for c in z["bezpecnost"]]
    x.append(P("Shrnutí", H1))
    x += [P(c, B, bulletText="•") for c in z["shrnuti"]]
    for i, q in enumerate(z["otazky"], 1):
        x.append(KeepTogether([P("Otázky k opakování", H1)] * (i == 1) + [P(f"{i}. {q['text']}", H3)] + [P(f"{'abcd'[j]}) {m}", B) for j, m in enumerate(q["moznosti"])]))

    SimpleDocTemplate(cesta, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.9 * cm, title=nadpis(z), author="", lang="cs", invariant=1).build(x)


# ---------------------------------------------------------------- Word
def docx(z, cesta):
    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    d.core_properties.title, d.core_properties.author, d.core_properties.language = nadpis(z), "", "cs-CZ"
    d.core_properties.created = d.core_properties.modified = datetime.datetime(2026, 1, 1)
    st = d.styles
    for n, v in (("Normal", 11.5), ("Title", 22), ("Heading 1", 15), ("Heading 2", 12.5), ("Heading 3", 11)):
        f = st[n].font
        f.name, f.size = "Calibri", Pt(v)
        rf = st[n].element.get_or_add_rPr().get_or_add_rFonts()
        for a in list(rf.attrib):
            if "heme" in a:
                del rf.attrib[a]
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), "Calibri")
        if n != "Normal":
            f.color.rgb = RGBColor.from_string("222222" if n == "Heading 3" else MODRA)
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "cs-CZ")
    st["Normal"].element.get_or_add_rPr().append(lang)
    st["Normal"].paragraph_format.space_after = Pt(4)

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
    d.add_paragraph(nadpis(z), style="Title")
    P(f"Městská část {z['mestska_cast']}")
    d.add_heading("Co po kapitole umíš", 1)
    for c in z["cile"]:
        P(c, "List Bullet")
    d.add_heading("Výklad", 1)
    for t in z["temata"]:
        d.add_heading(t["nazev"], 2)
        o = t["obrazek"]
        d.add_picture(os.path.join(CIL, o["soubor"]), width=Cm(16.6))
        d.paragraphs[-1].paragraph_format.keep_with_next = True
        p = P(o["popisek"])
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.runs[0].font.size = Pt(9)
        for c in t["vyklad"]:
            d.add_heading(c["nazev"], 3)
            P(c["text"])
            if c.get("priklad"):
                P("<b>Příklad:</b> " + c["priklad"]).paragraph_format.left_indent = Cm(0.7)
    d.add_heading("Vzorce", 1)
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
        d.add_heading("Řešené příklady", 1)
        for i, q in enumerate(z["priklady"], 1):
            d.add_heading(f"{i}. {q['zadani']}", 3)
            for k in q["postup"]:
                P(k, "List Bullet")
            P(f"<b>Výsledek: {q['vysledek']}</b>")
    d.add_heading("Bezpečnost", 1)
    for c in z["bezpecnost"]:
        P(c, "List Bullet")
    d.add_heading("Shrnutí", 1)
    for c in z["shrnuti"]:
        P(c, "List Bullet")
    d.add_heading("Otázky k opakování", 1)
    for i, q in enumerate(z["otazky"], 1):
        d.add_heading(f"{i}. {q['text']}", 3)
        for j, m in enumerate(q["moznosti"]):
            p = P(f"{'abcd'[j]}) {m}")
            p.paragraph_format.left_indent = Cm(0.7)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.keep_with_next = j < 3
    d.save(cesta)


if __name__ == "__main__":
    seznam = []
    for c in glob.glob(os.path.join(KOREN, "kapitoly", "[0-9]*.json")):
        z = zapis(json.load(open(c, encoding="utf-8")))
        seznam.append({a: z[a] for a in ("id", "poradi", "nazev", "pdf", "docx")})
        if sys.argv[1:] and z["id"][:2] not in sys.argv[1:]:
            continue
        zaklad = os.path.join(CIL, z["id"])
        for i, t in enumerate(z["temata"]):
            soubor = f"obrazky/{z['id'][:2]}-{i}.png"
            popisek, vyska = obrazky.nakresli((z["id"][:2], i), os.path.join(CIL, soubor))
            t["obrazek"] = {"soubor": soubor, "popisek": popisek, "vyska": vyska}
        json.dump(z, open(zaklad + ".json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        pdf(z, zaklad + ".pdf")
        docx(z, zaklad + ".docx")
    json.dump(sorted(seznam, key=lambda z: z["poradi"]), open(os.path.join(CIL, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
