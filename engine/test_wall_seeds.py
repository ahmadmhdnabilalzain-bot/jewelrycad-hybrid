"""The wall verdict is one answer whatever seed drew the samples: a planted wall .20 thick and 1.25 long, standing
.2, is found every time and said in the same words. The same on the studs N6: `test_wall_seeds_n6.py`.

    uv run python test_wall_seeds.py
"""
import manifold3d as m3d

import castability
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


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name, flush=True)
