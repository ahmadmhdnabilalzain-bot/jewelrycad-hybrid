"""PC-05: a build.py is read off ONE photo, so it refuses another instead of building from it without a word.

    PYTHONPATH=engine python -P engine/bench/test_own_photo.py
"""
import ast
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import piece, start  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def drawing(shape: str, size=(400, 400), ground=(255, 255, 255)) -> Image.Image:
    im = Image.new('RGB', size, ground)
    d = ImageDraw.Draw(im)
    if shape == 'ring':
        d.ellipse((60, 60, 340, 340), fill=(150, 110, 40))
        d.ellipse((110, 110, 290, 290), fill=ground)
    else:
        d.polygon([(200, 40), (370, 360), (30, 360)], fill=(150, 110, 40))
    return im


def refused(photo, mark, words='not the photo'):
    try:
        piece.own_photo(photo, mark)
    except ValueError as e:
        assert words in str(e), str(e)
    else:
        raise AssertionError(f'{photo}: taken')


def test_the_photo_and_its_copies_are_taken_and_another_is_not():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        drawing('ring').save(d / 'a.png')
        mark = piece.photo_mark(d / 'a.png')
        piece.own_photo(d / 'a.png', mark)
        drawing('ring').save(d / 'again.jpg', quality=70)                     # saved again
        piece.own_photo(d / 'again.jpg', mark)
        cut = drawing('ring').convert('RGBA')                                 # cut out: the ground is see-through
        cut.putalpha(Image.eval(cut.convert('L'), lambda v: 0 if v > 250 else 255))
        cut.save(d / 'cut.png')
        piece.own_photo(d / 'cut.png', mark)
        drawing('ring', ground=(225, 225, 228)).save(d / 'grey.png')          # a museum's grey ground
        piece.own_photo(d / 'grey.png', mark)
        piece.own_photo(None, mark)                                            # no photo given: nothing to mistake
        drawing('spike').save(d / 'other.png')
        refused(d / 'other.png', mark)
        drawing('ring').resize((300, 300)).save(d / 'small.png')              # every reading is in pixels
        refused(d / 'small.png', mark, '300 x 300')
        Image.new('RGB', (400, 400), 'white').save(d / 'blank.png')
        refused(d / 'blank.png', mark)


def test_a_started_build_refuses_another_photo():
    """bench.start, bench.pair and bench.ring_curves all write build.py through start._write_build."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        drawing('ring').save(folder / 'photo.png')
        drawing('spike').save(folder / 'other.png')
        start._write_build(folder, 'def build(photo):\n    return 1\n')
        space = {}
        exec(compile((folder / 'build.py').read_text(), 'build.py', 'exec'), space)
        assert space['build'](folder / 'photo.png') == 1
        try:
            space['build'](folder / 'other.png')
        except ValueError as e:
            assert 'not the photo' in str(e), str(e)
        else:
            raise AssertionError('built from another photo')
        assert start._write_build(folder, 'def build(photo):\n    return 2\n') == 'build.py'   # still nobody's work


# Hand builds whose build() does not read its photo, and whose photo is not at hand: no mark and no size to hold it to.
# Their pictures stay out of git and are in no release. Nobody may add to this list.
NO_MARK = {'rehearsal_r1', 'rehearsal_r4', 'sunflower'}


def deaf(build_py: Path) -> bool:
    """Does its build(photo) never look at `photo`?"""
    fn = next((n for n in ast.parse(build_py.read_text(encoding='utf-8')).body
               if isinstance(n, ast.FunctionDef) and n.name == 'build'), None)
    if fn is None:
        return False
    name = fn.args.args[0].arg
    return not any(isinstance(n, ast.Name) and n.id == name for s in fn.body for n in ast.walk(s))


def test_no_hand_build_ignores_the_photo_it_is_given():
    blind = sorted(f.parent.name for f in (ROOT / 'agent/pieces').glob('*/build.py') if deaf(f))
    assert set(blind) <= NO_MARK, sorted(set(blind) - NO_MARK)


def test_a_mark_of_the_size_alone_still_refuses_another_size():
    with tempfile.TemporaryDirectory() as tmp:
        drawing('ring').save(Path(tmp) / 'a.png')
        piece.own_photo(Path(tmp) / 'a.png', '400x400')
        refused(Path(tmp) / 'a.png', '401x400', '401 x 400')


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
