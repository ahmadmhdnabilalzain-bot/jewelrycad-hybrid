"""The hinge and the clasp of a hinged bangle: two halves split at the major axis, the pin hinge of engine/joints at
the -X end, a push-button box clasp at the +X end. Units mm.

The clasp is one function (`latch`): switch there when brief 15's clasps land. Two spring arms cast on the top half
slide into a box in the bottom half; the barb at the end of each snaps outward into a window in the box's side wall
and its square back catches the wall between the window and the mouth. Pressing both barbs in through the windows
lets the top half swing up about the hinge pin: every surface runs on an arc about that pin."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import findings as F
import joints as J

from .bangle_curves import one_body, oval_curve
from .bangle_surfaces import Band, solid_band

SPLIT = 0.3  # gap between the closed halves
OPEN_DEG = 40.0
HINGE_MARGIN = 1.4  # band width less hinge length: the rivet heads and the soft edges
HINGE_OVER = 0.05  # metal of the band over the knuckles
HINGE_BLOCK = 4.5  # solid metal either side of the hinge
HINGE_WEB = 0.5  # metal between the knuckles' clearance and the wrist (min.wall.18k.stuller)
LEAF = 2.0
BOX_WALL, SIDE_WALL = 0.6, 0.8  # over and under the slot; beside it
SLOT_H = 1.5
PLAY = 0.12  # between an arm and the slot, every side
LIP = 0.35  # how far a barb reaches into its window (>= joints.MIN_ENGAGE after the finish)
ARM_T = 0.5
ARM_ROOM = 7.0  # free length of an arm inside the top half: 0.42 % at the barb, the 18k hardened limit (catches.spring_limit)
ARM_ROOT = 0.8  # arm length buried in the top half
BARB = (1.55, 1.3)  # distance of the barb's back from the split, and the barb's length
ARM_TIP = 0.6  # arm beyond the barb
WINDOW_PLAY = 0.15
TOP_BLOCK, BOTTOM_BLOCK = ARM_ROOM + ARM_ROOT + 0.7, sum(BARB) + ARM_TIP + 1.4  # solid metal the clasp needs
COLLAR_PROUD = 0.15  # the clasp's collar stands this far outside the band on each side
MAX_EDGE = 0.5


@dataclass(frozen=True)
class Latch:
    """The clasp in the worn position. arms: fused to the top half; arms_pressed: the same arms with both barbs
    pushed in, the state in which the bangle opens."""
    top_cut: m3d.Manifold
    bottom_cut: m3d.Manifold
    arms: m3d.Manifold
    arms_pressed: m3d.Manifold
    strain: float


@dataclass(frozen=True)
class Halves:
    top: m3d.Manifold
    bottom: m3d.Manifold
    pin: m3d.Manifold
    top_pressed: m3d.Manifold
    motion: J.Motion  # the top half about the pin
    bought: list
    strain: float

    def opened(self, deg: float, pressed: bool = True) -> m3d.Manifold:
        return (self.top_pressed if pressed else self.top).transform(self.motion.matrix(deg))


def end_band(band: Band, karat: int) -> tuple[Band, J.Joint]:
    """The plain solid collar a hinged band ends in (the band itself when it is plain), and its hinge."""
    width = max(band.width, 8.0 if karat > 18 else 7.0)
    joint = J.hinge(width - HINGE_MARGIN, karat, scale="rivet", leaf_len=LEAF)
    slot = 2 * F.karat_value(BOX_WALL, "flat", karat) + SLOT_H
    over_web = joint.dims["od"] + HINGE_OVER + J.CLEARANCE + F.karat_value(HINGE_WEB, "flat", karat)
    depth = max(band.depth, over_web, slot + 0.1)
    return Band("plain", width, round(depth, 2), 5.0), joint


def clasp_band(end: Band, inner: tuple, karat: int) -> Band:
    """The collar round the clasp, proud of the band. Its slot runs on an arc about the hinge pin while the band curls
    in faster on the oval, so it is deeper by that drift: the full wall stays over the slot to its far end."""
    a, b = inner[0] / 2, inner[1] / 2
    reach = ARM_ROOM + 0.3
    drift = reach ** 2 / 2 * (a / b ** 2 - 1 / (2 * a + end.depth))
    slot_top = F.karat_value(BOX_WALL, "flat", karat) + 0.05 + SLOT_H
    depth = max(end.depth, slot_top + drift + F.karat_value(BOX_WALL, "flat", karat))
    return Band("plain", end.width + 2 * COLLAR_PROUD, round(depth, 2), 5.0)


def _on_arc(polygons: list, z0: float, z1: float, axis_x: float, a: float) -> m3d.Manifold:
    """A plate drawn flat, in (v: distance past the split into the bottom half, y), between two heights over the
    inner face at the +X end, bent about the hinge pin."""
    rho = a - axis_x + (z0 + z1) / 2

    def bend(P):
        P = np.asarray(P)
        r, t = a - axis_x + P[:, 2], P[:, 0] / rho
        return np.c_[axis_x + r * np.cos(t), P[:, 1], -r * np.sin(t)]

    flat = m3d.Manifold.extrude(m3d.CrossSection([np.array(q, float) for q in polygons], m3d.FillRule.NonZero), z1 - z0)
    return flat.translate([0, 0, z0]).refine_to_length(MAX_EDGE).warp_batch(bend)


def _rect(v0, v1, y0, y1) -> list:
    return [(v0, y0), (v1, y0), (v1, y1), (v0, y1)]


def _eased(before, corner, after, reach: float = 0.3, n: int = 12) -> list:
    """The corner of an outline rounded over `reach` each way: a shallow crease reads as a coarse curve, and a spring
    should not have one."""
    p0, p1, p2 = (np.array(q, float) for q in (before, corner, after))
    a, c = (p1 + (q - p1) * min(reach / np.linalg.norm(q - p1), 0.5) for q in (p0, p2))
    return [tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * p1 + t * t * c) for t in np.linspace(0, 1, n + 1)]


def _arm(side: int, y_out: float, slot: float, press: float) -> list:
    """The outline of one arm, bent in by `press` at the barb as a spring held at its root."""
    back, length = BARB
    tip = back + length + ARM_TIP
    # the tip is square: a lead-in there left the 0.5 mm arm 0.3 mm thick; the barb's own slope guides it in
    foot, crest, heel = (back + length, y_out), (back + 0.35, slot + LIP), (back, slot + LIP)
    outer = [(tip, y_out), *_eased((tip, y_out), foot, crest), *_eased(foot, crest, heel, 0.15), heel, (back, y_out)]
    vs = np.linspace(back - 0.4, -ARM_ROOM, 12)
    outline = outer + [(v, y_out) for v in vs] + [(-ARM_ROOM - ARM_ROOT, y_out), (-ARM_ROOM - ARM_ROOT, y_out - ARM_T)]
    outline += [(v, y_out - ARM_T) for v in vs[::-1]] + [(tip, y_out - ARM_T)]
    P = np.array(outline, float)
    t = np.clip((P[:, 0] + ARM_ROOM) / (back + ARM_ROOM), 0, None)
    bow = np.where(t <= 1, (3 * t ** 2 - t ** 3) / 2, 1.5 * t - 0.5)  # a cantilever loaded at the barb
    P[:, 1] = side * (P[:, 1] - press * bow)
    return P[::-side].tolist()


def latch(collar: Band, a: float, axis_x: float, karat: int) -> Latch:
    """The clasp at the +X end of a bangle of inner half axis a, hinged about the Y line at x = axis_x."""
    wall = F.karat_value(BOX_WALL, "flat", karat)
    z0, z1 = wall + 0.05, wall + 0.05 + SLOT_H
    slot = collar.width / 2 - SIDE_WALL  # half width of the slot
    back, length = BARB
    floor = back + length + ARM_TIP + 0.3

    def plate(lo, hi, *polygons):
        return _on_arc(list(polygons), lo, hi, axis_x, a)

    window = back - WINDOW_PLAY, back + length + WINDOW_PLAY
    windows = [_rect(*window, *sorted((s * (slot - 0.2), s * collar.width))) for s in (-1, 1)]
    press = LIP + 0.06
    arms = [J.base.union(plate(z0 + PLAY, z1 - PLAY, _arm(s, slot - PLAY, slot, p)) for s in (-1, 1))
            for p in (0.0, press)]
    strain = 1.5 * ARM_T * press / (ARM_ROOM + back) ** 2
    # slot and windows are one outline, bent once: two bendings of one face leave ridges that read as a coarse curve
    return Latch(plate(z0, z1, _rect(-ARM_ROOM, 0.5, -slot, slot)),
                 plate(z0, z1, _rect(-0.5, floor, -slot, slot), *windows), *arms, strain)


def close_halves(body: m3d.Manifold, end: Band, joint: J.Joint, inner: tuple, karat: int) -> Halves:
    """Split a finished band at its major axis, and give it the hinge and the clasp."""
    a = inner[0] / 2
    curve = oval_curve(inner, end.depth / 2)
    turn = curve.length
    collar = clasp_band(end, inner, karat)
    clasp_block = solid_band(oval_curve(inner, collar.depth / 2), collar, -BOTTOM_BLOCK, TOP_BLOCK)
    hinge_block = solid_band(curve, end, turn / 2 - HINGE_BLOCK, turn / 2 + HINGE_BLOCK)
    axis_x = -(a + end.depth - joint.dims["od"] / 2 - HINGE_OVER)
    clasp = latch(collar, a, axis_x, karat)
    # a plain band is solid there already: two facettings of one surface laid over each other leave ridges that
    # read as a coarse curve
    missing = (hinge_block - body).volume()
    body = J.base.union([body, clasp_block, *([hinge_block] if missing > 0.5 else [])])
    big = 4 * a
    top = body ^ J.base.box((-big, big), (-big, big), (SPLIT / 2, big))
    bottom = body ^ J.base.box((-big, big), (-big, big), (-big, -SPLIT / 2))
    # joint frame -> bangle: across the hinge X -> -Y, pull (side b, the top half) Y -> +Z, front Z -> -X (outward)
    placed = joint.placed(np.array([[0, 0, -1, axis_x], [-1, 0, 0, 0], [0, 1, 0, 0]], float))
    # square out to the face where the knuckles' clearance breaks it: the round cut alone leaves a feather edge
    reach = joint.dims["od"] / 2 + J.CLEARANCE
    notch = J.base.box((-big, axis_x), (-big, big), (-reach, reach))
    top, bottom = placed.fuse(top - clasp.top_cut - notch, "b"), placed.fuse(bottom - clasp.bottom_cut - notch, "a")
    motion = J.Motion("rotate", placed.motion.axis, 0.0, OPEN_DEG, placed.motion.origin)
    closed, pressed = (one_body(top + arms, "the top half") for arms in (clasp.arms, clasp.arms_pressed))
    return Halves(closed, one_body(bottom, "the bottom half"), placed.body("pin").solid, pressed, motion,
                  placed.bought, clasp.strain)


__all__ = ["BOTTOM_BLOCK", "HINGE_BLOCK", "Halves", "OPEN_DEG", "TOP_BLOCK", "close_halves", "end_band"]
