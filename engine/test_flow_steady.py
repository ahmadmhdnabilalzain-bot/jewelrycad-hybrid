"""The feeder count of castability.check_flow belongs to the piece, not to how it lies on the grid (offline,
synthetic pieces, plain asserts).

Each piece is turned by 0, 7, 23 and 90 degrees and shifted by a quarter and half a flow cell: the same verdict
every time. A sound piece is not refused and its count stays within 1; a planted bad one is refused in every
position (its count, far over the limit, may move by the odd feeder).
The pieces are moved, never offset by their vertices: moving each vertex 0.005 mm along its normal folds faces
shorter than a few times that step (13,877 flipped faces on a 200,000-face designer file), so it measures the
folds and not the measure.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import castability as C

ROT = trimesh.transformations.rotation_matrix
SHIFT = trimesh.transformations.translation_matrix
POSES = {'0': np.eye(4), '7 deg': ROT(np.radians(7), [1, 1, 1]), '23 deg': ROT(np.radians(23), [1, 1, 1]),
         '90 deg': ROT(np.radians(90), [1, 0, 0]), 'grid 1/4': SHIFT([0.075] * 3),
         'grid 1/2': SHIFT([0.15] * 3)}  # quarter and half of the 0.3 mm flow cell


def union(parts):
    m = trimesh.boolean.union(parts, engine='manifold').subdivide_to_size(0.4)
    return trimesh.Trimesh(m.vertices, m.faces)


def ball(c, r):
    s = trimesh.creation.icosphere(3, r)
    s.apply_translation(c)
    return s


def rod(a, b, r):
    return trimesh.creation.cylinder(radius=r, segment=[a, b], sections=24)


def disc_pendant():
    """A solid 3.6 mm disc with a bail: the piece whose count went 7..18 with its position."""
    bail = trimesh.creation.torus(2.0, 0.7, major_sections=64, minor_sections=32)
    bail.apply_transform(ROT(np.pi / 2, [0, 1, 0]))
    bail.apply_translation([0, 12.2, 0])
    return union([trimesh.creation.cylinder(radius=10.6, height=3.6, sections=128), bail])


def band():
    return union([trimesh.creation.torus(9.5, 1.0, major_sections=160, minor_sections=40)])


def strands(n, turns, r_hand, r_wire, both_hands=False, r_ring=9.5, steps=96):
    """n wires wound round a ring: a rope, or with both hands a lattice."""
    parts = []
    for hand in (1, -1) if both_hands else (1,):
        for k in range(n):
            u = np.linspace(0, 2 * np.pi, steps, endpoint=False)
            w = hand * turns * u + 2 * np.pi * k / n
            r = r_ring + r_hand * np.cos(w)
            P = np.c_[r * np.cos(u), r * np.sin(u), r_hand * np.sin(w)]
            for a, b in zip(P, np.roll(P, -1, 0)):
                parts += [rod(a, b, r_wire), ball(a, r_wire)]
    return union(parts)


def balls_on_arms(n=20):
    """Planted bad: heavy balls on thin arms, each needing its own feeder."""
    parts = [trimesh.creation.torus(10.0, 1.0, major_sections=160, minor_sections=40)]
    for a in np.linspace(0, 2 * np.pi, n, endpoint=False):
        u = np.array([np.cos(a), np.sin(a), 0.0])
        parts += [rod(10 * u, 16 * u, 0.45), ball(16.5 * u, 2.0)]
    return union(parts)


def necked_rod(n=18, r=21.5):
    """Planted bad: thick rod pieces (3.2 mm) joined end to end by sudden 0.7 mm necks."""
    parts = []
    for a in np.linspace(0, 2 * np.pi, n, endpoint=False):
        u, v = np.array([np.cos(a), np.sin(a), 0.0]), np.array([-np.sin(a), np.cos(a), 0.0])
        parts += [rod(r * u - 3 * v, r * u + 3 * v, 1.6), rod(r * u - 4.5 * v, r * u + 4.5 * v, 0.35)]
    parts.append(trimesh.creation.torus(r, 0.35, major_sections=240, minor_sections=16))
    return union(parts)


def discs_on_arms(n=18):
    """Planted bad: thick flat tablets on thin arms."""
    parts = [trimesh.creation.torus(12.0, 0.8, major_sections=160, minor_sections=32)]
    for a in np.linspace(0, 2 * np.pi, n, endpoint=False):
        u = np.array([np.cos(a), np.sin(a), 0.0])
        d = trimesh.creation.cylinder(radius=1.8, height=2.6, sections=48)
        d.apply_translation(18.5 * u)
        parts += [rod(12 * u, 17 * u, 0.4), d]
    return union(parts)


SOUND = {'disc pendant': disc_pendant, 'band': band, 'rope': lambda: strands(3, 8, 0.8, 0.6),
         'lattice ring': lambda: strands(4, 5, 1.2, 0.55, both_hands=True)}
BAD = {'balls on arms': balls_on_arms, 'balls just over': lambda: balls_on_arms(16),  # 17 feeders, limit 16
       'necked rod': necked_rod, 'discs on arms': discs_on_arms}


def flow(mesh):
    """(verdict, feeder count) of the flow check, as analyse reads the triangles."""
    f = flow_report(mesh)
    return f['verdict'], f['extremes']['hot_feeders']


def flow_report(mesh):
    F = C.thickness_field(C.solid_bodies(np.asarray(mesh.triangles, np.float64)))
    g = C.sample_graph(F)
    ring = C.ring_frame(F['P'])
    F['cls'] = C.classify_regions(F, g, ring)[0]
    F['cells'] = C.cell_graph(F, g)
    return C.check_flow(F, g, ring)


def near_the_limit_takes_four_poses():
    """Under 8 feeders one grid pose is read; from 8 up three more, and the worst of the four decides."""
    for arms, verdict, n_poses in ((6, 'warn', 1), (16, 'fail', 4)):
        f = flow_report(balls_on_arms(arms))
        poses, count = f['hot_spot_grid']['poses'], f['extremes']['hot_feeders']
        print(f'{arms} arms', f['verdict'], count, 'poses', poses, f['reasons'], flush=True)
        assert (f['verdict'], count, len(poses)) == (verdict, arms + 1, n_poses) and count == max(poses)
        assert any(f'over {n_poses} grid poses' in r for r in f['reasons']) == (n_poses > 1)


def main(names):
    if not names:
        near_the_limit_takes_four_poses()
    wrong = []
    for name, build in {**SOUND, **BAD}.items():
        if names and name not in names:
            continue
        mesh = build()
        got = {pose: flow(mesh.copy().apply_transform(T)) for pose, T in POSES.items()}
        print(name, got, flush=True)
        verdicts, counts = {v for v, _ in got.values()}, [n for _, n in got.values()]
        if len(verdicts) != 1 or (name in SOUND and max(counts) - min(counts) > 1):
            wrong.append(f'{name}: the answer moves with the position: {got}')
        if name in SOUND and 'fail' in verdicts:
            wrong.append(f'{name}: a sound piece is refused: {got}')
        if name in BAD and verdicts != {'fail'}:
            wrong.append(f'{name}: a planted bad piece passes: {got}')
    assert not wrong, '\n'.join(wrong)
    print('test_flow_steady: ok')


PART_B = ('balls on arms', 'balls just over')     # test_flow_steady_b.py, for the CI shards


if __name__ == '__main__':
    if sys.argv[1:]:
        main(sys.argv[1:])
    else:
        near_the_limit_takes_four_poses()
        main([name for name in {**SOUND, **BAD} if name not in PART_B])
