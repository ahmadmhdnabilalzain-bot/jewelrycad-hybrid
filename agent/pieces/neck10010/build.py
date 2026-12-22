"""neck10010: a key pendant with a domed star lattice and one bezel-set diamond, from one photo to a signed-off STL.

    python agent/pieces/neck10010/build.py photo.png out/ [--draft]      # from the repository's root, engine environment

Pixels below are the photo's own (2874 x 2874). Lengths in mm are those pixels through the camera, or a named trade rule.
Frame: the face is XY, front +Z, hangs along +Y; the origin is the middle of the round head, half way through it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import final_check
import seats
from bench import camera, checklist, look, straps, trace
from cad import pendant_hang

# ---- scale: ASSUMED from the stone. Its bezel is 61 px across; the stone shows 41 px inside the lip. A calibrated 2.0 mm
# brilliant in the bezel walls of seat_rules (outside 2.7) fits both readings; 1.5 mm would need a wall of 0.4 of its size.
STONE = 2.0
MM_PER_PX = 0.044
HEAD_PX = (1544.0, 1909.0)      # the middle between the head's front rim and its back rim
TILT = (2.5, 13.0)              # deg. The front rim's circle is 287 px wide, the head 296 high and 306 wide: 13 deg from the left
LENS = 190.0                    # mm. The bit's upper edges show 3 px of wall, the head's none: a near lens
CROP = (1100, 1690, 2020, 2610)     # the key without its chain
ALONE_Y = 1713                  # px: above this only the chain and the jump ring show

# ---- the head, px / 148 of the rim's radius
R = 148 * MM_PER_PX
DEEP = 82 * MM_PER_PX           # the head's depth: 18.5 px of side wall seen at 13 deg
RIM_FLAT, RIM_WALL, RIM_STEP = 0.30, 0.82, 0.35     # the flat edge 7 px, the wall 18 px; the ledge lies one step lower
SIDE_SUNK = 0.30                # the panels round the side
RISE = 1.35                     # the lattice's middle stands 6 to 7 px right of the rim's: 30 px nearer to the lens
DEPTH = 1.1                     # wall seen inside the lattice's holes: 5 to 7 px at 13 deg
STAR = 133 * MM_PER_PX          # middle line of the outer star at its tips (outer edge 145, inner 120 px)
INNER = 77 * MM_PER_PX          # the inner star's (85 and 69 px)
SPOKE_DROP = 0.25               # spokes and the ties between the stars lie under the stars' tops
BEZEL_OVER = 0.50               # the bezel's rim stands 10 px right of the head's rim: 1.85 mm in front of it

# ---- the bit: corners on its front face, px
BIT_Z = 0.6                     # half its thickness: 5 to 6 px of wall at 13 deg
PLATE = [(1567, 2388), (1668, 2388), (1686, 2406), (1686, 2497), (1668, 2516.5), (1567, 2516.5)]
SLOT = [(1700, 2439), (1638.8, 2439), (1619.4, 2420), (1592.1, 2452.5), (1618.1, 2483.1), (1639.5, 2461.9), (1700, 2461.9)]
MOTIF = (1623.75, 2451.0)       # the middle of the eight-point star sunk in the bit
MOTIF_TIP, OCTAGON = 62.0 * MM_PER_PX, 37.0 * MM_PER_PX
CHAIN = 1.0                     # mm, the bought jump ring's wire or a fine chain through the loop
SUNK, SUNK_BEVEL = 0.30, 0.12    # its walls slope, as the double lines round it show


def front_camera() -> camera.Camera:
    x0, y0, x1, y1 = CROP
    return camera.facing((x1 - x0, y1 - y0), MM_PER_PX, (HEAD_PX[0] - x0, HEAD_PX[1] - y0), TILT, LENS)


def key_photo(photo: str) -> Image.Image:
    """The key alone, to measure on: no chain, open where one sees through it."""
    a = np.asarray(Image.open(photo).convert('RGBA')).copy()
    a[:ALONE_Y] = 0
    a[(a[..., :3] == 0).all(-1)] = 0        # the photo paints the background behind openings black: they are open
    return Image.fromarray(a).crop(CROP)


def _on_bit(cam, px) -> np.ndarray:
    return trace.to_chart(cam, trace.Flat(BIT_Z), np.asarray(px, float) - CROP[:2])


def _polygon(p) -> m3d.CrossSection:
    return m3d.CrossSection([np.asarray(p, float)], m3d.FillRule.NonZero)


def _sector_bars(r0: float, r1: float, section, turn: float) -> list[m3d.Manifold]:
    a = np.radians(turn + 45.0 * np.arange(8))
    return [straps.strap([(r0 * np.cos(t), r0 * np.sin(t)), (r1 * np.cos(t), r1 * np.sin(t))], section) for t in a]


def rim() -> m3d.Manifold:
    front, back, inside = DEEP / 2, -DEEP / 2, R - RIM_WALL
    q = [(inside, back), (R - .1, back), (R, back + .1), (R, front - .1), (R - .1, front), (R - RIM_FLAT, front),
         (R - RIM_FLAT - .08, front - RIM_STEP), (inside + .1, front - RIM_STEP), (inside, front - RIM_STEP - .1)]
    return _polygon(q).revolve(256) - _side_panels()


def _side_panels() -> m3d.Manifold:
    """The sunk panels round the side: a lozenge at the star's side tips and a long panel in each quarter."""
    half, mm = 0.75, R * np.pi / 180
    lozenge = [(-1.15, 0), (0, -half), (1.15, 0), (0, half)]
    a, b, slope = 13 * mm, 77 * mm, 2.0
    long = [(a, 0), (a + slope, -half), (b - slope, -half), (b, 0), (b - slope, half), (a + slope, half)]
    shapes = [np.add(lozenge, (k * mm, 0)) for k in (0, 180)] + [np.add(long, (k * mm, 0)) for k in (0, 90, 180, 270)]
    flat = m3d.CrossSection([s for s in shapes], m3d.FillRule.NonZero).extrude(1.0).refine_to_length(0.25)

    def wrap(v):
        r, t = R - SIDE_SUNK + v[:, 2], v[:, 0] / R
        return np.column_stack([r * np.cos(t), r * np.sin(t), v[:, 1]])
    return flat.warp_batch(wrap)


def lattice() -> m3d.Manifold:
    outer, inner = straps.bevelled(.80, DEPTH, bevel=.15), straps.bevelled(.56, DEPTH, bevel=.12)
    low = straps.bevelled(.60, DEPTH - SPOKE_DROP, bevel=.16)
    tie = straps.bevelled(.55, DEPTH - SPOKE_DROP, bevel=.14)
    parts = [straps.strap(straps.star(STAR), outer, closed=True),
             straps.strap(straps.star(INNER, turn_deg=22.5), inner, closed=True)]
    neck = np.cos(np.pi / 4) / np.cos(np.pi / 8)            # a star's inner corners over its tips
    bars = _sector_bars(.5, INNER * neck, low, 0) + _sector_bars(INNER, STAR * neck, tie, 22.5)
    ball = m3d.Manifold.sphere(.28, 40)
    t = np.radians(22.5 + 45 * np.arange(8))
    bead = [ball.translate([(INNER + .52) * np.cos(q), (INNER + .52) * np.sin(q), 0.02]) for q in t]
    parts += [b.translate([0, 0, -SPOKE_DROP]) for b in bars + bead]
    over = straps.dome(R, RISE)
    whole = m3d.Manifold.batch_boolean([straps.lift(p, over) for p in parts], m3d.OpType.Add)
    inside = m3d.Manifold.cylinder(20, R - .12, R - .12, 256, True)
    return whole.translate([0, 0, DEEP / 2]) ^ inside


def _sloped(outline, foot: float) -> m3d.Manifold:
    """The outline from .1 above height 0 down to SUNK under it, `foot` times as large there."""
    top = 1 + (1 - foot) * .1 / SUNK
    deep = _polygon(outline * foot).extrude(SUNK + .1, scale_top=(top / foot, top / foot))
    return deep.translate([0, 0, -SUNK])


def bit(cam) -> m3d.Manifold:
    """The C-shaped bit: a plate, a sunk star round a raised octagon, a window in each tip of the star, the slot."""
    mid = _on_bit(cam, MOTIF)[0]
    plate = _polygon(_on_bit(cam, PLATE)[::-1])
    slot = _polygon(_on_bit(cam, SLOT))
    a = np.radians(22.5 + 45 * np.arange(8))
    octagon = np.stack([np.cos(a), np.sin(a)], 1) / np.cos(np.pi / 8)
    side = MOTIF_TIP * np.cos(np.pi / 4)                 # all sides stand this far from the middle: a scale is a bevel
    star = _sloped(straps.star(MOTIF_TIP), 1 - SUNK_BEVEL / side)
    raised = _sloped(octagon * OCTAGON, 1 + SUNK_BEVEL / OCTAGON)
    sunk = (star - raised).translate([*mid, BIT_Z]) ^ plate.offset(-.32, m3d.JoinType.Miter).extrude(9)
    window = _polygon([(1.80, -.50), (2.34, 0), (1.80, .50)]).offset(-.06, m3d.JoinType.Round, 2, 24).offset(.06, m3d.JoinType.Round, 2, 24)
    windows = m3d.CrossSection.batch_boolean([window.rotate(45.0 * k) for k in range(1, 8)], m3d.OpType.Add).translate(mid.tolist())
    body = (plate - slot - windows).extrude(2 * BIT_Z).translate([0, 0, -BIT_Z])
    return body - sunk


def stem(photo: Image.Image, cam) -> m3d.Manifold:
    prof = straps.read_profile(photo, cam, (-6.62, -29.55), 'left')
    prof = prof[prof[:, 1] > 0.3]           # the last turned point is closed off round, not as a needle
    end, r = prof[-1]
    return straps.turned(np.vstack([[-5.95, prof[0, 1] - .12], [-6.45, prof[0, 1] - .12], prof, [end - .10, r * .8], [end - .18, r * .35]]))


def build(photo: Image.Image, cam):
    head = rim() + lattice()
    body = head + (stem(photo, cam) - m3d.Manifold.cylinder(20, R - RIM_WALL + .05, R - RIM_WALL + .05, 256, True)) + bit(cam)
    foot = DEEP / 2 + RISE - DEPTH
    frame = seats.frame_at([0, 0, foot], [0, 0, 1])
    setting = seats.collet_setting(STONE, frame, height=DEPTH + BEZEL_OVER, sink=0.0, host_depth=0.5, base_wall=0.4, lip_wall=0.35)
    body = seats.apply_settings(body, [setting], max_faces=None)
    seat = setting.stones[0][1]
    gem = export.Stone('round', (STONE,), tuple(seat[:3, 3] + seat[:3, 2] * seats.girdle_height(STONE, 'collet')),
                       tuple(seat[:3, 2]), 'bezel', tuple(seat[:3, 0]))
    # the loop stands in the face plane as in the photo; the jump ring through it is bought, with the chain
    hung = pendant_hang.hang(body, 'fixed', plane='face', chain_width=CHAIN, inner_d=1.5, wire=0.8)
    return hung, [gem]


def main(photo: str, out: str, draft: bool = False) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cam, seen = front_camera(), key_photo(photo)
    hung, gems = build(seen, cam)
    print('\n'.join(hung.report), '\nbodies', len(hung.metal.decompose()), 'tris', hung.metal.num_tri())
    metal = seats.manifold_to_trimesh(hung.metal)
    over = look.outline(seen, cam, trimesh.util.concatenate([metal, *(export.gem_mesh(g) for g in gems)]))
    over['image'].save(out / 'outline.png')
    print('outline', over['overlap'])
    if not draft:
        order = checklist.Order('pendant', '18k', 'rose', design='neck10010',
                                bail=checklist.Bail(tuple(hung.dims['centre']), 'Z', CHAIN))
        rep = checklist.sign_off(metal, gems, order, out, photo_stones=[final_check.ReadStones('centre', 'round', 1, STONE)])
        print('castable', rep['castable'], '\nfailing', *rep['failing'], '\nnotes', *rep['notes'], rep['grams'], rep['size_mm'], sep='\n ')
    views = look.render(metal, [export.gem_mesh(g) for g in gems], cam, out / 'views', 'rose',
                        ('photo', 'side', 'top', 'under', 'back', 'end'))
    look.sheet(Image.open(photo).crop(CROP), views).save(out / 'sheet.png')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1], sys.argv[2], '--draft' in sys.argv))
