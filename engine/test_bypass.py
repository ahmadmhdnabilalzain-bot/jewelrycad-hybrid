"""Self-check for engine/bypass.py (launch gate #245, block head.tension): N4, the gate's bypass ring with two
jaw-set stones, from its recorded reading. Checks the plan, one closed solid at the exact ID, the karat floors
(wire, jaws), that each jaw grips the girdle and the stone fills the gap between the jaws, the light hole through to
the finger, the clearance between each head and the other arm, one stone, other ring sizes, and the escalate
region on a stand-in Tripo mesh."""

import json
import math
import sys
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bypass as B
import design_spec as D
import escalate as E
import job as J

ROOT = Path(__file__).resolve().parents[1]
ID = 17.32  # US 7, the gate's order
D_STONE = 3.5


def reading(key):
    d = json.loads((ROOT / 'analysis' / 'bench_complex' / 'readings.json').read_text())
    d = d.get('readings', d)[key]
    return D.from_dict(d.get('design_spec', d.get('spec', d)))


class Rec:
    def __init__(self, w):
        self.stones = [{'size': {'width': w, 'length': w}}]


def metal_at(man, p, s=0.04):
    """True when a small cube at world point p is (mostly) metal."""
    c = m3d.Manifold.cube([s, s, s]).translate([float(p[0]) - s / 2, float(p[1]) - s / 2, float(p[2]) - s / 2])
    return (man ^ c).volume() > 0.5 * s ** 3


def local(theta, y, r, x, yl, z):
    M = B._frame(theta, y, r)
    return M[:3, :3] @ np.array([x, yl, z]) + M[:3, 3]


def test_plan():
    p = B.plan(reading('N4'))
    assert p == {'count': 2, 'group': 0}, p
    assert B.plan(reading('N1')) is None and B.plan(reading('N3')) is None   # channel eternities
    s = reading('N4')
    s.stones[0].count = 3
    assert B.plan(s) is None                                                  # a bypass carries one or two
    s = reading('N4')
    s.shank.style, s.piece.type, s.piece.subtypes = 'shank.split', 'ring.solitaire', []
    assert B.plan(s) is None
    print('plan: N4 = 2 jaw-set rounds on a bypass; channel eternities, 3 stones, a split shank are not')


def test_n4():
    man, gems, rep = B.build(ID, D_STONE, 2, karat=18)
    assert rep['solid'] and rep['bodies'] == 1, rep
    m = man.to_mesh()
    tm = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts))
    # the delivered STL (float32) is still one valid solid by manifold3d (job.solid_ok, CONVENTIONS §7)
    stl = trimesh.load(trimesh.util.wrap_as_stream(tm.export(file_type='stl')), file_type='stl')
    assert J.solid_ok(stl), 'the STL round trip broke the solid'
    r = np.hypot(tm.vertices[:, 0], tm.vertices[:, 2])
    assert abs(r.min() * 2 - ID) < 0.03, r.min() * 2                         # the exact bore
    T = rep['wire_mm'][1]
    assert T >= rep['wire_floor_mm'] and rep['jaw_mm'] - B.RIDGE_D >= rep['jaw_floor_mm'], rep
    assert rep['end_clearance_mm'] >= B.END_CLEAR - 1e-6, rep
    assert 380 < rep['turn_deg'] < 400, rep                                   # once round, the ends passing
    assert 150 < rep['volume_mm3'] < 350, rep                                 # ≈ 2.3–5.4 g in 18k
    assert len(gems) == 2 and {g.setting for g in gems} == {'jaw'} and all(g.shape == 'round' for g in gems)
    k = B._gem_dims(D_STONE)
    head, info = B.jaw_head(D_STONE, rep['wire_mm'][0], T)
    r_o = ID / 2 + T
    phi = math.radians(rep['spread_deg'] / 2)
    ends = [(phi, rep['offset_mm'] / 2), (-phi, -rep['offset_mm'] / 2)]
    zg = info['z_girdle'] + k['girdle'] / 2
    for (a, y), g in zip(ends, gems):
        assert np.allclose(g.position, local(a, y, r_o, 0, 0, zg), atol=0.01)  # the report rounds φ
        for s in (1, -1):
            assert metal_at(man, local(a, y, r_o, 0, s * (D_STONE / 2 + 0.15), zg))      # the jaw beyond the girdle
            assert not metal_at(man, local(a, y, r_o, 0, s * (D_STONE / 2 - 0.15), zg))  # the stone inside it
            assert metal_at(man, local(a, y, r_o, 0, s * (info['gap'] / 2 + 0.1), info['z_top'] - B.RIDGE_D - 0.1))
        assert not metal_at(man, local(a, y, r_o, 0, 0, -T + 0.2))           # the light hole to the finger
        culet = local(a, y, r_o, 0, 0, info['z_girdle'] - k['pavilion'])
        assert np.hypot(culet[0], culet[2]) >= ID / 2 + B.CULET_OVER_BORE - 1e-6
    print(f"N4 bypass: {rep['volume_mm3']} mm³, wire {rep['wire_mm']} mm, jaws {rep['jaw_mm']} (bite "
          f"{rep['bite_mm']}, {rep['ridges_per_jaw']} ridges), ends {rep['offset_mm']} mm apart, clearance "
          f"{rep['end_clearance_mm']} mm")


def test_karats_and_sizes():
    _, _, r22 = B.build(ID, D_STONE, 2, karat=22, ridges=False)
    assert r22['wire_mm'][1] >= 2.35 and r22['jaw_mm'] - B.RIDGE_D >= r22['jaw_floor_mm'] == 0.65, r22
    for us_id in (14.88, 19.84):                                              # US 4, US 10
        man, gems, rep = B.build(us_id, 3.0, 2, ridges=False)
        assert rep['solid'] and rep['bodies'] == 1 and rep['end_clearance_mm'] >= B.END_CLEAR - 1e-6, rep
    man, gems, rep = B.build(ID, D_STONE, 1, ridges=False)
    assert rep['solid'] and rep['bodies'] == 1 and len(gems) == 1, rep
    print('22k floors (wire 2.35+), US 4 / US 10, a single stone: one solid each')


def test_region():
    """escalate.step_regions on a stand-in Tripo band: the ring is replaced, the gems come back as export.Stone."""
    spec = reading('N4')
    tripo = trimesh.creation.annulus(ID / 2 - 0.3, ID / 2 + 1.6, 2.4, sections=128)
    tripo.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))  # finger axis Y
    assert 'bypass' in E.region_targets(spec)
    (out, settings), rep = E.step_regions(tripo, spec, Rec(D_STONE), ['bypass'], 'diamond', 18, ID)
    assert rep['verdict'] == 'pass' and rep['rebuilt'][0]['region'] == 'bypass', rep
    assert rep['replaces_ring'], rep  # the Tripo seats go with the old ring
    assert len(settings[0].gems) == 2 and not settings[0].stones
    rb = rep['rebuilt'][0]
    assert rb['tripo_width_mm'] is not None and abs(rb['wire_mm'][0] - rb['tripo_width_mm']) < 1e-3, rb
    r = np.hypot(out.vertices[:, 0], out.vertices[:, 2])
    assert abs(r.min() * 2 - ID) < 0.03
    try:
        E.step_regions(tripo, reading('N1'), Rec(D_STONE), ['bypass'], 'diamond', 18, ID)
        raise AssertionError('a channel eternity is not a bypass')
    except E.NoRegion:
        pass
    print('escalate region bypass: Tripo ring replaced at the exact ID; a non-bypass design is skipped')


def test_main_path():
    """A bypass with jaw-set ends is a standard construction (ledger #52): job.ring_geometry rebuilds it on the
    first attempt, so the ladder never spends an attempt repeating it; N1/N3 keep only their channel band."""
    import retry as R
    assert E.main_path_regions(reading('N4')) == ['bypass']
    assert E.main_path_regions(reading('N1')) == ['channel_band']
    plain = reading('N4')
    plain.stones[0].count = 3
    assert E.main_path_regions(plain) == [] and E.main_path_regions(None) == []

    class Ctx:
        base, glb, run_params = {}, None, {'regions'}
    real = R._spec
    R._spec = lambda ctx: reading('N4')  # noqa: E731
    try:
        R.plan_region('bypass')(Ctx, None)
        raise AssertionError('the ladder repeats the main-path bypass rebuild')
    except R.Unavailable as e:
        assert 'main path' in str(e), e
    finally:
        R._spec = real
    print('main path: N4 rebuilt as a clean bypass on attempt 1; the ladder skips the repeat')


def test_rebuilt_judgment():
    """The gate replays N4's judgment of the rebuilt form ('N4+bypass', MATCH) only on an attempt whose regions step
    rebuilt the bypass; the Tripo form keeps its PARTIAL."""
    sys.path.insert(0, str(ROOT / 'tools'))
    import judge
    import launch_gate as G
    import verify as V
    j = G.judgments_for('N4', 'gate')
    assert {'N4', 'N4+bypass'} <= set(j), set(j)
    assert judge.rubric_verdict(judge.parse_judgment(j['N4'])) == judge.PARTIAL
    assert judge.rubric_verdict(judge.parse_judgment(j['N4+bypass'])) == judge.MATCH

    class View:
        def __init__(self, rebuilt):
            self.rep = {'rebuilt': [{'region': r} for r in rebuilt]}

        def step_report(self, name):
            return self.rep if name == 'regions' else None

    vision = judge.RecordedVisionProvider(j)
    assert V.judgment_key(View(['bypass']), vision, 'N4') == 'N4+bypass'
    assert V.judgment_key(View([]), vision, 'N4') == 'N4'
    print('rebuilt-form judgment: N4+bypass MATCH replayed only after the bypass region')


if __name__ == '__main__':
    test_plan()
    test_n4()
    test_karats_and_sizes()
    test_region()
    test_main_path()
    test_rebuilt_judgment()
    print('test_bypass: OK')
