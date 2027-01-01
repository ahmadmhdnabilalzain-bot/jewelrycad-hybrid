"""Planted holds for `wax_floors.py`: PYTHONPATH=engine uv run --no-sync python handover/night/wax_floors_plants.py"""
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np

import seats
import wax_floors as W


def node(x):
    return m3d.Manifold.cube((3, 3, 0.8), True).translate((x, 0, 0))     # thinner than the floor, like a lattice's knot


def strut(long, x):
    return m3d.Manifold.cube((long, 0.5, 0.5), True).translate((x, 0, 0))


def held_all(solid) -> list[int]:
    return held(solid, 0.55, 0.65)


def held(solid, low=0.48, high=0.55) -> list[int]:
    """How the 0.5 strut's places are held."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'piece.stl'
        seats.manifold_to_trimesh(solid).export(path)
        return [r['held'] for r in W.read(path) if low < r['mm'] < high]      # the strut itself


if __name__ == '__main__':
    both = held(node(-3.4) + node(3.4) + strut(4.0, 0))
    assert both and set(both) == {2}, both
    print('ok a strut held at both ends', both)
    one = held(node(-3.4) + strut(3.0, -0.5))
    assert one and set(one) == {1}, one
    print('ok an arm held at one end', one)
    round_tip = (node(-3.4) + strut(3.0, -0.5)
                 + (m3d.Manifold.cylinder(0.5, 0.25, 0.25, 32, True).translate((1.0, 0, 0))))
    tip = held(round_tip)
    assert tip and set(tip) == {1}, tip
    print('ok an arm with a rounded end', tip)
    ball = m3d.Manifold.sphere(0.3, 24)                                  # a bent round wire from one block to another
    at = [(3 * np.cos(t), 3 * np.sin(t), 0) for t in np.linspace(0, np.pi / 2, 24)]
    bend = sum((m3d.Manifold.batch_hull([ball.translate(a), ball.translate(b)]) for a, b in zip(at, at[1:])), m3d.Manifold())
    block = m3d.Manifold.cube((1.6, 1.6, 1.6), True)
    bent = held_all(bend + block.translate(at[0]) + block.translate(at[-1]))
    assert bent and set(bent) == {2}, bent
    print('ok a bent round wire held at both ends', bent)
    tri = m3d.CrossSection([[(-0.5, -0.29), (0.5, -0.29), (0.0, 0.58)]]).extrude(1.6).rotate((90, 0, 90))
    further = held(node(-4.2) + node(4.2) + tri.translate((-2.9, 0, 0)) + tri.translate((1.3, 0, 0)) + strut(2.8, 0))
    assert further and set(further) == {2}, further                     # thin metal, no flat faces, up to the knots
    print('ok a stretch whose knots lie further along', further)
    rail = m3d.Manifold.cube((0.5, 12, 0.5), True)                     # an open frame, no metal thicker than its bars
    frame = held(rail.translate((-2.2, 0, 0)) + rail.translate((2.2, 0, 0)) + strut(4.4, 0)
                 + strut(4.9, 0).translate((0, 5.75, 0)) + strut(4.9, 0).translate((0, -5.75, 0)))
    assert frame and set(frame) == {2}, frame
    print('ok the bars of an open frame', frame)
    gap = node(-3.4) + strut(3.0, -0.5) + node(3.1).translate((-0.01, 0, 0)) - m3d.Manifold.cube((0.08, 4, 2), True).translate((1.05, 0, 0))
    slot = held(gap)                                                    # an arm ending 0.08 short of metal
    assert slot and 1 in slot and 2 not in slot, slot
    print('ok an arm with a hair of air at its tip', slot)
    none = held(strut(3.0, 0) + node(8))
    assert none and set(none) == {0}, none
    print('ok a loose rod', none)
