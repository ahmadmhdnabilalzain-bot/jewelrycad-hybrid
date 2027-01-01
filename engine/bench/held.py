"""Is there gold over a set stone's edge for the setter to push down on it? Read on the metal as written, round each
stone set in a wall (bezel, collet, tray, tube, flush) every STEP_DEG degrees.

    rows = held.lips(metal, stones)     # one row per such stone; claw, bead, channel and tension stones have none
    failing, remarks = held.problems(metal, stones)

The stone's edge is where it has drawn in DRAWN_MM from its girdle outline: the top of an upright side, a girdle, or
the foot of a dome. The lip is the metal standing over that edge within REACH_MM of the outline. A direction is held
when the lip stands need_mm(stone) over the edge and is as thick as the wall table's lip, or when metal is already closed
over the stone there.

Refused (OURS, no source; the lead's): a bare stretch over BARE_REFUSE_DEG, or less than HELD_MIN of the way round held.
Every bare stretch over BARE_SAID_DEG is a remark with the stone, the clock place and the height missing. A design whose
photo shows an open bezel (half bezel, bar) says so on the stone, extra['open_bezel'], and is judged by its two ends:
its two longest held stretches stand opposite and hold more than half the round between them.

need_mm: a faceted stone, the lip our own collet is built with (seats.collet_lip: BZ-001, half the crown, never under
0.15, from the girdle's lower edge) less the girdle; a flat back, 0.15 over its upright side. LIP_MM, the lip's
thickness at that height, is OURS, no source: the thinnest lip on a signed piece (rg173, 0.12). The wall table's lip
(0.25 to 0.4) is what we draw, and our own bezels read 0.22 there, so it is no floor.
"""
from __future__ import annotations

import manifold3d
import numpy as np
import trimesh

import export
import rays
import seat_rules
import seats
from cad import quality

STEP_DEG = 4
DRAWN_MM = 0.005
ROUNDING_MM = 0.005
BARE_REFUSE_DEG = 90     # one stretch; ours
HELD_MIN = 0.60          # in all; ours: held in four short bits is loose too
BARE_SAID_DEG = 30       # ours
ENDS_APART_DEG = 135     # the middles of an open bezel's two ends; ours
REACH_MM = 0.15          # metal that starts further off the outline cannot be pushed onto the stone
FAR_MM = 1.0             # no lip is followed further than this past the outline
GRAIN_MM = 0.02
LIP_MM = 0.12
BACK_MM, BACK_SLOPE = 0.06, 2.0    # a lip turned in over a flat back starts this close to it (quality.STONE contact_mm) and may rise this steeply (ours)
NEAR_MM = 1.0             # gold this far outside a stone's outline is that stone's (ours)
GOLD_TOL_MM3 = 0.01       # set and cast closer than this round a stone are the same metal (ours)
SHEET_STONES = 6          # entries on the sheet's one line; the rest are counted (ours: the sheet is one page)
CLAWS = ("prong", "claw", "pave", "bead", "channel", "tension")


def walled(stone) -> bool:
    """Set by pushing a wall over it: every setting that is no claw, bead or two-sided one, and a flat back not clawed."""
    setting = str(stone.setting or "")
    return not any(c in setting for c in CLAWS) and (quality.wall_setting(setting) or stone.shape == "cabochon"
                                                     or any(w in setting for w in ("tube", "tray", "collet")))


def need_mm(stone) -> float:
    """How high over the stone's edge the lip has to stand."""
    if stone.shape == "cabochon":
        return seat_rules.bezel_lip_height(0.0)
    width = min(stone.dims)
    return seats.collet_lip(width) - export.CUTS.get(stone.shape, export.CUTS["round"])[2] * width


def _round_it(stone) -> tuple[np.ndarray, np.ndarray]:
    """The girdle outline every STEP_DEG degrees, in the stone's own x, y: the points and the outward normals."""
    ring = (export.girdle_outline(stone, 720) if stone.shape == "cabochon"
            else export._outline(stone.shape, *stone.dims, 720))
    ring = np.vstack([ring, ring[:1]])
    a, b = ring[:-1], ring[1:]
    points, normals = [], []
    for t in np.radians(np.arange(0, 360, STEP_DEG)):
        u = np.array([np.cos(t), np.sin(t)])
        edge = b - a
        den = u[0] * edge[:, 1] - u[1] * edge[:, 0]
        ok = np.abs(den) > 1e-12
        far = np.where(ok, (a[:, 0] * edge[:, 1] - a[:, 1] * edge[:, 0]) / np.where(ok, den, 1), -1)
        along = np.where(ok, (a[:, 0] * u[1] - a[:, 1] * u[0]) / np.where(ok, den, 1), -1)
        hit = (far > 0) & (along >= -1e-9) & (along <= 1 + 1e-9)
        k = np.flatnonzero(hit)[np.argmax(far[hit])]
        n = np.array([edge[k, 1], -edge[k, 0]]) / np.linalg.norm(edge[k])
        points.append(u * far[k])
        normals.append(n if n @ u > 0 else -n)
    return np.array(points), np.array(normals)


def _widest(free: np.ndarray) -> int:
    """The widest run of True round the circle, in degrees."""
    if free.all():
        return 360
    turned = np.roll(free, -int(np.flatnonzero(~free)[0]))
    run = best = 0
    for f in turned:
        run = run + 1 if f else 0
        best = max(best, run)
    return best * STEP_DEG


def _round_stones(metal: trimesh.Trimesh, stones):
    """For each walled stone: (its place in the list, the stone, its outline's points, the offsets from the outline, the
    height of its edge, how high its crown stands over that edge, and the metal's height over the edge at each point and
    offset)."""
    offsets = np.round(np.arange(-0.3, FAR_MM + GRAIN_MM / 2, GRAIN_MM), 3)
    for k, placed in enumerate(stones):
        stone = quality._export_stone(placed)
        if not walled(stone):
            continue
        x, y, axis = export._frame(stone)
        pos = np.asarray(stone.position, float)
        points, normals = _round_it(stone)
        world = lambda p: pos + p[..., :1] * x + p[..., 1:2] * y
        inner = world(points - DRAWN_MM * normals)
        body = export.gem_mesh(stone, 720)
        crown = float(((np.asarray(body.vertices) - pos) @ axis).max())
        top = crown + 3.0
        down = np.tile(-axis, (len(inner), 1))
        edge = top - rays.first_hit(body, inner + top * axis, down)[0]

        samples = world(points[:, None, :] + offsets[None, :, None] * normals[:, None, :]) + top * axis
        dist = rays.first_hit(metal, samples.reshape(-1, 3), np.tile(-axis, (samples[..., 0].size, 1)))[0]
        over = (top - dist).reshape(len(points), len(offsets)) - edge[:, None]     # metal's height over the edge
        over[~np.isfinite(over)] = -np.inf
        yield k, stone, points, offsets, edge, crown - float(np.median(edge)), over


def rims(metal: trimesh.Trimesh, stones) -> dict[int, tuple[float, float, float]]:
    """Each walled stone's own rim on this metal, by its place in the list: (how far its inner face stands outside the
    outline, the height of its top in the stone's frame, its thickness), the middles round it. A stone with no wall round
    half of it has none."""
    out = {}
    for k, _, _, offsets, edge, _, over in _round_stones(metal, stones):
        on = over > 0.05
        some = on.any(1)
        if some.mean() < 0.5:
            continue
        inner, height, thick = [], [], []
        for row, i in zip(over[some], np.argmax(on[some], axis=1)):
            end = i
            while end < len(offsets) and row[end] > 0.05:
                end += 1
            inner.append(offsets[i])
            height.append(row[i:end].max())
            thick.append((end - i) * GRAIN_MM)
        out[k] = float(np.median(inner)), float(np.median(edge) + np.median(height)), float(np.median(thick)), float(np.median(edge))
    return out


def lips(metal: trimesh.Trimesh, stones) -> list[dict]:
    out = []
    for k, stone, points, offsets, edge, _, over in _round_stones(metal, stones):
        pos = np.asarray(stone.position, float)
        need = need_mm(stone) - ROUNDING_MM
        high, thick, closed = np.zeros(len(points)), np.zeros(len(points)), np.zeros(len(points), bool)
        for i, row in enumerate(over):
            closed[i] = bool((row[offsets < -quality.STONE["contact_mm"]] > 0.0).any())
            near = np.flatnonzero((offsets >= -quality.STONE["contact_mm"]) & (offsets <= REACH_MM) & (row > GRAIN_MM))
            if not len(near):
                continue
            end = near[0]
            while end + 1 < len(row) and row[end + 1] > GRAIN_MM:
                end += 1
            lip = row[near[0]:end + 1]
            high[i] = max(0.0, float(lip[:int(round(0.6 / GRAIN_MM))].max()))
            stands = lip >= need
            if stands.any():
                first = int(np.argmax(stands))
                length = int(np.argmin(np.append(stands[first:], False)))
                thick[i] = length * GRAIN_MM

        tall = closed | (high >= need)
        holds = closed | (tall & (thick >= LIP_MM - ROUNDING_MM))
        out.append({"stone": k, "shape": stone.shape, "setting": stone.setting, "size_mm": float(min(stone.dims)),
                    "at": pos.round(2).tolist(), "azimuths": len(points), "edge_mm": round(float(np.median(edge)), 3),
                    "high_mm": round(float(np.median(high)), 3), "thick_mm": round(float(np.median(thick)), 3),
                    "high_share": round(float(tall.mean()), 3), "held_share": round(float(holds.mean()), 3),
                    "bare_deg": _widest(~holds), "bare_high_deg": _widest(~tall),
                    "need_mm": round(need_mm(stone), 3), "lip_need_mm": LIP_MM,
                    "holds": holds, "high": high, "points": points, "open": bool(stone.extra.get("open_bezel"))})
    return out


def cover(metal: trimesh.Trimesh, stones) -> list[dict]:
    """For each walled stone on the metal as SET: share: how much of the way round gold stands over the stone, inside its
    edge; by_mm: how far in (the median where it does, 0.3 the most that is looked for); lip_mm, thick_mm: the wall's
    height over the edge and its thickness there; table_over_rim_mm: the crown's top over the wall's."""
    stones = list(stones)
    rows = {r["stone"]: r for r in lips(metal, stones)}
    out = []
    for k, stone, _, offsets, _, crown, over in _round_stones(metal, stones):
        inside = offsets < -DRAWN_MM
        covered = (over[:, inside] > 0.0)
        reach = np.where(covered, -offsets[inside], 0.0).max(1)
        share = float((reach > 0).mean())
        row = rows[k]
        out.append({"stone": k, "shape": row["shape"], "size_mm": row["size_mm"], "share": round(share, 3),
                    "by_mm": round(float(np.median(reach[reach > 0])), 3) if share else 0.0,
                    "lip_mm": row["high_mm"], "thick_mm": row["thick_mm"],
                    "table_over_rim_mm": round(crown - row["high_mm"], 3)})
    return out


def set_gold(cast: trimesh.Trimesh, shut: trimesh.Trimesh, stones) -> list[dict]:
    """For every stone, the gold near it that the set picture has and the casting has not (added_mm3) and the other way
    (removed_mm3). Pushed metal comes from somewhere: from_nothing where more appears than goes. not_drawn: the set
    state there is the cast one."""
    a, b = seats.trimesh_to_manifold(cast), seats.trimesh_to_manifold(shut)
    added, removed = b - a, a - b
    stones = list(stones)
    read = rims(cast, stones)                   # near a walled stone takes in the whole of its cast rim
    out = []
    for k, placed in enumerate(stones):
        stone = quality._export_stone(placed)
        x, y, axis = export._frame(stone)
        wide, deep = float(max(stone.dims)), float(min(stone.dims))
        pose = np.column_stack([x, y, axis, np.asarray(stone.position, float)])
        reach = max(NEAR_MM, max(read[k][0], 0.0) + read[k][2] + 0.15) if k in read and walled(stone) else NEAR_MM
        near = manifold3d.Manifold.cylinder(1.5 * deep + 1.0, wide / 2 + reach, wide / 2 + reach, 96)
        near = near.translate((0, 0, -0.5 * deep)).transform(pose)
        more, less = (added ^ near).volume(), (removed ^ near).volume()
        out.append({"stone": k, "shape": stone.shape, "setting": stone.setting, "size_mm": deep,
                    "added_mm3": round(more, 4), "removed_mm3": round(less, 4),
                    "from_nothing": more > less + GOLD_TOL_MM3, "not_drawn": more + less <= GOLD_TOL_MM3})
    return out


def gold_lines(cast: trimesh.Trimesh, shut: trimesh.Trimesh, stones) -> list[str]:
    """One line for the stones round which the set picture shows gold nobody casts, whoever drew it."""
    bad = [r for r in set_gold(cast, shut, stones) if r["from_nothing"]]
    if not bad:
        return []
    worst = max(bad, key=lambda r: r["added_mm3"] - r["removed_mm3"])
    names = ", ".join(str(r["stone"]) for r in bad[:SHEET_STONES]) + (f" and {len(bad) - SHEET_STONES} more" if len(bad) > SHEET_STONES else "")
    return [f"set picture: stone {names} shows {worst['added_mm3']:.2f} mm3 of gold that is not in the casting "
            f"({worst['removed_mm3']:.2f} mm3 taken away)"]


def gold_refusal(cast: trimesh.Trimesh, shut: trimesh.Trimesh, stones) -> list[str]:
    """A set picture with gold nobody cast is a false promise: over the whole piece, set gold less cast gold may not be
    above GOLD_TOL_MM3 a stone set. Each stone's own sum is a remark only (gold_lines): neighbours share gold."""
    stones = list(stones)
    over = seats.trimesh_to_manifold(shut).volume() - seats.trimesh_to_manifold(cast).volume()
    if not stones or over <= GOLD_TOL_MM3 * len(stones):
        return []
    worst = sorted(set_gold(cast, shut, stones), key=lambda r: r["removed_mm3"] - r["added_mm3"])[:SHEET_STONES]
    names = ", ".join(f"stone {r['stone']} (+{r['added_mm3'] - r['removed_mm3']:.2f})" for r in worst)
    return [f"set picture: {over:.2f} mm3 more gold than is cast, over {len(stones)} stones ({GOLD_TOL_MM3} mm3 a stone "
            f"allowed); most at {names}: bend cast gold with claws.press / push the cast lip"]


def behind(metal: trimesh.Trimesh, stone) -> dict:
    """How the gold as SET closes over the flat back of a stone put in from behind: share of the way round where gold
    stands over the back, inside its outline, within BACK_MM of it; bare_deg: the widest stretch without; by_mm: how far
    in, the least and the median where it does."""
    stone = quality._export_stone(stone)
    x, y, axis = export._frame(stone)
    pos = np.asarray(stone.position, float)
    points, normals = _round_it(stone)
    inset = np.round(np.arange(DRAWN_MM + GRAIN_MM, FAR_MM, GRAIN_MM), 3)
    flat = points[:, None, :] - inset[None, :, None] * normals[:, None, :]
    start = (pos + flat[..., :1] * x + flat[..., 1:] * y - 1e-3 * axis).reshape(-1, 3)
    gap = rays.first_hit(metal, start, np.tile(-axis, (len(start), 1)))[0].reshape(flat.shape[:2])
    over = np.cumprod(gap < BACK_MM + inset[None, :] * BACK_SLOPE, axis=1).sum(1) * GRAIN_MM
    on = over > 0
    bare = max([n * STEP_DEG for _, n in _runs(~on)], default=0)
    return {"share": round(float(on.mean()), 3), "bare_deg": bare,
            "by_mm": (round(float(over[on].min()), 2), round(float(np.median(over[on])), 2)) if on.any() else (0.0, 0.0)}


def _runs(on: np.ndarray) -> list[tuple[int, int]]:
    """(first index, length) of each run of True round the circle."""
    if on.all():
        return [(0, len(on))]
    start = int(np.flatnonzero(~on)[0])
    out, run = [], 0
    for i in range(start + 1, start + len(on) + 1):
        if on[i % len(on)]:
            run += 1
        elif run:
            out.append(((i - run) % len(on), run))
            run = 0
    return out


def _clock(stone, point) -> int:
    """The clock place of a point of the outline, the stone seen from its face: 12 toward +Y (+Z for a stone that
    faces along Y)."""
    x, y, axis = export._frame(stone)
    up = np.array([0.0, 1.0, 0.0] if abs(axis[1]) < 0.9 else [0.0, 0.0, 1.0])
    up -= (up @ axis) * axis
    up /= np.linalg.norm(up)
    way = point[0] * x + point[1] * y
    turn = np.degrees(np.arctan2(way @ np.cross(up, axis), way @ up)) % 360
    return int(round(turn / 30)) % 12 or 12


def _two_ends(holds: np.ndarray) -> bool:
    ends = sorted(_runs(holds), key=lambda r: -r[1])[:2]
    if len(ends) < 2 or sum(n for _, n in ends) * STEP_DEG <= 180:
        return False
    apart = abs((ends[0][0] + ends[0][1] / 2) - (ends[1][0] + ends[1][1] / 2)) * STEP_DEG % 360
    return min(apart, 360 - apart) >= ENDS_APART_DEG


def _bare(stone, row: dict) -> list[tuple[int, int, float]]:
    """(degrees, clock place, mm of height missing) of each bare stretch over BARE_SAID_DEG; 0 mm where the lip stands
    high enough and is too thin."""
    holds, out = row["holds"], []
    for first, n in _runs(~holds):
        if n * STEP_DEG <= BARE_SAID_DEG:
            continue
        at = np.arange(first, first + n) % len(holds)
        short = need_mm(stone) - float(np.median(row["high"][at]))
        out.append((n * STEP_DEG, _clock(stone, row["points"][at[n // 2]]), short if short > ROUNDING_MM else 0.0))
    return out


def sheet_lines(metal: trimesh.Trimesh, stones) -> list[str]:
    """What the setter is told on the spec sheet: each stone's widest bare stretch, all on one line; the open bezels once."""
    stones = list(stones)
    said, opened = [], []
    for row in lips(metal, stones):
        if row["open"]:
            opened.append(str(row["stone"]))
            continue
        bare = _bare(quality._export_stone(stones[row["stone"]]), row)
        if not bare:
            continue
        deg, place, short = max(bare)
        how = f"{short:.2f} mm low" if short else "thin"
        more = f" (+{len(bare) - 1} more)" if len(bare) > 1 else ""
        said.append(f'stone {row["stone"]}, {place} o\'clock: {how} over {deg} degrees{more}')
    out = []
    if said:
        rest = len(said) - SHEET_STONES
        tail = f"; and {rest} more stones, see the sign-off" if rest > 0 else ""
        out.append(f'rim: {"; ".join(said[:SHEET_STONES])}{tail}; push from the sides first')
    if opened:
        many = "s" if len(opened) > 1 else ""
        out.append(f'open bezel by design: stone{many} {", ".join(opened)}; set by their two ends' if many
                   else f'open bezel by design: stone {opened[0]}; set by its two ends')
    return out


def problems(metal: trimesh.Trimesh, stones) -> tuple[list[str], list[str]]:
    """(why a stone cannot be held, what a setter is told) on the metal as written."""
    stones = list(stones)
    failing, remarks = [], []
    for row in lips(metal, stones):
        stone = quality._export_stone(stones[row["stone"]])
        holds = row["holds"]
        said = f'stone {row["stone"]} ({row["shape"]} {row["size_mm"]:g} mm) at {row["at"]}'
        for deg, place, short in _bare(stone, row):
            what = f"{short:.2f} mm of height missing" if short else f"the lip under {LIP_MM:g} mm thick"
            remarks.append(f"warning: {said}: no lip to push over {deg} degrees round {place} o'clock, {what}")
        if row["open"]:
            remarks.append(f"warning: {said}: an open bezel by its design, judged by its two ends")
            if not _two_ends(holds):
                failing.append(f"{said}: declared an open bezel, but no two opposite ends hold more than half the round")
        elif row["bare_deg"] > BARE_REFUSE_DEG or row["held_share"] < HELD_MIN:
            failing.append(f'{said}: cannot be held: {row["held_share"]:.0%} of the way round has a lip to push over, '
                           f'bare {row["bare_deg"]} degrees in one stretch (at most {BARE_REFUSE_DEG}, at least '
                           f'{HELD_MIN:.0%} held)')
    return failing, remarks
