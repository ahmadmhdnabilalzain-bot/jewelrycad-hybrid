"""rg230: a scroll ring with a tube-set diamond, from one photo to a signed-off STL (rg230, US 7).

    uv run python agent/pieces/rg230/build.py rg230.input.png out/      # from the repository's root

This is the worked example. `build(photo)` is the contract every agent/pieces/<id>/build.py follows (engine/bench/piece.py).

It shows the method of agent/METHOD.md: find the camera, trace on the photo, build in casting gauges, compare, sign off.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import castability as c
import export
import manifold3d as m3d
import seats
from bench import camera, checklist, crevices, look, solids, trace, wires
from bench.piece import Piece
from final_check import ReadStones

BORE = 17.35                                    # US 7
SCROLL = trace.Finger(9.66)                     # the wires' middle: they ride on the band, as the photo shows
FOOT, TOP = (1160, 519), (1151, 350)            # the tube: where it meets the finger, and its rim
TIPS = 'ABCE'                                   # the curls: each swells into its rounded end, one flowing piece
END, END_HIGH, SWELL = 0.95, 1.04, 1.3          # mm across and high at a curl's end, and the length it swells over
# The band's (head, back) mm, fitted to the photo's silhouette: 0.75 wide at the head on the photo, built 0.8, the floor
# castability.THRESHOLDS['shank'] fails under.
WIDTH, THICK = (0.8, 1.05), (1.05, 1.00)
PROUD = 0.02
STONE = 1.4                                     # mm, a brilliant: the tube's opening is 144 px at 102 px/mm
RIM = 0.36                                      # mm, the tube's wall at the lip: it is 216 px across outside
WIRE = 0.62                                     # mm across, measured on the photo (A, B, C: 0.72 to 0.83 with shading)
TRACE = {  # middle lines read on the photo, px
    'A': [(1058, 397), (1008, 395), (964, 400), (878, 416), (815, 455), (755, 498), (717, 560), (712, 630), (737, 685), (790, 718),
          (853, 722), (915, 690), (948, 636), (940, 581), (903, 551), (852, 547), (831, 586)],
    'C': [(968, 397), (907, 393), (868, 375), (846, 336), (879, 306), (934, 287), (995, 291), (1030, 312), (1029, 343)],
    'B': [(1236, 248), (1142, 256), (1058, 258), (961, 244), (873, 229), (780, 235), (681, 264), (608, 318), (591, 375),
          (619, 416), (683, 422), (745, 383), (794, 336), (765, 309), (724, 303), (716, 328)],
    'E': [(896, 226), (886, 197), (910, 175), (962, 171), (1021, 179), (1057, 199), (1051, 224), (1012, 231)],
    'D': [(1486, 340), (1446, 318), (1396, 291), (1352, 272), (1310, 258), (1268, 250), (1236, 248)],
    'H': [(1392, 352), (1345, 336), (1294, 311), (1256, 286), (1236, 256)],       # the upper side of the V behind the tube
    'F': [(1138, 362), (1140, 330), (1185, 297), (1236, 248)],
    'G': [(1445, 336), (1400, 319), (1345, 303), (1290, 284), (1236, 256)]}


def crisp_band(n: int = 1440) -> m3d.Manifold:
    """The band as an exact ring of rectangular section: its faces meet in the photo's crisp edges, which the blended
    solid's grid can only round. Proud of the blended band, so that the blended skin, uneven by a few um, never breaks through it."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    f = (1 + np.sin(a)) / 2                                        # 0 at the back, 1 at the head
    half = (WIDTH[1] * (1 - f) + WIDTH[0] * f) / 2 + PROUD
    out = BORE / 2 + THICK[1] * (1 - f) + THICK[0] * f + PROUD
    r = np.stack([np.full(n, BORE / 2 - 0.2), out, out, np.full(n, BORE / 2 - 0.2)], 1)
    y = np.stack([-half, -half, half, half], 1)
    points = np.stack([r * np.cos(a)[:, None], y, r * np.sin(a)[:, None]], 2).reshape(-1, 3)
    i = np.arange(n)[:, None] * 4 + np.arange(4)
    j, k = np.roll(i, -1, 0), np.roll(i, -1, 1)
    faces = np.r_[np.stack([i, j, np.roll(j, -1, 1)], 2), np.stack([i, np.roll(j, -1, 1), k], 2)].reshape(-1, 3)
    ring = trimesh.Trimesh(points, faces, process=False)
    if ring.volume < 0:
        ring.invert()
    return seats.trimesh_to_manifold(ring)


def curves(cam) -> list[wires.Wire]:
    out = []
    for name, px in TRACE.items():
        p, lift = trace.to_chart(cam, SCROLL, px), 0.0
        if name in 'DGH':                        # these grow out of the band: each starts inside it and rises
            away = np.sign(p[0, 0])
            p = np.vstack([[p[0, 0] + away * 0.9, 0.0], [p[0, 0] + away * 0.2, 0.05], p])
            lift = np.interp(np.arange(len(p)), [0, 1, 4], [-0.45, -0.4, 0])
        width, height = WIRE, 0.86
        if name in TIPS:
            along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
            # points close enough for the swell to be smooth, wherever the trace's own are
            at = np.union1d(along, np.arange(along[-1] - SWELL, along[-1], 0.1).clip(0))
            p = np.stack([np.interp(at, along, q) for q in p.T], 1)
            swell = np.clip((at - along[-1] + SWELL) / SWELL, 0, 1) ** 2
            width, height = WIRE + (END - WIRE) * swell, 0.86 + (END_HIGH - 0.86) * swell
        out.append(wires.Wire(name, p, width=width, height=height, lift=lift))
    return out


def tube(cam) -> tuple[np.ndarray, float, float]:
    """The tube's middle on the band (s, v), and the radius of its rim, from its two ends in the photo."""
    from scipy.optimize import least_squares
    foot = trace.Finger(BORE / 2)

    def miss(q):
        p = foot.place(q[0], q[1], np.array([0.0, q[2]]))
        return (cam.project(p)[0] - [(TOP[0], FOOT[1]), TOP]).ravel()     # the tube stands straight in the photo
    s, v, h = least_squares(miss, [0, 0, 2]).x
    return np.array([s, v]), BORE / 2 + h, float(np.abs(miss([s, v, h])).max())


def solid(cam, step: float = 0.04):
    """(metal, stones, each element's own metal: the shank as built, and what the tube setting adds to it)."""
    band = wires.RingBand(BORE, width=WIDTH[0], thickness=THICK[0], back_width=WIDTH[1], back_thickness=THICK[1])
    scrolls = curves(cam)
    metal = wires.solid(SCROLL, scrolls, band, fillet=0.12, step=step)
    (s, v), rim, _ = tube(cam)
    foot = trace.Finger(BORE / 2 - 0.12)
    frame = seats.frame_at(foot.place(s, v), foot.normal(s, v))
    setting = seats.collet_setting(STONE, frame, height=rim - foot.r, sink=0.0, host_depth=1.0, base_wall=0.46, lip_wall=RIM)
    bare = seats.trimesh_to_manifold(metal).simplify(0.0004)
    man = seats.apply_settings(bare + crisp_band(), [setting], max_faces=None)
    seat = setting.stones[0][1]
    # the photo's lip is round inside and out: the tube's flat top gives way to a torus as wide as its wall
    r, top = RIM / 2, setting.meta['lip'] - RIM / 2
    flat = m3d.Manifold.cylinder(1.0, STONE / 2 + RIM + 0.02, circular_segments=180).translate((0, 0, top))
    lip = m3d.CrossSection.circle(r, 96).translate((STONE / 2 + r, top)).revolve(180)
    man = (man - flat.transform(seat[:3])) + lip.transform(seat[:3])
    man = solids.only_body(man - wires.finger_hole(BORE), 'rg230')
    gem = export.Stone('round', (STONE,), tuple(seat[:3, 3] + seat[:3, 2] * seats.girdle_height(STONE, 'collet')),
                       tuple(seat[:3, 2]), 'bezel', tuple(seat[:3, 0]))
    own = (('shank.plain', seats.manifold_to_trimesh(man ^ bare)), ('head.bezel', seats.manifold_to_trimesh(man - bare)))
    return seats.manifold_to_trimesh(man), [gem], own


def build(photo) -> Piece:
    cam = camera.fit_ring(camera.photo_mask(photo), BORE, FOOT, TOP, ignore=[(400, 0, 2212, 760)])[0]
    metal, gems, own = solid(cam)
    order = checklist.Order('ring', '18k', 'rose', inner_diameter_mm=BORE, design='rg230')
    # where wires all but touch (under the gap a casting fills in), the photo shows them run into one: closed low down
    metal = crevices.close(metal, gems, order, c.MIN_OPENING_MM)[0]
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
