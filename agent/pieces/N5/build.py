"""N5: a solitaire in a square four-claw box, hung between two chain ends, from one front photo.

    python agent/pieces/N5/build.py photo.png out/          # from the repository's root, engine environment

Cast: the head with its two chain eyes (one body). Bought: the machine cable chain and its clasp (not in the STL).
Numbers read on the photo are in px of the 834 px picture; the scale is the one decision the photo cannot settle.
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
import trimesh
from bench import camera, checklist, claws, look
from bench.piece import Piece
from cad import chains
from cad import contour as K
from cad import heads
from final_check import ReadStones

STONE = 6.5                     # mm, 1.00 ct brilliant: the order's decision, the photo gives no scale
PX = 134                        # the stone's width on the photo, and the head's: the stone reaches the box's faces
CENTRE = (413, 635)             # the stone's middle on the photo
MM = STONE / PX                 # mm per px
TILT = -12.0                    # deg: the box is seen a little from below (the depth of its bottom posts, 19 px)
POST = 34 * MM                  # corner post, square
HALF = STONE / 2
AT = HALF - POST / 2            # post centres at (±AT, ±AT)
ZG = heads.girdle_z('round', STONE)                    # girdle bottom above the seat plane
CROWN = heads.proportions('round', STONE)
ZT = ZG + CROWN['girdle']                               # girdle top
BACK = ZG - CROWN['pavilion'] - 0.55                    # the box's back, clear under the culet
FOOT_H = 0.85                   # height (in z) of the feet that draw the open C on each face
FOOT_W = 0.8
GAP = 26 * MM                   # the opening in the middle of each face's base
RING_R, RING_D = 2.3, 0.9       # seat ring under the stone that joins the four posts
TIP_R = 0.42 * STONE            # claw tips reach this radius: 0.5 over the girdle
CAP_D = 0.65                    # height of the claw's pad over the girdle top
EYE_ID, EYE_WIRE = 0.6, 0.55    # a soldered ring each side for the chain's end ring
EYE_SINK = 0.27                 # half the wire, so the hole stays clear
EYE_Y = (CENTRE[1] - 583) * MM  # the chain leaves the head here
SIGNS = [(-1, 1), (1, 1), (1, -1), (-1, -1)]
CHAIN_LINK = (5.1 * MM, 18 * MM, 40 * MM)    # machine cable chain: width and length read on the photo; a wire over width / 3.5 does not link
CHAIN_PX = {                    # the chain's middle line, from each eye upwards
    'left': [(337, 583), (300, 535), (250, 465), (200, 385), (150, 300), (100, 210), (60, 140)],
    'right': [(488, 581), (515, 545), (560, 478), (620, 385), (680, 295), (740, 195), (770, 140)]}


def box(x0, x1, y0, y1, z0, z1, round_r: float = 0.2) -> m3d.Manifold:
    """A block with rounded edges: the hull of eight balls."""
    r = min(round_r, (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2)
    return m3d.Manifold.batch_hull([K.ball(r, (x, y, z)) for x in (x0 + r, x1 - r) for y in (y0 + r, y1 - r)
                                    for z in (z0 + r, z1 - r)])


def posts() -> list[m3d.Manifold]:
    """Four corner posts, back to just over the girdle."""
    return [box(sx * AT - POST / 2, sx * AT + POST / 2, sy * AT - POST / 2, sy * AT + POST / 2, BACK, ZT + 0.15)
            for sx, sy in SIGNS]


def feet() -> list[m3d.Manifold]:
    """From each post's foot, along both faces, towards the middle: with the gap between, the face reads as a C."""
    inner, out = GAP / 2, []
    for sx, sy in SIGNS:
        x = sorted([sx * inner, sx * AT])
        y = sorted([sy * HALF, sy * (HALF - FOOT_W)])
        out.append(box(*x, *y, BACK, BACK + FOOT_H))
        y2 = sorted([sy * inner, sy * AT])
        x2 = sorted([sx * HALF, sx * (HALF - FOOT_W)])
        out.append(box(*x2, *y2, BACK, BACK + FOOT_H))
    return out


def seat_ring() -> m3d.Manifold:
    z = ZG - CROWN['pavilion'] * (1 - RING_R / HALF) - 0.15
    circle = m3d.CrossSection.circle(RING_D / 2, 48).translate([RING_R, 0])
    return circle.revolve(160).translate([0, 0, z])


def caps() -> list[m3d.Manifold]:
    """The claw tips as the photo shows them: a smooth wedge, full over the post's outer corner and tapering as it sweeps
    diagonally in over the crown."""
    out = []
    z_tip = ZT + (HALF - TIP_R) * np.tan(np.radians(34.5))
    for sx, sy in SIGNS:
        sign = np.array([sx, sy])
        heel = [K.ball(0.5, (*(sign * (HALF - 0.5)), z)) for z in (ZT, ZT + CAP_D - 0.35)]
        flanks = [K.ball(0.3, (sx * x, sy * y, ZT)) for x, y in ((HALF - POST + 0.15, HALF - 0.3),
                                                                  (HALF - 0.3, HALF - POST + 0.15))]
        tip = [K.ball(0.28, (*(sign / np.sqrt(2) * (TIP_R - 0.05)), z_tip + 0.12))]
        out.append(m3d.Manifold.batch_hull(heel + flanks + tip))
    return out


def eyes() -> list[m3d.Manifold]:
    """A small ring each side, in the face plane, tucked half its wire into the post."""
    r = (EYE_ID + EYE_WIRE) / 2
    circle = m3d.CrossSection.circle(EYE_WIRE / 2, 64).translate([r, 0])
    ring = circle.revolve(128)
    return [ring.translate([sx * (HALF + r - EYE_SINK), EYE_Y, 0.0]) for sx in (-1, 1)]


def build_head():
    frame = np.eye(4)
    frame[2, 3] = ZG
    metal = K.union([*posts(), *feet(), seat_ring()])
    metal = metal - heads.seat_cutter('round', STONE, STONE, depth=abs(BACK) + 0.5)
    metal = metal + K.union([*caps(), *eyes()])
    metal = metal - heads.gem_solid('round', STONE, STONE, grow=0.0).translate([0, 0, ZG])  # claws as set
    pieces = sorted(metal.simplify(0.0004).decompose(), key=lambda m: m.volume(), reverse=True)
    if len(pieces) > 1 and pieces[1].volume() > 0.01:
        raise ValueError(f'N5 build: the head falls apart, second body {pieces[1].volume():.2f} mm3')
    gem = export.Stone('round', (STONE,), (0.0, 0.0, ZG + CROWN['girdle'] / 2), (0.0, 0.0, 1.0), 'prong', (1.0, 0.0, 0.0))
    return seats.manifold_to_trimesh(pieces[0]), [gem]


def photo_camera() -> camera.Camera:
    return camera.facing((834, 834), MM, CENTRE, tilt_deg=(TILT, 0.0))


def chain(cam) -> list[tuple[str, trimesh.Trimesh]]:
    """The bought chain as the photo shows it, from each eye upwards, in the plane of the eyes (not in the STL)."""
    wire, width, length = CHAIN_LINK
    out = []
    for side, px in CHAIN_PX.items():
        origin, dirs = cam.rays(np.array(px, float))
        path = origin + dirs * ((0.0 - origin[2]) / dirs[:, 2])[:, None]
        links = chains.drape('cable', path, wire, width, length, up=(0.0, 0.0, 1.0)).links
        out.append((f'chain_{side}', seats.manifold_to_trimesh(m3d.Manifold.compose(links))))
    return out


def build_piece() -> Piece:
    cam = photo_camera()
    metal, gems = build_head()
    order = checklist.Order('necklace', '18k', 'rose', design='N5', length_mm=450.0)
    return Piece(metal, gems, order, cam, [ReadStones('centre', 'round', 1, STONE)], tuple(chain(cam)))


def closed(photo) -> Piece:
    """The exam's contract: everything is read on the photo already, so `photo` only names what it came from."""
    return build_piece()


def build(photo) -> Piece:
    """As drawn (`closed`, what the pictures show), with the claws cast open for the setter."""
    return claws.open_piece(closed(photo))


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    piece.camera.save(out / 'camera.json')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones,
                             findings=piece.findings,
                             as_set=piece.as_set)
    print('castable', rep['castable'], '| grams', rep['grams'], '| size', rep['size_mm'])
    print('failing', rep['failing'], '| notes', rep['notes'])
    drawn = piece.shown().metal
    shown = trimesh.util.concatenate([drawn, *[m for _, m in piece.findings]])
    over = look.outline(photo, piece.camera, shown)
    over['image'].save(out / 'outline.png')
    print('outline', over['overlap'])
    gems = [export.gem_mesh(g) for g in piece.stones]
    views = look.render(shown, gems, piece.camera, out / 'views', 'rose', views=('photo',))
    views |= look.render(drawn, gems, piece.camera, out / 'views', 'rose', views=look.VIEWS[1:])
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
