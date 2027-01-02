"""bench.solids: what a build may throw away, and what it may not.

    python engine/bench/test_solids.py
"""
import ast
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bench import solids

BODY = m3d.Manifold.cube((10, 10, 2), True)


def away(side: float) -> m3d.Manifold:
    return m3d.Manifold.cube((side, side, side), True).translate((20, 0, 0))


def refused(solid: m3d.Manifold, words: str):
    try:
        solids.only_body(solid, 'shank')
    except ValueError as e:
        assert 'shank' in str(e) and words in str(e), str(e)
    else:
        raise AssertionError(f'{words}: accepted')


def test_a_boolean_sliver_is_dropped():
    out = solids.only_body(BODY + away(0.1), 'shank')                    # 0.001 mm3
    assert len(out.decompose()) == 1 and abs(out.volume() - BODY.volume()) < 1e-6


def test_a_loose_part_is_not_a_crumb():
    refused(BODY + away(0.3), '0.027 mm3')                              # a claw tip, a bead: metal somebody drew


def test_a_sealed_hollow_is_not_filled_in_silence():
    refused(BODY - m3d.Manifold.cube((1, 1, 1), True), 'sealed hollow')


def test_nothing_is_no_body():
    refused(m3d.Manifold(), 'no metal')


def test_a_bar_is_a_closed_round_along_its_line():
    one = solids.only_body(solids.joined(solids.bar([(0, 0, 0), (4, 0, 0), (4, 3, 0)], 0.5)), 'bar')
    lo, hi = one.bounding_box()[:3], one.bounding_box()[3:]
    assert np.allclose(lo, (-0.5, -0.5, -0.5), atol=0.01) and np.allclose(hi, (4.5, 3.5, 0.5), atol=0.01)


def test_a_round_is_fine_enough_for_the_gate_and_no_finer():
    # facets at most 5 degrees apart until they would be narrower than 0.06 mm
    assert solids.segments(0.1) == 48 and solids.segments(5) == 72


def test_a_ring_of_wire_stands_on_its_axis():
    hoop = solids.only_body(solids.joined(solids.ring((1, 2, 3), 2.0, 0.6, 'X')), 'ring')
    size = np.subtract(hoop.bounding_box()[3:], hoop.bounding_box()[:3])
    assert np.allclose(size, (0.6, 4.6, 4.6), atol=0.02) and hoop.genus() == 1


def test_the_engines_loft_sweep_and_round_ring_are_found_here():
    square = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], float)
    rings = [np.c_[square, np.full(4, z)] for z in (0.0, 2.0)]
    assert abs(solids.loft(rings).volume() - 2.0) < 1e-9
    assert solids.sweep([(0, 0, 0), (5, 0, 0)], 1.0).volume() > 3.9
    assert solids.ring_solid(4.0, 0.8).genus() == 1


def test_no_piece_writes_the_plain_union_again():
    """PC-06: that union is solids.joined."""
    again = []
    for f in (Path(__file__).parents[2] / 'agent' / 'pieces').glob('*/*.py'):
        for node in ast.parse(f.read_text(encoding='utf-8')).body:
            if isinstance(node, ast.FunctionDef) and len(node.body) == 1:
                code = ast.unparse(node.body[0])
                if code.startswith('return ') and '.batch_boolean(list(' in code and code.endswith('.OpType.Add)'):
                    again.append(f'{f.parent.name}/{f.name}:{node.name}')
    assert not again, again


# cells of enamel, not metal: what is under this is no cell a painter can fill
NOT_METAL = {'rehearsal_r2/perch.py'}


def thrown_away(tree: ast.Module):
    """(line, mm3) of every filter that keeps the bodies of a split above a volume and lets the rest go."""
    names = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
             for t in n.targets if isinstance(t, ast.Name)}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.ListComp, ast.GeneratorExp)):
            continue
        for cond in (c for g in node.generators for c in g.ifs):
            if (isinstance(cond, ast.Compare) and isinstance(cond.ops[0], (ast.Gt, ast.GtE))
                    and 'volume' in ast.unparse(cond.left)):
                right = cond.comparators[0]
                value = right.value if isinstance(right, ast.Constant) else names.get(getattr(right, 'id', None))
                if value is not None:
                    yield node.lineno, value


def test_no_piece_lets_more_metal_go_than_a_crumb():
    """PC-06: one limit for what a build may throw away unasked, solids.CRUMB_MM3."""
    assert list(thrown_away(ast.parse('A = .05\nk = [p for p in m.split() if p.volume > A]'))) == [(2, .05)]
    more = []
    for f in sorted((Path(__file__).parents[2] / 'agent' / 'pieces').glob('*/*.py')):
        if f'{f.parent.name}/{f.name}' in NOT_METAL:
            continue
        more += [f'{f.parent.name}/{f.name}:{line} drops up to {v} mm3'
                 for line, v in thrown_away(ast.parse(f.read_text(encoding='utf-8'))) if v > solids.CRUMB_MM3]
    assert not more, more


def test_the_shared_spline_runs_through_its_points():
    points = np.array([(0, 0, 0), (2, 1, 0), (5, 0, 0), (6, 3, 0)], float)
    line = solids.spline(points, 0.01)
    assert all(np.linalg.norm(line - p, axis=1).min() < 0.01 for p in points)
    assert np.linalg.norm(np.diff(line, axis=0), axis=1).max() <= 0.01 + 1e-9
    assert len(solids.spline(points, 0.5, closed=True)) > 4


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
