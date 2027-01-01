"""The working guide (bench.guide): the steps this piece needs and no others, nothing unsettled printed as a fact, safety
as the steps file gives it, and a guide with anything missing says that it is not complete.

    uv run python engine/bench/test_guide.py
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import manifold3d as m3d
import yaml

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))

import seats  # noqa: E402
from bench import checklist, guide  # noqa: E402

HOOK = 'ear hook'
DRAWING = {'stock': {'form': 'wire', 'metal': '21k yellow gold', 'size_mm': 1.0, 'temper': 'hard'}, 'cut_mm': 30,
           'path': [[0, 0], [0, 10], [8, 15]], 'how': ['Cut it.', 'Bend it on the drawing.']}


def made(drawing=DRAWING, stones=()) -> tuple[dict, str]:
    mesh = lambda s: seats.manifold_to_trimesh(s)
    low, high = m3d.Manifold.cube([8, 8, 3], True), m3d.Manifold.cube([5, 5, 2], True).translate([0, 0, 2.5])
    wire = m3d.Manifold.cylinder(10, 0.5, 0.5, 16).translate([0, 0, 3.5])
    order = checklist.Order('earrings', '21k', design='trial', joint='soldered')
    piece = SimpleNamespace(order=order, metal=mesh(low + high), parts=(('seat', mesh(low)), ('crown', mesh(high))),
                            castings=(), findings=((HOOK, mesh(wire)),), stones=list(stones), assembly=None, fills=(), plated=())
    making = {'version': 1, 'make': 2, 'names': {'seat': 'the seat', 'crown': 'the crown', HOOK: 'the ear hook'},
              'joins': [{'put': 'crown', 'into': 'seat', 'how': 'solder', 'grade': 'hard', 'where': 'on the flat'}],
              'drawings': {HOOK: drawing} if drawing else {}}
    with tempfile.TemporaryDirectory() as d:
        got = guide.write(piece, making, Path(d) / 'trial_how_to_make.pdf')
        text = subprocess.run(['pdftotext', str(got['path']), '-'], capture_output=True, text=True, check=True).stdout
    return got, ' '.join(text.split())


def test_only_the_steps_this_piece_needs():
    got, text = made()
    ids = got['steps']
    assert 's21_solder_and_laser' in ids and 's19_fit_dry' in ids, ids
    assert not {'s25_set_stones', 's07_rubber_mould_and_wax', 's23_harden_18k', 's22_rivets_pins_hinges',
                's28_blacken_enamel_plate'} & set(ids), ids
    assert 'Wax parts to print: 2.' in text and 'Make 2 of this piece' in text, text[:600]
    assert 'solder the crown into the seat' in text.lower() and 'hard solder' in text, 'the join by plain names'


def test_a_part_not_cast_without_a_drawing_leaves_the_guide_not_complete():
    got, text = made(drawing=None)
    assert [m for m in got['missing'] if 'no drawing' in m] and 'NOT COMPLETE' in text, got['missing']
    got, text = made()
    assert not [m for m in got['missing'] if 'drawing' in m] and 'measure it before you use the drawing' in text


def test_unsettled_figures_are_never_printed_as_facts_and_safety_is_printed_as_given():
    _, text = made()
    assert '8 min working time' not in text and "see the maker's sheet" in text
    book = yaml.safe_load(guide.STEPS.read_text(encoding='utf-8'))
    got, _ = made()
    for step in book['steps']:
        if step['id'] not in got['steps']:
            continue
        for line in (*(x['line'] for x in step.get('safety_lines') or ()), *filter(None, [step.get('safety_say')])):
            assert ' '.join(line.split()) in text, (step['id'], line)
    assert 'Shop practice, to be confirmed by your foreman.' in text and '[ ] Step' in text
    assert '☐' not in text, 'the built-in font has no tick box'
    assert '[]' not in text, 'a line with no source prints no empty brackets'
    assert not re.search(r'Safety (?:trial: how to make this piece page \d+ )?(?:Step \d|Not confirmed)', text), 'empty heading'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
