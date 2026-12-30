"""A plain band gets its light version: the scoop whose facets turn too far for the printer is meshed once more, finer."""
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detail_metrics as D
from bench import versions
from bench.checklist import Order
from bench.piece import Piece


def band(inner: float, wall: float, width: float = 3.0):
    """A real piece: the lighter metal is looked at from every side before it is taken."""
    m = trimesh.creation.annulus(inner / 2, inner / 2 + wall, width, sections=256)
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
    return Piece(m, [], Order("ring", "18k", inner_diameter_mm=inner), None, [])


def test_plain_bands_are_lightened_and_keep_the_printer_bar():
    for inner in (15.0, 17.35, 21.0):
        for wall in (1.5, 1.7, 2.2):
            metal, how = versions.lighter_metal(band(inner, wall))
            assert metal is not None and how["saved_pct"] > 8, (inner, wall, how)
            turn = D.measure(metal)["turn_surface_deg"]
            assert turn <= D.PRINTER["turn_deg"], (inner, wall, turn)


def test_the_scoop_of_a_wide_thin_band_has_a_surface_the_printer_takes():
    """21.0 inside x 1.3: the shallow channel was refused for needle facets the level set left on a field with a kink at
    every voxel plane. Judged on the first scoop, with no finer second pass to help."""
    with patch.object(versions, "FINE_MAX_AREA_MM2", 0):
        metal, how = versions.lighter_metal(band(21.0, 1.3))
    assert metal is not None and how["saved_pct"] > 6, how
    assert D.measure(metal)["turn_surface_deg"] <= D.PRINTER["turn_deg"]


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
    """The printer's refusal is planted (no plain band earns one now): under the area cap the scoop is meshed once more."""
    piece, passes = band(17.35, 1.7), []

    def refused(mesh, _found):
        passes.append(versions.lighten.RULES["level_set_frac"])
        man = versions.lighten.as_manifold(mesh)
        note = {"passed": True, "note": "the scoop failed the printer bar: metal as built",
                "rejected_printer": {"regressions": ["printer turn p95 7.7 deg > 5.0 (passed before)"]}}
        return {"lightest": versions.lighten.LightenResult("none", "18k", "lightest", man, man.volume(), man.volume(),
                                                           {}, note)}

    with patch.object(versions.lighten, "versions", lambda *a, **k: {}), \
            patch.object(versions.lighten, "printer_guard", refused):
        with patch.object(versions, "FINE_MAX_AREA_MM2", 0):
            metal, why = versions.lighter_metal(piece)
        assert metal is None and "printer bar" in why and len(passes) == 1, (why, passes)
        passes.clear()
        metal, why = versions.lighter_metal(piece)
    assert metal is None and passes == [versions.lighten.RULES["level_set_frac"], versions.FINE_CAVITY["level_set_frac"]]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
