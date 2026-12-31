"""Gold flower pendant, Metropolitan Museum of Art 447021 (17.191.31), Northern India, 18th to 19th century: a domed flower of
twelve stones round a large cabochon, a bud and two leaves above it, a facetted bead and a ring to hang from.

    python agent/pieces/met447021/build.py front.png out/           # from the repository's root, engine environment

Read on the museum's front view (1989 px); the back view gave the closed domed back, the bead's four sides and the leaves'
backs. Scale: the museum's 2 cm across. Frame: mm, the flower's middle at the origin, +Y up, +Z to the viewer, the rim's top at 0.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import splev, splprep
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from shapely import contains_xy
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import checklist, forms, look, neck
from bench.bail import Bail
from bench.camera import facing
from bench.forms import Ball, Facets, Stroke
from bench.piece import Piece, own_photo
from bench.sizes import size
from final_check import ReadStones

PHOTO = (1989, 1989)
PHOTO_MARK = '1989x1989:000000000000006000c0008000c002b002b0013003300230007000e00000000000000000000001800300030003000d400d000cc00cc00cc00f00070000000000'
PX_PER_MM = 790 / size('photo flower across')              # 790 px on the front view
MIDDLE = (993.0, 1335.0)


def mm(px) -> np.ndarray:
    p = np.asarray(px, float)
    return np.stack([(p[..., 0] - MIDDLE[0]) / PX_PER_MM, (MIDDLE[1] - p[..., 1]) / PX_PER_MM], -1)


# ---------------------------------------------------------------- outlines, px on the front view
FLOWER = [(1388, 1335), (1366, 1230), (1322, 1140), (1250, 1068), (1168, 1022), (1080, 1002), (985, 998), (890, 1003), (795, 1026),
          (705, 1084), (642, 1160), (607, 1250), (597, 1340), (610, 1435), (652, 1520), (722, 1588), (810, 1634), (900, 1658), (995, 1667),
          (1100, 1657), (1205, 1631), (1298, 1570), (1354, 1492), (1379, 1415)]
BUD = [(972, 768), (1030, 784), (1068, 828), (1079, 885), (1064, 945), (1046, 1015), (972, 1030), (900, 1015), (880, 945), (865, 885), (876, 828), (915, 784)]
LEAF_L = [(615, 992), (650, 938), (712, 895), (790, 873), (845, 888), (888, 897), (882, 922), (842, 944), (815, 985), (795, 1025), (745, 1058), (690, 1062), (640, 1040)]
LEAF_R = [(1350, 968), (1310, 915), (1255, 880), (1185, 868), (1110, 882), (1058, 893), (1062, 920), (1098, 940), (1142, 992), (1190, 1042), (1245, 1052),
          (1305, 1020)]
# the ribs between the petals, from the collet outwards
RIBS = [((1030, 1160), (1050, 1010)), ((1145, 1205), (1225, 1070)), ((1185, 1257), (1380, 1255)), ((1185, 1368), (1375, 1412)),
        ((1152, 1455), (1290, 1600)), ((1070, 1490), (1076, 1660)), ((905, 1490), (903, 1660)), ((835, 1462), (740, 1600)),
        ((800, 1390), (600, 1388)), ((800, 1300), (600, 1262)), ((835, 1205), (715, 1095)), ((938, 1160), (900, 1010))]

RUBY, FLAT = 'ruby', 'diamond'
# name, material, outline, middle px, length and width px, which way its length (a pear's point) runs in degrees, dome mm, table
STONES = [
    ('centre', 'moonstone', 'oval', (987, 1333), (287, 275), 0, 1.9, None),
    ('petal 1', RUBY, 'wedge', (985, 1098), (100, 74), 90, 0.8, 0.85),
    ('petal 2', FLAT, 'pear', (1104, 1106), (118, 100), -80, 0.7, 0.85),
    ('petal 3', RUBY, 'oval', (1240, 1181), (135, 122), 40, 1.15, None),
    ('petal 4', FLAT, 'pear', (1268, 1312), (135, 94), 180, 0.7, 0.85),
    ('petal 5', RUBY, 'oval', (1243, 1458), (130, 104), -62, 0.95, 0.75),
    ('petal 6', FLAT, 'wedge', (1136, 1548), (106, 92), -58, 0.7, 0.85),
    ('petal 7', RUBY, 'oval', (983, 1568), (122, 106), 0, 1.15, None),
    ('petal 8', FLAT, 'wedge', (832, 1550), (104, 74), -119, 0.7, 0.85),
    ('petal 9', RUBY, 'oval', (735, 1458), (118, 114), 0, 1.15, None),
    ('petal 10', FLAT, 'pear', (703, 1332), (148, 93), -4, 0.7, 0.85),
    ('petal 11', RUBY, 'oval', (734, 1209), (134, 114), -25, 1.15, None),
    ('petal 12', FLAT, 'wedge', (845, 1108), (106, 92), 100, 0.7, 0.85),
    ('bud', FLAT, 'pear', (971, 900), (186, 112), -90, 0.8, 0.85),
    ('left leaf', RUBY, 'oval', (736, 963), (144, 100), 36, 1.15, None),
    ('right leaf', RUBY, 'oval', (1220, 954), (156, 118), -22, 1.2, None)]

# ---------------------------------------------------------------- heights, mm: the photo is flat, the museum's 3 mm holds them
FLOOR = -0.50                          # the trays' floor
SEAT = -0.92                           # the flat the petals' stones lie on: the gold beside them is burnished over their edge
RIM, RIB = 0.45, 0.34                  # the flower's edge, and the ribs' tops
LEAN = 0.7                            # the trays' sides slant: mm out for a mm up
BACK, BELLY = -size('back at its deepest'), -0.7             # the deepest place of the domed back, and where the flower is widest
COLLET_TOP, COLLET_SEAT = 0.62, -0.18
COLLET_LOW, COLLET_CREST = 0.16, 0.92  # the collar's height at the stone, and how far out its crest runs
COLLET_OUT = 1.3                       # how far its foot reaches
MARKS, MARK_DEEP = 18, 0.13            # the hammer marks round its face
STEM_Z = -1.35
EYE_R, EYE_WIRE = 1.52, size('cast ring wire')           # the ring cast on the bead: middle line's radius, wire
EYE_AT = mm((980, 541))
HANG_R, HANG_WIRE = 3.2, size('loose ring wire')          # the loose ring: middle line's radius, wire
HANG_LIES, HANG_TURNED = 31, 13        # degrees: which way it lies, and how far its opening is turned to the viewer
# where two parts meet, px and height of a place in the thick of each: the gold between them is measured, never under JOINT
JOINT = 0.6
WAYS = {'left leaf to bud': ((800, 915, -1.3), (955, 960, -1.3)), 'right leaf to bud': ((1145, 915, -1.3), (990, 960, -1.3)),
        'left leaf to flower': ((720, 1030, -1.3), (775, 1100, -1.5)), 'right leaf to flower': ((1240, 1010, -1.4), (1200, 1100, -1.5)),
        'bud to flower': ((972, 960, -1.4), (980, 1060, -1.6)), 'bud to neck': ((975, 810, -1.35), (979, 735, -1.35)),
        'neck to bead': ((979, 760, -1.35), (979, 690, -1.35)), 'bead to cast ring': ((979, 660, -1.35), (980, 602, -1.35))}
GRID = 0.02
STEP = 0.05
WALL = size('light wall')                            # the light one: gold behind its pocket, measured at every build
DOMED = 0.17                                         # the back curves away from the pocket's flat floor by this much
RIM_WALL = size('rim beside a stone')                         # the thinnest gold beside a stone, in both weights
POCKET_TOP, POCKET_WIDER, LEDGE = -0.85, 0.5, 0.8     # its roof under the collar, mm wider than the stone, the seat left


def closed(px, smooth: float = 0.0, n: int = 700) -> Polygon:
    p = mm(px)
    t, _ = splprep(np.vstack([p, p[:1]]).T, s=smooth, per=True)
    return Polygon(np.stack(splev(np.linspace(0, 1, n, endpoint=False), t), 1))


class Plan:
    """Signed distance to a flat outline, read off a fine grid (negative inside)."""

    def __init__(self, area: Polygon, pad: float = 1.6):
        self.area = area
        x0, y0, x1, y1 = area.bounds
        self.lo = np.array([x0 - pad, y0 - pad])
        axes = [np.arange(a, b, GRID) for a, b in zip(self.lo, (x1 + pad, y1 + pad))]
        x, y = np.meshgrid(*axes, indexing='ij')
        within = contains_xy(area, x, y)
        steps = np.where(within, 0.5, -0.5) + distance_transform_edt(~within) - distance_transform_edt(within)
        self.grid = gaussian_filter(steps, 2.5) * GRID             # the outline's pixel stairs would stand on every side as ripples
        self.reach = float(-self.grid.min())

    def __call__(self, p: np.ndarray) -> np.ndarray:
        return map_coordinates(self.grid, ((p[:, :2] - self.lo) / GRID).T, order=1, mode='nearest')


def smooth_max(a, b, k: float):
    return np.maximum(a, b) + np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k)


@dataclass(frozen=True)
class Pod:
    """A body with this outline at `belly`, domed behind down to `back`, its face flat at `top`."""
    plan: Plan
    top: float
    belly: float
    back: float
    round: float = 0.25                # of the front edge
    power: float = 2.0
    swell: float = 0.0                 # the face rises this much towards its middle

    @cached_property
    def box(self) -> np.ndarray:
        x0, y0, x1, y1 = self.plan.area.bounds
        return np.array([[x0, y0, self.back], [x1, y1, self.top + self.swell]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        d, deep = self.plan(p), self.belly - self.back
        u = np.maximum(1 + d / self.plan.reach, 0)
        w = np.maximum(self.belly - p[:, 2], 0) / deep
        g = np.maximum((u ** self.power + w ** self.power) ** (1 / self.power), 1e-6)
        slope = np.hypot((u / g) ** (self.power - 1) / self.plan.reach, (w / g) ** (self.power - 1) / deep)
        dome = np.where(w > 0, (g - 1) / np.maximum(slope, 0.08), d)
        return smooth_max(dome, p[:, 2] - self.top - self.swell * (1 - np.clip(u, 0, 1) ** 2), self.round)


@dataclass(frozen=True)
class Tray:
    """What a tray takes away: its outline at `top`, sides leaning in, a flat floor and a round where they meet."""
    plan: Plan
    floor: float
    top: float = 0.0
    lean: float = LEAN
    round: float = 0.5

    @cached_property
    def box(self) -> np.ndarray:
        x0, y0, x1, y1 = self.plan.area.bounds
        return np.array([[x0 - .4, y0 - .4, self.floor], [x1 + .4, y1 + .4, self.top + 1.5]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        side = (self.plan(p) + self.lean * (self.top - p[:, 2])) / np.hypot(1, self.lean)
        return smooth_max(side, self.floor - p[:, 2], self.round)


@dataclass(frozen=True)
class Collet:
    """The collar round the large stone: a shallow funnel with hammer marks, its crest outside, falling in to the stone."""
    plan: Plan                         # the stone's own outline
    middle: tuple
    foot: float

    @cached_property
    def box(self) -> np.ndarray:
        x0, y0, x1, y1 = self.plan.area.bounds
        w = COLLET_OUT + 0.1
        return np.array([[x0 - w, y0 - w, self.foot], [x1 + w, y1 + w, COLLET_TOP]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        d, z = self.plan(p), p[:, 2]
        rise = (COLLET_TOP - COLLET_LOW) / COLLET_CREST
        turn = np.arctan2(p[:, 1] - self.middle[1], p[:, 0] - self.middle[0])
        mark = MARK_DEEP * np.sqrt(np.cos(turn * MARKS / 2) ** 2 + 0.03) * np.clip(0.35 + 0.65 * d / COLLET_CREST, 0.35, 1)
        face = (z - COLLET_LOW - rise * np.maximum(d, 0) + mark) / np.hypot(1, rise)
        wall = (d - COLLET_CREST - 0.35 * (COLLET_TOP - z)) / np.hypot(1, 0.35)
        return smooth_max(smooth_max(face, wall, 0.14), self.foot - z, 0.05)


@dataclass(frozen=True)
class Hoop:
    """A round wire bent to a ring that lies in the piece's plane."""
    centre: tuple
    radius: float
    wire: float

    @cached_property
    def box(self) -> np.ndarray:
        r, w = self.radius + self.wire / 2, self.wire / 2
        return np.asarray(self.centre) + np.array([[-r, -r, -w], [r, r, w]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        q = p - np.asarray(self.centre)
        return np.hypot(np.hypot(q[:, 0], q[:, 1]) - self.radius, q[:, 2]) - self.wire / 2


@dataclass(frozen=True)
class Placed:
    name: str
    material: str
    outline: str
    at: np.ndarray
    size: tuple
    deg: float
    dome: float
    table: float | None
    seat: float

    @property
    def x_axis(self) -> tuple:
        return (float(np.cos(np.radians(self.deg))), float(np.sin(np.radians(self.deg))), 0.0)

    def stone(self) -> export.Stone:
        extra = {'dome_mm': self.dome} | ({'outline': self.outline} if self.outline != 'oval' else {}) | (
            {'table': self.table} if self.table else {})
        return export.Stone('cabochon', self.size, (*self.at, self.seat + 0.01), (0, 0, 1), 'bezel', self.x_axis, self.material, extra)

    def area(self, grow: float = 0.0) -> Polygon:
        p = export.girdle_outline(self.stone(), 160)
        return translate(rotate(Polygon(p).buffer(grow), self.deg, origin=(0, 0)), *self.at)


@lru_cache(maxsize=1)
def placed() -> tuple:
    out = []
    for name, material, outline, at, (long, wide), deg, dome, table in STONES:
        size = (round(long / PX_PER_MM, 1), round(wide / PX_PER_MM, 1))
        out.append(Placed(name, material, outline, mm(at), size, deg, dome, table, COLLET_SEAT if name == 'centre' else SEAT))
    return tuple(out)


@lru_cache(maxsize=1)
def trays() -> tuple:
    """The twelve petals: what the ribs leave of the field between collet and rim."""
    collet = placed()[0].area(COLLET_OUT - 0.12)
    field = closed(FLOWER).buffer(-RIM).difference(collet)
    for a, b in RIBS:
        a, b = mm(a), mm(b)
        w = (b - a) / np.linalg.norm(b - a)
        field = field.difference(LineString([a - 1.2 * w, b + 1.5 * w]).buffer(RIB / 2))
    cells = [c.buffer(-0.85).buffer(0.85) for c in field.geoms if c.area > 1]
    if len(cells) != 12:
        raise ValueError(f'{len(cells)} petals, the photo shows 12')
    return tuple(cells)


def body() -> tuple:
    flower, bud = Plan(closed(FLOWER)), closed(BUD, 0.02)
    leaves = [closed(LEAF_L, 0.02), closed(LEAF_R, 0.02)]
    stones = {s.name: s for s in placed()}
    work = [Stroke(Pod(flower, 0.0, BELLY, BACK, power=2.2))]
    work += [Stroke(Tray(Plan(c), FLOOR), 'cut', 0.24) for c in trays()]
    centre = stones['centre']
    work.append(Stroke(Collet(Plan(centre.area(), 2.4), tuple(centre.at), -1.2), blend=0.1))
    for area in leaves:
        pod = (Stroke(Pod(Plan(area), 0.0, -0.7, -2.2)), Stroke(Tray(Plan(area.buffer(-0.3)), FLOOR), 'cut', 0.12))
        work.append(Stroke(pod, blend=0.22))
    pod = (Stroke(Pod(Plan(bud), 0.12, -0.7, -2.5)),
           Stroke(Tray(Plan(stones['bud'].area(0.75).intersection(bud.buffer(-0.35))), FLOOR, 0.12), 'cut', 0.12))
    work.append(Stroke(pod, blend=0.12))
    # neck and bead
    x = mm((979, 0))[0]
    neck, bead = mm((0, 758))[1], mm((0, 684))[1]
    work.append(Stroke(Ball((x, neck, STEM_Z), (1.4, 1.9, 1.2), power=4), blend=0.12))
    a, b, c = 1.6, 1.68, 1.45                     # half: across, up, deep
    square = [((x + s * a, bead, STEM_Z), (s, 0, 0)) for s in (1, -1)] + [((x, bead, STEM_Z + s * c), (0, 0, s)) for s in (1, -1)]
    square += [((x + i * 0.8 * a, bead + j * 0.8 * b, STEM_Z), (i, j, 0)) for i in (1, -1) for j in (1, -1)]
    corner = [((x + i * a, bead + j * b, STEM_Z), (i / a, j / b, k / c)) for i in (1, -1) for j in (1, -1) for k in (1, -1)]
    box = np.array([[x - a, bead - b, STEM_Z - c], [x + a, bead + b, STEM_Z + c]])
    work.append(Stroke(Facets(square + corner, 0.1, box), blend=0.08))
    work.append(Stroke(Hoop((*EYE_AT, STEM_Z), EYE_R, EYE_WIRE), blend=0.15))
    work.append(Stroke(Ball((*mm((978, 1664)), -1.0), (0.66, 0.55, 0.5), power=3.2), blend=0.08))       # the peg at the flower's foot
    return tuple(work)


def pocket() -> trimesh.Trimesh:
    """What the light one leaves out: a pocket behind the large stone, open through a round hole in that stone's seat. The
    closed back the museum shows stays closed, and the stone covers the only opening."""
    bed = placed()[0].area()
    room = Tray(Plan(bed.buffer(POCKET_WIDER)), BACK + WALL + DOMED, POCKET_TOP, 0.0, 0.5)
    lid = forms.Half((0, 0, POCKET_TOP), (0, 0, 1), np.array([[-9, -9, BACK], [9, 9, POCKET_TOP]]))
    neck = Tray(Plan(bed.buffer(-LEDGE)), BACK + WALL + DOMED, COLLET_SEAT, 0.0, 0.5)
    end = forms.Half((0, 0, 0.6), (0, 0, 1), np.array([[-9, -9, BACK], [9, 9, 0.6]]))
    under = (Stroke(room), Stroke(lid, 'keep', 0.4))
    return forms.solid((Stroke(under), Stroke(neck, blend=0.2), Stroke(end, 'keep', 0.05)), 0.05)


def gold_behind(man: m3d.Manifold, room: m3d.Manifold) -> float:
    """The thinnest gold between the pocket and the closed back, mm."""
    air = m3d.Manifold.cube((30, 30, 4), True).translate((0, 0, BELLY - 2.5)) - man
    return float(room.min_gap(air, 2.0))


def seats_cut(man: m3d.Manifold) -> m3d.Manifold:
    for s in placed():
        pose = seats.frame_at((*s.at, s.seat), (0, 0, 1), s.x_axis)
        man -= seats.place(seats.flat_seat_cutter(s.outline, *s.size, 4), pose)
    return man


def hanging_ring() -> trimesh.Trimesh:
    """The loose ring, fallen to one side as the photo shows it; soldered shut after it is threaded."""
    ring = trimesh.creation.torus(HANG_R, HANG_WIRE / 2, major_sections=160, minor_sections=48)
    along, out = np.radians(HANG_LIES), np.radians(HANG_TURNED)
    u = np.array([np.cos(along), np.sin(along), 0.0])
    v = np.cos(out) * np.array([0, 0, 1.0]) + np.sin(out) * np.array([-u[1], u[0], 0.0])
    pose = np.eye(4)
    pose[:3, :3] = np.column_stack([u, v, np.cross(u, v)])
    room = EYE_R - EYE_WIRE / 2 - HANG_WIRE / 2 - 0.04
    pose[:3, 3] = np.array([*EYE_AT, STEM_Z]) + (HANG_R - room) * u
    return ring.apply_transform(pose)


def remarks() -> tuple:
    """What the workshop and the stone dealer are told; the stones are counted, not typed."""
    kinds = {}
    for s in placed():
        name = {RUBY: 'ruby', FLAT: 'natural diamond'}.get(s.material, 'milky moonstone')
        cut = 'flat back and flat top (polki or table cut)' if s.table else 'cabochon'
        kinds[f'{name}, {cut}'] = kinds.get(f'{name}, {cut}', 0) + 1
    stones = '; '.join(f'{n} x {what}' for what, n in kinds.items())
    ring = 2 * HANG_R + HANG_WIRE
    return (
        f'bought, not cast: 1 round jump ring 18k yellow, wire {HANG_WIRE:g} mm, {ring:.2f} mm outside; thread it through the '
        'cast ring and solder it shut',
        f'stones, {len(placed())} in all, cut to the sizes and outlines listed: {stones}',
        'stones after casting: lay each flat back on its ledge, then burnish the gold of the tray over its edge all round',
        'chain, not on the photo and not in the weights: a bought 18k chain passes the loose ring '
        f'({ring - 2 * HANG_WIRE:.1f} mm inside); ask its length and its widest end part before paying',
        'the back stays plain and closed as the museum shows it; polish the domes, leave the trays bright')


def camera():
    return facing(PHOTO, 1 / PX_PER_MM, MIDDLE, dist=600)


def build(photo, light: bool = False) -> Piece:
    own_photo(photo, PHOTO_MARK)
    man = seats_cut(seats.trimesh_to_manifold(forms.solid(body(), STEP)))
    if light:
        room = seats.trimesh_to_manifold(pocket())
        behind = gold_behind(man, room)
        if behind < WALL - 0.02:
            raise ValueError(f'{behind:.2f} mm of gold behind the pocket, {WALL:g} drawn')
        man -= room
    metal = seats.manifold_to_trimesh(man)
    stones = [s.stone() for s in placed()]
    order = checklist.Order('pendant', '18k', 'yellow', design='met447021', stone='diamond_natural',
                            bail=Bail((*EYE_AT, STEM_Z), 'Z', HANG_WIRE), length_mm=31.0,           # the cast part alone
                            **({'wall_mm': RIM_WALL, 'hollow': f'pocket behind the large stone, {WALL:g} mm of gold behind it; the {RIM_WALL:g} mm are the rims beside the stones, as in the standard one'} if light else {}))
    neck.check(metal, {k: [(*mm(p[:2]), p[2]) for p in ends] for k, ends in WAYS.items()}, JOINT, reach=1.0)
    cam = camera()
    shown = trimesh.util.concatenate([metal, hanging_ring()])
    cam = replace(cam, overlap=look.outline(photo, cam, shown)['overlap'])
    return Piece(metal, stones, order, cam, [ReadStones('centre', 'cabochon', 1, stones[0].dims[0]),
                                                  ReadStones('accent', 'cabochon', 15, 3.0)],
                 findings=(('jump ring', hanging_ring()),), remarks=remarks(),
                 built=(('head.bezel', 16), ('petal tray', 12), ('collar', 1), ('leaf', 2), ('bud', 1), ('bead', 1), ('ring', 2)))


if __name__ == '__main__':
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 3:                  # a coarser grid, for a quick look
        STEP = float(sys.argv[3])
    piece = build(sys.argv[1])
    print(piece.metal.is_watertight, piece.metal.body_count, piece.metal.extents, piece.metal.volume, piece.metal.volume * .0155)
    piece.metal.export(out / 'm.stl')
    look.beside_photo(sys.argv[1], piece, out / 'views', views=('photo', 'under') if len(sys.argv) > 3 else look.VIEWS, size=1400)[0].save(out / 'sheet.png')
