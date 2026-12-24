"""Seznam postav. Všechny jsou smyšlené; základ těla, oblečení a vlasů je z MakeHuman (CC0)."""
import os
import textury as T

SH = "clothes/{0}/{0}.mhclo"; HA = "hair/{0}/{0}.mhclo"


def dily(*clothes, vlasy=None, oci=True, oboci="eyebrow001", rasy="eyelashes01"):
    d = [("oci", "eyes/low-poly/low-poly.mhclo", "Eyes"), ("oboci", f"eyebrows/{oboci}/{oboci}.mhclo", "Eyebrows"), ("rasy", f"eyelashes/{rasy}/{rasy}.mhclo", "Eyelashes")]
    d += [(k, SH.format(n), "Clothes") for k, n in clothes]
    if vlasy:
        d.append(("vlasy", HA.format(vlasy), "Hair"))
    return d


def cesta(c, rel):
    return os.path.join(c["DATA"], rel)


def ukaz(c, name):                                  # jméno textury už hotové?
    return os.path.join(c["TEX"], name)


def spolecne(c, kuze, oci="brown", vlasy=None, barva_vlasu=None, oboci="eyebrow001", rasy="eyelashes01", detail=1., kuze_uprava=None):
    """Kůže, oči, obočí, řasy a vlasy."""
    pid = c["S"]["asset"]
    n = f"T_{pid}_Kuze_BC.jpg"; a = T.load(cesta(c, kuze))
    if kuze_uprava: a = kuze_uprava(a)
    T.save(a, ukaz(c, n)); c["slot"](c["skin"], "M_Kuze", n, None, .52)
    n = f"T_Oci_{oci}_BC.png"
    if not os.path.exists(ukaz(c, n)): T.save(T.load(cesta(c, f"eyes/materials/{oci}_eye.png"), 512), ukaz(c, n))
    c["slot"](c["fr"]["oci"], "M_Oci", n, None, .12)
    from PIL import Image
    import numpy as np
    def vlas(src, dst, color, size, nrm=None):
        a = T.load(cesta(c, src), size, "RGBA")
        if color:
            m = a[..., 3] > .4; L = a[..., :3] @ np.array([.3, .59, .11], dtype=np.float32); k = np.clip(L / max(np.median(L[m]), .02), .2, 2.4)[..., None] ** .85
            a[..., :3] = np.clip(T.rgb(color) * k, 0, 1)
        T.save(a, ukaz(c, dst))
    bc = barva_vlasu or (60, 42, 30)
    tm = tuple(int(x * .75) for x in bc)
    vlas(f"eyebrows/{oboci}/{oboci}.png", f"T_{pid}_Oboci_BC.png", tm, 512); c["slot"](c["fr"]["oboci"], "M_Oboci", f"T_{pid}_Oboci_BC.png", None, .8, 0, "mask")
    vlas(f"eyelashes/{rasy}/{rasy}.png", f"T_Rasy_{rasy}_BC.png", None, 512); c["slot"](c["fr"]["rasy"], "M_Rasy", f"T_Rasy_{rasy}_BC.png", None, .8, 0, "mask")
    if vlasy and "vlasy" in c["fr"]:
        bcf, nf = vlasy
        vlas(bcf, f"T_{pid}_Vlasy_BC.png", barva_vlasu, 1024)
        nn = None
        if nf:
            nn = f"T_{os.path.basename(nf).split('.')[0]}_N.jpg"; T.normal_dx(cesta(c, nf), ukaz(c, nn), 1024)
        c["slot"](c["fr"]["vlasy"], "M_Vlasy", f"T_{pid}_Vlasy_BC.png", nn, .55, 0, "mask")


def normala(c, src, name, size=2048):
    n = f"T_{name}_N.jpg"
    if not os.path.exists(ukaz(c, n)): T.normal_dx(cesta(c, src), ukaz(c, n), size)
    return n


def pod_prilbu(c, z, dz=.012):
    """Vlasy nad okrajem přilby odstraní, aby neprostupovaly."""
    import bmesh
    o = c["fr"]["vlasy"]; bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z + dz), plane_no=(0, 0, 1), clear_outer=True)
    bm.to_mesh(o.data); bm.free()


def boty(c, key, name, color=None, rough=.6, detail=.9):
    n = f"T_{c['S']['asset']}_Boty_BC.jpg"; d = cesta(c, f"clothes/{name}"); a = T.load(os.path.join(d, name + "_diffuse.png"), 1024)
    if color:
        import numpy as np
        a = T.tint(a, np.ones(a.shape[:2], np.float32), color, detail)
    T.save(a, ukaz(c, n)); nn = None
    if os.path.exists(os.path.join(d, name + "_normal.png")): nn = normala(c, f"clothes/{name}/{name}_normal.png", name, 1024)
    c["slot"](c["fr"][key], "M_Boty", n, nn, rough)


# ---------------------------------------------------------------- jednotlivé postavy
def elektrikar(c, k):
    a = T.load(cesta(c, "clothes/male_worksuit01/male_worksuit01_diffuse.png")); h, s, v = T.hsv(a)
    bila = T.rect(.30, .04, .69, .345); mont = ((h > .5) & (h < .75) & (s > .25)).astype("float32")
    mont = T.blur(mont, 1.2)
    a = T.tint(a, mont, (34, 52, 98), .9); a = T.flat(a, bila, (188, 194, 200), 3, .035)
    a = T.ao(a, cesta(c, "clothes/male_worksuit01/male_worksuit01_ao.png"), .7)
    T.save(a, ukaz(c, "T_Elektrikar_Obleceni_BC.jpg"))
    c["slot"](c["fr"]["oblek"], "M_Obleceni", "T_Elektrikar_Obleceni_BC.jpg", normala(c, "clothes/male_worksuit01/male_worksuit01_normal.png", "Montérky".replace("é", "e")), .82)
    boty(c, "boty", "shoes02", (70, 52, 38))
    z = k.helmet("zluta", "cerna"); k.belt(.985)
    pod_prilbu(c, z)
    spolecne(c, "skins/young_caucasian_male/young_lightskinned_male_diffuse.png", "blue", ("hair/short02/short02_diffuse.png", "hair/short02/short02_normal.png"), (74, 50, 32))


USMEV = [("expression/units/caucasian/mouth-corner-puller", .35)]

POSTAVY = {
    "elektrikar": dict(asset="Elektrikar", nazev="Elektrikář Ondra", telo=dict(gender=1., age=.52, muscle=.62, weight=.52, height=.5), tvar=USMEV + [("chin/chin-width-incr", .3), ("head/head-square", .3)],
                       dily=dily(("oblek", "male_worksuit01"), ("boty", "shoes02"), vlasy="short02"), povrch=["oblek"], oblec=elektrikar),
}
