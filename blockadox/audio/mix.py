"""Episode audio mix (FFmpeg graph) + Reels-style ASS subtitles. Runs under standalone Python.
Mix: dialogue/vocal bus + SFX bus + optional music ducked under dialogue (sidechain), loudness -14 LUFS."""
import json
import re
from pathlib import Path

from blockadox import tools

FPS = 30
SFX_GAIN = {"step1": 0.35, "step2": 0.35, "thud": 0.9, "thud_soft": 0.6, "boom": 0.9, "whoosh": 0.45,
            "boing": 0.6, "pop": 0.5, "slip": 0.55, "whistle_down": 0.5, "hit": 0.8, "sting": 0.55}


def f2s(f):
    return max(0.0, (f - 1) / FPS)


def mix(timeline, lib, out_wav, music=None, music_gain=0.22, voice_gain=1.0):
    dur = timeline["frames"] / FPS
    args, graph, idx = ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=44100:cl=mono"], [], 1
    voc = [d for d in timeline["dialogue"] + timeline.get("vocals", []) if d.get("audio")]
    vlabels = []
    for k, d in enumerate(voc):
        args += ["-i", d["audio"]]
        ms = int(f2s(d["start_frame"]) * 1000)
        graph.append(f"[{idx}:a]adelay={ms}:all=1,volume={voice_gain * d.get('gain', 1.0):.2f}[v{k}]")
        vlabels.append(f"[v{k}]")
        idx += 1
    graph.append(f"{''.join(vlabels)}amix=inputs={len(vlabels)}:normalize=0[vox]" if len(vlabels) > 1
                 else f"{vlabels[0]}anull[vox]" if vlabels else "anullsrc=r=44100:cl=mono,atrim=0:0.1[vox]")
    uses = {}
    for e in timeline.get("sfx", []):
        uses.setdefault(e["name"], []).append(e)
    flabels = []
    for name, evs in uses.items():
        args += ["-i", Path(lib) / "sfx" / f"{name}.wav"]
        outs = "".join(f"[{name}{j}]" for j in range(len(evs)))
        graph.append(f"[{idx}:a]asplit={len(evs)}{outs}" if len(evs) > 1 else f"[{idx}:a]anull{outs}")
        for j, e in enumerate(evs):
            g = SFX_GAIN.get(name, 0.6) * e.get("gain", 1.0)
            graph.append(f"[{name}{j}]adelay={int(f2s(e['frame']) * 1000)}:all=1,volume={g:.2f}[f{len(flabels)}]")
            flabels.append(f"[f{len(flabels)}]")
        idx += 1
    mixin = ["[0:a]", "[voxm]"]
    graph.append("[vox]asplit=2[voxm][voxsc]")
    if flabels:
        graph.append(f"{''.join(flabels)}amix=inputs={len(flabels)}:normalize=0[fx]" if len(flabels) > 1
                     else f"{flabels[0]}anull[fx]")
        mixin.append("[fx]")
    if music:
        args += ["-stream_loop", "-1", "-i", music]
        graph.append(f"[{idx}:a]atrim=0:{dur:.3f},volume={music_gain},afade=t=in:d=1,"
                     f"afade=t=out:st={max(0, dur - 1.5):.2f}:d=1.5[mus]")
        graph.append("[mus][voxsc]sidechaincompress=threshold=0.015:ratio=6:attack=15:release=400[duck]")
        mixin.append("[duck]")
    else:
        graph.append("[voxsc]anullsink")
    graph.append(f"{''.join(mixin)}amix=inputs={len(mixin)}:normalize=0:duration=first[aout]")
    raw = Path(out_wav).with_suffix(".raw.wav")
    _, t = tools.ffmpeg(args + ["-filter_complex", ";".join(graph), "-map", "[aout]", "-ac", "2",
                                "-c:a", "pcm_s16le", raw])
    return t + loudness(raw, out_wav)


def loudness(src, dst, target=-14.0, tp=-1.5):
    """Two-pass loudnorm (linear) to the Reels/TikTok target."""
    ln = f"loudnorm=I={target}:TP={tp}:LRA=11"
    p, t1 = tools.ffmpeg(["-loglevel", "info", "-i", src, "-af", ln + ":print_format=json", "-f", "null", "-"])
    m = json.loads(re.findall(r"\{[^{}]*\}", p.stderr)[-1])
    _, t2 = tools.ffmpeg(["-i", src, "-af", f"{ln}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
                          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
                          f"offset={m['target_offset']}:linear=true,aresample=44100",
                          "-c:a", "pcm_s16le", dst])
    Path(src).unlink()
    return t1 + t2


# ---------- subtitles ----------
def _ass_color(rgb):
    r, g, b = (int(v * 255) if v <= 1 else int(v) for v in rgb)
    return f"&H00{b:02X}{g:02X}{r:02X}"


def _ts(s):
    cs = int(round(s * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _chunks(text, max_words=3, max_chars=16):
    out, cur = [], []
    for w in text.split():
        if cur and (len(cur) >= max_words or len(" ".join(cur + [w])) > max_chars or cur[-1][-1] in ".!?"):
            out.append(" ".join(cur))
            cur = []
        cur.append(w)
    return out + ([" ".join(cur)] if cur else [])


def ass(timeline, path, colors=None, font="Arial Black"):
    """Bold, outlined, word-chunked captions in the Reels safe zone (lower-middle), per-speaker colour."""
    colors = colors or {}
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n"
            "ScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Reels,{font},91,&H00FFFFFF,&H000000FF,&H00000000,&H78000000,-1,0,0,0,100,100,2,0,1,9,4,2,"
            "104,176,468,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    ev = []
    for d in timeline["dialogue"]:
        s0, s1 = f2s(d["start_frame"]), f2s(d["end_frame"])
        parts = _chunks(d["text"].upper())
        total = sum(len(p) + 2 for p in parts)
        t = s0
        col = _ass_color(colors.get(d["speaker"], (1, 1, 1)))
        for p in parts:
            e = t + (s1 - s0) * (len(p) + 2) / total
            ev.append(f"Dialogue: 0,{_ts(t)},{_ts(e)},Reels,,0,0,0,,"
                      f"{{\\c{col}\\fscx82\\fscy82\\t(0,90,\\fscx100\\fscy100)}}{p}")
            t = e
    Path(path).write_text(head + "\n".join(ev) + "\n", encoding="utf-8")
    return path


def ffmpeg_path(p):
    """Escape a Windows path for use inside an FFmpeg filter argument."""
    return str(p).replace("\\", "/").replace(":", "\\:")
