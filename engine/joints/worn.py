"""Worn parts that are not clasps: clip-on earring back, slide loop, charm and stopper beads, ring guard.

Sizes and where they come from (knowledge grade; every C is a range: ask the caster):
  clip back    lobe 1.5 to 3.5 mm (C; joints/earwire.py takes a lobe up to 3.6). The spring is bought.
  slide loop   chain 1 to 8 mm wide, 0.8 to 4 thick, 0.3 play all round (CONVENTIONS section 5, parts that move).
  charm bead   bore 4.0 to 5.5 mm (C: European beads are sold for about 4.5 to 5; ask which bracelet).
  stopper      a silicone ring in a groove (C; bought, ask the supplier for its sheet), 0.4 under the chain to grip it.
  ring guard   0.75 to 3 US sizes (0.8128 mm each, ring_sizes_us.csv); strip 0.6 thick (C).
"""
from __future__ import annotations

from typing import NamedTuple

import manifold3d as m3d
import numpy as np

import findings as F

from .base import Anchor, Body, CLEARANCE, Joint, JointError, Motion, box, cylinder_x, rivet, union
from .check import closed_failures, escape_offset, motion_failures, sound_failures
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
                 notes=('the paddle is cast on its own; the spring holds it shut and is bought, not modelled',))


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
    """A sprung strip inside the bottom of a ring that is too large (finger axis Y, head +Z): soldered to the shank at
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
    # the +X half reaches into the shank and is soldered there; the other end stops just short of it: it springs
    face = (sector(0.0, span) ^ disc(r + 0.05)) + (sector(-span, 0.02) ^ disc(r - 0.05))
    solid = face.extrude(float(band_width)).translate([0, 0, -band_width / 2]).rotate([90, 0, 0])
    foot = arc((rn + min(out, r)) / 2, np.array([min(meets, span)]))[0]
    return Part(solid, {'bore_after': round(bore - h, 3), 'thickness': t, 'ends_deg': round(float(np.degrees(span)), 1),
                        'solder_at': (round(float(foot[0]), 3), round(float(foot[1]), 3))})
