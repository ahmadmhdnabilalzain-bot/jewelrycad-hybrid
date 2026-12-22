"""Tube-and-pin hinge: alternating knuckles on two leaves, a bought pin riveted through them.

Knuckles come from findings.hinge_knuckles (odd count, FCW-073). Two sourced scales:
    rivet   pin 0.8 in a 2.5 knuckle (GLBR-0020 bracelet pivots): links, pendants, earrings
    bangle  pin 2.0, wall 0.9 (EE1/EE2, vs_bangle_hinge): bangles, wide cuffs
"""
from __future__ import annotations

import findings as F

from .base import Anchor, Body, CLEARANCE, Joint, JointError, Motion, box, cylinder_x, union

SCALES = {"rivet": {"pin": 0.8, "wall": 0.74}, "bangle": {"pin": None, "wall": None}}  # None: findings defaults
BANGLE_FROM_MM = 12.0  # hinges at least this long take the bangle pin by default
FIVE_KNUCKLES_FROM_MM = 12.0  # FCW-073: 5-7 knuckles for long hinges
RIVET_HEAD_OVER = 0.6  # the peened head is this much wider than the bore: 0.3 of bearing per side
HEAD_T = 0.5
HEAD_PLAY = 0.05  # end play of the riveted pin (the designers' radial play, GLBR-0020)
ROOT_EMBED = 0.1  # overlap that fuses a web into its knuckle
RANGE_DEG = 120.0  # each way from flat


def hinge(length: float, karat: int = 18, scale: str | None = None, leaf_len: float = 3.0,
          thick: float = 1.2) -> Joint:
    """A hinge `length` mm long (across the piece, along X), axis on the X axis. Each half is its knuckles plus a
    flat leaf `leaf_len` long and `thick` thick (karat-scaled) reaching out to the host; side a to -Y, b to +Y."""
    scale = scale or ("bangle" if length >= BANGLE_FROM_MM else "rivet")
    if scale not in SCALES:
        raise JointError(f"hinge: unknown scale {scale!r}, one of {sorted(SCALES)}")
    n = 5 if length >= FIVE_KNUCKLES_FROM_MM else 3
    try:
        ka, kb, pin = F.hinge_knuckles(length, n, karat, axial_gap=CLEARANCE + 0.05, **SCALES[scale])
    except ValueError as e:
        raise JointError(f"hinge: {e}") from e
    od, hole, d_pin = ka.dims["od"], ka.dims["hole"], ka.dims["pin"]
    t = F.karat_value(thick, "flat", karat)
    start = od / 2 + CLEARANCE + 0.05  # the leaf stops clear of the other half's knuckles
    end = start + leaf_len
    bore = cylinder_x(-length, length, hole / 2)
    halves = {}
    for name, own, sign in (("a", ka, -1), ("b", kb, 1)):
        knuckles = own.manifold()
        y = sorted((sign * start, sign * end))
        plate = box((-length / 2, length / 2), y, (-t / 2, t / 2))
        webs = []
        for k in knuckles.decompose():
            bb = k.bounding_box()
            wy = sorted((sign * (hole / 2 + ROOT_EMBED), sign * (start + ROOT_EMBED)))
            webs.append(box((bb[0], bb[3]), wy, (-t / 2, t / 2)))
        halves[name] = union([plate, *webs]) - bore + knuckles
    head_d = hole + RIVET_HEAD_OVER
    reach_x = length / 2 + HEAD_PLAY
    rivet = union([cylinder_x(-reach_x - 0.01, reach_x + 0.01, d_pin / 2),
                   cylinder_x(-reach_x - HEAD_T, -reach_x, head_d / 2),
                   cylinder_x(reach_x, reach_x + HEAD_T, head_d / 2)])
    bought = dict(pin.bought, note="riveted at the bench: peen both ends to the head shown in the 3DM")
    bodies = (Body("a", halves["a"], "a"), Body("b", halves["b"], "b"),
              Body("pin", rivet, "a", cast=False, bought=bought))
    anchors = {"a": Anchor((0, -end, 0), (0, -1, 0), length, t), "b": Anchor((0, end, 0), (0, 1, 0), length, t)}
    keepout = {"a": cylinder_x(-length / 2 - 1, length / 2 + 1, start - 0.05),
               "b": cylinder_x(-length / 2 - 1, length / 2 + 1, start - 0.05)}
    dims = dict(ka.dims, scale=scale, head_d=round(head_d, 3), leaf=(leaf_len, t), reach_y=round(end, 3))
    return Joint("pin hinge", bodies, anchors, CLEARANCE, Motion("rotate", (1, 0, 0), -RANGE_DEG, RANGE_DEG),
                 keepout=keepout, dims=dims, notes=tuple(ka.notes + pin.notes))
