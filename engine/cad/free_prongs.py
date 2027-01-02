"""Prongs placed where the photo has them on a stone's outline (cad.heads.claw_head places them by a rule per cut).

    head = free_prongs.head("pear", 6.0, 4.0, [(0, "v"), 120, 240], karat=18)      # a cad.types.Part, like claw_head's
    head = free_prongs.head("oval", 8.0, 6.0, [20, 160, 200, 340], karat=18, rails=2)

A place is the bearing of the prong seen from the table, in degrees: 0 is +x (the length axis; a pear's, heart's and
trillion's point), counter-clockwise. Give a number for a round prong, or (deg, "v") on a point or sharp corner, or
(deg, "tab") on a step cut's corner. Every other argument is claw_head's (rails, karat, claw_d, material, base_mm...).

Proven for stones 1.2 to 10 mm wide (cad/test_free_prongs.py, on the exported ring). Check a head before delivering:
cad.setting_proof.problems(head). Refusals (PlanGap) name the places and what to change."""
from __future__ import annotations

import math

import numpy as np

from cad import heads as H
from cad.types import PlanGap

WIDTHS_MM = (1.2, 10.0)     # the proven range
OPEN_AIM_DEG = 145.0        # the gate refuses over 150 (cad.quality.STONE); the founder's order aims under 145
KINDS = ("round", "v", "tab")


def layout(shape: str, L: float, W: float, places, d: float | None = None, *, karat: int | None = None) -> list:
    """The cad.heads.Claw of each place, in the order given. d: prong Ø (None: the bench rule's)."""
    if shape == "cabochon":
        raise PlanGap("a cabochon has no crown for these prongs to close over: hold it in a bezel (heads.bezel_head)")
    L, W = H.dims(shape, L, W)
    if not WIDTHS_MM[0] <= W <= WIDTHS_MM[1]:
        raise PlanGap(f"free prongs are proven for stones {WIDTHS_MM[0]:g} to {WIDTHS_MM[1]:g} mm wide, not {W:g}: "
                      "use heads.claw_head, or prove the size in cad/test_free_prongs.py first")
    asked = [(float(p[0]), p[1]) if isinstance(p, (tuple, list)) else (float(p), "round") for p in places]
    if len(asked) < 3:
        raise PlanGap(f"{len(asked)} prongs: a stone is held by at least 3; add one, or hold it in a bezel")
    for _, kind in asked:
        if kind not in KINDS:
            raise PlanGap(f"no prong kind {kind!r}: round, v or tab")
    if not d and karat is None:
        raise TypeError("free_prongs.layout: give the claw Ø or the order's karat")
    d = d or H.prong_d(W, karat, shape)
    outline = H.outline(shape, L, W)
    size = outline.length()
    along = np.linspace(0.0, size, 2880, endpoint=False)
    bearing = np.degrees(np.arctan2(*outline.along(along)[0].T[::-1]))
    claws = []
    for deg, kind in asked:
        u = along[int(np.argmin(np.abs((bearing - deg + 180) % 360 - 180)))]
        (q,), (n,) = outline.along(np.array([u]))
        arms = tuple(map(tuple, outline.along(np.array([u - H.V_ARM * d, u + H.V_ARM * d]))[0])) if kind == "v" else ()
        claws.append(H.Claw(tuple(q), tuple(n), kind, arms))
    _spaced(claws, asked, d)
    _closed_round(claws, L, W)
    return claws


def _spaced(claws, asked, d: float) -> None:
    for i, a in enumerate(claws):
        for j in range(i + 1, len(claws)):
            gap = math.dist(a.xy, claws[j].xy)
            if gap < d:
                raise PlanGap(f"the prongs at {asked[i][0]:g} and {asked[j][0]:g} deg are {gap:.2f} mm apart, under one "
                              f"prong Ø ({d:.2f}): move one, or give one prong there")


def _closed_round(claws, L: float, W: float) -> None:
    """No side left open: measured about the axis both as the stone is and as the gate reads a long stone (x / half
    length, y / half width)."""
    for sx, sy in ((1.0, 1.0), (2.0 / L, 2.0 / W)):
        at = np.sort([math.degrees(math.atan2(c.xy[1] * sy, c.xy[0] * sx)) % 360 for c in claws])
        gaps = np.diff(np.r_[at, at[0] + 360])
        i = int(np.argmax(gaps))
        if gaps[i] > OPEN_AIM_DEG:
            raise PlanGap(f"{gaps[i]:.0f} deg of the stone is left open (over {OPEN_AIM_DEG:g}): add a prong near "
                          f"{(at[i] + gaps[i] / 2) % 360:.0f} deg, or move its neighbours toward it")


def head(shape: str, L: float, W: float, places, *, karat: int, **claw_head_args):
    """A claw head (cad.heads.claw_head) with its prongs at `places`."""
    d = claw_head_args.get("claw_d") or H.prong_d(H.dims(shape, L, W)[1], karat, shape)
    return H.claw_head(shape, L, W, karat=karat, layout=layout(shape, L, W, places, d), **claw_head_args)
