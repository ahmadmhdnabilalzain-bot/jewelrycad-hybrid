"""Metal that only just breaks a face: a wire or post end standing proud on a flank, a splinter where a leg comes
through a plate's edge. A thickness check cannot see them (the metal behind is thick); they passed a sign-off and a
judge found them by eye (handover/night/piece-2.md, item 21).

What they leave: a small, very low patch ringed entirely by inward creases. Nothing wanted looks so: a bead, a claw or
a boss stands higher. A note with its place, never a refusal. It sees only the grazing case: an end or a lump as high as a bead is not told
apart from one (rg154's leg left standing 0.39 mm, planted on the builder's build, is not named).

    stray.check(metal)    # lines for the sign-off's notes
"""
import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

CREASE_DEG = 5.0       # inward, between two facets: a smooth concave surface turns less from facet to facet
AREA_MM2 = 1.0         # the largest patch read as stray
LOW_MM = 0.12          # it stands at most this far off the plane of its own rim (a bead stands 0.2 or more)
HIGH_MM = 0.04         # and at least this: rg154's boolean ledges and specks stand 0.01 to 0.034, under a printed layer or two
TOLD = 8


def places(metal: trimesh.Trimesh) -> list[dict]:
    """[{'at', 'proud_mm', 'area_mm2'}], the largest area first."""
    mesh = metal.copy()
    mesh.merge_vertices()
    pairs, angle = mesh.face_adjacency, np.degrees(mesh.face_adjacency_angles)
    edges = mesh.face_adjacency_edges
    inward = ~mesh.face_adjacency_convex & (angle > CREASE_DEG)
    keep = pairs[~inward]                                    # a patch: everything inside its inward creases
    n = len(mesh.faces)
    _, label = connected_components(coo_matrix((np.ones(len(keep)), (keep[:, 0], keep[:, 1])), shape=(n, n)),
                                    directed=False)
    area = np.bincount(label, weights=mesh.area_faces)
    edge = label[pairs[:, 0]] != label[pairs[:, 1]]          # inward creases between two patches: their rims
    ringed = np.zeros(len(area), bool)
    ringed[label[pairs[edge]].ravel()] = True
    out = []
    for c in np.flatnonzero(ringed & (area <= AREA_MM2)):
        faces = np.flatnonzero(label == c)
        shared = edges[edge & ((label[pairs[:, 0]] == c) | (label[pairs[:, 1]] == c))]
        ring = mesh.vertices[np.unique(shared)]
        points = mesh.vertices[np.unique(mesh.faces[faces])]
        mid = ring.mean(0)
        normal = np.linalg.svd(ring - mid)[2][-1]
        if normal @ (mesh.face_normals[faces] * mesh.area_faces[faces, None]).sum(0) < 0:
            normal = -normal                                  # outward, as the patch faces
        height = (points - mid) @ normal
        proud = float(height.max())
        if HIGH_MM <= proud <= LOW_MM and height.min() >= -0.01:   # it rises from its rim; nothing dips under it
            out.append({'at': np.round(points.mean(0), 2).tolist(), 'proud_mm': round(proud, 3),
                        'area_mm2': round(float(area[c]), 3)})
    return sorted(out, key=lambda p: -p['area_mm2'])


def check(metal: trimesh.Trimesh) -> list[str]:
    found = places(metal)
    lines = [f"stray metal: a patch of {p['area_mm2']:g} mm2 standing {p['proud_mm']:g} mm proud at {p['at']}: a wire "
             "or post end through a face, or a splinter; sink it or take it out unless the design has it"
             for p in found[:TOLD]]
    if len(found) > TOLD:
        lines.append(f"stray metal: {len(found) - TOLD} more such patches")
    return lines
