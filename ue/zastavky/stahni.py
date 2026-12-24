#!/usr/bin/env python3
"""Stáhne podklady pro zastávky do .cache/ (jen co chybí; --refresh stáhne znovu).

OpenStreetMap (ODbL) přes Overpass, lavičky a koše z data.brno.cz (CC BY 4.0),
jízdní řád GTFS IDS JMK od KORDIS (CC BY 4.0). Jen standardní knihovna.
"""
import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".cache")
sys.path.insert(0, os.path.join(HERE, "..", "dpmb"))
import build_dpmb as B  # noqa: E402

UA = {"User-Agent": "technik-v-akci-stops/1.0"}
BBOX = "49.09,16.42,49.31,16.73"
OVERPASS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
QUERIES = {
    # zastávky, nástupiště a přístřešky
    "osm_stops": f"""[out:json][timeout:240];
(
  nwr["highway"="bus_stop"]({BBOX});
  nwr["public_transport"~"^(platform|stop_position|station)$"]({BBOX});
  nwr["railway"~"^(tram_stop|platform|platform_edge)$"]({BBOX});
  nwr["highway"="platform"]({BBOX});
  nwr["amenity"="shelter"]({BBOX});
);
out body geom;""",
    # osy kolejí a silnic (kvůli natočení a hranám nástupišť)
    "osm_ways": f"""[out:json][timeout:240];
(
  way["railway"="tram"]({BBOX});
  way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|living_street|service|busway|bus_guideway|pedestrian|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link|road)$"]({BBOX});
);
out tags geom;""",
    # co stojí kolem zastávek
    "osm_around": f"""[out:json][timeout:240];
(
  node["highway"="bus_stop"]({BBOX});
  node["railway"="tram_stop"]({BBOX});
  node["public_transport"~"platform|stop_position"]({BBOX});
)->.s;
(
  way(around.s:20)["barrier"~"fence|guard_rail|handrail"];
  node(around.s:20)["amenity"~"bench|waste_basket|vending_machine"];
);
out body geom;""",
}
CITY = "https://services6.arcgis.com/fUWVlHWZNxUvTUh8/arcgis/rest/services/{}/FeatureServer/0/query"
CITY_LAYERS = {"brno_lavicky": "mobiliar_nabytek_a_vybaveni", "brno_kose": "odpadkove_kose"}


def get(url, data=None, timeout=300):
    req = urllib.request.Request(url, data=data, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def overpass(query):
    last = None
    for attempt in range(3):
        for url in OVERPASS:
            try:
                d = json.loads(get(url, urllib.parse.urlencode({"data": query}).encode()))
                if d.get("remark", "").startswith("runtime error"):
                    raise RuntimeError(d["remark"])
                return d
            except Exception as e:  # zrcadlo neodpovídá, zkusit další
                last = e
                print(f"  {url}: {e}", flush=True)
        time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"Overpass nejde: {last}")


def city(layer):
    feats, off = [], 0
    while True:
        q = urllib.parse.urlencode(dict(where="1=1", outFields="*", f="geojson", outSR=4326,
                                        resultOffset=off, resultRecordCount=2000))
        d = json.loads(get(CITY.format(layer) + "?" + q))
        got = d["features"]
        feats += got
        off += len(got)
        if not got or not (d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")):
            return {"type": "FeatureCollection", "features": feats}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)

    def need(name):
        p = os.path.join(CACHE, name)
        return p if a.refresh or not os.path.exists(p) else None

    for name, q in QUERIES.items():
        p = need(name + ".json")
        if p:
            d = overpass(q)
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            print(name, len(d["elements"]), flush=True)
    for name, layer in CITY_LAYERS.items():
        p = need(name + ".geojson")
        if p:
            d = city(layer)
            json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            print(name, len(d["features"]), flush=True)
    if a.refresh and os.path.exists(os.path.join(CACHE, "gtfs.zip")):
        os.remove(os.path.join(CACHE, "gtfs.zip"))
    B.fetch_gtfs(CACHE)
    print("hotovo")


if __name__ == "__main__":
    main()
