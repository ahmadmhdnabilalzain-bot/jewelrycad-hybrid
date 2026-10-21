"""Calibrate engine/finish_surface.py (#197): the designer STLs of training-data-v1 must score house level, raw Tripo
GLBs must fail. Never touches the blind holdout.

    uv run python analysis/finish/calibrate.py --designer DIR [--shard i --shards n] --out rows.jsonl
    uv run python analysis/finish/calibrate.py --tripo CB05=CB05.glb [...] --out rows.jsonl

Designer files are measured as shipped (units fixed by engine/units.py: 7 files are in cm). A Tripo GLB is measured
in the job's state before finishing (analysis/finish/prep.py: nominal size, repaired, ring frame at US 7), the mesh
finish.apply receives. Symmetry is not measured here: the designer and raw Tripo symmetry numbers are in
analysis/symmetry/calibration.json and tripo.json (same symmetry.find_plane), and report.py reads them.
One row per file: noise, edges and repeated-element metrics (finish_surface).
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
sys.path.insert(0, str(ROOT / 'analysis' / 'finish'))
import numpy as np  # noqa: E402
import trimesh  # noqa: E402

import finish_surface as FM  # noqa: E402


def load_designer(path):
    import units
    from castability import read_triangles
    tris = read_triangles(str(path))
    k, why = units.detect(tris)
    m = trimesh.Trimesh(np.asarray(tris).reshape(-1, 3) * k, np.arange(len(tris) * 3).reshape(-1, 3), process=True)
    return m, why


def measure(m):
    return {'noise': FM.curvature_noise(m), 'edges': FM.edge_crispness(m), 'repeated': FM.repeated_elements(m)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--designer')
    ap.add_argument('--tripo', action='append', default=[])
    ap.add_argument('--shard', type=int, default=0)
    ap.add_argument('--shards', type=int, default=1)
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    out = open(a.out, 'a')
    if a.designer:
        files = sorted(Path(a.designer).glob('*.stl'))[a.shard::a.shards]
        for p in files:
            t = time.time()
            try:
                m, why = load_designer(p)
                row = {'kind': 'designer', 'file': p.name, 'units': why, 'faces': len(m.faces), **measure(m)}
            except Exception as e:  # one bad file must not stop the sweep
                row = {'kind': 'designer', 'file': p.name, 'error': f'{type(e).__name__}: {e}'}
            row['seconds'] = round(time.time() - t, 1)
            print(json.dumps(row), flush=True)
            out.write(json.dumps(row) + '\n')
            out.flush()
    for spec in a.tripo[a.shard::a.shards]:
        import prep
        name, glb = spec.split('=', 1)
        t = time.time()
        try:
            m, info = prep.prepare(glb)
            row = {'kind': 'tripo', 'file': name, 'prep': info, 'faces': len(m.faces), **measure(m)}
        except Exception as e:
            row = {'kind': 'tripo', 'file': name, 'error': f'{type(e).__name__}: {e}'}
        row['seconds'] = round(time.time() - t, 1)
        print(json.dumps(row), flush=True)
        out.write(json.dumps(row) + '\n')
        out.flush()


if __name__ == '__main__':
    main()
