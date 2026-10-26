"""Issue #73 items 3–4: a head whose FORM the AI got wrong is rebuilt: an openwork dome on a fitted envelope with
the photo's cell pattern (engine/envelope.py, CB11), stacked petal layers as parametric blades with a castable gap
(engine/petals.py, CB09). Cached meshes only (no Tripo spend; the blind holdout targets are
never opened).

usage: uv run python analysis/lattice_castable/regen.py <data dir> <out dir> [piece ...]

<data dir> holds eval/<id>_repaired.stl and photos/<id>.png, as for run.py (tools/bench_complex.py evaluate on
release bench-complex-v1). Per piece: the ring's canonical frame (envelope.bore_frame), the AI
footprint on the base plane, a sweep (CB11 cap heights, CB09 the upper ring's rise) scored by the photo
silhouette (judge.silhouette_match), the head rebuilt at the best value and fused onto the AI shank, then castability (engine/castability.py), the gauge
census and the calibrated judge sheet. Results: <out>/<id>_regen.json, <id>_regen.stl, <id>_regen_sheet.jpg,
<id>_regen_compare.jpg.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'engine'), str(ROOT / 'tools'), str(ROOT / 'analysis' / 'complex'),
                str(ROOT / 'analysis' / 'lattice_castable')]

import math  # noqa: E402

import manifold3d as m3d  # noqa: E402

import envelope as E  # noqa: E402
import petals as P  # noqa: E402
import seats  # noqa: E402
import surface_pave as SP  # noqa: E402
from run import BENCH, cast, census, compare_sheet, fix, shape  # noqa: E402

# Recorded readings (vision by the building session from the bench-complex-v1 input photo, zoomed on the dome's
# centre; see LATTICE_CASTABLE.md §Regeneration):
# - the net and its holes counted rim to rim along the dome's length and across its width. CB11's holes sit in
#   aligned rows and columns (bars along and across the dome; the "diamond" look of the first reading is the
#   bright-cut twist of each bar), ~13 per row, ~11 rows;
# - band_under: whether the shank runs on under the head (CB11's split shank ends on the dome's rim: no);
# - y0: the dome's widest section on the AI mesh in the bore frame (envelope.bore_frame, mm, at the bench's nominal
#   23 mm scale). The cap is cut by the band's outer cylinder, so its ends ride over the finger.
READINGS = {
    'CB11': {'kind': 'ring', 'pattern': 'grid', 'holes_along': 11, 'holes_across': 13, 'skew_deg': 0.0,
             'profile': 'brightcut', 'rim': 'plain round rim', 'band_under': False, 'y0': 8.0,
             'heights': [5.0, 6.0, 7.0, 8.0]},
    # CB09 (item 4, first pass, PR #187: two rings of eight blades, rise swept) was judged PARTIAL; issue #190
    # replaced its reading with the one below (the first reading stays in git history and judgments.json).
    # CB09 (issue #190): re-read by the building session on the bench-complex-v1 input photo, zoomed on the flower
    # (builder-a, 2026-10-21). FIVE upper petals (pointing ≈ up, right, lower right, lower left, left) over FIVE
    # back petals showing between them (turned half a petal, 36°). Both rings lie nearly flat: the upper
    # petals face the camera with little foreshortening (rise ≈ 8–12°); the back petals show only their outer
    # halves. A petal's widest point is ≈ 0.38 × the flower's radius (190 px of a 500 px radius); the rim is a
    # thin polished line (≈ 0.3 of 9.5 mm). The upper petals reach ≈ 0.95 × as far as the back ones. Every
    # petal is pavé right up to the rim, about 3 stones across at the widest, i.e. ≈ 0.27 × the petal's width
    # (0.8 on the 2.65 mm field inside the rim at the fitted size; run 39534379977 at 1.0 set only 3–6 per petal). Centre: a round brilliant
    # ≈ 0.12 × the flower's diameter (2.3 of 19 mm) in six claws (as the bench reading), ringed by FIVE bezel-set melee (≈ 1.3) at the
    # bases of the back petals, i.e. between the upper petals; pavé between the bezels. The flower leans off
    # the band toward a leaf: its frame is fitted on the AI mesh (petals.fit_flower), not centred.
    # CB09 re-read (issue #223, builder-b, 2026-10-21, on the 1376 px bench-complex-v1 input photo, pixel-measured):
    # - flower: the five upper petal tips at 414, 423, 416, 420 px from the centre stone (back petals ≈ 398), so
    #   a tip radius of ≈ 418 px; the centre stone's girdle spans 97 px (both axes). Centre Ø / flower Ø = 0.116,
    #   at the build's tip radius, not a fixed 2.3 mm: the flower's size is swept, the stone follows it.
    # - bezel melee: 54–55 px stones, 0.066 of the flower's Ø, their centres ≈ 115 px out (0.275 R).
    # - pavé (the upper petal pointing up, zoomed 2×): TWO staggered stones across at the widest, not three; the
    #   field there is ≈ 150 px across inside the rim, and the stones grade from 65–67 px mid-petal (0.45 × the
    #   field's width) to 52–57 px toward the tip and 45–55 px at the base: 1.0–1.4 mm at the build's scale. The
    #   ladder (0.8, 1.0, 1.2) with petals.GRADE's 0.46 × the field's local width reproduces that grading.
    # - leaves (item 3): TWO leaves (lower left, right), each paved on both halves of a polished midrib from the
    #   stalk to the tip; leaf stones 35–45 px (0.75–0.95 mm at 0.021 mm/px), smaller than the petals', about
    #   40 per leaf in view: leaf_mm 0.8, with surface_pave's smaller fill.
    #   The AI mesh has both: one outside the flower's cut on the head side (7.7 × 4.0 mm up-facing, ≈ 8 × 4.2
    #   in the photo; with its stalk the patch reads 9.9 × 6.9) and one beside the band along the finger (6.4 × 4.1).
    # CB09 re-read (issue #279, builder-a, 2026-10-26, same photo, pixel tips about the centre stone (665, 495)):
    # - the back ring is NOT turned half a petal. Upper tips (765,100) (1072,450) (845,865) (360,700) (305,290), back
    #   tips (565,120) (250,465) (520,855) (995,755) (1015,290): each back tip is 24-34° (mean 27.8°) past the upper tip
    #   before it in the image, not 36°. The photo is the flower's front seen mirrored to the flower frame (a +phase
    #   turns a petal clockwise in the image: probe_rings.py's overlay), so 36 + 8 = 44° in the frame here.
    # - reach: #223's own pixel measure (upper tips 414-423 px, back ≈ 398) puts the UPPER ring out to the tip
    #   radius and the back ring at 0.96 of it; the reading had the two swapped (this session: 417 vs 403 px).
    # - widths 0.36-0.39 × the tip radius on the photo (upper petals right, lower right): width_frac_R 0.38 stands.
    #   The outline gap #226 left (refined IoU 0.839 vs the AI's 0.904) was the back petals showing in the photo's gaps
    #   (outline_gap.py: blue past the outline where the photo has a gap, red beside it), not narrow blades.
    # - probe_rings.py (flower only, refined IoU): offset 36 best 0.854 (phase 10.5), 44 → 0.878 (phase −4), 40 → 0.871,
    #   48 → 0.886; the photo's pixel reading (44) is used, not the silhouette's best.
    'CB09': {'kind': 'ring', 'build': 'lotus', 'band_under': True,
             # reach (#279): the upper ring (second) reaches the tip radius and the back ring 0.96 of it, as the
             # pixel measures say (upper tips 414-423 px, back ≈ 398-403 px). #190/#223 had the two swapped. Probe
             # (probe_rings.py, refined IoU before pavé, phase 10.5): scale 1.0 0.854 → 0.853, 1.05 0.849 → 0.870,
             # 1.1 0.857 → 0.864; widths 0.42 × R read 0.866 against 0.38's 0.870 (the photo's 0.36-0.39 confirmed).
             # phase (#279): the back ring at 44°, not 36° (the pixel tips above)
             'rings': [{'count': 5, 'tilt_deg': 10.0, 'phase_deg': 44.0, 'reach': 0.96},
                       {'count': 5, 'tilt_deg': 12.0, 'phase_deg': 0.0, 'reach': 1.0}],
             'width_frac_R': 0.38, 'rim_w': 0.3, 'pave_mm': 0.8, 'pave_ladder': [0.8, 1.0, 1.2],
             'centre_frac_D': 0.116, 'n_prongs': 6, 'bezel_frac_D': 0.066, 'n_bezels': 5, 'bezel_on': 'lower',
             # phase and scale scored by judge.silhouette_refine (#223). Local probe on the cached mesh, refined IoU:
             # phase 0-63 at 9° steps peaks at 9 (0.843; 18 → 0.817, 54 → 0.799), 4.5-13.5 is a 9-12 plateau
             # (0.840-0.845); at phase 9, scale 0.9 → 0.797, 1.0 → 0.843, 1.1 → 0.854, 1.2 → 0.827 (phase 10.5)
             # #279: with the back ring at 44° the best global phase moves down (probe: −4 0.878, 0 0.874, 4 0.875)
             'bezel_sink': 1.0, 'phases': [-8.0, -6.0, -4.0, -2.0, 0.0, 2.0], 'scales': [1.0, 1.05, 1.1, 1.15],
             'sweep_iou': 'refined', 'leaf_mm': 0.8, 'n_leaves': 2},
}


# every mesh here is in the bore frame (canonical: z bore axis, y toward the head, origin on the axis), so every judge
# sheet uses it rather than re-guessing a head direction per mesh (bench_complex.judge_sheet's frame)
RING = (np.eye(3), np.zeros(3))


def canonical(mesh):
    T, info = E.bore_frame(mesh)
    out = mesh.copy()
    out.apply_transform(T)
    return out, info


def overhang(ring, env, band_half, grow=0.5, below=2.5, n=400_000):
    """Leftover AI head (spurs, skirt corners): surface samples more than `grow` mm outside the new cap,
    above y0 − `below`, outside the shank bands (|z| > band half-width). 0 means the head is all rebuilt."""
    v = np.asarray(ring.sample(n, seed=0))
    ell = (v[:, 0] / (env.a + grow)) ** 2 + ((v[:, 1] - env.y0) / (env.h + grow)) ** 2 + (v[:, 2] / (env.c + grow)) ** 2
    hit = (v[:, 1] > env.y0 - below) & (ell > 1.0) & (np.abs(v[:, 2] - env.z0) > band_half)
    return {'samples': int(hit.sum()), 'area_mm2': round(float(hit.mean() * ring.area), 2)}


def lotus(R, rd, upper_tilt):
    """The flower for a footprint radius R (engine/petals.py), axis +z, base plane z = 0."""
    hub_r = max(1.5, rd['hub_frac'] * R)
    r0 = 0.6 * hub_r
    rings = []
    L1 = None
    for i, spec in enumerate(rd['rings']):
        tilt = spec['tilt_deg'] if i == 0 else upper_tilt
        L = (R - r0) / math.cos(math.radians(tilt)) if L1 is None else L1 * spec.get('scale', 1.0)
        L1 = L1 or L
        # neighbouring blades just touch at mid-length (a lotus ring has no gaps seen from above)
        W = max(2 * P.RIM['width'] + 0.8, 2 * math.pi * (r0 + 0.5 * L * math.cos(math.radians(tilt))) / spec['count'])
        rings.append(P.Ring(spec['count'], L, W, tilt_deg=tilt, phase_deg=spec['phase_deg'], r0=r0))
    return P.flower(rings, hub_r=hub_r)


def head_cap(ai, frame, rd):
    """CB11: the cap envelope, its height swept against the photo (returns the env and a builder)."""
    env = E.fit_footprint(ai, rd['y0'], centred=True)
    env.clip_r = frame['band_outer_mm'] + 0.05

    def build(h):
        e = E.CapEnvelope(env.a, env.c, h, env.y0, env.x0, env.z0, env.clip_r)
        dome, rep = E.lattice_dome(e, rd['holes_along'], rd['holes_across'], pattern=rd['pattern'],
                                   skew_deg=rd['skew_deg'], profile=rd['profile'])
        ring, frep = E.replace_head(ai, dome, e, band_under=rd['band_under'])
        return ring, rep, frep
    return env, build, rd['heights']


def head_petals(ai, frame, rd):
    """CB09: the flower stands on the band's top (sunk 0.2 so its lower petals fuse there); everything the AI
    put outside the band within the footprint goes, down to a third of the band's radius (its flattened
    petal plates droop over the band's sides)."""
    r_out = frame['band_outer_mm']
    fp = E.fit_footprint(ai, r_out + 0.3, centred=True)
    R = 0.5 * (fp.a + fp.c)
    y0 = 0.35 * r_out
    env = E.CapEnvelope(R, R, fp.h, y0=y0, clip_r=r_out + 0.05)

    def build(t):
        man, rep = lotus(R, rd, t)
        man = man.rotate([-90, 0, 0]).translate([0, r_out - 0.2 - y0, 0])  # +z → +y, onto the band
        ring, frep = E.replace_head(ai, seats.manifold_to_trimesh(man), env, band_under=rd['band_under'])
        return ring, rep, frep
    return env, build, rd['upper_tilts']


def lotus_rings(R, rd, phase):
    """The reading's rings for a tip radius R; phase turns the whole flower (the reading's phases are relative)."""
    import recommend as RC
    # sizes from the photo's ratios to the flower's diameter at this tip radius (#223); centre_mm / bezel_mm
    # (absolute) are the older reading's form
    centre = RC.snap_stone('round', rd['centre_frac_D'] * 2 * R if 'centre_frac_D' in rd else rd['centre_mm'])['width']
    bezel = RC.snap_stone('round', rd['bezel_frac_D'] * 2 * R if 'bezel_frac_D' in rd else rd['bezel_mm'])['width']
    lay = P.centre_layout(centre, bezel, rd['n_prongs'])
    hub_r = lay['hub_r']
    r0 = 0.6 * hub_r
    rings = []
    for spec in rd['rings']:
        t = math.radians(spec['tilt_deg'])
        L = (spec['reach'] * R - r0) / math.cos(t)
        rings.append(P.Ring(spec['count'], L, rd['width_frac_R'] * R, tilt_deg=spec['tilt_deg'],
                            phase_deg=spec['phase_deg'] + phase, r0=r0, rim_w=rd['rim_w']))
    return rings, lay, centre, bezel


def head_lotus(ai, frame, rd):
    """CB09 (issue #190): the flower's own frame fitted on the AI mesh (axis, base centre, tip radius), the
    reading's rings built there on a flush hub with a stem down into the band, and only the flower's
    cylinder cut from the AI, so the leaves and the shank stay. The sweep turns the flower (phase, scored
    by the photo silhouette); the pavé per blade and the centre are added to the chosen build only."""
    r_out = frame['band_outer_mm']
    pts = np.asarray(ai.sample(400_000, return_index=False, seed=0))
    fit = P.fit_flower(pts, r_out)
    T = P.flower_frame(fit)
    R = fit['R']
    info = {'fit': {k: (np.round(v, 3).tolist() if isinstance(v, np.ndarray) else round(float(v), 3))
                    for k, v in fit.items()}}

    class Env:
        def to_json(self):
            return info

    def flower_at(phase, stones, R):
        rings, lay, centre, bezel = lotus_rings(R, rd, phase)
        man, rep = P.flower(rings, hub_r=lay['hub_r'], flush=True)
        # the stem: the hub's core runs down the axis until it is inside the band
        o, n = T[:3, 3], T[:3, 2]
        ts = np.linspace(0, 20, 401)
        q = o[None] - ts[:, None] * n[None]
        inside = np.hypot(q[:, 0], q[:, 1]) < r_out - 0.5
        depth = float(ts[np.argmax(inside)]) if inside.any() else 3.0
        stem_r = 0.6 * lay['hub_r']
        man = man + m3d.Manifold.cylinder(depth + 0.6, stem_r, stem_r, 64).translate([0, 0, -depth - 0.6])
        rep['stem'] = {'depth_mm': round(depth, 3), 'r_mm': round(stem_r, 3)}
        if stones:
            ko_phase = rd['rings'][0 if rd['bezel_on'] == 'lower' else 1]['phase_deg'] + phase
            sts, rows = P.pave_blades(seats.manifold_to_trimesh(man), rings, lay['hub_r'],
                                      RC_snap(rd['pave_mm']), keep_out=P.centre_keep_out(lay, rd['n_bezels'], ko_phase),
                                      ladder=rd.get('pave_ladder'))
            top = np.eye(4)
            top[2, 3] = rep['hub_top']
            cs, crep = P.centre_settings(top, centre, bezel, rd['n_bezels'], ko_phase, rd['n_prongs'],
                                         bezel_sink=rd['bezel_sink'])
            man, chips = SP.apply(man, sts + cs)
            rep.update(blades=rows, pave_stones=sum(r['stones'] for r in rows), centre=crep, chips=chips,
                       stones=sum(r['stones'] for r in rows) + 1 + rd['n_bezels'],
                       settings=sts + cs)
        return man, rep

    def build(phase, stones=False, scale=1.0):
        Rs = R * scale
        man, rep = flower_at(phase, stones, Rs)
        rep['tip_r_mm'] = round(Rs, 3)
        placed = man.transform(T[:3, :])
        # cut: the flower's cylinder from 1 mm under its base up, sparing the band (the shank runs under it). Its
        # radius covers the AI's own flower too (fit R is its 99th percentile): a cut at a smaller new flower's
        # radius left the AI's petal tips as sliced slivers under the fail floor (runs 39533490728/39534379977)
        rc = max(Rs, AI_REACH * R) + 0.4
        rep['cut_r_mm'] = round(rc, 3)
        cyl = m3d.Manifold.cylinder(fit['height'] + 14, rc, rc, 128).translate([0, 0, -1.0])
        cut = cyl.transform(T[:3, :])
        if rd['band_under']:
            cut = cut - m3d.Manifold.cylinder(60, r_out + 0.05, r_out + 0.05, 192).translate([0, 0, -30])
        body = seats.trimesh_to_manifold(ai) - cut
        if stones:  # the petals' seat cups, in the ring frame, kept out of the gauge chain (#279)
            rep['seat_keep_out'] = keep_out(rep.get('settings', []), T)
        if stones and rd.get('leaf_mm'):
            body, rep['leaves'] = pave_leaves(body, T, rc, r_out, rd)
            rep['seat_keep_out'] += rep['leaves'].pop('keep_out')
        fused = body + placed
        parts = sorted(fused.decompose(), key=lambda p: -p.volume())
        dropped = float(sum(p.volume() for p in parts[1:]))
        frep = {'ai_removed_mm3': round(seats.trimesh_to_manifold(ai).volume() - body.volume(), 2),
                'flower_mm3': round(placed.volume(), 2), 'chips_dropped': len(parts) - 1,
                'dropped_mm3': round(dropped, 2), 'bodies': 1, 'genus': int(parts[0].genus()),
                'band_half_width_mm': 0.0}
        if dropped > 0.25 * fused.volume():
            raise ValueError(f'the flower did not fuse: {len(parts)} bodies, {dropped:.1f} mm³ apart')
        if 'leaves' in rep:
            rep['stones'] += rep['leaves']['stones']
        rep.pop('settings', None)  # Setting objects: the stones are in the counts and the 3DM, not the json
        rep['flower_to_ring'] = np.round(T, 5).tolist()
        # the pavé booleans can leave a zero-volume flap (a back-to-back triangle pair hanging on one edge), which
        # castability reads as a closed shell nested in the solid and a sealed micro-cavity (run 39553096787,
        # #223); simplify at 0.1 µm drops it and moves the volume by < 0.001 mm³, the genus not at all
        body = parts[0].simplify(SLIVER_MM)
        frep['simplified_mm3'] = round(parts[0].volume() - body.volume(), 5)
        return seats.manifold_to_trimesh(body), rep, frep

    return Env(), build, rd['phases']


def pave_leaves(body, T, rc, r_out, rd):
    """Item 3 of #223: the AI leaves' melted bumps rebuilt as cut pavé (petals.leaf_fields / pave_leaves). A leaf
    is up-facing (the flower's axis) surface outside the band and outside the flower's cut cylinder. The band is
    a slab of its own width along the finger (measured under the finger), not an endless cylinder: CB09's second
    leaf hangs beside the band along the finger and was left out by the cylinder (run 39561964016)."""
    o, R3 = T[:3, 3], T[:3, :3]
    tm = seats.manifold_to_trimesh(body)
    q = np.asarray(tm.sample(200_000, seed=0))
    low = (q[:, 1] < -3) & (np.hypot(q[:, 0], q[:, 1]) < r_out + 0.3)
    zlo, zhi = np.percentile(q[low, 2], [0.5, 99.5])

    def keep(p):
        loc = (p - o) @ R3
        off_flower = (np.hypot(loc[:, 0], loc[:, 1]) > rc + 0.3) | (loc[:, 2] < -1.3)
        band = (np.hypot(p[:, 0], p[:, 1]) < r_out + 0.3) & (p[:, 2] > zlo - 0.3) & (p[:, 2] < zhi + 0.3)
        return off_flower & ~band

    leaves = P.leaf_fields(tm, keep, T[:3, 2])
    sts, rows = P.pave_leaves(tm, leaves[:rd.get('n_leaves', 2)], T[:3, 2], RC_snap(rd['leaf_mm']))
    man, chips = SP.apply(body, sts)
    # each leaf's seat centres, for the pit count along the leaf's own facing (run(): pave_seats); dropped from the json
    seat_xyz = [np.array([f[:3, 3] for f in st.meta['seat_frames']]) for st in sts]
    return man, {'found': len(leaves), 'rows': rows, 'stones': sum(r['stones'] for r in rows), 'chips': chips,
                 'seat_xyz': seat_xyz, 'keep_out': keep_out(sts, np.eye(4))}


SEAT_CUP = 0.37  # × D: a seat's cone rim from its centre, kept out of enforce_gauges / pad_thin (#223's hint, #279)


def keep_out(settings, T):
    """[x, y, z, r] per pavé seat of `settings` (surface_pave meta: seat_frames, sizes), moved by T (4 × 4) into the
    ring frame: the cups run.fix must not pad or wire (a pad fills or splits the seat)."""
    rows = []
    for st in settings:
        m = getattr(st, 'meta', None) or {}
        for f, d in zip(m.get('seat_frames', []), m.get('sizes', [])):
            c = T[:3, :3] @ np.asarray(f)[:3, 3] + T[:3, 3]
            rows.append([*map(float, c), SEAT_CUP * float(d)])
    return rows


LEAF_PIT_REACH = 1.0  # mm from a leaf seat's centre: its whole pit (cone rim 0.37 × D, the beads) and no more


def leaf_facing(xyz, up, min_spread=0.05):
    """Facing of a paved leaf: the normal of the best plane through its seat centres, turned to `up` (the
    flower's axis); `up` itself when the seats run in one row (second spread < min_spread × the first)."""
    x = np.asarray(xyz, float)
    up = np.asarray(up, float) / np.linalg.norm(up)
    if len(x) < 4:
        return up
    _, sv, vt = np.linalg.svd(x - x.mean(0), full_matrices=False)
    if sv[1] < min_spread * sv[0]:
        return up
    n = vt[2]
    return n if n @ up >= 0 else -n


SLIVER_MM = 1e-4  # simplify tolerance for the fused lotus (flaps from the pavé booleans)
AI_REACH = 1.1  # the AI flower's petal tips reach past its 99th-percentile radius by up to ≈ 10 %


def RC_snap(d):
    import recommend as RC
    return RC.snap_stone('round', d)['width']


def run(cid, data, out):
    import bench_complex as B
    rd = READINGS[cid]
    t0 = time.time()
    src = data / 'eval' / f'{cid}_repaired.stl'
    ai, frame = canonical(trimesh.load(src, force='mesh'))
    photo = B.photo_of(data, cid)
    head = {'petals': head_petals, 'lotus': head_lotus}.get(rd.get('build'), head_cap)
    env, build, sweep = head(ai, frame, rd)
    res = {'piece': cid, 'reading': rd, 'frame': frame, 'ai_envelope': env.to_json(), 'before': cast(src, rd['kind'])}
    res['before'].update(shape(seats.trimesh_to_manifold(ai)))
    builds = {}

    # the sweeps score the bank's IoU, or for a reading with 'sweep_iou': 'refined' judge.silhouette_refine's: CB09's
    # photo pose is ≈ 14° from the bank's nearest, where the bank picked the flower's phase 18° and the refined search
    # 9° (0.817 vs 0.843, #223)
    refined = rd.get('sweep_iou') == 'refined'

    def sweep_iou(info):
        return info['silhouette_refined']['iou'] if refined else info['silhouette']['iou']

    def score(v):
        builds[v] = build(v)
        info = B.judge_sheet(builds[v][0], photo, out / f'{cid}_s{v:g}_sheet.jpg', f'{cid} regenerated, sweep {v:g}', frame=RING,
                             refine=refined)
        print(f'{cid} sweep {v:g}: silhouette IoU {sweep_iou(info):.4f}', flush=True)
        return sweep_iou(info)

    v, rows = E.choose_height(score, sweep)
    res['sweep'] = [{'value': r[0], 'silhouette_iou': round(r[1], 4)} for r in rows]
    ring, res['head'], res['fuse'] = builds[v]
    if rd.get('build') == 'lotus':
        # tie-break on the flower's size: the fitted tip radius is the AI's, and the AI's flower is small
        # against its leaves; ties go to the smaller (lighter) flower
        scaled = {1.0: builds[v]}

        def score_scale(x):
            if x not in scaled:
                scaled[x] = build(v, scale=x)
            info = B.judge_sheet(scaled[x][0], photo, out / f'{cid}_x{x:g}_sheet.jpg', f'{cid} regenerated, scale {x:g}', frame=RING,
                                 refine=refined)
            print(f'{cid} scale {x:g}: silhouette IoU {sweep_iou(info):.4f}', flush=True)
            return sweep_iou(info)

        x, srows = E.choose_height(score_scale, rd['scales'])
        res['scale_sweep'] = [{'value': r[0], 'silhouette_iou': round(r[1], 4)} for r in srows]
        res['scale'] = x
        # the pavé and the centre go on the chosen build only
        ring, res['head'], res['fuse'] = build(v, stones=True, scale=x)
    res['chosen'] = v
    raw = seats.trimesh_to_manifold(ring)
    seats.manifold_to_trimesh(raw).export(out / f'{cid}_regen_raw.stl')
    res['regen_raw'] = cast(out / f'{cid}_regen_raw.stl', rd['kind'], solid=raw)
    # then #115's gauge chain, as on every lattice piece: the AI shank's thin spots and any sliver where a bar
    # or blade meets the rim at a shallow angle are raised to their class
    # the main body only: booleans on a multi-million-triangle AI mesh leave zero-volume shells, which
    # castability reads as nested shells and debris (CB09, #190)
    body = max(seats.trimesh_to_manifold(ring).decompose(), key=lambda p: p.volume())
    ko = res['head'].pop('seat_keep_out', None)
    res['seat_keep_out'] = None if ko is None else len(ko)
    man, res['steps'], res['after'] = fix(body, BENCH[cid], out, f'{cid}_regen', rd['kind'],
                                          keep_out=np.array(ko) if ko else None)
    man = max(man.decompose(), key=lambda p: p.volume())
    ring = seats.manifold_to_trimesh(man)
    path = out / f'{cid}_regen.stl'
    ring.export(path)
    res['after'].update(shape(man))
    res['census_after'] = census(man)
    if 'envelope' in res['head']:  # a cap head: how much AI head is left outside it
        res['overhang'] = overhang(ring, E.CapEnvelope(**res['head']['envelope']), res['fuse']['band_half_width_mm'])
    compare_sheet(ai, ring, out / f'{cid}_regen_compare.jpg', cid)
    info = B.judge_sheet(ring, photo, out / f'{cid}_regen_sheet.jpg', f'{cid} (head regenerated)', frame=RING,
                         refine=True)
    res['silhouette_iou'] = round(float(info['silhouette']['iou']), 3)
    # the bank's 20° pose steps jitter ±0.01 on sub-0.1 mm changes; the refined pose search is stable to them (#223)
    res['silhouette_refined'] = info['silhouette_refined']
    import judge as J  # the pavé seat floor (#188): seat pits measured vs the bench reading's seat-set stones
    spts = J.sample_surface(ring, J.SEAT_POINTS, 0)[0]
    seat = J.pave_seat_layout(spts)
    bench = json.loads((ROOT / 'analysis' / 'bench_complex' / 'readings.json').read_text())['readings']
    stones = bench.get(cid, {}).get('design_spec', {}).get('stones', [])
    fm = J.compare_pave_seats(seat, stones) if stones else None
    res['pave_seats'] = {'measured': seat.get('count'), 'field': seat.get('field'),
                         'verdict': None if fm is None else fm.verdict, 'notes': None if fm is None else fm.notes}
    leaf_xyz = [x for x in res['head'].get('leaves', {}).pop('seat_xyz', []) if len(x)]
    if leaf_xyz:
        # the leaves' seats face the flower's way, not the ring's radius, so the ring field sees them obliquely
        # (76 of 122 cut, run 39564148814): each leaf is counted along that facing on the samples within
        # LEAF_PIT_REACH of its seats, and the ring field on the rest, so no seat counts twice (#223)
        from scipy.spatial import cKDTree
        up = np.asarray(res['head']['flower_to_ring'])[:3, 2]
        near = [np.isfinite(cKDTree(x).query(spts, distance_upper_bound=LEAF_PIT_REACH)[0]) for x in leaf_xyz]
        rest = J.pave_seat_layout(spts[~np.any(near, axis=0)])
        # each leaf along its own facing: the normal of its seat centres' best plane (the leaves tilt 30-60° off
        # the flower's axis, which read 17-22 pits for 61 cut seats, run 39585914189); a leaf whose seats run
        # in one row has no plane, so it keeps the flower's axis
        per_leaf = [J.pave_seat_count_along(spts[m], leaf_facing(x, up)) for m, x in zip(near, leaf_xyz)]
        total = {'applicable': True, 'count': rest['count'] + sum(per_leaf), 'field': f"{rest['field']}+leaves"}
        fm2 = J.compare_pave_seats(total, stones) if stones else None
        res['pave_seats'].update(with_leaves={'measured': total['count'], 'rest': rest['count'],
                                              'rest_field': rest['field'], 'leaves': per_leaf,
                                              'verdict': None if fm2 is None else fm2.verdict,
                                              'notes': None if fm2 is None else fm2.notes})
    ai_info = B.judge_sheet(ai, photo, out / f'{cid}_ai_sheet.jpg', f'{cid} (AI)', frame=RING, refine=True)
    res['silhouette_iou_ai'] = round(float(ai_info['silhouette']['iou']), 3)
    res['silhouette_refined_ai'] = ai_info['silhouette_refined']
    res['seconds'] = round(time.time() - t0, 1)
    return res


def main():
    data, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for cid in sys.argv[3:] or list(READINGS):
        res = run(cid, data, out)
        (out / f'{cid}_regen.json').write_text(json.dumps(res, indent=1, default=str))
        print(json.dumps({k: res.get(k) for k in ('piece', 'chosen', 'sweep', 'silhouette_iou', 'overhang',
                                              'silhouette_iou_ai', 'fuse', 'before', 'after', 'seconds')},
                         default=str))


if __name__ == '__main__':
    main()
