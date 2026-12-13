"""First-run setup for dashboard tabs: what each tab needs, whether it is installed, and one-at-a-time install jobs.

To add a tab: add a list under SETUP[<tab id>] built with comp(). Everything installs from fixed commands
(no user input ever reaches a command line); output goes to .cache/setup/<tab>-<id>.log.
"""
import json
import os
import queue
import shutil
import subprocess
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOGS = HERE / ".cache" / "setup"
MODE_FILE = HERE / "setup.json"  # {"video": "auto" | "manual" | "ready"}
HF_HOME = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface")
HF = "https://huggingface.co"


def hf_token():
    return bool(os.environ.get("HF_TOKEN") or (HF_HOME / "token").exists() or (HF_HOME / "stored_tokens").exists())


def hf_cached(repo):
    return any(p.resolve().exists() for p in (HF_HOME / "hub" / ("models--" + repo.replace("/", "--"))).glob("snapshots/*/*.safetensors"))


def need_brew():
    if not shutil.which("brew"):
        raise RuntimeError("Homebrew not found. Install it from https://brew.sh, then retry.")


def fetch(url, dest):
    """Resumable download to <dest>.part, renamed when complete."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    return [(["curl", "-L", "--fail", "-C", "-", "-o", f"{dest}.part", url], ROOT, lambda: dest.exists()),
            (lambda: os.replace(f"{dest}.part", dest), None, None)]


def copy_keyframe_scripts():
    for f in (ROOT / "keyframe_scripts").glob("*.py"):
        shutil.copy(f, ROOT / "comfyui" / f.name)


def comp(id, name, gb, check, steps, needs=(), blocked=None, hint=""):
    """steps: (argv | callable, cwd, skip-if callable or None). blocked() -> reason string when it cannot run yet."""
    return dict(id=id, name=name, gb=gb, check=check, steps=steps, needs=needs, blocked=blocked, hint=hint)


def py(p):
    return str(ROOT / p / ".venv" / "bin" / "python")


FLUX = [("diffusion_models", "flux-2-klein-4b.safetensors"), ("text_encoders", "qwen_3_4b.safetensors"), ("vae", "flux2-vae.safetensors")]
flux_steps = [s for sub, f in FLUX for s in fetch(f"{HF}/Comfy-Org/Flux-2-Klein-4B/resolve/main/split_files/{sub}/{f}", ROOT / "comfyui/models" / sub / f)]

SETUP = {
    "video": [
        comp("tools", "System tools (ffmpeg, uv, git)", 0.5, lambda: all(shutil.which(x) for x in ("ffmpeg", "uv", "git")),
             [(need_brew, None, None), (["brew", "install", "ffmpeg", "uv", "git"], ROOT, None)]),
        comp("comfyui", "ComfyUI (keyframe artist)", 2.5, lambda: (ROOT / "comfyui/main.py").exists() and (ROOT / "comfyui/.venv/bin/python").exists(),
             [(["git", "clone", "--depth", "1", "https://github.com/comfyanonymous/ComfyUI.git", "comfyui"], ROOT, lambda: (ROOT / "comfyui/main.py").exists()),
              (["uv", "venv", "--python", "3.12", ".venv"], ROOT / "comfyui", lambda: (ROOT / "comfyui/.venv").exists()),
              (["uv", "pip", "install", "--python", ".venv/bin/python", "-r", "requirements.txt"], ROOT / "comfyui", None),
              (copy_keyframe_scripts, None, None)], needs=("tools",)),
        comp("flux", "FLUX.2 klein 4B model files", 16.1, lambda: all((ROOT / "comfyui/models" / s / f).exists() for s, f in FLUX),
             flux_steps, needs=("comfyui",)),
        comp("ltx", "LTX renderer (animator code)", 0.6, lambda: (ROOT / "ltx-2-mlx/.venv/bin/python").exists(),
             [(["git", "clone", "--depth", "1", "https://github.com/dgrauet/ltx-2-mlx.git", "ltx-2-mlx"], ROOT, lambda: (ROOT / "ltx-2-mlx/pyproject.toml").exists()),
              (["uv", "sync"], ROOT / "ltx-2-mlx", None)], needs=("tools",)),
        comp("ltx-weights", "LTX-2.5 q4 model", 28, lambda: any((ROOT / "models/ltx-2.5-mlx-q4").glob("*.safetensors")),
             [(["ltx-2-mlx/.venv/bin/hf", "download", "dgrauet/ltx-2.5-mlx-q4", "--local-dir", "models/ltx-2.5-mlx-q4"], ROOT, None)], needs=("ltx",),
             blocked=lambda: None if hf_token() else "Needs a Hugging Face login",
             hint="This model is gated. Accept its license at huggingface.co/dgrauet/ltx-2.5-mlx-q4, then run `hf auth login` in a Terminal (the token stays on your Mac)."),
        comp("gemma", "Gemma 3 12B text encoder", 7.5, lambda: hf_cached("mlx-community/gemma-3-12b-it-4bit"),
             [(["ltx-2-mlx/.venv/bin/hf", "download", "mlx-community/gemma-3-12b-it-4bit"], ROOT, None)], needs=("ltx",)),
        comp("tts", "Qwen3 TTS narrator", 4.5, lambda: (ROOT / "tts/.venv/bin/python").exists() and hf_cached("mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16"),
             [(["uv", "venv", "--python", "3.12", ".venv"], ROOT / "tts", lambda: (ROOT / "tts/.venv").exists()),
              (["uv", "pip", "install", "--python", ".venv/bin/python", "mlx-audio", "huggingface_hub"], ROOT / "tts", None),
              (["tts/.venv/bin/hf", "download", "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16"], ROOT, None)], needs=("tools",)),
    ],
}

_state = {}  # (tab, id) -> "queued" | "running" | "failed"
_q = queue.Queue()
_lock = threading.Lock()


def _run(tab, c):
    log = LOGS / f"{tab}-{c['id']}.log"
    LOGS.mkdir(parents=True, exist_ok=True)
    with open(log, "w") as f:
        for step, cwd, skip in c["steps"]:
            if skip and skip():
                continue
            f.write(f"$ {step if callable(step) else ' '.join(step)}\n"); f.flush()
            try:
                if callable(step):
                    step()
                elif subprocess.run(step, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, env={**os.environ, "HF_HUB_OFFLINE": "0"}).returncode:
                    raise RuntimeError(f"command failed: {step[0]}")
            except Exception as e:
                f.write(f"\nFAILED: {e}\n")
                return False
        f.write("\nDONE\n")
    return True


def _worker():
    while True:
        tab, c = _q.get()
        with _lock:
            _state[(tab, c["id"])] = "running"
        ok = _run(tab, c)
        with _lock:
            if ok and c["check"]():
                _state.pop((tab, c["id"]), None)
            else:
                _state[(tab, c["id"])] = "failed"


threading.Thread(target=_worker, daemon=True).start()


def _comps(tab):
    return SETUP.get(tab, [])


def status(tab):
    out = []
    for c in _comps(tab):
        st = _state.get((tab, c["id"]))
        why = c["blocked"]() if c["blocked"] else None
        if st in ("queued", "running"):
            s = "installing" if st == "running" else "queued"
        elif c["check"]():
            s = "ok"
        elif st == "failed":
            s = "failed"
        else:
            s = "blocked" if why else "missing"
        log = LOGS / f"{tab}-{c['id']}.log"
        tail = log.read_text(errors="replace")[-600:].replace("\r", "\n").strip().splitlines()[-4:] if log.exists() and s in ("installing", "failed") else []
        out.append({"id": c["id"], "name": c["name"], "gb": c["gb"], "state": s, "note": " ".join(x for x in (why, c["hint"] if s in ("failed", "blocked") else "") if x), "tail": tail})
    return out


def install(tab, ids):
    """Queue the given components plus anything they need that is missing, in registry order."""
    comps = {c["id"]: c for c in _comps(tab)}
    want = set()

    def add(i):
        if i in comps and i not in want and not comps[i]["check"]():
            want.add(i)
            for n in comps[i]["needs"]:
                add(n)
    for i in ids:
        add(i)
    with _lock:
        for c in _comps(tab):
            if c["id"] in want and _state.get((tab, c["id"])) not in ("queued", "running"):
                if c["blocked"] and c["blocked"]():
                    continue  # waits for the user (e.g. Hugging Face login); shown in the panel
                _state[(tab, c["id"])] = "queued"
                _q.put((tab, c))
    return status(tab)


def modes():
    try:
        return json.loads(MODE_FILE.read_text())
    except (OSError, ValueError):
        return {}


def set_mode(tab, mode):
    if tab in SETUP and mode in ("auto", "manual", "ready"):
        MODE_FILE.write_text(json.dumps({**modes(), tab: mode}))
    return modes()
