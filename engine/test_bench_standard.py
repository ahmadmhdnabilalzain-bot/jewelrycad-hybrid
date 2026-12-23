"""engine/bench/standard.py: a finished piece against what the designers' files of its kind of work measure.

The designers' files are never in the repository. The tests on them run where STANDARD_DESIGNER_DIR points at the
unpacked release training-data-v1 and are skipped elsewhere; the rest runs on shapes built here.

    PYTHONPATH=engine uv run -q python test_bench_standard.py       # from engine/
"""
from __future__ import annotations

import functools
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
    assert 'openings' in below['openings_per_cm2'].why
    assert any('openings_per_cm2' in s for s in report.stops)


def test_openwork_is_not_stopped():
    assert not standard.grade(measured()['lattice'], ('openwork',)).stops


def test_bold_openwork_with_few_large_windows_is_not_stopped():
    """No designer file is this bold: fewer openings than theirs is told, never a stop."""
    disc = m3d.CrossSection.circle(9.0, 128)
    windows = [m3d.CrossSection.circle(3.0, 64).translate((x, y)) for x in (-4.0, 4.0) for y in (-4.0, 4.0)]
    bold = standard.measure(mesh((disc - m3d.CrossSection.compose(windows)).extrude(0.8)))
    report = standard.grade(bold, ('openwork',))
    assert {r.metric: r.verdict for r in report.rows}['openings_per_cm2'] == 'below'
    assert not report.stops, report.stops


def test_plain_band_is_not_blamed_for_richness():
    report = standard.grade(measured()['band'], ('plain',))
    assert not report.stops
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
    assert not report.stops


def test_the_brief_shows_the_standard_of_the_work_at_hand():
    text = brief.brief(load_reading(ROOT / 'agent/examples/readings/ring_halo.yaml'))
    assert 'agent/STANDARD.md' in text
    stones = brief.brief_map()
    named = {r for part in stones['parts'] for r in part.get('rules', []) if r.startswith('agent/STANDARD.md#')}
    assert {r.split('#')[1] for r in named} == {'Plain', 'Stones', 'Pave', 'Openwork', 'Filigree', 'Sculpted'}


def test_photo_that_shows_no_more_detail_is_not_blamed():
    report = standard.grade(measured()['disc'], ('openwork',), photo_found=0.95)
    assert not report.stops
    assert not any(r.verdict == 'below' for r in report.rows if r.metric in standard.RICHNESS)
    assert any('photo' in r.why for r in report.rows)


def test_photo_with_lines_the_build_lacks_still_blames():
    assert standard.grade(measured()['disc'], ('openwork',), photo_found=0.3).stops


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


def test_no_good_file_left_out_is_stopped():
    """Each good file against the bars of the others: a stop that fires on a designer's file is no stop."""
    false_stops = [(f['file'], work, s) for work in standard.WORKS for f in standard.files(work)
                   for s in standard.grade(f, (work,), without=f['file']).stops]
    assert false_stops == []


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


# ---- the designers' own files --------------------------------------------------------------------------------------

def _designer(name: str) -> trimesh.Trimesh:
    return standard.load(next(Path(DESIGNERS).rglob(name)))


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
    """A stripped copy that keeps some large gaps is told, not stopped (bold openwork is honest): see grade."""
    if not DESIGNERS:
        print('skipped: STANDARD_DESIGNER_DIR not set (the designers\' files are not in the repository)')
        return
    for name, work in (('5 (7).stl', 'openwork'), ('1 KOCANLi.stl', 'filigree')):
        original = _designer(name)
        good = standard.grade(standard.measure(original), (work,), without=name)
        assert not good.stops, (name, good.stops)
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
