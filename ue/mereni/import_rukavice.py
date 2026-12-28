"""V editoru UE: py import_rukavice.py : ruce v rukavicích s hroty do /Game/Mereni (model, textury, materiály)."""
import json, os
import unreal

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modely")
CIL = "/Game/Mereni"
ME = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()


def ukol(soubor, folder, name, options=None):
    t = unreal.AssetImportTask()
    for k, v in dict(filename=os.path.join(SRC, soubor), destination_path=folder, destination_name=name,
                     automated=True, replace_existing=True, save=True, options=options).items():
        if v is not None:
            t.set_editor_property(k, v)
    AT.import_asset_tasks([t])
    return unreal.load_asset(f"{folder}/{name}")


def textura(name, druh):
    t = ukol(name + ".png", CIL, name)
    if druh == "normal":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    if druh != "barva":
        t.set_editor_property("srgb", False)
    unreal.EditorAssetLibrary.save_loaded_asset(t)
    return t


def material(name):
    unreal.EditorAssetLibrary.delete_asset(f"{CIL}/{name}")
    return AT.create_asset(name, CIL, unreal.Material, unreal.MaterialFactoryNew())


def hotovo(m):
    ME.recompile_material(m); unreal.EditorAssetLibrary.save_loaded_asset(m)
    return m


def jednoduchy(name, d):
    m = material("M_" + name.lstrip("#"))
    c = ME.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0)
    c.set_editor_property("constant", unreal.LinearColor(*d["barva_linearni"], 1))
    ME.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    for klic, prop, y in (("drsnost", unreal.MaterialProperty.MP_ROUGHNESS, 200), ("kov", unreal.MaterialProperty.MP_METALLIC, 300)):
        e = ME.create_material_expression(m, unreal.MaterialExpressionConstant, -300, y)
        e.set_editor_property("r", d[klic])
        ME.connect_material_property(e, "", prop)
    return hotovo(m)


def rukavicovy(jmeno):
    m = material("M_" + jmeno)
    for druh, vystup, prop, y, typ in (
            ("barva", "RGB", unreal.MaterialProperty.MP_BASE_COLOR, 0, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR),
            ("normal", "RGB", unreal.MaterialProperty.MP_NORMAL, 250, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL),
            ("drsnost", "R", unreal.MaterialProperty.MP_ROUGHNESS, 500, unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)):
        e = ME.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, y)
        e.set_editor_property("texture", textura(f"T_{jmeno}_{druh}", druh))
        e.set_editor_property("sampler_type", typ)
        ME.connect_material_property(e, vystup, prop)
    return hotovo(m)


def main():
    info = json.load(open(os.path.join(SRC, "rukavice.json"), encoding="utf-8"))
    prosty = {n: jednoduchy(n, d) for n, d in info["materialy"].items()}
    for jmeno in info["ruce"]:
        o = unreal.FbxImportUI()
        for k, v in dict(import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False,
                         mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH).items():
            o.set_editor_property(k, v)
        o.static_mesh_import_data.set_editor_property("combine_meshes", True)
        sm = ukol(f"SM_{jmeno}.fbx", CIL, "SM_" + jmeno, o)
        rm = rukavicovy(jmeno)
        for i, slot in enumerate(sm.get_editor_property("static_materials")):
            n = str(slot.get_editor_property("imported_material_slot_name"))
            sm.set_material(i, rm if n == "M_rukavice" else prosty.get(n, rm))
        unreal.EditorAssetLibrary.save_loaded_asset(sm)


main()
