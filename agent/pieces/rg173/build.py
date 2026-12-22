"""rg173 from its one photo: a bypass ring, one arm ending in a small tube-set stone, the other in a round cup that
carries seven bead-set stones (1 + 6); a short bar ties the two heads (US 7).

    python agent/pieces/rg173/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (rg173.input.png of the known set) or is a named trade rule; none comes from a file of
the piece. `build(photo)` is the contract of engine/bench/piece.py. `px` constants are photo pixels, all others mm. x to the photo's right, Y along the finger, Z out of the head.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import manifold3d as m3d
import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import final_check
import seats
from bench import camera, checklist, look, trace, wires
from bench.piece import Piece

BORE = 17.35                                    # US 7: the order gave no size
R_IN = BORE / 2

# The camera and the band's run were solved together: arms, cup and tube laid over the photo's outline until its 1200
# sample points lay within 2 px (outline overlap 0.984). bench.camera.fit_ring cannot do it: it expects one flat circle.
LENS_MM = 120.0                                 # lens to finger axis: best of 60, 100, 120, 180 and 400
FOCAL_PX, MIDDLE_PX = 11789.1, (1105.7, 1023.4)
TILT_DEG = 21.56                                # the lens looks this far down the finger from the head's axis
PHOTO_PX = (2209, 2209)
OUTLINE_FIT = 0.984                             # that solution's overlap with the photo
MIN_OUTLINE = 0.93                              # below this the photo is not this piece (or the build is wrong)

# The arms' middle along the finger, mm, at each angle round it (0 = cup, + = photo's right): the same solution.
LEFT_ARM = {-180: 0.0, -100: 0.0, -75: -0.298, -50: -0.256, -25: -0.253, 0: -0.253}
RIGHT_ARM = {0: 3.599, 25: 1.335, 50: 0.168, 75: -0.221, 100: 0.0, 180: 0.0}
LEFT_END, RIGHT_END = -0.045, 0.10              # radians: each arm stops inside its own head
FRONT_W, FRONT_T = 0.755, 0.853                 # the outline's section at the heads,
BACK_W, BACK_T = 1.33, 1.13                     # and at the far side, which is the heavier one
SHANK_MIN = 1.01                                # the 1.0 casting floor of a shank, kept by a hair: thinner readings are built at this
EDGE = 0.47                                     # the photo's shine rolls over the edges without a flat: all but fully round

# The cup: a straight wall, a wider rim that slopes up to its inside edge, the stones on a scalloped seat above it.
CUP_Y = 3.57                                    # outline solution
WALL_R, RIM_R = 2.14, 2.315                     # outline solution: the wall, and the rim's widest place
RIM_FOOT, RIM_WIDEST = 10.12, 10.42             # the rim steps out of the wall at px (874, 978), and its widest height
RIM_IN_R, RIM_TOP = 1.88, 10.95                 # the rim's inside edge: px (900, 1095), (1307, 1095), (1104, 910)
HOLLOW_R, HOLLOW_TOP = 1.55, 10.0               # hidden: light and polish reach the stones' backs from the finger
POCKET_FLOOR = 10.55                            # the dark pockets between the scallops and the rim
FILL_DROP = 0.25                                # where a pocket is closed, the floor still lies this far under the rim
POCKET_MIN = 0.4                                # clearance rule: a narrower gap is closed on purpose

CENTRE_PX = (1092.5, 1118.5)                    # photo px: the middle stone's centre,
PETAL_PX = [(1062.5, 995), (1189, 1029), (1221.5, 1145), (1127.5, 1232.5), (1001, 1197.5), (968.5, 1080)]   # and the six
STONE = 1.15                                    # 121.5 px across at 107 px/mm = 1.13: the trade's 1.15
SCALLOP = 0.20                                  # the seat's edge shows about 0.1 all round each stone
SEAT_CONE_DEG = 47.0                            # seats' low angle: 50 matches the pavilion and leaves a metal sliver
INNER_BEAD, INNER_R = 0.45, 0.70                # beads round the middle stone: 0.37 on the photo, 0.45 the prong floor
OUTER_BEAD, OUTER_R = 0.50, 1.48                # beads in the notches: 0.42 at 1.53 on the photo; fuller to hold
BEAD_H = 0.62                                   # over the seat: just over the crown, as the photo's round tops

# The tube.
TUBE_X, TUBE_Y = -0.204, -0.237                 # outline solution
TUBE_R, TUBE_TOP = 0.985, 10.63                 # 211 px across its rim; outline solution 10.51, and 0.12 for the rounded lip
TUBE_STONE = 1.3                                # 139 px across inside the lip at 107 px/mm
TUBE_ROUND = 0.14                               # the lip's outside edge: its shine is 15 px wide at the sides
BAR_D, BAR_Z = 0.75, 9.15                       # the bar's foot on the tube: px x 1046 to 1126, its upper edge at y 1322

FILLET = 0.25                                   # where arms and bar meet the heads: the left arm's upper side swells there,
                                                # px (985, 1343) to (1005, 1335)
UNDER = 0.01                                    # the filleted copy of each head lies this far inside the exact one
FACETS = 180


def make_camera() -> camera.Camera:
    a = np.radians(TILT_DEG)
    rot = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    return camera.Camera(rot, LENS_MM, FOCAL_PX, *MIDDLE_PX, *PHOTO_PX, overlap=OUTLINE_FIT)


# ---------------------------------------------------------------- the band

@dataclass(frozen=True)
class BypassBand:
    """The two arms of a bypass ring, the bar and a plain copy of the two heads as one distance field with a fillet at each
    joint: `bench.wires.solid` takes it as its base. The exact heads are added over their copies."""

    @property
    def bounds(self) -> np.ndarray:
        r = R_IN + BACK_T + 0.2
        return np.array([[-r, TUBE_Y - TUBE_R - 0.2, -r], [r, CUP_Y + WALL_R + 0.2, TUBE_TOP]])

    def distance(self, p: np.ndarray) -> np.ndarray:
        turn = np.arctan2(p[..., 0], p[..., 2])
        left = self._arm(p, turn, LEFT_ARM, turn - LEFT_END)
        right = self._arm(p, turn, RIGHT_ARM, RIGHT_END - turn)
        tube = upright(p, TUBE_X, TUBE_Y, TUBE_R - UNDER, TUBE_TOP - 0.4)
        cup = upright(p, 0.0, CUP_Y, WALL_R - UNDER, RIM_FOOT - 0.05)
        bar = np.maximum(np.hypot(p[..., 0] - TUBE_X, p[..., 2] - BAR_Z) - BAR_D / 2,
                         np.maximum(TUBE_Y + 0.6 - p[..., 1], p[..., 1] - CUP_Y + 1.6))
        heads = wires.blend(wires.blend(tube, bar, FILLET), cup, FILLET)
        return np.minimum(wires.blend(wires.blend(left, tube, FILLET), wires.blend(right, cup, FILLET), 1e-6), heads)

    @staticmethod
    def _arm(p, turn, run: dict, past_end) -> np.ndarray:
        """Rounded section round the arm's middle; `past_end` (radians) is positive where the arm is over."""
        line = PchipInterpolator(np.radians(list(run)), list(run.values()))
        radius = np.hypot(p[..., 0], p[..., 2])
        slope = line.derivative()(turn) / (R_IN + 0.5)
        front = (1 + np.cos(turn)) / 2
        w = np.maximum(BACK_W + (FRONT_W - BACK_W) * front, SHANK_MIN)
        t = np.maximum(BACK_T + (FRONT_T - BACK_T) * front, SHANK_MIN)
        half = (t + wires.BORE_SPARE) / 2
        a = np.abs(p[..., 1] - line(turn)) / np.sqrt(1 + slope ** 2) - (w / 2 - EDGE)
        b = np.abs(radius - (R_IN - wires.BORE_SPARE + half)) - (half - EDGE)
        body = np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - EDGE
        return np.maximum(body, past_end * R_IN)


def upright(p: np.ndarray, x: float, y: float, r: float, top: float) -> np.ndarray:
    """Distance to a head's plain round body, from inside the finger hole up to `top`."""
    return np.maximum(np.hypot(p[..., 0] - x, p[..., 1] - y) - r, np.maximum(p[..., 2] - top, R_IN - 0.6 - p[..., 2]))


def band(step: float) -> m3d.Manifold:
    mesh = wires.solid(trace.Flat(0.0), [], BypassBand(), fillet=0.12, step=step)
    return seats.trimesh_to_manifold(mesh).simplify(0.0001)


# ---------------------------------------------------------------- the cup

def turned(profile, x: float, y: float) -> m3d.Manifold:
    """A lathe part: (radius, height) points anticlockwise, on a vertical axis at x, y."""
    return m3d.Manifold.revolve(m3d.CrossSection([profile]), FACETS).translate((x, y, 0.0))


def cup_wall() -> m3d.Manifold:
    """Solid body and rim: the rim swells out over the wall, is widest at RIM_WIDEST and rounds over to its inside edge."""
    a = np.radians(np.linspace(0, 90, 13))
    crest_r = RIM_IN_R + 0.04                    # the crest just outside the inside edge, which is softened
    over = [(crest_r + (RIM_R - crest_r) * np.cos(q), RIM_WIDEST + (RIM_TOP - RIM_WIDEST) * np.sin(q)) for q in a]
    foot = [(WALL_R, RIM_FOOT), (RIM_R, RIM_FOOT + 0.10)]
    return turned([(0, 0), (WALL_R, 0), *foot, *over, (RIM_IN_R, RIM_TOP - 0.04), (RIM_IN_R, POCKET_FLOOR),
                   (0, POCKET_FLOOR)], 0.0, CUP_Y)


def solve_flower(cam) -> tuple[float, float, float, float]:
    """(x, girdle height, pitch, turn) of the seven stones from their centres. bench.cluster.fit_flower pulls a flower to
    the finger's middle plane, and this one sits 3.6 mm along the finger, so its place along it comes from the cup."""
    seen = np.vstack([CENTRE_PX, PETAL_PX])

    def miss(q):
        turn = q[3] - np.arange(6) * np.pi / 3   # the readings run clockwise from the top
        ring = np.stack([q[0] + q[2] * np.cos(turn), CUP_Y + q[2] * np.sin(turn), np.full(6, q[1])], 1)
        return (cam.project(np.vstack([[q[0], CUP_Y, q[1]], ring]))[0] - seen).ravel()
    fit = least_squares(miss, [0.0, 11.0, 1.2, np.radians(100)])
    rms = float(np.sqrt(np.mean(fit.fun ** 2)))
    if rms > 4:
        raise ValueError(f'the seven stones are {rms:.1f} px off their readings: is this the photo of rg173?')
    return tuple(fit.x)


def around(radius: float, turn: float) -> np.ndarray:
    a = turn + np.arange(6) * np.pi / 3
    return radius * np.stack([np.cos(a), np.sin(a)], 1)


def scallops(places: np.ndarray, seat_z: float) -> m3d.Manifold:
    """The raised seat: a round boss under each stone, run together; gaps to the rim under POCKET_MIN are closed."""
    bosses = m3d.CrossSection()
    for x, y in places:
        bosses += m3d.CrossSection.circle((STONE + SCALLOP) / 2, FACETS).translate((float(x), float(y)))
    inside = m3d.CrossSection.circle(RIM_IN_R, FACETS)
    pocket = (inside - bosses).offset(-POCKET_MIN / 2, m3d.JoinType.Round, circular_segments=48)
    pocket = pocket.offset(POCKET_MIN / 2, m3d.JoinType.Round, circular_segments=48)
    up_to_rim = m3d.Manifold.extrude(inside.offset(0.02, m3d.JoinType.Round) - pocket, RIM_TOP - FILL_DROP - POCKET_FLOOR + 0.1)
    raised = m3d.Manifold.extrude(bosses, seat_z - POCKET_FLOOR + 0.1)
    return (up_to_rim + raised).translate((0.0, CUP_Y, POCKET_FLOOR - 0.1))


def pave(cam) -> tuple[seats.Setting, m3d.Manifold]:
    """Seven seats cut into the scalloped seat, six beads round the middle stone and six in the notches outside."""
    x, girdle_z, pitch, turn = solve_flower(cam)
    seat_z = girdle_z - seats.girdle_height(STONE)
    places = np.vstack([[0, 0], around(pitch, turn)]) + [x, 0]
    frames = [seats.frame_at((px, py + CUP_Y, seat_z), (0, 0, 1)) for px, py in places]
    cuts = [seats.seat_only(STONE, f, seat_z - HOLLOW_TOP + 0.2, cone_half_angle_deg=SEAT_CONE_DEG) for f in frames]
    between = turn + np.pi / 6
    beads = [seats.place(seats.cq_to_manifold(seats.bead_pin(d, BEAD_H), *seats.bead_tess(d)),
                         seats.frame_at((bx + x, by + CUP_Y, seat_z), (0, 0, 1)))
             for d, r in ((INNER_BEAD, INNER_R), (OUTER_BEAD, OUTER_R)) for bx, by in around(r, between)]
    posts = [m3d.Manifold.cylinder(seat_z - POCKET_FLOOR + 0.1, OUTER_BEAD / 2, OUTER_BEAD / 2, 48)
             .translate((float(bx + x), float(by + CUP_Y), POCKET_FLOOR - 0.1)) for bx, by in around(OUTER_R, between)]
    setting = seats.Setting(kind='pave', stone_d=STONE, cutters=[c for s in cuts for c in s.cutters], retainers=beads,
                            stones=[s for c in cuts for s in c.stones], meta={'seat_frames': frames})
    return setting, sum(posts, scallops(places, seat_z))


# ---------------------------------------------------------------- the tube, and the whole

def tube() -> seats.Setting:
    """The small collet, straight-walled as photographed: both walls follow from its 1.97 outside."""
    lip = TUBE_R - TUBE_STONE / 2
    base = TUBE_R - (TUBE_STONE - 0.2) / 2       # seats.collet: its bore is the stone less 0.2
    frame = seats.frame_at((TUBE_X, TUBE_Y, 0.0), (0, 0, 1))
    return seats.collet_setting(TUBE_STONE, frame, height=TUBE_TOP - 7.0, sink=-7.0, host_depth=1.5, base_wall=base,
                                lip_wall=lip)


def lip_rounding() -> m3d.Manifold:
    """What is turned off the outside edge of the tube's flat lip."""
    c = TUBE_ROUND
    q = np.radians(np.linspace(0, 90, 13))
    top = TUBE_TOP + seats.collet_lip(TUBE_STONE) - seats.RULES['collet_seat_below_lip']
    arc = np.stack([TUBE_R - c + c * np.cos(q), top - c + c * np.sin(q)], 1)
    return turned([(TUBE_R + 0.2, top - c), (TUBE_R + 0.2, top + 0.2), (TUBE_R - c, top + 0.2), *arc[::-1]], TUBE_X, TUBE_Y)


def gem(slot) -> export.Stone:
    d, frame, kind = slot
    middle = frame[:3, 3] + frame[:3, 2] * (seats.girdle_height(d, kind) + seats.GEM['girdle'] * d / 2)
    return export.Stone('round', (d,), tuple(middle), tuple(frame[:3, 2]), 'bezel' if kind == 'collet' else 'pave',
                        tuple(frame[:3, 0]))


def solid(cam: camera.Camera, step: float = 0.04):
    setting, seat = pave(cam)
    small = tube()
    man = band(step) + cup_wall() + seat
    man -= m3d.Manifold.cylinder(HOLLOW_TOP, HOLLOW_R, HOLLOW_R, FACETS).translate((0.0, CUP_Y, 0.0))
    man = seats.apply_settings(man, [setting, small], max_faces=None) - lip_rounding() - wires.finger_hole(BORE)
    man = max(man.decompose(), key=lambda m: m.volume())
    return wires.one_body(seats.manifold_to_trimesh(man)), [gem(s) for q in (setting, small) for s in q.stones]


def counted() -> list:
    """The stones counted on the photo: one in the tube, seven in the cup."""
    return [final_check.ReadStones('centre', 'round', 1, TUBE_STONE), final_check.ReadStones('accent', 'round', 7, STONE)]


def build(photo: Path) -> Piece:
    """The piece from its photo alone; writes and renders nothing. The camera is solved already, so a photo that is not
    this one is refused by its size and by the outline of the finished ring."""
    size = Image.open(photo).size
    if size != PHOTO_PX:
        raise ValueError(f'{photo} is {size} px, not {PHOTO_PX}: every reading is in its pixels')
    cam = make_camera()
    metal, gems = solid(cam)
    overlap = look.outline(photo, cam, metal)['overlap']
    if overlap < MIN_OUTLINE:
        raise ValueError(f'the ring covers {overlap} of the photo\'s outline, under {MIN_OUTLINE}: is this the photo of rg173?')
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg173')
    return Piece(metal, gems, order, cam, counted())


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    over = look.outline(photo, piece.camera, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'],
          '| grams', rep['grams'])
    views = look.render(piece.metal, look.gems(piece.stones), piece.camera, out / 'views', piece.order.colour)
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: build.py photo.png out/')
    raise SystemExit(main(*sys.argv[1:]))
