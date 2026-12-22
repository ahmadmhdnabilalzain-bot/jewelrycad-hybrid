"""Perch, legs and feet, tail, ring eye and pearl drop of the parrot pendant.

All places are shown pixels (u, v) read on the photo (see frame.py); depths z and hidden sides are decisions.
The cast metal is ONE distance field (mm, metal negative) with the enamel cells already left in the list of cuts.
"""
from __future__ import annotations

import numpy as np
import trimesh
from matplotlib.path import Path as Outline
from scipy.interpolate import PchipInterpolator

from bench.forms import Limb
from bench.wires import _without_pinholes, blend, one_body, skin

import frame
from frame import PX_PER_MM, mm

STEP = 0.05
CELL_DEPTH = 0.28                       # champleve cell
FILL_UNDER = 0.02                       # enamel is stoned just under the gold

# ---- perch: middle line and size read on the photo (dia. about 3.3 mm), z = +1 by order
PERCH_Z, PERCH_R = 1.0, 1.65
PERCH_LINE = [(505, 1716), (530, 1727), (580, 1743), (650, 1753), (730, 1759), (850, 1770), (950, 1779),
              (1003, 1783), (1048, 1788)]
LEFT_END = ((537, 1722), (-.92, -.39, 0.0))         # oblique plane: (pixel on it, outward direction)
RIGHT_END = ((1001, 1783), (.72, .22, .66))         # the face that looks at the viewer
STRIPES, STRIPE_W = 16, .36                         # 16 x (0.36 blue + 0.29 gold)
BORE_R, BORE_DEPTH = PERCH_R - .55, .65             # wall 0.55
HATCH_PITCH, HATCH_W, HATCH_DEPTH = .45, .2, .15

# ---- legs and toes: (u, v, z, radius mm); toe z = None means "lying on the perch's front"
LEGS = [[(712, 1500, .9, .85), (710, 1570, 1.5, .8), (704, 1625, 1.7, .66), (690, 1665, 1.9, .6), (676, 1688, 2.0, .72)],
        [(838, 1500, .9, .85), (840, 1572, 1.5, .8), (841, 1628, 1.7, .66), (843, 1668, 1.9, .6), (846, 1692, 2.0, .72)]]
FRONT_TOES = [[(674, 1684), (648, 1698), (640, 1720), (636, 1748), (632, 1772)],
              [(682, 1686), (706, 1698), (710, 1726), (704, 1756), (698, 1784)],
              [(838, 1690), (820, 1702), (810, 1726), (804, 1750), (801, 1772)],
              [(854, 1694), (874, 1707), (880, 1734), (881, 1764), (880, 1791)]]
TOE_R = [.55, .5, .46, .36, .24]                    # knuckle to claw tip (tip 0.48 mm across)
TOE_SUNK = .35                                      # share of a toe's radius that stands out of the perch's middle
HIND_TOES = [(676, 1688), (846, 1692)]

# ---- tail: outline read on the photo, a flat slab behind the perch
TAIL = [(690, 1545), (815, 1545), (822, 1650), (820, 1760), (810, 1812), (790, 1840), (765, 1856), (730, 1857),
        (702, 1845), (683, 1822), (672, 1780), (668, 1700), (674, 1620)]
TAIL_Z, TAIL_T, TAIL_EDGE = (-2.2, -.55), 1.65, .3
TAIL_STRIPES = [('enamel_green', 678, 688), ('enamel_red', 697, 716), ('enamel_green', 724, 740),
                ('enamel_red', 748, 772), ('enamel_blue', 781, 808)]     # gaps 8-9 px = gold ridges >= 0.3 mm

# ---- eye (cast), jump ring and pin (bought), pearl
EYE_AT, EYE_R, EYE_WIRE, EYE_Z = (757, 1835), .8, .3, .5
JUMP_R, JUMP_WIRE = .88, .24
PIN_R, PIN_WIRE = .55, .22
PEARL_U = 755
PEARL = [(1919, .0), (1921, 10), (1926, 17), (1942, 28), (1962, 43), (1990, 58), (2015, 71), (2040, 77),
         (2065, 73), (2083, 60), (2096, 38), (2101, 20), (frame.BOTTOM_V, 0)]        # (v, half width px)


def unit(a):
    a = np.asarray(a, float)
    return a / np.linalg.norm(a)


def perch_line() -> Limb:
    return Limb([mm(u, v, PERCH_Z) for u, v in PERCH_LINE], PERCH_R, side=(0, 0, 1))


def perch_front(u: float, v: float) -> float:
    """z of the perch's front skin under a pixel (its crown where the pixel is off the rod)."""
    us, vs = np.array(PERCH_LINE).T
    d = (v - np.interp(u, us, vs)) / PX_PER_MM
    return PERCH_Z + float(np.sqrt(max(PERCH_R ** 2 - d ** 2, 0.0)))


def toe(points) -> Limb:
    xyz = [mm(u, v, perch_front(u, v) + r * TOE_SUNK) for (u, v), r in zip(points, TOE_R)]
    return Limb(xyz, TOE_R)


def hind_toe(u: float, v: float) -> Limb:
    """Hidden in the photo: from the foot back over the top of the rod and down behind it."""
    us, vs = np.array(PERCH_LINE).T
    mid = np.interp(u, us, vs)
    top = mid - PERCH_R * PX_PER_MM
    return Limb([mm(u, v, 1.9), mm(u + 4, top, 1.0), mm(u + 6, top + 14, -.3), mm(u + 8, mid, -.7)],
                [.6, .52, .45, .3])


def leg(points) -> Limb:
    return Limb([mm(u, v, z) for u, v, z, _ in points], [r for *_, r in points])


def torus_field(p, centre, radius, wire, axis):
    q = p - centre
    h = q @ unit(axis)
    rho = np.linalg.norm(q - h[..., None] * unit(axis), axis=-1)
    return np.hypot(rho - radius, h) - wire


def outline_field(x, y, pixels) -> np.ndarray:
    """Signed 2-D distance (mm, inside negative) to an outline of pixels, on the grid (x, y)."""
    corners = np.array([mm(u, v)[:2] for u, v in pixels])
    q = np.stack(np.meshgrid(x, y, indexing='ij'), -1).reshape(-1, 2)
    near = np.full(len(q), np.inf)
    for a, b in zip(corners, np.roll(corners, -1, 0)):
        t = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        near = np.minimum(near, np.linalg.norm(q - a - t[:, None] * (b - a), axis=1))
    return np.where(Outline(corners).contains_points(q), -near, near).reshape(len(x), len(y))


class Grid:
    def __init__(self, lo, hi, step=STEP):
        self.lo, self.step = np.asarray(lo, float), step
        self.axes = [np.arange(a, b + step, step) for a, b in zip(lo, hi)]
        self.shape = tuple(len(a) for a in self.axes)
        self.points = np.stack(np.meshgrid(*self.axes, indexing='ij'), -1).astype(np.float32)

    def empty(self):
        return np.full(self.shape, 2.0, np.float32)

    def field(self, form, pad=1.0):
        """A form's distance, worked out only near its own box."""
        out = self.empty()
        cut = tuple(slice(*np.searchsorted(a, [form.box[0][k] - pad, form.box[1][k] + pad]))
                    for k, a in enumerate(self.axes))
        p = self.points[cut]
        if p.size:
            out[cut] = np.minimum(form.distance(p.reshape(-1, 3).astype(float)).reshape(p.shape[:3]), 2.0)
        return out


def perch_fields(g: Grid):
    """(solid rod with its two oblique ends, the raw round rod, stripe distance, distance inside the ends)."""
    rod = perch_line()
    raw = g.field(rod, pad=.6)
    planes = [((g.points - mm(*px, z=PERCH_Z)) @ unit(n).astype(np.float32)) for px, n in (LEFT_END, RIGHT_END)]
    ends = np.maximum(*planes)
    body = np.maximum(raw, ends)
    line = rod._line
    near = np.abs(raw) < .8
    p = g.points[near].astype(float)
    _, i = line['tree'].query(p)
    v = p - line['c'][i]
    angle = np.arctan2((v * line['across'][i]).sum(1), (v * line['side'][i]).sum(1))
    pitch = 2 * np.pi / STRIPES
    stripe = g.empty()
    stripe[near] = (np.abs((angle + pitch / 2) % pitch - pitch / 2) * PERCH_R) - STRIPE_W / 2
    return body, raw, stripe, ends


def bore_field(g: Grid, raw):
    """The open right end: a shallow blind hole with a hatched floor."""
    px, n = RIGHT_END
    n = unit(n)
    q = g.points - mm(*px, z=PERCH_Z).astype(np.float32)
    depth = -(q @ n.astype(np.float32))                         # into the metal from the end face
    hole = np.maximum(raw + (PERCH_R - BORE_R), depth - BORE_DEPTH).astype(np.float32)
    across = q @ unit(np.cross(n, (.5, 1, 0))).astype(np.float32)
    ridge = np.abs((across + HATCH_PITCH / 2) % HATCH_PITCH - HATCH_PITCH / 2) - HATCH_W / 2
    groove = np.maximum.reduce([raw + (PERCH_R - BORE_R), BORE_DEPTH - .02 - depth,
                                depth - BORE_DEPTH - HATCH_DEPTH, ridge])
    return np.minimum(hole, groove)


def tail_fields(g: Grid):
    """(rounded flat slab, its 2-D outline distance)."""
    flat = outline_field(g.axes[0], g.axes[1], TAIL)[..., None].astype(np.float32)
    z = g.points[..., 2]
    mid = sum(TAIL_Z) / 2
    a = flat + TAIL_EDGE
    b = np.abs(z - mid) - (TAIL_T / 2 - TAIL_EDGE)
    slab = np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - TAIL_EDGE
    return np.minimum(slab, 2.0).astype(np.float32), flat


def feet_field(g: Grid):
    out = g.empty()
    for points, toes in zip(LEGS, (FRONT_TOES[:2], FRONT_TOES[2:])):
        foot = g.field(leg(points))
        for t in toes:
            foot = blend(foot, g.field(toe(t)), .12).astype(np.float32)
        out = np.minimum(out, foot)
    for u, v in HIND_TOES:
        out = blend(out, g.field(hind_toe(u, v)), .12).astype(np.float32)
    return out


def eye_field(g: Grid):
    ring_d = torus_field(g.points, mm(*EYE_AT, z=EYE_Z).astype(np.float32), EYE_R, EYE_WIRE, (0, 0, 1)).astype(np.float32)
    u, v = EYE_AT                                       # a short cast neck up into the rod
    neck = g.field(Limb([mm(u, v - 45, EYE_Z), mm(u, v - EYE_R * PX_PER_MM, EYE_Z)], .42, side=(0, 0, 1)))
    return blend(ring_d, neck, .1).astype(np.float32)


def cell(skin_d, stripe, keep_clear, top):
    """An enamel cell under the surface `skin_d`, between stripe walls, clear of what overlaps it."""
    return np.maximum.reduce([skin_d - top, -skin_d - CELL_DEPTH, stripe, .06 - keep_clear])


def cells_mesh(g: Grid, field) -> trimesh.Trimesh:
    pad = np.pad(field, 1, constant_values=1.0)
    m = skin(pad, g.lo - g.step, g.step)
    keep = [b for b in m.split(only_watertight=False) if abs(b.volume) > .02]
    return trimesh.util.concatenate(keep)


def tail_cells(g: Grid, slab, flat, others):
    """(colour, field of cut, field of fill) for each lengthwise stripe on the tail's front."""
    x = g.points[..., 0]
    front = TAIL_Z[1] - g.points[..., 2]                         # depth under the front face
    rim = np.broadcast_to(flat + .35, g.shape)
    for colour, u0, u1 in TAIL_STRIPES:
        x0, x1 = mm(u0, 0)[0], mm(u1, 0)[0]
        stripe = np.maximum(x0 - x, x - x1)
        walls = np.maximum.reduce([stripe, rim, .06 - others])
        cut = np.maximum.reduce([walls, front - CELL_DEPTH, -front - .12])
        fill = np.maximum.reduce([walls, front - CELL_DEPTH, FILL_UNDER - front])
        yield colour, cut, fill


def ring(centre, radius, wire, axis) -> trimesh.Trimesh:
    m = trimesh.creation.torus(radius, wire, major_sections=64, minor_sections=24)
    m.apply_transform(trimesh.geometry.align_vectors([0, 0, 1], unit(axis)))
    m.apply_translation(centre)
    return m


def drop_findings():
    """Jump ring through the cast eye (edge-on in the photo), then the pin's loop and its shaft into the pearl."""
    top = mm(*EYE_AT, z=EYE_Z)
    loop = top - [0, EYE_R + EYE_WIRE + .08 + PIN_R + PIN_WIRE, 0]       # clear under the eye
    jump = top - [0, EYE_R + .28, 0]                                     # round the eye's and the pin's wire
    end = np.array([loop[0], mm(PEARL_U, 1985)[1], EYE_Z])
    start = loop - [0, PIN_R, 0]
    shaft = trimesh.creation.cylinder(PIN_WIRE, segment=[start, end], sections=32)
    pin = trimesh.boolean.union([ring(loop, PIN_R, PIN_WIRE, (0, 0, 1)), shaft], engine='manifold')
    return [('jump_ring', ring(jump, JUMP_R, JUMP_WIRE, (1, 0, 0))), ('pearl_pin', pin)], shaft


def pearl(shaft) -> trimesh.Trimesh:
    """Round in plan, its profile read on the photo, drilled for the pin; the bottom is exactly at v 2103."""
    v, half = np.array(PEARL, float).T
    vs = np.linspace(v[0], v[-1], 90)
    r = np.clip(PchipInterpolator(v, half)(vs), 0, None) / PX_PER_MM
    profile = np.c_[r, [mm(0, q)[1] for q in vs]][::-1]
    body = trimesh.creation.revolve(profile, sections=96)        # about +Z
    body.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))   # z -> y
    body.merge_vertices()
    body.apply_translation([mm(PEARL_U, 0)[0], 0, EYE_Z])
    if body.volume < 0:
        body.invert()
    a, b = shaft.bounds
    hole = trimesh.creation.cylinder(PIN_WIRE + .03, segment=[[(a[0] + b[0]) / 2, a[1] - .05, EYE_Z],
                                                              [(a[0] + b[0]) / 2, b[1] + .6, EYE_Z]], sections=32)
    return trimesh.boolean.difference([body, hole], engine='manifold')


def build() -> frame.Parts:
    g = Grid(mm(488, 1875, -2.45), mm(1058, 1470, 3.6))
    rod, raw, stripe, ends = perch_fields(g)
    rod = np.maximum(rod, -bore_field(g, raw))
    feet, eye = feet_field(g), eye_field(g)
    slab, flat = tail_fields(g)

    metal = blend(np.minimum(rod, slab), feet, .2).astype(np.float32)
    metal = np.minimum(metal, eye)

    parts = frame.Parts()
    parts.metal = [one_body(_without_pinholes(skin(metal, g.lo, g.step)))]

    others = np.minimum.reduce([feet, eye, slab])
    along = np.maximum(ends + .35, stripe)
    perch_cut = cell(raw, along, others, .12)
    perch_fill = cell(raw, along, others, -FILL_UNDER)
    parts.cuts.append(cells_mesh(g, perch_cut))
    parts.fills.append(('enamel_blue', cells_mesh(g, perch_fill)))

    tail_others = np.minimum.reduce([feet, eye, rod])
    by_colour: dict[str, list] = {}
    for colour, cut, fill in tail_cells(g, slab, flat, tail_others):
        parts.cuts.append(cells_mesh(g, cut.astype(np.float32)))
        by_colour.setdefault(colour, []).append(cells_mesh(g, fill.astype(np.float32)))
    parts.fills += [(c, trimesh.util.concatenate(m)) for c, m in by_colour.items()]

    parts.findings, shaft = drop_findings()
    parts.fills.append(('pearl', pearl(shaft)))
    return parts
