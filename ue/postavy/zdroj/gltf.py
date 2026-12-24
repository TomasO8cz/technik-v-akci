"""glTF pro HTML verzi: blender -b -P gltf.py -- [id…|animace|rekvizity] → ../gltf/*.glb (metry, Y nahoru, čelem k +Z).
Postavy projdou gltfpackem (cesta v GLTFPACK, npm gltfpack): SK_X.glb pro hráče a SK_X_dav.glb (méně trojúhelníků, textury 512) pro chodce v dálce.
"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
import struct, subprocess, tempfile, shutil
from PIL import Image
from klip import JM, IX, RODIC, R0, P0, mat2q, j, q2mat
D = os.path.join(OUT, "gltf"); os.makedirs(D, exist_ok=True); YZ = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float); META = [x for f in ("katalog.json", "npc.json") for x in json.load(open(os.path.join(OUT, f)))]


def cti(p):
    b = open(p, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; return json.loads(b[20:20 + n]), b[28 + n:]
def pis(p, J, B):
    J["buffers"] = [{"byteLength": len(B)}]; t = json.dumps(J, separators=(",", ":"), ensure_ascii=False).encode(); t += b" " * (-len(t) % 4); B = bytes(B) + b"\0" * (-len(B) % 4)
    open(p, "wb").write(struct.pack("<III", 0x46546C67, 2, 28 + len(t) + len(B)) + struct.pack("<II", len(t), 0x4E4F534A) + t + struct.pack("<II", len(B), 0x004E4942) + B)
def uprav(p, f):
    J, B = cti(p); f(J); pis(p, J, B)


def postava(pid, dav):
    k = next(m for m in META if m["id"] == pid); jm = os.path.splitext(os.path.basename(k["mesh"]))[0]; bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, pid + ".blend")); tmp = tempfile.mkdtemp(); TEX = os.path.join(OUT, "textury"); S = {m["slot"]: m for m in k["materialy"]}
    def obr(fn, mx, otoc=False):
        o = Image.open(os.path.join(TEX, fn)); a = o.mode in ("RGBA", "LA", "P") and o.convert("RGBA").getextrema()[3][0] < 250; o = o.convert("RGBA" if a else "RGB"); r = min(1, mx / max(o.size))
        if r < 1: o = o.resize([max(1, round(q * r)) for q in o.size], Image.LANCZOS)
        if otoc: q = o.split(); o = Image.merge("RGB", (q[0], q[1].point(lambda v: 255 - v), q[2]))          # normály DirectX → OpenGL
        n = os.path.join(tmp, os.path.splitext(fn)[0] + (".png" if a or max(o.size) <= 256 else ".jpg")); o.save(n, **({} if n.endswith("png") else dict(quality=84))); return bpy.data.images.load(n, check_existing=True)
    for sl, m in S.items():                                              # čisté materiály jen s tím, co glTF umí
        mt = bpy.data.materials[sl]; nt = mt.node_tree; nt.nodes.clear(); p = nt.nodes.new("ShaderNodeBsdfPrincipled"); o = nt.nodes.new("ShaderNodeOutputMaterial"); L = nt.links.new; L(p.outputs[0], o.inputs[0]); mx = (512 if dav else 1024) if sl != "M_Oci" and not m["alpha"] or sl in ("M_Vlasy", "M_Potisk") else 256 if dav else 512
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = obr(m["bc"], mx); L(t.outputs[0], p.inputs["Base Color"])
        if m["alpha"]: L(t.outputs[1], p.inputs["Alpha"])
        p.inputs["Roughness"].default_value = m.get("rough") or .7; p.inputs["Metallic"].default_value = m.get("metal") or 0
        if m.get("n") and not dav: t = nt.nodes.new("ShaderNodeTexImage"); t.image = obr(m["n"], 1024, True); t.image.colorspace_settings.name = "Non-Color"; n = nt.nodes.new("ShaderNodeNormalMap"); L(t.outputs[0], n.inputs["Color"]); L(n.outputs[0], p.inputs["Normal"])
        if m.get("orm"): t = nt.nodes.new("ShaderNodeTexImage"); t.image = obr(m["orm"], 256); t.image.colorspace_settings.name = "Non-Color"; s = nt.nodes.new("ShaderNodeSeparateColor"); L(t.outputs[0], s.inputs[0]); L(s.outputs[1], p.inputs["Roughness"]); L(s.outputs[2], p.inputs["Metallic"])
        if m.get("e"): t = nt.nodes.new("ShaderNodeTexImage"); t.image = obr(m["e"], 256); L(t.outputs[0], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 1
    rig = bpy.data.objects["Armature"]; rig.animation_data_clear()
    for pb in rig.pose.bones: pb.matrix_basis = Matrix()
    hr = os.path.join(tmp, "a.glb"); bpy.ops.export_scene.gltf(filepath=hr, export_format="GLB", export_animations=False, export_yup=True, export_apply=False, export_skins=True, export_def_bones=False, export_morph=False, export_extras=False, export_cameras=False, export_lights=False)
    def mat(J):
        for m in J["materials"]:
            if S[m["name"]]["alpha"]: m["alphaMode"] = "MASK"; m["alphaCutoff"] = .25 if m["name"] in ("M_Oboci", "M_Rasy") else .4; m["doubleSided"] = True
            else: m.pop("alphaMode", None); m["doubleSided"] = False
            if m["name"] == "M_Doplnky": m["emissiveFactor"] = [1, 1, 1]; m.get("extensions", {}).pop("KHR_materials_emissive_strength", None)
    uprav(hr, mat); cil = os.path.join(D, jm + ("_dav" if dav else "") + ".glb"); r = subprocess.run([os.environ["GLTFPACK"], "-i", hr, "-o", cil, "-kn", "-km", "-vpf", "-vtf"] + (["-si", "0.3", "-slb"] if dav else []), capture_output=True, text=True); shutil.rmtree(tmp)
    if r.returncode: raise RuntimeError(r.stdout + r.stderr)
    J, _ = cti(cil); tr = sum(J["accessors"][q["indices"]]["count"] for m in J["meshes"] for q in m["primitives"]) // 3; print("HOTOVO", os.path.basename(cil), os.path.getsize(cil) // 1024, "kB", tr, "troj.", J.get("extensionsUsed")); return cil


def animace(cil, jmena, vzor):
    """Jedna kostra + všechny animace. Natočení v 16 bitech, klíče jen tam, kde je potřeba (odchylka do 0,2° / 0,5 mm)."""
    J0, _ = cti(vzor); uz = {n.get("name"): n for n in J0["nodes"]}; B = bytearray(); J = dict(asset=dict(version="2.0", generator="technik-v-akci"), scene=0, scenes=[dict(nodes=[0])], nodes=[], bufferViews=[], accessors=[], animations=[]); casy = {}
    for i, b in enumerate(JM):
        s = uz[b]; J["nodes"].append({"name": b, **{q: s[q] for q in ("translation", "rotation", "scale") if q in s}}); c = [k for k, p in enumerate(RODIC) if p == i]
        if c: J["nodes"][-1]["children"] = c
    def acc(a, typ, norm=False, mm=False):
        B.extend(b"\0" * (-len(B) % 4)); J["bufferViews"].append(dict(buffer=0, byteOffset=len(B), byteLength=a.nbytes)); B.extend(a.tobytes()); q = dict(bufferView=len(J["bufferViews"]) - 1, componentType={"f": 5126, "h": 5122}[a.dtype.char], count=len(a), type=typ)
        if norm: q["normalized"] = True
        if mm: q["min"] = [float(a.min())]; q["max"] = [float(a.max())]
        J["accessors"].append(q); return len(J["accessors"]) - 1
    def klice(X, tol, uhel):
        n = len(X); od = lambda a, b: 2 * np.degrees(np.arccos(np.clip(np.abs((a * b).sum(-1)), 0, 1))) if uhel else np.abs(a - b).max(-1); K = [0]
        if od(X, X[:1]).max() < tol: return [0]
        def dal(a, b):
            if b - a < 2: return
            u = (np.arange(a + 1, b) - a)[:, None] / (b - a); Y = X[a] * (1 - u) + X[b] * u; Y = Y / np.linalg.norm(Y, axis=-1, keepdims=True) if uhel else Y; e = od(X[a + 1:b], Y); m = int(e.argmax())
            if e[m] > tol: m += a + 1; dal(a, m); K.append(m); dal(m, b)
        dal(0, n - 1); return sorted(set(K + [n - 1]))
    for jm in jmena:
        d = np.load(os.path.join(HERE, "animace_data", jm + ".npz")); ii = [list(d["bones"]).index(n) for n in JM]; Q = d["rot"][:, ii].astype(float); L = d["loc"][:, IX["pelvis"]].astype(float); F = len(Q); an = dict(name=jm, channels=[], samplers=[])
        def cas(K):
            t = (np.array(K) / 30).astype(np.float32); k = t.tobytes()
            if k not in casy: casy[k] = acc(t, "SCALAR", mm=True)
            return casy[k]
        def kanal(i, cesta, K, a): an["samplers"].append(dict(input=cas(K), output=a)); an["channels"].append(dict(sampler=len(an["samplers"]) - 1, target=dict(node=i, path=cesta)))
        for i, b in enumerate(JM):
            if RODIC[i] < 0: continue
            q = mat2q(R0[RODIC[i]].T @ R0[i] @ q2mat(Q[:, i]))
            for f in range(1, F): q[f] = q[f] if (q[f] * q[f - 1]).sum() >= 0 else -q[f]
            K = klice(q, .2, True); K = K if len(K) > 1 else [0, F - 1]; v = np.round(j(q[K])[:, [1, 2, 3, 0]] * 32767).astype(np.int16); kanal(i, "rotation", K, acc(v, "VEC4", True))
        i = IX["pelvis"]; p = RODIC[i]; T0 = R0[p].T @ (P0[i] - P0[p]); tt = T0 + (R0[p].T @ R0[i] @ L.T).T; K = klice(tt, .0005, False); K = K if len(K) > 1 else [0, F - 1]; kanal(i, "translation", K, acc(tt[K].astype(np.float32), "VEC3")); J["animations"].append(an)
    J["extensionsUsed"] = ["KHR_mesh_quantization"]; J.pop("extensionsUsed"); pis(cil, J, B); print("HOTOVO", os.path.basename(cil), os.path.getsize(cil) // 1024, "kB", len(J["animations"]), "animací"); return cil


def rekvizity():
    import pomucky
    clean_scene(); O = pomucky.udelej(); bpy.ops.object.select_all(action="SELECT")
    for m in bpy.data.materials: m.use_backface_culling = True; p = m.node_tree.nodes["Principled BSDF"].inputs["Metallic"]; p.default_value *= .35      # bez odrazové mapy by čistý kov byl černý
    c = os.path.join(D, "rekvizity.glb"); bpy.ops.export_scene.gltf(filepath=c, export_format="GLB", export_animations=False, export_yup=True, export_texcoords=False); print("HOTOVO rekvizity.glb", os.path.getsize(c) // 1024, "kB", len(O))


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [m["id"] for m in META] + ["animace", "rekvizity"]
    for x in a:
        if x == "rekvizity": rekvizity()
        elif x == "animace": animace(os.path.join(D, "animace.glb"), list(json.load(open(os.path.join(OUT, "animace", "animace.json")))), os.path.join(D, "SK_Technik.glb"))
        else: postava(x, False); postava(x, True)
