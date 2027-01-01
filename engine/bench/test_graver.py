"""bench.graver: a traced edge with a pixel's grain on it comes back as clean curves between sharp corners, near where the
photo has it; grain that was left in is measured, and a dot gets its four sides back."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree

from bench import graver

PX = 1 / 60                                       # mm of one pixel of a good photo


def stroke(n: int = 90) -> np.ndarray:
    """A graver's stroke, mm: two long curves that swell and taper, a square end and a pointed one."""
    t = np.linspace(0, 1, n)
    x, mid, half = 4 * t, .5 * np.sin(2.2 * t), .28 * np.sin(np.pi * np.clip(.25 + .75 * t, 0, 1)) + .004
    return np.vstack([np.c_[x, mid - half], np.c_[x, mid + half][::-1]])


def grained(p: np.ndarray, mm: float = .025, seed: int = 3) -> np.ndarray:
    """The edge as a tracer reads it: lumps every 0.2 to 0.4 mm, out and in."""
    q = graver.even(p, .01)
    way = np.roll(q, -1, 0) - np.roll(q, 1, 0)
    out = np.c_[way[:, 1], -way[:, 0]] / np.linalg.norm(way, axis=1, keepdims=True)
    lump = nd.gaussian_filter1d(np.random.default_rng(seed).normal(size=len(q)), 7, mode='wrap')
    return q + out * (lump / np.abs(lump).max() * mm)[:, None]


TRUE = stroke()
SEEN = grained(TRUE)
CLEAN, MOVED = graver.fair(SEEN)


def test_grain_is_measured():
    """The red case: the traced edge itself, left as it was."""
    assert np.percentile(graver.ripple(SEEN), 90) > .025, np.percentile(graver.ripple(SEEN), 90)
    assert np.percentile(graver.ripple(TRUE), 90) < .005


def test_grain_goes():
    assert np.percentile(graver.ripple(CLEAN), 90) < .008, np.percentile(graver.ripple(CLEAN), 90)


def test_edge_stays_where_the_photo_has_it():
    far = cKDTree(graver.even(TRUE, .005)).query(CLEAN)[0]
    assert np.percentile(far, 95) < graver.KEEP_MM, np.percentile(far, 95)
    off_corner = np.min([np.linalg.norm(CLEAN - c, axis=1) for c in TRUE[[0, 89, 90, 179]]], axis=0) > .2
    assert np.percentile(MOVED[off_corner], 99) < graver.KEEP_MM, MOVED[off_corner].max()


def test_corners_stay_sharp():
    for c in TRUE[[0, 179]]:
        assert np.linalg.norm(CLEAN - c, axis=1).min() < .06, c
    way = np.diff(np.vstack([CLEAN[-1:], CLEAN, CLEAN[:1]]), axis=0)
    turn = np.abs(np.angle(np.exp(1j * np.diff(np.arctan2(way[:, 1], way[:, 0])))))
    assert (turn > np.radians(50)).sum() >= 2, np.degrees(np.sort(turn)[-4:])


def test_wax_on_the_edge_is_passed():
    """A crumb 0.1 mm high on a straight edge: followed when nobody says so, gone when its place is named."""
    box = graver.even([(0, 0), (4, 0), (4, 1), (0, 1)], .01)
    crumb = box.copy()
    on = (np.abs(box[:, 0] - 2) < .25) & (box[:, 1] == 0)
    crumb[on, 1] = .1 * np.cos((box[on, 0] - 2) / .25 * np.pi / 2)
    left = lambda p: np.abs(p[(np.abs(p[:, 0] - 2) < .5) & (p[:, 1] < .5), 1]).max()
    assert left(graver.fair(crumb)[0]) > .04
    assert left(graver.fair(crumb, free=[(2, 0, .35)])[0]) < .015


def test_a_small_bowl_stays_round():
    """A letter's bowl 0.24 mm wide between two strokes (Met 453205) was cut square and nothing said so."""
    t = np.linspace(-np.pi / 2, np.pi / 2, 40)
    ground = np.c_[1 + .12 * np.cos(t), .12 * np.sin(t)]                      # open to the left, round on the right
    hook = np.vstack([[(0, -.4), (1.4, -.4), (1.4, .4), (0, .4), (0, .12)], ground[::-1], [(0, -.12)]])
    hook = np.vstack([nd.gaussian_filter1d(graver.even(hook, .01), 3, axis=0, mode='wrap')])
    off = lambda p: cKDTree(graver.even(p, .005)).query(ground)[0].max()
    square = np.array([(0, -.4), (1.4, -.4), (1.4, .4), (0, .4), (0, .12), (1.12, .12), (1.12, -.12), (0, -.12)])
    assert [round(float(m[0]), 2) for m, _ in graver.pockets(square)] == [1.12], graver.pockets(square)
    assert off(square) > .03, off(square)                                    # .12 * (1 - cos 45): what the square cut leaves out
    told = graver.fair(hook, bowls=[(1.05, 0, .2)])[0]
    assert off(told) < .02 and not graver.pockets(told), (off(told), graver.pockets(told))


def test_a_dot_gets_its_four_sides():
    square = graver.even([(0, 0), (.5, .06), (.45, .55), (-.05, .5)], .01)
    worn = np.c_[nd.gaussian_filter1d(square[:, 0], 8, mode='wrap'), nd.gaussian_filter1d(square[:, 1], 8, mode='wrap')]
    edge, off = graver.dot(worn)
    for c in ((0, 0), (.5, .06), (.45, .55), (-.05, .5)):
        assert np.linalg.norm(edge - c, axis=1).min() < .035, c
        assert np.linalg.norm(worn - c, axis=1).min() > .035, 'the case is not worn'
    t = np.linspace(0, 2 * np.pi, 80)[:-1]
    assert graver.dot(np.c_[.25 * np.cos(t), .25 * np.sin(t)] * (1.9, .7)) is None, 'a long oval is no dot of four corners'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
