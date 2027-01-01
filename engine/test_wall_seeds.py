"""The wall verdict is one answer whatever seed drew the samples: a planted wall .20 thick and 1.25 long, standing
.2, is found every time and said in the same words, alone and on the studs N6.

    uv run python test_wall_seeds.py
"""
import importlib.util
from pathlib import Path

import manifold3d as m3d

import castability
import export
import seats

SEEDS = range(5)


def cube(x, y, z, at=(0, 0, 0)):
    return m3d.Manifold.cube((x, y, z), True).translate(at)


def rib(t=.20):
    """On a bar's top face (z = 0): .2 of it stands out, .25 mm2 of faces a side."""
    return cube(1.25, t, .3, (0, 0, .05))


def lines(solid, stones=(), kind='pendant') -> set:
    mesh = seats.manifold_to_trimesh(solid)
    got = set()
    for seed in SEEDS:
        rep, _ = castability.analyse(mesh.triangles, kind=kind, scale=1.0, stones=stones, seed=seed)
        why = [r for r in rep['checks']['thickness']['reasons'] if r.startswith('walls under')]
        said = [r for r in rep['risky'] if 'walls under' in r]
        got.add((tuple(why), tuple(said)))
    return got


def refused(got: set) -> bool:
    assert len(got) == 1, f'{len(got)} answers over {len(SEEDS)} seeds: {got}'
    return bool(next(iter(got))[0])


def test_the_planted_rib_is_found_on_every_seed_however_it_lies():
    bar = cube(4, 2, 1, (0, 0, -.5))
    for turn in ((0, 0, 0), (0, 0, 13.7), (31, 17, 58), (90, 45, 7)):
        got = lines((bar + rib()).rotate(turn))
        assert refused(got) and '0.20 mm' in next(iter(got))[0][0], (turn, got)
    assert not refused(lines((bar + rib(.26)).rotate((31, 17, 58))))


def n6():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('n6', root / 'agent' / 'pieces' / 'N6' / 'build.py')
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    move = [(-build.PAIR_STEP / 2, 0, 0), (build.PAIR_STEP / 2, 0, 0)]
    metal = m3d.Manifold.batch_boolean([build.stud().translate(m) for m in move], m3d.OpType.Add)
    return metal, [export.Stone('round', (build.STONE,), m, (0, 0, 1), 'prong') for m in move]


def test_the_studs_n6_answer_once_and_a_rib_planted_on_one_is_always_found():
    metal, stones = n6()
    alone = lines(metal, stones, 'earring')
    assert len(alone) == 1, alone
    # the rib stands on a block welded to the outermost metal, clear of every stone
    verts = metal.to_mesh().vert_properties[:, :3]
    tip = verts[verts[:, 0].argmax()]
    post = cube(1.0, 2, 1, (tip[0] + .2, tip[1], tip[2]))
    planted = metal + post + rib().translate((tip[0] + .2, tip[1], tip[2] + .5))
    got = lines(planted, stones, 'earring')
    assert refused(got) and got != alone, (alone, got)
    print('N6 alone:', next(iter(alone)), flush=True)
    print('N6 with the rib:', next(iter(got))[0][0], flush=True)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name, flush=True)
