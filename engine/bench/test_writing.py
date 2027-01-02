"""Writing on the photo and no text in the order: the piece is handed over with the question, never in silence."""
import contextlib
import sys
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jeweller import handover

from bench import checklist, reading

PIECE = {'kind': 'ring', 'worn': 'on a finger', 'metal': '18k yellow', 'size': 'US 7',
         'elements': [{'name': 'not in the vocabulary', 'words': 'plain table', 'count': 1, 'technique': 'plain',
                       'role': 'main'}]}


def _read(**more):
    return reading.parse(PIECE | more, 'reading.yaml')


def test_writing_is_yes_no_or_cannot_tell():
    assert _read().writing == 'cannot tell'                          # not answered is not "no"
    assert [_read(writing=w).writing for w in (True, False, 'yes', 'cannot tell')] == ['yes', 'no', 'yes', 'cannot tell']
    try:
        _read(writing='perhaps')
    except reading.ReadingError as e:
        assert 'cannot tell' in str(e)
    else:
        raise AssertionError('another answer was taken')


def test_a_piece_with_writing_and_no_text_carries_the_question_and_one_without_does_not():
    said = {}

    def signing(piece, *_):
        said['remarks'] = piece.remarks
        raise RuntimeError('far enough')

    @dataclass(frozen=True)
    class Made:
        order: checklist.Order
        remarks: tuple = ()

    handover.likeness.against_photo = lambda *_, **__: (None, None)
    handover.likeness.camera_unproven = lambda *_, **__: None          # its own tests: test_jeweller_handover
    handover.versions.standard = signing
    job = SimpleNamespace(photo=None, _timed=lambda _: contextlib.nullcontext())
    plain = Made(checklist.Order('ring', inner_diameter_mm=17.3))
    cases = (('yes', None, True), ('cannot tell', None, True), ('no', None, False), ('yes', 'ANNA', False))
    for writing, text, asked in cases:
        piece = replace(plain, order=replace(plain.order, ordered_text=text))
        with tempfile.TemporaryDirectory() as out, contextlib.suppress(handover.Refused):
            handover.Handover._standard(job, piece, _read(writing=writing), Path(out), 'the build')
        assert any('ask the customer' in r for r in said['remarks']) == asked, (writing, text, said['remarks'])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
