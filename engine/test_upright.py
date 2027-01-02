"""A photo turned by its EXIF tag is upright on every way in (RJ-09).

The test photo is stored 200x100 and tagged "rotate 90 degrees clockwise to show" (orientation 6): a red mark in the
stored top-left corner belongs in the top-right corner of the upright 100x200 picture.
"""
from __future__ import annotations

import base64
import io
import re
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

import detail_reading
import judge as J
import preprocess
import understand as U
from bench import camera, chase, look, trace

ENGINE = Path(__file__).resolve().parent
UPRIGHT = (100, 200)
READS_THE_TAG = ('flat_camera.py',)     # reads the lens from the EXIF; the diagonal does not change when turned


def _tagged(folder: Path, name: str = 'photo.jpg', mode: str = 'RGB') -> Path:
    im = Image.new(mode, (200, 100), 'white')
    ImageDraw.Draw(im).rectangle((0, 0, 29, 29), fill='red')
    exif = Image.Exif()
    exif[274] = 6
    im.save(folder / name, exif=exif)
    return folder / name


def _is_red_top_right(im) -> bool:
    r, g, b = im.convert('RGB').getpixel((im.width - 10, 10))
    return r > 200 and g < 60 and b < 60


class _Sees:
    """A reader that keeps the picture it was given."""

    def read(self, image, key=None):
        self.image = image
        return None

    def read_detail(self, image, key=None):
        self.image = image
        return None


def test_every_way_in_sees_it_upright():
    with tempfile.TemporaryDirectory() as tmp:
        photo = _tagged(Path(tmp))
        raw = Image.open(photo)
        opened = preprocess.open_photo(photo)
        assert opened.size == UPRIGHT and _is_red_top_right(opened)
        assert preprocess.open_photo(opened).size == UPRIGHT, 'turned twice'
        assert preprocess.load(photo)[0].shape[:2] == UPRIGHT[::-1]
        for encode in (U._png_b64, J._png_b64):                    # the reader's and the design judge's request
            sent = Image.open(io.BytesIO(base64.standard_b64decode(encode(raw))))
            assert sent.size == UPRIGHT and _is_red_top_right(sent), encode.__module__
        assert J.load_rgb(photo)[0].shape[:2] == UPRIGHT[::-1]
        assert trace._photo(photo).size == UPRIGHT
        assert chase.overlay(photo, []).size == UPRIGHT
        assert chase.gold_mask(photo).shape == UPRIGHT[::-1]
        assert look.on_white(photo).size == UPRIGHT
        reader = _Sees()
        U.understand(photo, provider=reader)
        assert reader.image.size == UPRIGHT
        detail_reading._ask(reader, photo, None)
        assert reader.image.size == UPRIGHT
        cut = _tagged(Path(tmp), 'cut.png', 'RGBA')
        assert camera.photo_mask(cut).shape == UPRIGHT[::-1]


def test_a_sheet_script_shows_it_upright():
    sys.path.insert(0, str(ENGINE.parent / 'tools'))
    import multipart_bench
    with tempfile.TemporaryDirectory() as tmp:
        assert multipart_bench._thumb(_tagged(Path(tmp)), Path(tmp) / 'thumb.jpg') == UPRIGHT


def test_no_module_opens_a_photo_unturned():
    """The next tool that reads a photo opens it through preprocess.open_photo too."""
    raw = re.compile(r'Image\.open\([^)]*(\bphoto(?!\.png)|\bimage_path\b|\(v\))')
    found = [f'{f.relative_to(ENGINE.parent)}:{n}' for folder in (ENGINE, ENGINE.parent / 'tools')
             for f in sorted(folder.rglob('*.py')) if '.venv' not in f.parts
             and not f.name.startswith('test_') and f.name not in ('preprocess.py', *READS_THE_TAG)
             for n, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1)
             if raw.search(line) and 'exif_transpose' not in line]
    assert not found, found


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('ok', name)
