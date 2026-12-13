"""Reusable runners for Blender (headless) and FFmpeg. Stdlib only; runs under standalone Python."""
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_CFG = json.loads((ROOT / "config" / "paths.json").read_text())

BLENDER = _CFG["blender"]
FFMPEG = _CFG["ffmpeg"]
FFPROBE = _CFG["ffprobe"]
OUTPUT_ROOT = Path(os.environ.get("BDX_OUTPUT",_CFG["output_root"]))
PIPER_PY = _CFG.get("piper_python")  # optional offline neural TTS (isolated venv)
PIPER_VOICES = Path(_CFG.get("piper_voices", ""))


def piper_ok():
    return bool(PIPER_PY) and Path(PIPER_PY).exists() and PIPER_VOICES.is_dir()


def output_dir(*parts):
    """Return (and create) a folder under the output root (outside OneDrive)."""
    d = OUTPUT_ROOT.joinpath(*parts)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _run(cmd, label):
    t = time.perf_counter()
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    dt = time.perf_counter() - t
    if p.returncode != 0:
        raise RuntimeError(f"{label} failed ({p.returncode}):\n{p.stdout[-2000:]}\n{p.stderr[-2000:]}")
    return p, dt


def blender(script, args=(), blend=None, factory=True):
    """Run a bpy script headless. Extra args are passed after '--'. Returns (proc, seconds)."""
    cmd = [BLENDER, "-b"]
    if factory:
        cmd.append("--factory-startup")
    if blend:
        cmd.append(blend)
    cmd += ["--python-exit-code", "1", "--python", script, "--", *args]
    return _run(cmd, "Blender")


def ffmpeg(args):
    """Run FFmpeg with given args (overwrite enabled). Returns (proc, seconds)."""
    return _run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *args], "FFmpeg")


def probe(path):
    """Return ffprobe stream/format info as dict."""
    p, _ = _run([FFPROBE, "-v", "error", "-show_entries",
                 "format=duration:stream=codec_name,width,height,r_frame_rate,pix_fmt,nb_frames",
                 "-of", "json", path], "ffprobe")
    return json.loads(p.stdout)


def decode_check(path):
    """Fully decode the file; returns True if no decode errors."""
    p = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-f", "null", "-"],
                       capture_output=True, text=True)
    return p.returncode == 0 and not p.stderr.strip(), p.stderr.strip()
