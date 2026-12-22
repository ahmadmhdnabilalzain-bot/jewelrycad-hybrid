"""cad/freeform_surface.py: the fitted surface is closed once its file is read back. `uv run python engine/cad/test_freeform_surface.py`"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import trimesh

from cad import freeform_surface as SF


def _welded(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    out = mesh.copy()
    out.merge_vertices()
    return out


def test_sliver_on_an_edge_is_dropped():
    """What a pinch leaves behind: a zero-volume shell on an edge of the body. Each is closed by its indices, the
    welded file is not."""
    box = trimesh.creation.box((4, 4, 4))
    a, b = box.vertices[box.faces[0][0]], box.vertices[box.faces[0][1]]
    c = (a + b) / 2 + box.face_normals[0]
    d = (a + b + c) / 3  # in the plane of a, b, c: no volume
    sliver = trimesh.Trimesh([a, b, c, d], [[0, 2, 1], [0, 1, 3], [1, 2, 3], [2, 0, 3]], process=False)
    pinched = trimesh.util.concatenate([box, sliver])
    assert not _welded(pinched).is_watertight
    out, info = SF.sealed(pinched, "pinched")
    assert _welded(out).is_watertight, info
    assert np.isclose(out.volume, 64.0, atol=0.01), out.volume


def test_fitted_surface_welds_closed():
    body = trimesh.creation.box((6, 4, 2))
    out, info = SF.fit_surface(body, 0.4, 0.1, "box")
    assert _welded(out).is_watertight, info


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print(f"ok {name}")
