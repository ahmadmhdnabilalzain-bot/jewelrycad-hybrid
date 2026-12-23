"""Perch, legs and feet, tail, ring eye and pearl drop of the parrot pendant.

All places are shown pixels (u, v) read on the photo (see frame.py); depths z and hidden sides are decisions.
The cast metal is ONE distance field (mm, metal negative) with the enamel cells already left in the list of cuts.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh
from matplotlib.path import Path as Outline
from scipy.interpolate import PchipInterpolator

import seats
from bench import forms
from bench.forms import Limb
from bench.links import MIN_FLOOR_MM, tapered_wire
from bench.wires import _without_pinholes, blend, one_body, skin

import body
import frame
from frame import PX_PER_MM, mm

STEP = 0.05
CELL_DEPTH = 0.25                       # champleve cell
FILL_UNDER = 0.02                       # enamel is stoned just under the gold

# ---- perch: middle line and size read on the photo (dia. about 3.3 mm), z = +1 by order
PERCH_Z, PERCH_R = 1.0, 1.65
PERCH_LINE = [(505, 1716), (530, 1727), (580, 1743), (650, 1753), (730, 1759), (850, 1770), (950, 1779),
              (1003, 1783), (1048, 1788)]
LEFT_END = ((537, 1722), (-.92, -.39, 0.0))         # oblique plane: (pixel on it, outward direction)
RIGHT_END = ((1001, 1783), (.72, .22, .66))         # the face that looks at the viewer
STRIPES, STRIPE_W = 18, .28                         # walls stay >= 0.25 gold and about 0.25 enamel at the floor
BORE_R, BORE_DEPTH = PERCH_R - .58, .45             # the open end: a wide mouth, rim 0.5 or more after rounding
CELL_STOPS = .35, .75                               # stripe cells end this far inside the left and right end faces
HATCH_PITCH, HATCH_W, HATCH_DEPTH = .45, .2, .15

# ---- legs: (u, v, z, radius mm); toes: (u, v) lying over the perch's front, the last point the claw's tip
LEGS = [[(714, 1500, .8, 1.1), (712, 1575, 1.25, 1.1), (708, 1618, 1.45, 1.05), (697, 1650, 1.75, .9), (680, 1674, 1.9, .85)],
        [(836, 1500, .8, 1.1), (838, 1578, 1.25, 1.1), (840, 1620, 1.45, 1.05), (842, 1652, 1.75, .9), (846, 1678, 1.9, .85)]]
FRONT_TOES = [[(674, 1684), (648, 1698), (640, 1720), (636, 1748), (632, 1780)],
              [(682, 1686), (706, 1698), (710, 1726), (704, 1756), (698, 1787)],
              [(838, 1690), (820, 1702), (810, 1726), (804, 1750), (801, 1778)],
              [(854, 1694), (874, 1707), (880, 1734), (881, 1764), (881, 1795)]]
TOE_D = [1.45, 1.15, .95, .9]                         # knuckle to the claw's root, smooth
CLAW_D = [.72, .52, .28]                            # a step narrower than the toe; only the tip is under 0.5
TOE_SUNK = .35                                      # share of a toe's radius that stands out of the perch's middle
CLAW_ARCH, CLAW_TIP = .5, .04                       # mm the claw's middle and tip stand off the perch's skin
HIND_TOES = [(676, 1688), (846, 1692)]
HIND_D = [1.2, 1.04, .9, .6]

# ---- tail: outline read on the photo, a smoothly rounded slab behind the perch (feather cells are added by others)
_TAIL_CORNERS = [(690, 1545), (815, 1545), (822, 1650), (820, 1760), (810, 1812), (790, 1842), (765, 1857),
                 (730, 1858), (702, 1845), (683, 1822), (672, 1780), (668, 1700), (674, 1620)]


def _rounded_outline(corners, times: int = 3) -> list:
    """Corner cutting: the clicked outline as one smooth closed curve."""
    p = np.asarray(corners, float)
    for _ in range(times):
        q = np.roll(p, -1, 0)
        p = np.stack([.75 * p + .25 * q, .25 * p + .75 * q], 1).reshape(-1, 2)
    return [(round(float(u), 1), round(float(v), 1)) for u, v in p]


TAIL_OUTLINE_PX = _rounded_outline(_TAIL_CORNERS)
TAIL_Z, TAIL_T, TAIL_EDGE = (-2.2, -.55), 1.65, .75  # front face at z = -0.55

# lengthwise feathers on the tail's front, read on the photo: (enamel, middle u at v 1683)
TAIL_STRIPES = [('enamel_red', 683), ('enamel_green', 707), ('enamel_green', 731), ('enamel_red', 755),
                ('enamel_blue', 779), ('enamel_red', 803)]
TAIL_AXIS_U, TAIL_TAPER = 750, .8                   # the stripes draw together towards the tip (share at v 1857)
TAIL_STRIPE_W = 15                                  # px (0.57 mm); the gold rib left between two is 9 px (0.34 mm)
TAIL_RIM = .35                                      # mm of gold between a cell and the tail's edge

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


def toe_lines(points) -> list:
    """(points mm, diameters) of one front toe: the toe, then its claw hooking down onto the perch."""
    def on_perch(u, v, off):
        return mm(u, v, max(perch_front(u, v) + off, 1.9 if v < 1700 else 0))
    toe = [on_perch(u, v, d / 2 * TOE_SUNK) for (u, v), d in zip(points, TOE_D)]
    (u0, v0), (u1, v1) = points[-2:]
    claw = [toe[-1], on_perch((u0 + u1) / 2, (v0 + v1) / 2, CLAW_ARCH), on_perch(u1, v1, CLAW_TIP)]
    return [(toe, TOE_D), (claw, CLAW_D)]


def hind_line(u: float, v: float) -> tuple:
    """Hidden in the photo: from the foot back over the top of the rod and down behind it."""
    us, vs = np.array(PERCH_LINE).T
    mid = np.interp(u, us, vs)
    top = mid - PERCH_R * PX_PER_MM
    return [mm(u, v, 1.9), mm(u + 4, top, 1.0), mm(u + 6, top + 14, -.3), mm(u + 8, mid, -.7)], HIND_D


def toe_wires(grow: float = 0.0) -> m3d.Manifold:
    """All toes and claws as one solid; grow (mm on the radius) makes the space the enamel cells keep clear of."""
    lines = [line for points in FRONT_TOES for line in toe_lines(points)] + [hind_line(*at) for at in HIND_TOES]
    wires = [tapered_wire(p, np.add(d, 2 * grow), floor=MIN_FLOOR_MM, step=.03) for p, d in lines]
    return m3d.Manifold.batch_boolean([seats.trimesh_to_manifold(w) for w in wires], m3d.OpType.Add)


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
    """(solid rod with its two oblique ends, the raw round rod, stripe distance, where the ends stop the cells)."""
    rod = perch_line()
    raw = g.field(rod, pad=.6)
    planes = [((g.points - mm(*px, z=PERCH_Z)) @ unit(n).astype(np.float32)) for px, n in (LEFT_END, RIGHT_END)]
    ends = np.maximum(*planes)
    body = (-blend(-raw, -ends, .3)).astype(np.float32)     # rounded rims: the oblique cuts leave no knife edge
    line = rod._line
    near = np.abs(raw) < .8
    p = g.points[near].astype(float)
    _, i = line['tree'].query(p)
    v = p - line['c'][i]
    angle = np.arctan2((v * line['across'][i]).sum(1), (v * line['side'][i]).sum(1))
    pitch = 2 * np.pi / STRIPES
    stripe = g.empty()
    stripe[near] = (np.abs((angle + pitch / 2) % pitch - pitch / 2) * PERCH_R) - STRIPE_W / 2
    return body, raw, stripe, np.maximum(*(plane + stop for plane, stop in zip(planes, CELL_STOPS)))


def bore_field(g: Grid, raw):
    """The open right end: a cut tube, a wide shallow hollow with a hatched floor."""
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
    flat = outline_field(g.axes[0], g.axes[1], TAIL_OUTLINE_PX)[..., None].astype(np.float32)
    z = g.points[..., 2]
    mid = sum(TAIL_Z) / 2
    a = flat + TAIL_EDGE
    b = np.abs(z - mid) - (TAIL_T / 2 - TAIL_EDGE)
    slab = np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - TAIL_EDGE
    return np.minimum(slab, 2.0).astype(np.float32), flat


def legs_field(g: Grid):
    return np.minimum(*(g.field(leg(points)) for points in LEGS))


def mount_shadow(g: Grid) -> np.ndarray:
    """For each (x, y): how near the body's mount comes to the tail's front face (mm; the least over that depth)."""
    work = body.mount_work()
    x, y = g.axes[0], g.axes[1]
    out = np.full((len(x), len(y)), 2.0)
    for z in np.arange(TAIL_Z[1] - .3, TAIL_Z[1] + .75, .1):
        p = np.stack(np.meshgrid(x, y, [z], indexing='ij'), -1).reshape(-1, 3)
        out = np.minimum(out, forms.distance(work, p).reshape(len(x), len(y)))
    return out.astype(np.float32)


def near_tail(g: Grid, field) -> np.ndarray:
    """A field's least value over the depth of the tail's front face, for each (x, y)."""
    z = g.axes[2]
    return field[..., (z > TAIL_Z[1] - .3) & (z < TAIL_Z[1] + .75)].min(-1)


def tail_stripe(g: Grid, at_u: float) -> np.ndarray:
    """2-D distance (mm, inside negative) to one lengthwise stripe."""
    x, y = np.meshgrid(g.axes[0], g.axes[1], indexing='ij')
    u = x * PX_PER_MM + frame.CENTRE[0]
    v = frame.CENTRE[1] - y * PX_PER_MM
    draw = np.interp(v, [1683, 1857], [1.0, TAIL_TAPER])
    middle = TAIL_AXIS_U + (at_u - TAIL_AXIS_U) * draw
    return ((np.abs(u - middle) - TAIL_STRIPE_W * draw / 2) / PX_PER_MM).astype(np.float32)


def tail_cells(g: Grid, slab, flat, covered) -> list:
    """(enamel, cut field, fill field) of each stripe on the tail's front, clear of what covers or joins it."""
    front = g.points[..., 2] - (sum(TAIL_Z) / 2)
    out = []
    for name, at_u in TAIL_STRIPES:
        stripe = tail_stripe(g, at_u)[..., None]
        keep = np.maximum.reduce([stripe, flat + TAIL_RIM, -covered[..., None]])
        keep = np.maximum(keep, .2 - front)                     # the front face only
        cut, fill = (np.maximum.reduce([slab - top, -slab - CELL_DEPTH, keep]) for top in (.12, -FILL_UNDER))
        out.append((name, cut, fill))
    return out


def eye_field(g: Grid):
    ring_d = torus_field(g.points, mm(*EYE_AT, z=EYE_Z).astype(np.float32), EYE_R, EYE_WIRE, (0, 0, 1)).astype(np.float32)
    u, v = EYE_AT                                       # a short cast neck up into the rod
    neck = g.field(Limb([mm(u, v - 45, EYE_Z), mm(u, v - EYE_R * PX_PER_MM, EYE_Z)], .42, side=(0, 0, 1)))
    return blend(ring_d, neck, .1).astype(np.float32)


def cell(skin_d, stripe, keep_clear, top):
    """An enamel cell under the surface `skin_d`, between stripe walls, clear of what overlaps it."""
    return np.maximum.reduce([skin_d - top, -skin_d - CELL_DEPTH, stripe, .06 - keep_clear])


def cells_mesh(g: Grid, field, clear: m3d.Manifold) -> trimesh.Trimesh:
    pad = np.pad(field, 1, constant_values=1.0)
    whole = seats.trimesh_to_manifold(skin(pad, g.lo - g.step, g.step)) - clear
    keep = [seats.manifold_to_trimesh(b) for b in whole.decompose() if b.volume() > .02]
    if not keep:
        raise ValueError('perch: an enamel cell field leaves no cell')
    return trimesh.util.concatenate(keep)


def ring(centre, radius, wire, axis) -> trimesh.Trimesh:
    """A bought ring of round wire (radius to the wire's middle, wire: its own radius)."""
    n = unit(axis)
    a = unit(np.cross(n, (0, 1, 0) if abs(n[1]) < .9 else (1, 0, 0)))
    t = np.linspace(0, 2 * np.pi, 32, endpoint=False)[:, None]
    points = centre + radius * (np.cos(t) * a + np.sin(t) * np.cross(n, a))
    return tapered_wire(points, 2 * wire, floor=2 * wire, closed=True)


def drop_findings():
    """Jump ring through the cast eye (edge-on in the photo), then the pin's loop and its shaft into the pearl."""
    top = mm(*EYE_AT, z=EYE_Z)
    loop = top - [0, EYE_R + EYE_WIRE + .08 + PIN_R + PIN_WIRE, 0]       # clear under the eye
    jump = top - [0, EYE_R + .28, 0]                                     # round the eye's and the pin's wire
    end = np.array([loop[0], mm(PEARL_U, 1985)[1], EYE_Z])
    start = loop - [0, PIN_R, 0]
    shaft = tapered_wire([start, end], 2 * PIN_WIRE, floor=2 * PIN_WIRE)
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
    g = Grid(mm(488, 1875, -2.45), mm(1058, 1435, 3.8))
    rod, raw, stripe, cell_ends = perch_fields(g)
    rod = np.maximum(rod, -bore_field(g, raw))
    legs, eye = legs_field(g), eye_field(g)
    slab, flat = tail_fields(g)

    metal = blend(np.minimum(rod, slab), legs, .2).astype(np.float32)
    metal = np.minimum(metal, eye)
    cast = seats.trimesh_to_manifold(_without_pinholes(skin(metal, g.lo, g.step))) + toe_wires()

    parts = frame.Parts()
    parts.metal = [one_body(seats.manifold_to_trimesh(cast))]

    clear = toe_wires(grow=.08)
    others = np.minimum.reduce([legs, eye, slab])
    along = np.maximum(cell_ends, stripe)
    perch_cut = cell(raw, along, others, .12)
    perch_fill = cell(raw, along, others, -FILL_UNDER)
    parts.cuts.append(cells_mesh(g, perch_cut, clear))
    parts.fills.append(('enamel_blue', cells_mesh(g, perch_fill, clear)))

    covered = np.minimum.reduce([mount_shadow(g) - .28, near_tail(g, legs) - .15,
                                 near_tail(g, rod) - .15, near_tail(g, eye) - .15])
    for name, cut_field, fill_field in tail_cells(g, slab, flat, covered):
        parts.cuts.append(cells_mesh(g, cut_field, clear))
        parts.fills.append((name, cells_mesh(g, fill_field, clear)))

    parts.findings, shaft = drop_findings()
    parts.fills.append(('pearl', pearl(shaft)))
    return parts
