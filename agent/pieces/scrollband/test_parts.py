"""scrollband's parts() for the live bench: together they are the piece build() makes, and one change rebuilds one part.

    python agent/pieces/scrollband/test_parts.py
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'engine'))
from bench import live, look  # noqa: E402

STEP = 0.1                       # coarse: the same shapes, seconds instead of a minute


def module():
    return live._load(HERE / 'build.py')


def keys(m) -> dict:
    return {p.name: live.digest(p.make, p.args, p.material, p.smooth, root=HERE) for p in m.parts(None)}


def test_the_parts_together_are_the_piece():
    m = module()
    made = {p.name: p.make(*p.args[:-1], STEP) if p.name in ('wing', 'fleur') else p.make(*p.args) for p in m.parts(None)}
    assert list(made) == ['band', 'rails', 'wing', 'fleur', 'stations', 'stones']
    whole, stones = m.castings(STEP)
    assert made['stones'] == stones
    cam = m.camera_of(None)
    one = look.silhouette(cam, whole)
    together = np.any([look.silhouette(cam, live.repair_mesh(made[n])) for n in list(made)[:-1]], axis=0)
    assert (one & together).sum() / (one | together).sum() > 0.99


def test_a_change_of_the_wing_rebuilds_the_wing_alone():
    m = module()
    before = keys(m)
    points, width = m.WING['stem']
    m.WING = m.WING | {'stem': (points, [w * 1.1 for w in width])}
    after = keys(m)
    assert [n for n in before if before[n] != after[n]] == ['wing']


def test_the_band_is_the_ordered_size_with_a_comfort_fit():
    m = module()
    whole, _ = m.castings(STEP)
    centre = m.turn()[:3, :3] @ [0, 1, 0]                                   # the finger's axis
    on = trimesh.sample.sample_surface(whole, 400_000, seed=0)[0]          # the band's facets have no corner mid-width
    v = on @ centre
    r = np.linalg.norm(on - np.outer(v, centre), axis=1)
    half = np.ptp(v) / 2
    middle, edge = r[np.abs(v) < 0.1 * half].min(), r[(np.abs(v) > 0.85 * half) & (np.abs(v) < 0.95 * half)].min()
    assert abs(2 * middle - m.ORDERED) < 0.05, 2 * middle
    assert 0.3 < edge - middle < 0.55, edge - middle                        # the finger face is domed, not flat
    assert whole.volume < 640, whole.volume                                 # mm3: under 10 g of 18k


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
