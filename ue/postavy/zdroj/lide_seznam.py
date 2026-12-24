"""Seznam náhodných lidí. Všichni jsou smyšlení, obličeje a postavy vznikají z posuvníků MakeHuman (náhodně, ale vždy stejně)."""
import random
VRCH, SPODEK = 2, 3
DZINY = {"z": ("female_casualsuit01", SPODEK), "m": ("male_casualsuit06", SPODEK)}; LEGINY = ("female_sportsuit01", SPODEK); KAPSACE = ("cortu_cargo_pants", None); VLNA = ("toigo_wool_pants", None); SVETR = ("toigo_fisherman_sweater", None); POLO = ("namuhekam_male_polo_shirt", None)
BRYLE = "spamrakuen_tbm_glasses_frames_01"
TVARE = [("nose/nose-scale-horiz-incr", .5), ("nose/nose-scale-horiz-decr", .5), ("nose/nose-hump-incr", .5), ("nose/nose-point-up", .5), ("nose/nose-scale-vert-incr", .35), ("nose/nose-volume-incr", .4), ("chin/chin-width-incr", .6), ("chin/chin-width-decr", .5), ("chin/chin-height-incr", .4), ("chin/chin-prominent-incr", .5),
         ("head/head-round", .6), ("head/head-oval", .6), ("head/head-square", .5), ("head/head-triangular", .4), ("head/head-fat-incr", .5), ("head/head-scale-horiz-decr", .3), ("mouth/mouth-scale-horiz-incr", .4), ("mouth/mouth-scale-horiz-decr", .3), ("mouth/mouth-upperlip-height-incr", .5), ("forehead/forehead-scale-vert-incr", .4), ("forehead/forehead-temple-decr", .4)]


def telo(r, g, vek, w=None, m=None, rasa="caucasian"):
    return dict(gender=g, age=vek, weight=w if w is not None else round(r.uniform(.40, .66), 2), muscle=m if m is not None else round(r.uniform(.42, .60), 2), race=rasa, cup=round(r.uniform(.25, .5), 2), proportions=round(r.uniform(.5, .75), 2))


def _tvar(r):
    return [(t, round(w * r.uniform(.4, 1), 2)) for t, w in r.sample(TVARE, 5)] + [("mouth/mouth-angles-up", round(r.uniform(.15, .5), 2))]


def C(typ, g, vek, kuze, saty, boty, vlasy=None, sezona="zima", **k):
    return dict(typ=typ, g=g, vek=vek, kuze=kuze, saty=saty, boty=boty, vlasy=vlasy, sezona=sezona, **k)


P = lambda typ, **k: dict(typ=typ, **k)
PROSIVKA = P("prosivka", hem=.87, out=.022); PROSIVKA_D = P("prosivka", out=.020, sukne=.64); KABAT = P("kabat", out=.015, sukne=.56); KABAT_K = P("kabat", hem=.84, out=.015); MIKINA = P("mikina", hem=.89, out=.012); BUNDA = P("bunda", hem=.86, out=.017); BUNDA_D = P("bunda", out=.017, sukne=.72)
Zj, Mj = [DZINY["z"]], [DZINY["m"]]; KUL = dict(bambule=False); BAM = dict(bambule=True); BOB = ["toigo_blunt_bob", "toigo_blunt_bob_with_bangs", "toigo_curled_under_bob", "toigo_inverted_bob", "toigo_inverted_bob_with_bangs"]
BA = dict(batoh=dict()); BAc = dict(batoh=dict(barva="antracit", druha="seda")); TA = dict(taska=dict()); TAc = dict(taska=dict(barva="cerna")); KA = dict(taska=dict(vel=(.20, .07, .15), strana=1, z=.96)); Fa, Ma, De = 0., 1., .6

LIDE = {
    # ženy
    "Zena01": C("zena", Fa, .45, "z1", Zj, "toigo_ankle_boots_female", "long01", plast=PROSIVKA, cepice=BAM, sala=dict()),
    "Zena02": C("zena", Fa, .50, "z2", [LEGINY], "toigo_ankle_boots_female", BOB[0], plast=KABAT, sala=dict(), doplnky=KA),
    "Zena03": C("zena", Fa, .55, "z3", [VLNA], "shoes03", BOB[2], plast=PROSIVKA_D, doplnky=TA),
    "Zena04": C("zena", Fa, .47, "z1", Zj, "shoes06", "ponytail01", plast=BUNDA, kapuce=True, doplnky=BA),
    "Zena05": C("zena", Fa, .42, "z2", [LEGINY], "shoes05", "braid01", plast=PROSIVKA, cepice=KUL),
    "Zena06": C("zena", Fa, .58, "z3", Zj, "toigo_ankle_boots_female", BOB[3], plast=KABAT_K, sala=dict(), doplnky=TA),
    "Zena07": C("zena", Fa, .50, "z5", Zj, "shoes06", BOB[4], plast=PROSIVKA, doplnky=BAc, rasa="asian"),
    "Zena08": C("zena", Fa, .48, "z6", Zj, "toigo_ankle_boots_female", "afro01", plast=BUNDA_D, sala=dict(), rasa="african"),
    "Zena09": C("zena", Fa, .46, "z2", [("female_casualsuit01", None)], "shoes05", "long01", "lehke", doplnky=KA),
    "Zena10": C("zena", Fa, .56, "z3", [("female_elegantsuit01", None)], "toigo_ankle_boots_female", BOB[3], "lehke", hole_nohy=True, bryle=BRYLE, doplnky=TA),
    "Zena11": C("zena", Fa, .50, "z1", [SVETR, DZINY["z"]], "toigo_ankle_boots_female", "bob01", "lehke", doplnky=KA),
    "Zena12": C("zena", Fa, .52, "z2", [("toigo_female_double-breasted_suit", None)], "shoes03", BOB[1], "lehke", doplnky=TAc),
    "Zena13": C("zena", Fa, .44, "z5", [("female_casualsuit01", VRCH), LEGINY], "shoes05", "ponytail01", "lehke", rasa="asian"),
    "Zena14": C("zena", Fa, .60, "z3", [VLNA], "shoes03", BOB[0], plast=KABAT, cepice=KUL, sala=dict(), telo_w=.72),
    "Zena15": C("zena", Fa, .53, "z1", Zj, "toigo_ankle_boots_female", BOB[2], plast=BUNDA, cepice=BAM, doplnky=TA, telo_w=.70),
    "Zena16": C("zena", Fa, .46, "z2", Zj, "shoes06", BOB[4], plast=MIKINA, kapuce=True, bryle=BRYLE, sezona="lehke"),
    # muži
    "Muz01": C("muz", Ma, .47, "m1", Mj, "shoes02", "short04", plast=PROSIVKA, cepice=KUL),
    "Muz02": C("muz", Ma, .50, "m2", Mj, "shoes06", "short02", plast=BUNDA, kapuce=True, doplnky=BAc),
    "Muz03": C("muz", Ma, .60, "m3", [VLNA], "shoes03", "short01", plast=KABAT, sala=dict(), doplnky=TAc),
    "Muz04": C("muz", Ma, .55, "m5", [KAPSACE], "shoes02", "short03", plast=BUNDA, cepice=KUL),
    "Muz05": C("muz", Ma, .45, "m2", Mj, "shoes05", "culturalibre_hair_05", plast=PROSIVKA, doplnky=BA),
    "Muz06": C("muz", Ma, .62, "m3", Mj, "shoes02", None, plast=BUNDA_D, cepice=KUL, telo_w=.78),
    "Muz07": C("muz", Ma, .50, "m7", [VLNA], "shoes06", "short04", plast=KABAT_K, bryle=BRYLE, doplnky=TA, rasa="asian"),
    "Muz08": C("muz", Ma, .48, "m8", Mj, "shoes05", "afro01", plast=PROSIVKA, sala=dict(), rasa="african"),
    "Muz09": C("muz", Ma, .46, "m1", [("male_casualsuit06", None)], "shoes05", "short02", "lehke", doplnky=BA),
    "Muz10": C("muz", Ma, .56, "m5", [POLO, KAPSACE], "shoes02", "short01", "lehke", telo_w=.70),
    "Muz11": C("muz", Ma, .53, "m2", [("male_casualsuit03", None)], "shoes01", "short04", "lehke", bryle=BRYLE, doplnky=TA),
    "Muz12": C("muz", Ma, .58, "m3", [("male_elegantsuit01", None)], "shoes03", "short02", "lehke", doplnky=TAc),
    "Muz13": C("muz", Ma, .52, "m1", [("male_casualsuit05", None)], "shoes02", "short03", "lehke"),
    "Muz14": C("muz", Ma, .49, "m5", [SVETR, DZINY["m"]], "shoes01", "culturalibre_hair_05", "lehke"),
    "Muz15": C("muz", Ma, .57, "m7", [("male_casualsuit03", VRCH), KAPSACE], "shoes02", "short04", "lehke", rasa="asian", telo_w=.68),
    "Muz16": C("muz", Ma, .44, "m2", [KAPSACE], "shoes06", "short04", plast=MIKINA, kapuce=True, cepice=dict(jak="ksilt", color="latka"), sezona="lehke"),
    # senioři
    "Seniorka01": C("seniorka", Fa, .90, "z4", [VLNA], "shoes03", BOB[2], plast=KABAT, sala=dict(), doplnky=TA),
    "Seniorka02": C("seniorka", Fa, .86, "z4", [VLNA], "toigo_ankle_boots_female", BOB[0], plast=PROSIVKA_D, cepice=KUL, telo_w=.70),
    "Seniorka03": C("seniorka", Fa, .82, "z4", [("female_elegantsuit01", None)], "shoes03", BOB[0], "lehke", hole_nohy=True, bryle=BRYLE),
    "Seniorka04": C("seniorka", Fa, .94, "z4", [VLNA], "shoes03", "short02", plast=BUNDA_D, klobouk="fedora01", doplnky=KA),
    "Senior01": C("senior", Ma, .90, "m4", [VLNA], "shoes03", None, plast=KABAT, klobouk="fedora01", sala=dict()),
    "Senior02": C("senior", Ma, .84, "m6", [KAPSACE], "shoes02", "short02", plast=BUNDA, cepice=KUL),
    "Senior03": C("senior", Ma, .88, "m4", [SVETR, VLNA], "shoes01", None, "lehke", bryle=BRYLE),
    "Senior04": C("senior", Ma, .80, "m6", [VLNA], "shoes03", None, plast=BUNDA_D, klobouk="jujube_newsboy_cap", doplnky=TAc, telo_w=.72),
    # děti
    "Holka01": C("holka", De - .2, .17, "z2", Zj, "shoes06", BOB[0], plast=PROSIVKA, cepice=BAM, doplnky=BA),
    "Holka02": C("holka", De - .2, .20, "z1", [LEGINY], "toigo_ankle_boots_female", "braid01", plast=PROSIVKA_D, sala=dict()),
    "Holka03": C("holka", De - .2, .18, "z5", Zj, "shoes05", BOB[1], plast=MIKINA, kapuce=True, doplnky=BA, sezona="lehke", rasa="asian"),
    "Holka04": C("holka", De - .2, .15, "z2", [("female_casualsuit01", None)], "shoes05", "ponytail01", "lehke"),
    "Kluk01": C("kluk", De + .2, .17, "m2", Mj, "shoes06", "short04", plast=PROSIVKA, cepice=BAM, doplnky=BA),
    "Kluk02": C("kluk", De + .2, .20, "m1", [KAPSACE], "shoes05", "culturalibre_hair_05", plast=BUNDA, kapuce=True, doplnky=BA),
    "Kluk03": C("kluk", De + .2, .15, "m1", [("male_casualsuit06", None)], "shoes05", "short02", "lehke"),
    "Kluk04": C("kluk", De + .2, .19, "m8", Mj, "shoes06", "afro01", plast=MIKINA, kapuce=True, sezona="lehke", rasa="african"),
    # studenti
    "Student01": C("student", Ma, .34, "m2", Mj, "shoes05", "culturalibre_hair_05", plast=MIKINA, kapuce=True, doplnky=dict(batoh=dict(), sluchatka="tyrkys"), sezona="lehke"),
    "Student02": C("student", Ma, .36, "m1", [KAPSACE], "shoes06", "short04", plast=PROSIVKA, cepice=KUL, doplnky=BAc),
    "Studentka01": C("student", Fa, .35, "z1", Zj, "shoes05", "long01", plast=MIKINA, kapuce=True, doplnky=BA, sezona="lehke"),
    "Studentka02": C("student", Fa, .37, "z2", [LEGINY], "shoes06", BOB[3], plast=BUNDA, cepice=BAM, sala=dict(), doplnky=BAc),
    # povolání (bez skutečných znaků a nápisů)
    "RidicMHD01": C("ridic", Ma, .60, "m3", [POLO, VLNA], "shoes03", "short01", "vzdy", doplnky=dict(vesta=("namornicka", "namornicka"), visacka=("modra", 1.20))),
    "RidicMHD02": C("ridic", Fa, .55, "z3", [POLO, VLNA], "shoes03", BOB[3], "vzdy", doplnky=dict(vesta=("namornicka", "namornicka"), visacka=("modra", 1.20))),
    "Revizor01": C("revizor", Ma, .57, "m5", [VLNA], "shoes03", "short02", "vzdy", plast=BUNDA, doplnky=dict(visacka=("cervena", 1.20), taska=dict(barva="cerna"))),
    "Revizor02": C("revizor", Fa, .52, "z2", [VLNA], "shoes03", "ponytail01", "vzdy", plast=BUNDA, doplnky=dict(visacka=("cervena", 1.20), taska=dict(barva="cerna"))),
    "Prodavac01": C("prodavac", Ma, .46, "m1", [("male_casualsuit06", None)], "shoes05", "short04", "vzdy", doplnky=dict(zastera="latka")),
    "Prodavac02": C("prodavac", Fa, .53, "z3", [("female_casualsuit01", None)], "shoes05", BOB[4], "vzdy", doplnky=dict(zastera="latka")),
    "Straznik01": C("straznik", Ma, .54, "m2", [KAPSACE], "shoes03", "short02", "vzdy", plast=P("bunda", hem=.90, out=.015), cepice=dict(jak="ksilt", color="namornicka", visor="cerna"), doplnky=dict(pas=(1.14,), opasek=.96)),
    "Straznik02": C("straznik", Fa, .50, "z1", [KAPSACE], "shoes03", "ponytail01", "vzdy", plast=P("bunda", hem=.90, out=.015), cepice=dict(jak="ksilt", color="namornicka", visor="cerna"), doplnky=dict(pas=(1.14,), opasek=.955)),
    "Delnik01": C("delnik", Ma, .55, "m5", [("male_worksuit01", None)], "shoes02", "short02", "vzdy", cepice=dict(jak="prilba", color="bila"), doplnky=dict(vesta=("reflex_oranz", "odraz"))),
    "Delnik02": C("delnik", Ma, .50, "m1", [SVETR, KAPSACE], "shoes02", "short04", "vzdy", cepice=dict(jak="prilba", color="zluta"), doplnky=dict(vesta=("reflex_zluta", "odraz")), telo_w=.66),
    "Delnik03": C("delnik", Fa, .52, "z3", [SVETR, KAPSACE], "shoes02", "ponytail01", "vzdy", cepice=dict(jak="prilba", color="oranzova"), doplnky=dict(vesta=("reflex_oranz", "odraz"))),
}
for i, (k, s) in enumerate(LIDE.items()):
    r = random.Random(1000 + i); g, v = s.pop("g"), s.pop("vek"); s["telo"] = telo(r, g, v, s.pop("telo_w", None), None, s.pop("rasa", "caucasian")); s["tvar"] = _tvar(r); s["oko"] = "brown" if s["kuze"] in ("m7", "m8", "z5", "z6") else r.choice(["brown", "blue", "blue", "green", "grey"]); s["id"] = k
    if s["telo"]["gender"] < .3: s["sirka"] = .96; s["zvlast"] = {"head": 1.03}
    if s["typ"] in ("holka", "kluk"): s["telo"].update(cup=0., weight=round(r.uniform(.42, .56), 2), muscle=.45); s["zvlast"] = {"head": 1.13}; s["sirka"] = .93

# ---------------------------------------------------------------- barvy pro hru (sRGB; hra je losuje, textura je v těch místech šedá)
VLASY_B = dict(bezne=["1c1613", "2a1d15", "3b2a1e", "4d3524", "5f432b", "7a5636", "9a7347", "b8925c", "7d3b20"], tmave=["14100f", "1c1613", "241a16"], sede=["8d8983", "a9a5a0", "c4c0ba", "dad7d1"], barevne=["7b3fa0", "2f7f8f", "c04a78", "a03028"])
VRCH_B = dict(zima=["1e2126", "2b3140", "24304e", "3a4048", "5a5f66", "3f4a35", "5b5636", "6e2430", "8c2f2f", "a8662b", "b98a3a", "2f5a5f", "3d6e8c", "7c6a58", "b8a98f", "d9d4c8", "6b4a6e", "a34d63"], lehke=["f0efea", "d5d8db", "2a2d33", "24406b", "4f7fa8", "8fb0c4", "4b6b4a", "a8b58a", "b04438", "d9a43b", "7a4a78", "d48a94", "3c4a5c", "8a7a66"],
              saka=["23262c", "2a3350", "4a4d54", "5b4a3e", "6a6f78"], deti=["d23c3c", "2f73c4", "f0a62a", "3a9a5c", "8a4fb0", "e0608c", "28a0a8", "2b3a63", "e8703a"])
SPODEK_B = dict(dziny=["2b3a55", "39496b", "4a6088", "6a82a6", "23262d", "55585e"], kalhoty=["1f2126", "2c3038", "3b3f47", "4a4238", "6b5f4d", "8a7c65", "2a3148"])
DOPLNEK_B = ["1f2227", "8c2f2f", "c23b3b", "d9a43b", "2f5a8c", "3f7d6a", "e6e0d2", "7a6a9a", "b9b4a8", "6b4a35", "d07a3a", "4a4f57"]


def barvy(k, r):
    """Vylosuje čtyři barvy (vlasy, vrch, spodek, doplněk) stejně, jako to má dělat hra podle lide.json."""
    s = POVOLENE[k]; b = [r.choice(s[o]) for o in ("vlasy", "vrch", "spodek", "doplnek")]; b[2] = b[1] if s["oblek"] else b[2]; return b


POVOLENE = {}
for k, s in LIDE.items():
    t = s["typ"]; dz = s["saty"][-1][0] in ("female_casualsuit01", "male_casualsuit06", "male_casualsuit03", "male_casualsuit05") or s["saty"][-1] in (DZINY["z"], DZINY["m"]); vl = VLASY_B["sede"] if t in ("senior", "seniorka") else VLASY_B["tmave"] if s["kuze"] in ("m7", "m8", "z5", "z6") else VLASY_B["bezne"] + (VLASY_B["barevne"] if t == "student" else []); vl = vl + ["8d8983"] if s["kuze"] in ("m3", "z3") else vl
    vr = VRCH_B["deti"] if t in ("holka", "kluk") else VRCH_B["saka"] if "suit" in s["saty"][0][0] and ("elegantsuit01" in s["saty"][0][0] and s["telo"]["gender"] == 1 or "toigo" in s["saty"][0][0]) else [b for b in VRCH_B["zima"] if s["telo"]["gender"] < .5 or b not in ("6b4a6e", "a34d63")] if s["sezona"] == "zima" else [b for b in VRCH_B["lehke"] if s["telo"]["gender"] < .5 or b not in ("7a4a78", "d48a94")]; sp = SPODEK_B["dziny"] if dz else SPODEK_B["kalhoty"]; do = DOPLNEK_B
    if t == "ridic": vr, sp, do = ["a9c4dc", "dfe6ec"], ["20283a"], ["20283a"]
    if t == "revizor": vr, sp = ["2c3138", "3a4048", "2b3140"], ["1f2126", "2c3038"]
    if t == "straznik": vr, sp = ["1c2438"], ["1b2130"]
    if t == "prodavac": vr, do = ["f0efea", "d5d8db", "2a2d33"], ["3f7d4a", "b03a34", "2f5a8c", "d07a3a"]
    if k == "Delnik01": vr, sp = ["e8e6e0", "5a5f66", "2a2d33"], ["2f5590", "34495e", "c4682a", "4a4f57"]
    elif t == "delnik": vr, sp = ["3a4048", "24304e", "4a4238"], ["2c3038", "4a4238", "34495e"]
    if s.get("klobouk"): do = ["3a3630", "5a5046", "2a2c30", "6b5f4d"]
    if "elegantsuit01" in s["saty"][0][0] or "double-breasted" in s["saty"][0][0]: sp = vr if s["telo"]["gender"] == 1 or "toigo" in s["saty"][0][0] else SPODEK_B["kalhoty"]
    POVOLENE[k] = dict(vlasy=vl, vrch=vr, spodek=sp, doplnek=do, oblek=sp is vr)
