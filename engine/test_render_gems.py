"""Run: uv run python engine/test_render_gems.py (offline: the facets of the render stones, the seat each one sits in)."""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_gems as G
from cad import heads as H
from export import CUTS

SIZES = {"round": (6.5, 6.5), "oval": (8, 6), "pear": (9, 6), "marquise": (10, 5), "cushion": (7, 6), "princess": (5.5, 5.5),
         "radiant": (7, 5.5), "heart": (6, 6), "emerald": (8, 6), "asscher": (6, 6), "baguette": (4, 2), "triangle": (4, 3),
         "lozenge": (7.6, 4.88)}
# facets besides the girdle: 33 on a brilliant's crown and 24 on its pavilion. A princess or radiant has straight sides,
# where the upper halves lie in the bezel (crown 17), and on each side three pairs of V's plus one facet per corner (28)
FACETS = {**dict.fromkeys(("round", "oval", "pear", "marquise", "cushion"), 57), "princess": 45, "radiant": 45}


def facet_planes(m: trimesh.Trimesh) -> np.ndarray:
    """The distinct planes of a solid, girdle left out."""
    offset = np.sum(m.face_normals * m.triangles_center, axis=1)
    planes = np.unique(np.round(np.c_[m.face_normals, offset / m.extents[1]], 3), axis=0)
    return planes[np.abs(planes[:, 2]) > 0.02]


stones = {shape: G.cut_mesh(shape, *size) for shape, size in SIZES.items()}
for shape, m in stones.items():
    L, W = SIZES[shape]
    table, crown, girdle, pav = (k * W for k in G.proportions(shape))
    assert m.is_watertight and m.is_volume, shape
    assert np.isclose(m.bounds[1, 2], girdle / 2 + crown), shape
    assert np.isclose(m.extents[1], W, rtol=1e-3), (shape, m.extents)
    assert np.isclose(m.extents[0], L, rtol=2e-3), (shape, m.extents)
    assert G.cone_excess(np.asarray(m.vertices), G.outline(shape, L, W), girdle, pav) < 1e-4, shape
    depth = (-girdle / 2 - m.bounds[0, 2]) / pav
    assert 0.85 <= depth <= 1.001, f"{shape}: the pavilion is {depth:.3f} of its nominal depth"

# RENDER-10/11: every facet is one flat plane of its own (the old round had bezels folded by 13.65 deg, coplanar with
# their upper halves; the old oval, pear, marquise, cushion and radiant were step cuts)
for shape, n in FACETS.items():
    found = len(facet_planes(stones[shape]))
    assert found == n, f"{shape}: {found} facets, not {n}"
P = facet_planes(stones["round"])
tilt = np.degrees(np.arccos(np.clip(P[:, 2], -1, 1)))
count = lambda deg: int(np.sum(np.abs(tilt - deg) < 0.4))
assert count(0) == 1 and count(34.3) == 8 and count(180 - 40.75) == 8, np.round(np.sort(tilt), 1)
assert np.sum((tilt > 1) & (tilt < 30)) == 8 and np.sum((tilt > 36) & (tilt < 60)) == 16, "8 stars, 16 upper halves"
assert np.sum((tilt > 90) & (tilt < 180 - 41.2)) == 16, "16 lower halves, steeper than the mains"
turn = lambda sel: np.sort(np.degrees(np.arctan2(P[sel, 1], P[sel, 0])) % 45)
assert np.allclose(turn(np.abs(tilt - 34.3) < 0.4), turn(np.abs(tilt - 139.25) < 0.4), atol=0.2), "mains under bezels"

# the seat the kernel really cuts (cad.heads.gem_solid) holds the stone: nothing of the pavilion or girdle in the metal.
# The crown's kites stand proud of the kernel's straight crown cone, as on a real stone; claws and beads hide that much
CROWN_PROUD = 0.03  # x width
for shape in H.SHAPES:
    if shape not in SIZES or shape == "baguette":
        continue
    L, W = SIZES[shape]
    cut = H.gem_solid(shape, L, W, grow=H.HEAD_RULES["fit"], pav_grow=0.0).to_mesh()
    seat = trimesh.Trimesh(cut.vert_properties[:, :3], cut.tri_verts)
    half_girdle = CUTS[shape][2] * W / 2
    P = stones[shape].vertices + [0, 0, half_girdle]
    out = -trimesh.proximity.signed_distance(seat, P)
    crown = P[:, 2] > 2 * half_girdle + 1e-6
    assert out[~crown].max() < 0.01, f"{shape}: the render stone stands {out[~crown].max():.3f} mm in the metal"
    assert out[crown].max() < CROWN_PROUD * W, f"{shape}: crown {out[crown].max():.3f} mm proud of the kernel's"

try:  # no such cut (a hexagon was the sample until the renderer learned to draw one, cad/test_new_cuts)
    G.cut_mesh("octagon", 4, 4)
except ValueError as e:
    assert "octagon" in str(e)
else:
    raise AssertionError("an unknown cut must be an error, never a round")
print("render gem tests passed")
