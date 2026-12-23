"""bench.signet: a signet ring whose flat table takes initials or a crest.

    python test_bench_signet.py          # from engine/, no Blender, no network
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np
import shapely
import trimesh
from PIL import Image, ImageDraw

import export
from bench import checklist, detail, facets, rectify, relief, signet, words

ID, TABLE = 18.0, (12.0, 10.0)                       # finger hole; table round the finger x along it (rg112: 12.5 x 10)


def test_a_round_finger_hole_a_flat_table_and_one_body():
    metal, table = signet.ring(ID, TABLE)
    assert metal.is_watertight and metal.body_count == 1 and metal.volume > 0
    r = np.hypot(metal.vertices[:, 0], metal.vertices[:, 2])
    assert abs(r.min() - ID / 2) < 0.02, r.min()
    assert abs(metal.bounds[1][2] - table.z) < 0.01
    top = metal.area_faces[(metal.face_normals[:, 2] > 0.999) & (metal.triangles_center[:, 2] > table.z - .01)].sum()
    oval = _drawn('oval', *TABLE).area
    assert 0.99 * oval < top < 1.01 * oval, (top, oval)               # the oval and nothing of the shoulders
    low = metal.vertices[np.abs(metal.vertices[:, 0]) < 0.3]
    low = low[low[:, 2] < 0]
    assert np.ptp(low[:, 1]) < TABLE[1] / 2, np.ptp(low[:, 1])        # narrow at the palm


def test_every_top_at_the_corners_of_its_range():
    for inner_d in signet.BORE:
        for shape in signet.SHAPES:
            for shoulder, table in zip(('soft', 'ridge', 'flat'), _corners(shape)):
                metal, chart = signet.ring(inner_d, table, shape=shape, shoulder=shoulder)
                what = (inner_d, shape, shoulder, table)
                assert metal.is_watertight and metal.body_count == 1, what
                r = np.hypot(metal.vertices[:, 0], metal.vertices[:, 2])
                assert abs(r.min() - inner_d / 2) < 0.02, what
                top = metal.area_faces[(metal.face_normals[:, 2] > 0.999) & (metal.triangles_center[:, 2] > chart.z - .01)].sum()
                assert abs(top / _drawn(shape, *table).area - 1) < 0.01, (what, top / _drawn(shape, *table).area)
                said = facets.report(metal)
                assert said['turn_p95_deg'] <= said['bar_deg'], (what, said['turn_p95_deg'])


def _corners(shape):
    low, high = signet.TABLE
    return [(low, low), (high, high), (low, low)] if shape == 'round' else [(low, high - 4), (high, high - 2), (high, low)]


def _drawn(shape, wide, long):
    """The table a buyer sees in the photo, written out here: its outline with 0.2 mm corners."""
    a, b = wide / 2, long / 2
    t = np.linspace(-1, 1, 400)
    if shape in ('oval', 'round'):
        turn = np.linspace(0, 2 * np.pi, 800, endpoint=False)
        return shapely.Polygon(np.c_[a * np.cos(turn), b * np.sin(turn)])
    if shape == 'cushion':                                  # a rectangle rounded by 0.3 of its short side
        r = 0.3 * min(wide, long)
        return shapely.box(r - a, r - b, a - r, b - r).buffer(r, quad_segs=64)
    if shape == 'hexagon':
        points = [(a, 0), (a / 2, b), (-a / 2, b), (-a, 0), (-a / 2, -b), (a / 2, -b)]
    elif shape == 'rectangle':
        points = [(a, -b), (a, b), (-a, b), (-a, -b)]
    elif shape == 'marquise':
        side = np.c_[a * t, -b * (1 - t ** 2)]
        points = np.vstack([side, -side[1:-1]])
    elif shape == 'octagon':
        c = 0.3 * min(wide, long)
        points = [(a, c - b), (a, b - c), (a - c, b), (c - a, b), (-a, b - c), (-a, c - b), (c - a, -b), (a - c, -b)]
    else:                                                               # shield: flat on top, pointed below
        left = np.c_[-a * (1 - t[t <= 0] ** 2), b * t[t <= 0]][::-1]
        points = np.vstack([[(a, b), (-a, b)], left, (left * (-1, 1))[::-1][1:]])
    return shapely.Polygon(points).buffer(-0.2, join_style='mitre').buffer(0.2, quad_segs=32)


def _table_edge(metal, chart):
    """The rim of the flat top, as a polygon in (x, y)."""
    top = (metal.face_normals[:, 2] > 0.999) & (metal.triangles_center[:, 2] > chart.z - .001)
    flat = shapely.union_all(shapely.polygons(metal.triangles[top][:, :, :2])).buffer(1e-4).buffer(-1e-4)
    return flat


def test_the_table_is_the_drawn_one_and_the_ring_passes_the_sign_off():
    for shape, table in (('rectangle', (14.0, 10.0)), ('marquise', (8.0, 4.0)), ('shield', (10.0, 12.0)),
                         ('octagon', (12.0, 10.0)), ('oval', (18.0, 16.0)), ('round', (12.0, 12.0)),
                         ('cushion', (14.0, 10.0)), ('hexagon', (18.0, 16.0))):
        metal, chart = signet.ring(ID, table, shape=shape)
        said, drawn = _table_edge(metal, chart), _drawn(shape, *table)
        off = said.exterior.hausdorff_distance(drawn.exterior)
        assert off < 0.05, (shape, table, off)
        assert abs(said.area / drawn.area - 1) < 0.01, (shape, table, said.area / drawn.area)
        order = checklist.Order('ring', inner_diameter_mm=ID, design='signet-' + shape)
        with tempfile.TemporaryDirectory() as out:
            rep = checklist.sign_off(metal, [], order, out, photo_stones=[])
        assert rep['castable'], (shape, table, rep['failing'])


def test_a_top_outside_its_range_is_refused():
    for bad in (dict(table=(6.0, 8.0)), dict(table=(12.0, 24.0)), dict(table=(12.0, 10.0), shape='round'),
                dict(table=(12.0, 10.0), shoulder='wavy')):
        try:
            signet.ring(ID, **bad)
        except ValueError:
            continue
        raise AssertionError(f'{bad} was built')


def test_the_lighter_one_is_opened_from_the_finger():
    solid, _ = signet.ring(ID, (14.0, 12.0))
    light, table = signet.ring(ID, (14.0, 12.0), hollow=True, height=3.4)
    full, _ = signet.ring(ID, (14.0, 12.0), height=3.4)
    assert light.is_watertight and light.body_count == 1 and light.volume < full.volume - 100, (light.volume, full.volume)
    under = light.ray.intersects_location([(0.0, 0.0, 0.0)], [(0.0, 0.0, 1.0)])[0][:, 2].min()
    assert abs(table.z - under - signet.PLATE_MM) < 0.05, table.z - under


def test_initials_are_cut_into_the_table_and_read_back():
    metal, table = signet.ring(ID, TABLE)
    said = words.Words('AZ', 'engraved', 5.0, table)
    cut = words.lay(metal, said)
    assert cut.is_watertight and cut.body_count == 1 and cut.volume < metal.volume - 1
    assert words.problems(cut, (said,), 'AZ') == [], words.problems(cut, (said,), 'AZ')


def test_seal_text_is_mirrored_only_when_the_order_asks():
    metal, table = signet.ring(ID, TABLE)
    said, plain = words.Words('AZ', 'engraved', 5.0, table, mirror=True), words.Words('AZ', 'engraved', 5.0, table)
    cut = words.lay(metal, said)
    assert words.problems(cut, (said,), 'AZ', seal=True) == [], words.problems(cut, (said,), 'AZ', seal=True)
    assert 'mirrored' in words.problems(cut, (said,), 'AZ')[0]                       # the order did not ask
    assert 'read back' in words.problems(cut, (plain,), 'AZ')[0]                     # it is not the plain word
    assert 'not mirrored' in words.problems(words.lay(metal, plain), (plain,), 'AZ', seal=True)[0]
    assert words.remarks((said,)) == ['"AZ" reads mirrored, for wax'] and words.remarks((plain,)) == []


def test_a_wrong_letter_is_refused():
    metal, table = signet.ring(ID, TABLE)
    built = words.Words('AZ', 'engraved', 5.0, table)
    cut = words.lay(metal, built)
    assert 'the order asks for "AK"' in words.problems(cut, (built,), 'AK')[0]       # declared what was built
    claimed = words.Words('AK', 'engraved', 5.0, table)                             # declared what was ordered
    assert 'does not read back' in words.problems(cut, (claimed,), 'AK')[0]


def _delivered(metal) -> trimesh.Trimesh:
    """The STL as the delivery writes it, read back from the file."""
    cast, _ = export.clean_for_stl(metal)
    with tempfile.TemporaryDirectory() as tmp:
        export.export_stl(cast, Path(tmp) / 'signet.stl')
        return trimesh.load(Path(tmp) / 'signet.stl')


def test_the_written_stl_refuses_a_wrong_letter_and_a_missing_mirror():
    metal, table = signet.ring(ID, TABLE)
    right = words.Words('ALE', 'engraved', 3.5, table)
    good = _delivered(words.lay(metal, right))
    assert words.problems(good, (right,), 'ALE') == [], words.problems(good, (right,), 'ALE')
    # one bar short: F cut where E was ordered, the piece claiming the ordered word
    bad = _delivered(words.lay(metal, words.Words('ALF', 'engraved', 3.5, table)))
    assert 'does not read back' in words.problems(bad, (right,), 'ALE')[0]
    # the order asks for a seal and the word was cut the right way round, claimed as mirrored
    seal = words.Words('ALE', 'engraved', 3.5, table, mirror=True)
    assert 'does not read back' in words.problems(good, (seal,), 'ALE', seal=True)[0]
    cut = _delivered(words.lay(metal, seal))
    assert words.problems(cut, (seal,), 'ALE', seal=True) == []


def test_the_cut_letters_pass_the_surface_bar_and_show_from_the_front():
    metal, table = signet.ring(signet.BORE[0], (18.0, 16.0))
    cut = words.lay(metal, words.Words('A', 'engraved', 6.4, table))
    said = facets.report(cut)
    assert said['turn_p95_deg'] <= said['bar_deg'], said
    # a wall seen from above: it leans, neither the table (z up) nor upright (z level)
    walls = (cut.triangles_center[:, 2] < table.z - 0.05) & (cut.triangles_center[:, 2] > table.z - 0.45) \
        & (cut.face_normals[:, 2] > 0.1) & (cut.face_normals[:, 2] < 0.5) & (np.abs(cut.triangles_center[:, 0]) < 6) \
        & (np.abs(cut.triangles_center[:, 1]) < 4)
    assert cut.area_faces[walls].sum() > 3.0, cut.area_faces[walls].sum()

def test_a_crest_read_off_a_photo_is_cut_into_the_table():
    photo = Image.new('RGB', (600, 500), (190, 160, 90))                    # the table seen square on, 50 px/mm
    ImageDraw.Draw(photo).ellipse((225, 175, 375, 325), fill=(70, 50, 20))  # a 3 mm disc in its middle
    s, v = (-6.0, 6.0), (-5.0, 5.0)
    field = [(-4.0, -3.0), (4.0, -3.0), (4.0, 3.0), (-4.0, 3.0)]
    face = rectify.from_corners([(0, 0), (599, 0), (599, 499), (0, 499)], s, v)
    reading = detail.read_shapes(detail.crop(photo, s, v, face=face, field=field, metal='flat'))
    metal, table = signet.ring(ID, TABLE)
    cut = relief.laid(metal, table, relief.Motif((relief.Level('field', field, 0), *reading.levels(-.35))))
    assert cut.is_watertight and cut.body_count == 1
    removed = metal.volume - cut.volume
    assert abs(removed - np.pi * 1.5 ** 2 * .35) < .5, removed


def test_the_order_and_sign_off_refuse_a_wrong_letter_and_pass_the_right_one():
    metal, table = signet.ring(ID, TABLE)
    order = checklist.Order('ring', inner_diameter_mm=ID, design='signet-order', ordered_text='ALE')
    for cut_as, ok in (('ALF', False), ('ALE', True)):
        said = words.Words(cut_as, 'engraved', 3.5, table)
        with tempfile.TemporaryDirectory() as out:
            rep = checklist.sign_off(words.lay(metal, said), [], order, out, photo_stones=[], words=(said,))     # none in the photo
        lettering = [f for f in rep['failing'] if f.startswith('lettering')]
        assert rep['castable'] == ok and bool(lettering) != ok, (cut_as, rep['failing'])


def test_traces_nobody_checked_reach_the_sheet_when_no_remarks_are_given():
    metal, table = signet.ring(ID, TABLE)
    art = Image.new('L', (400, 400), 190)
    ImageDraw.Draw(art).line([(80, 200), (320, 200)], fill=40, width=16)
    face = rectify.from_corners([(0, 0), (399, 0), (399, 399), (0, 399)], (-5, 5), (-5, 5))
    crop = detail.crop(art.convert('RGB'), (-5, 5), (-5, 5), face=face, metal='relief')
    reading = detail.read_lines(crop)                                   # and the builder forgets about it
    order = checklist.Order('ring', inner_diameter_mm=ID, design='signet-unchecked')
    for settled in (False, True):
        if settled:
            reading.checked()                                           # looked at: none of them is a cut
        with tempfile.TemporaryDirectory() as out:
            rep = checklist.sign_off(metal, [], order, out, photo_stones=[])
        assert any('NOT CHECKED' in r for r in rep['remarks']) != settled, (settled, rep['remarks'])


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
