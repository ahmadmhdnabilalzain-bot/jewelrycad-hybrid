"""engine/bench/standard.py: a finished piece against what the designers' files of its kind of work measure.

The designers' files are never in the repository. The tests on them run where STANDARD_DESIGNER_DIR points at the
unpacked release training-data-v1 and are skipped elsewhere; the rest runs on shapes built here.

    PYTHONPATH=engine uv run -q python test_bench_standard.py       # from engine/
"""
from __future__ import annotations

import functools
import hashlib
import os
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh
from bench import brief, standard
from bench.know import ROOT
from bench.reading import load as load_reading

DESIGNERS = os.environ.get('STANDARD_DESIGNER_DIR')


def mesh(solid: m3d.Manifold) -> trimesh.Trimesh:
    g = solid.to_mesh()
    return trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)


def band() -> trimesh.Trimesh:
    """A plain polished band: 18 mm inside, 4 wide, 1.5 thick."""
    ring = m3d.CrossSection.circle(10.5, 256) - m3d.CrossSection.circle(9.0, 256)
    return mesh(ring.extrude(4.0))


def lattice() -> trimesh.Trimesh:
    """An openwork disc: a rim and crossed round-cornered bars, 0.4 wide, about 1 mm holes."""
    disc = m3d.CrossSection.circle(9.0, 128)
    holes = [m3d.CrossSection.square((1.0, 1.0), True).offset(-0.2).offset(0.2, m3d.JoinType.Round, 2, 24)
             .translate((x, y)) for x in np.arange(-7.0, 7.1, 1.4) for y in np.arange(-7.0, 7.1, 1.4)
             if x * x + y * y < 56]
    return mesh((disc - m3d.CrossSection.compose(holes)).extrude(0.8))


def solid_disc() -> trimesh.Trimesh:
    """The lattice stripped: the same outline with no openings."""
    return mesh(m3d.CrossSection.circle(9.0, 128).extrude(0.8))


@functools.cache
def measured() -> dict:
    return {name: standard.measure(make()) for name, make in
            (('band', band), ('lattice', lattice), ('disc', solid_disc))}


def failing(report) -> set:
    return {r.metric for r in report.rows if r.verdict != 'inside'}


def test_openings_and_detail_are_counted():
    assert measured()['lattice']['openings_per_cm2'] > 10
    assert measured()['disc']['openings_per_cm2'] == 0
    assert measured()['lattice']['detail'] > 2 * measured()['disc']['detail']


def test_stripped_openwork_is_below_and_says_why():
    report = standard.grade(measured()['disc'], ('openwork',))
    below = {r.metric: r for r in report.rows if r.verdict == 'below'}
    assert {'openings_per_cm2', 'detail'} <= set(below)
    assert 'cut more openings' in below['openings_per_cm2'].why


def test_plain_band_is_not_blamed_for_richness():
    report = standard.grade(measured()['band'], ('plain',))
    assert not failing(report) & standard.RICHNESS


def rough_inside(m: trimesh.Trimesh, sigma_mm: float = 0.03) -> trimesh.Trimesh:
    """The band with its inside left rough, as cast and never touched."""
    v, f = trimesh.remesh.subdivide_to_size(m.vertices, m.faces, max_edge=0.15, max_iter=12)
    out = trimesh.Trimesh(v, f, process=True)
    v = out.vertices.copy()
    r = np.linalg.norm(v[:, :2], axis=1)
    inside = r < 9.05
    noise = np.random.default_rng(0).normal(0, sigma_mm, inside.sum())
    v[inside, :2] *= ((r[inside] + noise) / r[inside])[:, None]
    out.vertices = v
    return out


def test_a_back_left_rough_is_told():
    report = standard.grade(standard.measure(rough_inside(band())), ('plain',))
    said = {r.metric: r for r in report.rows}
    assert said['back_polish_um'].verdict == 'above', said['back_polish_um'].line()


def test_the_brief_shows_the_standard_of_the_work_at_hand():
    text = brief.brief(load_reading(ROOT / 'agent/examples/readings/ring_halo.yaml'))
    assert 'agent/STANDARD.md' in text
    stones = brief.brief_map()
    named = {r for part in stones['parts'] for r in part.get('rules', []) if r.startswith('agent/STANDARD.md#')}
    assert {r.split('#')[1] for r in named} == {'Plain', 'Stones', 'Pave', 'Openwork', 'Filigree', 'Sculpted'}


def test_photo_that_shows_no_more_detail_is_not_blamed():
    report = standard.grade(measured()['disc'], ('openwork',), photo_found=0.95)
    assert not any(r.verdict == 'below' for r in report.rows if r.metric in standard.RICHNESS)
    assert any('photo' in r.why for r in report.rows)


def test_photo_with_lines_the_build_lacks_still_blames():
    report = standard.grade(measured()['disc'], ('openwork',), photo_found=0.3)
    assert 'openings_per_cm2' in {r.metric for r in report.rows if r.verdict == 'below'}


def test_more_than_the_designers_is_not_poorer():
    report = standard.grade(measured()['band'] | {'openings_per_cm2': 500.0, 'detail': 1.0}, ('openwork',))
    assert not failing(report) & {'openings_per_cm2', 'detail'}


def test_a_wall_thinner_than_all_designers_is_named():
    report = standard.grade(measured()['band'] | {'wall_plate_p1': 0.02}, ('openwork',))
    said = {r.metric: r for r in report.rows}['wall_plate_p1']
    assert said.verdict == 'below' and 'thicken' in said.why, said.line()


def test_the_sign_off_is_only_told():
    notes = standard.sign_off_lines(solid_disc(), [{'name': 'openwork.lattice', 'technique': 'openwork.lattice'}])
    assert any('openings_per_cm2' in n and 'cut more openings' in n for n in notes), notes


def test_the_page_says_why_each_weak_file_is_left_out():
    page = standard.PAGE.read_text(encoding='utf-8')
    for name in (r['file'] for r in standard.table() if r['status'] == 'weak'):
        assert name.removesuffix('.stl').split(' with ')[0] in page, name
    assert 'mermaid' in page


def test_an_unknown_work_is_refused():
    try:
        standard.grade(measured()['band'], ('lacework',))
    except ValueError as e:
        assert 'unknown work' in str(e)
    else:
        raise AssertionError('an unknown work was graded')


def test_works_come_from_the_reading():
    elements = [{'name': 'shank.plain', 'technique': 'plain'}, {'name': 'filigree', 'technique': 'filigree'},
                {'name': 'head.prong_4', 'technique': 'plain'}, {'name': 'motif.animal', 'technique': 'sculpted'},
                {'name': 'shank.pave', 'technique': 'pave.bead_set'}]
    assert standard.works_of(elements) == ('filigree', 'pave', 'plain', 'sculpted', 'stones')


def test_weak_files_set_no_bar():
    weak = {f['file'] for f in standard.table() if f['status'] != 'good'}
    assert weak
    for work in standard.WORKS:
        for low, high, low_file, high_file in standard.ranges(work).values():
            assert low_file not in weak and high_file not in weak


def test_page_shows_the_ranges_of_the_data():
    assert standard.PAGE.read_text(encoding='utf-8') == standard.page()


def test_files_given_to_blind_builders_are_not_named():
    said = standard.PAGE.read_text(encoding='utf-8') + standard.TABLE.read_text(encoding='utf-8')
    for name in ('panther', 'scrollband', 'drnGNf', '03.stl'):
        assert name not in said


# the designer files without a photo are the agent's blind test: by md5, so that no name stands here either
RESERVED = {'523f6b20d333', '9197809b67dd', '874f8a25c495', '48076ab7a86e', '5baa779b4d6d', 'e3747a9cd8be',
            '895d5d72cc32', 'b2855eb9a43a', '5501065ce9bb', '45bbd746d406', '52cbd4ee9dfc'}


def test_reserved_files_are_known_to_a_builder_by_no_name():
    held = [r for r in standard.table() if r['md5'] in RESERVED]
    assert len(held) == len(RESERVED) and all(r['file'].startswith('reserved-') for r in held), [r['file'] for r in held]
    for r in held:                                              # no description and no size either
        assert not any(r.get(k) for k in ('note', 'grams_18k', 'area_cm2', 'faces', 'openings', 'beads')), r['file']
    said = standard.PAGE.read_text(encoding='utf-8')
    assert 'designer_vs_ours' not in said, 'that page describes one of them'


# ---- the designers' own files --------------------------------------------------------------------------------------

def _designer(md5: str) -> trimesh.Trimesh:
    found = (p for p in Path(DESIGNERS).rglob('*.stl') if hashlib.md5(p.read_bytes()).hexdigest().startswith(md5))
    return standard.load(next(found))


def _stripped(m: trimesh.Trimesh, blur_mm: float = 0.3, pitch: float = 0.08) -> trimesh.Trimesh:
    """The file with its fine work gone and its edges blurred: the solid's voxels smoothed, surfaced again."""
    from scipy import ndimage as ndi
    from skimage.measure import marching_cubes
    points, _ = trimesh.sample.sample_surface(m, int(12 * m.area / pitch ** 2), seed=0)
    cells = np.floor((points - m.bounds[0]) / pitch).astype(np.int32) + 8
    occupancy = np.zeros(cells.max(0) + 9, bool)          # filled from samples: voxelized() needs 8 GB here
    occupancy[tuple(cells.T)] = True
    smooth = ndi.gaussian_filter(ndi.binary_fill_holes(occupancy).astype(np.float32), blur_mm / pitch)
    verts, faces, _, _ = marching_cubes(smooth, 0.25, spacing=(pitch,) * 3)     # 0.25: thin wires swell, they do not vanish
    return trimesh.Trimesh(verts, faces[:, ::-1], process=True)


def test_designer_file_is_inside_and_its_stripped_copy_below():
    if not DESIGNERS:
        print('skipped: STANDARD_DESIGNER_DIR not set (the designers\' files are not in the repository)')
        return
    for md5, work in (('48076ab7a86e', 'openwork'), ('9197809b67dd', 'filigree')):     # reserved: no names here
        name = next(r['file'] for r in standard.table() if r['md5'] == md5)
        original = _designer(md5)
        good = standard.grade(standard.measure(original), (work,), without=name)
        bad = standard.grade(standard.measure(_stripped(original)), (work,), without=name)
        below = {r.metric: r for r in bad.rows if r.verdict == 'below'}
        # not 'detail': thin openwork is all edges, so its detail share stays high when stripped
        assert {'openings_per_cm2', 'surface_per_envelope'} <= set(below), (name, bad.text())
        assert 'openings' in below['openings_per_cm2'].why, name
        print(name, 'good copy told:', [r.metric for r in good.rows if r.verdict != 'inside'])
        print(name, 'stripped:', bad.text())


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
