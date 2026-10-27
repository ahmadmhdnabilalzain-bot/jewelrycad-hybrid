"""castability.analyse with closed=False vs closed=True: time and report equality (#312).

    uv run python analysis/finish_job/cast_closed.py <mesh.stl | mesh.npz with V, F> ...

finish.castability passes closed=True only for a watertight mesh, so only the watertight rows apply.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import castability as C  # noqa: E402


def strip(o):
    """The report without its timings."""
    if isinstance(o, dict):
        return {k: strip(v) for k, v in o.items() if k not in ('seconds', 'prepare_s')}
    if isinstance(o, list):
        return [strip(v) for v in o]
    return o


def run(name, m):
    tris = np.asarray(m.triangles, np.float64)
    out = {'mesh': name, 'faces': len(m.faces), 'watertight': bool(m.is_watertight)}
    reps = {}
    for closed in (False, True):
        t = time.time()
        reps[closed], _ = C.analyse(tris, kind='ring', scale=1.0, closed=closed)
        out[f's_closed_{closed}'] = round(time.time() - t, 1)
        out[f'verdict_{closed}'] = reps[closed]['verdict']
    out['identical'] = strip(reps[False]) == strip(reps[True])
    print(json.dumps(out), flush=True)


if __name__ == '__main__':
    for p in sys.argv[1:]:
        if p.endswith('.npz'):
            z = np.load(p)
            m = trimesh.Trimesh(z['V'], z['F'], process=False)
        else:
            m = trimesh.load(p, process=True)
        run(Path(p).name, m)
