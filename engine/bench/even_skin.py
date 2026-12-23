"""A distance field's skin made lighter without losing the printer's detail bar.

    metal = even(wires.solid(chart, curves, step=.06), faces=860_000)

`wires.solid` leaves millions of faces with the grid's own small steps in them. manifold3d's simplify thins them into long
narrow facets that fail cad.quality's detail check (edge and turn). Taubin smoothing (which keeps the volume) before and
after an even quadric decimation keeps the facets short and level. Run it on the field's skin, BEFORE exact seats, bores
and beads are cut or added: those must not be smoothed.
"""
from __future__ import annotations

import fast_simplification
import numpy as np
import trimesh

from .wires import one_body

PASSES = 10          # Taubin passes each time (measured on CB10: 10 + 10 passes the turn bar, one pass of 10 does not)
FOLD_DEG = 170       # no casting has so sharp an edge: a turn past this is a facet folded over its neighbour
ROUNDS = 8           # of putting folded corners back, one ring wider each time
AGGRESSION = 3       # fast_simplification's `agg`: higher reaches the count sooner with more uneven facets


def smooth(skin: trimesh.Trimesh) -> trimesh.Trimesh:
    out = skin.copy()
    trimesh.smoothing.filter_taubin(out, lamb=0.5, nu=0.53, iterations=PASSES)
    return out


def folds(skin: trimesh.Trimesh) -> np.ndarray:
    """Edges (vertex pairs) where the skin turns back on itself: the two facets lie on each other."""
    return skin.face_adjacency_edges[skin.face_adjacency_angles > np.radians(FOLD_DEG)]


def _unfold(smoothed: trimesh.Trimesh, before: trimesh.Trimesh) -> trimesh.Trimesh:
    """Smoothing slides the corners of long flat facets past each other. Where it folds the skin, the corners go back."""
    out, back = smoothed.copy(), np.zeros(len(smoothed.vertices), bool)
    for _ in range(ROUNDS):
        bad = folds(out)
        if not len(bad):
            return out
        back[bad.ravel()] = True
        back[out.faces[back[out.faces].any(1)].ravel()] = True             # and one ring round them, so that no step is left
        v = out.vertices.copy()
        v[back] = before.vertices[back]
        out = trimesh.Trimesh(v, out.faces, process=False)
    raise ValueError(f'{len(folds(out))} folded edges left on the skin')


def even(skin: trimesh.Trimesh, faces: int) -> trimesh.Trimesh:
    """The same closed body with about `faces` faces. Raises when the thinned skin is no longer one closed body."""
    s = smooth(skin)
    if len(s.faces) > faces:
        v, f = fast_simplification.simplify(s.vertices.astype(np.float32), s.faces, target_count=faces, agg=AGGRESSION)
        s = _unfold(smooth(thin := trimesh.Trimesh(v, f)), thin)
    return one_body(s, ['even_skin'])
