"""bench.even_skin: python engine/test_bench_even_skin.py (from the repo root)."""
import detail_metrics
import numpy as np
import trimesh
from bench import even_skin, trace, wires

FACES = 20_000


def ring_skin():
    turn = np.linspace(0, 2 * np.pi, 60)
    ring = wires.Wire('ring', np.c_[3 * np.cos(turn), 3 * np.sin(turn)], width=0.6, height=0.7)
    return wires.solid(trace.Flat(), [ring], step=0.025)


def test_even_keeps_the_body_and_passes_the_printer_bar():
    skin = ring_skin()
    assert len(skin.faces) > 2 * FACES
    out = even_skin.even(skin, FACES)
    assert len(out.faces) <= 1.05 * FACES
    assert out.is_watertight and len(out.split()) == 1
    assert abs(out.volume / skin.volume - 1) < 0.005
    fails = detail_metrics.printer_ready(detail_metrics.measure(out))['fails']
    assert not fails, fails


def test_a_corner_that_slid_past_its_neighbours_goes_back():
    flat = trimesh.creation.box((4, 4, 1)).subdivide().subdivide().subdivide()
    top = np.flatnonzero((flat.vertices[:, 2] > .49) & (np.abs(flat.vertices[:, :2]).max(1) < .1))[0]
    slid = flat.copy()
    slid.vertices[top] += (1.2, 0, 0)
    assert len(even_skin.folds(slid)) and not len(even_skin.folds(flat))
    out = even_skin._unfold(slid, flat)
    assert not len(even_skin.folds(out)) and out.is_watertight and np.allclose(out.vertices, flat.vertices)


if __name__ == '__main__':
    test_even_keeps_the_body_and_passes_the_printer_bar()
    test_a_corner_that_slid_past_its_neighbours_goes_back()
    print('ok')
