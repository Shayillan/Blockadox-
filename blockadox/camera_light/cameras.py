"""Character-focused 9:16 camera system (runs inside Blender).
Shots frame named body points of their subjects; one camera per shot, hard cuts via bound markers.
shot = {"type": wide|medium|close_up|extreme_close_up|two_shot|ots, "subjects": [rig, ...],
        "start": f, "end": f, "mode": follow|pan|static, "angle": deg (orbit offset),
        "zoom": (a, b) optical (lens x), "dolly": (a, b) distance x, "shake": [(frame, deg, frames)],
        "dir": (x, y) fixed view direction, "context": distance x, "pitch": deg, "lens": mm}
ots: subjects = [foreground (over-shoulder), subject]; camera sits on the 180-degree side."""
import math

import bpy
from mathutils import Matrix, Vector

UP = Vector((0, 0, 1))
SHOTS = {
    "wide": {"pts": ("feet", "head_top"), "lens": 24, "pitch": 9, "margin": 0.18, "context": 1.35, "thirds": False},
    "medium": {"pts": ("hips", "head_top"), "lens": 35, "pitch": 5, "margin": 0.17, "thirds": True},
    "close_up": {"pts": ("chest", "head_top"), "lens": 45, "pitch": 3, "margin": 0.22, "thirds": True},
    "extreme_close_up": {"pts": ("mouth", "head_top", "cheek_l", "cheek_r"), "lens": 70, "pitch": 0, "margin": 0.22,
                         "thirds": False},
    "two_shot": {"pts": ("hips", "head_top"), "lens": 35, "pitch": 5, "margin": 0.16, "thirds": True, "angle": 35},
    "ots": {"lens": 40},
}
SMOOTH = 0.18  # camera position smoothing (0..1, lower = smoother)
SMOOTH_AIM = 0.6  # aim follows tighter so moving subjects stay framed


def forward(rig):
    h = rig.matrix_world.to_euler().z
    return Vector((math.sin(h), -math.cos(h), 0))


def points(rig):
    mw, pb = rig.matrix_world, rig.pose.bones
    w = lambda v: mw @ v  # noqa: E731
    el, er = w(pb["eye.L"].head), w(pb["eye.R"].head)
    return {"feet": mw.translation.copy(), "hips": w(pb["hips"].head),
            "chest": w(pb["torso"].head.lerp(pb["torso"].tail, 0.8)),
            "head_top": w(pb["head"].tail) + Vector((0, 0, 0.13)), "eyes": (el + er) / 2,  # top incl. hair
            "eye_l": el, "eye_r": er, "mouth": w(pb["mouth"].head),
            "cheek_l": el + (el - er) * 1.3, "cheek_r": er + (er - el) * 1.3,  # head sides
            "brows": (w(pb["brow.L"].head) + w(pb["brow.R"].head)) / 2}


def _ease(t):
    return t * t * (3 - 2 * t)


def _lerp(pair, t):
    return pair[0] + (pair[1] - pair[0]) * _ease(t) if pair else 1.0


def _fov(lens, scene):
    tv = 18.0 / lens
    return tv * scene.render.resolution_x / scene.render.resolution_y, tv


def side_normal(a, b):
    """Normal of the a-b line pointing to the side both face (the 180-degree-rule camera side)."""
    ab = b.matrix_world.translation - a.matrix_world.translation
    n = Vector((-ab.y, ab.x, 0)).normalized()
    return -n if n.dot(forward(a) + forward(b)) < 0 else n


def _direction(subs, spec, angle, pitch, fixed=None):
    if fixed is not None:
        d = Vector((fixed[0], fixed[1], 0)).normalized()
    else:
        d = -forward(subs[0]) if len(subs) == 1 else -side_normal(subs[0], subs[1])
    d = Matrix.Rotation(math.radians(angle), 3, "Z") @ d
    p = math.radians(pitch)
    return (d * math.cos(p) + Vector((0, 0, -math.sin(p)))).normalized()


def _fit(pts, c, d, th, tv, margin):
    right = d.cross(UP).normalized()
    upv = right.cross(d)
    th, tv = th * (1 - margin), tv * (1 - margin)
    D = 0.5
    for p in pts:
        r = p - c
        z = r.dot(d)
        D = max(D, abs(r.dot(right)) / th - z, abs(r.dot(upv)) / tv - z)
    return D, upv


def solve(shot, scene):
    """Raw camera (location, aim, lens) for the current frame."""
    kind, subs = shot["type"], shot["subjects"]
    spec = SHOTS[kind]
    lens = shot.get("lens", spec["lens"])
    if kind == "ots":
        fg, sub = points(subs[0]), points(subs[1])
        u = (fg["eyes"] - sub["eyes"]) * Vector((1, 1, 0))
        u.normalize()
        n = side_normal(subs[0], subs[1]) * shot.get("side", 1)
        cam = fg["eyes"] + u * 0.9 + n * 0.6 + Vector((0, 0, 0.2))
        return cam, sub["eyes"] - Vector((0, 0, 0.18)), lens
    th, tv = _fov(lens, scene)
    pts = [points(r)[k] for r in subs for k in spec["pts"]]
    eyes = sum((points(r)["eyes"] for r in subs), Vector()) / len(subs)
    c = sum(pts, Vector()) / len(pts)
    ang = shot.get("angle", spec.get("angle", 15))
    if "partner" in shot:  # orbit toward the camera side of the conversation line
        n, f = side_normal(subs[0], shot["partner"]), forward(subs[0])
        rot = lambda a: Matrix.Rotation(math.radians(a), 3, "Z") @ f  # noqa: E731
        ang = abs(ang) if rot(abs(ang)).dot(n) >= rot(-abs(ang)).dot(n) else -abs(ang)
    d = _direction(subs, spec, ang, shot.get("pitch", spec["pitch"]), shot.get("dir"))
    for _ in range(2):
        D, upv = _fit(pts, c, d, th, tv, spec["margin"])
        if not spec["thirds"]:
            break
        c = c + upv * ((eyes - c).dot(upv) - D * tv / 3)
    else:
        D, upv = _fit(pts, c, d, th, tv, spec["margin"])  # re-fit after the last thirds shift (headroom)
    D *=shot.get("context", spec.get("context", 1.0))
    return c - d * D, c, lens


def _shake(t_frames, amp, dur, seed):
    if t_frames < 0 or t_frames > dur:
        return 0.0
    t = t_frames / 30.0
    env = math.exp(-t_frames / (dur / 3))
    return math.radians(amp) * env * (math.sin(2 * math.pi * 13 * t + seed) + 0.6 * math.sin(2 * math.pi * 21 * t + 2 * seed))


def _avoid_walls(scene, aim, pos, pad=0.15):
    """Keep the camera in front of room walls: move it to the wall and widen the lens to keep the framing."""
    v = pos - aim
    dist = v.length
    if dist < 0.3:
        return pos, 1.0
    dg = bpy.context.evaluated_depsgraph_get()
    o, k = aim.copy(), 1.0
    for _ in range(4):  # skip non-wall hits (props, characters) along the ray
        hit, loc, _n, _i, ob, _m = scene.ray_cast(dg, o, v.normalized(), distance=dist - (o - aim).length)
        if not hit:
            break
        if "_room" in ob.name:
            d = max(0.4, (loc - aim).length - pad)
            return aim + v.normalized() * d, d / dist
        o = loc + v.normalized() * 0.01
    return pos, k


def build_shot(scene, shot, name):
    """Create a keyed camera for the shot and bind it with a marker at shot start."""
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    scene.collection.objects.link(cam)
    s, e = shot["start"], shot["end"]
    mode = shot.get("mode", "follow")
    loc = aim = None
    prev = None
    for f in range(s, e + 1):
        scene.frame_set(f)
        t = (f - s) / max(1, e - s)
        raw_cam, raw_aim, lens = solve(shot, scene)
        dolly = _lerp(shot.get("dolly"), t)
        if loc is None:
            loc, aim = raw_cam, raw_aim
        elif mode == "static":
            pass
        elif mode == "pan":
            aim = aim.lerp(raw_aim, SMOOTH_AIM)
        else:
            loc, aim = loc.lerp(raw_cam, SMOOTH), aim.lerp(raw_aim, SMOOTH_AIM)
        pos = aim + (loc - aim) * dolly
        pos, wall_k = _avoid_walls(scene, aim, pos)
        cam.location = pos
        q = (aim - pos).to_track_quat("-Z", "Y")
        eul = q.to_euler("XYZ", prev) if prev else q.to_euler("XYZ")
        prev = eul.copy()
        for fr, amp, dur in shot.get("shake", []):
            eul.x += _shake(f - fr, amp, dur, 0.7)
            eul.z += _shake(f - fr, amp, dur, 2.1)
        cam.rotation_euler = eul
        cam.data.lens = lens / _lerp(shot.get("zoom"), t) * wall_k
        dist = (aim - pos).length
        cam.data.clip_start = max(0.05, dist - 3.0) if dist > 4.5 else 0.05
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        cam.data.keyframe_insert("clip_start", frame=f)
    m = scene.timeline_markers.new(name, frame=s)
    m.camera = cam
    return cam


def build_shots(scene, shots, prefix="CAM"):
    shots = sorted(shots, key=lambda x: x["start"])
    cams = [build_shot(scene, sh, f"{prefix}_{i:02d}_{sh['type']}") for i, sh in enumerate(shots)]
    scene.camera = cams[0]
    return cams


def conversation(a, b, lines, start, end, reactions=(), intro=True):
    """Auto shot list. lines: [(speaker_rig, start, end)]; reactions: [(rig, frame)].
    Intro wide + two-shot, then OTS onto the speaker / speaker close-ups, reactions get an
    extreme close-up with a comedic shake. Shots are cut back to back until `end`."""
    shots, t = [], start
    if intro:
        shots += [{"type": "wide", "subjects": [a, b], "start": t, "end": t + 40, "mode": "static",
                   "dolly": (1.15, 0.95)},
                  {"type": "two_shot", "subjects": [a, b], "start": t + 40, "end": t + 85}]
        t += 85
    for i, (spk, ls, le) in enumerate(lines):
        other = b if spk is a else a
        ls = max(ls, t)
        if le - ls < 10:
            continue
        ots = {"type": "ots", "subjects": [other, spk]}
        cu = {"type": "close_up", "subjects": [spk], "partner": other, "angle": 25}
        parts = [(ots, ls, (ls + le) // 2), (cu, (ls + le) // 2, le)] if le - ls > 70 else \
            [(ots if i % 2 == 0 else cu, ls, le)]
        for sh, s, e in parts:
            shots.append({**sh, "start": s, "end": e})
        t = le
    for r, f in reactions:
        shots = [s for s in shots if s["start"] < f]
        shots.append({"type": "extreme_close_up", "subjects": [r], "partner": b if r is a else a,
                      "angle": 20, "start": f, "end": end, "mode": "static",
                      "shake": [(f + 5, 2.5, 16)], "dolly": (1.0, 0.9)})
    shots.sort(key=lambda x: x["start"])
    for x, y in zip(shots, shots[1:]):
        x["end"] = y["start"] - 1
    shots[-1]["end"] = end
    return shots
