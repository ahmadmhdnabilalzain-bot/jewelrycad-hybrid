"""The blind pack for one fresh reader: every picture under a neutral name, the skill page, and what to answer.

    .venv/bin/python analysis/impossible_details/pack.py <new empty folder outside the repository> [2]

2: the second round (pictures2, 24 planted and 24 unusual but real); without it the first.

The reader is given that folder and nothing else. Which number is which is printed to stdout, for the scorer alone.
"""
from __future__ import annotations

import random
import shutil
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PHOTOS = ('adcad323', 'glbr0031', 'gpd0006', 'love_bangle', 'mermaid', 'quatrefoil', 'r46', 'rg112', 'rg168', 'ring021',
          'scrollband')

ASK = """You are reading pictures a customer sent to a jewellery maker. Read skill.md first and follow it.
For every picture p01 ... p{n:02d}, in order, write one line:

    pNN | fine
    pNN | impossible | <part> | <what the picture shows> | <why it cannot be>
    pNN | ask | <part> | <the one question>

End every line with `| sure NN%`. One line for each fault. Report only what you can see in the picture. Do not open any other file or folder.
Write the lines to answers.txt in this folder.
"""


def main(to: str, round_: str = '1') -> None:
    out = Path(to).resolve()
    if ROOT in out.parents or out == ROOT or (out.exists() and any(out.iterdir())):
        raise SystemExit('a new or empty folder outside the repository')
    out.mkdir(parents=True, exist_ok=True)
    src = {p.stem: p for p in sorted((HERE / ('pictures2' if round_ == '2' else 'pictures')).iterdir())}
    if round_ != '2':
        src |= {n: ROOT / 'analysis' / 'variations' / 'img' / n / 'src.jpg' for n in PHOTOS}
    names = sorted(src)
    random.Random(127).shuffle(names)
    for i, name in enumerate(names, 1):
        im = Image.open(src[name]).convert('RGB')
        im.thumbnail((1024, 1024))
        im.save(out / f'p{i:02d}.jpg', quality=92)          # one format for all, so the file type tells nothing
        print(f'p{i:02d}\t{name}')
    shutil.copy(ROOT / 'agent' / 'skills' / 'impossible_details.md', out / 'skill.md')
    (out / 'READ_ME.txt').write_text(ASK.format(n=len(names)), encoding='utf-8')


if __name__ == '__main__':
    main(*sys.argv[1:3])
