"""Earrings: attach the right finding to a repaired mesh and make the pair.

Designer rules: the cast STL is the drop only; hooks, lever-backs, posts, backs and jump rings are bought
(earring122, CONVENTIONS §1, cast_vs_bought.csv CVB-09..11). A drop gets a cast top eye (122: ID 1.6 / wire 0.8;
KOCANLı: flat loop in the piece plane). A stud gets a cast boss with a blind hole for the bought post (Ø0.80,
0.95 at 21k, 1.0 at 22k). Pairs are mirrored about the YZ plane when the design reads as a symmetric pair
(designer sets ship mirrored pairs: 50/51, EE, 20 heads), copied otherwise; both are laid flat side by side.

    e = make_earring(mesh, finding="french_hook", karat=21)
    e.layout   # [('left', manifold), ('right', manifold)] cast parts, laid out flat
"""

from __future__ import annotations

from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
from scipy.spatial import cKDTree

import findings as F
import pendant as P

PAIR_GAP = 3.0  # mm between the two earrings in the flat layout


@dataclass
class Earring:
    left: m3d.Manifold
    right: m3d.Manifold
    layout: list
    findings: list  # bought findings placed for the 3DM (one set per earring)
    bought: list
    dims: dict
    notes: list = field(default_factory=list)
    repair_report: dict = field(default_factory=dict)
    shift: float = 0.0  # mm the second earring lies along X from the first

    def paired(self, man: m3d.Manifold) -> m3d.Manifold:
        """A solid in the first earring's frame (the bare form it was made from) and its twin on the second."""
        twin = man.mirror([1, 0, 0]) if self.dims["pair"] == "mirror" else man
        return man + twin.translate([self.shift, 0, 0])


def mirror_score(man: m3d.Manifold, n: int = 20000) -> float:
    """How mirror-symmetric the piece is about its own YZ mid-plane: mean nearest distance between the surface
    and its mirror image, as a fraction of the piece width (0 = perfectly symmetric)."""
    import trimesh
    tm = P.to_trimesh(man)
    v, _ = trimesh.sample.sample_surface(tm, n, seed=0)
    w, _ = trimesh.sample.sample_surface(tm, n, seed=1)  # an independent sample sets the sampling floor
    xc = (tm.bounds[0, 0] + tm.bounds[1, 0]) / 2
    m = w.copy()
    m[:, 0] = 2 * xc - m[:, 0]
    tree = cKDTree(v)
    floor = tree.query(w)[0].mean()
    mirr = (tree.query(m)[0].mean() + cKDTree(m).query(v)[0].mean()) / 2
    return float(max(0.0, mirr - floor) / max(np.ptp(v[:, 0]), 1e-9))


def make_earring(mesh, finding: str = "french_hook", pair: str = "auto", karat: int = 18,
                 repair: bool = True) -> Earring:
    """finding: 'french_hook' | 'lever_back' | 'drop_eye' (eye only, the customer adds a wire) | 'post' | 'none'.
    pair: 'mirror' (left = mirror of right), 'copy' (two identical), 'auto' (mirror unless the piece itself is
    mirror-symmetric to 2 % of its width, in which case a copy is the same thing and keeps the mesh exact)."""
    if isinstance(mesh, m3d.Manifold):
        man, rep = mesh, {"path": "manifold input"}
    else:
        man, rep = P.repaired(mesh) if repair else (P.S.trimesh_to_manifold(mesh), {})
    ap = P.attachment_point(man)
    x, y, zb, zf = ap["x_mid"], ap["height"], ap["z_back"], ap["z_front"]
    zm = (zb + zf) / 2
    placed, bought, notes, dims = [], [], [], {}
    if finding in ("french_hook", "lever_back", "drop_eye"):
        eye = F.drop_eye(karat=karat)
        man = P.attach(man, eye.manifold(), (x, y - P.EMBED, zm))
        dims["drop_eye"] = eye.dims
        if finding != "drop_eye":
            w = F.french_hook(karat) if finding == "french_hook" else F.lever_back(karat)
            # the wire's loop threads the eye: loop centre on the eye's top wire
            top = y - P.EMBED + eye.dims["id"] + eye.dims["wire"] * 1.25
            placed.append((w.name, w.manifold().translate([x, top, zm])))
            bought.append(w.bought)
            notes += w.notes
            dims[finding] = w.dims
    elif finding == "post":
        seat = F.post_seat(karat)
        cy = (np.asarray(man.bounding_box())[[1, 4]].mean())
        man = P.attach(man, seat.manifold(), (x, cy, zb))
        post = F.ear_post(karat)
        placed.append((post.name, post.manifold().translate([x, cy, zb - seat.dims["boss_h"] + 0.3 + seat.dims["hole_depth"]])))
        bought += [post.bought, post.dims["back"]]
        dims["post_seat"], dims["ear_post"] = seat.dims, post.dims
        notes += seat.notes
    elif finding != "none":
        raise ValueError(f"unknown earring finding {finding!r}")
    score = mirror_score(man)
    mode = pair if pair != "auto" else ("copy" if score < 0.02 else "mirror")
    bb = man.bounding_box()
    other = man.mirror([1, 0, 0]) if mode == "mirror" else man
    ob = other.bounding_box()
    shift = (bb[3] - ob[0]) + PAIR_GAP
    right = other.translate([shift, 0, 0])
    layout = [("earring_1", man), ("earring_2", right)]
    findings_pair = placed + [(n + " (2)", (m.mirror([1, 0, 0]) if mode == "mirror" else m).translate([shift, 0, 0]))
                              for n, m in placed]
    for b in bought:
        b["qty"] = 2
    dims.update({"finding": finding, "pair": mode, "mirror_score": round(score, 4), "karat": karat,
                 "volume_mm3_each": round(man.volume(), 2), "volume_mm3": round(2 * man.volume(), 2),
                 "weight_g_pair": F.weight_g(2 * man.volume(), karat),
                 "pair_gap": round(F.min_gap(man, right, PAIR_GAP + 1), 3)})
    return Earring(man, right, layout, findings_pair, bought, dims, notes, rep, float(shift))
