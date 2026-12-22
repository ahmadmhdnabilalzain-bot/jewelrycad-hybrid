"""Hinge and catch of a hinged bangle: joints.hinge at +X and the latching box clasp at -X, made for one band.

Bangle frame (bracelet.bangle's): the inner oval lies in the XZ plane, centred on the origin, long axis along X; the
band's width runs along Y. The bangle splits at z = 0. The bottom half carries the clasp's box, the top half its tongue.

    pair = bangle_joints(band_w=10.5, thick=1.6, inner=(60.3, 50.8), karat=18)
    bottom, top = pair.split(band)        # the closed band (with its ornament) cut, cleared and joined to both joints
    pair.failures(band)                   # [] when both halves are whole, latch, and swing open over pair.motion
    pair.bodies, pair.bought              # hinge pin and safety: 3DM Findings layer, spec-sheet lines

The clasp is curved about the hinge axis: the tongue leaves the box by turning about the pin, and a straight one would
jam (10 mm of travel at a 65 mm radius drifts 0.8 mm sideways, more than the 0.3 clearance).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

import findings as F

from .base import CLEARANCE, Joint, JointError, Motion, box
from .box_clasp import OPEN_DEG as SAFETY_OPEN_DEG
from .box_clasp import LIP_T, box_clasp, spring_length
from .check import MOTION_STEPS, OVERLAP_MM3, escape_offset, overlap
from .hinge import hinge

SPLIT_GAP = CLEARANCE
OPEN_DEG = 90.0  # how far the halves are checked to swing; inferred: the mouth is then wider than the wrist is thick
BANGLE_SCALE_FROM = 10.0  # band width from which the hinge takes the bangle pin (EE1/EE2 bands are 10.5-11 wide)
HINGE_INSET = 1.2  # the hinge is this much shorter than the band is wide, for the pin's two heads (0.55 each)
HINGE_LEAF = 2.0  # inferred: enough to root in the transition block
BLEND = 4.0  # length along the band over which a joint's end tapers into it; inferred
CLASP_OVER = 2.0  # clasp height beyond the band thickness when it can be chosen; inferred (box_clasp sets the minimum)
FACETS = 720


def _oval(a: float, b: float) -> m3d.CrossSection:
    t = np.linspace(0, 2 * np.pi, FACETS, endpoint=False)
    return m3d.CrossSection([np.c_[a * np.cos(t), b * np.sin(t)]])


def _across(section: m3d.CrossSection, width: float) -> m3d.Manifold:
    """A section drawn in (x, z), extruded over the band width along Y."""
    return section.extrude(width).translate([0, 0, -width / 2]).rotate([90, 0, 0])


def nominal_band(inner: tuple, band_w: float, thick: float) -> m3d.Manifold:
    """The plain closed band the joints are sized for."""
    oval = _oval(inner[0] / 2, inner[1] / 2)
    return _across(oval.offset(thick, m3d.JoinType.Round, 2.0, FACETS) - oval, band_w)


@dataclass(frozen=True)
class BangleJoints:
    hinge: Joint
    catch: Joint  # as built, in its own frame (box_clasp.safety_failures reads it)
    catch_placed: Joint
    motion: Motion  # the top half against the bottom one; 0 = closed
    blends: dict  # {'a': bottom, 'b': top}: tapers from the joints' ends into the band, part of the halves
    dims: dict
    notes: tuple

    @property
    def bodies(self) -> tuple:
        """The bodies that are not cast, in the bangle frame: hinge pin, and the safety if there is one."""
        return tuple(b for j in (self.hinge, self.catch_placed) for b in j.bodies if not b.cast)

    @property
    def bought(self) -> list:
        return self.hinge.bought + self.catch_placed.bought

    def _half(self, band: m3d.Manifold, side: str, pressed: bool = False) -> m3d.Manifold:
        far = 10 * (abs(self.motion.origin[0]) + 10)
        sign = 1 if side == "b" else -1

        def beyond(start):
            return tuple(sorted((sign * start, sign * far)))

        # beside the knuckles the band starts further back: the clearance round them would leave a knife edge
        keep = (box((-far, 0), (-far, far), beyond(SPLIT_GAP / 2))
                + box((-0.01, far), (-far, far), beyond(self.hinge.dims["od"] / 2)))
        host = (band ^ keep) + self.blends[side]
        catch = self.catch_placed
        if pressed:
            bodies = tuple(b if b.name not in catch.release.shapes else
                           type(b)(b.name, catch.release.shapes[b.name], b.side, b.cast, b.bought)
                           for b in catch.bodies)
            catch = Joint(catch.kind, bodies, catch.anchors, catch.clearance, keepout=catch.keepout)
        out = catch.fuse(self.hinge.fuse(host, side), side)
        pieces = len(out.decompose())
        if pieces != 1:
            raise JointError(f"bangle: the {'top' if side == 'b' else 'bottom'} half is {pieces} pieces, expected 1; "
                             "the band does not reach a joint")
        return out

    def split(self, band: m3d.Manifold) -> tuple[m3d.Manifold, m3d.Manifold]:
        """(bottom, top): the two cast halves of a closed band, closed position."""
        return self._half(band, "a"), self._half(band, "b")

    def failures(self, band: m3d.Manifold, steps: int = MOTION_STEPS) -> list[str]:
        """The finished halves: closed with the clearance, held together by the pin and the latch, and free to swing
        over the whole motion once the button is pressed and the safety is lifted."""
        bottom, top = self.split(band)
        pin = next(b.solid for b in self.bodies if b.name == "pin")
        out = []
        gap = bottom.min_gap(top, 1.0)
        if gap < CLEARANCE - 0.01:
            out.append(f"bangle: closed, the halves are {gap:.3f} apart, need {CLEARANCE}")
        off = escape_offset(bottom + pin, top)
        if off is not None:
            out.append(f"bangle: the top half comes off at offset {off} mm")
        first = math.degrees((2 * CLEARANCE + LIP_T) / self.motion.origin[0] / 2)  # the catch meets the lip in here
        if all(overlap(bottom, top.transform(self.motion.matrix(float(d)))) <= OVERLAP_MM3
               for d in np.linspace(0, first, steps)):
            out.append("bangle: it swings open without pressing the button")
        pressed = self._half(band, "b", pressed=True)
        lifted = self.catch_placed.release.shapes.get("safety")
        fixed = bottom + pin + lifted if lifted is not None else bottom + pin
        for deg in np.linspace(self.motion.lo, self.motion.hi, steps):
            v = overlap(fixed, pressed.transform(self.motion.matrix(float(deg))))
            if v > OVERLAP_MM3:
                out.append(f"bangle: open {deg:.1f}° the halves collide by {v:.4f} mm3")
        return out


def _taper(solid: m3d.Manifold, end: m3d.Manifold, band: m3d.Manifold, z: tuple, inner: tuple) -> m3d.Manifold:
    """Hull of a joint's end and the band beside it, clear of the wrist."""
    slab = band ^ box((-200, 200), (-200, 200), z)
    near = max(slab.decompose(), key=lambda m: m.bounding_box()[3] * np.sign(solid.bounding_box()[0]))
    return m3d.Manifold.batch_hull([solid ^ end, near]) - _across(_oval(inner[0] / 2, inner[1] / 2), 400)


def bangle_joints(band_w: float, thick: float = 1.6, inner: tuple = (60.3, 50.8), karat: int = 18,
                  clasp_len: float | None = None, safety: bool = True) -> BangleJoints:
    """Hinge and catch for a band `band_w` wide and `thick` thick (as built, karat already applied) on the inner oval
    `inner` (long axis, short axis). `clasp_len`: box length, by default the shortest whose spring stays elastic."""
    a = inner[0] / 2
    length = band_w - HINGE_INSET
    h = hinge(length, karat, scale="bangle" if band_w >= BANGLE_SCALE_FROM else "rivet", leaf_len=HINGE_LEAF)
    hx = a + h.dims["od"] / 2  # the knuckles' wrist side is flush with the band's
    # joint X → world Y, joint Y → world Z, joint Z → world X
    h = h.placed(np.array([[0, 0, 1, hx], [1, 0, 0, 0], [0, 1, 0, 0]], float))
    catch = box_clasp(band_w, karat, length=clasp_len or spring_length(karat), height=thick + CLASP_OVER, safety=safety,
                      swing_radius=a + hx)
    L, W, H = catch.dims["box"]
    # joint X → world -Y, joint Y → world Z, joint Z → world -X; its wrist face lies on the oval's end
    placed = catch.placed(np.array([[0, 0, -1, -a - H / 2], [-1, 0, 0, 0], [0, 1, 0, 0]], float))
    band = nominal_band(inner, band_w, thick)
    back = CLEARANCE / 2 + catch.dims["cover"]
    ends = {"a": -L - CLEARANCE / 2, "b": back}
    everywhere = (-200.0, 200.0)
    blends = {}
    for side, sign in (("a", -1), ("b", 1)):
        z_clasp, z_leaf = abs(ends[side]), abs(h.anchors[side].point[2])
        end = box(everywhere, (-W / 2, W / 2), tuple(sorted((sign * (z_clasp - 0.3), sign * 200.0))))
        leaf = box(everywhere, everywhere, tuple(sorted((sign * (z_leaf - HINGE_LEAF + 0.1), sign * 200.0))))
        beside = tuple(sorted((sign * z_clasp, sign * (z_clasp + BLEND))))
        by_leaf = tuple(sorted((sign * (z_leaf - HINGE_LEAF), sign * (z_leaf + BLEND))))
        half = placed.cast_half(side) ^ end
        blends[side] = (_taper(half, end, band, beside, inner) + _taper(h.cast_half(side), leaf, band, by_leaf, inner))
    dims = {"hinge": h.dims, "hinge_axis_x": round(hx, 3), "clasp": {k: catch.dims[k] for k in
            ("box", "engage", "strain", "strain_limit")}, "open_deg": OPEN_DEG,
            "mouth_mm": round(2 * 2 * a * math.sin(math.radians(OPEN_DEG / 2)), 1),
            "safety_open_deg": SAFETY_OPEN_DEG if safety else None}
    notes = tuple(dict.fromkeys(catch.notes + h.notes))
    return BangleJoints(h, catch, placed, Motion("rotate", (0, 1, 0), 0.0, OPEN_DEG, (hx, 0, 0)), blends, dims, notes)
