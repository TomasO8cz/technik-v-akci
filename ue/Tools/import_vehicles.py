# Import vozidel DPMB z ue/vozy do /Game/Vozy (UnrealEditor-Cmd -run=pythonscript -script=...).
import json
import os
import unreal

UE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(UE, "vozy")
DST = "/Game/Vozy"
tools = unreal.AssetToolsHelpers.get_asset_tools()
lib = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def load_json(name):
    with open(os.path.join(SRC, name), encoding="utf-8-sig") as f:
        return json.load(f)


def base_material():
    path = DST + "/M_Vuz"
    if lib.does_asset_exist(path):
        return lib.load_asset(path)
    m = tools.create_asset("M_Vuz", DST, unreal.Material, unreal.MaterialFactoryNew())
    color = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -600, 0)
    color.set_editor_property("parameter_name", "Color")
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    for name, prop, y, value in (("Rough", unreal.MaterialProperty.MP_ROUGHNESS, 200, 0.4),
                                 ("Metal", unreal.MaterialProperty.MP_METALLIC, 300, 0.0)):
        e = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("default_value", value)
        mel.connect_material_property(e, "", prop)
    glow = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 420)
    glow.set_editor_property("parameter_name", "Glow")
    glow.set_editor_property("default_value", 0.0)
    mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -300, 400)
    mel.connect_material_expressions(color, "", mul, "A")
    mel.connect_material_expressions(glow, "", mul, "B")
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.recompile_material(m)
    lib.save_loaded_asset(m)
    return m


def instances(parent):
    out = {}
    for name, v in load_json("materialy.json").items():
        n = "MI_" + name
        p = DST + "/Materialy/" + n
        mi = lib.load_asset(p) if lib.does_asset_exist(p) else tools.create_asset(
            n, DST + "/Materialy", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, parent)
        hexa = v["barva"].lstrip("#")
        srgb = [int(hexa[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
        mel.set_material_instance_vector_parameter_value(mi, "Color", unreal.LinearColor(lin[0], lin[1], lin[2], 1))
        mel.set_material_instance_scalar_parameter_value(mi, "Rough", v.get("drsnost", 0.4))
        mel.set_material_instance_scalar_parameter_value(mi, "Metal", v.get("kov", 0.0))
        mel.set_material_instance_scalar_parameter_value(mi, "Glow", v.get("svitivost", 0.0))
        mel.update_material_instance(mi)
        lib.save_loaded_asset(mi)
        out[name] = mi
    return out


def import_mesh(fbx, folder, name):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_as_skeletal", False)
    d = ui.get_editor_property("static_mesh_import_data")
    d.set_editor_property("combine_meshes", True)
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    d.set_editor_property("auto_generate_collision", False)
    d.set_editor_property("generate_lightmap_u_vs", False)
    t = unreal.AssetImportTask()
    for k, v in (("filename", fbx), ("destination_path", folder), ("destination_name", name),
                 ("automated", True), ("replace_existing", True), ("save", True), ("options", ui)):
        t.set_editor_property(k, v)
    tools.import_asset_tasks([t])
    return lib.load_asset(folder + "/" + name)


mats = instances(base_material())
for vehicle in load_json("katalog.json"):
    for part in vehicle["clanky"]:
        name = os.path.splitext(part["fbx"])[0]
        mesh = import_mesh(os.path.join(SRC, part["fbx"]), DST + "/" + vehicle["id"], "SM_" + name)
        if not mesh:
            unreal.log_error("Vozy: %s se nenaimportoval" % name)
            continue
        slots = mesh.get_editor_property("static_materials")
        for i, slot in enumerate(slots):
            sname = str(slot.get_editor_property("imported_material_slot_name"))
            mi = mats.get(sname) or mats.get(sname.split(".")[0])
            if mi:
                mesh.set_material(i, mi)
            else:
                unreal.log_warning("Vozy: %s neznámý slot %s" % (name, sname))
        lib.save_loaded_asset(mesh)
        box = mesh.get_bounding_box()
        unreal.log("Vozy: %s OK x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f slotu %d" % (
            name, box.min.x, box.max.x, box.min.y, box.max.y, box.min.z, box.max.z, len(slots)))
unreal.log("Vozy: hotovo")
