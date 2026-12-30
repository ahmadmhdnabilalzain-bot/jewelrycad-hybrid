"""rg230: a scroll ring with a tube-set diamond, from one photo to a signed-off STL (rg230, US 7).

    uv run python agent/pieces/rg230/build.py rg230.input.png out/      # from the repository's root

This is the worked example. `build(photo)` is the contract every agent/pieces/<id>/build.py follows (engine/bench/piece.py).

It shows the method of agent/METHOD.md: find the camera, trace on the photo, build in casting gauges, compare, sign off.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
from bench import camera, checklist, look, solids, strands, trace, wires
from bench.piece import Piece
from final_check import ReadStones

BORE = 17.35                                    # US 7
SCROLL = trace.Finger(9.66)                     # the wires' middle: they ride on the band, as the photo shows
FOOT, TOP = (1160, 519), (1151, 350)            # the tube: where it meets the finger, and its rim
TIPS, BALL = 'ABCDE', 0.9                        # the curls whose last point is a ball, and its mm (a wire is 0.7)
STONE = 1.5                                     # mm, a brilliant: 126 px across at 102 px/mm, less the bezel's lip
TRACE = {  # middle lines read on the photo, px
    'A': [(1008, 395), (964, 400), (878, 416), (815, 455), (755, 498), (717, 560), (712, 630), (737, 685), (790, 718),
          (853, 722), (915, 690), (948, 636), (940, 581), (903, 551), (852, 547), (831, 586)],
    'C': [(968, 397), (907, 393), (868, 375), (846, 336), (879, 306), (934, 287), (995, 291), (1030, 312), (1029, 343)],
    'B': [(1236, 248), (1142, 256), (1058, 258), (961, 244), (873, 229), (780, 235), (681, 264), (608, 318), (591, 375),
          (619, 416), (683, 422), (745, 383), (794, 336), (765, 309), (724, 303), (716, 328)],
    'E': [(896, 226), (886, 197), (910, 175), (962, 171), (1021, 179), (1057, 199), (1051, 224), (1012, 231)],
    'D': [(1236, 248), (1268, 246), (1310, 254), (1352, 268), (1396, 287), (1436, 306), (1474, 327), (1482, 338),
          (1452, 330), (1418, 308), (1385, 292)],
    'F': [(1140, 330), (1185, 297), (1236, 248)],
    'G': [(1445, 336), (1400, 319), (1345, 303), (1290, 284), (1236, 256)]}


def curves(cam) -> list[wires.Wire]:
    out = []
    for name, px in TRACE.items():
        p, lift = trace.to_chart(cam, SCROLL, px), 0.0
        if name == 'G':                          # this vine grows out of the band: it starts inside it and rises
            away = np.sign(p[0, 0])
            p = np.vstack([[p[0, 0] + away * 0.9, 0.0], [p[0, 0] + away * 0.2, 0.05], p])
            lift = np.interp(np.arange(len(p)), [0, 1, 4], [-0.45, -0.4, 0])
        out.append(wires.Wire(name, p, width=0.70, height=0.92, lift=lift))
    return out


def tube(cam) -> tuple[np.ndarray, float, float]:
    """The tube's middle on the band (s, v), and the radius of its rim, from its two ends in the photo."""
    from scipy.optimize import least_squares
    foot = trace.Finger(BORE / 2)

    def miss(q):
        p = foot.place(q[0], q[1], np.array([0.0, q[2]]))
        return (cam.project(p)[0] - [FOOT, TOP]).ravel()
    s, v, h = least_squares(miss, [0, 0, 2]).x
    return np.array([s, v]), BORE / 2 + h, float(np.abs(miss([s, v, h])).max())


def solid(cam, step: float = 0.04):
    """(metal, stones, each element's own metal: the shank as built, and what the tube setting adds to it)."""
    band = wires.RingBand(BORE, width=1.05, thickness=1.0, back_width=1.25, back_thickness=1.10)
    scrolls = curves(cam)
    tips = strands.Dots('tips', [w.points[-1] for w in scrolls if w.name in TIPS], BALL)
    metal = wires.solid(SCROLL, [*scrolls, tips], band, fillet=0.12, step=step)
    (s, v), rim, _ = tube(cam)
    foot = trace.Finger(BORE / 2 - 0.12)
    frame = seats.frame_at(foot.place(s, v), foot.normal(s, v))
    setting = seats.collet_setting(STONE, frame, height=rim - foot.r, sink=0.0, host_depth=1.0, base_wall=0.4)
    bare = seats.trimesh_to_manifold(metal).simplify(0.0004)
    man = seats.apply_settings(bare, [setting], max_faces=None)
    man = solids.only_body(man - wires.finger_hole(BORE), 'rg230')
    seat = setting.stones[0][1]
    gem = export.Stone('round', (STONE,), tuple(seat[:3, 3] + seat[:3, 2] * seats.girdle_height(STONE, 'collet')),
                       tuple(seat[:3, 2]), 'bezel', tuple(seat[:3, 0]))
    own = (('shank.plain', seats.manifold_to_trimesh(man ^ bare)), ('head.bezel', seats.manifold_to_trimesh(man - bare)))
    return seats.manifold_to_trimesh(man), [gem], own


def plain(cam) -> dict:
    """Order's plain_arc_deg and plain_section: the band without the scrolls, their balls and the tube setting."""
    band = wires.RingBand(BORE, width=1.05, thickness=1.0, back_width=1.25, back_thickness=1.10)
    scrolls = curves(cam)
    tips = strands.Dots('tips', [w.points[-1] for w in scrolls if w.name in TIPS], BALL)
    paths = [path for curve in (*scrolls, tips) for path in curve.paths(SCROLL)]
    s, v = tube(cam)[0]
    return wires.plain_band(band, paths, around=[(trace.Finger(BORE / 2 - 0.12).place(s, v), STONE)])


def build(photo) -> Piece:
    cam = camera.fit_ring(camera.photo_mask(photo), BORE, FOOT, TOP, ignore=[(400, 0, 2212, 760)])[0]
    metal, gems, own = solid(cam)
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg230', **plain(cam))
    return Piece(metal, gems, order, cam, [ReadStones('centre', 'round', 1, STONE)],   # one diamond on the photo
                 built=(('shank.plain', 1), ('head.bezel', 1)), element_metal=own)


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    cam = piece.camera
    print('camera', cam.overlap, cam.band)
    look.wires_over(photo, cam, SCROLL, curves(cam)).save(out / 'wires.png')
    over = look.outline(photo, cam, piece.metal)
    over['image'].save(out / 'outline.png')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(piece.metal, look.gems(piece.stones), cam, out / 'views', 'rose')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
