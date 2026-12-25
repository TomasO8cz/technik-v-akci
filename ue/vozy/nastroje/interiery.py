"""Rozvržení interiérů podle typu (x v metrech od zádi, stejně jako u karoserie; články v pořadí od předního).
Výšky podlah a počty sedadel vedle sebe odpovídají typu, přesné rozmístění sedadel je zjednodušené. Klíče viz interier.py."""

INTERIERY = {}
I = INTERIERY


def silnicni(zd, st, pr, delka, zadni=None, **k):
    """Nízkopodlažní autobus a trolejbus: zadní lavice za posledními dveřmi zd, prostor pro kočárky proti dveřím st, kabina u dveří pr."""
    o = dict(typ_kabiny="bus", sed={"L": 2, "R": 2}, tyc="zluta")
    o.update(k)
    lav = [(zd - .62, y, 0) for y in (-.90, -.45, 0, .45, .90)]
    vz = (-1, zd - .08)                              # vedle zadní lavice žádná další sedadla
    zad = dict(podlaha=[(-1, zd - .08, .78), (zd - .08, 40, .36)], navic=lav, stani={"L": [vz] + ([st] if zadni is None else []), "R": [vz]}, **o)
    if zadni is None:
        return [dict(zad, kabina=pr)]
    return [dict(podlaha=[(0, 40, .36)], kabina=pr, stani={"L": [st]}, **o), zad]


# trolejbusy a městské autobusy
I["32tr"] = silnicni(1.20, (5.6, 7.3), 10.10, 12)
I["tns12"] = silnicni(1.20, (5.6, 7.3), 10.10, 12)
I["ns12"] = silnicni(1.20, (5.6, 7.3), 10.10, 12)
I["ns18"] = silnicni(1.20, (12.4, 14.1), 16.85, 18.75, 7)
I["uw12"] = silnicni(.95, (4.5, 6.3), 9.98, 12)
I["uw12d"] = silnicni(.95, (4.5, 6.3), 9.98, 12)
I["uw18"] = silnicni(.95, (11.2, 13.0), 15.90, 17.9, 7.1)
I["nbg12"] = silnicni(1.21, (4.5, 6.3), 10.56, 12.2)
I["31tr"] = silnicni(1.21, (11.1, 12.9), 17.14, 18.75, 7)
I["ur18"] = silnicni(.98, (11.7, 13.3), 16.14, 18, 7.5)
I["26tr"] = silnicni(.96, (4.9, 6.5), 10.16, 12)
I["ur18e6"] = silnicni(1.08, (10.3, 12.0), 16.16, 18, 7)
I["27tr"] = silnicni(1.08, (10.3, 12.0), 16.16, 18, 7)
I["citelis"] = silnicni(.95, (5.4, 7.1), 10.05, 12)
# linkové vozy: vzadu za středními dveřmi zvýšená podlaha
I["crossway"] = [dict(podlaha=[(-1, 3.9, .86), (3.9, 4.25, .61), (4.25, 40, .36)], kabina=10.15, typ_kabiny="bus", sed={"L": 2, "R": 2}, sedak="sedak2", tyc="zluta",
                      schody=[(.28, .36), (.26, .61)], stani={"L": [(-1, 1.2), (4.4, 6.2)], "R": [(-1, 1.2)]}, navic=[(.62, y, 0) for y in (-.90, -.45, 0, .45, .90)])]
I["icn95"] = [dict(podlaha=[(-1, 3.75, .86), (3.75, 4.1, .61), (4.1, 40, .36)], kabina=7.80, typ_kabiny="bus", sed={"L": 2, "R": 2}, sedak="sedak2", tyc="zluta",
                   stani={"L": [(-1, 1.2), (4.2, 5.8)], "R": [(-1, 1.2)]}, navic=[(.62, y, 0) for y in (-.90, -.45, 0, .45, .90)])]

# nízkopodlažní šaliny
I["13t"] = [
    dict(podlaha=[(0, 40, .46)], kabina=29.06, sed={"L": 1, "R": 2}),
    dict(podlaha=[(0, 40, .36)], sed={"L": 2, "R": 1}),
    dict(podlaha=[(0, 40, .46)], sed={"L": 1, "R": 2}),
    dict(podlaha=[(0, 40, .36)], sed={"L": 2, "R": 1}),
    dict(podlaha=[(0, 40, .46)], sed={"L": 1, "R": 2}),
]
I["45t"] = [
    dict(podlaha=[(0, 40, .36)], kabina=29.12, sed={"L": 2, "R": 2}, skrin_z=.76),
    dict(podlaha=[(0, 40, .36)], sed={"L": 2, "R": 2}, skrin_z=.76),
    dict(podlaha=[(0, 40, .36)], kabina=29.12, sed={"L": 2, "R": 2}, skrin_z=.76),
]
I["evo2"] = [
    dict(podlaha=[(0, 40, .42)], kabina=21.62, sed={"L": 2, "R": 1}, stani={"L": [(15.0, 16.9)]}, jemne=True),
    dict(podlaha=[(0, 40, .42)], sed={"L": 2, "R": 1}, stani={"L": [(6.5, 8.3)]}, jemne=True),
]


# šaliny Tatra a jejich přestavby
def tatra(podlaha, **k):
    st = max(z for _, _, z in podlaha)
    o = dict(podlaha=podlaha, sed={"L": 1, "R": 1}, tyc="oranzova", sedak="sedak3", pult_mat="int_stena", pult=.46, ridic_x=.36, ridic_y=.10, pruchod=.52,
             schody=[(.30, .36), (.28, round((.36 + st) / 2, 2))])
    o.update(k)
    return o


def snizena(a, b, v=.86):
    """Vysoká podlaha s nízkou částí mezi a..b a jedním mezischodem na každé straně."""
    m = round((v + .36) / 2, 2)
    return [(-1, a - .32, v), (a - .32, a, m), (a, b, .36), (b, b + .32, m), (b + .32, 40, v)]


I["t3"] = [tatra([(-1, 40, .90)], kabina=12.98, kabina_l=12.02, tyc="tyc", sedak="sedak", skorepina="sedak")]
I["t6a5"] = [tatra([(-1, 40, .90)], kabina=13.72, kabina_l=12.72, tyc="oranzova", sedak="sed_skorepina")]
I["variolf"] = [tatra(snizena(5.6, 9.4), kabina=14.06, kabina_l=13.02)]
I["variolf2"] = [tatra(snizena(13.3, 16.9), kabina=21.59, kabina_l=20.58), tatra(snizena(5.6, 9.4))]
I["kt8"] = [tatra([(-1, 40, .90)], kabina=29.13, sed={"L": 1, "R": 1}, ridic_x=.30), tatra(snizena(13.4, 16.9, .90)), tatra([(-1, 40, .90)], kabina=29.13, ridic_x=.30)]
I["kt8n"] = [tatra([(-1, 40, .90)], kabina=29.00, sedak="sedak"), tatra(snizena(13.4, 16.9, .90), sedak="sedak"), tatra([(-1, 40, .90)], kabina=29.00, sedak="sedak")]
_k3 = dict(schody=[(.30, .30), (.28, .58)])
I["k3rn"] = [tatra([(-1, 40, .86)], kabina=27.25, kabina_l=26.22, **_k3), tatra(snizena(12.4, 15.9), **_k3), tatra([(-1, 40, .86)], **_k3)]
I["anitra"] = [
    tatra([(0, 14.62, .36), (14.62, 14.94, .61), (14.94, 40, .86)], kabina=18.42, sedak="sedak", pult=.60, ridic_x=.42, pruchod=.60),
    tatra([(0, 40, .36)], sed={"L": 1, "R": 2}, sedak="sedak", pruchod=.60),
    tatra([(-1, 5.23, .86), (5.23, 5.55, .61), (5.55, 40, .36)], sedak="sedak", pruchod=.60),
]
