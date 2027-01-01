"""The way from the order to the hand-over, kinds eight: a comb delivered wider than ordered is refused.

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_way_in_h.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from test_kinds_way_in import refused, run, size  # noqa: E402
from test_kinds_way_in_c import ACROSS_MM, comb  # noqa: E402

# 1.2 mm over on 100 mm, past the 0.5 mm the order allows; far wider and the photo's overlap check refuses it first
WIDER = """    wide = made.metal.copy()
    wide.apply_scale((1.012, 1.0, 1.0))
    made = replace(made, metal=wide, element_metal=(('shank.plain', wide),))"""


def test_comb_wider_than_ordered():
    refused({'piece_type': 'comb'}, size(ACROSS_MM), comb(10.0), 'head_ornament.comb', 'head_ornament.size', thick=1.5,
            extra=WIDER)


if __name__ == '__main__':
    run(globals())
