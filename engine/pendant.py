"""Pendants: attach the right finding to a repaired AI (or designer) mesh; the chain is bought, never cast.

Steps (GROUP_nonring §5): repair the mesh (engine/repair.py), put the bail on with cad.pendant_hang (the seat under
the balance line, the bridge over a notch, the proof that it is attached, open and hangs straight), then run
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
from cad import pendant_hang as PH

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


def attachment_point(man: m3d.Manifold) -> dict:
    """Where a finding meets the piece (cad.pendant_hang.find_seat): the first metal on the vertical line through the
    centre of mass, plus the back (min Z) and front (max Z) of the piece there. In a notch (heart, V) this is the
    notch's floor; make_pendant bridges it."""
    x, y, z = PH.find_seat(man, bridge=False).anchor
    v = np.asarray(man.to_mesh().vert_properties)[:, :3]
    near = v[v[:, 1] >= y - 2.5]
    return {"top": np.array([x, y, z]), "height": float(y), "z_back": float(near[:, 2].min()),
            "z_front": float(near[:, 2].max()), "x_mid": float(x)}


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


def _flat_ring(man: m3d.Manifold, chain_width: float | None, karat: int) -> tuple[PH.Hung, list]:
    """12#10010P: the flat ring on its two lugs, with the bought jump ring as findings.flat_ring_bail places it."""
    flat, jr = F.flat_ring_bail(chain_width, karat)
    seat = PH.find_seat(man, karat=karat)
    placed = PH.stand(seat, PH.flat_ring_top(flat), PH.NO_STONES)
    hung = PH.finish(seat, placed, "flat_ring", chain_width, karat)
    by = placed.centre - [0, flat.dims["centre_y"], 0]
    jr.solid = jr.manifold().translate(by.tolist())
    return hung, [F.Finding(flat.name, flat.kind, True, {**flat.dims, **hung.dims}, hung.bail), jr]


def _hang(man: m3d.Manifold, bail: str, chain_width: float | None, karat: int) -> tuple[PH.Hung, list]:
    """The hung piece and its findings, the cast bail first."""
    if bail == "flat_ring":
        return _flat_ring(man, chain_width, karat)
    if bail == "drop_eye":
        eye_d, wire = F.RULES["drop_eye"]
        hung = PH.hang(man, "jump_ring", chain_width=chain_width, karat=karat,
                       inner_d=F.bail_opening(chain_width, eye_d), wire=wire)
        ring_dims, line = hung.dims.pop("jump_ring"), dict(hung.bought[0])
        ring = F.Finding("jump ring", "jump_ring", False, ring_dims, line.pop("solid"), bought=line)
        return hung, [F.Finding("drop eye", "drop_eye", True, hung.dims, hung.bail), ring]
    hung = PH.hang(man, bail, chain_width=chain_width, karat=karat)
    return hung, [F.Finding(f"{bail} bail", f"{bail}_bail", True, hung.dims, hung.bail)]


def make_pendant(mesh, bail: str = "drop_eye", chain_width: float | None = None, chain_length: float = CHAIN_DEFAULT_MM,
                 karat: int = 18, repair: bool = True) -> Pendant:
    """bail: 'rabbit_ear' (GPD-0006, behind a stone head), 'flat_ring' (12#10010P, + bought jump ring),
    'drop_eye' (KOCANLı / 122: an eye in the face plane, + bought jump ring), 'hidden' (tube behind the head),
    'none' (the piece already has its eyes; only the chain is listed). A bail that cannot be attached raises."""
    if bail not in ("rabbit_ear", "flat_ring", "drop_eye", "hidden", "none"):
        raise ValueError(f"unknown bail {bail!r}")
    if isinstance(mesh, m3d.Manifold):
        man, rep = mesh, {"path": "manifold input"}
    else:
        man, rep = repaired(mesh) if repair else (S.trimesh_to_manifold(mesh), {})
    dims, found, notes = {"bail": bail}, [], []
    if bail != "none":
        hung, found = _hang(man, bail, chain_width, karat)
        man, notes = hung.metal, hung.report
        dims |= {"attachment": hung.dims["anchor"], "tilt_deg": hung.tilt_deg}
    bought = [f.bought for f in found if not f.cast] + [chain_note(chain_length, chain_width, karat)]
    pieces = man.decompose()
    if len(pieces) > 1:
        notes.append(f"{len(pieces)} separate bodies in the piece (kept as separate cast parts)")
    dims |= {"volume_mm3": round(man.volume(), 2), "weight_g": F.weight_g(man.volume(), karat), "karat": karat,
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
    return C.analyse(str(stl_path), scale=1.0)  # our own STL: always mm (#89)


def to_trimesh(man: m3d.Manifold) -> trimesh.Trimesh:
    return S.manifold_to_trimesh(man)


def spec_meta(design: str, karat: int, bought: list, dims: dict, extra_notes=()) -> dict:
    """meta for export.deliver(): the ordered karat as an export metal key (export prints the weight per karat)
    and the bought findings, which are never in the cast STL, in the spec-sheet notes."""
    lines = [f"{b['item']}: {b['spec']} ×{b.get('qty', 1)}" for b in bought]
    notes = ("Bought, not cast: " + "; ".join(lines) + ". " if lines else "") + " ".join(extra_notes)
    return {"design": design, "metal": f"gold_{karat}k_yellow", "karat": karat, "notes": notes.strip(),
            "bought_findings": bought, "volume_mm3": dims.get("volume_mm3")}
