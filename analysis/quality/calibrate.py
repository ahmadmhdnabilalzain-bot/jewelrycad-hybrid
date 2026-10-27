"""Calibrate the CAD quality gate (engine/cad/quality.py, track G, #294): proven designer pieces must PASS, raw Tripo
meshes must FAIL. Cached files only (0 Tripo credits); the blind holdout is never touched.

    uv run python -P analysis/quality/calibrate.py --designer DIR [--designer DIR ...] --out rows.jsonl [--jobs 2]
    uv run python -P analysis/quality/calibrate.py --tripo CB05=CB05.glb [...] --out rows.jsonl

Designer STLs (release training-data-v1) are graded as shipped, units fixed by engine/units.py. A Tripo GLB is graded
twice: `raw` (job.load_glb at the nominal size: what Tripo returns) and `repaired` (analysis/finish/prep.py:
job.step_repair + the ring frame at US 7, the mesh the job holds before any construction).

The verdict is the gate on the metal-only checks a file without a design intent can take: gauges (castability) and
surface (house_level + the plain-metal polish). stones need placements, edges an intent or the same design's designer
file, provenance the job's sketch: they are proven by engine/cad/test_quality.py. detail is reported, not graded here:
it is the export's tessellation standard (#57), set at the designer MEDIAN, so half the designer files sit under it
by construction (analysis/DETAIL_RESULTS.md §2).
"""
import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / 'engine', ROOT / 'analysis' / 'finish'):
    sys.path.insert(0, str(p))

CHECKS = ('gauges', 'surface')


CAST_POINTS = None  # --cast-points: castability's sample cap (its default 3 M needs 10-14 GB on a raw 2 M-face GLB)


def grade(m, kind=None):
    import detail_metrics as DM
    from cad import quality as Q
    cast = None
    if CAST_POINTS:
        import castability as CA
        cast, _ = CA.analyse(np.asarray(m.triangles), kind=kind, max_points=CAST_POINTS)
    rep = Q.gate(m, [], kind=kind, castability=cast, checks=CHECKS)
    g, s = rep['checks']['gauges'], rep['checks']['surface']
    row = {'verdict': rep['verdict'], 'failing': rep['failing'], 'gate_seconds': rep.get('seconds'),
           'rejects': rep.get('rejects'),
           'castability': {'verdict': g['verdict'], 'reason': g['reason'], 'failing': g['failing'],
                           'sub_floor_walls': g.get('sub_floor_walls')},
           'house_failing': [f for f in s['failing'] if 'wobble' not in f], 'polish': s['polish']}
    try:
        dm = DM.measure(m)
        fl = DM.floor_check(dm, {k: v for k, v in DM.DESIGNER.items() if k != 'faces_per_mm2'})
        row['detail'] = {'printer_ready': DM.printer_ready(dm)['pass'], 'designer_floor': not fl['worse'],
                         'under_floor': sorted(fl['worse'])}
    except Exception as e:  # detail is reported only
        row['detail'] = {'error': f'{type(e).__name__}: {e}'}
    return row


def designer_row(path):
    import importlib.util
    spec = importlib.util.spec_from_file_location('finish_calibrate', ROOT / 'analysis' / 'finish' / 'calibrate.py')
    FC = importlib.util.module_from_spec(spec)  # the finish calibration's loader: the same unit fix
    spec.loader.exec_module(FC)
    t = time.time()
    try:
        m, why = FC.load_designer(path)
        row = {'kind': 'designer', 'file': Path(path).name, 'units': why, 'faces': len(m.faces), **grade(m)}
    except Exception as e:  # one bad file must not stop the sweep
        row = {'kind': 'designer', 'file': Path(path).name, 'error': f'{type(e).__name__}: {e}'}
    row['seconds'] = round(time.time() - t, 1)
    return row


def tripo_rows(spec):
    import job as J
    import prep
    name, glb = spec.split('=', 1)
    rows = []
    for state in ('raw', 'repaired'):
        t = time.time()
        try:
            if state == 'raw':
                m, info = J.load_glb(glb), {}
            else:
                m, info = prep.prepare(glb)
            row = {'kind': 'tripo', 'file': name, 'state': state, 'faces': len(m.faces), 'prep': info,
                   'cast_points': CAST_POINTS, **grade(m)}
        except Exception as e:
            row = {'kind': 'tripo', 'file': name, 'state': state, 'error': f'{type(e).__name__}: {e}'}
        row['seconds'] = round(time.time() - t, 1)
        rows.append(row)
    return rows


def _designer(p):
    return [designer_row(p)]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--designer', action='append', default=[])
    ap.add_argument('--tripo', action='append', default=[])
    ap.add_argument('--jobs', type=int, default=1)
    ap.add_argument('--cast-points', type=int)
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    global CAST_POINTS
    CAST_POINTS = a.cast_points
    done = set()
    if Path(a.out).exists():
        for line in open(a.out):
            r = json.loads(line)
            done.add((r['kind'], r['file']))
    files = sorted((p for d in a.designer for p in Path(d).glob('*.stl')), key=lambda p: p.stat().st_size)
    work = [(_designer, str(p)) for p in files if ('designer', p.name) not in done]  # smallest first
    work += [(tripo_rows, s) for s in a.tripo if ('tripo', s.split('=', 1)[0]) not in done]
    with open(a.out, 'a') as out, ProcessPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(fn, arg) for fn, arg in work]
        for f in futs:
            for row in f.result():
                print(json.dumps({k: row.get(k) for k in ('kind', 'file', 'state', 'verdict', 'failing', 'seconds',
                                                           'error')}), flush=True)
                out.write(json.dumps(row) + '\n')
                out.flush()


if __name__ == '__main__':
    main()
