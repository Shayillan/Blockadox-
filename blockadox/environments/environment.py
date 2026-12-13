"""Build environments from JSON specs in assets/environments/<name>.json (runs inside Blender).

Spec keys (all optional except name):
  room:   {"size": [w, d, h], "floor": key, "wall": key, "outside": key, "front": 3.0,
           "openings": {"back"|"left"|"right": [{"type": "door"|"window", "u": pos, "z": 0.9, "id": str}]}}
          Room is centered at origin, open toward -Y (camera side). u = x on back wall, y on side walls.
  tiles:  [[cx, cy, sx, sy, key, top_z?]]  flat ground pieces (roads, paths, grass).
  props:  [{"prop": name, "id": str, "pos": [x, y], "rot": deg, "z": h, "colors": {...}}]
          or {"prop": name, "wall": "back"|"left"|"right", "u": pos, "z": h}  -> placed flush to that wall.
  marks:  {"name": [x, y]}  named positions for staging.
  camera: {"loc": [x, y, z], "target": [x, y, z], "lens": mm}
  light:  {"sky": [r, g, b], "sky_strength": f, "sun": energy, "sun_rot": [deg_x, deg_z]}
Returns env dict: collection, props, doors (leaf objects), seats {id: (x, y, heading)}, marks, camera, light."""
import json
import math
from pathlib import Path

import bpy

from . import blocks, props, worldkit

SPEC_DIR = Path(__file__).resolve().parent.parent.parent / "assets" / "environments"
WALL_T = 0.15
DOOR_GAP, WIN_GAP, WIN_H, DOOR_H = 1.26, 1.2, 1.2, 2.42


def load_spec(name):
    p = Path(name) if str(name).endswith(".json") else SPEC_DIR / f"{name}.json"
    return json.loads(p.read_text(encoding="utf-8"))


def _rot(x, y, deg):
    r = math.radians(deg)
    return x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)


def _wall_frame(room, wall):
    """(axis_point(u) -> (x, y), rot_deg, inner surface coordinate fn)"""
    w, d, _ = room["size"]
    if wall == "back":
        return lambda u, inset=0: (u, d / 2 - inset), 0
    if wall == "left":
        return lambda u, inset=0: (-w / 2 + inset, u), 90
    return lambda u, inset=0: (w / 2 - inset, u), -90


def _room(room, coll, ox, oy):
    w, d, h = room["size"]
    t = WALL_T
    front = room.get("front", 3.0)  # floor extends toward the camera
    boxes = [(0, -front / 2, -0.1, w + 2 * t, d + front, 0.1, room.get("floor", "wood_floor")),
             (0, 0, -0.2, 80, 80, 0.1, room.get("outside", "grass"))]
    wall_m = room.get("wall", "wall_cream")
    spans = {"back": (-w / 2 - t, w / 2 + t), "left": (-d / 2, d / 2 + t), "right": (-d / 2, d / 2 + t)}
    openings = room.get("openings", {})
    placed = []
    for wall, (u0, u1) in spans.items():
        pieces, cur = [], u0
        for o in sorted(openings.get(wall, []), key=lambda o: o["u"]):
            gw = DOOR_GAP if o["type"] == "door" else WIN_GAP
            a, b = o["u"] - gw / 2, o["u"] + gw / 2
            pieces.append((cur, a, 0, h))
            if o["type"] == "door":
                pieces.append((a, b, DOOR_H, h))
            else:
                z = o.get("z", 0.9)
                pieces += [(a, b, 0, z), (a, b, z + WIN_H, h)]
            cur = b
            placed.append((wall, o))
        pieces.append((cur, u1, 0, h))
        for a, b, z0, z1 in pieces:
            if b - a < 1e-3 or z1 - z0 < 1e-3:
                continue
            m = (a + b) / 2
            if wall == "back":
                boxes.append((m, d / 2 + t / 2, z0, b - a, t, z1 - z0, wall_m))
            else:
                x = (-1 if wall == "left" else 1) * (w / 2 + t / 2)
                boxes.append((x, m, z0, t, b - a, z1 - z0, wall_m))
    me = blocks.build_mesh(f"ROOM_{coll.name}", boxes, bevel=0.01)
    blocks.add_object(f"{coll.name}_room", me, coll, (ox, oy, 0))
    return placed


def build(spec, origin=(0, 0)):
    if isinstance(spec, str):
        spec = load_spec(spec)
    ox, oy = origin
    name = spec["name"]
    coll = bpy.data.collections.new(f"ENV_{name}")
    bpy.context.scene.collection.children.link(coll)
    env = {"name": name, "collection": coll, "props": {}, "doors": {}, "seats": {}, "spec": spec,
           "marks": {k: (v[0] + ox, v[1] + oy) for k, v in spec.get("marks", {}).items()}}

    items = list(spec.get("props", []))
    room = spec.get("room")
    if room:
        for i, (wall, o) in enumerate(_room(room, coll, ox, oy)):
            pos_fn, rot = _wall_frame(room, wall)
            items.append({"prop": o["type"], "id": o.get("id", f"{o['type']}_{wall}_{i}"),
                          "pos": list(pos_fn(o["u"], -WALL_T / 2)), "rot": rot,
                          "z": 0 if o["type"] == "door" else o.get("z", 0.9)})
        if room.get("finish"):
            worldkit.trim(room, coll, origin, spec.get("details", []))
    if spec.get("tiles"):
        boxes = [(t[0], t[1], (t[5] if len(t) > 5 else 0) - 0.1, t[2], t[3], 0.1, t[4]) for t in spec["tiles"]]
        blocks.add_object(f"{name}_ground", blocks.build_mesh(f"TILES_{name}", boxes, bevel=0.005), coll, (ox, oy, 0))

    # Append after existing entries to keep all generated IDs stable.
    items.extend(spec.get("details", []))
    for i, it in enumerate(items):
        pname = it["prop"]
        pid = it.get("id", f"{pname}_{i}")
        rot = it.get("rot", 0)
        if "wall" in it:
            pos_fn, rot = _wall_frame(room, it["wall"])
            ymax = max(b[1] + b[4] / 2 for b in props.PROPS[pname]["boxes"])
            x, y = pos_fn(it["u"], ymax)
        else:
            x, y = it["pos"]
        ob, ch = props.build(pname, coll, (x + ox, y + oy, it.get("z", 0)), rot, it.get("colors"),
                             obj_name=f"{name}_{pid}")
        env["props"][pid] = ob
        if "leaf" in ch:
            env["doors"][pid] = ch["leaf"]
        for si, (sx, sy) in enumerate(props.PROPS[pname].get("seats", [])):
            rx, ry = _rot(sx, sy, rot)
            env["seats"][f"{pid}.{si}"] = (x + ox + rx, y + oy + ry, rot)

    cam = spec.get("camera", {})
    env["camera"] = {"loc": [a + b for a, b in zip(cam.get("loc", [2.5, -9, 3.2]), (ox, oy, 0))],
                     "target": [a + b for a, b in zip(cam.get("target", [0, 0.5, 1.0]), (ox, oy, 0))],
                     "lens": cam.get("lens", 24)}
    env["light"] = spec.get("light", {})
    return env


def apply_light(scene, light):
    """Apply an env's light settings to the scene's world + first sun."""
    bg = scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = blocks._lin(light.get("sky", (0.75, 0.82, 0.92)))
    bg.inputs["Strength"].default_value = light.get("sky_strength", 0.6)
    sun = next(o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN")
    sun.data.energy = light.get("sun", 2.6)
    rx, rz = light.get("sun_rot", (50, -30))
    sun.rotation_euler = (math.radians(rx), 0, math.radians(rz))
