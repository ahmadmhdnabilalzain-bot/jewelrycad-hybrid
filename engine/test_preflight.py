"""JB-07: the build runner is tried before a customer's job spends money on it.

    python engine/test_preflight.py
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jeweller import workshop  # noqa: E402


def test_a_runner_without_bubblewrap_says_so():
    which = shutil.which
    shutil.which = lambda name, *a, **k: None if name == 'bwrap' else which(name, *a, **k)
    try:
        workshop.preflight()
    except RuntimeError as e:
        assert 'bubblewrap' in str(e), str(e)
    else:
        raise AssertionError('passed with no sandbox')
    finally:
        shutil.which = which


def test_a_probe_that_fails_inside_the_walls_is_not_a_pass():
    if not shutil.which('bwrap'):
        print('skipped: bubblewrap is not installed')
        return
    probe, workshop.PROBE = workshop.PROBE, "raise SystemExit('the wall ate it')"
    try:
        workshop.preflight()
    except RuntimeError as e:
        assert 'the wall ate it' in str(e), str(e)
    else:
        raise AssertionError('a failed probe passed')
    finally:
        workshop.PROBE = probe


def test_a_build_loads_inside_the_walls():
    if not shutil.which('bwrap'):
        print('skipped: bubblewrap is not installed')
        return
    assert workshop.preflight() == 'sandbox works'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
