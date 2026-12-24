"""bench.side_by_side, and that a sign-off measures each sampling of the skin once.

    python engine/test_bench_side_by_side.py
"""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import castability
import trimesh
from bench import checklist, side_by_side


def test_runs_beside_when_it_fits():
    with side_by_side.start(os.getpid, 'pid', gb=0.01) as branch:
        assert branch.result() != os.getpid()


def test_runs_here_when_it_does_not_fit():
    for gb, limit in ((1e6, None), (0.01, '0')):
        os.environ.pop(side_by_side.LIMIT_ENV, None)
        if limit is not None:
            os.environ[side_by_side.LIMIT_ENV] = limit
        try:
            with side_by_side.start(os.getpid, 'pid', gb=gb) as branch:
                assert branch.result() == os.getpid(), (gb, limit)
        finally:
            os.environ.pop(side_by_side.LIMIT_ENV, None)


def test_nothing_runs_beside_that_takes_the_job_over_its_ceiling():
    """A 16 GB machine with much free: a process already holding 8 GB still may not add 3 GB beside (a 1.4 M face
    bangle peaked at 11.4 GB that way)."""
    real = side_by_side.held_gb
    side_by_side.held_gb = lambda: side_by_side.CEILING_GB - 2.0
    try:
        with side_by_side.start(os.getpid, 'a sampling', 3.0) as branch:
            assert branch.result() == os.getpid(), 'it ran beside, over the ceiling'
        with side_by_side.start(os.getpid, 'a small one', 0.1) as branch:
            assert branch.result() != os.getpid(), 'what fits under the ceiling still runs beside'
    finally:
        side_by_side.held_gb = real


def test_a_running_branch_keeps_its_claim():
    import time
    most = 0.6 * side_by_side.free_gb()                      # one fits, two do not, though the first takes nothing yet
    with (side_by_side.start(lambda: time.sleep(1), 'first', gb=most),
          side_by_side.start(os.getpid, 'second', gb=most) as second):
        assert second.result() == os.getpid()


def _refuses():
    raise ValueError('over the face cap')


def test_its_error_keeps_its_type():
    with side_by_side.start(_refuses, 'refuses', gb=0.01) as branch:
        try:
            branch.result()
        except ValueError as e:
            assert 'face cap' in str(e) and '_refuses' in str(e.__cause__)
        else:
            raise AssertionError('no error')


def test_a_dead_branch_is_said():
    with side_by_side.start(lambda: os._exit(3), 'dies', gb=0.01) as branch:
        try:
            branch.result()
        except RuntimeError as e:
            assert 'dies' in str(e) and 'exit code 3' in str(e)
        else:
            raise AssertionError('no error')


def test_leaving_kills_an_unread_branch():
    import time
    with side_by_side.start(lambda: time.sleep(60), 'sleeps', gb=0.01) as branch:
        process = branch._process
    assert not process.is_alive() and not side_by_side._claimed


def test_a_sign_off_measures_each_sampling_once():
    seeds, sample, reports, analyse = [], castability.skin_samples, [], castability.analyse

    def sampled(*args, **kwargs):
        seeds.append(kwargs.get('seed', 0))
        return sample(*args, **kwargs)

    def analysed(*args, **kwargs):
        reports.append(kwargs)
        return analyse(*args, **kwargs)
    band = trimesh.creation.annulus(8.7, 10.2, 3.0, sections=180)
    band.apply_transform(trimesh.transformations.rotation_matrix(1.5707963267948966, (1, 0, 0)))
    order = checklist.Order('ring', inner_diameter_mm=17.4, design='band')
    os.environ[side_by_side.LIMIT_ENV] = '0'              # one process: every call is counted here
    castability.skin_samples, castability.analyse = sampled, analysed
    try:
        with tempfile.TemporaryDirectory() as out:
            checklist.sign_off(band, [], order, out, photo_stones=[])
    finally:
        castability.skin_samples, castability.analyse = sample, analyse
        os.environ.pop(side_by_side.LIMIT_ENV)
    assert sorted(seeds) == [0, 1, 2] and len(reports) == 1, (seeds, len(reports))


def test_a_stuck_branch_is_killed_said_and_done_here():
    """A forked child can deadlock on a lock a library's thread held: the parent must not wait for it for ever."""
    import contextlib
    import io
    import time
    here, limit, said = os.getpid(), side_by_side.LIMIT_S, io.StringIO()
    side_by_side.LIMIT_S = 2
    try:
        with contextlib.redirect_stderr(said), side_by_side.start(
                lambda: os.getpid() if os.getpid() == here else time.sleep(600), 'stuck', gb=0.01) as branch:
            process, started = branch._process, time.time()
            assert branch.result() == here
        assert time.time() - started < 30 and not process.is_alive() and not side_by_side._claimed
        assert 'stuck' in said.getvalue() and 'killed' in said.getvalue(), said.getvalue()
        assert f'{process.pid} stood at' in said.getvalue() and 'test_bench_side_by_side.py' in said.getvalue(), \
            said.getvalue()                                     # which child, and where
    finally:
        side_by_side.LIMIT_S = limit


def test_twenty_forks_under_load_none_hangs():
    """The sign-off's own forked sampling, after the libraries' thread pools are awake, with every core busy."""
    import multiprocessing
    import time

    import manifold3d as m3d
    import numpy as np
    from bench import machines
    load = [multiprocessing.get_context('spawn').Process(target=_burn, daemon=True) for _ in range(os.cpu_count())]
    ball = (m3d.Manifold.sphere(6, 80) - m3d.Manifold.cylinder(20, 4, 4, 80, True)).to_mesh()
    metal = trimesh.Trimesh(np.array(ball.vert_properties)[:, :3], np.array(ball.tri_verts))
    for p in load:
        p.start()
    try:
        for _ in range(20):
            np.ones((600, 600)) @ np.ones((600, 600))
            started = time.time()
            machines._all_grooves(metal, min_area=1.0)
            assert time.time() - started < 120
    finally:
        for p in load:
            p.kill()


def _burn():
    while True:
        pass


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
