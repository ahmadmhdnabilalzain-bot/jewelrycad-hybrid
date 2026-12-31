"""Clasps the other modules do not have: toggle, hook and eye, S, magnetic. Frame and checks as in joints/base.py.

None of these is held in every direction, so each is proven by `failures` here: held against what pulls it when worn.
No cast part is made to spring: gold that was cast takes a set long before a mouth has opened.

Sizes and where they come from (knowledge grade; every C is a range: ask the caster):
  toggle   bar longer than the ring's inside, at most twice it (FCW-070 and FCW-071, L, one heuristic each); ring inside
           6 to 14 mm and wires 1.6 / 1.8 (C, retail findings sheets).
  hook, S  wire 1.2 to 2.2 (C). The mouth is wider than the wire and the pull holds the eye (a 0.3 snap would strain
           the bend about 5 %). The S's other end is squeezed shut once at the bench.
  magnetic K&J Magnetics D41-N52 (1/4 x 1/16 in, 0.67 kg) and D32 (3/16 x 1/8 in, 0.62 kg): pull against thick steel
           at contact, from the maker's pages as a search showed them (B for the maker, C until the data sheet is read).
"""
from __future__ import annotations

import numpy as np

import findings as F

from .base import (Anchor, Body, CLEARANCE, Joint, JointError, MIN_ENGAGE, Motion, Release, union)
from .check import closed_failures, escape_offset, motion_failures, release_failures, sound_failures
from .rings import ring_solid

TOGGLE_RING = (6.0, 14.0)
HOOK_WIRE = (1.2, 2.2)
# 0.2 % yield of 18k yellow, MPa: as cast (the annealed figure), cold worked, and cast then age hardened (the low end of
# 360-660). Corti, Gold Bulletin, as quoted in karat_min_dimensions.csv ys.18k.corti.gb (confidence L: the table's
# column assignment is unverified there).
YIELD = {'cast': 90.0, 'cold worked': 300.0, 'hardened': 360.0}
STRONGER = {22: 1 / 1.86, 21: 1 / 1.54, 18: 1.0, 14: 1 / 0.67}   # ratio.strength.*.derived, against 18k
MADE = {'cast': 'cast', 'hard': 'cold worked'}   # a hook's `made`
HARDENS = ('yellow', 'rose')   # 18k only; we have no source that another alloy age hardens
E_GOLD = 85000.0               # N/mm2, a textbook value; no source row in the repo


def spring_limit(state: str, karat: int, colour: str = 'yellow') -> tuple[float | None, str]:
    """(the strain a spring may take, '') or (None, why that state cannot be had). The one rule for every spring."""
    state = state or 'cast'
    if state not in YIELD:
        return None, f"no such state '{state}' (cast, cold worked, hardened)"
    if state == 'hardened' and (karat != 18 or colour not in HARDENS):
        return None, f'{karat}k {colour} does not age harden, or we have no source that it does'
    return YIELD[state] * min(1.0, STRONGER[karat]) / E_GOLD, ''
TUG_N = 20.0            # a snag on clothing, about 2 kg: our judgement, no source: ask the caster
TUG_NOTE = f'checked against a {TUG_N:.0f} N tug: our assumption, no source'
HARDEN = {'hard': 'make the hook from hard drawn wire soldered on, or harden it by hammering or tumbling: as cast it is soft',
          'cast': 'the hook is left as cast: no hardening is counted on'}
MAGNETS = {'D41-N52': (6.35, 1.59, 0.67), 'D32': (4.76, 3.18, 0.62)}   # diameter, thickness, pull kg
# what each loose clasp must not do when worn: (the check's words, the ways side b may try to creep)
_PULL_ONLY = ((0, -1), (0, 1), (1, 1), (2, -1), (2, 1))       # every way but back, -Y
HELD = {'hook clasp': ('the eye pulls out of the hook', _PULL_ONLY), 'S clasp': ('the eye pulls out of the S', _PULL_ONLY),
        'toggle': ('the bar pulls through the ring', ((0, -1), (0, 1), (1, 1), (2, -1), (2, 1))),     # never back: -Y
        'magnetic clasp': ('the halves slide apart sideways', ((0, -1), (0, 1), (2, -1), (2, 1)))}    # Y: the magnets'


def _within(value: float, span: tuple, what: str):
    if not span[0] <= value <= span[1]:
        raise JointError(f'{what} {value} mm: proven from {span[0]} to {span[1]} mm, change it')


def _rod(points, d: float):
    return F.wire_path([tuple(map(float, p)) for p in points], d, n=24)


def failures(joint: Joint) -> list[str]:
    """[] when a toggle or a magnetic clasp works."""
    bad = sound_failures(joint)
    if bad:
        return bad
    words, moves = HELD[joint.kind]
    fixed = union(b.solid for b in joint.bodies if b.side == 'a')
    moving = union(b.solid for b in joint.bodies if b.side == 'b')
    out = closed_failures(joint) + motion_failures(joint) + release_failures(joint)
    slack = {}
    if joint.kind == 'toggle':      # the bar rattles anywhere inside the ring: out is farther than that
        slack = {'reach': joint.dims['ring_id'] + 2.0, 'step': 0.3}
    elif 'eye_id' in joint.dims:    # the eye slides about on its own ring before it is out
        slack = {'reach': joint.dims['eye_id'] + 2.0, 'step': 0.25}
    off = escape_offset(fixed, moving, moves=moves, **slack)
    out += [f'{words}: free at offset {off} mm'] if off is not None else []
    if joint.kind == 'S clasp':     # its other eye is squeezed in at the bench and must not leave at all
        kept = union(b.solid for b in joint.bodies if b.name != 'eye_a')
        shut = escape_offset(kept, joint.body('eye_a').solid)
        out += [f'the closed eye comes out: free at offset {shut} mm'] if shut is not None else []
    return out


def toggle(ring_id: float = 9.0, karat: int = 18, bar: float | None = None) -> Joint:
    """A ring (side a, in the XZ plane) and a T bar (side b) whose stem comes back through it. It opens by turning the
    bar along the stem and feeding it through."""
    _within(ring_id, TOGGLE_RING, 'toggle: ring inside')
    wire, bar_wire = F.karat_value(1.6, 'round', karat), F.karat_value(1.8, 'round', karat)
    length = round(1.8 * ring_id, 1) if bar is None else float(bar)
    od = ring_id + 2 * wire
    if not od < length <= 2 * ring_id + 2 * wire:
        raise JointError(f'toggle: a {length} mm bar on a {ring_id} mm ring: the bar must be longer than the ring outside '
                         f'({od:.1f}) and at most {2 * ring_id + 2 * wire:.1f}')
    r = ring_id / 2 + wire / 2
    eye_r = 1.2 + wire / 2
    ring = union([ring_solid(ring_id, wire, 'Y', 128),
                  _rod([(-r, 0, 0), (-r - 1.5, 0, 0)], wire),
                  ring_solid(2.4, wire, 'Y').translate([-r - 1.5 - eye_r, 0, 0])])
    bar_y = -(wire / 2 + bar_wire / 2 + CLEARANCE)
    eye_y = wire / 2 + 3.0

    def t_bar(turned: bool):
        ends = [(0, bar_y - length / 2, 0), (0, bar_y + length / 2, 0)] if turned \
            else [(-length / 2, bar_y, 0), (length / 2, bar_y, 0)]
        return union([_rod(ends, bar_wire), _rod([(0, bar_y, 0), (0, eye_y, 0)], wire),
                      ring_solid(2.4, wire, 'Z').translate([0, eye_y + eye_r - wire / 4, 0])])

    release = Release('turn the bar along the stem', {'bar': t_bar(True)}, Motion('slide', (0, 1, 0), 0.0, length + 2))
    anchors = {'a': Anchor((-r - 1.5 - 2 * eye_r, 0, 0), (-1, 0, 0), 2.4, wire),
               'b': Anchor((0, eye_y + 2 * eye_r, 0), (0, 1, 0), 2.4, wire)}
    return Joint('toggle', (Body('ring', ring, 'a'), Body('bar', t_bar(False), 'b')), anchors, CLEARANCE,
                 release=release, dims={'ring_id': ring_id, 'bar': length, 'wire': wire, 'bar_wire': bar_wire},
                 notes=('it holds by the pull of the chain: not for a loose anklet',))


class _Hook:
    """A C of round wire in the YZ plane that takes an eye wire lying along X at the origin; its mouth faces -Y between
    the shank (top, running to -Y) and the tip."""

    def __init__(self, wire: float):
        self.wire = wire
        self.r = wire + CLEARANCE                              # centre line: the eye wire (= wire) hangs free in it
        self.mouth = self.r + 0.05                             # the eye wire passes level with its own centre
        self.travel = self._tip(self.mouth)[0] * -1 + wire + 0.2      # how far the eye moves to be out
        self.eye_id = round(self.travel + self.r + 0.2, 2)     # its far side does not meet the hook on the way

    def _tip(self, mouth: float) -> tuple:
        z = self.r - self.wire - mouth
        return -float(np.sqrt(self.r ** 2 - z ** 2)), float(z)

    def c(self, mouth: float):
        y, z = self._tip(mouth)
        end = np.arctan2(z, y)                                 # below the axis: between -pi and -pi/2
        arc = np.linspace(np.pi / 2, end, 25)
        return _rod([(0, self.r * np.cos(a), self.r * np.sin(a)) for a in arc], self.wire)

    def eye(self, y: float):
        """An eye whose near wire lies at (y, 0), running to +Y."""
        return ring_solid(self.eye_id, self.wire, 'Z', 96).translate([0, y + (self.eye_id + self.wire) / 2, 0])

    def release(self) -> Release:
        return Release('slacken and pass the eye out of the mouth', {}, Motion('slide', (0, -1, 0), 0.0, self.travel))


def _opens_at(h, karat: int, made: str, weight_g: float) -> float:
    """The pull that starts to unbend the C: the eye bears on the back of the bend, the shank holds it r to the side,
    so the worst section carries F x r in bending and F in tension."""
    if made not in MADE or karat not in STRONGER:
        raise JointError(f"hook: made {made!r} at {karat}k: made is 'hard' or 'cast', karat one of {sorted(STRONGER)}")
    d, r = h.wire, h.r
    opens = YIELD[MADE[made]] * STRONGER[karat] / (32 * r / (np.pi * d ** 3) + 4 / (np.pi * d ** 2))
    need = TUG_N + weight_g * 9.81 / 1000
    if opens < need:
        raise JointError(f'hook: made {made}, {d} mm wire opens at {opens:.0f} N and must stand {need:.0f} N (a tug and '
                         'the weight): use a thicker wire, or make it hard')
    return round(float(opens), 1)


def _worn_on(on: str, in_photo: bool) -> tuple:
    """What an open hook needs where it is worn: it holds only while something pulls it."""
    if on not in ('necklace', 'bracelet'):
        raise JointError(f"hook: on {on!r}: an open hook closes a 'necklace' or a 'bracelet'")
    if on == 'necklace':
        return ()
    if not in_photo:
        raise JointError('hook: on a bracelet nothing keeps pulling and an open hook can slip off: use a toggle or a '
                         'bought clasp; only where the photo shows a hook, pass in_photo=True (it takes a safety chain)')
    return ('on a bracelet: add a safety chain (the mouth cannot be narrowed: the eye is the same wire and would not pass)',)


def _flip(solid):
    """Turned half round the X axis: the b hook becomes the a hook."""
    return solid.rotate([180, 0, 0])


def hook_clasp(wire: float = 1.6, karat: int = 18, made: str = 'hard', weight_g: float = 20.0,
               on: str = 'necklace', in_photo: bool = False) -> Joint:
    """Hook (side a) and eye (side b)."""
    _within(wire, HOOK_WIRE, 'hook: wire')
    wire = F.karat_value(wire, 'round', karat)
    h = _Hook(wire)
    opens = _opens_at(h, karat, made, weight_g)
    wrist = _worn_on(on, in_photo)
    a_id, a_y = 2.4, -(h.travel + 1.0)

    def hook(mouth):
        return union([h.c(mouth), _rod([(0, 0, h.r), (0, a_y, h.r)], wire),
                      ring_solid(a_id, wire, 'Z').translate([0, a_y - a_id / 2, h.r])])

    anchors = {'a': Anchor((0, a_y - a_id - wire, h.r), (0, -1, 0), a_id, wire),
               'b': Anchor((0, h.eye_id + 1.5 * wire, 0), (0, 1, 0), h.eye_id, wire)}
    return Joint('hook clasp', (Body('hook', hook(h.mouth), 'a'), Body('eye', h.eye(0.0), 'b')), anchors, CLEARANCE,
                 release=h.release(),
                 dims={'wire': wire, 'mouth': h.mouth, 'eye_id': h.eye_id, 'opens_at_N': opens},
                 notes=('holds only while pulled', HARDEN[made], TUG_NOTE, *wrist))


def s_clasp(wire: float = 1.6, karat: int = 18, made: str = 'hard', weight_g: float = 20.0,
            on: str = 'necklace', in_photo: bool = False) -> Joint:
    """An S between two eyes: the a end is squeezed shut at the bench, the b end is a hook."""
    _within(wire, HOOK_WIRE, 'S clasp: wire')
    wire = F.karat_value(wire, 'round', karat)
    h = _Hook(wire)
    opens = _opens_at(h, karat, made, weight_g)
    wrist = _worn_on(on, in_photo)
    half = h.travel + 2 * h.r                              # the middle bar stays clear of the eye going out
    shut = wire - 2 * MIN_ENGAGE

    def s(mouth):
        b = union([h.c(mouth), _rod([(0, 0, h.r), (0, -h.travel, h.r)], wire)]).translate([0, half, 0])
        a = _flip(union([h.c(shut), _rod([(0, 0, h.r), (0, -h.travel, h.r)], wire)])).translate([0, -half, 0])
        return union([a, b, _rod([(0, -half + h.travel, -h.r), (0, half - h.travel, h.r)], wire)])

    eye_a = _flip(h.eye(0.0)).translate([0, -half, 0])
    eye_b = h.eye(half)
    anchors = {'a': Anchor((0, -half - h.eye_id - wire, 0), (0, -1, 0), h.eye_id, wire),
               'b': Anchor((0, half + h.eye_id + 1.5 * wire, 0), (0, 1, 0), h.eye_id, wire)}
    return Joint('S clasp', (Body('eye_a', eye_a, 'a'), Body('s', s(h.mouth), 'a'), Body('eye_b', eye_b, 'b')), anchors,
                 CLEARANCE, release=h.release(),
                 dims={'wire': wire, 'mouth': h.mouth, 'eye_id': h.eye_id, 'length': round(2 * (half + h.r), 2), 'opens_at_N': opens},
                 notes=(HARDEN[made], TUG_NOTE, *wrist))


def magnetic_clasp(magnet: str = 'D41-N52', karat: int = 18) -> Joint:
    """Two cups, each with a bought disc magnet glued in flush; the b cup's skirt goes over the a cup, so the halves can
    only part straight."""
    if magnet not in MAGNETS:
        raise JointError(f'magnetic clasp: no magnet {magnet!r}; choose one of {", ".join(MAGNETS)}')
    d, t, pull = MAGNETS[magnet]
    wall = F.karat_value(0.8, 'flat', karat)
    fit, recess, face, skirt = 0.15, 0.1, 0.1, 1.2
    ra = d / 2 + 0.1 + wall
    rb = ra + fit + wall
    floor = 0.8
    deep = floor + t + recess

    def cyl(r, y0, y1):
        return F.m3d.Manifold.cylinder(float(y1 - y0), float(r), float(r), 128).rotate([-90, 0, 0]).translate([0, float(y0), 0])

    def loop(y, out):
        return union([ring_solid(2.4, 1.2, 'Z').translate([0, y + out * 2.2, 0])])

    a = cyl(ra, -face - deep, -face) - cyl(d / 2 + 0.05, -face - recess - t, 0)
    b = (cyl(rb, -skirt, face + deep) - cyl(ra + fit, -skirt - 1, face)) - cyl(d / 2 + 0.05, -1, face + recess + t)
    a = union([a, loop(-face - deep, -1)])
    b = union([b, loop(face + deep, 1)])
    spec = (f'K&J Magnetics {magnet}, NdFeB disc {d} x {t} mm, Ni-Cu-Ni, {pull} kg against steel at contact; '
            'read the maker\'s data sheet before ordering')
    bought = {'item': 'magnet', 'spec': spec, 'qty': 1, 'note': 'glue in after casting and polishing, opposite poles facing; '
              'heat over 80 C kills it'}
    bodies = (Body('cup_a', a, 'a'), Body('magnet_a', cyl(d / 2, -face - recess - t, -face - recess), 'a', cast=False,
                                           bought=bought),
              Body('cup_b', b, 'b'), Body('magnet_b', cyl(d / 2, face + recess, face + recess + t), 'b', cast=False,
                                          bought=bought))
    anchors = {'a': Anchor((0, -face - deep - 3.4, 0), (0, -1, 0), 4.8, 1.2),
               'b': Anchor((0, face + deep + 3.4, 0), (0, 1, 0), 4.8, 1.2)}
    release = Release('pull the halves apart against the magnets', {}, Motion('slide', (0, 1, 0), 0.0, skirt + 1.0))
    return Joint('magnetic clasp', bodies, anchors, fit, release=release,
                 dims={'magnet': magnet, 'pull_kg': pull, 'air_gap': round(2 * (recess + face), 2), 'od': round(2 * rb, 2)},
                 notes=('only when the photo shows a magnetic clasp or the customer asks for one',
                        'warn the wearer: keep from a pacemaker; loose magnets are deadly to small children who swallow them',
                        'magnets are glued in after casting and polishing and never heated',
                        'open: the pull is not read off the maker\'s data sheet, so it is not promised',
                        'a magnet is not a lock: add a safety chain on a bracelet of value'),
                 soldered=(('cup_a', 'magnet_a'), ('cup_b', 'magnet_b')))
