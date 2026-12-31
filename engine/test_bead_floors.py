"""Bead floors the pool states, held by the setting library.  python engine/test_bead_floors.py"""
import inspect
import re
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import trimesh

import channel_band
import complex_seats
import escalate
import parts
import seats as S
import surface_pave as sp
import synth
from cad import heads, shank_loop


def patch() -> S.SurfacePatch:
    return S.SurfacePatch('plane', np.eye(4), 6.0, 4.0)


def test_pave_beads_hold_the_karat_floor():
    for karat, floor in ((21, .50), (22, .55)):
        made = S.pave_field(patch(), 1.0, karat=karat)
        assert made.meta['bead_d'] >= floor, (karat, made.meta['bead_d'])
        try:
            S.pave_field(patch(), 1.0, karat=karat, bead_d=floor - .03)
            raise AssertionError(f'a bead under {floor} was made in {karat}k')
        except ValueError as e:
            assert f'{karat}k' in str(e), e
    assert S.pave_field(patch(), 1.1, bead_d=.45, karat=18).meta['bead_d'] == .45     # 18k as before
    try:
        S.pave_field(patch(), 0.9, karat=22)
        raise AssertionError('22k micro pave was made')
    except ValueError as e:
        assert '22k' in str(e), e


def _cap():
    """A shallow dome, its top paved."""
    tm = trimesh.creation.icosphere(subdivisions=5, radius=6.0)
    return sp.SurfaceRegion(tm, lambda p: p[:, 2] > 5.0, 1.2)


def test_surface_pave_holds_the_karat_floor():
    """The job's pave on a sculpted skin took no karat: a 22k order got 0.40 beads where the floor is 0.55."""
    st = sp.surface_pave(_cap(), 1.0, skin=0.8, karat=22)
    assert st.stones and st.meta['bead_d'] >= .55, st.meta['bead_d']
    assert sp.surface_pave(_cap(), 1.0, skin=0.8).meta['bead_d'] == .4            # 18k as before


def test_the_drawn_pave_heads_hold_the_karat_floor():
    assert heads.pave_field(3.0, 4.0, 1.0, karat=22).meta['bead_d'] >= .55
    assert heads.pave_band(17.0, 1.8, 3.5, 60, 1.0, karat=22).meta['bead_d'] >= .55


def test_the_job_and_the_escalation_hand_the_orders_karat_to_the_pave():
    seen = {}

    def stop(*a, **k):
        seen.update(k)
        raise _Seen

    was = sp.surface_pave
    sp.surface_pave = stop
    try:
        det = NS(fields=[NS(area_mm2=40.0, face_mask=np.ones(12, bool))])
        regions = NS(get=lambda *a: None)
        mesh = trimesh.creation.box([2, 2, 2])
        for call in (lambda: complex_seats.pave_settings(mesh, det, {'fields': [0], 'width_mm': 1.1}, 'cz', 22,
                                                         regions=regions),):
            try:
                call()
            except _Seen:
                pass
    finally:
        sp.surface_pave = was
    assert seen.get('karat') == 22, seen
    assert 'karat' in inspect.signature(escalate.rebuild_pave).parameters
    assert re.search(r'rebuild_pave\([^)]*karat', inspect.getsource(escalate.step_regions))
    assert 'karat=karat' in inspect.getsource(escalate.rebuild_pave)


def test_the_job_skips_22k_micro_pave_by_name_instead_of_breaking():
    det = NS(fields=[NS(area_mm2=40.0, face_mask=np.ones(12, bool))])
    said = []
    out, _ = complex_seats.pave_settings(trimesh.creation.box([2, 2, 2]), det, {'fields': [0], 'width_mm': 0.9}, 'cz', 22,
                                         regions=NS(get=lambda *a: None), skipped=said)
    assert not out and said and '22k' in said[0]['reason'], said


def test_synth_draws_no_22k_micro_pave_and_passes_its_karat():
    for seed in range(400):
        p = synth.sample_params({'seed': seed, 'piece': 'piece.pendant', 'head': 'head.signet', 'shank': None,
                                 'pave': 'pave.flat', 'ornament': None, 'finding': None, 'defect': None})
        assert p['karat'] != 22 or p['pave']['stone_d'] >= 1.0, (seed, p['pave'])
    assert "karat=self.p.get('karat', 18)" in inspect.getsource(synth.Builder.pave_flat).replace('"', "'")
    assert "karat=self.p.get('karat', 18)" in inspect.getsource(synth.Builder.pave_cyl).replace('"', "'")


class _Seen(Exception):
    pass


def test_milgrain_beads_are_at_least_as_large_as_stuller_draws_them():
    """DQ-021: bead at least 0.4 mm; beads must not touch (PV-017, 0.01)."""
    assert channel_band.MILGRAIN_D >= .4 and channel_band.MILGRAIN_PITCH - channel_band.MILGRAIN_D >= .01


def test_a_pave_part_must_say_its_karat_and_a_22k_micro_one_says_what_works_instead():
    for build in (lambda **kw: parts.pave_link(12.0, 6.0, melee=0.9, **kw), lambda **kw: parts.pave_drop(melee=0.9, **kw)):
        try:
            build()
        except TypeError as e:
            assert 'karat' in str(e)
        else:
            raise AssertionError('a pavé part was built without a karat')
        try:
            build(karat=22)
        except ValueError as e:
            assert all(w in str(e) for w in ('22k', '1.0 mm and up', '18k', 'plain plate')), e
        else:
            raise AssertionError('0.9 pavé built in 22k')
        assert build(karat=18).stones
    assert parts.pave_link(12.0, 6.0, melee=1.0, karat=22).stones


def test_cad_beads_start_at_the_floor_of_their_karat():
    from cad.bracelets import station
    from cad import plan
    for k, floor in ((21, .50), (22, .55)):
        assert S.bead_floor(1.0, k) >= floor
    row = [plan._loose_placement({'shape': 'round', 'size_mm': [1.0], 'position': [1.05 * i, 0, 0]}, 'p') for i in range(3)]
    for k, floor in ((21, .50), (22, .55)):
        for b in shank_loop._row_beads(row, karat=k):
            box = b.bounding_box()
            assert box[3] - box[0] >= floor - .01, (k, box[3] - box[0])


def test_no_head_function_guesses_the_karat():
    """A 22k order that forgets to say so must fail, not get an 18k head."""
    import inspect
    from cad import free_prongs, heads as H
    for fn in (H.prong_d, H.claw_head, H.bezel_head, H.halo_head, H.cluster_head, H.pave_field,
               H.pave_band, free_prongs.head):
        karat = inspect.signature(fn).parameters.get('karat')
        assert karat is not None and karat.default is inspect.Parameter.empty, f'{fn.__name__} takes 18 when not told'
    for layout in (H.claw_layout, lambda s, L, W: free_prongs.layout(s, L, W, [0, 180], karat=18)):
        try:
            layout('round', 4.0, 4.0)
        except TypeError as e:
            assert 'karat' in str(e)
        else:
            raise AssertionError('a layout with neither a claw Ø nor a karat took 18')


def test_a_motif_centre_is_built_for_the_order_karat():
    from cad import motif_heads as M
    soft, hard = M._star_centre(4.0, 4, 2.0, karat=22), M._star_centre(4.0, 4, 2.0, karat=18)
    assert soft.shape.volume() > hard.shape.volume() * 1.01, 'the 22k claws are no heavier than the 18k ones'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
