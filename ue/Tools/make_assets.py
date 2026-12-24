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
    """Silnice, chodníky a koleje: barva z vrcholů, zrno asfaltu, vodorovné značení a spáry dlažby.
    UV = (metry po délce, metry od osy), alfa = šířka v dm (silnice se značením) nebo 1 (dlažba)."""
    m = new_material("M_Road")
    vc = node(m, unreal.MaterialExpressionVertexColor, -700, 0)
    pos = node(m, unreal.MaterialExpressionWorldPosition, -700, 250)
    uv = node(m, unreal.MaterialExpressionTextureCoordinate, -700, 400)
    c = custom(m, NOISE + """
float2 p = P.xy / 100.0;
float aa = saturate(1.0 - max(length(ddx(p)), length(ddy(p))) * 14.0);
float grain = n.N(p * 25.0) * 0.55 + n.N(p * 7.0) * 0.45;
float patch = n.N(p * 0.45) * 0.6 + n.N(p * 0.09) * 0.4;
float3 c = pow(abs(Col), 2.2) * 0.82 * (1.0 + (grain - 0.5) * 0.55 * aa + (patch - 0.5) * 0.3);
float code = floor(A * 255.0 + 0.5);
float2 fw = max(fwidth(UV), 0.001);
if (code > 0.5 && code < 1.5)
{
    float2 t = abs(frac(UV / 0.5 + float2(0.0, 0.25)) - 0.5);
    float joint = smoothstep(0.44, 0.49, max(t.x, t.y)) * aa;
    c *= 1.0 - joint * 0.3 + (n.H(floor(UV / 0.5 + float2(0.0, 0.25))) - 0.5) * 0.16 * aa;
}
else if (code >= 50.0 && code <= 200.0)
{
    float w = code / 10.0;
    float v = abs(UV.y);
    float dash = step(frac(UV.x / 9.0), 0.34);
    float paint = (1.0 - smoothstep(0.07 - fw.y, 0.07 + fw.y, v)) * dash;
    if (w >= 7.9)
        paint = max(paint, 1.0 - smoothstep(0.06 - fw.y, 0.06 + fw.y, abs(v - (w * 0.5 - 0.35))));
    if (w >= 11.5)
        paint = max(paint, (1.0 - smoothstep(0.06 - fw.y, 0.06 + fw.y, abs(v - w * 0.25))) * dash);
    float far = saturate(1.0 - fw.y * 2.5);
    c = lerp(c, float3(0.5, 0.5, 0.47) * (0.75 + 0.5 * grain), paint * far * (0.6 + 0.4 * patch));
}
return c;
""", {"Col": (vc, ""), "A": (vc, "A"), "P": (pos, ""), "UV": (uv, "")})
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    const(m, 0.88, unreal.MaterialProperty.MP_ROUGHNESS, 300)
    const(m, 0.2, unreal.MaterialProperty.MP_SPECULAR, 400)
    m.set_editor_property("two_sided", True)
    finish(m)


def roof_material():
    m = new_material("M_Roof")
    tex = node(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, 0, parameter_name="Ortho",
               texture=eal.load_asset("/Engine/EngineResources/DefaultTexture"))
    nrm = node(m, unreal.MaterialExpressionVertexNormalWS, -700, 220)
    pos = node(m, unreal.MaterialExpressionWorldPosition, -700, 380)
    # svislé plochy (komíny, věže) by z leteckého snímku dostaly jen šmouhy, proto dostanou beton;
    # zblízka dostanou šikmé střechy řady tašek a ploché štěrk
    c = custom(m, NOISE + """
float3 c = lerp(float3(0.23, 0.215, 0.2), T, smoothstep(0.2, 0.4, abs(N.z)));
float3 p = P / 100.0;
float slope = smoothstep(0.985, 0.95, abs(N.z)) * step(0.3, abs(N.z));
float2 along = normalize(float2(-N.y, N.x) + 1e-5);
float2 q = float2(dot(p.xy, along) / 0.3, p.z / max(0.34 * length(N.xy), 0.08));
float aa = saturate(1.0 - max(fwidth(q.x), fwidth(q.y)) * 1.6);
float row = floor(q.y);
float2 f = frac(float2(q.x + 0.5 * fmod(abs(row), 2.0), q.y));
float shade = smoothstep(0.0, 0.3, f.y) * 0.3 + 0.78;
float gap = 1.0 - 0.18 * (1.0 - smoothstep(0.0, 0.12, min(f.x, 1.0 - f.x)));
float tone = 0.9 + 0.2 * n.H(float2(floor(q.x + 0.5 * fmod(abs(row), 2.0)), row));
c *= lerp(1.0, shade * gap * tone, slope * aa);
float flatAa = saturate(1.0 - max(length(ddx(p.xy)), length(ddy(p.xy))) * 8.0);
c *= 1.0 + (n.N(p.xy * 11.0) - 0.5) * 0.3 * flatAa * (1.0 - slope);
return c;
""", {"T": (tex, "RGB"), "N": (nrm, ""), "P": (pos, "")})
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    const(m, 0.8, unreal.MaterialProperty.MP_ROUGHNESS, 300)
    const(m, 0.25, unreal.MaterialProperty.MP_SPECULAR, 400)
    m.set_editor_property("two_sided", True)
    finish(m)


def wall_material():
    """Fasády: UV = metry po stěně a nad patou domu, barva = omítka domu, alfa = výška domu v metrech.
    Vzhled (rozměry oken, římsy, dveře, panelák) se liší dům od domu."""
    m = new_material("M_Wall")
    uv = node(m, unreal.MaterialExpressionTextureCoordinate, -700, 0)
    vc = node(m, unreal.MaterialExpressionVertexColor, -700, 200)
    mask = custom(m, """
float seed = frac(sin(dot(floor(Col * 255.0 + 0.5), float3(0.1291, 0.7823, 0.3771))) * 43758.5453); // zaokrouhlené: jinak šum po pixelech
float hm = floor(A * 255.0 + 0.5);
float panel = step(16.5, hm) * step(hm, 250.0);
float2 size = float2(lerp(lerp(2.3, 3.1, frac(seed * 7.13)), 3.0, panel),
                     lerp(lerp(3.0, 3.35, frac(seed * 13.7)), 2.8, panel));
float2 cell = UV / size;
float2 f = frac(cell);
float2 id = floor(cell);
float2 w = fwidth(cell);
float detail = saturate(1.0 - max(w.x, w.y) * 2.2);
float ground = 1.0 - step(0.5, abs(id.y));
float door = ground * step(frac(sin(id.x * 91.7 + seed * 53.1) * 4375.8), 0.14);
float x0 = lerp(lerp(lerp(0.26, 0.33, frac(seed * 3.7)), 0.17, panel), 0.3, door);
float y0 = lerp(lerp(lerp(0.24, 0.34, frac(seed * 5.3)), 0.34, panel), -0.1, door);
float y1 = lerp(lerp(0.81, 0.79, panel), 0.74, door);
float x1 = 1.0 - x0;
float wx = smoothstep(x0 - w.x, x0 + w.x, f.x) - smoothstep(x1 - w.x, x1 + w.x, f.x);
float wy = smoothstep(y0 - w.y, y0 + w.y, f.y) - smoothstep(y1 - w.y, y1 + w.y, f.y);
float above = step(0.5, UV.y);
above = max(above, door * step(0.0, UV.y));
float win = lerp(0.2, wx * wy, detail) * above;
float frame = (smoothstep(x0 - 0.05 - w.x, x0 - 0.05 + w.x, f.x) - smoothstep(x1 + 0.05 - w.x, x1 + 0.05 + w.x, f.x)) *
              (smoothstep(y0 - 0.04 - w.y, y0 - 0.04 + w.y, f.y) - smoothstep(y1 + 0.04 - w.y, y1 + 0.04 + w.y, f.y));
frame = saturate(frame - wx * wy) * detail * above;
float mid = 1.0 - smoothstep(0.01, 0.022, abs(f.x - 0.5));
float top = (1.0 - smoothstep(0.008, 0.018, abs(f.y - lerp(y0, y1, 0.7)))) * (1.0 - panel);
float cross = saturate(mid + top) * wx * wy * detail * above * (1.0 - door);
return float4(win, saturate(frame + cross), detail, door);
""", {"UV": (uv, ""), "Col": (vc, ""), "A": (vc, "A")}, out=unreal.CustomMaterialOutputType.CMOT_FLOAT4, y=0)
    color = custom(m, """
float seed = frac(sin(dot(floor(Col * 255.0 + 0.5), float3(0.1291, 0.7823, 0.3771))) * 43758.5453); // zaokrouhlené: jinak šum po pixelech
float hm = floor(A * 255.0 + 0.5);
float panel = step(16.5, hm) * step(hm, 250.0);
float2 size = float2(lerp(lerp(2.3, 3.1, frac(seed * 7.13)), 3.0, panel),
                     lerp(lerp(3.0, 3.35, frac(seed * 13.7)), 2.8, panel));
float2 cell = UV / size;
float2 f = frac(cell);
float2 id = floor(cell);
#define WH(q) frac(sin(dot(q, float2(12.9898, 78.233))) * 43758.5453)
float3 base = pow(abs(Col), 2.2);
float2 wp = fmod(abs(UV), 512.0) * 3.0;
float2 wi = floor(wp); float2 wf = frac(wp); wf = wf*wf*(3-2*wf);
float stain = lerp(lerp(WH(wi), WH(wi+float2(1,0)), wf.x), lerp(WH(wi+float2(0,1)), WH(wi+float2(1,1)), wf.x), wf.y);
base *= 0.92 + 0.13 * stain * M.z + 0.065 * (1 - M.z);
// panelák: barevné svislé pásy lodžií a spáry panelů
float loggia = panel * step(WH(float2(id.x, seed * 31.0)), 0.28) * step(0.5, id.y);
float3 accent = lerp(float3(0.42, 0.16, 0.08), float3(0.08, 0.2, 0.34), step(0.5, frac(seed * 23.0)));
accent = lerp(accent, float3(0.45, 0.33, 0.07), step(0.75, frac(seed * 41.0)));
base = lerp(base, accent, loggia * step(f.y, 0.34));
float joint = panel * M.z * max(1.0 - smoothstep(0.0, 0.01, min(f.x, 1.0 - f.x)), 1.0 - smoothstep(0.0, 0.016, min(f.y, 1.0 - f.y)));
base *= 1.0 - 0.3 * joint;
// starší domy: světlá římsa mezi patry a bosáž v přízemí
float cornice = (1.0 - panel) * step(0.4, frac(seed * 17.3)) * (1.0 - step(0.055, f.y)) * step(1.0, cell.y) * M.z;
base = lerp(base, base * 0.5 + 0.35, cornice);
float rustic = (1.0 - panel) * step(0.55, frac(seed * 29.7)) * step(cell.y, 1.0) * (1.0 - step(0.07, frac(UV.y / 0.45))) * M.z;
base *= 1.0 - 0.22 * rustic;
base *= lerp(0.55, 1.0, step(0.7, UV.y));
float h = WH(id);
float3 glass = lerp(float3(0.02, 0.035, 0.065), float3(0.11, 0.16, 0.24), h * M.z + 0.5 * (1 - M.z));
float blind = step(0.78, WH(id + 17.0)) * step(lerp(0.45, 0.65, h), f.y) * M.z;
glass = lerp(glass, float3(0.42, 0.4, 0.36), blind);
glass = lerp(glass, float3(0.09, 0.045, 0.022) * (0.8 + 0.5 * step(0.5, frac(f.x * 7.0))), M.w);
float3 c = lerp(base, glass, M.x);
float3 frameColor = lerp(float3(0.75, 0.74, 0.72), float3(0.16, 0.09, 0.05), step(0.8, frac(seed * 9.7)) * (1.0 - panel));
return lerp(c, frameColor, M.y);
""", {"UV": (uv, ""), "Col": (vc, ""), "A": (vc, "A"), "M": (mask, "")}, y=250)
    rough = custom(m, "return lerp(0.85, 0.12, M.x * (1.0 - M.w));", {"M": (mask, "")},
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


def leaf_material():
    """Listí stromů: tvar lístků se počítá z UV, v dálce se slije do celé plochy (jinak by zrnilo)."""
    m = new_material("M_Leaf")
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("opacity_mask_clip_value", 0.5)
    uv = node(m, unreal.MaterialExpressionTextureCoordinate, -700, 0)
    vc = node(m, unreal.MaterialExpressionVertexColor, -700, 200)
    mask = custom(m, NOISE + """
float2 q = UV * 2.0 - 1.0;
float blur = saturate(length(fwidth(UV)) * 9.0 - 0.25);
float leaf = 0.0;
for (int L = 0; L < 2; L++) {
  float2 g = UV * 5.0 + L * 0.5;
  float2 id = floor(g) + L * 17.0;
  float2 f = frac(g) - 0.5 - (float2(n.H(id), n.H(id + 7.0)) - 0.5) * 0.3;
  float a = n.H(id + 3.0) * 6.2831;
  float2 r = float2(f.x * cos(a) - f.y * sin(a), f.x * sin(a) + f.y * cos(a));
  leaf = max(leaf, step(length(r * float2(1.0, 1.8)), 0.52));
}
float disc = step(length(q), 0.98 - 0.12 * n.N(UV * 7.0));
float solid = step(length(q), 0.8);
return lerp(leaf * disc, solid, blur);
""", {"UV": (uv, "")}, out=unreal.CustomMaterialOutputType.CMOT_FLOAT1, y=0)
    color = custom(m, NOISE + """
float tone = 0.8 + 0.4 * n.H(floor(UV * 5.0) + 11.0);
return pow(abs(Col), 2.2) * tone;
""", {"UV": (uv, ""), "Col": (vc, "")}, y=250)
    through = custom(m, "return pow(abs(Col), 2.2) * float3(0.9, 1.1, 0.4);", {"Col": (vc, "")}, y=450)
    mel.connect_material_property(mask, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(through, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    const(m, 0.85, unreal.MaterialProperty.MP_ROUGHNESS, 600)
    const(m, 0.15, unreal.MaterialProperty.MP_SPECULAR, 700)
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


def atmosphere_extras():
    """Mraky a mírné doladění obrazu (stíny v koutech, záře, barvy). Přidá jen to, co v levelu chybí."""
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    have = {a.get_class().get_name() for a in actors.get_all_level_actors()}
    zero = unreal.Vector(0, 0, 30000)
    if "VolumetricCloud" not in have:
        cloud = actors.spawn_actor_from_class(unreal.VolumetricCloud, zero)
        comp = cloud.get_component_by_class(unreal.VolumetricCloudComponent)
        mat = eal.load_asset("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst")
        if mat:
            comp.set_editor_property("material", mat)
    if "PostProcessVolume" not in have:
        volume = actors.spawn_actor_from_class(unreal.PostProcessVolume, zero)
        volume.set_editor_property("unbound", True)
        s = volume.get_editor_property("settings")
        for name, value in (("bloom_intensity", 0.35), ("ambient_occlusion_intensity", 0.7),
                            ("ambient_occlusion_radius", 180.0), ("vignette_intensity", 0.25),
                            ("color_saturation", unreal.Vector4(1.06, 1.06, 1.06, 1.0)),
                            ("color_contrast", unreal.Vector4(1.04, 1.04, 1.04, 1.0))):
            s.set_editor_property("override_" + name, True)
            s.set_editor_property(name, value)
        volume.set_editor_property("settings", s)


def level():
    path = f"{DIR}/Brno"
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if eal.does_asset_exist(path):
        les.load_level(path)
        atmosphere_extras()
        les.save_current_level()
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
    atmosphere_extras()
    les.save_current_level()


def main():
    eal.make_directory(DIR)
    for f in (terrain_material, road_material, roof_material, wall_material, leaf_material, tint_material, glow_material, video_material):
        f()
    vertex_material("M_Flat", 0.9, 0.2)
    vertex_material("M_Water", 0.08, 0.5)
    level()
    unreal.log("TVA: assety hotové")


main()
