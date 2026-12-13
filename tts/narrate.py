"""Narrate a topic's lines with Qwen3-TTS VoiceDesign -> out/<topic><tag>/vo<i>.wav + vo.json (replaces film.py's `vo`).

Run from tts/:  .venv/bin/python narrate.py kids 25
"""
import importlib
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")  # models pre-downloaded; IPv6 route to HF hangs
import mlx.core as mx
import numpy as np
import soundfile as sf
from mlx_audio.tts.utils import load_model

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "topics"))
topic = importlib.import_module(sys.argv[1])
out = ROOT / "out" / (topic.NAME + (sys.argv[2] if len(sys.argv) > 2 else ""))
out.mkdir(parents=True, exist_ok=True)

STORYTELLER = "A warm, gentle, friendly female storyteller voice for young children, slow and cheerful."
model = load_model("mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16")
durs = []
for i, (line, _) in enumerate(topic.SHOTS, 1):
    mx.random.seed(42)  # same seed per line keeps the timbre as steady as sampling allows
    res = list(model.generate_voice_design(text=line, language="English", instruct=STORYTELLER))
    audio = np.concatenate([np.array(r.audio, dtype=np.float32).reshape(-1) for r in res])
    sr = res[0].sample_rate
    sf.write(out / f"vo{i}.wav", audio, sr)
    durs.append(len(audio) / sr)
    print(f"line {i}: {durs[-1]:.1f}s", flush=True)
(out / "vo.json").write_text(json.dumps(durs))
print("total", round(sum(durs), 1), "s")
