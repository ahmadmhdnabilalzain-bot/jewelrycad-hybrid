"""bench.start: from a photo and an order to a first build.py whose solids lie on the outlines.

    uv run --no-sync python engine/bench/test_start.py          # no Blender, under a minute
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import yaml
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import start  # noqa: E402


def job(folder: Path, order: dict) -> Path:
    """A cut-out photo of a flat ring, 400 px across with a 300 px hole, and a round boss above it."""
    im = Image.new('RGBA', (600, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((100, 200, 500, 600), fill=(210, 170, 80, 255))
    d.ellipse((150, 250, 450, 550), fill=(0, 0, 0, 0))
    d.ellipse((240, 130, 360, 250), fill=(210, 170, 80, 255))
    im.save(folder / 'photo.png')
    (folder / 'order.json').write_text(json.dumps(order))
    return folder


def run_build(folder: Path):
    space = {'__file__': str(folder / 'build.py'), '__name__': 'piece_build'}
    exec(compile((folder / 'build.py').read_text(), 'build.py', 'exec'), space)
    return space['build'](folder / 'photo.png')


def test_a_first_run_writes_a_build_that_lies_on_the_outline():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        got = start.start(folder)
        assert abs(got['mm_per_px'] - 17.0 / 300) < .001 and got['question'] is None, got    # the hole gave the scale
        for name in ('build.py', 'start.md', 'start.png', 'elements.yaml', 'cutout.png'):
            assert (folder / name).is_file(), name
        assert got['regions']['overlap'] > .93, got['regions']
        piece = run_build(folder)
        assert piece.metal.is_watertight and np.ptp(piece.metal.bounds, axis=0)[0] - 400 * 17 / 300 < .5 and np.ptp(piece.metal.bounds, axis=0)[0] - 400 * 17 / 300 > -.5


def test_elements_become_named_parts_each_on_its_own_outline():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        ring = [[300 + 175 * np.cos(a), 400 + 175 * np.sin(a)] for a in np.linspace(0, 2 * np.pi, 40)]
        boss = [[300 + 60 * np.cos(a), 190 + 60 * np.sin(a)] for a in np.linspace(0, 2 * np.pi, 30)]
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [
            {'name': 'band', 'shape': 'wire', 'points': np.round(ring, 1).tolist(), 'width_px': 50},
            {'name': 'boss', 'shape': 'dome', 'points': np.round(boss, 1).tolist(), 'height_mm': 2.0}]}))
        got = start.start(folder)
        assert [p['name'] for p in got['parts']] == ['band', 'boss']
        assert got['regions']['overlap'] > .93 and got['regions']['worst_mm'] < .6, got['regions']
        text = (folder / 'build.py').read_text()
        assert 'def part_band' in text and 'def part_boss' in text and "Part('boss'" in text


def test_without_any_dimension_the_question_comes_first():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'pendant'})
        got = start.start(folder)
        assert 'dimension' in got['question']
        assert (folder / 'start.md').read_text().split('\n')[2].startswith('**Ask first')


def test_an_edited_build_is_not_overwritten_and_a_bad_element_is_named():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        start.start(folder)
        (folder / 'build.py').write_text((folder / 'build.py').read_text() + '\n# my work\n')
        got = start.start(folder)
        assert '# my work' in (folder / 'build.py').read_text() and got['build'] == 'build.new.py'
        (folder / 'elements.yaml').write_text('elements:\n  - {name: x, shape: cube, points: [[1, 1], [2, 2], [3, 1]]}\n')
        try:
            start.start(folder)
        except ValueError as e:
            assert 'cube' in str(e) and 'x' in str(e), e
        else:
            raise AssertionError('an unknown shape was taken')


def test_a_field_of_stones_is_counted_and_placed():
    with tempfile.TemporaryDirectory() as tmp:
        folder = job(Path(tmp), {'kind': 'ring', 'inner_diameter_mm': 17.0})
        im = Image.open(folder / 'photo.png')
        d = ImageDraw.Draw(im)
        centres = [(270 + 30 * i, 175 + 30 * j) for i in range(3) for j in range(2)]
        for x, y in centres:                                  # a round stone: a dark rim, a bright table, a glint
            d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=(90, 90, 110, 255))
            for k in range(8):                                # its facets: light and dark in turn
                grey = (245, 135, 215, 100)[k % 4]
                d.pieslice((x - 10, y - 10, x + 10, y + 10), 45 * k, 45 * k + 45, fill=(grey, grey, grey + 8, 255))
        im.save(folder / 'photo.png')
        field = [[252, 157], [348, 157], [348, 223], [252, 223]]
        (folder / 'elements.yaml').write_text(yaml.safe_dump({'elements': [
            {'name': 'field', 'shape': 'stones', 'points': field},
            {'name': 'boss', 'shape': 'dome', 'points': [[240, 130], [360, 130], [360, 250], [240, 250]]}]}))
        got = start.start(folder)
        stones = got['parts'][0]['args']['stones']
        assert len(stones) == 6, got['parts'][0]['read']
        assert max(min(np.hypot(x - a, y - b) for a, b in centres) for x, y, _ in stones) < 4, stones
        assert '6 stones' in (folder / 'start.md').read_text() and "material='white'" in (folder / 'build.py').read_text()
        assert run_build(folder).metal.is_watertight


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name, flush=True)
