"""Fake stones on a raw Tripo ring (#294): the gate's stone check on the stones engine/cad/fit.py finds on the sketch.

Tripo melts stones into metal. If the mesh path delivered the sketch with those stones dropped into it, the stones
would sit in no real seat. Each ring goes through the job's own steps (job.load_glb → step_repair →
step_canonicalise at US 7, as tools/design_intent_run.py). cad.fit then finds the stones and their sizes (the
reading's stone groups give the expected count, shape and setting). quality.stone_checks grades them against the
sketch's metal, with the reading's total count as the intent (missing seats). Cached GLBs only, 0 Tripo credits.

    uv run python -P analysis/quality/tripo_stones.py CB05=data/tripo/CB05.glb [...] --out rows.jsonl
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))

import design_spec as D  # noqa: E402
import job  # noqa: E402
import seats  # noqa: E402
from cad import fit as F  # noqa: E402
from cad import quality as Q  # noqa: E402
from cad.types import SETTINGS, Ref, StonePlacement  # noqa: E402

READINGS = ROOT / 'analysis' / 'bench_complex' / 'readings.json'


def placements(f, spec):
    out = []
    groups = spec.stones or []
    for s in f.stones:
        g = groups[s.group] if s.group is not None and s.group < len(groups) else None
        setting = g.setting if g is not None and g.setting in SETTINGS else 'pave'
        out.append(StonePlacement(s.shape, s.size_mm, s.position, s.direction, setting, s.x_axis))
    return out


def run(key, glb, us=7.0):
    spec = D.from_dict(json.loads(READINGS.read_text())['readings'][key]['design_spec'])
    id_mm = 11.63 + 0.8128 * us
    t = time.time()
    m = job.load_glb(glb)
    m, _ = job.step_repair(m, None)
    m, rep_c = job.step_canonicalise(m, id_mm, spec)
    bore = (rep_c or {}).get('id_after_scale_mm') or id_mm
    f = F.fit(Ref(spec=spec, mesh=m, photo=None, id_mm=float(bore)))
    st = placements(f, spec)
    expected = sum(int(g.count) for g in spec.stones or [])
    rep = Q.stone_checks(seats.trimesh_to_manifold(m), st, expected=expected)
    why = {}
    for r in rep['rows']:
        for p in r['problems']:
            k = p.split(':')[0]
            why[k] = why.get(k, 0) + 1
    return {'key': key, 'expected': expected, 'fitted': len(st), 'pass': rep['pass'],
            'stones_failing': sum(1 for r in rep['rows'] if r['problems']), 'reasons': why,
            'missing': [p for p in rep['problems'] if p.startswith('missing')],
            'metal_share_median': (sorted(r['metal_share'] or 0 for r in rep['rows'])[len(rep['rows']) // 2]
                                   if rep['rows'] else None),
            'rows': rep['rows'], 'seconds': round(time.time() - t, 1)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('pairs', nargs='+')
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    with open(a.out, 'a') as out:
        for p in a.pairs:
            key, glb = p.split('=', 1)
            try:
                row = run(key, glb)
            except Exception as e:
                row = {'key': key, 'error': f'{type(e).__name__}: {e}'}
            print(json.dumps({k: v for k, v in row.items() if k != 'rows'}), flush=True)
            out.write(json.dumps(row) + '\n')
            out.flush()


if __name__ == '__main__':
    main()
