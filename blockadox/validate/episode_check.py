"""Pre-flight check of an episode JSON (standalone Python, no Blender): readable errors before any render."""
import json
from blockadox import powers, cinema
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# keep in sync with animation/library.ANIMS (+ episode verbs) and characters/controls.EXPRESSIONS
ACTIONS = {"idle", "walk", "run", "jump", "land", "talk", "gesture", "punch", "kick", "fall", "get_up", "laugh",
           "cry", "shocked", "sit", "stand", "grab"}
LOOPING = {"idle", "talk", "laugh", "cry"}
EMOTIONS = {"neutral", "happy", "angry", "shocked", "sad"}
TONES = EMOTIONS | {"sarcastic", "laugh", "nervous"}
LIGHTING = {"day", "indoor", "night", "dramatic", "mysterious"}
SFX = {"step1", "step2", "thud", "thud_soft", "boom", "whoosh", "boing", "pop", "slip", "whistle_down", "hit", "sting"}


ACTIONS.update(powers.MOVES)
SFX.update(powers.SOUNDS)
SFX.update("school_bell door_open door_close run landing kick object page switch".split())

def env_names(env, overrides=None):
    """Marks, prop ids and seat prefixes of an environment spec (mirrors environment.build id rules)."""
    spec = json.loads((ROOT / "assets" / "environments" / f"{env}.json").read_text(encoding="utf-8"))
    props = spec.get("props", []) + (overrides or {}).get("props", [])
    ids = {p.get("id") or f"{p['prop']}_{i}" for i, p in enumerate(props)}
    ids.update(p["id"] for p in spec.get("details", []) if "id" in p)
    return set(spec.get("marks", {})), ids


def check(data, cast):
    """Return a list of human-readable problems (empty = OK)."""
    err = []
    if not isinstance(data.get("scenes"), list) or not data["scenes"]:
        return ["The episode needs at least one scene."]
    chars = data.get("characters") or {}
    if not chars:
        err.append("No characters defined.")
    for n, c in chars.items():
        if c.get("preset", n) not in cast:
            err.append(f"Character '{n}': unknown preset '{c.get('preset', n)}' (available: {', '.join(cast)}).")
    envs = sorted(p.stem for p in (ROOT / "assets" / "environments").glob("*.json"))
    for si, sc in enumerate(data["scenes"], 1):
        where = f"Scene {si} ({sc.get('id', sc.get('env'))})"
        env = sc.get("env")
        if env not in envs:
            err.append(f"{where}: unknown environment '{env}' (available: {', '.join(envs)}).")
            continue
        if sc.get("lighting", "indoor") not in LIGHTING:
            err.append(f"{where}: unknown lighting '{sc['lighting']}' (use {', '.join(sorted(LIGHTING))}).")
        marks, ids = env_names(env, data.get("env_overrides", {}).get(env))
        who = set(sc.get("cast", {}))
        targets = marks | ids | who

        def place_ok(p, what):
            if isinstance(p, str) and p not in targets:
                err.append(f"{what}: unknown place '{p}' (marks: {', '.join(sorted(marks))}; "
                           f"characters: {', '.join(sorted(who))}; props: {', '.join(sorted(ids))}).")

        def seat_ok(s, what):
            if not isinstance(s, str) or s.split(".")[0] not in ids:
                err.append(f"{what}: unknown seat '{s}' (props here: {', '.join(sorted(ids))}).")

        for n, c in sc.get("cast", {}).items():
            if n not in chars:
                err.append(f"{where}: '{n}' is in the scene but not in the episode characters.")
            if "sit" in c:
                seat_ok(c["sit"], f"{where}, {n}")
            place_ok(c.get("at", "stand"), f"{where}, {n}")
        for bi, b in enumerate(sc.get("beats", []), 1):
            w = f"{where}, beat {bi}"
            kinds = [k for k in ("say", "do", "react", "pause") if k in b]
            if len(kinds) != 1:
                err.append(f"{w}: needs exactly one of say/do/react/pause.")
                continue
            k = kinds[0]
            if k == "pause":
                continue
            if b[k] not in who:
                err.append(f"{w}: '{b[k]}' is not in this scene's cast ({', '.join(sorted(who))}).")
            if b.get("emotion", "neutral") not in EMOTIONS:
                err.append(f"{w}: unknown emotion '{b['emotion']}' (use {', '.join(sorted(EMOTIONS))}).")
            if b.get("tone", "neutral") not in TONES:
                err.append(f"{w}: unknown tone '{b['tone']}' (use {', '.join(sorted(TONES))}).")
            if k == "say" and not str(b.get("text", "")).strip():
                err.append(f"{w}: empty dialogue line.")
            if "power" in b:
                err.extend(f"{w}: {msg}" for msg in powers.errors(b))
                place_ok(b.get("target"),w)
                if b.get("break") and (not isinstance(b.get("target"),str) or b["target"] not in ids):
                    err.append(f"{w}: break needs a prop id")
            elif b.get("action") in powers.MOVES | {"punch","kick"}:
                for opt in ("color","intensity","size","range","break"):
                    if opt in b:
                        err.append(f"{w}: {opt} requires a power beat")
                place_ok(b.get("target"),w)
                if "dur" in b and (type(b["dur"]) not in (float,int) or not .5<=b["dur"]<=12):
                    err.append(f"{w}: combat duration must be 0.5 to 12 seconds")
                if "target" in b and not isinstance(b["target"],str):
                    err.append(f"{w}: combat requires a named target")
            act = b.get("action")
            if act and act not in ACTIONS:
                err.append(f"{w}: unknown action '{act}' (available: {', '.join(sorted(ACTIONS))}).")
            if act in ("walk", "run"):
                if "to" not in b:
                    err.append(f"{w}: '{act}' needs a destination ('to').")
                else:
                    place_ok(b["to"], w)
            if act == "sit":
                seat_ok(b.get("seat"), w)
            if act == "grab" and b.get("prop") not in ids:
                err.append(f"{w}: grab needs a prop of this environment (have: {', '.join(sorted(ids))}).")
            if act in LOOPING and "dur" not in b and k != "say":
                err.append(f"{w}: looping action '{act}' needs 'dur' (seconds).")
            if "face" in b:
                place_ok(b["face"], w)
            for name, _at in b.get("sfx", []):
                if name not in SFX:
                    err.append(f"{w}: unknown sound '{name}' (available: {', '.join(sorted(SFX))}).")
    return err + cinema.check(data)
