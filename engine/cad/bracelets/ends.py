"""The closing of a flexible bracelet: a closed cast eye on each end of the run, a bought jump ring through each and
a bought lobster clasp. Tennis and line bracelets read with a box clasp do not use these ends: line.py casts the clasp
(joints.box_clasp) on the end links.

Frame: the run lies along +X from x = 0 to x = run_length; the closed length is run + CLOSING."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d

import detail_metrics as DM
import findings as F

LOBSTER_MM = 10.25  # Stuller lobster clasp, the designer default (bracelet.station_chain)
EYE_ID, EYE_WIRE = 1.6, 1.0
RING_ID, RING_WIRE = 1.6, 0.8
# the clasp findings a bracelet reading can name; all but a tennis or line box clasp are bought (cast_vs_bought CVB-07)
CLASPS = {"clasp.box": "box clasp", "clasp.spring_ring": "spring ring clasp", "clasp.lobster": "lobster clasp"}


def eye_reach(karat: int = 18) -> float:
    """How far a cast end eye reaches past the point it is fused to."""
    return EYE_ID + 2 * F.karat_value(EYE_WIRE, "round", karat) - _root(karat)


def _root(karat: int) -> float:
    return F.karat_value(EYE_WIRE, "round", karat) * 0.6  # overlap of the eye into the end link


def ring_reach(karat: int = 18) -> float:
    """How far one bought ring carries the clasp past the end of its eye."""
    return float(F.jump_ring(RING_ID, RING_WIRE, karat).dims["od"]) - 2 * F.karat_value(EYE_WIRE, "round", karat)


def closing_length(karat: int = 18) -> float:
    """Closed length the two eyes, two rings and the lobster add to the run between the two fuse points."""
    return 2 * (eye_reach(karat) + ring_reach(karat)) + LOBSTER_MM


def torus(inner_d: float, wire: float) -> m3d.Manifold:
    """A closed ring in the XY plane centred on the origin."""
    r = wire / 2
    circle = m3d.CrossSection.circle(r, DM.segments(r)).translate([inner_d / 2 + r, 0])
    return m3d.Manifold.revolve(circle, DM.segments(inner_d / 2 + wire))


@dataclass(frozen=True)
class End:
    eye: m3d.Manifold  # cast: union it into the end link
    ring: m3d.Manifold  # bought, in place through the eye
    ring_name: str


def end(x: float, z: float, direction: int, karat: int = 18) -> End:
    """The fitting at the run's end x (direction -1: the start, +1: the finish), at height z."""
    wire = F.karat_value(EYE_WIRE, "round", karat)
    outer = EYE_ID / 2 + wire
    cx = x + direction * (outer - _root(karat))
    eye = torus(EYE_ID, wire).translate([float(cx), 0.0, float(z)])
    ring_w = F.jump_ring(RING_ID, RING_WIRE, karat).dims
    # the ring stands in the XZ plane, threaded through the eye: centred on the eye's far side
    rx = cx + direction * (EYE_ID / 2 + wire / 2)
    ring = torus(ring_w["id"], ring_w["wire"]).rotate([90, 0, 0]).translate([float(rx), 0.0, float(z)])
    return End(eye, ring, "ring_a" if direction < 0 else "ring_b")


def bought(karat: int = 18, findings=frozenset()) -> list:
    """The two rings and the clasp, named as the reading has it; the run is sized for a LOBSTER_MM clasp."""
    ring = F.jump_ring(RING_ID, RING_WIRE, karat).bought
    name = next((CLASPS[f] for f in sorted(findings) if f in CLASPS), "lobster clasp")
    spec = f"{LOBSTER_MM} mm" if name == "lobster clasp" else f"about {LOBSTER_MM} mm long, on the end rings"
    return [dict(ring, qty=2), {"item": name, "spec": spec, "karat": karat, "qty": 1}]
