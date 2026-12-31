"""The widest size of test_shank.py's cast check, a file of its own for the CI shards.

    PYTHONPATH=engine .venv/bin/python engine/bench/part_library/test_shank_wide.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import test_shank as S  # noqa: E402


def test_the_widest_shank_cast_and_keep_the_finger():
    S.cast_and_keep_the_finger(S.CASES[2:3])


if __name__ == '__main__':
    test_the_widest_shank_cast_and_keep_the_finger()
    print('ok test_the_widest_shank_cast_and_keep_the_finger')
