"""The pin and the catch on the back of a brooch: bought joint, stem and catch on two pads cast with the piece.

    c = pin_catch.closure(host)              # host: the brooch as one manifold, its face +Z, its top +Y
    metal = c.fit(host)                      # the casting: host with the two soldering pads
    bad = c.failures(metal)                  # [] when the pin shuts, is held, opens freely, and the piece hangs well
    Piece(.., findings=c.findings())         # the bought parts: 3DM only, never in the STL; c.bought is the order
    Order('brooch', .., pin=c.record)        # plain numbers: sign-off checks the finished casting with record.failures

The pin runs level across the back, the joint on the left as seen from the front (as on the back photo of met238030); for
the other side mirror the finished solids. `at` is a point the pin's middle passes, its depth is not used; without it the
pin lies in the top third of the piece (and always over the centre of weight), in the middle of the back. Both pads end at one height, over the higher of
their two places, so joint and catch stay in line on a domed or hollow back. Each pad reaches down to the metal under
it, whatever its shape, and never through to the front. `pad_mm` lifts the pin when something on the back is in its way.

The catch is a safety catch: the stem drops into a slot that is open away from the piece, and a turning ring shuts it.
All bought parts are stand-ins with the right gauge and length; no source gives a joint's or catch's own sizes, so
measure the bought ones and correct the pads before casting. A thumb-piece stands on the ring and moves in a window of the
catch; it lies on one side when the ring is shut and on the other when it is open, little further out than the catch.

Where the numbers come from (knowledge/expert unless said otherwise):
    stem 0.6 to 1.5                  sizing_findings/findings.csv FCW-110
    stem 0.9 when none is asked      agent/pieces/met238030/build.py PIN (its own choice, a 41 mm brooch)
    pin back 25.4 to 50.8 long       findings.csv FCW-111; that this is the joint's end to the stem's tip is our reading
    catch in line with the joint, both soldered to the back
                                     findings.csv FCW-112, which found no source for where on the back they sit
    rivet wire is bought             sizing_findings/cast_vs_bought.csv CVB-12; joint and catch have no row there, FCW-111
                                     is a shop's page that sells them
    rivet 0.8                        GLBR-0020, joints.hinge scale 'rivet'
    0.05 between bought parts        GLBR-0020, joints.base.HEAD_PLAY
    0.5 pad and eye wall             agent/CHECKLIST.md Metal: 0.5 is its least for small work that is not filigree
    0.3 of pad inside the metal      joints.base.MIN_ENGAGE
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

import manifold3d as m3d
import numpy as np
import trimesh

import findings as F
import seats
from joints.base import (
    HEAD_PLAY,
    HEAD_T,
    MIN_ENGAGE,
    Anchor,
    Body,
    Joint,
    JointError,
    Motion,
    Release,
    box,
    cylinder_x,
    rivet,
    union,
)
from joints.check import (
    GAP_TOL,
    OVERLAP_MM3,
    closed_failures,
    escape_offset,
    overlap,
    sound_failures,
)
from joints.hinge import SCALES

STEM_RANGE_MM = (0.6, 1.5)
STEM_MM = 0.9
LENGTH_RANGE_MM = (25.4, 50.8)
PLAY_MM = HEAD_PLAY
WALL_MM = 0.5
PAD_MM = 0.5
# own choices from here on
BASE_MM = 0.5          # the foot plate of the bought joint
CATCH_MM = 1.8         # the catch along the pin; met238030's hook has 1.5
LIP_MM = 0.4           # the catch's metal beside and round its turning ring
RING_MM = 0.3          # the turning ring's wall
THUMB_MM, THUMB_OUT = 0.4, 0.6     # the thumb-piece on the ring: its thickness, and how far it stands out of the catch
THUMB_DEG = 42.0       # where it lies, open and shut, either side of straight up; between them the catch has a window,
# narrower than the ring, or the ring would come out of it
TIP_MM, POINT_MM = 2.0, 1.5     # the stem past the catch, and how much of that is its point
LEDGE_MM = 0.4         # pad left free round a foot, for the solder
EDGE_MM = 0.5          # from either end of the pin back to the edge of the piece
CLOTH_MM = 1.0         # between the shut stem and the back, for the cloth
OVER_WEIGHT_MM = 1.0   # the least the pin lies over the centre of weight when no place is asked
TOP_THIRD = 2 / 3      # and never lower than this share of the height: ganoksin.com/article/pinback-placement-hints
OPEN_DEG = 90.0        # as far as the stem has to open
SWEEP_DEG = 2.5        # the swing is swept without gaps between these steps (0.01 mm off at the tip of the longest stem)
HELD_DEG = 3.0         # a shut stem must meet the catch before it has turned this far either way
FUSED = 0.95           # of a pad's foot that must have metal right under it
UNDER_MM = 0.1         # how far under the foot that is looked for
SEEN_MM2 = 0.01        # numerical noise of the outline
RUN_STEP_MM = 0.1
PAD_GRID = 16          # each side of a pad follows the back in this many steps
# The most a brooch weighs for the pin to carry it on cloth. No standard was found; our own limit, just over the heaviest
# of the 18k retail listings seen (search snippets only, 2026-12-23, pages not opened: about 5 to 24.6 g).
MAX_BROOCH_G = 25.0
BOUGHT = ('joint', 'joint rivet', 'catch', 'catch ring', 'pin stem')


@dataclass(frozen=True)
class Sizes:
    """The bought parts, in mm. The pin's axis stands `height` over the pads."""
    stem: float
    karat: int

    @property
    def rivet(self) -> float:
        return F.karat_value(SCALES['rivet']['pin'], 'flat', self.karat)

    @property
    def hole(self) -> float:
        return self.rivet + 2 * PLAY_MM

    @property
    def eye_r(self) -> float:
        return self.hole / 2 + F.karat_value(WALL_MM, 'flat', self.karat)

    @property
    def eye_w(self) -> float:
        """The stem's eye, a little wider than the stem, so that the stem clears the joint's cheeks when it turns."""
        return self.stem + 2 * PLAY_MM

    @property
    def joint_half(self) -> float:
        return self.eye_w / 2 + PLAY_MM + F.karat_value(WALL_MM, 'flat', self.karat)

    @property
    def bore_r(self) -> float:
        return self.stem / 2 + PLAY_MM

    @property
    def ring_r(self) -> float:
        return self.bore_r + RING_MM

    @property
    def catch_r(self) -> float:
        return self.ring_r + PLAY_MM + LIP_MM

    @property
    def height(self) -> float:
        return max(BASE_MM + PLAY_MM + self.eye_r, self.catch_r, CLOTH_MM + self.stem / 2)

    @property
    def pad_half(self) -> float:
        return max(self.joint_half, self.catch_r) + LEDGE_MM

    @property
    def shortest(self) -> float:
        """Joint's end to stem's tip with half the length left free between joint and catch."""
        return 2 * (self.eye_r + CATCH_MM + TIP_MM)


# ---------------------------------------------------------------- the bought parts: origin on the rivet, the pin along
# +Y to the catch, +Z away from the piece

def _shaft(s: Sizes, tip: float) -> m3d.Manifold:
    """The stem without its eye: convex, so that a hull of two places is what it sweeps between them."""
    start, r = s.hole / 2 + PLAY_MM, s.stem / 2
    straight = m3d.Manifold.cylinder(tip - POINT_MM - start, r, r, 48).translate([0, 0, start])
    point = m3d.Manifold.cylinder(POINT_MM, r, r / 4, 48).translate([0, 0, tip - POINT_MM])
    return (straight + point).rotate([-90, 0, 0])


def _stem(s: Sizes, tip: float) -> m3d.Manifold:
    eye = cylinder_x(-s.eye_w / 2, s.eye_w / 2, s.eye_r)
    return eye + _shaft(s, tip) - cylinder_x(-s.eye_w, s.eye_w, s.hole / 2)


def _joint(s: Sizes) -> m3d.Manifold:
    """Two cheeks on a foot plate."""
    w, foot = s.joint_half, -s.height
    block = cylinder_x(-w, w, s.eye_r) + box((-w, w), (-s.eye_r, s.eye_r), (foot, 0))
    gap = s.eye_w / 2 + PLAY_MM
    slot = box((-gap, gap), (-2 * s.eye_r, 2 * s.eye_r), (foot + BASE_MM, 2 * s.eye_r))
    return block - slot - cylinder_x(-2 * w, 2 * w, s.hole / 2)


def _along(r: float, length: float, y: float) -> m3d.Manifold:
    """A round bar along the pin, its middle at y."""
    return m3d.Manifold.cylinder(length, r, r, 96, True).rotate([-90, 0, 0]).translate([0, y, 0])


def _slot(s: Sizes, length: float, y: float) -> m3d.Manifold:
    return box((-s.bore_r, s.bore_r), (y - length / 2, y + length / 2), (0, 2 * s.catch_r))


def _catch(s: Sizes, y: float) -> m3d.Manifold:
    block = _along(s.catch_r, CATCH_MM, y) + box((-s.catch_r, s.catch_r), (y - CATCH_MM / 2, y + CATCH_MM / 2), (-s.height, 0))
    width = CATCH_MM - 2 * LIP_MM
    groove = _along(s.ring_r + PLAY_MM, width, y)
    half, far = math.radians(THUMB_DEG) + (THUMB_MM / 2 + PLAY_MM) / (s.ring_r + PLAY_MM), 2 * s.catch_r
    fan = [(0.0, 0.0), *((far * math.sin(a), far * math.cos(a)) for a in np.linspace(half, -half, 13))]
    window = m3d.CrossSection([np.array(fan)]).extrude(width).rotate([90, 0, 0]).translate([0, y + width / 2, 0])
    return block - groove - window - _along(s.bore_r, 2 * CATCH_MM, y) - _slot(s, 2 * CATCH_MM, y)


def _ring(s: Sizes, y: float) -> m3d.Manifold:
    """The turning ring, open: its own slot lies in the catch's."""
    width = CATCH_MM - 2 * LIP_MM - 2 * PLAY_MM
    thumb = m3d.Manifold.cylinder(s.catch_r + THUMB_OUT - s.bore_r, THUMB_MM / 2, THUMB_MM / 2, 32).translate([0, 0, s.bore_r])
    thumb = (thumb + m3d.Manifold.sphere(0.4, 32).translate([0, 0, s.catch_r + THUMB_OUT])).rotate([0, THUMB_DEG, 0])
    return _along(s.ring_r, width, y) + thumb.translate([0, y, 0]) - _along(s.bore_r, 2 * width, y) - _slot(s, 2 * width, y)


def _pin_back(s: Sizes, catch_y: float, pads: dict, bought: dict) -> Joint:
    """The whole fitting, shut, with the cast pads it is soldered to."""
    tip = catch_y + CATCH_MM / 2 + TIP_MM
    ring = _ring(s, catch_y)
    bodies = (*(Body(name, pad, 'a') for name, pad in pads.items()),  # none when the casting already has them
              Body('joint', _joint(s), 'a', False, bought['joint']),
              Body('joint rivet', rivet(s.joint_half, s.hole, s.rivet), 'a', False, bought['joint rivet']),
              Body('catch', _catch(s, catch_y), 'a', False, bought['catch']),
              Body('catch ring', ring.rotate([0, -2 * THUMB_DEG, 0]), 'a', False),
              Body('pin stem', _stem(s, tip), 'b', False, bought['pin stem']))
    foot = Anchor((0, 0, -s.height), (0, 0, -1), 2 * s.pad_half, PAD_MM)
    swing = Motion('rotate', (1, 0, 0), 0, OPEN_DEG)
    return Joint('pin back', bodies, {'a': foot, 'b': Anchor((0, tip, 0), (0, 1, 0), s.stem, s.stem)}, PLAY_MM,
                 release=Release('the ring of the catch turned open', {'catch ring': ring}, swing),
                 soldered=(('joint', 'joint pad'), ('catch', 'catch pad')) if pads else ())


# ---------------------------------------------------------------- the back, looked at from behind (its own frame: +Z out of
# the back, the pin along +Y)

def _metal_under(back: m3d.Manifold, x: float, y: float) -> tuple[float, float] | None:
    """(height, thickness) of the first metal met from behind; None where there is none."""
    low, high = back.bounding_box()[2] - 1, back.bounding_box()[5] + 1
    hits = back.ray_cast((x, y, high), (x, y, low))
    if len(hits) < 2:
        return None
    first, second = (float(h.position[2]) for h in hits[:2])
    return first, first - second


def _run(back: m3d.Manifold, x: float, half: float) -> tuple[float, float]:
    """The pin's line from the first to the last place where the back is as wide as the pads."""
    ys = np.arange(back.bounding_box()[1] + RUN_STEP_MM / 2, back.bounding_box()[4], RUN_STEP_MM)
    there = [y for y in ys if all(_metal_under(back, x + dx, y) for dx in (-half, 0, half))]
    if not there:
        raise JointError(f'pin back: the back has no metal {2 * half:.2f} mm wide along the pin: move the pin (at)')
    return float(there[0]), float(there[-1])


def _pad_shape(back: m3d.Manifold, name: str, x: tuple, y: tuple) -> dict[tuple, tuple]:
    """(height, foot) of the back under every place of a pad's grid."""
    out, missing = {}, 0
    grid = [np.linspace(a, b, PAD_GRID + 1) for a, b in (x, y)]
    for i in range(PAD_GRID + 1):
        for j in range(PAD_GRID + 1):
            inwards = [g[k] + 1e-4 * np.sign(g.mean() - g[k]) for g, k in zip(grid, (i, j), strict=True)]
            found = _metal_under(back, *inwards)
            missing += found is None
            if found:
                out[i, j] = found[0], found[0] - min(MIN_ENGAGE, found[1] / 2)
    if missing:
        raise JointError(f'pin back: {name}: {100 * missing / (PAD_GRID + 1) ** 2:.0f} % of its {x[1] - x[0]:.2f} x '
                         f'{y[1] - y[0]:.2f} mm lies off the metal: move the pin (at) or change its length')
    return out


def _pad(shape: dict, x: tuple, y: tuple, top: float) -> m3d.Manifold:
    """A block with a flat top whose foot follows the back, just inside the metal."""
    foot = np.array([[shape[i, j][1] for j in range(PAD_GRID + 1)] for i in range(PAD_GRID + 1)])

    def laid(points):
        p = np.asarray(points, float)
        i, j = np.rint(p[:, 0] * PAD_GRID).astype(int), np.rint(p[:, 1] * PAD_GRID).astype(int)
        z = foot[i, j] + p[:, 2] * (top - foot[i, j])
        return np.column_stack([x[0] + p[:, 0] * (x[1] - x[0]), y[0] + p[:, 1] * (y[1] - y[0]), z])
    return m3d.Manifold.cube([1, 1, 1]).refine(PAD_GRID).warp_batch(laid)


def _outline(solid: m3d.Manifold) -> m3d.CrossSection:
    """The piece's outline from the front, its openings filled: seeing the pin through an opening is no fault."""
    def area(p) -> float:
        return float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])) / 2
    return m3d.CrossSection([p for p in solid.project().to_polygons() if area(p) > 0])


def _centre_of_weight(solid: m3d.Manifold) -> np.ndarray:
    return np.asarray(seats.manifold_to_trimesh(solid).center_mass)


# ---------------------------------------------------------------- the closure

@dataclass(frozen=True)
class PinCatch:
    """The pin back, shut, where it sits on the piece."""
    joint: Joint
    shaft: m3d.Manifold         # the stem without its eye, for the swing
    frame: np.ndarray           # 3 x 4: from the back's own frame to the piece's
    dims: dict
    bought: tuple

    @property
    def record(self) -> PinBack:
        """The pin back as plain numbers: where it really sits, for the order and the hand-over."""
        at, up, back = (tuple(float(v) for v in self.frame[:, k]) for k in (3, 0, 2))
        return PinBack(at, self.dims['exact_length'], self.dims['stem'], back, up)

    @property
    def pads(self) -> m3d.Manifold:
        return self.joint.cast_half('a')

    def fit(self, host: m3d.Manifold) -> m3d.Manifold:
        """The casting: the host with both pads."""
        before, out = len(host.decompose()), host + self.pads
        if before != 1 or len(out.decompose()) != 1:
            raise JointError(f'pin back: the piece is {before} bodies and {len(out.decompose())} with its pads, expected 1 '
                             f'and 1: is it one closed casting, and the host this closure was made for?')
        return out

    def swept(self, start: float, end: float) -> m3d.Manifold:
        """Everything the stem passes when it turns from one angle to another (0 is shut, more is open)."""
        turn = self.joint.release.motion.matrix
        places = [self.shaft.transform(turn(d))
                  for d in np.linspace(start, end, max(2, math.ceil(abs(end - start) / SWEEP_DEG) + 1))]
        return union(m3d.Manifold.batch_hull(list(pair)) for pair in pairwise(places))

    def failures(self, casting: m3d.Manifold) -> list[str]:
        """Everything wrong with the pin back on this finished casting (`fit`'s, with its ornament); [] when it works."""
        return [f'pin back: {line}' for line in (
            *sound_failures(self.joint), *closed_failures(self.joint), *self._pads_fused(casting), *self._held(),
            *self._travel(casting), *self._worn(casting))]

    def _pads_fused(self, casting: m3d.Manifold) -> list[str]:
        out = []
        if casting.status() != m3d.Error.NoError or len(casting.decompose()) != 1:
            out.append(f'casting: {len(casting.decompose())} bodies, expected one closed solid')
        for name in ('joint pad', 'catch pad'):
            pad = self.joint.body(name).solid
            lost = (pad - casting).volume()
            if lost > OVERLAP_MM3:
                out.append(f'{name}: {lost:.3f} of its {pad.volume():.3f} mm3 is not in the casting')
            under = pad.translate((-UNDER_MM * self.frame[:, 2]).tolist()) - pad
            share = overlap(under, casting) / under.volume()
            if share < FUSED:
                out.append(f'{name}: only {100 * share:.0f} % of its foot is on metal, needs {100 * FUSED:.0f} %')
        return out

    def _seated(self, casting: m3d.Manifold) -> list[str]:
        """Joint and catch stand on metal of the finished casting, and none of the bought parts is inside it."""
        s = Sizes(self.dims['stem'], self.dims['karat'])
        catch_y = self.dims['exact_length'] - s.eye_r - TIP_MM - CATCH_MM / 2
        out = []
        for name, half, y in (('joint', s.joint_half, (-s.eye_r, s.eye_r)),
                              ('catch', s.catch_r, (catch_y - CATCH_MM / 2, catch_y + CATCH_MM / 2))):
            under = box((-half, half), y, (-s.height - UNDER_MM, -s.height)).transform(self.frame)
            share = overlap(under, casting) / under.volume()
            if share < FUSED:
                out.append(f'{name}: no metal under {100 * (1 - share):.0f} % of its foot, no pad was cast there')
        for body in self.joint.bodies:
            if not body.cast and (inside := overlap(body.solid, casting)) > OVERLAP_MM3:
                out.append(f'{body.name}: {inside:.3f} mm3 of this bought part is inside the metal')
        return out

    def _held(self) -> list[str]:
        """Shut, the stem rests in the catch and comes out of nothing."""
        stem, catch = (self.joint.body(n).solid for n in ('pin stem', 'catch'))
        shut = union(b.solid for b in self.joint.bodies if b.side == 'a')
        out, gap = [], stem.min_gap(catch, 1.0)
        if gap > PLAY_MM + GAP_TOL:
            out.append(f'shut: the stem does not rest in the catch, {gap:.2f} mm or more away (allowed {PLAY_MM})')
        for way, deg in (('open', HELD_DEG), ('towards the back', -HELD_DEG)):
            if overlap(self.swept(0, deg), shut) <= OVERLAP_MM3:
                out.append(f'shut: the catch does not stop the stem from turning {way}')
        # not tipped: tipping a long stem 12 degrees about its middle would start it outside the joint. Turning is above
        if (off := escape_offset(shut, stem, tilts=False)) is not None:
            out.append(f'shut: the stem comes out, free at offset {off} mm')
        return out

    def _travel(self, casting: m3d.Manifold) -> list[str]:
        """The stem swings from shut to open, the catch's ring turned open, and touches nothing."""
        ring = self.joint.release.shapes['catch ring']
        fixed = {'casting': casting, 'joint': self.joint.body('joint').solid, 'catch': self.joint.body('catch').solid + ring}
        whole, out = self.swept(0, OPEN_DEG), []
        for name, solid in fixed.items():
            if overlap(whole, solid) <= OVERLAP_MM3:
                continue
            for deg in np.arange(0, OPEN_DEG, SWEEP_DEG):
                hit = self.swept(deg, deg + SWEEP_DEG) ^ solid
                if abs(hit.volume()) > OVERLAP_MM3:
                    where = np.asarray(hit.bounding_box()).reshape(2, 3).mean(0).round(1).tolist()
                    out.append(f'travel: the stem runs into the {name} between {deg:g} and {deg + SWEEP_DEG:g} deg of '
                               f'{OPEN_DEG:g}, at {where}, by {abs(hit.volume()):.3f} mm3')
                    break
        return out

    def _worn(self, casting: m3d.Manifold) -> list[str]:
        """Room for the cloth, nothing of it seen from the front, the weight under the pin."""
        out, gap = [], self.shaft.min_gap(casting, 2 * CLOTH_MM)
        if gap < CLOTH_MM - GAP_TOL:
            out.append(f'worn: {gap:.2f} mm between the shut stem and the back, cloth needs {CLOTH_MM}: more pad_mm')
        rot, by = self.frame[:, :3], self.frame[:, 3]
        back = np.column_stack([rot.T, -rot.T @ by])
        front = _outline(casting.transform(back))
        for body in self.joint.bodies:
            seen = (body.solid.transform(back).project() - front).area()
            if seen > SEEN_MM2:
                out.append(f'worn: the {body.name} stands past the outline, {seen:.2f} mm2 of it seen from the front')
        over = float((self.frame[:, 3] - _centre_of_weight(casting)) @ self.frame[:, 0])
        if over < 0:
            out.append(f'worn: the pin lies {-over:.2f} mm under the centre of weight, the brooch tips forward: move it up (at)')
        return out

    def findings(self) -> tuple:
        """(name, trimesh) of each bought part, as bench.piece.Piece takes them."""
        return tuple((b.name, seats.manifold_to_trimesh(b.solid)) for b in self.joint.bodies if not b.cast)


@dataclass(frozen=True)
class PinBack:
    """A pin back as plain numbers (JSON and the hand-over keep them; lists come back as tuples). `at` is the joint's
    rivet in the piece's frame, `length` the joint's end to the stem's tip; the pads under joint and catch are part
    of the casting."""
    at: tuple[float, float, float]
    length: float
    stem: float = STEM_MM
    back: tuple[float, float, float] = (0.0, 0.0, -1.0)
    up: tuple[float, float, float] = (0.0, 1.0, 0.0)

    def __post_init__(self):
        for name in ('at', 'back', 'up'):
            value = tuple(float(v) for v in getattr(self, name))
            if len(value) != 3 or not all(map(math.isfinite, value)):
                raise JointError(f'pin back: {name} must be three numbers, not {getattr(self, name)!r}')
            object.__setattr__(self, name, value)
        _asked(self.stem, self.length)

    def failures(self, casting: trimesh.Trimesh, karat: int = 18) -> list[str]:
        """Everything wrong with this pin back on the finished casting: stands on it, shuts, swings open, stands
        clear of the back along its whole length, sits above the centre of weight. [] when it works."""
        s = Sizes(self.stem, karat)
        if self.length < s.shortest:
            return [f'pin back: {self.length:.1f} mm is too short for a Ø{self.stem} stem, needs {s.shortest:.1f}']
        frame = np.column_stack([_back_frame(self.back, self.up), self.at])
        catch_y = self.length - s.eye_r - TIP_MM - CATCH_MM / 2
        order = _order(s, self.length)
        made = PinCatch(_pin_back(s, catch_y, {}, order).placed(frame),
                        _shaft(s, self.length - s.eye_r).transform(frame), frame,
                        {'exact_length': self.length, 'stem': self.stem, 'karat': karat}, tuple(order.values()))
        metal = seats.trimesh_to_manifold(casting)
        return [f'pin back: {line}' for line in (
            *sound_failures(made.joint), *closed_failures(made.joint), *made._seated(metal), *made._held(),
            *made._travel(metal), *made._worn(metal))]


def brooch_failures(casting: trimesh.Trimesh, pin: PinBack | None, findings, grams: float, karat: int) -> list[str]:
    """What stops a brooch: no pin and catch, bought parts that are not there, a pin that does not work on the written
    casting (it shuts, is held, swings open, stands clear, hangs straight), or more weight than cloth carries."""
    heavy = [f'brooch weight: {grams:.1f} g cast, cloth carries up to {MAX_BROOCH_G:.0f} g'] if grams > MAX_BROOCH_G else []
    if pin is None:
        return ['pin back: not measured: the order does not say where the pin back sits (Order.pin)', *heavy]
    there = {name for name, _ in findings}
    missing = [f'pin back: the {name} is not among the bought parts: the brooch cannot be worn'
               for name in BOUGHT if name not in there]
    return [*missing, *pin.failures(casting, karat), *heavy]


def _back_frame(back, up) -> np.ndarray:
    """The turn from the back's own frame to the piece's: X up, Y from joint to catch, Z out of the back."""
    z, x = (np.asarray(v, float) / np.linalg.norm(v) for v in (back, up))
    if abs(float(z @ x)) > 1e-6:
        raise JointError('pin back: up must lie in the piece, square to back')
    return np.column_stack([x, np.cross(z, x), z])


def _asked(stem: float, length: float | None) -> None:
    for what, value, (low, high), row in (('stem', stem, STEM_RANGE_MM, 'FCW-110'),
                                          ('length', length, LENGTH_RANGE_MM, 'FCW-111')):
        if value is not None and not low <= value <= high:
            raise JointError(f'pin back: {what} {value} mm, bought ones run from {low} to {high} (findings.csv {row})')


def _placed_length(run: tuple[float, float], length: float | None, middle: float | None) -> tuple[float, float]:
    """(the joint's end, the stem's tip) along the pin."""
    room = run[1] - run[0] - 2 * EDGE_MM
    need = length or LENGTH_RANGE_MM[0]
    if room < need:
        raise JointError(f'pin back: the back is {run[1] - run[0]:.2f} mm along the pin; {need} mm of pin back '
                         f'(findings.csv FCW-111: {LENGTH_RANGE_MM[0]} to {LENGTH_RANGE_MM[1]}) and {EDGE_MM} at each end '
                         f'need {need + 2 * EDGE_MM:.2f}: {need - room:.2f} mm missing')
    length = length or min(room, LENGTH_RANGE_MM[1])
    centre = sum(run) / 2 if middle is None else middle
    slack = (room - length) / 2
    centre = float(np.clip(centre, sum(run) / 2 - slack, sum(run) / 2 + slack))
    return centre - length / 2, centre + length / 2


def _order(s: Sizes, length: float) -> dict:
    """What to buy, by body name."""
    note = F.spring_note(s.karat)
    specs = {'joint': f'pin joint for a Ø{s.rivet:.2f} rivet, soldered to its pad',
             'joint rivet': f'Ø{s.rivet:.2f} mm wire, {2 * (s.joint_half + PLAY_MM + HEAD_T):.1f} mm over both heads',
             'catch': f'safety catch for a Ø{s.stem:.2f} stem, soldered to its pad, in line with the joint',
             'pin stem': f'Ø{s.stem:.2f} mm hard wire, {length:.1f} mm from the joint\'s end to the tip'
                         + (f' ({note})' if note else '')}
    return {name: {'item': f'brooch {name}', 'spec': spec, 'karat': s.karat, 'qty': 1} for name, spec in specs.items()}


def closure(host: m3d.Manifold, at=None, length: float | None = None, stem: float = STEM_MM, karat: int = 18,
            back=(0.0, 0.0, -1.0), up=(0.0, 1.0, 0.0), pad_mm: float = PAD_MM) -> PinCatch:
    """The pin back for this piece. length: the joint's end to the stem's tip; None: the longest that fits. Raises
    JointError, with the number that is short, when it does not fit."""
    _asked(stem, length)
    if pad_mm < PAD_MM:
        raise JointError(f'pin back: pads of {pad_mm} mm, a cast plate needs {PAD_MM}')
    turn, s = _back_frame(back, up), Sizes(stem, karat)
    seen = host.transform(np.column_stack([turn.T, np.zeros(3)]))
    middle = None if at is None else turn.T @ np.asarray(at, float)
    low, high = seen.bounding_box()[0], seen.bounding_box()[3]
    x = (max(float(_centre_of_weight(seen)[0]) + OVER_WEIGHT_MM, low + TOP_THIRD * (high - low)) if middle is None
         else float(middle[0]))
    start, tip = _placed_length(_run(seen, x, s.pad_half), length, None if middle is None else float(middle[1]))
    if tip - start < s.shortest:
        raise JointError(f'pin back: {tip - start:.1f} mm is too short for a Ø{stem} stem, needs {s.shortest:.1f}')

    pivot, catch_y = start + s.eye_r, tip - TIP_MM - CATCH_MM / 2
    across = (x - s.pad_half, x + s.pad_half)
    spans = {'joint pad': (pivot - s.eye_r - LEDGE_MM, pivot + s.eye_r + LEDGE_MM),
             'catch pad': (catch_y - CATCH_MM / 2 - LEDGE_MM, catch_y + CATCH_MM / 2 + LEDGE_MM)}
    shapes = {name: _pad_shape(seen, name, across, y) for name, y in spans.items()}
    top = max(h for shape in shapes.values() for h, _ in shape.values()) + pad_mm
    centre = np.array([x, pivot, top + s.height])
    pads = {name: _pad(shapes[name], across, y, top).translate((-centre).tolist()) for name, y in spans.items()}

    order = _order(s, tip - start)
    frame = np.column_stack([turn, turn @ centre])
    dims = {'length': round(tip - start, 2), 'exact_length': float(tip - start), 'karat': karat, 'stem': stem, 'rivet': s.rivet, 'pin_over_pads': round(s.height, 2),
            'pad_width': round(2 * s.pad_half, 2),
            'pad_tallest': {n: round(top - min(h for h, _ in shape.values()), 2) for n, shape in shapes.items()}}
    return PinCatch(_pin_back(s, catch_y - pivot, pads, order).placed(frame), _shaft(s, tip - pivot).transform(frame), frame,
                    dims, tuple(order.values()))
