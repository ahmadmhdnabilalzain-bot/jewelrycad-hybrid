"""The known cases of the judge's card (analysis/judge_card/cases.py): each planted fault shows where it should, and a
case folder tells its reader nothing.  python engine/bench/test_judge_cases.py"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'analysis' / 'judge_card')]
import cases
import export
import fine
from bench import camera
from bench.checklist import Order
from bench.piece import Piece


def plate() -> Piece:
    """A flat pendant face with a boss in one corner and a row of six stones, seen from the front."""
    face = trimesh.creation.box((20, 24, 2))
    boss = trimesh.creation.icosphere(subdivisions=3, radius=3).apply_translation((5, 6, 1))
    metal = trimesh.boolean.union([face, boss], engine='manifold')
    stones = [export.Stone('round', (1.6,), (x, -6.0, 1.2)) for x in np.linspace(-6, 6, 6)]
    cam = camera.facing((600, 600), .05, (300, 300))
    return Piece(metal, stones, Order('pendant'), cam, [])


def test_every_front_fault_shows_from_the_photo_camera_and_the_back_one_does_not():
    true = plate()
    for name in cases.FAULTS:
        bad = cases.spoil(true, name, seed=1)
        assert bad is not None, name
        seen = cases.seen_change(true, bad, name)
        if name == 'back':
            assert seen == 0 and bad.metal.volume < true.metal.volume, (name, seen)
        else:
            assert seen >= cases.MIN_SEEN_CHANGE, (name, seen)
        assert bad.metal.is_watertight, name


def test_a_plated_area_whose_element_is_cut_away_goes_with_it():
    true = cases.replace(plate(), plated=(('rhodium', trimesh.creation.icosphere(radius=4).apply_translation((5, 6, 1))),))
    for seed in range(20):
        bad = cases.spoil(true, 'missing', seed)
        cases.finish.areas(bad.metal, bad.plated)                 # raises on an area that holds no metal


def test_a_fault_that_has_nothing_to_act_on_is_refused():
    bare = plate()
    bare = cases.replace(bare, stones=[])
    assert cases.spoil(bare, 'count', seed=1) is None


def test_the_cases_are_named_and_packed_so_that_nothing_tells_the_answer():
    with tempfile.TemporaryDirectory() as d:
        out, key = Path(d) / 'cases', Path(d) / 'key.json'
        cases.make_set({'one': plate()}, out, key, seed=3, negatives=2, size=200)
        rows = json.loads(key.read_text())
        assert sorted(r['fault'] is None for r in rows) == [False, False, True]
        assert sorted(p.name for p in out.iterdir()) == sorted(r['case'] for r in rows)
        for r in rows:
            folder = out / r['case']
            assert sorted(p.name for p in folder.iterdir()) == ['A.jpg', 'B.jpg', 'C.jpg', 'card.txt']
            text = (folder / 'card.txt').read_text()
            assert str(d) not in text and f'{r["case"]}/A.jpg' in text
            words = r['case'] + text.split('Look only at these')[1]
            assert 'one' not in words.split('/') and not any(f in r['case'] for f in cases.FAULTS)


def test_each_fine_fault_is_small_and_shows_from_the_photo_camera():
    true = plate()
    big = cases.replace(true, stones=[cases.replace(s, size_mm=(5.0,)) for s in true.stones[::3]])
    small = fine.spoil(big, 'stone_small', seed=2)          # 8 % of a 1.6 mm stone on this face is under what can be seen
    assert small is not None and sum(a.size_mm != b.size_mm for a, b in zip(big.stones, small.stones)) == 1
    for name in ('stone_gone', 'edge_soft', 'leaf_mirrored'):
        bad = fine.spoil(true, name, seed=2)
        assert bad is not None and fine.changed(true, bad) >= fine.MIN_PIXELS, name
        assert bad.metal.is_watertight and abs(bad.metal.volume / true.metal.volume - 1) < .1, name
    assert fine.spoil(true, 'shank_thin', seed=2) is None and fine.spoil(true, 'loop_turned', seed=2) is None


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
