"""A plain band gets its light version: the scoop whose facets turn too far for the printer is made once more, smooth."""
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detail_metrics as D
import export
import final_check
from bench import checklist, versions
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
    every voxel plane. The second pass reads the field without the kink."""
    metal, how = versions.lighter_metal(band(21.0, 1.3))
    assert metal is not None and how["saved_pct"] > 6, how
    assert D.measure(metal)["turn_surface_deg"] <= D.PRINTER["turn_deg"]


def test_a_deep_scoop_refused_by_the_printer_is_not_silently_swapped_for_a_shallow_one():
    """14 inside, 8 wide, 2.4 thick: the deep scoop read 5.13 deg, the guard put the shallower 'recommended' one in its
    place (15.7 % of 39 %) and the smooth second pass never ran."""
    metal, how = versions.lighter_metal(band(14.0, 2.4, 8.0))
    assert metal is not None and how["saved_pct"] > 35, how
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


def test_a_scoop_the_printer_refuses_twice_gives_no_light_version():
    """The refusal is planted: the scoop is made once more with the smooth field, and that too must pass, or says why."""
    passes = []

    def refused(mesh, _found):
        passes.append(versions.lighten.RULES["spline_field"])
        man = versions.lighten.as_manifold(mesh)
        note = {"passed": True, "note": "the scoop failed the printer bar: metal as built",
                "rejected_printer": {"regressions": ["printer turn p95 7.7 deg > 5.0 (passed before)"]}}
        return {"lightest": versions.lighten.LightenResult("none", "18k", "lightest", man, man.volume(), man.volume(),
                                                           {}, note)}

    with patch.object(versions.lighten, "versions", lambda *a, **k: {}), \
            patch.object(versions.lighten, "printer_guard", refused):
        metal, why = versions.lighter_metal(band(17.35, 1.7))
    assert metal is None and "printer bar" in why and passes == [False, True], (why, passes)


def test_a_band_with_no_room_is_told_so_not_that_nothing_safer_was_found():
    metal, why = versions.lighter_metal(band(14.0, 1.7, 2.0))
    assert metal is None and why.startswith("nothing can come out"), why
    assert "0.6 mm" in why and "1 mm" in why, why


def test_the_mouth_of_the_scoop_leaves_no_film_of_metal_over_the_channel():
    """The channel was carried 2 voxels past the bore and then smoothed over 6, so its rounded corner stayed inside the
    band: 0.001 to 0.16 mm of gold over the channel along the mouth, which casting tears off."""
    for inner, thick, width in ((22.0, 2.4, 6.0), (19.1, 1.85, 5.0)):
        metal, how = versions.lighter_metal(band(inner, thick, width))
        assert metal is not None, how
        order = Order("ring", "18k", inner_diameter_mm=inner)
        wall = final_check.check_wall(export.clean_for_stl(metal)[0], checklist.expected(order, None))
        assert wall.status == final_check.PASS, wall.reason


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
