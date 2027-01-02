"""The tests of test_handed_over.py that take a finished job: every test there with a `job`, on one folder handed over
once. Each sets up what else it needs, so any of them can run by itself on such a folder.

    cd engine && ../.venv/bin/python test_handed_over_folder.py
"""
import inspect
import tempfile
from pathlib import Path

import test_handed_over as T

if __name__ == '__main__':
    T.small_pictures()
    tests = [f for name, f in vars(T).items() if name.startswith('test_') and 'job' in inspect.signature(f).parameters]
    assert len(tests) >= 5, tests
    with tempfile.TemporaryDirectory() as d:
        job = T.handed_over(Path(d))
        for test in tests:
            test(job, Path(d))
