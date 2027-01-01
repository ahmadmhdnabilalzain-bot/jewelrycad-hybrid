"""How far the set gold reaches inside each stone's widest outline (a measurement: it refuses nothing). handover/night/lean.md."""
import numpy as np, trimesh
from scipy.spatial import cKDTree
import seats
from cad import quality as Q
NEAR = 0.15      # gold this near the stone counts; a petal high above it does not

def lean(mesh, stones):
    """per stone: how far the gold over the girdle reaches inside the stone's widest outline, every 5 degrees"""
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
        on = bins[bins > 0.005]
        out.append({"k": k, "setting": se.setting, "shape": se.shape, "w": float(min(se.dims)), "round": len(on) / 72,
                    "least": float(bins.min()), "median": float(np.median(bins)), "med_held": float(np.median(on)) if len(on) else 0.0})
    return out
