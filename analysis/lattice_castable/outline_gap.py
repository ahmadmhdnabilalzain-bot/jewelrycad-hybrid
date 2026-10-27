"""Where a regenerated piece's outline misses the photo's (#279): the photo mask and the piece's silhouette at the
refined pose (judge.silhouette_refine, the regen's own measure), overlaid at a finer raster.

    uv run python analysis/lattice_castable/outline_gap.py <photo> <out.png> <stl> [<stl> ...]

Each STL is in the bore frame (regen's output), or an AI `_repaired.stl` (put in the bore frame here, as regen does).
Per mesh: grey both, red photo only (the piece is short there), blue piece only (it overshoots). The IoU printed is
the judge's 64 px one at the refined pose; the overlay is drawn at 256 px.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools'), str(ROOT / 'analysis' / 'complex'),
                str(ROOT / 'analysis' / 'lattice_castable')]
import judge as J  # noqa: E402

RES = 256


def photo_mask(photo):
    rgb, alpha = J.load_rgb(str(photo))
    ref = Image.fromarray((rgb * 255).astype(np.uint8))
    s = 1024 / max(ref.size)
    small = ref.resize((round(ref.width * s), round(ref.height * s)), Image.LANCZOS)
    a2 = None if alpha is None else np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).resize(small.size)) / 255
    return J.object_mask(np.asarray(small) / 255.0, a2)


def points(path):
    m = trimesh.load(path, force='mesh')
    if path.name.endswith('_repaired.stl'):
        import envelope as E
        T, _ = E.bore_frame(m)
        m.apply_transform(T)
    pts, _ = J.sample_surface(m, int(9 * 384 * 384), 0)
    return pts, pts[:: max(1, len(pts) // 60000)]  # all (the overlay), the judge's subsample (the IoU)


def main(photo, out, *stls):
    mask = photo_mask(photo)
    t = J._mask_desc(mask, RES)
    tiles = []
    for s in map(Path, stls):
        full, pts = points(s)
        r = J.silhouette_refine(pts, mask)
        d = J._sil_desc(full, r['azim'], r['elev'], r['roll'], RES)
        im = np.full((RES, RES, 3), 255, np.uint8)
        im[d & t] = (170, 170, 170)
        im[t & ~d] = (220, 40, 40)
        im[d & ~t] = (40, 80, 220)
        tile = Image.fromarray(im).resize((2 * RES, 2 * RES), Image.NEAREST)
        ImageDraw.Draw(tile).text((4, 4), f"{s.name}  IoU {r['iou']}  pose {r['azim']}/{r['elev']}/{r['roll']}  "
                                          f"red {int((t & ~d).sum())} blue {int((d & ~t).sum())}", fill='black')
        tiles.append(tile)
        print(s.name, r, 'photo-only', int((t & ~d).sum()), 'piece-only', int((d & ~t).sum()), flush=True)
    canvas = Image.new('RGB', (2 * RES * len(tiles), 2 * RES), 'white')
    for i, tile in enumerate(tiles):
        canvas.paste(tile, (2 * RES * i, 0))
    canvas.save(out)


if __name__ == '__main__':
    main(*sys.argv[1:])
