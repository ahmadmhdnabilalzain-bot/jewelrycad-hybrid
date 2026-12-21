"""Track K: build the engine's pieces for the comparison (production tessellation) and write them as STL.

    python analysis/track_k/build.py OUT_DIR [which ...]      which: ee strip91 link20 pave rigid cuff strips
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
from cad import bracelets as K  # noqa: E402
import seats  # noqa: E402


def save(m, path):
    seats.manifold_to_trimesh(m).export(path)
    return str(path)


def main(out, which):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rep = {}
    t = time.time()
    if "ee" in which:  # EE1/EE2: hinged braided bangle, medium oval, with the designer's runners
        b = K.bangle("M", kind="hinged", surface="braid")
        for n, _ in b.parts:
            save(b.cast(n), out / f"ee_{n}_cast.stl")
            save(b.part(n), out / f"ee_{n}.stl")
        rep["ee"] = {"dims": b.dims, "checks": b.checks(), "net_g": round(b.volume() * 15.5e-3, 2),
                     "gross_g": round(b.volume(True) * 15.5e-3, 2), "notes": b.notes, "bought": b.bought}
    if "strip91" in which:  # 91: the flat curb strip at its length
        b = K.flat_strip(197.6, surface="curb", ends="box")
        save(b.part("strip"), out / "strip91.stl")
        rep["strip91"] = {"dims": b.dims, "g": round(b.volume() * 15.5e-3, 2), "notes": b.notes}
    if "link20" in which:
        b = K.oval_link()
        save(b.part("link"), out / "link20.stl")
        rep["link20"] = {"dims": b.dims, "g": round(b.volume() * 15.5e-3, 2)}
    for kind, surf, size in (("rigid", "rope", "S"), ("cuff", "plain", "L"), ("rigid", "pave", "M")):
        key = f"{kind}_{surf}"
        if key in which or kind in which:
            b = K.bangle(size, kind=kind, surface=surf)
            save(b.parts[0][1], out / f"{key}.stl")
            rep[key] = {"dims": b.dims, "g": round(b.volume() * 15.5e-3, 2), "stones": len(b.stones)}
    if "strips" in which:
        for surf, ends in (("braid", "box"), ("pave", "lobster")):
            b = K.flat_strip(None, "M", surface=surf, ends=ends)
            save(b.part("strip"), out / f"strip_{surf}.stl")
            rep[f"strip_{surf}"] = {"dims": b.dims, "g": round(b.volume() * 15.5e-3, 2), "stones": len(b.stones)}
    rep["seconds"] = round(time.time() - t, 1)
    (out / "build.json").write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or ["ee", "strip91", "link20"])
