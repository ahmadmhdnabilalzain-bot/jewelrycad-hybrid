"""Judge sheet for the recorded vision judge: the customer's photo beside the Blender renders of the seated piece.

usage: uv run python analysis/complex_seats/judge_sheet.py <out dir> CB01 [...]  →  <out>/<id>/judge_sheet.jpg
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def sheet(job: Path, k: str, cell: int = 520):
    photo = Image.open(job / 'input' / f'{k}.png')
    bg = Image.new('RGBA', photo.size, 'white')
    bg.alpha_composite(photo.convert('RGBA'))
    photo = bg.convert('RGB')
    renders = sorted((job / 'renders').glob('render_*.png'))[:7]
    tiles = [photo] + [Image.open(r).convert('RGB') for r in renders]
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    out = Image.new('RGB', (cols * cell, rows * cell), 'white')
    d = ImageDraw.Draw(out)
    for i, t in enumerate(tiles):
        t.thumbnail((cell - 8, cell - 24))
        x, y = (i % cols) * cell, (i // cols) * cell
        out.paste(t, (x + 4, y + 20))
        d.text((x + 6, y + 4), 'REFERENCE PHOTO' if i == 0 else renders[i - 1].stem, fill=(0, 0, 0))
    out.save(job / 'judge_sheet.jpg', quality=88)


if __name__ == '__main__':
    for k in sys.argv[2:]:
        sheet(Path(sys.argv[1]) / k, k)
