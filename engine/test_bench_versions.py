"""Run: uv run python engine/test_bench_versions.py (two versions of a finished piece: a heavy band gives up gold and
both files pass the same sign-off rules; a thin one stays one version with the reason; stones are weighed apart)."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
import export  # noqa: E402
from bench import versions  # noqa: E402
from bench.camera import facing  # noqa: E402
from bench.checklist import Order  # noqa: E402
from bench.piece import Piece  # noqa: E402


def band(r_out: float, width: float) -> Piece:
    """A plain US 7 band: finger axis +Y."""
    metal = trimesh.creation.annulus(r_min=8.675, r_max=r_out, height=width, sections=192)
    metal.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    order = Order('ring', '18k', inner_diameter_mm=17.35, design='band')
    return Piece(metal, [], order, facing((100, 100), 0.1, (50, 50)), [])


def test_weights_are_marked_and_add_up():
    w = versions.weights(10.0, 0.5)
    assert w['total_g'] == 10.5 and w['polished_g'] == 9.775 and w['melt_g'] == [20.0, 22.0]
    assert w['polished_g_range'] == [9.7, 9.85] and set(versions.SOURCES) == {'polished_g', 'melt_g'}


def test_stones_are_zirconia_unless_they_say_otherwise():
    stone = export.Stone('round', (3.0,), (0, 0, 0))
    cz, diamond = versions.stones_grams([stone], 'cubic_zirconia'), versions.stones_grams([stone], 'diamond')
    assert cz > diamond * 1.5, (cz, diamond)  # zirconia is that much denser
    named = export.Stone('round', (3.0,), (0, 0, 0), material='pink_sapphire')
    assert versions.stones_grams([named], 'cubic_zirconia') == versions.stones_grams([named], 'diamond')


def test_a_thin_band_is_one_version_with_the_reason(tmp):
    rep = versions.two_versions(band(9.9, 2.5), tmp)
    assert rep['standard']['castable'], rep['standard']['failing']
    assert rep['lightweight'] is None and rep['lightweight_reason'], rep
    assert not (tmp / 'lightweight').exists() and json.loads((tmp / 'versions.json').read_text())['lightweight'] is None


def test_a_heavy_band_gives_a_lighter_signed_version(tmp):
    piece = band(12.0, 7.0)
    rep = versions.two_versions(piece, tmp)
    assert rep['standard']['castable'], rep['standard']['failing']
    light = rep['lightweight']
    assert light, rep['lightweight_reason']
    assert light['castable'] and light['weight']['cast_g'] < rep['standard']['weight']['cast_g']
    assert light['lightening']['saved_pct'] >= 100 * versions.MIN_SAVING
    for name in ('standard', 'lightweight'):
        assert list((tmp / name).glob('*.stl')) and list((tmp / name).glob('*.3dm')), name
    out = trimesh.load(rep['lightweight']['files']['stl'])
    assert out.is_watertight and np.allclose(np.ptp(out.bounds, 0), np.ptp(piece.metal.bounds, 0), atol=0.05)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            with tempfile.TemporaryDirectory() as t:
                test(*([Path(t)] if test.__code__.co_argcount else []))
            print(f'{name}: ok', flush=True)
