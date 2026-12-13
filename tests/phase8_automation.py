"""Phase 8 checks (standalone Python, no render): story parser, validator, Piper voices + licences, mix/subs on a
tiny timeline.  Run: python tests/phase8_automation.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blockadox import tools  # noqa: E402
from blockadox.audio import mix, tts  # noqa: E402
from blockadox.sequencing.story import StoryError, parse  # noqa: E402
from blockadox.validate.episode_check import check  # noqa: E402

cast = json.loads((tools.ROOT / "assets" / "characters" / "cast.json").read_text(encoding="utf-8"))
ok = True


def expect(cond, label):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + label)


ep = parse("TITLE: T\nSCENE park\nZOE sits bench\nMAX at stand2\nMAX (happy): Hi!\n& ZOE reacts shocked!\n"
           "MAX falls!\nZOE laughs 1.2\nPAUSE 0.5", ["max", "zoe"])
expect(check(ep, cast) == [], "story -> valid episode")
try:
    parse("SCENE park\nMAX dances", ["max"])
    expect(False, "bad story rejected")
except StoryError as e:
    expect("line 2" in str(e), "bad story rejected with line number")
for f in sorted((tools.ROOT / "episodes").rglob("*.json")):
    expect(check(json.loads(f.read_text(encoding="utf-8")), cast) == [], f"validator accepts {f.name}")
bad = json.loads(json.dumps(ep))
bad["scenes"][0]["beats"][0]["say"] = "sam"
expect(any("not in this scene" in p for p in check(bad, cast)), "validator flags wrong speaker")

expect(tools.piper_ok(), "Piper configured")
models = {v["voice"]["piper"]["model"] for v in cast.values() if "piper" in v.get("voice", {})}
expect(len(models) == 3 and models <= set(tts.LICENSES), "3 distinct Piper voices, all licence-cleared")
lines = [{"text": "Testing one two.", "voice": cast[n]["voice"], "tone": "neutral"} for n in ("max", "sam", "zoe")]
tts.synthesize(lines, tools.output_dir("cache", "tts"))
expect(all(ln["engine"] == "piper" and 0.5 < ln["secs"] < 3 for ln in lines), "Piper synthesis for each character")

out = tools.output_dir("tests", "phase8")
tl = {"frames": 90, "dialogue": [{"speaker": "max", "text": "Testing one two.", "start_frame": 10,
                                  "end_frame": 10 + int(lines[0]["secs"] * 30) + 3, "audio": str(lines[0]["audio"])}],
      "vocals": [], "sfx": [{"name": "boing", "frame": 40, "gain": 1.0}]}
mix.mix(tl, tools.ROOT / "assets" / "audio", out / "mix.wav", music=tools.ROOT / "assets" / "audio" / "music" / "bdx_bounce.wav")
mix.ass(tl, out / "subs.ass", {"max": cast["max"]["subtitle_color"]})
expect((out / "mix.wav").stat().st_size > 100000 and "TESTING ONE" in (out / "subs.ass").read_text(encoding="utf-8"),
       "mix + subtitles")
print("ALL PASS" if ok else "FAILURES")
sys.exit(0 if ok else 1)
