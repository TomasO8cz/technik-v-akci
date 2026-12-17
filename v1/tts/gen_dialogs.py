import json, re, sys, os
from concurrent.futures import ProcessPoolExecutor
import voicelib as V
ROOT = "/home/user/it-technik-topologie"
lines = json.load(open("/home/user/tts/dialog.json"))
def mood_for(key, who, text):
    t = re.sub(r"<[^>]+>", "", text)
    if t.count("!") >= 2 and who != "ridic": return "energetic"
    if key == "retry-0": return "serious"
    return V.SPEAKER_MOOD.get(who, "neutral")
def job(l):
    key, who, text = l
    clean = V.clean(text)
    return key, V.render(key, who, clean, mood_for(key, who, text), f"{ROOT}/voice", "40k"), clean
if __name__ == "__main__":
    only = sys.argv[1:]
    todo = [l for l in lines if not only or l[0] in only]
    meta = {}
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        for key, d, clean in ex.map(job, todo):
            meta[key] = d; print(f"{key:9} {d:5.2f}s {clean[:90]}", flush=True)
    json.dump(meta, open("/home/user/tts/dialog_meta.json", "w"), ensure_ascii=False)
