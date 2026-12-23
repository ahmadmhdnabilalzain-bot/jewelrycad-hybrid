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
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import final_check
import seats
from bench import camera, checklist, look, straps, trace, wires
from bench.piece import Piece
from cad import chains, pendant_hang
from cad import pendants as PD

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
RISE = 1.35                     # the lattice's middle stands 6 to 7 px right of the rim's: 30 px nearer to the lens
DEPTH = 1.2                     # wall seen inside the lattice's holes: 5 to 7 px at 13 deg
STAR = 136 * MM_PER_PX          # middle line of the outer star at its tips, which run into the rim
INNER = 77 * MM_PER_PX          # the inner star's (85 and 69 px)
SPOKE_DROP = 0.20               # spokes and the ties between the stars lie under the stars' tops
# each wire: width, height, the width of the wire lying on it, how far that one stands proud (its shadow lines on both sides)
OUTER_WIRE = (21.5 * MM_PER_PX, DEPTH - .22, 13.5 * MM_PER_PX, .22)
INNER_WIRE = (17.5 * MM_PER_PX, DEPTH - .20, 11 * MM_PER_PX, .20)
SPOKE_WIRE = (16 * MM_PER_PX, DEPTH - SPOKE_DROP - .18, 9 * MM_PER_PX, .18)
BEADS = [(INNER + .38, .52), (INNER + .74, .60)]    # from the middle, size: two knobs on each tie
GROOVE, GRID = 0.04, 0.04       # the fillet between two wires, small so that the shadow line stays; the solid's grid
LEDGE_WIRE, LEDGE_CROWN = 7 * MM_PER_PX, 0.16       # the half-round wire on the rim's ledge, a groove of 0.13 beside it
BEZEL_OVER = 0.50               # the bezel's rim stands 10 px right of the head's rim: 1.85 mm in front of it

# ---- the bit: corners on its front face, px
BIT_Z = 0.6                     # half its thickness: 5 to 6 px of wall at 13 deg
PLATE = [(1550, 2388), (1668, 2388), (1686, 2406), (1686, 2497), (1668, 2516.5), (1550, 2516.5)]     # from inside the stem's waist: beside it a slit stayed open
SLOT = [(1700, 2439), (1638.8, 2439), (1619.4, 2420), (1592.1, 2452.5), (1618.1, 2483.1), (1639.5, 2461.9), (1700, 2461.9)]
MOTIF = (1623.75, 2451.0)       # the middle of the eight-point star sunk in the bit
CHAIN = 1.0                     # mm, room asked in the loop: the bought jump ring's wire has 0.6

# ---- the loop: 70 px over all, two ridged rims, front and back, on a band. px from its middle
LOOP_BAND = 0.45                # half the band's depth; the photo shows about 1.3 mm over both ridges
RIDGE_AT, RIDGE, RIDGE_CROWN = 24 * MM_PER_PX, 9.5 * MM_PER_PX, 0.20
RING_SITS = 0.10                # the jump ring rests on the band's two edges, this far under the opening's top

# ---- bought: a cable chain and a jump ring, px. The chain is modelled as far as the photo shows it
LINK = [q * MM_PER_PX for q in (66, 40, 11)]       # a link's length and width outside, and its wire
MIDDLE_LINK = (1535.0, 1688.5)  # the flat link that carries the jump ring, which hides part of it
JUMP_RING = (1.9, 0.6)          # inside, wire: 71 px high over all, a 14 px wire

# ---- the bit's borders: raised rounded ribs, their middle lines this far from the motif's middle
STAR_RIB, OCTAGON_RIB = 40.9 * MM_PER_PX, 34.2 * MM_PER_PX
RIB, RIB_CROWN = 0.34, 0.16
SUNK = 0.30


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


def rim() -> m3d.Manifold:
    """The round frame: a flat edge in front and, one step lower inside it, a ledge that carries a half-round wire."""
    front, back, inside = DEEP / 2, -DEEP / 2, R - RIM_WALL
    ledge = front - RIM_STEP
    q = [(inside, back), (R - .1, back), (R, back + .1), (R, front - .1), (R - .1, front), (R - RIM_FLAT, front),
         (R - RIM_FLAT - .08, ledge), (inside + .1, ledge), (inside, ledge - .1)]
    wire = straps.rounded(LEDGE_WIRE, .2, LEDGE_CROWN) + [inside + .04 + LEDGE_WIRE / 2, ledge]
    return (_polygon(q) + _polygon(wire)).revolve(256) - _side_openings()


def _side_openings() -> m3d.Manifold:
    """The openings through the side wall, read at the left edge (px over the rim's radius): a short one behind each side
    tip of the star, wide in front, and a long one in each quarter, wide at the back. A slanting strap runs between them."""
    back, front, mm = -.87, .97, R * np.pi / 180
    short = [(-10.2, front), (-4.0, back), (4.0, back), (10.2, front)]
    long = [(18.2, front), (12.1, back), (77.9, back), (71.8, front)]
    shapes = [np.add(short, (k, 0)) * (mm, 1) for k in (0, 180)] + [np.add(long, (k, 0)) * (mm, 1) for k in (0, 90, 180, 270)]
    flat = m3d.CrossSection([q[::-1] if _area(q) < 0 else q for q in shapes], m3d.FillRule.NonZero)
    flat = flat.offset(-.12, m3d.JoinType.Round, 2, 32).offset(.12, m3d.JoinType.Round, 2, 32)

    def wrap(v):
        r, t = R - RIM_WALL - .3 + v[:, 2], v[:, 0] / R
        return np.column_stack([r * np.cos(t), r * np.sin(t), v[:, 1]])
    return flat.extrude(RIM_WALL + .6).refine_to_length(0.25).warp_batch(wrap)


def _area(q) -> float:
    return float((q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum())


def lattice() -> m3d.Manifold:
    """Two stars, spokes and beaded ties of round wire laid over the dome, a narrower wire lying on each."""
    neck = np.cos(np.pi / 4) / np.cos(np.pi / 8)            # a star's inner corners over its tips
    ray = [np.array([np.cos(t), np.sin(t)]) for t in np.radians(22.5 * np.arange(16))]
    laid = wires.layered('outer star', straps.star(STAR), *OUTER_WIRE, closed=True)
    laid += wires.layered('inner star', straps.star(INNER, turn_deg=22.5), *INNER_WIRE, closed=True)
    for k in range(8):
        spoke, tie = ray[2 * k], ray[2 * k + 1]
        laid += wires.layered(f'spoke {k}', (.5 * spoke, INNER * neck * spoke), *SPOKE_WIRE, drop=SPOKE_DROP)
        laid += [wires.Wire(f'tie {k}', (INNER * tie, STAR * neck * tie), .50, .80, -SPOKE_DROP - .45)]
        laid += [wires.Wire(f'bead {k} {r}', (r * tie, (r + .02) * tie), d, d, -.30) for r, d in BEADS]
    over = trace.Lifted(DEEP / 2, straps.dome(R, RISE))
    whole = seats.trimesh_to_manifold(wires.solid(over, laid, fillet=GROOVE, step=GRID))
    return whole ^ m3d.Manifold.cylinder(20, R - .12, R - .12, 256, True)


def bit(cam) -> m3d.Manifold:
    """The C-shaped bit: a plate, a star sunk round an octagon, each with a raised rounded border, a window in each tip of
    the star, the slot."""
    mid = _on_bit(cam, MOTIF)[0]
    plate = _polygon(_on_bit(cam, PLATE)[::-1])
    slot = _polygon(_on_bit(cam, SLOT))
    star = straps.star(STAR_RIB / np.cos(np.pi / 4))
    a = np.radians(22.5 + 45 * np.arange(8))
    octagon = np.stack([np.cos(a), np.sin(a)], 1) * OCTAGON_RIB / np.cos(np.pi / 8)
    sunk = (_polygon(star) - _polygon(octagon)).extrude(1).translate([0, 0, -SUNK])
    border = straps.rounded(RIB, SUNK + .1, RIB_CROWN)
    ribs = straps.strap(star, border, closed=True) + straps.strap(octagon, border, closed=True)
    window = _polygon([(1.87, -.38), (2.26, 0), (1.87, .38)])
    window = window.offset(-.06, m3d.JoinType.Round, 2, 24).offset(.06, m3d.JoinType.Round, 2, 24)
    windows = m3d.CrossSection.batch_boolean([window.rotate(45.0 * k) for k in range(1, 8)], m3d.OpType.Add).translate(mid.tolist())
    at = [*mid, BIT_Z]
    body = plate.extrude(2 * BIT_Z).translate([0, 0, -BIT_Z]) - sunk.translate(at) + ribs.translate(at)
    return body ^ (plate - slot - windows).extrude(8 * BIT_Z).translate([0, 0, -4 * BIT_Z])


def stem(photo: Image.Image, cam) -> m3d.Manifold:
    prof = straps.read_profile(photo, cam, (-6.62, -29.55), 'left')
    prof = prof[prof[:, 1] > 0.3]           # the last turned point is closed off round, not as a needle
    end, r = prof[-1]
    return straps.turned(np.vstack([[-5.95, prof[0, 1] - .12], [-6.45, prof[0, 1] - .12], prof, [end - .10, r * .8], [end - .18, r * .35]]))


def castings(photo: Image.Image, cam):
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
    return hung, hung.metal + ridged_loop(hung.dims), [gem]


def ridged_loop(loop) -> m3d.Manifold:
    """The loop's double rim: a band as wide as its wire, a half-round ridge on the front and on the back."""
    inside, outside = loop['id'] / 2 + .03, loop['id'] / 2 + loop['wire'] + .03      # clear of the loop's own skin
    e = .1
    band = _polygon([(inside, -LOOP_BAND + e), (inside + e, -LOOP_BAND), (outside - e, -LOOP_BAND), (outside, -LOOP_BAND + e),
                     (outside, LOOP_BAND - e), (outside - e, LOOP_BAND), (inside + e, LOOP_BAND), (inside, LOOP_BAND - e)])
    ridge = _polygon(straps.rounded(RIDGE, .2, RIDGE_CROWN) + [RIDGE_AT, LOOP_BAND])
    return (band + ridge + ridge.mirror((0, 1))).revolve(256).translate(list(loop['centre']))


def chain_line(photo: str) -> np.ndarray:
    """The middle of the chain in the photo, mm: through its flat links, whose openings are painted black."""
    a = np.asarray(Image.open(photo).convert('RGBA'))
    seen = (a[..., :3] == 0).all(-1) & (a[..., 3] > 128)
    blobs, n = ndimage.label(seen[:int(HEAD_PX[1] - 220)])
    size = ndimage.sum_labels(np.ones_like(blobs), blobs, np.arange(1, n + 1))
    px = np.array(ndimage.center_of_mass(blobs > 0, blobs, 1 + np.flatnonzero(size > 100)))[:, ::-1]
    y, x = np.nonzero(a[:ALONE_Y, :, 3] > 128)
    ends = [(x[near].mean(), y[near].mean()) for near in (x < x.min() + 15, x > x.max() - 15)]     # cut by the picture
    px = np.vstack([px[np.abs(px[:, 0] - MIDDLE_LINK[0]) > 40], MIDDLE_LINK, *ends])
    return trace.to_chart(front_camera(), trace.Flat(0.0), px[np.argsort(px[:, 0])] - CROP[:2])


def drape_over(line: np.ndarray, x: float) -> tuple[chains.Chain, np.ndarray]:
    """The cable chain on that line and the middle of its flat link nearest to x. drape() begins with a flat link and
    spaces whole links over the line, so the line's first end is cut back until a flat one lies at x."""
    length, width, wire = LINK
    way = (line[1] - line[0]) / np.linalg.norm(line[1] - line[0])
    tries = []
    for cut in np.arange(0, 2 * (length - 2 * wire), .25):
        points = np.vstack([line[0] + cut * way, line[line[:, 0] > (line[0] + (cut + .2) * way)[0]]])
        drawn = chains.drape('cable', np.column_stack([points, 0 * points[:, 0]]), wire, width, length, up=(0, 0, 1))
        tries.append((drawn, min((_middle(m) for m in drawn.links[::2]), key=lambda c: abs(c[0] - x))))
    return min(tries, key=lambda t: abs(t[1][0] - x))


def _middle(solid: m3d.Manifold) -> np.ndarray:
    return np.reshape(solid.bounding_box(), (2, 3)).mean(0)


def chain(photo: str, loop) -> list[tuple[str, trimesh.Trimesh]]:
    """The jump ring and the chain as the photo shows them, moved so that they hang on the built loop. Both are bought."""
    (inside, wire), (x, _, z) = JUMP_RING, loop['centre']
    low = loop['ring_top_y'] - loop['wire'] - RING_SITS             # the lowest point of the ring's opening
    ring = PD.torus(inside, wire, 'X', (x, low + inside / 2, z))
    line = chain_line(photo)
    middle = line[np.abs(line[:, 0] - trace.to_chart(front_camera(), trace.Flat(0.0), np.subtract(MIDDLE_LINK, CROP[:2]))[0, 0]).argmin()]
    drawn, carrier = drape_over(line, middle[0])
    to = np.array([x, low + inside - .05 + LINK[1] / 2 - LINK[2], z]) - carrier     # the middle link hangs in the ring's top
    links = [m.translate(to.tolist()) for m in drawn.links]
    print(f'{drawn.count} links, pitch {drawn.pitch:.2f}, off the photo by {carrier[0] - middle[0]:.3f};',
          f'ring in chain {sum((ring ^ m).volume() for m in links):.4f} mm3', *drawn.notes)
    return [(f'bought: jump ring {inside} x {wire} mm, 18k rose', seats.manifold_to_trimesh(ring)),
            (f'bought: cable chain 18k rose, links {LINK[0]:.1f} x {LINK[1]:.1f} mm, wire {LINK[2]:.2f} mm (the part in the photo)',
             seats.manifold_to_trimesh(m3d.Manifold.compose(links)))]


def bezel_zone() -> m3d.Manifold:
    """Where the bezel stands clear of the spokes: rhodium-plated white."""
    foot = DEEP / 2 + RISE - SPOKE_DROP + .02
    return m3d.Manifold.cylinder(5, 1.45, 1.45, 96).translate([0, 0, foot])


def build(photo) -> Piece:
    """The exam's contract: the whole photo, seen by the camera of `front_camera` set on the uncropped picture."""
    hung, solid, gems = castings(key_photo(photo), front_camera())
    order = checklist.Order('pendant', '18k', 'rose', design='neck10010', length_mm=39.0,
                            bail=checklist.Bail(tuple(hung.dims['centre']), 'Z', CHAIN))
    wide = camera.facing(Image.open(photo).size, MM_PER_PX, HEAD_PX, TILT, LENS)
    return Piece(seats.manifold_to_trimesh(solid), gems, order, wide,
                 [final_check.ReadStones('centre', 'round', 1, STONE)], tuple(chain(photo, hung.dims)),
                 plated=(('rhodium', seats.manifold_to_trimesh(solid ^ bezel_zone())),))

def main(photo: str, out: str, draft: bool = False) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cam, seen = front_camera(), key_photo(photo)
    hung, solid, gems = castings(seen, cam)
    print('\n'.join(hung.report), '\nbodies', len(solid.decompose()), 'tris', solid.num_tri())
    metal, bought = seats.manifold_to_trimesh(solid), chain(photo, hung.dims)
    print('jump ring in the loop', (seats.trimesh_to_manifold(bought[0][1]) ^ solid).volume(), 'mm3')
    gem = [export.gem_mesh(g) for g in gems]
    over = look.outline(seen, cam, trimesh.util.concatenate([metal, *gem]))
    over['image'].save(out / 'outline.png')
    print('outline', over['overlap'])
    white = seats.manifold_to_trimesh(solid ^ bezel_zone())
    if not draft:
        order = checklist.Order('pendant', '18k', 'rose', design='neck10010', length_mm=39.0,
                                bail=checklist.Bail(tuple(hung.dims['centre']), 'Z', CHAIN))
        rep = checklist.sign_off(
            metal, gems, order, out, photo_stones=[final_check.ReadStones('centre', 'round', 1, STONE)],
            findings=[*bought, ('white rhodium plate: the bezel, a zone of the casting, not a separate part', white)],
            remarks=['Bezel: rhodium-plate white after setting, mask the rose key (3DM: Findings, white rhodium plate).',
                     'Chain and jump ring are bought in 18k rose; the 3DM shows the chain only as far as the photo does.'])
        print('castable', rep['castable'], '\nfailing', *rep['failing'], '\nnotes', *rep['notes'], rep['grams'], rep['size_mm'], sep='\n ')
    rose = seats.manifold_to_trimesh(solid - bezel_zone())
    extras = [('rhodium', white), *(('rose', m) for _, m in bought)]
    full = Image.open(photo).convert('RGBA')
    wide = camera.facing(full.size, MM_PER_PX, HEAD_PX, TILT, LENS)
    near = look.render(rose, gem, cam, out / 'views', 'rose', ('photo', 'side', 'under', 'end'), extras=extras)
    far = look.render(rose, gem, wide, out / 'necklace', 'rose', ('photo',), size=1200, extras=extras)
    look.sheet(full.crop(CROP), {'photo': near['photo'], 'the photo, whole': full, 'the build, whole': far['photo'],
                                 'from behind': near['under'], 'from the side': near['end']}).save(out / 'sheet.png')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1], sys.argv[2], '--draft' in sys.argv))
