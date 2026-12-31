"""The photo with its ground cleared, both big pearls left whole.

    .venv/bin/python agent/pieces/rehearsal_r2/cut_photo.py photo.jpg photo_cut.png

bench.cutout reads the belly pearl and the drop pearl as ground: their grey is within 0.1 of the backdrop's. The sign-off
then wants two openings where the photo shows nacre. Only the opening between the chains is real; the other two are filled.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'engine'))

import preprocess  # noqa: E402
from bench import cutout, openings  # noqa: E402

BLUR_PX = 6             # the soft rim between nacre and what was taken for ground
REAL = 1                # openings the photo truly shows, the largest


def main(photo: str, out: str) -> None:
    source = preprocess.open_photo(photo)
    piece = np.asarray(cutout.cut(source).image.getchannel('A')) > 128
    whole = ndimage.binary_fill_holes(piece)
    for pearl in openings.openings(piece, 2000)[REAL:]:
        piece |= ndimage.binary_dilation(pearl['where'], iterations=BLUR_PX) & whole
    left = openings.openings(piece, 2000)
    if len(left) != REAL:
        raise ValueError(f'{photo}: {len(left)} openings left, not {REAL}')
    Image.fromarray(np.dstack([np.asarray(source.convert('RGB')), piece.astype(np.uint8) * 255])).save(out)
    print('opening left at', [tuple(round(c) for c in o['centre']) for o in left])


if __name__ == '__main__':
    main(*sys.argv[1:])
