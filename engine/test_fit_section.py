"""Self-check for engine/job.fit_section inside job.step_shank on an open / split ring (#271; offline, synthetic).
Run: uv run python engine/test_fit_section.py

step_canonicalise scales split, bypass and open rings to shank.nominal_scale_id, below the order above US 6.5.
The section fit must measure from that mesh's own bore: measured from the order's radius, the band (inside it) was
never thinned and the shoulders were compressed as band, so the arm gauge grew with the ring size and the head lost
its rigid sector. A synthetic split shank, its Tripo-thick 1.6 mm band, arrives at the nominal ID and is fitted to
a 1.15 mm recommended section, then resized to US 5 / 9 / 12: the bottom gauge is the recommended one at every
size, the ID is exact, the piece stays one solid."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import job  # noqa: E402
import shank as S  # noqa: E402

T_REC = 1.15


class Rec(SimpleNamespace):
    def shank_kwargs(self):
        return {'id_mm': 0.0, 'profile_family': 'comfort', 'width_bottom': 2.0, 'thickness_bottom': T_REC,
                'width_top': 2.0, 'thickness_top': T_REC, 'edge_round': 0.3}


REC = Rec(shank={'family': 'comfort'}, construction={}, head={'height_above_finger': 3.0}, stones=[])
SPEC = SimpleNamespace(shank=SimpleNamespace(style='shank.split', open=False), concept=[])


def bottom_gauge(mesh):
    """The band's radial thickness over the bottom 40 deg (+-160..180 from the head), from its own bore."""
    V = np.asarray(mesh.vertices)
    phi = np.degrees(np.arctan2(V[:, 0], V[:, 2]))
    r = np.hypot(V[:, 0], V[:, 2])
    sel = np.abs(phi) > 160
    return float(np.percentile(r[sel], 99.5) - S.measure_id(mesh) / 2)


def test_split_ring_fitted_from_its_bore():
    gauges = {}
    for us in (5, 9, 12):
        target = S.ring_size_to_id(us=us)
        nominal = S.nominal_scale_id(target)  # what step_canonicalise hands step_shank for a split ring
        mesh = S.make_open_shank(nominal, 'split', thick=1.6)
        assert bottom_gauge(mesh) > 1.5
        out, rep = job.step_shank(mesh, target, REC, mode='fit', spec=SPEC)
        assert rep['verdict'] == 'pass' and abs(rep['id_error_mm']) <= 0.05, (us, rep)
        assert len(S.solid_bodies(out)) == 1, us
        assert rep['kt_min'] < 0.9, (us, rep['kt_min'])  # the band WAS fitted (before #271: kt 1 above US 6.5)
        gauges[us] = bottom_gauge(out)
    # the recommended gauge at every size (before #271: 1.15 at US 5, ~1.6 at US 9 / 12)
    assert all(abs(g - T_REC) < 0.12 for g in gauges.values()), gauges
    assert np.ptp(list(gauges.values())) < 0.08, gauges


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print('ok', name)
