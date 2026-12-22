"""Run: uv run python engine/test_bench_petal_field.py (petals, flowers and shingled rows laid over a relief one by one)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from bench.petal_field import BROAD, Petals  # noqa: E402

ALL = np.ones((200, 300), bool)


def test_a_petal_is_a_pointed_oval_with_a_centre_crease():
    f = Petals(ALL.shape)
    f.petal((100, 100), 0, 80, 20)
    on = f.z > 0
    wide = on.sum(0)
    assert on[100, 105:178].all() and not on[:, :100].any() and not on[:, 181:].any()
    assert 34 < wide.max() <= 41 and wide[176] < 14 and wide[104] < 14, (wide.max(), wide[176], wide[104])
    assert f.z[100, 140] < f.z[107, 140] > f.z[118, 140]                          # crease, back, edge
    assert f.tone[107, 150] > f.tone[107, 112]                                    # paler towards the point


def test_the_higher_petal_covers_whatever_the_order():
    made = []
    for order in (0, 1), (1, 0):
        f = Petals(ALL.shape)
        for k in order:
            f.petal(((100, 100), (150, 60))[k], (0, 90)[k], 80, 20, (0, .5)[k])
        made.append(f.z)
    assert np.allclose(*made)


def test_a_flower_has_its_petals_round_a_sunk_heart():
    f = Petals(ALL.shape)
    f.flower((150, 100), 50, 72 * np.arange(5))
    a = np.radians(np.arange(360))
    ring = f.z[np.round(100 + 38 * np.sin(a)).astype(int), np.round(150 + 38 * np.cos(a)).astype(int)]
    up = ring > .5
    assert f.count == 5 and (up & ~np.roll(up, 1)).sum() == 5                      # five separate petals on that circle
    assert f.z[100, 150] < .1 < .8 < ring.max() and f.tone[100, 150] < .1          # the eye lies deep and dark


def test_a_broad_flower_is_wide_near_the_ends_of_its_petals():
    wide = []
    for shape in ({}, dict(outline=BROAD)):
        f = Petals(ALL.shape)
        f.flower((100, 100), 80, [0], **shape)
        wide.append((f.z[:, 100:] > .5).sum(0)[70:].sum())
    assert wide[1] > 1.15 * wide[0], wide


def test_rows_cover_a_curl_and_stay_in_it():
    band = np.zeros(ALL.shape, bool)
    band[60:140, 20:280] = True
    f = Petals(ALL.shape)
    f.ground(band)
    f.rows([(20, 100), (150, 100), (280, 100)], band)
    assert not f.z[~band].any()
    assert (f.z[70:130, 60:260] > 0).mean() > .98                                 # no bare ground


def test_scatter_keeps_its_distance():
    f = Petals(ALL.shape)
    p = np.array(f.scatter(ALL, 25, clear=[(150, 100)], away=40))
    gap = np.hypot(*(p[:, None] - p[None]).transpose(2, 0, 1)) + 1e9 * np.eye(len(p))
    assert len(p) > 20 and gap.min() >= 25 and np.hypot(*(p - (150, 100)).T).min() >= 40


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
