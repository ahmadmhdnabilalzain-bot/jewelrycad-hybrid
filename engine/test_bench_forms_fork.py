"""bench.forms fills its grid in forked workers: a stuck one must not hold the build.

    python engine/test_bench_forms_fork.py
"""
import contextlib
import io
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bench import forms, side_by_side

HERE, FILL = os.getpid(), forms._fill


def _stuck_in_a_worker(c):
    if os.getpid() != HERE:
        time.sleep(600)
    return FILL(c)


def test_a_stuck_worker_is_killed_said_and_the_grid_filled_here():
    work = ()                                   # no stroke: the grid is FAR everywhere, and no block is skipped
    limit, said = side_by_side.LIMIT_S, io.StringIO()
    forms.distance, real = (lambda _, p: np.zeros(len(p))), forms.distance
    forms._fill, side_by_side.LIMIT_S = _stuck_in_a_worker, 2
    try:
        started = time.time()
        with contextlib.redirect_stderr(said):
            grid = forms.field(work, np.zeros(3), (24, 24, 24), .05)
        assert time.time() - started < 30 and grid.shape == (24, 24, 24) and not grid.any()
        assert 'killed' in said.getvalue() and '_stuck_in_a_worker' in said.getvalue(), said.getvalue()
    finally:
        forms.distance, forms._fill, side_by_side.LIMIT_S = real, FILL, limit


if __name__ == '__main__':
    test_a_stuck_worker_is_killed_said_and_the_grid_filled_here()
    print('ok')
