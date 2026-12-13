"""Episode builder: JSON script -> characters, environments, animation, cameras (runs inside Blender).
See episodes/templates/episode_template.json for the schema. Coordinates in a scene are env-local.

Beats (sequential; "with": true starts together with the previous beat, "delay": s offsets):
  {"say": who, "text": str, "emotion": expr, "action": one-shot first (e.g. gesture), "dur": s}
  {"do": who, "action": walk|run, "to": mark|[x,y]|who, "face": target}
  {"do": who, "action": "sit", "seat": seat_id}   {"do": who, "action": "stand"}
  {"do": who, "action": "grab", "prop": prop_id}   {"do": who, "face": target, "dur": s}
  {"do": who, "action": any library clip (jump, punch, kick, fall, get_up, laugh, cry, shocked, gesture...),
   "dur": s for loops, "emotion": expr, "shake": true, "shake_at": s}
  {"react": who, "emotion": expr, "action": optional clip, "shake": true, "dur": s}
  {"pause": s, "focus": who}
Any beat may carry "camera": {...} to override the automatic shot (see cameras.py keys)."""
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

from blockadox.animation import library, sequencer, combat
from blockadox import powers
from blockadox.camera_light import cameras, lighting, director
from blockadox.environments import environment
from blockadox.sequencing import staging

FPS = 30
GAP = 4            # frames between sequential beats
WPS = 2.7          # speaking rate (words per second) for auto durations
ENV_SPACING = 60
MIN_SHOT = 15
ROOT = Path(__file__).resolve().parent.parent.parent
LEN = {n: d["length"] for n, d in library.ANIMS.items()}
LEN.update({n:d["length"] for n,d in combat.CLIPS.items()})
FILLER = {"stand": "idle", "sit": "sit_idle", "down": "lie_idle"}
STATE_AFTER = {"fall": "down", "get_up": "stand", "sit_down": "sit", "stand_up": "stand"}
# one-shot action -> [(sfx, frame offset)] (offsets match library key poses)
ACTION_SFX = {"fall": [("slip", 3), ("whistle_down", 5), ("thud", 17)], "jump": [("boing", 12), ("thud_soft", 31)],
              "punch": [("whoosh", 8), ("hit", 12)], "kick": [("whoosh", 10), ("kick", 14)],
              "get_up": [("thud_soft", 8)], "land": [("landing", 2)]}
VOCAL_AT = {"fall": 4, "shocked": 3}  # frame offset of the auto reaction vocal
NEEDS_STAND = {"walk", "run", "jump", "land", "punch", "kick", "fall", "gesture", "laugh", "cry", "shocked", "sit", "talk"}


def sec(s):
    return int(round(s * FPS))


class Actor:
    def __init__(self, name, rig):
        self.name, self.rig = name, rig
        self.state, self.pos, self.clips, self.cursor, self.offscreen = "stand", (0, 0), [], 1, False

    def fill(self, until):
        n = until - self.cursor
        if n > 0:
            f = FILLER[self.state]
            self.clips.append((f, {"loops": n / LEN[f]}))
            self.cursor = until

    def add(self, start, name, frames, **opt):
        start = max(start, self.cursor)
        self.fill(start)
        if library.ANIMS.get(name, {}).get("loop") and "move_to" not in opt:
            opt.setdefault("loops", frames / LEN[name])
        self.clips.append((name, opt))
        self.cursor = start + frames
        self.state = STATE_AFTER.get(name, self.state)
        return start


def _heading(src, dst):
    return math.degrees(math.atan2(dst[0] - src[0], -(dst[1] - src[1])))


class Episode:
    def __init__(self, data):
        self.d = data
        self.scn = bpy.context.scene
        cast_lib = json.loads((ROOT / "assets" / "characters" / "cast.json").read_text(encoding="utf-8"))
        self.actors = {}
        for name, c in data["characters"].items():
            colors = {**cast_lib.get(c.get("preset", name), {}).get("colors", {}), **c.get("colors", {})}
            self.actors[name] = Actor(name, staging.add_character(f"EP_{name}", colors or None))
        self.pulses = []
        if any("power" in b or b.get("action") in combat.CLIPS or "target" in b for sc in data["scenes"] for b in sc["beats"]):
            combat.ensure(next(iter(self.actors.values())).rig)
        self.envs, self.origins = {}, {}
        for sc in data["scenes"]:
            n = sc["env"]
            if n in self.envs:
                continue
            spec = environment.load_spec(n)
            ov = data.get("env_overrides", {}).get(n, {})
            spec["props"] = spec.get("props", []) + ov.get("props", [])
            self.origins[n] = (len(self.envs) * ENV_SPACING, 0)
            env = environment.build(spec, origin=self.origins[n])
            for pid in ov.get("hide", []):
                for ob in [env["props"][pid]] + list(env["props"][pid].children):
                    ob.hide_render = ob.hide_viewport = True
            for pid in ov.get("open_doors", []):
                env["doors"][pid].rotation_euler.z = math.radians(80)
            self.envs[n] = env
        self.shots, self.dialogue, self.scenes, self.sfx, self.vocals = [], [], [], [], []

    # ---------- helpers ----------
    def fx(self, name, frame, gain=1.0):
        """Record an SFX cue (mixed later by blockadox.audio.mix)."""
        self.sfx.append({"name": name, "frame": int(round(frame)), "gain": gain})

    def steps(self, act, st, frames):
        every, g = (8, 1.0) if act == "run" else (12, 0.8)
        for i, f in enumerate(range(st + 4, st + frames, every)):
            self.fx("run" if act == "run" else ("step1", "step2")[i % 2], f, g)

    def point(self, env_name, p):
        env, (ox, oy) = self.envs[env_name], self.origins[env_name]
        if isinstance(p, str):
            if p in self.actors:
                return self.actors[p].pos
            if p in env["marks"]:
                return env["marks"][p]
            ob = env["props"][p]
            return (ob.location.x, ob.location.y)
        return (p[0] + ox, p[1] + oy)

    def face_value(self, env_name, f):
        return f if isinstance(f, (int, float)) else self.point(env_name, f)

    def partner(self, a, cast):
        others = [x for x in cast if x is not a and not x.offscreen]
        return min(others, key=lambda o: (Vector(o.pos) - Vector(a.pos)).length) if others else None

    # ---------- scenes ----------
    def build(self):
        t = 1
        for i, sc in enumerate(self.d["scenes"]):
            t = self.scene(i, sc, t) + 1
        if self.pulses:
            from blockadox.animation.effects import bake
            bake(self)
        cams = director.build(self)
        return {"frames": t - 1, "cameras": len(cams)}

    def scene(self, idx, sc, s0):
        en = sc["env"]
        env = self.envs[en]
        cast = [self.actors[n] for n in sc["cast"]]
        cam = env["camera"]
        cam_dir = (cam["target"][0] - cam["loc"][0], cam["target"][1] - cam["loc"][1])
        # placement
        for a in cast:
            c = sc["cast"][a.name]
            a.offscreen = c.get("offscreen", False)
            a.state = "stand"
            if "sit" in c:
                a.pos, h = staging.seat_approach(env["seats"][c["sit"]])
                a.state = "sit"
            else:
                a.pos = self.point(en, c.get("at", "stand"))
                h = None
            a._h = h if h is not None else c.get("heading")
        for a in cast:
            c = sc["cast"][a.name]
            if a._h is None:
                tgt = c.get("face") or (self.partner(a, cast).name if self.partner(a, cast) else None)
                if isinstance(tgt, (int, float)):
                    a._h = tgt
                elif tgt:
                    p = self.point(en, tgt)
                    v = Vector(p) - Vector(a.pos)
                    v = v.normalized() + 0.75 * -Vector(cam_dir).normalized()  # cheat toward camera
                    a._h = math.degrees(math.atan2(v.x, -v.y))
                else:
                    a._h = math.degrees(math.atan2(-cam_dir[0], cam_dir[1]))
            staging.teleport(a.rig, s0, a.pos, a._h)
            a.cursor, a.clips = s0, []
        layers, holds, req = [], [], []
        onscreen = [a for a in cast if not a.offscreen]
        req.append({"start": s0, "kind": "establish", "subs": onscreen})
        cursor = s0 + sec(sc.get("intro", 0.8))
        prev_start, line_i = cursor, 0
        for beat in sc["beats"]:
            start = (prev_start if beat.get("with") else cursor) + sec(beat.get("delay", 0))
            st, end, r = self.beat(beat, en, env, cast, start, layers, holds, line_i)
            if "say" in beat:
                line_i += 1
            if r:
                r.update(start=st, beat=beat, cam=beat.get("camera"), with_=beat.get("with", False), state=r["subj"].state)
                req.append(r)
            prev_start = st
            cursor = max(cursor, end + GAP)
        s1 = cursor + sec(sc.get("tail", 0.6))
        for a in cast:
            a.fill(s1)
            sequencer.sequence(a.rig, a.clips, start=s0)
        for rig, name, a, b in layers:
            if isinstance(name, str) and name.startswith("expr_"):
                sequencer.layer_expression(rig, name[5:], a, b)
        for rig, name, a, b in layers:
            if isinstance(name, tuple):
                sequencer.layer_mouth(rig, name[1], a, name[2])
            elif not name.startswith("expr_"):
                sequencer.layer_clip(rig, name, a, b)
        for prop, rig, f in holds:
            staging.hold(prop, rig, f)
        self.shots += director.cuts(self, req, s1, cam_dir)
        if sc.get("transition_in", "cut") != "cut" and idx:
            self.fx("whoosh", s0, 0.8)
        center = sum((Vector(a.pos) for a in cast), Vector((0, 0))) / len(cast)
        self.scenes.append({"id": sc.get("id", f"scene_{idx + 1}"), "env": en, "start": s0, "end": s1,
                            "lighting": sc.get("lighting", "indoor"), "center": tuple(center),
                            "transition_in": sc.get("transition_in", "cut"),
                            "transition_out": sc.get("transition_out", "cut")})
        return s1

    def beat(self, b, en, env, cast, start, layers, holds, line_i):
        if "pause" in b:
            focus = self.actors.get(b.get("focus")) or cast[0]
            return start, start + sec(b["pause"]), {"kind": "pause", "subj": focus, "partner": self.partner(focus, cast)}
        if "say" in b:
            a = self.actors[b["say"]]
            a.offscreen = False
            words = len(b["text"].split())
            dur = sec(b.get("dur") or max(1.0, 0.35 + words / WPS))
            st = max(start, a.cursor)
            if a.state == "stand":
                act = b.get("action")
                st = a.add(st, act, LEN[act]) if act else st
                rest = dur - (LEN[act] if act else 0)
                if rest > 0:
                    a.add(st + (LEN[act] if act else 0), "talk", rest)
            emo = b.get("emotion", "neutral")
            if emo != "neutral":
                layers.append((a.rig, f"expr_{emo}", st, st + dur))
            if b.get("mouth"):
                layers.append((a.rig, ("mouth", b["mouth"], f"line{len(self.dialogue)}"), st, st + dur))
            else:
                layers.append((a.rig, "talk_face", st, st + dur))
            if b.get("shake"):
                self.fx("boom", st + 4, 0.7)
            for name, at in b.get("sfx", []):
                self.fx(name, st + sec(at))
            self.dialogue.append({"speaker": a.name, "text": b["text"], "emotion": emo,
                                  "start_frame": st, "end_frame": st + (len(b.get("mouth", [])) or dur), "audio": b.get("audio")})
            return st, st + dur, {"kind": "say", "subj": a, "partner": self.partner(a, cast), "emotion": emo,
                                  "line": line_i, "shake": b.get("shake")}
        who = b.get("do") or b.get("react")
        a = self.actors[who]
        act = b.get("action")
        if "power" in b:
            act = powers.POWERS[powers.names(b)[0]][0]
        a.offscreen = False
        st = max(start, a.cursor)
        if (act in NEEDS_STAND or act in combat.CLIPS) and a.state == "sit":
            st = a.add(st, "stand_up", LEN["stand_up"]) + LEN["stand_up"]
        if act and act != "get_up" and act != "fall" and a.state == "down":
            st = a.add(st, "get_up", LEN["get_up"]) + LEN["get_up"]
        kind = "react" if "react" in b else "action"
        if "power" in b or act in combat.CLIPS or (act in ("punch","kick") and "target" in b):
            from blockadox.animation.effects import schedule
            st,end,other=schedule(self,b,en,a,act,st)
            if other and other in cast:
                kind="duel"
            else:
                kind="power"
        elif act in ("walk", "run"):
            dest = self.point(en, b["to"])
            frames = round(max((Vector(dest) - Vector(a.pos)).length / sequencer.STRIDE[act], 0.25) * LEN[act])
            st = a.add(st, act, frames, move_to=dest)
            self.steps(act, st, frames)
            a.pos, end, kind = dest, st + frames, "move"
            if "face" in b:
                a.add(end, "idle", 9, face=self.face_value(en, b["face"]))
                end += 9
        elif act == "sit":
            pos, h = staging.seat_approach(env["seats"][b["seat"]])
            d = (Vector(pos) - Vector(a.pos)).length
            wf = round(max(d / sequencer.STRIDE["walk"], 0.25) * LEN["walk"]) if d > 0.05 else 0
            if wf:
                st = a.add(st, "walk", wf, move_to=pos)
                self.steps("walk", st, wf)
            a.add(st + wf, "sit_down", LEN["sit_down"], face=h)
            self.fx("thud_soft", st + wf + 20, 0.6)
            a.pos, end = pos, st + wf + LEN["sit_down"]
        elif act == "stand":
            st = a.add(st, "stand_up", LEN["stand_up"])
            end = st + LEN["stand_up"]
        elif act == "grab":
            if a.state == "stand":
                st = a.add(st, "gesture", LEN["gesture"])
                end = st + LEN["gesture"]
            else:
                end = st + sec(0.6)
            holds.append((env["props"][b["prop"]], a.rig, st + 8))
            self.fx("pop", st + 8)
        elif act:
            frames = sec(b["dur"]) if library.ANIMS[act].get("loop") else LEN[act]
            opt = {"face": self.face_value(en, b["face"])} if "face" in b else {}
            st = a.add(st, act, frames, **opt)
            end = st + frames
            for name, off in ACTION_SFX.get(act, ()):
                self.fx(name, st + off)
        elif "face" in b and a.state == "stand":
            frames = sec(b.get("dur", 0.5))
            st = a.add(st, "idle", frames, face=self.face_value(en, b["face"]))
            end = st + frames
        else:
            end = st + sec(b.get("dur", 1.2))
        if b.get("emotion"):
            layers.append((a.rig, f"expr_{b['emotion']}", st, end))
        if kind == "react" and (b.get("shake") or b.get("emotion") in ("shocked", "angry")):
            self.fx("boom" if b.get("shake") else "sting", st + 3, 0.8)
        elif b.get("shake"):
            self.fx("boom", st + sec(b.get("shake_at", 0.15)), 0.7)
        for name, at in b.get("sfx", []):
            self.fx(name, st + sec(at))
        if b.get("vocal_audio"):
            vs = st + VOCAL_AT.get(act, 2)
            layers.append((a.rig, ("mouth", b["vocal_mouth"], f"vocal{len(self.vocals)}"), vs, None))
            self.vocals.append({"speaker": a.name, "text": b.get("vocal"), "audio": b["vocal_audio"],
                                "start_frame": vs, "end_frame": vs + len(b["vocal_mouth"]), "gain": 0.85})
        return st, end, {"kind": kind, "subj": a, "partner": other if kind=="duel" else self.partner(a, cast), "act": act,
                         "shake": b.get("shake"), "shake_at": sec(b.get("shake_at", 0.15))}

    # ---------- automatic camera ----------
    def plan_shots(self, req, end, cam_dir):
        specs = []
        for r in req:
            if r.get("with_") and specs and not r.get("cam"):
                s = specs[-1]
                if r["subj"].rig not in s["subjects"]:
                    s["subjects"] = s["subjects"][:1] + [r["subj"].rig]
                    if s["type"] in ("medium", "close_up", "extreme_close_up"):
                        s["type"] = "two_shot"
                continue
            s = self.shot_for(r, cam_dir)
            if r.get("cam"):
                s.update({k: ([self.actors[x].rig for x in v] if k == "subjects" else v) for k, v in r["cam"].items()})
            s["start"] = r["start"]
            if specs and s["start"] - specs[-1]["start"] < MIN_SHOT:
                continue
            if specs and {k: v for k, v in s.items() if k != "start"} == \
                    {k: v for k, v in specs[-1].items() if k not in ("start", "end")}:
                continue
            specs.append(s)
        for x, y in zip(specs, specs[1:]):
            x["end"] = y["start"] - 1
        specs[-1]["end"] = end
        return specs

    def shot_for(self, r, cam_dir):
        k = r["kind"]
        if k == "establish":
            return {"type": "wide", "subjects": [a.rig for a in r["subs"]], "mode": "static", "dir": cam_dir,
                    "context": 1.6, "dolly": (1.1, 0.92), "pitch": 12}
        a, p = r["subj"], r.get("partner")
        down = {"pitch": 50, "context": 1.25} if r.get("state") == "down" else {}
        if k in ("duel","power"):
            return {"type":"wide","subjects":[a.rig,p.rig] if k=="duel" else [a.rig],
                    "mode":"follow","dir":cam_dir,"angle":0,"pitch":9,"context":1.22}
        if k == "say":
            if r["emotion"] in ("angry", "shocked") or r.get("shake"):
                s = {"type": "close_up", "subjects": [a.rig], "mode": "static"}
                if r.get("shake"):
                    s["shake"] = [(r["start"] + 4, 2.0, 14)]
            elif p:
                s = [{"type": "ots", "subjects": [p.rig, a.rig]},
                     {"type": "close_up", "subjects": [a.rig]},
                     {"type": "two_shot", "subjects": [a.rig, p.rig]}][r["line"] % 3]
            else:
                s = {"type": ["medium", "close_up"][r["line"] % 2], "subjects": [a.rig]}
        elif k == "move":
            s = {"type": "medium", "subjects": [a.rig], "mode": "follow", "dir": cam_dir, "angle": 20,
                 "dolly": (1.3, 1.3)}
        elif k == "react":
            s = {"type": "extreme_close_up", "subjects": [a.rig], "mode": "static", "dolly": (1.08, 1.0)}
            if r.get("shake"):
                s["shake"] = [(r["start"] + 4, 2.5, 16)]
        elif k == "pause":
            s = {"type": "two_shot", "subjects": [a.rig, p.rig], "mode": "static"} if p else \
                {"type": "close_up", "subjects": [a.rig], "mode": "static"}
        else:
            big = r.get("act") in ("fall", "jump", "kick", "get_up")
            s = {"type": "wide" if big else "medium", "subjects": [a.rig], "mode": "static",
                 "dir": cam_dir if big else None, "context": 1.1}
            if s["dir"] is None:
                del s["dir"]
            if r.get("shake"):
                s["shake"] = [(r["start"] + r["shake_at"], 2.0, 14)]
        if p and s["type"] in ("close_up", "extreme_close_up", "medium") and "dir" not in s:
            s["partner"] = p.rig
        s.update(down if s["type"] != "ots" else {})
        if down and s["type"] == "extreme_close_up":
            s["type"] = "close_up"
        return s

    # ---------- outputs ----------
    def timeline(self, title):
        f2s = lambda f: round((f - 1) / FPS, 3)  # noqa: E731
        return {"title": title, "fps": FPS, "frames": self.scenes[-1]["end"],
                "duration_s": f2s(self.scenes[-1]["end"] + 1),
                "coverage": self.coverage, "powers": [p["cue"] for p in self.pulses],
                "scenes": [{**s, "start_s": f2s(s["start"]), "end_s": f2s(s["end"] + 1)} for s in self.scenes],
                "dialogue": [{**d, "start_s": f2s(d["start_frame"]), "end_s": f2s(d["end_frame"])} for d in self.dialogue],
                "vocals": self.vocals, "sfx": sorted(self.sfx, key=lambda e: e["frame"])}


def srt(timeline):
    def ts(s):
        ms = int(round(s * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{i}\n{ts(d['start_s'])} --> {ts(d['end_s'])}\n{d['speaker'].upper()}: {d['text']}\n"
                     for i, d in enumerate(timeline["dialogue"], 1))
