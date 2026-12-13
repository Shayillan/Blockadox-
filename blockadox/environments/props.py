"""Reusable block props as data (runs inside Blender). Origin = floor center, front faces -Y.
Seat tops are at SEAT_H (matches the sit_down animation). seats: [(x, y)] local, sitter faces -Y.
children: separately animatable parts with a pivot (e.g. door leaf).
Instances share mesh data; color variants via {"old_key": "new_key" | [r,g,b]}."""
import json
import zlib

from . import blocks, worldkit

SEAT_H = 0.285


def bx(cx, cy, z0, sx, sy, sz, m):
    return (cx, cy, z0, sx, sy, sz, m)


def legs4(w, d, h, t=0.05, m="wood"):
    return [bx(sx * (w / 2 - t / 2), sy * (d / 2 - t / 2), 0, t, t, h, m) for sx in (-1, 1) for sy in (-1, 1)]


def _books():
    cols = ["red", "fabric_blue", "yellow", "fabric_green", "purple", "orange", "white"]
    out, i = [], 0
    for z in (0.04, 0.49, 0.94, 1.39):
        x = -0.44
        while x < 0.36:
            w = 0.06 + (i % 3) * 0.02
            out.append(bx(x + w / 2, -0.01, z, w, 0.26, 0.28 + (i % 4) * 0.03, cols[i % len(cols)]))
            x += w + 0.01
            i += 1
    return out


def _building_windows(w=6, h=9):
    out = []
    for fl in range(int((h - 1) // 2.2)):
        for c in range(int(w // 1.6)):
            out.append(bx(-w / 2 + 0.9 + c * 1.6, -2.01, 1.0 + fl * 2.2, 0.9, 0.04, 1.2, "glass"))
    return out


PROPS = {
    # ---------- seating ----------
    "chair": {"boxes": legs4(0.46, 0.46, 0.22) + [bx(0, 0, 0.22, 0.46, 0.46, 0.065, "wood"),
                                                  bx(0, 0.205, 0.285, 0.46, 0.05, 0.55, "wood")],
              "seats": [(0, 0)]},
    "office_chair": {"boxes": [bx(0, 0, 0, 0.5, 0.5, 0.04, "metal_dark"), bx(0, 0, 0.04, 0.06, 0.06, 0.17, "metal"),
                               bx(0, 0, 0.21, 0.5, 0.5, 0.075, "fabric_dark"),
                               bx(0, 0.22, 0.3, 0.46, 0.06, 0.55, "fabric_dark")], "seats": [(0, 0)]},
    "stool": {"boxes": legs4(0.36, 0.36, 0.22, m="metal_dark") + [bx(0, 0, 0.22, 0.38, 0.38, 0.065, "fabric_red")],
              "seats": [(0, 0)]},
    "sofa": {"boxes": [bx(0, 0, 0, 2.1, 0.8, 0.18, "fabric_red"), bx(-0.48, -0.04, 0.18, 0.92, 0.7, 0.105, "fabric_red2"),
                       bx(0.48, -0.04, 0.18, 0.92, 0.7, 0.105, "fabric_red2"), bx(0, 0.3, 0.18, 2.1, 0.2, 0.6, "fabric_red"),
                       bx(-1.0, 0, 0.18, 0.12, 0.8, 0.3, "fabric_red"), bx(1.0, 0, 0.18, 0.12, 0.8, 0.3, "fabric_red")],
             "seats": [(-0.48, -0.02), (0.48, -0.02)]},
    "bench": {"boxes": [bx(0, 0, 0.22, 1.6, 0.45, 0.065, "wood"), bx(0, 0.2, 0.34, 1.6, 0.05, 0.12, "wood"),
                        bx(0, 0.2, 0.52, 1.6, 0.05, 0.12, "wood"), bx(-0.7, 0, 0, 0.06, 0.45, 0.22, "metal_dark"),
                        bx(0.7, 0, 0, 0.06, 0.45, 0.22, "metal_dark"), bx(-0.7, 0.2, 0.285, 0.06, 0.05, 0.38, "metal_dark"),
                        bx(0.7, 0.2, 0.285, 0.06, 0.05, 0.38, "metal_dark")], "seats": [(-0.42, 0), (0.42, 0)]},
    # ---------- tables / storage ----------
    "table": {"boxes": legs4(1.2, 0.8, 0.6) + [bx(0, 0, 0.6, 1.2, 0.8, 0.06, "wood")], "top": 0.66},
    "coffee_table": {"boxes": legs4(1.0, 0.55, 0.28, m="wood_dark") + [bx(0, 0, 0.28, 1.0, 0.55, 0.05, "wood_dark")],
                     "top": 0.33},
    "desk": {"boxes": [bx(0, 0, 0.62, 1.3, 0.65, 0.05, "wood"), bx(-0.61, 0, 0, 0.08, 0.6, 0.62, "wood"),
                       bx(0.45, 0, 0, 0.38, 0.6, 0.62, "wood_dark"), bx(0.45, -0.301, 0.4, 0.3, 0.01, 0.03, "metal")],
             "top": 0.67},
    "student_desk": {"boxes": legs4(0.8, 0.5, 0.6, 0.04, "metal_dark") + [bx(0, 0, 0.6, 0.8, 0.5, 0.04, "wood")],
                     "top": 0.64},
    "tv_stand": {"boxes": [bx(0, 0, 0, 1.6, 0.45, 0.5, "wood_dark"), bx(-0.4, -0.226, 0.08, 0.7, 0.01, 0.34, "wood"),
                           bx(0.4, -0.226, 0.08, 0.7, 0.01, 0.34, "wood")], "top": 0.5},
    "bookshelf": {"boxes": [bx(-0.48, 0, 0, 0.04, 0.35, 1.9, "wood"), bx(0.48, 0, 0, 0.04, 0.35, 1.9, "wood"),
                            bx(0, 0.16, 0, 1.0, 0.03, 1.9, "wood")]
                  + [bx(0, 0, z, 1.0, 0.35, 0.04, "wood") for z in (0, 0.45, 0.9, 1.35, 1.86)] + _books()},
    "wardrobe": {"boxes": [bx(0, 0, 0, 1.2, 0.6, 2.0, "wood"), bx(0, -0.301, 0.05, 0.02, 0.01, 1.9, "wood_dark"),
                           bx(-0.08, -0.31, 1.0, 0.03, 0.03, 0.2, "metal"), bx(0.08, -0.31, 1.0, 0.03, 0.03, 0.2, "metal")]},
    "nightstand": {"boxes": [bx(0, 0, 0, 0.5, 0.45, 0.5, "wood"), bx(0, -0.226, 0.25, 0.4, 0.01, 0.02, "wood_dark")],
                   "top": 0.5},
    "filing_cabinet": {"boxes": [bx(0, 0, 0, 0.5, 0.6, 1.1, "metal")]
                       + [bx(0, -0.305, z, 0.16, 0.02, 0.03, "metal_dark") for z in (0.25, 0.6, 0.95)]},
    "bed": {"boxes": [bx(0, 0, 0, 1.2, 2.2, 0.25, "wood"), bx(0, 0, 0.25, 1.14, 2.14, 0.15, "white"),
                      bx(0, -0.3, 0.3, 1.18, 1.5, 0.12, "fabric_blue"), bx(0, 0.78, 0.4, 0.7, 0.35, 0.1, "white"),
                      bx(0, 1.08, 0, 1.2, 0.08, 0.85, "wood_dark")]},
    # ---------- kitchen ----------
    "counter": {"boxes": [bx(0, 0, 0, 1.2, 0.65, 0.85, "cabinet_white"), bx(0, 0, 0.85, 1.24, 0.68, 0.05, "stone"),
                          bx(0, -0.326, 0.42, 0.01, 0.01, 0.8, "stone")], "top": 0.9},
    "sink_counter": {"boxes": [bx(0, 0, 0, 1.2, 0.65, 0.85, "cabinet_white"), bx(0, 0, 0.85, 1.24, 0.68, 0.05, "stone"),
                               bx(0, -0.02, 0.9, 0.55, 0.4, 0.01, "metal"), bx(0, 0.24, 0.9, 0.05, 0.05, 0.28, "metal"),
                               bx(0, 0.15, 1.13, 0.05, 0.2, 0.04, "metal")], "top": 0.9},
    "stove": {"boxes": [bx(0, 0, 0, 0.8, 0.65, 0.85, "metal"), bx(0, 0, 0.85, 0.8, 0.65, 0.04, "black"),
                        bx(0, -0.326, 0.15, 0.6, 0.01, 0.45, "glass"), bx(0, -0.33, 0.68, 0.5, 0.02, 0.03, "metal_dark")]
              + [bx(x, y, 0.89, 0.2, 0.2, 0.01, "metal_dark") for x in (-0.2, 0.2) for y in (-0.15, 0.15)],
              "top": 0.89},
    "fridge": {"boxes": [bx(0, 0, 0, 0.8, 0.7, 1.9, "white"), bx(0, -0.351, 1.2, 0.78, 0.01, 0.02, "metal"),
                         bx(0.32, -0.37, 1.3, 0.04, 0.04, 0.4, "metal"), bx(0.32, -0.37, 0.5, 0.04, 0.04, 0.4, "metal")]},
    "upper_cabinet": {"boxes": [bx(0, 0, 0, 1.2, 0.35, 0.7, "cabinet_white"), bx(0, -0.176, 0.02, 0.01, 0.01, 0.66, "stone")]},
    # ---------- walls / fixtures ----------
    "door": {"boxes": [bx(-0.57, 0, 0, 0.12, 0.2, 2.42, "wood_dark"), bx(0.57, 0, 0, 0.12, 0.2, 2.42, "wood_dark"),
                       bx(0, 0, 2.3, 1.26, 0.2, 0.12, "wood_dark")],
             "children": {"leaf": {"pivot": (-0.51, 0, 0),
                                   "boxes": [bx(0.51, 0, 0, 1.0, 0.06, 2.29, "door"),
                                             bx(0.88, -0.05, 1.0, 0.06, 0.04, 0.06, "metal"),
                                             bx(0.88, 0.05, 1.0, 0.06, 0.04, 0.06, "metal")]}}},
    "window": {"boxes": [bx(0, 0, 0, 1.2, 0.2, 0.08, "white"), bx(0, 0, 1.12, 1.2, 0.2, 0.08, "white"),
                         bx(-0.56, 0, 0.08, 0.08, 0.2, 1.04, "white"), bx(0.56, 0, 0.08, 0.08, 0.2, 1.04, "white"),
                         bx(0, 0, 0.08, 0.04, 0.1, 1.04, "white"), bx(0, 0, 0.08, 1.04, 0.03, 1.04, "glass"),
                         bx(0, -0.14, -0.04, 1.3, 0.1, 0.05, "white")]},
    "picture": {"boxes": [bx(0, 0, 0, 0.8, 0.04, 0.6, "wood_dark"), bx(0, -0.021, 0.06, 0.68, 0.01, 0.48, "picture")]},
    "whiteboard": {"boxes": [bx(0, 0, 0, 2.4, 0.05, 1.2, "metal"), bx(0, -0.026, 0.04, 2.32, 0.01, 1.12, "white"),
                             bx(0, -0.06, -0.03, 2.0, 0.1, 0.04, "metal")]},
    "chalkboard": {"boxes": [bx(0, 0, 0, 2.4, 0.05, 1.2, "wood"), bx(0, -0.026, 0.04, 2.32, 0.01, 1.12, "chalk")]},
    "menu_board": {"boxes": [bx(0, 0, 0, 1.6, 0.06, 0.9, "wood_dark"), bx(0, -0.031, 0.05, 1.5, 0.01, 0.8, "chalk")]
                   + [bx(-0.2, -0.04, z, 0.9, 0.01, 0.04, "white") for z in (0.2, 0.35, 0.5, 0.65)]},
    "clock": {"boxes": [bx(0, 0, 0, 0.4, 0.05, 0.4, "white"), bx(0, -0.03, 0.2, 0.03, 0.01, 0.14, "black"),
                        bx(0.05, -0.03, 0.18, 0.12, 0.01, 0.03, "black")]},
    "tv": {"boxes": [bx(0, 0, 0, 1.3, 0.08, 0.75, "black"), bx(0, -0.045, 0.04, 1.22, 0.01, 0.67, "screen")]},
    "floor_lamp": {"boxes": [bx(0, 0, 0, 0.3, 0.3, 0.04, "metal_dark"), bx(0, 0, 0.04, 0.04, 0.04, 1.4, "metal"),
                             bx(0, 0, 1.4, 0.4, 0.4, 0.3, "lamp_glow")]},
    "desk_lamp": {"boxes": [bx(0, 0, 0, 0.16, 0.16, 0.03, "metal_dark"), bx(0, 0, 0.03, 0.03, 0.03, 0.25, "metal"),
                            bx(0, 0, 0.28, 0.2, 0.2, 0.15, "lamp_glow")]},
    "plant": {"boxes": [bx(0, 0, 0, 0.35, 0.35, 0.35, "terracotta"), bx(0, 0, 0.35, 0.5, 0.5, 0.4, "leaf"),
                        bx(0.05, -0.03, 0.72, 0.3, 0.3, 0.25, "leaf2")]},
    "rug": {"boxes": [bx(0, 0, 0, 2.4, 1.6, 0.015, "fabric_beige")]},
    # ---------- electronics / handheld (origin = grip point) ----------
    "computer": {"boxes": [bx(0, 0.05, 0, 0.2, 0.15, 0.02, "black"), bx(0, 0.08, 0.02, 0.05, 0.04, 0.22, "black"),
                           bx(0, 0.05, 0.2, 0.6, 0.04, 0.38, "black"), bx(0, 0.028, 0.22, 0.56, 0.01, 0.34, "screen"),
                           bx(0, -0.18, 0, 0.45, 0.15, 0.02, "metal_dark")]},
    "laptop": {"boxes": [bx(0, 0, 0, 0.4, 0.28, 0.02, "metal"), bx(0, 0.14, 0.02, 0.4, 0.02, 0.27, "metal"),
                         bx(0, 0.128, 0.035, 0.36, 0.01, 0.23, "screen")]},
    "phone": {"boxes": [bx(0, 0, -0.075, 0.08, 0.02, 0.15, "black"), bx(0, -0.011, -0.068, 0.07, 0.01, 0.136, "screen")]},
    # ---------- food ----------
    "plate": {"boxes": [bx(0, 0, 0, 0.26, 0.26, 0.015, "white")]},
    "burger": {"boxes": [bx(0, 0, 0, 0.26, 0.26, 0.015, "white"), bx(0, 0, 0.015, 0.14, 0.14, 0.035, "bun"),
                         bx(0, 0, 0.05, 0.155, 0.155, 0.03, "patty"), bx(0, 0, 0.08, 0.16, 0.16, 0.01, "lettuce"),
                         bx(0, 0, 0.09, 0.15, 0.15, 0.008, "cheese"), bx(0, 0, 0.098, 0.14, 0.14, 0.05, "bun")]},
    "pizza": {"boxes": [bx(0, 0, 0, 0.36, 0.36, 0.02, "crust"), bx(0, 0, 0.02, 0.32, 0.32, 0.008, "tomato")]
              + [bx(x, y, 0.028, 0.05, 0.05, 0.006, "red") for x, y in ((-0.08, -0.07), (0.07, -0.02), (-0.02, 0.09), (0.09, 0.1))]},
    "cup": {"boxes": [bx(0, 0, 0, 0.08, 0.08, 0.11, "white"), bx(0.055, 0, 0.03, 0.03, 0.02, 0.05, "white")]},
    "soda": {"boxes": [bx(0, 0, 0, 0.065, 0.065, 0.12, "red"), bx(0, 0, 0.12, 0.05, 0.05, 0.005, "metal")]},
    "apple": {"boxes": [bx(0, 0, 0, 0.08, 0.08, 0.08, "red"), bx(0, 0, 0.08, 0.01, 0.01, 0.02, "trunk")]},
    # ---------- outdoor ----------
    "car": {"boxes": [bx(sx * 0.86, sy * 1.3, 0, 0.24, 0.6, 0.6, "tire") for sx in (-1, 1) for sy in (-1, 1)]
            + [bx(0, 0, 0.25, 1.8, 4.0, 0.7, "car_red"), bx(0, 0.25, 0.95, 1.6, 2.0, 0.6, "car_red"),
               bx(0, -0.76, 1.0, 1.5, 0.02, 0.5, "glass"), bx(0, 1.26, 1.0, 1.5, 0.02, 0.5, "glass"),
               bx(-0.805, 0.25, 1.0, 0.02, 1.8, 0.5, "glass"), bx(0.805, 0.25, 1.0, 0.02, 1.8, 0.5, "glass"),
               bx(-0.6, -2.005, 0.65, 0.3, 0.02, 0.15, "light_glow"), bx(0.6, -2.005, 0.65, 0.3, 0.02, 0.15, "light_glow"),
               bx(-0.6, 2.005, 0.65, 0.3, 0.02, 0.15, "red_glow"), bx(0.6, 2.005, 0.65, 0.3, 0.02, 0.15, "red_glow"),
               bx(0, -2.02, 0.3, 1.8, 0.06, 0.15, "metal_dark"), bx(0, 2.02, 0.3, 1.8, 0.06, 0.15, "metal_dark")]},
    "street_lamp": {"boxes": [bx(0, 0, 0, 0.12, 0.12, 3.5, "metal_dark"), bx(0, -0.35, 3.4, 0.1, 0.7, 0.1, "metal_dark"),
                              bx(0, -0.65, 3.25, 0.3, 0.3, 0.15, "light_glow")]},
    "trash_bin": {"boxes": [bx(0, 0, 0, 0.5, 0.5, 0.8, "bin_green"), bx(0, 0, 0.8, 0.54, 0.54, 0.06, "metal_dark")]},
    "building": {"boxes": [bx(0, 0, 0, 6, 4, 9, "brick"), bx(0, -2.01, 0, 1.4, 0.04, 2.4, "door"),
                           bx(0, -2.0, 8.6, 6.1, 4.1, 0.4, "stone")] + _building_windows()},
    "tree": {"boxes": [bx(0, 0, 0, 0.35, 0.35, 1.8, "trunk"), bx(0, 0, 1.6, 1.8, 1.8, 1.4, "leaf"),
                       bx(0, 0, 2.95, 1.2, 1.2, 0.7, "leaf2")]},
    "bush": {"boxes": [bx(0, 0, 0, 1.0, 0.8, 0.7, "leaf"), bx(0.2, 0.1, 0.5, 0.6, 0.5, 0.4, "leaf2")]},
    "flowers": {"boxes": [bx(0, 0, 0, 1.2, 0.6, 0.12, "dirt")]
                + [bx(x, y, 0.12, 0.1, 0.1, 0.1, c) for (x, y), c in zip(
                    ((-0.4, -0.1), (-0.15, 0.12), (0.1, -0.12), (0.35, 0.1), (0.45, -0.15), (-0.45, 0.15)),
                    ("red", "yellow", "pink", "purple", "white", "orange"))]},
    "fence": {"boxes": [bx(x, 0, 0, 0.1, 0.1, 1.0, "white") for x in (-0.95, 0, 0.95)]
              + [bx(0, 0, z, 2.0, 0.05, 0.1, "white") for z in (0.35, 0.75)]},
}


worldkit.install(PROPS)


def _remap(boxes, colors):
    return [b[:6] + (colors.get(b[6], b[6]) if isinstance(b[6], str) else b[6],) for b in boxes]


def build(name, coll, loc=(0, 0, 0), rot=0.0, colors=None, obj_name=None):
    """Instance prop `name`. Returns (root_object, {child_name: object})."""
    d = PROPS[name]
    colors = colors or {}
    key = name + ("" if not colors else "_" + str(zlib.crc32(json.dumps(colors, sort_keys=True).encode())))
    root = blocks.add_object(obj_name or name, blocks.build_mesh(f"P_{key}", _remap(d["boxes"], colors)),
                             coll, loc, rot)
    children = {}
    for cn, c in d.get("children", {}).items():
        me = blocks.build_mesh(f"P_{key}_{cn}", _remap(c["boxes"], colors))
        children[cn] = blocks.add_object(f"{root.name}_{cn}", me, coll, c["pivot"], 0, parent=root)
    root["bdx_prop"] = name
    return root, children
