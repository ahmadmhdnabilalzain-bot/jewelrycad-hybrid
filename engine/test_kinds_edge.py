"""A kind is either known to every list kept by hand, or refused at the edge with the nearest known names.

    cd engine && PYTHONPATH=$PWD ../.venv/bin/python -P test_kinds_edge.py      # seconds, no Blender
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import handed_over as H  # noqa: E402
import pieces  # noqa: E402
import render  # noqa: E402
from bench import brief, checklist, finished, know, reading, start, vocabulary  # noqa: E402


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
        assert H.order_of({'piece_type': kind}, None)['kind'] == kind, kind
        assert pieces.ordered(kind).name == kind


def test_every_family_of_the_vocabulary_can_be_ordered():
    for family in vocabulary.families():
        assert any(family in taken for taken in reading.ORDER_FAMILIES.values()), family


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
