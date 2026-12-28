"""Unreal (Python, v editoru): kabina hráčovy dodávky zblízka se zapečeným světlem. NEVYZKOUŠENO v Unrealu.

Spustit po Tools/import_vehicles.py a vozy/import_int.py. Vytvoří
/Game/Auta/SM_transporter_bez_kabiny a /Game/Auta/SM_transporter_kabina_hd (stejný počátek jako SM_transporter).
Volant a ručička zůstávají stávající."""
import os, json, runpy, unreal

HERE = os.path.dirname(os.path.abspath(__file__))
I = runpy.run_path(os.path.join(HERE, "..", "vozy", "import_int.py"), init_globals={"JEN_FUNKCE": True})
CFG = json.load(open(os.path.join(HERE, "dodavka", "materialy_int.json"), encoding="utf-8-sig"))

mel, lib = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
# rodičovské materiály z interiérů MHD znovu nemazat, pokud už existují
rodice = {r: lib.load_asset(I["DST"] + "/M_Int_" + r) if lib.does_asset_exist(I["DST"] + "/M_Int_" + r)
          else I["material"]("M_Int_" + r, r) for r in ("svetlo", "sviti", "chrom")}
atlas = I["textura"]("dodavka_svetlo", "svetlo", HERE)

kab = I["sit"](os.path.join(HERE, "dodavka", "transporter_kabina_hd.fbx"), "/Game/Auta", "SM_transporter_kabina_hd")
I["nastav"](kab, "transporter_kabina_hd", atlas, CFG, rodice)
lib.save_loaded_asset(kab)

# karoserie bez vnitřku: materiály podle jmen slotů ze stávajícího SM_transporter
puvodni = {str(s.get_editor_property("material_slot_name")): s.get_editor_property("material_interface")
           for s in lib.load_asset("/Game/Auta/SM_transporter").get_editor_property("static_materials")}
kar = I["sit"](os.path.join(HERE, "dodavka", "transporter_bez_kabiny.fbx"), "/Game/Auta", "SM_transporter_bez_kabiny")
for i, s in enumerate(kar.get_editor_property("static_materials")):
    n = str(s.get_editor_property("material_slot_name"))
    if n in puvodni:
        kar.set_material(i, puvodni[n])
    else:
        unreal.log_warning("Dodávka: slot %s nemá předlohu v SM_transporter" % n)
lib.save_loaded_asset(kar)
unreal.log("Kabina dodávky se zapečeným světlem hotová")
