"""Mesh repair: raw Tripo image-to-3D mesh or dirty designer STL → one clean, watertight, castable solid.

Pipeline (each step is a small function and can be used alone):
    load_mesh → weld → drop_floor_sheets → drop_debris → weld_and_union
      (→ voxel_or_manifold_remesh for the components manifold3d rejects) → trim fused floor → decimate_clean

Rules (analysis/CONVENTIONS.md §7):
- Volumes and booleans go through manifold3d, never trimesh.is_watertight.
- Overlapping shells are unioned; separate cast parts stay separate bodies (they are not debris).
- Debris = open scraps and isolated tiny shells; small closed parts touching the piece (beads, prongs) stay.
- Clean first, then decimate.

All lengths are in mm. A Tripo GLB is unitless (about 1 unit across), so scale it first (`scale_to`).
Run on real data: `uv run python engine/repair.py H1.glb ... --size-mm 22` (see analysis/REPAIR_RESULTS.md).
"""
import time
from pathlib import Path

import fast_simplification
import manifold3d as m3
import numpy as np
import trimesh
from scipy import ndimage
from scipy.spatial import cKDTree

from detail_metrics import DELIVER_FACES

CM_MAX_EXTENT = 8.0  # CONVENTIONS §1: an STL under 8 may be in cm; engine/units.py decides (issue #89)
EMPTY_MM3 = 1e-6     # a shell below this volume is a flap or sliver, not a part


# ---------- loading and conversion ----------

def load_mesh(path, units='auto'):
    """Load any mesh file as one Trimesh, unprocessed (vertices not merged yet; `weld` does that).

    units: 'auto' (STL under 8 → engine/units.py: cm ×10 unless its walls read as a mm stud), 'mm', 'cm', or
    'none' (keep file units, e.g. Tripo GLB).
    The scale applied is stored in mesh.metadata['unit_scale'].
    """
    path = Path(path)
    loaded = trimesh.load(path, force='mesh', process=False)
    mesh = trimesh.Trimesh(loaded.vertices, loaded.faces, process=False)  # drop UV/visuals
    scale = 1.0
    if units == 'cm':
        scale = 10.0
    elif units == 'auto' and path.suffix.lower() == '.stl' and mesh.extents.max() < CM_MAX_EXTENT:
        from units import detect  # extent + mean wall: a genuine mm stud under 8 mm stays mm (issue #89)
        scale = detect(mesh.triangles)[0]
    if scale != 1.0:
        mesh.apply_scale(scale)
    mesh.metadata['unit_scale'] = scale
    return mesh


def scale_to(mesh, max_extent_mm):
    """Uniformly scale a unitless mesh (Tripo) so its largest extent is `max_extent_mm`."""
    mesh = mesh.copy()
    mesh.apply_scale(max_extent_mm / mesh.extents.max())
    return mesh


def is_closed_2manifold(faces, n_vertices=None):
    """Every edge has as many halfedges one way as the other (manifold3d pairs them, so shells touching
    along an edge are fine) and no triangle is collapsed: what manifold3d accepts. Checked in numpy first,
    because manifold3d 3.5.4 can segfault while rejecting some open shells (03.stl panther: a 61-face
    open debris shell, issue #93)."""
    f = np.asarray(faces, np.int64)
    if not len(f) or ((f[:, 0] == f[:, 1]) | (f[:, 1] == f[:, 2]) | (f[:, 2] == f[:, 0])).any():
        return False
    n = int(f.max()) + 1 if n_vertices is None else int(n_vertices)
    d = f[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)
    key, count = np.unique(d[:, 0] * n + d[:, 1], return_counts=True)
    rkey = (key % n) * n + key // n  # the reverse halfedge
    i = np.searchsorted(key, rkey).clip(max=len(key) - 1)
    return bool(((key[i] == rkey) & (count[i] == count)).all())


def to_manifold(mesh):
    """Trimesh → manifold3d.Manifold; an empty Manifold (not `_ok`) when the input is not a closed 2-manifold,
    which is never handed to manifold3d."""
    if not is_closed_2manifold(mesh.faces, len(mesh.vertices)):
        return m3.Manifold()
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(mesh.vertices, np.float32),
                               tri_verts=np.asarray(mesh.faces, np.uint32)))


def from_manifold(man):
    m = man.to_mesh()
    return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False)


def _ok(man):
    return man.status() == m3.Error.NoError and not man.is_empty()


def count_shells(mesh):
    return int(trimesh.graph.connected_component_labels(mesh.face_adjacency, node_count=len(mesh.faces)).max() + 1) \
        if len(mesh.faces) else 0


# ---------- cleaning ----------

def weld(mesh, tol=1e-5):
    """Merge coincident vertices, drop degenerate and duplicate faces; count zero-area faces and non-manifold edges.

    Returns (mesh, stats). tol is in mesh units (mm).
    """
    mesh = trimesh.Trimesh(mesh.vertices, mesh.faces, process=False)
    n0 = len(mesh.faces)
    mesh.merge_vertices(digits_vertex=max(0, int(round(-np.log10(tol)))))
    # degenerate: a repeated vertex index. Zero-area faces with three distinct vertices are only counted:
    # deleting them would open a closed mesh, and manifold3d collapses them itself.
    f = mesh.faces
    keep = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    n_degen = int((~keep).sum())
    mesh.update_faces(keep)
    n_zero = int((mesh.area_faces < tol ** 2).sum())
    # duplicates (same three vertices, either winding)
    _, first = np.unique(np.sort(mesh.faces, axis=1), axis=0, return_index=True)
    n_dup = len(mesh.faces) - len(first)
    mesh.update_faces(np.sort(first))
    # edges shared by more than two faces are only counted: manifold3d often accepts such meshes as they
    # are (CONVENTIONS §7.1), and the voxel remesh absorbs them when it does not
    n_nm = 0
    if len(mesh.faces):
        _, cnt = np.unique(mesh.edges_sorted, axis=0, return_counts=True)
        n_nm = int((cnt > 2).sum())
    mesh.remove_unreferenced_vertices()
    return mesh, {'faces_in': n0, 'degenerate_faces': n_degen, 'zero_area_faces': n_zero, 'duplicate_faces': int(n_dup),
                  'nonmanifold_edges': n_nm}


def _components(mesh):
    """Connected components, as they are (trimesh's hole filling makes non-manifold fans on Tripo meshes)."""
    return mesh.split(only_watertight=False, repair=False) if len(mesh.faces) else []


# ---------- floor sheets ----------

def find_floor_sheets(mesh, slab_frac=0.03, min_side_frac=0.05, min_two_sided=0.3):
    """Find flat two-sided sheets lying on a bounding-box extreme (the photo's reflective floor).

    A sheet is detected on an axis extreme when, within a slab of `slab_frac` × max extent, faces facing away
    from the piece AND faces facing into it (both |n·axis| > 0.9) each cover ≥ `min_side_frac` of the bbox
    face, with the smaller side ≥ `min_two_sided` × the larger. One-sided flat faces (a signet top, the
    underside of a flat bracelet) do not qualify. Nor does a plate the piece reaches past on either axis: a photo
    floor carries the whole piece, a disc or name-plate on a ring is narrower than the ring (GEOM-05).
    Returns a list of dicts {axis, side, cut, thickness}: everything beyond `cut` on that side is floor.
    """
    if not len(mesh.faces):
        return []
    L = mesh.extents.max()
    tri, n, fa = mesh.triangles, mesh.face_normals, mesh.area_faces
    sheets = []
    for ax in range(3):
        other = [i for i in range(3) if i != ax]
        bbox_face = mesh.extents[other[0]] * mesh.extents[other[1]]
        if bbox_face <= 0 or mesh.extents[ax] < 0.1 * L:  # a flat piece is not standing on a floor
            continue
        for side in (-1, 1):
            edge = mesh.bounds[0 if side < 0 else 1, ax]
            in_slab = np.abs(tri[:, :, ax] - edge).max(axis=1) < slab_frac * L
            away = in_slab & (n[:, ax] * side > 0.9)
            into = in_slab & (n[:, ax] * side < -0.9)
            a_away, a_into = fa[away].sum() / bbox_face, fa[into].sum() / bbox_face
            if min(a_away, a_into) < min_side_frac or min(a_away, a_into) < min_two_sided * max(a_away, a_into):
                continue
            if not _carries(tri[away | into][:, :, other], tri[~in_slab][:, :, other]):
                continue
            # cut just past the sheet's inner face (the face looking into the piece)
            depth = np.abs(tri[into][:, :, ax] - edge).ravel()
            thickness = float(np.percentile(depth, 99))
            cut = edge - side * (thickness + 0.003 * L)
            sheets.append({'axis': ax, 'side': side, 'cut': float(cut), 'thickness': thickness,
                           'area_frac': round(float(min(a_away, a_into)), 3)})
    return sheets


def _carries(sheet, rest, tol=0.02):
    """Whether the sheet reaches at least as far as the rest of the piece on both sides of both in-plane axes."""
    if not len(rest):
        return False
    lo, hi = rest.min((0, 1)), rest.max((0, 1))
    slack = tol * (hi - lo)
    return bool((sheet.min((0, 1)) <= lo + slack).all() and (sheet.max((0, 1)) >= hi - slack).all())


def _flat_component_sheets(mesh, comps, flat_frac=0.01, min_cover=0.25):
    """Separate flat components (one- or two-sided) lying on a bbox extreme and covering ≥ `min_cover` of
    that bbox face: a floor even when it is a single open surface."""
    L = mesh.extents.max()
    sheets = []
    for c in comps:
        ax = int(np.argmin(c.extents))
        if c.extents[ax] > flat_frac * L or mesh.extents[ax] < 0.1 * L:
            continue
        other = [i for i in range(3) if i != ax]
        if c.extents[other[0]] * c.extents[other[1]] < min_cover * mesh.extents[other[0]] * mesh.extents[other[1]]:
            continue
        for side in (-1, 1):
            edge = mesh.bounds[0 if side < 0 else 1, ax]
            depth = np.abs(c.vertices[:, ax] - edge).max()
            if depth <= flat_frac * L:
                sheets.append({'axis': ax, 'side': side, 'cut': float(edge - side * (depth + 0.003 * L)),
                               'thickness': float(depth), 'area_frac': None})
    return sheets


def _beyond(points, sheet):
    return (points[..., sheet['axis']] - sheet['cut']) * sheet['side'] > 0


def drop_floor_sheets(mesh, sheets=None):
    """Remove floor sheets. Returns (mesh, removed: list of sheet dicts with what happened).

    A sheet that is its own component is dropped whole. A sheet fused to the piece cannot be cut from a
    non-manifold mesh, so it is marked 'fused' and `trim_floor` cuts it from the repaired solid (capped).
    """
    sheets = find_floor_sheets(mesh) if sheets is None else sheets
    comps = _components(mesh)
    if not sheets and len(comps) > 1:
        sheets = _flat_component_sheets(mesh, comps)
    if not sheets:
        return mesh, []
    keep, removed = [], [dict(s, dropped_components=0, fused=False) for s in sheets]
    for c in comps:
        floor = next((r for r, s in zip(removed, sheets) if _beyond(c.vertices, s).mean() > 0.9), None)
        if floor is not None:
            floor['dropped_components'] += 1
        else:
            keep.append(c)
    for r, s in zip(removed, sheets):  # still faces beyond the cut → fused to the piece
        r['fused'] = any(_beyond(c.triangles, s).all(axis=1).sum() > 10 for c in keep)
    out = trimesh.util.concatenate(keep) if keep else trimesh.Trimesh()
    return out, removed


def trim_floor(man, sheets, max_removed_frac=0.4):
    """Cut fused floor sheets off a manifold solid with a capped plane cut.

    Skipped (and reported) when the cut would remove more than `max_removed_frac` of the volume.
    """
    report = []
    for s in sheets:
        normal = [0.0, 0.0, 0.0]
        normal[s['axis']] = -float(s['side'])  # keep the half-space on the piece's side of the cut
        offset = -s['side'] * s['cut']
        cut = man.trim_by_plane(normal, offset)
        v0, v1 = man.volume(), cut.volume()
        frac = 1 - v1 / v0 if v0 > 0 else 0
        done = _ok(cut) and frac <= max_removed_frac
        if done:
            man = cut
        report.append({'axis': s['axis'], 'side': s['side'], 'trimmed': bool(done), 'removed_volume_frac': round(frac, 4)})
    return man, report


# ---------- debris ----------

def drop_debris(mesh, min_volume_mm3=0.3, min_open_area_mm2=1.0, touch_mm=0.1):
    """Drop debris; keep real small closed parts.

    - open (non-manifold) component with area < `min_open_area_mm2` (single triangles, slivers) → dropped
    - closed component with |volume| < `min_volume_mm3` that does not touch a larger part within `touch_mm`
      → dropped. Small closed parts touching the piece (beads, prongs, which are often < 0.3 mm³) are kept.
    Returns (mesh, report).
    """
    comps = _components(mesh)
    info = []
    for c in comps:
        man = to_manifold(c)
        closed = _ok(man)
        info.append({'mesh': c, 'man': man if closed else None, 'closed': closed,
                     'vol': abs(man.volume()) if closed else 0.0, 'area': c.area})
    big = [i for i, d in enumerate(info) if (d['closed'] and d['vol'] >= min_volume_mm3)
           or (not d['closed'] and d['area'] >= min_open_area_mm2)]
    big_set = set(big)
    trees = {}
    keep, dropped_open, dropped_small, kept_small = list(big), 0, 0, 0
    for i, d in enumerate(info):
        if i in big_set:
            continue
        if not d['closed']:
            dropped_open += 1
            continue
        touching = False
        lo, hi = d['mesh'].bounds[0] - touch_mm, d['mesh'].bounds[1] + touch_mm
        for j in big:
            b = info[j]
            if np.any(b['mesh'].bounds[1] < lo) or np.any(b['mesh'].bounds[0] > hi):
                continue
            if b['closed']:
                touching = d['man'].min_gap(b['man'], touch_mm) < touch_mm
            else:
                if j not in trees:
                    trees[j] = cKDTree(b['mesh'].vertices)
                touching = trees[j].query(d['mesh'].vertices, distance_upper_bound=touch_mm)[0].min() < touch_mm
            if touching:
                break
        if touching:
            keep.append(i)
            kept_small += 1
        else:
            dropped_small += 1
    keep.sort()
    out = trimesh.util.concatenate([info[i]['mesh'] for i in keep]) if keep else trimesh.Trimesh()
    return out, {'dropped_open_scraps': dropped_open, 'dropped_small_closed': dropped_small,
                 'kept_small_touching': kept_small}


# ---------- union / remesh ----------

CAP_AREA_SHARE = 0.10    # open holes up to this share of a shell's own surface are capped flat; a bigger opening is an
#                          open sheet, and a cap would invent metal (the voxel remesh thickens it instead)
KEPT_VOLUME = 0.70       # a remesh that keeps less than this of the capped shells' volume has lost the piece ...
SKIN_VOXELS = 3.0        # ... when what is left is a skin no thicker than this many voxels


def cap_small_holes(c):
    """A shell with its small open holes closed (castability._cap_holes), or as it is when nothing small is open."""
    import castability
    v, f, n = castability._cap_holes(np.asarray(c.vertices, float), np.asarray(c.faces))
    if not n:
        return c
    capped = trimesh.Trimesh(v, f, process=False)
    return capped if capped.area - c.area <= CAP_AREA_SHARE * c.area else c


def check_kept(shells, man, pitch):
    """A hole wider than a voxel lets the fill leak out of a solid and leaves only its skin (GEOM-02: 619 mm3 of ring
    came back as 0.4 mm3 of dust, watertight). Raises instead of handing that on."""
    want = sum(abs(float(cap_small_holes(c).volume)) for c in shells)
    got = man.volume()
    skin = 2 * got / max(man.surface_area(), 1e-9)
    if got < KEPT_VOLUME * want and skin <= SKIN_VOXELS * pitch:
        raise RuntimeError(f'the remesh lost the piece: {got:.2f} of about {want:.1f} mm3 left, a {skin:.3f} mm skin '
                           f'({len(shells)} open shells; an opening too wide to close)')

def _try_manifold(c, fix_winding_below=100_000):
    man = to_manifold(c)
    if not _ok(man) and len(c.faces) < fix_winding_below:
        c = c.copy()
        trimesh.repair.fix_normals(c)
        man = to_manifold(c)
    return man if _ok(man) else None


def weld_and_union(mesh, welded=False):
    """Union all shells with manifold3d. Returns (Manifold or None, rejected components, report).

    Each component must be a closed 2-manifold; rejected ones are returned for `voxel_or_manifold_remesh`.
    Inside-out components inside another body are cavities (subtracted); others are inverted placeholders
    (dropped, CONVENTIONS §7.7).
    """
    if not welded:
        mesh, _ = weld(mesh)
    solids, cavities, rejected, inverted, n_capped = [], [], [], 0, 0
    whole = to_manifold(mesh) if len(mesh.faces) else None
    if whole is not None and _ok(whole):  # the common designer case: accept as is, split manifold3d's way
        pieces = [(p, p) for p in whole.decompose()]
    else:
        pieces = [(c, _try_manifold(c)) for c in _components(mesh)]
        capped = [(c, _try_manifold(cap_small_holes(c))) if man is None else (c, man) for c, man in pieces]
        if all(man is not None for _, man in capped):   # else the open shells belong together (a cut body and its lid)
            n_capped = sum(man is None for _, man in pieces)
            pieces = capped
    n_empty = 0
    for c, man in pieces:
        if man is None:
            rejected.append(c)
        elif abs(man.volume()) < EMPTY_MM3:  # zero-volume flaps split off by decompose
            n_empty += 1
        elif man.volume() >= 0:
            solids.append(man)
        else:
            cavities.append(man)
    union = m3.Manifold.batch_boolean(solids, m3.OpType.Add) if solids else None
    n_cav = 0
    for cav in cavities:
        flipped = to_manifold(_flip(from_manifold(cav)))
        if union is not None and (union ^ flipped).volume() > 0.99 * flipped.volume():
            union = union - flipped
            n_cav += 1
        else:
            inverted += 1
    return drop_empty(union), rejected, {'manifold_components': len(solids), 'rejected_components': len(rejected),
                                         'capped_components': n_capped, 'empty_dropped': n_empty,
                             'cavities': n_cav, 'inverted_dropped': inverted}


def drop_empty(man):
    """Remove zero-volume pieces (flat flaps, slivers) that booleans and decimation leave as separate shells."""
    if man is None or man.is_empty():
        return man
    parts = man.decompose()
    keep = [p for p in parts if p.volume() >= EMPTY_MM3]
    return man if len(keep) == len(parts) else m3.Manifold.compose(keep) if keep else m3.Manifold()


def _flip(mesh):
    return trimesh.Trimesh(mesh.vertices, mesh.faces[:, ::-1], process=False)


def auto_pitch(mesh, max_voxels=150e6, min_pitch=0.04):
    vol = float(np.prod(mesh.extents + 1e-9))
    return max(min_pitch, (vol / max_voxels) ** (1 / 3))


def voxel_or_manifold_remesh(mesh, pitch=None, level=0.5):
    """Rebuild a solid from any triangle soup (open, self-intersecting, non-manifold) on a voxel grid.

    Surface points are rasterised, gaps of ~1 voxel are closed, the enclosed volume is filled, and marching
    cubes extracts the surface at the original surface position (surface voxels count half).
    Returns (Manifold, report). Sealed internal cavities are filled; walls thinner than ~2 pitch may break.
    """
    from skimage.measure import marching_cubes
    pitch = auto_pitch(mesh) if pitch is None else pitch
    pts = _surface_points(mesh, pitch / 2)
    origin = pts.min(axis=0) - 3 * pitch
    shape = np.ceil((pts.max(axis=0) + 3 * pitch - origin) / pitch).astype(int) + 1
    surf = np.zeros(shape, bool)
    ijk = np.floor((pts - origin) / pitch).astype(int)
    surf[ijk[:, 0], ijk[:, 1], ijk[:, 2]] = True
    closed = ndimage.binary_dilation(surf, iterations=1)
    solid = ndimage.binary_fill_holes(closed)
    solid = ndimage.binary_erosion(solid, iterations=1) | surf
    field = solid.astype(np.float32)
    field[surf] = 0.5
    field = ndimage.gaussian_filter(field, sigma=0.5)
    # Grid values exactly at the level give coincident vertices and non-manifold edges: nudge the level.
    for nudge in (1e-4, -1e-4, 3e-4):
        verts, faces, _, _ = marching_cubes(field, level=level + nudge, spacing=(pitch,) * 3)
        out = trimesh.Trimesh(verts + origin + pitch / 2, faces[:, ::-1], process=False)  # skimage winds inward
        man = to_manifold(out)
        if _ok(man):
            break
    if _ok(man) and man.volume() < 0:
        man = to_manifold(_flip(out))
    return man, {'pitch_mm': round(pitch, 4), 'grid': [int(s) for s in shape], 'remesh_faces': len(out.faces)}


def _surface_points(mesh, spacing):
    """Points covering the surface at about `spacing`: vertices, points along every edge, and area-weighted
    samples inside the faces (cost scales with area and edge length, not with sliver aspect ratio)."""
    v = mesh.vertices
    e = mesh.edges_unique
    length = mesh.edges_unique_length
    n = np.ceil(length / spacing).astype(int)
    long = n > 1
    out = [v]
    if long.any():
        rep = np.repeat(np.flatnonzero(long), n[long] - 1)
        k = np.concatenate([np.arange(1, m) for m in n[long]]) / np.repeat(n[long], n[long] - 1)
        out.append(v[e[rep, 0]] + (v[e[rep, 1]] - v[e[rep, 0]]) * k[:, None])
    count = int(4 * mesh.area / spacing ** 2)
    if count:
        out.append(trimesh.sample.sample_surface(mesh, count, seed=0)[0])
    return np.vstack(out)


# ---------- decimation ----------

def decimate_clean(man, max_faces=500_000, max_volume_change=0.005):
    """Clean, then decimate to ≤ max_faces while staying a valid manifold. Returns (Manifold, report).

    A result is accepted only if it keeps the same number of shells (thin necks pinched off would detach
    beads and prongs), the same genus (a closed piercing or a cut strand changes the design: EE1 lost 150 of
    its 2182 handles to an unguarded quadric pass, issue #105) and the volume within `max_volume_change`.
    Tries quadric decimation, then manifold3d's simplify with growing tolerance; if neither passes, the mesh is left as it is and the report says so.
    """
    if man.num_tri() <= max_faces:
        return man, {'decimated': False}
    shells, vol, genus = len(man.decompose()), man.volume(), man.genus()

    def good(m):
        m = drop_empty(m)
        return m if (_ok(m) and len(m.decompose()) == shells and m.genus() == genus
                     and abs(m.volume() - vol) <= max_volume_change * abs(vol)) else None

    mesh, _ = weld(from_manifold(man))  # clean first
    v, f = fast_simplification.simplify(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.int64),
                                        target_reduction=1 - max_faces / len(mesh.faces))
    dec = good(to_manifold(trimesh.Trimesh(v, f, process=False)))
    if dec is not None:
        return dec, {'decimated': 'quadric'}
    L = float(np.max(mesh.extents))
    tol, best = 1e-4 * L, None
    while tol < 0.01 * L:  # manifold3d's own simplify always stays manifold
        cand = good(man.simplify(tol))
        if cand is None:
            break
        best = cand
        if cand.num_tri() <= max_faces:
            break
        tol *= 2
    if best is None:
        return man, {'decimated': 'skipped: would split parts, change the genus or the volume'}
    return best, {'decimated': 'manifold-simplify', 'tolerance_mm': round(tol, 4),
                  'over_target': best.num_tri() > max_faces}


# ---------- the whole thing ----------

def repair(mesh, floor=True, min_volume_mm3=0.3, pitch=None, max_faces=DELIVER_FACES):
    """Raw mesh (mm) → (watertight trimesh, report dict).

    floor: look for and remove photo-floor sheets (on for Tripo; off is safer for designer STLs).
    """
    t0 = time.time()
    rep = {'faces_in': len(mesh.faces), 'shells_in': count_shells(mesh)}
    mesh, rep['weld'] = weld(mesh)
    rep['shells_welded'] = count_shells(mesh)
    sheets = []
    if floor:
        mesh, sheets = drop_floor_sheets(mesh)
    rep['floor_sheets'] = sheets
    mesh, rep['debris'] = drop_debris(mesh, min_volume_mm3=min_volume_mm3)
    union, rejected, rep['union'] = weld_and_union(mesh, welded=True)
    rep['path'] = 'manifold-union'
    if rejected:
        rest = trimesh.util.concatenate(rejected)
        remeshed, rep['remesh'] = voxel_or_manifold_remesh(rest, pitch)
        if not _ok(remeshed):
            raise RuntimeError(f'remesh failed: {remeshed.status()}')
        check_kept(rejected, remeshed, rep['remesh']['pitch_mm'])
        union = remeshed if union is None else union + remeshed
        rep['path'] = f'voxel-remesh ({len(rejected)} of {len(rejected) + rep["union"]["manifold_components"]} components)'
    if union is None or union.is_empty():
        raise RuntimeError('nothing left after cleaning')
    fused = [s for s in sheets if s['fused']]
    if fused:
        union, rep['floor_trim'] = trim_floor(union, fused)
    union, rep['decimate'] = decimate_clean(union, max_faces)
    out = from_manifold(union)
    rep.update({
        'shells_out': len(union.decompose()),
        'watertight': _ok(union) and bool(out.is_watertight),
        'volume_mm3': round(union.volume(), 3),
        'faces_out': int(union.num_tri()),
        'genus': int(union.genus()),
        'extents_mm': [round(float(x), 3) for x in out.extents],
        'floor_removed': any(s.get('dropped_components') for s in sheets)
        or any(t['trimmed'] for t in rep.get('floor_trim', [])),
        'seconds': round(time.time() - t0, 1),
    })
    return out, rep


if __name__ == '__main__':
    import argparse
    import json
    ap = argparse.ArgumentParser(description='Repair meshes; print one JSON report per file.')
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--size-mm', type=float, help='scale unitless input so its max extent is this many mm')
    ap.add_argument('--no-floor', action='store_true')
    ap.add_argument('--out-dir')
    a = ap.parse_args()
    for p in a.paths:
        t = time.time()
        m = load_mesh(p, units='none' if a.size_mm else 'auto')
        if a.size_mm:
            m = scale_to(m, a.size_mm)
        load_s = time.time() - t
        fixed, r = repair(m, floor=not a.no_floor)
        r.update(file=Path(p).name, load_seconds=round(load_s, 1))
        if a.out_dir:
            Path(a.out_dir).mkdir(parents=True, exist_ok=True)
            fixed.export(Path(a.out_dir) / (Path(p).stem + '_repaired.stl'))
        print(json.dumps(r), flush=True)
