"""Recommended and lightest weight versions (engine/lighten.py `versions`, castability-gated, karat floors) of a
regenerated piece's delivered STL, per karat (issue #223: CB09's lightest-version weight).

    uv run python analysis/lattice_castable/weights.py <piece>_regen.stl <out.json> [piece_type] [karat ...]

The STL is the one the lattice-regen workflow uploads to release `lattice-regen` (0 Tripo credits)."""

import json
import sys
import time
from pathlib import Path

import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'engine'))
import lighten as L  # noqa: E402
import weight as W  # noqa: E402


def main(stl, out, piece_type='ring.cluster', karats=('18k',)):
    mesh = trimesh.load(stl, force='mesh')
    rows = []
    for karat in karats:
        t0 = time.time()
        res = L.versions(mesh, karat, category='ring', piece_type=piece_type)
        row = {'stl': Path(stl).name, 'karat': karat, 'piece_type': piece_type}
        for v, r in res.items():
            c = r.checks.get('castability') or {}
            row[v] = {'strategy': r.strategy, 'grams': round(W.weight_g(r.volume_mm3, karat), 2),
                      'grams_in': round(W.weight_g(r.volume_in_mm3, karat), 2), 'saved_pct': round(100 * r.saved_frac, 1),
                      'castability': c.get('verdict') if isinstance(c, dict) else c,
                      'passed': r.checks.get('passed'), 'note': r.checks.get('note') or r.checks.get('reason')}
        row['seconds'] = round(time.time() - t0, 1)
        rows.append(row)
        print(json.dumps(row), flush=True)
    Path(out).write_text(json.dumps(rows, indent=1) + '\n')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'ring.cluster', tuple(sys.argv[4:]) or ('18k',))
