"""Unreal (Python, v editoru): kabiny aut a kamionů se zapečeným světlem z kabiny_hd/. NEVYZKOUŠENO v Unrealu.

Vytvoří /Game/Auta/Kabiny/SM_<id>_kabina_hd (stejný počátek jako auto). Spustit po vozy/import_int.py."""
import os, json, glob, runpy, unreal

HERE = os.path.dirname(os.path.abspath(__file__))
I = runpy.run_path(os.path.join(HERE, "..", "vozy", "import_int.py"), init_globals={"JEN_FUNKCE": True})
CFG = json.load(open(os.path.join(HERE, "dodavka", "materialy_int.json"), encoding="utf-8-sig"))
lib = unreal.EditorAssetLibrary
rodice = {r: lib.load_asset(I["DST"] + "/M_Int_" + r) if lib.does_asset_exist(I["DST"] + "/M_Int_" + r)
          else I["material"]("M_Int_" + r, r) for r in ("svetlo", "sviti", "chrom")}

for fbx in sorted(glob.glob(os.path.join(HERE, "kabiny_hd", "*.fbx"))):
    i = os.path.splitext(os.path.basename(fbx))[0]
    atlas = I["textura"]("kabina_" + i, "svetlo", HERE)
    kab = I["sit"](fbx, "/Game/Auta/Kabiny", "SM_%s_kabina_hd" % i)
    I["nastav"](kab, i + "_kabina_hd", atlas, CFG, rodice)
    lib.save_loaded_asset(kab)
unreal.log("Kabiny se zapečeným světlem hotové")
