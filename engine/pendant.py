"""Pendants: attach the right finding to a repaired AI (or designer) mesh; the chain is bought, never cast.

Steps (GROUP_nonring §5): repair the mesh (engine/repair.py), find the attachment point at the top of the piece,
build the finding from engine/findings.py, overlap it 0.3 into the piece and union with manifold3d, then run
the castability check (engine/castability.py) when it is available. The chain only appears on the spec sheet
(CONVENTIONS §5 "Pendant chain length: not geometry; only the bail is sized"; default 18 in = 457.2 mm,
vs_chain_length).

Frame: the piece hangs along +Y (bail up), its face is the XY plane, its front faces +Z (findings.py frame).

    p = make_pendant(mesh, bail="rabbit_ear", chain_width=1.5, karat=22)
    p.metal            # manifold: the cast piece + its bail
    p.bought           # chain, jump ring … for the spec sheet
"""

from __future__ import annotations

from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
import trimesh

import findings as F
import seats as S

try:  # engine/repair.py (PR "engine/repair.py: raw Tripo mesh or dirty designer STL → watertight solid")
    import repair as R
except ImportError:  # pragma: no cover - until it is merged
    R = None
try:  # engine/castability.py
    import castability as C
except ImportError:  # pragma: no cover
    C = None

EMBED = 0.3  # the finding overlaps the piece by this much so the union is solid (≥ 0.3 contact, not a touch)
CHAIN_DEFAULT_MM = 457.2  # 18 in women's (vs_chain_length)


def repaired(mesh: trimesh.Trimesh, floor: bool = False) -> tuple[m3d.Manifold, dict]:
    """Repair through engine/repair.py when it exists; otherwise accept only an already-manifold mesh."""
    if R is not None:
        fixed, rep = R.repair(mesh, floor=floor)
        return S.trimesh_to_manifold(fixed), rep
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                tri_verts=np.asarray(mesh.faces, np.uint32)))
    if man.status() != m3d.Error.NoError:
        raise RuntimeError("engine/repair.py is not available and the mesh is not manifold")
    return man, {"path": "already manifold (engine/repair.py not available)"}


def attachment_point(man: m3d.Manifold, up=(0, 1, 0), band: float = 0.4) -> dict:
    """Top of the piece along `up`: the centre of the vertices within `band` of the highest one, plus the back
    (min Z) and front (max Z) of the piece at that height."""
    v = np.asarray(man.to_mesh().vert_properties)[:, :3]
    up = np.asarray(up, float) / np.linalg.norm(up)
    h = v @ up
    top = v[h >= h.max() - band]
    near = v[h >= h.max() - 2.5]
    return {"top": top.mean(axis=0), "height": float(h.max()), "z_back": float(near[:, 2].min()),
            "z_front": float(near[:, 2].max()), "x_mid": float(top[:, 0].mean())}


def attach(man: m3d.Manifold, finding_man: m3d.Manifold, origin) -> m3d.Manifold:
    return man + finding_man.translate(list(map(float, origin)))


@dataclass
class Pendant:
    metal: m3d.Manifold
    findings: list  # Finding objects (cast ones are already in metal)
    bought: list
    dims: dict
    notes: list = field(default_factory=list)
    repair_report: dict = field(default_factory=dict)


def chain_note(length_mm: float = CHAIN_DEFAULT_MM, width_mm: float | None = None, karat: int = 18) -> dict:
    return {"item": "chain (bought)", "spec": f"{length_mm:.0f} mm ({length_mm / 25.4:.0f} in)"
            + (f", ≤ {width_mm:.1f} mm wide" if width_mm else ""), "karat": karat, "qty": 1}


def make_pendant(mesh, bail: str = "drop_eye", chain_width: float | None = None, chain_length: float = CHAIN_DEFAULT_MM,
                 karat: int = 18, repair: bool = True) -> Pendant:
    """bail: 'rabbit_ear' (GPD-0006, behind a stone head), 'flat_ring' (12#10010P, + bought jump ring),
    'drop_eye' (KOCANLı / 122: an eye in the face plane, + bought jump ring), 'hidden' (tube behind the head),
    'none' (the piece already has its eyes; only the chain is listed)."""
    if isinstance(mesh, m3d.Manifold):
        man, rep = mesh, {"path": "manifold input"}
    else:
        man, rep = repaired(mesh) if repair else (S.trimesh_to_manifold(mesh), {})
    ap = attachment_point(man)
    x, y, zb, zf = ap["x_mid"], ap["height"], ap["z_back"], ap["z_front"]
    zm = (zb + zf) / 2
    found, bought, notes = [], [], []
    if bail == "rabbit_ear":
        f = F.rabbit_ear_bail(chain_width, karat)
        # block behind the head, 2 mm below the top; the ears rise above it (GPD-0006: 4.0 above the head)
        man = attach(man, f.manifold(), (x, y - 2.0 - EMBED, zb + EMBED))
        found.append(f)
    elif bail == "hidden":
        f = F.hidden_bail(chain_width, karat)
        man = attach(man, f.manifold(), (x, y - f.dims["od"] / 2 - 1.0, zb + EMBED))
        found.append(f)
    elif bail == "flat_ring":
        flat, jr = F.flat_ring_bail(chain_width, karat)
        man = attach(man, flat.manifold(), (x, y - EMBED, zm))
        jr.solid = jr.manifold().translate([x, y - EMBED, zm])
        found += [flat, jr]
        bought.append(jr.bought)
    elif bail == "drop_eye":
        idd = F.bail_opening(chain_width, F.RULES["drop_eye"][0])
        f = F.drop_eye(idd, karat=karat)
        man = attach(man, f.manifold(), (x, y - EMBED, zm))
        jr = F.jump_ring(max(1.0, idd), F.RULES["jump_ring_wire"], karat, axis="X")
        jr.solid = jr.manifold().translate([x, y - EMBED + f.dims["id"] / 2 + f.dims["wire"] + jr.dims["od"] / 2 - jr.dims["wire"], zm])
        found += [f, jr]
        bought.append(jr.bought)
    elif bail != "none":
        raise ValueError(f"unknown bail {bail!r}")
    bought.append(chain_note(chain_length, chain_width, karat))
    pieces = man.decompose()
    if len(pieces) > 1:
        notes.append(f"{len(pieces)} separate bodies after attaching the bail (kept as separate cast parts)")
    dims = {"bail": bail, "attachment": [round(float(v), 3) for v in ap["top"]],
            "volume_mm3": round(man.volume(), 2), "weight_g": F.weight_g(man.volume(), karat), "karat": karat,
            "bodies": len(pieces)}
    for f in found:
        dims[f.kind] = f.dims
    return Pendant(man, found, bought, dims, notes, rep)


def add_eye(man: m3d.Manifold, point, direction, inner_d: float = F.RULES["drop_eye"][0], karat: int = 18,
            in_plane: bool = True) -> tuple[m3d.Manifold, F.Finding]:
    """Cast an eye at `point` pointing along `direction` (in the XY face plane): for connectors, Y-necklace
    centres and station ends (50/51 connection eyes, H5's top and bottom eyes)."""
    f = F.drop_eye(inner_d, karat=karat, in_plane=in_plane)
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    ang = np.degrees(np.arctan2(d[0], d[1]))  # rotate +Y onto d about Z
    e = f.manifold().translate([0, -EMBED, 0]).rotate([0, 0, -ang]).translate(list(map(float, point)))
    return man + e, f


def castability_report(stl_path) -> dict | None:
    """engine/castability.py verdicts when the module exists (None otherwise)."""
    if C is None:
        return None
    return C.analyse(str(stl_path))


def to_trimesh(man: m3d.Manifold) -> trimesh.Trimesh:
    return S.manifold_to_trimesh(man)


def spec_meta(design: str, karat: int, bought: list, dims: dict, extra_notes=()) -> dict:
    """meta for export.deliver(): the bought findings and per-karat weight go into the spec-sheet notes."""
    lines = [f"{b['item']}: {b['spec']} ×{b.get('qty', 1)}" for b in bought]
    weights = {k: F.weight_g(dims["volume_mm3"], k) for k in (22, 21, 18, 14)}
    notes = ("Bought, not cast: " + "; ".join(lines) + ". " if lines else "") + \
        "Est. weight " + ", ".join(f"{k}k {w:.2f} g" for k, w in weights.items()) + ". " + " ".join(extra_notes)
    return {"design": design, "metal": "gold_18k_yellow" if karat == 18 else "gold_14k_yellow" if karat == 14 else None,
            "karat": karat, "notes": notes.strip(), "bought_findings": bought}
