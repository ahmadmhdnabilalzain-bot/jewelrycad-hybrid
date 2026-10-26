"""Quick probe (#279): CB09's two leaves paved alone (regen.pave_leaves on the AI body with the flower's cylinder cut,
as regen's build does), for leaf settings given as petals.LEAF overrides.

    uv run python analysis/lattice_castable/probe_leaves.py <data dir> '<json list of {"name", "leaf": {...}}>'

Prints per leaf: field, stones, beads, beads per stone. Geometry only; the judgment of record is regen.py's.
"""
import json
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'analysis' / 'lattice_castable'))
import regen as RG  # noqa: E402  (sets the engine paths)
import petals as P  # noqa: E402
import seats  # noqa: E402


def main(data, variants):
    ai, frame = RG.canonical(trimesh.load(Path(data) / 'eval' / 'CB09_repaired.stl', force='mesh'))
    rd = RG.READINGS['CB09']
    r_out = frame['band_outer_mm']
    fit = P.fit_flower(np.asarray(ai.sample(400_000, return_index=False, seed=0)), r_out)
    T = P.flower_frame(fit)
    rc = RG.AI_REACH * fit['R'] + 0.4  # regen's cut radius at scale ≤ 1.1
    cut = m3d.Manifold.cylinder(fit['height'] + 14, rc, rc, 128).translate([0, 0, -1.0]).transform(T[:3, :])
    cut = cut - m3d.Manifold.cylinder(60, r_out + 0.05, r_out + 0.05, 192).translate([0, 0, -30])
    body = seats.trimesh_to_manifold(ai) - cut
    base = dict(P.LEAF)
    for v in json.loads(variants):
        P.LEAF.clear()
        P.LEAF.update(base, **v.get('leaf', {}))
        _, rep = RG.pave_leaves(body, T, rc, r_out, rd)
        rows = [{k: r.get(k) for k in ('leaf', 'area_mm2', 'length_mm', 'width_mm', 'field_mm2', 'stones', 'beads', 'sizes')} for r in rep['rows']]
        for r in rows:
            r['beads_per_stone'] = round(r['beads'] / max(1, r['stones']), 2)
        print(json.dumps({'name': v['name'], 'leaf': v.get('leaf', {}), 'rows': rows}), flush=True)
    P.LEAF.clear()
    P.LEAF.update(base)


if __name__ == '__main__':
    main(*sys.argv[1:])
