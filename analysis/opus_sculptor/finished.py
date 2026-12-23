"""The whole kada with the new heads: hollowed, clasped, hinged and signed off by the piece's own build, no limit changed.

    .venv/bin/python analysis/opus_sculptor/finished.py out/          # about 22 minutes, 7 GB; writes out/standard/, out/lightweight/
                                                                      # and the two sign-offs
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


LIGHT_HEAD = .76               # mm: the lighter head's wall; at .70 it read .48 under the trench beside the eye
HOOP, HEAD_LEFT = .85, .85     # mm: the hoop's tube was .8 and read .577 at its thinnest; the heads' least wall was .75


def main(out: str) -> int:
    old.head_clay = lambda step=old.STEP: whole.head(step)             # everything else of the piece stays as it was signed
    old.WALL, old.SKIN_LEFT = HOOP, HEAD_LEFT                          # both grow inwards: the outside does not move
    old.STANDARD = old.Walls(old.SKIN, HEAD_LEFT, HOOP)
    light = old.Walls(LIGHT_HEAD, LIGHT_HEAD, old.LIGHT.hoop)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pieces = {name: old.build(Path('view 1'), walls) for name, walls in (('standard', old.STANDARD), ('lightweight', light))}
    head = whole.head(old.STEP).mesh()
    for name, piece in pieces.items():
        piece.metal.export(out / f'{name}.stl')
        print(name, 'watertight', piece.metal.is_watertight, piece.metal.extents.round(2), 'mm', flush=True)
        for row in head_walls(piece.metal, head):
            print('head wall at share %.1f: least %.2f, 1st percentile %.2f, median %.2f mm' % row, flush=True)
    made = versions.two_versions(pieces['standard'], out, lighter=pieces['lightweight'])
    (out / 'sign_off.json').write_text(json.dumps(made, indent=1, default=str))
    for name in ('standard', 'lightweight'):
        if rep := made[name]:
            print(name, 'castable', rep['castable'], '| grams', rep['grams'], '| failing', rep['failing'], '| notes', rep['notes'])
    print('no lightweight version:' if made['lightweight_reason'] else '', made['lightweight_reason'])
    return 0 if made['standard']['castable'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
