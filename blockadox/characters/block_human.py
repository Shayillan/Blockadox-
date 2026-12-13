"""Block-style human generator (runs inside Blender).
One beveled mesh, rigidly weighted to a simple armature. Faces -Y; .L = +X. Height ~2.02 m."""
import bpy
import bmesh

DEFAULT_COLORS = {  # sRGB 0-1
    "skin": (0.95, 0.74, 0.58),
    "shirt": (0.20, 0.50, 0.90),
    "pants": (0.22, 0.24, 0.36),
    "shoes": (0.16, 0.12, 0.10),
    "hair": (0.30, 0.18, 0.10),
    "eyes": (0.06, 0.06, 0.08),
    "mouth": (0.40, 0.10, 0.10),
}
MATS = list(DEFAULT_COLORS)

UP, DOWN, FWD = (0, -1, 0), (0, 1, 0), (0, 0, -1)  # align_roll vectors -> bone X = world X
FACE_Y = -0.27

# name: (head, tail, parent, roll_vec)
BONES = {
    "root": ((0, 0, 0), (0, 0, 0.3), None, UP),
    "hips": ((0, 0, 0.72), (0, 0, 0.84), "root", UP),
    "torso": ((0, 0, 0.72), (0, 0, 1.44), "hips", UP),
    "head": ((0, 0, 1.44), (0, 0, 1.98), "torso", UP),
}
ELBOW_Z, KNEE_Z = 1.02, 0.40
for _s, _S in ((1, "L"), (-1, "R")):
    BONES[f"arm.{_S}"] = ((_s * 0.36, 0, 1.33), (_s * 0.36, 0, ELBOW_Z), "torso", DOWN)
    BONES[f"forearm.{_S}"] = ((_s * 0.36, 0, ELBOW_Z), (_s * 0.36, 0, 0.78), f"arm.{_S}", DOWN)
    BONES[f"leg.{_S}"] = ((_s * 0.125, 0, 0.72), (_s * 0.125, 0, KNEE_Z), "hips", DOWN)
    BONES[f"shin.{_S}"] = ((_s * 0.125, 0, KNEE_Z), (_s * 0.125, 0, 0.08), f"leg.{_S}", DOWN)
for _s, _S in ((1, "L"), (-1, "R")):
    BONES[f"eye.{_S}"] = ((_s * 0.11, FACE_Y, 1.70), (_s * 0.11, FACE_Y - 0.05, 1.70), "head", FWD)
    BONES[f"brow.{_S}"] = ((_s * 0.11, FACE_Y, 1.80), (_s * 0.11, FACE_Y - 0.05, 1.80), "head", FWD)
    BONES[f"mouth_corner.{_S}"] = ((_s * 0.05, FACE_Y, 1.56), (_s * 0.05, FACE_Y - 0.05, 1.56), "head", FWD)
BONES["mouth"] = ((0, FACE_Y, 1.56), (0, FACE_Y - 0.05, 1.56), "head", FWD)

BODY_BONES = ["root", "hips", "torso", "head", "arm.L", "arm.R", "forearm.L", "forearm.R",
              "leg.L", "leg.R", "shin.L", "shin.R"]
FACE_BONES = [b for b in BONES if b not in BODY_BONES]

BEVEL = 0.014
FY0, FY1 = -0.282, -0.262  # face feature depth (protrudes 0.012)


def _parts():
    """(material, bone, min, max, bevel)"""
    p = [
        ("shirt", "torso", (-0.25, -0.13, 0.84), (0.25, 0.13, 1.44), True),
        ("pants", "torso", (-0.25, -0.13, 0.72), (0.25, 0.13, 0.84), True),
        ("skin", "head", (-0.27, -0.27, 1.44), (0.27, 0.27, 1.98), True),
        ("hair", "head", (-0.285, -0.285, 1.88), (0.285, 0.285, 2.02), True),
        ("hair", "head", (-0.285, 0.255, 1.62), (0.285, 0.285, 1.88), True),
        ("mouth", "mouth", (-0.05, FY0, 1.545), (0.05, FY1, 1.575), False),
    ]
    for s, S in ((1, "L"), (-1, "R")):
        x = s * 0.36
        lx = s * 0.125
        p += [
            ("shirt", f"arm.{S}", (x - 0.11, -0.11, 1.12), (x + 0.11, 0.11, 1.44), True),
            # forearm/shin extend half their width past the joint to fill the bend
            ("skin", f"forearm.{S}", (x - 0.1, -0.1, 0.72), (x + 0.1, 0.1, ELBOW_Z + 0.1), True),
            ("pants", f"leg.{S}", (lx - 0.115, -0.115, KNEE_Z), (lx + 0.115, 0.115, 0.72), True),
            ("pants", f"shin.{S}", (lx - 0.113, -0.113, 0.12), (lx + 0.113, 0.113, KNEE_Z + 0.113), True),
            ("shoes", f"shin.{S}", (lx - 0.12, -0.15, 0.0), (lx + 0.12, 0.125, 0.12), True),
            ("hair", "head", (min(s * 0.265, s * 0.285), -0.12, 1.74),
             (max(s * 0.265, s * 0.285), 0.285, 1.88), True),
            ("eyes", f"eye.{S}", (s * 0.11 - 0.035, FY0, 1.655), (s * 0.11 + 0.035, FY1, 1.745), False),
            ("hair", f"brow.{S}", (s * 0.11 - 0.065, FY0, 1.785), (s * 0.11 + 0.065, FY1, 1.815), False),
            ("mouth", f"mouth_corner.{S}", (min(s * 0.05, s * 0.09), FY0, 1.545),
             (max(s * 0.05, s * 0.09), FY1, 1.575), False),
        ]
    return p


def _lin(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c) + (1.0,)


def _material(name, rgb):
    m = bpy.data.materials.new(name)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = _lin(rgb)
    bsdf.inputs["Roughness"].default_value = 0.65
    m.diffuse_color = _lin(rgb)
    return m


def build(name="BDX_Human", colors=None):
    """Create character collection (rig + body). Returns rig object."""
    colors = {**DEFAULT_COLORS, **(colors or {})}
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)

    arm = bpy.data.armatures.new(f"{name}_Rig")
    rig = bpy.data.objects.new(f"{name}_Rig", arm)
    coll.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bn, (h, t, par, roll) in BONES.items():
        eb = arm.edit_bones.new(bn)
        eb.head, eb.tail = h, t
        eb.align_roll(roll)
        if par:
            eb.parent = arm.edit_bones[par]
        eb.use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"
    arm.display_type = "STICK"

    groups = list(BONES)
    bm = bmesh.new()
    dl = bm.verts.layers.deform.verify()
    tmp = bpy.data.meshes.new("_tmp")
    style = name.casefold().removeprefix("ep_")
    upgraded = style in ("max", "sam", "zoe")
    if upgraded:
        from . import max09
        max09.model(bm, dl, groups, style)
    for mat, bone, lo, hi, bev in (() if upgraded else _parts()):
        pb_ = bmesh.new()
        bmesh.ops.create_cube(pb_, size=1.0)
        for v in pb_.verts:
            v.co = [(lo[i] + hi[i]) / 2 + v.co[i] * (hi[i] - lo[i]) for i in range(3)]
        if bev:
            bmesh.ops.bevel(pb_, geom=list(pb_.edges), offset=BEVEL, offset_type="OFFSET",
                            segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
        for f in pb_.faces:
            f.material_index = MATS.index(mat)
        pb_.to_mesh(tmp)
        pb_.free()
        n0 = len(bm.verts)
        bm.from_mesh(tmp)
        bm.verts.ensure_lookup_table()
        gi = groups.index(bone)
        for v in bm.verts[n0:]:
            v[dl][gi] = 1.0
    bpy.data.meshes.remove(tmp)

    me = bpy.data.meshes.new(f"{name}_Body")
    bm.to_mesh(me)
    bm.free()
    for m in MATS:
        me.materials.append(_material(f"{name}_{m}", colors[m]))
    body = bpy.data.objects.new(f"{name}_Body", me)
    coll.objects.link(body)
    for g in groups:
        body.vertex_groups.new(name=g)
    body.parent = rig
    mod = body.modifiers.new("Armature", "ARMATURE")
    mod.object = rig

    if upgraded:
        max09.finish(body, rig, _material, style)
    rig["bdx_character"] = "block_human_v1"
    coll.asset_mark()
    return rig
