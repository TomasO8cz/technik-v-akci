"""Import postav do Unreal Engine 5.1 (spustit v editoru: py "…/ue/postavy/import_ue.py", nebo UnrealEditor-Cmd -run=pythonscript -script=…).

Vytvoří /Game/Postavy: jednu společnou kostru, Skeletal Mesh pro každou postavu z katalog.json, animace, textury,
3 základní materiály a instance pro jednotlivé sloty, nářadí do rukou (Rekvizity). Dá se pouštět opakovaně (přepíše existující).
Jen část, když už zbytek v projektu je: py "…/import_ue.py" animace   (animace a nářadí), nebo … lide   (náhodní lidé do města).
Náhodní lidé jdou do /Game/Postavy/Lide: 63 Skeletal Mesh se třemi úrovněmi podrobnosti a jediný materiál M_Lide se čtyřmi barvami.
"""
import json, os, sys
import unreal

SRC = os.path.dirname(os.path.abspath(__file__)); DST = "/Game/Postavy"
K = json.load(open(os.path.join(SRC, "katalog.json"), encoding="utf-8")) + json.load(open(os.path.join(SRC, "npc.json"), encoding="utf-8")); LIDE = json.load(open(os.path.join(SRC, "lide.json"), encoding="utf-8"))
AN = json.load(open(os.path.join(SRC, "animace", "animace.json"), encoding="utf-8")); RK = json.load(open(os.path.join(SRC, "rekvizity", "rekvizity.json"), encoding="utf-8"))
JEN = next((x for x in ("animace", "lide") if x in sys.argv[1:] or os.environ.get("POSTAVY_JEN") == x), "")
tools = unreal.AssetToolsHelpers.get_asset_tools(); lib = unreal.EditorAssetLibrary; mel = unreal.MaterialEditingLibrary


def sp(o, **kw):
    for k, v in kw.items():
        try: o.set_editor_property(k, v)
        except Exception as e: unreal.log_warning(f"Postavy: {type(o).__name__}.{k}: {e}")


def task(f, dst, name, opts=None):
    t = unreal.AssetImportTask(); sp(t, filename=f, destination_path=dst, destination_name=name, automated=True, replace_existing=True, save=True)
    if opts: sp(t, options=opts)
    tools.import_asset_tasks([t]); return lib.load_asset(f"{dst}/{name}")


def texture(fn):
    n = os.path.splitext(fn)[0]; p = f"{DST}/Textury/{n}"
    if lib.does_asset_exist(p): return lib.load_asset(p)
    t = task(os.path.join(SRC, "textury", fn), f"{DST}/Textury", n)
    if n.endswith("_N"): sp(t, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP)
    elif n.endswith("_ORM"): sp(t, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_MASKS)
    lib.save_loaded_asset(t); return t


def master(name, masked=False, orm=False):
    p = f"{DST}/Materialy/{name}"
    if lib.does_asset_exist(p): return lib.load_asset(p)
    m = tools.create_asset(name, f"{DST}/Materialy", unreal.Material, unreal.MaterialFactoryNew())
    P = unreal.MaterialProperty
    def tex(par, y, st, default):
        e = mel.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -600, y); sp(e, parameter_name=par, sampler_type=st)
        if default: sp(e, texture=default)
        return e
    ST = unreal.MaterialSamplerType
    bc = tex("BaseColor", -300, ST.SAMPLERTYPE_COLOR, texture("T_Doplnky_BC.png")); mel.connect_material_property(bc, "RGB", P.MP_BASE_COLOR)
    if orm:
        o = tex("ORM", 0, ST.SAMPLERTYPE_MASKS, texture("T_Doplnky_ORM.png")); mel.connect_material_property(o, "G", P.MP_ROUGHNESS); mel.connect_material_property(o, "B", P.MP_METALLIC)
        e = tex("Emissive", 300, ST.SAMPLERTYPE_COLOR, texture("T_Doplnky_E.png")); s = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, 550); sp(s, parameter_name="EmissiveSila", default_value=3.0)
        x = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, 350); mel.connect_material_expressions(e, "RGB", x, "A"); mel.connect_material_expressions(s, "", x, "B"); mel.connect_material_property(x, "", P.MP_EMISSIVE_COLOR)
    else:
        for par, y, pr, v in (("Drsnost", 0, P.MP_ROUGHNESS, .7), ("Kov", 100, P.MP_METALLIC, 0.)):
            s = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -400, y); sp(s, parameter_name=par, default_value=v); mel.connect_material_property(s, "", pr)
        flat = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"); n = tex("Normal", 250, ST.SAMPLERTYPE_NORMAL, flat); mel.connect_material_property(n, "RGB", P.MP_NORMAL)
    if masked:
        sp(m, blend_mode=unreal.BlendMode.BLEND_MASKED, two_sided=True, opacity_mask_clip_value=.4); mel.connect_material_property(bc, "A", P.MP_OPACITY_MASK)
    try: mel.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    except Exception as e: unreal.log_warning(str(e))
    mel.recompile_material(m); lib.save_loaded_asset(m); return m


def instance(asset, s):
    par = M_ORM if s["orm"] else (M_MASK if s["alpha"] else M_BASE); n = f"MI_{asset}_{s['slot'][2:]}"; p = f"{DST}/Materialy/{n}"
    mi = lib.load_asset(p) if lib.does_asset_exist(p) else tools.create_asset(n, f"{DST}/Materialy", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, par)
    for key, pn in (("bc", "BaseColor"), ("n", "Normal"), ("orm", "ORM"), ("e", "Emissive")):
        if s.get(key): mel.set_material_instance_texture_parameter_value(mi, pn, texture(s[key]))
    if not s["orm"]:
        mel.set_material_instance_scalar_parameter_value(mi, "Drsnost", s["rough"]); mel.set_material_instance_scalar_parameter_value(mi, "Kov", s["metal"])
    mel.update_material_instance(mi); lib.save_loaded_asset(mi); return mi


def ui(kind, skel=None):
    u = unreal.FbxImportUI(); sp(u, automated_import_should_detect_type=False, import_materials=False, import_textures=False, create_physics_asset=False)
    if skel: sp(u, skeleton=skel)
    if kind == "mesh":
        sp(u, mesh_type_to_import=unreal.FBXImportType.FBXIT_SKELETAL_MESH, original_import_type=unreal.FBXImportType.FBXIT_SKELETAL_MESH, import_as_skeletal=True, import_mesh=True, import_animations=False)
        sp(u.get_editor_property("skeletal_mesh_import_data"), normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, convert_scene=True, convert_scene_unit=False, force_front_x_axis=False, import_uniform_scale=1.0, import_morph_targets=False)
    else:
        sp(u, mesh_type_to_import=unreal.FBXImportType.FBXIT_ANIMATION, original_import_type=unreal.FBXImportType.FBXIT_ANIMATION, import_as_skeletal=True, import_mesh=False, import_animations=True)
        sp(u.get_editor_property("anim_sequence_import_data"), animation_length=unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME, import_bone_tracks=True, remove_redundant_keys=False, use_default_sample_rate=False, custom_sample_rate=30,
           convert_scene=True, convert_scene_unit=False, force_front_x_axis=False, import_uniform_scale=1.0)
    return u


M_BASE, M_MASK, M_ORM = master("M_Postava"), master("M_Postava_Vlasy", masked=True), master("M_Postava_Doplnky", orm=True)
skel_path = f"{DST}/SKEL_Postava"; skel = lib.load_asset(skel_path) if lib.does_asset_exist(skel_path) else None
if JEN and skel is None: unreal.log_warning("Postavy: kostra v projektu není, importují se i postavy"); JEN = ""
for k in ([] if JEN else K):
    asset = os.path.splitext(os.path.basename(k["mesh"]))[0]; sm = task(os.path.join(SRC, k["mesh"]), f"{DST}/Modely", asset, ui("mesh", skel))
    if not sm: unreal.log_error(f"Postavy: {asset} se nenaimportoval"); continue
    if skel is None:
        skel = sm.get_editor_property("skeleton"); lib.rename_loaded_asset(skel, skel_path); skel = lib.load_asset(skel_path)
    by = {s["slot"]: s for s in k["materialy"]}; mats = sm.get_editor_property("materials"); new = []
    for m in mats:
        sl = str(m.get_editor_property("imported_material_slot_name") or m.get_editor_property("material_slot_name")); s = by.get(sl) or by.get(str(m.get_editor_property("material_slot_name")))
        if s: m.set_editor_property("material_interface", instance(asset[3:], s))
        else: unreal.log_warning(f"Postavy: {asset}: neznámý slot {sl}")
        new.append(m)
    sm.set_editor_property("materials", new)
    try: unreal.EditorSkeletalMeshLibrary.regenerate_lod(sm, 3)                      # úspornější verze pro postavy v dálce
    except Exception as e: unreal.log_warning(f"Postavy: LOD {asset}: {e}")
    lib.save_loaded_asset(sm); b = sm.get_bounds().box_extent; unreal.log(f"Postavy: {asset} OK, výška cca {b.z*2:.0f} cm")
for n, a in ({} if JEN == "lide" else AN).items():
    s = task(os.path.join(SRC, a["soubor"]), f"{DST}/Animace", "A_" + n, ui("anim", skel)); unreal.log(f"Postavy: A_{n} {'OK' if s else 'CHYBA'}")
# náhodní lidé do města: barva vrcholů říká, co se smí obarvit (R vlasy, G vršek, B spodek, A doplněk), barvy dává hra parametry materiálu
def mat_lide():
    p = f"{DST}/Lide/M_Lide"
    if lib.does_asset_exist(p): return lib.load_asset(p)
    m = tools.create_asset("M_Lide", f"{DST}/Lide", unreal.Material, unreal.MaterialFactoryNew()); P = unreal.MaterialProperty; sp(m, two_sided=True)
    def e(cls, x, y, **kw): o = mel.create_material_expression(m, cls, x, y); sp(o, **kw); return o
    t = e(unreal.MaterialExpressionTextureSampleParameter2D, -500, -500, parameter_name="BaseColor", sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, texture=texture("T_Lide_BC.jpg")); vc = e(unreal.MaterialExpressionVertexColor, -1500, 0); pred = e(unreal.MaterialExpressionConstant3Vector, -1500, -250, constant=unreal.LinearColor(1, 1, 1, 1))
    for i, (par, kanal, barva) in enumerate((("VlasyBarva", "R", (.10, .05, .03)), ("VrchBarva", "G", (.12, .16, .25)), ("SpodekBarva", "B", (.03, .04, .08)), ("DoplnekBarva", "A", (.30, .10, .05)))):
        v = e(unreal.MaterialExpressionVectorParameter, -1500, 250 + 200 * i, parameter_name=par, default_value=unreal.LinearColor(*barva, 1)); d = e(unreal.MaterialExpressionMultiply, -1200 + 200 * i, 250 + 200 * i, const_b=1 / LIDE["seda_linearni"]); mel.connect_material_expressions(v, "", d, "A")
        l = e(unreal.MaterialExpressionLinearInterpolate, -1000 + 200 * i, 0); mel.connect_material_expressions(pred, "", l, "A"); mel.connect_material_expressions(d, "", l, "B"); mel.connect_material_expressions(vc, kanal, l, "Alpha"); pred = l
    x = e(unreal.MaterialExpressionMultiply, -150, -300); mel.connect_material_expressions(t, "RGB", x, "A"); mel.connect_material_expressions(pred, "", x, "B"); mel.connect_material_property(x, "", P.MP_BASE_COLOR)
    r = e(unreal.MaterialExpressionScalarParameter, -400, 200, parameter_name="Drsnost", default_value=.82); mel.connect_material_property(r, "", P.MP_ROUGHNESS)
    try: mel.set_material_usage(m, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    except Exception as x: unreal.log_warning(str(x))
    mel.recompile_material(m); lib.save_loaded_asset(m); return m


if JEN != "animace":
    M_LIDE = mat_lide(); lod_ok = 0
    for x in LIDE["lide"]:
        n = "SK_Lide_" + x["id"]; u = ui("mesh", skel); sp(u.get_editor_property("skeletal_mesh_import_data"), vertex_color_import_option=unreal.VertexColorImportOption.REPLACE); sm = task(os.path.join(SRC, x["mesh"]), f"{DST}/Lide", n, u)
        if not sm: unreal.log_error(f"Postavy: {n} se nenaimportoval"); continue
        ms = sm.get_editor_property("materials"); [q.set_editor_property("material_interface", M_LIDE) for q in ms]; sm.set_editor_property("materials", ms); ok = True
        for i in (1, 2):                                                             # hotové úrovně, když je editor nevezme, vyrobí si vlastní
            try: ok = ok and unreal.EditorSkeletalMeshLibrary.import_lod(sm, i, os.path.join(SRC, "lide", "lod", f"{n}_LOD{i}.fbx")) == i
            except Exception as e: ok = False; unreal.log_warning(f"Postavy: LOD {n}: {e}")
        if not ok:
            try: unreal.EditorSkeletalMeshLibrary.regenerate_lod(sm, 4)
            except Exception as e: unreal.log_warning(f"Postavy: LOD {n}: {e}")
        lod_ok += ok; ms = sm.get_editor_property("materials"); [q.set_editor_property("material_interface", M_LIDE) for q in ms]; sm.set_editor_property("materials", ms); lib.save_loaded_asset(sm)
    unreal.log(f"Postavy: náhodní lidé {len(LIDE['lide'])}, z toho {lod_ok} s hotovými úrovněmi podrobnosti")
# nářadí do rukou: jeden materiál s barvou, drsností a kovem, instance podle rekvizity.json
def mat_rekvizity():
    p = f"{DST}/Rekvizity/M_Rekvizita"
    if lib.does_asset_exist(p): return lib.load_asset(p)
    m = tools.create_asset("M_Rekvizita", f"{DST}/Rekvizity", unreal.Material, unreal.MaterialFactoryNew()); P = unreal.MaterialProperty
    c = mel.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -400, -200); sp(c, parameter_name="Barva", default_value=unreal.LinearColor(.5, .5, .5, 1)); mel.connect_material_property(c, "", P.MP_BASE_COLOR)
    for par, y, pr, v in (("Drsnost", 50, P.MP_ROUGHNESS, .5), ("Kov", 150, P.MP_METALLIC, 0.)):
        s = mel.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -400, y); sp(s, parameter_name=par, default_value=v); mel.connect_material_property(s, "", pr)
    mel.recompile_material(m); lib.save_loaded_asset(m); return m


M_REK = mat_rekvizity(); MR = {}
for n, d in RK["materialy"].items():
    i = "MI_Rek_" + n[2:]; p = f"{DST}/Rekvizity/{i}"; mi = lib.load_asset(p) if lib.does_asset_exist(p) else tools.create_asset(i, f"{DST}/Rekvizity", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, M_REK); mel.set_material_instance_vector_parameter_value(mi, "Barva", unreal.LinearColor(*d["barva"], 1)); mel.set_material_instance_scalar_parameter_value(mi, "Drsnost", d["drsnost"]); mel.set_material_instance_scalar_parameter_value(mi, "Kov", float(d["kov"]))
    mel.update_material_instance(mi); lib.save_loaded_asset(mi); MR[n] = mi
for n, d in ({} if JEN == "lide" else RK["modely"]).items():
    u = unreal.FbxImportUI(); sp(u, automated_import_should_detect_type=False, import_materials=False, import_textures=False, import_as_skeletal=False, import_mesh=True, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, original_import_type=unreal.FBXImportType.FBXIT_STATIC_MESH)
    sp(u.get_editor_property("static_mesh_import_data"), combine_meshes=True, auto_generate_collision=False, generate_lightmap_u_vs=False, convert_scene=True, convert_scene_unit=False, force_front_x_axis=False, import_uniform_scale=1.0, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    m = task(os.path.join(SRC, d["soubor"]), f"{DST}/Rekvizity", n, u)
    if not m: unreal.log_error(f"Postavy: {n} se nenaimportoval"); continue
    for i, x in enumerate(m.get_editor_property("static_materials")):
        sl = str(x.get_editor_property("imported_material_slot_name") or x.get_editor_property("material_slot_name")); m.set_material(i, MR.get(sl, M_REK))
    lib.save_loaded_asset(m); unreal.log(f"Postavy: {n} OK")
for k in ([] if JEN else K):                                             # náhledy do obchodu
    if k.get("nahled"):
        t = task(os.path.join(SRC, k["nahled"]), f"{DST}/Nahledy", "T_Nahled_" + k["id"]); sp(t, compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, lod_group=unreal.TextureGroup.TEXTUREGROUP_UI); lib.save_loaded_asset(t)
unreal.log(f"Postavy: hotovo, {len(K)} postav, {len(AN)} animací, {len(RK['modely'])} věcí do ruky")
