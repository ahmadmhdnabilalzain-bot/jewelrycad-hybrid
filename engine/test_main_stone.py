"""Run: uv run python engine/test_main_stone.py  (offline, synthetic, about two minutes)

The main stone of every kind of piece gets its seat where that kind of piece carries it (complex_seats.main_stones), and
only a ring has a finger hole: a pendant's stone low on its face or on the other side of it, both earrings of a pair, the
outside of a bracelet's loop, a stone beside a round opening as wide as a finger. Checked on the finished solid: the gem
stands free of the metal, metal holds it, the piece stays in its number of bodies.
"""
import math

import manifold3d as m3d
import numpy as np
import trimesh

import complex_seats as CS
import design_spec as D
import job
import seat_detect as sd
import seats
import stone_policy as S
from test_single_seats import in_metal, melted_stone

W = 5.0


def piece(category, ptype=None):
    return type("P", (), {"category": category, "type": ptype or category})()


def spec_of(category, setting="prong"):
    stone = D.StoneGroup(role="centre", shape="round", count=1, arrangement="single", setting=setting)
    return type("Spec", (), {"stones": [stone], "piece": piece(category), "styles": []})()


def to_mesh(man):
    return seats.manifold_to_trimesh(man.refine_to_length(0.5))


def drop(at=(0.0, -5.0)):
    """A pendant or drop: an oval plate hanging along Y with an eye on top, its stone low on the face (+Z)."""
    plate = m3d.Manifold.cylinder(3.0, 1.0, 1.0, 96).scale((8.0, 12.0, 1.0))
    eye = m3d.Manifold.cylinder(3.0, 2.0, 2.0, 48) - m3d.Manifold.cylinder(9.0, 1.0, 1.0, 48, center=True)
    return plate + eye.translate((0, 13.0, 0)) + melted_stone("round", W, W, (*at, 3.0))


def bangle(angle):
    """A loop round the arm axis Y, its stone on the outside `angle` degrees round from +X."""
    loop = m3d.Manifold.cylinder(8.0, 29.0, 29.0, 160, center=True) - m3d.Manifold.cylinder(9.0, 25.5, 25.5, 160, center=True)
    head = m3d.Manifold.cylinder(2.0, 3.6, 3.6, 64).translate((0, 0, 28.0)) + melted_stone("round", W, W, (0, 0, 30.0))
    return (loop + head.rotate((0, 90, 0))).rotate((0, 0, angle)).rotate((90, 0, 0))


def seat_job(mesh, category, setting="prong"):
    """The job's seats step for one centre stone, without a detection."""
    spec = spec_of(category, setting)
    rec = type("Rec", (), {"stones": [{"size": {"width": W, "length": W}}]})()
    rules = [S.construction_rules("cz", "round", W, 18, setting)]
    (metal, gems, rows, _centre, built), rep = job.step_seats(mesh, spec, rec, {"input": {"karat": 18}, "rules": rules},
                                                              "cz", True, None)
    return metal, gems, rows[0], built, rep


def check_held(metal, built, bodies, where, stones):
    """Every seat stands at one of `where`, its stone free of the metal and held by it, and nothing came apart."""
    assert len(built) == len(where) == stones, (len(built), stones)
    man = seats.trimesh_to_manifold(metal)
    assert job.solid_ok(metal) and CS._bodies(man) == bodies, CS._bodies(man)
    for st, body in zip(built, seats.stone_solids(built)):
        f = st.meta["seat_frame"]
        size = st.stones[0][0]
        table = f[:3, 3] + f[:3, 2] * seats.table_level("round", size)
        off, normal = min(((np.linalg.norm(table - p), n) for p, n in where), key=lambda x: x[0])
        assert off < 0.35 and f[:3, 2] @ normal > 0.99, (table, f[:3, 2], where)
        assert in_metal(metal, body) < 0.02, in_metal(metal, body)
        assert seats.held_gap(man, "round", size, size, f) <= 150


def stone_top(base):
    return base + 1.0 + 0.02 * W + seats.crown_height(W)


def test_a_pendants_stone_low_on_its_face():
    for category in ("pendant", "necklace"):
        motif = m3d.Manifold.cube((9.0, 2.5, 4.8)).translate((-5.0, 6.0, 0))  # as high as the stone, above it
        metal, gems, row, built, rep = seat_job(to_mesh(drop() + motif), category)
        assert row["seats_cut"] == 1 and rep["solid"] and len(gems) == 1, row
        check_held(metal, built, 1, [((0, -5.0, stone_top(3.0)), np.array([0, 0, 1.0]))], 1)


def test_a_pendant_that_faces_the_other_way():
    metal, gems, row, built, _ = seat_job(to_mesh(drop((1.5, -4.0)).rotate((0, 180, 0))), "pendant")
    assert row["seats_cut"] == 1, row
    back = np.array([0, 0, -1.0])
    check_held(metal, built, 1, [((-1.5, -4.0, -stone_top(3.0)), back)], 1)
    assert np.dot(gems[0].direction, back) > 0.99, "the 3DM gem faces with its seat"


def test_both_earrings_of_a_pair():
    one = drop((1.0, -5.0))
    pair = to_mesh(one) + to_mesh(one.mirror((1, 0, 0)).translate((22.0, 0, 0)))
    metal, gems, row, built, _ = seat_job(pair, "earring")
    assert row["seats_cut"] == row["count"] == len(gems) == 2, row
    up, z = np.array([0, 0, 1.0]), stone_top(3.0)
    check_held(metal, built, 2, [((1.0, -5.0, z), up), ((21.0, -5.0, z), up)], 2)


def test_a_bracelets_stone_anywhere_round_the_loop():
    for angle in (0, 130, 270):
        a = math.radians(angle)
        out = np.array([math.cos(a), 0, math.sin(a)])
        mesh = to_mesh(bangle(angle))
        (place,), why = CS.main_stones(mesh, "bracelet", "round", W, W)
        assert why is None and np.linalg.norm(place.top - out * stone_top(30.0)) < 0.1, (angle, place)
        if angle == 130:
            metal, _gems, row, built, _ = seat_job(mesh, "bracelet")
            assert row["seats_cut"] == 1, row
            check_held(metal, built, 1, [(out * stone_top(30.0), out)], 1)


def test_every_cut_and_a_stone_read_too_big_or_small():
    for shape, L, w in (("oval", 7.0, 5.0), ("pear", 7.0, 5.0), ("marquise", 8.0, 4.0), ("princess", 5.0, 5.0),
                        ("emerald", 7.0, 5.0), ("heart", 6.0, 6.0), ("cabochon", 7.0, 5.0)):
        plate = m3d.Manifold.cylinder(3.0, 1.0, 1.0, 96).scale((9.0, 12.0, 1.0))
        turn = -90 if shape in ("heart", "pear") else 0  # the point down, as a pendant hangs
        axis = np.array([1.0, 0, 0]) if turn == 0 else np.array([0, -1.0, 0])
        mesh = to_mesh(plate + melted_stone(shape, L, w, (0, 0, 0)).rotate((0, 0, turn)).translate((0, -4.0, 3.0)))
        for f in (1.0, 0.9, 1.1):
            places, why = CS.main_stones(mesh, "pendant", shape, f * L, f * w)
            assert why is None, (shape, f, why)
            off = np.linalg.norm(places[0].top[:2] - [0, -4.0])
            assert off < 0.15 * w and places[0].normal[2] > 0.99, (shape, f, places)
            along = abs(places[0].long @ axis) if shape != "heart" else places[0].long @ axis
            assert along > 0.97 or (shape == "princess" and along < 0.03) or shape == "cabochon", (shape, f, places)


def open_circle():
    """A circle pendant with an opening of radius 6 mm; its stone stands at the inner edge of the metal."""
    ring = m3d.Manifold.cylinder(4.0, 13.0, 13.0, 128) - m3d.Manifold.cylinder(9.0, 6.0, 6.0, 128, center=True)
    return ring + melted_stone("round", W, W, (0, -8.2, 4.0), claws=False)


def test_an_opening_is_no_finger_hole():
    """complex_seats.build cuts everything that would stand in a ring's finger hole off a stone's rim."""
    mesh = to_mesh(open_circle())
    assert CS.ring_bore(mesh, "ring") is not None, "as wide as a finger hole"
    for category in ("pendant", "necklace", "earring", "bracelet"):
        assert CS.ring_bore(mesh, category) is None, category
    # the detection's largest bump is another place: the stone is looked for on the form
    det = sd.Detection([], [sd.Dome(np.array([0.0, 9.5, 4.0]), np.array([0, 0, 1.0]), W, 1.0)])
    det.groups = [{"group": 0, "role": "centre", "shape": "round", "count": 1, "setting": "prong",
                   "colour": "colourless", "found": "domes", "domes": [0], "width_mm": W}]
    out = CS.build(mesh, det, spec_of("pendant"), stone_type="cz", karat=18, guard=False)
    row = out.rows[0]
    assert row["seats_cut"] == 1 and row["rims"] == 1 and out.report["finger_hole_mm"] is None, row
    up = np.array([0, 0, 1.0])
    seat = [st for st in out.settings if st.stones]
    check_held(out.metal, seat, 1, [((0, -8.2, stone_top(4.0)), up)], 1)
    rim = next(st for st in out.settings if st.kind == "rim").bases[0]
    hole = m3d.Manifold.cylinder(99.0, 6.0, 6.0, 128, center=True)
    print("  rim over the opening:", round((rim ^ hole).volume(), 2), "mm3")
    assert (rim ^ hole).volume() > 1.0, "the rim is whole over the opening (0.67 when cut back as from a finger)"


def test_where_a_cavity_may_open():
    """A ring's towards the finger; a pendant's at its back, though its opening is as wide as a finger."""
    mesh = to_mesh(open_circle())
    det = sd.Detection([], [], report={"label": {"pose": {"azim": 0.0, "elev": 0.0}}})  # the camera looks at +Z
    inner = np.array([[6.5, 0.0, 3.9], [12.5, 0.0, 0.1]])  # by the opening on the front; far from it on the back
    ring = CS.hidden_exit(mesh, CS.ring_bore(mesh, "ring"), det)
    pendant = CS.hidden_exit(mesh, CS.ring_bore(mesh, "pendant"), det)
    assert list(ring(inner)) == [True, False] and list(pendant(inner)) == [False, True]


def test_what_is_not_known_is_said():
    assert set(CS.MAIN_STONE_SIDE) | {"ring"} == set(D.CATEGORIES), "a new category needs its place"
    metal, gems, row, built, _ = seat_job(to_mesh(m3d.Manifold.cube((20, 24, 3), center=True)), "pendant")
    assert row["seats_cut"] == 0 and not gems and not built, row
    assert "no round stone of about 5 x 5 mm stands out of the pendant" in row["seat"], row["seat"]
    mesh = to_mesh(open_circle())
    for call, words in ((lambda: CS.ring_bore(mesh, None), "hole of radius 5."),
                        (lambda: CS.category_of(spec_of("brooch")), "brooch"),
                        (lambda: CS.main_stones(mesh, "ring", "round", W, W), "ring")):
        try:
            call()
        except ValueError as e:
            assert words in str(e), e
        else:
            raise AssertionError(f"no error that names {words!r}")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all main stone checks passed")
