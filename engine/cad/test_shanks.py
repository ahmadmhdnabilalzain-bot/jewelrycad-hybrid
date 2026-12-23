"""Self-check for engine/cad/shanks.py (FULL-CAD track C, #290). Offline, plain asserts, synthetic only.
Run: uv run python engine/cad/test_shanks.py"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]
import math
import time
import warnings
from pathlib import Path
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import shank as S  # noqa: E402
import shanks as C  # noqa: E402

warnings.filterwarnings('ignore', message='.*outside designer range.*')
# pass bar C7: built against the real contract (engine/cad/types.py), never shanks.py's stand-in
assert C.Part.__module__ == 'cad.types' and C.StonePlacement.__module__ == 'cad.types', C.Part.__module__
CHORD = 0.01  # the export chord is 0.005; the checks do not need it, and it halves the time


def check(p, gap_min=None, stones=0):
    t0 = time.time()
    part = C.build(p)[0]
    valid = part.shape.isValid() if hasattr(part.shape, 'isValid') else part.shape.status().name == 'NoError'
    assert part.role == 'shank' and valid, f'{p.style}: not a valid solid'
    cat = 'cuff' if p.style == 'cuff' else 'ring'
    m = C.to_mesh(part.shape, chord=CHORD, bore_r=None if cat == 'cuff' else p.id_mm / 2)
    size = C.measure(m, cat)
    bodies = S.solid_bodies(m)
    line = f'{p.style:9s} {p.profile:7s} ID {size:.4f} (err {size - p.id_mm:+.4f}) bodies {len(bodies)} ' \
           f'stones {len(part.stones)}'
    assert m.is_watertight, f'{p.style}: not watertight'
    assert abs(size - p.id_mm) <= 0.05, f'{p.style}: size {size} for {p.id_mm}'
    assert len(bodies) == 1, f'{p.style}: {len(bodies)} bodies'
    assert len(part.stones) == stones, f'{p.style}: {len(part.stones)} stones'
    if gap_min is not None:
        gap = S.end_gap(m, S.find_finger_hole(m))
        line += f' gap {gap:.3f} (>= {gap_min})'
        assert gap is not None and gap >= gap_min - 0.01, f'{p.style}: clearance {gap} < {gap_min}'
    print(line + f' {time.time() - t0:.0f} s', flush=True)
    return part, m


# 1. every style, sized at US 7; the conventions the resize work keeps (shank.GAP_CONVENTIONS) hold by construction:
#    bypass ends side by side >= 1.0, coil turns and rows >= 0.4 apart
us7 = S.ring_size_to_id(us=7)
check(C.ShankParams('plain', us7))
check(C.ShankParams('open', us7, head_gap_deg=60))
check(C.ShankParams('split', us7))
check(C.ShankParams('bypass', us7, family='thin'), gap_min=C.SIDE_CLEARANCE_MM)
check(C.ShankParams('crossover', us7, family='thin'))
check(C.ShankParams('spiral', us7, family='thin', turns=2), gap_min=C.COIL_GAP_MM)
check(C.ShankParams('multirow', us7, family='thin', rows=3), gap_min=C.COIL_GAP_MM)
check(C.ShankParams('cuff', 50.8, family='wide'))  # sized on the inner oval's minor axis (shank.piece_size)
# the bypass shapes the photos asked for (#334's baseline): H6's twist (the shoulders meet the head +-1.2 off centre)
# and H2's eye (two passes 3.4 apart at the head, each tip sweeping into the other pass)
_, m = check(C.ShankParams('twist', us7, family='pave', twist_mm=1.2))
V = m.vertices
for sgn in (1, -1):  # the shoulder at +-20 deg from the head sits on its own side of the centre line
    a = np.radians(sgn * 20.0)
    sel = np.abs(V[:, :2] @ np.array([math.cos(a), -math.sin(a)])) < 0.15
    sel &= V[:, :2] @ np.array([math.sin(a), math.cos(a)]) > 0
    zc = (V[sel, 2].max() + V[sel, 2].min()) / 2
    print(f'twist: shoulder at {sgn * 20:+.0f} deg centred at z {zc:+.2f}')
    assert abs(abs(zc) - 1.2) < 0.15 and np.sign(zc) == -sgn, 'the twist shoulders meet the head offset'
eye, m = check(C.ShankParams('eye', us7, family='thin', eye_open=3.4))
V = m.vertices[(np.abs(m.vertices[:, 0]) < 0.1) & (m.vertices[:, 1] > 0)]
zs = np.sort(V[:, 2])
gap = np.diff(zs).max()
print(f'eye: opening at the head {gap:.2f}')
assert abs(gap - 3.4) < 0.1, 'the eye is open by eye_open at the head'
assert eye.shape.genus() == 2, 'the eye bypass has the finger hole and the eye (genus 2)'

# 2. profiles and taper: knife, D, comfort (needs >= 1.5 of depth), a shank tapering from 2.0 x 1.7 to 3.6 x 2.3
for prof, kw in (('knife', {}), ('d', {}), ('comfort', dict(thickness_bottom=1.6, thickness_top=2.0))):
    check(C.ShankParams('plain', us7, profile=prof, **kw))
_, m = check(C.ShankParams('plain', us7, width_bottom=2.0, thickness_bottom=1.7, width_top=3.6, thickness_top=2.3))
V = m.vertices
bot = V[(np.abs(V[:, 0]) < 0.15) & (V[:, 1] < 0)]   # the slice through the bottom
head = V[(np.abs(V[:, 0]) < 0.15) & (V[:, 1] > 0)]  # and through the head
print(f'taper: bottom W {np.ptp(bot[:, 2]):.3f} T {-bot[:, 1].min() - us7 / 2:.3f}, '
      f'head W {np.ptp(head[:, 2]):.3f} T {head[:, 1].max() - us7 / 2:.3f}')
assert abs(np.ptp(bot[:, 2]) - 2.0) < 0.05 and abs(np.ptp(head[:, 2]) - 3.6) < 0.05, 'taper widths'
assert abs(head[:, 1].max() - (us7 / 2 + 2.3)) < 0.02 and abs(-bot[:, 1].min() - (us7 / 2 + 1.7)) < 0.02, 'taper T'

# every profile's sweep (as cad.plan sweeps a band) meets the quality gate's printer bar: facets turn <= 5 deg (H1's
# flat band read 6.25 deg along its top while its corners were OCC fillets on the section wire)
import detail_metrics as DM  # noqa: E402
import seats  # noqa: E402

th = np.arange(80.0, 280.01, 5.0)
for prof in ('flat', 'knife', 'd', 'comfort'):
    seg = {"theta": th, "w": np.full(len(th), 4.0), "t": np.full(len(th), 1.87), "y": np.zeros(len(th)),
           "r_in": np.full(len(th), us7 / 2)}
    turn = DM.measure(seats.manifold_to_trimesh(C.sweep_path(seg, prof, 0.1)))['turn_surface_deg']
    print(f'{prof} sweep: turn p95 {turn} deg')
    assert turn <= DM.PRINTER['turn_deg'], f'{prof} sweep turns {turn} deg > the printer bar'

# 3. pavé shank: a row of real seats over 120 deg of the head side, one StonePlacement per seat, each on the band's
#    top and facing out; the band carries the stone + 2 x 0.3
part, m = check(C.ShankParams('plain', us7, family='pave', pave_mm=1.3, width_top=2.2), stones=15)
for st in part.stones:
    pos, d = np.array(st.position), np.array(st.direction)
    assert abs(np.linalg.norm(d) - 1) < 1e-6 and d @ pos > 0, 'stone faces out'
    assert tuple(np.atleast_1d(st.size_mm)) == (1.3,) and st.setting == 'pave'  # cad.types normalises to (d,)
try:
    C.build(C.ShankParams('plain', us7, family='pave', pave_mm=1.8, width_top=2.0))
    raise AssertionError('a 1.8 mm row on a 2.0 band was accepted')
except ValueError:
    pass

# 4. sizes (pass bar C1: +-0.05 at US 5, 7, 9 and 12) for the strand styles too
for us in (5, 9, 12):
    d = S.ring_size_to_id(us=us)
    check(C.ShankParams('split', d))
    check(C.ShankParams('bypass', d, family='thin'), gap_min=C.SIDE_CLEARANCE_MM)
    check(C.ShankParams('twist', d, family='pave'))
    check(C.ShankParams('eye', d, family='thin'))

# FF-11: a cuff's opening is the asked one and stands at the head (+Y); it was 33 mm for 28, at the bottom
_, m = check(C.ShankParams('cuff', 50.8, family='wide', cuff_gap_mm=28.0))
at_head = m.vertices[m.vertices[:, 1] > 0.6 * 25.4]
opening = at_head[at_head[:, 0] > 0, 0].min() - at_head[at_head[:, 0] < 0, 0].max()
assert abs(opening - 28.0) < 1.0, f'cuff opening {opening}'
# ... an open multirow is one solid (its head bar stood in the gap: RuntimeError) ...
check(C.ShankParams('multirow', us7, family='thin', rows=3, head_gap_deg=40))
# ... and a spiral follows its top width, keeping its turns apart
thin, _ = check(C.ShankParams('spiral', us7, family='thin', turns=2, width_top=1.6), gap_min=C.COIL_GAP_MM)
wide, _ = check(C.ShankParams('spiral', us7, family='thin', turns=2, width_top=3.0), gap_min=C.COIL_GAP_MM)
assert C.to_mesh(wide.shape, chord=CHORD).volume > 1.1 * C.to_mesh(thin.shape, chord=CHORD).volume

# 5. the floors: no shank under T 1.0; a cuff opening outside 25-35 mm is refused
for bad in (C.ShankParams('plain', us7, thickness_bottom=0.8), C.ShankParams('cuff', 50.8, cuff_gap_mm=15.0),
            C.ShankParams('open', us7)):
    try:
        C.build(bad)
        raise AssertionError(f'accepted {bad}')
    except ValueError:
        pass

# 6. fit: a reference ring (the old engine's synthetic bypass, finger axis Y) measured into params and rebuilt at the
#    order's size: the style, the side clearance and the exact ID come through
ref_mesh = S.make_open_shank(S.ring_size_to_id(us=6), 'bypass', width=1.6, thick=1.2)
ref = SimpleNamespace(mesh=ref_mesh, id_mm=us7, spec=None)
p = C.fit(ref)
print('fit:', p.style, p.family, round(p.thickness_bottom, 3), p.fit_report)
assert p.style == 'bypass' and p.id_mm == us7
check(p, gap_min=C.SIDE_CLEARANCE_MM)

# shoulders that rise into the head: up to the head's underside + the sink where the head is over the band, bridged
# between claws, falling back past the head and inward under the stone, one slope, never thinner than the band
th = np.arange(0.0, 181.0)
gap = np.full(len(th), np.nan)
gap[10:21] = 1.0
gap[14:16] = np.nan                  # between two claws: bridged
t_new, reach = C.shoulder_rise(th, np.full(len(th), 1.7), gap)
lift = t_new - 1.7
assert reach == 20.0 and abs(lift[15] - (1.0 + C.RISE_SINK_MM)) < 0.02, (reach, lift[15])
assert lift[0] < 0.01, 'under the stone (inward of the head metal) the band stays the band'
assert np.all(lift >= 0) and np.all(lift[int(20 + C.RISE_BLEND_DEG + 3 * C.RISE_SMOOTH_DEG) + 1:] < 1e-3), 'falls back past the head'
assert np.all(np.diff(lift[int(np.argmax(lift)):]) <= 1e-12), 'one slope down, away from the head'
far = np.where(np.isfinite(gap), 3.0, np.nan)
assert C.shoulder_rise(th, np.full(len(th), 1.7), far)[1] is None, 'a high head is not reached by a shoulder'
print('shoulder_rise OK')

# 7. pass bar C4: each designer ring's measured section (analysis/D_classic_rings_sizing, W along the finger x T
#    radial, every 15 deg from the bottom over its shank) rebuilt within 0.1 mm at the ring's own size
def section_at(m, b, bore_r):
    """W and T of the mesh's section in the half plane b degrees from the bottom (shanks frame)."""
    import trimesh
    a = np.radians(180.0 - b)
    u = np.array([-math.sin(a), math.cos(a), 0.0])
    segs = trimesh.intersections.mesh_plane(m, np.array([math.cos(a), math.sin(a), 0.0]), [0, 0, 0])
    P = segs.reshape(-1, 3)
    P = P[P @ u > 0]
    return np.ptp(P[:, 2]), (P @ u).max() - bore_r


D = HERE.parents[1] / 'analysis' / 'D_classic_rings_sizing' / 'sections'
SHANK_RANGE = {'01': 135, 'ADCAD-323': 105, 'Five-Stone Bar Ring - Ready for printable - 3D Model': 90,
               'Ring008A1': 120, 'Ring021': 135, 'Ring_StarkHouse_175': 75, 'Rg112Nf': 90}
worst = 0.0
for stem, hi in SHANK_RANGE.items():
    js = __import__('json').loads((D / f'{stem}_ring.json').read_text())
    prof = {int(k): v for k, v in js['profile_deg_from_bottom'].items() if v and int(k) <= hi}
    sec = [(b, v['width'], v['radial_extent']) for b, v in sorted(prof.items())]
    sec.append((180.0, sec[-1][1], sec[-1][2]))  # the head end (not compared): the last shank section held
    idm = float(js['inner_diameter_mm'])
    part = C.build(C.ShankParams('plain', idm, family='thin', section=tuple(sec)))[0]
    m = C.to_mesh(part.shape, chord=CHORD, bore_r=idm / 2)
    errs = []
    for b, v in sorted(prof.items()):
        w, t = section_at(m, b, idm / 2)
        errs.append(max(abs(w - v['width']), abs(t - v['radial_extent'])))
    worst = max(worst, max(errs))
    print(f'C4 {stem[:22]:22s} ID {C.measure(m):.3f} ({idm}) {len(errs)} sections, worst {max(errs):.3f} mm')
    assert max(errs) <= 0.1, f'{stem}: a section {max(errs):.3f} off the designer file'
    assert abs(C.measure(m) - idm) <= 0.05
print(f'C4: every designer section within {worst:.3f} mm (bar 0.1)')
print('test_shanks OK')
