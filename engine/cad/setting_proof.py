"""The checks a setting must pass, on the file the caster gets: the head stands on a plain ring, the ring is written as
STL and read back, and the re-loaded mesh is measured: one casting, every stone through cad.quality.stone_checks
(held all round, not lifting out, no metal in it) and the gauges through cad.quality.gauge_check (castability).

    problems(part or assembly) -> []  when it passes, else one line per fault, naming the place and the number against its bar

Debugging: proof_mesh(part) is the ring as delivered and its stones; export it and look."""
from __future__ import annotations

import io

import manifold3d as m3d
import numpy as np
import trimesh

import seats
from cad import heads as H, quality as Q
from cad.types import Assembly, Part

R_IN = 8.66             # mm: US 7
BAND_W, BAND_T = 2.4, 1.9
SINK = 0.35             # mm the head's foot reaches into the band


def _band(width: float) -> m3d.Manifold:
    section = m3d.CrossSection.square((BAND_T, width), True).offset(-0.4, m3d.JoinType.Round).offset(
        0.4, m3d.JoinType.Round, 2.0, 48)
    return m3d.Manifold.revolve(section.translate((R_IN + BAND_T / 2, 0)), 192).rotate((90, 0, 0))


def proof_mesh(part: Part, band_w: float = BAND_W):
    """(the metal of a plain ring carrying `part`, as re-read from STL; its stones)."""
    box = part.shape.bounding_box()
    foot, reach = box[2], 0.5 * H.FOOT_SCALE * (box[3] - box[0])  # the band falls away under a wide head's feet
    if part.meta.get("size"):  # a claw's tip overhanging the stone's end touches no band: it sinks nothing
        reach = min(reach, 0.5 * H.FOOT_SCALE * (part.meta["size"][0] + 0.5))
    if part.meta.get("saddle_r"):  # its foot already follows the band: it stands by its foot at the top
        foot, reach = part.meta["basket_z"], 0.0
    frame = np.eye(4)
    frame[2, 3] = R_IN + BAND_T - SINK - reach ** 2 / (2 * (R_IN + BAND_T)) - foot
    asm = Assembly()
    asm.add(Part("shank", "shank", _band(band_w)), H.place(part, frame))
    return _exported(asm)


def _exported(asm: Assembly):
    stl = io.BytesIO(asm.to_mesh().export(file_type="stl"))
    return trimesh.load(stl, file_type="stl"), asm.stones()


def problems(what, karat: int = 18) -> list[str]:
    """what: a head Part (stood on the plain ring) or a whole Assembly (checked as it is)."""
    mesh, stones = _exported(what) if isinstance(what, Assembly) else proof_mesh(what)
    metal = seats.trimesh_to_manifold(mesh)
    if metal.is_empty() or metal.status() != m3d.Error.NoError:
        return ["the exported STL is not a closed solid"]
    out = []
    bodies = [b.volume() for b in metal.decompose() if b.volume() > 0.02]
    if len(bodies) != 1:
        out.append(f"{len(bodies)} loose bodies, not one casting")
    out += Q.stone_checks(metal, stones, expected=len(stones))["problems"]
    gauges = Q.gauge_check(mesh, kind="ring", karat=karat, stones=stones)
    return out + [Q.reject_text(r) for r in gauges["rejects"]] + ([] if gauges["pass"] or gauges["rejects"]
                                                                  else [f"gauges fail: {gauges['failing']}"])
