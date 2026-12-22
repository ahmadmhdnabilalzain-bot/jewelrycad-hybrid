"""rg154 from its one photo: a split ring, one arm a pave row of 13, the other rising to three open petals round a
three-prong stone (US 7).

    python agent/pieces/rg154/build.py photo.png out/          # from the repository's root, engine environment

Every number is read on the photo (rg154.input.png of the known set) or is a named trade rule; none comes from a file of
the piece. `px` constants are photo pixels, all others mm. Z points from the finger through the head, Y along the finger.
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, look, trace, wires
from bench.piece import Piece
from final_check import ReadStones

PHOTO_PX = 2052                                 # the photo's side: every px reading below is on it
BORE = 17.35                                    # US 7: the order gave no size
BAND_T = 1.08                                   # the arm's side wall seen from above at x = 400 px: 32 px = 1.1
PAVE_D, PAVE_N = 0.9, 13                        # 92 px across at pitch 97.5 px: the trade's 0.9 at stone + 0.05
STONE_D = 1.75                                  # 187 px across at 107 px/mm, a calibrated size
LENS_MM = 80.0                                  # lens to finger axis: where the pave pitch reads 0.95. The band's edges alone
                                                # fit 70 to 130 about equally well
ROUND = 0.12                                    # rounding of the outside edges: 13 px between outline and flat
TURN = 96                                       # facets round a full turn of an edge rounding: under 4 degrees each

# The plain band's edges, px. (outer face?, +1 upper / -1 lower side, +1 front / -1 back): points
EDGES = {
    (0, 1, 1): [(1220, 738.5), (1380, 739.5), (1560, 734), (1640, 730), (1700, 726), (1760, 720), (300, 712), (340, 716),
                (400, 721), (480, 728)],
    (1, 1, 1): [(1220, 747), (1380, 745.5), (1560, 741), (1640, 739), (1700, 736), (240, 721.5), (300, 725), (400, 731),
                (480, 735)],
    (0, 1, -1): [(1160, 664), (1300, 667), (1380, 670.5), (1560, 675), (1640, 679), (1700, 683), (400, 672), (480, 667)],
    (1, 1, -1): [(700, 650), (600, 653), (500, 656), (400, 660), (1200, 650), (1300, 653), (1500, 660), (1600, 665)],
    (1, -1, 1): [(1500, 858), (1390, 861), (1600, 853), (1700, 847), (1800, 837), (400, 843), (500, 850), (700, 858),
                 (1200, 864)]}
ROUNDED = {(0, 1, -1), (1, 1, 1)}               # these two are drawn where the rounding starts, inside the true edge
SIDES = (141, 1910)                             # px: the ring's left and right ends
GAPS = (424, 501, 583.5, 671, 764, 857, 957.5, 1055, 1156.5, 1250.5, 1344.5, 1436, 1521, 1600)   # px: x of the bead pairs

HEAD = (1002, 1028)                             # px: between the stone's middle (1004, 1026) and the petals' (1002, 1030)
GIRDLE_Z = 12.8                                 # the stone's 187 px are 1.75 mm at this height above the finger's axis
PETAL_T = 1.0                                   # the walls that the lens sees along the edges facing the stone
# The petals: first read off the photo's corners, then all at once by laying three equal petals over its outline (least
# area between the two; the gap left averages 1 to 2 px). Out from the head's axis, across.
PETAL = [(0.30, 0.17), (2.62, 1.955), (5.11, 0.0)]   # half outline before rounding: corners 275 and 541 px out, 202 px
WINDOW = [(0.70, 0.0), (2.22, 0.835), (3.34, 0.0)]   # half outline of the opening: corners 228 and 340 px out, 85 px
PETAL_LEVEL, PETAL_BEND = 1.8, 9.2              # a dished petal: level at 1.8 from the stone, curling up at 9.2 radius
PETAL_ROUND = 0.15                              # its edges: 16 px between the outline and the flat, side walls taken off
PETALS = {'top': 90.0, 'right': 0.0, 'bottom': 270.0}
PRONG_START_DEG = 0.0                           # prongs at (1112,1027), (948,928), (947,1116) px: 0, 120, 240 degrees

ARM_LOW = [(170, 900), (200, 921), (240, 941), (280, 956), (320, 969), (400, 989), (500, 1009), (600, 1023), (700, 1033),
           (850, 1043)]                         # px: the arm's lower outline
ARM_W = 0.76                                    # 85 px high at x = 880, less 10 px of side wall
ARM_BACK_DEG = -128.0                           # hidden: where the arm has run into the back of the band
ARM_RISE = (-10.0, -1.0)                         # arc mm: it leaves the finger here; its shine turns back at 560-630 px
SLOT_ROOT = 0.20                                # the split's root is closed until the slot is this wide
SEAT_CONE_DEG = 47.0                            # seats' low angle: 50 matches the pavilion and leaves a metal sliver
TIE_GAPS = (5, 8)                               # hidden: under the top petal's legs, where two upper beads stand
TIE = [(0.14, 0.33), (0.23, 0.48), (0.45, 0.56), (0.45, 0.90), (0.38, 0.95), (0.05, 0.95), (-0.12, 0.75), (-0.12, 0.66),
       (0.04, 0.33)]                            # a post's plan there: towards the ring's middle, along the finger. 0.62 wide:
                                                # 0.6 is the least metal under a head. It keeps clear of the stones and, with
                                                # its outer corners cut, behind the petal's edge as the lens sees it

R_OUT = BORE / 2 + BAND_T
MID_R = (BORE + BAND_T) / 2
SEAT_Z = GIRDLE_Z - seats.girdle_height(STONE_D)
ROOT_RISE = PETAL_LEVEL ** 2 / 2 / PETAL_BEND   # the petals' roots stand this much over their lowest place
PETAL_MID = SEAT_Z - 0.1 - ROOT_RISE - PETAL_T / 2    # the petals' middle at PETAL_LEVEL: the cup's rim clears the roots by 0.1


# ---------------------------------------------------------------- the camera

def fit_camera(size: int) -> tuple[camera.Camera, float, float]:
    """(camera, band width, rms px). bench.camera.fit_ring needs to see through the finger hole; here the front of the
    band hides it, so the camera is solved from the band's drawn edges and the 14 bead pairs instead."""
    th = np.linspace(0, 2 * np.pi, 1441)
    pitch = seats.pave_pitch(PAVE_D) / R_OUT
    gaps = (np.arange(PAVE_N + 1) - PAVE_N / 2) * pitch

    def make(p):
        return camera._camera([p[0], p[1], np.log(LENS_MM), p[2], p[3], p[4]], size, p[5])

    def miss(p):
        cam, out = make(p), []
        for key, pts in EDGES.items():
            outer, side, front = key
            r = BORE / 2 + outer * BAND_T
            u, depth = cam.project(np.stack([r * np.sin(th), 0 * th + side * p[6] / 2, r * np.cos(th)], 1))
            u = u[depth * front > 0]
            u, q = u[np.argsort(u[:, 0])], np.array(pts, float)
            true_y = q[:, 1] - (p[7] * cam.px_per_mm if key in ROUNDED else 0)
            out.append(true_y - np.interp(q[:, 0], u[:, 0], u[:, 1]))
        ring = cam.project(np.stack([R_OUT * np.sin(th), 0 * th, R_OUT * np.cos(th)], 1))[0][:, 0]
        r = p[8]                                 # the beads' height: free
        beads = cam.project(np.stack([r * np.sin(gaps), 0 * gaps, r * np.cos(gaps)], 1))[0][:, 0]
        return np.concatenate([*out, [ring.min() - SIDES[0], ring.max() - SIDES[1]], beads - GAPS])
    start = [np.radians(86), np.pi / 2, 90, 1026, 747, np.pi, 1.12, 0.05, R_OUT + 0.3]
    tries = [least_squares(miss, [*start[:5], turn, *start[6:]], loss='soft_l1',
                           x_scale=[.01, .01, 1, 3, 3, .02, .1, .05, .1]) for turn in np.radians([-90, 90])]
    best = min((t for t in tries if make(t.x).rot[2, 2] > 0), key=lambda t: t.cost)      # the pave faces the lens
    rms = float(np.sqrt(np.mean(miss(best.x) ** 2)))
    if rms > 3:
        raise ValueError(f'the camera misses the band by {rms:.1f} px: is this the photo of rg154?')
    return make(best.x), float(best.x[6]), rms


def head_place(cam) -> tuple[float, float]:
    """(x, y) of the head's axis, read at the height of the petals' upper faces."""
    return tuple(trace.to_chart(cam, trace.Flat(PETAL_MID + PETAL_T / 2), [HEAD])[0])


# ---------------------------------------------------------------- the metal, exact CAD

def about_finger(man: m3d.Manifold) -> m3d.Manifold:
    """From (arc mm at the band's middle radius, along the finger, radius) to the ring."""
    def bend(p):
        a = p[:, 0] / MID_R
        return np.stack([p[:, 2] * np.sin(a), p[:, 1], p[:, 2] * np.cos(a)], 1)
    return man.warp_batch(bend)


def loft(rings: np.ndarray) -> m3d.Manifold:
    """A closed solid through equal rings of points (section, point, xyz), flat at both ends."""
    n, k = rings.shape[:2]
    a = np.arange(n - 1)[:, None] * k + np.arange(k)
    b = np.arange(n - 1)[:, None] * k + (np.arange(k) + 1) % k
    sides = np.concatenate([np.stack([a, b, b + k], -1).reshape(-1, 3), np.stack([a, b + k, a + k], -1).reshape(-1, 3)])
    fan = np.stack([np.zeros(k - 2, int), np.arange(2, k), np.arange(1, k - 1)], 1)
    faces = np.concatenate([sides, fan, fan[:, ::-1] + (n - 1) * k]).astype(np.uint32)
    man = m3d.Manifold(m3d.Mesh64(rings.reshape(-1, 3).astype(np.float64), faces.astype(np.uint64)))
    if man.status() != m3d.Error.NoError:
        raise ValueError(f'the loft is not closed: {man.status()}')
    if man.volume() < 0:
        raise ValueError('the loft is inside out')
    return man


def band(width: float) -> m3d.Manifold:
    """The first arm: flat outside, its outside edges rounded; the inside is left for the exact finger hole."""
    low, c = BORE / 2 - wires.BORE_SPARE, ROUND
    a = np.radians(np.linspace(0, 90, TURN // 4 + 1))
    corner = np.stack([R_OUT - c + c * np.cos(a), width / 2 - c + c * np.sin(a)], 1)
    outline = np.vstack([[low, -width / 2], corner[::-1] * [1, -1], corner, [low, width / 2]])
    return m3d.Manifold.revolve(m3d.CrossSection([outline]), 360).rotate((90, 0, 0))


def arm_rise(s):
    """The arm's middle over the band's middle radius; 0.01 under the band where both run together."""
    a, b = ARM_RISE
    k = np.clip((np.asarray(s, float) - a) / (b - a), 0, 1)
    return (PETAL_MID + ROOT_RISE / 2 - MID_R) * k ** 3 * (10 - 15 * k + 6 * k * k) - 0.01


def arm_line(cam, head) -> tuple[np.ndarray, np.ndarray]:
    """(arc mm, middle along the finger). The photo's lower outline is the lower edge of the arm's outer face: read at
    that edge's own height, which rises towards the head."""
    pts = []
    for px in ARM_LOW:
        s = -6.0
        for _ in range(12):
            r = MID_R + float(arm_rise(s)) + BAND_T / 2
            got = trace.to_chart(cam, trace.Finger(r), [px])[0]
            s = got[0] / r * MID_R
        pts.append((s, got[1]))
    pts = np.array(pts)
    pts[:, 1] += ARM_W / 2 * np.hypot(1, np.gradient(pts[:, 1], pts[:, 0]))
    back = np.radians(ARM_BACK_DEG) * MID_R
    from scipy.interpolate import PchipInterpolator, UnivariateSpline
    s = np.linspace(back, head[0], 150)
    v = PchipInterpolator([back, back + 1, *pts[:, 0], head[0]], [0, 0, *pts[:, 1], pts[-1, 1] - 0.02])(s)
    return s, UnivariateSpline(s, v, s=len(s) * 0.004 ** 2, k=3)(s)          # one clean curve within 0.004 mm of the trace


def arm(s: np.ndarray, v: np.ndarray) -> m3d.Manifold:
    """The second arm: a flat strip with rounded edges that leaves the band at the side and rises to the head."""
    rise = arm_rise(s)
    mid = np.stack([(MID_R + rise) * np.sin(s / MID_R), v, (MID_R + rise) * np.cos(s / MID_R)], 1)
    along = np.gradient(mid, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    up = np.stack([-along[:, 2], 0 * s, along[:, 0]], 1)
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    up *= np.sign((up * mid).sum(1, keepdims=True))
    side = np.cross(up, along)
    spare = np.maximum(0.05 - rise, 0)                                # just inside the finger hole, cut off exactly
    a = np.radians(np.linspace(0, 90, TURN // 4 + 1))
    corners = [(sx, sy, t) for sx, sy, turn in ((1, 1, a), (-1, 1, a[::-1]), (-1, -1, a), (1, -1, a[::-1])) for t in turn]
    rings = np.empty((len(s), len(corners), 3))
    for i, (sx, sy, t) in enumerate(corners):
        x = sx * (ARM_W / 2 - ROUND + ROUND * np.cos(t))
        y = sy * (BAND_T / 2 - ROUND + ROUND * np.sin(t)) - (spare if sy < 0 else 0)
        rings[:, i] = mid + side * x + up * np.reshape(y, (-1, 1))
    try:
        return loft(rings)
    except ValueError:
        return loft(rings[:, ::-1])


def crotch(width: float, s: np.ndarray, v: np.ndarray) -> m3d.Manifold:
    """The root of the split, filled until the slot is wide enough to cast and polish: a rounded end, as in the photo."""
    import shapely
    half = ARM_W / 2 * np.hypot(1, np.gradient(v, s))
    both = shapely.union(shapely.Polygon(np.vstack([np.c_[s, v - half], np.c_[s, v + half][::-1]])),
                         shapely.box(s[0] - 1, -width / 2, s[-1], width / 2))
    fill = both.buffer(SLOT_ROOT / 2, 32).buffer(-SLOT_ROOT / 2, 32).difference(both.buffer(1e-4)).buffer(0)
    pieces = [g for g in getattr(fill, 'geoms', [fill]) if g.bounds[0] < ARM_RISE[1] and g.area > 1e-3]
    if not pieces:
        raise ValueError('the two arms never part: check ARM_LOW')
    piece = max(pieces, key=lambda g: g.area).buffer(0.05, 8)
    low, top = BORE / 2 - 0.2, R_OUT - 0.03                       # 0.03 under the arms' faces: no two faces coincide
    man = m3d.Manifold.extrude(m3d.CrossSection([np.array(piece.exterior.coords)[:-1]], m3d.FillRule.EvenOdd), top + 0.2 - low)
    man = about_finger(man.translate((0, 0, low)).refine_to_length(0.12))
    return man ^ m3d.Manifold.cylinder(3 * width, top, top, 360, True).rotate((90, 0, 0))    # as smooth outside as the band


def head_plate(head) -> m3d.Manifold:
    """Three open petals and the core under the stone as one plate: rounded edges, dished, small fillets at the roots."""
    import shapely
    from shapely.affinity import rotate

    def kite(half):
        return shapely.Polygon(half + [(x, -y) for x, y in half[::-1] if y])
    solid = shapely.union_all([rotate(kite(PETAL), turn, origin=(0, 0)) for turn in PETALS.values()]
                              + [shapely.Point(0, 0).buffer(STONE_D / 2, 32)])
    r = PETAL_ROUND                                              # drawn r inside the edge; the ball below puts it back
    solid = solid.buffer(-r, join_style='mitre').buffer(2 * r, 16).buffer(-2 * r, 16)         # and fillets at the roots
    window = kite(WINDOW).buffer(-r, join_style='mitre').buffer(2 * r, 16)
    for turn in PETALS.values():
        solid = solid.difference(rotate(window, turn, origin=(0, 0)))
    solid = solid.simplify(0.0005)
    plate = m3d.CrossSection([np.array(r.coords)[:-1] for r in (solid.exterior, *solid.interiors)], m3d.FillRule.EvenOdd)
    flat = m3d.Manifold.extrude(plate, PETAL_T - 2 * PETAL_ROUND).translate((0, 0, PETAL_ROUND - PETAL_T / 2))
    flat = flat.minkowski_sum(m3d.Manifold.sphere(PETAL_ROUND, TURN)).refine_to_length(0.15)

    def dish(p):
        out = np.maximum(np.abs(p[:, 0]), np.abs(p[:, 1]))            # along whichever petal the point belongs to
        return np.stack([p[:, 0] + head[0], p[:, 1] + head[1],
                         p[:, 2] + PETAL_MID + (out - PETAL_LEVEL) ** 2 / 2 / PETAL_BEND], 1)
    return flat.warp_batch(dish)


# ---------------------------------------------------------------- settings, exact CAD

def centre(head) -> seats.Setting:
    under = PETAL_MID + ROOT_RISE - PETAL_T / 2                # the core's underside: cup and prongs end level with it
    cup = SEAT_Z - under
    setting = seats.prong_head(STONE_D, seats.frame_at((*head, under), (0, 0, 1)), n_prongs=3, sink=0.0,
                               cup_height=cup, start_deg=PRONG_START_DEG, cone_half_angle_deg=SEAT_CONE_DEG)
    bore = seats.RULES['hole_ratio'] * STONE_D / 2                # the light hole right through: the core is dished below
    setting.cutters.append(m3d.Manifold.cylinder(1.0, bore, bore, 128).translate((*head, under - 0.5)))
    setting.retainers = [r.trim_by_plane((0, 0, 1), under + 0.02) for r in setting.retainers]
    return setting


def pave() -> seats.Setting:
    frame = np.eye(4)
    frame[:3, :3] = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]]).T        # u runs round the finger from the head
    patch = seats.SurfacePatch('cylinder', frame, PAVE_N * seats.pave_pitch(PAVE_D), PAVE_D, R_OUT)
    return seats.pave_field(patch, PAVE_D, layout='rail', plate=None, bead_height=seats.pave_bead_height(PAVE_D),
                            clearance=0.5, cone_half_angle_deg=SEAT_CONE_DEG)


def ties() -> m3d.Manifold:
    """Two hidden posts from the band into the top petal's legs: the head cannot bend down on the stones."""
    import shapely
    pitch = seats.pave_pitch(PAVE_D) / R_OUT
    low, high = BORE / 2 + 0.2, PETAL_MID
    posts = []
    for gap in TIE_GAPS:
        inward = 1 if gap < PAVE_N / 2 else -1
        plan = shapely.Polygon([(inward * x, y) for x, y in TIE]).buffer(-0.05).buffer(0.05, 12)
        post = m3d.Manifold.extrude(m3d.CrossSection([np.array(plan.exterior.coords)[:-1]], m3d.FillRule.EvenOdd), high - low)
        posts.append(post.translate((0, 0, low)).rotate((0, float(np.degrees((gap - PAVE_N / 2) * pitch)), 0)))
    return posts[0] + posts[1]


def gems(settings) -> list[export.Stone]:
    out = []
    for setting in settings:
        for d, f, kind in setting.stones:
            up = seats.girdle_height(d, kind) + seats.GEM['girdle'] * d / 2     # export places a stone by its girdle's middle
            out.append(export.Stone('round', (d,), tuple(f[:3, 3] + f[:3, 2] * up), tuple(f[:3, 2]), 'prong' if d > 1 else 'pave'))
    return out


def solid(cam, width: float) -> tuple:
    """(the finished metal, its stones)."""
    head = head_place(cam)
    s, v = arm_line(cam, head)
    settings = [centre(head), pave()]
    man = m3d.Manifold.batch_boolean([band(width), arm(s, v), crotch(width, s, v), head_plate(head)], m3d.OpType.Add)
    man = seats.apply_settings(man, settings, max_faces=None)
    bodies = (man + ties() - wires.finger_hole(BORE)).simplify(0.0002).decompose()
    metal = seats.manifold_to_trimesh(sum(bodies[1:], bodies[0]))
    metal = seats.manifold_to_trimesh(seats.trimesh_to_manifold(metal).simplify(0.0001))   # welded again: no needle is left
    return wires.one_body(metal), gems(settings)


# Counted on the photo, apart from PAVE_N: one stone in the head; in the band 5 small ones left of the top petal, 3 in its
# opening (one whole, two cut by the petal's legs) and 5 right of it. The 14 pairs of beads in GAPS agree.
PHOTO_STONES = [ReadStones('centre', 'round', 1, STONE_D), ReadStones('accent', 'round', 5 + 3 + 5, PAVE_D)]


def build(photo: Path) -> Piece:
    """The piece from its photo alone (engine/bench/piece.py): writes and renders nothing."""
    size = camera.photo_mask(photo).shape
    if tuple(size) != (PHOTO_PX, PHOTO_PX):
        raise ValueError(f'the px readings are of the {PHOTO_PX} px photo of rg154; this one is {size[1]} x {size[0]}')
    cam, width, _ = fit_camera(PHOTO_PX)
    metal, stones = solid(cam, width)
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg154')
    return Piece(metal, stones, order, cam, list(PHOTO_STONES))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(Path(photo))
    cam = piece.camera
    cam.save(out / 'camera.json')
    over = look.outline(photo, cam, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(piece.metal, look.gems(piece.stones), cam, out / 'views', 'rose')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit('usage: build.py photo.png out/')
    raise SystemExit(main(*sys.argv[1:3]))
