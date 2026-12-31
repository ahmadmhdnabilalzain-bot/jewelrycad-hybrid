"""The way from the order to the hand-over, kinds three: head ornaments (test_kinds_way_in.py holds the harness).

A tikka goes through. A comb is refused with the faults a head piece has: a tooth too thin to cast, and a piece delivered
wider than ordered. The sound comb's way is test_kinds_way_in_e.py.

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_way_in_c.py [name ..]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from jeweller.__main__ import order_arguments  # noqa: E402
from test_kinds_way_in import circle, drawn, goes_through, refused, run, size  # noqa: E402

# 100 mm across (museum combs: 92 to 121), 6 px = 1 mm
ACROSS_MM = 100.0


def comb(tooth_px: float) -> tuple:
    """A head bar with eight teeth hanging from it, as one outline."""
    left, right, top, foot, tip = 100.0, 700.0, 250.0, 340.0, 540.0
    at = [right - 30 - i * (right - left - 60 - tooth_px) / 7 for i in range(8)]      # each tooth's right side
    teeth = [p for x in at for p in ([x, foot], [x, tip], [x - tooth_px, tip], [x - tooth_px, foot])]
    return drawn([[[left, top], [right, top], [right, foot], *teeth, [left, foot]]], thick=1.5)


def cli(piece_type: str) -> None:
    import argparse
    ap = argparse.ArgumentParser()
    order_arguments(ap)
    a = ap.parse_args(['--kind', 'head_ornament', '--piece-type', piece_type])
    assert (a.kind, a.piece_type) == ('head_ornament', piece_type)


def test_tikka():
    cli('head_ornament.tikka')
    goes_through({'piece_type': 'tikka'}, size(40.0), drawn([circle(400, 400, 150)], thick=1.2), 'head_ornament.tikka',
                 thick=1.2)


def test_comb_tooth_too_thin():
    # 0.15 mm, under castability's 0.18 floor. No sourced floor of its own for a tooth: one of 0.33 mm is accepted
    refused({'piece_type': 'comb'}, size(ACROSS_MM), comb(0.9), 'head_ornament.comb', 'casting', thick=1.5)


def test_comb_wider_than_ordered():
    wider = "    wide = made.metal.copy()\n    wide.apply_scale((1.15, 1.0, 1.0))\n    made = replace(made, metal=wide, element_metal=(('shank.plain', wide),))"
    refused({'piece_type': 'comb'}, size(ACROSS_MM), comb(10.0), 'head_ornament.comb', 'head_ornament.size', thick=1.5,
            extra=wider)


if __name__ == '__main__':
    run(globals())
