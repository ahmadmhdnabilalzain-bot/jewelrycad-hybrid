"""Self-check for engine/inlays.py (issue #69 acceptance, synthetic part).

An asymmetric dome with two planted Ø3 mm cabochon "eyes" (lumps, the way Tripo models a stone) and a pattern
of raised black stripes (the way Tripo models enamel). A synthetic photo is rendered from a known view with the
eyes painted green and the stripes black. From the photo + DesignSpec alone the module must find the eyes and
the stripes, place them on the mesh and cut bezel cups and recessed cells:
- seats within 0.2 mm of the planted eyes
- cells 0.3–0.7 deep (the champlevé rule: 0.5) with walls ≥ the rule's 0.45 between cells, even where two
  stripes were planted 0.3 apart
- one watertight body; the 3DM has the gems on Stones and the enamel on Inlays
Run: uv run python engine/test_inlays.py"""
import tempfile
from pathlib import Path

import manifold3d as m3d
import numpy as np
import rhino3dm
import trimesh

import export
import inlays
import judge as J
import seats

R = 10.0
EYES = [(-3.0, 4.0), (3.0, 4.0)]                  # (x, y) of the planted eyes on the dome
STRIPES = [(-5.0, 1.2), (-2.5, 1.2), (0.6, 1.0), (1.9, 1.0), (4.5, 1.2)]  # (x centre, width); 0.6/1.9 are 0.3 apart
EYE_D, EYE_PROUD = 3.0, 0.5


def surf(x, y):
    """Point on the dome x²/a² + y² + z² = R² (a = 1.25) above (x, y), and its normal."""
    a = 1.25
    z = np.sqrt(R * R - (x / a) ** 2 - y * y)
    n = np.array([x / a / a, y, z])
    return np.array([x, y, z]), n / np.linalg.norm(n)


def build_piece():
    dome = m3d.Manifold.sphere(R, 160).scale((1.25, 1.0, 1.0)).trim_by_plane((0, 0, 1), 4.0)
    snout = m3d.Manifold.sphere(2.5, 48).translate((12.0, 0, 4.5))  # breaks the symmetry for the pose
    parts = [dome, snout]
    eyes = []
    for x, y in EYES:
        p, n = surf(x, y)
        r = EYE_D / 2
        # a cap of a sphere: Ø3 at the surface, 0.5 proud
        rs = (r * r + EYE_PROUD ** 2) / (2 * EYE_PROUD)
        parts.append(m3d.Manifold.sphere(rs, 64).translate(tuple(p + n * (EYE_PROUD - rs))))
        eyes.append(p)
    ridge = m3d.Manifold.sphere(R + 0.25, 160).scale((1.25, 1.0, 1.0))
    for x, w in STRIPES:
        slab = m3d.Manifold.cube((w, 5.5, 30.0)).translate((x - w / 2, -4.0, -15.0))
        parts.append(ridge ^ slab ^ m3d.Manifold.cube((40, 40, 30)).translate((-20, -20, 4.5)))
    man = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    mesh = seats.manifold_to_trimesh(man)
    v, f = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, max_edge=0.25)
    return trimesh.Trimesh(v, f, process=True), np.array(eyes)


def synthetic_photo(mesh, eyes, view=(15.0, 30.0, 10.0), size=768):
    """Render the piece from `view` and paint the eye lumps green and the ridges black."""
    pts, nrm = J.sample_surface(mesh, 3_000_000, 0)
    Rv = J.view_rotation(*view)
    img, mask = J.render_points(pts, nrm, Rv, size)
    p = pts @ Rv.T
    lo, hi = p[:, :2].min(0), p[:, :2].max(0)
    cx, cy = (lo + hi) / 2
    s = size * (1 - 2 * 0.08) / max(hi - lo)
    u = np.floor((p[:, 0] - cx) * s + size / 2).astype(np.int64)
    v = np.floor(size / 2 - (p[:, 1] - cy) * s).astype(np.int64)
    buf, _ = J._zbuffer(u, v, p[:, 2], size)
    eye = np.zeros(len(pts), bool)
    for e in eyes:
        eye |= np.linalg.norm(pts - e, axis=1) < EYE_D / 2 - 0.05
    a = 1.25
    rr = np.sqrt((pts[:, 0] / a) ** 2 + pts[:, 1] ** 2 + pts[:, 2] ** 2)
    in_slab = np.zeros(len(pts), bool)
    for x, w in STRIPES:
        in_slab |= np.abs(pts[:, 0] - x) <= w / 2 + 1e-3
    stripe = (rr > R + 0.05) & (pts[:, 1] < 1.5) & (pts[:, 1] > -4.0) & in_slab
    img = img.copy()
    hit = buf >= 0
    idx = buf[hit]
    col = img[hit]
    col[eye[idx]] = (30, 140, 60)
    col[stripe[idx]] = (18, 18, 20)
    img[hit] = col
    return img.astype(float) / 255.0


SPEC = {"piece": {"category": "ring", "type": "ring.figurative"}, "view": {"angle": "three_quarter"},
        "symmetry": "none", "techniques": ["enamel.champleve", "relief.figurative"],
        "stones": [{"role": "eye", "shape": "cabochon", "count": 2, "arrangement": "single", "setting": "bezel",
                    "colour": "green"}]}


def floor_depth(mesh, origin, n):
    """Depth of the cell floor below the cell's surrounding level: median over rays around the cell origin (a
    ray can fall in a 0.25 mm key pit)."""
    x = np.cross(n, [1.0, 0, 0] if abs(n[0]) < 0.9 else [0, 1.0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(n, x)
    starts = np.array([origin + n * 2.0 + a * x + b * y for a in (-0.08, 0, 0.08) for b in (-0.08, 0, 0.08)])
    loc, ray, _ = mesh.ray.intersects_location(starts, np.tile(-n, (len(starts), 1)))
    if not len(loc):
        return None
    first = {}
    for p, r in zip(loc, ray):
        d = float((starts[r] - p) @ n)
        first[r] = min(first.get(r, 1e9), d)
    return float(np.median(list(first.values()))) - 2.0


def main():
    mesh, eyes = build_piece()
    assert mesh.is_watertight
    rgb = synthetic_photo(mesh, eyes)
    res, pose, regions, plan = inlays.run(mesh, rgb, None, SPEC, karat=18)
    print(f"pose {pose.view} IoU {pose.iou}; regions {[(r.kind, r.colour, int(r.area_px)) for r in regions]}")

    # stones: two eyes, each seat within 0.2 mm of the planted one
    assert len(plan.stones) == 2, plan.stones
    errs = []
    for e in eyes:
        d = min(np.linalg.norm(s.centre - e) for s in plan.stones)
        errs.append(d)
    print(f"eye seat position errors {np.round(errs, 3)} mm; sizes {[s.size for s in plan.stones]}; "
          f"measured {[s.measured for s in plan.stones]}")
    assert max(errs) <= 0.2, errs
    for s in plan.stones:
        assert abs(s.size[1] - EYE_D) <= 0.5, s.size  # snapped to a calibrated 3 mm (round) cabochon
        assert s.lump > 0.3, s.lump  # the AI lump was seen and is cut back
    for m in res.report["stones"]:
        assert m["setting"] == "bezel" and not m["cast_in_place"], m  # policy: bezels never cast in place
        assert m["wall"] >= 0.45 - 1e-9, m

    # cells: depth and walls
    cells = [s for s in res.settings if s.kind.startswith("inlay_cell")]
    assert len(cells) >= 4, len(cells)
    depths = []
    for c in cells:
        o, n = c.meta["origin"], c.meta["normal"]
        o = c.meta["probe"] - ((c.meta["probe"] - o) @ n) * n
        d = floor_depth(res.mesh, o, n)
        if d is not None:
            depths.append(d)
    depths = np.array(depths)
    print(f"cells {len(cells)}, floor depth below the surrounding level: {np.round(depths, 3)}")
    assert len(depths) >= len(cells) - 1
    assert np.all((depths >= 0.3) & (depths <= 0.7)), depths
    assert np.median(np.abs(depths - inlays.inlay_rules()["enamel"]["depth"])) < 0.08
    fills = [m for _, m, _ in res.inlays]
    gap = min(trimesh.proximity.closest_point(fills[j], fills[i].sample(3000, seed=0))[1].min()
              for i in range(len(fills)) for j in range(len(fills)) if i != j)
    print(f"min wall between cells {gap:.3f} mm (rule {inlays.inlay_rules()['enamel']['wall']})")
    assert gap >= inlays.inlay_rules()["enamel"]["wall"] - 0.05, gap

    # one watertight body; metal removed, not added, overall
    out = res.mesh
    assert out.is_watertight and len(seats.trimesh_to_manifold(out).decompose()) == 1
    assert out.volume < mesh.volume

    # 3DM: gems on Stones, enamel on Inlays
    with tempfile.TemporaryDirectory() as d:
        light = out.simplify_quadric_decimation(face_count=20_000)  # export's wall estimate ray-casts every face
        p = export.export_3dm(light, res.stones, (), {"design": "synthetic"}, Path(d) / "t.3dm", inlays=res.inlays)
        f = rhino3dm.File3dm.Read(str(p))
        layers = {f.Layers[o.Attributes.LayerIndex].Name for o in f.Objects}
        assert {"Metal", "Stones", "Inlays"} <= layers, layers
        n_inl = sum(f.Layers[o.Attributes.LayerIndex].Name == "Inlays" for o in f.Objects)
        assert n_inl == len(res.inlays)
    tbl = export.inlay_table(res.inlays)
    print(f"inlay table {tbl}")
    assert tbl[0]["material"] == "enamel" and tbl[0]["area_mm2"] > 5
    cab = export.gem_mesh(export.Stone("cabochon", (3.0, 3.0), (0, 0, 0)))
    assert cab.is_watertight and abs(cab.bounds[1][2] - 1.2) < 1e-6
    print("test_inlays: ok")


if __name__ == "__main__":
    main()
