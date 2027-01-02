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
from scipy.ndimage import map_coordinates

import seats
from bench import forms
from bench.forms import Limb
from bench.links import MIN_FLOOR_MM, tapered_wire
from bench.solids import joined
from bench.wires import _without_pinholes, blend, one_body, skin

import body
import frame
from frame import PX_PER_MM, mm

STEP = 0.05
CELL_DEPTH = 0.32                       # champleve cell
FILL_UNDER = 0.02                       # enamel is stoned just under the gold

# ---- perch: middle line and size read on the photo (dia. about 3.3 mm), z = +1 by order
PERCH_Z, PERCH_R = 1.0, 1.65
PERCH_LINE = [(505, 1716), (530, 1727), (580, 1743), (650, 1753), (730, 1759), (850, 1770), (950, 1779),
              (1003, 1783), (1048, 1788)]
LEFT_END = ((537, 1722), (-.92, -.39, 0.0))         # oblique plane: (pixel on it, outward direction)
RIGHT_END = ((1001, 1783), (.72, .22, .66))         # the face that looks at the viewer
STRIPES, STRIPE_GOLD = 20, .285                     # as many as in the photo; the gold between two is a wall of one thickness down to the floor
STRIPE_BEVEL = .055                                 # only its crest is narrower: the cells open at 45 degrees just under the skin, so the blue is the broader of the two, as in the photo
STRIPE_W = 2 * np.pi * PERCH_R / STRIPES - STRIPE_GOLD  # the blue under the bevel
BORE_R, BORE_DEPTH = PERCH_R - .58, .45             # the open end: a wide mouth, rim 0.5 or more after rounding
END_ROUND = .8, .3                                  # the left end's long point is blunt in the photo
CELL_STOPS = .4, .6                               # stripe cells end this far inside the left and right end faces
TAIL_CLEAR, TOE_CLEAR = .24, .04                    # and this far (with 0.06 more) before the tail and the toes
SHORTEST_CELL = .6                                  # mm; a shorter one is left gold
HATCH_PITCH, HATCH_W, HATCH_DEPTH = .45, .2, .15

# ---- each foot is one hand, read on the photo: the leg runs into a broad palm, two thick toes grow out of it with a filled web
# between them down to the perch; each toe has a knuckle and a flattened claw that tapers to a blunt tip
LEGS = [[(714, 1510, .1, 1.0), (714, 1575, .7, .90), (711, 1618, 1.10, .78), (706, 1650, 1.40, .76), (697, 1680, 1.55, .82)],
        [(852, 1510, .1, 1.0), (845, 1578, .7, .98), (843, 1620, 1.10, .84), (843, 1655, 1.40, .80), (843, 1684, 1.55, .84)]]
# palm and web: (u, v, z, half height, half depth mm) from one toe's root to the other's
PALMS = [[(655, 1692, 1.55, .50, .62), (680, 1689, 1.72, .58, .62), (707, 1692, 1.55, .50, .62)],
         [(823, 1697, 1.55, .50, .62), (846, 1693, 1.72, .58, .62), (872, 1702, 1.55, .52, .62)]]
WEBS = [[(655, 1703, 1.30, .48, .72), (704, 1705, 1.30, .48, .70)], [(824, 1713, 1.30, .58, .70), (874, 1717, 1.30, .58, .70)]]
# toe, root to joint: (u, v, mm the middle stands off the perch's skin, half across, half deep); then the claw, joint to tip
TOES = [([(660, 1686, .30, .42, .48), (648, 1692, .42, .50, .54), (642, 1710, .30, .50, .54), (637, 1731, .26, .44, .48)],
         [(636, 1742, .24, .46, .42), (635, 1752, .18, .44, .38), (634, 1762, .12, .30, .28), (633, 1775, .06, .23, .20)]),
        ([(702, 1686, .30, .42, .48), (709, 1693, .42, .48, .54), (709, 1714, .30, .46, .54), (706, 1738, .26, .43, .48)],
         [(705, 1750, .24, .46, .42), (704, 1759, .18, .42, .38), (702, 1768, .12, .29, .28), (699, 1781, .06, .19, .20)]),
        ([(828, 1692, .30, .42, .48), (820, 1698, .42, .46, .54), (816, 1713, .30, .45, .54), (811, 1730, .26, .42, .48)],
         [(809, 1741, .24, .43, .42), (807, 1751, .18, .41, .38), (805, 1759, .12, .29, .28), (803, 1771, .06, .19, .20)]),
        ([(868, 1694, .30, .44, .48), (880, 1702, .42, .54, .54), (883, 1719, .30, .48, .54), (883, 1741, .26, .44, .48)],
         [(883, 1753, .24, .46, .42), (883, 1763, .18, .43, .38), (882, 1774, .12, .29, .28), (881, 1789, .06, .23, .20)])]
TOE_Z = 1.95, 2.22, 2.48, 0                          # no further back than this stands its middle: one straight slope from knuckle to joint
HIND_TOES = [(680, .22), (850, .22)]                  # hidden in the photo: u, and mm its middle stands off the perch's skin
HIND_TURN = [5, 35, 65, 90, 108]                     # degrees from the perch's crest to the back
HIND_HALF = [(.55, .50), (.50, .46), (.42, .40), (.33, .28), (.20, .18)]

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
LOOP_HALF, PIN_WIRE = .62, .25      # the pin's own long loop hangs in the eye, edge-on: half its width, the wire's radius
PEARL_U = 755
PEARL = [(1919, .0), (1921, 10), (1932, 21), (1950, 34), (1984, 58), (2018, 74), (2046, 79),
         (2068, 74), (2086, 58), (2097, 37), (2102, 17), (frame.BOTTOM_V, 0)]        # (v, half width px)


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


def toe_limb(rows, least=(0, 0, 0, 0)) -> Limb:
    """One toe or claw, a little flat in front, following the perch's skin."""
    points = [mm(u, v, max(perch_front(u, v) + off, z)) for (u, v, off, *_), z in zip(rows, least)]
    return Limb(points, [(a, b) for *_, a, b in rows], side=(1, 0, 0), power=2.4)


def hand_field(g: Grid, palm, web, toes, hind) -> np.ndarray:
    """Palm, web and toes melted together; the claws stand off their joints with a crisp step."""
    across = lambda rows: g.field(Limb([mm(u, v, z) for u, v, z, *_ in rows], [(a, b) for *_, a, b in rows], side=(0, 1, 0)))
    out = blend(across(palm), across(web), .55)
    out = blend(out, g.field(hind_toe(*hind)), .25)
    for toe, _ in toes:
        out = blend(out, g.field(toe_limb(toe, TOE_Z)), .14)
    for _, claw in toes:
        out = blend(out, g.field(toe_limb(claw)), .03)
    return out


def hind_toe(u: float, off: float) -> Limb:
    """Hidden in the photo: from the palm back over the top of the rod and down behind it, in one even bend."""
    us, vs = np.array(PERCH_LINE).T
    mid, turn = mm(u, np.interp(u, us, vs), PERCH_Z), np.radians(HIND_TURN)
    r = PERCH_R + np.linspace(off, .05, len(turn))
    return Limb(mid + np.c_[np.zeros(len(turn)), r * np.cos(turn), -r * np.sin(turn)], HIND_HALF, side=(1, 0, 0), power=2.4)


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


def perch_field(g: Grid) -> np.ndarray:
    """The solid rod with its two oblique ends."""
    rod = perch_line()
    raw = g.field(rod, pad=.6)
    planes = [((g.points - mm(*px, z=PERCH_Z)) @ unit(n).astype(np.float32)) for px, n in (LEFT_END, RIGHT_END)]
    body = raw                                              # rounded rims: the oblique cuts leave no knife edge
    for plane, r in zip(planes, END_ROUND):
        body = (-blend(-body, -plane, r)).astype(np.float32)
    return body


def settled(m: trimesh.Trimesh, field: np.ndarray, lo, step: float) -> trimesh.Trimesh:
    """The grid's skin with every point moved on to the form's true surface: a grid cuts a curve straight between its points,
    and that shows as a ripple in a polished leg. No point moves further than a tenth of a step."""
    from scipy.ndimage import spline_filter
    smooth = spline_filter(field.astype(np.float32), order=3, output=np.float32)
    read = lambda p: map_coordinates(smooth, ((p - lo) / step).T, order=3, mode='nearest', prefilter=False)
    v, e = m.vertices.view(np.ndarray).copy(), step / 2
    for _ in range(2):
        slope = np.stack([read(v + d) - read(v - d) for d in e * np.eye(3)], 1) / (2 * e)
        move = -(read(v) / np.maximum((slope ** 2).sum(1), .25))[:, None] * slope
        far = np.linalg.norm(move, axis=1, keepdims=True)
        v += move * np.minimum(1, .05 * step / np.maximum(far, 1e-12))
    return trimesh.Trimesh(v, m.faces, process=False)


def stripe_cells(g: Grid, keep_clear: np.ndarray, top: float) -> m3d.Manifold:
    """The perch's long enamel cells as exact solids, swept along its line: two flat walls, a floor, 45 degrees under the skin,
    and square ends before whatever stands on the perch. top: how far over the skin they reach."""
    line, pitch = perch_line()._line, 2 * np.pi / STRIPES
    c, side, across, s = line['c'], line['side'], line['across'], line['s']
    half = lambda r: (pitch * r - STRIPE_GOLD) / 2 + max(STRIPE_BEVEL - max(PERCH_R - r, 0), 0)
    floor, high = PERCH_R - CELL_DEPTH, PERCH_R + top
    heights = sorted({floor, PERCH_R - STRIPE_BEVEL, min(PERCH_R, high), high})
    flank = [(r, half(r) / r) for r in heights]
    arc = lambda r, a: [(r, x) for x in np.linspace(-a, a, 7)[1:-1]]
    outline = flank + arc(*flank[-1])[::-1] + [(r, -a) for r, a in flank[::-1]] + arc(*flank[0])
    out = []
    for k in range(STRIPES):
        free = np.full(len(c), np.inf)
        for a in k * pitch + np.linspace(-.5, .5, 5) * STRIPE_W / PERCH_R:
            at = c + PERCH_R * (np.cos(a) * side + np.sin(a) * across)
            free = np.minimum(free, map_coordinates(keep_clear, ((at - g.lo) / g.step).T, order=1, mode='nearest') - .06)
        turn = np.flatnonzero(np.diff(free > 0))
        ends = np.r_[s[0], [s[i] + (s[i + 1] - s[i]) * free[i] / (free[i] - free[i + 1]) for i in turn], s[-1]]
        for a, b in zip(ends, ends[1:]):
            if b - a < SHORTEST_CELL or np.interp((a + b) / 2, s, free) <= 0:
                continue
            flat = m3d.CrossSection([[(r * np.cos(k * pitch + x), r * np.sin(k * pitch + x)) for r, x in outline[::-1]]])

            def lay(p, a=a, b=b):
                at = a + (b - a) * p[:, 2]
                place = lambda q: np.stack([np.interp(at, s, q[:, j]) for j in range(3)], 1)
                return place(c) + p[:, :1] * place(side) + p[:, 1:2] * place(across)
            one = flat.extrude(1, int((b - a) / .25)).warp_batch(lay)
            for (px, n), stop in zip((LEFT_END, RIGHT_END), CELL_STOPS):
                n = unit(n)
                one = one.trim_by_plane((-n).tolist(), float(stop - n @ mm(*px, z=PERCH_Z)))
            out.append(one)
    if not out:
        raise ValueError('perch: no stripe leaves room for a cell')
    return m3d.Manifold.compose(out)


def bore() -> m3d.Manifold:
    """The open right end: a cut tube, a wide shallow hollow with a hatched floor. Exact solids: on the grid the hatching's
    sharp ribs came out as ragged slopes (17 degrees from facet to facet)."""
    px, n = RIGHT_END
    at, n = mm(*px, z=PERCH_Z), unit(n)
    (a, b), side = (np.array(mm(*q, PERCH_Z)) for q in PERCH_LINE[-3::2]), unit(np.cross(n, (.5, 1, 0)))
    tube = tapered_wire([a, b + (b - a)], 2 * BORE_R, floor=2 * BORE_R, step=.02)
    frame_ = np.column_stack([side, np.cross(n, side), n, at])              # x across the ribs, z out of the end face

    def slab(x, z) -> m3d.Manifold:
        return m3d.Manifold.cube([x[1] - x[0], 8.0, z[1] - z[0]]).translate([x[0], -4.0, z[0]])
    count = int(np.ceil(2.5 * BORE_R / HATCH_PITCH))
    grooves = [slab((k * HATCH_PITCH - HATCH_W / 2, k * HATCH_PITCH + HATCH_W / 2), (-BORE_DEPTH - HATCH_DEPTH, 0))
               for k in range(-count, count + 1)]
    room = m3d.Manifold.batch_boolean([slab((-4, 4), (-BORE_DEPTH, 4)), *grooves], m3d.OpType.Add)
    return seats.trimesh_to_manifold(tube) ^ room.transform(frame_.tolist())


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
    hands = [hand_field(g, *parts) for parts in zip(PALMS, WEBS, (TOES[:2], TOES[2:]), HIND_TOES)]
    return np.minimum.reduce([blend(g.field(leg(points)), hand, .35) for points, hand in zip(LEGS, hands)])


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


def cells_mesh(g: Grid, field, clear: m3d.Manifold, least: float = .02) -> trimesh.Trimesh:
    """The cells of a field, one body each, without those under `least` mm3."""
    pad = np.pad(field, 1, constant_values=1.0)
    whole = seats.trimesh_to_manifold(skin(pad, g.lo - g.step, g.step)) - clear
    keep = [seats.manifold_to_trimesh(b) for b in whole.decompose() if b.volume() > least]
    if not keep:
        raise ValueError('perch: an enamel cell field leaves no cell')
    return trimesh.util.concatenate(keep)


def drop_findings():
    """The pin: a long wire loop closed round the cast eye, seen edge-on in the photo, and its shaft into the pearl."""
    eye = mm(*EYE_AT, z=EYE_Z)
    top = eye[1] - EYE_R + EYE_WIRE + PIN_WIRE + .05                    # rests in the eye
    low = mm(0, PEARL[0][0] - 8)[1]
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    straight = (top - low) / 2 - LOOP_HALF                              # two bends and two straight sides
    z, y = LOOP_HALF * np.cos(a), LOOP_HALF * np.sin(a)
    points = np.c_[np.full(48, eye[0]), (top + low) / 2 + y + np.where(y >= 0, straight, -straight), EYE_Z + z]
    loop = tapered_wire(points, 2 * PIN_WIRE, floor=2 * PIN_WIRE, closed=True)
    shaft = tapered_wire([[eye[0], low, EYE_Z], [eye[0], mm(PEARL_U, 1985)[1], EYE_Z]], 2 * PIN_WIRE, floor=2 * PIN_WIRE)
    return [('pearl_pin', trimesh.boolean.union([loop, shaft], engine='manifold'))], shaft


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


LIGHT_BORE, LIGHT_LINE = .77, (610, 940)                 # radius mm; from u to u px
VENT_RIM = .46                                          # mm of plain gold round a vent
LIGHT_VENTS, VENT_UP = ((714, 754), (875, 910), .39), .21   # the vents: from u to u px, their radius; above the middle line, unseen from below


def vents(grow: float = 0.0) -> m3d.Manifold:
    """The light version's two slots through the back of the perch. grow: mm all round, the plain gold the stripes leave there
    in both weights: a slot through enamel would lay its edge bare."""
    us, vs = np.array(PERCH_LINE).T
    *ends, r = LIGHT_VENTS

    def rod(u: float) -> m3d.Manifold:
        x, y, _ = mm(u, np.interp(u, us, vs))
        return m3d.Manifold.cylinder(4.0, r + grow, r + grow, 144).translate([x, y + VENT_UP, PERCH_Z - 4.0])
    return joined([m3d.Manifold.batch_hull([rod(a), rod(b)]) for a, b in ends])


def light_bore() -> m3d.Manifold:
    """The light version's perch is a tube with closed ends (an open one showed from the side) and two long vents in its
    back, so that the investment stands on two feet and washes out."""
    us, vs = np.array(PERCH_LINE).T
    at = lambda u: mm(u, np.interp(u, us, vs), PERCH_Z)
    core = tapered_wire([at(q) for q in np.linspace(*LIGHT_LINE, 24)], 2 * LIGHT_BORE, floor=2 * LIGHT_BORE, step=.05)
    return seats.trimesh_to_manifold(core) + vents()


def build() -> frame.Parts:
    g = Grid(mm(488, 1875, -2.45), mm(1058, 1435, 3.8))
    rod = perch_field(g)
    legs, eye = legs_field(g), eye_field(g)
    slab, flat = tail_fields(g)

    # a fillet between perch and tail: two round forms that touch leave a crevice no investment fills
    metal = blend(blend(rod, slab, .25), legs, .08).astype(np.float32)
    metal = np.minimum(metal, eye)
    cast = seats.trimesh_to_manifold(settled(_without_pinholes(skin(metal, g.lo, g.step)), metal, g.lo, g.step)) - bore()

    parts = frame.Parts()
    parts.metal = [one_body(seats.manifold_to_trimesh(cast))]

    clear = vents(grow=VENT_RIM)
    others = np.minimum.reduce([legs - TOE_CLEAR, eye, slab - TAIL_CLEAR])
    least = SHORTEST_CELL * STRIPE_W * (CELL_DEPTH + .12)
    cells = seats.manifold_to_trimesh(m3d.Manifold.compose(
        [b for b in (stripe_cells(g, others, .12) - clear).decompose() if b.volume() > least]))
    parts.cuts.append(cells)
    blue = (stripe_cells(g, others, -FILL_UNDER) - clear) ^ seats.trimesh_to_manifold(cells)
    parts.fills.append(('enamel_blue', seats.manifold_to_trimesh(blue)))

    covered = np.minimum.reduce([mount_shadow(g) - .28, near_tail(g, legs) - .15,
                                 near_tail(g, rod) - .15, near_tail(g, eye) - .15])
    for name, cut_field, fill_field in tail_cells(g, slab, flat, covered):
        parts.cuts.append(cells_mesh(g, cut_field, clear))
        parts.fills.append((name, cells_mesh(g, fill_field, clear)))

    parts.findings, shaft = drop_findings()
    parts.fills.append(('pearl', pearl(shaft)))
    return parts
