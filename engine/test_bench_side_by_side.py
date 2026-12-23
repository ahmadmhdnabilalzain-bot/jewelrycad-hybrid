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


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
