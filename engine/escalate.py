"""The internal escalation (founder ledger #50, issue #57): `needs_attention` is never a customer outcome.

When engine/retry.py's base ladder is spent, the job escalates. The escalation strategies live in retry.py
(ESCALATION); the construction they need lives here, reusing the merged modules (nothing is re-implemented):

    regions   region-by-region procedural rebuild on the job's own mesh, one region per attempt:
              surface_pave (engine/surface_pave.py), envelope (engine/envelope.py: an openwork dome the AI got
              wrong, rebuilt from the reading's net), lattice (engine/lattice.py), findings (engine/findings.py).
              pave_dome (engine/pave_dome.py, #231) rebuilds the whole ring of a pavé tile dome the designer's
              way (hollow tiles on a liner), measured on the job's mesh; it owns the pavé, so surface_pave and
              lattice are not run on top of it.
              The shank region is job.py's own `shank_mode='rebuild'` (an exact CadQuery band + the AI head).
    recipes   alternative construction recipes from knowledge/expert/cad_workflow/recipes.yaml: the same piece
              built the way another recipe of its piece type builds it (stone settings → other holders).
    parts     split the Tripo mesh into parts, repair each on its own (each gets its own voxel pitch, so a small
              part keeps its detail), then rejoin them (job.attach_parts closes the gaps).

If the escalation is spent too, the job is `escalated`: the customer sees "your design is being finalized" plus
an ETA and is not charged; the job becomes a regression item and a `follow-up` issue names the failing building
block (follow_up_issue). The web app never shows a failure (web/ENGINE_CONTRACT.md §2).
"""
from __future__ import annotations

import copy
import math
from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np

ENGINE = Path(__file__).resolve().parent
ROOT = ENGINE.parent
RECIPES = ROOT / 'knowledge' / 'expert' / 'cad_workflow' / 'recipes.yaml'
BLOCKS = ROOT / 'knowledge' / 'coverage' / 'building_blocks.yaml'

REGIONS = ('pave_dome', 'channel_band', 'bypass', 'surface_pave', 'envelope', 'lattice', 'shank', 'findings')
# envelope (#146, CB11): the cap's base plane and its height sweep as fractions of the bore radius, from the CB11
# regeneration (analysis/LATTICE_CASTABLE.md: base y0 8.0 and heights 5-8 mm at bore radius 9.28; 6 mm won on IoU)
ENVELOPE_Y0_FRAC = 8.0 / 9.28
ENVELOPE_HEIGHT_FRACS = tuple(h / 9.28 for h in (5.0, 6.0, 7.0, 8.0))
ENVELOPE_ID_TOL_MM = 0.05      # verify's ring_id tolerance
ENVELOPE_GAUGE_PITCH = 0.04     # #115's gauge chain on the AI metal left around the dome (lattice_castable BENCH CB11)
RAIL = {'width': 1.2, 'thick': 1.0}  # hidden rails over the finger: the solid-shank floor (castability 1.0 mm)
RAIL_OVERLAP = 1.5              # mm the rail runs down into the arm it continues
PAVE_SEED_RADIUS_MM = 4.0       # default pavé field radius when the spec gives no field_rel
# a pavé field of this many stones with no field size covers the whole figure (Serpenti scales, a pavé panther, a
# dome), not a patch at the head top: every outward tile is paved (cover_regions)
COVER_MIN_STONES = 40
COVER_MIN_MM2 = 3.0             # a crease-bounded outward patch smaller than this is a rim or a groove wall
COVER_OUTWARD_DEG = 60.0        # outward: face normal within this of the radial direction (away from the finger)
COVER_FINGER_CLEAR_MM = 0.6     # the finger side stays plain (castability's concealed band: r < r_in + 0.6)
COVER_CREASE_DEG = 35.0         # tiles split at the grooves between scales (grow_region's crease)
# an AI figure's scale tiles are hollow sheets with thin grooves between them: the open back and seats at the default
# D/2 + 0.35 from a tile edge left 0.09–0.11 mm webs on CB02 (floor 0.18); solid kept behind the skin and stones
# D/2 + 0.6 from the edge leave the grooves whole
COVER_EDGE_MARGIN_MM = 0.6
COVER_SIZING_ARC_DEG = 100.0    # the bottom of the shank stays plain solid metal (lighten's sculpt arc): through-holes
#                                 there broke CB02's solid shank (0.39 mm, floor 0.79), and at 60° the lower flanks
#                                 still kept 0.09-0.11 mm webs; at 100° none, castability WARN with #232's castfix
LATTICE_SEED_RADIUS_MM = 5.0
ETA_BASE_MIN = 240              # an escalated job: the next engine fix + a regression run (regression.yml)
ETA_PER_BLOCK_MIN = 120


# ---------------------------------------------------------------- regions

class NoRegion(ValueError):
    """The region does not exist on this piece (e.g. findings on a ring): the strategy is unavailable."""


def _pave_groups(spec, rec):
    """(group, recommended entry) of the pavé melee: every stone group set in pavé that is not the one centre."""
    if spec is None or rec is None:
        return []
    return [(g, e) for g, e in zip(spec.stones, rec.stones)
            if g.setting == 'pave' and not (g.role == 'centre' and g.count == 1)]


def _apex(mesh):
    """The head top in the canonical frame (finger axis Y, head +Z): the highest point near the head centre."""
    V = np.asarray(mesh.vertices)
    z0, z1 = V[:, 2].min(), V[:, 2].max()
    top = V[V[:, 2] >= z1 - 0.3 * (z1 - z0)]
    c = (top[:, :2].min(0) + top[:, :2].max(0)) / 2
    near = V[np.linalg.norm(V[:, :2] - c, axis=1) <= 1.5]
    return np.array([c[0], c[1], near[:, 2].max() if len(near) else z1])


def pave_seeds(mesh, group, spec):
    """Seed points of a pavé group on the canonical ring: the head top for fields and clusters, the two
    shoulders (±45° round the finger axis) for rows, lines and eternities."""
    apex = _apex(mesh)
    if group.arrangement in ('row', 'graduated_row', 'line', 'eternity', 'outline'):
        V = np.asarray(mesh.vertices)
        r = float(np.max(np.linalg.norm(V[:, [0, 2]], axis=1)))
        return [np.array([math.sin(a) * r, apex[1], math.cos(a) * r]) for a in (math.radians(45), -math.radians(45))]
    return [apex]


def _field_radius(group, finger_id):
    f = group.field_rel or []
    if f and finger_id:
        return max(1.5, 0.5 * max(f[:2]) * finger_id)
    return PAVE_SEED_RADIUS_MM


def covers_piece(group) -> bool:
    """The pavé field covers the whole figure: many stones and no field size read from the photo."""
    return group.arrangement == 'pave_field' and not group.field_rel and (group.count or 0) >= COVER_MIN_STONES


def cover_regions(mesh, finger_id=None, min_area=COVER_MIN_MM2, crease_deg=COVER_CREASE_DEG):
    """Face masks of the outward tiles of a ring in the canonical frame (finger axis Y, head +Z): faces turned
    away from the finger (within COVER_OUTWARD_DEG of radial), off the finger side and the bottom sizing arc,
    split at creases sharper than `crease_deg` (the grooves between scales, a rim), each at least `min_area` mm2;
    largest first. Each tile keeps surface_pave's polished rim at its border, as on a Serpenti scale or a
    pavedome tile."""
    import scipy.sparse as sps
    from scipy.sparse.csgraph import connected_components
    c, n = mesh.triangles_center, mesh.face_normals
    rad = c * np.array([1.0, 0.0, 1.0])
    r = np.linalg.norm(rad, axis=1)
    u = rad / np.maximum(r, 1e-9)[:, None]
    r_in = finger_id / 2 if finger_id else float(np.percentile(r, 1))
    ok = (np.einsum('ij,ij->i', n, u) > math.cos(math.radians(COVER_OUTWARD_DEG))) & (r > r_in + COVER_FINGER_CLEAR_MM)
    ok &= np.degrees(np.arctan2(np.abs(c[:, 0]), -c[:, 2])) > COVER_SIZING_ARC_DEG / 2   # 0° = shank bottom (head +Z)
    adj = mesh.face_adjacency
    a, b = adj[mesh.face_adjacency_angles < math.radians(crease_deg)].T
    keep = ok[a] & ok[b]
    g = sps.coo_matrix((np.ones(keep.sum()), (a[keep], b[keep])), shape=(len(c), len(c)))
    _, lab = connected_components(g, directed=False)
    area = np.bincount(lab, weights=mesh.area_faces * ok)
    tiles = [i for i in np.argsort(-area) if area[i] >= min_area]
    return [(lab == i) & ok for i in tiles]


def rebuild_pave(mesh, spec, rec, stone_type='diamond', finger_id=None):
    """Melted pavé → real seats, through-holes and beads (surface_pave), one region per pavé group seed, or per
    outward tile when the field covers the whole figure (covers_piece). The centre stone's zone is left alone
    (step_seats owns it). Returns (mesh, settings, report)."""
    import surface_pave as SP
    groups = _pave_groups(spec, rec)
    if not groups:
        raise NoRegion('no pavé group in the design')
    centre = next((e for g, e in zip(spec.stones, rec.stones) if g.role == 'centre' and g.count == 1), None)
    keep_out = float(centre['size']['width']) / 2 + 0.6 if centre else 0.0
    apex, settings, rows = _apex(mesh), [], []
    for g, e in groups:
        d = float(e['size']['width'])
        cover = covers_piece(g)
        masks = cover_regions(mesh, finger_id) if cover else \
            [SP.grow_region(mesh, seed, _field_radius(g, finger_id)) for seed in pave_seeds(mesh, g, spec)]
        seeds = [mesh.triangles_center[m].mean(0) for m in masks] if cover else pave_seeds(mesh, g, spec)
        for seed, mask in zip(seeds, masks):
            if keep_out:
                far = np.linalg.norm(mesh.triangles_center - apex, axis=1) > keep_out
                mask &= far
            if mask.sum() < 20:
                rows.append({'group': g.role, 'seed': np.round(seed, 2).tolist(), 'skipped': 'region too small'})
                continue
            kw = {'back': 'keep', 'margin': d / 2 + COVER_EDGE_MARGIN_MM} if cover else {}
            st = SP.surface_pave(SP.SurfaceRegion(mesh, mask), d, stone_type=stone_type, **kw)
            settings.append(st)
            rows.append({'group': g.role, 'stone_mm': d, 'seed': np.round(seed, 2).tolist(), 'cover': cover,
                         'stones': len(st.stones), 'report': st.meta.get('report')})
    if not settings or not any(s.stones for s in settings):
        raise NoRegion('no pavé region could be packed on this mesh')
    out, dropped = SP.apply(mesh, settings)
    cut = 0.0
    if finger_id and any(r['cover'] for r in rows):
        # a skin or bead on a tile near the bore can reach into the finger hole (CB02: ID 17.32 → 15.79 mm)
        out, cut = cut_finger(out, finger_id)
    return out, settings, {'region': 'surface_pave', 'groups': rows, 'chips_dropped': dropped,
                           'finger_cut_mm3': round(cut, 3)}


def cut_finger(mesh, finger_id):
    """The finger cylinder (canonical frame: axis Y through the origin, Ø finger_id) cut out of the metal.
    Returns (mesh, removed mm3)."""
    import manifold3d as m3d
    import seats
    man = seats.trimesh_to_manifold(mesh)
    h = 4 * float(np.ptp(mesh.vertices, axis=0).max()) + 10.0
    cyl = m3d.Manifold.cylinder(h, finger_id / 2, finger_id / 2, 256, True).rotate([90.0, 0.0, 0.0])
    out = man - cyl
    return seats.manifold_to_trimesh(out), float(man.volume() - out.volume())


def wants_lattice(spec) -> str | None:
    """The lattice pattern the design asks for, or None (openwork, lattice, filigree, scales in the spec)."""
    if spec is None:
        return None
    words = ' '.join([*spec.motifs, *spec.techniques, *spec.styles]).lower()
    if 'scale' in words:
        return 'scales'
    if 'flower' in words:
        return 'flower_of_life'
    if 'diamond' in words or 'harlequin' in words:
        return 'diamond'
    if spec.openwork or any(w in words for w in ('lattice', 'filigree', 'openwork', 'honeycomb', 'mesh')):
        return 'hex'
    return None


def rebuild_lattice(mesh, spec):
    """A melted lattice → wire work at designer gauge (lattice.lattice), on the head-top region, as relief
    (the skin stays; safer to cast than cutting the AI sheet through). Returns (mesh, settings, report)."""
    import lattice as L
    import surface_pave as SP
    pattern = wants_lattice(spec)
    if pattern is None:
        raise NoRegion('no lattice, filigree or openwork in the design')
    mask = SP.grow_region(mesh, _apex(mesh), LATTICE_SEED_RADIUS_MM)
    if mask.sum() < 20:
        raise NoRegion('no lattice region could be grown on this mesh')
    st = L.lattice(SP.SurfaceRegion(mesh, mask), pattern=pattern, mode='relief')
    out, dropped = SP.apply(mesh, [st])
    return out, [st], {'region': 'lattice', 'pattern': pattern, 'report': st.meta.get('report'),
                       'chips_dropped': dropped}


def wants_pave_dome(spec) -> bool:
    """A pavé tile dome (GROUP_figurative "pavedome"): a dome head read as pavé (`head.dome_pave`), or a dome-type
    piece whose stones are set in pavé."""
    piece = getattr(spec, 'piece', None)
    if getattr(piece, 'category', None) != 'ring':
        return False
    if getattr(getattr(spec, 'head', None), 'style', None) == 'head.dome_pave':
        return True
    return 'dome' in (getattr(piece, 'type', None) or '') and any(g.setting == 'pave' for g in spec.stones)


def rebuild_pave_dome(mesh, spec, rec, stone_type='diamond', karat=18, finger_id=None):
    """The whole ring as the designer builds a pavé dome (engine/pave_dome.py): height, width and arc measured on
    the job's mesh (canonical frame), the exact finger size, the pavé melee size from the recommendation (else
    a1's 0.8). Returns (mesh, settings, report)."""
    if not wants_pave_dome(spec):
        raise NoRegion('not a pavé dome')
    if not finger_id:
        raise NoRegion('pave_dome needs the finger ID')
    import lighten as LT
    import pave_dome as PD
    import seats as S
    groups = _pave_groups(spec, rec)
    k = f'{int(karat)}k'
    over = {'stone_d': max(S.snap_stone(float(groups[0][1]['size']['width'])), PD.melee_floor(k))} if groups else {}
    p = PD.params_for(float(finger_id), mesh=mesh, **over)
    man, rep = PD.build(p, k)
    want = sum(int(g.count or 0) for g, _ in groups)
    if want:  # the photo's stone count sizes the melee (a 1.0 read on a 200-stone dome lays 124: #247)
        p = replace(p, stone_d=PD.size_for_count(p, rep, want))
    man, stones, prep = PD.pave(man, p, rep, stone_type)
    st = S.Setting('pave', p.stone_d, stones=[S.StoneSlot(d, f, 'pave', stone_type) for d, f in stones],
                   meta={'report': prep})
    rep.pop('tiles')
    return LT.to_trimesh(man), [st], {'region': 'pave_dome', 'build': rep, 'pave': prep}


def wants_envelope(spec) -> bool:
    """An openwork dome head with its net read on the photo (DesignSpec.net): engine/envelope.py rebuilds it."""
    if spec is None or getattr(spec, 'net', None) is None or not spec.openwork or spec.piece.category != 'ring':
        return False
    head = spec.head.style if getattr(spec, 'head', None) else ''
    return 'dome' in spec.piece.type or 'openwork' in (head or '')


def in_cap(P, env, grow=0.3):
    """Points (n, 3) of envelope.py's ring frame inside the cap's half-ellipsoid grown by `grow` mm (and above its
    base plane less `grow`)."""
    P = np.asarray(P, float)
    ell = ((P[:, 0] - env.x0) / (env.a + grow)) ** 2 + ((P[:, 1] - env.y0) / (env.h + grow)) ** 2 + \
        ((P[:, 2] - env.z0) / (env.c + grow)) ** 2
    return (ell <= 1.0) & (P[:, 1] >= env.y0 - grow)


def arm_rails(ring, R, y_cut, n=300_000):
    """The shank's arms carried over the finger: for each side of the band's mid-plane (a split shank has two arms) a
    rail of RAIL section at the arm's own position along the finger (measured where the arms still run, between 0.3 R
    and y_cut), inner face on the bore, over the opening only: from RAIL_OVERLAP below y_cut (fused into the arm) up
    over the top. envelope.py's frame: z the bore axis, y toward the head. Returns (manifold or None, report)."""
    import manifold3d as m3d
    P = np.asarray(ring.sample(n))
    r = np.hypot(P[:, 0], P[:, 1])
    arm = (P[:, 1] > 0.3 * R) & (P[:, 1] < y_cut) & (r > R - 0.1) & (r < R + 3.0)
    w, t = RAIL['width'], RAIL['thick']
    y_lo = y_cut - RAIL_OVERLAP
    out, rows = None, []
    for side in (1, -1):
        q = arm & (side * P[:, 2] > 0.2)
        if q.sum() < 200:
            continue
        mid = float(np.median(P[q, 2]))
        arc = m3d.Manifold.cylinder(w, R + t, R + t, 192) - m3d.Manifold.cylinder(w + 1, R, R, 192).translate([0, 0, -0.5])
        arc = arc.translate([0, 0, mid - w / 2]) ^ \
            m3d.Manifold.cube([2 * (R + t) + 2, R + t + 1 - y_lo, w + 2]).translate([-(R + t) - 1, y_lo, mid - w / 2 - 1])
        out = arc if out is None else out + arc
        rows.append({'z_mm': round(mid, 2), 'width_mm': w, 'thick_mm': t, 'volume_mm3': round(arc.volume(), 1)})
    return out, rows


def thickness_fails(man) -> bool:
    import castability as CA
    import seats
    rep, _ = CA.analyse(np.asarray(seats.manifold_to_trimesh(man).triangles, np.float64), kind='ring', scale=1.0,
                        solid=man)
    return (rep.get('checks', {}).get('thickness') or {}).get('verdict') == 'fail'


def job_frame(mesh, finger_id):
    """envelope.py's ring frame (z bore axis, y toward the head) from the job's canonical one (finger axis Y, head
    +Z, bore at the origin, scaled to finger_id): known exactly, so it is not re-fitted. envelope.bore_frame's fit
    reads CB11's split shank 7.5° off and R 9.15 for the exact 8.66. Returns (4×4, frame info)."""
    T = np.eye(4)
    T[:3, :3] = [[-1, 0, 0], [0, 0, 1], [0, 1, 0]]  # (x, y, z) → (−x, z, y): a rotation
    R = finger_id / 2
    pts = np.asarray(mesh.sample(200_000)) @ T[:3, :3].T
    rr = np.hypot(pts[:, 0], pts[:, 1])
    # the band's outer radius, read under the bore (opposite the head), where nothing but the band is
    under = (pts[:, 1] < -0.5 * R) & (rr > R - 0.2) & (rr < R + 4.0)
    outer = float(np.percentile(rr[under], 97)) if under.sum() > 50 else R + 1.2
    return T, {'bore_radius_mm': round(R, 3), 'band_outer_mm': round(outer, 3), 'source': 'job frame'}


def rebuild_envelope(mesh, spec, photo_mask=None, finger_id=None):
    """An openwork dome the AI got wrong (CB11: a flat, tilted plate) → the reading's dome and net
    (envelope.lattice_dome), fused in place of the AI head (envelope.replace_head), then #115's gauge chain.
    The cap height is swept against the photo's outline (judge.silhouette_match) when the mask is known.
    mesh: the job's canonical frame (finger axis Y, head +Z, bore at the origin, finger_id when known), returned in
    the same frame. Returns (mesh, settings, report)."""
    import envelope as EN
    import judge as J
    import lattice as L
    import seats
    if not wants_envelope(spec):
        raise NoRegion('no openwork dome with a net reading in the design')
    T, frame = job_frame(mesh, finger_id) if finger_id else EN.bore_frame(mesh)
    ring = mesh.copy()
    ring.apply_transform(T)
    R = frame['bore_radius_mm']
    net = spec.net
    try:
        env = EN.fit_footprint(ring, ENVELOPE_Y0_FRAC * R, centred=getattr(spec, 'symmetry', None) == 'mirror')
    except ValueError as e:
        raise NoRegion(f'no dome head to rebuild: {e}') from e
    env.clip_r = frame['band_outer_mm'] + 0.05
    # a split shank ends on the dome's rim (CB11): nothing the AI left on the finger's top is kept
    shank = getattr(spec, 'shank', None)
    band_under = not (shank and shank.style == 'shank.split')
    builds = {}

    def build(h):
        if h not in builds:
            e = EN.CapEnvelope(env.a, env.c, h, env.y0, env.x0, env.z0, env.clip_r)
            dome, rep = EN.lattice_dome(e, net.holes_along, net.holes_across, pattern=net.pattern,
                                        skew_deg=net.skew_deg, profile=net.profile)
            builds[h] = (*EN.replace_head(ring, dome, e, band_under=band_under), rep)
        return builds[h]
    heights = [round(f * R, 2) for f in ENVELOPE_HEIGHT_FRACS]
    if photo_mask is not None:
        h, rows = EN.choose_height(lambda v: J.silhouette_match(build(v)[0], photo_mask)['iou'], heights)
    else:
        h, rows = heights[1], []
    out, fuse, dome = build(h)
    id_check = None
    if finger_id and not band_under:
        # the dome is cut by the band's OUTER cylinder and the AI head's underside goes with the head, so the finger
        # hole can open on top and the ring loses its ordered size (CB11: ID 18.2 for 17.32). The split shank's own
        # arms then run on over the finger, under the dome, as rails at the exact bore (hidden construction)
        import shank as S

        def size_of(m):
            back = m.copy()
            back.apply_transform(np.linalg.inv(T))
            return round(float(S.measure_id(back)), 3)
        id_check = {'id_mm': size_of(out)}
        if abs(id_check['id_mm'] - finger_id) > ENVELOPE_ID_TOL_MM:
            rails, id_check['rails'] = arm_rails(ring, R, env.y0 - 0.2)
            if rails is not None:
                fused = seats.trimesh_to_manifold(out) + rails
                out = seats.manifold_to_trimesh(max(fused.decompose(), key=lambda p: p.volume()))
                id_check['id_mm_with_rails'] = size_of(out)
    # #115's gauge chain on the AI metal only: the dome is built at the outline class, and re-voxelising its rolled
    # bright-cut strips read them as under-class here and there (CB11: 6375 wires, 981 pad balls, lumpy bars)
    e = EN.CapEnvelope(env.a, env.c, h, env.y0, env.x0, env.z0, env.clip_r)
    man, gauges = L.enforce_gauges(seats.trimesh_to_manifold(out), pitch=ENVELOPE_GAUGE_PITCH, max_class='outline',
                                   region=lambda P: ~in_cap(P, e))
    man = max(man.decompose(), key=lambda p: p.volume())  # booleans on the AI mesh leave zero-volume shells
    pad = {'skipped': 'castability thickness passes without it'}
    if thickness_fails(man):  # the pad pass only when a sliver still fails (a bar meeting the rim at a shallow angle)
        man, pad = L.pad_thin(man)
        man = max(man.decompose(), key=lambda p: p.volume())
    out = seats.manifold_to_trimesh(man)
    out.apply_transform(np.linalg.inv(T))
    return out, [], {'region': 'envelope', 'frame': frame, 'height_mm': h, 'id_check': id_check,
                     'sweep': [{'height_mm': v, 'silhouette_iou': round(i, 4)} for v, i in rows],
                     'dome': {k: dome.get(k) for k in ('envelope', 'holes', 'cell_mm', 'chart_turn_deg')},
                     'fuse': fuse, 'gauges': {k: v for k, v in gauges.items() if not isinstance(v, (list, dict))},
                     'pad_thin': {k: v for k, v in pad.items() if not isinstance(v, (list, dict))}}


def rebuild_findings(mesh, spec, karat=18):
    """Bails, posts, hooks, jump rings and clasps from engine/findings.py. A ring has none."""
    if spec is None or spec.piece.category == 'ring' or not spec.findings:
        raise NoRegion('no findings on this piece')
    import findings as F
    makers = {'bail': F.flat_ring_bail, 'jump_ring': F.jump_ring, 'ear_post': F.ear_post, 'ear_hook': F.french_hook}
    made = [f.type for f in spec.findings if any(k in f.type for k in makers)]
    if not made:
        raise NoRegion(f'no finding builder for {[f.type for f in spec.findings]}')
    # placing a finding needs the piece's attachment point (pendant top, earring back): job.py builds rings only
    raise NoRegion(f'findings {made}: job.py places findings on rings only; non-ring jobs are #90')


def step_regions(mesh, spec, rec, regions, stone_type='diamond', karat=18, finger_id=None, photo_mask=None):
    """job.py step: rebuild each requested region in turn (shank is job.py's own shank_mode). A region that does
    not exist on the piece is skipped with its reason; if none could be rebuilt the step fails, so the attempt
    is honestly no better. Returns ((mesh, gems_settings), report)."""
    done, skipped, settings = [], {}, []
    for r in sorted(regions, key=lambda r: REGIONS.index(r) if r in REGIONS else len(REGIONS)):
        if r == 'shank':
            continue
        if r == 'lattice' and any(d.get('region') == 'envelope' for d in done):
            skipped[r] = 'the envelope rebuilt the head with its net'
            continue
        if 'pave_dome' in regions and r in ('surface_pave', 'lattice') and done:
            skipped[r] = 'the pavé dome rebuild owns the pavé and the openwork'
            continue
        try:
            if r == 'pave_dome':
                mesh, st, rep = rebuild_pave_dome(mesh, spec, rec, stone_type, karat, finger_id)
                settings = []  # the whole ring is new: nothing set before it survives
            elif r == 'channel_band':  # the whole ring: a centre-less channel eternity rebuilt clean (#244)
                import channel_band as CB
                try:
                    mesh, st, rep = CB.rebuild(mesh, spec, rec, finger_id, karat, stone_type)
                except CB.NotChannelBand as e:
                    raise NoRegion(str(e)) from e
            elif r == 'bypass':  # the whole ring: a bypass with jaw-set stones at its ends rebuilt clean (#245)
                import bypass as BP
                try:
                    mesh, st, rep = BP.rebuild(mesh, spec, rec, finger_id, karat, stone_type)
                except BP.NotBypass as e:
                    raise NoRegion(str(e)) from e
                settings = []  # the whole ring is new: the Tripo seats went with it
            elif r == 'surface_pave':
                mesh, st, rep = rebuild_pave(mesh, spec, rec, stone_type, finger_id)
            elif r == 'envelope':
                mesh, st, rep = rebuild_envelope(mesh, spec, photo_mask, finger_id)
            elif r == 'lattice':
                mesh, st, rep = rebuild_lattice(mesh, spec)
            elif r == 'findings':
                mesh, st, rep = rebuild_findings(mesh, spec, karat)
            else:
                raise NoRegion(f'unknown region {r!r}')
            settings += st
            done.append(rep)
        except NoRegion as e:
            skipped[r] = str(e)
    if not done and [r for r in regions if r != 'shank']:
        raise NoRegion(f'no region rebuilt: {skipped}')
    return (mesh, settings), {'rebuilt': done, 'skipped': skipped, 'verdict': 'pass' if done else 'skip',
                              'replaces_ring': any(d.get('region') in ('pave_dome', 'bypass') for d in done)}


def _channel_band(spec) -> bool:
    try:
        import channel_band as CB
    except ImportError:  # pragma: no cover
        return False
    return CB.plan(spec) is not None


def _bypass(spec) -> bool:
    try:
        import bypass as BP
    except ImportError:  # pragma: no cover
        return False
    return BP.plan(spec) is not None


# regions that rebuild a standard construction as clean CAD on the main path, from the job's first attempt
# (founder ledger #52: standard parts are rebuilt, the Tripo mesh is kept only for truly sculpted parts)
MAIN_PATH = ('channel_band', 'bypass')


def main_path_regions(spec) -> list[str]:
    """The regions job.py rebuilds on every attempt, before any escalation: a centre-less channel eternity (#254)
    and a bypass ring with jaw-set ends (#245) are standard constructions, so their first attempt already delivers
    the clean CAD ring."""
    if spec is None:
        return []
    return [r for r, wanted in (('channel_band', _channel_band), ('bypass', _bypass)) if wanted(spec)]


def region_targets(spec) -> list[str]:
    """The regions this design has, in ladder order (shank always: every ring has one)."""
    out = []
    if spec is not None and wants_pave_dome(spec):
        out.append('pave_dome')
    elif spec is not None and _channel_band(spec):
        out.append('channel_band')
    if spec is not None and _bypass(spec):
        out.append('bypass')
    if spec is None or any(g.setting == 'pave' for g in spec.stones):
        out.append('surface_pave')
    if spec is None or wants_envelope(spec):
        out.append('envelope')
    if spec is None or wants_lattice(spec):
        out.append('lattice')
    if spec is None or spec.piece.category == 'ring':
        out.append('shank')
    if spec is None or spec.findings:
        out.append('findings')
    return out


# ---------------------------------------------------------------- alternative recipes

@lru_cache(maxsize=1)
def recipes() -> dict:
    import yaml
    return yaml.safe_load(RECIPES.read_text())['recipes']


# what a recipe changes in the build: the setting family of its stones (stone_policy then picks the holders)
RECIPE_SETTING = {'solitaire': {'centre': 'prong'}, 'halo': {'centre': 'prong', 'halo': 'pave', 'melee': 'pave'},
                  'eternity_band': {'*': 'prong'}, 'pave_band': {'*': 'pave'}, 'signet': {'*': 'bezel'},
                  'cluster': {'*': 'prong'}, 'tennis_bracelet': {'*': 'prong'},
                  'pendant_with_bail': {'centre': 'bezel'}, 'stud_earring': {'*': 'prong'},
                  'drop_earring': {'*': 'bezel'}}
PIECE_OF_CATEGORY = {'ring': 'ring', 'bracelet': 'bracelet', 'pendant': 'pendant', 'necklace': 'pendant',
                     'earring': 'earring_pair'}


def own_recipe(spec) -> str | None:
    t = (spec.piece.type or '').split('.')[-1] if spec is not None else ''
    return t if t in recipes() else None


def alternative_recipes(spec) -> list[str]:
    """The other recipes of the same piece type, in file order (the recipe file is ordered simple → complex),
    excluding the design's own; only those whose build the engine can express (RECIPE_SETTING)."""
    if spec is None:
        return []
    piece = PIECE_OF_CATEGORY.get(spec.piece.category)
    own = own_recipe(spec)
    return [n for n, r in recipes().items() if r.get('piece') == piece and n != own and n in RECIPE_SETTING]


def apply_recipe(spec, name: str):
    """A copy of the DesignSpec built the way recipe `name` builds it: its stone setting families change,
    nothing about the visible form. Stones whose role the recipe doesn't name keep their setting."""
    if name not in RECIPE_SETTING:
        raise ValueError(f'recipe {name!r}: not in {sorted(RECIPE_SETTING)}')
    rule = RECIPE_SETTING[name]
    out = copy.deepcopy(spec)
    for g in out.stones:
        s = rule.get(g.role, rule.get('*'))
        if s:
            g.setting = s
    out.notes = (out.notes + f' [built with recipe {name}]').strip()
    return out


# ---------------------------------------------------------------- split into parts

def split_parts(mesh, slabs: int = 2, overlap_mm: float = 0.6, min_volume_mm3: float = 0.3):
    """The raw mesh in parts: its own shells when it has several real ones, else `slabs` overlapping slabs along
    its longest extent. Returns a list of trimesh parts."""
    comps = [c for c in mesh.split(only_watertight=False) if abs(c.volume) >= min_volume_mm3 or c.area > 1.0]
    if len(comps) >= 2:
        return sorted(comps, key=lambda c: -c.area)
    axis = int(np.argmax(mesh.extents))
    lo, hi = mesh.bounds[0][axis], mesh.bounds[1][axis]
    cuts = np.linspace(lo, hi, slabs + 1)
    parts = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        n = np.zeros(3)
        n[axis] = 1.0
        p = mesh.slice_plane([0, 0, 0] + n * (a - overlap_mm), n, cap=False)
        p = p.slice_plane([0, 0, 0] + n * (b + overlap_mm), -n, cap=False) if p is not None and len(p.faces) else p
        if p is not None and len(p.faces):
            parts.append(p)
    return parts


def repair_by_parts(mesh, floor=True, repair_fn=None):
    """Each part repaired on its own (repair.repair: a small part gets a finer voxel pitch, so it keeps its
    detail instead of melting into its neighbour), then unioned. Returns (mesh, report) like repair.repair."""
    import manifold3d as m3d
    import repair as R
    repair_fn = repair_fn or R.repair
    parts, reps, mans = split_parts(mesh), [], []
    for i, p in enumerate(parts):
        try:
            out, rep = repair_fn(p, floor=floor and i == 0)
        except Exception as e:  # one part that cannot be repaired is dropped, and said so
            reps.append({'part': i, 'faces': len(p.faces), 'error': f'{type(e).__name__}: {e}'[:200]})
            continue
        reps.append({'part': i, 'faces': len(p.faces), 'watertight': rep.get('watertight'),
                     'path': rep.get('path')})
        if rep.get('watertight'):
            mans.append(R.to_manifold(out))
    if not mans:
        raise ValueError('no part could be repaired')
    man = m3d.Manifold.batch_boolean(mans, m3d.OpType.Add) if len(mans) > 1 else mans[0]
    out = R.from_manifold(man)
    return out, {'watertight': R._ok(man), 'path': f'by parts ({len(mans)} of {len(parts)})',
                 'parts': reps, 'floor_sheets': []}


# ---------------------------------------------------------------- follow-up and ETA

CHECK_BLOCKS = {  # a failing verify check → the building-block family most likely behind it
    'stone_seats': ('pave.', 'head.'), 'ring_id': ('shank.',), 'castability': ('lattice.', 'filigree.', 'pave.',
                                                                              'sculpted.', 'shank.'),
    'design_match': ('sculpted.', 'pave.', 'lattice.', 'filigree.', 'engraving.', 'texture.', 'head.'),
    'weight': ('shank.', 'sculpted.'), 'watertight': ('sculpted.', 'openwork.'), 'render_quality': ('piece.',),
}


@lru_cache(maxsize=1)
def building_blocks() -> dict:
    import yaml
    return yaml.safe_load(BLOCKS.read_text())['blocks']


def failing_block(failing: list[str], blocks: list[str] | None = None, piece: str | None = None) -> str:
    """The building block to open the follow-up for: the design's own blocks (benchmark / spec) matched to the
    first failing check's families; else the first family of that check; 'job' when nothing ran."""
    blocks = list(blocks or [])
    for c in failing or ['job']:
        fams = CHECK_BLOCKS.get(c, ())
        for b in blocks:
            if b.startswith(fams):
                return b
        if fams:
            return f'{fams[0]}*' if not piece else f'{fams[0]}* ({piece})'
    return 'job'


def follow_up_issue(report: dict, blocks: list[str] | None = None) -> dict:
    """The `follow-up` issue for an escalated job; the title is stable per (block, check), so a workflow can skip
    an open duplicate and the same block is never opened twice."""
    failing = report.get('failing') or ['job']
    block = failing_block(failing, blocks)
    tried = [a['strategy'] for a in report.get('attempts', [])[1:]]
    return {'title': f'escalation: building block {block} fails {failing[0]}',
            'labels': ['follow-up', 'escalation'],
            'block': block,
            'body': (f"An escalated job (ledger #50: never a customer failure) ended with failing checks "
                     f"{', '.join(failing)}.\n\nBuilding block: `{block}`\nDesign: {report.get('design')} "
                     f"(photo sha256 `{(report.get('photo_sha256') or '')[:12]}`)\nStrategies tried: "
                     f"{', '.join(tried) or 'none'}\nReasons: "
                     + '; '.join(f'{k}: {v}' for k, v in (report.get('reasons') or {}).items())[:1500]
                     + f"\n\nRegression item: `{report.get('regression_item') or 'not recorded'}` (release "
                     "`regression-suite`). The customer sees \"your design is being finalized\" and is not charged; "
                     "fix the block, and the next `regression` run delivers the job.")}


def eta_minutes(report: dict) -> int:
    """What the customer is told: the regression re-run after the next engine fix, per failing block."""
    return ETA_BASE_MIN + ETA_PER_BLOCK_MIN * max(0, len(report.get('failing') or []) - 1)
