"""Bar rings rebuilt as clean CAD (launch gate #241, block head.bar: fivestone).

A bar ring carries a straight row of small round stones in a flat bar across the top of a plain band. The job's
seat step cuts only a single centre (a five-stone row was "placed only": no seats, no gems), so the delivered bar
was the Tripo mesh's melted metal with the stones modelled as bumps. A designer builds this ring from primitives
(analysis/pairs/fivestone.md §6), so this module does too: the reading gives the stones, the recommendation gives
their size and the band's section.

Construction (analysis/pairs/fivestone.md, engine/seats.py `bar_head`):
- the band: engine/shank.py make_shank at the exact ordered ID with the recommended section, its top width set to
  the bar's width (fivestone: the band is as wide as the bar, 2.80), its profile the reading's (D, knife, court);
- the stones: the reading's count; the recommended size, stepped down the calibrated melee sizes until the bar is
  no longer than the Tripo bar at the exact ID (the photo shows the bar's length; the stone size is an estimate);
- the bar: seats.bar_head, a straight box (a flat chord, not curved) n × pitch + 1.2 long, its pocket stone + 0.1
  wide between two rails, blind seats over 1.2 of metal, a pair of domed beads at every gap and both ends. Its
  culets sit CULET_OVER_BORE above the finger (fivestone: the seat bottom at r_in + 1.23), so the rail top lands
  at r_in + ≈1.85 (fivestone 1.83): the bar top lies below the band's outer circle, as on the designer file;
- the band never stands over the rail top inside the bar's footprint, and nothing enters the bore.

    plan(spec)                                       → {'group', 'count'} or None
    build(id_mm, stone_d, count, ...)                → (manifold in the job frame, export.Stone list, report)
    rebuild(mesh, spec, rec, finger_id, karat, st)   → (trimesh, [BarSetting], report)   escalate region

Frame: the job's canonical frame (bore centre at the origin, finger axis Y, head +Z); the bar runs along X, round
the ring. Units: mm.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import manifold3d as m3d
import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))

CULET_OVER_BORE = 1.23   # the blind seats' bottom above the finger (fivestone.md §3: r 9.9 on ID 17.35)
COUNT_RANGE = (2, 9)     # a bar row: two to nine stones (three-, five- and seven-stone bars)
STONE_MAX = 3.0          # bead-set bar stones are small (seats ROW bar rules are calibrated on melee)
# the band when no recommendation is given: fivestone's D shank (§3: 2.80 W, 1.70 T bottom, 1.80 at the sides)
BAND = {"profile_family": "classic", "width_bottom": 2.8, "thickness_bottom": 1.7, "thickness_top": 1.8,
        "edge_round": 0.6}
LENGTH_TOL = 0.0         # the bar never runs past the Tripo bar (whose rounded ends already read it long: 11.8 vs 10.7)
STONE_MIN = 1.0
# the band's section from the reading's profile (engine/shank.py SECTIONS; taxonomy profile.*)
SECTION_OF = {"profile.d_shape": "d", "profile.knife_edge": "knife", "profile.court": "comfort"}
D_SIDE = 0.6             # the D's side height × T: fivestone's dome (1.04 of 1.69 at the very edge, #241)
INSIDE_DOME = 0.07       # fivestone's inside dome at the edges (§3): an exact cylinder bore reflects one flat grey,
                         # the dome gives the inside the designer render's crisp reflection lines
# the concave waist outside each bar end (fivestone.md §3/§6 step 3), measured on the designer STL on the outer
# ridge: (degrees past the bar end, T). The bar end sits 31.6 deg from the top there (10.7 bar, base 8.70 over the
# centre); the waist bottoms at 0.84 13 deg further round, and the band is back to its side T at 90 deg. The
# varying curvature is what throws the long crisp highlights of the designer render (#241: hero sharpness 0.160
# on the designer STL, 0.106 on a constant-T band).
WAIST = ((1.4, 1.52), (4.4, 1.12), (8.4, 0.89), (13.4, 0.84), (18.4, 0.90), (23.4, 0.99), (28.4, 1.10),
         (38.4, 1.39))
# the bar's top edges, rounded as on the designer STL (#241): its rails fall 0.25 at 1.2 and 0.55 at the edge of
# the 2.8 bar (a quarter ellipse from the pocket wall out, its D carried over the bar), and the bar's end corners
# are rounded over the 0.6 end wall. A square-edged slab mirrors the studio as large flat planes (white-gold hero
# highlight share 0.03-0.05 against the designer's 0.19).
RAIL_DROP = 0.55
END_ROUND = 0.55
INSIDE_ROUND = 0.25      # fivestone's inside edges rounded (the inside rises 0.25 at the edge, 0.09 at 0.2 in, #241):
                         # the bright crisp line along each bore edge in the designer render
FLOOR_MARGIN = 0.05
SIMPLIFY_MM = 0.001      # as engine/bypass.py
# band shapes that are construction under a bar (job.REBUILD_SHANKS without the stone-set bands)
BANDS = {"shank.plain", "shank.tapered", "shank.reverse_tapered", "shank.euro", "shank.knife_edge"}


class NotBarRing(ValueError):
    """The design is not a plain band with a bar of bead-set round stones across the top."""


@dataclass
class BarSetting:
    """What escalate.step_regions collects: `gems` are export.Stone solids; `stones` stays empty (the round seat
    frames of surface_pave)."""
    kind: str = "bar"
    gems: list = field(default_factory=list)
    stones: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)


def plan(spec) -> dict | None:
    """{'group': i, 'count': n} when the reading is a ring whose head is a bar (head.bar, or a row read with
    setting bar / detail 'head.bar') holding its only stones, one row of 2–9 rounds, on a plain closed band with
    no openwork, else None."""
    if spec is None or spec.piece.category != "ring" or not spec.stones:
        return None
    head = getattr(getattr(spec, "head", None), "style", None)
    groups = [(i, g) for i, g in enumerate(spec.stones) if int(getattr(g, "count", 0) or 0) > 0]
    if len(groups) != 1:
        return None
    i, g = groups[0]
    detail = str(getattr(g, "setting_detail", "") or "")
    if not (head == "head.bar" or str(getattr(g, "setting", "")) == "bar" or "head.bar" in detail):
        return None
    if str(getattr(g, "shape", "")).lower() != "round" or getattr(g, "arrangement", "row") not in ("row", None):
        return None
    if not COUNT_RANGE[0] <= int(g.count) <= COUNT_RANGE[1]:
        return None
    sh = getattr(spec, "shank", None)
    if sh is None or sh.style not in BANDS or sh.open or getattr(spec, "openwork", False):
        return None
    return {"group": i, "count": int(g.count)}


def _floors(karat) -> dict:
    """The karat floor the band is built over (engine/karat.py shank_classic)."""
    try:
        import karat as K  # noqa: PLC0415
        return {"band": float(K.part_minimum("shank_classic", int(str(karat).rstrip("k"))))}
    except Exception:  # pragma: no cover - karat tables missing
        return {"band": 1.7}


def _band_kwargs(rec, bar_w: float, karat) -> dict:
    """make_shank arguments: the recommended section (else fivestone's), its top as wide as the bar, never under
    the karat's classic-shank floor."""
    kw = dict(BAND)
    try:
        r = rec.shank_kwargs() if rec is not None and hasattr(rec, "shank_kwargs") else {}
    except Exception:  # pragma: no cover - a partial recommendation
        r = {}
    kw.update({k: v for k, v in r.items() if k in ("profile_family", "width_bottom", "thickness_bottom",
                                                    "thickness_top", "edge_round")})
    floor = _floors(karat)["band"] + FLOOR_MARGIN
    kw["thickness_bottom"] = max(float(kw["thickness_bottom"]), floor)
    kw["thickness_top"] = max(float(kw["thickness_top"]), floor)
    kw["width_top"] = round(bar_w, 3)
    kw["width_bottom"] = min(float(kw["width_bottom"]), bar_w)  # a bar band never flares under the finger
    kw["edge_round"] = min(float(kw["edge_round"]), 0.45 * min(kw["width_bottom"], kw["thickness_bottom"]))
    return kw


def _waist_scale(karat) -> float:
    """The waist's gauge × the karat's flat-part multiplier (engine/karat.py shank_fashion: 1.0 at 14k/18k, 1.25
    at 21k, 1.40 at 22k): the designer's 0.84 is the floor at 18k, softer golds keep the same stiffness."""
    try:
        import karat as K  # noqa: PLC0415
        return float(K.part_minimum("shank_fashion", int(str(karat).rstrip("k")))) / 1.0
    except Exception:  # pragma: no cover - karat tables missing
        return 1.0


def waist_knots(a_end: float, tb: float, tt: float, over_top: float, karat=18) -> list:
    """make_shank t_knots (deg from the bottom, T) for a band with the waist outside the bar ends at `a_end` deg
    from the top: the side T from the bottom up to 90 deg, the waist past the bar end, and the band up to the rail
    top (`over_top` over the finger) under the bar's ends, where it meets the shoulders."""
    k = _waist_scale(karat)
    d = tt - tb
    knots = [(-30.0, tb + 0.25 * d), (0.0, tb), (30.0, tb + 0.25 * d), (60.0, tb + 0.75 * d), (90.0, tt)]
    for off, t in reversed(WAIST):
        a = 180.0 - a_end - off
        if a > 90.0 + 1.0:
            knots.append((a, min(tt, t * k)))
    knots += [(180.0 - max(0.0, a_end - 3.0), over_top), (180.0, over_top)]
    return knots


def _round_bar(body, bar, L: float, W: float, top: float):
    """The bar's long top edges rounded as a quarter ellipse from the pocket wall (RAIL_DROP deep at the edge) and
    its end corners over END_ROUND, the beads put back whole."""
    m = bar.meta
    y0 = m["pocket"] / 2
    a, h = W / 2 - y0, RAIL_DROP
    big = L + 4.0
    for s in (1, -1):
        corner = _box(-big / 2, big / 2, y0 if s > 0 else -W, W if s > 0 else -y0, top - h, top + 2.0)
        ell = (m3d.Manifold.cylinder(big, 1.0, 1.0, 96, True).rotate([0, 90, 0]).scale([1.0, a, h])
               .translate([0.0, s * y0, top - h]))
        body = body - (corner - ell)
    r = END_ROUND
    x0 = L / 2 - r
    for s in (1, -1):
        corner = _box(x0 if s > 0 else -L / 2 - 2.0, L / 2 + 2.0 if s > 0 else -x0, -W, W, top - r, top + 2.0)
        cyl = m3d.Manifold.cylinder(2 * W, r, r, 96, True).rotate([90, 0, 0]).translate([s * x0, 0.0, top - r])
        body = body - (corner - cyl)
    return body + bar.retainers[0]


def bar_length(stone_d: float, count: int) -> float:
    """seats.bar_head's bar length for this row: n × (stone + gap) + the end allowance."""
    import seats as S  # noqa: PLC0415
    return count * (stone_d + S.bar_gap(stone_d)) + S.ROW["bar_end_add"]


def measure_bar(mesh, r_in: float, rise: float = 1.0) -> float | None:
    """The Tripo bar's length round the ring: the metal more than `rise` over the finger near the top. A plain
    band of T ≤ 1.9 rises that high only within ±4.3 mm of the top, the bar runs flat to its ends (fivestone ±5.4),
    so the spread of that metal along X reads the bar."""
    try:
        v = np.asarray(mesh.vertices)
    except AttributeError:
        return None
    top = v[(v[:, 2] > r_in + rise) & (np.abs(v[:, 1]) < r_in)]
    if len(top) < 20:
        return None
    return float(np.percentile(top[:, 0], 99.5) - np.percentile(top[:, 0], 0.5))


def fit_stone(stone_d: float, count: int, length: float | None) -> float:
    """The recommended stone, or the largest calibrated melee under it whose bar fits the photo's bar length (the
    Tripo bar at the exact ID): the stone count and the bar's length are what the photo shows, the stone size is
    an estimate (fivestone: read 0.12 × ID = 2.1 mm, a 14.2 mm bar; the designer's 1.5 mm makes 10.7)."""
    import seats as S  # noqa: PLC0415
    if length is None or bar_length(stone_d, count) <= length * (1 + LENGTH_TOL):
        return stone_d
    for d in sorted((m for m in S.MELEE_MM if STONE_MIN <= m < stone_d), reverse=True):
        if bar_length(d, count) <= length * (1 + LENGTH_TOL):
            return d
    return max(STONE_MIN, min(stone_d, min(S.MELEE_MM)))


def _box(x0, x1, y0, y1, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def build(id_mm: float, stone_d: float, count: int = 5, *, rec=None, karat=18, material: str = "diamond",
          section: str = "flat", waist: bool = True):
    """The bar ring. Returns (manifold in the job frame, export.Stone list, report)."""
    import export as X  # noqa: PLC0415
    import seats as S  # noqa: PLC0415
    import shank as SH  # noqa: PLC0415
    if stone_d <= 0 or stone_d > STONE_MAX or not COUNT_RANGE[0] <= count <= COUNT_RANGE[1]:
        raise NotBarRing(f"a bar carries {COUNT_RANGE[0]}–{COUNT_RANGE[1]} rounds of at most {STONE_MAX} mm")
    r_in = id_mm / 2
    floor = S.ROW["bar_floor"]
    base_z = r_in + CULET_OVER_BORE - floor
    bar = S.bar_head(stone_d, count, S.frame_at([0.0, 0.0, base_z], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]),
                     stone_type=material)
    m = bar.meta
    L, W, top = m["bar_l"], m["bar_w"], base_z + m["bar_h"]
    if L > 0.95 * id_mm:
        raise NotBarRing(f"a bar {L:.1f} long is wider than the finger ({id_mm:.1f}): not a bar across the top")
    kw = _band_kwargs(rec, W, karat)
    a_end = float(np.degrees(np.arctan2(L / 2, base_z)))
    knots = waist_knots(a_end, kw["thickness_bottom"], kw["thickness_top"], top - r_in, karat) if waist else None
    band = S.trimesh_to_manifold(SH.make_shank(id_mm=id_mm, section=section,
                                               d_side=D_SIDE if section == "d" else None,
                                               inside_dome=INSIDE_DOME if section == "d" else None,
                                               inside_round=INSIDE_ROUND if section == "d" and waist else None,
                                               t_knots=knots, **kw))
    # the band stays under the rail top inside the bar's footprint (the bar is a flat chord below its circle)
    band = band - _box(-L / 2, L / 2, -W, W, top - 1e-3, top + 10.0)
    # the shoulders: metal from the band up to the bar's underside over the bar's whole footprint, so its ends
    # drop into the band (fivestone.md §6 step 3) and never overhang it as a T (the bore is cut below)
    band = band + _box(-L / 2, L / 2, -W / 2, W / 2, 0.0, base_z + 0.05)
    body = S.apply_settings(band, [bar], max_faces=None)
    if waist:
        body = _round_bar(body, bar, L, W, top)
    bore = m3d.Manifold.cylinder(40.0, r_in, r_in, 512).rotate([90, 0, 0]).translate([0, 20.0, 0])
    body = (body - bore).simplify(SIMPLIFY_MM)
    gems = []
    for f in m["seat_frames"]:
        pos = f[:3, 3] + f[:3, 2] * S.girdle_level("round", stone_d)
        gems.append(X.Stone("round", (float(stone_d),), tuple(float(v) for v in pos),
                            tuple(float(v) for v in f[:3, 2]), "bar", x_axis=(1.0, 0.0, 0.0), material=material))
    rep = {"region": "bar_ring", "stones": count, "stone_mm": round(stone_d, 3), "id_mm": round(id_mm, 3),
           "bar_mm": [round(L, 3), round(W, 3)], "rail_top_over_bore_mm": round(top - r_in, 3),
           "culet_over_bore_mm": CULET_OVER_BORE, "pitch_mm": round(m["pitch"], 3), "gap_mm": round(m["gap"], 3),
           "pocket_mm": round(m["pocket"], 3), "rail_mm": round(m["rail_w"], 3), "bead_mm": round(m["bead_d"], 3),
           "beads": len(m["bead_frames"]), "band": {k: round(v, 3) if isinstance(v, float) else v
                                                    for k, v in kw.items()} | {"section": section},
           "band_floor_mm": _floors(karat)["band"], "bar_end_deg": round(a_end, 2),
           "waist_mm": None if knots is None else round(min(t for _, t in knots), 3), "volume_mm3": round(body.volume(), 2),
           "solid": body.status() == m3d.Error.NoError, "bodies": len(body.decompose())}
    return body, gems, rep


def rebuild(mesh, spec, rec, finger_id: float, karat=18, stone_type: str = "diamond"):
    """escalate region: the whole ring rebuilt as a clean bar ring at the ordered ID. Returns (trimesh,
    [BarSetting], report)."""
    p = plan(spec)
    if p is None:
        raise NotBarRing("the design is not a plain band with a bar of bead-set round stones")
    if finger_id is None:
        raise NotBarRing("no ordered finger ID")
    e = rec.stones[p["group"]] if rec is not None and len(rec.stones) > p["group"] else None
    if e is None:
        raise NotBarRing("no recommended stone size")
    d_rec = float(e["size"]["width"])
    length = measure_bar(mesh, finger_id / 2)
    d = fit_stone(d_rec, p["count"], length)
    section = SECTION_OF.get(getattr(spec.shank, "profile", None), "flat")
    man, gems, rep = build(finger_id, d, p["count"], rec=rec, karat=karat, material=stone_type, section=section)
    rep.update(stone_recommended_mm=round(d_rec, 3), tripo_bar_mm=None if length is None else round(length, 3))
    m = man.to_mesh()
    out = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3].astype(np.float64),
                          np.asarray(m.tri_verts).astype(np.int64), process=False)
    return out, [BarSetting(gems=gems, meta={"report": rep})], rep
