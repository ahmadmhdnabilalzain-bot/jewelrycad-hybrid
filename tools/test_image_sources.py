"""No picture enters git without a word on where it came from: the repository is public.

Every image git tracks has one line in tools/image_sources.tsv: path, a tab, then `own render`, or `<source>; <licence>`.
`not checked yet` is only for pictures that were there when the list was made; that number may fall, never rise.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = 'tools/image_sources.tsv'
NOT_CHECKED = 'not checked yet'
NOT_CHECKED_AT_MOST = 754    # the pictures there when the list was made; lower it as sources are recorded, never raise it
SUFFIXES = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.tif', '.tiff', '.svg', '.ico', '.avif', '.heic'}
STARTS = (b'\x89PNG', b'\xff\xd8\xff', b'GIF8')          # an image under another name


def images(root: Path) -> list[str]:
    tracked = subprocess.run(['git', 'ls-files', '-z'], cwd=root, check=True, capture_output=True).stdout.decode()
    out = []
    for name in filter(None, tracked.split('\0')):
        path = root / name
        if path.suffix.lower() in SUFFIXES:
            out.append(name)
        elif path.is_file():
            with path.open('rb') as f:
                head = f.read(12)
            if head.startswith(STARTS) or (head[:4] == b'RIFF' and head[8:] == b'WEBP'):
                out.append(name)
    return out


def read_list(path: Path) -> dict[str, str]:
    lines = [line for line in path.read_text().splitlines() if line and not line.startswith('#')]
    listed = dict(line.partition('\t')[::2] for line in lines)
    if len(listed) != len(lines):
        raise ValueError(f'{path.name} names a path twice')
    return listed


def problems(root: Path, listed: dict[str, str], not_checked_at_most: int) -> list[str]:
    out = []
    for name in images(root):
        word = listed.get(name)
        if word is None:
            out.append(f'{name}: no line in {LIST}')
        elif word not in ('own render', NOT_CHECKED):
            source, _, licence = word.partition(';')
            if not (source.strip() and licence.strip()):
                out.append(f'{name}: say `own render` or `<source>; <licence>`, not {word!r}')
    count = sum(word == NOT_CHECKED for word in listed.values())
    if count > not_checked_at_most:
        out.append(f'{count} lines say not checked, at most {not_checked_at_most} may: a new picture needs its source')
    return out


# ---- the guard itself, on a repository made for it ----

def repo(files: dict) -> Path:
    root = Path(tempfile.mkdtemp())
    subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
    for name, data in files.items():
        (root / name).write_bytes(data)
    subprocess.run(['git', 'add', '-A'], cwd=root, check=True)
    return root


PNG = b'\x89PNG\r\n\x1a\n' + bytes(8)


def test_an_image_without_a_line_is_named():
    root = repo({'a.png': PNG, 'b.JPG': b'x', 'c.txt': b'x', 'hidden.dat': PNG})
    assert sorted(problems(root, {'a.png': 'own render'}, 0)) == [
        'b.JPG: no line in tools/image_sources.tsv', 'hidden.dat: no line in tools/image_sources.tsv']


def test_a_line_must_say_where_from_and_under_what():
    root = repo({'a.png': PNG})
    for bad in ('', 'found on the web', 'somebody;', '; CC0'):
        assert problems(root, {'a.png': bad}, 0), bad
    for good in ('own render', 'Met Museum 446732; CC0'):
        assert not problems(root, {'a.png': good}, 0), good


def test_no_new_picture_may_be_not_checked():
    root = repo({'a.png': PNG, 'b.png': PNG})
    listed = {'a.png': 'not checked yet', 'b.png': 'not checked yet'}
    assert not problems(root, listed, 2)
    assert 'not checked' in problems(root, listed, 1)[0]


# ---- this repository ----

def test_every_tracked_image_is_listed():
    found = problems(ROOT, read_list(ROOT / 'tools/image_sources.tsv'), NOT_CHECKED_AT_MOST)
    assert not found, '\n'.join(found)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
