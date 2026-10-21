"""Bar rings rebuilt as clean CAD (launch gate #241, block head.bar: fivestone).

A bar ring carries a straight row of small round stones in a flat bar across the top of a plain band. The job's
seat step cuts only a single centre (a five-stone row was "placed only": no seats, no gems), so the delivered bar
was the Tripo mesh's melted metal with the stones modelled as bumps. A designer builds this ring from primitives
(analysis/pairs/fivestone.md §6), so this module does too: the reading gives the stones, the recommendation gives
their size and the band's section.

Construction (analysis/pairs/fivestone.md, engine/seats.py `bar_head`):
- the band: engine/shank.py make_shank at the exact ordered ID with the recommended section, its top width set to
  the bar's width (fivestone: the band is as wide as the bar, 2.80);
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


def _box(x0, x1, y0, y1, z0, z1) -> m3d.Manifold:
    return m3d.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def build(id_mm: float, stone_d: float, count: int = 5, *, rec=None, karat=18, material: str = "diamond"):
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
    kw = _band_kwargs(rec, W, karat)
    band = S.trimesh_to_manifold(SH.make_shank(id_mm=id_mm, **kw))
    # the band stays under the rail top inside the bar's footprint (the bar is a flat chord below its circle)
    band = band - _box(-L / 2, L / 2, -W, W, top - 1e-3, top + 10.0)
    body = S.apply_settings(band, [bar], max_faces=None)
    bore = m3d.Manifold.cylinder(40.0, r_in, r_in, 512).rotate([90, 0, 0]).translate([0, 20.0, 0])
    body = (body - bore).simplify(SIMPLIFY_MM)
    gems = []
    for f in m["seat_frames"]:
        pos = f[:3, 3] + f[:3, 2] * S.girdle_height(stone_d)
        gems.append(X.Stone("round", (float(stone_d),), tuple(float(v) for v in pos),
                            tuple(float(v) for v in f[:3, 2]), "bar", x_axis=(1.0, 0.0, 0.0), material=material))
    rep = {"region": "bar_ring", "stones": count, "stone_mm": round(stone_d, 3), "id_mm": round(id_mm, 3),
           "bar_mm": [round(L, 3), round(W, 3)], "rail_top_over_bore_mm": round(top - r_in, 3),
           "culet_over_bore_mm": CULET_OVER_BORE, "pitch_mm": round(m["pitch"], 3), "gap_mm": round(m["gap"], 3),
           "pocket_mm": round(m["pocket"], 3), "rail_mm": round(m["rail_w"], 3), "bead_mm": round(m["bead_d"], 3),
           "beads": len(m["bead_frames"]), "band": {k: round(v, 3) if isinstance(v, float) else v
                                                    for k, v in kw.items()},
           "band_floor_mm": _floors(karat)["band"], "volume_mm3": round(body.volume(), 2),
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
    man, gems, rep = build(finger_id, float(e["size"]["width"]), p["count"], rec=rec, karat=karat,
                           material=stone_type)
    m = man.to_mesh()
    out = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3].astype(np.float64),
                          np.asarray(m.tri_verts).astype(np.int64), process=False)
    return out, [BarSetting(gems=gems, meta={"report": rep})], rep
