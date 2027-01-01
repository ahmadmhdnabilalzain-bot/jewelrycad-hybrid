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
from scipy.ndimage import gaussian_filter1d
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
SHOULDER = [(6.0, 0.42), (7.0, 0.40), (8.0, 0.385), (9.0, 0.315), (10.0, 0.19), (11.0, 0.075), (12.5, 0.0)]   # |s|, the left
#                                                 shoulder's top over the band's: fuller, by its outline on the photo
PLAIN_FROM = 12.7                               # |s| past which nothing but the plain band is left
EDGE = [(0, 0.04), (7.0, 0.05), (8.6, 0.06), (10.5, 0.18)]   # radius of the outer edges: no light runs along them on the photo

# --- the rails (s, v of the middle line for a quarter; the photo shows both mirror symmetries within 0.1 mm)
RAIL = [(0.0, 4.21), (1.0, 4.17), (2.0, 3.92), (3.0, 3.36), (4.0, 2.46), (5.0, 1.55), (6.0, 0.80), (7.0, 0.36),
        (8.0, 0.14), (9.1, 0.02), (11.0, 0.0)]   # the highlights end at |s| = 9.1, in the band
RAIL_W = 1.08                                   # 1.11 across the finger at the middle, 1.05 square to the slope
OUTER = [(7.3, 0.83), (7.9, 0.675), (8.6, 0.57), (9.4, 0.52), (10.4, 0.51)]   # |v| of the outer wall once the rails have joined: one
#                                                 smooth wall from rail to band
RAIL_IN = [(0, 8.90), (5.4, 8.90), (7.3, 8.40), (11.0, 8.40)]       # radius of the underside; under 8.675 the bore cuts it
RAIL_OUT = [(0, 10.58), (1.4, 10.50), (7.4, 10.46), (8.5, 10.32), (9.2, 10.10), (9.7, 9.99)]   # radius of the crown, off the outline of
#                                                 both shoulders; at 0 it passes over the end prongs' outer edge
BEAD_FALL = [(0, 0.10), (0.5, 0.12), (1.6, 0.27), (7.0, 0.27)]   # the round bead falls this far to its edges (on the photo gold
#                                                 turns to flat wall at 10.20 to 10.35), and passes over the end prongs at 0
SIDE_FALL = [(0, 0.20), (3.0, 0.27), (7.0, 0.27)]   # ... and to its outer edge: one even line (it swelled 0.25 with the other edge)
BEVEL_W, BEVEL_DROP, HEEL = 0.29, 0.19, 0.15    # outside the bead a plain slope of 33 degrees to the wall: it shows past the far
#                                                 rail's crown as a strip of 0.2 all along. HEEL: inner corners
INNER = [(4.5, 1.17), (5.1, 0.62), (5.45, 0.36), (5.75, 0.18), (6.0, 0.05), (6.3, 0.0)]   # |v| of the eye's wall near the fork
# The four ends of the beads, |s| and |v| of their inner and outer edge where they leave the rail's own, read on the photo at the
# radius of the shoulder they run out on. s > 0 is the photo's left.
ENDS = {('near', 1): ([(5.5, 0.30), (5.9, 0.12), (6.45, 0.10)], [(5.23, 1.41), (5.85, 0.80), (6.2, 0.45), (6.45, 0.34)]),
        ('far', 1): ([(5.5, 0.30), (5.8, 0.14), (6.3, 0.13), (6.95, 0.13)], [(5.92, 1.12), (6.55, 0.63), (6.95, 0.38)]),
        # its outer edge bends into the line of the near bead's tail and runs on beside it: one ridge from rail to band
        ('far', -1): ([(5.6, 0.24), (6.0, 0.07), (6.5, 0.07), (7.0, 0.10), (7.6, 0.07), (8.3, 0.07)],
                      [(5.4, 1.52), (6.0, 1.13), (6.5, 0.83), (6.9, 0.62), (7.3, 0.48), (7.7, 0.40), (8.3, 0.36)]),
        # this one runs over the far rail and on along the band
        ('near', -1): ([(5.5, 0.34), (5.83, 0.13), (6.4, -0.05), (7.0, -0.20), (7.5, -0.26), (7.9, -0.26), (8.5, -0.20), (9.1, -0.16)], [(5.4, 1.38), (5.98, 0.94), (6.45, 0.62), (7.0, 0.38), (7.5, 0.26), (8.05, 0.21), (8.6, 0.17),
                                      (9.1, 0.16)])}
TAIL = [(7.3, 0.38), (8.0, 0.29), (8.5, 0.20), (9.1, 0.14)]   # how high that one stands over the band
PROUD, CAP = 0.13, 0.14                         # mm the four ends stand over the shoulder up to their blunt round end, and that round's length
EASE, LINES_AT = 0.25, np.linspace(0, 32, 3201)   # mm: how far a kink in a table is spread
SWEEP_STEP = 0.05, 0.12                              # between sections, mm: on the rails and shoulders, and on the band

# --- the cluster
TIPS = 10.50                                    # radius of the prongs' flat tops (their square is centred at this one)
STEP = (0.71, 0.69)                             # half the diagonal of a cell round and along the finger, mm at TIPS: the
#                                                 square's corners read 3.55 and 3.46, five steps out
PRONG = 0.68                                    # 21.5 px across at 31.7 px/mm
PRONG_LONG = 1.25                               # five front prongs, top to foot, all standing radially (1.16-1.28)
CUP = 1.26                                      # the cups' outside (photo 1.14): 0.26 of wall round the stone's way in
RIM_UNDER = 0.10                                # the cups' flat tops lie this far under the prongs': a line of 2 to 3 px
STONE = 0.70                                    # a decision (the photo shows the mount empty, its holes plain 0.62): between that and the
#                                                 smallest round melee a big house lists, 0.60 (calibrated_sizes.csv MEL-163)
HOLE = 0.50                                     # light hole under the stone; leaves a ledge of 0.10 all round to bear on
TIP_OVER = 0.27                                 # prong tops over the girdle's top, seats.RULES bead_protrusion_ratio x stone:
#                                                 what the setter raises over the stone; its table lies 0.06 under the cup's top
PATH = 0.03                                     # the stone's way down is this much wider than the girdle, per side: at 0.02 it only
#                                                 touched the posts beside it and left slivers of 0.1 there
BEAD_R, BEAD_OUT, BEAD_UP = 0.115, 0.34, 0.11   # the raised bead: radius, from the stone's axis, over the girdle's top
CUT_DEEP, CUT_LEAN = 0.17, 15.0                  # the graver's facet at the post's rim, on the stone's side: each grain's metal comes from there,
#                                                 and the middle of the post's top stays flat; mm down, degrees off upright
ROUND = 128                                     # sides of a round prong or cup: 2.8 degrees each
PIECE_PX = 89001                                # of the photo that are metal
STONES_SEEN = 13                                # empty seats counted on the photo: 1, 3, 5, 3, 1 across the square
TIE_W, TIE_LOW, TIE_HIGH = 0.66, 9.25, 10.20    # the tie from each end prong into its rail: width, radii
TIE_ROUND = 0.10                                # the fillet between tie and rail: small, a larger one shows as a pointed shelf beside the post
END_TIP = 10.46                                 # the two end prongs' tops, a hair lower: the rail's crown cuts across them, as in the photo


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
    x, y = np.array(table, float).T
    if x[0] == 0:                                                # the same on both sides of the middle: no kink there
        x, y = np.r_[-x[:0:-1], x], np.r_[y[:0:-1], y]
    return PchipInterpolator(x, y)(np.clip(s, x[0], x[-1]))


def looped(rings: np.ndarray) -> m3d.Manifold:
    """The solid through sections of the same corners that come back to the first one."""
    n, m = rings.shape[:2]
    i, j = np.meshgrid(np.arange(n), np.arange(m), indexing='ij')
    q = [((i + di) % n) * m + (j + dj) % m for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1))]
    mesh = trimesh.Trimesh(rings.reshape(-1, 3), np.vstack([np.stack([q[0], q[1], q[2]], -1).reshape(-1, 3),
                                                            np.stack([q[0], q[2], q[3]], -1).reshape(-1, 3)]), process=False)
    if mesh.volume < 0:
        mesh.invert()
    return seats.trimesh_to_manifold(mesh)


def arc(middle, radii, start: float, stop: float, n: int) -> np.ndarray:
    a = np.radians(np.linspace(start, stop, n))
    return np.stack([middle[0] + radii[0] * np.cos(a), middle[1] + radii[1] * np.sin(a)], -1)


def smooth(s: float, a: float, b: float) -> float:
    k = float(np.clip((s - a) / (b - a), 0, 1))
    return k * k * k * (k * (6 * k - 15) + 10)


def blunt(v: float) -> float:
    """The inner wall's |v|, closed where the fork of the rails is narrower than some 0.2, and opening from there at once as the
    round end of a slot: two walls that part slowly leave a slit that fills by chance."""
    return v * float(np.sqrt(np.clip((v - 0.08) / 0.05, 0, 1))) if v > 0 else v


def profile(inner: float, bead: tuple, bevel: float, outer: float, low: float, top: float, high: float, side: float, wall: float,
            round_out: float, sunk: float = 0.0, soft: float = 0.0) -> np.ndarray:
    """(v, radius) of one half of the shank, cut square to the finger's turn: up at `inner`, along the plain top, over the round
    bead between its two edges, along to where the bevel starts, down it to the outer wall at `wall`, and round the underside.
    side: the plain top's height outside the bead. soft: how far that bevel is a round instead of a plain slope. Always the same number of corners."""
    a = np.radians(np.linspace(180, 0, 65))
    v0, v1 = bead
    dome = np.stack([(v0 + v1) / 2 + (v1 - v0) / 2 * np.cos(a), np.where(a > np.pi / 2, top, side) + (high - np.where(a > np.pi / 2, top, side)) * np.sin(a)], -1)
    dome[:20, 1] -= sunk * np.linspace(1, 0, 20)                 # an edge that lies in the other half's top
    line = lambda p, q, n: np.linspace(p, q, n + 2)[1:-1]
    c, h = round_out, HEEL
    shelf = line(dome[-1], (bevel, side), 7)
    slope = line((bevel, side), (outer - c, wall), 9)
    u = np.arange(1, 10) / 10
    slope[:, 1] += soft * (side - wall) * (np.cos(np.pi / 2 * u) - 1 + u)
    rim = arc((outer - c, wall - c), (c, c), 90, 0, 19)
    down = np.stack([np.full(7, outer), np.linspace(wall - c, low + h, 9)[1:-1]], -1)
    k = float(np.clip(inner / h, 0, 1))                          # no round heel where the two halves meet
    foot = np.stack([np.full(21, inner), np.linspace(low, low + h, 21)], -1)
    heel = k * arc((inner + h, low + h), (h, h), 270, 180, 21) + (1 - k) * foot
    up_in = np.stack([np.full(7, inner), np.linspace(low + h, top - sunk, 9)[1:-1]], -1)
    plain = line((inner, top - sunk), dome[0], 7)
    return np.vstack([dome, shelf, [(bevel, side)], slope, rim, down, arc((outer - h, low + h), (h, h), 0, -90, 21), heel, up_in,
                      [(inner, top - sunk)], plain])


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
        arc_deg = 180.0 - np.degrees(PLAIN_FROM / CHART.r)
        return {'plain_arc_deg': round(float(arc_deg), 1),
                'plain_section': tuple((float(d), round(float(self.thick(np.pi - np.radians(d))), 4)) for d in range(0, 181, 5))}

    def half(self, near: bool) -> m3d.Manifold:
        """The near rail with the near half of the band, or the far ones: one sweep right round the finger with no seam. The two
        meet on the middle plane with the same corners. s > 0 is the photo's left."""
        line = next(w for w in rail_wires() if w.name == 'near').curve()[:, :2]
        middle = CubicSpline(line[:, 0], line[:, 1])
        slant = lambda d: float(np.hypot(1, middle(d, 1)))       # the section stands aslant on a rail that runs aslant
        rows = [(d, float(middle(d)) + RAIL_W / 2 * slant(d)) for d in np.arange(0, 6.7, 0.3)]
        walls, eye = rows + OUTER, [(d, float(middle(d)) - RAIL_W / 2 * slant(d)) for d in np.arange(0, 4.3, 0.3)] + INNER
        edges = {}
        for side in (1, -1):
            within, beyond = ENDS['near' if near else 'far', side]
            plain = np.arange(0, 4.6, 0.3)
            edges[side] = ([(d, float(along(d, eye))) for d in np.arange(0, within[0][0] - 0.2, 0.3)] + within,
                           [(d, float(along(d, walls)) - BEVEL_W * slant(d)) for d in plain if d < 4.3] + beyond)
        end = np.pi * CHART.r
        half = np.r_[np.arange(0, 10.8, SWEEP_STEP[0]), np.linspace(10.8, end, int((end - 10.8) / SWEEP_STEP[1]))]
        half = np.unique(np.r_[half, [e[-1][0] - CAP * (1 - np.sin(u)) for _, e in ENDS.values() for u in np.linspace(0, np.pi / 2, 16)]].round(6))
        rings = []
        for side in (-1, 1):
            lines = self.lines(near, side, eye, walls, edges[side], slant)
            for d in half[:0:-1] if side < 0 else half[:-1]:
                inner, left, right, bevel, top, high, out, wall, sunk = (float(np.interp(d, LINES_AT, x)) for x in lines)
                q = profile(inner, (left, right), bevel, float(along(d, walls)), float(along(d, RAIL_IN)), top, high, out, wall,
                            float(along(d, EDGE)), sunk, smooth(d, 4.6, 6.0))
                a = side * d / CHART.r
                rings.append(np.stack([q[:, 1] * np.sin(a), q[:, 0] * (1 if near else -1), q[:, 1] * np.cos(a)], -1))
        return looped(np.array(rings))

    def lines(self, near: bool, side: int, eye: list, walls: list, edges: tuple, slant) -> tuple:
        """What `profile` takes, along the whole shank at LINES_AT, each as one smooth line: no kink where one table ends."""
        d = LINES_AT
        slants = np.array([slant(x) for x in np.minimum(d, 9.7)])
        ease = lambda y: gaussian_filter1d(y, EASE / (d[1] - d[0]), mode='nearest')
        k5 = lambda a, b: np.array([smooth(x, a, b) for x in d])
        outer, last = along(d, walls), edges[1][-1][0]
        band = BORE / 2 + np.array([self.thick(x / CHART.r) for x in d]) + (along(d, SHOULDER) if side > 0 else 0.0)
        # the plain top that both halves share: at the beads' edges on the rails, the shoulder's own where the rails have joined
        k, crown = k5(5.0, 6.9 if side > 0 else 7.3), along(d, RAIL_OUT)
        top = (1 - k) * (crown - along(d, BEAD_FALL)) + k * band
        level = (1 - k) * (np.minimum(crown, RAIL_OUT[1][1]) - along(d, SIDE_FALL)) + k * band     # outside the bead: one even edge
        inner = np.array([blunt(max(0.0, x)) for x in ease(along(d, eye))])
        fade = k5(5.2, 8.0)
        bevel = (1 - fade) * (outer - BEVEL_W * slants) + fade * (outer - along(d, EDGE) - 0.01)
        left, right = ease(along(d, edges[0])), np.minimum(ease(along(d, edges[1])), bevel)
        rise = np.maximum(crown - top, 0.0)
        if near and side < 0:                                    # this one stands over the far rail and on over the band
            rise = np.where(d > 7.3, along(d, TAIL), rise)
        wide = np.maximum(right - left, 0.0)
        full = 0.55 - (0.0 if near or side > 0 else 0.37) * k5(6.6, 7.6)     # low beside the tail: its foot must stay open for a printer
        rise = ease(np.minimum(rise, full * wide / slants))
        rise = ease(np.maximum(rise, PROUD * k5(last - 1.1, last - 0.3)))
        cap = np.sqrt(np.clip(1 - np.clip((d - last + CAP) / CAP, 0, 1) ** 2, 0, 1))     # the blunt round end, in plan and in height
        middle = (left + right) / 2
        left, right, rise = middle - wide / 2 * cap, middle + wide / 2 * cap, rise * cap
        sunk = 0.03 * np.clip(-left / 0.05, 0, 1)
        past = d > last
        over = (left < 0) & ~past
        inner = np.where(over, left, inner)
        left, right = np.where(over, left, np.maximum(left, inner + 0.001)), np.maximum(right, left + 0.01)
        return inner, left, right, bevel, top, top + rise, level, level - BEVEL_DROP * (1 - fade), np.where(past, 0.0, sunk)

    def solid(self) -> m3d.Manifold:
        return self.half(True) + self.half(False) - wires.finger_hole(BORE)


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


def cluster() -> tuple[seats.Setting, list[export.Stone], list[m3d.Manifold], list[np.ndarray]]:
    """Exact cups, seats and prongs as cast, the stones, and the beads that the setter raises from the prongs over them.
    The cups end 0.1 under the prongs' tops, as in the photo, so each stone is sunk into its cup, table and all, and
    goes straight down past the four prongs; then a bead is pushed over it from the inner edge of each."""
    foot = TIPS - PRONG_LONG
    plane = TIPS - TIP_OVER - seats.girdle_top(STONE)            # the seats' ledge
    cup = m3d.Manifold.cylinder(TIPS - RIM_UNDER - foot - seats.RULES['prong_embed'], CUP / 2, CUP / 2, ROUND)
    cup = cup.translate((0, 0, foot + seats.RULES['prong_embed'] - plane))   # they end above the prongs' feet, as in the photo
    cut = seats.cq_to_manifold(seats.round_seat_cutter(STONE, plane - foot + 0.2, HOLE / STONE), *seats.MELEE_TESS)
    low = seats.girdle_height(STONE)                             # from the girdle up; cut lower it left a notch round each bearing
    way = (m3d.Manifold.cylinder(PATH, STONE / 2, STONE / 2 + PATH, ROUND).translate((0, 0, low))
           + m3d.Manifold.cylinder(1.0, STONE / 2 + PATH, STONE / 2 + PATH, ROUND).translate((0, 0, low + PATH)))
    pin = m3d.Manifold.cylinder(PRONG_LONG, PRONG / 2, PRONG / 2, ROUND).translate((0, 0, foot - plane))
    bead = m3d.Manifold.sphere(BEAD_R, ROUND).translate((0, 0, seats.girdle_top(STONE) + BEAD_UP))
    setting = seats.Setting('cluster', STONE, meta={'rim': plane, 'tip': TIPS - plane})
    end = pin.trim_by_plane((0, 0, -1), plane - END_TIP)
    prongs = [(np.array(at), seats.place(end if abs(at[1]) > 4.9 * STEP[1] else pin, radial(*at, plane)))
              for at in prong_places()]
    setting.bases = [p for _, p in prongs]
    gems, raised, behind = [], [], []                            # behind: the post's frame, x towards its stone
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
                post = radial(*to, END_TIP if abs(to[1]) > 4.9 * STEP[1] else TIPS)
                x, y, _ = f[:3, :3].T @ (post[:3, 3] - f[:3, 3])
                x, y = BEAD_OUT * np.array([x, y]) / np.hypot(x, y)
                raised.append(seats.place(bead.translate((x, y, 0)), f))
                out = f[:3, 3] - post[:3, 3]
                out -= (out @ post[:3, 2]) * post[:3, 2]
                out /= np.linalg.norm(out)
                behind.append(np.vstack([np.c_[out, np.cross(post[:3, 2], out), post[:3, 2], post[:3, 3]], [0, 0, 0, 1]]))
    return setting, gems, raised, behind


def grains(cast: m3d.Manifold, raised: list, behind: list) -> m3d.Manifold:
    """The setter's work: a grain over the stone from each post, raised out of a facet cut at that post's rim beside the stone.
    Nothing is added: each facet is as wide as its grain takes, and the middle of the post stays flat and polished."""
    post = m3d.Manifold.cylinder(1.0, PRONG / 2 + 0.001, PRONG / 2 + 0.001, ROUND).translate((0, 0, -CUT_DEEP))
    block = m3d.Manifold.cube((1.0, 2.0, 2.0)).translate((0, -1.0, -1.0)).rotate((0, CUT_LEAN, 0))     # leans out towards its foot
    done = []
    for grain, frame in zip(raised, behind):
        need, low, high = (grain - cast).volume(), 0.0, PRONG / 2 + 0.1
        for _ in range(18):
            at = (low + high) / 2
            cut = seats.place(post ^ block.translate((at, 0, 0)), frame)
            low, high = (at, high) if ((cut ^ cast) - grain).volume() > need else (low, at)
        if abs(((cut ^ cast) - grain).volume() - need) > 1e-4:
            raise ValueError(f'the post at {frame[:3, 3].round(2)} has not the metal for its grain')
        done.append(cut)
    return (cast - m3d.Manifold.batch_boolean(done, m3d.OpType.Add)) + m3d.Manifold.batch_boolean(raised, m3d.OpType.Add)


def ties() -> list[m3d.Manifold]:
    """In the photo the two end prongs only bite 0.1 mm into the rails: a low block behind each makes it a real joint."""
    v_prong, v_rail = 5 * STEP[1], RAIL[0][1]
    block = m3d.CrossSection.circle(TIE_W / 2, 96)
    long = (block + block.translate((0.0, v_rail - v_prong))).hull()
    rail = m3d.CrossSection.square((3.0, 0.5), True).translate((0.0, v_rail - v_prong - RAIL_W / 2 + 0.27))   # 0.02 inside the rail's wall: the
    #                                                                    fillets run out nearly flat on it
    long = (long + rail).offset(TIE_ROUND, m3d.JoinType.Round, 2.0, 96).offset(-TIE_ROUND, m3d.JoinType.Round, 2.0, 96)
    long = long ^ m3d.CrossSection.square((2.0, 2.0), True).translate((0.0, v_rail - v_prong - 0.8))
    one = m3d.Manifold.extrude(long, TIE_HIGH - TIE_LOW).translate((0.0, v_prong, TIE_LOW))
    return [one, one.mirror((0.0, 1.0, 0.0))]


def order(light: bool = False) -> checklist.Order:
    return checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=BORE, design='ring008', **SplitShank(light).plain())


def metal_and_stones(light: bool = False) -> tuple:
    """(as cast, with the stones held, stones, its two elements' own metal)"""
    setting, gems, raised, behind = cluster()
    man = seats.apply_settings(SplitShank(light).solid() + ties()[0] + ties()[1], [setting], max_faces=None)
    # crossings a hair apart would weld shut when the STL is read, and the exporter then rods them: closed here first
    cast = wires.one_body(seats.manifold_to_trimesh(man))
    held = grains(seats.trimesh_to_manifold(cast), raised, behind)
    # the plain band is what of it lies past the rails; the rest of the ring is the eye with its cluster
    whole = seats.trimesh_to_manifold(cast)
    low = whole.trim_by_plane((0, 0, -1), -CHART.r * float(np.cos(SLIM[0][0] / CHART.r)))
    parts = (('shank.plain', seats.manifold_to_trimesh(low)), ('head.cluster', seats.manifold_to_trimesh(whole - low)))
    return cast, seats.manifold_to_trimesh(held), gems, parts


BENCH = ('Grains raised by the setter with graver and beading tool, four a stone, each out of a facet cut at the '
         'rim of the post beside the stone: leave the middle of every post flat and polish it; no pusher. In the casting nothing '
         'holds the stones yet. Tightest: stones 2 and 10, at the two ends of the field; the setter lines of the sheet name any other.',
         'The slots between the outer posts are about 0.25 mm wide: clean them by hand, so that none stays filled by chance.',
         'The lip round each seat is 0.25 mm thick between the posts and about 0.25 high, with 0.38 below it and the posts behind it: go easy there.',
         'Finish: satin shoulders and rail walls, the two beads and the tops of the posts polished bright.',
         'The band is 1.05 thick at the back and 1.02 wide, a little heavier than the photo shows: under 1.0 a worn ring bends.')


def build(photo, light: bool = False) -> Piece:
    """The piece from its photo alone (engine/bench/piece.py)."""
    own_photo(photo, MARK)
    cam = photo_camera()
    cast, held, gems, parts = metal_and_stones(light)
    return Piece(cast, gems, order(light), cam, [final_check.ReadStones('accent', 'round', STONES_SEEN, STONE)],
                 as_set=held, element_metal=parts, remarks=BENCH)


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
