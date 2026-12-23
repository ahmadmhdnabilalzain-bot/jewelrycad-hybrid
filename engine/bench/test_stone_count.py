"""The sign-off signs nothing until the stones seen in the photo are said; none is a count too."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d

import seats
from bench import checklist
from final_check import ReadStones

ORDER = checklist.Order('ring', '18k', 'yellow', inner_diameter_mm=17.35)


def _sign(**seen) -> dict:
    ring = m3d.Manifold.revolve(m3d.CrossSection.square((1.6, 3.0), True).translate((17.35 / 2 + 0.8, 0)), 180)
    metal = seats.manifold_to_trimesh(ring.rotate((90, 0, 0)))
    with tempfile.TemporaryDirectory() as out:
        return checklist.sign_off(metal, [], ORDER, out, **seen)


def test_a_piece_without_the_count_is_not_signed_and_says_how_to_give_it():
    rep = _sign()
    assert not rep['castable']
    assert any('photo_stones=[]' in line for line in rep['failing']), rep['failing']


def test_no_stones_has_to_be_said_and_is_then_accepted():
    rep = _sign(photo_stones=[])
    assert rep['castable'], rep['failing']
    assert 'no stones seen in the photo' in rep['notes'], rep['notes']


def test_stones_seen_and_none_built_fails():
    rep = _sign(photo_stones=[ReadStones('accent', 'round', 40, 1.0)])
    assert not rep['castable'] and any('stones.count' in line for line in rep['failing']), rep['failing']


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
