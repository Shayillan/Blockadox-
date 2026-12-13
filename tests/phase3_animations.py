"""Phase 3: build animation library, verify actions, render one combined low-res demo MP4.
Run with standalone Python. Pass --no-render to only rebuild/verify actions."""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blockadox import tools  # noqa: E402

ROOT = tools.ROOT
char = ROOT / "assets" / "characters" / "bdx_human.blend"
anims = ROOT / "assets" / "animations" / "bdx_anims.blend"
anims.parent.mkdir(parents=True, exist_ok=True)
out = tools.output_dir("previews", "phase3")

p, t = tools.blender(ROOT / "scripts" / "build_animations.py", [anims], blend=char)
print("\n".join(l for l in p.stdout.splitlines() if l.startswith(("CHECK", "ACTIONS"))), f"({t:.1f}s)")
ok = "CHECKS_FAILED 0" in p.stdout
if not ok or "--no-render" in sys.argv:
    sys.exit(0 if ok else 1)

frames = out / "frames"
shutil.rmtree(frames, ignore_errors=True)
frames.mkdir()
p, t_r = tools.blender(ROOT / "scripts" / "demo_animations.py", [anims, frames], blend=char)
n = int(re.search(r"FRAMES (\d+)", p.stdout).group(1))
mp4 = out / "animation_library_demo.mp4"
_, t_e = tools.ffmpeg(["-framerate", "30", "-i", frames / "f_%04d.png", "-c:v", "libx264", "-crf", "20",
                       "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4])
info = tools.probe(mp4)
dec, err = tools.decode_check(mp4)
s = info["streams"][0]
print(f"render_s={t_r:.0f} ({t_r / n:.2f}s/frame) encode_s={t_e:.1f}")
print(f"{s['width']}x{s['height']} {s['r_frame_rate']} frames={s.get('nb_frames')} "
      f"duration={float(info['format']['duration']):.1f}s decode_ok={dec} {err}")
print("file", mp4)
sys.exit(0 if dec else 1)
