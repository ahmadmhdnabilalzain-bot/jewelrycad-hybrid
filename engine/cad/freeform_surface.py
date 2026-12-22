"""The general body's surface (engine/cad/freeform.py): a clean closed volume → a Catmull-Clark subdivision surface.

The steps are engine/cad/sculpt.py's (track D, reused, not copied): cage, relax, quads along the form's flow, fit,
feature creases, subdivide. What this module adds is what a *general* path needs and a figure-only one does not:

- a cage that always closes: `sculpt.decimate` raises on some real sketches (CB13: 24 open edges at its cage edge),
  so other cage edges are tried, then manifold3d's simplification (manifold by construction);
- cage and delivered edge scaled with the piece's area, so a 65 mm bangle does not become a 7 M face mesh;
- every body of the piece fitted on its own.
"""
from __future__ import annotations

import math

import numpy as np
import trimesh
from scipy.spatial import cKDTree

import export as E
from cad import sculpt as S
from cad.freeform_types import FreeformError

MAX_FACES = 1_500_000      # delivered faces of one piece: beyond this boolean and castability time grows past budget
CAGE_PER_EDGE = 8.0        # cage edge / delivered edge (sculpt: 0.40 / 0.05, three subdivision levels)
CAGE_LADDER = (1.0, 0.9, 1.15, 0.8, 1.3, 0.65)  # factors on the cage edge tried until the decimation closes
PRESIMPLIFY_MM = (0.01, 0.02, 0.04)  # ... and then on the body simplified this far first
SEAL_TOL_MM = (1e-4, 5e-4, 2e-3, 5e-3)  # edge collapse that closes a pinched surface, smallest first
PLUG_MM = (0.01, 0.02)
SLIVER_MM3 = 0.01
SIMPLIFY_TOL_MM = 0.02     # last rung: manifold3d simplification within this, then long edges split


def edges_for(area_mm2: float, max_faces: int = MAX_FACES) -> tuple[float, float]:
    """(cage edge, delivered edge): sculpt's defaults, coarser only when the face budget asks for it."""
    budget_edge = math.sqrt(area_mm2 / (math.sqrt(3) / 4 * max_faces))
    final = max(S.FINAL_EDGE_MM, budget_edge)
    return max(S.CAGE_MM, final * CAGE_PER_EDGE), final


def _manifold_of(mesh: trimesh.Trimesh):
    import manifold3d as m3d
    return m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                 tri_verts=np.asarray(mesh.faces, np.uint32)))


def sealed(mesh: trimesh.Trimesh, part: str, step: str = "surface") -> tuple[trimesh.Trimesh, dict]:
    """`mesh` as one whose file is closed for a reader: watertight and without engine/export.py's pinch edges (edges
    with more than two faces once float32 corners within the reader's weld are one point). A fitted surface pinches
    where two vertices reach one crease target, a boolean where a feature grazes the surface; manifold3d accepts both.
    Edges shorter than the tolerance are collapsed and the zero-volume slivers dropped, smallest tolerance first."""
    import manifold3d as m3d
    man = _manifold_of(mesh)
    if man.status().name != "NoError" or man.is_empty():
        raise FreeformError(step, part, f"the surface is not a solid: {man.status().name}")
    pinches, solid = 0, man
    # Where two sheets only touch (a seat cutter grazing the surface) no small collapse parts them, and a large one
    # coarsens the whole body past the detail gate (rg168: 2 µm took 562k faces to 136k). The contact is filled with
    # a bead of PLUG_MM there instead, and everything else stays as fitted.
    for plug, tol in [(0.0, t) for t in SEAL_TOL_MM[:1]] + [(r, SEAL_TOL_MM[0]) for r in PLUG_MM] + \
                     [(0.0, t) for t in SEAL_TOL_MM[1:]]:
        if plug:
            solid = solid + _beads(bad, plug)
        pieces = (solid if plug else man).simplify(tol).decompose()
        real = [p for p in pieces if abs(p.volume()) > SLIVER_MM3]
        if not real:
            break
        out = m3d.Manifold.compose(real).to_mesh()
        sealed_mesh = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
        welded = sealed_mesh.copy()
        welded.merge_vertices()
        pinched = E.pinch_edges(welded)
        pinches = len(pinched)
        if welded.is_watertight and not pinches:
            info = {"tol_mm": tol, "slivers_dropped": len(pieces) - len(real)}
            return sealed_mesh, {**info, "plugged_mm": plug} if plug else info
        edges, count = np.unique(np.sort(welded.edges, axis=1), axis=0, return_counts=True)
        bad = welded.vertices[edges[count != 2]]
    raise FreeformError(step, part, f"the surface does not weld closed within {SEAL_TOL_MM[-1]} mm: "
                                         f"{pinches} pinch edges stay")


def _beads(edges: np.ndarray, radius_mm: float):
    """One small rounded bar over each edge (n, 2, 3)."""
    import manifold3d as m3d
    ball = m3d.Manifold.sphere(radius_mm, 8)
    return m3d.Manifold.batch_boolean([m3d.Manifold.batch_hull([ball.translate(tuple(map(float, a))),
                                                                ball.translate(tuple(map(float, b)))])
                                       for a, b in edges], m3d.OpType.Add)


def _simplified(body: trimesh.Trimesh, tol_mm: float) -> trimesh.Trimesh:
    out = _manifold_of(body).simplify(tol_mm).to_mesh()
    return trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)


def robust_cage(body: trimesh.Trimesh, cage_mm: float, part: str) -> tuple[trimesh.Trimesh, dict]:
    """A closed manifold cage of `body` (one body) with edges about `cage_mm`, and how it was made. Where the quadric
    decimation tears the body itself at every edge of the ladder (CB17, an earring of 450 k faces), it is run on the
    body simplified within a few hundredths of a mm; manifold3d's simplification alone is the last rung, its cage
    several times finer than asked."""
    tried = []
    for pre in (0.0, *PRESIMPLIFY_MM):
        source = _simplified(body, pre) if pre else body
        for k in CAGE_LADDER:
            try:
                cage = S.decimate(source, cage_mm * k)
            except ValueError:
                tried.append((pre, round(cage_mm * k, 3)))
                continue
            return cage, {"method": "quadric", "edge_mm": round(cage_mm * k, 3), "presimplified_mm": pre,
                          "refused": len(tried)}
    man = _manifold_of(body).simplify(SIMPLIFY_TOL_MM).refine_to_length(cage_mm)
    if man.status().name != "NoError" or man.is_empty():
        raise FreeformError("cage", part, f"no closed cage in {len(tried)} tries around {cage_mm:.3f} mm: "
                                          f"{man.status().name}")
    out = man.to_mesh()
    cage = trimesh.Trimesh(np.asarray(out.vert_properties)[:, :3], np.asarray(out.tri_verts), process=False)
    return cage, {"method": "manifold_simplify", "edge_mm": round(float(cage.edges_unique_length.mean()), 3),
                  "refused": len(tried)}


def refine(poly, levels: int):
    """`levels` Catmull-Clark steps, keeping only the surface: sculpt.subdivide also composes the cage-to-surface
    matrix, which at a delivered face count takes over 3 GB and is not used."""
    for _ in range(levels):
        poly, _ = S.subdivide_step(poly)
    return poly


def fit_surface(body: trimesh.Trimesh, cage_mm: float, final_edge: float, part: str,
                seed: int = 0) -> tuple[trimesh.Trimesh, dict]:
    """One clean closed body → its subdivision surface with feature creases, at `final_edge`."""
    P, N = S._sample(body, 0.03, seed)
    tree = cKDTree(P)
    cage, cinfo = robust_cage(body, cage_mm, part)
    angle = np.degrees(cage.face_adjacency_angles)
    on_edge = np.zeros(len(cage.vertices), bool)
    on_edge[np.unique(cage.face_adjacency_edges[angle > S.RELAX_KEEP_DEG])] = True
    cage = S.relax(cage, P, N, iters=5, keep=on_edge)
    flow = S.principal_field(np.asarray(cage.vertices), np.asarray(cage.faces), 2.5 * cage_mm)
    poly = S.pair_quads(cage, max_dev_deg=40.0, flow=flow)
    poly = S.fit_cage(poly, P, N, levels=2, iters=3, ref_tree=tree)
    poly.sharp = S.find_creases(poly, ref=(P, N, tree))
    anchors = None
    ids = np.unique(np.asarray(list(poly.sharp), int).ravel()) if poly.sharp else np.zeros(0, int)
    if len(ids):
        targets = S.feature_targets(poly.V[ids], P, N, tree)
        ok = np.isfinite(targets).all(1)
        anchors = (ids[ok], targets[ok])
        poly.V[ids[ok]] = targets[ok]
    poly = S.fit_cage(poly, P, N, levels=2, iters=2, ref_tree=tree, anchors=anchors)
    # a last-rung cage is finer than asked: as many levels as its own edge needs, or memory runs out
    levels = S._levels_for(cinfo["edge_mm"] if cinfo["method"] == "manifold_simplify" else cage_mm, final_edge)
    fine = refine(poly, levels)
    out, seal = sealed(trimesh.Trimesh(fine.V, fine.triangles(), process=False), part)
    return out, {"cage": cinfo, "creases": len(poly.sharp), "faces": len(out.faces), "seal": seal}
