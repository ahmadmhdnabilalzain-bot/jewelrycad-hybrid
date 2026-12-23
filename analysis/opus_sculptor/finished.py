"""The whole kada with the new heads: hollowed, clasped, hinged and signed off by the piece's own build, no limit changed.

    .venv/bin/python analysis/opus_sculptor/finished.py out/          # about 12 minutes, 7 GB; writes out/standard/ and out/sign_off.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

import whole
from bench import versions

old = whole.old


def head_walls(metal: trimesh.Trimesh, head: trimesh.Trimesh) -> list[tuple[float, float, float, float]]:
    """(share of the head's axis, least, 1st percentile, median) mm from the left head's inner skin to its chased skin. The
    first and last tenth are the cuts for the hoop and the clasp: there the cut faces are counted too, not walls."""
    lo, hi = head.bounds
    at = metal.triangles_center
    at = at[((at > lo - .1) & (at < hi + .1)).all(1)]
    far, _ = cKDTree(head.triangles_center).query(at, workers=-1)
    inner, wall = at[far > .45], far[far > .45]
    share = cKDTree(old._axis_at(np.linspace(0, 1, 400))[0]).query(inner)[1] / 400
    tenths = [(t / 10, wall[(share >= t / 10) & (share < t / 10 + .1)]) for t in range(10)]
    return [(t, w.min(), np.percentile(w, 1), np.median(w)) for t, w in tenths if len(w)]


def main(out: str) -> int:
    old.head_clay = lambda step=old.STEP: whole.head(step)             # everything else of the piece stays as it was signed
    piece = old.build(Path('view 1'))
    Path(out).mkdir(parents=True, exist_ok=True)
    piece.metal.export(Path(out) / 'metal.stl')
    print('built', piece.metal.is_watertight, round(piece.metal.volume, 1), 'mm3', flush=True)
    for row in head_walls(piece.metal, whole.head(old.STEP).mesh()):
        print('head wall at share %.1f: least %.2f, 1st percentile %.2f, median %.2f mm' % row, flush=True)
    rep = versions.standard(piece, out)
    (Path(out) / 'sign_off.json').write_text(json.dumps(rep, indent=1, default=str))
    print('castable', rep['castable'], '| grams', rep['grams'], '| failing', rep['failing'], '| notes', rep['notes'])
    return 0 if rep['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
