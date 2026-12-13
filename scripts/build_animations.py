"""Inside Blender (opened on character .blend): build action library, verify, save.
Usage: blender -b <char.blend> --python build_animations.py -- <out_anims.blend>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy  # noqa: E402
from blockadox.animation import library  # noqa: E402

out = sys.argv[sys.argv.index("--") + 1:][0]
bpy.context.preferences.filepaths.save_version = 0
scn = bpy.context.scene
rig = bpy.data.objects["BDX_Human_Rig"]
acts = library.build_all(rig)


def pose_at(act, f):
    rig.animation_data.action = act
    scn.frame_set(int(f))
    return [pb.matrix_basis.copy() for pb in rig.pose.bones]


def diff(a, b):
    return max(max(abs(x - y) for ra, rb in zip(ma, mb) for x, y in zip(ra, rb)) for ma, mb in zip(a, b))


rig.animation_data_create()
rest = [pb.matrix_basis.copy() for pb in rig.pose.bones]
fails = 0
for act in acts:
    if "expr_" in act.name or act.name.endswith("talk_face"):
        continue
    s, e = act.frame_range
    moves = max(diff(pose_at(act, f), rest) for f in range(int(s), int(e) + 1, 2))
    ok = moves > 0.01
    if act["bdx_loop"]:
        ok &= diff(pose_at(act, s), pose_at(act, e)) < 1e-4
    fails += not ok
    print(f"CHECK {act.name:14s} {'PASS' if ok else 'FAIL'} frames={int(e - s)} loop={act['bdx_loop']}")
rig.animation_data.action = None
print(f"ACTIONS {len(acts)} CHECKS_FAILED {fails}")
bpy.data.libraries.write(out, set(acts), fake_user=True, compress=True)
print("SAVED", out)
