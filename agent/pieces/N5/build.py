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
from bench import camera, checklist, look
from cad import contour as K
from cad import heads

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
EYE_Y = (CENTRE[1] - 583) * MM  # the chain leaves the head here
SIGNS = [(-1, 1), (1, 1), (1, -1), (-1, -1)]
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
    """The claw tips as the photo shows them: a flat polished pad over the post, drawn to a point over the crown."""
    out, r = [], 0.12
    z_tip = ZT + (HALF - TIP_R) * np.tan(np.radians(34.5))
    for sx, sy in SIGNS:
        corner = np.array([sx, sy]) * HALF
        along_x = corner - [sx * POST, 0]
        along_y = corner - [0, sy * POST]
        inset = np.array([sx, sy]) * r
        pad = [corner - inset, along_x + inset * [1, -1], along_y + inset * [-1, 1]]
        balls = [K.ball(r, (*p, z)) for p in pad for z in (ZT, ZT + CAP_D - r)]
        tip = np.array([sx, sy]) / np.sqrt(2) * TIP_R
        balls += [K.ball(0.2, (*tip, z_tip + 0.1))]
        out.append(m3d.Manifold.batch_hull(balls))
    return out


def eyes() -> list[m3d.Manifold]:
    """A small ring each side, in the face plane, a quarter of its wire sunk into the post."""
    r = (EYE_ID + EYE_WIRE) / 2
    circle = m3d.CrossSection.circle(EYE_WIRE / 2, 64).translate([r, 0])
    ring = circle.revolve(128)
    return [ring.translate([sx * (HALF + r - 0.1), EYE_Y, 0.0]) for sx in (-1, 1)]


def build():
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


def chain_paths(cam) -> dict[str, np.ndarray]:
    """The bought chain's middle lines in the piece's frame, in the plane of the eyes (for pictures only)."""
    out = {}
    for side, px in CHAIN_PX.items():
        origin, dirs = cam.rays(np.array(px, float))
        out[side] = origin + dirs * ((0.0 - origin[2]) / dirs[:, 2])[:, None]
    return out


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cam = photo_camera()
    cam.save(out / 'camera.json')
    metal, gems = build()
    over = look.outline(photo, cam, metal)
    over['image'].save(out / 'outline.png')
    order = checklist.Order('necklace', '18k', 'yellow', design='N5_solitaire')
    photo_stones = checklist.read_stones(gems)
    rep = checklist.sign_off(metal, gems, order, out, photo_stones=photo_stones)
    print('outline', over['overlap'], '| castable', rep['castable'], '| grams', rep['grams'], '| size', rep['size_mm'])
    print('failing', rep['failing'], '| notes', rep['notes'])
    views = look.render(metal, [export.gem_mesh(g) for g in gems], cam, out / 'views', 'yellow')
    look.sheet(photo, views).save(out / 'sheet.png')
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
