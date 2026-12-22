"""Run: uv run python -P engine/cad/test_relief.py  (offline, synthetic, about a minute)

engine/cad/relief.py (track J): the flower-of-life lattice repeats and keeps its webs; chart-space solids are one
closed manifold body on a plane, a saddle and a band (seamless round the finger); textures are deterministic,
bounded and seamless; depths outside the castable range are flagged.
"""
import os
import sys

sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]

import math  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
from scipy import ndimage as nd  # noqa: E402

from cad import relief as RL  # noqa: E402

VOX = 0.05


def grid2(a, b, res=0.02):
    u = np.arange(-a, a, res)
    v = np.arange(-b, b, res)
    return np.meshgrid(u, v, indexing="ij")


def test_lattice_repeats_and_keeps_webs():
    M = RL.FlowerOfLife()
    U, V = grid2(6, 6)
    h = M.holes(U, V) < 0
    share = h.mean()
    assert 0.18 < share < 0.32, share                      # TAKIM 6 R's plate: 0.26 open
    P = M.period
    assert abs(P - M.R * math.sqrt(3)) < 1e-9 and abs(P - 4.365) < 0.01
    # a translation by the period along u (the rotated lattice's supercell row) is the same pattern
    h2 = M.holes(U + P, V) < 0
    assert (h == h2).mean() > 0.995
    # the webs between holes: no metal neck thinner than the castable floor (EDT of the metal, x 2 = local width)
    metal = ~h
    dist = nd.distance_transform_edt(metal) * 0.02
    skel = (dist == nd.maximum_filter(dist, 5)) & metal & (dist > 0.02)
    assert np.percentile(2 * dist[skel], 2) >= RL.STROKE_MIN - 0.03, np.percentile(2 * dist[skel], 2)
    # the slit variant (a gallery's open lattice) is more open, and every petal of the lattice is a vesica R long
    assert (RL.FlowerOfLife(slit=0.2, crescent=None, triangles="all").holes(U, V) < 0).mean() > 0.05
    pet = RL.FlowerOfLife().petals(U, V) < 0
    assert 0.4 < pet.mean() < 0.75


def test_pierced_plate_is_one_closed_body():
    ch = RL.PlaneChart()
    M = RL.FlowerOfLife()
    out = lambda U, V: RL.ellipse_sdf(U, V, 5.0, 6.0)  # noqa: E731
    sol = RL.pierced_plate(ch, out, M, [-5.2, -6.2], [5.2, 6.2], thickness=0.3, voxel=VOX)
    assert sol.status().name == "NoError" and len(sol.decompose()) <= 3
    big = max(sol.decompose(), key=lambda q: q.volume())
    area = math.pi * 5 * 6
    v = big.volume()
    assert 0.55 * area * 0.3 < v < 0.95 * area * 0.3, v   # pierced: less than the full plate
    assert sol.genus() > 10                                # holes through it


def test_saddle_and_band_charts():
    ch = RL.SaddleChart(10.0, 0.013, rx=40.0)
    u, v = np.array([3.0, -5.0]), np.array([4.0, 2.0])
    n = ch.normal(u, v)
    assert np.allclose(np.linalg.norm(n, axis=1), 1)
    x = ch.xyz(u, v, np.zeros(2))
    assert np.allclose(x[:, 2], 10 + 0.013 * u * v - u * u / 80)
    b = RL.BandChart(8.66)
    p = b.xyz(np.array([0.0, 8.66 * math.pi / 2]), np.zeros(2), np.array([0.0, 1.0]))
    assert np.allclose(p[0], [0, 0, 8.66]) and np.allclose(p[1], [9.66, 0, 0], atol=1e-9)


def test_textures_bounded_deterministic_seamless():
    U, V = grid2(4, 3, 0.03)
    a = RL.pebble(U, V, 0.9, 0.22, seed=3)
    b = RL.pebble(U, V, 0.9, 0.22, seed=3)
    c = RL.pebble(U, V, 0.9, 0.22, seed=4)
    assert np.array_equal(a, b) and not np.array_equal(a, c)
    assert a.min() >= 0 and a.max() <= 0.22 + 1e-9 and a.max() > 0.18
    h = RL.hammered(U, V)
    k = RL.bark(U, V)
    assert h.max() <= 1e-9 and h.min() < -0.05 and k.max() <= 1e-9 and k.min() < -0.1
    # a band's period: u = 0 and u = period read the same height
    P = 2 * math.pi * 8.66
    v = np.linspace(-2, 2, 50)
    for kind in ("pebble", "hammered", "bark"):
        h0 = RL.texture_field(kind, np.zeros(50), v, 0.03, period=P, soft=0)
        h1 = RL.texture_field(kind, np.full(50, P), v, 0.03, period=P, soft=0)
        assert np.allclose(h0, h1, atol=1e-6), kind
    # a texture's creases are softened: its steepest slope stays finite on a fine grid (no step)
    s = RL.texture_field("hammered", U, V, 0.03)
    assert np.abs(np.diff(s, axis=0)).max() / 0.03 < 1.5


def test_decorated_band_closes_round_the_finger():
    m = RL.decorated_band(17.32, 3.0, 1.4, "pebble", 0.0, voxel=VOX)
    assert m.status().name == "NoError" and len(m.decompose()) == 1
    r0 = 17.32 / 2
    plain = 2 * math.pi * (r0 + 0.7) * 3.0 * 1.4
    assert 0.85 * plain < m.volume() < 1.15 * plain, (m.volume(), plain)
    m2 = RL.decorated_band(17.32, 3.0, 1.4, "pebble", 0.0, voxel=VOX)
    assert abs(m.volume() - m2.volume()) < 1e-6                     # deterministic


def test_decorated_plate_and_depth_rules():
    m = RL.decorated_plate(5.0, 6.0, 0.8, "hex", -0.3, voxel=VOX)
    assert m.status().name == "NoError" and len(m.decompose()) == 1
    assert RL.depth_check(0.3)["ok"] and not RL.depth_check(0.8)["ok"]
    assert RL.depth_check(0.22, "texture")["ok"] and not RL.depth_check(0.03, "texture")["ok"]
    assert abs(RL.fol_for_period(2 * math.pi * 8.66) * math.sqrt(3) * round(2 * math.pi * 8.66 / 4.365)
               - 2 * math.pi * 8.66) < 1e-9


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name, flush=True)
    print("test_relief: all passed")
