"""Tennis (line bracelet) link joint: a hinge cast in place, under the stone basket (finding SURFACE-01).

Side a (-Y) is a fork with a round pin cast as one with both arms; side b (+Y) is a closed eye around that pin. Both
are cast together with CLEARANCE + MARGIN between them, so there is nothing to assemble and nothing to fall out.

Why not the rivet pin hinge (joints.hinge): its three knuckles need >= 4.4 mm across plus two heads, wider than the
basket of a 3 or 4 mm stone, and every joint is riveted beside set stones. This joint is 2.7 mm across and 2.5 high at
18k and takes a pitch from 3.1 mm. The price: the line is cast assembled (gaps have to survive casting and polishing).

A chain link is the eye of one joint plus the fork of the next; at any pitch >= min_pitch() the two overlap and are
one body. tennis_link() fuses a basket onto it, tennis_chain() builds a run of links along +Y.
"""
from __future__ import annotations

from typing import NamedTuple

import manifold3d as m3d
import numpy as np

import findings as F

from .base import Anchor, Body, CLEARANCE, Joint, JointError, Motion, box, cylinder_x, union

MARGIN = 0.05  # over CLEARANCE, for the facets of the round parts
RUN = CLEARANCE + MARGIN  # the designed running gap
PIN_D = 0.8  # bracelet.STATION pin_d (GLBR-0020 rivet pivots)
EYE_T = 0.9  # bracelet.STATION eye_t
EYE_WALL = 0.5  # min.wall.18k.stuller, as bracelet.line_link
ARM_T = 0.6  # bracelet.STATION frame_wall
NOSE_WALL = 0.25  # arm metal around the pin end (inferred); the pin is cast into the arm, not a free wall
RANGE_DEG = 45.0  # flex of the bare joint each way; the baskets limit a finished line


class Sizes(NamedTuple):
    """Radii and widths of one joint; all from the sources above, karat-scaled."""
    pin_r: float
    hole_r: float
    eye_r: float
    eye_half: float  # half thickness of the eye (X)
    arm_in: float  # |x| of the arms' inner faces
    arm_out: float
    half_h: float  # half height (Z) of arms, cross bar and neck; also the radius of the arm noses
    root: float  # from the axis to anything of the other side that stays clear of the eye
    bar: float  # depth (Y) of the fork's cross bar


def sizes(karat: int = 18) -> Sizes:
    pin = F.karat_value(PIN_D, "flat", karat)  # "flat": as hinge pins (min.hingepin.*.derived)
    wall = F.karat_value(EYE_WALL, "flat", karat)
    eye_half = F.karat_value(EYE_T, "flat", karat) / 2
    hole_r = pin / 2 + RUN
    eye_r = hole_r + wall
    arm_in = eye_half + RUN
    return Sizes(pin / 2, hole_r, eye_r, eye_half, arm_in, arm_in + F.karat_value(ARM_T, "flat", karat),
                 max(pin / 2 + NOSE_WALL, wall), eye_r + RUN, wall)


def min_pitch(karat: int = 18) -> float:
    """Shortest axis-to-axis pitch: the next fork's cross bar stays RUN clear of the previous fork's noses."""
    s = sizes(karat)
    return round(s.half_h + RUN + s.root + s.bar, 3)


def tennis_joint(pitch: float, karat: int = 18) -> Joint:
    """The joint between two neighbouring links `pitch` apart, pin axis on X through the origin."""
    s = sizes(karat)
    if pitch < min_pitch(karat) - 1e-9:
        raise JointError(f"tennis link: pitch {pitch} < {min_pitch(karat)} needed at {karat}k")
    reach_a, reach_b = s.root + s.bar, pitch - s.root
    z = (-s.half_h, s.half_h)
    arms = []
    for x in ((-s.arm_out, -s.arm_in), (s.arm_in, s.arm_out)):
        arms.append(box(x, (-reach_a, 0), z))
        arms.append(cylinder_x(*x, s.half_h))
    fork = union([*arms, box((-s.arm_out, s.arm_out), (-reach_a, -s.root), z),
                  cylinder_x(-s.arm_in - 0.1, s.arm_in + 0.1, s.pin_r)])
    ring = cylinder_x(-s.eye_half, s.eye_half, s.eye_r) - cylinder_x(-s.eye_half - 1, s.eye_half + 1, s.hole_r)
    eye = ring + box((-s.eye_half, s.eye_half), (s.hole_r, reach_b), z)
    # what each side's host must leave to the other side: a's host the eye, b's host the arm noses and the pin
    eye_space = cylinder_x(-s.eye_half - CLEARANCE, s.eye_half + CLEARANCE, s.root)
    nose_space = cylinder_x(-s.arm_out - CLEARANCE, s.arm_out + CLEARANCE, s.half_h + RUN)
    anchors = {"a": Anchor((0, -reach_a, 0), (0, -1, 0), 2 * s.arm_out, 2 * s.half_h),
               "b": Anchor((0, reach_b, 0), (0, 1, 0), 2 * s.eye_half, 2 * s.half_h)}
    dims = {"pitch": pitch, "min_pitch": min_pitch(karat), "pin_d": round(2 * s.pin_r, 3),
            "eye_od": round(2 * s.eye_r, 3), "across": round(2 * s.arm_out, 3), "height": round(2 * s.eye_r, 3),
            "half_h": s.half_h, "run": RUN, "range_deg": RANGE_DEG,
            # captive: a closed eye round a pin that is one metal with both arms
            "engagement": round(s.eye_r - s.hole_r, 3)}
    return Joint("tennis link", (Body("fork", fork, "a"), Body("eye", eye, "b")), anchors, CLEARANCE,
                 Motion("rotate", (1, 0, 0), -RANGE_DEG, RANGE_DEG), keepout={"a": eye_space, "b": nose_space},
                 dims=dims,
                 notes=("cast assembled: print and cast the line with the joints in place; nothing to rivet",))


def tennis_link(pitch: float, karat: int = 18, host: m3d.Manifold | None = None, prev: bool = True,
                next_: bool = True) -> m3d.Manifold:
    """One link, centred on the origin: the eye of the joint at y = -pitch/2 (prev), the fork of the joint at
    y = +pitch/2 (next_), and `host` (the basket, in the same frame) with both joints' swept space cut out of it.
    Raises when the result is not one body."""
    if not (prev or next_):
        raise JointError("tennis link: a link needs a joint on at least one end")
    joint = tennis_joint(pitch, karat)
    halves, cuts = [], []
    for wanted, side, y in ((prev, "b", -pitch / 2), (next_, "a", pitch / 2)):
        if wanted:
            placed = joint.placed(np.hstack([np.eye(3), [[0], [y], [0]]]))
            halves.append(placed.cast_half(side))
            cuts.append(placed.keepout[side])
    if host is not None:
        halves.append(host - union(cuts))
    link = union(halves)
    if len(link.decompose()) != 1:
        raise JointError(f"tennis link: {len(link.decompose())} loose pieces at pitch {pitch}; the host must reach "
                         f"down to z {joint.dims['half_h']} over the neck or the cross bar")
    return link


def tennis_chain(n: int, pitch: float, karat: int = 18, host: m3d.Manifold | None = None) -> list:
    """n links in their worn (straight) places along +Y, joint k's axis at y = (k + 0.5) * pitch. The two end links
    carry one joint half; the caller adds the clasp to their free ends."""
    if n < 2:
        raise JointError(f"tennis chain: {n} links make no joint")
    return [tennis_link(pitch, karat, host, prev=k > 0, next_=k < n - 1).translate([0, k * pitch, 0])
            for k in range(n)]
