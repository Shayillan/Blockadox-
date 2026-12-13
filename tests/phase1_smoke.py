"""Phase 1 smoke test: EEVEE still -> 3 s MP4 -> verify. Run with standalone Python."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blockadox import tools  # noqa: E402

ROOT = tools.ROOT
out = tools.output_dir("tests", "phase1")
png, mp4 = out / "frame.png", out / "smoke_3s.mp4"

_, t_render = tools.blender(ROOT / "scripts" / "bpy_smoke_scene.py", [png, 360, 640])
assert png.exists(), "PNG not produced"

_, t_enc = tools.ffmpeg(["-loop", "1", "-framerate", "30", "-i", png, "-t", "3",
                         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4])

info = tools.probe(mp4)
ok, err = tools.decode_check(mp4)
s = info["streams"][0]
print(f"render_s={t_render:.2f} encode_s={t_enc:.2f}")
print(f"video={s['codec_name']} {s['width']}x{s['height']} {s['r_frame_rate']} {s['pix_fmt']} "
      f"frames={s.get('nb_frames')} duration={float(info['format']['duration']):.2f}s")
print(f"decode_ok={ok} {err}")
print(f"file={mp4}")
sys.exit(0 if ok else 1)
