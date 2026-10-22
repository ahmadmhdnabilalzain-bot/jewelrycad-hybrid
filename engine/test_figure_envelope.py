"""Run: uv run python engine/test_figure_envelope.py

#135, the launch gate's CB04 (David Webb double lion, a top-view photo): Tripo invented the finger hole it could not
see, and at the ordered ID the lions stood 1.46 x ID above the finger (designer figures 0.25-0.41, the mermaid's
claws 0.72), so every attempt delivered 48 g against the accepted 3.4-22.4. step_canonicalise now scales a figurative
head on a resizable shank down to job.FIGURE_RISE_MAX x ID; step_shank's head-rigid resize brings the bore back.
A figure inside the envelope, or a head that is not a figure, keeps the plain bore → order scale.
#275: closed shanks too (resize_ring's rigid head, its lift solved in), and never below the rise the photo itself shows
against a finger hole it sees (CB05's tiger, 1.13 x ID in a view along the finger)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import job  # noqa: E402

ID7 = 11.63 + 0.8128 * 7  # 17.32


def figure_ring(bore=8.0, rise_over_id=1.4):
    """A band (bore `bore` mm, finger axis Y) with a box 'figure' on top whose top is rise_over_id x bore above
    the finger; unitless like a Tripo GLB at the nominal size."""
    band = trimesh.creation.annulus(r_min=bore / 2, r_max=bore / 2 + 1.2, height=2.5, sections=128)
    band.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    top = bore / 2 + rise_over_id * bore
    base = bore / 2 + 0.6
    fig = trimesh.creation.box(extents=[0.9 * bore, 0.6 * bore, top - base])
    fig.apply_translation([0, 0, (top + base) / 2])
    return trimesh.boolean.union([band, fig], engine='manifold')


def spec(head='head.figurative', shank='shank.bypass', open_=True):
    return SimpleNamespace(piece=SimpleNamespace(category='ring', type='ring.figurative'),
                           head=SimpleNamespace(style=head),
                           shank=SimpleNamespace(style=shank, open=open_))


# 1. a figure 1.1 x ID tall on a bypass shank: scaled to the envelope, the bore below the order for the resize
out, rep = job.step_canonicalise(figure_ring(rise_over_id=1.1), ID7, spec())
print('tall figure:', rep['scale_policy'], rep['figure_rise_over_id'], '->', rep['id_after_scale_mm'])
assert rep['scale_policy'] == 'figure_envelope', rep
assert 1.0 < rep['figure_rise_over_id'] < 1.2, rep
goal = ID7 * job.FIGURE_RISE_MAX / rep['figure_rise_over_id']
assert abs(rep['id_after_scale_mm'] - goal) < 0.05, (rep, goal)
# once the bore is resized to the order with the figure rigid, the figure stands at the envelope
rise_at_order = (out.vertices[:, 2].max() - rep['id_after_scale_mm'] / 2) / ID7
assert abs(rise_at_order - job.FIGURE_RISE_MAX) < 0.05, rise_at_order

# 2. so tall that the envelope would put the bore under the ring window: floored at FIGURE_GOAL_MIN_MM
out, rep = job.step_canonicalise(figure_ring(rise_over_id=1.8), ID7, spec())
print('very tall figure:', rep['scale_policy'], rep['figure_rise_over_id'], '->', rep['id_after_scale_mm'])
assert rep['scale_policy'] == 'figure_envelope' and abs(rep['id_after_scale_mm'] - job.FIGURE_GOAL_MIN_MM) < 0.05

# 3. a figure inside the designer envelope keeps its own policy (nominal for a bypass: never above the order)
out, rep = job.step_canonicalise(figure_ring(rise_over_id=0.5), ID7, spec())
print('figure in the envelope:', rep.get('scale_policy'), rep['figure_rise_over_id'], '->', rep['id_after_scale_mm'])
assert rep.get('scale_policy') != 'figure_envelope' and rep['figure_rise_over_id'] < job.FIGURE_RISE_MAX
assert rep['id_after_scale_mm'] > 16.0, rep

# 4. not a figure (a tall solitaire basket): never rescaled by it
out, rep = job.step_canonicalise(figure_ring(rise_over_id=1.4), ID7, spec(head='head.prong_4'))
assert rep.get('scale_policy') != 'figure_envelope' and 'figure_rise_over_id' not in rep, rep
assert abs(rep['id_after_scale_mm'] - ID7) < 0.05 or rep.get('scale_policy') == 'nominal', rep

# 5. a closed shank (#275): resize_ring keeps the head rigid but lifts a wide one by more than the bore grows (its
# underside must clear the new finger circle), so the plain 0.8 / rise ratio would overshoot; the lift is solved in
closed = spec(shank='shank.plain', open_=False)
out, rep = job.step_canonicalise(figure_ring(rise_over_id=1.0), ID7, closed)
print('closed shank:', rep['scale_policy'], rep['figure_rise_over_id'], '->', rep['id_after_scale_mm'],
      rep['figure_envelope'])
assert rep['scale_policy'] == 'figure_envelope' and job.FIGURE_GOAL_MIN_MM < rep['id_after_scale_mm'] < ID7, rep
naive = ID7 * job.FIGURE_RISE_MAX / rep['figure_rise_over_id']
assert rep['id_after_scale_mm'] < naive - 0.3, (rep, naive)  # the lift is paid for with a smaller figure
sized, srep = job.step_shank(out, ID7, None, 'resize', closed)
rise = job.figure_rise(sized, ID7)
print('  resized to the order:', srep['id_measured_mm'], 'lift', srep['lift_mm'], 'rise', round(rise, 3))
assert srep['verdict'] == 'pass' and abs(rise - job.FIGURE_RISE_MAX) < 0.03, (srep, rise)


# 6. the photo shows the finger hole and sizes the figure against it (CB05: a view along the finger): never shrunk
#    below that; a photo with no usable hole (a top view: CB04; an edge-on slit: CB02) leaves the envelope in charge
def photo_mask(rise, hole_aspect=1.0, n=400):
    """An object mask: a ring of ID 100 px (hole_aspect: its height / width) with a block whose top is rise x ID."""
    yy, xx = np.mgrid[:n, :n].astype(float)
    cy, cx, r = 250.0, 200.0, 50.0
    e = ((xx - cx) / r) ** 2 + ((yy - cy) / (r * hole_aspect)) ** 2
    m = (np.hypot(xx - cx, yy - cy) < r + 20) & (e > 1)
    top = cy - r - rise * 2 * r
    m |= (np.abs(xx - cx) < 40) & (yy > top) & (yy < cy - r + 5)
    return m


assert abs(job.photo_figure_rise(photo_mask(1.2)) - 1.2) < 0.03, job.photo_figure_rise(photo_mask(1.2))
assert job.photo_figure_rise(photo_mask(1.2, hole_aspect=0.25)) is None  # edge-on: no ID to measure against
assert job.photo_figure_rise(np.pad(np.ones((50, 50), bool), 20)) is None  # no hole at all
assert job.photo_figure_rise(None) is None
out, rep = job.step_canonicalise(figure_ring(rise_over_id=1.0), ID7, closed, mask=photo_mask(1.15))
print('photo shows the bore:', rep.get('scale_policy'), rep['figure_rise_over_id'], rep['photo_figure_rise_over_id'])
assert rep.get('scale_policy') != 'figure_envelope' and abs(rep['id_after_scale_mm'] - ID7) < 0.05, rep
out, rep = job.step_canonicalise(figure_ring(rise_over_id=1.1), ID7, spec(), mask=photo_mask(0.9))
assert rep['scale_policy'] == 'figure_envelope', rep  # the photo's own rise is the cap: 0.9, not 0.8
assert abs(rep['id_after_scale_mm'] - ID7 * 0.9 / rep['figure_rise_over_id']) < 0.05, rep
print('test_figure_envelope OK')
