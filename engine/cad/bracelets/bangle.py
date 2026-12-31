"""Bangles, cuffs and woven strips (track K rebuilt on the bracelet contract). Kinds:

    bangle_slip_on   one closed round band the hand passes (sizing.round_inner)
    bangle_hinged    two cast halves on the wrist oval, a pin hinge and a push-button box clasp (bangle_hinge.py)
    cuff             one open oval band, its gap bracelet.CUFF_GAP at the back, rounded ends
    strip            a flat woven strip to the ordered length, a cast eye at each end, for the bench to bend

Surfaces plain, pave, braid and rope (a twisted bangle): bangle_surfaces.py. Stones: bangle_stones.py. The front of
the piece is the top, +Z. Units mm."""
from __future__ import annotations

from dataclasses import dataclass, replace

import manifold3d as m3d
import numpy as np

import bracelet as BR

from . import ends, sizing
from . import bangle_hinge as H
from .bangle_curves import Curve, one_body, oval_curve, straight_curve
from .bangle_stones import Layout, Setting, check_supported, needs
from .bangle_surfaces import Band, groove, solid_band
from .model import BraceletError, Design, Hinge, Piece

# (width, depth, crown power) of a band with no stones
BANDS = {"plain": (5.0, 2.0, 2.6), "pave": (5.0, 2.2, 4.0), "braid": (9.0, 4.2, 2.6), "rope": (4.0, 4.0, 2.0)}
CUFF_PLAIN = (6.0, 2.2, 2.6)
HINGED_PLAIN = (7.0, 3.0, 5.0)
HINGED_ROPE = 4.8  # N7's tube
STRIP_CAP = 2.5  # plain metal at each end of a strip, round the root of its eye
STRIP_DEPTH = 2.8  # a strip is bent at the bench: flatter than a rigid braid
WALL = {"plain": 1.0, "pave": 1.0, "braid": 0.75, "rope": None}  # over the hollow back; the twisted bar is solid
GROOVE_FROM_WIDTH = 6.5  # a narrower band stays solid
GROOVE_END = 1.5  # solid metal between the hollow and a cuff's rounded end


def band_for(design: Design, loop: float) -> Band:
    """The band's section: the family's own, widened and thickened to what the stones need."""
    s = design.surface
    width, depth, power = BANDS[s]
    if s == "plain" and design.kind != "bangle_slip_on":
        width, depth, power = CUFF_PLAIN if design.kind == "cuff" else HINGED_PLAIN
    if s == "rope" and design.kind == "bangle_hinged":
        width = depth = HINGED_ROPE
    if design.kind == "strip" and s != "rope":
        depth = STRIP_DEPTH
    need_width, need_wall = needs(design, loop)
    if s == "rope":
        return Band(s, width, depth, power)  # seats cut into it sit on a plain panel (_panel)
    width = max(width, need_width)
    wall = max(WALL[s], need_wall)
    hollow = width >= GROOVE_FROM_WIDTH and design.kind != "strip"
    depth = max(depth, wall + 0.9 if hollow else wall)
    band = Band(s, round(width, 2), round(depth, 2), max(power, 4.0) if design.gems and s == "plain" else power,
                wall if hollow else None)
    if design.kind == "bangle_hinged" and s != "braid":  # a plain band runs into its solid ends without a step
        end, _ = H.end_band(band, design.karat)
        band = replace(band, width=end.width, depth=end.depth, power=end.power)
    return band


def _panel(band: Band, design: Design, loop: float) -> Band:
    """The plain crown that seats are cut into, on a band whose own surface is a relief."""
    if band.surface in ("plain", "pave"):
        return band
    width, wall = needs(design, loop)
    return Band("plain", max(band.width, width), max(band.depth, wall), 4.0)


@dataclass(frozen=True)
class Body:
    metal: m3d.Manifold
    stones: list
    band: Band
    heads: set


def _body(design: Design, band: Band, curve: Curve, span: tuple, front: tuple, hollows: list,
          rounded: bool = False) -> Body:
    """The band over `span` with its stones about the middle of `front`, hollow at the back over `hollows` (all
    (from, to) along the curve)."""
    metal = solid_band(curve, band, *span, rounded)
    setting = Setting()
    if design.gems:
        panel = _panel(band, design, curve.length)
        setting = Layout(curve, panel, *front, sum(front) / 2, design.karat).place(design)
        if panel is not band and setting.seats:
            metal += solid_band(curve, panel, min(s[0] for s in setting.seats), max(s[1] for s in setting.seats))
    for lo, hi in hollows:
        cutter = groove(curve, band, lo, hi)
        if cutter is not None:
            metal -= cutter
    return Body(one_body(setting.apply(metal), "the band"), setting.stones, band, setting.heads)


def inner_axis(solids, inner: tuple) -> float:
    """The measured inner diameter or major axis: that of the largest oval of the ordered shape that fits inside."""
    a, b = inner[0] / 2, inner[1] / 2
    scale = min(float(np.hypot(V[:, 0] / a, V[:, 2] / b).min())
                for V in (np.asarray(m.to_mesh().vert_properties)[:, :3] for m in solids))
    return 2 * a * scale


def _oval_loop(design: Design, inner: tuple) -> tuple[Band, Curve]:
    band = band_for(design, BR.ellipse_perimeter(inner[0] / 2 + 2, inner[1] / 2 + 2))
    return band, oval_curve(inner, band.depth / 2)


def _notes(design: Design, body: Body, how: str) -> list:
    b = body.band
    back = "solid" if b.wall is None else f"open back, wall {b.wall:.2f}"
    return [f"size: {how}", f"band {b.width:.1f} x {b.depth:.1f} mm, {b.surface}, {back}",
            *(f"not built: {x}" for x in design.unbuilt)]


def slip_on(design: Design) -> Piece:
    d, how = sizing.round_inner(design.order)
    band, curve = _oval_loop(design, (d, d))
    L = curve.length
    body = _body(design, band, curve, (0.0, L), (-L / 4, 3 * L / 4), [(0.0, L)])
    return Piece(design.kind, [("bangle", body.metal)], inner_axis([body.metal], (d, d)), d, body.stones,
                 heads=body.heads, notes=_notes(design, body, how))


def cuff(design: Design) -> Piece:
    inner, how = sizing.oval_inner(design.order)
    band, curve = _oval_loop(design, inner)
    L = curve.length
    low = (curve.s > 0.75 * L) & (curve.s < L)  # from the back (-Z) round to +X
    start = float(np.interp(BR.CUFF_GAP / 2, curve.P[low][:, 0], curve.s[low])) - L
    end = L / 2 - start
    tip = band.width / 2
    body = _body(design, band, curve, (start, end), (start + tip, end - tip),
                 [(start + tip + GROOVE_END, end - tip - GROOVE_END)], rounded=True)
    return Piece(design.kind, [("cuff", body.metal)], inner_axis([body.metal], inner), inner[0], body.stones,
                 heads=body.heads, notes=[*_notes(design, body, how), f"gap {BR.CUFF_GAP} mm"])


def hinged_halves(design: Design) -> tuple[H.Halves, Body, tuple, str]:
    """(the halves with their mechanism, the band they were cut from, the inner oval, how it was sized)."""
    inner, how = sizing.oval_inner(design.order)
    band, curve = _oval_loop(design, inner)
    end, joint = H.end_band(band, design.karat)
    L = curve.length
    clear = H.TOP_BLOCK + 0.5  # the same margin at both ends keeps the stones centred on the top
    hollows = [(H.TOP_BLOCK, L / 2 - H.HINGE_BLOCK), (L / 2 + H.HINGE_BLOCK, L - H.BOTTOM_BLOCK)]
    body = _body(design, band, curve, (0.0, L), (clear, L / 2 - clear), hollows)
    return H.close_halves(body.metal, end, joint, inner, design.karat), body, inner, how


def hinged(design: Design) -> Piece:
    halves, body, inner, how = hinged_halves(design)
    parts = [("bangle_top", halves.top), ("bangle_bottom", halves.bottom)]
    opening = (f"opens {H.OPEN_DEG:.0f} deg: press both barbs in through the windows of the clasp box "
               f"({100 * halves.strain:.2f} % strain in the arms)")
    return Piece(design.kind, parts, inner_axis([m for _, m in parts], inner), inner[0], body.stones,
                 hardware=[("hinge_pin", halves.pin)],
                 hinges=[Hinge(halves.motion, ("bangle_top",), pressed=(("bangle_top", halves.top_pressed),))],
                 castings=(("bangle_top",), ("bangle_bottom",)),
                 links=[("bangle_top", "bangle_bottom"), ("bangle_top", "hinge_pin")], bought=halves.bought,
                 heads=body.heads,
                 notes=[*_notes(design, body, how), opening,
                        "the two halves are two casting files: pin the hinge and fit the clasp arms into their box after casting "
                        f"(the arms have {H.PLAY:g} mm of play there, our judgement, no sourced figure)"])


def strip(design: Design) -> Piece:
    """A flat strip along +X; closed length = strip + the clasp, rings and eyes of ends.py."""
    length, how = sizing.flexible_length(design)
    run = length - ends.closing_length(design.karat)
    if run <= 0:
        raise BraceletError(f"strip: ordered {length:.1f} mm is all clasp")
    curve = straight_curve(run)
    band = band_for(design, run)
    body = _body(design, band, curve, (0.0, run), (STRIP_CAP, run - STRIP_CAP), [])
    fittings = [ends.end(x, band.depth / 2, side, design.karat) for x, side in ((0.0, -1), (run, 1))]
    cap = Band("plain", band.width + 0.1, band.depth, 5.0)
    caps = [solid_band(curve, cap, lo, lo + STRIP_CAP) for lo in (0.0, run - STRIP_CAP)]
    metal = one_body(m3d.Manifold.batch_boolean([body.metal, *caps, *(f.eye for f in fittings)], m3d.OpType.Add),
                     "the strip")
    box = metal.bounding_box()
    closed = box[3] - box[0] + 2 * ends.ring_reach(design.karat) + ends.LOBSTER_MM
    return Piece(design.kind, [("strip", metal)], closed, length, body.stones,
                 hardware=[(f.ring_name, f.ring) for f in fittings],
                 links=[("strip", f.ring_name) for f in fittings], bought=ends.bought(design.karat, design.findings), heads=body.heads,
                 notes=[*_notes(design, body, how), "cast flat: bend to the wrist oval at the bench"])


KINDS = {"bangle_slip_on": slip_on, "bangle_hinged": hinged, "cuff": cuff, "strip": strip}


def build(design: Design) -> Piece:
    if design.kind not in KINDS:
        raise BraceletError(f"bangle: kind {design.kind!r} is not one of {sorted(KINDS)}")
    check_supported(design)
    return KINDS[design.kind](design)


__all__ = ["build", "hinged_halves"]
