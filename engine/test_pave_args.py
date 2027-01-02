"""The two arguments clean, thick skin needs from the pave measures.  python engine/test_pave_args.py"""
import inspect
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import complex_seats
import judge  # noqa: E402
import seat_detect  # noqa: E402
import surface_pave as sp


def test_plate_under_reaches_through_thick_metal() -> None:
    block = trimesh.creation.box((10.0, 10.0, 12.0))
    seat = np.eye(4)
    seat[2, 3] = 6.0                                    # a seat on the top face, 12 mm of metal below
    st = SimpleNamespace(stone_d=1.2, meta={'seat_frames': [seat], 'hole_d': 0.5})
    assert np.isnan(complex_seats.plate_under(block, st)).all(), 'the 4 mm default finds no end of the metal'
    assert (complex_seats.plate_under(block, st, reach=20.0) > 4.0).all()


def test_a_failed_bore_search_is_not_swallowed() -> None:
    """Audit SP-11: "no bore" lets pavé anywhere, so a fault in the search must not read as it."""
    def broken(*_args, **_kwargs):
        raise RuntimeError("bore search broke")

    real, judge.find_bore = judge.find_bore, broken
    try:
        seat_detect.bore_facing(None, SimpleNamespace(P=np.zeros((10, 3)), N=np.zeros((10, 3))))
    except RuntimeError as e:
        assert "bore search" in str(e)
    else:
        raise AssertionError("a failed bore search was read as no bore")
    finally:
        judge.find_bore = real


def test_surface_pave_passes_the_lean_bar_to_the_normals() -> None:
    assert inspect.signature(sp.surface_pave).parameters['outlier_deg'].default == 15.0
    host = trimesh.creation.icosphere(subdivisions=4, radius=5.0)
    seen, real = [], sp.smooth_normals

    def spy(region, P, N, pitch, radius, outlier_deg=15.0):
        seen.append(outlier_deg)
        return real(region, P, N, pitch, radius, outlier_deg)

    sp.smooth_normals = spy
    try:
        sp.surface_pave(sp.SurfaceRegion(host, lambda p: p[:, 2] > 4.0, smooth=0.8), 1.2, skin=0.8, outlier_deg=180.0)
    finally:
        sp.smooth_normals = real
    assert seen == [180.0], seen


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
