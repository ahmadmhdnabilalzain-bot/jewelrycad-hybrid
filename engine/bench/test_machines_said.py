"""The sign-off says on the record and the spec sheet how many machines accept a piece and why most refuse.

    PYTHONPATH=engine .venv/bin/python -P engine/bench/test_machines_said.py

Planted from the link bracelet: printers fell from 9 of 10 to 5 of 10 and the sign-off stayed green; the "no" stood
only in the JSON table.
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import seats  # noqa: E402
from bench import checklist, machines  # noqa: E402

GAP = 'gap 0.08 mm at [1.0, 2.0, 3.0] is under {} mm (2 x the pixel)'
WALL = 'wall 0.20 mm at [9.0, 9.0, 9.0] is under {} mm (maker claim)'


def yes() -> dict:
    return {'answer': 'yes', 'why': []}


def no(*why) -> dict:
    return {'answer': 'no', 'why': list(why)}


def table() -> dict:
    """Ten printers, five say no (four for the gap), and ten casting machines, one says no."""
    names = list(machines.pattern_machines())
    printers = {n: yes() for n in names}
    for n in names[:4]:
        printers[n] = no(GAP.format(0.13))
    printers[names[4]] = no(WALL.format(0.3))
    casters = {m['id']: yes() for m in machines.casting_data()['machines']}
    casters[next(iter(casters))] = no(WALL.format(0.3))
    patterns = {p['pattern'] for p in machines.pattern_machines().values()}
    return {'printers': printers, 'casters': casters, 'casting_process': {p: yes() for p in patterns}}


def test_the_note_counts_the_machines_and_names_the_one_reason_with_its_place():
    n = len(machines.pattern_machines())
    said = machines.said(table())
    assert f'{n - 5} of {n} printers and 9 of 10 casting machines accept' in said, said
    assert 'gap 0.08 mm at [1.0, 2.0, 3.0]' in said and '4 of the 6' in said, said
    assert 'wall' not in said, said


def test_a_piece_every_machine_takes_is_said_so():
    every = table()
    every['printers'] = {n: yes() for n in every['printers']}
    every['casters'] = {n: yes() for n in every['casters']}
    n = len(every['printers'])
    assert machines.said(every) == f'machines: {n} of {n} printers and 10 of 10 casting machines accept this piece.'


def slit_band() -> trimesh.Trimesh:
    """A plain band with a 0.1 mm slit across its outside: coarse printers close it."""
    band = trimesh.creation.annulus(r_min=8.675, r_max=10.2, height=4.0, sections=256)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    slit = trimesh.creation.box((0.1, 2.0, 1.6)).apply_translation((0, 0, 10.2))
    cut = seats.trimesh_to_manifold(band) - seats.trimesh_to_manifold(slit)
    return seats.manifold_to_trimesh(cut)


def test_the_sign_off_says_it_on_the_record_and_on_the_spec_sheet():
    with tempfile.TemporaryDirectory() as t:
        rep = checklist.sign_off(slit_band(), [], checklist.Order('ring', '18k', inner_diameter_mm=17.35, design='slit'),
                                 Path(t) / 'out', photo_stones=[])
        sheet = checklist._sheet_text(rep['files']['pdf'])
    refused = [n for n, a in rep['machines']['printers'].items() if a['answer'] == 'no']
    assert refused, 'the planted slit must be refused by some printer'
    line = machines.said(rep['machines'])
    assert line in rep['notes'], rep['notes']
    assert f"{len(machines.usable_printers(rep['machines']))} of" in line and ' at [' in line, line
    assert ' '.join(line.split()) in ' '.join(sheet.split()), sheet


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
