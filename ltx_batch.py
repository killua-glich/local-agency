"""Generate several LTX shots in one process (model objects reused), then concat with ffmpeg.

Run from ltx-2-mlx/: uv run python ../ltx_batch.py
"""
import os
import subprocess
import time
from pathlib import Path

# Models are cached locally; without this, huggingface_hub waits ~600 s on a hanging TCP connect each run.
os.environ.setdefault("HF_HUB_OFFLINE", "1")

from ltx_pipelines_mlx.distilled import DistilledPipeline

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "ltx-2.3-mlx-q4"
OUT = ROOT / "out" / "horror"
OUT.mkdir(parents=True, exist_ok=True)

STYLE = "dark cinematic horror short film, found-footage, desaturated, film grain, handheld, night, suspenseful"
SHOTS = [
    "A young man walks slowly down a dim suburban hallway at night holding a flashlight, the beam trembling on the walls",
    "The flashlight beam sweeps over a bedroom closet door that is slightly open, darkness inside, something pale barely visible in the gap",
    "The closet door suddenly swings open and a pale gaunt face lunges into the flashlight beam, the camera jerks back",
]

pipe = DistilledPipeline(model_dir=str(MODEL), gemma_model_id="mlx-community/gemma-3-12b-it-4bit", low_memory=True)
pipe.verbose = True

clips = []
for i, shot in enumerate(SHOTS):
    t = time.time()
    out = OUT / f"shot{i + 1}.mp4"
    pipe.generate_and_save(
        prompt=f"{shot}. {STYLE}",
        output_path=str(out),
        height=768,
        width=448,
        num_frames=49,
        frame_rate=24,
        seed=100 + i,
        images=[],
        generated_keyframes=0,
    )
    print(f"SHOT {i + 1} took {time.time() - t:.0f}s", flush=True)
    clips.append(out)

listfile = OUT / "list.txt"
listfile.write_text("".join(f"file '{c.name}'\n" for c in clips))
subprocess.run(
    ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", str(listfile), "-c", "copy", str(OUT / "horror.mp4")],
    check=True,
)
print("DONE")
