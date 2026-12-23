"""bench.words: a word set into the piece's own metal reads back from it, and a wrong or missing word is named."""
from __future__ import annotations

import sys
from dataclasses import replace

import trimesh

from bench import words
from bench.trace import Finger, Flat

FACE = 1.0      # the plate's face stands at z = 1


def plate(thick: float = 2.0) -> trimesh.Trimesh:
    m = trimesh.creation.box([22, 8, thick])
    m.apply_translation([0, 0, FACE - thick / 2])
    return m


def refused(call, *needles: str) -> None:
    try:
        call()
    except ValueError as e:
        assert all(n in str(e) for n in needles), str(e)
        return
    raise AssertionError(f'not refused; wanted {needles}')


def test_engraved_word_reads_back_from_the_plate():
    word = words.Words('SARA', 'engraved', 3.0, Flat(FACE), at=(2.0, 0.5))
    metal = words.lay(plate(), word)
    assert metal.is_watertight and metal.body_count == 1
    assert metal.volume < plate().volume - 0.3
    assert words.problems(metal, (word,), ordered='SARA') == []


def test_a_word_that_is_not_the_built_one_is_named():
    built = words.Words('SRA', 'engraved', 3.0, Flat(FACE))
    metal = words.lay(plate(), built)
    said = words.problems(metal, (replace(built, text='SARA'),))
    assert len(said) == 1 and '"SARA"' in said[0] and 'does not read back' in said[0]
    ordered = words.problems(metal, (built,), ordered='SARA')
    assert any('the order asks for "SARA"' in line for line in ordered), ordered
    assert any('the order asks for "SARA"' in line for line in words.problems(metal, (), ordered='SARA'))
    assert words.problems(metal, ()) == []


def test_raised_word_reads_back_from_a_ring():
    band = trimesh.creation.annulus(8.5, 10.0, 5.0, sections=720)
    band.apply_transform(trimesh.transformations.rotation_matrix(1.5707963267948966, [1, 0, 0]))
    word = words.Words('LOVE', 'raised', 3.0, Finger(10.0))
    metal = words.lay(band, word)
    assert metal.is_watertight and metal.body_count == 1
    assert words.problems(metal, (word,)) == []
    assert words.problems(band, (word,)), 'the plain band has no word'


def test_a_seal_word_is_cut_mirrored_in_its_script():
    word = words.Words('محمد', 'engraved', 3.0, Flat(FACE), font='ruqah', mirror=True)
    metal = words.lay(plate(), word)
    assert words.problems(metal, (word,), ordered='محمد', seal=True) == []
    assert words.problems(metal, (word,), ordered='محمد'), 'mirrored, and the order is for no seal'
    assert words.problems(metal, (replace(word, mirror=False),), seal=True), 'the word is not mirrored'


def test_a_seal_is_mirrored_exactly_once_in_every_font():
    wide = trimesh.creation.box([40, 16, 2.0])
    wide.apply_translation([0, 0, FACE - 1.0])
    for font, text, height in (('naskh', 'محمد', 3.5), ('kufic', 'محمد', 3.5), ('ruqah', 'محمد', 3.5),
                               ('nastaliq', 'محمد', 5.0), ('script', 'Sara', 3.5)):    # each at a height its strokes hold
        word = words.Words(text, 'engraved', height, Flat(FACE), font=font, mirror=True)
        metal = words.lay(wide, word)
        assert words.read(metal, word)['ok'], font                                # cut mirrored, and reads in the wax
        assert not words.read(metal, replace(word, mirror=False))['ok'], f'{font}: not mirrored, or mirrored twice'


def test_metal_that_cannot_hold_the_word_is_refused():
    engraved = words.Words('SARA', 'engraved', 3.0, Flat(FACE))
    refused(lambda: words.lay(plate(0.9), engraved), 'SARA', 'under the letters')
    refused(lambda: words.lay(plate(), replace(engraved, chart=Flat(FACE + 0.5))), 'SARA', 'under the letters')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
    sys.exit(0)
