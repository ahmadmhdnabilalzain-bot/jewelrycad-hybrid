"""The parrot's body: gold mount, neck collar, the two baroque pearls, the eyes and the chain rings.

The feathers' enamel cells are cut later, on the finished casting (feathers.py). All outlines are shown px (frame.py).
"""
from __future__ import annotations

import numpy as np
import trimesh
from matplotlib.path import Path as Outline
from scipy.ndimage import distance_transform_edt, gaussian_filter1d, map_coordinates

from bench import forms
from frame import Parts, length, mm

STEP = 0.06                 # mm, the grid of the distance fields (0.07 leaves facets over the 0.1 mm detail bar)
GRID = 0.03                 # mm, the grid of an outline's flat distance
SEAT_GAP = 0.06             # mm between a pearl and its seat (adhesive)
ROUND = 144                 # segments of a turned part: 48 left 7.5 degree facets, over the detail bar

GOLD_OUTLINE = [(778, 1150), (870, 1140), (935, 1155), (975, 1205), (1010, 1240), (1032, 1275), (1022, 1305),
                (1012, 1385), (974, 1485), (906, 1568), (850, 1612), (775, 1620), (715, 1585), (668, 1488),
                (634, 1390), (625, 1300), (608, 1245), (636, 1190), (700, 1160)]
PEARL_OUTLINE = [(704, 1200), (765, 1187), (829, 1188), (893, 1200), (956, 1237), (983, 1262), (1001, 1303),
                 (1003, 1362), (985, 1415), (956, 1462), (908, 1509), (861, 1548), (814, 1567), (770, 1564),
                 (728, 1538), (691, 1495), (659, 1431), (646, 1374), (643, 1309), (648, 1262), (670, 1225)]
NECK_OUTLINE = [(781, 1024), (850, 1038), (930, 1050), (940, 1090), (956, 1140), (978, 1195), (950, 1208), (890, 1188),
                (840, 1184), (780, 1190), (722, 1212), (706, 1190), (738, 1145), (764, 1095)]
HEAD_CENTRE, HEAD_HALF_PX = (862, 976), (88, 74)        # head pearl: half width, half height
HEAD_HALF_Z, HEAD_Z = 3.0, 0.6
# the beak: (u, v, z mm, radius mm) from the brow down to its point; the point turns back to the breast
BEAK = [(852, 955, 2.6, 1.45), (851, 985, 3.6, 1.35), (851, 1010, 4.1, 1.1), (854, 1032, 3.9, 0.45)]
BROWS = [[(815, 945, 2.7), (840, 925, 3.2), (875, 935, 3.0), (905, 975, 2.4)]]      # the pearl's own ridge
EYES_PX = [(788, 976), (937, 1008)]
RINGS_PX = [(632, 1223), (1027, 1263)]
RING_OUTER, RING_WIRE = 2.6, 0.55
RIM_WIRE = 0.9
PEG = 1.2                                               # cast peg that carries a drilled pearl (round, mm)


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

    def __init__(self, px: list, z_back: float, z_mid: float, z_front: float, roll: float, grow: float = 0.0):
        curve = outline_mm(px)
        self.z = (z_back, z_mid, z_front)
        self.roll, self.grow = roll, grow
        self.lo = curve.min(0) - 1.0
        n = np.ceil((curve.max(0) + 1.0 - self.lo) / GRID).astype(int) + 1
        x, y = (self.lo[k] + np.arange(n[k]) * GRID for k in (0, 1))
        cells = np.stack(np.meshgrid(x, y, indexing='ij'), -1).reshape(-1, 2)
        inside = Outline(curve).contains_points(cells).reshape(n)
        self.flat = np.where(inside, -distance_transform_edt(inside), distance_transform_edt(~inside)) * GRID
        self.box = np.array([[*(curve.min(0) - grow), z_back - grow], [*(curve.max(0) + grow), z_front + grow]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        d = map_coordinates(self.flat, ((p[:, :2] - self.lo) / GRID).T, order=1, mode='nearest') - self.grow
        t = np.clip(-d / self.roll, 0, 1)
        h = 0.25 + 0.75 * np.sqrt(t * (2 - t))              # the edge keeps a quarter of the depth: no knife edge
        back, mid, front = self.z
        top = mid + (front - mid) * h + self.grow
        bottom = mid - (mid - back) * h - self.grow
        return np.maximum(d, 0.7 * np.maximum(p[:, 2] - top, bottom - p[:, 2]))


def body_pearl(grow: float = 0.0) -> Pillow:
    return Pillow(PEARL_OUTLINE, -3.1, 0.6, 4.9, roll=4.5, grow=grow)


def _head_work(grow: float = 0.0) -> list:
    head = forms.Ball(tuple(mm(*HEAD_CENTRE, HEAD_Z)),
                      (length(HEAD_HALF_PX[0]) + grow, length(HEAD_HALF_PX[1]) + grow, HEAD_HALF_Z + grow))
    beak = forms.Limb([tuple(mm(u, v, z)) for u, v, z, _ in BEAK], [r + grow for *_, r in BEAK], side=(1, 0, 0))
    ridges = [forms.Stroke(forms.Limb([tuple(mm(u, v, z)) for u, v, z in line], 0.55 + grow, side=(0, 0, 1)), blend=0.35)
              for line in BROWS]
    return [forms.Stroke(head), *ridges, forms.Stroke(beak, blend=0.15)]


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
    return [forms.Stroke(loop, blend=0.05), _rod(centre + inward * r, centre + inward * (r + 1.0) - [0, 0, 1.2], 1.1)]


def mount_work() -> list:
    """The one gold form of the body, before any enamel cell."""
    gold = forms.Stroke(Pillow(GOLD_OUTLINE, -4.6, -0.9, 1.5, roll=3.5))
    seat = forms.Stroke(body_pearl(SEAT_GAP), 'cut', 0.05)
    neck = forms.Stroke(Pillow(NECK_OUTLINE, -2.8, 0.4, 4.6, roll=2.6), blend=0.3)
    # the seat cut leaves the mount's right edge a horn that tapers to nothing: a bead wire carries it
    rim = _rod((7.6, -10.1, -0.9), (8.65, -7.1, -0.9), RIM_WIRE)
    work = [gold, neck, seat, rim]
    peg_at = mm(822, 1360)
    work.append(_rod(peg_at + [0, 0, -3.6], peg_at + [0, 0, 0.5], PEG))
    head_peg = mm(866, 1075, 0.6)
    work.append(_rod(head_peg, mm(866, 975, 0.6), PEG))
    work.append(forms.Stroke(forms.Shape(tuple_distance(_head_work(SEAT_GAP)), forms.bounds(_head_work(SEAT_GAP))), 'cut', 0.05))
    work.append(_rod(head_peg + [0, -0.4, 0], mm(866, 975, 0.6), PEG))     # the peg stands in the head's drilling
    for u, v in RINGS_PX:
        work.extend(_ring(mm(u, v)))
    return work


def tuple_distance(work: list):
    return lambda p: forms.distance(work, p)


def _as_manifold(mesh: trimesh.Trimesh):
    import seats
    return seats.trimesh_to_manifold(mesh)


def _as_mesh(solid) -> trimesh.Trimesh:
    import seats
    return seats.manifold_to_trimesh(solid)


def pearls(metal: trimesh.Trimesh, others=()) -> list:
    """(material, mesh) of the two pearls as they sit on their pegs: what the metal holds is drilled out of them."""
    gold = _as_manifold(metal)
    for mesh in others:                                     # the eye cups are castings of their own
        gold += _as_manifold(mesh)
    out = []
    for work in ([forms.Stroke(body_pearl())], _head_work()):
        pearl = _as_manifold(forms.mesh(work, STEP)) - gold
        largest = max(pearl.decompose(), key=lambda m: m.volume())
        out.append(('pearl', _as_mesh(largest)))
    return out


def eye_parts() -> Parts:
    """Each eye: a small cast cup with a pin that is glued into the drilled head pearl; red enamel ring, black pupil."""
    import manifold3d as m3d

    out = Parts()
    head = mm(*HEAD_CENTRE, HEAD_Z)
    half = np.array([length(HEAD_HALF_PX[0]), length(HEAD_HALF_PX[1]), HEAD_HALF_Z])
    for u, v in EYES_PX:
        flat = (mm(u, v)[:2] - head[:2]) / half[:2]
        z = head[2] + half[2] * np.sqrt(max(1 - (flat ** 2).sum(), 0.04))
        at = np.array([*mm(u, v)[:2], z])
        normal = (at - head) / half ** 2
        normal /= np.linalg.norm(normal)
        at = at - 0.4 * normal                              # the cup sits down in the pearl, only its rim shows
        turn = trimesh.geometry.align_vectors([0, 0, 1], normal)
        turn[:3, 3] = at
        place = turn[:3, :4].tolist()

        def tube(r0: float, r1: float, z0: float, z1: float):
            solid = m3d.Manifold.cylinder(z1 - z0, r1, r1, ROUND).translate([0, 0, z0])
            if r0:
                solid -= m3d.Manifold.cylinder(z1 - z0 + 0.2, r0, r0, ROUND).translate([0, 0, z0 - 0.1])
            return solid

        cup = tube(0, 0.95, -0.5, 0.45) - tube(0, 0.65, 0.1, 1.0) + tube(0, 0.4, -1.8, -0.4)
        red = tube(0.33, 0.65, 0.1, 0.4)
        pupil = tube(0, 0.32, 0.1, 0.45)
        out.metal.append(_as_mesh(cup.transform(place)))
        out.fills += [('enamel_red', _as_mesh(red.transform(place))), ('enamel_black', _as_mesh(pupil.transform(place)))]
    return out


def mount() -> tuple[trimesh.Trimesh, object]:
    """(the gold body as one mesh, its distance-field form for the enamel cells' floors)."""
    work = mount_work()
    return forms.solid(work, STEP), work


THIN_SPOTS = [(-1.3, 1.0, 0.5), (-0.6, 2.5, 0.7),      # the collar's side seen edge-on: bench.photo_cells named them
              (-1.5, -17.25, 1.45), (-1.9, -18.2, 1.5)]   # thin flange by the left thigh: a cell there cuts it loose


def cell_spares() -> list:
    """Where no enamel cell is cut: round the pearl's seat and at the collar's thin spots, where walls would be webs."""
    seat = _as_manifold(forms.mesh([forms.Stroke(body_pearl(0.35))], STEP))
    spots = [_as_manifold(trimesh.creation.icosphere(2, 0.9).apply_translation(at)) for at in THIN_SPOTS]
    return [seat, *spots]
