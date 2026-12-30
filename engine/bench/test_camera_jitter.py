"""The clicked fit of test_camera.test_hole_not_cut_out, with the camera shifted by under a pixel: the same ring must be
read the same way. Twelve shifts, one process each. Run from engine/:

    PYTHONPATH=. python -P bench/test_camera_jitter.py
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

os.environ.setdefault('OMP_NUM_THREADS', '1')            # one fit a core, before numpy is loaded

import numpy as np  # noqa: E402
from scipy import ndimage as ndi  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, look  # noqa: E402
from bench import test_camera as T  # noqa: E402

SHIFTS = 12
SHIFT_PX = .5                    # the camera's middle moves this far at most each way
SPREAD_DEG = .5                  # most that the finger axis' or the head's error may differ between two shifts


def read(seed: int) -> dict:
    """The errors of the clicked fit on the ring drawn with shift number `seed`."""
    base = T.shot(54, 2.0)
    mesh = T.ring(base.band).copy()
    r = np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 2])
    mesh.vertices[:, [0, 2]] *= np.maximum(1, T.BORE / 2 / r)[:, None]          # the bore, as T.shot cuts it
    dx, dy = np.random.default_rng(100 + seed).uniform(-SHIFT_PX, SHIFT_PX, 2)
    c = base.cam
    cam = camera.Camera(c.rot, c.dist, c.focal, c.cx + dx, c.cy + dy, c.width, c.height)
    s = T.Shot(cam, base.band, look.silhouette(cam, mesh, T.SIZE))
    got = camera.fit_ring(ndi.binary_fill_holes(s.mask), T.BORE, *s.head(), inner_px=s.rim(T.ROUND), outer_px=s.outside(T.ROUND))
    return T.errors(s.cam, got[0])


def test_a_shift_under_a_pixel_does_not_turn_the_camera():
    with ProcessPoolExecutor(os.cpu_count(), mp_context=get_context('spawn')) as pool:
        errors = list(pool.map(read, range(SHIFTS)))
    for seed, e in enumerate(errors):
        print(f'   shift {seed}: {e}', flush=True)
    for key, limit in (('axis_deg', 1.5), ('head_deg', 2.5), ('scale_pct', 2.0)):          # test_camera's own limits
        values = [e[key] for e in errors]
        print(f'   {key}: {min(values)} to {max(values)}', flush=True)
        assert max(map(abs, values)) < limit, (key, values)
    for key in ('axis_deg', 'head_deg'):
        values = [e[key] for e in errors]
        assert max(values) - min(values) <= SPREAD_DEG, (key, round(max(values) - min(values), 2), values)


if __name__ == '__main__':
    test_a_shift_under_a_pixel_does_not_turn_the_camera()
    print('ok test_a_shift_under_a_pixel_does_not_turn_the_camera')
