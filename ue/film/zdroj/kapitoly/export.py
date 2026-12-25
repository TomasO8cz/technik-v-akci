"""python3 export.py <repo/ue/film> [id kapitoly…]: hotové filmy do kapitoly/ a web/kapitoly/, zdroje do zdroj/kapitoly/, vzhled zákazníků do klienti.json"""
import json, os, shutil, sys
from PIL import Image
from klienti import K
from zadani import D
C = sys.argv[1]; Z = f"{C}/zdroj/kapitoly"
for d in ("kapitoly", "web/kapitoly", "zdroj/kapitoly"): os.makedirs(f"{C}/{d}", exist_ok=True)
for k in sys.argv[2:]:
    for x in ("mp4", "json", "vtt", "jpg"): shutil.copy(f"{D}/ven/{k}.{x}", f"{C}/kapitoly/{k}.{x}")
    shutil.copy(f"{D}/ven/web/{k}.mp4", f"{C}/web/kapitoly/{k}.mp4"); shutil.copy(f"{D}/ven/{k}.json", f"{C}/web/kapitoly/{k}.json")
    Image.open(f"{D}/ven/{k}.jpg").resize((640, 360), Image.LANCZOS).save(f"{C}/web/kapitoly/{k}.jpg", quality=72, optimize=True)
for x in ("scenare.py", "zadani.py", "davka.py", "sestrih.py", "export.py", "klienti.py", "opravy.json", "jmena.json", "media.json", "repliky.json", "rec.py"): shutil.copy(f"{D}/{x}", f"{Z}/{x}")
l = [{"kapitola": k if k[0].isdigit() else "*", "klic": a, "jmeno": j, "clovek": c, "barvy": b} for k, (a, j, c, *b) in K.items()]
l.append({"kapitola": "06-zidenice", "klic": "vedouci", "jmeno": "Kapitán Rys", "clovek": "Muz04", "barvy": ["4a2f1e", "d2691e", "3b4252", "84cc16"]})
json.dump({"popis": "Kdo ze zákazníků je který člověk z ue/postavy/lide.json a jaké má barvy (vlasy, vrch, spodek, doplněk), aby ve hře vypadal jako ve filmu. kapitola * = postava příběhu ve více kapitolách.", "klienti": l},
          open(f"{C}/klienti.json", "w"), ensure_ascii=False, indent=1)
print(len(sys.argv) - 2, "filmů,", len(l), "zákazníků")
