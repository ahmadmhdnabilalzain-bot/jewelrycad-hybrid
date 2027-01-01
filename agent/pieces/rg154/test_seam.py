"""Run: PYTHONPATH=engine python -P agent/pieces/rg154/test_seam.py: the seam's cut drops only a crumb. Without AVX-512
the boolean left a 4-triangle sliver of 3e-21 mm3 against the tongue and the ring did not build."""
import importlib.util
from pathlib import Path

import manifold3d as m3d

spec = importlib.util.spec_from_file_location('rg154_build', Path(__file__).with_name('build.py'))
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)

RING = m3d.Manifold.cube((10, 2, 2), True)
PEG = m3d.Manifold.cylinder(1.0, 0.3, 0.3, 32).translate((0, 0, 5))
STONE = [((3.0, 0.0, 5.0), 1.5)]


def speck(at, side=0.002):
    return m3d.Manifold.cube((side, side, side), True).translate(at)


def test_a_crumb_clear_of_pegs_and_stones_goes_and_is_counted():
    out, gone = B.drop_crumbs(RING + speck((-8, 0, 0)) + speck((-9, 0, 0)), PEG, STONE)
    assert gone == 2 and len(out.decompose()) == 1 and abs(out.volume() - RING.volume()) < 1e-6, (gone, out.volume())


def test_a_piece_with_metal_in_it_stays():
    out, gone = B.drop_crumbs(RING + speck((-8, 0, 0), 0.02), PEG, STONE)     # 8e-6 mm3
    assert gone == 0 and len(out.decompose()) == 2


def test_a_crumb_by_a_peg_or_a_stone_stays():
    for at in ((0.32, 0, 5.5), (3.6, 0, 5.0)):
        out, gone = B.drop_crumbs(RING + speck(at), PEG, STONE)
        assert gone == 0 and len(out.decompose()) == 2, at


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
