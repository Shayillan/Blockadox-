"""Shared block geometry + palette for props/environments (runs inside Blender).
Box spec: (cx, cy, z0, sx, sy, sz, material_key). Colors: palette key or [r, g, b] sRGB."""
import bmesh
import bpy

PALETTE = {
    "wood": (0.62, 0.42, 0.25), "wood_dark": (0.38, 0.24, 0.14), "wood_floor": (0.72, 0.54, 0.36),
    "door": (0.55, 0.36, 0.22), "white": (0.92, 0.92, 0.9), "cabinet_white": (0.88, 0.88, 0.84),
    "stone": (0.55, 0.55, 0.58), "metal": (0.7, 0.72, 0.75), "metal_dark": (0.22, 0.23, 0.25),
    "black": (0.08, 0.08, 0.09), "glass": (0.62, 0.8, 0.95),
    "fabric_red": (0.75, 0.22, 0.2), "fabric_red2": (0.84, 0.32, 0.27), "fabric_blue": (0.25, 0.42, 0.78),
    "fabric_blue2": (0.33, 0.5, 0.85), "fabric_dark": (0.2, 0.22, 0.28), "fabric_beige": (0.85, 0.76, 0.6),
    "fabric_green": (0.3, 0.55, 0.4),
    "wall_cream": (0.93, 0.88, 0.78), "wall_blue": (0.7, 0.8, 0.9), "wall_green": (0.76, 0.86, 0.72),
    "wall_white": (0.9, 0.9, 0.88), "wall_peach": (0.95, 0.78, 0.66), "wall_red": (0.72, 0.3, 0.26),
    "tile_white": (0.9, 0.9, 0.9), "carpet_gray": (0.52, 0.54, 0.58), "tile_dark": (0.3, 0.28, 0.27),
    "leaf": (0.3, 0.62, 0.25), "leaf2": (0.4, 0.72, 0.3), "trunk": (0.45, 0.3, 0.18),
    "grass": (0.42, 0.68, 0.3), "dirt": (0.5, 0.38, 0.25), "terracotta": (0.75, 0.42, 0.28),
    "asphalt": (0.22, 0.22, 0.24), "pavement": (0.7, 0.7, 0.68), "curb": (0.82, 0.82, 0.8),
    "road_line": (0.95, 0.95, 0.9), "brick": (0.7, 0.35, 0.25), "beige": (0.9, 0.82, 0.65),
    "car_red": (0.85, 0.15, 0.12), "yellow": (0.95, 0.8, 0.15), "tire": (0.1, 0.1, 0.1),
    "bun": (0.85, 0.6, 0.3), "patty": (0.4, 0.22, 0.12), "lettuce": (0.4, 0.75, 0.25),
    "cheese": (0.98, 0.8, 0.2), "tomato": (0.85, 0.2, 0.12), "crust": (0.9, 0.72, 0.4),
    "red": (0.85, 0.12, 0.12), "chalk": (0.18, 0.3, 0.22), "bin_green": (0.2, 0.45, 0.3),
    "picture": (0.4, 0.62, 0.85), "pink": (0.95, 0.55, 0.7), "purple": (0.55, 0.35, 0.75),
    "orange": (0.95, 0.55, 0.15),
    # emissive
    "screen": (0.35, 0.6, 0.95), "lamp_glow": (1.0, 0.88, 0.65), "light_glow": (1.0, 0.95, 0.8),
    "red_glow": (1.0, 0.2, 0.15),
}
GLOW = {"screen": 1.5, "lamp_glow": 3.0, "light_glow": 4.0, "red_glow": 3.0}


def _lin(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c) + (1.0,)


def material(key):
    """Material for palette key or [r,g,b] (cached)."""
    if isinstance(key, (list, tuple)):
        rgb, name, glow = tuple(key), "BDX_M_" + "".join(f"{int(v * 255):02x}" for v in key), 0
    else:
        rgb, name, glow = PALETTE[key], f"BDX_M_{key}", GLOW.get(key, 0)
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = _lin(rgb)
    p.inputs["Roughness"].default_value = 0.15 if key == "glass" else 0.7
    if glow:
        p.inputs["Emission Color"].default_value = _lin(rgb)
        p.inputs["Emission Strength"].default_value = glow
    m.diffuse_color = _lin(rgb)
    return m


def build_mesh(name, boxes, bevel=0.012):
    """One mesh from boxes (cached by name). Small boxes are not beveled."""
    me = bpy.data.meshes.get(name)
    if me:
        return me
    keys = []
    bm = bmesh.new()
    tmp = bpy.data.meshes.new("_tmp")
    for cx, cy, z0, sx, sy, sz, m in boxes:
        k = tuple(m) if isinstance(m, list) else m
        if k not in keys:
            keys.append(k)
        pb = bmesh.new()
        bmesh.ops.create_cube(pb, size=1.0)
        for v in pb.verts:
            v.co = (cx + v.co.x * sx, cy + v.co.y * sy, z0 + sz / 2 + v.co.z * sz)
        if min(sx, sy, sz) >= 0.04:
            bmesh.ops.bevel(pb, geom=list(pb.edges), offset=min(bevel, min(sx, sy, sz) * 0.2),
                            offset_type="OFFSET", segments=1, affect="EDGES", clamp_overlap=True)
        for f in pb.faces:
            f.material_index = keys.index(k)
        pb.to_mesh(tmp)
        pb.free()
        bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for k in keys:
        me.materials.append(material(list(k) if isinstance(k, tuple) else k))
    return me


def add_object(name, mesh, coll, loc=(0, 0, 0), rot_deg=0.0, parent=None):
    import math
    ob = bpy.data.objects.new(name, mesh)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler.z = math.radians(rot_deg)
    if parent:
        ob.parent = parent
    return ob
