"""Cufflinks and a tie bar. Face +Z, top +Y, the back behind (-Z). Springs and swivels are bought, never cast.

Sizes: face 10-25 mm, stem 12-20 mm, tie bar 35-55 mm (knowledge: design_craft cufflink_construction and
tie_bar_construction); the stem default 12.7 mm is one bench forum's (low confidence). No source was found for the
other numbers (thicknesses, post and ear widths, the fixed back, the bar's width): they are choices, say so.

What the wearer feels:
- toggle: the bought swivel turns on a rivet 1.5 mm below the post's foot, so its end must have a radius of 1.5 mm or
  less to turn (our judgement; no swivel was measured). Ear gap 1.6 mm, about 1.75 after polishing (CD-051).
- post: 12.4 mm clear between a fixed face and its back, for a double cuff's four layers (our judgement: no source for
  the cloth's thickness). The fixed back is 4 x 3 mm seen end on, to pass a buttonhole (our judgement).
- chain: 1.0 mm wire in the loops and the link, 0.35 mm clear between them on each side, about 0.4 after polishing
  (our judgement).
- tie bar: the grip gap and the spring are the bought clip's; only its two pads are cast, 0.7 mm proud (our judgement).
"""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np

from cad.bracelets.model import Piece
from joints import rings

STEM_MM = 12.7
FACE_T, BACK_T, EDGE = 1.8, 3.0, 0.3      # EDGE: the radius of every rounded edge (our judgement)
POST_D = 2.5
FLARE = 0.7                  # the radius a post flares with into what it joins: looks and casts better (our judgement)
LINK_WIRE = 1.0              # the wire of the chain back's loops and link, which carry it (our judgement)
BUTTONHOLE_PASS_MM = 4.0        # the back, taken narrow side first
EAR_T, EAR_GAP, EAR_W, RIVET_D = 1.0, 1.6, 4.0, 1.0


@dataclass
class Dress:
    solid: m3d.Manifold
    bought: list                # [{"item": ..., "qty": ..., "spec": ...}]
    rivets: tuple = ()          # where a bought rivet passes: must stay clear of metal
    assembly: Piece | None = None   # linked castings, for the sign-off


def _arc(cx: float, cy: float, r: float, from_deg: float, to_deg: float, n: int = 32) -> list:
    a = np.radians(np.linspace(from_deg, to_deg, n + 1))
    return list(zip(cx + r * np.cos(a), cy + r * np.sin(a)))


def _turned(profile: list, n: int) -> m3d.Manifold:
    """A (radius, height) outline turned about Z."""
    return m3d.Manifold.revolve(m3d.CrossSection([profile]), n)


def _disc(r: float, t: float, n: int = 640) -> m3d.Manifold:
    """A disc with rounded edges, its top at z = 0."""
    e = min(EDGE, t / 2 - 0.01)
    return _turned([(0, -t), *_arc(r - e, -t + e, e, -90, 0), *_arc(r - e, -e, e, 0, 90), (0, 0)], n)


def _pill(long: float, wide: float, t: float) -> m3d.Manifold:
    """A bar with round ends along X, its edges rounded; long == wide is a disc. Top at z = 0."""
    disc, half = _disc(wide / 2, t), (long - wide) / 2
    return m3d.Manifold.batch_hull([disc.translate([-half, 0, 0]), disc.translate([half, 0, 0])]) if half > 0 else disc


def _boat(long: float, wide: float, t: float, top: float) -> m3d.Manifold:
    """The fixed back: a boat-shaped bar whose ends dome down, every edge round, so that it slips through a buttonhole."""
    a, b = long / 2 - EDGE, wide / 2 - EDGE
    ball = m3d.Manifold.sphere(EDGE, 96)
    balls = []
    for turn in np.linspace(0, 2 * np.pi, 160, endpoint=False):
        c, sn = np.cos(turn), np.sin(turn)
        x, y = a * np.sign(c) * abs(c) ** 0.8, b * np.sign(sn) * abs(sn) ** 0.8
        dome = 0.3 * t * (x / a) ** 2
        balls += [ball.translate([x, y, top - EDGE - dome]), ball.translate([x, y, top - t + EDGE + dome / 2])]
    return m3d.Manifold.batch_hull(balls)


def _post(length: float, foot: float = FLARE, sink: float = 0.2) -> m3d.Manifold:
    """A round post from z = 0 down to -length, flared into what it joins above and, by the radius `foot` (0: none),
    below; it sinks 0.2 into what is above and `sink` into what is below."""
    r, z = POST_D / 2, -length
    below = [(0, z - sink), (r + foot, z - sink), *_arc(r + foot, z + foot, foot, -90, -180)] if foot else [(0, z), (r, z)]
    return _turned([*below, *_arc(r + FLARE, -FLARE, FLARE, 180, 90), (r + FLARE, 0.2), (0, 0.2)], 160)


def _ear(x: float, z_root: float, z_pivot: float) -> m3d.Manifold:
    """One ear of the toggle's fork: a rounded tongue across X from the foot down to the pivot."""
    disc = _disc(EAR_W / 2, EAR_T, 160).translate([0, 0, EAR_T / 2]).rotate([0, 90, 0])
    return m3d.Manifold.batch_hull([disc.translate([x, 0, z_root]), disc.translate([x, 0, z_pivot])])


def _cufflink(face: float, back: str, stem: float) -> tuple[m3d.Manifold, m3d.Manifold | None]:
    end = -FACE_T - stem
    one = _pill(face, face, FACE_T)
    if back == "fixed":
        top = end + EDGE
        post = _post(-FACE_T - top, sink=0.5).translate([0, 0, -FACE_T])   # under the boat's rounded sides
        return one + post + _boat(min(face * 0.7, 12.0), BUTTONHOLE_PASS_MM, BACK_T, top), None
    wide, hole_z = EAR_GAP + 2 * EAR_T, end - 2.0
    post = _post(-FACE_T - (end + 0.5), foot=0.5).translate([0, 0, -FACE_T])     # 0.5: no wider than the fork
    foot = _pill(EAR_W, wide, 1.0).rotate([0, 0, 90]).translate([0, 0, end + 0.5])
    pin = m3d.Manifold.cylinder(wide + 2, RIVET_D / 2, RIVET_D / 2, 128, True).rotate([0, 90, 0]).translate([0, 0, hole_z])
    for side in (-1, 1):
        one += _ear(side * (EAR_GAP + EAR_T) / 2, end + 0.5 - EAR_W / 2, hole_z)     # level with the foot's top
    gap = m3d.Manifold.cube([EAR_GAP, 2 * EAR_W, 4.0], True).translate([0, 0, end - 0.5 - 2.0])
    return (one + post + foot) - gap - pin, pin


def _chain_link(face: float, stem: float) -> list:
    """One chain-link cufflink as worn: two faces back to back along Y, a link cast through their two loops. Each loop
    grows out of its post's end through a short cone. The link stands 0.35 mm clear inside each loop."""
    clear = rings.CLEARANCE + rings.MARGIN
    eye_id = LINK_WIRE + 2 * clear
    link_id = eye_id + 2 * LINK_WIRE + clear - LINK_WIRE
    half, outer = (link_id + LINK_WIRE) / 2, eye_id / 2 + LINK_WIRE
    mouth = half + outer - LINK_WIRE / 2               # the middle of the loop's wire on its post's side
    cone_long = 1.0
    eye = rings.ring_solid(eye_id, LINK_WIRE, "Z", 256, 96).translate([0, -half, 0])
    cone = m3d.Manifold.cylinder(cone_long, LINK_WIRE / 2, POST_D / 2, 160).rotate([90, 0, 0]).translate([0, -mouth, 0])
    top = stem / 2                                     # the face's back is at y = -stem / 2
    post = _post(top - mouth - cone_long + 0.05, foot=0).rotate([90, 0, 0]).translate([0, -top, 0])
    disc = _pill(face, face, FACE_T).rotate([90, 0, 0]).translate([0, -top - FACE_T, 0])     # front to -Y
    a = disc + post + cone + eye
    ring = rings.ring_solid(link_id, LINK_WIRE, "X", 256, 96)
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
