"""Inside Blender (opened on character .blend): ~17 s camera + lighting demo, rendered per segment.
Usage: blender -b <char.blend> --python demo_camera.py -- <anims.blend> <out_dir>"""
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy  # noqa: E402
from blockadox.animation import sequencer  # noqa: E402
from blockadox.camera_light import cameras, lighting  # noqa: E402
from blockadox.environments import environment  # noqa: E402
from blockadox.render import stage  # noqa: E402
from blockadox.sequencing import staging  # noqa: E402

anims, out = sys.argv[sys.argv.index("--") + 1:][:2]
out = Path(out)
scn = bpy.context.scene
sequencer.load_actions(anims)
stage.setup(scn, ground=False)
stage.quality(scn, "preview")
env = {n: environment.build(n, origin=o) for n, o in
       (("living_room", (0, 0)), ("park", (60, 0)), ("street", (120, 0)))}

A = bpy.data.objects["BDX_Human_Rig"]
B = staging.add_character("BDX_B", {"shirt": (0.9, 0.35, 0.3), "pants": (0.3, 0.3, 0.32),
                                    "hair": (0.1, 0.08, 0.07), "skin": (0.72, 0.5, 0.36)})

# ---- seg 1: living room conversation (indoor) 1-270 ----
staging.place(A, (-0.55, -0.2), 55)
staging.place(B, (0.75, -0.2), -55)
ma = sequencer.sequence(A, [("idle", {"loops": 0.5}), ("talk", {"loops": 1.9}), ("idle", {"loops": 1.0}),
                            ("talk", {"loops": 0.85}), ("idle", {"loops": 0.8})])
mb = sequencer.sequence(B, [("idle", {"loops": 2.0}), ("talk", {"loops": 1.25}), ("idle", {"loops": 0.7}),
                            ("shocked", {"hold": 40})])
lines = sorted([(r, round(s), round(e)) for r, ms in ((A, ma), (B, mb)) for lbl, s, e in ms if lbl == "talk"],
               key=lambda x: x[1])
shock = round(next(s for lbl, s, e in mb if lbl == "shocked"))
shots = cameras.conversation(A, B, lines, 1, 270, reactions=[(B, shock)])

# ---- seg 2: park tracking walk (day) 271-360 ----
staging.teleport(A, 271, (57.5, -0.3), 90)
sequencer.sequence(A, [("walk", {"move_to": (61.5, -0.3)}), ("idle", {"loops": 1})], start=271)
shots.append({"type": "medium", "subjects": [A], "start": 271, "end": 360, "mode": "follow", "angle": -50,
              "dolly": (1.35, 1.35)})

# ---- seg 3: street night pan + zoom 361-435 ----
staging.teleport(B, 361, (114.0, -1.3), 90)
sequencer.sequence(B, [("walk", {"move_to": (117.3, -1.3)}), ("idle", {"loops": 1})], start=361)
shots.append({"type": "wide", "subjects": [B], "start": 361, "end": 435, "mode": "pan", "angle": -60,
              "zoom": (1.0, 1.4)})

# ---- seg 4: dramatic push-in 436-510 ----
staging.teleport(A, 436, (-0.3, -0.4), 0)
sequencer.sequence(A, [("idle", {"loops": 1.5})], start=436)
sequencer.layer_expression(A, "angry", 440, 510)
shots.append({"type": "close_up", "subjects": [A], "start": 436, "end": 510, "mode": "static", "angle": 10,
              "dolly": (1.35, 0.7), "shake": [(492, 1.5, 14)]})

t0 = time.time()
cams = cameras.build_shots(scn, shots)
print(f"SHOTS {len(cams)} camera_keys_s={time.time() - t0:.1f}")
for sh in sorted(shots, key=lambda x: x["start"]):
    print(f"SHOT {sh['start']:4d}-{sh['end']:4d} {sh['type']:17s} {sh.get('mode', 'follow')}")

SEGMENTS = [(1, 270, "indoor", "living_room", (0, 0)), (271, 360, "day", "park", (60, 0)),
            (361, 435, "night", "street", (116, -1)), (436, 510, "dramatic", "living_room", (0, 0))]
scn.render.filepath = str(out / "frames" / "f_")
for s, e, preset, en, center in SEGMENTS:
    lighting.apply(scn, preset, env[en], center)
    scn.frame_start, scn.frame_end = s, e
    t = time.time()
    bpy.ops.render.render(animation=True)
    print(f"SEGMENT {preset:8s} {s}-{e} render_s={time.time() - t:.1f}")

# final-quality single frame check
lighting.apply(scn, "indoor", env["living_room"], (0, 0))
stage.quality(scn, "final")
scn.frame_set(150)
scn.render.filepath = str(out / "final_check_1080x1920.png")
t = time.time()
bpy.ops.render.render(write_still=True)
print(f"FINAL_FRAME 1080x1920 render_s={time.time() - t:.1f}")
