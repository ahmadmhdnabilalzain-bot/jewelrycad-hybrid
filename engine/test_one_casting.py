"""seats.one_casting: keeping the largest body never loses a part in silence.  python engine/test_one_casting.py"""
import sys
from pathlib import Path

import manifold3d as m3d

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seats


def _ring_and_collet(gap: float) -> m3d.Manifold:
    """A plain ring and a 1.5 mm stone's collet `gap` mm above its outer face (negative: sunk into it)."""
    ring = (m3d.Manifold.cylinder(2.0, 9.7, 9.7, 180, True) - m3d.Manifold.cylinder(3.0, 8.7, 8.7, 180, True)
            ).rotate((90.0, 0.0, 0.0))
    frame = seats.frame_at((0.0, 0.0, 9.7 + gap), (0.0, 0.0, 1.0))
    setting = seats.collet_setting(1.5, frame, height=1.4, sink=0.0, host_depth=0.0, base_wall=0.4)
    return seats.apply_settings(ring, [setting], max_faces=None)


def test_a_collet_that_does_not_touch_is_refused_with_its_volume() -> None:
    loose = _ring_and_collet(0.3)
    lost = sorted(p.volume() for p in loose.decompose())[0]
    try:
        seats.one_casting(loose, 'rg test')
    except ValueError as e:
        assert 'rg test' in str(e) and f'{lost:.2f}' in str(e), e
    else:
        raise AssertionError(f'a loose collet of {lost:.2f} mm3 was dropped')


def test_a_fused_collet_and_a_crumb_pass() -> None:
    fused = _ring_and_collet(-0.3)
    assert seats.one_casting(fused, 'rg test').volume() == fused.volume()
    crumb = fused + m3d.Manifold.sphere(0.3, 24).translate((0.0, 0.0, 20.0))
    assert abs(seats.one_casting(crumb, 'rg test').volume() - fused.volume()) < 1e-6


def test_without_refusal_the_dropped_volume_is_named() -> None:
    import contextlib
    import io
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        kept = seats.one_casting(_ring_and_collet(0.3), 'ai mesh', refuse=False)
    assert len(kept.decompose()) == 1 and 'ai mesh' in said.getvalue() and 'mm3' in said.getvalue(), said.getvalue()


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('PASS', name)
