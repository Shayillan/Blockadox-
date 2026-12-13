"""Phase 2: build character asset, verify controls, render preview sheets. Run with standalone Python."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blockadox import tools  # noqa: E402

ROOT = tools.ROOT
asset = ROOT / "assets" / "characters" / "bdx_human.blend"
out = tools.output_dir("previews", "phase2")

p, t_build = tools.blender(ROOT / "scripts" / "build_character.py", [asset])
print(re.search(r"SAVED.*", p.stdout).group(0), f"({t_build:.1f}s)")

p, t_prev = tools.blender(ROOT / "scripts" / "preview_character.py", [out], blend=asset)
print("\n".join(l for l in p.stdout.splitlines() if l.startswith("CHECK")))
print(f"preview_render_s={t_prev:.1f}")


def sheet(names, dst):
    files = [out / f"{n}.png" for n in names]
    args = []
    for f in files:
        args += ["-i", f]
    tools.ffmpeg(args + ["-filter_complex", f"hstack=inputs={len(files)}", dst])
    print("sheet", dst)


sheet(["turn_front", "turn_threequarter", "turn_side"], out / "sheet_turnaround.png")
sheet([f"expr_{e}" for e in ("neutral", "happy", "angry", "shocked", "sad")], out / "sheet_expressions.png")
sheet([f"pose_{x}" for x in ("rest", "walk", "run", "wave", "sit", "jump")], out / "sheet_poses.png")
sys.exit(0 if "CHECKS_FAILED 0" in p.stdout else 1)
