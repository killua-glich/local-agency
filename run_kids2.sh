#!/bin/bash
# Fern the Fox v2: render 6 long shots on LTX-2.5 from the ComfyUI keyframes, assemble, make a phone copy.
# Narration (out/kids2/vo*.wav) is already made; film.py skips finished shots, so a rerun resumes.
set -e
cd "/Volumes/BigBoy/Home2/Local Agency/ltx-2-mlx"
export LTX_MODEL=ltx-2.5-mlx-q4
exec > "../out/kids2_run.log" 2>&1
caffeinate -i uv run --with pillow python ../film.py gen kids2
uv run --with pillow python ../film.py asm kids2
ffmpeg -y -loglevel error -i ../out/kids2/kids2_short.mp4 -vf scale=720:1280:flags=lanczos -c:v libx264 -crf 24 \
  -preset medium -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart ../out/kids2/kids2_short_phone.mp4
echo ALLDONE
