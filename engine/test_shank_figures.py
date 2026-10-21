"""Self-check for wide rigid figures, two-bore rings and body-as-shank liners in engine/shank.py (issue #70,
items 3, 2 and 1; offline, plain asserts). Run: uv run python engine/test_shank_figures.py

1. Relief: sector_relief is 0 for no rigid sector and grows with the sector width and the size change;
   nominal_scale_id never scales above the order, keeps the reference size when the relief allows and otherwise
   lands exactly on the limit;
   figure_relief_fn (the piece's own sectors) bounds the relief an actual resize leaves.
2. Two bores: a synthetic two-finger ring (two bands sharing a wall, one head across both) built at US 7 + US 7,
   scaled by two_bore_scale and resized to US 7.5 + US 6.5: each bore within +-0.05 mm (also re-measured from
   scratch), the band's seam with the head moved < 0.3 mm, one watertight body.
3. Body-as-shank: a beaded figure wrapping the finger gets a sizing liner whose inner face is the ordered ID
   (+-0.05), one watertight body; a figure whose bore is smaller than the order is trimmed, and the liner is
   thickened when the figure's bore is too wide for it to reach."""
import math
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shank as S  # noqa: E402

US = {x: S.ring_size_to_id(us=x) for x in (5, 6.5, 7, 7.5, 12)}

# 1. relief and the nominal scale
assert S.sector_relief(8, 9, 0) == 0
assert S.sector_relief(8, 8.4, 90) < S.sector_relief(8, 8.4, 140) < S.sector_relief(8, 9, 140)
assert S.sector_relief(8, 7, 140) > 0.3  # shrinking a wide figure lifts its ends off the finger too
w = 148.0  # CB01's panther head + gap
for tgt in (US[5], US[7], US[12]):
    s = S.nominal_scale_id(tgt, [w])
    rel = S.sector_relief(s / 2, tgt / 2, w)
    assert rel <= S.RELIEF_MAX_MM + 1e-6, (tgt, s, rel)
    assert min(tgt, S.REF_ID_MM) - 1e-9 <= s <= max(tgt, S.REF_ID_MM) + 1e-9
    assert s <= tgt + 1e-9  # never above the order (a bigger figure is a casting risk for nothing)
    if tgt <= S.REF_ID_MM:
        assert s == tgt
    elif abs(s - S.REF_ID_MM) > 1e-6:
        assert abs(rel - S.RELIEF_MAX_MM) < 1e-3  # pulled toward the order only as far as needed
    print(f'relief: order {tgt:.2f} -> scale the figure to {s:.3f} (ref {S.REF_ID_MM:.2f}), relief {rel:.3f}')
assert S.nominal_scale_id(US[12], []) == S.REF_ID_MM  # nothing rigid: the reference size
assert S.nominal_scale_id(US[5], []) == US[5]  # an order below the reference: the order itself

# the piece's own prediction (figure_relief_fn): a between-the-finger ring with big terminals, built at the
# reference size and ordered at US 12: the policy lands between the reference and the order, the predicted relief
# is within the limit and bounds the relief the actual resize leaves (the finger circle re-centres toward the figure)
t0 = time.time()
fig = S.make_open_shank(S.REF_ID_MM, 'between', terminal_r=3.2)
hole = S.find_finger_hole(fig)
fn = S.figure_relief_fn(fig, hole)
s = S.nominal_scale_id(US[12], relief_fn=fn)
assert S.REF_ID_MM < s < US[12] and fn(s, US[12]) <= S.RELIEF_MAX_MM + 1e-6, s
assert fn(S.REF_ID_MM, US[12]) > S.RELIEF_MAX_MM  # resized straight from the reference it would float
big = fig.copy()
big.apply_translation(-hole.center)
big.apply_scale(s / hole.id_mm)
out = S.resize_shank(big, US[12], open_=True)
got = S.measured_relief(big, out)
print(f'figure: scale to {s:.3f} for US 12, predicted relief {fn(s, US[12]):.3f}, measured {got:.3f}  '
      f'{time.time() - t0:.0f} s')
assert got <= fn(s, US[12]) + 0.05 and abs(out.metadata['resize']['id_measured'] - US[12]) <= 0.05

# 2. two bores
t0 = time.time()
m = S.make_two_bore(US[7], US[7])
assert m.is_watertight and len(S.solid_bodies(m)) == 1
holes = S.find_finger_holes(m)
assert len(holes) == 2 and all(abs(h.id_mm - US[7]) < 0.01 for h in holes), [h.id_mm for h in holes]
assert holes[0].center[0] < holes[1].center[0]  # ordered along the line between the bores
want = (US[7.5], US[6.5])
k = S.two_bore_scale([h.id_mm for h in holes], want)
m.apply_scale(k)
out = S.resize_two_bore(m, want)
md = out.metadata['resize']
for b, tgt in zip(md['bores'], want):
    assert abs(b['id_measured'] - tgt) <= 0.05, b
    print(f"two-bore: {b['id_before']:.3f} -> {b['id_measured']:.4f} (order {tgt:.4f}), "
          f"anchor {b['anchor_deg']} deg (spread {b['spread_deg']}), seam shift {b['seam_shift_mm']:.3f} mm")
again = [S.bore_id(out, h) for h in S.find_finger_holes(out)]
assert all(abs(g - t) <= 0.05 for g, t in zip(again, want)), again
assert md['bodies_after'] == 1 and S.union([out]).is_watertight
assert max(b['seam_shift_mm'] for b in md['bores']) < 0.3  # the band meets the head within the 0.3 gap rule
print(f'  two-bore: {time.time() - t0:.0f} s')


# 3. body-as-shank liner
def figure(bore_id, beads=22, bead_r=2.2):
    """A figure wrapping the finger: overlapping beads of alternating size (bumps on its inner face), axis Y."""
    parts = []
    for i in range(beads):
        t = 2 * math.pi * i / beads
        rr = bead_r * (1.0 if i % 2 else 0.8)
        c = S._ring_pt(bore_id / 2 + rr, t)
        b = trimesh.creation.icosphere(subdivisions=2, radius=rr)
        b.apply_translation(c)
        parts.append(b)
    return S.union(parts)


for name, fig_id, tgt in (('fits', S.liner_scale_id(US[7]), US[7]), ('too small', US[7] - 0.6, US[7]),
                          ('too wide', S.liner_scale_id(US[7]) + 1.0, US[7])):
    t0 = time.time()
    f = figure(fig_id)
    f0 = S.measure_id(f, id_range=(5.0, 30.0))
    out, rep = S.add_sizing_liner(f, tgt)
    got = S.measure_id(out, id_range=(5.0, 30.0))
    print(f'liner ({name}): figure bore {f0:.3f} -> ID {got:.4f} (order {tgt:.4f}) {rep}  {time.time() - t0:.0f} s')
    assert abs(got - tgt) <= 0.05, (name, got)
    assert out.is_watertight and len(S.solid_bodies(out)) == 1, name
    assert S.LINER_W[0] <= rep['liner_w'] <= S.LINER_W[1]
    assert (rep['trimmed_mm3'] > 0) == (name == 'too small'), rep
    assert rep['thickened'] == (name == 'too wide'), rep
    assert out.volume > f.volume - rep['trimmed_mm3']  # the figure is kept, the liner added
print('shank figures self-check passed')
