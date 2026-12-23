"""One area of a piece, seen flat along an axis: openings, open share, beads, per cm2 of its convex footprint.

    uv run python analysis/standard/measure_regions.py OUR_STLS DESIGNER_STLS OUT      # the numbers in regions.md

OUR_STLS holds rg230.stl, rg193.stl and neck10010.stl as their build.py makes them; OUT gets a picture of each area.
Boxes are pixels of a 420 px view of the whole piece along +z (half width = 0.51 x its largest extent)."""
import sys
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image
from scipy import ndimage
from skimage.draw import polygon
from skimage.morphology import convex_hull_image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import finish_metrics as FM

R, D, OUT = map(Path, sys.argv[1:4])
PX = .02                                                     # mm
AX = {'z': (2, 0, 1)}                                         # looking along, across, up
# name: file, axis, box in the 420 px tile of views6 (x0, x1, y0, y1) or circle (cx, cy, r), depth behind the front, mm
AREAS = {
    'rg230 spray': (R / 'rg230.stl', 'z', (90, 295, 140, 278), 4), '1 (230) spray': (D / '1 (230).stl', 'z', (105, 330, 135, 282), 4),
    'rg193 head': (R / 'rg193.stl', 'z', (125, 295, 103, 316), 4), '1 (193) head': (D / '1 (193).stl', 'z', (123, 296, 105, 314), 4),
    'neck10010 star': (R / 'neck10010.stl', 'z', (206, 101, 68), 9), '12#10010P star': (D / '12#10010P.stl', 'z', (206, 83, 68), 9),
}
for name, (path, ax, box, deep) in AREAS.items():
    m = trimesh.load(path); m.apply_translation(-m.bounds.mean(0)); w, u, v = AX[ax]
    half = max(m.extents) / 2 * 1.02
    def mm(px, py, half=half):
        return (px / 419 - .5) * 2 * half, (.5 - py / 419) * 2 * half

    c = m.triangles_center
    if len(box) == 3:
        cx, cy = mm(*box[:2]); r = box[2] / 419 * 2 * half
        keep = np.hypot(c[:, u] - cx, c[:, v] - cy) < r
    else:
        (x0, y1), (x1, y0) = mm(box[0], box[2]), mm(box[1], box[3])
        keep = (c[:, u] > x0) & (c[:, u] < x1) & (c[:, v] > y0) & (c[:, v] < y1)
    keep &= c[:, w] > c[keep, w].max() - deep
    tri = m.triangles[keep][:, :, [u, v]]
    lo = tri.reshape(-1, 2).min(0) - 10 * PX; q = (tri - lo) / PX
    img = np.zeros((int(q[..., 1].max()) + 10, int(q[..., 0].max()) + 10), bool)
    for t in q:
        rr, cc = polygon(t[:, 1], t[:, 0], img.shape); img[rr, cc] = True
        img[t[:, 1].astype(int), t[:, 0].astype(int)] = True
    hull = convex_hull_image(img); cm2 = hull.sum() * PX ** 2 / 100
    lab, n = ndimage.label(~img); edge = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    areas = [a for i, a in enumerate(np.bincount(lab.ravel())[1:] * PX ** 2, 1) if i not in edge and a >= .05]
    sub = m.submesh([np.flatnonzero(keep)], append=True)
    caps = FM.caps(sub)
    Image.fromarray(np.where(img, 90, np.where(hull, 210, 255)).astype(np.uint8)[::-1]).save(OUT / f'area-{name}.png')
    print(f'{name:16s} footprint {cm2:5.2f} cm2 | openings {len(areas):3d} ({len(areas)/cm2:5.1f}/cm2) median {np.median(areas) if areas else 0:4.2f} mm2'
          f' | open {sum(areas)/(hull.sum()*PX**2):.2f} of it | beads {caps["count"]:3d} ({caps["count"]/cm2:5.1f}/cm2) cv {caps["size_cv"]}', flush=True)
