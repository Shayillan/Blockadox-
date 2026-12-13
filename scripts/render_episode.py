"""Inside Blender: build an episode from JSON and render its frames per scene + timeline/SRT.
Usage: blender -b --factory-startup --python render_episode.py -- <episode.json> <anims.blend> <out_dir> [preview|final|dry] [S-E]
Resumable: existing frames are skipped (use_overwrite off + placeholders). Optional S-E limits the frame range.
Errors print one "BDX_ERROR:" line with a readable cause."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy  # noqa: E402
from blockadox import cinema
from blockadox.animation import sequencer  # noqa: E402
from blockadox.camera_light import lighting  # noqa: E402
from blockadox.render import stage  # noqa: E402
from blockadox.sequencing import episode  # noqa: E402

ep_path, anims, out, *rest = sys.argv[sys.argv.index("--") + 1:]
quality = rest[0] if rest else "preview"
limit = tuple(int(x) for x in rest[1].split("-")) if len(rest) > 1 else None
out = Path(out)
data = json.loads(Path(ep_path).read_text(encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
sequencer.load_actions(anims)
stage.setup(scn, ground=False)
stage.quality(scn, "preview" if quality == "dry" else "final" if quality=="standard" else quality)
if quality=="standard":
    scn.eevee.taa_render_samples=8
if quality in ("standard","final"):
    scn.render.image_settings.compression=12

if quality=="preview":
    scn.eevee.taa_render_samples=cinema.options(data).get("preview_samples",scn.eevee.taa_render_samples)
blur=cinema.options(data)["blur"]
if blur and hasattr(scn.render,"use_motion_blur"):
    scn.render.use_motion_blur=True
    scn.render.motion_blur_shutter=.36*blur
t = time.time()
ep = None
try:
    ep = episode.Episode(data)
    info = ep.build()
except KeyError as e:
    names = {n: {"seats": sorted(env["seats"]), "marks": sorted(env["marks"]), "props": sorted(env["props"])}
             for n, env in (ep.envs.items() if ep else [])}
    print(f"BDX_ERROR: unknown name {e} (check seat/mark/prop/character names in the script). Valid per environment: {json.dumps(names)}")
    sys.exit(2)
except Exception as e:  # noqa: BLE001
    print(f"BDX_ERROR: episode build failed: {type(e).__name__}: {e}")
    raise
print(f"BUILD frames={info['frames']} cameras={info['cameras']} build_s={time.time() - t:.1f}")
tl = cinema.retime(ep, ep.timeline(data.get("title", "Episode")))
(out / "timeline.json").write_text(json.dumps(tl, indent=1), encoding="utf-8")
(out / "dialogue.srt").write_text(episode.srt(tl), encoding="utf-8")
for d in tl["dialogue"]:
    print(f"LINE {d['start_s']:6.2f}-{d['end_s']:6.2f} {d['speaker']:5s} {d['text']}")

if quality == "dry":
    sys.exit(0)
if data.get("series") and quality in ("standard","final") and not 1950<=tl["frames"]<=2700:
    print(f"BDX_ERROR: Series runtime {tl['frames']/30:.2f}s. Adjust the beats to 65-90 seconds.")
    sys.exit(2)
# A pause request belongs only to this queued child. Honor it after a closed PNG.
import os
pause_file=os.environ.get("BDX_PAUSE")
if pause_file:
    def pause_boundary(*args):
        if os.path.exists(pause_file):
            sys.stdout.flush()
            os._exit(75)
    pause_boundary()
    bpy.app.handlers.render_write.append(pause_boundary)
scn.render.filepath = str(out / "frames" / "f_")
scn.render.use_overwrite = False  # resume: skip frames already on disk
scn.render.use_placeholder = True
for s in ep.scenes:
    a, b = s["start"], s["end"]
    if limit:
        a, b = max(a, limit[0]), min(b, limit[1])
        if a > b:
            continue
    lighting.apply(scn, s["lighting"], ep.envs[s["env"]], s["center"])
    base = scn.view_settings.exposure
    keys = []
    if s["transition_in"] == "fade":
        keys += [(s["start"], base - 7), (s["start"] + 10, base)]
    if s["transition_out"] == "fade":
        keys += [(s["end"] - 10, base), (s["end"], base - 7)]
    for f, v in keys:
        scn.view_settings.exposure = v
        scn.view_settings.keyframe_insert("exposure", frame=f)
    scn.frame_start, scn.frame_end = a, b
    t = time.time()
    bpy.ops.render.render(animation=True)
    print(f"SCENE {s['id']:10s} {s['env']:12s} {s['start']}-{s['end']} render_s={time.time() - t:.1f}")
    if scn.animation_data:
        scn.animation_data_clear()
    scn.view_settings.exposure = base
print("RENDER_DONE")
