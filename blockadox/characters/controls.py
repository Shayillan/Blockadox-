"""Pose and expression controls for block characters (runs inside Blender).

Specs use WORLD axes at rest (character faces -Y):
  "rot": (x, y, z) degrees. Limbs: x<0 swings forward; forearm x<0 / shin x>0 bend naturally. Torso/head: x>0 leans/nods forward.
         arm.L raises sideways with y<0, arm.R with y>0. z turns left/right.
  "loc": (x, y, z) metres.   "scale": (x, y, z).
  "roll": degrees, counter-clockwise as seen from the front (face features).
All values are keyframable via frame=...
"""
import math
from mathutils import Euler, Matrix, Vector

from .block_human import BODY_BONES, FACE_BONES

EXPRESSIONS = {
    "neutral": {},
    "happy": {
        "mouth_corner.L": {"loc": (0, 0, 0.03)},
        "mouth_corner.R": {"loc": (0, 0, 0.03)},
        "mouth": {"scale": (1.1, 1, 1)},
        "brow.L": {"loc": (0, 0, 0.02)},
        "brow.R": {"loc": (0, 0, 0.02)},
        "eye.L": {"scale": (1, 1, 0.55), "loc": (0, 0, 0.01)},
        "eye.R": {"scale": (1, 1, 0.55), "loc": (0, 0, 0.01)},
    },
    "angry": {
        "brow.L": {"roll": 22, "loc": (-0.01, 0, -0.02)},
        "brow.R": {"roll": -22, "loc": (0.01, 0, -0.02)},
        "eye.L": {"scale": (1, 1, 0.7)},
        "eye.R": {"scale": (1, 1, 0.7)},
        "mouth": {"scale": (1.3, 1, 1)},
        "mouth_corner.L": {"loc": (0.01, 0, -0.025)},
        "mouth_corner.R": {"loc": (-0.01, 0, -0.025)},
    },
    "shocked": {
        "brow.L": {"loc": (0, 0, 0.04)},
        "brow.R": {"loc": (0, 0, 0.04)},
        "eye.L": {"scale": (1.25, 1, 1.3)},
        "eye.R": {"scale": (1.25, 1, 1.3)},
        "mouth": {"scale": (0.9, 1, 3.6), "loc": (0, 0, -0.02)},
        "mouth_corner.L": {"scale": (0.001, 1, 0.001)},
        "mouth_corner.R": {"scale": (0.001, 1, 0.001)},
    },
    "sad": {
        "brow.L": {"roll": -18, "loc": (0, 0, 0.01)},
        "brow.R": {"roll": 18, "loc": (0, 0, 0.01)},
        "eye.L": {"scale": (1, 1, 0.85), "loc": (0, 0, -0.01)},
        "eye.R": {"scale": (1, 1, 0.85), "loc": (0, 0, -0.01)},
        "mouth": {"scale": (0.9, 1, 1)},
        "mouth_corner.L": {"loc": (0, 0, -0.03)},
        "mouth_corner.R": {"loc": (0, 0, -0.03)},
    },
}

POSES = {
    "rest": {},
    "walk": {"leg.L": {"rot": (-30, 0, 0)}, "shin.L": {"rot": (10, 0, 0)},
             "leg.R": {"rot": (25, 0, 0)}, "shin.R": {"rot": (30, 0, 0)},
             "arm.L": {"rot": (30, 0, 0)}, "forearm.L": {"rot": (-10, 0, 0)},
             "arm.R": {"rot": (-30, 0, 0)}, "forearm.R": {"rot": (-20, 0, 0)},
             "torso": {"rot": (4, 0, 0)}},
    "run": {"leg.L": {"rot": (-55, 0, 0)}, "shin.L": {"rot": (35, 0, 0)},
            "leg.R": {"rot": (35, 0, 0)}, "shin.R": {"rot": (80, 0, 0)},
            "arm.L": {"rot": (45, 0, 0)}, "forearm.L": {"rot": (-70, 0, 0)},
            "arm.R": {"rot": (-50, 0, 0)}, "forearm.R": {"rot": (-70, 0, 0)},
            "torso": {"rot": (12, 0, 0)}, "head": {"rot": (-8, 0, 0)},
            "hips": {"loc": (0, 0, -0.04)}},
    "wave": {"arm.R": {"rot": (0, 95, 0)}, "forearm.R": {"rot": (0, 70, 0)},
             "arm.L": {"rot": (0, -8, 0)}, "head": {"rot": (0, -8, 0)}},
    "sit": {"hips": {"loc": (0, 0, -0.32)}, "leg.L": {"rot": (-90, 0, 0)},
            "leg.R": {"rot": (-90, 0, 0)}, "shin.L": {"rot": (90, 0, 0)},
            "shin.R": {"rot": (90, 0, 0)}, "arm.L": {"rot": (-20, 0, 0)},
            "arm.R": {"rot": (-20, 0, 0)}, "forearm.L": {"rot": (-45, 0, 0)},
            "forearm.R": {"rot": (-45, 0, 0)}},
    "jump": {"hips": {"loc": (0, 0, 0.35)}, "arm.L": {"rot": (0, -140, 0)},
             "arm.R": {"rot": (0, 140, 0)}, "forearm.L": {"rot": (0, -15, 0)},
             "forearm.R": {"rot": (0, 15, 0)}, "leg.L": {"rot": (-35, 0, 0)},
             "shin.L": {"rot": (60, 0, 0)}, "leg.R": {"rot": (-10, 0, 0)},
             "shin.R": {"rot": (45, 0, 0)}, "head": {"rot": (-10, 0, 0)}},
}


def _apply(pb, spec):
    m = pb.bone.matrix_local.to_3x3()
    mi = m.inverted()
    loc = Vector(spec.get("loc", (0, 0, 0)))
    pb.location = mi @ loc
    r = Euler([math.radians(a) for a in spec.get("rot", (0, 0, 0))], "XYZ").to_matrix()
    if "roll" in spec:
        r = Matrix.Rotation(math.radians(spec["roll"]), 3, (0, -1, 0)) @ r
    pb.rotation_euler = (mi @ r @ m).to_euler("XYZ")
    s = (mi @ Matrix.Diagonal(Vector(spec.get("scale", (1, 1, 1)))) @ m)
    pb.scale = (abs(s[0][0]), abs(s[1][1]), abs(s[2][2]))


def _key(pb, frame):
    for p in ("location", "rotation_euler", "scale"):
        pb.keyframe_insert(p, frame=frame)


def _set(rig, bones, spec, frame):
    for bn in bones:
        pb = rig.pose.bones[bn]
        _apply(pb, spec.get(bn, {}))
        if frame is not None:
            _key(pb, frame)


def set_pose(rig, pose, frame=None):
    """pose: name in POSES or spec dict. Resets all body bones not in spec."""
    _set(rig, BODY_BONES, POSES[pose] if isinstance(pose, str) else pose, frame)


def set_expression(rig, expr, frame=None):
    """expr: name in EXPRESSIONS or spec dict. Resets all face bones not in spec."""
    _set(rig, FACE_BONES, EXPRESSIONS[expr] if isinstance(expr, str) else expr, frame)


def set_mouth_open(rig, amount, frame=None):
    """Talking helper: 0 = closed, 1 = fully open. Keeps other face bones as-is."""
    _apply(rig.pose.bones["mouth"], {"scale": (1 - 0.15 * amount, 1, 1 + 2.5 * amount),
                                     "loc": (0, 0, -0.015 * amount)})
    if frame is not None:
        _key(rig.pose.bones["mouth"], frame)
