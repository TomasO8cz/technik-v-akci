"""Rozměry a tvar 20 nejčastějších aut v Brně (a kombi verze Octavie).

Délka, šířka, výška, rozvor a přední převis jsou zaokrouhlené výrobní údaje dané generace.
Profil z boku (kapota, čelní sklo, střecha, záď) je kreslený od oka tak, aby byl model k poznání,
a není to přesná kopie karoserie. Všechny vzdálenosti `d` se měří od předního nárazníku dozadu,
výšky od vozovky, vše v metrech.
"""


def auto(id, nazev, generace, styl, L, W, H, WB, FO, R, kapota, celni, strecha, zadni_hrana, zadni_sklo, zad, nos, pas,
         okna, predek, paprsky=5, **k):
    if styl == "hatch":          # sklo pátých dveří končí těsně před nárazníkem, jinak auto vypadá jako sedan
        zadni_sklo = (L - 0.08, zadni_sklo[1])
        zad = zadni_sklo[1] - 0.05
    d = dict(id=id, nazev=nazev, generace=generace, styl=styl, L=L, W=W, H=H, WB=WB, FO=FO, R=R,
             cowl=kapota, rf=celni, vrchol=strecha, rr=zadni_hrana, rw=zadni_sklo, tail=zad, nose=nos, belt=pas,
             okna=okna, predek=predek, paprsky=paprsky, sklon=0.20, clear=0.16, plast=False, liziny=False,
             pneu=0.205, deck=None)
    d.update(k)
    return d


# okna = (B sloupek, konec bočního skla nahoře, konec dole, konec zadního trojúhelníku nebo None)
VSECHNA = [
    auto("octavia", "Škoda Octavia", "III (2013–2020), liftback", "liftback", 4.659, 1.814, 1.461, 2.686, 0.93, 0.316,
         (1.40, 0.99), (2.25, 1.405), (2.75, 1.461), (3.35, 1.405), (4.32, 1.085), 1.03, 0.70, (0.96, 1.05),
         (2.62, 3.50, 3.92, None), "skoda"),
    auto("octavia_kombi", "Škoda Octavia Combi", "III (2013–2020), kombi", "kombi", 4.659, 1.814, 1.465, 2.686, 0.93,
         0.316, (1.40, 0.99), (2.25, 1.405), (2.90, 1.465), (4.18, 1.415), (4.58, 1.10), 1.04, 0.70, (0.96, 1.06),
         (2.62, 3.55, 3.62, 4.22), "skoda", liziny=True),
    auto("fabia", "Škoda Fabia", "III (2014–2021), hatchback", "hatch", 3.992, 1.732, 1.467, 2.470, 0.83, 0.298,
         (1.12, 0.99), (1.95, 1.42), (2.40, 1.467), (3.50, 1.40), (3.88, 1.05), 0.98, 0.70, (0.96, 1.07),
         (2.30, 3.22, 3.36, None), "skoda", pneu=0.185),
    auto("golf", "Volkswagen Golf", "VII (2012–2019), hatchback", "hatch", 4.255, 1.799, 1.452, 2.637, 0.88, 0.316,
         (1.28, 0.97), (2.10, 1.40), (2.60, 1.452), (3.68, 1.385), (4.12, 1.05), 1.00, 0.69, (0.94, 1.03),
         (2.45, 3.36, 3.46, None), "vw", paprsky=10),
    auto("superb", "Škoda Superb", "III (2015–2023), liftback", "liftback", 4.861, 1.864, 1.468, 2.841, 0.95, 0.332,
         (1.48, 0.99), (2.35, 1.42), (2.85, 1.468), (3.55, 1.405), (4.48, 1.105), 1.05, 0.72, (0.96, 1.05),
         (2.70, 3.80, 4.05, None), "skoda", paprsky=10, pneu=0.215),
    auto("passat", "Volkswagen Passat Variant", "B8 (2014–2023), kombi", "kombi", 4.767, 1.832, 1.477, 2.791, 0.89,
         0.325, (1.43, 0.98), (2.30, 1.415), (2.95, 1.477), (4.30, 1.42), (4.69, 1.08), 1.02, 0.69, (0.95, 1.05),
         (2.64, 3.56, 3.64, 4.32), "vw", paprsky=5, pneu=0.215, liziny=True),
    auto("focus", "Ford Focus", "III (2011–2018), hatchback", "hatch", 4.358, 1.823, 1.484, 2.648, 0.92, 0.316,
         (1.30, 0.98), (2.15, 1.43), (2.65, 1.484), (3.70, 1.41), (4.22, 1.09), 1.04, 0.70, (0.95, 1.10),
         (2.50, 3.32, 3.48, 3.82), "ford"),
    auto("i30", "Hyundai i30", "GD (2012–2017), hatchback", "hatch", 4.300, 1.780, 1.470, 2.650, 0.89, 0.316,
         (1.28, 0.98), (2.12, 1.42), (2.60, 1.470), (3.68, 1.40), (4.17, 1.07), 1.01, 0.70, (0.95, 1.09),
         (2.47, 3.30, 3.42, 3.76), "hyundai"),
    auto("kodiaq", "Škoda Kodiaq", "I (2016–2023), SUV", "suv", 4.697, 1.882, 1.676, 2.791, 0.92, 0.356,
         (1.38, 1.15), (2.15, 1.615), (2.80, 1.676), (4.22, 1.63), (4.63, 1.22), 1.15, 0.88, (1.12, 1.22),
         (2.52, 3.48, 3.54, 4.15), "skoda", paprsky=5, pneu=0.235, clear=0.20, plast=True, liziny=True),
    auto("megane", "Renault Mégane", "III (2008–2016), hatchback", "hatch", 4.295, 1.808, 1.471, 2.641, 0.90, 0.315,
         (1.27, 0.98), (2.15, 1.42), (2.60, 1.471), (3.60, 1.41), (4.18, 1.06), 1.00, 0.70, (0.96, 1.09),
         (2.50, 3.34, 3.56, None), "renault"),
    auto("ceed", "Kia Ceed", "II (2012–2018), hatchback", "hatch", 4.310, 1.780, 1.470, 2.650, 0.90, 0.316,
         (1.27, 0.98), (2.14, 1.42), (2.62, 1.470), (3.66, 1.40), (4.18, 1.07), 1.00, 0.70, (0.95, 1.08),
         (2.48, 3.30, 3.44, 3.76), "kia", paprsky=7),
    auto("rapid", "Škoda Rapid", "liftback (2012–2019)", "liftback", 4.483, 1.706, 1.461, 2.602, 0.87, 0.300,
         (1.30, 0.98), (2.12, 1.415), (2.62, 1.461), (3.30, 1.40), (4.17, 1.08), 1.02, 0.69, (0.95, 1.04),
         (2.46, 3.38, 3.64, None), "skoda", pneu=0.185),
    auto("karoq", "Škoda Karoq", "(2017–), SUV", "suv", 4.382, 1.841, 1.603, 2.638, 0.86, 0.335,
         (1.28, 1.10), (2.05, 1.555), (2.60, 1.603), (3.86, 1.55), (4.31, 1.18), 1.10, 0.84, (1.07, 1.17),
         (2.40, 3.28, 3.34, 3.84), "skoda", paprsky=5, pneu=0.215, clear=0.19, plast=True, liziny=True),
    auto("astra", "Opel Astra", "J (2009–2015), hatchback", "hatch", 4.419, 1.814, 1.510, 2.685, 0.97, 0.322,
         (1.36, 1.00), (2.25, 1.455), (2.70, 1.510), (3.72, 1.43), (4.30, 1.10), 1.04, 0.72, (0.97, 1.12),
         (2.58, 3.40, 3.62, None), "opel"),
    auto("yaris", "Toyota Yaris", "III (2011–2020), hatchback", "hatch", 3.950, 1.695, 1.510, 2.510, 0.79, 0.290,
         (0.98, 1.01), (1.85, 1.46), (2.30, 1.510), (3.44, 1.43), (3.84, 1.08), 1.00, 0.72, (0.97, 1.10),
         (2.16, 3.08, 3.20, None), "toyota", paprsky=8, pneu=0.175),
    auto("mondeo", "Ford Mondeo", "Mk4 (2007–2014), kombi", "kombi", 4.830, 1.886, 1.512, 2.850, 0.97, 0.322,
         (1.40, 0.99), (2.35, 1.455), (2.95, 1.512), (4.26, 1.46), (4.73, 1.10), 1.03, 0.71, (0.96, 1.08),
         (2.70, 3.68, 3.74, 4.34), "ford", pneu=0.215, liziny=True),
    auto("clio", "Renault Clio", "IV (2012–2019), hatchback", "hatch", 4.062, 1.731, 1.448, 2.589, 0.84, 0.300,
         (1.15, 0.98), (2.02, 1.41), (2.45, 1.448), (3.48, 1.38), (3.95, 1.05), 0.99, 0.68, (0.95, 1.10),
         (2.35, 3.20, 3.46, None), "renault", paprsky=8, pneu=0.185),
    auto("bmw3", "BMW řada 3", "F30 (2012–2019), sedan", "sedan", 4.624, 1.811, 1.429, 2.810, 0.77, 0.318,
         (1.52, 0.95), (2.36, 1.385), (2.80, 1.429), (3.36, 1.38), (3.98, 1.085), 0.99, 0.68, (0.92, 1.02),
         (2.68, 3.38, 3.68, None), "bmw", paprsky=10, pneu=0.215, deck=(4.54, 1.055)),
    auto("felicia", "Škoda Felicia", "(1994–2001), hatchback", "hatch", 3.855, 1.635, 1.415, 2.450, 0.79, 0.282,
         (1.10, 0.93), (1.90, 1.37), (2.40, 1.415), (3.42, 1.365), (3.74, 0.99), 0.92, 0.66, (0.90, 0.96),
         (2.28, 3.14, 3.24, None), "felicia", paprsky=6, pneu=0.165),
    auto("scala", "Škoda Scala", "(2019–), hatchback", "hatch", 4.362, 1.793, 1.471, 2.649, 0.88, 0.315,
         (1.28, 0.99), (2.12, 1.42), (2.65, 1.471), (3.74, 1.40), (4.25, 1.09), 1.03, 0.70, (0.96, 1.07),
         (2.48, 3.42, 3.56, 3.84), "skoda", paprsky=5),
    auto("transporter", "Volkswagen Transporter / Multivan", "T5 (2003–2015), osobní verze", "van", 4.892, 1.904, 1.970,
         3.000, 0.90, 0.335, (0.95, 1.22), (1.66, 1.895), (2.60, 1.970), (4.72, 1.945), (4.85, 1.30), 1.22, 0.90,
         (1.15, 1.18), (2.10, 3.42, 3.42, 4.56), "vw", pneu=0.215, sklon=0.09, clear=0.18),
]

# Barvy laku a jejich váha v provozu (odhad, registr barvy po modelech nezveřejňuje).
BARVY = [
    ("bila", "#e9eaec", 22), ("stribrna", "#a9adb2", 19), ("seda", "#585c61", 17), ("cerna", "#141416", 17),
    ("modra", "#1e3f73", 11), ("cervena", "#9e1616", 9), ("zelena", "#25503a", 2), ("hneda", "#4f3a2c", 2),
    ("zluta", "#d9a514", 1),
]
