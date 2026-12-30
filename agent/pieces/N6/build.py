"""Diamond studs N6: four ball claws, two rails, bought screw posts. Photo to signed-off pair.

    PYTHONPATH=engine python agent/pieces/N6/build.py N6.input.png out/

Read on the photo (px of the original, 846 wide): both studs were solved together from the middles of the eight claw
balls, the two post ends and the stones' edges; they agree on scale within 2.4 % (the left one stands further away) and
the points land within 0.05 mm. Frame of one stud: stone's girdle middle at the origin, table +Z, post -Z.
"""
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]

import export
import seats
from bench import camera, checklist, claws, look, rods, solids
from bench.piece import Piece, own_photo
from cad import heads
from final_check import ReadStones

STONE = 6.5                 # mm, 1 ct: the size at which the photo's post is the trade's 0.9 mm
CLAW_AT = (45, 135, 225, 315)
# (height, radius, gauge) of a claw's middle: tip, elbow at the stone's level, a straight leg, then in under the basket
CLAW = [(0.47, 3.31, 1.36), (0.0, 3.36, 1.36), (-0.45, 3.35, 1.36), (-0.9, 3.27, 1.35), (-1.5, 3.12, 1.33), (-2.2, 2.93, 1.28),
        (-2.9, 2.74, 1.22), (-3.5, 2.55, 1.12), (-3.98, 2.25, 1.02), (-4.25, 1.75, 0.95), (-4.35, 1.1, 0.95), (-4.35, 0.5, 0.95)]
BALL_D = 1.36
FRONT_RAIL = (3.00, -0.90, 0.70)      # radius, height, gauge
BACK_RAIL = (2.24, -3.78, 0.68)
SEAT_D, SEAT_AT, SEAT_HOLE = 1.7, -4.40, 1.2      # the button that holds the post, clear of the stone's tip
BUTTON = (0.85, -4.40, 1.05)          # its rim: radius, height, gauge
POST_D, POST_END = 0.9, -14.2
THREAD, SMOOTH = 0.20, 0.3           # pitch; the length without thread behind the head
STUDS = (                             # as they lie in the photo: rotation vector, stone's middle (px), px per mm
    ((0.3299, -0.6598, -0.2170), (175.0, 413.8), 40.93),
    ((0.3473, 0.1094, -0.0063), (653.8, 465.3), 41.89))
PHOTO_PX, PX_PER_MM = 846, 41.4
PAIR_STEP = 11.0           # between the two in the file


def around(points, deg: float) -> np.ndarray:
    """(height, radius) turned to where the claw stands."""
    a = np.radians(deg)
    p = np.asarray(points, float)
    return np.stack([p[:, 1] * np.cos(a), p[:, 1] * np.sin(a), p[:, 0]], 1)


def stud(step: float = 0.035):
    """One stud: metal, its stone, its bought post."""
    parts = [rods.ring('front rail', *FRONT_RAIL), rods.ring('back rail', *BACK_RAIL)]
    for i, deg in enumerate(CLAW_AT, 1):
        line = around([p[:2] for p in CLAW], deg)
        parts += [rods.Rod(f'claw {i}', line, [p[2] for p in CLAW]), rods.Rod(f'ball {i}', line[:1], BALL_D)]
    parts += [rods.Rod('post seat', [(0, 0, SEAT_AT)], SEAT_D), rods.ring('button', *BUTTON)]
    man = seats.trimesh_to_manifold(rods.solid(parts, fillet=0.14, step=step)).simplify(0.0004)
    drop = -heads.girdle_z('round', STONE) - heads.proportions('round', STONE)['girdle'] / 2
    man -= heads.seat_cutter('round', STONE, STONE, depth=0.1, hole_ratio=None).translate([0, 0, drop])
    back = SEAT_AT - SEAT_D / 2
    man -= m3d.Manifold.cylinder(SEAT_HOLE + 1, (POST_D + 0.05) / 2, (POST_D + 0.05) / 2, 64).translate([0, 0, back - 1])
    man = solids.only_body(man, 'N6')
    post = rods.threaded_post(POST_D, back + SEAT_HOLE, POST_END, THREAD, plain=SEAT_HOLE + SMOOTH)
    return seats.manifold_to_trimesh(man), export.Stone('round', (STONE,), (0, 0, 0), (0, 0, 1), 'prong'), post


def poses() -> tuple:
    """Where each delivered stud lies in the photo."""
    out = []
    for i, (turn, (cx, cy), scale) in enumerate(STUDS):
        t = np.eye(4)
        t[:3, :3] = Rotation.from_rotvec(turn).as_matrix() * scale / PX_PER_MM
        t[:3, 3] = (cx - PHOTO_PX / 2) / PX_PER_MM, (PHOTO_PX / 2 - cy) / PX_PER_MM, 0
        home = np.eye(4)
        home[0, 3] = (0.5 - i) * PAIR_STEP            # back from its place in the file
        out.append(t @ home)
    return tuple(out)


def pair(metal, stone, post):
    """Both castings side by side in one file (a stud is its own mirror image), each with its stone and post."""
    move = [(-PAIR_STEP / 2, 0, 0), (PAIR_STEP / 2, 0, 0)]
    stones = [export.Stone(stone.shape, stone.size_mm, m, stone.direction, stone.setting) for m in move]
    posts = [(f'screw post {i}', post.copy().apply_translation(m)) for i, m in enumerate(move, 1)]
    return trimesh.util.concatenate([metal.copy().apply_translation(m) for m in move]), stones, posts


def build(photo) -> Piece:
    own_photo(photo, '846x846:0000000000000000101016281b8b0b0b'
                   '2a19161304070005000000000000000000000000000000004020e1c0e074f470d466e06c307800380000000000000000')
    cam = camera.facing((PHOTO_PX, PHOTO_PX), 1 / PX_PER_MM, (PHOTO_PX / 2, PHOTO_PX / 2))
    metal, stones, posts = pair(*stud())
    order = checklist.Order('earrings', '18k', 'white', bodies=2, design='N6', length_mm=6.7)
    return claws.open_piece(Piece(metal, stones, order, cam, [ReadStones('centre', 'round', 2, STONE)], tuple(posts),
                                  poses=poses()))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones,
                             findings=piece.findings,
                             as_set=piece.as_set)
    print('castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'], '| g', rep['grams'])
    look.beside_photo(photo, piece, out / 'views')[0].save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
