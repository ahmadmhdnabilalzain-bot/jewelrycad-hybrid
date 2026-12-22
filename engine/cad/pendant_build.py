"""A pendant's design intent (cad.pendant_intent) -> the assembly of its parts. cad.plan.build hands pendants here."""
from __future__ import annotations

import time

import manifold3d as m3d
import numpy as np

from cad import pendants as PD
from cad import plan as CP
from cad.types import Assembly, Part

TEMPLATES = ("pendant.", "bail.")
SETTING_SINK_MM = 0.3  # a pendant's head stands this deep in the face it sits on
MAX_EDGE_WIRE_MM = 0.095  # wire work: under detail_metrics.PRINTER's 0.1 mm detail edge (plan.to_mesh)


def handles(d: dict) -> bool:
    return any(e["template"].startswith(TEMPLATES) for e in d["elements"])


AXES = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}


def _outline_of(p: dict):
    return PD.outline(p.get("outline", "teardrop"), float(p["length"]), float(p["width"]),
                      points=p.get("points"), asym=float(p.get("asym", 0.0)), curl=float(p.get("curl", 0.0)))


def build(d: dict, karat: int, t0: float) -> tuple[Assembly, dict]:
    """A pendant from its intent (cad.pendant_intent): the body (rods, plate or openwork on an outline, an outer
    rail), bent when the intent says so, then its bail and a centre stone's head. Frame: hanging along +Y, face XY,
    front +Z (findings.py)."""
    report: list = []
    asm = Assembly(meta={"intent": {"piece": d.get("piece"), "id_mm": None, "karat": karat,
                                    "symmetry": d.get("symmetry")}, "kind": "pendant"})
    els = d["elements"]
    body_parts, outline, bend_r, bend_x0 = [], None, None, 0.0
    for e in els:  # the body first; its bail and head below, on the finished body
        tp, p, name = e["template"], dict(e.get("params") or {}), e["name"]
        if tp == "pendant.rods":
            if p.get("structure", "hyperboloid") != "hyperboloid":
                raise CP.PlanGap(f"no builder for rod structure {p.get('structure')!r}")
            man, dims = PD.hyperboloid(int(p.get("n", 15)), float(p.get("d", 2.0)), p.get("length"),
                                       float(p.get("tilt_deg", 33.0)), p.get("waist_r"),
                                       axis=AXES[p.get("axis", "X")])
        elif tp == "pendant.plate":
            outline = _outline_of(p)
            man = PD.plate(outline, float(p.get("thickness", 1.2)))
            dims = {"outline": p.get("outline"), "thickness": p.get("thickness", 1.2)}
            bend_r = p.get("bend_r") or bend_r
        elif tp == "pendant.openwork":
            outline = _outline_of(p)
            man, dims = PD.openwork(outline, float(p.get("rim_d", 0.65)), p.get("fill"), p.get("vein"))
            bend_r, bend_x0 = p.get("bend_r") or bend_r, float(p.get("bend_x0", 0.0))
        elif tp == "pendant.rail":
            if outline is None:
                raise CP.PlanGap("a rail needs the body's outline")
            man, dims = PD.rail(outline, p["start"], p["end"], float(p.get("gap", 3.4)), float(p.get("d", 1.6)),
                                int(p.get("spokes", 6)), float(p.get("spoke_d", 0.9)), p.get("side", "left"))
        elif tp in ("bail.loop", "bail.jump_ring", "bail.tube", "pendant.setting"):
            continue
        else:
            raise CP.PlanGap(f"no builder for {tp} ({name})")
        asm.add(Part(name, "ornament", man, meta=dims))
        body_parts.append(man)
        report.append({"element": name, "built": f"{tp}: {dims}"})
    if not body_parts:
        raise CP.PlanGap("a pendant needs a body")
    if any(e["template"] == "pendant.openwork" for e in els):
        asm.meta["max_edge_mm"] = MAX_EDGE_WIRE_MM  # wire work: see to_mesh
    if bend_r:  # the face curved onto a cylinder (KOCANLi is cupped about its long axis)
        for part in asm.parts:
            part.shape = PD.bend(part.shape, float(bend_r), bend_x0)
        body_parts = [p_.shape for p_ in asm.parts]
        report.append({"element": "body", "built": f"bent onto R {bend_r} about the vertical axis"})
    body = PD.union(body_parts)
    for e in els:
        tp, p, name = e["template"], dict(e.get("params") or {}), e["name"]
        if tp.startswith("bail."):
            # on the body itself: a rail beside it (KOCANLi) may stand higher than the leaf's stem
            ref = next((q.shape for q in asm.parts if q.name == "body"), body)
            anchor = _anchor(ref, p.get("anchor", "top"))
            if tp == "bail.tube":
                man, dims = PD.tube_bail(anchor, p.get("chain_width"), float(p.get("wall", 0.8)),
                                         float(p.get("length", 4.0)), p.get("where", "top"))
                asm.add(Part(name, "finding", man, meta=dims))
            else:
                idd, wire = PD.bail_size(p.get("chain_width"), p.get("inner_d"), p.get("wire"))
                man, dims = PD.loop_bail(anchor, idd, wire, p.get("plane", "face"), p.get("post"))
                asm.add(Part(name, "finding", man, meta=dims))
                jr = p.get("jump_ring")
                if tp == "bail.jump_ring" and jr:
                    jman, jd = PD.jump_ring(dims, float(jr.get("inner_d", 2.2)), max(PD.BAIL_WIRE_MIN, float(jr.get("wire", 0.8))))
                    jd["gap_to_loop"] = round(float(man.min_gap(jman, 2.0)), 3)
                    jd["cast"] = bool(jr.get("cast", False))
                    if jd["cast"]:
                        asm.add(Part(f"{name}_jump_ring", "finding", jman, meta=jd))
                    else:
                        asm.meta.setdefault("bought", []).append({"item": "jump ring", "spec": f"ID {jd['id']} × wire "
                                                                  f"{jd['wire']} mm", "qty": 1, "solid": jman})
                    dims["jump_ring"] = {k: v for k, v in jd.items() if k != "solid"}
            report.append({"element": name, "built": f"{tp}: {dims}"})
        elif tp == "pendant.setting":
            asm.add(_setting(p, body, karat, name))
            report.append({"element": name, "built": f"{tp}: {p.get('setting')} {p.get('shape')} {p.get('size_mm')}"})
    asm.meta["report"] = report
    asm.meta["seconds"] = round(time.time() - t0, 1)
    asm.meta["expected_bodies"] = (d.get("expect") or {}).get("bodies", 1)
    return asm, {"report": report, "parts": [q.name for q in asm.parts], "stones": len(asm.stones()),
                 "seconds": asm.meta["seconds"]}


def _anchor(man, how: str) -> np.ndarray:
    """Where a finding meets the body: 'top_centre' (on the vertical centre line of the bounding box: the crossrod's
    waist between its splayed rods) or 'top' (the highest point: a leaf's stem)."""
    bb = np.asarray(man.bounding_box())
    if how == "top_centre":
        return PD.top_on_line(man, float((bb[0] + bb[3]) / 2))
    v = np.asarray(man.to_mesh().vert_properties)[:, :3]
    top = v[v[:, 1] >= v[:, 1].max() - 0.05]
    x = float(top[:, 0].mean())
    return PD.top_on_line(man, x)


def _setting(p: dict, body, karat: int, name: str) -> Part:
    """The centre stone's head on the pendant's face: its basket foot SETTING_SINK_MM into the body at the body's
    centre (cad.heads bezel / claw head)."""
    from cad import heads as H
    size = p.get("size_mm", 6.0)
    L, W = (size, size) if not isinstance(size, (list, tuple)) else (max(size), min(size))
    shape = p.get("shape", "round")
    part = (H.bezel_head(shape, L, W, karat=karat, name=name) if p.get("setting") == "bezel"
            else H.claw_head(shape, L, W, n_claws=int(p.get("prongs", 4)), karat=karat, name=name))
    lo = np.asarray(CP.robust_manifold(part.shape).bounding_box())[2]
    bb = np.asarray(body.bounding_box())
    M = np.eye(4)
    M[:3, 3] = [(bb[0] + bb[3]) / 2, (bb[1] + bb[4]) / 2, bb[5] - SETTING_SINK_MM - lo]
    return H.place(part, M)
