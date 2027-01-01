"""python -m jeweller --photo ring.png --kind ring --karat 18k --diameter 17.35 --out jobs/a1        (from engine/)

Exit 0 when a piece was handed over, 3 when a customer must send something else, 1 when it was not finished (standard_only: one of the two weights is).
"""
import argparse
import json
import sys

import stone_policy
from bench import cutout
from bench.checklist import HEAD_SEEN_MM, KIND_REMARKS, ORDER_KINDS, Order
from pieces import NOT_MADE, not_made

from .loop import Job, Limits, new_job
from .model import Model


def _kind(said: str) -> str:
    """A piece not made yet is told so, not only that it is no choice."""
    if said in NOT_MADE:
        raise argparse.ArgumentTypeError(not_made(said))
    return said


def order_arguments(ap: argparse.ArgumentParser) -> None:
    """What a customer orders, and what a job may not read."""
    ap.add_argument('--kind', required=True, type=_kind, choices=ORDER_KINDS)
    ap.add_argument('--piece-type', choices=(*HEAD_SEEN_MM, *KIND_REMARKS),
                    help='which head ornament --kind head_ornament is, or which ring, bracelet or brooch (ring.toe ..)')
    ap.add_argument('--karat', help='14k, 18k, 21k or 22k: asked, never assumed')
    ap.add_argument('--colour', default='yellow', choices=('yellow', 'white', 'rose'))
    ap.add_argument('--diameter', type=float, help="a ring's inside diameter or a bangle's inside width, mm")
    ap.add_argument('--length', type=float, help="a bracelet's or necklace's length, a pendant's or earring's size, mm")
    ap.add_argument('--chain', type=float,
                    help='a chain to be bought, mm: --length is then the cast part alone')
    ap.add_argument('--wall', type=float, help='a hollow or thin worn wall, as drawn, mm: measured on the file')
    ap.add_argument('--hollow', help="what that hollow is ('scooped back', 'pin bore'); a ring needs none")
    ap.add_argument('--bangle', action='store_true')
    ap.add_argument('--text', help='the words the customer asks for on the piece')
    ap.add_argument('--seal', action='store_true', help='a seal: the words are cut mirrored')
    ap.add_argument('--stone', default='cz', choices=sorted(stone_policy.STONE_TYPES))
    ap.add_argument('--hide', action='append', default=[],
                    help='a finished design (its folder or id) whose pages this job may not read')
    ap.add_argument('--wish', action='append', default=[], help="one wish about the design, in the customer's words")


def order_of(a: argparse.Namespace) -> dict:
    if a.kind == 'ring' and not a.diameter:
        raise SystemExit('a ring needs --diameter')
    if not a.karat:
        raise SystemExit('a piece needs --karat (14k, 18k, 21k or 22k): none is guessed')
    if a.piece_type and a.piece_type.split('.')[0] != a.kind:
        raise SystemExit(f'--piece-type {a.piece_type} is ordered with --kind {a.piece_type.split(".")[0]}')
    try:
        Order(a.kind, a.karat, a.colour, piece_type=a.piece_type)  # a gold nobody makes is refused when the order is taken
    except ValueError as refused:
        print(f'jeweller: error: {refused}', file=sys.stderr)
        raise SystemExit(2) from None
    return {'kind': a.kind, 'karat': a.karat, 'colour': a.colour, 'inner_diameter_mm': a.diameter, 'length_mm': a.length,
            'bangle': a.bangle or a.piece_type == 'bracelet.armlet', 'stone': a.stone, 'wishes': a.wish,
            'ordered_text': a.text, 'seal': a.seal, 'chain_bought_mm': a.chain, 'wall_mm': a.wall,
            'hollow': a.hollow, 'piece_type': a.piece_type}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog='jeweller', description=__doc__)
    ap.add_argument('--photo', required=True)
    ap.add_argument('--out', required=True, help='the job folder; the same folder again goes on where it stopped')
    order_arguments(ap)
    ap.add_argument('--dollars', type=float, default=Limits.dollars)
    a = ap.parse_args(argv)
    order = order_of(a)
    try:
        Order(a.kind, a.karat, a.colour)
    except ValueError as refused:
        ap.error(str(refused))
    try:
        new_job(a.out, a.photo, order)
    except ValueError as e:                               # the folder holds another order's job
        ap.error(str(e))
    except cutout.NotPlain as e:
        print(json.dumps({'status': 'needs_better_photo', 'needed': str(e)}, indent=1))
        return 3
    result = Job(a.out, order, Model(), Limits(dollars=a.dollars),
                 hide=tuple(a.hide)).run()
    print(json.dumps(result, indent=1))
    return {'delivered': 0, 'not_finished': 1, 'standard_only': 1}.get(result['status'], 3)


if __name__ == '__main__':
    sys.exit(main())
