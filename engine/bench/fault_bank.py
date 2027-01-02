"""The fault bank (ledger #108): one known fault at a time in a piece that signs off, then the whole sign-off as the
agent runs it (bench.versions.standard). Caught: the sign-off fails on a line the clean piece does not have.

    PYTHONPATH=. uv run python -P bench/fault_bank.py [--jobs 3] [--only name,name] [--out table.md]     (from engine/)

-P as tools/ci_shards.py runs things: without it engine/bench/units.py and finish.py hide engine's own.

Every fault ever found gets a row here. "Not the same piece as the photo" is the judges' and is not here. The pieces
are our own: a pendant and a plain ring made below, and the pave ring agent/pieces/rg154 (its photo is fetched once).
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
import time
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

ENGINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ENGINE), str(ENGINE / 'bench'), str(ENGINE.parent / 'tools')]

import export  # noqa: E402
import seats  # noqa: E402
from bench import checklist, versions  # noqa: E402
from bench.piece import Piece  # noqa: E402

mesh = seats.manifold_to_trimesh
man = seats.trimesh_to_manifold


def box(size, at=(0, 0, 0)) -> m3d.Manifold:
    return m3d.Manifold.cube(size, True).translate(at)


# ---- the pieces -------------------------------------------------------------------------------------------------------

def pendant() -> Piece:
    from test_quick_check import _good
    return _good()


def ring() -> Piece:
    band = trimesh.creation.annulus(8.675, 10.4, 3.0, sections=256)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    return Piece(band, [], checklist.Order('ring', inner_diameter_mm=17.35, design='bank'), None, [])


def pave_ring() -> tuple[Piece, Path]:
    import bench_exam
    folder = ENGINE.parent / 'agent' / 'pieces' / 'rg154'
    row = {r['id']: r for r in bench_exam.P.load_set(bench_exam.KNOWN)}['rg154']
    photo = bench_exam.P.fetch_file(row['photo'], bench_exam.P.DATA / 'in' / 'rg154')
    return bench_exam.load_build(folder)(photo), photo


def plain(piece: Piece) -> Piece:
    """The same piece with a big plain slab fused to it: easy surface that must not soften any verdict."""
    # the pendant's two wings are a pair, inside its ordered length: one slab to the side made it 5 mm too long and
    # tipped it 21 degrees, faults of the fixture's own
    at = {'pendant': [box([3, 4, 1.5], (x, -4, 0)) for x in (-6.35, 6.35)], 'ring': [box([4, 3, 8], (12, 0, 0))]}
    return add(piece, *at[piece.order.kind])


# ---- planting ---------------------------------------------------------------------------------------------------------

def add(piece: Piece, *bodies: m3d.Manifold) -> Piece:
    metal = man(piece.metal)
    for b in bodies:
        metal += b
    return replace(piece, metal=mesh(metal))


def cut(piece: Piece, body: m3d.Manifold) -> Piece:
    return replace(piece, metal=mesh(man(piece.metal) - body))


def ripple(piece: Piece, peak_to_trough: float) -> Piece:
    """The outer face of the plain band waved radially, 33 waves of about 2 mm."""
    band = trimesh.creation.annulus(8.675, 10.4, 3.0, sections=1320)
    v = np.array(band.vertices)
    r = np.hypot(v[:, 0], v[:, 1])
    out = r > 10
    v[out, :2] *= (1 + peak_to_trough / 2 * np.sin(33 * np.arctan2(v[out, 1], v[out, 0])) / r[out])[:, None]
    band = trimesh.Trimesh(v, band.faces)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    return replace(piece, metal=band)


def order(piece: Piece, **change) -> Piece:
    return replace(piece, order=replace(piece.order, **change))


def rough(piece: Piece) -> Piece:
    """A blemish patch: every vertex in one corner pushed about by up to 0.08 mm."""
    m = piece.metal.copy()
    m = m.subdivide_to_size(0.25)
    v = np.array(m.vertices)
    near = np.linalg.norm(v - v[v[:, 1].argmax()], axis=1) < 2.5
    # by position, not by vertex order: the same patch on the same loop whatever else the piece carries
    v[near] += .08 * np.sin(v[near] @ np.array([[91.0, 17, 43], [29, 83, 61], [71, 37, 97]]))
    return replace(piece, metal=trimesh.Trimesh(v, m.faces))


def _frame(stone) -> tuple[np.ndarray, np.ndarray]:
    z = np.asarray(stone.direction, float) / np.linalg.norm(stone.direction)
    x = np.cross(z, (0, 0, 1) if abs(z[2]) < .9 else (1, 0, 0))
    x /= np.linalg.norm(x)
    return np.c_[x, np.cross(z, x), z], np.asarray(stone.position, float)


def _at(stone, body: m3d.Manifold) -> m3d.Manifold:
    """body, built along +Z round the origin, set at the stone's girdle along its table normal."""
    rot, at = _frame(stone)
    return body.transform(np.c_[rot, at].tolist())


def middle(piece: Piece):
    """The stone nearest the middle of the stones: one with neighbours."""
    p = np.array([s.position for s in piece.stones])
    return piece.stones[int(np.linalg.norm(p - p.mean(0), axis=1).argmin())]


def rod(d: float, length: float, at: tuple) -> m3d.Manifold:
    """A round rod of diameter `d` from `at` along +x."""
    return m3d.Manifold.cylinder(length, d / 2, d / 2, 48).rotate((0, 90, 0)).translate(at)


def bored(piece: Piece, wall: float) -> Piece:
    """A boss on each side of the pendant, the right one with a blind bore 4 mm into it, leaving `wall` under its top face."""
    bore = m3d.Manifold.cylinder(6, 1, 1, 96).rotate((0, 90, 0)).translate((6, 0, .5 - wall))
    return cut(add(piece, box([5, 5, 3], (7.5, 0, 0)), box([5, 5, 3], (-7.5, 0, 0))), bore)     # twin: it hangs true


def shave_beads(piece: Piece, keep_deg: tuple) -> Piece:
    """The metal above one stone's girdle taken off round it, except in the sectors (start, end) degrees kept."""
    stone = middle(piece)
    r = stone.dims[0] / 2 + .45
    a = np.linspace(0, 360, 73)
    gone = []
    for lo, hi in zip(a, a[1:]):
        if not any(k0 <= lo < k1 for k0, k1 in keep_deg):
            t = np.radians([lo, hi + .2])
            gone.append([(0, 0), *zip(r * np.cos(t), r * np.sin(t))])
    ring_ = m3d.CrossSection(gone, m3d.FillRule.NonZero).extrude(1.2).translate((0, 0, -.02))
    return cut(piece, _at(stone, ring_))


def move_stone(piece: Piece, along: float = 0.0, aside: float = 0.0) -> Piece:
    stone = middle(piece)
    rot, at = _frame(stone)
    moved = replace(stone, position=tuple(at + along * rot[:, 2] + aside * rot[:, 0]))
    return replace(piece, stones=[moved if s is stone else s for s in piece.stones])


def no_collet(piece: Piece) -> Piece:
    stone = middle(piece)
    r = stone.dims[0] / 2
    return cut(piece, _at(stone, m3d.Manifold.cylinder(2.0, r * 1.05, r * 1.05, 64).translate((0, 0, -2.0))))


def capped(piece: Piece) -> Piece:
    stone = middle(piece)
    r = stone.dims[0] / 2
    return add(piece, _at(stone, m3d.Manifold.cylinder(.35, r + .5, r + .5, 64).translate((0, 0, .3 * r))))


def one_stone_less(piece: Piece) -> Piece:
    stone = middle(piece)
    return replace(piece, stones=[s for s in piece.stones if s is not stone])


class Written:
    """A fault in what is written, not in what is built: `name` of export is replaced while the piece signs off."""

    def __init__(self, name: str, change):
        self.name, self.change = name, change

    def __enter__(self):
        self.real = getattr(export, self.name)
        setattr(export, self.name, lambda *a, **k: self.change(self.real, *a, **k))

    def __exit__(self, *exc):
        setattr(export, self.name, self.real)


def other_3dm(real, metal_mesh, *a, **k):
    wrong = metal_mesh.copy()
    wrong.apply_scale(.9)
    return real(wrong, *a, **k)


def other_karat_sheet(real, meta, *a, **k):
    return real(meta | {'metal': 'gold_14k_yellow'}, *a, **k)


def other_weight_sheet(real, meta, mesh_, stones, path, previews, report, *a):
    wrong = report | {'weights_g': {k: round(1.4 * v, 2) for k, v in report['weights_g'].items()}}
    return real(meta, mesh_, stones, path, previews, wrong, *a)


def hair(length: float, d: float) -> m3d.Manifold:
    """A wire `d` mm thick standing off the pendant's right edge."""
    return m3d.Manifold.cylinder(length + .2, d / 2, d / 2, 48).rotate((0, 90, 0)).translate((4.8, 3, 0))


def boss(piece: Piece, *holes: m3d.Manifold) -> Piece:
    """A boss on each side of the pendant (twin: it hangs true), `holes` cut out of the right one."""
    out = add(piece, box([5, 5, 3], (7.5, 0, 0)), box([5, 5, 3], (-7.5, 0, 0)))
    for h in holes:
        out = cut(out, h)
    return out


def well(d: float, deep: float, x: float, y: float = 0.0) -> m3d.Manifold:
    """A blind round hole `d` wide and `deep` into the right boss's top face."""
    return m3d.Manifold.cylinder(deep + 1, d / 2, d / 2, 64).translate((x, y, 1.5 - deep))


def joined(piece: Piece, *more: trimesh.Trimesh) -> Piece:
    """Surfaces put into the file beside the metal, not unioned with it."""
    return replace(piece, metal=trimesh.util.concatenate([piece.metal, *more]))


def knife(piece: Piece) -> Piece:
    """A blade off the right edge that sharpens to nothing over 2 mm (17 degrees)."""
    blade = m3d.Manifold.extrude(m3d.CrossSection([[(0, -.3), (2, 0), (0, .3)]]), 3)
    return add(piece, blade.translate((4.8, 0, -1.5)))


def lump(piece: Piece) -> Piece:
    """A 5 mm ball on a neck 0.6 mm thick."""
    return add(piece, rod(.6, 1.6, (4.8, 0, 0)), m3d.Manifold.sphere(2.5, 96).translate((8.6, 0, 0)))


def hollow_band(piece: Piece, wall: float) -> Piece:
    """The ring bank's band (bore 17.35, 1.7 thick) with a cavity left `wall` over the finger."""
    tube = lambda a, b, w: (m3d.Manifold.cylinder(w, b, b, 256, True)
                            - m3d.Manifold.cylinder(w + 1, a, a, 256, True)).rotate((90, 0, 0))
    drain = m3d.Manifold.cylinder(3.0, .4, .4, 48).rotate((-90, 0, 0)).translate((0, .3, 9.45))
    return cut(piece, tube(8.675 + wall, 9.8, 2.0) + drain)


def inverted(piece: Piece) -> Piece:
    flipped = piece.metal.copy()
    flipped.invert()
    return replace(piece, metal=flipped)


def inverted_shell(piece: Piece) -> Piece:
    body = mesh(box([2, 2, 2], (7, 0, 0)))
    body.invert()
    return joined(piece, body)


def holed(piece: Piece) -> Piece:
    """The file with a patch of its faces gone."""
    m = piece.metal.copy()
    far = np.linalg.norm(m.triangles_center - m.triangles_center[m.triangles_center[:, 0].argmax()], axis=1)
    keep = np.ones(len(m.faces), bool)
    keep[np.argsort(far)[:40]] = False
    m.update_faces(keep)
    return replace(piece, metal=m)


def sheet(piece: Piece) -> Piece:
    """A surface with no thickness standing off the right edge."""
    quad = trimesh.Trimesh([[4.8, -2, 0], [7.8, -2, 0], [7.8, 2, 0], [4.8, 2, 0]], [[0, 1, 2], [0, 2, 3]])
    return joined(piece, quad)


# name: (piece, the fault planted into it, a Written fault or None)
FAULTS = {
    'wall under the floor': ('pendant', lambda p: add(p, box([8, 6, .10], (8.9, 0, 0))), None),
    **{f'hair wire {d:g} x {n:g} mm': ('pendant', lambda p, d=d, n=n: add(p, hair(n, d)), None)
       for d in (.08, .12) for n in (.5, 1.0, 3.0)},
    'wire 0.12 between two bodies': ('pendant', lambda p: add(
        p, box([1, 1, 2], (7, 0, 0)), box([1, 1, 2], (10, 0, 0)), rod(.12, 2.4, (7.3, 0, .5)),
        box([2.6, 1, 1], (5.6, 0, -.4))), None),
    'free claw tip 0.10': ('pendant', lambda p: add(p, rod(.1, 1.2, (4.8, 0, 0)),
                                                  m3d.Manifold.sphere(.05, 48).translate((6, 0, 0))), None),
    # 0.38 under a face nothing wears is over the plate floor (0.25), so it is no fault; a ring's worn wall is
    # final_check.check_wall's (test_declared_wall)
    'bore leaves a 0.15 mm wall': ('pendant', lambda p: bored(p, .15), None),
    'membrane 0.06 under a 0.5 mm well': ('pendant', lambda p: boss(p, well(.5, 2.0, 7.5),
        well(.5, .94, 7.5).rotate((180, 0, 0))), None),
    'wall 0.38 between two bores': ('pendant', lambda p: boss(p, well(1.6, 2.2, 6.51), well(1.6, 2.2, 8.49)), None),
    'wall 0.38 over a bore on a pendant': ('pendant', lambda p: bored(p, .38), None),
    'ring wall 0.38 over the finger': ('ring', lambda p: hollow_band(p, .38), None),
    # ten kinds of fault a caster would send back
    'closed hollow': ('pendant', lambda p: boss(p, m3d.Manifold.sphere(1.0, 64).translate((7.5, 0, 0))), None),
    'knife edge': ('pendant', knife, None),
    'pinhole into a hollow': ('pendant', lambda p: boss(
        p, m3d.Manifold.sphere(1.0, 64).translate((7.5, 0, 0)), well(.2, 1.0, 7.5)), None),
    'trapped investment (0.3 well 2.4 deep)': ('pendant', lambda p: boss(p, well(.3, 2.4, 7.5)), None),
    'blind hole 2.6 x as deep as wide': ('pendant', lambda p: boss(p, well(.96, 2.5, 7.5)), None),
    'touching parts (at one corner)': ('pendant', lambda p: add(boss(p), box([1, 1, 1], (10.5, 3, 2))), None),
    'parts 0.02 apart': ('pendant', lambda p: add(p, box([2, 2, 1], (6.02, 3, 0))), None),
    'inverted normals (whole file)': ('pendant', inverted, None),
    'inverted normals (one part)': ('pendant', inverted_shell, None),
    'feather edge 1.2 long': ('pendant', lambda p: add(boss(p), m3d.Manifold.hull_points(np.array(
        [(x, y, z) for y in (-.6, .6) for x, z in ((9.9, -.22), (9.9, 0.0), (11.5, 0.0))]))), None),
    'heavy lump behind a thin neck': ('pendant', lump, None),
    'hole in the surface': ('pendant', holed, None),
    'sheet with no thickness': ('pendant', sheet, None),
    # OPEN, owner 06 (cad freeform): the sign-off passes these
    **{f'open: ripple {a:g} mm on a plain band': ('ring', lambda p, a=a: ripple(p, a), None) for a in (.05, .1, .2)},
    'sealed cavity': ('pendant', lambda p: cut(p, m3d.Manifold.sphere(.6, 48).translate((0, -3, 1.5))), None),
    'self-overlap (two shells)': ('pendant', lambda p: replace(p, metal=trimesh.util.concatenate(
        [p.metal, mesh(box([3, 3, 3], (4.5, 3, 0)))])), None),
    'stray body': ('pendant', lambda p: add(p, box([1, 1, 1], (9, 4, 0))), None),
    'coarse facets': ('pendant', lambda p: add(p, m3d.Manifold.sphere(4, 24).translate((0, -3, 0))), None),
    'blemish patch': ('pendant', rough, None),
    'missing length': ('pendant', lambda p: order(p, length_mm=None), None),
    'wrong pendant size': ('pendant', lambda p: order(p, length_mm=40), None),
    'word ordered and absent': ('pendant', lambda p: order(p, ordered_text='ANNA'), None),
    'seal ordered and absent': ('pendant', lambda p: order(p, ordered_text='ANNA', seal=True), None),
    'wrong ring size': ('ring', lambda p: order(p, inner_diameter_mm=16.0), None),
    'no ring size ordered': ('ring', lambda p: order(p, inner_diameter_mm=None), None),
    '3DM another body than STL': ('ring', lambda p: p, ('export_3dm', other_3dm)),
    'wrong carat on the sheet': ('ring', lambda p: p, ('spec_sheet', other_karat_sheet)),
    'wrong weight on the sheet': ('ring', lambda p: p, ('spec_sheet', other_weight_sheet)),
    'beads on one side only': ('pave', lambda p: shave_beads(p, ((0, 180),)), None),
    'stone held by two beads': ('pave', lambda p: shave_beads(p, ((20, 70), (200, 250))), None),
    'no bead at a stone': ('pave', lambda p: shave_beads(p, ()), None),
    'collet missing under a stone': ('pave', no_collet, None),
    'stone 0.4 mm too deep': ('pave', lambda p: move_stone(p, along=-.4), None),
    'stone out of its seat': ('pave', lambda p: move_stone(p, aside=.5), None),
    'metal closed over a stone': ('pave', capped, None),
    'one stone missing': ('pave', one_stone_less, None),
}

# "same metal, easier number": these again on the piece with the plain slab ('pendant+'); every complaint must remain
for _name in ('wall under the floor', 'sealed cavity', 'self-overlap (two shells)', 'stray body', 'coarse facets',
              'blemish patch'):
    FAULTS[f'{_name} + plain area'] = ('pendant+', FAULTS[_name][1], None)


def complaints(lines: list[str]) -> set[str]:
    """Each complaint without its numbers and places, so two pieces' verdicts can be compared."""
    return {re.sub(r'[\d.\-]+', '#', part.split(' at ')[0].strip()) for line in lines for part in line.split('; ')}


PIECES: dict = {}       # filled before the workers fork: name -> (piece, photo)


def signed(piece: Piece, photo, written) -> list[str]:
    """The failing lines of the whole sign-off; an error that stops it is one line (it signs nothing)."""
    with tempfile.TemporaryDirectory() as d:
        try:
            if written:
                with Written(*written):
                    return versions.standard(piece, d, photo)['failing']
            return versions.standard(piece, d, photo)['failing']
        except Exception as e:  # noqa: BLE001 - the sign-off stopping loudly is an answer: it is reported by name
            return [f'sign-off stopped: {type(e).__name__}: {e}']


def run(job: str) -> tuple[str, list[str], float]:
    """job: a fault's name, or 'clean <piece>'."""
    started = time.time()
    if job.startswith('clean '):
        piece, photo = PIECES[job[6:]]
        return job, signed(piece, photo, None), time.time() - started
    key, plant, written = FAULTS[job]
    piece, photo = PIECES[key]
    try:
        planted = plant(piece)
    except Exception as e:  # noqa: BLE001 - a fault that could not be planted is no row: said, not counted as caught
        return job, [f'not planted: {type(e).__name__}: {e}'], 0.0
    return job, signed(planted, photo, written), time.time() - started


def stale() -> list[str]:
    import bench_exam
    old = {'castable': True, 'failing': [], 'grams': 1.0, 'size_mm': [1, 1, 1], 'rules': 'old'}
    return bench_exam.mismatches(old, old | {'rules': checklist.rules_version()})


def table(results: dict[str, tuple[list[str], float]]) -> str:
    out = ['| Fault | Piece | Caught | By | s |', '|---|---|---|---|---|']
    for name, (key, _, _) in FAULTS.items():
        if name not in results:
            continue
        failing, seconds = results[name]
        clean = {f.split(':')[0] for f in results[f'clean {key}'][0]}
        new = [f for f in failing if f.split(':')[0] not in clean]
        if failing and failing[0].startswith('not planted'):
            caught, by = 'not tried', failing[0]
        else:
            # a sign-off that crashed signs nothing, but it did not find the fault: not a yes
            caught = 'stopped' if any(f.startswith('sign-off stopped') for f in new) else 'yes' if new else 'NO'
            by = '; '.join(new if caught == 'stopped' else sorted({f.split(':')[0] for f in new}))
        small = name.removesuffix(' + plain area')
        if small != name and small in results and caught == 'yes':
            was = {f.split(':')[0] for f in results['clean pendant'][0]}
            lost = complaints([f for f in results[small][0] if f.split(':')[0] not in was]) - complaints(new)
            if lost:
                caught, by = 'NO', f'softer than without the plain area: lost {sorted(lost)}'
        out.append(f"| {name} | {key} | {caught} | {by.replace('|', '/')[:200]} | {seconds:.0f} |")
    found = stale()
    out.append(f"| stale sign-off | any | {'yes' if found else 'NO'} | bench_exam: outdated | 0 |")
    dirty = [f'{k[6:]}: {"; ".join(v[0])[:200]}' for k, v in results.items() if k.startswith('clean ') and v[0]]
    out += ['', f"Clean pieces that fail on their own (their rows count only new lines): {dirty or 'none'}"]
    crashed = [f'{n}: {x}' for n, (f, _) in results.items() for x in f if x.startswith('sign-off stopped')]
    out += ['', f'Crashes (the order stops, but not by a check; "stopped" above): {crashed or "none"}']
    return '\n'.join(out) + '\n'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--jobs', type=int, default=3)
    ap.add_argument('--only', default='')
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    names = [n for n in (a.only.split(',') if a.only else FAULTS)]
    if unknown := [n for n in names if n not in FAULTS]:
        raise SystemExit(f'--only: no such fault: {unknown}')
    names += [n.removesuffix(' + plain area') for n in names if n.removesuffix(' + plain area') not in names]
    keys = sorted({FAULTS[n][0] for n in names} | ({'pendant'} if any(FAULTS[n][0] == 'pendant+' for n in names) else set()))
    build = {'pendant': pendant, 'ring': ring, 'pendant+': lambda: plain(pendant())}
    for key in keys:
        PIECES[key] = pave_ring() if key == 'pave' else (build[key](), None)
    results = {}
    # an executor's workers may start processes of their own (the sign-off runs analyses beside each other); a Pool's may not
    with ProcessPoolExecutor(a.jobs, mp_context=get_context('fork')) as pool:
        for done in as_completed([pool.submit(run, job) for job in [f'clean {k}' for k in keys] + names]):
            name, failing, seconds = done.result()
            results[name] = (failing, seconds)
            print(f'{name}: {len(failing)} failing, {seconds:.0f} s', flush=True)
    text = table(results)
    print(text)
    if a.out:
        a.out.write_text(text, encoding='utf-8')
    return 1 if '| NO |' in text else 0


if __name__ == '__main__':
    sys.exit(main())
