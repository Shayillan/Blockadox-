"""Plain-text storyline -> episode JSON (standalone Python). Used by the studio UI; see STORY_HELP for the syntax."""
import re
from blockadox.powers import MOVES, POWERS, LIMITS

STORY_HELP = """STYLE action intensity=1 bloom=0.3 slow=0.7 freeze=2
CAMERA hero                         place just before the beat
CAMERA pov target=sam               optional target, lens, pitch, angle, shake
TITLE: The Last Slice
MUSIC: bdx_bounce            (or: none)

SCENE kitchen indoor         (environment + optional lighting: day/indoor/night/dramatic/mysterious)
MAX sits chair_l             placement lines before the first beat:
SAM offscreen door             "<NAME> sits <seat>", "<NAME> at <mark/prop>", "<NAME> offscreen [mark]"

MAX (happy): The last slice. All mine.        dialogue; (emotion, tone, gesture, shake) optional
SAM walks to stand2                           walks/runs to <mark/prop/character>
SAM (angry, shake): MAX!
MAX reacts shocked!                           reaction; "!" = camera shake
MAX grabs slice / falls! / jumps / punches / kicks / stands / sits chair_r
SAM laughs 1.3                                looping actions take seconds
SAM looks at MAX
& SAM runs to door                            "&" = at the same time as the previous beat
MAX uses fireball on SAM dur=1.4 color=ff6421 size=1 intensity=1 range=6
& SAM uses shield dur=1.5
MAX uses transform+eyes dur=2
SAM uses speed on -1,0
MAX performs combo
MAX uses strength on box break
Powers: """ + ", ".join(POWERS) + "\nMoves: " + ", ".join(sorted(MOVES)) + "\nPAUSE 0.6"

EMOTIONS = {"neutral", "happy", "angry", "shocked", "sad"}
TONES = {"sarcastic", "laugh", "nervous"}
OUTDOOR = {"street", "park"}
VERBS = {"walks": "walk", "walk": "walk", "runs": "run", "run": "run", "sits": "sit", "sit": "sit",
         "stands": "stand", "stand": "stand", "grabs": "grab", "takes": "grab", "grab": "grab",
         "falls": "fall", "fall": "fall", "jumps": "jump", "jump": "jump", "punches": "punch", "punch": "punch",
         "kicks": "kick", "kick": "kick", "laughs": "laugh", "laugh": "laugh", "cries": "cry", "cry": "cry",
         "gestures": "gesture", "waves": "gesture", "gesture": "gesture", "looks": "face", "faces": "face",
         "turns": "face", "reacts": "react", "react": "react", "gets": "get_up", "talks": "talk"}
LOOP_DUR = {"laugh": 1.2, "cry": 1.5, "talk": 1.5, "idle": 1.0}


class StoryError(ValueError):
    pass


def _target(word, names):
    w = word.strip().rstrip(".!")
    return w.lower() if w.lower() in names else w


def parse(text, characters=None):
    """-> episode dict. characters: optional list of allowed character names (lower-case)."""
    ep = {"title": "Untitled", "characters": {}, "scenes": [], "audio": {"music": "bdx_bounce"}}
    pending=None
    scene, names, errors = None, set(characters or []), []
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        try:
            up = line.upper()
            if up.startswith(("STYLE ","CAMERA ")):
                words=line.lower().split()
                style=words[0]=="style"
                opts={("style" if style else "type"):words[1]}
                for pair in words[2:]:
                    key,sep,val=pair.partition("=")
                    if not sep: raise StoryError("use option=value")
                    if key in ("dof","cuts"):opts[key]=val in ("yes","1","true","on")
                    elif key=="subjects":opts[key]=val.split(",")
                    elif key in ("target","mode","shot"):opts[key]=val
                    elif key in ("dir","aim","zoom","dolly"):opts[key]=[float(x) for x in val.split(",")]
                    else:opts[key]=float(val)
                if style:ep["cinema"]=opts
                else:pending=opts
                continue
            if up.startswith("TITLE:"):
                ep["title"] = line[6:].strip()
                continue
            if up.startswith("MUSIC:"):
                m = line[6:].strip()
                ep["audio"]["music"] = None if m.lower() in ("none", "off", "") else m
                continue
            if up.startswith("SCENE"):
                parts = line.split()
                if len(parts) < 2:
                    raise StoryError("SCENE needs an environment, e.g. 'SCENE kitchen'")
                env = parts[1].lower()
                light = parts[2].lower() if len(parts) > 2 else ("day" if env in OUTDOOR else "indoor")
                scene = {"id": f"{env}_{len(ep['scenes']) + 1}", "env": env, "lighting": light,
                         "transition_in": "fade", "transition_out": "fade", "cast": {}, "beats": []}
                ep["scenes"].append(scene)
                continue
            if scene is None:
                raise StoryError("start with a 'SCENE <environment>' line")
            if up.startswith("PAUSE"):
                parts = line.split()
                beat={"pause":float(parts[1]) if len(parts)>1 else .6}
                if pending:beat["camera"],pending=pending,None
                scene["beats"].append(beat)
                continue
            beat = _beat(line, scene, names)
            who = beat.get("say") or beat.get("do") or beat.get("react") or beat.get("_place")
            if characters is not None and who not in names:
                raise StoryError(f"'{who}' is not a selected character ({', '.join(sorted(names)) or 'none'})")
            names.add(who)
            ep["characters"].setdefault(who, {"preset": who})
            if "_place" in beat:
                scene["cast"][who] = beat["_spec"]
                continue
            scene["cast"].setdefault(who, {})
            if pending:beat["camera"],pending=pending,None
            scene["beats"].append(beat)
        except (StoryError, ValueError, IndexError) as e:
            errors.append(f"line {no}: {e}  ->  {raw.strip()}")
    if pending:errors.append("CAMERA needs a following beat")
    for sc in ep["scenes"]:  # default spots for characters without a placement line
        free = ["stand", "stand2", "door", "center"]
        for n, c in sc["cast"].items():
            if not c:
                c["at"] = next((f for f in free if f not in [x.get("at") for x in sc["cast"].values()]), "stand")
        if not sc["beats"]:
            errors.append(f"scene '{sc['env']}' has no beats")
    if not ep["scenes"]:
        errors.append("no SCENE found")
    if errors:
        raise StoryError("\n".join(errors))
    return ep


def _mods(s):
    out = {}
    for w in [x.strip().lower() for x in s.split(",") if x.strip()]:
        if w in EMOTIONS:
            out["emotion"] = w
        elif w in TONES:
            out["tone"] = w
        elif w == "shake":
            out["shake"] = True
        elif w in VERBS:
            out["action"] = VERBS[w]
        else:
            raise StoryError(f"unknown modifier '{w}'")
    return out


def _beat(line, scene, names):
    with_ = line.startswith("&")
    line = line.lstrip("&").strip()
    m = re.match(r"^([A-Za-z_]+)\s*(\(([^)]*)\))?\s*:\s*(.+)$", line)
    if m:  # dialogue
        b = {"say": m.group(1).lower(), "text": m.group(4).strip()}
        b.update(_mods(m.group(3) or ""))
        if b.get("action") and b["action"] not in ("gesture",):
            b.pop("action")
    else:
        parts = line.split()
        who, verb, rest = parts[0].lower(), (parts[1].lower() if len(parts) > 1 else ""), parts[2:]
        shake = line.endswith("!")
        rest = [r.rstrip("!") for r in rest if r.rstrip("!")]
        verb = verb.rstrip("!")
        if verb in ("uses","performs"):
            if not rest:
                raise StoryError("missing ability or move")
            key="power" if verb=="uses" else "action"
            b={"do":who,key:rest.pop(0).lower()}
            if verb=="performs" and b[key] not in MOVES | {"punch","kick","fall","get_up"}:
                raise StoryError("unknown combat move "+b[key])
            if rest and rest[0].lower()=="on":
                rest.pop(0)
                t=rest.pop(0)
                b["target"]=[float(x) for x in t.split(",")] if "," in t else _target(t,names)
            for token in rest:
                k,_,v=token.partition("=")
                if k in LIMITS: b[k]=float(v)
                elif k=="color": b[k]=v
                elif k=="break": b[k]=True
                elif k=="quiet": b["react_on_hit"]=False
                else: raise StoryError("unknown option "+token)
            if with_: b["with"]=True
            return b
        if not scene["beats"] and verb in ("sits", "at", "offscreen"):  # placement
            spec = {"sit": rest[0]} if verb == "sits" else {"at": rest[0] if rest else "door"}
            if verb == "offscreen":
                spec["offscreen"] = True
            if "facing" in rest:
                spec["face"] = _target(rest[rest.index("facing") + 1], names)
            if verb == "sits" and "." not in spec["sit"]:
                spec["sit"] += ".0"
            return {"_place": who, "_spec": spec}
        act = VERBS.get(verb)
        if act is None:
            raise StoryError(f"unknown action '{verb}' (try: {', '.join(sorted(set(VERBS.values())))})")
        rest = [r for r in rest if r.lower() not in ("to", "at", "the", "up")]
        if act == "react":
            b = {"react": who, "emotion": (rest[0].lower() if rest else "shocked"), "dur": 1.0}
        elif act == "face":
            b = {"do": who, "face": _target(rest[0], names), "dur": 0.5}
        else:
            b = {"do": who, "action": act}
            if act in ("walk", "run"):
                if not rest:
                    raise StoryError(f"'{verb}' needs a destination")
                b["to"] = _target(rest[0], names)
                if len(rest) > 2 and rest[1].lower() == "facing":
                    b["face"] = _target(rest[2], names)
            elif act == "sit":
                b["seat"] = rest[0] + ("" if "." in rest[0] else ".0")
            elif act == "grab":
                b["prop"] = rest[0]
            elif act in LOOP_DUR:
                b["dur"] = float(rest[0]) if rest else LOOP_DUR[act]
        if shake:
            b["shake"] = True
            if b.get("action") == "fall":
                b["shake_at"] = 0.55
    if with_:
        b["with"] = True
    return b
