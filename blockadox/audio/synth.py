"""Procedural, original (royalty-free) comedic SFX + background music, pure stdlib. 44.1 kHz mono WAV.
`ensure_library(dir)` writes any missing files; deterministic (seeded)."""
import math
import random
import struct
import wave
from pathlib import Path

SR = 44100


def write(path, x, gain=0.9):
    peak = max(1e-9, max(abs(v) for v in x))
    k = gain / peak * 32767
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(struct.pack(f"<{len(x)}h", *(int(max(-32767, min(32767, v * k))) for v in x)))


def _n(d):
    return int(d * SR)


def _noise(d, seed, alpha=0.2):
    rnd, y, out = random.Random(seed), 0.0, []
    for _ in range(_n(d)):
        y += alpha * (rnd.uniform(-1, 1) - y)
        out.append(y)
    return out


def _sweep(d, f0, f1, env_k, vib=0.0, exp=True, harm=(1.0,)):
    out, ph = [], 0.0
    for i in range(_n(d)):
        t = i / SR
        f = f0 * (f1 / f0) ** (t / d) if exp else f0 + (f1 - f0) * t / d
        f *= 1 + vib * math.sin(2 * math.pi * 6 * t)
        ph += 2 * math.pi * f / SR
        out.append(sum(a * math.sin(ph * (k + 1)) for k, a in enumerate(harm)) * math.exp(-env_k * t))
    return out


def _mix(*xs):
    n = max(len(x) for x in xs)
    return [sum(x[i] for x in xs if i < len(x)) for i in range(n)]


def _fade(x, fin=0.005, fout=0.02):
    a, b = _n(fin), _n(fout)
    for i in range(min(a, len(x))):
        x[i] *= i / a
    for i in range(min(b, len(x))):
        x[-1 - i] *= i / b
    return x


def _env(x, k):
    return [v * math.exp(-k * i / SR) for i, v in enumerate(x)]


def step(seed):
    return _fade(_mix(_env(_noise(0.09, seed, 0.12), 45), [0.6 * v for v in _sweep(0.09, 140, 90, 60)]))


def thud(big=1.0):
    d = 0.45 * big
    return _fade(_mix(_sweep(d, 95, 40, 9 / big), _env(_noise(0.05, 7, 0.3), 70)))


def whoosh():
    rnd, y, out, d = random.Random(3), 0.0, [], 0.45
    for i in range(_n(d)):
        t = i / SR
        a = 0.02 + 0.25 * math.sin(math.pi * t / d)
        y += a * (rnd.uniform(-1, 1) - y)
        out.append(y * math.sin(math.pi * t / d) ** 2)
    return out


def boing():
    out, ph = [], 0.0
    for i in range(_n(0.7)):
        t = i / SR
        f = 180 + 120 * math.sin(2 * math.pi * 12 * t) * math.exp(-3 * t)
        ph += 2 * math.pi * f / SR
        out.append((math.sin(ph) + 0.3 * math.sin(2 * ph)) * math.exp(-2.5 * t))
    return _fade(out)


def sting():
    """Dramatic 'dun dun DUNNN' (shock)."""
    harm = (1, 0.5, 0.33, 0.25, 0.2, 0.15)
    notes = [(147, 0.2), (139, 0.2), (110, 1.0)]
    out = []
    for f, d in notes:
        out += _fade(_sweep(d, f, f * 0.995, 2.2 / d, harm=harm), 0.01, 0.05)
    return out


SFX = {
    "step1": lambda: step(11), "step2": lambda: step(23),
    "thud": lambda: thud(1.0), "thud_soft": lambda: [0.5 * v for v in thud(0.6)], "boom": lambda: thud(1.8),
    "whoosh": whoosh, "boing": boing,
    "pop": lambda: _fade(_sweep(0.08, 1000, 250, 30)),
    "slip": lambda: _fade(_sweep(0.25, 350, 1500, 2, vib=0.03)),
    "whistle_down": lambda: _fade(_sweep(0.7, 1400, 250, 1.5, vib=0.04)),
    "hit": lambda: _fade(_mix(_env(_noise(0.2, 5, 0.5), 40), _sweep(0.2, 90, 60, 20))),
    "sting": sting,
}


def power_sound(name):
    # Tonal body, filtered noise transient and a secondary overtone.
    d,f,g,decay,noise,alpha = {
        'power_up':(.62,88,730,.52,.11,.19), 'zap':(.47,1720,68,11,2,.95),
        'warp':(.43,950,82,4,.36,.3), 'smash':(.52,145,33,8,1,.18),
        'frost':(.69,1880,740,5,.49,.64), 'hum':(.8,146,224,2,.1,.1),
        'beam':(.55,630,49,5,.37,.35), 'ignite':(.57,90,195,4,1.6,.22),
        'detonate':(.88,113,29,6,2.6,.12), 'clash':(.28,370,54,18,1.38,.52)
    }[name]
    a=_sweep(d,f,g,decay,vib=.045,harm=(1,.24,.08))
    b=_noise(d,int(f),alpha)
    c=_sweep(d,f*1.51,g*.83,decay*1.25)
    return _fade([x+.26*z+noise*y*math.exp(-decay*i/SR) for i,(x,y,z) in enumerate(zip(a,b,c))],
                 .12 if name in ('power_up','hum') else .005,.09)

from blockadox.powers import SOUNDS
SFX.update({name:lambda n=name:power_sound(n) for name in sorted(SOUNDS)})


def _pluck(f, d, k=5.0, harm=(1, 0.45, 0.2, 0.1)):
    return _fade(_sweep(d, f, f, k, harm=harm), 0.004, 0.03)


def music_bounce():
    """Original light 'bouncy' loop: 120 bpm, C-G-Am-F, arpeggio + bass + hats, 16 s."""
    beat = 0.5
    total = _n(16 * beat * 2)
    out = [0.0] * total
    chords = [(261.6, 329.6, 392.0), (196.0, 246.9, 293.7), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6)]
    bass = [130.8, 98.0, 110.0, 87.3]

    def add(x, at, g):
        s = _n(at)
        for i, v in enumerate(x):
            if s + i < total:
                out[s + i] += g * v
    for bar in range(8):
        c, t0 = bar % 4, bar * 4 * beat
        arp = list(chords[c]) + [chords[c][1] * 2]
        for e in range(8):
            add(_pluck(arp[[0, 1, 2, 3, 2, 1, 2, 3][e]], 0.45, 6), t0 + e * beat / 2, 0.22)
        for b in (0, 2):
            add(_pluck(bass[c], 0.7, 3.5, (1, 0.3)), t0 + b * beat, 0.45)
        for e in range(4):
            add(_env(_noise(0.04, bar * 7 + e, 0.9), 120), t0 + e * beat + beat / 2, 0.08)
    return out


MUSIC = {"bdx_bounce": music_bounce}


def ensure_library(root):
    root = Path(root)
    (root / "sfx").mkdir(parents=True, exist_ok=True)
    (root / "music").mkdir(parents=True, exist_ok=True)
    for name, fn in SFX.items():
        p = root / "sfx" / f"{name}.wav"
        if not p.exists():
            write(p, fn())
    for name, fn in MUSIC.items():
        p = root / "music" / f"{name}.wav"
        if not p.exists():
            write(p, fn(), 0.8)
    return root
