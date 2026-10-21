"""Self-check for engine/inlays.py face detection (issue #193, CB03 hedgehog).

A synthetic photo of white metal with the traps CB03's photo has:
- a dark navy eye seen edge-on (S ≈ 0.22, under the strict 0.28 blue floor) next to a clear sapphire eye
- a long saturated blue sliver (a facet reflection, more saturated than the far eye)
- a black-diamond nose that reads dark grey (V ≈ 0.37, above the strict 0.30 black cap), below and between the eyes
- black facet shadows on the body, darker than the nose, away from the face
and the CB05 trap: a green cabochon with a weak green reflection in its own collet, beside it.
The detector must take both eyes and the nose, never the sliver or a facet shadow, and never the reflection.
Run: uv run python engine/test_inlays_face.py"""
import math

import numpy as np

import inlays

N = 900


def canvas():
    rgb = np.ones((N, N, 3)) * 0.97          # white background
    yy, xx = np.mgrid[:N, :N]
    mask = (xx - 450) ** 2 / 400 ** 2 + (yy - 450) ** 2 / 380 ** 2 <= 1
    rgb[mask] = (0.86, 0.86, 0.87)            # polished white gold
    return rgb, mask, xx, yy


def hsv_rgb(h, s, v):
    c = v * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
    return np.array([r, g, b]) + (v - c)


def ellipse(xx, yy, c, a, b, ang=0.0):
    ca, sa = math.cos(ang), math.sin(ang)
    dx, dy = xx - c[0], yy - c[1]
    u, v = dx * ca + dy * sa, -dx * sa + dy * ca
    return (u / a) ** 2 + (v / b) ** 2 <= 1


def near(regs, role, xy, tol=8):
    return [r for r in regs if r.role == role and math.dist(r.centre_px, xy) <= tol]


# --- CB03: eyes and nose of a face on a field of facet shadows ---------------------------------------------------
rgb, mask, xx, yy = canvas()
EYE1, EYE2, NOSE = (420, 300), (500, 285), (530, 370)
SLIVER, FACETS = (700, 330), [(250, 600), (390, 160), (650, 620), (300, 420)]
rgb[ellipse(xx, yy, EYE1, 13, 11)] = hsv_rgb(222, 0.42, 0.62)    # clear sapphire
rgb[ellipse(xx, yy, EYE2, 13, 5, 0.3)] = hsv_rgb(232, 0.23, 0.55)  # edge-on, dark navy: weak blue
rgb[ellipse(xx, yy, SLIVER, 26, 4, 0.9)] = hsv_rgb(229, 0.36, 0.50)  # facet reflection: strong blue, a sliver
rgb[ellipse(xx, yy, NOSE, 11, 9)] = hsv_rgb(200, 0.08, 0.37)     # black diamond: dark grey, not "black"
for f in FACETS:                                                   # facet shadows: truly black, compact
    rgb[ellipse(xx, yy, f, 14, 9, 0.5)] = hsv_rgb(200, 0.1, 0.18)
spec = {"symmetry": "mirror", "techniques": ["pave.bead_set"], "stones": [
    {"role": "melee", "shape": "round", "count": 24, "setting": "pave"},
    {"role": "eye", "shape": "round", "count": 2, "setting": "bezel", "colour": "blue"},
    {"role": "accent", "shape": "round", "count": 1, "setting": "bezel", "colour": "black",
     "setting_detail": "black diamond nose"}]}

strict = inlays.colour_classes(rgb, mask)
assert strict["blue"][EYE2[1], EYE2[0]] == 0, "the far eye is under the strict blue floor (the trap)"
assert strict["black"][NOSE[1], NOSE[0]] == 0, "the nose is above the strict black cap (the trap)"
assert strict["blue"][SLIVER[1], SLIVER[0]] == 1 and strict["black"][FACETS[0][1], FACETS[0][0]] == 1

regs = inlays.detect(rgb, mask, spec)
eyes = [r for r in regs if r.role == "eye"]
noses = [r for r in regs if r.role == "accent"]
print("CB03-like:", [(r.role, tuple(round(v) for v in r.centre_px)) for r in regs])
assert len(eyes) == 2 and near(eyes, "eye", EYE1) and near(eyes, "eye", EYE2), "both eyes, the edge-on one too"
assert not near(regs, "eye", SLIVER, 30), "a facet sliver is never an eye"
assert len(noses) == 1 and near(noses, "accent", NOSE), "the nose is the dark spot in the face"
assert not any(near(regs, "accent", f, 30) for f in FACETS), "a facet shadow is never the nose"

# a face whose nose the photo does not show (CB21: the snout tip is pavé at this angle): no nose, not a shadow
rgb2 = rgb.copy()
rgb2[ellipse(xx, yy, NOSE, 12, 10)] = (0.86, 0.86, 0.87)
regs2 = inlays.detect(rgb2, mask, spec)
assert not [r for r in regs2 if r.role == "accent"], "no nose holder on a facet shadow when the nose is hidden"
assert len([r for r in regs2 if r.role == "eye"]) == 2

# the strict path is unchanged: with a strong far eye the pair comes from the strict classes alone
rgb3 = rgb.copy()
rgb3[ellipse(xx, yy, EYE2, 13, 5, 0.3)] = hsv_rgb(222, 0.42, 0.62)
regs3 = inlays.detect(rgb3, mask, spec)
assert near(regs3, "eye", EYE1) and near(regs3, "eye", EYE2)

# --- CB05: a cabochon's reflection in its own collet is not a second eye ----------------------------------------
rgb, mask, xx, yy = canvas()
CAB, EYE, GLINT = (450, 250), (300, 420), (450, 312)
rgb[ellipse(xx, yy, CAB, 55, 45)] = hsv_rgb(140, 0.75, 0.70)      # emerald cabochon
rgb[ellipse(xx, yy, GLINT, 10, 6)] = hsv_rgb(140, 0.22, 0.55)     # its reflection in the collet, just under it
rgb[ellipse(xx, yy, EYE, 12, 11)] = hsv_rgb(150, 0.6, 0.55)       # the one eye the side view shows
spec5 = {"symmetry": "none", "stones": [
    {"role": "centre", "shape": "cabochon", "count": 1, "setting": "bezel", "colour": "green"},
    {"role": "eye", "shape": "round", "count": 2, "setting": "bezel", "colour": "green"}]}
regs5 = inlays.detect(rgb, mask, spec5)
print("CB05-like:", [(r.role, tuple(round(v) for v in r.centre_px)) for r in regs5])
assert near(regs5, "centre", CAB, 10) and near(regs5, "eye", EYE)
assert not near(regs5, "eye", GLINT, 20) and len([r for r in regs5 if r.role == "eye"]) == 1

print("test_inlays_face: all checks passed")
