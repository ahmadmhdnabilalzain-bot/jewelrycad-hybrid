"""Self-check for engine/channel_band.py (launch gate #244): the gate's two channel eternities, N1 (full, carré)
and N3 (half, baguettes, milgrain), from their recorded readings. Checks the plan, one closed solid at the exact
ID, the construction floors, every stone read placed with a measurable seat (judge's pavé-seat floor check: 0 pits
on the Tripo forms), the plain back of a half eternity, and the escalate region on a stand-in Tripo mesh."""

import json
import math
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import channel_band as C
import design_spec as D
import escalate as E
import judge as J

ROOT = Path(__file__).resolve().parents[1]
ID = 17.32  # US 7, the gate's order


def reading(key):
    d = json.loads((ROOT / 'analysis' / 'bench_complex' / 'readings.json').read_text())
    d = d.get('readings', d)[key]
    return D.from_dict(d.get('design_spec', d.get('spec', d)))


class Rec:
    def __init__(self, w, L=None):
        self.stones = [{'size': {'width': w, 'length': L or w}}]


def radii(man_or_mesh):
    v = np.asarray(man_or_mesh.vertices)
    return np.hypot(v[:, 0], v[:, 2]), v


def seat_check(mesh, spec):
    pts, _ = J.sample_surface(mesh, J.SEAT_POINTS)
    return J.compare_pave_seats(J.pave_seat_layout(pts), [s.__dict__ for s in spec.stones])


def test_plan():
    n1, n3 = C.plan(reading('N1')), C.plan(reading('N3'))
    assert n1 == {'group': 0, 'shape': 'asscher', 'count': 34, 'full': True, 'milgrain': False}, n1
    assert n3 == {'group': 0, 'shape': 'baguette', 'count': 11, 'full': False, 'milgrain': True}, n3
    sol = reading('N1')
    sol.stones[0].setting = 'pave'
    assert C.plan(sol) is None and 'channel_band' not in E.region_targets(sol)
    assert E.region_targets(reading('N1'))[0] == 'channel_band'
    print('plan: N1 full carré eternity, N3 half baguette eternity with milgrain; pavé is not a channel band')


def test_full_eternity():
    spec = reading('N1')
    mesh, settings, rep = C.rebuild(None, spec, Rec(2.25), ID, 18)
    gems = settings[0].gems
    assert rep['solid'] and mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1, rep
    assert rep['stones'] == rep['stones_read'] == 34 == len(gems), rep           # the count read closes the band
    assert rep['stone_fitted_mm'] < 2.25 and rep['girdle_gap_mm'] >= C.STONE_GAP - 1e-6, rep
    r, v = radii(mesh)
    assert abs(r.min() * 2 - ID) < 0.02, r.min() * 2                              # the bore is the ordered ID
    assert rep['wall_mm'] >= 0.55 - 1e-6 and rep['thickness_mm'] >= 1.0, rep     # 18k bezel wall, fashion band
    top = max(gems, key=lambda g: g.position[2])
    assert abs(top.position[0]) < 1e-6 and top.direction[2] > 0.99, top          # a stone at the head, +Z out
    assert all(math.hypot(g.position[0], g.position[2]) < r.max() for g in gems)  # tables under the wall top
    pv = seat_check(mesh, spec)
    assert pv is not None and pv.verdict != J.DIFFERENT, pv                       # the Tripo form had 0 pits
    print(f"N1 full eternity: {rep['stones']} carré {rep['stone_mm']} mm, band {rep['width_mm']} x "
          f"{rep['thickness_mm']} mm, {rep['volume_mm3']} mm³; seats {pv.verdict} ({pv.notes})")


def test_half_eternity():
    spec = reading('N3')
    mesh, settings, rep = C.rebuild(None, spec, Rec(1.4, 2.6), ID, 18)
    gems = settings[0].gems
    assert rep['solid'] and mesh.is_watertight and len(mesh.split(only_watertight=False)) == 1, rep
    assert rep['stones'] == 11 == len(gems) and not rep['full'] and rep['arc_deg'] < 180, rep
    assert rep['milgrain_beads'] > 40, rep
    assert all(g.shape == 'baguette' and abs(g.x_axis[1]) > 0.99 for g in gems)   # 2.6 long across the band
    r, v = radii(mesh)
    bottom = v[:, 2] < -ID / 4                                                     # the back stays a plain band
    assert abs(r[bottom].min() * 2 - ID) < 0.02 and r[bottom].max() <= ID / 2 + rep['thickness_mm'] + 1e-3
    a = trimesh.creation.annulus(ID / 2, ID / 2 + rep['thickness_mm'], rep['width_mm'], sections=360)
    assert mesh.volume < a.volume                                                  # the channel is cut
    pv = seat_check(mesh, spec)
    assert pv is not None and pv.verdict != J.DIFFERENT, pv
    print(f"N3 half eternity: {rep['stones']} baguettes over {rep['arc_deg']}°, {rep['milgrain_beads']} milgrain "
          f"grains, band {rep['width_mm']} x {rep['thickness_mm']} mm; seats {pv.verdict}")


def test_region():
    """escalate.step_regions on a stand-in Tripo band: the ring is replaced, gems come back as export.Stone."""
    spec = reading('N3')
    tripo = trimesh.creation.annulus(ID / 2 - 0.3, ID / 2 + 1.6, 2.8, sections=128)
    tripo.apply_transform(trimesh.transformations.rotation_matrix(math.pi / 2, [1, 0, 0]))  # finger axis Y
    (out, settings), rep = E.step_regions(tripo, spec, Rec(1.4, 2.6), ['channel_band'], 'diamond', 18, ID)
    assert rep['verdict'] == 'pass' and rep['rebuilt'][0]['region'] == 'channel_band', rep
    assert len(settings[0].gems) == 11 and not settings[0].stones
    rb = rep['rebuilt'][0]
    assert rb['tripo_width_mm'] is not None
    # sized to the AI band (2.8 wide): opening = band - 2 walls, the baguette's 2.6 x 1.4 proportions kept
    assert abs(rb['stone_mm'][0] - (2.8 - 2 * 0.55) / 0.93) < 0.02 and rb['width_mm'] <= 2.8 + 1e-3, rb
    assert 140 <= rb['arc_deg'] <= 175, rb                                          # a half eternity's row
    r, _ = radii(out)
    assert abs(r.min() * 2 - ID) < 0.02
    plain = reading('N3')
    plain.stones[0].setting = 'pave'
    try:
        E.step_regions(tripo, plain, Rec(1.4, 2.6), ['channel_band'], 'diamond', 18, ID)
        raise AssertionError('a pavé band is not a channel band')
    except E.NoRegion:
        pass
    print('escalate region channel_band: Tripo band replaced at the exact ID; a non-channel design is skipped')


def test_main_path():
    """#254: a centre-less channel eternity is rebuilt on the job's first attempt (job.ring_geometry adds the
    main-path regions), so the escalation ladder does not spend an attempt repeating it; other rings keep the
    Tripo form until an escalation asks for a region."""
    import retry as R
    for key in ('N1', 'N3'):
        assert E.main_path_regions(reading(key)) == ['channel_band'], key
    plain = reading('N3')
    plain.stones[0].setting = 'pave'
    assert E.main_path_regions(plain) == [] and E.main_path_regions(None) == []

    class Ctx:
        base, glb, run_params = {}, None, {'regions'}
    spec_of, real = {}, R._spec
    R._spec = lambda ctx: spec_of['spec']  # noqa: E731 (the ladder reads the spec from the attempt's report)
    try:
        for key in ('N1', 'N3'):
            spec_of['spec'] = reading(key)
            try:
                R.plan_region('channel_band')(Ctx, None)
                raise AssertionError(f'{key}: the ladder repeats the main-path rebuild')
            except R.Unavailable as e:
                assert 'main path' in str(e), e
        spec_of['spec'] = plain
        try:
            R.plan_region('channel_band')(Ctx, None)
            raise AssertionError('a pavé band has no channel_band region')
        except R.Unavailable as e:
            assert 'no channel_band region' in str(e), e
        assert R.plan_region('surface_pave')(Ctx, None)['regions'] == ['surface_pave']
    finally:
        R._spec = real
    print('main path: N1 and N3 rebuild the channel band on attempt 1; the ladder never repeats it')


if __name__ == '__main__':
    test_plan()
    test_full_eternity()
    test_half_eternity()
    test_region()
    test_main_path()
    print('test_channel_band: OK')
