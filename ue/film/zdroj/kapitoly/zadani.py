"""Ze scénářů udělá zadání pro generátor: délky záběrů podle namluvených replik, rozdělení na díly, předlohy postav."""
import json, math, os, re, sys
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
from scenare import S
MEZ, ZAC, KON = .35, .7, 1.3
IDS = {"marta": ["b3e1498f-7d3b-4fa4-97a9-2ee68e33df4d", "d1d1abbc-e1c3-4f63-a8db-8c86386c25f7"], "viktor": ["0156bc02-124e-408f-b983-08204d747f3a", "a1541270-bb23-404e-a026-b8a24727b1d3"]}
IDS.update({k: [v] for k, v in json.load(open(D + "/media.json")).items()})
IDS["rys"] = [IDS["rys_cely"][0], IDS["rys_tvar"][0]]
P = {  # jméno ve scénáři: (předloha, popis)
"MARTA": ("marta", "a woman, long auburn hair, green eyes, purple ribbed sweater, yellow lanyard with a blank badge, dark trousers"),
"VIKTOR": ("viktor", "a young man, messy black hair, dark grey-blue ribbed sweater with one plain red stripe on the chest, dark trousers, white sneakers"),
"NOVOTNY": ("mistr_05", "a sturdy man, short brown hair, light stubble, plain blue polo shirt, dark grey trousers"),
"RUZA": ("ruza_07", "an elderly lady, straight silver shoulder-length hair, black-rimmed glasses, purple striped blouse, black skirt"),
"FILIP": ("filip_08", "a young man, blue baseball cap, green fleece hoodie, dark trousers"),
"KAPITANKA": ("kapitan_09", "a woman, blonde bob hair, white polo shirt with a navy blue vest over it, navy trousers"),
"HANA": ("elektrarnik_10", "a woman, dark brown bob hair, long teal wool coat, black shoulder strap with a small mustard bag, black leggings, brown boots"),
"ZDENEK": ("zdenek_11", "an elderly man, very short grey hair, black-rimmed glasses, green ribbed sweater, brown trousers"),
"VOJTA": ("pekar_12", "a young man, short light brown hair, white T-shirt, red apron, jeans"),
"IGOR": ("igor_13", "a man, tousled black hair, red ribbed sweater, blue jeans"),
"LENKA": ("lenka_14", "a woman, long light brown hair, pink T-shirt, jeans, beige shoulder bag"),
"BRAZDA": ("profesor_15", "a tall man with neat grey hair, brown suit with white shirt and patterned brown tie, black shoulder bag"),
"JARDA": ("jarda_16", "an older man with a short grey beard, black newsboy cap, long dark blue coat, grey trousers, black shoulder bag"),
"ALENA": ("alena_17", "a woman, copper red bob hair with a fringe, white T-shirt, green apron, jeans"),
"HRUBA": ("sklad_02", "a woman, orange knitted hat with a pompom, black hair, bright blue jacket, jeans, orange shoulder bag"),
"ALENA MALA": ("alena_03", "a woman, black bob hair with a fringe, black-rimmed glasses, purple hoodie, black jeans"),
"DVORAK": ("dvorak_04", "an older man with a grey beard, black knitted hat, orange-brown jacket, dark brown trousers"),
"DANA": ("dana_18", "a woman, red hair tied back tightly, dark grey jacket, red lanyard with a small badge, black trousers, black shoulder bag"),
"IVA": ("iva_19", "a woman, brown hair tied back tightly, mustard yellow jacket with a hood, black backpack, blue jeans"),
"VOJTA20": ("vojta_20", "a sturdy man, yellow safety helmet, yellow reflective vest over a dark blue sweater, brown trousers"),
"HANA21": ("hana_21", "a woman, golden blonde bob hair, long dark red quilted coat, brown trousers, brown shoulder bag"),
"IVETA": ("iveta_22", "a woman, white knitted hat with a white pompom, long brown hair, dark pink quilted jacket, blue jeans, brown boots"),
"RADKA": ("radka_23", "a woman, short curly black hair, dark brown skin, olive green jacket with a high collar, blue jeans, brown boots"),
"ZDENA": ("zdena_24", "a woman, dark brown bob hair with a long side fringe, mustard yellow ribbed sweater, blue jeans, black shoulder strap with a small dark red bag"),
"MILA": ("mila_25", "a woman, orange safety helmet with a chin strap, orange reflective vest over a dark blue sweater, dark work trousers"),
"LOJZA": ("lojza_26", "an elderly man with a wrinkled face, dark brown felt hat, long olive green coat, brown trousers"),
"KAMILA": ("kamila_27", "a woman, straight golden blonde bob hair with a fringe, dark navy blue suit, white shirt with a grey patterned tie, black shoulder bag"),
"BOHDAN": ("bohdan_28", "a man, short brown hair, black-rimmed glasses, light blue striped shirt, blue jeans, black shoulder bag"),
"ZUZANA": ("zuzana_29", "a young woman, black hair tied back tightly, plain black T-shirt, black leggings, white sneakers"),
"SIDLO": ("sidlo_si", "a man, short black hair, thin smile, long black coat with a high collar, black trousers, black shoulder bag"),
"NOVAKOVA": ("inspektorka_in", "a woman, dark brown hood on her head, brown coat, dark leggings, black shoulder strap with a dark red bag"),
"RYS": ("rys", "a man, lime green knitted hat, bright orange fleece jacket, dark trousers"),
"PLUG": ("vidlice", None), "TROLLEYBUS": ("trolejbus", None), "SYMBOL": ("symbol", None)}
PREJ = {"20-oresin": {"VOJTA": "VOJTA20"}, "21-utechov": {"HANA": "HANA21"}}
UVOD = ("In-game cinematic of a stylized 3D video game, clean rendered game characters exactly like the reference images, richly lit and detailed environments, soft cinematic light, shallow depth of field "
        "(not photorealistic, not live action, no cartoon caricatures).")
KONEC = ("Every person keeps the mouth closed the whole time, nobody speaks and nobody moves the lips. All other people are adults. First-person shots show only the gloved hands of the viewer. "
         "No text, no letters, no digits, no captions, no logos, no signs with writing, no red cross symbols, no subtitles, no watermark, no music, no voices, only the natural sounds of the place.")
rep = {k["id"]: [r["delka"] for r in k["repliky"] if r["mluveno"] and r["sekce"] == "uvod"] for k in json.load(open(D + "/repliky.json"))}
rep["finale"] = [r["delka"] for k in json.load(open(D + "/repliky.json")) for r in k["repliky"] if r["sekce"] == "zaver"]


def casy(kid):
    """Začátky replik a délky záběrů ve výsledném filmu."""
    d = rep[kid]; z, t = [], ZAC
    for x in d: z.append(round(t, 3)); t += x + MEZ
    celk = t - MEZ + KON
    hr = [0] + [z[i] - MEZ / 2 for i in range(1, len(d))] + [celk]                  # hranice úseků replik
    casti = {}                                                                       # (replika, díl) -> úsek
    pocet = {}
    for k, _ in S[kid]:
        for c in k.split("+"):
            i = int(re.match(r"\d+", c)[0]); pocet[i] = pocet.get(i, 0) + 1
    por, out = {}, []
    for k, _ in S[kid]:
        a = b = None
        for c in k.split("+"):
            i = int(re.match(r"\d+", c)[0]); j = por.get(i, 0); por[i] = j + 1; l = (hr[i + 1] - hr[i]) / pocet[i]
            a = hr[i] + j * l if a is None else a; b = hr[i] + (j + 1) * l
        out.append((round(a, 3), round(b, 3)))
    return z, out, celk


def dily(kid, strop=17):
    z, zab, celk = casy(kid); D_ = [max(2, math.ceil(b - a + .2)) for a, b in zab]
    n = max(1, math.ceil(sum(D_) / strop)); cil = sum(D_) / n; out, akt, s = [], [], 0
    for i, x in enumerate(D_):
        if akt and len(out) < n - 1 and s + x / 2 > cil * (len(out) + 1): out.append(akt); akt = []
        akt.append(i); s += x
    out.append(akt); return [[(i, D_[i]) for i in d] for d in out]


def zadani(kid, dil):
    refs, popis = [], []; texty = [S[kid][i][1] for i, _ in dil]
    pr = PREJ.get(kid, {}); vse = " ".join(texty); mala = "ALENA MALA" in vse
    jm = [n for n in P if re.search(rf"\b{n}\b", vse) and not (n == "ALENA" and mala)]
    for n in jm:
        kl, op = P[pr.get(n, n)]; ids = IDS[kl]; a = len(refs) + 1; refs += ids
        img = f"images {a} and {a+1}" if len(ids) == 2 else f"image {a}"
        if n == "SYMBOL": popis.append(f"SYMBOL is a round dark sticker with a yellow ring and one yellow lightning bolt, exactly like {img}, without any letters")
        elif n == "PLUG": popis.append(f"PLUG is the European power plug from {img}: a round plug body with exactly two round metal pins")
        elif n == "TROLLEYBUS": popis.append(f"TROLLEYBUS is the red and white articulated trolleybus from {img}, without any numbers or letters")
        else: popis.append(f"{n} is the person from {img}: {op}")
    t, r = 0, []
    for k, ((i, d), x) in enumerate(zip(dil, texty)):
        r.append(f"Shot {k+1} ({t}s to {t+d}s): {x}"); t += d
    n = len(dil); sl = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}[n]
    stri = f"Exactly {sl} shots with hard cuts between them, no other cuts." if n > 1 else "One single continuous shot."
    return dict(duration=t, medias=[{"value": v, "role": "image_references"} for v in refs],
                prompt=f"{UVOD} {'; '.join(popis)}{'. ' if popis else ''}{stri} " + " ".join(r) + " " + KONEC)


if __name__ == "__main__":
    for kid in (sys.argv[1:] or S):
        z, zab, celk = casy(kid); dd = dily(kid)
        print(kid, round(celk, 1), [[round(zab[i][1] - zab[i][0], 1) for i, _ in d] for d in dd], [sum(x for _, x in d) for d in dd])
