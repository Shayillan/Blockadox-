"""Inside Blender (opened on character .blend): sequence all library animations, render PNG frames.
Usage: blender -b <char.blend> --python demo_animations.py -- <anims.blend> <frames_dir>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy  # noqa: E402
from blockadox.animation import sequencer  # noqa: E402
from blockadox.render import stage  # noqa: E402

anims, frames = sys.argv[sys.argv.index("--") + 1:][:2]
scn = bpy.context.scene
rig = bpy.data.objects["BDX_Human_Rig"]
sequencer.load_actions(anims)

CLIPS = [
    ("idle", {"loops": 2}), ("walk", {"loops": 3}), ("walk", {"loops": 3, "speed": 1.5}),
    ("run", {"loops": 4}), ("jump", {}), ("sit_down", {"hold": 15}), ("stand_up", {}),
    ("talk", {"loops": 2}), ("gesture", {}), ("punch", {}), ("kick", {}),
    ("fall", {"hold": 10}), ("get_up", {}), ("laugh", {"loops": 2}), ("cry", {"loops": 2}),
    ("shocked", {"hold": 10}), ("idle", {}),
]
marks = sequencer.sequence(rig, CLIPS)

cam, target = stage.setup(scn)
cam.location, target.location, cam.data.lens = (4.6, -6.6, 2.1), (0, 0, 0.95), 75
txt = stage.label(cam)

# seat, visible only around sit_down/stand_up
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.37, 0.1425), scale=(0.6, 0.46, 0.285))
seat = bpy.context.object
sm = bpy.data.materials.new("Seat")
sm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.2, 0.1, 1)
seat.data.materials.append(sm)
sit = [m for m in marks if m[0] in ("sit_down", "stand_up")]
for f, hide in ((1, True), (sit[0][1] - 1, True), (sit[0][1], False), (sit[1][2], False), (sit[1][2] + 1, True)):
    seat.hide_render = hide
    seat.keyframe_insert("hide_render", frame=int(f))


def on_frame(scene, *_):
    f = scene.frame_current
    txt.data.body = next((m[0] for m in reversed(marks) if f >= m[1]), marks[0][0]).replace("_", " ")


bpy.app.handlers.frame_change_pre.append(on_frame)
scn.frame_start, scn.frame_end = 1, int(marks[-1][2])
scn.render.filepath = str(Path(frames) / "f_")
print("FRAMES", scn.frame_end)
for m in marks:
    print(f"CLIP {m[0]:12s} {m[1]:6.0f} {m[2]:6.0f}")
bpy.ops.render.render(animation=True)
print("RENDER_DONE")
