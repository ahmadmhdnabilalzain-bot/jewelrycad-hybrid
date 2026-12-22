"""bench.even_skin: python engine/test_bench_even_skin.py (from the repo root)."""
import detail_metrics
import numpy as np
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


if __name__ == '__main__':
    test_even_keeps_the_body_and_passes_the_printer_bar()
    print('ok')
