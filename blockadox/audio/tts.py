"""Offline TTS (Windows OneCore voices via WinRT + SSML prosody), silence trim, lip-sync envelope.
Runs under standalone Python. Voices/pitch/rate per character come from assets/characters/cast.json."""
import hashlib
import json
import math
import subprocess
import wave
from array import array
from pathlib import Path
from xml.sax.saxutils import escape

from blockadox import tools

PS1 = Path(__file__).with_name("tts_winrt.ps1")
# Piper voices cleared for commercial use (per-voice MODEL_CARD, checked 2026-12-12). Add new voices only after checking.
LICENSES = {
    "en_US-joe-medium": "Piper voice, dataset CC0 (OHF-Voice/voice-datasets) - commercial use OK, no attribution required",
    "en_US-norman-medium": "Piper voice, LibriVox public domain - commercial use OK",
    "en_US-kristin-medium": "Piper voice, LibriVox public domain - commercial use OK",
    "en_US-john-medium": "Piper voice, LibriVox public domain - commercial use OK",
}
FPS = 30
# emotion/tone -> (pitch %, rate x, volume)
PROSODY = {
    "neutral": (0, 1.0, "medium"), "happy": (10, 1.06, "loud"), "angry": (-6, 1.12, "x-loud"),
    "shocked": (22, 1.15, "loud"), "sad": (-12, 0.85, "soft"), "sarcastic": (-10, 0.8, "medium"),
    "laugh": (18, 1.0, "loud"), "nervous": (8, 1.2, "medium"),
}


def ssml(text, voice_cfg, tone):
    p, r, v = PROSODY.get(tone, PROSODY["neutral"])
    pitch = p + voice_cfg.get("pitch", 0)
    rate = r * voice_cfg.get("rate", 1.0)
    return ('<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">'
            f'<prosody pitch="{pitch:+d}%" rate="{rate:.2f}" volume="{v}">{escape(text)}</prosody></speak>')


def envelope(path):
    """Per-video-frame mouth openness 0..1 from speech amplitude (fast open, softer close)."""
    with wave.open(str(path), "rb") as w:
        sr, data = w.getframerate(), array("h", w.readframes(w.getnframes()))
    n = sr // FPS
    rms = [math.sqrt(sum(s * s for s in data[i:i + n]) / max(1, len(data[i:i + n]))) for i in range(0, len(data), n)]
    ref = sorted(rms)[int(len(rms) * 0.95)] if rms else 1
    out, prev = [], 0.0
    for r in rms:
        v = max(0.0, min(1.0, (r / max(ref, 1) - 0.08) / 0.92)) ** 0.7
        prev = v if v > prev else prev * 0.55 + v * 0.45
        out.append(round(prev, 3))
    return out


def _piper_job(text, vc, tone):
    """Piper has no SSML: emotion = speaking rate (length_scale), expressiveness (noise), pitch/gain post-FX."""
    p, r, v = PROSODY.get(tone, PROSODY["neutral"])
    emo = tone not in ("neutral", "sarcastic")
    job = {"model": str(tools.PIPER_VOICES / f"{vc['model']}.onnx"), "text": text,
           "length": round(1 / (r * vc.get("rate", 1.0)), 3),
           "noise": 0.8 if emo else 0.6, "noise_w": 0.95 if emo else 0.75}
    pitch = 1 + (p * 0.5 + vc.get("pitch", 0)) / 100
    gain = {"soft": -3, "medium": 0, "loud": 2, "x-loud": 4}[v]
    return job, f"rubberband=pitch={pitch:.3f}:formant=preserved,volume={gain}dB,"


def engine_for(voice_cfg, prefer="piper"):
    return "piper" if prefer == "piper" and voice_cfg.get("piper") and tools.piper_ok() else "winrt"


TRIM = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB,areverse,aresample=44100")


def _run_batch(cmd, label):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"{label} TTS failed: {p.stdout[-1500:]} {p.stderr[-1500:]}")


def synthesize(lines, cache, engine="piper"):
    """lines: [{"text", "voice": cast voice cfg, "tone"}] -> adds "audio" (44.1k mono, trimmed), "mouth"
    (per-frame), "secs", "engine". engine "piper" falls back to Windows voices per line if unavailable.
    Cached by content hash."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    win, pip = [], []
    for ln in lines:
        ln["engine"] = eng = engine_for(ln["voice"], engine)
        tone = ln.get("tone", "neutral")
        if eng == "piper":
            job, post = _piper_job(ln["text"], ln["voice"]["piper"], tone)
            key = hashlib.sha1(json.dumps([job, post]).encode()).hexdigest()[:16]
        else:
            x = ssml(ln["text"], ln["voice"], tone)
            job, post = {"voice": ln["voice"]["name"], "ssml": x}, ""
            key = hashlib.sha1((ln["voice"]["name"] + x).encode()).hexdigest()[:16]
        ln["raw"], ln["audio"], ln["_post"] = cache / f"raw_{key}.wav", cache / f"tts_{key}.wav", post
        if not ln["audio"].exists():
            (pip if eng == "piper" else win).append({**job, "out": str(ln["raw"])})
    for jobs, cmd, label in ((win, ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS1)], "Windows"),
                             (pip, [tools.PIPER_PY, "-I", str(PS1.with_name("piper_worker.py"))], "Piper")):
        if jobs:
            jf = cache / f"jobs_{label}.json"
            jf.write_text(json.dumps(jobs), encoding="utf-8")
            _run_batch(cmd + [str(jf)], label)
    for ln in lines:
        if not ln["audio"].exists():
            tools.ffmpeg(["-i", ln["raw"], "-af", ln["_post"] + TRIM, "-ac", "1", "-c:a", "pcm_s16le", ln["audio"]])
            ln["raw"].unlink(missing_ok=True)
        del ln["_post"], ln["raw"]
        ln["mouth"] = envelope(ln["audio"])
        ln["secs"] = len(ln["mouth"]) / FPS
    return lines
