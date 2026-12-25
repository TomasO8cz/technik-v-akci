"""Společná kostra všech postav: názvy a hierarchie podle UE4 Mannequina, klouby z průměrné postavy MakeHuman."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
clean_scene()
body, rig = make_human(phenotype(.62, height=.52))
for b in rig.data.bones:
    if b.name == "Root":
        b.name = "root"
# klouby výš o tloušťku podrážky, aby boty stály na zemi a kořen zůstal v nule
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT")
for e in rig.data.edit_bones:
    e.use_connect = False
for e in rig.data.edit_bones:
    if e.name != "root":
        e.head.z += .026; e.tail.z += .026
bpy.ops.object.mode_set(mode="OBJECT")
save_master(rig, os.path.join(HERE, "kostra.json"))
print("KOSTRA", len(rig.data.bones), "vyska", max(v.co.z for v in evaluated_mesh(body).vertices))
