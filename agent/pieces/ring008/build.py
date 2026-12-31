"""ring008 from its one photo: an open eye between two rails that split from a thin band, and in it a checkerboard of
thirteen round seats held by a square of thirty-six flat-topped prongs, bent round the finger (US 7, 18k yellow).

    python agent/pieces/ring008/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (ring008.input.png of the known set) or is a named trade rule. The camera comes from
the band's outline; the prongs' place, pitch and height from their thirty-six tops (2 px rms, worst 5); the rails from their
four edges, which agree left with right and near with far only at the radii used here.
"""
from __future__ import annotations

import dataclasses
import sys
from dataclasses import dataclass
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import final_check
import seats
from bench import camera, checklist, look, trace, wires
from bench.piece import Piece

BORE = 17.35                                    # US 7: the order gave no size
CHART = trace.Finger(10.0)                      # s: mm of arc at this radius from the head's middle, v: along the finger

# --- the camera, photo px
FOOT, TOP = (295, 250), (293, 232)              # the cluster's middle: the prongs there lean this way
FINGER_HOLE = (302, 341, 251, 74, 26.9)         # the finger hole as an ellipse: middle, half axes, degrees; its lower
#                                                 edge is seen, the rails hide the upper one
HEAD_EDGE = [(0, 250), (100, 260), (120, 280), (140, 312), (160, 338), (180, 356), (200, 372), (230, 385), (260, 402),
             (300, 412), (340, 420), (440, 420), (480, 440), (606, 440)]   # above this line is not plain band
HEAD_TURN_DEG = 0.8                             # left and right halves of the rails agree when turned this much
HEAD_ALONG = 0.04                               # mm along the finger: shared between the head (0.07) and the band (0)

# --- the band
BAND_W = 1.05                                   # photo 0.66: the solid shank floor is 1.0 (CHECKLIST)
BAND_T, BACK_T = 1.42, 1.05                     # off the outline: 1.36 where the rails end, 1.2 at the sides, 0.93 at the
#                                                 back: the floor again
BAND_FROM = 7.3                                 # |s| where the band starts, buried in the joined rails

# --- the rails (s, v of the middle line for a quarter; the photo shows both mirror symmetries within 0.1 mm)
RAIL = [(0.0, 4.21), (1.0, 4.17), (2.0, 3.92), (3.0, 3.36), (4.0, 2.46), (5.0, 1.55), (6.0, 0.80), (7.0, 0.36),
        (8.0, 0.14), (9.1, 0.02), (11.0, 0.0)]   # the highlights end at |s| = 9.1, in the band
RAIL_W = 1.08                                   # 1.11 across the finger at the middle, 1.05 square to the slope
RAIL_WIDE = [(0, RAIL_W), (7.8, RAIL_W), (9.3, 0.85), (11.0, 0.50)]   # they end in a point on the band
RAIL_IN = [(0, 8.90), (5.4, 8.90), (7.3, 8.40), (11.0, 8.40)]       # radius of the underside; under 8.675 the bore cuts it
RAIL_OUT = [(0, 10.50), (7.4, 10.46), (8.5, 10.32), (9.5, 10.02), (11.0, 9.40)]  # radius of the crown, off the outline of
#                                                 both shoulders; level with the prongs' tops, a step down at |s| = 9
CROWN, HEEL = 0.46, 0.15                        # corner radii: gold turns to flat side wall 0.4 below the crown

# --- the cluster
TIPS = 10.50                                    # radius of the prongs' flat tops (their square is centred at this one)
STEP = (0.71, 0.69)                             # half the diagonal of a cell round and along the finger, mm at TIPS: the
#                                                 square's corners read 3.55 and 3.46, five steps out
PRONG = 0.68                                    # 21.5 px across at 31.7 px/mm
PRONG_LONG = 1.25                               # five front prongs, top to foot, all standing radially (1.16-1.28)
CUP = 1.20                                      # the cups' outside: gold runs 18 px out from a seat's middle, hole 10 px
HOLE = 0.62                                     # light hole: 20 px at 31.5 px/mm, less half a pixel of soft edge
STONE = 0.90                                    # calibrated melee, a decision (the photo shows the mount empty): the
#                                                 largest that leaves a prong between two stones 0.45 (the prong floor)
#                                                 once the setter has notched it from both sides (pitch 1.35)
SEAT_CONE_DEG = 47.0                            # seats' low-RI angle: 50 matches the pavilion and leaves a metal sliver
STONES_SEEN = 13                                # empty seats counted on the photo: 1, 3, 5, 3, 1 across the square
TIE_W, TIE_LOW, TIE_HIGH = 0.70, 9.30, 9.95     # the tie from each end prong into its rail: width, radii


def band_mask(photo: str) -> tuple[np.ndarray, list]:
    """The outline with the finger hole drawn in where the head hides it, and the boxes over all that is not band."""
    mask = camera.photo_mask(photo).copy()
    yy, xx = np.indices(mask.shape)
    edge = np.interp(np.arange(mask.shape[1]), *np.array(HEAD_EDGE, float).T)
    x, y, a, b, deg = FINGER_HOLE
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    inside = (((xx - x) * c + (yy - y) * s) / a) ** 2 + (((yy - y) * c - (xx - x) * s) / b) ** 2 < 1
    head = yy < edge[xx]
    mask[head] = ~inside[head]
    return mask, [(i, 0, i + 1, e) for i, e in enumerate(edge)]


def head_camera(photo: str) -> camera.Camera:
    """The band's camera, turned and moved so that the head's middle is on +Z."""
    mask, not_band = band_mask(photo)
    cam = camera.fit_ring(mask, BORE, FOOT, TOP, ignore=not_band)[0]
    if cam.overlap < camera.MIN_OVERLAP:
        raise ValueError(f'camera not found: the band fits its outline only to {cam.overlap}')
    a = np.radians(HEAD_TURN_DEG)
    turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    rot = cam.rot @ turn
    right, up, near = rot @ [0.0, HEAD_ALONG, 0.0]
    dist = cam.dist - near
    return dataclasses.replace(cam, rot=rot, dist=dist, cx=cam.cx + right * cam.focal / dist,
                               cy=cam.cy - up * cam.focal / dist)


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


def fine(line: np.ndarray, times: int = 5) -> np.ndarray:
    """More points on a curve, so that the distance to its nearest point is the distance to the curve."""
    t = np.linspace(0, len(line) - 1, times * len(line))
    return np.stack([np.interp(t, np.arange(len(line)), c) for c in line.T], 1)


@dataclass(frozen=True)
class SplitShank:
    """The band and its two rails as one distance field: flat side walls, crowned outside, filleted where they join."""
    band: wires.RingBand
    fillet: float = 0.10

    @property
    def bounds(self) -> np.ndarray:
        r, v = max(q for _, q in RAIL_OUT) + 0.2, RAIL[0][1] + RAIL_W / 2 + 0.2
        return np.array([[-r, -v, -r], [r, v, r]])

    def _rail(self, q: np.ndarray, tree) -> np.ndarray:
        d, _ = tree.query(q[..., :2])
        s = np.abs(q[..., 0])
        low, high, width = (along(s, q) for q in (RAIL_IN, RAIL_OUT, RAIL_WIDE))
        h = q[..., 2] + CHART.r - (low + high) / 2
        c = np.minimum(np.where(h > 0, CROWN, HEEL), 0.45 * width)
        a, b = d - (width / 2 - c), np.abs(h) - ((high - low) / 2 - c)
        return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - c

    def plain(self) -> dict:
        """Order's plain_arc_deg and plain_section: the band alone, from the bottom to where the rails end on it."""
        arc = 180.0 - np.degrees((RAIL[-1][0] + 2 * self.fillet) / CHART.r)
        return {**wires.plain_band(self.band, []), 'plain_arc_deg': round(float(arc), 1)}

    def distance(self, p: np.ndarray) -> np.ndarray:
        from scipy.spatial import cKDTree
        q = CHART.read(p)
        out = np.maximum(self.band.distance(p), BAND_FROM - np.abs(q[..., 0]))
        close = (np.abs(q[..., 0]) < RAIL[-1][0] + 1.5) & (np.abs(q[..., 2] + CHART.r - 9.5) < 1.5)
        near, far = (self._rail(q[close], cKDTree(fine(w.curve()[:, :2]))) for w in rail_wires())
        rails = np.full(out.shape, 1.0)                          # farther off than any fillet reaches
        rails[close] = wires.blend(near, far, self.fillet)
        return wires.blend(out, rails, self.fillet)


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


def cluster() -> tuple[seats.Setting, list[export.Stone]]:
    """Exact cups, seats and prongs, for a setter: the prongs are left whole, as photographed, and the girdles stand
    0.11 in them, where the notches are cut. The photo's cups end 0.1 under the prongs' tops, which holds no stone: here
    they end lower by the bench rule's least prong height, and the tops stay where the photo has them."""
    tip = seats.RULES['prong_height_range'][0]
    rim, foot = TIPS - tip, TIPS - PRONG_LONG
    deep = rim - foot - seats.RULES['prong_embed']               # the cups end above the prongs' feet, as in the photo
    cup = seats.cq_to_manifold(seats.seat_cup(CUP, deep), *seats.MELEE_TESS)
    cut = seats.cq_to_manifold(seats.round_seat_cutter(STONE, rim - foot + 0.2, HOLE / STONE,
                                                       cone_half_angle_deg=SEAT_CONE_DEG), *seats.MELEE_TESS)
    pin = seats.cq_to_manifold(seats.prong(PRONG, tip + PRONG, rim - foot, 'straight'), *seats.bead_tess(PRONG))
    pin = pin.trim_by_plane((0.0, 0.0, -1.0), -tip)              # flat tops, as in the photo
    setting = seats.Setting('cluster', STONE, meta={'rim': rim, 'tip': tip})
    gems = []
    up = seats.girdle_height(STONE) + seats.GEM['girdle'] * STONE / 2       # export places a stone by its girdle's middle
    for s, v in stone_places():
        f = radial(s, v, rim)
        setting.bases.append(seats.place(cup, f))
        setting.cutters.append(seats.place(cut, f))
        setting.stones.append(seats.StoneSlot(STONE, f, 'seat'))
        gems.append(export.Stone('round', (STONE,), tuple(f[:3, 3] + up * f[:3, 2]), tuple(f[:3, 2]), 'prong'))
    setting.retainers = [seats.place(pin, radial(s, v, rim)) for s, v in prong_places()]
    return setting, gems


def ties() -> list[m3d.Manifold]:
    """In the photo the two end prongs only bite 0.1 mm into the rails: a low block behind each makes it a real joint."""
    v_prong, v_rail = 5 * STEP[1], RAIL[0][1]
    block = m3d.CrossSection.circle(TIE_W / 2, 96)
    long = (block + block.translate((0.0, v_rail - v_prong))).hull()
    one = m3d.Manifold.extrude(long, TIE_HIGH - TIE_LOW).translate((0.0, v_prong, TIE_LOW))
    return [one, one.mirror((0.0, 1.0, 0.0))]


SHANK = SplitShank(wires.RingBand(BORE, BAND_W, BAND_T, BAND_W, BACK_T))


def order() -> checklist.Order:
    return checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=BORE, design='ring008', **SHANK.plain())


def metal_and_stones(step: float = 0.04) -> tuple:
    shank = wires.solid(CHART, [], SHANK, step=step)
    setting, gems = cluster()
    man = seats.trimesh_to_manifold(shank).simplify(0.0004) - wires.finger_hole(BORE)
    man = seats.apply_settings(man + ties()[0] + ties()[1], [setting], max_faces=None)
    # crossings a hair apart would weld shut when the STL is read, and the exporter then rods them: closed here first
    return wires.one_body(seats.manifold_to_trimesh(man.simplify(0.0004))), gems


def build(photo) -> Piece:
    """The piece from its photo alone (engine/bench/piece.py)."""
    cam = head_camera(str(photo))
    metal, gems = metal_and_stones()
    return Piece(metal, gems, order(), cam,
                 [final_check.ReadStones('accent', 'round', STONES_SEEN, STONE)])


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    metal, cam = piece.metal, piece.camera
    print('camera', cam.overlap, cam.band)
    look.wires_over(photo, cam, CHART, rail_wires()).save(out / 'wires.png')
    over = look.outline(photo, cam, metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(metal, look.gems(piece.stones), cam, out / 'views', 'yellow')
    # the photo shows the mount without its stones, so the picture beside it does too; the free views show them set
    views |= look.render(metal, [], cam, out / 'mount', 'yellow', views=('photo',))
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
