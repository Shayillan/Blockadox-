"""Load library actions and sequence them on a rig with NLA (runs inside Blender).
Each clip gets its own NLA track above the previous one, holds its last pose, and the next clip
cross-fades in over `blend` frames -> smooth transitions. speed scales the strip, loops repeats it."""
import math

import bpy
from mathutils import Vector

from .library import PREFIX


def load_actions(path):
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        dst.actions = [a for a in src.actions if a.startswith(PREFIX)]
    return {a.name[len(PREFIX):]: a for a in dst.actions}


def _strip(track, label, start, act):
    s = track.strips.new(label, int(round(start)), act)
    if hasattr(s, "action_slot") and len(act.slots):
        s.action_slot = act.slots[0]
    s.use_auto_blend = False
    return s


STRIDE = {"walk": 1.2, "run": 2.0}  # metres travelled per cycle (approx.)
TURN = 4  # frames to turn toward a new heading


def _key_obj(rig, frame, loc=None, rotz=None):
    prefs = bpy.context.preferences.edit
    old, prefs.keyframe_new_interpolation_type = prefs.keyframe_new_interpolation_type, "LINEAR"
    if loc is not None:
        rig.location = loc
        rig.keyframe_insert("location", frame=frame)
    if rotz is not None:
        rig.rotation_euler.z = rotz
        rig.keyframe_insert("rotation_euler", index=2, frame=frame)
    prefs.keyframe_new_interpolation_type = old


def _heading_to(rig, target, cur):
    """Heading (rad) facing a point (x, y) or a heading in degrees; unwrapped near cur."""
    if isinstance(target, (int, float)):
        h = math.radians(target)
    else:
        h = math.atan2(target[0] - rig.location.x, -(target[1] - rig.location.y))
    return cur + (h - cur + math.pi) % (2 * math.pi) - math.pi


def sequence(rig, clips, start=1, blend=6):
    """clips: [(name, {"speed", "loops", "hold", "move_to": (x, y), "face": deg | (x, y)})].
    move_to: walks/runs the rig object to (x, y); loops derived from distance (STRIDE).
    face: turn to a heading/point at clip start. Returns [(label, start, end)]."""
    ad = rig.animation_data_create()  # active action keeps object transform keys across calls
    first = len(ad.nla_tracks) == 0  # later calls must not hold backward over earlier frames
    marks, t = [], start
    loc, rotz = rig.location.copy(), rig.rotation_euler.z
    _key_obj(rig, start, loc, rotz)
    for i, (name, opt) in enumerate(clips):
        act = bpy.data.actions[PREFIX + name]
        speed, loops = opt.get("speed", 1.0), opt.get("loops", 1)
        dest = opt.get("move_to")
        if dest is not None:
            dest = Vector((dest[0], dest[1], loc.z))
            loops = max((dest - loc).length / STRIDE.get(name, 1.2), 0.25)
        face = opt.get("face", dest.to_2d() if dest is not None else None)
        if face is not None:
            new = _heading_to(rig, face, rotz)
            _key_obj(rig, t, rotz=rotz)
            _key_obj(rig, t + TURN, rotz=new)
            rotz = new
        label = name if speed == 1.0 else f"{name} x{speed:g}"
        s = _strip(ad.nla_tracks.new(), label, t, act)
        s.scale = 1.0 / speed
        s.repeat = loops
        s.extrapolation = "HOLD" if i == 0 and first else "HOLD_FORWARD"
        if i:
            s.blend_in = min(blend, (s.frame_end - s.frame_start) / 2)
        if dest is not None:
            _key_obj(rig, s.frame_start, loc)
            _key_obj(rig, s.frame_end, dest)
            loc = dest
        if "travel" in opt:
            # Fractional clip times with absolute world positions. Leave walk stride logic intact.
            for fraction, xyz in opt["travel"]:
                loc=Vector(xyz)
                _key_obj(rig,round(s.frame_start+fraction*(s.frame_end-s.frame_start)),loc)
        marks.append((label, s.frame_start, s.frame_end))
        t = s.frame_end + opt.get("hold", 0)
    return marks


def layer_expression(rig, expr, start, end):
    """Override the face with an expr_* action between start and end (top NLA track)."""
    ad = rig.animation_data_create()
    act = bpy.data.actions[f"{PREFIX}expr_{expr}"]
    s = _strip(ad.nla_tracks.new(), f"expr_{expr}", start, act)
    s.action_frame_end = s.action_frame_start + 1
    s.scale = max(1.0, end - start)
    s.blend_in = s.blend_out = min(4, (end - start) / 2)
    s.extrapolation = "NOTHING"
    return s


def layer_clip(rig, name, start, end, blend=3):
    """Overlay a (looping) library action on a top NLA track between start and end (e.g. talk_face)."""
    ad = rig.animation_data_create()
    act = bpy.data.actions[PREFIX + name]
    s = _strip(ad.nla_tracks.new(), name, start, act)
    s.repeat = max(0.05, (end - start) / (act.frame_range[1] - act.frame_range[0]))
    s.blend_in = s.blend_out = min(blend, (end - start) / 3)
    s.extrapolation = "NOTHING"
    return s


def layer_mouth(rig, values, start, name="lip"):
    """Lip-sync: bake a per-frame mouth-open curve (0..1) into its own action and put it on a top NLA track."""
    from ..characters import controls
    ad = rig.animation_data_create()
    old, slot = ad.action, getattr(ad, "action_slot", None)
    act = bpy.data.actions.new(f"LIP_{rig.name}_{name}")
    ad.action = act
    for i, v in enumerate(values):
        controls.set_mouth_open(rig, v, frame=i + 1)
    controls.set_mouth_open(rig, 0.0, frame=len(values) + 3)
    ad.action = old
    if old is not None and slot is not None:
        ad.action_slot = slot
    s = _strip(ad.nla_tracks.new(), name, start, act)
    s.blend_in = s.blend_out = 2
    s.extrapolation = "NOTHING"
    return s
