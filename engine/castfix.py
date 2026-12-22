"""Castability repair on the delivered ring: metal added where castability's own checks say a designer would add
it, so a FAIL on a sculpted AI form becomes castable without changing what the customer sees.

Launch gate blocker #6 (CB02, Bulgari Serpenti, issue #135). The AI models each scale as a hollow tile: a 1.8 mm
pavé top over a 0.35–0.5 mm inner sheet, a hairline slit between them. Castability fails it twice:
- thickness: the bottom of the band reads as a solid shank 0.43 mm thick (floor 0.79, Ring008A1 0.93);
- flow: every tile is a mass fed through a thinner neck, 28 hot-spot feeders (most proven: dragon 19).

Two repairs, each run only when its check FAILs and kept only when castability, re-run, is better:
1. `shank_pad`: under the solid-shank floor, balls of the floor's diameter are set on the thin inner sheet
   from the OUTSIDE (tangent to the finger circle), so the section reaches the floor and the ID does not move.
   They fill the hollow under the scales, which no one sees on the finger.
2. `lattice.widen_necks`: the skeleton's widest-path tree, each neck widened to the mass beyond it
   (analysis/LATTICE_CASTABLE.md: an inner spine through CB02's tiles). Castability feeds by modulus, a rod
   neck feeding a plate mass, so the lattice default (ratio 1.3) leaves CB02 over the limit (21 feeders,
   castability.MAX_FEEDERS 16); the ladder tries ratio 1.3, then 1.0 (neck as thick as the mass: 17), then 0.8. The spine
   also runs along the band, so the finger cylinder is cut back out of every widened candidate.

`fix` never thins anything, never puts metal inside the finger circle or inside `keep_out` (the seats' cutters:
stone, seat, through-hole and the open back under a pavé field, #67: on CB21 the widened spine ran through 191
of 205 pavé seats) and caps the added metal at MAX_GROWTH; the job's verify still measures ID, weight and
castability on the result.
"""
from __future__ import annotations

import math

import numpy as np

import castability as CA

FLOOR_PAD = 1.0          # mm: the solid-shank warn floor (castability THRESHOLDS['shank']['warn'])
PAD_HALF_DEG = 40.0      # castability grades ±30° about the bottom; pad a little wider so the zone edge holds
WIDEN_LADDER = ((1.3, 1.05), (1.0, 1.0), (0.8, 1.0))   # (ratio, margin) for lattice.widen_necks
WIDEN_PITCH = 0.08
MAX_GROWTH = 0.25        # added metal at most 25 % of the volume
BORE_TOL = 0.01          # mm: the finger ID may not shrink by more than this
REPAIRABLE = {'thickness', 'flow'}


def _man(mesh):
    import manifold3d as m3d
    if isinstance(mesh, m3d.Manifold):
        return mesh
    return m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                                 tri_verts=np.asarray(mesh.faces, np.uint32)))


def _tri(man):
    import trimesh
    m = man.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3].astype(float), np.asarray(m.tri_verts), process=False)


def analyse(man, kind='ring'):
    m = man.to_mesh()
    tris = np.asarray(m.vert_properties)[:, :3][np.asarray(m.tri_verts)].astype(np.float64)
    return CA.analyse(tris, kind=kind, scale=1.0)


def summary(rep) -> dict:
    ck = rep.get('checks', {})
    sh = ck.get('thickness', {}).get('shank') or {}
    fl = ck.get('flow', {})
    return {'verdict': rep.get('verdict'), 'checks': {k: v.get('verdict') for k, v in ck.items()},
            'shank_mm': sh.get('thickness_mm'), 'hot_feeders': fl.get('hot_spot_sprues_max_per_part'),
            'hot_feeder_limit': fl.get('hot_feeder_limit')}


def _fails(rep) -> set:
    return {k for k, v in rep.get('checks', {}).items() if v.get('verdict') == 'fail'}


def _frame(F):
    ring = CA.ring_frame(F['P'])
    return ring


def shank_pad(man, F, rep, floor=FLOOR_PAD, half_deg=PAD_HALF_DEG):
    """Balls of Ø `floor` on every inner-surface sample of the bottom sector whose local thickness is under
    `floor`, each centred `floor`/2 outside the sample along the radial direction: tangent to the finger circle
    from outside. Returns (manifold, report)."""
    import manifold3d as m3d
    sh = rep['checks']['thickness'].get('shank') or {}
    ring = _frame(F)
    if ring is None or not sh:
        return man, {'balls': 0, 'reason': 'no shank found'}
    ax, c2, r_in = ring
    o = [i for i in range(3) if i != ax]
    P, N, T = F['P'], F['N'], F['T']
    u, w = P[:, o[0]] - c2[0], P[:, o[1]] - c2[1]
    r = np.hypot(u, w)
    dth = np.angle(np.exp(1j * (np.arctan2(w, u) - math.radians(sh['bottom_direction_deg']))))
    rad = np.zeros_like(P)
    rad[:, o[0]], rad[:, o[1]] = u / np.maximum(r, 1e-9), w / np.maximum(r, 1e-9)
    thin = ((np.abs(dth) <= math.radians(half_deg)) & (r < r_in + 0.4)
            & (np.einsum('ij,ij->i', N, rad) < -0.5) & (T < floor))
    if not thin.any():
        return man, {'balls': 0, 'reason': 'no thin inner sheet'}
    C = P[thin] + rad[thin] * (floor / 2 + 0.01)
    key = np.floor(C / (floor / 4)).astype(np.int64)          # overlapping balls: a smooth fill, not beads
    _, first = np.unique(key, axis=0, return_index=True)
    ball = m3d.Manifold.sphere(floor / 2 / math.cos(math.pi / 16), 16)   # inscribed Ø = floor
    balls = [ball.translate(list(c)) for c in C[first]]
    out = m3d.Manifold.batch_boolean([man] + balls, m3d.OpType.Add)
    return out, {'balls': len(balls), 'thin_samples': int(thin.sum()),
                 'thin_area_mm2': round(float(F['A'][thin].sum()), 2), 'floor_mm': floor}


def hole_of(man):
    """The finger hole (shank.find_finger_hole: exact axis, centre and inscribed ID), or None."""
    import shank
    try:
        return shank.find_finger_hole(_tri(man))
    except ValueError:
        return None


def finger_cut(man, hole):
    """man minus the finger cylinder: whatever a repair pushed inside the finger circle is cut back to it."""
    import manifold3d as m3d
    a = np.asarray(hole.axis, float) / np.linalg.norm(hole.axis)
    u = np.cross(a, [1.0, 0, 0] if abs(a[0]) < 0.9 else [0, 1.0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    bb = np.array(man.bounding_box())
    h = float(np.linalg.norm(bb[3:] - bb[:3])) + 10
    r = hole.id_mm / 2
    cyl = m3d.Manifold.cylinder(h, r, r, 256).translate([0, 0, -h / 2])
    M = np.c_[u, v, a, np.asarray(hole.center, float)]          # 3 × 4: local z → the finger axis
    return man - cyl.transform(M.tolist())


def keep_clear(cur, cand, keep_out):
    """cand with only the metal it ADDED to cur cut back out of keep_out: the beads and prongs a setting adds
    after its cutters lie inside them, so the candidate itself is never cut there."""
    return cur + ((cand - cur) - keep_out)


def not_repairable(fails) -> str:
    return f"fails {sorted(fails - REPAIRABLE)}: not repairable by added metal"


def _better(new, old) -> bool:
    """new fails strictly fewer checks, and no check that passed or warned now fails."""
    fn, fo = _fails(new), _fails(old)
    return fn < fo


def fix(mesh, max_growth=MAX_GROWTH, keep_out=None, kind='ring'):
    """mesh (trimesh, mm, a ring) → (mesh, report). Unchanged unless castability FAILs on thickness and/or
    flow, whatever else fails beside them (the verdict stays "fail" then, `reason` names it); each repair is kept only if castability, re-run, is better and the finger circle holds.
    keep_out: a manifold3d.Manifold (or None) of space the added metal may not enter: the built seats' cutters.
    kind: castability's piece kind ('ring', or None for a pendant / earring: no shank, no finger hole)."""
    import lattice as L
    man = _man(mesh)
    v0 = man.volume()
    rep0, F0 = analyse(man, kind)
    out = {'before': summary(rep0), 'steps': []}
    fails = _fails(rep0)
    if not fails:
        out.update(changed=False, after=out['before'], verdict='pass', reason='castability does not fail')
        return mesh, out
    if not fails & REPAIRABLE:
        out.update(changed=False, after=out['before'], verdict='fail',
                   reason=not_repairable(fails))
        return mesh, out
    hole0 = hole_of(man) if kind == 'ring' else None
    cur, rep, F = man, rep0, F0

    def accept(cand, name, srep):
        nonlocal cur, rep, F
        r2, F2 = analyse(cand, kind)
        h2 = hole_of(cand) if hole0 is not None else None
        b2 = None if h2 is None else round(h2.id_mm, 4)
        ok_bore = hole0 is None or (b2 is not None and b2 >= hole0.id_mm - BORE_TOL)
        ok_vol = cand.volume() <= v0 * (1 + max_growth)
        kept = _better(r2, rep) and ok_bore and ok_vol
        out['steps'].append({'step': name, **srep, 'castability': summary(r2), 'id_mm': b2,
                             'volume_mm3': round(cand.volume(), 2), 'kept': bool(kept)})
        if kept:
            cur, rep, F = cand, r2, F2
        return kept

    sh = rep.get('checks', {}).get('thickness', {}).get('shank') or {}
    if 'thickness' in fails and sh.get('verdict') == 'fail':
        cand, srep = shank_pad(cur, F, rep)
        if srep['balls'] and hole0 is not None:
            cand = finger_cut(cand, hole0)   # the 16-gon balls graze the circle by facet error
        if srep['balls'] and keep_out is not None:
            cand = keep_clear(cur, cand, keep_out)
        if srep['balls']:
            accept(cand, 'shank_pad', srep)
    if 'flow' in _fails(rep):
        for ratio, margin in WIDEN_LADDER:
            cand, srep = L.widen_necks(cur, pitch=WIDEN_PITCH, ratio=ratio, margin=margin)
            srep = {k: v for k, v in srep.items() if k != 'pitch'} | {'ratio': ratio, 'margin': margin}
            if not srep.get('nodes_widened'):
                continue
            if hole0 is not None:   # the spine runs along the band too: keep the finger circle clear
                cand = finger_cut(cand, hole0)
            if keep_out is not None:   # and never through a seat or the open back under the pavé
                cand = keep_clear(cur, cand, keep_out)
            if accept(cand, 'widen_necks', srep):
                break
    changed = cur is not man
    out.update(changed=changed, after=summary(rep), added_mm3=round(cur.volume() - v0, 2),
               added_pct=round(100 * (cur.volume() - v0) / v0, 1))
    out['verdict'] = 'pass' if not _fails(rep) else 'fail'
    if _fails(rep) - REPAIRABLE:
        out['reason'] = not_repairable(_fails(rep))
    return (_tri(cur) if changed else mesh), out
