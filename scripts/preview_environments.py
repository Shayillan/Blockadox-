"""Inside Blender (opened on character .blend): build all environments, verify staging, render one panel each.
Usage: blender -b <char.blend> --python preview_environments.py -- <anims.blend> <out_dir> <env1,env2,...>"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy  # noqa: E402
from blockadox.animation import library, sequencer  # noqa: E402
from blockadox.characters import controls  # noqa: E402
from blockadox.environments import environment, props  # noqa: E402
from blockadox.render import stage  # noqa: E402
from blockadox.sequencing import staging  # noqa: E402

anims, out, names = sys.argv[sys.argv.index("--") + 1:][:3]
out = Path(out)
scn = bpy.context.scene
sequencer.load_actions(anims)
cam, target = stage.setup(scn, samples=16, ground=False)
txt = stage.label(cam)

a = bpy.data.objects["BDX_Human_Rig"]
b = staging.add_character("BDX_B", {"shirt": (0.9, 0.35, 0.3), "pants": (0.3, 0.3, 0.32),
                                    "hair": (0.1, 0.08, 0.07), "skin": (0.72, 0.5, 0.36)})
envs = [environment.build(n, origin=(i * 60, 0)) for i, n in enumerate(names.split(","))]
for e in envs:
    nv = sum(len(o.data.vertices) for o in e["collection"].objects if o.type == "MESH")
    print(f"ENV {e['name']:12s} objects={len(e['collection'].objects):3d} verts={nv:6d} seats={len(e['seats'])}")
print(f"MESHES {len(bpy.data.meshes)} (shared prop meshes)")

# ---------- checks (first env) ----------
fails = 0
def check(name, ok):
    global fails
    fails += not ok
    print(f"CHECK {name:12s} {'PASS' if ok else 'FAIL'}")

e = envs[0]
vl = bpy.context.view_layer
seat_id = e["spec"]["preview"]["sit"]
staging.sit_static(b, e["seats"][seat_id])
vl.update()
hips = b.matrix_world @ b.pose.bones["hips"].head
sx, sy, _ = e["seats"][seat_id]
check("sit_align", math.hypot(hips.x - sx, hips.y - sy) < 0.05 and abs(hips.z - (props.SEAT_H + 0.115)) < 0.02)

m0 = e["marks"]["stand"]; m1 = e["marks"]["door"]
staging.place(a, m0, 0)
marks = sequencer.sequence(a, [("walk", {"move_to": m1}), ("idle", {"face": 0})])
scn.frame_set(int(marks[0][2]))
check("move_to", math.hypot(a.location.x - m1[0], a.location.y - m1[1]) < 1e-3)
scn.frame_set(int(marks[1][2]))
check("face", abs(math.degrees(a.rotation_euler.z) % 360) < 1e-3)

phone, _ = props.build("phone", e["collection"], (m0[0], m0[1], 0.8))
staging.hold(phone, a, 10, 20)
sock = staging.hand_socket(a)
scn.frame_set(15)
held = (phone.matrix_world.translation - sock.matrix_world.translation).length < 1e-3
scn.frame_set(30)
check("hold", held and (phone.matrix_world.translation - phone.location).length < 1e-3)

leaf = next(iter(e["doors"].values()))
staging.door_swing(leaf, 1, 90, 10)
scn.frame_set(11)
check("door", abs(math.degrees(leaf.rotation_euler.z) - 90) < 1e-3)
scn.frame_set(1)
for ob in (a, b):
    ob.animation_data_clear()
    if ob.animation_data is None:
        ob.animation_data_create()
leaf.animation_data_clear(); leaf.rotation_euler.z = math.radians(70)
bpy.data.objects.remove(phone)
print(f"CHECKS_FAILED {fails}")

# ---------- render panels ----------
POSE = {"wave": (controls.POSES["wave"], "happy"), "talk": (library.T1, "neutral"),
        "shrug": (library.SHRUG, "neutral"), "laugh": (library.LAUGH_B, "happy")}
phone, _ = props.build("phone", envs[0]["collection"])
hold_c = staging.hold(phone, a)
for e in envs:
    pv = e["spec"].get("preview", {})
    staging.place(a, e["marks"]["stand"], pv.get("heading", 15))
    body, expr = POSE[pv.get("pose", "wave")]
    controls.set_pose(a, body)
    controls.set_expression(a, expr)
    controls.set_mouth_open(a, 0.6 if pv.get("pose") in ("talk", "laugh") else 0)
    hold_c.influence = 1.0 if pv.get("hold") else 0.0
    phone.hide_render = not pv.get("hold")
    if pv.get("sit"):
        staging.sit_static(b, e["seats"][pv["sit"]])
    else:
        staging.place(b, e["marks"]["stand2"], -20)
        controls.set_pose(b, "rest")
    controls.set_expression(b, "happy")
    environment.apply_light(scn, e["light"])
    c = e["camera"]
    cam.location, target.location, cam.data.lens = c["loc"], c["target"], c["lens"]
    txt.data.body = e["name"].replace("_", " ")
    stage.fit_label(txt, cam)
    scn.render.filepath = str(out / f"env_{e['name']}.png")
    bpy.ops.render.render(write_still=True)
print("PREVIEWS_DONE")
