"""The kind 'ornament': an object with a bar for a cord. No customer's order leads to it, and its bar is measured.

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_ornament.py      # seconds, no Blender
"""
import argparse
import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parents[1] / 'tools'))
import manifold3d as m3d  # noqa: E402
import trimesh  # noqa: E402

import bench_exam  # noqa: E402
import final_check  # noqa: E402
import handed_over as H  # noqa: E402
from bench import checklist, crossbar, reading  # noqa: E402
from bench.crossbar import Crossbar  # noqa: E402
from cad.pendants import BAIL_WIRE_MIN  # noqa: E402
from jeweller.__main__ import order_arguments  # noqa: E402

BAR = Crossbar((-5.0, 0.0, 8.0), (5.0, 0.0, 8.0), 2.0)
LINE = dict(length_mm=12.0, crossbar=BAR)


def cup(wire: float, gap: float = 0.0) -> trimesh.Trimesh:
    """A cup 12 mm across and 10 high, 1 mm of wall, open above, a round bar across it 2 mm under the mouth."""
    body = m3d.Manifold.cylinder(10, 6, 6, 96) - m3d.Manifold.cylinder(10, 5, 5, 96).translate([0, 0, 1])
    bar = m3d.Manifold.cylinder(11, wire / 2, wire / 2, 64, True).rotate([0, 90, 0]).translate([0, 0, 8])
    if gap:
        bar -= m3d.Manifold.cube([gap, 9, 9], True).translate([0, 0, 8])
    mesh = (body + bar).to_mesh()
    return trimesh.Trimesh(mesh.vert_properties[:, :3], mesh.tri_verts)


def refused(call) -> str:
    try:
        call()
    except (ValueError, KeyError, H.NotDeliverable) as e:
        return str(e)
    raise AssertionError('taken')


def test_the_bar_and_the_cord_round_it_are_measured():
    found = crossbar.measure(cup(1.5), BAR)
    assert abs(found.thick_mm - 1.5) < 0.03, found
    # from the bar's side to the cup's wall 4.25 mm, below it 6.25: the cord has to pass both sides
    assert 4.1 < found.cord_mm < 4.3, found
    assert crossbar.problems(found, BAR) == []


def test_a_thin_a_broken_and_a_blocked_bar_are_refused():
    thin = crossbar.problems(crossbar.measure(cup(BAIL_WIRE_MIN - 0.1), BAR), BAR)
    assert any('ornament.bar' in line and 'cast bail' in line for line in thin), thin
    broken = crossbar.problems(crossbar.measure(cup(1.5, gap=1.0), BAR), BAR)
    assert any('no free bar' in line for line in broken), broken
    thick_cord = Crossbar(BAR.start, BAR.end, 5.0)
    blocked = crossbar.problems(crossbar.measure(cup(1.5), thick_cord), thick_cord)
    assert any('ornament.cord' in line for line in blocked), blocked
    lid = trimesh.util.concatenate([cup(1.5), trimesh.creation.box([12, 12, 1], trimesh.transformations.translation_matrix([0, 0, 10.5]))])
    assert crossbar.measure(lid, BAR).cord_mm == 0, 'a cord went through a closed lid'


def test_the_sheet_says_what_was_measured_and_what_was_not():
    said = ' '.join(crossbar.sheet(crossbar.measure(cup(1.5), BAR)))
    assert 'NOT measured' in said and '1.5' in said and 'cord' in said and 'roots' in said, said
    assert 'NOT measured' in ' '.join(crossbar.sheet(None))


def test_no_order_of_a_customer_arrives_at_it():
    assert not set(checklist.OBJECT_KINDS) & set(checklist.ORDER_KINDS)
    assert 'ornament' not in {k for kinds in reading.ORDER_FAMILIES.values() for k in kinds} | set(reading.ORDER_FAMILIES)
    assert refused(lambda: H.order_of({'piece_type': 'ornament', 'karat': '18k'}, {'kind': 'length', 'length_mm': 26.0}))
    ap = argparse.ArgumentParser()
    order_arguments(ap)
    with contextlib.redirect_stderr(io.StringIO()) as said:
        try:
            ap.parse_args(['--kind', 'ornament', '--karat', '18k'])
        except SystemExit:
            pass
        else:
            raise AssertionError('the command line took an ornament')
    assert 'invalid choice' in said.getvalue()
    assert 'ornament, ' not in refused(lambda: checklist.Order('sausage')).replace('head_ornament, ', '')


def test_it_is_no_way_round_the_kinds_that_are_worn():
    assert 'ordered as what it is' in refused(lambda: checklist.Order('ornament'))                         # never a default
    assert refused(lambda: checklist.Order('ornament', crossbar=BAR))                                      # no size
    assert refused(lambda: checklist.Order('ornament', piece_type='head_ornament.comb', **LINE))
    for worn in ('pendant', 'brooch', 'ring'):
        assert 'its own rules' in refused(lambda: checklist.Order(worn, **LINE)), worn
    assert checklist.Order('ornament', **LINE).kind == 'ornament'
    # a reading of any worn family never agrees with an order for an ornament
    assert all('ornament' not in families for families in reading.ORDER_FAMILIES.values())
    assert bench_exam.ORDER_KIND['ornament'] == 'ornament'
    assert [k for k, v in bench_exam.ORDER_KIND.items() if v == 'ornament'] == ['ornament']


def test_its_size_is_measured_on_its_longest_side():
    metal = cup(1.5)
    for ordered, status in ((12.0, final_check.PASS), (14.0, final_check.FAIL)):
        order = checklist.Order('ornament', length_mm=ordered, crossbar=BAR)
        lines = final_check.check_pendant_size(metal, checklist.expected(order, []))
        assert [(r.name, r.status) for r in lines] == [('ornament.size', status)], lines


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
