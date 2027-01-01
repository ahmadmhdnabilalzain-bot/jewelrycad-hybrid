"""Diamond studs N6: four ball claws, two flat-faced rails, bought screw posts. Photo to signed-off pair.

    PYTHONPATH=engine python agent/pieces/N6/build.py N6.input.png out/        # both weights, sheets

Read on the photo (846 px): one pinhole camera and both studs solved together from 60 readings (eight claw balls, the
stones' edges, the rails' outer edges, the posts' ends and widths): rms 1.3 px, 0.03 mm. The lens stands 102 mm away: the
posts narrow by 6 % towards their ends. Frame of one stud: stone's girdle middle at the origin, table +Z, post -Z.
"""
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]

import export
import seats
from bench import camera, checklist, claws, facets, look, rods, solids, versions, wires
from bench.piece import Piece, own_photo
from bench.sizes import size
from cad import heads, quality
from final_check import ReadStones

STONE = size('stone')
GROW = STONE - size('photo stone')         # another stone: every radius moves out by half of this, the gauges stay
CLAW_D = size('claw gauge')
CLAW_AT = (45, 135, 225, 315)
# (height, radius, gauge) of a claw's middle: tip, elbow at the stone's level, a straight leg, then in under the basket
CLAW = [(0.45, 3.25, 1.36), (0.0, 3.29, 1.40), (-0.6, 3.29, 1.44), (-1.3, 3.21, CLAW_D), (-2.2, 3.00, CLAW_D), (-3.0, 2.76, 1.44),
        (-3.6, 2.42, 1.38), (-3.98, 1.85, 1.22), (-4.12, 1.2, 1.08), (-4.12, 0.5, 1.05)]
BALL_D = 1.36
RAIL_W = size('rail width')
FRONT_RAIL = (3.26, -0.47, -1.12)          # outer radius, front, back; flat faces, corners rounded
BACK_RAIL = (2.62, -3.10, -3.75)
BACK_RAIL_W = 1.35                         # between the rails the photo shows its grey inner wall and no light: 0.82 and 1.1 let a white spot through the stone
LIP = (3.09, -0.32, -1.0)                  # a step on the front rail that runs up under the stone: the photo's thin bright line
LIP_CORNER = 0.13
CREASE = 0.2                               # over this reach the step and its rail run into each other
CORNER, EASE = 0.245, 2.6                  # the corner's reach, and how it eases into the flat faces (2: a plain arc, which starts with a jump)
SEAT_D, SEAT_AT, SEAT_HOLE = 2.05, -4.42, 0.5      # the button that holds the post, clear of the stone's tip
SEAT_FLAT = 0.25                           # its back is filed flat this share of its radius behind the middle: a wall round the hole
POST_D, POST_END = size('post'), -15.36
THREAD, THREAD_DEEP = 0.206, 0.05          # pitch, on three stretches of the photo's left post 0.207, 0.206, 0.205; rounded, as rolled
RUN_IN = 0.7                               # over this length behind the head the thread comes up out of the smooth post
FILLET, HUB_FILLET = 0.12, 0.32            # where rails meet claws, and where the four claws run together at the back
HUB_EASE = 0.35                            # the button's back edge, which lies against the ear
LIGHT_CLAW = size('light claw')            # the light one: a claw's thickness behind the front rail, its inner side taken off
HOLLOW_HALF = 0.24                         # half as wide as this along the claw's middle: its flanks, which the photo sees, stay whole
HOLLOW_FOOT, HOLLOW_BREAK = 0.25, 0.26      # that hollow's round at top and bottom, and its long edges, broken
LIGHT_SEAT_D = 2.02
FOCAL, LENS, PHOTO_PX = 4215.27, 101.727, 846
STUDS = (                                  # as they lie before the lens: rotation vector, stone's middle in mm
    ((0.3394, -0.6218, -0.2265), (-5.9788, 0.2191, 0.0)),
    ((0.3585, 0.0600, 0.0111), (5.4640, -1.0431, 1.7139)))
STEP = 0.03                                # mm, the grid the heads are meshed on
TIDY = 0.00005                              # mm, facets this flat are joined
PAIR_STEP = 11.0                           # between the two in the file


def grown(radius: float) -> float:
    """A radius read at the photo's stone, for the ordered one; close to the axis it stays."""
    return radius + GROW / 2 * min(1.0, radius / 2.4)


class Rails:
    """The flat bands and the button as one distance field, so that the claws flow into them with a small fillet."""
    bands = [(grown(r), w, top, bottom, c) for (r, top, bottom), w, c in
             ((FRONT_RAIL, RAIL_W, CORNER), (BACK_RAIL, BACK_RAIL_W, CORNER), (LIP, RAIL_W, LIP_CORNER))]
    bounds = np.array([[-grown(3.3)] * 2 + [-4.8], [grown(3.3)] * 2 + [-0.3]])

    def __init__(self, seat_d: float, back_at: float):
        self.seat_d, self.back_at = seat_d, back_at

    def distance(self, p) -> np.ndarray:
        r = np.hypot(p[:, 0], p[:, 1])
        out = []
        for outer, width, top, bottom, corner in self.bands:
            q = np.stack([np.abs(r - outer + width / 2) - width / 2, np.abs(p[:, 2] - (top + bottom) / 2) - (top - bottom) / 2], 1) + corner
            out.append((np.maximum(q, 0) ** EASE).sum(1) ** (1 / EASE) + np.minimum(q.max(1), 0) - corner)
        front, lip = out[0], out.pop(2)                         # the crease under the step, filled: a sharp one is too fine to print
        out[0] = np.minimum(front, lip) - np.maximum(CREASE - np.abs(front - lip), 0) ** 2 / (4 * CREASE)
        ball, flat = np.sqrt(r ** 2 + (p[:, 2] - SEAT_AT) ** 2) - self.seat_d / 2, self.back_at - p[:, 2]
        out.append(np.maximum(ball, flat) + np.maximum(HUB_EASE - np.abs(ball - flat), 0) ** 2 / (4 * HUB_EASE))
        return np.min(out, 0)


class Form:
    """A distance as facets.even asks for it."""

    def __init__(self, distance, step: float):
        self.distance, self.step = distance, step

    def normal(self, p) -> np.ndarray:
        n = np.stack([self.distance(p + 1e-3 * a) - self.distance(p - 1e-3 * a) for a in np.eye(3)], 1)
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def joined(parts: list, base: Rails, step: float, hollow: float | None = None) -> trimesh.Trimesh:
    """rods.solid with a fillet that widens towards the back, where the four claws run into the button. hollow: how thick the
    light one leaves its claws behind the front rail."""
    lines = [r.line() for r in parts]
    pad = 3 * step + HUB_FILLET
    lo = np.min([(c[:, :3] - c[:, 3:]).min(0) for c in lines] + [base.bounds[0]], 0) - pad
    hi = np.max([(c[:, :3] + c[:, 3:]).max(0) for c in lines] + [base.bounds[1]], 0) + pad
    axes = [np.arange(a, b + step, step) for a, b in zip(lo, hi)]
    trees = [cKDTree(c[:, :3]) for c in lines]

    def distance(p):
        fillet = np.interp(p[:, 2], (-4.0, -3.6), (HUB_FILLET, FILLET))
        d = base.distance(p)
        n = rods._outward(base, p, d, step)
        for c, tree in zip(lines, trees):
            far, k = tree.query(p, distance_upper_bound=c[:, 3].max() + 4 * HUB_FILLET + 4 * step)
            ok = np.isfinite(far)
            away = (p[ok] - c[k[ok], :3]) / np.maximum(far[ok, None], 1e-9)
            d[ok], n[ok] = rods._join(d[ok], n[ok], far[ok] - c[k[ok], 3], away, fillet[ok])
        if hollow:                                              # taken off the inverted metal, so that its edges come out broken
            d = -rods._join(-d, -n, *behind(p, hollow), 1.2 * HOLLOW_BREAK)[0]
        return d

    field = np.empty([len(a) for a in axes], np.float32)
    for i in range(0, len(axes[0]), wires.SLAB):
        p = np.stack(np.meshgrid(axes[0][i:i + wires.SLAB], *axes[1:], indexing='ij'), -1).reshape(-1, 3)
        field[i:i + wires.SLAB] = distance(p).reshape(-1, *field.shape[1:])
    skin = wires.surface(field, lo, step, [r.name for r in parts])
    # the grid's triangles lean to and fro, which polished gold shows as teeth: their points slid along the form
    return facets.even(skin, Form(distance, step))


def screw_post(start: float, end: float, head: float) -> trimesh.Trimesh:
    """The bought post along Z: a fine rounded thread that comes up slowly out of the smooth stretch at `head`, and a rounded
    end. Finer than rods.threaded_post, whose eight steps a turn show as a weave instead of rings."""
    around, a_turn = 72, 14
    along = np.arange(0, abs(end - start) + 1e-9, THREAD / a_turn)
    phi = np.arange(around) * 2 * np.pi / around
    a, t = np.meshgrid(along, phi, indexing='ij')
    left = along[-1] - a
    deep = THREAD_DEEP * np.clip((a - abs(head - start)) / RUN_IN, 0, 1) * np.clip(left / THREAD, 0, 1)
    nose = 0.12 * (1 - np.sqrt(np.clip(1 - np.clip(1 - left / 0.12, 0, 1) ** 2, 0, 1)))
    way = np.sign(end - start)               # a right-handed thread whichever way the post points: a bought back fits no other
    r = POST_D / 2 - deep * (0.5 + 0.5 * np.cos(2 * np.pi * a / THREAD - way * t)) - nose
    v = np.stack([r * np.cos(t), r * np.sin(t), start + way * a], -1).reshape(-1, 3)
    n, j = len(along), np.arange(around)
    q = (np.arange(n - 1)[:, None] * around + j).ravel()
    w = (np.arange(n - 1)[:, None] * around + (j + 1) % around).ravel()
    last = (n - 1) * around
    faces = np.vstack([np.c_[q, w, q + around], np.c_[w, w + around, q + around],
                       np.c_[np.full(around, len(v)), (j + 1) % around, j],
                       np.c_[np.full(around, len(v) + 1), last + j, last + (j + 1) % around]])
    mesh = trimesh.Trimesh(np.vstack([v, [[0, 0, start], [0, 0, v[-1, 2]]]]), faces, process=False)
    trimesh.repair.fix_normals(mesh)
    return mesh


def claw_line(deg: float) -> np.ndarray:
    a = np.radians(deg)
    return np.array([(grown(r) * np.cos(a), grown(r) * np.sin(a), z) for z, r, _ in CLAW])


def behind(p: np.ndarray, thick: float) -> tuple[np.ndarray, np.ndarray]:
    """Distance to what comes off the claws' inner side between the rails in the light one, and the way off it: a turned core
    that leaves `thick` of each claw and ends at top and bottom in a round of HOLLOW_FOOT."""
    z, reach = np.array([(z, grown(r) + g / 2 - thick) for z, r, g in CLAW[6:1:-1]]).T
    top, bottom = FRONT_RAIL[2] - 0.12, BACK_RAIL[1] + 0.12
    r = np.maximum(np.hypot(p[:, 0], p[:, 1]), 1e-9)
    slope = np.interp(p[:, 2], (z[1:] + z[:-1]) / 2, np.diff(reach) / np.diff(z))
    lean = 1 / np.hypot(1, slope)
    # across the claw, from its middle: the claws stand on the diagonals
    x, y = p[:, 0], p[:, 1]
    on = x * y > 0
    across = np.where(on, x - y, x + y) / np.sqrt(2)
    q = np.column_stack([(r - np.interp(p[:, 2], z, reach)) * lean, np.abs(p[:, 2] - (top + bottom) / 2) - (top - bottom) / 2,
                         np.abs(across) - HOLLOW_HALF]) + HOLLOW_FOOT
    out = np.maximum(q, 0)
    far = np.linalg.norm(out, axis=1)
    share = np.where(far[:, None] > 1e-9, out / np.maximum(far, 1e-9)[:, None], np.eye(3)[q.argmax(1)])
    side = np.column_stack([p[:, :2] / r[:, None], -slope]) * lean[:, None]
    end = np.column_stack([np.zeros((len(p), 2)), np.where(p[:, 2] < (top + bottom) / 2, -1.0, 1.0)])
    flank = np.sign(across)[:, None] * np.column_stack([np.ones(len(p)), np.where(on, -1.0, 1.0), np.zeros(len(p))]) / np.sqrt(2)
    n = side * share[:, :1] + end * share[:, 1:2] + flank * share[:, 2:]
    return far + np.minimum(q.max(1), 0) - HOLLOW_FOOT, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def stud(light: bool = False, as_set: bool = False, step: float = STEP) -> m3d.Manifold:
    """One head, seat and post hole cut. As cast its claws stand straight up beside the stone's way in; as_set: their ball tips
    pushed over it, as on the photo."""
    seat_d = LIGHT_SEAT_D if light else SEAT_D
    parts = []
    for i, deg in enumerate(CLAW_AT, 1):
        line = claw_line(deg)
        parts += [rods.Rod(f'claw {i}', line, [g for *_, g in CLAW]), rods.Rod(f'ball {i}', line[:1], BALL_D)]
        if not as_set:                               # the bar goes on up from the elbow, long enough to be laid over and filed
            elbow, reach = line[1], BALL_D / 2 + (STONE + GROW) / 2 - np.hypot(*line[0][:2])
            tip = CLAW[0][0] + BALL_D / 2 + reach + claws.FILING_MM - CLAW[1][2] / 2
            parts.append(rods.Rod(f'riser {i}', [elbow, [*elbow[:2], tip / 2], [*elbow[:2], tip]], CLAW[1][2]))
    man = seats.trimesh_to_manifold(joined(parts, Rails(seat_d, back(light)), step, LIGHT_CLAW if light else None)).simplify(TIDY)
    drop = -heads.girdle_z('round', STONE) - heads.proportions('round', STONE)['girdle'] / 2
    man -= heads.seat_cutter('round', STONE, STONE, depth=0.1, hole_ratio=None).translate([0, 0, drop])
    if not as_set:
        way_in = STONE / 2 + claws.FIT_MM
        man -= m3d.Manifold.cylinder(9, way_in, way_in, 256)
    man -= m3d.Manifold.cylinder(SEAT_HOLE + 1, (POST_D + 0.05) / 2, (POST_D + 0.05) / 2, 64).translate([0, 0, back(light) - 1])
    return solids.only_body(man, 'N6')


def back(light: bool = False) -> float:
    return SEAT_AT - SEAT_FLAT * (LIGHT_SEAT_D if light else SEAT_D) / 2


def poses() -> tuple:
    """Where each delivered stud lies in the photo."""
    out = []
    for i, (turn, at) in enumerate(STUDS):
        t = np.eye(4)
        t[:3, :3], t[:3, 3] = Rotation.from_rotvec(turn).as_matrix(), at
        home = np.eye(4)
        home[0, 3] = (0.5 - i) * PAIR_STEP            # back from its place in the file
        out.append(t @ home)
    return tuple(out)


def build(photo, light: bool = False) -> Piece:
    own_photo(photo, '846x846:0000000000000000101016281b8b0b0b'
                   '2a19161304070005000000000000000000000000000000004020e1c0e074f470d466e06c307800380000000000000000')
    cam = camera.Camera(np.eye(3), LENS, FOCAL, PHOTO_PX / 2, PHOTO_PX / 2, PHOTO_PX, PHOTO_PX)
    move = [(-PAIR_STEP / 2, 0, 0), (PAIR_STEP / 2, 0, 0)]       # a stud is its own mirror image
    # joined as solids: a mesh put together afterwards loses the record of its seats, and the stones cannot be signed
    metal, drawn = (seats.manifold_to_trimesh(m3d.Manifold.batch_boolean([one.translate(m) for m in move], m3d.OpType.Add))
                    for one in (stud(light), stud(light, as_set=True)))
    stones = [export.Stone('round', (STONE,), m, (0, 0, 1), 'prong') for m in move]
    post = screw_post(back(light) + SEAT_HOLE, POST_END, back(light))
    posts = tuple((f'screw post {i}', post.copy().apply_translation(m)) for i, m in enumerate(move, 1))
    order = checklist.Order('earrings', '18k', 'white', bodies=2, design='N6', length_mm=size('body across') + GROW,
                            stone_counts={'head.basket': (2, 0)})
    held = quality.stone_checks(seats.trimesh_to_manifold(drawn), stones)['rows']
    bare, free = (max(r[k] for r in held) for k in ('max_gap_deg', 'hold_gap_deg'))
    remarks = (f'bought, not cast: 2 threaded ear posts and their 2 screw backs, 18k white, as ONE matching set from one maker: post {POST_D:g} mm, '
               f'{abs(POST_END - back(light)):.1f} mm showing, right-handed thread, drawn {THREAD:g} mm a turn; ear threads have no standard, so a back from another set may not fit',
               'screw back: 5 mm across or wider, so that it cannot slip into the ear hole; try each back on its own post before soldering',
               f'solder each post {SEAT_HOLE:g} mm deep in its button, held square in a jig, for the hole alone guides it little: solder into the hole first, '
               'then a small fillet all round; no solder in the first turns of the thread, or the back will not run up to the button',
               'test every post by turning and by pull: solder that did not run all round it is what would fail',
               'polish the inner corners between rails and claws with thread or a fine point, a wheel does not reach them; polish the faint ripples under the four arms beside the button',
               f'stone on its seat, measured on the model: the longest stretch round the stone without metal under it is {bare:.1f} degrees of the 360',
               f'claws, measured on the model as set: the widest open stretch between two claws is {free:.1f} degrees of the 360 (safe up to {quality.STONE["hold_gap_deg"]:g})')
    return Piece(metal, stones, order, cam, [ReadStones('centre', 'round', 2, STONE)], posts, poses=poses(),
                 as_set=drawn, remarks=remarks, built=(('head.basket', 2), ('gallery.rail', 4), ('finding.screw_back', 2)),
                 castings='as built')         # each stud is one casting; post and screw back are bought, so they are `findings`


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    rep = versions.two_versions(piece, out, lighter=build(photo, light=True), photo=photo)
    for name in ('standard', 'lightweight'):
        r = rep[name]
        print(name, rep['lightweight_reason'] if r is None else (r['castable'], r['failing'], r['notes'], r['grams']))
    look.beside_photo(photo, piece, out / 'views')[0].save(out / 'sheet.png')
    return 0 if rep['standard']['castable'] and rep['lightweight'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
