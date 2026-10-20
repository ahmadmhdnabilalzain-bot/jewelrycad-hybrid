"""Wire-gauge census: the gauges a piece is built from, the same code for a designer STL and for ours.

castability.thickness_field gives the local section thickness at dense surface samples and
castability.medial_class tells wire/rod from plate and lump. The area-weighted histogram of the
wire-class thickness has one peak per gauge class the designer used (infill 0.25–0.30, outline
0.6–0.65, frame 1.2–1.7; CONVENTIONS §4). Peaks = local maxima of the smoothed histogram holding
≥ 5 % of the wire area.

usage: uv run python analysis/complex/gauges.py <out.json> <stl> [<stl> ...]
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'engine'))
import castability  # noqa: E402

BINS = np.arange(0.10, 2.505, 0.025)


def gauge_profile(bodies, region=None, max_points=1_500_000):
    """bodies: manifold3d bodies. region: optional predicate on sample points (only those count)."""
    F = castability.thickness_field(bodies, max_points=max_points)
    cls, _ = castability.medial_class(F['P'], F['C'], F['R'], F['T'], F['owner'])
    keep = np.ones(len(F['T']), bool) if region is None else np.asarray(region(F['P']), bool)
    out = {'samples': int(keep.sum())}
    for name, c in (('wire', 0), ('plate', 1), ('lump', 2)):
        m = keep & (cls == c)
        out[f'{name}_area_frac'] = round(float(F['A'][m].sum() / max(F['A'][keep].sum(), 1e-9)), 3)
    w = keep & (cls == 0)
    T, A = F['T'][w], F['A'][w]
    if len(T) == 0:
        return out
    h, _ = np.histogram(T, BINS, weights=A)
    hs = np.convolve(h, [0.25, 0.5, 0.25], mode='same')
    frac = hs / hs.sum()
    peaks = []
    for i in range(1, len(hs) - 1):
        if hs[i] >= hs[i - 1] and hs[i] > hs[i + 1]:
            lo, hi = max(0, i - 3), min(len(hs), i + 4)  # area within ±0.075 of the peak
            share = frac[lo:hi].sum()
            if share >= 0.05:
                peaks.append({'gauge': round(float((BINS[i] + BINS[i + 1]) / 2), 3), 'area_frac': round(float(share), 3)})
    out['wire_peaks'] = peaks
    q = np.cumsum(A[np.argsort(T)]) / A.sum()
    Ts = np.sort(T)
    out['wire_p10_p50_p90'] = [round(float(Ts[np.searchsorted(q, x)]), 3) for x in (0.1, 0.5, 0.9)]
    out['hist'] = {'bins': BINS.round(3).tolist(), 'area': h.round(4).tolist()}
    return out


def load_bodies(path):
    prep = castability.prepare(castability.read_triangles(path))
    return [b for b in prep['solid'].decompose() if b.volume() > 1e-3]


if __name__ == '__main__':
    out = {}
    for p in sys.argv[2:]:
        t = time.time()
        g = gauge_profile(load_bodies(p))
        g['seconds'] = round(time.time() - t, 1)
        out[Path(p).name] = g
        print(Path(p).name, json.dumps({k: v for k, v in g.items() if k != 'hist'}), flush=True)
        Path(sys.argv[1]).write_text(json.dumps(out))
