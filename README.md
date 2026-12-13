<p align="center"><img src="dashboard/logo.png" width="96" alt="Local Agency logo"></p>

# Local Agency

Make short animated films entirely on your own Mac: script, keyframes, narration, animation and edit, with a pixel-art dashboard that shows the machine, the pipeline and the AI "agents" at work.

![Video Gen tab: resource monitor and pipeline](docs/screenshots/video-gen.png)

Video generation is the first workflow, not the only one. The dashboard is built around tabs: each tab is its own workflow with its own tools, its own setup and its own AI agents, and the resource monitor and agent floor are shared by all of them. Adding a workflow (image generation, audio, coding agents, anything that runs locally) takes one tab entry, a panel and a list of models. See [Adding a tab](#adding-a-tab).

## What's in the box

**The film pipeline** (a vertical short of about 40 s, 1080x1920)

| Step | Tool | Where |
|---|---|---|
| Script and shots | a topic file | `topics/*.py` |
| Keyframes | FLUX.2 klein 4B in ComfyUI | `keyframe_scripts/`, `comfyui/` |
| Narration | Qwen3-TTS VoiceDesign (MLX) | `tts/narrate.py` |
| Animation | LTX-2.5 q4 (MLX), image-to-video | `film.py gen` |
| Edit | ffmpeg: captions, crossfades, sound, phone copy | `film.py asm` |

`run_kids3.sh` is a worked example (Fern the fox explains rain). A Claude Code skill in `.claude/skills/make-film` walks through making a new film end to end.

**The dashboard** (`dashboard/`, a stdlib Python server plus one HTML file, no dependencies)

- Live resource monitor: CPU, GPU, memory, swap, disk, and the biggest processes.
- A memory manager that tells you whether a render will run fast or crawl, and can stop an idle ComfyUI for you.
- Pipeline view, and a library of every video and project with statuses, folders and notes.
- **Agent floor**: the Overview tab is a pixel-art office. Each tab is a room, each Claude session and AI model is a character. Loaded models sit at their desks (working, or idle with a speech bubble); models that aren't loaded take a break in the break room. Characters walk between rooms through the blue portals. Click one to see its profession and model.

![Agent floor](docs/screenshots/agent-floor.png)

- **First-run setup**: the first time you open a tab that needs tools, it asks for Automatic (download everything) or Manual (use the tab's Settings to install parts one at a time).

![Setup settings](docs/screenshots/setup.png)

## Requirements

- Apple Silicon Mac. The models run on MLX. Built and used on an M4 with 24 GB.
- A render wants about 12 GB of free memory. With less, macOS swaps and renders get many times slower.
- Python 3 and, for automatic setup, Homebrew.
- About 60 GB of disk for the models (LTX-2.5 28 GB, FLUX 16 GB, Gemma 7.5 GB, TTS 4.5 GB, plus environments).
- The LTX-2.5 weights are gated on Hugging Face: accept the license at `huggingface.co/dgrauet/ltx-2.5-mlx-q4` and run `hf auth login` once. The dashboard never touches your token.

## Run it

```bash
python3 dashboard/server.py        # then open http://127.0.0.1:8765
```

Or as a desktop app (Electron; it starts and stops the server for you):

```bash
./"Local Agency.command"           # runs it from the project
electron/build/package.sh          # builds electron/dist/.../Local Agency.app with the logo icon
```

The packaged app remembers this folder's location and starts the server from it, so rebuild it if you move the project.

Open **Video Gen** and choose Automatic setup to download everything, or Manual to pick parts in Settings. Everything installs from fixed commands, and each part's log is in `dashboard/.cache/setup/`.

## Make a film

1. Copy `topics/kids3.py` to `topics/<name>.py` and write your narration and shot prompts.
2. Start ComfyUI and make keyframes (see `keyframe_scripts/`).
3. `cd tts && .venv/bin/python narrate.py <name>`
4. Copy `run_kids3.sh` to `run_<name>.sh` and run it. It resumes finished shots, assembles the film and writes a 720x1280 phone copy.

Output goes to `out/<name>/`, which is not in git.

## Adding a tab

Video Gen is just the first tab. The same pieces work for any other workflow: a new tab gets the shared resource monitor, its own office on the agent floor, characters for its models, and the Automatic/Manual setup flow for its downloads.

1. Add an entry to `TABS` in `dashboard/index.html` (give it a `floor` colour so it becomes an office on the agent floor).
2. Add a `<div class="tabpanel" id="tab-ID">` with its content.
3. For its AI models, add rows to `MODELS` in `dashboard/server.py` with `room: "ID"`.
4. If it needs downloads, add a list under `SETUP["ID"]` in `dashboard/setup_tasks.py` and set `setup: true` on the tab.

## Layout

```
dashboard/        server.py, index.html, setup_tasks.py, logo and the Monocraft font
electron/         desktop shell and packaging (build/package.sh)
topics/           one file per film
keyframe_scripts/ ComfyUI keyframe scripts (copied into comfyui/ by setup)
tts/              narration script
film.py           shot generation and assembly
.claude/skills/   the make-film skill
```

Not in git: `comfyui/`, `ltx-2-mlx/` (separate checkouts), `models/`, `out/`, and the Python environments.

## Credits

[ComfyUI](https://github.com/comfyanonymous/ComfyUI), [LTX-2 MLX](https://github.com/dgrauet/ltx-2-mlx), FLUX.2 klein (Black Forest Labs), Qwen3-TTS via mlx-audio. The pixel font is [Monocraft](https://github.com/IdreesInc/Monocraft) (license in `dashboard/fonts/`).
