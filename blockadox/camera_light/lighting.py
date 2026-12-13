"""Reusable lighting presets (runs inside Blender). Uses the stage world + sun; extra lights are tagged
and replaced on each apply. Presets: day, indoor, night, dramatic."""
import math

import bpy
from mathutils import Vector

PRESETS = {
    "day": {"sky": (0.55, 0.72, 0.95), "sky_strength": 1.0, "sun": 3.6, "sun_color": (1.0, 0.96, 0.9),
            "sun_angle": 10, "sun_rot": (45, -35), "fill": {"energy": 150, "color": (0.85, 0.9, 1.0)}},
    "indoor": {"sky": (0.95, 0.9, 0.85), "sky_strength": 0.75, "sun": 2.2, "sun_color": (1.0, 0.95, 0.88),
               "sun_angle": 18, "sun_rot": (40, -25), "fill": {"energy": 350, "color": (1.0, 0.92, 0.82)}},
    "night": {"sky": (0.05, 0.07, 0.16), "sky_strength": 0.5, "sun": 0.5, "sun_color": (0.6, 0.72, 1.0),
              "sun_angle": 6, "sun_rot": (55, 40), "practicals": 250, "exposure": 0.4,
              "fill": {"energy": 80, "color": (0.55, 0.65, 1.0)}},
    "dramatic": {"sky": (0.12, 0.08, 0.16), "sky_strength": 0.4, "sun": 5.0, "sun_color": (1.0, 0.58, 0.32),
                 "sun_angle": 3, "sun_rot": (62, -40), "rim": {"energy": 3.0, "color": (0.4, 0.55, 1.0), "rot": (55, 150)},
                 "exposure": 0.1},
}
PRESETS["day"].update(sun=3.15, sun_angle=7, sun_rot=(49,-38), sun_color=(1,.88,.72),
                      sky_strength=.86, exposure=-.18,
                      rim={"energy":.62,"color":(.72,.87,1),"rot":(52,155)})
PRESETS["indoor"].update(sun=1.68, sun_rot=(54,-32), sky_strength=.58, exposure=-.22,
                         fill={"energy":290,"color":(1,.88,.76)})
PRESETS["night"].update(sky=(.09,.15,.33),sun=.72,practicals=160,exposure=.55)
PRESETS["mysterious"] = dict(sky=(.20,.14,.37),sky_strength=.65,sun=1.05,sun_angle=13,
    sun_rot=(58,58),sun_color=(.46,.82,1),practicals=90,exposure=.35,
    rim={"energy":1.45,"color":(.34,1,.92),"rot":(67,-146)},
    fill={"energy":110,"color":(.73,.46,1)})
PRACTICAL = {"street_lamp": (0, -0.65, 3.05), "floor_lamp": (0, 0, 1.45), "desk_lamp": (0, 0, 0.32)}
LOOK = "Medium High Contrast"


def _lin(c):
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in c)


def _add(scene, name, kind, loc, aim=None, rot=None, energy=1.0, color=(1, 1, 1)):
    lt = bpy.data.lights.new(name, kind)
    lt.energy, lt.color = energy, color
    ob = bpy.data.objects.new(name, lt)
    scene.collection.objects.link(ob)
    ob.location = loc
    if aim is not None:
        ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    if rot is not None:
        ob.rotation_euler = (math.radians(rot[0]), 0, math.radians(rot[1]))
    ob["bdx_light"] = True
    return ob


def apply(scene, name, env=None, center=(0, 0)):
    """Apply preset `name`. center: (x, y) of the action (fill light target). env: adds practical lights."""
    p = PRESETS[name]
    for ob in [o for o in scene.objects if o.get("bdx_light")]:
        bpy.data.objects.remove(ob)
    bg = scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = _lin(p["sky"]) + (1,)
    bg.inputs["Strength"].default_value = p["sky_strength"]
    sun = next(o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN" and not o.get("bdx_light"))
    sun.data.energy, sun.data.color = p["sun"], p["sun_color"]
    sun.data.angle = math.radians(p["sun_angle"])
    sun.rotation_euler = (math.radians(p["sun_rot"][0]), 0, math.radians(p["sun_rot"][1]))
    vs = scene.view_settings
    vs.view_transform = "Standard"
    looks = [i.identifier for i in vs.bl_rna.properties["look"].enum_items]
    vs.look = next((lk for lk in looks if LOOK in lk), "None")
    vs.exposure = p.get("exposure", 0.0)
    cx, cy = center
    if "fill" in p:
        f = p["fill"]
        ob = _add(scene, "BDX_Fill", "AREA", (cx + 1.5, cy - 4.5, 3.2), aim=(cx, cy, 1.0),
                  energy=f["energy"], color=f["color"])
        ob.data.size = 4.0
    if env and env["spec"].get("room") and name in ("indoor","day","night","mysterious"):
        w,d,h=env["spec"]["room"]["size"]
        origin=next(o for o in env["collection"].objects if o.name.endswith("_room")).location
        loc=origin+Vector((-.23*w,.24*d,h-.15))
        key=_add(scene,"BDX_Bounce","AREA",loc,aim=origin+Vector((0,0,.8)),
                 energy=145 if name in ("indoor","day") else 62,
                 color=(.68,.88,1) if name!="mysterious" else (.32,1,.85))
        key.data.size=3
    if "rim" in p:
        r = p["rim"]
        _add(scene, "BDX_Rim", "SUN", (cx, cy, 5), rot=r["rot"], energy=r["energy"], color=r["color"])
    if p.get("practicals") and env:
        for pid, prop in env["props"].items():
            off = PRACTICAL.get(prop.get("bdx_prop"))
            if off:
                ob = _add(scene, f"BDX_Prac_{pid}", "POINT", prop.matrix_world @ Vector(off),
                          energy=p["practicals"], color=(1.0, 0.8, 0.55))
                ob.data.shadow_soft_size = 0.3
