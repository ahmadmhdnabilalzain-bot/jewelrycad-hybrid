"""The tests of test_handed_over.py that take a finished job: every test there with a `job`; half of them here,
half in test_handed_over_folder_2.py (together they take longer than a CI shard may).

    cd engine && ../.venv/bin/python test_handed_over_folder.py
"""
import inspect
import tempfile
from pathlib import Path

import test_handed_over as T

def run(half: int):
    """Every other test with a `job`, from `half` (0 or 1), on one folder handed over once."""
    T.small_pictures()
    tests = [f for name, f in vars(T).items() if name.startswith('test_') and 'job' in inspect.signature(f).parameters]
    assert len(tests) >= 5, tests
    with tempfile.TemporaryDirectory() as d:
        job = T.handed_over(Path(d))
        for test in tests[half::2]:
            test(job, Path(d))


if __name__ == '__main__':
    run(0)
