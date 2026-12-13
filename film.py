"""Zack-D-style 3D explainer Short: VO (macOS say) -> LTX shots -> captions -> one mp4.

Run from ltx-2-mlx/:  uv run --with pillow python ../film.py vo|gen|asm <topic>
"""
import importlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")  # cached models; avoids a 600 s hanging connect to huggingface.co

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "topics"))
T = importlib.import_module(sys.argv[2])  # topic module: NAME, VOICE, RATE, STYLE, SHOTS
STYLE, SHOTS = T.STYLE, T.SHOTS
TAG = os.environ.get("LTX_TAG", "")  # e.g. "25" -> out/<topic>25 with its own shots
OUT = ROOT / "out" / (T.NAME + TAG)
OUT.mkdir(parents=True, exist_ok=True)
MAX_TEMPO = 1.15  # narration may be sped up at most 15% to fit its shot; longer lines get a longer shot
MODEL = ROOT / "models" / os.environ.get("LTX_MODEL", "ltx-2.3-mlx-q4")

def sh(*a):
    subprocess.run([str(x) for x in a], check=True)


def dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout)


def vo():
    info = []
    for i, (line, _) in enumerate(SHOTS, 1):
        aiff, wav = OUT / f"vo{i}.aiff", OUT / f"vo{i}.wav"
        sh("say", "-v", T.VOICE, "-r", T.RATE, "-o", aiff, line)
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", aiff, "-ar", "44100", "-ac", "1", wav)
        info.append(dur(wav))
    (OUT / "vo.json").write_text(json.dumps(info))
    print("VO secs:", [round(d, 1) for d in info], "total", round(sum(info), 1))


def frames_for(d):  # LTX needs 8k+1 frames; shot covers the voice line
    if hasattr(T, "FRAMES"):
        return T.FRAMES
    need = d * 24
    return next(f for f in (73, 97, 121, 145) if f >= need)


def gen():
    from ltx_pipelines_mlx.distilled import DistilledPipeline

    durs = json.loads((OUT / "vo.json").read_text())
    pipe = DistilledPipeline(model_dir=str(MODEL), gemma_model_id="mlx-community/gemma-3-12b-it-4bit", low_memory=True)
    pipe.verbose = True
    pipe.generate_audio = False
    for i, ((_, visual), d) in enumerate(zip(SHOTS, durs), 1):
        out = OUT / f"shot{i}.mp4"
        if out.exists() and dur(out) * MAX_TEMPO >= d:
            continue  # resume support; keep shots whose voice line fits (narration may be sped up a little)
        if out.exists():
            (OUT / "old").mkdir(exist_ok=True)
            out.rename(OUT / "old" / f"shot{i}_{int(time.time())}.mp4")
        t = time.time()
        anchor = getattr(T, "ANCHORS", {}).get(i)  # first-frame image keeps characters/style identical (image-to-video)
        if anchor:
            for nf in dict.fromkeys([frames_for(d), 145]):  # ponytail: one fallback size if a long clip runs out of memory
                r = subprocess.run(
                    [sys.executable, "-m", "ltx_pipelines_mlx", "generate", "--distilled", "--model", str(MODEL),
                     "-H", "768", "-W", "448", "-f", str(nf), "--frame-rate", "24", "--no-audio",
                     "--seed", str(getattr(T, "SEEDS", {}).get(i, 200 + i)), "--image", str(ROOT / anchor), "0", "1.0",
                     "-p", f"{visual}. {STYLE}", "-o", str(out)])
                if r.returncode == 0:
                    break
                print(f"SHOT {i} failed at {nf} frames", flush=True)
            else:
                sys.exit(f"shot {i} failed")
            print(f"SHOT {i} (anchored) took {time.time() - t:.0f}s", flush=True)
            continue
        pipe.generate_and_save(
            prompt=f"{visual}. {STYLE}", output_path=str(out), height=768, width=448,
            num_frames=frames_for(d), frame_rate=24, seed=getattr(T, "SEEDS", {}).get(i, 200 + i), images=[], generated_keyframes=0,
        )
        print(f"SHOT {i} took {time.time() - t:.0f}s", flush=True)


def caption_png(text, path):
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf", 78)
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = f"{cur} {w}".strip()
        if d.textlength(t, font=font) > 940:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    y = 1300
    for ln in lines:
        x = (1080 - d.textlength(ln, font=font)) / 2
        d.text((x, y), ln, font=font, fill="white", stroke_width=8, stroke_fill="black")
        y += 100
    img.save(path)


def join_xfade(parts):
    """Crossfade the parts, then mix a soft music pad and a rain bed under the narration."""
    x, n = T.XFADE, len(parts)
    ds = [dur(p) for p in parts]
    total = sum(ds) - (n - 1) * x
    ins = [a for p in parts for a in ("-i", p)]
    f, v, acc = [], "0:v", ds[0]
    for k in range(1, n):
        f.append(f"[{v}][{k}:v]xfade=transition=fade:duration={x}:offset={acc - x:.3f}[v{k}]")
        v, acc = f"v{k}", acc + ds[k] - x
    # ponytail: acrossfade ate ~1 s per join, so lay each part's (silence-padded) narration at its start offset and sum
    for k in range(n):
        ms = int(k * (ds[0] - x) * 1000)
        f.append(f"[{k}:a]adelay={ms}|{ms}[d{k}]")
    f.append("".join(f"[d{k}]" for k in range(n)) + f"amix=inputs={n}:normalize=0:duration=longest[a]")
    r0, r1 = T.RAIN  # rain spans shots r0..r1
    t0, t1 = (r0 - 1) * (ds[0] - x), (r1 - 1) * (ds[0] - x) + ds[0]
    f.append(f"aevalsrc='0.05*sin(2*PI*261.63*t)+0.04*sin(2*PI*329.63*t)+0.04*sin(2*PI*392*t)':d={total:.2f}:s=44100,"
             f"tremolo=f=0.15:d=0.4,lowpass=f=1200,volume=0.35,afade=t=in:d=2,afade=t=out:st={total - 3:.2f}:d=3[mus]")
    f.append(f"anoisesrc=d={t1 - t0:.2f}:c=pink:a=0.5:r=44100,highpass=f=500,lowpass=f=7000,volume=0.18,"
             f"afade=t=in:d=1.5,afade=t=out:st={t1 - t0 - 1.5:.2f}:d=1.5,adelay={int(t0 * 1000)}|{int(t0 * 1000)}[rain]")
    f.append(f"[a]aresample=44100[vo];[vo][mus][rain]amix=inputs=3:normalize=0:duration=first,alimiter=limit=0.9[aout]")
    final = OUT / f"{T.NAME}_short.mp4"
    sh("ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(f),
       "-map", f"[{v}]", "-map", "[aout]", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-r", "24", final)
    print("FINAL", final, round(dur(final), 1), "s")


def asm():
    durs = json.loads((OUT / "vo.json").read_text())
    parts = []
    for i, ((line, _), d) in enumerate(zip(SHOTS, durs), 1):
        png, part = OUT / f"cap{i}.png", OUT / f"part{i}.mp4"
        caption_png(line, png)
        total = dur(OUT / f"shot{i}.mp4")
        lead = int(getattr(T, "LEAD", 0) * 1000)
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", OUT / f"shot{i}.mp4", "-i", png, "-i", OUT / f"vo{i}.wav",
           "-filter_complex",
           f"[0:v]scale=1080:1920:flags=lanczos[v];[v][1:v]overlay[o];"
           f"[2:a]atempo={max(1.0, d / (total - 2 * lead / 1000)):.3f},loudnorm=I=-16:TP=-1.5:LRA=11,"
           f"adelay={lead}|{lead},apad[a]",
           "-map", "[o]", "-map", "[a]", "-t", f"{total}", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-r", "24", part)
        parts.append(part)
    if hasattr(T, "XFADE"):
        return join_xfade(parts)
    lst = OUT / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    sh("ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-i", lst, "-c", "copy", OUT / f"{T.NAME}_short.mp4")
    print("FINAL", OUT / f"{T.NAME}_short.mp4", round(dur(OUT / f"{T.NAME}_short.mp4"), 1), "s")


if __name__ == "__main__":
    {"vo": vo, "gen": gen, "asm": asm}[sys.argv[1]]()
