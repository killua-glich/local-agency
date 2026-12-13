"""Fern the Fox explains: where does rain come from? New friend Puff the cloud. 6 long shots, flowing narration."""
from kids import STYLE

NAME = "kids3"
FRAMES = 169
XFADE = 0.5
LEAD = 0.5
RAIN = (5, 5)

KF = "out/kids3/keyframes/kf{}.png"
ANCHORS = {i: KF.format(i) for i in range(1, 7)}
SEEDS = {i: 700 + i for i in range(1, 7)}
SLOW = "very slow gentle movement, calm, the camera barely moves"

SHOTS = [
    ("Fern the fox looked up at the sky and wondered, where does rain come from?",
     f"the fox tilts her head and looks up curiously, a small cloud drifts by, {SLOW}"),
    ("Her friend Puff the cloud floated down. Let me show you, said Puff.",
     f"the smiling cloud floats beside the fox and waves, the fox smiles, {SLOW}"),
    ("First, the warm sun heats the pond, and tiny water drops float up into the sky.",
     f"sparkling water drops slowly rise from the pond toward the sky, the fox and the cloud watch, {SLOW}"),
    ("High up, the drops snuggle together and make a big, fluffy cloud, just like me.",
     f"tiny drops gather into the cloud and it grows bigger and fluffier, the fox looks up, {SLOW}"),
    ("When the cloud gets heavy, the drops fall down as rain. Plip, plop!",
     f"rain falls gently from the gray cloud, the fox holds the red umbrella and smiles, {SLOW}"),
    ("The rain fills the pond, and the sun lifts it up again. Round and round!",
     f"the sun shines, a rainbow glows, sparkles rise from the full pond, the fox waves, {SLOW}"),
]
