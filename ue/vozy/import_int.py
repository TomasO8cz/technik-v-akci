"""Unreal (Python, v editoru): interiér zblízka se zapečeným světlem. Spustit PO Tools/import_vehicles.py.
NEVYZKOUŠENO v Unrealu. Postup a ladění: README.md, oddíl "Interiér se zapečeným světlem"."""
import os, json, unreal

SRC = os.path.dirname(os.path.abspath(__file__))
DST = "/Game/Vozy"                     # stejné jako DST v Tools/import_vehicles.py, zkontrolovat
mel, lib = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
CFG = json.load(open(os.path.join(SRC, "materialy_int.json"), encoding="utf-8-sig"))
KATALOG = json.load(open(os.path.join(SRC, "katalog.json"), encoding="utf-8-sig"))


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return unreal.LinearColor(*[x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c], 1)


def task(fbx_or_png, folder, name, options=None):
    t = unreal.AssetImportTask()
    for k, v in (("filename", fbx_or_png), ("destination_path", folder), ("destination_name", name),
                 ("automated", True), ("replace_existing", True), ("save", True)):
        t.set_editor_property(k, v)
    if options:
        t.set_editor_property("options", options)
    tools.import_asset_tasks([t])
    return lib.load_asset(folder + "/" + name)


def textura(name, druh, src=SRC):
    t = task(os.path.join(src, "textury", name + ".png"), DST + "/Textury", name)
    if druh == "normala":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("srgb", False)
        t.set_editor_property("flip_green_channel", False)
    elif druh == "detail":
        t.set_editor_property("srgb", False)
    lib.save_loaded_asset(t)
    return t


def material(name, rezim):
    """rezim: svetlo (zapečený atlas na UV1), sviti, chrom (fresnel). Vrátí rodičovský materiál."""
    path = DST + "/" + name
    if lib.does_asset_exist(path):
        lib.delete_asset(path)
    m = tools.create_asset(name, DST, unreal.Material, unreal.MaterialFactoryNew())
    E = lambda cls, x, y: mel.create_material_expression(m, cls, x, y)

    def scalar(n, v, y):
        e = E(unreal.MaterialExpressionScalarParameter, -900, y)
        e.set_editor_property("parameter_name", n); e.set_editor_property("default_value", v)
        return e

    def mul(a, b, y, ao="", bo=""):
        e = E(unreal.MaterialExpressionMultiply, -300, y)
        mel.connect_material_expressions(a, ao, e, "A"); mel.connect_material_expressions(b, bo, e, "B")
        return e

    def tex(n, uv, y, default, druh=None):
        e = E(unreal.MaterialExpressionTextureSampleParameter2D, -600, y)
        e.set_editor_property("parameter_name", n); e.set_editor_property("texture", default)
        if druh == "normala":
            e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        elif druh == "detail":
            e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        mel.connect_material_expressions(uv, "", e, "UVs")
        return e
    color = E(unreal.MaterialExpressionVectorParameter, -900, 0)
    color.set_editor_property("parameter_name", "Color")
    uv0 = E(unreal.MaterialExpressionTextureCoordinate, -1200, 200)
    uvd = mul(uv0, scalar("Opakovani", 1.0, 200), 200)
    d = tex("Detail", uvd, 200, textura("T_Latka_D", "detail"), "detail")
    barva = mul(color, d, 0, "", "R")
    if rezim == "svetlo":
        uv1 = E(unreal.MaterialExpressionTextureCoordinate, -900, 450)
        uv1.set_editor_property("coordinate_index", 1)
        prvni = KATALOG[0]["id"]
        s = tex("Svetlo", uv1, 450, textura("evo2_a_svetlo", "svetlo"))
        sila = scalar("SilaSvetla", 2.0 * CFG["sila_svetla"], 700)
        emis = mul(mul(barva, s, 450, "", "RGB"), sila, 550)
        n = tex("Normala", uvd, 800, textura("T_Latka_N", "normala"), "normala")
        rovna = E(unreal.MaterialExpressionConstant3Vector, -600, 1000)
        rovna.set_editor_property("constant", unreal.LinearColor(0, 0, 1, 1))
        lerp = E(unreal.MaterialExpressionLinearInterpolate, -300, 900)
        mel.connect_material_expressions(rovna, "", lerp, "A"); mel.connect_material_expressions(n, "RGB", lerp, "B")
        mel.connect_material_expressions(scalar("NormalaSila", 0.0, 1100), "", lerp, "Alpha")
        mel.connect_material_property(lerp, "", unreal.MaterialProperty.MP_NORMAL)
    else:
        if rezim == "chrom":
            fr = E(unreal.MaterialExpressionFresnel, -900, 500)
            fr.set_editor_property("exponent", 1.5); fr.set_editor_property("base_reflect_fraction", 0.0)
            jas = E(unreal.MaterialExpressionLinearInterpolate, -600, 500)
            mel.connect_material_expressions(scalar("Stred", 0.95, 600), "", jas, "A")
            mel.connect_material_expressions(scalar("Okraj", 0.22, 700), "", jas, "B")
            mel.connect_material_expressions(fr, "", jas, "Alpha")
        else:
            jas = scalar("Glow", 1.0, 500)
        emis = mul(barva, jas, 450)
    mel.connect_material_property(emis, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    # trocha reakce na světlo scény, aby postavy a baterka měly odezvu
    mel.connect_material_property(mul(barva, scalar("SilaBarvy", 0.15, -150), -100), "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(scalar("Rough", 0.5, -300), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    lib.save_loaded_asset(m)
    return m


def instance(name, parent):
    p = DST + "/MaterialyInt/" + name
    mi = lib.load_asset(p) if lib.does_asset_exist(p) else tools.create_asset(
        name, DST + "/MaterialyInt", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, parent)
    return mi


def sit(fbx, folder, name):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    d = ui.get_editor_property("static_mesh_import_data")
    d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    d.set_editor_property("generate_lightmap_u_vs", False)             # jinak přepíše UV kanál 1 s atlasem
    d.set_editor_property("combine_meshes", False)
    return task(fbx, folder, name, ui)


def nastav(mesh, base, svetlo, cfg, rodice):
    """Každému slotu sítě přiřadí instanci materiálu podle cfg (materialy_int.json)."""
    for i, slot in enumerate(mesh.get_editor_property("static_materials")):
        slot_name = str(slot.get_editor_property("imported_material_slot_name")).split(".")[0]
        v = cfg["materialy"].get(slot_name)
        if not v:
            unreal.log_warning("Interiér: %s neznámý slot %s" % (base, slot_name))
            continue
        rezim = "chrom" if v.get("chrom") else "sviti" if v.get("sviti") else "svetlo"
        mi = instance("MI_%s_%s" % (base, slot_name) if rezim == "svetlo" else "MI_int_" + slot_name, rodice[rezim])
        mel.set_material_instance_vector_parameter_value(mi, "Color", lin(v["barva"]))
        sc = lambda n, x: mel.set_material_instance_scalar_parameter_value(mi, n, x)
        tx = lambda n, t: mel.set_material_instance_texture_parameter_value(mi, n, t)
        sc("Rough", v["drsnost"])
        sc("Opakovani", v.get("opakovani", 1))
        tx("Detail", textura(v["detail"], "detail") if v.get("detail") else
           lib.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
        if rezim == "chrom":
            sc("Stred", v["chrom"][0]); sc("Okraj", v["chrom"][1])
        elif rezim == "sviti":
            sc("Glow", v["sviti"])
        else:
            tx("Svetlo", svetlo)
            sc("SilaSvetla", 2.0 * cfg["sila_svetla"])
            if v.get("normala"):
                tx("Normala", textura(v["normala"], "normala")); sc("NormalaSila", 1.0)
        mel.update_material_instance(mi)
        lib.save_loaded_asset(mi)
        mesh.set_material(i, mi)


def rodicovske():
    return {r: material("M_Int_" + r, r) for r in ("svetlo", "sviti", "chrom")}


def main():
    rodice = rodicovske()
    hotovo = 0
    for vozidlo in KATALOG:
        for part in vozidlo["clanky"]:
            rel = part.get("detail", {}).get("interier")
            if not rel:
                continue
            base = os.path.splitext(os.path.basename(rel))[0]                  # evo2_a_int
            atlas = base.replace("_int", "_svetlo")
            if not os.path.exists(os.path.join(SRC, "textury", atlas + ".png")):
                continue                                                       # vůz zatím bez zapečeného světla
            svetlo = textura(atlas, "svetlo")
            mesh = sit(os.path.join(SRC, rel), DST + "/detail", "SM_" + base)
            nastav(mesh, base, svetlo, CFG, rodice)
            lib.save_loaded_asset(mesh)
            hotovo += 1
    unreal.log("Interiér se zapečeným světlem: %d článků" % hotovo)


if not globals().get("JEN_FUNKCE"):            # auta/import_dodavka.py si bere jen funkce
    main()
