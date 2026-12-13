"""Fern the Fox v2: 6 long shots (7 s) from the ComfyUI keyframes, flowing narration, crossfades, rain + music bed."""
from kids import STYLE  # same look as v1

NAME = "kids2"
FRAMES = 169  # 7.04 s per shot; film.py falls back to 145 if the machine runs out of memory
XFADE = 0.5   # crossfade seconds between shots
LEAD = 0.5    # narration starts this long after each shot starts (clear of the crossfade)
RAIN = (2, 5)  # shots (1-based, inclusive) that get a soft rain bed

KF = "out/kids25/keyframes/kf{}.png"
ANCHORS = {1: KF.format(1), 2: KF.format(3), 3: KF.format(4), 4: KF.format(5), 5: KF.format(7),
           6: "out/kids25/anchors/kf_shot12.png"}
SEEDS = {i: 600 + i for i in range(1, 7)}
SLOW = "very slow gentle movement, calm, the camera barely moves"

SHOTS = [
    ("Fern the fox loved sunny days, and she skipped through the meadow all morning long.",
     f"the fox bounces along happily, flowers sway, {SLOW}"),
    ("But then the rain began to fall, plip, plop, so Fern opened her big red umbrella.",
     f"rain falls softly, the fox holds the red umbrella and smiles, {SLOW}"),
    ("Nearby, little Bunny was cold and wet, shivering all alone under a tree.",
     f"the bunny shivers sadly under the tree, raindrops fall, {SLOW}"),
    ("Fern smiled and said, come under my umbrella. There is room for you.",
     f"the fox holds the umbrella over the bunny, both smile, rain falls, {SLOW}"),
    ("Then Frog came hopping by, and there was room for him too.",
     f"the fox, bunny and frog sit snug under the red umbrella and smile, rain falls, {SLOW}"),
    ("Soon the rain stopped, and a rainbow appeared. Sharing makes every day sunny.",
     f"the three friends wave happily under the rainbow, flowers sway, clouds drift, {SLOW}"),
]
