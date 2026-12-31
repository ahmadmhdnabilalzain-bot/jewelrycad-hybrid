"""The band builders say which part of their band is plain (from what they were given, never from the finished mesh),
and the sign-off then refuses a ripple planted there."""
from dataclasses import replace
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d
import numpy as np
import seats
import trimesh
from cad import freeform_function as F
from cad.freeform_types import FingerHole

from bench import checklist, ripple, wires

BORE = 17.35


def _ringed(band: wires.RingBand, paths) -> trimesh.Trimesh:
    metal = wires.solid(None, [], band, step=0.06) if not paths else wires.solid(_Flat(), paths, band, step=0.06)
    return seats.manifold_to_trimesh(seats.trimesh_to_manifold(metal) - wires.finger_hole(BORE))


class _Flat:
    """A chart that lays (s, v) on the band's head: s mm of arc from the top, v along the finger, on a 1.2 mm band."""
    r = BORE / 2 + 1.2

    def place(self, s, v, lift=0.0):
        a, r = np.asarray(s) / self.r, self.r + np.asarray(lift)
        return np.stack([r * np.sin(a), np.asarray(v) * np.ones_like(a), r * np.cos(a)], -1)

    def normal(self, s, v):
        a = np.asarray(s) / self.r
        return np.stack([np.sin(a), np.zeros_like(a), np.cos(a)], -1)


BAND = wires.RingBand(BORE, width=2.0, thickness=1.2, back_width=2.2, back_thickness=1.5)
WIRE = wires.Wire('across', ((-6.0, -0.6), (0.0, 0.6), (6.0, -0.6)), 0.8, 0.6)


def _planted(metal: trimesh.Trimesh, arc_deg: float, peak: float = 0.05) -> trimesh.Trimesh:
    """A ripple on the outside of the band, inside the declared arc."""
    v = np.array(metal.vertices)
    theta, r = np.arctan2(v[:, 0], -v[:, 2]), np.hypot(v[:, 0], v[:, 2])
    on = (np.abs(theta) < np.radians(arc_deg)) & (r > BORE / 2 + 0.9)
    v[:, [0, 2]] *= ((r + on * peak / 2 * np.sin(30 * theta)) / r)[:, None]
    return trimesh.Trimesh(v, metal.faces, process=False)


def test_a_bare_band_is_plain_all_round():
    said = wires.plain_band(BAND, [])
    assert said['plain_arc_deg'] == 180.0, said
    section = dict(said['plain_section'])
    assert abs(section[0.0] - 1.5) < 1e-9 and abs(section[180.0] - 1.2) < 1e-9, section


def test_the_plain_arc_stops_before_what_is_laid_on_the_band():
    paths = WIRE.paths(_Flat())
    said = wires.plain_band(BAND, paths)
    reach = 180.0 - np.degrees(6.0 / _Flat.r)          # the wire ends this far from the bottom
    assert reach - 12.0 < said['plain_arc_deg'] < reach, (said['plain_arc_deg'], reach)
    # a setting given as (centre, radius) at the bottom leaves no plain band to declare
    assert wires.plain_band(BAND, paths, around=[((0.0, 0.0, -(BORE / 2 + 1.5)), 1.0)]) == {}
    # something that floats clear of the band does not shorten it
    assert wires.plain_band(BAND, [], around=[((0.0, 0.0, -20.0), 1.0)])['plain_arc_deg'] == 180.0


def test_the_sign_off_passes_the_declared_band_and_refuses_a_ripple_planted_in_it():
    said = wires.plain_band(BAND, WIRE.paths(_Flat()))
    metal = _ringed(BAND, [WIRE])
    arc = said['plain_arc_deg']
    assert ripple.measure(metal, arc) < 0.01 and ripple.off_section(metal, arc, said['plain_section']) < 0.01
    order = checklist.Order('ring', inner_diameter_mm=BORE - 0.1, **said)
    with tempfile.TemporaryDirectory() as out:
        honest = checklist.sign_off(metal, [], order, out, photo_stones=[])
        assert not [f for f in honest['failing'] if 'ripple' in f], honest['failing']
    with tempfile.TemporaryDirectory() as out:
        bad = checklist.sign_off(_planted(metal, arc), [], order, out, photo_stones=[])
        assert any('ripple' in f for f in bad['failing']), bad['failing']


def test_a_band_open_at_the_head_is_measured_too():
    """Its section is one C-shaped loop, not two rings (ring008): the bore and the outside are still two faces."""
    metal = _ringed(wires.RingBand(BORE, width=2.0, thickness=1.5), [])
    gap = m3d.Manifold.cube((5.0, 6.0, 4.0), True).translate((0.0, 0.0, BORE / 2 + 1.0))
    open_band = seats.manifold_to_trimesh(seats.trimesh_to_manifold(metal) - gap)
    honest = ripple.measure(open_band, 120.0)
    assert honest is not None and honest < 0.01, honest
    assert ripple.measure(_planted(open_band, 120.0), 120.0) > ripple.LIMIT_MM
    assert ripple.measure(open_band, 170.0) is None, 'the gap is not a band'


def test_an_exact_shank_says_its_plain_arc_and_section():
    said = F.plain_shank(FingerHole(BORE), width=2.0, thickness=1.2)
    assert 60.0 < said['plain_arc_deg'] < 90.0, said          # short of the blended join
    # the body: a thicker ring with a 0.1 ripple all round, which the exact band must replace
    ring = _ringed(wires.RingBand(BORE, width=2.6, thickness=1.6), [])
    rough = _planted(ring, 180.0, 0.1)
    out = seats.manifold_to_trimesh(F.exact_shank(seats.trimesh_to_manifold(rough), FingerHole(BORE), 2.0, 1.2))
    arc = said['plain_arc_deg']
    assert ripple.measure(out, arc) <= ripple.LIMIT_MM
    assert ripple.off_section(out, arc, said['plain_section']) <= ripple.LIMIT_MM
    assert ripple.measure(_planted(out, arc), arc) > ripple.LIMIT_MM


def test_a_lighter_version_is_thinner_and_still_the_same_order():
    """rg230: each version declares the section it was built with. That is no change to the customer's order; a lighter
    version declaring another arc, or none, is."""
    from types import SimpleNamespace

    from bench import checklist
    from jeweller.handover import _differs

    order = checklist.Order('ring', inner_diameter_mm=17.35, plain_arc_deg=90.0, plain_section=((0, 1.0), (180, 1.05)))
    piece = SimpleNamespace(order=order, built=(), camera=SimpleNamespace(to_dict=lambda: {}))
    of = lambda **k: SimpleNamespace(**{**vars(piece), 'order': replace(order, **k)})
    assert _differs(piece, of(plain_section=((0, 0.95), (180, 0.9)))) is None
    for k in ({'plain_arc_deg': None}, {'plain_arc_deg': 40.0}, {'plain_section': None}, {'inner_diameter_mm': 18.0}):
        assert _differs(piece, of(**k)) == 'another order', k
    assert _differs(piece, of(opened_back=True)) is None                      # its gold came out from the finger's side
    assert _differs(of(opened_back=True), piece) == 'another order', 'a standard is not opened to save gold'


def test_an_opened_back_is_no_ripple_and_the_outside_is_still_read():
    """The automatic lightening opens the band from inside (test_jeweller's ring: 0.93 mm read as ripple, and no plain
    band could have a lighter version). The order of that version says so: the bore is not judged, the outside is."""
    def band(cut_in: float = 0.0, cut_out: float = 0.0):
        hoop = m3d.Manifold.cylinder(3.0, 10.4, 10.4, 256, True) - m3d.Manifold.cylinder(4.0, 8.675, 8.675, 256, True)
        groove = lambda r0, r1: (m3d.Manifold.cylinder(1.0, r1, r1, 256, True) - m3d.Manifold.cylinder(2.0, r0, r0, 256, True))
        if cut_in:
            hoop -= groove(8.0, 8.675 + cut_in) ^ m3d.Manifold.cube((30, 6, 3), True).translate((0, -9, 0))
        if cut_out:
            hoop -= groove(10.4 - cut_out, 11.0) ^ m3d.Manifold.cube((3, 30, 3), True).translate((0, -9, 0))
        return seats.manifold_to_trimesh(hoop.rotate((90.0, 0.0, 0.0)))

    order = checklist.Order('ring', inner_diameter_mm=17.35, plain_arc_deg=180, plain_section=((0, 1.725), (180, 1.725)))
    assert checklist._ripple(band(), order) == ([], []), checklist._ripple(band(), order)
    assert checklist._ripple(band(cut_in=1.0), order)[0], 'a recess in a bore that is meant plain'
    opened = replace(order, opened_back=True)
    failing, notes = checklist._ripple(band(cut_in=1.0), opened)
    assert failing == [] and 'inside was not judged' in notes[0], (failing, notes)
    assert checklist._ripple(band(cut_in=1.0, cut_out=0.1), opened)[0], 'a groove planted outside'


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
