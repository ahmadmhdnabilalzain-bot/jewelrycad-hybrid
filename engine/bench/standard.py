"""Where a finished piece stands among the designers' files of its kind of work: inside, below, above.

    from bench import standard
    m = standard.measure(metal, walls=True)                      # any closed mesh, mm
    report = standard.grade(m, standard.works_of(reading['elements']), photo_found=None)
    print(report.text())                                         # what is poorer than every designer file, and what to do

    python -m bench.standard piece.stl --reading reading.yaml    # or --works openwork,pave; from engine/
    python -m bench.standard piece.stl --works sculpted --photo cut.png --camera camera.json
    python -m bench.standard --write                             # the ranges of agent/STANDARD.md, from the table

The ranges are read from analysis/standard/files.csv, one row per designer file measured by `measure` above; only rows
whose status is `good` set them. It reports and stops nothing: a range is what the designers did, not a floor. Casting
floors and the house polish bar (finish_metrics.HOUSE) stay with the sign-off.

Richness is held against the photo first: `photo_found` is bench.edges.compare's share of the photo's lines that the
build has. At PHOTO_FOUND or over, a piece with less detail than the designers' is what the photo shows, not a fault.
A piece read as plain has no richness to be graded on.
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path

import castability as CA
import finish_metrics as FM
import numpy as np
import trimesh
import yaml
from scipy.spatial import cKDTree

from .know import ROOT

TABLE = ROOT / 'analysis/standard/files.csv'
PAGE = ROOT / 'agent/STANDARD.md'

SPACING_MM = 0.05          # surface samples
QUERIES = 4000             # places the detail is read at
BENT = 0.03                # 1 - |mean normal| over this within a radius: that place has detail at that size
FINE_MM, DETAIL_MM, COARSE_MM = 0.15, 0.4, 1.0
BODY_MM3 = 0.05            # smaller shells are debris, not parts
PHOTO_FOUND = 0.8          # not calibrated against readers: see agent/STANDARD.md

# metric -> (what it says, which side is poorer: 'low', 'high' or 'both', what to do about it)
METRICS = {
    'detail_fine': ('share of the surface with detail within 0.15 mm (beads, grain, cut lines)', 'low',
                    'add the fine work the photo shows: grain, beads, cut lines'),
    'detail': ('share of the surface with detail within 0.4 mm', 'low',
               'break the broad smooth faces up with the detail the photo shows'),
    'surface_per_envelope': ('metal surface per surface of its envelope (convex hull)', 'low',
                             'build the forms in depth: openings, layers, carved faces'),
    'openings_per_cm2': ('openings right through, per cm2 of metal surface', 'low',
                         'cut more openings right through, where the photo shows them'),
    'beads_per_cm2': ('beads and claw tips per cm2 of metal surface', 'low', 'set the beads closer, in full rows'),
    'bead_size_cv': ('spread of bead size (standard deviation / mean)', 'high', 'make the beads one size'),
    'relief_mm': ('relief depth within 1 mm, deepest tenth of places, mm', 'low', 'raise the relief'),
    'crispness': ('edge crispness, 1 = a knife edge', 'low', 'keep a crisp edge where one form lies over another'),
    'wall_wire_p1': ('thinnest wire (1st percentile), mm', 'low', 'thicken the thinnest wires'),
    'wall_plate_p1': ('thinnest plate (1st percentile), mm', 'low', 'thicken the thinnest walls'),
    'polish_um': ('ripple of the surface away from edges, um', 'high', 'smooth the surfaces'),
    'back_polish_um': ('the same on the hidden side (inside a ring, the plainer face of a flat piece), um', 'high',
                       'finish the inside and the back like the front'),
}
RICHNESS = frozenset({'detail_fine', 'detail', 'surface_per_envelope', 'openings_per_cm2', 'beads_per_cm2', 'relief_mm'})
FINISH = ('wall_wire_p1', 'wall_plate_p1', 'polish_um', 'back_polish_um')
WORKS = {
    'plain': ('crispness', *FINISH),
    'stones': ('crispness', *FINISH),
    'pave': ('beads_per_cm2', 'bead_size_cv', 'detail', 'crispness', *FINISH),
    'openwork': ('openings_per_cm2', 'detail', 'surface_per_envelope', 'crispness', *FINISH),
    'filigree': ('openings_per_cm2', 'detail_fine', 'detail', 'surface_per_envelope', 'crispness', *FINISH),
    'sculpted': ('detail', 'relief_mm', 'crispness', *FINISH),
}


@dataclass(frozen=True)
class Row:
    metric: str
    value: float | None
    low: float
    high: float
    low_file: str
    high_file: str
    verdict: str                    # inside | below | above | photo (less than the designers, as the photo is)
    why: str = ''

    def line(self) -> str:
        said = 'not measured' if self.value is None else f'{self.value:g}'
        return (f'{self.verdict.upper():6} {self.metric} {said} (designers {self.low:g} {self.low_file} to '
                f'{self.high:g} {self.high_file}){": " + self.why if self.why else ""}')


@dataclass(frozen=True)
class Report:
    works: tuple[str, ...]
    rows: list[Row]

    def text(self) -> str:
        out = [f'standard of the designers\' files, work: {", ".join(self.works)}']
        out += [row.line() for row in self.rows]
        return '\n'.join(out)


# ---- measuring ----------------------------------------------------------------------------------------------------

def load(path) -> trimesh.Trimesh:
    """An STL in mm (a file in cm is scaled, engine/units.py)."""
    return FM.load(path)


def _spread(P, N, tree, q, radius, rng):
    """Per place: (1 - length of the mean normal, relief depth mm) over its own side of the metal within radius."""
    bent, depth = np.zeros(len(q)), np.zeros(len(q))
    for k, i in enumerate(q):
        ids = tree.query_ball_point(P[i], radius)
        if len(ids) > 500:
            ids = rng.choice(ids, 500, replace=False)
        ids = np.asarray(ids)
        ids = ids[N[ids] @ N[i] > 0]                      # not the far side of a thin wall
        mean = N[ids].mean(0)
        length = np.linalg.norm(mean)
        bent[k] = 1 - length
        depth[k] = np.percentile(np.abs((P[ids] - P[ids].mean(0)) @ (mean / (length + 1e-12))), 90)
    return bent, depth


def _hidden_side(P, N, q, detailed) -> np.ndarray:
    """The samples nobody looks at: a ring's inside; else the plainer of the two faces across the thinnest extent."""
    ring = CA.ring_frame(P[:: max(1, len(P) // 200_000)])
    if ring is not None:
        axis, centre, r_in = ring
        o = [i for i in range(3) if i != axis]
        d = P[:, o] - centre
        r = np.linalg.norm(d, axis=1)
        inward = -(N[:, o] * d).sum(1) / np.maximum(r, 1e-9)
        inside = (r < r_in + 0.6) & (inward > 0.5)
        if inside.sum() > 200:
            return np.flatnonzero(inside)
    t = int(np.argmin(np.ptp(P, axis=0)))
    faces = [np.flatnonzero(N[:, t] > 0.5), np.flatnonzero(N[:, t] < -0.5)]
    share = []
    for face in faces:
        on = np.isin(q, face)
        share.append(float(detailed[on].mean()) if on.any() else 0.0)
    return faces[int(share[1] < share[0])]


def _ripple_um(P, N, tree, at, rng, count=1500) -> float | None:
    """Median RMS residual from a local quadric (finish_metrics' polish measure), away from edges, at these samples."""
    if len(at) == 0:
        return None
    res = []
    for i in rng.choice(at, min(count, len(at)), replace=False):
        ids = tree.query_ball_point(P[i], FM.R_NOISE)
        if len(ids) > 400:
            ids = rng.choice(ids, 400, replace=False)
        ids = np.asarray(ids)
        ids = ids[N[ids] @ N[i] > np.cos(np.radians(FM.EDGE_DEG))]
        if len(ids) < 12:
            continue
        u, v, n = FM._frames(N[ids].sum(0)[None])
        d = P[ids] - P[i]
        res.append(FM._quadric(np.stack([d @ u[0], d @ v[0], d @ n[0]], -1)[None])[1][0])
    return round(1000 * float(np.median(res)), 2) if res else None


def measure(mesh: trimesh.Trimesh, walls: bool = False, seed: int = 0) -> dict:
    """Every number of one piece (mm). walls: also castability's thickness by kind of feature (slow)."""
    prep = CA.prepare(np.asarray(mesh.triangles), scale=1.0, designer_file=True)
    if not prep['ok']:
        raise ValueError(f'standard.measure: no closed solid to measure ({prep["reason"]})')
    union = prep['solid']
    g = union.to_mesh()
    solid = trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)
    parts = [p for p in union.decompose() if p.volume() > BODY_MM3]
    cm2 = float(solid.area) / 100
    openings = int(sum(max(p.genus(), 0) for p in parts))
    finish = FM.measure(solid, parts=('surface', 'caps'), seed=seed)

    rng = np.random.default_rng(seed)
    P, N, _ = FM.samples(solid, SPACING_MM, seed=seed)
    tree = cKDTree(P)
    q = rng.choice(len(P), min(QUERIES, len(P)), replace=False)
    fine, _ = _spread(P, N, tree, q, FINE_MM, rng)
    mid, _ = _spread(P, N, tree, q, DETAIL_MM, rng)
    _, depth = _spread(P, N, tree, q, COARSE_MM, rng)

    out = {
        'grams_18k': round(union.volume() * 15.5e-3, 2),
        'closed': bool(mesh.is_watertight),
        'bodies': len(parts),
        'faces': len(mesh.faces),
        'tri_per_mm2': round(len(mesh.faces) / float(solid.area), 1),
        'area_cm2': round(cm2, 2),
        'openings': openings,
        'openings_per_cm2': round(openings / cm2, 2),
        'beads': finish['repeated_count'],
        'beads_per_cm2': round(finish['repeated_count'] / cm2, 2),
        'bead_size_cv': finish['repeated_size_cv'],
        'detail_fine': round(float((fine > BENT).mean()), 3),
        'detail': round(float((mid > BENT).mean()), 3),
        'relief_mm': round(float(np.percentile(depth, 90)), 3),
        'surface_per_envelope': round(float(solid.area / solid.convex_hull.area), 3),
        'crispness': finish['edge_crispness'],
        'polish_um': finish['surface_noise_um'],
        'back_polish_um': _ripple_um(P, N, tree, _hidden_side(P, N, q, mid > BENT), rng),
    }
    if walls:
        del prep, union, g, solid, parts, P, N, tree        # 3 GB for 4 million facets, beside the analysis
        _, field = CA.analyse(np.asarray(mesh.triangles), scale=1.0, designer_file=True)
        for k, name in enumerate(CA.CLASS_NAMES):
            here = field['cls'] == k
            if here.mean() > 0.01:
                out[f'wall_{name}_p1'], out[f'wall_{name}_p50'] = (
                    round(float(v), 2) for v in np.percentile(field['T'][here], (1, 50)))
    return out


# ---- the designers' table -----------------------------------------------------------------------------------------

def _number(text: str):
    if text in ('', None):
        return None
    try:
        return float(text)
    except ValueError:
        return text


def table(path: Path = TABLE) -> list[dict]:
    with path.open(encoding='utf-8', newline='') as f:
        rows = [{k: v if k in ('file', 'status', 'works', 'note') else _number(v) for k, v in row.items()}
                for row in csv.DictReader(f)]
    for row in rows:
        row['works'] = tuple(row['works'].split())
    return rows


def files(work: str, without: str | None = None) -> list[dict]:
    return [r for r in table() if r['status'] == 'good' and work in r['works'] and r['file'] != without]


def ranges(work: str, without: str | None = None) -> dict:
    """metric -> (low, high, the file at low, the file at high) over the good files of this work."""
    out = {}
    for metric in WORKS[work]:
        have = [(r[metric], r['file']) for r in files(work, without) if r.get(metric) is not None]
        if have:
            (low, low_file), (high, high_file) = min(have), max(have)
            out[metric] = (low, high, low_file, high_file)
    return out


# ---- grading ------------------------------------------------------------------------------------------------------

def works_of(elements) -> tuple[str, ...]:
    """The kinds of work of a reading's elements (bench.reading: name, technique, stones)."""
    found = set()
    for element in elements:
        read = element.get if isinstance(element, dict) else lambda k, d=None, e=element: getattr(e, k, d)
        name, technique = read('name', ''), read('technique', '')
        said = (name, technique)
        if any(s.startswith('pave.') or s in ('shank.pave', 'head.dome_pave') for s in said):
            found.add('pave')
        elif any(s == 'filigree' or s.startswith(('filigree.', 'gallery.filigree')) for s in said):
            found.add('filigree')
        elif any(s.startswith('openwork.') or s == 'head.none_openwork' for s in said):
            found.add('openwork')
        elif technique == 'sculpted' or any(s.startswith(('relief.', 'engraving.', 'head.figurative', 'motif.animal',
                                                          'motif.human')) for s in said):
            found.add('sculpted')
        elif read('stones', 0) or name.startswith(('head.', 'setting.')) and name != 'head.none_band':
            found.add('stones')
        else:
            found.add('plain')
    return tuple(sorted(found))


def _verdict(metric, value, low, high):
    worse = METRICS[metric][1]
    if value < low and worse != 'high':
        return 'below'
    if value > high and worse != 'low':
        return 'above'
    return 'inside'


def grade(m: dict, works, without: str | None = None, photo_found: float | None = None) -> Report:
    works = tuple(works)
    if unknown := [w for w in works if w not in WORKS]:
        raise ValueError(f'unknown work {unknown}: one of {", ".join(WORKS)}')
    if not works:
        raise ValueError('grade: no work named')
    spans: dict = {}
    for work in works:                  # a metric two works share is inside either one's range
        for metric, (low, high, low_file, high_file) in ranges(work, without).items():
            if metric in spans:
                was = spans[metric]
                if was[0] < low:
                    low, low_file = was[0], was[2]
                if was[1] > high:
                    high, high_file = was[1], was[3]
            spans[metric] = (low, high, low_file, high_file)
    photo_shows_no_more = photo_found is not None and photo_found >= PHOTO_FOUND
    rows = []
    for metric, (low, high, low_file, high_file) in spans.items():
        value = m.get(metric)
        if value is None:
            continue                    # nothing to read it on (no beads, no edge): not graded
        verdict, why = _verdict(metric, value, low, high), ''
        if verdict != 'inside':
            said, _, todo = METRICS[metric]
            why = f'{said}. Do: {todo}'
            if metric in RICHNESS:
                if photo_shows_no_more:
                    verdict = 'photo'
                    why = f'less than the designers\', but the build has {photo_found:.0%} of the photo\'s lines'
                else:
                    why += ' (no photo was compared)' if photo_found is None else \
                        f' (the build has {photo_found:.0%} of the photo\'s lines)'
        rows.append(Row(metric, value, low, high, low_file, high_file, verdict, why))
    return Report(works, rows)


def sign_off_lines(metal: trimesh.Trimesh, elements, photo_found: float | None = None) -> list[str]:
    """Notes for bench.checklist.sign_off: what is poorer than the designers' files. Never a failure."""
    report = grade(measure(metal, walls=True), works_of(elements), photo_found=photo_found)
    return [f'standard: {r.line()}' for r in report.rows if r.verdict != 'inside']


# ---- the page -----------------------------------------------------------------------------------------------------

def _lines(work: str) -> str:
    out = ['- Good files of this kind: ' + ', '.join(f['file'] for f in files(work)) + '.']
    for metric, (low, high, low_file, high_file) in ranges(work).items():
        worse = METRICS[metric][1]
        if worse == 'high':
            span = f'no more than {high:g} ({high_file}); the best is {low:g} ({low_file})'
        elif worse == 'low':
            span = f'at least {low:g} ({low_file}); the highest is {high:g} ({high_file})'
        else:
            span = f'{low:g} ({low_file}) to {high:g} ({high_file})'
        out.append(f'- `{metric}` {span}: {METRICS[metric][0]}.')
    return '\n'.join(out)


def page() -> str:
    """agent/STANDARD.md with the ranges of each kind written from the table; everything else is kept."""
    text = PAGE.read_text(encoding='utf-8')
    for work in WORKS:
        start, end = f'<!-- {work} -->', f'<!-- /{work} -->'
        before, rest = text.split(start)
        text = f'{before}{start}\n{_lines(work)}\n\n{end}{rest.split(end)[1]}'
    return text


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('stl', nargs='?')
    p.add_argument('--works', help='comma separated: ' + ', '.join(WORKS))
    p.add_argument('--reading', help='reading.yaml of the piece (bench.reading)')
    p.add_argument('--photo', help='the cut-out photo the camera was found on')
    p.add_argument('--camera', help='camera json of bench.camera, with --photo')
    p.add_argument('--json', action='store_true', help='print the measures only')
    p.add_argument('--write', action='store_true', help='write the ranges of agent/STANDARD.md from the table')
    a = p.parse_args(argv)
    if a.write:
        PAGE.write_text(page(), encoding='utf-8')
        return 0
    if not a.stl:
        p.error('give an STL, or --write')
    metal = load(a.stl)
    m = measure(metal, walls=True)
    if a.json:
        print(json.dumps(m))
        return 0
    if bool(a.works) == bool(a.reading):
        p.error('give --works or --reading')
    if bool(a.photo) != bool(a.camera):
        p.error('--photo and --camera go together')
    if not TABLE.is_file():                                             # the jeweller's sandbox hides analysis/
        print("the designers' table is not open to scripts: run again with --json for the piece's measures and compare "
              'them with the ranges in agent/STANDARD.md (`read` tool)')
        return 1
    works = a.works.split(',') if a.works else works_of(
        yaml.safe_load(Path(a.reading).read_text(encoding='utf-8'))['elements'])
    found = None
    if a.photo:
        from . import edges
        from .camera import Camera
        found = edges.compare(a.photo, Camera.load(a.camera), metal).photo_found
    report = grade(m, works, photo_found=found)
    print(report.text())
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
