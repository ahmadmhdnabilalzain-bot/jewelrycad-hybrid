"""The six pear drops of rehearsal_r6: each its own casting, with an eye, a stem and (three) a small stone on it."""
from __future__ import annotations

from dataclasses import dataclass

import manifold3d as m3d
import numpy as np
import trimesh

import seats

import solids
import stones as setting
import trace as read
from plume import EYE_R, EYE_WIRE, EYE_Z, LINK_MM

LOW, TOP = 0.8, 2.2             # the drop's body from the back plane
TAPER = 0.92                    # the collet narrows towards the front
WIDER = 1.06                    # its foot over the outline read, so that a rim of metal stands round the stone
STONE_GROW = 0.95               # leaves a rim the caster can fill


@dataclass(frozen=True)
class Drop:
    name: str
    parts: list
    cuts: list
    seats: list                 # stones.Seat
    ring: trimesh.Trimesh       # the jump ring it hangs on (bought, 3DM only)
    eye: tuple[float, float]    # where the leaf tip's eye is, on the face


def _drop(name, middle, width, height, stone_at, stone_w, stone_l, stem_top, small, back: float) -> Drop:
    low = LOW + back
    x, y = read.mm('drop', [middle])[0]
    w, h = WIDER * read.length('drop', width), WIDER * read.length('drop', height)
    outline = seats.stone_outline('pear', h, w)
    body = solids.section(np.c_[x - outline[:, 1], y + outline[:, 0]])
    small_top = body.translate([-x, -y]).scale([TAPER, TAPER]).translate([x, y])
    parts = [m3d.Manifold.extrude(body.translate([-x, -y]), TOP - low, scale_top=(TAPER, TAPER)).translate([x, y, low]),
             solids.slab(solids.edge(small_top, 0.4), TOP - 0.2, TOP + solids.EDGE_UP)]

    sx, sy = read.mm('drop', [stone_at])[0]
    length, wide = STONE_GROW * read.length('drop', stone_l), STONE_GROW * read.length('drop', stone_w)
    grips, centre = setting.pear(sx, sy, length, wide, TOP, low)
    parts += grips
    fitted_, cuts = [centre], []

    ex, ey = read.mm('drop', [stem_top])[0]
    eye = (ex, ey, EYE_Z)
    parts += solids.ring(eye, EYE_R, EYE_WIRE, 'Z')
    parts += solids.bar([(ex, ey - EYE_R, EYE_Z), (x, y + h / 2 - 0.6, EYE_Z)], 0.5)
    if small is not None:
        px, py, d = small
        cx, cy = read.mm('drop', [(px, py)])[0]
        chosen = setting.calibrated([setting.Spot(cx, cy, read.length('drop', d), TOP)])
        size = chosen[0][1]
        parts.append(solids.slab(m3d.CrossSection.circle(size / 2 + 0.65, solids.SEG).translate([cx, cy]), low, TOP))
        parts += solids.bar([(cx, cy, EYE_Z), (ex, ey - EYE_R, EYE_Z)], 0.45)
        beads, fitted = setting.rounds(chosen, low)
        parts, fitted_ = parts + beads, fitted_ + fitted
    ring = solids.trimesh_of(solids.ring(np.array(eye) + (0, LINK_MM, 0), LINK_MM, 0.6, 'X'))
    return Drop(name, parts, cuts, fitted_, ring, (ex, ey + 2 * LINK_MM))


def drops(back: float) -> list[Drop]:
    return [_drop(*spec, back=back) for spec in read.DROPS]
