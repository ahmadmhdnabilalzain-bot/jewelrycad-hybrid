"""The crossover band (brief 16; training pair rg168): two strands that are one band at the back, part toward the head,
cross at each shoulder and frame an eye the head sits in, with a second, smaller twist before they merge.

Each strand is a closed band over the whole finger in the intent's ring-frame path (theta, w, t, y, r_in), y = +-s(a)
with a the angle from the head, so the two are mirror images across the band's centre plane.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import PchipInterpolator

from cad import shanks as SH

LAYOUT = "crossover"
STRAND_OVER_BAND_W = 0.6   # pairs/rg168: each strand about 0.6 of the 1.6 band
MIN_STRAND_W = 1.0         # CONVENTIONS §4: no band wall under 1.0
EYE_LENGTH_OVER_HEAD = 1.8  # the eye's half length over the head's half length (photo rg168: eye 3x the halo)
EYE_LAP = 0.35             # the strands lap the head's outermost stone by this share of their width
CROSS_DEG = (28.0, 55.0)   # the first crossing stays between these angles from the head
SECOND_LOBE_DEG = 32.0     # the second, smaller twist runs this far past the first crossing
SECOND_LOBE = 0.45         # ... this share of the eye's half opening to the other side
MERGE_DEG = 22.0           # past it each strand settles into its side of the one band over this arc
BACK_STEP_MM = 0.03        # strand 2 is this much thinner: no coincident outer faces where the two are one band


def strand_width(band_w: float) -> float:
    return round(max(MIN_STRAND_W, STRAND_OVER_BAND_W * band_w), 3)


def offsets(theta, half: float, merged: float, cross_deg: float) -> np.ndarray:
    """One strand's offset along the finger at theta (degrees from the head): `half` at the head, 0 at cross_deg,
    a lobe of SECOND_LOBE * half on the other side, then +`merged` (its side of the one band) to the bottom."""
    second = cross_deg + SECOND_LOBE_DEG
    knots = [(0.0, half), (cross_deg, 0.0), (cross_deg + SECOND_LOBE_DEG / 2, -SECOND_LOBE * half), (second, 0.0),
             (second + MERGE_DEG, merged), (180.0, merged)]
    # mirrored about the head and the bottom so the strand is level at both; monotone between knots (no overshoot)
    mirrored = [(-x, v) for x, v in knots[1:3]] + knots + [(360.0 - knots[-2][0], merged)]
    x, v = np.array(sorted(mirrored)).T
    return PchipInterpolator(x, v)(SH.head_angle(theta))


def strand_paths(base: dict, band_w: float, half: float, cross_deg: float) -> list[dict]:
    """The two strands' paths on the band's own samples `base` (its thickness and bore)."""
    w = strand_width(band_w)
    merged = max(0.0, (band_w - w) / 2.0)
    y = offsets(base["theta"], half, merged, cross_deg)
    out = []
    for sign, thinner in ((1.0, 0.0), (-1.0, BACK_STEP_MM)):
        out.append({"theta": list(base["theta"]), "w": [w] * len(y), "t": [round(t - thinner, 3) for t in base["t"]],
                    "y": [round(float(v), 4) for v in sign * y], "r_in": list(base["r_in"]), "mirror": True})
    return out


def fit_to_head(elements: list, head_stones: list, r0: float, report: list) -> None:
    """Open the eye to the head standing in it: its half opening from the head's stones across the finger, its length
    from their reach along the band. No head stone leaves the eye as band() drew it."""
    shank = next((e for e in elements if e.name == "shank"), None)
    if shank is None or shank.params.get("layout") != LAYOUT or not head_stones:
        return
    arms = [e for e in elements if e.name.startswith("arm_")]
    P = np.array([s.position for s in head_stones], float)
    d = np.array([max(s.size_mm) for s in head_stones], float)
    across, along = (float(np.max(np.abs(P[:, k]) + d / 2)) for k in (1, 0))
    band_w = float(shank.params["band_w"])
    w = strand_width(band_w)
    half = round(across + w * (0.5 - EYE_LAP), 3)
    cross = math.degrees(math.atan2(EYE_LENGTH_OVER_HEAD * along, r0))
    cross = round(float(np.clip(cross, *CROSS_DEG)), 1)
    for arm, path in zip(arms, strand_paths(shank.path, band_w, half, cross)):
        arm.path = path
        arm.params = {**arm.params, "offset_at_head": path["y"][0]}
    report.append({"element": "shank", "photo": "crossover framing the head", "sketch": "-",
                   "intent": f"two {w:.2f} strands, {2 * half:.2f} apart at the head (its stones {2 * across:.2f} "
                             f"wide), crossing at {cross:.0f} deg, one {band_w:.2f} band at the back",
                   "why": "cad.shank_crossover; analysis/pairs/rg168.md"})
