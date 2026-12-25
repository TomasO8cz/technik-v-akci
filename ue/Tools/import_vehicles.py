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


def instances(parent, materials=None, dst=DST):
    out = {}
    for name, v in (materials or load_json("materialy.json")).items():
        n = "MI_" + name
        p = dst + "/Materialy/" + n
        mi = lib.load_asset(p) if lib.does_asset_exist(p) else tools.create_asset(
            n, dst + "/Materialy", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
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


def glass_material(name="M_Sklo", two_sided=True, opacity=0.25):
    """Průhledné sklo pro pohled zblízka (u aut jednostranné, zevnitř nesmí stínit)."""
    path = DST + "/" + name
    if lib.does_asset_exist(path):
        return lib.load_asset(path)
    m = tools.create_asset(name, DST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("two_sided", two_sided)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    color = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, 0)
    color.set_editor_property("constant", unreal.LinearColor(0.01, 0.0137, 0.016, 1))
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    for prop, y, value in ((unreal.MaterialProperty.MP_OPACITY, 200, opacity),
                           (unreal.MaterialProperty.MP_ROUGHNESS, 300, 0.05),
                           (unreal.MaterialProperty.MP_SPECULAR, 400, 0.5)):
        e = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -500, y)
        e.set_editor_property("r", value)
        mel.connect_material_property(e, "", prop)
    mel.recompile_material(m)
    lib.save_loaded_asset(m)
    return m


def up_to_date(fbx, folder, name):
    """Model už je naimportovaný a FBX se od té doby nezměnil."""
    asset = os.path.join(UE, "Content", folder[len("/Game/"):], name + ".uasset")
    return os.path.exists(asset) and os.path.getmtime(asset) >= os.path.getmtime(fbx)


def import_skeletal(fbx, folder, name):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("create_physics_asset", False)
    d = ui.get_editor_property("skeletal_mesh_import_data")
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    t = unreal.AssetImportTask()
    for k, v in (("filename", fbx), ("destination_path", folder), ("destination_name", name),
                 ("automated", True), ("replace_existing", True), ("save", True), ("options", ui)):
        t.set_editor_property(k, v)
    tools.import_asset_tasks([t])
    return lib.load_asset(folder + "/" + name)


def detail(mats, glass):
    """Díly pro pohled zblízka: karoserie, skla, interiér, kola, podvozky, dveře a ohebný měch."""
    static, skeletal = {}, {}
    for vehicle in load_json("katalog.json"):
        for part in vehicle["clanky"]:
            d = part.get("detail")
            if not d:
                continue
            for key in ("karoserie", "skla", "interier"):
                if d.get(key):
                    static[d[key]] = key == "skla"
            for key in ("kola", "podvozky"):
                for item in d.get(key, []):
                    static[item["fbx"]] = False
            for door in d.get("dvere", []):
                for leaf in door["kridla"]:
                    static[leaf["fbx"]] = True
        for joint in vehicle.get("klouby", []):
            skeletal[joint["mech"]] = True
    done = 0
    for rel, see_through in sorted(static.items()):
        folder = DST + "/" + os.path.dirname(rel)
        name = "SM_" + os.path.splitext(os.path.basename(rel))[0]
        fbx = os.path.join(SRC, rel)
        done += 1
        if up_to_date(fbx, folder, name):
            continue
        mesh = import_mesh(fbx, folder, name)
        if not mesh:
            unreal.log_error("Vozy: %s se nenaimportoval" % rel)
            continue
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            sname = str(slot.get_editor_property("imported_material_slot_name")).split(".")[0]
            mi = glass if see_through and sname == "sklo" else mats.get(sname)
            if mi:
                mesh.set_material(i, mi)
            else:
                unreal.log_warning("Vozy: %s neznámý slot %s" % (name, sname))
        lib.save_loaded_asset(mesh)
        if done % 50 == 0:
            unreal.log("Vozy: detail %d/%d" % (done, len(static)))
    for rel in sorted(skeletal):
        folder = DST + "/mech"
        name = "SK_" + os.path.splitext(os.path.basename(rel))[0]
        fbx = os.path.join(SRC, rel)
        if up_to_date(fbx, folder, name):
            continue
        mesh = import_skeletal(fbx, folder, name)
        if not mesh:
            unreal.log_error("Vozy: měch %s se nenaimportoval" % rel)
            continue
        slots = mesh.get_editor_property("materials")
        for slot in slots:
            mi = mats.get(str(slot.get_editor_property("imported_material_slot_name")).split(".")[0])
            if mi:
                slot.set_editor_property("material_interface", mi)
        mesh.set_editor_property("materials", slots)
        lib.save_loaded_asset(mesh)
        skeleton = mesh.get_editor_property("skeleton")
        if not skeleton or not lib.save_loaded_asset(skeleton, only_if_is_dirty=False):
            unreal.log_error("Vozy: měch %s nemá uloženou kostru" % name)
    unreal.log("Vozy: detail hotov, %d dílů a %d měchů" % (len(static), len(skeletal)))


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


def cars(parent, glass):
    """Osobní auta do provozu z ue/auta: plný model s kabinou, dva zjednodušené a kola."""
    src, dst = os.path.join(UE, "auta"), "/Game/Auta"
    with open(os.path.join(src, "katalog.json"), encoding="utf-8-sig") as f:
        katalog = json.load(f)
    with open(os.path.join(src, "materialy.json"), encoding="utf-8-sig") as f:
        paints = instances(parent, json.load(f), dst)
    seznam = {katalog["volant"]: False, katalog["rucicka"]: False}
    for car in katalog["auta"]:
        seznam[car["fbx"]] = True  # zblízka je vidět dovnitř
        for key in ("lod1", "lod2", "kolo"):
            seznam[car[key]] = False
    for rel, see_through in sorted(seznam.items()):
        fbx, name = os.path.join(src, rel), "SM_" + os.path.splitext(os.path.basename(rel))[0]
        if up_to_date(fbx, dst, name):
            mesh = lib.load_asset(dst + "/" + name)
        else:
            mesh = import_mesh(fbx, dst, name)
        if not mesh:
            unreal.log_error("Auta: %s se nenaimportoval" % rel)
            continue
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            sname = str(slot.get_editor_property("imported_material_slot_name")).split(".")[0]
            mi = glass if see_through and sname == "sklo" else paints.get(sname)
            if mi:
                mesh.set_material(i, mi)
            else:
                unreal.log_warning("Auta: %s neznámý slot %s" % (name, sname))
        lib.save_loaded_asset(mesh)
    unreal.log("Auta: hotovo, %d modelů" % len(seznam))


def sign_material():
    """Deska značky: barva z obrázku."""
    path = "/Game/Doprava/M_Znacka"
    if lib.does_asset_exist(path):
        return lib.load_asset(path)
    m = tools.create_asset("M_Znacka", "/Game/Doprava", unreal.Material, unreal.MaterialFactoryNew())
    tex = mel.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, 0)
    tex.set_editor_property("parameter_name", "Tex")
    tex.set_editor_property("texture", lib.load_asset("/Engine/EngineResources/DefaultTexture"))
    mel.connect_material_property(tex, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    rough = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 300)
    rough.set_editor_property("r", 0.4)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    lib.save_loaded_asset(m)
    return m


def signs(parent):
    """Značky a semafory z ue/doprava/modely."""
    src, dst = os.path.join(UE, "doprava", "modely"), "/Game/Doprava"
    with open(os.path.join(src, "katalog.json"), encoding="utf-8-sig") as f:
        katalog = json.load(f)
    plain_mats = instances(parent, {
        "sloupek": {"barva": "#9a9ea3", "drsnost": 0.4, "kov": 0.8},
        "znacka_rub": {"barva": "#8d9196", "drsnost": 0.5, "kov": 0.6},
        "semafor_telo": {"barva": "#1c1f1d", "drsnost": 0.55},
        "svetlo_cervene": {"barva": "#4a0d0a"}, "svetlo_zlute": {"barva": "#4a3606"},
        "svetlo_zelene": {"barva": "#063a1c"}, "svetlo_chodec_stuj": {"barva": "#4a0d0a"},
        "svetlo_chodec_volno": {"barva": "#063a1c"},
    }, dst)
    face = sign_material()
    for m in (parent, face):  # sloupky a desky se kreslí jako instance
        mel.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        lib.save_loaded_asset(m, only_if_is_dirty=False)
    meshes = [katalog["sloupek"]["fbx"]] + [v["fbx"] for v in katalog["semafory"].values()]
    for kod, znacka in katalog["znacky"].items():
        png, name = os.path.join(src, znacka["textura"]), kod
        if not up_to_date(png, dst + "/textury", name):
            t = unreal.AssetImportTask()
            for k, v in (("filename", png), ("destination_path", dst + "/textury"), ("destination_name", name),
                         ("automated", True), ("replace_existing", True), ("save", True)):
                t.set_editor_property(k, v)
            tools.import_asset_tasks([t])
        n = "MI_znacka_" + kod
        p = dst + "/Materialy/" + n
        mi = lib.load_asset(p) if lib.does_asset_exist(p) else tools.create_asset(
            n, dst + "/Materialy", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        mel.set_material_instance_parent(mi, face)
        mel.set_material_instance_texture_parameter_value(mi, "Tex", lib.load_asset(dst + "/textury/" + name))
        mel.update_material_instance(mi)
        lib.save_loaded_asset(mi, only_if_is_dirty=False)  # nastavení textury balíček samo neoznačí
        plain_mats["znacka_" + kod] = mi
        meshes.append(znacka["fbx"])
    for rel in meshes:
        fbx, name = os.path.join(src, rel), "SM_" + os.path.splitext(os.path.basename(rel))[0]
        mesh = lib.load_asset(dst + "/" + name) if up_to_date(fbx, dst, name) else import_mesh(fbx, dst, name)
        if not mesh:
            unreal.log_error("Znacky: %s se nenaimportoval" % rel)
            continue
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            sname = str(slot.get_editor_property("imported_material_slot_name"))
            mi = plain_mats.get(sname) or plain_mats.get(sname.rsplit(".", 1)[0] if sname[-3:].isdigit() else sname)
            if mi:
                mesh.set_material(i, mi)
            else:
                unreal.log_warning("Znacky: %s neznámý slot %s" % (name, sname))
        lib.save_loaded_asset(mesh)
    unreal.log("Znacky: hotovo, %d modelů" % len(meshes))


mats = instances(base_material())
signs(base_material())
cars(base_material(), glass_material("M_SkloAuta", False, 0.3))
for vehicle in load_json("katalog.json"):
    for part in vehicle["clanky"]:
        name = os.path.splitext(part["fbx"])[0]
        if up_to_date(os.path.join(SRC, part["fbx"]), DST + "/" + vehicle["id"], "SM_" + name):
            continue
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
detail(mats, glass_material())
unreal.log("Vozy: hotovo")
