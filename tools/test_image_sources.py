"""No picture enters git without a word on where it came from: the repository is public.

Every image git tracks has one line in tools/image_sources.tsv: path, a tab, then one of
  own render or plot
  designer piece rendered
  photo; <licence>; <file>:<line>    the tracked file and line that records the licence
  unrecorded                         a photo, or a sheet holding one, with no licence recorded in the repository
  not sure
`unrecorded` and `not sure` are only for pictures that were there when the list was made; their number may fall, never rise.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = 'tools/image_sources.tsv'
OURS = ('own render or plot', 'designer piece rendered')
OPEN = ('unrecorded', 'not sure')
UNRECORDED_AT_MOST = 241     # counted when each picture was looked at; lower it as licences are recorded, never raise it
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


def recorded(root: Path, word: str) -> bool:
    """`photo; <licence>; <file>:<line>`, where the file has that line."""
    match = re.fullmatch(r'photo; *[^; ][^;]*; *([^;]+):([1-9][0-9]*)', word)
    if not match:
        return False
    record = root / match[1].strip()
    return record.is_file() and int(match[2]) <= len(record.read_text().splitlines())


def problems(root: Path, listed: dict[str, str], unrecorded_at_most: int) -> list[str]:
    out = []
    for name in images(root):
        word = listed.get(name)
        if word is None:
            out.append(f'{name}: no line in {LIST}')
        elif word not in OURS + OPEN and not recorded(root, word):
            out.append(f'{name}: say one of {OURS + OPEN} or `photo; <licence>; <file>:<line>`, not {word!r}')
    count = sum(word in OPEN for word in listed.values())
    if count > unrecorded_at_most:
        out.append(f'{count} lines say unrecorded or not sure, at most {unrecorded_at_most} may: '
                   'a new picture needs its licence')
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
    assert sorted(problems(root, {'a.png': 'own render or plot'}, 0)) == [
        'b.JPG: no line in tools/image_sources.tsv', 'hidden.dat: no line in tools/image_sources.tsv']


def test_a_line_must_be_one_of_the_words():
    root = repo({'a.png': PNG, 'NOTES.md': b'first\nPublic domain\n'})
    subprocess.run(['git', 'rm', '-q', '--cached', 'NOTES.md'], cwd=root, check=True)     # a record need not be a picture
    for bad in ('', 'found on the web', 'own render', 'photo', 'photo; CC0', 'photo; ; NOTES.md:2',
                'photo; CC0; NOTES.md', 'photo; CC0; NOTES.md:3', 'photo; CC0; gone.md:1'):
        assert problems(root, {'a.png': bad}, 1), bad
    for good in ('own render or plot', 'designer piece rendered', 'unrecorded', 'not sure',
                 'photo; Public domain; NOTES.md:2'):
        assert not problems(root, {'a.png': good}, 1), good


def test_no_new_picture_may_be_unrecorded_or_not_sure():
    root = repo({'a.png': PNG, 'b.png': PNG})
    listed = {'a.png': 'unrecorded', 'b.png': 'not sure'}
    assert not problems(root, listed, 2)
    assert 'unrecorded' in problems(root, listed, 1)[0]


# ---- this repository ----

def test_every_tracked_image_is_listed():
    found = problems(ROOT, read_list(ROOT / 'tools/image_sources.tsv'), UNRECORDED_AT_MOST)
    assert not found, '\n'.join(found)


if __name__ == '__main__':
    for name, test in list(globals().items()):
        if name.startswith('test_'):
            test()
            print('ok', name)
