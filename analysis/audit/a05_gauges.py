"""Wire/plate gauges. Claims: filigree infill 0.22-0.30 (011, TAKIM 6, EE, 122, 1.stl);
hierarchy 0.30/0.65/1.70 (KOCANLI); pave plate 0.40 and pins 0.60 (50/51); 91 hollow link wall 0.25.
Own method: planar sections (trimesh.section) -> shapely polygons;
  wire Ø = 2 x maximum inscribed circle radius of each small section polygon (for an
  oblique cut of a round wire the inscribed circle still equals the true Ø);
  plate thickness = vertical chord lengths through section polygons of planes x=const.
Big files are cropped to a box before slicing (memory)."""
import sys, json, numpy as np, shapely, trimesh
from shapely.geometry import LineString
from alib import DS, OR, EX, read_tris, tmesh

FILES = {"011": DS + "011.stl", "KOCANLI": DS + "1 KOCANLı.stl", "TAKIM6R": DS + "TAKIM 6 R.stl",
         "TAKIM6": DS + "TAKIM 6.stl", "122": EX + "turkish-earring-exclusive-for-the-first-time20240408-147488-8gx3al/alareefi3d/turkish-earring-exclusive-for-the-first-time/122.stl",
         "1.stl": OR + "1.stl", "5(7)": DS + "5 (7).stl", "EE1": DS + "EE1.stl", "50": DS + "50.stl", "51": DS + "51.stl", "91": DS + "91.stl"}


def load(name, crop_frac=None):
    t = read_tris(FILES[name])
    if crop_frac:
        V = t.reshape(-1, 3); lo, hi = V.min(0), V.max(0)
        c = t.mean(1); a = lo + (hi - lo) * crop_frac[0]; b = lo + (hi - lo) * crop_frac[1]
        t = t[np.all((c > a) & (c < b), 1)]
    return tmesh(t)


def polys(m, axis, n=12):
    lo, hi = m.bounds[0][axis], m.bounds[1][axis]
    out = []
    for z in np.linspace(lo, hi, n + 2)[1:-1]:
        nrm = np.zeros(3); nrm[axis] = 1; org = np.zeros(3); org[axis] = z
        s = m.section(plane_origin=org, plane_normal=nrm)
        if s is None: continue
        p2, T = s.to_planar()
        out += [(p, T) for p in p2.polygons_full]
    return out


def wire_hist(m, amax=1.5):
    d = []
    for ax in range(3):
        for p, _ in polys(m, ax):
            if p.area < amax and p.is_valid:
                mic = shapely.maximum_inscribed_circle(p, 0.002)
                d.append(2 * mic.length)
    d = np.array(d)
    h, e = np.histogram(d, bins=np.arange(0.1, 2.0, 0.05))
    top = np.argsort(h)[::-1][:4]
    return d, [(round(e[i], 2), round(e[i + 1], 2), int(h[i])) for i in top]


name = sys.argv[1]
mode = sys.argv[2] if len(sys.argv) > 2 else "wire"
crop = None
if len(sys.argv) > 3: crop = (np.array(json.loads(sys.argv[3])), np.array(json.loads(sys.argv[4])))
m = load(name, crop)
print(f"{name}: {len(m.faces)} faces (crop {crop})")
if mode == "wire":
    d, modes = wire_hist(m)
    print(f"  n={len(d)} polys; p10/p25/p50/p75/p90 = {np.percentile(d,[10,25,50,75,90]).round(3)}")
    print(f"  top 0.05-bins (lo, hi, count): {modes}")
elif mode == "pave":
    # plate: vertical chords on planes x=const
    ch = []
    for p, T in polys(m, 0, 20):
        x0, y0, x1, y1 = p.bounds
        for x in np.linspace(x0, x1, 60)[1:-1]:
            g = p.intersection(LineString([(x, y0 - 1), (x, y1 + 1)]))
            for seg in getattr(g, "geoms", [g]):
                if seg.length > 0: ch.append(seg.length)
    ch = np.array(ch); h, e = np.histogram(ch, bins=np.arange(0.2, 1.5, 0.02))
    i = np.argmax(h); print(f"  plate: modal vertical chord {e[i]:.2f}-{e[i+1]:.2f} (n={h[i]} of {len(ch)}); p25/p50 {np.percentile(ch,[25,50]).round(3)}")
    # pins: horizontal sections, small near-round polygons
    pd = []
    for p, _ in polys(m, 2, 30):
        if 0.05 < p.area < 0.6:
            circ = 4 * np.pi * p.area / p.length ** 2
            if circ > 0.85: pd.append(2 * np.sqrt(p.area / np.pi))
    pd = np.array(pd); h, e = np.histogram(pd, bins=np.arange(0.2, 1.0, 0.02)); i = np.argmax(h)
    print(f"  pins: n={len(pd)} round sections; modal Ø {e[i]:.2f}-{e[i+1]:.2f}; p25/p50/p75 {np.percentile(pd,[25,50,75]).round(3)}")
