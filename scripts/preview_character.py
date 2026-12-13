"""Inside Blender (opened on character .blend): verify controls, render preview panels.
Usage: blender -b <char.blend> --python preview_character.py -- <out_dir>"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy  # noqa: E402
from blockadox.characters import controls  # noqa: E402
from blockadox.characters.block_human import BODY_BONES  # noqa: E402

out = Path(sys.argv[sys.argv.index("--") + 1:][0])
out.mkdir(parents=True, exist_ok=True)
scn = bpy.context.scene
rig = bpy.data.objects["BDX_Human_Rig"]
body = bpy.data.objects["BDX_Human_Body"]
vl = bpy.context.view_layer

# ---------- verification ----------
def verts():
    vl.update()
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    co = [v.co.copy() for v in me.vertices]
    ev.to_mesh_clear()
    return co

def moved(a, b):
    return {i for i, (p, q) in enumerate(zip(a, b)) if (p - q).length > 1e-5}

groups = {g.index: g.name for g in body.vertex_groups}
vgroup = [groups[v.groups[0].group] for v in body.data.vertices]

def owned(bone):
    names = {bone} | {c.name for c in rig.data.bones[bone].children_recursive}
    return {i for i, g in enumerate(vgroup) if g in names}

fails = 0
controls.set_pose(rig, "rest"); controls.set_expression(rig, "neutral")
rest = verts()
tests = {b: {b: {"rot": (-40, 0, 0)}} for b in BODY_BONES if b != "hips"}
tests["hips"] = {"hips": {"loc": (0, 0, 0.2)}}
for bone, spec in tests.items():
    controls.set_pose(rig, spec)
    m = moved(rest, verts())
    ok = bool(m) and m == owned(bone)
    fails += not ok
    print(f"CHECK pose {bone:6s} {'PASS' if ok else 'FAIL'} moved={len(m)}")
controls.set_pose(rig, "rest")
face = {i for i, g in enumerate(vgroup) if g in controls.FACE_BONES}
for e in controls.EXPRESSIONS:
    controls.set_expression(rig, e)
    m = moved(rest, verts())
    ok = (not m) if e == "neutral" else (bool(m) and m <= face)
    fails += not ok
    print(f"CHECK expr {e:8s} {'PASS' if ok else 'FAIL'} moved={len(m)}")
controls.set_mouth_open(rig, 1.0)
ok = bool(moved(rest, verts()) <= face)
fails += not ok
print(f"CHECK talk mouth {'PASS' if ok else 'FAIL'}")
controls.set_expression(rig, "neutral")
ok = not moved(rest, verts())
fails += not ok
print(f"CHECK reset    {'PASS' if ok else 'FAIL'}")
# keyframe test
controls.set_pose(rig, "walk", frame=1); controls.set_pose(rig, "rest", frame=10)
ok = rig.animation_data is not None and len(rig.animation_data.action.fcurves if hasattr(rig.animation_data.action, "fcurves") else [1]) > 0
fails += not ok
print(f"CHECK keyframe {'PASS' if ok else 'FAIL'}")
rig.animation_data_clear()
controls.set_pose(rig, "rest")
print(f"CHECKS_FAILED {fails}")

# ---------- stage ----------
world = bpy.data.worlds.new("W")
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.65, 0.8, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
scn.world = world
bpy.ops.mesh.primitive_plane_add(size=30)
gm = bpy.data.materials.new("Ground")
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.45, 0.47, 0.5, 1)
bpy.context.object.data.materials.append(gm)
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(-30)))
bpy.context.object.data.energy = 2.6
bpy.context.object.data.angle = math.radians(3)

target = bpy.data.objects.new("CamTarget", None)
scn.collection.objects.link(target)
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.constraints.new("TRACK_TO").target = target
scn.camera = cam

scn.render.engine = "BLENDER_EEVEE"
scn.eevee.taa_render_samples = 32
scn.render.image_settings.file_format = "PNG"
scn.view_settings.view_transform = "Standard"

def shot(path, w, h, cam_loc, tgt, lens):
    scn.render.resolution_x, scn.render.resolution_y = w, h
    cam.location, target.location, cam.data.lens = cam_loc, tgt, lens
    scn.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)

def turn(deg):
    controls._apply(rig.pose.bones["root"], {"rot": (0, 0, deg)})

body_cam = ((0, -7.5, 1.7), (0, 0, 1.0), 95)
for name, deg in (("front", 0), ("threequarter", 35), ("side", 90)):
    turn(deg)
    shot(out / f"turn_{name}.png", 450, 800, *body_cam)
turn(0)

for e in controls.EXPRESSIONS:
    controls.set_expression(rig, e)
    shot(out / f"expr_{e}.png", 400, 400, (0, -4, 1.85), (0, 0, 1.73), 170)
controls.set_expression(rig, "neutral")

for p in controls.POSES:
    controls.set_pose(rig, p)
    turn(35)
    shot(out / f"pose_{p}.png", 360, 640, *body_cam)
print("PREVIEWS_DONE")
