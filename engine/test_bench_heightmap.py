"""Run: uv run python engine/test_bench_heightmap.py (a relief from height maps: bellies, scales read off a photo, an even
wall over a hollow back, enamel tiles that fill their cell; measured on the finished solids)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import seats  # noqa: E402
from bench import heightmap as H  # noqa: E402
from bench.finish import fill_problems  # noqa: E402
from bench.wires import one_body  # noqa: E402

PX = 20.0
YY, XX = np.mgrid[0:240, 0:240].astype(float)
FRAME = H.Frame(PX, (120, 120))
R = np.hypot(XX - 120, YY - 120) / PX                                         # mm from the middle


def test_a_strip_becomes_a_half_round_on_its_seam():
    strip = np.zeros((200, 100), bool)
    strip[1:-1, 30:71] = True                                                 # 41 px wide: half width 1.05 mm
    z = H.belly(strip, np.full(strip.shape, 1.5), 1.0, PX)
    assert abs(z[100, 50] - (1.5 + 21 / PX)) < .03, z[100, 50]
    assert z[100, 30] < 1.5 + .4 and (z[~strip] == 0).all()
    assert abs(H.belly(strip, np.full(strip.shape, 1.5), .5, PX)[100, 50] - (1.5 + 10.5 / PX)) < .03
    try:
        H.belly(np.ones((9, 9), bool), np.zeros((9, 9)), 1, PX)
    except ValueError:
        return
    raise AssertionError('a region that runs over the map was accepted')


def test_every_pale_scale_of_a_photo_is_one_form_and_dark_ground_is_none():
    at = [(60, 60), (60, 100), (100, 60), (100, 100), (140, 80)]
    light = np.full((200, 200), 90.)
    yy, xx = np.indices(light.shape)
    for x, y in at:
        light += 100 * np.exp(-(((xx - x) / 11) ** 2 + ((yy - y) / 16) ** 2) ** 2)
    light[128:, :] = 15
    leaf, cell = H.scales(light, np.pad(np.ones((180, 180), bool), 10), width_px=20)
    peaks = [leaf[y, x] for x, y in at]
    assert min(peaks) > .4 and len({cell[y, x] for x, y in at}) == len(at), peaks
    assert leaf[80, 60] < .5 * min(peaks), (leaf[80, 60], peaks)               # the dark line between two stays a valley
    assert leaf[150:].max() == 0
    heart, _ = H.scales(light, np.pad(np.ones((180, 180), bool), 10), hearts=[(80, 80)], width_px=20)
    assert heart[60, 53] > leaf[60, 53]


def dome(hollow=True):
    front = 1.2 + 2.2 * np.sqrt(np.clip(1 - (R / 5) ** 2, 0, 1))
    back = np.maximum(H.under(front, .8, PX), 0) * np.clip((4.1 - R) / .3, 0, 1) if hollow else np.zeros(R.shape)
    return front, back


def test_the_wall_over_a_hollow_back_is_even_on_slopes_too():
    front, back = dome()
    metal = one_body(H.solid(5 - R, front, back, FRAME, step=.08), ['dome'])
    size = np.ptp(metal.bounds, 0)
    assert np.allclose(size, (10, 10, 3.4), atol=.12), size
    inside = [p for p in metal.sample(4000) if np.hypot(p[0], p[1]) < 3.4 and p[2] < front[120, 120] - .85 and p[2] > .3]
    skin = np.stack([(XX - 120) / PX, (120 - YY) / PX, front], -1)[R < 4.9]
    from scipy.spatial import cKDTree
    wall = cKDTree(skin).query([p for p in inside])[0]
    assert len(wall) > 300 and .70 < np.percentile(wall, 3) and np.percentile(wall, 97) < .92, np.percentile(wall, [3, 97])
    thin = H.under(front, np.where(XX < 120, 1.2, .6), PX)
    assert front[120, 90] - thin[120, 90] > front[120, 150] - thin[120, 150] + .4  # a wall that changes over the piece


def test_tiles_fill_their_cell_side_by_side():
    front, back = dome(hollow=False)
    cell = .3 * np.clip((4 - R) / .3, 0, 1)
    metal = H.solid(5 - R, front - cell, back, FRAME, step=.08)
    kind = np.where(XX < 118 + 6 * np.sin(YY / 5), 0, 1)
    kind[118:122, 118:122] = 0
    made = H.tiles(kind, front, front - cell + .03, FRAME, step=.1)
    assert set(made) == {0, 1} and all(m.is_watertight and m.volume > 0 for m in made.values())
    bodies = [seats.trimesh_to_manifold(m) for m in made.values()]
    assert (bodies[0] ^ bodies[1]).volume() < 1e-3
    assert not fill_problems(metal, [('enamel_blue', made[0]), ('enamel_white', made[1])])
    assert abs(sum(m.volume for m in made.values()) - np.clip(cell - .03, 0, None).sum() / PX ** 2) < 1.0


def test_the_same_scales_on_a_photo_of_any_size():
    from scipy.ndimage import zoom
    at = [(60, 60), (60, 100), (100, 60), (100, 100), (140, 80)]
    light = np.full((200, 200), 90.)
    yy, xx = np.indices(light.shape)
    for x, y in at:
        light += 100 * np.exp(-(((xx - x) / 11) ** 2 + ((yy - y) / 16) ** 2) ** 2)
    light[128:, :] = 15
    where = np.pad(np.ones((180, 180), bool), 10)
    for k in (2, 3):
        leaf, cell = H.scales(zoom(light, k, order=1), zoom(where.astype(float), k, order=0) > .5, width_px=20 * k)
        found = len(np.unique(cell[leaf > .4]))
        assert found == len(at), (k, found)


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'):
            f()
            print('ok', name)
