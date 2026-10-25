"""Self-check for complex_seats._remap_fields (#67, CB16). Offline, no Tripo credits.

The pre-hollow (lighten.open_back) keeps the visible surface but its boolean re-triangulates it; on CB16 the
pavé field's mask came back speckled with holes and surface_pave packed 0 of 141 stones. Known answer: a
paved top on a block, an open back cut from below, then every face split in four (a re-triangulation that keeps
the surface exactly, but only one child in four shares its parent's centre).
1. The remapped field covers the whole top again (area within 1 %), as one connected patch.
2. No face of the cavity, the bottom or the sides is in the field.
3. The old rule (shared centres only) would have kept about a quarter: the case this guards against.

    uv run python engine/test_remap_fields.py
"""
import sys
import time
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import complex_seats as CS  # noqa: E402
import seat_detect as SD  # noqa: E402
import seats  # noqa: E402


def main():
    t0 = time.time()
    box = trimesh.creation.box((20.0, 20.0, 6.0))
    old = trimesh.Trimesh(*trimesh.remesh.subdivide_to_size(box.vertices, box.faces, max_edge=0.8))
    top = old.face_normals[:, 2] > 0.99
    det = SD.Detection(fields=[SD.PaveField(top, float(old.area_faces[top].sum()), None, None, np.zeros((0, 3)),
                                            np.zeros(3), np.array([0, 0, 1.0]), [])], domes=[])
    cav = trimesh.creation.box((14.0, 14.0, 6.0))
    cav.apply_translation((0, 0, -3.0))  # the open back: from the bottom face up to 1.5 mm under the top
    cut = seats.trimesh_to_manifold(old) - seats.trimesh_to_manifold(cav)
    hollow = seats.manifold_to_trimesh(cut)
    new = trimesh.Trimesh(*trimesh.remesh.subdivide(hollow.vertices, hollow.faces))
    assert new.is_watertight

    out = CS._remap_fields(det, old, new)
    m = out.fields[0].face_mask
    area, want = float(new.area_faces[m].sum()), 400.0
    print(f"remapped field {area:.2f} of {want:.0f} mm², {m.sum()} of {len(new.faces)} faces")
    assert abs(area - want) / want < 0.01, area
    # 2. only the top: every face in the field faces up at z = 3
    assert np.all(new.face_normals[m, 2] > 0.99) and np.allclose(new.triangles_center[m, 2], 3.0, atol=1e-6)
    sub = new.submesh([np.flatnonzero(m)], append=True)
    assert len(sub.split(only_watertight=False)) == 1, "the field is one patch, without holes"

    # 3. the old rule
    d, j = cKDTree(old.triangles_center).query(new.triangles_center)
    legacy = (d < 0.01) & top[j]
    share = float(new.area_faces[legacy].sum()) / want
    print(f"shared centres alone: {share:.2f} of the top")
    assert share < 0.5
    print(f"test_remap_fields: OK ({time.time() - t0:.1f} s)")


if __name__ == "__main__":
    main()
