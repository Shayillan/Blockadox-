"""Inside Blender: build block human and save as reusable asset.
Usage: blender -b --python build_character.py -- <out.blend> [colors_json]"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy  # noqa: E402
from blockadox.characters import block_human  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
out = argv[0]
colors = json.loads(argv[1]) if len(argv) > 1 else None

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups
rig = block_human.build("BDX_Human", colors)
Path(out).parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
body = bpy.data.objects["BDX_Human_Body"]
print(f"SAVED {out} verts={len(body.data.vertices)} faces={len(body.data.polygons)} bones={len(rig.data.bones)}")
