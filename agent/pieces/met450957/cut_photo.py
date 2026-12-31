"""The museum's main view with its cloth cut away, for the sign-off's hole check, which reads only a plain background.

    python agent/pieces/met450957/cut_photo.py sf48-154-10b.jpg cut.png       # from the repository's root

Told from the photo's colours alone, never from the build: gold is warm (red well over blue), also in its shadows; the
black and violet cloth is not. The frame stays the photo's, so the camera holds. Openings show the cloth and turn clear.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

WARM = 26               # red minus blue, of 255: cloth stays under 15, the darkest gold in the lace is 35 and more
SPECK_PX = 12           # a smaller spot in the gold is a glint or grain, not an opening


def cut(photo: Path) -> Image.Image:
    im = Image.open(photo).convert('RGB')
    a = np.asarray(im, float)
    soft = ndimage.gaussian_filter(a, (.8, .8, 0))
    gold = (soft[..., 0] - soft[..., 2] > WARM) | (soft.min(2) > 200)       # a blown highlight is white, and is metal
    parts, _ = ndimage.label(gold)
    gold = parts == np.bincount(parts.ravel())[1:].argmax() + 1
    clear, n = ndimage.label(~gold)
    size = np.bincount(clear.ravel())
    gold |= (size < SPECK_PX)[clear] & (clear > 0)
    return Image.fromarray(np.dstack([np.asarray(im), 255 * gold.astype(np.uint8)]))


if __name__ == '__main__':
    cut(Path(sys.argv[1])).save(sys.argv[2])
