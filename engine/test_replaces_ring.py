"""Self-check for #282: a ring whose region rebuilds the whole ring at the ordered ID from the unfitted AI band
(bypass N4, a bar ring, a pavé dome) does not fit the Tripo band to the order (step_shank); a ring whose regions keep
the band (H1, a plain pavé field, a channel band) runs the shank step unchanged; and a whole-ring region that finds
nothing to rebuild falls back to the fitted band. The geometry steps are stubbed (under 1 s): the shank, seats and
regions modules have their own tests."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent))
import design_spec as D
import escalate as E
import job as J

ROOT = Path(__file__).resolve().parents[1]


def reading(key):
    d = json.loads((ROOT / 'analysis' / 'bench_complex' / 'readings.json').read_text())
    d = d.get('readings', d)[key]
    return D.from_dict(d.get('design_spec', d.get('spec', d)))


def dome():
    return NS(stones=[NS(role='melee', setting='pave', count=200, arrangement='pave_field', field_rel=None)],
              piece=NS(category='ring', type='ring.cocktail.dome'), head=NS(style='head.dome_pave'), openwork=True,
              motifs=['custom:ribs'], techniques=[], styles=[], findings=[], notes='')


def test_predicate():
    n4 = reading('N4')
    assert E.replaces_ring(n4, E.main_path_regions(n4)) == 'bypass'
    for key in ('N1', 'N3'):  # a channel band measures the fitted band's thickness: its band is still fitted
        s = reading(key)
        assert E.main_path_regions(s) == ['channel_band'] and E.replaces_ring(s, ['channel_band']) is None, key
    assert E.replaces_ring(dome(), ['pave_dome', 'surface_pave', 'lattice']) == 'pave_dome'
    assert E.replaces_ring(dome(), ['surface_pave']) is None  # only for a region that is asked for
    plain = reading('N4')
    plain.stones[0].count = 3
    assert E.replaces_ring(plain, E.main_path_regions(plain) + ['surface_pave', 'shank']) is None
    assert E.replaces_ring(None, ['bypass']) is None
    assert E.replaces_ring(n4, []) is None and E.replaces_ring(n4, None) is None
    print('replaces_ring: N4 bypass, a pavé dome on the ladder; channel bands and plain rings keep their fitted band')


class Mesh:
    def __init__(self, tag):
        self.tag = tag


def run(spec, regions, rebuilt):
    """ring_geometry with stubbed steps. rebuilt: the whole-ring regions the regions step rebuilds (None: the
    step fails). Returns (shank calls, the mesh delivered, the step records)."""
    calls, saved = [], {n: getattr(J, n) for n in ('step_repair', 'step_canonicalise', 'step_symmetry', 'step_shank',
                                                    'detect_and_seat', 'step_gallery', 'step_inlays', 'step_regions',
                                                    'step_finish')}

    def shank(mesh, target_id, rec, mode, spec):
        calls.append(mesh.tag)
        return Mesh(mesh.tag + '+fitted'), {'verdict': 'pass'}

    def regions_step(mesh, spec, rec, regions, *a):
        assert rec == 'measured', 'ORCH-26: the rebuilt regions use the stone sizes measured on the mesh'
        if rebuilt is None:
            raise E.NoRegion('nothing to rebuild')
        return (Mesh('cad'), [], bool(rebuilt)), {'verdict': 'pass', 'whole_ring': list(rebuilt)}

    J.step_repair = lambda m, floor: (m, {'verdict': 'pass'})
    J.step_canonicalise = lambda m, *a: (m, {'verdict': 'pass'})
    J.step_symmetry = lambda m, s: (m, {'verdict': 'pass'})
    J.step_shank = shank
    J.detect_and_seat = lambda steps, keep, m, spec, rec, *a: (m, [], [], None, [], 'measured')
    J.step_gallery = lambda m, *a: (None, {'verdict': 'n/a'})
    J.step_inlays = lambda m, *a: ((m, [], [('enamel', m.tag, {})], [], None), {'verdict': 'pass', 'stones': []})
    J.step_regions = regions_step
    J.step_finish = lambda m, base, *a: (None, {'verdict': 'n/a', 'base': None if base is None else base.tag})
    try:
        steps = J.Steps()
        out = J.ring_geometry(steps, lambda n, m: m, Mesh('tripo'), spec, None, None, 'diamond', True, '18k', True,
                              17.32, 'fit', regions, False)
    finally:
        for n, f in saved.items():
            setattr(J, n, f)
    assert [s[1] for s in out[3]] == ['cad' if rebuilt else 'tripo+fitted'], \
        f'NOTESA-03: the inlays belong in the ring that is delivered: {out[3]}'
    return calls, out[0], steps.records


def test_ring_geometry():
    # N4 (bypass, main path): the Tripo band is never fitted; the shank step reads n/a, so the job stays 'ok'
    calls, mesh, recs = run(reading('N4'), [], ['bypass'])
    assert calls == [] and mesh.tag == 'cad', (calls, mesh.tag)
    sh = [r for r in recs if r['step'] == 'shank']
    assert len(sh) == 1 and sh[0]['status'] == 'ok' and sh[0]['verdict'] == 'n/a', sh
    assert sh[0]['report']['replaced_by'] == 'bypass' and J.summarise(recs) == 'ok'
    fin = [r for r in recs if r['step'] == 'finish']  # nothing of the Tripo skin is left to finish (#312)
    assert len(fin) == 1 and fin[0]['report']['base'] is None, fin
    # a pavé dome: the same
    calls, mesh, _ = run(dome(), ['surface_pave'], ['pave_dome'])
    assert calls == [] and mesh.tag == 'cad'
    # the bypass region found nothing to rebuild: the band is fitted to the order and the rest re-run on it
    calls, mesh, recs = run(reading('N4'), [], None)
    assert calls == ['tripo'] and mesh.tag == 'tripo+fitted', (calls, mesh.tag)
    assert [r['step'] for r in recs].count('shank') == 2 and [r['step'] for r in recs[-3:]] == ['regions', 'inlays', 'finish']
    last = next(r for r in reversed(recs) if r['step'] == 'shank')  # verify reads the last record of a step
    assert last['verdict'] == 'pass' and 'replaced_by' not in (last.get('report') or {})
    assert next(r for r in reversed(recs) if r['step'] == 'finish')['report']['base'] == 'tripo+fitted'
    # a ring whose region keeps the band (a pavé field on H1-like metal): the shank step runs unchanged, once
    plain = reading('N4')
    plain.stones[0].count = 3
    calls, mesh, recs = run(plain, ['surface_pave'], [])
    assert calls == ['tripo'] and [r['step'] for r in recs].count('shank') == 1
    # no region at all
    calls, _, _ = run(plain, [], [])
    assert calls == ['tripo']
    print('ring_geometry: whole-ring regions skip the Tripo band fit; a failed rebuild and plain rings fit it')


if __name__ == '__main__':
    test_predicate()
    test_ring_geometry()
    print('test_replaces_ring: OK')
