"""The way from the order to the hand-over, kinds five: a sound hair comb (test_kinds_way_in.py holds the harness).

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_way_in_e.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_kinds_way_in import goes_through, run, size  # noqa: E402
from test_kinds_way_in_c import ACROSS_MM, cli, comb  # noqa: E402


def test_comb():
    cli('head_ornament.comb')
    goes_through({'piece_type': 'comb'}, size(ACROSS_MM), comb(10.0), 'head_ornament.comb', thick=1.5)


if __name__ == '__main__':
    run(globals())
