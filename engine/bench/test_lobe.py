"""uv run python engine/bench/test_lobe.py: an earring at rest in a real lobe (bench.lobe), against figures worked out by hand."""
import math
import sys
from pathlib import Path

import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import lobe

BACK = lobe.Back('friction nut', 5.0, 3.0, 0.15)
WIDE = lobe.Back('support back', 10.0, 3.0, 0.5)


def ball(at, r=2.0):
    """A heavy ball on no arm: nothing of it is near the lobe."""
    return trimesh.creation.icosphere(3, r).apply_translation(at)


def worst(solid, along=(0, 0, -11), back=BACK):
    return max(lobe.rests(solid, (0, 0, 0), along, back), key=lambda r: abs(r.nod_deg))


def test_it_turns_about_the_rear_of_the_lobe_when_that_is_worse():
    light = lobe.Back('none', 0.1, 0.1, 0.0)            # nothing to stop it
    r = worst(ball((0, -15, 3)), back=light)
    assert r.at == 'rear' and not r.stop, r
    assert abs(r.nod_deg - math.degrees(math.atan2(3 + lobe.THICK_MM, 15))) < 0.5, r


def test_a_wide_back_stops_it_sooner_than_a_small_one():
    small, wide = worst(ball((0, -12, 5))), worst(ball((0, -12, 5)), back=WIDE)
    assert small.stop == 'back on the lobe' and wide.stop == 'back on the lobe', (small, wide)
    assert wide.nod_deg < 0.75 * small.nod_deg, (small, wide)


def test_no_back_stops_a_turn_about_the_post_itself():
    """A post that leans 50 degrees to the side, the weight beside its line: the earring turns on the post as on an axle."""
    along = (-11 * math.sin(math.radians(50)), 0, -11 * math.cos(math.radians(50)))
    small, wide = worst(ball((0, -8, 3)), along), worst(ball((0, -8, 3)), along, WIDE)
    assert abs(wide.about_post_deg - small.about_post_deg) < 1e-6 and wide.about_post_deg > 10, (small, wide)
    assert wide.nod_deg > 8, wide


def test_a_head_that_lies_on_the_lobe_hardly_droops():
    plate = trimesh.creation.cylinder(6.0, 1.0, sections=64).apply_translation((0, 0, 0.5))
    r = worst(trimesh.util.concatenate([plate, ball((0, -4, 3.5), 1.5)]))
    assert r.stop and r.nod_deg < 7, r


def test_a_stud_with_its_weight_on_the_post_is_not_turned():
    r = worst(ball((1e-5, -1e-5, 3)))
    assert r.about_post_deg == 0 and abs(r.roll_deg) < 1e-6 and r.nod_deg > 5, r


def test_a_body_beside_the_post_keeps_the_lobe_off_and_eats_the_post():
    r = worst(trimesh.util.concatenate([ball((0, -12, 5)), trimesh.creation.box((3, 3, 4)).apply_translation((4, 0, -1))]))
    assert abs(r.seat_mm - 3) < 1e-6 and abs(r.spare_mm - (11 - 3 - lobe.THICK_MM - lobe.PLAY_MM - BACK.thick_mm)) < 1e-6, r


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
