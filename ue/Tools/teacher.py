"""Vyrobí přehled učiva pro učitele (jeden soubor HTML, dá se vytisknout).

Spuštění:  python Tools/teacher.py "cesta/Pro učitele.html"
Bere stejná data, která čte hra (Content/Data/obsah).
"""
import html
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "Content" / "Data" / "obsah"

STYLE = """
body{font:11pt/1.45 "Segoe UI",Arial,sans-serif;max-width:190mm;margin:10mm auto;padding:0 6mm;color:#111}
h1{font-size:20pt;margin:0 0 4mm}h2{font-size:15pt;border-bottom:2px solid #c2560c;margin-top:12mm}
h3{font-size:12pt;margin:6mm 0 2mm}.meta{color:#555}.q{margin:4mm 0;break-inside:avoid}
ol{margin:1mm 0 1mm 6mm}li.ok{font-weight:600}li.ok::after{content:" ✓";color:#15803d}
.why{color:#333;margin:1mm 0}.check{color:#666;font-size:9.5pt}table{border-collapse:collapse;width:100%}
td,th{border:1px solid #bbb;padding:1.5mm 2mm;text-align:left;vertical-align:top}
a{color:#1d4ed8;word-break:break-all}
@media print{h2{break-before:page}body{margin:0}}
"""


def text(value):
    """Uvozí HTML; z textů učiva zůstane jen tučné písmo."""
    escaped = html.escape(str(value))
    return re.sub(r"&lt;(/?)b&gt;", r"<\1b>", escaped)


def items(values):
    return "<ul>" + "".join(f"<li>{text(v)}</li>" for v in values) + "</ul>"


def chapter(c):
    out = [f'<h2 id="{html.escape(c["id"])}">{c["poradi"]}. {text(c["mestska_cast"])}: {text(c["nazev"])}</h2>',
           f'<p class="meta">{text(c["tema"])}</p><p>{text(c.get("popis", ""))}</p>']
    if c.get("rvp"):
        out.append("<h3>Vazba na RVP</h3>" + items(c["rvp"]))
    if c.get("cile"):
        out.append("<h3>Co se žák naučí</h3>" + items(c["cile"]))
    out.append("<h3>Zakázky</h3><table><tr><th>Zakázka</th><th>Zadání</th></tr>")
    for m in c["mise"]:
        out.append(f'<tr><td>{text(m["nazev"])}</td><td>{text(m.get("problem", ""))}</td></tr>')
    out.append("</table>")
    out.append(f'<h3>Otázky ({len(c["otazky"])})</h3>')
    for q in c["otazky"]:
        right = int(q.get("spravna", 0))
        options = "".join(f'<li{" class=ok" if i == right else ""}>{text(o)}</li>' for i, o in enumerate(q["moznosti"]))
        out.append(f'<div class="q"><div class="check">{html.escape(q["id"])} · {text(q.get("tema", ""))} · ☐ zkontrolováno</div>'
                   f'<div><b>{text(q["text"])}</b></div><ol type="a">{options}</ol>'
                   f'<div class="why">{text(q.get("vysvetleni", ""))}</div></div>')
    if c.get("zdroje"):
        out.append("<h3>Zdroje</h3><ul>")
        for s in c["zdroje"]:
            if isinstance(s, dict):
                url = s.get("url", "")
                link = f' <a href="{html.escape(url)}">{html.escape(url)}</a>' if url.startswith("http") else ""
                out.append(f'<li>{text(s.get("nazev") or s.get("text", ""))}{link}</li>')
            else:
                out.append(f"<li>{text(s)}</li>")
        out.append("</ul>")
    return "".join(out)


def main(target):
    index = json.loads((DATA / "index.json").read_text(encoding="utf-8"))
    chapters = [json.loads((DATA / k["soubor"]).read_text(encoding="utf-8")) for k in index["kapitoly"] if k.get("soubor")]
    questions = sum(len(c["otazky"]) for c in chapters)
    missions = sum(len(c["mise"]) for c in chapters)
    toc = "".join(f'<tr><td>{c["poradi"]}</td><td><a href="#{html.escape(c["id"])}">{text(c["mestska_cast"])}</a></td>'
                  f'<td>{text(c["tema"])}</td><td>{len(c["otazky"])}</td></tr>' for c in chapters)
    page = (
        '<!DOCTYPE html><html lang="cs"><head><meta charset="utf-8"><title>Technik v akci – přehled pro učitele</title>'
        f"<style>{STYLE}</style></head><body><h1>Technik v akci – přehled učiva pro učitele</h1>"
        f"<p>{len(chapters)} kapitol, {missions} zakázek, {questions} otázek pro 3. ročník elektro oborů. "
        "Správná odpověď je označená ✓, ve hře se pořadí možností míchá.</p>"
        "<p><b>Učivo připravila umělá inteligence. Před použitím ve výuce ho musí zkontrolovat učitel.</b> "
        "Hra není schválená ministerstvem ani jinou institucí; o vhodnosti pro výuku rozhoduje škola.</p>"
        f"<table><tr><th>č.</th><th>Městská část</th><th>Téma</th><th>Otázek</th></tr>{toc}</table>"
        + "".join(chapter(c) for c in chapters) + "</body></html>"
    )
    Path(target).write_text(page, encoding="utf-8")
    print(f"přehled pro učitele: {len(chapters)} kapitol, {questions} otázek -> {target}")


if __name__ == "__main__":
    main(sys.argv[1])
