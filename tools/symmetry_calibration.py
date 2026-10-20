"""Calibrate engine/symmetry.py on the designer STLs (training-data-v1 only; never the blind holdout).

Per file: repair + canonicalise (pipeline.build_ring, no resize), then
  1. the mirror score of the left/right plane (x = 0) and of the front/back plane (y = 0) for rings, PCA planes
     otherwise: the numbers the gate threshold (symmetry.THRESHOLD) is chosen from;
  2. no harm: mirror_average of the file itself → mean surface distance to the original, volume change, watertight,
     castability verdict before/after (--cast);
  3. known answer: the file with a planted Tripo-style distortion → distance to the original before and after
     mirror_average. `lopsided` (one side fatter, the head shifted sideways: antisymmetric, so averaging should
     remove it) and `bumps` (independent smooth bumps: averaging can only halve each one and copy it to the other
     side, so the mean stays and the RMS drops by about √2).

    uv run python tools/symmetry_calibration.py DIR_WITH_STLS --out analysis/symmetry/calibration.json [--cast]
    uv run python tools/symmetry_calibration.py --glb H1.glb=mirror --glb H2.glb=none --out analysis/symmetry/tripo.json

A Tripo GLB is given with the photo's symmetry reading; it is never compared with a holdout target.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'tools'))
import pipeline  # noqa: E402
import symmetry  # noqa: E402

RING_ID_MM = (13.0, 24.0)


def lopsided(mesh, plane, fat_mm=0.12, shift_mm=0.25):
    """The Tripo failure shape, antisymmetric about the plane: one side fatter and the other thinner by fat_mm (a
    smooth step across the plane), and everything above the bore shifted sideways by up to shift_mm."""
    m = mesh.copy()
    n = np.asarray(plane.normal, float)
    v = np.asarray(m.vertices, float)
    s = float(np.max(mesh.extents))
    side = np.tanh((v @ n - plane.offset) / (0.05 * s))
    up = np.clip(v[:, 2] / (0.5 * s), 0, 1)
    m.vertices = v + (fat_mm * side)[:, None] * np.asarray(mesh.vertex_normals) + (shift_mm * up)[:, None] * n
    return m


def bumps(mesh, plane, seed=0, bump_mm=0.15, k=8):
    """Independent smooth bumps (Tripo surface noise) centred away from the plane: no mirror relation between the
    two sides."""
    rng = np.random.default_rng(seed)
    m = mesh.copy()
    v = np.asarray(mesh.vertices, float)
    s = float(np.max(mesh.extents))
    off = np.flatnonzero(np.abs(v @ np.asarray(plane.normal) - plane.offset) > 0.15 * s)
    off = off if len(off) else np.arange(len(v))
    d = np.zeros(len(v))
    for _ in range(k):
        c = v[off[rng.integers(len(off))]]
        r = s * rng.uniform(0.06, 0.15)
        d += bump_mm * rng.choice([-1, 1]) * np.exp(-np.sum((v - c) ** 2, 1) / (2 * r * r))
    m.vertices = v + d[:, None] * np.asarray(mesh.vertex_normals)
    return m


def dist_stats(a, b):
    """Mean and RMS surface distance a ↔ b (mm)."""
    d = symmetry.surface_distances(a, b)
    return round(float(np.mean(d)), 4), round(float(np.sqrt(np.mean(d ** 2))), 4)


def cast_verdict(mesh):
    import castability
    rep, _ = castability.analyse(np.asarray(mesh.triangles), kind=None, scale=1.0, max_points=1_000_000)
    return rep.get('verdict')


def check(path, cast=False):
    row = {'file': path.name}
    t = time.time()
    out = pipeline.build_ring(path, None, deliver=False, castability=False)
    mesh = out['mesh']
    canon = next(s for s in out['report']['steps'] if s['step'] == 'canonicalise')['report']
    row['ring'] = bool(canon.get('source') == 'shank' and RING_ID_MM[0] <= canon.get('id_mm', 0) <= RING_ID_MM[1])
    row['extents_mm'] = np.round(mesh.extents, 2).tolist()
    planes = symmetry.detect(mesh, ring=row['ring'])
    row['planes'] = {k: p.dict() for k, p in planes}
    lr = row['planes'].get('x') if row['ring'] else row['planes'][planes[0][0]]
    row['score'] = lr['score']
    plane = dict(planes)['x'] if row['ring'] else planes[0][1]
    avg = symmetry.mirror_average(mesh, plane)
    row['self'] = {'moved_mm': round(symmetry.surface_distance(mesh, avg), 4),
                   'volume_change': round(float(avg.volume / mesh.volume - 1), 5),
                   'watertight': bool(avg.is_watertight), 'faces': len(avg.faces),
                   'harm': symmetry.harm(mesh, avg, plane)}
    if cast:
        row['self']['cast_before'] = cast_verdict(mesh)
        row['self']['cast_after'] = cast_verdict(avg)
    axis = (0, 1.0, 0) if row['ring'] else None
    row['known_answer'] = {}
    for name, bad in (('lopsided', lopsided(mesh, plane)), ('bumps', bumps(mesh, plane))):
        pb = symmetry.find_plane(bad, plane.normal, axis=axis)
        fixed = symmetry.mirror_average(bad, pb)
        (mb, rb), (ma, ra) = dist_stats(bad, mesh), dist_stats(fixed, mesh)
        row['known_answer'][name] = {'score_distorted': round(pb.score, 4), 'before_mean_mm': mb, 'before_rms_mm': rb,
                                     'after_mean_mm': ma, 'after_rms_mm': ra, 'watertight': bool(fixed.is_watertight),
                                     'match_distorted': round(pb.match, 4), 'harm': symmetry.harm(bad, fixed, pb)}
    row['seconds'] = round(time.time() - t, 1)
    return row


def check_glb(path, reading, us=7):
    """A real Tripo GLB through the job's own steps (load, repair with floor removal, canonicalise at US `us`), then the
    gate and the guard as the job runs them: the mirror match, how far averaging moves the mesh, what it would take
    away (symmetry.harm), and whether the job keeps it."""
    import job
    row = {'file': Path(path).name, 'tripo': True, 'reading': reading, 'ring': True}
    t = time.time()
    mesh, _ = job.step_repair(job.load_glb(path), True)
    mesh, canon = job.step_canonicalise(mesh, job.target_id_mm(us))
    p = symmetry.find_plane(mesh, (1.0, 0, 0), axis=(0, 1.0, 0))
    row['planes'] = {'x': p.dict()}
    row['score'] = p.score
    out, rep = symmetry.symmetrize(mesh, reading, ring=True)
    row['gate'] = rep
    if 'harm' in rep:
        row['harm'] = rep['harm']
    else:  # the gate said no before averaging: what averaging would have done, for the record
        out = symmetry.mirror_average(mesh, p)
        row['would_move_mm'] = round(symmetry.surface_distance(mesh, out), 4)
        row['harm'] = symmetry.harm(mesh, out, p)
    row['volume_change'] = row['harm']['volume_change']
    row['seconds'] = round(time.time() - t, 1)
    return row


# training STL → its decoded pair (analysis/pairs), whose photo reading is in analysis/understanding/readings_r2.json
PAIR_OF = {'Ring021.stl': 'ring021', 'ADCAD-323.stl': 'adcad323', 'Ring008A1.stl': 'ring008', 'Rg112Nf.stl': 'rg112',
           'drnGNf.stl': 'scrollband', 'a1.stl': 'pavedome', '03.stl': 'panther', '1.stl': 'sunflower',
           'dragon.stl': 'dragon', '01.stl': 'r46', 'Ring_StarkHouse_195.stl': 'stark', 'GPD-0006.stl': 'gpd0006',
           '12#10010P.stl': 'neck10010', 'GLBR-0013.stl': 'glbr0013', 'GLBR-0020.stl': 'glbr0020',
           'GLBR-0031.stl': 'glbr0031', '122.stl': 'earring122',
           'Five-Stone Bar Ring - Ready for printable - 3D Model.stl': 'fivestone',
           **{f'1 ({n}).stl': f'rg{n}' for n in (154, 158, 168, 173, 180, 188, 190, 193, 230)}}


def _norm(name):
    """File names as the workflow flattens them ('parent__1_(154).stl') and as PAIR_OF spells them ('1 (154).stl')."""
    return name.split('__')[-1].replace('_', ' ').lower()


PAIR_NORM = {_norm(k): v for k, v in PAIR_OF.items()}


def readings():
    path = ROOT / 'analysis' / 'understanding' / 'readings_r2.json'
    return {k: v.get('spec', v).get('symmetry') for k, v in json.loads(path.read_text())['readings'].items()}


def guard_ok(h, watertight=True):
    """symmetry.harm's verdict under the current limits (rows keep the raw numbers; the limits may have moved since)."""
    if 'lost_frac' not in h:
        return abs(h['volume_change']) <= symmetry.MAX_VOLUME_CHANGE
    b = h.get('bodies') or [1, 1]
    return bool(abs(h['volume_change']) <= symmetry.MAX_VOLUME_CHANGE and h['lost_frac'] <= symmetry.MAX_LOST
                and b[1] <= b[0] and watertight)


def summarise(paths):
    """Markdown table of calibration rows (designer + Tripo), joined with the photo readings. `Job` = what the job
    does: average only when the gate (reading `mirror`, match ≥ THRESHOLD) and the guard (symmetry.harm) both pass."""
    rd = readings()
    rows = {}
    for p in paths:  # a later file's row for the same STL wins (re-runs with more fields)
        for r in json.loads(Path(p).read_text()):
            rows[r['file'].split('__')[-1]] = r
    out = ['| File | Reading | Match | Surface score | Moves (mm) | Volume | Lost surface | Job | '
           'Castability before → after | Lopsided: mean before → after (mm) | Lopsided: volume, lost, guard |',
           '|---|---|---|---|---|---|---|---|---|---|---|']
    for name, r in sorted(rows.items(), key=lambda kv: (not kv[1].get('tripo'), kv[0])):
        if r.get('error'):
            out.append(f"| {name} | | | | | | | error: {r['error'][:60]} | | | |")
            continue
        reading = r.get('reading') or rd.get(PAIR_NORM.get(_norm(name), ''))
        plane = r['planes'].get('x') or max(r['planes'].values(), key=lambda q: q['match'])
        s_, k = r.get('self') or {}, (r.get('known_answer') or {}).get('lopsided', {})
        h = s_.get('harm') or r.get('harm') or {}
        vol = h.get('volume_change', s_.get('volume_change', r.get('volume_change')))
        ok = vol is not None and guard_ok({**h, 'volume_change': vol}, s_.get('watertight', True))
        gate = bool(reading) and symmetry.should_symmetrize(reading, plane['match'])
        job = 'average' if gate and ok else ('no: guard' if gate else 'no: gate')
        moved = s_.get('moved_mm', (r.get('gate') or {}).get('moved_mm', r.get('would_move_mm')))
        kh = k.get('harm') or {}
        lop = (f"{k['before_mean_mm']} → {k['after_mean_mm']}" if k else '—')
        lop_h = (f"{kh['volume_change']:+.1%}, {kh['lost_frac']:.1%}, {'ok' if guard_ok(kh, k.get('watertight', True)) else 'refused'}" if kh else '—')
        lost = f"{h['lost_frac']:.1%}" if 'lost_frac' in h else '—'
        out.append(f"| {name}{' (Tripo)' if r.get('tripo') else ''} | {reading or '—'} | {plane['match']:.3f} | "
                   f"{plane['score']:.3f} | {moved} | {vol:+.1%} | {lost} | {job} | "
                   f"{s_.get('cast_before', '—')} → {s_.get('cast_after', '—')} | {lop} | {lop_h} |")
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('dirs', nargs='*')
    ap.add_argument('--out', default=str(ROOT / 'analysis' / 'symmetry' / 'calibration.json'))
    ap.add_argument('--cast', action='store_true')
    ap.add_argument('--glb', action='append', default=[], help='NAME.glb=READING (mirror|none|polar): a Tripo mesh')
    ap.add_argument('--only', help='one file name (the workflow runs each file in its own process)')
    ap.add_argument('--list', action='store_true', help='print the file names of this shard and stop')
    ap.add_argument('--shard', type=int, default=0)
    ap.add_argument('--shards', type=int, default=1)
    ap.add_argument('--summarise', nargs='+', help='calibration JSON files → a markdown table on stdout')
    a = ap.parse_args(argv)
    if a.summarise:
        print(summarise(a.summarise))
        return
    files = sorted({p.name: p for d in a.dirs for p in Path(d).rglob('*') if p.suffix.lower() == '.stl'}.values(),
                   key=lambda p: p.name)
    files = [p for p in files[a.shard::a.shards] if a.only is None or p.name == a.only]
    if a.list:
        print('\n'.join(p.name for p in files))
        return
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = json.loads(out.read_text()) if out.exists() else []
    done = {r['file'] for r in rows}
    jobs = [(p, None) for p in files] + [(Path(g.split('=')[0]), g.split('=')[1]) for g in a.glb]
    for p, reading in jobs:
        if p.name in done:
            continue
        try:
            row = check_glb(p, reading) if reading else check(p, a.cast)
        except Exception as e:  # one bad file never stops the sweep
            row = {'file': p.name, 'error': f'{type(e).__name__}: {e}'}
        rows.append(row)
        out.write_text(json.dumps(rows, indent=1))
        print(json.dumps({k: row.get(k) for k in ('file', 'ring', 'score', 'self', 'known_answer', 'gate', 'error')}),
              flush=True)


if __name__ == '__main__':
    main()
