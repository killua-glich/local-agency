"""Keyframes for shots 1-11 of the kids film: trio reference + per-scene prompt -> out/kids25/keyframes/kf<i>.png (ComfyUI must be running)."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out" / "kids25" / "keyframes"
REF = HERE.parent / "out" / "kids25" / "anchors" / "kf_shot12.png"  # the trio: fox + bunny + frog
PRE = ("Flat 2D children's picture book illustration, soft bold outlines, pastel colors, vertical. "
       "Use exactly the same characters as the reference image: the orange fox with a blue scarf, the light-blue bunny, the green frog. ")
FOX, BUN, FROG = "only the orange fox with a blue scarf (no other animals)", "only the light-blue bunny (no other animals)", "only the green frog (no other animals)"
SCENES = {
    1: f"Scene: {FOX} skips happily through a sunny green meadow with yellow flowers.",
    2: f"Scene: {FOX} looks up at soft gray rain clouds rolling over the green meadow.",
    3: f"Scene: raindrops fall and {FOX} opens a big red umbrella in the rain.",
    4: f"Scene: {BUN} shivers sadly in the rain beside a tree, wet and cold.",
    5: "Scene: the orange fox with a blue scarf tilts a big red umbrella so the light-blue bunny can step under it, both smiling, rain falling.",
    6: f"Scene: {FROG} hops and splashes in a puddle in the rain, smiling.",
    7: "Scene: the fox on the left, the bunny in the middle, the frog on the right, squeezed side by side under one big red umbrella, smiling, front view.",
    8: "Scene: the fox, the bunny and the frog walk together under one red umbrella through gentle rain on a green path.",
    9: "Scene: the fox, the bunny and the frog jump and splash together in a big puddle, sparkling water drops, the sun peeking out.",
    10: "Scene: the rain stops and warm sun rays break through soft clouds over the green meadow, the fox, the bunny and the frog look up smiling.",
    11: "Scene: a big bright rainbow arches over the green meadow, the fox, the bunny and the frog sit together on the grass seen from behind, looking up at it.",
}
SCENES.update({
    1: 'Remove the bunny, the frog and the rainbow. The orange fox with the blue scarf is alone, skipping happily through a sunny green meadow with yellow flowers, clear blue sky.',
    2: 'Remove the light-blue bunny and the green frog. The orange fox with the blue scarf is alone in the meadow, looking up at soft gray rain clouds, rain starting to fall.',
    3: 'Remove the light-blue bunny, the green frog and the rainbow. The orange fox with the blue scarf is alone and opens a big red umbrella in the rain, raindrops falling.',
    4: 'Remove the orange fox, the green frog and the rainbow. The light-blue bunny is alone, shivering and sad, wet in the rain beside a big tree.',
    5: 'Remove the green frog and the rainbow. The orange fox with the blue scarf holds a big red umbrella over the light-blue bunny, both smiling, rain falling.',
    6: 'Remove the orange fox, the light-blue bunny and the rainbow. The green frog is alone, hopping and splashing in a rain puddle, smiling.',
})
for i, scene in SCENES.items():
    out = OUT / f"kf{i}.png"
    if out.exists():
        continue
    r = subprocess.run(["python3", str(HERE / "keyframe.py"), str(REF), (PRE + scene if not scene.startswith("Remove") else scene + " Keep the same flat 2D picture-book style and the same character designs as the reference."), str(out), str(500 + i)])
    if r.returncode:
        sys.exit(f"keyframe {i} failed")
