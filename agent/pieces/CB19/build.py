"""CB19: a pair of drop earrings in pierced honeycomb lace, a domed top, a stone link and a domed pear drop.

    python agent/pieces/CB19/build.py photo.png out/        # from the repository's root, engine environment

Every size is read on the photo (a straight front view) or is a named trade rule. No designer file exists for it here.
Each earring is two castings that hang in one another: top (plate, link stone, loop) and drop (loop, plate).
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import findings
import seats
from bench import camera, checklist, look, pierced
from final_check import ReadStones

PX_PER_MM = 13.8                    # the pair's height, 717 px, taken as 52 mm (decision: no size is given)
ORIGIN = (254, 420)                 # photo px of the left earring's frame origin
PAIR_APART = 24.3                   # mm between the two earrings' middle lines, read on the photo
RISE, ROLL = 1.6, 3.5               # mm: the plates curve down at their edges, where the lace turns dark
PITCH, WEB, SHEET = 1.30, 0.28, 0.55        # mm: cells counted on the photo; lattice gauge (CONVENTIONS §4)
RIM = 0.45                          # mm solid along the edge
STONE, LINK_STONE = 1.2, 2.2                # mm, brilliants
COLLET_H, LINK_H = 0.8, 1.4
LOOP_R, LOOP_D = 0.90, 0.70                 # mm: two loops of this size clear one another by R - D = 0.2
CLEAN = 0.00002                             # mm: merges the booleans' slivers, which round to nothing in an STL
ROUND = 96                                  # facets round a bar or a loop: under 4 deg each

TOP_CENTRE, DROP_CENTRE, LINK_AT = (255, 172), (251, 565), (255, 317)
TOP_EDGE = [(254, 63), (285, 69), (312, 84), (331, 106), (341, 131), (348, 165), (345, 186), (336, 203), (330, 225),
            (317, 247), (298, 263), (270, 280), (254, 284), (238, 280), (210, 265), (190, 246), (178, 222),
            (169, 200), (160, 183), (158, 164), (171, 136), (180, 108), (196, 88), (221, 71)]
DROP_EDGE = [(254, 347), (276, 360), (296, 379), (313, 406), (327, 433), (340, 463), (350, 492), (356, 522),
             (358, 556), (362, 577), (359, 602), (357, 642), (351, 682), (339, 716), (319, 745), (294, 766),
             (268, 779), (250, 781), (225, 776), (199, 765), (175, 745), (159, 724), (147, 695), (141, 660),
             (138, 620), (141, 580), (149, 540), (158, 505), (170, 470), (185, 440), (201, 414), (216, 386), (235, 358)]
TOP_STONES = [(254, 78), (209, 121), (306, 114), (172, 170), (254, 168), (335, 170), (210, 224), (305, 222),
              (254, 268)]
DROP_STONES = [(259, 372), (216, 418), (307, 428), (271, 473), (193, 528), (331, 526), (268, 571), (195, 628),
               (329, 627), (268, 693), (195, 722), (317, 724), (254, 762), (153, 568), (344, 568), (157, 668), (340, 668)]


def mm(px) -> np.ndarray:
    """Photo px to (x, y) mm in the left earring's frame."""
    return (np.asarray(px, float) - ORIGIN) * (1, -1) / PX_PER_MM


def shape(edge) -> pierced.Pillow:
    return pierced.Pillow(pierced.closed_curve(mm(edge)), RISE, ROLL)


def plate(edge, stones, seed: int) -> m3d.Manifold:
    """One pierced plate: solid under each collet, cells everywhere else."""
    pillow = shape(edge)
    foot = seats.collet_setting(STONE, seats.frame_at((0, 0, 0), (0, 0, 1)), height=COLLET_H, sink=SHEET).bases[0]
    seats_solid = [(*mm(p), foot.bounding_box()[3] + 0.12) for p in stones]      # the collet stands on solid metal
    holes = pierced.openings(pillow.outline, PITCH, WEB, RIM, keep_out=seats_solid, seed=seed)
    return pierced.bend(pierced.sheet(pillow.outline, holes, SHEET), pillow)


def bezel(edge, stone_px) -> seats.Setting:
    """A collet on a plate's face, sunk into the lace."""
    pillow, (x, y) = shape(edge), mm(stone_px)
    frame = seats.frame_at((x, y, pillow.height([(x, y)])[0]), pillow.normal(x, y))
    return seats.collet_setting(STONE, frame, height=COLLET_H, sink=SHEET, host_depth=0.8)


def loop(centre, plane: str) -> m3d.Manifold:
    """A round loop of round wire about `centre`, lying in the XY or the YZ plane."""
    ring = m3d.Manifold.revolve(m3d.CrossSection.circle(LOOP_D / 2, ROUND).translate((LOOP_R, 0)), 96)
    return (ring if plane == 'xy' else ring.rotate((0, 90, 0))).translate(tuple(centre))


def bar(a, b, diameter: float) -> m3d.Manifold:
    """A round bar from a to b with round ends."""
    ball = m3d.Manifold.sphere(diameter / 2, ROUND)
    return m3d.Manifold.batch_hull([ball.translate(tuple(a)), ball.translate(tuple(b))])


def surface(edge, px, depth: float) -> np.ndarray:
    """The point `depth` mm under a plate's face."""
    x, y = mm(px)
    return np.array([x, y, shape(edge).height([(x, y)])[0] - depth])


def post_boss() -> tuple[m3d.Manifold, m3d.Manifold, np.ndarray]:
    """The boss behind the top's centre stone, its blind hole, and where the post's root stands."""
    back = surface(TOP_EDGE, TOP_CENTRE, SHEET - 0.1)
    boss = m3d.Manifold.cylinder(1.4, 1.1, 1.1, 96).translate((back[0], back[1], back[2] - 1.4))
    hole = m3d.Manifold.cylinder(0.9, 0.475, 0.475, 72).translate((back[0], back[1], back[2] - 1.41))
    return boss, hole, back + (0, 0, -0.55)


def left_earring() -> tuple[list[m3d.Manifold], list[seats.Setting], np.ndarray]:
    """(top casting, drop casting), the settings, and the post's root."""
    top_set = [bezel(TOP_EDGE, p) for p in TOP_STONES]
    drop_set = [bezel(DROP_EDGE, p) for p in DROP_STONES]
    x, y = mm(LINK_AT)
    link_set = seats.collet_setting(LINK_STONE, seats.frame_at((x, y, -0.45), (0, 0, 1)), height=LINK_H, sink=0.0,
                                    host_depth=0.6)
    top_end = surface(TOP_EDGE, TOP_EDGE[12], SHEET / 2)
    drop_end = surface(DROP_EDGE, DROP_EDGE[0], SHEET / 2)
    loop_a = np.array([x, y - LINK_STONE / 2 - 0.35, -1.8])        # behind the plates, out of sight from the front
    loop_b = loop_a - (0, LOOP_R, 0)
    boss, hole, post = post_boss()
    top = plate(TOP_EDGE, TOP_STONES, seed=1) + boss
    top += bar(top_end + (0, 0.3, 0), (x, y + 0.9, -0.3), 0.9) + bar((x, y + 0.9, -0.4), (x, y - 0.6, -0.55), 0.9)
    top += loop(loop_a, 'xy') + bar((x, y - 0.6, -0.55), loop_a + (0, LOOP_R, 0), 0.6)
    drop = plate(DROP_EDGE, DROP_STONES, seed=2) + loop(loop_b, 'yz')
    elbow = np.array([x, loop_b[1] - LOOP_R - 0.25, -0.7])          # first away from the other loop, then up
    drop += bar(loop_b - (0, LOOP_R, 0), elbow, 0.8) + bar(elbow, drop_end - (0, 0.4, 0), 0.8)
    top = seats.apply_settings(top, [*top_set, link_set], max_faces=None) - hole
    drop = seats.apply_settings(drop, drop_set, max_faces=None) - link_set.bases[0]
    return [top.simplify(CLEAN), drop.simplify(CLEAN)], [*top_set, link_set, *drop_set], post


def stones_of(settings, mirror: bool, shift: float) -> list[export.Stone]:
    out = []
    for st in settings:
        size, seat, kind = st.stones[0]
        centre = seat[:3, 3] + seat[:3, 2] * seats.girdle_height(size, kind)
        axis, along = seat[:3, 2].copy(), seat[:3, 0].copy()
        if mirror:
            centre, axis, along = centre * (-1, 1, 1), axis * (-1, 1, 1), along * (-1, 1, 1)
        out.append(export.Stone('round', (size,), tuple(centre + (shift, 0, 0)), tuple(axis), 'bezel', tuple(along)))
    return out


def build():
    """The pair's metal (four castings), its stones and the two bought posts."""
    parts, settings, post = left_earring()
    solids = [p for p in parts] + [p.mirror((1, 0, 0)).translate((PAIR_APART, 0, 0)) for p in parts]
    metal = trimesh.util.concatenate([seats.manifold_to_trimesh(max(p.decompose(), key=lambda q: q.volume()))
                                      for p in solids])
    gems = stones_of(settings, False, 0.0) + stones_of(settings, True, PAIR_APART)
    bought = findings.ear_post(18).solid
    posts = []
    for i, x in enumerate((post[0], PAIR_APART - post[0])):
        man = seats.cq_to_manifold(bought).translate((x, post[1], post[2]))
        posts.append((f'ear post {i + 1}', seats.manifold_to_trimesh(man)))
    gap = min(parts[0].min_gap(parts[1], 1.0), 1.0)
    if gap < 0.15:
        raise ValueError(f'the drop does not hang free: {gap:.2f} mm between the two castings, at least 0.15 mm')
    return metal, gems, posts


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cam = camera.facing((843, 843), 1 / PX_PER_MM, ORIGIN)
    metal, gems, posts = build()
    over = look.outline(photo, cam, metal)
    over['image'].save(out / 'outline.png')
    small = [s for s in gems if s.size_mm[0] == STONE]
    order = checklist.Order('earrings', '18k', 'white', bodies=4, design='CB19')
    seen = [ReadStones('accent', 'round', len(small), STONE), ReadStones('accent', 'round', 2, LINK_STONE)]
    rep = checklist.sign_off(metal, gems, order, out, photo_stones=seen, findings=posts)
    print('outline', over['overlap'], '| grams', rep['grams'], '| faces', rep['faces'], '| castable', rep['castable'],
          '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(metal, [export.gem_mesh(g) for g in gems], cam, out / 'views', 'white')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
