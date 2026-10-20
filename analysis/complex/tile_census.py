"""Seat-hole census from a radial height map, the same code for the designer STL and for ours.

Radial max-height map in the ring frame (pave_census_map.height_map). A seat hole is a compact pit:
the black top-hat (grey closing with a Ø0.7 disc, minus the map) is ≥ 0.4 deep, the component is
0.04–0.5 mm² and at most 0.8 long (slits between tiles are as narrow but long, so they drop out).
Hole Ø = equivalent circle; pitch = median distance to the 1st–2nd nearest hole."""
import math

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from pave_census_map import height_map


def _disc(r_px):
    y, x = np.mgrid[-r_px:r_px + 1, -r_px:r_px + 1]
    return x * x + y * y <= r_px * r_px


def hole_census(mesh, frame, s0, s1, w0, w1, px=0.02, close_d=0.7, depth=0.4, max_len=0.8):
    S, W, H = height_map(mesh, frame, s0, s1, w0, w1, px)
    Hn = np.nan_to_num(H, nan=-5.0)
    Hf = np.where(Hn < -4, ndi.maximum_filter(Hn, 3), Hn)
    floor = np.nanpercentile(H, 2)
    Hc = np.maximum(Hf, floor - 0.5)  # a through-hole reads as just below the lowest metal
    closed = ndi.grey_closing(Hc, footprint=_disc(int(round(close_d / 2 / px))))
    pit = (closed - Hc) >= depth
    lab, n = ndi.label(pit)
    holes = []
    for i, sl in enumerate(ndi.find_objects(lab)):
        blob = lab[sl] == i + 1
        a = blob.sum() * px * px
        if 0.04 <= a <= 0.5 and max(blob.shape) * px <= max_len:
            cy, cx = ndi.center_of_mass(blob)
            holes.append((S[0] + (sl[1].start + cx) * px, W[0] + (sl[0].start + cy) * px, 2 * math.sqrt(a / math.pi)))
    out = {'holes': len(holes)}
    if holes:
        d = np.array([h[2] for h in holes])
        out['hole_d_p10_p50_p90'] = np.percentile(d, [10, 50, 90]).round(3).tolist()
        X = np.array([[h[0], h[1]] for h in holes])
        if len(X) > 2:
            dd = cKDTree(X).query(X, 3)[0][:, 1:]
            out['nn_p10_p50_p90'] = np.percentile(dd[:, 0], [10, 50, 90]).round(3).tolist()
            out['pitch_p50'] = round(float(np.median(dd)), 3)
    out['_holes'] = holes
    out['_map'] = (S, W, H)
    return out
