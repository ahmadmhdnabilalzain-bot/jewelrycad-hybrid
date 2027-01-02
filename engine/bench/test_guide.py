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


def made(drawing=DRAWING, stones=(), extra=None, per_page=False):
    mesh = lambda s: seats.manifold_to_trimesh(s)
    low, high = m3d.Manifold.cube([8, 8, 3], True), m3d.Manifold.cube([5, 5, 2], True).translate([0, 0, 2.5])
    wire = m3d.Manifold.cylinder(10, 0.5, 0.5, 16).translate([0, 0, 3.5])
    order = checklist.Order('earrings', '21k', design='trial', joint='soldered')
    piece = SimpleNamespace(order=order, metal=mesh(low + high), parts=(('seat', mesh(low)), ('crown', mesh(high))),
                            castings=(), findings=((HOOK, mesh(wire)),), stones=list(stones), assembly=None, fills=(), plated=())
    making = {'version': 1, 'make': 2, 'names': {'seat': 'the seat', 'crown': 'the crown', HOOK: 'the ear hook'},
              'joins': [{'put': 'crown', 'into': 'seat', 'how': 'solder', 'grade': 'hard', 'where': 'on the flat'}],
              'drawings': {HOOK: drawing} if drawing else {}}
    making.update(extra or {})
    with tempfile.TemporaryDirectory() as d:
        got = guide.write(piece, making, Path(d) / 'trial_how_to_make.pdf')
        text = subprocess.run(['pdftotext', str(got['path']), '-'], capture_output=True, text=True, check=True).stdout
    return (text.split('\f'), None) if per_page else (got, ' '.join(text.split()))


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
    assert '8 min working time' not in text and 'see the investment maker sheet: ______' in text, 'which sheet, and a blank'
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


def test_the_sign_off_writes_the_guide_beside_the_spec_sheet_which_points_to_it():
    low = m3d.Manifold.cube([8, 8, 3], True)
    high = m3d.Manifold.cube([5, 5, 2], True).translate([0, 0, 2.5])
    order = checklist.Order('pendant', design='trial', joint='soldered')
    parts = (('seat', seats.manifold_to_trimesh(low)), ('crown', seats.manifold_to_trimesh(high)))
    with tempfile.TemporaryDirectory() as d:
        rep = checklist.sign_off(seats.manifold_to_trimesh(low + high), [], order, d, photo_stones=[], parts=parts)
        read = lambda f: ' '.join(subprocess.run(['pdftotext', f, '-'], capture_output=True, text=True, check=True).stdout.split())
        path = Path(rep['files']['how_to_make'])
        assert path == Path(d) / 'trial_how_to_make.pdf' and path.is_file()
        sheet, text = read(rep['files']['pdf']), read(path)
        assert path.name in ''.join(sheet.split()), 'the spec sheet names the guide'
        for name in ('stl_seat', 'stl_crown'):
            assert ''.join(Path(rep['files'][name]).name.split()) in ''.join(text.split()), name
    assert not [x for x in rep['failing'] if 'how_to_make' in x], rep['failing']
    assert [n for n in rep['notes'] if n.startswith('working guide:')], 'what the guide lacks is said in the notes'


def colours(img) -> set:
    return {c for _, c in img.getcolors(1 << 20)}


def seam_shows(img) -> int:
    """Pixels of the seam colour, at any shade."""
    return sum(n for n, (r, g, b) in img.getcolors(1 << 20) if r > 60 and g < r // 2 and b < r // 2)


def test_each_join_has_its_own_picture_of_the_two_parts_with_the_seam_coloured():
    low = seats.manifold_to_trimesh(m3d.Manifold.cube([8, 8, 3], True))
    high = seats.manifold_to_trimesh(m3d.Manifold.cube([5, 5, 2], True).translate([0, 0, 2.5]))
    before, after, touching = guide.join_pictures(high, low)
    assert touching and seam_shows(before) > 200 and seam_shows(after) > 50, (seam_shows(before), seam_shows(after))
    far = seats.manifold_to_trimesh(m3d.Manifold.cube([2, 2, 2], True).translate([0, 0, 20]))
    assert not guide.join_pictures(far, low)[2], 'parts that do not touch in the model are said, not coloured'
    _, text = made()
    assert 'Join 1: solder the crown into the seat' in text and 'before' in text and 'after' in text
    got, _ = made()
    assert not [m for m in got['missing'] if 'Solder and laser' in m or 'Fit dry' in m], got['missing']


def pages(making_extra=None) -> list:
    got, _ = made(extra=making_extra, per_page=True)
    return got


def test_the_worker_s_text_has_no_source_codes_no_brands_and_nothing_this_piece_has_not():
    _, text = made()
    worker = text.split(guide.WORDS['sources'])[0]
    assert not re.search(r'\[[a-z]+_[a-z0-9_]+', text), 'a source code'
    for word in ('Flashforge', 'Ultra-Vest', 'platinum', 'Platinum', 'Try each stone', 'stones in place', 'stone cast in'):
        assert word not in worker, (word, worker[max(worker.find(word) - 80, 0):][:160])
    assert 'Check no steel' in worker, 'a line about something else too is kept'
    assert 'on the :' not in worker and 'beads on the casting' in worker, 'an ordinary word is no maker name'
    assert not re.search(r'\b(14|18|22)k\b', worker), 'another karat'
    assert 'white gold' not in worker and 'palladium' not in worker and 'rose' not in worker, 'another colour'
    assert '21k yellow gold: see the alloy sheet: ______' in worker, 'no figure for this karat: the blank to fill'
    assert 'investment (set' in worker, 'the space before the time'
    assert 'clean and white' in worker, 'a white that is no gold'


def test_the_title_is_the_piece_s_name_each_step_starts_a_page_and_the_files_stand_under_the_table():
    sheets = pages({'title': 'Gulf earring'})
    assert 'How to make this piece: Gulf earring trial' in ' '.join(sheets[0].split())
    for sheet in sheets:
        starts = re.findall(r'^Step \d+\. ', sheet, re.M)
        if starts:
            assert len(starts) == 1 and sheet.lstrip().startswith(starts[0]), sheet[:200]
    table = next(s for s in sheets if 'Grams' in s)
    assert table.index('the ear hook') < table.index(guide.WORDS['files']) < table.index('.stl')


def test_an_entry_of_the_other_weight_is_not_in_this_guide():
    join = [{'put': 'crown', 'into': 'seat', 'how': 'solder', 'grade': 'hard', 'where': 'on the flat', 'only': 'light'}]
    got, text = made(extra={'joins': join})
    assert 'Join 1' not in text and 's21_solder_and_laser' not in got['steps'], got['steps']


def test_each_casting_is_pictured_as_it_stands_on_the_plate():
    got, text = made()
    assert not [m for m in got['missing'] if 'Place the parts' in m], got['missing']
    assert '1: the seat, 8.0 x 8.0 x 3.0 mm (3.0 high)' in text and '2: the crown, 5.0 x 5.0 x 2.0 mm (2.0 high)' in text, text
    lies = guide.stood(seats.manifold_to_trimesh(m3d.Manifold.cylinder(9, 1, 1, 16).rotate([90, 0, 0])))
    assert abs(lies.bounds[0][2]) < 1e-6 and lies.extents[2] < 2.1, 'the long way lies along the plate'


def test_every_step_of_the_steps_file_has_a_picture_of_its_own_or_of_the_piece():
    book = yaml.safe_load(guide.STEPS.read_text(encoding='utf-8'))
    of_the_piece = {'s02_place_on_plate', 's19_fit_dry', 's21_solder_and_laser', 's07_rubber_mould_and_wax'}
    bare = [s['id'] for s in book['steps'] if s['id'] not in guide.PICTURES and s['id'] not in of_the_piece]
    assert not bare, bare
    for ident, draw in guide.PICTURES.items():
        assert len(colours(draw([]))) > 1, ident
    got, text = made()
    assert not [m for m in got['missing'] if 'no picture' in m], got['missing']


def test_what_no_source_gives_yet_keeps_the_guide_not_complete():
    got, text = made()
    assert [m for m in got['missing'] if 'feeders' in m] and [m for m in got['missing'] if 'gram of wax' in m], got['missing']
    assert 'NOT COMPLETE' in text


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
