"""Make a styled keyframe from a reference image + prompt via the running ComfyUI server (FLUX.2 klein edit).

  python3 keyframe.py REF.png "prompt" OUT.png [seed] [width] [height]
Needs ComfyUI running on 127.0.0.1:8188. The workflow lives in user/workflows/keyframe_edit_api.json
(API format; also loadable in the ComfyUI UI to tweak by hand).
"""
import json
import shutil
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8188"
ref, prompt, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
w, h = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (576, 1024)

wf = json.loads((HERE / "user/workflows/keyframe_edit_api.json").read_text())
shutil.copy(ref, HERE / "input" / ref.name)  # LoadImage reads from ComfyUI's input folder
wf["4"]["inputs"]["image"] = ref.name
wf["7"]["inputs"]["text"] = prompt
wf["14"]["inputs"]["noise_seed"] = seed
for n in ("11", "12"):
    wf[n]["inputs"].update(width=w, height=h)
wf["18"]["inputs"]["filename_prefix"] = out.stem


def call(path, data=None):
    req = urllib.request.Request(URL + path, data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=60).read()


pid = json.loads(call("/prompt", {"prompt": wf}))["prompt_id"]
while True:
    hist = json.loads(call(f"/history/{pid}"))
    if pid in hist:
        break
    time.sleep(2)
status = hist[pid]["status"]
if status["status_str"] != "success":
    sys.exit(f"ComfyUI failed: {json.dumps(status)[:500]}")
img = hist[pid]["outputs"]["18"]["images"][0]
shutil.copy(HERE / "output" / img.get("subfolder", "") / img["filename"], out)
print("saved", out)
