"""Tabulka budov podle čísla stavebního objektu RÚIAN (RUIAN_IBO v 3D modelu).

Podlaží, rok, konstrukce a účel jsou z RÚIAN a průzkumu budov, barva střechy z ortofota.
Barva a materiál fasády nejsou v žádných otevřených datech: odhadnou se podle stáří,
konstrukce a účelu domu (pole `odhad`), pokud je nezná přímo OpenStreetMap.
"""
import csv
import json
import re
from collections import Counter

import numpy as np
import shapely
from PIL import Image, ImageDraw

import ruian
from spolecne import block_bounds, hash_int, polygons_of
from stromy import ortho_path

VYUZITI = {1: "prumysl", 2: "usedlost", 3: "bydleni", 4: "les", 5: "obcanska_vybavenost", 6: "bytovy_dum",
           7: "rodinny_dum", 8: "rekreace", 9: "shromazdovaci", 10: "obchod", 11: "ubytovani", 12: "sklad_vyroba",
           13: "zemedelska", 14: "administrativa", 15: "obcanska_vybavenost", 16: "technicka", 17: "doprava",
           18: "garaz", 19: "jina", 20: "viceucelova", 21: "sklenik"}
KONSTRUKCE = {1: "cihla", 2: "kamen", 3: "kamen_cihla", 4: "panel", 5: "hlina", 6: "drevo", 7: "jine",
              10: "zdivo", 11: "monolit", 41: "panel", 42: "drevo", 43: "panel", 61: "drevo", 62: "drevo",
              63: "drevo", 64: "drevo", 65: "drevo", 66: "drevo"}
PRIZEMI = {"maloobchod": "obchod", "stravování": "restaurace", "služby spotřebitelské": "sluzby",
           "lékař": "lekar", "zubař": "lekar", "pošta": "posta", "kanceláře": "kancelar",
           "škola": "skola", "univerzita": "univerzita", "ubytování": "hotel", "garáž": "garaz",
           "garáž nerezidenční": "garaz", "úřad": "urad", "policie": "policie", "hasiči": "hasici",
           "divadlo": "kultura", "kino": "kultura", "muzeum": "kultura", "galerie": "kultura",
           "velkoobchod": "velkoobchod", "čerpací stanice PHM": "cerpaci_stanice",
           "sportovní zařízení": "sport", "církevní stavba": "kostel"}

# styl: (materiál fasády, barvy)
STYLY = {
    "panelak": ("zateplena_omitka", ["#e8dcc0", "#d9b98a", "#c8d6c0", "#bcd0dd", "#e6c6b0", "#f0ece0",
                                     "#d8cf8e", "#c9a28a", "#b8c4cc", "#e3b86f"]),
    "historicky": ("omitka", ["#e4d3a8", "#d8b98c", "#cdbfa6", "#e9e1cd", "#c9a27e", "#d7c7b0"]),
    "cinzovni": ("omitka", ["#e2d2ac", "#d1b48e", "#c7b49c", "#dfd8c6", "#bfa58c", "#d9c19a", "#b9b4a4"]),
    "funkcionalismus": ("hladka_omitka", ["#efece2", "#e3ded0", "#d8d3c6", "#cfc3a8", "#c9ccc8"]),
    "sorela": ("omitka", ["#d9c9a3", "#c9b184", "#d6c0a0", "#cdbb98"]),
    "socialisticky_zdeny": ("omitka", ["#d6d0c0", "#c8c2b4", "#d9c8a4", "#b9b8b0"]),
    "polistopadovy": ("omitka", ["#eee6d2", "#e7d3b0", "#d8c2a6", "#dfe0da", "#e6c9a0"]),
    "novostavba": ("hladka_omitka", ["#f1efea", "#dcdcd8", "#b9bcbe", "#8c8f92", "#d9d2c4"]),
    "rodinny_dum": ("omitka", ["#efe6d0", "#e8d3a6", "#dcb48c", "#d6dccb", "#cfdbe0", "#f2eee4",
                               "#d9c2b0", "#c9c4b6"]),
    "kancelare": ("sklo_kov", ["#8ea3b0", "#6f8796", "#a7b4ba", "#7c8a90", "#c4c8c8"]),
    "obchod": ("panely", ["#dcdcda", "#c9ccd0", "#e8e6e0", "#a9adb0"]),
    "hala": ("plech", ["#b9bcbd", "#a7aaa8", "#cfd0cc", "#8f969b", "#c2b8a3"]),
    "tovarna_cihlova": ("cihla", ["#9c5a43", "#a8674c", "#8a4f3c"]),
    "kostel": ("omitka_kamen", ["#d9ceb4", "#c8bba0", "#e6ddc8", "#a9937a"]),
    "garaz": ("omitka", ["#b9b4a8", "#a8a49a", "#c7c0b0"]),
    "sklenik": ("sklo", ["#c8dcdc"]),
    "drevostavba": ("drevo", ["#8a6a4a", "#9b7b58", "#6f5540"]),
    "chatka": ("omitka_drevo", ["#d8ccb0", "#a98c66", "#c2b59b", "#8f7355", "#e2ddd0"]),
}


OSM_MATERIAL = {"brick": "cihla", "plaster": "omitka", "concrete": "beton", "glass": "sklo", "metal": "plech",
                "wood": "drevo", "stone": "kamen", "sandstone": "kamen", "timber_framing": "drevo"}


def style_of(use, survey_uses, construction, floors, year, church, central):
    if church:
        return "kostel"
    if use == "garaz" or survey_uses and survey_uses <= {"garáž", "garáž nerezidenční"}:
        return "garaz"
    if use == "sklenik":
        return "sklenik"
    industry = use in ("sklad_vyroba", "zemedelska", "prumysl") or bool(
        survey_uses & {"průmyslová výroba", "sklad, distribuce, logistika"})
    if industry:
        return "tovarna_cihlova" if year and year < 1945 else "hala"
    if survey_uses and survey_uses <= {"zahrádky", "rekreace", "bez využití"} or use == "rekreace" and (floors or 1) <= 1:
        return "chatka"
    if construction == "drevo":
        return "drevostavba"
    if construction == "panel" and (floors or 0) >= 4:
        return "panelak"
    if use in ("rodinny_dum", "rekreace", "usedlost") or (use in ("bytovy_dum", "bydleni", None) and (floors or 2) <= 2):
        return "rodinny_dum"
    if use in ("administrativa",) and year and year >= 1990 and (floors or 0) >= 4:
        return "kancelare"
    if use == "obchod" and year and year >= 1990:
        return "obchod"
    if year is None:
        return "historicky" if central else "socialisticky_zdeny" if (floors or 0) >= 5 else "cinzovni"
    for limit, name in ((1900, "historicky"), (1920, "cinzovni"), (1946, "funkcionalismus"), (1961, "sorela"),
                        (1990, "socialisticky_zdeny"), (2010, "polistopadovy")):
        if year < limit:
            return name
    return "novostavba"


def hex_color(rgb):
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb)


def roof_colors(footprints, block, out):
    """Medián barvy ortofota uvnitř půdorysu (bez nejtmavší třetiny, to jsou stíny)."""
    path = ortho_path(block)
    if path is None:
        return
    img = np.asarray(Image.open(path).convert("RGB"))
    x0, y0, x1, y1 = block_bounds(block)
    res = (x1 - x0) / img.shape[1]
    for code, poly in footprints:
        inner = poly.buffer(-0.8)
        parts = polygons_of(inner if not inner.is_empty else poly)
        if not parts:
            continue
        p = max(parts, key=lambda g: g.area)
        bx0, by0, bx1, by1 = p.bounds
        c0, r0 = max(int((bx0 - x0) / res), 0), max(int((y1 - by1) / res), 0)
        c1, r1 = min(int((bx1 - x0) / res) + 1, img.shape[1]), min(int((y1 - by0) / res) + 1, img.shape[0])
        if c1 - c0 < 2 or r1 - r0 < 2:
            continue
        m = Image.new("1", (c1 - c0, r1 - r0), 0)
        xy = np.asarray(p.exterior.coords)
        ImageDraw.Draw(m).polygon(list(zip((xy[:, 0] - x0) / res - c0, (y1 - xy[:, 1]) / res - r0)), fill=1)
        px = img[r0:r1, c0:c1][np.array(m, dtype=bool)]
        if len(px) < 8:
            continue
        light = px.sum(1)
        px = px[light >= np.percentile(light, 33)]
        out[code] = hex_color(np.median(px, axis=0))


def osm_color(value):
    if not value:
        return None
    v = value.strip().lower()
    if re.fullmatch(r"#[0-9a-f]{6}", v):
        return v
    named = {"white": "#f2f0ea", "yellow": "#e3c66f", "red": "#a8503c", "brown": "#8a6247", "grey": "#9a9a98",
             "gray": "#9a9a98", "black": "#2e2e30", "green": "#7d9a72", "blue": "#6f8fb0", "orange": "#d08a4a",
             "beige": "#ddcfae", "pink": "#dcaaa0"}
    return named.get(v)


def central_area(gj):
    from shapely.geometry import shape
    return next(shape(f["geometry"]) for f in gj["features"] if f["properties"]["nazev"] == "Brno-střed")


def build(blocks, data, gj, outdir):
    registry = ruian.parse()[0]
    survey = {}
    for g, p in data["pruzkum_budov"].items():
        code = p.get("kod_ruian")
        if not code:
            continue
        rec = survey.setdefault(str(int(code)), {"geom": [], "floors": [], "roof": [], "ground": set(), "upper": set()})
        rec["geom"].append(g)
        if p.get("npodl"):
            rec["floors"].append(int(p["npodl"]))
        if p.get("strecha"):
            rec["roof"].append(p["strecha"].strip().replace("stŕecha", "střecha"))
        rec["ground"].update(p[k] for k in ("np1_1f", "np1_2f", "np1_3f", "np1_4f", "np1_5f") if p.get(k))
        if p.get("np2_1f"):
            rec["upper"].add(p["np2_1f"])

    footprints = {code: shapely.union_all(np.array(r["geom"], dtype=object), grid_size=0.05)
                  for code, r in survey.items()}

    # OSM štítky budov (barvy, materiály, kostely, názvy) přiřazené podle polohy
    codes = list(footprints)
    tree = shapely.STRtree(np.array([footprints[c] for c in codes], dtype=object))
    tags_by_code = {}
    for g, t in data["osm_buildings"].items():
        if not any(k in t for k in ("building:colour", "roof:colour", "building:material", "name", "amenity")) \
                and t.get("building") not in ("church", "chapel", "cathedral"):
            continue
        hits = tree.query(g.representative_point(), predicate="within")
        for i in hits[:1]:
            tags_by_code.setdefault(codes[int(i)], {}).update(t)

    colors = {}
    bounds = {b: block_bounds(b) for b in blocks}
    by_block = {b: [] for b in blocks}
    index = {(b[0], b[1]): b for b in bounds}
    for code, poly in footprints.items():
        c = poly.centroid
        key = (int(c.x // 2000), int(c.y // 2000))
        if key in index:
            by_block[index[key]].append((code, poly))
    for b, items in by_block.items():
        roof_colors(items, b, colors)

    central = central_area(gj)
    shapely.prepare(central)
    table = {}
    for code in set(registry) | set(survey):
        reg, sur, tags = registry.get(code, {}), survey.get(code), tags_by_code.get(code, {})
        survey_uses = (sur["ground"] | sur["upper"]) if sur else set()
        floors = max(sur["floors"]) if sur and sur["floors"] else reg.get("podlazi")
        use = VYUZITI.get(reg.get("vyuziti"))
        construction = KONSTRUKCE.get(reg.get("konstrukce"))
        year = reg.get("rok") if reg.get("rok", 0) > 1100 else None
        church = tags.get("building") in ("church", "chapel", "cathedral") or "církevní stavba" in survey_uses
        inner = bool(code in footprints and central.contains(footprints[code].representative_point()))
        style = style_of(use, survey_uses, construction, floors, year, church, inner)
        material, palette = STYLY[style]
        facade = palette[hash_int(code) % len(palette)]
        estimated = ["fasada_barva", "fasada_material"]
        if osm_color(tags.get("building:colour")):
            facade = osm_color(tags["building:colour"])
            estimated.remove("fasada_barva")
        if tags.get("building:material") in OSM_MATERIAL:
            material = OSM_MATERIAL[tags["building:material"]]
            estimated.remove("fasada_material")
        rec = {"podlazi": floors, "rok": year, "konstrukce": construction, "ucel": use,
               "styl": style, "strecha": Counter(sur["roof"]).most_common(1)[0][0] if sur and sur["roof"] else None,
               "strecha_barva": osm_color(tags.get("roof:colour")) or colors.get(code),
               "fasada_barva": facade, "fasada_material": material,
               "prizemi": sorted({PRIZEMI[u] for u in (sur["ground"] if sur else ()) if u in PRIZEMI}) or None,
               "vytah": True if reg.get("vytah") == 1 else None, "nazev": tags.get("name"),
               "odhad": estimated or None}
        table[code] = {k: v for k, v in rec.items() if v is not None}

    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "budovy.json").write_text(json.dumps(table, ensure_ascii=False, separators=(",", ":")),
                                        encoding="utf-8")
    columns = ["ruian_ibo", "podlazi", "rok", "konstrukce", "ucel", "styl", "strecha", "strecha_barva",
               "fasada_barva", "fasada_material", "prizemi", "vytah", "nazev", "odhad"]
    with (outdir / "budovy.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(columns)
        for code, rec in table.items():
            w.writerow([code] + ["|".join(v) if isinstance(v := rec.get(c, ""), list) else v for c in columns[1:]])
    return table
