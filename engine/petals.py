"""Layered petals: parametric pavé blades stacked in rings with a castable gap (issue #73 item 4).

NOT ON ANY PATH (analysis/retired_path): only its test calls it, and its constants are one piece's (CB09). Check it on a
second piece before using it.

Tripo merges overlapping petals into one lump: on CB09 (a lotus of two stacked rings of eight pavé
petals, the back ring turned half a petal) the layers came back as flat plates and one leaf was lost
(judge PARTIAL). A petal is a small, regular part, so it is built, not repaired:

1. petal_blade: a pointed lens outline (half-width W/2 · sin(πx/L)^p, base and tip both pointed), a
   pavé field as a thin skin (SURFACE_RULES skin 0.6–0.9; the skin alone is what keeps the underside
   open, light and lit from below) and a polished rim standing proud of the field (0.5 wide). The blade is
   cupped across its width and curls up toward its tip.
2. flower: rings of blades around a hub, each ring with its own count, size, tilt (rise from the
   flower's plane), phase and height. stack_layers raises each upper ring until the clear gap to the
   ring under it is ≥ GAP_MIN (0.3: CONVENTIONS' minimum clearance that still casts open; closer
   petals fuse in the investment), measured outside the hub, where the rings must stay apart.
3. The pavé itself is surface_pave's job on each blade's field (a SurfaceRegion of the skin's top
   inside the rim); nothing here re-implements a seat.

Local frame: the flower's axis is +z, its plane z = 0, the hub at the origin; a blade lies along +x
with its field facing +z. mm throughout.

    rings = [Ring(8, 9.0, 4.2, tilt_deg=12), Ring(8, 7.5, 3.8, tilt_deg=28, phase_deg=22.5)]
    man, rep = flower(rings, hub_r=2.2)
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import manifold3d as m3d
import numpy as np

import surface_pave as sp

GAP_MIN = 0.3  # clear gap between stacked petal rings (CONVENTIONS: under 0.3 the investment bridges)
RIM = {"width": 0.5, "proud": 0.35}  # polished rim around a pavé field: 0.5 wide, standing above the skin
SKIN = sp.SURFACE_RULES["skin_range"][0]  # 0.6: the thinnest pavé skin the designers ship
TIP_P = 0.75  # outline exponent: < 1 fuller shoulders and a sharper tip (lotus); 1 a plain vesica
TIP_R = 0.3  # the lens's points are blunted to this half-width: a true point casts as a 0.38 "prong" under the 0.5
#              prong floor (castability on CB09, issue #190); 0.3 keeps every tip ≥ 0.6 across


@dataclass
class Ring:
    """One ring of petals: count, blade length and width, rise of the blade from the flower's plane,
    angular phase, and the blade's cup (edge rise across the width) and curl (tip rise)."""
    count: int
    length: float
    width: float
    tilt_deg: float = 15.0
    phase_deg: float = 0.0
    z: float = 0.0
    r0: float = 0.0  # radius of the blade's base (default: inside the hub, so every blade is held)
    cup: float = 0.5
    curl: float = 0.6
    skin: float = SKIN
    rim_w: float = RIM["width"]  # the photo's rim (CB09 reads ≈ 0.3: a thin polished line around the pavé)
    meta: dict = field(default_factory=dict)

    def to_json(self):
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in asdict(self).items() if k != "meta"}


def outline(length: float, width: float, p: float = TIP_P, n: int = 64) -> np.ndarray:
    """The blade's lens outline in its local plane (x along the blade, 0 → length), counter-clockwise."""
    x = length * (1 - np.cos(np.linspace(0, math.pi, n))) / 2  # denser at the points
    # blunt points: the half-width never drops under TIP_R, so each end is a 2·TIP_R edge, not a point (an
    # opening by offsets rounds them too, but leaves sliver vertices the export merges into open edges)
    y = np.maximum(width / 2 * np.sin(math.pi * x / length) ** p, TIP_R)
    lower = np.stack([x, -y], 1)  # base → tip along y < 0, then back along y > 0: counter-clockwise
    upper = np.stack([x[::-1], y[::-1]], 1)
    return np.vstack([lower[:-1], upper[:-1]])


def petal_blade(length: float, width: float, cup: float = 0.5, curl: float = 0.6, skin: float = SKIN,
                rim_w: float = RIM["width"], rim_proud: float = RIM["proud"], step: float = 0.25) -> m3d.Manifold:
    """One blade: the skin (pavé field) and a proud rim, cupped and curled. Base at the origin, along +x."""
    if width < 2 * rim_w + 0.6:
        raise ValueError(f"blade {width} mm wide leaves no field inside a {rim_w} rim")
    cs = m3d.CrossSection([outline(length, width)])
    blade = cs.extrude(skin) + (cs - cs.offset(-rim_w, m3d.JoinType.Round)).extrude(skin + rim_proud)
    blade = blade.refine_to_length(step)
    hw = width / 2

    def bend(v):
        v = np.array(v, float)
        v[:, 2] += cup * (v[:, 1] / hw) ** 2 + curl * (v[:, 0] / length) ** 2
        return v

    return blade.warp_batch(bend)


def place(blade: m3d.Manifold, ring: Ring, k: int) -> m3d.Manifold:
    """Blade k of the ring: base at r0, raised by the ring's tilt, turned to its angle, at the ring's z."""
    return (blade.rotate([0, -ring.tilt_deg, 0]).translate([ring.r0, 0, ring.z])
            .rotate([0, 0, ring.phase_deg + 360.0 * k / ring.count]))


def ring_solid(ring: Ring) -> m3d.Manifold:
    blade = petal_blade(ring.length, ring.width, ring.cup, ring.curl, ring.skin, rim_w=ring.rim_w)
    return m3d.Manifold.batch_boolean([place(blade, ring, k) for k in range(ring.count)], m3d.OpType.Add)


def _outside(man: m3d.Manifold, r: float) -> m3d.Manifold:
    return man - m3d.Manifold.cylinder(200, r, r, 96).translate([0, 0, -100])


def ring_gap(lower: m3d.Manifold, upper: m3d.Manifold, hub_r: float, reach: float = 1.0) -> float:
    """Clear gap between two rings outside the hub (+ 0.3, where the rings run into the hub and join), up to
    `reach` (farther reads as reach). Overlapping rings read 0 from a quick intersection: min_gap is slow
    while two meshes interpenetrate (every close pair is within reach)."""
    lo, up = _outside(lower, hub_r + 0.3), _outside(upper, hub_r + 0.3)
    if not (lo ^ up).is_empty():
        return 0.0
    return float(lo.min_gap(up, reach))


def stack_layers(rings: list[Ring], hub_r: float, gap: float = GAP_MIN, step: float = 0.05,
                 max_lift: float = 4.0) -> tuple[list[m3d.Manifold], list[dict]]:
    """Build the rings bottom (first) to top, raising each upper ring until it clears every ring below it
    by `gap`. Returns the ring solids and per-ring {z, lift, gap}."""
    solids, rows = [], []
    for ring in rings:
        lift = 0.0
        while True:
            s = ring_solid(ring)
            g = min([ring_gap(b, s, hub_r) for b in solids], default=math.inf)
            if g >= gap - 1e-6 or lift >= max_lift:
                break
            d = max(step, gap - g) if g > 0 else 2 * step  # overlapping: climb until apart, then close in
            ring.z += d
            lift += d
        solids.append(s)
        rows.append({"z": round(ring.z, 3), "lift": round(lift, 3), "gap": None if math.isinf(g) else round(g, 3)})
    return solids, rows


def flower(rings: list[Ring], hub_r: float = 2.0, hub_h: float | None = None,
           gap: float = GAP_MIN, flush: bool = False) -> tuple[m3d.Manifold, dict]:
    """Rings of petals stacked on a hub (the centre stone's head sits on it). Every blade's base runs into
    the hub, so the flower is one body; the rings stay ≥ gap apart outside it. flush: the hub's top meets
    the top ring's rim at the hub's edge, so the centre's settings sit down among the petals (the photo's
    lotus); otherwise it stands 0.4 over every ring."""
    for ring in rings:
        if ring.r0 == 0.0:
            ring.r0 = hub_r * 0.6
    solids, rows = stack_layers(rings, hub_r, gap)
    if flush:
        top = max(r.z + (hub_r - r.r0) * math.tan(math.radians(r.tilt_deg)) + r.skin + RIM["proud"] for r in rings)
    else:
        top = max(r.z for r in rings) + max(r.skin + RIM["proud"] for r in rings) + 0.4
    hub_h = hub_h if hub_h is not None else top + 0.6
    hub = m3d.Manifold.cylinder(hub_h, hub_r, hub_r * 0.85, 64).translate([0, 0, -0.6])
    man = m3d.Manifold.batch_boolean(solids + [hub], m3d.OpType.Add)
    rep = {"rings": [dict(r.to_json(), **row) for r, row in zip(rings, rows)], "hub_r": hub_r,
           "hub_h": round(hub_h, 3), "hub_top": round(hub_h - 0.6, 3), "bodies": len(man.decompose()), "genus": int(man.genus()),
           "volume_mm3": round(man.volume(), 2), "gap_min": gap}
    return man, rep


# --- Pavé per blade and the centre (issue #190) -----------------------------------------------------
# A blade's field is a SurfaceRegion of the built flower: the skin's top inside the rim, minus what a
# blade of a higher ring covers in the top view (no stone is set where nobody sees it, and a seat cutter
# under an upper blade would bite its underside across the 0.3 gap). surface_pave lays the stones,
# beads and seats on it; the cutters and pins are seats.py's. The centre is a prong-set round brilliant
# on the hub ringed by bezel-set melee (seats.prong_head + seats.collet_setting).

FIELD = {
    "rim_clear": 0.05,     # field edge inside the rim's inner edge (the round offset leaves a fillet there)
    "band": 0.15,          # |z − field top| that counts as the field (the rim stands 0.35 proud of it)
    "cover_margin": 0.3,   # top-view clearance to a blade above, beyond the stone's own radius
    "hub_margin": 0.3,     # field starts this far outside the hub
    "edge_add": 0.05,      # stone girdle to the field border: the rim is the border and holds the edge
    #                        row like a bezel edge (surface_pave's 0.35 is for a border with no rim)
    "bead_d": sp.SURFACE_RULES["bead_d_range"][1],  # 0.45, the top of the figurative bead range: at 0.8 melee
    #                        the 0.4 × D rule gives 0.35 beads, which left 0.35 webs between bead and seat that
    #                        castability reads as prongs under the 0.5 floor (CB09, #190); 0.45 passes
    "clearance": 0.2,      # cleared above the field: the blade is clean metal (nothing melted to clear),
    #                        and under the 0.3 ring gap so the cut never reaches the blade above
}
GRADE = {
    # Graded pavé along a blade (CB09, #223): the photo's petal sets two staggered stones across at its widest,
    # ≈ 0.45 × the field's width there (1.4 of 3.2 mm), smaller toward the tip and the base. A stone takes the
    # largest ladder size ≤ frac × the field's local width (half_width less the rim, both sides), floored at the
    # ladder's smallest. The ladder is a few calibrated melee steps, not every sieve: one zone per size, so a
    # long ladder would chop a blade into strips narrower than a stone.
    "frac": 0.46,
    # lattice rows tried per size (× pitch, across the blade): a seed on the blade's centreline sets one row of
    # stones down a field that holds two staggered rows, as the photo's petals have (#223; CB09's ten blades, flower
    # alone: 49 → 50 stones, a narrow flat strip 13 → 17, test_surface_pave)
    "row_offsets": (0.0, math.sqrt(3) / 4),
}
CENTRE = {
    "prong_clear": 0.3,    # centre prongs to the bezels' base (CONVENTIONS §5 casting clearance)
    "hub_add": 0.15,       # hub edge outside the bezels' centres
}


def blade_matrix(ring: Ring, k: int) -> np.ndarray:
    """4×4 blade-local → flower transform of blade k, the same motion as place()."""
    def rz(a):
        c, s = math.cos(a), math.sin(a)
        return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])

    def ry(a):
        c, s = math.cos(a), math.sin(a)
        return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1.0]])

    T = np.eye(4)
    T[:3, 3] = [ring.r0, 0, ring.z]
    return rz(math.radians(ring.phase_deg + 360.0 * k / ring.count)) @ T @ ry(math.radians(-ring.tilt_deg))


def _local(M: np.ndarray, p: np.ndarray) -> np.ndarray:
    Mi = np.linalg.inv(M)
    return p @ Mi[:3, :3].T + Mi[:3, 3]


def half_width(ring: Ring, x: np.ndarray, p: float = TIP_P) -> np.ndarray:
    """The blade outline's half-width at x along it (0 outside the blade)."""
    t = np.clip(x / ring.length, 0.0, 1.0)
    inside = (x >= 0) & (x <= ring.length)
    return np.where(inside, np.maximum(ring.width / 2 * np.sin(math.pi * t) ** p, TIP_R), 0.0)


def field_top(ring: Ring, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Height of the field (skin top) over the blade's local plane, after petal_blade's cup and curl."""
    return ring.skin + ring.cup * (y / (ring.width / 2)) ** 2 + ring.curl * (x / ring.length) ** 2


def covered(rings: list[Ring], i: int, p: np.ndarray, margin: float) -> np.ndarray:
    """Points of ring i under a blade of a higher ring in the top view (the blade's outline grown by margin)."""
    out = np.zeros(len(p), bool)
    for j in range(i + 1, len(rings)):
        for k in range(rings[j].count):
            q = _local(blade_matrix(rings[j], k), p)
            x = q[:, 0]
            inside = (x > -margin) & (x < rings[j].length + margin)
            out |= inside & (np.abs(q[:, 1]) < half_width(rings[j], x) + margin)
    return out


def graded_size(ring: Ring, k: int, ladder, frac: float = GRADE["frac"]):
    """Size field of blade k of a ring: f(points in the flower frame) → the calibrated Ø wanted there, from
    the blade's local field width (GRADE). ladder: the calibrated sizes allowed (seats.MELEE_MM steps)."""
    import seats
    lad = np.sort(np.asarray(ladder, float))
    bad = [d for d in lad if not np.isclose(seats.MELEE_MM, d).any()]
    if bad:
        raise ValueError(f"{bad} are not calibrated melee sizes (seats.MELEE_MM)")
    M = blade_matrix(ring, k)
    rim = ring.rim_w + FIELD["rim_clear"]

    def size_at(p):
        q = _local(M, np.atleast_2d(np.asarray(p, float)))
        w = 2 * np.maximum(half_width(ring, q[:, 0]) - rim, 0.0)
        i = np.searchsorted(lad, frac * w + 1e-9, side="right") - 1
        return lad[np.clip(i, 0, len(lad) - 1)]
    return size_at


def field_predicate(rings: list[Ring], i: int, k: int, hub_r: float, stone_d: float, keep_out=()):
    """f(points in the flower frame) → in blade k of ring i's visible pavé field. keep_out: (x, y, r) circles
    of the top view the field leaves to other settings (the centre's head, the bezels' base)."""
    ring, M = rings[i], blade_matrix(rings[i], k)
    rim = ring.rim_w + FIELD["rim_clear"]

    def pred(p):
        p = np.asarray(p, float)
        q = _local(M, p)
        x, y, z = q[:, 0], q[:, 1], q[:, 2]
        ok = (x > 0) & (x < ring.length) & (np.abs(y) < half_width(ring, x) - rim)
        ok &= np.abs(z - field_top(ring, x, y)) < FIELD["band"]
        ok &= np.hypot(p[:, 0], p[:, 1]) > hub_r + FIELD["hub_margin"]
        for cx, cy, r in keep_out:
            ok &= np.hypot(p[:, 0] - cx, p[:, 1] - cy) > r + stone_d / 2 + FIELD["edge_add"]
        if ok.any():
            ok[ok] &= ~covered(rings, i, p[ok], stone_d / 2 + FIELD["cover_margin"])
        return ok
    return pred


def pave_blades(flower_tm, rings: list[Ring], hub_r: float, stone_d: float, fill_sizes=None,
                min_area: float = 2.0, keep_out=(), bead_d: float | None = None,
                ladder=None) -> tuple[list, list[dict]]:
    """surface_pave on every blade's visible field of the built flower (a trimesh in the flower frame).
    ladder: calibrated sizes for graded pavé along each blade (graded_size); stone_d is then the ladder's
    smallest, the size the field predicate and the edge margin are set for. Returns the Settings and one
    report row per blade (ring, blade, field area, stones, sizes, beads)."""
    lad = None if ladder is None else sorted(float(d) for d in ladder)
    settings, rows = [], []
    for i, ring in enumerate(rings):
        for k in range(ring.count):
            M = blade_matrix(ring, k)
            up = M[:3, 2]
            row = {"ring": i, "blade": k}
            try:
                region = sp.SurfaceRegion(flower_tm, field_predicate(rings, i, k, hub_r, stone_d, keep_out),
                                          spacing=0.06, smooth=0.8, outward=up)
            except ValueError:  # the whole field is covered by the ring above
                rows.append(dict(row, field_mm2=0.0, stones=0))
                continue
            row["field_mm2"] = round(float(region.area), 2)
            if region.area < min_area:
                rows.append(dict(row, stones=0))
                continue
            # seeded at the field's most interior point, rows along the blade
            D = stone_d if lad is None else lad[-1]
            st = sp.surface_pave(region, D, skin=ring.skin, seat_depth=0.0, clearance=FIELD["clearance"],
                                 back="open", seed_dir=M[:3, 0], fill_sizes=fill_sizes,
                                 margin=D / 2 + FIELD["edge_add"],
                                 bead_d=FIELD["bead_d"] if bead_d is None else bead_d,
                                 size_at=None if lad is None else graded_size(ring, k, lad),
                                 row_offsets=GRADE["row_offsets"])
            r = st.meta["report"]
            rows.append(dict(row, stones=r["stones"], sizes=r["sizes"], beads=r["beads"],
                             open_back=r.get("open_back_or_through", 0)))
            if r["stones"]:
                settings.append(st)
    return settings, rows


def centre_layout(centre_d: float, bezel_d: float, n_prongs: int = 4) -> dict:
    """Radii of the centre cluster: the bezels' ring clears the centre's prongs by CENTRE['prong_clear'];
    the hub reaches just past the bezels' base."""
    import seats
    pd = seats.prong_diameter(centre_d)
    prong_out = centre_d / 2 + pd * (1 - seats.RULES["prong_girdle_overlap"])
    od = bezel_d + seats.RULES["collet_od_add"]
    ring_r = prong_out + CENTRE["prong_clear"] + od / 2
    # the hub carries the centre head and the bezels' inner half; their outer half stands on the blades' bases,
    # and the blades' pavé runs in between the bezels (the photo's lotus)
    return {"prong_d": pd, "bezel_od": od, "bezel_ring_r": ring_r, "hub_r": ring_r + CENTRE["hub_add"],
            "head_r": prong_out, "n_prongs": n_prongs}


def centre_keep_out(lay: dict, n_bezels: int, phase_deg: float = 0.0) -> list[tuple]:
    """Top-view circles of the centre cluster: the centre head and each bezel's base."""
    out = [(0.0, 0.0, lay["head_r"] + CENTRE["prong_clear"])]
    for k in range(n_bezels):
        a = math.radians(phase_deg + 360.0 * k / n_bezels)
        out.append((lay["bezel_ring_r"] * math.cos(a), lay["bezel_ring_r"] * math.sin(a), lay["bezel_od"] / 2))
    return out


def centre_settings(top_frame: np.ndarray, centre_d: float, bezel_d: float, n_bezels: int,
                    phase_deg: float = 0.0, n_prongs: int = 4, bezel_sink: float = 0.0) -> tuple[list, dict]:
    """The centre on the hub's top (top_frame: origin on the hub top, z = the flower's axis): a prong head
    and n bezel collets on the ring from centre_layout, the first at phase_deg. bezel_sink lowers the
    collets into the hub (and the blades' bases), so their lips stand just above the petals, not on posts."""
    import seats
    lay = centre_layout(centre_d, bezel_d, n_prongs)
    n_fit = int(2 * math.pi * lay["bezel_ring_r"] // (lay["bezel_od"] + 0.3))
    if n_bezels > n_fit:
        raise ValueError(f"{n_bezels} bezels of {bezel_d} do not fit on r {lay['bezel_ring_r']:.2f} (max {n_fit})")
    st = [seats.prong_head(centre_d, top_frame, n_prongs=n_prongs, start_deg=45.0 if n_prongs == 4 else None)]
    frames = []
    for k in range(n_bezels):
        a = math.radians(phase_deg + 360.0 * k / n_bezels)
        f = top_frame @ seats._translation(lay["bezel_ring_r"] * math.cos(a), lay["bezel_ring_r"] * math.sin(a),
                                           -bezel_sink)
        frames.append(f)
        st.append(seats.collet_setting(bezel_d, f))
    return st, dict(lay, centre_d=centre_d, bezel_d=bezel_d, n_bezels=n_bezels, phase_deg=phase_deg, bezel_sink=bezel_sink,
                    bezel_frames=[np.round(f, 4).tolist() for f in frames])


def fit_flower(pts: np.ndarray, band_outer: float, up=(0.0, 1.0, 0.0), slab: float = 2.5, iters: int = 6) -> dict:
    """The flower's frame on an AI mesh (issue #190 item 1): surface samples `pts` in the ring frame (bore
    axis z, the head toward +y). The flower is the large flat part standing off the band: the samples
    outside the band's outer radius, then a plane fitted by SVD to those within `slab` of it and inside
    its radius, re-selected each round, so the leaves and the stem (below the plane, or past the petal
    tips) drop out. Returns the axis (plane normal toward the head), the base centre (the plane's centre
    moved down to the 5th percentile of the flower's heights, where the lowest ring lies), the tip radius
    (97th percentile of the in-plane distance) and the tilt from the ring's up."""
    up = np.asarray(up, float)
    cand = pts[np.hypot(pts[:, 0], pts[:, 1]) > band_outer + 0.4]
    if len(cand) < 500:
        raise ValueError("no head off the band")
    top = cand[cand @ up > np.percentile(cand @ up, 50)]
    c, n = np.median(top, 0), up
    rel = top - c
    R = float(np.percentile(np.linalg.norm(rel - np.outer(rel @ n, n), axis=1), 95))
    sel = None
    for _ in range(iters):
        rel = cand - c
        h = rel @ n
        rho = np.linalg.norm(rel - np.outer(h, n), axis=1)
        sel = (np.abs(h) < slab) & (rho < R)
        if sel.sum() < 300:
            raise ValueError("the flower plane fit lost its samples")
        q = cand[sel]
        c = q.mean(0)
        n = np.linalg.svd(q - c, full_matrices=False)[2][2]
        n = n if n @ up > 0 else -n
        rel = q - c
        R = float(np.percentile(np.linalg.norm(rel - np.outer(rel @ n, n), axis=1), 97)) * 1.08
    rel = cand[sel] - c
    h = rel @ n
    rho = np.linalg.norm(rel - np.outer(h, n), axis=1)
    base = c + float(np.percentile(h, 5)) * n
    return {"axis": n, "base": base, "centre": c, "R": float(np.percentile(rho, 99)),
            "height": float(np.percentile(h, 99) - np.percentile(h, 5)), "samples": int(sel.sum()),
            "tilt_deg": math.degrees(math.acos(min(1.0, float(n @ up))))}


def flower_frame(fit: dict, x_hint=(1.0, 0.0, 0.0)) -> np.ndarray:
    """4×4 flower → ring frame: origin on the fitted base centre, z the fitted axis, x the hint projected
    onto the flower's plane (the phase of the rings is measured from it)."""
    n = np.asarray(fit["axis"], float)
    x = np.asarray(x_hint, float) - (np.asarray(x_hint, float) @ n) * n
    x /= np.linalg.norm(x)
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = x, np.cross(n, x), n, fit["base"]
    return T


# --- Leaf pavé (issue #223 item 3) ----------------------------------------------------------------
# CB09's leaves stay the AI's (they read right in form), but Tripo melted their pavé into bumps. The photo
# shows each leaf paved on both halves of a polished midrib (a raised vein from the stalk to the tip, no
# stones), 0.75–0.95 mm melee (35–45 px at the photo's 0.021 mm/px). A leaf is segmented on the AI mesh as
# a connected patch of up-facing surface outside the flower and the band; its midrib is the patch's long
# axis in the top view. surface_pave then lays the stones on it as on any AI surface: seats 0.33 × D under
# the melted stone tops, the bumps cleared, beads and seats from seats.py.

LEAF = {
    "link": 0.4,           # samples closer than this belong to the same patch (the 0.3 ring gap splits a leaf from
    #                        a petal above it only in the top view, not in 3-D, so the flower is cut away first)
    "min_area": 6.0,       # mm²: a patch smaller than ≈ 2 × 3 mm is a stalk, a rim or a chip, not a leaf
    "midrib_half": 0.5,    # half-width of the stone-free midrib: the photo's bold polished vein (#279; 0.35 before)
    "midrib_tip": 0.15,    # its half-width at the tip: the photo's vein runs bold out of the stalk and thins to a line at
    #                        the tip (#279). On CB09 0.15 keeps #223's 58 + 6 stones with the bold stalk end (a straight
    #                        0.5 strip: 51 + 4; tip 0.25: 57 + 6), and 88 beads instead of 94 (measured at edge_add 0.15,
    #                        bead_d 0.55; not yet re-probed with 0.05 / 0.6); see leaf_fields
    "skin": 0.8,           # the figurative range 0.6–0.9; the AI leaf is ≈ 1.5 thick, 0.8 leaves room for the back
    "edge_add": 0.05,      # stone girdle to the leaf's edge: the photo's stones run up to a thin polished rim; at
    #                        surface_pave's 0.35 a 4 mm leaf split by its midrib kept one row a side (14 stones on
    #                        CB09's leaf against ≈ 40 in the photo); 0.15 → 0.05 (#279) keeps the stones the wider
    #                        midrib takes: CB09's leaves 58 + 6 → 60 + 7 (probe_leaves.py; 0.15 left 51 + 4)
    # #279: the photo's leaves read as clean stones, not the petals' busy beads (#226 built 94 beads for 58 stones on
    # the big leaf). A leaf is a near-flat field, so it takes flat pavé's beads (CONVENTIONS §3, Ø0.43–0.65), at or
    # above the 18k pave_bead floor (0.43; 21k 0.50, 22k 0.55, engine/karat.py), not the figurative 0.35–0.45: fewer,
    # larger beads, since surface_pave keeps every bead site ≥ bead_d + 0.1 from the next. The 0.4 × D rule's 0.35
    # beads at 0.8 melee had left 0.349 webs read as prongs under the 0.5 floor (run 39559642297).
    # CB09 (probe_leaves.py, midrib 0.5): big leaf 85 beads / 51 stones at 0.45, 81 at 0.55, 75 at 0.6.
    "bead_d": 0.6,
}


def leaf_fields(tm, keep, up, link: float | None = None, min_area: float | None = None,
                midrib_half: float | None = None, spacing: float = 0.1, seed: int = 0,
                midrib_tip: float | None = None) -> list[dict]:
    """The leaves of a piece: tm (trimesh), keep(points) → bool (outside the flower and the band, in the
    caller's frame), up (the side the stones face). Up-facing surface samples inside `keep` are split into
    connected patches (link distance); every patch of ≥ min_area is a leaf. Each leaf gets a predicate
    (its own patch, minus a strip of midrib_half about its long axis in the plane ⟂ up), its centroid, axis,
    length, width and area. Largest first. None: the LEAF value."""
    import trimesh
    link = LEAF["link"] if link is None else link
    min_area = LEAF["min_area"] if min_area is None else min_area
    midrib_half = LEAF["midrib_half"] if midrib_half is None else midrib_half
    midrib_tip = LEAF["midrib_tip"] if midrib_tip is None else midrib_tip
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    up = np.asarray(up, float) / np.linalg.norm(up)
    n = int(min(2_000_000, max(20_000, tm.area / spacing ** 2)))
    pts, fid = trimesh.sample.sample_surface(tm, n, seed=seed)
    pts = np.asarray(pts)
    sel = np.asarray(keep(pts), bool) & (tm.face_normals[fid] @ up > 0.0)
    q = pts[sel]
    if len(q) < 50:
        return []
    pairs = cKDTree(q).query_pairs(link, output_type="ndarray")
    g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(len(q), len(q)))
    nc, lab = connected_components(g, directed=False)
    per = tm.area / n  # surface area per sample
    leaves = []
    for c in range(nc):
        lp = q[lab == c]
        area = len(lp) * per
        if area < min_area:
            continue
        tree = cKDTree(lp)
        # the midrib's axis from the blade only: a stalk (≈ 1 mm wide) fills under 70 % of a 1 mm disc, the blade's
        # interior all of it, so the stalk neither drags the centroid nor turns the axis
        cover = tree.query_ball_point(lp, 1.0, return_length=True) * per / math.pi
        blade = lp[cover > 0.7] if (cover > 0.7).sum() >= 50 else lp
        cen = blade.mean(0)
        ax = np.linalg.svd((blade - cen) - np.outer((blade - cen) @ up, up), full_matrices=False)[2][0]
        side = np.cross(up, ax)
        flat = (lp - cen) - np.outer((lp - cen) @ up, up)

        along, across = flat @ ax, flat @ side
        # the midrib tapers (#279): full midrib_half at the stalk's end of the blade, midrib_tip at the tip, as the
        # photo's vein runs out of the stalk bold and thins to the tip. The stalk's end is the end with clearly more
        # thin samples over 0.5 mm off the blade (the stalk; a pointed tip is thin too, so both ends have some);
        # with no such end the midrib keeps one width.
        s_blade = (blade - cen) @ ax  # the taper runs over the blade (the stalk takes no stones)
        s_lo, s_hi = float(s_blade.min()), float(s_blade.max())
        thin_off = (cover <= 0.7) & (cKDTree(blade).query(lp)[0] > 0.5)
        n_pos, n_neg = int((thin_off & (along > 0)).sum()), int((thin_off & (along < 0)).sum())
        sgn = 0.0
        if max(n_pos, n_neg) >= 2 * min(n_pos, n_neg) and abs(n_pos - n_neg) >= 20:
            sgn = 1.0 if n_pos > n_neg else -1.0
        tip_h = midrib_half if sgn == 0.0 else min(midrib_half, midrib_tip)

        def half_at(p, cen=cen, ax=ax, sgn=sgn, s_lo=s_lo, s_hi=s_hi, tip_h=tip_h):
            s = (np.asarray(p, float).reshape(-1, 3) - cen) @ ax
            t = np.clip((s - s_lo) / max(s_hi - s_lo, 1e-9), 0, 1)
            t = t if sgn < 0 else 1 - t  # 0 at the stalk's end, 1 at the tip
            return midrib_half + (tip_h - midrib_half) * t

        def pred(p, tree=tree, cen=cen, side=side, half_at=half_at):
            p = np.asarray(p, float)
            ok = np.asarray(keep(p), bool) & np.isfinite(tree.query(p, distance_upper_bound=link)[0])
            return ok & (np.abs((p - cen) @ side) > half_at(p))

        leaves.append({"predicate": pred, "centre": cen, "axis": ax, "area_mm2": round(float(area), 2),
                       "length_mm": round(float(np.ptp(along)), 2), "width_mm": round(float(np.ptp(across)), 2),
                       "midrib_half_at": half_at, "stalk_end": sgn})
    return sorted(leaves, key=lambda f: -f["area_mm2"])


def pave_leaves(tm, leaves: list[dict], up, stone_d: float, skin: float | None = None, fill_sizes=None,
                seat_depth: float | None = None, edge_add: float | None = None,
                bead_d: float | None = None) -> tuple[list, list[dict]]:
    """surface_pave on every leaf field (leaf_fields) of tm. seat_depth None: an AI surface whose bumps are
    the melted stone tops (0.33 × D); 0 for clean metal. skin, edge_add, bead_d None: the LEAF values (bead_d: the
    flat-pavé bead, larger than the petals' 0.45). Returns the Settings and one row per leaf."""
    skin = LEAF["skin"] if skin is None else skin
    edge_add = LEAF["edge_add"] if edge_add is None else edge_add
    bead_d = LEAF["bead_d"] if bead_d is None else bead_d
    settings, rows = [], []
    for k, lf in enumerate(leaves):
        row = {"leaf": k, "area_mm2": lf["area_mm2"], "length_mm": lf["length_mm"], "width_mm": lf["width_mm"]}
        try:
            region = sp.SurfaceRegion(tm, lf["predicate"], spacing=0.08, smooth=1.0, outward=np.asarray(up, float))
        except ValueError:
            rows.append(dict(row, stones=0))
            continue
        st = sp.surface_pave(region, stone_d, skin=skin, seat_depth=seat_depth, back="open",
                             seed_dir=lf["axis"], fill_sizes=fill_sizes, margin=stone_d / 2 + edge_add, bead_d=bead_d)
        r = st.meta["report"]
        rows.append(dict(row, field_mm2=round(float(region.area), 2), stones=r["stones"], sizes=r["sizes"],
                         beads=r["beads"], open_back=r.get("open_back_or_through", 0)))
        if r["stones"]:
            settings.append(st)
    return settings, rows
