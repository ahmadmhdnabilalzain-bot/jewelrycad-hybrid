"""How far the set gold reaches inside each stone's widest outline, and the limit on it in a drawn set state (refusal).
Measured over the stored pieces: handover/night/lean.md."""
import numpy as np, trimesh
from scipy.spatial import cKDTree
import export
import seats
from cad import quality as Q

from . import held
LEAN_SHARE = 0.02   # of the smaller width (ours: two judges' 0.12 to 0.15 on a 7.5 mm cabochon; knowledge/decisions setting.set_lean)
CRUMB = 0.005       # a reach under this is a touch, not gold over the stone
NEAR = 0.15      # gold this near the stone counts; a petal high above it does not

def lean(mesh, stones):
    """per stone: how far the gold over the girdle reaches inside the stone's widest outline, every 5 degrees; for a stone
    put in from behind (extra['from_behind']) also how far the gold over its flat back does ("behind", the least)"""
    man = seats.trimesh_to_manifold(mesh); metal = seats.manifold_to_trimesh(man)
    centres = cKDTree(metal.triangles_center); out = []
    for k, s in enumerate(stones):
        se = Q._export_stone(s); b = Q.stone_body(s); L, W = se.dims
        M = Q._metal_near(metal, b.bounds[0] - 0.5, b.bounds[1] + 0.5, 0.02, centres)
        n = int(np.clip(b.area / Q.STONE["spacing_mm"] ** 2, 300, 60_000))
        P = np.asarray(trimesh.sample.sample_surface(b, n, seed=0)[0])
        T = M[Q.within(P, M, NEAR) | Q.inside_convex(b, M)] if len(M) else M
        x, y, d = Q.export_frame(se); rel = T - np.asarray(se.position, float)
        z0 = 0.0 if "cabochon" in se.shape else 0.5 * Q.GIRDLE * min(se.dims)
        u, v = rel @ x, rel @ y
        depth = Q.girdle_depth(b, se.position, x, y, u, v)

        keep = (rel @ d > z0 + Q.ON_EDGE_MM) & (depth > 0)
        bins = np.zeros(72)
        idx = (np.degrees(np.arctan2(v[keep] / W, u[keep] / L)) % 360 // 5).astype(int)
        np.maximum.at(bins, idx, depth[keep])
        on = bins[bins > CRUMB]
        there = bins > CRUMB
        start = int(np.argmin(there))                   # a claw or bead is one run of directions with gold over
        places, last = [], False
        for value, over in zip(np.roll(bins, -start), np.roll(there, -start)):
            if over:
                places[-1:] = [max(places[-1], float(value))] if last else places[-1:] + [float(value)]
            last = bool(over)
        out.append({"k": k, "setting": se.setting, "shape": se.shape, "w": float(min(se.dims)), "round": len(on) / 72,
                    "least": float(bins.min()), "median": float(np.median(bins)), "med_held": float(np.median(on)) if len(on) else 0.0,
                    "places": places})
        if getattr(s, "extra", {}).get("from_behind"):
            shut = held.behind(metal, se)           # a lip rises from a flat back, so NEAR does not fit it: read as the hold reads it
            out[-1]["behind"] = float(shut["by_mm"][0]) if shut["share"] == 1.0 else 0.0
    return out


def asked(stone) -> float:
    """How far (mm) the set gold has to reach inside the widest outline: LEAN_SHARE of the width, and for a faceted stone
    BZ-002/003 (a tenth of the crown run, girdle to table edge) where that asks more."""
    width = float(min(stone.dims))
    if "cabochon" in stone.shape:
        return LEAN_SHARE * width
    table = export.CUTS.get(stone.shape, export.CUTS["round"])[0]
    return max(LEAN_SHARE, 0.1 * (1.0 - table) / 2) * width


def refusal(as_set, stones) -> list[str]:
    """A drawn set state whose gold barely leans over lets the stone out with a little wear: not retained. A wall is read
    all round (its least), claws and beads at each place that holds. Only for a drawn set state: a casting with its
    bezel still open has not been pressed. A stone put in from behind is held on both sides: its cast edge in front is asked
    as any wall's, and the lip turned in over its back as well."""
    rows = lean(as_set, stones) if len(stones) else []
    stones = [Q._export_stone(s) for s in stones]
    short = []
    for row, se in zip(rows, stones):
        wall = held.walled(se)
        got = row["least"] if wall else min(row["places"], default=0.0)
        if got < asked(se) - 0.0005:
            short.append(f"stone {row['k']} ({'x'.join(f'{v:g}' for v in se.size_mm)} mm {se.shape} {se.setting}) NOT retained: "
                         f"the set gold reaches {got:.3f} mm inside its widest outline {'at the least' if wall else 'at one of its places'}, "
                         f"{asked(se):.3f} asked")
        if row.get("behind", asked(se)) < asked(se) - 0.0005:
            short.append(f"stone {row['k']} ({'x'.join(f'{v:g}' for v in se.size_mm)} mm {se.shape} {se.setting}, put in from behind) NOT retained: "
                         f"the lip over its back reaches {row['behind']:.3f} mm inside its outline at the least, {asked(se):.3f} asked")
    more = len(short) - held.SHEET_STONES
    return ["set picture: " + "; ".join(short[:held.SHEET_STONES]) + (f"; and {more} more" if more > 0 else "")] if short else []
