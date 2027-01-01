"""engine/handed_over.py: the pictures of a handed-over piece ask every seat the piece records for its stone.

The STL keeps no record of where its seats were cut, so a picture drawn from it alone checked none: a stone left out
showed as a bare seat and passed. The drawing is not run here (no Blender): only the seat check it makes first.

    cd engine && PYTHONPATH=$PWD python -P test_handed_over_seats.py
"""
import json
import tempfile
from pathlib import Path

import numpy as np
import trimesh

import handed_over as H
import render as R
import seats as S
from jeweller import handover


def two_collets() -> tuple[trimesh.Trimesh, list]:
    """A bar with a collet at each end, and the two stones."""
    bar = trimesh.creation.box((12.0, 5.0, 2.0))
    sets = [S.collet_setting(2.5, S.frame_at([x, 0.0, 0.9], [0, 0, 1], [1, 0, 0])) for x in (-3.0, 3.0)]
    metal = S.apply_settings(bar, sets)
    return metal, [R.stone_from_solid(g) for g in S.stone_solids(sets)]


def job(root: Path, metal, stones, record) -> Path:
    """The least of a handed-over folder that `render` reads."""
    folder = root / 'handover/try_1/standard'
    folder.mkdir(parents=True)
    metal.export(folder / 'piece.stl')
    (folder / 'piece.3dm').write_bytes(b'')
    rows = [{'shape': s.shape, 'size_mm': list(s.dims), 'position': list(s.position), 'direction': list(s.direction),
             'x_axis': s.x_axis} for s in stones]
    (folder / 'manifest.json').write_text(json.dumps({'stone_placements': rows}), encoding='utf-8')
    if record is not None:
        handover.keep_seats(folder, record)
    told = {'accepted': True, 'files': {'stl': 'piece.stl', 'manifest': 'manifest.json', '3dm': 'piece.3dm'}}
    (root / 'handover/try_1/handover.json').write_text(json.dumps(told), encoding='utf-8')
    (root / 'result.json').write_text(json.dumps({'status': 'delivered', 'folder': 'try_1'}), encoding='utf-8')
    (root / 'order.json').write_text(json.dumps({'kind': 'pendant', 'karat': '18k'}), encoding='utf-8')
    return root


def asked(job_dir: Path) -> dict:
    """The seat report of the pictures `render` would draw, by the renderer's own first step."""
    seen = {}

    def render_job(mesh, gems, out, **k):
        out.mkdir(parents=True)
        seen.update(R.job_piece(mesh, gems, k['metal'], k['karat'], kind=k['kind'], seats=k['seats'],
                                invent_stones=k['invent_stones'], conventional=k['conventional']).seats)

    real = R.render_job, R.inlays_from_3dm
    R.render_job, R.inlays_from_3dm = render_job, lambda path: []
    try:
        H.render(job_dir)
    finally:
        R.render_job, R.inlays_from_3dm = real
    return seen


def test_a_recorded_seat_without_its_stone_is_said(root: Path):
    metal, stones = two_collets()
    assert len(metal.metadata['seats']) == 2, metal.metadata['seats']
    whole = asked(job(root / 'whole', metal, stones, metal))
    assert whole['empty_seats'] == 0 and not whole['faults'] and 'record_line' not in whole, whole
    bare = asked(job(root / 'bare', metal, stones[:1], metal))
    assert bare['empty_seats'] == 1, bare
    print('ok test_a_recorded_seat_without_its_stone_is_said')


def test_a_piece_that_records_no_seat_says_so(root: Path):
    metal, stones = two_collets()
    for name, record in (('old_hand_over', None), ('built_by_hand', trimesh.Trimesh(metal.vertices, metal.faces))):
        seen = asked(job(root / name, metal, stones, record))
        assert 'no seat' in seen.get('record_line', ''), (name, seen)
    print('ok test_a_piece_that_records_no_seat_says_so')


def test_a_shut_lockets_seats_go_home_with_the_lid(root: Path):
    from cad import locket
    case = trimesh.creation.box((10.0, 10.0, 2.0))
    lid = trimesh.creation.box((10.0, 10.0, 1.0))
    lid.apply_translation((0.0, 0.0, 5.0))                    # laid 3 mm clear of the case for the caster
    both = trimesh.util.concatenate([case, lid])
    pose = lambda z: np.array([[1.0, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, z]])
    both.metadata['seats'] = [(('bezel', 'round', 2.0, 2.0, ()), pose(z)) for z in (1.0, 5.5)]
    heights = [round(float(p[2, 3]), 3) for _, p in locket.shut(both, 3.0).metadata['seats']]
    assert heights == [1.0, 2.5], heights
    print('ok test_a_shut_lockets_seats_go_home_with_the_lid')


def main():
    with tempfile.TemporaryDirectory() as d:
        test_a_recorded_seat_without_its_stone_is_said(Path(d) / 'a')
        test_a_piece_that_records_no_seat_says_so(Path(d) / 'b')
        test_a_shut_lockets_seats_go_home_with_the_lid(Path(d) / 'c')


if __name__ == '__main__':
    main()
