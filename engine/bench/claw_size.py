"""How thick each claw of the finished metal is: its shaft, and what the stone's seat leaves of it.

A shaft under the floor of its karat refuses; everything else here is a remark. What the rows speak of:
- min.prong.18k.stuller (knowledge/expert/gold_production/karat_min_dimensions.csv): 0.45 mm, "18k/14k gold baseline",
  pinpoint settings, a prong otherwise proportional to its stone: the least for any stone size. CD-033 is the same
  Stuller figure ("gold", pinpoint, no karat or size). CD-034 (Cooksongold, 0.5 mm) names neither: remark only.
- 21k 0.52 and 22k 0.55: min.prong.21k.derived, min.prong.22k.derived. DERIVED from the 18k row by yield load,
  confidence L; no published figure per karat.
- Any other karat has no row: remark only.
Beads and bead stems are no claws (only stones set in claws are read), and a claw that only shows over the metal round
it has no shaft to read: it is never refused.

A claw is a small island of metal beside a claw-set stone's outline, followed up from under the girdle. Its width is the
narrower way across its section. The shaft is read where it does not touch the stone and under its rounded tip, the
notch where it does.
"""
from __future__ import annotations

import manifold3d as m3d
import numpy as np
import trimesh
from scipy.spatial import ConvexHull

from cad import quality

CLAWS = ('claws', 'claw', 'prong', 'prongs')
FLOORS = {14: (0.45, 'min.prong.18k.stuller, CD-033'), 18: (0.45, 'min.prong.18k.stuller, CD-033'),
          21: (0.52, 'min.prong.21k.derived'), 22: (0.55, 'min.prong.22k.derived')}
SHAFT_MM = 0.50            # CD-034 (Cooksongold), Formlabs
NOTCH_SHARE = 0.60         # SPB-002: a bearing takes 33 to 40 % of the prong, so at least this much of it stays
STEP = 0.03
BELOW_MM = 0.8             # how far under the girdle a claw is followed: under it the seat ring and basket begin


def _width(p: np.ndarray) -> float:
    try:
        h = p[ConvexHull(p).vertices]
    except Exception:          # a sliver with no area
        return 0.0
    e = np.roll(h, -1, 0) - h
    n = np.stack([-e[:, 1], e[:, 0]], 1) / np.linalg.norm(e, axis=1)[:, None]
    return float(np.ptp(h @ n.T, axis=0).min())


def _solid(mesh: trimesh.Trimesh) -> m3d.Manifold:
    return m3d.Manifold(m3d.Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))


def _tracks(local: m3d.Manifold, gem: m3d.Manifold, girdle: float, size: float) -> list[list[tuple]]:
    """Each claw as [(height, middle, width, touches the stone)], in the stone's frame."""
    outline = gem.slice(0.0)
    near, window = outline.offset(0.2, m3d.JoinType.Round), outline.offset(1.4, m3d.JoinType.Round)
    if local.is_empty():
        return []
    top = min(local.bounding_box()[5], girdle + 0.6 * size + 1.0)
    tracks: list[list[tuple]] = []
    for h in np.arange(girdle - BELOW_MM, top, STEP):
        stone = gem.slice(float(h)).offset(0.04, m3d.JoinType.Round)
        for part in (local.slice(float(h)) ^ window).decompose():
            if part.area() < 0.03 or (part ^ near).area() <= 1e-6:
                continue
            pts = np.vstack(part.to_polygons())
            if np.ptp(pts, axis=0).max() > 0.6 * size + 1.0:          # a rail or a wall, no claw
                continue
            middle = pts.mean(0)
            mine = next((t for t in tracks if h - t[-1][0] < 1.5 * STEP and np.linalg.norm(t[-1][1] - middle) < 0.35), None)
            if mine is None:
                tracks.append(mine := [])
            mine.append((float(h), middle, _width(pts), (part ^ stone).area() > 1e-4))
    return [t for t in tracks if t[-1][0] >= girdle + 0.15]           # a claw stands over the girdle


def read(metal: trimesh.Trimesh, stones) -> list[dict]:
    """One row per claw of every claw-set stone: stone, at, shaft, notch (None: the seat does not touch it), emerges.
    emerges: it first shows above the girdle, out of metal standing higher: its shaft is hidden, and `shaft` is the
    widest of what shows, which the claw is at least."""
    man, out = _solid(metal), []
    for i, stone in enumerate(stones):
        if getattr(stone, 'setting', None) not in CLAWS:
            continue
        se = quality._export_stone(stone)
        x, y, axis = quality.export_frame(se)
        pos, R = np.asarray(se.position, float), np.stack([x, y, axis])
        T = np.hstack([R, (-R @ pos)[:, None]])
        size = float(min(se.dims))
        gem = _solid(quality.stone_body(stone)).transform(T)
        girdle = 0.5 * quality.GIRDLE * size
        lo_x, lo_y, _, hi_x, hi_y, _ = gem.bounding_box()
        deep = BELOW_MM + 0.6 * size + 1.0
        box = m3d.Manifold.cube((hi_x - lo_x + 3.0, hi_y - lo_y + 3.0, deep + 0.1)).translate(
            (lo_x - 1.5, lo_y - 1.5, girdle - BELOW_MM - 0.05))                  # only the metal about this stone is sliced
        for t in _tracks(man.transform(T) ^ box, gem, girdle, size):
            top, first = t[-1][0], t[0][0]
            mid = t[len(t) // 2][2]
            under_tip = [s for s in t if s[0] <= max(top - min(mid, 1.2) / 2, first + (top - first) / 3) + 1e-9]
            clear = [w for _, _, w, touches in under_tip if not touches]
            held = [w for _, _, w, touches in under_tip if touches]
            emerges = first > girdle + 0.07
            shaft = min(clear) if clear and not emerges else max(w for _, _, w, _ in (t if emerges else under_tip))
            out.append({'stone': i, 'size': size, 'at': np.round(pos, 2).tolist(), 'shaft': round(shaft, 3),
                        'notch': round(min(held), 3) if held and not emerges else None, 'emerges': emerges})
    return out


def _worst(rows: list[dict], key) -> str:
    row = min(rows, key=key)
    return f'{len(rows)} claw{"s" if len(rows) > 1 else ""}, worst at stone {row["stone"]} {row["at"]}'


def judge(metal: trimesh.Trimesh, stones, karat: int) -> tuple[list[str], list[str]]:
    """(failing, remarks) of the claws of the written metal."""
    claw_set = [i for i, s in enumerate(stones) if getattr(s, 'setting', None) in CLAWS]
    if not claw_set:
        return [], []
    every, failing, said = read(metal, stones), [], []
    floor, row = FLOORS.get(karat, (None, None))
    least = floor or FLOORS[18][0]
    rows = [r for r in every if not r['emerges']]                    # what only shows over metal is no shaft
    thin = [r for r in rows if r['shaft'] < least]
    if thin:
        what = f'claw shaft {min(r["shaft"] for r in thin):.2f} mm, under the {least} mm'
        where = _worst(thin, lambda r: r['shaft'])
        if floor:
            failing.append(f'{what} floor for {karat}k ({row}): {where}')
        else:
            said.append(f'RISKY: {what} of an 18k prong; no row for {karat}k: {where}')
    low = [r for r in rows if least <= r['shaft'] < SHAFT_MM]
    if low:
        said.append(f'claw shaft {min(r["shaft"] for r in low):.2f} mm, under {SHAFT_MM} mm (CD-034): '
                    f'{_worst(low, lambda r: r["shaft"])}')
    share = lambda r: r['notch'] / r['shaft']
    cut = [r for r in rows if r['notch'] is not None and share(r) < NOTCH_SHARE]
    if cut:
        said.append(f'claw notch leaves {100 * min(map(share, cut)):.0f} % of the shaft, under {100 * NOTCH_SHARE:.0f} % '
                    f'(SPB-002): {_worst(cut, share)}')
    hidden = [r for r in every if r['emerges'] and r['shaft'] < max(SHAFT_MM, least)]
    if hidden:
        said.append(f'claw shaft not read: only {min(r["shaft"] for r in hidden):.2f} mm showing over the metal round it: '
                    f'{_worst(hidden, lambda r: r["shaft"])}')
    unread = [i for i in claw_set if sum(r['stone'] == i for r in every) < 2]          # no stone is held by one claw
    if unread:
        said.append(f'claw thickness not read on {len(unread)} claw-set stone{"s" if len(unread) > 1 else ""} '
                    f'(first: stone {unread[0]}): fewer than two claws found beside it')
    return failing, said
