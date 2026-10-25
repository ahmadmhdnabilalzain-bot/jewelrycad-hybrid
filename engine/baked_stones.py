"""Stones Tripo baked into the metal, found on the mesh when the photo's colour does not show them (#337 part 2).

`inlays.detect` finds a coloured stone group by its colour in the photo. Pale stones under warm light defeat it:
W2's ten pink morganites (release demo-web-inputs) give no pink pixel at all (the whole ring reads gold), and
Tripo baked the same ten ovals into flat gold plates. With no region, `inlays.place` placed nothing, so the job
delivered a cluster ring with ten blank plates where the stones go.

A designer sees the plates for what they are. This module does the same with the reference fit's stone finder
(`cad.fit`: flat plates and raised domes on the mesh, sized and counted by the reading, mirror-completed on a
symmetric piece):

    added = complete(mesh, spec, plan)   # after inlays.place, before inlays.build

For every coloured stone group the plan is short of, the fit's stones of that group that are not already placed
become `inlays.StonePlan`s: centre on the plate (a flat plate is the table Tripo flattened, so the seat stands on
it; a raised dome is cut back to the metal around it by `inlays._bump`), table normal, long axis, the measured
size snapped to a calibrated size. `inlays.build` then cuts each one as the holder the policy picks (a shaped seat
with prongs for ovals in claws), exactly as it does for a stone the photo shows. The photo is not needed; the reading decides how many, the mesh where and how big.

All dimensions are mm. Numbers name their source; ENGINEERING marks our own.
"""
from __future__ import annotations

import numpy as np
import trimesh
from scipy.spatial import cKDTree

import design_spec as D
import inlays as I

ON_METAL_MM = 0.5     # ENGINEERING: a fitted stone (a mirrored one too) must have metal within this of its centre
SAME_STONE = 0.5      # a fitted stone closer to a placed one than half their summed widths is that stone
MESH_SOURCES = ("plate", "dome", "pit", "mirror")  # the fit's stones that come from the mesh (or its mirror)
SCALE_OK = (0.7, 1.45)  # ENGINEERING: the job mesh is scaled to the ordered ID, so its stones must be about the
                        # reading's size. On W2 the fit's consensus scale pins at 0.5 (its "plates" are facets of
                        # one melted 19.6 x 12.8 mm dome): no stone is taken from such a mesh


def short_groups(spec: dict, plan: I.Plan) -> dict[int, int]:
    """{group index: how many stones the plan is short} for the coloured stone groups (inlays.stone_groups)."""
    placed: dict[int, int] = {}
    for st in plan.stones:
        if st.region.group is not None:
            placed[st.region.group] = placed.get(st.region.group, 0) + 1
    out = {}
    for gi, g in I.stone_groups(spec):
        n = int(g.get("count") or 1) - placed.get(gi, 0)
        if n > 0:
            out[gi] = n
    return out


def fitted(mesh: trimesh.Trimesh, spec: dict, id_mm: float | None = None) -> tuple[list, float, dict]:
    """The reference fit's stones on the mesh alone (no photo): (cad.fit.StoneFit list with the reading's group,
    the fit's consensus stone scale: mesh stone size over the reading's, {group: the reading's (L, W) in mm})."""
    from cad import fit as F
    from cad.types import Ref
    sp = D.from_dict(spec)
    f = F.fit(Ref(spec=sp, mesh=mesh, id_mm=id_mm), use_photo=False)
    exp = {e["group"]: (e["l"], e["w"]) for e in F.expected_stones(sp, f.id_mm)}
    return ([s for s in f.stones if s.group is not None and any(k in s.source for k in MESH_SOURCES)],
            f.stone_scale, exp)


def size_ok(s, exp: tuple | None) -> bool:
    """A mesh stone is the reading's stone only when its length, width and so its aspect are about the reading's
    (the flat top of a head block is a plate too, far longer than an oval)."""
    if exp is None:
        return True
    L, W = (s.size_mm * 2)[:2] if len(s.size_mm) == 1 else s.size_mm
    L, W = max(L, W), min(L, W)
    lo, hi = SCALE_OK
    return lo <= L / exp[0] <= hi and lo <= W / exp[1] <= hi and lo <= (L / W) / (exp[0] / exp[1]) <= hi


def _region(gi: int, g: dict, source: str) -> I.Region:
    col = (g.get("colour") or "").lower()
    return I.Region("stone", col, np.zeros((1, 1), bool), 0.0, (0.0, 0.0), (0.0, 0.0), 0.0, 1.0, group=gi,
                    role=g.get("role", ""), shape=g.get("shape") or "round", material=I.COLOUR_STONE.get(col, "sapphire"),
                    setting=g.get("setting") or "bezel", source=source)


def stone_plan(mesh: trimesh.Trimesh, tree: cKDTree, s, gi: int, g: dict) -> I.StonePlan | None:
    """One fitted stone → a StonePlan on the metal, or None when there is no metal there."""
    c = np.asarray(s.position, float)
    near, d, _ = trimesh.proximity.closest_point(mesh, c[None])
    if d[0] > ON_METAL_MM:
        return None
    n = np.asarray(s.direction, float)
    n /= np.linalg.norm(n)
    ax = np.asarray(s.x_axis if s.x_axis is not None else (0.0, 1.0, 0.0), float)
    L, W = (s.size_mm * 2)[:2] if len(s.size_mm) == 1 else s.size_mm
    L, W = max(L, W), min(L, W)
    shape = g.get("shape") or "round"
    if shape == "round":
        L = W = (L + W) / 2
    lump, faces = 0.0, np.zeros(0, int)
    bump = None if "plate" in s.source else I._bump(mesh, tree, c, n, 0.6 * L + 0.3)
    if bump is not None and np.linalg.norm(bump[0] - c) <= 0.5 * W and max(bump[3], bump[4]) <= 1.5 * L:
        c, n, _, _, _, lump, faces = bump   # a dome (the stone's own lump): cut back to the metal around it
    else:
        c = near[0]   # a flat plate is the table Tripo flattened: the seat stands on it
    x, _, n = I._frame(n, ax)
    size = I.snap_size(shape, L, W)
    return I.StonePlan(_region(gi, g, "mesh_" + s.source), c, n, x, size, (round(L, 3), round(W, 3)), float(lump),
                       np.asarray(faces))


def complete(mesh: trimesh.Trimesh, spec: dict, plan: I.Plan, id_mm: float | None = None,
             stones: tuple | None = None) -> int:
    """Add to `plan` the stones the mesh shows for each coloured group the photo left short. Returns how many were
    added; notes and what is still missing go in the plan. Rings only (cad.fit's frame). stones: `fitted`'s
    result, when already measured."""
    short = short_groups(spec, plan)
    if not short or (spec.get("piece") or {}).get("category") != "ring":
        return 0   # cad.fit measures a ring (finger axis Y, head +Z); other pieces keep the photo's stones only
    groups = spec.get("stones") or []
    cands, scale, exp = fitted(mesh, spec, id_mm) if stones is None else stones
    if not SCALE_OK[0] <= scale <= SCALE_OK[1]:
        plan.notes.append(f"mesh stones not used: their size is x{scale:.2f} the reading's (a melted cluster, not "
                          f"stone plates)")
        cands = []
    tree = cKDTree(mesh.triangles_center)
    added = 0
    for gi, need in short.items():
        mine = sorted([s for s in cands if s.group == gi and size_ok(s, exp.get(gi))], key=lambda s: -s.score)
        got = 0
        for s in mine:
            if got >= need:
                break
            p, w = np.asarray(s.position, float), min(s.size_mm)
            if any(np.linalg.norm(p - st.centre) < SAME_STONE * (min(st.size) + w) for st in plan.stones):
                continue
            sp = stone_plan(mesh, tree, s, gi, groups[gi])
            if sp is None:
                continue
            plan.stones.append(sp)
            got += 1
        added += got
        plan.notes.append(f"group {gi} ({groups[gi].get('colour')} {groups[gi].get('shape')}): the photo showed "
                          f"{int(groups[gi].get('count') or 1) - need}, the mesh's plates gave {got} more")
        if got < need:
            plan.missing.append({"kind": "stone", "group": gi, "role": groups[gi].get("role"),
                                 "why": f"{need - got} not found on the photo or the mesh"})
    if added:  # the photo pass recorded these as missing; they are placed now
        plan.missing = [m for m in plan.missing if not (m.get("kind") == "stone" and m.get("group") in short
                                                        and "not found on the photo or the mesh" not in m["why"])]
    return added
