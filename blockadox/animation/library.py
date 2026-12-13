"""Reusable character animation library (runs inside Blender).
Each animation = keyed poses (controls.set_pose specs, world-axis degrees) + optional face keys.
Actions key all body bones by name, so they work on any rig built by block_human.
Body-only actions key a neutral face; layer an expr_* action on a higher NLA track to override."""
import bpy

from blockadox.characters import controls
from blockadox.characters.controls import POSES


def b(rx=0, ry=0, rz=0, lx=0, ly=0, lz=0):
    return {"rot": (rx, ry, rz), "loc": (lx, ly, lz)}


def merge(*specs):
    out = {}
    for s in specs:
        out.update(s)
    return out


def mirror(spec):
    out = {}
    for bn, v in spec.items():
        nb = bn.replace(".L", ".@").replace(".R", ".L").replace(".@", ".R")
        rx, ry, rz = v.get("rot", (0, 0, 0))
        lx, ly, lz = v.get("loc", (0, 0, 0))
        out[nb] = {"rot": (rx, -ry, -rz), "loc": (-lx, ly, lz)}
    return out


def _reverse(keys, n):
    return sorted(((n - f, *rest) for f, *rest in keys), key=lambda k: k[0])


# ---------- poses ----------
IDLE_0 = {"arm.L": b(0, -3), "arm.R": b(0, 3), "forearm.L": b(-5), "forearm.R": b(-5)}
IDLE_1 = {"arm.L": b(0, -5), "arm.R": b(0, 5), "forearm.L": b(-8), "forearm.R": b(-8),
          "torso": b(-1.5), "head": b(1.5), "hips": b(lz=0.008)}

WALK_A = {"leg.L": b(-30), "shin.L": b(10), "leg.R": b(25), "shin.R": b(30),
          "arm.L": b(30), "forearm.L": b(-10), "arm.R": b(-30), "forearm.R": b(-20),
          "torso": b(4, 0, 4), "hips": b(lz=-0.025)}
WALK_P = {"leg.L": b(5), "shin.L": b(5), "leg.R": b(-10), "shin.R": b(45),
          "arm.L": b(5), "forearm.L": b(-15), "arm.R": b(-5), "forearm.R": b(-15),
          "torso": b(4), "hips": b(lz=0.015)}

RUN_A = {"leg.L": b(-55), "shin.L": b(30), "leg.R": b(35), "shin.R": b(85),
         "arm.L": b(45), "forearm.L": b(-75), "arm.R": b(-50), "forearm.R": b(-75),
         "torso": b(12, 0, 8), "head": b(-8), "hips": b(lz=-0.05)}
RUN_P = {"leg.L": b(10), "shin.L": b(25), "leg.R": b(-30), "shin.R": b(110),
         "arm.L": b(10), "forearm.L": b(-80), "arm.R": b(-10), "forearm.R": b(-80),
         "torso": b(12), "head": b(-8), "hips": b(lz=0.06)}

CROUCH = {"hips": b(lz=-0.15), "leg.L": b(-40), "leg.R": b(-40), "shin.L": b(75), "shin.R": b(75),
          "torso": b(20), "head": b(-12), "arm.L": b(40), "arm.R": b(40),
          "forearm.L": b(-20), "forearm.R": b(-20)}
EXTEND = {"hips": b(lz=0.25), "arm.L": b(0, -120), "arm.R": b(0, 120), "leg.L": b(5), "leg.R": b(5),
          "shin.L": b(10), "shin.R": b(10), "torso": b(-5), "head": b(-5)}
PEAK = {"hips": b(lz=0.55), "arm.L": b(0, -150), "arm.R": b(0, 150), "forearm.L": b(0, -15),
        "forearm.R": b(0, 15), "leg.L": b(-35), "leg.R": b(-15), "shin.L": b(60), "shin.R": b(50),
        "head": b(-8)}
DESC = {"hips": b(lz=0.2), "arm.L": b(0, -80), "arm.R": b(0, 80), "leg.L": b(-15), "leg.R": b(-10),
        "shin.L": b(20), "shin.R": b(15)}
LAND = merge(CROUCH, {"arm.L": b(-35), "arm.R": b(-35), "head": b(0)})

SIT = merge(POSES["sit"], {"root": b(ly=0.25)})  # moves back onto a seat (top ~0.285 m)
SIT_MID = {"root": b(ly=0.12), "hips": b(lz=-0.15), "leg.L": b(-45), "leg.R": b(-45),
           "shin.L": b(55), "shin.R": b(55), "torso": b(28), "arm.L": b(-35), "arm.R": b(-35),
           "forearm.L": b(-30), "forearm.R": b(-30)}

T0 = {"arm.R": b(-20), "forearm.R": b(-50), "arm.L": b(-5), "forearm.L": b(-10)}
T1 = {"arm.R": b(-35), "forearm.R": b(-75), "arm.L": b(-5), "forearm.L": b(-15), "head": b(5, 0, -6)}
T2 = {"arm.R": b(-15), "forearm.R": b(-40), "arm.L": b(-25), "forearm.L": b(-55), "head": b(-3, 0, 6)}
T3 = {"arm.R": b(-30), "forearm.R": b(-70), "arm.L": b(-10), "forearm.L": b(-25), "head": b(4)}

SHRUG = {"arm.L": b(-10, -20), "arm.R": b(-10, 20), "forearm.L": b(-80, -30), "forearm.R": b(-80, 30),
         "head": b(0, 10)}
BROWS_UP = {"brow.L": {"loc": (0, 0, 0.03)}, "brow.R": {"loc": (0, 0, 0.03)},
            "mouth_corner.L": {"loc": (0, 0, -0.015)}, "mouth_corner.R": {"loc": (0, 0, -0.015)}}

STANCE = {"leg.L": b(-15), "leg.R": b(15), "shin.L": b(10), "shin.R": b(5), "hips": b(lz=-0.03)}
GUARD = merge(STANCE, {"arm.L": b(-55), "forearm.L": b(-95), "arm.R": b(-40), "forearm.R": b(-110),
                       "torso": b(5, 0, -5)})
WIND = merge(GUARD, {"arm.R": b(10), "forearm.R": b(-120), "torso": b(5, 0, -20)})
HIT = merge(STANCE, {"arm.L": b(-40), "forearm.L": b(-100), "arm.R": b(-90), "forearm.R": b(0),
                     "torso": b(10, 0, 25), "head": b(0, 0, -10)})

KGUARD = {"arm.L": b(-45), "forearm.L": b(-95), "arm.R": b(-45), "forearm.R": b(-95)}
CHAMBER = merge(KGUARD, {"leg.R": b(-75), "shin.R": b(95), "torso": b(-8), "shin.L": b(8),
                         "hips": b(lz=-0.02)})
KICK = {"leg.R": b(-95), "shin.R": b(0), "torso": b(-20), "arm.L": b(0, -45), "forearm.L": b(0, -20),
        "arm.R": b(0, 45), "forearm.R": b(0, 20), "shin.L": b(8), "head": b(10)}

F1 = {"root": b(-15, ly=-0.15), "leg.L": b(-50), "shin.L": b(20), "arm.L": b(0, -100),
      "arm.R": b(0, 100), "forearm.L": b(0, -30), "forearm.R": b(0, 30), "head": b(15)}
F2 = {"root": b(-60, ly=-0.55, lz=0.35), "leg.L": b(-50), "leg.R": b(-25), "shin.L": b(30),
      "shin.R": b(20), "arm.L": b(0, -140), "arm.R": b(0, 140), "head": b(20)}
IMPACT = {"root": b(-90, ly=-0.72, lz=0.2), "arm.L": b(0, -70), "arm.R": b(0, 70), "leg.L": b(-10),
          "head": b(-10)}
BOUNCE = merge(IMPACT, {"root": b(-82, ly=-0.72, lz=0.27), "leg.L": b(-25), "leg.R": b(-10),
                        "arm.L": b(0, -85), "arm.R": b(0, 85)})
LIE = {"root": b(-90, ly=-0.72, lz=0.2), "arm.L": b(0, -60), "arm.R": b(0, 60), "head": b(-5)}

SIT_FLOOR = {"hips": b(lz=-0.6), "leg.L": b(-90), "leg.R": b(-90), "torso": b(10),
             "arm.L": b(25), "arm.R": b(25), "head": b(5)}
CROUCH_UP = {"hips": b(lz=-0.36), "leg.L": b(-70), "leg.R": b(-70), "shin.L": b(120), "shin.R": b(120),
             "torso": b(35), "arm.L": b(-40), "arm.R": b(-40), "forearm.L": b(-30), "forearm.R": b(-30)}
RISE = {"hips": b(lz=-0.08), "leg.L": b(-20), "leg.R": b(-20), "shin.L": b(35), "shin.R": b(35),
        "torso": b(10), "arm.L": b(-10), "arm.R": b(-10)}

LAUGH_A = {"torso": b(-8), "head": b(-12), "arm.L": b(-15), "arm.R": b(-15),
           "forearm.L": b(-75), "forearm.R": b(-75)}
LAUGH_B = merge(LAUGH_A, {"torso": b(-13), "head": b(-18), "hips": b(lz=0.025)})

CRY_A = {"head": b(25), "torso": b(12), "arm.L": b(-65, 0, -20), "forearm.L": b(-105),
         "arm.R": b(-65, 0, 20), "forearm.R": b(-105)}
CRY_B = merge(CRY_A, {"hips": b(lz=-0.02), "torso": b(17), "head": b(30)})

SHOCK_1 = {"hips": b(lz=0.08), "torso": b(-15), "head": b(-10), "arm.L": b(0, -70), "arm.R": b(0, 70),
           "forearm.L": b(0, -80), "forearm.R": b(0, 80), "leg.L": b(-10), "leg.R": b(-10)}
SHOCK_2 = merge(SHOCK_1, {"hips": b(), "leg.L": b(), "leg.R": b(), "torso": b(-10)})

# ---------- animations ----------
# length in frames @30fps; body: [(frame, spec)]; face: [(frame, expr[, mouth_open])]
_SIT_KEYS = [(0, {}), (10, SIT_MID), (22, SIT), (28, SIT)]
ANIMS = {
    "idle": {"length": 60, "loop": True, "body": [(0, IDLE_0), (30, IDLE_1), (60, IDLE_0)]},
    "walk": {"length": 24, "loop": True, "body": [(0, WALK_A), (6, WALK_P), (12, mirror(WALK_A)),
                                                  (18, mirror(WALK_P)), (24, WALK_A)]},
    "run": {"length": 16, "loop": True, "body": [(0, RUN_A), (4, RUN_P), (8, mirror(RUN_A)),
                                                 (12, mirror(RUN_P)), (16, RUN_A)]},
    "jump": {"length": 44, "body": [(0, {}), (8, CROUCH), (13, EXTEND), (20, PEAK), (27, DESC),
                                    (31, LAND), (44, {})]},
    "land": {"length": 16, "body": [(0, DESC), (4, LAND), (16, {})]},
    "sit_down": {"length": 28, "body": _SIT_KEYS},
    "stand_up": {"length": 28, "body": _reverse(_SIT_KEYS, 28)},
    "talk": {"length": 48, "loop": True,
             "body": [(0, T0), (12, T1), (24, T2), (36, T3), (48, T0)],
             "face": [(i * 4, "neutral", m) for i, m in
                      enumerate((0, .7, .2, .9, .3, 1, .1, .6, 0, .8, .3, .5, 0))]},
    "gesture": {"length": 36, "body": [(0, {}), (8, SHRUG), (26, merge(SHRUG, {"head": b(0, -8)})),
                                       (36, {})],
                "face": [(0, "neutral"), (8, BROWS_UP), (26, BROWS_UP), (36, "neutral")]},
    "punch": {"length": 30, "body": [(0, {}), (5, GUARD), (9, WIND), (12, HIT), (16, HIT), (22, GUARD),
                                     (30, {})],
              "face": [(0, "neutral"), (5, "angry"), (22, "angry"), (30, "neutral")]},
    "kick": {"length": 30, "body": [(0, {}), (6, KGUARD), (11, CHAMBER), (14, KICK), (18, KICK),
                                    (22, CHAMBER), (30, {})],
             "face": [(0, "neutral"), (6, "angry"), (22, "angry"), (30, "neutral")]},
    "fall": {"length": 40, "body": [(0, {}), (5, F1), (12, F2), (17, IMPACT), (21, BOUNCE), (27, LIE),
                                    (40, LIE)],
             "face": [(0, "neutral"), (4, "shocked"), (24, "shocked"), (30, "sad"), (40, "sad")]},
    "get_up": {"length": 46, "body": [(0, LIE), (12, SIT_FLOOR), (16, SIT_FLOOR), (26, CROUCH_UP),
                                      (36, RISE), (46, {})],
               "face": [(0, "sad"), (16, "sad"), (36, "neutral"), (46, "neutral")]},
    "laugh": {"length": 24, "loop": True,
              "body": [(0, LAUGH_A), (6, LAUGH_B), (12, LAUGH_A), (18, LAUGH_B), (24, LAUGH_A)],
              "face": [(i * 3, "happy", m) for i, m in enumerate((.5, .9, .4, .9, .5, .9, .4, .9, .5))]},
    "cry": {"length": 40, "loop": True,
            "body": [(0, CRY_A), (7, CRY_B), (13, CRY_A), (20, CRY_B), (40, CRY_A)],
            "face": [(0, "sad", .3), (7, "sad", .6), (13, "sad", .3), (20, "sad", .6), (40, "sad", .3)]},
    "sit_idle": {"length": 60, "loop": True,
                 "body": [(0, SIT), (30, merge(SIT, {"torso": b(-2), "head": b(2), "hips": b(lz=-0.31)})), (60, SIT)]},
    "lie_idle": {"length": 80, "loop": True,
                 "body": [(0, LIE), (40, merge(LIE, {"head": b(-12), "arm.L": b(0, -66)})), (80, LIE)],
                 "face": [(0, "sad"), (80, "sad")]},
    "shocked": {"length": 30, "body": [(0, {}), (3, {"hips": b(lz=-0.03), "torso": b(5)}), (7, SHOCK_1),
                                       (13, SHOCK_2), (30, SHOCK_2)],
                "face": [(0, "neutral"), (5, "shocked"), (30, "shocked")]},
}

PREFIX = "BDX_"


def build_action(rig, name, d):
    act = bpy.data.actions.new(PREFIX + name)
    ad = rig.animation_data_create()
    ad.action = act
    for f, spec in d["body"]:
        controls.set_pose(rig, spec, frame=f + 1)
    for f, expr, *mouth in d.get("face", [(0, "neutral"), (d["length"], "neutral")]):
        controls.set_expression(rig, expr, frame=f + 1)
        if mouth:
            controls.set_mouth_open(rig, mouth[0], frame=f + 1)
    act.use_frame_range = True
    act.frame_start, act.frame_end = 1, d["length"] + 1
    act.use_cyclic = d.get("loop", False)
    act["bdx_loop"] = d.get("loop", False)
    act.use_fake_user = True
    act.asset_mark()
    ad.action = None
    return act


def build_expression_action(rig, expr):
    """Face-only one-key action for layering expressions over body animations."""
    act = bpy.data.actions.new(f"{PREFIX}expr_{expr}")
    ad = rig.animation_data_create()
    ad.action = act
    controls.set_expression(rig, expr, frame=1)
    act.use_frame_range = True
    act.frame_start, act.frame_end = 1, 2
    act.use_fake_user = True
    act.asset_mark()
    ad.action = None
    return act


TALK_MOUTH = (0, .7, .2, .9, .3, 1, .1, .6, 0, .8, .3, .5, 0)


def build_talk_face(rig):
    """Mouth-only talking loop (48 f) to layer over any body state (standing, seated, lying)."""
    act = bpy.data.actions.new(f"{PREFIX}talk_face")
    ad = rig.animation_data_create()
    ad.action = act
    for i, m in enumerate(TALK_MOUTH):
        controls.set_mouth_open(rig, m, frame=i * 4 + 1)
    act.use_frame_range = True
    act.frame_start, act.frame_end = 1, 49
    act.use_cyclic = True
    act["bdx_loop"] = True
    act.use_fake_user = True
    act.asset_mark()
    ad.action = None
    return act


def build_all(rig):
    acts = [build_action(rig, n, d) for n, d in ANIMS.items()]
    acts += [build_expression_action(rig, e) for e in controls.EXPRESSIONS]
    acts.append(build_talk_face(rig))
    controls.set_pose(rig, "rest")
    controls.set_expression(rig, "neutral")
    return acts
