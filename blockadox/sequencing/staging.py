"""Multi-character staging helpers (runs inside Blender): add/place characters, seats,
holding props, door swings. Movement between coordinates: sequencer.sequence(..., {"move_to": (x, y)})."""
import math

import bpy

from blockadox.animation import library
from blockadox.characters import block_human, controls

SIT_SHIFT = 0.25  # sit_down moves the root back this far


def forward(heading_deg):
    r = math.radians(heading_deg)
    return math.sin(r), -math.cos(r)


def place(rig, pos, heading=0.0):
    rig.location = (pos[0], pos[1], 0)
    rig.rotation_euler.z = math.radians(heading)


def teleport(rig, frame, pos, heading=0.0):
    """Hard-cut a character to a new spot at `frame` (holds the old spot until frame-1)."""
    rig.keyframe_insert("location", frame=frame - 1)
    rig.keyframe_insert("rotation_euler", index=2, frame=frame - 1)
    place(rig, pos, heading)
    rig.keyframe_insert("location", frame=frame)
    rig.keyframe_insert("rotation_euler", index=2, frame=frame)


def add_character(name, colors=None, pos=(0, 0), heading=0.0):
    """New character from the generator (unique name, optional colors)."""
    rig = block_human.build(name, colors)
    place(rig, pos, heading)
    return rig


def seat_approach(seat):
    """seat = (x, y, heading) -> (stand position, heading) for the sit_down clip."""
    x, y, h = seat
    fx, fy = forward(h)
    return (x + fx * SIT_SHIFT, y + fy * SIT_SHIFT), h


def sit_static(rig, seat):
    """Place and pose a character seated (no animation)."""
    pos, h = seat_approach(seat)
    place(rig, pos, h)
    controls.set_pose(rig, library.SIT)


def hand_socket(rig, bone="forearm.R"):
    name = f"{rig.name}_{bone}_socket"
    s = bpy.data.objects.get(name)
    if not s:
        s = bpy.data.objects.new(name, None)
        rig.users_collection[0].objects.link(s)
        s.parent, s.parent_type, s.parent_bone = rig, "BONE", bone
        s.empty_display_size = 0.05
    return s


def hold(obj, rig, start=None, end=None, bone="forearm.R"):
    """Prop follows the hand from start to end (frames). start=None: always held."""
    c = obj.constraints.new("COPY_TRANSFORMS")
    c.target = hand_socket(rig, bone)
    if start is None:
        return c
    for f, v in ((start - 1, 0), (start, 1)) + (((end, 1), (end + 1, 0)) if end else ()):
        c.influence = v
        obj.keyframe_insert(f'constraints["{c.name}"].influence', frame=f)
    return c


def door_swing(leaf, start, angle=90.0, frames=12):
    """Open (angle>0) or close (angle=0) a door leaf over `frames`."""
    leaf.keyframe_insert("rotation_euler", index=2, frame=start)
    leaf.rotation_euler.z = math.radians(angle)
    leaf.keyframe_insert("rotation_euler", index=2, frame=start + frames)
