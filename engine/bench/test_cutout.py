"""uv run python engine/bench/test_cutout.py

Painted photos of a gold ring: on a dark background, on light grey with a gradient and a soft shadow, and on backgrounds
that must be refused.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation, binary_erosion, gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import camera, cutout

W, H = 900, 700
GOLD = np.array([.80, .62, .25])
RNG = np.random.default_rng(3)


def ring() -> np.ndarray:
    """Coverage of a band seen at an angle, with a round head: the finger hole and the gap under the head are open."""
    im = Image.new('L', (4 * W, 4 * H))
    d = ImageDraw.Draw(im)
    d.ellipse((4 * 250, 4 * 200, 4 * 650, 4 * 560), fill=255)
    d.ellipse((4 * 390, 4 * 120, 4 * 510, 4 * 240), fill=255)
    d.ellipse((4 * 300, 4 * 255, 4 * 600, 4 * 505), fill=0)
    return np.asarray(im.resize((W, H), Image.LANCZOS)) / 255


def paint(back: np.ndarray, cover: np.ndarray, grain: float = .008) -> Image.Image:
    yy, xx = np.mgrid[0:H, 0:W]
    light = .75 + .35 * np.sin(xx / 47) * np.cos(yy / 61)          # shading and reflections on the metal
    metal = np.clip(GOLD * light[..., None], 0, 1)
    rgb = back * (1 - cover[..., None]) + metal * cover[..., None]
    rgb = gaussian_filter(rgb, (.8, .8, 0)) + RNG.normal(0, grain, rgb.shape)
    return Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))


def check(res: cutout.Cut, truth: np.ndarray, name: str) -> None:
    true = truth > .5
    iou = (res.mask & true).sum() / (res.mask | true).sum()
    assert iou > .97, (name, iou, res.info)
    assert not (res.mask & ~binary_dilation(true, iterations=3)).any(), (name, 'spill', res.info)
    assert not (binary_erosion(true, iterations=3) & ~res.mask).any(), (name, 'bitten', res.info)
    assert not res.mask[380, 450], (name, 'finger hole closed')
    assert res.info['openings'] == 1 and res.info['pieces'] == 1, (name, res.info)
    assert np.array_equal(camera.photo_mask(res.image), res.mask) or \
        (camera.photo_mask(res.image) != res.mask).mean() < .002, name
    print(f'{name}: overlap {iou:.4f}')


yy, xx = np.mgrid[0:H, 0:W]
ring_cover = ring()

dark = np.zeros((H, W, 3)) + .06
dark_photo = paint(dark, ring_cover)
check(cutout.cut(dark_photo), ring_cover, 'dark')

check(cutout.cut(paint(np.zeros((H, W, 3)), ring_cover, grain=0)), ring_cover, 'pure black')

# light grey, darker to one corner, and a soft shadow thrown down and to the right, also seen through the hole
grey = .86 - .18 * (xx / W) - .08 * (yy / H)
shadow = gaussian_filter(np.roll(ring_cover, (35, 30), (0, 1)), 12)
grey_photo = paint(np.repeat((grey * (1 - .35 * shadow))[..., None], 3, 2), ring_cover)
check(cutout.cut(grey_photo), ring_cover, 'light grey with shadow')

# a hard shadow: the sharp edge stops the soft-shadow rule, the piece's colour does not
hard = gaussian_filter(np.roll(ring_cover, (35, 30), (0, 1)), 1)
hard_photo = paint(np.repeat((grey * (1 - .55 * hard))[..., None], 3, 2), ring_cover)
assert cutout.cut(hard_photo).mask.sum() > 1.2 * (ring_cover > .5).sum(), 'the hard shadow needs --coloured'
check(cutout.cut(hard_photo, coloured=True), ring_cover, 'hard shadow, coloured')

white = paint(np.zeros((H, W, 3)) + .98, ring_cover)
check(cutout.cut(white), ring_cover, 'white')


def refused(photo, name: str) -> None:
    try:
        res = cutout.cut(photo)
    except cutout.NotPlain as e:
        print(f'{name}: refused ({str(e)[:60]}...)')
        return
    raise AssertionError((name, 'not refused', res.info))


blotches = gaussian_filter(RNG.random((H, W, 3)), (9, 9, 0))
blotches = (blotches - blotches.min()) / np.ptp(blotches)
refused(paint(blotches, ring_cover), 'busy')
two = np.where((yy < 350)[..., None], .15, .75) * np.ones(3)
refused(paint(two, ring_cover), 'table edge')
refused(paint(dark, ring_cover, grain=.08), 'heavy grain')
refused(paint(dark, 0 * ring_cover), 'empty')
try:                                                        # the soft shadow kept on purpose: an outline with no edge
    cutout.cut(grey_photo, shadow=False)
except cutout.NotPlain as e:
    print(f'shadow left in: refused ({str(e)[:60]}...)')
else:
    raise AssertionError('a shadow passed for metal')
spot = .25 + .4 * np.exp(-(((xx - 450) / 420) ** 2 + ((yy - 340) / 330) ** 2))       # a spot of light behind the piece
check(cutout.cut(paint(np.repeat(spot[..., None], 3, 2), ring_cover)), ring_cover, 'spot of light')

try:
    cutout.cut(cutout.cut(dark_photo).image)
except ValueError as e:
    assert 'alpha' in str(e)
else:
    raise AssertionError('a cut-out photo was cut again')

# a soft shadow drags the fitted ground down, and the unshadowed ground beside it is then BRIGHTER than the fit: a soft
# patch of the ground's own colour is ground, whichever way its light goes
grey = np.zeros((H, W, 3)) + .72
for cx, cy, more in ((720, 520, .07), (700, 250, .07), (190, 500, -.20)):
    grey += more * np.exp(-(((xx - cx) / 55) ** 4 + ((yy - cy) / 40) ** 4))[..., None]
check(cutout.cut(paint(grey, ring_cover)), ring_cover, 'soft patches')

# a spot of light too strong to be told from pale metal is refused, not taken into the piece
spot = np.zeros((H, W, 3)) + .72
spot += .2 * np.exp(-(((xx - 690) / 90) ** 4 + ((yy - 480) / 70) ** 4))[..., None]
try:
    cutout.cut(paint(spot, ring_cover))
    raise AssertionError('a spot of light was taken for the piece')
except cutout.NotPlain as e:
    assert 'own colour' in str(e), e

# the same on a real photo (Met 451447, CC0; its own file, since the piece's sheet is drawn anew with every signing): the
# bright ground beside its lower right boss
photo = Image.open(Path(__file__).with_name('test_cutout_armlet.jpg'))
res = cutout.cut(photo.resize((1586, 1270), Image.LANCZOS))
patch, boss = res.mask[915:1030, 1060:1165], res.mask[940:1000, 940:1000]
assert boss.all() and patch.mean() < .02, ('armlet', float(boss.mean()), float(patch.mean()))
print('armlet: patch', round(float(patch.mean()), 3))

with tempfile.TemporaryDirectory() as tmp:
    src, out = Path(tmp) / 'p.png', Path(tmp) / 'c.png'
    dark_photo.save(src)
    assert cutout.main([str(src), str(out)]) == 0
    assert camera.photo_mask(out).any() and Image.open(Path(tmp) / 'c_overlay.png').width > W
    paint(blotches, ring_cover).save(src)
    assert cutout.main([str(src), str(out)]) == 1
print('ok')
