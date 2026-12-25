import json, os
from lib import HERE, OUT
def path(n): return os.path.join(HERE, "animace_data", n + ".npz")
def apply(rig, n):
    import numpy as np, bpy
    d = np.load(path(n)); act = bpy.data.actions.new("A_" + n)
    rig.animation_data_create(); rig.animation_data.action = act
    q = d["rot"]; t = d["loc"]; bones = [str(b) for b in d["bones"]]; F = np.arange(q.shape[0]) + 1.
    for i, b in enumerate(bones):
        if b not in rig.pose.bones: continue
        rig.pose.bones[b].rotation_mode = "QUATERNION"
        for ch, arr in (("rotation_quaternion", q[:, i]), ("location", t[:, i])):
            if ch == "location" and b != "pelvis": continue
            for k in range(arr.shape[1]):
                fc = act.fcurves.new(f'pose.bones["{b}"].{ch}', index=k, action_group=b); fc.keyframe_points.add(len(F))
                fc.keyframe_points.foreach_set("co", np.c_[F, arr[:, k]].ravel()); fc.update()
    return act, len(F)
