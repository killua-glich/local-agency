"""Same 3 kids-story lines through several local TTS models; writes out/tts_test/<model>.wav (lines joined) + timings."""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")  # models are pre-downloaded; IPv6 route to HF hangs
import mlx.core as mx
import numpy as np
import soundfile as sf
from mlx_audio.tts.utils import load_model

OUT = Path(__file__).resolve().parent.parent / "out" / "tts_test"
OUT.mkdir(parents=True, exist_ok=True)
LINES = [
    "Fern the fox loves sunny days.",
    "Plip, plop! Fern opens her red umbrella.",
    "And look! A big, bright rainbow.",
]
STORYTELLER = "A warm, gentle, friendly female storyteller voice for young children, slow and cheerful."


def audio_of(results):
    r = list(results)
    return np.concatenate([np.array(x.audio, dtype=np.float32).reshape(-1) for x in r]), r[0].sample_rate


def kokoro(m, t):
    return audio_of(m.generate(text=t, voice="af_heart", speed=0.9, lang_code="a"))


def qwen_custom(m, t):
    return audio_of(m.generate_custom_voice(text=t, speaker="Aiden", language="English"))


def qwen_design(m, t):
    return audio_of(m.generate_voice_design(text=t, language="English", instruct=STORYTELLER))


def voxtral(m, t):
    return audio_of(m.generate(text=t, voice="cheerful_female"))


CASES = {
    "kokoro": ("mlx-community/Kokoro-82M-bf16", kokoro),
    "qwen3_custom": ("mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit", qwen_custom),
    "qwen3_design": ("mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16", qwen_design),
    "voxtral": ("mlx-community/Voxtral-4B-TTS-2603-mlx-4bit", voxtral),
}

for name, (repo, fn) in CASES.items():
    if sys.argv[1:] and name not in sys.argv[1:]:
        continue  # optional: run only the named cases
    try:
        t0 = time.time()
        model = load_model(repo)
        load_s = time.time() - t0
        chunks, sr = [], None
        t1 = time.time()
        for line in LINES:
            a, sr = fn(model, line)
            chunks += [a, np.zeros(int(sr * 0.5), dtype=np.float32)]
        gen_s = time.time() - t1
        wav = np.concatenate(chunks)
        sf.write(OUT / f"{name}.wav", wav, sr)
        print(f"{name}: load {load_s:.1f}s, generate {gen_s:.1f}s for {len(wav) / sr:.1f}s audio @ {sr} Hz", flush=True)
        del model
        mx.clear_cache()
    except Exception as e:  # keep going: one broken model shouldn't stop the comparison
        print(f"{name}: FAILED {type(e).__name__}: {str(e)[:150]}", flush=True)
