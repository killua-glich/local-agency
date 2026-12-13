NAME = "kids"
VOICE, RATE = "Samantha", 150  # slow, warm: toddler-friendly pacing

# Flat 2D storybook: LTX's cartoon styles show fewer temporal artifacts than photoreal, and flat looks forgive drift.
STYLE = (
    "flat 2D children's picture book illustration, paper cutout style, cel-shaded, soft bold outlines, "
    "pastel colors, simple rounded shapes, flat colors with no realistic shading, gentle slow camera, no text"
)
FOX = "a small round orange fox with a blue scarf and big friendly eyes"
BUNNY = "a small blue bunny with long floppy ears"
FROG = "a small green frog with a wide smile"
TRIO = f"{FOX}, {BUNNY}, and {FROG}"

SEEDS = {7: 707, 9: 909, 10: 1010, 11: 1111, 12: 1313}  # fresh seeds for re-rendered shots

# first-frame anchor images (image-to-video) for shots where text-only prompts blend characters
ANCHORS = {**{i: f"out/kids25/keyframes/kf{i}.png" for i in range(1, 12)}, 12: "out/kids25/anchors/kf_shot12.png"}  # ComfyUI keyframe (FLUX.2 klein) from the trio anchor

SHOTS = [
    ("Fern the fox loves sunny days.",
     f"{FOX} skips happily through a sunny green meadow with yellow flowers"),
    ("Uh oh! Here come the rain clouds.",
     f"{FOX} looks up as soft gray clouds roll across the sky over the meadow"),
    ("Plip, plop! Fern opens her red umbrella.",
     f"raindrops fall and {FOX} opens a big red umbrella in the rain"),
    ("Look! Bunny is all wet.",
     f"{BUNNY} shivers in the rain beside a tree, looking sad, {FOX} with a red umbrella in the distance"),
    ("Come under with me, said Fern.",
     f"{FOX} tilts a big red umbrella and {BUNNY} happily steps under it"),
    ("Then Frog hopped by, splashing in a puddle.",
     f"{FROG} hops and splashes in a puddle in the rain, smiling"),
    ("There is room for everyone.",
     f"on the left {FOX}, in the middle {BUNNY}, on the right {FROG}, "
     "all three squeezed side by side under one big red umbrella, smiling, front view"),
    ("Together, they stay warm and dry.",
     f"{FOX}, {BUNNY} and {FROG} walk together under a red umbrella through gentle rain"),
    ("Splash, splash! They jump in the puddles together.",
     f"{TRIO} jump and splash together in a big puddle, sparkling water drops, the sun peeking out"),
    ("Then the rain stops, and the sun comes out.",
     "the rain stops and warm sun rays break through soft clouds over a green meadow, "
     f"{FOX}, {BUNNY} and {FROG} look up smiling"),
    ("And look! A big, bright rainbow.",
     f"a big bright rainbow arches over the meadow, {TRIO} sit together on the grass looking up at it, seen from behind"),
    ("Sharing makes every day sunny.",
     "the orange fox, the blue bunny and the green frog wave happily at the camera with a gentle bounce, "
     "flowers sway in the breeze and clouds drift slowly under the pastel rainbow"),
]
