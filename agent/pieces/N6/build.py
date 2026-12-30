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
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]

import export
import seats
from bench import camera, checklist, claws, look, rods, solids, versions
from bench.piece import Piece
from bench.sizes import size
from cad import heads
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
FRONT_RAIL = (3.22, -0.54, -1.09)          # outer radius, front, back; flat faces, corners rounded
BACK_RAIL = (2.62, -3.10, -3.75)
CORNER, EASE = 0.21, 2.6                   # the corner's reach, and how it eases into the flat faces (2: a plain arc, which starts with a jump)
SEAT_D, SEAT_AT, SEAT_HOLE = 2.05, -4.42, 0.72     # the button that holds the post, clear of the stone's tip
SEAT_FLAT = 0.25                           # its back is filed flat this share of its radius behind the middle: a wall round the hole
POST_D, POST_END = size('post'), -15.36
THREAD, SMOOTH = 0.19, 0.3                 # pitch; the length without thread behind the head
LIGHT_CLAW = size('light claw')            # the light one: a claw's thickness behind the front rail, its inner side taken off
LIGHT_SEAT_D = 2.02
FOCAL, LENS, PHOTO_PX = 4215.27, 101.727, 846
STUDS = (                                  # as they lie before the lens: rotation vector, stone's middle in mm
    ((0.3394, -0.6218, -0.2265), (-5.9788, 0.2191, 0.0)),
    ((0.3585, 0.0600, 0.0111), (5.4640, -1.0431, 1.7139)))
STEP = 0.03                                # mm, the grid the heads are meshed on
TIDY = 0.0004                              # mm, facets this flat are joined
PAIR_STEP = 11.0                           # between the two in the file


def grown(radius: float) -> float:
    """A radius read at the photo's stone, for the ordered one; close to the axis it stays."""
    return radius + GROW / 2 * min(1.0, radius / 2.4)


class Rails:
    """The two flat bands as one distance field, so that the claws flow into them with a small fillet."""
    bands = [(grown(r), top, bottom) for r, top, bottom in (FRONT_RAIL, BACK_RAIL)]
    bounds = np.array([[-grown(3.3)] * 2 + [-3.8], [grown(3.3)] * 2 + [-0.5]])

    def distance(self, p) -> np.ndarray:
        r = np.hypot(p[:, 0], p[:, 1])
        out = []
        for outer, top, bottom in self.bands:
            q = np.stack([np.abs(r - outer + RAIL_W / 2) - RAIL_W / 2, np.abs(p[:, 2] - (top + bottom) / 2) - (top - bottom) / 2], 1) + CORNER
            out.append((np.maximum(q, 0) ** EASE).sum(1) ** (1 / EASE) + np.minimum(q.max(1), 0) - CORNER)
        return np.min(out, 0)


def claw_line(deg: float) -> np.ndarray:
    a = np.radians(deg)
    return np.array([(grown(r) * np.cos(a), grown(r) * np.sin(a), z) for z, r, _ in CLAW])


def behind(thick: float) -> m3d.Manifold:
    """What comes off the claws' inner side between the rails in the light one: a turned core that leaves `thick` of each."""
    legs = [(z, grown(r) + g / 2 - thick) for z, r, g in CLAW[2:7]]
    profile = [(0.0, legs[0][0]), *[(r, z) for z, r in legs], (0.0, legs[-1][0])]
    top, bottom = FRONT_RAIL[2] - 0.12, BACK_RAIL[1] + 0.12
    core = m3d.Manifold.revolve(m3d.CrossSection([profile[::-1]]), 180)
    if core.volume() <= 0:
        core = m3d.Manifold.revolve(m3d.CrossSection([profile]), 180)
    return core ^ m3d.Manifold.cylinder(top - bottom, 9, 9).translate([0, 0, bottom])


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
    parts += [rods.Rod('post seat', [(0, 0, SEAT_AT)], seat_d)]
    man = seats.trimesh_to_manifold(rods.solid(parts, fillet=0.12, step=step, base=Rails())).simplify(TIDY)
    if light:
        man -= behind(LIGHT_CLAW)
    drop = -heads.girdle_z('round', STONE) - heads.proportions('round', STONE)['girdle'] / 2
    man -= heads.seat_cutter('round', STONE, STONE, depth=0.1, hole_ratio=None).translate([0, 0, drop])
    if not as_set:
        way_in = STONE / 2 + claws.FIT_MM
        man -= m3d.Manifold.cylinder(9, way_in, way_in, 256)
    man -= m3d.Manifold.cylinder(SEAT_HOLE + 1, (POST_D + 0.05) / 2, (POST_D + 0.05) / 2, 64).translate([0, 0, back(light) - 1])
    man = man.trim_by_plane((0, 0, 1), back(light))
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
    cam = camera.Camera(np.eye(3), LENS, FOCAL, PHOTO_PX / 2, PHOTO_PX / 2, PHOTO_PX, PHOTO_PX)
    move = [(-PAIR_STEP / 2, 0, 0), (PAIR_STEP / 2, 0, 0)]       # a stud is its own mirror image
    # joined as solids: a mesh put together afterwards loses the record of its seats, and the stones cannot be signed
    metal, drawn = (seats.manifold_to_trimesh(m3d.Manifold.batch_boolean([one.translate(m) for m in move], m3d.OpType.Add))
                    for one in (stud(light), stud(light, as_set=True)))
    stones = [export.Stone('round', (STONE,), m, (0, 0, 1), 'prong') for m in move]
    post = rods.threaded_post(POST_D, back(light) + SEAT_HOLE, POST_END, THREAD, plain=SEAT_HOLE + SMOOTH)
    posts = tuple((f'screw post {i}', post.copy().apply_translation(m)) for i, m in enumerate(move, 1))
    order = checklist.Order('earrings', '18k', 'white', bodies=2, design='N6', length_mm=size('length'),
                            stone_counts={'head.basket': (2, 0)})
    remarks = (f'bought, not cast: 2 threaded ear posts {POST_D:g} mm, 18k white, {abs(POST_END - back(light)):.1f} mm showing, and 2 screw backs for them',
               'solder each post all round in its button; burnish the creases where the rails meet the claws')
    return Piece(metal, stones, order, cam, [ReadStones('centre', 'round', 2, STONE)], posts, poses=poses(),
                 as_set=drawn, remarks=remarks, built=(('head.basket', 2), ('gallery.rail', 4), ('finding.screw_back', 2)))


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
