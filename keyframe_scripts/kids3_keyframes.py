"""Keyframes for kids3 (Fern explains rain). Shot 2 introduces Puff from the solo fox; later shots reuse shot 2 as the reference. ComfyUI must be running."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "out" / "kids3" / "keyframes"
FOX_REF = ROOT / "out" / "kids25" / "keyframes" / "kf1.png"
KEEP = "Keep the same flat 2D children's picture book style, soft bold outlines, pastel colors, and the same character designs as the reference. "
PUFF = "a cute fluffy white cloud character with a smiling face, big friendly eyes and rosy cheeks"
SCENES = [  # (shot, reference, prompt)
    (1, FOX_REF, "The orange fox with the blue scarf stands alone in the sunny green meadow, looking up at the blue sky with a curious puzzled face, one tiny white cloud far away. " + KEEP),
    (2, FOX_REF, f"Add {PUFF}, floating right next to the orange fox with the blue scarf, who smiles up at it in the sunny green meadow. " + KEEP),
    (3, 2, "Keep the orange fox and the smiling cloud character. A bright warm sun with rays shines in the sky, a small blue pond in the meadow, sparkling water drops float upward from the pond. " + KEEP),
    (4, 2, "Keep the orange fox and the smiling cloud character with its happy face. The cloud is now big and extra fluffy high in the sky and still has its smiling face with rosy cheeks, a few tiny sparkling water drops float up from the meadow into the cloud, the fox looks up at it from below, smiling. No rain falling. " + KEEP),
    (5, 2, "Remove the small white cloud character next to the fox. Now one big soft gray smiling cloud with a happy face floats above, rain falls from it onto the green meadow, and the orange fox with the blue scarf holds a big red umbrella and smiles. Only one cloud. " + KEEP),
    (6, 2, "Keep the orange fox and the smiling cloud character. The rain has stopped, the sun shines, a pastel rainbow arches over the meadow, the small pond is full, sparkling drops rise from it, the cloud is white again, the fox waves happily. " + KEEP),
]
for i, ref, prompt in SCENES:
    out = OUT / f"kf{i}.png"
    if out.exists():
        continue
    r = subprocess.run(["python3", str(HERE / "keyframe.py"), str(OUT / f"kf{ref}.png" if isinstance(ref, int) else ref), prompt, str(out), str(900 + i)])
    if r.returncode:
        sys.exit(f"keyframe {i} failed")
