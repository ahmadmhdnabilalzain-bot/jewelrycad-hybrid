"""Run: uv run python engine/test_figure_envelope.py

#135, the launch gate's CB04 (David Webb double lion, a top-view photo): Tripo invented the finger hole it could not
see, and at the ordered ID the lions stood 1.46 x ID above the finger (designer figures 0.25-0.41, the mermaid's
claws 0.72), so every attempt delivered 48 g against the accepted 3.4-22.4. step_canonicalise now scales a figurative
head on a resizable shank down to job.FIGURE_RISE_MAX x ID; step_shank's head-rigid resize brings the bore back.
A figure inside the envelope, or a head that is not a figure, keeps the plain bore → order scale."""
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

# 4. not a figure (a tall solitaire basket), or a closed shank that resize_ring bends: never rescaled by it
for s in (spec(head='head.prong_4'), spec(shank='shank.plain', open_=False)):
    out, rep = job.step_canonicalise(figure_ring(rise_over_id=1.4), ID7, s)
    assert rep.get('scale_policy') != 'figure_envelope' and 'figure_rise_over_id' not in rep, rep
    assert abs(rep['id_after_scale_mm'] - ID7) < 0.05 or rep.get('scale_policy') == 'nominal', rep
print('test_figure_envelope OK')
