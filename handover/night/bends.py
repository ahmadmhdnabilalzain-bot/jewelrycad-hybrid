"""How far each cup wall and cast-open claw has to be bent to reach its stone, in degrees, with its thickness and the
height that is free to bend. A table to look at; it refuses nothing, and the pool gives no limit in degrees.

    PYTHONPATH=engine python handover/night/bends.py                          # the planted cases
    PYTHONPATH=engine python handover/night/bends.py metal.stl stones.pickle [drawn.stl]

Walls: bench.held.rims of the seat branch (claude/night-seat-gate, read from git until it is merged): push = gap +
LIP_MM, height = rim top - stone edge. Claws (prong settings, drawn closed over the stone): bench.claws._claws_of on the drawn metal, as if cast open:
push = reach over the girdle + FIT_MM, height = drawn claw top - the floor of its bearing. Degrees = atan(push/height),
the chord of the bend.
"""
import pickle
import subprocess
import sys
import types

import manifold3d as m3d
import numpy as np
import trimesh

import seats
from bench import claws
from cad import quality

SEAT_REF = 'origin/claude/night-seat-gate'


def _held():
    from bench import held
    if hasattr(held, 'rims'):
        return held
    text = subprocess.run(['git', 'show', f'{SEAT_REF}:engine/bench/held.py'], capture_output=True, text=True, check=True).stdout
    mod = types.ModuleType('held_seat')
    exec(compile(text, 'held_seat', 'exec'), mod.__dict__)
    return mod


def _row(kind, stone, push, thick, height):
    return {'kind': kind, 'stone': stone, 'push': round(push, 3), 'thick': round(thick, 2), 'height': round(height, 2),
            'deg': round(float(np.degrees(np.arctan2(push, height))), 1)}


def walls(metal, stones) -> list[dict]:
    held = _held()
    return [_row('wall', k, gap + held.LIP_MM, thick, top - edge)
            for k, (gap, top, thick, edge) in held.rims(metal, stones).items() if gap + held.LIP_MM > 0 and top > edge]


def claw_rows(drawn: trimesh.Trimesh, stones) -> list[dict]:
    man, out = seats.trimesh_to_manifold(drawn), []
    for k, stone in enumerate(quality._export_stone(s) for s in stones):
        if not any(c in str(stone.setting) for c in ('prong', 'claw')):
            continue
        d = float(min(stone.dims))
        path = m3d.CrossSection([claws._outline(stone).tolist()]).offset(claws.FIT_MM, m3d.JoinType.Round, 2.0, 96)
        try:
            found = claws._claws_of(man.transform(claws._inverse(claws._placement(stone))), stone, path)
        except claws.ClawError as e:
            out.append({'kind': 'claw not read', 'stone': k, 'why': str(e)[:80]})
            continue
        for riser, reach in found:
            top = riser.bounding_box()[5] - reach - claws.FILING_MM      # the drawn claw's own top over the girdle
            out.append(_row('claw', k, reach + claws.FIT_MM, claws._thick(riser.slice(0.01)), top + 0.05 * d))
    return out


# ---- the planted cases -------------------------------------------------------------------------------------------

def plants():
    import export
    stone = export.Stone('round', (2.0,), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 'bezel')
    ring = lambda r0, r1, z0, z1: (m3d.Manifold.cylinder(z1 - z0, r1, r1, 180)
                                   - m3d.Manifold.cylinder(z1 - z0, r0, r0, 180)).translate((0, 0, z0))
    got = walls(seats.manifold_to_trimesh(ring(1.10, 1.40, -1.6, 0.5)), [stone])
    assert len(got) == 1, got
    r = got[0]
    edge = 0.5 - r['height']
    assert abs(r['push'] - 0.22) < 0.03 and abs(r['thick'] - 0.30) < 0.03 and -0.05 < edge < 0.1, r
    assert abs(r['deg'] - np.degrees(np.arctan(r['push'] / r['height']))) < 0.2, r

    claw = export.Stone('round', (2.0,), (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), 'prong')
    base = m3d.Manifold.cylinder(0.6, 1.7, 1.7, 96).translate((0, 0, -2.0))
    posts = m3d.Manifold()
    for a in range(0, 360, 90):             # posts 0.8 x 0.6 reaching 0.2 in over a 2 mm stone, tops 0.7 over the girdle
        posts += m3d.Manifold.cube((0.8, 0.6, 2.2)).translate((0.8, -0.3, -1.5)).rotate((0, 0, a))
    gem = seats.trimesh_to_manifold(export.gem_mesh(claw))
    got = claw_rows(seats.manifold_to_trimesh(base + posts - gem), [claw])
    assert len(got) == 4, got
    for r in got:
        assert abs(r['push'] - 0.22) < 0.03 and abs(r['height'] - 0.80) < 0.05 and 0.5 < r['thick'] < 0.65, r
    print('bends: plants OK', got[0])


if __name__ == '__main__':
    if len(sys.argv) == 1:
        plants()
    else:
        metal, stones = trimesh.load(sys.argv[1]), pickle.load(open(sys.argv[2], 'rb'))
        drawn = trimesh.load(sys.argv[3]) if len(sys.argv) > 3 else metal     # claws drawn closed: as if cast open
        rows = walls(metal, stones) + claw_rows(drawn, stones)
        print(repr(rows), flush=True)
