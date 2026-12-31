"""The lattice shank: two rails round the finger, lattice between them, a solid sizing plate at the back.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_shank.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
from scipy import ndimage
from skimage.draw import polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import castability
import repair

from bench.part_library import shank

CASES = [{'bore': 14.0, 'width': 4.0, 'rail': .8, 'thickness': 1.0, 'cell': 1.6},
         {'bore': 17.3, 'width': 7.0},
         {'bore': 23.0, 'width': 12.0, 'rail': 1.4, 'thickness': 2.0, 'cell': 3.6, 'pattern': 'flower_of_life', 'wire': .4},
         {'bore': 18.0, 'width': 8.0, 'pattern': 'hex', 'cell': 2.2, 'plate': 14.0}]


def test_the_plate_runs_out_along_the_rails():
    bore, width, rail, plate, t = 17.3, 7.0, .9, 10.0, 1.3
    man = repair.to_manifold(shank.lattice(bore, width))
    r = bore / 2 + t / 2
    a = (plate / 2 + .6) / r                                      # past the middle of the plate's end, beside a rail
    for side in (-1, 1):
        y = side * (width / 2 - rail - .25)
        box = m3d.Manifold.cube((.3, .3, .3), center=True).translate((r * np.sin(a), y, -r * np.cos(a)))
        assert (man ^ box).volume() > .9 * box.volume(), (side, (man ^ box).volume() / box.volume())


def refused(words: str, make, *args, **kw):
    try:
        make(*args, **kw)
    except ValueError as e:
        assert words in str(e), str(e)
        return
    raise AssertionError(f'accepted {args} {kw}')


def cast_and_keep_the_finger(cases):
    for kw in cases:
        metal = shank.lattice(**kw)
        assert metal.is_watertight and len(metal.split()) == 1
        rep, _ = castability.analyse(metal.triangles, kind='ring', karat=18, scale=1.0)
        assert not [k for k, v in rep['checks'].items() if v['verdict'] == 'fail'], (kw, rep['checks'])
        x, y, z = metal.vertices.T
        r = np.hypot(x, z)
        assert r.min() > kw['bore'] / 2 - .03, ('metal in the finger', r.min())
        assert abs(np.ptp(y) - kw['width']) < .25, np.ptp(y)
        assert abs(r.max() - kw['bore'] / 2 - kw.get('thickness', 1.3)) < .15, r.max()
        # solid where a sizer cuts: a section at the very back holds the whole plate
        back = metal.section(plane_origin=(0, 0, 0), plane_normal=(1, 0, 0))
        low = [p for p in back.discrete if p[:, 2].mean() < 0]
        span = np.concatenate(low)[:, 1]
        assert len(low) == 1 and np.ptp(span) > kw['width'] - .25, len(low)


def test_shanks_over_the_range_cast_and_keep_the_finger():
    cast_and_keep_the_finger(CASES[:2] + CASES[3:])          # CASES[2], the widest: test_shank_wide.py, for the CI shards


def openings(metal, r: float, px: float = .03) -> tuple[np.ndarray, np.ndarray]:
    """The shank laid flat (s from the head, v along the finger): the see-through mask and the areas of its openings."""
    x, y, z = metal.vertices.T
    flat = np.stack([np.arctan2(x, z) * r, y], 1)
    tri = flat[metal.faces]
    tri = tri[np.ptp(tri[..., 0], axis=1) < 1.0]                      # not the faces over the seam, in the plate
    lo = flat.min(0) - px
    img = np.zeros(((np.ptp(flat, axis=0) + 2 * px) / px).astype(int)[::-1] + 2, bool)
    for t in (tri - lo) / px:
        img[polygon(t[:, 1], t[:, 0], img.shape)] = True
    lab, _ = ndimage.label(~img)
    lab[np.isin(lab, np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]))] = 0
    areas = np.bincount(lab.ravel())[1:] * px ** 2
    return lab > 0, areas[areas > .05]


def test_whole_equal_cells_between_the_plate():
    for kw in (CASES[1], {'bore': 17.3, 'width': 8.0, 'cell': 2.4}, {'bore': 20.0, 'width': 6.0, 'cell': 3.0}):
        metal = shank.lattice(**kw)
        _, areas = openings(metal, kw['bore'] / 2 + kw.get('thickness', 1.3) / 2)
        full = np.median(areas[areas > .8 * areas.max()])
        whole = areas[areas > .75 * full]
        assert np.ptp(whole) < .1 * full, (kw, np.round(np.sort(areas), 2))
        half = areas[(areas <= .75 * full)]
        assert not len(half) or np.ptp(half) < .15 * full, (kw, np.round(np.sort(half), 2))


def test_rails_and_wires_have_flat_faces_and_crisp_edges():
    metal = shank.lattice(17.3, 7.0, cell=2.0)
    cut = metal.section(plane_origin=(0, 0, 0), plane_normal=(1, 0, 0))     # through both rails at the two sides
    loops = [c[np.abs(c[:, 2]) < 100] for c in cut.discrete if c[:, 2].mean() > 8]     # the head side
    rail = max(loops, key=lambda c: np.ptp(c[:, 1]))
    y, z = rail[:, 1], rail[:, 2]
    area = .5 * abs(np.dot(y, np.roll(z, 1)) - np.dot(z, np.roll(y, 1)))
    assert area > .9 * np.ptp(y) * np.ptp(z), area / (np.ptp(y) * np.ptp(z))


def test_outside_the_range_it_says_why():
    ok = {'bore': 17.3, 'width': 7.0}
    refused('14 to 23', shank.lattice, **ok | {'bore': 12.0})
    refused('4 to 14', shank.lattice, **ok | {'width': 3.0})
    refused('thickness', shank.lattice, **ok | {'thickness': .7})
    refused('rail', shank.lattice, **ok | {'rail': .5})
    refused('between the rails', shank.lattice, 17.3, 4.0, rail=1.4)
    refused('plate', shank.lattice, **ok | {'plate': 3.0})


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
