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


if __name__ == '__main__':
    test_pave()
    test_lattice()
    test_no_region()
    print('test_escalate: OK')
