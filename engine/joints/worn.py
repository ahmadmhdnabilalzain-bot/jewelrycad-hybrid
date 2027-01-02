"""Worn parts that are not clasps: clip-on earring back, slide loop, charm and stopper beads, ring guard.

Sizes and where they come from (knowledge grade; every C is a range: ask the caster):
  clip back    lobe 1.5 to 3.5 mm (C; joints/earwire.py takes a lobe up to 3.6). The spring is bought.
  slide loop   chain 1 to 8 mm wide, 0.8 to 4 thick, 0.3 play all round (CONVENTIONS section 5, parts that move).
  charm bead   bore 4.0 to 5.5 mm (C: European beads are sold for about 4.5 to 5; ask which bracelet).
  stopper      a silicone ring in a groove (C; bought, ask the supplier for its sheet), 0.4 under the chain to grip it.
  fibula       38 to 45 long, a bow hung under the pin of bench.pin_catch (its pin back is 25.4 to 50.8 long, FCW-111).
  gimmel       two half hoops, 2.0 wide and 1.8 thick, on a bought 0.6 rivet (GLBR-0020); bore 14 to 23.
  buckle ring  one casting: strap 1.2 thick, 4 to 8 wide (C); frame and tongue 1.0 wire.
  ring guard   0.75 to 3 US sizes (0.8128 mm each, ring_sizes_us.csv); strip 0.6 thick (C).
"""
from __future__ import annotations

from dataclasses import replace
from typing import NamedTuple

import manifold3d as m3d
import numpy as np

import findings as F

from .base import Anchor, Body, CLEARANCE, HEAD_PLAY, Joint, JointError, Motion, box, cylinder_x, rivet, union
from .check import closed_failures, escape_offset, motion_failures, pull_failures, sound_failures
from .earwire import EAR_X, PIVOT_HOLE, PIVOT_PIN, PIVOT_R, _clevis, _pin_bore

US_SIZE_MM = 0.8128
LOBE = (1.5, 3.5)
CHAIN_W, CHAIN_T = (1.0, 8.0), (0.8, 4.0)
BEAD_BORE, BEAD_WALL = (4.0, 5.5), 0.8
GUARD_SIZES, GUARD_T = (0.75, 3.0), 0.6


class Part(NamedTuple):
    solid: m3d.Manifold
    dims: dict


def _within(value: float, span: tuple, what: str):
    if not span[0] <= value <= span[1]:
        raise JointError(f'{what} {value}: proven from {span[0]} to {span[1]}, change it')


def _wire(points_yz, d: float):
    return F.wire_path([(0.0, float(y), float(z)) for y, z in points_yz], d, n=24)


DRAWN_PIN = 'the pivot gap is under what casting leaves open: it works only with a pin of drawn wire in a drilled hole'


def clip_back(lobe: float = 2.5, karat: int = 18) -> Joint:
    """A clip for an ear that is not pierced. z = 0 is the earring's back face; a paddle on a riveted pin presses the
    lobe to it and opens by turning away (-Z)."""
    _within(lobe, LOBE, 'clip back: lobe (mm)')
    t = F.karat_value(1.0, 'flat', karat)
    py, pz = 7.0, -(lobe + PIVOT_R)                     # nothing of the paddle stands nearer the earring than the pad
    pad = m3d.Manifold.cylinder(float(t), 3.0, 3.0, 96).translate([0, 0, float(-lobe - t)])
    plate = box((-EAR_X[1], EAR_X[1]), (py - PIVOT_R, py + PIVOT_R), (-0.1, 0.0))
    neck = (2.5, -lobe - t / 2 - 0.1)
    a = union([plate, _clevis(py, pz, 0.1, PIVOT_R)]) - _pin_bore(py, pz)
    barrel = cylinder_x(-EAR_X[0] + 0.15, EAR_X[0] - 0.15, PIVOT_R).translate([0, py, pz])
    paddle = union([barrel, _wire([(py, pz), neck], 1.0), pad]) - _pin_bore(py, pz)
    spring = {'item': 'spring', 'qty': 1, 'spec': 'flat torsion spring for an ear clip',
              'note': 'fitted on the pin before it is riveted'}
    pin = rivet(EAR_X[1], PIVOT_HOLE, PIVOT_PIN).translate([0, py, pz])
    bodies = (Body('plate', a, 'a'), Body('pin', pin, 'a', cast=False, bought=spring), Body('paddle', paddle, 'b'))
    anchors = {'a': Anchor((0, py, 0), (0, 0, 1), 2 * EAR_X[1], 2 * PIVOT_R),
               'b': Anchor((0, neck[0], neck[1]), (0, 0, -1), 1.0, 1.0)}
    return Joint('clip back', bodies, anchors, 0.1, Motion('rotate', (1, 0, 0), 0.0, 45.0, (0.0, py, pz)),
                 dims={'lobe': lobe, 'pad_d': 6.0},
                 notes=('the paddle is cast on its own; the spring holds it shut and is bought, not modelled', DRAWN_PIN))


def slide_loop(chain_width: float, chain_thickness: float, karat: int = 18, length: float = 4.0) -> Joint:
    """The tunnel on a slide pendant's back (front +Z), with the bought chain it runs on along X."""
    _within(chain_width, CHAIN_W, 'slide loop: chain width (mm)')
    _within(chain_thickness, CHAIN_T, 'slide loop: chain thickness (mm)')
    wall = F.karat_value(BEAD_WALL, 'flat', karat)
    y, z = chain_width / 2 + CLEARANCE, chain_thickness / 2 + CLEARANCE
    loop = box((-length / 2, length / 2), (-y - wall, y + wall), (-z - wall, z + wall)) \
        - box((-length, length), (-y, y), (-z, z))
    chain = box((-length * 2, length * 2), (-chain_width / 2, chain_width / 2),
                (-chain_thickness / 2, chain_thickness / 2))
    spec = {'item': 'chain', 'qty': 1, 'spec': f'omega or flat chain {chain_width} x {chain_thickness} mm'}
    anchors = {'a': Anchor((0, 0, z + wall), (0, 0, 1), length, 2 * y), 'b': Anchor((2 * length, 0, 0), (1, 0, 0), 1, 1)}
    return Joint('slide loop', (Body('loop', loop, 'a'), Body('chain', chain, 'b', cast=False, bought=spec)), anchors,
                 CLEARANCE, Motion('slide', (1, 0, 0), 0.0, length),
                 dims={'opening': (round(2 * y, 2), round(2 * z, 2)), 'wall': wall, 'length': length})


def slide_failures(joint: Joint) -> list[str]:
    """[] when the loop runs along its chain and cannot leave it sideways."""
    bad = sound_failures(joint) or closed_failures(joint) + motion_failures(joint)
    off = escape_offset(joint.body('loop').solid, joint.body('chain').solid, moves=((1, -1), (1, 1), (2, -1), (2, 1)))
    return bad + ([f'the loop comes off its chain: free at offset {off} mm'] if off is not None else [])


def _turned(profile: list) -> m3d.Manifold:
    """A body of revolution about Y from (radius, along) corners."""
    return m3d.CrossSection([np.array(profile, float)], m3d.FillRule.Positive).revolve(128).rotate([-90, 0, 0])


def _bead(od: float, bore: float, width: float, groove: tuple | None = None) -> m3d.Manifold:
    r, ri, h, c = od / 2, bore / 2, width / 2, min(width, od - bore) / 4
    metal = _turned([(ri, -h), (r - c, -h), (r, -h + c), (r, h - c), (r - c, h), (ri, h)])
    if groove:
        metal -= _turned([(ri - 0.1, -groove[1] / 2), (groove[0], -groove[1] / 2), (groove[0], groove[1] / 2),
                          (ri - 0.1, groove[1] / 2)])
    return metal


def charm_bead(od: float = 10.0, bore: float = 4.5, width: float = 8.0, karat: int = 18) -> Part:
    """A bead for a European bracelet, its hole along Y. Decorate it by adding metal outside `od`."""
    _within(bore, BEAD_BORE, 'charm bead: bore (mm)')
    wall = F.karat_value(BEAD_WALL, 'flat', karat)
    if (od - bore) / 2 < wall or width < 4.0:
        raise JointError(f'charm bead: od {od} round a {bore} bore leaves a wall under {wall} (or width {width} under 4): '
                         'make od or width larger')
    return Part(_bead(od, bore, width), {'od': od, 'bore': bore, 'width': width, 'wall': round((od - bore) / 2, 2)})


def stopper_bead(chain_d: float = 3.0, od: float = 10.0, width: float = 7.0, karat: int = 18) -> Joint:
    """A charm bead that stays where it is put: a bought silicone ring in a groove grips the chain."""
    _within(chain_d, (2.0, 3.5), 'stopper bead: chain (mm)')
    bore, groove = 4.5, (3.25, 2.0)
    wall = F.karat_value(BEAD_WALL, 'flat', karat)
    if od / 2 - groove[0] < wall or width < groove[1] + 2 * wall:
        raise JointError(f'stopper bead: od {od} or width {width} leaves a wall under {wall} at the groove: make it larger')
    grip = 0.4
    inner = (chain_d - grip) / 2
    insert = _turned([(inner, -0.9), (groove[0] - 0.05, -0.9), (groove[0] - 0.05, 0.9), (inner, 0.9)])
    spec = {'item': 'silicone ring', 'qty': 1, 'spec': f'ID {2 * inner:.1f}, OD {2 * groove[0] - 0.1:.1f}, 1.8 mm long',
            'note': 'squeezed into the groove after polishing; never heated'}
    anchors = {'a': Anchor((od / 2, 0, 0), (1, 0, 0), 2.0, 2.0), 'b': Anchor((0, 0, 0), (0, 1, 0), 1.0, 1.0)}
    return Joint('stopper bead', (Body('bead', _bead(od, bore, width, groove), 'a'),
                                  Body('insert', insert, 'b', cast=False, bought=spec)), anchors, 0.05,
                 dims={'od': od, 'bore': bore, 'width': width, 'grip': grip})


def insert_failures(joint: Joint) -> list[str]:
    off = escape_offset(joint.body('bead').solid, joint.body('insert').solid)
    return closed_failures(joint) + ([f'the insert falls out: free at offset {off} mm'] if off is not None else [])


def ring_guard(bore: float, sizes_down: float, band_width: float, karat: int = 18) -> Part:
    """A strip inside the bottom of a ring that is too large (finger axis Y, head +Z): soldered to the shank at
    its +X end, the other end free. The finger passes a hole `sizes_down` US sizes smaller."""
    _within(sizes_down, GUARD_SIZES, 'ring guard: sizes down')
    _within(band_width, (1.8, 8.0), 'ring guard: band width (mm)')
    r = bore / 2
    h = sizes_down * US_SIZE_MM
    t = GUARD_T
    rn = r - h / 2                                      # the finger's new circle, its middle h / 2 towards the head
    out = rn + t
    cos = np.clip((h * h / 4 + out * out - r * r) / (h * out), -1, 1)
    meets = float(np.arccos(cos))                       # where the strip's back reaches the shank
    span = max(meets + np.radians(6), np.radians(50))

    def arc(radius, angles):
        return np.c_[radius * np.sin(angles), h / 2 - radius * np.cos(angles)]

    def disc(radius):
        return m3d.CrossSection.circle(float(radius), 360)

    def sector(lo, hi):
        angles = np.linspace(lo, hi, 90)
        return m3d.CrossSection([np.vstack([arc(out, angles), arc(rn, angles[::-1])])], m3d.FillRule.Positive)
    # the +X half reaches into the shank and is soldered there; the other end stops just short of it: it lies free
    face = (sector(0.0, span) ^ disc(r + 0.05)) + (sector(-span, 0.02) ^ disc(r - 0.05))
    solid = face.extrude(float(band_width)).translate([0, 0, -band_width / 2]).rotate([90, 0, 0])
    foot = arc((rn + min(out, r)) / 2, np.array([min(meets, span)]))[0]
    return Part(solid, {'bore_after': round(bore - h, 3), 'thickness': t, 'ends_deg': round(float(np.degrees(span)), 1),
                        'solder_at': (round(float(foot[0]), 3), round(float(foot[1]), 3))})


FIBULA, BORE = (38.0, 45.0), (14.0, 23.0)   # over 45 the longest bought pin (50.8) no longer spans the feet


def fibula_bow(length: float = 45.0, karat: int = 18) -> m3d.Manifold:
    """The bow of a fibula, face +Z, its two ends at y = 0 and the arch hanging below them (-Y). It takes the brooch's
    own pin: c = pin_catch.closure(bow, at=(0, 0, 0)); casting = c.fit(bow); fibula_failures(c, casting)."""
    _within(length, FIBULA, 'fibula: length (mm)')
    d = F.karat_value(2.4, 'round', karat)
    half, depth = length / 2, length / 4
    arch = [(half * np.cos(a), depth * np.sin(a), 0.0) for a in np.linspace(np.pi, 2 * np.pi, 48)]
    feet = [m3d.Manifold.cylinder(2.0, 3.5, 3.5, 96).translate([x, 0, -1.0]) for x in (-half, half)]
    return union([F.wire_path(arch, d, n=32), *feet])


def fibula_failures(catch, casting: m3d.Manifold) -> list[str]:
    """The pin back's own checks, less the one a fibula is made to break: its pin shows under the bow."""
    return [line for line in catch.failures(casting) if 'stands past the outline' not in line]


def hinge_failures(joint: Joint) -> list[str]:
    """[] when the two sides swing free about the pivot and nothing comes off it. The pull is tried on the metal within
    3.5 mm of the axis: the search tips a body about its own middle, which lifts a large hoop clean off a pin it cannot
    leave. Cutting the rest away can only make leaving easier."""
    o, axis = np.array(joint.motion.origin), np.abs(np.array(joint.motion.axis))
    size = np.where(axis > 0.5, 100.0, 3.5)
    near = box(*[(float(c - h), float(c + h)) for c, h in zip(o, size)])
    knuckle = replace(joint, bodies=tuple(replace(b, solid=b.solid ^ near) for b in joint.bodies))
    return sound_failures(joint) or closed_failures(joint) + motion_failures(joint) + pull_failures(knuckle)


def _hoop(r_in: float, r_out: float, y0: float, y1: float) -> m3d.Manifold:
    return _turned([(r_in, y0), (r_out, y0), (r_out, y1), (r_in, y1)])


def gimmel(bore: float = 17.35, karat: int = 18) -> Joint:
    """A gimmel ring's two hoops (finger axis Y, head +Z), riveted at the bottom: on the finger they lie as one band,
    off it one swings out. Model the hands or the settings onto the two tops."""
    _within(bore, BORE, 'gimmel: bore (mm)')
    t, w, apart = F.karat_value(1.8, 'flat', karat), 2.0, 0.1
    r = bore / 2
    z = -(r + t / 2)
    hole = cylinder_x(-5, 5, PIVOT_HOLE / 2).rotate([0, 0, 90]).translate([0, 0, z])
    a = _hoop(r, r + t, -w - apart / 2, -apart / 2) - hole
    b = _hoop(r, r + t, apart / 2, w + apart / 2) - hole
    pin = rivet(w + apart / 2 + HEAD_PLAY, PIVOT_HOLE, PIVOT_PIN).rotate([0, 0, 90]).translate([0, 0, z])
    spec = {'item': 'rivet wire', 'qty': 1, 'spec': f'{PIVOT_PIN} mm, same karat', 'note': 'peened after polishing'}
    bodies = (Body('hoop_a', a, 'a'), Body('pin', pin, 'a', cast=False, bought=spec), Body('hoop_b', b, 'b'))
    anchors = {'a': Anchor((0, -w / 2, r + t), (0, 0, 1), w, t), 'b': Anchor((0, w / 2, r + t), (0, 0, 1), w, t)}
    return Joint('gimmel', bodies, anchors, apart, Motion('rotate', (0, 1, 0), 0.0, 90.0, (0.0, 0.0, z)),
                 dims={'bore': bore, 'thickness': t, 'width': 2 * w + apart},
                 notes=('two castings; each hoop is hallmarked', DRAWN_PIN))


def buckle_ring(bore: float = 17.35, width: float = 6.0, karat: int = 18) -> Part:
    """A strap and buckle ring, one casting (finger axis Y, head +Z): the hoop, the strap's end lying over it one step
    higher with its holes, the buckle frame and tongue on top, a keeper."""
    _within(bore, BORE, 'buckle ring: bore (mm)')
    _within(width, (4.0, 8.0), 'buckle ring: width (mm)')
    t, d = F.karat_value(1.2, 'flat', karat), F.karat_value(1.0, 'round', karat)
    r = bore / 2
    out, step = r + t, r + 2 * t - 0.1                  # the end sinks 0.1 into the hoop: one metal

    def at(angle: float, radius: float, y: float = 0.0) -> tuple:
        return float(radius * np.sin(np.radians(angle))), y, float(radius * np.cos(np.radians(angle)))

    def arc(r_in: float, r_out: float, lo: float, hi: float, wide: float):
        angles = np.radians(np.linspace(lo, hi, 64))
        pts = np.vstack([np.c_[r_out * np.sin(angles), r_out * np.cos(angles)],
                         np.c_[r_in * np.sin(angles), r_in * np.cos(angles)][::-1]])
        face = m3d.CrossSection([pts[::-1]], m3d.FillRule.Positive)       # angles run from +Z to +X: clockwise
        return face.extrude(float(wide)).translate([0, 0, -wide / 2]).rotate([90, 0, 0])
    strap = width * 0.7
    metal = [_hoop(r, out, -width / 2, width / 2), arc(out - 0.1, step, -15.0, 75.0, strap),
             arc(out - 0.1, step + 0.6, 52.0, 60.0, width)]
    top, half_x, half_y = step + d / 2 - 0.2, 2.2, width / 2 + d / 2
    corners = [(x, y, top) for x, y in ((-half_x, -half_y), (half_x, -half_y), (half_x, half_y), (-half_x, half_y))]
    metal.append(F.wire_path(corners, d, closed=True, n=24))
    metal += [F.wire_path([(-half_x, y, top), (half_x, y, top)], d, n=24) for y in (0.0,)]
    metal += [F.wire_path([(-half_x, s * half_y, top), at(-14.0, r + t / 2, s * width / 4)], d, n=24) for s in (-1, 1)]
    solid = union(metal)
    for angle in (30.0, 42.0):
        solid -= m3d.Manifold.sphere(0.5, 48).translate(list(at(angle, step + 0.15)))
    return Part(solid, {'bore': bore, 'width': width, 'thickness': t, 'strap': round(strap, 2)})
