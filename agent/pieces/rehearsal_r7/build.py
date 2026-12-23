"""rehearsal_r7: a pair of stone-cluster drop earrings, 18k white, cubic zirconia. Photo to Piece.

    PYTHONPATH=engine python agent/pieces/rehearsal_r7/build.py photo.jpg out/ [standard|both]

Each earring is two castings: a round cluster (1 + 8 stones, ear arch behind its top) and a pear drop (1 pear + 10
stones), joined by a knuckle hinge on a bought pin. The photo is taken face on, so the pieces are modelled where the
photo shows them: z = 0 is the stones' girdle plane, +Z to the viewer. Stones are set after casting.

Every number read on the photo is in the photo's pixels (LAYOUT), converted by one rule (`mm`).
`plate` is the only difference between the standard and the lightweight version.
"""
import sys
from functools import cache
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'engine')]

import export
import seats
from bench import camera, checklist, versions
from bench.piece import Piece
from final_check import ReadStones

PHOTO_SIZE = (4000, 3611)
PX_PER_MM = 49.72                    # the ordered 40 mm, ear arch to drop's foot
STANDARD, LIGHT = 2.2, 1.7           # plate depth behind the face, mm
FACE_Z = 0.45                        # the face over the girdle plane: the bezel wall the setter closes
STONE = 'chrysoberyl_cz'                 # zirconia in the photo's pale yellow green
RIM = 0.42                           # least metal outside a girdle
SCALLOP = 0.3                        # how far the circle and pear stay inside, so that the stones' rims show
GAP = 0.32                           # least metal between two girdles: the photo's stones nearly meet
START, GROW, NUDGE, TURN, STRAY = 0.55, 0.08, 0.12, 4.0, 1.0   # fitting steps (mm, mm, degrees), and how far a stone may leave the photo
HOLE = 0.6                           # through-hole x stone width
BEAD_D, BEAD_Z = 0.85, FACE_Z - 0.05
SEGMENTS = 96
EARRING_X = (-15.26, 16.89)          # the two earrings' middles
CLUSTER_Y, CLUSTER_R = 13.22, 8.1
DROP_Y, DROP_R = -9.85, 7.65         # the pear drop's round foot
APEX_Y = 2.8                         # where the drop's neck starts
# the drop's taper read on the photo: (height over the round foot's middle, half width); it bulges, it is no straight cone
TAPER = ((0.0, 7.65), (1.5, 7.55), (3.5, 7.1), (5.5, 6.35), (7.0, 5.55), (8.5, 4.6), (10.0, 3.55), (11.1, 2.75),
         (12.2, 2.0), (13.2, 1.25), (13.8, 0.6))
HINGE_Y, KNUCKLE_R, BORE_D, PIN_D, PLAY = 4.0, 1.0, 0.9, 0.8, 0.15
ARCH_AT, ARCH_R, ARCH_D = (0.6, 20.3), 2.2, 1.0
POST_D, POST_LEN = 0.8, 10.5

# (cut, centre x, centre y, length, width) as read on the enlarged left earring, mm from each part's middle.
# A cushion's length points away from the cluster's middle.
CLUSTER = (
    ('round', 0.00, 0.00, 6.7, 6.7),
    ('wedge', 0.45, 5.75, 3.85, 4.5),
    ('wedge', -3.95, 4.40, 3.9, 4.2),
    ('wedge', 4.65, 4.05, 4.0, 4.2),
    ('wedge', -5.70, 0.10, 4.0, 4.3),
    ('wedge', 5.75, -0.05, 3.9, 4.4),
    ('wedge', -4.35, -3.85, 4.0, 4.4),
    ('wedge', -0.40, -5.80, 3.75, 4.6),
    ('wedge', 4.15, -4.30, 4.3, 4.45),
)
DROP = (     # measured from the middle of the drop's round foot
    ('pear', -0.20, 2.15, 9.0, 6.0),
    ('wedge', -0.05, 11.15, 3.8, 4.0),
    ('wedge', -2.45, 8.55, 3.6, 3.9),
    ('wedge', 2.25, 8.25, 3.6, 3.8),
    ('wedge', -4.65, 5.55, 3.9, 4.0),
    ('wedge', 4.20, 5.30, 3.8, 4.0),
    ('wedge', -5.55, 1.45, 3.9, 3.9),
    ('wedge', 5.30, 1.35, 3.8, 3.9),
    ('wedge', -4.35, -2.95, 4.0, 4.2),
    ('wedge', 0.00, -4.60, 4.1, 5.1),
    ('wedge', 4.40, -2.75, 3.9, 4.3),
)


def outward(shape: str, x: float, y: float) -> np.ndarray:
    """The stone's length direction: a pear points up, a cushion away from the middle of its cluster."""
    if shape == 'pear':
        return np.array([0.0, 1.0, 0.0])
    n = np.hypot(x, y)
    return np.array([0.0, 1.0, 0.0]) if n < 0.1 else np.array([x / n, y / n, 0.0])


def outline2d(shape: str, x: float, y: float, L: float, W: float, u=None, grow: float = 0.0) -> m3d.CrossSection:
    """A girdle outline in place, its length along `u`, grown by `grow`."""
    u = outward(shape, x, y) if u is None else u
    p = seats.stone_outline(shape, L, W) @ np.array([[u[0], u[1]], [-u[1], u[0]]]) + (x, y)
    cs = m3d.CrossSection([p])
    return cs.offset(grow, m3d.JoinType.Round, circular_segments=SEGMENTS) if grow else cs


def circle(x: float, y: float, r: float) -> m3d.CrossSection:
    return m3d.CrossSection.circle(r, SEGMENTS).translate((x, y))


def drop_edge(x: float, y: float) -> m3d.CrossSection:
    """The drop's outline: the round foot and the photo's taper above it."""
    right = [(x + w, y + h) for h, w in TAPER]
    left = [(x - w, y + h) for h, w in reversed(TAPER)]
    return circle(x, y, DROP_R) + m3d.CrossSection([right + left])


def slab(cs: m3d.CrossSection, depth: float) -> m3d.Manifold:
    """The plate: straight sides, the last 0.3 mm of the face drawn in as a soft edge."""
    low = m3d.Manifold.extrude(cs, depth + FACE_Z - 0.3).translate((0, 0, -depth))
    steps = [m3d.Manifold.extrude(cs.offset(-0.18 * (1 - np.cos(a)), m3d.JoinType.Round), 0.3 * np.sin(a))
             .translate((0, 0, FACE_Z - 0.3)) for a in np.linspace(0.2, np.pi / 2, 8)]
    return low + m3d.Manifold.batch_boolean(steps, m3d.OpType.Add)


def turned(u, deg: float) -> np.ndarray:
    a = np.radians(deg)
    return np.array([u[0] * np.cos(a) - u[1] * np.sin(a), u[0] * np.sin(a) + u[1] * np.cos(a), 0.0])


def fit_layout(layout, edge: m3d.CrossSection) -> list:
    """The photo's stones grown, nudged and turned until they fill the part as the photo's do: GAP between girdles, RIM
    to the edge. The first stone (the middle one) stays. Deterministic, so both weights get the same stones.
    Returns rows (shape, x, y, L, W, length direction)."""
    room = edge.offset(-RIM, m3d.JoinType.Round, circular_segments=SEGMENTS)
    rows = [(*layout[0], outward(*layout[0][:3]))]
    rows += [(sh, x, y, L * START, W * START, outward(sh, x, y)) for sh, x, y, L, W in layout[1:]]
    wide = [outline2d(*r, grow=GAP / 2) for r in rows]

    def fits(i: int, row) -> bool:
        if (outline2d(*row) - room).area() > 1e-3:
            return False
        mine = outline2d(*row, grow=GAP / 2)
        return all((mine ^ other).area() < 1e-3 for j, other in enumerate(wide) if j != i)

    for _ in range(90):
        moved = False
        for i in sorted(range(1, len(rows)), key=lambda k: rows[k][3] * rows[k][4]):    # the smallest first
            shape, x, y, L, W, u = rows[i]
            for dL, dW in ((GROW, GROW), (GROW, 0), (0, GROW), (GROW, -GROW / 2), (-GROW / 2, GROW)):
                for dx, dy, turn in ((0, 0, 0), (NUDGE, 0, 0), (-NUDGE, 0, 0), (0, NUDGE, 0), (0, -NUDGE, 0),
                                     (0, 0, TURN), (0, 0, -TURN)):
                    new = (shape, x + dx, y + dy, rows[i][3] + dL, rows[i][4] + dW, turned(u, turn))
                    near = np.hypot(new[1] - layout[i][1], new[2] - layout[i][2]) <= STRAY and min(new[3:5]) > 1.5
                    if near and new[3] <= layout[i][3] * 1.4 and new[4] <= layout[i][4] * 1.35 and fits(i, new):
                        rows[i], wide[i], moved = new, outline2d(*new, grow=GAP / 2), True
                        shape, x, y, L, W, u = new
                        break
        if not moved:
            break
    return [(sh, x, y, round(L, 2), round(W, 2), u) for sh, x, y, L, W, u in rows]


def seat(stone, depth: float):
    """(cutter, the stone) for one row of a fitted layout."""
    shape, x, y, L, W, u = stone
    z = -seats.girdle_level(shape, W)
    frame = seats.frame_at((x, y, z), (0, 0, 1), u)
    cut = seats.fancy_seat(shape, L, W, frame, depth + z + 0.5, hole_ratio=HOLE).cutters[0]
    size = (W,) if shape == 'round' else (L, W)
    return cut, export.Stone(shape, size, (x, y, 0.0), (0, 0, 1), 'bezel', tuple(u), STONE)


def ball(x: float, y: float, z: float, d: float) -> m3d.Manifold:
    return m3d.Manifold.sphere(d / 2, 80).translate((x, y, z))


def beads(layout, edge: m3d.CrossSection) -> list:
    """Where the photo shows the silver nubs: between neighbouring outer stones, at the rim and at the inner corner."""
    mid = np.array(layout[0][1:3])
    ring = sorted(layout[1:], key=lambda s: np.arctan2(s[2] - mid[1], s[1] - mid[0]))
    loop = edge.to_polygons()[0]
    out = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        between = (np.array(a[1:3]) + np.array(b[1:3])) / 2
        u = (between - mid) / np.linalg.norm(between - mid)
        rim = loop[np.argmin(np.abs((loop - mid) @ (u[1], -u[0])) + 1e3 * ((loop - mid) @ u < 0))]
        out += [ball(*(rim - 0.3 * u), BEAD_Z, BEAD_D), ball(*(between - 1.35 * u), BEAD_Z, BEAD_D * 0.95)]
    return out


def barrel(x0: float, x1: float, z: float, r: float) -> m3d.Manifold:
    """A cylinder along X from x0 to x1 on the hinge line."""
    return m3d.Manifold.cylinder(x1 - x0, r, r, 80).rotate((0, 90, 0)).translate((x0, HINGE_Y, z))


def box(x0, x1, y0, y1, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def arch(depth: float) -> m3d.Manifold:
    """The ear arch standing over the cluster, at its back."""
    a = np.linspace(0, 2 * np.pi, 97)[:-1]
    at = [(ARCH_AT[0] + ARCH_R * np.cos(t), ARCH_AT[1] + ARCH_R * np.sin(t)) for t in a]
    balls = [ball(x, y, -depth + ARCH_D / 2, ARCH_D) for x, y in at]
    return m3d.Manifold.batch_boolean(
        [m3d.Manifold.batch_hull([p, q]) for p, q in zip(balls, balls[1:] + balls[:1])], m3d.OpType.Add)


def set_stones(body: m3d.Manifold, layout, edge, depth: float):
    cuts, stones = zip(*(seat(s, depth) for s in layout))
    body += m3d.Manifold.batch_boolean(beads(layout, edge), m3d.OpType.Add)
    return body - m3d.Manifold.batch_boolean(list(cuts), m3d.OpType.Add), list(stones)


def placed(layout, x: float, y: float) -> list:
    return [(s, sx + x, sy + y, L, W) for s, sx, sy, L, W in layout]


@cache
def layouts() -> tuple:
    """The fitted stones of one earring at x = 0, the same for both of the pair and both weights."""
    return (fit_layout(placed(CLUSTER, 0, CLUSTER_Y), circle(0, CLUSTER_Y, CLUSTER_R)),
            fit_layout(placed(DROP, 0, DROP_Y), drop_edge(0, DROP_Y)))


def moved(rows, x: float) -> list:
    return [(shape, sx + x, sy, L, W, u) for shape, sx, sy, L, W, u in rows]


def scalloped(core: m3d.CrossSection, rows) -> m3d.CrossSection:
    """The outline as the photo has it: each outer stone's own rim stands out of the circle or pear."""
    for row in rows:
        core += outline2d(*row, grow=RIM)
    return core


def earring(x: float, depth: float):
    """One earring at x: (cluster metal, drop metal, stones, bought parts)."""
    z = -depth / 2
    top, low = (moved(rows, x) for rows in layouts())
    top_edge = scalloped(circle(x, CLUSTER_Y, CLUSTER_R - SCALLOP), top)
    low_edge = scalloped(drop_edge(x, DROP_Y).offset(-SCALLOP, m3d.JoinType.Round), low)

    cluster = slab(top_edge, depth) + arch(depth).translate((x, 0, 0))
    cluster, top_stones = set_stones(cluster, top, top_edge, depth)
    drop = slab(low_edge, depth)
    drop, low_stones = set_stones(drop, low, low_edge, depth)

    # the hinge: two knuckles under the cluster, one on the drop's neck between them
    mine, theirs = [(x - 1.95, x - 0.95), (x + 0.95, x + 1.95)], (x - 0.8, x + 0.8)
    drop -= m3d.Manifold.batch_boolean([barrel(a - PLAY, b + PLAY, z, KNUCKLE_R + PLAY) for a, b in mine], m3d.OpType.Add)
    cluster -= barrel(theirs[0] - PLAY, theirs[1] + PLAY, z, KNUCKLE_R + PLAY)
    for a, b in mine:
        cluster += barrel(a, b, z, KNUCKLE_R) + box(a, b, HINGE_Y, HINGE_Y + 1.7, z - KNUCKLE_R, z + KNUCKLE_R)
    drop += barrel(*theirs, z, KNUCKLE_R) + box(*theirs, APEX_Y - 0.3, HINGE_Y, z - 0.75, z + 0.75)
    bore = barrel(x - 3, x + 3, z, BORE_D / 2)
    cluster, drop = cluster - bore, drop - bore

    pin = barrel(x - 2.1, x + 2.1, z, PIN_D / 2)
    post_at = (x + ARCH_AT[0], ARCH_AT[1] + ARCH_R)
    post = m3d.Manifold.cylinder(POST_LEN, POST_D / 2, POST_D / 2, 64).translate((*post_at, -depth - POST_LEN + 0.3))
    parts = [('hinge pin', seats.manifold_to_trimesh(pin)), ('ear post', seats.manifold_to_trimesh(post))]
    return body_of(cluster, 'cluster'), body_of(drop, 'drop'), top_stones + low_stones, parts


def body_of(man: m3d.Manifold, name: str) -> trimesh.Trimesh:
    """The one casting: crumbs under 0.5 mm3 that a cut leaves are dropped, a second real body is an error."""
    bodies = sorted(man.decompose(), key=lambda m: -m.volume())
    if len(bodies) > 1 and bodies[1].volume() > 0.5:
        raise ValueError(f'{name}: falls apart, second body {bodies[1].volume():.2f} mm3 at {bodies[1].bounding_box()}')
    return seats.manifold_to_trimesh(bodies[0].simplify(0.0005))


def build(photo, light: bool = False) -> Piece:
    cam = camera.facing(PHOTO_SIZE, 1 / PX_PER_MM, (PHOTO_SIZE[0] / 2, PHOTO_SIZE[1] / 2))
    metals, stones, parts = [], [], []
    for i, x in enumerate(EARRING_X, 1):
        cluster, drop, mine, bought = earring(x, LIGHT if light else STANDARD)
        metals += [cluster, drop]
        stones += mine
        parts += [(f'{name} {i}', mesh) for name, mesh in bought]
    order = checklist.Order('earrings', '18k', 'white', bodies=4, design='rehearsal_r7')
    seen = [ReadStones('centre', 'round', 2, 6.7), ReadStones('centre', 'pear', 2, 9.2),
            ReadStones('accent', 'cushion', 36, 4.3)]
    remarks = ('stones are bezel/bead set after casting', 'join drop to cluster with the 0.8 mm pin, rivet its ends',
               'solder the 0.8 mm ear post to the back of the arch')
    return Piece(trimesh.util.concatenate(metals), stones, order, cam, seen, tuple(parts), remarks=remarks,
                 built=(('head.cluster', 4),))


def main(photo: str, out: str, which: str = 'both') -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    if which == 'standard':
        rep = {'standard': versions.standard(piece, out, photo), 'lightweight': None}
    else:
        rep = versions.two_versions(piece, out, lighter=build(photo, light=True), photo=photo)
    for name in ('standard', 'lightweight'):
        r = rep[name]
        if r:
            print(name, '| castable', r['castable'], '| failing', r['failing'], '| notes', r['notes'], '|', r['weight'])
        else:
            print(name, 'not made:', rep.get('lightweight_reason'))
    return 0 if rep['standard']['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:4]))
