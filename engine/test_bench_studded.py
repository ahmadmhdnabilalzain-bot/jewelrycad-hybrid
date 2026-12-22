"""bench.studded: rows of pyramids where the numbers say, the wall kept, and what it refuses."""
import numpy as np
import repair
from bench import clay as C
from bench.studded import Row, StuddedBand

BORE = 17.0
ROWS = (Row(20, 12.4, .9, 3.0), Row(32, 12.0, .8, 2.7), Row(44, 11.5, .6, 2.3), Row(56, 11.0, .4, 1.9), Row(68, 10.6, .1, 1.6),
        Row(80, 10.4, 0, 1.5))
BAND = StuddedBand(BORE, ROWS, ((20, 4.0), (80, 2.4)), ((20, 10.2), (60, 9.0), (80, 8.6)))


def skin_radius(deg, y, band=BAND):
    """Outermost radius of the metal, looked for from outside."""
    r = np.arange(14, BORE / 2 - .5, -.005)
    a = np.radians(deg)
    d = band.distance(np.stack([r * np.sin(a), np.full_like(r, y), r * np.cos(a)], -1))
    return r[np.argmax(d < 0)]


def test_tips_and_valleys():
    for row, on in zip(ROWS[:4], (True, False, True, False)):          # rows alternate: tip on the middle line, then valley
        at = skin_radius(row.deg, 0.0)
        want = row.tip if on else row.tip - row.height
        assert abs(at - want) < .06, (row, at)
    other = StuddedBand(BORE, ROWS, BAND.half_width, BAND.inside, tip_on_middle=False)
    assert abs(skin_radius(20, 0.0, other) - 11.5) < .06 and abs(skin_radius(32, 0.0, other) - 12.0) < .06
    assert abs(skin_radius(44, 2.3) - skin_radius(44, -2.3)) < 1e-9, 'both edges alike'


def test_flanks_lean_in():
    """Narrower at the finger: the rim is where the share says, the outside is as wide as before."""
    lean = StuddedBand(BORE, ROWS, BAND.half_width, BAND.inside, at_finger=((20, .6), (80, .6)))
    y, a = np.arange(0, 5, .01), np.radians(50)

    def half(band, r):
        return y[np.flatnonzero(band.distance(np.stack([np.full_like(y, r * np.sin(a)), y, np.full_like(y, r * np.cos(a))], -1)) < 0)[-1]]
    wide = np.interp(50, (20, 80), (4.0, 2.4))
    assert abs(half(lean, BORE / 2 + .02) - .6 * wide) < .08, half(lean, BORE / 2 + .02)
    assert half(BAND, BORE / 2 + .02) > .95 * wide
    assert abs(half(lean, BORE / 2 + 1.7) - half(BAND, BORE / 2 + 1.7)) < .06


def test_onto_clay():
    """Laid over a plain ring's shoulders: one closed solid, both sides alike, the hole untouched."""
    import manifold3d as m3d
    ring = m3d.Manifold.cylinder(6, 10.4, 10.4, 180, True) - m3d.Manifold.cylinder(9, BORE / 2, BORE / 2, 180, True)
    clay = C._from_mesh(repair.from_manifold(ring.rotate([90, 0, 0])), .12, ((-14, -6, -14), (14, 6, 14)))
    made = C.polish(BAND.onto(clay, (20, 26), (68, 80)), C.Box((-13, -5, 0), (13, 5, 13), .5), .12)
    metal, _ = C.finish(made, BORE)
    assert metal.is_watertight and len(metal.split(only_watertight=False)) == 1
    v = metal.vertices
    assert np.hypot(v[:, 0], v[:, 2]).min() > BORE / 2 - .02
    for x in (1, -1):
        side = v[(np.sign(v[:, 0]) == x) & (np.abs(np.degrees(np.arctan2(np.abs(v[:, 0]), v[:, 2])) - 44) < 1)]
        tip = np.hypot(side[:, 0], side[:, 2]).max()
        assert 11.25 < tip < 11.5, f'worn, not melted: {tip:.2f}'


def test_refusals():
    for rows, inside, word in ((ROWS[::-1], (), 'one after the other'), (ROWS, ((20, 11.2), (80, 9.0)), 'metal under')):
        try:
            StuddedBand(BORE, rows, BAND.half_width, inside)
        except ValueError as e:
            assert word in str(e), e
        else:
            raise AssertionError(f'not refused: {word}')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print(name, 'ok')
