"""bench.coarse_look without Blender: what the sheet shows, and that its answer cannot pass for a verdict.

    python test_bench_coarse_look.py     # from engine/
"""
import tempfile
from pathlib import Path

from bench import coarse_look, judging
from PIL import Image


def _build_picture(folder: Path, name: str) -> Path:
    picture = Image.new('RGBA', (200, 200), (0, 0, 0, 0))
    picture.paste((200, 160, 40, 255), (80, 80, 120, 120))
    picture.save(folder / f'{name}.png')
    return folder / f'{name}.png'


def test_an_uncut_photo_is_cropped_round_the_build():
    with tempfile.TemporaryDirectory() as t:
        glossy = Image.open(_build_picture(Path(t), 'glossy'))
        assert coarse_look._window(Image.new('RGB', (400, 400), 'green'), glossy) == (144, 144, 256, 256)


def test_a_cut_out_photo_keeps_all_of_its_piece():
    with tempfile.TemporaryDirectory() as t:
        glossy = Image.open(_build_picture(Path(t), 'glossy'))
        photo = Image.new('RGBA', (400, 400), (0, 0, 0, 0))
        photo.paste((200, 160, 40, 255), (20, 180, 380, 220))           # wider than the build: something is missing
        box = coarse_look._window(photo, glossy)
        assert box[0] <= 20 and box[2] >= 380, box


def test_the_sheet_holds_both_rows():
    with tempfile.TemporaryDirectory() as t:
        made = {name: _build_picture(Path(t), name) for name in ('glossy', *coarse_look.VIEWS)}
        sheet = coarse_look._sheet(Image.new('RGB', (400, 400), 'green'), made)
        assert sheet.width <= coarse_look.WIDTH and sheet.height > coarse_look.SIDE, sheet.size


def test_its_answer_is_no_verdict():
    try:
        judging.read('WRONG | head | a dome | a cone\nWORST: the head')
    except ValueError:
        return
    raise AssertionError('a coarse answer was read as a verdict')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
