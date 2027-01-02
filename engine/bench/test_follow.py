"""Change one ordered size, build again: the piece follows, or the check says what did not and why.

    PYTHONPATH=engine uv run --no-sync python -P engine/bench/test_follow.py
"""
import tempfile
from pathlib import Path

import channel_band
from bench import follow

SIZES = """- {name: finger, mm: 17.35, source: order}
- {name: thinnest wall, mm: 1.4, source: photo}
- {name: target weight, g: 2.0, source: own, why: a plain band}
"""
# a plain court band with no stones: the finger hole is the ordered size, the section stays in mm
BUILD = """import manifold3d as m3d
from bench import checklist, solids
from bench.piece import Piece
from bench.sizes import size
import seats

BORE = %s
T = size('thinnest wall')


def build(photo):
    r = BORE / 2
    section = m3d.CrossSection.circle(T / 2, 96).scale((1.0, 1.6)).translate((r + T / 2, 0))
    metal = seats.manifold_to_trimesh(section.revolve(360).rotate((90, 0, 0)))
    order = checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=size('finger'), design='band')
    return Piece(metal, [], order, None, [])
"""


def folder(tmp: str, bore: str, sizes: str = SIZES, build: str = BUILD) -> Path:
    d = Path(tmp) / 'piece'
    d.mkdir()
    (d / 'build.py').write_text(build % bore)
    (d / 'sizes.yaml').write_text(sizes)
    return d


def test_the_orders_sizes_are_the_ones_changed_and_by_the_trades_step():
    rows = [{'name': 'finger', 'mm': 17.35}, {'name': 'photo finger', 'mm': 17.35}, {'name': 'length', 'mm': 180},
            {'name': 'stone centre', 'mm': 6.5}, {'name': 'stone melee', 'mm': .9}, {'name': 'claw wire', 'mm': .9},
            {'name': 'light wall', 'mm': .8}]
    assert follow.changes(rows) == [('finger', 17.35, 18.976), ('length', 180.0, 190.0),
                                    ('stone centre', 6.5, 7.0), ('stone melee', .9, 1.0)]


def test_a_number_typed_again_is_found():
    with tempfile.TemporaryDirectory() as tmp:
        said = follow.written_twice(folder(tmp, '17.35'))
        assert len(said) == 1 and 'build.py:7' in said[0] and 'size("finger")' in said[0], said
    with tempfile.TemporaryDirectory() as tmp:
        assert follow.written_twice(folder(tmp, "size('finger')")) == []
    with tempfile.TemporaryDirectory() as tmp:      # the radius is the same number again
        assert 'finger / 2' in follow.written_twice(folder(tmp, '2 * 8.675'))[0]


def test_a_small_number_is_a_stone_only_under_a_stones_name():
    with tempfile.TemporaryDirectory() as tmp:
        d = folder(tmp, "size('finger')", SIZES + '- {name: stone melee, mm: 0.9, source: photo}\n',
                   BUILD + 'OUTLINE = [(0.45, 0.9), (0.38, 0.95)]\n')
        assert follow.written_twice(d) == [], 'a corner of an outline is not the stone'
        (d / 'build.py').write_text(BUILD % "size('finger')" + 'PAVE_D = 0.9\n')
        assert 'size("stone melee")' in follow.written_twice(d)[0]


def test_an_order_with_a_typed_size_and_a_camera_that_reads_the_ordered_one():
    with tempfile.TemporaryDirectory() as tmp:
        text = BUILD.replace("inner_diameter_mm=size('finger')", 'inner_diameter_mm=17.0')
        assert any('Order(inner_diameter_mm=' in s for s in follow.written_twice(folder(tmp, "size('finger')", build=text)))
    with tempfile.TemporaryDirectory() as tmp:
        text = BUILD + "\ndef cam(mask):\n    return camera.fit_ring(mask, BORE, (0, 0), (0, 1))\n"
        said = follow.written_twice(folder(tmp, "size('finger')", build=text))
        assert len(said) == 1 and 'photo finger' in said[0], said


def test_a_ring_that_takes_its_size_follows_and_one_that_typed_it_does_not():
    with tempfile.TemporaryDirectory() as tmp:
        rows = follow.follow(folder(tmp, "size('finger')"), None, Path(tmp) / 'out')
        assert [r['row'] for r in rows] == ['finger'] and rows[0]['failures'] == [], rows
    with tempfile.TemporaryDirectory() as tmp:
        rows = follow.follow(folder(tmp, '17.35'), None, Path(tmp) / 'out')
        said = ' | '.join(rows[0]['failures'])
        assert 'nothing moved' in said and 'size' in said, rows


def test_the_link_pitch_comes_from_the_ordered_length():
    """Length less the clasp over the number of links, the number that keeps the pitch nearest the photo's."""
    for length, links in ((160.0, 25), (170.0, 26), (180.0, 28), (190.0, 30), (200.0, 31)):
        n, pitch = follow.links_for(length, 5.765, 18.59)
        assert n == links and abs(n * pitch + 18.59 - length) < 1e-9 and abs(pitch / 5.765 - 1) < 0.03, (length, n, pitch)
    try:
        follow.links_for(30.0, 9.0, 16.0)
    except ValueError as e:
        assert 'link' in str(e) and 'clasp' in str(e)
    else:
        raise AssertionError('a length that no whole number of links makes was accepted')


def test_the_sheet_says_which_sizes_follow_and_forgets_when_the_build_changes():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / 'build.py').write_text('a = 1\n')
        assert follow.said(folder) == (), 'a sheet claimed a check nobody ran'
        follow.record(folder, [{'row': 'finger', 'old': 17.35, 'new': 18.976, 'failures': []},
                               {'row': 'stone', 'old': 1.5, 'new': 1.6, 'failures': ['band.width 0.7 < 0.8']}], [])
        line = ' '.join(follow.said(folder))
        assert 'follows: finger' in line and 'not: stone' in line and 'never scale' in line, line
        (folder / 'build.py').write_text('a = 2\n')
        assert 'changed since' in ' '.join(follow.said(folder))


def test_a_full_eternity_lays_its_stones_anew_on_a_new_size():
    small = channel_band.build(16.51, 'round', 2.0, 2.0, 1, True)[1]
    large = channel_band.build(18.14, 'round', 2.0, 2.0, 1, True)[1]
    assert len(large) > len(small) and large[0].dims == small[0].dims


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
