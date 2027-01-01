"""A toe ring open behind that does not say so is refused (test_kinds_way_in_i.py plants the piece).

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_way_in_l.py [name ..]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_kinds_way_in import refused, run  # noqa: E402
from test_kinds_way_in_i import ID_MM, WALL, band, planted  # noqa: E402


def test_an_opening_that_is_not_declared_is_refused():
    refused({'piece_type': 'toe_ring'}, {'id_mm': ID_MM}, planted(), 'ring.toe', 'band.closed', thick=WALL,
            extra=band(False))


if __name__ == '__main__':
    run(globals())
