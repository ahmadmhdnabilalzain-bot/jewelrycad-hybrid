"""bench.rail: any section at any angle round the finger, smooth between them, the finger hole exact.
Run: cd engine/bench && PYTHONPATH=.. python -P test_rail.py"""
import os
import re
import tempfile
from pathlib import Path

import numpy as np

from bench import rail

PAGE = Path(__file__).resolve().parents[2] / 'agent' / 'skills' / 'free_shank.md'
ID = 18.1


def parts(metal):
    """Per vertex: angle round the finger (deg, 0 at the head +Z, towards +X), height over the finger hole, y."""
    x, y, z = np.asarray(metal.vertices).T
    return np.degrees(np.arctan2(x, z)) % 360, np.hypot(x, z) - ID / 2, y


def at(metal, deg):
    """(width, thickness, centre along the finger) of the section cut at deg."""
    angle, h, y = parts(metal)
    here = np.abs((angle - deg + 180) % 360 - 180) < 0.01
    assert here.sum() > 100, here.sum()
    return np.ptp(y[here]), np.ptp(h[here]), (y[here].max() + y[here].min()) / 2


def mixed():
    return {0: rail.section('knife', 6.0, 3.0, shift=1.0), 90: rail.section('flat', 4.0, 2.0),
            180: rail.section('d', 2.4, 1.5), 250: rail.section('comfort', 3.0, 1.8, shift=-0.8)}


def raises(make, *words):
    try:
        make()
    except rail.RailError as error:
        for word in words:
            assert word in str(error), f'expected "{word}" in "{error}"'
        return
    raise AssertionError(f'not refused: {words}')


def test_the_finger_hole_is_exact_all_the_way_round():
    metal = rail.ring(ID, mixed())
    angle, h, _ = parts(metal)
    assert h.min() > -1e-6, h.min()                                       # nothing inside the finger
    for deg in range(0, 360, 5):                                          # and it touches the size everywhere
        here = np.abs((angle - deg + 180) % 360 - 180) < 0.01
        assert h[here].min() < 1e-6, (deg, h[here].min())
    assert metal.is_watertight and len(metal.split()) == 1 and metal.volume > 0


def test_each_section_is_where_it_was_asked():
    metal = rail.ring(ID, mixed())
    for deg, width, thickness, shift in ((0, 6.0, 3.0, 1.0), (90, 4.0, 2.0, 0.0), (180, 2.4, 1.5, 0.0), (250, 3.0, 1.8, -0.8)):
        w, t, y = at(metal, deg)
        assert abs(w - width) < 0.05 and abs(t - thickness) < 0.05 and abs(y - shift) < 0.05, (deg, w, t, y)


def test_between_sections_it_is_smooth_and_never_outside_them():
    metal = rail.ring(ID, mixed())
    for deg in range(2, 90, 4):                                           # from the knife at the head to the flat band
        w, t, _ = at(metal, deg)
        assert 4.0 - 0.05 < w < 6.0 + 0.05 and 2.0 - 0.05 < t < 3.0 + 0.05, (deg, w, t)
    widths = [at(metal, d / 2)[0] for d in range(720)]
    assert np.abs(np.diff(widths, 2)).max() < 0.01, np.abs(np.diff(widths, 2)).max()     # no kink in the outline


def test_the_same_every_run_and_one_section_is_a_plain_band():
    one, two = rail.ring(ID, mixed()), rail.ring(ID, mixed())
    assert np.array_equal(one.vertices, two.vertices)
    band = rail.ring(ID, {0: rail.section('flat', 3.0, 1.6)})
    for deg in (0, 123, 300):
        w, t, y = at(band, deg)
        assert abs(w - 3.0) < 0.01 and abs(t - 1.6) < 0.01 and abs(y) < 1e-6


def test_a_section_drawn_by_hand():
    drawn = [(-2, 0), (2, 0), (2.2, 1.0), (.8, 1.8), (0, 1.2), (-.8, 1.8), (-2.2, 1.0)]     # (along the finger, up)
    metal = rail.ring(ID, {0: drawn, 180: rail.section('d', 2.0, 1.3)})
    w, t, _ = at(metal, 0)
    assert abs(w - 4.4) < 0.05 and abs(t - 1.8) < 0.02, (w, t)
    angle, h, y = parts(metal)
    middle = (angle < 0.01) & (np.abs(y) < 0.03) & (h > 0.1)
    assert abs(h[middle].max() - 1.2) < 0.05                               # the groove is there


def test_what_cannot_be_cast_or_worn_is_refused():
    band = rail.section('flat', 3.0, 1.6)
    raises(lambda: rail.ring(ID, {0: band, 90: rail.section('flat', 3.0, 0.7)}), 'thick', 'at 90')
    raises(lambda: rail.ring(ID, {0: band, 90: rail.section('flat', 0.8, 1.6)}), 'wide', 'at 90')
    raises(lambda: rail.ring(ID, {0: [(-2, -.3), (2, 0), (0, 2)]}), 'finger', 'at 0')
    raises(lambda: rail.ring(ID, {0: [(-2, .5), (2, .5), (0, 2)]}), 'finger', 'at 0')
    raises(lambda: rail.ring(ID, {0: [(-2, 0), (2, 2), (2, 0), (-2, 2)]}), 'crosses', 'at 0')
    raises(lambda: rail.ring(30.0, {0: band}), '30', '15.7')
    raises(lambda: rail.ring(ID, {0: band, 360: band}), 'twice')
    raises(lambda: rail.ring(ID, {}), 'section')
    raises(lambda: rail.ring(ID, {0: rail.section('flat', 2.0, 1.6, shift=6.0),
                                  30: rail.section('flat', 2.0, 1.6, shift=-6.0)}), 'slant', 'between 0 and 30')


def test_proven_from_us_5_to_13_and_to_the_widest_and_thickest():
    for bore in (15.7, 22.2):
        for width, thickness in ((1.0, 1.0), (15.0, 6.0)):
            metal = rail.ring(bore, {0: rail.section('d', width, thickness), 180: rail.section('flat', 1.0, 1.0)})
            assert metal.is_watertight and len(metal.split()) == 1
            assert abs(np.hypot(metal.vertices[:, 0], metal.vertices[:, 2]).min() - bore / 2) < 1e-6


def test_the_page_example_runs():
    blocks = re.findall(r'```python\n(.*?)```', PAGE.read_text(), re.DOTALL)
    assert blocks
    with tempfile.TemporaryDirectory() as folder:
        here = os.getcwd()
        os.chdir(folder)
        try:
            for block in blocks:
                exec(compile(block, str(PAGE), 'exec'), {})  # noqa: S102 (our own page)
        finally:
            os.chdir(here)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
