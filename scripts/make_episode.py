"""Standalone: episode JSON -> voiced, lip-synced, mixed, subtitled MP4 + timeline.json + dialogue.srt/.ass.
Pipeline: validate -> TTS pre-pass (durations + mouth curves) -> Blender build/render (resumable) -> mix -> mux.
Usage: python scripts/make_episode.py episodes/<ep>.json [preview|standard|final] [--open] [--silent]
       [--remix] [--engine kokoro|piper|winrt] [--fresh]
--remix : re-voice/re-mix/re-subtitle over the existing frames (no video render) if line timing still fits.
--fresh : discard cached frames (otherwise an interrupted render resumes where it stopped).
Progress: PROGRESS lines on stdout + <out>/progress.json. Final cuts are copied to <output>/completed/<episode>/."""
import hashlib
import json
import math
import os
import shutil
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blockadox import tools, cinema  # noqa: E402
from blockadox.audio import mix, synth, tts  # noqa: E402
from blockadox.validate.episode_check import check  # noqa: E402

ROOT = tools.ROOT
FONT = "C\\:/Windows/Fonts/arialbd.ttf"
AUDIO_LIB = ROOT / "assets" / "audio"


class BdxError(Exception):
    """A problem with a clear, user-facing explanation."""
# automatic reaction vocals: (beat action, emotion) -> (text, tone)
VOCALS = {("fall", None): ("Whoa, whoa, whoa!", "shocked"), ("laugh", None): ("Ha ha ha ha ha!", "laugh"),
          (None, "shocked"): ("Whoa, what?!", "shocked")}


def voice_prepass(data, cast, engine="kokoro"):
    """Synthesize every line + reaction vocal; set beat dur from the real voice length, attach audio/mouth."""
    voices = {n: cast[c.get("voice", c.get("preset", n))]["voice"] for n, c in data["characters"].items()}
    jobs = []
    for sc in data["scenes"]:
        for b in sc["beats"]:
            if "say" in b:
                jobs.append((b, "say", {"text": b["text"], "voice": voices[b["say"]],
                                        "tone": b.get("tone", b.get("emotion", "neutral"))}))
            elif ("do" in b or "react" in b) and b.get("vocal") is not False:
                act = b.get("action")
                v = VOCALS.get((act, None)) or (VOCALS.get((None, b.get("emotion"))) if "react" in b and not act else None)
                if isinstance(b.get("vocal"), str):
                    v = (b["vocal"], b.get("tone", b.get("emotion", "neutral")))
                if v:
                    jobs.append((b, "vocal", {"text": v[0], "voice": voices[b.get("do") or b.get("react")], "tone": v[1]}))
    from blockadox.audio import local
    for b,kind,ln in jobs:
        who=b.get("say") or b.get("do") or b.get("react")
        c=data["characters"][who]
        ln.update(actor=who,preset=c.get("voice",c.get("preset",who)))
    if engine=="kokoro":
        if local.PY.exists() and (local.HOME/"kokoro-v1.0.onnx").exists() and (local.HOME/"voices-v1.0.bin").exists():
            local.batch([j[2] for j in jobs],data.get("audio",{}))
        else:
            print("Kokoro missing, falling back to Piper or Windows")
            engine="piper"
    if engine!="kokoro":
        tts.synthesize([j[2] for j in jobs], tools.output_dir("cache", "tts"), engine=engine)
    for b, kind, ln in jobs:
        if kind == "say":  # script "dur" acts as a minimum hold (comic timing); voice length wins otherwise
            b["dur"] = round(max(ln["secs"] + 0.15, b.get("dur", 0)), 3)
            b["audio"], b["mouth"] = str(ln["audio"]), ln["mouth"]
        else:
            b["vocal"], b["vocal_audio"], b["vocal_mouth"] = ln["text"], str(ln["audio"]), ln["mouth"]
    return jobs


class Progress:
    """Writes <out>/progress.json (read by the studio UI) and prints PROGRESS lines."""

    def __init__(self, out):
        self.f, self.t0 = out / "progress.json", time.time()

    def __call__(self, stage, pct, msg="", eta=None, **kw):
        d = {"stage": stage, "pct": round(pct, 1), "msg": msg, "eta_s": None if eta is None else round(eta),
             "elapsed_s": round(time.time() - self.t0), **kw}
        self.f.write_text(json.dumps(d), encoding="utf-8")
        e = f" | ETA {int(eta // 60)}m{int(eta % 60):02d}s" if eta else ""
        print(f"PROGRESS {stage:7s} {pct:5.1f}% {msg.splitlines()[0] if msg else ''}{e}", flush=True)


def code_key():
    """Content hash of everything that changes the rendered image (frames are reused only if unchanged)."""
    h = hashlib.sha1()
    files = sorted((ROOT / "blockadox").rglob("*.py")) + [ROOT / "scripts" / "render_episode.py"]
    files += sorted((ROOT / "assets").rglob("*.json")) + [ROOT / "assets" / "animations" / "bdx_anims.blend"]
    for f in files:
        h.update(f.read_bytes())
    return h.hexdigest()


def _frames_done(frames):
    return sum(1 for f in frames.glob("f_*.png") if f.stat().st_size > 0)


def intact(path):
    if not path.exists() or path.stat().st_size<32:return False
    with path.open("rb") as src:
        src.seek(-12,2)
        return src.read()==bytes.fromhex("0000000049454e44ae426082")

def complete(frames,tl):
    return all(intact(frames/f"f_{i:04d}.png") for i in range(1,1+tl.get("source_frames",tl["frames"])))

def render(resolved, out, quality, prog, fresh=False):
    frames, state = out / "frames", out / "render_state.json"
    key = hashlib.sha1((resolved.read_text(encoding="utf-8") + quality + code_key()).encode()).hexdigest()
    old = json.loads(state.read_text()) if state.exists() else {}
    if fresh or old.get("key") != key:
        if frames.exists():
            frames.rename(out / f"previous_{time.time_ns()}")

    frames.mkdir(exist_ok=True)
    for f in frames.glob("f_*.png"):  # drop Blender placeholders of an interrupted run
        if not intact(f):
            f.rename(f.with_suffix(".incomplete."+str(time.time_ns())))
    done0 = _frames_done(frames)
    if done0:
        if old.get("complete") and old.get("key")==key and (out/"timeline.json").exists():
            cached=json.loads((out/"timeline.json").read_text())
            if complete(frames,cached):
                prog("render",100,"frames up to date (cached)")
                return 0.0
        prog("render", 0, f"resuming: {done0} frames kept")
    state.write_text(json.dumps({"key": key, "complete": False}))
    t0, stop = time.time(), threading.Event()

    def watch():
        first = None
        while not stop.wait(2):
            tl = out / "timeline.json"
            if not tl.exists() or tl.stat().st_mtime < t0:
                prog("build", 0, "building scene")
                continue
            info = json.loads(tl.read_text(encoding="utf-8"))
            total = info.get("source_frames",info["frames"])
            done = _frames_done(frames)
            if done > done0 and first is None:
                first = (time.time(), done)
            eta = None
            if first and done > first[1]:
                eta = (total - done) * (time.time() - first[0]) / (done - first[1])
            prog("render", 100 * done / total, f"frame {done}/{total}", eta, done=done, total=total)

    th = threading.Thread(target=watch, daemon=True)
    th.start()
    try:
        _, t = tools.blender(ROOT / "scripts" / "render_episode.py",
                             [resolved, ROOT / "assets" / "animations" / "bdx_anims.blend", out, quality])
    except RuntimeError as e:
        msg = next((l[11:] for l in str(e).splitlines() if l.startswith("BDX_ERROR: ")), None)
        if msg:
            raise BdxError(msg) from None
        raise BdxError(f"Blender stopped unexpectedly after {_frames_done(frames)} frames "
                       f"(e.g. out of GPU memory). Run the same command again to resume.\n{str(e)[-600:]}") from None
    finally:
        stop.set()
        th.join()
    if not complete(frames,json.loads((out/"timeline.json").read_text())):
        raise BdxError("Missing or partial PNG. Resume this job to finish the frame sequence.")
    state.write_text(json.dumps({"key": key, "complete": True, "frames": _frames_done(frames)}))
    return t


def remix(data, cast, out, engine):
    """Re-voice over existing frames: new audio must fit each line's rendered slot (lip-sync keeps old timing)."""
    tl = json.loads((out / "timeline.json").read_text(encoding="utf-8"))
    jobs = voice_prepass(data, cast, engine)
    says = [ln for _, k, ln in jobs if k == "say"]
    vocs = [ln for _, k, ln in jobs if k == "vocal"]
    if len(says) != len(tl["dialogue"]) or len(vocs) != len(tl.get("vocals", [])):
        raise BdxError("Lines were added or removed: a full render is needed (run without --remix).")
    late = []
    for d, ln in list(zip(tl["dialogue"], says)) + list(zip(tl["vocals"], vocs)):
        if math.ceil(ln["secs"] * 30) > d["end_frame"] - d["start_frame"] + 6:
            late.append(f"'{ln['text']}' ({ln['secs']:.1f}s > {(d['end_frame'] - d['start_frame']) / 30:.1f}s)")
        d["audio"], d["text"] = str(ln["audio"]), ln["text"]
        if ln["engine"]=="kokoro":
            d["end_frame"]=d["start_frame"]+len(ln["mouth"])
            d["end_s"]=round((d["end_frame"]-1)/30,3)
    if late:
        raise BdxError("These lines no longer fit their rendered timing; run without --remix: " + "; ".join(late))
    (out / "timeline.json").write_text(json.dumps(tl, indent=1), encoding="utf-8")
    from_tl = {"dialogue": tl["dialogue"]}
    (out / "dialogue.srt").write_text(_srt(from_tl), encoding="utf-8")
    return jobs


def _srt(tl):
    def ts(s):
        ms = int(round(s * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    return "\n".join(f"{i}\n{ts(d['start_s'])} --> {ts(d['end_s'])}\n{d['speaker'].upper()}: {d['text']}\n"
                     for i, d in enumerate(tl["dialogue"], 1))


def encode(args_in, vf, aopt, mp4, quality):
    """GPU (NVENC) H.264 first, libx264 fallback."""
    final = quality in ("standard","final")
    last = None
    for name, v in (("h264_nvenc", ["-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", "19" if final else "24",
                                    "-b:v", "0", "-profile:v", "high"]),
                    ("libx264", ["-c:v", "libx264", "-crf", "17" if final else "20", "-preset", "medium"])):
        try:
            _, t = tools.ffmpeg([*args_in, "-vf", vf, *v, "-r", "30", "-pix_fmt", "yuv420p", *aopt,
                                 "-movflags", "+faststart", mp4])
            return t, name
        except RuntimeError as e:
            last = e
    raise BdxError(f"Video encode failed: {str(last)[-500:]}")


def publish(stem, mp4, out, ep_path, jobs, tl):
    """Copy a finished final cut + sidecars into <output>/completed/<episode>/."""
    parent=tools.output_dir("completed")
    dst=tools.output_dir("completed",".building_"+stem+str(time.time_ns()))
    shutil.copy2(mp4, dst / f"{stem}.mp4")
    for f in ("dialogue.srt", "subs.ass", "timeline.json"):
        if (out / f).exists():
            shutil.copy2(out / f, dst / f)
    shutil.copy2(ep_path, dst / f"{stem}_script.json")
    at = tl["dialogue"][0]["start_s"] + 0.6 if tl["dialogue"] else 2.0
    tools.ffmpeg(["-ss", f"{at:.2f}", "-i", dst / f"{stem}.mp4", "-frames:v", "1", "-q:v", "3", dst / "thumbnail.jpg"])
    voices = sorted({(ln["engine"], ln["voice"]["piper"]["model"] if ln["engine"] == "piper" else ln.get("model",ln["voice"]["name"]))
                     for _, _, ln in jobs})
    lines = [f"{tl['title']} - BLOCKADOX", f"Rendered {time.strftime('%Y-%m-%d %H:%M')}", "", "Voices:"]
    lines += [f"  {m} ({e}): {tts.LICENSES.get(m, 'Kokoro Apache-2.0' if e=='kokoro' else 'Microsoft Windows voice - check Microsoft terms')}" for e, m in voices]
    lines += ["", "Music and ambience by Blockadox. Effects include Kenney CC0 samples. See AUDIO.md."]
    (dst / "CREDITS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    result=parent/stem
    if result.exists(): result=parent/(stem+"_"+str(time.time_ns()))
    dst.rename(result)
    return result


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        print(__doc__)
        return 2
    ep_path = Path(args[0]).resolve()
    quality = next((a for a in args[1:] if a in ("preview", "standard", "final")), "preview")
    engine = args[args.index("--engine") + 1] if "--engine" in args else None
    silent, remixing = "--silent" in args, "--remix" in args
    out = tools.output_dir("episodes", ep_path.stem, quality)
    prog = Progress(out)
    try:
        if not ep_path.exists():
            raise BdxError(f"Episode file not found: {ep_path}")
        try:
            data = json.loads(ep_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise BdxError(f"Episode file is not valid JSON (line {e.lineno}, col {e.colno}): {e.msg}") from None
        cast = json.loads((ROOT / "assets" / "characters" / "cast.json").read_text(encoding="utf-8"))
        problems = check(data, cast)
        if problems:
            raise BdxError("The episode script has problems:\n  - " + "\n  - ".join(problems))
        from blockadox.audio.studio import validate
        validate(data)
        acfg = {"music": None, "music_gain": 0.2, "subtitles": True, "engine": "kokoro", **data.get("audio", {})}
        engine = engine or acfg["engine"]
        if engine == "piper" and not tools.piper_ok():
            print("NOTE: Piper not installed/configured - using Windows voices.")
        t, jobs = 0.0, []
        if remixing:
            if not json.loads((out / "render_state.json").read_text() if (out / "render_state.json").exists()
                              else "{}").get("complete"):
                raise BdxError(f"No complete {quality} render to remix yet; run without --remix first.")
            prog("voice", 0, "re-voicing over existing frames")
            jobs = remix(data, cast, out, engine)
        else:
            if not silent:
                prog("voice", 0, "synthesizing voices")
                jobs = voice_prepass(data, cast, engine)
                prog("voice", 100, f"{len(jobs)} clips ({', '.join(sorted({j[2]['engine'] for j in jobs}))})")
            resolved = out / "episode_resolved.json"
            resolved.write_text(json.dumps(data), encoding="utf-8")
            t = render(resolved, out, quality, prog, fresh="--fresh" in args)
        tl = json.loads((out / "timeline.json").read_text(encoding="utf-8"))
        title = data.get("title", "").upper().replace("'", "").replace(":", "")
        h = 1920 if quality in ("standard","final") else 640
        vf = (f"drawtext=fontfile='{FONT}':text='{title}':fontsize={int(h * 0.055)}:fontcolor=white:"
              f"borderw={max(2, h // 200)}:bordercolor=black:x=(w-tw)/2:y=h*0.1:"
              f"alpha='if(lt(t,1.6),1,max(0,1-(t-1.6)/0.4))':enable='lt(t,2.0)'") if title and not data.get("series") else "null"
        film=cinema.filters(data,tl)
        if film: vf=film+","+vf
        ins, aopt, ta = ["-framerate", "30", "-i", out / "frames" / "f_%04d.png"], ["-an"], 0.0
        if not silent:
            prog("mix", 0, "mixing audio + subtitles")
            from blockadox.audio.studio import master
            ta = master(tl,data,out / "mix.wav")
            ins, aopt = ins + ["-i", out / "mix.wav"], ["-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
            if acfg["subtitles"]:
                colors = {n: cast[c.get("preset", n)].get("subtitle_color", (1, 1, 1))
                          for n, c in data["characters"].items()}
                mix.ass(tl, out / "subs.ass", colors)
                vf += f",subtitles='{mix.ffmpeg_path(out / 'subs.ass')}'"
        mp4 = out / f"{ep_path.stem}_{quality}.mp4"
        try:
            if mp4.exists():
                open(mp4, "ab").close()
        except PermissionError:  # previous cut still open in a player
            mp4 = mp4.with_name(f"{mp4.stem}_{time.strftime('%H%M%S')}.mp4")
            print("NOTE: output locked by a player, writing", mp4.name)
        prog("encode", 0, "encoding video")
        if os.environ.get("BDX_PAUSE") and Path(os.environ["BDX_PAUSE"]).exists():
            raise BdxError("Paused before encoding.")
        te, codec = encode(ins, vf, aopt, mp4, quality)
        info = tools.probe(mp4)
        ok, err = tools.decode_check(mp4)
        if not ok:
            raise BdxError(f"Encoded file failed the decode check: {err}")
        s = info["streams"][0]
        if (s["width"],s["height"],s["r_frame_rate"],int(s["nb_frames"])) != (h*9//16,h,"30/1",tl["frames"]):
            raise BdxError("Encoded resolution or duration mismatch. Check the frame cache and retry.")
        if not silent and not any(x["codec_name"]=="aac" for x in info["streams"]):
            raise BdxError("Missing AAC track. Check the audio mix.")
        print("streams", [x.get("codec_name") for x in info["streams"]], f"codec={codec} mix_s={ta:.1f}")
        print(f"total_blender_s={t:.0f} encode_s={te:.1f} {s['width']}x{s['height']} frames={s.get('nb_frames')} "
              f"duration={float(info['format']['duration']):.1f}s decode_ok={ok}")
        print("mp4", mp4)
        if os.environ.get("BDX_PAUSE") and Path(os.environ["BDX_PAUSE"]).exists():
            raise BdxError("Paused before release.")
        if quality in ("standard","final"):
            dst = publish(ep_path.stem, mp4, out, ep_path, jobs, tl)
            print("completed", dst)
            mp4 = dst / f"{ep_path.stem}.mp4"
        prog("done", 100, "finished", video=str(mp4))
        if "--open" in args:
            os.startfile(mp4)
        return 0
    except BdxError as e:
        prog("error", 0, str(e))
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
