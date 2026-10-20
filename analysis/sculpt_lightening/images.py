"""Before / after sheets: the solid figure and its lightest version from the photo side, the sides and the concealed
side (finger / back), so the hollowing can be checked as invisible from the photo side, plus a cross-section
(last column) through the middle of the piece that shows the scoop and the hollows.

    uv run python analysis/sculpt_lightening/images.py <solid.stl> <lightest.stl> <out.png> [title] [nx,ny,nz]
"""
import sys

import numpy as np
import trimesh
from PIL import Image, ImageDraw

sys.path.insert(0, __file__.rsplit("/", 3)[0] + "/engine")
import judge as J  # noqa: E402

VIEWS = [(0, 0), (90, 0), (180, 0), (-90, 0), (0, 89), (0, -89)]


def section(m, normal, origin, size=256, box=None):
    """Filled cross-section (metal dark) through `origin` across `normal`, framed by `box` (2D bounds)."""
    img = Image.new("RGB", (size, size), "white")
    sec = m.section(plane_origin=origin, plane_normal=normal)
    if sec is None:
        return img, box
    planar, _ = sec.to_2D()
    if box is None:
        lo, hi = planar.bounds
        c, h = (lo + hi) / 2, (hi - lo).max() / 2 * 1.08
        box = (c, h)
    c, h = box
    d = ImageDraw.Draw(img)
    for poly in planar.polygons_full:
        def px(xy):
            return [((x - c[0]) / h * 0.5 + 0.5) * size for x in [xy[0]]] + [(0.5 - (xy[1] - c[1]) / h * 0.5) * size]
        d.polygon([tuple(px(q)) for q in np.asarray(poly.exterior.coords)], fill=(120, 90, 30))
        for hole in poly.interiors:
            d.polygon([tuple(px(q)) for q in np.asarray(hole.coords)], fill=(255, 255, 255))
    return img, box


def sheet(paths, out, title="", normal=(1.0, 0, 0)):
    rows = []
    box, origin = None, None
    for p in paths:
        m = trimesh.load(p, force="mesh")
        pts, nrm = J.sample_surface(m, 250000, 0)
        ims = [Image.fromarray(J.render_points(pts, nrm, J.view_rotation(a, e), 256)[0]) for a, e in VIEWS]
        origin = m.bounds.mean(0) if origin is None else origin
        sec, box = section(m, np.asarray(normal, float), origin, box=box)
        rows.append(ims + [sec])
    W = Image.new("RGB", (256 * (len(VIEWS) + 1), 256 * len(rows) + 24), "white")
    ImageDraw.Draw(W).text((6, 6), title, fill=(0, 0, 0))
    for r, ims in enumerate(rows):
        for c, im in enumerate(ims):
            W.paste(im, (256 * c, 24 + 256 * r))
    W.save(out)


if __name__ == "__main__":
    nrm = [float(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else (1.0, 0, 0)
    sheet(sys.argv[1:3], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "", nrm)
