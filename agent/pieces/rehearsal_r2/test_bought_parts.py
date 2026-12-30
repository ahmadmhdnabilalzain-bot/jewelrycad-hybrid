"""What no sign-off check reads on this piece: the bought parts against the casting.

    PYTHONPATH=engine .venv/bin/python agent/pieces/rehearsal_r2/test_bought_parts.py <photo>      # from the repo root, 5 minutes
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2] / 'engine')]

import seats  # noqa: E402
from bench import live  # noqa: E402

LEAST_GAP = 0.015       # mm a hanging part keeps from the gold it moves in


def _gaps(piece) -> dict:
    """Each bought part's shared volume with, and least gap to, the castings."""
    gold = seats.trimesh_to_manifold(piece.metal)
    out = {}
    for k, (name, mesh) in enumerate(piece.findings):
        part = seats.trimesh_to_manifold(mesh)
        out[f'{name} {k}'] = ((part ^ gold).volume(), part.min_gap(gold, 1.0))
    return out


def test_no_bought_part_stands_in_the_castings(piece):
    gaps = _gaps(piece)
    bad = {name: g for name, g in gaps.items() if g[0] > 1e-4 or g[1] < LEAST_GAP}
    assert not bad, bad
    print('  least gap', round(min(g for _, g in gaps.values()), 3), 'mm over', len(gaps), 'parts')


def test_a_chain_pushed_into_its_ring_is_found(piece):
    """The planted fault: every hanging part moved half a millimetre must be found."""
    import dataclasses
    moved = tuple((n, m.copy().apply_translation((0, -0.5, 0))) for n, m in piece.findings)
    gaps = _gaps(dataclasses.replace(piece, findings=moved))
    assert any(g[0] > 1e-4 for g in gaps.values())


def test_each_pearl_is_whole_and_free_of_the_gold(piece):
    gold = seats.trimesh_to_manifold(piece.metal)
    pearls = [seats.trimesh_to_manifold(m) for name, m in piece.fills if name == 'pearl']
    assert len(pearls) == 4, len(pearls)
    for pearl in pearls:
        assert len(pearl.decompose()) == 1 and (pearl ^ gold).volume() < 1e-3, (len(pearl.decompose()), (pearl ^ gold).volume())


if __name__ == '__main__':
    module = live._load(HERE / 'build.py')
    for light in (False, True):
        piece = module.build(Path(sys.argv[1]), light=light)
        for name, test in list(globals().items()):
            if name.startswith('test_'):
                test(piece)
                print('ok', name, 'light' if light else 'standard', flush=True)
