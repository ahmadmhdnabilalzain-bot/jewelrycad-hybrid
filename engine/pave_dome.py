"""Pavé tile dome: the designer's construction for a tall pavé dome ring (#231; GROUP_figurative "pavedome").

Why a builder and not lightening (measured on `pavedome_1c` at US 7, 18k, #231): the Tripo dome already comes as
tiles over a tunnel on a liner, but its skin is thick and lumpy: 684 mm³ (10.6 g). Hollowing every tile down to
the designer's 0.6 floor would leave about 604 mm³ (9.4 g); an open back at that floor about 566 mm³ (8.8 g). The
gate accepts ≤ 7.0 g, and the designer's own file (a1, ID 16.56) is 413.7 mm³ = 6.4 g. GROUP_figurative §2: this
piece has "no free sculpt at all: counts, ratios and one drawn motif, arrayed". So it is built, not lightened.

Designer construction (a1 sections; analysis/pairs/pavedome.json `hidden_construction`, GROUP_figurative §1, §4.5):
- a continuous **liner** band, one skin thick, under the tiles;
- **tiles**: 12 over 207°, each an **inverted U** (an arched crown on two upright side walls, one skin thick)
  standing on the liner, cavity up to ~4–5 mm tall. The tiles are **open at their ends into the slits** (0.4–0.6,
  down to the liner): the cavity is one tunnel along the dome, vented at every slit (no sealed void). Only the
  dome's two outer ends are closed;
- the crown: 0.38 × ID above the bore at the top, falling to the shank by about ±125° (a1: 5.1 at ±60°, 3.8 at
  ±100°); body width 0.27 × ID at the top (a1 4.4–4.6), tapering to the shank;
- a **solid D-section shank** (a1: 3.1 wide, 1.8–1.95 thick) round the rest of the ring;
- **pavé** Ø0.8 (a1 pitch 0.85 = stone + 0.05) on each tile's crown and down its side walls: a seat cone + a through-hole into the cavity
  per stone (the holes are vents too) and 3 shared bead pins per stone (`seats.py` cutters and beads).

The head keeps one real size across ring sizes (`head_scale_id`: the reference US 6.5, never above the order); the
band absorbs the finger. On the pavedome gate mesh at US 7 (18k, 1.0 mm melee from the recommendation): ~455 mm³ =
7.05 g, the weight of a1 itself scaled to US 7 (7.06 g, analysis/WEIGHT_VARIANTS.md), against 10.6 g for the
Tripo dome; one body, no sealed void, castability WARN with thickness PASS (the Tripo mesh FAILs it).

Skin and liner follow the karat floor (`lighten.floors(karat)["wall"]`: 0.6 in 18k/14k, 0.75 / 0.85 in 21k / 22k);
the designer minimums are the floors and are never undercut. A tile whose cavity section would be under `vent_d`
(1.0, the long through hole a printed wax wants, decisions `wax_printed_minimums`, grade C) either way stays solid.

Frame: the job's canonical frame: bore centre at the origin, finger axis Y, head toward +Z. Lengths in mm.

    p = params_for(target_id=17.32)                       # photo ratios (designer law)
    p = params_for(target_id=17.32, mesh=tripo)           # crown height (width ≤ the law) from the Tripo mesh
    man, rep = build(p, karat="18k")
    metal, stones, pave_rep = pave(man, p, rep)          # seats + beads; stones = [(d, seat frame 4×4)]
"""

from __future__ import annotations

import math
import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import manifold3d as m3d
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import detail_metrics as DM
import lighten as L

# --- designer law (pavedome.json, GROUP_figurative §1) ----------------------------------------------------------
DESIGNER = {
    "height_over_id": 0.38,      # dome top above the bore top / ID
    "head_width_over_id": 0.27,  # tile length along the finger / ID (a1 body 4.4–4.6; 0.31 counts the side beads)
    "shank_width_over_id": 0.19,  # bottom shank width / ID (3.2 on 16.56)
    "shank_thickness": 1.8,
    "arc_deg": 207.0,
    "n_tiles": 12,
    "slit": 0.5,                 # 0.4–0.6
    "vent_d": 1.0,               # wax_printed_minimums, grade C (lead's ruling): the smallest cavity section kept
    "stone_d": 0.8,              # a1: seat pitch 0.85 = stone + 0.05, hole Ø0.40 (≈ 0.45–0.5 × stone)
    "taper_deg": 125.0,          # the crown falls to the shank by ±125° (a1: 6.4 at the top, 5.1 at ±60°, 3.8 at ±100°)
    "height_power": 1.0,         # H(φ) = t + (Hmax − t) · cos(π/2 · |φ| / taper) ** p
    "lean": 0.2,                 # the tiles lean like shingles: each end face tilts ≈ 11° (x += 0.2 · z along the ring),
                                 # so its polished arch and the dark tunnel under it show between the pavé fields
    "wave_over_id": 0.085,       # the S-wave: the band sways ±1.3–1.5 along the finger, one period per turn (1.4 / 16.56)
    "volume_mm3": 413.7,         # the designer's pavedome, ID 16.56 (6.4 g in 18k)
    "id_mm": 16.56,
}
SHANK_RISE = 0.9  # the D section's arch / its thickness (sides 0.18 upright on 1.8: a1's bottom is about 4.1 mm²,
                  # rounder than a 0.75 arch's 4.96 mm² at US 7)


@dataclass
class DomeParams:
    target_id: float
    height: float          # dome top above the bore surface, mm
    head_width: float      # tile length along the finger axis at the top, mm
    shank_width: float
    shank_thickness: float
    arc_deg: float
    n_tiles: int
    slit: float = DESIGNER["slit"]
    vent_d: float = DESIGNER["vent_d"]
    stone_d: float = DESIGNER["stone_d"]
    height_power: float = DESIGNER["height_power"]
    taper_deg: float = DESIGNER["taper_deg"]
    lean: float = DESIGNER["lean"]
    wave: float = 0.0      # axial sway y += wave · sin φ (the side views' S-curve); params_for sets the designer's

    @property
    def R(self) -> float:
        return self.target_id / 2


def head_scale_id(target_id: float) -> float:
    """The ID the head's photo ratios are applied to: the reference ring size (shank.REF_ID_MM, US 6.5), never above
    the order. A photo has no absolute scale, and a designer resizes a ring by its shank, never by growing the
    head (shank.resize_shank keeps heads rigid), so the dome keeps one real size across ring sizes; a smaller
    order scales the whole piece down (shank.nominal_scale_id's rule)."""
    import shank
    return min(float(target_id), shank.REF_ID_MM)


def params_for(target_id: float, mesh=None, **over) -> DomeParams:
    """Designer-law parameters for this finger size; with a canonical-frame `mesh` (the Tripo form), the dome
    height is measured on it instead (`measure`), clamped to the designer range. The head (height, width, the
    dome's arc length, the shank section) is sized at `head_scale_id`; only the band follows the finger."""
    d = DESIGNER
    s = head_scale_id(target_id)
    p = DomeParams(target_id=target_id, height=d["height_over_id"] * s, head_width=d["head_width_over_id"] * s,
                   shank_width=max(d["shank_width_over_id"] * s, 2.0), shank_thickness=d["shank_thickness"],
                   arc_deg=d["arc_deg"] * s / target_id, n_tiles=d["n_tiles"], wave=d["wave_over_id"] * s)
    if mesh is not None:
        m = measure(mesh, target_id)
        # the photo's form gives the crown height (GROUP_figurative head envelope 0.25–0.41 × ID), as a ratio of the
        # mesh's own bore. Its width and arc are not trusted past the designer law: Tripo's blob pavé widens the
        # dome (pavedome_1c: 5.94 = 0.34 × ID against a1's 0.27; the stones and beads stand proud of the tile
        # sides) and its head comes out lopsided (117° measured against a1's 207°), and both put the weight back
        # up (#231: 7.66 g at US 7 with the width at +10 %). So the width can only narrow the law (by ≤ 10 %), and
        # the arc is the law's.
        p = replace(p, height=float(np.clip(m["height"] / target_id, 0.25, 0.41)) * s,
                    head_width=float(np.clip(m["head_width"], 0.9 * p.head_width, p.head_width)))
    return replace(p, **over)


def measure(mesh, target_id: float, bin_deg: float = 3.0) -> dict:
    """Dome height above the bore, head width (along Y) at the top, and the dome's arc on a canonical-frame mesh.
    The arc is where the metal stands higher than 1.6 × the bottom shank's height."""
    v = np.asarray(mesh.vertices if hasattr(mesh, "vertices") else mesh.to_mesh().vert_properties[:, :3], float)
    phi = np.degrees(np.arctan2(v[:, 0], v[:, 2]))  # 0 = top (+Z)
    r = np.hypot(v[:, 0], v[:, 2])
    R = target_id / 2
    bins = np.arange(-180, 180 + bin_deg, bin_deg)
    idx = np.clip(np.digitize(phi, bins) - 1, 0, len(bins) - 2)  # φ = +180° exactly falls in the last bin
    h = np.full(len(bins) - 1, np.nan)
    for b in np.unique(idx):
        h[b] = np.percentile(r[idx == b], 98) - R
    h = np.nan_to_num(h, nan=0.0)
    centres = (bins[:-1] + bins[1:]) / 2
    bottom = float(np.median(h[np.abs(np.abs(centres) - 180) < 30]))
    tall = h > max(1.6 * bottom, bottom + 1.0)
    arc = float(tall.sum() * bin_deg)
    # the width bin by bin and then the median: a band that sways along the finger (a1's S-wave) would read wider
    # than it is over the whole ±15°
    ws = [np.ptp(np.percentile(v[idx == b, 1], [1, 99])) for b in np.unique(idx[np.abs(phi) < 15])]
    width = float(np.median(ws)) if ws else 0.0
    return {"height": float(h[np.abs(centres) < 15].max()), "head_width": width, "arc_deg": arc,
            "bottom_height": bottom}


# --- geometry ---------------------------------------------------------------------------------------------------

def height_at(p: DomeParams, phi_deg: float) -> float:
    """Dome height above the bore at angle φ (0 = top); the shank's thickness at the arc's ends."""
    a = min(abs(phi_deg) / max(p.taper_deg, p.arc_deg / 2), 1.0)
    return p.shank_thickness + (p.height - p.shank_thickness) * math.cos(math.pi / 2 * a) ** p.height_power


def width_at(p: DomeParams, phi_deg: float) -> float:
    a = min(abs(phi_deg) / max(p.taper_deg, p.arc_deg / 2), 1.0)
    return p.shank_width + (p.head_width - p.shank_width) * math.cos(math.pi / 2 * a) ** 0.5


def tile_section(h: float, w: float, rise: float) -> m3d.CrossSection:
    """A tile's cross-section in the (y, z) plane, z from the bore surface: a rectangle of width w standing on the
    bore from z = −0.05 (overlapping nothing below the bore: the bore is cut exactly later) up to h − rise at the
    side walls, closed by an elliptical arch rising `rise` to the crown at z = h (a1: an inverted U, its walls
    upright, its crown arched)."""
    # sampled by the arch's tangent direction, not its parameter: equal turning per facet, so the tight shoulders get
    # as many facets as the flat crown (32 even steps gave them 7-16 deg facets 0.2 mm wide, issue #280)
    a, b = w / 2, max(rise, 1e-6)
    th = np.linspace(0, math.pi, DM.segments(max(a * a / b, b * b / a), math.pi) + 1)
    t = np.arctan2(b * np.sin(th), a * np.cos(th))
    y = (w / 2) * np.cos(t)
    z = (h - rise) + rise * np.sin(t)
    pts = np.vstack([[[w / 2, 0.0]], np.column_stack([y, z]), [[-w / 2, 0.0]]])
    return m3d.CrossSection([pts])  # counter-clockwise: right foot → crown → left foot


def _param_extrude(cs: m3d.CrossSection, phi0: float, phi1: float, scale: float) -> m3d.Manifold:
    """A section in (y, z) extruded over the angle range [phi0, phi1] (radians) in parameter space, where
    x = φ · scale (scale = a radius, so the refinement below works in mm)."""
    m = m3d.Manifold.extrude(cs, (phi1 - phi0) * scale).translate([0, 0, phi0 * scale])
    # (y, z, x) → (x, y, z)
    return m.transform(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0]], float))


def _lean(m: m3d.Manifold, lean: float) -> m3d.Manifold:
    """Shear a tile in parameter space, x += lean · z: the crown and the side walls stay where they are (both are
    extruded along x), only the end faces tilt, so each tile overhangs the next like a shingle."""
    return m.transform(np.array([[1, 0, lean, 0], [0, 1, 0, 0], [0, 0, 1, 0]], float)) if lean else m


def _to_ring(m: m3d.Manifold, R: float, scale: float, edge: float = 0.3, wave: float = 0.0) -> m3d.Manifold:
    """Parameter space (x = φ · scale, y, z above the bore) → the ring frame; refined first so the bend is smooth.
    `wave` sways every section along the finger by wave · sin φ (a1's S-curve); radii are kept, so the bore stays
    the exact cylinder."""
    def warp(v: np.ndarray) -> np.ndarray:
        phi, y, r = v[:, 0] / scale, v[:, 1], R + v[:, 2]
        return np.column_stack([r * np.sin(phi), y + wave * np.sin(phi), r * np.cos(phi)])
    return m.refine_to_length(edge).warp_batch(warp)


@dataclass
class Tile:
    index: int
    phi0_deg: float
    phi1_deg: float
    height: float
    width: float
    hollow: bool


def build(p: DomeParams, karat: str = "18k", hollow: bool = True) -> tuple[m3d.Manifold, dict]:
    """The metal ring (one watertight body, no sealed void) and its report. hollow=False: the same envelope
    solid (the reference the hollow tiles are weighed against)."""
    skin = L.floors(karat)["wall"]  # designer 0.6 in 18k, karat-scaled; also the liner
    liner = skin
    R, half = p.R, p.arc_deg / 2
    scale = R + p.height  # φ → mm at the crown (the refinement's yardstick)
    step = p.arc_deg / p.n_tiles
    slit_deg = math.degrees(p.slit / (R + liner))  # the slit's width at the liner top (wider above)
    wall_deg = math.degrees(skin / (R + liner))  # an end wall measured at its narrowest radius

    # shank: the plain band round the rest of the ring, reaching 1.3 tiles under each end of the dome
    rest = 360 - p.arc_deg + 2.6 * step  # 1.3 tiles under each end: never on a liner segment's boundary (step / 4)
    # a D section (a1's bottom: 3.1 wide, 1.95 thick, about 4.1 mm²): low upright sides, an arched back
    sh = tile_section(p.shank_thickness, p.shank_width, SHANK_RISE * p.shank_thickness)
    shank = _param_extrude(sh, math.radians(half - 1.3 * step), math.radians(half - 1.3 * step + rest), scale)

    solids, cavities, tiles = [], [], []
    for i in range(p.n_tiles):
        a0 = -half + i * step + (slit_deg / 2 if i else 0)
        a1 = -half + (i + 1) * step - (slit_deg / 2 if i < p.n_tiles - 1 else 0)
        mid = (a0 + a1) / 2
        h, w = height_at(p, mid), width_at(p, mid)
        rise = min(0.25 * w, 0.3 * h)
        outer = tile_section(h, w, rise)
        solids.append(_lean(_param_extrude(outer, math.radians(a0), math.radians(a1), scale), p.lean))
        # the cavity: the section shrunk by the skin, standing on the liner; open into both slits (a1's tiles are
        # inverted U boxes, open at their ends: the slits vent them), closed only at the dome's two outer ends
        inner = outer.offset(-skin, m3d.JoinType.Round) ^ m3d.CrossSection.square([w, h]).translate([-w / 2, liner])
        open_box = False
        if hollow and not inner.is_empty():
            b = inner.bounds()
            # a cavity worth having: at least a vent's width (vent_d) each way, so investment flows in and drains
            if min(b[2] - b[0], b[3] - b[1]) >= p.vent_d:
                # 0.6 of the slit from each side: the two cavities overlap and clear the whole slit above the liner
                # (no web of shank left in it), but never end on the next tile's end face or the shank's (coincident
                # faces leave touching vertices that an STL's float32 round trip pinches)
                c0 = a0 + wall_deg if i == 0 else a0 - 0.6 * slit_deg
                c1 = a1 - wall_deg if i == p.n_tiles - 1 else a1 + 0.6 * slit_deg
                cavities.append(_lean(_param_extrude(inner, math.radians(c0), math.radians(c1), scale), p.lean))
                open_box = True
        tiles.append(Tile(i, round(a0, 3), round(a1, 3), round(h, 3), round(w, 3), open_box))
    # the liner under the dome: one band as wide as the tiles above it
    for a, b in zip(np.linspace(-half, half, 4 * p.n_tiles + 1)[:-1], np.linspace(-half, half, 4 * p.n_tiles + 1)[1:]):
        w = width_at(p, (a + b) / 2)
        cs = m3d.CrossSection.square([w, liner + 0.01]).translate([-w / 2, 0])
        solids.append(_param_extrude(cs, math.radians(a), math.radians(b) + 1e-4, scale))
    # warped separately and joined in the ring frame: the shank's far end (φ past 180°) meets the dome's first tile
    # there, not in parameter space; the cavities go last, so the shank's ends never fill them
    wv = p.wave
    metal = (_to_ring(m3d.Manifold.batch_boolean(solids, m3d.OpType.Add), R, scale, wave=wv)
             + _to_ring(shank, R, scale, wave=wv))
    if cavities:
        metal = metal - _to_ring(m3d.Manifold.batch_boolean(cavities, m3d.OpType.Add), R, scale, wave=wv)
    metal = metal.simplify(L.RULES["simplify_mm"])
    rep = {
        "params": asdict(p), "karat": L.karat_key(karat), "skin": skin, "liner": liner,
        "tiles": [asdict(t) for t in tiles], "hollow_tiles": sum(t.hollow for t in tiles),
        "volume_mm3": round(metal.volume(), 2),
        "bodies": L.n_solids(metal), "sealed_voids": L.n_voids(metal), "genus": metal.genus(),
        "manifold": metal.status() == m3d.Error.NoError,
    }
    return metal, rep


def _crown(h: float, w: float, rise: float, y: float) -> tuple[float, float]:
    """The tile's crown height z(y) above the bore and its slope dz/dy (the elliptical arch of `tile_section`)."""
    a = w / 2
    q = max(1 - (y / a) ** 2, 1e-9)
    return (h - rise) + rise * math.sqrt(q), -rise * (y / a ** 2) / math.sqrt(q)


def _ring_frame(R: float, phi_deg: float, y: float, z: float, dzdy: float):
    """4×4 frame on a tile's crown: origin at (φ, y, z above the bore), local z = the crown's outward normal,
    local x along the ring (φ)."""
    S = _seats()
    phi = math.radians(phi_deg)
    radial = np.array([math.sin(phi), 0.0, math.cos(phi)])
    tangent = np.array([math.cos(phi), 0.0, -math.sin(phi)])
    n = radial - dzdy * np.array([0.0, 1.0, 0.0])
    return S.frame_at(radial * (R + z) + [0.0, y, 0.0], n / np.linalg.norm(n), tangent)


def _sway(f: np.ndarray, wave: float) -> np.ndarray:
    """A frame laid on the unswayed ring, moved onto the swayed one (`_to_ring`'s y += wave · sin φ): the origin
    shifts along the finger and the axes follow the map's Jacobian (normals by its inverse transpose)."""
    if not wave:
        return f
    S = _seats()
    o = f[:3, 3]
    phi, r = math.atan2(o[0], o[2]), math.hypot(o[0], o[2])
    J = np.eye(3)
    J[1] += wave * math.cos(phi) / r * np.array([math.cos(phi), 0.0, -math.sin(phi)])  # ∇(wave · sin φ)
    n = np.linalg.solve(J.T, f[:3, 2])
    return S.frame_at(o + [0.0, wave * math.sin(phi), 0.0], n, J @ f[:3, 0])


def _wall_frame(R: float, phi_deg: float, y: float, z: float, side: float):
    """4×4 frame on a tile's upright side wall (y = ±w/2): local z = ±Y (outward), local x along the ring."""
    S = _seats()
    phi = math.radians(phi_deg)
    radial = np.array([math.sin(phi), 0.0, math.cos(phi)])
    tangent = np.array([math.cos(phi), 0.0, -math.sin(phi)])
    return S.frame_at(radial * (R + z) + [0.0, y, 0.0], [0.0, side, 0.0], tangent)


WALL_FIELD = "rows"  # the side walls' own unrolled field (#311); "lattice": the crown's lattice clipped (#260)


def pave_layout(p: DomeParams, rep: dict, sides: bool = True) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Pavé on each hollow tile (seats.py's triangular lattice, pitch = stone + 0.05, 3 shared beads per stone):
    on the crown between the slits (a bead rim from each slit) and inside the side walls, and with `sides` down
    each upright side wall to a rim above the liner (a1 is paved all over). Every through-hole opens into the
    tile's cavity. Returns the seat frames (on the metal surface) and the bead frames."""
    S = _seats()
    d, R, skin = p.stone_d, p.R, rep["skin"]
    lean, scale = p.lean, R + p.height  # build's shear: x (mm at the crown radius) += lean · z
    rim = 0.25
    need = _beads_needed(rep.get("karat", "18k"), d)  # 4 in 22k
    bd_d = bead_d_for(d, rep.get("karat", "18k"))
    stones, beads = [], []

    def lay(size_u, size_v, place, shift):
        """A hex lattice on the field, clipped to the leaned tile: a row at v keeps |u − shift(v)| ≤ size_u / 2 − d / 2
        (the tile's ends move by shift(v) along the ring; the half stone is _hex_layout's own margin). The lattice
        itself is not sheared, so the pitch stays the designer's."""
        if min(size_u, size_v) < d:
            return
        reach = max(abs(shift(-size_v / 2)), abs(shift(size_v / 2)))
        st, bd, downs, _ = S._hex_layout(d, size_u + 2 * reach, size_v, d / 2)
        if need > 3:  # the down triangles too: 6 beads round an inner stone, ≥ 4 at the field's edge
            bd = list(bd) + list(downs)

        def inside(q, o):  # never in a slit or past an edge
            u, v = q[0] + o[0], q[1] + o[1]
            return abs(u - shift(v)) <= size_u / 2 - d / 2 + 1e-6 and abs(v) <= size_v / 2 - d / 2 + 1e-6
        # the lattice's phase on the leaned field (#260): centred on the unleaned patch, a field shifted ~1.1 along
        # the ring kept 2 stones a row where 3 fit. Slide the whole lattice (pitch unchanged) to the phase that
        # seats the most stones; ties keep the smallest move.
        pitch = S.pave_pitch(d)
        phases = [(a * pitch, b * pitch * math.sqrt(3) / 2) for a in np.arange(8) / 8 for b in (0.0, 0.25, 0.5, 0.75)]
        o = max(phases, key=lambda o: (sum(inside(q, o) for q in st), -math.hypot(*o)))
        st = [np.asarray(q) + o for q in st if inside(q, o)]
        bd = [np.asarray(q) + o for q in bd]

        def clip(q):
            """A bead past the patch edge (in a slit, or off the tile) is pulled back onto the edge, where the rim
            (wider than the bead's radius) still carries it; never dropped, so an edge stone keeps its beads."""
            v = float(np.clip(q[1], -size_v / 2, size_v / 2))
            return np.array([np.clip(q[0], shift(v) - size_u / 2, shift(v) + size_u / 2), v])
        bd = np.unique(np.round([clip(q) for q in bd], 4), axis=0) if len(bd) else np.zeros((0, 2))
        kept = []  # two beads pulled onto the same edge point (0.014 apart) fuse into one: near-coincident pins
        for q in bd:  # leave slivers that break the float32 STL
            if all(np.hypot(*(q - k)) >= bd_d / 2 for k in kept):
                kept.append(q)
        bd = np.array(kept) if kept else np.zeros((0, 2))
        if len(st):
            bd = _top_up(np.array(st), bd, need, d, bd_d, clip)
            # 0.02 inside the girdle: on the curved crown a bead held at the 2-D limit can miss in 3-D
            per = np.array(S._beads_per_stone(st, list(bd), d - 0.04, bd_d)) if len(bd) else np.zeros(len(st), int)
            st = [q for q, n in zip(st, per) if n >= need]  # a stone the beads cannot hold is not set
        if not st:
            return
        sa = np.array(st)
        near = np.linalg.norm(bd[:, None] - sa[None], axis=2).min(1) - bd_d / 2 < d / 2 if len(bd) else []
        stones.extend(place(u, v) for u, v in st)
        beads.extend(place(u, v) for (u, v), k in zip(bd, near) if k)  # only beads holding a stone

    def lay_rows(z_lo, z_hi, arc, place, shift):
        """The side wall as its own field (#311): the curved wall unrolled, with the triangular lattice turned to
        run up the wall. Columns of stones a pitch apart rise from the liner rim to the crown's edge, neighbouring
        columns half a pitch apart in height, each column following the leaned tile (`shift`), and as many columns
        as the wall's length along the ring holds (`arc(z)`, longer near the crown). On a1's 1.7-2.7 mm walls rows
        along the ring alternate 2 and 1 stones, a zig-zag that, like the crown lattice clipped by the wall (#260),
        reads as a cluster with bare strips round it; a1 itself runs one column of seats down each wall."""
        pitch = S.pave_pitch(d)
        top, bot = z_hi - d / 2, z_lo + d / 2
        if top < bot:
            return
        v_mid = (z_lo + z_hi) / 2

        def columns(m, phase):
            col = pitch * math.sqrt(3) / 2
            for _ in range(40):  # the lean moves a column's stones along the ring: keep every stone a pitch apart
                st = []
                for j in range(m):
                    u0 = (j - (m - 1) / 2) * col
                    z = top - ((j + phase) % 2) * pitch / 2
                    while z >= bot - 1e-9:
                        if abs(u0) <= arc(z) / 2 - d / 2 + 1e-6:
                            st.append(np.array([shift(z - v_mid) + u0, z]))
                        z -= pitch
                if len(st) < 2:
                    return st
                a = np.array(st)
                dd = np.linalg.norm(a[:, None] - a[None], axis=2) + np.eye(len(a)) * 1e9
                if dd.min() >= pitch - 1e-6:
                    return st
                col += 0.01
            return []
        m_max = max(1, int((arc(z_hi) - d) // (pitch * math.sqrt(3) / 2)) + 1)
        best = max((columns(m, ph) for m in range(1, m_max + 1) for ph in (0, 1)), key=len)
        if not best:
            return
        # where the wall narrows (towards the liner) fewer columns fit: fill on the lines of fewer columns, top down,
        # every stone a pitch from the rest
        col = pitch * math.sqrt(3) / 2
        lines = sorted({round((j - (m - 1) / 2) * col, 6) for m in range(1, m_max + 1) for j in range(m)}, key=abs)
        st = [np.asarray(q) for q in best]
        for z in np.arange(top, bot - 1e-9, -0.02):
            for u0 in lines:
                if abs(u0) > arc(z) / 2 - d / 2 + 1e-6:
                    continue
                q = np.array([shift(z - v_mid) + u0, z])
                if min(np.linalg.norm(q - x) for x in st) >= pitch - 1e-6:
                    st.append(q)
        st = np.array(st)
        # shared beads at the centres of the lattice's triangles (Delaunay on the stones, triangles no wider than a
        # stretched lattice's), then the edge stones topped up to `need`
        bd = []
        if len(st) >= 3:
            from scipy.spatial import Delaunay, QhullError
            try:
                tri = Delaunay(st).simplices
            except QhullError:  # one column: collinear
                tri = []
            for t3 in tri:
                q = st[t3]
                e = np.linalg.norm(q - np.roll(q, 1, axis=0), axis=1)
                c = q.mean(0)
                if e.max() <= 1.35 * pitch and (np.linalg.norm(q - c, axis=1) - bd_d / 2 < d / 2).all():
                    bd.append(c)

        def clip(q):
            z = float(np.clip(q[1], z_lo, z_hi))
            c, half = shift(z - v_mid), arc(z) / 2
            return np.array([np.clip(q[0], c - half, c + half), z])
        bd = np.array(bd) if bd else np.zeros((0, 2))
        bd = _top_up(st, bd, need, d, bd_d, clip, a0=0.0)
        per = np.array(S._beads_per_stone(st, list(bd), d - 0.04, bd_d)) if len(bd) else np.zeros(len(st), int)
        st = st[per >= need]
        if not len(st):
            return
        near = np.linalg.norm(bd[:, None] - st[None], axis=2).min(1) - bd_d / 2 < d / 2 if len(bd) else []
        stones.extend(place(u, z - v_mid) for u, z in st)
        beads.extend(place(u, z - v_mid) for (u, z), k in zip(bd, near) if k)

    for t in rep["tiles"]:
        if not t["hollow"]:
            continue
        h, w = t["height"], t["width"]
        rise = min(0.25 * w, 0.3 * h)
        mid = (t["phi0_deg"] + t["phi1_deg"]) / 2
        span = math.radians(t["phi1_deg"] - t["phi0_deg"])

        def crown(u, v, h=h, w=w, rise=rise, mid=mid):
            z, dz = _crown(h, w, rise, v)
            return _ring_frame(R, mid + math.degrees(u / (R + z)), v, z, dz)  # u: arc length at height z

        def crown_shift(v, h=h, w=w, rise=rise):
            z = _crown(h, w, rise, v)[0]
            return lean * z / scale * (R + z)  # build's shear, as arc length at height z
        # the crown field runs out over the side walls to the bead rim, as a1's rows run to the tile's sides (#260):
        # inside the walls only (w − 2·skin) left ~0.9 of bare crown each side of a 3-row cluster. An edge stone's
        # centre may sit over the wall as long as half its through-hole still opens into the cavity.
        reach = min(w / 2 - rim, w / 2 - skin + d / 2 + S.RULES["hole_ratio"] * d / 4)
        lay(span * (R + h) - 2 * rim, 2 * reach, crown, crown_shift)
        if sides:
            z_lo, z_hi = rep["liner"] + rim, h - rise - rim
            for side in (-1.0, 1.0):
                def wall(u, v, mid=mid, side=side, z_lo=z_lo, z_hi=z_hi, w=w):
                    z = (z_lo + z_hi) / 2 + v
                    return _wall_frame(R, mid + math.degrees(u / (R + z)), side * w / 2, z, side)

                def wall_shift(v, z_lo=z_lo, z_hi=z_hi):
                    z = (z_lo + z_hi) / 2 + v
                    return lean * z / scale * (R + z)
                if WALL_FIELD == "rows":
                    lay_rows(z_lo, z_hi, lambda z, span=span: span * (R + z) - 2 * rim, wall, wall_shift)
                else:  # the crown's lattice, sized by the wall's lowest row (#260)
                    lay(span * (R + z_lo) - 2 * rim, z_hi - z_lo, wall, wall_shift)
    return [_sway(f, p.wave) for f in stones], [_sway(f, p.wave) for f in beads]


def melee_floor(karat: str | int = "18k") -> float:
    """The smallest pavé melee this karat may carry: a1's 0.8, or 1.0 in 22k (no micro-pavé below 1.0 mm stones:
    engine_defaults.yaml minimums_mm.pave_bead.note, `karat.pave_rules`)."""
    import karat as K
    S = _seats()
    return next(s for s in S.MELEE_MM if K.pave_rules(_k(karat), s)["micro_pave_allowed"])


def bead_d_for(stone_d: float, karat: str | int = "18k", bead_d: float | None = None) -> float:
    """The pavé bead Ø: the seats.py ratio (0.5 × stone in 0.43–0.65) karat-scaled as recommend scales a bead
    (`karat.scale_part`), never under the karat's bead floor (`karat.pave_rules`: 0.43 in 18k/14k, 0.50 in 21k,
    0.55 in 22k) nor under an explicit `bead_d`."""
    import karat as K
    S = _seats()
    k = _k(karat)
    return max(K.scale_part("pave_bead", S.bead_diameter(stone_d), k), K.pave_rules(k, stone_d)["bead_mm"],
               float(bead_d or 0.0))


def _k(karat) -> int:
    return int(str(karat).rstrip("kK"))


def _top_up(st: np.ndarray, bd: np.ndarray, need: int, d: float, bd_d: float, clip, a0: float = 30.0) -> np.ndarray:
    """Extra beads for the stones holding fewer than `need` (a narrow tile, or 22k's 4 per stone): at the lattice's
    triangle centres round the stone (pitch/√3, every 60° from `a0`: 30° on rows along u, 0° on columns), pulled inside the patch by `clip` (never nearer the
    stone than 0.9 of that, so it stays off the table), never closer to another stone than a lattice bead is, nor
    nearer another bead than the lattice's own beads are (pitch/√3)."""
    S = _seats()
    r = S.pave_pitch(d) / math.sqrt(3)
    bd = [np.asarray(b, float) for b in bd]
    for i, c in enumerate(st):
        for k in range(6):
            held = sum(np.linalg.norm(b - c) - bd_d / 2 < d / 2 for b in bd)
            if held >= need:
                break
            a = math.radians(a0 + 60 * k)
            q = clip(c + r * np.array([math.cos(a), math.sin(a)]))
            dist = np.linalg.norm(st - q, axis=1)
            # held by its own stone's girdle but not over its table (≥ 0.9 of a lattice bead's distance); no closer
            # to any other stone than a lattice bead is
            if not 0.9 * r <= dist[i] < d / 2 + bd_d / 2 or (np.delete(dist, i) < r - 0.02).any():
                continue
            if bd and (np.linalg.norm(np.array(bd) - q, axis=1) < min(bd_d + 0.05, r) - 0.02).any():
                continue
            bd.append(q)
    return np.array(bd) if bd else np.zeros((0, 2))


def size_for_count(p: DomeParams, rep: dict, want: int, hi: float | None = None, sides: bool = True) -> float:
    """The melee Ø that lays the stone count read from the photo on these tiles, as the designer sizes a pavé dome
    (pavedome.json: "count stones: tile length = n_rows × 0.9"): of the calibrated melee steps from the karat's
    floor (`melee_floor`: a1's own 0.8, 1.0 in 22k) up to `hi` (the recommendation, else p.stone_d), the one whose
    layout count as the photo sees it (the crown and one side wall) is nearest `want`; a tie keeps the larger stone.
    The tiles do not depend on the stone, so no rebuild is needed."""
    S = _seats()
    lo = melee_floor(rep.get("karat", "18k"))
    hi = max(float(hi if hi is not None else p.stone_d), lo)
    sizes = [s for s in S.MELEE_MM if lo - 1e-9 <= s <= hi + 1e-9]
    def seen(s):  # a photo shows the crown and one side wall of each tile, never both walls (#260)
        q = replace(p, stone_d=s)
        crown = len(pave_layout(q, rep, sides=False)[0])
        return crown + (len(pave_layout(q, rep, sides=True)[0]) - crown) / 2 if sides else crown
    count = {s: seen(s) for s in sizes}
    return min(sizes, key=lambda s: (abs(count[s] - want), -s))


def pave(metal: m3d.Manifold, p: DomeParams, rep: dict, stone_type: str = "diamond", sides: bool = True,
         bead_d: float | None = None):
    """Cut a seat (cone + through-hole into the tile cavity) per stone and add the domed bead pins
    (seats.py cutters and beads, the melee tessellation; the bead Ø at the karat's floor, `bead_d_for`). The
    girdle top sits at the crown surface, and each bead stands `seats.pave_bead_height` over the seat plane (a1:
    0.31 over the crown on 0.8 melee). Returns (metal, stones [(d, seat-plane frame)], report)."""
    S = _seats()
    d = p.stone_d
    karat = rep.get("karat", "18k")
    if d < melee_floor(karat) - 1e-9:
        raise ValueError(f"{karat}: no micro-pavé below {melee_floor(karat)} mm stones (got {d})")
    bd = bead_d_for(d, karat, bead_d)
    seat_drop = S.girdle_top(d)  # seat plane under the crown surface: the girdle top is flush
    depth = rep["skin"] + 0.3  # the hole goes through the skin into the cavity
    cutter = S._cached("seat_cutter", d, depth, S.RULES["hole_ratio"], 1.0, tess=S.MELEE_TESS)
    bead_h = S.pave_bead_height(d)  # a1's low beads (#260), not the flat-pavé 0.75 pin
    bead = S._cached("bead", bd, bead_h, tess=S.bead_tess(bd))
    seat_frames, bead_frames = pave_layout(p, rep, sides)
    for _ in range(4):
        seats = [S.offset_frame(f, dz=-seat_drop) for f in seat_frames]
        cuts = [S.place(cutter, f) for f in seats]
        pins = [S.place(bead, S.offset_frame(f, dz=-seat_drop)) for f in bead_frames]
        out = metal
        if cuts:
            out = out - m3d.Manifold.batch_boolean(cuts, m3d.OpType.Add)
        if pins:
            out = out + m3d.Manifold.batch_boolean(pins, m3d.OpType.Add)
        # collapse the booleans' µm slivers: an STL's float32 vertices would pinch them into non-manifold edges
        out = out.simplify(L.RULES["simplify_mm"])
        # a pin that just touches a seat or a wall leaves two distinct vertices < 1e-7 apart, which the float32 STL
        # fuses into a non-manifold edge (#260): drop the pins there, and any stone they leave short, and redo
        pinch = _float32_pinches(out)
        if not len(pinch) or not bead_frames:
            break
        bc = np.array([f[:3, 3] for f in bead_frames])
        near = np.linalg.norm(bc[:, None] - pinch[None], axis=2).min(1) < bd / 2 + seat_drop + 0.1
        bead_frames = [f for f, k in zip(bead_frames, near) if not k]
        need = _beads_needed(karat, d)
        held = (S._beads_per_stone([f[:3, 3] for f in seat_frames], [f[:3, 3] for f in bead_frames], d, bd)
                if bead_frames else [0] * len(seat_frames))
        seat_frames = [f for f, n in zip(seat_frames, held) if n >= need]
    per = (S._beads_per_stone([f[:3, 3] for f in seat_frames], [f[:3, 3] for f in bead_frames], d, bd)
           if seat_frames and bead_frames else [])
    prep = {"stones": len(seats), "stone_d": d, "beads": len(pins), "bead_d": round(bd, 3),
            "bead_height": round(bead_h, 3),
            "beads_per_stone_min": min(per) if per else 0, "stone_type": stone_type,
            "volume_mm3": round(out.volume(), 2), "bodies": L.n_solids(out), "sealed_voids": L.n_voids(out)}
    return out, [(d, f) for f in seats], prep


def _beads_needed(karat, d: float) -> int:
    """Beads per stone for the karat (karat.pave_rules: 4 in 22k, else 3)."""
    import karat as K
    return K.pave_rules(_k(karat), d)["beads_per_stone"] or 3


def _float32_pinches(m: m3d.Manifold) -> np.ndarray:
    """Points where two distinct vertices of `m` fall on one float32 vertex (an STL would fuse them)."""
    V = np.asarray(m.to_mesh().vert_properties)[:, :3]
    _, inv, cnt = np.unique(V.astype(np.float32), axis=0, return_inverse=True, return_counts=True)
    return V[np.isin(inv.reshape(-1), np.where(cnt > 1)[0])]


def _seats():
    import seats as S
    return S
