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
AGGRESSION = 3       # fast_simplification's `agg`: higher reaches the count sooner with more uneven facets


def smooth(skin: trimesh.Trimesh) -> trimesh.Trimesh:
    out = skin.copy()
    trimesh.smoothing.filter_taubin(out, lamb=0.5, nu=0.53, iterations=PASSES)
    return out


def even(skin: trimesh.Trimesh, faces: int) -> trimesh.Trimesh:
    """The same closed body with about `faces` faces. Raises when the thinned skin is no longer one closed body."""
    s = smooth(skin)
    if len(s.faces) > faces:
        v, f = fast_simplification.simplify(s.vertices.astype(np.float32), s.faces, target_count=faces, agg=AGGRESSION)
        s = smooth(trimesh.Trimesh(v, f))
    return one_body(s, ['even_skin'])
