"""A hinged closure for a hoop earring whose tube is sculpted, not a flat band.

    c = hoop_closure.closure(radius=8.0, tube_r=1.9, gap_deg=65, centre=(0, 0, 0), normal=(0, 1, 0), gap_at=(0, 0, 1))
    hoop = c.fit(host)            # host: the tube as a manifold, running past both ends or stopping at them
    bad = c.failures(hoop)        # [] when the arm shuts, is held, and swings open touching nothing
    castings = [hoop, c.arm]      # two castings an earring; c.findings() are the bought wire and pin, c.bought the order

`radius` is the circle through the tube's middle line at the two ends (an oval hoop: the circle through both ends and
the gap's middle), `tube_r` the smallest half section at either end, `gap_deg` the arc between the two ends as seen
from the centre. `normal` points out of the FRONT; seen from there with the gap up, the hinge is on the left. For the
other side mirror the finished solids, as for the second earring of a pair.

The hinge is joints.hinge (its knuckles, leaves, pin and checks). Its pin stands along the hoop's radius, so the arm
swings out of the hoop's plane, to the back. (Swinging inwards, as cad.earring_hoop does, the post of a small thick
hoop meets the other side of the hoop before an ear can pass.) The arm is a short cast stub; the post is bought wire
soldered into it and snaps into a slot in the other end, open only at the back and blind at the wire's tip: the
earring's weight, which pulls in the hoop's plane, bears on solid metal and not on the neck. The tube must be solid
over `dims['solid_mm']` at both ends: hollow it only beyond that. Edges come out sharp (tube ends, slot, stub): the
bench breaks them, the slot's neck left as it is.

Where the numbers come from (knowledge/expert unless said otherwise):
    three knuckles or more, odd      sizing_findings/findings.csv FCW-073 (in findings.hinge_knuckles)
    0.3 between moving metal         analysis/CONVENTIONS.md 5 (joints.base.CLEARANCE)
    pin hole = pin + 0.21            analysis/CONVENTIONS.md 5, bangles EE1/EE2 (in findings.hinge_knuckles)
    pin 0.8 in a 2.5 knuckle         GLBR-0020, joints.hinge scale 'rivet', wherever the tube has room for it
    pin 0.6 in a smaller knuckle     cad.earring_hoop (its own choice); no source gives an earring's pin, see
                                     earring_findings.csv hinged_hoop_construction
    wall 0.5 round every hole        agent/CHECKLIST.md Metal: 0.5 is its least for small work that is not filigree
    post: drawn wire, bought         sizing_findings/cast_vs_bought.csv CVB-09, CVB-12
    post 0.80, more in 21k and 22k   gold_production/engine_defaults.yaml ear_post_diameter
    room for the ear 3.6             sizing_findings/earring_findings.csv lobe_thickness, its upper end
    neck 0.1 under the wire          cad.earring_hoop.SNAP_MM (its own choice): how hard it snaps is not calculated
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

import findings as F
import manifold3d as m3d
import numpy as np
import seats
from cad.earring_hoop import PIN_D, SNAP_MM
from joints.base import (
    CLEARANCE,
    HEAD_PLAY,
    HEAD_T,
    Joint,
    JointError,
    box,
    rotation_about,
    union,
)
from joints.check import OVERLAP_MM3, closed_failures, motion_failures, overlap
from joints.hinge import SCALES, hinge

WALL_MM = 0.5
LOBE_MM = 3.6
SEAT_MM = 1.2          # own choice: how far the wire reaches into the far end
SEAT_PLAY_MM = 0.02    # the pocket over the wire, as cad.earring_hoop
TIP_PLAY_MM = 0.15     # own choice: free depth beyond the wire's tip
LEAF_MM = 1.3          # the stub: the post's hole (findings post_hole_depth 1.0) and a floor behind it
OPEN_DEG = 90.0        # own choice: as far as the arm has to open
RELIEF_DEG = 130.0     # own choice: the hoop is cut back for the swinging stub to this angle from the tube's run; the leaf
                       # (at 180) keeps metal under it beyond that
REACH_MM = 1.0         # ornament standing this far off the tube is cleared from the gap as well
STEP_DEG = 1.0


def _at(r: float, deg: float) -> np.ndarray:
    return np.array([r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)), 0.0])


def _bar(p0, p1, d: float) -> m3d.Manifold:
    """A round bar with flat ends."""
    p0, run = np.asarray(p0, float), np.asarray(p1, float) - np.asarray(p0, float)
    n = run / np.linalg.norm(run)
    side = np.cross(n, [0.0, 0.0, 1.0])
    side /= np.linalg.norm(side)
    return m3d.Manifold.cylinder(float(np.linalg.norm(run)), d / 2, d / 2, 96).transform(
        np.column_stack([side, np.cross(n, side), n, p0]))


def _rod(p0, p1, d: float, seg: int = 48) -> m3d.Manifold:
    ball = m3d.Manifold.sphere(d / 2, seg)
    return m3d.Manifold.batch_hull([ball.translate([float(v) for v in p]) for p in (p0, p1)])


def _least_hinge(scale: str, karat: int) -> tuple[float, float]:
    """(knuckle diameter, shortest hinge with three of them): what findings.hinge_knuckles will accept."""
    pin, wall = (F.karat_value(SCALES[scale][k], 'flat', karat) for k in ('pin', 'wall'))
    od = pin + F.RULES['hinge_hole'] - F.RULES['hinge_pin'] + 2 * wall
    return od, 1.5 * od + 2 * (CLEARANCE + 0.05) + 0.01


def _sector(r0: float, r1: float, half: float, start: float, end: float) -> m3d.Manifold:
    angles = np.radians(np.linspace(start, end, max(8, int(end - start))))
    ring = [(r * math.cos(a), r * math.sin(a)) for r, way in ((r1, angles), (r0, angles[::-1])) for a in way]
    return m3d.CrossSection([ring]).extrude(2 * half).translate([0.0, 0.0, -half])


@dataclass(frozen=True)
class HoopClosure:
    """The closure, shut, where it sits on the hoop."""
    joint: Joint               # the bare hinge, before stub and post
    leaf: m3d.Manifold         # cast on the hoop: knuckles with the pin hole, and the leaf that roots in the tube
    arm: m3d.Manifold          # cast by itself: the middle knuckle and the stub with the post's hole
    wire: m3d.Manifold         # bought: the post
    thin_wire: m3d.Manifold    # the same as squeezed by the neck, for the swing check
    pin: m3d.Manifold          # bought: riveted
    clear: m3d.Manifold        # taken off the hoop: the gap and the hinge's room
    seat: m3d.Manifold         # taken off the hoop: the slot
    pivot: np.ndarray
    axis: np.ndarray           # turning by a positive angle about it opens the arm
    free_deg: float            # from here on the wire is out of the slot
    dims: dict
    bought: tuple

    def fit(self, host: m3d.Manifold) -> m3d.Manifold:
        """The hoop's casting: gap cleared, leaf joined, slot cut."""
        cleared = host - self.clear
        out = cleared + self.leaf - self.seat
        if len(cleared.decompose()) != 1 or len(out.decompose()) != 1:
            raise JointError(f'hoop closure: the hoop is {len(cleared.decompose())} pieces with the gap open and '
                             f'{len(out.decompose())} with the hinge on it, expected 1 and 1: does the tube reach both ends?')
        return out

    def turned(self, deg: float, solid: m3d.Manifold) -> m3d.Manifold:
        return solid.transform(rotation_about(self.pivot, self.axis, deg))

    def hits(self, hoop: m3d.Manifold, deg: float) -> float:
        """mm3 the arm shares with the hoop and pin at this angle. In the slot the wire counts as squeezed by the neck."""
        wire = self.thin_wire if 0 < deg < self.free_deg else self.wire
        return overlap(hoop + self.pin, self.turned(deg, self.arm + wire))

    def failures(self, hoop: m3d.Manifold, open_deg: float = OPEN_DEG) -> list[str]:
        """Everything wrong with the closure on this finished hoop (`fit`'s, with its ornament); [] when it works."""
        out = closed_failures(self.joint) + motion_failures(self.joint)
        for name, solid in (('hoop', hoop), ('arm', self.arm)):
            if solid.status() != m3d.Error.NoError or len(solid.decompose()) != 1:
                out.append(f'{name}: not one closed solid')
        gap = hoop.min_gap(self.arm, 1.0)
        if gap < CLEARANCE - 0.01:
            out.append(f'shut: the arm is {gap:.2f} mm from the hoop, under {CLEARANCE}')
        for deg in np.arange(0.0, open_deg + STEP_DEG / 2, STEP_DEG):
            v = self.hits(hoop, float(deg))
            if v > OVERLAP_MM3:
                out.append(f'open {deg:.0f} deg: the arm runs into the hoop by {v:.4f} mm3')
        if overlap(hoop, self.turned(-3.0, self.wire)) <= OVERLAP_MM3:
            out.append('the slot does not stop the post from swinging through to the front')
        if not any(overlap(hoop, self.turned(d, self.wire)) > OVERLAP_MM3
                   for d in np.arange(STEP_DEG, self.free_deg, STEP_DEG)):
            out.append('nothing holds the post in the slot: the neck is as wide as the wire')
        return out

    def findings(self) -> tuple:
        """(name, trimesh) of each bought part, as bench.piece.Piece takes them."""
        return tuple((n, seats.manifold_to_trimesh(s)) for n, s in (('hinged post', self.wire), ('hinge pin', self.pin)))


def closure(radius: float, tube_r: float, gap_deg: float, centre=(0.0, 0.0, 0.0), normal=(0.0, 0.0, 1.0),
            gap_at=(0.0, 1.0, 0.0), karat: int = 18) -> HoopClosure:
    """The closure for one hoop. Raises JointError, with the number that is short, when it does not fit."""
    d = F.karat_table()['ear_post'][karat]
    room = 2 * tube_r - 2 * (HEAD_T + HEAD_PLAY)               # between the pin's two heads, inside the tube's width
    scale = 'rivet'
    od, least = _least_hinge(scale, karat)
    if least > room or od > 2 * tube_r - 0.4:
        scale = 'earring'
        od, least = _least_hinge(scale, karat)
    if od > 2 * tube_r:
        raise JointError(f'hoop closure: a {2 * tube_r:.2f} mm tube is thinner than its smallest hinge, {od:.2f} mm')
    bare = hinge(max(least, room), karat, scale, leaf_len=LEAF_MM)
    end = -bare.anchors['a'].point[1]                          # pivot to the end of a leaf
    start = end - LEAF_MM

    # the hoop's own frame: middle line in XY about the origin, gap at the top (90 degrees), hinge end left, slot right
    slot_end, hinge_end = 90.0 - gap_deg / 2, 90.0 + gap_deg / 2
    pivot_deg = hinge_end + math.degrees(od / 2 / radius)
    pivot = _at(radius, pivot_deg)
    along = np.array([math.sin(math.radians(pivot_deg)), -math.cos(math.radians(pivot_deg)), 0.0])   # the tube's run
    out, z = _at(1.0, pivot_deg), np.array([0.0, 0.0, 1.0])
    frame = np.column_stack([out, along, -z, pivot])           # the hinge's own: pin along x, arm towards +y, opens to +z

    # the post: straight, from its hole in the stub to the slot
    d_hole = d + 0.05
    root = pivot + along * (start + WALL_MM + d_hole / 4)      # the floor of the hole, on the tube's middle
    middle = _at(radius, slot_end - math.degrees(SEAT_MM / 2 / radius))      # of the wire inside the slot
    u = (middle - root) / np.linalg.norm(middle - root)
    mouth, tip = middle - u * SEAT_MM / 2, middle + u * SEAT_MM / 2
    stub_end = root + u * F.RULES['post_hole_depth']
    stub_d = d_hole + 2 * WALL_MM
    ahead = np.column_stack([out, along, -z, pivot + along * start])
    ball = m3d.Manifold.sphere(stub_d / 2, 96).translate(root.tolist())          # round behind the hole: nothing scratches
    stub = m3d.Manifold.batch_hull([ball, _bar(stub_end - u * 0.1, stub_end, stub_d)])
    stub ^= box((-20, 20), (0, 20), (-20, 20)).transform(ahead)
    knuckle = bare.body('b').solid
    if bare.dims['n'] == 3:                                    # one knuckle: no square plate beside it to scratch the ear
        w = bare.dims['knuckle_len'] / 2
        knuckle ^= box((-w, w), (-20, 20), (-20, 20))
    arm = knuckle.transform(frame) + stub - _bar(root, stub_end + u * 5, d_hole)

    lobe = float((mouth - stub_end) @ u)
    if lobe < LOBE_MM:
        raise JointError(f'hoop closure: {lobe:.2f} mm of bare post between stub and slot, an ear lobe needs {LOBE_MM}: '
                         f'open the gap by {math.degrees((LOBE_MM - lobe) / radius):.0f} degrees or more')
    pocket = d + SEAT_PLAY_MM
    deep = tip + u * TIP_PLAY_MM
    held = np.linspace(mouth, deep, 9)
    wall = tube_r - max(abs(float(np.linalg.norm(q)) - radius) for q in held) - pocket / 2
    # the way out runs a little inwards of the post's place, because the post leans on the pin: look again half way out
    m = rotation_about(pivot, out, math.degrees(math.asin(tube_r / 2 / float((mouth - pivot) @ along))))
    gone = held @ m[:, :3].T + m[:, 3]
    beside = np.sqrt(np.maximum(tube_r ** 2 - gone[:, 2] ** 2, 0.0)) - np.abs(np.linalg.norm(gone[:, :2], axis=1) - radius)
    wall = min(wall, float(beside.min()) - (d - SNAP_MM) / 2)
    if wall < WALL_MM:
        raise JointError(f'hoop closure: {wall:.2f} mm of metal beside the slot, needs {WALL_MM}: a thicker end or a '
                         f'smaller gap')
    wire, thin = (_bar(root, tip - u * d / 2, s) + m3d.Manifold.sphere(s / 2, 48).translate(list(tip - u * d / 2))
                  for s in (d, d - SNAP_MM - 0.01))
    free = math.degrees(math.asin(min(1.0, (tube_r + d) / float((mouth - pivot) @ along))))
    # the neck is the way the squeezed post itself takes out of the slot: hulls between its places, step by step
    slim = _rod(mouth - u * LOBE_MM / 2, tip - u * d / 2 + u * TIP_PLAY_MM, d - SNAP_MM)
    way = [slim.transform(rotation_about(pivot, out, t)) for t in np.linspace(0, free + 5, int(free / 2) + 4)]
    seat = union([_rod(mouth - u * LOBE_MM / 2, deep - u * pocket / 2, pocket),
                  *(m3d.Manifold.batch_hull([a, b]) for a, b in pairwise(way))])

    wide = tube_r + REACH_MM
    clear = _sector(max(radius - wide, 0.05), radius + wide, max(wide, bare.dims['length'] / 2 + 1), slot_end, pivot_deg)
    # behind the pin the tube is cut away on a slope, for the stub to swing into
    deep_back = 2 * wide
    slope = deep_back * math.tan(math.radians(RELIEF_DEG - 90))
    relief = m3d.CrossSection([[(0.0, 0.0), (0.0, deep_back), (-slope, deep_back)]])
    half = max(wide, bare.dims['length'] / 2 + 1)
    clear += box((-half, half), (0.01 - start, 0.5), (-half, half)).transform(frame)   # the tube's end, square to it
    clear += relief.extrude(2 * half).translate([0, 0, -half]).transform(np.column_stack([along, -z, out, pivot]))

    # into place on the piece
    n, y = (np.asarray(v, float) / np.linalg.norm(v) for v in (normal, gap_at))
    if abs(float(n @ y)) > 1e-6:
        raise JointError('hoop closure: gap_at must lie in the hoop, square to normal')
    place = np.column_stack([np.cross(y, n), y, n, np.asarray(centre, float)])
    rot, off_by = place[:, :3], place[:, 3]

    def put(s):
        return s.transform(place)

    post_mm = float(np.linalg.norm(tip - root))
    dims = {'hinge': scale, 'knuckle_od': round(od, 2), 'pin': bare.dims['pin'], 'pin_hole': bare.dims['hole'],
            'knuckle_wall': bare.dims['wall'], 'hinge_mm': round(bare.dims['length'], 2), 'post': d,
            'post_hole': round(d_hole, 2), 'stub_wall': WALL_MM, 'slot_wall': round(wall, 2), 'neck': round(d - SNAP_MM, 2),
            'lobe_room': round(lobe, 2), 'solid_mm': round(max(end, tube_r * slope / deep_back, SEAT_MM + TIP_PLAY_MM) + WALL_MM, 2),
            'proud_mm': round(max(0.0, bare.dims['length'] / 2 + HEAD_PLAY + HEAD_T - tube_r), 2)}
    bought = (*bare.bought, {'item': 'hinged hoop post', 'spec': f'Ø{d:.2f} mm drawn wire, hard {karat}k, {post_mm:.1f} mm, '
                             'soldered into the arm', 'karat': karat, 'qty': 1})
    return HoopClosure(bare.placed(frame).placed(place), put(bare.body('a').solid.transform(frame)), put(arm), put(wire),
                       put(thin), put(bare.body('pin').solid.transform(frame)), put(clear), put(seat),
                       rot @ pivot + off_by, rot @ out, free, dims, bought)
