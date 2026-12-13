"""Runs inside the Piper venv (config: piper_python). Batch-synthesizes jobs, loading each voice model once.
Usage: python piper_worker.py <jobs.json>   jobs: [{"model": path.onnx, "text", "out", "length", "noise", "noise_w"}]"""
import json
import sys
import wave

import onnxruntime as ort
from piper_tts import PiperVoice, SynthesisConfig

THREADS = 4  # default (all cores) oversubscribes hybrid laptop CPUs: ~20x slower


def load(model):
    v = PiperVoice.load(model)
    o = ort.SessionOptions()
    o.intra_op_num_threads, o.inter_op_num_threads = THREADS, 1
    v.session = ort.InferenceSession(model, sess_options=o, providers=["CPUExecutionProvider"])
    return v


jobs = json.load(open(sys.argv[1], encoding="utf-8"))
voices = {}
for j in jobs:
    v = voices.get(j["model"]) or voices.setdefault(j["model"], load(j["model"]))
    cfg = SynthesisConfig(length_scale=j.get("length", 1.0), noise_scale=j.get("noise", 0.667),
                          noise_w_scale=j.get("noise_w", 0.8))
    with wave.open(j["out"], "wb") as w:
        v.synthesize_wav(j["text"], w, syn_config=cfg)
    print("PIPER", j["out"], flush=True)
