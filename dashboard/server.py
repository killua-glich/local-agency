"""Local Agency dashboard: resource monitor, live pipeline status, video library.

  python3 dashboard/server.py        ->  http://127.0.0.1:8765
Stdlib only. Binds to localhost; serves media only from ../out.
"""
import importlib.util
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import setup_tasks

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "out"
CACHE = HERE / ".cache"
PORT = 8765
NCPU = os.cpu_count() or 1
HISTORY = deque(maxlen=150)  # one sample / 2 s
LOCK = threading.Lock()


def sh(*cmd, timeout=5):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


# ---------- resources ----------
def label(cmd):
    if "ltx_pipelines_mlx" in cmd:
        return "LTX render"
    if "main.py --listen" in cmd:
        return "ComfyUI"
    if "narrate.py" in cmd:
        return "Qwen3 narration"
    if "film.py" in cmd:
        return "film.py"
    m = re.search(r"/([^/]+)\.app/", cmd)
    if m:
        return m.group(1)
    return os.path.basename(cmd.split()[0]) if cmd.split() else "?"


def group_procs(procs):
    """One row per app / program (all its helper processes added up), biggest first."""
    g = {}
    for p in procs:
        n = label(p["cmd"])
        e = g.setdefault(n, {"name": n, "rss": 0, "cpu": 0.0, "n": 0})
        e["rss"] += p["rss"]
        e["cpu"] += p["cpu"]
        e["n"] += 1
    return sorted(g.values(), key=lambda e: -e["rss"])


def processes():
    rows = []
    for line in sh("ps", "-axo", "pid=,%cpu=,rss=,etime=,command=").splitlines():
        p = line.split(None, 4)
        if len(p) == 5:
            rows.append({"pid": int(p[0]), "cpu": float(p[1]), "rss": int(p[2]) * 1024, "etime": p[3], "cmd": p[4]})
    return rows


def sample(procs):
    vm = sh("vm_stat")
    page = int(re.search(r"page size of (\d+)", vm).group(1))
    pages = lambda k: int(re.search(rf"^{k}:\s+(\d+)", vm, re.M).group(1)) * page
    total = int(sh("sysctl", "-n", "hw.memsize"))
    used = pages("Anonymous pages") + pages("Pages wired down") + pages("Pages occupied by compressor")
    sw = re.search(r"total = ([\d.]+)M\s+used = ([\d.]+)M", sh("sysctl", "vm.swapusage"))
    gpu = re.search(r'"Device Utilization %"\s*=\s*(\d+)', sh("ioreg", "-r", "-d", "1", "-w0", "-c", "IOAccelerator"))
    st = os.statvfs(str(ROOT))
    return {
        "t": time.time(),
        "cpu": min(100.0, sum(p["cpu"] for p in procs) / NCPU),
        "mem_used": used, "mem_total": total,
        "swap_used": float(sw.group(2)) * 1048576 if sw else 0,
        "swap_total": float(sw.group(1)) * 1048576 if sw else 0,
        "gpu": int(gpu.group(1)) if gpu else None,
        "pressure": {"1": "normal", "2": "warning", "4": "critical"}.get(sh("sysctl", "-n", "kern.memorystatus_vm_pressure_level").strip(), "normal"),
        "disk_free": st.f_bavail * st.f_frsize, "disk_total": st.f_blocks * st.f_frsize,
    }


def sampler():
    while True:
        try:
            procs = processes()
            s = sample(procs)
            with LOCK:
                HISTORY.append(s)
            guard(procs, s)
        except Exception as e:  # keep the sampler alive
            print("sample error:", e, file=sys.stderr)
        time.sleep(2)


# ---------- pipeline ----------
_topics = {}


def load_topics():
    sys.path.insert(0, str(ROOT / "topics"))
    for f in sorted((ROOT / "topics").glob("*.py")):
        mt = f.stat().st_mtime
        if _topics.get(f.stem, (0,))[0] == mt:
            continue
        try:
            spec = importlib.util.spec_from_file_location("t_" + f.stem, f)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            _topics[f.stem] = (mt, m)
        except Exception as e:
            print("topic", f.stem, "failed:", e, file=sys.stderr)
    return {k: v[1] for k, v in _topics.items()}


def out_dir(name):
    c = [d for d in (OUT / name, OUT / (name + "25")) if d.is_dir()]
    return max(c, key=lambda d: sum(1 for _ in d.glob("*.mp4")), default=OUT / name)


def count(ok, total):
    return {"done": ok, "total": total, "state": "done" if total and ok >= total else ("partial" if ok else "pending")}


def topic_status(stem, m, running):
    d, n = out_dir(m.NAME), len(m.SHOTS)
    anchors = getattr(m, "ANCHORS", None)
    steps = {
        "script": {"done": n, "total": n, "state": "done", "note": f"{n} shots"},
        "keyframes": count(sum((ROOT / p).exists() for p in anchors.values()), len(anchors)) if anchors else {"state": "skipped", "note": "text-to-video"},
        "narration": count(len(list(d.glob("vo[0-9]*.wav"))), n),
        "render": count(sum((d / f"shot{i}.mp4").exists() for i in range(1, n + 1)), n),
        "assemble": count(int((d / f"{m.NAME}_short.mp4").exists()), 1),
        "phone": count(int(any(d.glob("*_short_phone.mp4"))), 1),
    }
    for step in running.get(stem, []):
        steps[step]["state"] = "running"
    return {"id": stem, "title": (m.__doc__ or stem).strip().splitlines()[0], "steps": steps}


def running_steps(procs):
    """{topic_stem: [step,...]} from the command lines of running processes."""
    r = {}
    for p in procs:
        c = p["cmd"]
        for rx, f in ((r"film\.py\s+(vo|gen|asm)\s+(\w+)", lambda m: ({"vo": "narration", "gen": "render", "asm": "assemble"}[m[1]], m[2])),
                      (r"narrate\.py\s+(\w+)", lambda m: ("narration", m[1])),
                      (r"(\w+?)_keyframes\.py", lambda m: ("keyframes", m[1]))):
            m = re.search(rx, c)
            if m:
                step, topic = f(m)
                r.setdefault(topic, [])
                if step not in r[topic]:
                    r[topic].append(step)
    return r


def render_progress(m, procs):
    log = OUT / f"{m.NAME}_run.log"
    if not log.exists() or not any("film.py gen" in p["cmd"] and m.NAME in p["cmd"] for p in procs):
        return None
    with open(log, "rb") as f:
        f.seek(max(0, log.stat().st_size - 4000))
        tail = f.read().decode("utf-8", "replace")
    parts = [s.strip() for s in re.split(r"[\r\n]", tail) if s.strip()]
    d = out_dir(m.NAME)
    done = sum((d / f"shot{i}.mp4").exists() for i in range(1, len(m.SHOTS) + 1))
    p = next(p for p in procs if "film.py gen" in p["cmd"] and m.NAME in p["cmd"])
    return {"shot": min(done + 1, len(m.SHOTS)), "line": parts[-1][-150:] if parts else "", "elapsed": p["etime"]}


def pipeline(procs, want):
    topics = load_topics()
    running = running_steps(procs)
    sts = {k: topic_status(k, m, running) for k, m in topics.items()}
    newest = lambda k: max([f.stat().st_mtime for f in out_dir(topics[k].NAME).glob("*") if f.is_file()] or [0])
    active = next((k for k in running if k in sts), None)
    cur = want if want in sts else (active or max(sts, key=newest))
    return {
        "topics": [{"id": k, "title": v["title"], "running": k in running} for k, v in sts.items()],
        "current": sts[cur], "active": active == cur,
        "progress": render_progress(topics[cur], procs),
        "infra": {"comfyui": any("main.py --listen" in p["cmd"] for p in procs),
                  "ltx": any("ltx_pipelines_mlx" in p["cmd"] for p in procs)},
    }


def demo(p):
    st = p["current"]["steps"]
    for k in ("script", "keyframes", "narration"):
        st[k] = {"done": 6, "total": 6, "state": "done"}
    st["render"] = {"done": 3, "total": 6, "state": "running"}
    for k in ("assemble", "phone"):
        st[k] = {"done": 0, "total": 1, "state": "pending"}
    p.update(active=True, demo=True, infra={"comfyui": False, "ltx": True},
             progress={"shot": 4, "elapsed": "01:12:03", "line": "Denoising (ancestral):  62%|██████▎   | 5/8 [24:59<15:52, 317.34s/it]"})
    return p


# ---------- agents ----------
# Model roster. `room` = the dashboard tab id whose office the model works in. To add a tab's models: add rows here.
MODELS = [
    {"id": "comfyui", "name": "ComfyUI", "room": "video", "role": "Keyframe Artist", "model": "FLUX.2 klein 4B",
     "lines": ["sketching keyframes", "sampling noise...", "pixel by pixel", "FLUX is cooking"]},
    {"id": "ltx", "name": "LTX", "room": "video", "role": "Animator", "model": "LTX-2.5 q4 (MLX)",
     "lines": ["denoising frames", "motion, motion...", "this takes a while", "almost a shot"]},
    {"id": "qwen", "name": "Qwen3 TTS", "room": "video", "role": "Narrator", "model": "Qwen3-TTS 1.7B VoiceDesign",
     "lines": ["warming up voice", "once upon a time...", "reading the script", "mind the pauses"]},
]
_cwd = {}  # pid -> working directory of a Claude process (looked up once)


def claude_cwd(pid):
    if pid not in _cwd:
        _cwd[pid] = sh("lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn").partition("\nn")[2].strip()
    return _cwd[pid]


def agents(procs, infra):
    """Everyone on the floor. state: working | idle (loaded, nothing to do) | away (not loaded -> break room)."""
    comfy = GUARD.get("comfy")
    keyframes = any("_keyframes.py" in p["cmd"] for p in procs)
    st = {
        "comfyui": ("away" if not infra["comfyui"] else "working" if keyframes or (comfy and not comfy["idle"]) else "idle"),
        "ltx": "working" if infra["ltx"] else "away",
        "qwen": "working" if any("narrate.py" in p["cmd"] for p in procs) else "away",
    }
    out = [{**m, "kind": "model", "state": st[m["id"]]} for m in MODELS]
    for p in procs:
        if "claude --output-format" in p["cmd"] and "disclaimer" not in p["cmd"]:
            cwd = claude_cwd(p["pid"])
            mdl = re.search(r"--model[= ](\S+)", p["cmd"])
            out.append({"id": f"claude-{p['pid']}", "name": os.path.basename(cwd) or "Claude", "kind": "claude", "role": "Developer", "lines": ["thinking...", "reading code", "editing files", "running tests", "fixing a bug"], "model": mdl[1] if mdl else "default model",
                        "room": "video" if cwd.startswith(str(ROOT)) else "hq",
                        "state": "working" if p["cpu"] >= 5 else "idle"})  # ponytail: CPU heuristic, no per-session activity signal
    return out


# ---------- library ----------
_meta = {}


def meta(p):
    key = (str(p), p.stat().st_mtime)
    if key not in _meta:
        try:
            j = json.loads(sh("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height:format=duration", "-of", "json", str(p)))
            s = j["streams"][0]
            _meta[key] = {"w": s["width"], "h": s["height"], "dur": round(float(j["format"]["duration"]), 1)}
        except Exception:
            _meta[key] = {"w": 0, "h": 0, "dur": 0}
    return _meta[key]


STORE = HERE / "library.json"
SLOCK = threading.Lock()
STATUSES = ["draft", "in progress", "ready", "published"]


def load_store():
    try:
        s = json.loads(STORE.read_text())
    except Exception:
        s = {}
    return {"folders": s.get("folders", []), "videos": s.get("videos", {}), "projects": s.get("projects", {})}


def save_store(s):
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1))
    tmp.replace(STORE)


def library():
    store = load_store()
    vids = []
    for p in OUT.rglob("*.mp4"):
        rel = p.relative_to(OUT)
        if p.name.startswith(".") or ".cache" in rel.parts:
            continue
        name = p.name
        if "old" in rel.parts or "old2" in rel.parts:
            kind = "archive"
        elif re.match(r"(shot|part)\d+", name):
            kind = "shot"
        elif name.endswith("_phone.mp4"):
            kind = "phone"
        elif name.endswith("_short.mp4"):
            kind = "film"
        else:
            kind = "clip"
        st = p.stat()
        m = store["videos"].get(str(rel), {})
        vids.append({"path": str(rel), "name": name, "folder": str(rel.parent) if rel.parent != Path(".") else "",
                     "kind": kind, "size": st.st_size, "mtime": st.st_mtime, **meta(p),
                     "status": m.get("status"), "group": m.get("folder"), "note": m.get("note", "")})
    return {"videos": sorted(vids, key=lambda v: -v["mtime"]), "folders": store["folders"], "statuses": STATUSES}


def rel_out(path):
    p = ROOT / path
    return str(p.relative_to(OUT)) if p.exists() and OUT in p.parents else None


def projects():
    store, out = load_store(), []
    for stem, m in load_topics().items():
        d = out_dir(m.NAME)
        anchors = getattr(m, "ANCHORS", {}) or {}
        shots = []
        for i, sh_ in enumerate(m.SHOTS, 1):
            clip, vo = d / f"shot{i}.mp4", d / f"vo{i}.wav"
            shots.append({"i": i, "text": sh_[0],
                          "keyframe": rel_out(anchors[i]) if i in anchors else None,
                          "clip": str(clip.relative_to(OUT)) if clip.exists() else None,
                          "vo": str(vo.relative_to(OUT)) if vo.exists() else None})
        films = sorted([f for f in list(d.glob("*_short.mp4")) + list(d.glob("old/*short*.mp4"))], key=lambda f: -f.stat().st_mtime)
        pm = store["projects"].get(stem, {})
        out.append({"id": stem, "title": (m.__doc__ or stem).strip().splitlines()[0], "shots": shots,
                    "films": [str(f.relative_to(OUT)) for f in films], "status": pm.get("status"),
                    "group": pm.get("folder"), "note": pm.get("note", ""),
                    "mtime": max([f.stat().st_mtime for f in d.glob("*") if f.is_file()] or [0])})
    return sorted(out, key=lambda p: -p["mtime"])


def safe_video(rel):
    p = (OUT / rel).resolve()
    return p if OUT.resolve() in p.parents and p.suffix == ".mp4" and p.is_file() else None


def apply_meta(b):
    """{"kind":"video"|"project","ids":[...],"status"?,"folder"?,"note"?} ; absent key = unchanged, null = clear."""
    with SLOCK:
        s = load_store()
        kind = b.get("kind")
        if kind not in ("video", "project"):
            return "bad kind"
        bucket = s["videos" if kind == "video" else "projects"]
        ids = b.get("ids") or []
        for i in ids:
            if kind == "video" and not safe_video(i):
                return f"unknown video {i}"
            if kind == "project" and i not in load_topics():
                return f"unknown project {i}"
        if "status" in b and b["status"] is not None and b["status"] not in STATUSES:
            return "bad status"
        if "folder" in b and b["folder"] is not None and b["folder"] not in s["folders"]:
            return "unknown folder"
        if "note" in b and (not isinstance(b["note"], str) or len(b["note"]) > 2000):
            return "bad note"
        for i in ids:
            e = bucket.setdefault(i, {})
            for k in ("status", "folder", "note"):
                if k in b:
                    e[k] = b[k]
            if not any(e.get(k) for k in ("status", "folder", "note")):
                bucket.pop(i, None)
        save_store(s)
    return None


def apply_folder(b):
    op, name = b.get("op"), str(b.get("name", "")).strip()
    with SLOCK:
        s = load_store()
        low = [f.lower() for f in s["folders"]]
        if op == "create":
            if not 1 <= len(name) <= 40 or name.lower() in low:
                return "invalid or duplicate name"
            s["folders"].append(name)
        elif op == "rename":
            to = str(b.get("to", "")).strip()
            if name not in s["folders"] or not 1 <= len(to) <= 40 or (to.lower() in low and to.lower() != name.lower()):
                return "invalid rename"
            s["folders"][s["folders"].index(name)] = to
            for bucket in (s["videos"], s["projects"]):
                for e in bucket.values():
                    if e.get("folder") == name:
                        e["folder"] = to
        elif op == "delete":  # removes the grouping only; files stay where they are
            if name not in s["folders"]:
                return "unknown folder"
            s["folders"].remove(name)
            for bucket in (s["videos"], s["projects"]):
                for k in list(bucket):
                    if bucket[k].get("folder") == name:
                        bucket[k]["folder"] = None
                        if not any(bucket[k].get(x) for x in ("status", "folder", "note")):
                            bucket.pop(k)
        else:
            return "bad op"
        save_store(s)
    return None


def trash(paths):
    """Move videos to ~/.Trash (restorable). Refuses while a pipeline step is running."""
    busy = running_steps(processes())
    done, skipped = [], []
    with SLOCK:
        s = load_store()
        for rel in paths:
            p = safe_video(rel)
            if not p:
                skipped.append({"path": rel, "reason": "not found"})
                continue
            if busy and p.parent.name in {m.NAME for k, m in load_topics().items() if k in busy} | {m.NAME + "25" for k, m in load_topics().items() if k in busy}:
                skipped.append({"path": rel, "reason": "a pipeline step is running for this project"})
                continue
            dest = Path.home() / ".Trash" / p.name
            n = 1
            while dest.exists():
                dest = dest.with_name(f"{p.stem} {n}{p.suffix}")
                n += 1
            p.rename(dest)
            s["videos"].pop(rel, None)
            done.append(rel)
        save_store(s)
    return {"trashed": done, "skipped": skipped}


def thumb(rel):
    src = (OUT / rel).resolve()
    if OUT.resolve() not in src.parents or not src.is_file():
        return None
    CACHE.mkdir(exist_ok=True)
    t = CACHE / (re.sub(r"\W", "_", rel) + f"_px{int(src.stat().st_mtime)}.jpg")
    if not t.exists():
        sh("ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", str(src), "-frames:v", "1", "-vf", "scale=96:-2", str(t), timeout=20)
        if not t.exists():  # clip shorter than 1 s
            sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-frames:v", "1", "-vf", "scale=96:-2", str(t), timeout=20)
    return t if t.exists() else None


# ---------- memory guard ----------
SETTINGS_FILE = HERE / "settings.json"
EVENTS = deque(maxlen=40)
GUARD = {"verdict": "ready", "headroom": 0.0, "need": 12, "reasons": [], "alerts": [], "comfy": None}
NEED_GB = 12  # rule of thumb for an LTX-2.5 q4 render (observed peaks ~11 GB weights + ~10.7 GB decode, not run together); not measured
_G = {"render": False, "peak": 0.0}


def get_settings():
    try:
        return {"auto_stop_comfyui": bool(json.loads(SETTINGS_FILE.read_text()).get("auto_stop_comfyui"))}
    except Exception:
        return {"auto_stop_comfyui": False}


def event(level, text):
    EVENTS.appendleft({"t": time.time(), "level": level, "text": text})


def comfy_proc(procs):
    """The ComfyUI server of this project: `main.py --listen` whose working directory is .../comfyui."""
    for p in procs:
        if "main.py --listen" in p["cmd"] and "comfyui" in sh("lsof", "-a", "-p", str(p["pid"]), "-d", "cwd", "-Fn").lower():
            return p


def comfy_idle():
    try:
        q = json.load(urllib.request.urlopen("http://127.0.0.1:8188/queue", timeout=1))
        return not q.get("queue_running") and not q.get("queue_pending")
    except Exception:
        return False  # unknown = treat as busy, never kill on a guess


def stop_comfy(procs, why):
    p = comfy_proc(procs)
    if not p:
        return {"ok": False, "msg": "ComfyUI is not running"}
    if not comfy_idle():
        return {"ok": False, "msg": "ComfyUI is busy (a job is running or queued), so I left it alone"}
    os.kill(p["pid"], signal.SIGTERM)
    event("info", f"Stopped ComfyUI ({why}), freeing about {p['rss'] / 1e9:.1f} GB")
    return {"ok": True, "msg": f"Stopped ComfyUI, freeing about {p['rss'] / 1e9:.1f} GB"}


def guard(procs, s):
    render = any("ltx_pipelines_mlx" in p["cmd"] for p in procs)
    keyframes = any(re.search(r"keyframes?\.py", p["cmd"]) for p in procs)
    comfy = comfy_proc(procs)
    head, swap = (s["mem_total"] - s["mem_used"]) / 1e9, s["swap_used"] / 1e9
    level, reasons, alerts = 0, [], []
    if not render and head < NEED_GB:
        level = 1 if head >= NEED_GB * 2 / 3 else 2  # 8 GB and up is "tight", below is "low"
        reasons.append(f"only {head:.1f} GB free, a render wants about {NEED_GB} GB")
    if swap >= 4:
        level = max(level, 2 if swap >= 6 else 1)
        reasons.append(f"{swap:.1f} GB of swap in use")
    if s["pressure"] != "normal":
        level = max(level, 2 if s["pressure"] == "critical" else 1)
        reasons.append(f"macOS memory pressure is {s['pressure']}")
    pipeline_names = {"LTX render", "ComfyUI", "Qwen3 narration", "film.py"}
    others = [f"{e['name']} {e['rss'] / 1e9:.1f} GB" for e in group_procs(procs) if e["name"] not in pipeline_names][:3]
    idle = comfy_idle() if comfy else None
    if comfy and render and not keyframes:
        alerts.append({"id": "comfy-during-render", "level": "warn", "action": "stop_comfyui" if idle else None,
                       "text": f"ComfyUI is holding {comfy['rss'] / 1e9:.1f} GB while a render runs" + ("" if idle else " (busy, can't stop it)")})
    elif comfy and not render and not keyframes and idle:
        alerts.append({"id": "comfy-idle", "level": "info", "action": "stop_comfyui",
                       "text": f"ComfyUI is idle but still holds {comfy['rss'] / 1e9:.1f} GB. Stop it before the next render."})
    if render and (swap >= 4 or s["pressure"] != "normal"):
        alerts.append({"id": "paging", "level": "warn", "action": None,
                       "text": "The render is paging to disk, which makes it many times slower. Biggest other users: " + ", ".join(others)})
    if render and not _G["render"]:
        event("info", f"Render started with {head:.1f} GB free and {swap:.1f} GB swap in use")
        _G.update(render=True, peak=swap)
    elif render:
        _G["peak"] = max(_G["peak"], swap)
    elif _G["render"]:
        event("info", f"Render ended, swap peaked at {_G['peak']:.1f} GB")
        _G["render"] = False
    if get_settings()["auto_stop_comfyui"] and comfy and render and not keyframes and idle:
        stop_comfy(procs, "auto, a render is running")
    with LOCK:
        GUARD.update(verdict=("ready", "tight", "low")[level], headroom=head, reasons=reasons, alerts=alerts,
                     comfy={"rss": comfy["rss"], "idle": idle} if comfy else None, render=render)


# ---------- http ----------
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_json(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def send_file(self, path, ctype):
        size = path.stat().st_size
        start, end, code = 0, size - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m and (m[1] or m[2]):
            if m[1]:
                start = int(m[1])
                end = int(m[2]) if m[2] else size - 1
            else:
                start = max(0, size - int(m[2]))
            end = min(end, size - 1)
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with open(path, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        # localhost-only server, but a web page open in the same browser could still POST here:
        # require our own Host and a JSON content type (cross-origin JSON needs a CORS preflight, which we never grant)
        host_ok = self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")
        if not host_ok or not self.headers.get("Content-Type", "").startswith("application/json"):
            return self.send_error(403)
        try:
            b = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self.send_error(400)
        u = urlparse(self.path).path
        if u == "/api/setup/mode":
            return self.send_json(setup_tasks.set_mode(str(b.get("tab")), str(b.get("mode"))))
        if u == "/api/setup/install":
            tab = str(b.get("tab"))
            ids = [c["id"] for c in setup_tasks.SETUP.get(tab, [])] if b.get("ids") == "all" else [str(i) for i in b.get("ids", [])]
            return self.send_json(setup_tasks.install(tab, ids))
        if u == "/api/stop_comfyui":
            return self.send_json(stop_comfy(processes(), "manual"))
        if u == "/api/settings":
            SETTINGS_FILE.write_text(json.dumps({"auto_stop_comfyui": bool(b.get("auto_stop_comfyui"))}))
            return self.send_json({"ok": True, **get_settings()})
        if u == "/api/delete":
            return self.send_json(trash([x for x in b.get("paths", []) if isinstance(x, str)]))
        err = apply_meta(b) if u == "/api/meta" else apply_folder(b) if u == "/api/folder" else "not found"
        self.send_json({"ok": err is None, "error": err})

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/":
            return self.send_file(HERE / "index.html", "text/html; charset=utf-8")
        if u.path == "/api/status":
            procs = processes()
            with LOCK:
                hist = list(HISTORY)
            top = group_procs(procs)[:6]
            pipe = pipeline(procs, q.get("topic", [""])[0])
            if "demo" in q:  # visual preview only: simulated render, real resource numbers
                pipe = demo(pipe)
            return self.send_json({
                "now": hist[-1] if hist else None, "history": hist,
                "top": top,
                "pipeline": pipe,
                "agents": agents(procs, pipe["infra"]),
                "memory": {**GUARD, "events": list(EVENTS), "settings": get_settings()},
            })
        if u.path == "/api/setup":
            return self.send_json({"modes": setup_tasks.modes(), "tabs": {t: setup_tasks.status(t) for t in setup_tasks.SETUP}})
        if u.path == "/logo.png":
            return self.send_file(HERE / "logo.png", "image/png")
        if u.path.startswith("/fonts/"):
            f = HERE / "fonts" / os.path.basename(u.path)
            if f.suffix == ".ttf" and f.is_file():
                return self.send_file(f, "font/ttf")
        if u.path == "/api/videos":
            return self.send_json(library())
        if u.path == "/api/projects":
            return self.send_json(projects())
        if u.path == "/thumb":
            t = thumb(unquote(q.get("p", [""])[0]))
            return self.send_file(t, "image/jpeg") if t else self.send_error(404)
        if u.path.startswith("/media/"):
            f = (OUT / unquote(u.path[7:])).resolve()
            ct = {".mp4": "video/mp4", ".png": "image/png", ".jpg": "image/jpeg", ".wav": "audio/wav"}.get(f.suffix)
            if ct and OUT.resolve() in f.parents and f.is_file():
                return self.send_file(f, ct)
        self.send_error(404)


if __name__ == "__main__":
    threading.Thread(target=sampler, daemon=True).start()
    print(f"dashboard on http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
