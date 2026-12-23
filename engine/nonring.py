"""Non-ring jobs (issue #208, launch gate blocker #1): the cast part of a pendant, necklace, earring or bracelet out
of a whole-photo Tripo mesh, at real size, in the findings frame, ready for the Phase 4 builders.

Tripo models the whole photo, not the cast part (gate meshes H4, H5, H7, CB10, CB16-CB18, CB21-CB23, glbr0031,
neck10010): both earrings of a pair, the ear wires, the necklace chain, the full bracelet loop. Chains, ear wires,
posts and clasps are bought (CONVENTIONS §1, cast_vs_bought), so the job keeps only the cast part:

    1 analysis grid   repair.repair of the whole scene at a coarse pitch (scene / CELLS), voxelised and filled
    2 the cast part   earrings: one earring of the pair (the largest body; a morphological opening separates two
                      that touch) and, when the photo reads a bought ear wire, the wire stripped off; necklaces and
                      pendants with a bought chain in the photo: the chain stripped (the smallest opening after which
                      the largest thick body no longer spans the scene); bracelets: the whole loop, the chain
                      stripped for station bracelets
    3 real size       pendants / earrings / necklace centres: the part's largest dimension = cad.pendant_size (the
                      ordered length, else what the photo's main stone implies, else the type's typical size);
                      bracelets: the loop's mean centreline = the ordered length (bangles and cuffs: the inner
                      perimeter = bracelet.oval_for_wrist's), the one size the photo shows
    4 frame           findings.py frame: hanging +Y (Tripo's up), face XY, front +Z (the thinner horizontal axis);
                      bracelets: the loop's axis → Y (bracelet.bangle's frame: the arm axis)

The raw triangles inside the part's box are then scaled and repaired at full resolution by the job (a part is
never repaired at the scene's coarse pitch), and trimmed to `hull`: the part's voxels dilated past the opening, so
the chain stub left in the box goes and the part's own fine detail stays.

Tennis and line bracelets are standard parts (ledger #52): bracelet.line_bracelet builds them from the photo's
stone, one identical link repeated to the ordered length, never from the AI loop.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import manifold3d as m3d
import numpy as np
import trimesh
from scipy import ndimage as ndi

from cad import pendant_size as PS

CELLS = 250                 # analysis grid: the scene's largest extent in voxels
STRIP_SPAN = 0.5            # a chain is gone once the largest thick body spans < half the scene
PAIR_RATIO = 0.4            # a second body ≥ 0.4 × the largest is the other earring of the pair
MAX_OPEN = 12               # largest opening radius tried (voxels)
KEEP_FRAC = 0.05            # bodies below 5 % of the largest are debris
BOX_MARGIN = 3              # voxels around the part's box when the raw triangles are cropped (past the hull's 2)
BOUGHT_WIRE = ('finding.french_hook', 'finding.lever_back', 'finding.omega', 'post', 'finding.post')
LETTER_WORDS = re.compile(r'(?<!no )(?<!without )\b(letters?|lettering|initials?|monogram)\b', re.I)
BAIL_HOLE_MM = 2.5          # SURFACE-21: a modelled bail with no through hole this wide passes no chain
BAIL_ZONE = 0.3             # SURFACE-21: the bail is in the top 30 % of the piece
CHAIN_WIDTH_MM = 1.5        # SURFACE-21: the chain a bail must pass when none is ordered
LINE_TYPES = ('bracelet.tennis', 'bracelet.line')


def category_of(spec) -> str:
    """'necklace' readings with a pendant type are pendants on a bought chain (H5)."""
    return spec.piece.category if spec is not None else 'pendant'


def finding_types(spec) -> set:
    return {f.type for f in (getattr(spec, 'findings', None) or [])}


def has_chain(spec) -> bool:
    return any(t.startswith('chain.') for t in finding_types(spec))


def is_line_bracelet(spec) -> bool:
    return spec is not None and spec.piece.category == 'bracelet' and spec.piece.type.startswith(LINE_TYPES)


def is_bangle(spec) -> bool:
    return spec is not None and any(k in spec.piece.type for k in ('bangle', 'cuff'))


def is_hoop(spec) -> bool:
    return spec is not None and (spec.piece.type.startswith(('earring.hoop', 'earring.huggie'))
                                 or 'finding.hoop' in finding_types(spec))


def has_lettering(spec) -> bool:
    """The reading names letters: a motif, or the reader's notes (it has no field of its own for them)."""
    return bool(LETTER_WORDS.search(' '.join([*(getattr(spec, 'motifs', None) or []), getattr(spec, 'notes', '') or ''])))


# ---------------------------------------------------------------- the analysis grid

@dataclass
class Grid:
    occ: np.ndarray        # bool (i, j, k), filled
    origin: np.ndarray     # centre of voxel (0, 0, 0) in mesh units
    pitch: float
    report: dict = field(default_factory=dict)

    def points(self, mask) -> np.ndarray:
        return np.argwhere(mask) * self.pitch + self.origin

    def box(self, mask, margin=BOX_MARGIN):
        idx = np.argwhere(mask)
        lo = (idx.min(0) - margin - 0.5) * self.pitch + self.origin
        hi = (idx.max(0) + margin + 0.5) * self.pitch + self.origin
        return lo, hi


def analysis_grid(mesh: trimesh.Trimesh, cells: int = CELLS, repaired=None) -> Grid:
    """The scene closed (repair.repair at pitch = extent / cells), voxelised and filled. `repaired` skips the
    repair (tests, or a mesh that is already a closed solid)."""
    pitch = float(mesh.extents.max()) / cells
    rep = {'pitch': round(pitch, 5), 'cells': cells}
    if repaired is None:
        import repair as R
        repaired, rr = R.repair(mesh, floor=True, pitch=pitch)
        rep['repair'] = {k: rr.get(k) for k in ('watertight', 'shells_out', 'path')}
        rep['repair']['floor_sheets'] = len(rr.get('floor_sheets') or [])  # a photo floor in the scene
    vg = repaired.voxelized(pitch).fill()
    occ = np.asarray(vg.matrix, bool).copy()
    origin = np.asarray(vg.indices_to_points(np.zeros((1, 3), int)))[0]
    rep['voxels'] = int(occ.sum())
    return Grid(occ, origin, pitch, rep)


# ---------------------------------------------------------------- the cast part on the grid

def _largest(mask):
    lab, n = ndi.label(mask)
    if n == 0:
        return np.zeros_like(mask), [], lab
    sizes = ndi.sum(mask, lab, range(1, n + 1))
    order = np.argsort(sizes)[::-1]
    return lab == order[0] + 1, [int(sizes[i]) for i in order], lab


def _span(mask) -> np.ndarray:
    idx = np.argwhere(mask)
    return (idx.max(0) - idx.min(0) + 1).astype(float) if len(idx) else np.zeros(3)


def _restore(core, occ, k):
    """The core grown back by the opening radius (+1), inside the original solid."""
    return (ndi.distance_transform_edt(~core) <= k + 1.5) & occ


def strip_thin(occ, max_span=STRIP_SPAN, kmax=MAX_OPEN):
    """Strip a chain: the smallest opening radius k after which the largest thick body spans less than
    `max_span` of the scene; that body grown back. Returns (mask, report); the mask is `occ` when nothing thin
    spans the scene."""
    edt = ndi.distance_transform_edt(occ)
    full = _span(occ).max()
    for k in range(1, kmax + 1):
        core, sizes, _ = _largest(edt > k)
        if not sizes:
            break
        span = _span(core).max() / full
        if span < max_span:
            out = _restore(core, occ, k)
            return out, {'stripped': True, 'open_vox': k, 'span_frac': round(float(span), 3),
                         'kept_frac': round(float(out.sum() / occ.sum()), 3)}
    return occ, {'stripped': False, 'note': f'no thin structure spans the scene (opening up to {kmax} voxels)'}


def one_of_pair(occ, kmax=4):
    """One earring of the pair Tripo modelled: the largest body when a second body is ≥ PAIR_RATIO of it (at the
    smallest opening that separates them). Returns (mask, report); `occ` when no pair is found."""
    edt = ndi.distance_transform_edt(occ) if kmax else None
    for k in range(0, kmax + 1):
        core, sizes, _ = _largest(occ if k == 0 else edt > k)
        if len(sizes) >= 2 and sizes[1] >= PAIR_RATIO * sizes[0]:
            out = core if k == 0 else _restore(core, occ, k) & ~_restore(_second(occ if k == 0 else edt > k), occ, k)
            out, _, _ = _largest(out)
            return out, {'pair': True, 'open_vox': k, 'ratio': round(sizes[1] / sizes[0], 3)}
    return occ, {'pair': False}


def _second(mask):
    _, sizes, lab = _largest(mask)
    lab_sizes = ndi.sum(mask, lab, range(1, lab.max() + 1))
    return lab == np.argsort(lab_sizes)[::-1][1] + 1


WIRE_SLICE = 0.3            # a slice with < 30 % of the earring's fullest slice is wire (H7's hook arc peaks at 26 %)


def strip_wire(occ, up=1):
    """Strip a bought ear wire (hook, lever-back) from one earring: the run of slices from the top down that hold
    less than WIRE_SLICE of the fullest slice is the wire; the earring starts at the first full slice. By position,
    not by gauge: H7's hook is as thin as its own filigree, and a morphological opening took CB17's tassels (the
    design) instead of its post."""
    other = tuple(a for a in range(3) if a != up)
    area = occ.sum(axis=other)
    ys = np.nonzero(area)[0]
    full = area.max()
    top = ys[-1]
    y = top
    while y > ys[0] and area[y] < WIRE_SLICE * full:
        y -= 1
    h0 = top - ys[0] + 1
    if top - y < 0.15 * h0:  # no wire worth the name above the drop
        return occ, {'stripped': False}
    out = occ.copy()
    sl = [slice(None)] * 3
    sl[up] = slice(y + 2, None)  # keep 1 slice of stub: the eye is cast there
    out[tuple(sl)] = False
    out, _, _ = _largest(out)
    return out, {'stripped': True, 'height_frac': round(float(_span(out)[up] / h0), 3),
                 'kept_frac': round(float(out.sum() / occ.sum()), 3)}


# ---------------------------------------------------------------- size and frame

def loop_axis(points) -> np.ndarray:
    """The bracelet loop's axis: the direction of least spread (PCA)."""
    c = points - points.mean(0)
    w, v = np.linalg.eigh(c.T @ c)
    return v[:, 0]


def loop_radii(points, axis, bins=72) -> dict:
    """Inner, centreline and outer radius of a loop around `axis`, as medians over angular bins (bins with no
    metal, a cuff's gap, are skipped)."""
    a = axis / np.linalg.norm(axis)
    u = np.cross(a, [1.0, 0, 0] if abs(a[0]) < 0.9 else [0, 1.0, 0])
    u /= np.linalg.norm(u)
    w = np.cross(a, u)
    q = np.c_[points @ u, points @ w]
    c = (q.max(0) + q.min(0)) / 2
    d = q - c
    r, th = np.hypot(d[:, 0], d[:, 1]), np.arctan2(d[:, 1], d[:, 0])
    b = np.floor((th + np.pi) / (2 * np.pi) * bins).astype(int) % bins
    rin, rout = [], []
    for i in range(bins):
        ri = r[b == i]
        if len(ri):
            rin.append(ri.min())
            rout.append(ri.max())
    n = len(rout)
    rin, rout = float(np.median(rin)), float(np.median(rout))
    return {'inner': rin, 'outer': rout, 'mid': (rin + rout) / 2, 'bins_with_metal': n, 'bins': bins}


def bracelet_target(spec, rec=None) -> tuple[str, float]:
    """(which loop perimeter, mm) the photo's loop is scaled to."""
    import bracelet as B
    if is_bangle(spec):
        ordered = getattr(rec, 'construction', {}).get('length') if rec is not None else None
        if ordered is not None and ordered.source == 'order':  # "around the hand": the inside is that long
            return 'inner', float(ordered.value)
        a, b = B.oval_for_wrist()
        return 'inner', B.ellipse_perimeter(a / 2, b / 2)
    length = None
    if rec is not None and 'length' in getattr(rec, 'construction', {}):
        length = float(rec.construction['length'].value)
    return 'mid', length or 179.0  # recommend.bracelet_params: wrist 160 + 19 mm comfort


def rotation_to(a, b) -> np.ndarray:
    """4x4 rotation taking unit vector a onto b."""
    a, b = np.asarray(a, float) / np.linalg.norm(a), np.asarray(b, float) / np.linalg.norm(b)
    return trimesh.geometry.align_vectors(a, b)


def face_frame(points) -> np.ndarray:
    """findings.py frame for a hanging piece: Tripo's +Y stays up; of X and Z, the thinner horizontal spread
    becomes Z (the face normal)."""
    ext = np.ptp(points, axis=0)
    return np.eye(4) if ext[2] <= ext[0] else trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0])


# ---------------------------------------------------------------- the job step

@dataclass
class CastPart:
    mesh: trimesh.Trimesh          # raw triangles of the part's box, scaled and in the findings frame (unrepaired)
    hull: m3d.Manifold | None      # the part's voxels, dilated past the opening, same frame; None = keep all
    transform: np.ndarray          # 4x4 scene → part frame (scale included)
    report: dict
    solid_mm3: float = 0.0         # the part's volume on the analysis grid (mask voxels), at real size
    scene_floor: bool = False      # the scene's repair found a photo floor (find_floor_sheets)


def crop(mesh, lo, hi):
    """The triangles clipped to the box: a wire cut at a box face ends exactly on that face's cap (box_caps)."""
    t = mesh.triangles
    near = np.all((t.max(1) >= lo) & (t.min(1) <= hi), axis=1)  # triangles whose bounds touch the box
    out = mesh.submesh([np.where(near)[0]], append=True)
    for ax in range(3):
        for sign, at in ((1.0, lo), (-1.0, hi)):
            n = np.zeros(3)
            n[ax] = sign
            if len(out.faces) == 0:
                return out
            out = trimesh.intersections.slice_mesh_plane(out, n, at, cap=False)
    return out


def _sheet(cells, size, origin_uv, ax, plane, uv):
    """Quads over the True cells of a 2D grid (cell `size`, cell (0, 0) centred at origin_uv) on the plane
    x[ax] = plane; neighbouring cells share their corners once merged."""
    ab = np.argwhere(cells)
    q = np.zeros((len(ab) * 4, 3))
    q[:, ax] = plane
    for k, (da, db) in enumerate(((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))):
        q[k::4, uv[0]] = (ab[:, 0] + da) * size + origin_uv[0]
        q[k::4, uv[1]] = (ab[:, 1] + db) * size + origin_uv[1]
    base = 4 * np.arange(len(ab))[:, None]
    return q, np.concatenate([base + [0, 1, 2], base + [0, 2, 3]])


def _section_cells(part, ax, plane, lo, hi, uv, size):
    """The part's cross-section on the plane x[ax] = plane, rasterised: the cut outline drawn on a 2D grid of
    `size` cells over the box face, its loops filled. Returns (cells, origin_uv) or None."""
    n = np.zeros(3)
    n[ax] = 1.0
    o = np.zeros(3)
    o[ax] = plane
    segs = trimesh.intersections.mesh_plane(part, n, o)
    if not len(segs):
        return None
    o_uv = np.array([lo[uv[0]], lo[uv[1]]]) + size / 2
    shape = np.ceil((np.array([hi[uv[0]], hi[uv[1]]]) - o_uv) / size).astype(int) + 2
    a, b = segs[:, 0][:, list(uv)], segs[:, 1][:, list(uv)]
    k = np.ceil(np.linalg.norm(b - a, axis=1) / (size / 2)).astype(int) + 1  # samples per segment
    seg = np.repeat(np.arange(len(a)), k)
    t = (np.arange(len(seg)) - np.repeat(np.cumsum(k) - k, k)) / np.repeat(np.maximum(k - 1, 1), k)
    pts = a[seg] + (b - a)[seg] * t[:, None]
    ij = np.clip(np.rint((pts - o_uv) / size).astype(int), 0, shape - 1)
    cells = np.zeros(shape, bool)
    cells[ij[:, 0], ij[:, 1]] = True
    return ndi.binary_fill_holes(cells), o_uv


def box_caps(grid: Grid, mask, scale=1.0, part=None, margin=BOX_MARGIN) -> trimesh.Trimesh | None:
    """Flat sheets on the faces of the part's crop box, sealing every cut. The crop cuts every chain wire (the other
    earring, the ear wire) that leaves the box, and leaves it open; without a cap the repair's voxel fill leaks in
    through the cut and the part comes back as a hollow shell (non-ring-jobs run 1: H5 kept 3.2 mm3 of a 29 mm
    butterfly, every cut-out part under 0.15 g). Two covers per face, each grown ~1 mm past the cut so that
    repair.drop_debris (open scraps under 1 mm2) keeps it: the scene's solid cells on the analysis grid, and the
    fine mesh's own cross-section (`part`, the uncut triangles near the box; a cable chain finer than the grid's
    voxel crosses the face with no solid cell under it: H4). The caps sit margin + 0.5 voxels out, past the hull
    (dilated 2 voxels), so the trim removes them with the stubs. scale: mm per mesh unit."""
    idx = np.argwhere(mask)
    lo_i, hi_i = idx.min(0) - margin, idx.max(0) + margin
    lo, hi = grid.box(mask, margin)
    fine = grid.pitch / 4
    verts, faces = [], []

    def add(sheet):
        q, f = sheet
        faces.append(f + sum(len(x) for x in verts))
        verts.append(q)
    for ax in range(3):
        u, v = [a for a in range(3) if a != ax]
        for i, plane in ((lo_i[ax], lo[ax]), (hi_i[ax], hi[ax])):
            if 0 <= i < grid.occ.shape[ax]:
                sl = [slice(None)] * 3
                sl[ax] = i
                cells = ndi.binary_dilation(grid.occ[tuple(sl)], iterations=max(1, math.ceil(1.0 / (grid.pitch * scale))))
                us, vs = slice(max(lo_i[u], 0), hi_i[u] + 1), slice(max(lo_i[v], 0), hi_i[v] + 1)
                sub = np.zeros_like(cells)
                sub[us, vs] = cells[us, vs]
                if sub.any():
                    add(_sheet(sub, grid.pitch, grid.origin[[u, v]], ax, plane, (u, v)))
            if part is not None:
                sec = _section_cells(part, ax, plane, lo, hi, (u, v), fine)
                if sec is not None and sec[0].any():
                    cells = ndi.binary_dilation(sec[0], iterations=max(1, math.ceil(1.0 / (fine * scale))))
                    add(_sheet(cells, fine, sec[1], ax, plane, (u, v)))
    if not verts:
        return None
    caps = trimesh.Trimesh(np.concatenate(verts), np.concatenate(faces), process=False)
    caps.merge_vertices()  # neighbouring cells share their corners: one sheet per cut
    return caps


def mask_manifold(grid: Grid, mask) -> m3d.Manifold:
    """The voxel mask as a closed solid (marching cubes of the padded mask), in mesh units."""
    from skimage.measure import marching_cubes
    pad = np.pad(mask.astype(np.float32), 1)
    v, f, _, _ = marching_cubes(pad, level=0.5)
    v = (v - 1) * grid.pitch + grid.origin
    man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(v, np.float32), tri_verts=np.asarray(f[:, ::-1], np.uint32)))
    if man.status() != m3d.Error.NoError or man.volume() <= 0:
        man = m3d.Manifold(m3d.Mesh(vert_properties=np.asarray(v, np.float32), tri_verts=np.asarray(f, np.uint32)))
    return man


def cast_part(mesh: trimesh.Trimesh, spec, rec=None, grid: Grid | None = None, order_mm=None) -> CastPart:
    """The cast part of a non-ring piece out of the whole-photo AI mesh (see the module docstring)."""
    cat = category_of(spec)
    grid = grid or analysis_grid(mesh)
    rep = {'category': cat, 'type': spec.piece.type if spec is not None else None, 'grid': grid.report}
    mask = grid.occ
    if cat == 'earring':
        mask, rep['pair'] = one_of_pair(mask)
        if finding_types(spec) & set(BOUGHT_WIRE) and not is_hoop(spec):  # a hoop's top is its own metal
            mask, rep['ear_wire'] = strip_wire(mask)  # a post behind the top stays: short, and not above the drop
    elif has_chain(spec):
        mask, rep['chain'] = strip_thin(mask)
    if not mask.any():
        raise ValueError(f'no cast part left in the {cat} mesh')
    pts = grid.points(mask)
    if cat == 'bracelet':
        axis = loop_axis(grid.points(grid.occ))
        radii = loop_radii(grid.points(grid.occ), axis)
        which, target = bracelet_target(spec, rec)
        scale = target / (2 * math.pi * radii[which])
        R = rotation_to(axis, [0, 1.0, 0])
        rep['size'] = {'policy': f'loop {which} perimeter = {target:.1f} mm', 'radii_units': {
            k: round(v, 4) if isinstance(v, float) else v for k, v in radii.items()}}
    else:
        R = face_frame(pts)
        ext = np.ptp((pts @ R[:3, :3].T), axis=0) + grid.pitch
        # a necklace's ordered length is its chain's, not its centre's: only a pendant is ordered by its own size
        size = PS.size_of(spec, order_mm=order_mm if cat == 'pendant' else None, rec=rec) if spec is not None else PS.Size(
            PS.typical('', cat)[0], 'typical', f'{cat}: no reading')
        scale = size.mm / float(ext.max())
        rep['size'] = {'policy': f'largest dimension = {size.mm:g} mm ({size.basis})', **size.as_report()}
    T = trimesh.transformations.scale_matrix(scale) @ R
    if mask is not grid.occ:
        lo, hi = grid.box(mask)
        near = crop(mesh, lo - grid.pitch, hi + grid.pitch)
        part = crop(near, lo, hi)
        caps = box_caps(grid, mask, scale, near)
        if caps is not None:
            part = trimesh.util.concatenate([part, caps])
        rep['caps'] = 0 if caps is None else {'cells': len(caps.faces) // 2, 'sheets': len(caps.split(only_watertight=False))}
    else:
        part = mesh.copy()
    part.apply_transform(T)
    hull = None
    if mask is not grid.occ:
        grown = ndi.binary_dilation(mask, iterations=2) & grid.occ
        hull = mask_manifold(grid, grown).transform(T[:3, :].tolist())
    rep['size'] |= {'scale_mm_per_unit': round(float(scale), 4),
                    'extents_mm': np.round(np.ptp(pts @ T[:3, :3].T, axis=0), 2).tolist()}
    rep['kept_voxels_frac'] = round(float(mask.sum() / grid.occ.sum()), 3)
    solid = float(mask.sum()) * (grid.pitch * scale) ** 3
    rep['solid_mm3_grid'] = round(solid, 1)
    return CastPart(part, hull, T, rep, solid, bool((grid.report.get('repair') or {}).get('floor_sheets')))


SOLID_FRAC = 0.5            # a repair under half the grid's solid volume leaked: a hollow shell, not the part


def repair_part(cp: CastPart, floor=True):
    """repair.repair of the cast part at full resolution, and whether it came back solid: at least SOLID_FRAC of the
    part's volume on the analysis grid. A shell means the voxel fill leaked through an open cut:
    - non-ring-jobs run 1: the box caps were dropped as debris (H5, a 3.4 mm3 shell of ~5,700);
    - run 2: find_floor_sheets took H4's caps (thin flat sheets at the extremes of the part) for a photo floor and
      dropped them (a 3 mm3 shell of a surface that encloses 1,032 mm3).
    So the photo-floor pass runs on the part only when the scene's own repair found a floor (cp.scene_floor)."""
    import repair as R
    out, rep = R.repair(cp.mesh, floor=floor and cp.scene_floor)
    vol = float(rep.get('volume_mm3') or 0.0)
    rep |= {'solid_mm3_grid': round(cp.solid_mm3, 1), 'scene_floor': cp.scene_floor,
            'solid': bool(not cp.solid_mm3 or vol >= SOLID_FRAC * cp.solid_mm3)}
    return out, rep


def trim(mesh: trimesh.Trimesh, hull: m3d.Manifold | None, keep_frac=KEEP_FRAC):
    """The repaired part inside its hull; bodies below keep_frac of the largest dropped."""
    import seats as S
    man = S.trimesh_to_manifold(mesh)
    if hull is not None:
        man = man ^ hull
    parts = sorted(man.decompose(), key=lambda p: -p.volume())
    if not parts or parts[0].volume() <= 0:
        raise ValueError('the cast part is empty after trimming to its hull')
    kept = [p for p in parts if p.volume() >= keep_frac * parts[0].volume()]
    out = kept[0]
    for p in kept[1:]:
        out = out + p
    return out, {'bodies_in': len(parts), 'bodies_kept': len(kept), 'volume_mm3': round(out.volume(), 2)}


# ---------------------------------------------------------------- findings (the builders)

def earring_finding(spec) -> str:
    t = finding_types(spec)
    if 'finding.french_hook' in t:
        return 'french_hook'
    if 'finding.lever_back' in t:
        return 'lever_back'
    if is_hoop(spec):  # it is the earring, not a drop: kept as metal, a bought wire closes it
        return 'hoop'
    if t & {'post', 'finding.post', 'finding.omega'} or (spec is not None and 'stud' in spec.piece.type):
        return 'post'
    return 'drop_eye'


def pendant_bail(spec) -> str:
    t = finding_types(spec)
    if 'bail.v_rabbit_ear' in t:
        return 'rabbit_ear'
    if 'bail.hidden' in t:
        return 'hidden'
    if any(x.startswith('bail.') for x in t):
        return 'none'  # the AI modelled the piece's own bail; build() checks that a chain passes it
    return 'drop_eye'


def bail_opening_mm(man: m3d.Manifold) -> float:
    """Ø of the largest round bar that passes through the top BAIL_ZONE of the piece, from the front (Z) or from the
    side (X), in steps of 0.1 up to BAIL_HOLE_MM; 0 without a hole there."""
    _, y0, _, _, y1, _ = man.bounding_box()
    floor, best = y1 - BAIL_ZONE * (y1 - y0), 0.0
    for view in (man, man.rotate([0.0, 90.0, 0.0])):
        for loop in view.project().to_polygons():
            hole = m3d.CrossSection([loop[::-1]])  # holes run clockwise: reversed they have an area
            for d in np.arange(best + 0.1, BAIL_HOLE_MM + 1e-6, 0.1):
                room = hole.offset(-d / 2, m3d.JoinType.Round)
                if room.is_empty() or room.bounds()[3] < floor:
                    break
                best = float(d)
    return round(best, 1)


def build(man: m3d.Manifold, spec, karat: int, rec=None):
    """The category builder on the trimmed cast part → (metal manifold, bought list, report, the AI form in that metal:
    both earrings of a pair)."""
    import bracelet as B
    import earring as E
    import pendant as P
    cat = category_of(spec)
    if cat == 'earring':
        e = E.make_earring(man, finding=earring_finding(spec), karat=karat, symmetry=getattr(spec, 'symmetry', None),
                           lettered=has_lettering(spec))
        metal = e.left + e.right
        return metal, e.bought, {'builder': 'earring.make_earring', **e.dims, 'notes': e.notes}, e.paired(man)
    if cat in ('pendant', 'necklace'):
        chain_mm = P.CHAIN_DEFAULT_MM if cat == 'pendant' else 457.2
        bail, notes = pendant_bail(spec), []
        if bail == 'none' and (hole := bail_opening_mm(man)) < BAIL_HOLE_MM:
            bail = 'drop_eye'
            notes = [f'the modelled bail has a {hole} mm opening (a chain needs {BAIL_HOLE_MM}): a drop eye was added']
        p = P.make_pendant(man, bail=bail, chain_width=CHAIN_WIDTH_MM, chain_length=chain_mm, karat=karat)
        p.notes += notes
        return p.metal, p.bought, {'builder': 'pendant.make_pendant', **p.dims, 'notes': p.notes}, man
    if cat == 'bracelet':
        bought = []
        t = finding_types(spec)
        if has_chain(spec):
            bb = man.bounding_box()
            length = bracelet_target(spec, rec)[1]
            bought.append(B.station_chain(float(max(bb[3] - bb[0], bb[5] - bb[2])), length))
        if 'clasp.lobster' in t:
            bought.append({'item': 'lobster clasp', 'spec': '10.25 mm', 'qty': 1})
        return man, bought, {'builder': 'AI loop at the ordered size', 'bodies': len(man.decompose())}, man
    raise ValueError(f'no builder for category {cat!r}')


def line_bracelet(spec, rec, karat: int):
    """Tennis / line bracelet from the photo's main stone, rebuilt as standard links (bracelet.line_bracelet)."""
    import bracelet as B
    st = spec.main_stone()
    shape = st.shape if st is not None and st.shape in ('princess', 'round', 'emerald', 'oval', 'cushion',
                                                         'asscher', 'radiant') else 'princess'
    d = float((st.size_mm_est if st is not None else None) or 5.0)
    length = bracelet_target(spec, rec)[1]
    lb = B.line_bracelet(length, stone_mm=d, shape=shape, karat=karat)
    return lb.metal(), [], {'builder': 'bracelet.line_bracelet', 'links': lb.n_links, 'length_mm': lb.length_mm,
                                'ordered_mm': lb.ordered_mm, 'stone': [shape, d], 'notes': lb.notes}
