"""A bracelet from cad's builders is drawn as worn: claws bent over the stones. claws.open_claws gives the file that is cast,
with every claw upright for the setter (bench.claws.open_claws), and the drawn piece is its as-set twin.

    python bench/test_cad_seats.py"""
import json
import sys
from functools import lru_cache
from pathlib import Path

import trimesh

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import manifold3d as m3d  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402

import design_spec  # noqa: E402
import export  # noqa: E402
import seats  # noqa: E402
from bench import checklist, claws, stone_plan  # noqa: E402
from bench.piece import Piece  # noqa: E402
from cad import bracelets as K  # noqa: E402
from cad.bracelets import seat  # noqa: E402

READINGS = json.loads((ENGINE.parent / 'analysis/understanding/readings.json').read_text())['readings']


CUTS = (('round', 4.07, 4.07), ('oval', 4.07, 3.26), ('oval', 3.43, 2.74), ('pear', 5.09, 3.26), ('pear', 4.29, 2.74),
        ('marquise', 5.49, 2.74), ('emerald', 4.07, 3.05), ('emerald', 3.43, 2.57), ('baguette', 5.15, 2.06),
        ('princess', 4.07, 4.07), ('princess', 5.0, 5.0), ('heart', 4.07, 4.07))


def problems(metal, stones) -> list[str]:
    return stone_plan.plan(metal, stones, 'diamond_natural', 18, 'yellow', before_casting=False)['problems']


def opens(drawn, stones):
    """The metal as cast: claws upright. Nothing over a stone, nothing else changed."""
    cast, _ = claws.open_claws(drawn, stones)
    got = problems(cast, stones)
    assert not got, (got[:4], len(got))
    claws.check_as_set(drawn, cast, stones)
    return cast


def test_every_cut_has_claws_a_setter_can_use():
    for shape, length, width in CUTS:
        b = seat.basket(shape, length, width)
        drawn = seats.manifold_to_trimesh(b.metal)
        assert any('put the stone in' in p for p in problems(drawn, [b.stone])), 'planted: the drawn claws are closed'
        opens(drawn, [b.stone])


@lru_cache(maxsize=None)
def built(name: str):
    spec = READINGS[name]['spec']
    return K.build(K.read(design_spec.from_dict(spec), K.Order(length_mm=170.0), karat=18))


def check(name: str):
    """The path a delivery takes: claws.open_piece, the open file as the metal and the drawn one as as_set."""
    piece = built(name)
    stones = list(piece.stones)
    made = claws.open_piece(Piece(seats.manifold_to_trimesh(piece.metal()), stones, None, None, [], assembly=piece))
    got = problems(made.metal, stones)
    assert not got, (got[:4], len(got))
    claws.check_as_set(made.as_set, made.metal, stones)
    assert len(made.assembly.parts) == len(piece.parts)
    assert len(made.metal.split(only_watertight=False)) == len(piece.parts), 'a claw came loose'
    a, b = checklist.worn_length(piece), checklist.worn_length(made.assembly, made.metal)
    assert b is not None and abs(a[0] - b[0]) <= 0.1, (name, a, b)


def test_a_tennis_bracelet_opens_for_the_setter():
    check('glbr0031')


def test_a_line_bracelet_opens_for_the_setter():
    check('glbr0013')


def test_the_written_file_is_compared_with_the_drawn_piece_cleaned_alike():
    piece = built('glbr0013')
    made = claws.open_piece(Piece(seats.manifold_to_trimesh(piece.metal()), list(piece.stones), None, None, [], assembly=piece))
    sent = export.clean_for_stl(made.metal)[0]
    claws.check_written(made.as_set, sent, made.stones)
    lump = trimesh.creation.box((1.0, 1.0, 1.0))     # planted: metal under the run that the file does not have
    lump.apply_translation([made.as_set.bounds[:, 0].mean(), 0.0, made.as_set.bounds[0, 2] - 0.2])
    try:
        claws.check_written(trimesh.util.concatenate([made.as_set, lump]), sent, made.stones)
    except claws.ClawError:
        return
    raise AssertionError('planted metal away from the stones was not refused')


def test_a_station_bracelet_opens_for_the_setter():
    check('glbr0020')


def whole(as_set, metal, stones) -> float:
    """What check_as_set measured before it went body by body: both pieces subtracted in one go."""
    zones = []
    for s in stones:
        near = m3d.CrossSection([claws._outline(s).tolist()]).offset(
            max(claws.REACH_MM, claws.REACH_D * min(s.dims)) + 0.1, m3d.JoinType.Round, 2.0, 96)
        zones.append(claws._prism(near, -0.05, 2 * float(min(s.dims))).transform(claws._placement(s)))
    return (((as_set - metal) + (metal - as_set)) - m3d.Manifold.batch_boolean(zones, m3d.OpType.Add)).volume()


def test_the_drawn_look_is_compared_with_every_body_of_the_casting():
    """One basket beside a hollow box: the true pair passes, each planted difference is refused, as the old way did."""
    b = seat.basket('princess', 5.0, 5.0)
    mesh, solid = seats.manifold_to_trimesh, seats.trimesh_to_manifold
    drawn = solid(mesh(b.metal))
    cast = solid(claws.open_claws(mesh(b.metal), [b.stone])[0])
    cube = lambda edge, x: m3d.Manifold.cube([edge] * 3, True).translate([x, 0, 0])
    box, core, far = cube(4, 30), cube(2, 30), cube(0.6, 60)
    low = np.array(cast.bounding_box())
    bite = m3d.Manifold.cube([20, 20, 0.4], True).translate([*(low[:2] + low[3:5]) / 2, low[2]])
    pairs = {                                      # as_set, metal, a true pair
        'one body': (drawn, cast, True),
        'a hollow link': (drawn + (box - core), cast + (box - core), True),
        'a loose body in the hollow': (drawn + (box - core) + cube(1, 30), cast + (box - core) + cube(1, 30), True),
        'cavity filled in the metal': (drawn + (box - core), cast + box, False),
        'cavity missing in the look': (drawn + box, cast + (box - core), False),
        'metal cut off': (drawn, cast - bite, False),
        'metal only in the look': (drawn + bite, cast, False),
        'moved 0.05 mm': (drawn.translate([0, 0.05, 0]), cast, False),
        'a link lost': (drawn + box, cast, False),
        'a body far off': (drawn, cast + far, False),
        'a body far off in the look': (drawn + far, cast, False),
        'ten small bodies, each under the limit': (drawn, m3d.Manifold.batch_boolean(
            [cast, *(cube(0.25, 60 + i) for i in range(10))], m3d.OpType.Add), False)}
    for name, (look, metal, true) in pairs.items():
        assert (whole(look, metal, [b.stone]) <= claws.ELSEWHERE_MM3) == true, f'the old way: {name}'
        assert passes(mesh(look), mesh(metal), [b.stone]) == true, name
    none = trimesh.Trimesh()
    assert not passes(mesh(drawn), none, [b.stone]) and not passes(none, mesh(cast), [b.stone]), 'an empty set'


def passes(look, metal, stones) -> bool:
    try:
        claws.check_as_set(look, metal, stones)
    except claws.ClawError:
        return False
    return True


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
