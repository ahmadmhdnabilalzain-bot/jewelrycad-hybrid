"""Each round gem against its own seat: a fit between two of our own parts, no photo.

    failing += [f'stones: {p}' for p in gem_fit.problems(metal, stones)]

A library seat is cut for one size of gem. At the girdle's middle a claw or bezel seat stands HEAD fit (0.03 mm) off
the gem; a pave seat bears on its cone, whose radius there says which gem it was cut for. A gem smaller than its seat
reads as a gap. Limits: round gems only, and only where a seat is seen (a wall round the girdle, a pave cone, or the
cone of a claw stone's cup as the library places it): others are NOT checked, and `unchecked` counts those. A gem too BIG is
cad.quality's clash and sinking. 3 % small is told from 0.5 mm up (bezel, claw, cup) and 0.9 mm up (pave); under
that it is inside the seat's own slack. Tilt (5 degrees) needs a seat round at four depths; a stone's height is read only against the
record of the seat cut for it (seats.tag_seat): without one it is an open line, though a group still names its odd one.
A flat-backed stone put in from behind (extra['from_behind']) has no bed in the casting: it stops against the gold in front of
it, and its size, height and tilt are read there (_from_behind).
"""
from __future__ import annotations

import math

import manifold3d as m3d
import numpy as np
import trimesh

import export
import rays
import seats
from cad import quality
from cad.heads import HEAD_RULES

WALL_MM = HEAD_RULES['fit'] + .005       # most a seat wall may stand off the girdle: the library's cut and its facets
CONE_MM = .008                           # most a bearing cone may stand outside the one cut for this gem
CUP_MM = .012                            # most a claw stone's cup may be cut larger than the gem, across
CUP_DEPTHS = tuple(np.arange(.118, .2, .006))   # x size under the girdle's middle, where the cup's cone is read
REACH = .3                               # mm past the girdle that metal is looked for
AZIMUTHS = 36
SAME_MM = .006                           # radii within this are one wall
PUSH = .03                               # x size a gem may be drawn off the middle of its notches
SURROUND = math.radians(150)             # widest opening between claws that still hold a stone in
HIGH_MM = .05                            # most a gem may sit off the height its seat was cut for; planted: 0.1
ON_MM = .01                              # a point of the recorded cutter this close to the metal lies on it
SHOWN = .03                              # of the seat the metal must still show: true ones 0.05 and more, filled 0.01
GATE_SHOWN = 0.01  # measured on claw heads with no stone: 0.023 (marquise) to 0.059 of the cutter touches metal
GATE_FILLED = 0.02  # measured on pave heads: beads stand in 0.0032 of the cutter; a filled seat is near 1
BESIDE_MM = .1                            # most a gem may sit off its seat's axis; planted: 0.3
FILLED, RESTS = .002, .001                 # share of a cutter full of metal: at its pose at most, pushed in at least
SEATED_MM = .1
RESTS_THIN = .02                         # or that share of (what of the seat shows x SEATED_MM): thin wire claws hold a stone on
#                                          under .001 of its cutter. True seats 0.044 and more, a record 0.1 mm too high 0.001
SEAT_DEPTHS = tuple(np.arange(.04, .40, .012))   # x size under the girdle's middle: where a seat's axis is read
ROUND = .012                             # x size a seat may be off round and still give its axis
CHANNEL_AT, FRONT_IN = (.05, -.40), .85     # mm in front of a flat back where its channel is read; share of the outline to which gold in front may reach in
TILT_DEG = 2.5                           # true seats read under 0.1 degree; 5 planted reads 4.9 and more
ALIKE_MM = .008                          # true gems of one size read the same seat within 0.001


def _gaps(metal: m3d.Manifold, stones, below: float = 0.0) -> list[np.ndarray]:
    """Per stone, the radius of the nearest metal in each of AZIMUTHS directions (inf where none), `below` x its size
    under the girdle's middle."""
    frames, outer, discs = [], [], []
    for s in stones:
        x, y, n = export._frame(s)
        frames.append(np.column_stack([x, y, n, s.position]))
        r = s.size_mm[0] / 2
        outer.append(r + REACH)
        disc = m3d.Manifold.cylinder(.002, r + REACH, r + REACH, 128) - m3d.Manifold.cylinder(1, .3 * r, .3 * r, 128, True)
        discs.append(disc.translate((0, 0, -.001 - below * s.size_mm[0])).transform(frames[-1]))
    groups: list[list[int]] = []                  # discs that do not meet are cut from the metal together
    for i, s in enumerate(stones):
        for group in groups:
            if all(np.linalg.norm(np.subtract(s.position, stones[j].position)) > outer[i] + outer[j] for j in group):
                group.append(i)
                break
        else:
            groups.append([i])
    out = [np.full(AZIMUTHS, np.inf)] * len(stones)
    for group in groups:
        cut = m3d.Manifold.compose([discs[i] for i in group]) ^ metal
        v = np.asarray(cut.to_mesh().vert_properties).reshape(-1, max(3, cut.num_prop()))[:, :3]
        for i in group:
            local = (v - frames[i][:, 3]) @ frames[i][:, :3]
            rad = np.linalg.norm(local[:, :2], axis=1)
            mine = (rad < outer[i] - .002) & (rad > .3 * stones[i].size_mm[0] / 2 + .002) & (np.abs(local[:, 2] + below * stones[i].size_mm[0]) < .0015)
            k = ((np.arctan2(local[mine, 1], local[mine, 0]) / (2 * np.pi) % 1) * AZIMUTHS).astype(int) % AZIMUTHS
            near = np.full(AZIMUTHS, np.inf)
            np.minimum.at(near, k, rad[mine])
            out[i] = near
    return out


def _cups(metal, stones) -> list[float | None]:
    """The size of gem each claw stone's cup was cut for, off the library's seat cone under it: the girdle's middle
    stands RISE x size over the seat plane, the cone leaves that plane at cone_rim_ratio x size. None: no whole cone."""
    found: list[float | None] = [None] * len(stones)
    claws = [i for i, s in enumerate(stones) if s.setting in ('prong', 'seat')]
    if not claws:
        return found
    rise = seats.girdle_height(1.0, 'seat') + seats.GEM['girdle'] / 2
    rim = seats.RULES['cone_rim_ratio'] / 2
    above, was = None, 0.0
    for depth in CUP_DEPTHS:
        here = [r[np.isfinite(r)] for r in _gaps(metal, [stones[i] for i in claws], below=depth)]
        whole = [float(np.median(r)) if len(r) and (np.abs(r - np.median(r)) < SAME_MM).sum() >= .9 * AZIMUTHS else None
                 for r in here]
        for i, a, b in zip(claws, above or whole, whole):
            d = stones[i].size_mm[0]
            if found[i] is None and above and a is not None and b is not None:
                slope = (a - b) / ((depth - was) * d)
                if math.tan(math.radians(44)) < slope < math.tan(math.radians(52)):
                    found[i] = (b + depth * d * slope) / (rim + rise * slope)
        above, was = whole, depth
    return found


def _notch(near: np.ndarray, d: float) -> float:
    """Radius of the widest circle the claws leave free at the girdle, its centre within PUSH x d of the stone's: what
    the notches were cut for, wherever in them the gem is drawn."""
    seen = np.isfinite(near)
    turn = (np.flatnonzero(seen) + .5) * 2 * np.pi / AZIMUTHS
    if len(turn) < 3 or np.diff(turn, append=turn[0] + 2 * np.pi).max() > SURROUND:   # nothing on one side: no circle
        return 0.0
    points = near[seen, None] * np.column_stack([np.cos(turn), np.sin(turn)])
    shift = np.linspace(-PUSH * d, PUSH * d, 41)
    centres = np.array([(x, y) for x in shift for y in shift if math.hypot(x, y) <= PUSH * d + 1e-9])
    return float(np.linalg.norm(points[None] - centres[:, None], axis=2).min(1).max())


def _rings(metal, stones) -> list[list[tuple[float, np.ndarray, float, bool] | None]]:
    """Per stone and SEAT_DEPTHS depth: (mm under the girdle's middle, centre, radius) of the circle the seat makes there
    and whether it is one wall (every radius within 2 x SAME_MM), or None where the metal does not surround the gem in
    one circle."""
    out: list[list] = [[] for _ in stones]
    turn = (np.arange(AZIMUTHS) + .5) * 2 * np.pi / AZIMUTHS
    for depth in SEAT_DEPTHS:
        for i, (s, near) in enumerate(zip(stones, _gaps(metal, stones, below=depth))):
            seen, ring = np.isfinite(near), None
            at = turn[seen]
            if len(at) >= 9 and np.diff(at, append=at[0] + 2 * np.pi).max() <= SURROUND:
                points = near[seen, None] * np.column_stack([np.cos(at), np.sin(at)])
                a = np.column_stack([2 * points, np.ones(len(points))])
                centre = np.linalg.lstsq(a, (points ** 2).sum(1), rcond=None)[0][:2]
                rad = np.linalg.norm(points - centre, axis=1)
                if np.ptp(rad) < max(2 * SAME_MM, ROUND * s.size_mm[0]):     # a tilted gem cuts its seat oval
                    ring = (depth * s.size_mm[0], centre, float(rad.mean()), bool(np.ptp(rad) <= 2 * SAME_MM))
            out[i].append(ring)
    return out


def _seating(metal, rounds) -> tuple[list[str], set[int]]:
    """Gems tilted against their seat's own axis, and gems of one size and setting that sit unlike the others (a second
    look: only a seat record says how high a gem belongs); then the stones whose tilt could be read."""
    stones = [s for _, s in rounds]
    rings = _rings(metal, stones)
    out, tilt = [], set()
    for (k, s), mine in zip(rounds, rings):
        at = [r for r in mine if r]
        if len(at) >= 4 and at[-1][0] - at[0][0] >= .08 * s.size_mm[0]:
            slope = np.polyfit([r[0] for r in at], np.array([r[1] for r in at]), 1)[0]
            lean = math.degrees(math.atan(float(np.linalg.norm(slope))))
            tilt.add(k)
            if lean > TILT_DEG:
                out.append(f'stone {k} (round {s.size_mm[0]:g} mm) sits tilted {lean:.1f} degrees to its seat')
    groups: dict[tuple, list[int]] = {}
    for i, s in enumerate(stones):
        groups.setdefault((round(s.size_mm[0], 3), s.setting), []).append(i)
    for members in groups.values():
        off = np.zeros(len(members))
        for j in range(len(SEAT_DEPTHS)):
            # radii of one wall only: a ring that mixes the seat with what stands beside it (a hinge root) has a mean
            # that says which walls it met, not how deep the seat is
            here = [(n, rings[i][j][2]) for n, i in enumerate(members) if rings[i][j] and rings[i][j][3]]
            if len(here) >= 3:                           # two cannot say which of them is out
                middle = np.median([r for _, r in here])
                for n, r in here:
                    off[n] = max(off[n], abs(r - middle))
        for n in np.flatnonzero(off > ALIKE_MM):
            k, s = rounds[members[n]]
            out.append(f'stone {k} (round {s.size_mm[0]:g} mm) sits higher or lower than the others of its size: its seat '
                       f'reads {off[n]:.3f} mm off theirs')
    return out, tilt


def _on_metal(surface: trimesh.Trimesh, points: np.ndarray) -> float:
    """Share of the points that lie on the surface."""
    low, high = points.min(0) - .05, points.max(0) + .05
    tri = surface.triangles
    near = np.flatnonzero((tri.max(1) >= low).all(1) & (tri.min(1) <= high).all(1))
    if not len(near):
        return 0.0
    crop = surface.submesh([near], append=True)
    # only "within ON_MM?" is asked: a triangle that near has its box within ON_MM of the point. The open-ended search
    # for the nearest point took minutes where a stone is sunk and nothing is near (piece-2)
    tree = crop.triangles_tree
    pairs = [(i, f) for i, p in enumerate(points) for f in tree.intersection(np.r_[p - ON_MM, p + ON_MM])]
    if not pairs:
        return 0.0
    i, f = np.asarray(pairs).T
    near = trimesh.triangles.closest_point(crop.triangles[f], points[i])
    on = np.zeros(len(points), bool)
    on[i[np.linalg.norm(near - points[i], axis=1) < ON_MM]] = True
    return float(on.mean())


def _pressed(metal: m3d.Manifold, body: m3d.Manifold, pose: np.ndarray) -> float:
    """The share of the cutter that is full of metal."""
    return (body.transform(pose) ^ metal).volume() / body.volume()


def _shown(surface, body: m3d.Manifold, W: float, pose) -> tuple[float, float]:
    """(share, area): of the cutter's surface, its light hole left out, the share that lies on the metal, and its area."""
    mesh = body.to_mesh()
    whole = trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=False)
    points, _ = trimesh.sample.sample_surface_even(whole, 3000, seed=0)
    kept = points[:, 2] > -.25 * W
    return _on_metal(surface, points[kept] @ pose[:, :3].T + pose[:, 3]), whole.area * kept.mean()


def _seat_left(surface, metal: m3d.Manifold, spec, pose) -> bool:
    """The pictures' reading of a recorded seat no stone was handed over for, on top of _seat_cut: a claw seat touches
    the metal only along its claws and beads stand over a pave seat, and both are seats. It is gone only where the
    metal no longer touches the cutter or has filled it."""
    body = seats.seat_body(spec)
    return _shown(surface, body, spec[3], pose)[0] >= GATE_SHOWN and _pressed(metal, body, pose) <= GATE_FILLED


def _seat_wrong(surface, metal: m3d.Manifold, spec, pose) -> str | None:
    """None where this record's seat really is cut in the metal, there and to that height: its surface lies on the metal,
    nothing fills it, and pushed SEATED_MM further in it would meet metal (a record set too high would not). Else what
    does not bear the record out."""
    kind, _, _, W, _ = spec
    low, top = -.25 * W, 0.0 if kind in ('round', 'pave', 'collet') else 20.0        # not the light hole; not the beads
    body = seats.seat_body(spec)
    shown, area = _shown(surface, body, W, pose)
    if shown < SHOWN:
        return f'only {shown:.0%} of the seat its record says is cut lies on the metal'
    part = body ^ m3d.Manifold.cube((100, 100, top - low), True).translate((0, 0, (top + low) / 2))
    deeper = pose.copy()
    deeper[:, 3] -= SEATED_MM * pose[:, 2]
    if (full := _pressed(metal, part, pose)) > FILLED:
        return f'metal fills {full:.1%} of the seat its record says is cut'
    rests = _pressed(metal, part, deeper)
    if rests > RESTS or rests * part.volume() > RESTS_THIN * shown * area * SEATED_MM:
        return None
    return f'nothing stands under the seat its record says is cut, {SEATED_MM:g} mm further in'


def _seat_cut(surface, metal: m3d.Manifold, spec, pose) -> bool:
    return _seat_wrong(surface, metal, spec, pose) is None


def seat_middle(spec, pose) -> np.ndarray:
    """Where the middle of the girdle of the gem that this record's seat was cut for stands."""
    return pose[:, :3] @ (0, 0, seats.seat_level(spec)) + pose[:, 3]


def _near(stones, spec, pose) -> list[tuple[float, int]]:
    """(distance, index) of the gems handed over for this record's seat, nearest first."""
    middle = seat_middle(spec, pose)
    near = [(float(np.linalg.norm(np.asarray(s.position, float) - middle)), k) for k, s in enumerate(stones)]
    return sorted(q for q in near if q[0] < .5 * spec[3])


def bare_seats(surface: trimesh.Trimesh, stones, record, pictures: bool = False) -> list[tuple[tuple, np.ndarray]]:
    """The records whose seat is really cut in the metal and has no gem. The sign-off and the customer's pictures
    (seat_stones.fill) both ask here; the pictures also refuse what _seat_left says is still a seat."""
    bare = [(spec, pose) for spec, pose in record if not _near(stones, spec, pose)]
    if not bare:
        return []
    metal = seats.trimesh_to_manifold(surface)
    return [(spec, pose) for spec, pose in bare
            if _seat_cut(surface, metal, spec, pose) or pictures and _seat_left(surface, metal, spec, pose)]


def _recorded(surface: trimesh.Trimesh, metal: m3d.Manifold, stones, record, why: dict) -> tuple[dict, list[str]]:
    """(stone index -> faults against the seat cut for it) for each gem whose seat record the metal bears out, and a
    fault for every seat borne out that no stone was handed over for. The rest is left to the readings off the metal,
    and `why` is filled with what refused such a gem's record."""
    out, shown = {}, {}
    spare = [f'a seat for a {export.outline_name(spec[1])} {spec[3]:g} mm stone is cut at '
             f'{"(" + ", ".join(f"{v:.2f}" for v in seat_middle(spec, pose)) + ")"} and no stone is handed over for it'
             for spec, pose in bare_seats(surface, stones, record)]
    for n, (spec, pose) in enumerate(record):
        kind, shape, cut_l, cut_w, _ = spec
        axis = pose[:, 2] / np.linalg.norm(pose[:, 2])
        middle = seat_middle(spec, pose)
        for far, k in _near(stones, spec, pose):
            s = stones[k]
            flat = s.shape == 'cabochon'
            if (kind == 'flat') == flat and shape == (export.flat_outline(s) if flat else s.shape) and .9 < s.dims[1] / cut_w < 1.1:
                shown.setdefault(k, []).append((far, n, axis, middle, cut_l, cut_w, spec, pose))
    for k, found in shown.items():
        s = stones[k]
        L, W = s.dims
        direction = np.asarray(s.direction, float) / np.linalg.norm(s.direction)
        for _, _, axis, middle, cut_l, cut_w, spec, pose in sorted(found, key=lambda f: f[:2]):
            if wrong := _seat_wrong(surface, metal, spec, pose):
                why[k] = wrong
                continue
            off = np.asarray(s.position, float) - middle
            high = float(off @ axis)
            beside = float(np.linalg.norm(off - high * axis))
            faults, name = [], f'stone {k} ({s.name})'
            if max(abs(L - cut_l), abs(W - cut_w)) > .01 * cut_w:
                faults.append(f'{name}: the seat was cut for {cut_l:g} x {cut_w:g} mm, the gem is another size')
            if abs(high) > HIGH_MM:
                faults.append(f'{name} sits {abs(high):.2f} mm {"above" if high > 0 else "below"} where its seat was cut for')
            if beside > BESIDE_MM:
                faults.append(f'{name} sits {beside:.2f} mm beside the seat cut for it')
            lean = math.degrees(math.acos(min(1.0, float(axis @ direction))))
            if lean > TILT_DEG:
                faults.append(f'{name} sits tilted {lean:.1f} degrees to the axis its seat was cut on')
            out[k] = faults
            break
    return out, spare


def _from_behind(surface: trimesh.Trimesh, stones) -> dict[int, list[str]]:
    """Stone index -> faults of each cabochon put in from behind, read off the casting. Size: how far its channel stands off
    its upright side, just in front of its back. Height: how far it still goes forward before its dome meets gold, the mean
    round it. Tilt: the channel's own axis, from its middles in front of and behind the flat back (a dome turns nearly free in
    a cup of its own shape: the gold in front says nothing of a lean). A stone whose channel or whose stop does not go all the
    way round is left out: nothing was read, so it stays an open line."""
    out = {}
    for k, s in enumerate(stones):
        if s.shape != 'cabochon' or not s.extra.get('from_behind'):
            continue
        x, y, axis = export._frame(s)
        at, body = np.asarray(s.position, float), export.gem_mesh(s, 720)
        v = (np.asarray(body.vertices) - at) @ np.stack([x, y, axis], 1)
        ring = export.girdle_outline(s, 360)[::360 // AZIMUTHS]
        ways = ring / np.linalg.norm(ring, axis=1)[:, None]
        flat = ways[:, :1] * x + ways[:, 1:] * y
        side = at + ring[:, :1] * x + ring[:, 1:] * y - REACH * flat                    # from inside the stone outwards
        walls = [rays.first_hit(surface, side + z * axis, flat)[0] - REACH for z in CHANNEL_AT]
        wall = walls[0]
        # forwards from the stone's own skin, over the band of its dome where the gold in front can stand
        shares = np.arange(.999, FRONT_IN, -.005)
        inner = np.concatenate([ring * f for f in shares])
        start, high = at + inner[:, :1] * x + inner[:, 1:] * y, float(v[:, 2].max()) + 1.0
        skin = high - rays.first_hit(body, start + high * axis, np.tile(-axis, (len(start), 1)))[0]
        ahead = rays.first_hit(surface, start + (skin - ON_MM)[:, None] * axis, np.tile(axis, (len(start), 1)))[0] - ON_MM
        ahead = ahead.reshape(len(shares), -1).min(0)
        if np.max(walls) > REACH or (ahead > REACH).any():
            continue
        name, faults = f'stone {k} ({s.name})', []
        gap = float(np.median(wall))
        if gap > seats.FLAT_FIT + .005:
            faults.append(f'{name} is too small for its seat: the seat stands {gap:.3f} mm off it, {seats.FLAT_FIT + .005:.3f} is allowed')
        if ahead.mean() > HIGH_MM:
            faults.append(f'{name} sits {ahead.mean():.2f} mm below the gold that stops it in front')
        middles = [2 * ((w[:, None] * ways).mean(0)) for w in walls]                    # how far a round channel's middle lies off
        lean = math.degrees(math.atan(float(np.linalg.norm(middles[0] - middles[1])) / (CHANNEL_AT[0] - CHANNEL_AT[1])))
        if lean > TILT_DEG:
            faults.append(f'{name} sits tilted {lean:.1f} degrees to the channel it went in by')
        out[k] = faults
    return out


def _read(metal, stones) -> list[tuple[int, object, float | None, float]]:
    """(index, stone, how far its seat stands off it in mm or None when no seat is seen, how far it may) per round gem.
    A seat is seen as a wall round the girdle: a third of the circle or more at one radius, at or past the gem's edge
    (claw tips bite inside it and say nothing). Claws over a cup are read on the cup's cone instead. A pave stone, sunk under its seat's mouth, is read on the
    bearing cone under it instead, which must go all the way round."""
    from .pave import SEAT_UNDER_MM  # pave signs off through this module

    if not isinstance(metal, m3d.Manifold):
        metal = seats.trimesh_to_manifold(metal)
    stones = [quality._export_stone(s) for s in stones]
    rounds = [(k, s) for k, s in enumerate(stones) if s.shape == 'round']
    drop = SEAT_UNDER_MM * math.tan(math.radians(seats.RULES['cone_half_angle_deg']))
    cones = _cups(metal, [s for _, s in rounds])
    out = []
    for (k, s), near, cup in zip(rounds, _gaps(metal, [s for _, s in rounds]), cones):
        d, gap, most, rad = s.size_mm[0], None, WALL_MM, near[np.isfinite(near)]
        notch = _notch(near, d) - d / 2 if s.setting in ('prong', 'seat') else 0.0
        wall = rad[rad >= d / 2 - SAME_MM]              # a seat wall cannot stand inside the gem it was cut for
        if len(wall) and (np.abs(wall - np.median(wall)) < SAME_MM).sum() >= AZIMUTHS // 3:
            gap = float(np.median(wall)) - d / 2
        elif notch > WALL_MM:                            # claws too thin to make a wall, or a gem pushed into one
            gap = notch
        elif cup is not None:                            # no wall: claws over a cup, read on its cone
            gap, most = (cup - d) / 2, CUP_MM / 2
        elif s.setting == 'pave' and len(rad) and (np.abs(rad - np.median(rad)) < SAME_MM).sum() >= .9 * AZIMUTHS:
            gap, most = float(np.median(rad)) - (seats.RULES['cone_rim_ratio'] * d / 2 - drop), CONE_MM
        if notch > WALL_MM and notch > (gap or 0):
            gap, most = notch, WALL_MM
        out.append((k, s, gap, most))
    return out


def _read_as_worn(surface: trimesh.Trimesh, stones, record: dict, as_set: trimesh.Trimesh | None) -> dict[int, list[str]]:
    """Stone index -> faults, read on the metal as worn, for the claw stones whose seat the casting does not bear out: a
    claw cast upright has its foot in the seat until the setter cuts it. A seat the casting does show is never asked for
    here, right or wrong, and claws.speaks_for says for which stones the worn metal may answer."""
    left = [k for k, s in enumerate(stones) if s.setting == 'prong' and k not in record]
    if not left or as_set is None or not as_set.metadata.get('seats'):
        return {}
    from .claws import speaks_for                       # claws imports stone_plan, which imports this package
    may = speaks_for(as_set, surface, stones)
    if not may & set(left):
        return {}
    worn = _recorded(as_set, seats.trimesh_to_manifold(as_set), stones, as_set.metadata['seats'], {})[0]
    return {k: worn[k] for k in left if k in may and k in worn}


def check(metal, stones, as_set=None, notes: list | None = None) -> tuple[list[str], list[str]]:
    """(faults, open lines) of the gems against their own seats. A fault is a gem smaller than its seat, tilted in it, or
    sitting unlike its group. An open line names the gems whose size, height or tilt could not be read: not passed, to be
    settled by a judge. metal: a Manifold or a closed trimesh. as_set: the same piece drawn with its claws closed,
    whose seat record stands in when opening the claws has rebuilt the metal, and whose seat is read where a cast claw's
    foot fills it (_read_as_worn); `notes` is given a line that names those stones."""
    stones = [quality._export_stone(s) for s in stones]
    if isinstance(metal, m3d.Manifold):
        surface = seats.manifold_to_trimesh(metal)
    else:
        surface, metal = metal, seats.trimesh_to_manifold(metal)
    cuts = surface.metadata.get('seats') or (as_set.metadata.get('seats', ()) if as_set is not None else ())
    why: dict[int, str] = {}
    record, spare = _recorded(surface, metal, stones, cuts, why)
    worn = _read_as_worn(surface, stones, record, as_set)
    record |= worn | {k: faults for k, faults in _from_behind(surface, stones).items() if k not in record}
    if worn and notes is not None:
        notes.append(f'size, height and tilt read on the metal as worn, for stones {", ".join(str(k + 1) for k in sorted(worn))}'
                     ': in the casting the foot of a claw fills the seat until the setter cuts it')
    seating, tilt = _seating(metal, [(k, s) for k, s in enumerate(stones) if s.shape == 'round'])
    read = _read(metal, stones)
    faults = seating + [f'stone {k} (round {s.size_mm[0]:g} mm) is too small for its seat: the seat stands {gap:.3f} mm '
                        f'off it, {most:.3f} is allowed' for k, s, gap, most in read if gap is not None and gap > most]
    small = {k for k, _, gap, most in read if gap is not None and gap > most}
    faults += [line for k, faulty in record.items() for line in faulty if not (k in small and 'another size' in line)]
    faults += spare
    sized = {k for k, _, gap, _ in read if gap is not None} | set(record)
    high, tilt = set(record), tilt | set(record)
    unread: dict[tuple, list[int]] = {}
    for k, s in enumerate(stones):
        missing = tuple(what for what, done in (('size', sized), ('height', high), ('tilt', tilt)) if k not in done)
        if missing:
            unread.setdefault((s.name, missing, why.get(k) if k not in record else None), []).append(k)
    still_open = []
    for (name, missing, wrong), who in unread.items():
        what = ' and '.join(filter(None, (', '.join(missing[:-1]), missing[-1])))
        lost = '' if cuts else ("; the mesh carries no seat record (a mesh made anew loses it: trimesh keeps it only in "
                                "metadata['seats'], so carry that over)")
        still_open.append(f'open: stone{"s" if len(who) > 1 else ""} {", ".join(map(str, who))} ({name}): {what} not read '
                          f'off the seat{f" ({wrong})" if wrong else ""}; a judge settles it from a section picture of 1000 px or more{lost}')
    return faults, still_open


def problems(metal, stones) -> list[str]:
    """The faults of check()."""
    return check(metal, stones)[0]


def unchecked(metal, stones) -> int:
    """How many gems no seat was seen round: not round, or nothing of the seat reaches the girdle."""
    return len(list(stones)) - sum(gap is not None for _, _, gap, _ in _read(metal, stones))
