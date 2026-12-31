"""A kind is either known to every list kept by hand, or refused at the edge with the nearest known names.

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_edge.py      # seconds, no Blender
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import handed_over as H  # noqa: E402
import pieces  # noqa: E402
import render  # noqa: E402
from bench import brief, checklist, finished, know, reading, start, vocabulary  # noqa: E402
from jeweller.__main__ import order_arguments  # noqa: E402


def refusal(kind: str) -> str:
    try:
        checklist.Order(kind)
    except ValueError as e:
        return str(e)
    raise AssertionError(f'{kind!r} was taken as a kind of order, and no rule is for it')


def test_an_unknown_kind_is_refused_with_the_nearest_names():
    assert "did you mean 'cufflinks'" in refusal('cufflink')
    assert "did you mean 'necklace'" in refusal('neclace')
    said = refusal('sausage')
    assert all(kind in said for kind in checklist.ORDER_KINDS), said


def test_every_list_kept_by_hand_knows_every_order_kind():
    for kind in checklist.ORDER_KINDS:
        family = 'earring' if kind == 'earrings' else kind
        assert kind in reading.ORDER_FAMILIES, kind
        assert family in brief.NEEDED, kind
        assert family in finished.FAMILY_WORDS, kind
        assert family in know.ASKED_KIND, kind
        assert kind in start.ASSUMED_MM, kind
        assert H.RENDER_KIND[kind] in render.VIEWS, kind
        piece = 'tiara' if kind == 'head_ornament' else kind        # a head ornament is ordered by which one it is
        assert H.order_of({'piece_type': piece}, None)['kind'] == kind, kind
        assert pieces.ordered(piece).name == piece


def test_a_head_ornament_says_which_one_it_is():
    for piece_type in checklist.HEAD_SEEN_MM:
        name = piece_type.split('.')[1]
        asked = H.order_of({'piece_type': name}, None)
        assert (asked['kind'], asked['piece_type']) == ('head_ornament', piece_type), asked
        assert piece_type in vocabulary.kinds(), piece_type
    for said in (None, 'head_ornament.helmet', 'ring'):
        try:
            checklist.Order('head_ornament', piece_type=said)
        except ValueError as e:
            assert 'head_ornament.comb' in str(e), e
        else:
            raise AssertionError(f'a head ornament of {said!r} was taken')


def test_a_head_ornament_outside_what_museums_hold_is_remarked_not_refused():
    said = checklist.kind_remarks(checklist.Order('head_ornament', piece_type='head_ornament.tiara', length_mm=300.0))
    assert any('300 mm ordered' in line for line in said), said
    said = checklist.kind_remarks(checklist.Order('head_ornament', piece_type='head_ornament.passa', length_mm=80.0))
    assert any('no sourced size range' in line for line in said), said
    assert checklist.kind_remarks(checklist.Order('ring')) == []


def test_every_family_of_the_vocabulary_can_be_ordered():
    for family in vocabulary.families():
        assert any(family in taken for taken in reading.ORDER_FAMILIES.values()), family


# what the customer says -> (the kind whose rules it is held to, its id in the vocabulary, is it a rigid band)
MAPPED = {'armlet': ('bracelet', 'bracelet.armlet', True), 'hand_chain': ('bracelet', 'bracelet.hand_chain', False),
          'belt': ('bracelet', 'bracelet.belt', False), 'toe_ring': ('ring', 'ring.toe', False),
          'bodice_ornament': ('brooch', 'brooch.bodice', False)}


def test_a_piece_held_to_another_kinds_rules_is_ordered_under_its_own_name():
    for name, (kind, piece_type, rigid) in MAPPED.items():
        length = {'kind': 'length', 'length_mm': 270.0}
        asked = H.order_of({'piece_type': name}, None if kind == 'ring' else length)
        assert (asked['kind'], asked['piece_type'], asked.get('bangle', False)) == (kind, piece_type, rigid), asked
        assert piece_type in vocabulary.kinds(), piece_type
        assert piece_type.split('.')[0] in reading.ORDER_FAMILIES[kind]
        assert rigid == ('inner_diameter_mm' in asked), asked       # a rigid band is ordered by the measure round
        said = checklist.kind_remarks(checklist.Order(kind, piece_type=piece_type))
        assert said and all(line.startswith(name.replace('_', ' ')) for line in said), said


def test_a_piece_not_made_yet_is_told_so_politely():
    for name in ('watch', 'box', 'two_finger_ring'):
        for ask in (lambda: H.order_of({'piece_type': name}, None), lambda: checklist.Order(name)):
            try:
                ask()
            except ValueError as e:
                assert 'not made yet' in str(e) and name.replace('_', ' ') in str(e), e
            else:
                raise AssertionError(f'{name} was taken')


def test_the_command_line_says_not_made_yet_too():
    ap = argparse.ArgumentParser(exit_on_error=False)
    order_arguments(ap)
    try:
        ap.parse_args(['--kind', 'watch'])
    except argparse.ArgumentError as e:
        assert 'not made yet' in str(e), e
    else:
        raise AssertionError('watch was taken')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
