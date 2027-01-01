"""The way from the order to the hand-over, kinds seven: a tie bar longer than one is worn is refused (test_kinds_way_in.py holds the harness).

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_way_in_g.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_kinds_way_in import BAR, drawn, refused, run, size  # noqa: E402


def test_tie_bar_too_long():
    refused({'piece_type': 'tie_bar'}, size(90.0), drawn(BAR), 'tie_bar.clip', 'is worn at')


if __name__ == '__main__':
    run(globals())
