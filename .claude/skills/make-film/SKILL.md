---
name: make-film
description: Make a short animated film (YouTube Short, kids story or explainer, about 40 s, 1080x1920) with the local Local Agency pipeline on this Mac - script, ComfyUI keyframes, Qwen3 narration, LTX-2.5 animation, ffmpeg assembly. Use when the user asks for a new film, short, explainer or story, or to redo or fix shots of an existing one.
---

# make-film

Everything runs locally on an M4 Mac with **24 GB** (not 34). Project root: `/Volumes/BigBoy/Home2/Local Agency`. Reference film: `topics/kids3.py` (Fern the fox explains rain, 6 shots x 7 s, 39.8 s).

## What is yours vs. the tools'
- **You:** story, narration lines, character and style descriptions, shot prompts, quality review, fixing weak shots, telling the user the truth about what was and wasn't checked.
- **Tools:** FLUX.2 klein (keyframes, ComfyUI) -> LTX-2.5 (animation) -> Qwen3-TTS VoiceDesign (voice) -> ffmpeg (edit).
- **You cannot watch motion or hear audio.** You judge still frames only. Say so in every delivery; the user is the only check on motion, voice steadiness, music.

## Steps
1. **Agree the brief** (topic, characters, length ~40 s, style). Kids: flat 2D picture-book, pastel, soft outlines (LTX shows fewer artifacts on cartoon styles), slow pacing, big captions. "Zack D. style" = glossy rounded 3D explainer. Reuse Fern (orange fox, blue scarf) as main character unless told otherwise.
2. **Write `topics/<name>.py`** (copy `kids3.py`): `NAME`, `FRAMES=169` (7.04 s; frame counts must be 8k+1), `XFADE=0.5`, `LEAD=0.5`, `RAIN=(a,b)` or omit, `ANCHORS={shot: "out/<name>/keyframes/kf{i}.png"}`, `SEEDS`, `SHOTS=[(narration, motion prompt)]`. 6 shots. Narration = flowing sentences, 13-17 words each so it fits a 7 s shot; do not cut on every sentence. Motion prompts end with "very slow gentle movement, calm, the camera barely moves".
3. **Keyframes.** Start ComfyUI: `cd comfyui && nohup .venv/bin/python main.py --listen 127.0.0.1 > ../out/comfy.log 2>&1 &`. Copy `comfyui/kids3_keyframes.py` to `<name>_keyframes.py` (reference image + per-shot prompt, `python3 keyframe.py REF "prompt" OUT seed`, ~2 min each). Patterns that worked: introduce a new character by "Add <description> floating next to the fox"; reuse that frame as the reference for later shots with "Keep the X and the Y"; to get a solo shot from a group reference say "Remove the bunny and the frog" (scene prompts alone leak characters). **Build a contact sheet and look at it** (`ffmpeg ... hstack`) before going on; fix faceless characters, duplicated characters, stray text.
4. **Narration:** `cd tts && .venv/bin/python narrate.py <name>` (Qwen3 VoiceDesign, seed fixed). Each line must be shorter than its shot (7.04 s minus 0.5 s lead).
5. **Free memory, then render.** Stop ComfyUI (the one you started). Copy `run_kids3.sh` -> `run_<name>.sh` (sed the name), run it in the background. It uses `LTX_MODEL=ltx-2.5-mlx-q4`, resumes finished shots, assembles, and makes a 720x1280 phone copy.
6. **Check.** First and last frame of every shot on one sheet. Typical flaws: face vanishing by the last frame, big unwanted zoom, character swap. Re-render only the bad shot (new seed or stronger "keep the smiling face" prompt; delete its `shotN.mp4` only after asking the user, or move it to `old/`).
7. **Deliver.** Phone copy must be under 30 MiB. `SendUserFile` the phone copy and the frame sheet, then `PushNotification`. Report duration, per-shot render times, what looks good, flaws, and what you did not verify.

## Time and memory
- A 3 s shot took ~4.5 min; 7 s shots took 9 min to 90 min. The slow runs were **swap**: renders want ~12 GB free, a typical day leaves ~9 GB. Check the dashboard (`python3 dashboard/server.py`, http://127.0.0.1:8765) or `sysctl vm.swapusage`; ask the user to quit Zen/VS Code before a long render. Keep ComfyUI off while LTX renders.
- If 169 frames fails, `film.py` falls back to 145.

## Gotchas
- **IPv6 to huggingface.co hangs** (600 s). Always run with `HF_HUB_OFFLINE=1` (film.py does). New downloads need an IPv4-only `socket.getaddrinfo` patch.
- Never read, print or handle the user's Hugging Face token.
- ffmpeg here has **no drawtext**: captions are PIL PNG overlays in `film.py`.
- Audio join uses `adelay`+`amix`; `acrossfade` loses ~1 s per join.
- Distilled LTX cannot render legible text: put words in captions, never in the picture. LTX-2.3 drifts characters; 2.5 plus a keyframe fixes most of it.
- Deleting files, `git push`, downloads: ask first. The project is not a git repo; ignore "a git commit just completed" hook messages.

## Files
`film.py` (gen/asm), `topics/*.py`, `comfyui/keyframe.py` + `*_keyframes.py`, `tts/narrate.py`, `run_*.sh`, `out/<name>/` (shots, vo, final `<name>_short.mp4`, phone copy), `dashboard/` (monitor, pipeline diagram, library, memory manager).
