"""Jump ring between two cast eyes, and the cast end loops that take a bought lobster or spring-ring clasp.

Eyes lie in the face plane and the ring stands across them, as parts.hang places them. joint_sizes, ring_solid and
eye are the helpers of parts.py, here because this package does not import it (parts.py is to import them from here).

The rings are loose, so Joint.motion is None, and the pull test needs dims["reach"] (failures(j, j.dims["reach"])):
two linked rings can never get farther apart than the sum of their sizes, while the default reach (2.5) is less than
their honest play.
"""
from __future__ import annotations

from typing import NamedTuple

import manifold3d as m3d
import numpy as np

import findings as F

from .base import Anchor, Body, CLEARANCE, Joint, JointError, Motion, Release, box, union

MARGIN = 0.05  # on top of the 0.3 rule: facets of the tessellated rings and eyes
EMBED = 0.3  # an eye overlaps its part by this much (pendant.EMBED)
EYE_WIRE = 0.6  # designer jump-ring wire floor (CONVENTIONS §5 wire 0.6-1.0); eyes are cast round wire
SAW_GAP = 0.15  # slit left in an open ring before the bench closes it (inferred)
GATE_SPARE = 0.2  # the open gate is at least this much wider than the loop wire (inferred)


class Clasp(NamedTuple):
    """A bought clasp, reduced to what holds: a wire loop `length` x `width` with a gate that opens `gate` wide."""
    length: float
    width: float
    wire: float  # body wire (inferred: not given by the catalogues)
    gate: float  # opening with the gate drawn back (inferred; FCW-057 reads about 0.8 on a 9 mm lobster)
    source: str


CLASPS = {
    "spring ring 5": Clasp(5.0, 5.0, 0.9, 1.1, "FCW-058"),
    "spring ring 6": Clasp(6.0, 6.0, 1.0, 1.2, "FCW-058"),
    "lobster 8.5": Clasp(8.5, 3.25, 0.8, 1.0, "FCW-045, Stuller 8.5 x 3.25"),
    "lobster 10.25": Clasp(10.25, 3.75, 0.9, 1.2, "FCW-046, Stuller 10.25 x 3.75"),
    "lobster 11.75": Clasp(11.75, 4.25, 1.0, 1.4, "FCW-047, Stuller 11.75 x 4.25"),
}


def joint_sizes(karat: int = 18) -> dict:
    """Jump ring through two in-plane eyes. The ring wire passes each eye hole with >= 0.3 all round, and the two
    eyes, one ring pitch (ID + wire) apart, keep >= 0.3 between them:
        eye ID  = ring wire + 2 x (0.3 + margin)
        ring ID = eye ID + 2 x eye wire + 0.3 + margin - ring wire
    Wires are karat-scaled as round parts (findings.karat_value)."""
    wj = F.karat_value(F.RULES["jump_ring_wire"], "round", karat)
    we = F.karat_value(EYE_WIRE, "round", karat)
    ide = round(wj + 2 * (CLEARANCE + MARGIN), 2)
    idj = round(ide + 2 * we + CLEARANCE + MARGIN - wj, 2)
    notes = []
    if idj > F.RULES["jump_ring_id_range"][1]:
        notes.append(f"jump ring ID {idj} above the designer 2.1: two in-plane eyes need it for the 0.3 rule")
    return {"ring_wire": wj, "ring_id": idj, "ring_od": round(idj + 2 * wj, 2), "eye_wire": we, "eye_id": ide,
            "eye_od": round(ide + 2 * we, 2), "pitch": round(idj + wj, 3), "notes": notes}


def ring_solid(inner_d: float, wire: float, axis: str = "Z", seg: int = 64, wire_seg: int = 24) -> m3d.Manifold:
    """Round-wire ring (findings.torus geometry) as a manifold3d revolve, 64 x 24 segments: chord error about
    0.002 mm, and ~50x fewer triangles than the CadQuery tessellation, so min_gap stays fast. Axis 'Z' lies in the
    face plane; 'X' stands in the YZ plane (a jump ring across two eyes)."""
    R, r = inner_d / 2 + wire / 2, wire / 2
    t = m3d.Manifold.revolve(m3d.CrossSection.circle(r, wire_seg).translate([R, 0]), seg)  # axis Z
    return t if axis == "Z" else t.rotate([0, 90, 0]) if axis == "X" else t.rotate([90, 0, 0])


def eye(centre, karat: int = 18) -> m3d.Manifold:
    """Cast round-wire eye in the XY face plane (axis Z) centred at `centre`."""
    z = joint_sizes(karat)
    return ring_solid(z["eye_id"], z["eye_wire"], "Z").translate(list(map(float, centre)))


def _at(solid: m3d.Manifold, y: float) -> m3d.Manifold:
    return solid.translate([0.0, float(y), 0.0])


def _anchor(centre_y: float, sign: int, od: float, wire: float) -> Anchor:
    return Anchor((0, centre_y + sign * od / 2, 0), (0, sign, 0), od, wire)


def jump_ring(karat: int = 18, saw_gap: float | None = None, cast_in_place: bool = False) -> Joint:
    """A ring through two cast eyes, centred at the origin. saw_gap None: a closed (soldered) ring; a number: an
    open ring bought with that slit at +Z, which must be narrower than every wire it holds. cast_in_place: the
    closed ring is cast together with the eyes."""
    z = joint_sizes(karat)
    if saw_gap is not None and cast_in_place:
        raise JointError("jump ring: a ring cast in place is closed; it has no saw gap")
    if saw_gap is not None and not 0 < saw_gap < z["eye_wire"]:
        raise JointError(f"jump ring: saw gap {saw_gap} must be above 0 and below the eye wire {z['eye_wire']}")
    half = z["pitch"] / 2
    ring = ring_solid(z["ring_id"], z["ring_wire"], "X")
    bought = None
    if saw_gap is not None:
        ring -= box((-z["ring_od"], z["ring_od"]), (-saw_gap / 2, saw_gap / 2), (0, z["ring_od"]))
    if not cast_in_place:
        how = "solder closed after threading" if saw_gap is None else "close the slit after threading"
        spec = F.jump_ring(z["ring_id"], z["ring_wire"], karat).bought["spec"]
        bought = {"item": "jump ring", "spec": spec + ("" if saw_gap is None else f", open, {saw_gap} slit"),
                  "karat": karat, "qty": 1, "note": how}
    bodies = (Body("eye_a", _at(eye((0, 0, 0), karat), -half), "a"),
              Body("ring", ring, "a", cast=cast_in_place, bought=bought),
              Body("eye_b", _at(eye((0, 0, 0), karat), half), "b"))
    anchors = {"a": _anchor(-half, -1, z["eye_od"], z["eye_wire"]), "b": _anchor(half, 1, z["eye_od"], z["eye_wire"])}
    dims = dict(z, saw_gap=saw_gap, reach=round(z["ring_od"] + z["eye_od"], 2),
                engagement=z["eye_wire"] if saw_gap is None else round(z["eye_wire"] - saw_gap, 3))
    return Joint("jump ring", bodies, anchors, CLEARANCE, dims=dims, notes=tuple(z["notes"]))


def _clasp_body(c: Clasp, gate_open: bool) -> m3d.Manifold:
    """The clasp as a stadium of round wire in the YZ plane, centred, long axis Y. The gate is drawn at the +Y
    nose (schematic: a real lobster's trigger sits on the flank; what holds and what opens are the same)."""
    r = (c.width - c.wire) / 2
    straight = (c.length - c.width) / 2
    angles = np.linspace(-np.pi / 2, np.pi / 2, 13)
    nose = np.c_[straight + r * np.cos(angles), r * np.sin(angles)]
    tail = -nose
    pts = np.vstack([nose, tail])  # closed: nose bottom -> top, tail top -> bottom
    if gate_open:
        cut = (c.gate + c.wire) / 2  # the ball ends of the wire each take wire/2 of the opening
        lower = nose[nose[:, 1] <= -cut]
        upper = nose[nose[:, 1] >= cut]
        pts = np.vstack([upper, tail, lower])
    xyz = np.c_[np.zeros(len(pts)), pts]
    return union(m3d.Manifold.batch_hull([F._sphere(p, c.wire / 2, 16), F._sphere(q, c.wire / 2, 16)])
                 for p, q in zip(xyz, xyz[1:] if gate_open else np.roll(xyz, -1, axis=0)))


def clasp_loops(clasp: str = "lobster 10.25", karat: int = 18) -> Joint:
    """The two chain ends of a bought clasp. Side a: a cast loop, a bought jump ring and the clasp (with its tail
    eye). Side b: the cast loop the gate catches, its hole sized to the clasp's wire, its wire to the gate."""
    if clasp not in CLASPS:
        raise JointError(f"clasp loops: unknown clasp {clasp!r}, one of {sorted(CLASPS)}")
    c, z = CLASPS[clasp], joint_sizes(karat)
    wire = z["eye_wire"]
    if wire + GATE_SPARE > c.gate + 1e-9:
        raise JointError(f"clasp loops: {karat}k loop wire {wire} does not pass the {c.gate} gate of {clasp!r}")
    hole = round(c.wire + 2 * (CLEARANCE + MARGIN), 2)
    od = round(hole + 2 * wire, 2)
    loop_b_y = c.length / 2 - c.wire / 2  # the clasp's nose runs through the loop's centre
    tail_y = -c.length / 2 - z["eye_od"] / 2 + EMBED
    ring_y, loop_a_y = tail_y - z["pitch"] / 2, tail_y - z["pitch"]
    tail = _at(eye((0, 0, 0), karat), tail_y)
    ring = _at(ring_solid(z["ring_id"], z["ring_wire"], "X"), ring_y)
    bought_clasp = {"item": f"{clasp.rsplit(' ', 1)[0]} clasp", "spec": f"{c.length} x {c.width} mm ({c.source})",
                    "karat": karat, "qty": 1}
    bought_ring = dict(F.jump_ring(z["ring_id"], z["ring_wire"], karat).bought, note="joins the clasp to loop a")
    bodies = (Body("loop_a", _at(eye((0, 0, 0), karat), loop_a_y), "a"),
              Body("ring", ring, "a", cast=False, bought=bought_ring),
              Body("clasp", _clasp_body(c, False) + tail, "a", cast=False, bought=bought_clasp),
              Body("loop_b", _at(ring_solid(hole, wire), loop_b_y), "b"))
    release = Release("draw the gate back", {"clasp": _clasp_body(c, True) + tail},
                      Motion("slide", (0, 1, 0), 0.0, od + c.wire))
    anchors = {"a": _anchor(loop_a_y, -1, z["eye_od"], wire), "b": _anchor(loop_b_y, 1, od, wire)}
    # the space the end of the chain on each side must leave to the clasp and its ring
    wide = max(od, z["eye_od"]) / 2 + CLEARANCE
    high = max(c.width, z["ring_od"]) / 2 + CLEARANCE
    keepout = {"a": box((-wide, wide), (ring_y - z["pitch"] / 2 + z["ring_wire"] / 2 + CLEARANCE, c.length / 2),
                        (-high, high)),
               "b": box((-wide, wide), (tail_y, c.length / 2 + CLEARANCE), (-high, high))}
    dims = {"clasp": clasp, "loop_wire": wire, "loop_id": hole, "loop_od": od, "gate": c.gate, "engagement": wire,
            "reach": round(c.length + od + z["ring_od"], 2)}
    return Joint("clasp loops", bodies, anchors, CLEARANCE, release=release, keepout=keepout, dims=dims,
                 notes=("the clasp is bought; only the two loops are cast",))
