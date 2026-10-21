"""Run: uv run python engine/test_escalate.py (the escalation's region rebuilds on a real mesh: a plain band in the
canonical frame, finger axis Y, top +Z; the merged surface_pave and lattice modules do the geometry)."""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import escalate as E  # noqa: E402


def band():
    m = trimesh.creation.annulus(8.5, 10.5, 6.0, sections=128)
    m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return m


def spec(**kw):
    base = dict(stones=[], piece=NS(category='ring', type='ring.band'), motifs=[], techniques=[], styles=[],
                openwork=False, findings=[], notes='')
    return NS(**{**base, **kw})


def test_pave():
    s = spec(stones=[NS(role='melee', setting='pave', count=20, arrangement='pave_field', field_rel=None)])
    rec = NS(stones=[{'size': {'width': 1.2, 'length': 1.2}}])
    out, settings, rep = E.rebuild_pave(band(), s, rec, 'cz', 17.0)
    n = sum(len(st.stones) for st in settings)
    assert n >= 8 and out.is_watertight, rep
    (mesh, st), r = E.step_regions(band(), s, rec, ['surface_pave', 'shank', 'findings'], 'cz', 18, 17.0)
    assert r['rebuilt'] and 'findings' in r['skipped'] and 'shank' not in r['skipped'], r
    print(f'pavé region: {n} stones on the band top, watertight')


def test_lattice():
    s = spec(openwork=True, motifs=['motif.lattice'])
    assert E.wants_lattice(s) == 'hex' and E.wants_lattice(spec()) is None
    out, settings, rep = E.rebuild_lattice(band(), s)
    assert len(out.faces) > len(band().faces) and rep['pattern'] == 'hex', rep
    print('lattice region: hex relief rebuilt')


def test_no_region():
    try:
        E.step_regions(band(), spec(), NS(stones=[]), ['surface_pave', 'lattice'], 'cz', 18, 17.0)
    except E.NoRegion as e:
        assert 'surface_pave' in str(e) and 'lattice' in str(e)
    else:
        raise AssertionError('a design without pavé or lattice must not report a rebuild')
    print('no region: the step fails honestly')


def test_pave_dome():
    """A pavé dome reading (pavedome, #231): the whole ring is rebuilt as the designer's tile dome, at the exact
    finger size, with its own pavé; surface_pave and lattice are not run on top; the old seats are dropped."""
    s = spec(stones=[NS(role='melee', setting='pave', count=200, arrangement='pave_field', field_rel=None)],
             piece=NS(category='ring', type='ring.cocktail.dome'), head=NS(style='head.dome_pave'), openwork=True,
             motifs=['custom:ribs'])
    assert E.wants_pave_dome(s) and not E.wants_pave_dome(spec())
    assert E.region_targets(s)[0] == 'pave_dome' and 'pave_dome' not in E.region_targets(spec())
    rec = NS(stones=[{'size': {'width': 1.0, 'length': 1.0}}])  # the gate's recommendation: 1.0 melee (#247)
    (mesh, st), r = E.step_regions(band(), s, rec, ['pave_dome', 'surface_pave', 'lattice'], 'cz', 18, 17.32)
    assert r['replaces_ring'] and [d['region'] for d in r['rebuilt']] == ['pave_dome'], r
    assert set(r['skipped']) == {'surface_pave', 'lattice'}, r['skipped']
    assert mesh.is_watertight and mesh.body_count == 1
    bore = np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 2]).min()
    assert abs(bore - 17.32 / 2) < 0.02, bore
    n = sum(len(x.stones) for x in st)
    assert n >= 50 and r['rebuilt'][0]['pave']['sealed_voids'] == 0, r['rebuilt'][0]['pave']
    # 200 stones read: the melee is sized to the count (0.8, a1's own), not the recommended 1.0 (124 on the gate dome)
    assert r['rebuilt'][0]['pave']['stone_d'] == 0.8 and n >= 100, r['rebuilt'][0]['pave']
    print(f'pave_dome region: {n} stones, {mesh.volume:.0f} mm³, bore {2 * bore:.2f}')


if __name__ == '__main__':
    test_pave()
    test_lattice()
    test_no_region()
    test_pave_dome()
    print('test_escalate: OK')
