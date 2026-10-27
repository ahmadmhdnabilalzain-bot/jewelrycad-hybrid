"""The quality gate on the engine's last delivered pieces (#294 proofs): H1, H2, H3, H6 (release phase3-jobs-v3) and
W1–W3 (release demo-web-v1, the founder's "horrible" W2). These are the mesh-path outputs from before full CAD. The
question is whether the gate would have stopped them before a customer saw them.

Each job zip gives the delivered STL, its manifest's stone placements (the stones the renders show) and the job's
own castability step. The castability report is passed in as the job hook would pass it (bar G6: the gate does not
run castability twice). Every check runs except edges (no exact-CAD intent exists for a mesh-path piece) and
provenance (the Tripo sketch is not in the zip).

    uv run python -P analysis/quality/proof.py jobs/proof/H1_job.zip [...] --out analysis/quality/proof.json
"""
import argparse
import json
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))

import trimesh  # noqa: E402

import render  # noqa: E402
from cad import quality as Q  # noqa: E402

CHECKS = ('stones', 'gauges', 'surface', 'detail')


def grade(zpath):
    key = Path(zpath).name.split('_')[0]
    with zipfile.ZipFile(zpath) as z, tempfile.TemporaryDirectory() as tmp:
        rep = json.loads(z.read('job_report.json'))
        if rep.get('status') == 'failed' or not any(n.endswith('.stl') for n in z.namelist()):
            return {'key': key, 'status': rep.get('status'), 'verdict': 'n/a',
                    'summary': f"nothing delivered: the job {rep.get('status')} ({str(rep.get('error'))[:120]})"}
        files = (rep.get('output') or {}).get('files') or {}
        stl = files.get('stl') or next(n for n in z.namelist() if n.endswith('.stl'))
        man = files.get('manifest') or next((n for n in z.namelist() if n.endswith('_manifest.json')), None)
        z.extract(stl, tmp)
        mesh = trimesh.load(Path(tmp) / stl, force='mesh')
        stones = []
        if man:
            z.extract(man, tmp)
            stones = render.stones_from_manifest(Path(tmp) / man)
    cast = next((s['report'] for s in rep.get('steps', []) if s.get('step') == 'castability'
                 and isinstance(s.get('report'), dict) and s['report'].get('checks')), None)
    order = rep.get('order') or {}
    kind = 'ring' if order.get('target_id_mm') else None
    t = time.time()
    g = Q.gate(mesh, stones, kind=kind, karat=str(order.get('karat', '18')).rstrip('k'), castability=cast,
               checks=CHECKS)
    return {'key': key, 'status': rep.get('status'), 'faces': len(mesh.faces), 'stones': len(stones),
            'castability_reused': cast is not None, 'verdict': g['verdict'], 'failing': g['failing'],
            'rejects': g['rejects'], 'summary': Q.summary(g), 'seconds': g['seconds'],
            'wall_seconds': round(time.time() - t, 1),
            'polish': {k: g['checks']['surface']['polish'].get(k) for k in ('noise_um', 'plain_frac', 'bar_um')},
            'stone_rows': [{k: r[k] for k in ('stone', 'shape', 'size_mm', 'setting', 'metal_share', 'max_gap_deg',
                                              'retained', 'problems')} for r in g['checks']['stones']['rows']]}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('zips', nargs='+')
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    out = json.loads(Path(a.out).read_text()) if Path(a.out).exists() else {}
    for z in a.zips:
        key = Path(z).name.split('_')[0]
        if key in out:
            continue
        try:
            out[key] = grade(z)
        except Exception as e:
            out[key] = {'key': key, 'error': f'{type(e).__name__}: {e}'}
        print(json.dumps({k: out[key].get(k) for k in ('key', 'verdict', 'failing', 'summary', 'seconds', 'error')}),
              flush=True)
        Path(a.out).write_text(json.dumps(out, indent=1, default=str))


if __name__ == '__main__':
    main()
