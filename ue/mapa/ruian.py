"""Registr RÚIAN (ČÚZK): vytáhne z výměnného souboru budovy a hranice zahrad.

Soubor má přes 500 MB XML, proto se čte proudově a výsledek se uloží do mapa_zdroje.
"""
import json
import xml.etree.ElementTree as ET
import zipfile

from spolecne import SRC, log, save_bytes

BUILDING_FIELDS = {"PocetPodlazi": "podlazi", "DruhKonstrukceKod": "konstrukce",
                   "ZpusobVyuzitiKod": "vyuziti", "VybaveniVytahemKod": "vytah"}


def parse():
    buildings_file, gardens_file = SRC / "ruian_budovy.json", SRC / "ruian_zahrady.json"
    if buildings_file.exists() and gardens_file.exists():
        return json.loads(buildings_file.read_bytes()), json.loads(gardens_file.read_bytes())
    log("čtu RÚIAN (pár minut)…")
    buildings, gardens = {}, []
    with zipfile.ZipFile(SRC / "ruian_brno.xml.zip") as z, z.open(z.infolist()[0]) as f:
        for _ev, el in ET.iterparse(f, events=("end",)):
            tag = el.tag.rsplit("}", 1)[-1]
            if tag not in ("StavebniObjekt", "Parcela") or not len(el):
                continue
            kids = {c.tag.rsplit("}", 1)[-1]: c for c in el}
            if tag == "StavebniObjekt" and "Kod" in kids:
                rec = {}
                for source, target in BUILDING_FIELDS.items():
                    if source in kids and kids[source].text:
                        rec[target] = int(kids[source].text)
                if "Dokonceni" in kids and kids["Dokonceni"].text:
                    rec["rok"] = int(kids["Dokonceni"].text[:4])
                if rec:
                    buildings[kids["Kod"].text] = rec
            elif tag == "Parcela" and "Geometrie" in kids:
                kind = kids.get("DruhPozemkuKod")
                if kind is not None and kind.text == "5":           # zahrada
                    for sub in kids["Geometrie"]:
                        if not sub.tag.endswith("}OriginalniHranice"):
                            continue
                        for pos in sub.iter():
                            if pos.tag.endswith("}posList") and pos.text:
                                v = [float(x) for x in pos.text.split()]
                                if len(v) >= 4:
                                    gardens.append([v[i:i + 2] for i in range(0, len(v) - 1, 2)])
            el.clear()
    save_bytes(buildings_file, json.dumps(buildings).encode())
    save_bytes(gardens_file, json.dumps(gardens).encode())
    log(f"  RÚIAN: {len(buildings)} budov, {len(gardens)} hranic zahrad")
    return buildings, gardens
