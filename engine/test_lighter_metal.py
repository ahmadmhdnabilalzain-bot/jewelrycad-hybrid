"""A plain band gets its light version: the scoop whose facets turn too far for the printer is meshed once more, finer."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detail_metrics as D
from bench import versions


def band(inner: float, wall: float):
    m = trimesh.creation.annulus(inner / 2, inner / 2 + wall, 3.0, sections=256)
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    return SimpleNamespace(metal=m, order=SimpleNamespace(bangle=False, kind="ring", karat="18k"))


def test_plain_bands_are_lightened_and_keep_the_printer_bar():
    for inner in (15.0, 17.35, 21.0):
        for wall in (1.5, 1.7, 2.2):
            metal, how = versions.lighter_metal(band(inner, wall))
            assert metal is not None and how["saved_pct"] > 8, (inner, wall, how)
            turn = D.measure(metal)["turn_surface_deg"]
            assert turn <= D.PRINTER["turn_deg"], (inner, wall, turn)


def test_a_piece_too_large_to_mesh_finer_says_why_it_has_no_light_version():
    with patch.object(versions, "FINE_MAX_AREA_MM2", 0):
        metal, why = versions.lighter_metal(band(17.35, 1.7))
    assert metal is None and "printer bar" in why, why


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
