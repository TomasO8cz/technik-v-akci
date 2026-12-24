"""Vytvoří v editoru materiály a level hry (/Game/Generated). Spouští se uvnitř UE."""
import unreal

DIR = "/Game/Generated"
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()


def new_material(name):
    path = f"{DIR}/{name}"
    if eal.does_asset_exist(path):
        mat = eal.load_asset(path)
        mel.delete_all_material_expressions(mat)
        return mat
    return tools.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())


def node(mat, cls, x=-500, y=0, **props):
    n = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def const(mat, value, prop, y):
    n = node(mat, unreal.MaterialExpressionConstant, -300, y, r=value)
    mel.connect_material_property(n, "", prop)


def custom(mat, code, inputs, out=unreal.CustomMaterialOutputType.CMOT_FLOAT3, y=0):
    cins = []
    for name in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", name)
        cins.append(ci)
    n = node(mat, unreal.MaterialExpressionCustom, -350, y, code=code, inputs=cins, output_type=out)
    for name, (src, pin) in inputs.items():
        mel.connect_material_expressions(src, pin, n, name)
    return n


def finish(mat):
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)


NOISE = """
struct FN {
  float H(float2 q) { q = fmod(abs(q), 4096.0); float3 a = frac(float3(q.xyx) * 0.1031); a += dot(a, a.yzx + 33.33); return frac((a.x + a.y) * a.z); }
  float N(float2 x) { float2 i = floor(x); float2 f = frac(x); f = f*f*(3-2*f);
    return lerp(lerp(H(i), H(i+float2(1,0)), f.x), lerp(H(i+float2(0,1)), H(i+float2(1,1)), f.x), f.y); }
};
FN n;
"""


def terrain_material():
    """Ortofoto v dálce, zblízka dlažba nebo tráva obarvená podle ortofota (fotka je tam jen rozmazaná)."""
    m = new_material("M_Terrain")
    tex = node(m, unreal.MaterialExpressionTextureObjectParameter, -700, 0, parameter_name="Ortho",
               texture=eal.load_asset("/Engine/EngineResources/DefaultTexture"))
    uv = node(m, unreal.MaterialExpressionTextureCoordinate, -700, 180)
    pos = node(m, unreal.MaterialExpressionWorldPosition, -700, 300)
    cam = node(m, unreal.MaterialExpressionCameraPositionWS, -700, 450)
    c = custom(m, NOISE + """
float3 sharp = Texture2DSample(Tex, TexSampler, UV).rgb;
float3 avg = Texture2DSampleLevel(Tex, TexSampler, UV, 3.5).rgb;
float2 p = P.xy / 100.0;
float dist = length(Cam - P) / 100.0;
float near = 1.0 - smoothstep(18.0, 75.0, dist);
float aa = saturate(1.0 - max(length(ddx(p)), length(ddy(p))) * 14.0);
float lum = dot(avg, float3(0.3, 0.59, 0.11));
float grass = smoothstep(0.98, 1.12, avg.g / max(max(avg.r, avg.b * 1.15), 0.001));
// tmavý zelenavý povrch je les nebo stín v trávě, ne dlažba
grass = max(grass, (1.0 - smoothstep(0.05, 0.1, lum)) * smoothstep(0.92, 1.0, avg.g / max(max(avg.r, avg.b), 0.001)));
float blades = n.N(p * 14.0) * 0.6 + n.N(p * 3.0) * 0.4;
float3 g = avg * float3(0.85, 1.05, 0.7) * (1.0 + (blades - 0.5) * 0.9 * aa + (n.N(p * 0.35) - 0.5) * 0.35);
float2 tile = abs(frac(p / 0.6) - 0.5);
float joint = smoothstep(0.455, 0.49, max(tile.x, tile.y)) * aa;
float grain = n.N(p * 22.0) * 0.5 + n.N(p * 6.0) * 0.5;
float3 base = lerp(avg, lum * float3(1.03, 1.0, 0.95), 0.7) * 0.9 + 0.015;
float3 pave = base * (1.0 + (grain - 0.5) * 0.35 * aa + (n.N(p * 0.25) - 0.5) * 0.22 - joint * 0.28);
float3 detail = lerp(pave, g, grass);
return lerp(sharp * 1.05, lerp(detail, sharp, 0.1), near);
""", {"Tex": (tex, ""), "UV": (uv, ""), "P": (pos, ""), "Cam": (cam, "")})
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    const(m, 0.95, unreal.MaterialProperty.MP_ROUGHNESS, 450)
    const(m, 0.12, unreal.MaterialProperty.MP_SPECULAR, 550)
    finish(m)


def road_material():
    """Silnice, chodníky a koleje: barva z vrcholů se zrnem asfaltu."""
    m = new_material("M_Road")
    vc = node(m, unreal.MaterialExpressionVertexColor, -700, 0)
    pos = node(m, unreal.MaterialExpressionWorldPosition, -700, 250)
    c = custom(m, NOISE + """
float2 p = P.xy / 100.0;
float aa = saturate(1.0 - max(length(ddx(p)), length(ddy(p))) * 14.0);
float grain = n.N(p * 25.0) * 0.55 + n.N(p * 7.0) * 0.45;
float patch = n.N(p * 0.45) * 0.6 + n.N(p * 0.09) * 0.4;
return pow(abs(Col), 2.2) * 0.82 * (1.0 + (grain - 0.5) * 0.55 * aa + (patch - 0.5) * 0.3);
""", {"Col": (vc, ""), "P": (pos, "")})
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    const(m, 0.88, unreal.MaterialProperty.MP_ROUGHNESS, 300)
    const(m, 0.2, unreal.MaterialProperty.MP_SPECULAR, 400)
    m.set_editor_property("two_sided", True)
    finish(m)

def roof_material():
    m = new_material("M_Roof")
    tex = node(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, 0, parameter_name="Ortho",
               texture=eal.load_asset("/Engine/EngineResources/DefaultTexture"))
    # svislé plochy (komíny, věže) by z leteckého snímku dostaly jen šmouhy, proto dostanou beton
    nrm = node(m, unreal.MaterialExpressionVertexNormalWS, -700, 220)
    c = custom(m, "return lerp(float3(0.23, 0.215, 0.2), T, smoothstep(0.2, 0.4, abs(N.z)));",
               {"T": (tex, "RGB"), "N": (nrm, "")})
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    const(m, 0.8, unreal.MaterialProperty.MP_ROUGHNESS, 300)
    const(m, 0.25, unreal.MaterialProperty.MP_SPECULAR, 400)
    m.set_editor_property("two_sided", True)
    finish(m)


def wall_material():
    m = new_material("M_Wall")
    uv = node(m, unreal.MaterialExpressionTextureCoordinate, -700, 0)
    vc = node(m, unreal.MaterialExpressionVertexColor, -700, 200)
    mask = custom(m, """
float2 cell = float2(UV.x / 2.6, UV.y / 3.0);
float2 f = frac(cell);
float2 w = fwidth(cell);
float wx = smoothstep(0.27 - w.x, 0.27 + w.x, f.x) - smoothstep(0.73 - w.x, 0.73 + w.x, f.x);
float wy = smoothstep(0.30 - w.y, 0.30 + w.y, f.y) - smoothstep(0.78 - w.y, 0.78 + w.y, f.y);
float above = step(1.0, UV.y);
float detail = saturate(1.0 - max(w.x, w.y) * 2.2);
float win = lerp(0.22, wx * wy, detail) * above;
float frame = (smoothstep(0.23, 0.27, f.x) - smoothstep(0.73, 0.77, f.x)) *
              (smoothstep(0.26, 0.30, f.y) - smoothstep(0.78, 0.82, f.y));
frame = saturate(frame - wx * wy) * detail * above;
float cross = (1.0 - smoothstep(0.012, 0.02, abs(f.x - 0.5))) * wx * wy * detail * above;
return float3(win, saturate(frame + cross), detail);
""", {"UV": (uv, "")}, y=0)
    color = custom(m, """
float3 base = pow(abs(Col), 2.2);
base *= lerp(0.62, 1.0, step(0.7, UV.y));
float2 wp = fmod(abs(UV), 512.0) * 3.0;
float2 wi = floor(wp); float2 wf = frac(wp); wf = wf*wf*(3-2*wf);
#define WH(q) frac(sin(dot(q, float2(12.9898, 78.233))) * 43758.5453)
float stain = lerp(lerp(WH(wi), WH(wi+float2(1,0)), wf.x), lerp(WH(wi+float2(0,1)), WH(wi+float2(1,1)), wf.x), wf.y);
base *= 0.92 + 0.13 * stain * M.z + 0.065 * (1 - M.z);
float2 cell = floor(float2(UV.x / 2.6, UV.y / 3.0));
float h = frac(sin(dot(cell, float2(12.9898, 78.233))) * 43758.5453);
float3 glass = lerp(float3(0.025, 0.04, 0.07), float3(0.11, 0.16, 0.24), h * M.z + 0.5 * (1 - M.z));
float ledge = 1.0 - 0.18 * (1.0 - smoothstep(0.0, 0.05, frac(UV.y / 3.0))) * M.z * step(1.0, UV.y);
float3 c = lerp(base * ledge, glass, M.x);
return lerp(c, float3(0.75, 0.74, 0.72), M.y);
""", {"UV": (uv, ""), "Col": (vc, ""), "M": (mask, "")}, y=250)
    rough = custom(m, "return lerp(0.85, 0.12, M.x);", {"M": (mask, "")},
                   out=unreal.CustomMaterialOutputType.CMOT_FLOAT1, y=500)
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    m.set_editor_property("two_sided", True)
    finish(m)


def vertex_material(name, rough, spec):
    m = new_material(name)
    vc = node(m, unreal.MaterialExpressionVertexColor, -700, 0)
    c = custom(m, "return pow(abs(Col), 2.2);", {"Col": (vc, "")})
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    const(m, rough, unreal.MaterialProperty.MP_ROUGHNESS, 300)
    const(m, spec, unreal.MaterialProperty.MP_SPECULAR, 400)
    m.set_editor_property("two_sided", True)
    finish(m)


def tint_material():
    m = new_material("M_Tint")
    col = node(m, unreal.MaterialExpressionVectorParameter, -500, 0, parameter_name="Color",
               default_value=unreal.LinearColor(0.5, 0.5, 0.5, 1))
    rough = node(m, unreal.MaterialExpressionScalarParameter, -500, 250, parameter_name="Rough", default_value=0.6)
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    finish(m)


def glow_material():
    m = new_material("M_Glow")
    col = node(m, unreal.MaterialExpressionVectorParameter, -600, 0, parameter_name="Color",
               default_value=unreal.LinearColor(1, 0.6, 0.1, 1))
    power = node(m, unreal.MaterialExpressionScalarParameter, -600, 250, parameter_name="Power", default_value=2.0)
    mul = node(m, unreal.MaterialExpressionMultiply, -300, 0)
    mel.connect_material_expressions(col, "", mul, "A")
    mel.connect_material_expressions(power, "", mul, "B")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mel.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    finish(m)


def video_material():
    m = new_material("M_Video")
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_UI)
    tex = node(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, 0, parameter_name="Video",
               texture=eal.load_asset("/Engine/EngineResources/DefaultTexture"))
    mel.connect_material_property(tex, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    finish(m)


def level():
    path = f"{DIR}/Brno"
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if eal.does_asset_exist(path):
        les.load_level(path)
        return
    les.new_level(path)
    spawn = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class
    zero = unreal.Vector(0, 0, 30000)
    sun = spawn(unreal.DirectionalLight, zero, unreal.Rotator(roll=0, pitch=-42, yaw=-35))
    lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_editor_property("intensity", 4.0)
    lc.set_editor_property("light_color", unreal.Color(r=255, g=244, b=228))
    lc.set_editor_property("atmosphere_sun_light", True)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("dynamic_shadow_distance_movable_light", 40000.0)
    spawn(unreal.SkyAtmosphere, zero)
    sky = spawn(unreal.SkyLight, zero)
    sc = sky.get_component_by_class(unreal.SkyLightComponent)
    sc.set_mobility(unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("real_time_capture", True)
    sc.set_editor_property("intensity", 1.1)
    fog = spawn(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 20000))
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.004)
    fc.set_editor_property("fog_height_falloff", 0.05)
    fc.set_editor_property("start_distance", 60000.0)
    les.save_current_level()


def main():
    eal.make_directory(DIR)
    for f in (terrain_material, road_material, roof_material, wall_material, tint_material, glow_material, video_material):
        f()
    vertex_material("M_Flat", 0.9, 0.2)
    vertex_material("M_Water", 0.08, 0.5)
    level()
    unreal.log("TVA: assety hotové")


main()
