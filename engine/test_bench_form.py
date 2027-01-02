"""Run: uv run python engine/test_bench_form.py (bench.form: a carved form as numbers, melee of mixed sizes packed on it,
and the grains that hold the melee)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from bench import form as F  # noqa: E402


def ball(n=4000, r=5.0, seed=1):
    v = np.random.default_rng(seed).normal(size=(n, 3))
    return r * v / np.linalg.norm(v, axis=1, keepdims=True)


def dome():
    """The front of a ball of R 6: places, normals, places on a fine net."""
    n = ball(40000, 1.0)
    n = n[n[:, 2] > .5]
    return 6 * n, n


def test_a_form_is_the_clay_in_a_few_numbers():
    p = ball() * [1, 1.2, .8]
    form = F.Form.fit(p, (0, 0, 0), 8)
    assert len(form.coefficients) < 100
    assert np.abs(form.distance(p)).max() < .05
    assert form.distance(p * 1.1).min() > 0 > form.distance(p * .9).max()
    q = np.array([[1.0, 2, 3], [-1.0, 2, 3]])
    assert np.ptp(form.distance(q)) < 1e-9                            # mirrored


def test_a_ridge_and_a_groove_have_the_asked_height_and_stop_at_their_width():
    away = np.array([0, .25, .5, 2.0])
    up, down = F.raised(np.zeros(4), away, .3, .5), F.carved(np.zeros(4), away, .3, .5)
    assert np.isclose(up[0], -.3) and np.isclose(down[0], .3)
    assert (up[2:] == 0).all() and (down[2:] == 0).all() and -.3 < up[1] < 0


def test_join_and_cut_keep_both_bodies_and_round_the_corner():
    a, b = np.array([-1.0, 3, .1]), np.array([3.0, -1, .1])
    assert np.allclose(F.join(a, b)[:2], [-1, -1]) and F.join(a, b, .5)[2] < 0
    assert np.allclose(F.cut(a, b)[:2], [-1, 3]) and F.cut(a, b, .5)[2] > .1


def test_melee_is_packed_tight_without_touching_and_mirrored():
    p, _ = dome()
    seen = ((0.0, 0.0, 6.0), 1.8)
    laid = F.pack(p, np.full(len(p), 9.0), (1.5, 1.2, .9), [seen], gap=.12)
    at, d = np.array([q for q, _ in laid]), np.array([s for _, s in laid])
    assert np.allclose(at[0], seen[0]) and d[0] == 1.8
    apart = np.linalg.norm(at[:, None] - at[None], axis=2) - (d[:, None] + d[None]) / 2 + 99 * np.eye(len(at))
    assert apart.min() > .10
    assert np.linalg.norm(at[:, None] * [-1, 1, 1] - at[None], axis=2).min(1).max() < 1e-6
    covered = (np.pi / 4 * d ** 2).sum() / (2 * np.pi * 36 * .5)
    assert covered > .55                                              # setters reach 0.6 to 0.8 of the skin


def test_melee_stays_off_a_border():
    p, _ = dome()
    room = 2 * np.abs(p[:, 1] - 1.0)
    laid = F.pack(p, room, (1.5, .9), gap=.12)
    assert min(abs(q[1] - 1.0) - s / 2 for q, s in laid) > -1e-9


def test_every_stone_of_a_mixed_pave_is_held_all_round_and_no_grain_covers_a_stone():
    p, _ = dome()
    laid = F.pack(p, np.full(len(p), 9.0), (1.5, 1.2, .9), [((0.0, 0.0, 6.0), 1.8)], gap=.12)
    at, d = np.array([q for q, _ in laid]), np.array([s for _, s in laid])
    grain = .42
    spots, up, arc = F.grains(at, at / 6, d, grain)
    assert arc.max() <= 150 and np.mean(arc <= 126) > .9
    assert len(spots) < 4 * len(at)                                   # shared between neighbours
    over = d[None] / 2 + grain / 2 - np.linalg.norm(spots[:, None] - at[None], axis=2)
    assert over.max() < .12
    assert np.allclose(np.linalg.norm(up, axis=1), 1)
    close = np.linalg.norm(spots[:, None] - spots[None], axis=2) + 9 * np.eye(len(spots))
    assert close.min() > grain * .9


def test_a_stone_walled_in_by_its_neighbours_is_reported_not_hidden():
    """Six stones touching a seventh leave no room for a grain between them: its open arc says so."""
    a = np.radians(np.arange(0, 360, 60))
    at = np.vstack([[0, 0, 0], np.column_stack([1.5 * np.cos(a), 1.5 * np.sin(a), 0 * a])])
    arc = F.grains(at, np.tile([0, 0, 1.0], (7, 1)), np.full(7, 1.5), 1.2)[2]
    assert arc[0] == 360


def test_bare_skin_is_filled_with_grains_that_neither_cover_a_stone_nor_leave_a_crevice():
    p, n = dome()
    laid = F.pack(p, np.full(len(p), 9.0), (1.5, 1.2), gap=.12)
    at, d = np.array([q for q, _ in laid]), np.array([s for _, s in laid])
    held = F.grains(at, at / 6, d, .42)[0]
    sets = F.fillers(p, n, at, d, held, .42)
    spots = np.vstack([q for q, _, _ in sets])
    size = np.concatenate([np.full(len(q), w) for q, _, w in sets])
    assert len(spots) > 20
    over = d[None] / 2 + size[:, None] / 2 - np.linalg.norm(spots[:, None] - at[None], axis=2)
    assert over.max() < .021
    every, width = np.vstack([held, spots]), np.concatenate([np.full(len(held), .42), size])
    apart = np.linalg.norm(spots[:, None] - every[None], axis=2) / ((size[:, None] + width[None]) / 2)
    apart[np.arange(len(spots)), len(held) + np.arange(len(spots))] = 9
    assert apart.min() > .89                                          # two grains never swallow each other


def test_a_one_sided_cloud_is_refused_in_mm():
    g = np.random.default_rng(0).normal(size=(8000, 3))
    p = 5 * g / np.linalg.norm(g, axis=1)[:, None]
    p[:, 0] = np.where(p[:, 0] > 0, 1.4 * p[:, 0], p[:, 0])      # one side 2 mm longer
    try:
        F.Form.fit(p, (0, 0, 0))
    except ValueError as e:
        assert 'mm' in str(e) and 'mirror' in str(e), e
    else:
        raise AssertionError('a one-sided cloud was taken for a mirrored form')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(f'{name}: ok', flush=True)
