"""The index of finished pieces is read from their folders (brief 23, A5). Run: python test_bench_finished.py"""
from __future__ import annotations

import contextlib
import json
import tempfile
from pathlib import Path

from bench import finished, vocabulary


@contextlib.contextmanager
def pieces_in(files: dict[str, dict[str, str]]):
    """A temporary pieces folder holding the given files, in place of the real one."""
    real = finished.PIECES
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'agent/pieces'
        root.mkdir(parents=True)
        for piece, contents in files.items():
            (root / piece).mkdir()
            for name, text in contents.items():
                (root / piece / name).write_text(text, encoding='utf-8')
        finished.PIECES = root
        try:
            yield root
        finally:
            finished.PIECES = real


def by_id() -> dict[str, finished.Finished]:
    return {p.id: p for p in finished.index()}


def test_every_piece_is_indexed_with_a_family():
    found = by_id()
    folders = {f.name for f in finished.PIECES.iterdir() if (f / 'NOTES.md').is_file()}
    assert folders and folders <= set(found), folders - set(found)
    assert not [i for i, p in found.items() if p.family not in finished.FAMILY_WORDS]
    assert not [i for i, p in found.items() if not p.elements <= set(vocabulary.parts())]


def test_every_line_can_be_opened():
    for piece in finished.index():
        assert len(piece.hard) <= 3, piece.id
        for line in (piece.title, *piece.hard):
            name, n = line.where.rsplit(':', 1)
            text = (finished.ROOT / name).read_text(encoding='utf-8').splitlines()
            assert line.text and 1 <= int(n) <= len(text), (piece.id, line.where)


def test_facts_read_in_the_notes():
    found = by_id()
    assert found['rg158'].judged == 'same piece' and found['rg158'].castable is True
    assert found['rg158'].family == 'ring' and 'shank.split' in found['rg158'].elements
    sunflower = found['sunflower']
    assert sunflower.castable is False
    assert {'filigree', 'twisted_wire.rope', 'granulation'} <= sunflower.elements
    assert {'bench.wires', 'seats'} <= set(sunflower.tools)
    assert found['H5'].family == 'necklace' and 'cad.heads' in found['H5'].tools
    assert found['met446732'].family == found['CB21'].family == 'bracelet'
    assert found['neck10010'].family == 'pendant' and found['N6'].family == 'earring'
    assert found['CB03'].judged == 'same piece' and found['CB23'].judged == 'not the same piece'
    assert found['N7'].judged == 'not judged' and found['N7'].castable is False
    assert 'cad.bracelets.seat' in found['CB23'].tools and 'joints.hinge' in found['CB23'].tools   # named, no build.py
    assert 'bench.crevices' not in found['met238030'].tools
    assert not finished.EVERY_BUILD & {t for p in found.values() for t in p.tools}


NOTES = """# A wide signet ring with milgrain, no filigree
1. Counted on the photo: a split band and a halo. There are no granules.
2. Still differs: the edge is soft.
3. Judged by hand: NOT the same piece.
4. Second round, three readers: same piece, 3 of 3.
"""


def test_a_new_piece_is_found_and_without_hides_it():
    with pieces_in({'new1': {'NOTES.md': NOTES, 'sign_off.json': json.dumps({'standard': {'castable': True}})}}):
        (piece,) = finished.index()
        assert piece.id == 'new1' and piece.family == 'ring' and piece.castable is True
        assert {'milgrain', 'shank.split', 'head.halo'} <= piece.elements
        assert not {'filigree', 'granulation'} & piece.elements
        assert piece.judged == 'same piece'                             # the later verdict
        assert [x.where for x in piece.hard] == ['agent/pieces/new1/NOTES.md:3']
        assert finished.index(without=('new1',)) == []
        assert finished.most_like('ring', {'milgrain'}, without=('new1',)) == []


def test_a_rare_shared_part_outweighs_a_common_one():
    ring = lambda said: {'NOTES.md': f'# A ring\nIt has {said}.\n'}
    with pieces_in({'a': ring('milgrain'), 'b': ring('milgrain'), 'c': ring('granulation'), 'd': ring('nothing')}):
        found = finished.most_like('ring', {'milgrain', 'granulation'}, n=4)
        assert [(p.id, shared) for p, shared in found] == [
            ('c', ('granulation',)), ('a', ('milgrain',)), ('b', ('milgrain',)), ('d', ())]


def test_a_broken_file_is_named():
    with pieces_in({'bad': {'sign_off.json': '{'}}):
        try:
            finished.index()
        except ValueError as e:
            assert 'bad/sign_off.json' in str(e)
        else:
            raise AssertionError('broken JSON was accepted')


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print(name, 'ok')
    print()
    for p in finished.index():
        print(f'{p.id:11} {p.family or "-":9} {p.castable!s:5} {p.judged:19}\n    tools: {" ".join(p.tools)}\n'
              f'    elements: {" ".join(sorted(p.elements))}')
