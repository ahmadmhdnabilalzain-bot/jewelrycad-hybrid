"""Channel-set eternity bands rebuilt as clean CAD (launch gate #244: N1 full eternity, N3 half eternity).

A channel eternity has no centre stone: a row of stones (square step cuts, baguettes or rounds) runs in a
straight channel round the whole band (full) or over the top (half). Tripo models the row as faceted metal
blocks fused to the walls (N1) and may lose the back of the band (N3: an open C), and the job's seats step cuts
only a single centre, so the delivered ring kept the blobs. A designer builds this ring from primitives, so
this module does too. The Tripo mesh gives only the band's proportions; the reading gives the stones.

Construction (knowledge/expert/bench_setting/engine_defaults.yaml `channel.grooved_channel`, BZ-025, BZ-029,
BZ-033…BZ-038):
- a flat band at the exact ordered ID; its width = the channel opening + two walls, its thickness = the stone's
  total depth + a floor;
- the channel opening = 0.93 × the stone across the band, from the wall top down to the girdle; a groove
  0.02 mm over the stone on each side at the girdle holds it under the walls; the table sits flush with the wall
  top;
- under each stone, a pavilion pocket and a light hole through to the finger, so bars stay between the stones
  (the open gallery inside, as on N1's photo);
- 0.15 mm between girdles; a full eternity spreads the stones evenly round the band, so the number placed is the
  one that fits (reported against the number read);
- milgrain along both channel edges when the reading lists the technique (N3).

    plan(spec)                                           → the stone group to channel-set, or None
    build(id_mm, shape, size, count, full, ...)          → (manifold, export.Stone list, report)
    rebuild(mesh, spec, rec, finger_id, karat)           → (trimesh, settings, report)  escalate region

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
import detail_metrics as DM  # noqa: E402

# grooved channel (bench_setting engine_defaults.yaml channel.grooved_channel)
OPEN_RATIO = 0.93       # opening across the band, × the stone (BZ-025, BZ-033/034: 0.90–0.95)
GIRDLE_CLEAR = 0.02     # the girdle groove's clearance per side
STONE_GAP = 0.15        # girdle to girdle along the channel
WALL_MIN = 0.55         # channel wall at the top, stones under 2.5 mm (BZ-029); 0.8 from 2.5 mm (BZ-036)
WALL_LARGE = 0.8
LARGE_STONE = 2.5
FLOOR = 0.15            # metal under the culet's level before the light hole
HOLE_RATIO = 0.55       # light hole, × the girdle outline
HALF_COVER = 0.45       # a half eternity's row: 40–50 % of the band (the trade's "half")
ASPECT_MAX = 2.5        # a baguette's length ≤ 2.5 × its width
FLOOR_MARGIN = 0.05     # over the karat band floor: tessellation and lighten's measure must not read under it
SEGMENTS = 360
# proportions, × the stone's smaller girdle side: (crown, girdle, pavilion)
DEPTHS = {"round": (0.16, 0.03, 0.43), "step": (0.14, 0.02, 0.50)}
STEP_CUTS = {"asscher", "princess", "emerald", "baguette", "square", "carre", "radiant", "tapered_baguette"}
SHAPES = STEP_CUTS | {"round"}
# milgrain on the channel edges (finish.py reads grains of 0.3–1.3 mm as beads)
MILGRAIN_D = 0.4           # DQ-021 (Stuller CAD/CAM): a milgrain bead at least 0.4 mm
MILGRAIN_PITCH = 0.42


class NotChannelBand(ValueError):
    """The design is not a centre-less channel eternity."""


@dataclass
class ChannelSetting:
    """What escalate.step_regions collects: `gems` are export.Stone solids; `stones` stays empty (the round
    seat frames of surface_pave)."""
    kind: str = "channel"
    gems: list = field(default_factory=list)
    stones: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)


def plan(spec) -> dict | None:
    """{'group': i, 'shape', 'count', 'full'} when the reading is a ring whose only stones are one channel-set
    row with no centre (ring.eternity.*, or a channel shank), else None."""
    if spec is None or spec.piece.category != "ring" or not spec.stones:
        return None
    groups = [(i, g) for i, g in enumerate(spec.stones) if int(getattr(g, "count", 0) or 0) > 0]
    if len(groups) != 1:
        return None
    i, g = groups[0]
    if str(getattr(g, "setting", "")).lower() != "channel" or (g.role == "centre" and g.count == 1):
        return None
    shape = str(getattr(g, "shape", "")).lower()
    if shape not in SHAPES:
        return None
    t = getattr(spec.piece, "type", None) or ""
    sh = getattr(getattr(spec, "shank", None), "style", None)
    if not (t.startswith("ring.eternity") or sh == "shank.channel"):
        return None
    full = t.startswith("ring.eternity.full") or getattr(g, "arrangement", None) == "eternity"
    return {"group": i, "shape": shape, "count": int(g.count), "full": bool(full),
            "milgrain": "milgrain" in (getattr(spec, "techniques", None) or [])}


def _floors(karat) -> tuple[float, float]:
    """(channel wall, band thickness) floors at this karat: the bezel wall and the fashion-shank minimums."""
    try:
        import karat as K  # noqa: PLC0415
        k = int(str(karat).rstrip("k"))
        return float(K.part_minimum("bezel_wall", k)), float(K.part_minimum("shank_fashion", k))
    except Exception:  # pragma: no cover - karat tables missing
        return 0.45, 1.0


def eternity_stone(id_mm: float, count: int, shape: str, across: float, along: float, karat=18) -> float:
    """The stone along the channel that closes a full eternity with the number read: the girdle circle divided
    by the count, less the gap (two passes: the girdle radius depends on the band, the band on the stone)."""
    a = along
    for _ in range(3):
        crown, girdle, pav = _depths(shape, across if shape != "round" else a, a)
        t = max(crown + girdle + pav + FLOOR, _floors(karat)[1] + FLOOR_MARGIN)
        r_g = id_mm / 2 + t - crown
        a = 2 * math.pi * r_g / count - STONE_GAP
    return a - 0.01  # under the exact fit, so the band's floor(circle / pitch) places every stone read


def half_eternity_stone(id_mm: float, count: int, shape: str, across: float, karat=18) -> float:
    """The stone along the channel of a half eternity: the row covers HALF_COVER of the girdle circle (a half
    eternity runs over the top 40–50 % of the band, so the count read fixes the length of each stone)."""
    a = across
    for _ in range(3):
        crown, girdle, pav = _depths(shape, across, a)
        t = max(crown + girdle + pav + FLOOR, _floors(karat)[1] + FLOOR_MARGIN)
        r_g = id_mm / 2 + t - crown
        a = HALF_COVER * 2 * math.pi * r_g / count - STONE_GAP
    return min(max(a, across / ASPECT_MAX), across * ASPECT_MAX)


def _depths(shape: str, across: float, along: float) -> tuple[float, float, float]:
    k = DEPTHS["round" if shape == "round" else "step"]
    s = min(across, along)
    return k[0] * s, k[1] * s, k[2] * s


def _ring_y(r_in: float, r_out: float, width: float) -> m3d.Manifold:
    """An annulus round the work frame's Z axis (finger axis), centred on z = 0."""
    out = m3d.Manifold.cylinder(width, r_out, r_out, SEGMENTS).translate([0, 0, -width / 2])
    if r_in <= 0:
        return out
    return out - m3d.Manifold.cylinder(width + 2, r_in, r_in, SEGMENTS).translate([0, 0, -width / 2 - 1])


def _sector(a0: float, a1: float, r: float, height: float) -> m3d.Manifold:
    """The wedge between angles a0 < a1 (from +Y towards +X, work frame), radius r, over z ∈ ±height/2."""
    n = max(4, int(math.degrees(a1 - a0) / 2))
    # counter-clockwise in XY (x = r sin a, y = r cos a turns clockwise with a): from a1 back to a0
    pts = [(0.0, 0.0)] + [(r * math.sin(a), r * math.cos(a)) for a in np.linspace(a1, a0, n)]
    return m3d.Manifold.extrude(m3d.CrossSection([pts]), height).translate([0, 0, -height / 2])


def _frustum(w0: tuple, w1: tuple, h: float) -> m3d.Manifold:
    """A rectangular frustum: w0 = (x, z) at radius 0, w1 at radius −h (along −Y in the local frame)."""
    a = np.array([[sx * w0[0] / 2, 0.0, sz * w0[1] / 2] for sx in (-1, 1) for sz in (-1, 1)])
    b = np.array([[sx * w1[0] / 2, -h, sz * w1[1] / 2] for sx in (-1, 1) for sz in (-1, 1)])
    return m3d.Manifold.hull_points(np.vstack([a, b]))


def _at(man: m3d.Manifold, theta: float, r: float) -> m3d.Manifold:
    """Place a local solid (its 'up' +Y = radial) at angle theta, radius r, round the work frame's Z axis."""
    return man.translate([0, r, 0]).rotate([0, 0, -math.degrees(theta)])


def _to_job(man: m3d.Manifold) -> m3d.Manifold:
    """Work frame (finger axis Z, top +Y) → the job's frame (finger axis Y, head +Z): (x, y, z) → (x, −z, y)."""
    return man.rotate([90, 0, 0])


def _vec_to_job(v) -> tuple:
    x, y, z = (float(c) for c in v)
    return (x, -z, y)


def build(id_mm: float, shape: str, across: float, along: float, count: int, full: bool, *,
          width: float | None = None, thickness: float | None = None, milgrain: bool = False,
          wall: float | None = None, material: str = "diamond", karat=18):
    """The channel band. across/along: the stone's girdle across the band (along the finger) and along the
    channel. Returns (manifold in the job frame, export.Stone list, report)."""
    import export as X  # noqa: PLC0415
    if count < 1 or across <= 0 or along <= 0:
        raise NotChannelBand("a channel needs at least one stone of a positive size")
    crown, girdle, pav = _depths(shape, across, along)
    wall_floor, band_floor = _floors(karat)
    wall = wall if wall is not None else max(wall_floor, WALL_LARGE if max(across, along) >= LARGE_STONE
                                             else WALL_MIN)
    opening = OPEN_RATIO * across
    w_min = opening + 2 * wall
    t_min = max(crown + girdle + pav + FLOOR, band_floor + FLOOR_MARGIN)
    W = max(w_min, width or 0.0)
    T = max(t_min, thickness or 0.0)
    r_i = id_mm / 2
    r_o = r_i + T
    r_g = r_o - crown                    # girdle top: the table flush with the wall top
    pitch = along + STONE_GAP
    if full:
        n_fit = int(2 * math.pi * r_g // pitch)
        n = max(1, n_fit)
        step = 2 * math.pi / n
        thetas = [k * step for k in range(n)]
    else:
        n = count
        step = pitch / r_g
        if n * step > 1.6 * math.pi:     # more than ~290°: it is a full eternity
            raise NotChannelBand(f"{n} stones of {along:.2f} mm do not fit a half eternity at ID {id_mm:.2f}")
        thetas = [(k - (n - 1) / 2) * step for k in range(n)]
    band = _ring_y(r_i, r_o, W)
    # the opening (wall top → girdle) and the girdle groove, over the arc the stones span
    slot = _ring_y(r_g - girdle, r_o + 1.0, opening)
    groove = _ring_y(r_g - girdle - 0.02, r_g + 0.02, across + 2 * GIRDLE_CLEAR)
    cut = slot + groove
    if not full:
        half = (n * step) / 2 - (STONE_GAP / 2) / r_g
        cut = cut ^ _sector(-half, half, r_o + 2.0, W + 2.0)
    band = band - cut
    # per stone: the pavilion pocket and a light hole through to the finger
    pockets = []
    culet = (max(0.2, 0.25 * along), max(0.2, 0.25 * across))
    hole = (HOLE_RATIO * along, HOLE_RATIO * across)
    for th in thetas:
        pocket = _frustum((along + 0.02, across + 0.02), culet, pav + 0.02).translate([0, -girdle, 0])
        light = m3d.Manifold.cube([hole[0], T + 2.0, hole[1]]).translate([-hole[0] / 2, -(T + 2.0), -hole[1] / 2])
        pockets.append(_at(pocket + light.translate([0, -girdle - pav * 0.5, 0]), th, r_g))
    band = band - m3d.Manifold.batch_boolean(pockets, m3d.OpType.Add)
    beads = 0
    if milgrain:
        grains, zs = [], (opening / 2 + MILGRAIN_D * 0.6, -(opening / 2 + MILGRAIN_D * 0.6))
        if full:
            a0, a1 = 0.0, 2 * math.pi
        else:
            a0, a1 = thetas[0] - step / 2, thetas[-1] + step / 2
        k = max(2, int((a1 - a0) * r_o / MILGRAIN_PITCH))
        sph = m3d.Manifold.sphere(MILGRAIN_D / 2, DM.segments(MILGRAIN_D / 2, multiple=4))  # was 12: 30° facets
        for a in np.linspace(a0, a1, k, endpoint=not full):
            for z in zs:
                grains.append(sph.translate([r_o * math.sin(a), r_o * math.cos(a), z]))
        beads = len(grains)
        band = band + m3d.Manifold.batch_boolean(grains, m3d.OpType.Add)
    gems = []
    gshape = "round" if shape == "round" else ("baguette" if across > along * 1.25 or along > across * 1.25
                                                 else ("asscher" if shape in ("asscher", "carre", "square")
                                                       else shape))
    for th in thetas:
        radial = np.array([math.sin(th), math.cos(th), 0.0])
        pos = radial * (r_g - girdle / 2)
        tangent = np.array([math.cos(th), -math.sin(th), 0.0])
        # export.Stone: size (L, W) with x_axis along L, the stone's longer side
        size = (across,) if shape == "round" else (max(across, along), min(across, along))
        x_axis = (0.0, 0.0, 1.0) if across >= along else tangent
        gems.append(X.Stone(gshape, size, _vec_to_job(pos), _vec_to_job(radial), "channel",
                            x_axis=_vec_to_job(x_axis), material=material))
    out = _to_job(band)
    rep = {"region": "channel_band", "full": full, "shape": shape, "stone_mm": [round(across, 3), round(along, 3)],
           "stones_read": count, "stones": len(thetas), "width_mm": round(W, 3), "thickness_mm": round(T, 3),
           "width_min_mm": round(w_min, 3), "thickness_min_mm": round(t_min, 3), "opening_mm": round(opening, 3),
           "wall_mm": round((W - opening) / 2, 3), "girdle_gap_mm": round(step * r_g - along, 3),
           "arc_deg": 360.0 if full else round(math.degrees(n * step), 1), "milgrain_beads": beads,
           "id_mm": round(id_mm, 3), "volume_mm3": round(out.volume(), 2), "solid": out.status() == m3d.Error.NoError}
    return out, gems, rep


def _measure(mesh, r_i: float) -> tuple[float | None, float | None]:
    """The Tripo band's width (along the finger) and thickness at its plainest point, in the job frame."""
    try:
        v = np.asarray(mesh.vertices)
    except AttributeError:
        return None, None
    if len(v) < 10:
        return None, None
    width = float(np.percentile(v[:, 1], 99.5) - np.percentile(v[:, 1], 0.5))
    rad = np.hypot(v[:, 0], v[:, 2])
    below = v[:, 2] < -0.5 * r_i   # the bottom of the band: no stones on a half eternity
    t = float(np.percentile(rad[below], 99) - r_i) if below.sum() > 20 else None
    return width, t


def rebuild(mesh, spec, rec, finger_id: float, karat=18, stone_type: str = "diamond"):
    """escalate region: the whole ring rebuilt as a clean channel band at the ordered ID. Returns (trimesh,
    [ChannelSetting], report)."""
    p = plan(spec)
    if p is None:
        raise NotChannelBand("the design is not a centre-less channel eternity")
    if finger_id is None:
        raise NotChannelBand("no ordered finger ID")
    e = rec.stones[p["group"]] if rec is not None and len(rec.stones) > p["group"] else None
    if e is None:
        raise NotChannelBand("no recommended stone size")
    w, L = float(e["size"]["width"]), float(e["size"].get("length") or e["size"]["width"])
    if p["shape"] == "round":
        across = along = w
    elif p["shape"] in ("baguette", "tapered_baguette", "emerald"):
        across, along = max(w, L), min(w, L)   # baguettes lie across the band
    else:
        across, along = L, w
    sized = None
    if p["full"]:
        fit = eternity_stone(finger_id, p["count"], p["shape"], across, along, karat)
        if 0.8 <= fit < along:   # the count read closes the band with smaller stones (N1: 34 read)
            sized = round(fit, 2)
            along = sized
            across = sized if p["shape"] not in ("baguette", "tapered_baguette", "emerald") else across
    width, t = _measure(mesh, finger_id / 2)
    if not p["full"] and width is not None:
        # a designer sizes the row to the band: the opening is the band less two walls (N3: 5.0 x 2.5 recommended
        # in a 2.6 mm band); the stone keeps its read proportions
        wall = max(_floors(karat)[0], WALL_MIN)
        fit = (width - 2 * wall) / OPEN_RATIO
        if 0.8 <= fit < across:
            across, sized = fit, round(fit, 2)
    if not p["full"] and p["shape"] != "round":
        # the row's length is the count read over a half band (N3: 11 baguettes along the front, about 160°)
        along = round(half_eternity_stone(finger_id, p["count"], p["shape"], across, karat), 3)
    # the AI's proportions, clamped: never under the construction minimums, never a slab over twice them
    man, gems, rep = build(finger_id, p["shape"], across, along, p["count"], p["full"], milgrain=p["milgrain"],
                           material=stone_type, karat=karat)
    if width is not None or t is not None:
        man, gems, rep = build(finger_id, p["shape"], across, along, p["count"], p["full"],
                               width=min(width or 0.0, 2 * rep["width_min_mm"]),
                               thickness=min(t or 0.0, 1.5 * rep["thickness_min_mm"]),
                               milgrain=p["milgrain"], material=stone_type, karat=karat)
    rep["stone_fitted_mm"] = sized  # from the count read (full) or the band width (half), when smaller
    rep["tripo_width_mm"] = None if width is None else round(width, 3)
    rep["tripo_thickness_mm"] = None if t is None else round(t, 3)
    out = trimesh.Trimesh(*_mesh_arrays(man), process=False)
    return out, [ChannelSetting(gems=gems, meta={"report": rep})], rep


def _mesh_arrays(man: m3d.Manifold):
    m = man.to_mesh()
    return np.asarray(m.vert_properties)[:, :3].astype(np.float64), np.asarray(m.tri_verts).astype(np.int64)
