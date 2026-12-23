"""The one bead chooser: a stone needs three beads and no bare arc over ARC_DEG; places too near each other exclude."""
import math

import bead_choice as B

DEG = math.radians


def arcs(chosen, holds, stone, fixed=()):
    t = sorted([a for p, a in holds[stone] if p in chosen] + list(fixed))
    return max((b - a) % (2 * math.pi) for a, b in zip(t, t[1:] + [t[0] + 2 * math.pi]))


def test_a_scarce_place_is_left_for_the_stone_that_needs_it():
    """Stone 0 has places all round; stone 1 has three, one of them in conflict with stone 0's first choice."""
    holds = [[(0, DEG(0)), (1, DEG(120)), (2, DEG(240)), (3, DEG(10))],
             [(4, DEG(0)), (5, DEG(120)), (6, DEG(240))]]
    chosen, dropped = B.choose(holds, conflicts=[(0, 4)], places=7)
    assert not dropped.any(), dropped
    assert {4, 5, 6, 1, 2, 3} == chosen, chosen


def test_a_bare_arc_takes_another_bead():
    holds = [[(0, DEG(0)), (1, DEG(20)), (2, DEG(40)), (3, DEG(160)), (4, DEG(280))]]
    chosen, dropped = B.choose(holds, conflicts=[], places=5)
    assert not dropped.any() and arcs(chosen, holds, 0) <= DEG(B.ARC_DEG), chosen


def test_only_the_stone_that_cannot_be_held_is_dropped():
    holds = [[(0, DEG(0)), (1, DEG(120)), (2, DEG(240))], [(3, DEG(0)), (4, DEG(20))]]
    chosen, dropped = B.choose(holds, conflicts=[], places=5)
    assert dropped.tolist() == [False, True] and chosen == {0, 1, 2}, (chosen, dropped)


def test_beads_already_standing_count():
    holds = [[(0, DEG(240))]]
    chosen, dropped = B.choose(holds, conflicts=[], places=1, fixed=[[DEG(0), DEG(120)]])
    assert chosen == {0} and not dropped.any()


if __name__ == "__main__":
    for f in [v for k, v in list(globals().items()) if k.startswith("test_")]:
        f()
        print("ok", f.__name__)
