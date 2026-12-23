"""Cufflinks and a tie bar. Face +Z, top +Y, the back behind (-Z). Springs and swivels are bought, never cast.

Sizes: face 10-25 mm, stem 12-20 mm, tie bar 35-55 mm (knowledge: design_craft cufflink_construction and
tie_bar_construction); the stem default 12.7 mm is one bench forum's (low confidence). No source was found for the
other numbers (thicknesses, post and ear widths, the fixed back, the bar's width): they are choices, say so.

What the wearer feels:
- toggle: the bought swivel turns on a rivet 1.5 mm below the post's foot, so its end must have a radius of 1.5 mm or
  less to turn (our judgement; no swivel was measured). Ear gap 1.6 mm, about 1.75 after polishing (CD-051).
- post: 12.4 mm clear between a fixed face and its back, for a double cuff's four layers (our judgement: no source for
  the cloth's thickness). The fixed back is 4 x 3 mm seen end on, to pass a buttonhole (our judgement).
- tie bar: the grip gap and the spring are the bought clip's; only its two pads are cast, 0.7 mm proud (our judgement).
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

from cad.bracelets.model import Piece
from joints import rings

STEM_MM = 12.7
FACE_T, BACK_T, EDGE = 1.8, 3.0, 0.3
POST_D = 2.5
BUTTONHOLE_PASS_MM = 4.0        # the back, taken narrow side first
EAR_T, EAR_GAP, EAR_W, RIVET_D = 1.0, 1.6, 4.0, 1.0


@dataclass
class Dress:
    solid: m3d.Manifold
    bought: list                # [{"item": ..., "qty": ..., "spec": ...}]
    rivets: tuple = ()          # where a bought rivet passes: must stay clear of metal
    assembly: Piece | None = None   # linked castings, for the sign-off


def _pill(long: float, wide: float, t: float, n: int = 640) -> m3d.Manifold:
    """A bar with round ends along X, its edges chamfered; long == wide is a disc. Top at z = 0."""
    rim = m3d.Manifold.batch_hull([m3d.Manifold.cylinder(t - 2 * EDGE, wide / 2, wide / 2, n).translate([0, 0, EDGE - t]),
                                   m3d.Manifold.cylinder(t, wide / 2 - EDGE, wide / 2 - EDGE, n).translate([0, 0, -t])])
    half = (long - wide) / 2
    return m3d.Manifold.batch_hull([rim.translate([-half, 0, 0]), rim.translate([half, 0, 0])]) if half > 0 else rim


def _cufflink(face: float, back: str, stem: float) -> tuple[m3d.Manifold, m3d.Manifold | None]:
    end = -FACE_T - stem
    post = m3d.Manifold.cylinder(stem + EDGE, POST_D / 2, POST_D / 2, 128).translate([0, 0, end])
    one = _pill(face, face, FACE_T) + post
    if back == "fixed":
        return one + _pill(min(face * 0.7, 12.0), BUTTONHOLE_PASS_MM, BACK_T).translate([0, 0, end + EDGE]), None
    wide = EAR_GAP + 2 * EAR_T
    foot = m3d.Manifold.cube([wide, EAR_W, 1.0], True).translate([0, 0, end])
    pin = m3d.Manifold.cylinder(wide + 2, RIVET_D / 2, RIVET_D / 2, 128, True).rotate([0, 90, 0])
    hole_z = end - 2.0
    for side in (-1, 1):
        x = side * (EAR_GAP + EAR_T) / 2
        tip = m3d.Manifold.cylinder(EAR_T, EAR_W / 2, EAR_W / 2, 128, True).rotate([0, 90, 0]).translate([x, 0, hole_z])
        root = m3d.Manifold.cube([EAR_T, EAR_W, 0.5], True).translate([x, 0, end])
        one += m3d.Manifold.batch_hull([tip, root])
    return one + foot - pin.translate([0, 0, hole_z]), pin.translate([0, 0, hole_z])


def _chain_link(face: float, stem: float) -> list:
    """One chain-link cufflink as worn: two faces back to back along Y, a jump ring cast through their two eyes
    (joints.rings' sizes, turned finer than its 64 segments for the printed detail)."""
    z = rings.joint_sizes(18)
    half = z["pitch"] / 2
    reach = half + z["eye_od"] / 2 - 0.3     # the post ends 0.3 into the eye's outer side
    eye = rings.ring_solid(z["eye_id"], z["eye_wire"], "Z", 256, 96)
    disc = _pill(face, face, FACE_T).rotate([90, 0, 0])   # front to -Y
    post = m3d.Manifold.cylinder(stem / 2 - reach + EDGE, POST_D / 2, POST_D / 2, 128).rotate([90, 0, 0])
    a = disc.translate([0, -stem / 2 - FACE_T, 0]) + post.translate([0, -reach, 0]) + eye.translate([0, -half, 0])
    ring = rings.ring_solid(z["ring_id"], z["ring_wire"], "X", 256, 96)
    return [("a", a), ("ring", ring), ("b", a.rotate([0, 0, 180]))]


def cufflinks(face: float, back: str = "toggle", stem: float = STEM_MM) -> Dress:
    """A pair of round cufflinks, side by side. back: "toggle" (cast ears for a bought swivel), "fixed" (all cast)
    or "chain" (two faces each, linked in the casting)."""
    if back not in ("toggle", "fixed", "chain"):
        raise ValueError(f"cufflinks: back {back!r} is not built: 'toggle', 'fixed' or 'chain'")
    step = [face + 4, 0, 0]
    if back == "chain":
        one = _chain_link(face, stem)
        parts = [(f"{n}{i}", m.translate([i * step[0], 0, 0])) for i in (0, 1) for n, m in one]
        links = [(f"{end}{i}", f"ring{i}") for i in (0, 1) for end in "ab"]
        solid = m3d.Manifold.compose([m for _, m in parts])
        return Dress(solid, [], assembly=Piece("cufflinks", parts, stem, stem, links=links))
    one, pin = _cufflink(face, back, stem)
    bought = [] if pin is None else [{"item": "swivel (toggle) back, riveted", "qty": 2,
                                      "spec": f"fits a {EAR_GAP} mm ear gap, {RIVET_D} mm rivet"}]
    return Dress(one + one.translate(step), bought, () if pin is None else (pin, pin.translate(step)))


def tie_bar(long: float, wide: float = 5.0) -> Dress:
    """A face bar with two pads behind, where a bought sprung clip is soldered."""
    bar = _pill(long, wide, FACE_T)
    pad = _pill(6.0, 3.0, 1.0)
    for x in (-long / 4, long / 4):
        bar += pad.translate([x, 0, EDGE - FACE_T])
    return Dress(bar, [{"item": "sprung tie clip back", "qty": 1, "spec": f"about {long * 0.8:.0f} mm, soldered"}])
