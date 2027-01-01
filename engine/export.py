"""Factory deliverables: metal STL, Rhino 3DM (metal + gem solids on layers) and a one-page PDF spec sheet.

usage (library):
    deliver(job_dir, metal_mesh, stones, meta)          # writes everything below into job_dir
    export_stl(mesh, path)
    export_3dm(metal_mesh, stones, findings, meta, path, brep_parts=())
    spec_sheet(meta, mesh, stones, path)

Conventions: millimetres, finger axis = Y, head towards +Z (as in the training STLs).
`meta` keys (all optional): design, style, part, rev, metal (a METALS key; default gold_18k_yellow),
ring_size_us or inner_diameter_mm, min_wall_mm (from the checks step; estimated here when absent), finish, stamp,
destination, shrink_factor (on request, e.g. 1.02: metal STL only), warnings, notes,
handwork (finishes the factory does by hand after casting),
printer (optional profile from engine/printers.py: pixel-check warning only), min_feature_mm (finest wire/wall; default
min wall), extra_formats (on request: ['step', 'iges'] mesh-based solids for JewelCAD / CNC wax shops).
Format description: analysis/EXPORT_FORMAT.md.
"""
import json
import math
import re
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

import manifold3d
import numpy as np
import rhino3dm
import trimesh
import yaml
from PIL import Image, ImageDraw

import detail_metrics
import factory_notes
import gem_weight
import needles
import printers
import rays
import shells

# Gold metals, the default metal and export/hallmark policy come from the gold-production knowledge base
# (founder rule #38: always gold, mostly 18/21/22k, rarely 14k).
DEFAULTS_YAML = Path(__file__).resolve().parent.parent / 'knowledge/expert/gold_production/engine_defaults.yaml'
DEFAULTS = yaml.safe_load(DEFAULTS_YAML.read_text(encoding='utf-8'))
METALS = {k: {'density': float(m['density_g_cm3']), 'karat': m['karat'], 'fineness': m['fineness'],
              'stamp': m['stamp'], 'label': f"{m['karat']}k gold, {m['colour']}"}
          for k, m in DEFAULTS['metals'].items()}
# on request only (knowledge/expert/metals_casting/alloys.csv: alloy.ag925.density.*, alloy.pt950ru.density)
METALS.update({'silver_925': {'density': 10.36, 'karat': None, 'fineness': 925, 'stamp': '925',
                              'label': 'Silver 925 (on request)'},
               'platinum_950': {'density': 20.7, 'karat': None, 'fineness': 950, 'stamp': 'PT950',
                                'label': 'Platinum 950 (on request)'}})
DENSITY = {k: m['density'] for k, m in METALS.items()}  # g/cm3
METAL_LABEL = {k: m['label'] for k, m in METALS.items()}
DEFAULT_METAL = DEFAULTS['default_metal']
COMPARE_METALS = ['gold_22k_yellow', 'gold_21k_yellow', 'gold_18k_yellow', 'gold_14k_yellow']  # weight.spec_sheet_shows
MESH = DEFAULTS['export']['mesh']
LIGHT_FACES = 100_000  # light_mesh: an internal analysis copy only; deliverables are never reduced (ledger #57)
UPLOAD_NOTE = ('over this printer\'s upload form limit: send the full STL by link or zipped; no reduced copy is made, '
               'because a decimated STL loses the detail the factory prints (ledger #57)')
SHRINK = DEFAULTS['export']['shrinkage']
TRUE_SIZE_TEXT = 'True size, no shrink compensation applied (scale 1.000)'
CASTING_TEXT = ('Assumed, not confirmed by your caster: no sprues in the file (you add them); walls from 0.8 mm and claws from '
                '0.5 mm as drawn are safe in printed wax, 1.0 mm walls through a rubber mould; check anything thinner')
# The caster casts from wax; printed directly or injected into a rubber mould is not known, so the sheet says both
# (knowledge/decisions/casting.yaml: shrinkage_by_route, wax_printed_minimums, wax_injected_minimums, mould_undercuts).
WAX_ROUTES = ('Printed wax: about 1.5-2 % smaller as cast (not compensated in the file); support wax is removed in a bath '
              "at the wax maker's temperature (VisiJet M2 35 C); burnout on the wax maker's schedule",
              'Rubber-mould wax: print a master first; about 5-7 % master to casting (RTV 1-3 %); keep walls 1.0 mm; '
              'deep undercuts, hollows and interlocked parts need a core or to be split, or are printed in wax instead')
# The designers' gauges are the final CAD (bench_setting README §"no blanket thickening", CONVENTIONS): nothing is added
# for polishing, and the factory is told so with what polishing takes (PR-028, allow.finish.stuller).
FINISHING = yaml.safe_load((DEFAULTS_YAML.parents[1] / 'bench_setting/engine_defaults.yaml').read_text(encoding='utf-8'))[
    'casting_design']['finishing_allowance']
POLISH_LOSS_MM = 0.2  # knowledge/expert/gold_production/karat_min_dimensions.csv: allow.finish.stuller
AS_CAST_TEXT = (f"Dimensions are as cast: polishing allowance added {FINISHING['add_to_gauges']:g} mm (polishing can take up "
                f'to {POLISH_LOSS_MM:g} mm); the ring ID is before the bore is polished')
SOLDER_TEXT = 'All findings and solder at the ordered karat; alloy at or above the mark (no negative tolerance)'
NO_875 = {'eu', 'uk', 'gb', 'india', 'in'}  # Vienna Convention / UK / BIS have no 875 grade

# gem proportions as a fraction of the girdle width: table, crown height, girdle thickness, pavilion depth. Inside the
# published ranges (track B bar B5, tools/track_b_bar.py): the round is GIA Excellent (table 56 %, crown 34.3°, pavilion
# 40.76°, depth 61.1 %), the fancy cuts the trade's ideal table and depth ranges (#289)
CUTS = {'round': (0.56, 0.15, 0.03, 0.431), 'oval': (0.55, 0.14, 0.03, 0.43), 'pear': (0.55, 0.14, 0.03, 0.43),
        'marquise': (0.55, 0.14, 0.03, 0.43), 'cushion': (0.60, 0.15, 0.03, 0.50),
        'princess': (0.70, 0.10, 0.03, 0.60), 'emerald': (0.65, 0.12, 0.03, 0.47),
        'asscher': (0.65, 0.12, 0.03, 0.47), 'radiant': (0.65, 0.12, 0.03, 0.49),
        'wedge': (0.60, 0.15, 0.03, 0.50),
        'baguette': (0.65, 0.10, 0.03, 0.45), 'heart': (0.55, 0.14, 0.03, 0.43),
        'trillion': (0.60, 0.10, 0.03, 0.27),  # total 0.40 of the width (tr_depth_kd)
        # a rhombus: no published range. On a stone 1.56 x as long as wide its flat sides slope as a brilliant's do
        # (crown 35 deg, pavilion 41 deg): they lie nearer the axis than half the width, so it is cut shallower
        'lozenge': (0.62, 0.11, 0.03, 0.36),
        # calibrated step-cut fancies: no published proportion range (grade C: measure the stone, ask the caster)
        'hexagon': (0.65, 0.12, 0.03, 0.45), 'kite': (0.62, 0.11, 0.03, 0.40), 'trapezoid': (0.65, 0.12, 0.03, 0.45),
        'halfmoon': (0.62, 0.12, 0.03, 0.45)}
LAYERS = [('Metal', (212, 175, 55)), ('Stones', (185, 225, 255)), ('Findings', (160, 160, 160)),
          ('Reference', (255, 90, 90)), ('Inlays', (20, 20, 20))]
TRILLION_BOW = 0.10  # a trillion's sides swell by this share of their length
TRAPEZOID_NARROW = 0.6  # a trapezoid's short end / its wide end (grade C: calibrated pairs run 0.5-0.7)
KITE_SHOULDER = 1 / 3   # a kite's side corners, this share of its length from its tail


def cut_corners(shape, L, W):
    """The corners of a straight-sided cut, counter-clockwise, length along x: a hexagon's points on x; a kite's long
    point at +x; a trapezoid's wide end at -x."""
    a, b = L / 2, W / 2
    if shape == 'hexagon':
        return np.array([(a, 0.0), (a / 2, b), (-a / 2, b), (-a, 0.0), (-a / 2, -b), (a / 2, -b)])
    if shape == 'kite':
        x = -a + KITE_SHOULDER * L
        return np.array([(a, 0.0), (x, b), (-a, 0.0), (x, -b)])
    return np.array([(a, -TRAPEZOID_NARROW * b), (a, TRAPEZOID_NARROW * b), (-a, b), (-a, -b)])


def _sides(corners, n):
    """About n points round a polygon, the same number on each side, every corner among them."""
    k = max(n // len(corners), 2)
    u = np.arange(k)[:, None] / k
    return np.vstack([p * (1 - u) + q * u for p, q in zip(corners, np.roll(corners, -1, axis=0))])
CABOCHON_DOME = 0.4  # dome height / width of a cabochon gem body (engine/inlays.py CAB_DEPTH)


@dataclass
class Stone:
    """A gem solid placed in its seat. size_mm: (d,) for round, (L, W) otherwise.
    position = girdle centre; direction = table normal (out of the seat); x_axis = length direction."""
    shape: str
    size_mm: tuple
    position: tuple
    direction: tuple = (0.0, 0.0, 1.0)
    setting: str = 'prong'
    x_axis: tuple | None = None
    material: str = 'diamond'
    extra: dict = field(default_factory=dict)

    @property
    def dims(self):
        s = tuple(float(v) for v in np.atleast_1d(self.size_mm))
        return (s[0], s[0]) if len(s) == 1 else s[:2]

    @property
    def size_label(self):
        L, W = self.dims
        return f'{L:.2f}' if self.shape == 'round' else f'{L:.2f}x{W:.2f}'

    @property
    def name(self):
        return f'{self.shape} {self.size_label} mm'


# ---------------------------------------------------------------- sizes and metal report

def ring_sizes(meta):
    """US / EU / inner diameter from meta['ring_size_us'] or meta['inner_diameter_mm'] (None if neither)."""
    if meta.get('inner_diameter_mm') is not None:
        d = float(meta['inner_diameter_mm'])
    elif meta.get('ring_size_us') is not None:
        d = 11.63 + 0.8128 * float(meta['ring_size_us'])
    else:
        return None
    return {'us': round((d - 11.63) / 0.8128, 2), 'eu': round(math.pi * d, 1), 'inner_diameter_mm': round(d, 2)}


def metal_of(meta):
    """The ordered metal key: meta['metal'], else the default (18k yellow). Unknown keys raise."""
    metal = (meta or {}).get('metal') or DEFAULT_METAL
    if metal not in METALS:
        raise ValueError(f'unknown metal {metal!r}; use one of {sorted(METALS)}')
    return metal


def shown_metals(metal):
    """Weight-table metals: the ordered one, then 22k/21k/18k/14k yellow for comparison."""
    return [metal] + [k for k in COMPARE_METALS if k != metal]


def karat_code(metal):
    """'22Y', '18R', '18W', '14W'; 'AG925' / 'PT950' for on-request metals."""
    m = METALS[metal]
    if m['karat'] is None:
        return metal.split('_')[0][:2].upper() + str(m['fineness'])
    return f"{m['karat']}{metal.split('_')[2][0].upper()}"


def shrink_factor(meta):
    """1.0 unless meta['shrink_factor'] is given (export.shrinkage.on_request: 1.015-1.02 for gold)."""
    f = float((meta or {}).get('shrink_factor') or 1.0)
    if not 1.0 <= f <= 1.05:
        raise ValueError(f'shrink_factor {f} outside 1.000-1.050')
    return f


def stl_name(meta, stem, variant=''):
    """export.naming: <style>_<part>_<sizesystem><size>_<karat><colour>_v<rev>[_shrink1.020][_<variant>]_mm.stl"""
    sizes = ring_sizes(meta)
    part = meta.get('part') or ('ring' if sizes else 'piece')
    bits = [str(meta.get('style') or stem).replace(' ', '_'), part]
    if sizes:
        bits.append(f"US{sizes['us']:g}")
    elif meta.get('length_mm') is not None:
        bits.append(f"L{float(meta['length_mm']):g}")
    bits += [karat_code(metal_of(meta)), f"v{meta.get('rev', 1)}"]
    f = shrink_factor(meta)
    if f != 1.0:
        bits.append(f'shrink{f:.3f}')
    if variant:
        bits.append(variant)
    return '_'.join(bits) + '_mm.stl'


def light_mesh(mesh, faces=LIGHT_FACES):
    """A <= `faces` analysis copy (quadric decimation); never a deliverable (ledger #57). The mesh itself when already
    small enough."""
    if len(mesh.faces) <= faces:
        return mesh
    return mesh.simplify_quadric_decimation(face_count=faces)


def spec_notes(meta):
    """Hallmark / alloy / scale lines for the spec sheet (hallmarking.spec_sheet_warns, export.shrinkage)."""
    metal = metal_of(meta)
    f = shrink_factor(meta)
    notes = [TRUE_SIZE_TEXT if f == 1.0 else
             f'Shrink compensation applied on request: scale {f:.3f} on the metal STL only (do not add your own)',
             AS_CAST_TEXT, SOLDER_TEXT, CASTING_TEXT, *WAX_ROUTES]
    dest = str(meta.get('destination') or '').strip().lower()
    if METALS[metal]['karat'] == 21 and not dest:   # the order has no destination field yet: the factory must ask
        notes.append('WARNING: 21k (875) is not a legal grade in the EU, the UK or India; confirm the destination')
    if METALS[metal]['karat'] == 21 and dest in NO_875:
        warn = next(w['text'] for w in DEFAULTS['hallmarking']['spec_sheet_warns'] if 'karat 21' in w['when'])
        notes.append(f"WARNING: {warn} ({meta['destination']}); choose 22k (916) or 18k (750)")
    if metal == 'gold_18k_white_pd':
        notes.append('Pd white pours ~1250-1370 °C (about 300 °C hotter than yellow 18k)')
    if meta.get('mould_note'):
        notes.append(meta['mould_note'])
    return notes


def wall_line(report):
    """The smallest graded spot, and the 1st percentile beside it: the percentile alone is no minimum (GEOM-10)."""
    p1 = f"{report['min_wall_mm']:.2f} mm ({report['min_wall_source']})"
    spot = report.get('thinnest_spot_mm')
    return p1 if spot is None else f'{spot:.2f} mm at the thinnest graded spot; {p1}'


def mould_note(mesh):
    """The sheet's line for a piece a two-part mould cannot give up in one pull (bench.split.mould: the skin with metal
    both above and below it along the best of three axes), else None. A note: rubber gives, so nothing is refused."""
    from bench import split  # imports much of the engine
    m = split.mould(mesh)
    if m['shaded'] <= split.SHADED_TOLD:
        return None
    return (f"RUBBER MOULD: {m['shaded']:.0%} of the skin is shaded from two mould halves pulled along {m['axis']}, the "
            'best of three: the mould maker must cut round it or core it, or use a directly printed wax')


def printer_check(meta, report):
    """Pixel check of the finest feature (meta['min_feature_mm'], else the minimum wall) against meta['printer']."""
    feature = meta.get('min_feature_mm')
    return printers.pixel_check(float(feature if feature is not None else report['min_wall_mm']), meta.get('printer'))


def _manifold(mesh):
    return manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                               tri_verts=np.asarray(mesh.faces, np.uint32)))


RAY_FACES = 12_000_000    # rays x faces in one go where the mesh is no solid: 3,000 at once on 500k faces took 64 GB (CB01)


def min_wall_estimate(mesh, samples=3000, seed=0):
    """Wall thickness between opposing walls, in mm: inward rays from area-weighted surface samples, kept only
    when the hit face faces back (normals within ~45° of anti-parallel), so rays that cross a fillet or run into
    an adjacent face at a concave corner do not count. Returns the 1st percentile (a robust minimum)."""
    pts, fi = trimesh.sample.sample_surface(mesh, samples, seed=seed)
    n = mesh.face_normals[fi]
    wall, facing = rays.first_hit(mesh, pts - n * 1e-4, -n, chunk=int(np.clip(RAY_FACES // max(len(mesh.faces), 1), 8, 100)))
    wall = wall[np.einsum('ij,ij->i', facing, n) < -0.7]
    return float(np.percentile(wall, 1)) if len(wall) else None


PINCH_ROD_R = 0.12  # mm: a rod this thick fuses two sheets that meet along a bare edge
SEAL_BALL_MAX_R = 0.5  # mm: a crevice up to this wide is filled with one ball (CB14's took 0.48); a wider one is rodded,
#                        because a ball over a whole seam is a lump on the piece (H3: 63 mm3, four stones buried)
SEAL_MAX_REL = 0.01    # sealing that changes the metal by more than this has changed the design


def pinch_edges(mesh):
    """Edges shared by more than two faces once the mesh is written as a float32 STL and read back (a
    reader welds equal vertices, and a tolerance weld those within WELD_MM): where two sheets meet along a bare edge,
    e.g. after quadric decimation, or where two swept parts touch (011's outline cusps and posts)."""
    v = np.asarray(mesh.vertices, np.float32)
    if not len(v):
        return np.zeros((0, 2, 3))
    # welded as a reader welds (WELD_MM): float32-equal corners, and the ones a tolerance weld merges
    _, inv = np.unique(np.round(v.astype(float) / _grid(v)).astype(np.int64), axis=0, return_inverse=True)
    # a face the weld collapses is not written (snap_weld): its folded edge is no place where two sheets meet
    f = _without_collapsed(inv.reshape(-1)[np.asarray(mesh.faces)])
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    n = int(inv.max()) + 1
    key, c = np.unique(e[:, 0].astype(np.int64) * n + e[:, 1], return_counts=True)  # one number per edge: 5 x faster
    rep = np.zeros(n, int)  # a vertex per welded index, for the edge's end points
    rep[inv.reshape(-1)] = np.arange(len(v))
    return np.asarray(mesh.vertices)[rep[np.c_[key // n, key % n][c > 2]]]


def _pinch_clusters(bad, gap=0.5):
    """Pinch edges grouped by midpoints closer than gap mm: one crevice is one cluster. No list of near pairs is held
    (8,000 edges within a millimetre are 30 million pairs): the midpoints are filed in cells so small that two in one
    cell are near each other, and two cells are joined by the first near pair found between them."""
    from scipy.spatial import cKDTree
    mids = bad.mean(axis=1)
    side = gap / 1.7321                                      # a cell's diagonal is under gap
    cells, of = np.unique(np.floor(mids / side).astype(np.int64), axis=0, return_inverse=True)
    of = of.reshape(-1)
    held = np.split(np.argsort(of, kind='stable'), np.cumsum(np.bincount(of))[:-1])
    number = {tuple(c): i for i, c in enumerate(cells.tolist())}
    root = list(range(len(cells)))

    def top(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    reach = range(-2, 3)                                     # gap is under two cells
    offsets = [(x, y, z) for x in reach for y in reach for z in reach if (x, y, z) > (0, 0, 0)]
    trees: dict = {}
    for i, (x, y, z) in enumerate(cells.tolist()):
        for dx, dy, dz in offsets:
            j = number.get((x + dx, y + dy, z + dz))
            if j is None or top(i) == top(j):
                continue
            if j not in trees:
                trees[j] = cKDTree(mids[held[j]])
            near = trees[j].query(mids[held[i]], distance_upper_bound=gap * (1 + 1e-9))[0]
            if (near <= gap).any():
                root[top(j)] = top(i)
    group = np.array([top(i) for i in range(len(cells))])[of]
    _, first = np.unique(group, return_index=True)           # clusters in the order of their first edge
    return [bad[group == group[i]] for i in np.sort(first)]


PINCH_MOST = 2000   # bare edges; the stored pieces that close have 226 at most (the owl brooch), the gate's CB14 135


class PinchedError(RuntimeError):
    """A build whose metal touches itself along more edges than the export closes."""


def _refuse_pinched(bad, named):
    """Say where the metal only touches itself. named: (part, low corner, high corner) of the parts that have names."""
    places = []
    for c in sorted(_pinch_clusters(bad), key=len, reverse=True)[:5]:
        at = c.reshape(-1, 3).mean(0)
        parts = [n for n, low, high in named
                 if np.all(at >= np.asarray(low, float) - 0.1) and np.all(at <= np.asarray(high, float) + 0.1)]
        where = [round(float(v), 2) + 0.0 for v in at]
        places.append(f"{len(c)} edges round {where}" + (f" ({' and '.join(parts)})" if parts else ''))
    raise PinchedError(f'export: {len(bad)} bare edges where the metal only touches itself (the export closes at most '
                       f'{PINCH_MOST}): {"; ".join(places)}. Let the surfaces that touch there sink 0.05 mm into each '
                       'other.')


BORE_BAND_MM = 0.3  # a pinch this close to the finger hole's wall is on the wall
BORE_CLEAR_MM = 0.003  # metal added elsewhere is clipped to stay this far outside the wall


def _bore_cylinder(hole):
    """The finger hole widened by BORE_CLEAR_MM, as a long manifold3d cylinder (None without a hole)."""
    if not hole:
        return None
    r = float(hole['id_mm']) / 2 + BORE_CLEAR_MM
    z = np.asarray(hole.get('axis', (0, 1.0, 0)), float)
    z /= np.linalg.norm(z)
    x = np.cross(z, [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0])
    x /= np.linalg.norm(x)
    T = np.c_[x, np.cross(z, x), z, np.asarray(hole.get('center', (0, 0, 0)), float)]
    return manifold3d.Manifold.cylinder(400.0, r, r, 512).translate([0, 0, -200.0]).transform(T)


def _on_bore(pts, hole):
    """Which points lie on (or inside) the finger hole's wall: hole {'id_mm', 'center', 'axis'}."""
    if not hole:
        return np.zeros(len(pts), bool)
    a = np.asarray(hole.get('axis', (0, 1.0, 0)), float)
    a /= np.linalg.norm(a)
    q = pts - np.asarray(hole.get('center', (0, 0, 0)), float)
    return np.linalg.norm(q - np.outer(q @ a, a), axis=1) <= float(hole['id_mm']) / 2 + BORE_BAND_MM


def seal_pinches(mesh, rounds=8, rod_rounds=1, bore=None, placed=None):
    """The delivered STL must read back as one closed solid (verify.check_watertight). The first round gives every
    pinch edge a Ø 2·PINCH_ROD_R rod of metal along it, fused with manifold3d. A crevice where sheets touch at many
    points exposes the next pinch under each rod, and more rods can go on doing so: the gate's CB14 still had 10
    pinches after 135 rods in 8 rounds. So each later round fills every cluster of pinches with one ball that covers
    it, a little larger each round (CB14: 2 balls, r ≤ 0.48 mm). rod_rounds: how many rounds use rods.
    bore: the finger hole {'id_mm', 'center', 'axis'}. A pinch on its wall (the gate's CB08: lighten's open-back scoop
    meets the bore on a bare edge) is opened instead: the rod or ball is cut out of the metal, a groove ≤ 0.5 mm in
    the wall, so nothing is added inside the hole (added metal there put CB08 0.87 mm under the ordered ID); metal
    added anywhere else is clipped to stay outside the hole (a ball on a side face can reach over the bore's rim).
    placed: a list that is given each rod and ball, {'a', 'b', 'r', 'cut'} (a ball: a = b), for bench.stray_rods.
    Returns (mesh, rods + balls)."""
    rods = 0
    hole_cyl = _bore_cylinder(bore)
    union = lambda pieces: manifold3d.Manifold.batch_boolean(pieces, manifold3d.OpType.Add)

    for k in range(rounds):
        bad = pinch_edges(mesh)
        if not len(bad):
            break
        fill, cut_out = [], []
        for c in ([bad] if k < rod_rounds else _pinch_clusters(bad)):
            pts = c.reshape(-1, 3)
            o = (pts.min(0) + pts.max(0)) / 2
            r = float(np.linalg.norm(pts - o, axis=1).max()) + PINCH_ROD_R * (1 + k)
            if k >= rod_rounds and r <= SEAL_BALL_MAX_R:
                cut = bool(_on_bore(o[None], bore)[0])
                (cut_out if cut else fill).append(manifold3d.Manifold.sphere(r, 24).translate(o))
                if placed is not None:
                    placed.append({'a': o.tolist(), 'b': o.tolist(), 'r': r, 'cut': cut})
                continue
            for (a, b), cut in zip(c, _on_bore(c.mean(axis=1), bore)):
                d = b - a
                L = float(np.linalg.norm(d))
                w = PINCH_ROD_R * (1 + 0.5 * max(0, k + 1 - rod_rounds))  # a seam still open gets thicker rods
                rod = manifold3d.Manifold.cylinder(L + 2 * w, w, w, 12).translate([0, 0, -w])
                z = d / L if L > 0 else np.array([0.0, 0.0, 1.0])
                x = np.cross(z, [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0])
                x /= np.linalg.norm(x)
                R = np.c_[x, np.cross(z, x), z]
                (cut_out if cut else fill).append(rod.transform(np.c_[R, a]))
                if placed is not None:
                    placed.append({'a': np.asarray(a, float).tolist(), 'b': np.asarray(b, float).tolist(), 'r': w,
                                   'cut': bool(cut)})
        rods += len(fill) + len(cut_out)
        man = _manifold(mesh)
        if fill:
            man += union(fill) if hole_cyl is None else union(fill) - hole_cyl
        if cut_out:
            man -= union(cut_out)
        out = man.to_mesh()
        mesh = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
    if rods:  # zero-volume shells left by the booleans are debris, not metal (the mermaid kept a 28-face one)
        parts = shells.split(mesh)
        keep = [p for p in parts if abs(p.volume) > 1e-3]
        if 0 < len(keep) < len(parts):
            mesh = trimesh.util.concatenate(keep)
    return mesh, rods


def metal_report(mesh, meta=None):
    """Volume (manifold3d, true size), watertight status, weight for the ordered metal and the comparison
    karats, overall size and minimum wall."""
    meta = meta or {}
    man = _manifold(mesh)
    watertight = man.status() == manifold3d.Error.NoError and bool(mesh.is_watertight)
    vol = float(man.volume()) if watertight else float(abs(mesh.volume))
    wall = meta.get('min_wall_mm')
    return {'volume_mm3': round(vol, 3), 'watertight': watertight, 'bodies': int(mesh.body_count),
            'metal': metal_of(meta),
            'weights_g': {k: round(vol * DENSITY[k] / 1000, 2) for k in shown_metals(metal_of(meta))},
            'extents_mm': [round(float(e), 2) for e in mesh.extents],
            'min_wall_mm': round(float(wall if wall is not None else min_wall_estimate(mesh) or 0), 2),
            'min_wall_source': 'checks: 1 % of the surface is thinner' if wall is not None else
                               'estimated: 1st pct of opposing-wall rays, blind to a neck between two parts',
            'thinnest_spot_mm': meta.get('thinnest_spot_mm')}


# ---------------------------------------------------------------- gem solids

def _outline(shape, L, W, n=64):
    """The girdle outline, about n points, counter-clockwise, length along x."""
    if isinstance(shape, tuple):  # a stone's own outline, read off a photo: its points, brought to its size
        q = np.asarray(shape, float)
        return _sides((q - (q.min(0) + q.max(0)) / 2) / np.ptp(q, axis=0) * [L, W], n)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    if shape in ('round', 'oval', 'cabochon'):
        return np.c_[L / 2 * c, W / 2 * s]
    if shape in ('marquise', 'pear', 'heart', 'wedge'):  # the curve their seats are cut to (a second formula here left a 2:1
        # pear 8 % in its own bezel); point at +x
        import seats
        return seats.stone_outline(shape, L, W, n)
    if shape in ('hexagon', 'kite', 'trapezoid'):
        return _sides(cut_corners(shape, L, W), n)
    if shape == 'halfmoon':  # half an ellipse on its flat side, the flat towards -y
        u = np.linspace(0, np.pi, n // 2, endpoint=False)
        flat = np.linspace(-L / 2, L / 2, n // 2, endpoint=False)
        return np.vstack([np.c_[L / 2 * np.cos(u), W * np.sin(u) - W / 2],
                          np.c_[flat, np.full(n // 2, -W / 2)]])
    if shape == 'cushion':
        e = 2 / 4
        return np.c_[L / 2 * np.sign(c) * np.abs(c) ** e, W / 2 * np.sign(s) * np.abs(s) ** e]
    if shape == 'trillion':  # three bowed sides, a point at +x
        u = np.linspace(0, 1, n // 3, endpoint=False)[:, None]
        corner = [np.array([np.cos(a), np.sin(a)]) for a in (0, 2 * np.pi / 3, 4 * np.pi / 3)]
        q = np.vstack([p0 * (1 - u) + p1 * u + (p0 + p1) * 4 * u * (1 - u) * TRILLION_BOW * math.sqrt(3)
                       for p0, p1 in zip(corner, corner[1:] + corner[:1])])
        return (q - (q.min(0) + q.max(0)) / 2) / np.ptp(q, axis=0) * [L, W]
    k = {'emerald': 0.15, 'princess': 0.02, 'radiant': 0.10, 'asscher': 0.20}.get(shape, 0.0) * W  # corner chamfer
    a, b = L / 2, W / 2
    poly = np.array([(a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k),
                     (-a + k, -b), (a - k, -b)])
    if shape == 'triangle':  # an inlay cell (a panther's nose), point at +x
        poly = np.array([(a, 0.0), (-a, b), (-a, -b)])
    if shape == 'lozenge':
        import seats
        poly = seats.stone_outline(shape, L, W)
        n = 4 * max(n // 4, 1)  # the same number of points on each side, so that all four corners are among them
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[poly, poly[:1]], axis=0), axis=1))]
    u = np.linspace(0, seg[-1], n, endpoint=False)
    closed = np.r_[poly, poly[:1]]
    return np.c_[np.interp(u, seg, closed[:, 0]), np.interp(u, seg, closed[:, 1])]


def _frame(stone):
    d = np.asarray(stone.direction, float)
    d /= np.linalg.norm(d)
    x = np.asarray(stone.x_axis if stone.x_axis is not None else ((1, 0, 0) if abs(d[0]) < 0.9 else (0, 1, 0)), float)
    x = x - d * (x @ d)
    x /= np.linalg.norm(x)
    return x, np.cross(d, x), d


# what a flat-backed stone's `extra` may say of its form; it travels with the stone into the manifest and back.
# outline: another cut's girdle ('pear', 'cushion', 'wedge' ..) in place of the oval. table: an old flat diamond (polki, a
# table cut) in place of the dome: a flat top this share of the stone's size, slanting sides round it.
# An old stone cut by hand has no named cut: outline is then its own points ((x, y), ..), counter-clockwise, length along x.
# facets, in place of the table: its slanting faces as ((towards which side in degrees from x, how steep in degrees, how high it
# passes over the stone's middle in mm), ..), under a flat top at dome_mm
FLAT_BACK = ('dome_mm', 'outline', 'table', 'facets')
# the keys of a stone's `extra` that go into the manifest with it. open_bezel: the photo shows a half or bar bezel
CARRIED = (*FLAT_BACK, 'open_bezel')
EDGE_MM = 0.1  # what the gold closes on: a faceted stone's upright edge is nowhere lower


def flat_outline(stone):
    """The outline a flat-backed stone names, or its own points as a tuple (a file gives them back as lists)."""
    shape = stone.extra.get('outline', 'oval')
    return shape if isinstance(shape, str) else tuple((float(x), float(y)) for x, y in shape)


def outline_name(shape) -> str:
    return shape if isinstance(shape, str) else 'own outline'


def _faceted(outline: np.ndarray, top: float, facets) -> trimesh.Trimesh:
    solid = manifold3d.Manifold.extrude(manifold3d.CrossSection([outline.tolist()]), top)
    for deg, steep, high in facets:
        a, b = math.radians(deg), math.radians(steep)
        if not 0 <= steep <= 60 or (high - math.tan(b) * (outline @ (math.cos(a), math.sin(a)))).min() < EDGE_MM:
            raise ValueError(f'facet {deg:g}, {steep:g}, {high:g}: at most 60 degrees, and {EDGE_MM} mm of edge must stand under it')
        up = np.array([math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b)])
        solid = solid.trim_by_plane(tuple(-up), -high * up[2])
    mesh = solid.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)


def girdle_outline(stone, n=64):
    """The placed stone's own girdle outline, length along x: a flat-backed stone may carry another cut's."""
    return _outline(flat_outline(stone) if stone.shape == 'cabochon' else stone.shape, *stone.dims, n)


def cabochon_mesh(stone, n=64, rings=8):
    """A flat-backed stone: flat base at the girdle plane (position), elliptical dome CABOCHON_DOME × W high, or what its
    `extra` says (FLAT_BACK)."""
    L, W = stone.dims
    o = girdle_outline(stone, n)
    n = len(o)
    h = stone.extra.get('dome_mm', CABOCHON_DOME * W)
    if facets := stone.extra.get('facets'):
        m = _faceted(o, h, facets)
        x, y, d = _frame(stone)
        m.vertices = np.asarray(stone.position, float) + m.vertices @ np.stack([x, y, d])
        return m
    lv = [np.c_[o, np.zeros(n)]]
    if table := stone.extra.get('table'):
        if not 0.2 <= table <= 0.95:
            raise ValueError(f'a flat stone\'s table is 0.2 to 0.95 of its size, not {table}')
        rings, edge = 3, min(0.12, 0.3 * h)              # an upright edge the gold closes on, then the slant to the table
        lv += [np.c_[o, np.full(n, edge)], np.c_[o * table, np.full(n, h)]]
    else:
        for k in range(1, rings):
            t = k / rings
            lv.append(np.c_[o * math.sqrt(1 - t * t), np.full(n, h * t)])
    v = np.vstack(lv + [[(0, 0, h)], [(0, 0, 0)]])
    top, bot = len(v) - 2, len(v) - 1
    i = np.arange(n)
    j = (i + 1) % n
    f = [np.c_[np.full(n, bot), j, i]]
    for r in range(rings - 1):
        a, b = r * n + i, r * n + j
        f += [np.c_[a, b, a + n], np.c_[b, b + n, a + n]]
    f.append(np.c_[np.full(n, top), (rings - 1) * n + i, (rings - 1) * n + j])
    x, y, d = _frame(stone)
    world = np.asarray(stone.position, float) + v[:, :1] * x + v[:, 1:2] * y + v[:, 2:] * d
    m = trimesh.Trimesh(world, np.vstack(f), process=True)
    trimesh.repair.fix_normals(m)
    return m


def gem_mesh(stone, n=64):
    """Closed faceted gem solid (table, crown, girdle, pavilion to a culet point) as a trimesh."""
    if stone.shape == 'cabochon':
        return cabochon_mesh(stone, n)
    L, W = stone.dims
    table, crown, girdle, pav = (f * W for f in CUTS.get(stone.shape, CUTS['round']))
    o = _outline(stone.shape, L, W, n)
    n = len(o)
    z_t, z_g = girdle / 2 + crown, girdle / 2
    rings = [np.c_[o * table / W, np.full(n, z_t)], np.c_[o, np.full(n, z_g)], np.c_[o, np.full(n, -z_g)]]
    v = np.vstack(rings + [[(0, 0, z_t)], [(0, 0, -z_g - pav)]])
    top, bot = 3 * n, 3 * n + 1
    i = np.arange(n)
    j = (i + 1) % n
    f = [np.c_[np.full(n, top), i, j]]
    for r in range(2):
        a, b = r * n + i, r * n + j
        f += [np.c_[a, a + n, b], np.c_[b, a + n, b + n]]
    f.append(np.c_[np.full(n, bot), 2 * n + j, 2 * n + i])
    x, y, d = _frame(stone)
    world = np.asarray(stone.position, float) + v[:, :1] * x + v[:, 1:2] * y + v[:, 2:] * d
    m = trimesh.Trimesh(world, np.vstack(f), process=True)
    trimesh.repair.fix_normals(m)
    return m


def gem_brep(stone):
    """Round stones only: an exact NURBS solid revolved from the brilliant profile (rhino3dm.Brep)."""
    R = stone.dims[0] / 2
    table, crown, girdle, pav = (f * 2 * R for f in CUTS['round'])
    x, _, d = _frame(stone)
    c = np.asarray(stone.position, float)
    pt = lambda r, h: rhino3dm.Point3d(*(c + r * x + h * d))
    prof = rhino3dm.Polyline([pt(0, girdle / 2 + crown), pt(table / 2, girdle / 2 + crown), pt(R, girdle / 2),
                              pt(R, -girdle / 2), pt(0, -girdle / 2 - pav)])
    axis = rhino3dm.Line(pt(0, -2 * R), pt(0, 2 * R))
    rev = rhino3dm.RevSurface.Create(prof.ToNurbsCurve(), axis, 0, 2 * math.pi)
    return rhino3dm.Brep.CreateFromRevSurface(rev, False, False)


def carat(stone):
    L, W = stone.dims
    depth = sum(CUTS.get(stone.shape, CUTS['round'])[1:]) * W
    return gem_weight.carats(stone.shape, L, W, depth, stone.material, float(gem_mesh(stone).volume),
                             stone.extra.get('density'))


def stone_table(stones):
    """Stones grouped by (shape, size, setting): rows of dicts with count and carat estimates."""
    rows = {}
    for s in stones:
        cut = s.shape
        flat = bool(s.extra.get('table') or s.extra.get('facets'))
        if s.shape == 'cabochon' and (flat or 'outline' in s.extra):       # said as the stone is bought
            cut = f"{'flat' if flat else 'cabochon'} {outline_name(flat_outline(s))}"
        k = (cut, s.size_label, s.setting, s.material, bool(s.extra.get('cast_in_place')))
        r = rows.setdefault(k, {'shape': s.shape, 'cut': cut, 'size_mm': s.size_label, 'setting': s.setting,
                                'material': s.material, 'count': 0, 'ct_each': round(carat(s), 3),
                                'set_in_wax': 'yes' if s.extra.get('cast_in_place') else 'no'})
        r['count'] += 1
    for r in rows.values():
        r['ct_total'] = round(r['ct_each'] * r['count'], 3)
    return list(rows.values())


# ---------------------------------------------------------------- B-Rep parts (CadQuery / OCP)

def brep_to_mesh(shape, tol=0.005, ang_tol=0.1):
    """Tessellate a CadQuery Shape/Workplane (anything with .tessellate(tol, angTol)) into a trimesh."""
    shape = shape.val() if hasattr(shape, 'val') else shape
    verts, tris = shape.tessellate(tol, ang_tol)
    v = np.array([p.toTuple() if hasattr(p, 'toTuple') else tuple(p) for p in verts], float)
    return trimesh.Trimesh(v, np.asarray(tris, int), process=True)


# ---------------------------------------------------------------- writers

def export_stl(mesh, path):
    """Binary STL in mm. A face whose corners weld into one point at the STL's float32 (a sliver a displacement or a
    boolean left: the texture step's output on CB13 had 204, #135) is not written: it has no area, and read back it
    puts its edge on more than two faces, so the delivered file would not be watertight. Its neighbours close it."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    keep = ~collapsed_faces(mesh)
    if not keep.all():
        mesh = trimesh.Trimesh(mesh.vertices, np.asarray(mesh.faces)[keep], process=False)
    mesh.export(path, file_type='stl')
    return path


def collapsed_faces(mesh):
    """Faces with two corners welded together once the vertices are float32 (as an STL reader welds them)."""
    _, inv = np.unique(np.asarray(mesh.vertices, np.float32), axis=0, return_inverse=True)
    f = inv.reshape(-1)[np.asarray(mesh.faces)]
    return (f[:, 0] == f[:, 1]) | (f[:, 1] == f[:, 2]) | (f[:, 0] == f[:, 2])


# ---------------------------------------------------------------- STL integrity (Phase 0 step 0.4)
# 011's job reported a solid while its STL read back with 24 non-manifold edges and 677 degenerate faces
# (analysis/designer_vs_ours, analysis/EXPORT_INTEGRITY.md). The claim was made on the in-memory mesh's index
# topology (manifold3d accepts two coincident vertices with different indices); a file is welded by position.
# Two things survived seal_pinches: zero-area "needle" triangles (three distinct, collinear corners) and vertices
# on the symmetry plane a reader's tolerance weld merges (distinct in float32, 1e-9 mm apart). So the delivered
# mesh is cleaned the way a reader will weld it (snap to WELD_MM), and the written file is read back and graded.
WELD_MM = 1e-5      # a reader's weld: corners closer than this are one point (float32 holds 1e-5 mm to ±128 mm)
DEGENERATE_MM2 = 1e-12  # a face with less area than this has none (the measure analysis/designer_vs_ours used)
STL_INTEGRITY = {"nonmanifold": 0, "boundary": 0, "bodies": 1,
                 # degenerate faces left after cleaning, as a share of the faces: calibrated in
                 # analysis/EXPORT_INTEGRITY.md (0 on every engine build cleaned; the designer files ship 0-4.6 %)
                 "degenerate_share": 0.0}


def _grid(v):
    """The weld grid: WELD_MM, coarser only where float32 cannot hold it (a 200 mm bracelet)."""
    big = float(np.abs(v).max()) if len(v) else 1.0
    return max(WELD_MM, 4 * float(np.spacing(np.float32(big))))


def _without_collapsed(f):
    return f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]


def snap_weld(mesh, drop=True):
    """The mesh as an STL reader sees it: corners snapped to the weld grid and welded; with drop, collapsed faces
    dropped, and a face with its exact reverse twin (a zero-thickness double sheet) dropped with it (a reader keeps
    them: stl_topology reads them as they are)."""
    v = np.asarray(mesh.vertices, float)
    g = _grid(v)
    q = np.round(v / g).astype(np.int64)
    uq, inv = np.unique(q, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    f = inv[np.asarray(mesh.faces)]
    if drop:
        f = _without_collapsed(f)
        key = np.sort(f, axis=1)
        _, first, cnt = np.unique(key, axis=0, return_index=True, return_counts=True)
        if (cnt > 1).any():  # the same three corners twice: a sheet with no thickness, or a duplicate
            dup = np.isin(np.arange(len(f)), first[cnt == 1], invert=True)
            f = f[~dup]
    used = np.unique(f)
    remap = np.full(len(uq), -1, np.int64)
    remap[used] = np.arange(len(used))
    verts = (uq[used] * g).astype(np.float32).astype(float)
    return trimesh.Trimesh(verts, remap[f], process=False)


def _areas(v, f):
    t = v[f]
    return 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)


def flip_needles(mesh, passes=12):
    """Zero-area needles (three distinct collinear corners) removed by flipping their long edge: needle (b, c, a)
    with b on c-a and its neighbour (a, c, d) become (b, c, d) and (b, d, a), the same surface without a face of no
    area. A flip that would make an edge already in the mesh is skipped, and one that would make a degenerate face too,
    unless the neighbour is a needle itself and the edge gets shorter. Returns (mesh, flips)."""
    v = np.asarray(mesh.vertices, float)
    f = np.asarray(mesh.faces).copy()
    n = len(v)
    flips = 0
    for _ in range(passes):
        bad = np.nonzero(_areas(v, f) < DEGENERATE_MM2)[0]
        if not len(bad):
            break
        e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
        keys = e[:, 0] * n + e[:, 1]
        order = np.argsort(keys)
        sk = keys[order]
        und = np.unique(np.sort(e, axis=1)[:, 0] * n + np.sort(e, axis=1)[:, 1])
        busy, changed = set(), 0
        for i in bad:
            if i in busy:
                continue
            tri = f[i]
            L = [np.linalg.norm(v[tri[(k + 1) % 3]] - v[tri[(k + 2) % 3]]) for k in range(3)]
            k = int(np.argmax(L))  # b = tri[k] is opposite the long edge c -> a
            b, c, a = tri[k], tri[(k + 1) % 3], tri[(k + 2) % 3]
            j = np.searchsorted(sk, a * n + c)  # the neighbour holds a -> c
            if j >= len(sk) or sk[j] != a * n + c:
                continue
            nb = int(order[j] % len(f))
            if nb in busy or nb == i:
                continue
            t2 = f[nb]
            d = int(t2[(list(t2).index(a) + 2) % 3])
            if d in (b, c, a):
                continue
            lo, hi = min(b, d), max(b, d)
            if np.searchsorted(und, lo * n + hi) < len(und) and und[np.searchsorted(und, lo * n + hi)] == lo * n + hi:
                continue  # b-d is already an edge: the flip would make it non-manifold
            new = np.array([[b, c, d], [b, d, a]])
            if (_areas(v, new) < DEGENERATE_MM2).any() and not (  # two needles back to back: flip their shared edge to
                    _areas(v, t2[None])[0] < DEGENERATE_MM2        # a shorter one, and each gets a real face beside it
                    and np.linalg.norm(v[b] - v[d]) < L[k]):
                continue
            f[i], f[nb] = new
            busy.update((i, nb))
            changed += 1
        flips += changed
        if not changed:
            break
    return trimesh.Trimesh(v, f, process=False), flips


def stl_topology(mesh_or_path) -> dict:
    """What a reader finds in an STL (or a mesh about to be written as one): welded at WELD_MM in float32; edges on
    more than two faces (non-manifold) or one (boundary), faces of no area, bodies, watertight."""
    if isinstance(mesh_or_path, (str, Path)):
        mesh_or_path = trimesh.load(mesh_or_path, force='mesh', process=False)
    return welded_topology(snap_weld(trimesh.Trimesh(np.asarray(mesh_or_path.vertices, np.float32).astype(float),
                                                     np.asarray(mesh_or_path.faces), process=False), drop=False))


def welded_topology(m) -> dict:
    """`stl_topology` of a mesh that `snap_weld(drop=False)` has already welded, for a caller that needs it welded too."""
    f = np.asarray(m.faces)
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    e = e[e[:, 0] != e[:, 1]]  # a collapsed face's own zero-length edge is no edge; its other edges count
    nv = len(m.vertices)
    c = np.unique(e[:, 0] * nv + e[:, 1], return_counts=True)[1]      # one number an edge: 30 times faster than rows
    deg = int((_areas(np.asarray(m.vertices), f) < DEGENERATE_MM2).sum())
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(nv, nv))
    bodies = connected_components(g, directed=False)[0] - (nv - len(np.unique(f)))
    nm, bd = int((c > 2).sum()), int((c == 1).sum())
    return {'faces': len(f), 'nonmanifold': nm, 'boundary': bd, 'degenerate': deg,
            'degenerate_share': round(deg / max(1, len(f)), 6), 'bodies': int(bodies),
            'watertight': nm == 0 and bd == 0}


def stl_ok(topo: dict, rules: dict = STL_INTEGRITY) -> list:
    """Why an STL is not a clean closed solid (an empty list: it is one)."""
    why = []
    if topo['nonmanifold'] > rules['nonmanifold']:
        why.append(f"{topo['nonmanifold']} non-manifold edges")
    if topo['boundary'] > rules['boundary']:
        why.append(f"{topo['boundary']} open (boundary) edges")
    if topo['degenerate_share'] > rules['degenerate_share']:
        why.append(f"{topo['degenerate']} degenerate faces ({100 * topo['degenerate_share']:.3f} %)")
    if topo['bodies'] != rules['bodies']:
        why.append(f"{topo['bodies']} bodies")
    return why


def clean_for_stl(mesh, bore=None, rounds=4, bodies=1, named=()):
    """The delivered mesh made clean as a reader welds it. Each round snap-welds and flips the needles; when the
    welded mesh still pinches, the unwelded one (index-manifold, as manifold3d needs it) is sealed (seal_pinches)
    and the round repeats. Returns (mesh, report); the volume changes only by the seal's rods.
    PinchedError where more than PINCH_MOST edges are bare: named: _refuse_pinched's."""
    rep = {'rounds': 0, 'flips': 0, 'rods': 0, 'placed': []}
    out, built = mesh, abs(float(mesh.volume))
    for _ in range(rounds):
        rep['rounds'] += 1
        out, fl = flip_needles(snap_weld(mesh))
        out = needles.collapse(out, DEGENERATE_MM2)[0]  # what a flip has to leave
        rep['flips'] += fl
        rep['topology'] = stl_topology(out)
        if not stl_ok(rep['topology'], STL_INTEGRITY | {'bodies': bodies}) or not len(pinch_edges(mesh)) or \
                _manifold(mesh).status() != manifold3d.Error.NoError:
            break
        if len(bare := pinch_edges(mesh)) > PINCH_MOST:
            _refuse_pinched(bare, named)
        here = []
        sealed, rods = seal_pinches(mesh, bore=bore, placed=here)
        if not len(sealed.faces):
            break
        mesh = sealed
        rep['rods'] += rods
        rep['placed'] += here
    rep['volume_change_mm3'] = round(abs(float(out.volume)) - built, 4)
    if abs(rep['volume_change_mm3']) > SEAL_MAX_REL * built:
        raise RuntimeError(f"export: closing the STL's pinches changed the metal from {built:.2f} by "
                           f"{rep['volume_change_mm3']:+.2f} mm3 ({rep['rods']} rods and balls): not the graded piece")
    return out, rep


def _rhino_mesh(m):
    rm = rhino3dm.Mesh()
    for x, y, z in np.asarray(m.vertices, float):
        rm.Vertices.Add(x, y, z)
    for a, b, c in np.asarray(m.faces, int):
        rm.Faces.AddFace(int(a), int(b), int(c))
    rm.Normals.ComputeNormals()
    rm.Compact()
    return rm


def _attr(layer, name, text):
    a = rhino3dm.ObjectAttributes()
    a.LayerIndex = layer
    a.Name = name
    for k, v in text.items():
        a.SetUserString(str(k), str(v))
    return a


def _meta_text(meta, report):
    sizes = ring_sizes(meta) or {}
    metal = metal_of(meta)
    t = {'design': meta.get('design', ''), 'units': 'mm', 'metal': metal, 'stamp': METALS[metal]['stamp'],
         'scale_applied': f'{shrink_factor(meta):.3f}', 'scale_note': spec_notes(meta)[0],
         'volume_mm3': report['volume_mm3'], 'watertight': report['watertight']}
    if meta.get('handwork'):
        t['handwork'] = '; '.join(meta['handwork'])
    t.update({f'ring_size_{k}': v for k, v in sizes.items()})
    t.update({f'weight_g_{k}': v for k, v in report['weights_g'].items()})
    return t


def export_3dm(metal_mesh, stones, findings, meta, path, brep_parts=(), report=None, inlays=()):
    """Rhino 3DM (version 8, mm). Layers Metal / Stones / Findings / Reference / Inlays.
    inlays: iterables of (name, trimesh, info) — the enamel, lacquer or onyx that fills a recessed cell
    (engine/inlays.py), on its own layer with its material, area and volume; never in the cast STL.
    findings and brep_parts: iterables of (name, geometry); findings are trimeshes, brep_parts CadQuery
    shapes (meshed onto Metal::Exact parts, plus a STEP sidecar next to `path` for the exact B-Rep)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    report = report or metal_report(metal_mesh, meta)
    text = _meta_text(meta, report)
    f = rhino3dm.File3dm()
    f.Settings.ModelUnitSystem = rhino3dm.UnitSystem.Millimeters
    f.Settings.ModelAbsoluteTolerance = 0.001
    f.ApplicationName = 'jewelrycad-hybrid engine/export.py'
    for k, v in text.items():
        f.Strings[k] = str(v)
    idx = {}
    for name, col in LAYERS:
        lay = rhino3dm.Layer()
        lay.Name = name
        lay.Color = (*col, 255)
        idx[name] = f.Layers.Add(lay)

    f.Objects.AddMesh(_rhino_mesh(metal_mesh), _attr(idx['Metal'], f'metal {metal_of(meta)}', text))

    for i, s in enumerate(stones, 1):
        st = {'shape': s.shape, 'size_mm': s.size_label, 'setting': s.setting, 'material': s.material,
              'carat_est': round(carat(s), 4), 'index': i}
        a = _attr(idx['Stones'], s.name, st)
        brep = gem_brep(s) if s.shape == 'round' else None
        if brep is not None and brep.IsSolid:
            f.Objects.AddBrep(brep, a)
        else:
            f.Objects.AddMesh(_rhino_mesh(gem_mesh(s)), a)

    for name, m in findings or ():
        f.Objects.AddMesh(_rhino_mesh(m), _attr(idx['Findings'], name, {'kind': 'finding'}))

    for name, m, info in inlays or ():
        f.Objects.AddMesh(_rhino_mesh(m), _attr(idx['Inlays'], name, {'kind': 'inlay', **info}))

    brep_parts = list(brep_parts or ())
    if brep_parts:
        sub = rhino3dm.Layer()
        sub.Name = 'Exact parts'
        sub.ParentLayerId = f.Layers[idx['Metal']].Id
        sub.Visible = False  # already unioned into the metal mesh; shown on demand
        sub_i = f.Layers.Add(sub)
        for name, shape in brep_parts:
            note = {'source': 'CadQuery B-Rep, meshed at 0.005 mm'}
            if hasattr(shape, 'val') or hasattr(shape, 'exportStep'):
                step = path.with_name(f'{path.stem}_{name}.step')
                (shape.val() if hasattr(shape, 'val') else shape).exportStep(str(step))
                note['exact_step'] = step.name
            f.Objects.AddMesh(_rhino_mesh(brep_to_mesh(shape)), _attr(sub_i, name, note))

    if not f.Write(str(path), 8):
        raise OSError(f'rhino3dm failed to write {path}')
    return path


# ---------------------------------------------------------------- previews and spec sheet

VIEWS = {'top': ((0, 0, 1), (0, 1, 0)), 'front': ((0, -1, 0.0), (0, 0, 1)),
         'side': ((1, 0, 0), (0, 0, 1)), 'iso': ((0.55, -0.6, 0.6), (0, 0, 1))}
METAL_RGB = {'silver_925': (205, 208, 212), 'platinum_950': (215, 215, 218),
             **{k: (222, 222, 216) for k in METALS if '_white' in k}}


def render_views(meshes, out_dir, size=600, names=VIEWS):
    """Flat-shaded orthographic previews (painter's algorithm), one PNG per view.
    meshes: list of (trimesh, rgb). Simple stand-ins until the Blender renders exist."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tris = np.vstack([m.triangles for m, _ in meshes])
    nrm = np.vstack([m.face_normals for m, _ in meshes])
    col = np.vstack([np.tile(c, (len(m.faces), 1)) for m, c in meshes]).astype(float)
    ss = 2
    paths = []
    for name in names:
        eye, up = (np.asarray(v, float) for v in VIEWS[name])
        eye /= np.linalg.norm(eye)
        right = np.cross(up, eye)
        right /= np.linalg.norm(right)
        up2 = np.cross(eye, right)
        P = np.stack([tris @ right, tris @ up2], -1)
        depth = (tris @ eye).mean(1)
        lo, hi = P.reshape(-1, 2).min(0), P.reshape(-1, 2).max(0)
        scale = 0.9 * size * ss / max(hi - lo)
        P = (P - (lo + hi) / 2) * scale * [1, -1] + size * ss / 2
        light = eye + 0.6 * up2 + 0.3 * right
        light /= np.linalg.norm(light)
        shade = 0.25 + 0.75 * np.clip(nrm @ light, 0, 1)
        spec = np.clip(nrm @ light, 0, 1) ** 24 * 80
        rgb = np.clip(col * shade[:, None] + spec[:, None], 0, 255).astype(int)
        img = Image.new('RGB', (size * ss, size * ss), (255, 255, 255))
        dr = ImageDraw.Draw(img)
        facing = nrm @ eye > 0
        for k in np.argsort(depth):
            if facing[k]:
                dr.polygon([tuple(p) for p in P[k]], fill=tuple(rgb[k]))
        p = out_dir / f'{name}.png'
        img.resize((size, size), Image.LANCZOS).save(p)
        paths.append(p)
    return paths


CROP_UM = 10       # 100 % zoom of the job sheet's detail crops: 1 px = 10 um, the printer's surface accuracy (#280)
CROP_PX = 400      # a crop is 4 mm across at that scale
CROP_SPOTS = 3


def detail_crops(mesh, spots, out_dir, px_um=CROP_UM, size=CROP_PX, rgb=(222, 184, 92)):
    """100 % zoom crops of the finest detail (issue #280 item 4): one PNG per spot of
    `detail_metrics.measure(mesh, spots=n)['finest']`, orthographic along the spot's normal at a fixed scale
    (1 px = px_um um), flat-shaded so every facet shows as the printer will see it, with a 0.5 mm scale bar and the
    local radius and facet size. Same scale on every job, so two crops compare by eye."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    half = size * px_um / 2000.0                                         # mm from the centre to the frame's edge
    tris_all, nrm_all = mesh.triangles, mesh.face_normals
    paths = []
    for i, sp in enumerate(spots, 1):
        c, eye = np.asarray(sp['centre'], float), np.asarray(sp['normal'], float)
        near = (np.linalg.norm(tris_all - c, axis=2).min(axis=1) <= half * 1.5) & (nrm_all @ eye > 0)
        tris, nrm = tris_all[near] - c, nrm_all[near]
        up = np.array([0.0, 0.0, 1.0]) if abs(eye[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
        right = np.cross(up, eye)
        right /= np.linalg.norm(right)
        up2 = np.cross(eye, right)
        ss = 2
        k = ss * 1000.0 / px_um                                          # px per mm
        P = np.stack([tris @ right, tris @ up2], -1) * k * [1, -1] + size * ss / 2
        light = eye + 0.6 * up2 + 0.3 * right
        light /= np.linalg.norm(light)
        lam = np.clip(nrm @ light, 0, 1)
        shade = np.clip(np.asarray(rgb, float) * (0.25 + 0.75 * lam)[:, None] + (lam ** 24 * 80)[:, None], 0, 255)
        img = Image.new('RGB', (size * ss, size * ss), (255, 255, 255))
        dr = ImageDraw.Draw(img)
        for j in np.argsort((tris @ eye).mean(axis=1)):
            dr.polygon([tuple(p) for p in P[j]], fill=tuple(int(v) for v in shade[j]))
        img = img.resize((size, size), Image.LANCZOS)
        dr = ImageDraw.Draw(img)
        bar = int(round(500 / px_um))                                    # 0.5 mm
        dr.rectangle([0, 0, size, 24], fill=(255, 255, 255))
        dr.rectangle([0, size - 30, 64 + bar, size], fill=(255, 255, 255))
        dr.rectangle([10, size - 18, 10 + bar, size - 14], fill=(0, 0, 0))
        dr.text((14 + bar, size - 24), '0.5 mm', fill=(0, 0, 0))
        dr.text((10, 8), f"100 %: 1 px = {px_um:g} um · r {sp['radius_mm']:.2f} mm · "
                         f"facet {sp['detail_edge_mm']:.3f} mm", fill=(0, 0, 0))
        p = out_dir / f'detail_{i}.png'
        img.save(p)
        paths.append(p)
    return paths


def preview_rgb(meta):
    return METAL_RGB.get(metal_of(meta), (232, 168, 140) if 'rose' in metal_of(meta) else (222, 184, 92))


def _preview_meshes(mesh, stones, meta):
    m = mesh if len(mesh.faces) <= 300_000 else mesh.simplify_quadric_decimation(face_count=300_000)
    out = [(m, preview_rgb(meta))]
    out += [(gem_mesh(s), (190, 225, 250)) for s in stones]
    return out


def _plain(value) -> str:
    """Text for a PDF paragraph. A paragraph reads markup, and an <img> in it fetches files and addresses: names, notes and
    stone kinds come from the order and from the agent's sandbox, so nothing but this module's own <b> stays markup."""
    from xml.sax.saxutils import escape
    return re.sub(r'&lt;(/?b)&gt;', r'<\1>', escape(str(value)))


def spec_sheet(meta, mesh, stones, path, previews=None, report=None, parts=None, crops=()):
    """One-page A4 PDF (fields from engine_defaults.yaml spec_sheet_fields): style, size, karat + stamp, finish,
    units/scale, part list, weights per karat, stone list, dimensions, wall, watertight, hallmark notes, previews, and
    the 100 % zoom crops of the finest detail (`detail_crops`)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm as MM
    from reportlab.platypus import KeepInFrame, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from reportlab.platypus import Image as RLImage

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    report = report or metal_report(mesh, meta)
    if previews is None:
        previews = render_views(_preview_meshes(mesh, stones, meta), path.parent / 'previews')
    st = getSampleStyleSheet()
    grid = TableStyle([('GRID', (0, 0), (-1, -1), 0.4, colors.grey), ('FONTSIZE', (0, 0), (-1, -1), 8.5),
                       ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eeeeee')),
                       ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')])

    cell = st['Normal'].clone('cell', fontSize=8.5, leading=10)

    def table(rows, widths):
        rows = [[Paragraph(_plain(v), cell) for v in r] for r in rows]
        t = Table(rows, colWidths=[w * MM for w in widths], hAlign='LEFT')
        t.setStyle(grid)
        return t

    sizes = ring_sizes(meta)
    metal = metal_of(meta)
    m = METALS[metal]
    check = printer_check(meta, report)
    white = '_white' in metal
    ex = report['extents_mm']
    summary = [['Item', 'Value'],
               ['Style / revision', f"{meta.get('style') or meta.get('design', 'design')} / v{meta.get('rev', 1)}"],
               ['Ring size', f"US {sizes['us']:g} (US/Canada scale) / EU {sizes['eu']:g} (ISO 8653 circumference) / "
                             f"inner diameter {sizes['inner_diameter_mm']:.2f} mm" if sizes else 'n/a'],
               ['Metal', f"<b>{m['label']}</b> · fineness {m['fineness']}"],
               ['Finish', meta.get('finish') or ('high polish, rhodium plated' if white else 'high polish')],
               ['Stamp request', f"{meta.get('stamp') or m['stamp']} · "
                                 f"{DEFAULTS['hallmarking']['mark_area']['value']}"],
               ['Units / scale', f'mm · {spec_notes(meta)[0]}'],
               ['Parts', parts or 'metal STL (cast); 3DM (metal + gem solids on layers)'],
               ['Overall size (X x Y x Z)', f'{ex[0]:.2f} x {ex[1]:.2f} x {ex[2]:.2f} mm'],
               ['Metal volume', f"{report['volume_mm3']:.1f} mm³"],
               ['Thinnest metal', wall_line(report)],
               ['Printer resolution', printers.pixel_note(check)],
               ['Watertight (manifold3d)', 'yes' if report['watertight'] else 'NO: repair before casting'],
               ['Bodies', str(report['bodies'])]]
    ws = report['weights_g']
    weights = [['Alloy'] + [f"<b>{METALS[k]['stamp']}</b>" if k == metal else METALS[k]['stamp'] for k in ws],
               ['Metal'] + [f'<b>{METAL_LABEL[k]}</b>' if k == metal else METAL_LABEL[k] for k in ws],
               ['Density g/cm³'] + [f'{DENSITY[k]:.2f}' for k in ws],
               ['Est. weight g'] + [f'<b>{w:.2f}</b>' if k == metal else f'{w:.2f}' for k, w in ws.items()]]
    rows = stone_table(stones)
    stones_t = [['Shape', 'Size mm', 'Count', 'Setting', 'Material', 'Set in wax', 'Est. ct each',
                 'Est. ct total']] + [
        [r['cut'], r['size_mm'], r['count'], r['setting'], r['material'], r['set_in_wax'], f"{r['ct_each']:.3f}",
         f"{r['ct_total']:.3f}"] for r in rows] + (
        [['Total', '', sum(r['count'] for r in rows), '', '', '', '', f"{sum(r['ct_total'] for r in rows):.3f}"]]
        if rows else [['(no stones)', '', '', '', '', '', '', '']])

    w_img = 43
    imgs = [RLImage(str(p), width=w_img * MM, height=w_img * MM) for p in previews[:4]]
    caps = [Paragraph(f'<font size=7>{_plain(Path(p).stem)}</font>', st['Normal']) for p in previews[:4]]
    story = [Paragraph(f"Factory spec sheet: {_plain(meta.get('design', 'design'))}", st['Title']),
             Paragraph(f"Units mm · finger axis Y · generated {date.today().isoformat()} by jewelrycad-hybrid. "
                       'Files: metal STL (cast), 3DM (metal + gem solids on layers). Stones are not part of the '
                       'cast STL.', st['Normal']),
             Spacer(1, 4 * MM),
             table(summary, [50, 130]), Spacer(1, 3 * MM),
             Paragraph('<b>Estimated metal weight per karat</b> (ordered metal in bold, g to 0.01)', st['Normal']),
             Spacer(1, 1.5 * MM), table(weights, [24] + [26] * len(ws)),
             Spacer(1, 4 * MM), Paragraph('<b>Stones to buy and set</b>', st['Normal']), Spacer(1, 1.5 * MM),
             table(stones_t, [25, 20, 14, 23, 30, 18, 25, 25]), Spacer(1, 4 * MM),
             Table([imgs, caps], colWidths=[(w_img + 2) * MM] * len(imgs), hAlign='LEFT') if imgs else Spacer(1, 1)]
    if crops:
        w_crop = 57
        story += [Spacer(1, 3 * MM), Paragraph(
            f'<b>Finest detail at 100 %</b> (1 px = {CROP_UM} um, flat-shaded: every facet the printer gets is '
            'visible)', st['Normal']), Spacer(1, 1.5 * MM),
            Table([[RLImage(str(p), width=w_crop * MM, height=w_crop * MM) for p in crops[:3]]],
                  colWidths=[(w_crop + 2) * MM] * len(crops[:3]), hAlign='LEFT')]
    technical = len(story)                          # from here on: the notes, under their own heading after the how
    if meta.get('casting'):  # boxed, above the general notes: a standard burnout destroys the stones (CIP-024)
        box = Table([[Paragraph(f'<b>{factory_notes.TITLE}</b>', cell)]]
                    + [[Paragraph(f'• {_plain(x)}', cell)] for x in factory_notes.schedule_lines(meta['casting'])],
                    colWidths=[180 * MM], hAlign='LEFT')
        box.setStyle(TableStyle([('BOX', (0, 0), (-1, -1), 1.2, colors.black), ('TOPPADDING', (0, 0), (-1, -1), 1),
                                 ('BOTTOMPADDING', (0, 0), (-1, -1), 1)]))
        story += [Spacer(1, 3 * MM), box]
    story += [Spacer(1, 3 * MM), Paragraph('<b>Casting and hallmark</b>', st['Normal'])]
    story += [Paragraph(f'• {_plain(n)}', cell) for n in spec_notes(meta) + inlay_lines(meta) + list(meta.get('warnings') or ())
                                                      + ([f"WARNING: {check['warning']}"] if check['warning'] else [])]
    if meta.get('handwork'):
        story += [Spacer(1, 3 * MM), Paragraph('<b>Finish and handwork after casting</b>', st['Normal'])]
        story += [Paragraph(f'• {_plain(n)}', cell) for n in meta['handwork']]
    if meta.get('notes'):
        story += [Spacer(1, 3 * MM), Paragraph(f"Notes: {_plain(meta['notes'])}", st['Normal'])]
    story += [Spacer(1, 3 * MM), Paragraph(
        '<font size=7>Weights are estimates: metal volume × alloy density (casting loss and sprues not included). '
        'Carats are the trade formulas for the cut at the density of the stone listed (about 10 % either way). Previews are simple renders of the delivered mesh.</font>',
        st['Normal'])]
    one_page = lambda part: KeepInFrame(A4[0] - 32 * MM, A4[1] - 26 * MM, part, mode='shrink')
    if meta.get('how'):     # the overview, then how the piece is made, then the technical notes, each from a new page
        from bench import how_made  # imports much of the engine
        heading = lambda text, style: Paragraph(_plain(text), cell if style == 'Normal' else
                                           st[style].clone(style, keepWithNext=1))
        story = [one_page(story[:technical]), PageBreak(),
                 *how_made.story(meta['how'], path.parent, report, metal, heading, table), PageBreak(),
                 Paragraph(how_made.AFTER_TITLE, st['Heading2']), *story[technical:]]
    else:
        story = [one_page(story)]
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * MM, rightMargin=15 * MM, topMargin=12 * MM,
                      bottomMargin=12 * MM, title=f"Spec sheet {meta.get('design', '')}").build(story)
    return path


def inlay_table(inlays):
    """Inlays grouped by material: cells, area and volume (spec sheet and manifest)."""
    rows = {}
    for _, m, info in inlays:
        r = rows.setdefault(info['material'], {'material': info['material'], 'cells': 0, 'area_mm2': 0.0,
                                               'volume_mm3': 0.0, 'cell_depth_mm': info.get('depth'),
                                               'wall_mm': info.get('wall')})
        r['cells'] += 1
        r['area_mm2'] = round(r['area_mm2'] + float(info.get('area_mm2', 0.0)), 3)
        r['volume_mm3'] = round(r['volume_mm3'] + float(m.volume), 4)
    return list(rows.values())


def inlay_lines(meta):
    """Spec-sheet lines for the inlay cells: material, cells, area, depth (the factory fills them after casting)."""
    return [f"INLAY {r['material'].upper()}: {r['cells']} recessed cell(s), {r['area_mm2']:.1f} mm², "
            f"{r['cell_depth_mm']} mm deep"
            f"{', walls ≥ %s mm' % r['wall_mm'] if r['wall_mm'] is not None else ''}; filled after casting and polishing "
            "(3DM layer Inlays)" for r in meta.get('inlays') or ()]


def deliver(job_dir, metal_mesh, stones=(), meta=None, findings=(), brep_parts=(), stem=None, inlays=(), late=None,
            named=()):
    """Write the full factory package into job_dir; returns {'stl', '3dm', 'pdf', 'previews', 'manifest'}.
    late(stl_path, placed) -> lines: what can only be measured on the written STL (placed: the rods and balls the
    cleaning laid); added to the warnings before the spec sheet.
    named: the parts that have names, for clean_for_stl's refusal."""
    meta = dict(meta or {})
    if inlays:
        meta['inlays'] = inlay_table(inlays)
    stones = list(stones)
    job_dir = Path(job_dir)
    stem = stem or str(meta.get('design', 'design')).replace(' ', '_')
    extra = printers.extra_formats(meta)
    if meta.get('printer') is not None:
        printers.profile(meta['printer'])  # unknown names raise before anything is written
    # never decimated here (ledger #57, #280): a deliverable keeps every facet the construction made; the steps
    # before cap their meshes at detail_metrics.DELIVER_FACES, above the designers' own files
    if len(metal_mesh.faces) > MESH['face_cap']:
        raise ValueError(f"metal mesh {len(metal_mesh.faces):,} faces over the {MESH['face_cap']:,} cap")
    # an upstream decimation can leave two sheets meeting on a bare edge (#209); on the finger hole's wall they are
    # opened. Then the mesh is cleaned as a reader will weld it (needles flipped, near-coincident corners welded),
    # so the STL reads back as the closed solid the job reports (Phase 0 step 0.4, EXPORT_INTEGRITY.md)
    given = metal_mesh
    metal_mesh, cleaning = clean_for_stl(metal_mesh, bore=meta.get('finger_hole'), bodies=meta.get('cast_bodies', 1),
                                        named=named)
    if cleaning['rods']:
        meta['pinch_rods'] = cleaning['rods']
    report = metal_report(metal_mesh, meta)
    f = shrink_factor(meta)
    cast = metal_mesh.copy()
    if f != 1.0:  # on request only, metal STL only: the 3DM, weights and spec sheet stay true size
        cast.apply_scale(f)
    stl = job_dir / stl_name(meta, stem)
    detail = detail_metrics.measure(cast, spots=CROP_SPOTS,
                                    stones=[replace(s, position=tuple(f * np.asarray(s.position, float)),
                                                    size_mm=tuple(f * x for x in s.size_mm)) for s in stones] if f != 1.0
                                    else stones)
    parts = (f'{stl.name} (cast metal, {len(cast.faces):,} faces, full production detail: no reduced copy); '
             f'{stem}.3dm (metal + gem solids + findings on layers); stones not in STL')
    if extra:
        parts += (f"; {', '.join(Path(stl.with_suffix('.' + x)).name for x in extra)} (mesh-based solid, "
                  f'<= {printers.STEP_FACES:,} faces, for JewelCAD / CNC wax)')
    previews = render_views(_preview_meshes(metal_mesh, stones, meta), job_dir / 'previews')
    # the crops are of the cast STL, at true size when no shrink is asked (the spots were measured on it)
    crops = detail_crops(cast, detail['finest'], job_dir / 'previews', rgb=preview_rgb(meta))
    out = {'stl': export_stl(cast, stl),
           '3dm': export_3dm(metal_mesh, stones, findings, meta, job_dir / f'{stem}.3dm', brep_parts, report, inlays)}
    if late is not None:
        for mesh in {id(m): m for m in (given, metal_mesh, cast)}.values():
            mesh._cache.clear(exclude={'face_normals', 'vertex_normals'})     # tables made again when asked: 1.7 GB for 4 million facets
        meta['warnings'] = [*(meta.get('warnings') or ()), *late(out['stl'], cleaning.get('placed', []))]
    if note := mould_note(metal_mesh):
        meta['mould_note'] = note
    out |= {'pdf': spec_sheet(meta, metal_mesh, stones, job_dir / f'{stem}_spec.pdf', previews, report, parts, crops),
            'previews': previews, 'detail_crops': crops}
    for x in extra:  # same scale as the metal STL
        out[x] = (printers.export_step if x == 'step' else printers.export_iges)(cast, stl.with_suffix('.' + x))
    mb = Path(out['stl']).stat().st_size / 2**20
    assert mb <= MESH['file_size_cap_mb'], f'metal STL {mb:.1f} MB over the cap'
    # the delivered file, read back: what the job reports about the metal is what the factory opens
    integ = stl_topology(out['stl'])
    why = stl_ok(integ, STL_INTEGRITY | {'bodies': meta.get('cast_bodies', 1)})  # an earring pair is two
    report['watertight'] = not why
    report['watertight_source'] = 'the written STL read back (export.stl_topology)'
    report['bodies'] = integ['bodies']
    manifest = {'meta': meta, 'ring_size': ring_sizes(meta), 'metal': report, 'scale_applied': round(f, 3),
                'stl_integrity': {**integ, 'clean': not why, 'why': why,
                                  'cleaning': {k: v for k, v in cleaning.items() if k != 'topology'}},
                'detail': detail | {'printer_ready': detail_metrics.printer_ready(detail),
                                    'designer_floor': detail_metrics.floor_check(detail)},
                'spec_notes': spec_notes(meta), 'stones': stone_table(stones),
                'stone_placements': [{'name': s.name, 'shape': s.shape, 'size_mm': list(s.dims),
                                      'position': [round(float(v), 4) for v in s.position],
                                      'direction': [round(float(v), 4) for v in s.direction],
                                      'x_axis': None if s.x_axis is None else [round(float(v), 4) for v in s.x_axis],
                                      'material': s.material, 'setting': s.setting,
                                      'cast_in_place': bool(s.extra.get('cast_in_place')),
                                      **{k: s.extra[k] for k in CARRIED if k in s.extra}} for s in stones],
                **({'casting': meta['casting']} if meta.get('casting') else {}),
                **({'inlays': inlay_table(inlays)} if inlays else {}),
                'files': {k: (Path(v).name if not isinstance(v, list) else [f'previews/{Path(p).name}' for p in v])
                          for k, v in out.items()}}
    if meta.get('printer') is not None:  # absent by default, so the default manifest is unchanged
        p = printers.profile(meta['printer'])
        manifest['printer'] = {'profile': p['name'], 'label': p['label'], 'xy_um': p['xy_um'],
                               'layer_um': p['layer_um'], 'formats': p['formats'],
                               'pixel_check': printer_check(meta, report), 'main_stl_mb': round(mb, 2),
                               'over_upload_limit': printers.needs_light(out['stl'], p['name']),
                               **({'upload': UPLOAD_NOTE} if printers.needs_light(out['stl'], p['name']) else {})}
    out['manifest'] = job_dir / f'{stem}_manifest.json'
    out['manifest'].write_text(json.dumps(manifest, indent=1, default=str))
    return out
