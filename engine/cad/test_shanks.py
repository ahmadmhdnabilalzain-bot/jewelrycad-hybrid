"""Self-check for engine/cad/shanks.py (FULL-CAD track C, #290). Offline, plain asserts, synthetic only.
Run: uv run python engine/cad/test_shanks.py"""
import os
import sys

# first, before any other import: run from engine/cad, engine/cad/types.py would shadow the stdlib `types`
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.abspath(__file__))]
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
CHORD = 0.01  # the export chord is 0.005; the checks do not need it, and it halves the time


def check(p, gap_min=None, stones=0):
    t0 = time.time()
    part = C.build(p)[0]
    assert part.role == 'shank' and part.shape.isValid(), f'{p.style}: not a valid solid'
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

# 4. sizes: US 5 and 12 exact for the strand styles too
for us in (5, 12):
    d = S.ring_size_to_id(us=us)
    check(C.ShankParams('split', d))
    check(C.ShankParams('bypass', d, family='thin'), gap_min=C.SIDE_CLEARANCE_MM)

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
print('test_shanks OK')
