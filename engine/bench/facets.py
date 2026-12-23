"""Why does the sign-off say `turn p95 .. deg > 5`? Which facets, how deep are their steps, and where are they?

    from bench import facets
    print(facets.report(metal))                       # or: python engine/bench/facets.py piece.stl

The check (detail_metrics, `turn_surface_deg`) reads the angle between neighbouring facets that are wider than the printer's
0.1 mm and lie on no designed edge. `report` splits that reading: `share_over` of those pairs turn more than the bar;
`share_deep` of them also stand more than detail_metrics.CAD_CHORD_MM off the curve they replace. Only the second kind can
be seen. `places` lists the 2 mm cells that hold the most of them, so that the cause can be looked at:

  - along the edges of cells, grooves or letters: cut them as exact solids on the finished mesh, not in the clay grid;
  - all over the skin, share_deep small: thinned too hard; deliver at clay.SIMPLIFY_MM, or `even_skin.even` before the seats;
  - all over the skin, share_deep large: the skin itself is rough; iron or smooth the clay, more faces will not help.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import trimesh

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detail_metrics as D  # noqa: E402

CELL_MM = 2.0
TOOTH_DEG = 60             # edges turned further than this: saw teeth where no sharp edge was meant


def teeth(mesh: trimesh.Trimesh, over: float = TOOTH_DEG, places: int = 5) -> dict:
    """Count the saw teeth before a render does: {'count': edges turned more than `over` degrees, 'places': [(at, n)]},
    the 2 mm cells that hold the most. A designed sharp edge counts too: look at each place named."""
    sharp = mesh.face_adjacency_angles > math.radians(over)
    at = mesh.vertices[mesh.face_adjacency_edges[sharp]].mean(1)
    cells, inverse, n = np.unique(np.floor(at / CELL_MM).astype(int), axis=0, return_inverse=True, return_counts=True)
    found = [(np.median(at[inverse.reshape(-1) == c], 0).round(2).tolist(), int(n[c])) for c in np.argsort(-n)[:places]]
    return {'count': int(sharp.sum()), 'places': found}


def _graded(mesh: trimesh.Trimesh):
    """The pairs the check reads: (turn deg, extent mm, step um, midpoints)."""
    turn = mesh.face_adjacency_angles
    ends = mesh.vertices[mesh.face_adjacency_edges]
    length = np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
    extent = 2 * mesh.area_faces[mesh.face_adjacency].max(1) / np.maximum(length, 1e-12)
    on_line, _ = D.feature_band(mesh, turn)
    use = (turn > math.radians(D.FLAT_DEG)) & (turn < math.radians(D.CREASE_DEG)) & (length > 0) & ~on_line
    use &= extent > D.PRINTER['detail_edge_mm']
    return np.degrees(turn[use]), extent[use], turn[use] * extent[use] / 8 * 1000, ends[use].mean(1)


def report(mesh: trimesh.Trimesh, places: int = 5) -> dict:
    said = D.measure(mesh)
    turn, extent, step, at = _graded(mesh)
    out = {'faces': len(mesh.faces), 'turn_p95_deg': said['turn_surface_deg'], 'bar_deg': D.PRINTER['turn_deg'],
           'chord_p95_um': said['chord_um']['p95'], 'pairs': len(turn), 'share_over': 0.0, 'share_deep': 0.0, 'places': []}
    over = turn > D.PRINTER['turn_deg']
    if not over.any():
        return out
    deep = over & (step > D.CAD_CHORD_MM * 1000)
    out |= {'share_over': round(float(over.mean()), 4), 'share_deep': round(float(deep.mean()), 4),
            'over': {'extent_mm': round(float(np.median(extent[over])), 3), 'step_um': round(float(np.median(step[over])), 1)}}
    cells, inverse, count = np.unique(np.floor(at[over] / CELL_MM).astype(int), axis=0, return_inverse=True, return_counts=True)
    for c in np.argsort(-count)[:places]:
        here = np.flatnonzero(over)[inverse.reshape(-1) == c]
        out['places'].append({'at': np.median(at[here], 0).round(2).tolist(), 'pairs': int(count[c]),
                              'turn_deg': round(float(np.median(turn[here])), 1), 'step_um': round(float(np.median(step[here])), 1)})
    return out


if __name__ == '__main__':
    print(report(trimesh.load(sys.argv[1])))
