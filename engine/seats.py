"""Stone settings: the exact parts image-to-3D cannot make.

Phase 0 showed Tripo melts pavé and prongs and models stones as solid metal. This module builds the
seats, cups, prongs, collets and pavé (plate + seats + bead pins) from rules measured on the designer
STLs, and booleans them into a metal mesh with manifold3d. Exact shapes are made in CadQuery and
tessellated once; copies are placed as manifolds.

Every number comes from `analysis/CONVENTIONS.md` §3–§4 or `analysis/pairs/GROUP_*.md`; the source is
named next to it. All dimensions are mm.

Local frame of every setting: z is the outward seat axis (the table faces +z), z = 0 is the seat plane
(the cup rim, the plate top, or the collet ledge). `frame` matrices are 4×4 local → world.

    settings = [prong_head(3.0, frame_at(p, n, u)), pave_field(patch, 1.0)]
    metal = apply_settings(metal, settings)   # cast STL: metal only
    gems = stone_solids(settings)             # 3DM only, never in the cast STL
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import cache

import cadquery as cq
import manifold3d as m3d
import numpy as np
import trimesh

TESS_TOL = 0.002  # mm chord tolerance when tessellating CadQuery solids
TESS_ANG = 0.05  # rad

# --- Measured rules -------------------------------------------------------------------------------

RULES = {
    # CONVENTIONS §3 "Seat cup": cup OD = stone; cone opens to 0.74 × stone at the rim, ≈ 0.2 deep.
    # B notes C9: cone ≈ 50° from the axis (matches a ~40° pavilion); cup height 1.0–1.36.
    "cone_rim_ratio": 0.74,
    "cone_half_angle_deg": 50.0,
    "cup_height": 1.2,
    # CONVENTIONS §3 "Through-hole": 0.3–0.5 × stone measured; rg154 0.44, B C12 ≈ 0.45.
    "hole_ratio": 0.45,
    "hole_ratio_range": (0.30, 0.50),
    # CONVENTIONS §3 "Prong height above the cup/seat": 0.6–1.0. Waist: mid 0.51–0.55 on 0.55–0.62 prongs.
    "prong_height": 0.8,
    "prong_height_range": (0.6, 1.0),
    "prong_waist_ratio": 0.89,
    # analysis/SEATS_RESULTS.md: rg180 prongs taper 0.585 → 0.51 and rg154 bead pins 0.45 → 0.39,
    # both 0.87 tip/base. style="tapered" builds that shape.
    "prong_taper_ratio": 0.87,
    # B C10: bases embedded ≥ 0.2; prong centre overlaps the girdle by ≈ 1/3 of the prong Ø.
    "prong_embed": 0.2,
    "prong_girdle_overlap": 1.0 / 3.0,
    # B C14: minimum prong Ø designers ship (rg173, ~1.0 stones).
    "prong_min_d": 0.53,
    # CONVENTIONS §3 pavé: plate 0.40; beads Ø0.43–0.65 domed, 0.65–0.86 tall; pitch ≈ stone + 0.05.
    "pave_plate": 0.40,
    "pave_gap": 0.05,
    "bead_ratio": 0.5,  # rg154 rule "beads 0.5 × stone"; 50/51 Ø0.60 on ~1.2 stones
    "bead_d_range": (0.43, 0.65),
    "bead_height": 0.75,
    "bead_height_range": (0.65, 0.86),
    "bead_embed": 0.2,
    "bead_rail_offset": 0.31,  # rg154: rails at ±0.31 × stone off a single stone line
    # CONVENTIONS §3 tube/collet (5 (7)): OD ≈ stone + 0.8–1.0; wall 0.4–0.5 at the base → 0.25 at
    # the lip; height ≈ 1.8; open bottom. GROUP_rosegold §4: seat cone to stone Ø, 0.15 below the lip.
    "collet_od_add": 0.8,
    "collet_base_wall": 0.5,
    "collet_lip_wall": 0.25,
    "collet_height": 1.8,
    "collet_seat_below_lip": 0.15,
    # CONVENTIONS §1 head joint: settings sink 0.06–0.21 into the shank top.
    "sink": 0.15,
}

# Round brilliant proportions used only for the 3DM gem bodies (Tolkowsky-type ideal cut).
GEM = {"table": 0.57, "crown_deg": 34.5, "pavilion_deg": 40.75, "girdle": 0.02}


def prong_diameter(stone_d: float) -> float:
    """Prong Ø from CONVENTIONS §3: ≤ 1.6 → 0.37 × stone (0.35–0.38, floor 0.53 from B C14);
    ≤ 3 → 0.60; < 5 → 0.70; ≥ 5 (princess, 0.85–1.08) → 0.17 × stone clamped to that range."""
    d = float(stone_d)
    if d <= 1.6:
        return max(RULES["prong_min_d"], 0.37 * d)
    if d <= 3.0:
        return 0.60
    if d < 5.0:
        return 0.70
    return min(1.08, max(0.85, 0.17 * d))


def bead_diameter(stone_d: float) -> float:
    lo, hi = RULES["bead_d_range"]
    return min(hi, max(lo, RULES["bead_ratio"] * stone_d))


def pave_pitch(stone_d: float) -> float:
    return stone_d + RULES["pave_gap"]


def cone_depth(stone_d: float, hole_ratio: float | None) -> float:
    """Depth of the seat cone from the 0.74 × D rim down to the bore (to the apex when blind).
    At D = 1.5 and hole 0.41–0.45 this gives the measured 0.18–0.21."""
    r_top = RULES["cone_rim_ratio"] * stone_d / 2
    r_bot = 0.0 if hole_ratio is None else hole_ratio * stone_d / 2
    return (r_top - r_bot) / math.tan(math.radians(RULES["cone_half_angle_deg"]))


def girdle_height(stone_d: float, kind: str = "seat") -> float:
    """Height of the girdle bottom above the seat plane: the pavilion rests on the cone rim (0.37 D)."""
    if kind == "collet":
        return 0.0
    return (0.5 - RULES["cone_rim_ratio"] / 2) * stone_d * math.tan(math.radians(GEM["pavilion_deg"]))


# --- Stone sizes ----------------------------------------------------------------------------------

# Calibrated round melee 0.8–3.0 mm (sieve-calibrated sizes the trade stocks). Designer files use
# 0.9, 1.0, 1.2, 1.5, 1.6 and 1.75 (GROUP_rosegold §3, fivestone, 50/51).
MELEE_MM = (0.8, 0.9, 1.0, 1.1, 1.15, 1.2, 1.25, 1.3, 1.4, 1.5, 1.6, 1.7, 1.75, 1.8, 1.9, 2.0,
            2.1, 2.2, 2.25, 2.3, 2.4, 2.5, 2.6, 2.7, 2.75, 2.8, 2.9, 3.0)

CENTRE_CT = (0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60, 0.70, 0.75, 0.90, 1.00, 1.25, 1.50,
             1.75, 2.00, 2.50, 3.00, 4.00, 5.00)

CENTRE_SOURCE = (
    "Round-brilliant weight estimation, ct = D² × depth × 0.0061 (mm), the standard trade formula "
    "(e.g. Jewellery Business, 'Zeroing in on diamond weight calculations', "
    "https://www.jewellerybusiness.com/features/zeroing-in-on-diamond-weight-calculations/3/; "
    "Rapaport, 'Weighing In', https://rapaport.com/?p=46523), solved for D with total depth = 61 % "
    "of D (inside GIA's Excellent-cut depth range 57.5–63 %). Gives 1.00 ct → 6.45 mm, 0.50 ct → "
    "5.12 mm. A first estimate: real stones vary ±2 % with depth; the user's stone overrides it."
)


def carat_to_mm(ct: float, depth_pct: float = 61.0) -> float:
    return (ct / (0.0061 * depth_pct / 100)) ** (1 / 3)


def stone_table() -> dict:
    """Standard stone sizes: calibrated round melee and the centre-stone carat → Ø table (cited)."""
    return {
        "melee_round_mm": MELEE_MM,
        "centre_round": [(ct, round(carat_to_mm(ct), 2)) for ct in CENTRE_CT],
        "centre_source": CENTRE_SOURCE,
    }


def snap_stone(d: float) -> float:
    """Snap a measured round Ø to the nearest calibrated size (melee) or to 0.05 mm (centre)."""
    if d <= MELEE_MM[-1] + 0.1:
        return min(MELEE_MM, key=lambda s: abs(s - d))
    return round(d * 20) / 20


# --- Frames and conversion ------------------------------------------------------------------------

def frame_at(point, normal, u_dir=None) -> np.ndarray:
    """4×4 local → world frame: origin at `point`, z along `normal`, x along `u_dir` (made ⟂)."""
    z = np.asarray(normal, float)
    z = z / np.linalg.norm(z)
    if u_dir is None:
        u_dir = [1.0, 0, 0] if abs(z[0]) < 0.9 else [0, 1.0, 0]
    x = np.asarray(u_dir, float)
    x = x - z * np.dot(x, z)
    x = x / np.linalg.norm(x)
    f = np.eye(4)
    f[:3, 0], f[:3, 1], f[:3, 2], f[:3, 3] = x, np.cross(z, x), z, point
    return f


def offset_frame(frame: np.ndarray, dz: float = 0.0, dx: float = 0.0, dy: float = 0.0) -> np.ndarray:
    f = frame.copy()
    f[:3, 3] = frame[:3, :3] @ [dx, dy, dz] + frame[:3, 3]
    return f


def cq_to_manifold(obj) -> m3d.Manifold:
    shape = obj.val() if isinstance(obj, cq.Workplane) else obj
    if isinstance(obj, cq.Workplane) and len(obj.vals()) > 1:
        shape = cq.Compound.makeCompound(obj.vals())
    v, t = shape.tessellate(TESS_TOL, TESS_ANG)
    tm = trimesh.Trimesh(np.array([p.toTuple() for p in v]), np.array(t), process=True)
    tm.merge_vertices()
    return trimesh_to_manifold(tm)


def trimesh_to_manifold(tm: trimesh.Trimesh) -> m3d.Manifold:
    mesh = m3d.Mesh(vert_properties=np.asarray(tm.vertices, np.float32),
                    tri_verts=np.asarray(tm.faces, np.uint32))
    man = m3d.Manifold(mesh)
    if man.status() != m3d.Error.NoError:
        raise ValueError(f"mesh is not manifold: {man.status()}")
    return man


def manifold_to_trimesh(man: m3d.Manifold) -> trimesh.Trimesh:
    mesh = man.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts),
                           process=False)


def place(man: m3d.Manifold, frame: np.ndarray) -> m3d.Manifold:
    return man.transform(np.asarray(frame, float)[:3])


def _revolve(points) -> cq.Workplane:
    """Revolve a closed (r, z) polyline about the local z axis."""
    return cq.Workplane("XZ").polyline(points).close().revolve(360, (0, 0, 0), (0, 1, 0))


# --- Part generators (CadQuery, local frame) ------------------------------------------------------

def round_seat_cutter(stone_d: float, depth: float, hole_ratio: float | None = RULES["hole_ratio"],
                      clearance: float = 1.0) -> cq.Workplane:
    """Cutter for a round stone: a Ø stone clearance above the seat plane, the seat cone from
    0.74 × D at z = 0 down to the through-hole, and the hole (hole_ratio × D) down to −depth.
    hole_ratio=None gives a blind seat (Five-Stone): the cone runs to its apex."""
    d = stone_d
    r_rim = RULES["cone_rim_ratio"] * d / 2
    cd = cone_depth(d, hole_ratio)
    pts = [(0, clearance)] if clearance > 0 else [(0, 0)]
    if clearance > 0:
        pts += [(d / 2, clearance), (d / 2, 0)]
    pts += [(r_rim, 0)]
    if hole_ratio is None:
        pts += [(0, -cd)]
    else:
        r_h = hole_ratio * d / 2
        pts += [(r_h, -cd), (r_h, -max(depth, cd + 0.01)), (0, -max(depth, cd + 0.01))]
    return _revolve(pts)


def seat_cup(stone_d: float, height: float = RULES["cup_height"]) -> cq.Workplane:
    """Solid cup, OD = stone Ø, from z = −height to the rim at z = 0 (cut by round_seat_cutter)."""
    return cq.Workplane("XY").circle(stone_d / 2).extrude(-height)


def prong(diameter: float, height: float, base_depth: float, style: str = "waisted") -> cq.Workplane:
    """One prong on the local z axis, from z = −base_depth to a domed tip at z = height.
    'waisted' (CONVENTIONS §3: ends at full Ø, mid 0.89 ×), 'tapered' (rg180: base full Ø, tip
    0.87 ×) or 'straight' (bead pins)."""
    r = diameter / 2
    z_top = height - r
    if style == "straight":
        body = cq.Workplane("XY").workplane(offset=-base_depth).circle(r).extrude(base_depth + z_top)
    elif style == "tapered":
        rt = RULES["prong_taper_ratio"] * r
        z_tip = height - rt
        body = (cq.Workplane("XZ").moveTo(0, -base_depth).lineTo(r, -base_depth).lineTo(rt, z_tip)
                .lineTo(0, z_tip).close().revolve(360, (0, 0, 0), (0, 1, 0)))
        return body.union(cq.Workplane("XY").sphere(rt).translate((0, 0, z_tip)))
    elif style == "waisted":
        w = RULES["prong_waist_ratio"] * r
        body = (cq.Workplane("XZ").moveTo(0, -base_depth).lineTo(r, -base_depth)
                .threePointArc((w, (z_top - base_depth) / 2), (r, z_top)).lineTo(0, z_top).close()
                .revolve(360, (0, 0, 0), (0, 1, 0)))
    else:
        raise ValueError(f"unknown prong style {style!r}")
    return body.union(cq.Workplane("XY").sphere(r).translate((0, 0, z_top)))


def prong_positions(stone_d: float, n_prongs: int, start_deg: float | None = None):
    pd = prong_diameter(stone_d)
    radius = stone_d / 2 + pd / 2 - RULES["prong_girdle_overlap"] * pd
    start = 180.0 / n_prongs if start_deg is None else start_deg
    angs = [math.radians(start + 360.0 * i / n_prongs) for i in range(n_prongs)]
    return [(radius * math.cos(a), radius * math.sin(a)) for a in angs]


def prong_set(stone_d: float, n_prongs: int = 4, style: str = "waisted",
              height: float = RULES["prong_height"], base_depth: float | None = None,
              start_deg: float | None = None) -> cq.Workplane:
    """n prongs around a stone, Ø from prong_diameter(), tips `height` above the seat plane, centres
    overlapping the girdle by 1/3 of their Ø. base_depth defaults to cup height + 0.2 embed."""
    lo, hi = RULES["prong_height_range"]
    if not lo <= height <= hi:
        raise ValueError(f"prong height {height} outside the measured {lo}–{hi}")
    if base_depth is None:
        base_depth = RULES["cup_height"] + RULES["prong_embed"]
    one = prong(prong_diameter(stone_d), height, base_depth, style)
    out = cq.Workplane("XY")
    for x, y in prong_positions(stone_d, n_prongs, start_deg):
        out = out.add(one.translate((x, y, 0)).vals())
    return out


def collet(stone_d: float, height: float = RULES["collet_height"]) -> cq.Workplane:
    """Tube/collet body (solid frustum; its bore and seat come from collet_cutter). Base OD =
    stone + 0.8, lip OD = stone + 0.5 so the wall is 0.5 at the base and 0.25 at the lip."""
    below = RULES["collet_seat_below_lip"]
    r0 = (stone_d + RULES["collet_od_add"]) / 2
    r1 = stone_d / 2 + RULES["collet_lip_wall"]
    return _revolve([(0, below - height), (r0, below - height), (r1, below), (0, below)])


def collet_cutter(stone_d: float, bore_depth: float, clearance: float = 1.0) -> cq.Workplane:
    """Seat inside a collet: Ø stone above the ledge (z = 0, 0.15 below the lip), a 50° cone to the
    bore (stone − 0.2, i.e. 0.5 base wall), the bore down to −bore_depth (open bottom)."""
    d = stone_d
    r_bore = (d + RULES["collet_od_add"]) / 2 - RULES["collet_base_wall"]
    cd = (d / 2 - r_bore) / math.tan(math.radians(RULES["cone_half_angle_deg"]))
    bottom = -bore_depth
    return _revolve([(0, clearance), (d / 2, clearance), (d / 2, 0), (r_bore, -cd),
                     (r_bore, bottom), (0, bottom)])


def bead_pin(diameter: float, height: float = RULES["bead_height"],
             embed: float = RULES["bead_embed"]) -> cq.Workplane:
    """Domed bead pin: top of the dome at z = height above the seat plane, embedded `embed` below."""
    lo, hi = RULES["bead_height_range"]
    if not lo <= height <= hi:
        raise ValueError(f"bead height {height} outside the measured {lo}–{hi}")
    return prong(diameter, height, embed, "straight")


@cache
def _cached(kind: str, *args) -> m3d.Manifold:
    makers = {"seat_cutter": round_seat_cutter, "cup": seat_cup, "prongs": prong_set,
              "collet": collet, "collet_cutter": collet_cutter, "bead": bead_pin, "prong": prong}
    return cq_to_manifold(makers[kind](*args))


# --- Settings -------------------------------------------------------------------------------------

@dataclass
class Setting:
    """Placed setting, in world coordinates. apply_settings unions `bases`, subtracts `cutters`,
    then unions `retainers` (so seat cuts never notch prongs or beads)."""
    kind: str
    stone_d: float
    bases: list = field(default_factory=list)
    cutters: list = field(default_factory=list)
    retainers: list = field(default_factory=list)
    stones: list = field(default_factory=list)  # (stone_d, frame at the seat plane, kind)
    meta: dict = field(default_factory=dict)


def prong_head(stone_d: float, surface_frame: np.ndarray, n_prongs: int = 4, style: str = "waisted",
               cup_height: float = RULES["cup_height"], sink: float = RULES["sink"],
               hole_ratio: float | None = RULES["hole_ratio"], prong_height: float = RULES["prong_height"],
               start_deg: float | None = None) -> Setting:
    """Cup + seat + prongs standing on a metal surface. surface_frame: origin on the surface, z out.
    The cup sinks `sink` into the surface (0.06–0.21 measured); the bore runs through the cup."""
    seat = offset_frame(surface_frame, dz=cup_height - sink)
    base_depth = cup_height + RULES["prong_embed"]
    return Setting(
        kind="prong", stone_d=stone_d,
        bases=[place(_cached("cup", stone_d, cup_height), seat)],
        cutters=[place(_cached("seat_cutter", stone_d, cup_height, hole_ratio, 1.0), seat)],
        retainers=[place(_cached("prongs", stone_d, n_prongs, style, prong_height, base_depth,
                                 start_deg), seat)],
        stones=[(stone_d, seat, "seat")],
        meta={"seat_frame": seat, "prong_d": prong_diameter(stone_d), "n_prongs": n_prongs,
              "prong_xy": prong_positions(stone_d, n_prongs, start_deg), "prong_height": prong_height,
              "hole_d": None if hole_ratio is None else hole_ratio * stone_d, "cup_height": cup_height},
    )


def cluster_head(stones: list, cup_height: float = RULES["cup_height"],
                 hole_ratio: float | None = RULES["hole_ratio"], prong_height: float = RULES["prong_height"],
                 style: str = "waisted") -> Setting:
    """Cluster of cups with shared prongs (rg180/rg188 7-stone flowers). stones: [(stone_d,
    seat_frame)], all with the same axis. One prong at each triangle centroid of touching stones
    (shared by 3, as measured on rg180: inner prongs 0.83–0.88 from all three), then outer prongs
    pointing away from the cluster until every stone has 3. Tips rise prong_height above the highest
    rim they hold; bases reach 0.2 below the lowest cup they touch."""
    ref = stones[0][1]
    inv = np.linalg.inv(ref)
    loc = np.array([(inv @ f[:, 3])[:3] for _, f in stones])
    for _, f in stones:
        if np.dot(f[:3, 2], ref[:3, 2]) < 0.999:
            raise ValueError("cluster stones must share one axis")
    ds = np.array([d for d, _ in stones])
    xy, rim = loc[:, :2], loc[:, 2]
    pmax = prong_diameter(ds.max())
    prongs = []  # (xy, holder indices, prong Ø)
    if len(stones) >= 3:
        from scipy.spatial import Delaunay
        for tri in Delaunay(xy).simplices:
            if all(np.linalg.norm(xy[i] - xy[j]) <= (ds[i] + ds[j]) / 2 + pmax
                   for i, j in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[0], tri[2]))):
                prongs.append((xy[tri].mean(0), list(tri), prong_diameter(ds[tri].max())))
    centre = xy.mean(0)
    for i, d in enumerate(ds):
        pd = prong_diameter(d)
        held = sum(1 for p, _, q in prongs if np.linalg.norm(p - xy[i]) - q / 2 < d / 2)
        need = 3 - held
        if need <= 0:
            continue
        away = xy[i] - centre
        a0 = math.atan2(away[1], away[0]) if np.linalg.norm(away) > 1e-6 else math.pi / 2
        r = d / 2 + pd / 2 - RULES["prong_girdle_overlap"] * pd
        spread = {1: [0.0], 2: [-60.0, 60.0], 3: [0.0, 120.0, 240.0]}[need]
        for s in spread:
            a = a0 + math.radians(s)
            prongs.append((xy[i] + r * np.array([math.cos(a), math.sin(a)]), [i], pd))
    st = Setting(kind="cluster", stone_d=float(ds.max()),
                 meta={"prongs": [], "seat_frames": [f for _, f in stones], "cup_height": cup_height})
    for (d, f) in stones:
        st.bases.append(place(_cached("cup", d, cup_height), f))
        st.cutters.append(place(_cached("seat_cutter", d, cup_height, hole_ratio, 1.0), f))
        st.stones.append((d, f, "seat"))
    for p, holders, pd in prongs:
        top = max(rim[h] for h in holders) + prong_height
        base = min(rim[h] for h in holders) - cup_height - RULES["prong_embed"]
        z0 = max(rim[h] for h in holders)
        one = _cached("prong", round(pd, 4), round(prong_height, 4), round(z0 - base, 4), style)
        st.retainers.append(place(one, ref @ _translation(p[0], p[1], z0)))
        st.meta["prongs"].append({"xy": p, "holders": holders, "d": pd, "tip_z": top,
                                  "world": (ref @ [p[0], p[1], z0, 1.0])[:3]})
    return st


def _translation(x, y, z):
    t = np.eye(4)
    t[:3, 3] = x, y, z
    return t


def seat_only(stone_d: float, seat_frame: np.ndarray, depth: float,
              hole_ratio: float | None = RULES["hole_ratio"]) -> Setting:
    """A seat cut straight into existing metal (bead-set or blind channel seats)."""
    return Setting(kind="seat", stone_d=stone_d,
                   cutters=[place(_cached("seat_cutter", stone_d, depth, hole_ratio, 1.0), seat_frame)],
                   stones=[(stone_d, seat_frame, "seat")],
                   meta={"seat_frame": seat_frame,
                         "hole_d": None if hole_ratio is None else hole_ratio * stone_d})


def collet_setting(stone_d: float, surface_frame: np.ndarray, height: float = RULES["collet_height"],
                   sink: float = RULES["sink"], host_depth: float = 0.5) -> Setting:
    """Tube/collet standing on a surface (bottom sunk `sink`). The bore continues `host_depth` into
    the host below; pass the host thickness for a through light hole (the rg tube posts are flush
    with the finger hole and open both ends)."""
    ledge = height - RULES["collet_seat_below_lip"] - sink
    seat = offset_frame(surface_frame, dz=ledge)
    return Setting(kind="collet", stone_d=stone_d,
                   bases=[place(_cached("collet", stone_d, height), seat)],
                   cutters=[place(_cached("collet_cutter", stone_d, ledge + host_depth, 1.0), seat)],
                   stones=[(stone_d, seat, "collet")],
                   meta={"seat_frame": seat, "height": height})


@dataclass
class SurfacePatch:
    """Region of a metal surface to fill with pavé. (u, v) are arc-length coordinates centred on the
    patch. 'plane': flat, frame = patch centre frame. 'cylinder': outer surface of a band of
    `radius` around the local z axis of `frame`; u runs around it from the local +x direction."""
    kind: str
    frame: np.ndarray
    size_u: float
    size_v: float
    radius: float = 0.0

    def point_frame(self, u: float, v: float) -> np.ndarray:
        if self.kind == "plane":
            return offset_frame(self.frame, dx=u, dy=v)
        phi = u / self.radius
        n = np.array([math.cos(phi), math.sin(phi), 0.0])
        local = frame_at(self.radius * n + [0, 0, v], n, [-math.sin(phi), math.cos(phi), 0])
        return self.frame @ local

    def shell(self, u0, u1, v0, v1, z0, z1) -> m3d.Manifold:
        """Solid between offsets z0 < z1 along the normal over [u0, u1] × [v0, v1]."""
        if self.kind == "plane":
            box = m3d.Manifold.cube([u1 - u0, v1 - v0, z1 - z0]).translate([u0, v0, z0])
            return place(box, self.frame)
        r0, r1 = self.radius + z0, self.radius + z1
        a0, a1 = u0 / self.radius, u1 / self.radius
        deg = math.degrees(a1 - a0)
        seg = max(8, math.ceil(deg / math.degrees(2 * math.sqrt(2 * TESS_TOL / r1))))
        section = m3d.CrossSection.square([r1 - r0, v1 - v0]).translate([r0, v0])
        ring = m3d.Manifold.revolve(section, round(seg * 360 / deg), deg)
        rot = np.eye(4)
        rot[:2, :2] = [[math.cos(a0), -math.sin(a0)], [math.sin(a0), math.cos(a0)]]
        return place(ring, self.frame @ rot)


def _hex_layout(stone_d, size_u, size_v, margin):
    """Stone centres on a triangular lattice (pitch = stone + 0.05) filling the patch, centred, and
    one shared bead per 'up' triangle so every stone has exactly 3 beads (50/51: prong centres at
    R ≈ 0.75 around ~1.2 stones = pitch/√3)."""
    p = pave_pitch(stone_d)
    row_h = p * math.sqrt(3) / 2
    n_v = max(1, int((size_v - 2 * margin) // row_h) + 1)
    n_u = max(1, int((size_u - 2 * margin - (p / 2 if n_v > 1 else 0)) // p) + 1)
    e1, e2 = np.array([p, 0.0]), np.array([p / 2, row_h])
    stones = {}
    for r in range(n_v):
        for c in range(n_u):
            a, b = c - r // 2, r
            stones[(a, b)] = a * e1 + b * e2
    pts = np.array(list(stones.values()))
    shift = (pts.max(0) + pts.min(0)) / 2
    bases = set()
    for a, b in stones:
        bases |= {(a, b), (a - 1, b), (a, b - 1)}
    beads = [a * e1 + b * e2 + (e1 + e2) / 3 - shift for a, b in sorted(bases)]
    downs = [a * e1 + b * e2 + 2 * (e1 + e2) / 3 - shift for a, b in stones
             if (a + 1, b) in stones and (a, b + 1) in stones and (a + 1, b + 1) in stones]
    return [s - shift for s in stones.values()], beads, downs, (n_u, n_v)


def _rail_layout(stone_d, size_u, pitch=None):
    """Single row (rg154): pitch = stone + 0.05; 2 beads per gap and per end at ±0.31 × stone."""
    p = pitch or pave_pitch(stone_d)
    n = max(1, int(size_u / p + 1e-6))
    us = [(i - (n - 1) / 2) * p for i in range(n)]
    off = RULES["bead_rail_offset"] * stone_d
    gaps = [us[0] - p / 2] + [u + p / 2 for u in us]
    beads = [np.array([g, s * off]) for g in gaps for s in (-1, 1)]
    return [np.array([u, 0.0]) for u in us], beads, [], (n, 1)


def pave_field(surface_patch: SurfacePatch, stone_d: float, layout: str = "auto",
               plate: float | None = RULES["pave_plate"], hole_ratio: float | None = RULES["hole_ratio"],
               bead_height: float = RULES["bead_height"], clearance: float = 1.0,
               pitch: float | None = None, hole_depth: float | None = None) -> Setting:
    """Fill a surface patch with pavé: a plate (0.40) under the stones, a seat + through-hole per
    stone, shared domed bead pins, and a clearance slab that removes any (melted) metal above the
    plate. layout: 'hex' (3 beads per stone), 'rail' (one row, 4 per stone) or 'auto'. `pitch`
    overrides stone + 0.05 for a rail row whose spacing the design fixes (e.g. a bead-set bar).
    Holes go through the plate, or 1.25 deep without one (rg154: through a 1.0 band; B C12 pavé
    bands are 0.95–1.2 thick)."""
    bd = bead_diameter(stone_d)
    margin = stone_d / 2
    if layout == "auto":
        layout = "rail" if surface_patch.size_v < pave_pitch(stone_d) * (1 + math.sqrt(3) / 2) else "hex"
    if layout == "hex":
        stones, beads, downs, grid = _hex_layout(stone_d, surface_patch.size_u, surface_patch.size_v, margin)
    elif layout == "rail":
        stones, beads, downs, grid = _rail_layout(stone_d, surface_patch.size_u, pitch)
    else:
        raise ValueError(f"unknown pavé layout {layout!r}")
    allpts = np.array(stones + beads)
    pad = max(stone_d / 2, bd / 2) + 0.15
    (u0, v0), (u1, v1) = allpts.min(0) - pad, allpts.max(0) + pad
    depth = hole_depth or ((plate + 0.05) if plate else 1.25)
    seat_frames = [surface_patch.point_frame(*s) for s in stones]
    bead_frames = [surface_patch.point_frame(*b) for b in beads]
    cutter = _cached("seat_cutter", stone_d, depth, hole_ratio, 0.0)
    bead = _cached("bead", bd, bead_height, RULES["bead_embed"])
    st = Setting(kind="pave", stone_d=stone_d,
                 cutters=[surface_patch.shell(u0, u1, v0, v1, 0.0, clearance)]
                 + [place(cutter, f) for f in seat_frames],
                 retainers=[m3d.Manifold.batch_boolean([place(bead, f) for f in bead_frames],
                                                       m3d.OpType.Add)],
                 stones=[(stone_d, f, "seat") for f in seat_frames],
                 meta={"seat_frames": seat_frames, "bead_frames": bead_frames, "bead_d": bd,
                       "bead_height": bead_height, "pitch": pitch or pave_pitch(stone_d), "grid": grid,
                       "layout": layout, "plate": plate, "extent": (u0, u1, v0, v1),
                       "plate_probe_frames": [surface_patch.point_frame(*d) for d in downs],
                       "hole_d": None if hole_ratio is None else hole_ratio * stone_d,
                       "beads_per_stone": _beads_per_stone(stones, beads, stone_d, bd)})
    if plate:
        st.bases.append(surface_patch.shell(u0, u1, v0, v1, -plate, 0.0))
    return st


def _beads_per_stone(stones, beads, stone_d, bd):
    """Beads whose pin overlaps the girdle circle of each stone."""
    s, b = np.array(stones), np.array(beads)
    dist = np.linalg.norm(s[:, None] - b[None], axis=2)
    return np.sum(dist - bd / 2 < stone_d / 2, axis=1).tolist()


# --- Apply ----------------------------------------------------------------------------------------

def apply_settings(metal_mesh, settings: list[Setting]):
    """Cut the seats and add the cups, plates, collets, prongs and beads. Accepts a trimesh.Trimesh or
    a manifold3d.Manifold and returns the same type. The result holds metal only (no stones)."""
    is_tm = isinstance(metal_mesh, trimesh.Trimesh)
    man = trimesh_to_manifold(metal_mesh) if is_tm else metal_mesh
    bases = [b for s in settings for b in s.bases]
    cutters = [c for s in settings for c in s.cutters]
    retainers = [r for s in settings for r in s.retainers]
    if bases:
        man = m3d.Manifold.batch_boolean([man, *bases], m3d.OpType.Add)
    if cutters:
        man = m3d.Manifold.batch_boolean([man, *cutters], m3d.OpType.Subtract)
    if retainers:
        man = m3d.Manifold.batch_boolean([man, *retainers], m3d.OpType.Add)
    if man.status() != m3d.Error.NoError:
        raise RuntimeError(f"boolean failed: {man.status()}")
    return manifold_to_trimesh(man) if is_tm else man


# --- Gem bodies (3DM only) ------------------------------------------------------------------------

@cache
def round_brilliant(stone_d: float) -> m3d.Manifold:
    """Round brilliant outline (table 57 %, crown 34.5°, pavilion 40.75°, girdle 2 %), girdle bottom
    at z = 0. Facets are not modelled; it is a placement/visual body for the 3DM file."""
    r = stone_d / 2
    g = GEM["girdle"] * stone_d
    crown = (r - GEM["table"] * r) * math.tan(math.radians(GEM["crown_deg"]))
    pav = r * math.tan(math.radians(GEM["pavilion_deg"]))
    return cq_to_manifold(_revolve([(0, -pav), (r, 0), (r, g), (GEM["table"] * r, g + crown),
                                    (0, g + crown)]))


def stone_solids(settings: list[Setting]) -> list[trimesh.Trimesh]:
    """Gem bodies seated in each setting, for the 3DM file only. Never union these into the cast STL."""
    out = []
    for s in settings:
        for d, seat, kind in s.stones:
            gem = place(round_brilliant(d), offset_frame(seat, dz=girdle_height(d, kind)))
            tm = manifold_to_trimesh(gem)
            tm.metadata.update({"stone_d": d, "setting": s.kind, "layer": "stones"})
            out.append(tm)
    return out
