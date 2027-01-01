"""ring008 from its one photo: an open eye between two rails that split from a thin band, and in it a checkerboard of
thirteen round seats held by a square of thirty-six flat-topped prongs, bent round the finger (US 7, 18k yellow).

    python agent/pieces/ring008/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (ring008.input.png of the known set) or is a named trade rule. The camera comes from
the finger hole's rims, the prongs' tops and the outline; the prongs' pitch from their tops; the rails from their
four edges, which agree left with right and near with far only at the radii used here.
"""
from __future__ import annotations

import dataclasses
import sys
from dataclasses import dataclass
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import final_check
import seats
from bench import camera, checklist, look, trace, wires
from bench.piece import Piece, own_photo

MARK = ('606x606:0000000000c00170095833584be82b2c0fc4032e01e300e1001b0006000000000000000003000e0072a0cca0b410d41070303c'
        'c00c0c070600c4001800000000')
BORE = 17.35                                    # US 7: the order gave no size
CHART = trace.Finger(10.0)                      # s: mm of arc at this radius from the head's middle, v: along the finger

# --- the camera, photo px: solved from the two rims of the finger hole along the bottom of the band (30 places, 1.1 px rms),
# the middles of the inner prongs' flat tops and the outline together. `camera.fit_ring` on the band's outline alone puts the
# rails 4 px off. The lens distance is known to some 15 %: 86 and 100 mm fit as well.
TURN, LENS = (-0.14448, 0.49703, 2.66773), (92.30, 2626.9, 299.6, 356.7)   # turn vector; mm, px, px, px
TOPS = {(3, 0): (230.4, 211.5), (2, -1): (260.9, 202.4), (1, -2): (290.9, 192.4), (2, 1): (242.4, 236.6),
        (1, 0): (271.6, 227.1), (1, 2): (252.4, 263.8), (0, -3): (320.2, 183.5), (0, -1): (301.6, 218.4),
        (-1, -2): (331.6, 210.9), (0, 1): (282.4, 253.4), (-1, 0): (312.4, 244.9), (0, 3): (261.9, 292.1),
        (-1, 2): (292.8, 281.2), (-2, -1): (343.1, 238.4), (-2, 1): (324.5, 273.1), (-3, 0): (351.4, 263.4)}
# (steps round, steps along) of a prong: the middle of its top on the photo.
# The outer prongs stand up to 0.13 nearer to their stone on the photo; there no stone could go in, so the square is regular.

# --- the band
BAND_W = 1.02                                   # photo 0.8: the solid shank floor is 1.0 (CHECKLIST)
BAND_T, BACK_T = 1.42, 1.05                     # off the outline: 1.36 where the rails end, 1.2 at the sides, 0.93 at the
#                                                 back: the floor again
SHANK_LEAST = 1.0                               # the solid shank floor
SLIM = [(9.9, 0.0), (17.0, 0.095)]              # the light version, |s| and share off the band's thickness: under the tenth
#                                                 an eye sees, growing evenly from where the rails have ended
BAND_EDGE = [(7.3, 0.04), (8.6, 0.06), (10.5, 0.18)]   # |s|, radius of its outer edges: no light runs along them on the photo
FLARE = [(7.3, 0.30), (8.0, 0.10), (8.6, 0.03), (9.4, 0.0)]   # |s|, wider per side: its sides open into the rails' outer walls
BAND_FROM = 7.3                                 # |s| where the band starts, buried in the joined rails

# --- the rails (s, v of the middle line for a quarter; the photo shows both mirror symmetries within 0.1 mm)
RAIL = [(0.0, 4.21), (1.0, 4.17), (2.0, 3.92), (3.0, 3.36), (4.0, 2.46), (5.0, 1.55), (6.0, 0.80), (7.0, 0.36),
        (8.0, 0.14), (9.1, 0.02), (11.0, 0.0)]   # the highlights end at |s| = 9.1, in the band
RAIL_W = 1.08                                   # 1.11 across the finger at the middle, 1.05 square to the slope
RAIL_WIDE = [(0, RAIL_W), (6.6, RAIL_W), (7.6, 0.98), (8.4, 0.72), (9.2, 0.36), (11.0, 0.32)]   # ending in a pointed tongue
RAIL_IN = [(0, 8.90), (5.4, 8.90), (7.3, 8.40), (11.0, 8.40)]       # radius of the underside; under 8.675 the bore cuts it
RAIL_OUT = [(0, 10.50), (7.4, 10.46), (8.5, 10.32), (9.2, 10.10), (9.8, 9.85), (11.0, 9.40)]  # radius of the crown, off the outline of
#                                                 both shoulders; level with the prongs' tops, a step down at |s| = 9
DOME, HEEL = 0.42, 0.15                         # the dome: gold turns to flat side wall 0.4 below the crown; inner corners
DIP = [(6.0, 0), (7.0, 0.08), (8.0, 0.40), (9.0, 0.70), (11.0, 0.70)]   # how far the rail that goes under sinks at its shoulder (the right one
#                                                 shows the near rail over the far; the left is taken the other way about)
RAIL_STEP = 0.05                                # between sections, mm

# --- the cluster
TIPS = 10.50                                    # radius of the prongs' flat tops (their square is centred at this one)
STEP = (0.71, 0.69)                             # half the diagonal of a cell round and along the finger, mm at TIPS: the
#                                                 square's corners read 3.55 and 3.46, five steps out
PRONG = 0.68                                    # 21.5 px across at 31.7 px/mm
PRONG_LONG = 1.25                               # five front prongs, top to foot, all standing radially (1.16-1.28)
CUP = 1.20                                      # the cups' outside: gold runs 18 px out from a seat's middle, hole 10 px
RIM_UNDER = 0.10                                # the cups' flat tops lie this far under the prongs': a line of 2 to 3 px
STONE = 0.80                                    # a decision (the photo shows the mount empty, its holes drilled 0.62): the
#                                                 smallest melee stocked (seats.MELEE_MM), and the nearest to that hole
HOLE = 0.50                                     # light hole under the stone; leaves a ledge of 0.15 all round to bear on
TIP_OVER = 0.31                                 # prong tops over the girdle's top, seats.RULES bead_protrusion_ratio x stone:
#                                                 what the setter raises over the stone; its table lies 0.06 under the cup's top
PATH = 0.02                                     # the stone's way down is this much wider than the girdle, per side
BEAD_R, BEAD_OUT, BEAD_UP = 0.13, 0.385, 0.13   # the raised bead: radius, from the stone's axis, over the girdle's top
ROUND = 128                                     # sides of a round prong or cup: 2.8 degrees each
PIECE_PX = 89001                                # of the photo that are metal
STONES_SEEN = 13                                # empty seats counted on the photo: 1, 3, 5, 3, 1 across the square
TIE_W, TIE_LOW, TIE_HIGH = 0.70, 9.30, 9.95     # the tie from each end prong into its rail: width, radii


def photo_camera() -> camera.Camera:
    """The camera of the photo, with the marks it is held to."""
    cam = camera.Camera(Rotation.from_rotvec(TURN).as_matrix(), *LENS, 606, 606)
    at = np.array(list(TOPS), float) * STEP
    points = trace.Finger(TIPS).place(at[:, 0], at[:, 1], np.zeros(len(at)))
    seen = np.array(list(TOPS.values()))
    miss = np.linalg.norm(cam.project(points)[0] - seen, axis=1).mean() / np.sqrt(PIECE_PX)
    return dataclasses.replace(cam, marks=len(seen), miss=round(float(miss), 4), points=tuple(map(tuple, np.hstack([points, seen]))))


def rail_wires() -> list[wires.Wire]:
    """The near and the far rail's middle lines, end to end."""
    half = np.array(RAIL)
    line = np.vstack([half[:0:-1] * [-1, 1], half])
    return [wires.Wire(name, line * [1, side], width=RAIL_W, height=1.6, smooth=0.003)
            for name, side in (('near', 1), ('far', -1))]


def along(s: np.ndarray, table: list) -> np.ndarray:
    """A table of (|s|, value) as one smooth line that never overshoots; flat past its ends."""
    from scipy.interpolate import PchipInterpolator
    x, y = np.array(table).T
    return PchipInterpolator(x, y)(np.clip(s, x[0], x[-1]))


def swept(rings: np.ndarray) -> m3d.Manifold:
    """The solid through sections of the same corners, (n, m, 3), capped flat at both ends."""
    n, m = rings.shape[:2]
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing='ij')
    q = [(i + di) * m + (j + dj) % m for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1))]
    faces = [np.stack([q[0], q[1], q[2]], -1).reshape(-1, 3), np.stack([q[0], q[2], q[3]], -1).reshape(-1, 3)]
    verts = np.vstack([rings.reshape(-1, 3), rings[0].mean(0), rings[-1].mean(0)])
    k = np.arange(m)
    faces += [np.stack([np.full(m, n * m), k, (k + 1) % m], -1),
              np.stack([np.full(m, n * m + 1), (n - 1) * m + (k + 1) % m, (n - 1) * m + k], -1)]
    mesh = trimesh.Trimesh(verts, np.vstack(faces), process=False)
    if mesh.volume < 0:
        mesh.invert()
    return seats.trimesh_to_manifold(mesh)


def arc(middle, radii, start: float, stop: float, n: int) -> np.ndarray:
    a = np.radians(np.linspace(start, stop, n))
    return np.stack([middle[0] + radii[0] * np.cos(a), middle[1] + radii[1] * np.sin(a)], -1)


def rail_section(width: float, low: float, high: float) -> np.ndarray:
    """(across, radius): flat side walls under one dome."""
    w, c = width / 2, HEEL
    dome = min(DOME, width)
    wall = np.linspace(high - dome, low + c, 9)[1:-1]            # rows down the walls keep their shading apart from the dome's
    return np.vstack([arc((0, high - dome), (w, dome), 0, 180, 65), np.stack([np.full(7, -w), wall], -1),
                      arc((-w + c, low + c), (c, c), 180, 270, 10), arc((w - c, low + c), (c, c), 270, 360, 10),
                      np.stack([np.full(7, w), wall[::-1]], -1)])


def rail(side: int) -> m3d.Manifold:
    """The near (1) or far (-1) rail. At one shoulder it runs on over the other rail and ends in the photo's pointed
    tongue on the band; at the other it dips under."""
    line = next(w for w in rail_wires() if (w.name == 'near') == (side > 0)).curve()[:, :2]
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    at = np.linspace(0, far[-1], int(far[-1] / RAIL_STEP) + 1)
    s, v = (CubicSpline(far, c) for c in line.T)
    t = np.stack([s(at, 1), v(at, 1)], -1)
    t /= np.linalg.norm(t, axis=1)[:, None]
    under = np.where(s(at) * side > 0, along(np.abs(s(at)), DIP), 0.0)
    low, high, width = (along(np.abs(s(at)), q) for q in (RAIL_IN, RAIL_OUT, RAIL_WIDE))
    rings = []
    for k in range(len(at)):
        q = rail_section(width[k], low[k], high[k] - under[k])
        rings.append(CHART.place(s(at[k]) - q[:, 0] * t[k, 1], v(at[k]) + q[:, 0] * t[k, 0], q[:, 1] - CHART.r))
    return swept(np.array(rings))


@dataclass(frozen=True)
class SplitShank:
    """The band and its two rails, exact: no grid, so every edge is one clean line."""
    light: bool = False

    def thick(self, a: float) -> float:
        """The band's thickness at this angle from the head."""
        t = BACK_T + (BAND_T - BACK_T) * (1 + np.cos(a)) / 2
        return max(SHANK_LEAST, t * (1 - along(self.far(a), SLIM))) if self.light else t

    @staticmethod
    def far(a: float) -> float:
        """|s| at this angle from the head."""
        return CHART.r * min(a, 2 * np.pi - a)

    def plain(self) -> dict:
        """Order's plain_arc_deg and plain_section: the band alone, from the bottom to where the rails end on it."""
        arc_deg = 180.0 - np.degrees((RAIL[-1][0] + 0.2) / CHART.r)
        return {'plain_arc_deg': round(float(arc_deg), 1),
                'plain_section': tuple((float(d), round(float(self.thick(np.pi - np.radians(d))), 4)) for d in range(0, 181, 5))}

    def band(self) -> m3d.Manifold:
        r_in, rings = BORE / 2, []
        first = BAND_FROM / CHART.r
        for a in np.linspace(first, 2 * np.pi - first, 480):
            r, far = r_in + self.thick(a), self.far(a)
            w, c = BAND_W / 2 + along(far, FLARE), along(far, BAND_EDGE)
            q = np.vstack([arc((w - c, r - c), (c, c), 0, 90, 12), arc((-w + c, r - c), (c, c), 90, 180, 12),
                           [(-w, r_in - 0.3), (w, r_in - 0.3)]])
            rings.append(np.stack([q[:, 1] * np.sin(a), q[:, 0], q[:, 1] * np.cos(a)], -1))
        return swept(np.array(rings))

    def solid(self) -> m3d.Manifold:
        return self.band() + rail(1) + rail(-1) - wires.finger_hole(BORE)


def radial(s: float, v: float, r: float) -> np.ndarray:
    """Frame at radius r standing straight out of the finger; s is mm of arc at the prongs' tops."""
    tips = trace.Finger(TIPS)
    return seats.frame_at(tips.place(s, v, r - TIPS), tips.normal(s, v), (0.0, 1.0, 0.0))


def prong_places() -> list[tuple[float, float]]:
    """(s, v) of the 6 x 6 prongs: a square standing on its corner along the finger."""
    k = np.arange(6) - 2.5
    return [(STEP[0] * (i + j), STEP[1] * (i - j)) for i in k for j in k]


def stone_places() -> list[tuple[float, float]]:
    """(s, v) of the 13 seats: every other cell of the prongs' square, its four corners among them."""
    k = range(-2, 3)
    return [(STEP[0] * (i + j), STEP[1] * (i - j)) for i in k for j in k if (i + j) % 2 == 0]


def cluster() -> tuple[seats.Setting, list[export.Stone], list[m3d.Manifold]]:
    """Exact cups, seats and prongs as cast, the stones, and the beads that the setter raises from the prongs over them.
    The cups end 0.1 under the prongs' tops, as in the photo, so each stone is sunk into its cup, table and all, and
    goes straight down past the four prongs; then a bead is pushed over it from the inner edge of each."""
    foot = TIPS - PRONG_LONG
    plane = TIPS - TIP_OVER - seats.girdle_top(STONE)            # the seats' ledge
    cup = m3d.Manifold.cylinder(TIPS - RIM_UNDER - foot - seats.RULES['prong_embed'], CUP / 2, CUP / 2, ROUND)
    cup = cup.translate((0, 0, foot + seats.RULES['prong_embed'] - plane))   # they end above the prongs' feet, as in the photo
    cut = seats.cq_to_manifold(seats.round_seat_cutter(STONE, plane - foot + 0.2, HOLE / STONE), *seats.MELEE_TESS)
    way = m3d.Manifold.cylinder(1.0, STONE / 2 + PATH, STONE / 2 + PATH, ROUND).translate((0, 0, seats.girdle_height(STONE)))
    pin = m3d.Manifold.cylinder(PRONG_LONG, PRONG / 2, PRONG / 2, ROUND).translate((0, 0, foot - plane))
    bead = m3d.Manifold.sphere(BEAD_R, ROUND).translate((0, 0, seats.girdle_top(STONE) + BEAD_UP))
    setting = seats.Setting('cluster', STONE, meta={'rim': plane, 'tip': TIPS - plane})
    prongs = [(np.array(at), seats.place(pin, radial(*at, plane))) for at in prong_places()]
    setting.bases = [p for _, p in prongs]
    gems, raised = [], []
    up = seats.girdle_height(STONE) + seats.GEM['girdle'] * STONE / 2       # export places a stone by its girdle's middle
    for at in stone_places():
        f = radial(*at, plane)
        setting.bases.append(seats.place(cup, f))
        setting.cutters += [seats.place(cut, f), seats.place(way, f)]
        setting.stones.append(seats.StoneSlot(STONE, f, 'seat'))
        gems.append(export.Stone('round', (STONE,), tuple(f[:3, 3] + up * f[:3, 2]), tuple(f[:3, 2]), 'prong'))
        for to, _ in prongs:
            side = to - at
            if np.linalg.norm(side) < 1.2 * STEP[0]:             # its own four
                x, y = BEAD_OUT * side / np.linalg.norm(side)    # f's x runs along s, its y along the finger
                raised.append(seats.place(bead.translate((x, y, 0)), f))
    return setting, gems, raised


def ties() -> list[m3d.Manifold]:
    """In the photo the two end prongs only bite 0.1 mm into the rails: a low block behind each makes it a real joint."""
    v_prong, v_rail = 5 * STEP[1], RAIL[0][1]
    block = m3d.CrossSection.circle(TIE_W / 2, 96)
    long = (block + block.translate((0.0, v_rail - v_prong))).hull()
    one = m3d.Manifold.extrude(long, TIE_HIGH - TIE_LOW).translate((0.0, v_prong, TIE_LOW))
    return [one, one.mirror((0.0, 1.0, 0.0))]


def order(light: bool = False) -> checklist.Order:
    return checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=BORE, design='ring008', **SplitShank(light).plain())


def metal_and_stones(light: bool = False) -> tuple:
    """(as cast, with the stones held, stones, its two elements' own metal)"""
    setting, gems, raised = cluster()
    man = seats.apply_settings(SplitShank(light).solid() + ties()[0] + ties()[1], [setting], max_faces=None)
    # crossings a hair apart would weld shut when the STL is read, and the exporter then rods them: closed here first
    cast = wires.one_body(seats.manifold_to_trimesh(man))
    held = seats.trimesh_to_manifold(cast) + m3d.Manifold.batch_boolean(raised, m3d.OpType.Add)
    # the plain band is what of it lies past the rails; the rest of the ring is the eye with its cluster
    whole = seats.trimesh_to_manifold(cast)
    low = whole.trim_by_plane((0, 0, -1), -CHART.r * float(np.cos(SLIM[0][0] / CHART.r)))
    parts = (('shank.plain', seats.manifold_to_trimesh(low)), ('head.cluster', seats.manifold_to_trimesh(whole - low)))
    return cast, seats.manifold_to_trimesh(held), gems, parts


def build(photo, light: bool = False) -> Piece:
    """The piece from its photo alone (engine/bench/piece.py)."""
    own_photo(photo, MARK)
    cam = photo_camera()
    cast, held, gems, parts = metal_and_stones(light)
    return Piece(cast, gems, order(light), cam, [final_check.ReadStones('accent', 'round', STONES_SEEN, STONE)],
                 as_set=held, element_metal=parts)


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    metal, cam = piece.metal, piece.camera
    print('camera', cam.overlap, cam.band)
    look.wires_over(photo, cam, CHART, rail_wires()).save(out / 'wires.png')
    over = look.outline(photo, cam, metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones, as_set=piece.as_set)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(piece.as_set, look.gems(piece.stones), cam, out / 'views', 'yellow')
    # the photo shows the mount without its stones, so the picture beside it does too; the free views show them set
    views |= look.render(metal, [], cam, out / 'mount', 'yellow', views=('photo',))
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
