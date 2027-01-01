"""The back hinge, as on view 3: a dotted collar on each half, a dark slit between them, and a barrel standing outside the ring,
held on each side by a curled arm. All forms of one half; the other is its mirror with the knuckles changed over.

Read (26.2 px/mm): collars 2.0 and 2.2 wide, 0.3 proud, sunk rings 1.05 apart near the outer edges; slit 0.2; barrel 2.85 across,
its axis 1.2 outside the collars. The barrel's length is not seen: 9.2 is a guess that stays inside the ring's height.
"""
from __future__ import annotations

import findings as F
import manifold3d as m3d
import numpy as np
from joints.base import HEAD_PLAY, HEAD_T, RIVET_HEAD_OVER, rotation_about

import tube

SLIT, WIDE, PROUD = .25, 2.1, .3
DOT_X, DOT_PITCH, DOT_R, DOT_DEEP = 1.45, 1.05, .33, .25
LONG, KNUCKLES, GAP = 9.2, 5, .35
ARM_LONG = 6.6
PIN, WALL = 1.3, .75
OPEN_DEG = 35.
OUT = tube.OPEN[1] + 2 * 4.6 + PROUD + 1.2                  # the axis, from the middle of the opening
PLATE, DRAIN = 1.0, 1.6                                     # the plate that shuts the tube behind the slit, its hole's radius
ARM = .85                                                   # the curled arms, .35 clear of the barrel, as the dark line on view 3


def collar(phi, psi, lift):
    """`lift` with the collar and its dots laid over the smooth end of the tube."""
    near = phi[:, 0] > 165
    p = tube.skin(phi[near], psi[near], lift[near])
    x = np.abs(p[..., 0])
    rim = np.clip((WIDE - x) / .14, 0, 1)
    a, b = tube.size(180.)
    way = np.radians(np.linspace(0, 360, 721))
    length = np.r_[0, np.cumsum(np.hypot(*np.diff([a * np.cos(way), b * np.sin(way)], axis=1)))]
    n = int(round(length[-1] / DOT_PITCH))
    s = np.interp(np.mod(psi[near], 360), np.degrees(way), length) / length[-1] * n
    r = np.hypot((s - np.round(s)) * length[-1] / n, x - DOT_X)
    dot = np.sqrt(np.clip(1 - (r / DOT_R) ** 2, 0, 1))
    out = lift.copy()
    out[near] = np.where(rim > 0, np.maximum(lift[near], 0) * (1 - rim) + PROUD * np.sqrt(1 - (1 - rim) ** 2) - DOT_DEEP * dot, lift[near])
    return out


def _round(r, lo, hi):
    return m3d.Manifold.cylinder(hi - lo, r, r, 96).translate([0, OUT, lo])


def knuckles():
    """(inner, outer leaf) along Z on the axis, and the sizes."""
    a, b, _ = F.hinge_knuckles(LONG, KNUCKLES, 18, axial_gap=GAP, hole=0, pin=PIN, wall=WALL)
    turn = lambda m: m.rotate([0, -90, 0]).translate([0, OUT, 0])
    return turn(a.manifold()), turn(b.manifold()), a.dims


def pin():
    """Hard wire, a peened head outside each end."""
    d = knuckles()[2]
    head, reach = (d['hole'] + RIVET_HEAD_OVER) / 2, LONG / 2 + HEAD_PLAY
    return _round(d['pin'] / 2, -reach - .01, reach + .01) + _round(head, reach, reach + HEAD_T) + _round(head, -reach - HEAD_T, -reach)


def _arm(r):
    """The slender curl at +X beside the barrel, from the collar's outer edge to 42 degrees past the axis, thinner at its end."""
    q = np.radians(np.linspace(-75, 42, 40))
    grow = ARM * np.interp(np.degrees(q), (-75, -30, 10, 42), (1.5, 1.05, .95, .6))
    def leaf(cut):
        edge = np.concatenate([np.c_[(r + GAP) * np.cos(q), (r + GAP) * np.sin(q)], np.c_[(r + GAP + grow - cut) * np.cos(q), (r + GAP + grow - cut) * np.sin(q)][::-1]])
        return m3d.CrossSection([edge.tolist()], m3d.FillRule.NonZero)
    steps = [(0, .25), (.12, .1), (.25, 0)]                                                # a soft edge at both ends
    return m3d.Manifold.batch_boolean([leaf(c).extrude(ARM_LONG - 2 * z).translate([0, OUT, -ARM_LONG / 2 + z]) for z, c in steps], m3d.OpType.Add)


def _necks(leaf, r):
    """Each knuckle's foot in its own collar."""
    spans = [k.bounding_box() for k in leaf.decompose()]
    return m3d.Manifold.batch_boolean([m3d.Manifold.cube([.95 * r - SLIT / 2, r + .9, b[5] - b[2]]).translate([SLIT / 2, OUT - r - .9, b[2]])
                                       for b in spans], m3d.OpType.Add)


def join(shell: m3d.Manifold, solid: m3d.Manifold, side: int) -> m3d.Manifold:
    """shell: the hollow half towards +X; solid: the same not hollow. side +1 carries the three knuckles, -1 the two."""
    a, b, d = knuckles()
    own, other = (a, b) if side > 0 else (b, a)
    r = d['od'] / 2
    lo = solid.bounding_box()[1]
    plate = (solid.trim_by_plane([-1, 0, 0], -(SLIT / 2 + PLATE)).trim_by_plane([0, 1, 0], 0)
             - m3d.Manifold.cylinder(60, DRAIN, DRAIN, 96, True).rotate([0, 90, 0]).translate([0, tube.OPEN[1] + 4.6, 0]))
    out = (shell + plate).trim_by_plane([1, 0, 0], SLIT / 2) if lo < 0 else shell
    room = _round(r + GAP, LONG / 2, 20) + _round(r + GAP, -20, -LONG / 2)
    grown = m3d.Manifold()
    for k in other.decompose():
        z = k.bounding_box()
        grown += _round(r + GAP, z[2] - GAP, z[5] + GAP)
    out = out + _arm(r) - grown - room + own + _necks(own, r)
    return out - _round(d['hole'] / 2, -20, 20)


def swing(moving: m3d.Manifold, fixed: m3d.Manifold, sign: int, far: float = OPEN_DEG, step: float = 1.):
    """[(degrees, mm3 shared)] over the opening."""
    return [(float(q), (moving.transform(rotation_about((0, OUT, 0), (0, 0, 1), sign * q)) ^ fixed).volume()) for q in np.arange(0, far + .01, step)]
