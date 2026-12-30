"""H5: a Y-necklace of three pavé butterflies, from one front photo (its designer file is sealed and never opened).

    python agent/pieces/H5/build.py photo.png out/          # from the repository's root, engine environment

Cast: the three butterflies with their soldered eyes (three bodies, laid out as they hang). Bought: the cable chain (two
sides, two drops) and its lobster clasp. All outlines and places are px of the 2906 px photo.
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy.spatial import Delaunay

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))
import export
import seats
import trimesh
from bench import camera, checklist, look, solids, versions
from bench.piece import Piece, own_photo
from cad import chains
from cad import contour as K
from cad import heads
from cad.bracelets.chain import evenly
from final_check import ReadStones

MM = 14.0 / 337          # mm per px: the big butterfly is 14 mm across (the order's decision; the photo gives no scale)
ORIGIN = (1578, 1860)    # px: the big butterfly's body
PLATE = 1.35             # plate under the pavé: a 1.1 stone's cone and light hole with metal round them
RIM = {'big': 0.55, 'small_right': 0.32, 'small_left': 0.32}   # width of the raised gold rim round every wing
RIM_UP = 0.5
PLATED = (-0.15, 1.5)   # z of the region round a pavé field that is rhodium plated: seats, beads, the field's skin
EYE = {'id': 39 * MM, 'wire': 26 * MM}       # the two top eyes, read on the photo (39 px hole, 91 px outside)
LOOP = {'id': 0.9, 'wire': 0.7}              # where a drop chain is joined: a soldered ring

# wing outlines, outer edge of the rim, clockwise from the upper outer corner (read on the photo)
BIG_LEFT = [(1410, 1790), (1432, 1776), (1478, 1781), (1512, 1799), (1545, 1826), (1570, 1848), (1574, 1925),
            (1558, 1946), (1532, 1972), (1500, 1983), (1478, 1979), (1466, 1960), (1463, 1934), (1450, 1918),
            (1448, 1895), (1441, 1878), (1431, 1864), (1429, 1846), (1430, 1826), (1418, 1808)]
BIG_AXIS = 1578                              # the right wing is the left one mirrored in the body
SMALL_RIGHT = [  # the short drop's butterfly: left wing, then right wing
    [(1561, 2265), (1590, 2269), (1613, 2288), (1616, 2320), (1598, 2337), (1581, 2335), (1578, 2310), (1567, 2292)],
    [(1677, 2268), (1648, 2266), (1624, 2288), (1621, 2320), (1640, 2337), (1659, 2336), (1655, 2308), (1672, 2290)]]
SMALL_LEFT = [   # the long drop's butterfly, turned: upper wing, then lower wing
    [(1517, 2446), (1541, 2458), (1563, 2484), (1585, 2506), (1580, 2524), (1554, 2537), (1530, 2515), (1508, 2500),
     (1508, 2470)],
    [(1508, 2510), (1462, 2527), (1440, 2556), (1455, 2568), (1495, 2582), (1530, 2590), (1547, 2562), (1540, 2535)]]
EYES = [(1449, 1747), (1707, 1747)]
BODIES = {'big': [((1577, 1845), (1577, 1925), 0.62)], 'small_right': [((1619, 2288), (1619, 2322), 0.55)],
          'small_left': [((1508, 2500), (1562, 2545), 0.55)]}
LOOPS = {'big': [(1515, 1984), (1612, 1976)], 'small_right': [(1618, 2268)], 'small_left': [(1522, 2440)]}
STONE = {'big': 1.1, 'small_right': 0.8, 'small_left': 0.8}
# the bought cable chain, (wire, width, length) mm, read on the photo: the drops' links are the larger ones
LINKS = {'left': (0.48, 1.7, 2.8), 'right': (0.48, 1.7, 2.8), 'drop_left': (0.6, 2.2, 2.9), 'drop_right': (0.6, 2.2, 2.9)}
# pavé stones per butterfly as they can be made out on the photo: beads and stones blur, so these are estimates
SEEN = 50
CHAIN_PX = {  # the bought chain's middle lines
    'left': [(1430, 1728), (1305, 1620), (1125, 1485), (900, 1305), (675, 1050), (495, 795), (345, 570), (225, 330)],
    'right': [(1725, 1728), (1845, 1620), (2100, 1425), (2340, 1185), (2550, 930), (2745, 690)],
    'drop_left': [(1515, 1984), (1522, 2440)], 'drop_right': [(1612, 1976), (1618, 2268)]}  # ring middle to ring middle


def mm(px) -> np.ndarray:
    """Photo px → mm in the piece's plane (x right, y up)."""
    return (np.asarray(px, float) - ORIGIN) * [MM, -MM]


def smooth(points: np.ndarray, per: int = 32) -> np.ndarray:
    """A closed Catmull-Rom curve through the traced points."""
    p = np.asarray(points, float)
    a, b, c, d = (np.roll(p, k, 0) for k in (1, 0, -1, -2))
    out = []
    for t in np.linspace(0, 1, per, endpoint=False):
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.stack(out, 1).reshape(-1, 2)


def section(outline: np.ndarray) -> m3d.CrossSection:
    return m3d.CrossSection([outline.tolist()], m3d.FillRule.NonZero)


def stone_places(inner: m3d.CrossSection, d: float) -> np.ndarray:
    """Hex-packed stone middles whose whole girdle lies on the plate inside the rim; the offset of the grid that holds
    the most stones wins."""
    room = inner.offset(-(d / 2 - 0.05), m3d.JoinType.Round, 2.0, 64)
    polys = room.to_polygons()
    if not polys:
        raise ValueError(f'H5 pavé: no room for one {d} mm stone inside the rim')
    from matplotlib.path import Path as Outline
    shapes = [Outline(np.asarray(q)) for q in polys]
    lo, hi = np.min([s.vertices.min(0) for s in shapes], 0), np.max([s.vertices.max(0) for s in shapes], 0)
    pitch, best = seats.pave_pitch(d), np.zeros((0, 2))
    row = pitch * np.sqrt(3) / 2
    for ox in np.linspace(0, pitch, 6, endpoint=False):
        for oy in np.linspace(0, row, 6, endpoint=False):
            grid = [(x + (j % 2) * pitch / 2, y) for j, y in enumerate(np.arange(lo[1] + oy, hi[1] + 1e-9, row))
                    for x in np.arange(lo[0] + ox - pitch, hi[0] + 1e-9, pitch)]
            inside = np.array([q for q in grid if any(s.contains_point(q) for s in shapes)])
            if len(inside) > len(best):
                best = inside
    return best


def bead_places(stones: np.ndarray, inner: m3d.CrossSection, d: float) -> list[np.ndarray]:
    """Beads shared at the middle of each lattice triangle, then more round any stone that still has fewer than three."""
    pitch, bd = seats.pave_pitch(d), seats.bead_diameter(d)
    from matplotlib.path import Path as Outline
    plate = [Outline(np.asarray(q)) for q in inner.offset(0.05, m3d.JoinType.Round, 2.0, 64).to_polygons()]
    sites: list[np.ndarray] = []
    if len(stones) >= 3:
        for t in Delaunay(stones).simplices:
            c = stones[t].mean(0)
            if np.max(np.linalg.norm(stones[t] - c, axis=1)) < pitch * 0.75:
                sites.append(c)
    reach = d / 2 + bd * 0.2
    for p in stones:
        for a in np.radians([90, 210, 330, 30, 150, 270]):
            if sum(np.linalg.norm(p - s) < reach + 0.2 for s in sites) >= 3:
                break
            q = p + reach * np.array([np.cos(a), np.sin(a)])
            clear = all(np.linalg.norm(q - s) > bd * 0.9 for s in sites) and np.min(np.linalg.norm(stones - q, axis=1)) > d / 2
            if clear and any(s.contains_point(q) for s in plate):
                sites.append(q)
    return sites


def rimmed_plate(whole: m3d.CrossSection, rim_w: float) -> m3d.Manifold:
    """The wing's plate with its round-topped rim as one surface: the rim's section swept along the middle line, its
    outer face running down to the plate's back, and the plate filled in as far as that line."""
    r = rim_w / 2
    middle = whole.offset(-r, m3d.JoinType.Round, 2.0, 128)
    for step in (-(r + 0.1), 2 * (r + 0.1), -(r + 0.1)):   # no turn tighter than the section: the sweep never folds
        middle = middle.offset(step, m3d.JoinType.Round, 2.0, 128)
    top = RIM_UP - r
    arc = np.linspace(0, np.pi, 45)
    section = np.vstack([[[-r, -PLATE], [r, -PLATE]], np.c_[r * np.cos(arc), top + r * np.sin(arc)]])
    out = [m3d.Manifold.extrude(middle, PLATE).translate([0, 0, -PLATE])]
    for line in middle.to_polygons():
        path = evenly(np.asarray(line, float), 0.02)      # 0.02 mm on a 0.26 mm turn is 4.4 degrees
        along = np.roll(path, -1, 0) - np.roll(path, 1, 0)
        along /= np.linalg.norm(along, axis=1)[:, None]
        across = np.c_[along[:, 1], -along[:, 0]]
        verts = np.dstack([path[:, None, :] + across[:, None, :] * section[None, :, :1],
                           np.broadcast_to(section[None, :, 1:], (len(path), len(section), 1))]).reshape(-1, 3)
        n, k = len(path), len(section)
        i, j = np.meshgrid(np.arange(n), np.arange(k), indexing='ij')
        a, b, c, d = i * k + j, (i + 1) % n * k + j, i * k + (j + 1) % k, (i + 1) % n * k + (j + 1) % k
        tris = np.r_[np.stack([a, d, b], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)]
        swept = m3d.Manifold(m3d.Mesh(vert_properties=verts.astype(np.float32), tri_verts=tris.astype(np.uint32)))
        if swept.volume() < 0:
            swept = m3d.Manifold(m3d.Mesh(vert_properties=verts.astype(np.float32),
                                          tri_verts=tris[:, ::-1].astype(np.uint32)))
        if swept.status() != m3d.Error.NoError or swept.is_empty():
            raise ValueError(f'H5 rim: the swept rim is not a closed solid ({swept.status()})')
        out.append(swept)
    return K.union(out)


def pave_wing(outline: np.ndarray, d: float, rim_w: float):
    """One wing: rimmed plate and pavé. Returns (metal before cuts, seat cutters, beads, stone middles, plated region)."""
    whole = section(outline)
    inner = whole.offset(-rim_w, m3d.JoinType.Round, 2.0, 128)
    at = stone_places(inner, d)
    zs, seat_kw = heads.pave_seat(d)
    cutter = heads.seat_cutter('round', d, d, depth=PLATE + 0.4, **seat_kw)
    bd = seats.bead_diameter(d)
    zt = zs + heads.girdle_z('round', d) + heads.proportions('round', d)['girdle']
    top = zs + heads.retainer_top(d, zt - zs, bd)
    beads = [K.ball(bd / 2, (*q, top - bd / 2)) +
             m3d.Manifold.cylinder(top - bd / 2 + 0.5, 0.4 * bd, 0.4 * bd, K.segments(0.4 * bd)).translate([*q, -0.5])
             for q in bead_places(at, inner, d)]
    z = zs + heads.girdle_z('round', d) + heads.proportions('round', d)['girdle'] / 2
    return (rimmed_plate(whole, rim_w), [cutter.translate([float(x), float(y), zs]) for x, y in at], beads,
            [(float(x), float(y), float(z)) for x, y in at],
            m3d.Manifold.extrude(inner, PLATED[1] - PLATED[0]).translate([0, 0, PLATED[0]]))


def ring(spec: dict, at_px) -> m3d.Manifold:
    r = (spec['id'] + spec['wire']) / 2
    torus = m3d.CrossSection.circle(spec['wire'] / 2, 96).translate([r, 0]).revolve(128)
    return torus.translate([*mm(at_px), -spec['wire'] / 2])


def body(a, b, w: float) -> m3d.Manifold:
    """The spindle between the wings: thin at the head and tail, full in the middle."""
    a, b = mm(a), mm(b)
    balls = [K.ball(r, (*(a + (b - a) * t), 0.1)) for t, r in ((0, w * 0.5), (0.5, w * 0.62), (1, w * 0.4))]
    low = [K.ball(w * 0.6, (*(a + (b - a) * t), -PLATE + w * 0.6)) for t in (0, 1)]
    return K.union([m3d.Manifold.batch_hull(balls[:2]), m3d.Manifold.batch_hull(balls[1:]),
                    m3d.Manifold.batch_hull(low + [balls[0], balls[2]])])


def butterfly(name: str, outlines: list, eyes: list) -> tuple[m3d.Manifold, list, m3d.Manifold]:
    """One casting: its wings, body and rings; seats cut, then the beads over the girdles (set after casting). Returns it with its
    stones and the region of its pavé fields that is rhodium plated (the body and rings stay rose)."""
    d = STONE[name]
    wings = [pave_wing(smooth(mm(o)), d, RIM[name]) for o in outlines]
    trim = K.union([body(*s) for s in BODIES[name]] + [ring(EYE, p) for p in eyes] + [ring(LOOP, p) for p in LOOPS[name]])
    metal = K.union([w[0] for w in wings] + [trim])
    cutters = [c for w in wings for c in w[1]]
    metal = metal - K.union(cutters) + K.union([b for w in wings for b in w[2]])
    stones = [p for w in wings for p in w[3]]
    zs = heads.pave_seat(d)[0]
    casting = solids.only_body(metal.simplify(0.0004), f'H5 {name}')
    gems = [export.Stone('round', (d,), p, (0.0, 0.0, 1.0), 'pave', (1.0, 0.0, 0.0)) for p in stones]
    return casting, gems, K.union([w[4] for w in wings]) - trim


def build_cast():
    mirrored = [(2 * BIG_AXIS - x, y) for x, y in BIG_LEFT][::-1]
    parts = [butterfly('big', [BIG_LEFT, mirrored], EYES), butterfly('small_right', SMALL_RIGHT, []),
             butterfly('small_left', SMALL_LEFT, [])]
    metal = m3d.Manifold.compose([p[0] for p in parts])
    plated = tuple(('rhodium', seats.manifold_to_trimesh(p[2])) for p in parts)
    return seats.manifold_to_trimesh(metal), [g for p in parts for g in p[1]], plated


def photo_camera() -> camera.Camera:
    return camera.facing((2906, 2906), MM, ORIGIN)


def fitted(path: np.ndarray, link: tuple) -> tuple:
    """A drop's link with its length trimmed so that whole links run from one soldered ring to the other: an open end
    of a short drop would show as a gap (n links of length L span n (L - 2 wire) + 2 wire)."""
    wire, width, length = link
    run = float(np.linalg.norm(np.diff(path, axis=0), axis=1).sum()) - 2 * wire
    return wire, width, run / round(run / (length - 2 * wire)) + 2 * wire


def chain() -> list[tuple[str, trimesh.Trimesh]]:
    """The bought chain where the photo shows it (3DM only, never in the STL). The clasp is out of the picture."""
    out = []
    for name, px in CHAIN_PX.items():
        path = np.c_[mm(px), np.zeros(len(px))]
        link = fitted(path, LINKS[name]) if name.startswith('drop') else LINKS[name]
        links = chains.drape('cable', path, *link, up=(0.0, 0.0, 1.0)).links
        out.append((f'chain_{name}', seats.manifold_to_trimesh(m3d.Manifold.compose(links))))
    return out


def build(photo) -> Piece:
    """The exam's contract: everything is read on the photo already, so `photo` only names what it came from."""
    own_photo(photo, '2906x2906:000040004000200030011802080606'
                   '0c011800a000400040004000c0008000000000800080004000400220041008081004600340018001800180010001000000')
    metal, gems, plated = build_cast()
    order = checklist.Order('necklace', '18k', 'rose', bodies=3, design='H5')
    return Piece(metal, gems, order, photo_camera(), [ReadStones('accent', 'round', SEEN, STONE['big'])], tuple(chain()), plated=plated)


def main(photo: str, out: str) -> int:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    piece = build(photo)
    piece.camera.save(out / 'camera.json')
    rep = checklist.sign_off(piece.metal, piece.stones, piece.order, out, photo_stones=piece.photo_stones,
                             findings=piece.findings)
    print('stones', len(piece.stones), '| castable', rep['castable'], '| grams', rep['grams'], '| size', rep['size_mm'])
    print('failing', rep['failing'], '| notes', rep['notes'])
    shown = trimesh.util.concatenate([piece.metal, *[m for _, m in piece.findings]])
    over = look.outline(photo, piece.camera, shown, width=1500)
    over['image'].save(out / 'outline.png')
    print('outline', over['overlap'])
    sheet, _ = look.beside_photo(photo, piece, out / 'views', size=1800)
    sheet.save(out / 'sheet.png')
    both = versions.two_versions(piece, out / 'versions')    # standard and lightweight, weights and machines
    print('standard', both['standard']['weight'], '| lightweight', both['lightweight'] or both['lightweight_reason'])
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(*sys.argv[1:3]))
