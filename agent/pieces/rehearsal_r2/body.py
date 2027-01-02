"""The parrot's body: gold mount, neck collar, the two baroque pearls, the eyes and the chain rings.

The feathers' enamel cells are cut later, on the finished casting (feathers.py). All outlines are shown px (frame.py).
"""
from __future__ import annotations

import numpy as np
import trimesh
from matplotlib.path import Path as Outline
from shapely.geometry import Polygon
from scipy.spatial import cKDTree
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, map_coordinates

from bench import forms
from bench.solids import only_body
from bench.wires import skin
from frame import RING_Z, Parts, length, mm

STEP = 0.05                 # mm, the grid of the distance fields (0.06 leaves the round rim and rings over the 5 degree detail bar)
GRID = 0.03                 # mm, the grid of an outline's flat distance
SEAT_GAP = 0.06             # mm between a pearl and its seat (adhesive)
LIP_GAP = 0.03              # and at the upright wall of the big pearl's bed, where the gap is seen as a black line
ROUND = 144                 # segments of a turned part: 48 left 7.5 degree facets, over the detail bar

GOLD_OUTLINE = [(778, 1150), (870, 1140), (935, 1155), (975, 1205), (1010, 1240), (1032, 1275), (1022, 1305),
                (1010, 1385), (968, 1470), (924, 1532), (896, 1590), (855, 1616), (775, 1620), (712, 1608), (686, 1585), (671, 1530), (664, 1480),
                (634, 1390), (625, 1300), (608, 1245), (636, 1190), (700, 1160)]
PEARL_OUTLINE = [(704, 1200), (765, 1187), (829, 1188), (893, 1200), (956, 1237), (983, 1262), (1001, 1303),
                 (1002, 1362), (981, 1415), (949, 1462), (905, 1509), (861, 1548), (814, 1567), (770, 1564),
                 (728, 1538), (691, 1495), (659, 1431), (646, 1374), (643, 1309), (648, 1262), (670, 1225)]
NECK_OUTLINE = [(780, 1026), (796, 1004), (850, 1010), (914, 1028), (932, 1052), (940, 1090), (956, 1140), (978, 1195), (950, 1208), (890, 1188),
                (840, 1184), (780, 1190), (722, 1212), (706, 1190), (738, 1145), (764, 1095)]
HEAD_CENTRE, HEAD_HALF_PX = (862, 976), (88, 74)        # head pearl: half width, half height
HEAD_HALF_Z, HEAD_Z = 3.0, 0.6
HEAD_POWER = 2.12                                       # fuller at its shoulders than an ellipsoid
# the pearl's own growths, read on a 4x zoom: a round boss with a step round it, and the small ball that makes the beak
BOSS = ((863, 970, 2.95), (1.95, 1.95, 1.5))             # (u, v, z mm), half sizes mm
BEAK = ((852, 998, 4.0), (1.18, 0.98, 1.05))
GROWN = (0.55, 0.26)                                    # mm over which boss and beak run into the pearl: one grown form
CHIN = [(853, 1030, 3.1, 0.60), (855, 1045, 3.6, 0.42), (857, 1064, 3.8, 0.16)]     # the small V of the collar's lip under the beak
EYES_PX = [(786, 976, 5.0, 0.1, 1.0), (933, 1010, 18.0, 0.5, 1.2)]  # how far each leans, degrees, is turned to the viewer where it is let in, and is broader
EYE_HALF, EYE_WALL, EYE_LIP = (0.58, 1.00), 0.27, 0.12                  # an almond, seen half from the side
EYE_ROUND = 1.15                                         # how full its lower end is (1: an oval)
PUPIL = 0.17, 0.42, 0.03                                # half width, half height, how far to the outer side
EYE_TIP = 0.13                                          # the almond's two ends are no sharper than this radius
EYE_SINK, EYE_PROUD = 0.45, 0.02                        # mm the cup is let in, and how far its rim follows over the pearl's skin
EYE_DEEP, EYE_GRID = 0.33, 0.02                         # the cell's depth under the face everywhere, and the grid it is drawn on
EYE_PIN = (-0.45, -1.10, 0.4)                           # the pin's root, end and radius, along the eye's own axis
RINGS_PX = [(632, 1223), (1027, 1263)]
RING_OUTER, RING_WIRE = 3.3, 0.7                        # as heavy as in the photo
THIGHS = [((715, 1560, 0.5), (1.45, 2.1, 1.7)), ((859, 1560, 0.5), (1.8, 2.1, 1.7))]        # feathered, the legs come out below
RIM_WIRE, RIM_OUT, RIM_Z = 0.7, 0.25, 0.45             # the gold line round the big pearl: how far outside its edge
PEG = 1.2                                               # cast peg that carries a drilled pearl (round, mm)


def _unit(a) -> np.ndarray:
    return np.asarray(a, float) / np.linalg.norm(a)


def outline_mm(px: list) -> np.ndarray:
    """A clicked outline as a smooth closed curve in mm."""
    p = np.array([mm(u, v)[:2] for u, v in px])
    loop = np.vstack([p, p[:1]])
    at = np.r_[0, np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))]
    s = np.linspace(0, at[-1], 400, endpoint=False)
    dense = np.stack([np.interp(s, at, loop[:, k]) for k in (0, 1)], 1)
    return gaussian_filter1d(dense, 5, axis=0, mode='wrap')


class Pillow:
    """A domed slab over a flat outline: faces at z_front / z_back inside, rounding over `roll` mm to z_mid at the edge."""

    def __init__(self, px: list, z_back: float, z_mid: float, z_front: float, roll: float, grow: float = 0.0,
                 edge: float = 0.25):
        self.edge = edge
        curve = outline_mm(px)
        self.z = (z_back, z_mid, z_front)
        self.roll, self.grow = roll, grow
        self.lo = curve.min(0) - 1.0
        n = np.ceil((curve.max(0) + 1.0 - self.lo) / GRID).astype(int) + 1
        x, y = (self.lo[k] + np.arange(n[k]) * GRID for k in (0, 1))
        cells = np.stack(np.meshgrid(x, y, indexing='ij'), -1).reshape(-1, 2)
        inside = Outline(curve).contains_points(cells).reshape(n)
        flat = np.where(inside, 0.5 - distance_transform_edt(inside), distance_transform_edt(~inside) - 0.5) * GRID
        self.flat = gaussian_filter(flat, 2)                # the grid's own steps showed as terraces on the pearl
        self.box = np.array([[*(curve.min(0) - grow), z_back - grow], [*(curve.max(0) + grow), z_front + grow]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        d = map_coordinates(self.flat, ((p[:, :2] - self.lo) / GRID).T, order=1, mode='nearest') - self.grow
        back, mid, front = self.z
        across = np.maximum(d + self.roll, 0)
        out = d
        for side, height in ((1, front - mid), (-1, mid - back)):      # a quarter ellipse over a short upright edge
            up = side * (p[:, 2] - mid) - self.edge * height - self.grow
            tall = (1 - self.edge) * height
            near = np.hypot(across / self.roll, np.maximum(up, 0) / tall)
            steep = np.hypot(across / self.roll ** 2, np.maximum(up, 0) / tall ** 2)
            # true to first order: a height over the dome instead changed too fast for the grid and left dents at the edge
            dome = np.where(up > 0, near * (near - 1) / np.maximum(steep, 1e-9), d)
            out = np.maximum(out, dome)
        return out


class Neck:
    """The feathered collar: an oval at every height, drawn in towards the head, between the two outlines the photo shows.
    Its lower lip over the big pearl follows NECK_OUTLINE; the top is cut by collar.above()."""
    LEFT = [(1000, 786), (1026, 780), (1095, 764), (1145, 738), (1190, 706), (1240, 690)]               # photo row, outline (shown px)
    RIGHT = [(1000, 922), (1026, 926), (1052, 932), (1090, 940), (1140, 956), (1195, 978), (1240, 990)]
    DEEP = [(1000, -2.3, 3.55), (1030, -2.4, 3.70), (1100, -2.75, 4.05), (1190, -3.3, 4.6), (1240, -3.5, 4.7)]     # row, back and front z mm
    LIP = [(690, 1216), (722, 1212), (780, 1190), (840, 1184), (890, 1188), (950, 1208), (990, 1216)]  # (u, row)
    POWER, ROLL = 2.3, 0.7

    def __init__(self):
        rows = np.linspace(1000, 1240, 121)
        smooth = lambda k, q: gaussian_filter1d(np.interp(rows, *np.array(q, float).T[[0, k]]), 5, mode='nearest')
        left, right = (np.array([mm(u, v)[0] for u, v in zip(smooth(1, q), rows)]) for q in (self.LEFT, self.RIGHT))
        back, front = smooth(1, self.DEEP), smooth(2, self.DEEP)
        y = np.array([mm(0, v)[1] for v in rows])
        self.rows = [y[::-1], *(c[::-1] for c in ((left + right) / 2, (right - left) / 2, (front + back) / 2, (front - back) / 2))]
        lip = np.array([mm(u, v)[:2] for u, v in self.LIP])
        x = np.linspace(lip[0, 0], lip[-1, 0], 200)
        self.lip = x, gaussian_filter1d(np.interp(x, *lip.T), 6, mode='nearest')
        self.box = np.array([[left.min(), self.lip[1].min(), back.min()], [right.max(), y.max(), front.max()]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        y, *columns = self.rows
        cx, a, cz, b = (np.interp(p[:, 1], y, c) for c in columns)
        x, z, n = np.abs(p[:, 0] - cx), np.abs(p[:, 2] - cz), self.POWER
        r = ((x / a) ** n + (z / b) ** n) ** (1 / n)
        slope = np.hypot((x / a) ** (n - 1) / a, (z / b) ** (n - 1) / b) / np.maximum(r, 1e-6) ** (n - 1)
        round_ = np.where(r > 0.3, (r - 1) / np.maximum(slope, 1e-6), -0.7 * np.minimum(a, b))
        flat = np.maximum(np.interp(p[:, 0], *self.lip) - p[:, 1], p[:, 1] - y[-1])
        u, v = round_ + self.ROLL, flat + self.ROLL
        return np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0) - self.ROLL


class BellyPearl(Pillow):
    """The big pearl: behind a pillow, in front one dome from its edge to its crown, which lies left of the middle, as the photo's
    shading has it. Its bed is what it sweeps on the way in, so the dome does not change how it sits.
    As a seat (grow == SEAT_GAP) its upright wall keeps only LIP_GAP: the gold is seen to lie on the pearl."""
    CROWN, TOP, EDGE, BULGE = (812, 1318), 5.1, 0.95, 0.55          # place (shown px), its height, where the dome begins (z mm), 0.5: an ellipse

    def __init__(self, grow: float = 0.0):
        super().__init__(PEARL_OUTLINE, -3.1, 0.6, self.TOP, roll=4.5, grow=grow)
        self.lip = LIP_GAP if grow == SEAT_GAP else grow
        line = _dense(outline_mm(PEARL_OUTLINE))
        crown = mm(*self.CROWN)[:2]
        n = self.flat.shape
        at = self.lo + np.stack(np.meshgrid(*(np.arange(k) * GRID for k in n), indexing='ij'), -1) - crown
        way, far = np.arctan2(*(line - crown).T[::-1]), np.linalg.norm(line - crown, axis=1)
        order = np.argsort(way)
        edge = np.interp(np.arctan2(at[..., 1], at[..., 0]), way[order], far[order], period=2 * np.pi)
        high = gaussian_filter(1 - (np.hypot(at[..., 0], at[..., 1]) / edge) ** 2, 2)
        self.high, self.slope = high, np.hypot(*np.gradient(high, GRID))

    def distance(self, p: np.ndarray) -> np.ndarray:
        cell = ((p[:, :2] - self.lo) / GRID).T
        flat, high, slope = (map_coordinates(q, cell, order=1, mode='nearest') for q in (self.flat, self.high, self.slope))
        back, mid, _ = self.z
        fall = (mid - back) * self.edge                             # so far down the wall behind is upright
        out = flat - np.where(p[:, 2] > mid - fall, self.lip, self.grow)
        across, down = np.maximum(flat - self.grow + self.roll, 0), mid - p[:, 2] - fall - self.grow
        tall = (1 - self.edge) * (mid - back)
        near = np.hypot(across / self.roll, np.maximum(down, 0) / tall)
        steep = np.hypot(across / self.roll ** 2, np.maximum(down, 0) / tall ** 2)
        out = np.maximum(out, np.where(down > 0, near * (near - 1) / np.maximum(steep, 1e-9), out))
        out = np.maximum(out, flat - self.lip)                      # nowhere wider: the wall is as wide as the widest place that passes it
        up = np.maximum(p[:, 2] - self.EDGE, 0) / (self.TOP - self.EDGE)
        rate = np.hypot(up ** (1 / self.BULGE - 1) / self.BULGE / (self.TOP - self.EDGE), slope)
        dome = (up ** (1 / self.BULGE) - high) / np.maximum(rate, 0.1) - self.lip
        return np.where(p[:, 2] > self.EDGE, np.maximum(dome, out), out)


def body_pearl(grow: float = 0.0) -> BellyPearl:
    return BellyPearl(grow)


def _head_work(grow: float = 0.0) -> list:
    head = forms.Ball(tuple(mm(*HEAD_CENTRE, HEAD_Z)),
                      (length(HEAD_HALF_PX[0]) + grow, length(HEAD_HALF_PX[1]) + grow, HEAD_HALF_Z + grow),
                      power=HEAD_POWER)
    boss, beak = (forms.Ball(tuple(mm(*at)), tuple(h + grow for h in half)) for at, half in (BOSS, BEAK))
    return [forms.Stroke(head), forms.Stroke(boss, blend=GROWN[0]), forms.Stroke(beak, blend=GROWN[1])]


def _rod(a, b, d: float) -> forms.Stroke:
    a, b = np.asarray(a, float), np.asarray(b, float)
    side = (1, 0, 0) if abs(b[2] - a[2]) > abs(b[0] - a[0]) else (0, 0, 1)      # never along the rod
    return forms.Stroke(forms.Limb([tuple(a), tuple((a + b) / 2), tuple(b)], d / 2, side=side))


def _ring(centre: np.ndarray) -> list:
    """A cast loop in the XY plane, with a short neck into the body."""
    r = (RING_OUTER - RING_WIRE) / 2
    turn = np.linspace(0, 2 * np.pi, 25)
    points = [tuple(centre + [r * np.cos(a), r * np.sin(a), 0]) for a in turn]
    inward = np.array([1.0 if centre[0] < mm(850, 0)[0] else -1.0, 0.0, 0.0])
    loop = forms.Limb(points, RING_WIRE / 2, side=(0, 0, 1))
    return [forms.Stroke(loop, blend=0.05), _rod(centre + inward * r, centre + inward * (r + 1.0) - [0, 0, 0.3], 1.1)]


def floored(metal: trimesh.Trimesh, enamel: list, edge) -> tuple[trimesh.Trimesh, list]:
    """No cell of the collar comes nearer to the head pearl's bed than its gold floor: what lies deeper is gold again. The
    back's feathers also fell on the bed's own wall, where the pearl hides them: those cells are not cut at all, nor
    are the back's cells within a wall of `edge`, what is cut off over the collar's upper edge."""
    near, more = (bed('head', 0.05, SEAT_GAP + CELL_FLOOR + over) for over in (0, 0.002))
    lip, lips = (bed('body', 0.05, CELL_CLEAR + CELL_FLOOR + over).trim_by_plane((0, 1, 0), -1.0) for over in (0, 0.002))       # the collar's tips over the big pearl
    near, more = near + lip, more + lips
    solid, out = _as_manifold(metal), []
    for name, mesh in enamel:
        cell = _as_manifold(mesh)
        deep = cell ^ near
        behind = np.array(cell.bounding_box()).reshape(2, 3).mean(0)[2] < 0
        if deep.volume() > 1e-4 or (behind and cell.min_gap(edge, 1.0) < CELL_FLOOR):
            left = cell - near
            if left.volume() < CELL_LEFT * cell.volume() or behind:
                middle = np.array(cell.bounding_box()).reshape(2, 3).mean(0)
                solid = solid + cell + cell.translate(-middle).scale([1.03] * 3).translate(middle)
                continue
            solid, cell = solid + (cell ^ more), left
        out.append((name, _as_mesh(cell)))
    return _as_mesh(solid), out


def mount_work(cut: bool = True) -> list:
    """The one gold form of the body, before any enamel cell. cut: with the rooms of its two pearls."""
    gold = forms.Stroke(Pillow(GOLD_OUTLINE, -4.6, -0.9, 1.5, roll=3.5, edge=0.12))
    seat = forms.Stroke(body_pearl(-0.05), 'cut', 0.05)           # a hair too small: seat_pearls cuts the lip last and sharp, close to the pearl
    neck = forms.Stroke(Neck(), blend=0.3)
    # the seat cut leaves the mount's right edge a horn that tapers to nothing: a bead wire carries it
    # without it the straight bed leaves the domed gold a lip that runs out to nothing
    round_ = np.array(Polygon(outline_mm(PEARL_OUTLINE)).buffer(RIM_OUT).exterior.coords)[:-1][::8]
    round_ = np.vstack([round_, round_[:1]])
    rim = forms.Stroke(forms.Limb(np.c_[round_, np.full(len(round_), RIM_Z)], RIM_WIRE / 2, side=(0, 0, 1)), blend=0.2)
    chin = forms.Limb([tuple(mm(u, v, z)) for u, v, z, _ in CHIN], [r for *_, r in CHIN], side=(1, 0, 0))
    thighs = [forms.Stroke(forms.Ball(tuple(mm(*at)), half), blend=0.3) for at, half in THIGHS]
    work = [gold, neck, *thighs, forms.Stroke(chin, blend=0.2), seat, rim]
    work.append(forms.Stroke(forms.Shape(tuple_distance(_head_work(SEAT_GAP)), forms.bounds(_head_work(SEAT_GAP))), 'cut', 0.05))
    for u, v in RINGS_PX:
        work.extend(_ring(mm(u, v, RING_Z)))
    return work if cut else [gold, neck, *thighs]


def tuple_distance(work: list):
    return lambda p: forms.distance(work, p)


def _as_manifold(mesh: trimesh.Trimesh):
    import seats
    return seats.trimesh_to_manifold(mesh)


def _as_mesh(solid) -> trimesh.Trimesh:
    import seats
    return seats.manifold_to_trimesh(solid)


# each pearl's way out of its bed (unit vector) and how far it is followed: a bought pearl is never cut to fit, so the
# metal keeps clear of the whole way; only the peg, which runs the same way, stands in the pearl's drilling
WAYS = {'body': (_unit((0.0, 0.0, 1.0)), 9.0), 'head': (_unit((0.0, 1.0, 0.0)), 4.0)}      # straight out costs the least gold
PEGS = {'body': (mm(822, 1360, 0.5), 4.1), 'head': (mm(866, 975, 0.6), length(100) + 0.4)}      # tip, length
DRILL_GAP = 0.05


def _pearl_work(name: str, grow: float = 0.0) -> list:
    return [forms.Stroke(body_pearl(grow))] if name == 'body' else _head_work(grow)


def peg(name: str, grow: float = 0.0):
    tip, long = PEGS[name]
    d = WAYS[name][0]
    return _as_manifold(forms.mesh([_rod(tip + d * grow, tip - d * long, PEG + 2 * grow)], 0.05))


def bed(name: str, step: float = 0.07, gap: float = SEAT_GAP):
    """What a pearl sweeps on its way in, with the adhesive's gap: its field on a grid that lies along the way, where
    the least value met so far along that axis is the field of the sweep."""
    from bench.wires import skin
    d, far = WAYS[name]
    a = _unit(np.cross(d, (1.0, 0.0, 0.0)))
    turn = np.array([np.cross(a, d), a, d])                 # rows: the grid's axes
    work = _pearl_work(name, gap)
    box = forms.bounds(work)
    corners = np.array([[box[i][0], box[j][1], box[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]) @ turn.T
    lo, hi = corners.min(0) - 4 * step, corners.max(0) + 4 * step + [0, 0, far]
    x, y, z = (np.arange(p, q + step, step) for p, q in zip(lo, hi))
    flat = np.stack(np.meshgrid(x, y, indexing='ij'), -1).reshape(-1, 2)
    out = np.full((len(x), len(y), len(z)), 1.0, np.float32)
    least = np.full(len(flat), 1.0)
    for k, c in enumerate(z[:-3]):
        least = np.minimum(least, forms.distance(work, np.c_[flat, np.full(len(flat), c)] @ turn))
        out[..., k] = least.reshape(len(x), len(y))
    out[..., -3:] = step
    swept = skin(gaussian_filter(out, 0.7), lo, step)
    swept.vertices = swept.vertices @ turn
    return _as_manifold(swept)


def seat_pearls(metal: trimesh.Trimesh) -> trimesh.Trimesh:
    """The casting with both beds cut last, after legs, rings and feathers, and the two pegs standing in them."""
    solid = _as_manifold(metal)
    for name in WAYS:
        solid = solid - bed(name) + peg(name)
    return _as_mesh(max(solid.decompose(), key=lambda m: m.volume()))


def pearls(metal: trimesh.Trimesh, sockets=()) -> list:
    """(material, mesh) of the two pearls, whole but for the drillings of their pegs and of the eyes' pins."""
    out = []
    for name in WAYS:
        pearl = _as_manifold(forms.mesh(_pearl_work(name), STEP)) - peg(name, DRILL_GAP)
        for mesh in sockets if name == 'head' else ():      # the eyes are let into it
            pearl = pearl - _as_manifold(mesh)
        whole = pearl.decompose()
        cut = (pearl ^ _as_manifold(metal)).volume()
        if len(whole) != 1 or cut > 1e-3:
            raise ValueError(f'the {name} pearl is in {len(whole)} pieces and {cut:.3f} mm3 of it stands in the metal')
        out.append(('pearl', _as_mesh(pearl)))
    return out


LIGHT_WALL, LIGHT_WALL_Z = 0.4, -1.2                    # round the front of the bed, down to where it curves in: the pearl's shelf
LIGHT_TOOL = 0.3                                        # smallest inner radius of the light hollow
LIGHT_SHELL, CORE_SHELL, LIGHT_TOP_V = 1.05, 1.5, 1095  # what stays round the hollow, light and standard (solid, the neck was a 5 mm lump
#                                                         of gold with up to 23 hot spots: it shrinks porous); under the head's floor
# the ways from the neck's hollow into the pearl's bed, side by side, mm wide: an oval that ends 1.05 in front of the middle,
# for further forward it shows past the pearl (bench.shown_loss)
THROAT = [((u, 1150, 0.25), (u, 1215, 0.25), 1.6) for u in (825, 850, 875)]


def _no_slits(room, r: float, step: float = 0.06):
    """The part of a hollow that a ball of radius r reaches, its corners round: no slit is left for the investment."""
    import shapely
    from bench.wires import skin
    from scipy.ndimage import distance_transform_edt
    box = np.array(room.bounding_box()).reshape(2, 3)
    lo = box[0] - 4 * step
    x, y, z = (np.arange(p, q + 4 * step, step) for p, q in zip(lo, box[1]))
    X, Y = np.meshgrid(x, y, indexing='ij')
    air = np.zeros((len(x), len(y), len(z)), bool)
    for k, c in enumerate(z):
        rings = [shapely.Polygon(q) for q in room.slice(float(c)).to_polygons()]
        for ring in rings:                                  # even and odd: a ring in a ring is a hole
            shapely.prepare(ring)
            air[..., k] ^= shapely.contains_xy(ring, X, Y)
    air[..., 1:-1] |= air[..., :-2] & air[..., 2:]           # a slice that meets the mesh in an edge reads short: it left a fin of one layer, 0.04 mm
    reached = distance_transform_edt(air) * step > r
    field = (distance_transform_edt(~reached) - distance_transform_edt(reached)) * step - r
    return _as_manifold(skin(gaussian_filter(field, 1.2), lo, step))


def hollow(metal: trimesh.Trimesh, shell: float = LIGHT_SHELL) -> trimesh.Trimesh:
    """The neck and shoulders emptied from the big pearl's bed, which stays wide open for the
    investment and is closed by the pearl. Nothing that shows is changed."""
    work = mount_work(cut=False)
    top = mm(0, LIGHT_TOP_V)[1]
    inside = forms.Shape(lambda p: np.maximum(forms.distance(work, p) + shell, p[:, 1] - top), forms.bounds(work))
    # beside the front of the bed a wall stays, not the lip of 0.14 mm that hung there: hollow and bed meet behind it
    wall = bed('body', 0.1, SEAT_GAP + LIGHT_WALL).trim_by_plane((0, 0, 1), LIGHT_WALL_Z)
    room = (_as_manifold(forms.mesh([forms.Stroke(inside)], STEP)) - wall) + _as_manifold(forms.mesh([_rod(mm(*a), mm(*b), wide) for a, b, wide in THROAT], STEP))
    room = _no_slits(room, LIGHT_TOOL)
    open_to = bed('body')
    solid = _as_manifold(metal)
    for part in room.decompose():
        if part.volume() > 1.0 and (part ^ open_to).volume() > 0.5:
            solid = solid - part
    return _as_mesh(max((solid + peg('body')).decompose(), key=lambda m: m.volume()))


def _dense(line: np.ndarray, step: float = 0.005) -> np.ndarray:
    """Points along a closed line."""
    ends = np.roll(line, -1, 0)
    return np.vstack([a + np.linspace(0, 1, max(int(np.linalg.norm(b - a) / step), 1), endpoint=False)[:, None] * (b - a) for a, b in zip(line, ends)])


def eye_places() -> list:
    """The frame of each eye, 3 x 4: across, up, outward, and its place on the head pearl."""
    out = []
    head = mm(*HEAD_CENTRE, HEAD_Z)
    half = np.array([length(HEAD_HALF_PX[0]), length(HEAD_HALF_PX[1]), HEAD_HALF_Z])
    for u, v, lean, turn, _ in EYES_PX:
        flat = np.abs((mm(u, v)[:2] - head[:2]) / half[:2])
        z = head[2] + half[2] * max(1 - (flat ** HEAD_POWER).sum(), 0.04) ** (1 / HEAD_POWER)
        at = np.array([*mm(u, v)[:2], z])
        far = (at - head) / half
        normal = _unit(_unit(np.sign(far) * np.abs(far) ** (HEAD_POWER - 1) / half) + [0, 0, turn])
        at = at - EYE_SINK * normal                         # let into the pearl: only the rim shows
        a = np.radians(lean)
        up = np.array([-np.sin(a), np.cos(a), 0.0])
        up = _unit(up - (up @ normal) * normal)
        out.append(np.column_stack([np.cross(up, normal), up, normal, at]).tolist())
    return out


def eye_parts() -> Parts:
    """Each eye: a small cast almond with a pin, let into the head pearl to its rim; red enamel, a black pupil."""
    import manifold3d as m3d

    out = Parts()
    over = lambda mm_: _as_manifold(forms.mesh(_head_work(mm_), STEP))
    rim, glass = over(EYE_PROUD), over(EYE_PROUD - 0.02)                   # the eye's face follows the pearl's own curve
    root, end, r = EYE_PIN
    for (u, v, *_, broad), place in zip(EYES_PX, eye_places()):
        def up(plan, z0: float, z1: float):
            return plan.extrude(z1 - z0).translate([0, 0, z0])

        def oval(half, bulge: float = 1.9):
            """An upright almond: two arcs that meet in a blunt point above, round below as in the photo (bulge 1: an oval)."""
            t = np.linspace(0, 2 * np.pi, ROUND, endpoint=False)
            bulge = np.where(np.sin(t) < 0, min(bulge, EYE_ROUND), bulge)
            return m3d.CrossSection([np.c_[half[0] * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** bulge, half[1] * np.sin(t)]])

        def fair(plan):
            return plan.offset(-EYE_TIP, m3d.JoinType.Miter).offset(EYE_TIP, m3d.JoinType.Round, circular_segments=48)

        lay = lambda solid: solid.transform(place)
        whole = fair(oval((EYE_HALF[0] * broad, EYE_HALF[1])))
        line = np.array(max(whole.to_polygons(), key=len))

        def room(less: float, deep: float):
            """The cell in its place: as deep under the face everywhere, its wall square to the almond's outline. Just under the
            face it opens at 45 degrees: a bevel, so only a line of gold shows and no wall is thin."""
            x, y, z = (np.arange(a, b, EYE_GRID) for a, b in zip((*line.min(0), -0.4), (*line.max(0), 1.2)))
            at = np.stack(np.meshgrid(x, y, z, indexing='ij'), -1)
            under = -forms.distance(_head_work(EYE_PROUD), (at.reshape(-1, 3) @ np.array(place)[:, :3].T + np.array(place)[:, 3])).reshape(at.shape[:3])
            flat = np.stack(np.meshgrid(x, y, indexing='ij'), -1).reshape(-1, 2)
            inside = Outline(line).contains_points(flat).reshape(len(x), len(y))
            wall = np.where(inside, cKDTree(_dense(line)).query(flat)[0].reshape(len(x), len(y)), 0.0)[..., None]
            opened = np.clip(EYE_WALL - EYE_LIP - np.maximum(under, 0), 0, None)
            field = np.maximum.reduce([EYE_WALL + less - opened - wall, under - deep + less, -0.3 - under])
            return lay(_as_manifold(skin(np.pad(field, 1, constant_values=1.0), np.array([x[0], y[0], z[0]]) - EYE_GRID, EYE_GRID)))
        cup = (lay(up(whole, root, 1.2)) - room(0.0, EYE_DEEP)) ^ rim
        cup = cup + lay(m3d.Manifold.cylinder(root - end + 0.05, r, r, ROUND).translate([0, 0, end]))
        black = lay(up(oval((PUPIL[0] * broad, PUPIL[1]), 1.0), -0.4, 1.2).translate([np.sign(u - HEAD_CENTRE[0]) * PUPIL[2] * broad, 0, 0])) ^ rim
        cup = only_body(cup, 'eye cup')
        bed = room(0.002, EYE_DEEP) ^ glass
        red = m3d.Manifold.compose([q for q in (bed - cup - black).decompose() if q.volume() > 0.005])
        pupil = max((black - cup).decompose(), key=lambda q: q.volume())
        socket = up(whole.offset(0.03, m3d.JoinType.Round, circular_segments=48), root - 0.03, 2.5) + m3d.Manifold.cylinder(root - end + 0.05, r + 0.03, r + 0.03, ROUND).translate([0, 0, end - 0.05])
        out.cuts.append(_as_mesh(lay(socket)))
        out.metal.append(_as_mesh(cup))
        out.fills += [('enamel_red', _as_mesh(red)), ('enamel_black', _as_mesh(pupil))]
    return out


def chain_room(links: list):
    """What is milled off the shoulders so that the chains' last links swing free; the rings themselves stay whole."""
    import manifold3d as m3d

    rings = [_as_manifold(forms.mesh(_ring(mm(*at, RING_Z))[:1], STEP)) for at in RINGS_PX]
    return m3d.Manifold.batch_boolean(links, m3d.OpType.Add) - m3d.Manifold.batch_boolean(rings, m3d.OpType.Add)


def mount() -> tuple[trimesh.Trimesh, object]:
    """(the gold body as one mesh, its distance-field form for the enamel cells' floors)."""
    work = mount_work()
    return forms.solid(work, STEP), work


FINS = [(5.55, -13.52, -0.18, 0.40), (1.60, -17.10, 0.49, 0.35), (6.65, -0.85, -2.79, 0.38)]      # a leaf's edge stood here as a film of 0.1 to 0.2 mm
CREASE, CREASE_R = (1.25, -16.52, 0.81), 0.7           # between belly and leg: a cell there left a film of 0.017 mm behind it
CELL_FLOOR, CELL_LEFT = 0.27, 0.6                       # gold under a cell over the head pearl, and the least share of a cell that may be left
RING_BARE = 0.45                                        # mm round a ring's wire where no feather grows
CELL_CLEAR = 0.26                                       # from a pearl to the first cell: a wall of 0.20 mm beside its bed


def cell_spares() -> list:
    """Where the skin stays as it is: round the pearl's bed, where a cell's wall would be a web, and in the openings of
    the two chain rings, where a feather once grew across the chain's way, and in the crease beside the leg."""
    import manifold3d as m3d

    hole = m3d.Manifold.cylinder(1.9, RING_OUTER / 2 - RING_WIRE, circular_segments=ROUND, center=True)
    crease = m3d.Manifold.sphere(CREASE_R, ROUND).translate(CREASE)
    rings = []                                          # the rings themselves stay plain wire, as in the photo; the wall behind them is chased
    wire = m3d.CrossSection.circle(RING_WIRE / 2 + RING_BARE, ROUND).translate([(RING_OUTER - RING_WIRE) / 2, 0]).revolve(ROUND)
    for at in RINGS_PX:
        x, y, z = mm(*at, RING_Z).tolist()
        out = 1.0 if at[0] > HEAD_CENTRE[0] else -1.0
        rings.append(wire.translate([x, y, z]).trim_by_plane((out, 0, 0), out * x - 0.1))
    fins = [m3d.Manifold.sphere(r, ROUND).translate(at) for *at, r in FINS]
    return [bed('body', 0.1, CELL_CLEAR), crease, *fins, *rings, *(hole.translate(mm(*at, RING_Z).tolist()) for at in RINGS_PX)]
