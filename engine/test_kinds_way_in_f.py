"""The way from the order to the hand-over, kinds six: a brooch with its catch taken off is refused (test_kinds_way_in.py holds the harness).

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_way_in_f.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_kinds_way_in import circle, drawn, refused, run, size  # noqa: E402
from test_kinds_way_in_d import PIN  # noqa: E402


def test_brooch_without_its_catch():
    plate = drawn([circle(400, 400, 250)], thick=1.2)
    refused({'piece_type': 'brooch'}, size(36.0), plate, 'brooch.pin', 'catch is not among', thick=1.2,
            extra=PIN + "\n    made = replace(made, findings=tuple(f for f in made.findings if f[0] != 'catch'))")


if __name__ == '__main__':
    run(globals())
