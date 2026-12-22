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

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]

import export
import seats
from bench import camera, checklist, look, rods
from bench.piece import Piece
from cad import heads
from final_check import ReadStones

STONE = 6.5                 # mm, 1 ct: the size at which the photo's post is the trade's 0.9 mm
CLAW_AT = (45, 135, 225, 315)
CLAW = [(-3.80, 2.52), (-2.9, 2.95), (-2.0, 3.22), (-1.0, 3.35), (-0.2, 3.38), (0.47, 3.31)]   # (height, radius)
CLAW_D = (1.10, 1.26, 1.34, 1.36, 1.36, 1.36)
BALL_D = 1.36
FRONT_RAIL = (3.00, -0.90, 0.70)      # radius, height, gauge
BACK_RAIL = (2.28, -3.80, 0.75)
SEAT_D, SEAT_AT, SEAT_HOLE = 1.7, -4.40, 1.2      # the ball that holds the post, clear of the stone's tip
POST_D, POST_END = 0.9, -14.2
THREAD, SMOOTH = 0.20, 0.3           # pitch; the length without thread behind the head
STUDS = (                             # as they lie in the photo: rotation vector, stone's middle (px), px per mm
    ((0.3299, -0.6598, -0.2170), (175.0, 413.8), 40.93),
    ((0.3473, 0.1094, -0.0063), (653.8, 465.3), 41.89))
PHOTO_PX, PX_PER_MM = 846, 41.4
PAIR_GAP = 3.0


def around(points, deg: float) -> np.ndarray:
    a = np.radians(deg)
    p = np.asarray(points, float)
    return np.stack([p[:, 1] * np.cos(a), p[:, 1] * np.sin(a), p[:, 0]], 1)


def stud(step: float = 0.035):
    """One stud: metal, its stone, its bought post."""
    parts = [rods.ring('front rail', *FRONT_RAIL), rods.ring('back rail', *BACK_RAIL)]
    for i, deg in enumerate(CLAW_AT, 1):
        parts += [rods.Rod(f'claw {i}', around(CLAW, deg), CLAW_D), rods.Rod(f'ball {i}', around(CLAW[-1:], deg), BALL_D),
                  rods.Rod(f'arm {i}', around([BACK_RAIL[1::-1], (BACK_RAIL[1], 0.0)], deg), 0.9)]   # hidden: to the post
    parts.append(rods.Rod('post seat', [(0, 0, SEAT_AT)], SEAT_D))
    man = seats.trimesh_to_manifold(rods.solid(parts, fillet=0.14, step=step)).simplify(0.0004)
    drop = -heads.girdle_z('round', STONE) - heads.proportions('round', STONE)['girdle'] / 2
    man -= heads.seat_cutter('round', STONE, STONE, depth=0.1, hole_ratio=None).translate([0, 0, drop])
    back = SEAT_AT - SEAT_D / 2
    man -= m3d.Manifold.cylinder(SEAT_HOLE + 1, (POST_D + 0.05) / 2, (POST_D + 0.05) / 2, 64).translate([0, 0, back - 1])
    man = max(man.decompose(), key=lambda m: m.volume())
    post = rods.threaded_post(POST_D, back + SEAT_HOLE, POST_END, THREAD, plain=SEAT_HOLE + SMOOTH)
    return seats.manifold_to_trimesh(man), export.Stone('round', (STONE,), (0, 0, 0), (0, 0, 1), 'prong'), post


def as_photographed(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """The pair where the photo shows it, for the comparison only."""
    from scipy.spatial.transform import Rotation
    out = []
    for turn, (cx, cy), scale in STUDS:
        t = np.eye(4)
        t[:3, :3] = Rotation.from_rotvec(turn).as_matrix() * scale / PX_PER_MM
        t[:2, 3] = (cx - PHOTO_PX / 2) / PX_PER_MM, (PHOTO_PX / 2 - cy) / PX_PER_MM
        out.append(mesh.copy().apply_transform(t))
    return trimesh.util.concatenate(out)


def pair(metal, stone, post):
    """Both castings side by side in one file (a stud is its own mirror image), each with its stone and post."""
    dx = float(np.ptp(metal.bounds, 0)[0]) + PAIR_GAP
    move = [(-dx / 2, 0, 0), (dx / 2, 0, 0)]
    stones = [export.Stone(stone.shape, stone.size_mm, m, stone.direction, stone.setting) for m in move]
    posts = [(f'screw post {i}', post.copy().apply_translation(m)) for i, m in enumerate(move, 1)]
    return trimesh.util.concatenate([metal.copy().apply_translation(m) for m in move]), stones, posts


def build(photo) -> Piece:
    cam = camera.facing((PHOTO_PX, PHOTO_PX), 1 / PX_PER_MM, (PHOTO_PX / 2, PHOTO_PX / 2))
    metal, stones, posts = pair(*stud())
    order = checklist.Order('earrings', '18k', 'white', bodies=2, design='N6')
    return Piece(metal, stones, order, cam, [ReadStones('centre', 'round', 2, STONE)], tuple(posts))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones,
                             findings=piece.findings)
    print('castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'], '| g', rep['grams'])
    metal, stone, post = stud()
    one = trimesh.util.concatenate([metal, post])
    shown, gems = as_photographed(one), as_photographed(look.gems([stone])[0])
    over = look.outline(photo, piece.camera, trimesh.util.concatenate([shown, gems]))
    over['image'].save(out / 'outline.png')
    print('outline', over['overlap'])
    views = look.render(shown, [gems], piece.camera, out / 'views', 'white', views=('photo',))
    views |= look.render(one, look.gems([stone]), piece.camera, out / 'views', 'white', views=look.VIEWS[1:])
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
