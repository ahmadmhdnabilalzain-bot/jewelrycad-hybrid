"""A pendant's design intent (cad.pendant_intent) -> the assembly of its parts: the pendant's row of cad.categories.

Order: the body (and a rail), bent when the intent says so; what sits on its face (a centre head, a pave field); then
the bail on the finished metal (cad.pendant_hang), which proves it is attached and hangs straight.
Frame: hanging along +Y, face XY, front +Z (findings.py). Every failure is a PlanGap naming the element and number.
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np

import export as E
import seats
from cad import locket as LK
from cad import pendant_forms as PF
from cad import pendant_hang as PH
from cad import pendants as PD
from cad import plan as CP
from cad.types import Assembly, Part, Ref

SETTING_SINK_MM = 0.3      # a head stands this deep in the face it sits on
FACE_PROBE_R_MM = 0.5      # the face under a centre stone is read over a disc this wide
MAX_EDGE_WIRE_MM = 0.095   # wire work: under detail_metrics.PRINTER's 0.1 mm detail edge (plan.to_mesh)
PAVE_MIN_D_MM = 0.8        # CONVENTIONS §3: no melee under 0.8 mm
PAVE_MARGIN_MM = 0.5       # metal left between a field and the body's edge
HEAD_TURN_Z = 90.0         # cad.heads lays a fancy stone's length along x (a pear's point +x): hang it along +Y
# length / width of an elongated cut given one size (trade-standard proportions)
CUT_ASPECT = {"oval": 1.4, "pear": 1.55, "marquise": 2.0, "emerald": 1.4, "radiant": 1.25, "baguette": 2.0}
AXES = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}


def build(d: dict, ref: Ref | None, karat: int) -> Assembly:
    """The pendant's parts (cad.categories), each named after its element."""
    report: list = []
    asm = Assembly(meta={"report": report, "kind": "pendant"})
    elements = [(e["template"], dict(e.get("params") or {}), e["name"]) for e in d["elements"]]
    outline, bend = None, None
    for tp, p, name in elements:
        if tp.startswith("bail.") or tp in ("pendant.setting", "pendant.pave"):
            continue  # on the finished body, below
        if tp == "pendant.head":
            asm.add(*_head_parts(p, karat, name))
            report.append({"element": name, "built": f"{tp}: {p.get('setting')} {p.get('shape')} {p.get('size_mm')}"})
            continue
        if tp == "pendant.form" and p["kind"] == "locket":
            if any(t in ("pendant.setting", "pendant.pave", "pendant.head") for t, _, _ in elements):
                raise CP.PlanGap(f"{name}: stones on a locket's lid are not built")
            report.append({"element": name, "built": f"{tp}: {_locket(asm, p, karat, name)}"})
            continue
        if tp == "pendant.rail" and outline is None:
            raise CP.PlanGap(f"{name}: a rail needs the body's outline")
        man, dims, out = _solid(tp, p, name, outline, ref)
        outline = out if out is not None else outline
        bend = (float(p["bend_r"]), float(p.get("bend_x0", 0.0))) if p.get("bend_r") else bend
        asm.add(Part(name, "ornament", man, meta=dims))
        report.append({"element": name, "built": f"{tp}: {dims}"})
    if not asm.parts:
        raise CP.PlanGap("a pendant needs a body")
    if any(tp == "pendant.openwork" or p.get("pierced") for tp, p, _ in elements):
        asm.meta["max_edge_mm"] = MAX_EDGE_WIRE_MM
    if bend:  # the face curved onto a cylinder (KOCANLi is cupped about its long axis)
        for part in asm.parts:
            part.shape = PD.bend(CP.robust_manifold(part.shape), *bend)
        report.append({"element": "body", "built": f"bent onto R {bend[0]} about the vertical axis"})
    heads: list[Part] = []  # the centre heads first: a pave field goes round them
    for tp, p, name in elements:
        if tp == "pendant.setting":
            parts = _setting(p, asm, karat, name)
            heads += parts
            asm.add(*parts)
            report.append({"element": name, "built": f"{tp}: {p.get('setting')} {p.get('shape')} {p.get('size_mm')}"})
    for tp, p, name in elements:
        if tp == "pendant.pave":
            part = _pave(p, asm.parts[0], heads, karat, name)
            asm.add(part)
            report.append({"element": name, "built": f"{tp}: {len(part.stones)} stones Ø {part.meta['stone_d']}"})
    for tp, p, name in elements:
        if tp.startswith("bail."):
            report.append({"element": name, "built": f"{tp}: {_bail(asm, tp[5:], p, karat, name)}"})
    if "hang_on" in asm.meta:
        _lay_apart(asm)
    return asm


def _lay_apart(asm: Assembly) -> None:
    """A locket's lid clear of its case, as the caster gets it: shut, the two would fuse in the mould. It moves
    straight to the front, so the balance on the chain reads as the shut locket's. The move is in meta["shut_mm"], for
    cad.locket.shut to undo."""
    lid = next(q for q in asm.parts if q.name == asm.meta["hang_on"].removesuffix("_case"))
    rest = [CP.robust_manifold(q.shape).bounding_box() for q in asm.parts if q is not lid]
    dz = max(b[5] for b in rest) - CP.robust_manifold(lid.shape).bounding_box()[2] + LK.LAY_MM
    lid.shape = CP.robust_manifold(lid.shape).translate([0.0, 0.0, float(dz)])
    asm.meta["shut_mm"] = float(dz)


def _locket(asm: Assembly, p: dict, karat: int, name: str) -> dict:
    """The lid and the case of a locket that opens (cad.locket), checked; the bail hangs the case."""
    try:
        it = LK.build(float(p["size"]), p.get("thickness"), p.get("outline") or "oval", karat)
    except ValueError as e:
        raise CP.PlanGap(f"{name}: {e}") from e
    if bad := LK.failures(it):
        raise CP.PlanGap(f"{name}: " + "; ".join(bad))
    dims = {"kind": "locket", "stone_xy": None, "face_z": float(it.lid.bounding_box()[5]),
            "cavity_mm3": round(it.cavity_mm3), "play_mm": LK.PLAY,
            "note": "two castings, laid apart in the file; fitted shut at the bench on the hinge pin; harden the case "
                    "after any soldering and before polishing: its snap is a leaf that must spring"}
    asm.add(Part(name, "ornament", it.lid, meta=dims), Part(f"{name}_case", "ornament", it.case))
    asm.meta.setdefault("bought", []).extend(it.bought)
    asm.meta["hang_on"] = f"{name}_case"
    return dims


def _solid(tp: str, p: dict, name: str, outline, ref):
    """(solid, dims, outline) of one body element."""
    if tp == "pendant.rods":
        if p.get("structure", "hyperboloid") != "hyperboloid":
            raise CP.PlanGap(f"{name}: no builder for rod structure {p.get('structure')!r}")
        man, dims = PD.hyperboloid(int(p.get("n", 15)), float(p.get("d", 2.0)), p.get("length"),
                                   float(p.get("tilt_deg", 33.0)), p.get("waist_r"), axis=AXES[p.get("axis", "X")])
        return man, dims, None
    if tp == "pendant.plate":
        out = _outline_of(p)
        return PD.plate(out, float(p.get("thickness", 1.2))), {"outline": p["outline"],
                                                               "thickness": p.get("thickness", 1.2)}, out
    if tp == "pendant.openwork":
        out = _outline_of(p)
        man, dims = PD.openwork(out, float(p.get("rim_d", 0.65)), p.get("fill"), p.get("vein"))
        return man, dims, out
    if tp == "pendant.rail":
        man, dims = PD.rail(outline, p["start"], p["end"], float(p.get("gap", 3.4)), float(p.get("d", 1.6)),
                            int(p.get("spokes", 6)), float(p.get("spoke_d", 0.9)), p.get("side", "left"))
        return man, dims, None
    if tp == "pendant.form":
        kw = {k: v for k, v in p.items() if k not in ("kind", "size", "thickness")}
        try:
            form = PF.build_form(p["kind"], size=float(p["size"]), thickness=p.get("thickness"), **kw)
        except ValueError as e:
            raise CP.PlanGap(f"{name}: {e}") from e
        return form.body, form.info, None
    if tp == "pendant.figure":
        return _figure(p, name, ref)
    raise CP.PlanGap(f"no builder for {tp} ({name})")


def _figure(p: dict, name: str, ref):
    """A sculpted body: the general body (brief 01, cad.freeform) rebuilt from the sketch at the pendant's size."""
    if ref is None or getattr(ref, "mesh", None) is None:
        raise CP.PlanGap(f"{name}: a sculpted pendant needs the 3D sketch (general body)")
    try:
        from cad import freeform as FF
        from cad import freeform_blemish
    except ImportError as e:
        raise CP.PlanGap(f"{name}: the general body (cad.freeform, brief 01) is not in this checkout") from e
    try:
        res = FF.build(ref.mesh, FF.Request(part="body", kind="pendant", size_mm=float(p["size"])))
    except FF.FreeformError as e:
        raise CP.PlanGap(f"{name}: {e}") from e
    # graded here, the figure alone: the bail and the stones' heads added later are exact CAD the sketch never had
    blemish = freeform_blemish.check(res.mesh, res.placed)
    if not blemish["pass"]:
        worst = blemish["worst"][0]
        raise CP.PlanGap(f"{name}: the rebuilt figure is not the sketch's shape: {blemish['bad_mm2']} mm2 of surface "
                         f"the sketch does not have, largest at {worst['at']}")
    if (gone := freeform_blemish.lost_mm2(res.mesh, res.placed)) > freeform_blemish.LOST_MM2:
        raise CP.PlanGap(f"{name}: the rebuilt figure is missing {gone:.0f} mm2 of the sketch's surface")
    return res.solid, {"path": "general body", **res.report, "blemish": blemish, "lost_mm2": round(gone, 2)}, None


def _outline_of(p: dict):
    if p.get("outline") == "square":
        half_w, half_l = float(p["width"]) / 2, float(p["length"]) / 2
        return np.array([[-half_w, -half_l], [half_w, -half_l], [half_w, half_l], [-half_w, half_l]])
    return PD.outline(p.get("outline", "teardrop"), float(p["length"]), float(p["width"]),
                      points=p.get("points"), asym=float(p.get("asym", 0.0)), curl=float(p.get("curl", 0.0)))


def _head_of(p: dict, karat: int, name: str) -> Part:
    """The centre stone's head (cad.heads), its length along +Y."""
    from cad import heads as H
    shape = p.get("shape", "round")
    L, W = _stone_dims(p)
    if p.get("setting") == "bezel":
        part = H.bezel_head(shape, L, W, karat=karat, name=name)
    else:
        part = H.claw_head(shape, L, W, n_claws=int(p.get("prongs", 4)), karat=karat, name=name)
    return H.place(part, _frame(0.0, 0.0, 0.0))


def _stone_dims(p: dict) -> tuple[float, float]:
    """The centre stone's (length, width). One size_mm is its WIDTH, as the reading measures a stone
    (design_spec.StoneGroup.size_rel: "stone width / size_ref"; pendant_size.from_stone), and the length follows the
    cut's ratio; a pair is the two dimensions themselves."""
    size = p.get("size_mm", 6.0)
    if isinstance(size, (list, tuple)):
        return float(max(size)), float(min(size))
    return float(size) * CUT_ASPECT.get(p.get("shape", "round"), 1.0), float(size)


def _frame(x: float, y: float, z: float) -> np.ndarray:
    a = math.radians(HEAD_TURN_Z)
    M = np.eye(4)
    M[:2, :2] = [[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]
    M[:3, 3] = [x, y, z]
    return M


def _head_parts(p: dict, karat: int, name: str) -> list:
    """A solitaire's whole body: the head, with its halo or its cluster stones."""
    from cad import heads as H
    style = p.get("setting")
    if style not in ("cluster", "halo"):
        return [_head_of(p, karat, name)]
    L, W = _stone_dims(p)
    if style == "cluster":
        melee = 0.55 * W
        # the ring's girdles touch the centre's: its points walk the centre outline grown by half a melee
        ring_xy, _ = H.outline(p["shape"], L, W, fill=True).walk(n=int(p.get("cluster_count", 6)), d=melee / 2,
                                                                 start=0.25)
        ring = [{"shape": "round", "W": melee, "L": melee, "x": float(x), "y": float(y)} for x, y in ring_xy]
        head = H.cluster_head([{"shape": p["shape"], "W": W, "L": L, "x": 0.0, "y": 0.0}] + ring,
                              karat=karat, name=name)
        return [H.place(head, _frame(0.0, 0.0, 0.0))]
    centre = _head_of({**p, "setting": "claw"}, karat, f"{name}_centre")
    return [centre, H.place(_halo(p, L, W, karat, name), _frame(0.0, 0.0, 0.0))]


def _halo(p: dict, L: float, W: float, karat: int, name: str) -> Part:
    """The halo with the reading's melee count: melee stepped down from the estimate until that many fit round the
    centre. When even the smallest do not, the short halo goes back and cad.plan names it."""
    from cad import heads as H
    count, d = p.get("melee_count"), p.get("melee_mm")
    while True:
        part = H.halo_head(p["shape"], L, W, melee_d=d, count=count, karat=karat, name=name)
        d = d or max(s.size_mm[0] for s in part.stones)
        if not count or len(part.stones) >= count or d <= PAVE_MIN_D_MM:
            return part
        d = max(PAVE_MIN_D_MM, d - 0.1)


def _setting(p: dict, asm: Assembly, karat: int, name: str) -> list:
    """The centre stone's head on the body's face, its foot SETTING_SINK_MM into the metal, never down to the back of a
    thin body (V02: a 0.3 lattice wire): at the point a named form gives for a stone (a key's bow), else the centre."""
    from cad import heads as H
    body = CP.union(asm)
    form = asm.parts[0].meta
    bb = np.asarray(body.bounding_box())
    if "stone_xy" in form:
        if form["stone_xy"] is None:
            raise CP.PlanGap(f"{name}: a {form['kind']} of this make has no face for a centre stone")
        x, y = form["stone_xy"]
    else:
        x, y = (bb[0] + bb[3]) / 2, (bb[1] + bb[4]) / 2
    probe = m3d.Manifold.cylinder(bb[5] - bb[2] + 2.0, FACE_PROBE_R_MM).translate([x, y, bb[2] - 1.0])
    under = body ^ probe
    if under.is_empty():
        raise CP.PlanGap(f"{name}: no metal under the centre stone at ({x:.1f}, {y:.1f})")
    parts = _head_parts(p, karat, name)
    lo = min(CP.robust_manifold(q.shape).bounding_box()[2] for q in parts)
    M = np.eye(4)
    back, face = under.bounding_box()[2], under.bounding_box()[5]
    M[:3, 3] = [x, y, max(face - SETTING_SINK_MM, back + PD.HEAD_BACK_CLEAR_MM) - lo]
    return [H.place(q, M) for q in parts]


def _field_points(face: m3d.CrossSection, pitch: float) -> np.ndarray:
    """Hex-packed points `pitch` apart inside the face, nearest the centre first."""
    lo_x, lo_y, hi_x, hi_y = face.bounds()
    cx, cy = (lo_x + hi_x) / 2, (lo_y + hi_y) / 2
    dy = pitch * math.sqrt(3) / 2
    pts = []
    for j in range(-int((hi_y - lo_y) / 2 / dy), int((hi_y - lo_y) / 2 / dy) + 1):
        for i in range(-int((hi_x - lo_x) / pitch), int((hi_x - lo_x) / pitch) + 1):
            x, y = cx + i * pitch + (pitch / 2 if j % 2 else 0.0), cy + j * dy
            dot = m3d.CrossSection.circle(0.01, 8).translate([x, y])
            if (dot - face).area() < 1e-9:
                pts.append((x, y))
    pts = np.asarray(pts).reshape(-1, 2)
    return pts[np.argsort(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy))]


def _footprint(parts: list[Part]) -> m3d.CrossSection:
    """What a head covers, seen from the front: the convex hull of its metal and its stones (no seat can be cut or
    set under either)."""
    solids = [CP.robust_manifold(q.shape) for q in parts]
    solids += [seats.trimesh_to_manifold(E.gem_mesh(s.to_export())) for q in parts for s in q.stones]
    return m3d.CrossSection.batch_boolean([s.project() for s in solids], m3d.OpType.Add).hull()


def _face(man: m3d.Manifold, face_z: float | None) -> tuple[float, m3d.CrossSection]:
    """(height, area) of the flat front face a field is set in. A named form states its face (face_z) and may stand a
    rim or beads over it, which the field stays off; any other body's face is its top."""
    top = float(man.bounding_box()[5]) if face_z is None else float(face_z)
    face = man.slice(top - 0.05)
    if face_z is not None:
        above = man.trim_by_plane((0.0, 0.0, 1.0), top + 0.05)
        if not above.is_empty():
            face = face - above.project()
    return top, face


def _pave(p: dict, body: Part, heads: list[Part], karat: int, name: str) -> Part:
    """A field of bead-set seats in the body's front face, round the centre heads: every stone of the reading, none
    dropped."""
    man = CP.robust_manifold(body.shape)
    top, face = _face(man, body.meta.get("face_z"))
    count, d = int(p["count"]), float(p["size_mm"])
    d = max(PAVE_MIN_D_MM, d)
    covered = _footprint(heads) if heads else None
    while True:
        inner = face.offset(-(d / 2 + PAVE_MARGIN_MM), m3d.JoinType.Round, 2.0, 48)
        if covered is not None:
            inner = inner - covered.offset(d / 2 + seats.RULES["pave_gap"], m3d.JoinType.Round, 2.0, 48)
        pts = _field_points(inner, seats.pave_pitch(d)) if not inner.is_empty() else np.zeros((0, 2))
        if len(pts) >= count:
            break
        if d <= PAVE_MIN_D_MM:
            raise CP.PlanGap(f"{name}: only {len(pts)} of {count} stones of Ø {d:g} fit the face"
                             f"{' beside the centre head' if heads else ''}: the pendant is too small")
        d = max(PAVE_MIN_D_MM, d - 0.05)
    stones = [{"shape": "round", "size_mm": [round(d, 2)], "position": [float(x), float(y), top],
               "direction": [0, 0, 1], "part": name} for x, y in pts[:count]]
    cutters, retainers, placed = CP.seat_stones(stones, name, karat)
    return Part(name, "setting", m3d.Manifold(), placed, cutters=cutters, retainers=retainers,
                meta={"stone_d": round(d, 2)})


def _bail(asm: Assembly, kind: str, p: dict, karat: int, name: str) -> dict:
    """The bail on the finished metal; its bought findings go to asm.meta['bought']."""
    placed = asm.stones()  # exact gem solids: the bail and its opening stay out of them
    gems = PD.union([seats.trimesh_to_manifold(E.gem_mesh(q.to_export())) for q in placed]) if placed else None
    on = asm.meta.get("hang_on")  # a locket's case: a bail on both halves would weld them shut
    metal = CP.robust_manifold(next(q.shape for q in asm.parts if q.name == on)) if on else CP.union(asm)
    try:
        hung = PH.hang(metal, kind, stones=gems, chain_width=p.get("chain_width"), karat=karat,
                       bridge=p.get("bridge", True), post=p.get("post"), inner_d=p.get("inner_d"), wire=p.get("wire"),
                       plane=p.get("plane", "side"))
    except ValueError as e:
        raise CP.PlanGap(f"{name}: {e}") from e
    for q in asm.parts if on else ():
        if q.name != on and not (CP.robust_manifold(q.shape) ^ CP.robust_manifold(hung.bail)).is_empty():
            raise CP.PlanGap(f"{name}: the bail runs into the {q.name}: the locket would not open")
    asm.add(Part(name, "finding", hung.bail, meta=hung.dims))
    asm.meta.setdefault("bought", []).extend(hung.bought)
    asm.meta["pivot"] = np.round(hung.pivot, 3).tolist()
    asm.meta["tilt_deg"] = round(float(hung.tilt_deg), 2)
    return {**hung.dims, "tilt_deg": asm.meta["tilt_deg"], "notes": hung.report}
