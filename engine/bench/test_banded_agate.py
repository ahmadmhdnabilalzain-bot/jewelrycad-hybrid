"""A banded agate is drawn in its own rings, and every finish has a colour, a roughness and the workshop's words.

    PYTHONPATH=engine python -P engine/bench/test_banded_agate.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import export  # noqa: E402
import gem_weight  # noqa: E402

from bench import finish, look  # noqa: E402


def stone(material: str, direction=(0.0, 0.0, 1.0)):
    return export.Stone('cabochon', (8.0, 8.0), (3.0, -2.0, 5.0), direction, 'bezel', (1.0, 0, 0), material=material)


def rings():
    """Dark in the middle, a white band, a brown line, pale at the edge: also on a stone that leans."""
    lean = np.array([0.0, .3, 1.0]) / np.hypot(.3, 1)
    for direction in ((0.0, 0.0, 1.0), tuple(lean)):
        plain, agate = look.gems([stone('onyx', direction), stone('banded_agate', direction)])
        assert plain.visual.kind != 'vertex' and agate.visual.kind == 'vertex'
        assert agate.is_watertight and abs(agate.volume / plain.volume - 1) < 1e-6      # the cut stays the stone's own
        off = agate.vertices - (3.0, -2.0, 5.0)
        up = off @ np.array(direction)
        share = np.linalg.norm(off - up[:, None] * direction, axis=1) / 4
        light = agate.visual.vertex_colors[:, :3].mean(1)
        mean = [light[(share > a) & (share < b)].mean() for a, b in ((0, .4), (.74, .82), (.85, .88), (.92, 1))]
        assert mean[0] < 45 < mean[2] < 130 < mean[3] < mean[1], mean
    assert gem_weight.density('banded_agate') == gem_weight.density('onyx')


def finishes():
    for name in finish.PLATING:
        look_ = finish.material(name)
        assert look_['Metallic'] == 1 and 0 < look_['Roughness'] < .5
    assert set(finish.ROUGH) == set(finish.AFTER)
    old, brown, bright = (finish.PLATING[k][0] for k in ('old_gold', 'antiqued', 'yellow_gold'))
    assert brown < old < bright


if __name__ == '__main__':
    rings()
    finishes()
    print('ok')
