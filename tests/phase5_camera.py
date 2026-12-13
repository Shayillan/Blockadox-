"""Phase 5: camera + lighting demo (~17 s, 360x640) and one 1080x1920 frame check."""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blockadox import tools  # noqa: E402

ROOT = tools.ROOT
char = ROOT / "assets" / "characters" / "bdx_human.blend"
anims = ROOT / "assets" / "animations" / "bdx_anims.blend"
out = tools.output_dir("previews", "phase5")
shutil.rmtree(out / "frames", ignore_errors=True)
(out / "frames").mkdir()

p, t = tools.blender(ROOT / "scripts" / "demo_camera.py", [anims, out], blend=char)
print("\n".join(l for l in p.stdout.splitlines() if l.startswith(("SHOT", "SEGMENT", "FINAL"))))
mp4 = out / "camera_lighting_demo.mp4"
_, te = tools.ffmpeg(["-framerate", "30", "-i", out / "frames" / "f_%04d.png", "-c:v", "libx264", "-crf", "20",
                      "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4])
tools.ffmpeg(["-i", mp4, "-vf", "select='not(mod(n\\,20))',scale=180:320,tile=9x3", "-frames:v", "1",
              out / "contact.png"])
info = tools.probe(mp4)
ok, err = tools.decode_check(mp4)
s = info["streams"][0]
print(f"total_s={t:.0f} encode_s={te:.1f} {s['width']}x{s['height']} frames={s.get('nb_frames')} "
      f"duration={float(info['format']['duration']):.1f}s decode_ok={ok} {err}")
print("file", mp4)
sys.exit(0 if ok else 1)
