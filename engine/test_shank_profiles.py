"""Self-check for the shank section profiles of engine/shank.py (issue #90), offline, plain asserts.
Every profile keeps the ordered ID exact and is measured back at the bottom of the shank."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shank as S  # noqa: E402


def radial_at(m, id_mm, y, inner):
    """Radial depth (r - r_in) of the bottom section at axial position y: the inside or the outside."""
    loc, _, _ = m.ray.intersects_location([[0, y, 0.0] if inner else [0, y, -(id_mm / 2 + 10)]],
                                          [[0, 0, -1.0] if inner else [0, 0, 1.0]])
    z = loc[:, 2]
    return float(-(z.max() if inner else z.min())) - id_mm / 2 if inner else -float(z.min()) - id_mm / 2


def flat_bottom_len(m, id_mm, t):
    """Length along X of the outside at the bottom lying on the flat z = -(r_in + t)."""
    V = m.vertices
    on = (np.abs(V[:, 2] + id_mm / 2 + t) < 0.003) & (np.abs(V[:, 1]) < 0.5)
    return float(V[on, 0].max() - V[on, 0].min()) if on.any() else 0.0


d = S.ring_size_to_id(us=7)
w, t = 3.0, 1.8
for sec in S.SECTIONS:
    m = S.make_shank(d, 'classic', w, t, w, t, 0, section=sec)
    got = S.measure_id(m)
    centre_out = radial_at(m, d, 0.0, inner=False)
    side_out = radial_at(m, d, w / 2 - 0.05, inner=False)
    centre_in = radial_at(m, d, 0.0, inner=True)
    edge_in = radial_at(m, d, w / 2 - 0.3, inner=True)  # inside the 0.15 edge rounds
    print(f'{sec:8s} ID {got:.4f} (err {got - d:+.4f})  T centre {centre_out:.3f} side {side_out:.3f}  '
          f'inside centre {centre_in:+.3f} edge {edge_in:+.3f}  watertight {m.is_watertight}')
    assert m.is_watertight and m.volume > 0, sec
    assert abs(got - d) <= 0.05, f'{sec}: ID'
    assert abs(centre_out - t) <= 0.02, f'{sec}: T at the centre'
    assert abs(centre_in) <= 0.005, f'{sec}: innermost point on r_in'
    if sec in ('flat', 'euro'):
        assert side_out > t - 0.25, f'{sec}: square outside'
    if sec == 'd':
        assert side_out < 0.6 * t, 'D: the outside falls to the sides'
    if sec == 'knife':
        mid = radial_at(m, d, w / 4, inner=False)
        lin = S.PROFILE['knife_side'] * t + (t - S.PROFILE['knife_side'] * t) * 0.5
        assert abs(mid - lin) <= 0.03, f'knife: straight faces ({mid:.3f} vs {lin:.3f})'
    if sec == 'comfort':
        assert abs(edge_in - S.PROFILE['comfort_dome'] * 0.8 ** 2) <= 0.03, 'comfort: inside domed 0.3 at the edges'
    else:
        assert abs(edge_in) <= 0.005, f'{sec}: flat inside'
    if sec == 'euro':
        L = flat_bottom_len(m, d, t)
        print(f'          euro flat bottom {L:.2f} mm')
        assert abs(L - S.PROFILE['euro_flat_mm']) <= 0.3, 'euro: flat chord'

try:
    S.make_shank(d, 'thin', 1.43, 1.0, section='comfort')
    raise AssertionError('comfort fit accepted on a 1.0 shank')
except ValueError:
    pass
try:
    S.make_shank(d, section='oval')
    raise AssertionError('unknown section accepted')
except ValueError:
    pass
# sizes at both ends of the scale keep the ID with the curved profiles
for us in (4, 12):
    dd = S.ring_size_to_id(us=us)
    for sec in ('knife', 'comfort'):
        err = S.measure_id(S.make_shank(dd, 'classic', 2.5, 1.8, 3.2, 2.2, section=sec)) - dd
        assert abs(err) <= 0.05, f'US{us} {sec}: ID err {err:+.4f}'
print('shank profiles OK')
