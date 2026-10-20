"""Claims: ring IDs; shank bottom W x T (fashion 1.00 x 1.43 -> 0.9 under head; classic
1.7-2.1 x 2.0-3.4; openwork sizing segment 3.3-3.4 x 1.4-1.5); 'inside profile flat'.
Own method: bore from axial-projection raster; head = direction of max radius;
planar cut through the axis at the bottom (and at 150 deg) using my own slicer;
width = axial extent, thickness = radial extent at mid-width, dome = r_inner(20%-inset
edges) - r_inner(centre); positive dome = comfort fit (centre bulges toward finger)."""
import sys, numpy as np
from alib import DS, OR, EX, read_tris, ring_frame, cyl, slice_segments, densify

RINGS = {
    "154": (OR + "1 (154).stl", None), "158": (OR + "1 (158).stl", None), "168": (OR + "1 (168).stl", None),
    "173": (OR + "1 (173).stl", None), "180": (OR + "1 (180).stl", None), "188": (OR + "1 (188).stl", None),
    "190": (OR + "1 (190).stl", None), "193": (OR + "1 (193).stl", None), "230": (OR + "1 (230).stl", None),
    "FiveStone": (EX + "14k-gold-five-stone-bar-ring-ready-for-printable-3d20260905-1-2h8fcr/PhamHan/14k-gold-five-stone-bar-ring-ready-for-printable-3d-model-free-3d-print-mo/Five-Stone Bar Ring - Ready for printable - 3D Model.stl", None),
    "ADCAD-323": (EX + "emerald-cut-diamond-eternity-band-ring20260910-1-e3ttin/CADia/emerald-cut-diamond-eternity-band-ring/ADCAD-323.stl", None),
    "Ring021": (OR + "Ring021.stl", None), "Ring008A1": (OR + "Ring008A1.stl", None),
    "Rg112Nf": (OR + "Rg112Nf.stl", None), "R46/01": (EX + "R46/01.stl", None),
    "Stark175": (EX + "dog-necklet20230301-31845-fk9jao/enbo/dog-necklet/Ring_StarkHouse_175.stl", 10.0),
    "TAKIM6R": (DS + "TAKIM 6 R.stl", None), "drnGNf": (OR + "drnGNf.stl", None), "a1": (OR + "a1.stl", None),
    "dragon": (OR + "dragon.stl", None), "03": (OR + "03.stl", None),
    "mermaid": (EX + "goddess-of-the-sea/CreatorWorld/jcr-1009-goddess-of-the-sea-sterling-mermaid-ring/rar_out/STL....stl", None),
    "1.stl": (OR + "1.stl", None), "011": (DS + "011.stl", None), "5(7)": (DS + "5 (7).stl", None),
}
for _s in (185, 195, 205, 215):
    RINGS[f"Stark{_s}"] = (RINGS["Stark175"][0].replace("175", str(_s)), 10.0)


def cut(tris, ax, c, ang, r_in, rmax_extra=4.0):
    o = [i for i in range(3) if i != ax]
    d3 = np.zeros(3); d3[o[0]], d3[o[1]] = np.cos(ang), np.sin(ang)
    n3 = np.zeros(3); n3[o[0]], n3[o[1]] = -np.sin(ang), np.cos(ang)
    c3 = np.zeros(3); c3[o[0]], c3[o[1]] = c
    segs = slice_segments(tris, c3, n3)
    P = densify(segs, 0.01)
    a = P[:, ax]; r = (P - c3) @ d3
    k = (r > r_in - 0.3) & (r < r_in + rmax_extra)
    return a[k], r[k]


def profile(a, r):
    if len(a) < 10: return None
    lo, hi = a.min(), a.max(); W = hi - lo
    mid = np.abs(a - (lo + hi) / 2) < 0.1 * W
    T = r[mid].max() - r[mid].min()
    rin_c = r[mid].min()
    e1 = np.abs(a - (lo + 0.2 * W)) < 0.05 * W
    e2 = np.abs(a - (hi - 0.2 * W)) < 0.05 * W
    dome = (r[e1].min() + r[e2].min()) / 2 - rin_c
    return W, T, dome, rin_c


which = sys.argv[1:] or list(RINGS)
print(f"{'ring':10s} ax  ID     bottom W x T     dome(+=comfort)  W@150deg(avg)")
for name in which:
    path, sc = RINGS[name]
    t = read_tris(path).astype(np.float64)
    if sc: t *= sc
    band = None
    fr = ring_frame(t, res=0.02 if len(t) < 1e6 else 0.04)
    if fr is None:
        print(name, "no bore found"); continue
    ax, c, r_in = fr
    A, R, TH = cyl(t, ax, c)
    top = R > np.percentile(R, 99.5)
    head = np.arctan2(np.sin(TH[top]).mean(), np.cos(TH[top]).mean())
    bot = head + np.pi
    # circle fit to inner-surface minima over +-100 deg around the bottom (own LS fit)
    pts = []
    for dg in np.arange(-100, 101, 5):
        a_, r_ = cut(t, ax, c, bot + np.deg2rad(dg), r_in, 1.0)
        if len(r_):
            ang = bot + np.deg2rad(dg); rr = r_.min()
            pts.append((c[0] + rr*np.cos(ang), c[1] + rr*np.sin(ang)))
    P2 = np.array(pts); M = np.c_[2*P2, np.ones(len(P2))]
    sol = np.linalg.lstsq(M, (P2**2).sum(1), rcond=None)[0]
    c = sol[:2]; r_fit = np.sqrt(sol[2] + (c**2).sum())
    rms = np.sqrt(np.mean((np.hypot(*(P2 - c).T) - r_fit)**2))
    aa, rr = [], []
    for dg in (-6, -3, 0, 3, 6):
        a_, r_ = cut(t, ax, c, bot + np.deg2rad(dg), r_fit)
        aa.append(a_); rr.append(r_)
    p = profile(np.concatenate(aa), np.concatenate(rr))
    w150 = []
    for s in (+1, -1):
        a, r = cut(t, ax, c, bot + s * np.deg2rad(150), r_in, rmax_extra=1.3)
        if len(a): w150.append(a.max() - a.min())
    print(f"{name:10s} {ax}  {2*r_in:6.2f} fit {2*r_fit:6.2f} rms {rms:.3f}  {p[0]:5.2f} x {p[1]:4.2f}   {p[2]:+6.3f}          {np.mean(w150) if w150 else float('nan'):5.2f}", flush=True)
