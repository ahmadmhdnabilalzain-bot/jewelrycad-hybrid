"""Stone settings: the exact parts image-to-3D cannot make.

Phase 0 showed Tripo melts pavé and prongs and models stones as solid metal. This module builds the
seats, cups, prongs, collets and pavé (plate + seats + bead pins) from rules measured on the designer
STLs, and booleans them into a metal mesh with manifold3d. Exact shapes are made in CadQuery and
tessellated once; copies are placed as manifolds.

Every number comes from `analysis/CONVENTIONS.md` §3–§4 or `analysis/pairs/GROUP_*.md`; the source is
named next to it. All dimensions are mm.

Local frame of every setting: z is the outward seat axis (the table faces +z), z = 0 is the seat plane
(the cup rim, the plate top, or the collet ledge). `frame` matrices are 4×4 local → world.

    settings = [prong_head(3.0, frame_at(p, n, u)), pave_field(patch, 1.0, karat=18)]
    metal = apply_settings(metal, settings)   # cast STL: metal only
    gems = stone_solids(settings)             # 3DM only, never in the cast STL

Stone-type policy hooks (engine/stone_policy.py, issue #37): every setting takes a prong Ø override,
a seat cone angle matched to the pavilion, the gem's own proportions, and a cast-in-place mode in
which the cutter is the stone body itself and is subtracted after the prongs and beads, so they are
notched to the stone and their tips close over the crown. The defaults reproduce the setter-set
designer geometry.

Centre stones of every cut (issue #81): `fancy_seat` cuts the stone body the AI modelled in metal out of the
head (round, oval, pear, marquise, cushion, princess, emerald, radiant, asscher, heart) and seats the stone in
it; `open_gallery` pierces the basket under it, walls at the karat's minimum.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import cache

import cadquery as cq
import manifold3d as m3d
import numpy as np
import trimesh

import karat as alloy
import seat_rules
from detail_metrics import CAD_ANG_DEG, CAD_CHORD_MM, DELIVER_FACES, cad_tess

TESS_TOL = 0.002  # mm chord tolerance when tessellating CadQuery solids
TESS_ANG = 0.05  # rad
# Pavé seat cutters and bead pins are placed 50–150× per field. At TESS_ANG every copy is a ~126-gon,
# so a field reached 1–4 M triangles and repair/castability/judge ran out of memory (issue #85). It was then 0.3 rad
# (≈ 21 segments): a Ø0.8 seat's facets 0.12 mm wide, over the printer's 0.1 mm detail edge (issue #280). The CAD
# standard (5°, ≈ 72 segments) puts a 174-stone dome at 1.1 M faces, 2.2 GB peak (analysis/DETAIL_RESULTS.md §4).
MELEE_TESS = (CAD_CHORD_MM, math.radians(CAD_ANG_DEG))
# A bead pin is one radius, so it takes the standard's small-radius relaxation (facets <= 0.05 mm wide): a Ø0.4 bead is
# 794 faces, not 5770. At 5770 a bead, a 320-stone sculpted head's beads alone were 2.8 M faces (CB16, #280).


def bead_tess(bead_d: float) -> tuple[float, float]:
    return cad_tess(bead_d / 2)
SHELL_TOL = 0.005  # mm chord tolerance of a cylindrical pavé shell (plate and clearance slab)
MAX_FACES = DELIVER_FACES  # face budget of a set metal mesh: a deliverable, never decimated below the designer scale (#57)

# --- Measured rules -------------------------------------------------------------------------------

_PRONG_SEAT = seat_rules.bench()["prong_head"]["prong_length_above_girdle"]["above_seat"]
_BEAD = seat_rules.bench()["pave"]["beads"]["diameter"]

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
    # (bench_setting/engine_defaults.yaml; from 3 mm stones up the height follows the crown: _prong_height)
    "prong_height": _PRONG_SEAT["value"],
    "prong_height_range": (_PRONG_SEAT["min"], _PRONG_SEAT["max"]),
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
    "bead_ratio": _BEAD["value"],  # rg154 rule "beads 0.5 × stone"; 50/51 Ø0.60 on ~1.2 stones
    "bead_d_range": (_BEAD["min_mm"], _BEAD["max_mm"]),
    "bead_d_min": _BEAD["figurative"]["min_mm"],  # the smallest bead our designers ship, and so the floor
    "bead_height": 0.75,
    "bead_height_range": (0.65, 0.86),
    # Figurative/curved pavé on small melee (CONVENTIONS §3 "beads Ø0.35–0.45", a1): measured on a1's crown tiles
    # (#260), the Ø0.45 beads stand 0.31 over the polished crown (14.62 → 14.93) round 0.8 melee, against 0.64 for a
    # flat-pavé 0.75 pin there. Bead top = girdle top + 0.39 × stone; at 1.2 that gives 0.63, the flat range's foot.
    "bead_protrusion_ratio": 0.39,
    "bead_height_min": 0.40,
    "bead_embed": 0.2,
    "halo_tier_gap": 0.35,         # halo: centre prong bottoms over the bead tips (≥ 0.3 clearance, #84)
    "bead_rail_offset": 0.31,  # rg154: rails at ±0.31 × stone off a single stone line
    # rg168 halo: beads on r 1.87 at 18° between 0.95 stones on r 1.50 → centres 0.641 apart, girdle overlap
    # ≈ 0.15 × bead Ø (rg154 rail ≈ 0.29). 4 beads per melee at the prong rule's 1/3 buried 15 % of a melee.
    "halo_bead_overlap": 0.2,
    # CONVENTIONS §3 tube/collet (5 (7)): OD ≈ stone + 0.8–1.0; wall 0.4–0.5 at the base → 0.25 at
    # the lip; height ≈ 1.8; open bottom. GROUP_rosegold §4: seat cone to stone Ø, 0.15 below the lip.
    "collet_od_add": 0.8,
    "collet_base_wall": 0.5,
    "collet_base_wall_min": 0.4,
    "collet_lip_wall": 0.25,
    "collet_height": 1.8,
    "collet_seat_below_lip": 0.15,
    # CONVENTIONS §1 head joint: settings sink 0.06–0.21 into the shank top.
    "sink": 0.15,
    # Cast in place (stone_policy SEAT, ST-E04/ST-E06): resin seat = girdle Ø + 0.03 (from resin, no wax figure found); prong and bead
    # tips reach 0.12 above the girdle top so they close over the crown with no setter.
    "cip_fit": 0.03,
    "cip_prong_overhang": 0.12,
}

# Round brilliant proportions used only for the 3DM gem bodies (Tolkowsky-type ideal cut).
GEM = {"table": 0.57, "crown_deg": 34.5, "pavilion_deg": 40.75, "girdle": 0.02}


def _check_prong_d(prong_d: float) -> float:
    if prong_d < RULES["prong_min_d"] - 1e-9:
        raise ValueError(f"prong Ø {prong_d} below the designer floor {RULES['prong_min_d']}")
    return float(prong_d)


def prong_diameter(stone_d: float) -> float:
    """Prong Ø of a round stone in 18k: the shared rule (seat_rules.prong_diameter)."""
    return seat_rules.prong_diameter(stone_d)


def bead_diameter(stone_d: float) -> float:
    return seat_rules.bead_diameter(stone_d)


def crown_height(stone_d: float, crown_deg: float = GEM["crown_deg"]) -> float:
    """Table above the girdle top."""
    return stone_d / 2 * (1 - GEM["table"]) * math.tan(math.radians(crown_deg))


def pave_bead_height(stone_d: float) -> float:
    """Bead pin height over the seat plane for figurative/curved pavé (a1): girdle top + 0.39 × stone, so the bead
    stands a1's 0.31 over the crown on 0.8 melee and closes over the girdle; never over the flat-pavé 0.75 nor
    under `bead_height_min`."""
    h = girdle_top(stone_d) + RULES["bead_protrusion_ratio"] * stone_d
    return float(min(RULES["bead_height"], max(RULES["bead_height_min"], h)))


def pave_pitch(stone_d: float) -> float:
    return stone_d + RULES["pave_gap"]


def cone_depth(stone_d: float, hole_ratio: float | None,
               cone_half_angle_deg: float = RULES["cone_half_angle_deg"]) -> float:
    """Depth of the seat cone from the 0.74 × D rim down to the bore (to the apex when blind).
    At D = 1.5 and hole 0.41–0.45 this gives the measured 0.18–0.21. The cone half-angle matches the
    pavilion (90° − pavilion): diamond/CZ/moissanite 49.25°, corundum 48.3°, low-RI stones 47°."""
    r_top = RULES["cone_rim_ratio"] * stone_d / 2
    r_bot = 0.0 if hole_ratio is None else hole_ratio * stone_d / 2
    return (r_top - r_bot) / math.tan(math.radians(cone_half_angle_deg))


def girdle_height(stone_d: float, kind: str = "seat", pavilion_deg: float = GEM["pavilion_deg"]) -> float:
    """Height of the girdle bottom above the seat plane: the pavilion rests on the cone rim (0.37 D)."""
    if kind == "collet":
        return 0.0
    return (0.5 - RULES["cone_rim_ratio"] / 2) * stone_d * math.tan(math.radians(pavilion_deg))


def girdle_top(stone_d: float, pavilion_deg: float = GEM["pavilion_deg"]) -> float:
    """Height of the girdle top above the seat plane of a seat/prong/pavé stone."""
    return girdle_height(stone_d, "seat", pavilion_deg) + GEM["girdle"] * stone_d


HOLE_PAST = 0.02  # a through-hole runs this far past its depth: stopping on the metal's underside leaves a skin


def open_depth(depth: float, culet: float) -> float:
    """Depth a seat's hole is cut to: `depth` as asked, but never less than the culet's own depth below the seat
    plane plus the culet clearance. A shorter hole leaves the lower pavilion in solid metal, and the stone rides
    up out of its seat (STONES-01: seats asked for a girdle height of depth buried 20 % of the gem)."""
    return max(depth, culet + seat_rules.culet_clearance())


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


def cq_to_manifold(obj, tol: float = TESS_TOL, ang: float = TESS_ANG) -> m3d.Manifold:
    shape = obj.val() if isinstance(obj, cq.Workplane) else obj
    if isinstance(obj, cq.Workplane) and len(obj.vals()) > 1:
        shape = cq.Compound.makeCompound(obj.vals())
    v, t = shape.tessellate(tol, ang)
    tm = trimesh.Trimesh(np.array([p.toTuple() for p in v]), np.array(t), process=True)
    tm.merge_vertices()
    man = trimesh_to_manifold(tm)
    return tag_seat(man, *obj.seat) if hasattr(obj, "seat") else man


def trimesh_to_manifold(tm: trimesh.Trimesh) -> m3d.Manifold:
    mesh = m3d.Mesh(vert_properties=np.asarray(tm.vertices, np.float32),
                    tri_verts=np.asarray(tm.faces, np.uint32))
    man = m3d.Manifold(mesh)
    if man.status() != m3d.Error.NoError:
        raise ValueError(f"mesh is not manifold: {man.status()}")
    if record := tm.metadata.get("seats"):
        # a weld through a trimesh keeps the record: it rides beside the new solid, whose geometry is untouched
        man = man.as_original()
        CARRIED[man.original_id()] = record
    return man


# The seat record: every library seat cutter is tagged where it is made, the mesh kernel carries the tag and the pose
# through every cut and move, and the pose is read back off the finished solid. bench.gem_fit holds each gem against it.
CUTS: dict[int, tuple] = {}
CARRIED: dict[int, list] = {}      # solid rebuilt from a trimesh -> the record that trimesh carried
SEAT_KINDS = ("round", "pave", "collet", "fancy", "head", "flat")
FLAT_OUTLINES = ("round", "oval", "pear", "cushion", "wedge", "marquise", "emerald", "princess")
FLAT_FIT = 0.04                               # room all round a flat-backed stone in its seat
CALIBRATED_CUTS = ("hexagon", "kite", "trapezoid", "halfmoon")  # cut by cad.heads only, on export's own outline
PAVE_UNDER_MM = 0.02                          # bench.pave: a pave stone's girdle middle lies this far under the plane     # tag -> (shape, L, W, the gem's middle above the seat plane, the cutter in its own frame)
def tag_seat(cutter: m3d.Manifold, kind: str, shape: str, L: float, W: float, extra: tuple = ()) -> m3d.Manifold:
    """extra: a fancy seat's pavilion angle, or a head seat's bur."""
    cutter = cutter.as_original()
    CUTS[cutter.original_id()] = (kind, shape, float(L), float(W), tuple(float(v) for v in extra))
    return cutter


def read_seats(man: m3d.Manifold, mesh=None) -> list[tuple[tuple, np.ndarray]]:
    """((kind, shape, L, W, extra), 3x4 pose) of every tagged seat that left a face on this solid."""
    mesh = man.to_mesh() if mesh is None else mesh
    ids = np.asarray(mesh.run_original_id)
    if not len(ids):
        return []
    moved = np.asarray(mesh.run_transform, float)
    # the kernel leaves the transforms out when nothing was moved
    poses = moved.reshape(len(ids), 4, 3) if moved.size else np.tile(np.eye(4, 3), (len(ids), 1, 1))
    out = []
    for tag, moved_by in zip(ids.tolist(), poses):
        pose = moved_by.T
        if tag in CUTS:
            out.append((CUTS[tag], pose))
        for spec, at in CARRIED.get(tag, ()):
            out.append((spec, np.column_stack([pose[:, :3] @ at[:, :3], pose[:, :3] @ at[:, 3] + pose[:, 3]])))
    # one record per seat: every run of the mesh repeats it, and each rebuild from a trimesh multiplies the copies
    return list({(spec, (np.round(pose, 5) + 0.0).tobytes()): (spec, pose) for spec, pose in out}.values())


def seat_level(spec: tuple) -> float:
    """The gem's middle above the seat plane, decided by the kind of seat and never by the record's sender."""
    kind, shape, L, W, extra = spec
    if kind == "pave":
        return -PAVE_UNDER_MM
    if kind == "head":
        from cad import heads                                   # heads is built on this module
        return heads.girdle_z(shape, W) + heads.proportions(shape, W)["girdle"] / 2
    if kind == "fancy":
        return girdle_level(shape, W, *extra)
    if kind == "flat":
        return 0.0                                              # its back lies on the plane
    return girdle_level("round", W, kind="collet" if kind == "collet" else "seat")


@cache
def seat_body(spec: tuple) -> m3d.Manifold:
    """The cutter of a record, rebuilt from kind and size alone, without the light hole (not every seat has one)."""
    kind, shape, L, W, extra = spec
    if kind == "head":
        from cad import heads
        return heads.seat_cutter(shape, L, W, W, **({"bur": extra} if extra else {"hole_ratio": None}))
    if kind == "fancy":
        return fancy_seat_cutter(shape, L, W, W, None, pavilion_deg=extra[0])
    if kind == "flat":
        return flat_seat_cutter(shape, L, W, 0.4 * W)
    return cq_to_manifold((collet_cutter if kind == "collet" else round_seat_cutter)(
        W, W, **({} if kind == "collet" else {"hole_ratio": None})))


def flat_seat_cutter(outline: str | tuple, L: float, W: float, height: float) -> m3d.Manifold:
    """The seat of a flat-backed stone of any outline (a name, or the stone's own points), tagged: a flat bed at z = 0, open
    upwards over the whole stone."""
    import export
    if isinstance(outline, str) and outline not in FLAT_OUTLINES:
        raise ValueError(f"no seat for a flat-backed stone of outline {outline!r}; known: {', '.join(FLAT_OUTLINES)}")
    cs = m3d.CrossSection([export._outline(outline, L, W, 160).tolist()]).offset(FLAT_FIT, m3d.JoinType.Round, 2.0, 96)
    return tag_seat(m3d.Manifold.extrude(cs, height), "flat", outline, L, W)


def seats_from_data(rows: list) -> list[tuple[tuple, np.ndarray]]:
    """Seat records written as plain data by the sandbox, checked at the edge. They only say where to look."""
    out = []
    for row in rows:
        try:
            kind, shape, L, W, extra, pose = row
            L, W, extra = float(L), float(W), tuple(float(v) for v in extra)
            pose = np.asarray(pose, float)
            turn = pose[:, :3]
            own = kind == "flat" and not isinstance(shape, str)                              # a hand-cut stone's own points
            if own:
                shape = tuple((float(x), float(y)) for x, y in shape)
            known = 3 <= len(shape) <= 400 and all(abs(v) <= 40 for p in shape for v in p) if own else (
                shape in (*FANCY_SHAPES, "cabochon", *CALIBRATED_CUTS))
            sound = (kind in SEAT_KINDS and known and 0 < W <= L <= 40
                     and len(extra) == {"fancy": 1, "head": len(extra) and 3}.get(kind, 0)
                     and all(math.isfinite(v) and 0 <= v <= 90 for v in extra)
                     and pose.shape == (3, 4) and np.isfinite(pose).all()
                     and np.allclose(turn.T @ turn, np.eye(3), atol=1e-3))            # turned and moved, never scaled
        except (TypeError, ValueError, IndexError):
            sound = False
        if not sound:
            raise ValueError(f"seat record refused, not a kind, size and pose: {str(row)[:120]}")
        out.append(((kind, shape, L, W, extra), pose))
    return out


def as_one(man: m3d.Manifold) -> m3d.Manifold:
    """man.as_original(), so that a simplify may collapse edges between the solids it was joined from, with the seat
    record it would wipe out."""
    record = read_seats(man)
    man = man.as_original()
    if record:
        CARRIED[man.original_id()] = record
    return man


def join(bodies: list) -> trimesh.Trimesh:
    """(mesh, move) bodies side by side in one mesh, each moved by (x, y, z), their seat records moved with them:
    trimesh.util.concatenate alone drops the record. The geometry is exactly what concatenate gives."""
    moved, record = [], []
    for mesh, move in bodies:
        moved.append(mesh.copy().apply_translation(move))
        for spec, pose in mesh.metadata.get("seats", ()):
            pose = np.array(pose, float)
            pose[:, 3] += move
            record.append((spec, pose))
    out = trimesh.util.concatenate(moved)
    out.metadata["seats"] = record
    return out


def manifold_to_trimesh(man: m3d.Manifold) -> trimesh.Trimesh:
    """metadata['seats'] carries the seat record with its own mesh; a later rebuild of the mesh drops it."""
    mesh = man.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts),
                           metadata={"seats": read_seats(man, mesh)}, process=False)


def place(man: m3d.Manifold, frame: np.ndarray) -> m3d.Manifold:
    return man.transform(np.asarray(frame, float)[:3])


def _revolve(points) -> cq.Workplane:
    """Revolve a closed (r, z) polyline about the local z axis."""
    return cq.Workplane("XZ").polyline(points).close().revolve(360, (0, 0, 0), (0, 1, 0))


# --- Part generators (CadQuery, local frame) ------------------------------------------------------

def round_seat_cutter(stone_d: float, depth: float, hole_ratio: float | None = RULES["hole_ratio"],
                      clearance: float = 1.0,
                      cone_half_angle_deg: float = RULES["cone_half_angle_deg"]) -> cq.Workplane:
    """Cutter for a round stone: a Ø stone clearance above the seat plane, the seat cone from
    0.74 × D at z = 0 down to the through-hole, and the hole (hole_ratio × D) down to −depth, or as deep as the
    culet needs (open_depth).
    hole_ratio=None gives a blind seat (Five-Stone): the cone runs to its apex."""
    d = stone_d
    r_rim = RULES["cone_rim_ratio"] * d / 2
    cd = cone_depth(d, hole_ratio, cone_half_angle_deg)
    pts = [(0, clearance)] if clearance > 0 else [(0, 0)]
    if clearance > 0:
        pts += [(d / 2, clearance), (d / 2, 0)]
    pts += [(r_rim, 0)]
    if hole_ratio is None:
        pts += [(0, -cd)]
    else:
        r_h = hole_ratio * d / 2
        pavilion = max(GEM["pavilion_deg"], 90 - cone_half_angle_deg)
        bottom = -open_depth(depth, r_rim * math.tan(math.radians(pavilion))) - HOLE_PAST
        pts += [(r_h, -cd), (r_h, bottom), (0, bottom)]
    cutter = _revolve(pts)
    cutter.seat = ("round", "round", d, d)      # read by cq_to_manifold
    return cutter


def stone_cutter(stone_d: float, depth: float, hole_ratio: float, fit: float = RULES["cip_fit"],
                 pavilion_deg: float = GEM["pavilion_deg"], crown_deg: float = GEM["crown_deg"],
                 clearance: float = 1.0) -> cq.Workplane:
    """Cast-in-place cutter: the stone body itself, grown by `fit` on the diameter (from resin, no wax figure found: seat =
    girdle Ø + 0.03), at the same height as the setter-set stone (pavilion on the 0.37 D circle of
    the seat plane). The through-hole (never blind: the culet must be open to the investment) runs
    from −depth up into the pavilion; above the crown only the table is cleared, `clearance` high, so
    prongs and beads keep their tips over the crown."""
    if hole_ratio is None:
        raise ValueError("cast in place needs a through-hole (CD-068, CIP-031/032)")
    d = stone_d
    r = d / 2 + fit / 2
    rt = GEM["table"] * d / 2 + fit / 2
    zg = girdle_height(d, "seat", pavilion_deg)
    zc = zg + GEM["girdle"] * d
    crown = crown_height(d, crown_deg)
    r_h = hole_ratio * d / 2
    z_h = zg - (r - r_h) * math.tan(math.radians(pavilion_deg))
    bottom = -open_depth(depth, r * math.tan(math.radians(pavilion_deg)) - zg) - HOLE_PAST
    return _revolve([(0, bottom), (r_h, bottom), (r_h, z_h), (r, zg), (r, zc), (rt, zc + crown),
                     (rt, zc + crown + clearance), (0, zc + crown + clearance)])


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


def prong_positions(stone_d: float, n_prongs: int, start_deg: float | None = None,
                    prong_d: float | None = None):
    pd = prong_diameter(stone_d) if prong_d is None else prong_d
    radius = stone_d / 2 + pd / 2 - RULES["prong_girdle_overlap"] * pd
    start = 180.0 / n_prongs if start_deg is None else start_deg
    angs = [math.radians(start + 360.0 * i / n_prongs) for i in range(n_prongs)]
    return [(radius * math.cos(a), radius * math.sin(a)) for a in angs]


def prong_set(stone_d: float, n_prongs: int = 4, style: str = "waisted",
              height: float = RULES["prong_height"], base_depth: float | None = None,
              start_deg: float | None = None, prong_d: float | None = None,
              check_range: bool = True) -> cq.Workplane:
    """n prongs around a stone, Ø from prong_diameter() (or `prong_d`, e.g. scaled up for soft gold
    or a fragile stone; never below the 0.53 floor), tips `height` above the seat plane, centres
    overlapping the girdle by 1/3 of their Ø. base_depth defaults to cup height + 0.2 embed.
    check_range=False: the caller has set the height by the stone (_prong_height)."""
    lo, hi = RULES["prong_height_range"]
    if check_range and not lo <= height <= hi:
        raise ValueError(f"prong height {height} outside the measured {lo}–{hi}")
    if base_depth is None:
        base_depth = RULES["cup_height"] + RULES["prong_embed"]
    pd = prong_diameter(stone_d) if prong_d is None else _check_prong_d(prong_d)
    one = prong(pd, height, base_depth, style)
    out = cq.Workplane("XY")
    for x, y in prong_positions(stone_d, n_prongs, start_deg, pd):
        out = out.add(one.translate((x, y, 0)).vals())
    return out


def _collet_bore_r(stone_d: float) -> float:
    """Bore radius: stone − 0.2 (the 0.1 ledge the stone sits on), whatever the walls."""
    return (stone_d + RULES["collet_od_add"]) / 2 - RULES["collet_base_wall"]


def collet_lip(stone_d: float, crown_deg: float = GEM["crown_deg"]) -> float:
    """Collet lip above its ledge: over the girdle and half the crown (BZ-001), never under the measured 0.15."""
    return seat_rules.bezel_lip_height(crown_height(stone_d, crown_deg), girdle=GEM["girdle"] * stone_d)


def collet(stone_d: float, height: float = RULES["collet_height"],
           base_wall: float = RULES["collet_base_wall"], lip_wall: float = RULES["collet_lip_wall"],
           lip: float = RULES["collet_seat_below_lip"]) -> cq.Workplane:
    """Tube/collet body (solid frustum; its bore and seat come from collet_cutter). Base OD =
    stone + 0.8, lip OD = stone + 0.5 so the wall is 0.5 at the base and 0.25 at the lip. The walls
    can be thickened (large stones, soft karat, fragile stones); the bore and the ledge stay.
    `height` is the melee tube's (lip 0.15 over the ledge); a taller `lip` adds to it, the ledge stays."""
    bottom = RULES["collet_seat_below_lip"] - height
    r0 = _collet_bore_r(stone_d) + base_wall
    r1 = stone_d / 2 + lip_wall
    return _revolve([(0, bottom), (r0, bottom), (r1, lip), (0, lip)])


def collet_cutter(stone_d: float, bore_depth: float, clearance: float = 1.0) -> cq.Workplane:
    """Seat inside a collet: Ø stone above the ledge (z = 0, the girdle), a 50° cone to the
    bore (stone − 0.2, i.e. 0.5 base wall), the bore down to −bore_depth (open bottom)."""
    d = stone_d
    r_bore = _collet_bore_r(d)
    cd = (d / 2 - r_bore) / math.tan(math.radians(RULES["cone_half_angle_deg"]))
    bottom = -bore_depth
    cutter = _revolve([(0, clearance), (d / 2, clearance), (d / 2, 0), (r_bore, -cd),
                       (r_bore, bottom), (0, bottom)])
    cutter.seat = ("collet", "round", d, d)      # read by cq_to_manifold
    return cutter


def bead_pin(diameter: float, height: float = RULES["bead_height"],
             embed: float = RULES["bead_embed"]) -> cq.Workplane:
    """Domed bead pin: top of the dome at z = height above the seat plane, embedded `embed` below. Flat pavé uses
    0.65–0.86; figurative pavé on small melee goes down to `bead_height_min` (`pave_bead_height`)."""
    lo, hi = RULES["bead_height_min"], RULES["bead_height_range"][1]
    if not lo <= height <= hi:
        raise ValueError(f"bead height {height} outside the measured {lo}–{hi}")
    return prong(diameter, height, embed, "straight")


@cache
def _cached(kind: str, *args, tess: tuple = (TESS_TOL, TESS_ANG)) -> m3d.Manifold:
    makers = {"seat_cutter": round_seat_cutter, "stone_cutter": stone_cutter, "cup": seat_cup,
              "prongs": prong_set,
              "collet": collet, "collet_cutter": collet_cutter, "bead": bead_pin, "prong": prong}
    man = cq_to_manifold(makers[kind](*args), *tess)
    if kind == "stone_cutter":      # cast in place and tension seats are recorded like every other
        man = tag_seat(man, "round", "round", args[0], args[0])
    return man


# --- Settings -------------------------------------------------------------------------------------

class StoneSlot(tuple):
    """One placed stone: unpacks as (stone_d, frame at the seat plane, kind) like before, and carries
    `stone_type`, `pavilion_deg` and `crown_deg` for the 3DM gem body. Fancy cuts carry `shape` and
    `length` (stone_d is then the width)."""

    def __new__(cls, stone_d, frame, kind, stone_type="diamond", pavilion_deg=GEM["pavilion_deg"],
                crown_deg=GEM["crown_deg"], shape="round", length=None):
        obj = super().__new__(cls, (stone_d, frame, kind))
        obj.stone_type, obj.pavilion_deg, obj.crown_deg = stone_type, pavilion_deg, crown_deg
        obj.shape, obj.length = shape, stone_d if length is None else length
        return obj


@dataclass
class Setting:
    """Placed setting, in world coordinates. apply_settings unions `bases`, subtracts `cutters`,
    unions `retainers` (so seat cuts never notch prongs or beads), then subtracts `post_cutters`
    (cast in place: the stone body notches the prongs and beads it is held by)."""
    kind: str
    stone_d: float
    bases: list = field(default_factory=list)
    cutters: list = field(default_factory=list)
    retainers: list = field(default_factory=list)
    stones: list = field(default_factory=list)  # StoneSlot (stone_d, frame at the seat plane, kind)
    meta: dict = field(default_factory=dict)
    post_cutters: list = field(default_factory=list)


def _cip_tip(stone_d: float, pavilion_deg: float, overhang: float) -> float:
    """Lowest retainer tip above the seat plane that still closes `overhang` over the girdle top."""
    return girdle_top(stone_d, pavilion_deg) + overhang


def _prong_height(stone_d: float, asked: float | None, prong_d: float, cast_in_place: bool, overhang: float,
                  pavilion_deg: float, crown_deg: float) -> float:
    """Prong tip above the seat plane. None: the shared rule (seat_rules: left long for the setter, or the set
    position when cast in place). An asked height outside the measured range is refused, and one that would not
    reach over the girdle is raised to the lowest tip that holds the stone (STONES-04)."""
    gt, crown = girdle_top(stone_d, pavilion_deg), crown_height(stone_d, crown_deg)
    least = seat_rules.prong_tip_set(stone_d, gt, prong_d)
    if cast_in_place:
        least = max(least, _cip_tip(stone_d, pavilion_deg, overhang))
    rule = max(least, RULES["prong_height"]) if cast_in_place else seat_rules.prong_tip(stone_d, gt, crown)
    if asked is None:
        return max(least, rule)
    lo, hi = RULES["prong_height_range"]
    if not lo <= asked <= max(hi, rule):
        raise ValueError(f"prong height {asked} on a {stone_d} mm stone is outside {lo}–{max(hi, rule):.2f}")
    return max(least, asked)


def _gem(stone_type, pavilion_deg, crown_deg):
    return {"stone_type": stone_type, "pavilion_deg": pavilion_deg, "crown_deg": crown_deg}


def prong_head(stone_d: float, surface_frame: np.ndarray, n_prongs: int = 4, style: str = "waisted",
               cup_height: float = RULES["cup_height"], sink: float = RULES["sink"],
               hole_ratio: float | None = RULES["hole_ratio"], prong_height: float | None = None,
               start_deg: float | None = None, prong_d: float | None = None,
               cone_half_angle_deg: float = RULES["cone_half_angle_deg"], cast_in_place: bool = False,
               seat_fit: float = 0.0, prong_overhang: float = RULES["cip_prong_overhang"],
               stone_type: str = "diamond", pavilion_deg: float = GEM["pavilion_deg"],
               crown_deg: float = GEM["crown_deg"]) -> Setting:
    """Cup + seat + prongs standing on a metal surface. surface_frame: origin on the surface, z out.
    The cup sinks `sink` into the surface (0.06–0.21 measured); the bore runs through the cup.
    cast_in_place: the seat is the stone body + seat_fit, cut after the prongs, and the tips rise to
    at least girdle top + prong_overhang so they close over the crown. prong_height None: by the stone
    (_prong_height). A stone deeper than the cup has its hole run on into the host (open_depth)."""
    pd = prong_diameter(stone_d) if prong_d is None else _check_prong_d(prong_d)
    prong_height = _prong_height(stone_d, prong_height, pd, cast_in_place, prong_overhang, pavilion_deg, crown_deg)
    seat = offset_frame(surface_frame, dz=cup_height - sink)
    base_depth = cup_height + RULES["prong_embed"]
    if cast_in_place:
        cutters, post = [], [place(_cached("stone_cutter", stone_d, cup_height, hole_ratio, seat_fit,
                                           pavilion_deg, crown_deg, 1.0), seat)]
    else:
        cutters = [place(_cached("seat_cutter", stone_d, cup_height, hole_ratio, 1.0,
                                 cone_half_angle_deg), seat)]
        post = []
    return Setting(
        kind="prong", stone_d=stone_d,
        bases=[place(_cached("cup", stone_d, cup_height), seat)],
        cutters=cutters, post_cutters=post,
        retainers=[place(_cached("prongs", stone_d, n_prongs, style, prong_height, base_depth,
                                 start_deg, pd, False, tess=bead_tess(pd)), seat)],
        stones=[StoneSlot(stone_d, seat, "seat", stone_type, pavilion_deg, crown_deg)],
        meta={"seat_frame": seat, "prong_d": pd, "n_prongs": n_prongs,
              "prong_xy": prong_positions(stone_d, n_prongs, start_deg, pd), "prong_height": prong_height,
              "hole_d": None if hole_ratio is None else hole_ratio * stone_d, "cup_height": cup_height,
              "cone_half_angle_deg": cone_half_angle_deg, "cast_in_place": cast_in_place,
              "seat_fit": seat_fit, **_gem(stone_type, pavilion_deg, crown_deg)},
    )


def cluster_head(stones: list, cup_height: float = RULES["cup_height"],
                 hole_ratio: float | None = RULES["hole_ratio"], prong_height: float | None = None,
                 style: str = "waisted", prong_d: float | None = None,
                 cone_half_angle_deg: float = RULES["cone_half_angle_deg"], cast_in_place: bool = False,
                 seat_fit: float = 0.0, prong_overhang: float = RULES["cip_prong_overhang"],
                 stone_type: str = "diamond", pavilion_deg: float = GEM["pavilion_deg"],
                 crown_deg: float = GEM["crown_deg"]) -> Setting:
    """Cluster of cups with shared prongs (rg180/rg188 7-stone flowers). stones: [(stone_d,
    seat_frame)], all with the same axis. One prong at each triangle centroid of touching stones
    (shared by 3, as measured on rg180: inner prongs 0.83–0.88 from all three), then outer prongs
    pointing away from the cluster until every stone has 3. Tips rise prong_height above the highest
    rim they hold; bases reach 0.2 below the lowest cup they touch. prong_d replaces every prong Ø
    (the policy's karat/fragility-scaled value); the rest as in prong_head."""
    if hole_ratio is None and cast_in_place:
        raise ValueError("cast in place needs a through-hole (CD-068, CIP-031/032)")
    pd_of = (lambda d: _check_prong_d(prong_d)) if prong_d is not None else prong_diameter
    prong_height = max(_prong_height(d, prong_height, pd_of(d), cast_in_place, prong_overhang, pavilion_deg,
                                     crown_deg) for d, _ in stones)
    ref = stones[0][1]
    inv = np.linalg.inv(ref)
    loc = np.array([(inv @ f[:, 3])[:3] for _, f in stones])
    for _, f in stones:
        if np.dot(f[:3, 2], ref[:3, 2]) < 0.999:
            raise ValueError("cluster stones must share one axis")
    ds = np.array([d for d, _ in stones])
    xy, rim = loc[:, :2], loc[:, 2]
    pmax = pd_of(ds.max())
    prongs = []  # (xy, holder indices, prong Ø)
    if len(stones) >= 3:
        from scipy.spatial import Delaunay
        for tri in Delaunay(xy).simplices:
            if all(np.linalg.norm(xy[i] - xy[j]) <= (ds[i] + ds[j]) / 2 + pmax
                   for i, j in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[0], tri[2]))):
                prongs.append((xy[tri].mean(0), list(tri), pd_of(ds[tri].max())))
    centre = xy.mean(0)
    for i, d in enumerate(ds):
        pd = pd_of(d)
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
                 meta={"prongs": [], "seat_frames": [f for _, f in stones], "cup_height": cup_height,
                       "prong_height": prong_height, "cone_half_angle_deg": cone_half_angle_deg,
                       "cast_in_place": cast_in_place, "seat_fit": seat_fit,
                       **_gem(stone_type, pavilion_deg, crown_deg)})
    for (d, f) in stones:
        st.bases.append(place(_cached("cup", d, cup_height, tess=MELEE_TESS), f))
        if cast_in_place:
            st.post_cutters.append(place(_cached("stone_cutter", d, cup_height, hole_ratio, seat_fit,
                                                 pavilion_deg, crown_deg, 1.0, tess=MELEE_TESS), f))
        else:
            st.cutters.append(place(_cached("seat_cutter", d, cup_height, hole_ratio, 1.0,
                                            cone_half_angle_deg, tess=MELEE_TESS), f))
        st.stones.append(StoneSlot(d, f, "seat", stone_type, pavilion_deg, crown_deg))
    for p, holders, pd in prongs:
        top = max(rim[h] for h in holders) + prong_height
        base = min(rim[h] for h in holders) - cup_height - RULES["prong_embed"]
        z0 = max(rim[h] for h in holders)
        one = _cached("prong", round(pd, 4), round(prong_height, 4), round(z0 - base, 4), style, tess=bead_tess(pd))
        st.retainers.append(place(one, ref @ _translation(p[0], p[1], z0)))
        st.meta["prongs"].append({"xy": p, "holders": holders, "d": pd, "tip_z": top,
                                  "world": (ref @ [p[0], p[1], z0, 1.0])[:3]})
    return st


def _translation(x, y, z):
    t = np.eye(4)
    t[:3, 3] = x, y, z
    return t


def _ring_beads(R, n, stone_d, bd, overlap=RULES["halo_bead_overlap"]):
    """Radii of the two bead circles (inside, outside) at the half-pitch angles of n stones on radius R,
    where a bead of Ø bd overlaps both neighbouring girdles by `overlap` × its Ø."""
    a = math.pi / n
    D = stone_d / 2 + bd / 2 - overlap * bd
    disc = D * D - (R * math.sin(a)) ** 2
    if disc <= 0:  # the gap is wider than a bead reaches across: the bead sits in the gap
        return R * math.cos(a), R * math.cos(a)
    return R * math.cos(a) - math.sqrt(disc), R * math.cos(a) + math.sqrt(disc)


def halo_head(centre_d: float, halo_d: float, surface_frame: np.ndarray, n_halo: int | None = None,
              centre_prongs: int = 4, plate: float = 0.95, sink: float = RULES["sink"],
              cup_height: float = RULES["cup_height"], prong_height: float | None = None,
              bead_height: float = RULES["bead_height"], hole_ratio: float | None = RULES["hole_ratio"],
              prong_d: float | None = None, style: str = "waisted",
              cone_half_angle_deg: float = RULES["cone_half_angle_deg"], stone_type: str = "diamond",
              pavilion_deg: float = GEM["pavilion_deg"], crown_deg: float = GEM["crown_deg"], *, karat: int) -> Setting:
    """Halo: a centre stone in its own prong head, raised over a ring of melee seated in a plate
    (rg168, analysis/pairs/rg168.md). No prong is shared between the centre and the halo
    (cluster_head's shared triangle prongs buried 17–24 % of the centre stone, issue #84).

    - Halo plate (rg168): Ø = centre + 2 × halo + 0.2, 0.95 thick, from `sink` below the surface;
      melee on radius (centre + halo) / 2 + 0.05, n = as many as fit at the pavé gap 0.05.
    - Melee: a seat + through-hole per stone, cut into the plate top; 2 outer and 2 inner bead pins
      at the half-pitch angles, each overlapping both neighbouring girdles by 0.2 × its Ø (rg168: 10 beads
      on r 1.87 between the 10 halo seats, ≈ 0.15 × Ø).
    - Centre: prong_head whose cup stands on a hollow post inside the halo, lifted so its prongs start
      above the bead tips (its prongs reach over the melee in plan, so they must clear them in height);
      the post bore continues the centre's light hole through the plate.
    surface_frame: origin on the host surface, z out. Cast in place is not offered here (melee in a
    plate are set after casting, CIP rules in stone_policy)."""
    c, m = float(centre_d), float(halo_d)
    R = (c + m) / 2 + 0.05
    n = n_halo or int(math.floor(2 * math.pi * R / pave_pitch(m)))
    if 2 * R * math.sin(math.pi / n) < m + 0.02:
        raise ValueError(f"{n} halo stones of {m} do not fit on radius {R:.3f}")
    bd = pave_bead(m, karat)
    r_in, r_out = _ring_beads(R, n, m, bd)
    top = plate - sink                                  # plate top = melee seat plane
    od = max(c + 2 * m + 0.2, 2 * (r_out + bd / 2) + 0.1)
    st = Setting(kind="halo", stone_d=c)
    st.bases.append(place(m3d.Manifold.cylinder(plate, od / 2, od / 2, 96).translate([0, 0, -sink]),
                          surface_frame))
    # melee seats and beads
    seat_xy = [R * np.array([math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n)]) for i in range(n)]
    bead_xy = [rb * np.array([math.cos(2 * math.pi * (i + 0.5) / n), math.sin(2 * math.pi * (i + 0.5) / n)])
               for i in range(n) for rb in (r_in, r_out)]
    seat_frames = [surface_frame @ _translation(x, y, top) for x, y in seat_xy]
    bead_frames = [surface_frame @ _translation(x, y, top) for x, y in bead_xy]
    cutter = _cached("seat_cutter", m, plate + 0.05, hole_ratio, 0.0, cone_half_angle_deg, tess=MELEE_TESS)
    st.cutters += [place(cutter, f) for f in seat_frames]
    bead = _cached("bead", bd, bead_height, RULES["bead_embed"], tess=bead_tess(bd))
    st.retainers.append(m3d.Manifold.batch_boolean([place(bead, f) for f in bead_frames], m3d.OpType.Add))
    # host metal above the plate would bury the melee: clear the halo annulus up to under the centre cup
    # centre prong bottoms (prong_embed below the centre's surface) clear the bead tips by the 0.3 casting
    # clearance (CONVENTIONS §5; printed or injected wax takes the same: wax_printed_minimums gap 0.3)
    lift = bead_height + RULES["prong_embed"] + RULES["halo_tier_gap"]
    post_r = max(min(c / 2, R - m / 2 - 0.05), (hole_ratio or 0.3) * c / 2 + 0.3)
    slab = (m3d.Manifold.cylinder(lift - 0.25, od / 2 + 0.3, od / 2 + 0.3, 96)
            - m3d.Manifold.cylinder(lift, post_r, post_r, 96).translate([0, 0, -0.1]))
    st.cutters.append(place(slab.translate([0, 0, top]), surface_frame))
    # centre: its own prong head on a hollow post
    centre = prong_head(c, offset_frame(surface_frame, dz=top + lift + sink), n_prongs=centre_prongs,
                        style=style, cup_height=cup_height, sink=sink, hole_ratio=hole_ratio,
                        prong_height=prong_height, prong_d=prong_d, cone_half_angle_deg=cone_half_angle_deg,
                        stone_type=stone_type, pavilion_deg=pavilion_deg, crown_deg=crown_deg,
                        start_deg=45.0 if centre_prongs == 4 else None)
    st.bases.append(place(m3d.Manifold.cylinder(lift + plate, post_r, post_r, 96).translate([0, 0, -sink]),
                          surface_frame))
    st.bases += centre.bases
    st.cutters += centre.cutters
    if hole_ratio is not None:
        bore = hole_ratio * c / 2
        st.cutters.append(place(m3d.Manifold.cylinder(top + lift + sink + 0.1, bore, bore, 48)
                                .translate([0, 0, -sink - 0.05]), surface_frame))
    st.retainers += centre.retainers
    st.stones = list(centre.stones) + [StoneSlot(m, f, "seat", stone_type, pavilion_deg, crown_deg)
                                       for f in seat_frames]
    st.meta = {"centre": centre.meta, "seat_frame": centre.meta["seat_frame"], "halo_seat_frames": seat_frames,
               "bead_frames": bead_frames, "bead_d": bd, "bead_height": bead_height, "n_halo": n,
               "halo_radius": R, "bead_radii": (r_in, r_out), "halo_od": od, "plate": plate, "post_r": post_r,
               "centre_lift": lift, "prong_d": centre.meta["prong_d"], "n_prongs": centre_prongs,
               "beads_per_stone": _beads_per_stone(seat_xy, bead_xy, m, bd),
               "hole_d": None if hole_ratio is None else hole_ratio * c, "cast_in_place": False,
               **_gem(stone_type, pavilion_deg, crown_deg)}
    return st


def seat_only(stone_d: float, seat_frame: np.ndarray, depth: float,
              hole_ratio: float | None = RULES["hole_ratio"],
              cone_half_angle_deg: float = RULES["cone_half_angle_deg"], cast_in_place: bool = False,
              seat_fit: float = 0.0, stone_type: str = "diamond", pavilion_deg: float = GEM["pavilion_deg"],
              crown_deg: float = GEM["crown_deg"]) -> Setting:
    """A seat cut straight into existing metal (bead-set or blind channel seats). Cast in place cuts
    the stone body + seat_fit instead (after any retainers of other settings)."""
    if cast_in_place:
        cutters, post = [], [place(_cached("stone_cutter", stone_d, depth, hole_ratio, seat_fit,
                                           pavilion_deg, crown_deg, 1.0), seat_frame)]
    else:
        cutters = [place(_cached("seat_cutter", stone_d, depth, hole_ratio, 1.0, cone_half_angle_deg),
                         seat_frame)]
        post = []
    return Setting(kind="seat", stone_d=stone_d, cutters=cutters, post_cutters=post,
                   stones=[StoneSlot(stone_d, seat_frame, "seat", stone_type, pavilion_deg, crown_deg)],
                   meta={"seat_frame": seat_frame, "cone_half_angle_deg": cone_half_angle_deg,
                         "cast_in_place": cast_in_place, "seat_fit": seat_fit,
                         "hole_d": None if hole_ratio is None else hole_ratio * stone_d,
                         **_gem(stone_type, pavilion_deg, crown_deg)})


def collet_setting(stone_d: float, surface_frame: np.ndarray, height: float = RULES["collet_height"],
                   sink: float = RULES["sink"], host_depth: float = 0.5,
                   base_wall: float | None = None, lip_wall: float | None = None,
                   cast_in_place: bool = False, stone_type: str = "diamond",
                   pavilion_deg: float = GEM["pavilion_deg"], crown_deg: float = GEM["crown_deg"]) -> Setting:
    """Tube/collet standing on a surface (bottom sunk `sink`). The bore continues `host_depth` into
    the host below; pass the host thickness for a through light hole (the rg tube posts are flush
    with the finger hole and open both ends); it is cut deeper when the culet needs it. Walls by the
    stone's size (seat_rules.bezel_walls, never under the designers' 0.5 → 0.25) unless the policy sets them.
    Never cast in place: a closed bezel hides the stone from the investment (CIP-031/037)."""
    if cast_in_place:
        raise ValueError("collets are never cast in place (CIP-031, CIP-037)")
    rule_base, rule_lip = seat_rules.bezel_walls(stone_d)
    base_wall = max(RULES["collet_base_wall"], rule_base) if base_wall is None else base_wall
    lip_wall = max(RULES["collet_lip_wall"], rule_lip) if lip_wall is None else lip_wall
    if base_wall < RULES["collet_base_wall_min"] - 1e-9 or lip_wall < RULES["collet_lip_wall"] - 1e-9:
        raise ValueError(f"collet walls {base_wall}/{lip_wall} below the designer floors 0.4/0.25")
    ledge = height - RULES["collet_seat_below_lip"] - sink
    seat = offset_frame(surface_frame, dz=ledge)
    lip = collet_lip(stone_d, crown_deg)
    bore = open_depth(ledge + host_depth, stone_d / 2 * math.tan(math.radians(pavilion_deg)))
    return Setting(kind="collet", stone_d=stone_d,
                   bases=[place(_cached("collet", stone_d, height, base_wall, lip_wall, lip), seat)],
                   cutters=[place(_cached("collet_cutter", stone_d, bore, lip + 1.0), seat)],
                   stones=[StoneSlot(stone_d, seat, "collet", stone_type, pavilion_deg, crown_deg)],
                   meta={"seat_frame": seat, "height": height, "base_wall": base_wall, "lip_wall": lip_wall,
                         "lip": lip, "bore_depth": bore,
                         **_gem(stone_type, pavilion_deg, crown_deg)})


# --- Centre stones of every cut: stone-body seat and open gallery (issue #81) ---------------------
# AI meshes model the centre stone as solid metal (analysis/PHASE3_RESULTS.md: H6's 7 mm princess is a
# ≈ 100 mm³ block). fancy_seat removes that body for every cut and seats the stone; open_gallery pierces
# the basket under it, the way the designers save metal under solitaires and halos (H6's designer head).
# Outline in the local XY plane: length L along x, width W along y; pear and heart point to +x
# (engine/export.py's gem solids use the same frame).

FANCY_SHAPES = ("round", "oval", "pear", "marquise", "cushion", "wedge", "princess", "emerald", "radiant", "asscher",
                "heart", "baguette", "lozenge", "trillion")
# Pavilion depth / W, relative to the round brilliant's 0.431 (engine/export.py CUTS: princess 0.60, cushion
# 0.50, emerald and asscher 0.47, radiant 0.49, baguette 0.45, oval/pear/marquise 0.43, lozenge 0.36). Heart follows pear.
PAVILION_REL = {"round": 1.0, "oval": 0.998, "pear": 0.998, "marquise": 0.998, "heart": 0.998,
                "cushion": 1.16, "wedge": 1.16, "princess": 1.392, "radiant": 1.137, "emerald": 1.090, "asscher": 1.090,
                "baguette": 1.044, "lozenge": 0.835, "trillion": 0.627,  # trillion: cut_proportions.csv tr_depth_kd
                "hexagon": 1.044, "kite": 0.928, "trapezoid": 1.044, "halfmoon": 1.044}  # export.CUTS / the round's
CORNER_CUT = {"princess": 0.02, "radiant": 0.10, "emerald": 0.15, "asscher": 0.20, "baguette": 0.0}  # corner chamfer / W
GALLERY = {
    # Openings in the basket wall, as a fraction of the stone width; the corner posts between them
    # keep ≥ 0.36 W of the wall at 0.4 W (a 4-post basket, CONVENTIONS §3 open heads).
    "window_ratio": 0.40,
    "window_min_h": 0.5,  # mm: a lower window is a slot the investment does not fill reliably
    "seat_ledge": 0.5,    # mm of full ring kept under the seat plane (the bearing the setter cuts into)
    "core_min_scale": 0.2,  # a head-following core narrower than 0.2 × the footprint saves too little to cut
    "core_step": 0.2,     # mm between the levels at which a head-following core is checked against the head
}


def _ccw(p: np.ndarray) -> np.ndarray:
    area = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
    return p if area > 0 else p[::-1]


WEDGE_TAPER = 0.3  # share of its width that a wedge cut loses from its +x end to its -x end


def _taper(u):
    return 1.0 - WEDGE_TAPER * (1.0 - np.asarray(u, float)) / 2


_U = np.linspace(-1.0, 1.0, 4001)
_WEDGE_WIDEST = float(((1.0 - _U ** 4) ** 0.25 * _taper(_U)).max())  # the cushion's rounded square, once narrowed


def wedge_taper(u):
    """What narrows a cushion outline to the wedge cut at u = x / half-length, so that its widest place is W."""
    return _taper(u) / _WEDGE_WIDEST


def stone_outline(shape: str, L: float, W: float, n: int = 96) -> np.ndarray:
    """Girdle outline of a cut, (n, 2) counter-clockwise, centred on its bounding box."""
    if shape not in (*FANCY_SHAPES, *CALIBRATED_CUTS):
        raise ValueError(f"unknown cut {shape!r}; known: {(*FANCY_SHAPES, *CALIBRATED_CUTS)}")
    if shape in ("round", "asscher"):
        L = W
    if shape == "trillion" or shape in CALIBRATED_CUTS:  # the 3DM gem's own outline (trillion: three bowed sides)
        import export
        return export._outline(shape, L, W, n)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    a, b = L / 2, W / 2
    if shape in ("round", "oval"):
        p = np.c_[a * c, b * s]
    elif shape == "marquise":  # two circular arcs meeting at the points (vesica)
        R = (a * a + b * b) / (2 * b)
        x = a * np.cos(np.linspace(0, np.pi, n // 2 + 1))
        y = np.sqrt(np.maximum(R * R - x * x, 0)) - (R - b)
        p = np.r_[np.c_[x, y], np.c_[-x[1:-1], -y[1:-1]]]
    elif shape == "pear":  # round end (Ø W) at -x, a tapering point at +x
        if L < W:
            raise ValueError("pear: length must be ≥ width")
        x0 = -a + b
        th = np.linspace(np.pi / 2, 3 * np.pi / 2, n // 2 + 1)
        back = np.c_[x0 + b * np.cos(th), b * np.sin(th)]
        u = np.linspace(0, 1, n // 2 + 1)[1:-1]
        x = x0 + u * (a - x0)
        front_lo = np.c_[x, -b * (1 - u * u)]
        p = np.r_[back, front_lo, [(a, 0.0)], front_lo[::-1] * [1, -1]]
    elif shape == "heart":
        # a heart brilliant, point at +x: round lobes (radius r about (0, ±h)) that meet in a cleft of a seventh of the
        # length, then slightly bowed flanks to a point of about 90 degrees; only the cleft turns inwards
        r, h, turn, tip = 0.53, 0.47, math.radians(75), 1.47
        th = np.linspace(turn, np.pi + math.asin(h / r), n // 4 + 1)
        lobe = np.c_[r * np.cos(th), h + r * np.sin(th)]
        knee = lobe[0] + 0.55 * np.array([math.sin(turn), -math.cos(turn)])
        u = np.linspace(0, 1, n // 4 + 1)[:-1, None]
        flank = (1 - u) ** 2 * np.array([tip, 0.0]) + 2 * u * (1 - u) * knee + u * u * lobe[0]
        half = np.r_[flank, lobe]                     # point, flank, lobe, cleft
        q = np.r_[half, half[-2:0:-1] * [1, -1]]
        p = (q - (q.min(0) + q.max(0)) / 2) / np.ptp(q, axis=0) * [L, W]
    elif shape == "lozenge":  # a rhombus: its points on the axes, four straight sides between them
        p = np.array([(a, 0.0), (0.0, b), (-a, 0.0), (0.0, -b)])
    elif shape in ("cushion", "wedge"):
        e = 0.5
        p = np.c_[a * np.sign(c) * np.abs(c) ** e, b * np.sign(s) * np.abs(s) ** e]
        if shape == "wedge":  # a cushion narrowed towards -x: the stones of a ring round a centre stone
            p[:, 1] *= wedge_taper(p[:, 0] / a)
    else:
        k = CORNER_CUT[shape] * W
        poly = np.array([(a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k),
                         (-a + k, -b), (a - k, -b)])
        p = poly if k > 0 else poly[::2]
    p = p - (p.min(0) + p.max(0)) / 2
    return _ccw(np.asarray(p, float))


def _section(shape, L, W, grow=0.0) -> m3d.CrossSection:
    cs = m3d.CrossSection([stone_outline(shape, L, W).tolist()])
    return cs.offset(grow, m3d.JoinType.Round, 2.0, 48) if grow else cs


def pavilion_depth(shape: str, W: float, pavilion_deg: float = GEM["pavilion_deg"]) -> float:
    return PAVILION_REL[shape] * W / 2 * math.tan(math.radians(pavilion_deg))


def fancy_girdle_height(shape: str, W: float, pavilion_deg: float = GEM["pavilion_deg"]) -> float:
    """Girdle bottom above the seat plane: the pavilion rests on the 0.74 rim, as girdle_height for rounds."""
    return (1 - RULES["cone_rim_ratio"]) * pavilion_depth(shape, W, pavilion_deg)


def seat_levels(shape: str, w: float) -> tuple[float, float]:
    """(girdle top above the seat plane, crown height) of a stone `w` wide; a cut without a pavilion of its own
    (a cabochon) counts as round."""
    zg = fancy_girdle_height(shape, w) if shape in PAVILION_REL else girdle_height(w)
    return zg + GEM["girdle"] * w, crown_height(w)


def _body(cs: m3d.CrossSection, pav: float, girdle: float, crown: float, table: float) -> m3d.Manifold:
    """Pavilion to a culet point (z −pav … 0), girdle (0 … girdle), crown to the table: girdle bottom at z = 0."""
    p = m3d.Manifold.extrude(cs, pav, scale_top=(0.0, 0.0)).mirror((0, 0, 1))
    g = m3d.Manifold.extrude(cs, girdle)
    c = m3d.Manifold.extrude(cs, crown, scale_top=(table, table)).translate((0, 0, girdle))
    return m3d.Manifold.batch_boolean([p, g, c], m3d.OpType.Add)


def fancy_body(shape: str, L: float, W: float, pavilion_deg: float = GEM["pavilion_deg"],
               crown_deg: float = GEM["crown_deg"], grow: float = 0.0) -> m3d.Manifold:
    """Gem body of any cut (girdle bottom at z = 0), grown by `grow` all round. 3DM body and CIP cutter."""
    cs = _section(shape, L, W, grow / 2)
    crown = crown_height(W, crown_deg)
    return _body(cs, pavilion_depth(shape, W, pavilion_deg) + grow / 2, GEM["girdle"] * W, crown, GEM["table"])


def fancy_seat_cutter(shape: str, L: float, W: float, depth: float, hole_ratio: float | None,
                      fit: float = 0.0, cast_in_place: bool = False, clearance: float = 1.0,
                      pavilion_deg: float = GEM["pavilion_deg"], crown_deg: float = GEM["crown_deg"]) -> m3d.Manifold:
    """Seat for a stone of any cut, local frame z = 0 at the seat plane. Removes the stone body the AI made in
    metal: the pavilion (+ fit) seated with its girdle at fancy_girdle_height, the through-hole
    (hole_ratio × outline) down to −depth, and above the girdle the full outline `clearance` over the crown
    (setter-set: the opening is the stone's, so it drops in) or only the table (cast in place: the crown
    stays covered by the retainers, as stone_cutter)."""
    zg = fancy_girdle_height(shape, W, pavilion_deg)
    crown = crown_height(W, crown_deg)
    top = GEM["girdle"] * W + crown + clearance
    parts = [fancy_body(shape, L, W, pavilion_deg, crown_deg, fit).translate((0, 0, zg))]
    cs = _section(shape, L, W, fit / 2)
    if cast_in_place:
        parts.append(m3d.Manifold.extrude(cs.scale((GEM["table"], GEM["table"])), clearance)
                     .translate((0, 0, zg + top - clearance)))
    else:
        parts.append(m3d.Manifold.extrude(cs, top).translate((0, 0, zg)))
    if hole_ratio is not None:
        h = cs.scale((hole_ratio, hole_ratio))
        bottom = -open_depth(depth, pavilion_depth(shape, W, pavilion_deg) + fit / 2 - zg) - HOLE_PAST
        parts.append(m3d.Manifold.extrude(h, zg - bottom).translate((0, 0, bottom)))
    cutter = m3d.Manifold.batch_boolean(parts, m3d.OpType.Add)
    return tag_seat(cutter, "fancy", shape, L, W, (pavilion_deg,))


def fancy_seat(shape: str, L: float, W: float, seat_frame: np.ndarray, depth: float,
               hole_ratio: float | None = RULES["hole_ratio"], cast_in_place: bool = False,
               seat_fit: float = 0.0, stone_type: str = "diamond", pavilion_deg: float = GEM["pavilion_deg"],
               crown_deg: float = GEM["crown_deg"], cone_half_angle_deg: float | None = None) -> Setting:
    """seat_only for a centre stone of any cut (round included): the stone body is cut out of the AI's
    metal and the stone seated in it. Cast in place cuts after any retainers (post_cutters).
    cone_half_angle_deg is accepted for stone_policy's seat_only kwargs; the bearing follows the pavilion."""
    if cast_in_place and hole_ratio is None:
        raise ValueError("cast in place needs a through-hole (CD-068, CIP-031/032)")
    if shape in ("round", "asscher"):
        L = W
    cut = place(fancy_seat_cutter(shape, L, W, depth, hole_ratio, seat_fit, cast_in_place, 1.0,
                                  pavilion_deg, crown_deg), seat_frame)
    slot = StoneSlot(W, seat_frame, "seat", stone_type, pavilion_deg, crown_deg, shape, L)
    return Setting(kind="seat", stone_d=W, cutters=[] if cast_in_place else [cut],
                   post_cutters=[cut] if cast_in_place else [], stones=[slot],
                   meta={"seat_frame": seat_frame, "shape": shape, "size_mm": (L, W),
                         "girdle_z": fancy_girdle_height(shape, W, pavilion_deg), "cast_in_place": cast_in_place,
                         "seat_fit": seat_fit, "hole_d": None if hole_ratio is None else hole_ratio * W,
                         **_gem(stone_type, pavilion_deg, crown_deg)})


# --- A single stone set into an AI form (centre, side, accent) --------------------------------------

# cuts seated from a photo's reading: their sizes snap to the trade's (calibrated_sizes.csv), which has none for a lozenge
SEATED_SHAPES = tuple(s for s in FANCY_SHAPES if s != "lozenge") + ("cabochon",)
CABOCHON_IN_BEZEL = 0.33  # BZ-015: about a third of a cabochon's height sits inside its bezel
RIM_BELOW = 1.0           # mm the rim goes under the seat plane, to fuse with the form
HELD_RING = 0.15          # mm outside the outline where the metal that holds the stone is looked for


def girdle_half(shape: str, W: float) -> float:
    """Half the girdle band of the stone as it is drawn, delivered and checked (export.gem_mesh)."""
    import export
    return export.CUTS.get(shape, export.CUTS["round"])[2] * W / 2


def girdle_level(shape: str, W: float, pavilion_deg: float = GEM["pavilion_deg"], kind: str = "seat") -> float:
    """The girdle's middle above the seat plane: export.Stone's position, with its pavilion on the seat's rim (kind
    "seat") or its girdle on the plane ("collet"). A cabochon sits with its flat back on it."""
    if shape == "cabochon":
        return 0.0
    zg = girdle_height(W, kind, pavilion_deg) if shape == "round" else fancy_girdle_height(shape, W, pavilion_deg)
    return zg + girdle_half(shape, W)


def table_level(shape: str, W: float, pavilion_deg: float = GEM["pavilion_deg"],
                crown_deg: float = GEM["crown_deg"]) -> float:
    """The stone's top above the seat plane. The AI models the stone as metal, so its seat plane lies this far under
    the form's top."""
    if shape == "cabochon":
        import export
        return export.CABOCHON_DOME * W
    return girdle_level(shape, W, pavilion_deg) + girdle_half(shape, W) + crown_height(W, crown_deg)


def _hold_level(shape: str, W: float, pavilion_deg: float) -> float:
    """Metal beside the stone holds it only above this height over the seat plane: the girdle top, or a cabochon's
    lower third."""
    if shape == "cabochon":
        return CABOCHON_IN_BEZEL * table_level(shape, W)
    return girdle_level(shape, W, pavilion_deg) + girdle_half(shape, W)


def _stone_section(shape: str, L: float, W: float, grow: float = 0.0) -> m3d.CrossSection:
    return _section("oval" if shape == "cabochon" else shape, L, W, grow)


def cabochon_seat(L: float, W: float, seat_frame: np.ndarray, hole_ratio: float | None = RULES["hole_ratio"],
                  stone_type: str = "diamond") -> Setting:
    """A flat ledge for a cabochon's back, open over the whole outline, with a light hole through the ledge."""
    cs = _stone_section("cabochon", L, W)
    cut = flat_seat_cutter("oval", L, W, table_level("cabochon", W) + 1.0)   # FLAT_FIT of room, as the record says
    if hole_ratio is not None:
        cut = cut + m3d.Manifold.extrude(cs.scale((hole_ratio, hole_ratio)), RIM_BELOW + 0.1).translate(
            (0, 0, -RIM_BELOW))
    cut = tag_seat(cut, "flat", "oval", L, W)
    slot = StoneSlot(W, seat_frame, "seat", stone_type, shape="cabochon", length=L)
    return Setting(kind="seat", stone_d=W, cutters=[place(cut, seat_frame)], stones=[slot],
                   meta={"seat_frame": seat_frame, "shape": "cabochon", "size_mm": (L, W), "cast_in_place": False})


def single_seat(shape: str, L: float, W: float, seat_frame: np.ndarray, **kw) -> Setting:
    """The seat of one stone of any cut cut into metal that is already there; kw: stone_policy's seat_only values."""
    if shape == "cabochon":
        return cabochon_seat(L, W, seat_frame, kw["hole_ratio"], kw["stone_type"])
    if shape == "round":
        return seat_only(W, seat_frame, girdle_height(W), **kw)
    return fancy_seat(shape, L, W, seat_frame, girdle_height(W), **kw)


def stone_rim(shape: str, L: float, W: float, seat_frame: np.ndarray, walls: tuple[float, float],
              cast_in_place: bool = False, pavilion_deg: float = GEM["pavilion_deg"],
              crown_deg: float = GEM["crown_deg"], **_seat) -> Setting:
    """A collar of the stone's outline + walls[0] from RIM_BELOW under the seat plane to the bezel lip over the girdle
    top. Union it before the seat is cut (apply_settings does), so the whole wall is left round the opening. Set
    after casting, the wall stands straight for the setter to rub over; cast in place, the lip leans over the crown and
    its edge is cut square to it at walls[1] (seat_rules.bezel_walls), never a feather. Takes stone_policy's seat_only
    values, like single_seat."""
    top = _hold_level(shape, W, pavilion_deg)
    trims = []
    if shape != "cabochon" and not cast_in_place:
        top += seat_rules.bezel_lip_height(crown_height(W))
    elif shape != "cabochon":
        slope, edge_h = math.tan(math.radians(crown_deg)), walls[1] * math.cos(math.radians(crown_deg))
        contact = seat_rules.bezel_crown_contact() * crown_height(W)
        lip = max(seat_rules.bezel_lip_height(crown_height(W)), contact + edge_h)
        over = (lip - edge_h) / slope  # mm of the crown it covers, across
        inset, rise = over * (1 + slope * slope), lip + 0.1
        a, b = L / 2 - inset, W / 2 - inset
        edge = m3d.Manifold.extrude(_stone_section(shape, L, W, -inset), rise,
                                    scale_top=((a + rise * slope) / a, (b + rise * slope) / b))
        trims.append(place(edge.translate((0, 0, top)), seat_frame))
        top += lip
    collar = m3d.Manifold.extrude(_stone_section(shape, L, W, walls[0]), top + RIM_BELOW)
    return Setting(kind="rim", stone_d=W, bases=[place(collar.translate((0, 0, -RIM_BELOW)), seat_frame)],
                   cutters=trims, meta={"wall": walls[0], "top": top})


REMAINS_REACH = 0.8  # mm outside the outline searched for the skin of the AI's stone
REMAINS_WALL = 0.35  # mm: metal thinner than this beside the opening is that skin (castability fails a wire there)
REMAINS_STEP = 0.1   # mm between the levels it is looked for


def stone_remains(metal: m3d.Manifold, shape: str, L: float, W: float, seat_frame: np.ndarray,
                  pavilion_deg: float = GEM["pavilion_deg"]) -> m3d.Manifold:
    """What is left of the AI's own stone round a seat cut into it: that stone is seldom exactly the standard size, so a
    skin of it stays standing. metal: the form with the bare seat cut. Returns the space beside the opening, from the
    girdle up, that holds no metal of at least REMAINS_WALL standing on sound metal: cut it too (a rim added there is
    the caller's to keep)."""
    size = max(L, W) + 2 * REMAINS_REACH + 1.0
    local = place(metal, np.linalg.inv(np.asarray(seat_frame, float)))
    low = max(0.0, girdle_level(shape, W, pavilion_deg) - girdle_half(shape, W))
    top = table_level(shape, W, pavilion_deg) + 1.0
    local = local ^ m3d.Manifold.cube((size, size, top + 1.0), center=True).translate((0, 0, top / 2))
    near = _stone_section(shape, L, W, REMAINS_REACH)
    half, skins = REMAINS_WALL / 2, []
    below = local.slice(low)
    for z in np.arange(low, top, REMAINS_STEP):
        cut = local.slice(z + REMAINS_STEP / 2)
        if cut.is_empty():  # the last film above the middle of its slab
            if not (local ^ m3d.Manifold.cube((size, size, REMAINS_STEP), center=True)
                    .translate((0, 0, z + REMAINS_STEP / 2))).is_empty():
                skins.append(m3d.Manifold.extrude(near, REMAINS_STEP).translate((0, 0, z)))
            break
        sound = cut.offset(-half, m3d.JoinType.Round).offset(1.45 * half, m3d.JoinType.Round)  # its corners too
        # what stands on nothing sound would come loose
        parts = [c for c in sound.decompose() if not (c ^ below).is_empty()]
        below = m3d.CrossSection.batch_boolean(parts, m3d.OpType.Add) if parts else m3d.CrossSection()
        if ((cut - below) ^ near).area() > 1e-3:
            skins.append(m3d.Manifold.extrude(near - below, REMAINS_STEP + 1e-3).translate((0, 0, z)))
    return place(m3d.Manifold.batch_boolean(skins, m3d.OpType.Add), seat_frame) if skins else m3d.Manifold()


def held_gap(metal: m3d.Manifold, shape: str, L: float, W: float, seat_frame: np.ndarray,
             pavilion_deg: float = GEM["pavilion_deg"], n: int = 120) -> float:
    """The widest angle (deg) round the stone without metal beside it above its girdle: 360 when nothing keeps the
    stone from lifting out, about 90 between four prongs."""
    level = _hold_level(shape, W, pavilion_deg)
    level += 0.05 if shape != "cabochon" else -0.05
    cut = place(metal, np.linalg.inv(np.asarray(seat_frame, float))).slice(level)
    pts = np.concatenate([np.asarray(p) for p in _stone_section(shape, L, W, HELD_RING).to_polygons()])
    pts = pts[np.argsort(np.arctan2(pts[:, 1], pts[:, 0]))]
    pts = pts[np.linspace(0, len(pts) - 1, min(n, len(pts))).astype(int)]
    odd = np.zeros(len(pts), bool)
    for poly in cut.to_polygons():
        a, b = np.asarray(poly), np.roll(np.asarray(poly), -1, 0)
        cross = (a[:, 1] > pts[:, 1, None]) != (b[:, 1] > pts[:, 1, None])
        dy = np.where(cross, b[:, 1] - a[:, 1], 1.0)
        x = a[:, 0] + (pts[:, 1, None] - a[:, 1]) * (b[:, 0] - a[:, 0]) / dy
        odd ^= ((cross & (x > pts[:, 0, None])).sum(1) % 2).astype(bool)
    if not odd.any():
        return 360.0
    ang = np.sort(np.degrees(np.arctan2(pts[odd, 1], pts[odd, 0])))
    return float(np.diff(np.r_[ang, ang[0] + 360]).max())


def _following_core(metal: m3d.Manifold, foot: m3d.CrossSection, seat_frame: np.ndarray, floor_depth: float,
                    wall: float, step: float = GALLERY["core_step"]) -> m3d.Manifold:
    """Core that follows the head: one straight taper of `foot` from the seat plane (scale s_top) to the floor
    (s_bot), kept inside the metal's outer outline eroded by `wall` at every level (holes such as the seat's bore
    are filled, so the core stays open to the seat). A smooth frustum, not terraced layers: terrace edges read as
    thin metal and float32 STL slivers. Empty when no taper fits."""
    local = metal.transform(np.linalg.inv(seat_frame)[:3])
    zs = np.linspace(-floor_depth, 0.0, max(2, math.ceil(floor_depth / step) + 1))
    fit = []
    for z in np.clip(zs, -floor_depth + 1e-3, -1e-3):
        outer = [p for p in local.slice(float(z)).to_polygons() if len(p) > 2 and _area(np.asarray(p)) > 0]
        if not outer or (foot ^ m3d.CrossSection(outer)).is_empty():
            fit.append(np.nan)  # no metal under the stone at this level: nothing to keep a wall in
            continue
        room = m3d.CrossSection(outer).offset(-wall, m3d.JoinType.Round, 2.0, 48)
        lo, hi = 0.0, 1.0
        for _ in range(12):  # largest scale of the footprint that fits in the room at this level
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if (foot.scale((mid, mid)) - room).area() < 1e-4 else (lo, mid)
        fit.append(lo)
    fit = np.array(fit)
    s_top = float(np.nanmin(fit[-2:])) if not np.all(np.isnan(fit[-2:])) else 1.0
    if s_top < GALLERY["core_min_scale"]:
        return m3d.Manifold()
    for k in range(len(zs) - 1):  # raise the floor until a taper fits (a neck thinner than 2 walls stops it)
        depth = -zs[k]
        t = -zs[k:] / depth  # 1 at this floor, 0 at the seat plane
        f = fit[k:]
        use = (t > 1e-9) & ~np.isnan(f)
        s_bot = float(min(1.0, np.min(s_top + (f[use] - s_top) / t[use]))) if use.any() else s_top
        if s_bot >= GALLERY["core_min_scale"]:
            core = m3d.Manifold.extrude(foot.scale((s_bot, s_bot)), depth, scale_top=(s_top / s_bot, s_top / s_bot))
            return core.translate((0, 0, -depth))
    return m3d.Manifold()


def _area(p: np.ndarray) -> float:
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def open_gallery(shape: str, L: float, W: float, seat_frame: np.ndarray, floor_depth: float, wall: float,
                 windows: bool = True, window_ratio: float = GALLERY["window_ratio"],
                 ledge: float = GALLERY["seat_ledge"], metal=None) -> Setting:
    """Open the basket under a centre seat. Two cutters, both below the seat plane (z ≤ 0) and above
    z = −floor_depth (the shank top, which stays whole; the core also runs up to the girdle, inside the stone's seat):
    - the core: the girdle outline inset by `wall` (the karat's wall minimum), so the metal left around the
      stone is the AI's head wall plus `wall` under the girdle; given the piece (`metal`, a trimesh or
      Manifold), the core also keeps `wall` inside the head's own outline at every level (_following_core),
      so it never breaks through a head that narrows toward the shank;
    - windows (optional): slots of window_ratio × W through the basket along x and y, from the floor up to
      `ledge` under the seat plane, leaving four corner posts and a full ring under the bearing.
    Returns a cutter-only Setting (apply it after the seat). A floor_depth too shallow for a core returns
    an empty Setting with meta['skipped']."""
    if shape in ("round", "asscher"):
        L = W
    core_cs = _section(shape, L, W, -wall)
    meta = {"shape": shape, "size_mm": (L, W), "wall": wall, "floor_depth": floor_depth, "windows": False}
    if floor_depth <= 0.2 or core_cs.is_empty():
        return Setting(kind="gallery", stone_d=W, meta=meta | {"skipped": "no room between the seat and the shank"})
    if metal is not None:
        man = trimesh_to_manifold(metal) if isinstance(metal, trimesh.Trimesh) else metal
        core = _following_core(man, core_cs, seat_frame, floor_depth, wall)
        if core.is_empty():
            return Setting(kind="gallery", stone_d=W, meta=meta | {"skipped": "no room inside the head"})
        meta["following"] = True
    else:
        core = m3d.Manifold.extrude(core_cs, floor_depth).translate((0, 0, -floor_depth))
    # up through the seat plane to the girdle: ending on the plane left a knife edge where the seat's cone runs into it
    core += m3d.Manifold.extrude(core.slice(-0.01), fancy_girdle_height(shape, W) + 0.02).translate((0, 0, -0.02))
    cutters = [place(core, seat_frame)]
    h = floor_depth - ledge
    if windows and h >= GALLERY["window_min_h"]:
        w = window_ratio * W
        span = max(L, W) + 2 * wall + 6.0
        for size, centre in (((span, w, h), (0, 0)), ((w, span, h), (0, 0))):
            box = m3d.Manifold.cube(size, center=True).translate((*centre, -floor_depth + h / 2))
            cutters.append(place(box, seat_frame))
        meta.update(windows=True, window_w=w, window_h=h)
    return Setting(kind="gallery", stone_d=W, cutters=cutters, meta=meta)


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
        seg = max(8, math.ceil(deg / math.degrees(2 * math.sqrt(2 * SHELL_TOL / r1))))
        section = m3d.CrossSection.square([r1 - r0, v1 - v0]).translate([r0, v0])
        ring = m3d.Manifold.revolve(section, round(seg * 360 / deg), deg)
        rot = np.eye(4)
        rot[:2, :2] = [[math.cos(a0), -math.sin(a0)], [math.sin(a0), math.cos(a0)]]
        return place(ring, self.frame @ rot)


def _hex_layout(stone_d, size_u, size_v, margin, pitch=None):
    """Stone centres on a triangular lattice (pitch = stone + 0.05, or `pitch`) filling the patch,
    centred, and one shared bead per 'up' triangle so every stone has exactly 3 beads (50/51: prong
    centres at R ≈ 0.75 around ~1.2 stones = pitch/√3)."""
    p = pitch or pave_pitch(stone_d)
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


def pave_bead(stone_d: float, karat: int = 18, bead_d: float | None = None, usual: float | None = None) -> float:
    """The bead Ø of a pavé route. 21k and 22k beads are softer and start at the karat's floor (karat.pave_rules:
    0.50, 0.55), and 22k sets no micro pavé under 1.0 mm. usual: the route's own size where the order says nothing."""
    rules = alloy.pave_rules(karat, stone_d)
    if not rules['micro_pave_allowed']:
        raise ValueError(f"no micro pavé under 1.0 mm in {karat}k (stone {stone_d:g}; engine_defaults "
                         "minimums_mm.pave_bead.note): use stones of 1.0 mm and up, make the part in 18k, or leave it "
                         "a plain plate")
    least = RULES["bead_d_min"] if rules['bead_mm'] <= alloy.pave_rules(18)['bead_mm'] else rules['bead_mm']
    bd = max(bead_diameter(stone_d) if usual is None else usual, least) if bead_d is None else float(bead_d)
    if bead_d is not None and bd < least:
        raise ValueError(f"bead Ø{bd:g} is under {least:g}, the smallest bead that casts and holds in {karat}k "
                         "(knowledge/decisions/settings.yaml#pave_bead)")
    return bd


def bead_floor(stone_d: float, karat: int) -> float:
    """The smallest pavé bead of the karat; raises where the karat sets no such stone."""
    return pave_bead(stone_d, karat, usual=0.0)


def pave_field(surface_patch: SurfacePatch, stone_d: float, layout: str = "auto",
               plate: float | None = RULES["pave_plate"], hole_ratio: float | None = RULES["hole_ratio"],
               bead_height: float = RULES["bead_height"], clearance: float = 1.0,
               pitch: float | None = None, hole_depth: float | None = None,
               cone_half_angle_deg: float = RULES["cone_half_angle_deg"], cast_in_place: bool = False,
               seat_fit: float = 0.0, prong_overhang: float = RULES["cip_prong_overhang"],
               stone_type: str = "diamond", pavilion_deg: float = GEM["pavilion_deg"],
               crown_deg: float = GEM["crown_deg"], bead_d: float | None = None,
               mill: bool = True, *, karat: int) -> Setting:
    """Fill a surface patch with pavé: a plate (0.40) under the stones, a seat + through-hole per
    stone, shared domed bead pins, and a clearance slab that removes any (melted) metal above the
    plate. layout: 'hex' (3 beads per stone), 'rail' (one row, 4 per stone) or 'auto'. `pitch`
    overrides stone + 0.05 (a rail row whose spacing the design fixes, or the D + 0.10 girdle gap
    of cast in place) in both layouts.
    Holes go through the plate, or 1.25 deep without one (rg154: through a 1.0 band; B C12 pavé
    bands are 0.95–1.2 thick). Cast in place: the seats are the stone bodies + seat_fit, cut after
    the beads so the beads are notched to the stones. `bead_d` overrides the bead Ø (a photo with finer
    beads), never under the smallest bead that casts. karat: 21k and 22k beads are softer and start at the karat's
    floor (karat.pave_rules: 0.50, 0.55), and 22k sets no micro pavé under 1.0 mm.
    mill=False: for stones sunk under a face, no clearance slab (it cuts a channel with a step at both ends); each
    stone's own round pocket, `clearance` high, is opened instead."""
    if cast_in_place and bead_height < _cip_tip(stone_d, pavilion_deg, prong_overhang):
        raise ValueError(f"bead height {bead_height} cannot close over a {stone_d} girdle")
    bd = pave_bead(stone_d, karat, bead_d)
    margin = stone_d / 2
    if layout == "auto":
        layout = "rail" if surface_patch.size_v < (pitch or pave_pitch(stone_d)) * (1 + math.sqrt(3) / 2) else "hex"
    if layout == "hex":
        stones, beads, downs, grid = _hex_layout(stone_d, surface_patch.size_u, surface_patch.size_v, margin,
                                                 pitch)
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
    if cast_in_place:
        cutter = _cached("stone_cutter", stone_d, depth, hole_ratio, seat_fit, pavilion_deg, crown_deg, 1.0,
                         tess=MELEE_TESS)
    else:
        cutter = _cached("seat_cutter", stone_d, depth, hole_ratio, 0.0, cone_half_angle_deg, tess=MELEE_TESS)
    seat_cuts = [place(cutter, f) for f in seat_frames]
    bead = _cached("bead", bd, bead_height, RULES["bead_embed"], tess=bead_tess(bd))
    st = Setting(kind="pave", stone_d=stone_d,
                 cutters=[surface_patch.shell(u0, u1, v0, v1, 0.0, clearance) if mill else
                          m3d.Manifold.batch_boolean([place(m3d.Manifold.cylinder(clearance, margin, margin, 64), f)
                                                      for f in seat_frames], m3d.OpType.Add)]
                 + ([] if cast_in_place else seat_cuts),
                 post_cutters=seat_cuts if cast_in_place else [],
                 retainers=[m3d.Manifold.batch_boolean([place(bead, f) for f in bead_frames],
                                                       m3d.OpType.Add)],
                 stones=[StoneSlot(stone_d, f, "seat", stone_type, pavilion_deg, crown_deg)
                         for f in seat_frames],
                 meta={"cone_half_angle_deg": cone_half_angle_deg, "cast_in_place": cast_in_place,
                       "seat_fit": seat_fit, **_gem(stone_type, pavilion_deg, crown_deg),
                       "seat_frames": seat_frames, "bead_frames": bead_frames, "bead_d": bd,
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


# --- Row, tension and signet heads (issue #90) ------------------------------------------------------

# knowledge/expert/bench_setting/engine_defaults.yaml `channel` and analysis/pairs/fivestone.md.
ROW = {
    # grooved channel (BZ-025, BZ-033/034): opening 0.9–0.95 × stone, so the girdle runs in a groove cut
    # into each rail; the table is flush with the rail top (BZ-037/038); stones 0.15 apart.
    "channel_open_ratio": 0.93,
    "channel_gap": 0.15,
    # rail wall: 0.55 is what the designers ship on ≤ 1.5 melee (fivestone; Stuller's 0.4 is below it);
    # 0.8 from 2.5 mm stones (BZ-029, BZ-036).
    "rail_min": 0.55,
    "rail_large": 0.8,
    "rail_large_from": 2.5,
    "rail_embed": 0.3,
    # fivestone: bar pocket = stone + 0.1, rails 0.55, blind seats over 1.2 of metal, girdle ≈ rail top
    # (rail top 1.83, girdle 1.88 above the finger), beads Ø0.55 in pairs 0.75 apart (±0.25 × stone),
    # ≈ 0.3 proud of the rail; bar length = n × pitch + ≈ 1.2.
    "bar_pocket_add": 0.1,
    "bar_floor": 1.2,
    "bar_girdle_over_rail": 0.05,
    "bar_bead_ratio": 0.37,
    "bar_bead_offset": 0.25,
    "bar_bead_proud": 0.3,
    "bar_end_add": 1.2,
    # row-with-beads gap (PV-010…012), capped by the bead reach (bar_gap; fivestone 0.4 at 1.5 mm)
    "bar_gap": ((1.10, 0.35), (1.80, 0.45), (99.0, 0.50)),
    # tension (taxonomy head.tension): the shank ends stand 0.8 × stone apart and grip the girdle in
    # notches 0.6 below the top of the ends; each end holds ≥ 0.1 × stone of the girdle.
    "tension_gap_ratio": 0.8,
    "tension_girdle_below_top": 0.6,
    "tension_end_over_girdle": 0.6,
    # signets (GROUP_classic §2, rg112, stark): hollowed from the back, plate 1.25–1.4 under the table,
    # ≥ 0.9 under any engraving.
    "signet_plate": 1.4,
    "signet_plate_min": 1.25,
    "signet_wall": 0.8,
    "signet_base_scale": 0.8,
}


def _rail_width(stone_d: float, rail_w: float | None) -> float:
    w = (ROW["rail_large"] if stone_d >= ROW["rail_large_from"] else ROW["rail_min"]) if rail_w is None else rail_w
    if w < ROW["rail_min"] - 1e-9:
        raise ValueError(f"rail {w} below the designer floor {ROW['rail_min']}")
    return float(w)


def channel_head(stone_d: float, count: int, patch: SurfacePatch, rail_w: float | None = None,
                 gap: float = ROW["channel_gap"], girdle_z: float = 0.0, hole_ratio: float = RULES["hole_ratio"],
                 hole_depth: float = 2.5, seat_fit: float = RULES["cip_fit"], stone_type: str = "diamond",
                 pavilion_deg: float = GEM["pavilion_deg"], crown_deg: float = GEM["crown_deg"]) -> Setting:
    """Channel setting along the u axis of a surface patch (straight on a plane, around a band on a
    cylinder): two rails with capped ends, the opening 0.93 × stone so each girdle runs in a groove cut
    into both rails, the table flush with the rail tops, stones `gap` apart, a light hole under each.
    girdle_z: girdle bottom above the patch surface (0 = the girdle at the band surface, the stones
    sunk into the band). The groove and the seat are the stone body + seat_fit, cut after the rails;
    the metal between the rails above the seats is cleared (melted AI stones)."""
    d, n = float(stone_d), int(count)
    if n < 1:
        raise ValueError("a channel needs at least one stone")
    rw = _rail_width(d, rail_w)
    pitch = d + gap
    half_open = ROW["channel_open_ratio"] * d / 2
    seat_z = girdle_z - girdle_height(d, "seat", pavilion_deg)
    zc = girdle_top(d, pavilion_deg)
    crown = crown_height(d, crown_deg)
    rail_top = seat_z + zc + crown            # table flush with the rail top (BZ-037)
    length = n * pitch - gap
    u0, u1 = -length / 2 - 0.05, length / 2 + 0.05
    us = [(i - (n - 1) / 2) * pitch for i in range(n)]
    seat_frames = [offset_frame(patch.point_frame(u, 0.0), dz=seat_z) for u in us]
    lo = -ROW["rail_embed"]
    st = Setting(kind="channel", stone_d=d)
    for s in (-1, 1):  # rails
        v0, v1 = sorted((s * half_open, s * (half_open + rw)))
        st.bases.append(patch.shell(u0 - rw, u1 + rw, v0, v1, lo, rail_top))
    for a, b in ((u0 - rw, u0), (u1, u1 + rw)):  # end caps
        st.bases.append(patch.shell(a, b, -half_open - 0.01, half_open + 0.01, lo, rail_top))
    st.cutters.append(patch.shell(u0, u1, -half_open, half_open, seat_z + zc, rail_top + 1.0))
    cutter = _cached("stone_cutter", d, hole_depth, hole_ratio, seat_fit, pavilion_deg, crown_deg, 1.0, tess=MELEE_TESS)
    st.post_cutters += [place(cutter, f) for f in seat_frames]
    st.stones = [StoneSlot(d, f, "seat", stone_type, pavilion_deg, crown_deg) for f in seat_frames]
    st.meta = {"seat_frames": seat_frames, "pitch": pitch, "gap": gap, "rail_w": rw, "opening": 2 * half_open,
               "groove_depth": d / 2 + seat_fit / 2 - half_open, "rail_top": rail_top, "seat_z": seat_z,
               "length": length + 2 * rw, "count": n, "hole_d": hole_ratio * d, "seat_fit": seat_fit,
               "cast_in_place": False, **_gem(stone_type, pavilion_deg, crown_deg)}
    return st


def _bar_bead(stone_d: float) -> tuple[float, float]:
    """(bead Ø, bead offset across the pocket) of a bar row."""
    return max(RULES["bead_d_range"][0], ROW["bar_bead_ratio"] * stone_d), ROW["bar_bead_offset"] * stone_d


def bar_gap(stone_d: float) -> float:
    """Gap between stones of a bead-set row: the PV-010…012 gap (0.35 to 1.1, 0.45 to 1.8, then 0.50),
    narrowed until each bead of a pair reaches both neighbouring girdles. At 1.5 mm that gives 0.41,
    the designer's 0.4 (fivestone); the research gap alone leaves the beads short of the girdles."""
    bd, off = _bar_bead(stone_d)
    reach = 2 * math.sqrt((stone_d / 2 + bd / 2) ** 2 - off ** 2) - stone_d
    return min(next(g for lim, g in ROW["bar_gap"] if stone_d <= lim), reach)


def bar_head(stone_d: float, count: int, base_frame: np.ndarray, rail_w: float | None = None,
             gap: float | None = None, floor: float = ROW["bar_floor"], hole_ratio: float | None = None,
             stone_type: str = "diamond", pavilion_deg: float = GEM["pavilion_deg"],
             crown_deg: float = GEM["crown_deg"]) -> Setting:
    """Straight bar of bead-set stones (Five-Stone Bar Ring, analysis/pairs/fivestone.md): a box
    n × pitch + 1.2 long, stone + 0.1 + 2 rails wide, its pocket stone + 0.1 wide between the rails;
    blind seats over `floor` (1.2) of metal (hole_ratio adds light holes), girdles 0.05 above the rail
    top, and a pair of domed beads ±0.25 × stone across the pocket at every gap and both ends, 0.3 proud
    of the rail. base_frame: the bar bottom centre, x along the bar, z out (sink it into the host)."""
    d, n = float(stone_d), int(count)
    rw = _rail_width(d, rail_w)
    g = bar_gap(d) if gap is None else gap
    pitch = d + g
    pocket = d + ROW["bar_pocket_add"]
    W, L = pocket + 2 * rw, n * pitch + ROW["bar_end_add"]
    pav = d / 2 * math.tan(math.radians(pavilion_deg))
    gh = girdle_height(d, "seat", pavilion_deg)
    seat_z = floor + pav - gh                       # the culet (cone apex of the blind seat) at `floor`
    top = seat_z + gh - ROW["bar_girdle_over_rail"]  # rail top
    us = [(i - (n - 1) / 2) * pitch for i in range(n)]
    seat_frames = [base_frame @ _translation(u, 0.0, seat_z) for u in us]
    bd, off = _bar_bead(d)
    gaps = [us[0] - pitch / 2] + [u + pitch / 2 for u in us]
    pocket_floor = seat_z - 0.05
    bead_h = top + ROW["bar_bead_proud"] - pocket_floor
    bead_frames = [base_frame @ _translation(x, s * off, pocket_floor) for x in gaps for s in (-1, 1)]
    st = Setting(kind="bar", stone_d=d)
    st.bases.append(place(m3d.Manifold.cube([L, W, top], True).translate([0, 0, top / 2]), base_frame))
    st.cutters.append(place(m3d.Manifold.cube([n * pitch, pocket, top + 1.0], True)
                            .translate([0, 0, pocket_floor + (top + 1.0) / 2]), base_frame))
    cutter = _cached("seat_cutter", d, seat_z + 0.05, hole_ratio, 1.0, 90.0 - pavilion_deg,  # the stone's own cone:
                     tess=MELEE_TESS)                                              # a blind seat bears down to the culet
    st.cutters += [place(cutter, f) for f in seat_frames]
    bead = _cached("prong", round(bd, 4), round(bead_h, 4), RULES["bead_embed"], "straight",
                   tess=bead_tess(bd))
    st.retainers.append(m3d.Manifold.batch_boolean([place(bead, f) for f in bead_frames], m3d.OpType.Add))
    st.stones = [StoneSlot(d, f, "seat", stone_type, pavilion_deg, crown_deg) for f in seat_frames]
    st.meta = {"seat_frames": seat_frames, "bead_frames": bead_frames, "bead_d": bd, "bead_offset": off,
               "pitch": pitch, "gap": g, "rail_w": rw, "pocket": pocket, "bar_l": L, "bar_w": W, "bar_h": top,
               "floor": floor, "seat_z": seat_z, "count": n, "cast_in_place": False,
               "hole_d": None if hole_ratio is None else hole_ratio * d,
               "beads_per_stone": _beads_per_stone([np.array([u, 0.0]) for u in us],
                                                   [np.array([x, s * off]) for x in gaps for s in (-1, 1)], d,
                                                   bd + 1e-6),
               **_gem(stone_type, pavilion_deg, crown_deg)}
    return st


def tension_open_angle(stone_d: float, r_in: float, thickness_top: float,
                       gap_ratio: float = ROW["tension_gap_ratio"]) -> float:
    """Open top angle (deg) of the shank for make_shank(open_top_angle_deg=…): the ends stand
    gap_ratio × stone apart at mid-thickness."""
    r_mid = r_in + thickness_top / 2
    return math.degrees(2 * math.asin(gap_ratio * stone_d / (2 * r_mid)))


def tension_min_thickness(stone_d: float) -> float:
    """Shank-end thickness that holds a girdle 0.6 below the top with ≥ 0.6 of metal below the
    pavilion's widest bite: 0.5 × stone + 0.6, never under 2.2 (the classic top)."""
    return max(2.2, 0.5 * stone_d + ROW["tension_end_over_girdle"])


def tension_head(stone_d: float, top_frame: np.ndarray, karat: int = 18, stone_type: str = "diamond",
                 gap_ratio: float = ROW["tension_gap_ratio"],
                 girdle_below_top: float = ROW["tension_girdle_below_top"], hole_depth: float = 2.5,
                 seat_fit: float = RULES["cip_fit"], pavilion_deg: float = GEM["pavilion_deg"],
                 crown_deg: float = GEM["crown_deg"]) -> Setting:
    """Tension head: no metal of its own; the stone body (+ seat_fit) notches the two open shank ends
    that stand gap_ratio × stone apart (make the shank with tension_open_angle). top_frame: origin
    on the top of the ends, centred in the gap, z out, x across the gap. The girdle sits
    `girdle_below_top` under the top. Refused in 21k/22k (no spring: engine/karat.py setting_allowed)
    and for stones below Mohs 9 or with poor toughness (ST-090…095, SPB-116)."""
    import karat as K  # lazy: karat reads the gold-production yaml
    import stone_policy as SP

    ok, note = K.setting_allowed("tension", karat)
    if not ok:
        raise ValueError(note)
    policy_type = "diamond_natural" if stone_type == "diamond" else stone_type  # seats' generic label
    if SP.durability(policy_type) != "tough":
        raise ValueError(f"{stone_type}: tension needs Mohs ≥ 9 and good toughness (ST-090, SPB-116)")
    d = float(stone_d)
    girdle = -girdle_below_top
    seat = offset_frame(top_frame, dz=girdle - girdle_height(d, "seat", pavilion_deg))
    cutter = _cached("stone_cutter", d, hole_depth, RULES["hole_ratio"], seat_fit, pavilion_deg, crown_deg, 1.0,
                     tess=MELEE_TESS)
    return Setting(kind="tension", stone_d=d, post_cutters=[place(cutter, seat)],
                   stones=[StoneSlot(d, seat, "seat", stone_type, pavilion_deg, crown_deg)],
                   meta={"seat_frame": seat, "gap": gap_ratio * d, "bite": (1 - gap_ratio) * d / 2,
                         "girdle_below_top": girdle_below_top, "karat": int(karat), "karat_note": note,
                         "min_end_thickness": tension_min_thickness(d), "seat_fit": seat_fit,
                         "cast_in_place": False, **_gem(stone_type, pavilion_deg, crown_deg)})


def _signet_outline(shape: str, length: float, width: float) -> m3d.CrossSection:
    """Table outline centred on the origin, length along x: 'oval', 'cushion' (corners 0.3 × width)
    or 'flat' (rectangle, corners 0.5)."""
    if shape == "oval":
        return m3d.CrossSection.circle(0.5, 96).scale([length, width])
    if shape not in ("cushion", "flat"):
        raise ValueError(f"unknown signet shape {shape!r}")
    r = 0.3 * min(length, width) if shape == "cushion" else 0.5
    core = m3d.CrossSection.square([length - 2 * r, width - 2 * r], True)
    return core.offset(r, m3d.JoinType.Round, 2.0, 24)


def signet_table(table_l: float, table_w: float, height: float, base_frame: np.ndarray, shape: str = "cushion",
                 base_scale: float = ROW["signet_base_scale"], hollow: bool = True,
                 plate: float = ROW["signet_plate"], wall: float = ROW["signet_wall"]) -> Setting:
    """Signet head (rg112, stark; GROUP_classic §2): a flat, cushion or oval table `height` above
    base_frame (on the finger-bore top for a ring), lofted from base_scale × the outline at the base,
    so it blends into the shoulders. hollow: the back is opened from the base up to `plate` under the
    table (1.25–1.4 measured), `wall` in from the outline, the way the designers lighten signets; on a
    ring the cavity opens into the finger hole, so it is never sealed."""
    if plate < ROW["signet_plate_min"] - 1e-9:
        raise ValueError(f"signet plate {plate} below the designer floor {ROW['signet_plate_min']}")
    outline = _signet_outline(shape, table_l, table_w)
    body = m3d.Manifold.extrude(outline.scale([base_scale, base_scale]), height, 16, 0.0,
                                [1 / base_scale, 1 / base_scale])
    st = Setting(kind="signet", stone_d=0.0, bases=[place(body, base_frame)])
    cav_h = height - plate
    if hollow and cav_h > 0.3:
        inner = outline.scale([base_scale, base_scale]).offset(-wall, m3d.JoinType.Round, 2.0, 24)
        if inner.area() > 1.0:
            cav = m3d.Manifold.extrude(inner, cav_h + 1.0).translate([0, 0, -1.0])
            st.cutters.append(place(cav, base_frame))
    st.meta = {"shape": shape, "table_l": table_l, "table_w": table_w, "height": height, "plate": plate,
               "wall": wall, "hollow": bool(st.cutters), "base_scale": base_scale,
               "table_frame": offset_frame(base_frame, dz=height)}
    return st


# --- Apply ----------------------------------------------------------------------------------------

def apply_settings(metal_mesh, settings: list[Setting], max_faces: int | None = MAX_FACES):
    """Cut the seats and add the cups, plates, collets, prongs and beads. Accepts a trimesh.Trimesh or
    a manifold3d.Manifold and returns the same type. The result holds metal only (no stones).
    A result over `max_faces` is decimated by repair.decimate_clean (same shells, volume within 0.5 %);
    None keeps it as built."""
    is_tm = isinstance(metal_mesh, trimesh.Trimesh)
    man = trimesh_to_manifold(metal_mesh) if is_tm else metal_mesh
    bases = [b for s in settings for b in s.bases]
    cutters = [c for s in settings for c in s.cutters]
    retainers = [r for s in settings for r in s.retainers]
    post = [c for s in settings for c in s.post_cutters]
    if bases:
        man = m3d.Manifold.batch_boolean([man, *bases], m3d.OpType.Add)
    if cutters:
        man = m3d.Manifold.batch_boolean([man, *cutters], m3d.OpType.Subtract)
    if retainers:
        man = m3d.Manifold.batch_boolean([man, *retainers], m3d.OpType.Add)
    if post:
        man = m3d.Manifold.batch_boolean([man, *post], m3d.OpType.Subtract)
    if man.status() != m3d.Error.NoError:
        raise RuntimeError(f"boolean failed: {man.status()}")
    if max_faces and man.num_tri() > max_faces:
        import repair  # lazy: repair is heavy and seats is imported by every builder
        man, _ = repair.decimate_clean(man, max_faces)
    return manifold_to_trimesh(man) if is_tm else man


# --- one casting ------------------------------------------------------------------------------------

CRUMB_MM3 = 1.0  # a loose piece under this is a cut-off end, not a part of the design (cad.plan.DEBRIS_MM3)


def one_casting(man: m3d.Manifold, step: str, refuse: bool = True) -> m3d.Manifold:
    """The largest body of `man`, for a step that means to leave one casting. Another body of CRUMB_MM3 or more is a
    part that did not join (rg230 lost its collet so): refused with its volume. refuse=False, for the meshes of an
    image-to-3D model, drops it and says so."""
    kept, *rest = sorted(man.decompose(), key=lambda b: -b.volume())
    lost = [round(b.volume(), 2) for b in rest if b.volume() >= CRUMB_MM3]
    if lost:
        said = (f'{step}: keeping the largest body ({kept.volume():.2f} mm3) would drop {len(lost)} more of '
                f'{", ".join(f"{v:.2f}" for v in lost[:5])} mm3')
        if refuse:
            raise ValueError(f'{said}; join them to it')
        print(said, flush=True)
    return kept


# --- Gem bodies (3DM only) ------------------------------------------------------------------------

@cache
def round_brilliant(stone_d: float, pavilion_deg: float = GEM["pavilion_deg"],
                    crown_deg: float = GEM["crown_deg"]) -> m3d.Manifold:
    """Round brilliant outline (table 57 %, crown 34.5°, pavilion 40.75°, girdle 2 %), girdle bottom
    at z = 0. Coloured stones pass their deeper angles (pavilion 41.7–43°). Facets are not modelled;
    it is a placement/visual body for the 3DM file."""
    r = stone_d / 2
    g = GEM["girdle"] * stone_d
    crown = (r - GEM["table"] * r) * math.tan(math.radians(crown_deg))
    pav = r * math.tan(math.radians(pavilion_deg))
    return cq_to_manifold(_revolve([(0, -pav), (r, 0), (r, g), (GEM["table"] * r, g + crown),
                                    (0, g + crown)]))


def stone_solids(settings: list[Setting]) -> list[trimesh.Trimesh]:
    """Gem bodies seated in each setting, for the 3DM file only. Never union these into the cast STL."""
    out = []
    for s in settings:
        for slot in s.stones:
            d, seat, kind = slot
            pav = getattr(slot, "pavilion_deg", GEM["pavilion_deg"])
            crown = getattr(slot, "crown_deg", GEM["crown_deg"])
            shape = getattr(slot, "shape", "round")
            if shape == "cabochon":
                import export
                tm = export.gem_mesh(export.Stone(shape, (slot.length, d), tuple(seat[:3, 3]), tuple(seat[:3, 2]),
                                                  s.kind, tuple(seat[:3, 0])))
            elif shape == "round":
                gem = place(round_brilliant(d, pav, crown), offset_frame(seat, dz=girdle_height(d, kind, pav)))
            else:
                gem = place(fancy_body(shape, slot.length, d, pav, crown),
                            offset_frame(seat, dz=fancy_girdle_height(shape, d, pav)))
            if shape != "cabochon":
                tm = manifold_to_trimesh(gem)
            tm.metadata.update({"stone_d": d, "shape": shape, "setting": s.kind, "layer": "stones",
                                "stone_type": getattr(slot, "stone_type", "diamond")})
            out.append(tm)
    return out
