"""Bypass (toi-et-moi) rings with jaw heads rebuilt as clean CAD (launch gate #245: N4, block head.tension).

A bypass ring is one wire that runs once round the finger and a little further, so its two ends pass each other
over the top, offset along the finger. Each end carries a stone, held between two ridged jaws that grip its girdle
(the trade calls it a tension look; it is cast as a jaw head and closed by the setter, so it is not a spring
tension setting). Tripo melts the jaws into blobs and breaks the wire into pieces under the finger (N4's recorded
judgment: "shank broken into pieces", "tension jaws melted"), and the job's shank step only rebuilds a closed
band. A designer builds this ring from primitives, so this module does too: the Tripo mesh gives the wire's
width, the reading gives the stones.

Construction:
- the wire: a court section (superellipse, exponent WIRE_EXP), WIRE_W across × T radial, swept along a path that
  turns 360° + 2φ round the finger at the exact ordered ID; the ends sit at ±φ over the top, ±Δ/2 along the
  finger, and each arm runs diagonally over the top to the side of the ring, so the sides and the bottom are one
  centred band (N4's photo);
- T ≥ the karat's classic-shank minimum (engine/karat.py `shank_classic`: 1.7 in 18k, 2.35 in 22k): the
  wire is the whole ring's strength and a bypass is not a thin fashion band;
- the jaw head (per stone): a tapered base on the wire end and two jaws across the finger axis, JAW_T thick,
  their inner faces (stone − 2 × bite) apart, where bite = max(0.25, 0.1 × stone) (engine/seats.py ROW
  `tension_gap_ratio`: each end holds ≥ 0.1 × stone of the girdle). The jaws rise 0.6 over the girdle
  (ROW `tension_girdle_below_top`), so the table stands about flush with the jaw tops (the photo's low head).
  The stone body (+ seats RULES `cip_fit`) notches the girdle groove into the jaws and the pavilion into the
  base; a light hole (seats RULES `hole_ratio`) runs from the culet through to the finger;
- the culet stays CULET_OVER_BORE above the finger, which sets the girdle height on the wire;
- ridges across the jaw tops (RIDGE_W wide, RIDGE_D deep, RIDGE_PITCH apart): the photo's grooved jaws, never
  deeper than JAW_T − the karat bezel-wall floor;
- Δ (the ends' offset along the finger) clears the other arm's wire by END_CLEAR beside each head; φ puts the
  stones side by side over the top, STONE_SPREAD × stone apart round the ring.

    plan(spec)                                      → {'count', 'stone_group'} or None
    build(id_mm, stone_d, count, ...)               → (manifold in the job frame, export.Stone list, report)
    rebuild(mesh, spec, rec, finger_id, karat, st)  → (trimesh, [BypassSetting], report)   escalate region

Frame: the job's canonical frame (bore centre at the origin, finger axis Y, head +Z). Units: mm.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))

WIRE_W = 2.2            # across the finger: N4's reading ("polished round-ish wire ≈ 2.2 mm")
WIRE_W_RANGE = (1.8, 3.0)
WIRE_T = 1.8            # radial: the classic 18k shank top (CONVENTIONS); never under the karat minimum
WIRE_EXP = 2.5          # superellipse exponent of the court section (2 = ellipse, ∞ = rectangle)
JAW_T = 1.0             # jaw thickness along the finger
JAW_RISE = 0.6          # jaw top over the girdle (seats ROW tension_girdle_below_top)
BITE_MIN, BITE_RATIO = 0.25, 0.10
CULET_OVER_BORE = 0.45  # metal between the culet and the finger
BASE_UNDER_GIRDLE = 0.25
RIDGE_W, RIDGE_D, RIDGE_PITCH = 0.22, 0.18, 0.55
END_CLEAR = 0.6         # head to the other end's wire, along the finger
STONE_SPREAD = 1.6      # stone centre to stone centre round the ring, × the stone
OFFSET_MIN = 1.4        # the ends' offset along the finger, × the stone, at least (N4: about 1.45)
FLOOR_MARGIN = 0.05
SIMPLIFY_MM = 0.001        # as engine/pave_dome.py
PATH_STEPS = 720
SECTION_STEPS = 40


class NotBypass(ValueError):
    """The design is not a bypass ring with jaw-set stones at its ends."""


@dataclass
class BypassSetting:
    """What escalate.step_regions collects: `gems` are export.Stone solids; `stones` stays empty (the round seat
    frames of surface_pave)."""
    kind: str = "jaw"
    gems: list = field(default_factory=list)
    stones: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)


def plan(spec) -> dict | None:
    """{'count': 1|2, 'group': i} when the reading is a bypass ring (shank.bypass, ring.bypass or a toi-et-moi)
    whose stones are one or two round centres held at the ends (setting tension/bezel/bar, or head.tension), else
    None."""
    if spec is None or spec.piece.category != "ring" or not spec.stones:
        return None
    t = getattr(spec.piece, "type", None) or ""
    subs = getattr(spec.piece, "subtypes", None) or []
    sh = getattr(getattr(spec, "shank", None), "style", None)
    head = getattr(getattr(spec, "head", None), "style", None)
    if not (sh == "shank.bypass" or t == "ring.bypass" or "ring.toi_et_moi" in subs or t == "ring.toi_et_moi"):
        return None
    groups = [(i, g) for i, g in enumerate(spec.stones) if int(getattr(g, "count", 0) or 0) > 0]
    if len(groups) != 1:
        return None
    i, g = groups[0]
    if g.role != "centre" or str(getattr(g, "shape", "")).lower() != "round" or not 1 <= int(g.count) <= 2:
        return None
    setting = str(getattr(g, "setting", "")).lower()
    if not (setting in ("tension", "bezel", "bar") or head == "head.tension"):
        return None
    return {"count": int(g.count), "group": i}


def _floors(karat) -> dict:
    """The karat floors this ring is built over: the wire (classic shank), the jaw (bezel wall)."""
    try:
        import karat as K  # noqa: PLC0415
        k = int(str(karat).rstrip("k"))
        return {"wire": float(K.part_minimum("shank_classic", k)), "jaw": float(K.part_minimum("bezel_wall", k))}
    except Exception:  # pragma: no cover - karat tables missing
        return {"wire": 1.7, "jaw": 0.45}


def _gem_dims(d: float) -> dict:
    """Round brilliant proportions (engine/seats.py GEM): pavilion depth, girdle, crown height, table radius."""
    import seats as S  # noqa: PLC0415
    g = S.GEM
    pav = (d / 2) * math.tan(math.radians(g["pavilion_deg"]))
    crown = (d / 2) * (1 - g["table"]) * math.tan(math.radians(g["crown_deg"]))
    return {"pavilion": pav, "girdle": g["girdle"] * d, "crown": crown, "table_r": g["table"] * d / 2,
            "fit": S.RULES["cip_fit"], "hole_ratio": S.RULES["hole_ratio"]}


def _revolve(profile, segments: int = 96) -> m3d.Manifold:
    """A solid of revolution round local z from (r, z) points (counter-clockwise)."""
    return m3d.Manifold.revolve(m3d.CrossSection([[(float(r), float(z)) for r, z in profile]]), segments)


def stone_body(d: float, z_girdle: float, hole_depth: float) -> m3d.Manifold:
    """The cast-in-place cutter in the head's local frame: the stone grown by the seat fit, with the girdle bottom at
    z_girdle, a light hole from the pavilion down to −hole_depth, and the table cleared 1 mm above."""
    k = _gem_dims(d)
    r = d / 2 + k["fit"] / 2
    rt = k["table_r"] + k["fit"] / 2
    r_h = k["hole_ratio"] * d / 2
    pav_deg = math.degrees(math.atan2(k["pavilion"], d / 2))
    z_h = z_girdle - (r - r_h) * math.tan(math.radians(pav_deg))
    zc = z_girdle + k["girdle"]
    bottom = min(-hole_depth, z_h - 0.01)
    return _revolve([(0, bottom), (r_h, bottom), (r_h, z_h), (r, z_girdle), (r, zc), (rt, zc + k["crown"]),
                     (rt, zc + k["crown"] + 1.0), (0, zc + k["crown"] + 1.0)])


def _box(x0, x1, y0, y1, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def jaw_head(d: float, wire_w: float, wire_t: float, karat=18, ridges: bool = True):
    """One jaw head in its local frame: origin on the wire's outer surface under the stone centre, z radial out,
    x along the wire, y along the finger. Returns (manifold, info) with the girdle height and the head's half
    width along the finger."""
    k = _gem_dims(d)
    fl = _floors(karat)
    jaw = max(JAW_T, fl["jaw"] + RIDGE_D + FLOOR_MARGIN)
    bite = max(BITE_MIN, BITE_RATIO * d)
    gap = d - 2 * bite
    z_culet = -(wire_t - CULET_OVER_BORE)
    z_g = z_culet + k["pavilion"]                      # girdle bottom
    z_top = z_g + k["girdle"] / 2 + JAW_RISE
    half_y = gap / 2 + jaw
    L = d                                              # jaws as long as the stone (N4)
    z_b = z_g - BASE_UNDER_GIRDLE
    # the tapered base: the jaws' footprint at the girdle, the wire's section lower down
    top = [(sx * L / 2, sy * half_y, z_b) for sx in (-1, 1) for sy in (-1, 1)]
    bot = [(sx * L * 0.45, sy * wire_w * 0.45, -wire_t * 0.75) for sx in (-1, 1) for sy in (-1, 1)]
    base = m3d.Manifold.hull_points(np.array(top + bot, dtype=float))
    jaws = [_box(-L / 2, L / 2, s * gap / 2 if s > 0 else -half_y, half_y if s > 0 else -gap / 2, z_b, z_top)
            for s in (1, -1)]
    head = m3d.Manifold.batch_boolean([base] + jaws, m3d.OpType.Add)
    # the slot over the girdle between the jaws (the base's corners outside the round stone go)
    head = head - _box(-L, L, -gap / 2, gap / 2, z_g, z_top + 1.0)
    head = head - stone_body(d, z_g, wire_t + 1.0)
    n_ridges = 0
    if ridges:
        depth = min(RIDGE_D, jaw - fl["jaw"] - FLOOR_MARGIN)
        if depth > 0.05:
            n = max(2, int(L / RIDGE_PITCH))
            xs = [(i - (n - 1) / 2) * RIDGE_PITCH for i in range(n)]
            cuts = [_box(x - RIDGE_W / 2, x + RIDGE_W / 2, -half_y - 1, half_y + 1, z_top - depth, z_top + 1)
                    for x in xs if abs(x) + RIDGE_W / 2 < L / 2 - 0.15]
            if cuts:
                head = head - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)
                n_ridges = len(cuts)
    info = {"z_girdle": z_g, "z_top": z_top, "half_y": half_y, "gap": gap, "bite": bite, "jaw": jaw,
            "length": L, "ridges": n_ridges, "jaw_rise": JAW_RISE}
    return head, info


def _smoothstep(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def wire_path(r_c: float, phi: float, delta: float, steps: int = PATH_STEPS):
    """Centre line of the wire, the job frame: θ from +φ down through the back to −(360° + φ) (θ = 0 at +Z, turning
    towards +X). Each arm runs from its end (y = ±Δ/2) diagonally over the top to the side of the ring (y = 0), as
    on N4's photo; the sides and the bottom are one centred band. Returns (points (n, 3), θ (n,))."""
    th = np.linspace(phi, -(2 * math.pi + phi), steps)
    a = phi - th                                        # 0 → 2π + 2φ
    span = 2 * math.pi + 2 * phi
    run = phi + math.pi / 2                             # an end to the side of the ring
    y = delta / 2 * (1 - _smoothstep(a / run)) - delta / 2 * _smoothstep((a - (span - run)) / run)
    pts = np.stack([r_c * np.sin(th), y, r_c * np.cos(th)], axis=1)
    return pts, th


def end_clearance(r_c: float, phi: float, delta: float, half_y: float, wire_w: float, half_len: float) -> float:
    """The smallest gap along the finger between a head (centred at y = Δ/2, θ = φ, ±half_len round the ring) and
    the other arm's wire passing beside it."""
    pts, th = wire_path(r_c, phi, delta)
    th_b = th - (-(2 * math.pi))                        # the second turn over the top, back in (−π, π]
    near = (np.abs(th_b - phi) <= half_len / r_c) & (th < -math.pi)
    if not near.any():
        return float("inf")
    return float(np.min((delta / 2 - half_y) - (pts[near, 1] + wire_w / 2)))


def sweep(pts: np.ndarray, th: np.ndarray, w: float, t: float, exp: float = WIRE_EXP,
          n_sec: int = SECTION_STEPS) -> m3d.Manifold:
    """The court section swept along the path, capped at both ends. The section's radial axis stays radial, so its
    inner face sits exactly at r_c − t/2 under the finger."""
    ang = np.linspace(0, 2 * math.pi, n_sec, endpoint=False)
    cu, su = np.cos(ang), np.sin(ang)
    u = np.sign(cu) * np.abs(cu) ** (2 / exp) * t / 2     # radial
    v = np.sign(su) * np.abs(su) ** (2 / exp) * w / 2     # across the wire
    radial = np.stack([np.sin(th), np.zeros_like(th), np.cos(th)], axis=1)
    tang = np.gradient(pts, axis=0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    side = np.cross(radial, tang)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    verts = (pts[:, None, :] + u[None, :, None] * radial[:, None, :] + v[None, :, None] * side[:, None, :])
    n = len(pts)
    V = np.vstack([verts.reshape(-1, 3), pts[0], pts[-1]])
    faces = []
    for i in range(n - 1):
        a0, a1 = i * n_sec, (i + 1) * n_sec
        for j in range(n_sec):
            j1 = (j + 1) % n_sec
            faces += [(a0 + j, a1 + j, a1 + j1), (a0 + j, a1 + j1, a0 + j1)]
    c0, c1 = n * n_sec, n * n_sec + 1
    last = (n - 1) * n_sec
    for j in range(n_sec):
        j1 = (j + 1) % n_sec
        faces += [(c0, j1, j), (c1, last + j, last + j1)]
    tm = trimesh.Trimesh(V, np.array(faces, dtype=np.int64), process=False)
    trimesh.repair.fix_normals(tm)  # one consistent winding, outward
    return m3d.Manifold(m3d.Mesh(vert_properties=V.astype(np.float32),
                                 tri_verts=np.asarray(tm.faces).astype(np.uint32)))


def _frame(theta: float, y: float, r: float) -> np.ndarray:
    """4×4: the head's local frame (x along the wire, y the finger, z radial) placed at angle θ, radius r."""
    zr = np.array([math.sin(theta), 0.0, math.cos(theta)])
    xr = np.array([math.cos(theta), 0.0, -math.sin(theta)])
    yr = np.array([0.0, 1.0, 0.0])
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = xr, yr, zr, zr * r + yr * y
    return M


def _place(man: m3d.Manifold, M: np.ndarray) -> m3d.Manifold:
    return man.transform(M[:3, :4].tolist())


def build(id_mm: float, stone_d: float, count: int = 2, *, wire_w: float = WIRE_W, wire_t: float | None = None,
          karat=18, material: str = "diamond", ridges: bool = True):
    """The bypass ring. Returns (manifold in the job frame, export.Stone list, report)."""
    import export as X  # noqa: PLC0415
    if count not in (1, 2) or stone_d <= 0:
        raise NotBypass("a bypass ring carries one or two stones of a positive size")
    fl = _floors(karat)
    T = max(wire_t or WIRE_T, fl["wire"] + FLOOR_MARGIN)
    W = float(np.clip(wire_w, *WIRE_W_RANGE))
    r_in = id_mm / 2
    r_c = r_in + T / 2
    r_o = r_in + T
    head, info = jaw_head(stone_d, W, T, karat, ridges)
    phi = (STONE_SPREAD * stone_d / 2) / r_o
    delta = max(info["half_y"] + W / 2 + END_CLEAR, OFFSET_MIN * stone_d)
    while end_clearance(r_c, phi, delta, info["half_y"], W, info["length"] / 2) < END_CLEAR:
        delta += 0.05                                   # the arm runs diagonally past the other head
    pts, th = wire_path(r_c, phi, delta)
    wire = sweep(pts, th, W, T)
    ends = [(phi, delta / 2), (-phi, -delta / 2)][:count]
    heads = [_place(head, _frame(a, y, r_o)) for a, y in ends]
    if count == 1:  # the plain end: a rounded cap, so the wire does not end on a cut face
        heads.append(m3d.Manifold.sphere(min(W, T) / 2 * 1.02, 48).scale([1.0, W / min(W, T), T / min(W, T)])
                     .translate([float(v) for v in pts[-1]]))
    body = m3d.Manifold.batch_boolean([wire] + heads, m3d.OpType.Add)
    # the finger stays clear: nothing of a head inside the bore
    bore = m3d.Manifold.cylinder(40.0, r_in, r_in, 256).rotate([90, 0, 0]).translate([0, 20.0, 0])
    body = body - bore
    # the light holes go through the wire to the finger, after the heads are on it
    holes = [_place(stone_body(stone_d, info["z_girdle"], T + 1.0), _frame(a, y, r_o)) for a, y in ends]
    body = body - m3d.Manifold.batch_boolean(holes, m3d.OpType.Add)
    # collapse the booleans' µm slivers: an STL's float32 vertices would pinch them into non-manifold edges
    body = body.simplify(SIMPLIFY_MM)
    gems = []
    k = _gem_dims(stone_d)
    for a, y in ends:
        M = _frame(a, y, r_o)
        pos = M[:3, :3] @ np.array([0.0, 0.0, info["z_girdle"] + k["girdle"] / 2]) + M[:3, 3]
        gems.append(X.Stone("round", (float(stone_d),), tuple(float(v) for v in pos), tuple(float(v) for v in M[:3, 2]),
                            "jaw", x_axis=tuple(float(v) for v in M[:3, 0]), material=material))
    rep = {"region": "bypass", "stones": count, "stone_mm": round(stone_d, 3), "id_mm": round(id_mm, 3),
           "wire_mm": [round(W, 3), round(T, 3)], "wire_floor_mm": fl["wire"], "jaw_mm": round(info["jaw"], 3),
           "jaw_floor_mm": fl["jaw"], "bite_mm": round(info["bite"], 3), "jaw_gap_mm": round(info["gap"], 3),
           "jaw_rise_mm": info["jaw_rise"], "ridges_per_jaw": info["ridges"], "offset_mm": round(delta, 3),
           "end_clearance_mm": round(end_clearance(r_c, phi, delta, info["half_y"], W, info["length"] / 2), 3),
           "spread_deg": round(math.degrees(2 * phi), 2), "turn_deg": round(360 + math.degrees(2 * phi), 1),
           "volume_mm3": round(body.volume(), 2), "solid": body.status() == m3d.Error.NoError,
           "bodies": len(body.decompose())}
    return body, gems, rep


def _measure_width(mesh, r_in: float) -> float | None:
    """The Tripo wire's width along the finger under the finger (the bottom quarter of the ring)."""
    try:
        v = np.asarray(mesh.vertices)
    except AttributeError:
        return None
    if len(v) < 10:
        return None
    low = v[(v[:, 2] < -0.7 * r_in) & (np.abs(v[:, 0]) < 0.25 * r_in)]
    if len(low) < 20:
        return None
    return float(np.percentile(low[:, 1], 99) - np.percentile(low[:, 1], 1))


def rebuild(mesh, spec, rec, finger_id: float, karat=18, stone_type: str = "diamond"):
    """escalate region: the whole ring rebuilt as a clean bypass at the ordered ID. Returns (trimesh,
    [BypassSetting], report)."""
    p = plan(spec)
    if p is None:
        raise NotBypass("the design is not a bypass ring with one or two round stones at its ends")
    if finger_id is None:
        raise NotBypass("no ordered finger ID")
    e = rec.stones[p["group"]] if rec is not None and len(rec.stones) > p["group"] else None
    if e is None:
        raise NotBypass("no recommended stone size")
    d = float(e["size"]["width"])
    w = _measure_width(mesh, finger_id / 2)
    man, gems, rep = build(finger_id, d, p["count"], wire_w=w if w is not None else WIRE_W, karat=karat,
                           material=stone_type)
    rep["tripo_width_mm"] = None if w is None else round(w, 3)
    m = man.to_mesh()
    out = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3].astype(np.float64),
                          np.asarray(m.tri_verts).astype(np.int64), process=False)
    return out, [BypassSetting(gems=gems, meta={"report": rep})], rep
