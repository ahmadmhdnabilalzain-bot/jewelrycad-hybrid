"""bench/lens.py: the photo's depth of field, found on the photo and drawn by Blender.  python engine/bench/test_lens.py

The photos are made here: a bracelet of stepped plates, drawn by Blender through a lens we know, laid a little off, with grain and
JPEG. The lens is searched in another light than the photo's: a real photo never has the bench's own.
"""
import contextlib
import io
import json
import sys
import tempfile
from functools import cache
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, judging, lens, look  # noqa: E402
from bench.checklist import Order  # noqa: E402
from bench.piece import Piece  # noqa: E402

SIZE = 900                              # px of the photo
RADIUS, HEIGHT, LINKS = 27.0, 14.0, 34  # mm, plates round the bracelet
APERTURE_TOLERANCE = .25                # of the true opening
FOCUS_TOLERANCE = .08                   # of the bracelet's own depth
RING_FOCAL = 5812.0                     # px, of the filigree ring's camera
TMP = tempfile.TemporaryDirectory()


@cache
def bracelet(steps_on: bool = True) -> Piece:
    """Plates with small steps on both faces, seen from above the rim: the far side shows its inner face, 55 mm behind the near.
    steps_on=False: the same with its relief gone, as a melted copy."""
    rng, parts = np.random.default_rng(3), []
    for i in range(LINKS):
        plate = trimesh.creation.box((4.6, 1.2, HEIGHT)).apply_translation((0, RADIUS, 0))
        steps = [trimesh.creation.box((*rng.uniform(.6, 1.6, 1), 1.4, *rng.uniform(.6, 1.6, 1)))
                 .apply_translation((rng.uniform(-1.5, 1.5), RADIUS + side * .4, z))
                 for z in np.arange(-HEIGHT / 2 + 1, HEIGHT / 2, 2) for side in (1, -1)]
        turn = trimesh.transformations.rotation_matrix(2 * np.pi * i / LINKS, (0, 0, 1))
        parts += [block.apply_transform(turn) for block in (plate, *(steps if steps_on else ()))]
    rot = Rotation.from_euler('x', -62, degrees=True).as_matrix()
    cam = camera.Camera(rot, 420.0, 420.0 * 14, SIZE / 2, SIZE / 2, SIZE, SIZE)
    return Piece(trimesh.util.concatenate(parts), [], Order('bracelet', colour='white'), cam, [])


def depths() -> np.ndarray:
    """mm from the lens."""
    p = bracelet()
    return p.camera.dist - p.camera.project(p.metal.vertices)[1]


def lens_at(share: float, blur_px: float) -> lens.Lens:
    """In focus at this share of the depth (0 = the nearest point), with this blur at the farthest."""
    z, p = depths(), bracelet()
    focus = z.min() + share * np.ptp(z)
    return lens.Lens(focus, blur_px / lens.Lens(focus, 1.0).blur_px(z.max(), p.camera.focal))


@cache
def photo(through: lens.Lens | None, name: str) -> Path:
    """What a camera with this lens sees; a pixel off to the side, as a fitted camera may be."""
    p, out = bracelet(), Path(TMP.name) / name
    drawn = look.render(p.metal, [], p.camera, out, 'white', views=('photo',), size=SIZE, room='studio', lens=through)['photo']
    im = np.roll(np.asarray(Image.open(drawn).convert('RGBA'), float), 1, 1)
    im[..., :3] += np.random.default_rng(0).normal(0, 2, im.shape[:2])[..., None]
    alpha = Image.fromarray(im[..., 3].astype(np.uint8))
    jpeg = io.BytesIO()
    look.on_white(Image.fromarray(im.clip(0, 255).astype(np.uint8))).save(jpeg, 'JPEG', quality=88)
    shot = Image.open(jpeg).convert('RGB')
    shot.putalpha(alpha)
    shot.save(out / 'shot.png')
    return out / 'shot.png'


def refused(word: str, f, *a, **k) -> None:
    try:
        got = f(*a, **k)
    except lens.NoLens as e:
        assert word in str(e), e
    else:
        raise AssertionError(f'{word!r} was expected, not {got}')


def test_blur_is_none_in_focus_and_grows_both_ways():
    one = lens.Lens(400.0, 5.0)
    near, middle, far = (one.blur_px(z, 4000.0) for z in (380.0, 400.0, 420.0))
    assert middle == 0 and near > far > 0 and np.isclose(far, 4000 * 5 * 20 / (400 * 420)), (near, middle, far)


@cache
def sharp() -> Path:
    """The bench's own picture, in another light than `photo`."""
    p = bracelet()
    return look.render(p.metal, [], p.camera, f'{TMP.name}/tent', 'white', views=('photo',), size=SIZE, room='tent')['photo']


def found(shot) -> lens.Fit:
    p = bracelet()
    return lens.fit(shot, sharp(), p.camera, [p.metal])


def test_the_fit_finds_a_known_lens():
    """In focus at the front, a quarter and half way back."""
    for share, blur in ((0.0, 9.0), (0.25, 6.0), (0.5, 7.0)):
        true = lens_at(share, blur)
        got = found(photo(true, f'known_{share}'))
        print('  true', true, '\n  ', got)
        assert abs(got.lens.aperture_mm / true.aperture_mm - 1) < APERTURE_TOLERANCE, (got, true)
        assert abs(got.lens.focus_mm - true.focus_mm) < FOCUS_TOLERANCE * np.ptp(depths()), (got, true)


def test_a_sharp_photo_is_refused():
    refused('sharp at every depth', found, photo(None, 'sharp'))
    refused('sharp at every depth', look.fit_lens, photo(None, 'sharp'), bracelet(), f'{TMP.name}/fit_sharp')


def test_a_photo_that_is_soft_all_over_is_refused():
    """A shaken or enlarged photo has no lens to match: its softness does not grow with depth."""
    from PIL import ImageFilter
    soft = Image.open(photo(None, 'sharp')).filter(ImageFilter.GaussianBlur(2.5))
    refused('does not grow with depth', found, soft)


def test_relief_that_the_build_lacks_is_not_taken_for_a_lens():
    """Read on analysis/judge_card's filigree ring, its photo given a lens of 1.88 mm: on the true file, and on a copy melted
    0.08 mm, which would have been drawn through twice that opening."""
    z = np.array([134.4, 136.7, 139.0, 141.3, 143.6, 145.9, 148.2, 150.4, 152.7, 155.0])
    true = np.array([1.63, 3.27, 4.20, 5.75, 5.63, 6.66, 8.03, 10.29, 10.35, 12.23])
    melted = np.array([1.61, 3.25, 4.19, 5.72, 4.76, 7.15, 8.03, 13.79, 14.14, 22.92])
    got = lens._fit_lens(z, true, RING_FOCAL, 1121)
    assert abs(got.lens.aperture_mm / 1.88 - 1) < APERTURE_TOLERANCE, got
    refused('do not agree on one lens', lens._fit_lens, z, melted, RING_FOCAL, 1121)


def test_a_piece_without_depth_is_refused():
    p = bracelet()
    flat = Piece(trimesh.creation.box((40, 30, 1)), [], p.order, camera.facing((SIZE, SIZE), .1, (SIZE / 2, SIZE / 2)), [])
    refused('depth', look.fit_lens, photo(None, 'sharp'), flat, f'{TMP.name}/fit_flat')


def test_another_photo_than_the_cameras_is_named():
    try:
        look.fit_lens(Image.open(photo(None, 'sharp')).resize((300, 300)), bracelet(), f'{TMP.name}/fit_other')
        raise AssertionError('a photo of another size was read')
    except ValueError as e:
        assert '300x300' in str(e), e


def test_only_the_photo_view_gets_the_lens():
    """Without the lens the pack is what it was; with it the free views (B) and the matt pictures (C) stay as sharp."""
    shot = photo(lens_at(0.0, 9.0), 'known_0.0')
    said = io.StringIO()
    plain = judging.pack(shot, bracelet(), f'{TMP.name}/plain', size=300)
    with contextlib.redirect_stderr(said):
        fitted = judging.pack(shot, bracelet(), f'{TMP.name}/fitted', size=300, fit_lens=True)
    assert plain.replace('/plain/', '/fitted/') == fitted, 'the reader is given the same words'
    assert 'mm' in said.getvalue() and json.loads(Path(f'{TMP.name}/fitted/lens.json').read_text())['aperture_mm'] > 0
    assert not Path(f'{TMP.name}/plain/lens.json').exists()

    def same(picture: str) -> bool:
        a, b = (np.asarray(Image.open(f'{TMP.name}/{d}/{picture}.jpg'), int) for d in ('plain', 'fitted'))
        return a.shape == b.shape and np.abs(a - b).max() <= 2
    assert same('B') and same('C') and not same('A')


def test_a_melted_copy_still_differs():
    """Through the same lens the relief that is gone is missed in the near half of A; the sharp C misses it at the far side too."""
    def relief(p: Piece, name: str) -> tuple[float, float]:
        through = look.render(p.metal, [], p.camera, f'{TMP.name}/{name}', 'white', views=('photo',), size=SIZE, room='studio',
                              lens=lens_at(0.0, 9.0))['photo']
        matt = next(iter(look.matt(p, f'{TMP.name}/{name}', size=SIZE).values()))
        # the inside of the far plates and the front of the near ones, no outline in either
        near, far = (slice(570, 690), slice(420, 480)), (slice(220, 350), slice(420, 480))
        a, c = (np.asarray(look.on_white(im).convert('L'), float) for im in (through, matt))
        return tuple(np.abs(np.diff(im[place], axis=0)).mean() for im, place in ((a, near), (c, far)))
    true, melted = relief(bracelet(), 'true'), relief(bracelet(False), 'melted')
    print('  relief in A near, in C far:', np.round(true, 2), 'melted', np.round(melted, 2))
    assert all(t > 1.5 * m for t, m in zip(true, melted)), (true, melted)      # read: 8 and 1.8 times


def test_the_default_asks_blender_for_what_it_did():
    p, asked = bracelet(), []
    real = look.subprocess.run

    def listen(cmd, **k):
        asked.append(json.loads(Path(cmd[-1]).read_text()))
        return real(cmd, **k)
    look.subprocess.run = listen
    try:
        look.render(p.metal, [], p.camera, f'{TMP.name}/asked', views=('photo',), size=60, samples=1)
        look.render(p.metal, [], p.camera, f'{TMP.name}/asked', views=('photo',), size=60, samples=1, lens=lens.Lens(400, 4))
    finally:
        look.subprocess.run = real
    assert 'lens' not in asked[0] and asked[1]['lens'] == {'focus_mm': 400, 'aperture_mm': 4}, asked


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name, flush=True)
