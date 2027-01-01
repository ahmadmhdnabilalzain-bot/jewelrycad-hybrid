"""bench.traced: writing copied from a photo. A lost dot, a joined gap, an extra stroke and their like are each named, at
their place; the true copy, and a copy with every line a little fuller, have no fault."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manifold3d as m3d
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

from bench import traced
from bench.heightmap import Frame

K, SIZE = 40.0, (700, 560)                       # px per mm, width and height
FRAME = Frame(px_per_mm=K, middle=(350, 280))
RING, BOWL, STEM, TAIL = 'ring', 'bowl', 'stem', 'tail'
DOTS = [(250, 150), (278, 150), (264, 175)]      # three dots 0.2 mm apart
STROKES = {STEM: [(150, 125), (150, 420)], TAIL: [(168, 440), (420, 440)],                  # a gap between stem and tail
           BOWL: [(320, 250), (330, 330), (400, 360), (470, 330), (480, 250)], 'bar': [(470, 120), (600, 200)]}
EYE = (560, 330, 24)                             # a small closed letter with an eye


def writing(leave=(), width: int = 16, more=(), dots=DOTS, eye: bool = True, turn: bool = False) -> np.ndarray:
    im = Image.new('1', SIZE)
    d = ImageDraw.Draw(im)
    d.ellipse((40, 20, 660, 540), outline=1, width=14)
    for line in [p for k, p in STROKES.items() if k not in leave] + list(more):
        d.line(line, fill=1, width=width, joint='curve')
    for x, y in dots:
        d.polygon([(x - 10, y), (x, y - 10), (x + 10, y), (x, y + 10)], fill=1)
    x, y, r = EYE
    d.ellipse((x - r, y - r, x + r, y + r), fill=1)
    if eye:
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=0)
    m = np.array(im)
    return m[:, ::-1] if turn else m


def photo_of(mask: np.ndarray, seed: int = 1) -> np.ndarray:
    """Dark cuts in grey metal lit from one side, with grain, scratches and glints in the cuts."""
    rng = np.random.default_rng(seed)
    h, w = mask.shape
    metal = 150 + 50 * np.linspace(-1, 1, w)[None, :] + 20 * np.linspace(-1, 1, h)[:, None]
    im = np.where(nd.gaussian_filter(mask.astype(float), 1) > .5, metal * .28, metal) + rng.normal(0, 6, mask.shape)
    im[300:301, 200:300] *= .85                                                     # a scratch
    for y, x in np.argwhere(mask)[rng.integers(0, mask.sum(), 12)]:
        im[y - 1:y + 1, x - 1:x + 1] = 180                                          # dust shining in a cut
    return np.repeat(im.clip(0, 255).astype(np.uint8)[..., None], 3, 2)


def face() -> np.ndarray:
    y, x = np.indices(SIZE[::-1])
    return ((x - 350) / 325) ** 2 + ((y - 280) / 275) ** 2 < 1


SEEN = traced.read(photo_of(writing()), face(), K)


def faults(built) -> list:
    return traced.compare(SEEN, built, K)


def near(f, x, y, px=16) -> bool:
    return np.hypot(f.px[0] - x, f.px[1] - y) < px


def test_the_photo_is_read_as_it_was_drawn():
    assert (SEEN ^ writing()).mean() < .01
    assert traced.tally(SEEN, K) == traced.tally(writing(), K) == {'marks': 9, 'dots': 3, 'eyes_and_fields': 2}


def test_the_true_copy_and_a_fuller_one_have_no_fault():
    assert faults(writing()) == []
    assert faults(nd.binary_dilation(writing(), iterations=3)) == []                # every line 0.15 mm wider


def test_a_lost_dot_is_named_at_its_place():
    for i, (x, y) in enumerate(DOTS):
        got = faults(writing(dots=DOTS[:i] + DOTS[i + 1:]))
        assert [f.what for f in got] == ['lost'] and near(got[0], x, y), (i, [str(f) for f in got])


def test_a_joined_gap_is_named_at_its_place():
    got = faults(writing(more=[[(150, 415), (172, 440)]]))
    assert [(f.what, f.of) for f in got] == [('joined', 'stroke')] and near(got[0], 158, 430), [str(f) for f in got]
    got = faults(writing(more=[[(250, 150), (278, 150)]], ))                        # two dots run together
    assert any(f.what == 'joined' and near(f, 264, 150) for f in got), [str(f) for f in got]


def test_a_hair_of_a_join_between_a_letter_and_its_ring_is_named():
    """The seal's small sign beside its ring: a bridge 3 px (0.07 mm) wide, the ground open beside it."""
    sign = [(612, 232), (626, 262)]                                                 # stands clear of the ring's wall
    photo = traced.read(photo_of(writing(more=[sign])), face(), K)
    assert traced.tally(photo, K)['marks'] == 10 and traced.compare(photo, writing(more=[sign]), K) == []
    shut = writing(more=[sign])
    wall = 626 + int(np.flatnonzero(~shut[262, 626:])[0])
    ring = wall + int(np.flatnonzero(shut[262, wall:])[0])
    shut[261:264, wall:ring] = True
    got = traced.compare(photo, shut, K)
    assert ('joined', 'stroke') in [(f.what, f.of) for f in got] and all(near(f, (wall + ring) / 2, 262) for f in got), [str(f) for f in got]


def test_an_extra_stroke_or_dot_is_named_at_its_place():
    got = faults(writing(more=[[(230, 250), (270, 300)]]))
    assert [(f.what, f.of) for f in got] == [('extra', 'stroke')] and near(got[0], 250, 275), [str(f) for f in got]
    got = faults(writing(dots=DOTS + [(400, 220)]))
    assert [f.what for f in got] == ['extra'] and near(got[0], 400, 220), [str(f) for f in got]


def test_a_broken_stroke_a_filled_eye_and_a_cut_ring_are_named():
    broken = writing()
    broken[250:256, 130:170] = False
    assert [(f.what, f.of) for f in faults(broken)] == [('parted', 'stroke')] and near(faults(broken)[0], 150, 253)
    got = faults(writing(eye=False))
    assert [(f.what, f.of) for f in got] == [('lost', 'ground')] and near(got[0], 560, 330), [str(f) for f in got]
    ring = writing()
    ring[10:50, 346:354] = False                                                    # still one stroke, no longer a ring
    assert [(f.what, f.of) for f in faults(ring)] == [('joined', 'ground')] and near(faults(ring)[0], 350, 27)


def test_a_gap_closed_between_strokes_already_joined_is_named():
    seen = writing(more=[[(320, 250), (480, 250)][:1] + [(400, 262)], [(425, 262), (480, 250)]])    # a bowl nearly closed
    shut = writing(more=[[(320, 250), (400, 262)], [(395, 262), (430, 262)], [(425, 262), (480, 250)]])
    got = traced.compare(seen, shut, K)
    assert [(f.what, f.of) for f in got] == [('parted', 'ground')] and near(got[0], 412, 262), [str(f) for f in got]


def test_a_short_stroke_and_one_that_runs_on_are_named():
    short = writing()
    short[380:425, 130:160] = False
    assert [f.what for f in faults(short)] == ['short'] and near(faults(short)[0], 150, 402), [str(f) for f in faults(short)]
    assert [f.what for f in faults(writing(more=[[(420, 440), (450, 430)]]))] == ['over']


def test_a_turned_copy_is_not_the_same_writing():
    assert len(faults(writing(turn=True))) > 5


def to_px(p):
    return np.c_[350 + K * p[:, 0], 280 - K * p[:, 1]]


def _plate(mask: np.ndarray) -> m3d.Manifold:
    """A 1.2 mm plate with the strokes 0.3 deep in its face at z = 0."""
    from skimage import measure
    loops = [FRAME.mm(c[:, ::-1]) for c in measure.find_contours(mask.astype(float), .5)]
    strokes = m3d.CrossSection(loops, m3d.FillRule.EvenOdd).extrude(1).translate((0, 0, -.3))
    return m3d.Manifold.cube((18, 15, 1.2), True).translate((0, 0, -.6)) - strokes


def test_the_finished_metal_is_what_is_read():
    assert faults(traced.cut(_plate(writing()), 0, to_px, SEEN.shape)) == []
    got = faults(traced.cut(_plate(writing(dots=DOTS[1:])), 0, to_px, SEEN.shape))
    assert [f.what for f in got] == ['lost'] and near(got[0], *DOTS[0]), [str(f) for f in got]
    blank = traced.cut(m3d.Manifold.cube((18, 15, 1), True), .5, to_px, SEEN.shape)
    assert not blank.any() and sum(f.what == 'lost' for f in faults(blank)) >= 9          # a plain plate


def test_a_mend_is_told_with_its_reason():
    lost = SEEN.copy()
    lost[:, 140:160][200:240] = False                                               # wax over the stem
    whole, told = traced.mended(lost, [traced.Mend(((142, 190), (158, 190), (158, 250), (142, 250)), True, 'wax', sure=False)])
    assert traced.compare(whole, writing(), K) == [] and 'wax' in told[0] and 'NOT SURE' in told[0]
    try:
        traced.mended(lost, [traced.Mend(((0, 0), (1, 0), (1, 1)), True, ' ')])
    except ValueError:
        return
    raise AssertionError('a mend without a reason was taken')


def test_an_unread_photo_is_refused():
    for seen in (np.zeros_like(SEEN), SEEN[:-1]):
        try:
            traced.compare(seen, writing(), K)
        except ValueError:
            continue
        raise AssertionError('compared with nothing')


if __name__ == '__main__':
    for name, f in list(globals().items()):
        if name.startswith('test_'):
            f()
            print('ok', name)
