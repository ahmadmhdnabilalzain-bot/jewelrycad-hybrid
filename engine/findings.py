"""Findings: bails, jump rings, ear posts, ear wires, hinge knuckles and box-clasp seats.

Every number is a measured designer value (`analysis/CONVENTIONS.md` §5, `analysis/pairs/GROUP_nonring.md`)
or a sourced catalogue value (`knowledge/expert/sizing_findings/`); the source is named next to it. Karat-aware
minimums for 21k/22k come from `knowledge/expert/gold_production/engine_defaults.yaml`: structural parts the
engine generates are max(designer value, designer value × karat multiplier), rounded up to 0.05; filigree,
pavé plates and decorative wire are never scaled (founder rule: designer floors stay the floors).

Cast or bought (`sizing_findings/cast_vs_bought.csv`): a pendant's own bail, hinge knuckles and box clasps are
cast (they go into the metal STL). Jump rings between parts, ear posts, ear backs, French hooks, lever-backs,
hinge pins and chains are bought: they are built only for the 3DM Findings layer and listed on the spec sheet.

Local frame of every finding: the piece hangs along +Y (bail up), the face of the piece is the XY plane and its
front faces +Z. The attachment point (where the finding meets the piece) is the origin. Exact parts (rings,
posts, knuckles, boxes) are CadQuery solids; wire paths (hooks, lever-backs, rabbit-ear ears) are unions of
capsule hulls in manifold3d, because CadQuery sweeps along 3D splines took > 100 s per part.

    ring = jump_ring(1.0, 0.7)                     # Finding; ring.manifold(), ring.mesh()
    bail = rabbit_ear_bail(chain_width=1.5, karat=22)
    a, b, pin = hinge_knuckles(8.0)                # two cast leaves + the bought pin
    clasp = box_clasp(link_width=6.06)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

import cadquery as cq
import manifold3d as m3d
import numpy as np
import trimesh
import yaml

import detail_metrics as DM
import seats as S

ROOT = Path(__file__).resolve().parents[1]
DEFAULTS = ROOT / "knowledge" / "expert" / "gold_production" / "engine_defaults.yaml"

# findings tessellation at the CAD standard (issue #280: chord ≤ 0.005, ≤ 5° a facet; it was 0.15 rad = 8.6°);
# seats' 0.002 is 7 s per torus
TESS_TOL, TESS_ANG = DM.CAD_CHORD_MM, math.radians(DM.CAD_ANG_DEG)
MIN_CLEARANCE = 0.3  # CONVENTIONS §5: interlocked or hinged parts cast in place need ≥ 0.3 (12#10010P had 0.039)

RULES = {
    # CONVENTIONS §5 "Bail/jump ring": wire 0.6–1.0, ID 1.0–2.1, OD 2.2–4.0. neck10010: 2.2 / 1.0 / 0.7.
    # vs_designer_files.csv vs_jump_ring_bail: OD = ID + 2 × wire holds on every file (Stuller JR13 too).
    "jump_ring_id": 1.0,
    "jump_ring_wire": 0.7,
    "jump_ring_wire_range": (0.6, 1.0),
    "jump_ring_id_range": (1.0, 2.1),
    # neck10010 §4: flat soldered ring OD 2.2 / ID 1.0 / 0.7 thick on 2 lugs 1.37 × 0.82 × 1.28.
    "flat_ring": (2.2, 1.0, 0.7),
    "flat_ring_lug": (1.37, 0.82, 1.28),
    # vs_bail_chain_fit: the bail opening must clear the widest passing part by 0.5–1.5; never below 1.0.
    "chain_pass_margin": 0.5,
    # gpd0006 §3: V (rabbit-ear) bail, two ears of 1.1 × 0.91 wire (area-equivalent Ø 1.0), splayed from
    # x ±0.78 at the root to ±1.75 at the top, loop void 2.8 (front-back) × 3.6 (height); fused to the back
    # of the gallery by a 1.95 × 1.03 × 1.22 block. Stuller rabbit-ear voids 3.6 × 2.0 .. 4.8 × 2.7 agree.
    "rabbit_wire": (1.1, 0.91),
    "rabbit_splay": (0.78, 1.75),
    "rabbit_void": (2.8, 3.6),
    "rabbit_block": (1.95, 1.03, 1.22),
    # round wire of the same volume: Ø1.07 makes each ear 12.1 mm³ (GPD census 12.149); the 1.1 × 0.91 section
    # is a rounded rectangle, between an ellipse (Ø1.0) and a rectangle (Ø1.13)
    "rabbit_wire_eq": 1.07,
    # Hidden (tube) bail, behind the head: no designer file has one, so catalogue values (confidence L):
    # closed die-struck bail opening 2.4–3.1 (FCW-037), wall = designer rim wall 0.6 (neck10010 rim).
    "hidden_bore": 2.4,
    "hidden_wall": 0.6,
    "hidden_length": 4.0,
    # earring122 §3: top eye OD 3.1 / ID 1.6 / wire 0.8; KOCANLı: flat loop in the piece plane ID 2.1 / 0.65.
    "drop_eye": (1.6, 0.8),
    # Ear post (bought; vs_ear_post): Ø0.76 US / 0.80 EU, length 9.5–11.1 (11 standard), locking notch ≈ 2
    # from the tip, 1–2 notches; 22k/21k posts per engine_defaults minimums_mm.ear_post_diameter.
    "post_d": 0.80,
    "post_len": 11.0,
    "post_notch_from_tip": 2.0,
    "post_notch_pitch": 0.6,   # second notch of a double-notch post (Guardian backs); inferred, L
    "post_notch_depth": 0.08,  # inferred from the drawn-wire groove; L
    "post_notch_width": 0.3,
    # Cast seat for the bought post: a boss on the back of the stud with a blind hole post + 0.05, 1.0 deep;
    # pad cups 2.5 (Otto Frei pearl post); confidence L (no designer stud in the set).
    "post_boss_d": 2.2,
    "post_boss_h": 1.2,
    "post_hole_depth": 1.0,
    # French hook (bought): height 20 (band 18–24), wire 0.76, loop ID 1.6–2.9 (vs_french_hook, hook_loop_id).
    "hook_height": 20.0,
    "hook_wire": 0.76,
    "hook_loop_id": 2.0,
    # Lever-back (bought): height 16–16.6, wire 0.76, open-ring ID 1.2–1.3 (Halstead, Rio Grande 690346).
    "lever_height": 16.0,
    "lever_wire": 0.76,
    "lever_loop_id": 1.25,
    # Hinge (EE1/EE2, vs_bangle_hinge): pin hole Ø2.21 for a bought 2.0–2.1 pin, ≥ 0.9 wall, knuckle 4.0 × 5.1,
    # odd knuckle count (FCW-073: 3 minimum, 5–7 for long hinges), knuckles alternate between the halves.
    "hinge_hole": 2.21,
    "hinge_pin": 2.0,
    "hinge_wall": 0.9,
    # Box clasp (GLBR-0013 box 6.95 × 3.96 × 2.94, tongue 7.78 × 3.74 × 1.10; GLBR-0031 double box
    # 11.39 × 6.38 × 4.19, walls 0.80, tongue 12.4 × 6.0 × 1.56). Sized by the link width (vs_box_clasp_size).
    "box_wall": 0.80,
    "box_width_add": 0.3,      # 6.38 − 6.06 (0031 link across); 0013 box 3.96 on 3.7-wide links
    "box_height_ratio": 0.70,  # 2.94 / 3.96 = 0.74, 4.19 / 6.38 = 0.66
    "box_len_ratio": 1.76,     # 6.95 / 3.96 = 1.75, 11.39 / 6.38 = 1.79
    "tongue_ratio": 0.26,      # 1.10 / 3.96 = 0.28, 1.56 / 6.38 = 0.245
    "tongue_range": (1.1, 1.56),
}


# --- Karat-aware minimums ---------------------------------------------------------------------------------

@cache
def karat_table() -> dict:
    d = yaml.safe_load(DEFAULTS.read_text())
    km = d["karat_multipliers"]
    return {"round": {int(k): float(v) for k, v in km["round"].items() if str(k).isdigit()},
            "flat": {int(k): float(v) for k, v in km["flat"].items() if str(k).isdigit()},
            "ear_post": {int(k): float(v) for k, v in d["minimums_mm"]["ear_post_diameter"]["by_karat"].items()},
            "functional": d["functional_parts"]["springs_clasp_tongues_lever_backs"]}


def karat_value(designer: float, kind: str, karat: int = 18) -> float:
    """max(designer, designer × multiplier) rounded up to 0.05 (engine_defaults minimums_mm); 18k/14k unchanged."""
    if kind == "not_scaled":
        return float(designer)
    mult = karat_table()[kind].get(int(karat), 1.0)
    if mult <= 1.0:
        return float(designer)
    return math.ceil(designer * mult * 20 - 1e-6) / 20


def spring_note(karat: int) -> str:
    return str(karat_table()["functional"].get(int(karat), ""))


def to_manifold(obj) -> m3d.Manifold:
    """CadQuery solid → manifold at the findings tessellation tolerance."""
    if isinstance(obj, m3d.Manifold):
        return obj
    shape = obj.val() if isinstance(obj, cq.Workplane) else obj
    if isinstance(obj, cq.Workplane) and len(obj.vals()) > 1:
        shape = cq.Compound.makeCompound(obj.vals())
    v, t = shape.tessellate(TESS_TOL, TESS_ANG)
    return S.trimesh_to_manifold(trimesh.Trimesh(np.array([p.toTuple() for p in v]), np.array(t), process=True))


# --- Shapes -----------------------------------------------------------------------------------------------

@dataclass
class Finding:
    """A generated finding. cast=True goes into the metal STL; cast=False is bought (3DM + spec sheet only).
    `dims` holds the key dimensions as built, `bought` the line for the spec sheet."""
    name: str
    kind: str
    cast: bool
    dims: dict
    solid: object = None  # cq.Workplane or m3d.Manifold
    notes: list = field(default_factory=list)
    bought: dict | None = None

    def manifold(self) -> m3d.Manifold:
        return to_manifold(self.solid)

    def mesh(self):
        return S.manifold_to_trimesh(self.manifold())

    def placed(self, frame) -> m3d.Manifold:
        return S.place(self.manifold(), frame)


def torus(inner_d: float, wire: float, axis: str = "Z") -> cq.Workplane:
    """Round-wire ring, centred at the origin, ring axis along `axis`."""
    R = inner_d / 2 + wire / 2
    d = {"X": cq.Vector(1, 0, 0), "Y": cq.Vector(0, 1, 0), "Z": cq.Vector(0, 0, 1)}[axis]
    return cq.Workplane("XY").add(cq.Solid.makeTorus(R, wire / 2, pnt=cq.Vector(0, 0, 0), dir=d))


def _sphere(p, r, n=24):
    return m3d.Manifold.sphere(r, n).translate(list(map(float, p)))


def wire_path(points, d: float, closed: bool = False, n: int = 24) -> m3d.Manifold:
    """Round wire of Ø d along a polyline (Catmull-Rom smoothed): union of capsule hulls, ball ends."""
    p = np.asarray(points, float)
    if closed:
        p = np.vstack([p, p[:1]])
    # Catmull-Rom densification, ≥ 4 samples per segment and ≤ 0.6 × d apart
    ext = np.vstack([p[-2] if closed else p[0], p, p[1] if closed else p[-1]])
    pts = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        k = max(4, int(math.ceil(np.linalg.norm(p2 - p1) / (0.6 * d))))
        for t in np.linspace(0, 1, k, endpoint=False):
            pts.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    pts.append(p[-1])
    r = d / 2
    caps = [m3d.Manifold.batch_hull([_sphere(a, r, n), _sphere(b, r, n)]) for a, b in zip(pts[:-1], pts[1:])]
    return m3d.Manifold.batch_boolean(caps, m3d.OpType.Add)


# --- Jump rings and bails ---------------------------------------------------------------------------------

def jump_ring(inner_d: float = RULES["jump_ring_id"], wire: float = RULES["jump_ring_wire"], karat: int = 18,
              axis: str = "Z", cast: bool = False) -> Finding:
    """Round jump ring, OD = ID + 2 × wire. The wire is karat-scaled as a round part (min.jumpring.*.derived)."""
    w = karat_value(wire, "round", karat)
    # a thicker 21k/22k wire keeps the designer aspect ratio (ID/wire 1.43, 12#10010P), so the ID grows with it
    inner_d = max(inner_d, math.ceil(1.43 * w * 20 - 1e-6) / 20) if w > wire else inner_d
    lo, hi = RULES["jump_ring_wire_range"]
    notes = [] if lo <= w <= hi * 1.35 else [f"wire {w} outside the designer {lo}–{hi}"]
    ar = inner_d / w
    if ar < 1.4:  # designer minimum 1.0 / 0.7 = 1.43 (12#10010P)
        notes.append(f"aspect ratio ID/wire {ar:.2f} below the designer 1.43")
    dims = {"id": inner_d, "wire": w, "od": inner_d + 2 * w, "aspect_ratio": round(ar, 2)}
    bought = None if cast else {"item": "jump ring", "spec": f"ID {inner_d:.1f} × wire {w:.2f} mm (OD {inner_d + 2 * w:.1f})",
                                "karat": karat, "qty": 1}
    return Finding("jump ring", "jump_ring", cast, dims, torus(inner_d, w, axis), notes, bought)


def bail_opening(chain_width: float | None, designer_min: float = 1.0) -> float:
    """Inner opening a bail needs: never below the designer value, and ≥ chain width + 0.5 (vs_bail_chain_fit)."""
    if chain_width is None:
        return designer_min
    return max(designer_min, round(chain_width + RULES["chain_pass_margin"], 2))


def flat_ring_bail(chain_width: float | None = None, karat: int = 18, with_jump_ring: bool = True,
                   cast_jump_ring: bool = False) -> list[Finding]:
    """neck10010: a flat ring (OD 2.2 / ID 1.0 / 0.7 thick) lying in the XY face plane above the attachment
    point, fused to it by 2 lugs, plus the chain jump ring hanging through it at 90° (bought by default, built
    for the 3DM). With cast_jump_ring both rings are opened together until they clear by ≥ 0.3 (the designer's
    0.039 would fuse when cast in place)."""
    od0, id0, t0 = RULES["flat_ring"]
    t = karat_value(t0, "round", karat)
    w = karat_value((od0 - id0) / 2, "round", karat)
    lx, ly, lz = RULES["flat_ring_lug"]
    idd = bail_opening(chain_width, id0)

    def build(idd):
        od = idd + 2 * w
        cy = od / 2 + 0.3  # ring centre above the piece top; the lugs bridge the gap
        ring = cq.Workplane("XY").circle(od / 2).circle(idd / 2).extrude(t).translate((0, cy, -t / 2))
        for s in (-1, 1):
            ring = ring.union(cq.Workplane("XY").box(min(lx, od / 2), ly, min(lz, t))
                              .translate((s * od / 4, ly / 2 - 0.1, 0)))
        flat = Finding("flat ring bail", "flat_ring_bail", True,
                       {"od": round(od, 3), "id": idd, "thick": t, "wire": w, "lug": (lx, ly, lz),
                        "centre_y": round(cy, 3)}, to_manifold(ring))
        jr = jump_ring(idd, RULES["jump_ring_wire"], karat, axis="X", cast=cast_jump_ring)
        R2 = idd / 2 + jr.dims["wire"] / 2
        # the loose ring's centreline passes through the flat ring's hole centre, its hole around the flat wire
        jr.solid = jr.manifold().translate([0, cy + R2, 0])
        return flat, jr

    flat, jr = build(idd)
    if with_jump_ring and cast_jump_ring:
        while min_gap(flat.manifold(), jr.manifold()) < MIN_CLEARANCE and idd < 4.0:
            idd = round(idd + 0.1, 2)
            flat, jr = build(idd)
    if not with_jump_ring:
        return [flat]
    jr.dims["gap_to_flat_ring"] = round(min_gap(flat.manifold(), jr.manifold()), 3)
    return [flat, jr]


def rabbit_ear_bail(chain_width: float | None = None, karat: int = 18) -> Finding:
    """GPD-0006 V bail: two mirrored round-wire ears (area-equivalent Ø of 1.1 × 0.91), each a closed loop in a
    front-back plane, splaying in X from the root to the top, on a connector block. The block sits behind the
    attachment point (z < 0), the ears rise along +Y. The void grows only if the chain needs it."""
    wa, wb = RULES["rabbit_wire"]
    d = karat_value(RULES["rabbit_wire_eq"], "round", karat)
    vz, vy = RULES["rabbit_void"]
    vz = max(vz, bail_opening(chain_width, vz))
    x0, x1 = RULES["rabbit_splay"]
    bx, by, bz = RULES["rabbit_block"]
    a, b = vy / 2 + d / 2, vz / 2 + d / 2  # centreline semi-axes (y, z)
    yc, zc = by / 2 + a - d / 2, -bz / 2
    ears = []
    for s in (-1, 1):
        pts = []
        for th in np.linspace(0, 2 * math.pi, 28, endpoint=False):
            y = yc - a * math.cos(th)
            z = zc + b * math.sin(th)
            x = s * (x0 + (x1 - x0) * (y - (yc - a)) / (2 * a))
            pts.append((x, y, z))
        ears.append(wire_path(pts, d, closed=True))
    block = to_manifold(cq.Workplane("XY").box(bx, by, bz).translate((0, by / 2 - 0.2, -bz / 2)))
    man = m3d.Manifold.batch_boolean(ears + [block], m3d.OpType.Add)
    dims = {"wire_eq_d": round(d, 3), "wire_designer": (wa, wb), "void_front_back": round(vz, 3), "void_height": vy,
            "splay": (x0, x1), "block": (bx, by, bz),
            "top_above_block_centre": round(by / 2 + 2 * a - (by / 2 - 0.2), 3)}
    return Finding("rabbit-ear bail", "rabbit_ear_bail", True, dims, man)


def hidden_bail(chain_width: float | None = None, karat: int = 18, length: float = RULES["hidden_length"]) -> Finding:
    """Tube bail hidden behind the head: a horizontal tube (axis X) whose front wall touches the back of the
    piece at the attachment point, bore ≥ chain + 0.5 (min 2.4 catalogue), wall 0.6 karat-scaled (flat)."""
    bore = max(RULES["hidden_bore"], bail_opening(chain_width, RULES["hidden_bore"]))
    wall = karat_value(RULES["hidden_wall"], "flat", karat)
    ro = bore / 2 + wall
    tube = (cq.Workplane("YZ").circle(ro).circle(bore / 2).extrude(length).translate((-length / 2, 0, -ro + 0.2)))
    return Finding("hidden bail", "hidden_bail", True, {"bore": bore, "wall": wall, "length": length, "od": 2 * ro},
                   tube, ["no designer file has a hidden bail: catalogue values, confidence L"])


def drop_eye(inner_d: float = RULES["drop_eye"][0], wire: float = RULES["drop_eye"][1], karat: int = 18,
             in_plane: bool = True) -> Finding:
    """Top eye of a drop (earring122 1.6 / 0.8; KOCANLı lies in the piece plane). The ring centre sits
    ID/2 + wire/2 above the attachment point so the wire overlaps the piece by about half its Ø."""
    w = karat_value(wire, "round", karat)
    R = inner_d / 2 + w / 2
    ring = torus(inner_d, w, "Z" if in_plane else "X").translate((0, R + w / 4, 0))
    return Finding("drop eye", "drop_eye", True, {"id": inner_d, "wire": w, "od": inner_d + 2 * w}, ring)


# --- Earring findings -------------------------------------------------------------------------------------

def ear_post(karat: int = 18, length: float = RULES["post_len"], notches: int = 1) -> Finding:
    """Bought friction post on the -Z axis (into the ear, from the back face at z = 0), Ø per karat
    (engine_defaults: 0.80 / 0.95 / 1.0), locking notch(es) 2 mm from the tip."""
    d = karat_table()["ear_post"].get(int(karat), RULES["post_d"])
    r = d / 2
    post = cq.Workplane("XY").circle(r).extrude(-length).edges("<Z").fillet(r * 0.6)
    nd, nw = RULES["post_notch_depth"], RULES["post_notch_width"]
    for i in range(notches):
        zc = -length + RULES["post_notch_from_tip"] + i * RULES["post_notch_pitch"]
        groove = (cq.Workplane("XY").circle(r + 0.1).circle(r - nd).extrude(nw).translate((0, 0, zc - nw / 2)))
        post = post.cut(groove)
    dims = {"d": d, "length": length, "notches": notches,
            "notch_from_tip": RULES["post_notch_from_tip"], "notch_depth": nd}
    bought = {"item": "ear post (friction, notched)", "spec": f"Ø{d:.2f} × {length:.0f} mm, {notches} notch, hard {karat}k",
              "karat": karat, "qty": 1}
    back = {"item": "friction ear back", "spec": "5 mm", "karat": karat, "qty": 1}
    f = Finding("ear post", "ear_post", False, dims, post, ["posts are drawn wire, never cast (CVB-09)"], bought)
    f.dims["back"] = back
    return f


def post_seat(karat: int = 18) -> Finding:
    """Cast boss on the back of a stud (z ≤ 0 side) with a blind hole for soldering the bought post."""
    d = karat_table()["ear_post"].get(int(karat), RULES["post_d"])
    bd, bh = RULES["post_boss_d"], RULES["post_boss_h"]
    hole = d + 0.05
    # boss from z = 0.3 (sunk into the piece) back to z = −0.9, the blind hole opening on its back face
    boss = (cq.Workplane("XY").circle(bd / 2).extrude(bh).translate((0, 0, -bh + 0.3))
            .cut(cq.Workplane("XY").circle(hole / 2).extrude(RULES["post_hole_depth"]).translate((0, 0, -bh + 0.3))))
    return Finding("post seat", "post_seat", True, {"boss_d": bd, "boss_h": bh, "hole_d": hole,
                                                    "hole_depth": RULES["post_hole_depth"]}, boss,
                   ["no stud in the designer set: catalogue values (pad cup 2.5), confidence L"])


def french_hook(karat: int = 18, height: float = RULES["hook_height"]) -> Finding:
    """Bought French (fish) hook in the YZ plane: a loop (ID 2.0) at the origin, the front shank rising, an
    arc over the top and the back leg hanging behind the ear (overall height ≈ 20)."""
    w = RULES["hook_wire"]
    li = RULES["hook_loop_id"]
    R = li / 2 + w / 2
    h = height - R - w
    pts = [(0, R * math.sin(a), R - R * math.cos(a)) for a in np.linspace(math.pi * 0.15, math.pi * 1.6, 8)]
    pts = [(0, y, z - R) for _, y, z in pts]
    pts = [(0, p[1], p[2]) for p in pts] + [(0, R * 1.2, 0.6), (0, 0.45 * h, 0.5), (0, 0.8 * h, 1.2),
                                              (0, h, 3.5), (0, h * 0.97, 6.5), (0, 0.8 * h, 8.0),
                                              (0, 0.45 * h, 8.6)]
    pts = [(x, y, -z) for x, y, z in pts]  # back leg behind the piece (−Z)
    man = wire_path(pts, w)
    bb = man.bounding_box()
    dims = {"wire": w, "loop_id": li, "height": round(bb[4] - bb[1], 2)}
    bought = {"item": "French ear wire", "spec": f"{w:.2f} mm wire (21 ga), ≈ {height:.0f} mm tall", "karat": karat, "qty": 1}
    return Finding("French hook", "french_hook", False, dims, man, [], bought)


def lever_back(karat: int = 18, height: float = RULES["lever_height"]) -> Finding:
    """Bought lever-back: front plate with the open ring (ID 1.25) at the bottom, the ear wire curving up and
    over to the hinged lever at the back."""
    w = RULES["lever_wire"]
    li = RULES["lever_loop_id"]
    ring = to_manifold(torus(li, w, "X").translate((0, 0, 0)))
    plate = to_manifold(cq.Workplane("XY").box(2.2, 0.45 * height, 0.6)
                             .translate((0, li / 2 + w + 0.45 * height / 2 - 0.1, -0.3)))
    wire = wire_path([(0, 0.85 * height, -0.3), (0, height - 1.5, -1.0), (0, height - 0.4, -3.5),
                      (0, height - 2.0, -6.0), (0, 0.55 * height, -6.4)], w)
    lever = to_manifold(cq.Workplane("XY").box(1.6, 0.5 * height, 0.5)
                             .translate((0, li / 2 + w + 0.5 * height / 2, -6.4)))
    man = m3d.Manifold.batch_boolean([ring, plate, wire, lever], m3d.OpType.Add)
    bb = man.bounding_box()
    bought = {"item": "lever-back ear wire", "spec": f"{w:.2f} mm wire, ≈ {height:.0f} mm, open ring ID {li}",
              "karat": karat, "qty": 1}
    notes = [f"{karat}k springs: {spring_note(karat)}"] if karat in (21, 22) else []
    return Finding("lever-back", "lever_back", False, {"wire": w, "loop_id": li, "height": round(bb[4] - bb[1], 2)},
                   man, notes, bought)


# --- Hinge knuckles ---------------------------------------------------------------------------------------

def hinge_knuckles(length: float, n: int = 3, karat: int = 18, axial_gap: float = MIN_CLEARANCE,
                   hole: float = RULES["hinge_hole"], pin: float | None = None,
                   wall: float | None = None) -> tuple[Finding, Finding, Finding]:
    """Alternating knuckles along X (centred at the origin) for two leaves, a pin hole through all of them and
    an axial gap ≥ 0.3 between neighbours. Leaf A gets knuckles 0, 2, 4…; leaf B 1, 3… The pin (bought wire)
    is the third Finding. Pin and wall are karat-scaled as hinge pins ("flat", min.hingepin.*.derived).
    pin / wall default to the bangle hinge (EE1/EE2: 2.0 / 0.9); bracelet links pass their own rivet scale
    (GLBR-0020 rivet pivots: pin 0.8 in a 2.5 eye, bracelet.STATION); the hole stays pin + 0.21."""
    if n % 2 == 0 or n < 3:
        raise ValueError("knuckle count must be odd and ≥ 3 (FCW-073)")
    if axial_gap < MIN_CLEARANCE:
        raise ValueError(f"axial gap {axial_gap} < {MIN_CLEARANCE}")
    if pin is not None:
        hole = 0.0
    pin = karat_value(RULES["hinge_pin"] if pin is None else pin, "flat", karat)
    hole = max(hole, pin + (RULES["hinge_hole"] - RULES["hinge_pin"]))
    wall = karat_value(RULES["hinge_wall"] if wall is None else wall, "flat", karat)
    od = hole + 2 * wall
    seg = (length - (n - 1) * axial_gap) / n
    if seg < od * 0.5:
        raise ValueError(f"hinge of {length} mm too short for {n} knuckles of Ø{od:.2f}")
    leaves = ([], [])
    x = -length / 2
    for i in range(n):
        k = (cq.Workplane("YZ").circle(od / 2).circle(hole / 2).extrude(seg).translate((x, 0, 0)))
        leaves[i % 2].append(k)
        x += seg + axial_gap

    def merge(parts):
        w = parts[0]
        for p in parts[1:]:
            w = w.union(p)
        return w

    dims = {"length": length, "n": n, "knuckle_len": round(seg, 3), "od": round(od, 3), "hole": round(hole, 3),
            "wall": round(wall, 3), "pin": pin, "axial_gap": axial_gap}
    a = Finding("hinge leaf A", "hinge_knuckles", True, dict(dims, knuckles=len(leaves[0])), merge(leaves[0]))
    b = Finding("hinge leaf B", "hinge_knuckles", True, dict(dims, knuckles=len(leaves[1])), merge(leaves[1]))
    p = Finding("hinge pin", "hinge_pin", False, {"d": pin, "length": length + 2 * 1.25},
                cq.Workplane("YZ").circle(pin / 2).extrude(length + 2.5).translate((-length / 2 - 1.25, 0, 0)),
                ["leave 1.25–1.5 per side for riveting (FCW-077)"],
                {"item": "hinge pin wire", "spec": f"Ø{pin:.2f} × {length + 2.5:.1f} mm, hard {karat}k", "karat": karat,
                 "qty": 1})
    return a, b, p


def knuckle_clearance_cutter(hinge: Finding, clearance: float = MIN_CLEARANCE) -> m3d.Manifold:
    """One cylinder per knuckle of this leaf, grown by `clearance` radially and axially. Subtract it from the
    OTHER half's body (before adding that half's own knuckles) so the hinge turns without the parts fusing."""
    r = hinge.dims["od"] / 2 + clearance + 0.005  # + facet allowance of the 96-gon
    cut = []
    for k in hinge.manifold().decompose():
        kb = k.bounding_box()
        x0, x1 = kb[0] - clearance - 0.005, kb[3] + clearance + 0.005
        cut.append(m3d.Manifold.cylinder(x1 - x0, r, r, 96).rotate([0, 90, 0]).translate([x0, 0, 0]))
    return m3d.Manifold.batch_boolean(cut, m3d.OpType.Add)


# --- Box clasp --------------------------------------------------------------------------------------------

def box_clasp(link_width: float, karat: int = 18, length: float | None = None,
              height: float | None = None) -> dict:
    """Stone-set box clasp sized by the link width (GLBR-0013/0031). Returns {'box', 'tongue', 'seat_frames',
    'dims', 'notes'}: the box (open on the +X end, walls 0.8, a 'seat' plate on top whose frames carry the
    continued stone row) and the tongue (cover plate + spring blade with a split), both cast, laid out apart.
    In the assembled position the blade clears the box inside by ≥ 0.3 on every side."""
    W = link_width + RULES["box_width_add"]
    H = height or RULES["box_height_ratio"] * W
    L = length or RULES["box_len_ratio"] * W
    wall = karat_value(RULES["box_wall"], "flat", karat)
    lo, hi = RULES["tongue_range"]
    t = min(hi, max(lo, RULES["tongue_ratio"] * W))
    box = (cq.Workplane("XY").box(L, W, H).translate((L / 2, 0, H / 2))
           .cut(cq.Workplane("XY").box(L - wall + 0.01, W - 2 * wall, H - 2 * wall)
                .translate(((L - wall) / 2 + wall + 0.005, 0, H / 2))))
    # blade: inside clearance 0.3 to the side walls, floor and roof
    bw = W - 2 * wall - 2 * MIN_CLEARANCE
    bt = min(t, H - 2 * wall - 2 * MIN_CLEARANCE)
    bl = L - wall - MIN_CLEARANCE
    cover = cq.Workplane("XY").box(wall + 0.6, W, H).translate((-(wall + 0.6) / 2, 0, H / 2))
    blade = cq.Workplane("XY").box(bl, bw, bt).translate((bl / 2, 0, H / 2))
    split = cq.Workplane("XY").box(bl * 0.7, bw + 1, 0.3).translate((bl - bl * 0.35, 0, H / 2))
    tongue = cover.union(blade).cut(split)
    # assembled: tongue cover sits at x = L + clearance, blade pointing −X into the box
    tongue_asm = tongue.mirror("YZ").translate((L + wall + 0.6 + MIN_CLEARANCE, 0, 0))
    n_st = max(1, int(round(L / W)))
    seat_frames = [S.frame_at([L * (i + 0.5) / n_st, 0, H], [0, 0, 1], [1, 0, 0]) for i in range(n_st)]
    notes = []
    if karat in (21, 22):
        notes.append(f"tongue spring in {karat}k: {spring_note(karat)}")
    dims = {"box": (round(L, 3), round(W, 3), round(H, 3)), "wall": wall, "tongue_thick": round(bt, 3),
            "tongue_designer_thick": round(t, 3), "blade": (round(bl, 3), round(bw, 3)), "stations": n_st}
    return {"box": Finding("box clasp", "box_clasp", True, dims, box, notes),
            "tongue": Finding("box clasp tongue", "box_clasp_tongue", True, dims, tongue, notes),
            "tongue_assembled": tongue_asm, "seat_frames": seat_frames, "dims": dims, "notes": notes}


def min_gap(a: m3d.Manifold, b: m3d.Manifold, search: float = 2.0) -> float:
    """Smallest distance between two solids (manifold3d), capped at `search`."""
    return float(a.min_gap(b, search))


@cache
def densities() -> dict:
    """g/cm³ per karat (yellow) from engine_defaults.yaml metals."""
    d = yaml.safe_load(DEFAULTS.read_text())["metals"]
    return {int(v["karat"]): float(v["density_g_cm3"]) for k, v in d.items() if k.endswith("_yellow")}


def weight_g(volume_mm3: float, karat: int = 18) -> float:
    return round(volume_mm3 * densities()[int(karat)] / 1000, 2)


def bought_list(findings) -> list[dict]:
    out = []
    for f in findings:
        if f.bought:
            out.append(f.bought)
        if isinstance(f.dims.get("back"), dict):
            out.append(f.dims["back"])
    return out
