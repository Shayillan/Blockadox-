"""Phase 4: build all environments, verify staging (sit/move/face/hold/door), render one combined sheet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blockadox import tools  # noqa: E402

ROOT = tools.ROOT
ENVS = ["living_room", "bedroom", "kitchen", "street", "park", "classroom", "office", "restaurant"]
char = ROOT / "assets" / "characters" / "bdx_human.blend"
anims = ROOT / "assets" / "animations" / "bdx_anims.blend"
out = tools.output_dir("previews", "phase4")

p, t = tools.blender(ROOT / "scripts" / "preview_environments.py", [anims, out, ",".join(ENVS)], blend=char)
print("\n".join(l for l in p.stdout.splitlines() if l.startswith(("ENV", "MESHES", "CHECK"))))
print(f"build+checks+8 renders: {t:.1f}s")
args = []
for n in ENVS:
    args += ["-i", out / f"env_{n}.png"]
sheet = out / "sheet_environments.png"
tools.ffmpeg(args + ["-filter_complex", "[0][1][2][3]hstack=4[a];[4][5][6][7]hstack=4[b];[a][b]vstack", sheet])
print("sheet", sheet)
sys.exit(0 if "CHECKS_FAILED 0" in p.stdout else 1)
