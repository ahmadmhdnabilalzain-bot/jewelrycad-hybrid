"""The stone finder, and the comparison of a photo with the build, on fields drawn here, so every place and size is known.

    uv run python engine/bench/test_stones_on_photo.py      # no Blender, no network; about two minutes
"""
from __future__ import annotations

import sys
from functools import cache
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import clay as C
from bench import stones_compare as K
from bench import stones_ground as G
from bench import stones_on_photo as S
from bench.camera import facing
from bench.pave import Field
from bench.stones_seen import laid_over
from export import Stone

GOLD, WHITE = np.array([205., 150, 75]), np.array([95., 95, 97])
ROSE = np.array([222., 178, 162])                             # pale rose gold: Lab chroma 19, GOLD's is 49
SIDE, PITCH, EDGE = 400, 50, 35
BEAD = 13                                                     # px, 0.325 mm
OUTLINE = [(EDGE, EDGE), (SIDE - EDGE, EDGE), (SIDE - EDGE, SIDE - EDGE), (EDGE, SIDE - EDGE)]
CAM = facing((SIDE, SIDE), 0.025, (SIDE / 2, SIDE / 2))       # 40 px per mm


def _grid(fine: int = 2) -> tuple[np.ndarray, np.ndarray]:
    q = (np.arange(SIDE * fine) + .5) / fine
    return np.meshgrid(q, q)


def _stone(img, x, y, at, across, rng, tilt=1.0):
    """A brilliant: eight wedges in two rings and a table, each its own grey. tilt: short over long axis, long one level."""
    u, v = (x - at[0]) / (across / 2), (y - at[1]) / (across / 2 * tilt)
    r, wedge = np.hypot(u, v), ((np.arctan2(v, u) / (2 * np.pi) % 1) * 16).astype(int)
    greys = rng.uniform(130, 255, (3, 16))
    here = r < 1
    img[here] = greys[np.digitize(r[here], (.35, .7)), wedge[here]][:, None] * [.97, .99, 1.0]


def _bead(img, x, y, at, across, metal):
    """A polished ball: dark at its rim, one soft light on it."""
    box = tuple(slice(max(int(2 * q - across) - 2, 0), int(2 * q + across) + 3) for q in at[::-1])        # of `_grid(2)`
    img, x, y = img[box], x[box], y[box]
    r = np.hypot(x - at[0], y - at[1]) / (across / 2)
    glint = np.exp(-((x - at[0] + across * .12) ** 2 + (y - at[1] + across * .12) ** 2) / (2 * (across * .16) ** 2))
    here = r < 1
    img[here] = np.clip(metal * (1.25 - .7 * r[here] ** 2)[:, None] + 120 * glint[here][:, None], 0, 255)


def _photo(img) -> np.ndarray:
    small = img.reshape(SIDE, 2, SIDE, 2, 3).mean((1, 3))
    noise = np.random.default_rng(5).normal(0, 3, small.shape)
    return np.clip(ndimage.gaussian_filter(small, (.6, .6, 0)) + noise, 0, 255).astype(np.uint8)


def _gaps(places) -> np.ndarray:
    return np.concatenate([places + [0, down * PITCH * .577] for down in (-1, 1)])


def field(metal, tilt=1.0, beads=None) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(photo, stones' places, their sizes, the places left bare). Rows in honeycomb, 36 px at the left to 46 at the
    right, two places without a stone. beads: places; None: one in every three-cornered gap."""
    rng = np.random.default_rng(3)
    x, y = _grid()
    img = np.empty((*x.shape, 3))
    img[:] = metal * .8
    places = np.array([(65 + PITCH * i + PITCH / 2 * (j % 2), 65 + PITCH * .87 * j) for j in range(7) for i in range(6)
                       if 65 + PITCH * i + PITCH / 2 * (j % 2) < SIDE - 60])
    bare = np.zeros(len(places), bool)
    bare[[14, 27]] = True
    size = 36 + 10 * (places[:, 0] - 65) / (SIDE - 130)
    for at in _gaps(places) if beads is None else beads:
        _bead(img, x, y, at, BEAD, metal)
    for at, across in zip(places[~bare], size[~bare]):
        _stone(img, x, y, at, across, rng, tilt)
    return _photo(img), places[~bare], size[~bare], places[bare]


def _matched(found, places) -> tuple[np.ndarray, np.ndarray]:
    return cKDTree(found.pixels).query(places)


def test_every_stone_and_no_bead():
    for name, metal in (('gold', GOLD), ('white metal', WHITE)):
        photo, places, size, bare = field(metal)
        found = S.find_stones(photo, OUTLINE)
        far, i = _matched(found, places)
        assert len(found.pixels) == len(places), f'{name}: {found.why}, {len(places)} were drawn'
        assert far.max() < 3, f'{name}: a centre is {far.max():.1f} px off'
        off = found.seen_px[i] / size - 1
        assert np.abs(off).max() < .12, f'{name}: a size is {np.abs(off).max():.0%} off'
        assert _matched(found, bare)[0].min() > 30, f'{name}: a stone in a bare place'
        assert found.confidence.min() > .6 and found.confidence.max() <= 1, f'{name}: {found.confidence.min():.2f}'


def test_a_loose_cluster_on_pale_gold_is_found():
    """Seven stones with metal round them, as a flower head has. A clear stone stands out from gold by the gold's own
    colour, so on pale gold the same stones must not count as less of a field."""
    x, y = _grid()
    rng = np.random.default_rng(3)
    img = np.empty((*x.shape, 3))
    img[:] = ROSE * .85
    places = np.array([(200, 200)] + [(200 + 62 * np.cos(a), 200 + 62 * np.sin(a)) for a in np.arange(6) * np.pi / 3])
    for at in places:
        _stone(img, x, y, at, 54, rng)
    found = S.find_stones(_photo(img), OUTLINE)
    assert len(found.pixels) == len(places), f'{len(found.pixels)} of {len(places)}, {found.why}'
    assert _matched(found, places)[0].max() < 3 and abs(np.median(found.seen_px) / 54 - 1) < .12, found.why


def test_glints_on_pale_gold_are_no_stones():
    """Reflections are as white as stones, so reading pale gold more strongly must not make stones of a few of them."""
    x, y = _grid()
    rng = np.random.default_rng(2)
    img = np.empty((*x.shape, 3))
    img[:] = ROSE * .85
    for _ in range(6):                                  # blown patches with broken light in them
        cx, cy, a, b = rng.uniform(70, 330), rng.uniform(70, 330), rng.uniform(18, 34), rng.uniform(12, 24)
        here = np.hypot((x - cx) / a, (y - cy) / b) < 1
        grain = ndimage.gaussian_filter(rng.uniform(150, 255, x.shape), 2)
        img[here] = np.clip((grain - grain.mean()) * 8 + 215, 140, 255)[here][:, None]
    found = S.find_stones(_photo(img), OUTLINE)
    assert not len(found.pixels), found.why


def _brilliant(img, x, y, at, across, rng, tilt=1.0):
    """A large stone as a sharp photo shows it: many small facets, each its own grey."""
    far = np.hypot(x - at[0], (y - at[1]) / tilt) < across / 2
    seeds = np.array(at) + (rng.uniform(-.5, .5, (int(across ** 2 / 40), 2)) * across)          # as fine as real ones: 0.4 of pixels on an edge
    _, i = cKDTree(seeds).query(np.stack([x[far], y[far]], 1))
    img[far] = rng.uniform(150, 255, len(seeds))[i][:, None] * [.97, .99, 1.0]


def _lone(places, across, metal=ROSE):
    x, y = _grid()
    rng = np.random.default_rng(4)
    img = np.empty((*x.shape, 3))
    img[:] = metal * .85
    for at in places:
        _brilliant(img, x, y, at, across, rng)
    return img, x, y


def test_one_or_two_lone_stones_are_found_and_sized():
    for places, across in (([(200, 200)], 90), ([(130, 200), (280, 200)], 80), ([(200, 200)], 220)):
        found = S.find_stones(_photo(_lone(places, across)[0]), OUTLINE)
        assert len(found.pixels) == len(places), f'{len(found.pixels)} of {len(places)} at {across} px: {found.why}'
        assert _matched(found, np.array(places))[0].max() < 4, found.why
        assert np.abs(found.seen_px / across - 1).max() < .05, f'{found.seen_px.round()} for {across}'


def test_a_lone_stone_in_a_white_rim_gets_no_single_size():
    """A white bezel reads as more of the stone, so a size read by colour is a ceiling and is never handed over alone."""
    img, x, y = _lone([(200, 200)], 90)
    out = np.hypot(x - 200, y - 200)
    img[(out >= 45) & (out < 56)] = (225 - 3 * (out - 45))[(out >= 45) & (out < 56)][:, None]
    found = S.find_stones(_photo(img), OUTLINE)
    assert len(found.pixels) == 1 and 'rim not certain' in found.why, found.why
    _refuses('rim not certain', lambda: found.seen_mm(CAM, np.zeros((1, 3))))


def test_stones_on_white_metal_say_the_rim_is_not_certain():
    found = S.find_stones(field(WHITE)[0], OUTLINE)
    assert len(found.pixels) and 'rim not certain' in found.why, found.why


def test_a_smooth_bright_oval_on_gold_is_no_stone():
    x, y = _grid()
    img = np.empty((*x.shape, 3))
    img[:] = ROSE * .85
    here = np.hypot((x - 200) / 60, (y - 200) / 42) < 1
    img[here] = (235 - .3 * np.abs(x - 190))[here][:, None]
    found = S.find_stones(_photo(img), OUTLINE)
    assert not len(found.pixels), found.why


def test_a_stone_under_claws_keeps_its_size():
    """Seven tilted stones with claws over their rims: a disc sits inside them, so the reader gives a range, the disc's
    size to the one read from the arc that shows, and says so."""
    places = [(200, 200)] + [(200 + 92 * np.cos(a), 200 + 92 * np.sin(a)) for a in np.arange(6) * np.pi / 3]
    x, y = _grid()
    rng = np.random.default_rng(4)
    img = np.empty((*x.shape, 3))
    img[:] = ROSE * .85
    for at in places:
        _brilliant(img, x, y, at, 76, rng, tilt=.7)
    for px, py in places:
        for a in np.radians([30, 150, 210, 330]):
            img[np.hypot(x - px - 38 * np.cos(a), y - py - 38 * .7 * np.sin(a)) < 9] = ROSE       # a prong a quarter of the stone across
    found = S.find_stones(_photo(img), OUTLINE)
    assert len(found.pixels) == 7, f'{len(found.pixels)} of 7: {found.why}'
    low, high = np.median(found.seen_px), np.median(found.upto_px)
    assert low < 1.05 * 76 and abs(high / 76 - 1) < .05 and 'up to' in found.why, f'{low:.0f} to {high:.0f} px for 76'


def test_the_facets_of_one_large_stone_are_not_given_as_stones():
    """One large brilliant on white metal reads as a scatter of small discs, each a poor match: none is reported."""
    x, y = _grid()
    out = np.hypot(x - 200, y - 200)
    turn = (np.arctan2(y - 200, x - 200) + np.pi) / (2 * np.pi)
    grey = np.random.default_rng(2).uniform(40, 255, (5, 24))
    img = np.empty((*x.shape, 3))
    img[:] = WHITE * .9
    far = out < 130
    img[far] = grey[np.minimum((out / 130 * 4).astype(int), 4), (turn * 24).astype(int) % 24][far][:, None]
    found = S.find_stones(_photo(img), OUTLINE)
    assert not len(found.pixels) and 'look yourself' in found.why, f'{len(found.pixels)}: {found.why}'


def test_finding_none_never_says_there_are_none():
    x, y = _grid()
    plain = np.empty((*x.shape, 3))
    plain[:] = GOLD
    plain *= (.8 + .3 * np.sin(x / 60 + y / 90))[..., None]
    found = S.find_stones(_photo(plain), OUTLINE)
    assert found.why.startswith('none found, look yourself') and 'no stones' not in found.why, found.why


def test_a_tilted_stone_keeps_its_diameter():
    photo, places, size, _ = field(GOLD, tilt=.7)
    found = S.find_stones(photo, OUTLINE)
    far, i = _matched(found, places)
    assert len(found.pixels) == len(places) and far.max() < 4, found.why
    assert abs(np.median(found.seen_px[i] / size) - 1) < .08, 'the long axis is the diameter'


def test_rows_with_bare_gold_round_them():
    """A loose outline takes in bare metal: discs twice as wide as the stones lie over a row and must not win."""
    across, rng = 36, np.random.default_rng(3)
    for rows in (1, 3):
        x, y = _grid()
        img = np.empty((*x.shape, 3))
        img[:] = GOLD * .8
        xs = np.arange(68, 337, across + 3.0)
        ys = 200 + 80 * (np.arange(rows) - (rows - 1) / 2)
        places = np.array([(a, b) for b in ys for a in xs])
        for b in ys:                                   # two shared claws at each junction, above and below the line
            for a in np.r_[xs[0] - 19.5, xs + 19.5]:
                for side in (-1, 1):
                    _bead(img, x, y, (a, b + side * across * .45), across * .3, GOLD)
        for at in places:
            _stone(img, x, y, at, across, rng)
        found = S.find_stones(_photo(img), OUTLINE)
        assert len(found.pixels) == len(places), f'{rows} rows: {len(found.pixels)} of {len(places)}, {found.why}'
        assert _matched(found, places)[0].max() < 5 and abs(np.median(found.seen_px) / across - 1) < .15, found.why


def test_polished_balls_are_no_stones():
    x, y = _grid()
    img = np.empty((*x.shape, 3))
    img[:] = WHITE * .5
    for a in range(65, SIDE - 40, 45):
        for b in range(65, SIDE - 40, 45):
            _bead(img, x, y, (a, b), 40, WHITE * 1.6)
    found = S.find_stones(_photo(img), OUTLINE)
    assert not len(found.pixels) and 'polished' in found.why, found.why
    assert found.ask == 'polished beads or stones?', found.why


def test_too_few_pixels_says_the_number():
    for metal in (GOLD, WHITE):
        photo, *_ = field(metal)
        for smaller in (3, 5):                 # 8 px stones run together into discs that could pass for larger stones
            side = SIDE // smaller
            small = np.asarray(Image.fromarray(photo).resize((side, side), Image.LANCZOS))
            found = S.find_stones(small, np.array(OUTLINE) / smaller)
            assert not len(found.pixels) and not len(found.seen_px) and not len(found.confidence), found.why
            assert f'{S.LEAST_PX:.0f} are needed' in found.why, found.why


def test_plain_metal_and_fretwork_give_nothing():
    x, y = _grid()
    plain = np.empty((*x.shape, 3))
    plain[:] = GOLD
    plain *= (.8 + .3 * np.sin(x / 60 + y / 90))[..., None]
    photo = _photo(plain)
    assert not len(S.find_stones(photo, OUTLINE).pixels)
    holes = (np.arange(SIDE) // 14 % 3 == 0)[:, None] & (np.arange(SIDE) // 14 % 3 == 0)
    cut = np.dstack([np.where(holes[..., None], 255, photo), np.where(holes, 0, 255)]).astype(np.uint8)
    assert not len(S.find_stones(cut, OUTLINE).pixels), 'the ground seen through a hole is no stone'


def test_it_feeds_a_pave_field():
    photo, places, size, _ = field(GOLD)
    found = S.find_stones(photo, OUTLINE)
    clay = C._from_mesh(trimesh.creation.box((10, 10, 2)), .1, None)
    at = C.pick(clay, CAM, found.pixels)
    seen = found.seen_mm(CAM, at)
    coat = Field('coat', (C.patch(clay, CAM, OUTLINE),), (1.2, 1.1, 1.0), lay='centres', at=at, seen_mm=seen)
    _, i = _matched(found, places)
    assert np.abs(CAM.project(coat.at)[0] - found.pixels).max() < .1
    assert np.abs(coat.seen_mm[i] / (size / CAM.px_per_mm) - 1).max() < .13
    assert S.over_photo(photo, found, OUTLINE).size == (2 * (SIDE - 2 * EDGE),) * 2


def test_stones_marked_by_hand_are_stones_like_any_other():
    """Where the reader finds none, each stone is marked by the two ends of its long axis on the enlarged photo."""
    photo = _photo(_lone([(150, 200), (260, 200)], 90, metal=WHITE)[0])
    big = S.enlarged(photo, OUTLINE)
    assert max(big.size) >= 1000
    found = S.marked(photo, OUTLINE, [[(105, 200), (195, 200)], [(260, 155), (260, 245)]])
    assert np.allclose(found.pixels, [(150, 200), (260, 200)]) and np.allclose(found.seen_px, 90), found.pixels
    assert found.seen_mm(CAM, np.zeros((2, 3))).shape == (2,) and 'by hand' in found.why
    assert S.over_photo(photo, found, OUTLINE).getpixel((2 * (150 - EDGE) + 90, 2 * (200 - EDGE))) == (230, 20, 20)
    _refuses('same stone', lambda: S.marked(photo, OUTLINE, [[(105, 200), (195, 200)], [(110, 205), (190, 205)]]))
    _refuses('outside the outline', lambda: S.marked(photo, OUTLINE, [[(5, 5), (25, 5)]]))
    _refuses('two ends', lambda: S.marked(photo, OUTLINE, [(105, 200), (195, 200)]))
    _refuses('under 3 px', lambda: S.marked(photo, OUTLINE, [[(150, 200), (151, 200)]]))


def _refuses(text, call):
    try:
        call()
    except ValueError as e:
        assert text in str(e), e
    else:
        raise AssertionError(f'no error that says {text!r}')


def test_wrong_input_raises():
    photo = np.zeros((SIDE, SIDE, 3), np.uint8)
    _refuses('crosses itself', lambda: S.find_stones(photo, [(50, 50), (200, 200), (200, 50), (50, 200)]))
    _refuses('outside the photo', lambda: S.find_stones(photo, [(50, 50), (500, 50), (500, 200)]))
    _refuses('3 or more', lambda: S.find_stones(photo, [(50, 50), (90, 50)]))
    _refuses('uint8', lambda: S.find_stones(photo / 255., OUTLINE))
    _refuses('too few for one stone', lambda: S.find_stones(photo, [(50, 50), (56, 50), (56, 56)]))
    _refuses('0 stones', lambda: S.find_stones(photo, OUTLINE).seen_mm(CAM, np.zeros((0, 3))))


# ---------------------------------------------------------------- the same field, built

# Its top lies 0.1 mm under the girdles.
PLATE = trimesh.creation.box((10, 10, 1), trimesh.transformations.translation_matrix((0, 0, -.6)))


def _built(places, size_px, normal=(0., 0., 1.)) -> list[Stone]:
    at = (np.asarray(places) - SIDE / 2) / CAM.px_per_mm * [1, -1]
    return [Stone('round', (float(d),), (x, y, 0.), normal, 'pave') for (x, y), d in zip(at, size_px / CAM.px_per_mm)]


def _beaded(beads, across=BEAD) -> trimesh.Trimesh:
    """The plate with a ball at each of these places, its top 0.2 mm over the girdles."""
    d = across / CAM.px_per_mm
    ball = trimesh.creation.icosphere(2, d / 2)
    at = (np.asarray(beads) - SIDE / 2) / CAM.px_per_mm * [1, -1]
    return trimesh.util.concatenate([PLATE, *(ball.copy().apply_translation((x, y, .2 - d / 2)) for x, y in at)])


def _packed(places, size) -> np.ndarray:
    """Beads side by side over all the ground, off the stones."""
    every = np.array([(20 + BEAD * (i + .5 * (j % 2)), 20 + BEAD * .87 * j) for j in range(33) for i in range(28)])
    far, i = cKDTree(places).query(every)
    return every[far > size[i] / 2 + BEAD / 4]


@cache
def _drawn():
    photo, places, size, bare = field(GOLD)
    return photo, S.find_stones(photo, OUTLINE), places, size, bare


def _against(places, size_px, metal=None) -> K.Comparison:
    photo, found, laid, *_ = _drawn()
    return K.compare('field', [(found, OUTLINE)], _beaded(_gaps(laid)) if metal is None else metal, _built(places, size_px),
                     CAM, photo, [BEAD] * 6)


@cache
def _packed_photo():
    photo, *_ = field(GOLD, beads=_packed(*_drawn()[2:4]))
    return photo, S.find_stones(photo, OUTLINE)


def test_the_same_field_passes_with_its_true_numbers():
    _, _, places, size, _ = _drawn()
    c = _against(places, size)
    assert not c.problems and 'PASS' in c.line(), c.line()
    mm2 = ((SIDE - 2 * EDGE) / CAM.px_per_mm) ** 2
    assert c.photo.count == c.build.count == len(places)
    assert abs(c.build.per_mm2 * mm2 / len(places) - 1) < .02
    covered = np.pi / 4 * (size ** 2).sum() / (SIDE - 2 * EDGE) ** 2
    assert abs(c.build.cover / covered - 1) < .02 and abs(c.photo.cover / covered - 1) < .15
    assert min(abs(d - k) for d in c.build.rows.deg for k in (0, 60, 120, 180)) < 4, c.build.rows


def test_each_damage_fails_by_its_own_number():
    _, _, places, size, _ = _drawn()
    rng = np.random.default_rng(1)
    middle, usual = places.mean(0), np.full(len(size), size.mean())
    corner = np.hypot(*(places - places.min(0)).T) > 110
    r = np.radians(30)
    turned = (places - middle) @ [[np.cos(r), np.sin(r)], [-np.sin(r), np.cos(r)]] + middle
    kept = (np.abs(turned - SIDE / 2) < SIDE / 2 - EDGE).all(1)
    damage = {'stones': (places[rng.permutation(len(places))[:len(places) * 7 // 10]], usual),
              'size mm': (places, .7 * size), 'cover': (places, .7 * size),
              'size spread': (places, size * np.exp(rng.normal(0, .35, len(size)))),
              'rows turned, deg': (turned[kept], usual), 'rows': (places + rng.normal(0, 11, places.shape), usual),
              'pitch spread': (places + rng.normal(0, 11, places.shape), usual),
              'widest bare mm': (places[corner], usual)}
    for number, (at, across) in damage.items():
        c = _against(at, across[:len(at)])
        assert number in c.problems and f'{number} ' in c.line() and 'FAILS' in c.line(), f'{number}: {c.line()}'
    assert c.build.bare_at == 'upper left', c.build.bare_at
    assert np.hypot(*(c.build.bare_px - places.min(0))) < 60, c.build.bare_px


def test_bare_metal_beside_the_stones_fails():
    _, _, places, size, _ = _drawn()
    stones, packed, (photo, found) = _built(places, size), _beaded(_packed(places, size)), _packed_photo()

    def told(metal, rgba=photo, stones_there=found):
        c = K.compare('field', [(stones_there, OUTLINE)], metal, stones, CAM, rgba)
        return next(k for k in c.checks if k.name == 'bare metal'), c
    same, whole = told(packed)
    assert same.ok and not whole.problems, whole.line()
    bare, whole = told(PLATE)
    assert whole.problems == ['bare metal'] and bare.value > .3, whole.line()
    too_many, _ = told(packed, *_drawn()[:2])
    assert not too_many.ok and too_many.value < 0, too_many


def test_bare_metal_is_the_share_that_was_drawn():
    photo, _, places, size, _ = _drawn()
    drawn = K.Stones(places, size, np.ones(len(size)), np.zeros(len(size)))
    _, inside, laid = laid_over(OUTLINE, drawn)
    gaps = _gaps(places)
    beads = laid_over(OUTLINE, K.Stones(gaps, np.full(len(gaps), BEAD), np.ones(len(gaps)), np.zeros(len(gaps))))[2]
    true = (inside & ~laid & ~beads).sum() / inside.sum()
    ours = G.built_ground(OUTLINE, _beaded(gaps), _built(places, size), CAM)
    assert abs(ours.bare - true) < .03, f'{ours.bare:.3f} of the build, {true:.3f} drawn'
    assert abs(np.median(ours.beads_mm) * CAM.px_per_mm / BEAD - 1) < .1, np.median(ours.beads_mm)
    seen = G.bare_on_photo(photo, OUTLINE, drawn, CAM.px_per_mm)
    assert abs(seen.share - true) < .1, f'{seen} on the photo, {true:.3f} drawn'


def test_beads_too_large_or_missing_fail():
    _, _, places, size, _ = _drawn()
    for metal, wrong in ((_beaded(_gaps(places)), False), (_beaded(_gaps(places), 2 * BEAD), True), (PLATE, True)):
        c = _against(places, size, metal)
        assert ('bead mm' in c.problems) == wrong, c.line()


def test_a_photo_that_cannot_tell_gives_no_number():
    photo, found, places, size, _ = _drawn()
    on = K.Stones(found.pixels, found.seen_px, np.ones(len(found.pixels)), np.zeros(len(found.pixels)))
    washed = (245 + photo // 26).astype(np.uint8)
    burnt = photo.copy()
    burnt[~laid_over([(0, 0), (SIDE, 0), (SIDE, SIDE), (0, SIDE)], on)[2][1:SIDE + 1, 1:SIDE + 1]] = 255
    for rgba, scale, why in ((photo, 20, '5.0 px per bead'), (washed, CAM.px_per_mm, 'washed out'),
                             (burnt, CAM.px_per_mm, 'burnt out')):
        got = G.bare_on_photo(rgba, OUTLINE, on, scale)
        assert got.share is None and why in got.why, got
    c = K.compare('f', [(found, OUTLINE)], PLATE, _built(places, size), CAM, washed)
    assert len(c.unread) == 2 and 'NOT READ: bare metal, outline 1: ' in c.line() and '0 beads measured' in c.line(), c.line()
    assert not {'bare metal', 'bead mm'} & {k.name for k in c.checks}


def test_a_tilted_girdle_covers_less_and_keeps_its_diameter():
    _, _, places, size, _ = _drawn()
    lean = np.array([np.sin(1.), 0, np.cos(1.)])                     # to the right: the long axis stands upright
    s, _ = K.built(OUTLINE, PLATE, _built(places[:3], size[:3], lean), CAM)
    assert np.allclose(s.short, np.cos(1.), atol=.02) and np.allclose(np.abs(np.sin(s.turn)), 1, atol=.02)
    assert np.allclose(s.long_px, size[:3], rtol=.01)


def test_stones_behind_metal_do_not_count():
    _, _, places, size, _ = _drawn()
    lid = trimesh.creation.box((5, 10, .2), trimesh.transformations.translation_matrix((2.5, 0, 1.5)))
    seen, _ = K.built(OUTLINE, trimesh.util.concatenate([PLATE, lid]), _built(places, size), CAM)
    assert len(seen) == (places[:, 0] < SIDE / 2 - 1).sum() + (np.abs(places[:, 0] - SIDE / 2) <= 1).sum(), len(seen)
    assert _against(places, size, trimesh.util.concatenate([PLATE, lid])).problems


def test_parts_of_one_element_are_measured_together():
    _, found, places, size, _ = _drawn()
    middle, far = SIDE / 2, SIDE - EDGE
    halves = [[(a, EDGE), (b, EDGE), (b, far), (a, far)] for a, b in ((EDGE, middle), (middle, far))]
    left = found.pixels[:, 0] < middle
    fields = [(S.Found(found.pixels[k], found.seen_px[k], found.confidence[k], ''), o)
              for k, o in zip((left, ~left), halves)]
    c = K.compare('both', fields, _beaded(_gaps(places)), _built(places, size), CAM, _drawn()[0])
    whole = _against(places, size)
    assert c.build.count == whole.build.count and abs(c.build.per_mm2 / whole.build.per_mm2 - 1) < .02
    assert -.1 < c.build.cover / whole.build.cover - 1 <= 0, 'a stone that the cut goes through counts on one side of it'
    assert 'of outline' in c.build.bare_at and not c.problems, c.line()


def test_the_picture_shows_both_sides():
    photo, _, places, size, _ = _drawn()
    c = _against(places, size)
    im = np.asarray(K.beside(photo, Image.new('RGB', (200, 200), 'gray'), c, wide=300)).astype(int)
    assert im.shape[1] == 1200
    red = (im[..., 0] > 200) & (im[..., 1] < 60) & (im[..., 2] < 60)
    assert red[K.HEAD_PX:, 300:600].sum() > 500 and red[K.HEAD_PX:, 900:].sum() > 500, 'the stones of both sides are drawn'
    assert not red[K.HEAD_PX:, 600:900].any(), 'the clean build stays clean'


def test_the_comparison_names_what_it_lacks():
    _, found, places, size, _ = _drawn()
    stones = _built(places, size)
    none = S.Found(np.zeros((0, 2)), np.zeros(0), np.zeros(0), 'the photo is blurred')
    _refuses('the photo is blurred', lambda: K.compare('f', [(none, OUTLINE)], PLATE, stones, CAM, _drawn()[0]))
    _refuses('0 of the 1 built', lambda: K.built(OUTLINE, PLATE, _built([(5, 5)], np.array([40.])), CAM))
    lid = trimesh.creation.box((10, 10, .2), trimesh.transformations.translation_matrix((0, 0, 2)))
    _refuses(f'metal hides all {len(stones)}', lambda: K.built(OUTLINE, lid, stones, CAM))
    _refuses('2 stones in one outline', lambda: _against(places[:2], size[:2]))
    _refuses('not round', lambda: K.built(OUTLINE, PLATE, [Stone('oval', (2., 1.), (0, 0, 0))], CAM))


def _across(x, y, d):
    return [(x - d / 2, y), (x + d / 2, y)]


def test_a_white_seat_read_as_stone_is_flagged_by_the_pitch_and_the_mark_stands():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    xs = [150, 191.5, 233]                                   # 2.0 mm stones, 0.075 mm apart, 20 px per mm
    got = S.marked(photo, OUTLINE, [_across(x, 200, 50) for x in xs], px_per_mm=20)       # each edge read 25 % wide
    assert np.allclose(got.seen_px, 50), got.seen_px
    assert got.doubt == 'size uncertain: 1.8 to 2.75 mm (3 of 3 stones)', got.doubt


def test_two_measures_that_agree_give_a_melee_size_and_no_doubt():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    got = S.marked(photo, OUTLINE, [_across(x, 200, 41) for x in (150, 191.5, 233)], px_per_mm=20)
    assert np.allclose(got.seen_px, 40) and not got.doubt, (got.seen_px, got.doubt)


def test_a_lone_stone_is_bounded_by_its_table_and_claw_tips():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    edge = [_across(200, 200, 123)]                                               # a 5.0 mm stone, seat read with it
    alone = S.marked(photo, OUTLINE, edge, px_per_mm=20)
    assert alone.doubt == 'size uncertain: one measure only, 5.47 to 6.83 mm (1 of 1 stones)', alone.doubt
    table = S.marked(photo, OUTLINE, edge, px_per_mm=20, table=[_across(200, 200, 57)])
    assert np.allclose(table.seen_px, 123) and table.doubt == 'size uncertain: 4.45 to 6.83 mm (1 of 1 stones)', table.doubt
    claws = S.marked(photo, OUTLINE, [_across(200, 200, 90)], px_per_mm=20, claws=[_across(200, 200, 96)])
    assert np.allclose(claws.seen_px, 90) and not claws.doubt, (claws.seen_px, claws.doubt)


def test_stones_far_apart_are_no_row():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    got = S.marked(photo, OUTLINE, [_across(x, 200, 40) for x in (100, 250)], px_per_mm=20)
    assert np.allclose(got.seen_px, 40) and 'one measure only' in got.doubt, got.doubt


def test_spaced_stones_are_not_sized_by_their_pitch():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    got = S.marked(photo, OUTLINE, [_across(x, 200, 40) for x in (150, 206, 262)], px_per_mm=20)     # 0.8 mm apart
    assert np.allclose(got.seen_px, 40) and 'one measure only' in got.doubt, (got.seen_px, got.doubt)


def test_the_longer_pitch_counts_because_a_tilted_view_only_shortens_it():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    got = S.marked(photo, OUTLINE, [_across(x, 200, 40) for x in (170, 206, 247.5)], px_per_mm=20)
    assert np.allclose(got.seen_px[1], 40), got.seen_px


def test_the_pitch_is_measured_where_the_stones_sit_not_in_a_tilted_picture():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    ends = [_across(200, y, 40) for y in (170, 200, 230)]                    # 30 px apart in the picture, seen at a slant
    flat = S.marked(photo, OUTLINE, ends, px_per_mm=20)
    assert np.allclose(flat.seen_px, 40) and flat.doubt, (flat.seen_px, flat.doubt)     # the picture's pitch only flags
    there = S.marked(photo, OUTLINE, ends, px_per_mm=20, places=[(10, y) for y in (0, 2.075, 4.15)])
    assert np.allclose(there.seen_px, 40) and not there.doubt, (there.seen_px, there.doubt)


def test_a_pitch_a_hair_from_the_mark_snaps_it_to_a_melee_size_and_a_further_one_does_not():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    for edge, want, doubted in ((41, 40, False), (43, 43, True)):            # 2.05 and 2.15 mm, the pitch says 2.0
        got = S.marked(photo, OUTLINE, [_across(x, 200, edge) for x in (150, 191.5, 233)], px_per_mm=20)
        assert np.allclose(got.seen_px, want) and bool(got.doubt) == doubted, (edge, got.seen_px, got.doubt)
        assert got.unsure.tolist() == [doubted] * 3, got.unsure
        assert np.allclose(got.range_px, [36, 45 if edge == 41 else 46]), got.range_px   # sold sizes within 11 % of them


def test_a_stone_under_its_setting_is_always_uncertain_even_where_the_measures_agree():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    ends = [_across(x, 200, 41) for x in (150, 191.5, 233)]
    got = S.marked(photo, OUTLINE, ends, px_per_mm=20, setting='prong')
    assert np.allclose(got.seen_px, 40) and got.doubt == 'size uncertain: prong setting covers the girdle, 1.8 to 2.25 mm (3 of 3 stones)', got.doubt
    try:
        S.marked(photo, OUTLINE, ends, px_per_mm=20, setting='claw')
    except ValueError as e:
        assert 'claw' in str(e)
    else:
        raise AssertionError('an unknown setting was taken')


def test_a_stone_too_small_in_the_photo_gets_no_size_only_a_question():
    photo = np.full((SIDE, SIDE, 4), 235, np.uint8)
    got = S.marked(photo, OUTLINE, [_across(150, 200, 33), _across(250, 200, 60)], px_per_mm=20)
    assert got.unsure.tolist() == [True, True] and np.isnan(got.range_px[0]).all() and np.isfinite(got.range_px[1]).all()
    assert got.doubt == ('size not readable, ask or send a closer photo (1 of 2 stones under 40 px across); '
                         'size uncertain: one measure only, 2.67 to 3.33 mm (1 of 2 stones)'), got.doubt


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
