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


def grooved(left: float):
    """lighter_metal of a 1.7 mm band when the cutter hands it a groove, open to the finger, that leaves `left` mm."""
    piece = band(17.35, 1.7)
    bore = 17.35 / 2

    def cut(mesh, **kw):
        man = versions.lighten.as_manifold(mesh)
        tool = versions.lighten.m3d.Manifold.cylinder(1.0, bore + 1.7 - left, bore + 1.7 - left, 256, center=True) - \
            versions.lighten.m3d.Manifold.cylinder(2.0, bore - 0.5, bore - 0.5, 256, center=True)
        out = man - tool.rotate([90, 0, 0])
        r = versions.lighten.LightenResult("open_back", "18k", "lightest", out, man.volume(), out.volume(), {},
                                           {"passed": True})
        return {"lightest": r}

    with patch.object(versions.lighten, "versions", cut), \
            patch.object(versions.lighten, "printer_guard", lambda mesh, found: found):
        return versions.lighter_metal(piece)


def test_a_scoop_cut_too_deep_gives_no_light_version():
    metal, how = grooved(0.65)
    assert metal is not None, how
    metal, why = grooved(0.5)                                  # 0.1 mm past the 0.6 mm floor of 18k
    assert metal is None and "0.50 mm of wall over the scoop" in why, why


def test_a_piece_too_large_to_mesh_finer_says_why_it_has_no_light_version():
    with patch.object(versions, "FINE_MAX_AREA_MM2", 0):
        metal, why = versions.lighter_metal(band(17.35, 1.7))
    assert metal is None and "printer bar" in why, why


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
