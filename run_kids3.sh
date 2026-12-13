#!/bin/bash
# Fern explains rain: render 6 long shots on LTX-2.5 from the ComfyUI keyframes, assemble, make a phone copy.
# Narration (out/kids3/vo*.wav) is already made; film.py skips finished shots, so a rerun resumes.
set -e
cd "/Volumes/BigBoy/Home2/Local Agency/ltx-2-mlx"
export LTX_MODEL=ltx-2.5-mlx-q4
exec > "../out/kids3_run.log" 2>&1
caffeinate -i uv run --with pillow python ../film.py gen kids3
uv run --with pillow python ../film.py asm kids3
ffmpeg -y -loglevel error -i ../out/kids3/kids3_short.mp4 -vf scale=720:1280:flags=lanczos -c:v libx264 -crf 24 \
  -preset medium -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart ../out/kids3/kids3_short_phone.mp4
echo ALLDONE
